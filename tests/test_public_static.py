"""public_ui serves the landing's /img/*.png stills and its walkthrough pages, and nothing else from those paths."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("public_ui_static", Path(__file__).resolve().parent.parent / "scripts" / "public_ui.py")
public_ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_ui)


def static(tmp_path, path):
    (tmp_path / "img").mkdir(exist_ok=True)
    (tmp_path / "img" / "paid.png").write_bytes(b"\x89PNG")
    (tmp_path / "img" / "x.js").write_text("alert(1)")
    (tmp_path / "index.html").write_text("<p>")
    h = object.__new__(public_ui.PublicHandler)
    h.web_dir = tmp_path
    f = h._static(path)
    return f if f and f.is_file() else None


def test_img_serves_png_from_web_img_only(tmp_path):
    assert static(tmp_path, "/img/paid.png") == (tmp_path / "img" / "paid.png").resolve()
    assert public_ui.CTYPE[".png"] == "image/png"
    for bad in ("/img/x.js", "/img/../index.html", "/img/%2e%2e/index.html", "/img/missing.png"):
        assert static(tmp_path, bad) is None, bad


def test_walkthrough_pages_are_routed():
    assert public_ui.STATIC["/walk-shots.js"] == "walk-shots.js"
    assert public_ui.STATIC["/walk-shots-chain.js"] == "walk-shots-chain.js"
    assert public_ui.STATIC["/architecture.html"] == "architecture.html"
    assert public_ui.STATIC["/evidence/paygate.html"] == "evidence/paygate.html"
