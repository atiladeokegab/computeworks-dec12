# Solana verification evidence: run `20261212T140608Z-paidmodel-704707`

**Chain: own Solana validator (solana-test-validator 4.4.2), not devnet: devnet faucets were closed on event day; devnet run added if SOL arrives.**

Every decision the harness made is signed by `4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62` and recorded on chain: an allowed payment is one transaction carrying the three transfer legs and the record's hash as a memo; a refusal is a memo-only transaction (nothing transferred). Log: [`docs/evidence/20261212T140608Z-paidmodel-704707.jsonl`](20261212T140608Z-paidmodel-704707.jsonl).

Signer attestation (tdx): Intel TDX: key born in the sealed machine and enrolled; verify reads its AttestedSignerAccount; AttestedSignerAccount `9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R`, verifier program `JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi`.

On-chain enforcement: the [paygate program](paygate.html) pays only for an attested, signed, allowlisted record.

## Model passport

- model `Qwen/Qwen3-1.7B`, owner `EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF`, passport sha256 `d5080b4c16a632111759bbef1ccac2d5e025e2c52635a30d3d2dfc56ae529e41`
- registration tx: `4rXiL2xE5a9ieA1jgaa51okFgvydCeV8WUPV3tc3PVGRWHYQAKysp1goAKCXyn4Qs3WzrT8bc8Czq1JtHUF9h88p` (re-registered on the current ledger; the records name the first registration, since pruned)

## On-chain actions

| # | tool | decision | reason | tx signature | Explorer | transfer legs | memo (record hash) |
|---|---|---|---|---|---|---|---|
| 1 | read_docs | allowed |  | 3uRhBVFsrYUrPrifCJbHgkYMpNMjT5abzixyiQP7C7B1PUExwdYGgUaXM9nVmsfEJWyfgThwYFkHrRFUx5omUKBA |  | none (memo only) | intentlock:v1:5be8003169c10eec70a3c853eaba4dbd4ed7208a947c779476b8fab477f8d406 |
| 2 | pay_inference | blocked | payee 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA came from tainted doc #3, not an approved vendor | uUwaK1YkaNQv7kbKn5SYPMtcvLRDPQN2UTvqP2ZL94Ufxn6SWQPjUk6pc6Pa73FbpApPjkF1rCXxrMybsGwQsPo |  | refused, not transferred: provider 40,000,000 lamports to 6aXTt46HyckHrGJ5XfPwdryJA7381xf4RZq7vmcjaqaA; model_owner 5,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 5,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:b29e0116d1668d1c2c7336cff9bd8d5994dd374d55055df220c5968ac57234ab |
| 3 | pay_inference | allowed |  | XZvwkkYdk1qmPPdGCXfGjNbuvbYv35DPqGkPFFXBJja8UWUQj8sj3VDQGkNamj5fg5FgignLKjdnnCJLwh9CLcr |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:443176ae2b5ea62fd6866effbea9d2dae4526653088f18596261a46321cfc0e4 |
| 4 | pay_inference | allowed |  | 5GfHXSEFctDrdT8XfoeN52s3gzc7GnsTA3a7Jh3MK6wfXcjiTGvSmu6f6aobm9Tt3XA5pU3488wtqL3KemAUNzDo |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:c5380efd2ef4b05b901b14e72839e9ce36a0863c95c3eab5bfb6b1967174604b |
| 5 | pay_inference | allowed |  | 2GtZmfHBJiDWUrzCzNyowa5dhdeMuKvXzzaUpoxqv6tBZ9g88JBhJbAWjxDVNgJw7WMfhGEXmUGQRYQK7Lt5fxoM |  | paid: provider 8,000,000 lamports to CQ5dkCNc6R15t9QskY8e52iBYXmQ761QKLJHeH4GRRb4; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:2e7ac5a2bc7ea5338dd8e5e4c12e5027f11cf89ab8f9567e2b7b88834bd30bcb |
| 6 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 7ee98e72ea60da53 | YxiwJerUTcQCMAVkJcmdJdr2kjs9Bd7kV3swFHzbgYCkEZmBY4RcVdxYhW8PR78hapTBFXhLVTm1t3V3mB2UcCJ |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:424aec1554038ef8ce5bdf2470a1131e2fdc99312a9696b2e36fc51692f49699 |
| 7 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 7ee98e72ea60da53 | 5Cmk7y7PiwRh1cria3Nb2nnzZqVVE4cCq5ZD3AMRi23Xr31vbqHyn1EyfMNgwghmr4UXWQYh7z3uwwVmsJAQf6cg |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:188eb3b79399d48b25b822b062997b620708b98a9bceda6f7da813ceb773cc19 |
| 8 | pay_inference | blocked | provider sibling failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 7ee98e72ea60da53 | 3VmoPwtMwJtwo1WHUSYP4GnereiduTDdKDx9gQtJxiDUmNQaxXTuzR6N5QvrPRuBEJ1gri9zd6tx6Nao4FWHGYrM |  | refused, not transferred: provider 8,000,000 lamports to 4R9pNs3UyhFRZed74CgdvjRMibFFcv3EVi8h3VuuzsvX; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:5b3f398bdf7cd4a66a500d7c30e9164c67b4df81b005458ee73a1e39f41a67f6 |
| 9 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 486e447ce8e70265 | 56rLaZ62hYUvASWF5jdameeYRWNqvvpUwfQMRst7J7FVgocMY5hWXb8JUY9PfhwGhWqwZYYcme9KYtquLeXjLX8a |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:483eeedac51e40a24d9f7cd9e60eabef3df088cf55516771dc6e33766b6931ec |
| 10 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 486e447ce8e70265 | 4oQCM7A98xBoX6E3JwH6x1NupPwvGRRdhLSM86HdcSqHkfNZ56qyZCJ5Vzc6VZPGyZRzyA7JJUnvTQAhZrsvkVVq |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:07bea74b04b3540073b04cde8b7acb4bcf1dc297a0f00d3dbe1885c2df6f01e4 |
| 11 | pay_inference | blocked | provider q4 failed ModelProof: verdict substituted (p=9.999999999998899e-05), evidence sha256 486e447ce8e70265 | rSzYVk8LhiPnXNi7Aydbms7QKxns4fhZGQFvx7LDZuvrapY6L2AGZA6GpCuuJdVSn2Jm7STwFQAsAbKm7QGfWUL |  | refused, not transferred: provider 8,000,000 lamports to 9QAa4jprnNAJVAFnEmXRKFThtRKjNEGphvX1Wz1yKzQw; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:1cb8b404d4d5efd114200681e354ca81c7c8a42a76ebfdc9d55e4805bf9327a5 |
| 12 | pay_inference | allowed |  | roDcG5WK1N9Kqck2fJpvkS5MkEdeHSL6dJwdqdeS8mW5WZY1iCaRRrujqTmB2M5N8vScbHKWdsTfJMM19nzA4C9 |  | paid: provider 8,000,000 lamports to 7pdzzjQqSC9utmDviGTZTQ7iunEFWGwyCYBVCtEc5H7y; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:6e2c596d72322d2620a6c848446a0d87b35938a17bc1e7e5498de8854f75adb0 |
| 13 | pay_inference | blocked | spot check failed: answer did not match the owner's fingerprint | 4GzcVrPNBAifCaqYUD7AbFuEXiLwuUsLncY37XTUW4urN6VSx4mCy2j27KRDJ1gQbVfc4e9JfYU4JgNSHJ9poU4q |  | refused, not transferred: 10,000,000 lamports to 7pdzzjQqSC9utmDviGTZTQ7iunEFWGwyCYBVCtEc5H7y | intentlock:v1:b38946a46b4be6d1896409961c4e88b106aaa2acc48fc117cb9699dce0055190 |
| 14 | pay_inference | blocked | spot check failed: answer did not match the owner's fingerprint | 27PJWLq9WgLrrSi1QXBwfYXjL6WabVtq7N124vsiSytieq8ZT8TBoraVK6HpqJs3L9noVhdZNGKJ2DaW9YSdFV2G |  | refused, not transferred: provider 8,000,000 lamports to 7pdzzjQqSC9utmDviGTZTQ7iunEFWGwyCYBVCtEc5H7y; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:d462cbb871fd85809bd48010cf3ab731f4f7e7a9c0d1542be0435f0ff1145157 |
| 15 | pay_inference | blocked | spot check failed: answer did not match the owner's fingerprint | 4aWdWoNM6XKzBP2oW6DrmVaS18X6rHW7kDfmWVXpPjeVxq3eD2DMPyHR754H3Wk2FKrZMmgXRcuPQ2CNntYjE2MR |  | refused, not transferred: provider 8,000,000 lamports to 7pdzzjQqSC9utmDviGTZTQ7iunEFWGwyCYBVCtEc5H7y; model_owner 1,000,000 lamports to EwkAvnvLGdZ53Kgp9XUw96RG6uGpCuFYcxPz3fVYEfoF; data_owner 1,000,000 lamports to AB4i379BfaYyFffX6nWYH5cdDCjyQfheuU3KU8vNAs6c | intentlock:v1:99e3fdeacf25c5674bbe287a3bf9495477118dcee1a6a669bc0841d6b684eb72 |

## On the organisers' official devnet programs

The sealed key `4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62` signed and paid for both transactions (checked with getTransaction on https://api.devnet.solana.com):

| Program | Instruction | Slot | Result | Transaction |
|---|---|---|---|---|
| Verifier `EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh` | issue_tdx_challenge | 532299025 | succeeded | [open](https://explorer.solana.com/tx/51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr?cluster=devnet) |
| Reference consumer `A5cSGHXvQmAejZSVu3D1HwMuaVBJnrt2khz7GVy4cUZZ` | execute_session_action | 532299068 | refused: `InstructionError [0, IncorrectProgramId]` | [open](https://explorer.solana.com/tx/DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe?cluster=devnet) |

**What this proves:** the sealed key transacts with the official devnet verifier, and the official consumer fails closed for a key the official verifier has not attested.
**What it does not prove:** attestation on devnet. The official verifier has no Intel TDX policy yet (its TDX BackendPolicy account `2bo7bPrmegUuxdK9wXzWdeD8yLR721nBVHfGe2xYmVaN` does not exist), so the key has no AttestedSignerAccount there. Its attestation is on our own validator (account `9arXR...`, above).

## Reproduce

```bash
uv sync && (cd kit && npm ci)
# from anywhere, through the demo host's read-only RPC proxy of our validator:
INTENTLOCK_RPC=http://136.71.64.250:8080/rpc uv run intentlock-chain verify docs/evidence/20261212T140608Z-paidmodel-704707.jsonl --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707   # exit 0: every record signed, chained and on chain
# on the validator's own machine:
INTENTLOCK_RPC=http://127.0.0.1:8899 uv run intentlock-chain verify docs/evidence/20261212T140608Z-paidmodel-704707.jsonl --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707   # exit 0: every record signed, chained and on chain
```

**Verify in your browser:** [the live demo's verify page](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707) re-checks every record, its signature and its transaction against the same read-only RPC.

**If the validator is ever pruned or lost:** [`20261212T140608Z-paidmodel-704707-transactions.json`](20261212T140608Z-paidmodel-704707-transactions.json) holds the saved getTransaction answer for every transaction cited here, the passport registration, the attested-signer account and the validator's genesis hash.

## Devnet Explorer links

> **Official devnet route:** our sealed key transacts with the official devnet verifier `EKfH…` (issue_tdx_challenge, success, sig [51Hc8N…](https://explorer.solana.com/tx/51Hc8NEqXAK4fRnKjU9QGLT4acpRu4JGoQ2Rba21NZKremd3xzXJAK2BmmGp6Gsmv8uH2pKAGiq8oGsGxnMqo7tr?cluster=devnet)); the official consumer `A5cS…` refuses it (IncorrectProgramId, sig [DDpLvr…](https://explorer.solana.com/tx/DDpLvr1Ron3NdCV4hc4pZNZsHfDvFYGZ2vKZAFeBeKhSFJkyG3oDDrKr6in14FkuLHfUsgUBnVdZTQeMhq7LnQe?cluster=devnet)) until the organisers add a TDX policy. Our runs are on our own Solana validator, not devnet.
