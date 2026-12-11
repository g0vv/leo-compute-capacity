// The interactive figure of /compute. Nothing is computed here: every frame replays a stored run of the
// model (data.json, written by web/build_page.py from results/page_grid.json).
// Drawn from data: how many dots there are in each 50 km of height (the model), where the fleet flies
// (SpaceX's filing), the tilt of the debris orbits (GCAT, what is in orbit today). Drawn at random: where on
// the fleet's orbits a break-up flashes; how often is the model's.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';

const $ = (id) => document.getElementById(id);
const fmt = (n) => Math.round(n).toLocaleString('en-US');
const gwText = (g) => (g >= 10 ? Math.round(g) : g >= 1 ? +g.toFixed(1) : +g.toFixed(2)) + ' GW';
const stage = $('sim'), cv = $('gl');
const q = new URLSearchParams(location.hash.slice(1));
const STILL = q.has('still'), REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const narrow = () => matchMedia('(max-width: 1100px)').matches;
if (STILL) stage.classList.add('still');

const loader = {
  set(p, msg) { $('lfill').style.width = Math.round(p * 100) + '%'; if (msg) $('lmsg').textContent = msg; },
  fail(msg) { $('loader').classList.add('failed'); $('lmsg').textContent = msg; },
  done() { $('loader').classList.add('gone'); stage.classList.add('ready'); if (STILL) $('loader').hidden = true; else setTimeout(() => { $('loader').hidden = true; }, 700); },
};

async function fetchJSON(url, bytes, onProgress) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ': ' + r.status);
  if (!r.body || !bytes) return r.json();
  const reader = r.body.getReader(), chunks = []; let n = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; chunks.push(value); n += value.length; onProgress(Math.min(1, n / bytes)); }
  const buf = new Uint8Array(n); let o = 0; for (const c of chunks) { buf.set(c, o); o += c.length; }
  return JSON.parse(new TextDecoder().decode(buf));
}

const HELP = {
  layer: ['The three heights of the filing', 'SpaceX\'s letter to the FCC of 29 May 2026 puts the fleet in three bands of height. The model fills one 50 km layer at a time. Higher layers clear themselves far more slowly: near 550 km a dead satellite falls within a few years, near 1,000 km it stays for centuries.'],
  size: ['Many small or few large', 'The solar array and the radiator grow with the power, so a gigawatt needs the same area whether it is built from many small satellites or a few large ones. What changes is how many bodies there are to hit and how much breaks up at once. 175 kW is SpaceX\'s AI1. The squares are areas to scale; the shapes are not published.'],
  power: ['Power kept in the layer', 'The total computing power held in this layer for 50 years. Every satellite that is lost is replaced. The blue mark is the most this layer holds with the satellite and the assumptions chosen. The white mark is what SpaceX has filed for this band, counted per 50 km of height at the size chosen.'],
  assume: ['Nine inputs nobody has measured', 'Examples: whether a satellite hit on its body can still be steered down, what share of fragments under 10 kg gets tracked, what a solar panel tears off an object that flies through it. Baseline is one reasonable setting. Kind sets all nine in the fleet\'s favour, Unkind against it. The article below also tries 120 mixes.'],
  outcome: ['Debris, compared with today', 'All pieces of 1 cm and more between 300 and 1,100 km. ×1 is today, about 192,000 pieces. A piece of 1 cm ends a satellite if it hits the body. "Runs away" means the count passes 30 times today\'s within 50 years: debris then makes debris faster than the air removes it. A run stops there.'],
  stats: ['Four counts for the year shown', 'Lost: satellites ended by a hit of 1 cm or more; each is replaced. Dead: satellites that could not be steered down after a hit or at the end of service; they cannot dodge anything. Broken up: fleet satellites shattered by something heavy enough; each makes thousands of new pieces.'],
  byh: ['Where the debris is', 'Pieces of 1 cm and more in each 50 km of height. Grey: as many as today. Red: added since year 0. The blue band is the fleet\'s layer. Break-ups throw pieces up and down from it, and the air clears the low layers first.'],
  time: ['50 years on one chart', 'Each grey line is one computing power for this layer and this satellite; the coloured line is the power chosen. The scale counts in multiples of today\'s debris, each step three times more. The strip under the chart is the Sun\'s 11-year cycle: an active Sun thickens the air and clears debris faster.'],
  scene: ['What is drawn, and from what', 'How many dots there are in each 50 km of height comes from the model. Where the fleet flies is the filing: half in 30 planes tilted 26 to 32°, half in two planes over the day-night line, always in sunlight. The tilt of the debris orbits is that of what is in orbit today (GCAT catalogue). A flash is a fleet satellite broken up: as often as the model expects, at a place drawn at random. Orbits run several hundred times faster than in life.'],
};
const STEPS = [
  ['scene', 'This is low orbit, to scale', 'Blue dots are working compute satellites. Grey dots are today\'s debris, red dots are debris added since. One dot stands for 100 objects.'],
  ['build', 'Build a fleet', 'Pick one of the three layers SpaceX has filed, the size of one satellite, and how much computing power to keep there.'],
  ['time', 'Run 50 years', 'Press Play or drag across the chart. Every satellite lost to debris is replaced, and the debris it leaves stays in the count.'],
  ['out', 'Read what happens', '×1 is today\'s debris. Past ×30 the layer runs away. Then switch between Kind and Unkind: what nobody has measured decides the answer.'],
];

async function main() {
  loader.set(0.04, 'Fetching the stored runs of the model');
  const [D, land] = await Promise.all([
    fetchJSON(stage.dataset.src, +stage.dataset.bytes, (p) => loader.set(0.04 + 0.76 * p)),
    fetch('/land.json').then((r) => r.json()).then((j) => j.d).catch(() => ''),
  ]);
  loader.set(0.84, 'Placing ' + fmt(D.n_runs) + ' runs in orbit');
  await new Promise((r) => requestAnimationFrame(r));

  const RE = 6371, NS = D.h_edges.length - 1, NY = D.years.length, DEG = Math.PI / 180;
  const S = { band: +(q.get('band') ?? 0), preset: q.get('preset') || 'baseline', si: +(q.get('si') ?? D.sizes.indexOf(175)), pi: +(q.get('pi') ?? D.powers.indexOf(35)),
    year: +(q.get('year') ?? 0), play: false, view: q.get('view') || 'globe' };
  const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0)).buffer;
  const dec = (r) => { if (!r.F) { r.F = new Uint16Array(bytes(r.f)); r.S = new Float32Array(bytes(r.s)); } return r; };
  const key = () => `${D.shells[S.band] | 0}|${S.preset}|${D.sizes[S.si]}`, runs = () => D.runs[key()], run = () => dec(runs()[S.pi]);
  const M0 = D.today.reduce((a, b) => a + b, 0), TODAY = D.today.map((v) => v / D.dot);
  const stopAt = (r) => Math.min(50, Math.ceil(r.r / 2) * 2);            // a run that ran away holds its last state from here
  const yi = (y) => { const x = Math.min(NY - 1, Math.max(0, y / 2)), i = Math.min(NY - 2, Math.floor(x)); return [i, x - i]; };
  const eff = (r, y) => (r.r != null && y >= r.r ? stopAt(r) : y);
  const serie = (r, k, y) => { const [i, f] = yi(eff(r, y)); return r.S[k * NY + i] * (1 - f) + r.S[k * NY + i + 1] * f; };
  const dots = (r, s, y) => { const [i, f] = yi(eff(r, y)); return r.F[i * NS + s] * (1 - f) + r.F[(i + 1) * NS + s] * f; };
  const mult = (r, y) => { if (r.r != null && y >= r.r) return 30; const [i, f] = yi(y); return Math.min(30, (r.m[i] * (1 - f) + r.m[i + 1] * f) / M0); };
  const fleetShell = () => D.h_edges.findIndex((e, i) => D.shells[S.band] >= e && D.shells[S.band] < D.h_edges[i + 1]);
  const filedOf = (band) => D.filed[String(D.shells[band] | 0)];
  const filedGW = () => { const f = filedOf(S.band), n = f[0][4] + f[1][4], thick = f[1][1] - f[0][0]; return n * D.sizes[S.si] / 1e6 * 50 / Math.max(50, thick); };
  const state = (r) => (r.r != null ? 'bad' : r.m[NY - 1] / M0 > 2 ? 'warn' : 'ok'), COL = { ok: '#7dccf2', warn: '#ffb347', bad: '#ff8a6e' };
  function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

  // ---------------------------------------------------------------- the scene
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas: cv, antialias: true, powerPreference: 'high-performance' }); }
  catch (e) { loader.fail('This figure needs WebGL, which this browser has switched off. Every number is in the article below.'); return; }
  THREE.ColorManagement.enabled = false; renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  let PR = Math.min(devicePixelRatio || 1, narrow() ? 1.5 : 2);
  renderer.setPixelRatio(PR); renderer.setClearColor(0x000000, 1);
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(32, 1, 0.005, 60);
  const SUN = new THREE.Vector3(1, 0, 0);

  // the Earth: Natural Earth's land outline on a dark ball, lit from the Sun's side
  const lc = document.createElement('canvas'); lc.width = 2048; lc.height = 1024;
  { const g = lc.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 2048, 1024);
    if (land) { g.save(); g.scale(2048 / 360, 1024 / 180); const p = new Path2D(land); g.fillStyle = '#f00'; g.fill(p); g.globalCompositeOperation = 'lighter'; g.strokeStyle = 'rgb(0,0,255)'; g.lineWidth = 0.22; g.stroke(p); g.restore(); }
    g.globalCompositeOperation = 'lighter'; g.strokeStyle = 'rgb(0,255,0)'; g.lineWidth = 1.2;
    for (let lon = 0; lon <= 360; lon += 30) { g.beginPath(); g.moveTo(lon / 360 * 2048, 0); g.lineTo(lon / 360 * 2048, 1024); g.stroke(); }
    for (let lat = 30; lat < 180; lat += 30) { g.beginPath(); g.moveTo(0, lat / 180 * 1024); g.lineTo(2048, lat / 180 * 1024); g.stroke(); } }
  const landTex = new THREE.CanvasTexture(lc); landTex.minFilter = THREE.LinearFilter; landTex.generateMipmaps = false; landTex.wrapS = THREE.RepeatWrapping;
  const earthU = { uLand: { value: landTex }, uSun: { value: SUN }, uSpin: { value: 0 } };
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(1, 128, 96), new THREE.ShaderMaterial({ uniforms: earthU,
    vertexShader: 'varying vec3 vN; varying vec3 vV; varying vec3 vNv; void main(){ vN = normalize(position); vec4 mv = modelViewMatrix * vec4(position,1.0); vV = -mv.xyz; vNv = normalMatrix * normal; gl_Position = projectionMatrix * mv; }',
    fragmentShader: `uniform sampler2D uLand; uniform vec3 uSun; uniform float uSpin; varying vec3 vN; varying vec3 vV; varying vec3 vNv;
      void main(){ vec3 n = normalize(vN); float lat = asin(clamp(n.y,-1.0,1.0)); float lon = atan(-n.z, n.x) - uSpin;
        vec2 uv = vec2(lon / 6.2831853 + 0.5, lat / 3.14159265 + 0.5); vec4 t = texture2D(uLand, uv);
        float day = smoothstep(-0.10, 0.22, dot(n, uSun));
        vec3 night = mix(vec3(0.010,0.014,0.022), vec3(0.036,0.045,0.058), t.r);
        vec3 dayc = mix(vec3(0.014,0.066,0.120), vec3(0.085,0.140,0.155), t.r);
        vec3 col = mix(night, dayc, day) + t.g * vec3(0.008,0.012,0.016) + t.b * vec3(0.030,0.050,0.065) * (0.45 + 0.55 * day);
        float rim = pow(1.0 - max(dot(normalize(vNv), normalize(vV)), 0.0), 3.5); col += vec3(0.10,0.24,0.38) * rim * (0.18 + 0.82 * day);
        gl_FragColor = vec4(col, 1.0); }` })));
  // the air, to scale: a thin glow up to 100 km
  scene.add(new THREE.Mesh(new THREE.SphereGeometry(1 + 100 / RE, 128, 96), new THREE.ShaderMaterial({ uniforms: { uSun: { value: SUN } }, side: THREE.BackSide, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: 'varying vec3 vNv; varying vec3 vV; varying vec3 vN; void main(){ vN = normalize(position); vec4 mv = modelViewMatrix * vec4(position,1.0); vV = -mv.xyz; vNv = normalMatrix * normal; gl_Position = projectionMatrix * mv; }',
    fragmentShader: 'uniform vec3 uSun; varying vec3 vNv; varying vec3 vV; varying vec3 vN; void main(){ float c = max(-dot(normalize(vNv), normalize(vV)), 0.0); float f = pow(clamp(c / 0.176, 0.0, 1.0), 1.6); float day = smoothstep(-0.25, 0.3, dot(normalize(vN), uSun)); gl_FragColor = vec4(vec3(0.20,0.52,0.86) * f * (0.12 + 0.88 * day), 1.0); }' })));
  // the two edges of the fleet's layer, seen where the line of sight grazes them
  const edgeMat = () => new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: 'varying vec3 vNv; varying vec3 vV; void main(){ vec4 mv = modelViewMatrix * vec4(position,1.0); vV = -mv.xyz; vNv = normalMatrix * normal; gl_Position = projectionMatrix * mv; }',
    fragmentShader: 'varying vec3 vNv; varying vec3 vV; void main(){ float c = abs(dot(normalize(vNv), normalize(vV))); float f = pow(1.0 - c, 26.0); gl_FragColor = vec4(vec3(0.49,0.80,0.95) * f * 0.55, 1.0); }' });
  const edges = [0, 1].map(() => { const m = new THREE.Mesh(new THREE.SphereGeometry(1, 128, 96), edgeMat()); scene.add(m); return m; });
  const setEdges = () => { const k = fleetShell(); edges[0].scale.setScalar(1 + D.h_edges[k] / RE); edges[1].scale.setScalar(1 + D.h_edges[k + 1] / RE); };

  // ---------------------------------------------------------------- the dots: each flies a circular orbit
  const all = Object.values(D.runs).flat().map(dec);
  const maxDots = Array.from({ length: NS }, (_, s) => { let m = Math.ceil(TODAY[s]); for (const r of all) for (let i = 0; i < NY; i++) m = Math.max(m, r.F[i * NS + s]); return m; });
  const MAXFLEET = Math.ceil(Math.max(...all.map((r) => r.u)) / D.dot);
  const MAXDEAD = Math.ceil(Math.max(...all.map((r) => { let m = 0; for (let i = NY; i < 2 * NY; i++) m = Math.max(m, r.S[i]); return m; })) / D.dot) + 4;
  const nDeb = maxDots.reduce((a, b) => a + b, 0), N = nDeb + MAXFLEET + MAXDEAD;
  const el = new Float32Array(N * 4), meta = new Float32Array(N * 3);
  { const R = rng(20261211); let j = 0;
    for (let s = 0; s < NS; s++) { const cum = []; let c = 0; for (const p of D.inc[s]) cum.push(c += p);
      for (let r = 0; r < maxDots[s]; r++, j++) { const x = R() * c; let b = cum.findIndex((v) => v >= x); if (b < 0) b = 19;
        el[4 * j] = 1 + (D.h_edges[s] + R() * (D.h_edges[s + 1] - D.h_edges[s])) / RE; el[4 * j + 1] = (b + R()) * 5 * DEG; el[4 * j + 2] = R() * 2 * Math.PI; el[4 * j + 3] = R() * 2 * Math.PI;
        meta[3 * j] = 0; meta[3 * j + 1] = s; meta[3 * j + 2] = r; } } }
  function placeFleet() {      // as filed: half in 30 planes at 26-32 degrees, half in 2 sun-synchronous planes on the day-night line
    const [g0, g1] = filedOf(S.band), R = rng(77 + S.band), PHI = 0.6180339887;
    for (let r = 0; r < MAXFLEET; r++) { const j = nDeb + r, g = r & 1, k = r >> 1, grp = g ? g1 : g0, np = grp[3], p = k % np, qn = Math.floor(k / np);
      const hk = g ? ((qn * 7) % 10 + 0.5) / 10 : ((qn * 3 + p) % 10 + 0.5) / 10;
      el[4 * j] = 1 + (grp[0] + hk * (grp[1] - grp[0])) / RE; el[4 * j + 1] = (grp[2][0] + (grp[2][1] - grp[2][0]) * ((p * 7) % 30) / 29) * DEG;
      el[4 * j + 2] = g ? (p ? 270 : 90) * DEG : (p / np) * 2 * Math.PI; el[4 * j + 3] = 2 * Math.PI * ((qn * PHI + p * 0.37) % 1);
      meta[3 * j] = 1; meta[3 * j + 1] = 0; meta[3 * j + 2] = r; }
    for (let r = 0; r < MAXDEAD; r++) { const j = nDeb + MAXFLEET + r, grp = r & 1 ? g1 : g0;
      el[4 * j] = 1 + (grp[0] + R() * (grp[1] - grp[0])) / RE; el[4 * j + 1] = grp[2][0] * DEG; el[4 * j + 2] = R() * 2 * Math.PI; el[4 * j + 3] = R() * 2 * Math.PI;
      meta[3 * j] = 2; meta[3 * j + 1] = 0; meta[3 * j + 2] = r; }
  }
  placeFleet();
  const planes = new THREE.Group(); scene.add(planes);
  function drawPlanes() {
    while (planes.children.length) { const c = planes.children.pop(); c.geometry.dispose(); c.material.dispose(); }
    const [g0, g1] = filedOf(S.band);
    const loop = (a, inc, om, op) => { const v = []; for (let k = 0; k < 256; k++) { const u = k / 256 * 2 * Math.PI, cu = Math.cos(u), su = Math.sin(u), ci = Math.cos(inc), si = Math.sin(inc), co = Math.cos(om), so = Math.sin(om);
        v.push(a * (cu * co - su * so * ci), a * su * si, -a * (cu * so + su * co * ci)); }
      const gq = new THREE.BufferGeometry(); gq.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
      planes.add(new THREE.LineLoop(gq, new THREE.LineBasicMaterial({ color: 0x7dccf2, transparent: true, opacity: op, blending: THREE.AdditiveBlending, depthWrite: false }))); };
    for (let p = 0; p < g0[3]; p++) loop(1 + (g0[0] + g0[1]) / 2 / RE, (g0[2][0] + g0[2][1]) / 2 * DEG, p / g0[3] * 2 * Math.PI, 0.05);
    for (let p = 0; p < 2; p++) loop(1 + (g1[0] + g1[1]) / 2 / RE, g1[2][0] * DEG, (p ? 270 : 90) * DEG, 0.28);
  }
  drawPlanes();
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(N * 3), 3)); geo.setAttribute('aEl', new THREE.BufferAttribute(el, 4)); geo.setAttribute('aMeta', new THREE.BufferAttribute(meta, 3));
  const U = { uTime: { value: 0 }, uPx: { value: PR }, uFleet: { value: 0 }, uDead: { value: 0 }, uCount: { value: new Float32Array(NS) }, uToday: { value: Float32Array.from(TODAY) },
    uNear: { value: 1 }, uCap: { value: 4 }, uFa: { value: 1 } };
  const pts = new THREE.Points(geo, new THREE.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float uTime, uPx, uFleet, uDead, uNear, uCap, uFa; uniform float uCount[${NS}]; uniform float uToday[${NS}]; attribute vec4 aEl; attribute vec3 aMeta; varying vec4 vCol;
      void main(){ float a = aEl.x; float u = aEl.w + uTime * pow(a, -1.5); float cu = cos(u), su = sin(u), ci = cos(aEl.y), si = sin(aEl.y), co = cos(aEl.z), so = sin(aEl.z);
        vec3 e = a * vec3(cu*co - su*so*ci, cu*so + su*co*ci, su*si); vec3 p = vec3(e.x, e.z, -e.y);
        float vis; float size; vec4 col;
        if (aMeta.x < 0.5) { int s = int(aMeta.y + 0.5); vis = clamp(uCount[s] - aMeta.z, 0.0, 1.0); bool old = aMeta.z < uToday[s]; col = old ? vec4(0.62,0.65,0.69,0.55) : vec4(1.0,0.46,0.34,0.72); size = old ? 1.9 : 2.2; }
        else if (aMeta.x < 1.5) { vis = clamp(uFleet - aMeta.z, 0.0, 1.0); col = vec4(0.55,0.86,1.0,uFa); size = 3.3 * (0.72 + 0.28 * uFa); }
        else { vis = clamp(uDead - aMeta.z, 0.0, 1.0); col = vec4(1.0,0.70,0.28,1.0); size = 4.2; }
        vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv; if (vis <= 0.0) gl_Position = vec4(3.0, 3.0, 3.0, 1.0);
        gl_PointSize = uPx * size * clamp(uNear / -mv.z, 0.7, uCap); vCol = vec4(col.rgb, col.a * vis); }`,
    fragmentShader: 'varying vec4 vCol; void main(){ vec2 c = gl_PointCoord - 0.5; float d = dot(c, c) * 4.0; float a = smoothstep(1.0, 0.0, d); a *= a; if (a < 0.01) discard; gl_FragColor = vec4(vCol.rgb, vCol.a * a); }' }));
  pts.frustumCulled = false; scene.add(pts);

  // a flash: one fleet satellite broken up
  const FL = 128, flPos = new Float32Array(FL * 3), flAge = new Float32Array(FL).fill(2); let flNext = 0;
  const flGeo = new THREE.BufferGeometry(); flGeo.setAttribute('position', new THREE.BufferAttribute(flPos, 3)); flGeo.setAttribute('aAge', new THREE.BufferAttribute(flAge, 1));
  const flashes = new THREE.Points(flGeo, new THREE.ShaderMaterial({ uniforms: { uPx: U.uPx, uNear: U.uNear }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: 'uniform float uPx, uNear; attribute float aAge; varying float vA; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv; float a = clamp(aAge, 0.0, 1.0); vA = aAge < 1.0 ? (1.0 - a) * (1.0 - a) : 0.0; gl_PointSize = uPx * mix(7.0, 30.0, sqrt(a)) * clamp(uNear / -mv.z, 0.7, 2.4); if (aAge >= 1.0) gl_Position = vec4(3.0, 3.0, 3.0, 1.0); }',
    fragmentShader: 'varying float vA; void main(){ vec2 c = gl_PointCoord - 0.5; float d = dot(c, c) * 4.0; float core = smoothstep(0.22, 0.0, d), halo = smoothstep(1.0, 0.0, d); gl_FragColor = vec4(mix(vec3(1.0,0.55,0.35), vec3(1.0,0.96,0.90), core), vA * (0.35 * halo * halo + core)); }' }));
  flashes.frustumCulled = false; scene.add(flashes);
  function flash() { const n = Math.max(1, Math.floor(U.uFleet.value)), j = nDeb + Math.floor(Math.random() * Math.min(n, MAXFLEET)), a = el[4 * j], u = el[4 * j + 3] + U.uTime.value * Math.pow(a, -1.5),
      ci = Math.cos(el[4 * j + 1]), si = Math.sin(el[4 * j + 1]), co = Math.cos(el[4 * j + 2]), so = Math.sin(el[4 * j + 2]), cu = Math.cos(u), su = Math.sin(u);
    const k = flNext++ % FL; flPos[3 * k] = a * (cu * co - su * so * ci); flPos[3 * k + 1] = a * su * si; flPos[3 * k + 2] = -a * (cu * so + su * co * ci); flAge[k] = 0; flGeo.attributes.position.needsUpdate = true; }

  let composer = null;
  try { composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 })); composer.addPass(new RenderPass(scene, cam)); composer.addPass(new UnrealBloomPass(new THREE.Vector2(4, 4), 0.62, 0.55, 0.16)); }
  catch (e) { composer = null; }
  let glow = !q.has('nobloom');

  // ---------------------------------------------------------------- the camera
  const G = { th: -2.25, ph: 0.30, dist: 5.5, drag: null, idle: true, fit: true, t0: null };
  cv.addEventListener('pointerdown', (e) => { if (S.view !== 'globe') return; G.drag = [e.clientX, e.clientY, G.th, G.ph]; G.idle = false; cv.setPointerCapture(e.pointerId); });
  // dragging to the right brings the right-hand side of the Earth towards the viewer's left hand, as if turning the globe by hand
  cv.addEventListener('pointermove', (e) => { if (!G.drag) return; G.th = G.drag[2] + (e.clientX - G.drag[0]) * 0.005; G.ph = Math.max(-1.45, Math.min(1.45, G.drag[3] + (e.clientY - G.drag[1]) * 0.005)); });
  addEventListener('pointerup', () => { G.drag = null; }); addEventListener('pointercancel', () => { G.drag = null; });
  cv.addEventListener('wheel', (e) => { if (S.view !== 'globe' || !e.ctrlKey) return; /* a plain wheel scrolls the page; pinch or Ctrl+wheel zooms */ e.preventDefault(); G.dist = Math.max(1.35, Math.min(9, G.dist * Math.exp(e.deltaY * 0.001))); G.idle = false; G.fit = false; }, { passive: false });
  const eq = (x, y, z) => new THREE.Vector3(x, z, -y);
  let safe = { l: 0, r: 0, t: 0, b: 0 };
  function measure() {            // the part of the picture left free by the cards and the time bar
    const c = cv.getBoundingClientRect();
    if (narrow()) { safe = { l: 6, r: 6, t: 50, b: 10 }; return; }
    const a = $('card-build').getBoundingClientRect(), b = $('card-out').getBoundingClientRect(), t = $('timebar').getBoundingClientRect();
    safe = { l: a.right - c.left + 10, r: c.right - b.left + 10, t: 62, b: c.bottom - t.top + 36 };
  }
  function placeCamera(W, H, now) {
    const aw = W - safe.l - safe.r, ah = H - safe.t - safe.b, ox = (safe.r - safe.l) / 2, oy = (safe.b - safe.t) / 2;
    if (G.fit) { const want = 0.47 * Math.min(aw, ah) / (H / 2) * Math.tan(16 * DEG); G.dist = 1.18 / Math.sin(Math.atan(want)); }
    if (G.t0 == null) G.t0 = now;
    const intro = STILL || REDUCED ? 1 : Math.max(0, Math.min(1, (now - G.t0) / 2600)), ease = 1 - Math.pow(1 - intro, 3), dd = G.dist * (1.32 - 0.32 * ease);
    if (S.view === 'globe') { cam.fov = 32; const c = Math.cos(G.ph); cam.position.set(dd * c * Math.cos(G.th), dd * Math.sin(G.ph), dd * c * Math.sin(G.th)); cam.up.set(0, 1, 0); cam.lookAt(0, 0, 0); U.uNear.value = G.dist; U.uCap.value = 4; }
    else { const grp = filedOf(S.band)[1], aF = 1 + (grp[0] + grp[1]) / 2 / RE, i = grp[2][0] * DEG, u = U.uTime.value * Math.pow(aF, -1.5) - 0.02;
      const Nn = eq(0, 1, 0), Mm = eq(-Math.cos(i), 0, Math.sin(i)), at = (uu, a) => Nn.clone().multiplyScalar(a * Math.cos(uu)).add(Mm.clone().multiplyScalar(a * Math.sin(uu)));
      const side = new THREE.Vector3().crossVectors(Nn, Mm).normalize();
      const pos = at(u, aF + 95 / RE).add(side.clone().multiplyScalar(70 / RE)), tgt = at(u + 0.40, aF - 30 / RE);
      cam.fov = 62; cam.position.copy(pos); cam.up.copy(pos).normalize(); cam.lookAt(tgt); U.uNear.value = 0.55; U.uCap.value = 3.2; }
    cam.aspect = W / H; cam.setViewOffset(W, H, ox, oy, W, H); cam.updateProjectionMatrix();
  }
  const tags = [0, 1].map(() => { const d = document.createElement('div'); d.className = 'tag'; $('tags').appendChild(d); return d; });
  function placeTags(W, H) {
    const k = fleetShell(), f = filedOf(S.band);
    if (S.view !== 'globe' || narrow()) { tags.forEach((t) => { t.style.display = 'none'; }); return; }
    const fwd = new THREE.Vector3(); cam.getWorldDirection(fwd); const up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion), right = new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion);
    tags.forEach((t, j) => { const rho = 1 + D.h_edges[k + j] / RE, d = cam.position.length(), sa = rho / d, ang = (j ? 33 : 43) * DEG, dir = up.clone().multiplyScalar(Math.cos(ang)).add(right.clone().multiplyScalar(Math.sin(ang)));
      const p = dir.multiplyScalar(rho * Math.sqrt(1 - sa * sa)).add(fwd.clone().multiplyScalar(-rho * sa)).project(cam);
      t.style.display = ''; t.style.left = ((p.x + 1) / 2 * W + 18) + 'px'; t.style.top = ((1 - p.y) / 2 * H - 9) + 'px';
      t.innerHTML = j ? `${D.h_edges[k + 1].toLocaleString('en-US')} km<small>top of the layer</small>` : `${D.h_edges[k]} km<small>bottom of the layer</small>`; });
  }

  // ---------------------------------------------------------------- cards, chart, readouts
  const cx = (c) => { const dpr = Math.min(devicePixelRatio || 1, 2), W = c.clientWidth, H = c.clientHeight; if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
    const g = c.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H); g.font = '12px Archivo, sans-serif'; g.textBaseline = 'middle'; return [g, W, H]; };
  const CH = { L: 36, R: 62, T: 8, B: 30 };
  function drawChart() {
    const [g, W, H] = cx($('chart')), { L, R, T, B } = CH, X = (t) => L + (W - L - R) * t / 50, Y = (m) => T + (H - T - B) * (1 - Math.log(Math.min(30, Math.max(1, m))) / Math.log(30));
    for (const m of [1, 3, 10, 30]) { g.strokeStyle = m === 30 ? 'rgba(255,138,110,.45)' : 'rgba(255,255,255,.10)'; g.beginPath(); g.moveTo(L, Y(m)); g.lineTo(W - R, Y(m)); g.stroke(); g.fillStyle = m === 30 ? '#ff8a6e' : '#8b929d'; g.textAlign = 'right'; g.fillText('×' + m, L - 6, Y(m)); }
    // the Sun's cycle of the model: F10.7 = 70 + 80 sin^2(pi (t + 7.5) / 11)
    const sy = H - B + 5; for (let x = L; x < W - R; x += 2) { const t = (x - L) / (W - L - R) * 50, a = Math.sin(Math.PI * (t + 7.5) / 11) ** 2; g.fillStyle = `rgba(255,200,110,${0.10 + 0.55 * a})`; g.fillRect(x, sy, 2, 4); }
    g.fillStyle = '#8b929d'; g.textAlign = 'center'; for (const t of [0, 10, 20, 30, 40, 50]) g.fillText(t ? String(t) : 'year 0', X(t), H - 8);
    g.textAlign = 'left'; g.fillStyle = '#5b626d'; g.fillText('Sun', W - R + 8, sy + 2);
    const rs = runs().map(dec);
    const line = (r) => { g.beginPath(); for (let i = 0; i < NY; i++) { const t = D.years[i]; if (r.r != null && t > r.r) { g.lineTo(X(r.r), Y(30)); break; } const m = r.m[i] / M0; if (i) g.lineTo(X(t), Y(m)); else g.moveTo(X(t), Y(m)); } g.stroke(); };
    rs.forEach((r, i) => { if (i === S.pi) return; g.strokeStyle = 'rgba(255,255,255,.18)'; g.lineWidth = 1; line(r); });
    const r = rs[S.pi]; g.strokeStyle = COL[state(r)]; g.lineWidth = 2.2; line(r);
    const ty = r.r != null ? Math.min(S.year, r.r) : S.year, my = mult(r, S.year);
    g.strokeStyle = 'rgba(255,255,255,.35)'; g.lineWidth = 1; g.beginPath(); g.moveTo(X(S.year), T); g.lineTo(X(S.year), H - B); g.stroke();
    g.fillStyle = '#000'; g.beginPath(); g.arc(X(ty), Y(my), 6, 0, 7); g.fill(); g.fillStyle = COL[state(r)]; g.beginPath(); g.arc(X(ty), Y(my), 4, 0, 7); g.fill();
    g.fillStyle = '#eef1f5'; g.textAlign = 'left'; g.font = '600 12.5px Archivo, sans-serif'; g.fillText(gwText(r.g), W - R + 8, Y(r.r != null ? 30 : r.m[NY - 1] / M0));
  }
  function drawByHeight() {
    const [g, W, H] = cx($('byh')), r = run(), k = fleetShell(), L = 58, R = 6, rowH = (H - 2) / NS; let mx = 1;
    for (let s = 0; s < NS; s++) for (let i = 0; i < NY; i++) mx = Math.max(mx, r.F[i * NS + s]);
    for (let s = 0; s < NS; s++) { const y = H - 1 - (s + 1) * rowH, n = dots(r, s, S.year), t = Math.min(n, TODAY[s]), w = (v) => Math.max(0, (W - L - R) * v / mx);
      if (s === k) { g.fillStyle = 'rgba(125,204,242,.16)'; g.fillRect(0, y, W, rowH); }
      g.fillStyle = '#9ea6b0'; g.fillRect(L, y + 1, Math.max(1, w(t)), rowH - 2); if (n > TODAY[s]) { g.fillStyle = '#ff8a6e'; g.fillRect(L + w(t) + 1, y + 1, w(n - TODAY[s]), rowH - 2); }
      if ((s % 4 === 0 && Math.abs(s - k) > 1) || s === k) { g.fillStyle = s === k ? '#7dccf2' : '#8b929d'; g.textAlign = 'right'; g.fillText(D.h_edges[s].toLocaleString('en-US') + ' km', L - 8, y + rowH / 2); } }
    $('byh-note').textContent = 'full width: ' + fmt(mx * D.dot / 1000) + ' thousand pieces';
  }
  function drawUnit() {
    const [g, W, H] = cx($('unit')), u = D.units[S.preset + '|' + D.sizes[S.si]], big = D.units[S.preset + '|1000'], sl = D.starlink;
    const span = Math.sqrt(big.array_m2) + Math.sqrt(big.radiator_m2) + Math.sqrt(big.body_m2) + 70, sc = Math.min((W - 96) / span, (H - 22) / Math.sqrt(big.array_m2)), base = H - 18; let x = 2;
    const sq = (area, col, fill, label) => { const a = Math.sqrt(area) * sc; g.strokeStyle = col; g.lineWidth = 1.2; if (fill) { g.fillStyle = fill; g.fillRect(x, base - a, a, a); } g.strokeRect(x + 0.5, base - a + 0.5, Math.max(1, a - 1), Math.max(1, a - 1));
      g.fillStyle = '#8b929d'; g.textAlign = 'left'; g.fillText(label, x, base + 10); x += Math.max(a, g.measureText(label).width) + 10; };
    sq(u.array_m2, '#7dccf2', 'rgba(125,204,242,.20)', 'array ' + fmt(u.array_m2) + ' m²'); sq(u.radiator_m2, '#ffb347', 'rgba(255,179,71,.18)', 'radiator ' + fmt(u.radiator_m2)); sq(u.body_m2, '#eef1f5', 'rgba(238,241,245,.25)', 'body ' + fmt(u.body_m2));
    x = W - 84; sq(sl.array_m2 + sl.body_m2, '#5b626d', null, 'a Starlink');
  }
  const pressed = (id, val) => [...$(id).children].forEach((b) => b.setAttribute('aria-pressed', String(String(b.dataset.v) === String(val))));
  function show() {
    const r = run(), y = S.year, m = mult(r, y), stopped = r.r != null && y >= r.r, end = r.m[NY - 1] / M0, u = D.units[S.preset + '|' + D.sizes[S.si]], st = state(r);
    $('mult').textContent = '×' + (m < 10 ? m.toFixed(1) : Math.round(m));
    $('out-year').textContent = stopped ? 'when the run stopped' : 'in year ' + Math.floor(y);
    const pill = $('pill'); pill.className = 'pill ' + st; pill.textContent = st === 'bad' ? 'Runs away' : st === 'warn' ? 'Holds, still growing' : 'Holds';
    $('verdict').textContent = st === 'bad' ? (stopped ? `Debris passed 30 times today's after ${r.r.toFixed(1)} years. The run stops there.` : `Debris passes 30 times today's after ${r.r.toFixed(1)} years.`)
      : st === 'warn' ? `Stays under 30 times today's for 50 years and is still growing: ×${end < 10 ? end.toFixed(1) : Math.round(end)} in year 50.` : `Debris stays near today's: ×${end.toFixed(1)} in year 50.`;
    const fl = serie(r, 0, y), kl = serie(r, 2, y), pct = fl > 0 ? 100 * kl / fl : 0;
    $('r-sats').textContent = fmt(fl); $('r-kill').textContent = fmt(kl); $('r-kill-s').textContent = fl > 0 ? (pct < 10 ? pct.toFixed(pct < 1 ? 2 : 1) : Math.round(pct)) + '% of the fleet, each replaced' : 'each replaced';
    $('r-dead').textContent = fmt(serie(r, 1, y)); const br = serie(r, 3, y); $('r-brk').textContent = br < 10 ? br.toFixed(1) : fmt(br);
    $('yr').textContent = Math.floor(stopped ? r.r : y);
    $('gw').textContent = gwText(r.g); $('gw-note').textContent = fmt(r.u) + ' satellites';
    $('kw').textContent = D.sizes[S.si] >= 1000 ? '1 MW' : D.sizes[S.si] + ' kW'; $('kw-note').textContent = (u.mass_kg >= 1000 ? (u.mass_kg / 1000).toFixed(1) + ' t' : fmt(u.mass_kg) + ' kg') + (D.sizes[S.si] === 175 ? ", as SpaceX's AI1" : ' each');
    $('size').value = S.si; $('power').value = S.pi; $('play').textContent = S.play ? 'Pause' : (S.year >= 50 || stopped ? 'Replay' : 'Play');
    pressed('bands', S.band); pressed('presets', S.preset); pressed('views', S.view);
    // marks under the power slider: the most the layer holds, and what has been filed
    const P = D.powers, pos = (v) => { let i = P.findIndex((p) => p >= v); if (i < 0) return 100; if (i === 0) return 0; return 100 * (i - 1 + (v - P[i - 1]) / (P[i] - P[i - 1])) / (P.length - 1); };
    const c = D.ceilings[key()], fg = filedGW(); let h = '';
    if (c.how === 'bracketed') h += `<div class="c"><i style="left:${pos(c.gw)}%"></i></div>`;
    h += `<div class="f"><i style="left:${pos(fg)}%"></i></div>`;
    $('ticks').innerHTML = h;
    $('cap-note').innerHTML = (c.how === 'bracketed' ? `<span class="k c"></span>holds up to <b>${gwText(c.gw)}</b>` : c.how === 'below' ? `<span class="k c"></span>holds <b>less than ${gwText(c.gw)}</b>` : `<span class="k c"></span>holds <b>more than ${gwText(c.gw)}</b>`)
      + `<span class="k f"></span>filed: <b>${gwText(fg)}</b>`;
    drawChart(); drawByHeight(); drawUnit();
  }
  D.shells.forEach((s, i) => { const f = filedOf(i), b = document.createElement('button'); b.type = 'button'; b.dataset.v = i; b.innerHTML = `<b>${f[0][0]}–${f[1][1].toLocaleString('en-US')} km</b>${fmt(f[0][4] + f[1][4])} filed`;
    b.onclick = () => { S.band = i; placeFleet(); drawPlanes(); geo.attributes.aEl.needsUpdate = true; setEdges(); restart(); }; $('bands').appendChild(b); });
  const PN = { kind: 'Kind', baseline: 'Baseline', unkind: 'Unkind' };
  ['kind', 'baseline', 'unkind'].forEach((p) => { const b = document.createElement('button'); b.type = 'button'; b.dataset.v = p; b.innerHTML = `<b>${PN[p]}</b>`; b.onclick = () => { S.preset = p; restart(); }; $('presets').appendChild(b); });
  function restart() { S.year = 0; S.play = !REDUCED && !coach.open; show(); }
  [...$('views').children].forEach((b) => { b.onclick = () => { if (S.view === b.dataset.v) return; cv.style.opacity = 0; setTimeout(() => { S.view = b.dataset.v; show(); cv.style.opacity = 1; }, 250); }; });
  $('size').oninput = (e) => { S.si = +e.target.value; restart(); }; $('power').oninput = (e) => { S.pi = +e.target.value; restart(); };
  $('filed-btn').onclick = () => { S.si = D.sizes.indexOf(175); const fg = filedGW(); let best = 0; D.powers.forEach((p, i) => { if (Math.abs(Math.log(p / fg)) < Math.abs(Math.log(D.powers[best] / fg))) best = i; }); S.pi = best; S.preset = 'baseline'; restart(); };
  $('play').onclick = () => { const r = run(); if (!S.play && (S.year >= 50 || (r.r != null && S.year >= r.r))) S.year = 0; S.play = !S.play; show(); };
  { const c = $('chart'); let down = false; const set = (e) => { const b = c.getBoundingClientRect(); S.year = Math.max(0, Math.min(50, (e.clientX - b.left - CH.L) / (b.width - CH.L - CH.R) * 50)); S.play = false; show(); };
    c.addEventListener('pointerdown', (e) => { down = true; c.setPointerCapture(e.pointerId); set(e); }); c.addEventListener('pointermove', (e) => { if (down) set(e); }); c.addEventListener('pointerup', () => { down = false; }); c.addEventListener('pointercancel', () => { down = false; });
    c.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') { S.year = Math.max(0, Math.min(50, S.year + (e.key === 'ArrowLeft' ? -1 : 1))); S.play = false; show(); e.preventDefault(); } }); }

  // ---------------------------------------------------------------- helpers: a note behind every (i)
  const pop = $('pop'); let popFor = null;
  function closePop() { pop.hidden = true; if (popFor) popFor.setAttribute('aria-expanded', 'false'); popFor = null; }
  document.querySelectorAll('#sim .i').forEach((b) => { b.setAttribute('aria-expanded', 'false'); b.addEventListener('click', (e) => { e.stopPropagation(); if (popFor === b) { closePop(); return; } closePop();
      const [h, t] = HELP[b.dataset.help]; pop.innerHTML = `<b>${h}</b><p>${t}</p>`; pop.hidden = false; popFor = b; b.setAttribute('aria-expanded', 'true');
      const s = stage.getBoundingClientRect(), r = b.getBoundingClientRect(), w = Math.min(330, s.width - 24); pop.style.width = w + 'px';
      let x = r.left - s.left + r.width / 2 - w / 2; x = Math.max(12, Math.min(s.width - w - 12, x)); let y = r.bottom - s.top + 8; if (y + pop.offsetHeight > s.height - 8) y = Math.max(8, r.top - s.top - pop.offsetHeight - 8);
      pop.style.left = x + 'px'; pop.style.top = y + 'px'; }); });
  document.addEventListener('click', (e) => { if (!pop.hidden && !pop.contains(e.target)) closePop(); }); document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closePop(); if (coach.open) coach.end(); } });

  // ---------------------------------------------------------------- four steps for a first visit
  const coach = { open: false, i: 0,
    rect(name) { const s = stage.getBoundingClientRect(), c = cv.getBoundingClientRect();
      if (name === 'scene') { if (narrow()) return { x: c.left - s.left + 8, y: c.top - s.top + 8, w: c.width - 16, h: c.height - 16 };
        return { x: c.left - s.left + safe.l + 6, y: c.top - s.top + safe.t - 8, w: c.width - safe.l - safe.r - 12, h: c.height - safe.t - safe.b + 10 }; }
      const r = $({ build: narrow() ? 'controls' : 'card-build', time: 'timebar', out: 'card-out' }[name]).getBoundingClientRect(); return { x: r.left - s.left - 4, y: r.top - s.top - 4, w: r.width + 8, h: r.height + 8 }; },
    show() { const [name, h, p] = STEPS[this.i], r = this.rect(name), ring = $('coach-ring'), card = $('coach-card'), s = stage.getBoundingClientRect();
      ring.style.left = r.x + 'px'; ring.style.top = r.y + 'px'; ring.style.width = r.w + 'px'; ring.style.height = r.h + 'px';
      $('coach-n').textContent = `${this.i + 1} of ${STEPS.length}`; $('coach-h').textContent = h; $('coach-p').textContent = p; $('coach-back').hidden = this.i === 0; $('coach-next').textContent = this.i === STEPS.length - 1 ? 'Start' : 'Next';
      const cw = Math.min(340, s.width - 24), chh = card.offsetHeight || 190; card.style.width = cw + 'px'; let x, y;
      card.classList.toggle('fixed', narrow());
      if (narrow()) { const vh = $('view').getBoundingClientRect().height; x = 12; y = 0; scrollTo({ top: s.top + scrollY + r.y - (name === 'scene' ? 96 : vh + 104), behavior: REDUCED ? 'auto' : 'smooth' }); }
      else if (name === 'build') { x = r.x + r.w + 16; y = r.y + 150; } else if (name === 'out') { x = r.x - cw - 16; y = r.y + 40; }
      else if (name === 'time') { x = r.x + (r.w - cw) / 2; y = r.y - chh - 16; } else { x = r.x + (r.w - cw) / 2; y = r.y + r.h - chh - 30; }
      card.style.left = Math.max(12, Math.min(s.width - cw - 12, x)) + 'px'; card.style.top = Math.max(12, y) + 'px'; $('coach-next').focus({ preventScroll: true }); },
    start() { this.open = true; this.i = 0; S.play = false; closePop(); $('coach').hidden = false; this.show(); show(); },
    end() { this.open = false; $('coach').hidden = true; try { localStorage.setItem('compute-tour', '1'); } catch (e) { /* private mode */ } if (S.year < 1) restart(); },
  };
  $('coach-next').onclick = () => { if (coach.i === STEPS.length - 1) coach.end(); else { coach.i++; coach.show(); } };
  $('coach-back').onclick = () => { coach.i = Math.max(0, coach.i - 1); coach.show(); }; $('coach-skip').onclick = () => coach.end(); $('tour').onclick = () => coach.start();

  // ---------------------------------------------------------------- the loop
  let last = null, shown = -1, frames = 0, slow = 0, first = true;
  function frame(now) {
    const dt = last == null ? 0 : Math.max(0, Math.min(0.1, (now - last) / 1000)); last = now;
    const W = cv.clientWidth, H = cv.clientHeight;
    if (renderer.domElement.width !== Math.round(W * PR) || renderer.domElement.height !== Math.round(H * PR)) { renderer.setPixelRatio(PR); renderer.setSize(W, H, false); if (composer) { composer.setPixelRatio(PR); composer.setSize(W, H); } measure(); if (coach.open) coach.show(); show(); }
    if (!STILL) U.uTime.value += dt * 0.7; else U.uTime.value = +(q.get('t') ?? 40);
    earthU.uSpin.value = U.uTime.value * 0.05884;
    const r = run();
    if (S.play) { const y0 = S.year; S.year = Math.min(r.r != null ? Math.min(50, r.r + 0.01) : 50, S.year + dt * 50 / 18); if (S.year >= 50 || (r.r != null && S.year >= r.r)) S.play = false;
      const ex = Math.max(0, serie(r, 3, S.year) - serie(r, 3, y0)); let n = Math.floor(ex) + (Math.random() < ex - Math.floor(ex) ? 1 : 0); for (n = Math.min(n, 5); n > 0; n--) flash(); }
    for (let k = 0; k < FL; k++) if (flAge[k] < 1.5) flAge[k] += dt / 0.85; flGeo.attributes.aAge.needsUpdate = true;
    if (Math.abs(S.year - shown) > 0.02 || S.play) { shown = S.year; show(); }
    const k = STILL || first ? 1 : 1 - Math.exp(-dt * 7), uc = U.uCount.value; for (let s = 0; s < NS; s++) uc[s] += (dots(r, s, S.year) - uc[s]) * k;
    U.uFleet.value += (serie(r, 0, S.year) / D.dot - U.uFleet.value) * k; U.uDead.value += (serie(r, 1, S.year) / D.dot - U.uDead.value) * k;
    U.uPx.value = PR; U.uFa.value = Math.min(1, 2.0 / Math.sqrt(Math.max(1, U.uFleet.value) / 1000));
    if (S.view === 'globe' && G.idle && !STILL && !REDUCED) G.th += dt * 0.02;
    placeCamera(W, H, now); placeTags(W, H);
    if (composer && glow) composer.render(); else renderer.render(scene, cam);
    // a slow device gives up the glow first, then the sharpness
    if (!STILL && dt > 0) { frames++; if (dt > 0.034) slow++; if (frames === 90) { if (slow > 45) { if (glow) glow = false; else if (PR > 1) PR = 1; } frames = 0; slow = 0; } }
    if (first) { first = false; loader.done(); let seen = false; try { seen = !!localStorage.getItem('compute-tour'); } catch (e) { seen = true; }
      if (STILL || q.has('notour')) { if (q.has('tour')) { coach.start(); coach.i = +q.get('tour'); coach.show(); } if (q.has('help')) document.querySelector(`#sim .i[data-help="${q.get('help')}"]`).click(); }
      else if (!seen) setTimeout(() => coach.start(), 900); else S.play = !REDUCED && !q.has('year'); }
    requestAnimationFrame(frame);
  }
  setEdges(); measure(); show(); document.fonts.ready.then(() => { measure(); show(); });
  addEventListener('resize', () => { PR = Math.min(devicePixelRatio || 1, narrow() ? 1.5 : 2); closePop(); });
  loader.set(1, 'Ready');
  requestAnimationFrame(frame);
}

main().catch((e) => { console.error(e); loader.fail('The figure could not be loaded (' + (e && e.message ? e.message : e) + '). Every number is in the article below.'); });
