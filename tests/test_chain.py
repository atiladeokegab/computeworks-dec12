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
    assert all(ok for n, ok, _ in chain.verify(recs) if "on-chain" not in n)
    assert [n for n, ok, _ in chain.verify(recs) if not ok] == [f"#{b['seq']} {b['decision']} {b['tool']} on-chain tx" for b in bodies], \
        "an unposted record does not verify"


def test_a_changed_dropped_or_foreign_record_fails(tmp_path):
    _, _, _, recs = ledger_run(tmp_path)
    flipped = {**recs[2], "record_canonical": recs[2]["record_canonical"].replace('"blocked"', '"allowed"')}
    assert not all(ok for _, ok, _ in chain.verify([*recs[:2], flipped, *recs[3:]]))
    assert not all(ok for _, ok, _ in chain.verify([recs[0], recs[2]])), "a record removed"
    assert not chain.verify([{**recs[0], "signer": str(Keypair().pubkey())}])[1][1], "another key"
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
                return {"transaction": {"message": {"accountKeys": [{"pubkey": str(kp_box[0].pubkey())}],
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
    checks = [(n, ok) for n, ok, _ in chain.verify(recs[-1:], call=fake(box)) if not n.endswith((" chain", " run"))]   # alone
    assert [n.split()[-1] for n, _ in checks] == ["hash", "signature", "tx", "memo", "signer", "transfers"] and all(ok for _, ok in checks)
    assert not all(ok for _, ok, _ in chain.verify(recs[:1] + recs[2:], call=fake(box))), "a dropped record breaks the run"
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
    remote = chain.signer(tmp_path / "unused.json")
    assert isinstance(remote, chain.RemoteSigner) and remote.pubkey() == kp.pubkey() and not (tmp_path / "unused.json").exists()
    led = chain.Ledger(remote, tmp_path / "r.jsonl", "run-1", "m" * 64)
    run(Gate(plan(PROMPT), led))
    recs = [json.loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert all(r["signer"] == str(kp.pubkey()) for r in recs)
    assert all(ok for n, ok, _ in chain.verify(recs, call=None) if "on-chain" not in n)
    from solders.hash import Hash
    from solders.transaction import Transaction
    tx = chain.memo_tx(recs[0], remote, "1" * 32)
    assert tx.signatures[0].verify(kp.pubkey(), bytes(tx.message)) and tx.message.account_keys[0] == kp.pubkey()
    assert bytes(tx) == bytes(Transaction([kp], tx.message, Hash.from_string("1" * 32))), "same bytes as signing locally"
    bad["on"] = True
    with pytest.raises(RuntimeError, match="does not verify"):
        remote.sign_message(b"x")
