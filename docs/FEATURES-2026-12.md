# HaulBoard — Feature Spec, December 2026 (owner order, Dec 1, 2026)

Builds on the Market Ledger app shell (UX-REDESIGN.md) and the Dec 1, 2026 shell
redesign. All hard constraints from UX-REDESIGN.md §1 still apply: single
self-contained `index.html`, no external fonts/scripts/trackers, Market Ledger
tokens only, privacy scan blocks, `sw.js` bump on any shell/structure change
(DEVELOPMENT.md holds the rule). Weekly runs keep editing only between paired
markers; the new generated sections below each get their own marker pair so the
Friday run can regenerate them.

## 1. Wishlist (My List view)

Owner's words: a wishlist inside My List. He adds **product types, never brands**
(e.g. "okra pickles", "hummus"). When a wishlist type is on sale or in a coupon
deal, HaulBoard alerts him and auto-adds the best deal to the week's shopping
list.

- **On-device wishlist:** card in the My List view. Storage key
  `haulboard-wishlist-v1`, JSON array of plain strings, same try/catch pattern
  as `haulboard-list-v1`. Add via text input, per-item Remove, duplicates not
  added twice (case-insensitive). A "Copy wishlist" button copies the terms so
  he can send them to Muse — that is the sync path to the Friday run.
- **On-page matching:** on render, each wishlist term is matched against every
  deal on the board (deal-row `data-item` strings + compare data). The cheapest
  match shows as "On sale this week: <item> — <store> — <price>" with an Add
  button that puts that exact deal string on My List.
- **Friday-run matching:** the run reads `~/workspace/grocery-deals/wishlist.json`
  (the synced copy Muse keeps from chat), matches each term against the week's
  DB rows and the coupon shortlist (substring match on canonical item names,
  either direction), and regenerates `SECTION: wishlist-hits` in My List: one
  row per term — best current deal with an Add button, or "No sale this week —
  still watching." Hits are also named in the Friday side-chat summary, and a
  hit's best deal is what "auto-add" means in practice: the row's Add button is
  one tap, and the summary calls it out so nothing is missed.
- Seeded Dec 1, 2026 with the owner's two examples: okra pickles, hummus.

## 2. Scan receipts / pantry / fridge → home inventory

Owner sends photos in chat: a receipt, the pantry, the fridge, other household
items. Muse reads the images and logs what the house has. Any photo of the
house counts, not just food (owner, Dec 1, 2026): bathroom shelf, cleaning
cupboard, laundry, garage.

- In-board button (owner follow-up, Dec 1, 2026): the At home card carries a
  "Take or pick a photo" button (`accept="image/*" capture="environment"`, so
  phones open the camera). Picked photos are thumbnailed on-device only
  (local storage `haulboard-scans-v1`, max 12 at 480px) as a waiting strip,
  with a Share button (Web Share with files where supported). The board
  uploads nothing — the owner sends the photos to Muse in chat (or via
  Share) and Muse parses them. The scan block is FIXED markup inside the
  `home-inventory` section: the generator re-emits it unchanged.
- Working DB: `~/workspace/grocery-deals/inventory.json` —
  `{"items":[{"name","qty","unit","place":"pantry|fridge|freezer|household","seen_on","source":"receipt|pantry photo|fridge photo|household photo"}], "spend":[{"date","store","total","kind":"food|household"}]}`.
  A receipt also logs store + total into `spend` (feeds §6 budgets).
- Board: `SECTION: home-inventory` in My List renders the current inventory
  (name, qty, place, last seen). Regenerated whenever a scan is processed and
  on the Friday run.
- Uses: recipe ideas from what's on hand; the suggested basket (§5) skips items
  already in stock; future integration with the home app (automatic pantry and
  menu updates) reads this same JSON — keep the schema stable.
- A static page cannot receive photos; the scan entry point is chat. The board
  card says exactly that.

## 3. Compare — sort and filter by type

Controls at the top of the Compare view (shell JS, no changes to the weekly
table data):

- Filter chips: All · Beef · Goat · Poultry · Lamb · Seafood · Leafy greens ·
  Fruit · Fresh produce · Canned produce. Classification is by item-name
  keywords at runtime (documented lists in the script): beef = beef/chuck/
  brisket/steak; poultry = chicken/turkey/drumstick/wing/tenders/leg quarters;
  seafood = fish/shrimp/prawn/rohu/hilsa/pomfret/salmon/tilapia/catfish/crab;
  leafy = spinach/methi/cilantro/coriander leaves/curry leaves/mint/kale/
  lettuce/amaranth; canned = name contains "canned" or "tin"; fruit = known
  fruit names; fresh produce = any other row in the Produce table.
- A chip filters rows in every Compare table (master included); a table left
  with no visible rows hides with its heading. A count line shows
  "Showing X of Y items".
- "Sort by best price" toggle reorders rows inside each table by the parsed
  Best price, cheapest first. Reset restores the filed order.

## 4. Coupons — couponer posts for every store mentioned

Owner's rule (Dec 1, 2026), supersedes the DG-only habit: Facebook couponers
post images of the week's coupon deals. The Friday run parses **those post
images** to build the week's coupon deals **for any store they mention** — not
just Dollar General — and posts the exact items and the exact coupons to clip,
each with its clip link (store search/gallery templates in DEVELOPMENT.md;
register new stores there when they first appear). Posters' deal math is
reproduced as posted, never recomputed (standing rule). The 14-field B1 rule
applies to every deal, whatever the store. Known groups are listed in the
RUNBOOK; the owner will send additional influencer pages — add them to the
RUNBOOK list when he does.

## 5. Route plan, store-wise basket, suggested basket

- My List already groups the list by store with subtotals (the store-wise
  basket). The planner now also orders the groups on a fixed geographic loop
  from Stafford 77477 (closest first): Hala Market → Walmart (Hwy 6) → Aldi →
  Kroger → H-E-B → Big Basket → Desi Brothers → Al Madina → Al Aqsa → World
  Food Warehouse → Papa Mart → Jerusalem → Zaina → Prime Bazaar → Meat
  Grinder. Unknown stores sort last. The plan summary shows
  "Route: A → B → C · N stops".
- `SECTION: suggested-basket` in My List: built by the Friday run (and after
  any scan) = wishlist hits + staples the inventory shows as low/out, minus
  anything already in stock at home, each at its best current price with an
  Add button.

## 6. Budgets (owner targets, Dec 1, 2026)

- **Food: $250/month or less. Household non-food: $100/month or less.**
- `SECTION: budget-status` in My List shows the month, both targets, and the
  logged spend from receipt scans (`inventory.json` → `spend`). With no scans,
  it says so plainly — never invent a spend figure.
- Planner guide line: food weekly guide ≈ $58 (=$250 ÷ 4.33). The plan summary
  shows the trip total against that guide.
- The Friday summary reports month-to-date logged food/household spend vs
  target once receipts exist.

## 7. Free Food — source links

Every distribution row in `SECTION: free-food-list` carries a
"Details on the org's page ↗" link to the organisation's own page (the
`source_url` captured with the observation). That link is how the owner reads
the exact details of the drive. No phone numbers on the public board — the
link replaces them. A row with no captured source URL ships without a link;
never invent one.

## 8. Events — filter, sort, and Do Not Miss top 5

- Controls at the top of the Events view (shell JS over the filed rows):
  filter chips All · Free · Weekend · This week · ≤15 min drive, and a sort
  toggle Date / Shortest drive. A count line shows "Showing X of Y events".
- `SECTION: events-top5` above the list: "Do not miss — top 5 for your family",
  generated by `events_top5.py` from that week's `data/events-<date>.json`.
  Scoring (family = 2 adults + a 4-year-old): VERIFIED +2 · Free +3 · Sat/Sun
  +2 · drive ≤12 min +2 (≤20 min +1) · explicit preschool/age-3–6 fit or a
  "best age fit" note +3 · ticketed at ~$25+/person −2 · starts 8 PM or
  later −1. Ties break by earlier date, then shorter drive. Each row shows
  name, venue, date/time, cost, drive, and the reasons it scored.
