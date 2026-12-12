"""Offline evidence: verify a run's records after the demo validator is gone. `snapshot` records every chain answer
`intentlock-chain verify` needs (getTransaction, getAccountInfo, the clock) into a directory; `offline_call` serves
them back, so `intentlock-chain verify --offline DIR` runs the very same checks with no network.

What the snapshot can and cannot prove on its own: each transaction is stored twice, parsed and raw (base64). The raw
bytes carry the fee payer's ed25519 signature, so offline the signature is checked and every parsed field verify uses
(fee payer, memo, transfers, programs) must match the signed bytes, or the file is refused as tampered. The execution
result (meta.err), the slot and the AttestedSignerAccount bytes are what our validator answered at snapshot time:
they are not signed, so they are only as good as this commit's history.

    python -m intentlock.offline RECORDS.jsonl RUN_ID SIGNER RPC_URL OUT_DIR [PUBLIC_RPC_LABEL]"""
from __future__ import annotations

import base64
import json
import struct
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from solders.transaction import VersionedTransaction

SYSTEM, MEMO = "11111111111111111111111111111111", "MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr"
RAW = {"encoding": "base64", "commitment": "confirmed", "maxSupportedTransactionVersion": 0}


def _name(s: str) -> str:
    if not s.isalnum():   # base58 only: no path tricks from a record
        raise RuntimeError(f"bad id {s!r}")
    return s + ".json"


def snapshot(records: Path, run_id: str, signer: str, url: str, out: Path, label: str | None = None) -> Path:
    from intentlock.chain import public_rpc, rpc, verify
    out.mkdir(parents=True, exist_ok=True)
    (out / "tx").mkdir(exist_ok=True)
    (out / "account").mkdir(exist_ok=True)
    clock = {}

    def get(method, params):   # the public proxy drops a connection now and then: retry before giving up
        for attempt in range(5):
            try:
                return rpc(method, params, url=url)
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(1 + attempt)

    def call(method, params):
        r = get(method, params)
        if method == "getTransaction":
            raw = get(method, [params[0], RAW])
            (out / "tx" / _name(params[0])).write_text(json.dumps({"jsonParsed": r, "base64": raw}, indent=1) + "\n")
        elif method == "getAccountInfo":
            (out / "account" / _name(params[0])).write_text(json.dumps(r, indent=1) + "\n")
        elif method in ("getSlot", "getBlockTime"):
            clock[method] = r
        return r

    text = records.read_text()
    checks = verify([json.loads(l) for l in text.splitlines() if l.strip()], call=call, signer=signer, run_id=run_id)
    (out / "records.jsonl").write_text(text)
    (out / "clock.json").write_text(json.dumps(clock) + "\n")
    (out / "snapshot.json").write_text(json.dumps({
        "taken_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "source": "our own Solana validator (not devnet)",
        "rpc": label or public_rpc(url), "run_id": run_id, "signer": signer, "checks_passed_live": all(ok for _, ok, _ in checks),
        "checks": len(checks)}, indent=1) + "\n")
    return out


def consistent(parsed: dict, raw: dict) -> None:
    """The parsed transaction verify reads must be the signed one: signatures valid, same signature, fee payer, programs,
    transfers and memos as the raw bytes. Raises on any difference."""
    tx = VersionedTransaction.from_bytes(base64.b64decode(raw["transaction"][0]))
    if not all(tx.verify_with_results()):
        raise RuntimeError("raw transaction signature does not verify")
    msg, pm = tx.message, parsed["transaction"]["message"]
    keys = [str(k) for k in msg.account_keys]
    if parsed["transaction"]["signatures"][0] != str(tx.signatures[0]) or [k["pubkey"] for k in pm["accountKeys"]] != keys:
        raise RuntimeError("parsed signature or account keys differ from the signed bytes")
    if len(pm["instructions"]) != len(msg.instructions):
        raise RuntimeError("parsed instructions differ from the signed bytes")
    for p, c in zip(pm["instructions"], msg.instructions):
        prog, data, accts = keys[c.program_id_index], bytes(c.data), [keys[a] for a in c.accounts]
        if p.get("programId") != prog:
            raise RuntimeError(f"instruction program {p.get('programId')} is not the signed {prog}")
        if prog == MEMO and p.get("parsed") != data.decode():
            raise RuntimeError("memo differs from the signed bytes")
        if prog == SYSTEM and (p.get("parsed") or {}).get("type") == "transfer":
            info = p["parsed"]["info"]
            if (data[:4] != struct.pack("<I", 2) or struct.unpack_from("<Q", data, 4)[0] != int(info["lamports"])
                    or [info["source"], info["destination"]] != accts[:2]):
                raise RuntimeError("transfer differs from the signed bytes")


def offline_call(d: Path):
    """A call(method, params) that answers from a snapshot directory and nothing else."""
    clock = json.loads((d / "clock.json").read_text())

    def call(method, params):
        if method == "getTransaction":
            f = d / "tx" / _name(params[0])
            if not f.exists():
                return None
            j = json.loads(f.read_text())
            if j["jsonParsed"]:
                consistent(j["jsonParsed"], j["base64"])
            return j["jsonParsed"]
        if method == "getAccountInfo":
            f = d / "account" / _name(params[0])
            return json.loads(f.read_text()) if f.exists() else {"value": None}
        if method in clock:
            return clock[method]
        raise RuntimeError(f"offline: {method} is not in the snapshot")
    return call


if __name__ == "__main__":
    a = sys.argv[1:]
    print(snapshot(Path(a[0]), a[1], a[2], a[3], Path(a[4]), *a[5:6]))
