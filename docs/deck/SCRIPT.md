# The spoken script

Generated from the deck's speaker notes (press N in the deck). Each [click] is one press of Next.

### 1. Your agent paid for Qwen.

AI agents now spend money on their own. Your agent just paid for Qwen. Did it get Qwen? **[click]** Your agent only pays for the model it was sold. Let me show you live in the Arena. [Switch to Window 2: ARENA, 0:15-1:00 — pause 5s while darts test the three stalls.]

_Source: ComputeWorks Track 3 · Verifiable AI Agents on Solana_

### 2. Even the model makers had to check.

That swap isn't hypothetical. Even the model makers hit this. **[click]** Moonshot had to build K2-Vendor-Verifier after seeing significant differences in tool-calling performance across open-source vendors. Honest hosts need proof, too.

_Source: github.com/MoonshotAI/K2-Vendor-Verifier · kimi.com/blog/kimi-vendor-verifier (Apr 2026)_

### 3. Three proofs before a coin moves.

An autonomous buyer needs three proofs before a coin moves. First, model proof: a model passport checked with hidden tests before payment; the real one turns green, the fake gets refused. **[click]** Second, spend proof: IntentLock locks who may be paid and how much from your clean task, and splits one Solana payment to provider, model creator, and data owners. **[click]** Third, agent proof: an agent passport rides on every signed record, and the wallet lives in a separate process the agent never touches. [Switch to ARENA attack beat, 2:20-2:40: poisoned invoice, ghost hand, shield snaps up.]

_Source: Model Equality Testing (arXiv:2410.20247) · IntentLock manifest + ComputeWorks_SolanaKit 1-tx split + memo_

### 4. Why trust our checker?

Why trust our checker? It is built to run inside a sealed Intel machine where its signing key is born and never leaves. **[click]** Solana's own verifier checks the hardware quote and registers that key on-chain so anyone can verify it on Explorer. **[click]** And every receipt is honest: when it runs on a regular host without sealed hardware, the receipt says so plainly. Let's open the Verify page and Solana Explorer live. [Switch to Window 3: Verify page + Explorer.]

_Source: Solana Confidential Compute Mode A (verifier EKfHCTnsbRQfURsdmzkmuoxUx7DVt8WsQ5X7t49ZZZh, AttestedSignerAccount 154B, SCC-TDX-002 in intentlock/enclave.py commit 4a79754)_

### 5. Measured before any coin leaves.

Here is what we measure before any coin leaves. First, catching swapped models — cheaper 0.6B sibling and 4-bit quant — versus trusting the model label or one canary question, alongside false alarms on the honest model. [Plug Hermes final run_id + counts here when ready; if pending say plainly we await the finished CPU run.] **[click]** Second, our action gate on AgentDojo Workspace: hijacked attacks drop from 38.9% to 0.0% while 95% of clean tasks still complete.

_Source: Hermes ModelProof benchmark pending run_id; AgentDojo Workspace deterministic replay run 20261212T120650Z-replay-a05369, gate commit 8e60d93, bench commit 4b00af4 (40 tasks x 14 injections; action gate only, not swap detection)_

### 6. Verified compute, then verified memory.

Who pays? Honest GPU hosts sell a verified inference tier that defends their bill; autonomous buyers pay per verified call; model and data creators get their automatic split on Solana. **[click]** Next, the exact same sealed-key proof extends to two bigger frontiers: proving model training inside a sealed enclave, and signing every write into shared agent memory so multi-agent teams never poison each other.

_Source: Proposed shadow-mode pilot with one GPU host and one buyer; no production revenue claimed_

### 7. 

We want one GPU host and one agent builder to pilot verified inference with us in shadow mode. Your agent only pays for the model it was sold. [Hold end card 4 seconds.]

_Source: Repo + live verify page + signed decision log included in submission_
