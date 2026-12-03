# OMP slipstream switched on by the server (details)

Summary: [../omp-slipstream.md](../omp-slipstream.md). Issue #1254.
Research: [`analysis/omp-nascar-mode.md`](../../analysis/omp-nascar-mode.md)
§1. Tool: `tools/rr3_omp_slipstream.py` v1 (`omp-slipstream@v1`), code
`tools/asm/rr3_omp_slipstream.s`, check
`tools/tests/rr3_omp_slipstream_test.py`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## 1. Where the game decides

- Every game mode has a virtual "is slipstream on?" (vtable slot `+0x68`).
  `GameModeHelper` (`0xf1c450`) calls it every frame for the car physics
  (`0x15936b4`) and the slipstream code (`0xc4e188` .. `0xc4edf4`,
  `0xf61108`, `0x13456dc`).
- `P2PMultiplayerMode`'s (and its LAN variants') answer is `0x1005e84`:

  ```
  1005e84  adrp x8, 0x1f6d000
  1005e88  ldr  x8, [x8, #0xac0]     ; GOT: &omp
  1005e8c  ldr  x8, [x8]             ; omp
  1005e90  ldrb w0, [x8, #0x3df]     ; onlinemp.dat enable_slipstreaming
  1005e94  ret
  ```

- `omp+0x41c` is the StartMatch 10626 reply's field 6, written per match
  (`analysis/omp-contact.md`); `omp-contact@v2` reads it as contact when
  not 0.

## 2. Changed bytes (v1)

| Address | Develified | v1 | Effect |
|---|---|---|---|
| `0x1005e90` | `394f7d00` `ldrb w0,[x8,#0x3df]` | `17ffa168` `b 0xfee430` | to the cave |
| `0xfee430` | `fd0013e8` | `394f7d09` `ldrb w9,[x8,#0x3df]` | enable_slipstreaming |
| `0xfee434` | `b90003e8` | `b9441d00` `ldr w0,[x8,#0x41c]` | field 6 |
| `0xfee438` | `9417af0d` | `53010400` `ubfx w0,w0,#1,#1` | bit 1 |
| `0xfee43c` | `fd0013e8` | `2a090000` `orr w0,w0,w9` | either one |
| `0xfee440` | `a95ca668` | `d65f03c0` `ret` | back to the caller |

The cave is the start of the free part of the dead benchmark filler
`0xfedf4c..0xfeeb98` (`tables/lib-code-caves.csv`, requires nothing).
`w9` is scratch: the caller gets only `w0`. `0x1005e94` (`ret`) stays
and is no longer reached.

## 3. Checked (emulator)

For every mix of `enable_slipstreaming` 0/1 and field 6 0, 1, 2, 3, 0xff:
develified answers `enable_slipstreaming`; v1 answers it OR bit 1 of
field 6, and both return to the caller. Only `0x1005e90` and the cave
change; `--restore` gives the develified library back byte for byte.

## 4. Not tested

- In game: slipstream felt in a match the server marks (3), none in one
  it doesn't (1). Two phones with the patch, a NASCAR room (#259).
- Which numbers OMP uses (`0xc4dd24` picks `TWEAKABLE_CAR_SLIPSTREAMING_*`
  for mode type 24, OMP, at `game+0x10c78`): the debug render
  `TWEAKABLE_NASCAR_SLIPSTREAMING_DEBUG_RENDER_EFFECT_VALUES` would show
  the effect.
