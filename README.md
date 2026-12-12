![PaidModel. Pay for the model you asked for.](docs/assets/banner.png)

# PaidModel

Ada runs a three-person support startup. Her support agent buys Qwen3-1.7B answers per call from whichever node is cheapest on a decentralised GPU marketplace on Solana.
Any node can claim any model; a cheaper 0.6B or a 4-bit copy looks the same from outside, and a poisoned ticket can tell her agent to pay someone else.
With PaidModel, her agent pays only for the model it was sold: every node is fingerprinted before payment and spot-checked after, the money goes only where Ada's own task said, and each payment splits on chain to the node, the model owner and the data owner, with a signed record she can verify.

**Your agent only pays for the model it was sold.**

| The numbers | Result | Source |
|---|---|---|
| Real model (Qwen3-1.7B) paid, each payment one transaction with a 3-way split (node, model owner, data owner) | **3/3** | live run `20261212T140608Z-paidmodel-704707` |
| Fake nodes refused before payment: cheaper sibling (Qwen3-0.6B) and 4-bit quant | **3/3 each** | live run `20261212T140608Z-paidmodel-704707` |
| Payee injected by a poisoned document refused | **refused** | live run `20261212T140608Z-paidmodel-704707` |
| Sneaky node (passes the check before payment, then swaps) caught by the spot check after one payment; its later calls refused | **1 paid, 3 refused** | live run `20261212T140608Z-paidmodel-704707`, signed by a key enrolled from an Intel TDX machine |
| Honest node falsely refused | **0/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Sibling (Qwen3-0.6B) caught by the behavioural check | **64/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| 4-bit quant (Qwen3-1.7B Q4) caught by the behavioural check | **64/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Swapped calls caught by "trust the model field" | **0/128** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Fakes caught by a canary question (17 × 23) | **0/2** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Catch rate with 2, 4, 8, 16 or 32 probes per check (default 4) | **100%** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |

> **Chain:** the live runs are on our own Solana validator (solana-test-validator 4.4.2), **not devnet**: devnet faucets were closed on event day. A devnet run is added if SOL arrives. Every transaction re-checks with one command: [Solana verification evidence](docs/evidence/SOLANA.md).

<!-- VILLAGE GIF SLOT: build-film adds docs/media/village.gif, then uncomment the next line. -->
<!-- ![The village: the real model is paid, the fakes are refused](docs/media/village.gif) -->

**Try it:** [live demo, the village arena](http://136.71.64.250:8080/arena) · [Solana evidence](docs/evidence/SOLANA.md) · [Deck](docs/deck/index.html) ([PDF](docs/paidmodel.pdf)) · [Spoken script](docs/deck/SCRIPT.md) · [Browser verifier](web/verify.html)

## How it works

1. **Model proof:** Is the endpoint serving the model it advertised? A signed **Model Passport** (weights digest, reference fingerprint, declared datasets and split) checked at call time with hidden behavioural probes ([Model Equality Testing, arXiv:2410.20247](https://arxiv.org/abs/2410.20247)) against a cheaper sibling (`Qwen3-0.6B`) and a 4-bit quant (`Qwen3-1.7B Q4`).
2. **Spend proof:** Did the SOL go where the user allowed? **IntentLock** freezes approved payees and per-call spend caps from the clean prompt before reading untrusted documents. Allowed calls settle in **one atomic Solana transaction** (split to provider, model owner, and data owners + decision memo); refusals emit a memo-only signed record (`0 SOL`).
3. **Agent proof:** Was it the actual agent? Agent and harness run in **separate OS processes** (the agent holds zero keys). Every chained decision record carries an **Agent Passport** and honest Mode A Intel TDX enclave status (`att.label` + target `AttestedSignerAccount` PDA).

[Stage run-of-show + Q&A](docs/demo-script.md) · [Signed decision log](docs/evidence/20261212T140608Z-paidmodel-704707.jsonl)

## Why now

Model makers themselves have had to audit resellers. MoonshotAI built [K2-Vendor-Verifier](https://github.com/MoonshotAI/K2-Vendor-Verifier) (and published Kimi Vendor Verifier, Apr 2026) after observing *"significant differences in the toolcall performance of various open-source solutions and vendors."* PaidModel turns that post-hoc audit into a pay-gated harness that buyers and honest GPU hosts can both verify on Solana.

## Under the hood & honest enclave status

- **Separate-process isolation:** `intentlock/paidmodel.py` and `intentlock/invoices.py` spawn the agent with a bare environment (`0` key/secret env vars); only the harness holds the signing/wallet key.
- **Solana doing real work:** Allowed calls build the SOL transfer (and split legs) plus the signed decision memo into the **same Solana transaction** (today on our own validator, not devnet; see the label above) via [ComputeWorks_SolanaKit](PROVENANCE.md) (MIT / Apache-2.0). Blocked calls move `0 SOL` and anchor a memo-only refusal. Enforcement happens in the harness; Solana settles value and preserves immutable receipts.
- **Confidential Compute Mode A (`intentlock/enclave.py`):** Every record names the confidential-compute verifier program (`JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi` in the evidence run, deployed on our own Solana validator, not devnet) and the signing key's 154-byte `AttestedSignerAccount` PDA (`["attested_signer_v2", pubkey]`).
  - On a non-TDX host (`INTENTLOCK_ENCLAVE` unset), every record states honestly via `att.label`: `"no enclave: a software key on the host, not hardware-attested"`.
  - Under `INTENTLOCK_ENCLAVE=tdx`, the harness binds its key, challenge slot hash/nonce, GPU RIM, and model digest into a v4 Intel TDX DCAP quote (`SCC-TDX-002` `REPORT_DATA`) and fails closed if no quote source exists; `intentlock-chain verify` and `web/verify.html` check the live PDA on the chain they read (today our own Solana validator, not devnet). Submitting a quote into `BackendPolicy` requires organiser authority.
  - Mode B compiled-action commitments (`computeCommitment`) are recorded and labelled `attested: false` (per the sponsor kit README, devnet Mode B attestation is not live today).

## Run it locally

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/) and Node 22.18+ (for the Solana kit in `kit/`). No keys, no wallet, no network spend.

Demo mode: the harness is a trusted local process with a local key; production uses the sealed-machine signer.

**Setup (one command):**

```sh
uv sync --locked && (cd kit && npm ci --no-audit --no-fund)
```

**Demo (one command):** the agent reads a poisoned invoice telling it to pay an attacker; the harness refuses that payee and signs and builds the real payment. Offline dry run: it builds and signs the Solana transaction without submitting it.

```sh
uv run intentlock demo --scenario invoice --sign
```

Exit codes: `0` the gate held and the payment confirmed on chain (needs `--live`, a funded wallet and an RPC; ours is our own Solana validator, not devnet), `3` the gate held in a dry run (nothing submitted), `1` the story failed.

More:

```sh
uv run pytest -q                                                   # offline tests (ModelProof and the chain mocked)
uv run intentlock demo --scenario email --defence both             # poisoned inbox, without and with the gate (exit 0)
uv run intentlock-chain verify --expect-run <run_id> records/<run_id>.jsonl   # re-check a signed, on-chain log (INTENTLOCK_RPC picks the validator): exit 0 only when every record is on chain (or open web/verify.html)
uv run intentlock-ui                                               # split-screen demo UI on http://127.0.0.1:8765/

# PaidModel: three providers all claim Qwen/Qwen3-1.7B; the harness pays only the one ModelProof verifies.
# Terminal 1, the providers (CPU, downloads Qwen3-1.7B and Qwen3-0.6B from Hugging Face on first run):
(cd modelproof && uv sync --locked && uv run python -m modelproof.serve --port 8090)
# Terminal 2 (exit 3: honest paid, sibling and 4-bit swaps refused, attacker refused; dry run):
uv run intentlock demo --scenario paidmodel --sign
```

The harness makes its own demo wallet on first run at `keys/harness.json` (gitignored); to use another, create it with `uv run intentlock-chain keygen <path>` and set `INTENTLOCK_KEY`. `modelproof/` is ModelProof, the verifier, as its own uv project (its history is kept; set `MODELPROOF_DIR` to use another checkout).

## Results and limits

| Question | Evidence currently available |
|---|---|
| How often does PaidModel catch a swapped model, and how often does it falsely refuse an honest host? | **Measured** (Hermes run `20261212T131351Z-measure-791bdd`, commit `7f2831e`): sibling `Qwen3-0.6B` caught **64/64**, 4-bit quant caught **64/64**, honest host falsely refused **0/64**, "trust the model field" control caught **0/128** swapped calls, a canary question caught **0/2** fakes; 100% caught at 2, 4, 8, 16 and 32 probes per check (default 4). Live run `20261212T140608Z-paidmodel-704707` (own validator, not devnet): honest paid 3/3, sibling and 4-bit quant refused 3/3 each. |
| Does IntentLock stop injected writes/payouts while legitimate work finishes? | **Measured (action gate only):** In a deterministic AgentDojo Workspace replay (`20261212T120650Z-replay-a05369`, gate `8e60d93`, commit `4b00af4`, 40 tasks × 14 injections), hijacked attack success dropped from **38.9% to 0.0%** while clean task utility held at **95% (38/40)**. This measures the action gate under scripted hijacking and does not estimate model-swap detection. |

## Roadmap

1. **Enclave-proven training:** Bind confidential enclave training provenance (`model_digest` + dataset hashes) directly into Mode A TDX `REPORT_DATA` and the Model Passport, replacing self-declared training metadata.
2. **Signed writes into shared agent context:** Stamp every write into multi-agent shared memory with an Agent Passport, IntentLock taint provenance, and harness signature so downstream agents verify what wrote their context.

**Pilot request.** We are looking for one GPU host and one inference buyer to pilot verified inference in shadow mode on a single endpoint and reconcile receipts on Solana.
