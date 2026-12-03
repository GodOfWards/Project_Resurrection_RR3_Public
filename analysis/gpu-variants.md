# Project Resurrection GPU variants

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**One APK for every GPU** (devel and Tom, 2026-10-27). `develified.apk` and
its `libRealRacing3.so` are the same on Mali, Adreno, PowerVR and Xclipse
phones. What differs by GPU is the **game data** in
`Android/data/com.ea.games.r3_row/files/`: its texture files.

## Evidence

- `develified.apk` on devel's file site (`rr3-upload.example.org/apk/`,
  2026-10-27): its `lib/arm64-v8a/libRealRacing3.so` has md5
  `0e8cc145c5a8b5d9e8ee9a4cb9483793`, our develified lib
  (`game/develified-libRealRacing3.so.gz`). There is no other develified APK
  per GPU.
- The game data comes as one zip per GPU (`rr3-upload.example.org/asset_zips/`):
  `com.ea.games.r3_row_mali.zip`, `_adreno`, `_powervr`, `_xclipse`, plus
  "alternate" sets of each.
- The lib has code for every GPU family:
  - GPU detection by name: `Mali`, `Adreno`, `PowerVR`, `Tegra`, plus
    `getGpuDeviceName`, `getGpuDeviceVendor` and the JNI export
    `Java_com_firemint_realracing_MainActivity_isTegraGPU`.
  - GPU workarounds: "Failed loading shader on Tegra GPU, trying again with
    flipped precision...", `ARM_mali_program_binary`/`ARM_mali_shader_binary`.
  - Every texture compression format: `MT_COMPRESSED_ATC*` (Adreno),
    `MT_COMPRESSED_DXT1/3/5`, `MT_COMPRESSED_ETC1`/`ETC2_*`,
    `MT_COMPRESSED_PVRTC*` (PowerVR), `MT_COMPRESSED_ASTC_*`, and the
    matching GL extension names.
  - Texture files chosen by extension: `.atc.dds(.z)`, `.dxt.dds(.z)`,
    `.etc.dds(.z)`, `.pvr.z`, `.rgb.pvr.z`, `.ptc.pvr.z`.

## What this means

- **Every lib patch and build works on every GPU**: the tools patch the one
  lib all phones run. Our in-game tests so far ran on Mali phones with the
  Mali game data; other GPUs are untested in game, not different.
- **Players must use the game data for their GPU.** The APK doesn't change.
- **Asset downloads** (issue #167, traced 2026-11-06,
  [asset-download.md](asset-download.md) §9): every asset list names all
  four variants of each texture, and the 1,238 lists are byte-identical
  in the Mali, Adreno, PowerVR and Xclipse data zips. So are the packs
  (named by list md5). The game keeps the variant of the **best format
  its GPU driver reports**, in the order PVRTC (`.ptc`), ATC (`.atc`),
  DXT/S3TC (`.dxt`), ETC1 (`.etc`), and downloads only those byte ranges
  of the shared pack. Data zips match: Mali `.etc`, Adreno `.atc`,
  PowerVR `.ptc`, Xclipse `.dxt`. One set of packs on the CDN serves every
  GPU, provided the CDN answers `Range` (R2 does). Tested in game on Mali
  only.
- **A texture shipped through our asset update** (10449) needs a list line
  for each of the four variants; a texture listed in one format only is
  skipped by the other GPUs.
- Things that read texture files (liveries) depend on the game data's
  format, so they are GPU-specific; see [docs/liveries.md](../docs/liveries.md).
