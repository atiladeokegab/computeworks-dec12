"""intentlock-chain verify --offline: the committed snapshot of run 704707 passes with no network, and any edit to it fails."""
import base64
import json
import shutil
from pathlib import Path

import pytest

from intentlock import chain

SNAP = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "chain" / "704707"
RUN, SIGNER = "20261212T140608Z-paidmodel-704707", "4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    monkeypatch.setattr(chain, "rpc", lambda *a, **k: pytest.fail("offline verify touched the network"))


def run(d, capsys):
    code = chain.main(["verify", str(d / "records.jsonl"), "--offline", str(d), "--expect-signer", SIGNER, "--expect-run", RUN])
    return code, capsys.readouterr()


def test_the_committed_snapshot_verifies_offline(capsys):
    code, out = run(SNAP, capsys)
    assert code == 0 and "offline snapshot taken" in out.out and "our own Solana validator (not devnet)" in out.out
    lines = out.out.splitlines()[1:]
    assert len(lines) == 152 and all(l.startswith("PASS") for l in lines) and "TDX measurement" in out.out


def tampered(tmp_path, edit):
    d = tmp_path / "snap"
    shutil.copytree(SNAP, d)
    edit(d)
    return d


def is_transfer(i):
    return isinstance(i.get("parsed"), dict) and i["parsed"].get("type") == "transfer"


def payment_tx(d):
    for f in sorted((d / "tx").iterdir()):
        j = json.loads(f.read_text())
        if any(is_transfer(i) for i in j["jsonParsed"]["transaction"]["message"]["instructions"]):
            return f, j
    raise AssertionError("no payment in the snapshot")


def bump_lamports(d):
    f, j = payment_tx(d)
    t = next(i for i in j["jsonParsed"]["transaction"]["message"]["instructions"] if is_transfer(i))
    t["parsed"]["info"]["lamports"] += 1
    f.write_text(json.dumps(j))


def change_memo(d):
    f, j = payment_tx(d)
    m = next(i for i in j["jsonParsed"]["transaction"]["message"]["instructions"] if i.get("program") == "spl-memo")
    m["parsed"] = m["parsed"][:-1] + ("0" if m["parsed"][-1] != "0" else "1")
    f.write_text(json.dumps(j))


def flip_raw_byte(d):
    f, j = payment_tx(d)
    raw = bytearray(base64.b64decode(j["base64"]["transaction"][0]))
    raw[-1] ^= 1
    j["base64"]["transaction"][0] = base64.b64encode(bytes(raw)).decode()
    f.write_text(json.dumps(j))


def flip_account_signer(d):
    f = next((d / "account").iterdir())
    j = json.loads(f.read_text())
    raw = bytearray(base64.b64decode(j["value"]["data"][0]))
    raw[8] ^= 1   # the enrolled key's first byte
    j["value"]["data"][0] = base64.b64encode(bytes(raw)).decode()
    f.write_text(json.dumps(j))


def drop_a_tx(d):
    payment_tx(d)[0].unlink()


@pytest.mark.parametrize("edit", [bump_lamports, change_memo, flip_raw_byte, flip_account_signer, drop_a_tx])
def test_any_edit_to_the_snapshot_fails(tmp_path, capsys, edit):
    code, out = run(tampered(tmp_path, edit), capsys)
    assert code != 0, out.out + out.err
