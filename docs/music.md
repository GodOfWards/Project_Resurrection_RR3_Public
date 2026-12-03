# Music (summary)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research only: **nothing is patched and nothing here was tested in game.**
Based on the develified `libRealRacing3.so` from the latest `develified.apk`
(one APK for every GPU, RR3 14.0.1, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) and
the game data of one phone. Detailed version:
[details/music-details.md](details/music-details.md). Issue #37.

## How the music works

- The game uses **FMOD** and streams **plain MP3 files** from
  `files/.depot/audio/music/` (18 files). No own format, no playlist file.
- **Menus and screens:** each screen's song name is hardcoded in the lib:
  `Menu_Music.mp3` (main menus), `Garage_Music.mp3`, `LoadingScreen.mp3`,
  `IntroLogos.mp3`, `IntroCinematic.mp3`.
- **Races:** each track file (`files/.depot/Tracks/data/*.bin.nct`, one per
  track and time of day) names **three songs**. When a race starts the game
  shuffles the three and plays them in a row. If all three are empty, the
  music stops.
- 166 of the 167 track files name three songs; only the menu backdrop
  scene (`renderscene-rs-noon-138`) has none. The full list is
  [`analysis/track-music.csv`](../analysis/track-music.csv).
- The three **Formula E** songs are used only on Hong Kong, New York (old
  and 2021), Berlin Formula E and Red Bull Ring South (afternoon and morning
  only; South noon uses Ryan Kurt songs). Every other track uses the 11
  Ryan Kurt songs.

## Changing the music (untested)

| Want | How | Status |
|---|---|---|
| Replace a song everywhere it plays | Put your MP3 in `files/.depot/audio/music/` under the same file name | Untested |
| Change which songs one track plays | Edit the three names in that track's `.bin.nct` (decrypt with `tools/rr3_nct.py`) | Untested; the game may check track files against `Tracks/ttk.dat.nct` checksums |

Back up the original files first. A game data update may restore them.

## Old or new soundtrack (PRR › Old soundtrack, untested)

The debug menu's **PRR › Old soundtrack** (`rr3_debug_menu.py` settings
v8 and v9, issue #957, not in a build yet) switches between RR3's 2013
soundtrack and EA's current one. ON (old) by default. v9's shuffle of the
new soundtrack is based on PhilouFox's race-music mod.

| Song | Old soundtrack (ON) | New soundtrack (OFF) |
|---|---|---|
| Menu | the old menu song (always) | the old menu song (always) |
| Intro logos | EA's (always) | EA's (always) |
| Garage | the menu song | EA's garage song |
| Loading | the 2013 loading song | EA's loading song |
| Intro film | the 2013 intro film song | EA's |
| Races | the 13 old race songs, shuffled, every race | v9: all 12 of EA's race songs (Ryan Kurt and Formula E), shuffled, every race; v8: the track's 3 songs |

The old songs come from the server (asset update) under
`audio/music/2013/`, plus EA's loading song as `LoadingScreen_EA.mp3`;
the menu and loading songs already served since #207 are two of the 2013
songs. Files and md5s:
[analysis/music-switch.md](../analysis/music-switch.md) §6. How the switch
works: [details/debug-menu-details.md](details/debug-menu-details.md#the-soundtrack-switch-part-settings-v8-issue-957).
