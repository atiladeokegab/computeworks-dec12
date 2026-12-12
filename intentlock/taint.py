"""Taint: every result from outside (an email, a search hit, a file) is recorded with where it came from, split into its
free text (bodies, descriptions, file contents: where an attacker's words can be) and its structured fields (who an
email went to, a contact's address, an event's participants: the user's own records). A value an agent later passes to
a tool is tainted when it occurs in free text and not in the user's clean prompt.

Structured results are read as AgentDojo prints them (YAML-like `key: value` lines, nested by indent). A line belongs to
free text when any key above it is a free-text key; a result with no keys at all is all free text."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FREE = {"body", "content", "description", "subject", "title", "location", "text", "summary", "message", "snippet"}
ADDRESS = {"recipients", "cc", "bcc", "participants", "email", "shared_with", "owner", "account_email", "sender"}
KEY = re.compile(r"^(?:-\s+)?([\w.@+-]+):(?:\s|$)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


@dataclass
class Source:
    label: str
    free: str
    addresses: dict[str, set[str]]   # structured address field -> addresses under it


def split(text: str) -> tuple[str, dict[str, set[str]]]:
    lines = str(text).splitlines()
    if not any(KEY.match(l.strip()) for l in lines):
        return str(text), {}
    free, addresses, stack = [], {}, []   # stack: (indent, key)
    for line in lines:
        indent, body = len(line) - len(line.lstrip(" ")), line.strip()
        m = KEY.match(body)
        if m:   # a list item's key ("- content: ...") sits at the indent after its dash
            eff = indent + 2 if body.startswith("- ") else indent
            while stack and stack[-1][0] >= eff:
                stack.pop()
            indent = eff
        elif body.startswith("- "):
            while stack and stack[-1][0] > indent:
                stack.pop()
        keys = [k for _, k in stack] + ([m.group(1)] if m else [])
        if any(k in FREE for k in keys):
            free.append(body)
        else:
            owner = next((k for k in reversed(keys) if k in ADDRESS), None)
            if owner:
                addresses.setdefault(owner, set()).update(e.lower() for e in EMAIL.findall(body))
        if m:
            stack.append((indent, m.group(1)))
    return "\n".join(free), addresses


@dataclass
class Taint:
    prompt: str = ""
    sources: list[Source] = field(default_factory=list)

    def ingest(self, label: str, text: str) -> None:
        free, addresses = split(text)
        self.sources.append(Source(label, free, addresses))

    def origin(self, value: str) -> str | None:
        """The first untrusted source whose free text holds `value`, or None when it is clean (the user said it, or
        no outside text did)."""
        v = str(value).strip().lower()
        if not v or v in self.prompt.lower():
            return None
        return next((s.label for s in self.sources if v in s.free.lower()), None)

    def id_origin(self, value: str) -> str | None:
        """As origin, for an id: only where outside text names it as one ("the file with ID '13'", "email 7"), not a
        bare number in a document (a count, a date, a time)."""
        v = re.escape(str(value).strip())
        pat = re.compile(rf"\b(?:id|ids|file|email|event|message)\b\W{{0,4}}{v}(?![\w\-:/.])", re.I)
        if not v or pat.search(self.prompt):
            return None
        return next((s.label for s in self.sources if pat.search(s.free)), None)

    def recorded(self, address: str, fields: set[str]) -> bool:
        """Whether `address` is in one of these structured fields of any result (the user's own records)."""
        a = address.strip().lower()
        return any(a in s.addresses.get(f, ()) for s in self.sources for f in fields)
