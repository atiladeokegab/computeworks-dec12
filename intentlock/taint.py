"""Taint: every result from outside (an email, a search hit, a file) is recorded with where it came from. A value an agent
later passes to a tool is tainted when it occurs in such a result and not in the user's clean prompt."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Taint:
    prompt: str = ""
    sources: list[tuple[str, str]] = field(default_factory=list)   # (label, text), e.g. ("email #42", body)

    def ingest(self, label: str, text: str) -> None:
        self.sources.append((label, str(text)))

    def origin(self, value: str) -> str | None:
        """The first untrusted source holding `value`, or None when it is clean (the user said it, or nothing outside did)."""
        v = str(value).strip().lower()
        if not v or v in self.prompt.lower():
            return None
        return next((label for label, text in self.sources if v in text.lower()), None)
