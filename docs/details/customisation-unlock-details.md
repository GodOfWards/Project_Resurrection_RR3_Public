# Customisation for every car: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../customisation-unlock.md](../customisation-unlock.md). Lib
addresses are develified (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). They were
read in the b57 arm64 lib, where none of them is in
`tables/lib-patch-sites.csv`. "seen" = observed in game (Tab S6 Lite, PRR b57,
2026-12-14).

## 1. Car files: the editor tabs

CarDesc::load (0xc658f8..0xc6599c) reads five u32 (`== 1` → bool) into
`+0x328` paints, `+0x329` wheels, `+0x32a` tyres, `+0x32b` ride height and
`+0x32c`. In the file they sit right before the length of the
`CAR_MANUFACTURER_*` string (analysis/livery-sharing.md 5.3). The tool finds
them that way, then checks: one maker string, five 0/1 values, version 0x47.
On EA's 540 files this matches `analysis/car-paint-flags.csv` exactly.

## 2. Wheel catalogue `custom.wheels.nct` (version 12)

Loader 0xc59600, record parser 0xc9a0d8:

```
u32 version, u32 count
count x { i32 id; str model; str type key; str name key;
          6 x i32 (0, 0, price a, price b, pack id, text/image id);
          str icon (vector_images/*.svg); str colour; str colour;
          u32 car_locked; u32 ?; str car ids ("0" = any, "143");
          u8 for_sale; u8 reward; str reward card image; str Seasons round }
```

EA's 25 wheels: 15 for sale, Hyundai rims (`car_locked 1`, cars `143`) and
9 rewards (`for_sale 0`, `reward 1`, round `2021_ROUND_8`..`2023_ROUND_06`).
Opened: `car_locked 0`, cars `"0"`, `for_sale 1`, `reward 0`; a reward with
price 0/0 takes the first RACING wheel's price (6/24). Seen: bought, fitted.
The round stays, so the trophy badge shows.

The wheel and paint packs (`custom.wheelpacks.nct`, `custom.paintpacks.nct`,
version 4, generic reader 0xc60600 / 0xc99424):
`i32 id; str name; 4 x i32 (-1: no dates); i32 1; i32 level; i32 price; str image`.

## 3. Vinyls `custom.decals.nct` (version 11)

Read with `rr3_decals.py`. Locks: `dates` (day, month, day, month; 1,1,1,1 =
always), `cars` ("0" = any), `i2`, `i3` (Russia's flag, the Hyundai logo and
the Porsche pack). All are set to always / any / 0. Seen: the Halloween,
Christmas, St Patrick's, Cayman and Hyundai vinyls all listed and fitted.

## 4. Tab names

A pack's tab shows `gametext(name + "_NAME")`. EA's names are keys
(`GAMETEXT_CUSTOMISATION_PAINTS_GLOSS` → `..._GLOSS_NAME` → "GLOSS"). Adding
keys to `gametext.txt` and the `text_*.txt` files does not work: the game logs
`Invalid game text id found: <key>` for any key it doesn't know (seen). An
unknown key is printed as it is, so a plain name shows as "LOTUS_NAME".
Ending the name with a NUL makes it show "LOTUS" (seen, paint and wheel tabs).

## 5. Paints `custom.paints.nct` (version 10)

```
u32 version, u32 count
count x { i32 id (negative); str material key (GAMETEXT_..._GLOSS_NAME);
          str colour name; str "R,G,B"; str material; str swatch overlay png;
          8 x 0; i32 2; i32 8 (gloss values); i32 pack id; i32 0;
          u8 day, month, day, month (1,1,1,1 = always) }
```

- **Colour name length.** Buying a paint runs `substr(colourName, 30)`
  (0xd8e5a4, the length of `GAMETEXT_CUSTOMISATION_COLOUR_`). A shorter name
  throws `std::out_of_range` and the game ends (seen, crash log). A plain name
  must be at least 31 bytes, so the tool pads with spaces, which don't show.
- **Gloss only.** Gloss is one material for every colour, so the RGB sets the
  colour (seen). One dark green (#0A2E18) in four finishes kept its colour
  in all four (seen): `car_paint_gloss`, `car_paint_matte`,
  `car_paint_metallic_white` and `car_paint_candy_emerald`; the candy
  material is green itself, so candy is unproven for other colours. EA's
  `car_paint_metallic_green` with a dark green RGB came out bright green
  (seen). Four finishes per colour made a brand tab up to 224 paints long,
  which the editor's single row handles badly, so v1 writes gloss only.
- **Colours.** Each livery record's swatch colour (`<group>.liveries.bin`,
  record field `colour`, bytes 1..3). These are EA's swatch colours, close to
  each factory paint (Lotus Emira Hethel green = #0A2E18).

## 6. Factory wheels

**Catalogue wheel folder** (`vehicles/wheels/wheel_sports1/`):
- `<name>_wheels.m3g`;
- `<name>_wheel` and `<name>_wheel_blur` textures (`.etc.dds.z` etc., per GPU);
- `<name>.points` (6 bytes);
- plus `vehicles/data/wheels/<name>.liveries.bin.nct`, which names the two
  textures.

**Car model** (`vehicles/<group>/<group>_shared.m3g`). Same JSR-184 format,
same file identifier, sections with Adler-32 checksums, object 0 = header
with the total file size at +3 and +7.

Objects per mesh: 5 VertexArray (type 20), VertexBuffer (21), triangle list
(11), Mesh (14). Then one Firemint object type 24 lists the material names
(u32 count, NUL-terminated strings).

| | Catalogue wheel | Car |
|---|---|---|
| Wheel meshes | `LOD_A..E_WHEEL_c1_mm_wheel`, `LOD_*_WHEEL_BLUR_c1_mm_wheel`, `LOD_*_WHEEL_BLUR_c1_mm_wheel_blur` | the same without `_c1`, LOD A..F |
| Origin, axis | x 0..0.235, y/z ±0.236 | x 0..0.232, y/z ±0.227 (Lotus Emira) |
| Materials (type 24) | 2: `..._mm_wheel`, `..._mm_wheel_blur` | 16 (wheel = 3 and 4 on the Emira) |

**References to fix when copying a mesh:**
- VertexBuffer object refs at +16, +36, +40, +48.
- Mesh: VB, count, triangle list and appearance in the last 16 bytes.
- Mesh: the u32 before the name is its **material index** into the type 24
  list.
- Mesh: the u32 at **+38** is the **name length**.

A stale material index crashes the game when the car is rebuilt on leaving
the editor (`strlen` on a bad pointer, seen). With both fixed, every
non-geometry byte of every mesh equals the catalogue wheel's (checked on the
Emira). The writer gives EA's `wheel_sports1_wheels.m3g` back byte for byte.

**Icons.** The wheel's `icon` names an SVG in `vector_images/` (EA's reward
wheels: `rim_icon_bbs_ci_r.svg` ...).
- An SVG with an embedded PNG (`<image href="data:img/png...">`, as EA's own
  unused `rim_icon_gen_nw.svg`) draws nothing in the wheel list (seen).
- A vector SVG under a new name draws (seen).
- The tool writes the wheel's LOD_B front faces (the side with the larger
  projected area, so the rim face, not the barrel) as one white path.
- The test icons were also listed in `files/apk/res/asset_list_vector_images.txt`
  (path, md5, size, size); whether that list is needed was not tested.

## 7. Tests

- `tools/tests/rr3_customisation_unlock_test.py`
- `tools/tests/rr3_brand_paints_test.py`
- `tools/tests/rr3_factory_wheels_test.py`

Made-up files without `game/`, EA's files with it. The outputs of the three
tools were compared with the files used in the game test (2026-12-14):
- the 295 car files, `custom.wheels` and `custom.decals` are identical;
- the paints and packs are identical apart from 3 test paints;
- the 422 wheel models, icons and wheel livery files are identical; the
  wheel catalogue is identical apart from the ids.
