# Customisation for every car: any paint, any wheel

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tools: `tools/rr3_customisation_unlock.py`, `tools/rr3_brand_paints.py`,
`tools/rr3_factory_wheels.py`. Details:
[details/customisation-unlock-details.md](details/customisation-unlock-details.md).

**Status:** v1 written 2026-12-14. Tested in game on one tablet (Galaxy Tab
S6 Lite, Android 13, PRR b57): every part below, with the files copied into
`.depot/`. Each tool's output was checked byte for byte against the files
used in that test (`tools/tests/rr3_*_test.py`). Game data only: no lib
patch, no new build.

## What players get

- **Every car has the whole editor.** 295 of 540 cars hide paints (respray
  colours), wheels, tyres or ride height: F1, NASCAR, Formula E, GT3/GT4,
  some road Ferraris. After this, every car shows every tab.
- **Every wheel and vinyl is for every car, all year.**
  - The 9 Seasons reward wheels (BBS, HRE, Fifteen52, Racing29) can be
    bought, at the price of the RACING wheels.
  - The Hyundai rims fit any car.
  - Halloween, Christmas and St Patrick's Day vinyls stay all year.
  - The Porsche Cayman vinyls and the Hyundai logo go on any car.
- **Any brand's colours on any car.** Paint gets one tab per brand (50 tabs),
  holding that brand's factory colours as gloss paints (869). Each tab is
  sorted by hue and each paint is named after its model, e.g. LOTUS > "EMIRA
  DARK GREEN".
- **Any car's factory wheels on any car.** Wheels gets one tab per brand (51
  tabs, 422 rims), each wheel cut from that car's own model and shown with
  its own icon. EA's wheels sit together in one STANDARD tab.

## Use

Run on a copy of `.depot/vehicles/` (`.depot/vehicles/data/` for the first
two), in this order:

```sh
python3 tools/rr3_customisation_unlock.py patch vehicles/data OUT          # car files, custom.wheels, custom.decals
cp OUT/vehicles/data/custom.wheels.nct vehicles/data/                     # factory wheels build on the opened catalogue
python3 tools/rr3_brand_paints.py build vehicles/data OUT                  # custom.paints, custom.paintpacks
python3 tools/rr3_factory_wheels.py build vehicles OUT                     # wheels, icons, custom.wheels, custom.wheelpacks
```

OUT then holds the game paths (`vehicles/...`, `vector_images/...`) for CC's
asset update, or to copy over a phone's `.depot/`.

`rr3_factory_wheels.py` also writes `asset_list_vector_images.add.txt`.
Append it to `files/apk/res/asset_list_vector_images.txt`, the game's list of
vector images. That is how the test icons were installed.

Every tool keeps EA's records and only adds to them or opens them. **Keep the
originals**: going back means putting them back.

## Known limitations

- Brand colours are gloss only, to keep the tabs short. Matte and metallic
  versions of one colour worked in a test (details §5).
- 55 cars give no factory wheel: no separate rim mesh, no wheel texture, or
  the same rim as another car.
- An asset update that ships EA's files again undoes the change.
- A paint or wheel tab name is the brand name, the same in every language.
