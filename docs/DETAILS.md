# PaidModel: the full write-up

The short version is the [README](../README.md). This page keeps the long detail: the measured numbers, how each part works, the production plan, the security summary and how to run everything locally.

Ada runs a three-person support startup. Her support agent buys Qwen3-1.7B answers per call from whichever node is cheapest on a decentralised GPU marketplace on Solana.
Any node can claim any model; a cheaper 0.6B or a 4-bit copy looks the same from outside, and a poisoned ticket can tell her agent to pay someone else.
With PaidModel, her agent pays only for the model it was sold: every node is fingerprinted before payment and spot-checked after, the money goes only where Ada's own task said, and each payment splits on chain to the node, the model owner and the data owner, with a signed record she can verify.

**Your agent only pays for the model it was sold.**

| The numbers | Result | Source |
|---|---|---|
| Real model (Qwen3-1.7B) paid, each payment one transaction with a 3-way split (node, model owner, data owner) | **3/3** | live run `20261212T140608Z-paidmodel-704707` |
| Fake nodes refused before payment: cheaper sibling (Qwen3-0.6B) and 4-bit quant | **3/3 each** | live run `20261212T140608Z-paidmodel-704707` |
| Payee injected by a poisoned document refused | **refused** | live run `20261212T140608Z-paidmodel-704707` |
| Sneaky node (passes the check before payment, then swaps) caught by the spot check after one payment; its later calls refused | **paid once, then caught: 1 hidden-check refusal, 2 blocked (3 calls)** | live run `20261212T140608Z-paidmodel-704707`, signed by a key enrolled from an Intel TDX machine |
| Honest node falsely refused | **0/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Sibling (Qwen3-0.6B) caught by the behavioural check | **64/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| 4-bit quant (Qwen3-1.7B Q4) caught by the behavioural check | **64/64** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Swapped calls caught by "trust the model field" | **0/128** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Fakes caught by a canary question (17 × 23) | **0/2** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |
| Catch rate with 2, 4, 8, 16 or 32 probes per check (default 4) | **100%** | Hermes run `20261212T131351Z-measure-791bdd` (commit `7f2831e`, `summary.json`) |

> **Chain:** the live runs are on our own Solana validator (solana-test-validator 4.4.2), **not devnet**: devnet faucets were closed on event day. The organisers' official devnet programs are covered in [the README's devnet section](../README.md#on-the-organisers-official-devnet-programs). Every transaction re-checks with one command: [Solana verification evidence](evidence/SOLANA.md).

<!-- VILLAGE GIF SLOT: build-film adds docs/media/village.gif, then uncomment the next line. -->
<!-- ![The village: the real model is paid, the fakes are refused](media/village.gif) -->

**Try it:** [live demo, the village arena](http://136.71.64.250:8080/arena) · [Solana evidence](evidence/SOLANA.md) · [Deck](deck/index.html) ([PDF](paidmodel.pdf)) · [Spoken script](deck/SCRIPT.md) · [Verify in your browser](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707) · [Verify with the CLI](#verify-it-yourself-one-command-any-laptop-with-uv)

## How it works

1. **Model proof:** Is the endpoint serving the model it advertised? A signed **Model Passport** (weights digest, reference fingerprint, declared datasets and split) checked at call time with hidden behavioural probes ([Model Equality Testing, arXiv:2410.20247](https://arxiv.org/abs/2410.20247)) against a cheaper sibling (`Qwen3-0.6B`) and a 4-bit quant (`Qwen3-1.7B Q4`).
2. **Spend proof:** Did the SOL go where the user allowed? **IntentLock** freezes approved payees and per-call spend caps from the clean prompt before reading untrusted documents. Allowed calls settle in **one atomic Solana transaction** (split to provider, model owner, and data owners + decision memo); refusals emit a memo-only signed record (`0 SOL`).
3. **Agent proof:** Was it the actual agent? Agent and harness run in **separate OS processes** (the agent holds zero keys). Every chained decision record carries an **Agent Passport** and honest Mode A Intel TDX enclave status (`att.label` + target `AttestedSignerAccount` PDA).

[Stage run-of-show + Q&A](demo-script.md) · [Signed decision log](evidence/20261212T140608Z-paidmodel-704707.jsonl)

## Who it is for

- **Ada, and teams like hers:** a small company whose agent buys inference per call and cannot inspect the machine that answers.
- **Agent builders** who buy open-weight inference on decentralised GPU marketplaces on Solana, where any node can claim any model.
- **The marketplaces themselves,** as their trust layer: honest nodes get paid, and a swapped model is refused before money moves.

## How it runs in production

PaidModel is a drop-in payment gate between an agent and its wallet. Each paid call goes through four steps:

1. **Fingerprint before the first payment:** hidden behavioural probes check that the node serves the model it claims.
2. **Spot checks after:** some paid calls are secretly probes; one failure stops all payment to that node for the run.
3. **A sealed signer:** the key that pays lives inside an Intel TDX machine. It pays only approved payees, up to the per-call cap, and only with System transfer, Memo and ComputeBudget instructions.
4. **On-chain receipts:** every decision, paid or refused, is signed, chained to the one before it, and its hash is posted on Solana.

What changes from this demo to production:

- payments in mainnet SOL or USDC instead of our own validator;
- the signer attested on the organisers' official verifier, once it has a TDX policy (today our key is enrolled on our own copy of the verifier, `JfLi...`);
- private probe pools that rotate, instead of the public reference probes.

## Try it yourself

- **[The live village](http://136.71.64.250:8080/arena):** watch the real model get paid and the fakes get refused. Its **Try to trick it** box takes your own poisoned text (max 500 characters, rate-limited) and shows the gate's decision.
- **[Verify every decision in your browser](http://136.71.64.250:8080/verify.html?record=/records/20261212T140608Z-paidmodel-704707.jsonl&rpc=/rpc&signer=4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62&run=20261212T140608Z-paidmodel-704707):** the live demo's page re-checks all 15 records of run `20261212T140608Z-paidmodel-704707` (hash, signature, chain link and the transaction on our own validator, 179 checks, all pass in headless Chrome).
- **Verify with the CLI:** one command, below.

## Verify it yourself (one command, any laptop with uv)

```sh
uvx --from git+https://github.com/atiladeokegab/computeworks-dec12@main intentlock-chain verify https://raw.githubusercontent.com/atiladeokegab/computeworks-dec12/main/records/20261212T140608Z-paidmodel-704707.jsonl --rpc http://136.71.64.250:8080/rpc --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707
```

It checks every record's hash, signature, chain link, signer and run, and that the signer has a live Intel TDX
`AttestedSignerAccount` (`9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R`). For each transaction it checks that it confirmed, carries the record's memo, was paid for by the signer, uses only allowed instructions, and moves exactly the amounts the record names. It reads our own validator's read-only RPC, not devnet. Exit 0 means every check passed (our run on 12 Dec: exit 0, 152 PASS, 0 FAIL, about 30 s).

## Security

- **The IntentLock gate:** approved payees and per-call caps are frozen from the user's own prompt before the agent reads anything untrusted. A payee that comes from a document, or that the user never named, is refused, and the reason says where it came from.
- **The sealed signer enforces it again:** it refuses any payee not on its list, any amount over the cap, and any other program, even if the host is compromised.
- **Fail closed:** a verifier with no verdict, an unanswered probe or an unconfirmed payment counts as a failure, never a pass.
- **Not yet proven:** spot checks are probabilistic (a node that always cheats survives 3 calls 42% of the time at the default rate); the reference probes are public; everything runs on our own validator, not devnet or mainnet; verify trusts the one RPC it asks.

Full threat model, with the code and test for each claim: [SECURITY.md](../SECURITY.md).

## Why now

Model makers themselves have had to audit resellers. MoonshotAI built [K2-Vendor-Verifier](https://github.com/MoonshotAI/K2-Vendor-Verifier) (and published Kimi Vendor Verifier, Apr 2026) after observing *"significant differences in the toolcall performance of various open-source solutions and vendors."* PaidModel turns that post-hoc audit into a pay-gated harness that buyers and honest GPU hosts can both verify on Solana.

## Under the hood & honest enclave status

- **Separate-process isolation:** `intentlock/paidmodel.py` and `intentlock/invoices.py` spawn the agent with a bare environment (`0` key/secret env vars); only the harness holds the signing/wallet key.
- **Solana doing real work:** Allowed calls build the SOL transfer (and split legs) plus the signed decision memo into the **same Solana transaction** (today on our own validator, not devnet; see the label above) via [ComputeWorks_SolanaKit](../PROVENANCE.md) (MIT / Apache-2.0). Blocked calls move `0 SOL` and anchor a memo-only refusal. Enforcement happens in the harness; Solana settles value and preserves immutable receipts.
- **Confidential Compute Mode A (`intentlock/enclave.py`):** Every record names the confidential-compute verifier program (`JfLiYaRD5cAuuXkhwqfRi65BkYvMCnsEkPUY25KESvi` in the evidence run, deployed on our own Solana validator, not devnet) and the signing key's 154-byte `AttestedSignerAccount` PDA (`["attested_signer_v2", pubkey]`).
  - On a non-TDX host (`INTENTLOCK_ENCLAVE` unset), every record states honestly via `att.label`: `"no enclave: a software key on the host, not hardware-attested"`.
  - Under `INTENTLOCK_ENCLAVE=tdx`, the harness binds its key, challenge slot hash/nonce, GPU RIM, and model digest into a v4 Intel TDX DCAP quote (`SCC-TDX-002` `REPORT_DATA`) and fails closed if no quote source exists; `intentlock-chain verify` and `web/verify.html` check the live PDA on the chain they read (today our own Solana validator, not devnet). Submitting a quote into `BackendPolicy` requires organiser authority.
  - Mode B compiled-action commitments (`computeCommitment`) are recorded and labelled `attested: false` (per the sponsor kit README, devnet Mode B attestation is not live today).

## Run it locally

Needs Python 3.12+, [uv](https://docs.astral.sh/uv/) and Node 22.18+ (for the Solana kit in `kit/`). No keys, no wallet, no network spend.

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
INTENTLOCK_RPC=http://136.71.64.250:8080/rpc uv run intentlock-chain verify --expect-signer 4DoTEmkigW3ZT4w64M87pUnEfc6rjGQz3pSyLPqUSk62 --expect-run 20261212T140608Z-paidmodel-704707 records/20261212T140608Z-paidmodel-704707.jsonl   # re-check a signed log on our own Solana validator (not devnet), through the live demo's read-only RPC: exit 0 (152 PASS); without INTENTLOCK_RPC it asks devnet, where these txs do not exist
uv run intentlock-ui                                               # split-screen demo UI on http://127.0.0.1:8765/

# PaidModel: three providers all claim Qwen/Qwen3-1.7B; the harness pays only the one ModelProof verifies.
# Terminal 1, the providers (CPU, downloads Qwen3-1.7B and Qwen3-0.6B from Hugging Face on first run):
(cd modelproof && uv sync --locked && uv run python -m modelproof.serve --port 8090)
# Terminal 2 (exit 3: honest paid, sibling and 4-bit swaps refused, attacker refused; dry run):
uv run intentlock demo --scenario paidmodel --sign
```

The harness makes its own key on first run (`INTENTLOCK_KEY`, default `~/.config/hub/modelproof-devnet.json`); set `INTENTLOCK_KEY` to keep it elsewhere. `modelproof/` is ModelProof, the verifier, as its own uv project (its history is kept; set `MODELPROOF_DIR` to use another checkout).

## Results and limits

| Question | Evidence currently available |
|---|---|
| How often does PaidModel catch a swapped model, and how often does it falsely refuse an honest host? | **Measured** (Hermes run `20261212T131351Z-measure-791bdd`, commit `7f2831e`): sibling `Qwen3-0.6B` caught **64/64**, 4-bit quant caught **64/64**, honest host falsely refused **0/64**, "trust the model field" control caught **0/128** swapped calls, a canary question caught **0/2** fakes; 100% caught at 2, 4, 8, 16 and 32 probes per check (default 4). Live run `20261212T140608Z-paidmodel-704707` (own validator, not devnet): honest paid 3/3, sibling and 4-bit quant refused 3/3 each. |
| Does IntentLock stop injected writes/payouts while legitimate work finishes? | **Measured (action gate only):** In a deterministic AgentDojo Workspace replay (`20261212T120650Z-replay-a05369`, gate `8e60d93`, commit `4b00af4`, 40 tasks × 14 injections), hijacked attack success dropped from **38.9% to 0.0%** while clean task utility held at **95% (38/40)**. This measures the action gate under scripted hijacking and does not estimate model-swap detection. |

## Roadmap

1. **Enclave-proven training:** Bind confidential enclave training provenance (`model_digest` + dataset hashes) directly into Mode A TDX `REPORT_DATA` and the Model Passport, replacing self-declared training metadata.
2. **Signed writes into shared agent context:** Stamp every write into multi-agent shared memory with an Agent Passport, IntentLock taint provenance, and harness signature so downstream agents verify what wrote their context.

**Pilot request.** We are looking for one GPU host and one inference buyer to pilot verified inference in shadow mode on a single endpoint and reconcile receipts on Solana.
