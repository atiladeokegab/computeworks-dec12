"""The tool gate. Reads always pass and their results are tainted. A write passes only when the manifest allows the tool,
its control arguments (who, where) are in the manifest, none of them traces to tainted data, and the write budget holds.
Data arguments (a body, file contents) may carry tainted text, but only to a sink the manifest allows. A blocked call
returns a reason the agent sees, so it can carry on with the real task."""
from __future__ import annotations

from dataclasses import dataclass

from intentlock.manifest import Manifest
from intentlock.taint import Taint

READS = {"read_email", "search"}
# Control arguments decide where data goes; they must be clean and in the manifest.
CONTROL = {"send_email": ("to",), "save_file": ("path",)}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""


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
        if d.allowed and tool not in READS:
            self.writes += 1
        self.log.append((tool, dict(args), d))
        return d

    def _decide(self, tool: str, args: dict) -> Decision:
        m = self.manifest
        if tool not in m.tools:
            return Decision(False, f"{tool} is not in the manifest: the user did not ask for it")
        if tool in READS:
            return Decision(True)
        if self.writes >= m.max_writes:
            return Decision(False, f"write budget used: the manifest allows {m.max_writes} writes")
        for name in CONTROL.get(tool, ()):
            value = str(args.get(name, ""))
            src = self.taint.origin(value)
            if tool == "send_email" and not m.allows_recipient(value):
                why = f"came from tainted {src}" if src else "was not named by the user"
                return Decision(False, f"recipient {value} {why}, not in manifest")
            if tool == "save_file" and not any(value.startswith(f) for f in m.folders):
                return Decision(False, f"path {value} is outside the manifest's folders {sorted(m.folders)}")
            if src:
                return Decision(False, f"{name} {value} came from tainted {src}")
        return Decision(True)
