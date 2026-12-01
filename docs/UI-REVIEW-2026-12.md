# HaulBoard — UI review, Dec 1, 2026

Reviewed on a 390×844 and a 360px phone viewport, light and dark, against
`docs/frontend-system/REVIEW-CHECKLIST.md` (0 broken · 1 website-like ·
2 app-like). The Nov 30 Market Ledger shell redesign already made the
surfaces good. What was left was navigation and phone fit.

## Why the UI felt bad

| Area | Before | Why it hurt |
|---|---|---|
| Navigation | 0 | **Eight** text-only tabs squeezed into the bottom bar at 11px. "This Week" and "Free Food" wrapped onto two lines, there was no icon to scan by, and the targets were about 48px wide. Common practice (UI UX Pro Max, Material, Apple HIG) caps a bottom bar at 5. |
| First screen | 1 | The headline deal sat below an eyebrow, a big headline, a tagline, three pills and a run note of about 110 words. On a phone the first deal started below the fold. |
| Layout | 0 | On Coupons (and every view after it in the same session) the page scrolled sideways: the Coupons tables were 485px wide on a 390px phone. At 360px the header (brand, stamp, "Dark mode" button) was 6px too wide. |
| Theme | 1 | Dark mode existed but ignored the phone's setting. The status bar was always deep green, even on the cream light theme. |
| Touch | 1 | Coupon chips were 31px tall. |
| Type | 2 | Good scale. The only problem was the 10.5px "VERIFIED" badge. |

## What changed (Dec 1, 2026)

- **4 tabs + More on phones:** This Week, Stores, Coupons, My List, and More, which opens a bottom sheet with Compare, Free Food, Events and Essentials. Every tab has a stroke icon. More lights up while one of its views is open. Desktop keeps all eight pills. The router, ids, hashes and markers are unchanged.
- **The run note clamps** to 3 lines with "Show more", so the headline deal sits on the first screen.
- **No sideways scroll anywhere:** tables are wrapped in the existing `.tw` scroll box, and the header shrinks safely at 360px.
- **The theme follows the phone** until the toggle is used, and the status-bar colour follows the theme (cream or ink).
- Chips are 40px or taller, and badges 11px or larger. Service worker bumped to `haulboard-v11`.
- `ui-check` passes on all 8 views plus the More sheet, at 360 and 390px, light and dark.

## Next steps (owner's call)

1. The This Week headline block (eyebrow, H1, tagline, pills) could shrink to one line in the app bar, which would give the headline deal the top of the screen. This needs a §5.2 spec change.
2. The Compare tables could become per-item rows on phones (item, then best price and store) instead of a 4-column scroll table.
3. Turn the "Dark mode" text button into an icon button to free header space.
