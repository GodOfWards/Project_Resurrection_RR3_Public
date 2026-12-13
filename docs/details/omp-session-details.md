# OMP session rooms: Practice and Qualy runs (details)

Summary: [../omp-session.md](../omp-session.md). Issue #1524 (decisions
8, 9, 12, 14–16, 20, 21; S10 step 1). Research:
[`analysis/race-sessions.md`](../../analysis/race-sessions.md) §7 (check
5, forfeit walk, the marker), §8 (cut mark, best skip, mark reset), §9
(payout). Tool: `tools/rr3_omp_session.py` v1 (`omp-session@v1`), code
`tools/asm/rr3_omp_session.s`, check `tools/tests/rr3_omp_session_test.py`.
Needs `tools/rr3_omp_contact.py` v3 (`REQUIRES`). **Untested in game.**

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Develified `libRealRacing3.so` (RR3 14.0.1, arm64, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Addresses are file offsets (= VMA in
`.text`).

## The switch

- **Session run** = bit 2 of the StartMatch 10626 reply's field 6
  (reply record `R+0x2c`, copied to `omp+0x41c` by 0xf7af54; `omp =
  [[GOT 0x1f6dac0]]`). It lasts until the next StartMatch reply. CC sets
  it in a session's Practice and Qualy runs only, never in the Race
  (#1524 S6).
- Bit 0 = contact (`omp-contact@v3` tests bit 0 only; v2 tested the whole
  word, so bit 2 would have turned contact on: the tool refuses a library
  without v3). Bit 1 = slipstream (`omp-slipstream@v1`).
- **OMP:** game mode `[[GOT 0x1f6d5d8]]+0x10c78` = 0x18. The forfeit and
  best-skip caves check it (that code also runs outside OMP, or the field
  may be left over from an earlier OMP race). The other three hooks are in
  code that only runs for OMP: the StartMatch reply callback, the OMP
  penalty update (the penalty object exists only in the OMP mode) and the
  payout's branch after the game's own `cmp w8, #0x18` at 0xf2b5e4.
- Without bit 2 every cave runs the replaced instruction and goes back:
  the develified behaviour.

## Changed bytes (v1)

| Address | Develified | v1 | Effect |
|---|---|---|---|
| 0xf7add0 | `0b 02 00 54` b.lt 0xf7ae10 | `3c 34 e8 17` b 0x987ec0 | StartMatch check 5 → `cave_check5` |
| 0x10046dc | `3f 03 08 6b` cmp w25, w8 | `fe 0d e6 17` b 0x987ed4 | forfeit walk → `cave_forfeit` |
| 0x1002e1c | `89 06 40 39` ldrb w9, [x20, #0x1] | `41 14 e6 17` b 0x987f20 | penalty update → `cave_mark` |
| 0x102dc70 | `68 66 40 b9` ldr w8, [x19, #0x64] | `b9 68 e5 17` b 0x987f54 | lap end best compare → `cave_void` |
| 0x10041bc | `1f 00 00 79` strh wzr, [x0] | `1f 00 00 b9` str wzr, [x0] | penalty ctor clears `+0x0..+0x3` (the mark) |
| 0xf2b5f0 | `16 82 00 d0` adrp x22, 0x1f6d000 | `79 72 e9 17` b 0x987fd4 | race-end payout → `cave_pay` |
| 0x987ec0..0x988000 | zero padding | 80 words | the caves below |

0x10046e0 (`b.ne 0x10046f4`) keeps its develified bytes and no longer
runs: `cave_forfeit` ends with the same compare and branches.

## Cave (0x987ec0..0x988000)

The zero padding between the end of `.eh_frame` and `.text`, inside the
first R+X load segment (`tables/lib-code-caves.csv` 0x9876c4..0x988000,
requires nothing). v1 uses all of its free part (320 bytes).

Cave bytes (little-endian words):

```
0x987ec0  8a000054 691e44b9 49001037 d1cb1714 c1cb1714 29af00d0 29ed42f9 290140f9
0x987ee0  0a8f8152 2a00a072 2a696ab8 5f610071 01010054 29af00d0 296145f9 290140f9
0x987f00  890000b4 291d44b9 49001036 08f21914 3f03086b 40000054 f7f11914 f2f11914
0x987f20  2aaf00d0 4a6145f9 4a0140f9 0a0100b4 4b1d44b9 cb001036 89064039 48000035
0x987f40  69000035 2b008052 8b0a0039 89064039 b4eb1914 28af00d0 08ed42f9 080140f9
0x987f60  098f8152 2900a072 096969b8 3f610071 e1020054 2aaf00d0 4a6145f9 4a0140f9
0x987f80  6a0200b4 4a1d44b9 2a021036 09b18152 2900a072 086969f8 a80100b4 09b141f9
0x987fa0  690100b4 2a094039 2a010034 0b0141f9 7f0113eb c1000054 5f050071 ea179f1a
0x987fc0  4a791f53 2a090039 2f971a14 686640b9 29971a14 36af00d0 c86245f9 080140f9
0x987fe0  e80000b4 081d44b9 a8001036 f7031f2a f9031f2a 6a3e40b9 a08d1614 7e8d1614
```

### `cave_check5` (0x987ec0, 5 words; §7.1)

From StartMatch check 5 in the reply callback 0xf7acd4: `w8` = players
other than this phone, compared with 1 at 0xf7adcc (flags still set).
x19 = omp; w9 is dead.

```
b.ge ok                          ; another player: as develified
ldr  w9, [x19, #0x41c]
tbnz w9, #2, ok                  ; session run: one phone is enough
b    0xf7ae10                    ; state 7, "match creation failed"
ok: b 0xf7add4
```

### `cave_forfeit` (0x987ed4, 19 words; §7.2)

From the OMP race frame 0x10045b8: w25 = other slots finished (laps
short) or gone, w8 = other slots. x9 and x10 are dead.

```
game mode != 0x18                 -> develified
omp == 0 or field 6 bit 2 clear   -> develified
b 0x100472c                       ; w23 = 0x0fffffff: no forfeit end,
                                  ; no 30 s finish timer; idle (w22) kept
develified: cmp w25, w8 ; b.eq 0x10046e4 (forfeit end) ; b 0x10046f4
```

### `cave_mark` (0x987f20, 13 words; §8.3)

From the OMP penalty update 0x1002710 in mode 2 (`corner_cutting_penalty`
2), where every reason passes before the "no penalty" exits. x20 = the
penalty object, w8 = 1 for a corner cut, `[x20+1]` = collision (damage).
x10, x11 are dead.

```
omp == 0 or field 6 bit 2 clear   -> replaced instruction
ldrb w9, [x20, #1]
cut (w8)                          -> mark
collision only (w9)               -> no mark (decision 15)
neither (off-track)               -> mark
mark: strb #1, [x20, #2]
ldrb w9, [x20, #1] ; b 0x1002e20  ; the replaced instruction
```

### `cave_void` (0x987f54, 32 words; §8.5)

From the lap end 0x102dc10 of `RuleSet_StandardRaceTiming` (every game
mode), before the best compare. x19 = the car's timer, w25 = the lap.
x8..x11 are free.

```
game mode != 0x18, omp == 0, bit 2 clear     -> develified
mode = [game+0x10d88]; == 0                  -> develified
pen = [mode+0x360]; == 0                     -> develified
m = [pen+2]; == 0 (clean lap)                -> develified
[mode+0x200] != x19 (not car 0, the local car's timer) -> develified
[pen+2] = (m == 1) ? 2 : 0      ; 1: this lap; 2: the lap after it
b 0x102dc84                     ; push the lap to the vector, not the best
develified: ldr w8, [x19, #0x64] ; b 0x102dc74
```

The lap still counts (`+0x40`), is the last lap (`+0x60`) and is in the
lap vector; `+0x64` (best) keeps the previous best, so msg 54 and 14 never
send a voided lap.

### Mark reset (0x10041bc, no cave; §8.4)

The penalty object (0x50 bytes, new every race, 0x1001490) never writes
`+0x2..+0x3`; the ctor's `strh wzr, [x0]` becomes `str wzr, [x0]`, so
each race starts with mark 0. The object comes from `new` (8-aligned).

### `cave_pay` (0x987fd4, 11 words; §9)

From the race-end payout 0xf2b508, OMP branch (game mode 0x18 checked at
0xf2b5e4, position ≥ 0 at 0xf2b5ec).

```
adrp x22, 0x1f6d000                ; the replaced instruction
omp == 0 or field 6 bit 2 clear   -> b 0xf2b5f4 (develified)
w23 = 0 (R$), w25 = 0 (fame)
ldr w10, [x19, #0x3c]             ; as 0xf2b660
b 0xf2b678                         ; past both reward calls
```

Every amount after 0xf2b678 (boosts 0xcaf210 / 0xcaf2b0, the record call
0xf2aef0, the credit 0x1093260, the two percentage bonuses) is computed
from w23 and w25, so all are 0.

## Checked (emulator, `tools/tests/rr3_omp_session_test.py`)

Develified vs v1, field 6 = 0..7 throughout:

- `patch` refuses develified and `omp-contact@v2` libraries; on v3 it
  changes only the 6 sites and the cave; the cave words match the
  assembly source; gzip out; unexpected bytes refused; `--restore` gives
  the v3 library back byte for byte.
- Check 5, 24 cases: alone, v1 goes on only with bit 2.
- Forfeit walk, 128 cases (counts × OMP or not × omp set or NULL × field
  6): v1 goes to 0x100472c only in OMP with bit 2.
- Penalty mark, 192 cases: mark 1 with bit 2 and a cut or an off-track,
  never for a collision alone; w8 / w9 as develified.
- Best compare, 576 cases (faster, slower, no best × mark 0..2 × OMP or
  not × omp × field 6 × local or other car), plus mode object or penalty
  object NULL, plus a 3-lap sequence (penalised lap, next lap, clean lap:
  only the third becomes the best).
- Mark reset: v1 clears 4 bytes, develified 2.
- Payout: v1 reaches 0xf2b678 with R$ and fame 0 only with bit 2; else the
  R$ call 0xf2b600 as develified.
- With `omp-contact@v3`: field 6 = 4 leaves the collision mode at 6
  (ghosts), 5 gives 0 (contact).

## Not known / untested

- In game: nothing tested.
- Other checks in a one-car OMP race after the start (only 0x10045b8 was
  read; analysis §7, "Not traced").
- Whether the results screen shows the zero amounts (0xf2aef0's recording
  calls not traced).
- `[mode+0x200]` being car 0's (the local) timer and car 0 being the
  local car come from §8.5's reading, not from a run.
- The game's cut detection has holes (as in Time Trial, #1290); a cut it
  doesn't detect is not voided.
