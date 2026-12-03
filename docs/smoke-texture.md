# Thicker tyre smoke

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Status:** v1 tool written 2026-11-24, not tested in game (#1338). Game data
only: no lib or APK change, no build.

## What it does

Tyre smoke is drawn from two small textures. Their colour is light grey
to white; their alpha (opacity) decides how solid the smoke looks.
`tools/rr3_smoke_tex.py` raises the alpha and leaves everything else as
it is, so each puff is more opaque.

| File | Alpha now | Medium | Strong |
|---|---|---|---|
| `particle_smoke.rgb.pvr.z` | max 156, mean 42 | max 227, mean 68 | max 247, mean 80 |
| `particle_smoke_thick.rgb.pvr.z` | max 254, mean 85 | max 254, mean 96 | max 254, mean 110 |

The thick texture's core is already almost fully opaque, so only its
faint edges can be thickened.

## Limits

- Only the opacity of each puff changes. The number of particles, how
  long they last and how big they grow are set elsewhere (particle
  settings in other game data or in the lib; not researched).
- Fully opaque smoke tends to look like flat grey blobs; that is why
  the presets stop short of 255 everywhere.
- These are `.rgb.pvr.z` files (uncompressed RGBA). The game picks
  textures by extension (`analysis/gpu-variants.md`); the `.rgb` ones are
  probably shared by every GPU, but that is not checked.

## How to use it

Copy the two files from the game data, then:

```bash
python3 tools/rr3_smoke_tex.py info particle_smoke.rgb.pvr.z particle_smoke_thick.rgb.pvr.z
python3 tools/rr3_smoke_tex.py presets IN_DIR OUT_DIR
```

`presets` writes `OUT_DIR/medium/` and `OUT_DIR/strong/`, each with both
files under their own names. Put one set back where the originals were
(keep a copy of the originals). Your own strength:

```bash
python3 tools/rr3_smoke_tex.py boost IN OUT --gain 1.3 --gamma 0.8
```

Every step and byte: [details/smoke-texture-details.md](details/smoke-texture-details.md).
