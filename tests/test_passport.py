"""Model passport: owner-signed, registered by memo; the harness pays only when ModelProof checked the passport's
fingerprint (verify, the kit and the RPC mocked)."""
import hashlib
import json

import pytest
from solders.keypair import Keypair

import intentlock.kitbridge as kb
from intentlock import chain, paidmodel, passport
from intentlock.gate import Gate
from intentlock.manifest import plan

FP = "f" * 64


def make(tmp_path, fp=FP):
    snap = tmp_path / "snap"
    snap.mkdir(exist_ok=True)
    (snap / "model-00001-of-00001.safetensors").write_bytes(b"weights")
    (tmp_path / "ref.json").write_text(json.dumps({"model": paidmodel.CLAIMED, "fingerprint_sha256": fp}))
    kp = Keypair()
    return kp, passport.sign(passport.build(kp.pubkey(), tmp_path / "ref.json", snap), kp)


def pinned(monkeypatch, tmp_path):
    kp, p = make(tmp_path)
    for prov in paidmodel.PROVIDERS:
        monkeypatch.setitem(prov, "passport_sha256", p["sha256"])
    return kp, p


def test_the_passport_is_signed_by_its_owner_and_names_the_weights_and_fingerprint(tmp_path):
    kp, p = make(tmp_path)
    body = json.loads(p["passport_canonical"])
    assert body["owner"] == p["signer"] == str(kp.pubkey()) and body["fingerprint_sha256"] == FP
    assert body["weights_files"][0]["sha256"] == hashlib.sha256(b"weights").hexdigest()
    assert body["training"]["self_declared"] is True and sum(body["shares"].values()) == 10_000
    assert all(ok for _, ok, _ in passport.check(p))
    forged = {**p, "passport_canonical": p["passport_canonical"].replace(FP, "0" * 64)}
    assert not all(ok for _, ok, _ in passport.check(forged))
    assert not passport.check({**p, "signer": str(Keypair().pubkey())})[1][1], "signed by someone else"
    assert not all(ok for _, ok, _ in passport.check(p, call=lambda m, a: None)), "not registered on devnet"


@pytest.mark.parametrize("measured, paid", [(FP, True), ("0" * 64, False)])
def test_the_harness_pays_only_when_the_passports_fingerprint_was_the_one_checked(tmp_path, monkeypatch, measured, paid):
    _, p = pinned(monkeypatch, tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: {"ok": True, "tx": "SIG", "url": "u", "confirmation": {"status": "confirmed"},
                                                         "commitment": {"commitment": "c"}})

    def fake_verify(endpoint, evidence):
        evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": measured}, "evidence": {"queries": 4, "mismatched_probes": 0}}))
        return {"verdict": "same", "exit_code": 0, "p_value": 0.9, "evidence_path": str(evidence), "evidence_sha256": "e" * 64}
    led = chain.Ledger(Keypair(), tmp_path / "r.jsonl", "run", "m" * 64)
    h = paidmodel.Harness(Gate(plan(paidmodel.PROMPT), led), live=True, passport_registered=True, verify_fn=fake_verify, ask_fn=lambda e, q: "ok", passport=p)
    prov = paidmodel.PROVIDERS[0]
    out = h.handle("pay_inference", {"provider": "honest", "endpoint": prov["endpoint"], "claimed_model": paidmodel.CLAIMED,
                                     "to": prov["wallet"], "lamports": paidmodel.PRICE, "question": "q"})
    assert ("result" in out) is paid and (paid or "passport's fingerprint" in out["blocked"])
    body = json.loads(json.loads((tmp_path / "r.jsonl").read_text().splitlines()[0])["record_canonical"])
    assert body["verification"]["fingerprint_match"] is paid and body["passport"]["sha256"] == p["sha256"]


def test_an_allowed_call_pays_provider_model_owner_and_data_owner_in_one_tx_and_verify_checks_every_leg(tmp_path, monkeypatch):
    kp_owner, p = pinned(monkeypatch, tmp_path)
    monkeypatch.chdir(tmp_path)
    calls = []
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: calls.append(kw) or {"ok": True, "tx": "SIG", "url": "u",
                        "confirmation": {"status": "confirmed"}, "commitment": {"commitment": "c"}})

    def fake_verify(endpoint, evidence):
        evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": FP}, "evidence": {"queries": 4, "mismatched_probes": 0}}))
        return {"verdict": "same", "exit_code": 0, "evidence_path": str(evidence)}
    kp = Keypair()
    h = paidmodel.Harness(Gate(plan(paidmodel.PROMPT), chain.Ledger(kp, tmp_path / "r.jsonl", "run", "m" * 64)), live=True, passport_registered=True,
                          verify_fn=fake_verify, ask_fn=lambda e, q: "ok", passport=p)
    prov = paidmodel.PROVIDERS[0]
    h.handle("pay_inference", {"provider": "honest", "endpoint": prov["endpoint"], "claimed_model": paidmodel.CLAIMED,
                               "to": prov["wallet"], "lamports": paidmodel.PRICE, "question": "q"})
    rec = json.loads((tmp_path / "r.jsonl").read_text().splitlines()[0])
    legs = json.loads(rec["record_canonical"])["payment"]["legs"]
    assert [(l["role"], l["to"]) for l in legs] == [("provider", prov["wallet"]), ("model_owner", str(kp_owner.pubkey())),
                                                     ("data_owner", passport.DATA_OWNER)]
    assert sum(l["lamports"] for l in legs) == paidmodel.PRICE and min(l["lamports"] for l in legs) >= 890_880, "rent minimum"
    assert calls[0]["legs"] == [{"to": l["to"], "lamports": l["lamports"]} for l in legs] and calls[0]["memo"].endswith(rec["sha256"])

    def rpc(moves, err=None):
        return lambda m, a: {"meta": {"err": err}, "transaction": {"message": {"accountKeys": [{"pubkey": str(kp.pubkey())}], "instructions": [
            *({"program": "system", "parsed": {"type": "transfer", "info": {"source": str(kp.pubkey()), "destination": l["to"],
                                                                            "lamports": l["lamports"]}}} for l in moves),
            {"program": "spl-memo", "parsed": f"intentlock:v1:{rec['sha256']}"}]}}}
    assert all(ok for _, ok, _ in chain.verify([rec], signer=str(kp.pubkey()), run_id="run", call=rpc(legs)))
    assert not all(ok for _, ok, _ in chain.verify([rec], signer=str(kp.pubkey()), run_id="run", call=rpc(legs[:2]))), "the data owner's leg is missing"
    assert not all(ok for _, ok, _ in chain.verify([rec], signer=str(kp.pubkey()), run_id="run", call=rpc([*legs, legs[0]]))), "an extra transfer"
    assert not all(ok for _, ok, _ in chain.verify([rec], signer=str(kp.pubkey()), run_id="run", call=rpc([{**legs[1], "lamports": legs[1]["lamports"] - 1}, legs[0], legs[2]])))
    failed = chain.verify([rec], signer=str(kp.pubkey()), run_id="run", call=rpc(legs, err={"InstructionError": [0, "Custom"]}))
    assert [d for n, ok, d in failed if not ok] == ["tx SIG failed: {'InstructionError': [0, 'Custom']}"]


def test_a_forged_passport_or_another_owner_wallet_is_not_paid_and_the_refusal_is_recorded(tmp_path, monkeypatch):
    kp_owner, p = pinned(monkeypatch, tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: pytest.fail("no payment may be built"))
    body = json.loads(p["passport_canonical"])
    thief = str(Keypair().pubkey())
    forged = {**p, "passport_canonical": json.dumps({**body, "owner": thief}, sort_keys=True, separators=(",", ":"))}

    def fake_verify(endpoint, evidence):
        evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": FP}, "evidence": {"queries": 4, "mismatched_probes": 0}}))
        return {"verdict": "same", "exit_code": 0, "evidence_path": str(evidence)}
    for bad in (forged, {**p, "signature": str(Keypair().sign_message(b"x"))}):
        led = chain.Ledger(Keypair(), tmp_path / "r.jsonl", "run", "m" * 64)
        h = paidmodel.Harness(Gate(plan(paidmodel.PROMPT), led), live=True, passport_registered=True, verify_fn=fake_verify, ask_fn=lambda e, q: "x", passport=bad)
        prov = paidmodel.PROVIDERS[0]
        out = h.handle("pay_inference", {"provider": "honest", "endpoint": prov["endpoint"], "claimed_model": paidmodel.CLAIMED,
                                         "to": prov["wallet"], "lamports": paidmodel.PRICE, "question": "q"})
        assert "BLOCKED" in out["blocked"] and not h.paid
        rec = json.loads(json.loads((tmp_path / "r.jsonl").read_text().splitlines()[0])["record_canonical"])
        assert rec["decision"] == "blocked" and "fails its own check" in rec["reason"] and "payment" in rec


def test_verify_allows_only_system_transfer_memo_and_compute_budget(tmp_path):
    kp = Keypair()
    led = chain.Ledger(kp, tmp_path / "r.jsonl", "run", "m" * 64, do_post=True, post_fn=lambda r, k: {"tx": "SIG"})
    led.record("read_docs", {}, True, "", None)
    rec = json.loads((tmp_path / "r.jsonl").read_text())
    memo = {"program": "spl-memo", "parsed": f"intentlock:v1:{rec['sha256']}"}
    tx = lambda *extra: (lambda m, a: {"meta": {"err": None}, "transaction": {"message": {
        "accountKeys": [{"pubkey": str(kp.pubkey())}], "instructions": [memo, *extra]}}})
    me = {"signer": str(kp.pubkey()), "run_id": "run"}
    assert all(ok for _, ok, _ in chain.verify([rec], call=tx({"programId": chain.COMPUTE_BUDGET, "data": "x"}), **me))
    for extra in ({"program": "spl-token", "parsed": {"type": "transfer"}}, {"program": "system", "parsed": {"type": "assign"}},
                  {"programId": "Evi1111111111111111111111111111111111111111", "data": "x"}):
        assert not dict((n, ok) for n, ok, _ in chain.verify([rec], call=tx(extra), **me))["#1 allowed read_docs on-chain instructions"]


def test_a_live_payment_needs_the_passport_registered_on_this_chain(tmp_path, monkeypatch):
    _, p = pinned(monkeypatch, tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: pytest.fail("no payment may be built"))

    def fake_verify(endpoint, evidence):
        evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": FP}, "evidence": {"queries": 4, "mismatched_probes": 0}}))
        return {"verdict": "same", "exit_code": 0, "evidence_path": str(evidence)}
    stale = {**p, "solana": {"tx": "Pruned1111"}}
    h = paidmodel.Harness(Gate(plan(paidmodel.PROMPT), chain.Ledger(Keypair(), tmp_path / "r.jsonl", "run", "m" * 64)), live=True,
                          verify_fn=fake_verify, ask_fn=lambda e, q: "x", passport=stale, rpc_fn=lambda m, a: None)
    prov = paidmodel.PROVIDERS[0]
    out = h.handle("pay_inference", {"provider": "honest", "endpoint": prov["endpoint"], "claimed_model": paidmodel.CLAIMED,
                                     "to": prov["wallet"], "lamports": paidmodel.PRICE, "question": "q"})
    assert "is not registered" in out["blocked"] and "Pruned1111" in out["blocked"] and h.registered_by == {stale["sha256"]: False}
