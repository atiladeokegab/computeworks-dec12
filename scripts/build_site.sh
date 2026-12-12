#!/usr/bin/env bash
# Rebuild site/ (GitHub Pages) from the latest arena, deck and verify page on their own branches.
# Usage: scripts/build_site.sh   (run from anywhere inside this repo; then commit site/ and push zeus/pages)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
REMOTE=${REMOTE:-$(git remote | grep -qx github && echo github || echo origin)}  # 'origin' in Actions
git fetch -q "$REMOTE"

# Newest of the remote branch and the local branch (a local branch ahead of the remote wins).
ref() { if git rev-parse -q --verify "$1" >/dev/null && git merge-base --is-ancestor "$REMOTE/$1" "$1"; then echo "$1"; else echo "$REMOTE/$1"; fi; }
# copy <branch> <path in branch> <dest dir>: export a file or directory from a branch without checking it out
copy() { local r; r=$(ref "$1"); mkdir -p "$3"; git archive "$r" "$2" | tar -x -C "$3" --strip-components="$(tr -cd / <<<"$2" | wc -c)"; echo "$1 -> $(git rev-parse --short "$r") $2" >> site/SOURCES.txt; }

rm -rf site && mkdir -p site
: > site/SOURCES.txt
copy zeus/arena web site && cp -a site/web/. site/ && rm -rf site/web   # arena.html with its assets/, scripts and traces/; verify.html is replaced below
rm -f site/demo.html         # needs the local intentlock-ui server
copy hephaestus/docs docs/deck site
copy zeus/verifyjs web/verify.html site   # works over plain http too (pure-JS SHA-256/Ed25519)
copy zeus/explorer web/tx.html site; copy zeus/explorer web/tx-explorer.js site   # reads the box's /rpc; on Pages it says the RPC did not answer
copy zeus/attestview web/attest.html site
# On Pages (https) the arena cannot reach our validator; make its message link to the live box.
sed -i -e 's|On the live box this row|On the <a href=\\"http://136.71.64.250:8080/arena\\">live box</a> this row|' -e 's/\.textContent = NO_RPC/.innerHTML = NO_RPC/g' site/arena.html
grep -q '8080/arena\\">live box' site/arena.html || echo "WARNING: arena's cannot-reach message is not linked to the live box" >&2
copy devin2/chain records site
copy zeus/evidence docs/evidence site
cp docs/paidmodel.html site/   # this branch owns it
rm -f site/deck/SCRIPT.md site/deck/STORY.md   # speaker notes stay in the repo, not on the stage site
touch site/.nojekyll

[ -f site/arena.html ] && ls site/traces/* >/dev/null || { echo "no arena or trace in zeus/arena web/" >&2; exit 1; }
RECORD=$(cd site && ls records/*.jsonl evidence/*-paidmodel-*.jsonl | awk -F/ '{print $NF" "$0}' | sort | tail -1 | cut -d' ' -f2)  # newest run by file name
read -r CLUSTER SIGNER RUN < <(head -1 "site/$RECORD" | python3 -c 'import sys,json; d=json.load(sys.stdin); r=json.loads(d["record_canonical"]); print(((d.get("solana") or {}).get("cluster") or "unknown").replace(" ","_"), d["signer"], r["run_id"])')
CLUSTER=${CLUSTER//_/ }
cat > site/index.html <<EOF
<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PaidModel: pay for the model you asked for, and prove it</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:720px;margin:3rem auto;padding:0 1rem;background:#0b0d12;color:#e8eaf0}a{color:#7ee0a8}li{margin:.6rem 0}code{font-size:14px;color:#9aa3b2}</style>
<h1>PaidModel</h1>
<p>An agent that pays for AI inference per call on Solana devnet, and only pays when it can check it got the model it paid for.</p>
<ul>
<li><a href="arena.html">Arena</a>: plays a real recorded, signed run.</li>
<li><a href="http://136.71.64.250:8080/arena"><b>Live demo</b></a>: the arena running against our harness, and <a href="http://136.71.64.250:8080/verify.html?record=/records/20261212T142132Z-paidmodel-c3c9b3.jsonl&amp;signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&amp;run=20261212T142132Z-paidmodel-c3c9b3&amp;rpc=http://136.71.64.250:8080/rpc">verify its run there</a>, on-chain checks included (live until 18:30 today; own Solana validator, not devnet).</li>
<li><a href="http://136.71.64.250:8080/tx.html">Transactions</a> and <a href="http://136.71.64.250:8080/attest.html">attestation lookup</a> on the live box, read from our validator (live until 18:30 today). Copies here (<a href="tx.html">transactions</a>, <a href="attest.html">attestation</a>) cannot reach the validator from https.</li>
<li><a href="deck/index.html">Deck</a> · <a href="paidmodel.html">Slides</a></li>
<li><a href="evidence/solana.html">Solana evidence</a>: every decision of the signed run, with its transaction and memo ($CLUSTER).</li>
<li><a href="verify.html?record=$RECORD&amp;signer=$SIGNER&amp;run=$RUN">Verify a real signed run</a> (<code>$RECORD</code>): your browser checks each decision's SHA-256, its ed25519 signature and the hash chain. Its transactions went to: <b>$CLUSTER</b>, so the public page cannot see them (on-chain rows show "not found"). Or <a href="verify.html">paste your own record</a>.</li>
<li><a href="https://github.com/atiladeokegab/computeworks-dec12">Source on GitHub</a></li>
</ul>
<p><small>Built from: <a href="SOURCES.txt">SOURCES.txt</a></small></p>
</html>
EOF

# Secret scan: refuse to publish keys, .env files or keypair JSON (public wallet addresses are fine).
bad=$(find site -iname '.env*' -o -iname '*keypair*' -o -iname 'id.json' -o -iname '*.pem' -o -iname '*.key')
pat='-----BEGIN [A-Z ]*PRIVATE KEY|\bsd_[A-Za-z0-9]{8,}|sk-ant-|\bsk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|\[ *([0-9]{1,3}, *){63}[0-9]{1,3} *\]|(secret_?key|private_?key)["'\'']? *[:=] *["'\''[]'   # a key name followed by a literal value, not tweetnacl's {secretKey:n}
hits=$(grep -rniEo -e "$pat" site | grep -vE ':\[106, *9, *230, *103, *243, *188, *201, *8,'; rc=${PIPESTATUS[0]}; [ $rc -le 1 ] || echo "grep error $rc")   # 106,9,230,103,... is the public SHA-512 IV in verify.html's inlined tweetnacl
if [ -n "$bad$hits" ]; then echo "SECRET SCAN FAILED:" >&2; echo "$bad" >&2; echo "$hits" >&2; exit 2; fi
echo "secret scan clean"; cat site/SOURCES.txt
