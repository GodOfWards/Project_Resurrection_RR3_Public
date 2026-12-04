# CC start-up time: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../cc-start.md](../cc-start.md). Tool: `tools/rr3_cc_server.py`
v6.18 and v6.38 (issue #833). Test: `tools/tests/rr3_cc_start_test.py`.

## 1. The problem (devel's box, 2026-11-16)

`cc.log` around the v6.17 start at 03:51:40 UTC:

```
[----] 03:51:41.752 lb-admins …: 6 member(s) …
[----] 03:54:59.292 race history /srv/rr3/data/rr3-race-history.jsonl: line 46911 not read, skipped
rr3_cc_server.py v6.17. Listening on …
```

3 min 17 s with nothing logged. Between those lines `main()` loads the
floors, attestation, server key, times, ghosts, time clears, cloud saves,
friends, held times, OMP results and the race history. A restart four
minutes after another one answered in 40 s, which points to disk reads
(a warm page cache) more than to parsing.

## 2. Timed steps (`StartSteps`)

`main()` creates `StartSteps(boxlog)` right after parsing the arguments.
Each load step runs in `with steps.step(name) as st:`; the step may set
`st.items` (a text such as `123 ghost(s)`). When the step ends one line is
logged:

```
[----] HH:MM:SS.mmm start <step>: [<items> ]in <X> ms
```

Just before the `Listening on` line:

```
[----] HH:MM:SS.mmm start: ready in <X> ms (slowest: <step> <ms> ms, <step> <ms> ms, <step> <ms> ms)
```

X counts from `StartSteps` creation (after argument parsing), not from
process start (Python's own start and the import are a fraction of a
second). The report modes (`--held-report`, `--lb-banned-report`,
`--stats-report`, `--floors-suggest`, `--ratings-report`) may print some
`start` lines before their report; they end before `ready`.

| step | what it covers | items |
|---|---|---|
| floors | `--lb-floors`, `--event-index` | |
| attestation | `rr3_attest.Attestation` (state file; the revocation list refreshes in a background thread) | |
| server key | `server.key` | |
| times | `Times`: leaderboard, members, usernames, claims, mail | times, events, members |
| ghosts | `Ghosts`: index and the stored-ghost check (§3) | ghosts, files read and validated |
| times cleared | `--times-cleared` | |
| cloud saves | `CloudSaves` (with `--cloud-save`) | |
| friends | `Friends`: secrets, friends, details, sessions | |
| held times | `apply_actions()`, `recheck_all()` | |
| omp results | `OmpStore`: open matches, settled results | settled records |
| race history | `RaceHistory` with `Times.learn_history` (t8's table) | lines, car/PR keys, time in learn_history |
| omp ratings | `OmpRatings` | |
| omp leagues, invites, rooms | `OmpLeagues`, `OmpInvites`, `OmpSelectorRooms` | |
| mp laps | `OmpLaps` (`--mp-laps`) | |
| replays | `ReplayIndex` (`--replays`) | v7.05 (#1413): only loads `--replays-cache`; the folder is scanned after the start, in the `replay-scan` thread |
| metrics | `Metrics` (`--metrics`) | |

## 3. Ghost check cache (`ghosts/checked.json`)

Since v5.42 `Ghosts.check_stored()` reads every `<member>_<event>.bin`
named in `ghosts/index.json`, unpacks it (`blob.unwrap`, zlib) and runs
`validate_ghost` (record, sample times, node block, event/car/lap against
the index; v7.03 also sample positions finite and within ±100,000), and moves a failing file to `ghosts/rejected/`. Measured on
made-up data in a cloud container, files in page cache: 20,000 ghosts of
a 60 s lap (2.8 KB each) take 8.4 s, of which 0.15 s is reading and the
rest unpacking and validating (about 0.42 ms per ghost). Real ghosts are
often longer laps, devel's CPU may be slower, and a cold disk adds a
random read per file.

v6.18 keeps `ghosts/checked.json` (`Ghosts.CHECKED_FILE`):

```json
{"<member>_<event>": [size, mtime_ns, car, lap_ms], ...}
```

for each ghost that passed. At start, for each ghost in the index:

1. `os.stat` the file; missing: skipped, as before (the entry stays).
2. The car list (`--cars`): a car not in it is rejected, without reading
   the file (as before; the list can change between starts).
3. `[size, mtime_ns, car, lap_ms]` equal to the kept one: passed, not
   read. Otherwise the file is read and validated as before
   (`Ghosts.checked` counts these).
4. Rejected ghosts move to `ghosts/rejected/` and leave the index; the
   others go into the new `checked.json`, written (via a `.tmp` file and
   `os.replace`) only when it differs from the old one. A write error is
   logged and costs only a full check at the next start.

A new ghost (10694 link) replaces its file, so its mtime (and usually
size) changes and it is checked again at the next start, as are ghosts a
member move renamed (new names). A missing or unreadable `checked.json`
means every ghost is checked, as before v6.18. Nothing else reads the
file; it can be deleted at any time.

### 3.1 v6.38: kept ghosts join the cache

Before v6.38 the paragraph above held: every ghost linked since the last
start was checked again at the next start. On devel's box that was 7,708
files and 133 s after 34 h (about 17 ms per file, cold disk). v6.38:

- `Ghosts.checked_map` is the cache in memory (`check_stored` sets it to
  the `new` dict above). `checked_dirty` marks it changed since the last
  write, `checked_saved` is the last write's time.
- `Ghosts.link` (10694): after `validate_ghost(body, event, car, lap_ms)`
  passed and the file was moved to `<member>_<event>.bin`,
  `note_checked(name)` stats it and stores `[size, mtime_ns, car,
  lap_ms]`, the same stamp `check_stored` compares. If the stat fails the
  entry is removed instead (the file is checked at start).
- `unnote_checked(name)` removes an entry: `Ghosts.forget` (a rejected
  held time), `TimeClears.take_ghost` (a player's clear) and
  `TimeClears.restore` (the file comes back from `cleared/` without
  being validated now, so it is checked at the next start). A member
  move's renamed ghosts are not in the cache and are checked at start, as
  in v6.18.
- `Ghosts.save_checked(lock, now, force)` writes `checked.json` when the
  map changed and either `GHOST_CHECKED_WRITE_S` (300 s) passed since the
  last write or `force`. The map is copied under the server lock and
  encoded and written outside it, to `checked.json.tmp`, then
  `os.replace`. A second lock (`checked_write`) keeps the writer thread
  and the stop from writing at once. A failed write marks the map changed
  again and raises `OSError`.
- `save_checked_logged` logs `ghost check: saved N ghosts (K KB) in X ms`
  (` (stop)` when forced) or `ghost check: save failed (...); kept in
  memory, tried again`. `start_checked_writer` is a daemon thread calling
  it every 50 s (`GHOST_CHECKED_WRITE_S / 6`); `main` starts it after the
  friend details writer and calls it with `force=True` in the stop's
  `finally`, after the friend details.
- `check_stored` itself writes through `save_checked(force=True)` when
  the start's map differs from the file.

Nothing CC answers changes. Test: `check_kept_ghosts` in
`tools/tests/rr3_cc_start_test.py`.

## 4. Race history (`RaceHistory`)

Measured: 50,000 lines (9.5 MB) with `Times.learn_history` take about
0.5 s (0.2 s of it in learn_history), so the race history was not the
slow step and still loads at start, before the server listens.

Writes (v6.18): `RaceHistory.add` builds the upload's lines as before and
`RaceHistory.append` writes them with one `os.write` on a descriptor
opened `O_WRONLY | O_APPEND | O_CREAT` (a loop finishes a short write,
which a regular file doesn't do in practice). Before v6.18 a buffered
text file was used; a stop (SIGTERM ends the main thread while request
threads are daemon threads) could cut a line, and the next append was
then glued onto it.

Load (v6.18): the file is read whole (`rb`) and split on `\n`. When it
does not end with `\n` (`RaceHistory.cut`), the next `append` writes a
`\n` first. A line that is not valid JSON or lacks a field is skipped and
logged:

```
race history PATH: line N not read, skipped (B bytes[, no newline at the end of the file]): '<first 80 characters>'...
```

`RaceHistory.bad` counts them; `each_ms` is the time spent in the `each`
callback (t8's table), shown on the `start race history` line.

## 5. Not changed

Every answer to phones and the site, the files' formats (the race history
lines, `ghosts/index.json`), the order of the load steps, and the
`Listening on` line.
