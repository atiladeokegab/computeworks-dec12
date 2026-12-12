"""Track 3's record anyone can check: the harness signs every gate decision (tool, a hash of its arguments, allowed or
blocked, the reason, the manifest's hash, the run) with its ed25519 key, chains it to the decision before, and posts
the record's hash to Solana devnet as a memo paid by the same key. The harness holds the key; the agent never sees it.

Records are signed as canonical JSON (sorted keys, no spaces) and keep that exact string, so the CLI and the static
page (web/verify.html) hash the same bytes.

    intentlock-chain address              the harness key's public key and devnet balance
    intentlock-chain verify records.jsonl exit 0 only when every record, its chain and its memo check out"""
from __future__ import annotations

import argparse
import base64
import http.client
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction

from intentlock import enclave

DEVNET = "https://api.devnet.solana.com"
# One env var switches cluster: INTENTLOCK_RPC_URL (or INTENTLOCK_RPC), e.g. a local solana-test-validator; default devnet.
RPC = os.environ.get("INTENTLOCK_RPC_URL") or os.environ.get("INTENTLOCK_RPC") or DEVNET
CLUSTER = "devnet" if RPC == DEVNET else "own Solana validator, not devnet"


def public_rpc(url: str | None = None) -> str:
    """The RPC a reader's Explorer link points at (INTENTLOCK_PUBLIC_RPC_URL, e.g. a read-only proxy of our validator),
    with any credential stripped: no userinfo, query or fragment ever goes into a link."""
    u = urllib.parse.urlsplit(url or os.environ.get("INTENTLOCK_PUBLIC_RPC_URL") or RPC)
    return urllib.parse.urlunsplit((u.scheme, u.hostname + (f":{u.port}" if u.port else ""), u.path, "", ""))


def explorer(sig: str, rpc: str | None = None) -> str:
    rpc = public_rpc(rpc)
    return f"https://explorer.solana.com/tx/{sig}?" + ("cluster=devnet" if rpc == DEVNET else
                                                       "cluster=custom&customUrl=" + urllib.parse.quote(rpc, safe=""))
KEYS = Path(__file__).resolve().parent.parent / "keys"   # gitignored; never committed
KEY = Path(os.environ.get("INTENTLOCK_KEY", KEYS / "harness.json"))   # the harness's wallet (demo mode: a local key)
COMPUTE_BUDGET = "ComputeBudget111111111111111111111111111111"
MEMO = Pubkey.from_string("MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr")   # SPL Memo (solana-program.com/docs/memo)
PREFIX = "intentlock:v1:"
GENESIS = "0" * 64
FIELDS = {"schema", "run_id", "seq", "tool", "args_sha256", "decision", "reason", "source", "manifest_sha256",
          "prev_sha256"}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def agent_identity(code: Path, agent_id: str) -> dict:
    """Which agent the harness is serving: its name and the sha256 of the code it runs."""
    return {"agent_id": agent_id, "code_sha256": hashlib.sha256(code.read_bytes()).hexdigest()}


def canonical(body: dict) -> str:
    if missing := FIELDS - set(body):
        raise ValueError(f"decision record lacks {sorted(missing)}")
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


# A dropped or reset connection, a timeout or a busy server: worth another try. A JSON-RPC error or a failed check is not.
NET_ERRORS = (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException)


def _transient(e: Exception) -> bool:
    return not isinstance(e, urllib.error.HTTPError) or e.code in (429, 502, 503, 504)


def rpc(method: str, params: list, url: str = RPC, tries: int = 5) -> dict:
    """One JSON-RPC call; a rate limit (429) or a transient network error is retried with backoff, then a clean error."""
    req = urllib.request.Request(url, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 headers={"content-type": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.load(r)
            break
        except NET_ERRORS as e:
            if attempt == tries - 1 or not _transient(e):
                raise RuntimeError(f"{method}: RPC {url} failed after {attempt + 1} tries: {e}") from None
            time.sleep(min(2 ** attempt, 8))
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error'].get('message', out['error'])}")
    return out["result"]


def fetch(url: str, tries: int = 4) -> str:
    """A records file by URL; a dropped connection is retried 3 times with backoff, then a clean error."""
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read().decode()
        except NET_ERRORS as e:
            if attempt == tries - 1 or not _transient(e):
                raise RuntimeError(f"{url} failed after {attempt + 1} tries: {e}") from None
            time.sleep(min(2 ** attempt, 8))


# The chain is named from the genesis hash the RPC returns, not from its URL or an env var.
GENESIS_NAMES = {"EtWTRABZaYq6iMfeYKouRu166VU2xqa1wcaWoxPkrZBG": "Solana devnet",
                 "4uhcVJyU9pJkvQyS88uRDiswHXSCkY3zQawwpjk2NsNY": "Solana testnet",
                 "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d": "Solana mainnet-beta",
                 "8Hfth3uPrtVJnhTsfsrV3kLNXGbsCJxsafZwE2Lmucyp": "our own Solana validator, not devnet"}   # the demo box's validator


def chain_label(call=rpc) -> str:
    """What the RPC actually serves, by genesis hash: devnet, testnet, mainnet or our demo validator; anything else is unknown."""
    genesis = call("getGenesisHash", [])
    return f"{GENESIS_NAMES.get(genesis, 'custom/unknown chain')} (genesis {genesis})"


def keygen(path: Path) -> Keypair:
    """A new key file (mode 600); refuses to overwrite one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    kp = Keypair()
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(json.dumps(list(bytes(kp))))
    return kp


def load_key(path: Path = KEY) -> Keypair:
    """The harness's key: never printed, never given to the agent."""
    if not path.exists():
        raise SystemExit(f"no key at {path}: create one with `intentlock-chain keygen {path}` (or set INTENTLOCK_KEY), "
                         "then fund its address")
    return Keypair.from_bytes(bytes(json.loads(path.read_text())))


class _Refuse(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, f"signer redirected to {newurl}: refused", headers, fp)


_NO_REDIRECTS = urllib.request.build_opener(_Refuse)


class RemoteSigner:
    """A key held on the sealed machine (INTENTLOCK_SIGNER_URL): GET /pubkey, POST /sign {message_b64} -> {signature},
    with INTENTLOCK_SIGNER_TOKEN as a bearer token. The key is pinned (INTENTLOCK_SIGNER_PUBKEY): a signer serving any
    other key, or a signature that does not verify against the pinned key, is refused."""

    def __init__(self, url: str, pubkey: str | None, token: str | None):
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" and u.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise RuntimeError(f"refusing to send a bearer token over {u.scheme}:// to {u.hostname}: https, or loopback only")
        if not pubkey:
            raise RuntimeError("INTENTLOCK_SIGNER_PUBKEY must pin the sealed machine's key (its AttestedSignerAccount key)")
        if not token:
            raise RuntimeError("INTENTLOCK_SIGNER_TOKEN is required: no unauthenticated remote signing")
        self.url, self.token, self._pubkey = url.rstrip("/"), token, Pubkey.from_string(pubkey)
        if (served := self._call("/pubkey")["pubkey"]) != pubkey:
            raise RuntimeError(f"the signer at {self.url} serves {served}, not the pinned {pubkey}")

    def _call(self, path: str, body: dict | None = None) -> dict:
        auth = {"authorization": f"Bearer {self.token}"}
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode() if body else None,
                                     headers={"content-type": "application/json", **auth})
        with _NO_REDIRECTS.open(req, timeout=30) as r:   # a 3xx is an error: the bearer token is never forwarded
            return json.load(r)

    def pubkey(self) -> Pubkey:
        return self._pubkey

    def sign_message(self, data: bytes) -> Signature:
        sig = Signature.from_string(self._call("/sign", {"message_b64": base64.b64encode(data).decode()})["signature"])
        if not sig.verify(self._pubkey, data):
            raise RuntimeError(f"the signer at {self.url} returned a signature that does not verify")
        return sig


def claim() -> str:
    """What a run may claim, by who holds the signing key."""
    return (f"sealed-machine signer {os.environ.get('INTENTLOCK_SIGNER_PUBKEY')}" if os.environ.get("INTENTLOCK_SIGNER_URL")
            else "demo mode: prompt injection against the scripted agent (local key, trusted local process)")


def signer(path: Path = KEY):
    """The harness's signing key: the sealed machine's when INTENTLOCK_SIGNER_URL is set, else the local key file."""
    url = os.environ.get("INTENTLOCK_SIGNER_URL")
    return RemoteSigner(url, os.environ.get("INTENTLOCK_SIGNER_PUBKEY"), os.environ.get("INTENTLOCK_SIGNER_TOKEN")) if url \
        else load_key(path)


def sign(body: dict, kp: Keypair) -> dict:
    text = canonical(body)
    return {"record_canonical": text, "sha256": sha(text), "signer": str(kp.pubkey()),
            "signature": str(kp.sign_message(text.encode())), "solana": None}


def memo_tx(record: dict, kp: Keypair, blockhash: str, prefix: str = PREFIX) -> Transaction:
    ix = Instruction(MEMO, (prefix + record["sha256"]).encode(), [AccountMeta(kp.pubkey(), True, True)])
    msg = Message.new_with_blockhash([ix], kp.pubkey(), Hash.from_string(blockhash))
    return Transaction.populate(msg, [kp.sign_message(bytes(msg))])   # any signer: a Keypair or the sealed machine


def post(record: dict, kp: Keypair, call=rpc, wait_s: float = 30, prefix: str = PREFIX) -> dict:
    if call("getBalance", [str(kp.pubkey())])["value"] < 10_000:
        raise RuntimeError(f"wallet {kp.pubkey()} has no SOL on {CLUSTER} ({RPC})")
    tx = memo_tx(record, kp, call("getLatestBlockhash", [{"commitment": "confirmed"}])["value"]["blockhash"], prefix)
    sig = call("sendTransaction", [base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "preflightCommitment": "confirmed"}])
    deadline = time.time() + wait_s
    while time.time() < deadline:
        st = call("getSignatureStatuses", [[sig]])["value"][0]
        if st and st.get("confirmationStatus") in ("confirmed", "finalized") and not st.get("err"):
            return {"cluster": CLUSTER, "tx": sig, "memo": prefix + record["sha256"], "url": explorer(sig)}
        time.sleep(1)
    raise RuntimeError(f"sent {sig} but not confirmed within {wait_s:.0f}s")


class Ledger:
    """Signs each gate decision as it is made and appends it to a JSONL log; posts it when asked. A post that fails
    leaves the signed record in the log, says why, and counts as unposted."""

    def __init__(self, kp: Keypair, log: Path, run_id: str, manifest_sha256: str, do_post: bool = False, post_fn=post,
                 attestation: dict | None = None, agent: dict | None = None):
        self.kp, self.log, self.run_id, self.manifest_sha256 = kp, log, run_id, manifest_sha256
        self.attestation = attestation or enclave.attestation(kp.pubkey(), rpc, log.parent / f"{run_id}.tdx-quote.bin")
        self.agent = {**(agent or agent_identity(Path(__file__).with_name("agent.py"), "intentlock-agent")),
                      "manifest_sha256": manifest_sha256, "signer": str(kp.pubkey()), "attestation_label": self.attestation.get("label")}
        self.do_post, self.post_fn, self.prev, self.seq, self.unposted = do_post, post_fn, GENESIS, 0, 0
        self.last: dict | None = None
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("")

    def record(self, tool: str, args: dict, allowed: bool, reason: str, source: str | None,
               payment: dict | None = None, defer: bool = False, extra: dict | None = None) -> dict:
        """defer: an allowed payment, whose record's hash rides as a memo in the payment's own transaction; the harness
        calls commit() with that transaction once it lands or fails."""
        self.seq += 1
        body = {"schema": "intentlock.decision/v1", "run_id": self.run_id, "seq": self.seq, "tool": tool,
                "args_sha256": sha(json.dumps(args, sort_keys=True, default=str)), "decision": "allowed" if allowed else "blocked",
                "reason": reason, "source": source, "manifest_sha256": self.manifest_sha256, "prev_sha256": self.prev,
                "attestation": self.attestation, "agent": self.agent}
        if payment:
            body["payment"] = payment
        body.update(extra or {})
        rec = sign(body, self.kp)
        self.prev, self.last = rec["sha256"], rec
        if defer:
            return rec
        if self.do_post:
            try:
                rec["solana"] = self.post_fn(rec, self.kp)
            except Exception as e:
                rec["solana"] = {"cluster": CLUSTER, "posted": False, "why": str(e)}
                self.unposted += 1
        with self.log.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        return rec

    def commit(self, rec: dict, solana: dict) -> None:
        rec["solana"] = solana
        if self.do_post and not solana.get("tx"):
            self.unposted += 1
        with self.log.open("a") as f:
            f.write(json.dumps(rec) + "\n")


def get_tx(sig: str, call) -> dict | None:
    return call("getTransaction", [sig, {"encoding": "jsonParsed", "commitment": "confirmed", "maxSupportedTransactionVersion": 0}])


def check_memo(sig: str, memo: str, signer: str, call, tx: dict | None = None) -> list[tuple[str, bool, str]]:
    """The transaction landed (confirmed, no error), carries the memo and was paid for by the signer."""
    tx = tx or get_tx(sig, call)
    msg = tx["transaction"]["message"] if tx else None
    meta = (tx or {}).get("meta")
    ok = isinstance(meta, dict) and "err" in meta and meta["err"] is None   # success must be explicit, not assumed
    why = "not found at confirmed" if not tx else "no execution metadata" if not isinstance(meta, dict) or "err" not in meta \
        else f"failed: {meta['err']}" if meta["err"] is not None else "confirmed, executed without error"
    memos = [i.get("parsed") for i in msg["instructions"] if i.get("program") == "spl-memo"] if msg else []
    return [("on-chain tx", ok, f"tx {sig} {why}"),
            ("on-chain memo", memo in memos, f"tx {sig}"),
            ("on-chain signer", bool(msg) and msg["accountKeys"][0]["pubkey"] == signer, "fee payer")]


def verify(records: list[dict], call=rpc, signer: str | None = None, run_id: str | None = None) -> list[tuple[str, bool, str]]:
    """Per record: hash, signature, chain to the record before, one signer and one run in sequence; the
    AttestedSignerAccount on devnet when the record claims an enclave; and a confirmed, error-free transaction with its
    memo, fee payer and exactly the transfers the record allowed (none for a refusal). An unposted record fails, an
    empty log fails, and the signer and run are the ones the caller expects (never inferred from the log itself)."""
    out, prev = [("records", bool(records), f"{len(records)} records")], GENESIS
    out.append(("expected signer and run", bool(signer and run_id), f"signer {signer or 'not given'}, run {run_id or 'not given'}"))
    for seq, r in enumerate(records, 1):
        text = r["record_canonical"]
        body, digest = json.loads(text), sha(text)
        n = f"#{body.get('seq')} {body.get('decision', '?')} {body.get('tool', '?')}"
        out.append((f"{n} hash", digest == r["sha256"], digest))
        try:
            ok = Signature.from_string(r["signature"]).verify(Pubkey.from_string(r["signer"]), text.encode())
        except ValueError:
            ok = False
        out.append((f"{n} signature", ok and r["signer"] == signer, f"ed25519 by {r['signer']} (run signer {signer})"))
        out.append((f"{n} chain", body.get("prev_sha256") == prev, "names the record before it"))
        out.append((f"{n} run", body.get("run_id") == run_id and body.get("seq") == seq, f"run {run_id}, record {seq}"))
        prev = r["sha256"]
        sol = r.get("solana") or {}
        tx = get_tx(sol["tx"], call) if sol.get("tx") and call else None
        at = (tx.get("slot"), tx.get("blockTime")) if tx else None   # enrolment is judged when the record was posted
        if (att := body.get("attestation") or {}).get("mode") == "tdx":   # an explicit claim: missing or unreadable evidence FAILs
            try:
                out.append((f"{n} attested signer", *enclave.check_registered(r["signer"], att, call, at)))
            except (RuntimeError, KeyError, TypeError, ValueError) as e:
                out.append((f"{n} attested signer", False, f"evidence unavailable ({e.__class__.__name__}: {e})"))
        elif att.get("attested_signer_pda") and call:   # the label comes from the chain, not the record: an enrolled key says so
            try:
                ok, detail = enclave.check_registered(r["signer"], att, call, at)
            except (RuntimeError, KeyError, TypeError, ValueError) as e:   # informational row: an odd answer means software
                ok, detail = False, f"unverified: no AttestedSignerAccount read ({e.__class__.__name__})"
            out.append((f"{n} signing key", True, ("Intel TDX attested signer (the record said software): " if ok else "software key: ") + detail))
        if not sol.get("tx"):
            out.append((f"{n} on-chain tx", False, "not posted: " + str(sol.get("why", "no transaction in the record"))))
            continue
        out.extend((f"{n} {name}", ok, d) for name, ok, d in check_memo(sol["tx"], PREFIX + digest, r["signer"], call, tx))
        pay = body.get("payment") if body.get("decision") == "allowed" else None
        want = sorted((r["signer"], l["to"], int(l["lamports"])) for l in (pay.get("legs") or [pay])) if pay else []
        msg = tx["transaction"]["message"] if tx else {"instructions": []}
        got = sorted((m.get("source"), m.get("destination"), int(m.get("lamports", -1))) for m in
                     (i["parsed"]["info"] for i in msg["instructions"]
                      if i.get("program") == "system" and (i.get("parsed") or {}).get("type") == "transfer"))
        allowed = [i for i in msg["instructions"] if i.get("program") == "spl-memo" or i.get("programId") == COMPUTE_BUDGET
                   or (i.get("program") == "system" and (i.get("parsed") or {}).get("type") == "transfer")]
        others = [i.get("program") or i.get("programId") for i in msg["instructions"] if i not in allowed]
        out.append((f"{n} on-chain instructions", not others and bool(msg["instructions"]),
                    "only System transfer, Memo and ComputeBudget" + (f"; also {others}" if others else "")))
        legs = ", ".join(f"{l.get('role', 'payee')} {l['lamports']} to {l['to']}" for l in (pay.get("legs") or [pay])) if pay else "none"
        out.append((f"{n} on-chain transfers", got == want, f"exactly {len(want)} in the memo's tx: {legs}"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="intentlock-chain")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("address")
    sub.add_parser("keygen").add_argument("path", type=Path, nargs="?", default=KEY)
    v = sub.add_parser("verify", help="check a run's records: a file or an https URL")
    v.add_argument("log", help="records/<run>.jsonl, or its public URL")
    v.add_argument("--rpc", default=None, help="the RPC to check against (default INTENTLOCK_RPC_URL, else devnet)")
    v.add_argument("--expect-signer", default=os.environ.get("INTENTLOCK_SIGNER_PUBKEY"), help="the key the records must be signed by")
    v.add_argument("--expect-run", required=True, help="the run id the records must belong to")
    a = ap.parse_args(argv)
    if a.cmd == "keygen":
        print(f"{keygen(a.path).pubkey()} -> {a.path}")
        return 0
    if a.cmd == "address":
        kp = signer()
        print(f"{kp.pubkey()}  balance {rpc('getBalance', [str(kp.pubkey())])['value'] / 1e9} SOL ({CLUSTER})")
        return 0
    try:
        text = fetch(a.log) if a.log.startswith(("https://", "http://")) else Path(a.log).read_text()
        call = (lambda m, p: rpc(m, p, url=a.rpc)) if a.rpc else rpc
        label = chain_label(call)
        checks = verify([json.loads(l) for l in text.splitlines() if l.strip()], call=call, signer=a.expect_signer, run_id=a.expect_run)
    except (RuntimeError, OSError, ValueError) as e:
        print(f"ERROR  {e}", file=sys.stderr)
        return 2
    print(f"checked against {public_rpc(a.rpc)}: {label}")
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    return 0 if checks and all(ok for _, ok, _ in checks) else 1


if __name__ == "__main__":
    sys.exit(main())


def kit_post(record: dict, kp: Keypair) -> dict:
    """Post a record's hash through ComputeWorks_SolanaKit (buildMemo, signTransaction, submit, confirm) with the
    harness's wallet. kp is the same key the record was signed with; the bridge loads it from the harness's key file."""
    from intentlock.kitbridge import bridge
    r = bridge("memo", key=KEY, memo=PREFIX + record["sha256"])
    if r.get("confirmation", {}).get("status") not in ("confirmed", "finalized"):
        raise RuntimeError(f"memo {r.get('tx')} not confirmed: {r.get('confirmation')}")
    return {"cluster": CLUSTER, "tx": r["tx"], "memo": PREFIX + record["sha256"], "url": r["url"], "via": "ComputeWorks_SolanaKit"}
