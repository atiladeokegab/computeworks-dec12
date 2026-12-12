"""Exact catch rate per probe count, from one measure run's calls.csv.

Each probe's answer is deterministic per provider (greedy, same numerics), so a verify that draws n of the
N probes at random catches a provider with K mismatching probes with hypergeometric probability. The verdict
rule is verify's: substituted when binom_sf(k, n, EPS) < ALPHA, inconclusive (blocked) when 0 < k but not
decisive, passed when k == 0. uv run python -m modelproof.catchrate runs/<run_id>
"""

import csv
import json
import sys
from math import comb
from pathlib import Path

from modelproof.cli import ALPHA, EPS_PROBE_FLIP
from modelproof.core import binom_sf


def rates(N: int, K: int, n: int) -> dict:
    p = {k: comb(K, k) * comb(N - K, n - k) / comb(N, n) for k in range(0, min(K, n) + 1)}
    caught = sum(v for k, v in p.items() if k and binom_sf(k, n, EPS_PROBE_FLIP) < ALPHA)
    return {"substituted": round(caught, 4), "inconclusive_blocked": round(sum(v for k, v in p.items() if k) - caught, 4),
            "passed": round(p[0], 4)}


def main() -> int:
    run = Path(sys.argv[1])
    flags: dict[str, dict[int, bool]] = {}
    for r in csv.DictReader(open(run / "calls.csv")):
        flags.setdefault(r["provider"], {})[int(r["probe_index"])] = r["modelproof_flagged"] == "True"
    out = {}
    for prov, f in flags.items():
        N, K = len(f), sum(f.values())
        out[prov] = {"probes": N, "mismatching_probes": K,
                     "by_probe_count": {n: rates(N, K, n) for n in (2, 4, 8, 16, 32) if n <= N}}
    summary = json.loads((run / "summary.json").read_text())
    summary["catch_rate_by_probe_count"] = out
    (run / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(out, indent=1))
    return 0


assert rates(64, 64, 4)["substituted"] == 1.0 and rates(64, 0, 4)["passed"] == 1.0  # self-check
assert rates(64, 1, 4)["substituted"] == 0.0  # one flip alone never reaches alpha

if __name__ == "__main__":
    sys.exit(main())
