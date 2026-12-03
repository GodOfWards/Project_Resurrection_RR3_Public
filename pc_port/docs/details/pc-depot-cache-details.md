# PC port: depot-cache clearing, details (V5)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-depot-cache.md](../pc-depot-cache.md). Finding:
V5 of ../../analysis/pc-security-review-v1.3.md.
Issue #1223. Base: `main` at `743acf2` (after V4, "Clear data") (upstream v1.3.0, fork `294e0ba`,
plus our changes; [../pc-upstream-merges.md](../pc-upstream-merges.md)).

## 1. How RR3 writes the cache list (from the Android notes)

From [../../../analysis/asset-download.md](../../../analysis/asset-download.md):

- `files/.depot/asset_list_base.txtCache.txt`: magic `0xa4f6f39d`, then
  the cache version on the first line (`7469`, which is also the client
  number sent in every `CC_Sync.php` request), then `path\tmd5` lines
  (§4). The writer is around 0x1cd65e0; the loader is 0x1cd1440.
- At start-up, if the version line differs from the client number, the
  game purges the unreferenced entries and rewrites the cache (§14.2,
  "Also worth checking in iOS data").
- The game trusts the cache, not the disk: a file listed as present is
  not downloaded again (§4).
- The list is the same in the four GPU zips (§9.1), and download packs
  hold every GPU's files, so data for another GPU has the same list.

`ReadDepotCacheBuildId` (`dist_tools.cpp`) reads that first line. In
upstream v1.3.0, `EnsureDepotOverlayConsistent` cleared `userdata/.depot`
when `ReadDepotCacheBuildId(data folder)` ≠ `ReadDepotCacheBuildId(userdata)`.
With data whose version line is not the lib's client number, the game's
rewrite makes them differ after every start, so every start cleared.

## 2. Code changes

Every change is marked `// PRR:` in the code.

### `src/prr_depot_stamp.h` (new)

Plain C++17, no Windows or game headers, namespace `prr_depot`:

- `Stamp { valid, build_id, cache_size, data_dir }`.
- `FormatStamp` writes:

  ```
  prr-depot-stamp 1
  build=<first line of the data folder's cache list, or empty>
  size=<its size in bytes, or 0>
  dir=<data folder, weakly canonical>
  ```

- `ParseStamp` accepts only that format (CRLF tolerated). Anything else
  gives `valid = false`: an empty file, upstream's `.depot_source.txt`
  (a path only), another magic, a missing `build=` or `size=`, a size
  that is not 1–19 digits.
- `DecideAction(data_has_depot, saved, data)`:

  | Case | Action |
  |---|---|
  | data folder has no `.depot` | `Keep` |
  | no valid stamp | `Adopt` (write the stamp, delete nothing) |
  | `build_id` or `cache_size` differ | `Clear` |
  | otherwise (path may differ) | `Keep` |

### `src/dist_tools.cpp`, `src/dist_tools.h`

- `#include "prr_depot_stamp.h"`.
- `EnsureDepotOverlayConsistent` gains an optional `bool* out_cleared`
  (default `nullptr`), so existing callers compile unchanged.
- No data-folder `.depot`: unchanged (creates `userdata/.depot`, keeps it).
- Otherwise it builds the current `Stamp` from the data folder: build id
  (`ReadDepotCacheBuildId`), size of `.depot/asset_list_base.txtCache.txt`
  (`file_size`, 0 if missing), path. It reads
  `userdata/.depot/.prr_depot_stamp.txt` (at most 8 KiB) and parses it.
- `Clear`: `remove_all(userdata_dir / ".depot")`, recreate, write the
  stamp, `*out_cleared = true`, status
  `Cleared the download cache (userdata/.depot): the data folder changed (cache build A -> B). Saves are kept.`
- `Adopt`: create the folder, write the stamp, status
  `Recorded the data folder for the download cache (cache build B); nothing deleted.`
- `Keep`: create the folder, no status.
- The removed path is still only ever `userdata_dir / ".depot"`; it is
  never built from file contents. `userdata/doc/` is never touched.
- Upstream's `.depot_source.txt` is no longer read or written. An old one
  stays in place until the next clear, which is harmless.

### `src/configurator.cpp`

- **Extract** (`BtnExtractApk`): passes `&dep_cleared`; when set, the
  status line is appended to the "Extraction complete" message.
- **Browse data folder** (`BtnBrowseData`): after a folder passes
  `NormalizeGameDataDir`, runs `EnsureDepotOverlayConsistent`. When it
  cleared, a message box tells the player:
  "This data folder is different from the one the download cache was
  made for, so the cache (userdata\.depot) was cleared. Assets missing
  from the data folder will be downloaded again in Online mode. Your
  saves are kept."

### `src/main.cpp`

The call at start is unchanged; a `PRR:` comment says what it now does.
It still logs any status line (`[RR3] …`). It clears only on a stamp
mismatch: a data folder typed by hand in the launcher's edit box, or an
ini edited outside it, is caught here. Clear + log at start was the
plan's recommendation; Tom gave the go-ahead on 2026-12-02 without
choosing between it and log-only, so it is open to change.

### Tests

- `tests/test_depot_stamp.cpp` (new, CMake target `test_depot_stamp`):
  format/parse round trip, CRLF, rejected stamps (including upstream's
  path-only file), and every `DecideAction` case: the V5 case (same data,
  game rewrote userdata) keeps; moved data keeps; another build id,
  another list size, or a list gained or lost clears; no data `.depot`
  keeps; no stamp adopts.
- `tests/test_input_resize.cpp`, the existing depot block updated in
  place (Windows only): a userdata list with another build id plus a
  downloaded file are **kept** on the first and second run (stamp
  written); after the data folder's list changes they are cleared, the
  stamp is rewritten, and `doc/character.2.dat` is kept; with no data
  `.depot` the downloads are kept. Upstream's old check (clear on the
  first run) is replaced, since that is the V5 behaviour.

## 3. Checks done here

- `test_depot_stamp`: built with `g++ -std=c++17 -Wall -Wextra -Werror`
  and run on Linux: all pass. `clang++ -fsyntax-only` with the same flags:
  clean.
- `zig c++ -target x86_64-windows-gnu -std=c++20 -Wall -Wextra -c` (zig
  0.13.0, MinGW headers; zlib 1.4 and SDL2 2.32.10 headers, sha256 checked
  against `third_party.lock.json`):
  - `configurator.cpp`, `main.cpp` and `tests/test_input_resize.cpp`
    compile. The one warning (`configurator.cpp:820`, missing
    `rcMonitor` initialiser) is upstream's.
  - `dist_tools.cpp` stops at one error, `dist_tools.cpp:378`
    (`std::to_string` of a file-time count is ambiguous under libc++).
    That line is upstream's, and `main` gives the same error. It is not
    in the new code, and MSVC accepts it.
- Not built with MSVC, not linked, not run on Windows.

md5 after the change: `prr_depot_stamp.h` `57f50563b418aba008c13b31e23d40e5`,
`dist_tools.cpp` `ff90584ca92238bccf3b3ace9dc39439`,
`dist_tools.h` `f276e33d8a4a9df82d9ce2078442c42f`,
`configurator.cpp` `4efcb4d515dede703f04738009b720d0`,
`main.cpp` `a102fd4aa07f5224f36257e1a9875f9a`,
`test_depot_stamp.cpp` `7a6b2a709b1c088bb9507995434c39d0`,
`test_input_resize.cpp` `3c0979092723da268706e0baca0a8cae`,
`CMakeLists.txt` `81b938410f49404c639e73bb62072c6c`.

## 4. To test on Windows (Tom)

1. Build; run `test_depot_stamp` and `test_input_resize`.
2. With 14.0.1 data, start the game twice. The log shows `Recorded the data
   folder …` once, then nothing. `userdata/.depot/.prr_depot_stamp.txt`
   exists.
3. Online: let a few assets download, quit, start again. They are not
   downloaded again, and the log shows no `Cleared …` line.
4. Browse to another data folder (another version, or a different cache
   list): the note appears, `userdata/.depot` holds only the stamp, and
   `userdata/doc/` is unchanged.

## 5. Since upstream v1.3.1 (merged 2026-12-02)

- `EnsureDepotOverlayConsistent` is unchanged. Its callers pass
  `cfg.userdata_dir`, which `ApplyPortableDefaultPaths` (at load) and
  `LoadVersionProfileMeta` (on a switch) set to
  `<base>\versions\<id>\userdata` for a version: the stamp lives in that
  version's `.depot`.
- Callers: `main.cpp` (game start, unchanged), `BtnBrowseData` (ours, now
  followed by upstream's `SaveVersionProfileMeta`), and
  `ExtractApkToVersionProfile` (upstream's call, now with `&dep_cleared`;
  the note goes into the Extract status, replacing our call in the old
  `BtnExtractApk`).
- A version switch doesn't run the check: the version's data folder and
  cache come as a pair from its `profile.ini`; the next game start checks.
