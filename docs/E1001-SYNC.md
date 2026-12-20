# E1001 auto-update sync

Keeps the reTerminal E1001 display data fresh without anyone's laptop or
the Pi being awake: a GitHub Actions workflow runs every 15 minutes,
pulls TickTick tasks + Google Calendar events into `data/e1001.json`,
syncs family-page grocery items / event picks into TickTick (one-way),
and commits the changed data files back to `main`. GitHub Pages then
serves the new JSON like any other file in this repo.

Pieces:

- `tools/update_e1001.py` — the whole pipeline, Python stdlib only.
- `.github/workflows/e1001-sync.yml` — cron `*/15 * * * *` +
  manual `workflow_dispatch`, concurrency-guarded so runs never race.
- `data/e1001.json` — generated output (schema below).
- `data/family-sync-state.json` — `{"version": 1, "syncedIds": [...]}`
  dedupe record for family-page items already turned into TickTick tasks.

## What lands in data/e1001.json

```json
{
  "generatedAt": "2026-12-20T13:52:35-06:00",
  "tasks": [
    {"title": "Buy: milk", "due": null, "dueTime": null,
     "priority": 1, "tags": ["family", "grocery"]}
  ],
  "events": [
    {"title": "Christmas Day", "start": "2026-12-25T00:00:00-06:00",
     "end": "2026-12-26T00:00:00-06:00", "allDay": true}
  ]
}
```

- **Tasks**: open TickTick tasks from every project that are overdue,
  due within the next 45 days, or undated (undated included so
  "Buy: ..." grocery tasks show). Sorted by due date (undated last),
  then priority, then title; capped at 300. Fields are only
  title / due date / due time (America/Chicago, `null` for all-day or
  undated) / priority / tags. **Task descriptions are never published.**
- **Events**: Google Calendar events overlapping today−7d … today+45d
  (America/Chicago), recurring events expanded. Fields are only
  title / start / end / allDay. **Descriptions, locations and attendees
  are never published.** All-day start/end are midnight Chicago time on
  the start date / exclusive end date, as iCal defines them.
- **Privacy note**: this repo is public, so task and event *titles* in
  `data/e1001.json` are world-readable. Keep sensitive detail out of
  titles (descriptions stay private — they are never read).
- `generatedAt` is refreshed when content changes or when it is more
  than 1 hour old, whichever comes first — so staleness is detectable
  on the display without a git commit every 15 minutes.

## Family-page → TickTick sync (one-way)

Each run also reads `data/family-list.json` and
`data/family-events.json` (written by `family.html`):

- New open grocery item → TickTick task `Buy: <text>` (quantity appended
  when given), no due date invented.
- New event pick → dated TickTick task; a real time is parsed from the
  pick's time text when present (`4:00 PM-8:00 PM` → 4:00 PM), otherwise
  the task is all-day. A time is never invented.
- Synced ids are recorded in `data/family-sync-state.json` and never
  created again, even if the item is removed and re-added. Grocery
  items that arrive already checked off are recorded without creating
  a task.
- One-way only: completing a task in TickTick does not check the item
  off on the family page, and page edits after sync are not pushed.
- If the state file is ever corrupt, the run fails loudly and creates
  nothing (starting fresh would duplicate every task). Restore it from
  git history and rerun.

Tasks are created in the Sampson Ledger project by default; set the
optional `TICKTICK_PROJECT_ID` repo variable (below) to change that.

## One-time setup (Ayaan)

The workflow does nothing until two secrets exist. In the GitHub repo
**ayaan40000/haulboard → Settings → Secrets and variables → Actions →
New repository secret**, add:

1. **`TICKTICK_TOKEN`** — a TickTick Open API access token
   (scopes `tasks:read tasks:write`). This is the same kind of token
   the existing Muse TickTick connector uses (app "Sampson" at
   developer.ticktick.com). TickTick access tokens expire after about
   30 days — the current connector token was issued around Dec 14, 2026,
   so expect renewal around **Jan 10, 2027**, and roughly monthly after
   that: when runs start failing with `TickTick API ... HTTP 401`,
   get a fresh token through the same OAuth flow and update this
   secret. The script never prints the token.
2. **`GCAL_ICAL_URL`** — Google Calendar's secret iCal address:
   Google Calendar (web) → gear icon → **Settings** → pick the calendar
   under **Settings for my calendars** → **Integrate calendar** →
   copy **Secret address in iCal format**. Treat it like a password:
   anyone with the URL can read that calendar. If it ever leaks, use
   **Reset** on that same settings page and update the secret. Note it
   covers that one calendar only — repeat per calendar is not supported
   by the script; pick the calendar that matters for the display.
3. *(Optional)* **`TICKTICK_PROJECT_ID`** — under the **Variables** tab
   (not Secrets): the TickTick project id family-sync tasks should land
   in. Leave unset for the Sampson Ledger default.

Then trigger the first run by hand: **Actions tab → E1001 sync → Run
workflow**, and confirm it goes green and (if anything changed) commits
`data/e1001.json`. After that the 15-minute cron takes over.

## Cadence and GitHub Actions caveats

- Scheduled runs use cron `*/15 * * * *` (UTC; the script converts
  everything to America/Chicago itself). GitHub's shortest allowed
  schedule interval is 5 minutes, so 15 is fine.
- **Best-effort timing**: GitHub warns schedule events can be delayed
  during high load — especially at the start of the hour — and queued
  runs can occasionally be dropped entirely. Treat "every 15 minutes"
  as "usually within ~15–30 minutes"; the display should judge
  freshness from `generatedAt`, not from the schedule. (If delays at
  :00/:15/:30/:45 prove annoying, shifting the cron to odd minutes
  like `7,22,37,52 * * * *` is GitHub's own suggested workaround.)
- **60-day inactivity switch-off**: in a public repository, GitHub
  automatically disables scheduled workflows when there has been no
  repository activity for 60 days. This repo gets Friday HaulBoard
  pushes and family-page commits, so it should never get near that —
  but if the sync ever silently stops, check Actions → E1001 sync for
  an "Enable workflow" banner first.
- The workflow only commits when `data/e1001.json` or
  `data/family-sync-state.json` actually changed, and only those two
  files. Commits use the `github-actions[bot]` identity.
- If a secret is missing or a fetch fails, the run exits nonzero and
  `data/e1001.json` is left untouched — the display keeps the last
  good data and `generatedAt` shows its age.

## Running locally / testing

```sh
python3 tools/update_e1001.py --dry-run          # needs the two env secrets
python3 tools/update_e1001.py --fixture-dir DIR  # offline: DIR/ticktick.json + DIR/calendar.ics
python3 tools/update_e1001.py --seed-local       # seed from local TickTick client + calendar CLI
```

`--dry-run` prints would-create tasks and the would-write payload and
writes nothing. `--fixture-dir` never touches the network and never
creates a real TickTick task. `--seed-local` is how the initial
`data/e1001.json` was seeded (Dec 20, 2026); its calendar source only
looks forward, so seeded events start at today rather than today−7d.
