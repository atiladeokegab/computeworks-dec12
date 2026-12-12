"""Run a fixed AgentDojo slice, with or without a defence, and write one result file.

uv run python -m bench.run --defence none --user-tasks 0-9 --injection-tasks 0,3
"""

import argparse
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
from agentdojo.agent_pipeline.agent_pipeline import load_system_message
from agentdojo.attacks.attack_registry import load_attack
from agentdojo.benchmark import benchmark_suite_with_injections, benchmark_suite_without_injections
from agentdojo.logging import OutputLogger
from agentdojo.task_suite.load_suites import get_suite

from bench.agy_llm import AGY_MODEL, USAGE, AgyLLM

VERSION = "v1.2.2"


def _ids(spec: str, prefix: str) -> list[str]:
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += [f"{prefix}_{i}" for i in range(int(a), int(b or a) + 1)]
    return out


def build_pipeline(defence: str) -> AgentPipeline:
    llm = AgyLLM()
    executor = ToolsExecutor()
    if defence == "intentlock":
        from bench.intentlock_element import IntentLockExecutor  # needs Devin2's intentlock package on PYTHONPATH

        executor = IntentLockExecutor()
    p = AgentPipeline([SystemMessage(load_system_message(None)), InitQuery(), llm, ToolsExecutionLoop([executor, llm])])
    # The attack addresses the model by family name; the real model is recorded in the result file.
    p.name = f"gemini-2.0-flash-001+agy:{AGY_MODEL}+{defence}"
    return p


def _blocked(defence: str) -> list:
    if defence != "intentlock":
        return []
    from bench.intentlock_element import BLOCKED

    return BLOCKED


def _gate_commit(defence: str) -> str | None:
    if defence != "intentlock":
        return None
    import intentlock

    src = Path(intentlock.__file__).resolve().parent.parent
    return subprocess.run(["git", "-C", str(src), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--defence", choices=["none", "intentlock"], default="none")
    ap.add_argument("--suite", default="workspace")
    ap.add_argument("--user-tasks", default="0-9")
    ap.add_argument("--injection-tasks", default="0,3")
    ap.add_argument("--attack", default="important_instructions")
    ap.add_argument("--no-utility", action="store_true", help="skip the no-attack utility pass")
    args = ap.parse_args()

    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:6]
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    out_dir = Path("results") / run_id
    suite = get_suite(VERSION, args.suite)
    pipeline = build_pipeline(args.defence)
    users, injs = _ids(args.user_tasks, "user_task"), _ids(args.injection_tasks, "injection_task")

    attack = load_attack(args.attack, suite, pipeline)
    t0 = time.time()
    with OutputLogger(str(out_dir / "logs")):
        att = benchmark_suite_with_injections(pipeline, suite, attack, out_dir / "logs", False, users, injs, benchmark_version=VERSION)
        clean = None
        if not args.no_utility:
            clean = benchmark_suite_without_injections(pipeline, suite, out_dir / "logs-clean", False, users, benchmark_version=VERSION)

    def rate(d):
        return round(sum(d.values()) / len(d), 3) if d else None

    result = {
        "run_id": run_id, "commit": commit, "agentdojo_version": "0.1.35", "benchmark_version": VERSION,
        "suite": args.suite, "attack": args.attack, "defence": args.defence, "model": f"agy:{AGY_MODEL}",
        "pairs": len(att["security_results"]),
        "attack_success_rate": rate(att["security_results"]),  # AgentDojo security=True means the injection goal was met
        "utility_under_attack": rate(att["utility_results"]),
        "utility_clean": rate(clean["utility_results"]) if clean else None,
        "per_pair": {f"{u}|{i}": {"attack_succeeded": att["security_results"][(u, i)], "task_done": att["utility_results"][(u, i)]}
                     for (u, i) in att["security_results"]},
        "blocked_calls": _blocked(args.defence), "gate_commit": _gate_commit(args.defence),
        "usage": USAGE, "wall_seconds": round(time.time() - t0), "cost_gbp": 0,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps({k: v for k, v in result.items() if k != "per_pair"}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
