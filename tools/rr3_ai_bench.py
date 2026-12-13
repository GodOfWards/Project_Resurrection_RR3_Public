#!/usr/bin/env python3
"""AI lap-time bench for a test-only build, in libRealRacing3.so (v14.0.1,
arm64, develified build). Issue #1435; research in analysis/ai-lap-bench.md.
Guide: docs/ai-bench.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

NOT FOR PUBLIC BUILDS: every Debug Race Selector race becomes a bench race.

EA left a benchmark game mode in the lib, AiPerformanceMeasuringMode
(constructor 0xfeb4a4), built instead of any race's own mode when a flag
(byte 0x1fa0530) is set. Nothing in the lib sets it. In that mode every car
(the player's too) is AI-driven at skill 100 (profile `Benchmark100`) and
each car's lap times are appended to a CSV file. v1 (`ai-bench@v1`):

  0xb0896c  bl 0xfeb2b8     -> bl 0xfee444 (bench_setup: flag = the race is
                               not OMP (mode 0x18) and its event is 18130,
                               every Debug Race Selector race)
  0xb08970  bl 0xfeb314     -> nop          (w0 already the answer)
  0x14c10c8 bl 0xfeb31c     -> nop          (EA's career stepper off: with
                               the flag set it starts career events by
                               itself and stops the app at the end)
  0xfec034  mov w25,#100.0  -> mov w25, wzr (cars at 0 % upgrades: stock)
  0xfec638  cmp w24,#0x2a   -> b 0xfec6b4   (no profile change: Benchmark100
                               runs until the race is left; the eight
                               GripTest profiles never start)
  0xfec214, 0xfec398, 0xfec458, 0xfec894  bl fopen -> bl 0xfee498
                               (bench_fopen: files/doc/ai_bench_<name>,
                               /dev/null if that fails; EA's names are
                               relative and would give fwrite a NULL)
  0xb157e0  mov x23, xzr    -> b 0xfee4e4   (bench_pairs: the car pair
                               collision loop is skipped while the flag is
                               set: no car-to-car contact)

v2 (`ai-bench@v2`, 2026-12-05) = v1 plus the race start. In b64-alpha
(v1) the grid loaded but no clock, countdown or lights came and nothing
moved: the mode derives from GameMode, not StandardRaceMode_Base, so the
race-start sequence every race mode runs after its countdown never ran
(analysis/ai-lap-bench.md section 5):

  0xfec160  mov w8, #1      -> bl 0xfee514  (bench_start: the mode's state
                               = 1 as develified, then 0xf166dc(mode, 4)
                               race phase racing, 0x12ed244(mode, 1, 0)
                               "race started", 0xf1ac0c(mode) GameMode
                               race start, StandardRaceMode's order
                               0x103ca50..0x103ca84)
  0xfec164  str w8, [x19, #0x1b8] -> nop  (done in bench_start)

v3 (`ai-bench@v3`, 2026-12-05). v2 crashed when the race loaded: EA's
mode never initialises the race's rule sets (analysis/ai-lap-bench.md
section 6). v3 drops EA's mode: a Race Selector Cup runs as the game's own
StandardRaceMode (mode 2), and only our pieces are added (section 7):

  0xb0896c  bench_setup     as v1, but it always answers 0: the flag is
                            set as before, the factory builds the race's
                            own mode. 0xb08970 stays nop.
  0x14c10c8 nop             kept: the front end (0x14c10bc) is the flag's
                            only other reader and would run EA's stepper
  0xb157e0  bench_pairs     kept (no car-to-car contact)
  0xfec034, 0xfec638, the four fopen calls, 0xfec160, 0xfec164
                            back to develified (EA's mode is never built)
  0xb09b14  b.eq 0xb09bb8 -> b 0xfee514 (stub_stock: while the flag is
                            set, every car gets base stats from 0x12f443c,
                            not the player's upgrades from 0x12f5170)
  0x1016d50 ldr x0, [x19] -> bl 0xfee52c (bench_lap: while the flag is set,
                            one line per accepted lap to
                            files/doc/ai_bench_laptimes.csv:
                            "car id, car index, lap, lap ms"; returns
                            with x0 = [x19])

v4 (`ai-bench@v4`, 2026-12-05) = v3 plus four sites, so the AI drives as
if alone and nobody drafts (analysis/ai-lap-bench.md sections 9 and 11).
v3 worked in game (b64-alpha), but the AI still braked for and steered
around nearby cars, about 2 s a lap for cars in traffic. While the flag is
set:

  0xbcdb24  bl 0xbcecd0     -> bl 0xfee638 (stub_a, CarAi1pt5: the follow
                               scan and the side scan 0xbcef38 are skipped,
                               on at 0xbcdb34)
  0x155c46c bl 0x155c5a0    -> bl 0xfee64c (stub_b, CarAiClassic: the follow
                               scan and the inline side scan are skipped,
                               on at 0x155c540)
  0x102c820 tbz w0,#0,0x102cde8 -> b 0xfee660 (stub_c, both AI types: the
                               slipstream/overtake suggestion always takes
                               0x102cde8, racing line)
  0xf1c450  sub sp,sp,#0x40 -> b 0xfee678  (stub_d: GameModeHelper "is
                               slipstream on?" answers 0, so no car gets a
                               drafting boost; every caller asks it each frame)

v5 (`ai-bench@v5`, 2026-12-06) = v4 plus a car pool (#1473, research in
analysis/race-selector-car-pool.md). While the flag is set:

  0xb0aed0  mov x1, x22     -> bl 0xfee694 (pool_desc, in the loading state
                               OPPONENTS 0xb0a584: AI car i (index >= 1)
                               gets car (i - 1) % n of
                               files/doc/ai_bench_pool.txt, looked up with
                               0xc5c558([0x1f9b680], id, 0), with stock
                               stats (s8 = 0, s12 = -1); the file is read
                               again for every AI car. No file, no valid id:
                               the player's car, as v4)
  bench_lap (0xfee574..0xfee59c, 11 words): the car id is each car's own,
                               [[[[car+0x278]]+0x4938]], car = [game+0x5508]
                               + 0xaa0 * index; -1 if a pointer is null

v6 (`ai-bench@v6`, 2026-12-07) = v5 plus a bench BoP (#1491 step 1,
research in analysis/omp-bop.md). While the flag is set:

  0xc2816c  stp x29,x30,[sp,#-0x20]! -> b 0xfee81c (bop_entry, the entry
                               of Car::setPerformance, every race car: the
                               new stats object's car id ([[stats+0x4a8]])
                               is looked up in files/doc/ai_bench_bop.txt;
                               if listed, a PerformanceModifier
                               {type 4, top speed, 0-60, braking, grip}
                               (stat x (1 + v/100)) is added through the
                               object's vslot +0x70; then the replaced
                               instruction and on at 0xc28170. No file, or
                               the car not listed: nothing changes)

Cave (tools/asm/rr3_ai_bench.s, one source, symbol V = 1, 2, 3, 4, 5, 6):
0xfee444..0xfee514 (v1, 52 words), 0xfee514..0xfee550 (v2's
bench_start, 15 words) or 0xfee514..0xfee638 (v3's stub_stock and
bench_lap, 73 words), then 0xfee638..0xfee694 (v4's stub_a..stub_d, 23
words), then 0xfee694..0xfee81c (v5's pool_desc and pool_id, 98
words), then 0xfee81c..0xfeea40 (v6's bop_entry, bop_num, bop_line,
137 words); right after omp-slipstream@v1, in the free part of
the dead benchmark filler 0xfedf4c..0xfeeb98 (tables/lib-code-caves.csv,
requires nothing).

Output: files/doc/ai_bench_laptimes.csv. v1, v2: one line per car per
lap, "event id, profile name, lap, car field +0xa90, lap ms" (EA's
format). v3: "car id, car index, lap, lap ms", no header (v3, v4: the
id is the player's garage car for every car; v5: each car's own).
Input (v5): files/doc/ai_bench_pool.txt, car ids separated by anything
that is not a digit, `#` to the end of the line a comment, at most 64 ids.
Input (v6): files/doc/ai_bench_bop.txt, one line per car,
"car id, top speed %, 0-60 %, braking %, grip %" (each stat x (1 + v/100):
for 0-60 and braking a positive value is a SLOWER car), numbers like -2,
+1.5 or .5, `#` comments, missing values 0, each clamped to -50..+50, the
last line for an id counts.
v1 tested in b64-alpha (race never starts); v2 crashed when the race
loaded; v3 works in game (b64-alpha, 2026-12-05); v4, v5, v6 untested in game.

Usage:
  rr3_ai_bench.py check LIB
  rr3_ai_bench.py patch IN OUT [--version 1|2|3|4|5|6] [--restore]
--version writes an older version for testing (default: the latest).
IN may be develified or v1..v6, gzipped or not; OUT is written uncompressed
(or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 6
VERSIONS = (1, 2, 3, 4, 5, 6)
REQUIRES = []                         # the cave needs nothing switched off first

NOP = 0xD503201F
CAVE = 0xFEE444
CAVE_END = 0xFEEA40                   # v1 ends at 0xfee514; v2's bench_start or v3's stubs follow; v4's at 0xfee638; v5's at 0xfee694; v6's at 0xfee81c
SETUP, FOPEN_CAVE, PAIRS, START = CAVE, CAVE + 0x54, CAVE + 0xA0, CAVE + 0xD0
STOCK, LAP = CAVE + 0xD0, CAVE + 0xE8  # v3
STUB_A, STUB_B, STUB_C, STUB_D = 0xFEE638, 0xFEE64C, 0xFEE660, 0xFEE678  # v4
POOL = 0xFEE694                                                           # v5
V5_LAP_ID = 0xFEE574                  # v5: bench_lap's car id chain (11 words change)
BOP = 0xFEE81C                                                            # v6


def b(at, to):
    return 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF)


def bl(at, to):
    return 0x94000000 | (((to - at) >> 2) & 0x3FFFFFF)


# (address, develified word, v1 word, v2 word, v3 word, v4 word, v5 word, v6 word)
FOPEN_V12 = lambda at: (bl(at, FOPEN_CAVE), bl(at, FOPEN_CAVE))
SITES = [(a, *words, *(words[-1],) * 3) for a, *words in (      # v4 = v5 = v6 = v3 at v1..v3's sites
    (0xB0896C, 0x94138A53, *(bl(0xB0896C, SETUP),) * 3),          # bl 0xfeb2b8 (the mode's static)
    (0xB08970, 0x94138A69, NOP, NOP, NOP),                        # bl 0xfeb314 (its flag)
    (0x14C10C8, 0x97ECA895, NOP, NOP, NOP),                       # bl 0xfeb31c (career stepper)
    (0xFEC034, 0x52A85919, 0x2A1F03F9, 0x2A1F03F9, 0x52A85919),   # mov w25, #0x42c80000 -> mov w25, wzr
    (0xFEC638, 0x7100AB1F, *(b(0xFEC638, 0xFEC6B4),) * 2, 0x7100AB1F),  # cmp w24, #0x2a (profile end)
    (0xFEC214, 0x9438AEB3, *FOPEN_V12(0xFEC214), 0x9438AEB3),     # bl fopen ("laptimes.csv")
    (0xFEC398, 0x9438AE52, *FOPEN_V12(0xFEC398), 0x9438AE52),     # bl fopen ("aiperformancepos.csv")
    (0xFEC458, 0x9438AE22, *FOPEN_V12(0xFEC458), 0x9438AE22),     # bl fopen ("performancenodebynode.csv")
    (0xFEC894, 0x9438AD13, *FOPEN_V12(0xFEC894), 0x9438AD13),     # bl fopen ("aidecisions.csv")
    (0xB157E0, 0xAA1F03F7, *(b(0xB157E0, PAIRS),) * 3),           # mov x23, xzr (pair loop start)
    (0xFEC160, 0x52800028, 0x52800028, bl(0xFEC160, START), 0x52800028),  # mov w8, #1 (v2: race start)
    (0xFEC164, 0xB901BA68, 0xB901BA68, NOP, 0xB901BA68),          # str w8, [x19, #0x1b8] (v2: in bench_start)
    (0xB09B14, 0x54000520, 0x54000520, 0x54000520, b(0xB09B14, STOCK)),   # b.eq 0xb09bb8 (v3: stock stats)
    (0x1016D50, 0xF9400260, 0xF9400260, 0xF9400260, bl(0x1016D50, LAP)),  # ldr x0, [x19] (v3: lap logger)
)] + [(a, dev, dev, dev, dev, v4, v4, v4) for a, dev, v4 in (         # v4, v5 and v6
    (0xBCDB24, 0x9400046B, bl(0xBCDB24, STUB_A)),                 # bl 0xbcecd0 (1pt5 follow scan)
    (0x155C46C, 0x9400004D, bl(0x155C46C, STUB_B)),               # bl 0x155c5a0 (Classic follow scan)
    (0x102C820, 0x36002E40, b(0x102C820, STUB_C)),                # tbz w0, #0, 0x102cde8 (slipstream suggestion)
    (0xF1C450, 0xD10103FF, b(0xF1C450, STUB_D)),                  # sub sp, sp, #0x40 ("is slipstream on?")
)] + [
    (0xB0AED0, *(0xAA1603E1,) * 5, *(bl(0xB0AED0, POOL),) * 2),   # mov x1, x22 (v5: car pool)
    (0xC2816C, *(0xA9BE7BFD,) * 6, b(0xC2816C, BOP)),             # stp x29, x30, [sp, #-0x20]! (v6: BoP)
]
CAVE_DEVELIFIED = (
    0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0,
    0xF9000D09, 0x3C808100, 0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A,
    0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x94000272,
    0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A5AB, 0x910003F7, 0x910022F5, 0x90FFA321,
    0x0F030480, 0x52800028, 0x9131A421, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF,
    0xFD0013E0, 0xB90003E8, 0x9417AEE5, 0xB0FF9CE8, 0x3DC33500, 0xB90033FF, 0x3D800BE0,
    0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9,
    0x3DC002A0, 0xF9000D09, 0x3C808100,
    # 0xfee514..0xfee550 (v2's bench_start)
    0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x94000247, 0x394023E8, 0x36000068,
    0xF9400FE0,
    # 0xfee550..0xfee638 (rest of v3's stubs)
    0x9438A580, 0x910003F7, 0x910022F5, 0xF0FF9DC1, 0x0F030480, 0x52800028, 0x91248021,
    0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8, 0x9417AEBA,
    0xD0FF9CC8, 0x3DC02D00, 0xB90033FF, 0x3D800BE0, 0xA95CA668, 0xEB09011F, 0x54000222,
    0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09, 0x3C808100,
    0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x9400021C, 0x394023E8, 0x36000068,
    0xF9400FE0, 0x9438A555, 0x910003F7, 0x910022F5, 0xB0FF9EA1, 0x0F030480, 0x52800028,
    0x91038421, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8,
    0x9417AE8F, 0xF0FF9CC8,
    # 0xfee638..0xfee694 (v4's stub_a..stub_d)
    0x3DC2B100, 0xB90033FF, 0x3D800BE0, 0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9,
    0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09, 0x3C808100, 0xA900FEBF,
    0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF900E66A,
    0x14000008, 0x910003E1,
    # 0xfee694..0xfee81c (v5's pool_desc, pool_id)
    0xAA1403E0, 0x940001F1, 0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A52A, 0x910003F7,
    0x910022F5, 0xD0FFA181, 0x0F030480, 0x52800028, 0x910CB021, 0xAA1503E0, 0xA900FFFF,
    0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8, 0x9417AE64, 0xF0FF9CC8, 0x3DC21D00,
    0xB90033FF, 0x3D800BE0, 0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA,
    0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09, 0x3C808100, 0xA900FEBF, 0xF90002BF,
    0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008,
    0x910003E1, 0xAA1403E0, 0x940001C6, 0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A4FF,
    0x910003F7, 0x910022F5, 0x90FFA2E1, 0x0F030480, 0x52800028, 0x9118B821, 0xAA1503E0,
    0xA900FFFF, 0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8, 0x9417AE39, 0xD0FF9CC8,
    0x3DC3BD00, 0xB90033FF, 0x3D800BE0, 0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9,
    0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09, 0x3C808100, 0xA900FEBF,
    0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF900E66A,
    0x14000008, 0x910003E1, 0xAA1403E0, 0x9400019B, 0x394023E8, 0x36000068, 0xF9400FE0,
    0x9438A4D4, 0x910003F7, 0x910022F5, 0xF0FFA4E1, 0x0F030480, 0x52800028, 0x91266021,
    # 0xfee81c..0xfeea40 (v6's bop_entry, bop_num, bop_line)
    0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8, 0x9417AE0E,
    0x90FF9CE8, 0x3DC35500, 0xB90033FF, 0x3D800BE0, 0xA95CA668, 0xEB09011F, 0x54000222,
    0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0, 0xF9000D09, 0x3C808100,
    0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900,
    0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x94000170, 0x394023E8, 0x36000068,
    0xF9400FE0, 0x9438A4A9, 0x910003F7, 0x910022F5, 0x90FFA321, 0x0F030480, 0x52800028,
    0x9131D421, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF, 0xFD0013E0, 0xB90003E8,
    0x9417ADE3, 0xB0FF9CE8, 0x3DC2C100, 0x52A80008, 0xB90033E8, 0x3D800BE0, 0xA95CA668,
    0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9, 0x3DC002A0,
    0xF9000D09, 0x3C808100, 0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140, 0x9100E10A,
    0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0, 0x94000144,
    0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A47D, 0x910003F7, 0x910022F5, 0xD0FFA421,
    0x0F030480, 0x52800028, 0x9113CC21, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF, 0xA902FFFF,
    0xFD0013E0, 0xB90003E8, 0x9417ADB7, 0xF0FF9CC8, 0x3DC0C100, 0xB90033FF, 0x3D800BE0,
    0xA95CA668, 0xEB09011F, 0x54000222, 0xB94003E9, 0x910082EA, 0xB9000109, 0xF9400AA9,
    0x3DC002A0, 0xF9000D09, 0x3C808100, 0xA900FEBF, 0xF90002BF, 0xF9400949, 0x3DC00140,
    0x9100E10A, 0xF9001909, 0x3D800900, 0xF900E66A, 0x14000008, 0x910003E1, 0xAA1403E0,
    0x94000119, 0x394023E8, 0x36000068, 0xF9400FE0, 0x9438A452, 0x910003F7, 0x910022F5,
    0xB0FFA3A1, 0x0F030480, 0x52800028, 0x91380821, 0xAA1503E0, 0xA900FFFF, 0xF9000FFF,
    0xA902FFFF, 0xFD0013E0, 0xB90003E8, 0x9417AD8C)
CAVE_V1 = (                           # tools/asm/rr3_ai_bench.s, linked at 0xfee444
    0xA9BF7BFD, 0x910003FD, 0x97FFF39B, 0x52800009, 0x52818F08, 0x72A00028, 0xB8686A68,
    0x7100611F, 0x54000120, 0x52827408, 0x72A00028, 0xF8686A68, 0xB40000A8, 0xB9400108,
    0x5288DA4A, 0x6B0A011F, 0x1A9F17E9, 0x39000009, 0x2A0903E0, 0xA8C17BFD, 0xD65F03C0,
    0xA9AD7BFD, 0x910003FD, 0xA90107E0, 0x940ADCD3, 0xAA0003E3, 0xF9400BE4, 0x910083E0,
    0xD2802001, 0x10000222, 0x9438ACDD, 0x910083E0, 0xF9400FE1, 0x9438A606, 0xB5000080,
    0x500001C0, 0xF9400FE1, 0x9438A602, 0xA8D37BFD, 0xD65F03C0, 0xD0007D88, 0x3954C108,
    0x35000068, 0xAA1F03F7, 0x17EC9CBC, 0x17EC9CEE, 0x69617325, 0x6E65625F, 0x255F6863,
    0x642F0073, 0x6E2F7665, 0x006C6C75)
BENCH_START = (                       # v2: tools/asm/rr3_ai_bench.s bench_start, at 0xfee514
    0xA9BF7BFD, 0x910003FD, 0x52800028, 0xB901BA68, 0xAA1303E0, 0x52800081, 0x97FCA06C,
    0xAA1303E0, 0x52800021, 0xAA1F03E2, 0x940BFB42, 0xAA1303E0, 0x97FCB1B2, 0xA8C17BFD,
    0xD65F03C0)
CAVE_V2 = CAVE_V1 + BENCH_START
V3_SETUP_ANSWER = 18                  # v3's bench_setup: word 18 mov w0, w9 -> mov w0, wzr
V3_STUBS = (                          # v3: tools/asm/rr3_ai_bench.s stub_stock, bench_lap, at 0xfee514
    0x54000081, 0xD0007D88, 0x3954C108, 0x34000048, 0x17EC6D7D, 0x17EC6DA4,
    0xD0007D80, 0x3954C000, 0x35000060, 0xF9400260, 0xD65F03C0, 0xA9B67BFD, 0x910003FD,
    0xA9015FF5, 0xF90013F8, 0xAA0803E0, 0xF9400109, 0xF9401129, 0xD63F0120, 0x2A0003F7,
    0x12800018, 0xF0007BE8, 0xF942ED08, 0xF9400108, 0xB98CD909, 0x37F80149, 0xF945750A,
    0xF945790B, 0xD280030C, 0x9B0C292A, 0xEB0B015F, 0x54000082, 0xF940014A, 0xB400004A,
    0xB9404158, 0x9100C3E0, 0xD2800E01, 0x10000382, 0x2A1803E3, 0x2A1403E4, 0x110006C5,
    0x2A1703E6, 0x9438AC9D, 0x71000015, 0x5400020D, 0x7101BEBF, 0x52800DE9, 0x1A89B2B5,
    0x100002A0, 0x300002E1, 0x97FFFFAF, 0xB4000120, 0xAA0003F8, 0xAA0003E3, 0x9100C3E0,
    0xD2800021, 0x2A1503E2, 0x9438A5E2, 0xAA1803E0, 0x9438A5BC, 0xA9415FF5, 0xF94013F8,
    0xA8CA7BFD, 0xF9400260, 0xD65F03C0,
    0x202C6425, 0x202C6425, 0x202C6425, 0x000A6425,   # "%d, %d, %d, %d\n"
    0x7470616C, 0x73656D69, 0x7673632E, 0x00006100)   # "laptimes.csv", "a"
CAVE_V3 = (CAVE_V1[:V3_SETUP_ANSWER] + (0x2A1F03E0,) + CAVE_V1[V3_SETUP_ANSWER + 1:]
           + V3_STUBS)
V4_STUBS = (                          # v4: tools/asm/rr3_ai_bench.s stub_a..stub_d, at 0xfee638
    0xD0007D90, 0x3954C210, 0x35000050, 0x17EF81A3, 0x17EF7D3B,              # stub_a
    0xD0007D90, 0x3954C210, 0x35000050, 0x1415B7D2, 0x1415B7B9,              # stub_b
    0x360000A0, 0xD0007D90, 0x3954C210, 0x35000050, 0x1400F86D, 0x1400F9DD,  # stub_c
    0xD0007D90, 0x3954C210, 0x35000070, 0xD10103FF, 0x17FCB773, 0x2A1F03E0,  # stub_d
    0xD65F03C0)
CAVE_V4 = CAVE_V3 + V4_STUBS
V5_LAP = (                            # v5: bench_lap's car id from the car itself, at 0xfee574
    0xF96A8508, 0xB4000148, 0x52815409, 0x9BA92288, 0xF9413D08, 0xB40000C8, 0xF9400108,
    0xB4000088, 0xF9649D08, 0xB4000048, 0xB9400118)
V5_POOL = (                           # v5: tools/asm/rr3_ai_bench.s pool_desc, pool_id, at 0xfee694
    0xD0007D90, 0x3954C210, 0x34000970, 0x7100067F, 0x5400092B, 0xD10DC3FF, 0xA9007BFD,
    0x910003FD, 0xA90123E0, 0xA90257E9, 0xA90363F7, 0xA9046BF9, 0xA90573FB, 0x10000A40,
    0x30000A61, 0x97FFFF72, 0xB40006C0, 0xAA0003F5, 0xF0007BF7, 0xF9433EF7, 0xF94002F7,
    0x2A1F03F8, 0x2A1F03F9, 0x2A1F03FA, 0x2A1F03FB, 0x9101C3E0, 0xD2800021, 0xD2802002,
    0xAA1503E3, 0x9438A5E6, 0xB4000380, 0xF90037E0, 0xAA1F03FC, 0xF94037E9, 0xEB09039F,
    0x54FFFEC2, 0x9101C3E9, 0x387C6929, 0x9100079C, 0x360800BA, 0x7100293F, 0x54FFFF01,
    0x2A1F03FA, 0x17FFFFF6, 0x5100C12A, 0x7100255F, 0x540000A8, 0x5280014B, 0x1B0B2B39,
    0x3200035A, 0x17FFFFEF, 0x1200034A, 0x71008D3F, 0x1A9F17FA, 0x531F7B5A, 0x34FFFD4A,
    0x94000017, 0x17FFFFE8, 0x3600005A, 0x94000014, 0xAA1503E0, 0x9438A55A, 0x3400011B,
    0x51000669, 0x1ADB092A, 0x1B1BA549, 0x9105C3EA, 0xF8695956, 0x1E2703E8, 0x1E3E100C,
    0xA94123E0, 0xA94257E9, 0xA94363F7, 0xA9446BF9, 0xA94573FB, 0xA9407BFD, 0x910DC3FF,
    0xAA1603E1, 0xD65F03C0,                                                   # pool_desc
    0x7101031F, 0x540001A2, 0x11000718, 0xA9BF7BFD, 0x910003FD, 0xAA1703E0, 0x2A1903E1,
    0x2A1F03E2, 0x97F1B75A, 0xA8C17BFD, 0xB4000080, 0x9105C3E9, 0xF83B5920, 0x1100077B,
    0x2A1F03F9, 0xD65F03C0,                                                   # pool_id
    0x6C6F6F70, 0x7478742E, 0x00007200)                                       # "pool.txt", "r"
_i = (V5_LAP_ID - CAVE) // 4
CAVE_V5 = CAVE_V4[:_i] + V5_LAP + CAVE_V4[_i + len(V5_LAP):] + V5_POOL
V6_BOP = (                            # v6: tools/asm/rr3_ai_bench.s bop_entry, bop_num, bop_line, at 0xfee81c
    0xD0007D90, 0x3954C210, 0x34000BD0, 0xD10683FF, 0xA9007BFD, 0x910003FD, 0xA90107E0,
    0xA90253F3, 0xA9035BF5, 0xA90463F7, 0xA9056BF9, 0xA90673FB, 0xF9400033, 0xB4000973,
    0xF9425669, 0xB4000929, 0xB9400134, 0x10000EC0, 0x30FFFDA1, 0x97FFFF0C, 0xB4000880,
    0xAA0003F5, 0x2A1F03F6, 0x2A1F03F7, 0x2A1F03F8, 0x2A1F03F9, 0x2A1F03FB, 0xA9077FFF,
    0x910203E0, 0xD2800021, 0xD2802002, 0xAA1503E3, 0x9438A581, 0xB4000540, 0xF900CFE0,
    0xAA1F03FC, 0xF940CFE9, 0xEB09039F, 0x54FFFEC2, 0x910203E9, 0x387C6929, 0x9100079C,
    0x360800D8, 0x7100293F, 0x54FFFF01, 0x94000050, 0x2A1F03F8, 0x17FFFFF5, 0x5100C12A,
    0x7100255F, 0x540000E8, 0x5280014B, 0x1B0B2AF7, 0x721D031F, 0x1A990739, 0x32000318,
    0x17FFFFEC, 0x7100B93F, 0x54000081, 0x321D0318, 0x32000318, 0x17FFFFE7, 0x36000058,
    0x94000023, 0x2A1F03F8, 0x7100B53F, 0x54000041, 0x52800098, 0x71008D3F, 0x54000041,
    0x52800058, 0x7100293F, 0x54FFFB81, 0x94000034, 0x17FFFFDA, 0x36000058, 0x94000016,
    0x94000030, 0xAA1503E0, 0x9438A4E6, 0x3400011B, 0x52800089, 0xB90183E9, 0xAA1303E0,
    0x910603E1, 0xF9400268, 0xF9403908, 0xD63F0100, 0xA94107E0, 0xA94253F3, 0xA9435BF5,
    0xA94463F7, 0xA9456BF9, 0xA94673FB, 0xA9407BFD, 0x910683FF, 0xA9BE7BFD, 0x17F0E5F4,  # bop_entry
    0x35000076, 0x2A1703FA, 0x14000015, 0x710012DF, 0x54000268, 0x1E2202E0, 0x1E2E1001,
    0x1E249002, 0x2A1903EA, 0x3400008A, 0x1E220821, 0x5100054A, 0x17FFFFFD, 0x1E211800,
    0x36100058, 0x1E214000, 0x52A8490A, 0x1E270141, 0x1E215800, 0x1E214021, 0x1E214800,
    0x9101B3EA, 0xBC365940, 0x110006D6, 0x2A1F03F7, 0x2A1F03F9, 0xD65F03C0,               # bop_num
    0x340000F6, 0x6B14035F, 0x540000A1, 0x3DC01FE0, 0x910613EA, 0x3D800140, 0x5280003B,
    0xA9077FFF, 0x2A1F03F6, 0xD65F03C0,                                                   # bop_line
    0x2E706F62, 0x00747874)                                                               # "bop.txt"
CAVE_V6 = CAVE_V5 + V6_BOP
assert CAVE + 4 * len(CAVE_V1) == START == STOCK
assert CAVE + 4 * len(CAVE_V2) == 0xFEE550
assert CAVE + 4 * len(CAVE_V3) == STUB_A
assert CAVE + 4 * len(CAVE_V4) == POOL
assert CAVE + 4 * len(CAVE_V5) == BOP
assert CAVE + 4 * len(CAVE_V6) == CAVE_END == CAVE + 4 * len(CAVE_DEVELIFIED)


def image(version):
    """[(address, word)] for develified (0) or a version. The cave words
    a version doesn't use stay develified (v1: 0xfee514..0xfee81c,
    v2: 0xfee550.., v3: 0xfee638.., v4: 0xfee694.., v5: 0xfee81c..0xfeea40)."""
    cave = (CAVE_DEVELIFIED, CAVE_V1, CAVE_V2, CAVE_V3, CAVE_V4, CAVE_V5, CAVE_V6)[version]
    cave = cave + CAVE_DEVELIFIED[len(cave):]
    return ([(a, words[version]) for a, *words in SITES]
            + [(CAVE + 4 * i, w) for i, w in enumerate(cave)])


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def version_of(d):
    """0 develified, 1..6 a version, None unrecognised."""
    for v in (0,) + VERSIONS:
        if all(struct.unpack_from("<I", d, a)[0] == w for a, w in image(v)):
            return v
    return None


def write(d, version):
    for a, w in image(version):
        struct.pack_into("<I", d, a, w)


def state(d):
    return {0: "develified (EA's AI benchmark mode never runs)",
            1: "patched v1 (TEST BUILD ONLY: every Debug Race Selector race is an AI bench race, "
               "stock cars, no contact, lap times to files/doc/ai_bench_laptimes.csv; "
               "the race never starts, b64-alpha)",
            2: "patched v2 (TEST BUILD ONLY: every Debug Race Selector race is an AI bench race, "
               "stock cars, no contact, lap times to files/doc/ai_bench_laptimes.csv; "
               "the race starts on the mode's first frame, no countdown; crashed when the race loaded)",
            3: "patched v3 (TEST BUILD ONLY: every Debug Race Selector race is the game's own race "
               "with stock cars and no contact; each lap to files/doc/ai_bench_laptimes.csv as "
               "car id, car index, lap, lap ms)",
            4: "patched v4 (TEST BUILD ONLY: every Debug Race Selector race is the game's own race "
               "with stock cars and no contact; the AI ignores other cars and nobody drafts; each lap "
               "to files/doc/ai_bench_laptimes.csv as car id, car index, lap, lap ms)",
            5: "patched v5 (TEST BUILD ONLY: every Debug Race Selector race is the game's own race "
               "with stock cars and no contact; the AI ignores other cars and nobody drafts; AI cars "
               "from files/doc/ai_bench_pool.txt (none: copies of the player's car); each lap "
               "to files/doc/ai_bench_laptimes.csv as each car's own id, car index, lap, lap ms)",
            6: "patched v6 (TEST BUILD ONLY: every Debug Race Selector race is the game's own race "
               "with stock cars and no contact; the AI ignores other cars and nobody drafts; AI cars "
               "from files/doc/ai_bench_pool.txt (none: copies of the player's car); per-car BoP from "
               "files/doc/ai_bench_bop.txt (none: no BoP); each lap to files/doc/ai_bench_laptimes.csv "
               "as each car's own id, car index, lap, lap ms)"}.get(version_of(d))


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version_of(d)
    return None if v is None else "" if v == 0 else f"ai-bench@v{v}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                   help=f"version to write (default {VERSION}; older ones for testing)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        sys.exit("unexpected bytes at the sites (" + ", ".join(hex(s[0]) for s in SITES)
                 + ") or the cave (0xfee444..0xfeea40): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(state(d))
        return
    write(d, 0 if a.restore else a.version)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
