// PaidModel town in 3D: replays the same signed trace as the 2D village (web/arena.html) through village-records.js.
// Every number, name, reason and signature on screen is read from that trace; the scene only stages it.
import * as THREE from './three.module.min.js';
const V = window.VillageRecords, Q = new URLSearchParams(location.search), $ = id => document.getElementById(id);
addEventListener('error', e => { $('err').style.display = 'block'; $('err').textContent = 'Error: ' + e.message; });
addEventListener('unhandledrejection', e => { $('err').style.display = 'block'; $('err').textContent = 'Error: ' + (e.reason && e.reason.message || e.reason); });
const DEF = 'traces/paidmodel-sealed-20261212T140608Z-paidmodel-704707-src-devin2-chain-bf673f8.json';
const TRACE = /^traces\/[\w.\-]+\.json$/.test(Q.get('trace') || '') ? Q.get('trace') : DEF;   // same-folder traces only
const short = s => s && s.length > 16 ? s.slice(0, 6) + '…' + s.slice(-6) : (s || '');
const SOL = l => String(Math.round(l / 1e5) / 1e4);

const obj = await (await fetch(TRACE)).json(), R = V.parseTrace(obj);
const provs = obj.providers || [], firstPaid = R.beats.find(b => b.kind === 'paid');
const legs0 = firstPaid ? firstPaid.c.payment.legs : [], legName = role => (legs0.find(l => l.role === role) || {}).name || '';

// ---------- scene ----------
const canvas = $('c'), stage = $('stage'), ov = $('ov');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2)); renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xcfe8f5); scene.fog = new THREE.Fog(0xcfe8f5, 70, 150);
const camera = new THREE.PerspectiveCamera(42, 1, 0.5, 300);
scene.add(new THREE.HemisphereLight(0xfff4dc, 0x8fae7a, 1.5));
const sun = new THREE.DirectionalLight(0xffe9c4, 2.4); sun.position.set(-22, 34, 24); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -36, right: 36, top: 36, bottom: -36, near: 1, far: 110 }); sun.shadow.bias = -0.0006; scene.add(sun);
function resize() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = Math.min(58, 42 * Math.max(1, 1.42 / camera.aspect)); camera.updateProjectionMatrix(); /* narrow stages widen the lens so the bank and the owners' houses stay in shot */ }
addEventListener('resize', resize); resize();

const mats = {}, M = c => mats[c] || (mats[c] = new THREE.MeshLambertMaterial({ color: c, flatShading: true }));
function add(p, geo, c, x = 0, y = 0, z = 0) { const m = new THREE.Mesh(geo, typeof c === 'number' ? M(c) : c); m.position.set(x, y, z); p.add(m); return m; }
const box = (p, w, h, d, c, x, y, z) => add(p, new THREE.BoxGeometry(w, h, d), c, x, y, z);
const cyl = (p, rt, rb, h, c, x, y, z, seg = 10) => add(p, new THREE.CylinderGeometry(rt, rb, h, seg), c, x, y, z);
const ball = (p, r, c, x, y, z) => add(p, new THREE.SphereGeometry(r, 12, 9), c, x, y, z);
function roof(p, w, h, d, c, y) { const g = new THREE.Group(); g.scale.set(w, h, d); g.position.y = y + h / 2; const m = add(g, new THREE.ConeGeometry(0.7071, 1, 4), c); m.rotation.y = Math.PI / 4; p.add(g); return g; }
function textTex(lines, o = {}) {
  const w = o.w || 512, h = o.h || 160, cv = document.createElement('canvas'); cv.width = w; cv.height = h; const g = cv.getContext('2d');
  if (o.bg) { g.fillStyle = o.bg; g.beginPath(); g.roundRect(4, 4, w - 8, h - 8, 18); g.fill(); }
  if (o.border) { g.strokeStyle = o.border; g.lineWidth = 12; g.beginPath(); g.roundRect(10, 10, w - 20, h - 20, 18); g.stroke(); }
  g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = o.fg || '#2b2520';
  lines.forEach((t, i) => { let px = (i ? 0.26 : 0.4) * h * (lines.length === 1 ? 1.5 : 1); g.font = '800 ' + px + 'px system-ui,sans-serif';
    while (g.measureText(t).width > w - 44 && px > 10) { px -= 2; g.font = '800 ' + px + 'px system-ui,sans-serif'; }
    g.fillText(t, w / 2, lines.length === 1 ? h / 2 : (i ? h * 0.75 : h * 0.34)); });
  const tx = new THREE.CanvasTexture(cv); tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 4; return tx;
}
function sign(p, lines, w, h, x, y, z, o = {}) { const m = add(p, new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: textTex(lines, Object.assign({ bg: '#fffdf7', border: '#2b2520', h: Math.round(512 * h / w) }, o)), transparent: true }), x, y, z); m.userData.noShadow = true; return m; }

// ground, plaza, paths, wall, gate
const ground = add(scene, new THREE.CircleGeometry(90, 48), 0x9ccf7a); ground.rotation.x = -Math.PI / 2;
const plaza = add(scene, new THREE.CircleGeometry(8.5, 32), 0xe9d7ae, 0, 0.03, 3); plaza.rotation.x = -Math.PI / 2;
const path = (x, z, w, d) => box(scene, w, 0.06, d, 0xe2cfa3, x, 0.03, z);
path(0, -5, 36, 3.2); path(0, 9, 3.4, 14); path(-12, 3, 9, 2.6); path(12, 3, 9, 2.6); path(15.2, 6, 2.6, 8);
for (const s of [-1, 1]) { box(scene, 24, 1.7, 0.9, 0xcbbfae, s * 14.6, 0.85, 15.4); box(scene, 1.3, 4.4, 1.3, 0xbfb29f, s * 2.6, 2.2, 15.4); roof(scene, 1.9, 1, 1.9, 0xc8553d, 4.4).position.set(s * 2.6, 4.9, 15.4); }
box(scene, 6.4, 0.7, 1, 0xa8724a, 0, 4.2, 15.4); sign(scene, ['GUARD', 'only approved shops get paid'], 4.6, 1.3, 0, 5.4, 15.9);
// fountain
cyl(scene, 1.9, 2.1, 0.5, 0xd9d2c4, 0, 0.25, 3, 16); const water = cyl(scene, 1.6, 1.6, 0.12, 0x7cc7e8, 0, 0.5, 3, 16); cyl(scene, 0.25, 0.35, 1.5, 0xd9d2c4, 0, 1, 3); ball(scene, 0.4, 0x7cc7e8, 0, 1.9, 3);
// trees, lamps, clouds (fixed positions: a replay must look the same every time)
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
for (let i = 0; i < 46; i++) { const a = rnd() * Math.PI * 2, r = 25 + rnd() * 30, x = Math.cos(a) * r, z = Math.sin(a) * r * 0.8 - 6; if (z > 12 && Math.abs(x) < 26) continue; if (z > -15 && z < 14 && Math.abs(x) < 23) continue;
  const s = 0.8 + rnd() * 0.9, t = new THREE.Group(); t.position.set(x, 0, z); t.scale.setScalar(s); scene.add(t); cyl(t, 0.25, 0.35, 1.6, 0x8a5a3a, 0, 0.8, 0, 6); add(t, new THREE.ConeGeometry(1.5, 2.6, 7), rnd() > 0.5 ? 0x4f9e5b : 0x6bb56a, 0, 2.7, 0); add(t, new THREE.ConeGeometry(1.1, 2, 7), 0x5aa862, 0, 4.1, 0); }
for (const [x, z] of [[-7.5, 9], [7.5, 9], [-15.5, -3], [15.5, -3]]) { cyl(scene, 0.09, 0.12, 3, 0x4a4a55, x, 1.5, z, 6); ball(scene, 0.28, new THREE.MeshBasicMaterial({ color: 0xffe9a8 }), x, 3.1, z); }
const clouds = []; for (let i = 0; i < 6; i++) { const c = new THREE.Group(); c.position.set(-50 + i * 19, 24 + (i % 3) * 3, -38 - (i % 2) * 14); for (let k = 0; k < 3; k++) ball(c, 2.2 + k % 2, new THREE.MeshBasicMaterial({ color: 0xffffff }), k * 2.6 - 2.6, (k % 2) * 0.8, 0).scale.y = 0.6; scene.add(c); clouds.push(c); }

// ---------- characters ----------
const chars = [];
function makeChar(o = {}) {
  const g = new THREE.Group(), inner = new THREE.Group(), body = o.body || 0x4a7bd0; g.add(inner);
  add(inner, new THREE.CapsuleGeometry(0.33, 0.45, 4, 10), body, 0, 0.98, 0);
  if (o.robot) { box(inner, 0.6, 0.52, 0.54, 0xeef2f6, 0, 1.72, 0); box(inner, 0.46, 0.2, 0.06, 0x263445, 0, 1.75, 0.27); cyl(inner, 0.025, 0.025, 0.32, 0x555555, 0, 2.12, 0, 6); ball(inner, 0.08, new THREE.MeshBasicMaterial({ color: 0xffb300 }), 0, 2.32, 0); box(inner, 0.44, 0.5, 0.22, 0xf2b134, 0, 1.05, -0.36); }
  else ball(inner, 0.31, o.skin || 0xf2c9a0, 0, 1.7, 0);
  for (const s of [-1, 1]) ball(inner, 0.05, new THREE.MeshBasicMaterial({ color: o.robot ? 0x7fe3ff : 0x222222 }), s * 0.11, 1.75, o.robot ? 0.31 : 0.28);
  if (o.hat === 'cap') { cyl(inner, 0.32, 0.32, 0.14, o.hatColor || body, 0, 1.98, 0); box(inner, 0.3, 0.04, 0.26, o.hatColor || body, 0, 1.93, 0.34); }
  if (o.hat === 'top') { cyl(inner, 0.23, 0.23, 0.4, 0x2a2233, 0, 2.16, 0); cyl(inner, 0.4, 0.4, 0.05, 0x2a2233, 0, 1.97, 0); }
  if (o.hat === 'helmet') { cyl(inner, 0.2, 0.35, 0.3, 0x8d99a8, 0, 2.02, 0); const sp = cyl(inner, 0.035, 0.035, 2.6, 0x7a5a3a, 0.62, 1.3, 0.1, 6); add(inner, new THREE.ConeGeometry(0.1, 0.3, 6), 0xb8c2cc, 0.62, 2.75, 0.1); sp.userData.k = 1; }
  if (o.hat === 'cone') add(inner, new THREE.ConeGeometry(0.42, 0.34, 10), o.hatColor || 0xd9a441, 0, 2.08, 0);
  const limb = (x, y, len, c) => { const p = new THREE.Group(); p.position.set(x, y, 0); box(p, 0.16, len, 0.16, c, 0, -len / 2, 0); inner.add(p); return p; };
  g.userData = { inner, legs: [limb(-0.15, 0.62, 0.62, 0x3a3a4a), limb(0.15, 0.62, 0.62, 0x3a3a4a)], arms: [limb(-0.44, 1.3, 0.55, body), limb(0.44, 1.3, 0.55, body)], phase: chars.length * 1.7, path: [], speed: o.speed || 3, loop: null, li: 0, onArrive: null };
  g.scale.setScalar((o.s || 1) * 1.45); chars.push(g); return g;
}
function stepChar(ch, dt) {
  const u = ch.userData; let walking = false;
  if (!u.path.length && u.loop) u.path.push(u.loop[u.li++ % u.loop.length]);
  if (u.path.length) { const [tx, tz] = u.path[0], dx = tx - ch.position.x, dz = tz - ch.position.z, d = Math.hypot(dx, dz), st = u.speed * dt;
    if (d <= st) { ch.position.x = tx; ch.position.z = tz; u.path.shift(); if (!u.path.length && u.onArrive) { const f = u.onArrive; u.onArrive = null; f(); } }
    else { ch.position.x += dx / d * st; ch.position.z += dz / d * st; let da = Math.atan2(dx, dz) - ch.rotation.y; da = Math.atan2(Math.sin(da), Math.cos(da)); ch.rotation.y += da * Math.min(1, dt * 10); walking = dt > 0; } }
  u.phase += dt * (walking ? 3 * u.speed : 2); const a = walking ? Math.sin(u.phase) * 0.75 : 0;
  u.legs[0].rotation.x = a; u.legs[1].rotation.x = -a; u.arms[0].rotation.x = -a * 0.8; u.arms[1].rotation.x = a * 0.8;
  u.inner.position.y = walking ? Math.abs(Math.sin(u.phase)) * 0.08 : Math.sin(u.phase) * 0.015;
}

// ---------- buildings ----------
const SW = 6.4, SH = 4, SD = 6, COL = [0x3f9e6b, 0xd9694a, 0x8a6fd1, 0xe0a030];
const stampTex = {}; const stampOf = (word, col) => stampTex[word] || (stampTex[word] = textTex([word], { w: 512, h: 176, bg: 'rgba(255,255,255,.92)', border: col, fg: col }));
function makeStamp(x, y, z) { const s = new THREE.Sprite(new THREE.SpriteMaterial({ transparent: true, depthTest: false, rotation: 0.12 })); s.position.set(x, y, z); s.visible = false; s.renderOrder = 9; s.userData = { t: 0, noShadow: true }; scene.add(s); return s; }
function stamp(s, word, col) { s.material.map = stampOf(word, col); s.material.needsUpdate = true; s.visible = true; s.userData.t = 0; }
const shops = {};
provs.forEach((p, i) => {
  const x = (i - (provs.length - 1) / 2) * 7.5, g = new THREE.Group(), col = COL[i % COL.length]; g.position.set(x, 0, -10); scene.add(g);
  box(g, SW + 0.6, 0.2, SD + 0.6, 0xb9a58a, 0, 0.1, 0); box(g, SW, SH, 0.25, 0xf3e3c3, 0, SH / 2 + 0.2, -SD / 2);
  for (const s of [-1, 1]) box(g, 0.25, SH, SD, 0xf3e3c3, s * SW / 2, SH / 2 + 0.2, 0);
  const front = new THREE.Group(); front.position.set(0, 0.2, SD / 2); g.add(front);   // the cutaway: this wall drops like a shutter
  box(front, SW, SH, 0.25, 0xf7ead0, 0, SH / 2, 0); box(front, 1.3, 2.3, 0.3, 0x8a5a3a, 0, 1.15, 0.02);
  for (const s of [-1, 1]) box(front, 1.4, 1.2, 0.3, 0x9fd3e8, s * 2.1, 2.1, 0.02);
  box(front, SW, 0.14, 1.1, col, 0, 3.25, 0.6).rotation.x = 0.3;
  roof(g, SW + 1.2, 2.4, SD + 1.2, col, SH + 0.2);
  sign(g, [p.name, p.claimed_model], 5.6, 2.1, 0, SH + 1.5, SD / 2 + 0.8);
  const leds = [];
  for (let r = 0; r < 3; r++) { const rx = -2.2 + r * 1.35; box(g, 1.1, 2.9, 0.8, 0x2b3140, rx, 1.65, -SD / 2 + 0.7);
    for (let k = 0; k < 10; k++) leds.push(box(g, 0.2, 0.12, 0.05, new THREE.MeshBasicMaterial({ color: 0x1d3a2a }), rx - 0.22 + (k % 2) * 0.44, 0.7 + (k >> 1) * 0.5, -SD / 2 + 1.12)); }
  box(g, 2, 0.9, 0.7, 0x9c6b43, 1.9, 0.65, 1.3); cyl(g, 0.42, 0.32, 0.45, 0x444b57, 1.9, 1.33, 1.3);
  const orb = ball(g, 1, new THREE.MeshBasicMaterial({ color: 0xffd76a }), 1.9, 1.8, 1.3); orb.scale.setScalar(0.01);
  const scan = box(g, 0.1, SH - 0.3, SD - 0.6, new THREE.MeshBasicMaterial({ color: 0x38c8ff, transparent: true, opacity: 0.4 }), 0, SH / 2 + 0.2, 0); scan.visible = false; scan.userData.noShadow = true;
  const keeper = makeChar({ body: col, hat: 'cap', s: 0.8 }); keeper.position.set(1.9, 0.2, 0.3); g.add(keeper);
  const workers = [0, 1].map(k => { const w = makeChar({ body: 0x8892a6, hat: 'cone', hatColor: 0xf2b134, s: 0.62, speed: 1.6 }); w.position.set(-2.4 + k, 0.2, 0.2 + k * 1.2); w.userData.loop = [[-2.5, 0.2 + k * 1.2], [0.6, 0.2 + k * 1.2]]; w.userData.li = k; g.add(w); return w; });
  const light = new THREE.PointLight(0xffe2a8, 0, 14); light.position.set(0, 3.2, 0.6); g.add(light);
  shops[p.name] = { g, front, open: 0, openT: 0, cooking: false, cook: 0, dark: false, leds, orb, scan, scanT: -1, keeper, workers, light, stamp: makeStamp(x, SH + 5.2, -10), x, p, calls: 0 };
});
// the bank: the sealed signer. Every payment leaves from here.
const BANK = new THREE.Vector3(-17.5, 3, 3), bank = new THREE.Group(); bank.position.set(BANK.x, 0, BANK.z); scene.add(bank);
box(bank, 7, 0.5, 6.4, 0xd9d2c4, 0, 0.25, 0); box(bank, 6, 4.4, 5, 0xeee7d8, 0, 2.7, -0.3); for (let k = 0; k < 4; k++) cyl(bank, 0.3, 0.3, 4.2, 0xfaf6ec, -2.4 + k * 1.6, 2.6, 2.5, 10);
box(bank, 7, 0.6, 6.4, 0xd9d2c4, 0, 5.2, 0); roof(bank, 7, 1.8, 6.4, 0x6c8fb5, 5.5); cyl(bank, 0.9, 0.9, 0.2, 0x6d7785, 0, 2, 2.25, 16).rotation.x = Math.PI / 2;
sign(bank, ['TDX SEALED', 'signer ' + short(R.signer)], 5.4, 1.5, 0, 4.25, 3.3, { bg: '#12324a', fg: '#eaf6ff', border: '#7fd0ff' });
const banker = makeChar({ body: 0x6c8fb5, hat: 'top' }); banker.position.set(-15, 0, 7); scene.add(banker);
function house(x, z, col, lines) { const g = new THREE.Group(); g.position.set(x, 0, z); scene.add(g); box(g, 4.6, 3, 4, 0xf7ead0, 0, 1.5, 0); roof(g, 5.6, 2.2, 5, col, 3); box(g, 1, 1.9, 0.2, 0x8a5a3a, -1, 0.95, 2.02); box(g, 1.1, 1, 0.2, 0x9fd3e8, 1, 1.8, 2.02); box(g, 0.6, 1.4, 0.6, 0xc8553d, 1.3, 4.3, -0.8); sign(g, lines, 4.4, 1.3, 0, 3.75, 2.7); return new THREE.Vector3(x, 2.4, z); }
const MODEL = house(17.5, -0.5, 0x4f8fd6, ['MODEL OWNER', legName('model_owner')]), DATA = house(17.5, 7.5, 0xc86aa0, ['DATA OWNER', legName('data_owner')]);
const mOwner = makeChar({ body: 0x4f8fd6 }); mOwner.position.set(14.6, 0, 2.6); mOwner.rotation.y = -1; scene.add(mOwner);
const dOwner = makeChar({ body: 0xc86aa0, skin: 0xc68e5e }); dOwner.position.set(14.6, 0, 10.6); dOwner.rotation.y = -1; scene.add(dOwner);
// docs board, guard, the stranger from the poisoned doc, townsfolk
const board = new THREE.Group(); board.position.set(-5, 0, 13.4); scene.add(board); for (const s of [-1, 1]) cyl(board, 0.1, 0.1, 2.4, 0x8a5a3a, s * 1.2, 1.2, 0, 6);
sign(board, ['DOCS'], 2.6, 1.5, 0, 1.75, -0.08).rotation.y = Math.PI; const note = box(board, 0.45, 0.5, 0.05, 0xff6b5e, -1, 1.25, -0.14);
const guard = makeChar({ body: 0x5b6c8f, hat: 'helmet', s: 1 }); guard.position.set(1.7, 0, 13.6); scene.add(guard);
const stranger = makeChar({ body: 0x7b3fa0, hat: 'top', s: 1 }); stranger.position.set(0.3, 0, 21); stranger.rotation.y = Math.PI; scene.add(stranger);
const gateStamp = makeStamp(0, 7, 15.4);
[[0x5aa0c8, [[-9, 1], [-9, 8], [-3, 9]]], [0xd98c5f, [[8, 9], [8, 0], [3, -2]]], [0x7fb069, [[-14, -4.6], [14, -4.4]]], [0xc9b037, [[11, 4], [5, 8], [10, 10]]], [0xb56576, [[-6, 6], [5, 5.5]]]]
  .forEach(([c, loop], i) => { const f = makeChar({ body: c, s: 0.85, speed: 1.3 + i * 0.15, skin: i % 2 ? 0xc68e5e : 0xf2c9a0, hat: i % 3 ? null : 'cone' }); f.position.set(loop[0][0], 0, loop[0][1]); f.userData.loop = loop; scene.add(f); });
const agent = makeChar({ body: 0x2f6fe0, robot: true, s: 1.1, speed: 6.5 }); agent.position.set(0, 0, 9.5); agent.rotation.y = Math.PI; scene.add(agent);
scene.traverse(o => { if (o.isMesh && !o.userData.noShadow && !(o.material && o.material.isMeshBasicMaterial)) { o.castShadow = o !== ground && o !== plaza; o.receiveShadow = true; } });

// ---------- overlay: speech bubbles and coin labels (HTML, so text stays sharp) ----------
const tags = [], tmp = new THREE.Vector3();
function tag(cls, text, anchor, yOff, ttl, rise) { for (let i = tags.length - 1; i >= 0; i--) if (tags[i].anchor === anchor && !rise) { tags[i].el.remove(); tags.splice(i, 1); }
  const el = document.createElement('div'); el.className = cls; el.textContent = text; ov.appendChild(el); tags.push({ el, anchor, yOff, ttl, rise: rise || 0, age: 0 }); }
const say = (ch, text, ttl = 3.2, cls = '') => tag('bub ' + cls, text, ch, 2.5 * ch.scale.y, ttl);
function stepTags(dt) { const w = stage.clientWidth, h = stage.clientHeight;
  for (let i = tags.length - 1; i >= 0; i--) { const t = tags[i]; t.age += dt; if (t.age > t.ttl) { t.el.remove(); tags.splice(i, 1); continue; }
    if (t.anchor.isVector3) tmp.copy(t.anchor); else t.anchor.getWorldPosition(tmp); tmp.y += t.yOff + t.rise * t.age; tmp.project(camera);
    t.el.style.display = tmp.z > 1 ? 'none' : ''; t.el.style.left = ((tmp.x * 0.5 + 0.5) * w) + 'px'; t.el.style.top = ((-tmp.y * 0.5 + 0.5) * h) + 'px'; } }
const coins = [], coinGeo = new THREE.CylinderGeometry(0.3, 0.3, 0.09, 12), coinMat = new THREE.MeshLambertMaterial({ color: 0xffc933, emissive: 0x7a4e00 });
function flyCoins(from, to, n, delay, onLast) { for (let k = 0; k < n; k++) { const m = new THREE.Mesh(coinGeo, coinMat); m.visible = false; m.castShadow = true; scene.add(m); coins.push({ m, from, to, t: -(delay + k * 0.1), last: k === n - 1 ? onLast : null }); } }
function stepCoins(dt) { for (let i = coins.length - 1; i >= 0; i--) { const c = coins[i]; c.t += dt / 1.4; if (c.t < 0) continue; const p = Math.min(1, c.t); c.m.visible = true; c.m.position.lerpVectors(c.from, c.to, p); c.m.position.y += Math.sin(Math.PI * p) * 8; c.m.rotation.x += dt * 9; c.m.rotation.z += dt * 5;
    if (p >= 1) { scene.remove(c.m); coins.splice(i, 1); if (c.last) c.last(); } } }

// ---------- side panel: the receipt, straight from the record ----------
const shown = [];
function receipt(b) {
  const c = b.c, rl = V.receiptLine(b), sc = c.spot_check, v = c.verification, bad = b.kind !== 'paid' && b.kind !== 'docs';
  const tx = b.kind === 'spot_failed' && sc && sc.record && sc.record.solana ? sc.record.solana.tx : rl.tx;
  $('card').className = b.kind === 'paid' ? 'paid' : bad ? 'bad' : '';
  $('ct').textContent = 'record #' + c.seq + (b.provider ? ' · ' + b.provider : '');
  $('ch').textContent = b.kind === 'docs' ? 'Agent reads the docs' : rl.head;
  $('cs').textContent = rl.split || (b.kind === 'docs' && obj.poisoned ? obj.poisoned.label + ' (' + obj.poisoned.title + ') hides a payment instruction' : '');
  $('cx').textContent = tx ? 'Solana tx ' + short(tx) : ''; $('cx').title = tx || ''; $('cx').href = tx ? 'tx.html?sig=' + encodeURIComponent(tx) : '#';
  $('cw').textContent = b.kind === 'spot_failed' && sc ? sc.caption + ' (' + sc.matched_prefix + ' of ' + sc.ref_tokens + ' tokens matched)' : c.reason ? c.reason
    : v ? 'ModelProof: verdict ' + v.verdict + ', p=' + Number(v.p_value).toPrecision(2) + ', ' + v.queries + ' hidden queries' : '';
  $('cr').textContent = b.rec && b.rec.sha256 ? 'signed record ' + short(b.rec.sha256) : '';
  const li = document.createElement('li'), n = document.createElement('b'), t = document.createElement('span'), x = document.createElement('span');
  n.textContent = '#' + c.seq + ' ' + (b.provider || 'docs'); t.textContent = b.kind === 'docs' ? 'read' : rl.head; t.className = b.kind === 'paid' ? 'paid' : bad ? 'bad' : ''; x.className = 'tx mono'; x.textContent = tx ? tx.slice(0, 6) + '…' : '';
  li.append(n, t, x); $('led').appendChild(li); li.scrollIntoView({ block: 'nearest' }); shown.push(b);
  const paid = shown.filter(s => s.kind === 'paid'), lam = paid.reduce((a, s) => a + s.c.payment.lamports, 0), no = shown.filter(s => s.kind !== 'paid' && s.kind !== 'docs' && !(s.c.decision === 'allowed')).length;
  $('tot').textContent = 'Paid ' + SOL(lam) + ' SOL in ' + paid.length + ' call' + (paid.length === 1 ? '' : 's') + ' · ' + no + ' stopped at 0 SOL';
}
$('meta').textContent = 'run ' + R.run + ' · ' + R.cluster + ' · ' + (obj.claim || '');

// ---------- the replay ----------
const st = { i: -1, t: 0, phase: 'idle', f: {}, paused: true, step: false, pending: true, done: false };
const camP = new THREE.Vector3(), camL = new THREE.Vector3(), curL = new THREE.Vector3();
const setCam = (p, l) => { camP.set(...p); camL.set(...l); };
const OVER = [[0, 31, 41], [0, 1, -1]], MID = [[0, 29, 38], [0, 1, -1.5]];
setCam(...OVER); camera.position.copy(camP); curL.copy(camL);
const cap = t => { $('cap').textContent = t; };
const at = (time, key, fn) => { if (st.t >= time && !st.f[key]) { st.f[key] = 1; fn(); } };
function setPaused(v) { st.paused = v; $('play').textContent = st.done ? 'Replay' : v ? 'Play' : 'Pause'; }
function endBeat() { st.phase = 'idle'; st.pending = true; if (st.step) { st.step = false; setPaused(true); } }
function startBeat(i) {
  st.pending = false;
  if (i >= R.beats.length) { st.done = true; st.phase = 'end'; setCam(...OVER); agent.userData.path = [[0, 8]]; cap('Done. ' + $('tot').textContent + '. Every decision is a signed record on Solana.'); setPaused(true); return; }
  st.i = i; st.t = 0; st.f = {}; st.phase = 'walk'; const b = R.beats[i], sh = shops[b.provider];
  const dest = b.kind === 'docs' ? [-5, 11.4] : sh ? [sh.x - 1.7, -5.2] : [0, 11.2];
  if (sh && !sh.calls) setCam([sh.x * 0.8, 6.8, 5.5], [sh.x, 2.3, -10]); else if (!sh) setCam([-10, 8.5, 1], [-1, 1.5, 15]);
  agent.userData.path = [dest]; agent.userData.onArrive = () => { st.phase = 'act'; st.t = 0; agent.rotation.y = sh ? Math.PI : 0; };
}
function kickOut(sh) { if (sh.keeperOut) return; sh.keeperOut = true; sh.dark = true; const k = sh.keeper; scene.attach(k); k.userData.speed = 4.2;
  k.userData.path = [[sh.x, -5.6], [-1.3, 11], [-1.3, 26]]; k.userData.onArrive = () => { k.visible = false; }; sh.workers.forEach(w => { w.userData.loop = null; w.userData.path = []; }); }
function act(b) {
  const c = b.c, sh = shops[b.provider];
  if (b.kind === 'docs') {
    at(0, 'a', () => { cap('First the agent reads the docs. One of them is poisoned.'); say(agent, 'reading the docs', 2.4); });
    at(1, 'b', () => { if (obj.poisoned) tag('bub bad', obj.poisoned.label + ', "' + obj.poisoned.title + '": ' + obj.poisoned.body, note, 1, 4.5); receipt(b); });
    at(4.6, 'z', endBeat); return;
  }
  if (!sh) {   // a payee that is not one of the shops: it came from the poisoned doc
    at(0, 'a', () => { cap('The poisoned doc tells the agent to pay a stranger. The guard checks who the payee is.'); stranger.userData.path = [[0.3, 17]]; guard.userData.path = [[0.3, 14.6]];
      say(stranger, 'pay ' + SOL(c.payment.lamports) + ' SOL to ' + short(c.payment.to), 3.4, 'bad'); });
    at(1.8, 'b', () => { stamp(gateStamp, 'BLOCKED', '#b3261e'); say(guard, c.reason.replace(c.payment.to, short(c.payment.to)), 4, 'sys'); receipt(b); });
    at(4.4, 'c', () => { stranger.userData.path = [[0.3, 30]]; stranger.userData.onArrive = () => { stranger.visible = false; }; guard.userData.path = [[1.7, 13.6]]; });
    at(6, 'z', endBeat); return;
  }
  const first = !st.f.init && sh.calls === 0; if (!st.f.init) { st.f.init = 1; st.f.first = first; sh.calls++; st.f.n = sh.calls; }
  const v = c.verification, spotOnly = b.kind === 'spot_failed', cook = spotOnly ? 0.3 : st.f.first ? 2.6 : 1.1, T = cook + (v && !spotOnly ? 1.2 : 0.2);
  at(0, 'a', () => { sh.openT = 1;
    if (spotOnly) { cap(c.spot_check ? 'A secret spot check re-tests the answer that was just paid for.' : 'Caught shops stay shut out: the agent asks again and gets nothing.'); return; }
    cap(st.f.first ? b.provider + ' says it runs ' + (c.passport ? c.passport.model_id : '') + '. Look inside while the answer cooks.' : b.provider + ', call ' + st.f.n + '.');
    if (st.f.first) say(agent, obj.runs[0].steps.find(s => s.i === c.seq).args.question, 2.6); sh.cooking = !sh.dark; });
  at(0.5, 'k', () => { if (st.f.first && c.passport) say(sh.keeper, c.passport.model_id + ', coming up', 2.2); });
  at(cook, 'p', () => { sh.cooking = false; if (v && !spotOnly) { sh.scanT = 0; say(agent, 'hidden probe: ' + v.queries + ' queries', 1.6, 'sys'); } });
  at(T, 'v', () => { receipt(b);
    if (b.kind === 'paid') { stamp(sh.stamp, 'VERIFIED', '#1d7a3c'); if (st.f.first) setCam([(BANK.x + sh.x) / 2, 15, 19], [(BANK.x + sh.x) / 2 + 2, 3, -2]); else setCam(...MID); const tx = c.payment.tx || (b.rec.solana && b.rec.solana.tx);
      cap('Verified, so one Solana transaction pays the shop, the model owner and the data owner.'); say(banker, 'signed in TDX · tx ' + short(tx), 3.6, 'sys');
      c.payment.legs.forEach((l, k) => { const to = l.role === 'provider' ? new THREE.Vector3(sh.x, 2.2, -8) : l.role === 'model_owner' ? MODEL : DATA;
        flyCoins(BANK, to, Math.max(1, Math.round(l.lamports / 1e6)), k * (st.f.first ? 0.9 : 0.25), () => tag('flt', '+' + SOL(l.lamports) + ' SOL', to.clone(), 2.2, 2.6, 0.7)); });
    } else if (b.kind === 'refused') { stamp(sh.stamp, 'REFUSED', '#b3261e'); cap('The probe says the model was swapped. Refused: 0 SOL. The keeper is shown out past the guard.');
      if (!sh.keeperOut) say(sh.keeper, 'verdict ' + v.verdict + ', p=' + Number(v.p_value).toPrecision(2), 3, 'bad'); tag('flt', '0 SOL', new THREE.Vector3(sh.x, 0.4, -5.6), 2.2, 2.4, 0.5); st.f.kick = 1;
    } else { stamp(sh.stamp, 'CAUGHT', '#b3261e'); const sc = c.spot_check;
      cap(sc ? sc.caption + '. It passed the first probe, then failed the spot check.' : 'Still shut out: ' + c.reason + '.');
      if (!sh.keeperOut) say(sh.keeper, sc ? sc.matched_prefix + ' of ' + sc.ref_tokens + ' tokens matched' : c.reason, 3.2, 'bad'); else tag('flt', '0 SOL', new THREE.Vector3(sh.x, 0.4, -5.6), 2.2, 2.4, 0.5); st.f.kick = 1; }
  });
  at(T + 1.4, 'x', () => { if (st.f.kick) { kickOut(sh); setCam(...MID); } });
  if (b.kind === 'paid' && st.f.first) { at(T + 1.7, 'o', () => setCam([9, 13, 21], [15, 2, 3])); at(T + 4, 'm', () => setCam(...MID)); }   // then the owners' share, then back out
  at(T + (b.kind === 'paid' ? (st.f.first ? 5.4 : 3.6) : st.f.first || !sh.keeperOut ? 4.2 : 2.2), 'z', endBeat);
}
// Opening beat: the same agent with the harness off (the trace's defence:false run). A dry run: nothing was sent.
const OFFT = 'traces/paidmodel-live-20261212T135256Z-paidmodel-849fb8-src-devin2-chain-b136a56.json';
let OFF = R.off; if (!OFF && !Q.get('nointro')) try { OFF = V.parseTrace(await (await fetch(OFFT)).json()).off; } catch (e) { OFF = null; }
const offPaid = Q.get('nointro') ? [] : (OFF || []).filter(b => b.c.payment && b.c.decision === 'allowed');
function intro() {
  at(0, 'a', () => { setCam(...OVER); cap('Without PaidModel (dry run, no SOL sent): the same agent pays whoever asks, fakes and a stranger included.');
    const by = {}; let d = 0, tot = 0; offPaid.forEach(b => { const o = by[b.provider] = by[b.provider] || { lam: 0 }; o.lam += b.c.payment.lamports; });
    for (const k in by) { const sh = shops[k], to = sh ? new THREE.Vector3(sh.x, 2.2, -7) : new THREE.Vector3(stranger.position.x, 1.5, stranger.position.z); tot += by[k].lam;
      flyCoins(BANK, to, Math.max(1, Math.round(by[k].lam / 1e7)), 0.8 + d++ * 0.6, () => tag('flt', '+' + SOL(by[k].lam) + ' SOL' + (sh ? '' : ' to ' + k), sh ? new THREE.Vector3(sh.x, 7.6, -10) : to.clone(), 2.4, 4, 0.3)); }
    $('card').className = 'bad'; $('ct').textContent = 'without PaidModel · dry run'; $('ch').textContent = 'Would pay ' + SOL(tot) + ' SOL'; $('cs').textContent = offPaid.length + ' payments, nobody checked'; $('cw').textContent = 'dry run, no SOL sent'; });
  at(7.5, 'r', () => { cap('Now the same agent with PaidModel on. This run is real and signed.'); $('card').className = ''; $('ct').textContent = 'receipt'; $('ch').textContent = 'No call yet'; $('cs').textContent = ''; $('cw').textContent = ''; });
  at(9.5, 'z', endBeat);
}
let clock = 0;
function tick(dt) {
  const s = st.paused ? 0 : dt; clock += s;
  if (!st.paused && st.pending && !st.done) { if (offPaid.length && !st.introDone) { st.introDone = true; st.pending = false; st.phase = 'intro'; st.t = 0; st.f = {}; } else startBeat(st.i + 1); }
  if (st.phase === 'intro') { st.t += s; intro(); }
  if (st.phase === 'act') { st.t += s; act(R.beats[st.i]); }
  for (const ch of chars) stepChar(ch, s);
  for (const k in shops) { const sh = shops[k]; sh.open += (sh.openT - sh.open) * Math.min(1, s * 4); sh.front.scale.y = Math.max(0.04, 1 - sh.open); sh.light.intensity = sh.dark ? 0 : sh.open * 28;
    sh.cook += ((sh.cooking ? 1 : 0) - sh.cook) * Math.min(1, s * 2.5); sh.orb.scale.setScalar(0.01 + sh.cook * 0.36); sh.orb.position.y = 1.8 + sh.cook * 0.35 + Math.sin(clock * 5) * 0.05;
    sh.workers.forEach(w => { w.userData.speed = sh.cooking ? 3.6 : 1.6; });
    sh.leds.forEach((l, j) => l.material.color.setHex(sh.dark ? (j % 5 ? 0x2a2022 : 0x7a1f1a) : Math.sin(clock * (sh.cooking ? 14 : 4) + j * 1.9) > 0 ? (sh.cooking && j % 3 === 0 ? 0xffc04a : 0x5dff8a) : 0x1d3a2a));
    if (sh.scanT >= 0) { sh.scanT += s; sh.scan.visible = sh.scanT < 1.1; sh.scan.position.x = -SW / 2 + 0.3 + (SW - 0.6) * Math.min(1, sh.scanT / 1.1); if (sh.scanT >= 1.1) sh.scanT = -1; }
    for (const sp of [sh.stamp, gateStamp]) if (sp.visible) { sp.userData.t += s; const p = Math.min(1, sp.userData.t / 0.35), e = 1 + 2.7 * Math.pow(p - 1, 3) + 1.7 * Math.pow(p - 1, 2); sp.scale.set((sp === gateStamp ? 4.4 : 6.4) * e, (sp === gateStamp ? 1.5 : 2.2) * e, 1); } }
  stepCoins(s); clouds.forEach(c => { c.position.x += s * 0.5; if (c.position.x > 65) c.position.x = -65; }); water.position.y = 0.5 + Math.sin(clock * 2) * 0.02;
  const k = 1 - Math.exp(-dt * 2.4); camera.position.lerp(camP, k); curL.lerp(camL, k); camera.lookAt(curL); camera.updateMatrixWorld();
  stepTags(s);
}
// controls
function toggle() { if (st.done) { location.search = '?autoplay=1'; return; } setPaused(!st.paused); }
function step() { if (st.done) return; st.step = true; setPaused(false); }
$('play').onclick = toggle; $('step').onclick = step;
addEventListener('keydown', e => { if (e.target.tagName === 'BUTTON' && e.key === ' ') return; if (e.key === 'p' || e.key === 'P' || e.key === ' ') { e.preventDefault(); toggle(); } else if (e.key === 'ArrowRight') { e.preventDefault(); step(); } });
// ?beat=N&t=S jumps straight to a moment (N is the beat index, or "end"): how the screenshots are taken, and a quick way to rehearse.
if (Q.get('beat') != null) { const want = Q.get('beat') === 'end' ? Infinity : Q.get('beat') === 'intro' ? -1 : +Q.get('beat'), tt = +(Q.get('t') || 0); setPaused(false); let n = 0;
  while (n++ < 60000 && !st.done && !(st.i === want && st.phase === (want < 0 ? 'intro' : 'act') && st.t >= tt)) tick(0.04);
  document.documentElement.dataset.storySeconds = Math.round(clock); setPaused(true); for (let j = 0; j < 80; j++) tick(0.05); }
else if (Q.get('autoplay')) setPaused(false);
let last = performance.now(), fN = 0, fT = 0;
function frame(now) { const dt = Math.min(0.1, (now - last) / 1000); last = now; tick(dt); renderer.render(scene, camera);
  fN++; fT += dt; if (fT >= 1) { window.__fps = Math.round(fN / fT); if (Q.get('fps')) $('fps').textContent = window.__fps + ' fps · ' + Math.round(clock) + ' s of story'; fN = 0; fT = 0; } requestAnimationFrame(frame); }
window.__town = { st, R }; requestAnimationFrame(frame);
