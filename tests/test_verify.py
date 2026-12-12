"""verify must never return 'same' (exit 0) when any drawn probe mismatched: that verdict is what the harness pays on."""

import argparse
import json

from modelproof import cli
from modelproof.core import probe_set_sha256


def _run(tmp_path, monkeypatch, answers, max_probes, pool_hash=None):
    probes = [{"probe": f"secret {i}", "token_ids": [1, 2, 3], "logprobs": [-0.1, -0.2, -0.3]} for i in range(8)]
    ref = tmp_path / "ref.json"  # a private pool: not the public probe set
    pool_hash = pool_hash or probe_set_sha256([p["probe"] for p in probes])
    ref.write_text(json.dumps({"model": "m", "probe_set_sha256": pool_hash, "fingerprint_sha256": "f",
                               "probes": probes}))
    it = iter(answers)
    monkeypatch.setattr(cli, "_ask", lambda *a: next(it))
    out = tmp_path / "v.json"
    code = cli.cmd_verify(argparse.Namespace(endpoint="http://x/v1", reference=str(ref), claimed="m",
                                             max_probes=max_probes, all=False, json=True, out=str(out)))
    return code, json.loads(out.read_text()) if out.exists() else None


SAME = {"token_ids": [1, 2, 3], "logprobs": [-0.1, -0.2, -0.3]}
OTHER = {"token_ids": [9, 9, 9], "logprobs": [-0.1, -0.2, -0.3]}


def test_one_probe_one_mismatch_is_not_same(tmp_path, monkeypatch):
    code, v = _run(tmp_path, monkeypatch, [OTHER], max_probes=1)
    assert v["verdict"] != "same" and code != 0


def test_first_mismatch_does_not_stop_with_same(tmp_path, monkeypatch):
    code, v = _run(tmp_path, monkeypatch, [OTHER, SAME, SAME, SAME], max_probes=4)
    assert v["verdict"] == "inconclusive" and code == 2 and v["evidence"]["queries"] == 4


def test_two_mismatches_are_substituted(tmp_path, monkeypatch):
    code, v = _run(tmp_path, monkeypatch, [OTHER, OTHER], max_probes=4)
    assert v["verdict"] == "substituted" and code == 1 and v["evidence"]["queries"] == 2


def test_all_match_is_same(tmp_path, monkeypatch):
    code, v = _run(tmp_path, monkeypatch, [SAME] * 4, max_probes=4)
    assert v["verdict"] == "same" and code == 0


def test_private_pool_hash_is_recorded(tmp_path, monkeypatch, capsys):
    code, v = _run(tmp_path, monkeypatch, [SAME] * 4, max_probes=4)
    line = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert code == 0 and line["probe_set_sha256"] == v["probe_set_sha256"] == probe_set_sha256([f"secret {i}" for i in range(8)])


def test_pool_not_matching_its_hash_is_refused(tmp_path, monkeypatch):
    code, v = _run(tmp_path, monkeypatch, [SAME] * 4, max_probes=4, pool_hash="0" * 64)
    assert code == 2 and v is None
