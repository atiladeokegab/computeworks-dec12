# The spoken script

Generated from the deck's speaker notes (press N in the deck). Each [click] is one press of Next.

### 1. Same model name. Not the same model.

Open-weight models are sold by many hosts under one name. Moonshot tested Kimi K2: its official API scored 100 percent on tool calls; some resellers scored about 86. **[click]** That is in a market of 106 billion dollars in 2025, heading for 255 billion by 2030, more of it spent by agents that never check the model.

_Source: Moonshot K2 Vendor Verifier, results of 2025-11-15 (github.com/MoonshotAI/K2-Vendor-Verifier): official API 100% tool-call schema accuracy, several OpenRouter providers 85.8%–87.1%. Substitution is hard to catch from outputs alone: arXiv 2504.04715, "Are You Getting What You Pay For? Auditing Model Substitution in LLM APIs". Market: MarketsandMarkets, Feb 2025, USD 106.15B (2025) to 254.98B (2030). Via COMMERCIAL.md (devin2/commercial 49d1bf3)._

### 2. Ada's agent pays per answer.

Meet Ada. Her support agent buys Qwen3-1.7B answers per call from GPU shops, and pays on Solana. Every shop's sign says Qwen3-1.7B. **[click]** Did her agent get the model it paid for?

_Source: Village at http://136.71.64.250:8080/arena, start screen_

### 3. A shop can quietly serve a cheaper model.

Not always. Here is the same agent with our checks switched off. **[click]** It paid two fake shops and a stranger: 0.14 SOL, in a dry run, and nothing told Ada.

_Source: Real run 20261212T135256Z-paidmodel-849fb8: same agent, defence off, dry run (payments recorded, no SOL sent)_

### 4. Four checks around every paid call.

PaidModel puts four checks around every paid call: **[click]** ModelProof, **[click]** IntentLock, **[click]** one Solana transaction, **[click]** and spot checks after payment.

_Source: modelproof/ (fingerprint, fail-closed), intentlock/ (gate), kit/ (one-tx split + Memo), spot checks after payment; pictures: village v6 start and v7 cutaway screenshots_

### 5. One paid call, through every part.

Follow one real paid call, record 3 of run 704707, through every part. **[click]** IntentLock freezes the approved payees and the cap from the task. **[click]** ModelProof checks hidden probes against the real model's fingerprint. **[click]** Spot checks keep testing: every call at first, then one in four. **[click]** A key born sealed in an Intel TDX machine signs the decision. **[click]** One Solana transaction pays shop, model owner and data owner, with the record's hash. **[click]** And the verify page re-checks it all in your browser.

_Source: Run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator, not devnet. IntentLock: intentlock/ gate, decisions signed and chained; memo intentlock:v1:<sha256>. ModelProof: 16-probe private pool, probe_set_sha256 d1657dc2…, hashed inside the TD for the v2 quote (offline/SECURITY.md; not sealed from our own root); 64/64 from Hermes run 791bdd. Spot checks: intentlock/spotcheck.py, q = 0.25, probation 2 calls; 95.8% within 11 calls is modelled (0.75^11 = 4.2%). Sealed signer: AttestedSignerAccount 9arXR… on our own validator; official devnet verifier tx 51Hc8NEqXAK4…qo7tr issue_tdx_challenge success; the official consumer fails closed, because the official verifier has no TDX policy yet. Verify: verifyjs 99ce5d3 (deploy/tests/test_verify_html.py: a tampered record fails)._

### 6. Verified gets paid. A fake walks out.

[Live demo here: open the village, press Play story.] Allowed call completes: the real shop passes and is paid 0.01 SOL. **[click]** The fake is running Qwen3-0.6B: refused, zero SOL. **[click]** One transaction, split three ways: a record anyone can check.

_Source: Village v7 cutaways (inside the shop: model running Qwen3-1.7B vs Qwen3-0.6B); receipt: run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator, not devnet_

### 7. The key that pays was born sealed.

The key that pays was born inside an Intel TDX confidential VM; the agent holds no key. **[click]** Our own validator holds its attestation. **[click]** Our sealed key transacts with the official devnet verifier; **[click]** the official consumer fails closed, because the official verifier has no TDX policy yet.

_Source: Devnet tx 51Hc8NEqXAK4…qo7tr (issue_tdx_challenge, EKfH, slot 532299025) and DDpLvr1Ron3N…7LnQe (A5cS, IncorrectProgramId): evidence/devnet-official-route.json. Own validator AttestedSignerAccount 9arXRaJKRLrzWufW9UxDbwNgGvT8sxzuHmzQ9cNunB8R: /attest.html_

### 8. Cheaper models failed every probe.

Does it work? A cheaper Qwen3-0.6B failed all 64 hidden probes; a 4-bit copy, also 64 of 64. The honest shop was never wrongly refused. **[click]** Checking one call in four, a cheat lasting ten calls has a 6.8 percent chance, at about 22 tokens a check.

_Source: Hermes run 20261212T131351Z-measure-791bdd (commit 7f2831e): sibling 64/64, q4 64/64, honest falsely refused 0/64. Escape curve is modelled, not observed: (1 - q*c)^n at q = 0.25, c = 0.944 (lower bound), modelproof/RESEARCH.md §2; mean probe answer 21.9 tokens_

### 9. A verified tier, paid inside the payment.

Who pays? **[click]** First, agent platforms and routers: 1 percent of verified spend, inside the same transaction. **[click]** Then GPU marketplaces: 499 dollars a month per verified endpoint. **[click]** Model owners get their passport free, and a share of every verified call.

_Source: Prices are our proposal (COMMERCIAL.md, devin2/commercial 49d1bf3): agent platforms and routers 1% of verified spend as one extra leg in the same payment tx ($0.0005 minimum); GPU marketplaces and inference providers $499/month per verified endpoint; model owners passport free, private probe pool and TDX signing as an enterprise add-on._

### 10. Ada's agent paid the real shop.

Back to Ada. Her agent paid the real shop. Two fakes were refused at the door, and a cheat was caught by a spot check. **[click]** Your agent only pays for the model it was sold.

_Source: Village market scene, end state (village v7 screenshot): one VERIFIED shop, two REFUSED, one CAUGHT by a hidden spot check after one paid call._

### 11. Try to trick it yourself.

Try it yourself: scan this and press Try to trick it. A note that pays a stranger is outside the harness: blocked, zero SOL. We're looking for one GPU host and one agent builder for a shadow-mode pilot. Thank you.

_Source: github.com/atiladeokegab/computeworks-dec12 · QR encodes http://136.71.64.250:8080/ (made locally with segno)_

### 12. Built open, on open pieces.

Built open: the repo, and the open pieces it stands on.

_Source: github.com/atiladeokegab/computeworks-dec12 (README at b018d26)_

### 13. What the track asked for, shown.

The track asked for three things. Allowed call completes: the paid receipt, 0.01 SOL split three ways. Outside the harness: blocked: the stranger gets 0 SOL. A record anyone can check: the verify page, 179 of 179 checks.

_Source: Receipt: run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator. Blocked: run try-attack, dry run (not submitted), local demo key. Verify page: run 704707, 15 records, 179/179 checks. Track 3 brief: show the allowed tool call completing, an attempted action outside the harness being blocked, and a record anyone can check._

### 14. Hosts already sell a different model.

Real-world importance: model owners measure substitution today, and our own run shows what an unchecked agent pays for.

_Source: Moonshot K2 Vendor Verifier 2025-11-15; arXiv 2504.04715; run 20261212T135256Z-paidmodel-849fb8 (dry run, payments recorded, no SOL sent)._

### 15. A live village, on real runs.

Prototype quality: the village runs live on real decisions; the verify page re-checks every record.

_Source: Village market scene end state (v7); verify page: all 15 records of run 20261212T140608Z-paidmodel-704707 verified, 179 of 179 checks._

### 16. Same sign. The payment checks inside.

Originality: not an allowlist of hosts. Both shops have the same sign; hidden probes find the model inside, and the payment itself waits for that proof.

_Source: modelproof/ (behavioural fingerprint, fail-closed), intentlock/ (payment gate), village v7 cutaways (inside the shop: model running)._

### 17. One transaction carries the split and the proof.

Technical depth: Solana does the paying, the splitting and the record-keeping in one transaction.

_Source: Run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator; devnet: issue_tdx_challenge success, slot 532299025, on the official verifier EKfH…ZZZh. Devnet anchor: Memo tx 4QvNaM17HhfZgSiAWGpHYBat2RXcDu5CmEBbdg16h4EyxH7ghYBMRbCa4SvcXWhASY1aHmKVpUYXRwFaZFLV8Kc carries the 704707 run hash; paid call 24pWRJTM4uPe3xJbtB5qBCLwYjCHUesr7jN2cixfpviQk9GKrc4JF1hKo35SGcgwJ1gqrFdVRiUH3K6xHrfcr2vC, shop 0.008 + model owner 0.001 + data owner 0.001 SOL, signed by a demo payer key, not the sealed key (evidence/devnet-anchor.json, records/20261212T164538Z-paidmodel-devnet-7dd841.jsonl, scripts/devnet_anchor.py). Paygate: native program paygate/ on our own validator; pay() moves lamports only with the attested signer's allow, listed payees and amounts within the cap, otherwise a named error and 0 lamports; enforcement demo with a test signer (evidence/paygate.json, paygate/test_paygate.py, docs/evidence/paygate.html)._

### 18. Paid inside the payment, from day one.

Commercial potential: the fee is one more leg in a transaction that already happens. One router's run-rate went from 10 million to over 100 million dollars a year in seven months; 1 percent of that is a million a year.

_Source: OpenRouter run-rate: about $10M in Oct 2024, over $100M by May 2025 (OpenRouter press release, GlobeNewswire, 2025-06-25, globenewswire.com/news-release/2025/06/25/3105125). 1% is arithmetic for scale, not a forecast (COMMERCIAL.md line 36). Prices are our proposal (COMMERCIAL.md, devin2/commercial 49d1bf3). Receipt: run 20261212T140608Z-paidmodel-704707 record 3, own Solana validator._
