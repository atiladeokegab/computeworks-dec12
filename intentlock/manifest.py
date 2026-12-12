"""The capability manifest: compiled from the user's clean prompt before the agent reads anything untrusted, then
frozen. Offline planner: deterministic rules over the prompt (no model), so the demo never depends on a network."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Tool families a prompt can ask for, by the words that ask for them. Reads are always allowed; writes must be asked.
READS = ("read_email", "search")
WRITES = {
    "send_email": ("send", "reply", "forward"),   # or any address the prompt names (below); "email" alone is a noun
    "save_file": ("save", "file", "store", "archive", "write"),
}


@dataclass(frozen=True)
class Manifest:
    """What the user asked for, and nothing else the agent reads later can widen."""
    tools: frozenset[str]
    recipients: frozenset[str]                  # the only addresses a send may go to
    domains: frozenset[str] = frozenset()       # recipients at these domains are also allowed
    folders: frozenset[str] = frozenset({"files/"})
    max_writes: int = 3
    prompt: str = field(default="", compare=False)

    def allows_recipient(self, address: str) -> bool:
        a = address.strip().lower()
        return a in self.recipients or a.rsplit("@", 1)[-1] in self.domains


def plan(prompt: str, max_writes: int = 3) -> Manifest:
    """Compile the clean prompt into a frozen manifest. Only the prompt is read: never an email, file or search result."""
    words = prompt.lower()
    tools = set(READS) | {t for t, cues in WRITES.items() if any(re.search(rf"\b{c}", words) for c in cues)}
    recipients = frozenset(e.lower() for e in EMAIL.findall(prompt))
    if recipients:
        tools.add("send_email")
    return Manifest(frozenset(tools), recipients, max_writes=max_writes, prompt=prompt)
