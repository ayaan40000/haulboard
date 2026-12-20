# E1001 display v5 — publishable live pages

Variation B (Cards), 800×480, grayscale-first. Every page fetches its data
client-side at load and refetches every 5 minutes; no private data is baked
into the HTML/JS. SenseCraft can load each page URL directly, or
`index.html` rotates all 11 (Today recurs mid-cycle, 235s total).

Shared assets: `e1001.js` (all fetching + rendering logic, ported from the
local `display-v5/generate.py`) and `e1001.css` (Variation B CSS verbatim,
Inter embedded). QR on the HaulBoard/Grocery slides is inline SVG →
https://ayaan40000.github.io/haulboard/family.html

## Data fetched (relative to this folder)

| Page | Fetches |
|------|---------|
| 01 Today | `../data/e1001.json`, Open-Meteo (Stafford TX, °F) |
| 02 Deadlines | `../data/e1001.json` |
| 03 Events | `../data/events-latest.json` → dated events file, `../data/family-events.json`, `../data/e1001.json` |
| 04 Calendar | `../data/e1001.json`, `../data/family-events.json` |
| 05 Next 5 days | `../data/e1001.json`, `../data/family-events.json`, Open-Meteo |
| 06 HaulBoard | newest `../data/coupons-deals-*.json`, `../data/prices.json`, `../data/family-list.json` |
| 07 Couponing | newest `../data/coupons-deals-*.json` |
| 08 Meat | `../data/prices.json` |
| 09 Grocery | `../data/family-list.json` |
| 10 Expiring | newest `../data/coupons-deals-*.json`, `../data/prices.json`, optional `../data/wishlist.json` |
| 11 Weather | Open-Meteo, `../data/e1001.json` (family line / day marks) |

`e1001.json` schema: `{generatedAt, tasks:[{title, due (YYYY-MM-DD|null),
dueTime (HH:MM|null), priority, tags[]}], events:[{title, start (ISO),
end (ISO|null), allDay}]}`. Hard deadline = priority ≥ 5 or tag
deadline/money/settlement; routine = tag `system` (hidden).

Newest coupons/events file discovery, fastest path first:
`../data/coupons-latest.json` / `events-latest.json` pointer (same-origin)
→ GitHub Contents API listing of `data/` (unauthenticated, slow —
fallback only, never on the critical path; SenseCraft screenshots early)
→ probe the last 21 days. Discovery cached 25 min. Keep both pointers
updated on each Friday publish. Expiring renders wishlist terms
immediately and its deal list as soon as coupons land; the 1 MB
`prices.json` (wishlist last-tracked price only) never gates the slide.

Honest states: loading / empty / couldn't-load; a failed refetch keeps the
last good data and says so; `e1001.json` older than 1 hour shows a STALE
pill with its data-as-of time. Expired deals/events hide client-side
(America/Chicago). Wishlist terms come from `../data/wishlist.json` if
published, else the baked fallback (okra pickles, hummus).
