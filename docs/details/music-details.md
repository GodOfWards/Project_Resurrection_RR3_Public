# Music (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

How Real Racing 3 picks and plays its music, where the songs and the
per-track song lists are, and what a player could change. Research only:
no patch. Summary: [music.md](../music.md). Issue #37.

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU; `libRealRacing3.so` v14.0.1, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, the same lib as
`game/develified-libRealRacing3.so.gz`) and the game data of one phone
(2026-10). Static analysis only; nothing here was tested in game. The screen-song
addresses were added on 2026-11-19 (#957).

## 1. The music folder

FMOD streams plain MP3 files from the game data. There is no own audio
format and no playlist file. Listing from the phone (rish):

    find /storage/emulated/0/Android/data/com.ea.games.r3_row/files -ipath '*audio/music*'

gave `files/.depot/audio/music/` with 18 files:

| Group | Files |
|---|---|
| Screen songs (named in the lib) | `Menu_Music.mp3`, `Garage_Music.mp3`, `LoadingScreen.mp3`, `IntroLogos.mp3`, `IntroCinematic.mp3` |
| Formula E (race lists only) | `Formula_E_EJ_Buenos_Aires.mp3`, `Formula_E_EJ_Clear_Blue_Sky.mp3`, `Formula_E_EJ_Ignition.mp3` |
| Ryan Kurt (race lists only) | `Ryan_Kurt_Connected.mp3`, `Ryan_Kurt_Further.mp3`, `Ryan_Kurt_Further_Corrupt_Remix.mp3`, `Ryan_Kurt_Red_Green.mp3`, `Ryan_Kurt_Strike.mp3`, `Ryan_Kurt_Taplein.mp3`, `Ryan_Kurt_Taplein_SIPPY_Remix.mp3`, `Ryan_Kurt_Time.mp3`, `Ryan_Kurt_Time_RICCI_Remix.mp3` |

## 2. Menus and screens

Each screen's song file name is a string in the lib, one file per screen:
`Menu_Music.mp3` for the main menus, plus `Garage_Music.mp3`,
`LoadingScreen.mp3`, `IntroLogos.mp3` and `IntroCinematic.mp3` (which screen
plays each is taken from the name; not traced in code).

Where each name is loaded (2026-11-19, #957,
[analysis/music-switch.md](../../analysis/music-switch.md)): a short screen
function loads the path into x1 (`adrp`/`add`) and hands it to the music
player's queue call (`[player]+0x30`, gain 1.0), then plays it.
`Menu_Music.mp3` (`0x48dd94`) is loaded at `0x10ae83c` and `0x10ae96c`,
`LoadingScreen.mp3` (`0x420723`) at `0x10b3b04`, `Garage_Music.mp3` at
`0x10b3a64`, `IntroLogos.mp3` at `0x10b3ba4`, `IntroCinematic.mp3` at
`0x10b3c74`.

`Ryan_Kurt_Connected.mp3` **is** in the lib (`0x48ddaf`, loaded at
`0x10b3d18` in the same kind of screen function), so one screen plays it
(which one was not traced). The track lists also use it 47 times, like
any other race song. It is the only race song named in the lib.

## 3. Race music

### 3.1 Where the lists are

Every track file `files/.depot/Tracks/data/<track>-<layout>-<time>-<id>.bin.nct`
(one per track **and** time of day, see
[time-of-day-and-lap-limit-details.md](time-of-day-and-lap-limit-details.md))
names three MP3 files. The lib reads three track fields `Music_Track_1`,
`Music_Track_2`, `Music_Track_3`. Decrypt a track file with:

    python3 tools/rr3_nct.py <track>.bin.nct <track>.bin --lib develified-libRealRacing3.so

`Tracks/ttk.dat.nct` is **not** the track descriptions: it is a list of 163
checksums the game uses to check track files. `ttr.dat.nct` is unrelated
(Time Trial Challenge reward tiers).

### 3.2 How a race plays them

When the track loads, the game shuffles that track's three songs and plays
them one after the other. If all three fields are empty it stops the music.

### 3.3 The lists

All 167 files are in [`analysis/track-music.csv`](../../analysis/track-music.csv)
(`track_file, music_track_1, music_track_2, music_track_3`).

- 166 files name three songs. `renderscene-rs-noon-138` (the menu backdrop
  scene) has none. Non-race scenes also have lists: `garage-noon-58`,
  `customization-63`, `tutorial-noon-48`.
- 19 lists repeat a song (for example Monaco, Spa, Suzuka GP, Silverstone
  GP); `tutorial-noon-48` is `Ryan_Kurt_Red_Green.mp3` three times. A
  repeat plays more often after the shuffle.
- Formula E songs: exactly the 12 files of Hong Kong (3), New York (1),
  New York 2021 (3), Berlin Formula E (3) and Red Bull Ring South afternoon
  and morning. `redbull-south-noon-114` uses Ryan Kurt songs. These 12
  lists use only Formula E songs.
- All other lists use only Ryan Kurt songs.

Use per song (lists = track files naming it at least once; slots = total
of the 3 × 166 fields):

| Song | Lists | Slots |
|---|---:|---:|
| `Ryan_Kurt_Red_Green.mp3` | 86 | 90 |
| `Ryan_Kurt_Further_Corrupt_Remix.mp3` | 69 | 71 |
| `Ryan_Kurt_Further.mp3` | 62 | 62 |
| `Ryan_Kurt_Time_RICCI_Remix.mp3` | 53 | 61 |
| `Ryan_Kurt_Time.mp3` | 52 | 52 |
| `Ryan_Kurt_Connected.mp3` | 47 | 47 |
| `Ryan_Kurt_Taplein_SIPPY_Remix.mp3` | 30 | 35 |
| `Ryan_Kurt_Taplein.mp3` | 26 | 26 |
| `Ryan_Kurt_Strike.mp3` | 17 | 18 |
| `Formula_E_EJ_Buenos_Aires.mp3` | 12 | 12 |
| `Formula_E_EJ_Clear_Blue_Sky.mp3` | 12 | 12 |
| `Formula_E_EJ_Ignition.mp3` | 12 | 12 |

The CSV was made from the phone's `Tracks/data` (packed with
`tar czf /sdcard/Download/trackdata.tgz Tracks/data` from `files/.depot`),
each file decrypted and its three MP3 names read.

## 4. Changing the music (untested)

1. **Replace a song:** copy your MP3 into `files/.depot/audio/music/` under
   an existing name (keep the original). It should play everywhere that
   name is used: on its screen, or on every track that lists it
   (section 3.3 says how many).
2. **Change a track's songs:** decrypt its `.bin.nct`, change the three
   names (to any file in `audio/music/`), encrypt it again. Not tried. The
   checksums in `Tracks/ttk.dat.nct` may make the game reject or re-download
   an edited track file.

## 4a. The race-music function and the soundtrack switch

The race-music function reads the track's three names (`+0x3c0`,
`+0x3d8`, `+0x3f0` of the track data; all three empty: the music stops at
`0x10af150`), builds `audio/music/<name>` (prefix `0x3ff637`), shuffles
the three with two calls to the game's random routine `0x10a2738`, queues
them on the music player (`[player]+0x30`, gain 1.0) and plays
(`0x12dbd98`). `rr3_debug_menu.py` settings v8 (issue #957, untested)
hooks the first random call (`0x10af030`) for **PRR › Old soundtrack**,
and the garage, loading and intro film songs at their path: see
[debug-menu-details.md](debug-menu-details.md#the-soundtrack-switch-part-settings-v8-issue-957)
and [analysis/music-switch.md](../../analysis/music-switch.md) §6.

## 5. Other behaviour

The game appears to skip its own music while the phone is already playing
music (inferred from the lib, not traced or tested).

## 6. Open questions

- Which screen plays `Ryan_Kurt_Connected.mp3` (screen function
  `0x10b3ca4`; that it is in the lib is settled, section 2).
- Does the decrypted `.bin.nct` hold field names `Music_Track_1/2/3`, or
  only the three file names in fixed places? Not recorded.
- `ttk.dat.nct` has 163 checksums but there are 167 track files. Which four
  are missing, and does the game check track files against it?
- Lib address of the race shuffle code in the develified lib (`0x10af030`
  per [philoufox-lib.md](../../analysis/philoufox-lib.md), not re-checked
  here). The screen-song addresses are in section 2.
- In game: does a replaced MP3 play? Does an edited track file load? Does
  phone music really mute the game's music?
