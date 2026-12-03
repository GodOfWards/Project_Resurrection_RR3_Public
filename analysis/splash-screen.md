# Start-up loading screens: layouts, logos, text (research, 2026-11-08)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #462. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), the layouts and fonts from Tom's phone
(2026-11-07), and tests in game by copying files into `files/.depot/`
(2026-11-07 and 2026-11-08). The tool that came of it:
[`tools/rr3_splash.py`](../tools/rr3_splash.py), guide
[docs/splash-logo.md](../docs/splash-logo.md).

## Result

- The game shows **three loading screens** at start, in this order. Each is
  a GUI layout (`.gui`, RC4 + XML, [gui-format.md](gui-format.md)):

  | # | Layout | EA shows | File on the phone | Asset list |
  |---|---|---|---|---|
  | 1 | `LoadingScreen_Init` | Firemonkeys + Slingshot logos | `files/apk/res/gui/processed/` (from `files/apk/res.zip`) | `asset_list_startup.txt` |
  | 2 | `LoadingScreen_Firemint` | Firemonkeys + Slingshot logos | `files/.depot/gui/processed/` | `asset_list_base_gui.txt` |
  | 3 | `LoadingScreen_R3` | "Real Racing 3" logo + safety text | `files/.depot/gui/processed/` | `asset_list_base_gui.txt` |

- **The logos are font glyphs.** A `GuiSymbolLabel` draws a named symbol;
  the symbols are glyphs of `r3_symbols.ttf`. Seen in game (font tests,
  not traced in the lib): `FiremonkeyLogo` = U+0031, `Slingshot Logo` =
  U+0111, `RealRacing3Logo` = U+0032. U+0030 is the EA logo (`EALogo` by
  its look; not tested). Other screens draw the same symbols: with our font
  the Community screen shows the PR logo above VISIT THE R3 WEBSITE
  (2026-11-08).
- `resize_style="width_height"` **fits the glyph into the label's box**
  (keeping its shape), whatever the glyph's own size. A wider glyph in
  the monkey's box (25% × 70% of the screen) comes out small: changing
  the font alone cannot make screens 1-2 look like screen 3. The layout
  has to change.
- **A `GuiLabel` shows its `text` attribute as written** when it is not a
  `GAMETEXT_` key (confirmed in game: our notice). Screen 3's own
  `LOADING_TIP` carries the safety text literally too, but the code
  overwrites it (below).
- **A file in `files/.depot/` wins over the one in `files/apk/res/`**:
  confirmed for `r3_symbols.ttf`, `r3_decals.ttf` (2026-11-07) and
  `LoadingScreen_Init.gui` (2026-11-08), whose EA copies are only in
  `apk/res/`. Even screen 1 reads `.depot/`.
- `files/apk/res/` is unpacked from `files/apk/res.zip` (12,069,666 bytes,
  md5 `1c329056e82eea6242160da923610a12` on Tom's phone; entries dated
  2025-11-26) at every start: editing a file there does nothing (as with
  `hbn`, [docs/details/build-tag-details.md](../docs/details/build-tag-details.md)).
  `files/apk/checksum.md5` (`f2ba88a9…`) is not the md5 of `res.zip`; what it
  checks is not known. Whether `res.zip` comes from the APK was not checked.

## The loading screen class

Constructor **0x1175720** (`x1` = layout name, `x2` = 0 from the start-up
callers). It loads the layout (0x106966c), then:

```
11757ac  x0 = layout element "LOADING_TIP" (vfunc +0x30), dynamic_cast to a label
11757d8  x23 = 0xcfe994([GOT 0x1f6d658])        ; mode holder, vfunc +0x148: a text key or 0
11757ec  strcmp(layout name, "LoadingScreen_R3.xml")
         key = (x23 && name == "LoadingScreen_R3.xml") ? x23 : "GAMETEXT_SPLASH_PSA"
1175808  text = 0x10aa8c8(key)                  ; game text lookup
1175888  0x10d5f38(label, text)                 ; set the label's text
```

A layout without `LOADING_TIP` is skipped (`cbz x0`). So **any** loading
screen's `LOADING_TIP` shows the safety text (`GAMETEXT_SPLASH_PSA`), unless
it is screen 3 and the mode holder (the object `feature_check` reads in
[tutorial.md](tutorial.md)) returns a key; on Tom's phone it showed the
safety text. The constructor then looks up `LOADING_FRAME` and
`FRAME_UNLOCK_TIP`; both may be missing (EA's Firemint has no
`FRAME_UNLOCK_TIP`).

Callers (every `bl 0x1175720`) and the layout each passes:

| Call | Layout | Where |
|---|---|---|
| 0x13c43ec, 0x14040b8 | `LoadingScreen_Init.xml` (0x454a06) | start-up |
| 0x13b2274, 0x13cf1c4 | `LoadingScreen_Firemint.xml` (0x4864c1) | 0x13cf1c4 is in the splash step 0x13cf188 (`splash.cpp`), which also sets a 300 at `+0x20` |
| 0x13cdc00, 0x13cf060, 0x14c0228 | `LoadingScreen_R3.xml` (0x461cd1) | 0x13cf060 is in 0x13cedf0 (splash), which may pick `LoadingScreen_PostRace.xml` instead (0x13cef78) |
| 0xb0dbbc | `LoadingScreen_Tournament.xml` or `_R3.xml` | not start-up |

The names end in `.xml`; the GUI loader looks for
`gui/processed/<name>.gui` ([gui-format.md](gui-format.md)).

## The layouts (decrypted)

EA's Init and Firemint are the same screen: background
`splash/sky_gradient.png`, `LOADING_FRAME` (a fade frame) with the loading
icon and two symbol labels:

```xml
<GuiSymbolLabel type="134" id="20006" symbol="FiremonkeyLogo" … resize_style="width_height" anchor="5" resizeRectWH="true" …>
  <GuiTransform x="-0.05" … width="0.25" … height="0.7" … child_anchor="CenterRight" parent_anchor="Center" />
<GuiSymbolLabel type="134" id="1738658507" symbol="Slingshot Logo" …>
  <GuiTransform x="0.05" y="0.0047081" … width="0.244015" … height="0.7" … child_anchor="CenterLeft" parent_anchor="Center" />
```

(ids differ in Init: 20005 and 1732796157.) Init also has a
`DOWNLOADING_FRAME` (download background, small Firemonkeys, EA, Slingshot
and Real Racing 3 logos), like screen 3.

Screen 3 (`LoadingScreen_R3`) has the logo in a box 90% wide and 22.5% high,
centred (y −0.0125), and below it `LOADING_TIP`: font `Conduit_Medium`,
white, word wrap, best fit 4 lines, top at 76.4% of the height, 77.6% wide,
15% high. Its `FRAME_UNLOCK_TIP` (loading-tip badges) and
`DOWNLOADING_FRAME` are not used at start.

## Font files

| File | EA md5 | Bytes | List entry (`asset_list_startup.txt`) |
|---|---|---|---|
| `r3_symbols.ttf` | `5df975f1b5a7de804f5fcec28ed10ddb` | 126,204 | `/r3_symbols.ttf 680bf1ac… 82896 126204` |
| `r3_decals.ttf` | `c5aa91e955ca494a9a26c2d1361e809d` | 313,148 | `/r3_decals.ttf bc17027e… 201449 313148` |

Startup-list fonts are listed **compressed** (download size < size, list
md5 ≠ file md5), unlike the MP3s of #207. Init is listed plain
(`/gui/processed/LoadingScreen_Init.gui 6aabccd1… 6937 6937`).

`r3_decals.ttf` holds the livery decals; U+00FC is the "BLACK LIVES
MATTER" decal. Both fonts: 2048 units per em, TrueType outlines, no hinting
on the logo glyphs.

## Tests in game (Tom)

Tom's phones: some tests were on the A32, the rest on the A15 (member 1000) (Tom, 2026-11-08). By the owner of the app's files (`u0_a772`/`sdcard_rw`, then `u0_a364`), the A32 up to the Firemint test and the A15 from the Init test on.

| Date | In `.depot/` | Seen |
|---|---|---|
| 2026-11-07 | zip fonts (U+0032 = PR logo) | screen 3: PR logo instead of "Real Racing 3" |
| 2026-11-07 | font with the full logo in U+0031, U+0111 empty | screen 2: logo small, left of centre (fitted into the monkey's box) |
| 2026-11-08 | + Firemint layout (logo + notice) | screen 2: PR logo as screen 3 + our notice |
| 2026-11-08 | + Init layout (logo + notice) | screen 1: PR logo (notice not reported; the toast covers that area) |
| 2026-11-08 | `rr3_splash.py` v1's four files (Init logo only, Firemint, rebuilt fonts) | all three screens right |
| 2026-11-08 | the same four, **served** (`assets/`, list `6780e04b…`) after the hand copies were removed (A15) | the game wrote all four into `.depot/` itself; all three screens right |

Copying by hand: `adb push` into `files/.depot/` failed on 2026-11-08 with
`remote fchown() failed … Operation not permitted` (it had worked the day
before); pushing to `/sdcard/Download/` and `adb shell cp` into place
worked. The same day `.depot/` held EA's fonts and Firemint layout dated
2026-03-13, owner `shell` (copied by adb from a PC, not written by the
game), in place of the test files: the A15's own data, not something
rewriting `.depot/` (the test had moved to the A15; Tom, 2026-11-08).

## Open

- ~~Does a 10449 asset update reach files of `asset_list_startup.txt`?~~
  Yes (2026-11-08, A15): Init and both fonts arrived in `.depot/`.
- Where `res.zip` and `checksum.md5` come from.
- The mode holder's vfunc +0x148 (a text key for screen 3) was not traced.
