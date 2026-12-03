# OMP class position (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../omp-class-position.md](../omp-class-position.md). Research:
[analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Live race position per class" (#795; PRs #799, #803, #806, #829).
Issue #831. Tool `tools/rr3_omp_classpos.py` v1, code
`tools/asm/rr3_omp_classpos.s`, check `tools/tests/rr3_omp_classpos_test.py`.
develified lib only (one APK for every GPU). Static reading plus an
emulator run; nothing tested in game.

## 1. What the game does

The race's rule set `R` (`mode+0x178`) ranks every car each update in
**0x10177e4**:

- it sorts the cars into `order[rank] = car index` (int32, on its stack at
  `x29-0xbc`);
- it writes each car's rank to `R+0x28[car]`;
- for a local player whose rank changed and who has a HUD, it calls
  **0xf6fef8** `StandardHud::SetPosition(hud, car, rank+1, cars)` at
  **0x1017b30**.

The setter writes the number and its ordinal suffix to the HUD
(`hud+0x1740`, `hud+0x1868`), plays the change animation if the number
differs from `hud+0x17a8`, and sets the same number on the HUD's per-car
item for that car (map at `hud+0xd48`, item at node `+0x28`, setter
0xf5f748). That item is a **`HudOpponent`** (vtable 0x1e9f6d8, RTTI name
0x4f484b), the label over a car. Only 0xf6fef8 and HunterMode's setter
(0xf6d518) set its position, both for the local player's own car, so it
always shows the same number as the HUD (#831 Q4). The car count `n` is
not used: the HUD shows "3rd", never "3/8".

Registers at 0x1017b30:

| Register | Holds |
|---|---|
| x0 | HUD |
| x1 | car object (`[game+0x5508] + car*0xaa0`) |
| w2 | rank + 1 |
| w3 | car count `[R+0x18]` |
| x19 | R |
| x20 | rank (0-based) |
| x21 | `order` (`order[k]`, k < rank, are the cars ahead) |
| x22..x28 | the ranking's own (x23 = 0xaa0, x28 = GOT slot of `game`) |

## 2. Changed bytes (v1)

| Address | Develified | v1 |
|---|---|---|
| 0x1017b30 | `0x97FD60F2` `bl 0xf6fef8` | `0x97FF5667` `bl 0xfed4cc` |
| 0xfed4cc..0xfed5d0 | 65 words of the dead benchmark filler | `classpos` (below) |

The cave is the free end of the dead benchmark table filler
0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`, requires nothing), right
after #783's update-link (0xfed480..0xfed4cc). `rr3_patch_sites.py find`
showed both ranges free; `check`: no overlaps.

## 3. `classpos` (0xfed4cc)

1. **Gate** (x9, x10 only; nothing else touched):
   `game = [[GOT 0x1f6d5d8]]`; `[game+0x10c78] == 0x18` (OMP; the value the
   ranking itself tests at 0x10178e0, and the gate `rr3_omp_contact.py`
   uses); `oc = [game+0x54c0]` not NULL; `mp = [oc+0x188]` not NULL
   (NULL outside multiplayer). Otherwise `b 0xf6fef8` with every register
   as the ranking left it.
2. **Frame** of 0xf0 bytes: x29/x30, x0/x1 (HUD, car), x3 (count), x22..x24
   (the ranking's, used here as mp, slot pointer, slot counter), and
   `cls[43]` (u32) at `sp+0x40`, zeroed.
3. **Class per car.** For each roster slot s = 0..42,
   `slot = mp + 0x158 + s*0x308`:
   - skip it if `byte [slot+0x1c4] == 0` (empty; the test in 0x12eccd4);
   - `ci = 0x12e7e4c(mp, slot)`: the car index from the map at
     `mp+0x83b0` (keyed by the player's address), -1 if not mapped;
   - if `ci < [R+0x18]` and `ci < 43` (unsigned, so -1 fails), then
     `cls[ci] = u32 [slot + CLASS_FIELD]`.
4. **Count.** `c = cls[order[rank]]` (0 if the index is ≥ 43);
   `pos = 1 + #{k < rank : cls[order[k]] == c}`.
5. **Back:** x0, x1, x3, x22..x24, x29, x30 restored, `w2 = pos`,
   `b 0xf6fef8`. x30 is still 0x1017b34, so the setter returns into the
   ranking's loop.

A car with no slot (no map entry) is class 0. With every class 0, `pos`
is `rank + 1`: the develified value. 0x12e7e4c is a normal function
(it saves what it uses above x18), so x19..x21 survive it.

```
fed4cc  adrp x9, 0x1f6d000          fed550  cmp  w0, #43
fed4d0  ldr  x9, [x9, #0x5d8]       fed554  b.hs fed564
fed4d4  ldr  x9, [x9]               fed558  ldr  w9, [x23, #CLASS_FIELD]
fed4d8  mov  w10, #0xc78            fed55c  add  x10, sp, #0x40
fed4dc  movk w10, #1, lsl #16       fed560  str  w9, [x10, w0, uxtw #2]
fed4e0  ldr  w10, [x9, x10]         fed564  add  x23, x23, #0x308
fed4e4  cmp  w10, #0x18             fed568  subs w24, w24, #1
fed4e8  b.ne fed5cc                 fed56c  b.ne fed530
fed4ec  ldr  x10, [x9, #0x54c0]     fed570  add  x10, sp, #0x40
fed4f0  cbz  x10, fed5cc            fed574  ldr  w8, [x21, x20, lsl #2]
fed4f4  ldr  x10, [x10, #0x188]     fed578  mov  w12, wzr
fed4f8  cbz  x10, fed5cc            fed57c  cmp  w8, #43
fed4fc  stp  x29, x30, [sp, #-0xf0]! fed580 b.hs fed588
fed500  mov  x29, sp                fed584  ldr  w12, [x10, w8, uxtw #2]
fed504  stp  x0, x1, [sp, #0x10]    fed588  mov  w2, #1
fed508  stp  x3, x22, [sp, #0x20]   fed58c  mov  x11, xzr
fed50c  stp  x23, x24, [sp, #0x30]  fed590  cmp  x11, x20
fed510  mov  x22, x10               fed594  b.hs fed5bc
fed514  add  x9, sp, #0x40          fed598  ldr  w8, [x21, x11, lsl #2]
fed518  mov  w10, #22               fed59c  add  x11, x11, #1
fed51c  str  xzr, [x9], #8          fed5a0  mov  w9, wzr
fed520  subs w10, w10, #1           fed5a4  cmp  w8, #43
fed524  b.ne fed51c                 fed5a8  b.hs fed5b0
fed528  add  x23, x22, #0x158       fed5ac  ldr  w9, [x10, w8, uxtw #2]
fed52c  mov  w24, #43               fed5b0  cmp  w9, w12
fed530  ldrb w8, [x23, #0x1c4]      fed5b4  cinc w2, w2, eq
fed534  cbz  w8, fed564             fed5b8  b    fed590
fed538  mov  x0, x22                fed5bc  ldp  x0, x1, [sp, #0x10]
fed53c  mov  x1, x23                fed5c0  ldp  x3, x22, [sp, #0x20]
fed540  bl   0x12e7e4c              fed5c4  ldp  x23, x24, [sp, #0x30]
fed544  ldr  w8, [x19, #0x18]       fed5c8  ldp  x29, x30, [sp], #0xf0
fed548  cmp  w0, w8                 fed5cc  b    0xf6fef8
fed54c  b.hs fed564
```

## 4. `CLASS_FIELD` (#831 Q1): bit 11, final

The only word that depends on it is 0xfed558, `ldr w9, [x23, #CLASS_FIELD]`
(`0xB942E6E9` for 0x2e4, `0xB942E2E9` for 0x2e0). The tool computes it
from its `CLASS_FIELD` constant; the asm takes it with
`llvm-mc --defsym=CLASS_FIELD=…`. Both candidates pass the emulator check.

| Field | Msg 6 flag | Phone's writer | Readers |
|---|---|---|---|
| `+0x2e4` | bit 11 | 0xbad8e4 | none (whole-lib slot-pointer check, #795) |
| `+0x2e0` | bit 10 | 0xbad8c8 | the race loading screen, element 20008, `"%d"` (0xf14318) |

**Final: `+0x2e4`, bit 11** (Tom, 2026-11-23). Tested in game on b58
alpha with MP v0.35, which sends the class in bit 11, after bit 9's unique
id in the per-slot u32s (2026-11-16, #831). Bit 10 (`+0x2e0`) is not
used.

## 5. How it was checked

`tools/tests/rr3_omp_classpos_test.py` runs the ranking's own block
0x1017b18..0x1017b30 and the cave in unicorn on made-up game, rule set,
order and roster memory, up to the setter. The lookup 0x12e7e4c is
answered from a table and scrambles x1..x18. Cases: develified, career
mode, no OnlineComm, no mp, every class 0, two classes at every rank,
empty / unmapped / out-of-range slots, a car with no slot, the class in
the other field only, a full 43-slot roster. Each run checks the HUD,
car, count, position, return address, sp and x19..x29.

## 6. Untested assumptions

- The rank-change call is the only place the local HUD position is set in
  OMP (#795).
- A same-class car passing the player always changes the player's overall
  rank, so the hook (which runs only on overall rank changes) misses no
  class-position change.
- Every opponent's slot is in the `mp+0x83b0` map before the first ranking
  with a HUD update (static reading of 0xb0a584).
- The phone stores the class field from message 6 and nothing else reads
  it (bit 11; for bit 10, only the loading screen).
