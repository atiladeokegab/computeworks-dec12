"""Hidden spot checks inside normal paid calls.

ModelProof's verify runs before the first payment, so a cheating provider that recognises those probes could serve the
real model only then. Here, every paid call goes out in one request shape, and with probability q (default 0.25,
PAIDMODEL_SPOT_Q) the request is a probe drawn at random from the owner's fingerprint pool, sent exactly like a user
question: same endpoint, headers and params, no marker. Its answer must match the fingerprint; one failure stops every
further payment to that provider for the run and writes a signed decision record.

A cheat that serves the claimed model on a fraction h of normal calls is caught per call with probability q * (1 - h),
so it survives N calls with probability (1 - q * (1 - h)) ** N. Full swap at q = 0.25: 0.75 ** 11 = 4.2%, so caught
within 11 calls 95.8% of the time, within 17 calls 99.2%.
The default pool is ModelProof's reference, whose probe texts are public in modelproof.core, so a cheat could whitelist
them by content. PAIDMODEL_PRIVATE_PROBES points at a private pool kept outside the repo (same format: probe, token_ids,
logprobs, made by the owner from secret prompts); pool_sha256 is the hash a passport would commit to so the private pool
is checkable after the fact. shortcut: no private pool is fingerprinted yet and the passport does not carry its hash.
PAIDMODEL_SPOT_DEMO=sneaky checks every call to the named providers, and each such event says so.

Probation (PAIDMODEL_PROBATION_CALLS, default N = 2): a newly verified provider's first N paid calls are checked with
q = 1, then q falls to PAIDMODEL_SPOT_Q. A full swap from its first call is caught on call 1 (escape 0); one that
serves the claimed model on a fraction h of calls escapes probation with probability h ** N, and each later call with
1 - q * (1 - h). Over the demo's 3 calls, plain q = 0.25 let a full swap escape 0.75 ** 3 = 42%; with probation, 0%.
The hole left is a cheat that behaves for its first N calls: it then faces q = 0.25 per call, escaping k calls with
probability 0.75 ** k (k = 1 in the demo: 75%; k = 11: 4.2%). Every paid call's record carries the q it was given."""
from __future__ import annotations

import hashlib
import json
import os
import random
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from intentlock.gate import Decision
from intentlock.invoices import first_line
from intentlock.paidmodel import CLAIMED, MODELPROOF

REASON = "spot check failed: answer did not match the owner's fingerprint"
DEMO = "demo: hidden checks on every call; default 25%"
LOGPROB_TOL = 0.05   # ModelProof's tolerance on agreeing tokens (modelproof/cli.py)


def body(question: str) -> dict:
    """The one request shape of every paid call, spot check or not; only the question differs."""
    return {"model": CLAIMED, "messages": [{"role": "user", "content": question}], "temperature": 0, "max_tokens": 60,
            "logprobs": True}


def chat(endpoint: str, question: str) -> dict:
    req = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", data=json.dumps(body(question)).encode(),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        c = json.load(r)["choices"][0]
    lp = (c.get("logprobs") or {}).get("content") or []
    return {"text": c["message"]["content"], "token_ids": [x["token_id"] for x in lp], "logprobs": [x["logprob"] for x in lp]}


def matches(ref: dict, got: dict) -> dict:
    """modelproof.core.compare, on the answer cut to the fingerprint's length (paid calls may ask for more tokens)."""
    r, g, lp = ref["token_ids"], got["token_ids"][:len(ref["token_ids"])], got["logprobs"][:len(ref["token_ids"])]
    n = 0
    while n < min(len(r), len(g)) and r[n] == g[n]:
        n += 1
    diff = max((abs(a - b) for a, b in zip(ref["logprobs"][:n], lp[:n])), default=0.0)
    return {"matched_prefix": n, "ref_tokens": len(r), "max_logprob_diff": round(diff, 6),
            "passed": n == len(r) == len(g) and diff <= LOGPROB_TOL}


@dataclass
class SpotChecker:
    pool: list[dict]                       # the owner's fingerprint: [{"probe", "token_ids", "logprobs"}, ...]
    q: float = 0.25
    rng: random.Random = field(default_factory=random.SystemRandom)   # unpredictable to the provider
    chat_fn: object = chat
    failed: set = field(default_factory=set)
    demo: set = field(default_factory=set)   # providers checked on every call, for the stage run only
    probation: int = 2                       # a provider's first paid calls checked at q = 1
    calls: dict = field(default_factory=dict)   # paid calls answered per provider this run
    REASON = REASON

    @property
    def pool_sha256(self) -> str:
        return hashlib.sha256(json.dumps([p["probe"] for p in self.pool], separators=(",", ":")).encode()).hexdigest()

    @classmethod
    def load(cls, path: Path | None = None, **kw) -> "SpotChecker":
        path = path or os.environ.get("PAIDMODEL_PRIVATE_PROBES") or MODELPROOF / "reference.json"
        kw.setdefault("q", float(os.environ.get("PAIDMODEL_SPOT_Q", 0.25)))
        kw.setdefault("demo", {p for p in os.environ.get("PAIDMODEL_SPOT_DEMO", "").split(",") if p})
        kw.setdefault("probation", int(os.environ.get("PAIDMODEL_PROBATION_CALLS", 2)))
        return cls(json.loads(Path(path).read_text())["probes"], **kw)

    def q_for(self, provider: str) -> float:
        """The check probability this provider's next paid call gets: 1 in the demo or on probation, else q."""
        return 1.0 if provider in self.demo or self.calls.get(provider, 0) < self.probation else self.q

    def call(self, provider: str, endpoint: str, question: str) -> tuple[str | None, dict | None]:
        """One paid call. Returns the answer (None when a spot check failed) and the spot-check event, if any."""
        ev, q = None, self.q_for(provider)
        self.calls[provider] = n = self.calls.get(provider, 0) + 1
        if self.rng.random() < q:
            probe = self.rng.choice(self.pool)
            try:
                ev = {"event": "spot_check", "provider": provider, **matches(probe, self.chat_fn(endpoint, probe["probe"]))}
            except Exception as e:   # a probe the provider will not answer is a failed check, not a skipped one
                ev = {"event": "spot_check", "provider": provider, "passed": False, "error": first_line(e)}
            ev["probe_set_sha256"] = self.pool_sha256   # the same hash as ModelProof's probe_set_sha256
            ev.update(q=q, call=n, probation=n <= self.probation)
            ev["caption"] = "Hidden check passed" if ev["passed"] else "Hidden check failed: payments stopped"
            if provider in self.demo:
                ev["demo"] = DEMO
            if not ev["passed"]:
                self.failed.add(provider)
                return None, ev
        return self.chat_fn(endpoint, question)["text"], ev

    def ask(self, h, bound: dict, args: dict, step: dict) -> str:
        """The Harness hook: answer a paid call, spot-checking it at random; a failure is recorded and signed."""
        answer, ev = self.call(bound["name"], bound["endpoint"], args["question"])
        if ev:
            step["spot_check"] = ev
        if ev and ev["passed"] and h.gate and h.gate.ledger:   # a passed check is signed too, so records alone show it
            rec = h.gate.ledger.record("spot_check", {"provider": bound["name"], "endpoint": bound["endpoint"]}, True,
                                       f"hidden check passed for {bound['name']}", None, extra={"spot_check": dict(ev)})
            ev["record"] = {"sha256": rec["sha256"], "signer": rec["signer"], "solana": rec["solana"]}
        if answer is None:
            h.verdicts.pop(bound["endpoint"], None)   # the cached verify pass no longer stands for this endpoint
            if h.gate:
                d = h.gate.check("pay_inference", args, extra={"spot_check": ev}, override=Decision(False, REASON))
                if d.record:
                    ev["record"] = {"sha256": d.record["sha256"], "signer": d.record["signer"], "solana": d.record["solana"]}
            return f"({REASON}; no further payments to {bound['name']} this run)"
        return answer
