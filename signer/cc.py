"""Client for our devnet copy of solana-confidential-compute-verifier (see ../PROVENANCE.md): governance and Intel TDX
Mode A enrolment. Byte layouts are ported from the upstream program (payload.rs, state.rs, tdx.rs) and its
tests/tdx_handler_tests.rs builders.

  cc.py quote QUOTE.bin                         print what the policy must pin for this quote
  cc.py init-registry  --authority KEY.json     init_policy_registry (signed by the program's upgrade authority)
  cc.py set-policy     --authority KEY.json --quote QUOTE.bin   set_backend_policy(source 5, PCK, QE identity, TD digest, GPU RIM)
  cc.py create-alt     --authority KEY.json     address lookup table for the verify_tdx_quote transaction
  cc.py enrol          --workload KEY.json --alt ADDR [--quote-out q.bin]   inside the TD: challenge, quote, QE step, quote step
  cc.py show           PUBKEY                   decode the AttestedSignerAccount of a workload key
  cc.py unsigned-policy --authority-pubkey PK --quote Q   unsigned set_backend_policy for an authority we do not hold
  cc.py challenge      --payer KEY.json         issue_tdx_challenge alone
  cc.py consume        --workload KEY.json      reference consumer execute_session_action (lands even if refused)
  cc.py keygen         PATH                     new ed25519 workload key (mode 600); prints only the public key
  cc.py raw-quote      --out QUOTE.bin          inside the TD: a quote over zero REPORTDATA, for set-policy

Environment: CC_PROGRAM (default our program id), CC_RPC (default the public devnet endpoint)."""
from __future__ import annotations

import argparse, base64, hashlib, json, os, struct, sys, tempfile, time, urllib.request
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message, MessageV0
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.transaction import Transaction, VersionedTransaction

PROGRAM = Pubkey.from_string(os.environ.get("CC_PROGRAM") or ("JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi"))
RPC = os.environ.get("CC_RPC", "https://api.devnet.solana.com")
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
CLOCK = Pubkey.from_string("SysvarC1ock11111111111111111111111111111111")
SLOT_HASHES = Pubkey.from_string("SysvarS1otHashes111111111111111111111111111")
IX_SYSVAR = Pubkey.from_string("Sysvar1nstructions1111111111111111111111111")
LOADER = Pubkey.from_string("BPFLoaderUpgradeab1e11111111111111111111111")
ALT_PROGRAM = Pubkey.from_string("AddressLookupTab1e1111111111111111111111111")
SECP256R1 = Pubkey(bytes([0x06, 0x92, 0x0d, 0xec, 0x2f, 0xea, 0x71, 0xb5, 0xb7, 0x23, 0x81, 0x4d, 0x74, 0x2d, 0xa9, 0x03,
                          0x1c, 0x83, 0xe7, 0x5f, 0xdb, 0x79, 0x5d, 0x56, 0x8e, 0x75, 0x47, 0x80, 0x20, 0x00, 0x00, 0x00]))

INIT_POLICY_REGISTRY = bytes([90, 53, 0, 89, 164, 70, 107, 186])
SET_BACKEND_POLICY = bytes([21, 155, 245, 154, 100, 138, 42, 166])
ISSUE_TDX_CHALLENGE = bytes([70, 183, 171, 140, 168, 137, 54, 149])
VERIFY_TDX_QE_REPORT = bytes([210, 155, 95, 37, 125, 174, 77, 73])
VERIFY_TDX_QUOTE = bytes([173, 239, 124, 214, 245, 185, 23, 137])
TDX = 5
DOMAIN = b"solana-confidential-compute/v1/report-data"
# Not a GPU attestation: this TD has no GPU. The policy rejects an all-zero entry, so we pin a named constant.
GPU_RIM = hashlib.sha256(b"paidmodel/no-gpu/v1").digest()
MODEL = bytes(32)
P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def sha256(*parts: bytes) -> bytes:
    return hashlib.sha256(b"".join(parts)).digest()


def pda(*seeds: bytes, program: Pubkey = PROGRAM) -> Pubkey:
    return Pubkey.find_program_address(list(seeds), program)[0]


def registry() -> Pubkey: return pda(b"policy_registry")
def policy() -> Pubkey: return pda(b"backend_policy", bytes([TDX]))
def challenge_pda(nonce: bytes) -> Pubkey: return pda(b"challenge", bytes([TDX]), nonce)
def signer_pda(signer: Pubkey) -> Pubkey: return pda(b"attested_signer_v2", bytes(signer))
def session_pda(compressed: bytes) -> Pubkey: return pda(b"tdx_session", sha256(compressed))


# ------------------------------------------------------------------ quote (Intel DCAP v4, TDX), ported from tdx.rs

class Quote:
    def __init__(self, raw: bytes):
        v, key_type, tee = struct.unpack_from("<HHI", raw, 0)
        if (v, key_type, tee) != (4, 2, 0x81):
            raise ValueError(f"not a TDX v4 ECDSA-P256 quote: version={v} key_type={key_type} tee={tee:#x}")
        self.raw = raw
        self.signed = raw[:632]                     # header || TD10 body: the ISV signature's message
        self.body = raw[48:632]
        self.isv_sig = raw[636:700]
        self.att_key = raw[700:764]                 # uncompressed X || Y
        cert_type, _ = struct.unpack_from("<HI", raw, 764)
        if cert_type != 6:
            raise ValueError(f"QE certification data type {cert_type}, expected 6 (QE report)")
        self.qe_report = raw[770:1154]
        self.qe_sig = raw[1154:1218]
        (auth_len,) = struct.unpack_from("<H", raw, 1218)
        self.qe_auth = raw[1220:1220 + auth_len]
        off = 1220 + auth_len
        inner_type, inner_len = struct.unpack_from("<HI", raw, off)
        if inner_type != 5:
            raise ValueError(f"inner certification data type {inner_type}, expected 5 (PCK chain)")
        pem = raw[off + 6:off + 6 + inner_len]
        self.pck_chain = x509.load_pem_x509_certificates(pem.rstrip(b"\0"))

    @property
    def report_data(self) -> bytes: return self.body[520:584]

    def pck_pubkey(self) -> bytes:
        return self.pck_chain[0].public_key().public_bytes(Encoding.X962, PublicFormat.CompressedPoint)

    def qe_identity(self) -> bytes:              # tdx::qe_identity_digest: MRSIGNER || ISVPRODID || ISVSVN
        q = self.qe_report
        return sha256(q[128:160], q[256:258], q[258:260])

    def td_platform_digest(self) -> bytes:       # tdx::td_platform_digest: RTMR3 deliberately excluded
        b = self.body
        return sha256(b[0:16], b[16:64], b[120:128], b[128:136], b[136:184], b[184:232], b[328:472])


def compress(xy: bytes) -> bytes:
    return bytes([2 + (xy[63] & 1)]) + xy[:32]


def low_s(sig: bytes) -> bytes:
    s = int.from_bytes(sig[32:], "big")
    return sig if s <= P256_N // 2 else sig[:32] + (P256_N - s).to_bytes(32, "big")


def pad48(value: bytes) -> bytes:
    return value + bytes(48 - len(value))


def expected_report_data(signer: bytes, slot_hash: bytes, nonce: bytes, gpu: bytes = GPU_RIM, model: bytes = MODEL) -> bytes:
    composite = sha256(signer, slot_hash, gpu, model)
    return hashlib.sha512(struct.pack("<I", len(DOMAIN)) + DOMAIN + signer + composite + slot_hash + gpu + model
                          + nonce).digest()


def secp256r1_ix(pubkey33: bytes, sig: bytes, message: bytes) -> Instruction:
    head = bytes([1, 0]) + struct.pack("<HHHHHHH", 49, 0xFFFF, 16, 0xFFFF, 113, len(message), 0xFFFF)
    return Instruction(SECP256R1, head + pubkey33 + low_s(sig) + message, [])


def policy_entries(q: Quote) -> list[bytes]:
    return [pad48(q.pck_pubkey()), pad48(q.qe_identity()), pad48(q.td_platform_digest()), pad48(GPU_RIM)]


# ------------------------------------------------------------------ RPC

def rpc(method: str, *params):
    req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if "error" in out:
        raise RuntimeError(f"{method}: {json.dumps(out['error'])[:2000]}")
    return out["result"]


def account_data(key: Pubkey) -> bytes | None:
    v = rpc("getAccountInfo", str(key), {"encoding": "base64", "commitment": "confirmed"})["value"]
    return None if v is None else base64.b64decode(v["data"][0])


def blockhash() -> Hash:
    return Hash.from_string(rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])


def send(tx, label: str, expect_fail: bool = False) -> str:
    """expect_fail: skip preflight so a rejected transaction still lands, and return its signature instead of raising."""
    raw = bytes(tx)
    sig = rpc("sendTransaction", base64.b64encode(raw).decode(),
              {"encoding": "base64", "preflightCommitment": "confirmed", "skipPreflight": expect_fail})
    for _ in range(60):
        st = rpc("getSignatureStatuses", [sig])["value"][0]
        if st and st.get("err") and expect_fail:
            print(f"{label}: {sig} landed and was rejected: {st['err']}", file=sys.stderr)
            return sig
        if st and st.get("err"):
            raise RuntimeError(f"{label} failed: {st['err']} ({sig})")
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            print(f"{label}: {sig} ({len(raw)} bytes)", file=sys.stderr)
            return sig
        time.sleep(1)
    raise RuntimeError(f"{label}: not confirmed in 60 s ({sig})")


def legacy(ixs: list[Instruction], payer: Keypair, *signers: Keypair) -> Transaction:
    return Transaction([payer, *signers], Message.new_with_blockhash(ixs, payer.pubkey(), blockhash()), blockhash())


def load_key(path: str) -> Keypair:
    return Keypair.from_bytes(bytes(json.loads(Path(path).read_text())))


# ------------------------------------------------------------------ governance

def init_registry(auth: Keypair) -> str:
    args = bytes(auth.pubkey()) + bytes(96) + bytes(4) + struct.pack("<I", 0) + bytes(48 * 8)
    program_data = pda(bytes(PROGRAM), program=LOADER)
    ix = Instruction(PROGRAM, INIT_POLICY_REGISTRY + args, [
        AccountMeta(auth.pubkey(), True, True), AccountMeta(registry(), False, True),
        AccountMeta(SYSTEM, False, False), AccountMeta(program_data, False, False)])
    return send(legacy([ix], auth), "init_policy_registry")


def policy_ix(auth: Pubkey, q: Quote) -> Instruction:
    entries = policy_entries(q)
    args = bytes([TDX]) + struct.pack("<I", len(entries)) + b"".join(entries) + bytes(48 * (8 - len(entries)))
    return Instruction(PROGRAM, SET_BACKEND_POLICY + args, [
        AccountMeta(auth, True, True), AccountMeta(registry(), False, False), AccountMeta(policy(), False, True),
        AccountMeta(auth, True, True), AccountMeta(SYSTEM, False, False)])


def set_policy(auth: Keypair, q: Quote) -> str:
    return send(legacy([policy_ix(auth.pubkey(), q)], auth), "set_backend_policy")


def unsigned_policy_tx(auth: Pubkey, q: Quote) -> dict:
    """For a registry authority we do not hold: the unsigned transaction, plus a no-signature simulation of it."""
    ix = policy_ix(auth, q)
    msg = Message.new_with_blockhash([ix], auth, blockhash())
    tx = Transaction.populate(msg, [Signature.default()])
    b64 = base64.b64encode(bytes(tx)).decode()
    sim = rpc("simulateTransaction", b64, {"encoding": "base64", "sigVerify": False, "replaceRecentBlockhash": True,
                                           "commitment": "confirmed"})["value"]
    return {"program": str(PROGRAM), "authority_and_fee_payer": str(auth), "policy_pda": str(policy()),
            "registry": str(registry()), "entries": [e.hex() for e in policy_entries(q)],
            "accounts": [{"pubkey": str(m.pubkey), "signer": m.is_signer, "writable": m.is_writable} for m in ix.accounts],
            "instruction_data_hex": bytes(ix.data).hex(), "unsigned_tx_base64": b64,
            "simulation": {"err": sim.get("err"), "units": sim.get("unitsConsumed")}}


CONSUMER = Pubkey.from_string(os.environ.get("CC_CONSUMER") or "A5cSGHXvQmAejZSVu3D1HwMuaVBJnrt2khz7GVy4cUZZ")


def consume(workload: Keypair) -> dict:
    """Reference consumer execute_session_action (data [0]): [AttestedSignerAccount, workload signer].
    Sent without preflight so a refusal lands on chain; the upstream reference consumer pins a placeholder measurement."""
    me = workload.pubkey()
    ix = Instruction(CONSUMER, bytes([0]), [AccountMeta(signer_pda(me), False, False), AccountMeta(me, True, False)])
    sig = send(legacy([ix], workload), "consumer execute_session_action", expect_fail=True)
    st = rpc("getSignatureStatuses", [sig])["value"][0]
    return {"consumer": str(CONSUMER), "attested_signer_pda": str(signer_pda(me)), "tx": sig, "err": st.get("err")}


def create_alt(auth: Keypair) -> str:
    slot = rpc("getSlot", {"commitment": "finalized"})
    table, bump = Pubkey.find_program_address([bytes(auth.pubkey()), struct.pack("<Q", slot)], ALT_PROGRAM)
    create = Instruction(ALT_PROGRAM, struct.pack("<IQB", 0, slot, bump), [
        AccountMeta(table, False, True), AccountMeta(auth.pubkey(), False, False),
        AccountMeta(auth.pubkey(), True, True), AccountMeta(SYSTEM, False, False)])
    keys = [SYSTEM, CLOCK, IX_SYSVAR, policy()]
    extend = Instruction(ALT_PROGRAM, struct.pack("<IQ", 2, len(keys)) + b"".join(bytes(k) for k in keys), [
        AccountMeta(table, False, True), AccountMeta(auth.pubkey(), True, False),
        AccountMeta(auth.pubkey(), True, True), AccountMeta(SYSTEM, False, False)])
    send(legacy([create, extend], auth), "create_lookup_table")
    return str(table)


def alt_account(table: Pubkey) -> AddressLookupTableAccount:
    data = account_data(table)
    if data is None:
        raise RuntimeError(f"lookup table {table} not found")
    body = data[56:]                                  # LookupTableMeta is 56 bytes
    return AddressLookupTableAccount(table, [Pubkey(body[i:i + 32]) for i in range(0, len(body), 32)])


# ------------------------------------------------------------------ enrolment (runs inside the TD)

def tsm_quote(report_data: bytes, root: Path = Path("/sys/kernel/config/tsm/report")) -> bytes:
    entry = Path(tempfile.mkdtemp(dir=root))
    try:
        (entry / "inblob").write_bytes(report_data)
        return (entry / "outblob").read_bytes()
    finally:
        entry.rmdir()


def newest_slot_hash() -> tuple[int, bytes]:
    data = account_data(SLOT_HASHES)
    (slot,) = struct.unpack_from("<Q", data, 8)
    return slot, data[16:48]


def issue_challenge(payer: Keypair) -> tuple[Pubkey, bytes]:
    nonce = os.urandom(32)
    slot, _ = newest_slot_hash()
    key = challenge_pda(nonce)
    ix = Instruction(PROGRAM, ISSUE_TDX_CHALLENGE + nonce + struct.pack("<Q", slot), [
        AccountMeta(key, False, True), AccountMeta(payer.pubkey(), True, True), AccountMeta(SYSTEM, False, False),
        AccountMeta(CLOCK, False, False), AccountMeta(SLOT_HASHES, False, False)])
    send(legacy([ix], payer), "issue_tdx_challenge")
    return key, nonce


def read_challenge(key: Pubkey) -> dict:
    d = account_data(key)
    slot, = struct.unpack_from("<Q", d, 9)
    expires, = struct.unpack_from("<Q", d, 81)
    return {"challenge_slot": slot, "slot_hash": d[17:49], "nonce": d[49:81], "expires_slot": expires}


def enrol(workload: Keypair, table: Pubkey, quote_out: Path | None) -> dict:
    me = workload.pubkey()
    ch_key, _ = issue_challenge(workload)
    ch = read_challenge(ch_key)
    rd = expected_report_data(bytes(me), ch["slot_hash"], ch["nonce"])
    raw = tsm_quote(rd)
    if quote_out:
        quote_out.write_bytes(raw)
    q = Quote(raw)
    if q.report_data != rd:
        raise RuntimeError("the quote does not carry our REPORTDATA")
    compressed = compress(q.att_key)
    session = session_pda(compressed)

    qe_args = q.att_key + q.pck_pubkey() + GPU_RIM + MODEL + struct.pack("<H", len(q.qe_auth)) + q.qe_auth
    qe_ix = Instruction(PROGRAM, VERIFY_TDX_QE_REPORT + qe_args, [
        AccountMeta(session, False, True), AccountMeta(policy(), False, False), AccountMeta(me, True, True),
        AccountMeta(SYSTEM, False, False), AccountMeta(CLOCK, False, False), AccountMeta(IX_SYSVAR, False, False)])
    qe_sig = send(legacy([secp256r1_ix(q.pck_pubkey(), q.qe_sig, q.qe_report), qe_ix], workload), "verify_tdx_qe_report")

    body_digest = sha256(q.signed)
    seed = sha256(bytes(me), body_digest, ch["slot_hash"], ch["nonce"])
    nonce_pda = pda(b"nonce", bytes([TDX]), seed)
    signer = signer_pda(me)
    quote_ix = Instruction(PROGRAM, VERIFY_TDX_QUOTE + bytes([0]) + struct.pack("<Q", ch["challenge_slot"]), [
        AccountMeta(signer, False, True), AccountMeta(session, False, False), AccountMeta(policy(), False, False),
        AccountMeta(nonce_pda, False, True), AccountMeta(me, True, True), AccountMeta(SYSTEM, False, False),
        AccountMeta(CLOCK, False, False), AccountMeta(ch_key, False, True), AccountMeta(me, True, False),
        AccountMeta(IX_SYSVAR, False, False)])
    msg = MessageV0.try_compile(me, [secp256r1_ix(compressed, q.isv_sig, q.signed), quote_ix], [alt_account(table)],
                                blockhash())
    quote_sig = send(VersionedTransaction(msg, [workload]), "verify_tdx_quote")
    return {"program": str(PROGRAM), "workload_signer": str(me), "attested_signer_pda": str(signer),
            "challenge_pda": str(ch_key), "challenge_slot": ch["challenge_slot"], "session_pda": str(session),
            "report_data": rd.hex(), "gpu_rim": GPU_RIM.hex(), "model_digest": MODEL.hex(),
            "quote_sha256": sha256(raw).hex(), "tx": {"verify_tdx_qe_report": qe_sig, "verify_tdx_quote": quote_sig}}


def show(signer: Pubkey) -> dict:
    key = signer_pda(signer)
    d = account_data(key)
    if d is None:
        return {"attested_signer_pda": str(key), "exists": False}
    rec = d[8:]
    return {"attested_signer_pda": str(key), "exists": True, "bytes": len(d), "signer": str(Pubkey(rec[:32])),
            "enclave_type": rec[32], "measurement": rec[33:81].hex(),
            "tcb_version": struct.unpack_from("<Q", rec, 113)[0], "registered_slot": struct.unpack_from("<Q", rec, 121)[0],
            "expires_slot": struct.unpack_from("<Q", rec, 129)[0]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("quote").add_argument("quote")
    for name in ("init-registry", "set-policy", "create-alt"):
        s = sub.add_parser(name)
        s.add_argument("--authority", required=True)
        if name == "set-policy":
            s.add_argument("--quote", required=True)
    s = sub.add_parser("enrol")
    s.add_argument("--workload", required=True)
    s.add_argument("--alt", required=True)
    s.add_argument("--quote-out")
    sub.add_parser("show").add_argument("pubkey")
    s = sub.add_parser("unsigned-policy")
    s.add_argument("--authority-pubkey", required=True)
    s.add_argument("--quote", required=True)
    sub.add_parser("challenge").add_argument("--payer", required=True)
    sub.add_parser("consume").add_argument("--workload", required=True)
    sub.add_parser("keygen").add_argument("path")
    sub.add_parser("raw-quote").add_argument("--out", required=True)
    a = p.parse_args(argv)

    if a.cmd == "quote":
        q = Quote(Path(a.quote).read_bytes())
        out = {"pck_pubkey": q.pck_pubkey().hex(), "qe_identity": q.qe_identity().hex(),
               "td_platform_digest": q.td_platform_digest().hex(), "gpu_rim": GPU_RIM.hex(),
               "attestation_key": compress(q.att_key).hex(), "report_data": q.report_data.hex(),
               "pck_subject": q.pck_chain[0].subject.rfc4514_string(), "policy_pda": str(policy())}
    elif a.cmd == "init-registry":
        out = {"registry": str(registry()), "tx": init_registry(load_key(a.authority))}
    elif a.cmd == "set-policy":
        out = {"policy": str(policy()), "tx": set_policy(load_key(a.authority), Quote(Path(a.quote).read_bytes()))}
    elif a.cmd == "create-alt":
        out = {"alt": create_alt(load_key(a.authority))}
    elif a.cmd == "enrol":
        out = enrol(load_key(a.workload), Pubkey.from_string(a.alt), Path(a.quote_out) if a.quote_out else None)
    elif a.cmd == "unsigned-policy":
        out = unsigned_policy_tx(Pubkey.from_string(a.authority_pubkey), Quote(Path(a.quote).read_bytes()))
    elif a.cmd == "challenge":
        key, nonce = issue_challenge(load_key(a.payer))
        out = {"program": str(PROGRAM), "challenge_pda": str(key), **{k: (v.hex() if isinstance(v, bytes) else v)
                                                                       for k, v in read_challenge(key).items()}}
    elif a.cmd == "consume":
        out = consume(load_key(a.workload))
    elif a.cmd == "keygen":
        path = Path(a.path)
        if path.exists():
            raise SystemExit(f"{path} exists; refusing to overwrite a key")
        path.parent.mkdir(parents=True, exist_ok=True)
        kp = Keypair()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(list(bytes(kp)), f)
        out = {"workload_signer": str(kp.pubkey()), "attested_signer_pda": str(signer_pda(kp.pubkey()))}
    elif a.cmd == "raw-quote":
        raw = tsm_quote(bytes(64))
        Path(a.out).write_bytes(raw)
        q = Quote(raw)
        out = {"bytes": len(raw), "sha256": sha256(raw).hex(), "pck_pubkey": q.pck_pubkey().hex(),
               "qe_identity": q.qe_identity().hex(), "td_platform_digest": q.td_platform_digest().hex()}
    else:
        out = show(Pubkey.from_string(a.pubkey))
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
