# HaulBoard data

The data behind the board, published with it every week. All files are plain text (UTF-8) so they can be browsed, diffed, and reused.

| File | What it is |
| --- | --- |
| `prices.sql` | Full SQL dump of the price database. Rebuild the database with `sqlite3 prices.db < prices.sql` |
| `prices.json` | The same database as JSON: `{ "stores": [...], "items": [...], "prices": [...] }` |
| `captures.jsonl` | Raw capture log — one JSON object per observed price, exactly as recorded from the flyer/ad, before canonicalisation |
| `tables.json` | Full cross-store price tables generated from the database |
| `tables_page.json` | The trimmed tables actually rendered in the board's Price tables section |
| `coupons-YYYY-MM-DD.json` | Dated coupon shortlists (added per research round) — couponer-identified deals with the posters' math preserved, tagged VERIFIED / UNVERIFIED |
| `coupon-outcomes.json` | Register-check log for shortlist deals (expected final price vs register total) + per-source reliability scores (Phase B2) |
| `essentials.json` | Track C taxonomy v2: essentials category tree (Paper goods / Laundry / Cleaning / Health & beauty), stock-up prices with the deal that set them, best tracked prices, and per-store clearance notes |
| `events-YYYY-MM-DD.json` | Dated family-events sweep (`{as_of, lookahead_days, events[]}`; each event: name, date, time, venue, address, cost, ages, drive_minutes, notes, source, verified) |
| `events-latest.json` | Pointer (`{file, as_of}`) to the newest dated events file; `family.html` discovery fallback — update on each Friday run |
| `family-list.json` | Shared family grocery list written by `family.html` (Contents API, one commit per save); schema documented in the file |
| `family-events.json` | Family event Interested picks written by `family.html` (Contents API, one commit per save); schema documented in the file |
| `e1001.json` | E1001 display feed: TickTick task titles/dates + Google Calendar event titles/dates only (no descriptions/locations/attendees), refreshed ~every 15 min by `.github/workflows/e1001-sync.yml` running `tools/update_e1001.py`; schema + setup in `docs/E1001-SYNC.md` |
| `family-sync-state.json` | Dedupe state for family-page → TickTick sync (ids already created as tasks) |
| `track-d-apparel.json` | Track D pilot (clothing & apparel clearance, in development since 2026-12-27): schema, pilot sources, graduation gate, empty `deals[]` until first capture round — see `docs/tracks-d-e-f.md` |
| `track-e-furniture.json` | Track E pilot (furniture & home goods, in development since 2026-12-27): schema incl. condition and delivery/assembly costs, pilot sources, watchlist classes, empty `deals[]` until first capture round |
| `track-f-clearance.json` | Track F pilot (bodegas, warehouses & clearance outlets, in development since 2026-12-27): schema incl. mandatory condition grade and food expiry, pilot sources, outlet map (empty until mapped), empty `deals[]` until first capture round |
| `coupons-latest.json` | Pointer (`{file, as_of}`) to newest dated coupons-deals file; display-v5 fallback discovery — update each Friday run |

## Why there is no `prices.db` file here

The live database is SQLite (binary). The publishing flow for this repo accepts validated text snapshots only, so the database is published as a SQL dump plus a JSON export instead — both rebuild the exact same database (2949 prices, 1532 canonical items, 29 stores as of 2027-01-01), and text diffs make weekly changes reviewable in git history.

## Schema (summary)

- **stores** — one row per store (name, city/area)
- **items** — canonical items (one entry per item regardless of brand; brand, pack size, weight are attributes), with category
- **prices** — observations: item, store, price, basis (per lb / each / pack), validity window, coupon note where relevant, source (flyer post / ad, with permalink recorded in the working files), and a verified flag

Expired prices are kept — they are the history the price-trend features (Roadmap Phase 4) are built from.

## Rules

- Every price traces to a source: a store's own flyer post/ad, or a labelled UNVERIFIED secondary source
- No personal data is stored in these files — no names, no home address, no phone numbers; locations are store addresses and "Stafford, TX 77477". Exceptions (owner-approved 2026-12-20): `family-list.json` / `family-events.json` carry the two family members' first names only as added-by / picked-by; `e1001.json` carries task/event titles and dates only for the E1001 display — world-readable, so sensitive detail belongs in descriptions, which the pipeline never reads
- Updated on the Friday run, in the same commit as the refreshed board whenever data changed
