# PC port: "Clear data" deletes only the port's own folders

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes V4 of the security review
(../analysis/pc-security-review-v1.3.md),
issue #1223. Every detail and changed line:
[details/pc-clear-data-details.md](details/pc-clear-data-details.md).
**Untested:** never built with MSVC or run on Windows. Only the marker
logic (`port_folder_marker.h`) was compiled and run, on Linux with clang.
The Windows syntax check with zig was not run in this session.

## What was wrong

The launcher's **Clear data** button (Files & saves) deleted two folders:

- `userdata_dir`, whole, saves included, with **no backup**;
- a `work_bins` folder, found by walking up from `work_bins_dir`. If none
  was found, it deleted `work_bins_dir` itself, whatever it was.

Its safety check refused only drive roots and the data folder itself.
A mistyped or hand-edited path, or an ini from someone else, could make one
click (after a Yes) delete the Desktop, Documents, the user's home, or a
folder that holds the game data or the APK.

## What changes

- **A marker file.** The port writes `.prr-port-folder` into:
  - `userdata`, when the game starts (`LayeredVfs::Initialize`);
  - the `work_bins` root, after **Extract** (`ExtractArm64LibsFromApk`).

  The marker is written only while the folder holds nothing but the port's
  own files. A folder the user already had, with their own files in it, is
  never marked.
- **Every target is checked before anything is deleted.** A target is
  refused when:
  - it is a link or junction, a file, or a drive root;
  - it is, or contains, a protected folder: the exe folder, the port's base
    folder, the ini's folder, the APK (file or folder), the game data folder,
    the user's home, or a Windows shell folder (Desktop, Documents,
    Downloads, Pictures, Music, Videos, AppData, Program Files, Windows,
    Public, ProgramData, Saved Games, OneDrive);
  - it is inside the game data folder;
  - it has no marker and holds files the port did not make.

  If any target is refused, **nothing is deleted** and the box says why.
  Folders *inside* the exe or APK folder stay allowed: the default
  `userdata` and `work_bins` are there.
- **No more searching for `work_bins`.** The root is `work_bins_dir`
  itself, or two levels up when `work_bins_dir` ends in `lib\arm64-v8a` (the
  default `work_bins\lib\arm64-v8a`). Nothing else.
- **The saves are backed up first.** `userdata\doc` is zipped to
  `prr_clear_backup_<date>_<time>.zip` in the exe folder, with the same
  writer as **Export save** (.zip). The zip's file count is checked against
  `doc`. If the backup fails, nothing is deleted.
- **The Yes/No box lists exactly the folders that will go** and where the
  backup goes. Default is still No.

## Since upstream v1.3.1: Delete version

Upstream v1.3.1 (merged 2026-12-02) removed the **Clear data** button.
Each extracted APK now has its own folder, `versions\<id>\` (its
`userdata`, `work_bins` and a `profile.ini`), and the Version row on
Files & saves has **Open** and **Delete**. Upstream's Delete had no
checks and no backup. Ours:

- **Delete on "Default (legacy)"** (the old `userdata` and `work_bins`
  next to the exe) is exactly the Clear data above: same checks, same
  box, same backup.
- **Delete on a version** checks, before anything goes:
  - the version name is one the port makes (letters, digits, `.`, `_`,
    `-`; no `..`, no device names like `CON`). Upstream cleaned up the
    name first, which could point at a different folder;
  - the `versions` folder and the version folder are real folders, not
    links or junctions;
  - the version folder lies inside `versions` and holds no protected
    folder (the list above, plus `versions` itself);
  - the version folder carries the marker, or holds only `userdata`,
    `work_bins`, `profile.ini`;
  - its `userdata` and `work_bins` pass the Clear data checks. An old
    unmarked `userdata` with game files is accepted only as that
    version's own `userdata`, with the port's `_proc\cpuinfo`.
- **The saves are backed up first** (`userdata\doc` to
  `prr_clear_backup_<date>_<time>.zip` next to the exe), as for Clear
  data. The box names the folder and the backup folder. If any check or
  the backup fails, nothing is deleted.
- **Extract marks** the new version folder, its `userdata` and its
  `work_bins` while they hold only port files.
- **Open** opens only a version folder (never a file).

## Since upstream v1.4.0: 32-bit versions

Upstream `cc69c45` (merged 2026-12-03) extracts a 32-bit APK's libraries
to `work_bins\lib\armeabi-v7a`, and **Extract now deletes** a version's
`lib\arm64-v8a` and `lib\armeabi-v7a` before copying the new libraries
in. Ours:

- `work_bins\lib\armeabi-v7a` counts like `lib\arm64-v8a`: Extract
  marks `work_bins`, and Delete accepts it.
- Before Extract deletes either folder: no link or junction from
  `versions` down to it, and it holds only `.so` files. Otherwise
  nothing is deleted and Extract stops with "Refused: …".

## Installs made before this change

Folders made by an older version have no marker. They are handled like
this:

| Folder | Accepted when |
|---|---|
| `work_bins` | It holds only `lib\arm64-v8a\*.so` and/or `lib\armeabi-v7a\*.so` (or, for a custom `work_bins_dir`, only `*.so` files). The next **Extract** also marks it. |
| `userdata` | It holds only port entries (`doc`, `cache`, `.depot`, `apk`, `_proc`, `doc_backup_*`, `device_uid.txt`). The next game start also marks it. |
| `userdata` with game files in it | Only at the default path (`<exe folder>\userdata`) and only if `_proc\cpuinfo` (written by the port at every start) is there. |

Anything else is refused. A player with a custom, unmarked `userdata` that
the game has written into must delete it by hand. That is the cost of
never guessing.

## Known limits

- **`device_uid.txt` is not in the backup.** It sits in `userdata`, next to
  `doc`, and goes with it. If the server keys players by it, a cleared
  install may come back as a new device. Proposal: copy it next to the
  backup zip as well (not done here).
- Files a player puts in a **marked** folder later go with it. The box
  shows the folder before Yes.
- The default-path rule trusts `<exe folder>\userdata`. A player who points
  `userdata_dir` at another folder of that name elsewhere gets no such
  pass.
- Links *inside* a target: MSVC's `remove_all` should remove a junction
  without following it. Not verified on Windows (review §6).

## To test (Tom)

1. Fresh folder, **Extract**, start the game once: `userdata\.prr-port-folder`
   and `work_bins\.prr-port-folder` exist.
2. Play, then **Clear data**: the box lists both folders; Yes deletes them;
   `prr_clear_backup_*.zip` in the exe folder opens and holds `doc`.
3. Set `userdata_dir` to the Desktop (or `C:\Users\<you>`) in the launcher,
   **Clear data**: refused, nothing deleted.
4. Set `work_bins_dir` to a folder with other files: refused.
5. An old install (no markers) at default paths: **Clear data** works.
6. Make the exe folder read-only, **Clear data** with saves: backup fails,
   nothing deleted.
7. Since v1.3.1, "Clear data" is **Delete** on the Version row. Steps 2–6
   apply to "Default (legacy)". For a version: **Delete** with saves
   deletes `versions\<id>` and writes the backup zip; a file of your own in
   `versions\<id>` makes it refuse, nothing deleted.
8. Since `4de1e25`: **New** a version, play it once, **Delete** it: it
   goes (with the backup zip), since **New** marks its folders.
9. Since `cc69c45`: steps 1–4 of "Test on Windows" in
   [details/pc-upstream-merges-details.md](details/pc-upstream-merges-details.md)
   (32-bit Extract, Delete, a file of yours in `lib\armeabi-v7a`).
