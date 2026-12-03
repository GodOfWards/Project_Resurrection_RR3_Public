# CC memory: the hourly `mem:` line and caps (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

CC (`tools/rr3_cc_server.py`) used more memory the longer it ran: about
60 MB an hour on v5.86, 1.5 GB plus swap after 21 h on v5.85 (issue #664).
A restart reset it. Detailed version:
[details/cc-memory-details.md](details/cc-memory-details.md).

**Status (2026-11-12):** in `rr3_cc_server.py` **v5.89**, with a test
(`tools/tests/rr3_cc_memory_test.py`). Not deployed yet.

## What the code review found

Every cache CC keeps per IP, per token or per player key was already
capped or expired. No structure grew with each request. Two causes are
left, and v5.89 tells them apart on the live server:

- **Fragmentation:** CC answers every connection on its own thread, and
  some requests use buffers of several MB (save uploads, save checks,
  writing the times file). glibc keeps freed memory in per-thread arenas
  and rarely hands it back.
- **Real data:** all best times, the ghost index and every OMP match
  record stay in memory for the whole run (they are also on disk).

## What v5.89 changes

- **A `mem:` log line once an hour** (`--mem-s S`, default 3600; 0 = off).
  It gives the RSS, uptime, thread count, `gc` counts and the size of
  every dict, list and set CC keeps. Then it calls glibc `malloc_trim(0)`
  and gives the RSS after it.
  - A big drop after the trim means fragmentation, and the trim itself
    hands that memory back every hour.
  - A size that climbs hour after hour names the structure that leaks.
  - The sizes are found by walking CC's objects, so a structure added
    later shows up without changing the line.
- **Caps** on the few counters that were bounded only by the number of
  players:
  - wrong login codes per player (15 min), per IP (1 h, at most 10,000
    IPs), and friend requests per player (1 day): old entries are now
    dropped, at most one sweep a minute;
  - the cloud-save check cache: at most 4,096 files.

## Reading the line

    [----] 14:00:00.012 mem: rss 612 MB, 431 MB after malloc_trim (-181 MB); up 13.0 h; threads 41; gc 312/4/2; sizes: friends.fails 3, results.records 18210/..., times.data 312/45210, ...

`312/45210` is a dict and the total count of what its values hold (events,
rows). Only non-empty structures are listed.
