# The spoken script

Generated from the deck's speaker notes (press N in the deck). Each [click] is one press of Next.

### 1. 

We're PaidModel. Agents now buy AI answers per call, with their own wallet. Our promise: your agent only pays for the model it was sold.

_Source: Village market scene from the live prototype (village screenshot, run 20261212T140608Z-paidmodel-704707)._

### 2. Agents will spend trillions.

AI agents are about to spend real money. **[click]** McKinsey forecasts agents will orchestrate three to five trillion dollars of commerce by 2030, up to a trillion in US retail alone. **[click]** Millions of agents, each paying per call, and every payment needs proof of what it bought.

_Source: McKinsey, The agentic commerce opportunity, Oct 2025: up to $1T US B2C retail and $3–5T global orchestrated by 2030; forecast; goods only, excludes services and B2B. Bar is linear from $0 to $5T._

### 3. Same name. Not the same model.

Open models are sold by many hosts under one name. Moonshot tested its own Kimi K2 on tool calls: the official API scored 100 percent. **[click]** Third-party resellers, same model name, scored 85.8 to 87.1. **[click]** Same name. Not the same model. An agent paying per call cannot tell.

_Source: Moonshot K2 Vendor Verifier, results of 2025-11-15 (github.com/MoonshotAI/K2-Vendor-Verifier): official API 100% tool-call schema accuracy, third-party providers 85.8%–87.1%._

### 4. It pays per call, blind at two points.

An agent pays a shop per call, from a wallet, and it is blind at two points. **[click]** One: the buyer has no proof of which model ran. **[click]** Two: a poisoned document can add a stranger as a payee.

_Source: Drawn from the threat model the prototype tests: model substitution (Moonshot K2 Vendor Verifier, 2025-11-15) and a hidden-payee note (record 2 of run 20261212T140608Z-paidmodel-704707: blocked, 0 SOL)._

### 5. One paid call, through six parts.

Here is the whole product: one paid call, six parts. **[click]** IntentLock freezes who may be paid, and how much, from the task. **[click]** ModelProof compares the model's token log-probabilities with its passport. **[click]** Spot checks hide probes inside paid calls. **[click]** The key is sealed in Intel TDX. **[click]** One Solana transaction pays three parties. **[click]** Anyone can verify it.

### 6. How it decides: the analytics.

How does it decide? Two measurements. **[click]** The passport is the real model's log-probability curve. **[click]** A substitute gives a different curve; past the threshold, we refuse to pay. **[click]** A new shop's first two calls are always checked, then one in four. **[click]** A full swap is caught within eleven calls 95.8 percent of the time, modelled.

_Source: Curves are a schematic of the passport comparison, not plotted run data. 95.8% is modelled (1 − 0.75^11), not measured._

### 7. The key that pays was born sealed.

The key that pays was born sealed, inside Intel TDX on a Google Cloud C3 confidential VM. **[click]** It signs one thing only: a payment to an allowlisted payee, within the cap. **[click]** Its attestation is recorded as an AttestedSignerAccount. **[click]** A payment to a stranger gets no signature: zero SOL.

### 8. The output: one transaction, one record.

The output: one transaction, one record. This is real, record 3. **[click]** 0.008 SOL to the shop, 0.001 to the model owner, 0.001 to the data owner. **[click]** The same transaction carries a memo with a sha256 hash. **[click]** That hash is the signed decision record. Payment and reason cannot be separated.

_Source: Run 20261212T140608Z-paidmodel-704707, record 3. Bar lengths are the true 8:1:1 split._

### 9. Anyone can check it.

Anyone can check it, in a browser, with no server of ours. **[click]** Fifteen records, 179 of 179 checks pass. **[click]** Change one byte, and it fails. **[click]** On our own validator, with a test signer, a paygate program pays only with an attested signature, to allowlisted payees, within the cap. **[click]** On chain, on our own validator: the right payee passes; a wrong payee and an unattested signer are refused.

_Source: Paygate transactions on our own validator, demo test signer: PASS 33Mm4AcU…, WrongPayee 2wEqRbfn…, NotAttested GpPQeDRx…_

### 10. Cheaper models failed every probe.

Does it work? Measured: a cheaper Qwen3-0.6B failed all 64 hidden probes; a 4-bit copy, also 64 of 64. The honest shop was never wrongly refused. **[click]** Checking one call in four, a cheat lasting ten calls has a 6.8 percent chance of escaping. That curve is modelled.

_Source: Hermes run 20261212T131351Z-measure-791bdd (commit 7f2831e): sibling 64/64, q4 64/64, honest falsely refused 0/64. Escape curve is modelled, not observed: (1 - q*c)^n at q = 0.25, c = 0.944 (lower bound), modelproof/RESEARCH.md §2; mean probe answer 21.9 tokens_

### 11. One paid call, one Solana transaction.

This is the real record 3 transaction: three payees, one tx.

_Source: Receipt: run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator, not devnet._

### 12. The same call, with proof at every step.

Why is it better? Today you trust the API name, pay anyone the agent is told to, and get logs you have to believe. **[click]** With PaidModel, hidden probes prove the model. **[click]** Payees are frozen by the task, the key sealed in Intel TDX. **[click]** One Solana transaction per call, and anyone can check every record: 179 of 179.

_Source: Run 20261212T140608Z-paidmodel-704707: 15 records, 179 of 179 checks re-run in the browser on the verify page. Sealed signer: Intel TDX on a Google Cloud C3 confidential VM, key 4DoTEm..., AttestedSignerAccount 9arXR.... Payments in that run were on our own Solana validator._

### 13. A verified tier, paid inside the payment.

Gartner puts cloud spend on AI inference at 23 billion dollars this year. Who pays? **[click]** Agent platforms and routers: 1 percent of verified spend, inside the payment. **[click]** GPU and inference marketplaces: 499 dollars a month per verified endpoint. These are proposed prices, with no revenue yet. **[click]** For scale, not a forecast: at 1 percent, a router passing 100 million dollars a year pays 1 million.

_Source: Gartner press release 2026-08-10: AI-optimized IaaS inference spending $23.3B in 2026. OpenRouter run-rate, Oct 2024 / May 2025 · for scale, not a forecast (about $10M in Oct 2024, over $100M by May 2025; OpenRouter press release, GlobeNewswire, 2025-06-25). 1% is arithmetic. Prices are our proposal (COMMERCIAL.md): no revenue yet._

### 14. Every inference payment carries its proof.

Where this goes. Now: a working prototype on our own Solana validator, the run hash anchored on public devnet. **[click]** Next: the sealed key signs the record hash, so paygate sits on the real payment path. Built and tested on a branch. **[click]** Then: Solana's Confidential Compute, once its TDX policy is on, then mainnet. **[click]** The vision: every agent payment for inference carries proof of which model ran. **[click]** We're looking for one GPU host and one agent builder for a pilot.

_Source: Now: run 20261212T140608Z-paidmodel-704707 on our own Solana validator; its run hash anchored on public devnet; paygate demonstrated on our own validator with a test signer (run 704707's payments did not go through paygate). Next: sealed-key signing of the record hash is on a branch, tested. Then and vision: plans, not shipped._

### 15. Ada's agent paid the real shop.

Back to Ada. Her agent paid the real shop. Two fakes refused, one cheat caught. Your agent only pays for the model it was sold. **[click]** Scan this, and try to trick it yourself. PaidModel. Built solo, today.

_Source: Village market scene, end state: one VERIFIED shop, two REFUSED, one CAUGHT by a hidden spot check. QR encodes http://136.71.64.250:8080/ (made locally with segno)._
