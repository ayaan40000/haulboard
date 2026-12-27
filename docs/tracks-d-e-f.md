# Tracks D, E, F — pilot protocol

Status: **in development (pilot) since 2026-12-27.** These three tracks moved
from "(future)" to pilot on the owner's word. This document is the operating
protocol for the pilot rounds; [ROADMAP.md](../ROADMAP.md) stays the plan of
record, and its principles govern here unchanged:

- **Verified or labelled.** Every price is VERIFIED from the store's own post,
  flyer, image, video, or an in-store capture — or tagged UNVERIFIED. Nothing
  is invented, ever. An empty `deals` array means "not captured yet", never
  "no deals exist", and a source that was not checked says so.
- **Images are the source of truth.** Clearance stickers, shelf tags, and bin
  signs are read from captures, not from post text or snippets.
- **Privacy before publish.** This repo is public: no personal names, home
  street, or phone numbers in any pilot file; the same pre-push scan that
  gates the weekly board gates these files.
- **One honest dashboard.** Pilot data is not rendered on the board until a
  track graduates. Until then it lives in `data/` as filed observations, so
  the live board never shows a half-built track as if it were coverage.

## Shared pilot rules

- **Cadence.** One pilot round per week, aligned with the Friday run where
  the source allows it (Track F visit-list rounds may run on their own day;
  the round still files before the next publish).
- **Capture.** Every captured price is filed in the track's JSON the same
  round, with every schema field present — `null` where the source did not
  state a value, never a guess. A deal missing a field does not ship.
- **Freshness.** Clearance and outlet prices are assumed short-lived. A price
  is never carried into a later round without a re-check; `valid_to` states
  the last date it is known good, or `null` when unstated.
- **Graduation gate.** A track's scope grows only after **2 clean pilot
  rounds** at its current scope — a clean round = the sweep/visit list was
  completed, every captured price was filed, and the publish went out with
  no missed source and no corrected price. This is the same gate every
  HaulBoard track graduates through.
- **No board surface yet.** No view, card, or section is added to
  `index.html` for a pilot track. Graduation is what earns board space, and
  that change ships with its own validation pass.

## Track D — Clothing & apparel clearance

Data: `data/track-d-apparel.json`

- **Pilot sources (one source first):** Target clearance, plus one off-price
  chain (TJ Maxx / Marshalls / Ross) near Stafford/Sugar Land, chosen at the
  first capture round and then held steady so rounds are comparable.
- **Scope:** headline markdowns only, scoped by section (men's / women's /
  kids) and size seen. No attempt at full catalogue coverage — a pilot round
  that tries to list every rack will miss the markdowns that matter.
- **Cadence map:** each round also files what it learns about *when* each
  store marks down (day-of-week patterns, seasonal transitions, typical
  % off ranges) into `cadence_notes`, sourced from what was actually seen —
  patterns are claimed only after repeated observation, never from one visit.
- **Graduation:** after 2 clean pilot rounds, add Walmart clearance and
  department-store sale events (Kohl's, JCPenney).

## Track E — Furniture & home goods

Data: `data/track-e-furniture.json`

- **Pilot sources:** IKEA Houston, Ashley/HomeGoods, Target/Walmart
  furniture sales, and Costco/BJ's/Sam's rotations.
- **Scope:** big-ticket price tracking. A watchlist of named items (sofa
  class, mattresses, dining sets — named models added at the first capture
  round) accumulates price history in `deals[]`, one observation per capture,
  never overwritten, so a "sale" can be judged against the real baseline.
- **Condition is always stated.** Floor-model, open-box, and outlet pieces
  are a labelled sub-stream (`condition` field), never mixed silently with
  new stock.
- **True cost:** delivery and assembly costs are captured whenever the source
  states them, and `total_cost` is computed only when every component is
  sourced. Sticker price alone is not the deal, and a comparison that cannot
  see delivery says so.
- **Graduation:** after 2 clean pilot rounds, widen sources or item classes
  — one at a time, same gate.

## Track F — Bodegas, warehouses & clearance outlets

Data: `data/track-f-clearance.json`

- **Pilot sources:** bodegas and discount grocers around Stafford/Houston,
  warehouse sales, liquidation and bin stores, and salvage/closeout outlets.
  First job is the map (`outlet_map` in the data file): what exists, where,
  and what kind of pricing it runs — before any deal is chased.
- **In-store-only protocol:** no flyer is assumed. Prices come from a visit
  list with photo captures of shelf tags, bin signs, and door notices
  (restock days, per-pound rules). A price with no capture behind it does
  not ship.
- **Quality/condition grading (mandatory):** no salvage/closeout deal is
  published without a condition grade — sealed / open / damaged-packaging —
  and, for food, the expiry window as printed on the package (or an explicit
  "no date printed"). Expired food is never published as a deal. If condition
  or expiry cannot be read from the capture, the deal does not ship.
- **Stock honesty:** outlet stock is assumed gone once seen. A find is filed
  as a dated observation, never presented as standing availability, and is
  never carried forward without a re-check.
- **Graduation:** after 2 clean pilot rounds (visit list completed, every
  price filed with its condition grade, no corrected price), widen the
  outlet map.

## What "done" looks like for the pilot

Each track graduates when its gate is met and the owner says so. Graduation
means: the track earns a board surface, its sources join the weekly sweep,
and its data file keeps accumulating history under the same schema. Until
then, these files are the honest record of a pilot in progress — scaffolding
first, prices only when captured.
