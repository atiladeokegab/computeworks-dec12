"""The devnet anchor's memo is recomputable from the committed records (evidence/devnet-anchor.json)."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EV = json.loads((ROOT / "evidence" / "devnet-anchor.json").read_text())


def test_anchor_memo_matches_committed_records():
    a = EV["tx"]["anchor"]
    data = (ROOT / a["records_file"]).read_bytes()
    last = json.loads(data.decode().strip().splitlines()[-1])
    run = Path(a["records_file"]).stem
    assert a["memo"] == f"paidmodel:run:{run}:{hashlib.sha256(data).hexdigest()}:{last['sha256']}"
    assert a["url"].endswith(a["sig"] + "?cluster=devnet")


def test_paid_call_memo_is_its_signed_record():
    p = EV["tx"]["paid_call"]
    rec = json.loads((ROOT / p["record"]).read_text())
    assert hashlib.sha256(rec["record_canonical"].encode()).hexdigest() == rec["sha256"]
    assert p["memo"] == rec["solana"]["memo"] == "intentlock:v1:" + rec["sha256"]
    assert rec["solana"]["tx"] == p["sig"] and rec["signer"] == EV["payer"]
    body = json.loads(rec["record_canonical"])
    assert body["attestation"]["label"] == p["label"] == "payer-signed demo, not the sealed signer"
    payees = set(json.loads((ROOT / "signer" / "payees.json").read_text())["payees"])
    assert [l["lamports"] for l in body["payment"]["legs"]] == [8_000_000, 1_000_000, 1_000_000]
    assert all(l["to"] in payees for l in body["payment"]["legs"])
