// Shared by both studies: which section the reader is in, and printing with every fold-out open.
const $ = (id) => document.getElementById(id);
const groups = ['.sec-nav', '.rail nav'].map((s) => [...document.querySelectorAll(s + ' a[href^="#"]')].map((a) => [a, $(a.hash.slice(1))]).filter(([, n]) => n));
function mark() { for (const g of groups) { const on = g.filter(([, n]) => n.getBoundingClientRect().top <= 150).at(-1) ?? g[0]; for (const [a] of g) { if (a === on[0]) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); } } }
addEventListener('scroll', mark, { passive: true }); addEventListener('resize', mark); mark();
$('print').onclick = () => print();
let shut = []; addEventListener('beforeprint', () => { shut = [...document.querySelectorAll('.paper details:not([open])')]; shut.forEach((d) => { d.open = true; }); }); addEventListener('afterprint', () => shut.forEach((d) => { d.open = false; }));
if (new URLSearchParams(location.hash.slice(1)).has('paper')) document.documentElement.classList.add('paper-only');   // #paper: the text alone
