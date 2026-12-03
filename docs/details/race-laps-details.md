# Race Selector up to 99 laps: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../race-laps.md](../race-laps.md). Issue #116. Research:
[`analysis/lap-limit.md`](../../analysis/lap-limit.md),
[time-of-day-and-lap-limit-details.md](time-of-day-and-lap-limit-details.md)
section 2. Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`.
Encodings checked with capstone. Emulator check:
`tools/tests/rr3_race_laps_test.py` (unicorn). Not tested in game.

## 1. The two limits

**Slider range.** Debug Race Selector screen setup, after looking up the
lap slider (widget 20040) and casting it to the slider class:

    d98970  mov  w1, #0x1
    d98974  mov  w2, #0xa             ; max 10
    d98978  str  x0, [x19, #0x348]    ; screen+0x348 = slider
    d9897c  bl   0x107e538            ; SetRange(slider, 1, 10)

The slider's value goes to `screen+0x298`, then event 18130 `+0x20`, then
`SetRaceLapCount` at race setup.

**Race clamp.** `SetRaceLapCount(game, n)` at `0x10b2d18`:

    10b2d24  cmp   w1, #0x1
    10b2d28  csinc w3, w1, wzr, gt     ; n = max(n, 1)
    10b2d2c  cmp   w3, #0x15           ; n >= 21 ?
    10b2d30  mov   x19, x0
    10b2d34  b.lt  0x10b2d58
    10b2d38..10b2d48                   ; log args: w0 = 2, x1, x2 strings
    10b2d4c  mov   w4, #0x14           ; log: "Limiting this to %d."
    10b2d50  bl    0x109f730
    10b2d54  mov   w3, #0x14           ; n = 20
    10b2d58  mov   w8, #0xc80
    10b2d5c  movk  w8, #0x1, lsl #16
    10b2d60  str   w3, [x19, x8]       ; game+0x10c80 = n

Every reader of `game+0x10c80` uses it as a plain int32
([time-of-day-and-lap-limit-details.md](time-of-day-and-lap-limit-details.md)
2.3). Race replay recording is safe on long races (issue #117).

## 2. The patch

Four immediates. No instruction changes shape, no code cave.

| Address | Develified | Patched |
|---|---|---|
| `0xd98974` | `mov w2, #0xa` (`52800142`) | `mov w2, #0x63` (`52800c62`) |
| `0x10b2d2c` | `cmp w3, #0x15` (`7100547f`) | `cmp w3, #0x64` (`7101907f`) |
| `0x10b2d4c` | `mov w4, #0x14` (`52800284`) | `mov w4, #0x63` (`52800c64`) |
| `0x10b2d54` | `mov w3, #0x14` (`52800283`) | `mov w3, #0x63` (`52800c63`) |

Words are shown big-endian; in the file they are little-endian (for
example `42 01 80 52` at `0xd98974`).

Encodings: `mov wN, #imm16` is `0x52800000 | imm16 << 5 | N`;
`cmp w3, #imm12` is `0x7100007f | imm12 << 10`. The `cmp` takes a 12-bit
immediate, so this shape allows a limit up to 4094 laps; the tool is fixed
at 99 (Tom, 2026-11-05).

`0x10b2d4c` only feeds the log message, so the message says 99 like the
value stored.

## 3. Doing it by hand

On an uncompressed develified `libRealRacing3.so`, write these bytes:

| File offset | Old | New |
|---|---|---|
| `0xd98974` | `42 01 80 52` | `62 0c 80 52` |
| `0x10b2d2c` | `7f 54 00 71` | `7f 90 01 71` |
| `0x10b2d4c` | `84 02 80 52` | `64 0c 80 52` |
| `0x10b2d54` | `83 02 80 52` | `63 0c 80 52` |

(The lib's file offsets equal its addresses in this range.)

## 4. Checks

`tools/tests/rr3_race_laps_test.py`:
- `patch` changes only the four words; `--restore` gives back develified
  byte for byte; a lib with only one of the four words patched is refused;
- runs the lib's own `SetRaceLapCount` in unicorn with the log call
  stubbed, for n from -5 to 100000: develified stores `min(max(n,1),20)`
  and logs above 20; patched stores `min(max(n,1),99)` and logs above 99,
  with 99 as the log argument;
- runs `0xd98970..0xd9897c` with `SetRange` stubbed: develified asks for
  1..10, patched for 1..99.

The first draft of this patch had `7100907f` for the `cmp` (decodes as
`cmp w3, #0x24`, a 36-lap limit); the emulator check caught it.

## 5. Not checked

- In game: a 99-lap selector race, HUD and results with 2-digit lap
  counts, slider precision by touch (#259).
- Race clock: whether race time is kept as float milliseconds (precision
  drops past about 4.6 h, 2^24 ms). Not traced; only matters on very long
  races.
- Fuel events would run dry on long races; the Race Selector probably
  doesn't use fuel.
