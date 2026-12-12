# PaidModel: who pays, and why now

**The problem is documented.** An inference API can quietly serve a cheaper model than the one it advertises. Quantized
weights, a smaller sibling or random substitution are all hard to catch from text outputs alone
([*Are You Getting What You Pay For? Auditing Model Substitution in LLM APIs*, arXiv 2504.04715](https://arxiv.org/abs/2504.04715)). Model owners
see it in the field. On Moonshot's tool-call test for Kimi K2 Thinking, the official API scored 100% schema accuracy.
Several third-party providers reached through OpenRouter scored 85.8%–87.1% on the same test
([K2 Vendor Verifier, results of 2025-11-15](https://github.com/MoonshotAI/K2-Vendor-Verifier)). Moonshot's own summary:
"the more diverse the deployment channels become, the less controllable the quality becomes"
([Kimi Vendor Verifier](https://www.kimi.ai/blog/kimi-vendor-verifier)).

**What PaidModel sells.** Pay-only-if-verified. Before each payment, the buyer's harness checks the provider against
the model owner's signed passport, using a behavioural fingerprint plus hidden spot checks. Only then does it pay, in a
single transaction split between provider, model owner and data owner, carrying a signed decision record. Anyone can
re-check that record later.

## Market (sourced figures only)
- AI inference: USD 106.15B in 2025, projected to USD 254.98B by 2030
  ([MarketsandMarkets, Feb 2025](https://www.marketsandmarkets.com/Market-Reports/ai-inference-market-189921964.html)).
- Multi-provider routing is where substitution risk concentrates, and it is growing fast. OpenRouter's annual run-rate
  inference spend went from $10M in October 2024 to over $100M by May 2025
  ([OpenRouter, June 2025](https://www.globenewswire.com/news-release/2025/06/25/3105125/0/en/openrouter-raises-40-million-to-scale-up-multi-model-inference-for-enterprise.html)).
  It charges about 5% on top of that spend ([Sacra](https://sacra.com/c/openrouter/)).
- Agents already pay for API calls themselves. x402 machine payments passed 100M transactions on Base within about
  three quarters ([Chainalysis, June 2026](https://www.chainalysis.com/blog/x402-agentic-payments-adoption/)).
  Across tracked chains: 261M transactions and $82.8M in volume to date
  ([Paymentscan](https://paymentscan.xyz/agentic/x402), read 2026-12-12).

## Who pays, and the price (our proposal)
| Payer | Why they pay | Price |
| :--- | :--- | :--- |
| Agent platforms and routers | They resell inference they cannot prove. Verified routing lets them stand behind the model name. | **1% of verified spend**, taken as one extra leg in the same payment transaction; $0.0005 minimum per paid call |
| GPU marketplaces and inference providers | A "verified against the owner's passport" listing wins the buyers who care about the K2VV gap | **$499/month per verified endpoint**: continuous spot checks and a public verification history |
| Model owners | They get paid on every verified call through the split, and they keep their brand off bad deployments | **Passport free**. A private probe pool and hardware-attested signing (Intel TDX) are an enterprise add-on |

For scale only (arithmetic on the figures above, not a forecast): 1% of one router's $100M run-rate is $1M a year.
That is a fifth of the margin a 5% router fee earns on the same spend.

## Why now
1. **Agents spend without a human in the loop.** The x402 volumes above are machine-initiated payments. A human never
   sees which model actually answered.
2. **Open weights mean many hosts for the same model name.** Moonshot built its own vendor verifier because quality
   varies by host. Each model owner rebuilding this alone does not scale.
3. **Hardware attestation now reaches the chain.** Our demo enrolled a TDX-born signing key with the
   solana-foundation confidential-compute verifier, so the key that pays traces to a sealed machine.

## Go-to-market in 3 steps
1. **Model owners first.** Open-weight labs already pay to police their hosts (K2VV). Offer them a free passport and
   fingerprint, plus the owner share routed to their wallet on every verified call. Their passports are what make
   every later step possible.
2. **One router integration.** Add verification and the split as a middleware step on a multi-provider router or GPU
   marketplace. Verified endpoints get a badge and preferred routing. We take the 1% leg.
3. **Agent payment rails.** Ship "pay only if verified" as a payment condition for x402-style agent payments. Agent
   frameworks then get it by default, and the fee rides in the same transaction.
