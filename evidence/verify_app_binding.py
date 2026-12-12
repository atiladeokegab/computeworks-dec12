"""Check the app-binding quote: a fresh Intel TDX quote, made inside pm-tdx on 12 Dec 2026, whose REPORTDATA is
sha256(app-binding.json) || 32 zero bytes. Read-only: local crypto plus RPC reads and simulations, no transaction.

    cd signer && uv run python ../evidence/verify_app_binding.py [--rpc http://127.0.0.1:8899]
    v2, with the private probe set hashed inside the TD:
    cd signer && uv run python ../evidence/verify_app_binding.py --json ../evidence/app-binding-v2.json \
        --quote ../evidence/app-binding-v2.quote.bin --records http://136.71.64.250:8080/records/20261212T144358Z-paidmodel-808bcb.jsonl

The RPC must see our own Solana validator (not devnet), for example the live demo's read-only /rpc. Exit 0 only when every check passes
and each tampered control fails."""
import argparse, base64, hashlib, json, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "signer"))
import cc  # noqa: E402  the enrolment client: same Quote parser and the same on-chain verifier program
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature  # noqa: E402
from solders.instruction import AccountMeta, Instruction  # noqa: E402
from solders.message import Message  # noqa: E402
from solders.pubkey import Pubkey  # noqa: E402
from solders.signature import Signature  # noqa: E402
from solders.transaction import Transaction  # noqa: E402

SIGNER = Pubkey.from_string("4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62")
ENROLLED = Pubkey.from_string("9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R")


def p256_ok(pub: ec.EllipticCurvePublicKey, sig: bytes, msg: bytes) -> bool:
    try:
        pub.verify(encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), msg, ec.ECDSA(hashes.SHA256()))
        return True
    except Exception:
        return False


def simulate(ixs) -> dict:
    """The simulation's value, or {"rpc_error": why} when the RPC will not simulate: then neither a check nor a control passes."""
    try:
        tx = Transaction.populate(Message.new_with_blockhash(ixs, SIGNER, cc.blockhash()), [Signature.default()])
        return cc.rpc("simulateTransaction", base64.b64encode(bytes(tx)).decode(),
                      {"encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True})["value"]
    except Exception as e:
        return {"rpc_error": f"this RPC will not simulate ({e}); it needs getLatestBlockhash and simulateTransaction"}


def accepted(v: dict) -> bool: return "rpc_error" not in v and v["err"] is None
def rejected(v: dict) -> bool: return "rpc_error" not in v and v["err"] is not None
def why(v: dict) -> str: return v.get("rpc_error") or str(v.get("err"))


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--rpc", default="http://127.0.0.1:8899")
    a.add_argument("--quote", default=str(HERE / "app-binding.quote.bin"))
    a.add_argument("--json", default=str(HERE / "app-binding.json"))
    a.add_argument("--records", help="a run's records (path or URL): its signed spot checks must name the statement's probe_set_sha256")
    args = a.parse_args()
    cc.RPC = args.rpc
    stmt_raw, q = Path(args.json).read_bytes(), cc.Quote(Path(args.quote).read_bytes())
    stmt = json.loads(stmt_raw)
    att = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), b"\x04" + q.att_key)
    pck = q.pck_chain[0].public_key()
    mrtd = q.body[136:184]
    rows = []
    check = lambda name, ok, detail="": rows.append((name, bool(ok), detail))

    # 1. the statement is what the TD put in REPORTDATA
    check("REPORTDATA = sha256(app-binding.json) || 0^32", q.report_data == hashlib.sha256(stmt_raw).digest() + bytes(32),
          q.report_data[:32].hex())
    check("statement is canonical JSON", json.dumps(stmt, sort_keys=True, separators=(",", ":")).encode() == stmt_raw)
    check("statement names the sealed key", stmt["signer_pubkey"] == str(SIGNER), stmt["signer_pubkey"])
    for name, digest in stmt["files_sha256"].items():
        check(f"{name} in the TD = signer/{name} here", hashlib.sha256((HERE.parent / "signer" / name).read_bytes()).hexdigest() == digest, digest[:16])

    if "probe_set_sha256" in stmt:
        check("probe set hash was computed inside the TD", (stmt.get("probe_set") or {}).get("computed_in_td") is True, stmt["probe_set_sha256"][:16])
    if args.records:
        src = args.records
        text = urllib.request.urlopen(src, timeout=20).read().decode() if src.startswith("http") else Path(src).read_text()
        seen = [((json.loads(json.loads(l)["record_canonical"]).get("spot_check")) or {}).get("probe_set_sha256") for l in text.splitlines() if l.strip()]
        seen = [s for s in seen if s]
        check(f"the run's {len(seen)} signed spot checks name this probe set", seen and all(s == stmt.get("probe_set_sha256") for s in seen),
              ", ".join(sorted(set(seen)))[:16])

    # 2. the Intel chain of signatures, checked locally
    check("quote signed by the QE attestation key", p256_ok(att, q.isv_sig, q.signed))
    check("QE report signed by the PCK key", p256_ok(pck, q.qe_sig, q.qe_report))
    check("QE report binds the attestation key", q.qe_report[320:352] == hashlib.sha256(q.att_key + q.qe_auth).digest())
    chain_ok = all(c.verify_directly_issued_by(i) is None for c, i in zip(q.pck_chain, q.pck_chain[1:] + q.pck_chain[-1:]))
    check("PCK chain signatures to a self-signed root", chain_ok, q.pck_chain[-1].subject.rfc4514_string())

    # 3. the same machine and measurement as the enrolment, read from chain
    pol = cc.account_data(cc.policy()) or b""
    entries = {pol[13 + 48 * i:13 + 48 * (i + 1)] for i in range(int.from_bytes(pol[9:13], "little"))} if pol else set()
    for label, value in (("PCK", q.pck_pubkey()), ("QE identity", q.qe_identity()), ("TD platform digest (MRTD, RTMR0-2, ...)", q.td_platform_digest())):
        check(f"{label} is in the on-chain BackendPolicy {cc.policy()}", cc.pad48(value) in entries, value.hex()[:16])
    acc = cc.account_data(ENROLLED) or b""
    check(f"sha256(MRTD) = chip_id_hash of the enrolled key's account {ENROLLED}", len(acc) == 154 and hashlib.sha256(mrtd).digest() == acc[89:121], mrtd.hex()[:16])

    # 4. the same on-chain verifier as the enrolment, simulated (no state change)
    me = SIGNER
    qe_ix = Instruction(cc.PROGRAM, cc.VERIFY_TDX_QE_REPORT + q.att_key + q.pck_pubkey() + cc.GPU_RIM + cc.MODEL
                        + len(q.qe_auth).to_bytes(2, "little") + q.qe_auth,
                        [AccountMeta(cc.session_pda(cc.compress(q.att_key)), False, True), AccountMeta(cc.policy(), False, False),
                         AccountMeta(me, True, True), AccountMeta(cc.SYSTEM, False, False), AccountMeta(cc.CLOCK, False, False),
                         AccountMeta(cc.IX_SYSVAR, False, False)])
    v = simulate([cc.secp256r1_ix(q.pck_pubkey(), q.qe_sig, q.qe_report), qe_ix])
    check(f"verifier {cc.PROGRAM} verify_tdx_qe_report accepts it (simulated)", accepted(v), v.get("rpc_error") or f"{v.get('unitsConsumed')} CU")
    v = simulate([cc.secp256r1_ix(cc.compress(q.att_key), q.isv_sig, q.signed)])
    check("secp256r1 precompile accepts the quote signature (simulated)", accepted(v), why(v))

    # controls: each must FAIL, or the checks above prove nothing
    bad = bytearray(q.signed); bad[520] ^= 1   # flip one REPORTDATA bit
    check("control: a changed statement breaks the quote signature", not p256_ok(att, q.isv_sig, bytes(bad)))
    v = simulate([cc.secp256r1_ix(cc.compress(q.att_key), q.isv_sig, bytes(bad))])
    check("control: the precompile rejects the changed quote", rejected(v), why(v))
    badqe = bytearray(q.qe_report); badqe[0] ^= 1
    v = simulate([cc.secp256r1_ix(q.pck_pubkey(), q.qe_sig, bytes(badqe)), qe_ix])
    check("control: the verifier rejects a changed QE report", rejected(v), why(v))

    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    ok = all(r[1] for r in rows)
    print(f"app binding: {'all ' + str(len(rows)) + ' checks pass' if ok else 'FAILED'}  ({stmt['made_at_utc']}, {stmt['not_before']['chain']} slot {stmt['not_before']['slot']})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
