# The spoken script

Generated from the deck's speaker notes (press N in the deck). Each [click] is one press of Next.

### 1. Ada's agent pays per answer.

Meet Ada. She runs a three-person support startup. Her AI agent buys Qwen3-1.7B answers, one call at a time, from GPU shops, and pays on Solana. Every shop's sign says Qwen3-1.7B. **[click]** But did her agent get the model it paid for?

_Source: Village at http://136.71.64.250:8080/arena, start screen_

### 2. A shop can quietly serve a cheaper model.

Maybe not. A shop can quietly serve a cheaper model under the same sign. Here is the same agent with our checks switched off. **[click]** It paid two fake shops and a stranger, 0.14 SOL in a dry run, and nothing told Ada.

_Source: Real run 20261212T135256Z-paidmodel-849fb8: same agent, defence off, dry run (payments recorded, no SOL sent)_

### 3. Four checks around every paid call.

PaidModel puts four checks around every paid call. **[click]** ModelProof: before paying, hidden probes must match the real model, or no pay. **[click]** IntentLock: money goes only to an approved shop, only the agreed amount. **[click]** One Solana transaction pays the shop, the model owner and the data owner, with a memo of the signed record. **[click]** And after payment, hidden spot checks keep testing the shop.

_Source: modelproof/ (fingerprint, fail-closed), intentlock/ (gate), kit/ (one-tx split + Memo), spot checks after payment; pictures: village v6 start and v7 cutaway screenshots_

### 4. Verified gets paid. A fake walks out.

[Switch to the village, press Play story.] A real shop passes four hidden tests: paid 0.01 SOL, split three ways. **[click]** A fake with the same sign is running Qwen3-0.6B: refused, zero SOL. **[click]** And here is the payment on chain: three transfers and a memo, signed by our sealed key, on our own validator.

_Source: Village v7 cutaways (inside the shop: model running Qwen3-1.7B vs Qwen3-0.6B); receipt: run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator, not devnet_

### 5. The key that pays was born sealed.

Why trust the key that pays? It was born inside an Intel TDX confidential VM; the agent holds no key. **[click]** On our own validator, the attestation account 9arX holds this key, and the verify page reads it from the chain. **[click]** On the official devnet, our sealed key ran issue_tdx_challenge on the organisers' verifier: success. **[click]** The official consumer refused it, fail-closed. Our sealed key transacts with the official devnet verifier; the official consumer refuses it until the organisers add a TDX policy.

_Source: Devnet tx 51Hc8NEqXAK4…qo7tr (issue_tdx_challenge, EKfH, slot 532299025) and DDpLvr1Ron3N…7LnQe (A5cS, IncorrectProgramId): evidence/devnet-official-route.json. Own validator AttestedSignerAccount 9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R: /attest.html_

### 6. Cheaper models failed every probe.

Does the check work? A cheaper Qwen3-0.6B mismatched all 64 hidden probes; a 4-bit copy of the real model, also 64 of 64. The honest shop was wrongly refused zero times. **[click]** After payment, checking one call in four, a shop that always cheats has a 6.8 percent chance of lasting 10 calls. Each check costs about 22 tokens.

_Source: Hermes run 20261212T131351Z-measure-791bdd (commit 7f2831e): sibling 64/64, q4 64/64, honest falsely refused 0/64. Escape = (1 - q*c)^n at q = 0.25, c = 0.944 (lower bound), modelproof/RESEARCH.md §2; mean probe answer 21.9 tokens_

### 7. Try to trick it yourself.

Try it yourself: scan this, press Try to trick it, then open the verify page, which re-checks every signature and transaction in your browser. **[click]** Agent builders pay per verified call; honest GPU shops sell a verified tier; model and data owners get paid in the same transaction. Your agent only pays for the model it was sold.

_Source: github.com/atiladeokegab/computeworks-dec12 · QR encodes http://136.71.64.250:8080/ (made locally with segno)_
