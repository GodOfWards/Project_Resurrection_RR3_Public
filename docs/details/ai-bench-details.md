# AI lap-time bench for a test build (details)

Summary: [../ai-bench.md](../ai-bench.md). Issues #1435, #1473 (car pool), #1491 (BoP). Research:
[`analysis/ai-lap-bench.md`](../../analysis/ai-lap-bench.md),
[`analysis/race-selector-car-pool.md`](../../analysis/race-selector-car-pool.md),
[`analysis/omp-bop.md`](../../analysis/omp-bop.md). Tool:
`tools/rr3_ai_bench.py` v6 (`ai-bench@v6`; `--version 1|2|3|4|5` write v1..v5),
code `tools/asm/rr3_ai_bench.s` (one source, `--defsym=V=1|2|3|4|5|6`), check `tools/tests/rr3_ai_bench_test.py`.
Library: v14.0.1 arm64, develified (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). `.text` addresses equal file offsets.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Test builds only.** v1 was tested in b64-alpha (2026-12-04): the grid
loads but the race never starts (§7). v2 adds the race start; the game
crashed when the race loaded (2026-12-05, §8). v3 drops EA's mode: the
race is the game's own StandardRaceMode with our pieces added (§8).
v3 was tested in b64-alpha (lib af06f763, 2026-12-05): the race runs, cars
pass through each other, and the lap file matches the results screen.
The stock-stats site is not tested yet (the test car was stock). Results:
[../ai-bench.md](../ai-bench.md) and `analysis/ai-lap-bench.md` §8.
v4 (2026-12-05, §9 here) adds four sites: while the flag is set the AI
ignores other cars and no car gets a drafting boost. v4 ran the GT3
group in game (results in the summary). v5 (2026-12-06, §10 here) adds
the car pool (one site and a stub) and logs each car's own id; it ran
the group benches in the summary. v6 (2026-12-07, §11 here) adds a
per-car BoP from `files/doc/ai_bench_bop.txt` at the entry of
`Car::setPerformance`. **v6 is untested in game.**

## 1. EA's mode, in short

(Full reading: `analysis/ai-lap-bench.md` §1–2.)

- Flag byte `0x1fa0530`, in a static set up by the getter `0xfeb2b8`
  (guard `0x1fa0528`). `0xfeb314` reads the flag.
- `game_DoSetupGameMode` (`0xb088fc`), at `0xb0896c`:

  ```
  b0896c  bl  0xfeb2b8          ; the static
  b08970  bl  0xfeb314          ; w0 = flag
  b08974  tbz w0, #0, ...       ; clear: the race's own mode
  ...                           ; set: new 0x250, AiPerformanceMeasuringMode 0xfeb4a4
  ```

- Race start (`0xfebe60`): for each of the 43 car slots, `0x12f462c(cardesc,
  w25 as float)` builds the car's stats at that upgrade percentage, AI
  skill 100, then AI driving.
- Each lap (`0xfec330` → `0xfec1b4`): `fopen("laptimes.csv", "a")`, one
  line `"%d, %s, %d, %d, %d\n"`.
- End of a profile (`0xfec638`): when more than 42 cars have more than
  one lap, the next profile starts.
- Front-end hook (`0x14c10c8` in `0x14c0338`): with the flag set, `bl
  0xfeb31c` is EA's career stepper.

## 2. Changed words

| Address | Develified | v1 | Why |
|---|---|---|---|
| 0xb0896c | `94138A53` bl 0xfeb2b8 | `bl 0xfee444` | bench_setup decides and stores the flag |
| 0xb08970 | `94138A69` bl 0xfeb314 | `D503201F` nop | w0 is already the answer |
| 0x14c10c8 | `97ECA895` bl 0xfeb31c | `D503201F` nop | career stepper off |
| 0xfec034 | `52A85919` mov w25, #0x42c80000 (100.0) | `2A1F03F9` mov w25, wzr (0.0) | 0 % upgrades: stock stats |
| 0xfec638 | `7100AB1F` cmp w24, #0x2a | `b 0xfec6b4` | never "profile done": Benchmark100 only |
| 0xfec214 | `9438AEB3` bl fopen | `bl 0xfee498` | `laptimes.csv` |
| 0xfec398 | `9438AE52` bl fopen | `bl 0xfee498` | `aiperformancepos.csv` |
| 0xfec458 | `9438AE22` bl fopen | `bl 0xfee498` | `performancenodebynode.csv` |
| 0xfec894 | `9438AD13` bl fopen | `bl 0xfee498` | `aidecisions.csv` |
| 0xb157e0 | `AA1F03F7` mov x23, xzr | `b 0xfee4e4` | bench_pairs: no car-to-car contact |

v2 writes all of v1, plus:

| Address | Develified (and v1) | v2 | Why |
|---|---|---|---|
| 0xfec160 | `52800028` mov w8, #1 | `bl 0xfee514` | bench_start: the mode's state, then the race start (§7) |
| 0xfec164 | `B901BA68` str w8, [x19, #0x1b8] | `D503201F` nop | done in bench_start |

v3 (EA's mode is never built). Every site not listed is develified:
`0xfec034`, `0xfec638`, the four fopen calls, `0xfec160`, `0xfec164`.

| Address | Develified | v3 | Why |
|---|---|---|---|
| 0xb0896c | `94138A53` bl 0xfeb2b8 | `bl 0xfee444` | bench_setup: stores the flag as v1, always answers 0 |
| 0xb08970 | `94138A69` bl 0xfeb314 | `D503201F` nop | w0 is already the answer |
| 0x14c10c8 | `97ECA895` bl 0xfeb31c | `D503201F` nop | career stepper off (the flag is still set) |
| 0xb157e0 | `AA1F03F7` mov x23, xzr | `b 0xfee4e4` | bench_pairs, as v1 |
| 0xb09b14 | `54000520` b.eq 0xb09bb8 | `b 0xfee514` | stub_stock: stock stats while the flag is set |
| 0x1016d50 | `F9400260` ldr x0, [x19] | `bl 0xfee52c` | bench_lap: one CSV line per lap |

v4 writes all of v3, plus:

| Address | Develified (and v1..v3) | v4 | Why |
|---|---|---|---|
| 0xbcdb24 | `9400046B` bl 0xbcecd0 | `941082C5` bl 0xfee638 | stub_a: CarAi1pt5, both scans skipped (§3.8) |
| 0x155c46c | `9400004D` bl 0x155c5a0 | `97EA4878` bl 0xfee64c | stub_b: CarAiClassic, both scans skipped |
| 0x102c820 | `36002E40` tbz w0, #0, 0x102cde8 | `17FF0790` b 0xfee660 | stub_c: slipstream suggestion → racing line |
| 0xf1c450 | `D10103FF` sub sp, sp, #0x40 | `1403488A` b 0xfee678 | stub_d: "is slipstream on?" answers 0 |

v5 writes all of v4, plus:

| Address | Develified (and v1..v4) | v5 | Why |
|---|---|---|---|
| 0xb0aed0 | `AA1603E1` mov x1, x22 | `94138DF1` bl 0xfee694 | pool_desc: AI car's desc from the pool file (§3.9) |
| 0xfee574..0xfee5a0 | v3/v4's bench_lap words (garage car id) | 11 words changed | bench_lap: each car's own id (§3.7) |

v6 writes all of v5, plus:

| Address | Develified (and v1..v5) | v6 | Why |
|---|---|---|---|
| 0xc2816c | `A9BE7BFD` stp x29, x30, [sp, #-0x20]! | `140F19AC` b 0xfee81c | bop_entry: BoP modifier from the BoP file (§3.10) |

`0xfec6b4` is where the `cmp` at `0xfec638` goes when the profile isn't
done (the per-frame code goes on).

## 3. The cave

`0xfee444..0xfee514` (v1, 52 words), then either `0xfee514..0xfee550`
(v2's `bench_start`, 15 words) or `0xfee514..0xfee638` (v3's
`stub_stock` and `bench_lap` with their strings, 73 words), then
`0xfee638..0xfee694` (v4's `stub_a`..`stub_d`, 23 words), then
`0xfee694..0xfee81c` (v5's `pool_desc`, `pool_id` and two strings, 98
words), then `0xfee81c..0xfeea40` (v6's `bop_entry`, `bop_num`,
`bop_line` and one string, 137 words); right after `omp-slipstream@v1`
(`0xfee430..0xfee444`), in the dead benchmark filler `0xfedf4c..0xfeeb98`
(`tables/lib-code-caves.csv`, requires nothing). Words from
`tools/asm/rr3_ai_bench.s`, linked with:

```
llvm-mc -triple=aarch64 -filetype=obj --defsym=V=6 rr3_ai_bench.s -o b.o   # V=1..6
ld.lld -Ttext=0xfee444 --defsym=GETTER=0xfeb2b8 --defsym=DOC_DIR=0x12a57f0 \
  --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 --defsym=FLAG=0x1fa0530 \
  --defsym=PAIRS_GO=0xb157e4 --defsym=PAIRS_SKIP=0xb158b0 \
  --defsym=RACE_PHASE=0xf166dc --defsym=NOTIFY=0x12ed244 --defsym=RACE_START=0xf1ac0c \
  --defsym=STOCK_GO=0xb09b18 --defsym=STOCK_UPG=0xb09bb8 --defsym=GAME_GOT=0x1f6d5d8 \
  --defsym=FWRITE=0x1e17d80 --defsym=FCLOSE=0x1e17cf0 \
  --defsym=FOLLOW_1PT5=0xbcecd0 --defsym=AFTER_SCANS_1PT5=0xbcdb34 \
  --defsym=FOLLOW_CLASSIC=0x155c5a0 --defsym=AFTER_SCANS_CLASSIC=0x155c540 \
  --defsym=SLIP_GO=0x102c824 --defsym=SLIP_LINE=0x102cde8 --defsym=SLIP_ON_GO=0xf1c454 \
  --defsym=FREAD=0x1e17ea0 --defsym=FIND_CAR=0xc5c558 --defsym=CARS_GOT=0x1f6d678 \
  --defsym=SETPERF_GO=0xc28170 \
  -e bench_setup -o b.elf b.o
```

### 3.1 bench_setup (0xfee444), from 0xb0896c, x19 = the game

```
fee444  stp  x29, x30, [sp, #-0x10]!
fee448  mov  x29, sp
fee44c  bl   0xfeb2b8              ; x0 = &flag (static set up)
fee450  mov  w9, #0
fee454  mov  w8, #0x10c78
fee45c  ldr  w8, [x19, x8]         ; race mode
fee460  cmp  w8, #0x18             ; OMP: never
fee464  b.eq fee488
fee468  mov  w8, #0x113a0
fee470  ldr  x8, [x19, x8]         ; current event
fee474  cbz  x8, fee488
fee478  ldr  w8, [x8]              ; its id
fee47c  mov  w10, #18130           ; Debug Race Selector event
fee480  cmp  w8, w10
fee484  cset w9, eq
fee488  strb w9, [x0]              ; flag = answer (cleared for any other race)
fee48c  mov  w0, w9
fee490  ldp  x29, x30, [sp], #0x10
fee494  ret
```

The flag is written on every race setup, so a later race that isn't a
selector race clears it again.

v3 changes one word: `fee48c` `2A1F03E0` `mov w0, wzr` (v1, v2: `mov w0,
w9`). The flag is stored as before, the answer is always 0, so
`0xb08974` goes on to `0xb08994`, the factory switch, and the race's own
mode is built (Cup: StandardRaceMode).

### 3.2 bench_fopen (0xfee498), from the four fopen calls

```
fee498  stp  x29, x30, [sp, #-0x130]!
fee4a0  stp  x0, x1, [sp, #0x10]   ; name, mode
fee4a4  bl   0x12a57f0             ; ".../files/doc/"
fee4a8  mov  x3, x0
fee4ac  ldr  x4, [sp, #0x10]
fee4b0  add  x0, sp, #0x20         ; 256-byte buffer
fee4b4  mov  x1, #0x100
fee4b8  adr  x2, "%sai_bench_%s"
fee4bc  bl   0x1e19830             ; snprintf
fee4c0  add  x0, sp, #0x20
fee4c4  ldr  x1, [sp, #0x18]
fee4c8  bl   0x1e17ce0             ; fopen
fee4cc  cbnz x0, fee4dc
fee4d0  adr  x0, "/dev/null"
fee4d4  ldr  x1, [sp, #0x18]
fee4d8  bl   0x1e17ce0             ; fopen
fee4dc  ldp  x29, x30, [sp], #0x130
fee4e0  ret
```

### 3.3 bench_pairs (0xfee4e4), from 0xb157e0

```
fee4e4  adrp x8, 0x1fa0000
fee4e8  ldrb w8, [x8, #0x530]      ; flag
fee4ec  cbnz w8, fee4f8
fee4f0  mov  x23, xzr              ; the replaced instruction
fee4f4  b    0xb157e4              ; pair loop as before
fee4f8  b    0xb158b0              ; past the pair loop
```

`0xb157e0..0xb158b0` is the car pair loop in the physics step `0xb15684`
(`analysis/omp-contact.md`). Wall contact is handled outside it.

### 3.4 Strings

`0xfee4fc` `"%sai_bench_%s"`, `0xfee50a` `"/dev/null"`, padded to
`0xfee514`.

### 3.5 bench_start (0xfee514, v2), from 0xfec160, x19 = the mode

```
fee514  stp  x29, x30, [sp, #-0x10]!
fee518  mov  x29, sp
fee51c  mov  w8, #1
fee520  str  w8, [x19, #0x1b8]     ; the mode's state = racing (develified 0xfec160..0xfec164)
fee524  mov  x0, x19
fee528  mov  w1, #4
fee52c  bl   0xf166dc              ; race phase = 4 (racing)
fee530  mov  x0, x19
fee534  mov  w1, #1
fee538  mov  x2, xzr
fee53c  bl   0x12ed244             ; Observable notify: "race started"
fee540  mov  x0, x19
fee544  bl   0xf1ac0c              ; GameMode race start (sets mode+0x104, race clock)
fee548  ldp  x29, x30, [sp], #0x10
fee54c  ret                        ; back to 0xfec164 (nop), then 0xfec168
```

`0xfec168` is the stack-guard epilogue: it reloads x8 itself (`ldr x8,
[x23, #0x28]`), and x19/x23 are callee-saved, so the three calls don't
disturb it.

### 3.6 stub_stock (0xfee514, v3), from 0xb09b14

```
fee514  b.ne 0xfee524              ; flags of `cmn w8, #1` at 0xb09b10
fee518  adrp x8, 0x1fa0000
fee51c  ldrb w8, [x8, #0x530]      ; flag
fee520  cbz  w8, 0xfee528
fee524  b    0xb09b18              ; base stats (0x12f443c)
fee528  b    0xb09bb8              ; develified "equal" path (garage car's upgrades)
```

`b.cond` reaches only ±1 MB, so the replaced `b.eq` becomes a plain `b`
and the stub tests the flags again. In race set-up `0xb091d4`
(`analysis/ai-lap-bench.md` §7.2), `0xb09b0c..0xb09b14` tests
`[game+0x113b0] == -1` once the garage car's desc equals this car's desc.
Equal: `0xb09bb8`, which (unless `[game+0x98]`) gives
`0x12f5170(garage car+0x190, garage car)`, base stats plus the player's
upgrades. Not equal: `0xb09b18` → `0xb09b24` → `0x12f443c(desc)`, the
base (stock) stats. `w8` is set again on both paths (`0xb09b24`,
`0xb09bb8`).

**Correction (2026-12-06, #1473):** this site only changes the player's
car (car 0). The AI cars' stats are set again later, per car, by the
loading state OPPONENTS (`0xb0a584`, `0xc2816c(car, stats)` at
`0xb0b1d0`), which gives stock stats (`0x12f443c`) unless an opponent
profile asks for an upgrade % or stat targets. So the AI copies were
already stock before v3 (`analysis/race-selector-car-pool.md` §7; Tom
already knew). Earlier versions of these docs said v3 made the AI copies
stock; it didn't need to.

### 3.7 bench_lap (0xfee52c, v3), from 0x1016d50

In the lap-crossing code `0x1016b98` (only caller: the timing update
`0x1017364`, called by StandardRaceMode's per-frame slot), after a lap is
accepted (`0x1016ccc`: current lap ≥ 10000 ms), counted (`0x1016ce4`: w22
= the old count = this lap's index) and closed (`0x102dc10`), right before
the "lap completed" event (`0x12ed244(observer, 9, &event)`). On entry:
x19 = timing, w20 = car index, w22 = lap index, x8 = this car's timer
(`[x19+0x88] + 0xb8 × car`).

```
fee52c  adrp x0, 0x1fa0000
fee530  ldrb w0, [x0, #0x530]      ; flag
fee534  cbnz w0, fee540
fee538  ldr  x0, [x19]             ; flag clear: the replaced load only
fee53c  ret
fee540  stp  x29, x30, [sp, #-0xa0]!
fee548  stp  x21, x23, [sp, #0x10] ; callee-saved regs we use
fee54c  str  x24, [sp, #0x20]
fee550  mov  x0, x8                ; timer
fee554  ldr  x9, [x8]
fee558  ldr  x9, [x9, #0x20]
fee55c  blr  x9                    ; last lap ms ([timer+0x60])
fee560  mov  w23, w0
fee564  mov  w24, #-1              ; car id: none
fee568  adrp/ldr/ldr x8 = game     ; GOT 0x1f6d5d8
fee574  ldrsw x9, [x8, #0xcd8]     ; current car index; < 0: none
fee57c  ldr  x10, [x8, #0xae8]     ; garage list begin
fee580  ldr  x11, [x8, #0xaf0]     ; garage list end
fee588  madd x10, x9, 24, x10      ; (bounds-checked against the end)
fee594  ldr  x10, [x10]            ; car instance (0: none)
fee59c  ldr  w24, [x10, #0x40]     ; car description id
fee5a0  snprintf(sp+0x30, 0x70, "%d, %d, %d, %d\n", w24, w20, w22+1, w23)
fee5c0  w21 = length (<= 0: write nothing; cut to 0x6f)
fee5d4  bench_fopen("laptimes.csv", "a")   ; <doc dir>ai_bench_laptimes.csv, /dev/null if that fails
fee5e0  cbz x0: write nothing
fee5f8  fwrite(sp+0x30, 1, w21, f)          ; 0x1e17d80
fee600  fclose(f)                           ; 0x1e17cf0
fee604  restore x21, x23, x24, x29, x30
fee610  ldr  x0, [x19]             ; the replaced load
fee614  ret
```

Strings: `0xfee618` `"%d, %d, %d, %d\n"`, `0xfee628` `"laptimes.csv"`,
`0xfee635` `"a"`, padded to `0xfee638`.

- **Return:** x0 = `[x19]`, as the replaced load. The caller then tests
  it (`cbz x0`) and calls the event. x19, x20, x22 are not touched;
  nothing caller-saved is live after the hook (x8 and x9 are reloaded at
  `0x1016d64` and `0x1016d6c`). x30 is the caller's to save (it calls
  `0x12ed244` right after; its prologue saves x30).
- **Timer vfunc +0x20:** the timer's vtable is at `0x1ea76e0` (slot 0
  `0xb2241c`). Its `+0x10` (`0x102e4e8`) returns `[timer+0x58]`, the
  running lap that `0x1016ccc` compares with 10000. Its `+0x20`
  (`0x102e4f8`) returns `[timer+0x60]`, which `0x102dc10` writes when it
  closes a lap (`0x102dc58`). So the value is the lap just closed (static
  reading; untested in game).
- **Libc:** `fwrite` is `0x1e17d80` and the length is snprintf's result.
  `0x1e181b0` and `0x1e185c0` are `__fwrite_chk` and `__strlen_chk`
  (PLT, checked against `.rela.plt`), not plain `fwrite` and `strlen`.
- **Car id (v3, v4):** as `selector-times@v2+` reads it
  (`tools/asm/rr3_selector_times.s`). `-1` if there is no current car.
- **Car id (v5):** each car's own, the same 15 words long so nothing
  after it moves (`0xfee568..0xfee5a0`; the first 4 words, `mov w24, #-1`
  and the game load, are v3's):

  ```
  fee568  adrp/ldr/ldr x8 = game        ; as v3
  fee574  F96A8508  ldr x8, [x8, #0x5508]      ; car array
  fee578  B4000148  cbz x8, fee5a0
  fee57c  52815409  mov w9, #0xaa0
  fee580  9BA92288  umaddl x8, w20, w9, x8     ; this car (w20 = car index)
  fee584  F9413D08  ldr x8, [x8, #0x278]
  fee588  B40000C8  cbz x8, fee5a0
  fee58c  F9400108  ldr x8, [x8]               ; CarAppearance
  fee590  B4000088  cbz x8, fee5a0
  fee594  F9649D08  ldr x8, [x8, #0x4938]      ; its car desc (set by 0x156b26c)
  fee598  B4000048  cbz x8, fee5a0
  fee59c  B9400118  ldr w24, [x8]              ; car id (desc+0)
  ```

  Any null on the way leaves `-1`. The chain is the one the race update
  reads (`0xb15e7c..0xb15e84`). It assumes the timing's car index is the
  car array's index (`analysis/race-selector-car-pool.md` §5, inferred).
- **No header:** the file is opened in append mode on every lap, so a
  header would need a "file is empty" test (`ftell`) for little gain. The
  columns are documented here and in the summary.
- **No track id:** `0x991c8c` gives a track id from an event, but which
  event object the lap code could reach safely was not checked. Note the
  track by hand.
- One `fopen`/`fclose` per lap (43 cars × 3 laps = 129 per race): no
  state is kept between laps.

### 3.8 stub_a..stub_d (0xfee638..0xfee694, v4)

Research: `analysis/ai-lap-bench.md` §9 (AI) and §11 (drafting). FLAG =
`0x1fa0530`; x16 is free at all four sites (scratch at a call and at a
function entry). The flag test is the same three words in each stub:
`adrp x16, 0x1fa0000` (`D0007D90`), `ldrb w16, [x16, #0x530]`
(`3954C210`), `cbnz w16, 1f`.

```
fee638 stub_a: D0007D90 3954C210 35000050   flag test (cbnz -> fee648)
fee644         17EF81A3  b 0xbcecd0         flag clear: follow scan, returns to 0xbcdb28
fee648         17EF7D3B  b 0xbcdb34         flag set: past both scans
fee64c stub_b: D0007D90 3954C210 35000050   flag test (cbnz -> fee65c)
fee658         1415B7D2  b 0x155c5a0        flag clear: follow scan, returns to 0x155c470
fee65c         1415B7B9  b 0x155c540        flag set: past the inline side scan
fee660 stub_c: 360000A0  tbz w0, #0, fee674 w0 = 0xc4e980 (slipstream active)
fee664         D0007D90 3954C210 35000050   flag test (cbnz -> fee674)
fee670         1400F86D  b 0x102c824        develified "follow the slipstream" path
fee674         1400F9DD  b 0x102cde8        mode 0, racing line
fee678 stub_d: D0007D90 3954C210 35000070   flag test (cbnz -> fee68c)
fee684         D10103FF  sub sp, sp, #0x40  the replaced instruction
fee688         17FCB773  b 0xf1c454
fee68c         2A1F03E0  mov w0, wzr        slipstream off
fee690         D65F03C0  ret
```

- **stub_a** (CarAi1pt5 update, `0xbcdb24`): develified calls the follow
  scan `0xbcecd0`, then the side scan `0xbcef38` at `0xbcdb30`. With the
  flag set both are skipped; x30 (= 0xbcdb28 from the `bl`) is reloaded
  from the frame at `0xbcdcfc`, so it does no harm.
- **stub_b** (CarAiClassic update, `0x155c46c`): the same for the follow
  scan `0x155c5a0` and the inline side scan `0x155c470..0x155c53c`; x30 is
  restored at `0x155c580`.
- Everything the scans fill (obstacle lists, blocked flags, the car to
  follow) is cleared every frame before they run, so skipping them leaves
  no stale state (`analysis/ai-lap-bench.md` §9.2).
- **stub_c** (`0x102c820`, in the AI slipstream/overtake suggestion
  `0x102c7a4`, both AI types): `0x102cde8` writes mode 0 (racing line).
- **stub_d** (`0xf1c450`, GameModeHelper "is slipstream on?", 10
  callers: per-car slipstream update `0xc4e788`, the physics multiplier
  `0xc4ea08`, `0xc4e980` (stub_c's w0), camera, sound, HUD, debug
  render). With the flag set every caller gets "off". The per-car update
  clears its outputs every frame before asking, and the physics
  multiplier stores nothing, so no slipstream state is left
  (`analysis/ai-lap-bench.md` §11.3). The pair-table builder
  (`0xb16cec..0xb17190`) is not touched: other systems share it.

### 3.9 pool_desc, pool_id (0xfee694..0xfee81c, v5), from 0xb0aed0

Research: `analysis/race-selector-car-pool.md` §2.3, §3.1, §4. In the
loading state OPPONENTS `0xb0a584` (one opponent per call), every path
reaches `0xb0aebc`:

```
b0aebc  ldr  x8, [x20, #0x5508]     ; car array
b0aec0  mov  w10, #0xf390
b0aec4  movk w10, #1, lsl #16
b0aec8  mov  w9, #0xaa0
b0aecc  add  x0, x20, x10           ; game+0x1f390
b0aed0  mov  x1, x22                ; <- bl 0xfee694 (v5)
b0aed4  madd x24, x19, x9, x8       ; this car
b0aed8  bl   0x1348f08              ; livery for desc x1
...
b0af8c  bl   0xc2f2b4               ; car init with desc x22
...
b0b0e4  fcmp s12, #0 ; > 0: 0x12f4808(x22, targets)
b0b104  fcmp s8, #0  ; > 0: 0x12f47cc(x22, s8)
b0b118  bl   0x12f443c              ; else stock stats of x22
b0b1d0  bl   0xc2816c               ; set the car's stats
```

So x22 at `0xb0aed0` decides the AI car's livery, model and stats.
`s8` can be non-zero from `[game+0x123a8]` (`0xb0a748`) or a profile
(`+0x98`); `s12` from a profile (`+0x9c`). The stub sets `s8 = 0` and
`s12 = -1` when it uses a pool car, so the pool car always gets
`0x12f443c`, its own stock stats. With ALL ONE CAR on (`0xb0b048`) the
stats come from car 0 instead (research §2.3). The limited debug menu
doesn't show it up to `trim` v13, so it stays off (default); from `trim`
v14 (#1473) it shows it, and the full menu always did: keep it off.

On entry: x0 = `game+0x1f390`, x8 = `[game+0x5508]`, x9 = `0xaa0` (all
three used right after), x19 = car index (1..42 for the AI), x20 = game,
x22 = the desc chosen so far. x30 is dead (saved in the caller's
prologue, and the caller calls `bl` right after). d8 and d12 are the
caller's callee-saved stats inputs, so setting s8/s12 in the stub is what
the caller sees.

```
fee694  D0007D90 3954C210  flag (0x1fa0530)
fee69c  34000970           cbz w16 -> fee7c8 (only mov x1, x22)
fee6a0  7100067F 5400092B  cmp w19, #1 ; b.lt -> fee7c8 (the player's car)
fee6a8  D10DC3FF           sub sp, sp, #0x370
fee6ac  A9007BFD 910003FD  frame
fee6b4  A90123E0 A90257E9 A90363F7 A9046BF9 A90573FB
                           save x0, x8, x9, x21, x23..x28
fee6c8  10000A40 30000A61  x0 = "pool.txt", x1 = "r"
fee6d0  97FFFF72           bl bench_fopen (0xfee498): <doc dir>ai_bench_pool.txt,
                           /dev/null if it can't be opened
fee6d4  B40006C0           cbz x0 -> fee7ac
fee6d8  AA0003F5           x21 = FILE
fee6dc  F0007BF7 F9433EF7 F94002F7
                           x23 = [[GOT 0x1f6d678]] = car desc manager
fee6e8  2A1F03F8 .. 2A1F03FB
                           w24 ids read, w25 number, w26 state, w27 valid = 0
fee6f8  9101C3E0 D2800021 D2802002 AA1503E3 9438A5E6
                           fread(sp+0x70, 1, 0x100, f) (0x1e17ea0)
fee70c  B4000380           0: end of file -> fee77c
fee710  F90037E0 AA1F03FC  [sp+0x68] = bytes, x28 = 0
fee718  F94037E9 EB09039F 54FFFEC2
                           x28 >= bytes: read the next part
fee724  9101C3E9 387C6929 9100079C
                           w9 = next byte
fee730  360800BA 7100293F 54FFFF01 2A1F03FA 17FFFFF6
                           in a comment: skip to '\n', then state = 0
fee744  5100C12A 7100255F 540000A8 5280014B 1B0B2B39 3200035A 17FFFFEF
                           a digit: w25 = w25 * 10 + digit, in a number
fee760  1200034A 71008D3F 1A9F17FA 531F7B5A
                           other byte: state = 2 if '#', else 0
fee770  34FFFD4A 94000017 17FFFFE8
                           a number just ended: bl pool_id
fee77c  3600005A 94000014  end of file in a number: bl pool_id
fee784  AA1503E0 9438A55A  fclose(f) (0x1e17cf0)
fee78c  3400011B           no valid desc -> fee7ac (nothing changes)
fee790  51000669 1ADB092A 1B1BA549
                           w9 = (w19 - 1) % w27
fee79c  9105C3EA F8695956  x22 = descs[w9] (sp+0x170)
fee7a4  1E2703E8 1E3E100C  fmov s8, wzr ; fmov s12, #-1.0
fee7ac  A94123E0 .. A94573FB A9407BFD 910DC3FF
                           restore x0, x8, x9, x21, x23..x28, x29, x30, sp
fee7c8  AA1603E1           mov x1, x22 (the replaced instruction)
fee7cc  D65F03C0           ret

fee7d0 pool_id:
fee7d0  7101031F 540001A2  64 ids read already: ignore
fee7d8  11000718           w24 += 1
fee7dc  A9BF7BFD 910003FD  frame
fee7e4  AA1703E0 2A1903E1 2A1F03E2 97F1B75A
                           0xc5c558(manager, w25, 0)
fee7f4  A8C17BFD           unframe
fee7f8  B4000080           0 (unknown id): dropped
fee7fc  9105C3E9 F83B5920 1100077B
                           descs[w27++] = desc (sp+0x170 of pool_desc's frame)
fee808  2A1F03F9           w25 = 0
fee80c  D65F03C0           ret
fee810  "pool.txt", fee819 "r", padded to fee81c
```

- **Parser:** a run of digits is an id; any other byte ends it (space,
  comma, tab, CR, LF, `;`, letters...). `#` starts a comment that ends at
  `\n`. Digits in a comment don't count. A number at the end of the file
  without a new line counts. The file is read in parts of 256 bytes; an
  id across two parts reads as one. Ids are unsigned 32-bit; a too-long
  number wraps and is then unknown.
- **64 ids:** the first 64 ids read count, known or not; the rest are
  read past and ignored.
- **Unknown ids** (`0xc5c558` = 0): dropped, so *n* = the number of
  known ids among the first 64, and the order of the known ones is kept.
- **No file:** `bench_fopen` opens `/dev/null`, which reads empty, so no
  id. `fopen` failing on `/dev/null` too: nothing is read or closed.
- **Nothing stored:** the file is opened, read and closed for every AI
  car (42 times while the race loads). The parsed ids live only in the
  stub's frame (0x370 bytes of stack).
- **Mapping:** AI car *i* (car index *i*, 1-based) gets `descs[(i − 1) %
  n]`. Car index 0 (the player's car) is never changed; the state's
  loop starts at the human car count (`analysis/race-selector-car-pool.md`
  §8), so it is not expected there anyway.
- **Not changed:** the opponent record copy at `0xb0b218` keeps the old
  car id (the player's). Nothing found reads it later; not traced.

### 3.10 bop_entry, bop_num, bop_line (0xfee81c..0xfeea40, v6), from 0xc2816c

Research: `analysis/omp-bop.md` §1, §3, §5 (site B). `Car::setPerformance`
`0xc2816c(car x0, holder x1)` stores `[x1]` (the new `CarPerformance`) at
`car+0x2d8` and frees the old one. Race set-up `0xb09b40` (every slot)
and OPPONENTS `0xb0b1d0` (every AI car) call it, so in a bench race every
car's new stats object passes through it before the gearbox is set up.

```
c2816c  stp  x29, x30, [sp, #-0x20]!   ; <- b 0xfee81c (v6)
c28170  str  x19, [sp, #0x10]          ; bop_entry goes on here
```

**Flag clear:** `bop_entry` runs the replaced `stp` and branches to
`0xc28170`: 4 instructions, nothing else touched (x16 only, free at a
function entry).

**Flag set:**

1. A 0x1a0 frame: x29/x30, x0/x1, x19..x28 at `sp..sp+0x70`; the line's
   four values at `sp+0x70`; the read buffer at `sp+0x80` (0x100 bytes);
   the modifier at `sp+0x180` (20 bytes); the buffer's byte count at
   `sp+0x198`.
2. `stats = [x1]`, `desc = [stats+0x4a8]`, `id = [desc]`. Either pointer
   null: no file is opened.
3. `bench_fopen("bop.txt", "r")` → `<doc dir>ai_bench_bop.txt`, or
   `/dev/null` (reads empty).
4. Parse (`fread` in parts of 256 bytes; a line across two parts reads
   as one):
   - a number is an optional `-` (or `+`), digits, an optional `.` and
     more digits; `.5` is a number. Any other byte ends a number.
   - `#` starts a comment up to `
`; a new line ends the line;
   - field 0 of a line is the car id, fields 1..4 the values;
     `bop_num` turns each value into a float: digits / 10^(digits after
     `.`), negated after `-`, clamped to −50..+50 (`fmin`, `fmax`); more
     than five numbers on a line: the rest are ignored;
   - at the end of each line (and at the end of the file) `bop_line`
     copies the four values (missing = 0) into the modifier if the line's
     id is the car's id, and clears the line. So the last line for the id
     wins.
5. `fclose`. If the id was on a line: modifier type = 4, then
   `[[stats]+0x70](stats, &modifier)`.
6. Restore x0, x1, x19..x30, sp; the replaced `stp`; `b 0xc28170`.

**The modifier** (`analysis/omp-bop.md` §1): `{u32 type; f32 top speed,
0-60, braking, grip}`. Type 4 (`0x1309aa8`, jump table `0x51ae3d`):
`s ×= 1 + v/100`, applied after the upgrades on every recompute. vslot
+0x70 pushes it onto the stats object's modifier list and recomputes
(vtable slot +0xe0):

| Stats kind | Vtable | Slot +0x70 |
|---|---|---|
| Legacy | `0x1ecb050` | `0x12fc708` (list at `+0x538`) |
| Power2 | `0x1ecb990` | `0x130ab88` (list at `+0x4f8`) |
| AI fixed-percent (`0x12f462c`) | `0x1ecb870` | `0x12f5928`: `ret` |

(Slot +0x70 = the vptr (vtable + 0x10) + 0x70; read from the
`R_AARCH64_RELATIVE` relocations, 2026-12-07.) The fixed-percent kind
ignores modifiers, so an AI car built with an upgrade percentage would
get no BoP. Bench AI cars are built stock (`0x12f443c`, Legacy or Power2
by `desc+0x70`), so it should not occur in a bench race.

Labels (V=6): `bop_entry` 0xfee81c, flag-clear exit 0xfee99c,
`bop_num` 0xfee9a4, `bop_line` 0xfeea10, `"bop.txt"` 0xfeea38. The
mode string `"r"` is v5's `pool_mode` (0xfee819).

## 4. Patch sites

All sites and the cave are in `tables/lib-patch-sites.csv` (variants
`ai-bench-v1` .. `ai-bench-v6`). v6: `find` showed `0xc2816c..0xc28170`
and `0xfee81c..0xfeea40` free, and `caves` showed `0xfee81c..0xfeeb0c`
free (752 bytes, 2026-12-07); v6 uses 548 of them. v5: `find` showed `0xb0aed0` free, and
`caves` showed `0xfee694..0xfeeb98` free (2026-12-06); `0x1016d50` is
already ours (v3). v4: `find` showed `0xbcdb24`,
`0x155c46c`, `0x102c820`, `0xf1c450` free, and `caves` showed
`0xfee638..0xfeeb98` free (2026-12-05). `rr3_patch_sites.py
find` showed them free at design time (v2: `0xfec160..0xfec168` and
`0xfee514..0xfee550`; v3: `0xb09b14`, `0x1016d50` and the cave's free
part `0xfee550..0xfeeb98`, 2026-12-05); `check` passes with them.

**Flag readers (v3, 2026-12-05).** All references to `0x1fa0530` and its
getter, reader and stepper in the develified lib (bl targets and
`adrp`+`add`/`ldrb`/`strb` with page `0x1fa0000`):

| Where | What |
|---|---|
| `0xb0896c`, `0xb08970` | game_DoSetupGameMode: our bench_setup site |
| `0x14c10b8`, `0x14c10bc`, `0x14c10c4`, `0x14c10c8` | front end: flag set → `0xfeb31c`, EA's career stepper (kept nop in v3) |
| `0xfeb2c4..0xfeb310` | the getter itself (guard `0x1fa0528`, sets the flag to 0 once) |

Nothing else reads it in the lib, so with v3 the flag only drives our
own code (bench_pairs, stub_stock, bench_lap) and the nop'd stepper.

## 5. Test (`tools/tests/rr3_ai_bench_test.py`)

- The cave words match the `.s` file as linked above (when llvm-mc and
  ld.lld are installed).
- `patch --version 1` changes only the ten sites and the cave
  `0xfee444..0xfee514`; `contents()` gives `ai-bench@v1`.
- `patch` (v2) changes only v1's sites, `0xfec160`, `0xfec164` and the
  cave `0xfee444..0xfee550`; it equals v1 everywhere else. `contents()`
  gives `ai-bench@v2`. Patching v1 gives the same v2.
- Unicorn, from the real call sites:
  - `0xb0896c..0xb08974`: the flag is 1 only for event 18130 when the
    mode is not 0x18; it is 0 for another event, OMP, or no event.
    Develified answers the flag unchanged.
  - `0xfec214`: opens `<doc dir>ai_bench_laptimes.csv`, then `/dev/null`
    when that fails. Develified opens `laptimes.csv`.
  - `0xb157e0`: goes to `0xb157e4` with x23 = 0 when the flag is clear,
    and to `0xb158b0` when it is set.
  - `0xfec160..0xfec168`, x19 = a fake mode, the three calls hooked:
    v2 calls `0xf166dc(mode, 4)`, `0x12ed244(mode, 1, 0)`,
    `0xf1ac0c(mode)` in that order, sets `mode+0x1b8` = 1 and reaches
    `0xfec168` with x19 and x23 kept. Develified and v1 only set
    `mode+0x1b8` = 1.
  - All v1 checks run on v2 too.
- `patch` (v3) changes only `0xb0896c`, `0xb08970`, `0x14c10c8`,
  `0xb157e0`, `0xb09b14`, `0x1016d50` and the cave `0xfee444..0xfee638`;
  the other v1/v2 sites are develified. `contents()` gives
  `ai-bench@v3`; patching v1 or v2 gives the same v3.
- Unicorn, v3:
  - `0xb0896c`: the flag is stored as in v1, the answer is always 0.
  - `0xfec214`, `0xfec160`: develified behaviour.
  - `0xb157e0`: as v1.
  - `0xb09b0c..`, x20 = game+0x10bb8: develified and v3 with the flag
    clear go to `0xb09bb8` when `[game+0x113b0] == -1`, else `0xb09b18`;
    v3 with the flag set always goes to `0xb09b18`.
  - `0x1016d50..0x1016d54`, fake timing, timer and garage list:
    develified and v3 with the flag clear only load x0 = `[x19]`. v3 with
    the flag set calls the timer's vfunc +0x20, opens
    `<doc dir>ai_bench_laptimes.csv` ("a"), writes `"1147, 3, 2,
    61234\n"` (car id, index 3, lap index 1, 61234 ms), closes it, and
    returns x0 = `[x19]` with x19, x20, x22 and sp kept. With no current
    car the line starts with `-1`.
- `patch` (v4, the default) equals v3 except at `0xbcdb24`, `0x155c46c`,
  `0x102c820`, `0xf1c450` and the cave `0xfee638..0xfee694`; `contents()`
  gives `ai-bench@v4`. Every v3 unicorn check passes on v4 too.
- Unicorn, v4:
  - `0xbcdb24` and `0x155c46c`: develified, v3 and v4 with the flag clear
    call the follow scan with x30 = the next instruction; v4 with the flag
    set reaches `0xbcdb34` / `0x155c540` without calling it.
  - `0x102c820`: w0 bit 0 clear → `0x102cde8` always; set → `0x102c824`
    (develified, v4 flag clear) or `0x102cde8` (v4 flag set).
  - `0xf1c450`: develified and v4 with the flag clear reach `0xf1c454`
    with sp − 0x40; v4 with the flag set returns w0 = 0 to x30 with sp
    unchanged.
- `patch` (v5, the default) equals v4 except at `0xb0aed0`, bench_lap's
  id chain `0xfee574..0xfee5a0` and the cave `0xfee694..0xfee81c`;
  `contents()` gives `ai-bench@v5`. Every v4 unicorn check passes on v5
  too.
- Unicorn, v5:
  - `0x1016d50`: with a fake car array, the line carries the car's own
    id (`336, 3, 2, 61234`; `591` for car 42 with no garage car); `-1`
    when the car array, `[car+0x278]`, the CarAppearance or the desc is
    null.
  - `0xb0aed0..0xb0aed4`, x22 = the player's desc, s8 = 25, s12 = 0.5,
    libc and `0xc5c558` hooked (fread hands out at most 100 bytes per
    call): develified, v4 and v5 with the flag clear, and v5 for car
    index 0, give x1 = x22 and open nothing. v5 with the GT4 pool file:
    car *i* = 1..42 gets id (*i* − 1) % 7, s8 = 0, s12 = −1; the file is
    opened as `<doc dir>ai_bench_pool.txt` ("r") and closed. A mixed file
    (commas, tabs, CR/LF, `;`, a comment with digits, a 150-byte comment,
    an id across two fread parts) gives the same 7 ids. 70 ids: only the
    first 64 are looked up; car 65 gets the first, car 64 the 64th.
    Unknown ids are dropped (`1 336 2 333 3` with 336, 333 known: car 2
    → 333, car 3 → 336). No valid id, an empty file, comments only, or
    no file (`/dev/null`) keep x22, s8, s12. x0, x8, x9, x19..x28 and sp
    are kept in every case.
- `patch` (v6, the default) equals v5 except at `0xc2816c` and the cave
  `0xfee81c..0xfeea40`; `contents()` gives `ai-bench@v6`. Every v5
  unicorn check passes on v6 too.
- Unicorn, v6: `0xc2816c..0xc28170`, x1 = a holder of a fake stats object
  (vtable slot +0x70 hooked; desc with the car id at `+0x4a8`), libc
  hooked (fread hands out at most 100 bytes per call); x0, x1, x19..x29
  kept, sp − 0x20 with x29, x30 stored as the replaced `stp` does, in
  every case:
  - develified, v5 and v6 with the flag clear open nothing and add
    nothing;
  - `570, -2, 2, 2, -2` for car 570: one call `(stats, {4, −2, 2, 2,
    −2})`; for car 559 none; the file is closed;
  - a mixed file (`+1.5`, `-0.25%`, `.5`, tabs, `;`, CR/LF, a comment
    with numbers, missing values, extra values, `75` / `-120` clamped to
    50 / −50, a lone `-`, a 120-byte comment, the last line for 570 split
    across two fread parts with no final new line) gives the expected
    four values for each of 559, 563, 567, 605, 570, and nothing for ids
    not in it;
  - an empty file, comments only, another id (5700), no file
    (`/dev/null`), a null stats object or desc: no call;
  - with the AI kind's real slot `0x12f5928` (`ret`) the call runs and
    returns.
- A gzipped output, unexpected bytes refused, `--restore` byte for byte
  from v1..v6; v1..v5 patched to v6 give the same v6; `--version 5`
  from v6 gives v5, `--version 4` from v5 gives v4, `--version 3` from
  v4 gives v3.

## 6. Not checked (in game)

v6 (also in the summary):

- Every bench car's stats pass `0xc2816c` (static: `0xb09b40`,
  `0xb0b1d0`), and the gearbox init (`0x10b348c`) runs after it
  (`analysis/omp-bop.md` §3, [I]).
- A type 4 modifier on top speed and grip changes real pace (drag, the
  speed cap and the tyre model's grip source were not traced); how much
  each % moves a lap is the first test's question.
- The AI's driving follows the modified stats.
- After a bench race the flag stays set until the next race's set-up;
  `setPerformance` callers outside races (`0x14d8fbc`, `0x14d91b4`,
  showroom-type [I]) would read the file then. Only that temporary stats
  object is affected.
- About 85 opens of the BoP file while the race loads (race set-up and
  OPPONENTS each call `setPerformance` per car; plus 42 of the pool
  file): load time not measured.

v5 (also in the summary):

- `0xb0a584` runs for car indices 1..42 in a selector Cup, and
  `c2f2b4` loads a different model on a car race set-up already set up
  with the player's model (career races do this).
- Memory and load time with 6–8 different models; 42 different models.
- A pool car whose files are not on the phone ("Failed to load opponent
  car", then unknown).
- Timing car index = car array index (§3.7, v5 car id).
- Results screen, names, sounds and grid order with mixed cars.
- Whether anything reads the opponent record's car id later.
- 42 opens of the pool file while the race loads: load time not
  measured.

v4 (also in the summary):

- The AI with both scans off drives into the car ahead without slowing;
  with contact off it passes through, and laps in traffic approach the
  clean-air laps.
- The field meanings behind §9 (scan outputs cleared every frame; mode 0
  = racing line) and that `0x102c7a4` is the slipstream suggestion.
- Whether Cup races had drafting at all before v4 (tweakable defaults
  not read); with v4 it is off either way.
- car+0x354 stays 0 in a bench race (its only other writer is a debug
  path, `analysis/ai-lap-bench.md` §11.4); if not, that car could still
  get a slipstream effect.

v3 (also in the summary):

- `[game+0x113b0] == -1` in a selector Cup. It only matters for the
  player's car: the AI copies were already stock (§3.6 correction).
- Timer vfunc +0x20 is the lap just closed (static reading above).
- The race goes on while the player's car is parked.
- The selector car is the current career car (`+0xcd8`).

v1, v2 (EA's mode, no longer used by v3):

- Whether the player's car is one of the 43 slots (AI-driven) or not.
- Whether a Cup builds the mode for each round.
- What `0xfec6b4` onward does at the end of the race, now that the
  profile never ends (inferred: the race ends as a normal race does, or
  waits to be left).
- `car + 0xa90` in the CSV line.
- Whether AI avoidance (`CarAIAvoidance`) still steers around cars
  that it can no longer touch. (Answered for v3: yes, through the follow
  and side scans; `CarAIAvoidance` itself is dead code. v4 gates them.)

## 7. v2: the race start (2026-12-05)

**What b64-alpha (v1) showed** (Tom, 2026-12-04): Race Selector Cup on
Daytona Road Course. The whole grid loads, but there is no clock, no
countdown and no lights, and nothing moves. No crash.

**Why** (static, `analysis/ai-lap-bench.md` §5):
`AiPerformanceMeasuringMode` derives from `GameMode`, not from
`StandardRaceMode_Base`. The countdown and the race start belong to
`StandardRaceMode`. The bench's per-frame slot 45 (`0xfebe60`) does run
(`GameMode::Update` `0xf15670` calls it every frame): it sets the cars
up, sets them to driving and sets its own state `+0x1b8` = 1 at
`0xfec160..0xfec164`. But nothing runs the sequence every race mode runs
when its countdown ends. StandardRaceMode:

```
103ca50  mov  w1, #4
103ca54  mov  x0, x19
103ca58  bl   0xf166dc             ; race phase = 4 (racing)
103ca5c  mov  w1, #1
103ca60  mov  x0, x19
103ca64  mov  x2, xzr
103ca68  str  w23, [x19, #0x170]   ; StandardRaceMode's own state (not in the bench)
103ca6c  bl   0x12ed244            ; "race started"
103ca70  mov  x0, x19
  ...                              ; epilogue
103ca84  b    0xf1ac0c             ; GameMode race start (tail call)
```

The same sequence is at `0xffdee0..0xffdef8` and `0x1031534..0x103154c`.

**Fix:** v2 runs the three calls from the bench's own "racing" point, in
the same order (§3.5). Cars start on the mode's first frame: no
countdown.

**Not known** (only an in-game test of v2 shows it):

- whether anything else the countdown does first is also needed (for
  example `0xc0015c(game+0x1f2a0, 1)`);
- whether the race phase must go through 2 and 3 before 4.

## 8. v2 crash and v3: the game's own race (2026-12-05)

**v2 test** (Tom, 2026-12-05): the game crashes while the race loads. A
null pointer read in `RuleSet_RaceMetrics`' phase handler (`0xb35ca8`),
reached from our `bench_start` through the phase change `0xf166dc(mode,
4)`. EA's mode never initialises its rule sets (`0xfea708`, 18 callers,
all in other modes), so the first rule set that needs its car crashes
(`analysis/ai-lap-bench.md` §6).

**v3** (option B, Tom's choice; `analysis/ai-lap-bench.md` §7): EA's mode
is dropped. bench_setup still sets the flag but always answers 0, so a
selector Cup is built as StandardRaceMode with its own countdown, rule
sets and race start. Every site that only served EA's mode is back to
develified. Added: `stub_stock` (§3.6) and `bench_lap` (§3.7). Kept:
`bench_pairs`, the stepper nop (the front end still reads the flag, §4)
and `bench_fopen`'s code (used by `bench_lap`). AI skill is not patched:
the debug menu's AI Skill = Hard sets the global override `0x1f815f0` to
100.

## 9. v4: the AI ignores other cars, no drafting (2026-12-05)

**v3 test** (Tom, 2026-12-05): works, but the AI still slows for and
steers around nearby cars with contact off; cars that started at the
back lap about 2 s slower (`analysis/ai-lap-bench.md` §8).

**v4** = v3 + four sites, all gated by the bench flag (§2, §3.8):

- the follow and side scans of both AI types are skipped (stub_a,
  stub_b), so the AI drives as if alone; walls are still avoided;
- the AI slipstream/overtake suggestion always picks the racing line
  (stub_c);
- "is slipstream on?" answers 0, so no car gets a drafting boost (stub_d;
  Tom approved gating drafting too, 2026-12-05).

Research: `analysis/ai-lap-bench.md` §9 and §11. Untested in game (§6).

## 10. v5: car pool (2026-12-06)

Tom (2026-12-06, #1473): a selector Cup bench race should draw its AI
grid from a chosen pool, so one race compares a whole group. Research:
`analysis/race-selector-car-pool.md`. Decided there (Tom): our own file
`files/doc/ai_bench_pool.txt`, read for each AI car, nothing stored; at
most 64 ids; unknown ids skipped; no file or no valid id = copies as
before; no download-list hook yet.

**v5** = v4 + `pool_desc` at `0xb0aed0` (§3.9) + bench_lap logs each
car's own id (§3.7). Without a pool file v5 behaves as v4 (the AI are
copies; the id column gives the same value as v4, through a different
path). Untested in game (§6).

## 11. v6: bench BoP (2026-12-07)

Tom (2026-12-07, #1491 decision, step 1 of 3): a per-car Balance of
Performance, measured on the bench first. Decided: site B
(`Car::setPerformance` entry `0xc2816c`, every race car), the four
modifier stats only (no mass), type 4, one value set per car id, values
from `files/doc/ai_bench_bop.txt` on the bench, gated on the bench flag
only (never OMP yet). Steps 2 (tuning on the bench) and 3 (OMP, values
from `onlinemp.dat`) come later.

**v6** = v5 + `bop_entry` at `0xc2816c` (§3.10). Without a BoP file v6
behaves as v5. The file's values are applied as written: for 0-60 and
braking a positive value is a slower car (summary, "The BoP file").
The −50..+50 clamp is ours (not in the decision): it keeps a typo such
as `-100` from setting a stat to 0. Untested in game (§6).
