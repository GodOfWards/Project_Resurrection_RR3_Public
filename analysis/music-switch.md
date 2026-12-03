# Music switch: old (2013) or new soundtrack (research, 2026-11-19, 2026-11-23)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #957 (design). Related: #207 (old menu music for everyone through
the asset server, live on Android since 2026-11-07), #37 (music research,
[docs/music.md](../docs/music.md)), #401 (iPhones never download asset
updates), #904 (settings v7, PRR › Log).

Static analysis of the develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) with `llvm-objdump` and two small
scanners (ADRP+ADD for string references, ADRP+LDR for GOT references).
**Nothing here was tested in game.**

**Scope, as decided (Tom, 2026-11-23):** one switch, **PRR › Old
soundtrack**, for the whole soundtrack, **ON by default**, kept in our
settings file (`files/doc/debug_menu_settings.dat`). The menu song
(`Menu_Music.mp3`, #207's old one) and the intro logos song
(`IntroLogos.mp3`, EA's current one) **never change**, whichever set is
picked. With the old soundtrack, the garage plays the menu song. Sections
2-5 are the first, menu-and-loading-only round (2026-11-19, partly
superseded); the current design is [section 6](#6-whole-soundtrack-2026-11-23).

## 1. Where the lib names the screen songs

Each screen song is a full path string in `.rodata`. A short screen
function stops the music player (`[player]+0x38`, w1 = 0), queues the path
(`[player]+0x30`, x0 = player at `screen+0x148`, x1 = path, s0 = gain 1.0)
and plays it (`[player]+0x10`, tail call). The path is loaded by an
`adrp x1` / `add x1, x1, #lo` pair just before the queue call:

| `add` site | String (VA = file offset) | Song | Function |
|---|---|---|---|
| `0x10ae83c` | `0x48dd94` `audio/music/Menu_Music.mp3` | menu | screen update at `0x10ae7a0`.., state `[x19+0x1c0]` = 3 |
| `0x10ae96c` | `0x48dd94` (same) | menu | `0x10ae8f8` (start of a menu screen) |
| `0x10b3b04` | `0x420723` `audio/music/LoadingScreen.mp3` | loading | `0x10b3a90` |
| `0x10b3a64` | `0x3baf39` `audio/music/Garage_Music.mp3` | garage | the function ending at `0x10b3a8c` |
| `0x10b3ba4` | `0x38f6cb` `audio/music/IntroLogos.mp3` | intro logos | `0x10b3b30` |
| `0x10b3c74` | `0x43178d` `audio/music/IntroCinematic.mp3` | intro film | `0x10b3bd0` |
| `0x10b3d18` | `0x48ddaf` `audio/music/Ryan_Kurt_Connected.mp3` | a screen (not identified) | `0x10b3ca4` |

These are the only references to the strings (scan of `.text`,
`0x988000..0x1e19ae0`). `audio/music/` alone (`0x3ff637`) is used once, at
`0x10aefac`, in the race-music code (`0x10af030` is the shuffle PhilouFox
replaced, [philoufox-lib.md](philoufox-lib.md)).

So `Ryan_Kurt_Connected.mp3` **is** named in the lib, and a screen
function plays it like the other screen songs. This settles the open
question in [music-details.md](../docs/details/music-details.md) §6.
Which screen it is was not traced.

At each `add` site, x8 holds the player's vtable (loaded just before,
used just after), x0 and s0 are set after, and x30 is already saved by the
function's prologue (the queue call is a `blr`). So the `add` can become
a `bl` to a cave that sets x1 and returns, if the cave keeps x8 and uses
only x9..x17.

## 2. Option (a): a lib switch, both song pairs on the phone (first round)

### Files

The phone has the old songs under the original names (#207). EA's 14.0.1
songs would be served too, under **new names**, through the same asset
update (a deploy step, no CC code change):

| Served path | File |
|---|---|
| `/audio/music/Menu_Music_new.mp3` | EA's `Menu_Music.mp3`, `b1c90ba5edef6585328d5a94f5e1443b`, 1,361,520 B |
| `/audio/music/LoadingScreen_new.mp3` | EA's `LoadingScreen.mp3`, `d093effbf49aff78d89691650bcc90da`, 534,240 B |

(md5s and sizes from #207; the files are on the box in `~/incoming/music/`.)
Names are a proposal (#957, open question 2).

**Untested:** #207 and #462 only served paths that EA's own lists already
had. Whether the game downloads a path that is only in our
`asset_list_updates.txt` is not known. `LoadAssetList`
([asset-download.md](asset-download.md) §11) marks paths that are already
in the asset map; a new path should be added like any list line (inferred,
not traced). Test with no build: put one `_new` file in the tester set for
member 1001 (`--asset-test`), restart, check `files/.depot/audio/music/`.

### Lib (sketch for `rr3_debug_menu.py` part `settings` v8)

- **Song choice:** the 3 `add` words (`0x10ae83c`, `0x10ae96c`, `0x10b3b04`)
  become `bl` to a cave. Each cave entry redoes its `add`, loads the music
  byte (GOT `0x1f6e560`), and if it is 1 points x1 at the `_new` path
  (strings in the cave), then returns. About 12 words plus about 70 bytes of
  strings, in the benchmark-table cave `0xfec9c4..0xfede6c` (1,568 B free
  from `0xfed84c` on 2026-11-19; PR #971 takes `0xfed84c..0xfed86c`). The
  patch takes the first free byte that `rr3_patch_sites.py caves` gives on
  `main` at the time.
- **The entry:** static entry 216, `System › Simulate Track Load Fail: `
  (label `System|Simulate Track Load Fail: `, 33 characters, at
  `0x473990`; the first round wrote `0x473a90`, a wrong hex conversion). Its handler `0xa67140` is a plain byte toggle:

  ```
  a67140  adrp x8, 0x1f6e000
  a67144  ldr  x8, [x8, #0x560]     ; GOT 0x1f6e560 -> .bss 0x1fb56a0
  a67148  ldrb w9, [x8]
  a6714c  eor  w9, w9, #0x1
  a67150  strb w9, [x8]
  a67154  b    0xe32728             ; menu refresh
  ```

  The same shape as entries 196 (Offline) and 204 (Log). So: new label of
  the same length (for example `PRR|New music (next screen):     `),
  `0xa67154` → `b 0xe2f6cc` (toggle_saved).
- **Other readers of the byte** (GOT scan for `0x1f6e560`): `0xe3394c` (the
  menu refresh that adds ON/OFF to the label) and two in track load,
  `0x14297c8` and `0x1429a94` (`ldrb w8, [x8]`; when 1 they clear a pointer:
  the simulated failure). Both → `mov w8, #0`, so the byte only means
  "new music".
- **Settings file:** flags (+20) bit 3 = new music; a missing or older file
  gives 0 = old music (today's behaviour). Same file version (4). v7's
  log_load and log_fill (`0xfed800`, 19 words) grow to load and save the
  bit, or chain to new code in the same cave.
- **Limited menu:** trim v5 and later keep the whole PRR category, so no
  new `trim` version is needed.
- `rr3_patch_sites.py find` on `0xa67154`, `0x14297c8`, `0x1429a94`,
  `0x10ae83c`, `0x10ae96c`, `0x10b3b04` and `0x473990`: all free (2026-11-19).

### What the player sees

PRR › New music ON/OFF. The cave reads the byte each time a song starts,
so a change should apply at the next screen that starts a song (the
loading screen, or back to the menu), with no restart and no network.
Untested. A phone that has the patch but not the `_new` files (download
not done, iPhone) gets a missing file: probably silence, possibly an FMOD
error; not traced.

## 3. Option (b): server only

CC would serve the old or EA's songs **under the original names** per
member. This is the shelved "per-member sets" sketch in #207:
`--asset-sets DIR` + `--asset-members FILE`, a later set winning on the
same path, and a "store plain" rule so EA's files can go back with EA's md5.
Players would choose on the PRR site or with a command. Today's CC
(`AssetSets`, v5.35+) has only one tester set that **replaces** the
normal set for listed members, plus the iOS set (v6.02).

Switching: the choice reaches the phone at its next start-up sync (10449).
The phone downloads the changed songs, and the new song plays from then on.
So at least one restart plus a download, online only. No build: every
Android build gets it. It doesn't fit the decision (a switch in the debug
menu).

## 4. Comparison

| | (a) lib + both pairs served | (b) server only |
|---|---|---|
| Where players switch | debug menu, PRR | PRR site or a command |
| Takes effect | next screen with a song (untested) | next start, after a download |
| Offline | yes | no |
| Needs a build | yes (patched lib) | no |
| CC code | none (2 files deployed) | per-member sets, store-plain rule, a chooser |
| Old builds | keep the old songs | switchable |
| iOS | no (#401; also an iOS lib port) | once #401 is fixed |

## 5. Open

- Which screen plays `Ryan_Kurt_Connected.mp3` (`0x10b3ca4`).
- Which menu screen state 3 of `0x10ae7a0` is.
- Whether a path only in our update list is downloaded (test above).
- What FMOD does with a missing file.

## 6. Whole soundtrack (2026-11-23)

### 6.1 The 2013 soundtrack

Source: the Internet Archive item `real-racing-3-android` (the same item
as #973), data zip `row-rr3-v1.4.0-mali.zip`, folder
`com.ea.games.r3_row/.depot/audio/music/`. The Archive's own file viewer
fails on it (`unzip` exit 81: the entries are LZMA, zip method 14), so
the 16 MP3s were read with HTTP range requests and Python's `zipfile`
(only those entries' bytes are fetched). All are MP3, 44.1 kHz, 128 kbps
(IntroCinematic 192 kbps), with ID3 tags. The older zips in the item
(v1.0.56, v1.1.7, v1.1.11) were not compared.

| 2013 file | md5 | Size (B) | Use |
|---|---|---:|---|
| `Cern_Insignificance.mp3` | `31717c8042a5b0e8ef2291870a033a98` | 2,766,469 | race |
| `Cut_Copy_Take_Me_Over_Mylo_Remix.mp3` | `e8e96ad870852cfd620ef7b342d296e5` | 4,387,348 | race |
| `HxdB_3rdeye_Transpacific.mp3` | `25dc9c2bdf4a063acf1582b34f4c4945` | 2,221,867 | race |
| `Joelistics_Modern_World_Inst.mp3` | `7bbe20a54b5bb4c84f9fe8ee5d338bcb` | 4,047,493 | race |
| `Johnathan_Boulet_You're_A_Animal_Inst.mp3` | `0bddda4dff3737d8405621c9eef7a843` | 2,496,253 | race |
| `Midnight_Juggernauts_Road_To_Recovery_Inst.mp3` | `189c728bfc65ee8a04cf22cc7ce8b6ab` | 4,858,558 | race |
| `Oplympic_Ayers_Lose_You_Inst.mp3` | `a887101761fc2a47be660511a3faa7c9` | 3,709,723 | race |
| `Rusko_Everyday_Netsky_Remix.mp3` | `abbea0f9aac7c7305b8d44fbf9336d18` | 3,953,668 | race |
| `Strange_Talk_Eskimo_Boy_Inst.mp3` | `598e422dabb92ac276215d4b2888d04e` | 3,527,494 | race |
| `Triage_&_Chewie_Tesseract.mp3` | `2f26c264da3fe0e659ca226e54447592` | 4,420,291 | race |
| `Van_She_Strangers_Inst.mp3` | `609c503390cd932341d587120cd2cd9c` | 3,398,224 | race |
| `Worlds_End_Press_Second_Day_Uptown_Inst.mp3` | `e0030495433b758ddd202e5119bc09ff` | 3,737,245 | race |
| `Worlds_End_Press_Second_Day_Uptown_Psychemagik_Remix.mp3` | `ee31377d4fdefaa290bd193e27c08aef` | 1,776,928 | race; **= #207's served `Menu_Music.mp3`** |
| `LoadingScreen.mp3` | `c77e6fed42fd70793a2fe70c2681a510` | 746,938 | loading; **= #207's served `LoadingScreen.mp3`** |
| `IntroCinematic.mp3` | `a0031fbb70b403a42d449aeae4035c21` | 1,126,891 | intro film |
| `IntroLogos.mp3` | `0e315c9f93b143fe53a837824376af23` | 137,284 | not used (the logo song stays EA's, `9c3df515…`, 86,258 B) |

So #207's two "old" songs are the 2013 Psychemagik remix (renamed
`Menu_Music.mp3`) and the 2013 loading song (same md5s). 2013 had no
`Menu_Music.mp3` or `Garage_Music.mp3`.

### 6.2 What each screen plays

| Song site | Old soundtrack (ON, default) | New soundtrack (OFF) |
|---|---|---|
| Menu (`0x10ae83c`, `0x10ae96c`) | `Menu_Music.mp3` (fixed) | `Menu_Music.mp3` (fixed) |
| Intro logos (`0x10b3ba4`) | `IntroLogos.mp3` (fixed, EA's) | `IntroLogos.mp3` (fixed, EA's) |
| Garage (`0x10b3a64`) | `Menu_Music.mp3` | `Garage_Music.mp3` (EA's) |
| Loading (`0x10b3b04`) | `LoadingScreen.mp3` (the 2013 song, already served) | EA's loading song, served under a new name |
| Intro film (`0x10b3c74`) | the 2013 `IntroCinematic.mp3`, served under a new name | `IntroCinematic.mp3` (EA's) |
| Race (`0x10af030`) | the 13 old race songs, shuffled | the track file's 3 songs (the game's normal) |

`Ryan_Kurt_Connected.mp3` (`0x10b3d18`, screen not identified) is left as
it is.

### 6.3 Files to serve (deploy, no CC code)

Proposed paths. The lib strings are ours, so the names are free. A
subfolder keeps the old set apart, and the names avoid `&` and `'` in URLs:

| Served path | Source |
|---|---|
| `/audio/music/2013/<song>.mp3` × 12 | the 12 race songs above, minus the Psychemagik remix (it plays from `Menu_Music.mp3`), with `Triage_and_Chewie_Tesseract.mp3` and `Johnathan_Boulet_Youre_A_Animal_Inst.mp3` |
| `/audio/music/2013/IntroCinematic.mp3` | the 2013 intro film song |
| `/audio/music/LoadingScreen_EA.mp3` | EA's `LoadingScreen.mp3` (`d093effbf49aff78d89691650bcc90da`, 534,240 B, on the box in `~/incoming/music/`) |

About 45.2 MB (43.5 MB of race songs), once per Android phone. Not checked: whether EA's current
`IntroCinematic.mp3` differs from the 2013 one (md5 from a phone needed;
if equal, the intro film needs no switch). Not checked either: that the
game creates `.depot/audio/music/2013/` itself (car files in
subfolders, `.depot/vehicles/<car>/`, suggest it does).

### 6.4 The race-music code

The race-music function reads the track's three names (`[x22+0x3c0]`,
`+0x3d8`, `+0x3f0`; if all three are empty it stops the music at
`0x10af150`), builds `audio/music/<name>` strings (`0x15de5dc`, prefix
`0x3ff637`), shuffles the three pointers with two calls to the game's
random routine `0x10a2738`, queues them (`[player]+0x30`, gain 1.0, at
`0x10af090`, `0x10af0a8`, `0x10af0c0`) and plays (`0x12dbd98` at
`0x10af0c8`).

Hook: `0x10af030` `bl 0x10a2738` → `b cave` (the same word PhilouFox's
mod changes, so the two can't be on one lib). Cave: if the old-soundtrack
byte is 0, `bl 0x10a2738` and `b 0x10af034` (unchanged behaviour);
otherwise copy a table of the 13 path pointers (12 under `audio/music/2013/`, plus
`audio/music/Menu_Music.mp3` for the Psychemagik remix), shuffle it (Fisher–Yates
with `0x10a2738`), queue all 13 through `[x19]+0x30`, then `b 0x10af0c4`
(play, and free the three strings as before). Tracks with no songs (the
menu backdrop scene) never reach `0x10af030` and stay silent. Size:
about 40 words, plus about 13 × 40 bytes of path strings.

### 6.5 Switch and settings

- Entry 216 (`System › Simulate Track Load Fail: `, 33 characters) becomes
  `PRR|Old soundtrack:` padded to 33. Its byte (`0x1fb56a0`) = 1 means old
  soundtrack.
- ON by default: the settings file keeps flags (+20) **bit 3 = old
  soundtrack OFF**, so no file or an older file means ON (as bit 2 = log
  OFF in v7). At start, the load code sets the byte to 1 unless bit 3 is set.
- The screen-song caves (garage, loading, intro film) and the race cave
  read the byte each time a song starts, so a change should apply at the
  next screen or race (untested).
- `rr3_debug_menu.py` part `settings` v8. The cave start comes from
  `rr3_patch_sites.py caves` on `main` when the patch is written.

### 6.6 As written (2026-11-23, `rr3_debug_menu.py` settings v8)

As above, with these changes found while writing it:
- **Byte meaning:** 0 = old, 1 = new (not 1 = old). The `.bss` byte is 0
  before the settings load, so the intro film and the first loading
  screen of a start are already old. The entry's refresh compare
  (`0xe33974`, `cmp w10, #0` → `#1`) shows ON at 0. File: flags bit 3 =
  old soundtrack OFF.
- **Cave:** the benchmark-table cave was full, so the code (1,052 bytes)
  is at `0x9876c8`, in the zero padding between `.eh_frame` and `.text`
  (`0x9876c4..0x988000`, now in `tables/lib-code-caves.csv`).
- **Label:** `PRR|Old soundtrack:` padded to 33, at `0x473990`.
Details: [debug-menu-details.md](../docs/details/debug-menu-details.md#the-soundtrack-switch-part-settings-v8-issue-957).

### 6.7 v9: the new soundtrack shuffles too (2026-11-23)

Tom: the new soundtrack always shuffles (no per-track choice), and all 12
of EA's race songs join the shuffle, Formula E included, on every track.
Based on PhilouFox's race-music mod ([philoufox-lib.md](philoufox-lib.md)),
which queues the 9 Ryan Kurt songs, shuffled, at the same call. Done in
`rr3_debug_menu.py` settings v9:
[debug-menu-details.md](../docs/details/debug-menu-details.md#both-soundtracks-shuffle-part-settings-v9-issue-957).
The default stays the old soundtrack.

### 6.8 Open

- EA's current `IntroCinematic.mp3` md5 (from a phone).
- That the game downloads the new paths (`2013/…`, `LoadingScreen_EA.mp3`)
  and creates the subfolder (tester-set test on member 1001, no build).
- What FMOD does with a missing file (a patched phone before the download).
- iOS: no (#401, and the iOS lib would need its own port).
