"""The demo signer plus one more signature, for paygate: over the 32-byte sha256 of a canonical record, so the
Ed25519 precompile instruction that carries it fits in a transaction (the record itself is too long).

POST /sign answers exactly as signer.py does: same checks, same refusals, same "signature" over the same bytes. For a
canonical record (and only then) it adds "record_sha256_signature": ed25519 over sha256(record bytes). A transaction
message gets no extra field. A 32-byte digest cannot itself parse as a transaction message (one needs at least 69
bytes), so the new signature cannot be replayed as a payment.

signer.py is left byte-identical: its sha256 is the one bound into the TD's quote (evidence/app-binding*.json).
shortcut: serve() repeats signer.serve with one line changed so signer.py stays the measured file; fold it back into
signer.py when the TD runs this file and the binding is re-measured."""
from __future__ import annotations

import base64, hashlib, hmac, json, os, secrets, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from solders.keypair import Keypair
from solders.pubkey import Pubkey

from signer import check


def sign(kp: Keypair, raw: bytes) -> dict:
    """The /sign reply for bytes check() has already accepted."""
    out = {"signature": str(kp.sign_message(raw))}
    if raw[:1] == b"{":
        out["record_sha256_signature"] = str(kp.sign_message(hashlib.sha256(raw).digest()))
    return out


def serve(key_path: Path, payees_path: Path, token_path: Path, port: int):
    kp = Keypair.from_bytes(bytes(json.loads(key_path.read_text())))
    cfg = json.loads(payees_path.read_text())
    payees = {Pubkey.from_string(p) for p in cfg["payees"]}
    max_lamports = int(cfg["max_lamports"])
    if not token_path.exists():
        fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(32))
    token = token_path.read_text().strip()

    class H(BaseHTTPRequestHandler):
        def reply(self, code: int, body: dict):
            out = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def authed(self) -> bool:
            ok = hmac.compare_digest(self.headers.get("Authorization", ""), f"Bearer {token}")
            if not ok:
                self.reply(401, {"error": "bearer token required"})
            return ok

        def do_GET(self):
            if self.authed():
                self.reply(200, {"pubkey": str(kp.pubkey())}) if self.path == "/pubkey" else self.reply(404, {"error": "not found"})

        def do_POST(self):
            if not self.authed():
                return
            if self.path != "/sign":
                return self.reply(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                if n > 65536:
                    return self.reply(413, {"error": "too large"})
                raw = base64.b64decode(json.loads(self.rfile.read(n))["message_b64"], validate=True)
            except Exception:
                return self.reply(400, {"error": "body must be {\"message_b64\": <base64>}"})
            why = check(raw, kp.pubkey(), payees, max_lamports)
            if why:
                print(f"refused: {why}", file=sys.stderr, flush=True)
                return self.reply(403, {"error": why})
            print(f"signed {len(raw)} bytes", file=sys.stderr, flush=True)
            self.reply(200, sign(kp, raw))

        def log_message(self, *a):
            pass

    print(f"demo signer for {kp.pubkey()} on 127.0.0.1:{port}, {len(payees)} payees, cap {max_lamports}", file=sys.stderr, flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    root = Path(os.environ.get("PM_SIGNER_DIR", "/root/paidmodel"))
    serve(root / "workload.json", root / "payees.json", root / "signer.token", int(os.environ.get("PM_SIGNER_PORT", "8555")))
