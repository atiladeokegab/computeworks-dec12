"""public_ui --rpc-snapshot: /rpc answers only from answers recorded from our own validator, so the validator can be
stopped and every page and the CLI still verify. A miss is a JSON-RPC error, never a made-up answer; writes stay 403."""
import http.server
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SNAP = ROOT / "snapshots" / "rpc.json"
RUN = "20261212T140608Z-paidmodel-704707"
SIGNER = "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"
LOG = ROOT / "records" / f"{RUN}.jsonl"
TRACE = ROOT / "web" / "traces" / "paidmodel-sealed-20261212T140608Z-paidmodel-704707-src-devin2-chain-bf673f8.json"
CHROME = next(iter(sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))), None)
needs_chrome = pytest.mark.skipif(CHROME is None or not shutil.which("node"), reason="needs Playwright's headless Chrome and node")

spec = importlib.util.spec_from_file_location("public_ui_snap", ROOT / "scripts" / "public_ui.py")
public_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_ui)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def box():
    """The public box in snapshot mode; its chain URL points at a port nothing listens on (the validator is stopped)."""
    port = free_port()
    env = {**os.environ, "INTENTLOCK_RPC_URL": "http://127.0.0.1:9"}
    p = subprocess.Popen([sys.executable, "scripts/public_ui.py", "--port", str(port), "--rpc-snapshot", str(SNAP), "--trace", str(TRACE)],
                         cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "/verify.html", timeout=2)
                break
            except OSError:
                assert p.poll() is None, "public_ui exited: no --rpc-snapshot?"
                time.sleep(0.1)
        yield url
    finally:
        p.kill()


def post(url: str, method: str, params: list) -> tuple[int, dict]:
    req = urllib.request.Request(url + "/rpc", json.dumps({"jsonrpc": "2.0", "id": 41, "method": method, "params": params}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_a_recorded_request_gets_the_recorded_answer_with_the_validator_down(box):
    recorded = json.loads(SNAP.read_text())["answers"][json.dumps(["getSlot", [{"commitment": "confirmed"}]], separators=(",", ":"))]["result"]
    assert post(box, "getSlot", [{"commitment": "confirmed"}]) == (200, {"jsonrpc": "2.0", "id": 41, "result": recorded})


def test_a_miss_is_a_json_rpc_error_never_a_made_up_answer(box):
    status, reply = post(box, "getSlot", [{"commitment": "finalized"}])
    assert status == 200 and "result" not in reply and reply["error"]["message"] == "not in snapshot" and reply["id"] == 41


def test_writes_stay_forbidden(box):
    assert post(box, "sendTransaction", ["AQ=="])[0] == 403
    assert post(box, "requestAirdrop", [SIGNER, 1])[0] == 403


def test_pages_that_read_the_validator_say_their_answers_are_recorded(box):
    at = json.loads(SNAP.read_text())["recorded_at"]
    for page in ("/", "/verify.html", "/arena.html", "/tx.html", "/attest.html", "/evidence/solana.html"):
        text = urllib.request.urlopen(box + page, timeout=10).read().decode()
        assert f"Answers recorded from our own validator at {at}; the validator is stopped to save disk; every signature is still checked in your browser." in text, page
        assert text.count('id="rpc-snapshot-note"') == 1, page
    assert "rpc-snapshot-note" not in urllib.request.urlopen(box + "/town3d.html", timeout=10).read().decode()   # it reads no chain


def cli_verify(box: str, log: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", "import sys; from intentlock.chain import main; sys.exit(main(sys.argv[1:]))",
                           "verify", str(log), "--rpc", box + "/rpc", "--expect-signer", SIGNER, "--expect-run", RUN],
                          cwd=ROOT, capture_output=True, text=True, timeout=240)


def tampered(tmp_path: Path) -> Path:
    """Record #3 says something it did not: the decision flips. Its hash and signature no longer match."""
    lines = LOG.read_text().splitlines()
    rec = json.loads(lines[2])
    canon = json.loads(rec["record_canonical"])
    canon["decision"] = "blocked" if canon["decision"] == "allowed" else "allowed"
    rec["record_canonical"] = json.dumps(canon, sort_keys=True, separators=(",", ":"))
    lines[2] = json.dumps(rec)
    out = tmp_path / f"{RUN}.jsonl"
    out.write_text("\n".join(lines) + "\n")
    return out


def test_cli_verifies_the_sealed_run_from_the_snapshot(box):
    r = cli_verify(box, LOG)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    assert "FAIL" not in r.stdout


def test_cli_still_fails_a_tampered_record_from_the_snapshot(box, tmp_path):
    r = cli_verify(box, tampered(tmp_path))
    assert r.returncode == 1 and "FAIL" in r.stdout


def browser_verify(tmp_path: Path, url: str) -> dict:
    chrome = subprocess.Popen([str(CHROME), "--headless", "--disable-gpu", "--remote-debugging-port=0", f"--user-data-dir={tmp_path / 'prof'}", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = tmp_path / "prof" / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists() and port_file.read_text().strip():
                break
            time.sleep(0.1)
        out = subprocess.run(["node", str(ROOT / "tests" / "verify_page_cdp.mjs"), port_file.read_text().split()[0], url, "0"],
                             capture_output=True, text=True, timeout=240)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout)
    finally:
        chrome.kill()


@needs_chrome
def test_browser_verifies_179_of_179_from_the_snapshot(box, tmp_path):
    out = browser_verify(tmp_path, f"{box}/verify.html?record=/records/{RUN}.jsonl&signer={SIGNER}&run={RUN}&rpc=/rpc")
    assert "179 of 179 checks passed" in out["first"] and "Intel TDX sealed key" in out["first"], out


@needs_chrome
def test_browser_still_fails_a_tampered_record_from_the_snapshot(box, tmp_path):
    body = tampered(tmp_path).read_bytes()

    class H(http.server.BaseHTTPRequestHandler):   # serves only the tampered record, with CORS, so the box's verify page can fetch it
        def log_message(self, *a): pass
        def do_GET(self):
            self.send_response(200); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Content-Type", "text/plain")
            self.end_headers(); self.wfile.write(body)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        rec = f"http://127.0.0.1:{srv.server_address[1]}/{RUN}.jsonl"
        out = browser_verify(tmp_path, f"{box}/verify.html?record={rec}&signer={SIGNER}&run={RUN}&rpc=/rpc")
    finally:
        srv.shutdown()
    assert "179 of 179" not in out["first"] and "failed" in out["first"], out


def test_record_mode_saves_real_answers_only_and_snapshot_mode_replays_them(tmp_path, monkeypatch):
    monkeypatch.setattr(public_ui, "RECORD", tmp_path / "snap.json")
    public_ui.record_answer({"jsonrpc": "2.0", "id": 3, "method": "getSlot", "params": []}, b'{"jsonrpc":"2.0","id":3,"result":512}')
    public_ui.record_answer({"jsonrpc": "2.0", "id": 4, "method": "getVersion", "params": []}, b'{"jsonrpc":"2.0","id":4,"error":{"code":-1}}')
    snap = json.loads((tmp_path / "snap.json").read_text())
    assert list(snap["answers"]) == ['["getSlot",[]]'] and snap["recorded_at"].endswith(" UTC")
    monkeypatch.setattr(public_ui, "SNAPSHOT", snap)
    assert json.loads(public_ui.snapshot_answer({"id": 9, "method": "getSlot", "params": []})) == {"jsonrpc": "2.0", "id": 9, "result": 512}
    assert json.loads(public_ui.snapshot_answer({"id": 9, "method": "getVersion", "params": []}))["error"]["message"] == "not in snapshot"
