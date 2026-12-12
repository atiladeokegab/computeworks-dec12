![PaidModel. Pay for the model you asked for.](docs/assets/banner.png)

# PaidModel

PaidModel gives inference buyers a way to make a model check count at the moment of payment. An agent asks for an open-weight model. A separate harness holds the wallet, checks the vendor and spending policy, and uses sampled responses to decide whether to release payment on Solana devnet.

**The number to watch is swaps caught before payment.** The model-substitution benchmark is awaiting a published run. The signed invoice example below is available for inspection now.

[Open the pitch deck (PDF)](docs/paidmodel.pdf) · [Read the five-minute demo](docs/demo-script.md) · [Inspect a signed decision log](docs/evidence/invoice-decisions.jsonl)

## Why check a model before paying?

A reseller and a buyer can agree on a model name while receiving different behaviour. MoonshotAI published a verifier after seeing differences in tool-calling performance across implementations and vendors. The business question for a GPU host is whether a customer can check its service and settle the bill on agreed terms. [MoonshotAI’s K2 Vendor Verifier](https://github.com/MoonshotAI/K2-Vendor-Verifier)

## How it works

1. **Agree on the purchase.** The buyer specifies the provider, wallet and spending limit before the agent reads external material. Only the harness holds the signing key. The invoice demo runs the agent and harness as separate processes. [Invoice harness](intentlock/invoices.py)
2. **Check a sample.** The proposed model test compares probe responses to a reference for the advertised model. A cheaper sibling serves as the substitution case. The fair control trusts the same advertised model name. Sampling can miss a swap, and an honest endpoint can fail. This is behavioural evidence about a tested configuration. [Model Equality Testing, Gao, Liang and Guestrin](https://arxiv.org/abs/2410.20247)
3. **Settle and leave a receipt.** The invoice harness builds the allowed transfer and its decision memo into the same devnet transaction. A refusal carries a memo only. Enforcement happens in the harness. Solana settles the transfer and preserves the evidence submitted to it. A commitment can later be bound to a trusted execution environment. The prototype has no hardware attestation of model weights or tool execution. [Sponsor kit and licences](PROVENANCE.md)

## Run the available demo

From the repository root, use Python 3.12+ and uv. These commands run the scripted email task with mock tools, then independently check the bundled invoice decisions. Both work without an API key, a funded wallet or a devnet transaction once dependencies are installed.

```sh
uv sync --locked
uv run --no-sync intentlock demo --scenario email --defence on
uv run --no-sync intentlock-chain verify docs/evidence/invoice-decisions.jsonl
```

The email run ends with the invoice summary filed and sent to the approved finance recipient. The invoice log separately shows an allowed read, a refused payment request and an allowed payment request. Its signatures establish what the harness authorised. Settlement requires a confirmed transfer.

## A record anyone can check

| Evidence | What to inspect |
|---|---|
| [Signed invoice decisions](docs/evidence/invoice-decisions.jsonl) | Check each Ed25519 signature, digest and link to the preceding decision. Run `20261212T122916Z-invoice-a32223` contains local signatures only. |
| [Browser verifier](web/verify.html) | Open the HTML locally, load the JSONL and run the checks. A devnet memo check requires a transaction signature. |
| Devnet payment and refusal | The public transaction links are pending. For an allowed payment, inspect confirmation, amount, recipient and the decision memo in the same transaction. For a refusal, inspect its memo and the absence of a payment instruction in that transaction. |

## Results and limits

| Question | Evidence currently available |
|---|---|
| How often does PaidModel catch a swap? | Pending. Report sampling coverage, swaps caught / all swapped calls, and honest refusals / all honest calls with the same reference, hardware, settings, run ID and commits. |
| Can the policy gate stop an unauthorised action while useful work continues? | In a deterministic AgentDojo Workspace replay, successful attacks fell from **218/560 (38.9%) to 2/560 (0.4%)**. The gate stopped 216 of the 218 previously successful cases. Clean tasks completed fell from 40/40 to 31/40. [Aggregate and source digest](docs/evidence/workspace-replay-summary.json) |

The Workspace result measures the action gate under scripted, fully hijacked behaviour. It supplies no estimate of model-swap detection or production attack frequency. Gate `fc2fe3a`, run `20261212T115416Z-replay-e40d8e`. The ComputeWorks demo uses devnet funds. A pilot would need agreement on the reference model, sampling rate and handling of false refusals.

**Pilot request.** We’re looking for one GPU host and one inference buyer willing to compare a declared model with a cheaper sibling and reconcile the resulting receipts.
