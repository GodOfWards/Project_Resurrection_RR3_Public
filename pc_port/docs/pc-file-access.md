# PC port: the game lib reads only its own folders

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes S4 of the security review
(../analysis/pc-security-review.md)
and the `gzopen` part of V9 of the v1.3.0 review
(../analysis/pc-security-review-v1.3.md),
issue #1223. **Untested:** compiled for Windows with zig/clang only, never
built with MSVC or run.

## Before

The game lib opens files through the port's libc shims (`fopen`, `open`,
`stat`, `access`, `opendir`, `gzopen`), which map Android paths to PC
folders (`vfs.cpp`). Writes were confined to `userdata/`. Reads were not:

- `/storage/rr3/../../../../Windows/win.ini` climbed out of the data
  folder (no `..` check).
- Any path that wasn't an Android path was used as is: `C:/Users/…`,
  `/etc/hosts` (the current drive's root), and UNC `\\server\share\x`.
  Opening a UNC path makes an SMB connection, and Windows sends the
  player's NTLM hash to that server.
- `opendir` could list any folder on the PC.

The shipped libs only open their own fixed paths, so this needed a path
built from data (a downloaded manifest, a server answer, a mod).

## Now

The game lib can read only:

| Game path | PC file |
|---|---|
| `/storage/rr3/…` and the Android `files/` paths (`/sdcard/Android/data/com.ea.games.r3_row/files/…`, `/data/data/…`, `/data/user/0/…`), relative paths | `userdata/…` first, then the data folder (`com.ea.games.r3_row/files`) |
| `/storage/rr3_cache/…` | `userdata/cache/…` |
| `/storage/rr3/base.apk` | the APK chosen in the launcher |
| `/proc/cpuinfo`, `/proc/meminfo` | the port's made-up copies in `userdata/_proc/` |

Everything else is refused **before** any file call on the PC:

- **UNC and device paths:** anything starting with two slashes of either
  kind (`\\server\share`, `//server/share`, `\\?\C:\…`, `\\.\COM1`).
- **`:` anywhere** (drive letters `C:/…`, `C:file`, NTFS streams
  `save.dat:x`) and control characters.
- **DOS device names** in any part of the path (`CON`, `NUL`, `AUX`,
  `PRN`, `COM0`–`COM9`, `LPT0`–`LPT9`, `CONIN$`, `CONOUT$`, also with an
  extension: `nul.txt`). Windows opens these as devices in any folder.
- **`..` that leaves its folder:** `/storage/rr3/../x`,
  `/storage/rr3_cache/../../x`. A `..` that stays inside
  (`/storage/rr3/.depot/../doc/x`) still works.
- **Any other absolute path:** `/system/…`, `/etc/…`, `/proc/self/…`.

The first three rules apply to writes too: the write check
(`ResolveWrite`) resolved links on the path before testing it, which on a
UNC path alone opens an SMB connection.

`work_bins/` is not on the list: the port's loader reads the libs from
there itself; the game lib never opens it (checked in `main.cpp` and the
shims).

## What the game sees when a path is refused

The same as a missing file, so it takes its normal "not found" path:

| Call | Result |
|---|---|
| `fopen`, read | `NULL`, `errno` `ENOENT` |
| `fopen`, write | `NULL`, `errno` `EACCES` (as before for writes outside `userdata/`) |
| `open` | `-1`, `ENOENT` for a read, `EACCES` for a write |
| `stat`, `lstat`, `access` | `-1`, `ENOENT` |
| `opendir` | `NULL`, `ENOENT` |
| `gzopen` | `NULL`, `ENOENT` for a read, `EACCES` for a write |
| Java font load (`init`) | not found → the PC's own font (Segoe UI), as before |

`ENOENT` and not `EACCES` for reads, so a refusal can't tell the game
whether the file exists. In practice the game already got "not found" for
these paths: `/system/…` meant `C:\system\…`, which doesn't exist.

The console logs each refusal (the first 32, then one "not logged" line):

```
[VFS] refused read: /storage/rr3/../../Windows/win.ini
[VFS] refused dir: C:/Windows
[VFS] refused write: \\server\share\x
```

**When testing:** any `[VFS] refused` line in a normal run is worth a
look. It means the game asked for a path we didn't expect (for example
a cache file name with a `:` in it).

## Since upstream v1.3.1

With a version folder active, `userdata/` means
`versions\<id>\userdata` and the data folder is the version's own (both
set before the game starts). The rules above apply unchanged; the game
lib still can't read another version's folder or `work_bins`. Version
names are limited to the ones the port makes (no `..`, `:`, device names).
Merged 2026-12-02, [pc-upstream-merges.md](pc-upstream-merges.md).

## Since upstream v1.4.0 (32-bit game libs)

The 32-bit libs that upstream `cc69c45` runs (merged 2026-12-03) use the
same shims and the same checks. New in that version: `chown` and `utime`
do nothing and touch no file (like `chmod`). A refused path's errno
(ENOENT for a read, EACCES for a write) now goes where a 32-bit game
reads it. Details:
[details/pc-file-access-details.md](details/pc-file-access-details.md#8-since-upstream-v140-32-bit-merged-2026-12-03).

## Not changed

- Writes stay in `userdata/` as before (the existing check, plus the three
  rules above).
- Links: the read check is on the path's text. The game can't make links
  (`symlink` and `link` are refused), and a junction the player made in
  the data folder (a `.depot` on another drive) keeps working.
- `realpath` still returns the path unchanged and touches no file.

Every step, the diff and the checks:
[details/pc-file-access-details.md](details/pc-file-access-details.md).
