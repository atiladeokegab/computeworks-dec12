"""DEMO SIGNER, not production custody. Runs inside pm-tdx and signs with the workload key that was born there and
enrolled as an AttestedSignerAccount, so the payer on chain is the attested key. Bound to 127.0.0.1; reach it from
the demo host only over an SSH tunnel.

  GET  /pubkey                         -> {"pubkey": "<base58>"}
  POST /sign {"message_b64": "<b64>"}  -> {"signature": "<base58>"}
  Both need "Authorization: Bearer <token>" (token file made here, mode 600, never printed).

/sign signs only:
  (a) a canonical JSON object (sorted keys, separators "," ":", UTF-8), i.e. a decision record, or
  (b) a legacy or v0 transaction message (no lookup tables) whose fee payer is this key and whose instructions are
      only System transfers from this key to a payee in the manifest file, Memo, or ComputeBudget limit/price, with the
      transfers summing to at most max_lamports.
Anything else is refused with 403 and a reason. A sign-anything endpoint is an oracle; this narrows it, it does not
make it safe: anyone holding the token can still pay the listed payees up to the cap per message."""
from __future__ import annotations

import base64, hmac, json, os, secrets, struct, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from solders.keypair import Keypair
from solders.message import MessageV0, from_bytes_versioned
from solders.pubkey import Pubkey

SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
MEMO = Pubkey.from_string("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr")
MEMO_NEW = Pubkey.from_string("Memo4c2pN8afCj432Lb7RMVKi9PbQnnW7ewFFaV3oAH")  # @solana-program/memo >=0.16 targets this id
COMPUTE_BUDGET = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
MAX_CU_PRICE = 1_000_000   # micro-lamports per CU; stops the fee being used to drain the key


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def check(raw: bytes, me: Pubkey, payees: set[Pubkey], max_lamports: int) -> str | None:
    """None if raw may be signed, else the reason it may not."""
    if raw[:1] == b"{":
        try:
            obj = json.loads(raw.decode())
        except (UnicodeDecodeError, ValueError):
            return "not JSON"
        if not isinstance(obj, dict) or canonical(obj) != raw:
            return "JSON is not a canonical object (sorted keys, no spaces, UTF-8)"
        return None
    try:
        msg = from_bytes_versioned(raw)
    except Exception:
        return "neither canonical JSON nor a transaction message"
    if isinstance(msg, MessageV0) and msg.address_table_lookups:
        return "lookup tables are not accepted"
    keys = msg.account_keys
    if not keys or keys[0] != me:
        return "fee payer is not the attested key"
    total = 0
    for ix in msg.instructions:
        program, data = keys[ix.program_id_index], bytes(ix.data)
        accts = [keys[i] for i in bytes(ix.accounts)]
        if program == SYSTEM:
            if len(data) != 12 or struct.unpack_from("<I", data)[0] != 2 or len(accts) != 2:
                return "only System transfer is allowed"
            if accts[0] != me:
                return "transfer source is not the attested key"
            if accts[1] not in payees:
                return f"payee {accts[1]} is not in the manifest"
            total += struct.unpack_from("<Q", data, 4)[0]
        elif program in (MEMO, MEMO_NEW):
            continue
        elif program == COMPUTE_BUDGET:
            if data[:1] == b"\x02" and len(data) == 5:
                continue
            if data[:1] == b"\x03" and len(data) == 9 and struct.unpack_from("<Q", data, 1)[0] <= MAX_CU_PRICE:
                continue
            return "only ComputeBudget unit limit or a bounded unit price is allowed"
        else:
            return f"program {program} is not allowed"
    if total > max_lamports:
        return f"transfers total {total} lamports, cap is {max_lamports}"
    return None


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
            self.reply(200, {"signature": str(kp.sign_message(raw))})

        def log_message(self, *a):
            pass

    print(f"demo signer for {kp.pubkey()} on 127.0.0.1:{port}, {len(payees)} payees, cap {max_lamports}", file=sys.stderr, flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()


if __name__ == "__main__":
    root = Path(os.environ.get("PM_SIGNER_DIR", "/root/paidmodel"))
    serve(root / "workload.json", root / "payees.json", root / "signer.token", int(os.environ.get("PM_SIGNER_PORT", "8555")))
