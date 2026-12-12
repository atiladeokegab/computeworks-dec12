"""web/verify.html's pure-JS crypto fallback: the vendored libs are the inlined ones, and they verify a real run's
records exactly as WebCrypto does (node runs both)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "web" / "verify.html").read_text()
LOG = ROOT / "records" / "20261212T140608Z-paidmodel-704707.jsonl"


def test_inlined_libs_are_the_vendored_files():
    blocks = re.findall(r"<script>(.*?)</script>", HTML, re.S)
    assert (ROOT / "web/vendor/nacl.min.js").read_text() in blocks
    assert (ROOT / "web/vendor/sha256.min.js").read_text() in blocks


def test_page_names_the_chain_it_checks():
    assert "anchored its hash on Solana devnet" not in HTML and "its memo on devnet" not in HTML
    assert '"our own Solana validator, not devnet"' in HTML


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


def test_presentation_only_links_reachable_pages():
    assert "explorer.solana.com" not in HTML and "127.0.0.1" not in HTML
    assert "/tx.html?" in HTML and 'id="own"' in HTML
