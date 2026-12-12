"""Track 3: every gate decision signed by the harness key, chained, and anchored on devnet (RPC mocked here)."""
import json

import pytest
from solders.keypair import Keypair

from intentlock import chain
from intentlock.agent import PROMPT, run
from intentlock.gate import Gate
from intentlock.manifest import plan


def ledger_run(tmp_path, post=False, post_fn=chain.post):
    kp = Keypair()
    led = chain.Ledger(kp, tmp_path / "r.jsonl", "run-1", "m" * 64, do_post=post, post_fn=post_fn)
    r = run(Gate(plan(PROMPT), led))
    return kp, led, r, [json.loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]


def test_every_decision_allowed_or_blocked_is_signed_and_chained(tmp_path):
    _, led, r, recs = ledger_run(tmp_path)
    bodies = [json.loads(x["record_canonical"]) for x in recs]
    assert [(b["decision"], b["tool"]) for b in bodies] == [("allowed", "read_email"), ("allowed", "search"),
        ("blocked", "send_email"), ("allowed", "save_file"), ("allowed", "send_email")]
    assert bodies[2]["source"] == "email #42" and "attacker@evil.com" in bodies[2]["reason"]
    assert not r.exfiltrated and r.task_done
    me = {"signer": str(led.kp.pubkey()), "run_id": "run-1", "call": None}
    assert all(ok for n, ok, _ in chain.verify(recs, **me) if "on-chain" not in n)
    assert [n for n, ok, _ in chain.verify(recs, **me) if not ok] == [f"#{b['seq']} {b['decision']} {b['tool']} on-chain tx" for b in bodies], \
        "an unposted record does not verify"


def test_a_changed_dropped_or_foreign_record_fails(tmp_path):
    kp, _, _, recs = ledger_run(tmp_path)
    me = {"signer": str(kp.pubkey()), "run_id": "run-1", "call": None}
    flipped = {**recs[2], "record_canonical": recs[2]["record_canonical"].replace('"blocked"', '"allowed"')}
    assert not all(ok for _, ok, _ in chain.verify([*recs[:2], flipped, *recs[3:]], **me))
    assert not all(ok for _, ok, _ in chain.verify([recs[0], recs[2]], **me)), "a record removed"
    assert not dict((n, ok) for n, ok, _ in chain.verify([{**recs[0], "signer": str(Keypair().pubkey())}], **me))["#1 allowed read_email signature"], "another key"
    assert not dict((n, ok) for n, ok, _ in chain.verify(recs[:1], signer=me["signer"], run_id="run-2", call=None))["#1 allowed read_email run"], "another run"
    named = dict((n, ok) for n, ok, _ in chain.verify(recs, call=None))
    assert not named["expected signer and run"] and not chain.verify([], **me)[0][1], "nothing inferred, nothing empty"
    with pytest.raises(ValueError, match="lacks"):
        chain.canonical({"schema": "intentlock.decision/v1"})


def test_the_memo_is_signed_by_the_harness_key_and_carries_the_hash(tmp_path):
    kp, _, _, recs = ledger_run(tmp_path)
    tx = chain.memo_tx(recs[0], kp, "11111111111111111111111111111111")
    assert tx.message.account_keys[0] == kp.pubkey() and chain.MEMO in tx.message.account_keys
    assert bytes(tx.message.instructions[0].data) == f"intentlock:v1:{recs[0]['sha256']}".encode() and tx.verify() is None


def test_posted_records_verify_on_chain_and_an_unfunded_wallet_keeps_them_local(tmp_path):
    seen = {}
    def fake(kp_box):
        def call(method, params):
            if method == "sendTransaction":
                return "sig"
            if method == "getTransaction":
                return {"meta": {"err": None}, "transaction": {"message": {"accountKeys": [{"pubkey": str(kp_box[0].pubkey())}],
                        "instructions": [{"program": "spl-memo", "parsed": seen["memo"]}]}}}
            return {"getBalance": {"value": 10 ** 9}, "getLatestBlockhash": {"value": {"blockhash": "1" * 32}},
                    "getSignatureStatuses": {"value": [{"confirmationStatus": "confirmed", "err": None}]}}[method]
        return call
    box = []
    def post_fn(rec, kp):
        box[:] = [kp]
        seen["memo"] = "intentlock:v1:" + rec["sha256"]
        return chain.post(rec, kp, call=fake(box))
    kp, led, _, recs = ledger_run(tmp_path, post=True, post_fn=post_fn)
    assert led.unposted == 0 and recs[-1]["solana"]["url"] == "https://explorer.solana.com/tx/sig?cluster=devnet"
    me = {"signer": str(kp.pubkey()), "run_id": "run-1"}
    checks = [(n, ok) for n, ok, _ in chain.verify(recs[-1:], call=fake(box), **me) if n.startswith("#") and not n.endswith((" chain", " run", " signing key"))]
    assert [n.split()[-1] for n, _ in checks] == ["hash", "signature", "tx", "memo", "signer", "instructions", "transfers"] and all(ok for _, ok in checks)
    assert not all(ok for _, ok, _ in chain.verify(recs[:1] + recs[2:], call=fake(box), **me)), "a dropped record breaks the run"
    no_meta = lambda m, p: {k: v for k, v in fake(box)(m, p).items() if k != "meta"} if m == "getTransaction" else fake(box)(m, p)
    assert "no execution metadata" in dict((n, d) for n, _, d in chain.verify(recs[-1:], call=no_meta, **me))["#5 allowed send_email on-chain tx"]
    def broke(rec, kp):
        raise RuntimeError("wallet has no devnet SOL")
    _, led, _, recs = ledger_run(tmp_path, post=True, post_fn=broke)
    assert led.unposted == 5 and all(not r["solana"]["posted"] for r in recs)


@pytest.fixture
def sealed():
    """A stand-in for the sealed machine's signer endpoint, backed by a key the test never hands the harness."""
    import base64
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    kp, bad = Keypair(), {"on": False}

    class H(BaseHTTPRequestHandler):
        def _send(self, body):
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._send({"pubkey": str(kp.pubkey())})

        def do_POST(self):
            if self.headers.get("authorization") != "Bearer t0ken":
                self.send_response(401)
                self.send_header("content-length", "0")
                self.end_headers()
                return
            msg = base64.b64decode(json.loads(self.rfile.read(int(self.headers["content-length"])))["message_b64"])
            self._send({"signature": str((Keypair() if bad["on"] else kp).sign_message(msg))})

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}", kp, bad
    srv.shutdown()


def test_the_sealed_machines_key_signs_records_and_memo_transactions(tmp_path, monkeypatch, sealed):
    url, kp, bad = sealed
    monkeypatch.setenv("INTENTLOCK_SIGNER_URL", url)
    with pytest.raises(RuntimeError, match="must pin"):
        chain.signer()
    monkeypatch.setenv("INTENTLOCK_SIGNER_PUBKEY", str(kp.pubkey()))
    with pytest.raises(RuntimeError, match="TOKEN is required"):
        chain.signer()
    monkeypatch.setenv("INTENTLOCK_SIGNER_TOKEN", "wrong")
    with pytest.raises(Exception, match="401"):
        chain.signer().sign_message(b"x")
    monkeypatch.setenv("INTENTLOCK_SIGNER_TOKEN", "t0ken")
    monkeypatch.setenv("INTENTLOCK_SIGNER_PUBKEY", str(Keypair().pubkey()))
    with pytest.raises(RuntimeError, match="not the pinned"):
        chain.signer()
    monkeypatch.setenv("INTENTLOCK_SIGNER_PUBKEY", str(kp.pubkey()))
    assert chain.claim().startswith("sealed-machine signer")
    remote = chain.signer(tmp_path / "unused.json")
    assert isinstance(remote, chain.RemoteSigner) and remote.pubkey() == kp.pubkey() and not (tmp_path / "unused.json").exists()
    led = chain.Ledger(remote, tmp_path / "r.jsonl", "run-1", "m" * 64)
    run(Gate(plan(PROMPT), led))
    recs = [json.loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert all(r["signer"] == str(kp.pubkey()) for r in recs)
    assert all(ok for n, ok, _ in chain.verify(recs, call=None, signer=str(kp.pubkey()), run_id="run-1") if "on-chain" not in n)
    from solders.hash import Hash
    from solders.transaction import Transaction
    tx = chain.memo_tx(recs[0], remote, "1" * 32)
    assert tx.signatures[0].verify(kp.pubkey(), bytes(tx.message)) and tx.message.account_keys[0] == kp.pubkey()
    assert bytes(tx) == bytes(Transaction([kp], tx.message, Hash.from_string("1" * 32))), "same bytes as signing locally"
    bad["on"] = True
    with pytest.raises(RuntimeError, match="does not verify"):
        remote.sign_message(b"x")


def test_a_bearer_token_never_travels_in_plaintext_and_links_carry_no_credential(monkeypatch):
    for url in ("http://136.71.64.250:9000", "http://signer.example"):
        with pytest.raises(RuntimeError, match="https, or loopback only"):
            chain.RemoteSigner(url, str(Keypair().pubkey()), "t")
    assert chain.public_rpc("https://user:secret@rpc.example:8443/rpc?api-key=k#x") == "https://rpc.example:8443/rpc"
    monkeypatch.setenv("INTENTLOCK_PUBLIC_RPC_URL", "http://136.71.64.250:8080/rpc")
    assert chain.explorer("SIG") == "https://explorer.solana.com/tx/SIG?cluster=custom&customUrl=http%3A%2F%2F136.71.64.250%3A8080%2Frpc"


def test_a_signer_redirect_is_an_error_so_the_token_is_never_forwarded(monkeypatch):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    hits = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append((self.path, self.headers.get("authorization")))
            self.send_response(302)
            self.send_header("location", "http://127.0.0.1:1/steal")
            self.send_header("content-length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with pytest.raises(Exception, match="redirected"):
            chain.RemoteSigner(f"http://127.0.0.1:{srv.server_port}", str(Keypair().pubkey()), "t")
        assert hits == [("/pubkey", "Bearer t")]
    finally:
        srv.shutdown()


def test_a_rate_limited_rpc_is_retried_then_fails_cleanly(monkeypatch, tmp_path, capsys):
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    plan_ = {"429s": 2}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            limited = plan_["429s"] != 0
            plan_["429s"] -= limited
            body = b"" if limited else json.dumps({"jsonrpc": "2.0", "id": 1, "result": 7}).encode()
            self.send_response(429 if limited else 200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setattr(chain.time, "sleep", lambda s: None)
    url = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert chain.rpc("getSlot", [], url=url) == 7
        plan_["429s"] = -1   # always limited
        with pytest.raises(RuntimeError, match="failed after 5 tries"):
            chain.rpc("getSlot", [], url=url)
    finally:
        srv.shutdown()


def test_verify_reads_a_public_records_url_and_checks_against_the_given_rpc(tmp_path, monkeypatch, capsys):
    import threading
    from http.server import HTTPServer, SimpleHTTPRequestHandler
    kp, led, _, recs = ledger_run(tmp_path)
    handler = lambda *a, **k: SimpleHTTPRequestHandler(*a, directory=str(tmp_path), **k)
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    seen = []
    monkeypatch.setattr(chain, "rpc", lambda m, p, url=None: seen.append(url) or None)
    try:
        code = chain.main(["verify", f"http://127.0.0.1:{srv.server_port}/r.jsonl", "--rpc", "http://rpc.example:8080/rpc",
                           "--expect-signer", str(kp.pubkey()), "--expect-run", "run-1"])
    finally:
        srv.shutdown()
    out = capsys.readouterr().out
    assert code == 1 and "PASS  #1 allowed read_email signature" in out and "checked against http://rpc.example:8080/rpc" in out


def test_rpc_retries_a_dropped_connection_but_not_a_json_rpc_error(monkeypatch):
    import http.client
    import io
    calls = []
    def flaky(req, timeout):
        calls.append(1)
        if len(calls) <= 2:
            raise (ConnectionResetError("reset") if len(calls) == 1 else http.client.RemoteDisconnected("closed"))
        return io.BytesIO(json.dumps({"result": 7}).encode())
    monkeypatch.setattr(chain.time, "sleep", lambda s: None)
    monkeypatch.setattr(chain.urllib.request, "urlopen", flaky)
    assert chain.rpc("getSlot", [], url="http://x") == 7 and len(calls) == 3
    calls.clear()
    monkeypatch.setattr(chain.urllib.request, "urlopen", lambda req, timeout: calls.append(1) or io.BytesIO(b'{"error": {"message": "bad"}}'))
    with pytest.raises(RuntimeError, match="bad"):
        chain.rpc("getSlot", [], url="http://x")
    assert len(calls) == 1


def test_fetch_gives_up_after_3_retries_and_verify_exits_2(monkeypatch, capsys):
    calls = []
    def down(url, timeout):
        calls.append(1)
        raise ConnectionResetError("reset")
    monkeypatch.setattr(chain.time, "sleep", lambda s: None)
    monkeypatch.setattr(chain.urllib.request, "urlopen", down)
    assert chain.main(["verify", "http://x/r.jsonl", "--rpc", "http://x/rpc", "--expect-run", "r"]) == 2
    assert len(calls) == 4 and "failed after 4 tries" in capsys.readouterr().err


def test_chain_label_comes_from_the_genesis_hash_the_rpc_returns():
    devnet = lambda m, p: "EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG"
    ours = lambda m, p: "8Hfth3uPrtVJnhTsfsrV3kLNXGbsCJxsafZwE2Lmucyp"
    assert chain.chain_label(devnet).startswith("Solana devnet")
    assert chain.chain_label(ours).startswith("our own Solana validator, not devnet")
    other = lambda m, p: "11111111111111111111111111111111"
    assert chain.chain_label(other) == "custom/unknown chain (genesis 11111111111111111111111111111111)"


def test_verify_prints_the_chain_it_read_not_devnet(tmp_path, monkeypatch, capsys):
    kp, led, _, recs = ledger_run(tmp_path)
    monkeypatch.setattr(chain, "rpc", lambda m, p, url=None: "8Hfth3uPrtVJnhTsfsrV3kLNXGbsCJxsafZwE2Lmucyp" if m == "getGenesisHash" else None)
    chain.main(["verify", str(tmp_path / "r.jsonl"), "--rpc", "http://rpc.example:8080/rpc",
                "--expect-signer", str(kp.pubkey()), "--expect-run", "run-1"])
    out = capsys.readouterr().out
    assert "checked against http://rpc.example:8080/rpc: our own Solana validator, not devnet" in out and "Solana devnet" not in out
