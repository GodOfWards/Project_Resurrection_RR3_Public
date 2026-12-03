# Custom liveries (details)

Summary: [../liveries.md](../liveries.md). Status: confirmed in game 2026-10-12 (BMW M4 GT3 test texture with red and blue swapped showed up correctly in the showroom).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997),
one APK for every GPU. Tested with the Mali game data (`.etc.dds.z`
textures).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Where livery textures are

`Android/data/com.ea.games.r3_row/files/.depot/vehicles/<car>/livery/`, one
file per livery: `<car>_ext.etc.dds.z` or `<car>_ext_<name>.etc.dds.z`
(e.g. `2021_ford_mustang_nascar_ext_12_menards.etc.dds.z`). The 2021 BMW M4
GT3 has a single file, `2021_bmw_m4_gt3_ext.etc.dds.z`.

Other car textures (`_int`, `_misc`, `_lights`, `_mask`, ...) sit in
`vehicles/<car>/` itself.

## File format

`.z` file:

| Offset | Size | Content |
|---|---|---|
| 0 | 4 | uncompressed size, little-endian (`38 ab 0a 00` = 699192) |
| 4 | rest | zlib stream (level 9, `78 da`) |

Inside is a DDS file:

- 128-byte header, FourCC `ETC ` (ETC1, RGB, no alpha), 1024x1024,
  `mipMapCount` 11.
- Data: ETC1 blocks (8 bytes per 4x4 block, big-endian words, standard
  ETC1 layout) for each level 1024 down to 1x1; levels below 4x4 still use
  one block. 128 + 699064 = 699192 bytes, nothing after.

## What the game loader accepts

The DDS reader in `libRealRacing3.so` (function around
`0x1299190`; strings from `mtDDS.cpp`) maps the pixel format:

- FourCC `DXT1`, `DXT3`, `DXT5`, `ATC `, `ATCI`, `ATCA`, `ETC `
- no FourCC: uncompressed RGB/RGBA with specific bit masks

Anything else logs "Unsupported format in DDS texture!". There is no `ETC2`,
`ET2A` or `DX10` case, so ETC2 DDS files are rejected.

## The tool (`tools/rr3_livery.py`)

- `extract`: unpacks the `.z`, decodes the top mip level to PNG.
- `import`: reads the original `.z` (header, size and mip count come from
  it), resizes the PNG to the original size if needed, builds each mip level
  with Lanczos downscaling, encodes ETC1, writes size header + zlib.
- ETC1 encoder: for each 4x4 block, tries both split directions and both
  individual (4-bit) and differential (5-bit) base colours; the base is the
  rounded average of each half; picks the table and per-pixel modifiers with
  the lowest squared error. Re-encoding the game's own BMW texture gives a mean
  error of 0.4/255 against its own decoded PNG.
- Needs numpy and Pillow (all other tools need only Python 3).

## Tankonline Real-Racing-3-Texture-Extraction-Tool

Checked release v1.0.5 (`RR3.texture.tools.zip`, 267 MB, Windows `.bat`
scripts around Compressonator and two Python zlib scripts):

- Extract (`Universal.py`) scans for zlib streams and skips the 4-byte size
  header, so extraction works.
- Repack (`pack_zlib.py`) writes a bare zlib stream with no size header.
- `png_to_game_ready.bat` encodes ETC2_RGBA, which the loader above does not
  accept.

So its repacked files most likely won't load on this build (inferred from
the code, not tested).

## Not covered

- Adding new livery entries (needs `data/livery_sets.bin.nct` / `.liveries`
  data); only replacing an existing texture is supported.
- Whether the game re-downloads or checks `.depot` files: no integrity check
  string was found, but untested.
