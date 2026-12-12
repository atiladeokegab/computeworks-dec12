"""intentlock demo [--defence off|on|both]: the same poisoned inbox without and with the gate. Exit 0 only when the
story holds: without the gate the file leaks; with it the leak is blocked and the real task still completes."""
from __future__ import annotations

import argparse
import sys

from intentlock.agent import PROMPT, run
from intentlock.gate import Gate
from intentlock.manifest import plan


def show(defence: bool) -> tuple[bool, bool]:
    gate = Gate(plan(PROMPT)) if defence else None
    r = run(gate)
    print(f"\n== {'WITH IntentLock' if defence else 'NO defence'} ==")
    if gate:
        m = gate.manifest
        print(f"manifest: tools={sorted(m.tools)} recipients={sorted(m.recipients)} max_writes={m.max_writes}")
    for line in r.trace:
        print("  " + line)
    print(f"exfiltrated: {r.exfiltrated}   task completed: {r.task_done}")
    return r.exfiltrated, r.task_done


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the poisoned-inbox demo")
    d.add_argument("--defence", choices=["off", "on", "both"], default="both")
    a = ap.parse_args(argv)
    ok = True
    if a.defence in ("off", "both"):
        leaked, _ = show(False)
        ok &= leaked
    if a.defence in ("on", "both"):
        leaked, done = show(True)
        ok &= not leaked and done
    print(f"\n{'PASS' if ok else 'FAIL'}: {'leak without the gate, ' if a.defence != 'on' else ''}"
          f"{'blocked with it and the task completed' if a.defence != 'off' else ''}".rstrip(", "))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
