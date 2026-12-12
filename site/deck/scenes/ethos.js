// Act 1 — Ethos (Slides 1–2): Agent with a wallet facing opaque Qwen label, then Moonshot vendor divergence.
Deck.scene({
  e1_arrive(t) {
    // Hide later-act objects
    t('#w-vendors, #w-stalls, #w-dart-1, #w-dart-2, #w-dart-3, #w-shield, #w-split, #w-chain, #w-enclave, #w-enc-beam, #w-sol-verifier, #w-market, #w-road-ext', { opacity: 0 }, { dur: 0 });
    t('#w-passport, #w-door-q', { opacity: 0 }, { dur: 0 });
    // Position Agent + Wallet on left-center, Qwen door on right-center
    t('#w-agent', { transform: 'translate(510px, 470px) scale(1.1)', opacity: 1 }, { dur: 700 });
    t('#w-door',  { transform: 'translate(1310px, 465px) scale(1)', opacity: 1 }, { dur: 700, delay: 120 });
    t('#w-s1-pay', { opacity: 1, strokeDashoffset: 0 }, { dur: 750, delay: 220 });
    t('#w-s1-coin', { transform: 'translate(900px, 445px) scale(1.15)', opacity: 1 }, { dur: 750, delay: 260 });
  },

  e1_promise(t) {
    // Coin pauses at the door; question mark reveals on the Qwen door
    t('#w-s1-coin', { transform: 'translate(1090px, 445px) scale(1.2)', opacity: 1 }, { dur: 650 });
    t('#w-door-q', { opacity: 1 }, { dur: 600, delay: 150 });
  },

  e2_arrive(t) {
    // Carry Agent gently off to small top-right observer; transition door into 3 mismatched vendor traces
    t('#w-door, #w-s1-pay, #w-s1-coin', { opacity: 0 }, { dur: 320 });
    t('#w-agent', { transform: 'translate(1720px, 145px) scale(0.42)', opacity: 0.72 }, { dur: 700 });
    t('#w-vendors', { transform: 'translate(960px, 440px) scale(1)', opacity: 1 }, { dur: 650, delay: 120 });
    t('#w-v1-wave', { strokeDashoffset: 0 }, { dur: 850, delay: 260 });
    t('#w-v2-wave', { strokeDashoffset: 0 }, { dur: 850, delay: 420 });
    t('#w-v3-wave', { strokeDashoffset: 0 }, { dur: 850, delay: 580 });
  },

  e2_quote(t) {
    // Dim vendor cards slightly so the Moonshot quote owns the eye
    t('#w-vendors', { transform: 'translate(960px, 415px) scale(0.95)', opacity: 0.92 }, { dur: 550 });
  },
});
