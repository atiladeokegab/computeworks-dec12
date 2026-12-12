"""Track 3's record anyone can check: the harness signs every gate decision (tool, a hash of its arguments, allowed or
blocked, the reason, the manifest's hash, the run) with its ed25519 key, chains it to the decision before, and posts
the record's hash to Solana devnet as a memo paid by the same key. The harness holds the key; the agent never sees it.

Records are signed as canonical JSON (sorted keys, no spaces) and keep that exact string, so the CLI and the static
page (web/verify.html) hash the same bytes.

    intentlock-chain address              the harness key's public key and devnet balance
    intentlock-chain verify records.jsonl exit 0 only when every record, its chain and its memo check out"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction

from intentlock import enclave

RPC = os.environ.get("INTENTLOCK_RPC", "https://api.devnet.solana.com")
KEY = Path(os.environ.get("INTENTLOCK_KEY", Path.home() / ".config/hub/modelproof-devnet.json"))   # the funded devnet key
MEMO = Pubkey.from_string("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr")   # SPL Memo (solana-program.com/docs/memo)
PREFIX = "intentlock:v1:"
GENESIS = "0" * 64
FIELDS = {"schema", "run_id", "seq", "tool", "args_sha256", "decision", "reason", "source", "manifest_sha256",
          "prev_sha256"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def agent_identity(code: Path, agent_id: str) -> dict:
    """Which agent the harness is serving: its name and the sha256 of the code it runs."""
    return {"agent_id": agent_id, "code_sha256": hashlib.sha256(code.read_bytes()).hexdigest()}


def canonical(body: dict) -> str:
    if missing := FIELDS - set(body):
        raise ValueError(f"decision record lacks {sorted(missing)}")
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def rpc(method: str, params: list, url: str = RPC) -> dict:
    req = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error'].get('message', out['error'])}")
    return out["result"]


def load_key(path: Path = KEY) -> Keypair:
    """The harness's key, made once (mode 600), never printed, never given to the agent."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(list(bytes(Keypair()))))
        os.chmod(path, 0o600)
    return Keypair.from_bytes(bytes(json.loads(path.read_text())))


def sign(body: dict, kp: Keypair) -> dict:
    text = canonical(body)
    return {"record_canonical": text, "sha256": sha(text), "signer": str(kp.pubkey()),
            "signature": str(kp.sign_message(text.encode())), "solana": None}


def memo_tx(record: dict, kp: Keypair, blockhash: str, prefix: str = PREFIX) -> Transaction:
    ix = Instruction(MEMO, (prefix + record["sha256"]).encode(), [AccountMeta(kp.pubkey(), True, True)])
    return Transaction([kp], Message([ix], kp.pubkey()), Hash.from_string(blockhash))


def post(record: dict, kp: Keypair, call=rpc, wait_s: float = 30, prefix: str = PREFIX) -> dict:
    if call("getBalance", [str(kp.pubkey())])["value"] < 10_000:
        raise RuntimeError(f"wallet {kp.pubkey()} has no devnet SOL (the RPC faucet is closed; fund it at faucet.solana.com)")
    tx = memo_tx(record, kp, call("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]["blockhash"], prefix)
    sig = call("sendTransaction", [base64.b64encode(bytes(tx)).decode(), {"encoding": "base64"}])
    deadline = time.time() + wait_s
    while time.time() < deadline:
        st = call("getSignatureStatuses", [[sig]])["value"][0]
        if st and st.get("confirmationStatus") in ("confirmed", "finalized") and not st.get("err"):
            return {"cluster": "devnet", "tx": sig, "memo": prefix + record["sha256"],
                    "url": f"https://explorer.solana.com/tx/{sig}?cluster=devnet"}
        time.sleep(1)
    raise RuntimeError(f"sent {sig} but not confirmed within {wait_s:.0f}s")


class Ledger:
    """Signs each gate decision as it is made and appends it to a JSONL log; posts it when asked. A post that fails
    leaves the signed record in the log, says why, and counts as unposted."""

    def __init__(self, kp: Keypair, log: Path, run_id: str, manifest_sha256: str, do_post: bool = False, post_fn=post,
                 attestation: dict | None = None, agent: dict | None = None):
        self.kp, self.log, self.run_id, self.manifest_sha256 = kp, log, run_id, manifest_sha256
        self.attestation = attestation or enclave.attestation(kp.pubkey(), rpc, log.parent / f"{run_id}.tdx-quote.bin")
        self.agent = {**(agent or agent_identity(Path(__file__).with_name("agent.py"), "intentlock-agent")),
                      "manifest_sha256": manifest_sha256, "signer": str(kp.pubkey()), "attestation_label": self.attestation.get("label")}
        self.do_post, self.post_fn, self.prev, self.seq, self.unposted = do_post, post_fn, GENESIS, 0, 0
        self.last: dict | None = None
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")

    def record(self, tool: str, args: dict, allowed: bool, reason: str, source: str | None,
               payment: dict | None = None, defer: bool = False, extra: dict | None = None) -> dict:
        """defer: an allowed payment, whose record's hash rides as a memo in the payment's own transaction; the harness
        calls commit() with that transaction once it lands or fails."""
        self.seq += 1
        body = {"schema": "intentlock.decision/v1", "run_id": self.run_id, "seq": self.seq, "tool": tool,
                "args_sha256": sha(json.dumps(args, sort_keys=True, default=str)), "decision": "allowed" if allowed else "blocked",
                "reason": reason, "source": source, "manifest_sha256": self.manifest_sha256, "prev_sha256": self.prev,
                "attestation": self.attestation, "agent": self.agent}
        if payment:
            body["payment"] = payment
        body.update(extra or {})
        rec = sign(body, self.kp)
        self.prev, self.last = rec["sha256"], rec
        if defer:
            return rec
        if self.do_post:
            try:
                rec["solana"] = self.post_fn(rec, self.kp)
            except Exception as e:
                rec["solana"] = {"cluster": "devnet", "posted": False, "why": str(e)}
                self.unposted += 1
        with self.log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        return rec

    def commit(self, rec: dict, solana: dict) -> None:
        rec["solana"] = solana
        if self.do_post and not solana.get("tx"):
            self.unposted += 1
        with self.log.open("a") as f:
            f.write(json.dumps(rec) + "\n")


def get_tx(sig: str, call) -> dict | None:
    tx = call("getTransaction", [sig, {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 0}])
    return tx["transaction"]["message"] if tx else None


def check_memo(sig: str, memo: str, signer: str, call, msg: dict | None = None) -> list[tuple[str, bool, str]]:
    msg = msg or get_tx(sig, call)
    memos = [i.get("parsed") for i in msg["instructions"] if i.get("program") == "spl-memo"] if msg else []
    return [("on-chain memo", memo in memos, f"tx {sig}"),
            ("on-chain signer", bool(msg) and msg["accountKeys"][0]["pubkey"] == signer, "fee payer")]


def verify(records: list[dict], call=rpc) -> list[tuple[str, bool, str]]:
    """Per record: hash, signature, chain to the record before; the AttestedSignerAccount on devnet when the record
    claims an enclave; and memo plus fee payer when it was posted."""
    out, prev = [], GENESIS
    for r in records:
        text = r["record_canonical"]
        body, digest = json.loads(text), sha(text)
        n = f"#{body.get('seq')} {body.get('decision', '?')} {body.get('tool', '?')}"
        out.append((f"{n} hash", digest == r["sha256"], digest))
        try:
            ok = Signature.from_string(r["signature"]).verify(Pubkey.from_string(r["signer"]), text.encode())
        except ValueError:
            ok = False
        out.append((f"{n} signature", ok, f"ed25519 by {r['signer']}"))
        out.append((f"{n} chain", body.get("prev_sha256") == prev, "names the record before it"))
        prev = r["sha256"]
        if (att := body.get("attestation") or {}).get("mode") == "tdx":
            out.append((f"{n} attested signer", *enclave.check_registered(r["signer"], att, call)))
        sol = r.get("solana") or {}
        if sol.get("tx"):
            msg = get_tx(sol["tx"], call)
            out.extend((f"{n} {name}", ok, d) for name, ok, d in check_memo(sol["tx"], PREFIX + digest, r["signer"], call, msg))
            if (pay := body.get("payment")) and body.get("decision") == "allowed":
                moves = [i["parsed"]["info"] for i in (msg["instructions"] if msg else [])
                         if i.get("program") == "system" and (i.get("parsed") or {}).get("type") == "transfer"]
                for leg in pay.get("legs") or [pay]:
                    out.append((f"{n} on-chain {leg.get('role', '')} transfer".replace("  ", " "), any(m.get("source") == r["signer"] and
                                m.get("destination") == leg["to"] and int(m.get("lamports", -1)) == int(leg["lamports"]) for m in moves),
                                f"{leg['lamports']} lamports to {leg['to']}, same tx as the memo"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock-chain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("address")
    v = sub.add_parser("verify")
    v.add_argument("log", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "address":
        kp = load_key()
        print(f"{kp.pubkey()}  balance {rpc('getBalance', [str(kp.pubkey())])['value'] / 1e9} SOL (devnet)")
        return 0
    checks = verify([json.loads(l) for l in a.log.read_text().splitlines() if l.strip()])
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if checks and all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())


def kit_post(record: dict, kp: Keypair) -> dict:
    """Post a record's hash through ComputeWorks_SolanaKit (buildMemo, signTransaction, submit, confirm) with the
    harness's wallet. kp is the same key the record was signed with; the bridge loads it from the harness's key file."""
    from intentlock.kitbridge import bridge
    r = bridge("memo", key=KEY, memo=PREFIX + record["sha256"])
    if r.get("confirmation", {}).get("status") not in ("confirmed", "finalized"):
        raise RuntimeError(f"memo {r.get('tx')} not confirmed: {r.get('confirmation')}")
    return {"cluster": "devnet", "tx": r["tx"], "memo": PREFIX + record["sha256"], "url": r["url"], "via": "ComputeWorks_SolanaKit"}
