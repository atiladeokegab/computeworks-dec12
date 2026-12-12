// Technology act (5 slides): one persistent six-node pipeline in #world; every cue is prefixed tech-.
// The rail and its styles are injected here, so the shell only needs this script tag (before Deck.start())
// and the sections from tech-slides.html. Add the cue tech-exit to the first slide after this act to hide the rail.
(() => {
  const X = [255,537,819,1101,1383,1665], NAMES = ["IntentLock","ModelProof","Spot checks","Sealed signer","One Solana tx","Verify"], Y = 400;
  document.head.insertAdjacentHTML('beforeend', `<style>
    .tx { font-family: var(--sans); font-size: 24px; fill: var(--body); }
    .tx.i { fill: var(--ink); } .tx.o { fill: var(--ours); } .tx.r { fill: var(--risk); } .tx.h { fill: var(--high); }
    .tx.m { font-family: var(--mono); letter-spacing: 0.02em; }
    .tx.k { font-family: var(--mono); letter-spacing: 0.1em; fill: var(--muted); }
    .tx.s { font-family: var(--serif); font-size: 57px; fill: var(--ink); }
    .tech-ln { fill: none; stroke-width: 4; stroke-linecap: round; stroke-linejoin: round; stroke-dasharray: 1; stroke-dashoffset: 1; }
    .tech-svg { position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; }
    .tech-tile { position: absolute; top: 490px; width: 262px; text-align: center; font-size: 24px; line-height: 1.35; color: var(--body); }
    .tech-tile b { display: block; font-weight: 400; color: var(--ink); margin-bottom: 8px; }
    .tech-node { fill: var(--bg); stroke: var(--muted); stroke-width: 3; }
  </style>`);
  document.getElementById('world').insertAdjacentHTML('beforeend', `<g id="tech-world" style="opacity:0"><g id="tech-rail" style="transform:translate(0px,0px)">
    <line x1="${X[0]}" y1="${Y}" x2="${X[5]}" y2="${Y}" stroke="var(--hair)" stroke-width="4"/>
    <path id="tech-done" class="tech-ln" pathLength="1" d="M${X[0]},${Y} L${X[5]},${Y}" stroke="var(--ours)"/>
    ${X.map((x, i) => `<circle class="tech-node" id="tech-node${i}" cx="${x}" cy="${Y}" r="16"/><text class="tx m i tech-name" id="tech-name${i}" x="${x}" y="${Y + 54}" text-anchor="middle">${NAMES[i]}</text>`).join('')}
    <circle id="tech-dot" r="9" fill="var(--high)" style="transform:translate(120px,${Y}px)"/>
  </g></g>`);

  // lit: how many nodes the call has passed; focus: node indexes this slide zooms into; down: rail parked under the picture.
  const rail = (t, lit, focus, down) => {
    t('#tech-world', { opacity: 1 }, { dur: 300 });
    t('#tech-rail', { transform: `translate(0px,${down ? 480 : 0}px)` }, { dur: 800 });
    t('#tech-done', { strokeDashoffset: lit ? 1 - (X[lit - 1] - X[0]) / (X[5] - X[0]) : 1 }, { dur: 700 });
    t('#tech-dot', { transform: `translate(${lit ? X[(focus && focus[focus.length - 1]) ?? lit - 1] : 120}px,${Y}px)` }, { dur: 700 });
    X.forEach((_, i) => {
      const on = i < lit, f = focus && focus.includes(i);
      t('#tech-node' + i, { fill: on ? 'var(--ours)' : 'var(--bg)', stroke: on ? 'var(--ours)' : 'var(--muted)', transform: `scale(${f ? 1.6 : 1})` }, { dur: 400, delay: on && !focus ? 400 : 0 });
      t('#tech-name' + i, { opacity: !focus || f ? 1 : 0.45 }, { dur: 400 });
    });
  };
  const draw = (t, name) => t(`[data-draw="${name}"]`, { strokeDashoffset: 0 }, { dur: 900 });
  const scene = { 'tech-exit'(t) { t('#tech-world', { opacity: 0 }, { dur: 200 }); } };
  scene['tech-arrive'] = t => rail(t, 0);
  for (let k = 1; k <= 6; k++) scene['tech-n' + k] = t => rail(t, k);
  // [cue, focus nodes]: each later slide parks the rail and zooms its node; lines tagged data-draw="<cue>" draw on that cue.
  const zoom = { 'tech-an': [1, 2], 'tech-key': [3], 'tech-tx': [4], 'tech-v': [5] };
  for (const [p, f] of Object.entries(zoom)) {
    scene[p + '-arrive'] = t => { rail(t, 6, f, true); draw(t, p + '-arrive'); };
    for (let k = 1; k <= 4; k++) scene[p + '-' + k] = t => draw(t, p + '-' + k);
  }
  Deck.scene(scene);
})();
