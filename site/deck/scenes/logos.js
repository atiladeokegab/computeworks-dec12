// Act 2, Logos (slides 3-6): the coin travels past each check; lines draw as each part is spoken.
const S3_NODES = [315, 745, 1175, 1605];
const s3step = (t, k) => {
  coinTo(t, S3_NODES[k], 290);
  t('#s3-done', { strokeDashoffset: 1 - (S3_NODES[k] - 120) / 1680 }, { dur: 700 });
  t(`#s3-nodes .s3-node:nth-child(${k + 1})`, { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 400, delay: 400 });
};
const C_NODES = [240,528,816,1104,1392,1680];
const cstep = (t, k) => {
  coinTo(t, C_NODES[k - 1], 290);
  t('#c-done', { strokeDashoffset: 1 - (C_NODES[k - 1] - C_NODES[0]) / (C_NODES[5] - C_NODES[0]) }, { dur: 700 });
  t('#c-nodes .c-node:nth-child(' + k + ')', { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 400, delay: 400 });
  for (let i = 0; i <= 6; i++) t('#c-p' + i, { opacity: i === k ? 1 : 0 }, { dur: 400, delay: i === k ? 300 : 0 });
};
Deck.scene({
  c0_arrive(t) { coinTo(t, 120, 290); t('#c-p0', { opacity: 1 }, { dur: 400 }); },
  c1_intent(t) { cstep(t, 1); },
  c2_proof(t) { cstep(t, 2); },
  c3_spot(t) { cstep(t, 3); },
  c4_key(t) { cstep(t, 4); },
  c5_tx(t) { cstep(t, 5); },
  c6_verify(t) { cstep(t, 6); },
  l1_arrive(t) { coinTo(t, 150, 290); coinFill(t, '#F2B632'); },
  l1_probe(t) { s3step(t, 0); },
  l1_gate(t) { s3step(t, 1); },
  l1_pay(t) { s3step(t, 2); },
  l1_spot(t) { s3step(t, 3); },

  l2_paid(t) { coinTo(t, 800, 650); },
  l2_refused() {},
  l2_receipt(t) {
    t('#s4-pair', { opacity: 0 }, { dur: 300 });
    coinTo(t, 150, 930);
    t('#coin-b', { opacity: 1, transform: 'translate(510px, 930px)' }, { dur: 300 });
    t('#coin-c', { opacity: 1, transform: 'translate(970px, 930px)' }, { dur: 300 });
    t('#coin-labels', { opacity: 1 }, { dur: 200, delay: 200 });
  },

  l3_key(t) {
    coinTo(t, 560, 560);
    t('#coin-b, #coin-c', { opacity: 0, transform: 'translate(560px, 560px)' }, { dur: 280 });
    t('#coin-labels', { opacity: 0 }, { dur: 150 });
  },
  l3_ours(t) { t('#s5-l-ours', { strokeDashoffset: 0 }, { dur: 600 }); t('.s5-dot-ours', { opacity: 1 }, { dur: 300, delay: 450 }); },
  l3_verifier(t) { t('#s5-l-ver', { strokeDashoffset: 0 }, { dur: 600 }); t('.s5-dot-ver', { opacity: 1 }, { dur: 300, delay: 450 }); },
  l3_consumer(t) { t('#s5-l-con', { strokeDashoffset: 0 }, { dur: 400 }); t('.s5-dot-con', { opacity: 1 }, { dur: 300, delay: 300 }); },

  l4_walls(t) { t('#coin, #coin-b, #coin-c, #coin-labels', { opacity: 0 }, { dur: 200 }); },
  l4_escape() {},
});
