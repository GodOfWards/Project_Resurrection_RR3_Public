# Metrics: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../metrics.md](../metrics.md). Code: `Metrics` in
`tools/rr3_cc_server.py` v6.05 (issue #739), `tools/rr3_metrics_backfill.py`
v1. Test: `tools/tests/rr3_cc_metrics_test.py`.

## 1. Where the numbers come from

| Number | Source in CC |
|---|---|
| `online` | `live_answer()["online"]`: `LiveSeen`, a game request in the last 300 s |
| `racing`, `rooms`, `lobby` | `live_answer()`: players in racing rooms, racing rooms, MP lobby rooms |
| `races` | `len(OmpStore.records)`: the difference over the 5 minutes |
| `results` | `RaceHistory.lines`: the difference |
| `new_members` | `Times.next_member`: the difference (ids are never reused) |
| `members` | `len(Times.by_member)` at the end of the interval |
| `syncs`, `builds` | sync requests that reach `answer_for` (allowed): the member id, else the player key, and its build label (`unknown` without one) |
| `refused.blocked` | a sync refused by `--blocklist` |
| `refused.build` | a sync refused by `--build-allowlist` |
| `refused.attestation` | a sync refused by `--attest-enforce` |
| `refused.size` | a sync body `blob.unwrap` refused as "over the limit" |
| `refused.connections` | `CappedHTTPServer` slot, local-slot and per-IP refusals: the difference |
| daily `active` | every id `LiveSeen.seen` counts (any game request naming a member, else the phone's player key) |
| daily `races`, `racers` | `OmpStore.settled_on(day)`; distinct members of that day's records, read from the newest record back |

The once-a-minute `live:` log line and the sample come from one
`live_answer` call, in the settle timer (every 15 s). The same timer calls
`Metrics.tick`, which closes the 5-minute interval once the next UTC
5-minute boundary has passed.

## 2. Line formats

5-minute line (`5m-YYYY-MM.jsonl`, sorted keys, no spaces):

```json
{"builds":{"PRR b57":120,"unknown":3},"lobby":1,"members":15873,"new_members":4,
 "online":214,"races":6,"racing":18,"refused":{"attestation":11,"connections":2},
 "results":152,"rooms":3,"syncs":3140,"t":1795132800}
```

- **`t`:** the interval's start (Unix seconds, a multiple of 300).
- **`partial`:** true for the first interval after a start, or after a
  gap with no lines (CC down or stalled).
- **`builds`:** at most 50 labels; the rest are summed under `other`.

Daily line (`daily.jsonl`):

```json
{"active":3877,"builds":{"PRR b57":3100,"PRR b56":500},"day":"2026-11-20","members":15873,
 "minutes":1440,"new_members":210,"peak_at":"18:05Z","peak_online":402,"races":180,
 "racers":234,"refused":{"attestation":900},"results":41642,"syncs":610000}
```

- **`minutes`:** the per-minute samples taken. Under 1440 means CC was
  down part of the day, so `peak_*` and the 5-minute deltas can be low.
- **`active`, `races`, `racers`:** not affected by downtime. `active`
  survives restarts through `day.json`. `races` and `racers` are read from
  the OMP results.

`day.json`: `{"day", "seen": {hash: build label}, "counts", "peak": [n, t],
"minutes"}`. hash = `HMAC-SHA256(server key, "metrics:<day>:<id>")`, first
16 hex digits. A player is counted under the build of their latest sync
that day. When CC starts and finds a `day.json` from an earlier day (CC
was down at midnight), it writes that day's daily line from the file
first.

Backfill line (`backfill.jsonl`): `{"day", "races", "racers", "results",
"uploaders", "backfill": true}`. CC uses a day from it only when
`daily.jsonl` has no line for that day.

## 3. Memory and start

- **Memory:**
  - the 5-minute lines of the last 7 days (2,016 lines);
  - hourly sums for 90 days (2,160 entries);
  - every daily line;
  - today's id → label map: about 4k entries, about 100 KB on disk.
- **At start,** CC reads only the monthly files that can hold the last
  90 days.
- **Bad lines:** a bad line is skipped and logged:
  `metrics <file>: line N not read, skipped`.
- **Write failures:** a failed write is logged and never stops a request
  or the timer. A failure inside the timer logs `metrics: failed (...)`.

## 4. API

`GET /prr/api/stats?range=R` (R = `24h`, `7d` (default), `30d`, `90d`,
`all`; anything else = 400):

```json
{"range":"7d","updated":"2026-11-20T18:07Z","step_s":300,
 "fields":["t","online","racing","rooms","lobby","races","results","new_members","members"],
 "points":[[1795132800,214,18,3,1,6,152,4,15873], ...],
 "days":[{"day":"2026-11-19","races":7,"racers":5,"results":9,"uploaders":3,"backfill":true}, ...],
 "today":{"day":"2026-11-20","active":2100,"peak_online":402,"peak_at":"18:05Z", ...},
 "heatmap":[[24 values or null] x 7],"heatmap_days":28}
```

- **`30d`, `90d`:** `step_s` is 3600 and the fields are `t, online_avg,
  online, racing, races`.
- **`all`:** no `points`, only the days.
- **`heatmap`:** row 0 = Monday, columns = UTC hours. Each value is the
  average of the hourly average online, over the last 28 days. The page
  shifts it to the viewer's time zone.
- **Headers:** `Cache-Control: max-age=60`, `X-Robots-Tag: noindex`. The
  public 120-a-minute per-IP limit applies.
- **`GET /prr/api/admin/stats?range=R`:** needs the site login of a
  `--lb-admins` member (401 without a login, 403 for others). It adds
  `syncs, refused, builds` to the 5-minute fields and `syncs, refused` to
  the hourly ones, and `syncs, refused, builds` to the days and today. It
  sends `Cache-Control: no-store`.

## 5. Size

- **5-minute lines:** about 300–400 bytes each (more with many build
  labels), 288 a day. That is about 100 KB a day, 3 MB a month, about
  36 MB a year. They are kept forever (Tom, 2026-11-14) and never
  rewritten.
- **Daily lines:** under 1 KB each.

## 6. Reproduce

```bash
python3 tools/tests/rr3_cc_metrics_test.py
python3 tools/rr3_metrics_backfill.py --out -      # print only, on the box in ~/rr3
python3 tools/rr3_metrics_backfill.py              # writes data/metrics/backfill.jsonl
```
