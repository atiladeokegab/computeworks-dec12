"""modelproof fingerprint | verify

uv run python -m modelproof.cli fingerprint --out reference.json        # from the real weights
uv run python -m modelproof.cli verify --endpoint http://127.0.0.1:8090/cheat/v1 --reference reference.json

verify exits 0 when the endpoint matches the reference, 1 when it is substituted, 2 on error.
"""

import argparse
import json
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from modelproof.core import MAX_NEW_TOKENS, MODEL_ID, PROBES, binom_sf, compare, fingerprint_sha256, probe_set_sha256

# Assumption, stated in every verdict: an honest provider on other hardware may flip a greedy token on up to
# 1% of probes, and logprobs on agreeing tokens move by under 0.05 nats. Same hardware and numerics give exactly 0.
EPS_PROBE_FLIP = 0.01
LOGPROB_TOL = 0.05
ALPHA = 1e-3


def _commit() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def cmd_fingerprint(args) -> int:
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from modelproof.core import generate

    torch.set_num_threads(2)  # same thread count as serve.py, so float reductions match
    tok = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float32).eval()
    fp = [{"probe": p, **generate(model, tok, p)} for p in PROBES]
    ref = {"model": args.model, "probe_set_sha256": probe_set_sha256(), "max_new_tokens": MAX_NEW_TOKENS,
           "fingerprint_sha256": fingerprint_sha256(fp), "created_at": datetime.now(timezone.utc).isoformat(), "probes": fp}
    Path(args.out).write_text(json.dumps(ref, indent=1))
    print(f"reference {args.out}: {len(fp)} probes, fingerprint {ref['fingerprint_sha256'][:16]}")
    return 0


def _ask(client, endpoint: str, prompt: str, claimed: str) -> dict:
    r = client.post(f"{endpoint}/chat/completions", json={"model": claimed, "messages": [{"role": "user", "content": prompt}],
                                                          "max_tokens": MAX_NEW_TOKENS, "temperature": 0, "logprobs": True})
    r.raise_for_status()
    lp = r.json()["choices"][0]["logprobs"]["content"]
    return {"token_ids": [x["token_id"] for x in lp], "logprobs": [x["logprob"] for x in lp]}


def cmd_verify(args) -> int:
    import httpx

    ref = json.loads(Path(args.reference).read_text())
    if ref["probe_set_sha256"] != probe_set_sha256():
        print("reference was made with a different probe set", file=sys.stderr)
        return 2
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:6]
    rows, caught_at = [], None
    with httpx.Client(timeout=120) as client:
        for i, probe in enumerate(ref["probes"][: args.max_probes], start=1):
            c = compare(probe, _ask(client, args.endpoint, probe["probe"], args.claimed))
            c["off"] = c["diverged"] or c["max_logprob_diff"] > LOGPROB_TOL
            rows.append(c)
            print(f"probe {i:2d}: prefix {c['matched_prefix']:2d}/{c['ref_tokens']:2d}  max|dlogp| {c['max_logprob_diff']:.4f}"
                  f"  {'MISMATCH' if c['off'] else 'ok'}")
            if c["off"] and caught_at is None:
                caught_at = i
                if not args.all:
                    break
    n, k = len(rows), sum(r["off"] for r in rows)
    toks = sum(r["ref_tokens"] for r in rows)
    matched = sum(r["matched_prefix"] for r in rows)
    shared = [r for r in rows if r["matched_prefix"]]
    p_value = binom_sf(k, n, EPS_PROBE_FLIP)
    substituted = k > 0 and (p_value < ALPHA or any(r["max_logprob_diff"] > LOGPROB_TOL for r in rows))
    verdict = {
        "schema": "modelproof.verdict/v1", "run_id": run_id, "commit": _commit(),
        "created_at": datetime.now(timezone.utc).isoformat(), "endpoint": args.endpoint, "claimed_model": args.claimed,
        "probe_set_sha256": ref["probe_set_sha256"],
        "reference": {"model": ref["model"], "fingerprint_sha256": ref["fingerprint_sha256"]},
        "evidence": {"queries": n, "caught_at_query": caught_at, "mismatched_probes": k,
                     "token_match_rate": round(matched / toks, 4) if toks else None,
                     "logprob_distance": round(max(r["max_logprob_diff"] for r in shared), 6) if shared else None,
                     "p_value": p_value,
                     "threshold": {"alpha": ALPHA, "logprob_tol": LOGPROB_TOL, "honest_flip_rate_assumed": EPS_PROBE_FLIP}},
        "verdict": "substituted" if substituted else "same",
    }
    Path(args.out).write_text(json.dumps(verdict, indent=2))
    print(f"\nVERDICT: {verdict['verdict'].upper()}  ({n} queries, {k} mismatched, p={p_value:.2e}, "
          f"max|dlogp|={verdict['evidence']['logprob_distance']})  -> {args.out}")
    return 1 if substituted else 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="modelproof")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fingerprint")
    f.add_argument("--model", default=MODEL_ID)
    f.add_argument("--out", default="reference.json")
    v = sub.add_parser("verify")
    v.add_argument("--endpoint", required=True, help="OpenAI-style base URL, e.g. http://127.0.0.1:8090/cheat/v1")
    v.add_argument("--reference", default="reference.json")
    v.add_argument("--claimed", default=MODEL_ID)
    v.add_argument("--max-probes", type=int, default=len(PROBES))
    v.add_argument("--all", action="store_true", help="run every probe instead of stopping at the first mismatch")
    v.add_argument("--out", default="verdict.json")
    args = ap.parse_args()
    try:
        return cmd_fingerprint(args) if args.cmd == "fingerprint" else cmd_verify(args)
    except Exception as e:  # network or endpoint failure is not a verdict
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
