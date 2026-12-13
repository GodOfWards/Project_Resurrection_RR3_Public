# CC load: memory and CPU on the box (research, 2026-12-10)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1653. On 2026-12-10 `rr3_cc_server.py` (v7.32–v7.33 on the box)
had used 6 h 01 min of CPU in 6 h 35 min (~91% of one core) with ~570
players online, and its RSS was 2.78 GB. The question was whether the
memory keeps climbing and what uses the CPU. Earlier memory work:
[docs/cc-memory.md](../docs/cc-memory.md) (#664, the hourly `mem:` line).
Connection limits: [cc-overload.md](cc-overload.md).

**Status:** memory answered (it levels off; no leak). **CPU measured**
(2026-12-11, §3.1): the top costs are the BinaryBlob checksum, leaderboard
rows and JSON encoding. Fixes 1–3 of §3.2 are in `rr3_cc_server.py` v7.36
(deployed 2026-12-11 01:53 UTC). A second profile on v7.36 (§3.4) ranked
the next ones: board ban checks, ghost upload checks, `display_name` and
the admit file, in v7.37 (not deployed); the rest are open.

**Method:** CC's own hourly `mem:` lines from `cc.log` (Tom, 2026-12-10,
8 lines covering two runs), the process flags (`/proc/<pid>/cmdline`, only
`--clubs`, `--custom-rooms`, `--mem-s` read), and a read of the code on
`main` (CC v7.35; the box runs v7.32–v7.33, no change to these parts in
between that we know of). Load during the readings: 569–577 online, 17–24
racing, 5–8 rooms.

## 1. Memory: it levels off, there is no leak

The run started at ~16:34 UTC. Its `mem:` lines:

| up | RSS | after `malloc_trim` | trim gave back | threads |
|---|---|---|---|---|
| 1.0 h | 2840 MB | 2675 MB | 165 MB | 316 |
| 2.0 h | 2666 MB | 2509 MB | 157 MB | 275 |
| 3.0 h | 2743 MB | 2562 MB | 181 MB | 200 |
| 4.0 h | 2854 MB | 2674 MB | 179 MB | 155 |
| 5.0 h | 2448 MB | 2287 MB | 161 MB | 180 |
| 6.0 h | 2756 MB | 2569 MB | 187 MB | 202 |

The run before (up 13 h and 14 h) read 2635 and 2741 MB: the same level.

- **CC reaches ~2.7 GB within its first hour**, then moves between 2.45 and
  2.85 GB with no trend. The "~7 MB/min" in #1653 was the total divided by
  the uptime, not a growth rate. The +17 MB in 29 s seen in `ps` was the
  normal swing inside that band (±200 MB from hour to hour).
- **The tables grow only with real data**, slowly (1 h → 6 h of the run):

  | structure | 1 h | 6 h | per hour |
  |---|---|---|---|
  | `times.ghosts.ghosts` (entries / inner) | 159,377 / 956,203 | 160,691 / 964,088 | ~260 |
  | `times.ghosts.checked_map` | 159,377 | 160,691 | ~260 |
  | `times.data` (events / rows) | 2,268 / 165,754 | 2,270 / 167,140 | ~280 rows |
  | `results.records` (OMP race records) | 23,681 | 24,046 | ~73 |
  | `times.members` | 52,625 | 52,859 | ~47 |
  | `times.friends.details` (players / inner) | 47,917 / 287,502 | 48,129 / 288,774 | ~42 |
  | `attestation.state` | 52,459 / 523,490 | 52,697 / 525,870 | ~48 |
  | `leagues.data` | 47,167 / 141,501 | 47,369 / 142,107 | ~40 |
  | `times.friends.kept_seen` | 2,168 | 5,851 | ~740 (ints; never pruned in a run, small) |
  | `build_policy._seen`, `handler.last_build` | 2,231 | 5,997 | ~750 (capped at 200,000) |

  At these rates the data adds a few MB a day, not hundreds.
- **What holds the ~2.5 GB:** the data CC keeps loaded for the whole run
  (it is also on disk): ghost index and its check map (~160k entries each,
  ~960k values inside), best times (167k rows), friend details (48k
  players, 289k values), attestation state (53k / 526k), leagues (47k /
  142k), OMP race history (24k records, each with ~8 player dicts and lap
  lists), members (53k), secrets (53k). Python dicts cost hundreds of bytes
  per entry, so a few million small objects make GBs. **Which table holds
  how much is not measured**: the `mem:` line counts entries, not bytes.
- **Fragmentation is part of it:** `malloc_trim` gives back 155–190 MB
  every hour, i.e. that much is freed between trims but kept by glibc. CC
  starts a thread per connection plus a `threading.Timer` thread per
  request (`handle_one_request`, ~line 19156), and glibc keeps a malloc
  arena per thread. How much of the rest is fragmentation and how much is
  live data is not measured.
- **Compared with #664** (v5.89, 2026-11-12): ~612 MB at 13 h then. The
  base is ~4× bigger now because the data grew (ghosts, members, race
  history, friend details, attestation) and new features keep more in
  memory. That growth is over weeks, with the player base, not within a
  run.

**Verdict:** no leak and no reason to restart CC for memory. On an 8 GB box
2.5–2.9 GB is room enough today. It does grow with the player base over
weeks, so it is worth measuring which tables hold it (§4, M1).

### Code read: containers with no cap

All per-request, per-IP and per-token maps have a cap or a prune (as
#664 found; still true in v7.35). Never trimmed during a run, growing
with races, players or replays: `OmpStore.records` and its indexes (whole
race history), `Times.data` / `members` / `history`, `Ghosts.ghosts` /
`checked_map`, `Friends.details` / `secrets` / `kept_seen` /
`differs_logged`, `Mail.data` (a box is pruned only when it gets mail),
`AssetUptake` seen/lists, `CarStats.seen`, `NewsBroadcast.sent`,
`ReplayIndex.entries` (bounded by MP's replay retention). `OmpLaps.rooms`
drops a room after 3–7 h, but a room with neither `launch` nor `t` is
never dropped (~line 12858); it does not show as growing on the box. No
`lru_cache`, no per-request `SSLContext`, no in-memory log buffer.

## 2. Flags on the box

No `--clubs`, `--custom-rooms` or `--mem-s` on the command line: clubs and
custom rooms on (defaults), `mem:` every hour.

**Ruled out as the CPU cause:** `settle_timer` (~line 21211) sleeps
`SETTLE_TICK_S if next_ready else 0`, and `next_ready` is only set when
clubs are on. With clubs on (the box) it sleeps 15 s. **Latent bug:** a CC
started with `--clubs off` or `--custom-rooms off` would spin in that loop
with no sleep, taking the server lock each pass (a test server, or a later
box start line). Worth a one-line fix, separate from this research.

## 3. CPU

### 3.1 The `--gil` profile (2026-12-11)

py-spy `--gil -r 100` for 10 min on the box (CC v7.33, Python 3.14.4,
~570 online): 38,851 samples, 3,455 errors, never behind. `--gil` counts
only the thread holding the GIL, so the shares below are of CC's own
Python time (CC is capped at one core by the GIL; the box has 4 cores,
69% idle). Own = time in the function itself; total = with what it calls.

| Function | Own | Total |
|---|---|---|
| `rr3_cc_blob.checksum` | 18.3% | 19.3% |
| (unnamed: native, GC, TLS) | 10.6% | |
| `Times.rows` | 8.2% | 20.5% |
| `JSONEncoder.iterencode` | 7.6% | |
| `Blocklist.member` | 3.5% | 3.6% |
| `Ghosts.top_tops` | 3.3% | |
| `Times.apply_actions` | 3.1% | |
| `rr3_cc_blob.header` | 2.9% | 4.1% |
| `Times.shown` | 2.7% | 8.0% |
| `Times.entry_problem` | 2.3% | |
| `Ghosts.speed_note` | 1.8% | |
| `rr3_cc_blob.unwrap` | 1.7% | 10.4% |
| `Times.banned` / `member_banned` | 1.6% / 1.3% | 5.6% / 5.0% |
| `answer_for` | | 37.4% |
| `prize_reply` → `PrizeList.reply` | 0.5% | 12.2% |
| `CloudSaves.put` | | 9.7% |
| `save_check` / `blob_note` | | 6.8% / 4.5% |
| `Times.hide_kind` | 1.1% | 6.7% |
| data writer / `DirtyFile.save` | | 4.7% / 3.9% |
| `group_answer` / `leaderboard_rows` | | 4.4% / 4.1% |

Per-thread CPU (`top -H`, cumulative): data writer 12.7 min, asset-scan
10, details 7.7, replay 6.9; request threads are ~85% of the total.

### 3.2 Fixes, ranked (Tom 2026-12-11: 1–3 in v7.36; 4 in v7.37, see §3.4)

| # | Fix | Saves (estimate) | Risk | State |
|---|---|---|---|---|
| 1 | **Prize list (10781):** `PrizeList.reply` built each due event's whole board (`times.rows(e, key)[1] >= 0`) to see whether the asker has a time there. `Times.has_row()` looks up their own entry: same answer, since a player always sees their own time. | most of 12.2% | low | v7.36 |
| 2 | **Blob checksum:** 4 signed bytes per `struct` read, the sum masked once, `int(a*b*c/d)` (exact here: \|a·b·c\| ≤ 2²¹). 2.9× faster on 400 KB, same result on every test input. | ~12–15% | low | v7.36 |
| 3 | **Cloud save PUT log line:** `blob_note()` no longer checksums the save again after `save_check()` passed. | ~4.5% | very low | v7.36 |
| 4 | **Board ban checks:** cache each player's hidden state (`hide_kind` → link group, blocklist, shadow, testers), cleared when one of those changes. | up to ~10% | medium (stale cache) | v7.37 (§3.4, A) |
| 5 | **Friends boards (10419):** look up only the friends' entries instead of building each event's board. | 0.2% in §3.4 | low | dropped |
| 6 | **JSON encoding (7.6%):** placed by §3.4: whole-file writes (friend details, ghost index, times, attestation) and `json.dump` in `AdmitFile.add`, `OmpLeagues.save`. | 14.2% + 6.1% | — | admit file in v7.37 (§3.4, D); rest open |
| 7 | `Ghosts.top_tops` / `speed_note` / `top_check` (~5%): full scans of the ghost index per kept ghost. | 9.3% in §3.4 | low | v7.37 (§3.4, C) |

Untested on the box: the savings are estimates from the shares above; a
profile after the v7.36 deploy measures them.

### 3.4 The profile after v7.36 (2026-12-11) and the v7.37 fixes

v7.36 on the box: one 10 s `top` sample, 79.4% CPU at 653 online (78% at
581 before): about 10% less per player, not the 25–30% estimated, so a
second profile ranked the next fixes. py-spy `--gil -r 100 --format raw`,
stopped with Ctrl-C after ~6 min (it fell behind by up to 2.5 s; a
blocking sample pauses CC, so it was cut short at peak): 21,138 samples,
0 errors, CC up 27 min (`ps`: 66.9% average since start), 660 online, 23
racing, 10 rooms. The callers are from a summary that names the 3 frames
above each watched function.

| Function | Own | Total | Called from |
|---|---|---|---|
| `Times.rows` | 5.3% | **28.2%** | `group_answer` (10484) 14.6%, `leaderboard_rows` (10477) 13.1% |
| `Times.hide_kind` | 1.5% | 19.1% | per row in `rows` via `shown`; `omp_board_rows` 3.2% |
| `Times.banned` / `member_banned` | 1.8% / 2.7% | 14.3% / 13.0% | `hide_kind` |
| `Blocklist.member` | 6.7% | 7.8% | `member_banned` |
| `JSONEncoder.iterencode` (C) | 14.2% | | `Friends.write` (details writer) 6.2%, `Ghosts.index_encode` 3.4%, `Times.times_encode` 2.0%, `Attestation.save_state` 1.5%, `AssetUptake.encode` 0.9% |
| `json.dump` (pure Python) | 1.3% | 6.1% | `AdmitFile.add` 2.8%, `OmpLeagues.save` 1.4%, `save_members` 0.2% |
| `Ghosts.link` | | 9.3% | `top_note` → `top_check` → `top_tops` 5.4%, `speed_note` 3.7% |
| `LegalStats.check` | | 5.4% | `legal_line` |
| `rr3_cc_blob.checksum` | 4.9% | | cloud save `store_upload` 1.8%, `unwrap` 1.5%, cloud save list 1.3% |
| `Times.display_name` | 2.5% | | board rows |
| friends boards (`friends_board_reply`) | | 0.2% | |

The v7.36 fixes show: the checksum fell from 18.3% to 4.9% and the prize
list is gone from the top. The board rows (28.2%, 20.5% before) are now
the largest cost: each row of each board asked `hide_kind`, which built
the player's link group 2–3 times (shadow, ban list, blocklist) and asked
the testers list.

**v7.37 (Tom 2026-12-11: "go ahead with 1–4"), not deployed:**

| | Fix | Share | Test (old v7.36 code vs new, `tools/tests/rr3_cc_cpu_test.py`) |
|---|---|---|---|
| A | **Board ban checks:** `Times.static_kinds()` keeps each player's viewer-independent hide state (`hide_static`: shadow, ban, tester) for `rows()` and the OMP board. It is a new dict whenever `hide_sig()` changes: the shadow switch and set, the member ids, the link groups, the lb-banned and testers lists (re-read as before, at most once a second), the blocklist rules. The owner's own row and held times stay per request. Other callers of `hide_kind` are unchanged (no cache). | ~16% | 1,288 `rows()` calls (6 events, 44 viewers, `friends_ok` and `show_all` on and off), the 10484 bytes and the OMP board equal at start and after each of 40 changes to those lists; a cache that never sees a change fails it. |
| B | **`display_name`:** a `{player key: name}` map of the `--names` file, built once per read of the file (first entry wins, as in the old loop). | 2.5% | every key, before and after the file changes |
| C | **Ghost upload checks:** `Ghosts.ghosts` is a `GhostIndex` (a dict that keeps its names per event in dict order), so `top_tops(car, event)` and `speed_note` read only that event's ghosts. | 9.3% | same names per event through 6,000 random changes; 1,684 `top_tops`/`speed_note` calls equal; JSON and copies are plain dicts |
| D | **Admit file:** `AdmitFile.add` (`rr3_build_policy.py` v1.6) encodes with `json.dumps` (the C encoder) and writes once. | 2.8% | same bytes after 60 adds |

On this machine (not the box): `top_tops` for one event on a 160k-ghost
index 23.8 ms → 0.02 ms; `rows()` of a 3,400-entry board 53 ms → 9 ms.
Together A–D were ~30% of the GIL-held time in this profile; the saving
is less (the cache, the per-event lists and the board itself still cost
something): an estimate, measured after the deploy with the same py-spy
command and CPU per player at peak.

**Still open, by share:** the friend details file (6.2%: the whole file,
289k entries, every `DETAILS_WRITE_S`; writing less often loses more on a
crash, Tom's call), the ghost index and times files (5.4%), `LegalStats`
(5.4%, not read), `OmpLeagues.save` (1.4%, `json.dump` with indent), the
cloud save list's checksums (1.3%), `AdmitFile.add` re-reading the file it
just wrote (`_stamp = None`; JSON decode 0.8%).

### 3.5 The profile after v7.37 (2026-12-11): MemberMove, and the v7.38 fixes

v7.37 on the box (#1661): py-spy `--gil -r 100`, 13,090 samples, ~700
online, ~16:05 UTC. `link_answer` → `MemberMove.link` (the site's
`me/link/check` and `me/link/join`) took **3,034 samples, 23% of CC's GIL
time**, run under the server lock: `cc.log` since 12:26 had 201 checks
and 27 joins (88% dry runs). Long lock holds by these requests are not
confirmed: the box's `slow:` lines show no `me/link` request holding the
lock 1 s or more outside the py-spy window (the 16:05 joins waited
11–27 s but held it 0–16 ms; the 1–15 s holds at 16:09–16:11 were
py-spy pausing CC). The saving is GIL/CPU time.

| Samples | Share | Where (v7.37) | What |
|---|---|---|---|
| 1,066 | 8.1% | `MemberMove.link` | `before = copy.deepcopy(st)`, made for a dry run too; only `write_merge` reads it |
| 842 | 6.4% | `MemberMove.state` | `copy.deepcopy(self.leagues.data)`: every member's OMP league; `merge_omp` touches only FROM's and TO's |
| 387 | 3.0% | `OmpLeagues.reload` | `state()` called `reload(force=True)`: the whole file parsed on every call |
| 219 | 1.7% | `MemberMove.state` | `copy.deepcopy(t.claims)`: every claim; `merge_claims` reads only FROM's and TO's |
| 161 | 1.2% | `OmpLeagues.save` | a join writes the leagues file (pure-Python `json.dump`, indent) |
| ~300 | 2% | | unlink's `before`, `sent_name`, `scope` |

**v7.38 (Tom 2026-12-11: "go ahead with v7.38 fixes 1–3"), not deployed:**

1. **Dry run without `before`:** `MemberMove.link(apply=False)` doesn't
   deep-copy the state a second time. Join, unlink and the admin move
   unchanged.
2. **Scoped leagues and claims:** a scoped `state(members)` (link, unlink,
   admin move; as v7.06 did for times, mail, friends, ghosts) holds only
   the members' `omp_leagues` entries and the claims whose `member` is one
   of them, with their `taken` names. `put_back_scoped` patches those
   entries into CC's tables (an entry the merge left is set, one it
   removed is popped; everyone else's untouched); `claimed_by` rebuilt as
   before. Both files are written with `sort_keys`: same bytes.
   `state()` with no members is unchanged.
3. **Leagues parsed only when changed:** `state()` stats the file on every
   call (`reload(now=True)`, no 1 s gate) and parses it only when
   `(mtime_ns, size)` differs from what CC last read or wrote, so an
   admin's hand edit is still seen at once. A failed read is worded as
   before.

Test (`tools/tests/rr3_cc_member_link_test.py`): CC v7.37, loaded from
git, and v7.38 run the same steps on identical copies of a 400-member
state (times, claims and taken names, mail, friends, leagues with forced
ones, ghosts, careers): checks and joins with keep this / other / none,
a lower id joining, the refusals (group full, unknown, linked elsewhere,
already linked, in an OMP lobby or race, keep-career), a hand edit of
the leagues file, unlinks (secondary, primary, not linked), two admin
moves and an admin link; after each step the answers, every file on disk
(bytes, backups and log rows included) and the in-memory tables are
equal. On this machine (not the box), 30,000 members: `me/link/check`
213 ms → 17 ms, `me/link/join` 865 ms → 683 ms (the join still writes the
claims and leagues files and their backups).

Expected: most of the 23% at peak (~17% of CC's GIL time): an estimate,
measured after the deploy with py-spy `--gil`. Any change in lock hold is
to be measured (the `slow:` lines of `POST /prr/api/me/link/check`), not
assumed.

### 3.6 A clean profile of v7.37 (2026-12-11), and the v7.39 fixes

v7.37 on the box (#1663), ~16:45 UTC, evening peak: py-spy `--gil
--nonblocking -r 50 -d 300`, 7,167 samples, 895 errors, no lag (CC never
paused, unlike the blocking runs of §3.4–3.5). The GIL was held in ~54% of
the sample slots; shares below are of GIL-held time.

| Share | Where (v7.37) | What |
|---|---|---|
| 5.5% own, 7.5% total (+1.2% genexpr) | `rr3_cc_blob.header` | one `POST /CC_Sync.php` parses the same header 6–10 times (`answer_for`, the handler: build label, iPhone check, shapes, apk label, secret check …) |
| 4.3% total | `player_key` | the header again, plus the HMAC, for the same bytes each time |
| 5.1% own, 5.3% total | `Times.apply_actions` | on every sync: `sorted()` of every approve/reject line of `--lb-banned`, then `data_member` + `by_member` + a data lookup per line; nearly all are no-ops (lines stay in the file after acting) |
| 4.5% total (`dumps` 1.5%, `_load` 0.6%, JSON decode) | `AdmitFile.add` | after each write `_stamp = None`, so the next `add`/`get` reads and parses the file it just wrote |

**v7.39 (Tom 2026-12-11: items 2, 3 and 5 of #1663), not deployed;
`rr3_build_policy.py` v1.7:**

2. **Header and player key once per request:** the handler starts a
   per-thread memo for the request's unwrapped body (`sync_memo(plain)`)
   and ends it in a `finally`, so no body outlives its request (syncs go
   up to 4 MB). Inside, `sync_header(plain)` and `player_key(plain, key)`
   are worked out once for that exact object; outside (tests, tools) as
   before. No caller changes the header dict. CC's `blob.subsyncs` calls
   take the header's end from it, and `blob.reply` takes the request's
   subsyncs (`rr3_cc_blob.reply(subs=)`, optional, read only), so the
   header is parsed once per sync (was 5–10 times in the test).
3. **`apply_actions` without the per-sync sort:** `Times.action_plan`
   keeps the sorted lines with each line's player key (the group
   primary's), only lines whose member has a key, and rebuilds it when
   `HiddenList.actions` (a new frozenset when the file changes), the link
   groups (replaced, never changed in place) or `by_member` (a new dict,
   or longer after `add_member`) change. Per sync only the stored time is
   looked up and compared: the same acts, in the same order, at the same
   syncs.
5. **`AdmitFile.add` keeps what it wrote:** the stamp is the written
   file's `(mtime_ns, size)` (fstat of the temp file before the rename,
   which keeps both), and the in-memory keys are what `_load` would read
   back. A write by anyone else is still read.

Test (`tools/tests/rr3_cc_cpu_test.py`, sections 5–7): CC v7.38 and
policy v1.6, loaded from git (md5 checked), run next to v7.39 / v1.7. Two
CCs over HTTP get the same syncs (Android with every header string,
Synergy only, an iPhone's typed header, no id, no or an unlisted build, a
blocked member, another or no secret; secret check log and enforce,
news-refused): same status, answer bytes, log lines, files and tables,
and `blob.header` runs at most once per sync. Two `Times` with a
4,000-line `--lb-banned` go through held and released times, added and
removed lines, a link and unlink, a new member, a replaced members table
and a removed file: the same acts, data, files and log lines after every
sync; a plan that never refreshes, or refreshes only on a file change,
fails. AdmitFile v1.6 and v1.7 through 3,000 random adds, gets, expiries,
outside writes and a broken file: same bytes, answers and log lines.

Expected: ~10–12% of CC's GIL time at peak, an estimate and an upper
bound (earlier rounds saved less than estimated). Measured after the
deploy with the same command: `sudo ~/pyspy/bin/py-spy record -p $P --gil
--nonblocking -r 50 -d 300 --format raw -o cc-gil-v739.txt`. Never a
blocking or `--native` py-spy run at peak: one stalled CC for two
minutes on 2026-12-11.

### 3.7 The profile of v7.39 (2026-12-11), and the v7.43 fixes

v7.39 on the box (#1673; md5 `3f1ded08…`, started 2026-12-11 17:49):
py-spy `--gil --nonblocking -r 50 -d 300`, 7,440 samples, 1,186 errors;
the GIL held in ~57% of the sample slots (online count not recorded).
Shares are of GIL-held time. The v7.39 fixes show: `rr3_cc_blob.header`
5.5% → 0.5% own, `apply_actions` 5.1% → 1.7%.

| Share | Where (v7.39) | What |
|---|---|---|
| 17.9% total | `Times.rows` | `group_answer` (10484) 9.6%, `leaderboard_rows` (10477) 8.2% |
| 4.7% total | `Times.hide_kind` | still per row: the v7.37 cache (`static_kinds`) was replaced whenever `hide_sig()` changed, including every new member (`len(members)`) |
| 1.8% own | `Times.display_name` | `names_by_key()` called per row |
| ~2% | pure-Python `json.dump` | `OmpLeagues.save` 1.7%, `Friends.write` via `set_secret` 0.5%, `save_members` 0.3%: `json.dump` always takes the pure-Python encoder |

**v7.43 (Tom 2026-12-12: items 1–3 of #1673; items 2 and 3 done), not
deployed.** v7.41 (#1413 F11, merged first) keeps each event's public
board for up to 5 s, so most 10477/10484 requests no longer build a board:

1. **Not done: 10484 without building the board.** It was written
   (`Times.board_times`, the sorted times without rows or names) and
   taken out again. With v7.41's cache, a 10484 is answered from the
   cached board (`rows()`) in ~0.08 ms on a 3,146-row board;
   `board_times()` would build the times every time (~2.9 ms), never
   fill the cache, and could differ from the cached 10477 while a board
   lags (up to 5 s). The 10484 stays on `rows()`, as in v7.41.
2. **Building a board, and the hide cache on a new member:**
   - A board built from the entries (v7.41's cached public board,
     `built_rows` for friends' and admin views) takes the `--names` map
     once (`board_row(…, by_key)`, `display_name(key, by_key)`; other
     callers unchanged).
   - The hide cache is no longer replaced when a member is added. When
     the only change in `hide_sig()` is `members` and `by_member` grown by
     the same n (same objects), the last n keys of `members` are the new
     ones (dicts keep insertion order; nothing ever deletes a member).
     Only their entries are dropped. A new member can change only its own
     key's answer: a rule can name the id before it exists, and a new id
     is in no link group (checked: if it is, the whole cache is renewed).
   - v7.41 keeps a board while `static_kinds()` is the same dict, so the
     cached boards that hold a dropped key are dropped too. A key that
     was never asked is on no board built with that dict.
   - A new member with no time keeps the hide cache and every cached
     board. Before, each new member replaced both, so at the box's rate
     of new players the 5 s boards were thrown away more often than they
     expired.
   - Links, lists, shadow, testers and a replaced members dict renew the
     whole cache (and so every board), as before.
3. **`json.dumps` and one write** at every one of v7.39's 24 `json.dump`
   file writes (`OmpLeagues.save`, `Times.save_members`, the indented
   `Friends.write`, `MemberLinks.save`, the other saves): the same
   arguments, so the same bytes; each write stays immediate (MP reads the
   leagues file; admins edit it by hand). On Python 3.13+ `json.dumps`
   takes the C encoder with `indent` too; `json.dump` never does.

Test (`tools/tests/rr3_cc_cpu_test.py`, section 8; sections 1–7 still
pass, and so do `rr3_cc_board_cache_test.py` and
`rr3_cc_writer_chunks_test.py`). CC v7.39 is loaded from git (md5 checked)
and run next to v7.43:
- **Boards:** two `Times` (each version with its own classes) on the same
  4,000-member data, for 8 events and 30 viewers.
  - Compared: every 10484 (competition and not), 10477 (an admin's
    included), `rows()` with friends_ok and show_all, the OMP board and
    the names.
  - Changes, 60 of them: new members with a time stored (and saved)
    before they are members and a blocklist rule naming their id before
    it exists, plain new members, ban/tester/blocklist files, links,
    shadow, names, held times with and without a previous best (saved, as
    CC does), a replaced members dict.
  - Run twice: v7.41's board cache off, and on with its clock stopped (no
    board expires, so one kept too long shows). Both runs give the same
    bytes, rows and log lines.
- **Mutation checks:** a hide cache that keeps a new member's entry
  fails, and so does one that drops the entry but keeps the cached boards
  that hold it.
- **Item 3:**
  - Every v7.39 `json.dump` site is, in v7.43, `f.write(json.dumps(...))`
    with the same arguments and nothing else changed (AST compare).
  - `json.dumps` equals what `json.dump` writes for real-shaped data with
    each argument set CC uses (checked on Python 3.13 and 3.14).
  - The leagues file (30,000 members), members, usernames, shadowed,
    links and friends files have v7.39's bytes.

Timings (`rr3_cc_cpu_test.py` section 8, in this test container, not
the box; information only):

| | Py 3.13 | Py 3.14 |
|---|---|---|
| 10477 `rows()` built, 4,000 entries (board cache off): v7.39 → v7.43 | 12.1 → 7.8 ms | 13.7 → 8.0 ms |
| 10484 with the board cache on: cached board's rows vs a `board_times()` sketch (item 1, not done) | 0.20 vs 3.3 ms | 0.16 vs 3.4 ms |
| new member + 10477, board cache on: as v7.42 → v7.43 (hide cache and cached board kept) | 36.8 → 0.03 ms | 35.4 → 0.03 ms |
| `OmpLeagues.save`, 30,000 members: v7.39 → v7.43 | 92.5 → 35.3 ms | 96.8 → 33.8 ms |

The new-member line is a member with no time on the board, so v7.43
answers from the cached board; one with a time drops that board and
rebuilds it.

Expected: smaller than #1673's ~7–10% estimate, which counted the
uncached boards that v7.41 now caches: roughly 2–5% of CC's GIL time
(the per-row hide checks and names on each board build, fewer builds
after new members, ~2% JSON encoding), an estimate and an upper bound
(earlier rounds saved less than estimated). Measured after the deploy
with the same command: `sudo ~/pyspy/bin/py-spy record -p $P --gil
--nonblocking -r 50 -d 300 --format raw -o cc-gil-v743.txt`. Never a
blocking or `--native` py-spy run at peak.

### 3.8 The hide cache not holding with a list file missing (v7.48, #1686)

A py-spy `--gil --nonblocking` profile of v7.43 on the box (2026-12-12
~22:30 UTC, 4,999 samples) still had `Times.hide_static` at 8.1% total
and `Blocklist.member` at 7.4% own: the v7.37 hide cache was not holding.

**Cause.** `--lb-testers` defaults to `data/lb-testers.txt`, which did not
exist on the box. With the file missing, `HiddenList.refresh()` (at most
once a second) assigned a new `frozenset()` each time, and
`Times._list_sig()` stood for a list by `id()` of its frozenset, so
`hide_sig()` changed every second. The hide cache was rebuilt every
second, and v7.41's board cache, kept while `static_kinds()` is the same
dict, rebuilt the boards about every second instead of keeping them
(`public_board` 11%, `group_answer` 9.8% in the same profile).
Workaround on the box (Tom, 2026-12-13): an empty `data/lb-testers.txt`.

**v7.48 (merged 2026-12-13, PR #1689; not deployed).**
1. `_list_sig` returns the frozenset itself, so `hide_sig()` compares a
   list by its members: a list re-read or rebuilt with the same members
   keeps the cache; a real change renews it.
2. `HiddenList.refresh()` keeps its objects while the file stays missing
   (same log lines).
3. Checked, not changed: `Blocklist._refresh` (rr3_build_policy) already
   keeps its objects while its file stays missing; `links.groups` is
   replaced only on a change; `AssetUpdate.tester_ids()` keeps its set
   while the file stays missing and keys no cache; the board cache key
   (`data`, `static`, the `--names` mtime) is stable with the `--names`
   file missing. `names_by_key()` rebuilds an empty map on each call
   while `--names` is missing (`names()` returns a new `{}`); nothing
   is keyed on it and it costs one empty dict, so it is left as is.

Test (`tools/tests/rr3_cc_cpu_test.py`, section 9): CC v7.47 from git next
to v7.48, both files and the blocklist missing, the lists' clock moved by
hand 0.5 s a step: same answers, log lines and files at every step. v7.48
keeps the hide cache, every cached board and the lists' objects while a
file is missing (v7.47 renewed its hide cache about once a second in the
same steps); creating a file with a member, editing it or removing it
renews both; an empty file or an edit with the same members keeps them.
Mutation checks: reverting item 1, item 2 or both fails.

Test lesson (PR #1689): the first full run failed section 9's file check,
which then only compared the files on disk after `Times.save()`. The cause
was in the test, not CC: section 5 sets `WRITE_AT_ONCE[0] = True` on
`server` for the rest of the run, while v7.47 loaded from git is a separate
module where it stays `False`, so only v7.48's `save()` wrote `times.json`.
Section 9 now gives the git copy the run's setting and writes every file
the Times write before comparing. Any later section that loads another CC
version from git must do the same.

Seen, not changed (answers had to stay byte-identical): the board cache
key holds the `--names` file's last mtime, so if that file is removed,
a board built before keeps the old names until it expires (up to
`BOARD_CACHE_S`, 60 s), while `names()` already returns `{}`.

Expected: on a box without one of those files, most of `hide_static`
(8%) and a share of the board builds; an estimate of CC's GIL (CPU) time
only. On this box the empty file already did it; v7.48 guards against a
missing file in the future. Measure with: `sudo ~/pyspy/bin/py-spy record
-p $P --gil --nonblocking -r 50 -d 300 --format raw -o cc-gil-v748.txt`.
Never a blocking or `--native` py-spy run at peak.

### 3.3 The first look (2026-12-10)

A 2-minute py-spy profile (`--format raw`, 50 Hz, `--nonblocking`), the
thread count and a 10-minute RSS/fd/thread reading were taken on the box
on 2026-12-10 ~23:15 UTC at ~570 online. The files are in `~/rr3/prof/`
(`cc-prof.txt`, `threads.txt`, `mem.txt`, `pyspy.log`); it was read on
2026-12-11, then superseded by the `--gil` profile (§3.1). The summary command (top functions by own and by total time) is in
the #1653 comment that goes with this note. py-spy is installed in
`~/pyspy` (venv).

**Candidates from the code** (not checked against a profile; ranked by
how often they run and how much they do):

1. **Every sync:** `blob.unwrap` / `blob.wrap` (`rr3_cc_blob.py`): pure-
   Python checksum and XOR byte loops, twice per direction, plus zlib
   level 9 on the reply; the reply side runs under the server lock.
2. **Every 10536:** `OmpStore.races_finished` (O(member's races ×
   players)), `schedule_card` → `live_answer` (sorts open matches against
   MP rooms).
3. **Leaderboards:** `Times.rows` rebuilds and sorts a whole event per
   request, with `display_name` → `names_key` (regex + HMAC per `--names`
   entry, per row). `friends_reply` (10419) does that for up to 64 events.
   `omp_board_rows` walks the whole ratings board.
4. **Whole-file JSON rewrites under the lock:** `OmpStore.save_open` on
   every StartMatch/FinishedMatch, `Mail.save`, `OmpLeagues.save`,
   `OmpRatings.write`, `save_members`; `DirtyFile.encode` (`json.dumps` of
   the whole times table and ghost index every ≤30 s).
5. **`AdmitFile.add`** (`rr3_build_policy.py`, every sync with
   `--build-admit-file`): one IP's rewrite per 60 s, so with hundreds of IPs
   several full `json.dump`s a second, and each write makes the next call
   re-read and re-parse the file.
6. **Background:** `asset-scan` walks and stats every asset file every
   1 s; `replay-scan` stats every replay file every 10 s.
7. **Site/API pages** (all under the lock): player search scans every
   member on a miss; `/replays` sorts all entries; replay bodies are
   decoded and `json.dumps`'d per request.
8. **Thread churn:** two thread starts per request (connection thread +
   `Timer`), TLS handshakes in the connection thread.

Lock waits and hold times already appear in CC's `slots:` and `slow:` log
lines; reading them next to the profile would show what blocks syncs.

## 4. Proposals (nothing done; Tom decides)

| # | Proposal | Saves | Risk | Untested |
|---|---|---|---|---|
| C0 | **Read the profile already on the box** (done: §3.1) (summary command in #1653) and rank §3 by measured time. | Tells which of C1–C4 matter | none (read-only) | — |
| M1 | **Measure bytes per table**, once, on demand: a CC flag or signal (e.g. `--mem-deep` / `SIGUSR1`) that logs a deep size per root of the `mem:` walk, or `tracemalloc` top 20 by line (tracemalloc costs CPU while on, so only for a short window). Cheap first step without code: `ls -l` of the data files on disk; in-memory is usually several × the JSON size. | Names the tables worth slimming | deep walk of a few million objects takes seconds under the lock: run once, at a quiet hour | how long the walk takes on the box |
| M2 | **`MALLOC_ARENA_MAX=2`** in CC's environment (start line or systemd unit), no code change. | Some of the per-thread arena fragmentation; likely 100s of MB (estimate) | low; slightly more malloc contention between threads (the GIL already serialises most of it) | everything: needs a restart and a day of `mem:` lines to compare |
| M3 | **Slimmer storage for the biggest tables** once M1 names them: e.g. ghost index / check map as tuples or `__slots__` objects instead of dicts, OMP race history older than N days off memory (read from disk when a `/me` page needs it). | Possibly GBs, depends on M1 | medium: code paths that read these tables | all |
| C1 | **Fix the `settle_timer` spin** with clubs off (always sleep at least `SETTLE_TICK_S`). | A core on any CC started with `--clubs off` / `--custom-rooms off` | very low | not a cause on the box today |
| C2 | **Faster blob checksum/XOR** (checksum done in v7.36, §3.2) (bytes/`int.from_bytes` or numpy-free word ops), zlib level 6 instead of 9, wrap outside the lock. | Depends on the profile (C0) | low; output must stay byte-identical (tests exist for the blob format) | all |
| C3 | **Cache leaderboard rows** per event until the event changes; precompute the `--names` lookup as a dict instead of an HMAC loop per row. | Depends on C0 | low–medium | all |
| C4 | **Fewer whole-file rewrites**: `AdmitFile` and `OmpStore.save_open` through `DirtyFile` (batched, outside the lock). | Depends on C0 | low | all |
| C5 | **No `Timer` thread per request** (one watchdog thread checking deadlines). | Thread starts and some arena churn (M2) | low | all |

Order suggested: C0 and M1 first (measure), then C1 (trivial), then
whichever of C2–C4 / M2–M3 the numbers point at.
