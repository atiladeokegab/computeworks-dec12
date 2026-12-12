"""paygate on the local validator: one PASS and the FAIL cases, each a real transaction.

    python paygate/test_paygate.py --demo <demo program id> --prod <prod program id> --payer <keypair.json>

The demo build (feature test-signer) registers its own TEST signer: an enforcement demo with a test signer;
production uses the TDX-attested key (AttestedSignerAccount owned by the verifier JfLi...).
FAIL transactions are sent with skipPreflight so they land on chain with a signature. Exit 1 if any case
does not behave as expected. Prints JSON evidence.
"""
import argparse, base64, hashlib, json, os, struct, sys, time, urllib.request

from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message
from solders.pubkey import Pubkey
from solders.transaction import Transaction

RPC = os.environ.get("PAYGATE_RPC", "http://127.0.0.1:8899")
assert "127.0.0.1" in RPC or "localhost" in RPC, "local validator only"
SYSTEM = Pubkey.from_string("11111111111111111111111111111111")
IXS = Pubkey.from_string("Sysvar1nstructions1111111111111111111111111")
ED25519 = Pubkey.from_string("Ed25519SigVerify111111111111111111111111111")
VERIFIER = Pubkey.from_string("JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi")
TDX_PDA = Pubkey.from_string("9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R")
ERR = {1: "BadInstruction", 2: "BadAllowlist", 3: "WrongPayee", 4: "OverCap", 5: "NotAttested",
       6: "AttestationExpired", 7: "NoSignature", 8: "WrongSigner", 9: "WrongMessage", 10: "AlreadyPaid"}


def rpc(method, *params):
    req = urllib.request.Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}).encode(),
                                 {"Content-Type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=30))
    if "error" in out:
        raise RuntimeError(out["error"])
    return out["result"]


def balance(k):
    return rpc("getBalance", str(k), {"commitment": "confirmed"})["value"]


def send(payer, ixs, signers=()):
    bh = Hash.from_string(rpc("getLatestBlockhash", {"commitment": "confirmed"})["value"]["blockhash"])
    tx = Transaction([payer, *signers], Message(ixs, payer.pubkey()), bh)
    sig = rpc("sendTransaction", base64.b64encode(bytes(tx)).decode(), {"encoding": "base64", "skipPreflight": True})
    for _ in range(60):
        st = rpc("getSignatureStatuses", [sig])["value"][0]
        if st and st.get("confirmationStatus") in ("confirmed", "finalized"):
            return sig, st["err"]
        time.sleep(0.5)
    raise RuntimeError(f"not confirmed {sig}")


def ed25519_ix(kp, message):
    sig = bytes(kp.sign_message(message))
    # 1 signature; offsets: sig, sig_ix, pubkey, pubkey_ix, msg, msg_len, msg_ix (u16::MAX = this instruction)
    head = struct.pack("<BBHHHHHHH", 1, 0, 48, 0xFFFF, 16, 0xFFFF, 112, len(message), 0xFFFF)
    return Instruction(ED25519, head + bytes(kp.pubkey()) + sig + message, [])


def pda(seeds, program):
    return Pubkey.find_program_address(seeds, program)[0]


def custom_code(err):
    try:  # instruction 1 is paygate; instruction 0 is the Ed25519 precompile
        return err["InstructionError"][1]["Custom"] if err["InstructionError"][0] == 1 else None
    except (TypeError, KeyError, IndexError):
        return None


class Gate:
    def __init__(self, program, payer):
        self.program, self.payer = program, payer

    def register_test_signer(self, kp):
        slot = rpc("getSlot", {"commitment": "confirmed"})
        acc = pda([b"attested_signer_v2", bytes(kp.pubkey())], self.program)
        data = bytes([2]) + bytes(kp.pubkey()) + struct.pack("<Q", slot + 200_000)
        sig, err = send(self.payer, [Instruction(self.program, data, [
            AccountMeta(self.payer.pubkey(), True, True), AccountMeta(acc, False, True), AccountMeta(SYSTEM, False, False)])])
        assert err is None, (sig, err)
        return acc

    def allowlist(self, payees, cap):
        task = hashlib.sha256(os.urandom(16)).digest()
        acc = pda([b"allowlist", task], self.program)
        data = bytes([0]) + task + b"".join(bytes(p) for p in payees) + struct.pack("<Q", cap)
        sig, err = send(self.payer, [Instruction(self.program, data, [
            AccountMeta(self.payer.pubkey(), True, True), AccountMeta(acc, False, True), AccountMeta(SYSTEM, False, False)])])
        assert err is None, (sig, err)
        return acc

    def pay(self, allowlist, attested, payees, amounts, record_hash, sign_with, signed_msg=None, corrupt=False):
        ed = ed25519_ix(sign_with, signed_msg or record_hash)
        if corrupt:
            d = bytearray(bytes(ed.data)); d[60] ^= 1
            ed = Instruction(ED25519, bytes(d), [])
        data = bytes([1]) + struct.pack("<QQQ", *amounts) + record_hash
        metas = [AccountMeta(self.payer.pubkey(), True, True), AccountMeta(allowlist, False, False),
                 AccountMeta(attested, False, False), *[AccountMeta(p, False, True) for p in payees],
                 AccountMeta(pda([b"paid", record_hash], self.program), False, True),
                 AccountMeta(IXS, False, False), AccountMeta(SYSTEM, False, False)]
        before = [balance(p) for p in payees]
        sig, err = send(self.payer, [ed, Instruction(self.program, data, metas)])
        moved = [balance(p) - b for p, b in zip(payees, before)]
        return {"tx": sig, "err": err, "error_name": ERR.get(custom_code(err)), "lamports_moved": moved}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", required=True); ap.add_argument("--prod"); ap.add_argument("--payer", required=True)
    a = ap.parse_args()
    payer = Keypair.from_json(open(a.payer).read())
    demo = Gate(Pubkey.from_string(a.demo), payer)
    tester = Keypair()
    attested = demo.register_test_signer(tester)
    payees = [Keypair().pubkey() for _ in range(3)]  # shop, model owner, data owner
    amounts = (8_000_000, 1_000_000, 1_000_000)  # 0.008 / 0.001 / 0.001 SOL
    allow = demo.allowlist(payees, cap=10_000_000)
    record = json.dumps({"schema": "intentlock.decision/v1", "decision": "allowed", "tool": "pay_inference",
                         "amounts": amounts, "nonce": os.urandom(8).hex()}, sort_keys=True).encode()
    rh = hashlib.sha256(record).digest()
    outsider = Keypair()
    cases = {}
    cases["pass"] = demo.pay(allow, attested, payees, amounts, rh, tester)
    cases["fail_wrong_payee"] = demo.pay(allow, attested, [payees[0], payees[1], Keypair().pubkey()], amounts,
                                         hashlib.sha256(record + b"2").digest(), tester)
    rh3 = hashlib.sha256(record + b"3").digest()
    cases["fail_non_attested_signer"] = demo.pay(allow, pda([b"attested_signer_v2", bytes(outsider.pubkey())], demo.program),
                                                 payees, amounts, rh3, outsider)
    cases["fail_unattested_key_with_attested_pda"] = demo.pay(allow, attested, payees, amounts, rh3, outsider)
    cases["fail_bad_signature"] = demo.pay(allow, attested, payees, amounts, rh3, tester, corrupt=True)
    cases["fail_signature_over_other_record"] = demo.pay(allow, attested, payees, amounts, rh3, tester, signed_msg=rh)
    cases["fail_over_cap"] = demo.pay(allow, attested, payees, (9_000_000, 1_000_000, 1_000_000), rh3, tester)
    cases["fail_replay"] = demo.pay(allow, attested, payees, amounts, rh, tester)
    want = {"pass": None, "fail_wrong_payee": "WrongPayee", "fail_non_attested_signer": "NotAttested",
            "fail_unattested_key_with_attested_pda": "WrongSigner", "fail_bad_signature": "precompile",
            "fail_signature_over_other_record": "WrongMessage", "fail_over_cap": "OverCap", "fail_replay": "AlreadyPaid"}
    if a.prod:  # the production build trusts only the TDX verifier's accounts
        prod = Gate(Pubkey.from_string(a.prod), payer)
        pallow = prod.allowlist(payees, cap=10_000_000)
        cases["prod_fail_test_signer_not_tdx"] = prod.pay(pallow, attested, payees, amounts, rh3, tester)
        cases["prod_fail_real_tdx_pda_wrong_key"] = prod.pay(pallow, TDX_PDA, payees, amounts, rh3, tester)
        want |= {"prod_fail_test_signer_not_tdx": "NotAttested", "prod_fail_real_tdx_pda_wrong_key": "WrongSigner"}
    ok = True
    for name, c in cases.items():
        w = want[name]
        if w is None:
            good = c["err"] is None and c["lamports_moved"] == list(amounts)
        elif w == "precompile":
            good = c["err"] is not None and c["error_name"] is None and c["lamports_moved"] == [0, 0, 0]
        else:
            good = c["error_name"] == w and c["lamports_moved"][:2] == [0, 0] and all(m == 0 for m in c["lamports_moved"])
        c["expected"] = w or "paid"
        c["ok"] = good
        ok &= good
    print(json.dumps({"rpc": RPC, "demo_program": a.demo, "prod_program": a.prod, "test_signer": str(tester.pubkey()),
                      "test_signer_pda": str(attested), "allowlist": str(allow), "payees": [str(p) for p in payees],
                      "record_sha256": rh.hex(), "cases": cases, "all_ok": ok}, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
