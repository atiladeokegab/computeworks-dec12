// Act 2, Logos (slides 3-6): the coin travels past each check; lines draw as each part is spoken.
const S3_NODES = [315, 745, 1175, 1605];
const s3step = (t, k) => {
  t('#s3-coin', { transform: `translate(${S3_NODES[k]}px, 290px)` }, { dur: 700 });
  t('#s3-done', { strokeDashoffset: 1 - (S3_NODES[k] - 120) / 1680 }, { dur: 700 });
  t(`#s3-nodes .s3-node:nth-child(${k + 1})`, { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 400, delay: 400 });
};
Deck.scene({
  l1_arrive() {},
  l1_probe(t) { s3step(t, 0); },
  l1_gate(t) { s3step(t, 1); },
  l1_pay(t) { s3step(t, 2); },
  l1_spot(t) { s3step(t, 3); },

  l2_paid() {},
  l2_refused() {},
  l2_receipt(t) { t('#s4-pair', { opacity: 0 }, { dur: 400 }); },

  l3_key() {},
  l3_ours(t) { t('#s5-l-ours', { strokeDashoffset: 0 }, { dur: 600 }); t('.s5-dot-ours', { opacity: 1 }, { dur: 300, delay: 450 }); },
  l3_verifier(t) { t('#s5-l-ver', { strokeDashoffset: 0 }, { dur: 600 }); t('.s5-dot-ver', { opacity: 1 }, { dur: 300, delay: 450 }); },
  l3_consumer(t) { t('#s5-l-con', { strokeDashoffset: 0 }, { dur: 400 }); t('.s5-dot-con', { opacity: 1 }, { dur: 300, delay: 300 }); },

  l4_walls() {},
  l4_escape() {},
});
