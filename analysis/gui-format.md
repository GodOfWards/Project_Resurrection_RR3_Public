# GUI layout files (`.gui`): format and encryption (research, 2026-10-22, paused 2026-10-23)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #113. Files: `.depot/gui/processed/<name>.gui` on the phone
(downloaded game data, not in the APK or the repo). Static analysis of the
develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched or
built. **Confirmed 2026-10-22** on two files from Tom's phone (not in the
repo): `TextEntryPopup.gui` (3,421 bytes, md5
`c2a18872d66d754bf6ecdf82f72cb9d7`) and `TextEntryPopupLarge.gui` (2,778
bytes, md5 `ab7fb5ae96fe4f62c54c15d61aa8f651`). Both decrypt with the key
below to plain XML.

**Paused 2026-10-23.** Format, loader, override folders (and where their
names come from), the `GUI_LAYOUT_EXTENSION` fallback and the
`TextEntryPopup` details for #104 are done; the open items are listed at
the end ("Open / untested"). Nothing here needs a patch.

## Result

A `.gui` file is **XML, encrypted with RC4**: an 8-byte key, the first 133
keystream bytes dropped. **It is exactly the `.nct` scheme** (same key, same
drop; `tools/rr3_nct.py`, `docs/game-data.md`): `rr3_nct.py` decrypts
`TextEntryPopup.gui` byte for byte the same as the snippet below (checked
2026-10-22). The game text (#92, `analysis/gametext.md`) uses the same kind
of RC4 but a **different key and drop**, which is why its key did not work. There is no header, compression or checksum
step in the loader: the decrypted bytes go straight to the XML parser.

## Cipher

| | |
|---|---|
| Algorithm | RC4, identity S-box, standard KSA |
| Key | 8 bytes, EA's, so not copied here. The `.gui` loader builds it in code (`movz/movk x13` at 0x10c0dcc..0x10c0dec, stored little-endian); the same 8 bytes are the `.nct` key in `.rodata` at 0x49c8f8, which is where `rr3_nct.py` reads it from your own lib (`lib[0x49c8f8:0x49c900]`) |
| Drop | 133 PRGA rounds (i = 1..0x85) after the KSA, output discarded; decryption starts at i = 0x86 |
| Encrypt | same operation (RC4 is symmetric) |

The S-box start value is copied from 16 × 16-byte `.rodata` chunks
(0x38b600, 0x38bcb0, ...). Put together they are just `00 01 02 .. ff`
(checked), so this is the identity S-box. These are the same 16 chunks
`rr3_nct.py` uses (`SBOX_BLOCKS`); its docstring calls them "a fixed
permutation", but the permutation is the identity.

```python
def rr3_gui_crypt(data, key, drop=133):      # key = lib[0x49c8f8:0x49c900]
    S = list(range(256)); j = 0
    for i in range(256):                      # KSA
        j = (j + S[i] + key[i & 7]) & 0xff; S[i], S[j] = S[j], S[i]
    i = j = 0
    for _ in range(drop):                     # drop
        i = (i + 1) & 0xff; j = (j + S[i]) & 0xff; S[i], S[j] = S[j], S[i]
    out = bytearray(data)
    for n in range(len(out)):                 # PRGA
        i = (i + 1) & 0xff; j = (j + S[i]) & 0xff; S[i], S[j] = S[j], S[i]
        out[n] ^= S[(S[i] + S[j]) & 0xff]
    return bytes(out)
```

Output: plain XML, no BOM, starting `<?xml version="1.0"?>`, LF line ends,
tab indents.

## Loader chain

| Address | What it does |
|---|---|
| 0xee9a4c | Text-entry popup: `0x10c11d8(popup, "TextEntryPopup.xml", popup+0x240)` |
| 0x10c11d8 | Layout load. Makes an XML document on the stack (0x131ef34), loads it (0x10c0a10), then builds the screen from the root node (0x10c07e8 ...) |
| 0x10c0a10 | Tries each entry of two search lists (vectors at 0x1fa1d90 and 0x1fa1db0, 0x18-byte strings: override folders, see below) with 0x10c0c88(dir, name, doc, 0), then once more with no dir and `w3 = 1`. That flag goes down to the file reader 0x12bca64 (its `w3`), which then logs `Asset::LoadFile unable to load file: '%s'` (0x46ce9d) if the file is missing. So a layout missing from an override folder is skipped silently; only a missing base layout is logged |
| 0x10c0c88 | **Read + decrypt + parse.** Reads the file (0x10ba138, size to sp+0x40), runs the RC4 above **in place, whenever the size is not 0** (0x10c0d28..0x10c0f44), then `0x131fad4(doc, buf, size, 0x74, 0)` = parse with options 0x74 (pugixml's `parse_default`) and encoding 0 (auto). On error it logs `XML LOAD ERROR: %s (offset %d)` (0x3f7732) |
| 0x10ba138 | Path build and read. Removes a leading `gui/` from the name (string 0x40781d), joins with `gui/processed` (0x3cc7db), replaces `.xml` with `.gui` (0x3f7701), reads it with 0x12bca64 (the same file reader as the game text) |
| 0x10ba41c.. | Fallback if that read fails: device setting `GUI_LAYOUT_EXTENSION` + `.gui` replaces `.gui` in the path, then one more read. See "The `GUI_LAYOUT_EXTENSION` fallback" below |

### The `GUI_LAYOUT_EXTENSION` fallback (2026-10-23)

Traced in full in 0x10ba138 (static only):

1. If the name starts with `gui/` it is removed (0x10ba1a8..0x10ba204).
2. A path `gui` + folder + name is built (0x10ba244) and never used
   (only freed at the end; probably left over from a removed log line).
3. Path = `gui/processed` + folder + name (join 0xd35de0), first `.xml`
   replaced by `.gui` (0x10ba35c). Read with 0x12bca64. Found -> done.
4. Not found (0x10ba41c): `ext = Settings::Get("GUI_LAYOUT_EXTENSION") +
   ".gui"` (0x13c6448, then append 0x3f7701).
   - If the path already contains `ext`, the same path is read again.
   - Else the first `.gui` in the path is replaced by `ext`
     (0x1622148) and that path is read: **`<name>.gui` becomes
     `<name><value>.gui`**, e.g. a value `_low` would give
     `gui/processed/TextEntryPopup_low.gui` (the value is an example; the
     real values are not known).
   - Setting missing: 0x13c6448 logs `Setting not found '%s'.`
     (Settings.cpp:334) and returns an empty string, so `ext` = `.gui` and
     the same path is read a second time (harmless).
5. The fallback file goes through the same RC4 + parse as any `.gui`.

**What the setting is.** 0x13c6448 is the lookup of the **device settings**
(`Settings.cpp`, object at GOT 0x1f6df58 -> 0x1fb4a90): a string map filled
from a device profile plist. Its neighbours are graphics/audio switches
(`TRACK_EXTENSION`, `HIGH_RES_MENU`, `CAR_SHADOW_MAPS`,
`CAR_LOD_MAPPING_*`, `PARTICLE_SCALE`, `AUDIO_MIX_RATE` ...). The loader
(0x13ca1c0..0x13ca5cc):
- logs `Searching for settings for device: %s`, finds the profile name for
  the device (0x13c9b60); if none, uses **`AndroidHigh`** (0x3df6ed);
- appends `.plist` and loads **`eds/<profile>.plist`** (prefix `eds/` built
  at 0x13ca68c; reader 0x13c5954, which reads the file with 0x12bca64 and
  decrypts it with the same RC4 key as `.nct`/`.gui`, key built at
  0x13c5aac);
- checks `PLIST_IDENTIFIER` (the profile's own name) and `ALL_PLISTS`
  (a `|`-separated list of **every** profile, the same in each file: the
  error `couldn't match all other plists` suggests a consistency check,
  not a merge; inferred); logs `Loaded settings file: %s` and
  `Device description: %s` (`DEVICE_DESCRIPTION`).

So `GUI_LAYOUT_EXTENSION` is a **per-device-profile suffix** for layout
files, used **only when the plain layout is missing**. It does not change
which file wins when `<name>.gui` exists, so it does not affect
`TextEntryPopup.gui` on Tom's phone (that file exists).

**Values (checked 2026-10-23, Tom's phone, not in the repo).** The plists
are in `files/.depot/eds/` and `files/apk/res/eds/` (the six Android ones
are byte-identical in both folders), plus iOS / AppleTV / `SimRigTV`
profiles. All decrypt with `tools/rr3_nct.py` to an XML plist
(`<?xml ...><!DOCTYPE plist ...>`), which confirms the key.

| Profile | md5 | `GUI_LAYOUT_EXTENSION` |
|---|---|---|
| `AndroidLow` | `8cc8185032d2937dd7a6f6959f579bb0` | `_480x320` |
| `AndroidMid` | `e6721920fac6f52d102d145e9b5cc02c` | `_480x320` |
| `AndroidMid2` | `2ef74dd7b15c26936cf2e416f042e42d` | `_480x320` |
| `AndroidHigh` (default) | `a01106d17f1b2088e749839bba2643e8` | `_480x320` |
| `AndroidUltraWide` | `ba41bb16547b5174ade73d1c9bd5a999` | `_480x320` |
| `AndroidXtraHigh` | `5ba6606ea84c2db0b9d467c4e859de6f` | `_1024x768` |

So a missing `X.gui` falls back to `X_480x320.gui` (or `X_1024x768.gui`
on XtraHigh): old per-resolution layout names. Which profile Tom's phone
uses was not checked (log line `Loaded settings file: %s`). Whether any
`*_480x320.gui` / `*_1024x768.gui` files exist on the phone was not checked
either.

### The two search lists (override folders)

Both are `std::vector<std::string>` in `.bss`: list 1 at 0x1fa1d90, list 2
at 0x1fa1db0. They are **not themes**: each entry is a game-data subfolder
that game modes use to override layouts.

| Address | What |
|---|---|
| 0x10b9d88 | replace list 1 (move-assign a vector) |
| 0x10b9e34 | get list 1 |
| 0x10b9e40 | clear list 1 |
| 0x10b9e9c | replace list 2 |
| 0x10b9f48 | another file loader that also walks both lists |

What the callers put in list 1 (string loaded just before the call):

| Caller(s) | Folder |
|---|---|
| 0x9f9e04, 0xa00294 | `demo_modes/manufacturer_demo` |
| 0x9fb6d4, 0x9fc510, 0xd00c50, 0xd01e7c | `demo_modes/esports_demo` |
| 0xd02e34, 0xd03204 | `demo_modes/esports_leaderboard` |
| 0xc3249c | `exclusive_series` |
| 0xc40be8, 0xc40e50 | `limited_time_series/common` |
| 0xf9cf80, 0xf9d008, 0xf9d204, 0xf9d28c | `quests/common` |
| 0xfe9da4, 0xfe9e2c | `ultimate_driver/common` |
| 0x1063bb0 | (no string nearby; not followed) |

List 2 is set at one place only: 0x9fe2b4, `demo_modes/manufacturer_demo`.
List 1 is cleared at 0xa1ef54, 0xf0d7e4, 0xf358cc, 0xf35b44, 0x1063b50,
0x1063bd8, 0x1063c58 and 0x13cf114 (leaving a mode, inferred).

How an entry is used: 0x10c0a10 calls 0x10c0c88(folder, name, ...) for each
entry of list 1, then list 2, then once with no folder. 0x10ba138 joins the
parts with `/` (0xd35de0(`gui/processed`, folder, name)), so the file tried
is `gui/processed/<folder>/<name>.gui`. The first file that loads wins.

**Confirmed on Tom's phone (2026-10-22, `adb shell ls -R` of
`.depot/gui/processed`):**
- The folders sit under `gui/processed/`, as the code builds the path:
  `quests/common/`, `limited_time_series/common/`, `ultimate_driver/common/`
  and `exclusive_series/` exist, holding files like `LoadingScreen.gui`,
  `LandingPage.gui`, `LocalStyles.gui` and `ltd_timed_series_*.gui`.
- There are also folders per event (e.g. `quests/fearless/`,
  `limited_time_series/<series>/` with ~280 series, mostly just a
  `LocalStyles.gui`, and `ultimate_driver/season_1..13/`). They come from
  the event data, see "Per-event folders" below.
- `demo_modes/` does not exist on this phone.
- No subfolder holds a `TextEntryPopup.gui` or `TextEntryPopupLarge.gui`:
  only the copies at the top of `gui/processed/` exist.
- Other subfolders (`championships/`, `motorsports/`, `reward_cards/`,
  `store/`, `power/` ...) are named directly in the layout names the code
  asks for (e.g. `championships/round_bottom_bar/bottombar_rank.xml`), not
  through the search lists.

So for `TextEntryPopup.gui`: only `gui/processed/TextEntryPopup.gui` is ever
read, in any mode.

### Per-event folders (2026-10-22)

Each mode builds the whole list 1 and hands it over. The constructor of a
small scoped object (probably the class `GuiPathScoped`, name string
0x501fc0) is inlined at each call site: it sets list 1 (0x10b9d88) and a
flag at +0x8. Its destructor (0x1063bb4, 77 call sites; deleting variant
0x1063c2c) clears list 1 (0x10b9e40) and calls 0x10644d8 on the singleton at
GOT 0x1f6df30 (probably a style reload, not followed). So the folders apply
only while that screen code runs. 0x1063bb0 is the tail of that
constructor, not a separate setter.

| Mode | Function | List 1, in order |
|---|---|---|
| Quests | 0xf9ce84 (quest from 0xf94e68) | `"quests/"` + the quest's string at +0x70 (prefix built in code at 0xf9ceb0), then `quests/common` |
| Limited time series | 0xc40b00 | the series' own folder string, then by series type: type 1 -> `limited_time_series/common_community`; type 2 -> `limited_time_series/weekly_time_trial` (if the byte at +0x70 is set) and `limited_time_series/common_competition`; always last `limited_time_series/common`. Series id -1: only `common` |
| Ultimate Driver | 0xfe9d18 | the season's string at +0x128 (0xfdee4c copies it), then `ultimate_driver/common` |
| Exclusive Series | 0xc32438.. | `exclusive_series` only |
| Demo modes | see the table above | fixed `demo_modes/...` strings |

The LTS series record is 0x108 bytes, in a vector at +0x18 of the object at
+0x5e8 of the singleton from 0x10ab914, indexed by the series id. Its
string at +0x20 is pushed as is (0x9b2b78 = vector push_back), so it must
already hold the full path, e.g. `limited_time_series/koenigsegg`. The
Ultimate Driver season string is also used as is (full path, e.g.
`ultimate_driver/season_4`). Only quests get a prefix: the quest string
holds just the part after `quests/`.
Where those strings are filled in (the event data parsers) is not traced.
Inferred from the folder names on the phone: quest ids like `fearless`,
series folders like `limited_time_series/koenigsegg`, seasons like
`ultimate_driver/season_4`.

### Folder strings in the data files (2026-10-23)

Tom's `data/lud.dat.nct` (md5 `a06918c59e70f2afe20c04227c943f7b`) and
`data/events.dat.nct` (md5 `0a21c68abefbfcac00e7387f025e8012`), decrypted
with `tools/rr3_nct.py` (not in the repo). Searched for the folder names on
the phone.

**LTS folders are in `data/lud.dat.nct`** (loaded by the LTS code at
0xc77258, next to `ltscol.dat.nct`). The whole file parses as:

| Field | Type |
|---|---|
| count | u32 (349) |
| per record: id | u32 (e.g. 333, 440) |
| **folder** | u32 length + bytes, e.g. `limited_time_series/gameonix_porsche_718` |
| pair count | u32 |
| pairs | u32 length + key, u32 length + value |

The pairs are the series' UI assets and text keys: `background_image`,
`banner_background_transform`, `car_image`, `series_title`,
`series_title_short`, `sponsor_image`, `ttc_race_now_image`. Of the 349
folders, 258 use `/`, 84 use `\` (`limited_time_series\quanticfire_f430`),
1 is empty and 6 have no `limited_time_series/` prefix
(`gameonix_2017_bugatti_chiron`, `f1_2023_alfa_romeo`, `f1_2023_aston_martin`, `f1_2023_williams`, `f1_2023_ferrari`, `porsche_963_lmdh`). The id is
probably the series id that indexes the 0x108-byte record whose +0x20 is
read at 0xc40b78 (inferred).

**Older LTS series carry the folder in `data/events.dat.nct`:** 72 strings
from 0xd9b5fe to 0xd9f6fc, e.g. `limited_time_series/season_2`, `.../koenigsegg`,
each after two u32 unix times (e.g. 0x573a26c0 = 2016-05-16) and a u32
length. 64 distinct names, all with `/`.

**Quest and Ultimate Driver folders are in neither file.** `fearless` (a
quest folder) and `ultimate_driver/...` do not appear in `events.dat`,
`lud.dat`; nor in `qcol.dat` / `ltscol.dat` (record layouts from the code,
above).

### Quest and Ultimate Driver folder strings (2026-10-23, static)

Traced from the reads at 0xf9ce84 / 0xfe9d18 back to the parsers. Both
come from **other data files**: `jobs.bin.nct` and `gtlt.bin.nct`.
**Confirmed on Tom's files** (2026-10-23, not in the repo; see the end of
this section). Strings in both are read by
0x1375978: u32 length + bytes, as in `lud.dat`.

**Quests: `data/jobs.bin.nct`.**

| Address | What |
|---|---|
| 0x10b0b98 | `0x116adc8(..., "data/jobs.bin.nct")` (string 0x439c5f) |
| 0x116ae24 | -> `JobReader` 0x1170d74 (`JobReader.cpp`, `Invalid job data file version: %d`), given the QuestManager (GOT 0x1f6d720) |
| 0x1171048 | -> quest section 0xf957cc: u32 count, then one record per quest |
| 0xf959a4 | -> quest record reader 0xf84c98 into a temporary, then copied to quest entry + 8 (0xf958f0) |

Quest record (0xf84c98), in file order:

| # | Read | Stored at (record / quest entry) |
|---|---|---|
| 1 | u32 | +0x0 / +0x8 |
| 2 | string: **quest id** (the name `0xf94e68` looks up) | +0x8 / +0x10 |
| 3 | u32 (read, then overwritten: not used) | - |
| 4 | string: career type (`Featured`, `Flashback`, `Career`, `CareerDeprecated`; 0xf85444) | enum +0x280 |
| 5, 6 | u32 > 0 -> bool | +0x289, +0x28a |
| 7..9 | u32 | +0x2a8, +0x298, +0x2a0 |
| 10 | string: **asset folder** | +0x68 / **+0x70** |
| 11.. | more strings (+0x80, +0x98, ...), not followed | |

So the folder (e.g. `fearless`) is the 4th string of the quest record; the
code adds `quests/` (0xf9ceb0) for layouts and posters. The +8 offset
between record and entry is inferred from 0xf958f0 and from the id being at
+0x8 in the record and +0x10 in the entry.

**Ultimate Driver: `data/gtlt.bin.nct`.**

| Address | What |
|---|---|
| 0x10b1028 | `0xfceda8(mgr, "data/gtlt.bin.nct")` (string 0x3ff625, built inline). Errors: `UltimateDriverManager: Could not load from file: %s` |
| 0xfcee98 | data version check (`... the data version is not up to date (%d != %d)`), then a list of seasons |
| 0xfcf014 | -> season reader 0xfdd940 (with version 22) |
| 0xfe9d18 | layout folder = season +0x128 (getter 0xfdee4c), season found by name in the manager's map (0xfd3b6c) |

Season record (0xfdd940), in file order: string (+0x10), string (+0x28),
u32 (+0x40), u32 (+0x48), u32 (+0x50), u32 (time, converted), string,
u32 (+0x74), u32 (+0x98), u32 (+0x78), **string: layout folder (+0x128)**
(0xfddb10), string (+0xa0), ... (rest not followed). So the folder is the
**4th string** of a season record, stored as the full path (e.g.
`ultimate_driver/season_1`, matching the folders on the phone).

**Checked against the files (2026-10-23).**
- `gtlt.bin.nct` (688,288 bytes, md5 `d8875eafe19551855935684f74118322`):
  u32 version **22** (the value 0xfcf008 passes), u32 count **13**, then
  season 1 = `Season 1`, `GAMETEXT_GAUNTLET_SEASON_1`, 4 × u32 (start
  2015-11-30 19:00 UTC, end 2015-12-09 00:00 UTC, 604800, 300000),
  `2016 Aston Martin Vulcan`, 3 × u32 (3, 0, 4), **`ultimate_driver/season_1`**
  at 0x6e. All 13 folders `ultimate_driver/season_1` .. `season_13` are in
  the file, matching the 13 folders on the phone.
- `jobs.bin.nct` (3,559,930 bytes, md5 `857b634fa8bba36e97d97d40e23db948`):
  the quest section starts at 0x34a3d3 with count **182**; first record:
  u32 0, id `LeMans`, u32 710, career type `Career`, ..., folder `rtlm`.
  All 182 records parse with the layout above. Examples (id -> folder):
  `Speedrush` -> `speedrush`, `Bootcamp` -> `racing_school_advanced`,
  `Redline`, `MotorFiesta`, `FerrariChampionship` -> `F1` (folders are
  shared), `Le_Mans_2015_Audi` -> `lemans_pov`. 148 distinct folders,
  including `fearless`. The u32 before the career type is not 0 (710 here),
  so it is a real field, just not kept by this reader.

What follows:
- There is no flag for "plain" files, unlike the game text (which skips
  decryption for text starting with `GAMETEXT_`). A plain `.xml` dropped in
  `gui/processed` would be garbled before it is parsed, so an edited layout
  must be re-encrypted with the key (lib 0x49c8f8; `rr3_nct.py` does it).
- The parser is an unmodified pugixml (options 0x74).

## Layout format

Root element = the layout name (`<TextEntryPopup id="1906" version="-1">`).
Every widget is an element with `type`, a numeric `id`, an `id_string` (the
name the code looks up, e.g. `LBL_INVALID_USERNAME`) and a `GuiTransform`
child. Widgets nest (a label inside an image frame).

| Element | `type` | Seen attributes |
|---|---|---|
| `GuiTransform` | - | `x`, `y`, `width`, `height` (each with `...Rel` = fraction of the parent, `...Aspect`), `child_anchor`, `parent_anchor` (`TopLeft`, `TopCenter`, `Center`), `fullscreen` |
| `GuiLabel` | 11 | `text` (a `GAMETEXT_*` key **or** literal text), `font`, `r`/`g`/`b`, `anchor`, `wrapped`, `wrapMode`, `bestFit`, `max_pt`, `forceUppercase`, `scrolling`, ... |
| `ImageButton` | 109 | `imageOff`/`imageDown`/`imageDisabled`/`imageHover`, `imageMode`, `sound` |
| `GuiImageWithColor` | 10 | `image`, `mode` (`STRETCHED_BORDER`), `border_percentage_x/y`, `r`/`g`/`b`/`a` |

### `TextEntryPopup.gui` (promo code, our username, Facebook name)

| `id_string` | What | Position / size (fraction of screen) |
|---|---|---|
| `BTN_BACK` | `ImageButton`, `common/btn_back.png`, sound `menu_click_back` | x 0.0127, y 0.0117, 0.0596 × 0.0612, top left |
| `LBL_HEADING` | `text="GAMETEXT_ENTER_NAME"`, Conduit_Medium, white, not wrapped, no best fit | x 0.188, y 0.147, 0.492 × 0.032 |
| `LBL_INVALID_USERNAME` | `text="GAMETEXT_INVALID_NAME"`, Conduit_Medium, **red (255,0,0)**, `anchor="5"`, **not wrapped, no `bestFit`** | centred (TopCenter), y 0.2825, **0.492 × 0.025** |
| `FRAME_DISPLAY_TEXT` | input box image `common/code_input_box.png` | x 0.188, y 0.1875, 0.6 × 0.078 |
| `LBL_DISPLAY_TEXT` (inside the frame) | the typed text; placeholder `TEST TEST TEST`, Conduit_Bold, not wrapped | 0.969 × 0.66 of the frame |

### `BTN_BACK` in the code (2026-10-22)

**It is wired: tapping it closes the popup and calls the popup's callback
with a NULL text.**

| Address | What |
|---|---|
| 0xee9a4c | the layout is loaded with listener `popup+0x240`. Its vtable (vptr = 0x1e93a60) has the event handler at slot +0x10: thunk 0xeea2b4 (`this -= 0x240`) -> 0xeea184 |
| 0xeea184 | event handler. If event `w1 == 1` (a tap, inferred) and the widget's `id_string` is `BTN_BACK` (strcmp with 0x3feb99): JNI `hideKeyboardInput()V`, then calls the std::function at popup+0x3e0 with `const char *text = NULL`, then 0x14ea7cc (closes the popup, the same call submit makes) |
| 0xee981c / 0xee982c | popup+0x3e0 = copy of the create call's `x0` std::function: **the same callback submit uses** (0xee9424, there with the typed text) |
| 0xee9af4..0xee9b50 | the constructor hides `BTN_BACK` (0x10bd714, 0) only if byte +0x3a of its settings is set. 0xee96e4 (used by the create function 0x1511ed8, so promo code, username, Facebook name) always clears it (`strb wzr, [sp, #0x5a]` at 0xee9884): **the button is shown**. A second constructor (calls 0xee9954 at 0xee9fa0) takes the settings from its caller; not followed |

What follows:
- The button is the way to close the popup without a name. Android Back does
  not close it (it sends an empty Done, which the game refuses; see
  `analysis/leaderboard-username.md` section 7).
- Our username callback `name_set` (`tools/asm/rr3_username.s`) starts with
  `cbz x1, 9f`, so a NULL text returns without writing the file: Back keeps
  the old name. The promo handler 0x1516b1c also returns on NULL.
- Not tested in game: whether the button can be tapped while the keyboard is
  up (the keyboard view may cover the GL view).

### `TextEntryPopupLarge.gui`

Same `BTN_BACK`, but sound `menu_click`. `LBL_HEADING` is the **literal**
text `Enter your code:` (EuroFont_Demi, `bestFit`), not a key. The frame is
0.6 × 0.3 and `LBL_DISPLAY_TEXT` wraps (`wrapped="true"`, `max_pt="22"`,
`bestFit`). **No `LBL_INVALID_USERNAME`** in this layout.

What follows:
- `GAMETEXT_INVALID_NAME` and `GAMETEXT_ENTER_NAME` come from the layout, as
  inferred in `analysis/leaderboard-username.md` section 7 (now confirmed).
- **The popup has a back button** (`BTN_BACK`, top left), and the code
  wires it (see "BTN_BACK in the code" below).
- The red label is one line, about half the screen wide, with no wrap. A
  longer text (#104) is **shrunk to fit**, not cut off (see "How GuiLabel
  fits text" below).
- The popup looks up `LBL_INVALID_USERNAME` (0xee9aac) in both layouts.
  On the Large one it isn't found, and **every use checks for that**:

  | Address | What |
  |---|---|
  | 0xee9ac8 | not found -> 0xee9b04 stores NULL at popup+0x3b0 (no hide call) |
  | 0xee9574, 0xee95d0, 0xee96d4 | the input check (0xee94f4) loads popup+0x3b0 and skips SetVisible (0x10bd714) when it is NULL (`cbz` / `cbnz`) |
  | 0xee95e4..0xee95f0 | the "valid" result is still written to the global (GOT 0x1f72e70) |

  No other TextEntryPopup code reads +0x3b0 (the other `+0x3b0` loads in
  0xeea338.. belong to event-card code, not this class). So on the Large
  layout there is **no crash and no red line**, but an empty box is still
  refused on Done (`onKeyboardInputDone` reads the same global): the popup
  just stays open with no message.

## How GuiLabel fits text (2026-10-22)

**A label with no `max_pt` scales its text to fit its box. Text wider than
the box is drawn smaller, not cut off or run past the edge.** The
`bestFit` attribute on labels is not read at all (no such string in the
lib); the fitting is on by default.

### Attributes -> label fields (parser 0x10d97xx..0x10d9d50)

| Attribute | Field | Attribute | Field |
|---|---|---|---|
| `font` | +0x260 (font id) | `anchor` | +0x2d4 (bits: 0 = h-centre, 1 = right, 2 = v-centre, 3 = bottom; inferred from 0x10d9634..0x10d9698) |
| `r` `g` `b` | +0x240..+0x242 | `anchorInBox` | +0x2d8 |
| `a` | +0x314 (float, default 1) | `wrapped` | +0x2d9 |
| `max_pt` | +0x318 (float, default 0) | `forceUppercase` | +0x2da |
| `leading` | +0x2e0 (float, default 1) | `wrapMode` | +0x2dc (enum, `WordWrap` ...) |
| `scrolling` | +0x340 | `bestFitLineCount` | +0x304 |
| `bestFitResizeRect` | +0x301 | `measureWithLineHeight` | +0x302 |
| `strike_through` | +0x300 | `vertAlignStyle` | (Legacy / IncludeDescender / IgnoreDescender) |

Box in pixels: +0x160 x, +0x164 y, +0x168 width, +0x16c height. Measured
text: +0x2e4 width, +0x2e8 / +0x2ec line height.

### Layout 0x10d67bc (called from SetText 0x10d5f38 at 0x10d6128 and from resize paths)

1. `max_pt > 0.001`: **`max_pt` is a maximum, not a fixed size** (0x10d7264,
   see below).
2. **`max_pt` = 0 (both TextEntryPopup labels):** auto-fit.
   - Measure at size slot 8 of the font (each font has 9 size slots, 72-byte
     rows at GOT 0x1f6f8f0) with 0x10d7504.
   - Pick the slot from `sqrt(box / measured) * 8`, clamped to 1..8.
   - Then search a scale factor: grow or shrink in steps of 0.1, 0.05,
     0.025, 0.0125, 0.003 (shrink loop: 0.1 halving down to 0.005) until the
     measured text just fits the limiting side of the box.
3. 0x10d7504(label, boxW, boxH, mode, scale) returns (extent × scale, axis):
   - not wrapped, not scrolling: compares `boxW / textW` with
     `boxH / lineH`. If width is the tighter one it returns the text width
     (axis 2), else the line height (axis 1). So a short text is sized by
     the box height, a long one by the box width.
   - wrapped (`wrapMode` 2..5) or scrolling: line height × scale (axis 1).
4. `scrolling` = 1: 0x10d94e0 scrolls the text (marquee) when it is wider
   than the box, instead of shrinking.

### `max_pt` path (0x10d7264)

`max_pt` is the largest size the text may have. If the text fits the box at
that size it is used; if not, it shrinks, but **not below about 8 pt**.

1. Size in pixels = `max_pt` × UI scale. UI scale = 0x10e2cb8 = a screen
   value / 640 (inferred: screen height against a 640-pixel reference).
2. Font slot = 0x10d7cd8: the first of the font's 9 slots whose native size
   is ≥ the wanted size (9 = none -> the label is left as is).
3. Measure (0x10d7b18). If width ≤ box width (+0x178) and height ≤ box
   height (+0x17c): done.
4. Else 0x10d7eb8: bisection between the `max_pt` size and a lower bound
   `max(8 × UI scale, min(boxW/textW, boxH/textH) × size − 1)`. At most 9
   steps, stops when the two ends are < 0.0625 apart. It keeps the largest
   size that fits.
5. If no size fitted, it uses the lower bound anyway. With the 8 pt floor
   the text then still overflows the box (how overflow is drawn is not
   traced).
6. The result goes in +0x268 (font), +0x2e4/+0x2e8 (measured size) and
   +0x308 (scale against the slot's native size).

Difference from the auto path: auto (no `max_pt`) also **grows** short text
to fill the box and has no minimum size. `max_pt` never grows past
`max_pt` and stops at about 8 pt.

### For `LBL_INVALID_USERNAME` (#104)

Box 0.492 × 0.025 of the screen, not wrapped, not scrolling, `max_pt` 0.
"Invalid username. Please try a different name." (46 characters) is already
sized by one of the two sides. A longer text keeps one line and gets a
smaller font, in proportion to its length (inferred from the code, not
seen in game). Very long text gets hard to read; the loop has no minimum size
other than scale > 0.

## Open / untested

- How a label draws text that still overflows (only possible with `max_pt`, at the 8 pt floor).
- ~~Test in game: tap `BTN_BACK` with the keyboard up.~~ Answered
  2026-11-02 (b48, `username@v4`, Tom): Back keeps the name (#104, #113;
  noted by session review A, 2026-11-06).
- Whether `lud.dat` records are matched to the LTS series by their id
  (inferred, not traced), and how a folder with `\` or without the
  `limited_time_series/` prefix is handled.
- Which `eds/` profile Tom's phone loads, and whether any
  `*_480x320.gui` files exist (only matters if a plain layout is missing).
- A separate decoder tool is not needed: `tools/rr3_nct.py` already
  decrypts and re-encrypts `.gui` files.
