// The opening picture of /compute: one orbit, two fleets with the same total power, seen through a movable divide.
// From the model (results/finding_runs.json): how many satellites work, how many fragments each fleet has added in each
// 50 km of height, how many satellites hits have ended, year by year. Placed at random: where on its orbit each one is.
// A satellite's light is its power (summed over its dot, 1 MW is 100 times 10 kW), so both halves shine equally; a satellite lost to a hit flares amber with that light.
import { createEarth, camera, program, setCamera, PROJECT_GLSL, RG, V } from './globe.js';

const $ = (id) => document.getElementById(id), root = $('finding'), cv = $('split-gl'), q = new URLSearchParams(location.hash.slice(1));
const D = JSON.parse($('finding-data').textContent), REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches, SPAN = 44, HOLD = 5;   // seconds for 50 years, then a rest
const LOOK = { spin: -0.10, gain: 18, lamps: 0.016, glare: 0, sun: -0.005 };
for (const k in LOOK) if (q.has('l_' + k)) LOOK[k] = +q.get('l_' + k);
const fmt = (n) => Math.round(n).toLocaleString('en-US');
const state = { year: REDUCED ? 50 : 0, play: !REDUCED, hold: 0, cut: 0.5, t: 0 };
if (q.has('y')) { state.year = +q.get('y'); state.play = false; }
if (q.has('cut')) state.cut = +q.get('cut');

const at = (a, y) => { const i = Math.min(a.length - 2, Math.floor(y)), f = Math.min(1, y - i); return a[i] * (1 - f) + a[i + 1] * f; };
const cum = (a) => { const o = [0]; for (let i = 1; i < a.length; i++) o.push(o[i - 1] + (a[i] + a[i - 1]) / 2); return o; };
function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const FAMILIES = [30, 97.7], rad = Math.PI / 180;

// attributes: orbit = node, inclination, place on the orbit, height; info = order of appearance, seed, time of a hit, layer
function build(side, seed) {
  const R = rng(seed), n = Math.round(side.n), orbit = new Float32Array(n * 4), info = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) {
    orbit.set([R() * 6.28318, FAMILIES[i & 1] * rad, R() * 6.28318, 550 + 50 * R()], i * 4);
    info.set([(i + R()) / n, R(), -9, 0], i * 4);
  }
  const total = cum(side.hits), m = Math.floor(total[50]), ho = new Float32Array(m * 4), hi = new Float32Array(m * 4);
  for (let k = 0, y = 0; k < m; k++) {
    while (y < 49 && total[y + 1] <= k + 0.5) y++;
    const when = y + (k + 0.5 - total[y]) / Math.max(1e-9, total[y + 1] - total[y]), up = Math.max(1, Math.floor(n * Math.min(1, when / 5))), i = Math.floor(R() * up);
    ho.set(orbit.subarray(i * 4, i * 4 + 4), k * 4); hi.set([0, R(), when, 0], k * 4);
    if (info[i * 4 + 2] < 0) info[i * 4 + 2] = when;
  }
  const most = side.extra[0].map((_, s) => Math.ceil(Math.max(...side.extra.map((row) => row[s]), 0))), f = most.reduce((a, b) => a + b, 0), fo = new Float32Array(f * 4), fi = new Float32Array(f * 4);
  let j = 0; most.forEach((c, s) => { for (let k = 0; k < c; k++, j++) { fo.set([R() * 6.28318, (FAMILIES[k & 1] + (R() + R() + R() - 1.5) * 5) * rad, R() * 6.28318, D.edges[s] + 50 * R()], j * 4); fi.set([k + 0.5, R(), 0, s], j * 4); } });
  return { sats: [orbit, info, n], hits: [ho, hi, m], frags: [fo, fi, f], total };
}

async function main() {
  const gl = cv.getContext('webgl2', { antialias: false, alpha: false, powerPreference: 'high-performance' });
  if (!gl) throw new Error('no WebGL2');
  const small = Math.min(innerWidth, innerHeight) < 600, size = small ? 2048 : 4096, base = root.dataset.img;
  const earth = await createEarth(gl, { night: `${base}/night-${size}.webp`, day: `${base}/day-2048.webp` });
  const pts = program(gl, `${PROJECT_GLSL} layout(location=0) in vec4 orbit; layout(location=1) in vec4 info;
    uniform int kind; uniform float time, year, up, px, count[16]; uniform vec2 look; out float glow; out float soft;
    void main() { float r = ${RG.toFixed(1)} + orbit.w, u = orbit.z + time * 0.011 * pow(6953.0 / r, 1.5), c = cos(u), s = sin(u), ci = cos(orbit.y), si = sin(orbit.y), co = cos(orbit.x), so = sin(orbit.x);
      vec3 p = r * vec3(co * c - so * s * ci, s * si, -(so * c + co * s * ci)); glow = look.y; float w = look.x; bool on = true; soft = 1.0;
      if (kind == 0) { float gone = year - info.z; on = info.x < up; if (gone > 0.0 && gone < 0.5) glow *= smoothstep(0.3, 0.5, gone); }
      else if (kind == 1) { on = info.x < count[int(info.w)]; }
      else { float age = year - info.z; on = age > 0.0 && age < 2.6; glow *= smoothstep(0.0, 0.10, age) * exp(-age * 1.9); w *= 1.0 + 0.5 * min(age, 1.2); }
      gl_Position = on && !hidden(p) ? project(p) : vec4(2.0, 2.0, 2.0, 1.0); soft = w; gl_PointSize = max(w * px, 1.0); }`,
  `uniform vec3 color; uniform float px; in float glow; in float soft; out vec4 o;
    void main() { vec2 p = gl_PointCoord * 2.0 - 1.0; float d = dot(p, p), a = soft * px > 4.5 ? exp(-d * 5.5) - 0.004 : 1.0 - smoothstep(0.55, 1.1, d); o = vec4(color * max(a, 0.0) * glow, 1.0); }`);
  const load = ([a, b, n]) => { const v = gl.createVertexArray(); gl.bindVertexArray(v); [a, b].forEach((d, i) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, d, gl.STATIC_DRAW); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 0, 0); }); gl.bindVertexArray(null); return { v, n }; };
  const sides = D.sides.map((s, i) => { const b = build(s, 11 + i); return { ...s, b: { sats: load(b.sats), hits: load(b.hits), frags: load(b.frags) }, total: b.total, layers: s.extra[0].map((_, k) => s.extra.map((row) => Math.max(0, row[k]))), sum: s.extra.map((row) => row.reduce((a, x) => a + x, 0)) }; });

  let W = 0, H = 0, PR = 1, cam, sun, unit = 1;
  function layout() {
    const r = cv.getBoundingClientRect(); PR = Math.min(devicePixelRatio || 1, small ? 2 : 1.75); W = Math.max(2, Math.round(r.width * PR)); H = Math.max(2, Math.round(r.height * PR)); cv.width = W; cv.height = H;
    // the disc of the Earth is wider than the window; its top stands a little above the middle of the picture
    const narrow = r.width <= 900, radius = narrow ? Math.min(r.width * 0.78, r.height * 1.3) : Math.max(r.width * 0.50, 560), top = narrow ? r.height * 0.42 : Math.max(0.395 * r.height, 300), dist = 2.5 * RG, fov = 34;
    const half = r.height / 2, tan = Math.tan(fov * Math.PI / 360), ang = Math.tan(Math.asin(RG / dist)), k = (radius / half) * tan / ang;   // zoom so that the disc has that radius
    const lat = -26 * rad, eye = [dist * Math.cos(lat), dist * Math.sin(lat), 0];
    cam = camera(eye, [0, 0, 0], [0, 1, 0], 2 * Math.atan(tan / k) / rad, r.width / r.height, 0); cam.shift = 1 - (top + radius) / half;
    // the Sun is hidden behind the Earth: only the air is lit, and the city lights are kept below the satellites
    const a = Math.asin(RG / dist) + LOOK.sun; sun = V.unit(V.add(V.mul(cam.f, Math.cos(a)), V.mul(cam.u, Math.sin(a)))); unit = PR * (narrow ? 0.9 : Math.max(1, r.width / 1440));
  }
  function draw() {
    const y = state.year, cut = Math.round(W * state.cut);
    gl.disable(gl.SCISSOR_TEST); earth.draw(cam, [0, 0, W, H], sun, { spin: LOOK.spin + state.t * 0.00022, gain: LOOK.gain, lamps: LOOK.lamps, glare: LOOK.glare });
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.enable(gl.SCISSOR_TEST); gl.useProgram(pts.p); setCamera(gl, pts, cam);
    gl.uniform1f(pts.u('time'), state.t); gl.uniform1f(pts.u('year'), y); gl.uniform1f(pts.u('px'), unit);
    sides.forEach((s, i) => {
      const big = i === 1; gl.scissor(i ? cut : 0, 0, i ? W - cut : cut, H); gl.uniform1f(pts.u('up'), at(s.fleet, y) / s.n); gl.uniform1fv(pts.u('count'), new Float32Array(s.layers.map((a) => at(a, y))));
      const go = (kind, part, color, w, glow) => { gl.uniform1i(pts.u('kind'), kind); gl.uniform3fv(pts.u('color'), color); gl.uniform2f(pts.u('look'), w, glow); gl.bindVertexArray(part.v); gl.drawArrays(gl.POINTS, 0, part.n); };
      go(0, s.b.sats, [0.42, 0.76, 0.98], big ? 23 : 1.6, big ? 1 : 0.46);
      go(1, s.b.frags, [1, 0.40, 0.26], 2.1, 0.95);
      go(2, s.b.hits, [1, 0.66, 0.2], big ? 46 : 4.6, 0.95);
    });
    gl.disable(gl.SCISSOR_TEST); gl.bindVertexArray(null);
  }
  const out = { year: $('split-year'), slider: $('split-slider'), play: $('split-play'), sides: [0, 1].map((i) => ({ frag: $('live-frag-' + i), hit: $('live-hit-' + i), mw: $('live-mw-' + i) })) };
  function text() {
    const y = state.year; out.year.textContent = Math.round(y); if (document.activeElement !== out.slider || state.play) out.slider.value = y;
    sides.forEach((s, i) => { const o = out.sides[i], h = at(s.total, y); o.frag.textContent = fmt(Math.max(0, at(s.sum, y))); o.hit.textContent = fmt(h); o.mw.textContent = h * s.kw / 1000 < 10 ? (h * s.kw / 1000).toFixed(1) : fmt(h * s.kw / 1000); });
  }
  const setPlay = (on) => { state.play = on; out.play.textContent = on ? 'Pause' : 'Play'; out.play.setAttribute('aria-pressed', String(on)); };
  out.play.onclick = () => { if (!state.play && state.year >= 50) state.year = 0; setPlay(!state.play); };
  out.slider.oninput = () => { state.year = +out.slider.value; setPlay(false); text(); kick(); };
  // the divide
  const bar = $('divide'), setCut = (v) => { state.cut = Math.min(0.97, Math.max(0.03, v)); root.style.setProperty('--cut', state.cut * 100 + '%'); bar.setAttribute('aria-valuenow', Math.round(state.cut * 100)); kick(); };
  const follow = (e) => { const r = cv.getBoundingClientRect(); setCut((e.clientX - r.left) / r.width); };
  bar.addEventListener('pointerdown', (e) => { bar.setPointerCapture(e.pointerId); bar.classList.add('held'); e.preventDefault(); bar.focus({ preventScroll: true }); });
  bar.addEventListener('pointermove', (e) => { if (bar.hasPointerCapture(e.pointerId)) follow(e); });
  for (const n of ['pointerup', 'pointercancel']) bar.addEventListener(n, () => bar.classList.remove('held'));
  bar.addEventListener('dblclick', () => setCut(0.5));
  bar.addEventListener('keydown', (e) => { const d = { ArrowLeft: -0.04, ArrowRight: 0.04, Home: -1, End: 1 }[e.key]; if (d) { setCut(state.cut + d); e.preventDefault(); } });

  let last = 0, seen = true, queued = false;
  function frame(now) {
    queued = false; const dt = Math.min(0.1, (now - last) / 1000 || 0); last = now;
    if (state.play) {
      state.t += dt;
      if (state.year < 50) state.year = Math.min(50, state.year + dt * 50 / SPAN); else if ((state.hold += dt) > HOLD) { state.hold = 0; state.year = 0; }
    } else if (!REDUCED) state.t += dt;
    draw(); text(); if (seen && !document.hidden && !REDUCED) kick();
  }
  const kick = () => { if (!queued) { queued = true; requestAnimationFrame(frame); } };
  new ResizeObserver(() => { layout(); kick(); }).observe(cv);
  new IntersectionObserver(([e]) => { seen = e.isIntersecting; if (seen) kick(); }).observe(cv);
  document.addEventListener('visibilitychange', kick);
  layout(); setCut(state.cut); setPlay(state.play); text(); root.classList.add('ready'); kick();
  if (q.has('dbg')) window.__split = { state, draw, gl, sides };
}
// without WebGL: a still of the same picture, and the counts of its year 50
main().catch((e) => { console.error(e); root.classList.add('flat'); D.sides.forEach((s, i) => { const h = cum(s.hits)[50]; $('live-frag-' + i).textContent = fmt(s.extra[50].reduce((a, x) => a + Math.max(0, x), 0)); $('live-hit-' + i).textContent = fmt(h); $('live-mw-' + i).textContent = fmt(h * s.kw / 1000); }); });
