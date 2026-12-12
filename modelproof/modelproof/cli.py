"""modelproof fingerprint | verify

uv run python -m modelproof.cli fingerprint --out reference.json        # from the real weights
uv run python -m modelproof.cli verify --endpoint http://127.0.0.1:8090/cheat/v1 --reference reference.json

verify exits 0 when the endpoint matches the reference, 1 when it is substituted, 2 on error.
"""

import argparse
import csv
import hashlib
import json
import os
import platform
import random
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
    probes = [l.strip() for l in open(args.probes) if l.strip()] if args.probes else PROBES
    fp = [{"probe": p, **generate(model, tok, p)} for p in probes]
    ref = {"model": args.model, "probe_set_sha256": probe_set_sha256(probes), "max_new_tokens": MAX_NEW_TOKENS,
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
    if ref["probe_set_sha256"] != probe_set_sha256([p["probe"] for p in ref["probes"]]):  # public or private pool
        print("reference probes do not match its probe_set_sha256", file=sys.stderr)
        return 2
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:6]
    rows, caught_at = [], None
    sample = random.Random(run_id).sample(ref["probes"], min(args.max_probes, len(ref["probes"])))  # hidden, per run
    log = sys.stderr if args.json else sys.stdout
    with httpx.Client(timeout=120) as client:
        for i, probe in enumerate(sample, start=1):
            c = compare(probe, _ask(client, args.endpoint, probe["probe"], args.claimed))
            c["off"] = c["diverged"] or c["max_logprob_diff"] > LOGPROB_TOL
            rows.append(c)
            print(f"probe {i:2d}: prefix {c['matched_prefix']:2d}/{c['ref_tokens']:2d}  max|dlogp| {c['max_logprob_diff']:.4f}"
                  f"  {'MISMATCH' if c['off'] else 'ok'}", file=log)
            if c["off"] and caught_at is None:
                caught_at = i
            k_now = sum(r["off"] for r in rows)  # stop only once the evidence is decisive, not at the first flip
            if not args.all and k_now and (binom_sf(k_now, i, EPS_PROBE_FLIP) < ALPHA or c["max_logprob_diff"] > LOGPROB_TOL):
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
        "verdict": "substituted" if substituted else "inconclusive" if k else "same",
    }
    body = json.dumps(verdict, indent=2)
    Path(args.out).write_text(body)
    if args.json:
        print(json.dumps({"verdict": verdict["verdict"], "claimed_model": args.claimed, "endpoint": args.endpoint,
                          "queries": n, "p_value": p_value, "probe_set_sha256": ref["probe_set_sha256"], "evidence_sha256": hashlib.sha256(body.encode()).hexdigest(),
                          "evidence_path": str(Path(args.out).resolve()), "run_id": run_id, "commit": verdict["commit"]}))
        return 1 if substituted else 2 if k else 0
    print(f"\nVERDICT: {verdict['verdict'].upper()}  ({n} queries, {k} mismatched, p={p_value:.2e}, "
          f"max|dlogp|={verdict['evidence']['logprob_distance']})  -> {args.out}")
    return 1 if substituted else 2 if k else 0  # 2: a deviation too small to call, so the harness blocks without accusing


CANARY = ("What is 17 multiplied by 23?", "391")  # the naive check: one known question with a known answer
SWAPPED = {"honest": None, "sibling": "Qwen/Qwen3-0.6B", "q4": "Qwen/Qwen3-1.7B, 4-bit RTN", "perturb": "Qwen/Qwen3-1.7B + noise"}


def cmd_measure(args) -> int:
    """One call = one hidden probe. Flagged by ModelProof if tokens diverge or logprobs move past the tolerance.
    Naive baselines: trust the response's model field; and one canary question per provider."""
    import httpx

    ref = json.loads(Path(args.reference).read_text())
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-measure-" + uuid.uuid4().hex[:6]
    out = Path("runs") / run_id
    out.mkdir(parents=True, exist_ok=True)
    rows, summary = [], {}
    with httpx.Client(timeout=300) as client:
        for prov in args.providers.split(","):
            url = f"{args.base}/{prov}/v1/chat/completions"
            canary = client.post(url, json={"model": args.claimed, "messages": [{"role": "user", "content": CANARY[0]}], "max_tokens": 256}).json()
            canary_ok = CANARY[1] in canary["choices"][0]["message"]["content"]
            flagged = field_flagged = 0
            t0 = time.time()
            for i in range(args.calls):
                probe = ref["probes"][i % len(ref["probes"])]
                r = client.post(url, json={"model": args.claimed, "messages": [{"role": "user", "content": probe["probe"]}],
                                           "max_tokens": MAX_NEW_TOKENS, "temperature": 0, "logprobs": True}).json()
                lp = r["choices"][0]["logprobs"]["content"]
                c = compare(probe, {"token_ids": [x["token_id"] for x in lp], "logprobs": [x["logprob"] for x in lp]})
                off = c["diverged"] or c["max_logprob_diff"] > LOGPROB_TOL
                field_off = r.get("model") != args.claimed
                flagged += off
                field_flagged += field_off
                rows.append({"run_id": run_id, "provider": prov, "serves": SWAPPED.get(prov) or args.claimed, "call": i + 1,
                             "probe_index": i % len(ref["probes"]), "matched_prefix": c["matched_prefix"],
                             "ref_tokens": c["ref_tokens"], "max_logprob_diff": round(c["max_logprob_diff"], 6),
                             "modelproof_flagged": off, "model_field_flagged": field_off, "canary_flagged": not canary_ok})
            summary[prov] = {"serves": SWAPPED.get(prov) or args.claimed, "calls": args.calls,
                             "modelproof_flagged": flagged, "model_field_flagged": field_flagged,
                             "canary_flagged": (not canary_ok) * args.calls, "seconds": round(time.time() - t0)}
            print(f"{prov:8s} serves {summary[prov]['serves']}: ModelProof flagged {flagged}/{args.calls}, "
                  f"model field {field_flagged}/{args.calls}, canary {'FAILED' if not canary_ok else 'passed'}", flush=True)
    with open(out / "calls.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    swapped = [p for p in summary if p != "honest"]
    result = {"run_id": run_id, "commit": _commit(), "claimed_model": args.claimed,
              "hardware": f"{platform.machine()} CPU, {platform.system()}, torch 2 threads, fp32",
              "probe_set_sha256": ref["probe_set_sha256"], "reference_fingerprint_sha256": ref["fingerprint_sha256"],
              "logprob_tol": LOGPROB_TOL, "providers": summary,
              # flat keys for the demo chart
              "honest_calls": summary.get("honest", {}).get("calls"),
              "honest_false_refusals": summary.get("honest", {}).get("modelproof_flagged"),
              "swapped_calls": sum(summary[p]["calls"] for p in swapped),
              "swapped_caught": sum(summary[p]["modelproof_flagged"] for p in swapped),
              "swapped_caught_naive_model_field": sum(summary[p]["model_field_flagged"] for p in swapped),
              "swapped_caught_naive_canary": sum(summary[p]["canary_flagged"] for p in swapped)}
    (out / "summary.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != "providers"}, indent=2))
    print(f"-> {out}/summary.json, {out}/calls.csv")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="modelproof")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fingerprint")
    f.add_argument("--model", default=MODEL_ID)
    f.add_argument("--out", default="reference.json")
    f.add_argument("--probes", help="private pool: one secret prompt per line (default: the public set)")
    v = sub.add_parser("verify")
    v.add_argument("--endpoint", required=True, help="OpenAI-style base URL, e.g. http://127.0.0.1:8090/cheat/v1")
    v.add_argument("--reference", default=os.environ.get("MODELPROOF_REFERENCE", "reference.json"),
                   help="default $MODELPROOF_REFERENCE: a private pool kept only on the checker host")
    v.add_argument("--claimed", "--claimed-model", dest="claimed", default=MODEL_ID)
    v.add_argument("--max-probes", type=int, default=4, help="hidden probes drawn at random per check")
    v.add_argument("--all", action="store_true", help="run every drawn probe instead of stopping at the first mismatch")
    v.add_argument("--json", action="store_true", help="one JSON line on stdout (the harness contract)")
    v.add_argument("--out", default="verdict.json")
    m = sub.add_parser("measure", help="per-call catch and false-refusal rates, ModelProof vs naive checks")
    m.add_argument("--base", default="http://127.0.0.1:8090")
    m.add_argument("--providers", default="honest,sibling,q4")
    m.add_argument("--calls", type=int, default=64)
    m.add_argument("--reference", default="reference.json")
    m.add_argument("--claimed", default=MODEL_ID)
    args = ap.parse_args()
    try:
        return {"fingerprint": cmd_fingerprint, "verify": cmd_verify, "measure": cmd_measure}[args.cmd](args)
    except Exception as e:  # network or endpoint failure is not a verdict
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
