"""Offline self-check of hashsign.py. Run: uv run python test_hashsign.py
Both servers run on loopback with a throwaway key: every reply signer.py gives, hashsign.py gives byte for byte, except
that a signed record also carries record_sha256_signature, which verifies over sha256(record) and over nothing else."""
import base64, hashlib, json, socket, tempfile, threading, time, urllib.error, urllib.request
from pathlib import Path

from solders.hash import Hash
from solders.message import Message
from solders.keypair import Keypair
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
import hashsign, signer

HERE = Path(__file__).parent
# signer.py must stay the file the TD measured (evidence/app-binding*.json)
assert hashlib.sha256((HERE / "signer.py").read_bytes()).hexdigest() == "b37b684ad741a8a4dbfa42af590cc34af418a343ff4b23501875a373777a63ac"

kp, payee, evil = Keypair(), Pubkey.new_unique(), Pubkey.new_unique()
tmp = Path(tempfile.mkdtemp())
(tmp / "k.json").write_text(json.dumps(list(bytes(kp))))
(tmp / "p.json").write_text(json.dumps({"payees": [str(payee)], "max_lamports": 10_000_000}))
(tmp / "t").write_text("tok")


def start(mod):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    threading.Thread(target=mod.serve, args=(tmp / "k.json", tmp / "p.json", tmp / "t", port), daemon=True).start()
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), 0.1).close(); return port
        except OSError:
            time.sleep(0.05)
    raise SystemExit(f"{mod.__name__} did not start")


def call(port, path, body=None, token="tok"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if body is None else json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


old, new = start(signer), start(hashsign)
b64 = lambda raw: {"message_b64": base64.b64encode(raw).decode()}
record = b'{"agent":"x","decision":"allowed","seq":1}'
pay = lambda to, n: bytes(Message.new_with_blockhash(
    [transfer(TransferParams(from_pubkey=kp.pubkey(), to_pubkey=to, lamports=n))], kp.pubkey(), Hash.default()))

# every existing reply is unchanged, byte for byte
for path, body, token in [
    ("/pubkey", None, "tok"), ("/pubkey", None, "wrong"), ("/nope", None, "tok"),
    ("/sign", b64(pay(payee, 1)), "tok"),               # a payment: signed, no extra field
    ("/sign", b64(pay(evil, 1)), "tok"),                # payee not in the manifest: 403
    ("/sign", b64(pay(payee, 10_000_001)), "tok"),      # over the cap: 403
    ("/sign", b64(b'{"b":1, "a":2}'), "tok"),           # non-canonical JSON: 403
    ("/sign", {"nope": 1}, "tok"),                      # bad body: 400
    ("/sign", b64(record), "wrong"),                    # no token: 401
]:
    assert call(old, path, body, token) == call(new, path, body, token), (path, body)

# a canonical record: the same signature, plus one over its sha256
s0, r0 = call(old, "/sign", b64(record))
s1, r1 = call(new, "/sign", b64(record))
r0, r1 = json.loads(r0), json.loads(r1)
assert s0 == s1 == 200 and set(r1) == {"signature", "record_sha256_signature"}
assert r1["signature"] == r0["signature"] and Signature.from_string(r0["signature"]).verify(kp.pubkey(), record)
h = Signature.from_string(r1["record_sha256_signature"])
assert h.verify(kp.pubkey(), hashlib.sha256(record).digest())
assert not h.verify(kp.pubkey(), record)                                    # not over the record itself
assert not h.verify(kp.pubkey(), hashlib.sha256(record + b" ").digest())   # nor over another record's hash
assert hashsign.sign(kp, pay(payee, 1)) == {"signature": str(kp.sign_message(pay(payee, 1)))}
print("hashsign OK")
