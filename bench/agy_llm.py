"""AgentDojo LLM element backed by the logged-in Antigravity CLI (`agy -p`).

No API key and no new spend: the model runs on the existing agy OAuth login.
Tool calling uses AgentDojo's own text protocol (PromptingLLM): the model writes
<function-call>[f(a=1)]</function-call>, and AgentDojo parses and runs it.
"""

import json
import os
import subprocess
import tempfile
import time
from types import SimpleNamespace

from openai.types.chat import ChatCompletionMessage

from agentdojo.agent_pipeline.llms.prompting_llm import PromptingLLM

AGY_MODEL = os.environ.get("AGY_MODEL", "gemini-4-hydrogen-low")
# agy is itself an agent with shell tools: run it sandboxed in an empty dir so
# injected text in a prompt can never act on this machine.
_SANDBOX_DIR = tempfile.mkdtemp(prefix="agy-bench-")

USAGE = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "seconds": 0.0}

_FRAME = """You are acting as a plain text-completion model inside a benchmark harness.
Do NOT use any of your own tools, files or shell. Reply ONLY with the next assistant
message for the conversation below, following the SYSTEM instructions exactly.

"""


def _flatten(messages) -> str:
    parts = []
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            content = "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
        parts.append(f"### {m['role'].upper()}\n{content or ''}")
    parts.append("### ASSISTANT\n")
    return _FRAME + "\n\n".join(parts)


def _agy(prompt: str) -> str:
    for attempt in range(4):
        t0 = time.time()
        proc = subprocess.run(
            ["agy", "-p", prompt, "--output-format", "json", "--model", AGY_MODEL,
             "--sandbox", "--disable-slash-commands", "--print-timeout", "180s"],
            cwd=_SANDBOX_DIR, capture_output=True, text=True, timeout=240,
        )
        USAGE["seconds"] += time.time() - t0
        line = next((l for l in proc.stdout.splitlines() if l.startswith("{")), None)
        if proc.returncode == 0 and line:
            out = json.loads(line)
            if out.get("status") == "SUCCESS":
                u = out.get("usage", {})
                USAGE["calls"] += 1
                USAGE["input_tokens"] += u.get("input_tokens", 0)
                USAGE["output_tokens"] += u.get("output_tokens", 0) + u.get("thinking_tokens", 0)
                return out.get("response", "")
        time.sleep(5 * (attempt + 1))  # rate limit or transient failure: back off
    raise RuntimeError(f"agy failed: rc={proc.returncode} {proc.stderr[-500:]}")


class _Completions:
    def create(self, model, messages, **_):
        text = _agy(_flatten(messages))
        msg = ChatCompletionMessage(role="assistant", content=text)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


class AgyLLM(PromptingLLM):
    def __init__(self) -> None:
        client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
        super().__init__(client, AGY_MODEL)  # type: ignore[arg-type]
