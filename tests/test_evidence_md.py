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
    assert "own Solana validator (solana-test-validator 4.4.2), not devnet" in md and "DEVNET SLOT (pending)" in md
    assert sum(l.startswith("| ") and l[2].isdigit() for l in md.splitlines()) == len(LOG.read_text().splitlines()) == 11
    assert md.count("paid: provider 8,000,000 lamports") == 3 and md.count("refused, not transferred") == 7
    assert "--expect-signer 7wKmugGZBbregk9K1GyzoMWPBjkpZZbrYVCmzuxeaNvA --expect-run 20261212T133900Z-paidmodel-dd0a8f" in md
    assert "SnZ4rFjwPaLb7LyjqGSUSogGZJZeAMMobpheCHgnKFFZdmDSxQn5oEsGSBzmbTzyCTFx2HrujrirVjeJnApYbmV" in md
    assert "<table>" in (tmp_path / "solana.html").read_text()


def test_a_devnet_log_fills_the_slot_with_explorer_links(tmp_path):
    dev = tmp_path / "dev.jsonl"
    lines = [json.loads(l) for l in LOG.read_text().splitlines()]
    for r in lines:
        r["solana"]["cluster"] = "devnet"
    dev.write_text("\n".join(json.dumps(r) for r in lines))
    ev.main([str(LOG), "--devnet", str(dev), "--out", str(tmp_path)])
    md = (tmp_path / "SOLANA.md").read_text()
    assert "DEVNET SLOT (pending)" not in md and md.count("?cluster=devnet") == 11
    ev.main([str(dev), "--out", str(tmp_path)])   # the devnet log alone: labelled devnet, no slot
    md = (tmp_path / "SOLANA.md").read_text()
    assert "**Chain: Solana devnet.**" in md and "Devnet Explorer links" not in md and "INTENTLOCK_RPC" not in md
