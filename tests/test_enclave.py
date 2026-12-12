"""Mode A on TDX: the record names the key's AttestedSignerAccount; a claim of an enclave is checked on devnet (mocked)."""
import base64
import json
import socketserver
import struct
import threading
from http.server import BaseHTTPRequestHandler

import pytest
from solders.keypair import Keypair
from solders.pubkey import Pubkey

from intentlock import chain, enclave
from intentlock.agent import PROMPT, run
from intentlock.gate import Gate
from intentlock.manifest import plan

SLOT_HASH, NONCE = b"\x11" * 32, b"\x22" * 32
QUOTE = struct.pack("<HHI", 4, 2, 0x81) + b"\x00" * 600


def account(data: bytes, owner=enclave.VERIFIER):
    return {"value": {"owner": str(owner), "data": [base64.b64encode(data).decode(), "base64"]}}


def signer_account(signer, enclave_type=5, expires=900, expires_unix=2_000_000_000, bump=None, disc=enclave.SIGNER_DISCRIMINATOR):
    bump = Pubkey.find_program_address([b"attested_signer_v2", bytes(signer)], enclave.VERIFIER)[1] if bump is None else bump
    return (disc + bytes(signer) + bytes([enclave_type]) + b"\x33" * 48 + bytes(32 + 8) + struct.pack("<QQ", 100, expires)
            + bytes([bump]) + struct.pack("<q", expires_unix))


def on_chain(acc, slot=500, now=1_900_000_000):
    """An RPC stand-in: the account, plus the cluster clock the liveness check reads."""
    return lambda m, p: acc if m == "getAccountInfo" else slot if m == "getSlot" else now if m == "getBlockTime" else None


def records(tmp_path, kp, attestation=None):
    led = chain.Ledger(kp, tmp_path / "r.jsonl", "run-1", "m" * 64, attestation=attestation)
    run(Gate(plan(PROMPT), led))
    return [json.loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]


@pytest.fixture
def dstack(tmp_path):
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            body = json.dumps({"quote": QUOTE.hex()}).encode()
            self.send_response(200)
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def address_string(self):
            return "unix"

        def log_message(self, *a):
            pass

    path = tmp_path / "dstack.sock"
    srv = socketserver.UnixStreamServer(str(path), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield path, seen
    srv.shutdown()


def test_without_an_enclave_every_record_says_so_and_names_the_keys_pda(tmp_path, monkeypatch):
    monkeypatch.delenv("INTENTLOCK_ENCLAVE", raising=False)
    kp = Keypair()
    recs = records(tmp_path, kp)
    atts = [json.loads(r["record_canonical"])["attestation"] for r in recs]
    assert all(a == atts[0] for a in atts) and atts[0]["mode"] == "none" and atts[0]["label"] == enclave.NO_ENCLAVE
    assert atts[0]["attested_signer_pda"] == str(enclave.signer_pda(kp.pubkey())) and atts[0]["signer"] == str(kp.pubkey())
    assert all(ok for n, ok, _ in chain.verify(recs, call=None, signer=str(kp.pubkey()), run_id="run-1") if "on-chain" not in n), "no claim, no devnet lookup"


def test_a_tdx_claim_passes_only_with_a_live_tdx_account_for_that_key(tmp_path):
    kp = Keypair()
    att = {"mode": "tdx", "signer": str(kp.pubkey()), "attested_signer_pda": str(enclave.signer_pda(kp.pubkey()))}
    recs = records(tmp_path, kp, att)
    verdict = lambda acc: all(ok for n, ok, _ in chain.verify(recs, call=on_chain(acc), signer=str(kp.pubkey()), run_id="run-1") if "on-chain" not in n)
    assert verdict(account(signer_account(kp.pubkey())))
    assert not verdict({"value": None}), "never registered"
    assert not verdict(account(signer_account(Keypair().pubkey()))), "another key's account"
    assert not verdict(account(signer_account(kp.pubkey(), enclave_type=1))), "not TDX"
    assert not verdict(account(signer_account(kp.pubkey(), expires=0))), "revoked"
    assert not verdict(account(signer_account(kp.pubkey()), owner=kp.pubkey())), "not the verifier's account"
    assert not verdict(account(signer_account(kp.pubkey(), expires=400))), "slot expiry passed"
    assert not verdict(account(signer_account(kp.pubkey(), expires_unix=1_800_000_000))), "unix expiry passed"
    assert not verdict(account(signer_account(kp.pubkey(), disc=bytes(8)))), "wrong discriminator"
    null_clock = lambda m, p: account(signer_account(kp.pubkey())) if m == "getAccountInfo" else 500 if m == "getSlot" else None
    rows = [(ok, d) for n, ok, d in chain.verify(recs, call=null_clock, signer=str(kp.pubkey()), run_id="run-1") if n.endswith("attested signer")]
    assert rows and not any(ok for ok, _ in rows) and "no cluster clock" in rows[0][1], "a null block time is never positive"
    assert not all(ok for n, ok, _ in chain.verify(recs, call=on_chain(account(signer_account(kp.pubkey())), slot=50),
                                                   signer=str(kp.pubkey()), run_id="run-1") if "on-chain" not in n), "before registration"
    good = signer_account(kp.pubkey())
    assert not verdict(account(good[:145] + bytes([(good[145] + 1) % 256]) + good[146:])), "not the canonical bump"
    rows = [d for n, ok, d in chain.verify(recs, call=lambda m, p: (_ for _ in ()).throw(RuntimeError("429")),
                                           signer=str(kp.pubkey()), run_id="run-1") if n.endswith("attested signer") and not ok]
    assert rows and "evidence unavailable" in rows[0], "an explicit claim fails, without aborting, when the RPC is down"


def posted(tmp_path, kp):
    att = {"mode": "tdx", "signer": str(kp.pubkey()), "attested_signer_pda": str(enclave.signer_pda(kp.pubkey()))}
    recs = records(tmp_path, kp, att)
    for r in recs:
        r["solana"] = {"tx": "sig"}   # outside the signed record, as a posted record carries it
    return recs


def attested_rows(recs, kp, acc, tx_slot, tx_time, slot=500, now=1_900_000_000):
    """The attested-signer rows of verify, the record's tx at (tx_slot, tx_time) and the cluster clock at (slot, now)."""
    def call(m, p):
        if m == "getTransaction":
            return {"slot": tx_slot, "blockTime": tx_time, "meta": {"err": None}, "transaction": {"message": {"accountKeys": [{"pubkey": str(kp.pubkey())}], "instructions": []}}}
        return on_chain(acc, slot, now)(m, p)
    return [(ok, d) for n, ok, d in chain.verify(recs, call=call, signer=str(kp.pubkey()), run_id="run-1") if n.endswith("attested signer")]


def test_enrolment_is_judged_at_the_records_own_transaction_not_now(tmp_path):
    kp = Keypair()
    recs, live = posted(tmp_path, kp), account(signer_account(kp.pubkey()))   # registered slot 100, expires 900 / unix 2e9
    rows = attested_rows(recs, kp, live, 500, 1_900_000_000, slot=5_000, now=2_100_000_000)
    assert rows and all(ok for ok, _ in rows) and "tx slot 500" in rows[0][1], "the cluster clock is past expiry; the record was signed inside it"


def test_a_record_posted_before_enrolment_or_after_expiry_fails(tmp_path):
    kp = Keypair()
    recs, live = posted(tmp_path, kp), account(signer_account(kp.pubkey()))
    assert not any(ok for ok, _ in attested_rows(recs, kp, live, 50, 1_900_000_000)), "tx slot 50 is before registered slot 100"
    assert not any(ok for ok, _ in attested_rows(recs, kp, live, 950, 1_900_000_000)), "tx slot 950 is after expires slot 900"
    assert not any(ok for ok, _ in attested_rows(recs, kp, live, 500, 2_000_000_000)), "tx time at expires_unix"
    rows = attested_rows(recs, kp, live, 500, None)
    assert rows and not any(ok for ok, _ in rows) and "no tx clock" in rows[0][1], "a tx with no block time is never positive"


def test_a_revoked_or_closed_account_fails_even_for_a_record_signed_in_its_window(tmp_path):
    kp = Keypair()
    recs = posted(tmp_path, kp)
    rows = attested_rows(recs, kp, account(signer_account(kp.pubkey(), expires=0)), 500, 1_900_000_000)
    assert rows and not any(ok for ok, _ in rows) and "tx slot 500" in rows[0][1], "revoked, judged at the record's tx, still fails"
    assert not any(ok for ok, _ in attested_rows(recs, kp, {"value": None}, 500, 1_900_000_000)), "closed"


def test_tdx_mode_binds_the_key_and_the_challenge_into_the_quote(tmp_path, monkeypatch, dstack):
    path, seen = dstack
    monkeypatch.setattr(enclave, "DSTACK", path)
    monkeypatch.setenv("INTENTLOCK_ENCLAVE", "tdx")
    monkeypatch.setenv("INTENTLOCK_TDX_CHALLENGE", "Chal1111111111111111111111111111111111111111")
    challenge = bytes(8) + bytes([5]) + bytes(8) + SLOT_HASH + NONCE + bytes(9)
    kp = Keypair()
    att = enclave.attestation(kp.pubkey(), lambda m, p: account(challenge), tmp_path / "q.bin")
    rd = enclave.report_data(bytes(kp.pubkey()), SLOT_HASH, NONCE, bytes.fromhex(enclave.NO_GPU))
    assert att["gpu_rim"] == enclave.NO_GPU != "00" * 32
    assert seen == [{"report_data": rd.hex()}] and att["report_data"] == rd.hex() and (tmp_path / "q.bin").read_bytes() == QUOTE
    assert att["mode"] == "tdx" and att["attested_signer_pda"] == str(enclave.signer_pda(kp.pubkey()))
    assert rd != enclave.report_data(bytes(Keypair().pubkey()), SLOT_HASH, NONCE) != enclave.report_data(bytes(kp.pubkey()), SLOT_HASH, NONCE[::-1])


def test_tdx_mode_fails_closed_without_a_quote(tmp_path, monkeypatch):
    monkeypatch.setattr(enclave, "DSTACK", tmp_path / "none.sock")
    monkeypatch.setattr(enclave, "TSM", tmp_path / "none")
    with pytest.raises(RuntimeError, match="no TDX quote source"):
        enclave.tdx_quote(bytes(64))


def test_every_record_names_its_agent_code_manifest_signer_and_attestation(tmp_path, monkeypatch):
    monkeypatch.delenv("INTENTLOCK_ENCLAVE", raising=False)
    code = tmp_path / "agent.py"
    code.write_text("print('agent')")
    kp = Keypair()
    led = chain.Ledger(kp, tmp_path / "r.jsonl", "run-1", "m" * 64, agent=chain.agent_identity(code, "paidmodel-agent"))
    run(Gate(plan(PROMPT), led))
    agents = [json.loads(json.loads(l)["record_canonical"])["agent"] for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert agents and all(a == {"agent_id": "paidmodel-agent", "code_sha256": __import__("hashlib").sha256(b"print('agent')").hexdigest(),
                                "manifest_sha256": "m" * 64, "signer": str(kp.pubkey()), "attestation_label": enclave.NO_ENCLAVE}
                          for a in agents)


def test_a_key_enrolled_in_the_sealed_machine_is_claimed_as_tdx_and_checked_on_chain(monkeypatch):
    monkeypatch.setenv("INTENTLOCK_ENCLAVE", "tdx-enrolled")
    kp = Keypair()
    att = enclave.attestation(kp.pubkey(), on_chain(account(signer_account(kp.pubkey()))))
    assert att["mode"] == "tdx" and att["label"] == enclave.ENROLLED_LABEL and att["attested_signer_pda"] == str(enclave.signer_pda(kp.pubkey()))
    with pytest.raises(RuntimeError, match="tdx-enrolled but no AttestedSignerAccount"):
        enclave.attestation(kp.pubkey(), on_chain({"value": None}))   # missing PDA: an explicit claim stops the run
    with pytest.raises(RuntimeError, match="tdx-enrolled but"):
        enclave.attestation(kp.pubkey(), on_chain(account(signer_account(kp.pubkey(), expires=1))))


def test_a_remote_signer_is_labelled_from_the_chain_not_the_env(monkeypatch):
    monkeypatch.delenv("INTENTLOCK_ENCLAVE", raising=False)
    monkeypatch.setenv("INTENTLOCK_SIGNER_URL", "http://127.0.0.1:8555")
    kp = Keypair()
    att = enclave.attestation(kp.pubkey(), on_chain(account(signer_account(kp.pubkey()))))
    assert att["mode"] == "tdx" and att["platform"] == "Intel TDX" and "expires slot 900" in att["on_chain"]
    assert enclave.attestation(kp.pubkey(), on_chain({"value": None}))["mode"] == "none", "no account: software"
    assert enclave.attestation(kp.pubkey(), on_chain(account(signer_account(kp.pubkey(), enclave_type=4))))["mode"] == "none"
    monkeypatch.delenv("INTENTLOCK_SIGNER_URL")
    assert enclave.attestation(kp.pubkey(), call=None)["mode"] == "none", "a local key is never looked up"


def test_verify_labels_a_software_record_from_the_chain(tmp_path, monkeypatch):
    monkeypatch.delenv("INTENTLOCK_ENCLAVE", raising=False)
    monkeypatch.delenv("INTENTLOCK_SIGNER_URL", raising=False)
    kp = Keypair()
    recs = records(tmp_path, kp)
    rows = lambda acc: [(ok, d) for n, ok, d in chain.verify(recs, call=on_chain(acc), signer=str(kp.pubkey()), run_id="run-1") if n.endswith("signing key")]
    assert rows(account(signer_account(kp.pubkey())))[0][1].startswith("Intel TDX attested signer")
    assert all(ok and d.startswith("software key") for ok, d in rows({"value": None}))
    down = [(ok, d) for n, ok, d in chain.verify(recs, call=lambda m, p: (_ for _ in ()).throw(RuntimeError("429")),
                                                  signer=str(kp.pubkey()), run_id="run-1") if n.endswith("signing key")]
    assert down and all(ok and "unverified" in d for ok, d in down), "an RPC error downgrades the label, never aborts"
