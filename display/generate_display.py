#!/usr/bin/env python3
"""Generate HaulBoard e-paper display screens for the reTerminal E1001.

Run from the repo root after the weekly data refresh, before the bulk push:
    python3 display/generate_display.py

Reads the newest DATED data/coupons-deals-YYYY-MM-DD.json and
data/events-YYYY-MM-DD.json (the *-latest.json pointer stubs carry no
rows and must never win — audit round 3: the weekend screen was empty
because events-latest.json sorted last), data/prices.json and
data/inventory.json, and writes static 800x480 monochrome HTML screens
into display/. Screens are baked at publish time; a small script on each
page hides rows whose deal has expired since the board was built, so the
wall never shows a dead price as live.

Corrupt/missing input is FATAL (exit 1, nothing written): silently
rendering empty screens over good ones is worse than a stale wall.
Usage: python3 display/generate_display.py [--out DIR]
"""
import glob
import html
import json
import os
import re
import sys
import tempfile
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "display")
_DATED = re.compile(r"-(\d{4}-\d{2}-\d{2})\.json$")


def latest(pattern):
    """Newest dated file matching pattern, or None. *-latest.json excluded."""
    dated = []
    for p in glob.glob(os.path.join(ROOT, pattern)):
        m = _DATED.search(os.path.basename(p))
        if m:
            dated.append((m.group(1), p))
    return sorted(dated)[-1][1] if dated else None


def load(path, default=None, required=False):
    if path is None or not os.path.exists(path):
        if required:
            raise FileNotFoundError("required display input missing: %s"
                                    % path)
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)  # corrupt JSON raises: fatal, see docstring


def esc(s):
    return html.escape(str(s if s is not None else ""))


def money(v):
    if v is None or isinstance(v, bool):
        return "—"
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if v < 0:
        return "-$%.2f" % abs(v)
    return "$%.2f" % v


def trunc(s, n):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{background:#fff}
body{font-family:Arial,Helvetica,sans-serif;color:#000}
.stage{width:800px;height:480px;margin:0 auto;padding:14px 26px 10px;display:flex;flex-direction:column;overflow:hidden;background:#fff}
header{display:flex;justify-content:space-between;align-items:baseline;border-bottom:4px solid #000;padding-bottom:6px}
h1{font-size:31px;letter-spacing:.5px;white-space:nowrap}
.tag{font-size:18px;color:#555;font-weight:bold;text-align:right;white-space:nowrap}
main{flex:1;display:flex;flex-direction:column;justify-content:space-evenly;min-height:0}
footer{border-top:3px solid #000;padding-top:5px;font-size:18px;color:#555;display:flex;justify-content:space-between}
.row{display:flex;align-items:center;border-bottom:2px solid #aaa;padding:3px 0}
.row:last-child{border-bottom:none}
.grow{flex:1;min-width:0}
.rt{flex:none;text-align:right;margin-left:14px}
.nm{font-size:24px;font-weight:bold;white-space:nowrap;overflow:hidden}
.sub{font-size:19px;color:#555;margin-top:1px;white-space:nowrap;overflow:hidden}
.price{font-size:34px;font-weight:bold;white-space:nowrap}
.chip{display:inline-block;background:#000;color:#fff;font-weight:bold;padding:2px 10px;border-radius:4px}
.store{font-size:19px;font-weight:bold;color:#555;letter-spacing:1px}
.empty{font-size:26px;font-weight:bold;text-align:center;color:#555;line-height:1.5}
"""

HIDE_JS = r"""
<script>
(function(){
  var stage=document.querySelector('.stage');
  function fit(){var k=Math.min(1,window.innerWidth/800);stage.style.transform='scale('+k+')';stage.style.transformOrigin='top left';document.body.style.height=(480*k)+'px';}
  fit();window.addEventListener('resize',fit);
  var today=new Date(new Date().toLocaleString('en-US',{timeZone:'America/Chicago'})); today.setHours(0,0,0,0);
  var rows=document.querySelectorAll('[data-exp]');
  rows.forEach(function(r){
    var exp=new Date(r.getAttribute('data-exp')+'T23:59:59');
    if(exp<today){r.style.display='none';}
  });
  var cap=document.querySelector('[data-cap]');
  if(cap){
    var n=parseInt(cap.getAttribute('data-cap'),10),seen=0;
    cap.querySelectorAll('[data-exp]').forEach(function(r){
      if(r.style.display!=='none'){seen++; if(seen>n){r.style.display='none';}}
    });
    if(seen===0){var e=document.getElementById('empty-note'); if(e){e.style.display='block';}}
    var n=0;
    cap.querySelectorAll('[data-exp]').forEach(function(r){
      if(r.style.display!=='none'){n++;var st=r.querySelector('.store');
        if(st){st.textContent=st.textContent.replace(/^\d+\./,n+'.');}}
    });
  } else {
    var anyVisible=false;
    rows.forEach(function(r){if(r.style.display!=='none'){anyVisible=true;}});
    if(!anyVisible){var e2=document.getElementById('empty-note'); if(e2){e2.style.display='block';}}
  }
})();
</script>
"""


def page(title, tag, body, stamp, extra_js=""):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="1800">
<title>HaulBoard — {esc(title)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="stage">
<header><h1>{esc(title)}</h1><div class="tag">{esc(tag)}</div></header>
<main>{body}</main>
<footer><span>HaulBoard · Stafford TX</span><span>{esc(stamp)}</span></footer>
</div>
{HIDE_JS}{extra_js}
</body>
</html>
"""


def deal_row(rank, d):
    net = d.get("net")
    pay = d.get("pay")
    sub_bits = []
    if pay is not None:
        sub_bits.append("pay " + money(pay))
    if d.get("get_back"):
        sub_bits.append("get back " + money(d["get_back"]))
    if d.get("valid_to"):
        sub_bits.append("ends " + d["valid_to"][5:])
    price = money(net) if net is not None else money(pay)
    label = "net" if net is not None else "pay"
    return f"""<div class="row" data-exp="{esc(d.get('valid_to') or '2999-01-01')}">
<div class="grow"><div class="store">{rank}. {esc(d.get('store','')).upper()}</div>
<div class="nm">{esc(trunc(d.get('title'), 58))}</div>
<div class="sub">{esc(' · '.join(sub_bits))}</div></div>
<div class="rt"><div class="price">{price}</div><div class="sub">{label}</div></div></div>"""


def screen_top(deals, stamp):
    ranked = sorted(deals, key=lambda d: (d.get("pick") or 99, d.get("rank") or 99))
    rows = "".join(deal_row(i + 1, d) for i, d in enumerate(ranked))
    body = f'<div data-cap="5">{rows}</div><div class="empty" id="empty-note" style="display:none">This week\'s top deals have ended.<br>New board lands Friday.</div>'
    return page("TOP DEALS", "best money moves", body, stamp)


def screen_expiring(deals, board_date, stamp):
    soon = [d for d in deals if d.get("valid_to")]
    soon.sort(key=lambda d: (d["valid_to"], d.get("rank") or 99))
    rows = ""
    for d in soon:
        rows += f"""<div class="row" data-exp="{esc(d['valid_to'])}">
<div class="grow"><div class="store">{esc(d.get('store','')).upper()} · ends {esc(d['valid_to'][5:])}</div>
<div class="nm">{esc(trunc(d.get('title'), 56))}</div></div>
<div class="rt"><div class="price">{money(d.get('net') if d.get('net') is not None else d.get('pay'))}</div><div class="sub">net</div></div></div>"""
    body = f'<div data-cap="6">{rows}</div><div class="empty" id="empty-note" style="display:none">Nothing expiring right now.<br>New board lands Friday.</div>'
    return page("EXPIRING SOON", "use it or lose it", body, stamp)


STAPLES = [
    ("Chicken breast", lambda n: "chicken breast" in n and "promo" not in n),
    ("Chicken thighs", lambda n: "chicken thigh" in n and "promo" not in n),
    ("Whole chicken", lambda n: n.startswith("whole chicken")),
    ("Ground beef", lambda n: "ground beef" in n),
    ("Goat", lambda n: "goat" in n),
    ("Lamb", lambda n: "lamb" in n),
    ("Eggs 12 ct", lambda n: n.startswith("eggs") and "12" in n),
    ("Milk, gallon", lambda n: "milk" in n and "gallon" in n),
    ("Rice", lambda n: "rice" in n and "flour" not in n),
    ("Onions", lambda n: "onion" in n and "fried" not in n),
]


def screen_meat(prices, board_date, stamp):
    items = {i["id"]: i for i in prices.get("items", [])}
    stores = {s["id"]: s["name"] for s in prices.get("stores", [])}
    cutoff = (board_date - timedelta(days=28)).isoformat()
    rows = ""
    shown = 0
    for label, match in STAPLES:
        if shown >= 7:
            break
        cands = []
        for p in prices.get("prices", []):
            it = items.get(p["item_id"])
            if not it or not match(it["name"].lower()):
                continue
            if (p.get("captured_on") or "") < cutoff:
                continue
            if p.get("valid_to") not in (None, "None") and p["valid_to"] < board_date.isoformat():
                continue
            if p.get("valid_from") not in (None, "None") and p["valid_from"] > board_date.isoformat():
                continue  # next week's ad is not this week's price
            try:
                ppu = float(p["price_per_unit"])
            except (TypeError, ValueError):
                continue
            if ppu <= 0:
                continue
            cands.append((ppu, stores.get(p["store_id"], "?"), it["name"], it.get("basis") or ""))
        if not cands:
            continue
        cands.sort()
        best = cands[0]
        runner = next((c for c in cands[1:] if c[1] != best[1]), None)
        sub = trunc(best[2], 44)
        if runner:
            sub += f" · next {money(runner[0])} at {trunc(runner[1], 22)}"
        unit = "/" + best[3] if best[3] else ""
        rows += f"""<div class="row"><div class="grow">
<div class="nm">{esc(label)} <span class="store">· {esc(trunc(best[1], 26)).upper()}</span></div>
<div class="sub">{esc(sub)}</div></div>
<div class="rt"><div class="price"><span class="chip">{money(best[0])}{esc(unit)}</span></div></div></div>"""
        shown += 1
    if not rows:
        rows = '<div class="empty">No fresh staple prices this week.</div>'
    return page("MEAT & STAPLES", "best price wins", rows, stamp)


def screen_coupon(deal, stamp):
    if not deal:
        return page("COUPON RUN", "", '<div class="empty">No coupon run this week.</div>', stamp)
    items = deal.get("items") or []
    lines = ""
    for it in items[:8]:
        qty = it.get("qty") or 1
        lines += f'<div class="sub" style="font-size:22px;color:#000">{qty} × {esc(trunc(it.get("name"), 34))}</div>'
    if len(items) > 8:
        lines += f'<div class="sub">+ {len(items) - 8} more — full list on the board</div>'
    clips = ""
    for c in (deal.get("coupons") or [])[:4]:
        clips += f'<div style="font-size:20px;margin-top:4px">▸ {esc(trunc(c.get("label"), 38))}</div>'
    if not clips:
        clips = '<div style="font-size:20px;margin-top:4px">No clips — see board</div>'
    body = f"""<div style="display:flex;gap:22px;flex:1;min-height:0" data-exp="{esc(deal.get('valid_to') or '2999-01-01')}">
<div style="flex:1.15"><div class="store">{esc(deal.get('store','')).upper()} · BUY</div>{lines}</div>
<div style="flex:1;background:#000;color:#fff;padding:14px 18px">
<div style="font-size:20px;font-weight:bold;letter-spacing:1px">CLIP FIRST</div>{clips}
<div style="margin-top:14px;font-size:20px">PAY ≈</div>
<div style="font-size:56px;font-weight:bold">{money(deal.get('pay'))}</div>
<div style="font-size:20px">net {money(deal.get('net'))} after rewards</div>
</div></div>
<div class="empty" id="empty-note" style="display:none">This run has ended. New board Friday.</div>"""
    tag = "ends " + deal["valid_to"][5:] if deal.get("valid_to") else "this week"
    return page("COUPON RUN", tag, body, stamp)


def screen_budget(inventory, deals, prices, board_date, stamp):
    month = board_date.strftime("%Y-%m")
    spent = {"food": 0.0, "household": 0.0}
    for s in inventory.get("spend", []):
        if str(s.get("date", "")).startswith(month) and s.get("kind") in spent:
            try:
                spent[s["kind"]] += float(s.get("total") or 0)
            except (TypeError, ValueError):
                continue
    bars = ""
    for label, kind, cap in [("FOOD", "food", 250), ("HOUSEHOLD", "household", 100)]:
        used = spent[kind]
        pct = min(100, int(used / cap * 100)) if cap else 0
        bars += f"""<div style="margin:6px 0">
<div style="display:flex;justify-content:space-between;align-items:baseline">
<span style="font-size:24px;font-weight:bold">{label}</span>
<span style="font-size:22px;color:#555">{money(used)} of {money(cap)} · <b style="color:#000">{money(cap - used)} left</b></span></div>
<div style="border:3px solid #000;height:30px;margin-top:4px"><div style="background:#000;height:100%;width:{pct}%"></div></div></div>"""
    try:
        wishlist = load(os.path.join(ROOT, "..", "wishlist.json"),
                        ["okra pickles", "hummus"])
    except (OSError, ValueError):
        wishlist = ["okra pickles", "hummus"]  # optional workspace file
    if not isinstance(wishlist, list):
        wishlist = []
    wishlist = [str(w) for w in wishlist]
    hits = []
    for w in wishlist:
        for d in deals:
            if w.lower() in (d.get("title") or "").lower():
                hits.append(f"{w} — {d.get('store')} {money(d.get('net'))} net")
                break
    if hits:
        wish = "".join(f'<div class="nm" style="font-size:23px">▸ {esc(h)}</div>' for h in hits[:3])
    else:
        wish = '<div class="sub" style="font-size:22px">No wishlist hits this week (' + esc(", ".join(wishlist)) + ")</div>"
    body = bars + f'<div style="margin-top:8px"><div class="store">WISHLIST</div>{wish}</div>'
    return page("BUDGET PULSE", board_date.strftime("%B"), body, stamp)


def screen_weekend(events, board_date, stamp):
    horizon = (board_date + timedelta(days=7)).isoformat()
    upcoming = [e for e in events if board_date.isoformat() <= e.get("date", "") <= horizon]
    upcoming.sort(key=lambda e: (0 if str(e.get("cost", "")).lower() == "free" else 1, e["date"]))
    rows = ""
    for e in upcoming[:6]:
        d = e["date"][5:]
        cost = e.get("cost") or ""
        sub = trunc(e.get("venue") or "", 34)
        if e.get("time"):
            sub += " · " + trunc(e["time"], 22)
        if cost and str(cost).lower() != "none":
            sub += " · " + str(cost)
        rows += f"""<div class="row" data-exp="{esc(e['date'])}">
<div class="rt" style="margin:0 16px 0 0;text-align:center"><div class="price" style="font-size:30px">{esc(d)}</div></div>
<div class="grow"><div class="nm" style="font-size:23px">{esc(trunc(e.get('name'), 52))}</div>
<div class="sub">{esc(sub)}</div></div></div>"""
    if not rows:
        rows = '<div class="empty">No family events listed this week.</div>'
    body = f'<div data-cap="6">{rows}</div>'
    return page("FREE + FAMILY", "next 7 days", body, stamp)


def screen_by_store(deals, board_date, stamp):
    best = {}
    for d in deals:
        store = d.get("store") or "?"
        net = d.get("net") if d.get("net") is not None else 999
        # deals ending after the board weekend win the tile so it survives Sunday
        key = (0 if (d.get("valid_to") or "") > (board_date + timedelta(days=2)).isoformat() else 1, net)
        if store not in best or key < best[store][0]:
            best[store] = (key, d)
    tiles = ""
    for store, (_, d) in list(sorted(best.items(), key=lambda kv: kv[1][0][1]))[:6]:
        tiles += f"""<div style="border:3px solid #000;padding:10px 14px" data-exp="{esc(d.get('valid_to') or '2999-01-01')}">
<div class="store">{esc(store).upper()}</div>
<div style="font-size:21px;font-weight:bold;line-height:1.25;min-height:52px">{esc(trunc(d.get('title'), 62))}</div>
<div class="price" style="font-size:32px">{money(d.get('net') if d.get('net') is not None else d.get('pay'))} <span style="font-size:18px;color:#555">net</span></div></div>"""
    body = f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">{tiles}</div>'
    return page("BEST BY STORE", "one hero each", body, stamp)


SCREENS = [
    ("top-deals.html", "Top Deals", "The five best money moves this week, net price big."),
    ("meat-board.html", "Meat & Staples", "Best price per staple, runner-up in gray."),
    ("coupon-run.html", "Coupon Run", "The week's top scenario: buy list, clip list, pay price."),
    ("coupon-dg.html", "Coupon Run — Dollar General", "Best DG scenario card."),
    ("coupon-cvs.html", "Coupon Run — CVS", "Best CVS scenario card."),
    ("coupon-walgreens.html", "Coupon Run — Walgreens", "Best Walgreens scenario card."),
    ("expiring.html", "Expiring Soon", "Deals ending first, soonest at top."),
    ("budget.html", "Budget Pulse", "Food $250 / household $100 bars + wishlist hits."),
    ("weekend.html", "Free + Family", "Free and family events, next 7 days."),
    ("by-store.html", "Best by Store", "One hero deal per store."),
    ("rotator.html", "Rotator (recommended)", "Cycles the screens every 30 minutes, Top Deals twice as often."),
]


def screen_rotator(stamp):
    order = ["top-deals.html", "meat-board.html", "coupon-run.html", "top-deals.html",
             "budget.html", "weekend.html", "expiring.html"]
    js = f"""
<script>
var order={json.dumps(order)};
var slot=Math.floor(Date.now()/1800000)%order.length;
document.getElementById('f').src=order[slot];
</script>"""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="1800">
<title>HaulBoard — Rotator</title>
<style>*{{margin:0;padding:0}}body{{background:#fff}}iframe{{width:800px;height:480px;border:none;display:block;margin:0 auto}}</style>
</head>
<body>
<iframe id="f" src="top-deals.html"></iframe>
{js}
</body>
</html>
"""


def screen_index(stamp):
    rows = ""
    for fname, name, desc in SCREENS:
        rows += f"""<div class="row"><div class="grow">
<div class="nm" style="font-size:22px"><a href="{fname}" style="color:#000">{esc(name)}</a></div>
<div class="sub">{esc(desc)}</div></div></div>"""
    return page("DISPLAY SCREENS", "E1001 · 800×480", rows, stamp)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out_dir = OUT
    if "--out" in argv:
        i = argv.index("--out")
        if i + 1 >= len(argv):
            print("FAIL: --out needs a directory", file=sys.stderr)
            return 2
        out_dir = argv[i + 1]
        del argv[i:i + 2]
    if argv:
        print("FAIL: usage: generate_display.py [--out DIR]",
              file=sys.stderr)
        return 2
    try:
        deals_data = load(latest("data/coupons-deals-*.json"),
                          required=True)
        events_data = load(latest("data/events-*.json"), required=True)
        prices = load(os.path.join(ROOT, "data/prices.json"),
                      required=True)
        inventory = load(os.path.join(ROOT, "data/inventory.json"), {})
    except (OSError, ValueError) as e:
        print("FAIL: display input unreadable, screens untouched: %s" % e,
              file=sys.stderr)
        return 1
    if not isinstance(deals_data, dict) or \
            not isinstance(deals_data.get("deals"), list) or \
            not isinstance(events_data, dict) or \
            not isinstance(events_data.get("events"), list):
        print("FAIL: deals/events input has unexpected shape, screens "
              "untouched", file=sys.stderr)
        return 1
    deals = [d for d in deals_data["deals"] if isinstance(d, dict)]
    events = [e for e in events_data["events"] if isinstance(e, dict)]
    week = deals_data.get("week")
    try:
        board_date = date.fromisoformat(week)
    except (TypeError, ValueError):
        print("FAIL: coupons-deals week %r is not a date, screens "
              "untouched" % (week,), file=sys.stderr)
        return 1
    stamp = "Board " + week + " · new one Friday"

    scenarios = [d for d in deals if str(d.get("kind", "")).startswith("scenario")]
    scenarios.sort(key=lambda d: (d.get("pick") or 99, d.get("rank") or 99))

    def best_scenario(store=None):
        for d in scenarios:
            if store is None or d.get("store") == store:
                return d
        return None

    pages = {
        "top-deals.html": screen_top(deals, stamp),
        "meat-board.html": screen_meat(prices, board_date, stamp),
        "coupon-run.html": screen_coupon(best_scenario(), stamp),
        "coupon-dg.html": screen_coupon(best_scenario("Dollar General"), stamp),
        "coupon-cvs.html": screen_coupon(best_scenario("CVS"), stamp),
        "coupon-walgreens.html": screen_coupon(best_scenario("Walgreens"), stamp),
        "expiring.html": screen_expiring(deals, board_date, stamp),
        "budget.html": screen_budget(inventory, deals, prices, board_date, stamp),
        "weekend.html": screen_weekend(events, board_date, stamp),
        "by-store.html": screen_by_store(deals, board_date, stamp),
        "rotator.html": screen_rotator(stamp),
        "index.html": screen_index(stamp),
    }
    # All pages rendered in memory above; write each atomically so a crash
    # cannot leave a truncated screen on the wall.
    os.makedirs(out_dir, exist_ok=True)
    for name, content in pages.items():
        fd, tmp = tempfile.mkstemp(dir=out_dir, prefix=".tmp-",
                                   suffix=".html")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp, os.path.join(out_dir, name))
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        print("wrote display/" + name, len(content), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
