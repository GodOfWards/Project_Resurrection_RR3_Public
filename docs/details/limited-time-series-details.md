# Limited-time series offline: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../limited-time-series.md](../limited-time-series.md). Tool:
`tools/rr3_wtt.py` v2. Design #306. Library: develified
`libRealRacing3.so` (v14.0.1, arm64).

## 1. Where the dates are read

The LTS parser 0xc32f70 reads each record of `events.dat`'s LTS block
(layout: [analysis/weekly-time-trial.md](../../analysis/weekly-time-trial.md)
§1.1). At **0xc33358** (`sub x19, x24, x21`, the lead time) every field
has been read, and nothing has been stored yet (stores at 0xc33368 and the
vector-grow path 0xc33510):

| Value | Where at 0xc33358 |
|---|---|
| sub type (0 plain, 1 community, 2 competition) | `w28` |
| WTT flag (record `+0x70`) | `[sp+0xa4]` (u32) |
| start | `x24` |
| end | `[sp+0x90]` (u64) |
| lead time | `x21` |
| field 17, championship round (record `+0xc0`) | libc++ `std::string` at `[x29-0xd0]` (read at 0xc33300) |

libc++ string: bit 0 of byte 0 set = long form, size at `+8`; else size =
byte 0 >> 1 (the same test the live check makes at 0xc356b8).

## 2. The patch

```
0xc33358  sub x19, x24, x21 (cb150313)  ->  bl 0x1584450
```

Cave **0x1584450..0x15844d4** (33 words), in the unreferenced debug
function 0x1583704..0x15846a8 (`tables/lib-code-caves.csv`, free part
after `rr3_username.py`'s slice). The develified words are kept in the
tool (`CAVE2_DEVELIFIED`) for `check` and `--restore`.

```
 0 cmp  w28, #1              ; b.eq out        community LTS: keep
 2 ldr  x9, [sp, #0x90]      ; cbz x9, out     end 0 (F1 2023 group): keep
 4 cmp  w28, #2              ; b.ne sub0
 6 ldr  w8, [sp, #0xa4]      ; cbz w8, lts     TTC without WTT flag
 8 mov  x10, #SHIFT_WTT      (movz/movk)
10 mov  x8, #CUTOFF_WTT      (1765828800, 2025-12-15 20:00)
12 b    apply
13 sub0: ldurb w8, [x29, #-0xd0]
14 tbz  w8, #0, short
15 ldur x8, [x29, #-0xc8]    ; b chk
17 short: lsr w8, w8, #1
18 chk: cbz x8, lts           no round: plain LTS shift
19 mov  x10, #SHIFT_ROUND    ; b cut
22 lts: mov x10, #SHIFT_LTS
24 cut: mov x8, #CUTOFF_LTS  (1766275200, 2025-12-21 00:00)
26 apply: cmp x9, x8 ; b.gt out    ends later: ours, keep
28 add  x24, x24, x10        start
29 add  x9, x9, x10
30 str  x9, [sp, #0x90]      end
31 out: sub x19, x24, x21    the replaced instruction (lead from the new start)
32 ret
```

Registers: x8, x9 are reloaded at 0xc3335c; x10 is written before it is
read on both paths after the hook (0xc33384 and the 0xc334b8 path). The
cave only writes x8, x9, x10, x19, x24 and `[sp+0x90]` (emulator check).

Defaults (`--start`, `--lts-start`, `--round-start` all 2026-11-17):

| Shift | Value | Anchor |
|---|---|---|
| `SHIFT_WTT` | 430 weeks = 260,064,000 s | 2018-08-21 → 2026-11-17 |
| `SHIFT_LTS` | 3904 days = 337,305,600 s (0x141ae000) | 2016-03-10 → 2026-11-17; last end 2036-08-29 |
| `SHIFT_ROUND` | 2141 days = 184,982,400 s (0xb069b80) | 2021-01-06 (`2021_ROUND_1`) → 2026-11-17 |

Records per shift in Tom's `events.dat` (md5 `0a21c68a…`): WTT 384, LTS
295, round 115, unchanged 11 (test).

## 3. v1

`--version 1` writes the WTT-only patch of issue #194 (`bl 0x1b4ff08`, 16
words in the zero padding at 0x1b4ff08; [weekly-time-trial-details.md](weekly-time-trial-details.md)).
Patching clears whichever cave is not used, so v1 ↔ v2 switch cleanly.

## 4. Check

`python3 tools/tests/rr3_wtt_test.py` (needs unicorn): patched bytes only
at the site and cave, every case of each group in the emulator (short and
long round strings, cutoffs, end 0, community), every record of
`analysis/lts-schedule.csv` gets its group's shift, v1 still works,
re-patching and `--restore` give the develified bytes back.

## 5. `championships.bin` (`rr3_championships.py` v1, v2, v3)

FlatBuffers layout and fields: [analysis/championship-data.md](../../analysis/championship-data.md)
§3.2. The tool walks root field 0 (championships) → field 6 (rounds) and
rewrites, per round, the i64 at **field 4 (start)** and, when set, the i64
at **field 9** (second date): `+ SHIFT_ROUND`, in place. Nothing else
changes (test: the decrypted diff is only those bytes). Rounds already
after 2026-01-26 are refused (the file was moved before). The shift rule
is the one in `rr3_wtt.py` (`FIRST_ROUND`, `LAST_ROUND_END`,
`day_shift_for`), so the default 2026-11-17 gives the same 2141 days in
both tools.

With the defaults, every Seasons LTS of `analysis/lts-schedule.csv` starts
inside its moved round (EA's LTS 1383 already started 20 h before
`2024_ROUND_01`, and still does).

**v2 (#574, Tom 2026-11-09):** after the shift, start s and end e = s +
duration of each round become `tuesday_window(s, e)` from
`rr3_wtt_dates.py` v7: each the nearest Tuesday 00:00 UTC
(`432000 + (t - 432000 + 302400) // 604800 * 604800`, half a week rounds
up), the end at least a week after the start. The i32 at **field 5
(duration)** is rewritten to the new e - s, and field 9 gets the same
change as the start. EA's rounds meet at Monday 20:00, which the 2141-day
shift turns into Sunday 20:00; the nearest Tuesday is 28 h later, so every
boundary moves by +28 h (2021_ROUND_1's start, already Tue 00:00, stays)
and neighbouring rounds still meet. Because the rule only depends on the
time, the Seasons LTS in `events.dat` (`lts` v7, same function) stay
inside their rounds: all 115 do (12 that started a few hours before their
round with the exact shift now start inside it). The round streams' own
durations (604,800 s for a Seasons LTS, a personal timer) are not
touched. Test: `tools/tests/rr3_championships_test.py` (only start,
duration and field 9 bytes change; Tuesdays; whole weeks; back to back;
the Seasons LTS inside).

**v3 `open` (#797, Tom 2026-11-16):** per round, the i64 at **field 4** =
`--from` (default 2026-11-01 00:00 UTC, 1793491200), the i32 at **field 5**
= `--until - --from` (default 320,889,600 s, to 2037-01-01 00:00 UTC,
2114380800), and the i64 at **field 9**, when set (33 of 39 rounds), =
`--until`. The 6 rounds with no field 9 keep none. The values are absolute,
so `open` on a shifted or opened file writes the same bytes. `--from` must
be after EA's last round end and `--until` before 2038-01-19. The round
streams' durations are untouched (a Seasons LTS stays a 7-day personal
timer). On Tom's file the result is byte for byte PhilouFox's
`championships.bin` (md5 `73081b71…`; analysis/philoufox-lib.md). Test:
`tools/tests/rr3_championships_test.py` (only those bytes change; 33 field
9 set; `--from/--until`; refusals). Not tested in game: whether the round
hub copes with 39 live rounds (PhilouFox plays with it).

**`events.dat` (`rr3_wtt_dates.py` v7 `lts`):** each record `lts` moves
(295 plain LTS/TTC, 115 Seasons LTS) gets `tuesday_window(start + shift,
end + shift)`; a record with start = end (50 Seasons LTS: only the moment
it can be started) stays a point on the nearest Tuesday. On the PR #566
file: 389 records change (the others already sat on Tuesday 00:00 in
whole weeks), all 778 dates on Tue 00:00; at most 4 plain LTS/TTC at once
(3 before); md5 `8fab40b646b97fbeda4f6d8673372377`.

## 6b. Every LTS open: `rr3_wtt_dates.py` v8 `open` (#651)

**The game's rule** (live check 0xc35608, develified lib):

| Step | Code | Live when |
|---|---|---|
| 1 | `bl 0xc34d94` at 0xc35684 | eligible (analysis/limited-time-series.md §6.1), else not live |
| 2 | 0xc356d8-0xc356fc | no round string: `start + off <= now < end + off` (`off` = `[GOT 0x1f6e550]`, the debug offset) |
| 3 | 0xc3570c-0xc35758 | round string: `start + off <= now`, then 0xc427a0 (round, activation timer, owned reward car) |
| 4 | **0xc3575c-0xc35778** | step 2 or 3 failed: `ldrb w8, [x8, #0x18]` on the record's window entry; **live if not 0** |

The window entry's `+0x18` byte is record **field 5**: the byte right
after the end time, at `at + 8`, where `at` is the start time's file
offset (`parse_records`). EA set it only on the 10 F1 2023 team series
(LTS 1235-1244, end 0), which are live with no dates.

**The live list has no cap.** 0xc35478 loops over every record
(`min(window count, record count)`) and keeps the index of each that
0xc35608 calls live. The main-menu banner (`BannerManager`, 0xa14430,
through 0xc357c0) walks that list and picks one card.

**What `open` writes**, per sub type 0 record:
- start = `--from` (u32);
- end = `--until` (u32);
- field 5 = 1 (u8).

That's `struct.pack_into("<IIB", d, at, from, until, 1)`, 9 bytes, in place.
- **Skipped:**
  - sub type 0 records that already have field 5 = 1 and end 0 (EA's F1
    2023 group);
  - records already on these values (a second run changes nothing);
  - sub type 1 (community) and 2 (TTC/WTT).
- **Dates.** They are set as well as the byte, so plain LTS pass step 2
  directly and show a real "time left". Seasons LTS pass 0xc427a0's "not
  started" test (start ≤ now) and, when the round check fails, step 4.
- `--from` and `--until` must be Tuesdays, with `--until` before 2038-01-19
  (32-bit). `lts` (v7) skips records that end after `rr3_wtt.CUTOFF_LTS`, so
  it never moves an opened record.

**On the served sequence** (`plan --start 2026-11-10` + `set 82870` + `lts`
v7, md5 `8fab40b6…`):
- 183 plain and 115 Seasons LTS are opened, and the 10 F1 2023 records are
  kept;
- TTC, WTT and the community LTS are unchanged byte for byte;
- the result's md5 is `d8ea276360b332dbff8a4754cad901f9`.

Test: `tools/tests/rr3_wtt_dates_test.py` (made-up file: only the 9 bytes of
each sub type 0 record change, bad dates are refused; real file: the counts
above, everything else unchanged, idempotent, `lts` afterwards moves
nothing).

## 6. `jobs.bin` (`rr3_quests.py` v1, v2)

Quest section at 0x34a3d3 (182 records; reader 0xf84c98). The tool finds
each record by its pattern (u32, id string, u32, career type string) and
reads the five u32 after the career type; fields 7, 8, 9 are the last
three (stored at quest `+0x2b0`, `+0x2a0`, `+0x2a8`; getters 0xf88844,
0xf888a0, 0xf887d4; analysis/limited-time-series.md §6.5). `schedule` and
`set` write only fields 8 and 9 (8 bytes per quest). Stages (0x2a9c7c,
§6.8) all have times 0, so nothing else has to move.

Plan rule: group k+1 starts at max(start of group k + 14 days, the first
00:00 UTC at or after the end of group k). v2 (#574): a group's length is
EA's rounded to whole weeks, at least one week (`max(1, (length + 3.5 d)
// 7 d)` weeks; 16 d 5 h → 2, 9 d → 1, 5 d 4 h → 1, 5 d → 1, undated 7 d →
1), and `--first` must be a Tuesday; since 14 days and whole weeks keep the
weekday, every start and end is a Tuesday 00:00 UTC. With EA's groups no
length passes 2 weeks, so the groups start exactly 2 weeks apart.
