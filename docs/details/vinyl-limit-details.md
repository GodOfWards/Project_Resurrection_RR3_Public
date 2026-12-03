# Up to 300 vinyls per car: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../vinyl-limit.md](../vinyl-limit.md). Issue #601. Research:
[`analysis/vinyl-limit.md`](../../analysis/vinyl-limit.md). Develified lib:
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Disassembly: `llvm-objdump`.
Emulator check: `tools/tests/rr3_vinyl_limit_test.py` (unicorn). Not tested
in game.

## 1. The changed bytes

One int32 in `.rodata` (first LOAD segment, so file offset = address):

| Address | Develified | Patched (default) | Meaning |
|---|---|---|---|
| 0x4c66a0 | `32 00 00 00` (50) | `2c 01 00 00` (300) | vinyls per car |

`--limit N` writes N there (51..1000; `rr3_patch_sites.py` records the range
with 1000, so every byte the option can change is in the table).
`--restore` writes 50. The tool refuses a lib where the 8 bytes before
0x4c66a0 aren't `45 69 45 33 24 5f 30 00` (the end of a mangled name, as in
develified) or the value is neither 50 nor 51..1000.

Nothing in `.text` changes. No code cave.

## 2. How the game reads it

The value is reached only through the GOT:

    .rela.dyn: r_offset 0x1f71668, R_AARCH64_RELATIVE (0x403), addend 0x4c66a0
    code:      adrp xN, 0x1f71000 ; ldr xN, [xN, #0x668] ; ldr wM, [xN]

Readers (all in [analysis/vinyl-limit.md](../../analysis/vinyl-limit.md) §2):
- **add vinyl:** 0xd847fc, 0xd8634c, 0xd86cd4;
- **counter:** 0xd83d58;
- **layer bar:** 0xd82570;
- **debug menu:** 0xe3c808, 0xe3d03c, 0xe3d1d8, 0xe3d39c.

The add check (same three times):

    d847f4  ldr  x8, [x19, #0x5a0]      ; vinyl vector end
    d847f8  ldr  x9, [x19, #0x598]      ; begin
    d847fc  adrp x10, 0x1f71000
    d84800  ldr  x10, [x10, #0x668]     ; -> 0x4c66a0
    d84804  sub  x8, x8, x9
    d84808  mov  x9, #0x4ec5 ... movk   ; 0x4ec4ec4ec4ec4ec5 (exact /13)
    d8480c  ldr  w10, [x10]             ; limit
    d84818  asr  x8, x8, #2
    d84820  mul  x8, x8, x9             ; count = bytes / 52
    d84824  cmp  x8, x10
    d84828  b.hs 0xd84908               ; "LAYERS LIMIT REACHED"

The other two: 0xd86358..0xd86388 → 0xd866b8, 0xd86ccc..0xd86d00 → 0xd87158.

## 3. The check

`tools/tests/rr3_vinyl_limit_test.py`:
- `patch` changes only bytes 0x4c66a0..0x4c66a1 (`32 00` → `2c 01`);
  `--restore` gives develified back byte for byte; `--limit 50`, `--limit
  1001` and an unknown value in the lib are refused.
- `contents()` gives `''` (develified), `vinyl-limit=300`, and
  `vinyl-limit=250` with `--limit 250`.
- `.rela.dyn` holds exactly one relocation to 0x4c66a0, the GOT slot above.
- The three add checks run from the lib's own code (GOT slot filled as at
  load):
  - develified: 0, 49 → allowed; 50, 51 → limit popup;
  - patched: 50, 299 → allowed; 300, 301 → limit popup.

Run: `python3 tools/tests/rr3_vinyl_limit_test.py` (needs `python3 -m pip
install unicorn`).

## 4. What the patch doesn't change

- **Decal texture cache, 50 images** (`cmp x8, #0x32` at 0xc83090): with more
  than 50 different images on one car, a re-bake reloads textures. Raising
  it would cost GPU memory for no correctness gain.
- **`mov w1, #0x32` at 0xc7f4e4** in the baker setup: a GUI/render setting,
  not a count.
- **Save format:** already variable (`nDecalsCount` + records); see the
  analysis note §3.

## 5. Test in game (pending, #259)

1. Editor counter shows 0 / 300. Add vinyls past 50 (debug Customisation ›
   Add Decals Current Car fills the car to 300 at once); the popup comes
   only at 300.
2. Scroll the layer bar to the bottom; select, move, recolour and delete a
   layer above 50.
3. Time the editor opening and watch for lag while dragging, on the A32 and
   a fast phone.
4. Race with that car: FPS the same as with a few vinyls.
5. Restart: all vinyls kept. Note `character.2.dat` size before and after
   (bytes per vinyl).
6. Cloud save upload and restore with that save.
7. Same save on a build without the patch: the editor opens without a crash
   (50 layers in the bar, can't add, can delete).
