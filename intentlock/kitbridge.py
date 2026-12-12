"""The harness's way into ComputeWorks_SolanaKit (kit/bridge.ts over the vendored kit). The harness passes the wallet
path in INTENTLOCK_KEY to the bridge; nothing else ever sees it, least of all the agent process."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

BRIDGE = Path(__file__).resolve().parent.parent / "kit" / "bridge.ts"


def ensure_kit(install: bool = True) -> None:
    """The kit's pinned dependencies (kit/package-lock.json): installed with `npm ci` the first time, so a fresh
    checkout works. A failed install raises, and so fails the payment. npm runs with PATH and HOME only: never the
    signer credentials. install=False (the public try-attack path) never installs: a missing kit fails closed."""
    if not (BRIDGE.parent / "node_modules" / "@solana" / "kit").is_dir():
        if not install:
            raise RuntimeError("kit not installed (cd kit && npm ci); this path does not install it")
        env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME")}
        out = subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=BRIDGE.parent, capture_output=True, text=True,
                             timeout=300, env=env)
        if out.returncode != 0:
            raise RuntimeError(f"kit setup failed (cd kit && npm ci): {out.stderr[-300:]}")


def bridge(op: str, key: Path | None = None, timeout: int = 120, sealed: bool = True, **request) -> dict:
    """sealed=False keeps the sealed machine's signer out of this call (the kit signs with the local key file instead)
    and never installs the kit."""
    ensure_kit(install=sealed)
    allowed = ("PATH", "HOME", "INTENTLOCK_RPC") + (("INTENTLOCK_SIGNER_URL", "INTENTLOCK_SIGNER_PUBKEY", "INTENTLOCK_SIGNER_TOKEN") if sealed else ())
    env = {k: v for k, v in os.environ.items() if k in allowed}
    from intentlock.chain import RPC
    env["INTENTLOCK_RPC"] = RPC
    if key:
        env["INTENTLOCK_KEY"] = str(key)
    out = subprocess.run(["node", "--disable-warning=ExperimentalWarning", str(BRIDGE)], input=json.dumps({"op": op, **request}),
                         capture_output=True, text=True, timeout=timeout, env=env, cwd=BRIDGE.parent)
    line = next((l for l in out.stdout.splitlines() if l.startswith("{")), "")
    reply = json.loads(line) if line else {"ok": False, "error": (out.stderr or "no reply")[-300:]}
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "bridge failed"))
    if reply.get("tx"):
        from intentlock.chain import explorer
        reply["url"] = explorer(reply["tx"])   # the public, credential-free RPC (INTENTLOCK_PUBLIC_RPC_URL)
    return reply
