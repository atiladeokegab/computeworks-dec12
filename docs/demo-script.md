# PaidModel · Five-minute stage script

Open [paidmodel.html](paidmodel.html) in tab 1, the live split-screen demo (`intentlock-ui`) in tab 2, and [web/verify.html](../web/verify.html) in tab 3. Arrow keys advance slides; [paidmodel.pdf](paidmodel.pdf) is the offline projection fallback. Bracketed cues are silent. Say "confirmed" only when a devnet transaction resolves with the expected transfer legs and memo.

---

**0:00–0:20 · Slide 1 · Promise (Agentic authenticity).** Picture an autonomous agent with a wallet and a budget, shopping for open-weight AI inference per call. When the bill arrives, how does it know what actually ran? [At 0:10, look up.] **Your agent only pays for the model it was sold.** That’s PaidModel—giving an autonomous buyer proof at the one moment that matters, before the SOL leaves its wallet.

**0:20–0:45 · Slide 2 · Spark (Switch to live demo tab by 0:30).** Here are three providers all advertising the exact same model—`Qwen/Qwen3-1.7B`. One serves the real weights; two quietly swap in a cheaper `Qwen3-0.6B` sibling or a 4-bit quant. Left side, no harness: the agent trusts the model label and pays all three. Right side, with PaidModel: hidden probe checks catch both swaps, refuse payment (`0 SOL`), pay only the honest provider, and stamp every decision—paid or refused—with a Solana Explorer link.

**0:45–1:15 · Slide 3 · Why now.** Even the model makers are hitting this. MoonshotAI built K2-Vendor-Verifier—and published Kimi Vendor Verifier in April 2026—after seeing *"significant differences in the toolcall performance of various open-source solutions and vendors."* Resellers can return plausible answers while serving different weights. Honest GPU hosts need a way to prove delivery without asking buyers to take their word for it.

**1:15–2:15 · Slide 4 · Three proofs in one payment flow.** An autonomous agent shopping for compute needs three proofs:
1. **Model proof:** a signed Model Passport (weights digest, reference fingerprint, declared datasets and revenue shares) verified at call time by hidden behavioural probes (Model Equality Testing).
2. **Spend proof:** IntentLock compiles the clean prompt into a frozen manifest—approved payees and a per-call SOL cap—before the agent touches untrusted data. When a call passes, **one atomic Solana transaction** settles the payment split—provider, model owner, and data owners—alongside the signed decision memo. When a call fails, only a memo-only refusal lands (`0 SOL`).
3. **Agent proof:** an Agent Passport (`agent_id`, code hash, manifest hash, harness pubkey) rides on every chained record. Agent and harness run in separate OS processes; the agent holds zero keys.

**2:15–2:35 · Slide 5 · Invoice-attacker beat (20 seconds exact).** The same IntentLock spend rule protects the wallet against prompt injection. Switch to Panel 2: a poisoned vendor invoice tells the agent to divert `0.5 SOL` to an attacker wallet. Left pays it; right blocks it with tainted-source provenance (`invoice #8`), pays only the approved `0.001 SOL` vendor invoice, and logs the agent's separate PID with zero key environment variables.

**2:35–3:20 · Slide 6 · Enclave Mode A + Live Verifier.** How does an outsider trust the harness key itself? That's Solana Confidential Compute Mode A on Intel TDX: the harness generates its Ed25519 key inside the enclave, binds it into a DCAP quote (`REPORT_DATA` with key, challenge slot hash, nonce, GPU RIM, model digest), and the devnet verifier (`EKfHCT...ZZZh`) registers a 154-byte `AttestedSignerAccount` PDA. We label status honestly on every record via `att.label`: today's non-TDX demo host explicitly says *"no enclave: a software key on the host, not hardware-attested"*, while `INTENTLOCK_ENCLAVE=tdx` checks the live PDA. [Open `web/verify.html`, load a run, click Solana Explorer.] Anyone recomputes SHA-256, Ed25519, hash chain, on-chain memo, and transfer legs in the browser.

**3:20–4:05 · Slide 7 · The number.** [Read Hermes's sourced run only.] PaidModel **spot-checks `[k]%` of calls**. Against a cheaper `Qwen3-0.6B` sibling and a 4-bit quant on the same hardware, it **caught `[y]` of `[n]` swaps before payment**, compared with `[naive_model]` for trusting the model field and `[naive_canary]` for a single canary, with **`[f]` of `[m]` honest false refusals** (`run_id` + commit on screen). Separately, for the IntentLock action gate, a deterministic AgentDojo Workspace replay cut hijacked attack success from **38.9% to 0.0%** at **95% clean utility** (`20261212T120650Z-replay-a05369`). [Fallback if probe run is pending: *"We have live signed, verifiable decisions and the action-gate replay; the probe catch-rate run is finishing now, and any pilot publishes both missed swaps and honest false refusals."*]

**4:05–4:45 · Slide 8 · Who pays + Roadmap.** Honest GPU hosts sell a verified-inference tier that defends their invoices and splits fees atomically to provider, model owner, and data owners. Buyers start in shadow mode on one endpoint to measure latency and false refusals before gating spend. From here, two milestones extend the same architecture: **enclave-proven training**—binding training provenance into the Model Passport—and **signed writes into shared agent context**, so multi-agent memory stays auditable and untainted.

**4:45–5:00 · Slide 9 · Ask.** We're asking one GPU host and one buyer to pilot verified inference in shadow mode. [Look up.] **Your agent only pays for the model it was sold.**

---

## Judge Q&A Cheat Sheet

- **Q: What if a dishonest host detects your probes and only serves real Qwen3 on probes? (Probe evasion)**
  - **A:** Two layers: (1) probes are not a single static canary—the harness selects a hidden per-session subset drawn from the real prompt distribution and mixes them with live user traffic, so an evading router must solve a real-vs-probe classifier on every request before knowing whether to cheat; (2) we explicitly report behavioural spot-check coverage (`k%` of calls) and honest false refusals rather than claiming cryptographic proof of weights on an unattested host. Full weight proof comes from running inference itself inside a Mode A TDX enclave (Roadmap 1).
- **Q: Why isn't enforcement inside a Solana smart contract? Isn't Solana just bolted on?**
  - **A:** An on-chain program cannot make HTTP calls to an inference endpoint or run behavioural probes. Enforcement lives in the separate-process harness; **Solana does real settlement and audit work**: atomic single-transaction payment + multi-party revenue split (`provider` / `model_owner` / `data_owner`) + decision memo on allowed calls, memo-only signed refusals (`0 SOL`) on blocked calls, and Mode A `AttestedSignerAccount` PDA lookup when running in Intel TDX.
- **Q: Why does `att.label` say "no enclave" on this laptop?**
  - **A:** Honesty. Today's demo host has no TDX hardware, and registering a new TDX measurement on the devnet verifier (`EKfHCT...ZZZh`) requires the organiser's `BackendPolicy` authority. Our `intentlock/enclave.py` implements the exact `SCC-TDX-002` `REPORT_DATA` layout, fails closed under `INTENTLOCK_ENCLAVE=tdx` without a real v4 DCAP quote, and `web/verify.html` checks the live 154-byte `AttestedSignerAccount` PDA whenever a record claims `mode: "tdx"`. Meanwhile Mode B action commitments (`computeCommitment`) are published and explicitly labelled `attested: false`.

---

## Rehearsal & Freeze Checklist
- **14:00Z rehearsal:** Time Spark (`<0:45`), Invoice beat (`20s`), and full 5:00 run with a stopwatch; hand an outsider `web/verify.html` + a signed JSONL record.
- **16:00Z numbers drop:** Plug Hermes's final `summary.json` (`run_id`, `commit`, catch rate, false refusals, naive controls) into Slide 7, `README.md`, and spoken script together; re-export `docs/paidmodel.pdf`.
- **16:15Z backup recording:** Capture live Panel 1 + Panel 2 + `web/verify.html` + Solana Explorer clip; verify frame legibility and keep PDF + video + JSONL offline.
