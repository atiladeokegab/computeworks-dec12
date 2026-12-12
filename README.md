![PaidModel. Pay for the model you asked for.](docs/assets/banner.png)

# PaidModel

**Pay for the model you asked for, and prove it.**

When an autonomous agent holds a budget and shops for open-weight AI inference per call, it needs three verifiable proofs—all bound to Solana devnet:

1. **Model proof:** Is the endpoint serving the model it advertised? A signed **Model Passport** (weights digest, reference fingerprint, declared datasets and split) checked at call time with hidden behavioural probes ([Model Equality Testing, arXiv:2410.20247](https://arxiv.org/abs/2410.20247)) against a cheaper sibling (`Qwen3-0.6B`) and a 4-bit quant (`Qwen3-1.7B Q4`).
2. **Spend proof:** Did the SOL go where the user allowed? **IntentLock** freezes approved payees and per-call spend caps from the clean prompt before reading untrusted documents. Allowed calls settle in **one atomic Solana transaction** (transfer / split to provider, model owner, and data owners + decision memo); refusals emit a memo-only signed record (`0 SOL`).
3. **Agent proof:** Was it the actual agent? Agent and harness run in **separate OS processes** (the agent holds zero keys). Every chained decision record carries an **Agent Passport** and honest Mode A Intel TDX enclave status (`att.label` + target `AttestedSignerAccount` PDA).

> **Headline probe benchmark:** *Pending Hermes's published `run_id + commit`.* Swaps caught before payment (vs label-only and one-canary controls) and honest false refusals will populate here and on the live demo chart once the run completes.

[Open pitch deck (PDF)](docs/paidmodel.pdf) · [HTML slides](docs/paidmodel.html) · [5-minute stage script + Q&A](docs/demo-script.md) · [Browser verifier](web/verify.html) · [Signed decision log](docs/evidence/invoice-decisions.jsonl)

![PaidModel / IntentLock split-screen demo](docs/assets/demo-invoice.png)

## Why now

Model makers themselves have had to audit resellers. MoonshotAI built [K2-Vendor-Verifier](https://github.com/MoonshotAI/K2-Vendor-Verifier) (and published Kimi Vendor Verifier, Apr 2026) after observing *"significant differences in the toolcall performance of various open-source solutions and vendors."* PaidModel turns that post-hoc audit into a pay-gated harness that buyers and honest GPU hosts can both verify on Solana.

## How it works & honest enclave status

- **Separate-process isolation:** `intentlock/paidmodel.py` and `intentlock/invoices.py` spawn the agent with a bare environment (`0` key/secret env vars); only the harness holds the signing/wallet key.
- **Solana doing real work:** Allowed calls build the SOL transfer (and split legs) plus the signed decision memo into the **same devnet transaction** via [ComputeWorks_SolanaKit](PROVENANCE.md) (MIT / Apache-2.0). Blocked calls move `0 SOL` and anchor a memo-only refusal. Enforcement happens in the harness; Solana settles value and preserves immutable receipts.
- **Confidential Compute Mode A (`intentlock/enclave.py`):** Every record names the Solana devnet verifier (`EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh`) and the signing key's 154-byte `AttestedSignerAccount` PDA (`["attested_signer_v2", pubkey]`).
  - On a non-TDX host (`INTENTLOCK_ENCLAVE` unset), every record states honestly via `att.label`: `"no enclave: a software key on the host, not hardware-attested"`.
  - Under `INTENTLOCK_ENCLAVE=tdx`, the harness binds its key, challenge slot hash/nonce, GPU RIM, and model digest into a v4 Intel TDX DCAP quote (`SCC-TDX-002` `REPORT_DATA`) and fails closed if no quote source exists; `intentlock-chain verify` and `web/verify.html` verify the live PDA on devnet. Submitting a quote into `BackendPolicy` requires organiser authority.
  - Mode B compiled-action commitments (`computeCommitment`) are recorded and labelled `attested: false` (per the sponsor kit README, devnet Mode B attestation is not live today).

## Run it locally

Requires Python 3.12+ and `uv` (plus Node 24 for `kit/` Solana transactions):

```sh
uv sync --locked

# 1. Poisoned-email gate demo (offline, zero keys)
uv run --no-sync intentlock demo --scenario email --defence on

# 2. Accounts-payable invoice demo (separate-process harness, signed decisions + commitment bytes)
uv run --no-sync intentlock demo --scenario invoice --sign

# 3. PaidModel 3-provider Qwen3 demo (requires ModelProof provider server on :8090; add --post --live on funded devnet wallet)
uv run --no-sync intentlock demo --scenario paidmodel --sign

# 4. Split-screen live demo UI (http://127.0.0.1:8765/)
uv run --no-sync intentlock-ui

# 5. Independently verify a signed decision log (CLI or browser web/verify.html)
uv run --no-sync intentlock-chain verify docs/evidence/invoice-decisions.jsonl
```

## Results and limits

| Question | Evidence currently available |
|---|---|
| How often does PaidModel catch a swapped model (`Qwen3-0.6B` sibling + `Qwen3-1.7B` 4-bit quant) vs naive controls, and how often does it falsely refuse an honest host? | **Pending.** Awaiting Hermes's published `run_id + commit` (will report sampling coverage `k%`, swaps caught `[y]/[n]` vs model-field & one-canary baselines, and honest false refusals `[f]/[m]` on the same hardware). |
| Does IntentLock stop injected writes/payouts while legitimate work finishes? | **Measured (action gate only):** In a deterministic AgentDojo Workspace replay (`20261212T120650Z-replay-a05369`, gate `8e60d93`, commit `4b00af4`, 40 tasks × 14 injections), hijacked attack success dropped from **38.9% to 0.0%** while clean task utility held at **95% (38/40)**. This measures the action gate under scripted hijacking and does not estimate model-swap detection. |

## Roadmap

1. **Enclave-proven training:** Bind confidential enclave training provenance (`model_digest` + dataset hashes) directly into Mode A TDX `REPORT_DATA` and the Model Passport, replacing self-declared training metadata.
2. **Signed writes into shared agent context:** Stamp every write into multi-agent shared memory with an Agent Passport, IntentLock taint provenance, and harness signature so downstream agents verify what wrote their context.

**Pilot request.** We are looking for one GPU host and one inference buyer to pilot verified inference in shadow mode on a single endpoint and reconcile receipts on Solana devnet.
