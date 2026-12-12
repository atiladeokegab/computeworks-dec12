import functools
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("public_ui_pin", Path(__file__).resolve().parent.parent / "scripts" / "public_ui.py")
public_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_ui)


def finish_live_run(tmp_path, monkeypatch, pinned: bool) -> tuple[Path, Path]:
    """A presenter's submitted live run that exits 4 (sneaky caught); returns (replay before, replay after)."""
    (tmp_path / "web" / "traces").mkdir(parents=True)
    pinned_trace = tmp_path / "web" / "traces" / "pinned.json"
    pinned_trace.write_text("{}")
    monkeypatch.setattr(public_ui, "PINNED", pinned)
    monkeypatch.setattr(public_ui, "is_presenter", lambda _: True)
    monkeypatch.setattr(public_ui, "allowed", lambda *_: True)
    monkeypatch.setattr(public_ui, "live_run", lambda submit, cwd: (4, {"runs": []}))
    h = object.__new__(public_ui.PublicHandler)
    h.path, h.client_address, h.headers = "/api/run?scenario=paidmodel&fresh=1&submit=1", ("127.0.0.1", 0), {}
    h.cwd, h.web_dir, h.records_dir, h.trace_file = tmp_path, tmp_path / "web", tmp_path / "records", pinned_trace
    h.server = SimpleNamespace(RequestHandlerClass=functools.partial(public_ui.PublicHandler, trace_file=pinned_trace))
    sent = []
    h._send_json = lambda status, data: sent.append(status)
    h.do_GET()
    assert sent == [public_ui.HTTPStatus.OK]
    assert len(list((tmp_path / "web" / "traces").glob("live-*.json"))) == 1   # the run's trace is written either way
    return pinned_trace, h.server.RequestHandlerClass.keywords["trace_file"]


def test_pinned_replay_survives_a_finished_live_run(tmp_path, monkeypatch):
    before, after = finish_live_run(tmp_path, monkeypatch, pinned=True)
    assert after == before


def test_unpinned_replay_swaps_to_the_live_run(tmp_path, monkeypatch):
    before, after = finish_live_run(tmp_path, monkeypatch, pinned=False)
    assert after != before and after.name.startswith("live-")
