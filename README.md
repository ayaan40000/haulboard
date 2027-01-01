# HaulBoard — Know before you go

Weekly grocery and meat deals near Stafford, TX 77477, verified from store flyers and retailer ads.

**Live site:** https://ayaan40000.github.io/haulboard/
**Repo:** https://github.com/ayaan40000/haulboard

## What it is

HaulBoard answers one question before a shopping trip: *where is each item cheapest this week, and is it worth the stop?* It is built for a halal household in Stafford, TX, and is updated every Friday.

Sections on the page:

- **Top picks** — the 5–8 best verified deals of the week, headline deal first
- **Store sections** — core stores checked every run: Al Aqsa Bangla Bazaar, World Food Warehouse, and Al Madina Supermarket; plus Hala Market, Papa Mart, Desi Brothers, Big Basket Stafford, Jerusalem, Prime Bazaar, and Meat Grinder Market
- **Big retailers** — H-E-B, Walmart (Sugar Land, Hwy 6), Aldi, Kroger weekly ads for 77477, plus Flipp
- **Price compare** — best price per item across stores, plus full price tables by category, rebuilt weekly from the price database. Filter chips narrow the tables by type — beef, goat, poultry, lamb, seafood, leafy greens, fruit, fresh produce, canned produce — and a toggle sorts every table by best price
- **Coupons & promos** — one deal list, every deal once (final structure Dec 1, 2026, spec in `docs/COUPONS-REDESIGN-SPEC.md`). A controls bar filters by store, groups by store or by creator, sorts by best net / ends soon / pay least, and can show freebies only. **"Recommended this week"** leads the view: 1–3 hand-picked deals of the week as full cards with a "Deal of the week" badge and the reason (logged in `data/coupons-picks-log.json`). Basket "scenario" deals (built on a store coupon like DG's $10 off $40) sort first inside every group and carry a Reference link to the source post plus a "Coupons it calls for" clip list. CVS/Walgreens scenarios are built as true transaction sequences — rewards earned in one transaction (ExtraBucks, Walgreens Cash, Register Rewards) roll into the next to drive out-of-pocket down — and every scenario carries an "Activate before you go" section listing the rebate-app offers to add before shopping (Ibotta offers cannot be added after a purchase). **"Clip first"** is collapsible (starts closed, your open/closed choice is saved) and is generated from the deals themselves — every coupon to clip, grouped by store app, threshold coupons first — and a tick there ticks the same coupon on every deal card (state saved on your device). Each deal card is collapsed to the essentials (store, net-first money line with the reward named, "Buy N items · Clip M coupons", badges like FREE / Ends Sat / UNVERIFIED) and expands to What to buy (item-by-item cart with a store-app Search tap link per item), What to clip (coupon chips to the store's clip gallery, scenario warnings first), and The math in four labelled lines — shelf total, you pay, you get back (named, for a future trip), net after rewards. Deals come from the followed Facebook couponers' image posts plus the Friday run's own finds, deduped so a deal appears exactly once; Aldi has no coupon program. Since Dec 5, 2026 the list also pulls weekly from coupon websites — DealSeek (the only publisher of planned multi-transaction roll sequences), RetailShout (structured per-deal scenarios and the only H-E-B scenario source), The Freebie Guy's DG Saturday scenarios, and Southern Savers / iHeart / Krazy Coupon Lady as cross-checks — website finds carry the same VERIFIED / UNVERIFIED marking. Every scenario item also carries a substitution line (Dec 5, 2026, spec §2.7) — an "If out of stock" swap where the coupon terms allow one (a named swap with a grounded price, or any same-promo-group item keeping the group at/above its threshold), or an honest "No swap" note where the coupon names that exact item. The collapse controls are tab-sized (48px chevron chips; the Clip first toggle is a full tab with a "Show coupons" label).
- **Coupon tracking** — register outcomes are logged in `data/coupon-outcomes.json` as run bookkeeping (kept off the shopping page); expiry shows as a badge on each card and drives the Ends soon sort
- **Essentials** — a stock-up table for household essentials (paper goods, laundry, cleaning, health & beauty): each essential has a stock-up price set only from a real sourced deal price, shown next to the best tracked price, plus a per-store clearance & seasonal-reset tracker (Dollar General penny list and markdowns refreshed weekly)
- **Tracks D/E/F (pilot, in development since Dec 27, 2026)** — clothing & apparel clearance, furniture & home goods, and bodegas/warehouses/clearance outlets moved from future to pilot. Scaffolding only so far: pilot schemas and source lists in `data/track-d-apparel.json`, `data/track-e-furniture.json`, `data/track-f-clearance.json` (no deals captured yet — nothing is published for these tracks until a capture round files verified or labelled prices), protocol in `docs/tracks-d-e-f.md`. They earn board space only after 2 clean pilot rounds, per the roadmap gate. Each pilot file tracks `clean_rounds` and a `round_log` (Track D round 1, Dec 29: attempted from public web, zero verified captures — in-store clearance prices are not published online, so that round does not count as clean), and `validate_tracks.py` machine-checks every deal against the file's schema before publish
- **Free food near Stafford** — food distributions within ~10 miles in the next 10 days, re-verified each run. Every row links to the organisation's own page, so the exact details of each drive are one tap away
- **Events** — family events within ~30 minutes' drive of Stafford for two adults and a 4-year-old: festivals, Diwali celebrations, halal food events, free museum nights and library toddler programs. Verified on the organiser's or venue's own page, or marked UNVERIFIED with the missing detail named. Refreshed every Friday with a rolling 21-day lookahead; known travel windows are honoured (events during a trip are noted as skipped, never presented as options). Filter chips (Free, Weekend, This week, ≤15 min drive) and a date/drive sort keep the long list readable, and a "Do not miss" card picks the top 5 for the family each week
- **Store watchlist** — every store checked each week
- **My list / Plan my haul** — add deals, set quantities, and the planner groups them by store with subtotals, a trip total, a savings meter (vs the next-best listed price for the same item), a fewest-stops pick, and Copy/Print. Store groups are ordered on a geographic loop from Stafford, and the summary shows the route (store → store → …) and the trip total against a ~$58 weekly food guide. Saved only on your own device (browser local storage, nothing is sent anywhere)
- **Wishlist** — product types you want (no brands — "okra pickles", "hummus"), kept on your device in My List. The board flags any wishlist type that is on sale this week with its cheapest deal and a one-tap Add; the Friday run also checks the full price database and coupon shortlist and files a "Wishlist hits this week" card
- **At home / suggested basket / budget** — the At home card has a "Take or pick a photo" button (camera on phones) for receipts, the pantry, the fridge or anything else in the house — not just food. Photos stay on your device; send them to Muse in chat (or via the card's Share button) and Muse reads them into a home inventory shown on the board. The Friday run builds a suggested basket (wishlist hits and low staples, minus what is already at home), and a budget card tracks logged spending against the household targets: food $250/month, household non-food $100/month

## How it updates

Every Friday (~9:37 AM CT) an automated run:

1. Sweeps each watchlist store's Facebook and Instagram flyers — every post, every carousel image, and the Photos grid, because prices live in the flyer images
2. Pulls the big retailers' weekly ads and coupon sources
3. Re-verifies free-food distributions and refreshes the Events tab (rolling 21-day lookahead)
4. Files **every** captured price into the price database (deals, coupon prices, and regular flyer prices; expired prices stay as history). Undated flyer prices are closed when a later flyer supersedes them, so a stale price never shows as current
5. Rebuilds the price-compare and category tables, refreshes this page, sets both header dates from one value, greys out coupon cards whose deals have ended (in markup at build time, and client-side in the visitor's browser between Friday refreshes), regenerates the e-paper display screens (`python3 display/generate_display.py`), and runs the pre-push validator (`validate.py` — marker integrity, header dates, privacy scan, Add-button formats, page size; a failure blocks the push) before pushing to this repo — GitHub Pages then redeploys automatically
6. Posts a short Friday summary (best deals, coupon finds, free distributions) in the owner's chat

## Builder (local tooling, not published)

`build_board.py` + `boardkit.py` (in the owner's grocery-deals workspace) rebuild this page between its paired markers. All weekly narrative — lede, headline, Top Picks, store index/blocks/footers, wishlist, budget, free food, events window, sweep paths — lives in `weekly-YYYY-MM-DD.json`; Friday edits that JSON only. It is schema-validated before any write, and no pork or other non-halal meat may be a Top Pick / featured deal on this halal board (owner ruling Jan 1, 2027); plain ad-data rows in store blocks may remain, clearly not featured. Coupon expanders carry `aria-controls` wiring and cross-year validity ranges print both years; `validate.py` enforces ids/aria targets and a parseable `data-valid-to` on every coupon card.

## E-paper display screens

Static 800×480 monochrome screens for the reTerminal E1001 kitchen display, regenerated from the same weekly data on every publish (`display/generate_display.py`) and served from `display/`: Top Deals, Meat & Staples, Coupon Run (plus per-store DG/CVS/Walgreens cards), Expiring Soon, Budget Pulse, Free + Family, Best by Store, an index, and a rotator that cycles them every 30 minutes. Point SenseCraft HMI at `https://ayaan40000.github.io/haulboard/display/rotator.html` (or any single screen). Rows whose deal has expired since the board was built hide themselves, so the wall never shows a dead price as live.

Every item is tagged **VERIFIED** (seen on the store/org's own post, flyer, or page that run) or **UNVERIFIED**. Prices are never invented.

## E1001 auto-update sync

`data/e1001.json` (TickTick task titles/dates + Google Calendar event titles/dates for the E1001 display; descriptions, locations and attendees are never published) is refreshed by the `E1001 sync` GitHub Actions workflow (`.github/workflows/e1001-sync.yml`, cron every 15 minutes + manual dispatch) running `tools/update_e1001.py` (stdlib only). The same run syncs family-page grocery items and event picks into TickTick one-way, deduped by `data/family-sync-state.json`. It needs two repo secrets (`TICKTICK_TOKEN`, `GCAL_ICAL_URL`) — setup steps, cadence caveats and the exact schema are in `docs/E1001-SYNC.md`. Note this repo is public, so task/event titles in `data/e1001.json` are world-readable; keep sensitive detail in descriptions, which the pipeline never reads.

## Phone web app

The site is a progressive web app: open the live link in your phone browser and choose **Add to Home Screen**. It launches full-screen, keeps the current board available offline, and refreshes to the new board each Friday after the push.

## Family page (shared grocery list + event picks)

**Live:** https://ayaan40000.github.io/haulboard/family.html — reached by QR code on the fridge; Nayab is the main user, Ayaan occasional. One mobile-first page, same design language as the board, with three sections:

- **Grocery list** — add an item with optional quantity/note, tagged with who added it (Nayab/Ayaan selector, remembered per phone), check items off, remove them, clear the checked-off pile
- **Family events** — upcoming events from the newest dated `data/events-YYYY-MM-DD.json` (the page discovers it itself: GitHub Contents API listing of `data/` first, then the `data/events-latest.json` pointer, then a probe of recent Fridays), with Free / Weekend / Interested-only filters, search, and an **Interested** toggle per event
- **Our calendar** — the Interested picks grouped by day, soonest first (list-by-date, not a month grid — it reads better on a phone)

**How writes work.** There is no server and no token in the page, the QR code, or this repo. Each phone asks once for a GitHub fine-grained personal access token and keeps it in that phone's browser `localStorage` only. With a token, the page writes directly to this repo through the GitHub Contents API (`GET` the JSON file for its `sha`, edit, `PUT` it back with the `sha`; on a 409 clash it refetches and retries once). Every save is one small git commit to `data/family-list.json` or `data/family-events.json`, so the other phone sees the change in about a minute (GitHub Pages/raw propagation). Without a token the page is read-only: it reads the same JSON from `raw.githubusercontent.com` (cache-busted, same-origin fallback) and shows a clear read-only banner with editing disabled.

**One-time token setup (Ayaan).**

1. Create a fine-grained PAT at https://github.com/settings/personal-access-tokens/new — resource owner `ayaan40000`, **Repository access: Only select repositories → `haulboard`**, **Permissions → Contents: Read and write**, expiry of your choice (a year is reasonable; renew when it lapses). Nothing else.
2. Open `family.html` on each phone (scan the QR), scroll to **Phone setup**, paste the token, tap **Save token on this phone**. The page checks the token against GitHub before storing it and shows the connection status there; **Clear token** removes it from that phone.
3. Same token on both phones, or one token each — either works. If a phone is lost or the token leaks, revoke it in GitHub Settings → Developer settings → Fine-grained tokens and issue a new one; the old token stops working everywhere.

**Data shapes** (also documented inside each file's `schema` field): list items are `{id (uuid), text, qty, note, addedBy, addedAt, done, doneAt, doneBy}`; event picks are `{id, eventId, title, date, time, venue, address, cost, source, pickedBy, pickedAt}` where `id` is derived deterministically from the event's date/title/venue/time (source events carry no id), so the same event in next week's file toggles the same pick instead of duplicating it. A pick is shared: either person toggling Interested off removes the record. The Friday run should keep `data/events-latest.json` pointing at the newest events file as the discovery fallback.

## Repo layout

| Path | Purpose |
| --- | --- |
| `index.html` | The board itself — one self-contained file (inline CSS/JS, no external fonts or scripts; the only external images are product photos from the saved, preflighted library — policy in `docs/DEVELOPMENT.md`) |
| `family.html` | Family page — shared grocery list, event Interested toggles and calendar; writes `data/family-list.json` / `data/family-events.json` via the GitHub Contents API with a per-phone fine-grained PAT kept in `localStorage` (no token in code, QR, or repo); read-only without one |
| `manifest.webmanifest` | Web app manifest (name, colors, icons) for Add to Home Screen |
| `icon.svg` | App icon (the "Tag H" mark; also shown in the page header) |
| `apple-touch-icon.png`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png` | PNG home-screen icons (iPhone needs a PNG touch icon), regenerated from `icon.svg` by the workspace `make_icons.py` whenever the mark changes — `sw.js` precaches them, so they must exist in the repo or the service worker never installs |
| `docs/brand/` | Logo masters and usage notes |
| `sw.js` | Service worker (cache `haulboard-v28`) — offline copy of the current board, network-first refresh; every precached file must exist in the repo |
| `.nojekyll` | Tells GitHub Pages to serve the files as-is (no Jekyll processing) |
| `README.md` | This file |
| `ROADMAP.md` | Planned development, in phases with acceptance criteria |
| `CHANGELOG.md` | What changed, per deployment |
| `docs/` | Architecture, weekly operations, and development guides |
| `data/` | The data behind the board, published weekly: price database as SQL dump + JSON, raw captures, price tables, dated coupon shortlists — see `data/README.md` |

**Roadmap in one line:** HaulBoard is growing from a grocery board into a **home shopping suite** — coupons engine, household essentials, apparel clearance, furniture and home deals, and clearance outlets, all on the same verified price tracking. Full plan: [ROADMAP.md](ROADMAP.md).

## Documentation

- [Architecture](docs/ARCHITECTURE.md) — how the pipeline and the page fit together
- [Operations](docs/OPERATIONS.md) — the Friday run, step by step, with the rules that keep it accurate
- [Development](docs/DEVELOPMENT.md) — working on the page locally, validation, privacy scan, and the publish flow
- [Tracks D/E/F pilot protocol](docs/tracks-d-e-f.md) — apparel clearance, furniture, and clearance-outlet pilots: sources, capture rules, graduation gate

## Privacy rules (non-negotiable)

This repo is public because free GitHub Pages requires it. Therefore:

- No personal names, home addresses, or phone numbers are ever published here — only "Stafford, TX 77477" and public store addresses already shown on the board. **One owner-approved exception (2026-12-20):** the family page's grocery list and event picks carry first names only ("Nayab" / "Ayaan" as added-by / picked-by) in `data/family-list.json` and `data/family-events.json`, because the shared list needs to say who added what. Nothing else personal goes in those files — groceries and events only
- Every push is preceded by a privacy scan for name / street / phone-number patterns; a hit stops the push (the family files' first-name fields above are the scanned-for exception, not a loophole)
- "My list" data never leaves the device it was created on. The family page's access token likewise never leaves the phone it was pasted into — it lives in that browser's `localStorage` and is sent only to `api.github.com`

## Status

Live since 2026-10-24. See [ROADMAP.md](ROADMAP.md) for what is next and [CHANGELOG.md](CHANGELOG.md) for deployment history.

## Frontend system

HaulBoard is a phone home-screen app built on the shared **Pocket App System** (`docs/frontend-system/`). Agents maintaining the page start at `docs/APP-PROFILE.md` (zones, views, how to add a view or deal, checks), and the latest UI review is `docs/UI-REVIEW-2026-12.md`. Claude Code loads the system automatically via `.claude/skills/pocket-app-ui/`.
