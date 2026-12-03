# Our logo on the start-up screens (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every step and every changed byte of the start-up screen change. Summary:
[splash-logo.md](../splash-logo.md). Research (lib code, layouts, load
order): [analysis/splash-screen.md](../../analysis/splash-screen.md). Issues
#462 (v1) and #518 (v2, §3.1). Based on the develified game data of Tom's phones (2026-11-07)
and the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; only its
`.nct` key is used, to encrypt the layouts).

## 1. How the screens are made

The game shows three loading screens at start, each a GUI layout loaded by
the same class (constructor 0x1175720):

1. `LoadingScreen_Init.gui`: EA's copy only in `files/apk/res/gui/processed/`
   (unpacked from `files/apk/res.zip` at every start), listed in
   `asset_list_startup.txt`.
2. `LoadingScreen_Firemint.gui`: `files/.depot/gui/processed/`,
   `asset_list_base_gui.txt`.
3. `LoadingScreen_R3.gui`: `files/.depot/gui/processed/`,
   `asset_list_base_gui.txt`.

Logos are `GuiSymbolLabel`s: a glyph of `r3_symbols.ttf` fitted into the
label's box. `RealRacing3Logo` is U+0032, `FiremonkeyLogo` U+0031,
`Slingshot Logo` U+0111. Screens 1 and 2 put the two studio logos in boxes
25% wide and 70% high; screen 3 puts `RealRacing3Logo` in a box 90% wide and
22.5% high. The code fills a label named `LOADING_TIP` with the safety text
(`GAMETEXT_SPLASH_PSA`); any other label shows its `text` attribute as
written.

A file in `files/.depot/` wins over the same file in `files/apk/res/`
(tested for both fonts and Init). So all four files go into `.depot/`.

## 2. The layouts

`.gui` files are XML encrypted like `.nct` files (`tools/rr3_nct.py`; RC4,
key in the lib, [analysis/gui-format.md](../../analysis/gui-format.md)).
Decrypt one with `python3 tools/rr3_splash.py show FILE.gui`.

| File | EA md5 (bytes) | v1 md5 (bytes) |
|---|---|---|
| `LoadingScreen_Init.gui` | `6aabccd1dc57774aba396132edd58bdc` (6,937) | `d5c8d1ca1ead9cb1673ccfadac6550cb` (6,326) |
| `LoadingScreen_Firemint.gui` | `dd3c5b521f58fb83f50916c860510305` (3,062) | `5d54b680df8d20b52512907aa15efae0` (3,226) |
| `LoadingScreen_R3.gui` | `632360c06c8a8f667c9f542692c5676f` (12,940) | not changed |

### 2.1 Both: the logos

Inside `LOADING_FRAME`, the two labels, from

    <GuiSymbolLabel type="134" id="20005" symbol="FiremonkeyLogo" …   (Init; Firemint: id="20006")

to the end of the `symbol="Slingshot Logo"` label (its `</GuiSymbolLabel>`
line), are replaced by screen 3's logo label with the first label's id:

```xml
			<GuiSymbolLabel type="134" id="20005" symbol="RealRacing3Logo" r="255" g="255" b="255" alpha="1" resize_style="width_height" anchor="5" resizeRectWH="true" dropShadowColorR="0" dropShadowColorG="0" dropShadowColorB="0" dropShadowColorA="0" dropShadowOffsetX="0" dropShadowOffsetY="0" flipHorizontal="false" flipVertical="false">
				<GuiTransform x="0" xRel="true" xAspect="false" y="-0.0125" yRel="true" yAspect="false" width="0.9" widthRel="true" widthAspect="false" height="0.225" heightRel="true" heightAspect="false" child_anchor="Center" parent_anchor="Center" />
			</GuiSymbolLabel>
```

(Firemint: `id="20006"`.) Everything else in Init, including its
`DOWNLOADING_FRAME` with the small logos, is EA's text. Init gets the logo
only.

### 2.2 Firemint: the notice

After the logo label, screen 3's `LOADING_TIP` label, renamed and with our
text (v3; v1 and v2 have "Project Real Resurrection is …", the only
difference between their Firemint layouts, md5 `5d54b680…` for v1/v2,
`d5898355…` for v3):

```xml
			<GuiLabel type="11" id="20007" id_string="PRR_NOTICE" text="Project Resurrection is a non-profit community project. Not affiliated with, endorsed or supported by Electronic Arts." font="Conduit_Medium" r="255" g="255" b="255" editor_only_text="false" anchor="1" wrapped="true" forceUppercase="false" wrapMode="WordWrap" leading="1" scrolling="false" anchorInBox="true" bestFitLineCount="4" bestFitResizeRect="false" measureWithLineHeight="false" strike_through="false" rotation="0" style="">
				<GuiTransform x="0" xRel="true" xAspect="false" y="0.764313" yRel="true" yAspect="false" width="0.776056" widthRel="true" widthAspect="false" height="0.15" heightRel="true" heightAspect="false" child_anchor="TopCenter" parent_anchor="TopCenter" />
			</GuiLabel>
```

It must not be called `LOADING_TIP`: the constructor would put the safety
text in it. Ids 20005-20007 are unique in each file.

### 2.3 Firemint: the loading icon

EA's Firemint has the loading icon in the very corner (`x="0" … y="0"`);
Init and screen 3 keep it 1% in. Firemint's icon transform becomes
`x="-0.01" … y="-0.01"` (the rest of the line unchanged), so the icon does
not jump between screens.

The tool checks EA's md5 before changing a file, so a later EA layout is
refused rather than changed blindly.

## 3. The fonts

| File | EA md5 (bytes) | v1 md5 (bytes) | Glyph |
|---|---|---|---|
| `r3_symbols.ttf` | `5df975f1b5a7de804f5fcec28ed10ddb` (126,204) | `62a6439e5194ddeb37a9d7581c21ad0e` (126,972; fontTools 4.68.0) | U+0032 `two` |
| `r3_decals.ttf` | `c5aa91e955ca494a9a26c2d1361e809d` (313,148) | `81b54eea3f6fd4b191df19a6fe0a860b` (313,340; fontTools 4.68.0) | U+00FC `udieresis` |

The new glyph is [`tools/prr-logo-glyph.json`](../../tools/prr-logo-glyph.json):
the Project: Resurrection logo as 43 TrueType contours, 591 points
(`[x, y, on_curve]`, 2048 units per em), advance 10,910, left side bearing
0, box (0, 0)-(10810, 1710), no hinting instructions. It was taken from
U+0032 of the `r3_symbols.ttf` in PR3_Logo.zip (md5 `dd6a783f…`, tested in
game 2026-11-07); that zip's `r3_decals.ttf` (`46fe119c…`) has the same glyph
at U+00FC.

Every label that draws `RealRacing3Logo` shows our logo, not only the
start-up screens: seen on the Community screen, above VISIT THE R3 WEBSITE
(Tom, 2026-11-08: keep it like that); also the small logo of the download
screen (`DOWNLOADING_FRAME`). A roll-back of the font brings EA's logo back
there too.

What the tool changes in EA's font, nothing else:

- the glyph of the code point (all cmap subtables map to it) → the logo;
- its `hmtx` entry → (10910, 0);
- `head` xMin/yMin/xMax/yMax widened to include the logo if needed
  (decals: xMin 29 → 0).

Every other glyph keeps EA's bytes, including EA's stored glyph boxes (some
are 1 unit off, e.g. `dcroat` U+0111: fontTools would "fix" them and move
those glyphs by one unit, so recalculation is off). `head.modified` stays
EA's, so the output is the same on every run. The tool refuses a logo over
the font's `maxp` (symbols: 1,902 points / 151 contours; decals: 10,408 /
527) or `hhea.advanceWidthMax` (17,626; 13,273). The bytes depend on the
fontTools version (tables are re-written); `check` compares the glyph
itself.

The fonts of PR3_Logo.zip had **every** glyph re-encoded by some font
editor (same shapes, a few point coordinates off by a fraction, `FFTM` and
`GDEF` dropped, the Mac cmap dropped). The tool's fonts don't, which is why
they had their own test in game: v1's four files, Tom, 2026-11-08, all
three screens right (by hand, then served).

### 3.1 v2: the smoother logo (#518, 2026-11-09)

| File | v2 md5 (bytes; fontTools 4.68.0) |
|---|---|
| `r3_symbols.ttf` | `928b5b5f075c1fd6278120b93b17d003` (133,588) |
| `r3_decals.ttf` | `be00387b6613cedb98f5181a678224b9` (319,956) |

The v2 glyph is [`tools/prr-logo-glyph-v2.json`](../../tools/prr-logo-glyph-v2.json):
34 contours, 3,835 points, advance 10,901, left side bearing 0, box
(0, 0)-(10801, 1700). The artwork is
[`tools/prr-logo.svg`](../../tools/prr-logo.svg) (1088×178, one path).

Source: `PR_Logo_Updated.zip` from a team member (via Tom, 2026-11-09, md5
`47f68b0ce617bc443d4d37828b853d85`): that SVG and an `r3_symbols.ttf`
(`d6ffd8b097482c337210a45838b21a19`, 151,024 bytes) with the logo at
U+0032. The zip's font is not served, only its glyph is taken, because
compared with EA's font:

- the logo's advance is 1,180 for a logo 10,851 wide (v1: 10,910);
- every glyph was re-encoded by a font editor (point counts changed, 26
  glyphs moved by fractions of a unit), U+0000 and U+001D, `FFTM` and
  `GDEF` were dropped, and the line metrics changed (hhea descent 0 →
  −440, line gap 0 → 58; OS/2 version 3 → 4, win descent 0 → 892);
- the logo sits at (50, 40), not (0, 0).

How the JSON was made (fontTools): read U+0032's glyph from the zip's font,
take each point as `[x − 50, y − 40, flag & 1]`, contour by contour, and set
the advance to the box width + 100 (as v1: 10,810 + 100). Same shape,
same point order.

The new logo has 3,835 points; EA's `r3_symbols.ttf` declares at most
1,902 (`maxp.maxPoints`). v2 raises `maxPoints` (and `maxContours`, not
needed here: 34 < 151) to the logo's count when it is larger, instead of
refusing as v1 did (v1's glyph is under both limits, so `--glyph-version
1` still writes v1's exact bytes). `r3_decals.ttf` (10,408 points) needs
no change. FreeType 2 (freetype-py) draws the v2 glyph from both fonts as
expected, at 400 px; the game itself is untested.

U+00FC in `r3_decals.ttf` is a livery decal ("BLACK LIVES MATTER"): every
car livery using it shows the PR logo instead. Whether to keep this is open
(#462); `--parts init,firemint,symbols` leaves the decal font out.

## 4. The tool

`tools/rr3_splash.py` v3 (Python 3; fonts need `pip install fonttools`):

    python3 tools/rr3_splash.py build OUT [--parts init,firemint,symbols,decal]
                                          [--gui-dir game/gui] [--font-dir game/fonts] [--lib …]
                                          [--glyph-version 2|1] [--notice-version 3|1]
    python3 tools/rr3_splash.py check FILE...
    python3 tools/rr3_splash.py show FILE.gui

`build` reads EA's files from `game/gui/` and `game/fonts/` (copied from
Tom's phone, md5s in game/README.md) and writes the
game paths under `OUT`: `gui/processed/LoadingScreen_Init.gui`,
`gui/processed/LoadingScreen_Firemint.gui`, `r3_symbols.ttf`,
`r3_decals.ttf`. `--glyph-version 1` writes v1's logo in the fonts (the
layouts are the same in v1 and v2). `--notice-version 1` writes the
Firemint layout with v1/v2's notice (old name); v3's layouts differ from
v2's only in that text; its fonts are v2's (glyph v2). `check` names EA's files, ours (with
the logo version) and the earlier test files, including the zip's font.
Test: `python3 tools/tests/rr3_splash_test.py` (layout md5s, the changed
elements against screen 3's, the rest of each layout byte for byte, every
font glyph but the logo's against EA's, maxp limits, the other tables
unchanged, v1's font md5s with fontTools 4.68.0, the v2 glyph's shape
numbers, refusals).

## 5. Testing on a phone by hand

Windows PowerShell, from the folder with `out`'s files, `D` the game's
`.depot`:

    adb push .\r3_symbols.ttf .\r3_decals.ttf .\LoadingScreen_Init.gui .\LoadingScreen_Firemint.gui /sdcard/Download/
    adb shell 'S=/sdcard/Download; D=/sdcard/Android/data/com.ea.games.r3_row/files/.depot; cp $S/r3_symbols.ttf $S/r3_decals.ttf $D/ && cp $S/LoadingScreen_Init.gui $S/LoadingScreen_Firemint.gui $D/gui/processed/ && md5sum $D/r3_*.ttf $D/gui/processed/LoadingScreen_Init.gui $D/gui/processed/LoadingScreen_Firemint.gui'
    adb shell am force-stop com.ea.games.r3_row

Pushing straight into `.depot/` worked on 2026-11-07 and failed on
2026-11-08 with `remote fchown() failed uid: 0 gid: 0: Operation not
permitted` (for new and existing files); `cp` from `/sdcard/Download/` works.
Windows saves a second download of the same name as `name (1).ext`: check
md5s (`Get-FileHash … -Algorithm MD5`) before pushing.

**Undo:** remove Init and the fonts (EA's copies in `apk/res/` take over),
put EA's Firemint back:

    adb push game\gui\LoadingScreen_Firemint.gui /sdcard/Download/EA_LoadingScreen_Firemint.gui
    adb shell 'D=/sdcard/Android/data/com.ea.games.r3_row/files/.depot; rm $D/r3_symbols.ttf $D/r3_decals.ttf $D/gui/processed/LoadingScreen_Init.gui; cp /sdcard/Download/EA_LoadingScreen_Firemint.gui $D/gui/processed/LoadingScreen_Firemint.gui'

## 6. Serving (done 2026-11-08)

`rr3_cc_server.py` (v5.31+) serves every file under its asset folder by
game path and rebuilds the update list within a second of a change, no
restart (server-box.md). So `OUT`'s tree went into
`assets/` as it is (Tom, box, 2026-11-08, before 05:26 box time; backup of
`assets/` in `~/prr-backup-2026-11-08-splash/assets-before-splash`):

    assets/gui/processed/LoadingScreen_Init.gui      d5c8d1ca…
    assets/gui/processed/LoadingScreen_Firemint.gui  5d54b680…
    assets/r3_symbols.ttf                            62a6439e…
    assets/r3_decals.ttf                             81b54eea…

The server's next list: `[----] asset update: 9 file(s), list
6780e04bc23aa208e84170d0faa2d0d4` (with the two songs of #207 and the three
data files), offered to member 1000 (the A15) at 05:26:45 and 05:27:50.

**Delivery checked on the A15:** before its start, the hand-copied Init
and fonts were deleted from `.depot/` and EA's Firemint put back
(`dd3c5b52…`). After two starts: Init, `r3_decals.ttf` and `r3_symbols.ttf`
were back in `.depot/`, **owned by the app** (`u0_a364`, written by the
game) with v1's exact sizes (6,326; 313,340; 126,972 bytes; the shell may
not read app-owned files, so no md5), and Firemint had v1's md5
`5d54b680…` (same owner `shell`: the game overwrote the file in place). All
three screens right. So **a 10449 update does deliver files of
`asset_list_startup.txt`** (Init, fonts) into `.depot/`.

Not used (Tom, #462): a tester-set step first, devel's data zips (a new
install shows EA's screens until its first sync), the APK.

**Roll back:** phones keep what they downloaded, so taking the files out
of `assets/` changes nothing on them: serve EA's files (`game/gui/`,
`game/fonts/`) under the same paths (untested).

### 6.1 v2 on the box

Only the two fonts change; the layouts in `assets/gui/processed/` stay.
Build them with fontTools 4.68.0 so the md5s match §3.1 (another version
gives other bytes with the same glyph; `check` tells). On the box, as
`user`, in `/srv/rr3` (paths as in server-box.md):

1. Back up: `mkdir -p ~/prr-backup-2026-11-09-splash-v2 && cp -a assets/r3_symbols.ttf assets/r3_decals.ttf ~/prr-backup-2026-11-09-splash-v2/`
   (these are v1's fonts, `62a6439e…`, `81b54eea…`: the roll-back).
2. Copy the two v2 fonts (uploaded to `~/incoming/splash-v2/`) over them:
   `cp ~/incoming/splash-v2/r3_symbols.ttf ~/incoming/splash-v2/r3_decals.ttf assets/`
3. Check: `md5sum assets/r3_symbols.ttf assets/r3_decals.ttf` gives
   `928b5b5f…` and `be00387b…`.
4. Within a second CC logs `asset update: N file(s), list <md5>`; the
   count stays the same and the list md5 changes (`grep "asset update" cc.log | tail -2`).
   Note the new list md5 in #518.

**Roll back v2:** copy the backup's two fonts back into `assets/`
(`md5sum` gives v1's), or rebuild them with `--glyph-version 1`.

### 6.2 v3 on the box

Only `LoadingScreen_Firemint.gui` changes; Init and the fonts stay. As in
§6.1, as `user` in `/srv/rr3`:

1. Back up: `mkdir -p ~/prr-backup-splash-v3 && cp -a assets/gui/processed/LoadingScreen_Firemint.gui ~/prr-backup-splash-v3/`
   (`5d54b680…`, the old notice: the roll-back).
2. Build it (`python3 tools/rr3_splash.py build out --parts firemint`) and
   copy `out/gui/processed/LoadingScreen_Firemint.gui` over the one in
   `assets/gui/processed/`.
3. Check: `md5sum assets/gui/processed/LoadingScreen_Firemint.gui` gives
   `d5898355f692b43cfbd1a0dc839ad305`.
4. CC logs `asset update: N file(s), list <md5>` with a new list md5, as
   in §6.1. Phones download the new layout at their next sync.

**Roll back v3:** copy the backup back, or build with `--notice-version 1`.

## 7. What was tried first

- **Font only** (2026-11-07): the full logo or a P:R badge in U+0031 and
  U+0111, the two studio logo glyphs. The label fits the glyph into its
  box (25% × 70%), so a wide logo came out small and left of centre;
  the layout has to change. A glyph whose outline moved without its
  `hmtx` left side bearing is also shifted by FreeType (the bearing must
  equal the glyph's xMin).
- **Layout in `apk/res/`**: not tried. `apk/res/` is unpacked from
  `res.zip` at every start, so an edit there is undone (seen with `hbn`,
  [build-tag-details.md](build-tag-details.md)); `.depot/` is the place.
