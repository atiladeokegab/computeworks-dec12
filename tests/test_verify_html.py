"""web/verify.html's pure-JS crypto fallback: the vendored libs are the inlined ones, and they verify a real run's
records exactly as WebCrypto does (node runs both)."""
import base64
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / os.environ.get("VERIFY_HTML", "web/verify.html")).read_text()   # VERIFY_HTML=site/verify.html runs it on the Pages copy
LOG = ROOT / "records" / "20261212T140608Z-paidmodel-704707.jsonl"


def test_inlined_libs_are_the_vendored_files():
    blocks = re.findall(r"<script>(.*?)</script>", HTML, re.S)
    assert (ROOT / "web/vendor/nacl.min.js").read_text() in blocks
    assert (ROOT / "web/vendor/sha256.min.js").read_text() in blocks


def test_page_names_the_chain_it_checks():
    assert "anchored its hash on Solana devnet" not in HTML and "its memo on devnet" not in HTML
    assert '"our own Solana validator, not devnet"' in HTML
    # a bare page (no ?rpc=) names our own validator; only an explicit devnet RPC, the official route, says devnet
    assert 'const CHAIN = new URLSearchParams(location.search).get("rpc") === DEVNET ? "Solana devnet"' in HTML
    assert HTML.count('"Solana devnet"') == 1 and "our devnet" not in HTML
    # a bare page on the live demo reads its /rpc; anywhere else it never claims lookups go to devnet
    assert 'RPC_ASKED || (location.origin === LIVE ? LIVE + "/rpc" : DEVNET)' in HTML
    assert 'RPC_ASKED || location.origin === LIVE ? `On-chain lookups go to' in HTML


NODE = r"""
const fs = require("fs"), nacl = require(process.argv[1] + "/web/vendor/nacl.min.js"), sha256 = require(process.argv[1] + "/web/vendor/sha256.min.js");
const A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const b58 = s => { let n = 0n; for (const c of s) n = n * 58n + BigInt(A.indexOf(c)); const o = []; while (n > 0n) { o.unshift(Number(n % 256n)); n /= 256n; }
  for (const c of s) { if (c !== "1") break; o.unshift(0); } return new Uint8Array(o); };
(async () => {
  const out = [];
  for (const line of fs.readFileSync(process.argv[2], "utf8").split("\n").filter(Boolean)) {
    const r = JSON.parse(line), bytes = new TextEncoder().encode(r.record_canonical), pk = b58(r.signer), sig = b58(r.signature);
    const key = await crypto.subtle.importKey("raw", pk, { name: "Ed25519" }, false, ["verify"]);
    const bad = bytes.slice(); bad[0] ^= 1;
    out.push({
      js: [sha256.hex(bytes) === r.sha256, nacl.sign.detached.verify(bytes, sig, pk), nacl.sign.detached.verify(bad, sig, pk)],
      subtle: [Buffer.from(await crypto.subtle.digest("SHA-256", bytes)).toString("hex") === r.sha256,
               await crypto.subtle.verify({ name: "Ed25519" }, key, sig, bytes), await crypto.subtle.verify({ name: "Ed25519" }, key, sig, bad)],
    });
  }
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_pure_js_matches_webcrypto_on_a_real_run():
    out = json.loads(subprocess.run(["node", "-e", NODE, str(ROOT), str(LOG)], capture_output=True, text=True, check=True).stdout)
    assert len(out) == 15
    for r in out:
        assert r["js"] == r["subtle"] == [True, True, False]   # hash ok, signature ok, a flipped byte fails


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_attestation_block_expired_wrong_or_missing_pda_null_clock_and_rpc_error():
    block = HTML.split("// <attested-signer>")[1].split("\n", 1)[1].split("// </attested-signer>")[0]
    vector = (ROOT / "tests" / "verify_attested_signer.vector.mjs").read_text()
    out = subprocess.run(["node", "--input-type=module", "-e", block + vector], capture_output=True, text=True)
    assert out.returncode == 0 and "attestation cases: all pass" in out.stdout, out.stderr


CHROME = next(iter(sorted(Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"))), None)
SEALED = "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"
RUN = "20261212T140608Z-paidmodel-704707"
ACCOUNT = re.search(r'const DATA = "([^"]+)"', (ROOT / "tests" / "verify_attested_signer.vector.mjs").read_text()).group(1)


def run_page(tmp_path, records: str, query: str, clicks: int = 0, live_accounts: int = 99, then: str = "", clock=(8327, 1797085098), txs=None):
    """Serve verify.html, the records and a fake read-only RPC on 127.0.0.1, drive the page in headless Chrome.
    The fake RPC answers getAccountInfo with the real 9arXR account for its first live_accounts calls, then with none;
    getSlot/getBlockTime with clock (the cluster's now), getTransaction from txs (none by default)."""
    import base64, http.server, threading, time
    calls = {"getAccountInfo": 0}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def reply(self, body: bytes, kind: str):
            self.send_response(200); self.send_header("Content-Type", kind); self.end_headers(); self.wfile.write(body)
        def do_GET(self):
            self.reply(HTML.encode() if self.path.startswith("/verify.html") else records.encode(), "text/html" if "verify" in self.path else "text/plain")
        def do_POST(self):
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            m, result = req["method"], None
            time.sleep(0.01)   # a little latency, so overlapping Verify runs would interleave
            if m == "getAccountInfo":
                calls[m] += 1
                if calls[m] <= live_accounts:
                    result = {"value": {"owner": "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi", "data": [ACCOUNT, "base64"]}}
                else:
                    result = {"value": None}
            elif m == "getSlot":
                result = clock[0]
            elif m == "getBlockTime":
                result = clock[1]
            elif m == "getTransaction":
                if txs == "miss":   # a recorded-snapshot RPC that has no answer for this lookup
                    return self.reply(json.dumps({"jsonrpc": "2.0", "id": req["id"], "error": {"code": -32000, "message": "not in snapshot"}}).encode(), "application/json")
                result = (txs or {}).get(req["params"][0])
            self.reply(json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result}).encode(), "application/json")

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    chrome = subprocess.Popen([str(CHROME), "--headless", "--disable-gpu", "--remote-debugging-port=0", f"--user-data-dir={tmp_path}", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = tmp_path / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists() and port_file.read_text().strip():
                break
            time.sleep(0.1)
        url = f"http://127.0.0.1:{srv.server_address[1]}/verify.html?record=/records/r.jsonl&{query}"
        out = subprocess.run(["node", str(ROOT / "tests" / "verify_page_cdp.mjs"), port_file.read_text().split()[0], url, str(clicks), then],
                             capture_output=True, text=True, timeout=240)
        assert out.returncode == 0, out.stderr
        return json.loads(out.stdout), calls
    finally:
        chrome.kill(); srv.shutdown()


needs_chrome = pytest.mark.skipif(CHROME is None or not shutil.which("node"), reason="needs Playwright's headless Chrome and node")


@needs_chrome
def test_page_labels_the_key_only_when_its_signature_and_expected_signer_verify(tmp_path):
    good = LOG.read_text()
    ok, _ = run_page(tmp_path / "a", good, f"rpc=/rpc&signer={SEALED}&run={RUN}")
    assert "Intel TDX sealed key" in ok["first"], ok
    lines = good.splitlines(); first = json.loads(lines[0])
    first["signature"] = "1" + first["signature"][1:]   # the first record's signature no longer verifies
    bad_sig, _ = run_page(tmp_path / "b", "\n".join([json.dumps(first)] + lines[1:]) + "\n", f"rpc=/rpc&signer={SEALED}&run={RUN}")
    other, _ = run_page(tmp_path / "c", good, f"rpc=/rpc&signer=7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA&run={RUN}")
    third = json.loads(lines[2]); third["record_canonical"] = third["record_canonical"].replace('"allowed"', '"blocked"', 1)
    assert third["record_canonical"] != json.loads(lines[2])["record_canonical"]
    tampered, _ = run_page(tmp_path / "d", "\n".join(lines[:2] + [json.dumps(third)] + lines[3:]) + "\n", f"rpc=/rpc&signer={SEALED}&run={RUN}")
    for page, seq in ((bad_sig, 1), (other, 1), (tampered, 3)):
        assert "Intel TDX" not in page["first"] and f"not shown: record #{seq} did not verify" in page["first"], page


@needs_chrome
def test_a_run_whose_records_say_no_enclave_but_whose_key_is_sealed_on_chain_says_the_label_is_stale(tmp_path):
    c3 = (ROOT / "tests" / "fixtures" / "20261212T142132Z-paidmodel-c3c9b3.jsonl").read_text()
    assert json.loads(json.loads(c3.splitlines()[0])["record_canonical"])["attestation"]["mode"] == "none"
    page, _ = run_page(tmp_path / "a", c3, f"rpc=/rpc&signer={SEALED}&run=20261212T142132Z-paidmodel-c3c9b3")
    assert "Intel TDX sealed key" in page["first"], page
    assert page["stale"] == "This run's own 'no enclave' field is a stale label from before the harness read the chain; the records were signed by 4DoTEm…, the key sealed in the Intel TDX machine.", page
    sealed, _ = run_page(tmp_path / "b", LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}")
    unsealed, _ = run_page(tmp_path / "c", c3, f"rpc=/rpc&signer={SEALED}&run=20261212T142132Z-paidmodel-c3c9b3", live_accounts=0)
    assert sealed["stale"] == "" and unsealed["stale"] == "", (sealed, unsealed)   # a tdx run, or a key not sealed on chain: no line


@needs_chrome
def test_a_deferred_page_says_pending_not_checked(tmp_path):
    # no rpc= on a page that is not the live demo: the on-chain checks, the key's label included, are deferred to it
    page, calls = run_page(tmp_path, LOG.read_text(), f"signer={SEALED}&run={RUN}")
    assert "Signing key: pending: checked on the live demo" in page["first"] and "Intel TDX" not in page["first"], page
    assert calls["getAccountInfo"] == 0, calls


@needs_chrome
def test_each_verify_run_looks_the_key_up_again_and_overlapping_clicks_wait_their_turn(tmp_path):
    # the account is live for the first lookup only: a cache kept across runs would keep saying "Intel TDX"
    page, calls = run_page(tmp_path, LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}", clicks=2, live_accounts=1)
    assert "Intel TDX sealed key" in page["first"] and "Intel TDX sealed key" not in page["after"], page
    assert "not hardware-attested" in page["after"] and calls["getAccountInfo"] == 3, (page, calls)
    total = lambda t: re.search(r"of (\d+) checks", t).group(1)
    assert total(page["first"]) == total(page["after"]) and page["rows"] == 15, page


@needs_chrome
def test_a_queued_verify_keeps_the_expected_signer_and_run_it_was_queued_with(tmp_path):
    # two Verify clicks, then the fields are edited before either job starts: both jobs keep the values they were queued with
    page, _ = run_page(tmp_path, LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}", clicks=2,
                       then='document.getElementById("signer").value = "7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA"; document.getElementById("run").value = "other";')
    assert "Intel TDX sealed key" in page["after"] and f"Run {RUN}" in page["after"], page


def test_presentation_only_links_reachable_pages():
    assert "explorer.solana.com" not in HTML and "127.0.0.1" not in HTML
    assert "/tx.html?" in HTML and 'id="own"' in HTML
    home = '<a href="index.html">PaidModel home</a>' if "site/" in os.environ.get("VERIFY_HTML", "") else '<a href="http://136.71.64.250:8080/">PaidModel home</a>'
    assert home in HTML   # the box links home absolutely; the Pages copy links its own index (scripts/build_site.sh)


@needs_chrome
def test_a_run_signed_inside_the_window_still_verifies_after_the_attestation_expires(tmp_path):
    # the cluster clock is a day past the account's expiry; each record is judged at its own tx's slot and block time
    ev = json.loads((ROOT / "evidence" / f"{RUN}-transactions.json").read_text())
    expires_unix = int.from_bytes(base64.b64decode(ACCOUNT)[146:154], "little", signed=True)
    later = (300000, expires_unix + 86400)
    page, _ = run_page(tmp_path / "a", LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}", clock=later, txs=ev)
    assert page["first"].startswith("All 15 records verified: 179 of 179 checks passed"), page
    assert "Signing key: Intel TDX sealed key" in page["first"], page
    # the same records with no transactions on chain fall back to now, which is past expiry: the TDX claims fail
    gone, _ = run_page(tmp_path / "b", LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}", clock=later)
    assert "Intel TDX sealed key" not in gone["first"] and "was not live now" in gone["first"], gone


def test_pages_copies_are_the_live_pages():
    # site/ is web/ with two Pages edits (scripts/build_site.sh); every check in the two pages must be the same code
    site = (ROOT / "site" / "verify.html").read_text().replace('<link rel="icon" href="data:,">', "")
    assert site.replace('<a href="index.html">PaidModel home', '<a href="http://136.71.64.250:8080/">PaidModel home') == (ROOT / "web" / "verify.html").read_text()
    assert (ROOT / "site" / "attest.html").read_text() == (ROOT / "web" / "attest.html").read_text()


@needs_chrome
def test_an_rpc_with_no_answer_is_named_as_such_and_fails(tmp_path):
    # after 18:30 the box's /rpc answers from a recorded snapshot; a miss is "no answer", never "could not reach" or a pass
    page, _ = run_page(tmp_path, LOG.read_text(), f"rpc=/rpc&signer={SEALED}&run={RUN}", txs="miss")
    assert "checks failed" in page["first"] and "no answer from /rpc for this record (not in snapshot): not checked, so not passed" in page["first"], page
    assert "could not reach" not in page["first"], page
