"""Solana verification evidence: one signed decision log in, docs/evidence/SOLANA.md and solana.html out.

    uv run python scripts/evidence_md.py docs/evidence/<run_id>.jsonl [--devnet docs/evidence/<devnet_run_id>.jsonl]

The main log's own cluster sets the label at the top. --devnet fills the devnet slot from a devnet run's log; without it
the slot says the devnet run is pending. Reads the log only; the verify command it prints re-checks everything on chain."""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "evidence"
LOCAL_RPC = "http://127.0.0.1:8899"
LIVE = "http://136.71.64.250:8080"             # the demo host: serves verify.html, /records/ and a read-only /rpc of our validator
PUBLIC_RPC = f"{LIVE}/rpc"
LOCAL_LABEL = ("own Solana validator (solana-test-validator 4.4.2), not devnet: devnet faucets were closed on event day; "
               "run on our own validator; the run hash is anchored on public devnet (see below)")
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
    return f"{moved}: " + "; ".join(" ".join(filter(None, [l.get("role"), f"{l['lamports']:,} lamports to {l['to']}"]))
                                  for l in p.get("legs") or [p])


def table(rows: list[dict], devnet: bool) -> list[list[str]]:
    out = []
    for r in rows:
        s = r["_rec"].get("solana") or {}
        tx = s.get("tx") or f"not posted: {s.get('why', 'unknown')}"
        link = (EXPLORER.format(s["tx"]) if devnet else f"../tx.html?sig={s['tx']}") if s.get("tx") else ""   # ../ works on the box and on Pages
        out.append([str(r["seq"]), r["tool"], r["decision"], (r.get("reason") or "")[:140], tx, link, legs(r),
                    s.get("memo") or f"intentlock:v1:{r['_rec']['sha256']}"])
    return out


HEAD = ["#", "tool", "decision", "reason", "tx signature", "Explorer", "transfer legs", "memo (record hash)"]


def verify_cmd(rows: list[dict], log: Path, devnet: bool, rpc_url: str = LOCAL_RPC) -> str:
    rpc = "" if devnet else f"INTENTLOCK_RPC={rpc_url} "
    return (f"{rpc}uv run intentlock-chain verify {log.as_posix()} --expect-signer {rows[0]['_rec']['signer']} "
            f"--expect-run {rows[0]['run_id']}   # exit 0: every record signed, chained and on chain")


def md(rows, log, dev_rows, dev_log, note: str | None = None, passport_tx: str | None = None,
       insurance: Path | None = None) -> str:
    devnet = is_devnet(rows)
    pp = next((r["passport"] for r in rows if r.get("passport")), None)
    lines = [f"# Solana verification evidence: run `{rows[0]['run_id']}`", "",
             f"**Chain: {DEVNET_LABEL if devnet else LOCAL_LABEL}.**", ""] + ([f"> **Note:** {note}", ""] if note else []) + [
             f"Every decision the harness made is signed by `{rows[0]['_rec']['signer']}` and recorded on chain: an allowed "
             "payment is one transaction carrying the three transfer legs and the record's hash as a memo; a refusal is a "
             "memo-only transaction (nothing transferred). Log: " + f"[`{log.as_posix()}`]({log.name}).", ""]
    att = rows[0].get("attestation") or {}
    if att.get("label"):
        lines += [f"Signer attestation ({att.get('mode')}): {att['label']}"
                  + (f"; AttestedSignerAccount `{att['attested_signer_pda']}`, verifier program `{att.get('verifier_program')}`"
                     if att.get("attested_signer_pda") else "") + ".", "",
                  "On-chain enforcement: the [paygate program](paygate.html) pays only for an attested, signed, allowlisted record.", ""]
    if pp:
        lines += ["## Model passport", "",
                  f"- model `{pp['model_id']}`, owner `{pp['owner']}`, passport sha256 `{pp['sha256']}`",
                  f"- registration tx: `{passport_tx or pp.get('registered_tx') or 'not registered'}`"
                  + (" (re-registered on the current ledger; the records name the first registration, since pruned)"
                     if passport_tx and passport_tx != pp.get("registered_tx") else ""), ""]
    lines += ["## On-chain actions", "", "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    lines += ["| " + " | ".join(c.replace("|", "\\|") if i != 5 or not c else f"[open]({c})" for i, c in enumerate(row)) + " |"
              for row in table(rows, devnet)]
    lines += ["", "## Reproduce", "", "```bash", "uv sync && (cd kit && npm ci)"]
    if not devnet:
        lines += ["# from anywhere, through the demo host's read-only RPC proxy of our validator:", verify_cmd(rows, log, devnet, PUBLIC_RPC),
                  "# on the validator's own machine:"]
    lines += [verify_cmd(rows, log, devnet), "```", ""]
    if not devnet:
        run, signer = rows[0]["run_id"], rows[0]["_rec"]["signer"]
        lines += ["**Verify in your browser:** [the live demo's verify page]"
                  f"({LIVE}/verify.html?record=/records/{run}.jsonl&rpc=/rpc&signer={signer}&run={run}) re-checks every record, "
                  "its signature and its transaction against the same read-only RPC.", ""]
        if insurance:
            lines += [f"**If the validator is ever pruned or lost:** [`{insurance.name}`]({insurance.name}) holds the saved "
                      "getTransaction answer for every transaction cited here, the passport registration, the attested-signer "
                      "account and the validator's genesis hash.", ""]
        lines += ["## Devnet Explorer links", ""]
        if dev_rows:
            lines += ["| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
            lines += ["| " + " | ".join(f"[open]({c})" if i == 5 and c else c for i, c in enumerate(row)) + " |"
                      for row in table(dev_rows, True)]
            lines += ["", "```bash", verify_cmd(dev_rows, dev_log, True), "```"]
        else:
            lines += ["> **Official devnet route:** our sealed key transacts with the official devnet verifier `EKfH…` "
                      f"(issue_tdx_challenge, success, sig [51Hc8N…]({EXPLORER.format("51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr")})); "
                      "the official consumer `A5cS…` refuses it "
                      f"(IncorrectProgramId, sig [DDpLvr…]({EXPLORER.format("DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe")})) "
                      "until the organisers add a TDX policy. Our runs are on our own Solana validator, not devnet."]
    return "\n".join(lines) + "\n"


INLINE = re.compile(r"`([^`]*)`|\*\*(.+?)\*\*|\[(.+?)\]\(([^)\s]+)\)")


def inline(text: str) -> str:
    """The markdown this script writes, inline: `code`, **bold**, [text](url), leftmost first; everything escaped."""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        code, bold, label, url = m.groups()
        out.append(f"<code>{html.escape(code)}</code>" if code is not None else
                   f"<strong>{inline(bold)}</strong>" if bold is not None else
                   f'<a href="{html.escape(url)}">{inline(label)}</a>')
        pos = m.end()
    return "".join(out) + html.escape(text[pos:])


def to_html(text: str) -> str:
    """The same evidence for the Pages site, as real HTML: the subset of markdown md() writes (headings, paragraphs,
    lists, a blockquote, a code fence, tables)."""
    body, rows, code = [], [], None
    for line in text.splitlines() + [""]:
        if code is not None:
            if line.startswith("```"):
                body.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
                code = None
            else:
                code.append(line)
            continue
        if line.startswith("|"):
            if not line.startswith("|---"):
                rows.append([c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])])
            continue
        if rows:
            head, *rest = rows
            body.append("<table><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
                        + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rest) + "</table>")
            rows = []
        if line.startswith("```"):
            code = []
        elif line.startswith("#"):
            n = len(line) - len(line.lstrip("#"))
            body.append(f"<h{n}>{inline(line[n:].strip())}</h{n}>")
        elif line.startswith("- "):
            body.append(f"<ul><li>{inline(line[2:])}</li></ul>")
        elif line.startswith("> "):
            body.append(f"<blockquote>{inline(line[2:])}</blockquote>")
        elif line.strip():
            body.append(f"<p>{inline(line)}</p>")
    style = ("body{font:14px system-ui;max-width:1200px;margin:2em auto}td,th{border:1px solid #ccc;padding:4px;"
             "overflow-wrap:anywhere;text-align:left}table{border-collapse:collapse}td:nth-child(-n+3),th:nth-child(-n+3),th:nth-child(6){white-space:nowrap}pre{background:#f4f4f4;padding:8px;"
             "white-space:pre-wrap}blockquote{border-left:4px solid #e0a000;margin:0;padding:4px 12px}"
             "@media(max-width:700px){body{margin:1em;overflow-wrap:anywhere}table{display:block;overflow-x:auto}td,th{overflow-wrap:normal;min-width:4em}}")   # phones: the wide tables scroll, the page does not
    return (f"<!doctype html><meta charset=utf-8><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Solana evidence</title><style>{style}</style>\n"
            + "\n".join(body).replace("</ul>\n<ul>", "\n") + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log", type=Path)
    ap.add_argument("--devnet", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--note", help="one line shown under the chain label (e.g. why the txs no longer verify)")
    ap.add_argument("--passport-tx", help="the passport's current registration tx, when it was re-registered after the run")
    ap.add_argument("--insurance", type=Path, help="saved getTransaction answers for the cited txs (linked from the page)")
    ap.add_argument("--extra", type=Path, help="a markdown section added before Reproduce (e.g. the official devnet transactions)")
    a = ap.parse_args(argv)
    dev = load(a.devnet) if a.devnet else None
    text = md(load(a.log), a.log, dev, a.devnet, a.note, a.passport_tx, a.insurance)
    if a.extra:
        text = text.replace("\n## Reproduce\n", "\n" + a.extra.read_text().strip() + "\n\n## Reproduce\n", 1)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "SOLANA.md").write_text(text)
    (a.out / "solana.html").write_text(to_html(text))
    print(f"wrote {a.out / 'SOLANA.md'} and solana.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
