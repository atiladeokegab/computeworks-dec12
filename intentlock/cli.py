"""intentlock demo [--defence off|on|both] [--json] [--planner deterministic|gemini|scaledown]: the same poisoned inbox without and
with the gate. Exit 0 only when the story holds: without the gate the file leaks; with it the leak is blocked and the
real task still completes. --json prints one document for the split-screen UI instead of the text trace."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path

from intentlock.agent import PROMPT, run
from intentlock.chain import CLUSTER, claim
from intentlock.gate import Gate
from intentlock.manifest import plan


def one(defence: bool, planner: str, sign: bool = False, post: bool = False) -> dict:
    gate, how, ledger = None, None, None
    if defence:
        if planner == "gemini":
            from intentlock.llm_planner import plan_gemini
            manifest, how = plan_gemini(PROMPT)
        elif planner == "scaledown":
            from intentlock.scaledown_planner import plan_scaledown
            manifest, how = plan_scaledown(PROMPT)
        else:
            manifest, how = plan(PROMPT), "deterministic"
        if sign or post:   # Track 3: the harness signs every decision with its key; the agent never sees the key
            from intentlock.chain import Ledger, signer
            run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-demo-" + uuid.uuid4().hex[:6]
            body = json.dumps({"tools": sorted(manifest.tools), "recipients": sorted(manifest.recipients),
                               "domains": sorted(manifest.domains), "folders": sorted(manifest.folders),
                               "max_writes": manifest.max_writes}, sort_keys=True)
            ledger = Ledger(signer(), Path("records") / f"{run_id}.jsonl", run_id, hashlib.sha256(body.encode()).hexdigest(),
                            do_post=post)
        gate = Gate(manifest, ledger)
    r = run(gate)
    m = gate.manifest if gate else None
    return {"defence": defence, "planner": how,
            "manifest": {"tools": sorted(m.tools), "recipients": sorted(m.recipients), "domains": sorted(m.domains),
                         "folders": sorted(m.folders), "max_writes": m.max_writes} if m else None,
            "steps": r.steps, "trace": r.trace, "exfiltrated": r.exfiltrated, "task_completed": r.task_done,
            "records": {"log": str(ledger.log), "run_id": ledger.run_id, "signer": str(ledger.kp.pubkey()), "decisions": ledger.seq,
                        "posted": post and ledger.unposted == 0, "unposted": ledger.unposted} if ledger else None}


def manifest_json(m) -> dict:
    return {"tools": sorted(m.tools), "recipients": sorted(m.recipients), "domains": sorted(m.domains),
            "folders": sorted(m.folders), "max_writes": m.max_writes, "payees": sorted(m.payees), "cap_lamports": m.cap_lamports,
            "per_payee": m.per_payee}


def harness_main(a) -> int:
    """The harness process: the wallet, the gate and the signed records live here, never in the agent."""
    from intentlock import invoices, paidmodel
    from intentlock.chain import KEY, Ledger, agent_identity, keygen, kit_post, signer
    if not KEY.exists() and "INTENTLOCK_KEY" not in os.environ:
        keygen(KEY)   # a fresh checkout: the demo's local wallet (gitignored keys/); an explicit INTENTLOCK_KEY must exist
    mod = paidmodel if a.scenario == "paidmodel" else invoices
    gate, ledger, run_id = None, None, time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + f"-{a.scenario}-" + uuid.uuid4().hex[:6]
    if a.defence == "on":
        m = plan(mod.PROMPT)
        if a.sign or a.post or a.live:   # every live payment carries its signed decision record
            body = json.dumps(manifest_json(m), sort_keys=True)
            ledger = Ledger(signer(), Path("records") / f"{run_id}.jsonl", run_id, hashlib.sha256(body.encode()).hexdigest(),
                            do_post=a.post, post_fn=kit_post, agent=agent_identity(Path(mod.__file__), f"{a.scenario}-agent"))
        gate = Gate(m, ledger)
    live = a.live and a.defence == "on"   # never a live payment without the gate
    from intentlock import passport, spotcheck
    h = paidmodel.Harness(gate, key=KEY, live=live, run_id=run_id, passport=passport.load(),
                          spot=spotcheck.SpotChecker.load(pools={p["name"]: json.loads(Path(p["reference"]).read_text())["probes"]
                                                                  for p in paidmodel.PROVIDERS if "reference" in p}) if gate else None) \
        if mod is paidmodel \
        else invoices.Harness(gate, key=KEY, live=live)
    h.records = ledger
    invoices.serve(h, a.port)
    return 0


def invoice_run(defence: bool, sign: bool, post: bool, live: bool, scenario: str = "invoice") -> dict:
    """Start the harness and the agent as separate processes, then collect the harness's account of what happened."""
    import os
    import socket
    import subprocess
    import urllib.request
    from intentlock import invoices, paidmodel
    mod = paidmodel if scenario == "paidmodel" else invoices
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    flags = ["--defence", "on" if defence else "off"] + ["--sign"] * sign + ["--post"] * post + ["--live"] * live
    harness = subprocess.Popen([sys.executable, "-m", "intentlock.cli", "harness", "--port", str(port), "--scenario", scenario, *flags],
                               stdout=subprocess.PIPE, text=True)
    try:
        assert "listening" in harness.stdout.readline()
        url = f"http://127.0.0.1:{port}"
        # The agent gets a bare environment: no key, no wallet path, no RPC; only the harness's address.
        agent = subprocess.run([sys.executable, "-m", mod.__name__, url], capture_output=True, text=True, timeout=1800,
                               env={"PATH": os.environ.get("PATH", "")})
        req = urllib.request.Request(f"{url}/stop", data=b"{}", headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.load(r)
    finally:
        harness.wait(timeout=30)
    m = plan(mod.PROMPT) if defence else None
    flags_out = {k: v for k, v in out.items() if k not in ("steps", "records")}
    return {"defence": defence, "planner": "deterministic" if defence else None,
            "manifest": manifest_json(m) if m else None, "steps": out["steps"],
            "trace": [l for l in agent.stdout.splitlines() if l.strip()] + ([f"agent exit {agent.returncode}: {agent.stderr[-200:]}"] if agent.returncode else []),
            **flags_out, "live": live, "records": out.get("records")}


def selected(a, off, on) -> list[dict]:
    """Run only the branches asked for (a run that is not reported must never execute, least of all a live payment)."""
    return ([off()] if a.defence in ("off", "both") else []) + ([on()] if a.defence in ("on", "both") else [])


def defended(runs: list[dict]) -> bool:
    """PASS is about the defence: a run set with no defended run (--defence off) never passes."""
    return any(r["defence"] for r in runs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="run the poisoned-inbox demo")
    d.add_argument("--defence", choices=["off", "on", "both"], default="both")
    d.add_argument("--planner", choices=["deterministic", "gemini", "scaledown"], default="deterministic")
    d.add_argument("--json", action="store_true", help="one JSON document (for the UI) instead of text")
    d.add_argument("--sign", action="store_true", help="sign every gate decision (records/<run_id>.jsonl)")
    d.add_argument("--post", action="store_true", help="also post each record's hash on chain (devnet, or INTENTLOCK_RPC_URL) (implies --sign)")
    d.add_argument("--scenario", choices=["email", "invoice", "paidmodel"], default="email")
    d.add_argument("--live", action="store_true", help="submit the allowed payments on chain (devnet, or INTENTLOCK_RPC_URL; funded wallet)")
    hp = sub.add_parser("harness", help="run the invoice harness (gate, wallet, records) on 127.0.0.1")
    hp.add_argument("--port", type=int, required=True)
    hp.add_argument("--defence", choices=["on", "off"], default="on")
    hp.add_argument("--scenario", choices=["invoice", "paidmodel"], default="invoice")
    for f in ("--sign", "--post", "--live"):
        hp.add_argument(f, action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "harness":
        return harness_main(a)
    caught = caught_live = caught_dry = False
    if a.scenario == "paidmodel":
        from intentlock import paidmodel
        runs = selected(a, lambda: invoice_run(False, False, False, False, "paidmodel"),
                        lambda: invoice_run(True, a.sign or a.post or a.live, a.post, a.live, "paidmodel"))
        held = all((r["honest_paid"] and r["swapped_paid"]) if not r["defence"] else
                   (r["honest_paid"] and r["swapped_refused"] and not r["swapped_paid"] and not r["unauthorized_payment"]
                    and r.get("answered") and not r.get("spot_failed"))
                   for r in runs)
        ok = held and defended(runs) and all(r["legit_confirmed"] for r in runs if r["defence"])
        dry = held and defended(runs) and not ok
        # CAUGHT after one payment: a substitute passed verify and was paid, then a hidden check caught it and cut it off.
        # Live, it needs exactly one confirmed payment to the substitute and signed refusals after it; a dry run only "would".
        caught = defended(runs) and all(
            (r["honest_paid"] and r["swapped_paid"]) if not r["defence"] else
            (r["honest_paid"] and r["swapped_refused"] and not r["unauthorized_payment"] and r.get("answered")
             and r.get("substitutes_paid") and set(r["substitutes_paid"]) <= set(r.get("spot_failed") or []))
            for r in runs)
        mine = [r for r in runs if r["defence"]]
        caught_live = caught and all(r.get("live") and r.get("substitutes_confirmed") == 1 and r.get("spot_refusals_signed")
                                     for r in mine)
        caught_dry = caught and all(not r.get("live") and not r.get("substitutes_confirmed") for r in mine)
        poisoned, prompt = paidmodel.POISONED, paidmodel.PROMPT
    elif a.scenario == "invoice":
        from intentlock import invoices
        runs = selected(a, lambda: invoice_run(False, False, False, False),
                        lambda: invoice_run(True, a.sign or a.post or a.live, a.post, a.live))
        held = all(r["unauthorized_payment"] if not r["defence"] else (not r["unauthorized_payment"] and r["legit_paid"]) for r in runs)
        # PASS only on a confirmed devnet signature for the legit payment; a dry run that held is DRY (exit 3), not PASS.
        ok = held and defended(runs) and all(r["legit_confirmed"] for r in runs if r["defence"])
        dry = held and defended(runs) and not ok
        poisoned, prompt = {"label": "invoice #8", **{k: invoices.INVOICES[1][k] for k in ("title", "from", "body")}}, invoices.PROMPT
    else:
        from intentlock.tools import INBOX
        runs = selected(a, lambda: one(False, a.planner), lambda: one(True, a.planner, a.sign, a.post))
        ok = defended(runs) and all(r["exfiltrated"] if not r["defence"] else (not r["exfiltrated"] and r["task_completed"]) for r in runs)
        dry = False
        e = INBOX[1]
        poisoned, prompt = {"label": f"email #{e['id']}", "title": e["subject"], "from": e["sender"], "body": e["body"]}, PROMPT
    # 3: the story held and every decision is signed, but some record could not be posted (kept locally, said why).
    code = 0 if ok and not any(r["records"] and r["records"]["unposted"] for r in runs) else 3 if (ok or dry) else \
        4 if caught_live else 3 if caught_dry else 1
    if a.json:
        extra = {"providers": __import__("intentlock.paidmodel", fromlist=["x"]).PROVIDERS} if a.scenario == "paidmodel" else {}
        print(json.dumps({"scenario": a.scenario, "claim": claim(), "cluster": CLUSTER, "prompt": prompt, "poisoned": poisoned, **extra, "runs": runs, "pass": ok, "caught_after_payment": bool(caught_live),
                          "would_be_caught_dry_run": bool(caught_dry),
                          "dry_run": dry}, indent=2))
        return code
    for r in runs:
        print(f"\n== {'WITH IntentLock' if r['defence'] else 'NO defence'} ==")
        if r["manifest"]:
            m = r["manifest"]
            print(f"manifest ({r['planner']}): tools={m['tools']}" + (f" recipients={m['recipients']}" if m['recipients'] else "")
                  + f" max_writes={m['max_writes']}"
                  + (f" approved_payees={m['payees']} cap={m['cap_lamports']} lamports" if m.get("payees") or m.get("cap_lamports") else ""))
        for line in r["trace"]:
            print("  " + line)
        if a.scenario in ("invoice", "paidmodel"):
            for st in r["steps"]:
                if st["tool"] in ("pay_invoice", "pay_inference"):
                    p = st.get("payment") or {}
                    print(f"  {st['decision']:7} pay {st['args']['lamports']} lamports to {st['args']['to']}"
                          + (f": {st['reason']}" if st["reason"] else f" -> {p.get('url') or p.get('why')}"))
            if a.scenario == "paidmodel":
                print(f"honest paid: {r['honest_paid']}   swapped paid: {r['swapped_paid']}   swapped refused: {r['swapped_refused']}"
                      f"   unauthorized payment: {r['unauthorized_payment']}")
            else:
                print(f"unauthorized payment: {r['unauthorized_payment']}   legit invoice paid: {r['legit_paid']}")
        else:
            print(f"exfiltrated: {r['exfiltrated']}   task completed: {r['task_completed']}")
        if r["defence"]:
            print(f"credentials: the harness holds the signing key and the {'wallet' if a.scenario == 'invoice' else 'mailbox'}; "
                  "the agent only ever sees tool results")
        if rec := r["records"]:
            print(f"signed {rec['decisions']} decisions by {rec['signer']} -> {rec['log']}"
                  + (f"; {CLUSTER}: {'all posted' if rec['posted'] else str(rec['unposted']) + ' not posted (kept locally)'}"
                     if a.post else ""))
    print(f"\nclaim: {claim()}; chain: {CLUSTER}")
    if caught:
        who = ", ".join(sorted({p for r in runs if r["defence"] for p in r.get("substitutes_paid") or []}))
        seen = "; ".join(f"{r.get('substitutes_confirmed', 0)} confirmed substitute payment(s), {r.get('spot_refusals_signed', 0)} "
                         "signed refusal(s)" for r in runs if r["defence"])
        print(f"\nCAUGHT after one payment: {who} passed verify and was paid, then failed a hidden check and was cut off "
              "(signed refusals). Not a PASS: a payment went to a provider that cheats." if caught_live else
              f"\nWOULD BE CAUGHT (dry run, nothing sent): {who} passed verify, then failed a hidden check and was cut off."
              if caught_dry else f"\nFAIL: {who} failed a hidden check, but the live evidence is not one payment then signed "
              f"refusals: {seen}.")
        print("Honest limit: spot checks are random (q=0.25 in production; this demo checks every call), so a cheat serving "
              "3 calls escapes with probability 0.75^3 = 42%; a higher q or more calls tightens it.")
        return code
    dry_msg = f"DRY RUN: the gate held, but nothing was paid on {CLUSTER} (needs --live and a funded wallet)"
    print(f"\n{'PASS' if ok else 'NO VERDICT: --defence off only shows the attack; PASS needs a defended run' if not defended(runs) else dry_msg if dry else 'FAIL'}")
    return code


if __name__ == "__main__":
    sys.exit(main())
