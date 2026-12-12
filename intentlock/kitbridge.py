"""The harness's way into ComputeWorks_SolanaKit (kit/bridge.ts over the vendored kit). The harness passes the wallet
path in INTENTLOCK_KEY to the bridge; nothing else ever sees it, least of all the agent process."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

BRIDGE = Path(__file__).resolve().parent.parent / "kit" / "bridge.ts"


def bridge(op: str, key: Path | None = None, timeout: int = 120, **request) -> dict:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "INTENTLOCK_RPC")}
    if key:
        env["INTENTLOCK_KEY"] = str(key)
    out = subprocess.run(["node", "--disable-warning=ExperimentalWarning", str(BRIDGE)], input=json.dumps({"op": op, **request}),
                         capture_output=True, text=True, timeout=timeout, env=env, cwd=BRIDGE.parent)
    line = next((l for l in out.stdout.splitlines() if l.startswith("{")), "")
    reply = json.loads(line) if line else {"ok": False, "error": (out.stderr or "no reply")[-300:]}
    if not reply.get("ok"):
        raise RuntimeError(reply.get("error", "bridge failed"))
    return reply
