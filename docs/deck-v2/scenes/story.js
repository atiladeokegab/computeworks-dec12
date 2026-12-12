// Story slides (1-3, 9-12). The coin (#world) is the agent's money: it goes where the payment goes.
const coinTo = (t, x, y, o = {}) => t('#coin', { opacity: 1, transform: `translate(${x}px, ${y}px)` }, { dur: o.dur ?? 500 });
const coinFill = (t, c) => t('#coin-f', { fill: c }, { dur: 200 });
const coinOff = t => t('#coin, #coin-b, #coin-c, #coin-labels', { opacity: 0 }, { dur: 200 });
const lit = (t, sel) => t(sel, { fill: '#2FBF6C', stroke: '#2FBF6C' }, { dur: 300, delay: 250 });
const Y9 = [390,590,790];
const X9 = [480, 960, 1440];
const st9 = (t, k) => { coinTo(t, X9[k], 780); coinFill(t, '#2FBF6C'); t('#st9-done', { strokeDashoffset: 1 - (X9[k] - 150) / 1290 }, { dur: 500 }); lit(t, '#st9-n' + k); };
const st11 = (t, k) => { coinTo(t, 300 + 440 * k, 560); coinFill(t, k === 3 ? '#F2B632' : '#2FBF6C'); t('#st11-done', { strokeDashoffset: 1 - k / 3 }, { dur: 500 }); lit(t, '#st11-n' + k); };
// The technology act (scenes/tech.js) draws its own rail: take the coin off as it arrives.
const _scene = Deck.scene;
Deck.scene = s => { const f = s['tech-arrive']; if (f) { s['tech-arrive'] = t => { coinOff(t); f(t); };
  // slide 4 keeps the rail parked at the bottom, as slides 5-8 do
  // (tech.js tweens #tech-rail itself, so move its parent here and undo it on 5-8, where the rail parks itself)
  for (const n of Object.keys(s)) { const g = s[n], on4 = /^tech-(arrive|n\d)$/.test(n); if (on4 || /^tech-\w+-arrive$/.test(n)) s[n] = t => { g(t); t('#tech-world', { transform: `translate(0px,${on4 ? 480 : 0}px)` }, { dur: 800 }); }; }
 }
  // every cue also draws the line art tagged data-draw="<its name>"
  for (const k of Object.keys(s)) { const g = s[k]; s[k] = t => { g(t); t(`[data-draw="${k}"]`, { strokeDashoffset: 0 }, { dur: 900 }); }; }
  return _scene(s); };
Deck.scene({
  st1_title(t) { coinOff(t); },
  st2_official(t) { coinOff(t); }, st2_resellers() {}, st2_line() {},
  st3_flow(t) { coinTo(t, 300, 500); coinFill(t, '#F2B632'); },
  st3_model(t) { coinTo(t, 960, 500); coinFill(t, '#E25555'); t('#st3-shop', { stroke: '#E25555' }, { dur: 300 }); t('#st3-t1', { opacity: 1 }, { dur: 400, delay: 200 }); },
  st3_payee(t) { t('#st3-bad', { strokeDashoffset: 0 }, { dur: 700 }); t('#st3-str', { opacity: 1 }, { dur: 400, delay: 300 }); coinTo(t, 1620, 820, { dur: 800 }); },
  st_m_walls(t) { t('#tech-world', { opacity: 0 }, { dur: 200 }); coinOff(t); }, st_m_escape() {},
  st_tx_card(t) { coinTo(t, 150, 850); coinFill(t, '#F2B632'); t('#coin-b', { opacity: 1, transform: 'translate(510px, 850px)' }, { dur: 300 }); t('#coin-c', { opacity: 1, transform: 'translate(970px, 850px)' }, { dur: 300 }); t('#coin-labels', { opacity: 1, transform: 'translate(0px, -80px)' }, { dur: 200, delay: 200 }); },
  st9_today(t) { t('#tech-world, #coin-b, #coin-c, #coin-labels', { opacity: 0 }, { dur: 200 }); coinTo(t, 150, 450); coinFill(t, '#E25555'); },
  st9_model(t) { st9(t, 0); }, st9_payee(t) { st9(t, 1); }, st9_record(t) { st9(t, 2); },
  st10_market(t) { coinOff(t); t('#tech-world', { opacity: 0 }, { dur: 200 }); t('#st10-mkt', { opacity: 1 }, { dur: 300 }); t('#st10-pay', { opacity: 0 }, { dur: 300 }); },
  st10_path(t) { t('#st10-mkt', { opacity: 0 }, { dur: 300 }); t('#st10-pay', { opacity: 1 }, { dur: 300 }); coinTo(t, 170, 360); coinFill(t, '#F2B632'); },
  st10_router(t) { coinTo(t, 430, 360); },
  st10_gpu(t) { coinTo(t, 660, 360); },
  st10_scale() {},
  st11_now(t) { st11(t, 0); }, st11_next(t) { st11(t, 1); }, st11_then(t) { st11(t, 2); }, st11_vision(t) { st11(t, 3); }, st11_ask() {},
  st12_ada(t) { coinTo(t, 760, 470); coinFill(t, '#2FBF6C'); },
  st12_try(t) { coinOff(t); },
  st_pg_rows() {},
});
