# Coupons view — FINAL redesign spec

Written Dec 1, 2026 by the consulting extreme-couponer review. This is the
decisive structure — one spec, no variants. It replaces the current
seven-block Coupons view (couponer cards + clip checklist + expiring table +
Top 5 + Best per store + source reliability + standing notes) with one deal
list, one derived clip list, and controls. A builder implements this as
written; open questions are settled here, not left to the build.

Design constraints carried over: phone-first, 44px minimum tap targets,
Market Ledger theme only (cream / deep green / marigold, Georgia display +
system-ui body), no new colors or fonts, plain language, on-device tick
persistence stays, Add buttons keep the existing `data-item` contract
(`"<Item> — <Store> — <Price>"`) and the `haulboard-list-v1` storage key.

---

## 1. Final block order — what stays, merges, dies

The Coupons view contains exactly five blocks, in this order (owner
rework, Dec 5, 2026 — the Saturday-morning flow: see the picks, chart a
plan, clip, go):

1. **Controls bar** (static shell, not regenerated) — filter, sort, group.
   §3.
2. **Recommended this week** (`SECTION: recommended`, generated) — the
   week's 1–3 picks as full cards (§2.5). This is the start of the
   Saturday flow: top picks first.
3. **Clip first** (`SECTION: clip-first`, generated) — the clip checklist,
   now *derived from the deals on the page* (§2.3). It is no longer a
   hand-written summary.
4. **The deal list** (`SECTION: deal-list`, generated) — every deal of the
   week, once, grouped and collapsible. §2.
5. **Nothing else.** The view ends with the last deal group and one closing
   line: "Deals as posted by the couponers and the Friday run — poster math
   is the poster's, not recomputed." (smallprint, static).

Fate of the seven current blocks:

| Current block | Fate |
| --- | --- |
| From the couponers this week (35 cards) | **Merges** into the deal list — it is the main source of deals, not a separate section. |
| Clip this week checklist (8 hand-written items) | **Survives, rebuilt**: becomes Clip first, generated from the coupons of the deals in the list (§2.3). The hand-written items die. |
| Expiring within 48 hours (table) | **Dies as a block.** Expiry becomes a badge on the card ("Ends Sat") plus the "Ending soon" sort. No duplicate table. |
| Top 5 shortlist | **Dies as a block.** "Top" becomes a badge on the card (`rank` field, §5). The five rows were duplicates of cards below them. |
| Best per store (~20 cards) | **Merges** into the deal list. Grouping by store *is* the per-store view; a second per-store block is the duplication the owner is complaining about. |
| Source reliability (table) | **Dies from the page.** It is run bookkeeping (0 checks, all scores "–") — nothing a shopper can act on. The underlying `data/coupon-outcomes.json` stays in the repo for the Friday run's own reporting; it is simply never rendered. |
| Standing notes (11 store notes) | **Mostly dies.** The few notes that change what a shopper *does* (DG threshold/stacking rules, "Aldi has no coupons", rewards-are-future-money) become per-store tips (§2.4), shown once inside that store's group header, max 3 one-liners per store. Everything else moves to the workspace RUNBOOK, off the board. |

**One deal appears once.** Couponer posts and the run's own shortlist are
merged into a single deals array before rendering, deduped by `dedupe_key`
(§5). When two sources post the same basket, the couponer's version wins
(it carries the item table and poster math) and the other source is named
in the card's credit line ("also posted by …").

Marker changes (same change, together): delete `SECTION: clip-checklist`,
`SECTION: expiring-alerts`, `SECTION: coupons-shortlist`,
`SECTION: source-reliability`, `SECTION: coupons-notes`; rename
`SECTION: couponer-deals` → `SECTION: deal-list`; add `SECTION: clip-first`.
`validate.py`, `docs/DEVELOPMENT.md` (Coupons view format + marker registry)
and `docs/UX-REDESIGN.md` §8.2 are updated in the same push, and the
`sw.js` cache bumps (structure changed).

---

## 2. The deal card

Cards are `<details>`-free custom collapsibles (button header + region),
matching the board's existing JS patterns. **All cards start collapsed.**
One card = one deal = one basket at one store.

### 2.1 Collapsed card — the glanceable in-store line

Exactly three lines, in this order, nothing else:

- **Line 1:** store pill (existing store chip style) + deal name. The name
  wraps to at most 2 lines — never a mid-sentence ellipsis cut.
- **Line 2 (the money line):** `Net $10.46` in the large tabular style,
  then `· pay $20.46` `· $10 back in ExtraBucks` — only the parts the deal
  has. The reward is always *named* (ExtraBucks, Walgreens Cash, Register
  Rewards, Target Circle), never a bare "get back".
- **Line 3 (the action line):** `Buy 4 items · Clip 3 coupons` + any badges
  + the expand chevron. Badges, in this priority order, max 3 shown:
  `FREE` (net = $0), `+$X moneymaker` (net < $0), `Ends <weekday>` (ends
  within 48h of board date, marigold), `Top deal` (rank field set),
  `UNVERIFIED` (muted outline — never on a Top deal).

The whole header is the tap target (min-height 56px). Tapping expands in
place; the chevron rotates. No page jump, no reload.

**Collapse controls are tab-sized (owner, Dec 5, 2026):** every collapse
chevron in the Coupons view renders as a visible tab chip — at least
48×48px hit area, 22px glyph, bordered pill on a filled surface — never a
bare small glyph. The Clip first toggle is a full tab: filled surface,
border with a 3px accent bottom edge, min-height 60px, near-full-width,
with a text action label next to the count ("Show coupons" / "Hide
coupons", swapped by `aria-expanded`). Group headers are min-height
56px. The persisted open/closed behaviour (`haulboard-coupons-ui-v1`,
`clipOpen`) is unchanged.

### 2.2 Expanded card — fixed order

0. **Scenario lead-in** (scenario cards only, §5 `kind`): a **Reference
   line** — "Reference: source post ↗ · posted by <creator>", linking the
   deal's `source_url` (the exact post), falling back to the creator's
   page (`creator_url`) when no post URL was captured. The scenario card
   also carries a `Scenario` tag on its collapsed header line. Its clip
   list (step 2) is headed **"Coupons it calls for"**, not "What to clip".
   A deal with `transactions` (§5) replaces steps 1–3 with one block per
   transaction — **Transaction 1 / Transaction 2** — each with its own
   What to buy table, its own "Coupons it calls for" clip list, and its
   own math lines; the scenario warning, when present, renders once,
   above the first transaction. Splits are recorded only where the
   source deal genuinely requires separate transactions (e.g. two store
   threshold coupons that cannot stack) — never invented for
   single-transaction deals.
1. **What to buy** — the item table (existing `.items` styles): one row per
   item — `Qty ×`, item name, price each, line total (qty × each) where the
   price is known. Each item name carries its `Search: <item> ↗` link
   (store search template from DEVELOPMENT.md) and, where the item has a
   known price, its Add button (existing contract). A row with no posted
   price shows "price not posted" in the Each cell — the cell is never
   silently blank. Last row: **Basket shelf total** (only when every item
   is priced; otherwise this row is omitted and the math block is labelled
   poster math, §2.2.3).
2. **What to clip** — the coupon list, in clip order (§6.2): threshold /
   store coupons first, then manufacturer coupons, then rebates last. Each
   row is: a checkbox (44px row, same `data-clip` id as Clip first — §2.3),
   the coupon label exactly as posted ("$5 off 2 Colgate"), and a
   `Clip ↗` chip linking to the store's coupon gallery (DEVELOPMENT.md
   templates). A deal with no coupons shows one line: "No coupon — shelf
   deal." A scenario warning (§5 `scenario.warning`), when present, renders
   as a marigold note row at the top of this block — before the coupons,
   because it changes how the basket must be rung up.
3. **The math** — always four lines, always in this order, always labelled:
   - `Shelf total $30.46`
   - `You pay at the register $20.46`
   - `You get back $10.00 ExtraBucks — for a future trip`
   - `Net after rewards $10.46`
   Lines with no value are omitted except "You pay", which is always shown
   when the poster stated it. When the figures are the poster's and at
   least one item price is missing, the block is headed `Poster math:`.
   There is no single "final price" anywhere on the card — see §6.1.
4. **Fine print** — one muted line: validity (`Nov 29 – Dec 5`), credit
   ("Posted by Torok Coupon Hunter ↗", linking the creator's page; plus
   "also posted by …" when merged), VERIFIED / UNVERIFIED, and the deal's
   `conditions` text if any (e.g. "limit 1", "Saturday only").

### 2.3 Clip first — the checklist, derived

- **Collapsible** (owner, Dec 5, 2026): the block is headed by a toggle
  button showing the coupon count ("Clip first — N coupons · M apps").
  The toggle is the tab-sized control specified in §2.1 (filled tab,
  "Show coupons" / "Hide coupons" action label, 48px chevron chip).
  Default: **collapsed** — the checklist no longer eats the top of the
  view. The open/closed choice persists on-device in the
  `haulboard-coupons-ui-v1` state (`clipOpen`), the same store as the
  filter/sort/group selections. The per-store auto-collapse when fully
  ticked (below) is unchanged and works inside the expanded body.
- Built at generation time from the coupons of **all deals in the list**,
  deduped by coupon `id` (§5). A coupon used by three deals appears once,
  with a muted note "used in 3 deals below".
- Grouped by store app (group header = "Dollar General app" + an
  `Open in app ↗` link to that store's gallery). Within a store, coupons
  with `clip_before: true` (threshold and store coupons that must be
  loaded before the trip — §6.2) come first under a "Clip before you go"
  sub-line; the rest follow under "Clip anytime before checkout".
- Each row is a 44px checkbox row, label = coupon label + store. Ticks
  persist on-device under the existing clip persistence (same
  `data-clip` mechanism as today). **The checkbox state is shared with the
  deal cards**: ticking a coupon in Clip first ticks it inside every deal
  that uses it, and vice versa. One coupon, one tick, everywhere.
- A store group collapses once all its coupons are ticked, showing
  "Dollar General — all clipped ✓" as a single line. When every coupon on
  the page is ticked, the whole block collapses to "All clipped ✓".
- If a deal filter (§3) hides deals, Clip first does **not** change — you
  clip for the whole week at home, then filter in the store.

### 2.4 Store tips (the surviving notes)

Inside each store group header in the deal list, under the store name: up
to 3 one-line tips from the JSON `store_tips` (§5), muted, no card, no
table. Example for Dollar General: "One store coupon per transaction —
Saturday stacks need separate baskets." / "Shop Saturday baskets before
~3 PM — next week's prices can break the threshold." Tips are shopper
instructions only; commentary about sources or the run never appears here.

### 2.5 Recommended this week — the picks

At the top of the view (§1 block 2), 1–3 deals chosen by the run, each
rendered as its **full card** (the same card markup as the list — one
deal, rendered from the same JSON entry, not a separate deal record)
with two additions: a visible **Deal of the week** badge (first badge
slot, also shown on the deal's card in the main list) and the
`pick_reason` line under the title.

**Picks rule (standing, from Dec 5, 2026):** every weekly Coupons
rebuild selects 1–3 deals of the week and marks them (`pick` +
`pick_reason`). Criteria, in order: biggest **real** saving (basket
value vs what is paid at the register); freebies and moneymakers rank
high; the deal must still be valid this week; it must be runnable on
the owner's accounts — DG picks are $10-off-$40 builds only (never
$10/$30 or $5/$25-only), and no deal whose payoff is only rewards for a
future trip unless its out-of-pocket is also near-zero. One strong pick
beats three weak ones. The run appends each week's picks to
`data/coupons-picks-log.json` (board date, deal ids, titles, reasons)
so the next run picks fresh ones and can see what was picked before.

**Rebate stacking:** where a source post stacks a rebate app (Ibotta,
Checkout 51, Fetch, Shopkick) on a scenario, the rebate is the deal's
`get_back` with the app as `get_back_label` — it renders as its own
math line ("You get back $X Ibotta — for a future trip") and the
headline net includes it, labelled. A rebate deal whose offers cannot
be verified as still live ships UNVERIFIED or not at all — never as a
verified pick.

### 2.6 Transaction sequences, reward rolling, Activate before you go (owner rules, Dec 5, 2026)

Three standing rules from the owner's extreme-couponing standard:

**(a) Walgreens/CVS scenarios are transaction sequences.** A scenario
at CVS or Walgreens is built as the sequence the source actually runs:
Transaction 1 earns a reward (ExtraBucks / Walgreens Cash / Register
Rewards); Transaction 2 spends that reward as payment (`roll_in` +
`roll_in_label` on the transaction, rendered as its own math line) and
earns the next one; and so on. A reward is only ever spent in a LATER
transaction than the one that earns it, and every spend threshold is
met by that transaction's pre-coupon subtotal per the source's own
math. Sources are the creators' graphics AND their video transcripts,
post titles and captions — the roll sequences live in the videos.
Where a creator's sequence differs from a standalone promo for the
same items, the sequence wins and replaces it. Where no source posts
a sequence, the deal stays one transaction — a roll is never invented.
Deal-level figures for a sequence: `pay` = total out-of-pocket across
all transactions; `get_back` = what is still in hand at the end
(leftover rewards, or after-the-run rebates per §2.5); `net` = `pay` −
`get_back`. A transaction's `get_back_suffix` overrides the default
"— for a future trip" wording when the reward is spent inside the
sequence ("— spend it in Transaction 2") or arrives as a rebate
("— back on Ibotta after the trip"). Rebate cash that a sequence
spends in a later transaction appears in that transaction's math as
its own `roll_in` line; rebates that only arrive after the whole run
count in the final net, labelled.

**(b) Every scenario carries an "Activate before you go" section**
(the deal's `activate` array: `{app, label, url}`), rendered at the
top of the expanded body, after the Reference line. It lists the
rebate-app offers that stack with the scenario — Ibotta first, then
Fetch / Checkout 51 / Shopkick. Ibotta offers must be added BEFORE
the purchase; they cannot be added after, and the section says so on
the card. Where the creator's post shares an Ibotta offer link, that
exact link goes in `url`; where no link exists, the offer is named
without a link (a search URL is used only when it can be grounded).
A scenario whose sources name no stacking rebate still carries the
section with a checked-none entry, so the owner knows the apps were
checked for that basket.

**(c) Verification standard.** Every coupon in a sequence is one the
source names (digital / paper / manufacturer / store) with its value
and any limit the source states; every reward amount comes from the
source or the store's published promo terms in the post. Anything
derived rather than read is marked DERIVED in the card's fine print;
anything that could not be verified is marked UNVERIFIED on the card.
A guessed sequence is never presented as confirmed.

---

## 3. Controls — filter, sort, group

One controls bar directly under the view title. **Not sticky** (owner
change, Dec 4, 2026): the bar scrolls away with the page — pinned filters
ate most of the phone viewport and left the deals almost no room. Three
rows, all 44px targets:

- **Row 1 — store filter chips** (single-select): `All` + one chip per
  store that has deals this week, generated from the data (this week:
  All, CVS, Dollar General, H-E-B, Kroger, Target, Walgreens, Walmart).
  Default: All.
- **Row 2 — creator filter**: a full-width styled `<select>`: `All
  creators` + each creator name from the data + `Friday run` for
  run-sourced deals. (A select, not chips — six-plus creators overflow a
  chip row.) Default: All creators.
- **Row 3 — sort + group + freebies:**
  - Sort segmented control: `Best net` (default) · `Ends soon` · `Pay
    least`. Sort applies *within* each group.
  - Group segmented control: `By store` (default) · `By creator`.
  - `Freebies` toggle chip: shows only deals with net ≤ $0.50.

Above the list, a count line that updates with the controls:
"23 deals · 4 stores · 6 free or moneymaker". When a filter combination
matches nothing: one line, "No deals match — clear filters", with a
44px Clear button.

**Scenario-first ordering** (owner, Dec 5, 2026): inside every group,
scenario cards (`kind: "scenario"`) come **first**, then single-item
deals; the selected sort applies within each of the two classes. The
scenarios are the plan-able baskets — they lead, the one-off items
follow.

**Grouping and collapse:** groups render in a fixed order — by store:
groups ordered by their cheapest net deal, best first; by creator:
creators ordered by deal count, most first. Group headers are collapsible
(store/creator name + deal count + cheapest net, 44px+ tap target). The
first group starts open, the rest closed; card state is independent of
group state. Filter/sort/group/freebies selections persist on-device
(localStorage key `haulboard-coupons-ui-v1`); collapse state does not
persist (each visit starts from the default above).

**Default view on open:** All stores, All creators, grouped by store,
sorted by Best net, freebies off, first group open, all cards collapsed,
Clip first expanded (unless already all-ticked, §2.3). A returning user
gets their persisted filter/sort/group back.

---

## 4. The in-store workflow this design supports

1. **At home (or in the parking lot):** open Coupons, work Clip first top
   to bottom — tap `Open in app ↗` per store, clip, tick. The block
   collapses store by store as you finish.
2. **Pick your store:** tap its filter chip. Only that store's deals
   remain, best net first.
3. **Build the trip:** expand a deal, follow What to buy — Search links
   open each item in the store app (pickup cart) or walk the shelf list;
   Add sends priced items to My List.
4. **In the aisle:** collapsed cards are the checklist — net, buy count,
   clip count at a glance. Expand a card only when a shelf price differs
   from the card; the math block shows what the deal should still net.
5. **At the register:** the expanded math block is the receipt check —
   "You pay $20.46 · you get back $10 ExtraBucks". If the reward doesn't
   print, you know before you leave the store, not at home.

---

## 5. Regeneration contract — one JSON, one list

The Friday run produces **one** file, `data/coupons-deals-<YYYY-MM-DD>.json`
(board date), and renders both generated sections from it. It replaces
`data/couponer-deals-<date>.json` and the shortlist/top5 split inside
`data/coupons-<date>.json` as the Coupons view's source. (The run may keep
its working files; the *page* reads only this one.)

Top level:

```json
{
  "week": { "from": "2026-11-29", "to": "2026-12-05", "board_date": "2026-12-01" },
  "store_tips": { "Dollar General": ["…", "…"], "CVS": ["…"] },
  "deals": [ { …deal… } ]
}
```

Each deal — every field the builder may rely on; nullable means the card
omits that element, never invents it:

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | Stable slug, unique per week (`cvs-torok-colgate-2pk`). |
| `dedupe_key` | string | `store` + sorted normalized item names, lowercased. The run merges duplicates on this key before writing the file; the page never sees two deals with the same key. |
| `title` | string | Basket name only, as posted. Never a run-on item sentence. |
| `store` | string | One of the board's store names. |
| `creator` | string | Creator name, or `"Friday run"` for run-sourced deals. |
| `creator_url` | string \| null | Creator page/group URL; null for Friday run. |
| `also_posted_by` | string[] | Other sources merged into this card. May be empty. |
| `items` | array | `{qty: number, name: string, price_each: number\|null, upc: string\|null}`. `upc` renders only on penny-list rows (existing rule). |
| `coupons` | array | `{id: string, label: string, type: "threshold"\|"store"\|"manufacturer"\|"rebate", clip_before: boolean}`. `id` is the shared tick id (existing `data-clip` value) — the same coupon in three deals carries the same `id`. Gallery links are NOT stored; the builder derives them from the store via the DEVELOPMENT.md templates. |
| `shelf_total` | number \| null | Null when any item price is null. |
| `pay` | number \| null | Amount paid at the register, poster-stated. |
| `get_back` | number \| null | Reward amount; null when none. |
| `get_back_label` | string \| null | `"ExtraBucks"`, `"Walgreens Cash"`, `"Register Rewards"`, `"Target Circle earnings"` — required whenever `get_back` is set. |
| `net` | number \| null | Net after rewards; negative = moneymaker. Derived badges read this field only. |
| `valid_from`, `valid_to` | string | ISO dates (`2026-11-29`). The free-text `valid` string in today's JSON is abolished — the Ends badge and Ends-soon sort need real dates. |
| `scenario` | object \| null | `{name: string, warning: string}` for stacked/threshold scenarios (DG Saturday). `warning` is the one line the shopper must know before ringing up. |
| `kind` | string \| absent | `"scenario"` for a multi-item basket built on a store threshold coupon (owner rework, Dec 5, 2026). Absent = single-item deal. Drives scenario-first ordering (§3), the Scenario tag, the Reference line and the "Coupons it calls for" heading (§2.2). |
| `source_url` | string \| null | The exact source post/reel URL for this deal. The scenario Reference line uses it, falling back to `creator_url`. Null when only the creator page is known. |
| `transactions` | array \| absent | For deals that genuinely require more than one transaction: `{label, items, coupons, shelf_total, pay, get_back, get_back_label, net}` per transaction (§2.2 step 0). The deal-level `items`/`coupons` then hold the concatenation/union (counts + Clip first derivation read them); the card body renders the transaction blocks instead of the flat sections. Never invent a split. |
| `pick` | number \| null | 1–3 = this week's Recommended rank (§2.5). Set by the run under the picks rule; at most 3 deals carry it. |
| `pick_reason` | string \| null | One line, the numbers: why this pick (basket value vs pay). Required whenever `pick` is set. Renders under the title in the Recommended strip. |
| `verified` | boolean | False renders the UNVERIFIED badge and bars the Top deal badge. |
| `rank` | number \| null | 1–5 across the whole week = Top deal badge. Set by the run, never inferred by the page. |
| `conditions` | string \| null | Short limits text ("limit 1", "Saturday only"). One line max. |

`store_tips`: object keyed by store name, max 3 strings per store, each
one line, each an instruction to the shopper. The run sources these from
the standing notes; source commentary and run metadata are excluded by
rule.

Rendering rules the builder implements once (not per week): badges from
`net`/`valid_to`/`rank`/`verified` exactly as §2.1; Clip first derived
from `deals[].coupons[]` deduped by coupon `id` (§2.3); group order and
sorts exactly as §3; expiry treatment (existing `coupon_expiry.py` rule)
still applies — a deal whose `valid_to` is before the board date gets the
`ended` treatment or is dropped by the run, never shown as live.

---

## 6. What a couponer would call wrong today — and the fix

1. **Rewards netted into a single "final price."** Rows like "Colgate
   $0.50 after digital + ExtraBucks" pretend ExtraBucks are a checkout
   discount. They are not — they are future-trip money, and Walgreens Cash
   earned on a deal often can't pay for that same deal. Fix: the four-line
   math block (§2.2.3) — pay and get-back always separate, the reward
   always named, net always labelled "Net after rewards".
2. **No clip order.** All coupons were presented as equals, but threshold
   and store coupons (DG $5/$25, $10/$40) must be clipped *before* the
   trip — popular DG digitals fill up and disappear, and on DG's new
   touch-screen registers the $5/$25 sometimes has to come from the paper
   receipt coupon scanned first. Fix: `type` + `clip_before` on every
   coupon; Clip first sorts clip-before coupons into their own group
   (§2.3); What to clip lists threshold/store coupons before manufacturer
   ones (§2.2.2).
3. **Stacking implied where it doesn't exist.** The page stated the DG
   "$5 off $25 AND $10 off $40" as one basket's coupons; DG allows one
   store coupon per transaction, so that "deal" fails at the register
   unless split. Fix: `scenario.warning` renders on the card before the
   coupons (§2.2.2), and the DG store tip repeats the rule once (§2.4).
4. **The same deal two or three times.** Couponer card, Top 5 row, and
   Best-per-store card for one basket — the single biggest reason the
   page reads as noise. Fix: one merged list, `dedupe_key` merge, merged
   sources credited on the one card (§1, §5).
5. **Deals you can't total.** Best-per-store rows with missing prices
   still showed a "final" figure. A basket you can't price isn't a deal
   yet. Fix: unpriced items say "price not posted", no shelf total is
   rendered, and the math block is headed "Poster math" (§2.2).
6. **UNVERIFIED mixed in at full strength.** Aggregator-sourced rows sat
   beside verified poster deals with the tag buried in meta text. Fix:
   UNVERIFIED is a card badge (§2.1), and an unverified deal can never
   carry Top deal.
7. **Bookkeeping on a shopping page.** Source reliability (all-zero
   scores) and run commentary in standing notes. Fix: off the page
   entirely (§1) — the Coupons view is for shopping; the run keeps its
   records in the repo.
8. **Expiry as a separate table of duplicates.** Fix: Ends badge +
   Ends-soon sort (§1, §3). A deal's urgency lives on its card.

---

## 7. Next step — product identification on scenario cards (spec'd Dec 5, 2026, not yet built)

Owner's Saturday flow needs in-store product matching to be foolproof:

- **Size/count on every scenario item line** — already the data
  discipline (item names carry size/count: "Persil detergent 150-load",
  "Angel Soft 8=32"); the run enforces it when building scenario deals.
- **Codes where the source shows them** — when a source graphic prints
  a barcode number, UPC, SKU or DPCI, record it on the item (`upc`
  field; it already renders in the item cell for penny rows — extend
  the render to scenario items). Most couponer graphics do not print
  codes; absence stays null, never guessed.
- **Source image on the card** — where a scenario's source graphic is
  saved locally (workspace `fb-goldmine/`, the sweep folders), show it
  small on the expanded scenario card so the shopper can visually match
  the products in the aisle. **Blocked today:** the repo publish path
  (`github push-files`) carries text only, so repo-hosted images cannot
  ship through it; this step waits on a binary-capable publish route or
  an external image host decision. Do not hotlink Facebook CDN URLs —
  they expire.

---

### 2.7 Substitutions — "If out of stock" (owner rules, Dec 5, 2026)

Every scenario item carries substitution guidance, because a basket that
breaks when one item is out of stock is a wasted trip. The item field is
`subs`: an array of `{name, price_each, note, delta}` (`price_each` and
`delta` may be null; `delta` is the signed change the swap makes to the
deal's board total). Each sub renders as one compact line under the item
in the What-to-buy table: "↳ If out of stock: <name> (<price>) — <note>",
plus the net-change sentence when `delta` is set. An item whose coupon
names that exact product carries `subs: []` and a `no_swap_reason`,
rendered muted as "No swap: <reason>".

Rules:

- **A swap is stated only where the coupon/promo terms already in the
  data support it. Never invent eligibility** — no swap is claimed for a
  coupon whose terms are not in the week's sources.
- **Spend-threshold group members** (DG's $3-off-$9 Colgate/Softsoap/
  Irish Spring instant savings, a CVS spend-X-get-Y basket, a Walgreens
  threshold offer) get the group note: any other item in the same promo
  group at a similar price keeps the deal working, with the group total
  to hold named (e.g. "keep the group at $45 or more" where the basket
  stacks the group five times). Where the swap keeps the group but loses
  a product-specific coupon on the original item, the note says so and
  the lost amount is the `delta` (marked DERIVED).
- **Brand-level coupons** ("$5 off Neutrogena", "any 2 Head &
  Shoulders") swap within the brand/line the coupon names.
- **Item-specific coupons** (a digital naming one product, size or
  variant, with no group to fall back on) get the no-swap note — the
  honest answer is that a different product won't trigger it.
- **Named swaps** (a specific replacement product with a price) are
  stated only with a price grounded in the week's sources — a creator's
  post, the store's own page/app, or the owner's account — and derived
  deltas are marked DERIVED in the note. Dropping an item is never
  presented as a swap; where dropping is materially worse than swapping
  (a lost coupon plus a lost threshold group), the note says what
  dropping costs.
- Transaction-sequence deals carry the subs on the transaction items;
  the deal-level `items` mirror them.

*End of spec. Implementation is a development change (structure), not a
Friday-run edit: page restructure + `validate.py` / DEVELOPMENT.md /
UX-REDESIGN.md marker updates + cache bump in one push, per DEVELOPMENT.md
publishing rules.*
