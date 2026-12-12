#!/usr/bin/env bash
# Rebuild site/ (GitHub Pages) from the arena, deck, verify, explorer and evidence at their pinned reviewed commits.
# Usage: scripts/build_site.sh   (run from anywhere inside this repo; then commit site/ and push zeus/pages)
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
REMOTE=${REMOTE:-$(git remote | grep -qx github && echo github || echo origin)}  # 'origin' in Actions
git fetch -q "$REMOTE"

# Every source is pinned to a reviewed commit that is on main (lead's rule, 12 Dec 15:01Z): never a branch tip.
# Change a pin only when the lead names the new reviewed commit.
declare -A PIN=(
  [zeus/arena]=a89018fcce1c549623467d0f64e59e4626956b82   # main (round 27): autoplay, chip-wrap CSS ef76c46
  [zeus/town3d]=4d59f3b11fbbb36f6646860779a8eaec573548d5
  [zeus/deck]=73f642214a7dfba748e991e978d87b80a098262b   # main, with deck v12 7aab42f
  [deck-v2]=f50b030971ea446665acb3d08fea3baf60993eb1   # docs/deck-v2 f50b030 (round 31: slides 2, 4, 8, 11, 12/13, polish)
  [zeus/verifyjs]=99ce5d37ac80aef492aa66994dfe34d4f6aade15
  [zeus/explorer]=67caece2cfa12599707b9d5e1bfae2fafbeb7423
  [zeus/attestview]=2382b5fe7c6e5d661af41eb1d6413312bcd72ea2
  [devin2/chain]=6611e0ca9fd5e46564206c6d1ca4a5da12c7592f
  [zeus/evidence]=a89018fcce1c549623467d0f64e59e4626956b82   # main (round 27): paygate.html, devnet section
  [main]=73f642214a7dfba748e991e978d87b80a098262b   # web/architecture.html + .svg (the landing links them)
  [zeus/landing]=171040f0e4e42bf51fa2b1739f50ef14e1d16625   # main (round 24): landing 6a2d888; empty: the built-in index below
)
# copy <branch> <path in it> <dest dir>: export a file or directory from the branch's pinned commit without checking it out
copy() { local r=${PIN[$1]}; git merge-base --is-ancestor "$r" "$REMOTE/main" || echo "WARNING: pin $1 ${r:0:7} is not on $REMOTE/main" >&2
  mkdir -p "$3"; git archive "$r" "$2" | tar -x -C "$3" --strip-components="$(tr -cd / <<<"$2" | wc -c)"; echo "$1 -> ${r:0:7} $2" >> site/SOURCES.txt; }

rm -rf site && mkdir -p site
: > site/SOURCES.txt
copy zeus/arena web site && cp -a site/web/. site/ && rm -rf site/web   # arena.html with its assets/, scripts and traces/; verify.html is replaced below
copy zeus/town3d web/town3d.html site; copy zeus/town3d web/town3d site   # uses the arena's village-records.js
rm -f site/demo.html         # needs the local intentlock-ui server
copy zeus/deck docs/deck site
copy deck-v2 docs/deck-v2 site
copy zeus/verifyjs web/verify.html site   # works over plain http too (pure-JS SHA-256/Ed25519)
sed -i 's|<a href="http://136.71.64.250:8080/">PaidModel home</a>|<a href="index.html">PaidModel home</a>|' site/verify.html   # on Pages, home is the Pages index
grep -q '<a href="index.html">PaidModel home' site/verify.html || echo "WARNING: verify home link not rewritten" >&2
copy zeus/explorer web/tx.html site; copy zeus/explorer web/tx-explorer.js site   # reads the box's /rpc; on Pages it says the RPC did not answer
copy zeus/attestview web/attest.html site
# On Pages (https) the arena cannot reach our validator; make its message link to the live box.
sed -i -e 's|On the live box this row|On the <a href=\\"http://136.71.64.250:8080/arena\\">live box</a> this row|' -e 's/\.textContent = NO_RPC/.innerHTML = NO_RPC/g' site/arena.html
sed -i 's|<a class="brand" href="http://136.71.64.250:8080/"|<a class="brand" href="index.html"|' site/arena.html   # on Pages the brand goes back to the Pages index
grep -q 'href="index.html"' site/arena.html || echo "WARNING: arena has no link back to the index" >&2
sed -i 's|if (!Q.get("trace")) try { const rq = await fetch("/api/run"|if (!Q.get("trace") \&\& location.origin === BOX) try { const rq = await fetch("/api/run"|' site/arena.html   # Pages has no /api/run: skip the request (a console 404) and show the committed trace
grep -q 'location.origin === BOX) try { const rq = await fetch("/api/run"' site/arena.html || echo "WARNING: arena still asks Pages for /api/run" >&2
sed -i 's|async function rpc(method, params) { const r = await fetch(RPC,|async function rpc(method, params) { if (RPC === "/rpc" \&\& location.origin !== BOX) throw new Error("no validator here"); const r = await fetch(RPC,|' site/arena.html   # Pages has no /rpc: say NO_RPC without a failed POST
grep -q 'throw new Error("no validator here")' site/arena.html || echo "WARNING: arena still POSTs /rpc on Pages" >&2
grep -q '8080/arena\\">live box' site/arena.html || echo "WARNING: arena's cannot-reach message is not linked to the live box" >&2
copy devin2/chain records site
copy zeus/evidence docs/evidence site
copy main web/architecture.html site; copy main web/architecture.svg site
cp docs/paidmodel.html site/   # this branch owns it
cp -a docs/film site/   # the demo film page and MP4 (this branch owns them)
# evidence page: scroll its wide tables inside themselves on phones, and link back home
sed -i -e '0,/<\/style>/s|</style>|@media(max-width:700px){body{margin:1em;overflow-wrap:anywhere}table{display:block;overflow-x:auto}td,th{overflow-wrap:normal;min-width:4em}}</style>|' -e '0,/<h1/s|<h1|<p><a href="../index.html">PaidModel home</a></p><h1|' site/evidence/solana.html
grep -q 'PaidModel home' site/evidence/solana.html || echo "WARNING: evidence page has no home link" >&2
for d in deck deck-v2; do
  rm -f site/$d/SCRIPT.md site/$d/STORY.md
  sed -i '0,/<body>/s|<body>|<body><a id="pm-home" href="../index.html" style="position:fixed;left:10px;bottom:10px;z-index:99;font:13px system-ui,sans-serif;color:#7ee0a8;background:rgba(11,13,18,.7);padding:4px 8px;border-radius:6px">PaidModel home</a><script>if(new URLSearchParams(location.search).has("still"))document.getElementById("pm-home").remove()</script>|' site/$d/index.html
  grep -q 'PaidModel home' site/$d/index.html || echo "WARNING: $d has no home link" >&2   # speaker notes stay in the repo, not on the stage site
done
touch site/.nojekyll
# No favicon request (it 404s on github.io): an empty icon on every page that has none
for f in $(find site -name '*.html'); do grep -q 'rel="icon"' "$f" || sed -i '0,/<title>/s|<title>|<link rel="icon" href="data:,"><title>|' "$f"; done

[ -f site/arena.html ] && ls site/traces/* >/dev/null || { echo "no arena or trace in zeus/arena web/" >&2; exit 1; }
RECORD=$(cd site && ls records/*.jsonl evidence/*-paidmodel-*.jsonl | awk -F/ '{print $NF" "$0}' | sort | tail -1 | cut -d' ' -f2)  # newest run by file name
read -r CLUSTER SIGNER RUN < <(head -1 "site/$RECORD" | python3 -c 'import sys,json; d=json.load(sys.stdin); r=json.loads(d["record_canonical"]); print(((d.get("solana") or {}).get("cluster") or "unknown").replace(" ","_"), d["signer"], r["run_id"])')
CLUSTER=${CLUSTER//_/ }
cat > site/index.html <<EOF
<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,"><title>PaidModel: pay for the model you asked for, and prove it</title>
<style>body{font:18px/1.5 system-ui,sans-serif;max-width:760px;margin:3rem auto;padding:0 1rem;background:#0b0d12;color:#e8eaf0}a{color:#7ee0a8}li{margin:.6rem 0}h2{font-size:1.1rem;margin:2rem 0 .4rem;color:#9aa3b2;text-transform:uppercase;letter-spacing:.04em}code{font-size:14px;color:#9aa3b2;word-break:break-all}</style>
<h1>PaidModel</h1>
<p>Ada's support agent buys Qwen3-1.7B answers per call from GPU nodes on Solana. Any node can claim any model, and a poisoned ticket can tell her agent to pay someone else. With PaidModel her agent pays only for the model it was sold, only to the payees her own task approved, and every decision is signed and pinned on chain. Problem, users and how it runs in production: <a href="https://github.com/atiladeokegab/computeworks-dec12#readme">README</a>.</p>
<h2>Try it</h2>
<ul>
<li><a href="film/index.html"><b>Watch the 3-minute demo film</b></a>: plays in your browser.</li>
<li><a href="http://136.71.64.250:8080/"><b>Start here: the live demo box</b></a>: the judges' landing page, with the village, transactions, attestation and verify (live until 18:30 today; own Solana validator, not devnet).</li>
<li><a href="http://136.71.64.250:8080/arena">Live village</a>: the village arena running against our harness. The real model is paid; the fakes and the poisoned payee get 0 SOL (live until 18:30 today; own Solana validator, not devnet).</li>
<li><a href="town3d.html">3D town</a>: the same village in 3D, playing the recorded run.</li>
<li><a href="arena.html">Arena replay</a>: the same village playing a real recorded, signed run, always online.</li>
</ul>
<h2>Attestation on the official devnet programs</h2>
<ul>
<li>Verifier <code>EKfH…ZZZh</code>: <a href="https://explorer.solana.com/tx/51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr?cluster=devnet">issue_tdx_challenge</a>, signed and paid by our sealed key <code>4DoTEm…</code>: succeeded.</li>
<li>Reference consumer <code>A5cS…cUZZ</code>: <a href="https://explorer.solana.com/tx/DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe?cluster=devnet">execute_session_action</a>: refused our key, fail-closed, because the verifier has no Intel TDX policy on devnet yet, so no key can be attested there today.</li>
<li><a href="http://136.71.64.250:8080/attest.html">Attestation lookup</a> on the live box: reads the AttestedSignerAccount, the model passport transaction, a payment checked against the account, and this devnet route (<a href="attest.html">copy here</a> cannot reach our validator from https).</li>
</ul>
<h2>See the transactions</h2>
<ul>
<li><a href="http://136.71.64.250:8080/tx.html">Transaction explorer</a> for our own validator (explorer.solana.com cannot reach it), live until 18:30 today.</li>
<li><a href="evidence/solana.html">Solana evidence</a>: every decision of the signed run, with its transaction and memo ($CLUSTER).</li>
</ul>
<h2>Verify it yourself</h2>
<ul>
<li><a href="http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&amp;signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&amp;run=20261212T140608Z-paidmodel-704707&amp;rpc=http://136.71.64.250:8080/rpc">Verify the live run</a>, on-chain checks included (live until 18:30 today).</li>
<li><a href="verify.html?record=$RECORD&amp;signer=$SIGNER&amp;run=$RUN&amp;rpc=http://136.71.64.250:8080/rpc">Verify a signed run here</a> (<code>$RECORD</code>): your browser checks each decision's SHA-256, its ed25519 signature and the hash chain; its transactions went to $CLUSTER, so the on-chain checks run on the live demo. Or <a href="verify.html?rpc=http://136.71.64.250:8080/rpc">paste your own record</a>.</li>
</ul>
<h2>More</h2>
<ul>
<li><a href="https://github.com/atiladeokegab/computeworks-dec12/blob/main/SECURITY.md">Security: threat model</a>, what each defence proves and what is not defended yet.</li>
<li><a href="deck/index.html">Deck</a> · <a href="paidmodel.html">Slides</a> · <a href="https://github.com/atiladeokegab/computeworks-dec12">Source on GitHub</a></li>
</ul>
<p><small>Built from: <a href="SOURCES.txt">SOURCES.txt</a></small></p>
</html>
EOF

# The landing page from a pinned source, rewritten for Pages; the index above stays if it is unpinned or keeps a box-only path.
if [ -n "${PIN[zeus/landing]}" ]; then
  copy zeus/landing web/index.html site/.landing
  git cat-file -e "${PIN[zeus/landing]}:web/img" 2>/dev/null && copy zeus/landing web/img site   # the walkthrough's pictures (img/*.png), if any
  for js in $(grep -oE 'src="[A-Za-z0-9_-]+\.js"' site/.landing/index.html | cut -d'"' -f2 | sort -u); do copy zeus/landing "web/$js" site; done   # its scripts (walk-shots*.js: the stills as data URIs)
  printf '{"runs":[{"defence":true,"records":{"run_id":"%s","signer":"%s"}}]}\n' "$RUN" "$SIGNER" > site/.landing/run.json
  if python3 scripts/pages_landing.py site/.landing/index.html site/.landing/out.html "$RECORD" "$SIGNER" "$RUN"; then
    mv site/.landing/out.html site/index.html && mkdir -p site/api && mv site/.landing/run.json site/api/run.json
  else echo "  (landing fell back to the built-in index)" >> site/SOURCES.txt; fi
  rm -rf site/.landing
fi

# Secret scan: refuse to publish keys, .env files or keypair JSON (public wallet addresses are fine).
bad=$(find site -iname '.env*' -o -iname '*keypair*' -o -iname 'id.json' -o -iname '*.pem' -o -iname '*.key')
pat='-----BEGIN [A-Z ]*PRIVATE KEY|\bsd_[A-Za-z0-9]{8,}|sk-ant-|\bsk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}|\[ *([0-9]{1,3}, *){63}[0-9]{1,3} *\]'   # tokens: case-sensitive, so base64 images (walk-shots.js) do not match AKIA
names='(secret_?key|private_?key)["'\'']? *[:=] *["'\''[]'   # a key name followed by a literal value, not tweetnacl's {secretKey:n}
raw=$(grep -rnEo --exclude='*.mp4' -e "$pat" site; r1=$?; grep -rniEo --exclude='*.mp4' -e "$names" site; r2=$?; { [ $r1 -le 1 ] && [ $r2 -le 1 ]; } || echo "grep error $r1 $r2")
hits=$(grep -vE ':\[106, *9, *230, *103, *243, *188, *201, *8,' <<<"$raw" || true)   # 106,9,230,103,... is the public SHA-512 IV in verify.html's inlined tweetnacl
if [ -n "$bad$hits" ]; then echo "SECRET SCAN FAILED:" >&2; echo "$bad" >&2; echo "$hits" >&2; exit 2; fi
echo "secret scan clean"; cat site/SOURCES.txt
