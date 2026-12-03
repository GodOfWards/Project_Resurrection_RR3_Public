# More flag vinyls (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../flag-vinyls.md](../flag-vinyls.md). Issue #958. Research:
[analysis/flag-vinyls.md](../../analysis/flag-vinyls.md).
Tool: `tools/rr3_decals.py` v1. Test: `tools/tests/rr3_decals_test.py`.

## 1. Input

| File | md5 | From |
|---|---|---|
| `game/vehicles/data/custom.decals.nct` | `c4082864abd636b9dd76e00f512c9f3a` | Tom's phone, 2026-11-22, develified Mali data |
| `tools/flags/<name>.png` | per file | Wikimedia Commons SVG rendered at 512 px wide (§5) |

The tool refuses another catalogue (md5 check).

## 2. The vinyl list (`vehicles/data/custom.decals.nct`)

RC4 like every `.nct` (`tools/rr3_nct.py`); inside, version 11 and 229
records (layout in the research note §1). The tool parses EA's file,
checks that writing it back gives the same bytes, and changes only this:

| Change | Record |
|---|---|
| Russia shown | id 170: `i3` 1 → 0 (EA's hide setting; Tom's screenshots: hidden in game) |
| Colombia back | new id 176 (free; between Switzerland 175 and Turkey 177), image `vehicles/decals/flags/flag_colombia.pvr` (EA's files, already in every phone's data) |
| New flags | ids 1000.. in the order of `NEW_FLAGS`, right after Romania (181) |

Every added record is a copy of Austria's (155) with its own id, name
and image path:
- pack `GAMETEXT_CUSTOMISATION_DECALS_FLAGS_NAME`, pack id 13;
- glyph empty (image vinyl);
- `i2` 0, `i3` 0, cars `"0"` (any car), `i4` 1, `i5` 0;
- dates 1,1,1,1 (always);
- name `GAMETEXT_CUSTOMISATION_VINYL_NAME_FLAG_<NAME>`. The game text has no
  `VINYL_NAME` keys at all (EA's included), so no text file changes.

Result: 283 records (229 + Colombia + 53).

## 3. The images

EA's flags (Tom's phone, `flag_usa.etc.dds.z`, `flag_colombia.etc.dds.z`)
are **not** ETC1 despite the name:
- `.z`: u32 unpacked size, then zlib;
- DDS header: flags 0x21007, 512 × 512, 10 mips, pixel format 0x41
  (RGB + alpha), 16 bits, masks `f000/0f00/00f0/000f` (RGBA4444), caps
  0x401008; 699,178 bytes;
- rows **bottom-up**;
- the flag spans the full 512 px width, at its own aspect ratio,
  centred. The rows above and below are alpha 0 and repeat the edge
  row's colour. USA (1.9:1) fills rows 122–390, Colombia (3:2) rows
  86–426.

The tool writes the same (`fit`, `mip_chain`, `to4444`, `dds_header`):
- the PNG is resized to 512 px wide (Lanczos);
- it is placed and padded as above, then given 10 mip levels (2 × 2
  average each), rounded to 4 bits, rows flipped;
- its header is byte for byte EA's.

Rebuilt from EA's own Colombia and USA pixels, every visible pixel of the
top level equals EA's. Only the alpha-0 rows differ.

**File names.** The game asks for `flag_<name>.pvr` and picks the
variant for the phone's GPU (research note §2):
- `.etc.dds.z`, `.atc.dds.z`, `.dxt.dds.z`: the same DDS bytes. The DDS
  loader takes plain RGBA, and Mali loads exactly this format today;
- `.ptc.pvr.z`: the same pixels in a PVR v2 header (52 bytes, as EA's
  gradient): `OGL_RGBA_4444` (0x10) + mipmaps (0x100) + the gradient's
  flag 0x10000, 9 extra levels, 16 bits, the same masks, `PVR!`, 1
  surface. **Untested**: whether the PowerVR loader takes RGBA4444 and
  which row order it expects.

**Racing flags** (drawn by the tool, 3:2):
- chequered: 12 × 8 black and white squares;
- plain colours: green (0, 154, 68), yellow (255, 210, 0), blue (0, 114,
  206), red (218, 37, 29), white.

## 4. What is not changed, and why

`asset_list_vehicle_decals.txt` stays EA's (copy in
`game/vehicles/decals/` for reference). `vehicle_decals` is a list the
game needs at start ([asset-download.md](../../analysis/asset-download.md)
§14). With another md5, the game would look for that list's pack on the
CDN, which has none. The new files reach phones through CC's update list
(`asset_list_updates.txt`), which names every file in the asset folder
([cloudcell-test-server.md](../cloudcell-test-server.md), "Asset
updates").

**Untested:** that a path in the update list, but in no EA list, is
downloaded and then found by the texture loader. Fonts and `events.dat`
were already in EA's lists.

## 5. The national flag PNGs

Each `tools/flags/<name>.png` was made once (2026-11-23):
- source: `File:Flag of <Country>.svg` from Wikimedia Commons, fetched
  through the Commons API;
- rendered with cairosvg 2.9.1 at 512 px wide.

`tools/flags/SOURCES.csv` lists for each one: `key`, the Commons title,
the page (`source`), the licence as Commons states it (`licence`) and
the file's sha1. Most national flags are public domain (not subject to
copyright). The test checks that every flag has a row and a PNG.

To change a flag: replace its PNG, update its row, rebuild.

## 6. Deploy

For the deploy coordinator (nothing is deployed by this PR):
1. `python3 tools/rr3_decals.py build out/`
2. Copy `out/vehicles/` into the asset update folder of
   `rr3_cc_server.py` (`--asset-update DIR`). Try the tester set
   (`--asset-test`) first.
3. 4 × 53 image files plus the vinyl list. Sizes are in the PR body.

## 7. Test in game (#259)

1. Phone with the update: the Flags tab lists the 26, then Russia,
   Colombia and the new flags in that order.
2. A new flag on a car looks right: upright, not stretched, colours
   right. Mali first, then Adreno, PowerVR, Xclipse if possible.
3. Restart: the flags stay on the car. Cloud save round trip.
4. A phone **without** the update opens that car: the flag is missing,
   no crash.
