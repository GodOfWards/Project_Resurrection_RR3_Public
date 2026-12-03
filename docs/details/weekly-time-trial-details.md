# Weekly Time Trials offline (lib date shift): details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../weekly-time-trial.md](../weekly-time-trial.md). Issue #194,
design #191. Research:
[`analysis/weekly-time-trial.md`](../../analysis/weekly-time-trial.md) §1.1,
§2.1, §2.2, §4.1. Schedule: [`analysis/wtt-schedule.csv`](../../analysis/wtt-schedule.csv).
Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Static analysis with
`llvm-objdump`, encodings checked with `llvm-mc`. Emulator check:
`tools/tests/rr3_wtt_test.py` (unicorn). Not tested in game.

## 1. Where the dates are read

The LTS parser 0xc32f70 reads each limited-time series record of
`events.dat`. In the develified code, for one record:

| Address | Code | Value |
|---|---|---|
| 0xc33198 | `ldr w28, [sp, #0xb8]` | sub type (2 = Time Trial Competition), clamped to 0..2 |
| 0xc331e4 | `ldrsw x24, [sp, #0xb8]` | start (Unix seconds, UTC) |
| 0xc331fc / 0xc3320c | `ldrsw x8` / `str x8, [sp, #0x90]` | end |
| 0xc33230 | `ldrsw x21, [sp, #0xb8]` | lead time (seconds before the start) |
| 0xc332a4 / 0xc332b4 | `ldrb w8` / `str w8, [sp, #0xa4]` | WTT flag (record `+0x70`) |
| **0xc33358** | `sub x19, x24, x21` | lead start = start − lead |
| 0xc33368..0xc33374 | `ldr x8, [sp, #0x90]` / `stp x24, x8, [x9]` | window stored (start, end), lead at `+0x10` |
| 0xc33510..0xc33520 | same, on the vector-grow path | |

Every later reader (the live check 0xc35608, the "ends in" getter 0xc32688,
the candidate list 0xc357c0) uses the stored window, so changing x24 and
`[sp+0x90]` before 0xc33358 moves the WTT everywhere.

## 2. The patch

| Address | Develified | Patched |
|---|---|---|
| 0xc33358 | `cb150313` `sub x19, x24, x21` | `943c72ec` `bl 0x1b4ff08` |
| 0x1b4ff08..0x1b4ff48 | 64 zero bytes (cave, `tables/lib-code-caves.csv`) | the 16 instructions below |

Cave, with the default start (SHIFT = 430 weeks = 260,064,000 s = 0xf804300):

| Address | Word | Instruction |
|---|---|---|
| 0x1b4ff08 | `71000b9f` | `cmp w28, #2` |
| 0x1b4ff0c | `540001a1` | `b.ne 0x1b4ff40` |
| 0x1b4ff10 | `b940a7e8` | `ldr w8, [sp, #0xa4]` (WTT flag; `bl` leaves sp alone) |
| 0x1b4ff14 | `34000168` | `cbz w8, 0x1b4ff40` |
| 0x1b4ff18 | `f9404be9` | `ldr x9, [sp, #0x90]` (end) |
| 0x1b4ff1c | `d28d1808` | `mov x8, #0x68c0` |
| 0x1b4ff20 | `f2ad2808` | `movk x8, #0x6940, lsl #16` (cutoff 1765828800 = 2025-12-15 20:00 UTC) |
| 0x1b4ff24 | `eb08013f` | `cmp x9, x8` |
| 0x1b4ff28 | `540000cc` | `b.gt 0x1b4ff40` (ends after EA's last WTT: keep) |
| 0x1b4ff2c | `d2886008` | `mov x8, #0x4300` |
| 0x1b4ff30 | `f2a1f008` | `movk x8, #0xf80, lsl #16` (SHIFT) |
| 0x1b4ff34 | `8b080318` | `add x24, x24, x8` (start) |
| 0x1b4ff38 | `8b080129` | `add x9, x9, x8` |
| 0x1b4ff3c | `f9004be9` | `str x9, [sp, #0x90]` (end) |
| 0x1b4ff40 | `cb150313` | `sub x19, x24, x21` (the replaced instruction) |
| 0x1b4ff44 | `d65f03c0` | `ret` |

x8 and x9 are free: both are loaded again at 0xc3335c (`ldp x9, x8, [x25, #0x8]`)
before any use. x30 is overwritten by the `bl`; the parser saved it in its
prologue and only reloads it there. Another `--start` changes only the two
words at 0x1b4ff2c/0x1b4ff30: `movz x8, #(SHIFT & 0xffff)` and
`movk x8, #(SHIFT >> 16), lsl #16`, SHIFT = start − 2018-08-21 00:00 UTC.

## 3. Choices

- **Whole weeks** (decided in #191): EA's windows are kept, so the Tuesday
  00:00 UTC changeover, the 36 early handovers at 20:00 UTC and the Le Mans
  split of June 2024 repeat as they were (`analysis/weekly-time-trial.md` §4.1).
- **Start 2026-11-17** (Tom, 2026-11-03): 430 weeks after EA's first week.
  No WTT runs before that date. The 384 weeks end around 2034-03-13; after
  that no WTT shows until a new lib or `events.dat`.
- **Cutoff** (A + B, #191): the test is per record, on the end time. A WTT
  in our own `events.dat` must end after 2025-12-15 20:00 UTC to be used as
  written; an old date in it is shifted too.
- **32-bit limit:** the record holds 32-bit times (`ldrsw`). The tool refuses
  a start that would push EA's last end past 2^31 (latest start 2030-09-24).

## 4. Check

`tools/tests/rr3_wtt_test.py` (needs unicorn) patches the develified lib,
checks that only 0xc33358 and the 64 cave bytes change, and runs the code
from 0xc33358 to 0xc3335c for: EA's first and last week (shifted by 430
weeks; week 1 lands on 2026-11-17 00:00 UTC), an end exactly at the cutoff
(shifted), an end one second later, a 2026 WTT, a sub type 2 record without
the flag, and sub types 0 and 1 (all unchanged). Only x8, x9, x19, x24 and
`[sp+0x90]` may change. It also re-patches with another start, refuses bad
starts and a damaged cave, and checks that `--restore` gives the develified
lib byte for byte.

## 5. Untested assumptions

- `[sp+0xa4]` is the record's `+0x70` WTT flag (research #190, not traced
  further in this session).
- Nothing keeps EA's original dates elsewhere (saves, the debug menu's WTT
  list, ghosts by event id). The debug menu's WTT page will list the new dates.
- A replayed week reuses its event id. Our server never had the original
  weeks, so each leaderboard starts empty.
