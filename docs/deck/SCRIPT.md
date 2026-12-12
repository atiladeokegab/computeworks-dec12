# The spoken script

Generated from the deck's speaker notes (press N in the deck). Each [click] is one press of Next.

### 1. Ada's agent pays per answer.

Meet Ada. She runs a three-person support startup, and her AI agent answers customers by buying Qwen3-1.7B answers, one call at a time, from GPU shops paid on Solana. Every shop's sign says Qwen3-1.7B. **[click]** But did her agent get the model it paid for?

_Source: Village at http://136.71.64.250:8080/arena, start screen_

### 2. A shop can quietly serve a cheaper model.

Maybe not. A shop can quietly serve a cheaper model under the same sign: a smaller sibling, or a 4-bit copy. This is Ada's same agent with our defence switched off. **[click]** It paid two fake shops and a stranger: 0.14 SOL in a dry run, and nothing told her.

_Source: Real run 20261212T135256Z-paidmodel-849fb8: same agent, defence off, dry run (payments recorded, no SOL sent)_

### 3. Four checks around every paid call.

PaidModel puts four checks around every paid call. **[click]** One: before paying, ModelProof sends hidden probes and compares the answers with the real model's fingerprint. If it cannot tell, it refuses: fail closed. **[click]** Two: IntentLock only lets money go to an approved shop, up to the agreed amount, so a poisoned invoice cannot redirect it. **[click]** Three: the payment is one Solana transaction that pays the shop, the model owner and the data owner, with a memo holding the hash of the signed record. **[click]** Four: after payment, hidden spot checks keep testing, so a shop cannot behave only while it is watched.

_Source: modelproof/ (fingerprint, fail-closed), intentlock/ (gate), kit/ (one-tx split + Memo), spot checks after payment_

### 4. Verified gets paid. A fake walks out.

Here it is running. [Switch to the village, press Play story.] A real shop passes the hidden tests: paid 0.01 SOL, split three ways. **[click]** A fake shop with the same sign fails them: not the same model, out, zero SOL. **[click]** And this is that payment on chain: confirmed, three transfers and a memo, signed by our sealed key. It is on our own Solana validator, and every receipt in the village links to it.

_Source: Run 20261212T140608Z-paidmodel-704707, record 3 (paid) and record 6 (refused); own Solana validator, not devnet_

### 5. The key that pays was born sealed.

Why trust the key that pays? It was made inside an Intel TDX confidential VM and never leaves it; the agent holds no key. **[click]** On our own validator, the attestation lives in an on-chain account, 9arX, that holds this key, and the verify page reads it from the chain. **[click]** On the official devnet, our sealed key ran issue_tdx_challenge on the organisers' verifier, EKfH: success. **[click]** The official consumer, A5cS, refused it, fail-closed, because that verifier has no TDX policy yet. So: our sealed key transacts with the official devnet verifier; the official consumer refuses it until the organisers add a TDX policy. Both transactions are in the explorer.

_Source: Devnet tx 51Hc8NEqXAK4…qo7tr (issue_tdx_challenge, EKfH, slot 532299025) and DDpLvr1Ron3N…7LnQe (A5cS, IncorrectProgramId): evidence/devnet-official-route.json. Own validator AttestedSignerAccount 9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R: /attest.html_

### 6. Cheaper models failed every probe.

Does the check work? We measured it. A cheaper sibling, Qwen3-0.6B, mismatched all 64 hidden probes. A 4-bit copy of the real model: also 64 of 64. The honest shop was wrongly refused 0 of 64 times. **[click]** After payment, if we spot-check one call in four, a shop that cheats on every call has a 6.8 percent chance of lasting 10 calls unseen, and each check costs about one 22-token call.

_Source: Hermes run 20261212T131351Z-measure-791bdd (commit 7f2831e): sibling 64/64, q4 64/64, honest falsely refused 0/64. Escape = (1 - q*c)^n at q = 0.25, c = 0.944 (lower bound), modelproof/RESEARCH.md §2; mean probe answer 21.9 tokens_

### 7. Try to trick it yourself.

You can try it yourself. Open the village and press Try to trick it, then open the verify page: it re-checks every signature, hash and transaction in your browser. **[click]** Agent builders like Ada pay per verified call; honest GPU shops sell a verified tier; model and data owners are paid in the same transaction. Next we want one GPU shop and one agent builder to run it with us. Your agent only pays for the model it was sold.

_Source: github.com/atiladeokegab/computeworks-dec12 · verify page re-checks hash, ed25519 signature, chain link and transaction per record_
