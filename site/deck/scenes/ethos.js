// Act 1, Ethos (slides 0-2): the scale, then Ada. The coin (#world) is Ada's money: it appears in her hand, then goes to the fakes.
const coinTo = (t, x, y, o = {}) => t('#coin', { opacity: 1, transform: `translate(${x}px, ${y}px)` }, { dur: o.dur ?? 280 });
const coinFill = (t, c) => t('#coin-f', { fill: c }, { dur: 200 });
Deck.scene({
  e0_k2(t) { t('#coin', { opacity: 0 }, { dur: 0 }); },
  e0_market() {},
  e1_ada(t) { coinTo(t, 372, 700); coinFill(t, '#F2B632'); },
  e1_question(t) { coinTo(t, 1080, 610); },
  e2_without(t) { coinTo(t, 374, 560); },
  e2_paid(t) { coinTo(t, 686, 508); coinFill(t, '#E25555'); },
});
