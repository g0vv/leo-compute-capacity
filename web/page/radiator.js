// The radiator study. The opening picture: the same stream of fragments past a standing and a lying radiator.
// From the model (results/radiator_stream.json): the attitude of both plates at one place in the orbit and the directions
// debris arrives from there. Chosen by chance: where in a disc of 11 m round the plate each fragment passes. Nothing else
// decides a hit: a fragment counts when its line crosses the plate. Both plates are drawn without perspective from the one
// direction that shows as much of each as debris sees of it on average over a year, so the picture is itself the measurement.
import { createEarth, camera, RG, V } from './globe.js';

const $ = (id) => document.getElementById(id), root = $('finding'), gc = $('rad-gl'), oc = $('rad-over'), q = new URLSearchParams(location.hash.slice(1));
const D = JSON.parse($('finding-data').textContent), REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches, fmt = (n) => Math.round(n).toLocaleString('en-US');
const TOTAL = 1000, SPAN = 40, HOLD = 5, DISC = 11, SPEED = 22, REACH = 25, TAIL = 7;   // fragments, seconds, seconds, metres, metres a second, metres, metres
const LOOK = { node: 256, gain: 8, lamps: 9, glare: 0, fov: 66, level: 0.44 };
for (const k in LOOK) if (q.has('l_' + k)) LOOK[k] = +q.get('l_' + k);
function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

// ---------------------------------------------------------------- geometry, in the satellite's frame: up, along the flight, across
const M = D.moment, unit = V.unit, flat = unit(M.flat), stand = unit(M.standing), sun = unit(M.sun);
const eyeward = unit(V.add(V.add(V.mul(flat, D.yearly[0]), V.mul(stand, D.yearly[1])), V.mul(sun, -Math.sqrt(1 - D.yearly[0] ** 2 - D.yearly[1] ** 2))));
const right = unit(V.cross(V.mul(eyeward, -1), [1, 0, 0])), up = V.cross(right, V.mul(eyeward, -1));
const plates = [stand, flat].map((n, i) => { const L = Math.sqrt(D.area[1 - i]), e = unit(V.cross(n, sun)); return { n, e, L, side: Math.sign(V.dot(n, eyeward)), marks: [], hits: 0 }; });
const R = rng(1412), shots = [];
for (let k = 0; k < TOTAL; k++) {
  const d = unit(D.directions[k % D.directions.length]), a = unit(V.cross(d, Math.abs(d[0]) > 0.9 ? [0, 1, 0] : [1, 0, 0])), b = V.cross(d, a), r = DISC * Math.sqrt(R()), f = R() * 2 * Math.PI;
  const p = V.add(V.mul(a, r * Math.cos(f)), V.mul(b, r * Math.sin(f)));
  // distance along the line at which it meets each plate, or null
  const hit = plates.map((pl) => { const s = -V.dot(p, pl.n) / V.dot(d, pl.n), x = V.add(p, V.mul(d, s)); return { s, in: Math.abs(V.dot(x, sun)) < pl.L / 2 && Math.abs(V.dot(x, pl.e)) < pl.L / 2, x }; });
  shots.push({ d, p, at: (k + R()) / TOTAL * SPAN, hit });
}

// ---------------------------------------------------------------- the plates and the stream, on a plain canvas over the Earth
const state = { t: REDUCED ? 1e3 : 0, play: !REDUCED };
if (q.has('t')) { state.t = +q.get('t'); state.play = false; }
let W = 0, H = 0, PR = 1, px = 10, mid = [], small = false;
const c2 = oc.getContext('2d');
const to = (i, v) => [mid[i][0] + V.dot(v, right) * px, mid[i][1] - V.dot(v, up) * px];
function plate(i) {
  const { e, L } = plates[i], h = L / 2, at = (a, b) => to(i, V.add(V.mul(sun, a), V.mul(e, b))), c = [at(-h, -h), at(h, -h), at(h, h), at(-h, h)];
  const g = c2.createLinearGradient(...at(-h, 0), ...at(h, 0)); g.addColorStop(0, '#55616d'); g.addColorStop(0.75, '#93a0ac'); g.addColorStop(1, '#dfe7ee');
  c2.beginPath(); c.forEach((p, k) => (k ? c2.lineTo(...p) : c2.moveTo(...p))); c2.closePath(); c2.fillStyle = g; c2.fill();
  c2.strokeStyle = 'rgba(10,14,20,.28)'; c2.lineWidth = Math.max(0.6, 0.06 * px); c2.beginPath();
  for (let a = -Math.floor(h); a <= h; a++) { c2.moveTo(...at(a, -h)); c2.lineTo(...at(a, h)); if (i === 0) { c2.moveTo(...at(-h, a)); c2.lineTo(...at(h, a)); } } c2.stroke();
  c2.strokeStyle = 'rgba(255,255,255,.75)'; c2.lineWidth = 1.2 * PR; c2.beginPath(); c.forEach((p, k) => (k ? c2.lineTo(...p) : c2.moveTo(...p))); c2.closePath(); c2.stroke();
}
function streak(i, s, from, to2, glow) {
  if (to2 <= from) return; const a = to(i, V.add(s.p, V.mul(s.d, from))), b = to(i, V.add(s.p, V.mul(s.d, to2))), g = c2.createLinearGradient(...a, ...b);
  g.addColorStop(0, 'rgba(255,120,90,0)'); g.addColorStop(1, `rgba(255,${150},${120},${glow})`); c2.strokeStyle = g; c2.beginPath(); c2.moveTo(...a); c2.lineTo(...b); c2.stroke();
}
function draw() {
  c2.clearRect(0, 0, W, H); const T = state.t; let passed = 0; const now = [];
  plates.forEach((p) => { p.hits = 0; p.marks.length = 0; });
  for (const s of shots) {
    const x = (T - s.at) * SPEED; if (x < -REACH) continue; if (x >= 0) passed++;
    plates.forEach((p, i) => { const h = s.hit[i]; if (h.in && x >= h.s) { p.hits++; p.marks.push([h.x, (x - h.s) / SPEED]); } });
    if (x - TAIL < REACH) now.push([s, x]);
  }
  for (let i = 0; i < 2; i++) {
    const p = plates[i]; c2.lineCap = 'round'; c2.lineWidth = (small ? 1.3 : 1.7) * PR;
    const part = (front) => { for (const [s, x] of now) {
      const h = s.hit[i], end = h.in ? Math.min(x, h.s) : x, glow = 0.95 * Math.min(1, (x + REACH) / 7, Math.max(0, (REACH + TAIL - x) / 9)); if (end <= x - TAIL) continue;
      // the stretch of the streak on this side of the plate's plane
      const near = Math.sign(V.dot(s.d, p.n)) !== p.side; const cut = h.s;   // near: it starts on the viewer's side
      if (front === near) streak(i, s, x - TAIL, Math.min(end, cut), glow); else streak(i, s, Math.max(x - TAIL, cut), end, glow); } };
    part(false); plate(i);
    for (const [v, age] of p.marks) { const m = to(i, v); c2.fillStyle = '#e2452b'; c2.beginPath(); c2.arc(m[0], m[1], (small ? 1.2 : 1.9) * PR, 0, 7); c2.fill();
      if (age < 0.45) { const r = (small ? 9 : 17) * PR * (0.5 + age), f = c2.createRadialGradient(...m, 0, ...m, r), a = 1 - age / 0.45; f.addColorStop(0, `rgba(255,244,225,${a})`); f.addColorStop(0.3, `rgba(255,179,71,${0.7 * a})`); f.addColorStop(1, 'rgba(255,140,60,0)'); c2.fillStyle = f; c2.beginPath(); c2.arc(m[0], m[1], r, 0, 7); c2.fill(); } }
    c2.lineWidth = (small ? 1.3 : 1.7) * PR; part(true);
  }
  $('live-n').textContent = fmt(passed); plates.forEach((p, i) => { $('live-hit-' + i).textContent = fmt(p.hits); });
}

// ---------------------------------------------------------------- the Earth behind them, from the place in the orbit where it is true
let earth = null, gl = null;
function scene() {
  if (!earth) return; const u = M.u * Math.PI / 180, inc = 97.7 * Math.PI / 180, o = LOOK.node * Math.PI / 180, cu = Math.cos(u), su = Math.sin(u), ci = Math.cos(inc), si = Math.sin(inc), co = Math.cos(o), so = Math.sin(o);
  const Rr = [co * cu - so * su * ci, su * si, -(so * cu + co * su * ci)], Tt = [-co * su - so * cu * ci, cu * si, -(-so * su + co * cu * ci)], Nn = V.cross(Rr, Tt), world = (v) => V.add(V.add(V.mul(Rr, v[0]), V.mul(Tt, v[1])), V.mul(Nn, v[2]));
  const eye = V.mul(Rr, RG + 575), cam = camera(eye, V.add(eye, V.mul(world(eyeward), -1000)), Rr, small ? 78 : LOOK.fov, W / H, 1 - 2 * LOOK.level);
  earth.draw(cam, [0, 0, W, H], world(sun), { spin: 0, gain: LOOK.gain, lamps: LOOK.lamps * (small ? 0.35 : 0.8), glare: LOOK.glare });
}
function layout() {
  const r = oc.getBoundingClientRect(); PR = Math.min(devicePixelRatio || 1, 2); small = r.width <= 900; W = Math.max(2, Math.round(r.width * PR)); H = Math.max(2, Math.round(r.height * PR));
  for (const c of [gc, oc]) { c.width = W; c.height = H; }
  px = (small ? Math.min(r.width * 0.30, r.height * 0.42) : Math.min(r.width * 0.165, r.height * 0.31)) / 12.5 * PR; const y = H * (small ? 0.56 : 0.445); mid = [[W * (small ? 0.26 : 0.335), y], [W * (small ? 0.74 : 0.665), y]];
  scene(); draw();
}

let last = 0, seen = true, queued = false; const button = $('rad-play');
const setPlay = (on) => { state.play = on; button.textContent = on ? 'Pause' : 'Play'; button.setAttribute('aria-pressed', String(on)); if (on) kick(); };
button.onclick = () => { if (!state.play && state.t > SPAN + 2) state.t = 0; setPlay(!state.play); };
function frame(now) { queued = false; const dt = Math.min(0.1, (now - last) / 1000 || 0); last = now; if (state.play) { state.t += dt; if (state.t > SPAN + HOLD) state.t = 0; draw(); if (seen && !document.hidden) kick(); } }
function kick() { if (!queued) { queued = true; requestAnimationFrame((t) => { last = Math.max(last, t - 40); frame(t); }); } }
new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen && state.play) kick(); }).observe(oc);
document.addEventListener('visibilitychange', () => state.play && kick());
new ResizeObserver(layout).observe(oc); layout(); setPlay(state.play); root.classList.add('ready');
(async () => {
  gl = gc.getContext('webgl2', { antialias: false, alpha: false }); if (!gl) throw new Error('no WebGL2');
  const base = root.dataset.img; earth = await createEarth(gl, { night: `${base}/night-${small ? 2048 : 4096}.webp`, day: `${base}/day-${small ? 2048 : 4096}.webp` }); scene(); root.classList.add('earth');
})().catch((e) => { console.error(e); root.classList.add('flat'); });

// ---------------------------------------------------------------- two charts that answer to a slider
function chart(svg, { x1, ticks, tick, y1, ys, unit: un, lines, names, colors: CO, mark, at, label }) {
  const w = svg.clientWidth, h = svg.clientHeight; if (!w) return; const L = 54, Rr = w < 600 ? 14 : 96, T = 16, B = 32, X = (v) => L + (w - L - Rr) * v / x1, Y = (v) => h - B - (h - B - T) * v / y1; let o = '';
  for (const v of ys) o += `<path d="M${L} ${Y(v)}H${w - Rr}" stroke="#23272e"/><text x="${L - 9}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`; o += `<text x="${L - 9}" y="${T - 4}" text-anchor="end">${un}</text>`;
  for (const v of ticks) o += `<text x="${X(v)}" y="${h - 9}" text-anchor="middle">${tick(v)}</text>`;
  if (mark != null) o += `<path d="M${X(mark)} ${T}V${h - B}" stroke="#ffb347" stroke-dasharray="3 4"/><text x="${X(mark) - 8}" y="${T + 12}" text-anchor="end" style="fill:#ffb347">${label}</text>`;
  lines.forEach((p, i) => { o += `<path d="M${p.map(([a, b]) => X(a).toFixed(1) + ' ' + Y(b).toFixed(1)).join('L')}" fill="none" stroke="${CO[i]}" stroke-width="2.6" stroke-linejoin="round"/>`; if (Rr > 50) o += `<text x="${X(x1) + 10}" y="${Y(p.at(-1)[1]) + 4 + (Math.abs(lines[0].at(-1)[1] - lines[1].at(-1)[1]) / y1 < 0.08 ? (i === (lines[0].at(-1)[1] > lines[1].at(-1)[1] ? 0 : 1) ? -9 : 9) : 0)}" style="fill:${CO[i]};font-weight:600;font-size:14px">${names[i]}</text>`; });
  o += `<path d="M${X(at)} ${T}V${h - B}" stroke="#9aa1ab"/>`; lines.forEach((p, i) => { const k = p.findIndex((a) => a[0] >= at - 1e-9), a = p[Math.max(0, k - 1)], b = p[k], f = b[0] > a[0] ? (at - a[0]) / (b[0] - a[0]) : 0; o += `<circle cx="${X(at)}" cy="${Y(a[1] + f * (b[1] - a[1]))}" r="5" fill="${CO[i]}" stroke="#000" stroke-width="1.5"/>`; });
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.innerHTML = o; svg._v = (e) => Math.max(0, Math.min(x1, (e.clientX - svg.getBoundingClientRect().left - L) / (w - L - Rr) * x1));
}
function bind(svg, slider, set) { let down = false; const go = (e) => { slider.value = svg._v(e); set(); }; svg.addEventListener('pointerdown', (e) => { down = true; svg.setPointerCapture(e.pointerId); go(e); }); svg.addEventListener('pointermove', (e) => down && go(e)); for (const n of ['pointerup', 'pointercancel']) svg.addEventListener(n, () => { down = false; }); slider.addEventListener('input', set); new ResizeObserver(set).observe(svg); set(); }
{ // how much of the debris comes evenly from every side
  const svg = $('iso-plot'), sl = $('iso'), eff = (i, f) => D.area[1 - i] * ((1 - f) * D.yearly[1 - i] + f / 2), lines = [0, 1].map((i) => [[0, eff(i, 0)], [100, eff(i, 1)]]), even = D.even * 100;
  bind(svg, sl, () => { const f = +sl.value, a = eff(0, f / 100), b = eff(1, f / 100), less = 100 * (1 - b / a); $('iso-v').textContent = Math.round(f) + '%'; $('iso-a').textContent = Math.round(a); $('iso-b').textContent = Math.round(b);
    $('iso-say').textContent = Math.abs(less) < 1 ? 'No difference.' : less > 0 ? `The flat one still shows ${Math.round(less)}% less.` : `The flat one now shows ${Math.round(-less)}% more.`;
    chart(svg, { x1: 100, ticks: [0, 25, 50, 75, 100], tick: (v) => v + '%', y1: 140, ys: [0, 50, 100], unit: 'm²', lines, names: ['standing', 'flat'], colors: ['#eef1f5', '#7dccf2'], mark: even, at: f, label: `even at ${Math.round(even)}%` }); });
}
{ // every attitude between flat and standing, each plate as large as its own cooling needs
  const svg = $('roll-plot'), sl = $('roll'), S = D.scan, see = S.deg.map((d, i) => [d, S.seen[i]]), need = S.deg.map((d, i) => [d, S.need[i]]), at = (p, v) => { const k = Math.min(p.length - 2, Math.floor(v / 5)), f = v / 5 - k; return p[k][1] * (1 - f) + p[k + 1][1] * f; };
  bind(svg, sl, () => { const v = +sl.value, thin = svg.clientWidth < 600; $('roll-v').textContent = Math.round(v) + '°'; $('roll-a').textContent = Math.round(at(see, v)); $('roll-b').textContent = Math.round(at(need, v));
    chart(svg, { x1: 90, ticks: [0, 15, 30, 45, 60, 75, 90], tick: (t) => (t === 0 ? 'flat' : t === 90 ? (thin ? '90°' : 'standing') : t + '°'), y1: 175, ys: [0, 50, 100, 150], unit: 'm²', lines: [see, need], names: ['seen', 'to build'], colors: ['#ff8a6e', '#ffb347'], at: v }); });
}
