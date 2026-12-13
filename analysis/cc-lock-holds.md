# CC: what holds the server lock for seconds to minutes (research, 2026-12-03)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1413. Related: #1332 (item 2, link/check holds), #1295 and
[cc-restart-rush.md](cc-restart-rush.md) (refusals after a restart),
[cc-overload.md](cc-overload.md). Code: `tools/rr3_cc_server.py` v7.04, as
live on the box since 2026-12-03 17:30 UTC. Data: read-only commands Tom
ran on the box on 2026-12-03 (~7.5 h of `cc.log`, IPs and ids masked).
No code change, no build.

## 1. Reading the numbers

- `lock held` on a `slow:` line is the wall-clock time that request's own
  thread held the server lock (`TimedLock`). It includes any time the
  holder spends **waiting while holding**: on another lock, on the disk,
  on swap, on the GIL.
- Requests queued behind a long hold get `slow:` lines with a long
  `lock wait`, not a long `lock held`. Most of the ~1–3k `slow:` lines per
  10 min are such waits.
- The lock watch (`--lock-watch-s`, default 10 s) logs the holder's stack
  ("`lock: held N ms by … : <stack>`") at 10 s and every 30 s after, and a
  "`…, released`" line with the total.

## 2. The holders, largest first

| holder | lock held | when | cause |
|---|---|---|---|
| `GET /prr/api/matches` (site) | **122.8 s**, **107.4 s** | 1–2 min after the 17:30 and 17:42 starts | replay index built from scratch under the lock (§3) |
| `POST /prr/api/member/move` (admin) | 73.9 s, 42.5 s | 15:37, 15:39 | race history read and rewritten under the lock (§5) |
| `POST /prr/api/me/link/check` | 54.9 s, then 3.0–7.5 s ×6 | 17:23–17:24 (one burst also 10:52) | two full `deepcopy`s of CC's data (§4) |
| `POST /prr/api/me/link/join` | 4.4 s, 7.1 s | after the check bursts | same as link/check |
| `POST /CC_Sync.php` | 2.0–6.8 s, ~6 an hour | spread; 4 of the 8 worst within 2 min of a start | not traced yet (§6) |
| `GET /rr3/live/...` (asset) | 4.6 s, once | 17:32:03, 2 min after a start | not traced (§7) |
| `PUT /save/...` | 3.3 s, once ≥ 2 s | 16:40:41 | saves lock inside the server lock (§6) |

## 3. Replay index: 100+ s after every start

Stack, the same in every `lock:` line:
`web_answer → public_answer → race_head → ReplayIndex.for_record → refresh → summary → read → gzip.read`.

- `ReplayIndex` keeps each replay's summary (`stamps`, `entries`) in
  memory only.
- After a start the first site request that lists matches (`race_head`
  for each record) calls `refresh()` **under the server lock**.
- `refresh()` then gunzips **every** replay file to build its summary.
  `read()` unpacks the whole file, up to 32 MB.
- Box: `data/replays` holds **10,101 files, 733 MB** (gzip). That is
  ~11–12 ms a file, ~2 minutes in all.
- After that, every 10 s (`REPLAY_SCAN_S`) a `refresh()` lists and `stat`s
  all 10,101 files under the lock, and gunzips only new ones.
- This is the "~130 s hold of the server lock 1.5–3 min after every start
  (holder not found yet)" of [cc-restart-rush.md](cc-restart-rush.md) §6,
  which caused 77 % of the refusals after a restart. It grows with the
  replay folder.

## 4. link/check and link/join: two copies of everything

Stack: `link_answer → MemberMove.link → state → copy.deepcopy` at 10 s,
then `link` (`before = copy.deepcopy(st)`) at 40 s.

- `MemberMove.state()` makes a `deepcopy` of **all** of CC's data:
  - every time (~127k entries) and the whole ghost index (~122k);
  - mail, claims and the saves slots;
  - OMP leagues, matches and rooms.
- `link()` then copies the result a second time (`before`).
- Both copies are made under the server lock and the saves lock, also
  for `me/link/check`, which is only a dry run.
- A player who presses "check" several times freezes CC each time. Two
  copies of a ~2 GB heap with 734 MB of it in swap (§8) touch every page,
  which is how one check reached 55 s.
- This answers #1332 item 2.

## 5. Admin member/move: race history under the lock

Stack: `rr3_member_move.merge → merge_history → history_lines` at 10 s,
then `apply_ops → relabel_history` at 40 s. The move reads and rewrites
`rr3-race-history.jsonl` under the server lock. It goes through the same
`state()` copy as §4 as well. Admin only, but 74 s.

## 6. Cloud saves: the server lock waits on the saves lock

Code only. The box shows one `PUT /save` hold ≥ 2 s in 7.5 h, so this is
small next to §3–5.

- `PUT /save/...` holds `saves.lock` (not the server lock) while it
  writes the save, `fsync`s it and its folder, and rewrites `slots.json`.
- These take `saves.lock` **inside** the server lock:
  - `PUT /save` itself (`slot_member`) and `GET /save` (`restore_member`);
  - syncs with 10660, 10661, 47 or 22 (`new_slot`, `done`, `list_reply`,
    `corrupt` in `answer_for`);
  - `link/check` and `link/join` (`LINK_DEFER`).
- So one upload's `fsync` on a busy disk keeps the server lock held by
  whichever request is queued on `saves.lock`.
- The upload does **not** run `save_check`. 47 does (`list_reply` →
  `checked`), under both locks, for versions not in the check cache, which
  is empty after a start.
- Near the 17:24 and 17:43 sync holds there are 10660 syncs and a stored
  `PUT save`. That is consistent with this, but doesn't prove it.
- What the other sync holds (2–6.8 s, ~6/h) are doing is not known. A
  slow sync can't be matched to its request line: the request line has no
  IP and the slow line has no number. `--lock-watch-s 2` for one evening
  would name them.

## 7. Asset GET

- Under the lock, `GET /rr3/live/...` runs `assets.get()` → `refresh()`.
  That is an `os.walk` and `stat` of each asset set, at most once a second
  each, plus two in-memory updates (`LIVE_SEEN`, `ASSET_UPTAKE`).
- When an asset file has changed, `refresh()` **rebuilds the whole pack
  with zlib level 9** under the lock.
- The one 4.6 s hold came 2 minutes after a start. Not traced.

## 8. The box: CPU, disk, swap (2026-12-03 ~18:24 UTC)

- **CPU is not the limit** (#1413 Q4):
  - 4 cores, load average ~2.8;
  - CPU pressure some 3 %, full 0 %;
  - vmstat 16–23 % user across 4 cores.
- CC can use one core (the GIL) and runs at ~78 % of it: some room, not
  much.
- **Disk:** I/O pressure full avg10 3.4 %, avg300 7.8 %; top shows ~10 %
  wait.
- **Swap:**
  - CC's unit has 1.87 GB in RAM and **734 MB in swap** (peak 754 MB,
    whole-run peak 3.0 GB);
  - no MemoryHigh/MemoryMax; `vm.swappiness` 60;
  - steady swap-out of 0.3–3.8 MB/s with 66 MB free and ~6 GB of page
    cache;
  - CC: ~170 major faults a minute at rest.
- A holder that touches swapped-out pages (the copies in §4) waits on the
  disk while holding the lock.

## 9. Fix options (not decided; one patch session each)

| | Change | Removes | Cost |
|---|---|---|---|
| F6 | Replay index outside the server lock. Build it in a background thread at start and for the 10 s rescans, then swap in the finished dicts under the lock (`replay: null` until ready). Keep the summaries in a cache file (path, mtime, size → summary) so a restart unpacks only new files. | §3: the 100+ s hold after every start, most of #1295 | Small to medium; `ReplayIndex` is self-contained |
| F5 | Link without full copies. `link/check` builds its preview only from the members involved; `join` and the admin move copy only what the merge changes, once. | §4, §5 copy part | Medium: needs a look at `rr3_member_move.merge` |
| F5a | Stopgap: one `link/check` per member per 30 s | The bursts | Small |
| F7 | `member/move`'s race history pass outside the lock | §5 | Medium |
| F1 | `PUT`/`GET /save` read the slot member under `saves.lock` before taking the server lock | §6, the PUT/GET part | Small |
| F2 | No disk I/O under `saves.lock` where the server lock can wait on it (write and `fsync` outside it, deferred `slots.json`, 47's `save_check` outside the server lock) | §6 | Medium |
| F3 | Asset `refresh()` and pack rebuild outside the server lock | §7 | Small |
| Box | `vm.swappiness=10` (Tom / deploy coordinator, not CC code) | Part of §8 | None |

Until F6 and F5: admin moves and links at quiet hours.

## 10. Open

- The sync holds of 2–6.8 s: `--lock-watch-s 2` for one evening (Tom's
  go; the deploy coordinator applies it).
- Whether GC pauses add to the holds: not measured (a small diagnostic
  could log collections ≥ 100 ms).

## 11. Sync holds of ~1 s on v7.39: the in-game boards (2026-12-12)

Data: the deploy coordinator's `slots:` lines (16:28–16:30 UTC, 814
online: `lock held max` 756–1058 ms in `POST /CC_Sync.php`, `lock wait
max` 0.9–1.9 s), and read-only commands Tom ran on the box. Comments on
#1413: 7655950938, 7655997992.

- **The log can't name the cause by itself.**
  - `lock held` is a request's total; a sync holds the lock once, around
    `answer_for`, for all its subsyncs.
  - The lock watch logs stacks only from 10 s.
  - A `slow:` line can't be matched to its request line: the request line's
    time is taken after the body is read, and `took` runs from the request
    line to the end of the reply.
- 16:00–16:51 UTC: 46 sync `slow:` lines with a hold ≥ 500 ms (most
  0.8–1.3 s, the longest 3.1 s), often with almost no wait first.
- **GC:** a full collection on Python 3.14 pauses ~700 ms per ~4.5 M
  tracked objects (measured off the box; 3.14 still collects in one go).
  The profile below shows no sign of it being the main cost.
- **py-spy `--gil`, 300 s, v7.39 at ~800 online:**
  - 34 % of CC's GIL time is in `answer_for` (under the lock);
  - `Times.rows` alone is 17.9 % (`group_answer` 10484 9.8 %,
    `leaderboard_rows` 10477 8.7 %, `omp_board_rows` 2.1 %);
  - JSON encoding is 15.7 %, about half of it the data writer's encode of
    the whole times file and ghost index, under the server lock (F12).
- **Board requests, 16:00–17:00 UTC** (request lines):

  | event | requests | rows |
  |---|---|---|
  | 33695 | 12,748 × 10477 + 12,417 × 10484 | 3,146 |
  | 61264 | 466 | 12,289 |
  | 2967–2970 | 106–814 each | ~9,030 |

  Every request rebuilt the whole board under the lock (entry check,
  hide/ban/held check, name, a new row dict, then a sort): ~100 M rows
  an hour, three quarters of them for 33695.
- **Why ~0.2 s of work becomes ~1 s held:** at ~70 % CPU with ~300
  threads, the lock holder also waits for the GIL behind threads that
  run outside the lock.

**Fix F11, CC v7.41** (Tom 2026-12-12: "go ahead with F11 and F12, 5 s is fine"):
- Each event's public board is built once and kept up to
  `BOARD_CACHE_S` (5 s).
- The board is dropped at once when:
  - a new best is stored on its event (`Times.save(events)`), or any
    other `Times.save()` (which drops every board);
  - the ban, tester, blocklist, shadow, link or member lists change
    (`static_kinds`);
  - the `--names` file changes, or a player is renamed.
- A held flag changed without `save()` reaches other players' boards
  within 5 s.
- The asking player's own row always comes from their live entry, placed
  where the stable sort puts it.
- Friends' and admin views are built as before.
- Off the box, a 12,000-row board: ~65 ms built, ~0.05–1 ms from the
  cache. Test: `tools/tests/rr3_cc_board_cache_test.py`.
