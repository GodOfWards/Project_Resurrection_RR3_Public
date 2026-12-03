# iOS binary: can our patches reach iOS? (research, 2026-11-03)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Resume here (2026-11-04, paused by Tom until after the Android release)

**Where it stands.** Eight Android features are ported to the decrypted
14.0.1 `RealRacing3`, one tool per feature in `ios/tools/` (README there:
the tools, a full build sequence, the tests). One build, **i01-alpha**
(`ios/tables/builds.csv`), handed to the iOS dev team as the bare
executable; testers put it in their own IPA and sign it. Issue #299; test
list: #259 › iOS.

| Feature (tool) | On an iPhone |
|---|---|
| debug menu, Race Selector (`rr3_ios_debug_menu.py`) | **confirmed** (2026-11-03) |
| build tag (`rr3_ios_build_tag.py`) | **confirmed**: Settings shows `PRR i01-alpha` (2026-11-04) |
| Time Trial laps (`rr3_ios_tt_laps.py`) | `best@v1` (i01) **crashed** at the first finish line (wrong event offset); **`best@v2` confirmed** on i02 (2026-11-05) |
| CDN (`rr3_ios_cc_local.py` `cdn`) | reaches our host; no iOS packs on the server (404 on iOS list md5s) |
| sync, fallback, store, drive cost, login pop-up, username | not tested |

**Servers (deployed 2026-11-04):** CC v5.34 (logs the shapes of the ids
an `unknown` player sends, never the values), MP v0.20,
`rr3_build_policy.py` v1.2 (accepts `PRR iNN-…`); `PRR i01-alpha` is in
`data/build-allowlist.txt` on the box. Start CC with `--asset-update
assets` (`docs/server-box.md`).

**i02 test (2026-11-05):** Time Trials work. Store ("connection error"),
multiplayer and leaderboards fail. The tester's iPhone reaches the box in
a browser, but **the game never reaches CC**: no `i02-alpha` line at all.
CC's 57 refusals `body refused (413)` from one IP were first taken for the
iPhone; they were **an Android phone** (member A, b47-beta): each came
a second after one of its syncs, and after CC v5.40 (syncs up to 8 MB,
deployed 14:07) they stopped and that phone's syncs dropped from ~130 KB
to ~1.5 KB (its backlog went through). So v5.40 fixed that player, not
the iPhone. **Cause found (same day):** the base executable `i00` comes from an
ipa.store IPA that injects `iPASTORERR3Fix.dylib`: an `NSURLProtocol` that
answers the game's Cloudcell requests on the phone (a canned OK, or a fake
"cannot connect"). Our patched syncs never left the phone. Fix:
`ios/tools/rr3_ios_noinject.py` drops its load command (details §16).
Also needed for the store, leaderboards and OMP. `AppData.dylib` (a
download/import helper) stays unless `--parts appdata`. **i03-alpha**
(2026-11-05, md5 `87de6387…`) = i02 + `noinject=ipastore-fix`.

**i03 (2026-11-05):** not tried on an iPhone yet. `build unknown denied`
lines at 14:25..14:27 were first taken for it; they were another untagged
client (the tester wasn't playing). Open question for the i03 test: how
CC will read the iPhone's tag. It looks in the User-Agent (Android:
`RealRacing3/14.0.1 [PRR …]`) and in subsync 68's version line; iOS
likely sends a system User-Agent and may write its version line
differently (no `RealRacing3/` string in the binary). CC v5.41 (deployed
14:31) logs, for any untagged sync it denies, its User-Agent, subsync
types, the printable start of its 68 report and its id shapes.

**i03 first tries (2026-11-05, ~15:00..15:26):** two testers: "no
connection to anything". The iPhone reaches CC in Safari
(`http://servers.example.org:62002/time`: blank page, `GET /time` +
`GET /favicon.ico` in the log), but **the game sent nothing to CC** (no
`CC_Sync.php`, no iOS `/time`). Then the iOS dev reset **"Server time"
in the debug menu**: the daily reward appeared and purchases worked (the
`store` patch, which needs no server); leaderboards still don't, and
still no iPhone line in CC's log. Reading: the saved server time (likely
left by the ipa.store fake) kept the game offline; resetting it fixed
that, not the sync host.

**Server time decides it (iOS dev, 2026-11-05 ~16:00):** the debug
menu's Time item must say **reliable**; without it multiplayer doesn't
work. With `Server: Live` and the time reliable, multiplayer works (no
Sandbox switch needed). iOS `/time` is not moved by `sync` (Android
sync v1 state), so the game asks EA's dead host and the time never
becomes reliable on its own. Fix: move `/time` to CC (Android
`rr3_cc_local.py` sync v2).

**Branch-only CC "v5.42", renumbered v5.46 (deployed ~16:22, replaced by main's v5.43 at ~17:35):** the first iPhone sync after it (16:28)
reads `build PRR i03-alpha (68) … player 339d..8311 member B`; its syncs
without a 68 pass as `(cached)` (10545, 10606, 10742, 10477 answered).
The IDFV key works.

**ENTER RACING CODE not on screen (i03, 2026-11-05):** testers couldn't
find the username button. iOS never shows it (Android does at 0x1518468);
`rr3_ios_username.py` v1.1 (username v2) shows it from the Settings setup
(ios-patch-details.md section 11). Not tested.

**Correction (2026-11-06): iOS hides it on purpose.** The iOS
`SettingsMenu.gui` (`res/gui/processed/`, 46,682 bytes, decrypted with
`tools/rr3_nct.py`) has the button (`IMAGE_BUTTON_ENTER_PROMO_CODE`, id
1374796876, label `GAMETEXT_ENTER_PROMO_CODE` 1374796877) in
`CLOUDCELL_ROW` between Load/Save and Download All, with no visibility
attribute. The row is an AutoLayout `flow_horizontal`, so with the button
hidden Download All moves into its place (what testers see). The screen
refresh does hide it: 0x10080aed0 `ldr x0,[x19,#0x288]` ; `cbz` ;
**0x10080aed8 `mov w1,#0` (01008052)** ; `bl 0x100500d1c`
(SetVisible(widget, on), bit 15 of `+0x1e8`). Its Android twin
0x1518468..0x1518474 is the same sequence with `mov w1,#1`. The other two
uses of `+0x288` are Android's two Hides (0x10080b494 when the app
`+0x1c0` flag is 1; 0x10080b5b0 when `[app+0x14a8] != -1`). The id is used
in code only at the lookup 0x1008071bc and the click case 0x1008086fc.
So the earlier "no iOS code reads that slot" was wrong, and username
v2/v3's Show at setup is undone by this refresh: i04 most likely still has
no button. Fix: 0x10080aed8 `01008052` -> `21008052` (`mov w1,#1`, as
Android), written by `rr3_ios_username.py` v1.3 (username v4). Not tested.

**Server time "reliable" by default (2026-11-05):** `rr3_ios_debug_menu.py`
v1.1 part `settings` (Android settings v4) keeps Override Server Time YES
from the first start (and AI Skill, Race Selector) in
`Documents/debug_menu_settings.dat`; `cc-local` `sync@v2` moves `/time`.
Both untested (ios-patch-details.md sections 7 and 17).

**Car and track downloads (2026-11-05):**
- The IPA (1.37 GB) ships the base game only: `res/vehicles` 1,745 files,
  `res/Tracks` 3,255 (Tom, `unzip -l`). A tester's
  `asset_list_base.txtCache.txt` lists 24,792 files: **all 540 cars and 28
  tracks**, iOS formats (`.ptc.pvr.z`, `.rgb.pvr.z`, `.ios.atlas`), no
  `/data/` files. That phone got them through ipa.store, not from the
  game's downloads: `AppData.dylib` (kept by `noinject`) opens ipa.store's
  site (`openiPAStoreWeb`) and downloads and imports a zip
  (`startDownloadFromURL:`, `%@%@_%@.zip`); no URL in the dylib.
- The game's own pack downloads go to `/rr3/live/<list>/<md5 of the iOS
  list>.bin` and get 404 on devel's server: the iOS lists are shorter
  (the IPA holds content Android downloads, e.g. Laguna Seca, iOS dev),
  so their md5s differ even where the files are the same.
- Android's PowerVR data uses the same `.pvr` textures: 10 files of an
  Android and an iOS zip have the same CRCs (iOS dev, screenshot).
- Plan (Tom, 2026-11-05): build iOS packs from the Android packs' bytes,
  named by the iOS list md5s, for devel to host. First step:
  `ios/tools/rr3_ios_packs.py coverage` (lists only) says how much of each
  iOS list an Android list already holds.
- **Coverage (2026-11-05, on devel's box, against
  `com.ea.games.r3_row_powervr alternate/…/files/apk/res`):** 1,179 iOS
  lists, **596 fully covered**; entries 27,473 / 32,763 (83.9 %), but by
  size **6,661.4 of 6,664.0 MB (99.96 %)**. Not covered, 2.6 MB in all:
  5,283 `.ios.atlas` missing (1.3 MB, iOS GUI atlases; mostly quest/GUI
  lists such as `quest_stage_backgrounds` 147, `quest_f1_2019` 105), 3
  `.pvr.z` missing (0.3 MB), 4 `.pvr.z` with other bytes (1.0 MB: three
  `vehicles/decals/gradients/*.rgb.pvr.z`, one Formula E New York 2022 TTC
  `sprites_0`). So iOS packs can be cut from devel's Android packs plus
  ~5,290 small iOS-only files (from an iPhone or ipa.store's data zip).
- **Compressed entries can be rebuilt (2026-11-05, devel's box):** in the
  iOS lists all 5,488 `.ios.atlas` entries are compressed (download size !=
  unpacked size), `.pvr.z` 18,825 plain and 113 compressed. Test on
  Android PowerVR data (unpacked `.depot` files vs the list md5):
  `b"FMASZ1" + zlib.compress(file, 6)` gives the list's md5 for **1,000 of
  1,000** compressed files (500 `.atlas`, 500 others), zlib 1.3.1 on the
  box (EA's lib has 1.2.8). So a pack body = the unpacked file as is
  (plain entries) or FMASZ1 + zlib level 6, checked against the list md5;
  unpacked files (the box's PowerVR `.depot`, an iPhone's files) are
  enough. 722 entries of the sample weren't on that install's disk (packs
  in `server_assets` as fallback).
- **`.ios.atlas` can be generated from `.android.atlas` (2026-11-05):** the
  iOS dev saw PowerVR folders holding `sprites.android.atlas` where iOS
  needs `sprites.ios.atlas`. They differ in one attribute: Android
  `texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds"`, iOS
  `texture_formats=".ptc.pvr"` (27 bytes). Against the 1,780 atlases the
  IPA bundles: 367 identical, 126 equal after that replacement, 103 other
  versions (another `hash`, `ver` attributes; EA's bundle and the Android
  data come from different builds). Against the **iOS list md5s** of the
  5,283 missing entries (replace, then FMASZ1 + zlib level 6): **1,321
  match**, 15 don't (same size, other version: need real iOS copies), 3,947
  have no `.android.atlas` on that PowerVR install's disk (never
  downloaded there; other installs on the box or the Android packs).
- **Sources on devel's box (2026-11-05):** of the 5,283 missing
  `.ios.atlas`, 2,906 have an `.android.atlas` in one of the unpacked
  installs (`com.ea.games.r3_row_{adreno,mali,powervr,xclipse}*`), and
  the other 2,377 were thought to be in an Android pack on the box
  (`server_assets/rr3/live/<android list>/<md5>.bin`, 1,236 packs, 12 GB).
  **Wrong (2026-11-07):** that was matched by list name, not by bytes, and
  so was the "every download has a source except ~22 files" that
  followed. The packs don't hold them (next two points).
- **Dry run on the box with v1.1 (2026-11-07):** packs indexed (1,236
  files, 87,288 entries) but **0 entries taken from them**: 594 of 1,179
  lists complete, 6,120 entries not found (2,512 `.ios.atlas`, 3,608
  others), the same as before. Cause: **devel's packs carry `0xDEADBEEF`
  in the header's hash field**, not djb2(path) as EA's do (first pack
  `asset_list_lts_flag_4c_competizione_assets/9d8d5e59….bin` starts
  `efbeadde e6000000 FMASZ1…`; 87,288 entries share 1,556 header values,
  none equal to any iOS path's hash). Android phones download these packs,
  so the game doesn't check that field. v1.2 finds pack bodies by their
  md5 (the md5 an iOS list names) and Android atlases by the md5 of their
  iOS conversion.
- **Dry run with v1.2 (2026-11-07):** packs 1,236 files, 87,288 entries,
  85,708 distinct md5s; **595 of 1,179 lists complete** (4,429.3 MB),
  entries found 26,646 / 32,763 (depot 23,872, depot atlas 2,771,
  android pack **3**); **6,117 not found**. A check that unpacked every
  body of the same-name Android packs (1,891 entries, all `0xDEADBEEF`)
  and tried it plain and as FMASZ1 + zlib 6 (atlases converted): **5,913
  not there at all, 204 same unpacked size but another md5** (other
  versions), none found. So devel's packs can't fill the gap; the 6,117
  entries need iOS's own files: a tester's iPhone with all the data, or
  ipa.store's data zip (#400).
- **iOS files on the box (2026-11-07):** devel's upload site
  (`/var/www/uploads/files/asset_zips/`) holds `MZB-RR3-IOS-BUNDLE-FOLDER.zip`
  (`<uuid>/RealRacing3.app/`, 19,036 files) and
  `MZB-RR3-IOS-CONTAINER-FOLDER.zip` (an iPad's app data, 31,673 files,
  8.6 GB; the web server answers a 76-byte "deprecated" text for it, the
  file is on disk). **iOS keeps downloaded assets in
  `<container>/Library/Caches/`** with the list paths (`vehicles/`,
  `Tracks/`, `gui_assets/`, `asset_list_base.txtCache.txt`). That device
  used GUI size 2048x1536 (4,603 files; 960x640 13, 480x320 4).
- **Dry run with both as `--depot` (2026-11-07):** 597 of 1,179 lists
  complete (4,438.2 MB); found 26,731 / 32,763 (depot 25,350, depot atlas
  1,378, android pack 3); 6,032 not found: `gui_assets/480x320` 3,522,
  `960x640` 1,805, `2048x1536` 703, `Tracks` 2 (`asset_list_track_spa_low`:
  `spa.pvs`, `spa_flareblock.bin`); 2,497 `.ios.atlas`, 3,533 `.pvr.z`.
  **No vehicle list is incomplete**; the only incomplete track list is
  `spa_low`. Incomplete lists: lts 367, quest 186, group 24, and one each
  of track, supergroup, porsche, exclusives, apple. The GUI sizes an
  iPhone asks for are not confirmed (960x640 likely; 480x320 maybe for old
  devices only): the missing GUI files need an iPhone's container.
- **Real build (2026-11-07, v1.2, same sources):** 597 packs written to
  `/srv/ios_packs/rr3/live/<iOS list>/<md5 of the iOS list>.bin`
  (4.2 GB on disk); every body was checked against the iOS list md5. Not
  hosted yet, not tested on an iPhone.
- **Still missing after the build:** 6,032 files, 882.8 MB, listed in
  `ios/tables/ios-missing-assets.txt` (device paths `Library/Caches/...`):
  `gui_assets/480x320` 3,522 (171.9 MB), `960x640` 1,805 (256.3 MB),
  `2048x1536` 703 (453.6 MB), `Tracks/spa/circuit/low` 2 (1.0 MB). By
  folder: `ltd_timed_series` 3,117, `quests` 2,784, `events` 121, other 10:
  event art only. An iOS dev is to provide a full asset set.
- **iOS dev's set `Caches_ipastore18.zip` (2026-11-07, `pick` v1.3 on
  Tom's PC):** 60,016 entries under `Caches/`; GUI only 2048x1536 (2,758
  files) and 960x640 (4); 1,426 `.pvr.z`, 1,334 `.ios.atlas`, 2
  `.android.atlas`. **None of the 3,469 folders of the missing files is in
  it**: taken 0, other version 0. Both iOS sets we have (this one and the
  iPad container) hold only 2048x1536 GUI, and only the events the device
  showed.
- **GUI sizes (2026-11-07):** the missing lists mix sizes (of 582
  incomplete lists, 225 hold 3 GUI sizes, 271 two, 86 one), but an
  iPhone installs only 2048x1536: the ipa.store iPhone's
  `asset_list_base.txtCache.txt` names 2,758 GUI files at 2048x1536 and 4
  at 960x640. With the download by byte ranges of kept entries
  (`analysis/asset-download.md` 9.2-9.3, Android; iOS assumed the same),
  entries of other sizes are never read. v1.4 `build --fill` writes them as
  zeros. Not traced: where iOS chooses the GUI size (the format filter of
  9.2 is by texture format, not size).
- **Dry run with `--fill gui_assets/480x320,gui_assets/960x640` (v1.4,
  2026-11-07):** **953 of 1,179 lists complete** (6,036.7 MB), 356 of them
  holding filled entries; 5,327 entries filled; 705 not found (703 at
  2048x1536, 2 of `spa_low`); 226 lists incomplete (lts 179, quest 46,
  `spa_low`). **Every filled path has a 2048x1536 twin in the lists** (0 of
  5,327 without), so a 2048x1536 device never needs a filled file. The 4
  files the iPhone keeps at 960x640 (`events/map/cards/{expert,master}/
  sprites_{0,1}.rgb.pvr.z`) are not among the filled ones; they look like a
  per-file fallback where no 2048x1536 version exists (not traced).
  Open: which GUI size other iOS devices pick.
- **How the game picks the GUI size (Android lib, research 2026-11-07;
  iOS not checked yet):** `AssetDownloadService` 0xbec830 runs over the
  list paths before the download and fills the skip set at `this+0x38`
  that the download filter 0xbec6d8 checks (`analysis/asset-download.md`
  9.2). For each path that matches `sscanf` `/gui_assets/%dx%d/`
  (0x459d64) or `/images_%dx%d/` (0x426b40):
  - screen W, H are globals 0x1f985f4 / 0x1f985f8 (GOT 0x1f6fdf0 /
    0x1f6fdf8), written at 0xbeeab4..0xbeeaec from a global object's vfuncs
    `+0x28` and `+0x30` (object via GOT 0x1f6df40);
  - if W >= 1 and H >= 1 and **w > W and h > H** (bigger in both), the path
    is skipped (0xbec960..0xbec97c);
  - otherwise it is a candidate in a map keyed by the path without its size
    folder, holding the kept path and its area `w*h` (0xbeca48): a larger
    area replaces the kept one, which goes to the skip set (0xbecccc..
    0xbecd64); a smaller or equal one is skipped (0xbed1e8).
  So **per file, the device keeps the largest size not bigger than its
  screen in both dimensions**, and falls back to a smaller size where the
  larger one doesn't exist (the 4 `events/map/cards` files at 960x640). If
  W or H is 0, no size is skipped for being too big and the largest wins.
  On iOS the object is likely `cc::ui::UserInterfaceManager`
  (`GetScreenWidth` 0x1016ed930, `GetScreenHeight` 0x1016eda44,
  `GetScreenScale` 0x1016edb58, names from `ios-symbols.csv`): whether they
  return points or pixels decides which iPhones keep 2048x1536. With
  pixels (landscape): a phone whose long side is under 2048 and short side
  under 1536 (iPhone SE 2/3, 8, 8 Plus, XR, 11) would keep 960x640; with
  points every iPhone would keep 480x320, which the ipa.store iPhone did
  not. To check in the iOS executable.
- **iOS (i00, static, coordinator session 2026-11-07):** the same code.
  `sscanf` of `/gui_assets/%dx%d/` at 0x100680a6c; skip test
  0x100680b24..0x100680b48 with W = [0x103251f14], H = [0x103251f18]
  (skip when W >= 1, H >= 1, w > W and h > H). Writer 0x10068261c (=
  Android 0xbeea9c..): W/H from the object at [0x103255e38], vfuncs
  `+0x28` / `+0x30`; then the setting **`ALLOW_RETINA`** is looked up
  (0x100726cd0, by name, flag byte `+0x2c`; not found = false). **Without
  it W = 960, H = 480**, so the device keeps 960x640 (2048x1536 is bigger
  in both); with it W/H stay the render size, in pixels (the GL view's
  `contentScaleFactor` is the screen's native scale, 0x10092c8a0, log
  "glView.contentScaleFactor = %f UI scale = %f"). Android does the same
  at 0xbeeaf0..0xbeeb3c.
  The settings are plists, one per device model (`Settings.cpp`: loader
  0x1007261ec, "Searching for settings for device: %s" 0x10072a344, file
  loaded at 0x10072a398; default file 0x10072a7e8, path at 0x103252ae0).
  So **the GUI size each model downloads depends on `ALLOW_RETINA` in its
  plist** (and, with it, on its pixel size). `--fill` is only safe for
  sizes no supported model keeps: to list per model from the IPA's plists.
- **The device plists (2026-11-07):** `RealRacing3.app/res/eds/*.plist`,
  41 files, **encrypted with the `.nct` cipher** (`tools/rr3_nct.py`
  decrypts them to XML plists; that's why a text search found nothing).
  `ALLOW_RETINA` is **true in all of them except iPad 3 / iPad 4 / iPad Air 1**
  (`iPad3,1..3,4`, `iPad4,1`). Models after the iPhone X (`iPhone10,3`)
  have no file of their own; the generic `iPhone.plist` ("Unknown iPhone",
  `ALLOW_RETINA` true, `EXPECTED_SCREEN` 2436x1125, `GUI_LAYOUT_EXTENSION`
  `_960x640`) is the likely match (matching rule not traced). Android
  profiles are in the same folder (`AndroidLow` .. `AndroidUltraWide`,
  480x320 layout).
- **So which GUI size an iOS device keeps** (W/H = its pixels, landscape;
  a size is skipped only if bigger than the screen in both dimensions):
  | Device (pixels) | Keeps |
  |---|---|
  | long side >= 2048 or short >= 1536: iPhone X and later except XR/11, 12/13 mini (2340x1080), every iPad with `ALLOW_RETINA` | 2048x1536 |
  | smaller: iPhone 6/7/8 and SE 2/3 (1334x750), 6+/7+/8+ (1920x1080), XR/11 (1792x828) | **960x640** |
  | `ALLOW_RETINA` false (W=960, H=480): iPad 3/4/Air 1 | 960x640 |
  | none of the devices that run 14.0.1 | 480x320 |
  Per file, a device falls back to a smaller size only where its size is
  missing. **Consequence for `--fill`: filling 480x320 is safe on iOS**
  (as long as each filled 480x320 file has a 960x640 twin); **filling
  960x640 is not** (SE, 8, XR, 11 would get zeros).
- **Hosted (2026-11-07/08, #438):** 950 iOS packs in devel's R2 at
  `rr3/live/` (594 plain, 83 with guarded 480x320 zeros, 16 career
  `group` lists and 257 lts/quest/GUI lists with 480x320 + 960x640 zeros),
  plus 3 tutorial packs shared with Android: **953 of 1,179 iOS lists**.
  The 273 lists with 960x640 zeros were a deliberate trade: they blocked
  every device (start-up stalled at 99% on the `group` lists on an iPhone
  18 Pro; "Download all" stopped at a 404 on `quest_f1_2024`), while only
  SE/8/XR/11 read those files. **Still missing: 226 lists** (703 files at
  2048x1536, 2 of `spa_low`); "Download all" stops at the first of them.
  Upload gotcha: devel's rclone remote `r2` has `/rr3` in its endpoint, so
  the destination is `r2:` (not `r2:rr3`), with `--s3-no-check-bucket`.
- **Dry runs (2026-11-07):** `--fill gui_assets/480x320` (v1.4): 682
  lists complete, 85 with filled entries; 2 filled files had no 960x640
  twin (`group_expert_assets` / `group_master_assets`,
  `events/map/cards/{expert,master}/sprites_0.ptc.pvr.z`). With v1.5
  `--fill-guard gui_assets/960x640`: **680 of 1,179 lists complete
  (5,197.2 MB), 83 with filled entries, 3,520 entries filled**, those 2
  lists left out; 2,512 not found (960x640 1,805, 2048x1536 703, `spa_low`
  2, the 2 unguarded). Safe for every iOS device by the table above.

**Asset update not downloaded on iPhones (#401, static research 2026-11-06):**
no iOS-specific code blocks it. The update path is the same code as
Android: QueueAssetsUpdateSync 0x10067b7d4 (= 0xbe7e18, 10449/2448 mode 0),
CallbackAssetUpdatesSync 0x1016c40ec (= 0x1cd2250), md5 check vfunc
`+0x140` = 0x1016c4454 (Android `+0x188`; iOS AssetManager vtable slots are
Android's minus 0x48 from `+0xa8`), QueueAssetListDownload, Update
0x1016c7464, StartListDownload 0x1016c6624. CDN path chosen at init
(0x10013f2b8) from Info.plist `live`: `/rr3/live/`. URL builder 0x1016e28fc:
`scheme + host + ":" + port + "/" + path`, so the iPhone asks for
`//rr3/live/asset_list_updates/<md5>.txt` on the CDN host (devel's Caddy
log, not CC's).

**The cause (static, i13, 2026-11-23): a missing `/` in EA's iOS code.**
Cloudcell init 0x10013d548 sets the download folder to
`NSSearchPathForDirectoriesInDomains(NSCachesDirectory)[0]` (0x1005e091c),
`.../Library/Caches` with no trailing `/` (SetAssetsDownloadPath, AM
`+0x48` 0x1016c254c, called at 0x10013f384; its normaliser 0x1016dba38
adds none). The md5 check 0x1016c4454 then writes the update list as
`GetAssetsDownloadPath()` (`+0xe8` 0x1016cc680) + name + `.tmp`, with no
`/` (0x1016c46bc, `fopen "wb"` 0x1016c46d8):
`.../Library/Cachesasset_list_updates.txt.tmp`. LoadAssetList 0x1016c4fc8
looks for it with `+0xf0` 0x1016c3b80 as folder + `/` + name, so it logs
`Asset List not found` (0x1016c5bb4) and nothing is requested. Android's
folder is `<files>/.depot/` with the `/` (0x12a59a4, string `"/.depot/"`
0x3990f0), so the same code works there. This explains #401 on every
iPhone since i03, whatever the network, size or consent. The earlier
suspects (a failed download ahead of it, #400; downloads paused for no
Wi-Fi 0x100679c90 or consent 0x1006796a4, `CheckNetworkAvailability`
0x100681e3c; a "Connect Sandbox" tap) can hold back EA's own packs, but
not this. **Fix:** `rr3_ios_asset_path.py` v1.0 (`asset-path@v1`, option
(a), Tom 2026-11-23): the folder ends in `/` as on Android. Every user of
the folder was checked with the trailing `/`, and files already
downloaded are still found (`ios/docs/details/ios-patch-details.md`
section 60). Not tested on an iPhone. Details in #401.

**Where the iOS game may be syncing (static, 2026-11-05, unconfirmed):**
- Environments are the same as Android's (names table 0x10171f828:
  0 Live, 1 Stage, 2 Development, 3 Loadtest, 4 Sandbox, 5 ChinaLive,
  6 StageAWS). `sync` moves only Live/ChinaLive (format 0x102745edf)
  and Sandbox (0x102745eb2).
- Start-up (0x10013d7e0..0x10013d8b8, log "Cloudcell initializing with
  environment: %s" 0x1025711dd): the environment comes in as an argument
  (from 0x10071691c, `[x19+0x30]`); if it is 7 (none) the game reads
  `CloudcellEnvironment` from `Info.plist` (CFString 0x102d07ba0) and
  parses its name; **no key or an unknown name gives 2 Development**
  (`connect-dev-ss.cloudcell.com`, not moved). The IPA's `Info.plist`
  has `CloudcellEnvironment` = `live` (Tom, 2026-11-05); the lookup
  (0x101720ae0) lowers each character of both names (0x1017300ac) before
  comparing, so `live` = 0 Live, **which `sync` moves**. So the start-up
  choice is not the cause, unless the argument from 0x10071691c is not 7
  (a saved choice, e.g. the debug menu's server setting).
- `0037-connect.cloudcell.com` (0x102571565, user 0x1001437fc) is set
  through env manager `+0x38` from 0x1002bd89c, next to
  `0037-connect-stage…` (0x1002bd76c) and `UnitSave.bin`: looks like a
  save/unit-test path, not start-up (Android has the same literal
  unpatched and syncs).
- To confirm: the debug menu's `Cloudcell|Server:` line (the current
  environment), the phone log line above, or the `Info.plist` key.

**Next, in order, when iOS work resumes:**
1. Crash logs from the i01 tester (if they come): expected in the
   tt-laps cave (0x10234172c..0x102341744) or the map lookup 0x100ab75e8;
   anywhere else means a second problem.
2. ~~i02-alpha~~ built 2026-11-05: i01 + `tt-laps=best@v2` + `omp`
   (md5 `1deb8213…`, `ios/tables/builds.csv`). Needs `PRR i02-alpha` in the
   allowlist.
3. The "Sync + tag" test (#259): does CC accept the iPhone, via `(ua)` or
   `(68)`, and is its player key real or `unknown (ids …)`? If `unknown`,
   write an iOS key rule (UUID as a key type, or a ported player secret)
   before testers race.
4. iOS asset packs on devel's server (`0cd8cda971a8c380b47fe7ee11740177.bin`
   for the Audi TT, etc.), then retest `cdn`.
5. The store test (#259), then the rest.

**Left for later** (also in #299): username's live "Invalid username" line
and Settings label; the popup title assumption; `GET /time`; iOS patch-site
and cave tables.

**Mistakes made, to avoid next time:** original bytes typed by hand (twice;
`check` caught them: always take them from the binary); one header hook
placed an instruction early (caught by the byte check); one offset misread
(`#0x680` as `#0x1680`), which caused the i01 crash: compare every borrowed
offset with the game's own instruction, not with notes.

## Summary

A decrypted RR3 **14.0.1** iOS binary exists in the community, and the
Android patches port to it (most sites match Android's code, often with
fields 0x20 lower). Research issue: #299.

## What was checked (2026-11-03)

File: `RealRacing3_14.0.1_ipa.store.ipa`, 1 375 704 109 bytes, on Tom's
phone (from an IPA download site; not in the repo, never to be). Checked
in Termux with a short Python script that reads the zip without unpacking
it:

| Check | Result | Meaning |
|---|---|---|
| `Info.plist` `CFBundleShortVersionString` / `CFBundleVersion` | `14.0.1` / `14.0.1` | same version as our Android lib |
| `CFBundleExecutable` | `RealRacing3` | the main executable to patch |
| Mach-O magic | `0xfeedfacf` | thin 64-bit Mach-O (one arm64 slice, not fat) |
| `LC_ENCRYPTION_INFO(_64)` `cryptid` | `0` | **decrypted**: can be disassembled and patched |

Executable `Payload/*.app/RealRacing3` (extracted on the phone, 2026-11-03):
55 977 264 bytes, md5 `07616e0d167ff131019fb0cb305e37e5`.

Not checked yet: its load commands beyond the encryption one, whether
symbols are present.

## Other sources looked at (none usable)

- devel's server `rr3-upload.example.org/asset_zips/`:
  `MZB-RR3-IOS-BUNDLE-FOLDER.zip` (listed 1.3 GiB) and
  `MZB-RR3-IOS-CONTAINER-FOLDER.zip` (listed 5.3 GiB) both answer a 76-byte
  text instead of the file: "This file is deprecated, use one of the other
  ones specifically for your gpu". No other iOS file in any listed folder
  of `rr3-upload` or `content.example.org`.
- A Google Drive link: 404 (not shared publicly, or deleted).
- MediaFire `com.ea.realracing3.bv_14.0.1_decrypted.ipa`: behind a
  Cloudflare browser check, not reachable from a cloud session; not
  checked. May or may not be the same binary as the one above.

## Community state (Discord, as Tom relayed it)

The iOS game already runs on community assets on many iPhones (iPhone 17,
XS, XS Max confirmed; 12 mini minor visual bugs; X heavy visual bugs; 16e
boots but cannot start races; 11, XR, 8 and older not working). A "patch"
(one is 33 MB) makes the iPhone 7, 8 and 11 work; the iPhone SE 3rd gen
fails with it. What that patch changes (data files or the executable) is
unknown.

## What a port needs

1. **Patch sites found again.** Every address in
   `tables/lib-patch-sites.csv` is for the Android lib; the iOS binary is a
   different build (Mach-O, other compiler output). Each site must be
   found by code or string matching. Code caves likewise.
2. **Install.** Re-signed IPA, sideloaded (AltStore / Sideloadly with a
   7-day free certificate, TrollStore where supported, or jailbreak).
3. **Player identity.** On Android players are keyed by an Android id
   that depends on the signing key; on iOS `identifierForVendor` depends on
   the signing team. The servers need a rule for iOS.
4. **Server files** (`rr3_cc_server.py` etc.) should carry over if the
   iOS client can be pointed at our server; untested.

## First step (2026-11-03, done)

Feasibility test: Tom shared only the `RealRacing3` executable (not the
IPA), outside the repo. The first Android sites were found in it (below),
and everything after followed.

## Patch map for the iOS dev team (2026-11-03, untested)

Binary: `RealRacing3`, md5 `07616e0d167ff131019fb0cb305e37e5` (above).
`__TEXT` vmaddr 0x100000000 at file offset 0, so **file offset = address
- 0x100000000**. Any change breaks the code signature: the IPA must be
re-signed (it is anyway for sideloading). Found by matching the Android
analysis (`analysis/asset-download.md` (repo root), `analysis/debug-menu.md`);
nothing below has been run on an iPhone.

### CDN for asset downloads (= Android `rr3_cc_local.py` part `cdn`)

- String `firemonkeys.akamaized.net` at file offset **0x2745e41**, one code
  reference (0x10172da90, `GetDefaultDomain` type 1, same jump-table shape
  as Android 0x1cf0a10). It is turned into a `std::string` through
  `strlen` (0x1016cd838 -> `_strlen`), **not** a fixed 25 bytes as on
  Android. So a shorter host works too: write it NUL-terminated in place.
  Max 25 characters (the next string, `connect-dev-ss.cloudcell.com`,
  starts right after the NUL). Devel's 25-character Cloudflare name used
  on Android (b42) fits exactly.
- CDN path `/rr3/live/` at 0x257124c (code 0x10013f2ac), same as Android;
  no change needed if the server keeps Android's layout.
- Fallback assets host `0037-assets.cloudcell.com` at 0x2571288 (code
  0x10013f434) is copied as a fixed 25 bytes (`mov w2,#0x19`, as on
  Android); part `cdn` on Android leaves it alone.
- iOS-only: App Transport Security blocks plain `http`; the host must
  serve https with a valid certificate (devel's Cloudflare name does).

### Debug menu (= Android `rr3_debug_menu.py`)

Same code as Android: `GuiCheatProtector` (corner taps), gate byte
`+0x561`, password `Ironmint` (0x25a1806), cheat screen at
`manager+0x420` vtable `+0x128`, "unlocked" flag byte 0x103251cd8. On iOS
the password prompt is native (callback 0x100540d80), not JNI.

| Address | File offset | Old | New | Why |
|---|---|---|---|---|
| 0x10054146c | 0x54146c | `08845539` `ldrb w8,[x0,#0x561]` | `28008052` `mov w8,#1` | tap handler (Android 0x10e8dfc): corner taps count |
| 0x100541258 | 0x541258 | `08845539` `ldrb w8,[x0,#0x561]` | `28008052` `mov w8,#1` | open function (Android 0x10e8aa0): first gate |
| 0x100541278 | 0x541278 | `a8040036` `tbz w8,#0,0x10054130c` | `1f2003d5` `nop` | skip the password prompt |
| 0x1005412a0 | 0x5412a0 | `08845539` `ldrb w8,[x0,#0x561]` | `28008052` `mov w8,#1` | open function: second gate |

Result: three quick taps in a screen corner open the menu (the Android
behaviour, confirmed there 2026-10-12).

### Race Selector (= Android `rr3_debug_menu.py` part `race`)

Cheats getter 0x100540ec8 (Android 0x10e87c4) has 12 callers; three match
Android's race sites instruction for instruction:

| Address | Old | New | Android | Where |
|---|---|---|---|---|
| 0x10019eb84 | `d1880e94` `bl 0x100540ec8` | `20008052` `mov w0,#1` | 0xd9bfe8 | Sigma button (id 0x4f4c = 20300) show |
| 0x1002691f8 | `345f0b94` `bl 0x100540ec8` | `20008052` `mov w0,#1` | 0xdb6e20 | Sigma button, second screen |
| 0x10024a97c | `53d90b94` `bl 0x100540ec8` | `20008052` `mov w0,#1` | 0xd983b0 | DebugRaceSelectScreen: else pops all screens (0x1007a25d4) |

### Tool

`ios/tools/rr3_ios_patch.py` v1 (now split into one tool per feature, `ios/tools/README.md`), parts `cdn`, `menu`, `race`. All three
on the original gives md5 `bbb6b8e081039b4af4d1605b4db3afb9` with
`--cdn-host cdn-assets-01.example.org`.

### Not ported yet

- **Cleartext http:** on iOS this is App Transport Security in
  `Info.plist` (`NSAppTransportSecurity` / `NSAllowsArbitraryLoads`), not
  the executable. Not needed while our hosts serve https.
- **Purchase skipping:** mapped 2026-11-03, part `store` (tool v1.1);
  every site in `ios/docs/details/ios-patch-details.md` §6.
- Other Android patches: each needs its own mapping.

## First iPhone test (2026-11-03, `cdn@v1`, `menu@v1`, `race@v1`)

An iOS dev installed a clean decrypted 14.0.1 IPA with `RealRacing3`
swapped for Tom's patched file (md5 `bbb6b8e081039b4af4d1605b4db3afb9`),
re-signed by the dev. iPhone model, iOS version and install tool: not
recorded yet.

| Part | Result |
|---|---|
| start | the game starts |
| `menu` | **works**: three corner taps open the debug menu, no password |
| `race` | **works**: Sigma button shows, selector stays open |
| `cdn` | asset packs do **not** download; cause below (server side) |

So the patched file runs on iOS and the tap/gate patches behave as on
Android. `menu` and `race` count as confirmed on iOS.

### Why assets don't download: no iOS packs on the server

iOS asks for packs like Android: `/rr3/live/<list name>/<md5 of the list
.txt>.bin` (`analysis/asset-download.md` §5). The lists ship inside the
app, at `Payload/RealRacing3.app/res/asset_list_*.txt` (Android:
`files/apk/res/`). iOS lists name iOS files (texture suffixes in the
binary: `.pvr`, `.ptc.pvr.z`, `.rgb.pvr.z`), so their md5s differ, and
devel's server has packs only under the Android md5s.

Checked from Tom's phone (Termux, curl, 2026-11-03), list
`asset_list_vehicle_2012_audi_tt`:

| Platform | List md5 | `https://cdn-assets-01.example.org/rr3/live/asset_list_vehicle_2012_audi_tt/<md5>.bin` |
|---|---|---|
| Android | `94760a94a27e46f16cca9cc397ed0210` | **200** |
| iOS | `0cd8cda971a8c380b47fe7ee11740177` | **404** |

Not proven: that the iPhone sent this request. The phone log (next
section) shows a different failure first.

An Android `.bin` can't be reused under the iOS name: the iPhone would
get files its list doesn't name, and each file is md5-checked after the
download (`analysis/asset-download.md` §4).

### What the fix needs (devel's side; no patch change)

Packs for the iOS lists, served at the same path with the iOS md5s.

1. **Does devel already have them?** If devel's archive was mirrored from
   EA's CDN, iOS packs may be in it (EA served every platform from the same
   path, keyed by md5; inference, not checked). Test: look for
   `0cd8cda971a8c380b47fe7ee11740177.bin`.
2. **If not, build them** from iOS asset files. Candidate source: devel's
   deprecated `MZB-RR3-IOS-CONTAINER-FOLDER.zip` (5.3 GiB, probably an
   iPhone's downloaded assets). Open questions: the pack `.bin` format
   (`analysis/asset-download.md` open question 1), and whether the iOS
   container keeps a `.depot/` like Android.

### How to check a list from the IPA (Termux)

For any list: take its md5 from the IPA and ask the host. 200 = served,
404 = missing.

```
python - <<'X'
import zipfile, hashlib, subprocess
z = zipfile.ZipFile('/sdcard/Download/RealRacing3_14.0.1_ipa.store.ipa')
lst = 'asset_list_vehicle_2012_audi_tt'
n = [x for x in z.namelist() if x.endswith(lst + '.txt')][0]
md5 = hashlib.md5(z.read(n)).hexdigest()
url = f'https://cdn-assets-01.example.org/rr3/live/{lst}/{md5}.bin'
print(md5, subprocess.run(['curl','-s','-o','/dev/null','-w','%{http_code}','-L',url],
      capture_output=True, text=True).stdout, url)
X
```

### Phone log and network check (2026-11-03, later)

- Phone log (`Simons-iPhone`, 22:38:03): `RealRacing3(CFNetwork)` task
  failed with `NSURLErrorDomain Code=-1004` ("Could not connect to the
  server", text in Chinese), `transaction_duration_ms=0`,
  `response_status=-1`. The URL is redacted (`<private>`). No TCP
  connection, so no HTTP status: this request did **not** reach any
  server.
- Network check (22:56, iPhone browser, same phone): the Android Audi
  pack `https://cdn-assets-01.example.org/rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin`
  redirects to `rr3-assets.example.org` and offers the file. So this phone
  reaches our asset host (no WARP or VPN needed on that network).
- So the `-1004` was **not** our CDN host. Likely one of EA's dead hosts
  that iOS still uses: Cloudcell sync `0037-connect.cloudcell.com` (no iOS
  equivalent of `rr3_cc_local.py` yet) or the asset fallback
  `0037-assets.cloudcell.com` (not patched). Not proven: the URL is hidden.
- Correction to the section above: the 404 on iOS md5s is real and still
  blocks downloads, but it is not the only problem, and the first test
  didn't show the game asking for it.

Two problems, then:
1. No iOS packs on the server (404 on the iOS list md5s): devel.
2. Requests to EA's hosts fail. Fix mapped 2026-11-03: parts `sync` and
   `fallback` (tool v1.2, `ios/docs/details/ios-patch-details.md` §7).
   App Transport Security: the IPA already has `NSAllowsArbitraryLoads:
   True` (checked 2026-11-03), so plain-http sync is allowed. Open: `GET /time`.

To see the hidden URL: Apple's private-data logging profile
(`Enable-Private-Data` for `com.apple.system.logging`), or the game's own
log lines (process `RealRacing3`, not `(CFNetwork)`) around the failure.

### Needed next (to record when known)

- The tester's iPhone model, iOS version and install tool.
- What the screen showed when the pack failed (error, nothing, stalled),
  and whether the game then tried the fallback (on Android: 12 tries, then
  `Reverting to Cloudcell server`). The iOS fallback host
  `0037-assets.cloudcell.com` is not patched.
- A server log line or the phone log for one failed download.
- devel's answer to question 1 above.
