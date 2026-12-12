"""Optional planner behind --planner gemini: asks Gemini through the Antigravity CLI (`agy -p`, its own OAuth login, no
API key; the same call as hermes/bench/agy_llm.py, sandboxed in an empty folder) to compile the clean
prompt into a manifest. It still sees only the prompt. Its answer is narrowed to what the deterministic rules can check:
tools from the known write list, and recipients only if they appear verbatim in the prompt, so a model's mistake can
narrow the manifest but never widen it past the prompt. Any failure falls back to the deterministic planner."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile

from intentlock.manifest import EMAIL, WRITES, Manifest, plan
from dataclasses import replace

AGY_MODEL = os.environ.get("AGY_MODEL", "gemini-4-hydrogen-low")

ASK = ("You compile a user's request into a capability manifest for an email/files/calendar agent. Reply with JSON only: "
       '{{"tools": [...], "recipients": [...]}}. tools: the write tools the request needs, from {tools}. recipients: email '
       "addresses the user wrote. Request: {prompt!r}")


def plan_gemini(prompt: str, own_email: str | None = None, max_writes: int = 5, timeout: int = 180,
                run=subprocess.run) -> tuple[Manifest, str]:
    """(manifest, how): how is "gemini" or "deterministic (<why the model was not used>)"."""
    base = plan(prompt, max_writes=max_writes, own_email=own_email)
    try:
        out = run(["agy", "-p", ASK.format(tools=sorted(WRITES), prompt=prompt), "--output-format", "json",
                   "--model", AGY_MODEL, "--sandbox", "--disable-slash-commands", "--print-timeout", f"{timeout}s"],
                  cwd=tempfile.mkdtemp(prefix="intentlock-plan-"), capture_output=True, text=True, timeout=timeout + 30)
        line = next((l for l in out.stdout.splitlines() if l.startswith("{")), "")
        reply = json.loads(line) if line else {}
        if out.returncode != 0 or reply.get("status") != "SUCCESS":
            return base, f"deterministic (agy exit {out.returncode}, {reply.get('status', 'no reply')})"
        got = json.loads(re.search(r"\{.*\}", reply.get("response", ""), re.S).group(0))
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError, AttributeError) as e:
        return base, f"deterministic ({type(e).__name__})"
    said = {e.lower() for e in EMAIL.findall(prompt)}
    tools = frozenset(t for t in got.get("tools", []) if t in WRITES)
    recipients = frozenset(r.lower() for r in got.get("recipients", []) if str(r).lower() in said)
    if recipients:
        tools |= {"send_email"}
    return replace(base, tools=frozenset(tools), recipients=recipients), "gemini"
