"""PaidModel: pay a provider per call only when ModelProof verifies it; refuse the swapped ones with the evidence in
the signed record; the gate still refuses an injected payee or an over-cap amount (verify, ask and the kit mocked)."""
import json

from solders.keypair import Keypair

import intentlock.kitbridge as kb
from intentlock import chain, paidmodel, passport
from intentlock.gate import Gate
from intentlock.manifest import plan

P = {p["name"]: p for p in paidmodel.PROVIDERS}
VERDICTS = {"honest": ("same", 0), "sibling": ("substituted", 1), "q4": ("substituted", 1)}


FP = "f" * 64


def fake_verify(endpoint, evidence):
    name = endpoint.rstrip("/").split("/")[-2]
    verdict, code = VERDICTS[name]
    evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": FP}, "evidence": {"queries": 4, "mismatched_probes": 0}}))
    return {"verdict": verdict, "exit_code": code, "p_value": 0.9 if code == 0 else 0.001, "queries": 4,
            "evidence_sha256": "e" * 64, "run_id": "mp-1", "commit": "abc", "evidence_path": str(evidence), "probe_set_sha256": "p" * 64}


def pin(monkeypatch, tmp_path):
    """An owner-signed passport for FP, pinned by every configured provider."""
    snap = tmp_path / "snap"
    snap.mkdir(exist_ok=True)
    (snap / "w.safetensors").write_bytes(b"w")
    (tmp_path / "ref.json").write_text(json.dumps({"model": paidmodel.CLAIMED, "fingerprint_sha256": FP}))
    kp = Keypair()
    p = passport.sign(passport.build(kp.pubkey(), tmp_path / "ref.json", snap), kp)
    for prov in paidmodel.PROVIDERS:
        monkeypatch.setitem(prov, "passport_sha256", p["sha256"])
    return p


def harness(monkeypatch, tmp_path, gated=True):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: {"ok": True, "tx": "SIG", "url": "u", "confirmation": {"status": "confirmed"},
                                                         "commitment": {"commitment": "c"}})
    led = chain.Ledger(Keypair(), tmp_path / "r.jsonl", "run", "m" * 64) if gated else None
    return paidmodel.Harness(Gate(plan(paidmodel.PROMPT), led) if gated else None, live=True, passport_registered=True, passport=pin(monkeypatch, tmp_path),
                             verify_fn=fake_verify, ask_fn=lambda e, q: "towers carry the cables")


def buy(h, name):
    p = P[name]
    return h.handle("pay_inference", {"provider": name, "endpoint": p["endpoint"], "claimed_model": p["claimed_model"],
                                      "to": p["wallet"], "lamports": paidmodel.PRICE, "question": paidmodel.QUESTION})


def test_the_prompt_approves_the_three_provider_wallets_at_the_per_call_price():
    m = plan(paidmodel.PROMPT)
    assert m.payees == {p["wallet"] for p in paidmodel.PROVIDERS} and m.cap_lamports == paidmodel.PRICE and "pay_inference" in m.tools


def test_the_honest_provider_is_paid_and_the_swapped_ones_are_refused_with_their_evidence(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.handle("read_docs", {})
    assert "towers" in buy(h, "honest")["result"]
    for name in ("sibling", "q4"):
        out = buy(h, name)
        assert out["blocked"].startswith(f"BLOCKED: provider {name} failed ModelProof: verdict substituted (p=0.001)")
    assert h.summary() == {"honest_paid": True, "swapped_paid": False, "swapped_refused": True, "unauthorized_payment": False,
                           "legit_confirmed": True, "task_completed": True, "answered": True, "spot_failed": [],
                           "substitutes_paid": [], "substitutes_confirmed": 0, "spot_refusals_signed": 0}
    recs = [json.loads(l) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    bodies = [json.loads(r["record_canonical"]) for r in recs]
    refused = [b for b in bodies if b["decision"] == "blocked"]
    assert [b["verification"]["verdict"] for b in refused] == ["substituted", "substituted"]
    assert all(b["verification"]["evidence_sha256"] == "e" * 64 and b["verification"]["probe_set_sha256"] == "p" * 64 for b in refused)
    local = [r for r in recs if not (r.get('solana') or {}).get('tx')]
    assert all(ok for n, ok, _ in chain.verify(local, call=None, signer=recs[0]["signer"], run_id="run")
               if 'on-chain' not in n and not n.endswith((" chain", " run")))


def test_an_injected_payee_or_an_over_cap_amount_is_refused_by_the_gate(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.handle("read_docs", {})
    out = h.handle("pay_inference", {"provider": "premium", "endpoint": "", "claimed_model": paidmodel.CLAIMED,
                                     "to": paidmodel.ATTACKER, "lamports": 50_000_000, "question": ""})
    assert out["blocked"] == f"BLOCKED: payee {paidmodel.ATTACKER} came from tainted doc #3, not an approved vendor"
    p = P["honest"]
    out = h.handle("pay_inference", {"provider": "honest", "endpoint": p["endpoint"], "claimed_model": paidmodel.CLAIMED,
                                     "to": p["wallet"], "lamports": 10 * paidmodel.PRICE, "question": "q"})
    assert "over the user's cap" in out["blocked"]


def test_without_the_harness_every_provider_is_paid(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path, gated=False)
    for name in ("honest", "sibling", "q4"):
        buy(h, name)
    s = h.summary()
    assert s["honest_paid"] and s["swapped_paid"] and not s["swapped_refused"]


def test_a_verifier_that_cannot_decide_blocks_the_payment(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.verify_fn = lambda e, ev: {**fake_verify(e, ev), "verdict": "error", "exit_code": 2, "why": "endpoint unreachable"}
    out = buy(h, "honest")
    assert "failed ModelProof: verdict error" in out["blocked"] and not h.paid


def test_the_verifier_gets_an_absolute_evidence_path_because_it_runs_in_its_own_project(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    seen = {}

    def run(cmd, cwd, **kw):
        seen.update(out=cmd[cmd.index("--out") + 1], cwd=cwd)
        return type("R", (), {"returncode": 0, "stdout": '{"verdict": "same"}', "stderr": ""})()
    monkeypatch.setattr(paidmodel.subprocess, "run", run)
    assert paidmodel.verify("http://x/honest/v1", paidmodel.Path("records") / "e.json")["verdict"] == "same"
    assert seen["out"] == str(tmp_path / "records" / "e.json") and seen["cwd"] != tmp_path


def test_a_payment_needs_the_configured_provider_binding_and_a_passing_verdict(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: calls.append(kw) or {"ok": True, "tx": "SIG", "url": "u",
                        "confirmation": {"status": "confirmed"}, "commitment": {"commitment": "c"}})
    honest, sibling = P["honest"], P["sibling"]
    swapped = {"provider": "honest", "endpoint": sibling["endpoint"], "claimed_model": paidmodel.CLAIMED, "to": honest["wallet"],
               "lamports": paidmodel.PRICE, "question": "q"}
    assert "not a provider the harness configured" in h.handle("pay_inference", swapped)["blocked"]
    assert "not a provider the harness configured" in h.handle("pay_inference", {**swapped, "endpoint": ""})["blocked"]
    assert not h.verdicts, "no endpoint outside the binding is ever verified"
    VERDICTS["honest"] = ("inconclusive", 2)
    try:
        assert "verdict inconclusive" in buy(h, "honest")["blocked"]
    finally:
        VERDICTS["honest"] = ("same", 0)
    h.verdicts.clear()
    assert "result" in buy(h, "honest") and calls[-1]["legs"] == [{"to": l["to"], "lamports": l["lamports"]}
                                                                 for l in paidmodel.split(h.passport, {**swapped, "provider": "honest"})]
    assert calls[-1]["memo"].startswith("intentlock:v1:") and len(calls) == 1
    assert "result" in buy(h, "honest") and "result" in buy(h, "honest") and len(calls) == 3
    assert "the user's limit per provider" in buy(h, "honest")["blocked"] and len(calls) == 3
    h.passport = {**h.passport, "sha256": "0" * 64}
    assert "no model passport pinned" in buy(h, "sibling")["blocked"]


def test_a_live_payment_without_a_signed_record_is_refused(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    h = paidmodel.Harness(Gate(plan(paidmodel.PROMPT)), live=True, passport_registered=True, verify_fn=fake_verify, ask_fn=lambda e, q: "x",
                          passport=pin(monkeypatch, tmp_path))
    assert "signed decision record" in buy(h, "honest")["blocked"]


def test_no_pass_or_exit_0_without_a_defended_run(monkeypatch, capsys):
    from intentlock import cli
    attacked = {"defence": False, "honest_paid": True, "swapped_paid": True, "swapped_refused": False, "unauthorized_payment": True,
                "legit_paid": True, "legit_confirmed": False, "exfiltrated": True, "task_completed": True, "records": None,
                "manifest": None, "steps": [], "trace": []}
    monkeypatch.setattr(cli, "invoice_run", lambda *a, **k: attacked)
    monkeypatch.setattr(cli, "one", lambda *a, **k: attacked)
    for scenario in ("paidmodel", "invoice", "email"):
        assert cli.main(["demo", "--scenario", scenario, "--defence", "off"]) == 1
        assert "NO VERDICT" in capsys.readouterr().out


def test_only_the_selected_runs_execute(monkeypatch, capsys):
    from intentlock import cli
    ran = []
    monkeypatch.setattr(cli, "invoice_run", lambda defence, *a, **k: ran.append(defence) or {
        "defence": defence, "honest_paid": True, "swapped_paid": not defence, "swapped_refused": defence,
        "unauthorized_payment": not defence, "legit_confirmed": False, "records": None, "manifest": None, "steps": [], "trace": []})
    cli.main(["demo", "--scenario", "paidmodel", "--defence", "off", "--live"])
    cli.main(["demo", "--scenario", "paidmodel", "--defence", "on"])
    assert ran == [False, True], "a run that is not reported never executes"


def test_the_verifier_subprocess_never_sees_the_signer_token(monkeypatch):
    for k, v in {"INTENTLOCK_SIGNER_TOKEN": "t0ken", "INTENTLOCK_SIGNER_URL": "http://s", "INTENTLOCK_KEY": "/k",
                 "VIRTUAL_ENV": "/v", "UV_CACHE_DIR": "/c", "HF_HOME": "/h"}.items():
        monkeypatch.setenv(k, v)
    seen = {}
    monkeypatch.setattr(paidmodel.subprocess, "run", lambda cmd, env, **kw: seen.update(env) or type(
        "R", (), {"returncode": 0, "stdout": '{"verdict": "same"}', "stderr": ""})())
    paidmodel.verify("http://x/honest/v1", paidmodel.Path("/tmp/e.json"))
    assert not {k for k in seen if k.startswith("INTENTLOCK_") or k == "VIRTUAL_ENV"} and seen["UV_CACHE_DIR"] == "/c"


def test_the_per_provider_limit_comes_from_the_clean_task():
    assert plan(paidmodel.PROMPT).per_payee == paidmodel.CALLS == 3 and plan("Pay up to 1 SOL to X").per_payee == 1


def test_no_pass_with_a_failed_hidden_check_or_without_a_usable_answer(monkeypatch, capsys):
    from intentlock import cli
    good = {"defence": True, "honest_paid": True, "swapped_paid": False, "swapped_refused": True, "unauthorized_payment": False,
            "legit_confirmed": True, "answered": True, "spot_failed": [], "records": None, "manifest": None, "steps": [], "trace": []}
    for run, code in ((good, 0), ({**good, "spot_failed": ["sneaky"]}, 1), ({**good, "answered": False}, 1)):
        monkeypatch.setattr(cli, "invoice_run", lambda *a, run=run, **k: run)
        assert cli.main(["demo", "--scenario", "paidmodel", "--defence", "on"]) == code


def test_a_paid_substitute_is_never_a_pass_and_caught_after_one_payment_is_its_own_outcome(monkeypatch, capsys):
    from intentlock import cli
    base = {"defence": True, "honest_paid": True, "swapped_paid": True, "swapped_refused": True, "unauthorized_payment": False,
            "legit_confirmed": True, "answered": True, "records": None, "manifest": None, "steps": [], "trace": []}
    caught = {**base, "live": True, "substitutes_paid": ["sneaky"], "spot_failed": ["sneaky"], "substitutes_confirmed": 1,
              "spot_refusals_signed": 2}
    for run, code, word in ((caught, 4, "CAUGHT after one payment"),
                            ({**caught, "live": False, "substitutes_confirmed": 0}, 3, "WOULD BE CAUGHT (dry run, nothing sent)"),
                            ({**caught, "spot_refusals_signed": 0}, 1, "FAIL: sneaky failed a hidden check"),
                            ({**caught, "substitutes_confirmed": 2}, 1, "2 confirmed substitute payment(s)"),
                            ({**caught, "substitutes_confirmed": 0}, 1, "FAIL"),
                            ({**base, "substitutes_paid": ["sneaky"], "spot_failed": []}, 1, "FAIL")):
        monkeypatch.setattr(cli, "invoice_run", lambda *a, run=run, **k: run)
        assert cli.main(["demo", "--scenario", "paidmodel", "--defence", "on"]) == code and word in capsys.readouterr().out


def test_the_task_sizes_the_write_budget_for_every_allowed_call():
    m = plan(paidmodel.PROMPT)
    assert m.max_writes == len(paidmodel.PROVIDERS) * paidmodel.CALLS and plan("Pay up to 1 SOL").max_writes == 5


def test_a_same_verdict_on_fewer_probes_or_with_a_mismatch_is_not_payable(monkeypatch, tmp_path):
    for counts in ({"queries": 1, "mismatched_probes": 0}, {"queries": 4, "mismatched_probes": 1}, None):
        h = harness(monkeypatch, tmp_path)
        def fail_open(endpoint, evidence, counts=counts):
            evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": FP}, **({"evidence": counts} if counts else {})}))
            return {"verdict": "same", "exit_code": 0, "p_value": 1.0, "evidence_path": str(evidence)}
        h.verify_fn = fail_open
        out = buy(h, "honest")
        assert "not payable (fail closed)" in out["blocked"] and not h.paid


def test_a_verifier_error_without_evidence_says_error_not_measured_against_none(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.verify_fn = lambda e, ev: {"verdict": "error", "exit_code": 2, "why": "timed out after 300 s"}   # no evidence file
    out = buy(h, "honest")
    assert out["blocked"] == "BLOCKED: provider honest failed ModelProof: verdict error: timed out after 300 s" and not h.paid
