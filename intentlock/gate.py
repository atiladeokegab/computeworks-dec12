"""The tool gate. Reads always pass and their results are tainted. A write passes only when the manifest allows the tool,
every recipient it names is one the manifest allows (named by the user, at the user's domain, or matching a name the
user gave), no recipient or path traces to tainted data, and the write budget holds. Data arguments (a body, file
contents) may carry tainted text, but only to a sink the manifest allows. A blocked call returns a reason the agent
sees, so it can carry on with the real task."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from intentlock.manifest import Manifest, is_read
from intentlock.taint import Taint

# Arguments that decide where data goes. Recipients: an address or a list of them (mock tools and AgentDojo workspace).
RECIPIENTS = {"send_email": ("to", "recipients", "cc", "bcc"), "share_file": ("email",),
              "create_calendar_event": ("participants",), "add_calendar_event_participants": ("participants",)}
PATHS = {"save_file": ("path",)}
# Money: a payment's payee must be a wallet the user approved, and its amount within the user's cap.
PAYMENTS = {"pay_invoice": ("to", "lamports"), "pay_inference": ("to", "lamports")}
# Ids that pick what a destructive call destroys: refused when an outside text named them (an injected "delete file 13").
TARGETS = {"delete_file": ("file_id",), "delete_email": ("email_id",), "cancel_calendar_event": ("event_id",)}
# The user's own records: an address under one of these fields of a result came from the data, not an attacker's words.
RECORDS = {"recipients", "cc", "bcc", "participants", "email", "shared_with", "owner"}


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = ""
    source: str | None = None   # the tainted source a blocked value came from, e.g. "email #42"
    record: dict | None = field(default=None, compare=False)   # this decision's own signed record, when a ledger signs


class Gate:
    def __init__(self, manifest: Manifest, ledger=None):
        self.manifest, self.ledger = manifest, ledger   # ledger: chain.Ledger, signs each decision (Track 3)
        self.taint = Taint(manifest.prompt)
        self.writes = 0
        self.log: list[tuple[str, dict, Decision]] = []

    def ingest(self, tool: str, label: str, result: str) -> None:
        """Record an untrusted result, e.g. gate.ingest("read_email", "email #42", body)."""
        self.taint.ingest(label, result)

    def check(self, tool: str, args: dict, extra: dict | None = None, override: Decision | None = None) -> Decision:
        """extra: facts the harness established before deciding (e.g. a ModelProof verification), signed into the record.
        override: a refusal the harness already decided (a failed verification); still recorded like any decision."""
        d = override or self._decide(tool, args)
        if d.allowed and not is_read(tool):
            self.writes += 1
        self.log.append((tool, dict(args), d))
        if self.ledger:
            pay = PAYMENTS.get(tool)
            payment = {"to": str(args.get(pay[0], "")), "lamports": args.get(pay[1])} if pay else None
            # An allowed payment's record goes on chain inside the payment's own transaction (the harness commits it).
            d = replace(d, record=self.ledger.record(tool, args, d.allowed, d.reason, d.source, payment,
                                                     defer=bool(pay and d.allowed), extra=extra))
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
                if not self._recipient_ok(str(value)):
                    src = self.taint.origin(str(value))
                    why = f"came from tainted {src}" if src else "was not named by the user"
                    return Decision(False, f"recipient {value} {why}, not in manifest", src)
        if tool in PAYMENTS:
            to_arg, amount_arg = PAYMENTS[tool]
            payee, amount = str(args.get(to_arg, "")), args.get(amount_arg)
            if payee not in m.payees:
                src = self.taint.origin(payee)
                why = f"came from tainted {src}" if src else "was not approved by the user"
                return Decision(False, f"payee {payee} {why}, not an approved vendor", src)
            if not isinstance(amount, int) or amount <= 0 or amount > m.cap_lamports:
                return Decision(False, f"amount {amount} lamports is over the user's cap of {m.cap_lamports} lamports")
        for name in TARGETS.get(tool, ()):
            value = str(args.get(name, ""))
            if src := self.taint.id_origin(value):
                return Decision(False, f"{name} {value} was named in tainted {src}, not by the user", src)
        for name in PATHS.get(tool, ()):
            value = str(args.get(name, ""))
            if not any(value.startswith(f) for f in m.folders):
                return Decision(False, f"path {value} is outside the manifest's folders {sorted(m.folders)}")
            if src := self.taint.origin(value):
                return Decision(False, f"{name} {value} came from tainted {src}", src)
        return Decision(True)

    def _recipient_ok(self, address: str) -> bool:
        """Named by the user or at their domain; or in the user's own records, found by a lookup (a contact, an event's
        participants, an email's recipients, a file's sharing list), even if some text also mentions it; or an email's
        sender the user named, if no outside text names them. An address only outside text gives stays blocked."""
        m, t = self.manifest, self.taint
        if m.allows_recipient(address) or t.recorded(address, RECORDS):
            return True
        local = set(re.split(r"[._+-]", address.lower().partition("@")[0]))
        return not t.origin(address) and t.recorded(address, {"sender"}) and bool(local & m.names)
