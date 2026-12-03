# Thicker tyre smoke: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../smoke-texture.md](../smoke-texture.md). Tool:
`tools/rr3_smoke_tex.py` v1. Test: `tools/tests/rr3_smoke_tex_test.py`.

## File format

Both files (as Tom sent them, 2026-11-24):

| File | Size | md5 |
|---|---|---|
| `particle_smoke.rgb.pvr.z` | 7263 | `c349d0d6ff8b2bd995405f913d64088d` |
| `particle_smoke_thick.rgb.pvr.z` | 7214 | `22b44aaa539cb081aec69d93a558f32f` |

- Bytes 0..3: uncompressed size, little-endian (16436 = 0x4034).
- Bytes 4..: zlib stream (`78 da`, level 9). Re-compressing the plain
  bytes at level 9 gives EA's file byte for byte.
- Plain bytes: PVR v2 (legacy) header, 13 little-endian u32 (52 bytes):

| Offset | Field | Value |
|---|---|---|
| 0 | header size | 52 |
| 4 | height | 64 |
| 8 | width | 64 |
| 12 | mip count | 0 |
| 16 | flags | 0x18012: format 0x12 (OGL_RGBA_8888), 0x8000 alpha, 0x10000 vertical flip |
| 20 | data size | 16384 (64 × 64 × 4) |
| 24 | bits per pixel | 32 |
| 28..40 | R, G, B, A masks | 0xff, 0xff00, 0xff0000, 0xff000000 |
| 44 | magic | `PVR!` |
| 48 | surfaces | 1 |

- Then 4096 pixels, R G B A, one byte each.
- The two files have the same RGB bytes (grey 84..255); only alpha differs.

Alpha distribution (buckets of 32):

| File | 0-31 | 32-63 | 64-95 | 96-127 | 128-159 | 160-191 | 192-223 | 224-255 |
|---|---|---|---|---|---|---|---|---|
| smoke | 2268 | 660 | 467 | 377 | 324 | 0 | 0 | 0 |
| thick | 1755 | 430 | 328 | 303 | 266 | 267 | 302 | 445 |

## The change

Only the alpha byte of each pixel (offset 52 + 4n + 3) changes:

    a' = 0                                           if a = 0
    a' = min(255, round(255 * (a / 255)^gamma * gain))   otherwise

- `gain` scales the whole puff; `gamma` < 1 lifts the faint values more
  than the strong ones. Zero stays zero, so the puff's outline is the
  same.
- Header, RGB and size prefix are not touched; the output is re-wrapped
  as 4-byte size + zlib level 9 and read back before it is written.
- `gain 1 gamma 1` writes EA's file back byte for byte (checked on both
  files).

Presets (chosen from the numbers only; untested in game):

| Preset | smoke gain, gamma | thick gain, gamma |
|---|---|---|
| medium | 1.35, 0.85 | 1.0, 0.8 |
| strong | 1.4, 0.75 | 1.0, 0.6 |

## Not known yet

- Where the particle count, lifetime, size and blend mode are set. If
  the smoke is drawn additively rather than alpha-blended, raising alpha
  may do less than expected.
- Whether every GPU's data uses these same `.rgb.pvr.z` files.
- Whether the game checks these files' md5 against an asset list and
  downloads EA's copy again (`analysis/asset-download.md`).
