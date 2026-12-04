# PC port: the game lib reads only its own folders (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-file-access.md](../pc-file-access.md). Issue #1223,
review findings S4
(../../analysis/pc-security-review.md)
and V9, `gzopen` part
(../../analysis/pc-security-review-v1.3.md).
Base: `main` at `08b9265` (upstream v1.3.0 merged, PR #1303). Files
changed: `pc_port/port/src/vfs.cpp`, `pc_port/port/src/bionic_libc.cpp`
(four file-access shims only), `pc_port/port/tests/test_bionic_vfs.cpp`.
Every changed line carries a `// PRR:` comment. Line numbers below are
`main` at `08b9265` ("was") and this change ("now").

## 1. Every way the game lib reaches a PC file

Found by searching `port/src/` for `ResolveRead`, `ResolveReadDirs`,
`ResolveWrite`, `_wfopen`, `_wopen`, `_wstat`, `ifstream`,
`directory_iterator`, `CreateFile` and every shim name with
open/stat/access/dir/path/link/file/gz in it.

| Entry point | Where (was) | Goes through | Notes |
|---|---|---|---|
| `fopen` | `bionic_libc.cpp:1805` | `ResolveRead` / `ResolveWrite` | `_wfopen` |
| `open`, `__open_2` | `:1880` | `ResolveRead` / `ResolveWrite` | `_wopen` |
| `stat`, `lstat` | `:2025` | `ResolveRead` | `_wstat64` |
| `access` | `:2078` | `ResolveRead` | `filesystem::exists` |
| `opendir` | `:2135` | `ResolveReadDirs` | `directory_iterator` |
| `gzopen` (new in v1.3.0, V9) | `:3276` | `ResolveRead` / `ResolveWrite` | `gzopen_w` |
| `truncate`, `mkdir`, `rmdir`, `unlink`, `remove`, `rename` | `:1958`, `:2085`–`:2133` | `ResolveWrite` | already confined |
| JNI font `init` | `java_firemint.cpp:1003` | `ResolveRead` | DirectWrite; a missing file falls back to Segoe UI / Arial |
| `realpath`, `getcwd`, `chdir`, `readlink`, `symlink`, `link`, `chmod`, `utime*`, `statfs`, `statvfs`, `pathconf`, `sem_open` | | none | touch no PC file (identity, fixed answer or refused) |
| `dlopen` | `:2520` | none | name match only; opens no file |
| `fdopen`, `fstat`, `read`/`write`/`lseek` | | file descriptors | only fds the shims above opened |

The JNI side hands the game only Android paths: `getAppPath` →
`/storage/rr3/base.apk`, `getExternalStorageDir` and `File` →
`/storage/rr3`, `getcwd` → `/storage/rr3` (`java_firemint.cpp:799`,
`:806`; `java_offline_stubs.cpp:756`, `:940`, `:1047`). No PC path
(userdata, data folder, APK, `work_bins`) is ever passed to the guest, so
refusing PC-style paths costs nothing.

**What a real run needs** (from `main.cpp:602-610` and the shims):
`userdata/` (overlay, saves, `cache/`, `.depot`, `_proc/`), the data
folder (`readonly_files_dir`), the APK (`base.apk`), `/proc/cpuinfo` and
`/proc/meminfo`. `work_bins/` is read by the port's ELF loader
(`main.cpp:648`) with its own host path, never by the game lib, so it is
not in the guest's list.

## 2. `vfs.cpp`

### New helpers (anonymous namespace, now `:20-91`)

- `IsSafeGuestPath(s)`, on the **raw** guest string (before
  `NormalizeSlashes`, which would turn `\\server` into `/server`):
  - empty → refused;
  - `s[0]` and `s[1]` both `/` or `\` → refused (UNC, `\\?\`, `\\.\`,
    `/\server`);
  - any `:` or any byte `< 0x20` → refused;
  - any component whose name before the first `.`, trailing spaces
    removed, is `CON`, `PRN`, `AUX`, `NUL`, `CONIN$`, `CONOUT$`, or
    `COM`/`LPT` + one digit `0`–`9` (or the CP-1252 superscripts
    `0xB9`, `0xB2`, `0xB3`, which Windows also treats as devices) →
    refused. Case-insensitive. `COM10`, `console` are allowed.
- `NormalizeRelative(rel)`: `path(rel).lexically_normal()`; refused if it
  has a root name or root directory (`C:` would make `operator/` drop the
  root) or its first part is `..`. The result (`.` → empty) replaces
  `rel`, so the GUI-tier fallback below works on the normalised path.
- `LogRefused(what, s)`: `[VFS] refused <read|dir|write>: <path>` on
  stderr, control bytes as `?`, at most 200 characters; the first 32
  refusals, then `[VFS] further refused paths not logged` once.

### `ResolveRead` (was `:110-178`, now `:183-258`)

1. New first step: `IsSafeGuestPath`, else log and return an empty path.
2. `/proc/cpuinfo`, `/proc/meminfo`, `/storage/rr3/base.apk`: unchanged.
3. Android/relative path (`StripToRelative`): new `NormalizeRelative`
   before the overlay and data-folder joins; refused → empty path.
4. Anything else: was `return std::filesystem::path(android_path)` (the
   raw guest string as a PC path, `:177`); now log and return an empty
   path.

Containment is lexical (no `weakly_canonical`), on purpose:
- the guest can't create links (`symlink`/`link` return `ENOSYS`), so a
  link escape needs the player to make one;
- a player's own junction inside the data folder (for example `.depot`
  on a second drive) would fail a canonical check and break the game;
- it touches no file, so nothing reaches the network before the check.

### `ResolveReadDirs` (was `:180-199`, now `:260-281`)

Same `IsSafeGuestPath` and `NormalizeRelative` checks. The fallback that
listed any existing PC folder (`is_directory(direct)`, was `:196-198`) is
removed: non-Android paths return no folder.

### `ResolveWrite` (was `:201`, now `:283`)

New: `IsSafeGuestPath` right after the empty check. The rest is
unchanged (`lexically_normal` + `is_within` with `weakly_canonical`).
Without it, `weakly_canonical(\\server\share\x)` in `is_within` already
opened an SMB connection before the path was refused. With `:` refused,
the "PC path inside `userdata/` or the data folder" branch can't be
reached by a drive-letter path any more; the guest never gets one
(§1).

## 3. `bionic_libc.cpp` (file-access shims only)

The parallel S6 session works on the `_chk`/`%n`/`vsprintf` code in the
same file; this change touches none of it. Four places, each one line:

| Shim | Was | Now |
|---|---|---|
| `fopen`, read (now `:1823`) | an empty path went to `_wfopen(L"")` | returns `NULL`, `errno = ENOENT` (2) |
| `open` (now `:1889`) | empty path → `EACCES` (13) | `ENOENT` for a read, `EACCES` for a write |
| `stat`/`lstat` (now `:2033`) | `_wstat64(L"")` | returns `-1`, `ENOENT` |
| `gzopen` (now `:3287`) | `NULL`, `errno` unset | `NULL`, `ENOENT` for a read, `EACCES` for a write |

`access` and `opendir` already return `ENOENT` for an empty path or no
folder, so they are unchanged. The JNI font `init` already falls back to
the PC's font when the file doesn't exist (`exists("")` is false), so it
is unchanged.

## 4. Tests

`port/tests/test_bionic_vfs.cpp`: new `TestVfsReadConfinement()` (now
`:509`), called from `main()`. It builds a temporary data folder and
userdata, plus a "secret" file next to the data folder, then checks:

- **Allowed:** `/storage/rr3/doc/…`, relative `doc/…`,
  `/storage/rr3/.depot/../doc/…`, a GUI asset, `/proc/cpuinfo`, a not yet
  existing overlay file (still resolves), `opendir` of `doc`, `COM10` and
  `console` (look-alikes).
- **Refused by `ResolveRead` and `ResolveReadDirs`:** `..` escapes (to
  the drive, to the secret file, from `rr3_cache`, through the GUI-tier
  prefix), `/storage/rr3/C:/…`, `C:/…`, `C:\…`, `C:file`, `\\server\…`,
  `//server/…`, `/\server\…`, `\\?\C:\…`, `\\.\COM1`, `\??\C:\…`,
  streams (`:hidden`, `::$DATA`), `CON`, `nul.txt`, `COM1.dat`, `LPT9`,
  `aux .txt`, `/system/fonts/…`, `/proc/self/maps`, `/etc/hosts`, empty,
  a newline in the path; `opendir` of `/storage/rr3/..`, `C:/Windows`,
  `/Windows`.
- **`ResolveWrite`:** UNC (both slash kinds), a stream, `NUL` refused; a
  normal save path still allowed.
- **Through the shims** (guest calls via Dynarmic): `fopen` read/write,
  `open` `O_RDONLY` / `O_WRONLY|O_CREAT|O_TRUNC`, `stat`, `access`,
  `opendir`, `gzopen` read/write on refused paths return the failure
  value with `errno` `ENOENT` (reads) or `EACCES` (writes); an allowed
  `fopen` still opens.

The tests run on Windows only (they use `windows.h` and Dynarmic); not
run here.

## 5. Checks done here

- `zig c++ -target x86_64-windows-gnu -std=c++20 -Wall -Wextra -c` (zig
  0.15.1, MinGW headers; zlib 1.4 headers, sha256-checked against
  `third_party.lock.json`; Dynarmic headers at the pinned commit
  `a466015`) on `vfs.cpp`, `bionic_libc.cpp`, `tests/test_bionic_vfs.cpp`,
  ours and `main`'s side by side: all compile; the same five warnings on
  both sides, all upstream's (two unused `this` captures, two unused
  functions in `bionic_libc.cpp`, a missing field initialiser in the
  test). None in the new code.
- `vfs.cpp` compiled and run on Linux (clang++, `_wcsnicmp` mapped to
  `wcsncasecmp`) with a small harness holding the `ResolveRead` /
  `ResolveReadDirs` / `ResolveWrite` cases of §4: all pass with this
  change; 25 of them fail on `main`'s `vfs.cpp`. Linux reads `\` as a
  normal character and `C:` as no root, so this covers the logic, not
  Windows' path rules; those are covered by the Windows test.
- Not built with MSVC, not linked, not run on Windows.

md5 after the change: `vfs.cpp` `5c4e1ff9ee3f1d2f7d99271bb3ef45fa`,
`bionic_libc.cpp` `6a828dad9c8380ffbaa0cf41cebeabe3`,
`test_bionic_vfs.cpp` `eb6339dd59e7037e25729dbadeb7a5b7`.

## 6. Untested assumptions

- The develified and PRR libs never open a path with `:` or a DOS device
  name in it (for example a cache file named after a URL). On Android
  both are legal file names; here they are refused (upstream turned a
  `:` into an NTFS stream). A `[VFS] refused` line in a test run's log
  would show it.
- The libs don't need any other absolute path (`/system/…`, `/proc/self/…`,
  `/dev/…`). Upstream already sent those to the current drive's root,
  where they don't exist, so the game saw "not found" before too.
- `tls_bionic_errno` is the `errno` the guest reads (`__errno`), on the
  thread that made the call.

## 7. Since upstream v1.3.1 (merged 2026-12-02)

Checked: `LayeredVfs::Initialize(readonly_files_dir, userdata_dir)` gets
`cfg.readonly_files_dir` and `cfg.userdata_dir` from `main.cpp`, after
`LoadConfig` → `ApplyPortableDefaultPaths`, which sets
`userdata_dir = <base>\versions\<active_version>\userdata` (and
`work_bins_dir`) when a version is active. `vfs.cpp`,
`bionic_libc.cpp` and the JNI shims name no `userdata`, `work_bins` or
`versions` path of their own. So S4's allowed folders follow the active
version with no change. `active_version` from `rr3_pc.ini` must pass
`IsSafeVersionProfileId` (`config.h`), else the legacy folders are used
([pc-upstream-merges-details.md](pc-upstream-merges-details.md), item 10).

**Since upstream `4de1e25` (merged 2026-12-03).** Upstream gave the legacy
"Default" profile a `profile.ini` in `<base>\userdata`, the game's
writable folder. Its `readonly_files_dir` and `apk_path` decide what the
game may read (`ResolveRead`, `/storage/rr3/base.apk`), so a game lib
could have widened its own reads. Fixed: the file is `<base>\profile.ini`
(`LegacyProfileIniPath`, `dist_tools.cpp`); a `userdata\profile.ini` is
never read. **New version** sets `userdata_dir` to the new
`versions\<id>\userdata` and no data folder, so the allowed folders
follow it with no change
([pc-upstream-merges-details.md](pc-upstream-merges-details.md), item 19).

## 8. Since upstream v1.4.0, 32-bit (merged 2026-12-03)

- **Shims:** every path-taking shim is shared by both ABIs and still
  resolves through `ResolveRead`/`ResolveWrite`/`ResolveReadDirs`:
  `fopen`, `open`/`__open_2`, `stat`/`lstat` (ARM32 fills
  `BionicStat32`), `access`, `opendir`, `mkdir`, `rmdir`, `unlink`,
  `remove`, `rename`, `truncate`, `realpath`, `gzopen`. New shims:
  `chown`, `utime` return 0 and touch nothing; `writev`, `lseek`, `ftime`
  take no path. `statfs`/`statvfs` fill fixed numbers (no host call).
- **errno:** on ARM32 errno is a word in the guest thread's TLS block
  (`CpuRuntime::CurrentThreadErrnoPtr`), written by upstream's
  `SetBionicErrno`. Our refused-path lines wrote `tls_bionic_errno` (the
  ARM64 variable): changed to `SetBionicErrno` in `fopen`, `open`,
  `stat`, `opendir`, `gzopen` (merge item 10).
- **`vfs.cpp`:** merged clean. `Initialize(ro, ud, is_arm32)` writes an
  ARMv7 `/proc/cpuinfo`; the confinement is untouched.
- **Tests:** `TestArm32PrrChecks` (Windows): refused `fopen` read/write,
  `open`, `stat`, `access`, `opendir`, `gzopen` with errno read through
  the guest's `__errno`; an allowed read opens. Not run here.
