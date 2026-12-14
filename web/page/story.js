// The middle of /compute: the table of tests drives one chart; section marks; the simulator is fetched when it comes near.
const $ = (id) => document.getElementById(id), root = document.documentElement;
const first = location.hash.slice(1), query = new URLSearchParams(first), fmt = (n) => Math.round(n).toLocaleString('en-US');

// ---------------------------------------------------------------- the simulator
const stage = $('sim'), direct = ['band', 'si', 'pi', 'year', 'preset', 'view', 'help', 'tour', 'still', 'notour'].some((k) => query.has(k));
const near = new IntersectionObserver(([e]) => { if (!e.isIntersecting) return; near.disconnect();
  import(stage.dataset.module).catch(() => { $('loader').classList.add('failed'); $('lmsg').textContent = 'The 3D view could not be loaded. Everything else on the page works without it.'; }); }, { rootMargin: '400px' });
if (!query.has('paper')) near.observe(stage);

// ---------------------------------------------------------------- one test at a time
const D = JSON.parse($('series').textContent), tiles = [...document.querySelectorAll('.holds button')], HEIGHT = { 575: '550–600 km', 725: '700–750 km', 975: '950–1,000 km' };
const CO = { 10: '#eef1f5', 1000: '#7dccf2' }, NAME = { 10: '100,000 small', 1000: '1,000 big' };
let pick = { c: 'baseline', km: '575' }, hover = null;
{ const p = new URLSearchParams(location.search), b = tiles.find((x) => x.dataset.case === p.get('case') && x.dataset.km === p.get('layer')); if (b) pick = { c: b.dataset.case, km: b.dataset.km }; }
const lines = () => { const runs = D.runs[pick.c + '|' + pick.km], ctl = D.control[pick.c]; return [10, 1000].map((kw) => { const r = runs[kw]; return { kw, r, p: r.t.map((t, i) => { const a = Math.min(49, Math.floor(t)); return [t, Math.max(0, r.f[i] - (ctl[a] + (ctl[a + 1] - ctl[a]) * (t - a)))]; }) }; }); };
const short = (n) => (n >= 1e6 ? +(n / 1e6).toFixed(1) + ' million' : fmt(n));
function draw() {
  const svg = $('tr-plot'), W = svg.clientWidth, H = svg.clientHeight; if (!W) return; const L = 74, R = W < 600 ? 14 : 128, T = 14, B = 30, ls = lines(), top = Math.max(...ls.flatMap((l) => l.p.map((p) => p[1])));
  const raw = top / 4, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find((s) => s * mag >= raw) * mag, hi = top * 1.06, X = (t) => L + (W - L - R) * t / 50, Y = (v) => H - B - (H - B - T) * v / hi;
  let o = ''; for (let v = 0; v <= hi; v += step) o += `<path d="M${L} ${Y(v)}H${W - R}" stroke="#23272e"/><text x="${L - 10}" y="${Y(v) + 4}" text-anchor="end">${short(v)}</text>`;
  for (let t = 0; t <= 50; t += 10) o += `<text x="${X(t)}" y="${H - 8}" text-anchor="middle">${t ? t : 'year 0'}</text>`;
  const ends = ls.map((l) => Y(l.p.at(-1)[1])); if (Math.abs(ends[0] - ends[1]) < 36) { const mid = (ends[0] + ends[1]) / 2, up = ends[0] <= ends[1] ? 0 : 1; ends[up] = mid - 18; ends[1 - up] = mid + 18; }
  ls.forEach((l, i) => { const d = l.p.map(([t, v]) => X(t).toFixed(1) + ' ' + Y(v).toFixed(1)).join('L'), e = l.p.at(-1);
    o += `<path d="M${X(0)} ${Y(0)}L${d}L${X(e[0])} ${Y(0)}Z" fill="${CO[l.kw]}" fill-opacity=".07"/><path d="M${d}" fill="none" stroke="${CO[l.kw]}" stroke-width="2.4" stroke-linejoin="round"/>`;
    if (l.r.stop) o += `<circle cx="${X(e[0])}" cy="${Y(e[1])}" r="5" fill="#000" stroke="${CO[l.kw]}" stroke-width="2"/>`;
    if (R > 50) { const ex = X(e[0]) + 10, ey = Math.min(H - B - 16, Math.max(T + 6, l.r.stop ? Y(e[1]) + (i && ls[0].r.stop ? 40 : 8) : ends[i])); o += `<text x="${ex}" y="${ey}" style="fill:${CO[l.kw]};font-weight:600;font-size:14px">${NAME[l.kw]}</text><text x="${ex}" y="${ey + 16}">${l.r.stop ? 'stopped, year ' + l.r.stop.toFixed(0) : short(e[1])}</text>`; } });
  if (hover != null) { o += `<path d="M${X(hover)} ${T}V${H - B}" stroke="#9aa1ab"/>`; ls.forEach((l) => { const a = l.p.find((p) => p[0] >= hover - 1e-6); if (a) o += `<circle cx="${X(a[0])}" cy="${Y(a[1])}" r="4.5" fill="${CO[l.kw]}" stroke="#000" stroke-width="1.5"/>`; }); }
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.innerHTML = o; svg._x = (x) => Math.max(0, Math.min(50, Math.round((x - L) / (W - L - R) * 50)));
}
function words() {
  const [a, b] = lines(), y = hover ?? 50, val = (l) => { const p = l.p.find((q) => q[0] >= y - 1e-6); return p ? short(p[1]) : 'stopped'; };
  $('tr-name').textContent = D.name[pick.c] + ', ' + HEIGHT[pick.km]; $('tr-text').textContent = D.text[pick.c];
  $('tr-sun').hidden = !!(a.r.stop || b.r.stop); $('tr-read').innerHTML = `Fragments added by year ${y}: <b style="color:${CO[10]}">${val(a)}</b> with small satellites, <b style="color:${CO[1000]}">${val(b)}</b> with big ones.`;
  $('tr-note').textContent = a.r.stop || b.r.stop ? 'A run is stopped once the debris in low orbit passes 30 times the starting count, so there is no 50-year average for it. The cutoff is ours; passing it does not prove a chain reaction.'
    : `Average over 50 years: ${fmt(a.r.mean)} and ${fmt(b.r.mean)}. Power lost: ${a.r.lost.toFixed(1)} and ${b.r.lost.toFixed(1)} MW a year.` + (pick.km === '975' && pick.c === 'baseline' ? ' Splitting the mass classes more finely turns the order round, so the model cannot rank them here.' : pick.km === '975' && pick.c === 'radiator_survives' ? ' The gap is smaller than the error of the mass classes.' : pick.km === '575' && pick.c === 'linear_body' ? ' With finer mass classes the gap halves, to 5%.' : pick.km === '975' ? ' Not repeated with finer mass classes, which turned the baseline round at this height.' : '');
}
const show = () => { tiles.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.case === pick.c && b.dataset.km === pick.km))); words(); draw(); };
tiles.forEach((b) => { b.onclick = () => { pick = { c: b.dataset.case, km: b.dataset.km }; hover = null; show(); }; });
{ const svg = $('tr-plot'); svg.addEventListener('pointermove', (e) => { hover = svg._x?.(e.clientX - svg.getBoundingClientRect().left) ?? null; words(); draw(); }); svg.addEventListener('pointerleave', () => { hover = null; words(); draw(); }); }
new ResizeObserver(draw).observe($('tr-plot')); show();

// chapter links that arrive from elsewhere, once fonts have settled the height
const target = direct ? stage : first && !first.includes('=') && $(first);
if (target && target !== $('finding') && !query.has('paper')) { let moved = false; const stop = () => { moved = true; }; ['wheel', 'touchstart', 'pointerdown', 'keydown'].forEach((t) => addEventListener(t, stop, { once: true, passive: true }));
  document.fonts.ready.then(() => { if (!moved) { const d = target.closest('details'); if (d) d.open = true; target.scrollIntoView({ behavior: 'instant' }); } }); }
