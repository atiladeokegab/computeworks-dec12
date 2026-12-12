# PaidModel — Story Spine & Linking Plan (`docs/deck/`)

Follows `/home/atilade/hub/projects/computeworks-dec12/demo-plan.md` (7 click-cued slides; Arena plays live between Slides 1→2 and Slides 3→4; Verify page + Solana Explorer live during Slide 4).

## Story Spine (Ethos → Logos → Pathos)

1. **[Ethos · Slide 1]** Autonomous AI agents now hold wallets and pay for inference on their own, **but** when your agent pays for Qwen it cannot tell whether it actually got Qwen — **so** our promise is simple: *Your agent only pays for the model it was sold.* *(Cut to live Arena spark, 0:15–1:00.)*
2. **[Ethos · Slide 2]** That swap is not hypothetical: even the model makers themselves had to build tools to audit open-weight resellers, **so** buyers and honest hosts both need a check that counts at the moment of payment.
3. **[Logos · Slide 3]** **Therefore** PaidModel attaches three verifiable proofs before a coin moves — model proof (passport + hidden tests), spend proof (IntentLock cap + one Solana payment split three ways), and agent proof (agent passport on every signed record). *(Cut to live Arena 20s invoice-attacker beat, 2:20–2:40.)*
4. **[Logos · Slide 4]** **But** why should a buyer or host trust our checker? **Because** its signing key is born inside a sealed Intel machine and registered by Solana's own verifier — and every receipt states honestly whether it ran on sealed hardware or a host key. *(Cut to live Verify page + Solana Explorer, 2:40–3:30.)*
5. **[Logos · Slide 5]** **So** we measure what actually matters before any coin leaves: swaps caught versus trusting the model label or one canary, honest false alarms, and our action gate dropping hijacked attacks from 38.9% to 0.0%.
6. **[Pathos · Slide 6]** **Therefore** honest GPU hosts can sell a verified inference tier while creators receive their automatic split — **and** the same sealed-key architecture extends directly to enclave-proven training and signed writes into shared agent memory.
7. **[Pathos · Slide 7]** **So** we are asking one GPU host and one agent builder to pilot verified inference with us: *Your agent only pays for the model it was sold.*

## Linking Plan (`#world` persistent SVG objects)

| Persistent object | Slides | What each click changes |
|---|---|---|
| `#w-agent` (Agent + Wallet) | 1 → 2 → 3 → 4 → 6 → 7 | Arrives hero-left on Slide 1 facing the opaque Qwen door; moves to observer left on Slide 2; launches tests, wears the IntentLock shield and Agent Passport on Slide 3; sends calls into the Sealed Machine on Slide 4; rests off-stage on Slide 5 for clean data focus; returns as the autonomous buyer on Slide 6 and hero-left beside the ask on Slide 7. |
| `#w-coins` (Gold Coins) | 1 → 3 → 6 → 7 | Sit in the agent's wallet on Slide 1; fly out on Slide 3 click 2 and split three ways (Host · Model Creator · Data Owners); stream across the verified marketplace on Slide 6; rest protected inside the verified wallet on Slide 7. |
| `#w-stalls` (3 Qwen Stalls) | 1 → 2 → 3 → 6 | Appear as an opaque Qwen door on Slide 1; open into 3 mismatched vendor waveforms on Slide 2; line up on Slide 3 click 1 where darts light Honest green and strike Swapped red; become the verified GPU Host on Slide 6. |
| `#w-shield` (IntentLock Shield) | 3 → 4 → 6 → 7 | Locks around the wallet on Slide 3 click 2; expands into the Sealed Intel Machine vault on Slide 4 click 1; becomes the verified badge on Slides 6–7. |
| `#w-chain` (Solana Gradient Chain Blocks) | 3 → 4 → 6 | Draws its first green paid block + red refused block on Slide 3 clicks 2–3; carries straight into Slide 4 where Solana's verifier locks the sealed-key registration block onto the chain; anchors the marketplace split on Slide 6. |
| Slide 5 (Measured Bars) | 5 | Stands clean as a full-stage measured comparison (swap catch rates + AgentDojo 38.9% → 0.0%) so zero visual noise competes with the evidence. |
