"""Public face of the arena on pm-tdx: replay for everyone, a live run only with the presenter token.

  uv run python scripts/public_ui.py --host 0.0.0.0 --port 8080

Visitors get the arena, verify page, records and the recorded trace. /api/run with fresh/live/submit/post needs the token
(?token= or X-Presenter-Token) from PAIDMODEL_PRESENTER_TOKEN_FILE; one live run at a time; per-IP rate limit.
A live run that exits 0 becomes the trace everyone replays. Access log prints paths only, never query strings.
"""
from __future__ import annotations

import argparse
import hmac
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from collections import defaultdict, deque
from http import HTTPStatus
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from intentlock import ui  # noqa: E402

TOKEN_FILE = Path(os.environ.get("PAIDMODEL_PRESENTER_TOKEN_FILE", Path.home() / ".config/paidmodel/presenter.token"))
LIVE_KEYS = ("fresh", "live", "submit", "post")
RATE = 600   # requests per IP per minute: one verify page makes ~50 /rpc reads, and a venue shares one IP; shortcut: in-memory, per process, fine for one demo box
LIVE_TIMEOUT = 420
LIVE_LOCK = threading.Lock()
PINNED = False   # set by --trace in main()
LIVE_STARTED: list[float] = []   # monotonic start of the live run in progress, if any
def progress(records_dir: Path) -> dict:
    """Which beat a live run is on: the without-harness pass leaves no records; the gated pass writes one per decision."""
    if not LIVE_STARTED:
        return {"running": False}
    t0, wall0 = LIVE_STARTED[0], time.time() - (time.monotonic() - LIVE_STARTED[0])
    out = {"running": True, "elapsed_s": round(time.monotonic() - t0)}
    logs = [p for p in records_dir.glob("*-paidmodel-*.jsonl") if p.stat().st_mtime >= wall0]
    if not logs:
        return {**out, "beat": "pass 1: the same agent without the harness (checks every shop)", "records": 0}
    lines = max(logs, key=lambda p: p.stat().st_mtime).read_text().splitlines()
    last = json.loads(json.loads(lines[-1])["record_canonical"]) if lines else {}
    n = len(lines)   # spot checks land as their own records at random points, so label from the record, not a fixed list
    reason = str(last.get("reason") or "")[:90]
    return {**out, "records": n, "beat": "pass 2: the agent with the harness",
            "last": f"{last.get('tool')}: {last.get('decision')}" + (f" ({reason})" if reason else "")}
HITS: dict[str, deque] = defaultdict(deque)
HITS_LOCK = threading.Lock()


def allowed(ip: str, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    with HITS_LOCK:
        q = HITS[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE:
            return False
        q.append(now)
        return True


def is_presenter(given: str | None) -> bool:
    try:
        want = TOKEN_FILE.read_text().strip()
    except OSError:
        return False   # no token file: nobody can start a live run
    return bool(want and given) and hmac.compare_digest(given.encode(), want.encode())


def live_run(submit: bool, cwd: Path) -> tuple[int, dict]:
    """ui.run_demo's CLI call with a longer timeout: a full paidmodel run on the 4-core box takes about 130 s (ui's is 120 s)."""
    cmd = [sys.executable, "-m", "intentlock.cli", "demo", "--json", "--planner", "deterministic", "--scenario", "paidmodel", "--sign"]
    try:
        LIVE_STARTED[:] = [time.monotonic()]
        proc = subprocess.run(cmd + (["--live", "--post"] if submit else []), cwd=cwd, capture_output=True, text=True, timeout=LIVE_TIMEOUT)
        payload = json.loads(proc.stdout)
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        return 1, {"error": f"live run failed: {type(e).__name__}"}
    finally:
        LIVE_STARTED.clear()
    payload["exit_code"] = proc.returncode
    return proc.returncode, ui._enrich_records(payload, "paidmodel", cwd=cwd)


RPC_URL = os.environ.get("INTENTLOCK_RPC_URL") or os.environ.get("INTENTLOCK_RPC")
RPC_READS = {"getTransaction", "getSignatureStatuses", "getAccountInfo", "getSlot", "getBlockTime", "getGenesisHash", "getVersion",
             "getLatestBlockhash", "simulateTransaction"}   # simulate never lands a tx; judges run evidence/verify_app_binding.py through it
# pages served as-is from web/, next to ui.py's own routes
STATIC = {"/": "index.html", "/index.html": "index.html", "/attest": "attest.html", "/attest.html": "attest.html",
          "/tx": "tx.html", "/tx.html": "tx.html", "/tx-explorer.js": "tx-explorer.js", "/town3d.html": "town3d.html",
          "/town3d/town.js": "town3d/town.js", "/town3d/three.module.min.js": "town3d/three.module.min.js",
          "/evidence/solana.html": "evidence/solana.html", "/evidence/paygate.html": "evidence/paygate.html", "/walk-shots.js": "walk-shots.js", "/walk-shots-chain.js": "walk-shots-chain.js", "/architecture.html": "architecture.html"}   # static copy of main 873fe70 site/evidence/solana.html, links made box-relative
OWN_TX = re.compile(r"https://explorer\.solana\.com/tx/([1-9A-HJ-NP-Za-km-z]{32,90})\?cluster=custom&customUrl=[%\w.\-]*")


def public_links(payload: dict) -> dict:
    """Links a judge's laptop can open: Explorer's customUrl points at the box's 127.0.0.1 validator, so own-validator txs go to
    this box's tx.html (it reads via /rpc); devnet Explorer links stay. verify_url gets the signer, run and rpc it needs."""
    runs = payload.get("runs")
    if not isinstance(runs, list):
        return payload
    out = []
    for run in runs:
        rec = run.get("records") if isinstance(run, dict) else None
        run_id = rec.get("run_id", "") if isinstance(rec, dict) else ""
        run = json.loads(OWN_TX.sub(lambda m: f"/tx.html?{urlencode({'sig': m.group(1), 'run': run_id})}", json.dumps(run)))
        if isinstance(rec, dict) and run_id and not rec.get("verify_url"):   # older traces (704707) carry no verify_url
            run["records"]["verify_url"] = f"/verify.html?record=/records/{quote(run_id)}.jsonl"
        if isinstance(rec, dict) and str(run["records"].get("verify_url", "")).startswith("/verify.html?record=") and "&signer=" not in run["records"]["verify_url"]:
            run["records"]["verify_url"] += "&" + urlencode({"signer": rec.get("signer", ""), "run": run_id, "rpc": "/rpc"})
        out.append(run)
    return {**payload, "runs": out}
SNAPSHOT: dict | None = None   # --rpc-snapshot: /rpc answers come from this file only, never from a chain
RECORD: Path | None = None     # --rpc-record: every answer /rpc relays from the chain is saved to this file
REC_LOCK = threading.Lock()


def rpc_key(body: dict) -> str:
    """One request, minus its id: the method and its params, canonical."""
    return json.dumps([body.get("method"), body.get("params", [])], sort_keys=True, separators=(",", ":"))


def snapshot_answer(body: dict) -> bytes:
    """The recorded answer to this request, or a JSON-RPC error: a miss is never answered with a made-up result."""
    hit = SNAPSHOT["answers"].get(rpc_key(body))
    ans = {"result": hit["result"]} if hit is not None else {"error": {"code": -32001, "message": "not in snapshot"}}
    return json.dumps({"jsonrpc": "2.0", "id": body.get("id"), **ans}).encode()


def record_answer(body: dict, raw: bytes) -> None:
    """Save the chain's answer under its request (only real results; an error is not frozen)."""
    try:
        reply = json.loads(raw)
    except json.JSONDecodeError:
        return
    if not isinstance(reply, dict) or "result" not in reply:
        return
    with REC_LOCK:
        snap = json.loads(RECORD.read_text()) if RECORD.exists() else {"answers": {}}
        snap["answers"][rpc_key(body)] = {"result": reply["result"]}
        snap["recorded_at"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
        tmp = RECORD.with_suffix(".tmp")
        tmp.write_text(json.dumps(snap, sort_keys=True))
        tmp.replace(RECORD)


def snapshot_note() -> bytes:
    at = html.escape(SNAPSHOT.get("recorded_at", "an unknown time"))
    return (f'<p role="note" id="rpc-snapshot-note" style="margin:0;padding:6px 12px;font:13px/1.4 system-ui,sans-serif;'
            f'background:#fff8e1;color:#3a2f00;border-bottom:1px solid #e6d58a">Answers recorded from our own validator at {at}; '
            f'the validator is stopped to save disk; every signature is still checked in your browser.</p>'
            # the arena is a fixed full-window stage: there the note becomes a small badge just under its top bar
            '<script>(function(){function p(){var h=document.getElementById("hud"),n=document.getElementById("rpc-snapshot-note");'
            'if(h&&n)n.style.cssText+=";position:fixed;left:8px;max-width:300px;z-index:1;border:1px solid #e6d58a;border-radius:6px;font-size:12px;top:"'
            '+(h.getBoundingClientRect().bottom+6)+"px"}addEventListener("load",p);addEventListener("resize",p)})()</script>').encode()


CTYPE = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8", ".png": "image/png"}


class PublicHandler(ui.DemoHandler):
    def do_POST(self):  # noqa: N802
        """POST /rpc: read-only JSON-RPC to the harness's chain, so verify.html?rpc=/rpc works when it is our own validator."""
        if not allowed(self.client_address[0]):
            return self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "slow down"})
        if urlparse(self.path).path != "/rpc":
            return super().do_POST()   # /api/try-attack (zeus/play) keeps its own limits
        n = int(self.headers.get("Content-Length") or 0)
        if n > 8192:
            return self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "body over 8 KB"})
        try:
            body = json.loads(self.rfile.read(n))
        except json.JSONDecodeError:
            return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "bad json"})
        if not isinstance(body, dict) or body.get("method") not in RPC_READS:
            return self._send_json(HTTPStatus.FORBIDDEN, {"error": "read-only methods only"})
        if SNAPSHOT is not None:
            return self._send_bytes(HTTPStatus.OK, "application/json", snapshot_answer(body))
        if not RPC_URL:
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "no chain configured"})
        req = urllib.request.Request(RPC_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
        except OSError:
            return self._send_json(HTTPStatus.BAD_GATEWAY, {"error": "chain unreachable"})
        if RECORD is not None:
            record_answer(body, raw)
        return self._send_bytes(HTTPStatus.OK, "application/json", raw)

    def _send_bytes(self, status, content_type, body):
        """In snapshot mode every page that reads our validator says its answers are recorded, and when."""
        if SNAPSHOT is not None and content_type.startswith("text/html") and b"/rpc" in body:
            body = re.sub(rb"<body[^>]*>|</style>", lambda m: m.group(0) + snapshot_note(), body, count=1)   # most pages omit <body>
        return super()._send_bytes(status, content_type, body)

    def do_OPTIONS(self):  # noqa: N802  a cross-origin verify page preflights its JSON POST to /rpc
        if not allowed(self.client_address[0]):
            return self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "slow down"})
        if urlparse(self.path).path != "/rpc":
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format, *args):  # noqa: A002
        sys.stderr.write(f"{time.strftime('%H:%M:%S')} {self.client_address[0]} {self.command} {urlparse(self.path).path}\n")

    def log_request(self, code="-", size="-"):
        sys.stderr.write(f"{time.strftime('%H:%M:%S')} {self.client_address[0]} {self.command} {urlparse(self.path).path} {code}\n")

    def end_headers(self):
        if urlparse(self.path).path == "/rpc" or self.path.startswith("/records/"):   # public read-only data: verify pages hosted elsewhere may read it
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")   # the presenter URL carries the token; never leak it outbound
        super().end_headers()

    def _static(self, path: str) -> Path | None:
        """The landing, attestation and explorer pages, and evidence/*.json read-only (the explorer's fallback)."""
        if path in STATIC:
            return self.web_dir / STATIC[path]
        if path.startswith("/evidence/"):
            root = (ui.ROOT / "evidence").resolve()
            f = (root / path.removeprefix("/evidence/")).resolve()
            return f if f.is_relative_to(root) and f.suffix == ".json" else root / "missing.json"
        if path.startswith("/img/"):   # the landing's stills: .png only, from web/img only
            root = (self.web_dir / "img").resolve()
            f = (root / path.removeprefix("/img/")).resolve()
            return f if f.is_relative_to(root) and f.suffix == ".png" else root / "missing.png"
        return None

    def _send_json(self, status, data):
        return super()._send_json(status, public_links(data) if urlparse(self.path).path == "/api/run" else data)

    def do_HEAD(self):  # noqa: N802  the landing page HEADs /attest.html to decide what to show
        f = self._static(urlparse(self.path).path) or (self.web_dir / urlparse(self.path).path.lstrip("/")).resolve()
        ok = f.is_file() and f.is_relative_to(ui.ROOT.resolve()) and f.suffix in CTYPE
        self.send_response(HTTPStatus.OK if ok else HTTPStatus.NOT_FOUND)
        self.send_header("Content-Type", CTYPE.get(f.suffix, "text/plain") if ok else "text/plain")
        self.end_headers()

    def do_GET(self):  # noqa: N802
        if not allowed(self.client_address[0]):
            return self._send_json(HTTPStatus.TOO_MANY_REQUESTS, {"error": "slow down"})
        url = urlparse(self.path)
        f = self._static(url.path)
        if f:
            return self._serve_file(f, CTYPE[f.suffix]) if f.is_file() else self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        if url.path == "/api/progress":   # the presenter watches this during a 2-4 min live run
            return self._send_json(HTTPStatus.OK, progress(self.records_dir))
        if url.path != "/api/run":
            return super().do_GET()
        qs = parse_qs(url.query)
        wants_live = any((qs.get(k) or ["0"])[0] in ("1", "true", "yes") for k in LIVE_KEYS)
        if not wants_live:
            if not (self.trace_file and self.trace_file.exists()):
                return self._send_json(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "no recorded run yet"})
            return super().do_GET()   # base serves the recorded trace when fresh/live are off
        if not is_presenter(self.headers.get("X-Presenter-Token") or (qs.get("token") or [None])[0]):
            return self._send_json(HTTPStatus.FORBIDDEN, {"error": "live runs are for the presenter; this page replays a recorded run"})
        if not LIVE_LOCK.acquire(blocking=False):
            return self._send_json(HTTPStatus.CONFLICT, {"error": "a live run is already in progress"})
        try:
            t0 = time.monotonic()
            code, payload = live_run((qs.get("submit") or ["0"])[0] in ("1", "true", "yes"), self.cwd)
            payload["wall_seconds"] = round(time.monotonic() - t0, 1)
            sys.stderr.write(f"live run exit {code} in {payload['wall_seconds']} s\n")
            submitted = (qs.get("submit") or ["0"])[0] in ("1", "true", "yes")
            if "runs" in payload and submitted and code in (0, 4):   # only on-chain runs replace the replay: 0 confirmed, 4 caught after one payment (sneaky)
                out = self.cwd / "web" / "traces" / f"live-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.json"
                out.write_text(json.dumps(payload))
                if not PINNED:   # --trace pins the replay: a live run is shown by its own verify link, never by swapping /api/run
                    self.server.RequestHandlerClass.keywords["trace_file"] = out   # later visitors replay this run
            return self._send_json(HTTPStatus.OK if "runs" in payload else HTTPStatus.INTERNAL_SERVER_ERROR, payload)
        finally:
            LIVE_LOCK.release()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--trace", type=Path, help="recorded run to replay (default: newest web/traces/*.json)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--rpc-snapshot", type=Path, help="answer /rpc only from this recorded file (the validator may be stopped)")
    mode.add_argument("--rpc-record", type=Path, help="save every answer /rpc relays from the chain to this file")
    args = ap.parse_args()
    global PINNED, SNAPSHOT, RECORD
    PINNED = args.trace is not None
    SNAPSHOT = json.loads(args.rpc_snapshot.read_text()) if args.rpc_snapshot else None
    RECORD = args.rpc_record
    traces = ui.ROOT / "web" / "traces"   # prefer this box's own live runs: git pull also brings newer-mtime traces from other hosts
    trace = args.trace or max(list(traces.glob("live-*.json")) or list(traces.glob("*.json")), key=lambda p: p.stat().st_mtime, default=None)
    srv = ui.make_server(args.host, args.port, bench_path=Path(os.environ["INTENTLOCK_BENCH"]) if os.environ.get("INTENTLOCK_BENCH") else None,
                         trace_file=trace)
    srv.RequestHandlerClass = __import__("functools").partial(PublicHandler, **srv.RequestHandlerClass.keywords)
    print(f"public arena on http://{args.host}:{args.port}/arena replaying {trace}", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    assert allowed("t", 0) and is_presenter(None) is False   # self-check: rate limiter admits, no token never passes
    HITS.clear()
    sys.exit(main())
