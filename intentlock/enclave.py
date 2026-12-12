"""Mode A of solana-foundation/confidential-compute on Intel TDX: the harness's ed25519 key is bound into a TDX quote's
REPORTDATA, the devnet verifier registers it as an AttestedSignerAccount, and every record that key signs names that
account so anyone can read it from devnet.

    INTENTLOCK_ENCLAVE=tdx         get a quote for this key inside the Trust Domain; fail closed if none is available
    INTENTLOCK_TDX_CHALLENGE=<pda> the challenge account issue_tdx_challenge made (its slot hash and nonce are bound)
    INTENTLOCK_MODEL_DIGEST, INTENTLOCK_GPU_RIM   32-byte hex, bound into REPORTDATA (defaults: zeros, NO_GPU)
    INTENTLOCK_ENCLAVE=tdx-enrolled  the signer (INTENTLOCK_SIGNER_URL) is a key already enrolled from inside the TD
    unset                          no enclave: records say so (NO_ENCLAVE) and claim no attestation

The quote comes from dstack's guest agent (/var/run/dstack.sock, POST /GetQuote) or the kernel's configfs-tsm
(/sys/kernel/config/tsm/report). /dev/tdx_guest's TDX_CMD_GET_REPORT0 returns a local TD report, not a DCAP quote, and
the verifier cannot use it. Submitting the quote (verify_tdx_qe_report + verify_tdx_quote) is not done here."""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import os
import socket
import struct
import tempfile
from pathlib import Path

from solders.pubkey import Pubkey

# Our own devnet deployment of solana-confidential-compute-verifier (we hold its PolicyRegistry authority)
VERIFIER = Pubkey.from_string(os.environ.get("INTENTLOCK_VERIFIER", "JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi"))
NO_GPU = hashlib.sha256(b"paidmodel/no-gpu/v1").hexdigest()   # the pinned GPU RIM: the policy rejects an all-zero one
DOMAIN = b"solana-confidential-compute/v1/report-data"
DSTACK = Path("/var/run/dstack.sock")
TSM = Path("/sys/kernel/config/tsm/report")
TDX = 5   # EnclaveType::IntelTdx
SIGNER_DISCRIMINATOR = bytes([43, 255, 114, 40, 233, 28, 127, 238])   # ATTESTED_SIGNER_DISCRIMINATOR, verifier state.rs
NO_ENCLAVE = "no enclave: a software key on the host, not hardware-attested"
ENROLLED_LABEL = "Intel TDX: key born in the sealed machine and enrolled; verify reads its AttestedSignerAccount"
TDX_LABEL = "Intel TDX: key bound into a DCAP quote; registered only if its AttestedSignerAccount exists on devnet"


def signer_pda(signer: Pubkey, program: Pubkey = VERIFIER) -> Pubkey:
    return Pubkey.find_program_address([b"attested_signer_v2", bytes(signer)], program)[0]


def report_data(signer: bytes, slot_hash: bytes, nonce: bytes, gpu_rim: bytes = bytes(32), model: bytes = bytes(32)) -> bytes:
    """tdx::expected_report_data in the verifier, byte for byte (@spec SCC-TDX-002)."""
    composite = hashlib.sha256(signer + slot_hash + gpu_rim + model).digest()
    return hashlib.sha512(struct.pack("<I", len(DOMAIN)) + DOMAIN + signer + composite + slot_hash + gpu_rim + model
                          + nonce).digest()


class _Unix(http.client.HTTPConnection):
    def __init__(self, path: Path):
        super().__init__("localhost", timeout=30)
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(30)
        self.sock.connect(self.path)


def tdx_quote(rd: bytes, sock: Path | None = None, tsm: Path | None = None) -> bytes:
    sock, tsm = sock or DSTACK, tsm or TSM
    if sock.exists():
        c = _Unix(sock)
        c.request("POST", "/GetQuote", json.dumps({"report_data": rd.hex()}), {"content-type": "application/json"})
        quote = bytes.fromhex(json.loads(c.getresponse().read())["quote"])
    elif tsm.is_dir():
        entry = Path(tempfile.mkdtemp(dir=tsm))
        try:
            (entry / "inblob").write_bytes(rd)
            quote = (entry / "outblob").read_bytes()
        finally:
            entry.rmdir()
    else:
        raise RuntimeError(f"no TDX quote source: neither {sock} nor {tsm}")
    if len(quote) < 48 or struct.unpack_from("<HHI", quote)[::2] != (4, 0x81):
        raise RuntimeError("not a v4 TDX DCAP quote")
    return quote


def read_challenge(address: str, call) -> tuple[bytes, bytes]:
    """ChallengeAccount: discriminator 8, source 1, challenge_slot 8, slot_hash 32, nonce 32, expires_slot 8, bump 1."""
    acc = call("getAccountInfo", [address, {"encoding": "base64", "commitment": "confirmed"}])["value"]
    if not acc or acc["owner"] != str(VERIFIER):
        raise RuntimeError(f"{address} is not a verifier challenge account")
    data = base64.b64decode(acc["data"][0])
    if data[8] != TDX:
        raise RuntimeError(f"{address} is not a TDX challenge")
    return data[17:49], data[49:81]


def attestation(signer: Pubkey, call, quote_out: Path = Path("records/tdx-quote.bin")) -> dict:
    """What every record says about its signing key. In tdx mode, fails rather than downgrading to no enclave."""
    base = {"signer": str(signer), "verifier_program": str(VERIFIER), "attested_signer_pda": str(signer_pda(signer))}
    mode = os.environ.get("INTENTLOCK_ENCLAVE", "").lower()
    if mode == "tdx-enrolled" or (not mode and os.environ.get("INTENTLOCK_SIGNER_URL")):
        # The chain, not the env, says whether the key is enrolled: a positive label needs a live AttestedSignerAccount.
        try:
            ok, detail = check_registered(str(signer), base, call)
        except Exception as exc:   # an unreachable chain never upgrades
            ok, detail = False, f"lookup failed: {exc}"
        if ok:
            return {"mode": "tdx", "label": ENROLLED_LABEL, **base, "platform": "Intel TDX", "on_chain": detail}
        if mode == "tdx-enrolled":   # an explicit claim without its evidence stops the run
            raise RuntimeError(f"INTENTLOCK_ENCLAVE=tdx-enrolled but {detail}")
    if mode != "tdx":
        return {"mode": "none", "label": NO_ENCLAVE, **base}
    challenge = os.environ["INTENTLOCK_TDX_CHALLENGE"]
    slot_hash, nonce = read_challenge(challenge, call)
    model = bytes.fromhex(os.environ.get("INTENTLOCK_MODEL_DIGEST", "00" * 32))
    gpu = bytes.fromhex(os.environ.get("INTENTLOCK_GPU_RIM", NO_GPU))
    rd = report_data(bytes(signer), slot_hash, nonce, gpu, model)
    quote = tdx_quote(rd)
    quote_out.parent.mkdir(parents=True, exist_ok=True)
    quote_out.write_bytes(quote)
    return {"mode": "tdx", "label": TDX_LABEL, **base, "challenge": challenge, "model_digest": model.hex(),
            "gpu_rim": gpu.hex(), "report_data": rd.hex(), "quote_sha256": hashlib.sha256(quote).hexdigest()}


def check_registered(signer: str, att: dict, call, at: tuple | None = None) -> tuple[bool, str]:
    """A live AttestedSignerAccount for this key, read with the verifier's ABI (state.rs): discriminator 8, signer 32,
    enclave_type 1, measurement 48, chip_id_hash 32, tcb 8, registered_slot 8, expires_slot 8, bump 1, expires_unix i64.
    Live means: the verifier owns it at the canonical PDA and bump, it names this key as Intel TDX, and the clock is
    inside its window (at: the record's own transaction's slot and blockTime, so an expiry after signing still passes
    and a signature before enrolment fails; else the cluster's clock now), as the verifier reads it: registered_slot <= slot <= expires_slot != 0 and
    0 <= unix_timestamp < expires_unix (a revoked record has expiry 0). No clock snapshot means unverified."""
    key = Pubkey.from_string(signer)
    pda, bump = Pubkey.find_program_address([b"attested_signer_v2", bytes(key)], VERIFIER)
    if att.get("attested_signer_pda") != str(pda):
        return False, f"record names {att.get('attested_signer_pda')}, the key's PDA is {pda}"
    acc = call("getAccountInfo", [str(pda), {"encoding": "base64", "commitment": "confirmed"}])["value"]
    data = base64.b64decode(acc["data"][0]) if acc else b""
    if not acc or acc["owner"] != str(VERIFIER) or len(data) != 154 or data[:8] != SIGNER_DISCRIMINATOR or data[145] != bump:
        return False, f"no AttestedSignerAccount at {pda}"
    registered, expires = struct.unpack_from("<QQ", data, 129)
    (expires_unix,) = struct.unpack_from("<q", data, 146)
    if at is not None:   # the record's own transaction (slot, blockTime): was the key enrolled and live when it signed?
        slot, now = at
        when = "tx"
    else:
        slot = call("getSlot", [{"commitment": "confirmed"}])
        now = call("getBlockTime", [slot]) if isinstance(slot, int) else None
        when = "cluster"
    if not (isinstance(slot, int) and isinstance(now, int)):   # no valid clock: never positive
        return False, f"unverified: no {when} clock (slot {slot}, block time {now}) to check {pda}'s expiry against"
    ok = (data[8:40] == bytes(key) and data[40] == TDX and expires != 0 and registered <= slot <= expires
          and 0 <= now < expires_unix)
    return ok, (f"{pda}: TDX measurement {data[41:73].hex()}, registered slot {registered}, expires slot {expires} "
                f"({when} slot {slot}) and unix {expires_unix} ({when} time {now})")
