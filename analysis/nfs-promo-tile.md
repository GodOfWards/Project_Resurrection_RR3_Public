# Main-menu NFS No Limits tile: where it comes from, what a tap does, how to make it ours

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1141. Research for Tom (2026-11-26). Goal: the home-screen tile "NEED FOR SPEED
NO LIMITS / INSTALL NOW" (next to the Season card, above the Weekly Time
Trial card) becomes a Project Resurrection tile: our logo, and a tap opens
`https://site.example.org`. Static reading of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched, nothing tested in
game. Related: `analysis/update-required.md` §4 and §9 (the Java
`Platform` methods), `docs/update-link.md` (the same "open a URL in the
phone's browser" call), `analysis/asset-download.md` §9 (GPU variants).

## Short answer

| Question | Answer |
|---|---|
| Where does the tile come from? | **Hard-wired in the lib.** The main menu's `BannerManager` always puts banner type 10, class `NFSCrossPromotion`, in its first slot. No server sync, no `events.dat`, and not `custom_menu_tiles.bin` |
| Is it a list of promos? | No. The game has only this one NFS tile |
| What does a tap do? | The first tap credits a one-time reward (marked with tutorial tip 161). Every tap then calls Java `Platform.RedirectToPlayStore()`, which opens a fixed Need for Speed Play Store page through `Platform.openURL` |
| Can the server change the target? | **No.** Neither the banner type nor the Java URL reads anything from the server or the data |
| Can an asset update change the image? | **Yes, with no build.** The picture is the sprite `nfs_ad.png` of the atlas `common/maintainance`, an uncompressed `.rgb.pvr.z` sheet per GUI size. That is three files, the same on every GPU (§4) |
| Can a lib patch change the target? | Yes. The patch is in the tile's own tap handler, and it overlaps no other tool (`rr3_patch_sites.py find`: free) |

## 1. Where the tile comes from

- **Main-menu banner slots.** `BannerManager` (`BannerManager.cpp`). Its
  pick function **0xa1434c** fills a three-slot descriptor (0x18 bytes per
  slot: type, then data). The refresh code 0xa145fc (called from the main
  menu screen at 0xdad51c) rebuilds the slots when the pick changes
  (0xa13cbc).
- **Slot 0** (0xa143b4..0xa143f4):

  ```
  x9 = [GOT 0x1f6df68]            ; MTXOfferManager singleton (0x1f96c50)
  if x9 != 0: type = 10           ; NFS ad
  else:       type = 0x118a980() ? 1 : 5
  ```

  `MTXOfferManager` is created on first use during game set-up
  (0xd0ff48 → 0x10b11ec → 0xa5ddc8, which stores itself in 0x1f96c50).
  It is never removed while the game runs, so **slot 0 is always type 10**
  on the main menu.
- **Type switch** 0xa14084 (byte table 0x4a41c9, base 0xa14028). Types
  1..10 are, in order:

  | Type | Code | Banner |
  |---|---|---|
  | 1 | 0xa141e0 | 0xa63a90 (not read) |
  | 2 | 0xa14200 | 0xe06070 (by id; not read) |
  | 3 | 0xa1419c | `OnlineMultiplayerBanner` (`OnlineMultiplayerBanner_foursquare.xml`) |
  | 4 | 0xa141cc | MTX offer tile (0xa5782c) |
  | 5, 6 | 0xa140ac | Career / Motorsports banner |
  | 7 | 0xa14218 | Garage (`GarageBanner_foursquare.xml`) |
  | 8 | 0xa141b4 | `NativeSponsorshipAdBanner` (Google native ad, `NativeSponsorshipAd_foursquare.xml`) |
  | 9 | 0xa1427c | 0xa00810 (not read) |
  | **10** | **0xa14028** | **`NFSCrossPromotion`**, new 0x280-byte object, ctor **0xa5f174** |

  Every banner also gets `Main_menu_foursquare_shadow.xml`.
- **`NFSCrossPromotion`** (typeinfo 0x1e2c898, name `17NFSCrossPromotion`;
  vtable from GOT 0x1f6e4c8, address point 0x1e2c678):
  - ctor 0xa5f174: banner type 10 at +0x260, then loads the layout
    **`early_access_track/nfs_ad.xml`** (string 0x45912c) through 0x106966c.
  - vtable +0x1d0 = **0xa5f280** (after layout): finds the child
    **`IMG_NFS_AD_TAG`** (0x3d1f77) → +0x268, and reads tutorial tip
    **161** (0xa1, 0x152c25c on Character+0x478) → +0x270. If the tip is
    set, it hides the tag (0x10bd714 = SetVisible(false)). 0x10bd714 reads
    the widget without a null check (`ldr w8, [x0, #0x208]`), so **a
    replacement layout must keep an element named `IMG_NFS_AD_TAG`**, or
    the menu crashes once tip 161 is set.
  - vtable +0x1f0 = **0xa5f2f8** (OnGuiEvent; thunk 0xa5f568 from the
    listener base at +0x240): see §2.

### Ruled out

- `custom_menu_tiles.bin.nct` (`cmti`, `CustomMenuTileManager`,
  0xa58d3c): data-driven tiles with start/end time, `Layout XML` and
  `Deep Link` (debug dump 0xa58df4, called from 0x13b0af0). This is a real
  data path. The NFS tile does not use it, because the banner switch never
  reads it for slot 0.
- `common/editorial_slideout_nfsnl_horizontal.png` (0x3b19de): one of four
  images (Speed Hunters, Porsche, NFS NL, RRTV) in a table at 0x1e91468,
  picked by an index 1..4 at 0xedf508/0xedf568. Not used by
  `NFSCrossPromotion`; its owner was not traced.
- `MainMenuPromotional` (`MainMenuPromotional.xml`): a Race Now / Party
  Play card, not this tile.
- GluMarketing "CrossPromo V2" strings (0x165xxxx..0x168xxxx): the Glu SDK's
  own cross-promo, not reached from this tile.

## 2. What a tap does (0xa5f2f8)

1. Ignores everything except the button id **0x6914533d** (event type 1).
2. If +0x270 is 0 (tip 161 not set yet), the first-tap reward runs
   (0xa5f378..0xa5f520): it builds a `"DenominationQuantity"` value with 50
   (0x996ffc), credits the wallet through **0x152bdcc(Character+0x478, …,
   2, 3)** (currency type 2, source 3, as in `docs/details/skip-tutorial-details.md`),
   sends analytics (0xb5741c / 0x9926c4), pushes a popup object (0x3e0
   bytes, 0x150a8c4), sets tip 161 (0x152c1c8), hides `IMG_NFS_AD_TAG` and
   sets +0x270 = 1. The exact amount and currency were not confirmed.
3. Always: **0xa5f524..0xa5f530**

   ```
   a5f524  adrp x8, 0x1f6d000
   a5f528  ldr  x8, [x8, #0x5a8]      ; Android Platform bridge
   a5f52c  ldr  x0, [x8]
   a5f530  bl   0x12ba8b4             ; Platform.RedirectToPlayStore()
   ```

   0x12ba8b4 gets the JNIEnv (0x12b5d10), then calls the method id at
   bridge+0x298 on bridge+0x18 (0xba7704), then `ExceptionCheck`
   (JNIEnv +0x720). The method id at +0x298 is bound at 0x12b6f38..0x12b6f4c
   to **`RedirectToPlayStore`** of `com/firemint/realracing/Platform`.
   `analysis/update-required.md` §9 (dex reading) says that method "opens a
   fixed Need for Speed Play page through `Platform.openURL`". Nothing
   comes from the server.

## 3. Changing the target: lib patch (design)

There is no data-only way. Two options:

- **A (recommended), in place, no cave.** Overwrite the first-tap reward
  block (dead once the tile is ours) with a stub that opens our URL, and
  skip to the function's exit:

  ```
  a5f370  adr  x9, url
  a5f374  mov  x8, #0x31              ; libc++ long string, cap | 1
  a5f378  mov  x10, #<len>
  a5f37c  stp  x8, x10, [sp, #0x10]
  a5f380  str  x9, [sp, #0x20]
  a5f384  add  x0, sp, #0x10
  a5f388  bl   0x1cbc61c              ; open in the phone's browser (copies)
  a5f38c  b    0xa5f534               ; skip RedirectToPlayStore, epilogue
  a5f390  url, NUL-padded to a word
  ```

  sp+0x10..0x28 are free here: they are the reward block's own locals,
  and the frame is 0x120 bytes. 0x1cbc61c is the call that
  `rr3_update_link.py` and `rr3_community.py` already use. Effect: no NFS
  reward and no Play Store; every tap opens our page. One word more,
  **0xa5f2d0** `tbz w0, #0, 0xa5f2e8` → `nop`, always hides
  `IMG_NFS_AD_TAG`. Without it, players who never tapped the NFS tile keep
  seeing the tag, because the reward block that hid it is gone.
  About 16 words, all inside 0xa5f2d0..0xa5f3b0.
- **B, keep the reward.** Change only `bl 0x12ba8b4` at 0xa5f530 to
  `bl <cave>`, with a stub like `update_link` (about 16 words with the URL).
  Free caves today: 0x1151a50..0x1151cf0 (672 bytes) or 0x987e38..0x988000
  (456 bytes) (`rr3_patch_sites.py caves`). This uses scarce cave space
  for an EA reward that means nothing on our servers.

`rr3_patch_sites.py find 0xa5f2f8 0xa5f570` and `find 0xa14000 0xa14600`:
**free** (2026-11-26, main 73f4d7e).

**Browser.** Use the phone's browser (0x1cbc61c), as Update Now (#783)
and the Community links do:
- the public site is an ordinary site;
- the call is already proven from a menu tap (Community);
- the player's own browser keeps its login.

The in-game browser (`docs/prr-login.md`) is worth it only to open the
site logged in. Settings › PRR Friends / Login already does that, and
copying its HMAC code here would tie two tools together.

**URL.** Like `/update` (#783), point the tile at a redirect path on the
site, for example `https://site.example.org/tile`, so the target can move
without a new build. Tom and devel decide this. The redirect must exist
before a build with the patch ships.

## 4. Changing the image: asset update (no build)

**Layout, from Tom's phone (2026-11-26).** `.depot/gui/processed/early_access_track/nfs_ad.gui`
is 2,980 bytes, file md5 `5e398decb04ae3d2c5e1162a103f2814`, the same as
the cache list. It is RC4 with the `.nct` key (`analysis/gui-format.md`);
decrypted it is plain XML, 512 x 512 design size:

```
nfs_ad (id 33822)
  GuiFillRect (black, full size)
    GuiButton id 1762939709 = 0x6914533d, "BTN_NFS_AD", full size
      Appearance_OFF
        GuiImageWithColor "IMG_NFS_AD"     image common\maintainance\nfs_ad.png
                                           STRETCHED_ASPECT, best_fit, full size
          GuiImageWithColor "IMG_NFS_AD_TAG" image common\maintainance\nfs_ad_tag.png
                                           full width, top 0.396484 of the height
  GuiImageWithColor (common/frame_1px.png, white border)
```

- The **whole tile is the button** (0x6914533d, as the handler expects).
- **"INSTALL NOW ›" is part of the picture.** The layout has no text or
  widget for it.
- `IMG_NFS_AD_TAG` is a second picture over the top 40 % (probably the
  reward badge: "EARN 50 [gold] IN RR3", see below).

**The images.** Both are sprites of the atlas `common/maintainance`, one
per GUI size, in the shipped cache list (`asset_list_base.txtCache.txt`):

| File | md5 (cache list) |
|---|---|
| `/gui_assets/2048x1536/common/maintainance/sprites.android.atlas` | `24b707fafafcfa1fc53f1eb0dd8067d3` |
| `/gui_assets/2048x1536/common/maintainance/sprites_0.rgb.pvr.z` | `1ec59b52fcb4bcad76dfd259b43cf93c` |
| `/gui_assets/960x640/common/maintainance/sprites.android.atlas` | `a3969cecc6b189828b4862f22925a672` |
| `/gui_assets/960x640/common/maintainance/sprites_0.rgb.pvr.z` | `65063ad11fc02c1674e09ef674a10661` |
| `/gui_assets/480x320/common/maintainance/sprites.android.atlas` | `c7b80e3aba736d30df984ae30896d9b2` |
| `/gui_assets/480x320/common/maintainance/sprites_0.rgb.pvr.z` | `2281d61cb15c4d6749019f1043f3c224` |

**The 960x640 sheet, from Tom's phone (2026-11-26).** The sheet's md5
`65063ad1…` matches the cache list. The `.atlas` on the phone is
`e85ca8af…`, not the list's `a3969cec…` (not checked why). It is stored in
`game/gui/nfs-tile/` with PNG cut-outs. The atlas holds three images on one
976 x 512 RGBA8888 sheet:

| Sprite | Size | At | What it shows |
|---|---|---|---|
| `nfs_ad.png` | 512 x 512 | 0, 0 | the NFS No Limits art with "INSTALL NOW ›" |
| `nfs_ad_tag.png` | 208 x 174 | 512, 301 | blue corner ribbon **"EARN 50 [gold coin] IN RR3"**: the first-tap reward (§2), shown until tip 161 is set |
| `under_maintainance_bg.png` | 464 x 301 | 512, 0 | the "under maintenance" art (crew member, hazard stripes, Porsche). not named in the lib or the 8 early-access layouts; probably another layout's (not searched). **Keep it unchanged** |

The sheet format is the one in `game/gui/omp-2018/README.md`:
- a 4-byte LE prefix holding the unpacked size;
- then zlib;
- then PVR v2 with a 52-byte header, `PVR!` at +44, flags 0x10012
  (RGBA8888, flipped), 512 high x 976 wide, stored bottom-up.

**`.rgb.pvr.z`: uncompressed, the same file on every GPU.** So there is
one sheet per GUI size and no `.etc`/`.atc`/`.dxt`/`.ptc` variants
(`analysis/asset-download.md` §9.2: `.rgb` is always kept). The game uses
the largest `gui_assets` folder on disk that fits the screen (#924), so
all three sizes need replacing.

Two routes, both through the 10449 asset update:
1. **Repaint the sprite (recommended).** Redraw the `nfs_ad.png` area of
   each of the three `sprites_0.rgb.pvr.z` sheets with our logo, keeping
   the atlas index unchanged. Also blank `nfs_ad_tag.png`. The handler
   still needs an element named `IMG_NFS_AD_TAG`, but its picture can be
   empty. This replaces 3 files, each with its new md5 in our update's
   list. The `maintainance` atlas also holds other sprites (not looked at
   yet); they stay as they are. Format: the same as the `social` atlas in
   `docs/details/community-screen-details.md` (4-byte prefix, zlib,
   PVR v2, RGBA8888).
2. **Replace `nfs_ad.gui`** with our own layout pointing at a new atlas.
   This is more files, so only worth it if the tile needs a new look
   (text, several images). It must keep button id 0x6914533d and an
   element named `IMG_NFS_AD_TAG` (§1).

The image and the link are independent. With only the new image, a tap
still opens the NFS page. With only the patch, the NFS art opens our site.

## Decided (Tom, 2026-11-26)

1. **Drop the 50-gold first-tap reward:** option A (in place, no cave), `rr3_prr_tile.py` v1.
2. **Phone browser.**
3. **URL: plain `https://site.example.org`** (24 characters). No redirect
   path, so the target is fixed in the lib.
4. **Logo: only the P:R emblem**, not the "Project: Resurrection" text.
   - It is subpaths 32, 33, 20, 21, 0 and 1 of `tools/prr-logo.svg`
     (one path, `fill-rule: evenodd`), box x 4..288.4, y 4..173.9.
   - Drawn at 1024 x 1024 (2048x1536) and 512 x 512 (960x640).
   - The ribbon area is transparent at both sizes.


## Implemented (2026-11-26)

- Lib: `tools/rr3_prr_tile.py` v1 (`prr-tile@v1`), option A as designed in §3, with the plain URL
  (stub 0xa5f370..0xa5f3ac, `nop` at 0xa5f2d0).
- Picture: `tools/rr3_prr_tile_data.py` v1 (the emblem in the site's colours over `nfs_ad.png`, the
  ribbon transparent, both GUI sizes, each with its `.atlas`).
- Guide: [docs/prr-tile.md](../docs/prr-tile.md).
- **Picture tested in game (960x640, Tom, 2026-11-26, sheet copied by hand): the tile shows the emblem, no ribbon.** The tap still opened the NFS Play page (no `prr-tile@v1` in that build, as expected). 2048x1536 also works (a new folder with only this atlas: the emblem shows sharper, other menus normal, nothing downloaded over it). Link and asset-update delivery: not tested yet.

## Still to check

- **2048x1536: found** in devel's `com.ea.games.r3_row_mali-alternate-001.zip`
  (read with HTTP Range requests; sheet md5 `1ec59b52…` = cache list). It is
  the same layout at twice the size: 1951 x 1024 sheet, `nfs_ad.png` 1024 x 1024 at 0,0,
  `nfs_ad_tag.png` 416 x 348 at 1024,601, `under_maintainance_bg.png`
  927 x 601 at 1024,0. Stored in `game/gui/nfs-tile/`.
- **480x320: not found.** It is not on Tom's phone and not in
  `com.ea.games.r3_row_mali.zip`. The cache list names it (`2281d61c…`), but
  no known data has it. The lib uses the largest `gui_assets` folder on
  disk that fits the screen (#924), so phones with the 960x640 or
  2048x1536 data never read 480x320. Proposal: replace only 960x640 and
  2048x1536. Supply 480x320 only if a player with that folder turns up.
- The asset list that carries `common/maintainance`. On Tom's phone, only
  the cache list (`asset_list_base.txtCache.txt`) names it, so it most
  likely came with the data zip, not an update list. Our asset update
  still has to list it (`analysis/asset-download.md`).
- The first-tap reward's exact amount and currency (moot with option A).
- In game: that 0x1cbc61c opens the browser from this handler (same thread
  as the Community buttons, expected).
