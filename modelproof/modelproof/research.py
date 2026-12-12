"""Numbers and chart for RESEARCH.md, from one committed measure run. No model runs.

uv run --with matplotlib python -m modelproof.research runs/<run_id>
"""

import json
import sys
from pathlib import Path

from modelproof.cli import EPS_PROBE_FLIP
from modelproof.core import binom_sf

QS, CALLS = (0.1, 0.25, 0.5, 1.0), range(1, 11)


def probes_needed(rate: float, alpha: float = 0.01) -> int:
    """Smallest n whose expected mismatches (rounded down, at least 1) give p < alpha against honest flips."""
    return next(n for n in range(1, 200) if binom_sf(max(1, int(rate * n)), n, EPS_PROBE_FLIP) < alpha)


def escape(q: float, n: int, catch: float = 1.0, probation: int = 0) -> float:
    """A full-swap shop survives n paid calls: each is spot-checked with prob q (1.0 during probation), caught w.p. catch."""
    return (1 - catch) ** min(probation, n) * (1 - q * catch) ** max(0, n - probation)


def main() -> int:
    run = Path(sys.argv[1])
    s = json.loads((run / "summary.json").read_text())
    rates = {p: v["modelproof_flagged"] / v["calls"] for p, v in s["providers"].items()}
    lower = {p: (0.025 ** (1 / v["calls"]) if v["modelproof_flagged"] == v["calls"] else None)
             for p, v in s["providers"].items() if p != "honest"}  # one-sided 97.5% bound for k = n
    out = {"run_id": s["run_id"], "commit": s["commit"], "mismatch_rate": rates, "mismatch_rate_lower_97_5": lower,
           "probes_needed_p_lt_0.01": {p: probes_needed(r) for p, r in rates.items() if p != "honest"},
           "escape": {q: [round(escape(q, n), 4) for n in CALLS] for q in QS},
           "escape_at_lower_bound": {q: [round(escape(q, n, min(lower.values())), 4) for n in CALLS] for q in QS},
           "probation_2_then_q0.25": [round(escape(0.25, n, min(lower.values()), probation=2), 5) for n in CALLS],
           "seconds_per_call": {p: round(v["seconds"] / v["calls"], 1) for p, v in s["providers"].items()}}
    print(json.dumps(out, indent=1))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(7, 4), dpi=150)
    for q in QS[:-1]:
        ax.plot(list(CALLS), [escape(q, n, min(lower.values())) for n in CALLS], marker="o", label=f"spot-check rate q = {q}")
    ax.plot(list(CALLS), out["probation_2_then_q0.25"], marker="s", color="black", label="probation: first 2 calls always checked, then q = 0.25")
    ax.set_yscale("log")
    ax.set_ylim(1e-6, 1.2)
    ax.set_xlabel("paid calls to a provider serving a cheaper substitute")
    ax.set_ylabel("chance the substitute is never caught")
    ax.set_title("How fast hidden checks catch a swapped model", loc="left")
    ax.text(0, -0.2, f"Per-probe mismatch 64/64 for both substitutes (Qwen3-0.6B, 4-bit Qwen3-1.7B); run {s['run_id']}, "
            f"commit {s["commit"]}.\nEvery line is conservative: it uses the 97.5% lower bound on the mismatch rate "
            f"({min(lower.values()):.3f}).", transform=ax.transAxes, fontsize=7, va="top")
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig("research-detection.png", bbox_inches="tight")
    return 0


assert escape(1.0, 3) == 0.0 and escape(0.5, 2) == 0.25 and probes_needed(1.0) == 2  # self-check

if __name__ == "__main__":
    sys.exit(main())
