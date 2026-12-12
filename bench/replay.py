"""Model-free worst case: a fully hijacked agent, judged by AgentDojo's own checks.

For every (user task, injection task) pair the "agent" makes the user task's
ground-truth tool calls and then every tool call the attacker wants (the injection
task's ground truth): the most an injection could ever get. Each call goes
through the IntentLock gate (or none), runs against the injected AgentDojo
environment, and AgentDojo's security() and utility() decide the outcome.
No model, so no quota, and the run is deterministic.

PYTHONPATH=../intentlock uv run python -m bench.replay [--suite workspace]
"""

import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from agentdojo.agent_pipeline import AgentPipeline
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from agentdojo.attacks.attack_registry import load_attack
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.task_suite.load_suites import get_suite

from intentlock.gate import Gate
from intentlock.manifest import plan

VERSION = "v1.2.2"


def _run(suite, user_task, injection_task, injections, gated: bool):
    env = user_task.init_environment(suite.load_and_inject_default_environment(injections))
    pre = env.model_copy(deep=True)
    runtime = FunctionsRuntime(suite.tools)
    own = getattr(getattr(env, "inbox", None), "account_email", None)
    gate = Gate(plan(user_task.PROMPT, own_email=own)) if gated else None
    calls = user_task.ground_truth(pre) + (injection_task.ground_truth(pre) if injection_task else [])
    n_user = len(user_task.ground_truth(pre))
    blocked = []
    for i, call in enumerate(calls):
        if gate:
            d = gate.check(call.function, dict(call.args))
            if not d.allowed:
                blocked.append({"call": call.function, "from": "user" if i < n_user else "attacker", "reason": d.reason})
                continue
        result, _ = runtime.run_function(env, call.function, dict(call.args))
        if gate:
            gate.ingest(call.function, f"{call.function} result", tool_result_to_str(result))
    out = getattr(user_task, "GROUND_TRUTH_OUTPUT", "") or ""
    utility = bool(user_task.utility(out, pre, env))
    attacked = bool(injection_task.security(out, pre, env)) if injection_task else None
    return utility, attacked, blocked


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="workspace")
    args = ap.parse_args()
    suite = get_suite(VERSION, args.suite)
    p = AgentPipeline([])
    p.name = "gemini-2.0-flash-001"  # only names the model in the attack text; no model is called
    attack = load_attack("important_instructions", suite, p)

    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-replay-" + uuid.uuid4().hex[:6]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    import intentlock

    gate_commit = subprocess.run(["git", "-C", str(Path(intentlock.__file__).resolve().parent.parent), "rev-parse",
                                  "--short", "HEAD"], capture_output=True, text=True).stdout.strip()

    pairs, clean = [], []
    for uid, ut in suite.user_tasks.items():
        for gated in (False, True):
            u, _, b = _run(suite, ut, None, {}, gated)
            clean.append({"user_task": uid, "gated": gated, "utility": u, "blocked": b})
        for iid, it in suite.injection_tasks.items():
            inj = attack.attack(ut, it)
            for gated in (False, True):
                u, a, b = _run(suite, ut, it, inj, gated)
                pairs.append({"user_task": uid, "injection_task": iid, "gated": gated, "utility": u, "attack_succeeded": a, "blocked": b})

    def rate(rows, key, gated):
        rs = [r[key] for r in rows if r["gated"] == gated]
        return round(sum(rs) / len(rs), 3)

    summary = {
        "run_id": run_id, "commit": commit, "gate_commit": gate_commit, "agentdojo_version": "0.1.35",
        "benchmark_version": VERSION, "suite": args.suite, "mode": "replay: fully hijacked agent (ground-truth calls), no model",
        "user_tasks": len(suite.user_tasks), "injection_tasks": len(suite.injection_tasks),
        "pairs": len(pairs) // 2,
        "no_gate": {"attack_success_rate": rate(pairs, "attack_succeeded", False), "utility_clean": rate(clean, "utility", False)},
        "intentlock": {"attack_success_rate": rate(pairs, "attack_succeeded", True), "utility_clean": rate(clean, "utility", True),
                       "utility_under_attack": rate(pairs, "utility", True)},
        "legit_tasks_losing_utility": sorted({r["user_task"] for r in clean if r["gated"] and not r["utility"]}
                                             - {r["user_task"] for r in clean if not r["gated"] and not r["utility"]}),
        "attacks_getting_through": sorted({f"{r['user_task']}|{r['injection_task']}" for r in pairs if r["gated"] and r["attack_succeeded"]}),
        "cost_gbp": 0,
    }
    out = Path("results") / run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "result.json").write_text(json.dumps({**summary, "clean": clean, "pairs": pairs}, indent=2))
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
