"""Solana verification evidence: one signed decision log in, docs/evidence/SOLANA.md and solana.html out.

    uv run python scripts/evidence_md.py docs/evidence/<run_id>.jsonl [--devnet docs/evidence/<devnet_run_id>.jsonl]

The main log's own cluster sets the label at the top. --devnet fills the devnet slot from a devnet run's log; without it
the slot says the devnet run is pending. Reads the log only; the verify command it prints re-checks everything on chain."""
from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "evidence"
LOCAL_RPC = "http://127.0.0.1:8899"
LOCAL_LABEL = ("own Solana validator (solana-test-validator 4.4.2), not devnet: devnet faucets were closed on event day; "
               "devnet run added if SOL arrives")
DEVNET_LABEL = "Solana devnet"
EXPLORER = "https://explorer.solana.com/tx/{}?cluster=devnet"


def load(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text().splitlines():
        if line.strip():
            rec = json.loads(line)
            rows.append({**json.loads(rec["record_canonical"]), "_rec": rec})
    if not rows:
        raise SystemExit(f"{path}: no records")
    return rows


def is_devnet(rows: list[dict]) -> bool:
    return all((r["_rec"].get("solana") or {}).get("cluster") == "devnet" for r in rows)


def sol(lamports: int) -> str:
    return f"{lamports / 1e9:g} SOL"


def legs(r: dict) -> str:
    p = r.get("payment")
    if not p:
        return "none (memo only)"
    moved = "paid" if r["decision"] == "allowed" else "refused, not transferred"
    return f"{moved}: " + "; ".join(f"{l['role']} {l['lamports']:,} lamports to {l['to']}" for l in p.get("legs") or [p])


def table(rows: list[dict], devnet: bool) -> list[list[str]]:
    out = []
    for r in rows:
        s = r["_rec"].get("solana") or {}
        tx = s.get("tx") or f"not posted: {s.get('why', 'unknown')}"
        link = EXPLORER.format(s["tx"]) if devnet and s.get("tx") else ""
        out.append([str(r["seq"]), r["tool"], r["decision"], (r.get("reason") or "")[:140], tx, link, legs(r),
                    s.get("memo") or f"intentlock:v1:{r['_rec']['sha256']}"])
    return out


HEAD = ["#", "tool", "decision", "reason", "tx signature", "Explorer", "transfer legs", "memo (record hash)"]


def verify_cmd(rows: list[dict], log: Path, devnet: bool) -> str:
    rpc = "" if devnet else f"INTENTLOCK_RPC={LOCAL_RPC} "
    return (f"{rpc}uv run intentlock-chain verify {log.as_posix()} --expect-signer {rows[0]['_rec']['signer']} "
            f"--expect-run {rows[0]['run_id']}   # exit 0: every record signed, chained and on chain")


def md(rows, log, dev_rows, dev_log) -> str:
    devnet = is_devnet(rows)
    pp = next((r["passport"] for r in rows if r.get("passport")), None)
    lines = [f"# Solana verification evidence: run `{rows[0]['run_id']}`", "",
             f"**Chain: {DEVNET_LABEL if devnet else LOCAL_LABEL}.**", "",
             f"Every decision the harness made is signed by `{rows[0]['_rec']['signer']}` and recorded on chain: an allowed "
             "payment is one transaction carrying the three transfer legs and the record's hash as a memo; a refusal is a "
             "memo-only transaction (nothing transferred). Log: " + f"[`{log.as_posix()}`]({log.name}).", ""]
    if pp:
        lines += ["## Model passport", "",
                  f"- model `{pp['model_id']}`, owner `{pp['owner']}`, passport sha256 `{pp['sha256']}`",
                  f"- registration tx: `{pp.get('registered_tx') or 'not registered'}`", ""]
    lines += ["## On-chain actions", "", "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    lines += ["| " + " | ".join(c.replace("|", "\\|") if i != 5 or not c else f"[open]({c})" for i, c in enumerate(row)) + " |"
              for row in table(rows, devnet)]
    lines += ["", "## Reproduce", "", "```bash", "uv sync && (cd kit && npm ci)", verify_cmd(rows, log, devnet), "```", ""]
    if not devnet:
        lines += ["The transactions live on our own validator, so Explorer links open only against it "
                  f"(Explorer → custom RPC `{LOCAL_RPC}`); the verify command above is the check.", ""]
        lines += ["## Devnet Explorer links", ""]
        if dev_rows:
            lines += ["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
            lines += ["| " + " | ".join(f"[open]({c})" if i == 5 and c else c for i, c in enumerate(row)) + " |"
                      for row in table(dev_rows, True)]
            lines += ["", "```bash", verify_cmd(dev_rows, dev_log, True), "```"]
        else:
            lines += ["> **DEVNET SLOT (pending):** devnet run not yet made (no devnet SOL). Regenerate with "
                      "`uv run python scripts/evidence_md.py <this log> --devnet docs/evidence/<devnet run>.jsonl`."]
    return "\n".join(lines) + "\n"


def to_html(text: str) -> str:
    """The same evidence for the Pages site: tables as tables, everything else escaped as text."""
    body, rows = [], []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            if not line.startswith("|---"):
                rows.append([c.strip() for c in line.strip("|").split(" | ")])
            continue
        if rows:
            body.append("<table>" + "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in rows)
                        + "</table>")
            rows = []
        if line.startswith("#"):
            n = len(line) - len(line.lstrip("#"))
            body.append(f"<h{n}>{html.escape(line[n:].strip())}</h{n}>")
        elif line.strip():
            body.append(f"<p>{html.escape(line)}</p>")
    style = "body{font:14px system-ui;max-width:1200px;margin:2em auto}td{border:1px solid #ccc;padding:4px;word-break:break-all}"
    return f"<!doctype html><meta charset=utf-8><title>Solana evidence</title><style>{style}</style>" + "\n".join(body) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", type=Path)
    ap.add_argument("--devnet", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    dev = load(a.devnet) if a.devnet else None
    text = md(load(a.log), a.log, dev, a.devnet)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "SOLANA.md").write_text(text)
    (a.out / "solana.html").write_text(to_html(text))
    print(f"wrote {a.out / 'SOLANA.md'} and solana.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
