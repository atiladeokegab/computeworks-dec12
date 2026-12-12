"""Offline self-check of the demo signer's policy. Run: uv run python test_signer.py"""
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.keypair import Keypair
from solders.message import Message, MessageV0, to_bytes_versioned
from solders.pubkey import Pubkey
from solders.system_program import TransferParams, transfer
import signer

me, payee, evil = Keypair(), Pubkey.new_unique(), Pubkey.new_unique()
P, CAP, H = {payee}, 10_000_000, Hash.default()
pay = lambda to, n: transfer(TransferParams(from_pubkey=me.pubkey(), to_pubkey=to, lamports=n))
memo = Instruction(signer.MEMO, b"intentlock:abc", [AccountMeta(me.pubkey(), True, True)])
legacy = lambda *ixs: bytes(Message.new_with_blockhash(list(ixs), me.pubkey(), H))
v0 = lambda *ixs: to_bytes_versioned(MessageV0.try_compile(me.pubkey(), list(ixs), [], H))
ok = lambda raw: signer.check(raw, me.pubkey(), P, CAP)

assert ok(b'{"agent":"x","decision":"allowed"}') is None
assert ok(b'{"decision":"allowed","agent":"x"}')                     # keys not sorted
assert ok(b'{"agent": "x"}')                                          # spaces
assert ok(legacy(memo)) is None
assert ok(v0(pay(payee, 1), Instruction(signer.MEMO_NEW, b"x", []))) is None  # kit memo >=0.16 id
assert ok(v0(pay(payee, 6_000_000), pay(payee, 4_000_000), memo)) is None
assert ok(legacy(pay(evil, 1)))                                       # payee not in manifest
assert ok(v0(pay(payee, 6_000_000), pay(payee, 4_000_001)))          # over the cap
other = Keypair()
assert ok(bytes(Message.new_with_blockhash([pay(payee, 1)], other.pubkey(), H)))   # someone else pays the fee
assert ok(legacy(Instruction(Pubkey.new_unique(), b"", [])))         # unknown program
assert ok(b"\x00garbage")
print("signer policy OK")
