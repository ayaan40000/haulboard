#!/usr/bin/env python3
"""E1001 auto-update pipeline: TickTick + Google Calendar -> data/e1001.json,
plus one-way family-page -> TickTick sync. Stdlib only.

Runs in GitHub Actions every 15 minutes (see .github/workflows/e1001-sync.yml
and docs/E1001-SYNC.md). Also runnable locally for tests/seeding.

What it does, in order:
  1. Validates data/family-sync-state.json (corrupt state = fatal, exit 2,
     nothing created and nothing overwritten -- starting fresh on corrupt
     state would re-create every family item as a duplicate TickTick task).
  2. Family sync (one-way): reads data/family-list.json + data/family-events.json
     and creates a TickTick task for each new open grocery item ("Buy: X")
     and each new event pick (dated; a real time is parsed from the pick's
     time text when present, e.g. "4:00 PM-8:00 PM" -> 16:00, otherwise the
     task is all-day -- a time is never invented). Synced ids are recorded
     in data/family-sync-state.json {"version": 1, "syncedIds": [...]} and
     never created again, even if the item disappears and reappears.
     Grocery items that arrive already checked off are recorded as synced
     without creating a task. Completing/deleting in TickTick never writes
     back to the family page; page edits after sync are not pushed.
  3. Fetches open TickTick tasks from every project (Open API) and calendar
     events from a private Google Calendar iCal URL, and writes
     data/e1001.json:
       {"generatedAt": ISO-8601 America/Chicago,
        "tasks":  [{"title", "due" (YYYY-MM-DD|null),
                    "dueTime" (HH:MM|null, America/Chicago),
                    "priority" (0/1/3/5), "tags": [...]}],
        "events": [{"title", "start" (ISO-8601 with offset),
                    "end" (ISO-8601 with offset), "allDay": bool}]}
     Task selection: open tasks that are overdue, due within the next
     45 days, or undated (undated included so "Buy: ..." grocery tasks
     show on the display), sorted by due date (undated last), then higher
     priority first, then title; capped at 300. Event window: today-7d
     through today+45d (America/Chicago), sorted by start then title.
     All-day event start/end are midnight America/Chicago on the start
     date / exclusive end date, exactly as iCal DATE values define them.
     PRIVACY: task descriptions and event descriptions/locations/attendees
     are never read into the output -- titles, dates, priority, tags only.

generatedAt / commit churn: data/e1001.json is rewritten only when the
tasks/events content changes OR the existing generatedAt is more than
1 hour old. So the display can still detect staleness (generatedAt is
never more than ~1h + one cron interval old while the pipeline is
healthy) without a git commit every 15 minutes.

Environment (normal mode):
  TICKTICK_TOKEN      TickTick Open API access token (Bearer). Required.
  GCAL_ICAL_URL       Google Calendar "Secret address in iCal format". Required.
  TICKTICK_PROJECT_ID Project for family-sync tasks. Optional; defaults to
                      the Sampson Ledger project (66f848a18f0882879a77fbb8).
Missing required secrets = exit 2 with a clear message; e1001.json is
never overwritten with empty data. Secrets are never printed.

Flags:
  --dry-run       Print would-create tasks and the would-write summary;
                  write nothing (no e1001.json, no state). Network reads
                  still happen unless --fixture-dir is given.
  --fixture-dir D Offline test mode: read D/ticktick.json and D/calendar.ics
                  instead of the network; family files come from the repo
                  data/ dir (or D/family-list.json / D/family-events.json
                  when present). Creates are simulated (recorded in state
                  on a non-dry run) -- no real TickTick task is ever made.
  --seed-local    Local seeding: TickTick via the existing custom.ticktick
                  client and calendar via the local Google Calendar agenda
                  CLI (the same sources display-v5/generate.py uses).
                  Family sync is report-only in this mode (no real tasks
                  created); data/family-sync-state.json is created valid
                  and empty if missing. No env secrets needed.
  --repo-root D   Repo root (default: parent of this script's directory).

Exit codes: 0 ok, 1 fetch/create failure (e1001.json left untouched on
fetch failure), 2 fatal (missing secrets, corrupt state, bad args).
"""
import argparse
import calendar as _calendar
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

CT = ZoneInfo("America/Chicago")
TZ_NAME = "America/Chicago"
TICKTICK_BASE = "https://api.ticktick.com/open/v1"
DEFAULT_PROJECT_ID = "66f848a18f0882879a77fbb8"  # Sampson Ledger ("Tasks")
TASK_WINDOW_DAYS = 45
EVENT_PAST_DAYS = 7
EVENT_FUTURE_DAYS = 45
TASK_CAP = 300
STALE_AFTER = timedelta(hours=1)


def now_ct():
    return datetime.now(CT)


def atomic_write_json(path, obj):
    """Write via tmp file + rename so a crash can't truncate the target."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1, ensure_ascii=False)
            f.write("\n")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load_json_file(path, what):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ state

def load_state(path):
    """Missing state = first run (empty). Corrupt state = fatal (exit 2)."""
    if not os.path.exists(path):
        return {"version": 1, "syncedIds": []}
    try:
        state = load_json_file(path, "state")
    except Exception as e:
        raise SystemExit(
            f"FATAL: state file {path} is unreadable/corrupt ({e}). "
            "Creating nothing, to avoid duplicate TickTick tasks. "
            "Inspect or restore it, then rerun.")
    if (not isinstance(state, dict)
            or not isinstance(state.get("syncedIds"), list)
            or not all(isinstance(x, str) for x in state["syncedIds"])):
        raise SystemExit(
            f"FATAL: state file {path} does not match "
            '{"version": 1, "syncedIds": [...]}. '
            "Creating nothing, to avoid duplicate TickTick tasks.")
    state["syncedIds"] = sorted(set(state["syncedIds"]))
    state.setdefault("version", 1)
    return state


def save_state(path, state):
    state["syncedIds"] = sorted(set(state["syncedIds"]))
    atomic_write_json(path, state)


# ------------------------------------------------------------- family sync

def truthy(value):
    if isinstance(value, str):
        return value.strip().lower() in ("true", "yes", "1", "done")
    return bool(value)


def tz_offset_suffix(date_str):
    """UTC offset for America/Chicago on that date, TickTick style (+HHMM)."""
    d = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=CT)
    total = int(d.utcoffset().total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    return f"{sign}{total // 3600:02d}{(total % 3600) // 60:02d}"


def ticktick_dt(date_str, time_str):
    return f"{date_str}T{time_str}{tz_offset_suffix(date_str)}"


def grocery_task(item, project_id):
    text = str(item.get("text") or "").strip()
    qty = item.get("qty")
    title = f"Buy: {text}"
    if qty is not None and str(qty).strip() not in ("", "1", "1.0"):
        q = str(qty).strip()
        title += f" x{q}" if re.fullmatch(r"\d+(\.\d+)?", q) else f" ({q})"
    lines = ["Family grocery list (HaulBoard family page)."]
    if item.get("addedBy"):
        lines.append(f"Added by: {item['addedBy']}")
    if item.get("addedAt"):
        lines.append(f"Added at: {item['addedAt']}")
    if item.get("note"):
        lines.append(f"Note: {item['note']}")
    lines.append(f"Family item id: {item.get('id')}")
    desc = "\n".join(lines)
    # No dueDate: grocery items carry no date, and none is invented.
    return {"title": title, "projectId": project_id, "priority": 1,
            "tags": ["family", "grocery"], "content": desc, "desc": desc,
            "timeZone": TZ_NAME}


_TIME_IN_TEXT = re.compile(
    r"(\d{1,2})(?::(\d{2}))?(?::(\d{2}))?\s*([AaPp][Mm])\b"
    r"|(?<![\d:])(\d{1,2}):(\d{2})(?::(\d{2}))?(?![\d:])")


def parse_time_text(value):
    """First real time in display text -> 'HH:MM:SS', else None.

    '4:00 PM-8:00 PM' -> '16:00:00'; '7 PM' -> '19:00:00';
    '19:00' -> '19:00:00'; 'All day' / '' / None -> None (all-day task,
    never an invented time)."""
    if value is None:
        return None
    m = _TIME_IN_TEXT.search(str(value))
    if not m:
        return None
    if m.group(4):  # 12-hour with AM/PM
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        second = int(m.group(3) or 0)
        if not 1 <= hour <= 12:
            return None
        ampm = m.group(4).lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
    else:  # 24-hour HH:MM
        hour, minute = int(m.group(5)), int(m.group(6))
        second = int(m.group(7) or 0)
    if hour > 23 or minute > 59 or second > 59:
        return None
    return f"{hour:02d}:{minute:02d}:{second:02d}"


def parse_event_datetime(pick):
    """(date 'YYYY-MM-DD', time 'HH:MM:SS'|None). Raises ValueError if no date."""
    raw_date = str(pick.get("date") or "").strip()
    if not raw_date:
        raise ValueError("event pick has no date")
    date_part, _, time_part = raw_date.partition("T")
    date_part = date_part.strip()
    datetime.strptime(date_part, "%Y-%m-%d")  # validate; raises if bad
    time_str = parse_time_text(pick.get("time"))
    if time_str is None and time_part:
        candidate = parse_time_text(time_part[:8])
        if candidate and candidate != "00:00:00":
            time_str = candidate
    return date_part, time_str


def event_task(pick, project_id):
    title = str(pick.get("title") or "").strip()
    date_str, time_str = parse_event_datetime(pick)
    lines = ["Family event pick (HaulBoard family page)."]
    if pick.get("venue"):
        lines.append(f"Venue: {pick['venue']}")
    lines.append(f"Date: {date_str}" +
                 (f" {time_str[:5]} {TZ_NAME}" if time_str else " (all day)"))
    if pick.get("time") and time_str is None:
        lines.append(f"Time as listed on page (unparsed): {pick['time']}")
    if pick.get("pickedBy"):
        lines.append(f"Picked by: {pick['pickedBy']}")
    if pick.get("pickedAt"):
        lines.append(f"Picked at: {pick['pickedAt']}")
    lines.append(f"Family pick id: {pick.get('id')}")
    desc = "\n".join(lines)
    body = {"title": title, "projectId": project_id, "priority": 3,
            "tags": ["family", "event"], "content": desc, "desc": desc,
            "timeZone": TZ_NAME}
    if time_str:  # real time from the page
        body["dueDate"] = body["startDate"] = ticktick_dt(date_str, time_str)
        body["isAllDay"] = False
        body["reminders"] = ["TRIGGER:-PT3H"]
    else:  # date only: all-day, never stamp a fake time
        body["dueDate"] = body["startDate"] = ticktick_dt(date_str, "00:00:00")
        body["isAllDay"] = True
        body["reminders"] = ["TRIGGER:-P1D"]
    return body


def extract_entries(data, wrapper_key, filename):
    if data is None:
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get(wrapper_key), list):
        return data[wrapper_key]
    raise RuntimeError(f"{filename}: expected an object containing "
                       f"'{wrapper_key}': [...]")


def plan_family_sync(family_list, family_events, synced_ids, project_id):
    """Return (to_create, mark_synced, counts).

    to_create: [(entry_id, kind, ticktick_body)]; mark_synced: ids to record
    without creating (arrived already done). Pure function, no I/O."""
    to_create, mark_synced = [], []
    planned_ids = set()  # same id twice in one file must create one task
    counts = {"skipped_synced": 0, "skipped_done": 0, "skipped_invalid": 0}
    sources = (("grocery", family_list, "items", grocery_task),
               ("event", family_events, "picks", event_task))
    for kind, data, key, builder in sources:
        try:
            entries = extract_entries(data, key, f"family {kind} file")
        except RuntimeError as e:
            print(f"family-sync: {e}", file=sys.stderr)
            counts["skipped_invalid"] += 1
            continue
        for entry in entries:
            if not isinstance(entry, dict) or not entry.get("id"):
                counts["skipped_invalid"] += 1
                print(f"family-sync: skipping {kind} entry with no id",
                      file=sys.stderr)
                continue
            entry_id = str(entry["id"])
            if entry_id in synced_ids or entry_id in planned_ids:
                counts["skipped_synced"] += 1
                continue
            planned_ids.add(entry_id)
            if kind == "grocery" and truthy(entry.get("done")):
                counts["skipped_done"] += 1
                mark_synced.append(entry_id)
                continue
            try:
                body = builder(entry, project_id)
                if not body["title"].replace("Buy:", "").strip():
                    raise ValueError(f"{kind} entry has no text/title")
            except Exception as e:
                counts["skipped_invalid"] += 1
                print(f"family-sync: skipping invalid {kind} entry "
                      f"id {entry_id}: {e}", file=sys.stderr)
                continue
            to_create.append((entry_id, kind, body))
    return to_create, mark_synced, counts


# -------------------------------------------------------------- TickTick API

class TickTickAPI:
    def __init__(self, token):
        self._token = token

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(TICKTICK_BASE + path, data=data,
                                     method=method)
        req.add_header("Authorization", f"Bearer {self._token}")
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raise RuntimeError(
                f"TickTick API {method} {path} failed: HTTP {e.code}")
        except Exception as e:
            raise RuntimeError(
                f"TickTick API {method} {path} failed: {type(e).__name__}")
        return json.loads(raw) if raw.strip() else {}

    def fetch_all_tasks(self):
        projects = self.call("GET", "/project")
        if not isinstance(projects, list):
            raise RuntimeError("TickTick API GET /project: unexpected shape")
        tasks = []
        for project in projects:
            pid = project.get("id") if isinstance(project, dict) else None
            if not pid:
                continue
            data = self.call("GET", f"/project/{pid}/data")
            if not (isinstance(data, dict)
                    and isinstance(data.get("tasks"), list)):
                raise RuntimeError(
                    "TickTick API project-data: unexpected shape "
                    "(refusing to publish a partial task list)")
            tasks.extend(data["tasks"])
        return tasks

    def create_task(self, body):
        res = self.call("POST", "/task", body)
        if isinstance(res, dict) and res.get("id"):
            return res["id"]
        raise RuntimeError("TickTick API POST /task returned no task id")


def parse_ticktick_due(task):
    """(due_date|None, due_time 'HH:MM'|None) in America/Chicago."""
    raw = task.get("dueDate") or task.get("startDate")
    if not raw:
        return None, None
    text = str(raw).strip()
    parsed = None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z",
                "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, fmt)
            break
        except ValueError:
            continue
    if parsed is None:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None, None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=CT)
    local = parsed.astimezone(CT)
    if truthy(task.get("isAllDay")):
        return local.date(), None
    return local.date(), local.strftime("%H:%M")


def shape_tasks(raw_tasks, today):
    """Open, overdue / due<=today+45d / undated; sorted; capped. Titles only."""
    horizon = today + timedelta(days=TASK_WINDOW_DAYS)
    shaped = []
    for task in raw_tasks:
        if not isinstance(task, dict):
            continue
        if task.get("status", 0) not in (0, None):
            continue  # completed / deleted
        title = str(task.get("title") or "").strip()
        if not title:
            continue
        due, due_time = parse_ticktick_due(task)
        if due is not None and due > horizon:
            continue
        try:
            priority = int(task.get("priority") or 0)
        except (TypeError, ValueError):
            priority = 0
        tags = task.get("tags")
        tags = [str(t) for t in tags] if isinstance(tags, list) else []
        shaped.append({"title": title,
                       "due": due.isoformat() if due else None,
                       "dueTime": due_time,
                       "priority": priority,
                       "tags": tags})
    shaped.sort(key=lambda t: (t["due"] is None, t["due"] or "",
                               t["dueTime"] or "", -t["priority"],
                               t["title"].lower()))
    return shaped[:TASK_CAP]


# ------------------------------------------------------------------- iCal

def unfold_ics(text):
    lines = []
    for raw in re.split(r"\r\n|\r|\n", text):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif raw.strip():
            lines.append(raw)
    return lines


def parse_ics_line(line):
    """'DTSTART;TZID=America/Chicago:20261220T190000' -> (name, params, value)."""
    head, _, value = line.partition(":")
    parts = head.split(";")
    params = {}
    for part in parts[1:]:
        k, _, v = part.partition("=")
        params[k.strip().upper()] = v.strip().strip('"')
    return parts[0].strip().upper(), params, value.strip()


def unescape_ics_text(value):
    return (value.replace("\\n", " ").replace("\\N", " ")
            .replace("\\,", ",").replace("\\;", ";")
            .replace("\\\\", "\\").strip())


def parse_ics_datetime(params, value):
    """Return (aware datetime in CT, all_day). Floating times = CT."""
    value = value.strip()
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", value):
        d = datetime.strptime(value, "%Y%m%d").date()
        return datetime.combine(d, time.min, tzinfo=CT), True
    m = re.fullmatch(r"(\d{8}T\d{6})(Z)?", value)
    if not m:
        raise ValueError(f"unparseable iCal datetime: {value!r}")
    naive = datetime.strptime(m.group(1), "%Y%m%dT%H%M%S")
    if m.group(2) == "Z":
        return naive.replace(tzinfo=timezone.utc).astimezone(CT), False
    tzid = params.get("TZID")
    tz = CT
    if tzid:
        try:
            tz = ZoneInfo(tzid)
        except Exception:
            tz = CT
    return naive.replace(tzinfo=tz).astimezone(CT), False


def parse_ics_duration(value):
    m = re.fullmatch(
        r"([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?",
        value.strip())
    if not m:
        return None
    sign = -1 if m.group(1) == "-" else 1
    weeks, days, hours, minutes, seconds = (
        int(g or 0) for g in m.groups()[1:])
    return sign * timedelta(weeks=weeks, days=days, hours=hours,
                            minutes=minutes, seconds=seconds)


def parse_rrule(value):
    rule = {}
    for part in value.split(";"):
        k, _, v = part.partition("=")
        rule[k.strip().upper()] = v.strip()
    return rule


_WEEKDAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _month_days(year, month, rule, default_day):
    """Days of month selected by BYMONTHDAY / BYDAY (nth weekday) / default."""
    ndays = _calendar.monthrange(year, month)[1]
    days = set()
    if "BYMONTHDAY" in rule:
        for tok in rule["BYMONTHDAY"].split(","):
            try:
                n = int(tok)
            except ValueError:
                continue
            d = n if n > 0 else ndays + n + 1
            if 1 <= d <= ndays:
                days.add(d)
    if "BYDAY" in rule:
        for tok in rule["BYDAY"].split(","):
            m = re.fullmatch(r"([+-]?\d+)?([A-Z]{2})", tok.strip().upper())
            if not m or m.group(2) not in _WEEKDAYS:
                continue
            weekday = _WEEKDAYS[m.group(2)]
            matches = [d for d in range(1, ndays + 1)
                       if date(year, month, d).weekday() == weekday]
            if m.group(1):
                n = int(m.group(1))
                idx = n - 1 if n > 0 else len(matches) + n
                if 0 <= idx < len(matches):
                    days.add(matches[idx])
            else:
                days.update(matches)
    if not days and "BYMONTHDAY" not in rule and "BYDAY" not in rule:
        if default_day <= ndays:
            days.add(default_day)
    return sorted(days)


def expand_rrule(start, rule, window_end):
    """Occurrence starts (aware CT datetimes), ascending, from `start`.

    Supported subset: FREQ=DAILY/WEEKLY/MONTHLY/YEARLY, INTERVAL, COUNT,
    UNTIL (date or datetime), BYDAY (weekly day list; monthly/yearly nth
    weekday like 2TU/-1FR), BYMONTHDAY, BYMONTH, WKST. Anything else is
    ignored rather than guessed. COUNT counts generated occurrences
    before EXDATE removal, per RFC 5545."""
    freq = rule.get("FREQ", "").upper()
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        return [start] if start < window_end else []
    try:
        interval = max(1, int(rule.get("INTERVAL", "1")))
    except ValueError:
        interval = 1
    count = None
    if "COUNT" in rule:
        try:
            count = int(rule["COUNT"])
        except ValueError:
            count = None
    until = None
    if "UNTIL" in rule:
        raw = rule["UNTIL"].strip()
        try:
            if re.fullmatch(r"\d{8}", raw):
                until = datetime.combine(
                    datetime.strptime(raw, "%Y%m%d").date(),
                    time.max, tzinfo=CT)
            else:
                until, _ = parse_ics_datetime({}, raw)
        except ValueError:
            until = None

    def candidates():
        if freq == "DAILY":
            byday = None
            if "BYDAY" in rule:
                byday = {_WEEKDAYS[t.strip().upper()[-2:]]
                         for t in rule["BYDAY"].split(",")
                         if t.strip().upper()[-2:] in _WEEKDAYS}
            step = 0
            while step <= 20000:  # cap: empty BYDAY must not hang forever
                occ = start + timedelta(days=step * interval)
                if byday is None or occ.weekday() in byday:
                    yield occ
                step += 1
        elif freq == "WEEKLY":
            wkst = _WEEKDAYS.get(rule.get("WKST", "MO").upper(), 0)
            if "BYDAY" in rule:
                days = sorted({_WEEKDAYS[t.strip().upper()[-2:]]
                               for t in rule["BYDAY"].split(",")
                               if t.strip().upper()[-2:] in _WEEKDAYS})
            else:
                days = [start.weekday()]
            if not days:
                days = [start.weekday()]
            week0 = start.date() - timedelta(
                days=(start.weekday() - wkst) % 7)
            week = 0
            while week <= 2000:
                base = week0 + timedelta(weeks=week * interval)
                for wd in sorted(days, key=lambda d: (d - wkst) % 7):
                    d = base + timedelta(days=(wd - wkst) % 7)
                    occ = datetime.combine(d, start.timetz())
                    if occ >= start:
                        yield occ
                week += 1
        elif freq == "MONTHLY":
            offset = 0
            while offset <= 1200:  # cap: impossible BYMONTHDAY must not hang
                total = (start.year * 12 + start.month - 1
                         + offset * interval)
                year, month = total // 12, total % 12 + 1
                for d in _month_days(year, month, rule, start.day):
                    occ = datetime.combine(date(year, month, d),
                                           start.timetz())
                    if occ >= start:
                        yield occ
                offset += 1
        else:  # YEARLY
            months = [start.month]
            if "BYMONTH" in rule:
                parsed = []
                for tok in rule["BYMONTH"].split(","):
                    try:
                        n = int(tok)
                    except ValueError:
                        continue
                    if 1 <= n <= 12:
                        parsed.append(n)
                if parsed:
                    months = sorted(set(parsed))
            offset = 0
            while offset <= 200:
                year = start.year + offset * interval
                for month in months:
                    for d in _month_days(year, month, rule, start.day):
                        occ = datetime.combine(date(year, month, d),
                                               start.timetz())
                        if occ >= start:
                            yield occ
                offset += 1

    occurrences = []
    generated = 0
    for occ in candidates():
        if generated >= 5000:
            break
        if until is not None and occ > until:
            break
        if occ >= window_end and generated > 0:
            # Candidates ascend; nothing later can fall in the window.
            # (Still count it if COUNT would end the series here -- moot,
            # it is outside the window either way.)
            break
        generated += 1
        if count is not None and generated > count:
            break
        occurrences.append(occ)
        if count is not None and generated >= count:
            break
    return occurrences


def parse_ics_events(text, today):
    """Expand VEVENTs into the window; titles/dates only, never
    description/location/attendees."""
    raw_events = []
    current = None
    for line in unfold_ics(text):
        name, params, value = parse_ics_line(line)
        if name == "BEGIN" and value.upper() == "VEVENT":
            current = {"exdates": set()}
        elif name == "END" and value.upper() == "VEVENT":
            if current is not None:
                raw_events.append(current)
            current = None
        elif current is not None:
            try:
                _ics_field(current, name, params, value)
            except ValueError as e:
                # One bad event (e.g. malformed DTSTART) drops that event
                # only; failing the whole fetch would freeze e1001.json.
                print(f"calendar: skipping malformed event: {e}",
                      file=sys.stderr)
                current["bad"] = True
    return _finish_ics_events(raw_events, today)


def _ics_field(current, name, params, value):
    if name == "SUMMARY":
        current["title"] = unescape_ics_text(value)
    elif name == "UID":
        current["uid"] = value
    elif name == "STATUS":
        current["status"] = value.upper()
    elif name == "DTSTART":
        current["start"], current["all_day"] = \
            parse_ics_datetime(params, value)
    elif name == "DTEND":
        current["end"], _ = parse_ics_datetime(params, value)
    elif name == "DURATION":
        current["duration"] = parse_ics_duration(value)
    elif name == "RRULE":
        current["rrule"] = parse_rrule(value)
    elif name == "EXDATE":
        for piece in value.split(","):
            if piece.strip():
                dt, _ = parse_ics_datetime(params, piece)
                current["exdates"].add(dt)
    elif name == "RECURRENCE-ID":
        current["recurrence_id"], _ = parse_ics_datetime(params, value)
    # DESCRIPTION / LOCATION / ATTENDEE etc. deliberately ignored.


def _finish_ics_events(raw_events, today):
    window_start = datetime.combine(today - timedelta(days=EVENT_PAST_DAYS),
                                    time.min, tzinfo=CT)
    window_end = datetime.combine(
        today + timedelta(days=EVENT_FUTURE_DAYS + 1), time.min, tzinfo=CT)
    # RECURRENCE-ID overrides replace that instance of the master series.
    overridden = {(e.get("uid"), e["recurrence_id"])
                  for e in raw_events
                  if "recurrence_id" in e and not e.get("bad")}

    events = []
    for e in raw_events:
        if e.get("bad") or e.get("status") == "CANCELLED" or "start" not in e:
            continue
        title = e.get("title") or "(untitled)"
        start = e["start"]
        if "end" in e:
            duration = e["end"] - start
        elif e.get("duration") is not None:
            duration = e["duration"]
        else:
            duration = timedelta(days=1) if e.get("all_day") else timedelta(0)
        if duration < timedelta(0):
            duration = timedelta(0)

        if "rrule" in e and "recurrence_id" not in e:
            # Generate a little past the window start so multi-day events
            # overlapping the window are kept.
            starts = expand_rrule(start, e["rrule"], window_end)
        else:
            starts = [start]
        for occ_start in starts:
            if occ_start in e["exdates"]:
                continue
            if (e.get("uid"), occ_start) in overridden and \
                    "recurrence_id" not in e:
                continue
            occ_end = occ_start + duration
            if occ_end <= window_start or occ_start >= window_end:
                continue
            events.append({"title": title,
                           "start": occ_start.isoformat(),
                           "end": occ_end.isoformat(),
                           "allDay": bool(e.get("all_day"))})
    events.sort(key=lambda ev: (ev["start"], ev["title"].lower()))
    return events


def fetch_ical(url):
    req = urllib.request.Request(url, headers={"User-Agent": "e1001-sync/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        # Never include the URL: the iCal secret address is a credential.
        raise RuntimeError(f"Google Calendar iCal fetch failed: HTTP {e.code}")
    except Exception as e:
        raise RuntimeError(
            f"Google Calendar iCal fetch failed: {type(e).__name__}")


# ------------------------------------------------------------ seed (local)

def seed_local_tasks():
    """TickTick via the existing custom.ticktick client (all projects)."""
    import importlib.util
    client_path = os.path.expanduser(
        "~/workspace/custom-connectors/custom.ticktick/bin/client.py")
    spec = importlib.util.spec_from_file_location("ticktick_client",
                                                  client_path)
    client = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(client)
    projects = client.call("GET", "/project")
    if not isinstance(projects, list):
        raise RuntimeError(f"local TickTick projects failed: {str(projects)[:200]}")
    tasks = []
    for project in projects:
        pid = project.get("id") if isinstance(project, dict) else None
        if not pid:
            continue
        data = client.call("GET", f"/project/{pid}/data")
        if isinstance(data, dict) and isinstance(data.get("tasks"), list):
            tasks.extend(data["tasks"])
        else:
            raise RuntimeError(
                f"local TickTick project-data failed for one project: "
                f"{str(data)[:200]}")
    return tasks


def seed_local_events(today):
    """Google Calendar via the local agenda CLI (display-v5's source).

    The agenda helper only looks forward, so seeded events cover
    today..today+45d; the Actions/iCal path covers today-7d..today+45d."""
    out = subprocess.run(
        ["/opt/hatch/bin/hatch_gws_cli", "calendar", "+agenda",
         "--days", str(EVENT_FUTURE_DAYS + 1),
         "--timezone", TZ_NAME, "--format", "json"],
        capture_output=True, text=True, timeout=90)
    if out.returncode != 0:
        raise RuntimeError(f"local calendar agenda failed rc={out.returncode}")
    raw = json.loads(out.stdout).get("events", [])
    horizon = today + timedelta(days=EVENT_FUTURE_DAYS)
    events = []
    for e in raw:
        title = str(e.get("summary") or "(untitled)").strip()
        all_day = truthy(e.get("all_day"))
        start_raw, end_raw = str(e.get("start") or ""), \
            str(e.get("end_exclusive") or "")
        try:
            if all_day or re.fullmatch(r"\d{4}-\d{2}-\d{2}", start_raw):
                start_d = date.fromisoformat(start_raw[:10])
                end_d = (date.fromisoformat(end_raw[:10])
                         if re.fullmatch(r"\d{4}-\d{2}-\d{2}", end_raw)
                         else start_d + timedelta(days=1))
                start = datetime.combine(start_d, time.min, tzinfo=CT)
                end = datetime.combine(end_d, time.min, tzinfo=CT)
                all_day = True
            else:
                start = datetime.fromisoformat(
                    start_raw.replace("Z", "+00:00")).astimezone(CT)
                end = datetime.fromisoformat(
                    end_raw.replace("Z", "+00:00")).astimezone(CT) \
                    if end_raw else start
        except ValueError:
            continue
        if start.date() > horizon or end.date() < today:
            continue
        events.append({"title": title, "start": start.isoformat(),
                       "end": end.isoformat(), "allDay": all_day})
    events.sort(key=lambda ev: (ev["start"], ev["title"].lower()))
    return events


# -------------------------------------------------------------------- main

def read_family_files(repo_root, fixture_dir):
    def pick(filename):
        if fixture_dir:
            candidate = os.path.join(fixture_dir, filename)
            if os.path.exists(candidate):
                return load_json_file(candidate, filename)
        path = os.path.join(repo_root, "data", filename)
        if os.path.exists(path):
            return load_json_file(path, filename)
        return None
    return pick("family-list.json"), pick("family-events.json")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Update data/e1001.json from TickTick + Google Calendar "
                    "and sync family-page items to TickTick (one-way).")
    ap.add_argument("--dry-run", action="store_true",
                    help="print would-create/would-write; write nothing")
    ap.add_argument("--fixture-dir", metavar="DIR",
                    help="offline fixtures: DIR/ticktick.json + DIR/calendar.ics")
    ap.add_argument("--seed-local", action="store_true",
                    help="seed from local TickTick client + calendar CLI; "
                         "family sync report-only, no real tasks created")
    ap.add_argument("--repo-root", metavar="DIR",
                    help="repo root (default: parent of tools/)")
    args = ap.parse_args(argv)

    repo_root = os.path.abspath(args.repo_root) if args.repo_root else \
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(repo_root, "data")
    e1001_path = os.path.join(data_dir, "e1001.json")
    state_path = os.path.join(data_dir, "family-sync-state.json")
    project_id = os.environ.get("TICKTICK_PROJECT_ID") or DEFAULT_PROJECT_ID
    today = now_ct().date()

    # 1. State first: corrupt state is fatal before anything is created.
    try:
        state = load_state(state_path)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2

    # 2. Resolve mode + secrets. Missing secrets: exit nonzero, touch nothing.
    api = None
    if args.fixture_dir:
        mode = "fixture"
    elif args.seed_local:
        mode = "seed-local"
    else:
        mode = "live"
        missing = [name for name in ("TICKTICK_TOKEN", "GCAL_ICAL_URL")
                   if not os.environ.get(name)]
        if missing:
            print(f"ERROR: missing required environment secret(s): "
                  f"{', '.join(missing)}. Set them (GitHub repo Settings -> "
                  "Secrets and variables -> Actions) and rerun. "
                  "data/e1001.json left untouched.", file=sys.stderr)
            return 2
        api = TickTickAPI(os.environ["TICKTICK_TOKEN"])

    # 3. Family sync plan.
    try:
        family_list, family_events = read_family_files(
            repo_root, args.fixture_dir)
    except Exception as e:
        print(f"ERROR: reading family files failed: {e}", file=sys.stderr)
        return 1
    to_create, mark_synced, counts = plan_family_sync(
        family_list, family_events, set(state["syncedIds"]), project_id)

    failures = 0
    created = 0
    report_only = args.dry_run or mode == "seed-local"
    for entry_id, kind, body in to_create:
        if report_only:
            label = "[dry-run] would create" if args.dry_run else \
                "[seed-local] would create (report-only)"
            print(f"{label} {kind} task for id {entry_id}:")
            print("  " + json.dumps(body, indent=1).replace("\n", "\n  "))
            continue
        try:
            if mode == "fixture":
                task_id = f"fixture-{entry_id}"
            else:
                task_id = api.create_task(body)
        except Exception as e:
            failures += 1
            print(f"family-sync: FAILED to create {kind} task "
                  f"{body['title']!r} (id {entry_id}): {e}", file=sys.stderr)
            continue  # not marked synced; retried next run
        created += 1
        print(f"family-sync: created {kind} task {task_id}: {body['title']!r}")
        state["syncedIds"].append(entry_id)
        # Persist after every create: a crash must not lose the record
        # and re-create duplicates next run.
        save_state(state_path, state)
    if mark_synced and not report_only:
        state["syncedIds"].extend(mark_synced)
        save_state(state_path, state)
    elif mark_synced:
        print(f"family-sync: {len(mark_synced)} done grocery item(s) "
              "would be recorded as synced without creating tasks.")
    if mode == "seed-local" and not os.path.exists(state_path) \
            and not args.dry_run:
        save_state(state_path, state)
        print("seed-local: created empty data/family-sync-state.json")

    # 4. Fetch tasks + events. Any failure: exit nonzero, e1001 untouched.
    try:
        if mode == "fixture":
            fixture = load_json_file(
                os.path.join(args.fixture_dir, "ticktick.json"), "fixture")
            if isinstance(fixture, dict) and isinstance(
                    fixture.get("projectData"), dict):
                raw_tasks = []
                for data in fixture["projectData"].values():
                    if isinstance(data, dict):
                        raw_tasks.extend(data.get("tasks", []))
            elif isinstance(fixture, dict):
                raw_tasks = fixture.get("tasks", [])
            elif isinstance(fixture, list):
                raw_tasks = fixture
            else:
                raise RuntimeError("fixture ticktick.json: unexpected shape")
            ics_path = None
            for name in ("calendar.ics", "ical.ics", "events.ics"):
                candidate = os.path.join(args.fixture_dir, name)
                if os.path.exists(candidate):
                    ics_path = candidate
                    break
            if ics_path is None:
                raise RuntimeError(
                    f"fixture dir {args.fixture_dir} has no calendar.ics")
            with open(ics_path, encoding="utf-8") as f:
                ics_text = f.read()
            events = parse_ics_events(ics_text, today)
        elif mode == "seed-local":
            raw_tasks = seed_local_tasks()
            events = seed_local_events(today)
        else:
            raw_tasks = api.fetch_all_tasks()
            events = parse_ics_events(
                fetch_ical(os.environ["GCAL_ICAL_URL"]), today)
    except Exception as e:
        print(f"ERROR: fetch failed, data/e1001.json left untouched: {e}",
              file=sys.stderr)
        return 1

    tasks = shape_tasks(raw_tasks, today)
    payload = {"generatedAt": now_ct().isoformat(),
               "tasks": tasks, "events": events}

    # 5. Rewrite only on content change or generatedAt older than 1h.
    existing = None
    if os.path.exists(e1001_path):
        try:
            existing = load_json_file(e1001_path, "e1001")
        except Exception:
            existing = None
    unchanged = (
        isinstance(existing, dict)
        and existing.get("tasks") == tasks
        and existing.get("events") == events)
    stale = True
    if unchanged:
        try:
            generated = datetime.fromisoformat(
                str(existing.get("generatedAt")).replace("Z", "+00:00"))
            if generated.tzinfo is None:
                generated = generated.replace(tzinfo=CT)
            stale = now_ct() - generated > STALE_AFTER
        except ValueError:
            stale = True
    if unchanged and not stale:
        print(f"e1001: content unchanged and generatedAt fresh "
              f"({existing.get('generatedAt')}); not rewriting. "
              f"tasks={len(tasks)} events={len(events)}")
    elif args.dry_run:
        print(f"[dry-run] would write data/e1001.json: "
              f"tasks={len(tasks)} events={len(events)} "
              f"generatedAt={payload['generatedAt']}")
        print(json.dumps(payload, indent=1, ensure_ascii=False))
    else:
        atomic_write_json(e1001_path, payload)
        reason = "content changed" if not unchanged else \
            "generatedAt older than 1h"
        print(f"e1001: wrote data/e1001.json ({reason}): "
              f"tasks={len(tasks)} events={len(events)} "
              f"generatedAt={payload['generatedAt']}")

    print(f"family-sync summary: created={created} "
          f"would_create={len(to_create) if report_only else 0} "
          f"skipped_already_synced={counts['skipped_synced']} "
          f"skipped_done={counts['skipped_done']} "
          f"skipped_invalid={counts['skipped_invalid']} "
          f"failed={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
