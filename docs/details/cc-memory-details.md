# CC memory: the hourly `mem:` line and caps (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../cc-memory.md](../cc-memory.md). Issue #664. Tool:
`tools/rr3_cc_server.py` v5.89. Test: `tools/tests/rr3_cc_memory_test.py`.

## 1. The problem

| Version | After start | Later |
|---|---|---|
| v5.85 | – | 1.5 GB RSS + 397 MB swap after 21 h |
| v5.86 | 397 MB at 3 min | 585 MB at 3 h (peak 750 MB + 76 MB swap), ~60 MB/h |
| v5.87 | 247 MB at start | being watched |

Load: about 1,000 requests a minute, 1,200+ members. When the box swaps,
CC, MP, the asset server and the site all slow down.

## 2. What CC keeps in memory (v5.87 review)

**Capped or expiring:**

| Structure | Bound |
|---|---|
| handler `gate_cache` (asset gate) | `ASSET_GATE_CACHE_MAX`, `ASSET_GATE_CACHE_S` |
| handler `pending`, `last_build` | `PENDING_SECRETS_MAX` (10,000) |
| `RateLimit.hits` | `PUBLIC_IPS_MAX` (10,000) |
| `LiveSeen.last` | `LIVE_KEYS_MAX` (20,000) |
| `Times.new_by_ip` | `NEW_PLAYER_IPS_MAX` (10,000) |
| build gate `_seen` (`rr3_build_policy.py`) | `cache_max` |
| attestation `_nonces` (`rr3_attest.py`) | `NONCE_TTL_S`, `NONCE_MAX` |
| ghost upload `slots` | `SLOT_TTL`, `SLOTS_MAX` (256) |
| cloud-save `slots`, `restores` | TTL, 64 each |
| OMP `open` | `MATCH_MAX` |
| OMP `recent` (settled StartMatch heads) | `MATCH_KEEP_S` (2 h) |
| invites | `INVITE_TTL_S`, `INVITE_ROOMS_MAX` |
| login `sessions`, `used` codes | `SESSION_S`, `SESSIONS_PER_PLAYER`; 4 login periods |
| `CappedHTTPServer.ip_open` | entry dropped at 0 connections |
| `slots:` statistics | fixed counters, reset every minute |
| `Times.notes` | reset on every sync |
| server threads | `daemon_threads = True`: no thread list is kept |

**Bounded by players only (fixed in v5.89 where marked):**

| Structure | Before v5.89 | v5.89 |
|---|---|---|
| `Friends.fails` (wrong codes per player key) | never pruned | dropped `LOGIN_LOCK_S` after the last wrong code |
| `Friends.ip_fails` (wrong codes per IP) | never pruned | dropped 1 h after the last; at most `FRIENDS_IPS_MAX` (10,000) IPs, least recent dropped |
| `Friends.sent` (friend requests per key) | never pruned | dropped 1 day after the last |
| `CloudSaves.check_cache` (save file -> check result) | one entry per file | at most `SAVE_CHECK_CACHE_MAX` (4,096), oldest dropped |
| `Times.skipped`, `shadowed`, `Friends.differs_logged`, `candidates` | one per player | unchanged |

`Friends.prune(now)` runs from `check_login()` and `act()`, at most every
`PRUNE_S` (60 s).

**Grows with real data (also on disk, unchanged):** `Times.data`, the
ghost index, OMP `records`, `by_id`, `by_member`, `pids`, top counts,
attestation `state`. If the `mem:` line shows these growing at the RSS
slope, the next step is to keep old OMP records out of memory (not done).

## 3. The `mem:` line

`start_mem(roots, every)` starts a daemon thread. Every `every` seconds
(`--mem-s`, default `MEM_S` = 3600; 0 = no thread) it prints:

    [----] HH:MM:SS.mmm mem: rss B MB, A MB after malloc_trim (±D MB); up H h; threads T; gc g0/g1/g2; sizes: name len[/inner], ...

- `rss`: `/proc/self/statm` field 2 × page size (`rss_kb()`); `?` where
  there is no `/proc`.
- `malloc_trim`: glibc `malloc_trim(0)` through `ctypes`
  (`malloc_trim()`); skipped where there is no glibc, and then only `rss`
  is shown.
- `threads`: `threading.active_count()`; `gc`: `gc.get_count()`.
- `sizes` (`mem_sizes(roots, depth=2)`), read under the server lock:
  every attribute of each root that is a `dict`, `list`, `set` or
  `frozenset` is listed as `root.attr len`. Attributes that are objects of
  CC's own modules (`rr3_cc_server`, `rr3_*`) are walked one level more
  (`results.ratings...`, `handler.limiter.hits`). For a dict whose values
  are containers, `/inner` is the sum of their lengths. Empty ones are left
  out, and each container is counted once.
- Roots (in `main()`): times, ghosts, friends, saves, results,
  attestation, build_policy, blocklist, hidden, schedule, trusted, the
  server, the handler's own state (`Handler.mem_state`: `gate_cache`,
  `pending`, `last_build`, `limiter`), LiveSeen, invites, selector rooms,
  ratings, leagues, news, prizes, floors, MP status.
- If an exception happens, the line says `mem: failed (...)`, and CC
  keeps running.

The line contains no IPs, keys or member ids, only names and counts.

## 4. Test

`python3 tools/tests/rr3_cc_memory_test.py`:
- 20,000 wrong login codes from 20,000 IPs and 3,000 keys keep at most
  `FRIENDS_IPS_MAX` IPs, and each window then empties its counter;
- 100 checked save files with the cap at 40 keep the newest 40;
- the older caps hold: `Times.allow_new`, `RateLimit`, `LiveSeen`, ghost
  slots, OMP open matches and settled heads;
- `mem_sizes` finds `friends.fails`, `handler.limiter.hits` and a dict
  root's inner count, and doesn't walk objects of other modules;
  `mem_line` has every part; `--mem-s` parses.

## 5. Reading the result on the box

- RSS drops a lot after `malloc_trim` hour after hour: the cause is
  fragmentation. Next step (deploy side): `MALLOC_ARENA_MAX=2` in the
  `rr3-cc` unit's environment.
- A size grows like the RSS: that structure is the cause; cap it.
- Neither: the growth is in Python objects that are not tracked (look at
  `gc` and `threads`).
