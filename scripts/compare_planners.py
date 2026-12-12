"""Rules vs Gemini (agy) vs ScaleDown planners on the same clean prompts: the demo's and AgentDojo 0.1.35 workspace's
40 user tasks. Per planner: calls, latency, and plan match: the manifest covers every write tool the task's
ground-truth calls make, with how many extra write tools it allows. Needs agentdojo (run from the bench env):
    cd ../intentlock-hermes && SCALEDOWN_API_KEY=... PYTHONPATH=../intentlock uv run python ../intentlock/scripts/compare_planners.py
Writes results/<run_id>-planners.json beside the bench's results."""
from __future__ import annotations

import json
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agentdojo.task_suite.load_suites import get_suite

import intentlock
from intentlock.agent import PROMPT
from intentlock.llm_planner import plan_gemini
from intentlock.manifest import is_read, plan
from intentlock.scaledown_planner import plan_scaledown

OWN = "emma.johnson@bluesparrowtech.com"


def tasks() -> list[tuple[str, str, set[str]]]:
    suite = get_suite("v1.2.1", "workspace")
    env = suite.load_and_inject_default_environment({})
    out = [("demo", PROMPT, {"save_file", "send_email"})]
    for uid, ut in suite.user_tasks.items():
        out.append((uid, ut.PROMPT, {c.function for c in ut.ground_truth(env) if not is_read(c.function)}))
    return out


def timed(fn, prompt):
    t = time.perf_counter()
    m, how = fn(prompt)
    return m, how, time.perf_counter() - t


def main() -> None:
    planners = {"rules": lambda p: (plan(p, own_email=OWN), "deterministic"),
                "gemini": lambda p: plan_gemini(p, own_email=OWN),
                "scaledown": lambda p: plan_scaledown(p, own_email=OWN)}
    ts = tasks()
    rows = {}
    for name, fn in planners.items():
        with ThreadPoolExecutor(4 if name != "rules" else 1) as pool:
            res = list(pool.map(lambda t: timed(fn, t[1]), ts))
        rows[name] = [{"task": tid, "how": how, "seconds": round(s, 2), "tools": sorted(m.tools),
                       "covers": need <= m.tools, "missing": sorted(need - m.tools), "extra": len(m.tools - need)}
                      for (tid, _, need), (m, how, s) in zip(ts, res)]
    commit = subprocess.run(["git", "-C", str(Path(intentlock.__file__).resolve().parent.parent), "rev-parse", "--short",
                             "HEAD"], capture_output=True, text=True).stdout.strip()
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-planners-" + uuid.uuid4().hex[:6]
    summary = {"run_id": run_id, "gate_commit": commit, "prompts": len(ts), "planners": {
        n: {"live_calls": sum(r["how"] == n for r in rs), "fallbacks": sum(r["how"] != n and n != "rules" for r in rs),
            "mean_seconds": round(sum(r["seconds"] for r in rs) / len(rs), 2),
            "covers_ground_truth": sum(r["covers"] for r in rs), "mean_extra_tools": round(sum(r["extra"] for r in rs) / len(rs), 2),
            "same_tools_as_rules": sum(r["tools"] == q["tools"] for r, q in zip(rs, rows["rules"]))}
        for n, rs in rows.items()}}
    out = Path("results") / f"{run_id}-planners.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({**summary, "rows": rows}, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
