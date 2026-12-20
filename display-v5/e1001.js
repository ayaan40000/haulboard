/* E1001 display v5 (Variation B "Cards") — publishable live pages.
   ALL dynamic content is fetched client-side at load and refetched every
   5 minutes. No private data is baked into the HTML/JS.
   Data (relative to display-v5/):
     ../data/e1001.json          {generatedAt, tasks:[{title,due,dueTime,
                                  priority,tags[]}], events:[{title,start,
                                  end,allDay}]}
     ../data/family-events.json  {picks:[{id,title,date,time,venue,pickedBy}]}
     ../data/family-list.json    {items:[{id,text,qty,note,addedBy,done}]}
     ../data/events-latest.json  {file,as_of} -> ../data/events-YYYY-MM-DD.json
     ../data/coupons-deals-YYYY-MM-DD.json  (newest discovered, see below)
     ../data/prices.json         {stores[],items[],prices[]}
     ../data/wishlist.json       optional {terms:[]} / [..] (fallback below)
   Weather: Open-Meteo, Stafford TX, °F (same coords/params as generate.py).
   Selection/scoring logic ported faithfully from display-v5/generate.py
   (+ display-v2 helpers: headline rewrites, hard/routine classification).
   Honest states only: loading / empty / couldn't-load / STALE (>1h old
   e1001.json) — never invented data. A failed refetch keeps last-good. */
(function () {
"use strict";
var REFETCH_MS = 300000;              /* 5 min, every page */
var DATA = "../data/";
var GH_API_DATA = "https://api.github.com/repos/ayaan40000/haulboard/contents/data";
var WX_URL = "https://api.open-meteo.com/v1/forecast?latitude=29.616&longitude=-95.557" +
  "&current=temperature_2m,apparent_temperature,is_day,weather_code,wind_speed_10m,wind_direction_10m" +
  "&hourly=temperature_2m,precipitation_probability,weather_code" +
  "&daily=weather_code,temperature_2m_max,temperature_2m_min,sunrise,sunset,precipitation_probability_max" +
  "&temperature_unit=fahrenheit&wind_speed_unit=mph&timezone=America%2FChicago" +
  "&forecast_days=5&forecast_hours=14";
/* Wishlist terms: public data/wishlist.json wins if published; these are
   the current terms from the local wishlist.json (okra pickles, hummus).
   essentials.json / inventory.json carry neither term, so no other
   public source exists today. Terms are config, not private data. */
var WISHLIST_FALLBACK = ["okra pickles", "hummus"];
var HALAL_STORES = { "Al Aqsa Bangla Bazaar": 1, "World Food Warehouse": 1,
  "Al Madina Supermarket": 1, "Meat Grinder Market": 1,
  "The Meat Grinder Market": 1 };

/* ---------------------------------------------------------- helpers */
function $(id) { return document.getElementById(id); }
function el(tag, cls, text) {
  var e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
function trunc(s, n) {
  s = String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  if (s.length <= n) return s;
  var c = s.slice(0, n), i = c.lastIndexOf(" ");
  return (i > 0 ? c.slice(0, i) : c).replace(/[ ,;:—\-·]+$/, "");
}
function money(v) {
  if (v == null || isNaN(v)) return "";
  return v !== Math.round(v) ? "$" + Number(v).toFixed(2)
                              : "$" + Math.round(v).toLocaleString("en-US");
}
var MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
var MONF = ["January","February","March","April","May","June","July",
            "August","September","October","November","December"];
var DOW = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
var DOWF = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"];

/* America/Chicago "now", regardless of the device/browser timezone. */
function ctParts() {
  var p = {}, fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Chicago", year: "numeric", month: "2-digit",
    day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    weekday: "short" });
  fmt.formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
  return { iso: p.year + "-" + p.month + "-" + p.day,
           year: +p.year, month: +p.month, day: +p.day,
           hour: +p.hour, minute: +p.minute, weekday: p.weekday };
}
function todayCT() { return ctParts().iso; }
function clockCT() {
  var c = ctParts(), h = c.hour % 12 || 12;
  return h + ":" + (c.minute < 10 ? "0" : "") + c.minute + " " +
         (c.hour >= 12 ? "PM" : "AM");
}
/* ISO date math on YYYY-MM-DD strings (UTC noon avoids DST edges). */
function dObj(iso) { return new Date(iso + "T12:00:00Z"); }
function isoOf(d) { return d.toISOString().slice(0, 10); }
function addDays(iso, n) { var d = dObj(iso); d.setUTCDate(d.getUTCDate() + n); return isoOf(d); }
function diffDays(a, b) { return Math.round((dObj(a) - dObj(b)) / 86400000); }
function dowOf(iso) { return dObj(iso).getUTCDay(); }
function fmtDate(iso) {                 /* "Dec 20" */
  if (!/^\d{4}-\d{2}-\d{2}/.test(String(iso || ""))) return String(iso || "");
  return MON[+iso.slice(5, 7) - 1] + " " + (+iso.slice(8, 10));
}
function fmtTimeHM(hm) {                /* "17:30" -> "5:30 PM" */
  var m = /^(\d{1,2}):(\d{2})/.exec(String(hm || ""));
  if (!m) return "";
  var h = +m[1];
  return (h % 12 || 12) + ":" + m[2] + " " + (h >= 12 ? "PM" : "AM");
}
/* Time label for a calendar event start ISO. Offset-aware values are
   converted to America/Chicago; naive values are taken literally. */
function eventTimeLabel(start, allDay) {
  if (allDay || !start || String(start).indexOf("T") < 0) return "";
  var s = String(start);
  if (/(Z|[+-]\d{2}:?\d{2})$/.test(s)) {
    var d = new Date(s);
    if (!isNaN(d)) return new Intl.DateTimeFormat("en-US", {
      timeZone: "America/Chicago", hour: "numeric", minute: "2-digit" }).format(d);
  }
  return fmtTimeHM(s.slice(11, 16));
}
function eventDateISO(start) {
  var s = String(start || "");
  if (/(Z|[+-]\d{2}:?\d{2})$/.test(s) && s.indexOf("T") > 0) {
    var d = new Date(s);
    if (!isNaN(d)) {
      var p = {}, fmt = new Intl.DateTimeFormat("en-CA", {
        timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit" });
      fmt.formatToParts(d).forEach(function (x) { p[x.type] = x.value; });
      return p.year + "-" + p.month + "-" + p.day;
    }
  }
  return s.slice(0, 10);
}

/* ------------------------------------------------------------ fetch */
/* Last-good cache: a failed refetch never blanks a working slide. */
var cache = {};   /* key -> {data, at:Date} */
function fetchJSON(url) {
  var u = url + (url.indexOf("?") < 0 ? "?" : "&") + "t=" + Date.now();
  return fetch(u, { cache: "no-store" }).then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status + " " + url);
    return r.json();
  });
}
/* Resolves {data, fresh} or null (never loaded). fresh=false = last-good. */
function load(key, url, validate) {
  return fetchJSON(url).then(function (d) {
    if (validate && !validate(d)) throw new Error("shape " + url);
    cache[key] = { data: d, at: new Date() };
    return { data: d, fresh: true };
  }).catch(function () {
    return cache[key] ? { data: cache[key].data, fresh: false } : null;
  });
}
function loadE1001() {
  return load("e1001", DATA + "e1001.json", function (d) {
    return d && Array.isArray(d.tasks) && Array.isArray(d.events);
  });
}
function loadPicks() {
  return load("picks", DATA + "family-events.json", function (d) {
    return Array.isArray(d) || (d && Array.isArray(d.picks));
  }).then(function (r) {
    if (!r) return null;
    var rows = Array.isArray(r.data) ? r.data : r.data.picks;
    return { data: pickRows(rows, todayCT()), fresh: r.fresh };
  });
}
function loadGrocery() {
  return load("grocery", DATA + "family-list.json", function (d) {
    return Array.isArray(d) || (d && Array.isArray(d.items));
  }).then(function (r) {
    if (!r) return null;
    var rows = Array.isArray(r.data) ? r.data : r.data.items;
    return { data: groceryItems(rows), fresh: r.fresh };
  });
}
function loadWeather() {
  return load("wx", WX_URL, function (d) { return d && d.current && d.daily; });
}
function loadPrices() {
  return load("prices", DATA + "prices.json", function (d) {
    return d && Array.isArray(d.stores) && Array.isArray(d.items) &&
           Array.isArray(d.prices);
  });
}

/* Dated-file discovery, FASTEST PATH FIRST: same-origin pointer file
   (data/coupons-latest.json / events-latest.json, updated each Friday
   run) -> GitHub Contents API listing of data/ (unauthenticated, slow,
   rate-limited — fallback only, never on the critical path: SenseCraft
   screenshots before a slow chain settles) -> probe the last 21 days.
   Discovery is cached 25 min; file contents refetch every 5 min. */
var discovered = {};   /* kind -> {file, at} */
function apiNewest(re) {
  return fetch(GH_API_DATA, { headers: { "Accept": "application/vnd.github+json" },
                              cache: "no-store" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(function (rows) {
      var names = (Array.isArray(rows) ? rows : [])
        .map(function (x) { return x && x.name; })
        .filter(function (n) { return n && re.test(n); }).sort();
      if (!names.length) throw new Error("none");
      return names[names.length - 1];
    });
}
function pointerFile(name) {
  return fetchJSON(DATA + name).then(function (d) {
    if (!d || !/^[\w.-]+\.json$/.test(String(d.file || ""))) throw new Error("ptr");
    return d.file;
  });
}
function probeRecent(prefix, days) {
  var today = todayCT(), chain = Promise.reject(new Error("start"));
  for (var i = 0; i <= days; i++) {
    (function (iso) {
      chain = chain.catch(function () {
        return fetchJSON(DATA + prefix + iso + ".json")
          .then(function (d) { return { file: prefix + iso + ".json", data: d }; });
      });
    })(addDays(today, -i));
  }
  return chain;
}
function discover(kind, re, pointer, prefix) {
  var hit = discovered[kind];
  if (hit && Date.now() - hit.at < 25 * 60000) return Promise.resolve(hit.file);
  var first = pointerFile(pointer)
    .catch(function () { return apiNewest(re); });
  return first.then(function (file) {
    discovered[kind] = { file: file, at: Date.now() };
    return file;
  }).catch(function () {
    return probeRecent(prefix, 21).then(function (r) {
      discovered[kind] = { file: r.file, at: Date.now() };
      cache[kind] = { data: r.data, at: new Date() };
      return r.file;
    });
  });
}
function loadCoupons() {
  return discover("coupons", /^coupons-deals-\d{4}-\d{2}-\d{2}\.json$/,
                  "coupons-latest.json", "coupons-deals-")
    .then(function (file) {
      return load("coupons", DATA + file, function (d) {
        return d && Array.isArray(d.deals);
      }).then(function (r) { if (r) r.file = file; return r; });
    }).catch(function () {
      return cache.coupons ? { data: cache.coupons.data, fresh: false } : null;
    });
}
function loadPublicEvents() {
  return discover("events", /^events-\d{4}-\d{2}-\d{2}\.json$/,
                  "events-latest.json", "events-")
    .then(function (file) {
      return load("events", DATA + file, function (d) {
        return d && Array.isArray(d.events);
      }).then(function (r) { if (r) r.file = file; return r; });
    }).catch(function () {
      return cache.events ? { data: cache.events.data, fresh: false } : null;
    });
}
function loadWishlistTerms() {
  return load("wishlist", DATA + "wishlist.json", function (d) {
    return Array.isArray(d) || (d && Array.isArray(d.terms));
  }).then(function (r) {
    if (!r) return WISHLIST_FALLBACK.slice();
    var rows = Array.isArray(r.data) ? r.data : r.data.terms;
    var terms = rows.filter(function (x) { return String(x || "").trim(); })
                    .map(String);
    return terms.length ? terms : WISHLIST_FALLBACK.slice();
  });
}

/* --------------------------------------- logic ports (generate.py) */
var REWRITES = [
  [/kroger\/goodrx/i, "Settlement session"],
  [/pay amex/i, "Pay Amex Gold"],
  [/lifetouch|izhaan.*photo|photo.*code/i, "Izhaan's photos"],
  [/archer kia|kia.*service/i, "Kia service"],
  [/equifax/i, "Equifax claim"],
  [/goodrx/i, "GoodRx claim"],
  [/kroger/i, "Kroger claim"],
  [/family dollar/i, "Family Dollar claim"],
  [/robinhood.*reconnect|reconnect.*robinhood/i, "Reconnect Robinhood"],
  [/icici/i, "ICICI forex deadline"],
  [/kobo/i, "Kobo battery arrives"],
  [/realpage/i, "RealPage claim"]
];
function shortTitle(title, limit) {
  var t = String(title || "").replace(/\s+/g, " ").trim()
    .replace(/^(Class-action settlements?:|Settlement session:?)\s*/i, "");
  if (t.length <= limit) return t;
  return t.slice(0, limit).replace(/\s+\S*$/, "").replace(/[ ,;:]+$/, "");
}
function headlineTitle(title, limit) {
  for (var i = 0; i < REWRITES.length; i++)
    if (REWRITES[i][0].test(title || "")) return REWRITES[i][1];
  return shortTitle(title, limit);
}
function moneyIn(text) {
  var m = /\$[\d,]+\.\d{2}|\$[\d,]+/.exec(text || "");
  return m ? m[0] : "";
}
function isRoutine(t) {
  return (t.tags || []).indexOf("system") >= 0;
}
function isHard(t) {
  var tags = t.tags || [];
  return (t.priority || 0) >= 5 || tags.indexOf("deadline") >= 0 ||
         tags.indexOf("money") >= 0 || tags.indexOf("settlement") >= 0;
}
function datedTasks(tasks) {
  return (tasks || []).filter(function (t) {
    return t && /^\d{4}-\d{2}-\d{2}$/.test(String(t.due || ""));
  }).slice().sort(function (a, b) {
    return a.due < b.due ? -1 : a.due > b.due ? 1 :
      String(a.dueTime || "99") < String(b.dueTime || "99") ? -1 : 1;
  });
}
/* Hard deadlines, today onward, soonest first (generate.py prep()). */
function deadlines(tasks, today) {
  return datedTasks(tasks).filter(function (t) {
    return isHard(t) && !isRoutine(t) && t.due >= today;
  }).map(function (t) {
    return { due: t.due, dueTime: t.dueTime || null,
             days: diffDays(t.due, today), allday: !t.dueTime,
             title: headlineTitle(t.title, 34), money: moneyIn(t.title),
             prio: t.priority || 0 };
  });
}
function eventsCal(events, today) {
  return (events || []).filter(function (e) { return e && e.title && e.start; })
    .map(function (e) {
      return { date: eventDateISO(e.start), allday: !!e.allDay,
               time: eventTimeLabel(e.start, e.allDay),
               title: shortTitle(String(e.title).replace(/'s birthday/i, " birthday"), 34) };
    }).filter(function (e) { return e.date >= today; })
    .sort(function (a, b) { return a.date < b.date ? -1 : a.date > b.date ? 1 : 0; });
}
/* Commitments: dated non-routine tasks + calendar events + ★ picks. */
function commitments(tasks, events, picks, today) {
  var out = [];
  datedTasks(tasks).forEach(function (t) {
    if (t.due < today || isRoutine(t)) return;
    out.push({ date: t.due, label: headlineTitle(t.title, 34),
               kind: isHard(t) ? "deadline" : "task",
               time: t.dueTime ? fmtTimeHM(t.dueTime) : "" });
  });
  eventsCal(events, today).forEach(function (e) {
    out.push({ date: e.date, label: e.title, kind: "event", time: e.time });
  });
  (picks || []).forEach(function (p) {
    out.push({ date: p.date, label: p.title, kind: "pick",
               time: String(p.time || "").split("-")[0].trim() });
  });
  out.sort(function (a, b) {
    return a.date < b.date ? -1 : a.date > b.date ? 1 :
      (a.time || "99") < (b.time || "99") ? -1 : 1;
  });
  return out;
}
function groceryItems(rows) {
  return (rows || []).filter(function (i) {
    return i && typeof i === "object" && !i.done && String(i.text || "").trim();
  }).slice().sort(function (a, b) {
    return String(a.addedAt || "9999") < String(b.addedAt || "9999") ? -1 : 1;
  });
}
function pickRows(rows, today) {
  return (rows || []).filter(function (p) {
    return p && typeof p === "object" && String(p.title || "").trim() &&
      /^\d{4}-\d{2}-\d{2}$/.test(String(p.date || "")) && p.date >= today;
  }).slice().sort(function (a, b) { return a.date < b.date ? -1 : 1; });
}
function nextFriday(today) {
  var d = addDays(today, (5 - dowOf(today) + 7) % 7);   /* Fri = dow 5 */
  return d > today ? d : addDays(today, 7);
}
/* Public Houston events: next 14 days, scored (verified/kids/free/near),
   top N re-sorted by date. Expired/started-today events hide. */
function publicEventRows(raw, today, limit) {
  var nowH = ctParts().hour * 60 + ctParts().minute, cands = [];
  (raw.events || []).forEach(function (e) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(e.date || ""))) return;
    if (e.date < today || e.date > addDays(today, 14)) return;
    var start = String(e.time || "").split("-")[0].trim();
    if (e.date === today) {
      var m = /^(\d{1,2}):(\d{2})\s*(AM|PM)$/i.exec(start);
      if (m) {
        var mins = ((+m[1] % 12) + (/pm/i.test(m[3]) ? 12 : 0)) * 60 + (+m[2]);
        if (mins <= nowH) return;
      }
    }
    var score = e.verified ? 3 : 0, ages = String(e.ages || "").toLowerCase();
    if (ages.indexOf("kid") >= 0 || ages.indexOf("preschool") >= 0) score += 2;
    if (/^free/i.test(e.cost || "")) score += 1;
    if ((e.drive_minutes == null ? 99 : e.drive_minutes) <= 15) score += 1;
    cands.push({ score: score, date: e.date, e: e });
  });
  cands.sort(function (a, b) {
    return b.score - a.score || (a.date < b.date ? -1 : 1);
  });
  var picked = cands.slice(0, limit).sort(function (a, b) {
    return a.date < b.date ? -1 : 1;
  });
  var rows = picked.map(function (c) {
    var e = c.e, name = String(e.name || "").replace(/\s*\([^)]*\)\s*$/, "");
    if (name.length > 38) {
      var seps = [" at ", " - ", ": "];
      for (var i = 0; i < seps.length; i++)
        if (name.indexOf(seps[i]) >= 0) { name = name.split(seps[i])[0]; break; }
    }
    var cost = e.cost || "";
    if (/^free/i.test(cost)) cost = "Free";
    else { var mm = /\$[\d.]+/.exec(cost); cost = mm ? mm[0] + "+" : ""; }
    var venue = trunc(String(e.venue || "").replace(/\s*\([^)]*\)/g, "")
      .replace("Houston Museum of Natural Science", "HMNS")
      .replace("Children's Museum Houston", "Children's Museum")
      .replace(/ Library/g, " Lib.").replace(/University/g, "Univ.")
      .replace(/Memorial/g, "Mem.").replace(/Branch/g, "Br."), 26);
    var sub = [venue, e.drive_minutes ? e.drive_minutes + " min" : "", cost]
      .filter(Boolean).join(" · ");
    return { left: DOW[dowOf(c.date)].toUpperCase(), left2: String(+c.date.slice(8, 10)),
             title: trunc(name, 31), sub: sub,
             right: String(e.time || "").split("-")[0].trim(),
             right2: fmtDate(c.date), tag: e.verified ? "" : "?" };
  });
  return { rows: rows,
           stamp: "HaulBoard events · as of " + fmtDate(raw.as_of),
           note: "Next 14 days, family picks · ? = unverified, check first" };
}
function validDeals(raw, today) {
  return (raw.deals || []).filter(function (d) {
    return String(d.valid_to || "") >= today;   /* expired hide client-side */
  });
}
function dealTitle(t) {
  return String(t || "").replace(/^Txfrugalfinds( H-E-B BOGO)?:\s*/, "")
    .replace(/^2 x /, "BOGO 2× ");
}
/* Couponing ranked by $ saved vs shelf; pay → back → net in the sub. */
function couponRows(raw, today, limit) {
  var deals = raw.deals || [], valid = validDeals(raw, today);
  function savings(d) {
    return (d.shelf_total != null && d.net != null) ? d.shelf_total - d.net : -1;
  }
  var ranked = valid.filter(function (d) { return savings(d) > 0; })
    .sort(function (a, b) {
      return savings(b) - savings(a) || ((a.net == null ? 999 : a.net) -
                                         (b.net == null ? 999 : b.net));
    });
  var rows = ranked.slice(0, limit).map(function (d) {
    var title = dealTitle(d.title).split(" - expires")[0]
      .split(", pay $")[0].split(" select")[0];
    var back = d.get_back ? " · back " + money(d.get_back) : "";
    return { left: "SAVE", left2: money(Math.round(savings(d) * 100) / 100),
             title: trunc(title, 31),
             sub: d.store + " · pay " + money(d.pay) + back + " · ends " +
                  DOW[dowOf(d.valid_to)] + " " + (+d.valid_to.slice(8, 10)),
             right: money(d.net), right2: "net", tag: d.verified ? "" : "?" };
  });
  return { rows: rows,
           stamp: "HaulBoard coupons · week of " + fmtDate(raw.week),
           note: valid.length + " of " + deals.length + " deals still valid · " +
                 "next refresh Fri " + fmtDate(nextFriday(today)) +
                 " · ? = unverified" };
}
function meatRow(r, live) {
  var name = String(r.item).replace(", per lb", "").replace(", boneless", " (boneless)");
  name = name.charAt(0).toUpperCase() + name.slice(1);
  return { left: money(r.price_per_unit), left2: "per lb",
           title: trunc(name, 31), sub: r.store,
           right: live ? "LIVE" : fmtDate(r.valid_from) + "–" + fmtDate(r.valid_to),
           right2: live ? "thru " + fmtDate(r.valid_to) : "last flyer", tag: "" };
}
/* Halal meat/fish: LIVE flyer rows first (fish-each grouped), then
   last-flyer rows from the past 14 days, cheapest first, ≤2/store. */
function meatRows(raw, today, limit) {
  var stores = {}, items = {};
  raw.stores.forEach(function (s) { stores[s.id] = s.name; });
  raw.items.forEach(function (i) { items[i.id] = i; });
  var all = [];
  raw.prices.forEach(function (pr) {
    var it = items[pr.item_id] || {}, store = stores[pr.store_id] || "";
    if (!HALAL_STORES[store]) return;
    if (it.category !== "meat" && it.category !== "fish") return;
    if (!it.name || it.name.indexOf("40 lb") >= 0 ||
        it.name.indexOf("free with") >= 0) return;
    var r = {}; for (var k in pr) r[k] = pr[k];
    r.item = it.name; r.basis = it.basis;
    r.store = store.replace("The Meat Grinder", "Meat Grinder");
    all.push(r);
  });
  var rows = [], usedStores = {};
  var current = all.filter(function (r) { return String(r.valid_to || "") >= today; });
  var fish = current.filter(function (r) { return r.basis === "each"; });
  if (fish.length) {
    var species = [];
    fish.forEach(function (r) {
      var s = r.item.replace(" fish", "");
      if (species.indexOf(s) < 0) species.push(s);
    });
    species.sort();
    var r0 = fish[0];
    rows.push({ left: money(r0.price), left2: "each, from",
      title: "Fish: " + species.slice(0, 3).join(", ") +
             (species.length > 3 ? " +" + (species.length - 3) + " more" : ""),
      sub: r0.store, right: "LIVE", right2: "thru " + fmtDate(r0.valid_to), tag: "" });
    usedStores[r0.store] = 1;
  }
  current.forEach(function (r) { if (r.basis !== "each") rows.push(meatRow(r, true)); });
  var recent = all.filter(function (r) {
    return r.valid_to && r.valid_to >= addDays(today, -14) &&
           r.valid_to < today && r.basis === "lb";
  }).sort(function (a, b) {
    return (a.price_per_unit == null ? 999 : a.price_per_unit) -
           (b.price_per_unit == null ? 999 : b.price_per_unit);
  });
  var seen = {};
  for (var i = 0; i < recent.length && rows.length < limit; i++) {
    var r2 = recent[i], fam = r2.item.split(",")[0];
    if (seen[fam] || r2.item.indexOf("fish") >= 0) continue;
    if ((usedStores[r2.store] || 0) >= 2) continue;
    seen[fam] = 1; usedStores[r2.store] = (usedStores[r2.store] || 0) + 1;
    rows.push(meatRow(r2, false));
  }
  var captured = all.reduce(function (m, r) {
    return String(r.captured_on || "") > m ? String(r.captured_on) : m;
  }, "");
  var shown = rows.slice(0, limit);
  var liveN = shown.filter(function (r) { return r.right === "LIVE"; }).length;
  return { rows: shown,
           stamp: "HaulBoard prices · captured " + fmtDate(captured),
           note: liveN === shown.length ? "All shown are live flyer prices"
                 : "LIVE = current flyer · dated rows = last flyer, not live" };
}
/* Valid deals expiring soonest (use-it-or-lose-it). */
function expiringRows(raw, today, limit) {
  var deals = validDeals(raw, today).sort(function (a, b) {
    return a.valid_to < b.valid_to ? -1 : a.valid_to > b.valid_to ? 1 :
      (a.verified ? 0 : 1) - (b.verified ? 0 : 1);
  });
  var rows = deals.slice(0, limit).map(function (d) {
    var title = dealTitle(d.title).split(" - expires")[0];
    var free = /free/i.test(title) && d.pay == null;
    return { left: DOW[dowOf(d.valid_to)].toUpperCase(),
             left2: String(+d.valid_to.slice(8, 10)),
             title: trunc(title, 34),
             sub: d.store + (d.pay != null ? " · pay " + money(d.pay) : ""),
             right: free ? "FREE" : (money(d.net) || "—"),
             right2: free ? "item" : (d.net != null ? "net" : ""),
             tag: d.verified ? "" : "?" };
  });
  var soon = deals.filter(function (d) {
    return d.valid_to <= addDays(today, 5);
  }).length;
  return { rows: rows,
           stamp: "HaulBoard coupons · week of " + fmtDate(raw.week),
           note: soon + " valid deals end within 5 days · ? = unverified" };
}
/* Wishlist terms vs valid deals + last tracked price. Honest no-hit. */
function wishlistCheck(terms, couponsRaw, pricesRaw, today) {
  var valid = couponsRaw ? validDeals(couponsRaw, today) : [];
  var stores = {}, items = {};
  if (pricesRaw) {
    pricesRaw.stores.forEach(function (s) { stores[s.id] = s.name; });
    pricesRaw.items.forEach(function (i) { items[i.id] = i; });
  }
  return terms.map(function (term) {
    var words = String(term).toLowerCase().split(/\W+/)
      .filter(function (w) { return w.length > 2; });
    var hits = words.length ? valid.filter(function (d) {
      return String(d.title || "").toLowerCase().indexOf(words[0]) >= 0;
    }) : [];
    var tracked = null;
    if (pricesRaw && words.length) {
      var cands = pricesRaw.prices.filter(function (pr) {
        var it = items[pr.item_id];
        return it && it.name.toLowerCase().indexOf(words[0]) >= 0;
      });
      if (cands.length) {
        var pr = cands.reduce(function (a, b) {
          return String(b.captured_on || "") > String(a.captured_on || "") ? b : a;
        });
        tracked = { price: pr.price_per_unit != null ? pr.price_per_unit : pr.price,
                    basis: items[pr.item_id].basis,
                    store: stores[pr.store_id] || "",
                    captured: pr.captured_on, valid_to: pr.valid_to };
      }
    }
    return { term: String(term), hits: hits.slice(0, 2), tracked: tracked };
  });
}
var WMO = {0:"Clear",1:"Mostly clear",2:"Partly cloudy",3:"Overcast",45:"Fog",
  48:"Fog",51:"Drizzle",53:"Drizzle",55:"Drizzle",56:"Freezing drizzle",
  57:"Freezing drizzle",61:"Rain",63:"Rain",65:"Heavy rain",66:"Freezing rain",
  67:"Freezing rain",71:"Snow",73:"Snow",75:"Heavy snow",77:"Snow",
  80:"Rain showers",81:"Rain showers",82:"Violent showers",85:"Snow showers",
  86:"Snow showers",95:"Thunderstorm",96:"Thunderstorm, hail",
  99:"Thunderstorm, hail"};
function wxLabel(code, isDay) {
  if (code === 0 && !isDay) return "Clear night";
  return WMO[code] || "—";
}

/* -------------------------------------------------------- rendering */
function leftPair(r) {
  if (r.left === "SAVE") return [r.left2, "saved"];
  if (DOW.map(function (d) { return d.toUpperCase(); }).indexOf(r.left) >= 0)
    return [r.left2, r.left];
  return [r.left, r.left2];
}
function rowCard(r, cls, titleN, subN) {
  var pair = leftPair(r), card = el("div", cls);
  var lv = el("div", "lv");
  lv.appendChild(el("div", "big", pair[0]));
  lv.appendChild(el("div", "small", pair[1]));
  card.appendChild(lv);
  var lt = el("div", "lt", trunc(r.title, r.tag ? titleN - 3 : titleN));
  if (r.tag) lt.appendChild(el("span", "tag", r.tag));
  card.appendChild(lt);
  card.appendChild(el("div", "ls", trunc(r.sub, subN)));
  var rv = el("div", "rv");
  rv.appendChild(el("div", "big", r.right));
  rv.appendChild(el("div", "small", r.right2));
  card.appendChild(rv);
  return card;
}
function emptyBox(msg, sub) {
  var d = el("div", "empty", msg);
  if (sub) d.appendChild(el("small", null, sub));
  return d;
}
function loadFailBox(what) {
  return emptyBox("Couldn't load " + what + " just now.",
                  "Retrying every 5 minutes.");
}
/* Stamp line: data-as-of + honest STALE / couldn't-refresh warnings.
   e1001.json generatedAt older than 1h = STALE (dark pill). */
function e1001Stamp(r) {
  if (!r) return { text: "Couldn't load ledger data", stale: true };
  var gen = r.data.generatedAt ? new Date(r.data.generatedAt) : null;
  var when = gen && !isNaN(gen)
    ? new Intl.DateTimeFormat("en-US", { timeZone: "America/Chicago",
        month: "short", day: "numeric", hour: "numeric",
        minute: "2-digit" }).format(gen)
    : "unknown time";
  var ageH = gen && !isNaN(gen) ? (Date.now() - gen.getTime()) / 3600000 : 99;
  var stale = ageH > 1;
  var text = "Data as of " + when + " CT";
  if (!r.fresh) text += " · couldn't refresh";
  return { text: text, stale: stale };
}
function setStamp(id, info) {
  var s = $(id); if (!s) return;
  s.innerHTML = "";
  if (info.stale) s.appendChild(el("span", "stalepill", "STALE"));
  s.appendChild(document.createTextNode(info.text));
}
function setText(id, text) { var e = $(id); if (e) e.textContent = text; }

function renderGroceryBox(box, items) {
  var max = +box.getAttribute("data-max") || 5;
  box.innerHTML = "";
  if (!items.length) {
    box.appendChild(el("div", "gempty",
      "List is empty — scan to add the first item."));
    return;
  }
  var shown = items.length <= max ? items : items.slice(0, max - 1);
  shown.forEach(function (i) {
    var row = el("div", "grow");
    row.appendChild(el("span", "gbox"));
    row.appendChild(el("span", "gtext", trunc(i.text,
      max <= 5 ? (String(i.qty || "").trim() ? 17 : 22) : 34)));
    if (String(i.qty || "").trim())
      row.appendChild(el("span", "gqty", trunc(i.qty, 8)));
    if (String(i.addedBy || "").trim())
      row.appendChild(el("span", "gby", trunc(i.addedBy, 10)));
    box.appendChild(row);
  });
  if (items.length > max)
    box.appendChild(el("div", "gmore",
      "+" + (items.length - max + 1) + " more on the phone"));
}
function renderGrocery(r) {
  document.querySelectorAll(".grocery-box").forEach(function (box) {
    if (!r) {
      box.innerHTML = "";
      box.appendChild(el("div", "gempty",
        "Couldn't load the list just now — scan the QR to view or add."));
    } else renderGroceryBox(box, r.data);
  });
  document.querySelectorAll(".grocery-count").forEach(function (c) {
    c.textContent = r && r.data.length ? r.data.length + " open" : "";
  });
  document.querySelectorAll(".grocery-stamp").forEach(function (s) {
    s.textContent = r ? (r.fresh ? "updated " + clockCT()
                                 : "couldn't refresh") : "";
  });
}
function renderPicksCard(r) {
  var box = $("picks-list"); if (!box) return;
  box.innerHTML = "";
  if (!r) {
    box.appendChild(el("div", "pempty", "Couldn't load picks just now."));
    return;
  }
  if (!r.data.length) {
    box.appendChild(el("div", "pempty",
      "No picks yet — pick events on the family page (QR on the HaulBoard slide)."));
    return;
  }
  r.data.slice(0, 2).forEach(function (p) {
    var row = el("div", "prow");
    row.appendChild(el("div", "pdate",
      DOW[dowOf(p.date)] + " " + fmtDate(p.date)));
    row.appendChild(el("div", "ptitle", "★ " + trunc(p.title, 23)));
    var sub = [trunc(p.venue || "", 24),
               String(p.time || "").split("-")[0].trim()]
      .filter(Boolean).join(" · ");
    if (sub) row.appendChild(el("div", "psub", sub));
    box.appendChild(row);
  });
  if (r.data.length > 2)
    box.appendChild(el("div", "pmore", "+" + (r.data.length - 2) + " more picked"));
}
function whenLabel(it, today) {
  if (it.days === 0)
    return (!it.allday && +String(it.dueTime).slice(0, 2) >= 17) ? "Tonight" : "Today";
  if (it.days === 1) return "Tomorrow";
  return DOWF[dowOf(it.due)];
}
function dateLabel(it) {
  var s = DOW[dowOf(it.due)] + " " + fmtDate(it.due);
  if (!it.allday) s += " · " + fmtTimeHM(it.dueTime);
  return s;
}

/* ------------------------------------------------------------- pages */
function pageToday() {
  var c = ctParts(), today = c.iso;
  setText("today-date", DOWF[dowOf(today)] + ", " + MONF[c.month - 1] + " " +
          c.day + " · " + clockCT() + " CT");
  setText("today-greet", (c.hour >= 17 ? "Good evening" :
          c.hour < 12 ? "Good morning" : "Good afternoon") + ",");
  loadWeather().then(function (r) {
    if (!r) { setText("wx-cond", "Weather unavailable"); return; }
    var cur = r.data.current, day = r.data.daily;
    setText("wx-temp", Math.round(cur.temperature_2m) + "°");
    setText("wx-cond", wxLabel(cur.weather_code, cur.is_day));
    setText("wx-hilo", "H " + Math.round(day.temperature_2m_max[0]) +
            "° · L " + Math.round(day.temperature_2m_min[0]) + "°");
  });
  loadE1001().then(function (r) {
    var hero = $("hero"), next = $("next2");
    var stamp = e1001Stamp(r);
    setText("today-stale", stamp.stale ? "STALE — " + stamp.text : stamp.text);
    hero.innerHTML = ""; next.innerHTML = "";
    if (!r) {
      hero.appendChild(el("span", "pill light", "Offline"));
      hero.appendChild(el("span", "herotitle", "Couldn't load the ledger"));
      hero.appendChild(el("div", "herosub", "Retrying every 5 minutes."));
      return;
    }
    var dls = deadlines(r.data.tasks, today);
    var h = dls[0];
    if (h) {
      hero.appendChild(el("span", "pill light",
        whenLabel(h, today) + (h.allday ? "" : " · " + fmtTimeHM(h.dueTime))));
      hero.appendChild(el("span", "herotitle", trunc(h.title, 27)));
      hero.appendChild(el("div", "herosub",
        "Next up. Everything else can wait."));
    } else {
      hero.appendChild(el("span", "pill light", "Clear"));
      hero.appendChild(el("span", "herotitle", "No hard deadlines"));
      hero.appendChild(el("div", "herosub", "The ledger is quiet."));
    }
    dls.slice(1, 3).forEach(function (it, i) {
      var card = el("div", "card nextcard");
      card.style.left = (26 + i * 374) + "px";
      card.appendChild(el("div", "lab", whenLabel(it, today) +
        (it.allday ? "" : " · " + fmtTimeHM(it.dueTime))));
      card.appendChild(el("div", "nexttitle", trunc(it.title, 30)));
      if (it.money) card.appendChild(el("div", "nextmoney", it.money));
      next.appendChild(card);
    });
  });
}
function pageDeadlines() {
  var today = todayCT();
  loadE1001().then(function (r) {
    setStamp("stamp", e1001Stamp(r));
    var list = $("list"); list.innerHTML = "";
    if (!r) { list.appendChild(loadFailBox("deadlines")); return; }
    var dls = deadlines(r.data.tasks, today).slice(0, 5);
    if (!dls.length) {
      list.appendChild(emptyBox("No hard deadlines ahead.",
                                "TickTick ledger is clear."));
      return;
    }
    dls.forEach(function (it) {
      var card = el("div", "lcard");
      var dup = it.money && it.title.indexOf(it.money) >= 0;
      var lt = el("div", "lt dl-title",
                  dup ? trunc(it.title, 40)
                      : trunc(it.title, it.money ? 36 - it.money.length : 40) +
                        (it.money ? " · " + it.money : ""));
      card.appendChild(lt);
      card.appendChild(el("div", "ls dl-sub", dateLabel(it)));
      var count = el("div", "count" + (it.days <= 2 ? " hot" : ""));
      count.appendChild(el("div", "n", String(it.days)));
      count.appendChild(el("div", "u",
        it.days === 0 ? "TODAY" : it.days === 1 ? "DAY" : "DAYS"));
      card.appendChild(count);
      list.appendChild(card);
    });
  });
}
function pageEvents() {
  var today = todayCT();
  loadPublicEvents().then(function (r) {
    var box = $("ev-list"); box.innerHTML = "";
    if (!r) {
      box.appendChild(loadFailBox("Houston events"));
      setText("stamp", "Events unavailable");
      return;
    }
    var out = publicEventRows(r.data, today, 4);
    setText("stamp", out.stamp + (r.fresh ? "" : " · couldn't refresh"));
    if (!out.rows.length) {
      var e = emptyBox("No family events in the next 14 days.",
                       "Next HaulBoard events refresh Friday.");
      e.style.marginTop = "0";
      box.appendChild(e);
      return;
    }
    out.rows.forEach(function (row) {
      box.appendChild(rowCard(row, "lcard evcard", 27, 34));
    });
  });
  loadPicks().then(renderPicksCard);
  loadE1001().then(function (r) {
    var box = $("cal-list"); box.innerHTML = "";
    if (!r) {
      box.appendChild(el("div", "calempty", "Couldn't load the calendar."));
      return;
    }
    var evs = eventsCal(r.data.events, today).slice(0, 3);
    if (!evs.length) {
      box.appendChild(el("div", "calempty",
        "Nothing on the family calendar this week."));
      return;
    }
    evs.forEach(function (e) {
      var when = DOW[dowOf(e.date)] + " " + (+e.date.slice(8, 10)) +
                 (e.time ? " · " + e.time : "");
      var row = el("div", "calrow");
      row.appendChild(el("b", null, when));
      row.appendChild(document.createTextNode(" · " +
        trunc(e.title.replace(/ birthday/g, " bday"), 12)));
      box.appendChild(row);
    });
  });
}
function pageCalendar() {
  var c = ctParts(), today = c.iso;
  setText("cal-title", MONF[c.month - 1] + " " + c.year);
  Promise.all([loadE1001(), loadPicks()]).then(function (res) {
    var r = res[0], picks = res[1] ? res[1].data : [];
    setStamp("stamp", e1001Stamp(r));
    var commits = r ? commitments(r.data.tasks, r.data.events, picks, today) : [];
    var marks = {};
    commits.forEach(function (cm) {
      marks[cm.date] = marks[cm.date] || {};
      marks[cm.date][cm.kind] = 1;
    });
    var grid = $("cal-grid"); grid.innerHTML = "";
    ["SUN","MON","TUE","WED","THU","FRI","SAT"].forEach(function (d) {
      grid.appendChild(el("span", "caldow", d));
    });
    var first = c.year + "-" + (c.month < 10 ? "0" : "") + c.month + "-01";
    var start = addDays(first, -dowOf(first));
    var daysInMonth = new Date(Date.UTC(c.year, c.month, 0)).getUTCDate();
    var weeks = Math.ceil((dowOf(first) + daysInMonth) / 7);
    grid.className = "calgrid" + (weeks > 5 ? " six" : "");
    for (var i = 0; i < weeks * 7; i++) {
      var iso = addDays(start, i);
      if (+iso.slice(5, 7) !== c.month) {
        grid.appendChild(el("span", "calcell blank"));
        continue;
      }
      var cell = el("span", "calcell" +
        (iso === today ? " today" : iso < today ? " past" : ""));
      cell.setAttribute("data-date", iso);
      cell.appendChild(el("div", "dnum", String(+iso.slice(8, 10))));
      var mk = "", kinds = marks[iso] || {};
      if (kinds.deadline || kinds.task) mk += "■";
      if (kinds.event) mk += "●";
      var mkEl = el("div", "marks", mk);
      if (kinds.pick) mkEl.appendChild(el("span", "pickstar", "★"));
      cell.appendChild(mkEl);
      grid.appendChild(cell);
    }
    var list = $("commit-list"); list.innerHTML = "";
    if (!r && !picks.length) {
      list.appendChild(el("div", "calempty", "Couldn't load commitments."));
      return;
    }
    if (!commits.length) {
      list.appendChild(el("div", "calempty", "No commitments ahead."));
      return;
    }
    var TAG = { deadline: "DUE", task: "TASK", event: "CAL", pick: "★ PICK" };
    commits.slice(0, 6).forEach(function (cm) {
      var row = el("div", "crow" + (cm.kind === "pick" ? " crow-pick" : ""));
      row.appendChild(el("span", "cdate",
        DOW[dowOf(cm.date)] + " " + fmtDate(cm.date)));
      row.appendChild(el("span", "ctag", TAG[cm.kind] || ""));
      row.appendChild(el("div", "clabel",
        trunc(cm.label, cm.time ? 21 - cm.time.length : 25) +
        (cm.time ? " · " + cm.time : "")));
      list.appendChild(row);
    });
  });
}
function pageLookahead() {
  var today = todayCT();
  Promise.all([loadE1001(), loadPicks(), loadWeather()]).then(function (res) {
    var r = res[0], picks = res[1] ? res[1].data : [], wx = res[2];
    setStamp("stamp", e1001Stamp(r));
    var commits = r ? commitments(r.data.tasks, r.data.events, [], today) : [];
    var box = $("la-cols"); box.innerHTML = "";
    for (var i = 0; i < 5; i++) {
      var iso = addDays(today, i);
      var col = el("div", "lacol" + (i === 0 ? " today" : ""));
      col.appendChild(el("div", "ladate",
        DOW[dowOf(iso)] + (i === 0 ? " · today" : "")));
      col.appendChild(el("div", "lanum", String(+iso.slice(8, 10))));
      var wxline = "";
      if (wx && wx.data.daily && wx.data.daily.time) {
        var di = wx.data.daily.time.indexOf(iso);
        if (di >= 0) wxline = Math.round(wx.data.daily.temperature_2m_max[di]) +
          "°/" + Math.round(wx.data.daily.temperature_2m_min[di]) + "° · " +
          wxLabel(wx.data.daily.weather_code[di], 1);
      }
      col.appendChild(el("div", "lawx", wxline));
      var items = commits.filter(function (cm) { return cm.date === iso; });
      var dayPicks = picks.filter(function (p) { return p.date === iso; });
      if (!r && !dayPicks.length) {
        col.appendChild(el("div", "laempty", "Couldn't load."));
      } else if (!items.length && !dayPicks.length) {
        col.appendChild(el("div", "laempty", "Nothing due."));
      }
      items.slice(0, 4).forEach(function (cm) {
        var row = el("div", "laitem",
          (cm.kind === "event" ? "● " : "■ "));
        row.appendChild(el("b", null, trunc(cm.label, 26)));
        if (cm.time) {
          row.appendChild(document.createElement("br"));
          row.appendChild(document.createTextNode(cm.time));
        }
        col.appendChild(row);
      });
      if (items.length > 4)
        col.appendChild(el("div", "laempty", "+" + (items.length - 4) + " more"));
      dayPicks.slice(0, 2).forEach(function (p) {
        col.appendChild(el("div", "lapick", "★ " + trunc(p.title, 26)));
      });
      box.appendChild(col);
    }
  });
}
function dealSection(listId, labId, out, fresh, emptyMsg, titleN, subN) {
  var box = $(listId); if (!box) return;
  box.innerHTML = "";
  if (!out) {
    box.appendChild(el("div", "gempty", emptyMsg));
    if (labId) setText(labId, "");
    return;
  }
  if (!out.rows.length)
    box.appendChild(el("div", "gempty", emptyMsg));
  out.rows.forEach(function (row) {
    box.appendChild(rowCard(row,
      "lcard deal" + (row.right === "LIVE" ? " hot" : ""), titleN || 22, subN || 36));
  });
}
function pageHaulboard() {
  var today = todayCT();
  loadCoupons().then(function (r) {
    var out = r ? couponRows(r.data, today, 6) : null;
    dealSection("coupon-list", null, out, r && r.fresh,
                r ? "No valid coupon deals right now."
                  : "Couldn't load coupon deals just now.", 27, 40);
    setText("coupon-lab", out
      ? "· " + out.stamp.replace("HaulBoard coupons · ", "")
                 .replace("week of ", "wk ") + " · " +
        out.note.split(" · ")[0].replace(" deals still", "") +
        " · ? unverified" + (r.fresh ? "" : " · couldn't refresh")
      : "");
  });
  loadPrices().then(function (r) {
    var out = r ? meatRows(r.data, today, 3) : null;
    dealSection("meat-list", null, out, r && r.fresh,
                r ? "No halal meat prices on file."
                  : "Couldn't load meat prices just now.", 27, 40);
    setText("meat-lab", out
      ? "· " + out.stamp.replace("HaulBoard prices · ", "") + " · " +
        out.note + (r.fresh ? "" : " · couldn't refresh")
      : "");
  });
  loadGrocery().then(renderGrocery);
}
function list5Page(loadFn, rowsFn, emptyMsg, what) {
  var today = todayCT();
  loadFn().then(function (r) {
    var list = $("list"); list.innerHTML = "";
    if (!r) {
      setText("stamp", "Couldn't refresh — retrying every 5 min");
      list.appendChild(loadFailBox(what));
      return;
    }
    var out = rowsFn(r.data, today, 5);
    setText("stamp", out.stamp + (r.fresh ? "" : " · couldn't refresh"));
    if (!out.rows.length) {
      list.appendChild(emptyBox(emptyMsg, out.note));
      return;
    }
    out.rows.forEach(function (row) {
      list.appendChild(rowCard(row,
        "lcard" + (row.right === "LIVE" ? " hot" : ""), 32, 46));
    });
  });
}
function pageCouponing() {
  list5Page(loadCoupons, couponRows, "No valid coupon deals right now.",
            "coupon deals");
}
function pageMeat() {
  list5Page(loadPrices, meatRows, "No halal meat prices on file.",
            "meat prices");
}
function pageGrocery() { loadGrocery().then(renderGrocery); }
function renderWish(checks, checking) {
  var wish = $("wish-list"); wish.innerHTML = "";
  if (!checks.length)
    wish.appendChild(el("div", "wishsub", "Wishlist is empty."));
  checks.forEach(function (w) {
    var row = el("div", "wishrow");
    var title = w.term.replace(/\b\w/g, function (ch) {
      return ch.toUpperCase();
    });
    row.appendChild(el("div", "wishtitle", title));
    var sub;
    if (checking) sub = "Checking this week's deals\u2026";
    else if (w.hits.length) sub = "Deal hit: " + trunc(w.hits[0].title, 40);
    else if (w.tracked) {
      var t = w.tracked;
      sub = "No deal this week. Last tracked " + money(t.price) +
        (t.basis ? "/" + t.basis : "") + " at " + t.store +
        ", captured " + fmtDate(t.captured) +
        (t.valid_to ? " (flyer ended " + fmtDate(t.valid_to) + ")" : "") + ".";
    } else if (w.unchecked) sub = "Couldn't check just now.";
    else sub = "No deal this week, nothing tracked yet.";
    row.appendChild(el("div", "wishsub", sub));
    wish.appendChild(row);
  });
}
function pageExpiring() {
  var today = todayCT();
  /* Never gate the whole slide on the slowest fetch (SenseCraft
     screenshots early): wishlist terms render immediately from the
     local fallback, the expiring list renders as soon as coupons
     land, and the wishlist verdict fills in when coupons + prices
     (1 MB, only needed for last-tracked price) settle. */
  renderWish(WISHLIST_FALLBACK.map(function (t) {
    return { term: t, hits: [], tracked: null };
  }), true);
  var cr, pr, terms, settled = 0;
  function wishVerdict() {
    if (++settled < 3) return;
    var checks = wishlistCheck(terms, cr ? cr.data : null,
                               pr ? pr.data : null, today);
    if (!cr && !pr) checks.forEach(function (w) { w.unchecked = true; });
    renderWish(checks, false);
  }
  loadCoupons().then(function (r) {
    cr = r;
    var box = $("exp-list"); box.innerHTML = "";
    if (!cr) {
      setText("stamp", "Couldn't refresh \u2014 retrying every 5 min");
      box.appendChild(el("div", "gempty",
        "Couldn't load coupon deals just now."));
    } else {
      var out = expiringRows(cr.data, today, 5);
      setText("stamp", out.stamp + (cr.fresh ? "" : " \u00b7 couldn't refresh"));
      setText("note", out.note);
      if (!out.rows.length)
        box.appendChild(el("div", "gempty", "Nothing expiring soon."));
      out.rows.forEach(function (row) {
        box.appendChild(rowCard(row, "lcard deal", 22, 36));
      });
    }
    wishVerdict();
  });
  loadPrices().then(function (r) { pr = r; wishVerdict(); });
  loadWishlistTerms().then(function (t) { terms = t; wishVerdict(); });
}
function pageWeather() {
  var today = todayCT();
  loadWeather().then(function (r) {
    var hours = $("wx-hours"), days = $("wx-days");
    if (!r) {
      setText("wx-cond", "unavailable");
      setText("wx-stamp", "couldn't load weather — retrying every 5 min");
      hours.innerHTML = ""; days.innerHTML = "";
      return;
    }
    var cur = r.data.current, day = r.data.daily, hr = r.data.hourly;
    setText("wx-cond", wxLabel(cur.weather_code, cur.is_day));
    setText("wx-temp", Math.round(cur.temperature_2m) + "°");
    setText("wx-feels", Math.round(cur.apparent_temperature) + "°");
    setText("wx-hilo", "H " + Math.round(day.temperature_2m_max[0]) +
            "° · L " + Math.round(day.temperature_2m_min[0]) + "°");
    if (day.sunset && day.sunset[0])
      setText("wx-sunset", fmtTimeHM(day.sunset[0].slice(11, 16)));
    setText("wx-stamp", (r.fresh ? "Live weather " : "Weather as of ") +
            clockCT() + " CT" + (r.fresh ? "" : " · couldn't refresh"));
    /* hourly strip: next 6 hours (America/Chicago keys from Open-Meteo) */
    hours.innerHTML = "";
    if (hr && hr.time) {
      var c = ctParts();
      var key = c.iso + "T" + (c.hour < 10 ? "0" : "") + c.hour;
      var start = 0;
      while (start < hr.time.length && hr.time[start].slice(0, 13) < key) start++;
      for (var i = start; i < Math.min(start + 6, hr.time.length); i++) {
        var hh = +hr.time[i].slice(11, 13);
        var box = el("div", "hour");
        box.appendChild(el("div", "h",
          (hh % 12 || 12) + " " + (hh < 12 ? "AM" : "PM")));
        box.appendChild(el("div", "t", Math.round(hr.temperature_2m[i]) + "°"));
        box.appendChild(el("div", "c",
          wxLabel(hr.weather_code[i], hh >= 7 && hh < 18 ? 1 : 0)
            .replace(" night", "")));
        hours.appendChild(box);
      }
    }
    /* 5-day strip; mark = next deadline/family event that day, else cond.
       Filled after e1001 loads (below); condition is the honest default. */
    days.innerHTML = "";
    var dayEls = [];
    (day.time || []).slice(0, 5).forEach(function (iso, i) {
      var box = el("div", "day" + (iso === today ? " today" : ""));
      box.appendChild(el("div", "dn",
        DOW[dowOf(iso)].toUpperCase() + " " + (+iso.slice(8, 10))));
      box.appendChild(el("div", "hl",
        Math.round(day.temperature_2m_max[i]) + "°/" +
        Math.round(day.temperature_2m_min[i]) + "°"));
      var mk = el("div", "mk", wxLabel(day.weather_code[i], 1));
      box.appendChild(mk);
      days.appendChild(box);
      dayEls.push({ iso: iso, mk: mk });
    });
    loadE1001().then(function (er) {
      var fam = $("wx-family");
      if (!er) { fam.textContent = ""; return; }
      var evs = eventsCal(er.data.events, today);
      var dl = {};
      deadlines(er.data.tasks, today).forEach(function (d) { dl[d.due] = d.title; });
      var evm = {};
      evs.forEach(function (e) { if (!evm[e.date]) evm[e.date] = e.title; });
      dayEls.forEach(function (d) {
        var label = dl[d.iso] || evm[d.iso];
        if (label) d.mk.textContent =
          label.replace(/ birthday/g, " bday").slice(0, 14);
      });
      if (evs.length) {
        var e0 = evs[0];
        fam.textContent = "Family: " + e0.title + " · " +
          DOWF[dowOf(e0.date)] + " " + fmtDate(e0.date) +
          (e0.time ? " · " + e0.time : "");
      } else fam.textContent = "";
    });
  });
}

function pageQuran() {
  var tries = 0;
  function fit(id, text, sizes) {
    var e = $(id); e.textContent = text;
    var n = text.length;
    e.style.fontSize = (n < sizes[0] ? sizes[3] : n < sizes[1] ? sizes[4] : sizes[5]) + "px";
  }
  function attempt() {
    tries++;
    fetchJSON("https://api.alquran.cloud/v1/ayah/random/editions/quran-uthmani,en.transliteration,en.asad")
    .then(function (r) {
      var d = r && r.data;
      if (!d || d.length < 3) throw new Error("shape");
      var ar = d[0], tr = d[1], en = d[2];
      /* Very long verses overflow 800x480: re-roll a few times. */
      if ((en.text.length > 430 || ar.text.length > 260) && tries < 6) { attempt(); return; }
      setText("q-ref", "Surah " + ar.surah.englishName + " (" +
        ar.surah.englishNameTranslation + ") · " + ar.surah.number +
        ":" + ar.numberInSurah);
      fit("q-ar", ar.text, [70, 150, 0, 44, 36, 29]);
      fit("q-tr", tr.text, [110, 220, 0, 23, 20, 17]);
      fit("q-en", "\u201c" + en.text + "\u201d", [170, 300, 0, 23, 20, 17]);
      setText("q-src", "Random verse each refresh \u00b7 AlQuran Cloud \u00b7 Asad translation \u00b7 " + clockCT() + " CT");
    }).catch(function () {
      if (tries < 3) { attempt(); return; }
      setText("q-ref", "Couldn\u2019t load a verse \u2014 retrying every 5 min");
    });
  }
  attempt();
}

var PAGES = { today: pageToday, deadlines: pageDeadlines, events: pageEvents,
  calendar: pageCalendar, lookahead: pageLookahead, haulboard: pageHaulboard,
  couponing: pageCouponing, meat: pageMeat, grocery: pageGrocery,
  expiring: pageExpiring, weather: pageWeather, quran: pageQuran };
window.E1001 = {
  page: function (name) {
    var fn = PAGES[name];
    if (!fn) return;
    fn();
    setInterval(fn, REFETCH_MS);
  }
};
})();
