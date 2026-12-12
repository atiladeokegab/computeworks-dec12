// Act 2 — Logos (Slides 3–5): Three proofs (drawn one per click), Sealed Intel Machine, Measured Results.
Deck.scene({
  // Slide 3, Step 0: 1 of 3 · Model Proof (hidden test darts into 3 Qwen stalls)
  l1_model(t) {
    t('#w-vendors, #w-enclave, #w-enc-beam, #w-sol-verifier, #w-market, #w-road-ext', { opacity: 0 }, { dur: 250 });
    t('#w-shield, #w-split, #w-chain, #w-passport', { opacity: 0 }, { dur: 0 });
    // Agent glides from Slide 2 observer into Slide 3 left anchor
    t('#w-agent', { transform: 'translate(275px, 460px) scale(0.95)', opacity: 1 }, { dur: 750 });
    t('#w-stalls', { transform: 'translate(860px, 460px) scale(1)', opacity: 1 }, { dur: 650, delay: 120 });
    t('#w-dart-1', { opacity: 1, strokeDashoffset: 0 }, { dur: 650, delay: 240 });
    t('#w-dart-2', { opacity: 1, strokeDashoffset: 0 }, { dur: 650, delay: 360 });
    t('#w-dart-3', { opacity: 1, strokeDashoffset: 0 }, { dur: 650, delay: 480 });
  },

  // Slide 3, Step 1: 2 of 3 · Spend Proof (IntentLock shield + 1-tx 3-way gold split + Solana chain blocks)
  l1_spend(t) {
    t('#w-shield', { transform: 'translate(420px, 460px) scale(0.88)', opacity: 1 }, { dur: 650 });
    t('#w-split', { opacity: 1 }, { dur: 500, delay: 140 });
    t('#w-sp-1, #w-sp-2, #w-sp-3', { strokeDashoffset: 0 }, { dur: 700, delay: 200, stagger: 110 });
    t('#w-chain', { transform: 'translate(1410px, 645px) scale(0.86)', opacity: 1 }, { dur: 700, delay: 340 });
  },

  // Slide 3, Step 2: 3 of 3 · Agent Proof (Agent Passport stamps onto the agent + locks chain)
  l1_agent(t) {
    t('#w-passport', { opacity: 1 }, { dur: 600 });
    t('#w-agent', { transform: 'translate(275px, 460px) scale(1.0)', opacity: 1 }, { dur: 500 });
  },

  // Slide 4, Step 0: Sealed Intel Machine (shield expands into hardware vault)
  l2_machine(t) {
    t('#w-stalls, #w-dart-1, #w-dart-2, #w-dart-3, #w-split', { opacity: 0 }, { dur: 280 });
    t('#w-enc-beam, #w-sol-verifier', { opacity: 0 }, { dur: 0 });
    t('#w-agent', { transform: 'translate(260px, 460px) scale(0.88)', opacity: 1 }, { dur: 700 });
    t('#w-shield', { transform: 'translate(465px, 460px) scale(0.68)', opacity: 0.9 }, { dur: 650 });
    t('#w-enclave', { transform: 'translate(780px, 460px) scale(1)', opacity: 1 }, { dur: 750, delay: 120 });
    t('#w-chain', { transform: 'translate(1485px, 650px) scale(0.74)', opacity: 0.5 }, { dur: 650 });
  },

  // Slide 4, Step 1: Solana Verifier beam + registration
  l2_solana(t) {
    t('#w-enc-beam', { opacity: 1, strokeDashoffset: 0 }, { dur: 750 });
    t('#w-sol-verifier', { transform: 'translate(1485px, 445px) scale(1)', opacity: 1 }, { dur: 700, delay: 220 });
    t('#w-chain', { transform: 'translate(1485px, 650px) scale(0.78)', opacity: 1 }, { dur: 600, delay: 260 });
  },

  // Slide 4, Step 2: Honest receipt status (no new world cut; focus rests cleanly)
  l2_honest(t) {
    t('#w-sol-verifier', { transform: 'translate(1485px, 435px) scale(1.02)', opacity: 1 }, { dur: 450 });
  },

  // Slide 5: Clear #world so measured bars own the entire 1920x1080 stage cleanly
  l3_swaps(t) {
    t('#w-agent, #w-shield, #w-enclave, #w-enc-beam, #w-sol-verifier, #w-chain, #w-market, #w-road-ext', { opacity: 0 }, { dur: 320 });
  },

  l3_gate(t) {
    // HTML reveal handles the verified AgentDojo comparison bar cleanly
  },
});
