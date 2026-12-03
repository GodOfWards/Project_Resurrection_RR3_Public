# Race Selector: a best time per track and car (detailed)

Exactly what `tools/rr3_selector_times.py` changes in `libRealRacing3.so`
and why. Summary: [race-selector-times.md](../race-selector-times.md).
Research and the other options considered:
[debug-menu-details.md](debug-menu-details.md#race-selector-a-best-per-track-and-car-issue-48).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU, game version 14.0.1). Addresses are file offsets, equal
to the virtual addresses in this build.

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** v3 written 2026-11-13 (issue #725). Emulator check only; not
in any build, **not tested in game** until Tom tests a build with it. v2
(2026-10-21, #106) is in every build since b35.

## Versions

| Version | Date | Car key | Other sites | File version | In builds |
|---|---|---|---|---|---|
| v3 | 2026-11-13 | current garage car id | `0xda2a64` (`sel_gate`) | 2 | none yet |
| v2 | 2026-10-21 | current garage car id | none | 2 | b35 and later |
| v1 | 2026-10-15 | `w2` of the start call = the player's **skill** | `0x1024c98`, `0x137cb64` (`ghost_key1/2`) | 1 | b25, b26, b30 |

What was wrong with v2 (issue #725, found 2026-11-13; Tom's b55 test: a
selector TT ends after every first lap, file entries with best 0 or -1):

- **The leaderboard row wipes the record.** `0xda2954` sets up a
  leaderboard row (callers `0xda2848`, `0xda60bc`, `0xda72c0`: the TT, OMP
  and race-team boards). For the player's own row it syncs the local
  record with the server:
  ```
  da2a34  event = 0xc73828(events, id)              ; x21 (null → return)
  da2a50  rec   = 0x9bb760(records, event)          ; null → return
  da2a60  ldr  w1, [x21]                            ; event id
  da2a64  bl   0xf4b960                             ; result still unsent?
  da2a68  tbz  w0, #0, da2a7c                       ; 1 → return, record untouched
  da2a7c  rank [+0x410] >= 0 → b 0x9b9e04(rec, 0, 0, time [+0x480], 0, force 1)
  da2aac  else if 0xcd8578() → b 0x9b9d84(rec, 0)   ; reset: +0..+0x17 = -1
  ```
  CC answers 18130 with no rows (v5.5 #153, v5.30 no own row), so the rank
  is -1 and the record is reset every time the TT loading screen or the
  results screen loads the board. A server fix can't work: 10477 carries
  no track, and the forced sync would write a time from another track.
- **0 is not "no time".** v2 step 6 wrote 0 into `m_bestResult`,
  `m_bestRaceTime`, `m_bestScore`, `m_completionTime`. The game's own reset
  (`0x9b9d84`) writes -1 to `+0..+0x17`, and its best update
  (`0x9b9ea8`, `0x9b9ec4`) stores a new value only if the old one is -1 or
  larger (`cmn w8, #1; b.eq store; cmp w8, new; b.gt store`), so with 0 no
  lap was ever stored. `tt-laps best` (`cmp w9, #0; b.le finish`) then ended
  every session after the first lap.

What was wrong with v1 (issue #106, found 2026-10-21):

- `w2` at 0x9f5dc8 comes from `0x1372f90(0x152de3c(game+0x478))`, which
  returns the player's skill for the active career stream
  (`CareerRanking.cpp:134`, log "The skill for the active stream couldn't
  be found. Falling back to the default skill."). It is the same for every
  car, so all cars on a track shared one entry (keys 50 and 82 in Tom's
  b30 file were skill values).
- `ghost_key1`/`ghost_key2` changed the second id of `tt_replay<a>_<b>`
  when `a` was 18130. `a` is the member id, so it never applied. And
  `tt_replay<member>_<car>` is the ghost owner's **livery** file
  (`customisation/…`, `cc_cust`), not the ghost. The player's own ghost is
  `replays/event_18130_member_0.replay`, one for all selector tracks and
  cars. v2 drops both hooks. Per-track ghosts are not done (low priority,
  Tom 2026-10-21; options in
  [analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md)
  section 6).

`check` recognises develified, v1, v2 and v3. `patch` writes v3 over
develified, v1 or v2 (it puts every site of every version back to
develified and clears the code area, 0x1ac0c40..0x1ac0fab, first).
`--version 2` and `--version 1` write the older versions, for testing.
`contents()` reports `selector-times` for v1, `selector-times@v2` and
`selector-times@v3`.

## The problem

The selector's start function (0x9f5634) always starts the first event of
series 9995, event **18130**, after writing the picked mode, track and laps
into it. The game keeps one result record per event id (56 bytes, layout
in [debug-menu-details.md](debug-menu-details.md#what-the-game-stores-per-event))
and one own ghost per event (`replays/event_18130_member_0.replay`). So
every track and car shares one best and one ghost. This patch fixes the
best only.

## The changes, in order

| # | Offset | Develified | New | Why |
|---|---|---|---|---|
| 1 | 0x1ac0c40..0x1ac0f93 | zeros (padding before 0x1ac1000) | 852 bytes of new code, `tools/asm/rr3_selector_times.s`: `sel_start` at 0x1ac0c40, `sel_gate` at 0x1ac0f7c | Room for the new code. 0x1ac0b40..0x1ac0be7 is `rr3_tt_laps.py` (`best`), 0x1ac0be8..0x1ac0c3f and 0x1ac0fac.. are `rr3_username.py`. 0x1ac0f94..0x1ac0fab stays zero. |
| 2 | 0x9f5dc8 | `bl 0x135a844` (`9F 92 25 94`) | `bl 0x1ac0c40` (`9E 2B 43 94`) | Selector start: run `sel_start` first. |
| 3 | 0xda2a64 | `bl 0xf4b960` (`BF A3 06 94`) | `bl 0x1ac0f7c` (`46 79 34 94`) | Leaderboard row: run `sel_gate` instead (v3). |

v2's code was 780 bytes (0x1ac0c40..0x1ac0f4b) and had no site 3. v1 also wrote 0x1024c98 (`ldr w1, [x20]` → `bl 0x1ac0eec`) and 0x137cb64
(`ldr w1, [x20, #0x28]` → `bl 0x1ac0ef4`), and its code ran to 0x1ac0fab
(876 bytes).

`--restore` writes the develified words back and zeros the code area again (the
result is byte-identical to the input, checked on the develified library).

## New code: `sel_start` (0x1ac0c40)

Called instead of the start call at 0x9f5dc8 with the same arguments:
`x0` = race manager, `x1` = event 18130 (id at `+0`, track at `+8`), `w2` =
the player's skill (from `0x1372f90`; only passed on). Steps:

1. If the event id isn't 18130, go to step 8.
2. Car id = the current garage car, read as the game does at 0x153db98:
   `game` = `[[0x1f6d5d8]]`, index = `ldrsw [game+0xcd8]`, car instance =
   `[[game+0xae8] + index*24]`, car id = `[instance+0x40]` (getter
   0xca3d64; the car description id, the same id the race history upload
   sends, `tables/car-index.csv`). If the index is -1, past the list end
   (`[game+0xaf0]`) or the instance is null, go to step 8 (no swap).
   Track id = `0x991c8c(event + 8)` (the function the selector's own
   fallback search uses for the same thing).
3. Record of event 18130 = `0x9bb760(0x152dc60(game + 0x478), &event.id)`
   (the lookup of the Time Trial finish, 0x1043c8c). Null if the event has
   no record yet. `game` = `[[0x1f6d5d8]]`.
4. `malloc` 65,568 bytes and read `files/doc/race_selector_times.dat` into
   it (path = doc folder getter 0x12a57f0 + name, as
   `debug_menu_settings.dat`). A missing, short or invalid file starts
   empty: magic, version 1, 0 entries, current key -1/-1.
5. If there is a record and a current key, copy the record (56 bytes) into
   the entry of the current key (adding one if needed; if the file has 1024
   entries, it is not kept).
6. If there is a record, copy the entry of the new key (track, car id)
   into it, then turn each of `m_bestResult` (+0), `m_bestRaceTime` (+8),
   `m_bestScore` (+0xc) and `m_completionTime` (+0x10) that is 0 into -1
   (v3: heals entries v2 wrote; a real lap or race time is never 0). With
   no entry, write the game's "never raced" state instead (v3; as its reset
   `0x9b9d84`): record `+0..+0x17` = -1 (`mov x8, #-1; stp x8, x8, [x23];
   str x8, [x23, #0x10]`), `m_bCompleted` (+0x31) = 0,
   `m_bPreviouslyCompleted` (+0x32) = 1. The other fields stay. (v2 wrote 0
   to the four fields.)
7. Current key = new key; write the file (`fopen "wb"`, header + entries)
   and `free` the buffer.
8. Restore the registers and branch to 0x135a844 with the original
   arguments, so the race starts exactly as before.

Note on `m_bestScore` (+0xc): the game's best update writes 0 there
every time (`0x9b9ec8 str wzr, [x19, #0xc]`), so the repair also turns a
real record's +0xc into -1. The game's own reset leaves -1 there too and
the next update writes 0 again; nothing is known to read it for 18130
(untested assumption).

With no record (a save where no selector race was finished yet), step 5
and 6 are skipped but step 7 still sets the key: the record the race
creates belongs to that track and car and is kept at the next start.

## New code: `sel_gate` (0x1ac0f7c, v3)

Called instead of `bl 0xf4b960` at 0xda2a64 (same `x0`; `w1` = event id,
loaded from `[x21]` at 0xda2a60; `lr` = 0xda2a68):

```
1ac0f7c  mov  w9, #18130      ; 49 DA 88 52
1ac0f80  cmp  w1, w9          ; 3F 00 09 6B
1ac0f84  b.eq 1ac0f8c         ; 40 00 00 54
1ac0f88  b    0xf4b960        ; 76 2A D2 17   other events: develified call
1ac0f8c  mov  w0, #1          ; 20 00 80 52   18130: as "result still unsent"
1ac0f90  ret                  ; C0 03 5F D6
```

The spec (#725) read the id from `[x21]`; the develified code has just
loaded it into `w1`, so the gate uses `w1` (same value, one instruction
less). Only `w0`, `w9` and the flags change, all free at a call. With 1,
0xda2a68 returns from the row setup before the sync, so the record is
neither overwritten with a server time nor reset. Untested assumption:
`0xf4b960` is "this event has an unsent result" (upload queue), and no
other path resets 18130's record (`0xcd8578` not traced).

## File `files/doc/race_selector_times.dat`

Little-endian. Our own file, next to `character.2.dat`; the game's saves
aren't changed beyond what the game itself writes.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | magic `RRST` |
| 4 | 4 | version, 2 (v1 wrote 1) |
| 8 | 4 | entry count, at most 1024 |
| 12 | 4 | track id of the record now in event 18130, -1 = none |
| 16 | 4 | car id of that record (v1: player skill) |
| 20 | 12 | reserved, 0 |
| 32 | 64 each | entries: track id (4), car id (4), the 56-byte record |

In an entry, the record's best time (ms) is at entry `+16` (record `+8`).
`rr3_selector_times.py list FILE` prints the entries (both versions).

## Checks done

- v3 (2026-11-13): `check` on the develified library: "develified".
  `patch` over develified, v1 and v2 gives the same v3 library;
  `--restore` gives back the develified bytes; `--version 1|2` still write
  v1/v2 and `check` names them. The v2 words rebuilt from the v2 source
  (git 9c8d314) with the build line match the tool, and the v3 words come
  from the same build line (plus `--defsym=LB_PENDING=0xf4b960`).
  Disassembly of the v3 library: 0xda2a64 calls 0x1ac0f7c, which
  tail-branches to 0xf4b960.
- `tools/tests/rr3_selector_times_test.py` (v3): new track and car →
  `+0..+0x17` = -1, `bCompleted` 0, `bPreviouslyCompleted` 1; a v2 file
  entry with 0 bests → -1 (other fields kept); an entry with a time keeps
  it; the gate returns 1 for 18130 without calling 0xf4b960, and calls it
  (same `x0`, `w1`) and passes its result back for another event; all the
  v2 checks below still pass.
- `tools/rr3_patch_sites.py update` and `check`: no overlaps.

- v2 (2026-10-21): `check` on the develified library: "develified". `patch` on develified
  and on a v1 library give identical v2 libraries; `--restore` gives back
  the develified bytes. The v1 code rebuilt from the v1 source with the build
  line matches the words in the tool, so the build line is right.
- Disassembly of the v2 library: 0x9f5dc8 calls 0x1ac0c40, and the new
  code's calls go to the intended functions.
- `tools/tests/rr3_selector_times_test.py` runs v2 in an arm64 emulator
  (needs `python3 -m pip install unicorn`) with the game functions replaced
  by Python versions. The start call's `w2` is the same "skill" for every
  car, as in game, and the car comes from emulated garage fields. Checked:
  records go to and come back from the file per track and car; two cars on
  one track keep separate bests; the first race on a pair gets the empty
  record; no current car means no swap and no file change; a version 1
  file is not read; the develified start gets its original arguments and
  registers.
- `tools/rr3_patch_sites.py update` and `check`: no overlaps.

## Not checked (needs a test in game)

- v3 as a whole: that the best now survives the loading and results
  screens, the first lap on a new pair ends the session and is stored, and
  later sessions keep lapping until a faster lap (#725).

- That the selector race uses the current career car (`game+0xcd8`), not
  another index (`+0xcdc` is set next to it at 0x153df14, meaning not
  traced).
- That the doc folder exists when the selector starts (it does once the
  game has saved; `debug_menu_settings.dat` relies on the same).

---

Summary: [race-selector-times.md](../race-selector-times.md).
