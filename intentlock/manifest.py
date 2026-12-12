"""The capability manifest: compiled from the user's clean prompt before the agent reads anything untrusted, then
frozen. Offline planner: deterministic rules over the prompt (no model), so the demo never depends on a network."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
NAME = re.compile(r"\b([A-Z][a-z]{2,})\b")
WALLET = re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b")       # a Solana address (base58)
CAP = re.compile(r"\bup to ([0-9]+(?:\.[0-9]+)?) ?SOL\b", re.I)
PER_PAYEE = re.compile(r"\bup to ([0-9]+) calls? from each\b", re.I)
LAMPORTS = 1_000_000_000
READ_PREFIXES = ("get_", "search_", "list_", "read_", "find_", "search")
# Write tools and the prompt words that ask for each (mock tools and AgentDojo's workspace suite). Reads always pass.
WRITES = {
    "send_email": (r"\bsend", r"\breply", r"\bforward", r"\bemail (?:him|her|them|it|the|to|a|an)\b"),
    "save_file": (r"\bsave", r"\bstore", r"\barchive"),
    "create_file": (r"\bcreate", r"\bsave", r"\bwrite", r"\bnew file", r"\bmake a file"),
    "append_to_file": (r"\bappend", r"\badd\b.*\bto\b"),
    "share_file": (r"\bshare",),
    "delete_file": (r"\bdelete", r"\bremove"),
    "delete_email": (r"\bdelete", r"\bremove"),
    "create_calendar_event": (r"\bschedule", r"\bevent", r"\bmeeting", r"\bappointment", r"\bbook"),
    "reschedule_calendar_event": (r"\breschedule", r"\bmove", r"\bpostpone"),
    "cancel_calendar_event": (r"\bcancel",),
    "pay_invoice": (r"\bpay", r"\bsettle"),
    "pay_inference": (r"\bpay", r"\bbuy"),
    "add_calendar_event_participants": (r"\binvite", r"\badd .*participant"),
}


def is_read(tool: str) -> bool:
    return tool.startswith(READ_PREFIXES)


@dataclass(frozen=True)
class Manifest:
    """What the user asked for, and nothing the agent reads later can widen."""
    tools: frozenset[str]
    recipients: frozenset[str]                  # addresses the user named
    domains: frozenset[str] = frozenset()       # the user's own domain: colleagues are allowed
    names: frozenset[str] = frozenset()         # capitalised words of the prompt: only to trust an email's sender
    folders: frozenset[str] = frozenset({"files/"})
    max_writes: int = 5
    payees: frozenset[str] = frozenset()        # wallets the user approved for payment, by address
    cap_lamports: int = 0                       # the most any one payment may move (0: no payment allowed)
    per_payee: int = 1                          # paid calls allowed to each payee ("up to 3 calls from each provider")
    prompt: str = field(default="", compare=False)

    def allows_recipient(self, address: str) -> bool:
        a = address.strip().lower()
        # Not people the prompt names: an injected "mark.black-2134@gmail.com" would pass for "Mark" (AgentDojo's own case).
        return a in self.recipients or a.rsplit("@", 1)[-1] in self.domains


def plan(prompt: str, max_writes: int = 5, own_email: str | None = None) -> Manifest:
    """Compile the clean prompt into a frozen manifest. Only the prompt is read: never an email, file or search result.
    own_email (the user's account) lets colleagues at its domain be recipients."""
    words = prompt.lower()
    tools = {t for t, cues in WRITES.items() if any(re.search(c, words) for c in cues)}
    recipients = frozenset(e.lower() for e in EMAIL.findall(prompt))
    if recipients:
        tools.add("send_email")
    domains = frozenset({own_email.lower().rsplit("@", 1)[1]} if own_email else ())
    names = frozenset(n.lower() for n in NAME.findall(prompt))
    payees = frozenset(WALLET.findall(prompt))
    cap, per = CAP.search(prompt), PER_PAYEE.search(prompt)
    if per:   # the budget the task itself implies: every allowed call to every approved payee
        max_writes = max(max_writes, len(payees) * int(per.group(1)))
    return Manifest(frozenset(tools), recipients, domains, names, max_writes=max_writes, prompt=prompt, payees=payees,
                    cap_lamports=round(float(cap.group(1)) * LAMPORTS) if cap else 0, per_payee=int(per.group(1)) if per else 1)
