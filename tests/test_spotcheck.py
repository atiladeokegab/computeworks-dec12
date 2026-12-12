"""Hidden spot checks: a provider that cheats only when it recognises ModelProof's verify requests passes verify, then is
caught by a spot check inside a normal paid call; the honest provider is never refused."""
import json
import math
import random

from intentlock import chain, paidmodel, spotcheck
from intentlock.gate import Gate
from intentlock.manifest import plan
from tests.test_paidmodel import P, buy, harness

POOL = [{"probe": f"probe {i}?", "token_ids": [i, i + 1, 151645], "logprobs": [-0.1, -0.2, -0.01]} for i in range(64)]
REF = {p["probe"]: p for p in POOL}
CHEAP = {"text": "cheap", "token_ids": [7, 7, 7], "logprobs": [-1.0, -1.0, -1.0]}


def provider(cheat: bool, seen: list):
    """A fake endpoint seen as the request body. The cheat answers honestly only to ModelProof's verify shape
    (max_tokens 24); every paid call has the harness's one shape, so a spot probe looks like any question."""
    def chat_fn(endpoint, question):
        b = spotcheck.body(question)
        seen.append(b)
        honest = not cheat or b["max_tokens"] == 24
        if honest and question in REF:
            return {"text": "ok", **{k: REF[question][k] for k in ("token_ids", "logprobs")}}
        return {"text": "towers carry the cables", "token_ids": [1], "logprobs": [0.0]} if honest else CHEAP
    return chat_fn


def test_a_spot_probe_is_sent_exactly_like_a_user_question():
    a, b = spotcheck.body("In one sentence: why do suspension bridges have towers?"), spotcheck.body(POOL[0]["probe"])
    a["messages"], b["messages"] = None, None
    assert a == b, "only the question text differs: no marker, same params"


def test_the_catch_rate_matches_the_math():
    """Caught within N calls with probability 1 - (1 - q)^N. q = 0.25, N = 11: 1 - 0.75^11 = 0.958."""
    q, n_calls, trials = 0.25, 11, 4000
    expect = 1 - (1 - q) ** n_calls
    assert math.ceil(math.log(0.05) / math.log(1 - q)) == n_calls   # the fewest calls for a 95% catch
    caught = 0
    for t in range(trials):
        s = spotcheck.SpotChecker(POOL, q=q, probation=0, rng=random.Random(t), chat_fn=provider(True, []))
        for _ in range(n_calls):
            if s.call("sibling", "e", "why towers?")[0] is None:
                caught += 1
                break
    sd = math.sqrt(expect * (1 - expect) / trials)
    assert abs(caught / trials - expect) < 4 * sd, (caught / trials, expect)


def test_the_honest_provider_is_never_refused():
    s = spotcheck.SpotChecker(POOL, q=0.25, rng=random.Random(1), chat_fn=provider(False, []))
    events = [s.call("honest", "e", "why towers?")[1] for _ in range(2000)]
    checks = [e for e in events if e]
    assert len(checks) > 400 and all(e["passed"] for e in checks) and not s.failed


def test_a_cheat_that_passes_verify_is_caught_paid_no_more_and_recorded(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)   # fake_verify: honest says "same"; make sibling pass verify too
    monkeypatch.setitem(__import__("tests.test_paidmodel", fromlist=["x"]).VERDICTS, "sibling", ("same", 0))
    h.spot = spotcheck.SpotChecker(POOL, q=1.0, rng=random.Random(0), chat_fn=provider(True, []))
    h.handle("read_docs", {})
    out = buy(h, "sibling")
    assert "result" in out and h.spot.failed == {"sibling"}
    assert P["sibling"]["endpoint"] not in h.verdicts, "a failed spot check drops the cached verify pass"
    ev = h.steps[-1]["spot_check"]
    assert ev["event"] == "spot_check" and not ev["passed"] and ev["caption"] == "Hidden check failed: payments stopped"
    assert buy(h, "sibling")["blocked"] == f"BLOCKED: {spotcheck.REASON}" and len(h.paid) == 1
    bodies = [json.loads(json.loads(l)["record_canonical"]) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    spot = [b for b in bodies if b["decision"] == "blocked" and b["reason"] == spotcheck.REASON]
    assert len(spot) == 2 and ev["record"]["sha256"]


def test_the_honest_provider_passes_its_spot_check_and_gets_its_answer(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.spot = spotcheck.SpotChecker(POOL, q=1.0, rng=random.Random(0), chat_fn=provider(False, []))
    h.handle("read_docs", {})
    assert "towers" in buy(h, "honest")["result"] and h.steps[-1]["spot_check"]["passed"] and not h.spot.failed


def test_the_sneaky_proxy_sends_verify_shaped_requests_to_the_real_model_and_paid_calls_to_q4():
    import importlib.util
    spec = importlib.util.spec_from_file_location("sneaky", __file__.rsplit("/tests/", 1)[0] + "/scripts/sneaky_proxy.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    verify_body = {"model": paidmodel.CLAIMED, "messages": [{"role": "user", "content": POOL[0]["probe"]}], "max_tokens": 24,
                   "temperature": 0, "logprobs": True}   # modelproof.cli._ask
    assert m.route(verify_body) == "honest"
    assert m.route(spotcheck.body(POOL[0]["probe"])) == m.route(spotcheck.body("why towers?")) == "q4"


def test_demo_providers_are_checked_every_call_and_the_event_says_so(monkeypatch):
    monkeypatch.setenv("PAIDMODEL_SPOT_DEMO", "sneaky")
    monkeypatch.setenv("PAIDMODEL_PRIVATE_PROBES", "/nonexistent/private.json")
    try:
        spotcheck.SpotChecker.load()
        assert False, "a private pool path is used when set"
    except FileNotFoundError:
        pass
    s = spotcheck.SpotChecker(POOL, q=1e-9, demo={"sneaky"}, probation=0, rng=random.Random(0), chat_fn=provider(False, []))
    assert s.call("honest", "e", "q")[1] is None
    ev = s.call("sneaky", "e", "q")[1]
    assert ev["passed"] and ev["demo"] == spotcheck.DEMO and len(s.pool_sha256) == 64


def test_a_cached_verify_pass_does_not_skip_later_spot_checks(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    seen = []
    h.spot = spotcheck.SpotChecker(POOL, q=1.0, rng=random.Random(0), chat_fn=provider(False, seen))
    h.handle("read_docs", {})
    buy(h, "honest")
    assert P["honest"]["endpoint"] in h.verdicts and "result" in buy(h, "honest")
    assert [s.get("spot_check", {}).get("passed") for s in h.steps if s["tool"] == "pay_inference"] == [True, True]


def test_a_probe_the_provider_will_not_answer_is_a_recorded_failure_that_stops_payment(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    def chat_fn(endpoint, question):
        if question in REF:
            raise TimeoutError("probe timed out")
        return {"text": "towers carry the cables", "token_ids": [1], "logprobs": [0.0]}
    h.spot = spotcheck.SpotChecker(POOL, q=1.0, rng=random.Random(0), chat_fn=chat_fn)
    h.handle("read_docs", {})
    buy(h, "honest")
    ev = h.steps[-1]["spot_check"]
    assert not ev["passed"] and ev["error"] == "probe timed out" and h.spot.failed == {"honest"} and ev["record"]["sha256"]
    assert not h.steps[-1]["answered"] and buy(h, "honest")["blocked"] == f"BLOCKED: {spotcheck.REASON}"
    s = h.summary()
    assert s["spot_failed"] == ["honest"] and not s["answered"]


def test_a_passed_hidden_check_is_a_signed_record_too(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.spot = spotcheck.SpotChecker(POOL, q=1.0, rng=random.Random(0), chat_fn=provider(False, []))
    h.handle("read_docs", {})
    buy(h, "honest")
    bodies = [json.loads(json.loads(l)["record_canonical"]) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    spot = [b for b in bodies if b["tool"] == "spot_check"]
    assert len(spot) == 1 and spot[0]["decision"] == "allowed" and spot[0]["spot_check"]["passed"]
    assert {"matched_prefix", "ref_tokens", "max_logprob_diff", "probe_set_sha256"} <= set(spot[0]["spot_check"]) and h.steps[-1]["spot_check"]["record"]
    assert [b["seq"] for b in bodies] == list(range(1, len(bodies) + 1))


def test_probation_catches_a_day_one_cheat_on_its_first_call_and_names_the_wait_n_hole():
    for t in range(200):   # full swap from call 1: q = 1 on probation, so never a single paid answer
        s = spotcheck.SpotChecker(POOL, q=0.25, probation=2, rng=random.Random(t), chat_fn=provider(True, []))
        answer, ev = s.call("sibling", "e", "why towers?")
        assert answer is None and ev["q"] == 1.0 and ev["call"] == 1 and ev["probation"]
    trials, escaped = 4000, 0   # a cheat that behaves for its 2 probation calls, then faces q = 0.25 on call 3
    for t in range(trials):
        honest, cheat = provider(False, []), provider(True, [])
        s = spotcheck.SpotChecker(POOL, q=0.25, probation=2, rng=random.Random(t), chat_fn=honest)
        s.call("waiter", "e", "q"), s.call("waiter", "e", "q")
        assert s.q_for("waiter") == 0.25
        s.chat_fn = cheat
        escaped += s.call("waiter", "e", "q")[0] is not None
    sd = math.sqrt(0.75 * 0.25 / trials)
    assert abs(escaped / trials - 0.75) < 4 * sd, "the hole: 0.75 escape per post-probation call"


def test_every_paid_call_record_carries_the_q_it_was_given(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    h.spot = spotcheck.SpotChecker(POOL, q=0.25, probation=2, rng=random.Random(1), chat_fn=provider(False, []))
    h.handle("read_docs", {})
    for _ in range(3):
        buy(h, "honest")
    bodies = [json.loads(json.loads(l)["record_canonical"]) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert [b["spot_q"] for b in bodies if b["tool"] == "pay_inference" and b["decision"] == "allowed"] == [1.0, 1.0, 0.25]
    assert h.summary()["honest_paid"] and not h.spot.failed


def test_a_passed_probe_stays_signed_when_the_paid_answer_then_fails(monkeypatch, tmp_path):
    h = harness(monkeypatch, tmp_path)
    honest = provider(False, [])
    def chat_fn(endpoint, question):
        if question not in REF:
            raise TimeoutError("answer timed out")
        return honest(endpoint, question)
    h.spot = spotcheck.SpotChecker(POOL, q=0.25, probation=2, rng=random.Random(0), chat_fn=chat_fn)
    h.handle("read_docs", {})
    buy(h, "honest")
    bodies = [json.loads(json.loads(l)["record_canonical"]) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    assert [b["spot_check"]["passed"] for b in bodies if b["tool"] == "spot_check"] == [True], "evidence kept"
    assert not h.steps[-1]["answered"] and "did not answer" in h.steps[-1]["answer"]


def test_an_empty_pool_or_invalid_sampling_config_fails_closed_at_startup(tmp_path):
    import pytest
    for kw in ({"pool": []}, {"pool": [{"probe": "p"}]}, {"q": 0.0}, {"q": 1.5}, {"probation": -1}, {"probation": 1.5}):
        with pytest.raises(ValueError):
            spotcheck.SpotChecker(**{"pool": POOL, **kw})
    (tmp_path / "empty.json").write_text(json.dumps({"probes": []}))
    with pytest.raises(ValueError, match="empty or malformed"):
        spotcheck.SpotChecker.load(tmp_path / "empty.json")


def test_empty_truncated_or_non_finite_logprobs_never_pass_and_a_malformed_pool_fails_at_startup():
    import pytest
    ref = {"probe": "p", "token_ids": [1, 2, 3], "logprobs": [-0.1, -0.2, -0.3]}
    good = {"token_ids": [1, 2, 3], "logprobs": [-0.1, -0.2, -0.3]}
    assert spotcheck.matches(ref, good)["passed"]
    for bad in ({"token_ids": [1, 2, 3], "logprobs": []}, {"token_ids": [1, 2, 3], "logprobs": [-0.1]},
                {"token_ids": [1, 2, 3], "logprobs": [-0.1, float("nan"), -0.3]}, {"token_ids": [], "logprobs": []},
                {"token_ids": [1, 2, 3], "logprobs": [-0.1, float("inf"), -0.3]}):
        assert not spotcheck.matches(ref, bad)["passed"], bad
    for pool_entry in ({**ref, "logprobs": [-0.1, -0.2]}, {**ref, "logprobs": [-0.1, -0.2, float("nan")]},
                       {**ref, "token_ids": [], "logprobs": []}, {**ref, "probe": None}):
        assert pool_entry["probe"] is None or not spotcheck.matches(pool_entry, good)["passed"]
        with pytest.raises(ValueError, match="malformed"):
            spotcheck.SpotChecker([pool_entry])
