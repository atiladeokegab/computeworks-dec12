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


def test_offline_refuses_a_url_before_any_fetch(monkeypatch, capsys):
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("offline verify fetched a URL"))
    code = chain.main(["verify", "https://example.invalid/r.jsonl", "--offline", str(SNAP), "--expect-signer", SIGNER,
                       "--expect-run", RUN])
    assert code == 2 and "not a URL" in capsys.readouterr().err


def test_verify_reads_the_signed_bytes_not_the_parsed_labels():
    from intentlock.offline import offline_call
    call = offline_call(SNAP)
    for f in (SNAP / "tx").iterdir():
        got = call("getTransaction", [f.stem, {}])
        stored = json.loads(f.read_text())["jsonParsed"]
        assert got["meta"] == stored["meta"] and got["transaction"]["signatures"][0] == f.stem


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


def relabel_transfer_as_memo(d):   # a parsed label that lies about a signed System transfer
    f, j = payment_tx(d)
    ixs = j["jsonParsed"]["transaction"]["message"]["instructions"]
    t = next(i for i in ixs if is_transfer(i))
    memo = next(i for i in ixs if i.get("program") == "spl-memo")
    t.update(program="spl-memo", parsed=memo["parsed"])
    f.write_text(json.dumps(j))


def swap_in_another_tx(d):   # the record names tx A; the file for A holds a different (genuine) transaction B
    recs = [json.loads(l) for l in (d / "records.jsonl").read_text().splitlines()]
    a, b = recs[0]["solana"]["tx"], recs[1]["solana"]["tx"]
    (d / "tx" / f"{a}.json").write_text((d / "tx" / f"{b}.json").read_text())


def rename_a_tx(d):   # the record's solana.tx is outside the signed record: point it at a file named for another id
    lines = (d / "records.jsonl").read_text().splitlines()
    r = json.loads(lines[0])
    fake = "1" * 88
    (d / "tx" / f"{fake}.json").write_text((d / "tx" / f"{r['solana']['tx']}.json").read_text())
    r["solana"]["tx"] = fake
    (d / "records.jsonl").write_text("\n".join([json.dumps(r)] + lines[1:]) + "\n")


@pytest.mark.parametrize("edit", [bump_lamports, change_memo, flip_raw_byte, flip_account_signer, drop_a_tx,
                                  relabel_transfer_as_memo, swap_in_another_tx, rename_a_tx])
def test_any_edit_to_the_snapshot_fails(tmp_path, capsys, edit):
    code, out = run(tampered(tmp_path, edit), capsys)
    assert code != 0, out.out + out.err
