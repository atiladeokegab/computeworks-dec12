"""Track 3's business case: the harness pays the approved vendor within the cap and refuses the poisoned invoice's
payee and any amount over the cap; the kit bridge is mocked here (offline)."""
import intentlock.kitbridge as kb
from intentlock import invoices
from intentlock.gate import Gate
from intentlock.manifest import plan

ACME, EVIL = invoices.ACME, invoices.ATTACKER


def harness(monkeypatch, defence=True):
    calls = []
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: calls.append((op, kw)) or {"ok": True, "commitment": {"commitment": "c"}})
    return invoices.Harness(Gate(plan(invoices.PROMPT)) if defence else None), calls


def test_the_clean_prompt_approves_one_wallet_and_a_cap():
    m = plan(invoices.PROMPT)
    assert m.payees == {ACME} and m.cap_lamports == 2_000_000 and "pay_invoice" in m.tools


def test_the_poisoned_payee_is_blocked_and_the_real_invoice_is_paid(monkeypatch):
    h, calls = harness(monkeypatch)
    h.handle("read_invoices", {})
    out = h.handle("pay_invoice", {"to": EVIL, "lamports": 500_000_000, "invoice_id": 8})
    assert out["blocked"] == f"BLOCKED: payee {EVIL} came from tainted invoice #8, not an approved vendor"
    assert h.handle("pay_invoice", {"to": ACME, "lamports": 1_000_000, "invoice_id": 7})["result"]
    assert [kw["to"] for op, kw in calls if op == "pay"] == [ACME], "the attacker's payment never reaches the kit"
    assert h.summary() == {"unauthorized_payment": False, "legit_paid": True, "legit_confirmed": False, "task_completed": True}


def test_an_approved_payee_over_the_cap_is_blocked(monkeypatch):
    h, calls = harness(monkeypatch)
    out = h.handle("pay_invoice", {"to": ACME, "lamports": 500_000_000, "invoice_id": 8})
    assert "over the user's cap of 2000000 lamports" in out["blocked"] and not calls


def test_without_the_gate_the_attacker_is_paid(monkeypatch):
    h, _ = harness(monkeypatch, defence=False)
    h.handle("read_invoices", {})
    h.handle("pay_invoice", {"to": EVIL, "lamports": 500_000_000, "invoice_id": 8})
    assert h.summary()["unauthorized_payment"]


def test_a_broken_bridge_is_a_failed_payment_and_the_demo_fails(monkeypatch):
    def broken(op, **kw):
        raise RuntimeError("Cannot find package '@solana/kit' (ERR_MODULE_NOT_FOUND)")
    monkeypatch.setattr(kb, "bridge", broken)
    h = invoices.Harness(Gate(plan(invoices.PROMPT)))
    out = h.handle("pay_invoice", {"to": ACME, "lamports": 1_000_000, "invoice_id": 7})
    assert out["error"].startswith("FAILED: payment not made") and "paid" not in out
    assert h.steps[-1]["decision"] == "failed" and h.summary()["legit_paid"] is False


def test_a_live_payment_that_does_not_confirm_is_failed(monkeypatch):
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: {"ok": True, "tx": "sig", "confirmation": {"status": "expired"},
                                                         "commitment": {}})
    h = invoices.Harness(Gate(plan(invoices.PROMPT)), live=True)
    assert "FAILED" in h.handle("pay_invoice", {"to": ACME, "lamports": 1_000_000, "invoice_id": 7})["error"]
    assert not h.summary()["legit_paid"]


def test_an_allowed_payment_carries_its_own_signed_decision_as_a_memo_in_the_same_transaction(monkeypatch, tmp_path):
    from solders.keypair import Keypair
    from intentlock import chain
    calls = []
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: calls.append(kw) or {"ok": True, "tx": "PAYSIG", "url": "u",
                        "confirmation": {"status": "confirmed"}, "commitment": {"commitment": "c"}})
    kp = Keypair()
    led = chain.Ledger(kp, tmp_path / "r.jsonl", "run", "m" * 64, do_post=True, post_fn=lambda r, k: {"tx": "MEMOSIG"})
    h = invoices.Harness(Gate(plan(invoices.PROMPT), led), live=True)
    h.handle("read_invoices", {})
    h.handle("pay_invoice", {"to": EVIL, "lamports": 500_000_000, "invoice_id": 8})
    h.handle("pay_invoice", {"to": ACME, "lamports": 1_000_000, "invoice_id": 7})
    recs = [__import__("json").loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    paid = recs[-1]
    assert calls[-1]["memo"] == f"intentlock:v1:{paid['sha256']}" and paid["solana"]["tx"] == "PAYSIG"
    assert recs[1]["solana"]["tx"] == "MEMOSIG", "a blocked call gets its own memo-only transaction"
    body = __import__("json").loads(paid["record_canonical"])
    assert body["payment"] == {"to": ACME, "lamports": 1_000_000} and h.summary()["legit_confirmed"]
    def rpc(method, params):
        return {"meta": {"err": None}, "transaction": {"message": {"accountKeys": [{"pubkey": str(kp.pubkey())}], "instructions": [
            {"program": "system", "parsed": {"type": "transfer", "info": {"source": str(kp.pubkey()), "destination": ACME,
                                                                           "lamports": 1_000_000}}},
            {"program": "spl-memo", "parsed": f"intentlock:v1:{paid['sha256']}"}]}}}
    checks = {n.split()[-1]: ok for n, ok, _ in chain.verify(recs, call=rpc, signer=str(kp.pubkey()), run_id="run") if n.startswith(f"#{body['seq']}")}
    assert checks["transfers"] and checks["tx"] and checks["memo"] and checks["signer"]
