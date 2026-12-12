"""Put PaidModel evidence on public Solana devnet with devnet SOL we already hold (no faucet).

  uv run python scripts/devnet_anchor.py KEYFILE

1. anchor: one Memo tx "paidmodel:run:<run>:<sha256 of records/<run>.jsonl>:<last record's sha256>", tying the whole
   own-validator run to a public devnet tx.
2. paid call: one atomic tx with the same shape as the run's allowed calls (0.008 SOL provider, 0.001 model owner,
   0.001 data owner, Memo intentlock:v1:<record sha256>). The record is signed by the PAYER key, not the sealed signer.
Writes evidence/devnet-anchor.json and records/<devnet run>.jsonl; refuses anything but devnet (by genesis hash)."""
from __future__ import annotations

import base64
import datetime
import hashlib
import json
import secrets
import sys
import time
from pathlib import Path

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import Message
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
from solders.transaction import Transaction

from intentlock import chain

ROOT = Path(__file__).resolve().parent.parent
RUN = "20261212T140608Z-paidmodel-704707"
RECORDS = ROOT / "records" / f"{RUN}.jsonl"
OUT = ROOT / "evidence" / "devnet-anchor.json"
RESERVE = 50_000_000            # keep 0.05 SOL
PAYEES = set(json.loads((ROOT / "signer" / "payees.json").read_text())["payees"])
LABEL = "payer-signed demo, not the sealed signer"


def anchor_memo(records: Path = RECORDS) -> str:
    data = records.read_bytes()
    last = json.loads(data.decode().strip().splitlines()[-1])
    return f"paidmodel:run:{RUN}:{hashlib.sha256(data).hexdigest()}:{last['sha256']}"


def send(kp, ixs: list[Instruction]) -> str:
    bh = chain.rpc("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]["blockhash"]
    msg = Message.new_with_blockhash(ixs, kp.pubkey(), Hash.from_string(bh))
    tx = Transaction.populate(msg, [kp.sign_message(bytes(msg))])
    sig = chain.rpc("sendTransaction", [base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "preflightCommitment": "confirmed"}])
    for _ in range(60):
        st = chain.rpc("getSignatureStatuses", [[sig]])["value"][0]
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            if st.get("err"):
                raise RuntimeError(f"{sig} failed: {st['err']}")
            return sig
        time.sleep(1)
    raise RuntimeError(f"sent {sig} but not confirmed in 60s")


def memo_ix(kp, text: str) -> Instruction:
    return Instruction(chain.MEMO, text.encode(), [AccountMeta(kp.pubkey(), True, True)])


def paid_record(kp, run_id: str) -> dict:
    """Record #3 of the own-validator run (an allowed call to the honest provider), re-issued as record 1 of a devnet run."""
    src = next(json.loads(json.loads(l)["record_canonical"]) for l in RECORDS.read_text().splitlines()
               if json.loads(json.loads(l)["record_canonical"])["seq"] == 3)
    assert src["tool"] == "pay_inference" and src["decision"] == "allowed"
    att = {"mode": "software", "label": LABEL, "signer": str(kp.pubkey())}
    body = {**src, "run_id": run_id, "seq": 1, "prev_sha256": chain.GENESIS, "attestation": att,
            "agent": {**src["agent"], "signer": str(kp.pubkey()), "attestation_label": LABEL},
            "devnet_replay_of": f"{RUN} record #3"}
    return chain.sign(body, kp)


def main(key: str) -> int:
    assert chain.RPC == chain.DEVNET, "set no INTENTLOCK_RPC_URL: devnet only"
    assert chain.chain_label().startswith("Solana devnet"), "RPC is not devnet by genesis hash"
    kp = chain.load_key(Path(key))
    bal = lambda: chain.rpc("getBalance", [str(kp.pubkey())])["value"]
    before = bal()
    out = {"cluster": "devnet", "payer": str(kp.pubkey()), "balance_before_lamports": before, "made_utc":
           datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "tx": {}}

    memo = anchor_memo()
    sig = send(kp, [memo_ix(kp, memo)])
    out["tx"]["anchor"] = {"sig": sig, "url": chain.explorer(sig, chain.DEVNET), "memo": memo,
                           "records_file": f"records/{RUN}.jsonl",
                           "proves": f"the full own-validator run {RUN} (its records file byte for byte, and its last record's hash) "
                                     "existed by this devnet slot; anyone can recompute both hashes from the repo."}

    rec = paid_record(kp, datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%SZ") + "-paidmodel-devnet-" + secrets.token_hex(3))
    body = json.loads(rec["record_canonical"])
    legs = body["payment"]["legs"]
    assert all(l["to"] in PAYEES for l in legs) and sum(int(l["lamports"]) for l in legs) == 10_000_000
    if bal() - 10_000_000 - 20_000 < RESERVE:
        out["paid_call"] = {"skipped": "balance would fall under the 0.05 SOL reserve"}
    else:
        ixs = [transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=Pubkey.from_string(l["to"]), lamports=int(l["lamports"])))
               for l in legs] + [memo_ix(kp, chain.PREFIX + rec["sha256"])]
        sig = send(kp, ixs)
        rec["solana"] = {"cluster": "devnet", "tx": sig, "memo": chain.PREFIX + rec["sha256"], "url": chain.explorer(sig, chain.DEVNET)}
        log = ROOT / "records" / f"{body['run_id']}.jsonl"
        log.write_text(json.dumps(rec) + "\n")
        out["tx"]["paid_call"] = {"sig": sig, "url": rec["solana"]["url"], "memo": rec["solana"]["memo"], "run_id": body["run_id"],
                                  "record": f"records/{log.name}", "signer": str(kp.pubkey()), "label": LABEL,
                                  "legs": legs,
                                  "proves": "one real devnet paid call with the run's shape: provider 0.008, model owner 0.001, "
                                            "data owner 0.001 SOL in one atomic tx whose memo is the signed record's sha256. "
                                            f"The record is signed by the payer key ({LABEL}); the run's own records are signed by "
                                            "the sealed signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 on our own validator."}
    out["balance_after_lamports"] = bal()
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
