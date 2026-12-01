# HaulBoard — app profile (Pocket App System v1.0)

How HaulBoard applies the shared frontend system in `docs/frontend-system/`.
Read the system's `README.md` and `MAINTAINING.md`, then this file.
`docs/UX-REDESIGN.md` remains the detailed layout spec, and §8 there (the
marker convention) is law for the Friday run.

- **Live:** GitHub Pages from this repo's root. Installed as a home-screen app.
- **Stack:** single-file HTML (`index.html`) with inline CSS and JS, no build, no external scripts or fonts. `sw.js` is network-first. **Bump `CACHE` (currently `haulboard-v12`) whenever the shell or page structure changes.**
- **Identity, "Market Ledger":** cream paper, deep green, a marigold indicator, Georgia display type with system sans body. Light and dark are both designed. The theme follows the phone until the owner taps the toggle (`hb-theme` in localStorage wins).

## Zones (marker convention: `docs/UX-REDESIGN.md` §8)

| Zone | Markers | Who edits |
|---|---|---|
| SHELL | `/* SHELL: styles */` (the whole first `<style>`, including the `/* POCKET-APP LAYER */` block at its end), `SHELL: header`, `SHELL: tabbar`, `SHELL: scripts-core`, `SHELL: pocket-app` | UI work only, through the UX spec |
| DATA | `DATA: …`, `SECTION: …`, `STORE: …` pairs, `window.HB_PLAN` | the Friday run (between markers only, never the marker lines) |
| VIEW | `VIEW: <slug>` pairs | adding or reshaping a page |

## Tokens (role → HaulBoard variable)

bg `--bg` · surface `--surface` · surface-2 `--surface2` · line `--line` · ink `--ink` · ink-2 `--muted` · accent `--green` / `--green2` (dark) · indicator `--marigold` · soft `--lime` · shadows `--sh-1 --sh-2 --sh-bar`. Both themes are defined at the top of the first `<style>`.

The one memorable element is the ledger: the Georgia headline, and the marigold rule on the active tab and the headline deal.

## Views and navigation

| Phone bar | View id | Hash |
|---|---|---|
| This Week | `view-this-week` | `#this-week` |
| Stores (+ store detail) | `view-stores`, `view-store-detail` | `#stores`, `#<store-slug>` |
| Coupons | `coupons` | `#coupons` |
| My List (count badge) | `my-list` | `#my-list` |
| **More** sheet → Compare | `price-compare` | `#price-compare` |
| More → Free Food | `free-food` | `#free-food` |
| More → Events | `view-events` | `#events` |
| More → Essentials | `view-essentials` | `#essentials` |

There are 4 tabs plus More on phones, and all 8 show in the pill bar on
desktop. A tab button keeps `role="tab"`, `id="tab-<view>"`, `data-view`, an
inline `.tab-ic` SVG and a `.tab-label`. Adding `data-more` moves a tab
behind More on phones, and the sheet builds its rows from those tabs
automatically.

## Adding things

- **A new view:** add a `VIEW` pair plus a `<section class="view" role="tabpanel">`, add the tab button **with `data-more`** (the phone bar is full), and register the id in `VIEW_IDS`, `CANONICAL` and `route()` in `SHELL: scripts-core`. Then register its hash in `docs/UX-REDESIGN.md` §3.3 and its markers in §8.2, and bump the cache.
- **A deal or store:** follow `docs/OPERATIONS.md` and the Add-button `data-item` format in `docs/DEVELOPMENT.md`. Copy an existing `.deal-row` or `store-row` whole.
- **A table:** write it plainly, because the shell wraps every `main table` in a `.tw` scroll box at runtime. Keep the first column short.
- **A long run note:** a long `<p class="muted">` directly inside This Week clamps to 3 lines with "Show more" automatically.

## Layout rules learned the hard way

- **Final prices can be long sentences** (multi-coupon deals, e.g. "$5 off $25+ / $10 off $40+ (Sat); …"). `.deal-side .price` wraps and the side column is capped at 42%. On phones, basket rows (`.deal-row` with `table.items`) stack vertically. Never set `white-space:nowrap` on a price again, and never use `overflow-wrap:anywhere` (it lets tables shrink a column to one letter; use `break-word`). Table text columns keep `min-width` 8em (the first column 9.5em). When a run writes a long price, look at Coupons at 390px before pushing (fixed Dec 1, 2026).

## Checks before push

```bash
python3 ~/workspace/grocery-deals/validate.py     # the blocking validator (workspace)
node docs/frontend-system/ui-check.cjs            # must end "ui-check: all passed"
```
`ui-check.config.json` opens every view, including the four behind More.

## Never

No external scripts, fonts or trackers. Product photos only follow the
library policy in `docs/DEVELOPMENT.md`. Never edit outside marker pairs in a
weekly run. Run the privacy scan before every push.
