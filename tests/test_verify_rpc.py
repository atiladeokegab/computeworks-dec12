"""web/verify.html ?rpc=: every chain lookup goes to the RPC the link names (a same-origin path or an http(s) URL);
no ?rpc= keeps devnet. Runs the page's own pickRpc in node."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

PAGE = (Path(__file__).resolve().parent.parent / "web" / "verify.html").read_text()
DEVNET = "https://api.devnet.solana.com"


def pick(p, base="http://136.71.64.250:8080/verify.html?record=x"):
    fn = re.search(r"function pickRpc\(p, base\) \{.*?\n\}", PAGE, re.S).group(0)
    js = f"const DEVNET = {json.dumps(DEVNET)};\n{fn}\nconsole.log(pickRpc({json.dumps(p)}, {json.dumps(base)}))"
    return subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("p,want", [
    (None, DEVNET),
    ("", DEVNET),
    ("/rpc", "http://136.71.64.250:8080/rpc"),
    ("http://127.0.0.1:8899", "http://127.0.0.1:8899/"),
    ("https://api.devnet.solana.com", DEVNET + "/"),
    ("javascript:alert(1)", DEVNET),
    ("data:text/plain,x", DEVNET),
])
def test_rpc_param_picks_the_chain(p, want):
    assert pick(p) == want


def test_every_lookup_and_the_explorer_link_use_the_picked_rpc():
    assert PAGE.count("fetch(RPC") == 1 and "api.devnet.solana.com" not in PAGE.replace('DEVNET = "https://api.devnet.solana.com"', "")
    assert 'RPC === DEVNET ? "cluster=devnet" : "cluster=custom&customUrl=" + encodeURIComponent(RPC)' in PAGE
