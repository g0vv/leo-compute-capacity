// Capacities of the six filed shells from the model of the /million page (the deployed model.js, unchanged).
// usage: node scripts/15_million_page_model.mjs <firebase folder of the site> results/million_page_model.json
// (reads the site's public data feeds: catalogue density, space weather, the Starlink fleet)
import { readFileSync, writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const [root, out] = process.argv.slice(2);
const M = await import(pathToFileURL(`${root}/public/million/model.js`).href);
const get = async (n) => (await fetch(`https://starlitics.web.app/api/${n}?x=${Date.now()}`)).text();
const [den, tl, swText, fleet] = await Promise.all(['density', 'timeline', 'spaceweather', 'fleet'].map(get));
const A = JSON.parse(readFileSync(`${root}/public/million/air.json`, 'utf8'));
const cat = M.catalogue(JSON.parse(den)), airm = M.airModel(A), sw = M.spaceWeather(swText), T = JSON.parse(tl), tr = M.transitSpeeds(T);
const base = { cat, airm, sw, kfit: M.calibrateK(T, cat), Bfit: M.calibrateB(T, sw, airm), upSpeed: tr.up, downSpeed: tr.down, sl: M.starlinkGroups(JSON.parse(fleet)) };
const CASES = {
  'page defaults (4,000 kg, 1,129 m2, 6.9% of hits lethal, 2% left dead)': {},
  'our 175 kW unit (2,333 kg, 521 m2, 19.4% lethal, 1% left dead)': { massKg: 2333, areaM2: 521, killPct: 19.4, failPct: 1 },
  'our unit, lethal at the bus only (4.0%)': { massKg: 2333, areaM2: 521, killPct: 4.0, failPct: 1 },
};
const res = { made: new Date().toISOString(), shells: M.SHELLS.map((s) => ({ id: s.id, lo: s.lo, hi: s.hi, inc: s.inc })), cases: {} };
for (const [label, opt] of Object.entries(CASES)) {
  const t0 = Date.now();
  const sim = M.simulate(base, opt);
  const cap = sim.cap.map((c) => ({ quiet: c.quiet, cycle: c.cycle, active: c.active }));
  const holds = M.SHELLS.map((_, i) => M.holds(base, opt, i, 2100, 1e8));
  res.cases[label] = { opt, capacity_R1: cap, keeps_flying_to_2100: holds, rToday: sim.rToday.map((r) => r.total) };
  console.log(label, '[' + Math.round((Date.now() - t0) / 1000) + ' s]');
  console.log('  R<1, cycle :', cap.map((c) => Math.round(c.cycle)).join(' / '));
  console.log('  R<1, quiet :', cap.map((c) => Math.round(c.quiet)).join(' / '));
  console.log('  R<1, active:', cap.map((c) => Math.round(c.active)).join(' / '));
  console.log('  keeps flying to 2100:', holds.map(Math.round).join(' / '));
  writeFileSync(out, JSON.stringify(res, null, 1));
}
