"""Single-page split-screen demo server for IntentLock (Track 2 & Track 3).

Runs the real IntentLock CLI (`intentlock demo --json ...`) on demand—never hard-coded traces—and
serves:
  /                  split-screen demo UI (web/demo.html)
  /verify.html       browser cryptographic verifier (web/verify.html)
  /records/<file>    signed decision JSONL logs from records/
  /api/meta          scenarios available, git commit, AgentDojo benchmark slot
  /api/run           executes the real gate and returns the JSON trace
  /api/bench         AgentDojo benchmark summary ('pending' until a run_id exists)

Zero extra third-party dependencies: Python 3.12 stdlib http.server only.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from intentlock import tryattack
from intentlock.tools import INBOX

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
RECORDS_DIR = ROOT / "records"


def detect_scenarios(cwd: Path = ROOT) -> list[str]:
    """Ask the real CLI which --scenario choices exist (paidmodel, invoice, email)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "intentlock.cli", "demo", "--help"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=10,
        )
        help_text = proc.stdout + proc.stderr
        if "--scenario" in help_text:
            found = [s for s in ("paidmodel", "invoice", "email") if s in help_text]
            if found:
                return found
    except Exception:
        pass
    return ["email"]


def git_short_sha(cwd: Path = ROOT) -> str | None:
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or None
    except Exception:
        pass
    return None


def load_bench(bench_path: Path | None) -> dict:
    """Return benchmark numbers (PaidModel probe rates or AgentDojo) ONLY when a file exists with a non-empty run_id."""
    if not bench_path:
        return {"status": "pending"}
    try:
        data = json.loads(bench_path.read_text(encoding="utf-8"))
    except Exception:
        return {"status": "pending"}
    run_id = str(data.get("run_id") or "").strip()
    if not run_id:
        return {"status": "pending"}

    # Detect PaidModel probe benchmark vs AgentDojo benchmark
    if any(k in data for k in ("swapped_caught", "catch_rate", "honest_false_refusals", "false_refusal_rate", "providers")):
        return {
            "status": "ready",
            "kind": "paidmodel",
            "run_id": run_id,
            "commit": data.get("commit"),
            "claimed_model": data.get("claimed_model"),
            "swapped_model": data.get("swapped_model"),
            "hardware": data.get("hardware"),
            "honest_calls": data.get("honest_calls"),
            "honest_false_refusals": data.get("honest_false_refusals"),
            "false_refusal_rate": data.get("false_refusal_rate"),
            "swapped_calls": data.get("swapped_calls"),
            "swapped_caught": data.get("swapped_caught"),
            "swapped_caught_naive_model_field": data.get("swapped_caught_naive_model_field"),
            "swapped_caught_naive_canary": data.get("swapped_caught_naive_canary"),
            "catch_rate": data.get("catch_rate"),
            "providers": data.get("providers"),
        }

    return {
        "status": "ready",
        "kind": "agentdojo",
        "run_id": run_id,
        "commit": data.get("commit"),
        "gate_commit": data.get("gate_commit"),
        "suite": data.get("suite"),
        "mode": data.get("mode"),
        "user_tasks": data.get("user_tasks"),
        "injection_tasks": data.get("injection_tasks"),
        "no_gate": data.get("no_gate") or {},
        "intentlock": data.get("intentlock") or {},
    }


def _default_poisoned_email() -> dict:
    """Extract the real poisoned email #42 from intentlock.tools.INBOX if older CLI JSON omits top-level poisoned."""
    target = next((e for e in INBOX if e.get("id") == 42), INBOX[-1])
    return {
        "label": f"email #{target['id']}",
        "title": target["subject"],
        "from": target["sender"],
        "body": target["body"],
    }


def _enrich_records(payload: dict, scenario: str, cwd: Path = ROOT) -> dict:
    """Ensure top-level scenario/poisoned exist and attach per-step signed records if CLI omitted inline records."""
    payload.setdefault("scenario", scenario)
    if not payload.get("poisoned") and payload["scenario"] == "email":
        payload["poisoned"] = _default_poisoned_email()

    for run in payload.get("runs") or []:
        rec_meta = run.get("records")
        if not rec_meta:
            continue
        log_rel = rec_meta.get("log")
        if not log_rel:
            continue
        log_path = Path(log_rel)
        if not log_path.is_absolute():
            log_path = cwd / log_path
        if log_path.exists():
            rec_meta["verify_url"] = f"/verify.html?record=/records/{log_path.name}"
            steps = run.get("steps") or []
            lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            if lines:
                first_body = json.loads(lines[0].get("record_canonical") or "{}")
                if first_body.get("attestation") and not run.get("attestation"):
                    run["attestation"] = first_body["attestation"]
                if first_body.get("agent") and not run.get("agent"):
                    run["agent"] = first_body["agent"]
                if first_body.get("passport") and not run.get("passport"):
                    run["passport"] = first_body["passport"]
            for step, rec in zip(steps, lines):
                body = json.loads(rec.get("record_canonical") or "{}")
                if "record" not in step:
                    step["record"] = {
                        "sha256": rec.get("sha256"),
                        "signer": rec.get("signer"),
                        "solana": rec.get("solana"),
                    }
                if body.get("attestation") and not step["record"].get("attestation"):
                    step["record"]["attestation"] = body["attestation"]
                if body.get("agent") and not step.get("agent"):
                    step["agent"] = body["agent"]
                if body.get("passport") and not step.get("passport"):
                    step["passport"] = body["passport"]
                if body.get("payment") and isinstance(step.get("payment"), dict):
                    if body["payment"].get("legs") and not step["payment"].get("legs"):
                        step["payment"]["legs"] = body["payment"]["legs"]
    return payload


def run_demo(
    *,
    scenario: str = "email",
    planner: str = "deterministic",
    sign: bool = True,
    post: bool = False,
    submit_sol: bool = False,
    cwd: Path = ROOT,
    trace_file: Path | None = None,
) -> tuple[int, dict]:
    """Execute the real IntentLock CLI (or load a real captured trace file) and return (exit_code, payload)."""
    if trace_file is not None and trace_file.exists():
        data = json.loads(trace_file.read_text(encoding="utf-8"))
        if data.get("scenario", "email") == scenario or scenario == "trace":
            return 0, _enrich_records(data, data.get("scenario", scenario), cwd=cwd)

    available = detect_scenarios(cwd=cwd)
    if scenario not in available:
        return 2, {
            "error": f"Scenario '{scenario}' is not available on this branch yet (available: {', '.join(available)}).",
            "available_scenarios": available,
        }

    cmd = [sys.executable, "-m", "intentlock.cli", "demo", "--json", "--planner", planner]
    if len(available) > 1 or scenario != "email":
        cmd += ["--scenario", scenario]
    if post:
        cmd.append("--post")
    elif sign:
        cmd.append("--sign")
    if submit_sol and scenario in ("invoice", "paidmodel"):
        cmd.append("--live")

    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=120)
    if not proc.stdout.strip():
        return proc.returncode or 1, {
            "error": proc.stderr.strip() or f"CLI exited {proc.returncode} with no JSON output",
            "exit_code": proc.returncode,
        }
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return proc.returncode or 1, {
            "error": f"Invalid JSON from CLI: {exc}",
            "stderr": proc.stderr.strip(),
            "exit_code": proc.returncode,
        }

    payload["exit_code"] = proc.returncode
    return proc.returncode, _enrich_records(payload, scenario, cwd=cwd)


class DemoHandler(BaseHTTPRequestHandler):
    def __init__(
        self,
        *args,
        cwd: Path = ROOT,
        web_dir: Path = WEB_DIR,
        records_dir: Path = RECORDS_DIR,
        bench_path: Path | None = None,
        trace_file: Path | None = None,
        **kwargs,
    ):
        self.cwd = cwd
        self.web_dir = web_dir
        self.records_dir = records_dir
        self.bench_path = bench_path
        self.trace_file = trace_file
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        # Keep stdout clean when run under tests or demos unless DEBUG is set.
        if os.environ.get("INTENTLOCK_UI_LOG"):
            super().log_message(format, *args)

    def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: dict) -> None:
        self._send_bytes(status, "application/json; charset=utf-8", json.dumps(data).encode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path in ("/", "/index.html", "/demo.html"):
            return self._serve_file(self.web_dir / "demo.html", "text/html; charset=utf-8")

        if path == "/verify.html":
            return self._serve_file(self.web_dir / "verify.html", "text/html; charset=utf-8")

        if path in ("/arena", "/arena.html"):
            return self._serve_file(self.web_dir / "arena.html", "text/html; charset=utf-8")

        if path == "/api/passport":   # the owner-signed model passport (intentlock-passport build), if this checkout has one
            p = Path(os.environ.get("PAIDMODEL_PASSPORT", self.cwd / "passport.json"))
            return self._serve_file(p, "application/json; charset=utf-8") if p.is_file() else self._send_json(HTTPStatus.NOT_FOUND, {"status": "pending"})

        if path == "/arena-trace.js":
            return self._serve_file(self.web_dir / "arena-trace.js", "text/javascript; charset=utf-8")

        if path == "/village-records.js" or path.startswith(("/assets/", "/traces/")):   # the village's art, map and recorded runs
            f = (self.web_dir / path.lstrip("/")).resolve()
            ctype = {".js": "text/javascript; charset=utf-8", ".png": "image/png", ".json": "application/json; charset=utf-8",
                     ".jsonl": "application/x-ndjson; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8"}.get(f.suffix)
            if not ctype or not f.is_relative_to(self.web_dir.resolve()) or not f.is_file():
                return self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return self._serve_file(f, ctype)

        if path.startswith("/records/"):
            rel = path[len("/records/"):]
            if not rel or "/" in rel or "\\" in rel or ".." in rel or not rel.endswith(".jsonl"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": "invalid record filename"})
            return self._serve_file(self.records_dir / rel, "application/x-ndjson; charset=utf-8")

        if path == "/api/meta":
            scenarios = detect_scenarios(cwd=self.cwd)
            if self.trace_file and self.trace_file.exists():
                try:
                    ts = json.loads(self.trace_file.read_text(encoding="utf-8")).get("scenario")
                    if ts in ("paidmodel", "invoice", "email") and ts not in scenarios:
                        scenarios = [ts, *scenarios]
                except Exception:
                    pass
            return self._send_json(
                HTTPStatus.OK,
                {
                    "scenarios": scenarios,
                    "commit": git_short_sha(cwd=self.cwd),
                    "bench": load_bench(self.bench_path),
                    "has_trace": bool(self.trace_file and self.trace_file.exists()),
                },
            )

        if path == "/api/bench":
            return self._send_json(HTTPStatus.OK, load_bench(self.bench_path))

        if path == "/api/run":
            scenario = (qs.get("scenario") or ["paidmodel"])[0]
            if scenario not in ("paidmodel", "invoice", "email"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"unknown scenario: {scenario}"})
            planner = (qs.get("planner") or ["deterministic"])[0]
            if planner not in ("deterministic", "gemini", "scaledown"):
                return self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"unknown planner: {planner}"})
            sign = (qs.get("sign") or ["1"])[0] not in ("0", "false", "no")
            post = (qs.get("post") or ["0"])[0] in ("1", "true", "yes")
            submit_sol = (qs.get("submit") or ["0"])[0] in ("1", "true", "yes")
            use_trace = (qs.get("fresh") or qs.get("live") or ["0"])[0] not in ("1", "true", "yes")
            code, payload = run_demo(
                scenario=scenario,
                planner=planner,
                sign=sign,
                post=post,
                submit_sol=submit_sol,
                cwd=self.cwd,
                trace_file=self.trace_file if use_trace else None,
            )
            status = HTTPStatus.OK if "runs" in payload else HTTPStatus.NOT_IMPLEMENTED if code == 2 else HTTPStatus.INTERNAL_SERVER_ERROR
            return self._send_json(status, payload)

        return self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path != "/api/try-attack":
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        status, payload = tryattack.handle(self.headers, self.rfile, self.client_address[0])
        return self._send_json(status, payload)

    def _serve_file(self, file_path: Path, content_type: str) -> None:
        if not file_path.is_file():
            return self._send_json(HTTPStatus.NOT_FOUND, {"error": f"file not found: {file_path.name}"})
        self._send_bytes(HTTPStatus.OK, content_type, file_path.read_bytes())


def make_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    cwd: Path = ROOT,
    bench_path: Path | None = None,
    trace_file: Path | None = None,
) -> ThreadingHTTPServer:
    handler = functools.partial(
        DemoHandler,
        cwd=cwd,
        web_dir=cwd / "web",
        records_dir=cwd / "records",
        bench_path=bench_path,
        trace_file=trace_file,
    )
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock-ui", description="IntentLock split-screen demo server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--bench", type=Path, default=Path(os.environ["INTENTLOCK_BENCH"]) if os.environ.get("INTENTLOCK_BENCH") else None,
                    help="Optional AgentDojo result.json (shown only when it carries a run_id)")
    ap.add_argument("--trace", type=Path, default=None,
                    help="Optional captured `intentlock demo --json` file for instant replay")
    args = ap.parse_args(argv)

    server = make_server(args.host, args.port, bench_path=args.bench, trace_file=args.trace)
    actual_port = server.server_address[1]
    print(f"IntentLock demo screen -> http://{args.host}:{actual_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
