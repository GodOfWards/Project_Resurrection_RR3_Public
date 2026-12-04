# PC port: "Clear data" deletes only the port's own folders (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-clear-data.md](../pc-clear-data.md). Issue #1223, review
finding V4
(../../analysis/pc-security-review-v1.3.md;
its line numbers are from `294e0ba`). Base: `main` at `f511030`.
Every changed line carries a `// PRR:` comment.

## Files

| File | Change |
|---|---|
| `port/src/port_folder_marker.h` | **New**, header-only: marker name, `PortWorkBinsRoot`, `PortWorkBinsIsNested`, `HasPortFolderMarker`, `WritePortFolderMarker`, `PortFolderHoldsOnlyPortEntries`, `MarkPortFolderIfOurs`. Header-only because `vfs.cpp` (`rr3_bionic`) and `dist_tools.cpp` (`rr3_config_lib`) both use it |
| `port/src/vfs.cpp` | `LayeredVfs::Initialize`: one call, `MarkPortFolderIfOurs(userdata_dir_, Userdata)`, after `_proc` is made |
| `port/src/dist_tools.cpp` | `ExtractArm64LibsFromApk`: one call on success, `MarkPortFolderIfOurs(PortWorkBinsRoot(out_arm64_dir), WorkBins, out_arm64_dir)`. `ClearPortRuntimeFolders` replaced; new `MakeClearDataGuard`, `ResolveClearTargets` and helpers (`ClearCanon`, `ClearPathWithin`, `ClearSamePath`, `KnownFolder`, `CheckClearTarget`, `ZipEntryCount`). Includes `knownfolders.h`, `shlobj.h` |
| `port/src/dist_tools.h` | `ClearDataGuard`, `ClearDataTarget`, the three declarations; `ClearPortRuntimeFolders` takes a guard and a backup folder instead of `readonly_files_dir` |
| `port/src/configurator.cpp` | `HitKind::BtnClearData` handler only: the copied walk-up is gone; check first, list the targets, back up, delete |
| `port/CMakeLists.txt` | `rr3_config_lib` links `shell32`, `ole32`; new `test_clear_data` target |
| `port/tests/test_clear_data.cpp` | **New** test of the target checks, the marker and the backup |
| `port/tests/test_input_resize.cpp` | The existing `ClearPortRuntimeFolders` case uses the new signature and checks that Extract marked `work_bins` |

Shared functions touched: `LayeredVfs::Initialize` and
`ExtractArm64LibsFromApk`, one added call each, nothing else changed.
Not touched: `EnsureDepotOverlayConsistent` and its calls (V5's session),
`discord_rpc.cpp` (V3's session).

## The marker

- Name `.prr-port-folder`, a one-line text file:
  `Project Resurrection PC port: userdata folder made by the port. The launcher's "Clear data" may delete this folder.`
  (`work_bins` for the other).
- **Written by `MarkPortFolderIfOurs`** only when the folder has no marker
  and `PortFolderHoldsOnlyPortEntries` is true:
  - **Userdata**: every top-level entry is one of the folders `doc`,
    `cache`, `.depot`, `apk`, `_proc`, `doc_backup_*`, or one of the files
    `device_uid.txt`, the marker. Names are compared case-insensitively.
    Only the top level is checked (inside `doc` the game writes what it
    likes).
  - **WorkBins**, nested form (`work_bins_dir` ends in `lib\arm64-v8a`):
    the root holds only `lib` (+ marker); `lib` holds only `arm64-v8a`;
    that holds only regular `*.so` files.
  - **WorkBins**, flat form: the root holds only regular `*.so` files
    (+ marker).
  - Any symlink entry, or the folder itself being a symlink, fails.
- **Where:** `LayeredVfs::Initialize` runs at every game start, before the
  game lib. On a fresh install `userdata` then holds only `.depot`, `apk`,
  `cache`, `doc`, `_proc`, so it is marked on the first start. Note that
  `EnsureDepotOverlayConsistent` and `EnsureApkResExtracted` already make
  `userdata` earlier in `main.cpp`; this is why the rule is "holds only port
  files" and not "the port just created it". `ExtractArm64LibsFromApk`
  marks the `work_bins` root after a successful extract.
- A player's empty folder chosen as `userdata_dir` is marked too, once the
  port has filled it with its own entries. Everything in it is then the
  port's, so this is safe.

## `PortWorkBinsRoot`

`work_bins_dir` normalised (a trailing separator dropped). If its last two
components are `lib` and `arm64-v8a` (any case) and the parent of `lib` is
a named folder, the root is that parent. Otherwise the root is
`work_bins_dir`. No other searching: the old 3-level walk looking for a
folder named `work_bins` is gone, in `ClearPortRuntimeFolders` and in the
launcher's copy of it.

## `MakeClearDataGuard(cfg)`

`keep` (never deleted, nor any folder containing one):

- `GetExecutableDir()`;
- the base folder: parent of the default `userdata_dir` from
  `ApplyPortableDefaultPaths` (the exe folder, or `port\` in a dev build);
- the folder of `ResolveDefaultConfigPath()` (the ini);
- `cfg.apk_path` and its folder;
- `cfg.readonly_files_dir`;
- `SHGetKnownFolderPath` for `Profile`, `Desktop`, `Documents`,
  `Downloads`, `Pictures`, `Music`, `Videos`, `RoamingAppData`,
  `LocalAppData`, `ProgramFiles`, `ProgramFilesX86`, `Windows`, `Public`,
  `PublicDesktop`, `PublicDocuments`, `ProgramData`, `SavedGames`,
  `SkyDrive` (OneDrive). A folder Windows doesn't return is skipped.

`data_dir` = `cfg.readonly_files_dir` (nothing inside it is deleted).
`default_userdata` = the default `userdata_dir` (`<base>\userdata`).

## `ResolveClearTargets(userdata_dir, work_bins_dir, guard, out, status)`

Candidates: `userdata_dir` (Userdata) and `PortWorkBinsRoot(work_bins_dir)`
(WorkBins). For each, `CheckClearTarget`, in this order:

1. Empty setting: skipped.
2. `is_symlink`: refused.
3. Doesn't exist: skipped.
4. `GetFileAttributesW` has `FILE_ATTRIBUTE_REPARSE_POINT` (junctions,
   which MSVC's `is_symlink` doesn't report): refused.
5. Not a directory: refused.
6. `ClearCanon` (`weakly_canonical`, else `absolute` + `lexically_normal`;
   trailing separator dropped) is a root or has no relative part: refused
   ("drive root").
7. Any `keep` entry lies inside it or equals it (component-wise,
   case-insensitive): refused.
8. It lies inside `data_dir`: refused.
9. Marker present: accepted ("made by the port").
10. `PortFolderHoldsOnlyPortEntries`: accepted ("no marker yet, holds only
    port files").
11. Userdata only: same path as `default_userdata` **and**
    `_proc\cpuinfo` exists: accepted ("default userdata folder from an
    older version"). The port rewrites that file at every start, so it
    shows the port used the folder. This is the migration for installs
    whose `userdata` the game has already written into.
12. Otherwise refused.

Any refusal: `out` cleared, `false`, status lists each refusal and ends
"Nothing was deleted. Check the folder settings, or delete the folders by
hand." Two candidates naming the same folder become one target. No
targets: `true`, "userdata and work_bins folders are already absent."

## `ClearPortRuntimeFolders(userdata_dir, work_bins_dir, guard, backup_dir, status)`

1. `ResolveClearTargets`; stop on failure or no targets.
2. If `userdata` is a target and `userdata\doc` has files
   (`CountFilesInDir`, recursive):
   - `backup_dir` must resolve and must not lie inside a target, else stop;
   - `ExportSaveFile(userdata_dir, backup_dir\prr_clear_backup_<YYYYMMDD_HHMMSS>.zip)`
     (the same zip writer as **Export save**);
   - `ZipEntryCount` reads the zip's End of Central Directory; it must
     equal the file count (`ExportSaveFile` silently skips a file it can't
     open);
   - any failure: "Could not back up the saves (…). Nothing was deleted."
3. `remove_all` each target. Errors are listed with the backup path.
4. Success: "Deleted N folder(s)." plus "Saves backed up to <zip>."

The launcher passes `GetExecutableDir()` as `backup_dir`.

## Launcher (`configurator.cpp`, `BtnClearData`)

1. `MakeClearDataGuard(cfg)`, `ResolveClearTargets`.
2. Refused: red toast "Clear data refused", error box with the reasons.
   Nothing there: info box.
3. Yes/No box (default No) listing each target folder and the backup
   folder: "Your saves (userdata\doc) are first backed up to a zip in: …
   If the backup fails, nothing is deleted."
4. Yes: `ClearPortRuntimeFolders(..., guard, GetExecutableDir(), st)`;
   result box as before.

## Tests

`tests/test_clear_data.cpp` (new target `test_clear_data`, links
`rr3_config_lib` only). All folders under `%TEMP%\prr_test_clear_data`, with
a hand-built guard, so no real folder is ever a target. It checks:

- `PortWorkBinsRoot` / `PortWorkBinsIsNested`: default form, upper case,
  flat form, a `work_bins` name higher up is not searched for, empty;
- refused: home, Desktop, a parent of everything, the exe folder, the APK
  folder, a parent of the data folder, the data folder, a folder inside
  it, `work_bins_dir` = Desktop, a drive root with an empty guard, a file;
- unmarked custom `userdata`: accepted with only port entries, refused with
  a stray file, accepted once marked;
- migration: default `userdata` with a game file is refused without
  `_proc\cpuinfo` and accepted with it; the same content elsewhere is
  refused;
- `work_bins`: nested and flat forms accepted with only `.so` files,
  refused with anything else; a `lib\arm64-v8a` inside a project folder is
  refused;
- `MarkPortFolderIfOurs` marks clean folders and leaves others alone;
- one refused target: nothing deleted, no backup;
- backup can't be written (folder under a file) or would be inside a
  target: nothing deleted;
- normal clear: both folders gone, one `prr_clear_backup_*.zip` in the exe
  stand-in, the exe stand-in and Desktop stand-in untouched;
- no saves: no backup written.

Run in this session: only the marker header's logic, compiled with clang
on Linux and run (a scratch harness, not committed: nested/flat roots,
trailing separator, case, marker writing, stray files, symlinked entries and
a symlinked folder). The Windows test and the zig/MinGW syntax check were
not run. **Untested until Tom builds it.**

## Since upstream v1.3.1 (merged 2026-12-02): Delete version

Upstream removed `HitKind::BtnClearData` and added `BtnDeleteVersion`,
calling `DeleteVersionProfile`. Every step, the old code and the tests:
[pc-upstream-merges-details.md](pc-upstream-merges-details.md) (items 6,
9, 10, 11). Changes to the code above:

- `port_folder_marker.h`: `PortFolderKind::VersionRoot`.
  `PortFolderHoldsOnlyPortEntries` for it accepts only the folders
  `userdata` and `work_bins`, the files `profile.ini` and the marker, no
  links. The marker text says "version".
- `MakeClearDataGuard`: `<base>\versions` added to `keep`.
- `ClearPortRuntimeFolders`: the backup-and-delete half moved to
  `BackupSavesThenRemove(targets, userdata_dir, saves_go, backup_dir,
  status, backup_note)`, unchanged in behaviour.
- `DeleteVersionProfile(base, id, guard, backup_dir, status)`: empty id →
  `ClearPortRuntimeFolders` on `<base>\userdata` and
  `<base>\work_bins\lib\arm64-v8a` with `default_userdata =
  <base>\userdata`. Otherwise: `IsSafeVersionProfileId(id)`; absent →
  done; `<base>\versions` not a link or reparse point; `CheckClearTarget`
  on `versions\<id>` (kind `VersionRoot`, `default_userdata =
  versions\<id>\userdata`); inside `<base>\versions` and not it;
  `ResolveClearTargets` on its `userdata` and `work_bins\lib\arm64-v8a`;
  then `BackupSavesThenRemove` with the version folder as the one target.
- `ExtractApkToVersionProfile`: `MarkPortFolderIfOurs` on the version's
  `work_bins` root and `userdata` after copying the libs, and on the
  version folder after `profile.ini` is written.
- Launcher, `BtnDeleteVersion`: `MakeClearDataGuard(cfg)`, backup folder
  `GetExecutableDir()`. The Yes/No box (default No) lists the folders
  (for the legacy case, `<base>\userdata` and `<base>\work_bins`, what is
  really deleted; upstream showed `cfg.userdata_dir`) and the backup
  folder.
- `BtnOpenVersionDir`: safe id only; `explore` only if it is a folder.

Tests: `tests/test_clear_data.cpp` new block (Windows, not run here);
`tests/test_version_profiles.cpp` (portable, run on Linux: passes).
**Untested until Tom builds it.**

## Since upstream `4de1e25` (merged 2026-12-03): New version

- `CreateVersionProfile` (upstream's **New** button) makes
  `versions\<id>\userdata`, `work_bins\lib\arm64-v8a` and `profile.ini`.
  It now marks the version's `work_bins` root, `userdata` and, last, the
  version folder (`MarkPortFolderIfOurs`), as Extract does. So Delete
  accepts the folder after the game has written its files there.
- The name: `VersionProfileIdFromName` refuses device names with a
  reason; every other typed name stays inside `versions\`
  ([pc-upstream-merges-details.md](pc-upstream-merges-details.md), item 20).
- Delete box: upstream's "This removes:" wording, with our paths and the
  backup lines (item 14 there). `DeleteVersionProfile` unchanged except
  wording ("is already gone", "Deleted versions/<id>."), and the legacy
  case now also removes `<base>\profile.ini` after the folders go.
- `BackupSavesThenRemove`: "Deleted 1 folder." / "Deleted N folders.".

Tests: new cases in `tests/test_clear_data.cpp` (Windows, not run).
**Untested until Tom builds it.**

## Since upstream `cc69c45` (merged 2026-12-03): 32-bit versions

- **`port_folder_marker.h`:** `PortIsAbiDirName` (`arm64-v8a`,
  `armeabi-v7a`, any case). `PortWorkBinsRoot` takes either as the leaf
  of a nested `lib\<abi>` root. The `WorkBins` content rule for a nested
  root: `work_bins` holds only `lib` (and the marker); `lib` holds only
  ABI folders, each with only regular `*.so` files
  (`OnlyAbiDirsOfSoFiles`). Before, `lib` had to hold exactly
  `arm64-v8a`.
- **`ExtractApkToVersionProfile`:** marks `PortWorkBinsRoot(dst_abi)`
  (upstream renamed `dst_arm64`). Before upstream's two `remove_all`
  calls, `PrrCheckAbiDirRemovable(versions_root, abi_dir)`
  (`dist_tools.cpp:2531`) checks each: the path lies under
  `versions\`; no component from `versions` down to the ABI folder is a
  link or reparse point (`PrrIsLinkOrJunction`: `is_symlink` or
  `FILE_ATTRIBUTE_REPARSE_POINT`; checking stops at the first folder that
  doesn't exist); the ABI folder is a folder holding only regular `*.so`
  files. Both are checked before either is deleted; a refusal removes
  `versions\.staging`, deletes nothing else and returns "Refused: <path>
  … Nothing was deleted."
- **Delete version and the legacy Delete:** unchanged; they still pass
  `…\work_bins\lib\arm64-v8a`, whose root is `work_bins` either way,
  and the content rule above accepts a 32-bit `work_bins`.
- **Tests:** `test_version_profiles.cpp` (portable, **run here: passes**)
  and `test_input_resize.cpp` (Windows, needs the 3.6.0 APK); cases in
  [pc-upstream-merges-details.md](pc-upstream-merges-details.md).
**Untested until Tom builds it.**
