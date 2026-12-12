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
        ('href="/arena"', 'href="arena.html"'),
        ('href="/verify.html"', f'href="verify.html?record={record}&amp;signer={signer}&amp;run={run}&amp;rpc={BOX}/rpc"'),
        ('encodeURIComponent("/records/"', 'encodeURIComponent("records/"'),   # Pages has its own copy of records/
        ('"&rpc=/rpc"', f'"&rpc={BOX}/rpc"'),
        ('fetch("/api/run")', 'fetch("api/run.json")'),   # build_site.sh writes the pinned run there
    ]:
        s = s.replace(a, b)
    s = re.sub(r'location\.origin\s*\+\s*"/', lambda m: f'"{BOX}/', s)   # the laptop verify command reads the box's records and RPC
    s = s.replace("location.origin", f'"{BOX}"')
    s = re.sub(r"""(["'`])/(?=[A-Za-z0-9_-]+\.html)""", r"\1", s)   # "/tx.html -> "tx.html
    # a "/path" joined onto a base (LIVE + "/records/") is a full URL, not a root-absolute one
    left = re.findall(r"""(?:href|src|action)=["']/[^"']*|(?<![\w)]\s\+\s)(?<![\w)]\+)["'`]/(?:api|records|rpc|arena)\b[^"'`]*""", s)
    if left:
        raise ValueError(f"box-only paths left: {left}")
    return s


if len(sys.argv) == 1:
    page = '<a href="/arena">a</a><a href="/verify.html">v</a><a href="/tx.html">t</a>' \
           '<script>fetch("/api/run");x="/tx.html?run="+r;y=location.origin+"/rpc";z=encodeURIComponent("/records/"+r)+"&rpc=/rpc"</script>'
    out = rewrite(page, "records/R.jsonl", "S", "R")
    assert 'href="arena.html"' in out and 'href="tx.html"' in out and 'fetch("api/run.json")' in out, out
    assert f'y="{BOX}/rpc"' in out and '"records/"' in out and f'"&rpc={BOX}/rpc"' in out and '"tx.html?run="' in out, out
    assert rewrite('<script>u = LIVE + "/records/" + r</script>', "r", "s", "r").count('"/records/"') == 1   # joined onto a base: kept
    try:
        rewrite('<a href="/new-box-route">x</a>', "r", "s", "r")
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
