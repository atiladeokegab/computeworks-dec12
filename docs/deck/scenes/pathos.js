// Act 3 — Pathos (Slides 6–7): Verified inference market, sealed training & shared memory roadmap, closing ask.
Deck.scene({
  p1_market(t) {
    t('#w-enclave, #w-enc-beam, #w-sol-verifier, #w-stalls, #w-split, #w-road-ext', { opacity: 0 }, { dur: 200 });
    // Agent returns as autonomous buyer on the left; Host -> One Solana Tx split in the center
    t('#w-agent', { transform: 'translate(250px, 455px) scale(0.86)', opacity: 1 }, { dur: 750 });
    t('#w-passport', { opacity: 1 }, { dur: 300 });
    t('#w-shield', { transform: 'translate(390px, 455px) scale(0.55)', opacity: 1 }, { dur: 650, delay: 120 });
    t('#w-market', { transform: 'translate(1070px, 455px) scale(0.95)', opacity: 1 }, { dur: 750, delay: 120 });
    t('#w-mk-arrow', { strokeDashoffset: 0 }, { dur: 700, delay: 320 });
    t('#w-chain', { transform: 'translate(1070px, 645px) scale(0.72)', opacity: 0.9 }, { dur: 700, delay: 350 });
  },

  p1_roadmap(t) {
    // Reveal sealed training + signed shared agent context extensions to the right
    t('#w-road-ext', { opacity: 1 }, { dur: 650 });
    t('#w-rd-1, #w-rd-2', { strokeDashoffset: 0 }, { dur: 700, delay: 160, stagger: 140 });
  },

  p2_ask(t) {
    // Clean hero return: Agent + Shield + Passport stand left of the closing promise
    t('#w-market, #w-road-ext, #w-chain', { opacity: 0 }, { dur: 300 });
    t('#w-agent', { transform: 'translate(300px, 540px) scale(1.32)', opacity: 1 }, { dur: 850 });
    t('#w-passport', { opacity: 1 }, { dur: 400 });
    t('#w-shield', { transform: 'translate(445px, 420px) scale(0.82)', opacity: 1 }, { dur: 800, delay: 160 });
  },
});
