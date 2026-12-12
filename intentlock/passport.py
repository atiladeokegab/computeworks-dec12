"""PaidModel's model passport: what the model is (weights, behavioural fingerprint), who owns it, how it was trained and
who is paid per call, signed by the owner's wallet and registered on Solana devnet as a memo of its hash. The harness
pays a provider only when ModelProof's evidence was measured against this passport's fingerprint.

    intentlock-passport build [--post]   hash the local weights and reference, sign with the owner key, write passport.json
    intentlock-passport verify           exit 0 only when hash, owner signature and (if posted) the devnet memo check out"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

from solders.pubkey import Pubkey
from solders.signature import Signature

from intentlock import chain

OWNER_KEY = Path(os.environ.get("PAIDMODEL_OWNER_KEY", chain.KEYS / "owner.json"))   # the model owner's wallet, never printed
PASSPORT = Path(os.environ.get("PAIDMODEL_PASSPORT", Path(__file__).resolve().parent.parent / "passport.json"))
SNAPSHOT = Path.home() / ".cache/huggingface/hub/models--Qwen--Qwen3-1.7B/snapshots/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e"
PREFIX = "paidmodel:passport:v1:"
DATA_OWNER = "AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c"   # demo devnet wallet standing in for the data owners (no key kept)
SHARES = {"provider": 8000, "model_owner": 1000, "data_owner": 1000}   # basis points of each call's price
FIELDS = {"schema", "model_id", "weights_sha256", "weights_files", "fingerprint_sha256", "owner", "shares", "training"}


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


def build(owner: Pubkey, reference: Path, snapshot: Path = SNAPSHOT) -> dict:
    files = [{"name": p.name, "sha256": file_sha256(p)} for p in sorted(snapshot.glob("*.safetensors"))]
    if not files:
        raise RuntimeError(f"no weights in {snapshot}")
    ref = json.loads(reference.read_text())
    return {"schema": "paidmodel.passport/v1", "model_id": ref["model"],
            "weights_sha256": hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "weights_files": files, "fingerprint_sha256": ref["fingerprint_sha256"], "owner": str(owner), "shares": SHARES,
            "training": {"base_model": ref["model"] + "-Base", "self_declared": True,
                         "note": "Qwen publishes the recipe, not the data: a 36T-token corpus in 119 languages, then post-training",
                         "datasets": [{"name": "Qwen3 pre-training corpus (undisclosed)", "source_url": "https://arxiv.org/abs/2505.09388",
                                       "licence": "undisclosed (model weights: Apache-2.0)", "sha256": None, "paid_to": DATA_OWNER}]}}


def sign(body: dict, kp) -> dict:
    if missing := FIELDS - set(body):
        raise ValueError(f"passport lacks {sorted(missing)}")
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return {"passport_canonical": text, "sha256": chain.sha(text), "signer": str(kp.pubkey()),
            "signature": str(kp.sign_message(text.encode())), "solana": None}


def check(p: dict, call=None) -> list[tuple[str, bool, str]]:
    text, body = p["passport_canonical"], json.loads(p["passport_canonical"])
    out = [("passport hash", chain.sha(text) == p["sha256"], p["sha256"])]
    try:
        ok = Signature.from_string(p["signature"]).verify(Pubkey.from_string(p["signer"]), text.encode())
    except ValueError:
        ok = False
    out.append(("owner signature", ok and body.get("owner") == p["signer"], f"ed25519 by owner {p['signer']}"))
    if call and (p.get("solana") or {}).get("tx"):
        out.extend(chain.check_memo(p["solana"]["tx"], PREFIX + p["sha256"], p["signer"], call))
    elif call:
        out.append((f"registered on {chain.CLUSTER}", False, (p.get("solana") or {}).get("why", "not posted")))
    return out


def load(path: Path = PASSPORT) -> dict | None:
    """The passport as written, or None; the harness checks it before every payment and records a refusal."""
    return json.loads(path.read_text()) if path.exists() else None


def summary(p: dict) -> dict:
    body = json.loads(p["passport_canonical"])
    return {"sha256": p["sha256"], "model_id": body["model_id"], "owner": body["owner"],
            "fingerprint_sha256": body["fingerprint_sha256"], "registered_tx": (p.get("solana") or {}).get("tx")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock-passport")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--reference", type=Path, default=Path(os.environ.get("MODELPROOF_DIR", Path(__file__).resolve().parents[1] / "modelproof")) / "reference.json")
    b.add_argument("--post", action="store_true")
    b.add_argument("--snapshot", type=Path, default=SNAPSHOT, help="the model's local weights (a Hugging Face snapshot dir)")
    b.add_argument("--out", type=Path, default=PASSPORT, help="where to write it (per-shop models: one passport per model)")
    sub.add_parser("verify").add_argument("path", type=Path, nargs="?", default=PASSPORT)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        kp = chain.load_key(OWNER_KEY)
        p = sign(build(kp.pubkey(), a.reference, a.snapshot), kp)
        if a.post:
            try:
                p["solana"] = chain.post(p, kp, prefix=PREFIX)
            except Exception as e:
                p["solana"] = {"cluster": chain.CLUSTER, "posted": False, "why": str(e)}
        a.out.write_text(json.dumps(p, indent=2) + "\n")
        print(f"passport {p['sha256']} by owner {p['signer']} -> {a.out}; {chain.CLUSTER}: {p['solana']}")
        return 0
    checks = check(json.loads(a.path.read_text()), chain.rpc)
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
