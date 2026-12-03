# No crash at driver level 4 (upgrade discount pop-up): details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../discount-popup.md](../discount-popup.md). Issue #234. Research:
[`analysis/championship-popup-crash.md`](../../analysis/championship-popup-crash.md).
Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Static analysis
with `llvm-objdump`, encodings from `llvm-mc`. Emulator check:
`tools/tests/rr3_discount_popup_test.py` (unicorn). Confirmed in game with
b48, b49 and b50 (2026-11-01 to 2026-11-03, `tables/builds.csv`).

## 1. The crash

Tom's report on b46: SIGSEGV, fault address `0x50`, frame #00
`0x1528ffc`, called from `MainMenuManager` every frame. `0x1528f64`
updates the upgrade discount pop-up (`data/upgrade_discount_popups.dat`).
Once driver level ≥ the Seasons unlock level (`0x9adc3c`), it does:

| Address | Develified code | What it does |
|---|---|---|
| 0x1528fc4 | `bl 0x14163f4` | now (server time) → w0 |
| 0x1528fd0..0x1528fe8 | `ldr w1, [x19, #0x44]` / `mov w20, w0` / `ldr x8, [x21]` / `ldr x9, [x8, #0x98]` / `add x8, sp, #0x10` / `mov x0, x9` / `bl 0x9a8f88` | name of the championship that holds stream `+0x44` (std::string at sp+0x10, x8 = result) |
| 0x1528fec..0x1528ff8 | `ldr x8, [x21]` / `add x1, sp, #0x10` / `ldr x0, [x8, #0x98]` / `bl 0x9a8cac` | championship by name, **null if none** |
| 0x1528ffc..0x152900c | `ldr x8, [x0, #0x50]` / `ldrsw x9, [x0, #0x58]` / `ldr x10, [x19, #0x10]` / `mov w20, w20` / `add x8, x8, x9` | start + duration (**crash when x0 = 0**) |
| 0x1529010..0x1529018 | `cmp x8, x20` / `cset w8, le` / `strb w8, [x19, #0xb]` | expired byte = end ≤ now |
| 0x152901c | `cbnz x10, 0x1529038` | goes on with `[x19+0x10]` |

## 2. The patch

There is no free slot for a null check, so two instructions that do
nothing useful make room:

- `ldr x9, [x8, #0x98]` + `mov x0, x9` (0x1528fdc, 0x1528fe4) load into x9
  only to copy it to x0. One `ldr x0, [x8, #0x98]` does the same. x9 is no
  argument of 0x9a8f88 (x0, w1, x8). The freed slot sets **w22 = 1**. x22
  is callee-saved (saved by the prologue at 0x1528f70), so it survives both
  calls. The function doesn't read x22 before `ldr x22, [x0, #0x5e8]` at
  0x1529094.
- `mov w20, w20` (0x1529008) clears x20's top half, which is already
  clear: x20 was written by `mov w20, w0` (0x1528fd4), and a w-register
  write zeroes the top half. x20 is read again as 64 bits at 0x15290b0 and
  0x152913c, so this matters and holds. The freed slot holds `cbz x0`.

The result goes into w22 instead of w8, so the null path finds 1 there:

| Address | Develified | Patched |
|---|---|---|
| 0x1528fdc | `ldr x9, [x8, #0x98]` (`f9404d09`) | `ldr x0, [x8, #0x98]` (`f9404d00`) |
| 0x1528fe0 | `add x8, sp, #0x10` | unchanged |
| 0x1528fe4 | `mov x0, x9` (`aa0903e0`) | `mov w22, #1` (`52800036`) |
| 0x1528ffc | `ldr x8, [x0, #0x50]` (`f9402808`) | `ldr x10, [x19, #0x10]` (`f9400a6a`) |
| 0x1529000 | `ldrsw x9, [x0, #0x58]` (`b9805809`) | `cbz x0, 0x1529018` (`b40000c0`) |
| 0x1529004 | `ldr x10, [x19, #0x10]` (`f9400a6a`) | `ldr x8, [x0, #0x50]` (`f9402808`) |
| 0x1529008 | `mov w20, w20` (`2a1403f4`) | `ldrsw x9, [x0, #0x58]` (`b9805809`) |
| 0x152900c | `add x8, x8, x9` | unchanged |
| 0x1529010 | `cmp x8, x20` | unchanged |
| 0x1529014 | `cset w8, le` (`1a9fc7e8`) | `cset w22, le` (`1a9fc7f6`) |
| 0x1529018 | `strb w8, [x19, #0xb]` (`39002e68`) | `strb w22, [x19, #0xb]` (`39002e76`) |

With a championship, `+0xb`, x10 and x20 are as before. w8 no longer holds
the result at 0x152901c, but the function doesn't read it there: the next
use is `ldr x8, [x8, #0x720]` after `adrp` at 0x1529020, and
`ldrb w8, [x19, #0xb]` at 0x152905c.

With no championship: `+0xb = 1`, so the rest of the function takes its
"offer expired" path (0x152905c/0x152907c skip the offer, then 0x1528dd0).
The lookup doesn't run again while `+0xb` stays set (0x1528fac).

## 3. Reproduce

```sh
python3 tools/rr3_discount_popup.py patch game/develified-libRealRacing3.so.gz out.so
llvm-objdump -d --no-show-raw-insn --start-address=0x1528fd0 --stop-address=0x1529020 out.so
python3 tools/tests/rr3_discount_popup_test.py      # emulator check
```

The test runs the lib's code from 0x1528fd0 to 0x152901c with both
ChampionshipData calls stubbed (caller-saved registers clobbered). With a
championship (before, at and after its end) the expired byte is the same
as develified and x10/x20 are kept. With null, develified reads address
0x50 and the patched code sets `+0xb = 1`.

## 4. Not known

- Whether the offer should show once we serve championship data. With
  data the patch changes nothing.
- The value of `SeasonsUnlockLevel` (4 matches the report).
