# PRR tile: the main-menu NFS tile becomes ours (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The home screen always shows EA's cross-promotion tile **"NEED FOR SPEED
NO LIMITS / INSTALL NOW"**, next to the Season card and above the Weekly
Time Trial card. It is built into the game: no server answer or data list
chooses it ([analysis/nfs-promo-tile.md](../analysis/nfs-promo-tile.md)).
In the develified game:
- the **first tap** gives a one-time 50 gold (the "EARN 50 IN RR3" ribbon
  over the top of the picture);
- **every tap** opens a fixed Need for Speed page in the Play Store.

Issue #1141 makes it a Project Resurrection tile, in two independent parts:

| Part | What it changes | How it reaches players |
|---|---|---|
| **Link**: `tools/rr3_prr_tile.py` **v1** (`prr-tile@v1`) | A tap opens **`https://site.example.org`** in the phone's browser. No 50 gold, ribbon always hidden | Lib patch: only builds that carry it |
| **Picture**: `tools/rr3_prr_tile_data.py` **v4** (v3's sheets plus the iPhones' index `sprites.ios.atlas`) | Our **P:R emblem** coloured as the site's header logo (blue `#0067fe` box, orange `#ff6720` "P") on pitch black, moved up, with **"PRR WEBSITE"** at the bottom right ("PRR" orange, "WEBSITE" white, in the game's tile font) instead of the NFS art; the ribbon removed. v2 (`--version 2`): no text, on the site's `#2c2d2d`. v1 (`--version 1`): v2's emblem in white `#fbfbfb` | Asset update (`rr3_cc_server.py --asset-update`): every build, no new build. iPhones: `--asset-update-ios`, builds with `asset-path` |

Decided by Tom (2026-11-26):
- drop the reward;
- open the site in the phone's browser, plain site URL (no redirect path,
  so changing the target later needs a new tool version and a build);
- only the P:R emblem, not the "Project: Resurrection" text;
- white on dark, in the site's colours (v1); then "the colors we have on
  our site" (v2): the blue and orange of the site's header logo
  (`/assets/PRLogo.png`);
- v3: the emblem a bit higher, the text "PRR WEBSITE" at the bottom right
  in the Weekly Time Trial tile's font, a pitch black background, no
  underline and no version number. A baked number would show one
  build to everyone, since the asset update is the same for all builds.

With only the picture, a tap on a build without the patch still opens the
NFS page. With only the patch, the NFS art opens our site.

## Use

Link (lib):
```
python3 tools/rr3_prr_tile.py check LIB
python3 tools/rr3_prr_tile.py patch IN OUT          # IN may be .gz
python3 tools/rr3_prr_tile.py patch IN OUT --restore
```
`check` says develified, patched v1 (with the URL it opens), or refuses
an unexpected library. `rr3_build.py patches` lists it as `prr-tile@v1`.

**Another URL** (#1354, for your own servers): `patch IN OUT --url URL`,
http(s), at most 27 characters (the stub's 28-byte slot). The default
output is unchanged, so it is still `prr-tile@v1`; another URL is
listed as `prr-tile@v1 url=URL` (#1358). [repoint.md](repoint.md)
sets it with the other hosts; bytes in [details/repoint-details.md](details/repoint-details.md).

Picture (asset update):
```
python3 tools/rr3_prr_tile_data.py build DIR [--png]   # DIR = CC's --asset-update folder
python3 tools/rr3_prr_tile_data.py check DIR
python3 tools/rr3_prr_tile_data.py build DIR --version 3   # v3: the 4 Android files only
python3 tools/rr3_prr_tile_data.py build DIR --version 2   # v2, or 1 (white)
```
It writes 6 files under `gui_assets/{960x640,2048x1536}/common/maintainance/`
(v1-v3: 4, without `sprites.ios.atlas`):

| File | v4 / v3 md5 (default) | v2 md5 | v1 md5 (white) |
|---|---|---|---|
| `960x640/…/sprites_0.rgb.pvr.z` | `2c6d048f00c821429f98649291c7c371` (191,288 bytes) | `706079e1e15e2fb6e575b53c10b41b4b` (188,267) | `41b732488403f25a2d045c62a0a7749e` (188,382) |
| `960x640/…/sprites.android.atlas` | `e85ca8af20942af1d1986cb2ff5fb7be` (EA's, unchanged) | same | same |
| `960x640/…/sprites.ios.atlas` (v4) | `e85ca8af20942af1d1986cb2ff5fb7be` (EA's index: its `texture_formats` is `".rgb.pvr"`, the same on iOS) | – | – |
| `2048x1536/…/sprites_0.rgb.pvr.z` | `cea12fc78bc53f88247e6da0488c123e` (602,776 bytes) | `22d4c0609850e63aabdf79d5e2202b0f` (595,704) | `bb5016ee91e6f294e6bf59a11ba719ad` (596,249) |
| `2048x1536/…/sprites.android.atlas` | `5adb9f4a17bc1fea48fb00306e4d168f` (EA's, unchanged) | same | same |
| `2048x1536/…/sprites.ios.atlas` (v4) | `5adb9f4a17bc1fea48fb00306e4d168f` (the same) | – | – |

v3 needs the game's font `game/fonts/ConduitITCPro-Bold.otf` (md5
`f8d98c99…`, from Tom's phone); the tool refuses any other.

The sheets are uncompressed (`.rgb`), so they are the same on every GPU.
The md5s are from cairosvg 2.9.1 and Pillow 13.0.0 (which also draws v3's text). Another cairosvg may
render the emblem's edges differently. In that case `tools/tests/rr3_prr_tile_data_test.py`
says so, and its other checks still apply.

To serve the picture, copy the files into CC's `--asset-update` folder,
and all 6 into the `--asset-update-ios` folder for iPhones (iPhones read
`sprites.ios.atlas`; an Android phone never reads it, so the same 6 can
serve both).
That is a server change for the deploy coordinator; it is not done in
this PR.

## Status

Link v1 and pictures v1, v2 and v3 written 2026-11-26; data v4 (the iOS index) the same day, not tested on an iPhone. Emulator check `tools/tests/rr3_prr_tile_test.py`
(needs unicorn) and data check `tools/tests/rr3_prr_tile_data_test.py`
(needs cairosvg, svgpathtools, Pillow). In no build, not on the server.

**Picture v1 works in game, 960x640** (Tom, 2026-11-26). He copied the
960x640 sheet (`41b73248…`) by hand into his phone's
`.depot/gui_assets/960x640/common/maintainance/`. The home tile then
showed the white P:R emblem on dark grey with no ribbon. Copied
with `rish`, the file was owned `2000 2000`, and the game read it anyway.
A tap still opened the NFS No Limits Play Store page, as expected: his
build has no `prr-tile@v1`.

**Picture v1 at 2048x1536 works in game too** (Tom, 2026-11-26, same phone). He added a
new `gui_assets/2048x1536/common/maintainance/` folder with only our two
files (sheet `bb5016ee…`, atlas `5adb9f4a…`, group `1078`), which is what
the asset update would give a 960x640 phone with a large screen:
- the tile showed the same emblem, a bit sharper, so the game picked
  2048x1536 for this atlas;
- every other menu looked normal, so a 2048x1536 folder holding one atlas
  doesn't change the rest of the GUI;
- after a game start the folder still held only our 2 files, so the
  game's start-up GUI list downloads didn't add EA's 2048x1536 art or
  overwrite our sheet.

**Picture v2 works in game** (Tom, 2026-11-26, same phone, both v2 sheets
`706079e1…` and `22d4c060…` copied by hand). The tile showed the blue box
with the orange "P" on dark grey, like the site's logo. Tom: "Perfect".

**Picture v3 works in game** (Tom, 2026-11-26, same phone, v3 sheets
`2c6d048f…` and `cea12fc7…` copied by hand). The tile shows the emblem
higher on pitch black, with "PRR WEBSITE" at the bottom right in the same
font as the Weekly Time Trial card below it.

**Not tested in game yet:**
- the link (`prr-tile@v1`), which needs a build that carries it;
- delivery through CC's asset update.

To test:
- **Picture:** the 4 files on the phone (or through the asset update),
  then the home screen shows the emblem in the tile and no ribbon;
  2048x1536 phones and 960x640 phones both.
- **Link:** a build with `prr-tile@v1`; tap the tile: the browser opens
  `site.example.org`, no 50 gold is credited, the game stays on the home
  screen.

Details: [details/prr-tile-details.md](details/prr-tile-details.md).
