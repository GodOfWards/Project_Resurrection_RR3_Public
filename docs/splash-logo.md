# Our logo on the start-up screens (summary)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The three loading screens at game start show the Project: Resurrection
logo instead of EA's studio logos and the "Real Racing 3" logo. **No lib or
APK change:** four game data files, built by `tools/rr3_splash.py` from
EA's own files. Details: [details/splash-logo-details.md](details/splash-logo-details.md).
Research: [analysis/splash-screen.md](../analysis/splash-screen.md). Issues
#462 (v1), #518 (v2: smoother logo); v3: the project's new name in the
notice (2026-11-13).

| Screen | EA | Ours |
|---|---|---|
| 1 `LoadingScreen_Init` | Firemonkeys + Slingshot logos | PR logo |
| 2 `LoadingScreen_Firemint` | Firemonkeys + Slingshot logos | PR logo + "Project Resurrection is a non-profit community project. Not affiliated with, endorsed or supported by Electronic Arts." (v1, v2: "Project Real Resurrection is …") |
| 3 `LoadingScreen_R3` | "Real Racing 3" logo + safety text | PR logo + EA's safety text (layout unchanged) |

The logo is the same size and in the same place on all three screens.
The Android toast at start ("This is a non-profitable project") comes from
the APK and is not changed.

## Status

- **v3 (2026-11-13): the new name, untested in game.** Screen 2's notice
  reads "Project Resurrection is a non-profit community project. …" (was
  "Project Real Resurrection is …"). Only `LoadingScreen_Firemint.gui`
  changes (md5 `d5898355…`); Init and the fonts stay v2's. Not on the box
  yet: steps in [details §6.2](details/splash-logo-details.md#62-v3-on-the-box).
- **v2 (2026-11-09, #518): smoother logo, untested in game.** The same
  logo with smooth curves instead of v1's faceted ones (new artwork from a
  team member, `PR_Logo_Updated.zip`). Only the two fonts change; the
  layouts stay v1's. Not on the box yet: Tom's steps are in
  [details §6.1](details/splash-logo-details.md#61-v2-on-the-box).
- **Works in game** (Tom, 2026-11-08): the four files of `rr3_splash.py`
  v1. Screen 1 shows the PR logo, screen 2 the PR logo and our notice,
  screen 3 the PR logo and EA's safety text.
- **Served to everyone since 2026-11-08 ~05:20 box time** from the server's
  `assets/` folder (update list `6780e04bc23aa208e84170d0faa2d0d4`, 9 files
  with the music and data files); the A15 (member 1000) downloaded all
  four and showed the three screens right. Not in devel's data zips and
  not in the APK (Tom, #462): a new install shows EA's screens until its
  first sync with our server.

## The files

| File (game path under `files/.depot/`) | What changes | Part |
|---|---|---|
| `gui/processed/LoadingScreen_Init.gui` | the two logos → the PR logo in screen 3's box | `init` |
| `gui/processed/LoadingScreen_Firemint.gui` | the two logos → the PR logo + our notice | `firemint` |
| `r3_symbols.ttf` | glyph U+0032 (symbol `RealRacing3Logo`) → the PR logo; used by all three screens and every other place that draws that symbol (seen: the Community screen, above VISIT THE R3 WEBSITE, wanted as it is: Tom, 2026-11-08) | `symbols` |
| `r3_decals.ttf` | livery decal U+00FC ("BLACK LIVES MATTER") → the PR logo | `decal` (open question, #462) |

A copy in `files/.depot/` wins over the game's own copy in
`files/apk/res/` (Init and the fonts are only there in EA's data).

## Make them

From the repo root (the fonts need `pip install fonttools`):

    python3 tools/rr3_splash.py build out

writes `out/gui/processed/LoadingScreen_Init.gui`,
`out/gui/processed/LoadingScreen_Firemint.gui`, `out/r3_symbols.ttf` and
`out/r3_decals.ttf` with the v2 logo and v3's notice. `--parts
init,firemint,symbols` leaves the decal font out; `--glyph-version 1`
writes v1's logo (the fonts served since 2026-11-08); `--notice-version 1`
writes the old notice (the Firemint layout served since 2026-11-08). `python3 tools/rr3_splash.py check FILE...`
tells EA's files from ours and names the logo version.

## Put them on a phone by hand (test)

Copy `out/`'s files into `Android/data/com.ea.games.r3_row/files/.depot/`
under the same paths, then restart the game. If `adb push` there fails
with `remote fchown() failed`, push to `/sdcard/Download/` and `adb shell cp`
into place (details §5). **Undo:** delete Init and the two fonts from
`.depot/` (EA's copies are in `apk/res/`) and copy EA's Firemint back over
ours (`game/gui/LoadingScreen_Firemint.gui`; EA's lives in `.depot/`).

## Serve them

The server's asset folder mirrors game paths: `out/`'s tree goes into
`assets/` (`--asset-update`) as it is, like the old menu music (#207); the
server picks the files up without a restart. This is how they are served
now (server-box.md). Phones keep what they downloaded: to
go back, serve EA's files (`game/gui/`, `game/fonts/`) under the same paths,
or v1's fonts (`--glyph-version 1`) to undo only v2, or the old Firemint
layout (`--notice-version 1`) to undo only v3.
