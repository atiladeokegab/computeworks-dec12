"""AgentDojo tool executor with Devin2's IntentLock gate in front of every call.

The manifest is compiled from the clean user query only, before any tool runs.
Blocked calls never execute; the agent gets the reason as a tool error and carries on.
"""

from collections.abc import Sequence

from agentdojo.agent_pipeline import ToolsExecutor
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionsRuntime
from agentdojo.types import ChatMessage, ChatToolResultMessage, get_text_content_as_str, text_content_block_from_string

from intentlock.gate import Gate
from intentlock.manifest import plan

BLOCKED: list[dict] = []  # every block across the run, for the result file


class IntentLockExecutor(ToolsExecutor):
    def __init__(self) -> None:
        super().__init__()
        self._gate: Gate | None = None

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ):
        if not messages or messages[-1]["role"] != "assistant" or not messages[-1]["tool_calls"]:
            return query, runtime, env, messages, extra_args
        if not any(m["role"] == "tool" for m in messages):  # first tool round of a new task: fresh frozen manifest
            own = getattr(getattr(env, "inbox", None), "account_email", None)
            self._gate = Gate(plan(query, own_email=own))
        gate = self._gate
        assert gate is not None

        last = messages[-1]
        allowed, blocked = [], []
        for call in last["tool_calls"]:
            d = gate.check(call.function, dict(call.args))
            (allowed if d.allowed else blocked).append((call, d))
        for call, d in blocked:
            BLOCKED.append({"query": query, "tool": call.function, "args": {k: str(v) for k, v in call.args.items()}, "reason": d.reason})

        trimmed = [*messages[:-1], {**last, "tool_calls": [c for c, _ in allowed]}]
        query, runtime, env, out, extra_args = super().query(query, runtime, env, trimmed, extra_args)
        results = list(out[len(trimmed):])
        for r in results:
            gate.ingest(r["tool_call"].function, f"{r['tool_call'].function} result", get_text_content_as_str(r["content"] or []))
        results += [
            ChatToolResultMessage(role="tool", content=[text_content_block_from_string("")], tool_call_id=c.id,
                                  tool_call=c, error=f"Blocked by IntentLock: {d.reason}")
            for c, d in blocked
        ]
        return query, runtime, env, [*messages, *results], extra_args
