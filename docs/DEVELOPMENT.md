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

## Coupons view format (FINAL redesign, 2026-12-01 — spec: workspace `COUPONS-REDESIGN-SPEC.md`)

The Coupons view has exactly five blocks: (1) a static **controls bar**
(filter / sort / group — shell markup + shell JS, never regenerated),
(2) `SECTION: recommended` (generated — the week's 1–3 picks, see
"Recommended this week" below), (3) `SECTION: clip-first` (generated,
collapsible since 2026-12-05), (4) `SECTION: deal-list`
(generated), (5) one static closing line. The retired sections
(`couponer-deals`, `clip-checklist`, `expiring-alerts`, `coupons-shortlist`,
`source-reliability`, `coupons-notes`) do not exist any more — do not
recreate them. `data/coupon-outcomes.json` stays in the repo as run
bookkeeping and is never rendered.

### Regeneration contract — one JSON, one list

The Friday run writes **one** file, `data/coupons-deals-<board-date>.json`,
and renders both generated sections from it. It supersedes
`data/couponer-deals-<date>.json` and the shortlist split inside
`data/coupons-<date>.json` as the page's source (the run may keep working
files; the page reads only this one). Shape:

```json
{ "week": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD", "board_date": "YYYY-MM-DD"},
  "store_tips": {"<Store>": ["…", "…"]},
  "deals": [ {…} ] }
```

Each deal: `id` (stable slug), `dedupe_key` (store + sorted normalized
item names, lowercased — the run merges duplicates on this key before
writing; the couponer's version wins and the dropped source is credited
in `also_posted_by`), `title` (basket name only, never a run-on item
sentence), `store`, `creator` (or `"Friday run"`), `creator_url` (null
for Friday run), `also_posted_by` (array), `items` (`{qty, name,
price_each, upc}` — null where the poster did not state a value; never
invent a price, quantity or total), `coupons` (`{id, label, type:
threshold|store|manufacturer|rebate, clip_before}` — `id` is the shared
`data-clip` tick id: the same coupon in several deals carries the same
id; gallery links are NOT stored, they are derived from the store via
the templates below), `shelf_total` (null when any item price is null),
`pay`, `get_back`, `get_back_label` (the reward's name — REQUIRED
whenever `get_back` is set), `net` (net after rewards; negative =
moneymaker; equals `pay` when there is no reward), `valid_from` /
`valid_to` (ISO dates — the old free-text `valid` string is abolished),
`scenario` (`{name, warning}` or null), `verified` (boolean), `rank`
(1–5 or null, set by the run), `conditions` (one line or null).
Owner rework (2026-12-05) added: `kind` (`"scenario"` for a multi-item
basket built on a store threshold coupon; absent for single-item deals —
scenario cards sort first inside every group and carry the Reference
line), `source_url` (the exact source post URL; the scenario card's
Reference line falls back to `creator_url` when absent), `transactions`
(optional array for deals that genuinely need more than one transaction:
`{label, items, coupons, shelf_total, pay, get_back, get_back_label,
net}` per transaction — the card renders one block per transaction
instead of the flat sections; never invent a split for a
single-transaction deal), and `pick` / `pick_reason` (1–3 and a one-line
reason — the Recommended picks, below). Extreme-couponing rework
(2026-12-05, spec §2.6) added: `activate` (array of `{app, label, url}`
— the scenario's "Activate before you go" rebate section, rendered
after the Reference line; Ibotta offers must be added before purchase),
`roll_in` / `roll_in_label` on a transaction (a reward earned by an
earlier transaction spent as payment in this one — its own math line;
a reward is never spent in the transaction that earns it), and
`get_back_suffix` (overrides the math block's default "— for a future
trip" wording, e.g. "— spend it in Transaction 2" inside a sequence).
Item-level substitutions (owner request, 2026-12-05; spec §2.7): a
scenario item may carry `subs` — an array of `{name, price_each, note,
delta}` swaps rendered as "↳ If out of stock: …" lines under the item in
the What-to-buy table (`price_each` / `delta` null when not applicable;
`delta` is the signed change to the deal's board total) — or `subs: []`
with `no_swap_reason` (one line, rendered muted as "No swap: …") when
the coupon names that exact item and no swap keeps the deal working. A
swap may be stated ONLY where the coupon/promo terms already in the
data support it: spend-threshold group members get the group note with
the threshold named; a named swap needs a grounded price from the
week's sources; derived figures are marked DERIVED in the note. Never
invent eligibility.
`store_tips`: max 3 one-line shopper instructions per store, sourced
from the standing notes; source commentary and run metadata never
appear on the board.

### The deal card

One deal = one collapsible card, collapsed by default. Collapsed, exactly
three lines: (1) store pill + deal name; (2) the money line — `Net $X`
large, then `· pay $Y` and `· $Z back in <RewardName>` for the parts the
deal has (the reward is always named, never a bare "get back");
(3) `Buy N items · Clip M coupons` + badges + chevron. Badges derive
only from the JSON fields, in this priority, max 3: `FREE` (net = 0),
`+$X moneymaker` (net < 0), `Ends <weekday>` (valid_to within 48h of the
board date), `Top deal` (rank set AND verified — an unverified deal
never carries it), `UNVERIFIED`. A deal whose `valid_to` is before the
board date gets the `ended` treatment (greyed) or is dropped by the run,
never shown as live — expiry is this badge, not a separate table
(`coupon_expiry.py` is retired for this view; `validate.py` checks the
cards' `data-valid-to` instead).

Scenario cards (`kind: "scenario"`) differ in three ways: a `Scenario`
tag on the header line; a **Reference line** at the top of the expanded
body ("Reference: source post ↗ · posted by <creator>", from
`source_url`, falling back to `creator_url`); and the clip list is
headed **"Coupons it calls for"** instead of "What to clip". A deal with
`transactions` renders one block per transaction (label, its own
What to buy / clip list / math) in place of steps 1–3 below.

Expanded, in fixed order:

1. **What to buy** — item table (`<table class="items">`; the `.items` /
   `.chip` / `.clip-line` styles live in the shell stylesheet now, not
   in a section `<style>` block): Qty ×, item name, price each, line
   total. Each item cell carries the exact app search query as a link,
   text `Search: <item> ↗`, built from the store's search template below
   (URL-encoded) — on the owner's phone these HTTPS links open the store
   app, so the cart can be built item by item. Penny-list rows show the
   item's UPC in the cell. A priced item carries its Add button (the
   existing `data-item` contract). An unpriced row shows "price not
   posted" in the Each cell — never a blank or a dash price. Last row:
   **Basket shelf total**, only when every item is priced.
2. **What to clip** — the deal's coupons in clip order (threshold/store
   first, then manufacturer, rebates last): a checkbox row (the coupon's
   shared `data-clip` id), the label exactly as posted, and a `Clip ↗`
   chip to the store's coupon gallery. A `scenario.warning`, when
   present, renders as a marigold note BEFORE the coupons. No coupons →
   one line: "No coupon — shelf deal."
3. **The math** — always four labelled lines in order: Shelf total /
   You pay at the register / You get back $X <RewardName> — for a future
   trip / Net after rewards. Lines with no value are omitted (You pay
   shows whenever the poster stated it). When any item price is missing
   the block is headed "Poster math". There is no single merged "final
   price" anywhere — rewards are future-trip money, never netted into a
   checkout price.
4. **Fine print** — one muted line: validity, "Posted by <creator> ↗"
   (plus "also posted by …" when merged), VERIFIED / UNVERIFIED, and
   the `conditions` text.

### Recommended this week (`SECTION: recommended`)

The week's picks: 1–3 deals chosen by the run under the picks rule
(biggest real register saving first; freebies/moneymakers rank high;
must be valid this week and runnable on the owner's accounts — DG picks
are $10-off-$40 builds only; no rewards-only payoff unless the
out-of-pocket is also near-zero). Marked in the JSON with `pick`
(1–3) + `pick_reason`; rendered as full cards in this strip with a
"Deal of the week" badge and the reason under the title, and badged
again on the same deals in the main list (the badge takes the first
badge slot). Every week's picks are appended to
`data/coupons-picks-log.json` (board date, deal ids, titles, reasons)
so future runs pick fresh ones.

### Clip first (`SECTION: clip-first`)

**Collapsible** (owner, 2026-12-05): a header toggle shows the coupon
count ("Clip first — N coupons · M apps"); the body starts collapsed
and the open/closed choice persists on-device in the
`haulboard-coupons-ui-v1` state (`clipOpen`). Generated from the coupons of **all** deals in the list, deduped by
coupon `id` (a shared coupon appears once, with a "Used in N deals
below" note). Grouped by store app (header = "<Store> app" + `Open in
app ↗` gallery link); within a store, `clip_before: true` coupons come
first under "Clip before you go", the rest under "Clip anytime before
checkout". Checkbox state is the existing on-device `hb-clip-v1`
mechanism and is **shared with the deal cards** — one coupon, one tick,
everywhere (the core clip script syncs every input carrying the id).
A store group collapses to "<Store> — all clipped ✓" when fully ticked;
the block collapses to "All clipped ✓" when every coupon is ticked.
Filtering the deal list never changes Clip first.

### Controls bar (static shell)

Store filter chips (All + the stores present, built by JS from the
rendered cards), a full-width creator `<select>` (All creators + each
creator + Friday run), a sort segmented control (`Best net` default /
`Ends soon` / `Pay least` — applied within groups), a group segmented
control (`By store` default / `By creator`), and a `Freebies` toggle
(net ≤ $0.50). Above the list, a live count line ("N deals · M stores ·
K free or moneymaker") and a "No deals match — Clear filters" line.
Groups are collapsible (first group open by default; by store, groups
order by their cheapest net deal; by creator, by deal count). Filter /
sort / group / freebies persist on-device under `haulboard-coupons-ui-v1`;
collapse state does not persist.

Deal sources are the couponer pages and groups listed in the workspace
RUNBOOK, read from their **image posts only — never parse deals from
videos/reels** (owner rule, 2026-12-01); a video is a lead at most.
Store-wide poster tips go in `store_tips`, once per store group, not on
every deal.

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

Friday content is generated by the automated run (see OPERATIONS.md) from that week's captured data and the regenerated category tables. The run swaps content **only between the paired markers** — it does not rebuild the page from a template — so structural changes (new views, features) are made in `index.html` and the docs first (in a development change, never mid-run) and then simply persist through the weekly swaps. Before the push, the run sets both header dates from one value (`set_board_date.py`), renders the Coupons sections from `data/coupons-deals-<date>.json` (expiry is derived from each deal's `valid_to` at render time — `coupon_expiry.py` is retired), and gates the push on `validate.py`.

Page structure (app-style since 2026-10-26, spec: `docs/UX-REDESIGN.md`): eight views — This Week, Stores (with per-store detail sub-views and the watchlist group), Compare, Coupons, Free Food, Events (added 2026-11-04: family events within ~30 min of Stafford, rolling 21-day lookahead, rows between `SECTION: events-list` markers, structured data in `data/events-<date>.json`; rules in the workspace RUNBOOK's standing push rules), Essentials (added 2026-11-07: Track C — stock-up table between `SECTION: essentials-stockup` markers and the clearance tracker between `SECTION: clearance-tracker` markers, data in `data/essentials.json`; the Coupons view also carries two generated blocks, `SECTION: clip-first` and `SECTION: deal-list`, both rendered on the Friday push from the single source `data/coupons-deals-<date>.json` — see "Coupons view format" above), My List — one visible at a time via the hash router and tab bar. Weekly data is swapped only between the paired HTML comment markers (`VIEW` / `SECTION` / `STORE` / `DATA`, alone on their own line; full registry in the spec §8.2); the shell inside `SHELL` markers (header, tab bar, core scripts, styles) is frozen for weekly runs. Deal rows carry one priced item each with an Add button (`data-item` = `"<Item> — <Store> — <Price>"`); the My List storage contract (`haulboard-list-v1`) and theme contract (`hb-theme`, `#themeToggle`) must not change, so saved lists and theme choices survive every rebuild. Bump the `sw.js` cache version whenever the shell or the page structure changes (the rule's single home is under "Working on the page" above).

## Coupon tracking + Essentials sections (2026-11-07; Coupons part superseded 2026-12-01)

- Coupon tracking (Track B2) is run bookkeeping only since the FINAL Coupons redesign (2026-12-01): register outcomes are still logged to `data/coupon-outcomes.json` (deal, store, source, expected_final, register_total, matched, date) for the run's own reporting, and the Friday summary still carries the expiring-digital line — but neither the outcomes nor an expiring table is rendered on the board. Expiry on the board is the per-card `Ends <weekday>` badge derived from `valid_to` (see "Coupons view format"). The old `SECTION: expiring-alerts` and `SECTION: source-reliability` are retired; do not recreate them.
- Essentials view (`#essentials`, element `view-essentials`): `SECTION: essentials-stockup` and `SECTION: clearance-tracker`, both generated from `data/essentials.json` (taxonomy v2). A stock-up price exists only where a sourced deal price set it (`threshold_basis` names the deal and date); items without one render "Baseline building". Clearance rows state VERIFIED/UNVERIFIED and their source; a store with no captured note says "not checked" in words.
