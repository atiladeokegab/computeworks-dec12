# The sealed signer

This directory holds the code that runs inside the Intel TDX machine `pm-tdx`, which hosts the public demo. It is copied
here byte for byte. On 12 Dec 2026 the SHA-256 of `signer.py`, `cc.py` and `payees.json` on the machine matched these
files:

| File | SHA-256 |
|---|---|
| `signer.py` | `b37b684a…` |
| `cc.py` | `382980ec…` |
| `payees.json` | `7eea3110…` |

Check them yourself with `sha256sum signer/*`. **This is a demo signer, not production custody.**

## How the key is born inside and attested

1. `vm-enrol.sh keygen` runs `cc.py keygen` as root inside the TD. It writes a new ed25519 workload key, readable only by
   root (mode 600), and prints only the public key. The secret half never leaves the machine and is not in this repo.
   The key is `4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62`.
2. `vm-enrol.sh enrol ALT` (the `enrol()` function in `cc.py`) does four things:
   - asks the verifier program for a challenge (a slot hash and a nonce);
   - gets an Intel TDX DCAP quote from the TD's own configfs-tsm, with that key, challenge, GPU RIM and model digest
     bound into its REPORTDATA;
   - sends `verify_tdx_qe_report` (with a secp256r1 check of the PCK signature);
   - sends `verify_tdx_quote`, signed by the workload key itself.
3. The verifier, our copy of `solana-confidential-compute-verifier` (program `JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi`),
   checks the quote against its BackendPolicy and writes an AttestedSignerAccount at the PDA
   `9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R` (seeds `attested_signer_v2` and the key). The BackendPolicy pins the
   PCK, the QE identity, the TD measurement and the GPU RIM. The account stores Intel TDX (type 5), the measurement,
   registered slot 2148 and expires slot 218148.
4. `CC_RPC=http://136.71.64.250:8080/rpc uv run python cc.py show 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62` decodes that account
   through the public demo's read-only RPC. So do `web/verify.html` and `intentlock-chain verify`: they label the key
   from this account, not from what a record says.

This ran on **our own Solana validator, not devnet**. The organisers' devnet verifier has no TDX policy yet (see
`../SECURITY.md`).

## What runs in the TD

`signer.py` serves only on 127.0.0.1:8555. The host reaches it over an SSH tunnel and must send a bearer token.
`signer.py` creates that token at first start (mode 600, never printed, not in this repo). It is started as root with:

```
sudo systemd-run --unit pm-signer --property Restart=on-failure .venv/bin/python signer.py
```

It reads `$PM_SIGNER_DIR` (default `/root/paidmodel`), which holds `workload.json` (the key), `payees.json` and
`signer.token`. Only `payees.json` is public, and it is here.

| Request | Result |
|---|---|
| `GET /pubkey` | The public key |
| `POST /sign` with a canonical JSON object (sorted keys, no spaces), i.e. a decision record | Signed |
| `POST /sign` with a legacy or v0 transaction message that passes every rule below | Signed |
| Anything else | 403 with the reason. A missing or wrong token gets 401 |

The rules a transaction message must pass:

- **Fee payer** is this key.
- **Payee allowlist** (`payees.json`): System transfers from this key only, and only to the six manifest wallets. These
  are the PaidModel providers honest, sibling, q4 and sneaky, plus the passport's model owner and data owner.
- **Cap:** the transfers in one message total at most `max_lamports` = 10,000,000 (0.01 SOL, one call's price).
- **Program allowlist:** System transfer, Memo (both program ids, `MemoSq4…` and `Memo4c2p…`) and ComputeBudget
  (a unit limit, or a unit price of at most 1,000,000 micro-lamports per CU, so the fee cannot drain the key). Nothing
  else is allowed, and lookup tables are refused.

**Honest limit:** a sign-anything endpoint is an oracle. These rules narrow it, they do not make it safe. Anyone holding
the token can still pay a listed payee up to the cap per message.

## Self-test

```
cd signer && uv run python test_signer.py      # prints "signer policy OK"
cd signer && uv run python test_hashsign.py    # prints "hashsign OK"
```

`hashsign.py` is the signer for paygate. It is not deployed: the TD still runs `signer.py`. It gives every reply
`signer.py` gives, byte for byte, and adds one thing. A signed canonical record also gets `record_sha256_signature`,
an ed25519 signature over the record's 32-byte sha256, small enough for an Ed25519 precompile instruction in a
transaction. `test_hashsign.py` runs both servers on loopback and checks that their replies match. It also checks that
the new signature verifies over the hash and over nothing else, and that `signer.py` still has the measured sha256
`b37b684a…`.

It asserts these cases:

- **Signed:** a canonical record, a memo (old id), a transfer plus a memo (new id), and two transfers at exactly the cap.
- **Refused:**
  - non-canonical JSON (keys not sorted, or with spaces);
  - an unknown payee;
  - one lamport over the cap;
  - another fee payer;
  - an unknown program;
  - garbage bytes.

The live signer gave the same answers on 12 Dec:

| Request | Result |
|---|---|
| No token | 401 |
| Unknown payee | 403 |
| sneaky over the cap | 403 |
| A fake memo program | 403 |
| sneaky at 0.01 SOL | 200 |
| Old and new memo, each with a transfer | 200 |

Our own code. The verifier program it enrols with is upstream `solana-foundation/confidential-compute` at 6d20bff
(Apache-2.0), deployed with only its program id changed.
