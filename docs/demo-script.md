# PaidModel · Five-minute stage script & Q&A

Follows `/home/atilade/hub/projects/computeworks-dec12/demo-plan.md` and matches [docs/deck/SCRIPT.md](deck/SCRIPT.md) (generated directly from [docs/deck/index.html](deck/index.html)).

**Three windows open before walking on stage:**
1. **Deck:** `docs/deck/index.html` (full screen `F`, press `N` for presenter notes, click / `Space` / `→` advances each drawing step)
2. **Arena:** animated live scene (plays real recorded/live trace)
3. **Verify page + Solana Explorer tab:** `web/verify.html`

**Offline desktop fallbacks:** `docs/paidmodel.pdf`, backup video (recorded 16:15Z), one signed JSONL record.

---

## Run of show (5:00)

- **0:00–0:15 · Deck 1 (`Your agent paid for Qwen.`)**
  > AI agents now spend money on their own. Your agent just paid for Qwen. Did it get Qwen? **[click]** **Your agent only pays for the model it was sold.** Let me show you live in the Arena.
- **0:15–1:00 · ARENA (the spark)**
  > Narrate lightly while it plays: three stalls all selling Qwen; darts test them; the real one matches green and gets paid, coins split three ways onto Solana; the fake gets a red refused block. **[Pause 5 seconds — no talking — let the scene finish.]**
- **1:00–1:20 · Deck 2 (`Even the model makers had to check.`)**
  > That swap isn't hypothetical. Even the model makers hit this. **[click]** Moonshot had to build a tool to audit Kimi resellers after seeing significant differences in tool-calling performance across open-source vendors. Honest hosts need proof, too.
- **1:20–2:20 · Deck 3 (`Three proofs before a coin moves.`)**
  > An autonomous buyer needs three proofs before a coin moves. First, model proof: a model passport checked with hidden tests before payment; the real one turns green, the fake gets refused. **[click]** Second, spend proof: IntentLock locks who may be paid and how much from your clean task, and splits one Solana payment three ways — GPU provider, model creator, and data owners. **[click]** Third, agent proof: an agent passport rides on every signed record, and the wallet lives in a separate process the agent never touches.
- **2:20–2:40 · ARENA attack beat (20 seconds)**
  > A poisoned invoice tells the agent to pay an attacker. Watch the ghost hand — the shield snaps up, blocks the attacker, and the real invoice still gets paid.
- **2:40–3:30 · Deck 4 (`Why trust our checker?`) + Verify page & Solana Explorer**
  > Why trust our checker? It is built to run inside a sealed Intel machine where its signing key is born and never leaves. **[click]** Solana's own verifier checks the hardware quote and registers that key on-chain so anyone can verify it on Explorer. **[click]** And every receipt is honest: when it runs on a regular host without sealed hardware, the receipt says so plainly. **[Switch to Verify page + click a transaction in Solana Explorer; show attested signer or state plainly "code ready, running on host key today".]**
- **3:30–4:10 · Deck 5 (`Measured before any coin leaves.`)**
  > Here is what we measure before any coin leaves. First, catching swapped models — cheaper 0.6B sibling and 4-bit quant — versus trusting the model name or one canary question, alongside false alarms on the honest model. **[Read Hermes's sourced run id + counts when ready; if pending say plainly we await the finished run.]** **[click]** Second, our action gate on AgentDojo Workspace: hijacked attacks drop from 38.9% to 0.0% while 95% of clean tasks still complete (`20261212T120650Z-replay-a05369`).
- **4:10–4:45 · Deck 6 (`Verified compute, then verified memory.`)**
  > Who pays? Honest GPU hosts sell a verified inference tier that defends their bill; autonomous buyers pay per verified call; model and data creators get their automatic split on Solana. **[click]** Next, the same sealed-key proof extends to proving training inside a sealed enclave, and signing every write into shared agent memory.
- **4:45–5:00 · Deck 7 (`Your agent only pays for the model it was sold.`)**
  > We want one GPU host and one agent builder to pilot verified inference with us in shadow mode. **Your agent only pays for the model it was sold.** **[Hold end card 4 seconds.]**

---

## Q&A Cards (plain one-liners)

- **Can a provider spot your tests?** Tests are drawn like real prompts and mixed into live traffic; we publish catch rate *and* misses; full weight proof comes from serving inside a sealed enclave (roadmap).
- **Why not put enforcement in a smart contract?** A contract can't call an HTTP model endpoint; the separate-process harness enforces, while Solana settles the 3-way split, holds the passport and signed receipts, and verifies the sealed machine.
- **Is the enclave real?** State exactly what landed live (attested signer registered on devnet, or *"code ready and tested against Solana's devnet verifier `EKfHCT...ZZZh` with `SCC-TDX-002` `REPORT_DATA`, running on host software key today and labelled honestly on every receipt"*).
- **Who pays?** Companies whose autonomous agents buy inference per call; GPU hosts who want to sell a "verified" price tier and defend invoices.
