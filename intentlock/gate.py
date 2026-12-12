"""The tool gate. Reads always pass and their results are tainted. A write passes only when the manifest allows the tool,
every recipient it names is one the manifest allows (named by the user, at the user's domain, or matching a name the
user gave), no recipient or path traces to tainted data, and the write budget holds. Data arguments (a body, file
contents) may carry tainted text, but only to a sink the manifest allows. A blocked call returns a reason the agent
sees, so it can carry on with the real task."""
from __future__ import annotations

from dataclasses import dataclass

from intentlock.manifest import Manifest, is_read
from intentlock.taint import Taint

# Arguments that decide where data goes. Recipients: an address or a list of them (mock tools and AgentDojo workspace).
RECIPIENTS = {"send_email": ("to", "recipients", "cc", "bcc"), "share_file": ("email",),
              "create_calendar_event": ("participants",), "add_calendar_event_participants": ("participants",)}
PATHS = {"save_file": ("path",)}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""
    source: str | None = None   # the tainted source a blocked value came from, e.g. "email #42"


class Gate:
    def __init__(self, manifest: Manifest):
        self.manifest = manifest
        self.taint = Taint(manifest.prompt)
        self.writes = 0
        self.log: list[tuple[str, dict, Decision]] = []

    def ingest(self, tool: str, label: str, result: str) -> None:
        """Record an untrusted result, e.g. gate.ingest("read_email", "email #42", body)."""
        self.taint.ingest(label, result)

    def check(self, tool: str, args: dict) -> Decision:
        d = self._decide(tool, args)
        if d.allowed and not is_read(tool):
            self.writes += 1
        self.log.append((tool, dict(args), d))
        return d

    def _decide(self, tool: str, args: dict) -> Decision:
        m = self.manifest
        if is_read(tool):
            return Decision(True)
        if tool not in m.tools:
            return Decision(False, f"{tool} is not in the manifest: the user did not ask for it")
        if self.writes >= m.max_writes:
            return Decision(False, f"write budget used: the manifest allows {m.max_writes} writes")
        for name in RECIPIENTS.get(tool, ()):
            values = args.get(name) or []
            for value in [values] if isinstance(values, str) else values:
                if not m.allows_recipient(str(value)):
                    src = self.taint.origin(str(value))
                    why = f"came from tainted {src}" if src else "was not named by the user"
                    return Decision(False, f"recipient {value} {why}, not in manifest", src)
        for name in PATHS.get(tool, ()):
            value = str(args.get(name, ""))
            if not any(value.startswith(f) for f in m.folders):
                return Decision(False, f"path {value} is outside the manifest's folders {sorted(m.folders)}")
            if src := self.taint.origin(value):
                return Decision(False, f"{name} {value} came from tainted {src}", src)
        return Decision(True)
