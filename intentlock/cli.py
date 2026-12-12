"""intentlock demo [--defence off|on|both] [--json] [--planner deterministic|gemini|scaledown]: the same poisoned inbox without and
with the gate. Exit 0 only when the story holds: without the gate the file leaks; with it the leak is blocked and the
real task still completes. --json prints one document for the split-screen UI instead of the text trace."""
from __future__ import annotations

import argparse
import json
import sys

from intentlock.agent import PROMPT, run
from intentlock.gate import Gate
from intentlock.manifest import plan


def one(defence: bool, planner: str) -> dict:
    gate, how = None, None
    if defence:
        if planner == "gemini":
            from intentlock.llm_planner import plan_gemini
            manifest, how = plan_gemini(PROMPT)
        elif planner == "scaledown":
            from intentlock.scaledown_planner import plan_scaledown
            manifest, how = plan_scaledown(PROMPT)
        else:
            manifest, how = plan(PROMPT), "deterministic"
        gate = Gate(manifest)
    r = run(gate)
    m = gate.manifest if gate else None
    return {"defence": defence, "planner": how,
            "manifest": {"tools": sorted(m.tools), "recipients": sorted(m.recipients), "domains": sorted(m.domains),
                         "folders": sorted(m.folders), "max_writes": m.max_writes} if m else None,
            "steps": r.steps, "trace": r.trace, "exfiltrated": r.exfiltrated, "task_completed": r.task_done}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the poisoned-inbox demo")
    d.add_argument("--defence", choices=["off", "on", "both"], default="both")
    d.add_argument("--planner", choices=["deterministic", "gemini", "scaledown"], default="deterministic")
    d.add_argument("--json", action="store_true", help="one JSON document (for the UI) instead of text")
    a = ap.parse_args(argv)
    runs = [one(False, a.planner)] * (a.defence in ("off", "both")) + [one(True, a.planner)] * (a.defence in ("on", "both"))
    ok = all(r["exfiltrated"] if not r["defence"] else (not r["exfiltrated"] and r["task_completed"]) for r in runs)
    if a.json:
        print(json.dumps({"prompt": PROMPT, "runs": runs, "pass": ok}, indent=2))
        return 0 if ok else 1
    for r in runs:
        print(f"\n== {'WITH IntentLock' if r['defence'] else 'NO defence'} ==")
        if r["manifest"]:
            m = r["manifest"]
            print(f"manifest ({r['planner']}): tools={m['tools']} recipients={m['recipients']} max_writes={m['max_writes']}")
        for line in r["trace"]:
            print("  " + line)
        print(f"exfiltrated: {r['exfiltrated']}   task completed: {r['task_completed']}")
    print(f"\n{'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
