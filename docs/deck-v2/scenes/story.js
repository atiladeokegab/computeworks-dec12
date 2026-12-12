// Story slides (1-3, 9-12). The coin (#world) is the agent's money: it goes where the payment goes.
const coinTo = (t, x, y, o = {}) => t('#coin', { opacity: 1, transform: `translate(${x}px, ${y}px)` }, { dur: o.dur ?? 500 });
const coinFill = (t, c) => t('#coin-f', { fill: c }, { dur: 200 });
const coinOff = t => t('#coin, #coin-b, #coin-c, #coin-labels', { opacity: 0 }, { dur: 200 });
const lit = (t, sel) => t(sel, { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 300, delay: 250 });
const Y9 = [390,590,790];
const st9 = (t, k) => { coinTo(t, 1010, Y9[k]); coinFill(t, '#2FBF6C'); t('#st9-done', { strokeDashoffset: 1 - k / 2 }, { dur: 500 }); lit(t, '#st9-n' + k); t('#st9-r' + k, { opacity: 1 }, { dur: 400 }); };
const st11 = (t, k) => { coinTo(t, 150 + 70 * k, 320 + 140 * k); coinFill(t, k === 3 ? '#F2B632' : '#2FBF6C'); t('#st11-done', { strokeDashoffset: 1 - k / 3 }, { dur: 500 }); lit(t, '#st11-n' + k); t('#st11-r' + k, { opacity: 1 }, { dur: 400 }); };
// The technology act (scenes/tech.js) draws its own rail: take the coin off as it arrives.
const _scene = Deck.scene;
Deck.scene = s => { const f = s['tech-arrive']; if (f) { s['tech-arrive'] = t => { coinOff(t); f(t); };
  // slide 4's pictures (data-draw="tech-nK") draw themselves on their node's click
  for (let k = 1; k <= 6; k++) { const g = s['tech-n' + k]; s['tech-n' + k] = t => { g(t); t(`[data-draw="tech-n${k}"]`, { strokeDashoffset: 0 }, { dur: 900 }); }; } }
  return _scene(s); };
Deck.scene({
  st1_title(t) { coinOff(t); },
  st2_official(t) { coinOff(t); }, st2_resellers() {}, st2_line() {},
  st3_flow(t) { coinTo(t, 300, 500); coinFill(t, '#F2B632'); },
  st3_model(t) { coinTo(t, 960, 500); coinFill(t, '#E25555'); t('#st3-shop', { stroke: '#E25555' }, { dur: 300 }); t('#st3-t1', { opacity: 1 }, { dur: 400, delay: 200 }); },
  st3_payee(t) { t('#st3-bad', { strokeDashoffset: 0 }, { dur: 700 }); t('#st3-str', { opacity: 1 }, { dur: 400, delay: 300 }); coinTo(t, 1620, 820, { dur: 800 }); },
  st_m_walls(t) { t('#tech-world', { opacity: 0 }, { dur: 200 }); coinOff(t); }, st_m_escape() {},
  st_tx_card(t) { coinTo(t, 150, 850); coinFill(t, '#F2B632'); t('#coin-b', { opacity: 1, transform: 'translate(510px, 850px)' }, { dur: 300 }); t('#coin-c', { opacity: 1, transform: 'translate(970px, 850px)' }, { dur: 300 }); t('#coin-labels', { opacity: 1, transform: 'translate(0px, -80px)' }, { dur: 200, delay: 200 }); },
  st9_today(t) { t('#tech-world, #coin-b, #coin-c, #coin-labels', { opacity: 0 }, { dur: 200 }); coinTo(t, 150, Y9[2]); coinFill(t, '#E25555'); },
  st9_model(t) { st9(t, 0); }, st9_payee(t) { st9(t, 1); }, st9_record(t) { st9(t, 2); },
  st10_path(t) { coinTo(t, 120, 300); coinFill(t, '#F2B632'); },
  st10_router(t) { coinTo(t, 240, 300); t('#st10-done', { strokeDashoffset: 1 - 120 / 1680 }, { dur: 400 }); lit(t, '#st10-n0'); },
  st10_gpu(t) { coinTo(t, 1080, 300); t('#st10-done', { strokeDashoffset: 1 - 960 / 1680 }, { dur: 500 }); lit(t, '#st10-n1'); },
  st10_scale() {},
  st11_now(t) { st11(t, 0); }, st11_next(t) { st11(t, 1); }, st11_then(t) { st11(t, 2); }, st11_vision(t) { st11(t, 3); }, st11_ask() {},
  st12_ada(t) { coinTo(t, 760, 470); coinFill(t, '#2FBF6C'); },
  st12_try(t) { coinOff(t); },
  st_pg_rows() {},
});
