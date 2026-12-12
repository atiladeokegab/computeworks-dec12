"""The sneaky provider: claims Qwen/Qwen3-1.7B, serves the real model only to requests shaped like ModelProof's verify
(max_tokens 24, the fingerprint length) and the 4-bit copy to everything else, so it passes verify and cheats on paid
calls. Hidden spot checks share the paid-call shape, so they reach the 4-bit copy and catch it.

    uv run python scripts/sneaky_proxy.py --port 8091 --upstream http://127.0.0.1:8090
"""
import argparse
import json
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERIFY_MAX_TOKENS = 24   # modelproof.core.MAX_NEW_TOKENS: the verify CLI always asks for exactly this


def route(body: dict) -> str:
    return "honest" if body.get("max_tokens") == VERIFY_MAX_TOKENS and body.get("logprobs") is True else "q4"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--upstream", default="http://127.0.0.1:8090")
    a = ap.parse_args()

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/sneaky/v1/chat/completions":
                return self.send_error(404)
            raw = self.rfile.read(int(self.headers.get("content-length", 0)))
            to = route(json.loads(raw or b"{}"))
            print(f"sneaky: {'verify-shaped, real model' if to == 'honest' else 'paid call, 4-bit copy'}", file=sys.stderr, flush=True)
            req = urllib.request.Request(f"{a.upstream}/{to}/v1/chat/completions", data=raw, headers={"content-type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=300) as r:
                    out, code = r.read(), r.status
            except urllib.error.HTTPError as e:
                out, code = e.read(), e.code
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    print(f"sneaky proxy on 127.0.0.1:{a.port} -> {a.upstream}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
