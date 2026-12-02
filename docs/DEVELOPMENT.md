# HaulBoard Development

## Working on the page

`index.html` is the whole product: one self-contained HTML file with inline CSS and JS. There is no build step, no framework, and no dependency to install — edit the file, open it in a browser, and what you see is exactly what ships.

House style ("Market Ledger"):

- Colors: deep green `#14532d` / green `#166534`, warm cream `#f6f3ec`, marigold `#d97706`
- Headings in Georgia serif; body in the system sans stack
- Mobile-first, single column under 760px, app-style views with a tab bar (fixed bottom bar on mobile, top pill bar at 761px+), 44px+ tap targets
- No external fonts, scripts, or trackers — ever. New assets must live in this repo and be referenced relatively. The single exception is product photos, under the policy below

The PWA files are deliberately tiny and boring:

- `manifest.webmanifest` — name, short name, colors, `display: standalone`, icon entries
- `icon.svg` — the app icon (also used as the Apple touch icon)
- `sw.js` — network-first for navigations (fresh board wins), cache-first for the icon/manifest, cache name versioned (`haulboard-v<major>`); bump the version when the shell **or the page structure** changes so phones drop the old cache. **This sentence is the single home of the cache-bump rule** — the runbook and the checklist below point here instead of restating it
- `.nojekyll` — empty file; without it GitHub Pages runs Jekyll over the repo for no benefit

## Product photos (policy as practised since 2026-11-03)

The board hotlinks product photos on coupon deal rows. The rules, exactly as practised:

- **Library first.** A photo may be used only if it is in the saved library — `product-images.json` + the `product-images/` folder in the workspace (`~/workspace/grocery-deals/`). Check the library before any search; never hotlink a URL that is not in it.
- **Preflighted.** Every URL used in a run is verified in that run before publishing: HTTP 200 and an image content-type, fetched with a cross-origin referer.
- **Self-removing.** Photo `<img>` tags carry an `onerror` handler that removes the image, so a link that dies later takes itself off the board instead of showing a broken-image box.
- **Saved when new.** A newly verified image is saved into the library (file + JSON entry) in the same run, so it is reusable forever.
- Nothing else external: no other hotlinked images, and no external fonts, scripts, or trackers, ever.

## Validation checklist (before every push)

Most of this checklist is enforced mechanically by `validate.py` in the workspace root (`~/workspace/grocery-deals/validate.py` — marker-pair integrity, tag balance, header dates vs push date, privacy scan, Add-button/`data-item` format, `HB_PLAN` parses, coupon-expiry treatment applied, page < 1 MB). **Run it before every push; a failure blocks the push.** The list below remains the human-readable contract it implements:

1. HTML parses with no unclosed tags; doctype first, `</html>` last
2. Hash-router compatibility (replaces the old section-id rule): every legacy hash (`#top-picks`, `#al-aqsa`, `#wfw`, `#more-stores`, `#big-retailers`, `#watchlist`, `#price-compare`, `#coupons`, `#free-food`, `#my-list`), the `#compare` and `#stores` aliases, and all 15 store slugs route to the right view or store detail per `docs/UX-REDESIGN.md` §3.3; an unknown hash opens This Week. The Events view (added 2026-11-04) routes at `#events` to element id `view-events`. The Essentials view (added 2026-11-07) routes at `#essentials` to element id `view-essentials`. The retained DOM ids — `top-picks`, `more-stores`, `big-retailers`, `watchlist`, `price-compare`, `coupons`, `free-food`, `view-events`, `view-essentials`, `my-list`, plus the functional ids `themeToggle`, `list`, `clear` — each appear exactly once. The legacy store section ids `al-aqsa` and `wfw` are hash routes only, not element ids
3. No external URLs in the page except intentional links: repo/docs links, product photos (see the Nov 3 changelog entry), and the Coupons view's store-app search and coupon-gallery links (registered below)
4. **Privacy scan (blocking):** search the full publish set for the owner's personal name, home street patterns, and phone-number patterns. A hit stops the push — no exceptions. Only "Stafford, TX 77477" and public store addresses may appear
5. File sizes sane: `index.html` should stay well under 1 MB
6. Service worker cache version bumped if the shell or the page structure changed (rule stated once, under "Working on the page" above)

## Coupons view format (standing, owner order 2026-11-05)

Every "Best per store" row in the Coupons view is built the same way:

- Row title is the basket/deal name only — never the run-on item sentence.
- Under the deal meta, an item table (`<table class="items">`, styles in a `<style>` block at the top of `SECTION: clip-checklist`): one row per item — Qty ×, item name, shelf price each where known. Each item cell also carries the exact app search query as a link, text `Search: <item> ↗`, built from the store's search template below (URL-encoded query). On the owner's phone these HTTPS links open the store app, so the basket cart can be built item by item. Penny-list rows show the item's UPC in the cell.
- Under the table, the deal's coupons as chips (`<a class="chip">`) in a `.clip-line` labelled "Clip in the <store> app:", each chip linking to the store's coupon gallery below.
- Each `SECTION: clip-checklist` row is wrapped in `.clip-item` and followed by an "Open in <store> app ↗" link to the same gallery (the combined CVS/Walgreens row carries both links).
- Photo strips, prices, poster math, and the Add button's `data-item` string are unchanged by this layout.
- Expiry treatment (2026-11-17): after the shortlist is built, the run applies `coupon_expiry.py` — any row (Top 5 or Best per store) whose structured `valid_to` in the week's `data/coupons-<date>.json` is before the board date gets the `ended` class (greyed) and an "Ended <date>" tag. Rows still swap out fully on the next Friday run; `validate.py` fails the push if an expired row lacks the treatment.

### Couponer deals section (`SECTION: couponer-deals`, 2026-12-01)

- Leads the Coupons view: the marker pair sits immediately after the view title, before `SECTION: clip-checklist`. One card, "From the couponers this week", with deals grouped by store under `group-title` subheads (CVS, Dollar General, Target, Walgreens, then any other store a couponer posts).
- Rebuilt on every Friday run from that week's structured file `data/couponer-deals-<date>.json` (fields: store, source, source_url, deal, items with qty/name/price_each, coupons, pay, get_back, net, valid; `null` where the poster did not state a value — never invent a price, quantity or final total).
- Each deal uses the same card format as above: deal title only, a meta line naming the couponer with a link to their Facebook page or group, the item table with `Search:` links, coupon chips in a `.clip-line`, and a math line carrying only the parts the poster stated (Pay / Get back / Net). Poster math verbatim.
- Sources are the couponer pages and groups listed in the workspace RUNBOOK, read from their **image posts only — never parse deals from videos/reels** (owner rule, 2026-12-01); a video is a lead at most. Store-wide poster tips (e.g. DG stacking warnings) go once under the store subhead, not on every deal.

Store link templates (`{q}` = URL-encoded query):

| Store | Item search | Coupon gallery |
| --- | --- | --- |
| Dollar General | `https://www.dollargeneral.com/product-search?q={q}&productSearchedMode=manual` (verified live 2026-11-05) | `https://coupons.dollargeneral.com/coupons/` |
| Walmart | `https://www.walmart.com/search?q={q}` | item search (Walmart Cash offers live on the product) |
| Target | `https://www.target.com/s?searchTerm={q}` (verified live 2026-11-05) | `https://www.target.com/circle/offers` |
| Kroger | `https://www.kroger.com/search?query={q}` (verified live 2026-11-05) | `https://www.kroger.com/savings/coupons` |
| H-E-B | `https://www.heb.com/search/?q={q}` | `https://www.heb.com/coupons` |
| CVS | `https://www.cvs.com/search?searchTerm={q}` | `https://www.cvs.com/coupons` |
| Walgreens | `https://www.walgreens.com/search/results.jsp?Ntt={q}` | `https://www.walgreens.com/offers/offers.jsp` |

## Publishing

Publishing is a snapshot push via the GitHub connector (the repo was created by the owner; the connector cannot create repos — its `create_repository` returns 403 for this integration):

1. Confirm the repo's current head matches the last recorded sync entry (the local sync record lives outside this repo, next to the source folder, and lists each confirmed commit SHA with the exact paths submitted)
2. Write a NUL-delimited manifest of the repo-relative paths to publish, stored **outside** the source folder
3. Push with the connector's `push-files` (validated UTF-8 snapshot, single commit, message `HaulBoard: <date or change summary>`)
4. On confirmed success, append the new commit SHA + paths to the sync record (atomic replace). On failure or an uncertain result, do **not** advance the record — reconcile the repo state first; a push that "failed" may have landed
5. Read back the pushed files (`get_file_contents`) and check the commit list
6. Verify the live site at https://ayaan40000.github.io/haulboard/ after the Pages deploy finishes (usually a minute or two) — a successful push is not proof the site updated

GitHub Pages itself is enabled once, by the owner, in repo **Settings → Pages → Deploy from a branch → main / (root)**. There is no connector tool for that toggle.

Note: each connector push may surface an approval card to the owner. If a Friday push sits waiting on approval, the run reports it as not published rather than claiming success.

## Weekly content generation

Friday content is generated by the automated run (see OPERATIONS.md) from that week's captured data and the regenerated category tables. The run swaps content **only between the paired markers** — it does not rebuild the page from a template — so structural changes (new views, features) are made in `index.html` and the docs first (in a development change, never mid-run) and then simply persist through the weekly swaps. Before the push, the run sets both header dates from one value (`set_board_date.py`), applies the coupon-expiry treatment (`coupon_expiry.py`), and gates the push on `validate.py`.

Page structure (app-style since 2026-10-26, spec: `docs/UX-REDESIGN.md`): eight views — This Week, Stores (with per-store detail sub-views and the watchlist group), Compare, Coupons, Free Food, Events (added 2026-11-04: family events within ~30 min of Stafford, rolling 21-day lookahead, rows between `SECTION: events-list` markers, structured data in `data/events-<date>.json`; rules in the workspace RUNBOOK's standing push rules), Essentials (added 2026-11-07: Track C — stock-up table between `SECTION: essentials-stockup` markers and the clearance tracker between `SECTION: clearance-tracker` markers, data in `data/essentials.json`; the Coupons view also carries two generated blocks, `SECTION: expiring-alerts` from the current `data/coupons-<date>.json` validity dates and `SECTION: source-reliability` from `data/coupon-outcomes.json`, both rebuilt on the Friday push), My List — one visible at a time via the hash router and tab bar. Weekly data is swapped only between the paired HTML comment markers (`VIEW` / `SECTION` / `STORE` / `DATA`, alone on their own line; full registry in the spec §8.2); the shell inside `SHELL` markers (header, tab bar, core scripts, styles) is frozen for weekly runs. Deal rows carry one priced item each with an Add button (`data-item` = `"<Item> — <Store> — <Price>"`); the My List storage contract (`haulboard-list-v1`) and theme contract (`hb-theme`, `#themeToggle`) must not change, so saved lists and theme choices survive every rebuild. Bump the `sw.js` cache version whenever the shell or the page structure changes (the rule's single home is under "Working on the page" above).

## Coupon tracking + Essentials sections (2026-11-07)

- `SECTION: expiring-alerts` (Coupons view, after the clip checklist): generated on each Friday push from the current shortlist JSON — every deal whose `valid_to` falls within 48 hours of the push date, with its end date. Never hand-written.
- `SECTION: source-reliability` (Coupons view, before the standing notes): generated from `data/coupon-outcomes.json` — deals published (current round), register checks, matches, and score = matched / checks per source. A source with no checks shows a dash, never a zero score.
- Essentials view (`#essentials`, element `view-essentials`): `SECTION: essentials-stockup` and `SECTION: clearance-tracker`, both generated from `data/essentials.json` (taxonomy v2). A stock-up price exists only where a sourced deal price set it (`threshold_basis` names the deal and date); items without one render "Baseline building". Clearance rows state VERIFIED/UNVERIFIED and their source; a store with no captured note says "not checked" in words.
