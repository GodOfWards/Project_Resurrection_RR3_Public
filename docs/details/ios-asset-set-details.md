# iPhones' asset update: every rule and file

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../ios-asset-set.md](../ios-asset-set.md). Tool:
`tools/rr3_ios_asset_set.py` (set v1, 2026-11-26). Test:
`tools/tests/rr3_ios_asset_set_test.py`.

## 1. How CC serves it (CC v6.66)

- `--asset-update-ios DIR` (CC v6.02, #544, `AssetSets.ios`): an iPhone's
  10449 (IDFV header or a `PRR iNN-…` label, `is_iphone`) gets DIR's list,
  logged `asset update ios <list md5>`. Android phones keep `--asset-update`'s.
  Both sets' files are served side by side (told apart by md5).
- Bare `--asset-update-ios` offers iPhones Android's set. No flag: iPhones
  get nothing (`no asset update (ios)`, v5.66).
- **`--asset-update-ios-build N` (v6.66):** with N > 0, only an iPhone
  reporting `PRR iNN` with NN >= N gets a list (the iOS set, or the tester
  set if listed). Older iPhones and iPhones without a label get none, logged
  `no asset update (ios; PRR i14-beta before i15)` (or `no build label`).
  Android is not gated. 0 (default) = every iPhone, as v6.65. Deploy with
  **15**.
- **`--omp-groups-ios-build N` (v6.73):** with N > 0, an iPhone reporting
  `PRR iNN` with NN >= N gets the OMP event's own groups (`cars` /
  `leagues`, from this set's `onlinemp.dat.nct`) instead of `ios_cars` /
  `ios_leagues`. CC refuses N > 0 without `--asset-update-ios`, or with N
  below `--asset-update-ios-build`. Deploy with **15**. Live since
  2026-11-28 (`cc.args`; log `ios groups as Android` for an i15 phone).
  **v6.81** (on `main` 2026-11-30, not on the box yet): with N > 0 a `PRR_`
  week no longer needs `ios_cars` / `ios_leagues`; iPhones below N get the
  Android groups too.
- A member or build on `--asset-testers` gets the tester set, iPhone or
  not (v6.02, v6.50), above the gate's floor only: keep iOS labels off that
  file.
- CC builds the list itself (FMASZ1 + zlib 9 per file) and, with
  `--asset-packs`, writes the iOS pack as `<list md5>.bin` like the
  others; with `--asset-r2`, the iOS list md5 must be listed there only
  once its pack is on R2.
- `--asset-uptake` records the iOS list under its own md5; a withheld
  iPhone is recorded as `ios`, as before.

**Why the gate.** Before `asset-path` (i14 and older), EA's iOS code
writes the update list as `.../Library/Cachesasset_list_updates.txt.tmp`
and looks for it as `.../Library/Caches/asset_list_updates.txt`, so the
download fails ([ios-patch-details section 60](../../ios/docs/details/ios-patch-details.md)).
That is #401: on 2026-11-09, 182 offers to iPhones and no
`asset_list_updates` download. What the player sees then was never shown
to be nothing, so older builds don't get the offer (iOS coordinator,
2026-11-26). Test: `tools/tests/rr3_cc_assets_test.py` (v6.66 part).

## 2. The rules (set v1)

In order, from the Android set (`assets/`):

1. **Copy every file, except Android's GPU texture variants**
   `*.etc.dds[.z]`, `*.atc.dds[.z]`, `*.dxt.dds[.z]`. An iPhone's atlases
   say `texture_formats=".ptc.pvr"` (or `".rgb.pvr"`), and its texture
   lookups pick `.ptc.pvr` ([ios-binary.md](../../ios/analysis/ios-binary.md),
   `rr3_ios_packs.py`), so it never asks for the others. Today that drops
   159 of the 212 flag-vinyl images (53 flags × `.etc/.atc/.dxt`); each
   flag's `.ptc.pvr.z` (PVR v2 RGBA4444, `rr3_decals.py`) stays.
2. **Add our files** (or replace the Android set's copy), each checked
   against the md5 in the tool (`OURS`):

   | File | md5 | From |
   |---|---|---|
   | `gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui` | `8ecc6989fee6e7ffe3c1f30de2bae225` | `rr3_omp_leaguecard_data.py` v10 (the v9 card) |
   | `gui/processed/online_multiplayer/PRR_OMPTopBar.gui` | `9e9c41e51144c8f175af1e94aa7c3b4f` | the same (ROOMS tab) |
   | `gui_assets/960x640/online_multiplayer/sprites.android.atlas` | `dedb5b4ca0f099ba0d9fdd7b8a130ef5` | the same (EA's 2018 index, `ver="0"` added) |
   | `gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z` | `1175f29515064166060c726af36031b9` | the same (EA's 2018 sheet) |
   | `gui_assets/960x640/common/maintainance/sprites_0.rgb.pvr.z` | `2c6d048f00c821429f98649291c7c371` | `rr3_prr_tile_data.py` v4 |
   | `gui_assets/960x640/common/maintainance/sprites.android.atlas` | `e85ca8af20942af1d1986cb2ff5fb7be` | the same (EA's) |
   | `gui_assets/960x640/common/maintainance/sprites.ios.atlas` | `e85ca8af20942af1d1986cb2ff5fb7be` | the same |
   | `gui_assets/2048x1536/common/maintainance/sprites_0.rgb.pvr.z` | `cea12fc78bc53f88247e6da0488c123e` | the same |
   | `gui_assets/2048x1536/common/maintainance/sprites.android.atlas` | `5adb9f4a17bc1fea48fb00306e4d168f` | the same (EA's) |
   | `gui_assets/2048x1536/common/maintainance/sprites.ios.atlas` | `5adb9f4a17bc1fea48fb00306e4d168f` | the same |
   | `gui/processed/DisplayMenu.gui` | `71c4ff842a19708d8c0bd2c34e8c5544` | `mods/rr3_gearbox.py gui` (v1 file, = PhilouFox's) |

   The two `.android.atlas` files of the tile stay: the tile tool writes
   them, and they cost 1 KB. The Android set's own card layout (v4 on
   2026-11-24) is replaced by v10: i15's `omp-leaguecard@v7` is Android
   v7's twin, which needs data v8+ (titles and tracks), v9 (invite) and
   v10 (tab bar).
3. **Every `sprites.android.atlas` without a `sprites.ios.atlas` beside
   it gets one:** `rr3_ios_packs.py`'s rule, `texture_formats=".ptc.pvr
   .atc.dds .dxt.dds .etc.dds"` → `".ptc.pvr"`; an index saying
   `".rgb.pvr"` (one uncompressed sheet) is the same bytes. Any other
   index stops the build. Today this adds one file: the 2018 OMP index
   (`dedb5b4c…`, `.rgb.pvr`), as EA's own 2018 iOS index is byte-identical
   to the Android one (ios-patch-details section 73).
4. **Required from the Android set, md5-checked** (the old soundtrack,
   debug-menu `settings@v12` on i15; [music-switch.md](../../analysis/music-switch.md)
   6.1, 6.3; #207):

   | File | md5 |
   |---|---|
   | `audio/music/2013/Cern_Insignificance.mp3` | `31717c8042a5b0e8ef2291870a033a98` |
   | `audio/music/2013/Cut_Copy_Take_Me_Over_Mylo_Remix.mp3` | `e8e96ad870852cfd620ef7b342d296e5` |
   | `audio/music/2013/HxdB_3rdeye_Transpacific.mp3` | `25dc9c2bdf4a063acf1582b34f4c4945` |
   | `audio/music/2013/Joelistics_Modern_World_Inst.mp3` | `7bbe20a54b5bb4c84f9fe8ee5d338bcb` |
   | `audio/music/2013/Johnathan_Boulet_Youre_A_Animal_Inst.mp3` | `0bddda4dff3737d8405621c9eef7a843` |
   | `audio/music/2013/Midnight_Juggernauts_Road_To_Recovery_Inst.mp3` | `189c728bfc65ee8a04cf22cc7ce8b6ab` |
   | `audio/music/2013/Oplympic_Ayers_Lose_You_Inst.mp3` | `a887101761fc2a47be660511a3faa7c9` |
   | `audio/music/2013/Rusko_Everyday_Netsky_Remix.mp3` | `abbea0f9aac7c7305b8d44fbf9336d18` |
   | `audio/music/2013/Strange_Talk_Eskimo_Boy_Inst.mp3` | `598e422dabb92ac276215d4b2888d04e` |
   | `audio/music/2013/Triage_and_Chewie_Tesseract.mp3` | `2f26c264da3fe0e659ca226e54447592` |
   | `audio/music/2013/Van_She_Strangers_Inst.mp3` | `609c503390cd932341d587120cd2cd9c` |
   | `audio/music/2013/Worlds_End_Press_Second_Day_Uptown_Inst.mp3` | `e0030495433b758ddd202e5119bc09ff` |
   | `audio/music/2013/IntroCinematic.mp3` | `a0031fbb70b403a42d449aeae4035c21` |
   | `audio/music/LoadingScreen_EA.mp3` | `d093effbf49aff78d89691650bcc90da` |
   | `audio/music/Menu_Music.mp3` | `ee31377d4fdefaa290bd193e27c08aef` |
   | `audio/music/LoadingScreen.mp3` | `c77e6fed42fd70793a2fe70c2681a510` |

   The iOS executable's song paths are Android's, byte for byte
   (ios-patch-details section 66). `--allow-missing` builds without them
   and says so.

Nothing else is written into the folder (CC serves every file in it):
the report goes to stdout and, with `--manifest FILE`, to a file outside
it.

## 3. Android's set, file by file (2026-11-24, 566 files)

From server-box.md (the box's `assets/` is not in the
repo; `plan` prints the real list).

| Android files | iOS | Why |
|---|---|---|
| `data/events.dat.nct` | same | see section 4 |
| `data/championships.bin.nct`, `data/jobs.bin.nct` | same | data, no platform part; the two Seasons LTS rounds (Rookie mini-series) are skipped by `lts-filter` as by the old closing |
| `data/onlinemp.dat.nct` (our `PRR_` groups) | same | iPhones get EA groups in OMP weeks from `ios_cars` / `ios_leagues`, except i15+ with CC v6.73 `--omp-groups-ios-build 15` (Android's groups) |
| `audio/music/Menu_Music.mp3`, `LoadingScreen.mp3`, `LoadingScreen_EA.mp3`, 13 × `audio/music/2013/` | same | old soundtrack (rule 4) |
| `gui/processed/LoadingScreen_Init.gui`, `LoadingScreen_Firemint.gui`, `r3_symbols.ttf`, `r3_decals.ttf` | same | same names in the IPA's `res/` (iOS coordinator with Tom, 2026-11-16) |
| 326 `vehicles/data/*.bin.nct` car files | same | byte-identical between the iOS app and Android (same check) |
| `vehicles/data/custom.decals.nct` (flag vinyls) | same | the catalogue names `flag_<x>.pvr`; the game picks the variant |
| 212 `vehicles/decals/flags/flag_<x>.{etc,atc,dxt}.dds.z`, `.ptc.pvr.z` | `.ptc.pvr.z` only (53) | rule 1 |
| `gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui` (v4) | **ours, v10** | rule 2 |
| `gui_assets/960x640/online_multiplayer/sprites.android.atlas`, `sprites_0.rgb.pvr.z` | same bytes as ours, **plus `sprites.ios.atlas`** | rules 2, 3 |

Not in Android's set on 2026-11-24, added for i15: the tab bar, the tile's
6 files, `DisplayMenu.gui` (the gearbox file was in the tester set only).
Whatever b62 adds to `assets/` later goes through the same rules at the
next build; `plan` lists it.

## 4. Which events.dat

**Android's.** The 2026-11-13 plan (an `assets-ios/` with
`rr3_wtt_dates.py close` on the 171 LTS without iOS art) was dropped on
2026-11-16: every allowlisted iOS build since i09 has `lts-filter`
(`ios/tools/rr3_ios_lts_filter.py`), which skips in the game each LTS
whose folder isn't in its 188-name table, so a closed events.dat adds
nothing. The full iOS LTS pack set (1,179 packs on the box in
`~/ios-assets/upload/rr3/live`, waiting for devel's upload) does not
change that. The packs are built from EA's own iOS lists (named by the
md5 of the IPA's list), so no new list goes into the IPA; the series reach
an iPhone with `lts-filter@v2` (`rr3_ios_lts_filter.py` v1.1, for i15:
every LTS but 7 with no iOS list; ios-patch-details section 76) and the
upload. Android's events.dat already opens them.

## 5. Gaps and open checks

- **2048x1536 OMP art.** EA's 2018 OMP art exists for iOS at 960x640
  and 480x320 only (`game/gui/omp-2018/v6.2.0-2018/`), and data v10 ships
  960x640. A 2048x1536 iPhone reads today's 2048x1536 OMP atlas from its
  own data: the six tab images are in today's atlas (Android's copy seen;
  the iOS one expected to match), the card's 2018 row art is missing.
- **480x320:** not built (as on Android); no current iPhone uses it.
- **The IPA's `res/`** (Tom's copy on the box, `~/ios-assets/old/ios-res.zip`,
  per ios-lts-art.md section 6; not in the repo). Read-only, on the box:

  ```bash
  python3 - <<'EOF'
  import hashlib, os, zipfile
  z = zipfile.ZipFile(os.path.expanduser("~/ios-assets/old/ios-res.zip"))
  for n in z.namelist():
      if any(k in n for k in ("common/maintainance", "DisplayMenu.gui", "custom.decals.nct",
                              "flags/flag_russia", "flags/flag_colombia", "online_multiplayer/sprites")):
          print(hashlib.md5(z.read(n)).hexdigest(), n)
  EOF
  ```

  What each answer means:
  - `common/maintainance` in `res/`: our served copy must win over the
    bundle. That is what `asset-path` assumes for every file here (the
    download folder is the AssetManager's first folder), not seen on an
    iPhone.
  - `DisplayMenu.gui` md5 `ed4df075720067b48a828c084b3866eb` (Android's
    EA file): ours is EA's plus the switch. Another md5 means the iOS menu
    differs, and ours would replace iOS-only items: then the gearbox file
    needs an iOS build of its own.
  - `custom.decals.nct` md5 `c4082864abd636b9dd76e00f512c9f3a` (EA's
    Android file): the same catalogue base. Russia and Colombia use EA's
    own images, which must exist as `.ptc.pvr.z` on iOS.
- **`.gui` key:** the iOS loader is assumed to use Android's RC4 key and
  format (ios-patch-details section 65); not checked on an iOS `.gui`.
- **Not tested on an iPhone:** the download itself (`asset-path`), every
  file above in game.

## 6. Box steps (deploy coordinator; needs Tom's OK and a CC restart)

In the repo (`main`), our 11 files and the tool:

```bash
python3 tools/rr3_ios_asset_set.py ours ios-ours
tar czf ios-set.tgz -C ios-ours . && md5sum ios-set.tgz
```

Copy `ios-set.tgz` and `tools/rr3_ios_asset_set.py` to `~/incoming/ios-set/`.
On the box, in `/srv/rr3` (plain `python3`, standard library only):

```bash
mkdir -p ~/incoming/ios-set/ours && tar xzf ~/incoming/ios-set/ios-set.tgz -C ~/incoming/ios-set/ours
T=~/incoming/ios-set/rr3_ios_asset_set.py
python3 $T plan assets --ours ~/incoming/ios-set/ours | tail -5      # no PROBLEM line
python3 $T build assets assets-ios.new --ours ~/incoming/ios-set/ours --manifest ~/incoming/ios-set/manifest.txt
python3 $T check assets-ios.new --android assets                     # ends "ok"
[ -e assets-ios ] && mv assets-ios ~/backups/assets-ios-before-$(date +%Y%m%d%H%M)
mv assets-ios.new assets-ios
```

Needs CC v6.66 or later on the box. `cc.args`: back it up, then make the
iOS flags `--asset-update-ios assets-ios --asset-update-ios-build 15`
(replace a bare `--asset-update-ios`, or append them). Then
`systemctl --user restart rr3-cc`. The start line says `iPhones from
assets-ios (i15+)`; an i14 sync logs `no asset update (ios; PRR i14-beta
before i15)`; the first i15 sync logs `asset update ios <md5>`. Compare
with the last line of `manifest.txt` (`CC list …`; a different zlib on the
box can give another list md5: the file md5s in the manifest are what
count). With `--asset-r2`: add the iOS list md5 only after its pack
(`--asset-packs`) is uploaded.

Every later change to `assets/` (events, cars, music): run `build` into
`assets-ios.new`, `check`, swap. No restart (CC rebuilds the list when a
file changes).

Undo: put the old `cc.args` back and restart.
