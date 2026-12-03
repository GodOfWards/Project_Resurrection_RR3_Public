# CC start-up time: timed load steps and the ghost check cache (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

On devel's box a CC restart (`rr3_cc_server.py` v6.14, v6.17) took about
**220 s** before it answered anything (issue #833). No phone got an
answer in that time, so restarts were only safe at quiet hours. The stop
was fast; the start was slow, and the log said nothing for 3 min 17 s.
Detailed version: [details/cc-start-details.md](details/cc-start-details.md).

## What v6.18 changes

- **Every start-up load step is timed in the log**, so the next slow start
  shows which step it is:

  ```
  [----] 03:51:41.760 start ghosts: 31234 ghost(s), 0 file(s) checked in 412 ms
  [----] 03:51:42.300 start race history: 46911 line(s), car stats 812 car/PR (t8 table 210 ms) in 540 ms
  [----] 03:51:42.320 start: ready in 1350 ms (slowest: race history 540 ms, ghosts 412 ms, times 180 ms)
  ```

  (Example numbers.) The steps: floors, attestation, server key, times,
  ghosts, times cleared, cloud saves, friends, held times, omp results,
  race history, omp ratings, omp leagues/invites/rooms, mp laps, replays,
  metrics.
- **The ghost check no longer re-reads unchanged ghosts.** Since v5.42 CC
  read, unpacked and validated every stored ghost file at every start.
  On made-up data (20,000 ghosts) that alone took 8.4 s with every file
  already in memory; on devel's box, with a cold disk and more ghosts,
  it is the likely cause of the minutes. CC now keeps
  `ghosts/checked.json`: for each ghost that passed, its file size and
  modification time and its index entry's car and lap. An unchanged
  ghost is not read again (8.4 s → 0.1 s); a changed one is validated as
  before and moved to `ghosts/rejected/` if it fails. The car list
  (`--cars`) is still checked for every ghost. Deleting `checked.json` is
  safe: the next start checks every ghost again.
- **The race history was not the slow step**: 50,000 lines plus the t8
  usual-stats table load in about 0.5 s. It is unchanged except for:
- **No more cut or glued race history lines.** Lines are now written in
  one `os.write` on an append-only descriptor, so a stop can't leave half
  a line. If the file already ends with a cut line (from a stop before
  v6.18, as line 46,911 on devel's box), the next write starts with a
  newline, so the new line is not glued to the cut one. At start a bad
  line is still skipped, now logged with its size and first 80
  characters.

Nothing CC answers changes.

## What v6.38 changes

v6.18's cache was written only by the start check, so every ghost kept
since the previous start was missing from it and was read again at the
next one. Restarts got slow again as the gap between them grew: on
2026-11-19 (v6.36), 34 h after the previous restart, `start ghosts:
46421 ghost(s), 7708 file(s) checked in 133234 ms` (150 s to answer); on
2026-11-22 (v6.37), after two days, 225 s. A restart soon after another
took 20 s.

- **A ghost kept at upload goes into the cache.** It passes the same
  validation when the phone links it (10694), so its size and modification
  time go into the cache in memory then. A replaced ghost gets its new
  entry; a forgotten (rejected held time), cleared or restored one is
  removed (a restored one is checked at the next start).
- **The cache is saved while CC runs and at stop**, atomically (`.tmp`
  file, then rename), at most every 5 minutes when it changed
  (`GHOST_CHECKED_WRITE_S`) and once more at stop:

  ```
  ghost check: saved 46512 ghosts (2362 KB) in 40 ms (stop)
  ```

  (Example numbers.) After a crash, only the ghosts kept since the last
  save are checked again.
- **Safety unchanged:** a ghost whose file size or modification time no
  longer matches its entry is still read and validated at start, and the
  car list is still checked for every ghost.

## Status

v6.18: deployed 2026-11-16; the second restart answered after 5 s.

v6.38: written 2026-11-22, tested with made-up data only
(`tools/tests/rr3_cc_start_test.py`); not deployed. The first start
after the v6.38 deploy is still slow: the ghosts kept under v6.37 are not
in the cache yet, so it checks them once. From the next restart on, only
the ghosts kept in the last 5 minutes before a crash are checked (none
after a clean stop).
