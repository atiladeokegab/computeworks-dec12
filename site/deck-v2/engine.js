// Deck engine: a locked 1920x1080 stage where every Next plays the next cue of a scene.
// Slides: <section class="slide" data-cues="a,b,c" data-notes="..."> — one step per cue.
// HTML that should appear on a step: class="reveal" data-step="k" (k counts from 0, the arrival).
// Scenes: Deck.scene({ a(t) {...}, b(t) {...} }); t(selector, {cssProps}, {dur, delay, ease}).
// Jumping or going back replays every earlier cue instantly, so each slide opens where the
// story has got to: objects carry from slide to slide, which is what makes the deck read as one film.
(() => {
  const stage = document.getElementById('stage');
  const slides = [...stage.querySelectorAll(':scope > section.slide')];
  const cues = {};
  const EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';
  const params = new URLSearchParams(location.search);
  const still = params.get('still'); // "i.s": render slide i at step s, no chrome (for checks)
  let pristine, cur = 0, step = 0;

  const stepsOf = s => {
    const c = (s.dataset.cues || '').split(',').filter(Boolean).length;
    const r = Math.max(-1, ...[...s.querySelectorAll('.reveal[data-step]')].map(e => +e.dataset.step)) + 1;
    return Math.max(1, c, r);
  };
  const cueOf = (s, k) => (s.dataset.cues || '').split(',').map(x => x.trim())[k];

  function tween(instant) {
    const t = (sel, props, o = {}) => {
      const els = typeof sel === 'string' ? stage.querySelectorAll(sel) : [sel].flat();
      els.forEach((el, i) => {
        const delay = (o.delay || 0) + i * (o.stagger || 0);
        if (instant || !o.dur && o.dur !== undefined) { Object.assign(el.style, props); return; }
        const a = el.animate([props], { duration: o.dur ?? 700, delay, easing: o.ease || EASE, fill: 'forwards' });
        a.onfinish = () => { try { a.commitStyles(); } catch (e) { Object.assign(el.style, props); } a.cancel(); };
      });
    };
    // Count a number up (or set it) inside an element.
    t.count = (sel, to, o = {}) => stage.querySelectorAll(sel).forEach(el => {
      const fmt = o.format || (v => Math.round(v).toLocaleString('en-GB'));
      if (instant) { el.textContent = fmt(to); return; }
      const from = parseFloat(el.dataset.v || '0'), d = o.dur ?? 1200, t0 = performance.now() + (o.delay || 0);
      el.dataset.v = to;
      const tick = now => {
        const p = Math.min(1, Math.max(0, (now - t0) / d)), e = 1 - Math.pow(1 - p, 3);
        el.textContent = fmt(from + (to - from) * e);
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
    t.instant = instant;
    return t;
  }

  function run(s, k, instant) {
    const name = cueOf(s, k);
    if (name && cues[name]) cues[name](tween(instant), s);
    s.querySelectorAll('.reveal[data-step]').forEach(e => { if (+e.dataset.step === k) e.classList.add('shown'); });
  }

  // Rebuild the story up to (i, k) with no motion, then show it.
  function jump(i, k) {
    document.getAnimations().forEach(a => a.cancel());
    stage.innerHTML = pristine;
    const all = [...stage.querySelectorAll(':scope > section.slide')];
    slides.splice(0, slides.length, ...all);
    stage.classList.add('instant');
    for (let a = 0; a <= i; a++) for (let b = 0; b < (a < i ? stepsOf(all[a]) : k + 1); b++) run(all[a], b, true);
    all.forEach((s, n) => s.classList.toggle('active', n === i));
    void stage.offsetWidth;
    stage.classList.remove('instant');
    cur = i; step = k; chrome();
  }

  function next() {
    const s = slides[cur];
    if (step + 1 < stepsOf(s)) { step++; run(s, step, false); }
    else if (cur + 1 < slides.length) {
      s.classList.remove('active'); cur++; step = 0;
      slides[cur].classList.add('active'); run(slides[cur], 0, false);
    }
    chrome();
  }
  function back() {
    if (step > 0) jump(cur, step - 1);
    else if (cur > 0) jump(cur - 1, stepsOf(slides[cur - 1]) - 1);
  }

  const notes = document.createElement('div');
  notes.className = 'deck-notes';
  function chrome() {
    if (still) return;
    history.replaceState(null, '', `#${cur + 1}.${step}`);
    const bar = document.querySelector('.deck-progress');
    if (bar) bar.style.width = `${(100 * (cur + (step + 1) / stepsOf(slides[cur]))) / slides.length}%`;
    notes.innerHTML = `<b>${cur + 1} / ${slides.length} · step ${step + 1} of ${stepsOf(slides[cur])}</b><p>${slides[cur].dataset.notes || ''}</p>`;
  }

  function fit() {
    const k = Math.min(innerWidth / 1920, innerHeight / 1080);
    stage.style.transform = `translate(-50%, -50%) scale(${k})`;
  }

  window.Deck = {
    scene(map) { for (const k in map) if (k in cues) console.error(`deck: cue "${k}" is defined twice; cue names are shared by every scene`); Object.assign(cues, map); },
    start() {
      // No footer captions on screen: each .src line moves into its slide's speaker notes.
      stage.querySelectorAll('.slide .src').forEach(e => { const s = e.closest('.slide'); s.dataset.notes = `${s.dataset.notes || ''} [Source: ${e.textContent.trim()}]`; e.remove(); });
      pristine = stage.innerHTML;
      fit(); addEventListener('resize', fit);
      if (still) { document.body.classList.add('still'); const [i, k] = still.split('.').map(Number); jump(i, k || 0); return; }
      const p = document.createElement('div'); p.className = 'deck-progress'; document.body.append(p, notes);
      const [hi, hk] = (location.hash.slice(1) || '1.0').split('.').map(Number);
      jump(Math.min(slides.length, Math.max(1, hi || 1)) - 1, 0);
      for (let n = 0; n < (hk || 0); n++) next();
      addEventListener('keydown', e => {
        if (['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter'].includes(e.key)) { e.preventDefault(); next(); }
        else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); back(); }
        else if (e.key === 'f' || e.key === 'F') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
        else if (e.key === 'n' || e.key === 'N') notes.classList.toggle('open');
        else if (e.key === 'Home') jump(0, 0);
      });
      addEventListener('click', e => { if (!e.target.closest('a, button, .deck-notes')) next(); });
    },
    count: () => slides.map(stepsOf),
  };
})();
