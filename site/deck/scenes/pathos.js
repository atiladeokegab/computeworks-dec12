// Act 3, Pathos (slides 7-9): the coin walks the market path, then lands in Ada's verified shop, then leaves the stage.
const P1 = [360, 960, 1560];
const p1step = (t, k) => {
  coinTo(t, P1[k], 420);
  t('#p1-done', { strokeDashoffset: 1 - (P1[k] - 120) / 1680 }, { dur: 280 });
  t(`.p1-node:nth-of-type(${k + 1})`, { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 200, delay: 150 });
};
Deck.scene({
  p1_path(t) { coinTo(t, 120, 420); coinFill(t, '#F2B632'); },
  p1_router(t) { p1step(t, 0); },
  p1_gpu(t) { p1step(t, 1); },
  p1_owner(t) { p1step(t, 2); },
  p2_ada(t) { coinTo(t, 943, 600); coinFill(t, '#2FBF6C'); },
  p2_close() {},
  p3_try(t) { t('#coin', { opacity: 0 }, { dur: 200 }); },
});
