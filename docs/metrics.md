# Metrics: players online, races and daily numbers over time (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The site's Live box (`/prr/api/live`) shows only the current moment. Since
`rr3_cc_server.py` **v6.05** (issue #739), CC also keeps a history: one
line of counts every 5 minutes and one summary line per UTC day. The
public Stats page draws them, with charts of online players, races and
daily players, and a "busiest times" heatmap. Detailed version:
[details/metrics-details.md](details/metrics-details.md).

**Status (2026-11-14):** written in CC v6.05 with a test
(`tools/tests/rr3_cc_metrics_test.py`). Not deployed yet.

## What is recorded

Every 5 minutes (on the UTC clock: :00, :05, ...):
- **Players online:** the highest per-minute "online" number in those
  5 minutes. "Online" means a game request in the last 5 minutes, the same
  number the Live box shows.
- **Racing, rooms and lobby:** also the highest per-minute numbers.
- **Races** settled, **race-history results** received, **new members**
  and the **member total**.
- **Admin only:** syncs, refused syncs by reason (blocked, build,
  attestation, size, connections) and builds in use (players per build
  label).

Every UTC day:
- **Active players:** the distinct players seen that day.
- **Peak online** and the time it was reached.
- **Races** and **racers** (distinct members in that day's OMP races),
  **results** and **new members**.
- **Admin only:** syncs, refusals, the top 10 builds.

## Privacy

- **Counts only:** no member ids, names, player keys, phone ids or IPs
  are written, and none are in any answer.
- **One exception, `day.json`:** to count today's players again after a
  CC restart, it holds today's players as **keyed hashes**: the first 16
  hex digits of HMAC-SHA256 over the server key, the day and the id. They
  can't be turned back into ids without `server.key`. The same player
  gets a different hash each day. The file is replaced at the UTC day roll.

## Files (box, `--metrics`, default `data/metrics/`)

| File | What | Kept |
|---|---|---|
| `5m-YYYY-MM.jsonl` | one line per 5 minutes | forever (about 3 MB a month) |
| `daily.jsonl` | one line per UTC day | forever (under 1 KB a day) |
| `day.json` | today so far, rewritten every 5 minutes | replaced at the roll |
| `backfill.jsonl` | days before the recorder, from `rr3_metrics_backfill.py` | until it is run again |

`--metrics off` keeps nothing on disk (memory only).

## Answers

- **`GET /prr/api/stats?range=24h|7d|30d|90d|all`** (public, no login,
  `max-age=60`, the public per-IP rate limit; default `7d`).
  - `24h`, `7d`: 5-minute points.
  - `30d`, `90d`: hourly points (average and highest online, racing,
    races).
  - `all`: days only.
  - Every range also has the days, today so far, and the heatmap: average
    online per UTC weekday and hour over the last 28 days.
- **`GET /prr/api/admin/stats`** (site login, `--lb-admins` only): the
  same, plus syncs, refusals by reason and builds.

## Backfill

`tools/rr3_metrics_backfill.py` rebuilds daily lines for the days before
the recorder from `rr3-omp-results.jsonl` (races and racers, from
2026-11-06) and `rr3-race-history.jsonl` (results and uploaders, from
2026-11-12). It only reads those files and writes `backfill.jsonl`.

**Uploaders** are players who sent a result that beat their previous one.
That is a lower bound on the players that day, not daily active players.

**Players online can't be backfilled:** `cc.log` lines carry only a local
`HH:MM:SS` time and no date. The online history starts when v6.05 is
deployed.
