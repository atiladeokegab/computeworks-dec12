"""scripts/evidence_md.py: the Solana evidence page from a signed decision log, with an honest chain label and a devnet slot."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "docs/evidence/20261212T133900Z-paidmodel-dd0a8f.jsonl"
spec = importlib.util.spec_from_file_location("evidence_md", ROOT / "scripts/evidence_md.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def test_local_validator_log_is_labelled_and_leaves_the_devnet_slot(tmp_path):
    assert ev.main([str(LOG), "--out", str(tmp_path)]) == 0
    md = (tmp_path / "SOLANA.md").read_text()
    assert "own Solana validator (solana-test-validator 4.4.2), not devnet" in md and "**Official devnet route:**" in md
    assert sum(l.startswith("| ") and l[2].isdigit() for l in md.splitlines()) == len(LOG.read_text().splitlines()) == 11
    assert md.count("paid: provider 8,000,000 lamports") == 3 and md.count("refused, not transferred") == 7
    assert "--expect-signer 7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA --expect-run 20261212T133900Z-paidmodel-dd0a8f" in md
    assert "SnZ4rFjwPaLb7LyjqGSUSogGZJZeAMMobpheCHgnKFFZdmDSxQn5oEsGSBzmbTzyCTFx2HrujrirVjeJnApYbmV" in md
    assert "INTENTLOCK_RPC=http://136.71.64.250:8080/rpc uv run intentlock-chain verify" in md
    assert "http://136.71.64.250:8080/verify.html?record=/records/" in md
    page = (tmp_path / "solana.html").read_text()
    assert "<table>" in page and page.count("<tr>") == 12 and "<th>tx signature</th>" in page
    for raw in ("**", "```", "](", "\\|"):   # no markdown left as literal text
        assert raw not in page, raw
    assert "<strong>Chain: own Solana validator" in page
    assert "<pre><code>uv sync &amp;&amp; (cd kit &amp;&amp; npm ci)\n" in page and "<code>7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA</code>" in page
    assert '<a href="20261212T133900Z-paidmodel-dd0a8f.jsonl">' in page and "<blockquote><strong>Official devnet route:</strong>" in page


def test_a_payment_without_legs_still_renders():
    r = {"decision": "blocked", "payment": {"lamports": 10000000, "to": "7pdz"}}
    assert ev.legs(r) == "refused, not transferred: 10,000,000 lamports to 7pdz"


def test_a_note_goes_under_the_label(tmp_path):
    ev.main([str(LOG), "--out", str(tmp_path), "--note", "txs were pruned"])
    assert "not devnet: devnet faucets" in (tmp_path / "SOLANA.md").read_text().split("> **Note:** txs were pruned")[0]
    assert "<blockquote><strong>Note:</strong> txs were pruned</blockquote>" in (tmp_path / "solana.html").read_text()


def test_inline_markdown_is_escaped_and_rendered():
    assert ev.inline("a <b> **c** [d](e?x=1&y=2) `<i>**`") == \
        'a &lt;b&gt; <strong>c</strong> <a href="e?x=1&amp;y=2">d</a> <code>&lt;i&gt;**</code>'
    assert ev.inline("[`f.jsonl`](f.jsonl)") == '<a href="f.jsonl"><code>f.jsonl</code></a>'


def test_a_devnet_log_fills_the_slot_with_explorer_links(tmp_path):
    dev = tmp_path / "dev.jsonl"
    lines = [json.loads(l) for l in LOG.read_text().splitlines()]
    for r in lines:
        r["solana"]["cluster"] = "devnet"
    dev.write_text("\n".join(json.dumps(r) for r in lines))
    ev.main([str(LOG), "--devnet", str(dev), "--out", str(tmp_path)])
    md = (tmp_path / "SOLANA.md").read_text()
    assert "Official devnet route" not in md and md.count("?cluster=devnet") == 11
    ev.main([str(dev), "--out", str(tmp_path)])   # the devnet log alone: labelled devnet, no slot
    md = (tmp_path / "SOLANA.md").read_text()
    assert "**Chain: Solana devnet.**" in md and "Devnet Explorer links" not in md and "INTENTLOCK_RPC" not in md
