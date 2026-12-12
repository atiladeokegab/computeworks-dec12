"""Per-shop models (PAIDMODEL_SHOPS): N models, each shop verified against its own reference and paid only when its own
owner-signed passport names that model and the fingerprint ModelProof measured against (verify, kit, RPC mocked)."""
import importlib
import json

import pytest
from solders.keypair import Keypair

import intentlock.kitbridge as kb
from intentlock import chain, passport
from intentlock.gate import Gate
from intentlock.manifest import plan

MODELS = {"Qwen/Qwen3-1.7B": "a" * 64, "Qwen/Qwen3-0.6B": "b" * 64, "Qwen/Qwen3.5-0.8B": "c" * 64}


def model_files(tmp_path, model, fp):
    tag = model.split("/")[1]
    snap = tmp_path / f"snap-{tag}"
    snap.mkdir()
    (snap / "w.safetensors").write_bytes(tag.encode())
    ref = tmp_path / f"ref-{tag}.json"
    ref.write_text(json.dumps({"model": model, "fingerprint_sha256": fp, "probes": [{"probe": "p", "token_ids": [1], "logprobs": [0.0]}]}))
    kp = Keypair()
    p = passport.sign(passport.build(kp.pubkey(), ref, snap), kp)
    out = tmp_path / f"passport-{tag}.json"
    out.write_text(json.dumps(p))
    return ref, out, p


@pytest.fixture
def shops(tmp_path, monkeypatch):
    """Three models, an honest and a fake shop each: the fake claims the model but serves another."""
    entries, i = [], 0
    for model, fp in MODELS.items():
        ref, out, p = model_files(tmp_path, model, fp)
        for role in ("honest", "substitute"):
            i += 1
            entries.append({"name": f"{role}-{model.split('/')[1]}", "endpoint": f"http://127.0.0.1:{9000 + i}/v1",
                            "wallet": str(Keypair().pubkey()), "claimed_model": model, "reference": str(ref),
                            "passport": str(out), "passport_sha256": p["sha256"], "role": role})
    cfg = tmp_path / "shops.json"
    cfg.write_text(json.dumps({"shops": entries}))
    monkeypatch.setenv("PAIDMODEL_SHOPS", str(cfg))
    import intentlock.paidmodel as pm
    pm = importlib.reload(pm)
    yield pm, pm.PROVIDERS
    monkeypatch.delenv("PAIDMODEL_SHOPS")
    importlib.reload(pm)


def harness(pm, tmp_path, monkeypatch, verify_fn):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(kb, "bridge", lambda op, **kw: {"ok": True, "tx": "SIG", "url": "u", "confirmation": {"status": "confirmed"},
                                                         "commitment": {"commitment": "c"}})
    led = chain.Ledger(Keypair(), tmp_path / "r.jsonl", "run", "m" * 64)
    return pm.Harness(Gate(plan(pm.PROMPT), led), live=True, passport_registered=True, verify_fn=verify_fn, ask_fn=lambda e, q: "ok")


def honest_verifier(seen):
    """Each honest shop matches the reference it was checked against; each fake does not."""
    def fn(endpoint, evidence, claimed, reference):
        seen.append((endpoint, claimed, reference))
        fp = json.loads(open(reference).read())["fingerprint_sha256"]
        same = "honest" in json.dumps([e for e in SHOPS if e["endpoint"] == endpoint])
        evidence.write_text(json.dumps({"reference": {"fingerprint_sha256": fp}, "evidence": {"queries": 4, "mismatched_probes": 0 if same else 2}}))
        return {"verdict": "same" if same else "substituted", "exit_code": 0 if same else 1, "evidence_path": str(evidence)}
    return fn


SHOPS = []


def buy(pm, h, shop):
    return h.handle("pay_inference", {"provider": shop["name"], "endpoint": shop["endpoint"], "claimed_model": shop["claimed_model"],
                                      "to": shop["wallet"], "lamports": pm.PRICE, "question": "q"})


def test_n_models_each_shop_verified_against_its_own_reference_honest_paid_fakes_refused(shops, tmp_path, monkeypatch):
    pm, entries = shops
    SHOPS[:] = entries
    seen = []
    h = harness(pm, tmp_path, monkeypatch, honest_verifier(seen))
    assert plan(pm.PROMPT).payees == {e["wallet"] for e in entries} and plan(pm.PROMPT).max_writes == 6 * 3
    for e in entries:
        out = buy(pm, h, e)
        assert ("result" in out) is (e["role"] == "honest"), (e["name"], out)
    assert {(c, r) for _, c, r in seen} == {(e["claimed_model"], str(__import__("pathlib").Path(e["reference"]).resolve())) for e in entries}
    s = h.summary()
    assert s["honest_paid"] and not s["swapped_paid"] and s["swapped_refused"]
    bodies = [json.loads(json.loads(l)["record_canonical"]) for l in (tmp_path / "r.jsonl").read_text().splitlines()]
    paid = [b for b in bodies if b["decision"] == "allowed" and b["tool"] == "pay_inference"]
    assert {b["passport"]["model_id"] for b in paid} == set(MODELS), "each paid call names its own model's passport"


def test_a_shop_checked_against_the_wrong_reference_is_not_paid(shops, tmp_path, monkeypatch):
    pm, entries = shops
    SHOPS[:] = entries
    honest_b = next(e for e in entries if e["name"] == "honest-Qwen3-0.6B")
    honest_b["reference"] = next(e for e in entries if e["claimed_model"] == "Qwen/Qwen3-1.7B")["reference"]   # misconfigured
    h = harness(pm, tmp_path, monkeypatch, honest_verifier([]))
    out = buy(pm, h, honest_b)
    assert "not checked against the passport's fingerprint" in out["blocked"] and not h.paid


def test_a_passport_whose_hash_or_model_does_not_match_the_shop_is_not_paid(shops, tmp_path, monkeypatch):
    pm, entries = shops
    SHOPS[:] = entries
    honest_c = next(e for e in entries if e["name"] == "honest-Qwen3.5-0.8B")
    h = harness(pm, tmp_path, monkeypatch, honest_verifier([]))
    honest_c["passport_sha256"] = "0" * 64
    assert "no model passport pinned" in buy(pm, h, honest_c)["blocked"]
    other = next(e for e in entries if e["claimed_model"] == "Qwen/Qwen3-1.7B")
    honest_c.update(passport=other["passport"], passport_sha256=other["passport_sha256"])
    assert "its passport names Qwen/Qwen3-1.7B" in buy(pm, h, honest_c)["blocked"] and not h.paid


def test_hidden_checks_use_each_shops_own_fingerprint_pool():
    import random
    from intentlock import spotcheck
    a = [{"probe": "pa", "token_ids": [1, 2], "logprobs": [0.0, 0.0]}]
    b = [{"probe": "pb", "token_ids": [3, 4], "logprobs": [0.0, 0.0]}]
    asked = []
    def chat(endpoint, question):
        asked.append(question)
        return {"text": "x", "token_ids": [3, 4] if question == "pb" else [1, 2], "logprobs": [0.0, 0.0]}
    s = spotcheck.SpotChecker(a, q=1.0, pools={"shop-b": b}, rng=random.Random(0), chat_fn=chat)
    ev = s.probe("shop-b", "e")
    assert asked == ["pb"] and ev["passed"] and ev["probe_set_sha256"] == spotcheck.pool_hash(b) != spotcheck.pool_hash(a)
    with pytest.raises(ValueError):
        spotcheck.SpotChecker(a, pools={"shop-b": []})
