# PRR tile (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../prr-tile.md](../prr-tile.md). Research:
[analysis/nfs-promo-tile.md](../../analysis/nfs-promo-tile.md). Issue #1141.
Tools `tools/rr3_prr_tile.py` v1 (code `tools/asm/rr3_prr_tile.s`, check
`tools/tests/rr3_prr_tile_test.py`) and `tools/rr3_prr_tile_data.py` v4
(check `tools/tests/rr3_prr_tile_data_test.py`). develified lib only (md5
`0e8cc145…`, one APK for every GPU).

## 1. What the game does

- The main menu's `BannerManager` (pick 0xa1434c) always puts banner type
  10 in its first slot, because the `MTXOfferManager` singleton always
  exists. Type 10 is class `NFSCrossPromotion` (ctor 0xa5f174), layout
  `early_access_track/nfs_ad.xml`.
- Layout: a full-size button `BTN_NFS_AD` (id 1762939709 = 0x6914533d),
  with the image `IMG_NFS_AD` = `common\maintainance\nfs_ad.png` and, over
  its top 40 %, `IMG_NFS_AD_TAG` = `common\maintainance\nfs_ad_tag.png`
  (the "EARN 50 [gold] IN RR3" ribbon).
- Layout hook 0xa5f280 (vtable +0x1d0): finds `IMG_NFS_AD_TAG` (→ +0x268),
  reads tutorial tip 161 (→ +0x270) and hides the ribbon only when the tip
  is set (`tbz w0, #0, 0xa5f2e8` at **0xa5f2d0**).
- Tap handler 0xa5f2f8 (vtable +0x1f0), after the button check:
  - 0xa5f370..0xa5f520, only while +0x270 is 0: the reward. It builds the
    50 gold (0x996ffc, 0x152bdcc on Character+0x478), sends analytics,
    shows a popup, sets tip 161, hides the ribbon and sets +0x270 = 1.
  - 0xa5f524..0xa5f530, always: `bl 0x12ba8b4` = Java
    `Platform.RedirectToPlayStore()`, a fixed NFS Play page.
  - 0xa5f534: exit (stack-guard check, register restore, `ret`).

## 2. Changed bytes (`prr-tile@v1`)

| Address | Develified | v1 |
|---|---|---|
| 0xa5f2d0 | `0x360000C0` `tbz w0, #0, 0xa5f2e8` | `0xD503201F` `nop` |
| 0xa5f370..0xa5f3ac | the reward block's first 15 words | `prr_tile` + URL (below) |

In place, no code cave. Nothing outside the handler branches into
0xa5f2d0..0xa5f3b0. The only branches into that area are the handler's
own entry thunk (0xa5f56c → 0xa5f2f8) and the replaced `tbz`. The reward
block's other words (0xa5f3ac..0xa5f520) and `bl 0x12ba8b4` stay in the
file but are never reached. `rr3_patch_sites.py check`: no overlaps.

## 3. `prr_tile` (0xa5f370)

```
a5f370  adr  x9, url                  ; 0xa5f390
a5f374  mov  x8, #0x21                ; libc++ long string: cap 32 | 1
a5f378  mov  x10, #0x18               ; size 24
a5f37c  stp  x8, x10, [sp, #0x10]
a5f380  str  x9, [sp, #0x20]          ; data = url
a5f384  add  x0, sp, #0x10
a5f388  bl   0x1cbc61c                ; open in the phone's browser (copies the string)
a5f38c  b    0xa5f534                 ; the handler's exit, past RedirectToPlayStore
a5f390  "https://site.example.org\0", zero-padded to 0xa5f3ac
```

sp+0x10..0x28 belong to the reward block's locals in the handler's 0x120-byte
frame. Only x0 and x8..x10 are written before the call. x19..x29 hold
what the handler set (x23 = the thread pointer for the stack guard), so the exit
path is the develified one. 0x1cbc61c is the call `rr3_update_link.py`
and `rr3_community.py` use (same string layout). There is no connection
check: offline, the browser shows its own error.

## 4. The picture (`rr3_prr_tile_data.py` v4 = v3's sheets + the iOS index; v2, v1 white)

Atlas `common/maintainance`: `sprites.android.atlas` (index) and
`sprites_0.rgb.pvr.z` (sheet). The sheet has a 4-byte little-endian
unpacked size, then zlib, then a PVR v2 texture (52-byte header, `PVR!` at
+44, flags 0x10012 = RGBA8888), stored bottom-up.

| GUI size | Sheet | `nfs_ad.png` | `nfs_ad_tag.png` | `under_maintainance_bg.png` | EA's sheet md5 |
|---|---|---|---|---|---|
| 960x640 | 976 x 512 | 512² at 0,0 | 208 x 174 at 512,301 | 464 x 301 at 512,0 | `65063ad1…` (Tom's phone) |
| 2048x1536 | 1951 x 1024 | 1024² at 0,0 | 416 x 348 at 1024,601 | 927 x 601 at 1024,0 | `1ec59b52…` (devel's `mali-alternate-001` zip) |

Both match the game's cache list. 480x320 is in no data we have, and the
loader never reaches it while a larger folder fits.

The build:
1. The emblem is subpaths 32, 33, 20, 21, 0 and 1 of `tools/prr-logo.svg`
   (one path, `fill-rule: evenodd`), box x 4..288.4, y 4..173.9: the P:R
   box without the text.
2. A square SVG the size of `nfs_ad.png` is filled with `#2c2d2d` (the
   site's `body` background in `assets/main.css`). The emblem is scaled
   to 80 % of the width and centred, and cairosvg renders it at that size.
   - **v2** (default) is coloured like the site's header logo
     `/assets/PRLogo.png` (1059 x 170, only `#0067fe` and `#ff6720`).
     The evenodd emblem is drawn in blue `#0067fe`: frame, box, colon
     dots. In that shape the "P" is a hole, so subpaths 20 and 21 (the P
     and its counter, evenodd) are drawn on top in orange `#ff6720`. The
     "R" and the gaps stay transparent, showing the background, as in the
     site logo.
   - **v1** (`--version 1`): the whole evenodd emblem in `#fbfbfb` (the
     site's text colour).
   - **v3** (default) is v2 with these changes:
     - the background is `#000000`;
     - the emblem sits 110/1024 of the tile higher;
     - Pillow draws "PRR " in `#ff6720` and "WEBSITE" in `#fbfbfb`, in
       `game/fonts/ConduitITCPro-Bold.otf` (md5 `f8d98c99…`, the font of
       "WEEKLY TIME TRIAL"). Size 12 % of the tile, right edge at 89 %,
       baseline at 86 % (`anchor="ls"`).
3. It is pasted over `nfs_ad.png`. `nfs_ad_tag.png` becomes `(0, 0, 0, 0)`,
   which keeps the ribbon gone on builds without the lib patch.
4. Everything else is EA's, pixel for pixel. The tool asserts this for
   the maintenance art, and the test checks every pixel.
5. The sheet is written back with EA's 52-byte header, flipped, and zlib
   level 9 with the new size prefix. The `.atlas` is EA's, copied
   unchanged (`ver="0"` and its hashes as they are).

**v4** (default; 2026-11-26, the iOS port of #1141) writes v3's two sheets
unchanged and, beside each `sprites.android.atlas`, a
**`sprites.ios.atlas`**: the index iPhones read. The two differ only in
`texture_formats` (Android `".ptc.pvr .atc.dds .dxt.dds .etc.dds"`, iOS
`".ptc.pvr"`; `ios/tools/rr3_ios_packs.py`'s rule). EA's tile index says
`".rgb.pvr"`, so the iOS file is EA's index byte for byte (md5
`e85ca8af…` at 960x640, `5adb9f4a…` at 2048x1536); the tool refuses an
index in any other format. iPhones keep 2048x1536 (or 960x640), the two
sizes built. They get the files only through the asset update, which needs
an iOS build with `asset-path` (`ios/tools/rr3_ios_asset_path.py`) and the
six files in CC's `--asset-update-ios` folder (section 73.1 of
`ios/docs/details/ios-patch-details.md`). `--version 3` writes the four
Android files only.

Both sizes ship with their `.atlas`. The GUI loader (0x10f8cf8) lists the
`gui_assets/<W>x<H>` folders on disk, largest first, and uses the first
atlas that loads (analysis/asset-zips.md). A phone with 960x640 data
whose screen fits 2048x1536 may download the 2048x1536 files from the
asset update. With the index next to the sheet, that folder loads
correctly instead of being half there.

## 5. Tests

- `tools/tests/rr3_prr_tile_test.py` (unicorn):
  - the stub matches the `.s` file;
  - only the two sites change;
  - `contents()` and `check` work;
  - the handler (develified, reward not taken): reaches the reward;
  - the handler (develified, reward taken): reaches `RedirectToPlayStore`;
  - the handler (patched, both cases): calls 0x1cbc61c with the URL
    string, never the reward or `RedirectToPlayStore`, and returns with
    sp and x19..x29 unchanged and the stack guard passing;
  - another button id: nothing is called;
  - layout hook: develified hides the ribbon only when tip 161 is set,
    patched always;
  - gzip output, refusal of unexpected bytes, and `--restore` byte for byte.
- `tools/tests/rr3_prr_tile_data_test.py`:
  - `build` and `check` agree;
  - the sheets decode with EA's header and size;
  - the tile's corners are the background, and the emblem's white is present;
  - the ribbon area is all transparent;
  - every other pixel is EA's;
  - the atlases are unchanged;
  - the md5s match those in [../prr-tile.md](../prr-tile.md).

## 6. Not known yet

- That 0x1cbc61c opens the browser from this handler. It does from the
  Community screen, and the same thread is expected.
- That the game reads a replaced `common/maintainance` sheet from the asset
  update. Today the atlas comes with the data zip and is in no update list.
  The atlas's per-image `hash` values are kept as they were and are not
  known to be checked.
