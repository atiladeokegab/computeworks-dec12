#!/usr/bin/env python3
"""Rewrite the box landing page (web/index.html) for GitHub Pages: box-only paths become their Pages copies.

Usage: pages_landing.py <src> <dst> <record> <signer> <run>   (exit 1, nothing written, if a box-only path is left)
       pages_landing.py                                          (self-check)
"""
import re
import sys

BOX = "http://136.71.64.250:8080"   # the live demo: Pages is https and cannot serve /api/run, /rpc or the box's routes


def rewrite(s: str, record: str, signer: str, run: str) -> str:
    for a, b in [
        ('href="/verify.html"', f'href="verify.html?record={record}&amp;signer={signer}&amp;run={run}&amp;rpc={BOX}/rpc"'),
        ('encodeURIComponent("/records/"', 'encodeURIComponent("records/"'),   # Pages has its own copy of records/
        ('"&rpc=/rpc"', f'"&rpc={BOX}/rpc"'),
        ('fetch("/api/run")', 'fetch("api/run.json")'),   # build_site.sh writes the pinned run there
        ('record=/records/', 'record=records/'),   # the verify button's query string
        ('rpc=/rpc', f'rpc={BOX}/rpc'),
    ]:
        s = s.replace(a, b)
    s = re.sub(r'location\.origin\s*\+\s*"/', lambda m: f'"{BOX}/', s)   # the laptop verify command reads the box's records and RPC
    s = s.replace("location.origin", f'"{BOX}"')
    s = re.sub(r"""((?:href|src)=["'])/arena(?=["'])""", r"\1arena.html", s)   # the box's /arena route is arena.html on Pages
    s = re.sub(r"""(["'`])/(?=[\w-]+(?:/[\w-]+)*\.(?:html|svg|png|js|json)\b)""", r"\1", s)   # "/evidence/solana.html -> "evidence/solana.html
    # the film is on Pages only: link it beside the first button, unless the page already links it (no button: the built-in index stays)
    n = "film/" in s or 0
    if not n:
        s, n = re.subn(r'(<a class="btn"[^>]*>[^<]*</a>)', r'\1 <a class="next" href="film/index.html" style="display:inline-block;white-space:nowrap;margin:12px 0 0 16px">Watch the 3-minute film</a>', s, count=1)
    if not n:
        raise ValueError("no button to put the film link beside")
    # a "/path" joined onto a base (LIVE + "/records/") is a full URL, not a root-absolute one
    left = re.findall(r"""(?:href|src|action)=["']/[^"']*|(?<![\w)]\s\+\s)(?<![\w)]\+)["'`]/(?:api|records|rpc|arena)\b[^"'`]*|=/(?:api|records|rpc)\b[^"'&]*""", s)
    if left:
        raise ValueError(f"box-only paths left: {left}")
    return s


if len(sys.argv) == 1:
    page = '<iframe src="/arena"></iframe><a href="/evidence/solana.html">e</a><img src="/architecture.svg"><a class="btn" href="#s1">Go</a><a href="verify.html?record=/records/R.jsonl&amp;rpc=/rpc">v</a><a href="/arena">a</a><a href="/verify.html">v</a><a href="/tx.html">t</a>' \
           '<script>fetch("/api/run");x="/tx.html?run="+r;y=location.origin+"/rpc";z=encodeURIComponent("/records/"+r)+"&rpc=/rpc"</script>'
    out = rewrite(page, "records/R.jsonl", "S", "R")
    assert 'href="arena.html"' in out and 'href="tx.html"' in out and 'fetch("api/run.json")' in out, out
    assert f'y="{BOX}/rpc"' in out and '"records/"' in out and f'"&rpc={BOX}/rpc"' in out and '"tx.html?run="' in out, out
    assert 'src="arena.html"' in out and 'href="evidence/solana.html"' in out and 'src="architecture.svg"' in out, out
    assert f'record=records/R.jsonl&amp;rpc={BOX}/rpc"' in out and 'href="film/index.html"' in out, out
    assert rewrite('<a href="film/">f</a>', "r", "s", "r").count("film/") == 1   # already linked: no second link
    assert rewrite('<a class="btn" href="#s1">Go</a><script>u = LIVE + "/records/" + r</script>', "r", "s", "r").count('"/records/"') == 1   # joined onto a base: kept
    try:
        rewrite('<a class="btn">Go</a><a href="/new-box-route">x</a>', "r", "s", "r")
        raise AssertionError("a new box-only path must fail")
    except ValueError:
        pass
    print("pages_landing self-check ok")
else:
    src, dst, record, signer, run = sys.argv[1:]
    try:
        out = rewrite(open(src).read(), record, signer, run)
    except ValueError as e:
        print(f"WARNING: landing not used: {e}", file=sys.stderr)
        sys.exit(1)
    open(dst, "w").write(out)
