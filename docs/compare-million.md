# This model against the model of the /million page

The live page https://starlitics.web.app/million answers "How many can each shell hold?" with
its own, older model (JavaScript, `public/million/model.js` of the site). Two models by one
author must not contradict each other without saying why. `scripts/15_million_page_model.mjs`
runs the page's model unchanged in node; `scripts/15_compare_million.py` puts our ceilings
beside it. Numbers are satellites of 175 kW (2,333 kg, 521 m2 mean cross-section). For the
page the two filed shells of each band, each computed alone, are added (18 to 37 km thick);
ours is one 50 km shell.

| | 550-600 km | 700-750 km | 950-1,000 km |
|---|---|---|---|
| Ours: sweep baseline (static air, 50 years, panels slow debris) | 140,259 | 26,008 | 9,072 |
| Ours: + Sun as over a cycle (F10.7 = 110) | 82,839 | 17,989 | 8,165 |
| Ours: + 200 years | 64,790 | 8,310 | 1,837 |
| Ours: + panels do not slow debris (our withdrawn rule) | 20,701 | 1,270 | under 286 |
| Ours: + panels answer like a solid body (upper bound) | 6,972 | 475 | under 286 |
| Ours: the same with a quiet Sun throughout (F10.7 = 70) | 1,488 | under 286 | under 286 |
| Page: R < 1, Sun as a cycle | 48,196 | 1,015 | 4 |
| Page: R < 1, quiet Sun (F10.7 = 70) | 3,111 | 39 | 0 |
| Page: R < 1, active Sun (F10.7 = 150) | 209,912 | 5,382 | 33 |
| Page: keeps flying to 2100 | 17,588 | 1,781 | 124 |
| Page: R < 1, Sun as a cycle, bus only | 201,804 | 4,514 | 16 |
| Page: R < 1, quiet Sun (F10.7 = 70), bus only | 13,758 | 175 | 0 |
| Page: R < 1, active Sun (F10.7 = 150), bus only | 846,344 | 23,549 | 141 |
| Page: keeps flying to 2100, bus only | 70,429 | 7,344 | 652 |

Each "Ours: +" row keeps the changes of the rows above it. Page rows marked "bus only" leave
a satellite dead in orbit only when small debris hits its bus (4.0% of its area), as our
model does; the other page rows leave every satellite ended by small debris dead in orbit
(19.4%: bus and radiator), which is how the page works. 286 satellites (0.05 GW) is the
floor of our search.

## What differs

1. **The question.** Page, "R < 1": the largest fleet for which one tracked fragment leads to
   fewer than one new one, however slowly, for ever. Page, "keeps flying to 2100": the
   operator's question, month by month: no more satellites lost to small debris than are
   replaced, no more than 15 dodges a day. Ours: fragments of 1 cm and more pass 30 times
   today's within 50 years, every lost satellite replaced.
2. **The Sun.** Page: a quiet Sun, an active Sun, or NOAA's forecast cycle. Our sweep: a
   static profile equal to F10.7 of 130-140. The page's own range from quiet to active Sun
   is a factor of 67 at 550-600 km.
3. **What stays dead.** Page: every satellite ended by small debris. Ours: only those hit on
   the bus; a hit on the radiator ends the satellite but it is brought down. A factor of
   about four in the page's numbers.
4. **Panels.** Page: a fragment that meets a dead satellite anywhere on its mean
   cross-section (521 m2, panels included) hits a solid body: break-up if it is heavy enough,
   otherwise ejecta of its own mass times v^2, by the NASA model. Ours: only the body (21 m2)
   is solid; what crosses a panel is slowed with the material it punches out and mostly
   re-enters (momentum exchange, after Jing 2026). Our first run had panels that did not
   slow debris and was withdrawn (method.md, section 5.1).
5. **Today's debris.** Page: evolves; its growth number with no new satellite at all is
   0.02 / 0.05 / 0.10 / 0.19 / 0.71 / 1.44 for the six filed shells from the lowest, so at 967-1,002 km today's
   debris already grows by itself and nothing fits by definition. Ours: held steady by
   constant sources (as in Jing 2026), so a result is what the fleet adds.
6. **Shells.** Page: the filed shells, two inclination families with their crossing speeds
   by latitude. Ours: one mixed shell at 10 km/s (method.md, section 12, gives the
   correction: a factor of 0.7 to 1.1 on the rate).
7. **Fragments.** Page: tracked fragments and 50 small ones per tracked one, spread over
   100 km either way. Ours: twelve classes by mass from 1.47 g, moved between shells by their
   separation speed.

## Do they contradict each other?

- **550-600 km: no.** With the Sun as over a cycle our shell holds 82,839 satellites
  (64,790 on a 200-year horizon); the page gives 48,196 to 201,804, depending on
  which ended satellites stay in orbit. The sweep's own number (140,259) is higher
  because its air is that of an active Sun; the page with an active Sun gives 209,912.
- **700-750 km: by a factor of 1.8 to 18.** Ours holds 17,989 over 50 years and 8,310
  over 200; the page gives 1,015 to 4,514. Like for like (200 years, bus only) the gap is
  a factor of 1.8. With panels that do not slow debris our model falls to 1,270, and to
  475 if every panel, of working satellites too, answers like a solid body.
- **950-1,000 km: yes, by a factor of 118 to 2,216.** Ours holds 8,165 over 50 years and
  1,837 over 200; the page gives 4 to 16, because there today's debris is at or near
  R = 1 before any satellite is added.

The gap that grows with height has three named causes: the horizon (R < 1 is the limit of an
endless one, and high up everything is slow), which ended satellites stay in orbit, and
today's debris (difference 5). On the panels this repository's model is the corrected one.
On today's debris the page's view, that the region near 1,000 km is at the edge of growing
by itself, is the common one in the literature (Liou and Johnson 2006); holding today's
debris steady, as here, isolates what the fleet adds at the price of hiding that. Above
900 km neither model's number should be quoted without the other's beside it.
