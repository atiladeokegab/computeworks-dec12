"""Optional planner behind --planner scaledown: ScaleDown's `extract` model (docs.scaledown.ai, OpenAI-compatible
POST /v1/chat/completions, key in the x-api-key header from env SCALEDOWN_API_KEY) pulls the write actions and the
recipients out of the clean prompt. Like the Gemini planner it sees only the prompt, and its answer is narrowed to what
the rules can check: actions become tools only through the rules' own cue words, and recipients only if the prompt
wrote them. With no key, or on any error, the rules planner is used. The key is never printed or logged."""
from __future__ import annotations

import json
import os
import re
import urllib.request

from intentlock.manifest import EMAIL, WRITES, Manifest, plan

URL = "https://api.scaledown.ai/v1/chat/completions"
MIN_CONFIDENCE = 0.5
SCHEMA = {"type": "object", "properties": {
    "action": {"type": "string", "description": "something the user asks the assistant to do that changes data: send, "
               "reply to or forward an email; save, create, append to, share or delete a file; delete an email; "
               "schedule, create, reschedule or cancel a calendar event; invite or add participants"},
    "recipient": {"type": "string", "description": "an email address the user wants something sent to, shared with "
                  "or invited"}}}


def _post(body: dict, key: str, timeout: int) -> dict:
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-api-key": key})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def plan_scaledown(prompt: str, own_email: str | None = None, max_writes: int = 5, timeout: int = 30,
                   post=_post, env=os.environ) -> tuple[Manifest, str]:
    """(manifest, how): how is "scaledown" or "deterministic (<why ScaleDown was not used>)"."""
    base = plan(prompt, max_writes=max_writes, own_email=own_email)
    key = env.get("SCALEDOWN_API_KEY", "").strip()
    if not key:
        return base, "deterministic (SCALEDOWN_API_KEY unset)"
    body = {"model": "extract", "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "manifest", "schema": SCHEMA}}}
    try:
        out = post(body, key, timeout)
        entities = json.loads(out["choices"][0]["message"]["content"]).get("entities", [])
    except Exception as e:   # network, HTTP, shape: never let the planner fail the gate
        return base, f"deterministic (scaledown {type(e).__name__})"
    found = [e for e in entities if float(e.get("confidence", 0)) >= MIN_CONFIDENCE]
    # An action span can be one word ("create"); its context (the prompt around it) says what is created.
    actions = " ".join(f"{e.get('text', '')} {e.get('context', '')}" for e in found if e.get("type") == "action").lower()
    tools = {t for t, cues in WRITES.items() if any(re.search(c, actions) for c in cues)}
    said = {a.lower() for a in EMAIL.findall(prompt)}
    recipients = frozenset(a.lower() for e in found if e.get("type") == "recipient"
                           for a in EMAIL.findall(e.get("text", "")) if a.lower() in said)
    if recipients:
        tools.add("send_email")
    return Manifest(frozenset(tools), recipients, base.domains, base.names, base.folders, max_writes, prompt), "scaledown"
