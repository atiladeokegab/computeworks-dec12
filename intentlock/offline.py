"""Offline evidence: verify a run's records after the demo validator is gone. `snapshot` records every chain answer
`intentlock-chain verify` needs (getTransaction, getAccountInfo, the clock) into a directory; `offline_call` serves
them back, so `intentlock-chain verify --offline DIR` runs the very same checks with no network.

What the snapshot can and cannot prove on its own: each transaction is stored twice, parsed and raw (base64). Offline,
verify reads the transaction rebuilt from the raw bytes (fee payer, programs, memo text, System transfers), bound to
the signature the record names and with every ed25519 signature checked; a parsed copy that disagrees is refused. The execution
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


def from_bytes(raw: dict, sig: str) -> dict:
    """The transaction verify reads offline, rebuilt from the signed bytes alone: its first signature must be the one
    the record names, every signature must verify, and each instruction's program, memo text and System transfer
    (source, destination, lamports) come from the bytes, never from the parsed labels."""
    tx = VersionedTransaction.from_bytes(base64.b64decode(raw["transaction"][0]))
    if str(tx.signatures[0]) != sig:
        raise RuntimeError(f"snapshot file for {sig} holds transaction {tx.signatures[0]}")
    if not all(tx.verify_with_results()):
        raise RuntimeError(f"{sig}: raw transaction signature does not verify")
    msg = tx.message
    if getattr(msg, "address_table_lookups", None):
        raise RuntimeError(f"{sig}: address lookup tables are not supported offline")
    keys = [str(k) for k in msg.account_keys]
    ixs = []
    for c in msg.instructions:
        prog, data, accts = keys[c.program_id_index], bytes(c.data), [keys[a] for a in c.accounts]
        if prog == MEMO:
            ixs.append({"program": "spl-memo", "programId": prog, "parsed": data.decode()})
        elif prog == SYSTEM:
            transfer = len(data) == 12 and data[:4] == struct.pack("<I", 2) and len(accts) >= 2
            ixs.append({"program": "system", "programId": prog, "parsed": {"type": "transfer", "info": {
                "source": accts[0], "destination": accts[1], "lamports": struct.unpack_from("<Q", data, 4)[0]}}
                if transfer else {"type": "not a transfer"}})
        else:
            ixs.append({"programId": prog})
    return {"signatures": [str(s) for s in tx.signatures], "message": {"accountKeys": [{"pubkey": k} for k in keys],
                                                                         "instructions": ixs}}


def _norm(i: dict) -> tuple:
    p = i.get("parsed")
    if i.get("program") == "system" and isinstance(p, dict):
        info = p.get("info") or {}
        p = (p.get("type"), info.get("source"), info.get("destination"), info.get("lamports")) if p.get("type") == "transfer" \
            else (p.get("type") == "transfer",)
    elif i.get("program") == "system":
        p = (False,)
    return i.get("program"), i.get("programId"), p if i.get("program") in ("system", "spl-memo") else None


def offline_call(d: Path):
    """A call(method, params) that answers from a snapshot directory and nothing else."""
    clock = json.loads((d / "clock.json").read_text())

    def call(method, params):
        if method == "getTransaction":
            f = d / "tx" / _name(params[0])
            if not f.exists():
                return None
            j = json.loads(f.read_text())
            parsed = j["jsonParsed"]
            if not parsed or not j.get("base64"):
                return None
            signed = from_bytes(j["base64"], params[0])
            told = parsed["transaction"]
            if (told["signatures"] != signed["signatures"] or told["message"]["accountKeys"] and
                    [k["pubkey"] for k in told["message"]["accountKeys"]] != [k["pubkey"] for k in signed["message"]["accountKeys"]]
                    or [_norm(i) for i in told["message"]["instructions"]] != [_norm(i) for i in signed["message"]["instructions"]]):
                raise RuntimeError(f"{params[0]}: the parsed transaction differs from its signed bytes")
            return {**parsed, "transaction": signed}   # verify reads the signed bytes; meta and slot stay the validator's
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
