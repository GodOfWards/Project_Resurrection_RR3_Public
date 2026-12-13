# PC port: upstream updates merged in (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-upstream-merges.md](../pc-upstream-merges.md). Issue #1223.

## 2026-12-04: `cc69c45` → `5b2326b` (upstream, after v1.4.0)

- **Base:** upstream `cc69c45`, the upstream commit the last merge
  followed. **Not** the fork's `bce8ecd`: "theirs" here is upstream
  itself, which doesn't hold our changes, so with `bce8ecd` as base every
  PRR line would look removed by theirs (see "Which base" in the
  summary). Checked first: `git diff cc69c45 <ours>` touches only `PRR:`
  lines, our own files and our README section (35 files).
- **Ours:** `main` at `4a1e46c` (`pc_port/` as at `637dd64`), equal to the
  fork's `bce8ecd` (`port/` and `README.md`).
- **Theirs:** upstream `5b2326b` (PythonnXD/Real-Racing-3-PC-Port `main`,
  fetched read-only; the fork was not synced). 9 commits, `git diff
  --stat cc69c45 5b2326b`: 18 files, +1926 −169:
  - `d6515b1` pause key (hold), `2c9f1ce` keyboard driving;
  - `2d3b86d`, `16239e7`, `bc7e54f`, `2afe391` Winter theme: snow in the
    launcher, `assets/winter_bgm.mp3` embedded as `RCDATA`, written to
    `%TEMP%` and played with MCI; README title;
  - `7653621` controller rework: deadzone and sensitivity curve, rumble
    driven by FMOD (hooks on 10 `libfmodex.so` exports classify the
    sounds the game plays: impacts, curbs, gravel, grass, scrapes,
    skids, gear shifts), and the red gamepad cursor
    (`FrontEnd2::JoystickHighlight` Update/Render) hidden while no pad is
    connected, by writing `ret` into the game's code at run time;
  - `0e9b0d5` mouse wheel scrolls menus (synthesized touch drags);
  - `5b2326b` mouse steering (toggle M or middle click, relative mouse),
    launcher Controls page with sub-tabs (`--subtab`), README and
    `README_DIST.txt` (now names both ABIs).
  - `bionic_libc.*`: `fopen`/`open` record the last opened audio path
    per thread (`.wav`, `.sounddef`, `.ogg`, `.mp3`, `.fsb`), used to
    classify sounds FMOD loads from memory.
  - `cpu_dynarmic.*`: `InvalidateCodeRange` drops JIT blocks of the
    calling thread after a code write.
  - `config.*`: 7 new keys (below). Tests: `test_elf_cpu.cpp`,
    `test_input_resize.cpp` (stick curve, sound classes, controls page
    screenshots).

### Files

| How | Files |
|---|---|
| Taken as upstream (we never changed them) | `README_DIST.txt`, `assets/rr3_icon.h`, `configurator.h`, `cpu_dynarmic.h`, `input_pc.cpp`, `input_pc.h`, `tests/test_elf_cpu.cpp` |
| Merged, clean | `fork-root/README.md`, `bionic_libc.cpp`, `bionic_libc.h`, `config.cpp`, `config.h`, `configurator.cpp`, `cpu_dynarmic.cpp`, `main.cpp`, `tests/test_input_resize.cpp` |
| Merged, conflicts | none (`git merge` in a scratch repo, as the trial `git merge-tree bce8ecd 5b2326b` said) |
| Not taken | `assets/winter_bgm.mp3` (below) |
| Ours only, unchanged by the merge | everything else |

Then changed for our fixes (below): `main.cpp`, `assets/rr3_icon.rc`,
`fork-root/README.md` (two lines in our section). Every `PRR:` comment
count per file is the same after the merge as before (main.cpp +1, the
new one; `rr3_icon.rc` +1).

### Merged cleanly, but needed a fix

**1. Run-time writes into the game's code went to unchecked addresses.**
`main.cpp` finds `JoystickHighlight::Update` and `::Render` from the
lib's exports (unstripped libs) or, on a stripped ARM64 lib such as
ours, by a byte scan (the `ADRP`/`ADD` of
`"party_play/pp_red_cursor.png"`, then the `ldr x8,[x8,#0x18]; blr x8`
calls after it, back to a prologue). It reads the instruction there,
then writes `ret` (`0xD65F03C0`), `bx lr` (`0xE12FFF1E`) or Thumb
`bx lr; nop` (`0xBF004770`) over it while no pad is connected, and
writes the original back when one connects. The scan stays inside an
executable segment, but an export address was used as it was: a
malformed or hostile symbol table (S7, X6) could make the port write 4
bytes anywhere. **Fixed** (`main.cpp:853`): the site (after clearing the
Thumb bit) must lie in an executable `PT_LOAD` segment of
`libRealRacing3.so` with 4 bytes to spare, on both ABIs; otherwise that
hook is skipped with a message.

Checked on our develified lib (md5 `0e8cc145…`, 833 dynamic symbols,
no `JoystickHighlight` export, so the scan is used): a Python copy of the
scan finds the string at `0x3a8b61`, its reference at `0xdf8238`,
Update at `0xdf830c` and Render at `0xdf97b4`. Neither, nor the scanned
range `0xdf8238`–`0xdfa678`, overlaps any row of
`tables/lib-patch-sites.csv` or `tables/lib-code-caves.csv`, so a PRR
lib is found and patched the same way. Whether those two are really
Update and Render is upstream's heuristic: untested.

Both write forms are right for their ABI: the ARM64 word is `ret`; a
Thumb site may be only 2-byte aligned and the 32-bit store covers two
halfwords (`bx lr`, `nop`), restored as one word; `InvalidateCacheRange`
gets the address without the Thumb bit.

**2. The Winter music file.** `assets/winter_bgm.mp3` (3,048,960 bytes)
comes with no source or licence, like the images in V10. **Not
imported**: kept out (Tom, 2026-12-04) until PythonnXD states its source and licence (V10); `rr3_icon.rc` keeps upstream's line as a
`PRR:` comment, so the exe builds without it. `IDR_WINTER_BGM` stays in
`rr3_icon.h`; `StartWinterMusic` finds no resource and returns, so the
Winter theme shows snow and plays no music. To import it later: add the
file, uncomment the line.

### Each PRR change against the new code

| Change | Looked at | Result |
|---|---|---|
| Updater off | `updater.cpp`, `main.cpp` update calls | untouched upstream |
| Dependencies | new `#include`s, `CMakeLists.txt` | none new: `<mutex>`, SDL's `SDL_GameControllerRumble`/`RumbleTriggers` and relative mouse (SDL2 2.x, already pinned), `winmm` `mciSendStringW` (system lib, already linked) |
| TLS, S3 | `java_offline_stubs.cpp` | untouched; no new request |
| S1, online mode | every `online_mode`, `ShellExecute`, URL in the diff | none added; the Controls page and Winter switch only save `rr3_pc.ini` |
| S4, file access | `fopen`, `open` in `bionic_libc.cpp:2698`, `:2788` | `RecordAudioPathIfRelevant` runs only when the open succeeded, i.e. after `ResolveRead`/`ResolveWrite` allowed the path; it copies the guest's path string into a thread-local and is read only by the `createSound` hook to classify the sound |
| S6, X1, guest pointers | FMOD hooks (`input_pc.cpp:818-1000`), `ReadGuestPtr` | arguments read with `Args()` (`NextPtr` is 4 bytes on 32-bit, zero-extended), outputs read with `ReadGuestPtr` (4 bytes on 32-bit), only after the real FMOD call returned `FMOD_OK` and the out pointer is non-null. Path and group-name strings are read as C strings like every other shim's path; `createSound` reads `name_or_data` as a string only when the mode is not `OPENMEMORY`/`OPENMEMORY_POINT`/`OPENUSER`. Nothing is written into guest memory. A re-entry guard keeps nested FMOD calls from being counted twice |
| V8, code writes | `main.cpp` JoystickHighlight | item 1 |
| V3, V5, X5, X7, X8 | `discord_rpc.cpp`, `prr_depot_stamp.h`, `prr_stack_canary.h`, `prr_libc_compat.h` | untouched |
| V4, X2, deletes | every new `remove`/`DeleteFile` | only `DeleteFileW` of the launcher's own temp mp3 and `remove_all` of fixed test folders under the system temp folder |
| Settings (S4 `profile.ini` lesson) | `config.cpp`, `dist_tools.cpp` | new keys `mouse_wheel_scroll`, `mouse_steering`, `mouse_steer_sensitivity`, `gamepad_deadzone`, `gamepad_sensitivity`, `gamepad_rumble`, `gamepad_rumble_strength` are read and written only in `rr3_pc.ini` (the port's base folder, not the game's `userdata`), floats clamped, none picks a path or turns anything online. `dist_tools.*` (profile.ini) untouched |

**Winter music temp file** (for when the mp3 comes back): written with
`CREATE_ALWAYS` to `GetTempPathW()` + `rr3_winter_bgm_<pid>.mp3`, opened
by MCI by that path (a quoted path; Windows paths can't hold `"`), and
deleted on **Play** and on `WM_DESTROY`. The name is per process and the
folder per user, so another user can't plant or read it; only a crash
leaves the 3 MB file behind. Fine as it is.

### Tests

- **Run here** (clang 18, Linux): `test_version_profiles`,
  `test_depot_stamp`, `test_abi_swap`, `test_libc_compat`,
  `test_stack_canary` pass (none of their files changed in the merge).
- `test_bionic_vfs`, `test_clear_data`, `test_elf_cpu`,
  `test_input_resize` (upstream's new stick-curve and sound-class
  checks) need Windows: not run. No new test for item 1: it needs the
  loader and a lib (Windows).

### Compile check

**Not run.** zig (pip `ziglang` 0.13.0) downloaded, but unpacking and
running it was refused by the session's permission check, as in the
last three merges. Not built with MSVC, not linked, not run.

md5 after the merge: `main.cpp` `f906633dc56677485d78e9db80824d6a`,
`bionic_libc.cpp` `cb0b9af2a02bcb54492c960fae254bd7`,
`configurator.cpp` `caf451ad9d9ee214011b0333f30e1a6e`,
`input_pc.cpp` `7d5c889db83edabb0b5c39288f3646ac`,
`rr3_icon.rc` `07a6a4afee7d0ea3f22f2eebb30b084c`,
`fork-root/README.md` `b8ca736da5a98a1416ddc76f013c5a40`.

### Left as upstream, noted

- **README wording error:** upstream's README now says a 64-bit
  (`arm64-v8a`) "and `armeabi-v7a` APKs are required". Either one is
  needed, not both (v1.4.0 runs either ABI; `README_DIST.txt` says it
  right). Kept as upstream's text; pointed out to Tom.
- `InvalidateCodeRange` drops JIT blocks only on the calling (main)
  thread. A game thread that ran Update or Render before the switch may
  keep the old code until its cache drops it: a cosmetic delay at worst,
  not a safety issue.
- The FMOD hooks are installed only with `gamepad_rumble=true` (the
  default) and replace 10 `libfmodex.so` exports with stubs that call
  the real function and only record what happened.

### Untested assumptions

- Upstream's byte scan picks the real `JoystickHighlight::Update` and
  `::Render` on our stripped lib (`0xdf830c`, `0xdf97b4`); a wrong pick
  would make some other function return at once while no pad is
  connected.
- MSVC's `rc` accepts the `//` comment lines in `rr3_icon.rc` (it runs
  the C preprocessor, so it should).

### Test on Windows (when Tom builds)

1. Start the game with no pad: the console shows `[RR3] JoystickHighlight
   hooks: Update=… Render=…` and no "outside the lib's code" line; no red
   cursor in menus. Connect a pad: the cursor appears.
2. Keyboard, mouse wheel in a long menu (garage), mouse steering (M),
   pad rumble on a curb and on grass.
3. Launcher **Settings**: Winter theme on: snow, no music, no
   `rr3_winter_bgm_*.mp3` in `%TEMP%`.
4. `test_input_resize.exe`, `test_elf_cpu.exe`: pass.

## 2026-12-03: `4de1e25` → `cc69c45` (upstream v1.4.0, "32-bit Supports")

- **Base:** fork `4de1e25`, the commit the last merge followed. Checked
  first: every file of `pc_port/port/` that differs from `4de1e25` is one
  of ours (a `PRR:` change or our own new file); `fork-root/` is
  unchanged upstream (`git diff 4de1e25 cc69c45` touches only `port/`).
- **Ours:** `main` at `e92d5c6` (`pc_port/` as at `ba2d458`; the repo
  rename in between touched nothing under `pc_port/`).
- **Theirs:** fork `cc69c45` (2026-12-03), `git diff --stat 4de1e25
  cc69c45`: 25 files, +4354 −841. One commit, "32-bit Supports":
  - Dynarmic built with both frontends (`DYNARMIC_FRONTENDS "A32;A64"`);
    `cpu_dynarmic.*` runs an ARMv7 guest (A32 JIT, a low-4GB
    identity-mapped arena so a 32-bit guest pointer is the host pointer,
    AAPCS32 softfp argument cursor, `CallGuestTyped`, per-thread errno in
    the guest TLS block); `elf_loader.*` loads ELF32 (`DetectElfArch`).
  - `bionic_libc.cpp` +1994: every shim reads arguments at guest width
    (`GetX` zero-extends R0–R3 and stack words), ARM32 `struct stat`
    (`BionicStat32`), guest `FILE*` stubs in the arena, `SetBionicErrno`,
    and on ARM32 host-function versions of `memcpy`/`memmove`/`memset`/
    `strlen`/`strcmp`/`strncmp`/`memcmp` and their `_chk` names (the
    ARM64 JIT stubs are AArch64 code); new shims (`writev`, `lseek`,
    `chown`, `utime`, `ftime`, `wcsftime`, `strxfrm`, math, …).
  - `jni_env.*`, `java_firemint.cpp`, `java_offline_stubs.cpp`,
    `input_pc.cpp`, `main.cpp`: guest calls go through `CallGuestTyped`;
    `main.cpp` picks the CPU from the lib's ELF header.
  - `dist_tools.*`: Extract takes `lib/arm64-v8a` or, when the APK has
    none, `lib/armeabi-v7a`; a version's libs go to `work_bins\lib\<abi>`,
    and Extract **deletes the other ABI's folder and the target's own**
    before copying; `CheckGameDataStatus` reports `is_arm32`. Export save
    falls back to `character.dat`. `config.cpp` finds either ABI folder.
  - `vfs.*`: ARMv7 `/proc/cpuinfo`. `audio_opensl.*`, `gles_bridge.cpp`:
    32-bit paths. `config.h`: `kPortVersion` 1.4.0.
  - Tests: `test_bionic_vfs.cpp` (ARM32 arena, `stat`, `FILE*`),
    `test_elf_cpu.cpp`, `test_input_resize.cpp` (ARMv7 APK, if present
    on `D:\`).

### Files

| How | Files |
|---|---|
| Taken as upstream (we never changed them) | `audio_opensl.*`, `cpu_dynarmic.*`, `elf_loader.*`, `gles_bridge.cpp`, `input_pc.cpp`, `jni_env.*`, `vfs.h`, `tests/test_elf_cpu.cpp` |
| Merged, clean | `CMakeLists.txt`, `bionic_libc.h`, `config.cpp`, `config.h`, `dist_tools.h`, `java_firemint.cpp`, `java_offline_stubs.cpp`, `main.cpp`, `vfs.cpp`, `tests/test_input_resize.cpp` |
| Merged, conflicts | `bionic_libc.cpp` (4), `dist_tools.cpp` (2), `tests/test_bionic_vfs.cpp` (1) |
| Ours only, unchanged by the merge | everything else |

Then changed for our fixes (below): `bionic_libc.cpp`, `dist_tools.cpp`,
`port_folder_marker.h`, `tests/test_bionic_vfs.cpp`,
`tests/test_input_resize.cpp`, `tests/test_version_profiles.cpp`.

### Textual conflicts

**1. `bionic_libc.cpp`, after `tls_bionic_errno`.** Ours: the fortify
helpers (`PrrFortifyFatal`, `PrrCheckBufferAccess`, `PrrCheckFdSet`).
Theirs: `ActiveErrnoPtr`, `SetBionicErrno` (errno in the ARM32 guest's
TLS block). **Resolved:** both.

**2. `bionic_libc.cpp`, `FormatAapcs64`, `%n`.** Ours: refuse (fortify
failure), consume the argument with `NextU64`. Theirs: write the count
through the pointer, now at guest width. **Resolved:** ours (refused,
nothing written), consuming the argument with `NextPtr`: on ARM32
`NextU64` would skip to an even register and take two words, shifting
every argument after it.

**3. `bionic_libc.cpp`, `__vsnprintf_chk`.** Ours: the size check, and a
copy of the AArch64 `va_list`. Theirs: `ArgReader::FromVaList(c,
c.GetX(5))` (copies the AArch64 `va_list` itself; on ARM32 takes the
by-value pointer). **Resolved:** our check, upstream's reader.

**4. `bionic_libc.cpp`, `do_open`, refused path.** Ours: ENOENT for a
read, EACCES for a write (S4). Theirs: `SetBionicErrno(13)`.
**Resolved:** ours through `SetBionicErrno`.

**5. `dist_tools.cpp`, `LoadVersionProfileMeta`, legacy profile.** Ours:
`LegacyProfileIniPath(base)` (S4: the file is not in `userdata`). Theirs:
`ResolveProfileWorkBinsDir(base)` for `work_bins_dir`, and
`userdata\profile.ini`. **Resolved:** upstream's ABI lookup, our ini path.

**6. `dist_tools.cpp`, `ExtractApkToVersionProfile`, same-folder branch.**
Ours: no Online mode change. Theirs: `dst_abi`, and `if (is_prr &&
readonly_files_dir.empty()) online_mode = true` (the S1 line removed in
the last two merges, still upstream). **Resolved:** upstream's `dst_abi`,
no auto-on.

**7. `tests/test_bionic_vfs.cpp`, end of the anonymous namespace.** Ours:
`TestVfsReadConfinement`, `TestFortifyChecks`. Theirs:
`TestArm32ArenaStatAndFileStub`. **Resolved:** all three.

### Merged cleanly, but undid or skipped ours

**8. S6: the ARM32 `_chk` entry points had no check.** On ARM32,
upstream registers `__memcpy_chk`, `__memmove_chk`, `__memset_chk` and
`__strlen_chk` as the plain host functions (our checked versions are
AArch64 code, ARM64 only). **Fixed** (`bionic_libc.cpp:1853-1885`): each
checks first, as on ARM64 (`n > dst_len`, `len >= s_len`; same messages)
and writes nothing when the check fails. The other `_chk` and printf
shims are shared by both ABIs and read their sizes with `GetX`, which
zero-extends on ARM32, so "size unknown" is `0xFFFFFFFF` and never trips
for a 32-bit size.

**9. S6: two limits at the host's width.** `__fwrite_chk` checked
`size * count` for overflow against the host `SIZE_MAX`, and
`__read_chk` checked `count` against `INT64_MAX`. On ARM32 bionic checks
the guest's 32-bit `size_t` and `SSIZE_MAX` (`INT32_MAX`). **Fixed**
(`:2734`, `:2819`): the guest's width.

**10. S4: our refused-path errno went to the ARM64 variable.** Our five
direct `tls_bionic_errno = …` writes (refused `fopen`, `open`, `stat`,
`opendir`, `gzopen`; and `EOVERFLOW` in `PrrPutFormatted`) would leave
the ARM32 guest's errno unchanged, so a refused path would look like a
failure with a stale errno. **Fixed:** all through `SetBionicErrno`.

**11. V4: the marker and the Delete checks knew only `lib\arm64-v8a`.**
For a 32-bit version, `PortWorkBinsRoot(...\lib\armeabi-v7a)` returned
the ABI folder itself, so Extract marked `armeabi-v7a` instead of
`work_bins`, and Delete version then refused the unmarked `work_bins`
(it holds `lib\armeabi-v7a`, not `lib\arm64-v8a`). Our Extract also still
named `dst_arm64`, which upstream renamed (would not compile). **Fixed**
(`port_folder_marker.h`): both ABI names are a nested root; a `work_bins`
holds only `lib\arm64-v8a\*.so` and/or `lib\armeabi-v7a\*.so`; Extract
marks `PortWorkBinsRoot(dst_abi)`.

**12. V4: Extract's new deletes had no checks.** Upstream's
`remove_all(other_abi)` and `remove_all(dst_abi)` (in
`versions\<id>\work_bins\lib\`) ran on whatever is there. `<id>` is
already a safe name (`IsSafeVersionProfileId`), so the paths stay inside
`versions\`; but a junction at `versions`, `<id>`, `work_bins`, `lib` or
the ABI folder would have sent `remove_all` outside the port, and a file
the player put there went with it. **Fixed**
(`PrrCheckAbiDirRemovable`, `dist_tools.cpp:2531`): before either
delete, no link or junction from `versions\` down to the ABI folder, and
the ABI folder holds only regular `*.so` files (an empty one, as **New**
makes, is fine). If either check fails, nothing is deleted, the staging
folder is cleaned and Extract stops with "Refused: …".
The other new deletes are fine as they are: `ExtractArm64LibsFromApk`
removes four fixed file names in its output folder (the staging folder,
`versions\.staging\lib\arm64-v8a`, which Extract already empties), and
the `remove_all` of `rr3_test_arm32_*` folders are in the tests, under
the system temp folder.

### Each PRR change against the new code

| Change | Looked at | Result |
|---|---|---|
| Updater off | `config.h`, every update call | `kUpdaterEnabled = false` kept; `updater.cpp` and `configurator.cpp` untouched upstream; no new download code |
| Dependencies | `CMakeLists.txt`, new `#include`s, `third_party.lock.json` | only `DYNARMIC_FRONTENDS "A32;A64"` and Dynarmic's own A32 headers. Our pin (azahar-emu/dynarmic `a466015`) has the A32 frontend: its top `CMakeLists.txt` defaults to `"A32;A64"`, `src/dynarmic/CMakeLists.txt` builds `frontend/A32/*` under `if ("A32" IN_LIST DYNARMIC_FRONTENDS)`, and every A32 name upstream uses exists there (`A32::Jit`, `Regs()`, `ExtRegs()`, `UserConfig` fields `arch_version`/`coprocessors`/`code_cache_size`/`fastmem_pointer`/`recompile_on_fastmem_failure`/`fastmem_exclusive_access`/`recompile_on_exclusive_fastmem_failure`/`define_unpredictable_behaviour`/`always_little_endian`, `Coprocessor`, `Exception`). Read, not built. **No new pin needed** |
| TLS, S3 (redirects, proxy) | `java_offline_stubs.cpp` | one request path still: `HttpRequest` → `ExecuteWinHttpRequest` → `PrrExecuteHop`. Upstream's new `CC_HttpRequest_Class` (older libs) is a copy of the same class definition, made after all its methods are set, so it shares that path and the online gate. New callback names only. `getNetworkConnectivity` on `CC_Activity` reports by the same `online` flag |
| S1, online mode by choice | every `online_mode = true`, new paths in `main.cpp`, `dist_tools.cpp` | upstream's auto-on in Extract (conflict 6) dropped again; `main.cpp`'s new ELF-arch step doesn't touch it; `configurator.cpp` unchanged, so the places that set it are the same as after the last merge, all by the player |
| S4, file access | every path-taking shim, `vfs.cpp` | all still through `ResolveRead`/`ResolveWrite`/`ResolveReadDirs` (`fopen`, `open`, `stat`/`lstat`, `access`, `opendir`, `mkdir`, `rmdir`, `unlink`, `remove`, `rename`, `truncate`, `realpath`, `gzopen`). New `chown`, `utime` are no-ops returning 0, like `chmod`; `statfs`/`statvfs` fill fixed numbers; `writev`, `lseek` work on fds. `vfs.cpp` merged clean, our confinement intact (`/proc/cpuinfo` now per ABI). errno fixed (item 10) |
| S6, bounds | every `_chk` and printf-family shim | all printf-family shims format through `FormatAapcs64` (`%n` refused on both ABIs) and the sized ones write through `PrrPutFormatted`; ARM32 `_chk` fixed (items 8, 9) |
| 32-bit pointers | where our checks read guest memory | the ARM32 arena is identity-mapped below 4 GB, so a guest address is the host address; `GetX` zero-extends (never sign-extends) R0–R3 and stack words, `NextPtr` takes 4 bytes on ARM32; sizes compared as `size_t` after zero-extension. `fd` arguments are read with `GetW` and cast to `int`, so `0xFFFFFFFF` is −1 and refused |
| V3 Discord pipe, V5 depot cache | `discord_rpc.cpp`, `prr_depot_stamp.h` | untouched upstream |
| V4, deletes | every `remove`/`remove_all` upstream added | items 11, 12 |
| Version-folder rules | `config.cpp`, `dist_tools.cpp` | `IsSafeVersionProfileId` still guards `active_version` (`config.cpp`) and every `versions\<id>` path; upstream's new `ResolveProfileWorkBinsDir` only picks between the two fixed ABI folders |

### Tests

- `tests/test_bionic_vfs.cpp` (Windows), new `TestArm32PrrChecks`: an
  ARM32 runtime; `__memcpy_chk`/`__memmove_chk`/`__memset_chk` with
  `n > dst_len` trip and write nothing, `0xFFFFFFFF` never trips;
  `__strlen_chk`; `snprintf` with `%n%s` refuses `%n`, leaves the
  int alone and still prints the next argument; `__vsnprintf_chk` with
  an ARM32 `va_list` (size 17 > 16 trips, nothing written); `__fwrite_chk`
  0x10000 × 0x10000 overflows at 32 bits; `__read_chk` count > INT32_MAX;
  `FD_SET` fd −1 and 1024; refused `fopen` (read ENOENT, write EACCES),
  `open`, `stat`, `access`, `opendir`, `gzopen` with errno read through
  the guest's `__errno`; an allowed `fopen` still opens.
- `tests/test_version_profiles.cpp` (portable): `lib\armeabi-v7a` is a
  nested root (any case), the root is marked and not the ABI folder,
  both ABI folders together or an empty one are accepted, `x86`, a
  `.txt`, a subfolder, or a file in `lib` are refused, look-alikes
  (`lib\armeabi`, `libs\armeabi-v7a`) are not nested roots.
- `tests/test_input_resize.cpp` (Windows, only with the 3.6.0 APK on
  `D:\`, as upstream's): after a 32-bit Extract, `work_bins` is marked;
  a `notes.txt` in `lib\armeabi-v7a` makes a second Extract refuse and
  keep both files; without it, Extract goes through.
- **Run here** (clang 18, Linux): `test_version_profiles` and
  `test_depot_stamp` pass. `test_bionic_vfs`, `test_clear_data` and
  `test_input_resize` need Windows: not run.

### Compile check

**Not run.** zig (pip `ziglang` 0.17.1) downloaded, but running it was
refused by the session's permission check, as in the last two merges.
Only the Linux checks above ran. Not built with MSVC, not linked, not
run.

md5 after the merge: `bionic_libc.cpp` `2a7f6a054490c9e36ae3e3a0030ce0d0`,
`dist_tools.cpp` `fd8ea0c1a213665f2bd920804c59853c`,
`port_folder_marker.h` `5ebb775a2c5005c9c8a87ad48078f62b`,
`java_offline_stubs.cpp` `406b52d3d590faacb3fe5022c9f71936`,
`main.cpp` `e6ee0f23c851dc9ff0375f26f3718a97`.

### Left as upstream, noted

- A 32-bit lib is never "stock 14.0.1" or "patched 14.0.1" (upstream:
  those checks are ARM64 only), so the menu-FPS unlock and the other
  14.0.1-only patches don't apply to it.
- The security of the new 32-bit code as a whole (the arena, the A32
  memory callbacks, JNI on ARM32, the new shims) is reviewed in a
  separate read-only note, not here.

### Untested assumptions

- `0xFFFFFFFF` is what the ARM32 NDK passes as "size unknown" to the
  `_chk` functions (`__builtin_object_size` of `(size_t)-1` at 32 bits).
- MSVC's `GetFileAttributesW` reports `FILE_ATTRIBUTE_REPARSE_POINT` on a
  junction anywhere on the path we check (each folder is checked by its
  own path, so a junction higher up is caught at its own level).

### Test on Windows (when Tom builds)

1. A 32-bit APK (e.g. 3.6.0): **Extract** → the version folder has
   `work_bins\.prr-port-folder` and `lib\armeabi-v7a\*.so`; the game
   starts. **Delete** it: it goes, with the backup zip.
2. Put a file of your own in `versions\<id>\work_bins\lib\armeabi-v7a`,
   **Extract** the same APK again: "Refused: …", your file and the libs
   are still there.
3. The 14.0.1 APK into the same version (ARM64 over ARM32): extracts,
   `lib\armeabi-v7a` is gone, `lib\arm64-v8a` holds the new libs.
4. `test_bionic_vfs.exe`: `[PASS] test_arm32_prr_checks`.

## 2026-12-03: `072a2b1` → `4de1e25` (upstream, after v1.3.1)

- **Base:** fork `072a2b1`, the commit the last merge followed. Checked
  first: every file of `pc_port/port/` that differs from `4de1e25` is one
  of ours (a `PRR:` change or our own new file); `fork-root/` equals it
  (upstream changed nothing outside `port/`).
- **Ours:** `main` at `9b01648`.
- **Theirs:** fork `4de1e25`, `git diff --stat 072a2b1 4de1e25`: 5 files,
  +822 −187. Commits:
  - `274e8a4` "User can manually create a folder for the specific
    version of RR3": **New** button and popup (`ShowNewVersionPopup`),
    `CreateVersionProfile` (`dist_tools.cpp/.h`); Extract fills the active
    folder when it is empty or a custom name, else switches to a new
    auto-named one, and no longer writes the previous version's
    `profile.ini`; Extract and Browse no longer copy unextracted edit-box
    text into the config (`ReadEditText`); the legacy "Default" profile
    gets its own `profile.ini`; tests in `test_input_resize.cpp`.
  - `4de1e25` "Rewrote the launcher's string": wording of status lines,
    toasts and boxes in `configurator.cpp`, `dist_tools.cpp`,
    `updater.cpp`, including "This removes: …" in the Delete box.

### Files

| How | Files |
|---|---|
| Merged, clean | `src/updater.cpp` (text only), `tests/test_input_resize.cpp` |
| Merged, conflicts | `src/dist_tools.h` (3), `src/dist_tools.cpp` (7), `src/configurator.cpp` (6) |
| Ours only, unchanged by the merge | everything else |

Then changed for our fixes (below): `dist_tools.h`, `dist_tools.cpp`,
`configurator.cpp`, `tests/test_input_resize.cpp`,
`tests/test_clear_data.cpp`.

### Textual conflicts

**1–3. `dist_tools.h`, comments** on `SaveVersionProfileMeta`,
`LoadVersionProfileMeta`, `ExtractApkToVersionProfile`. Ours: the PRR
notes (S1, safe ids). Theirs: reworded for the new Extract and the
legacy `profile.ini`. **Resolved:** upstream's text, then ours.

**4. `dist_tools.cpp`, end of `BackupSavesThenRemove`.** Ours: "Deleted N
folder(s)" + backup note (the function is shared by Clear data and
Delete version). Theirs: reworded the old Clear data's two lines.
**Resolved:** ours, in upstream's style ("Deleted 1 folder." / "Deleted
N folders."); `ResolveClearTargets`' "already absent" line takes
upstream's "Nothing to delete (userdata and work_bins are already
gone)."

**5. `dist_tools.cpp`, `SaveVersionProfileMeta`.** Ours: safe id only, no
file for the legacy profile. Theirs: legacy profile writes
`<base>\userdata\profile.ini`; a version id is sanitized. **Resolved:**
upstream's legacy file, but in `<base>\profile.ini` (item 19); a version
id must pass `IsSafeVersionProfileId` as before.

**6–8. `dist_tools.cpp`, `LoadVersionProfileMeta`.** Ours: safe id, the
`out_wants_online` report, a file never turns Online mode on. Theirs:
reads the legacy `profile.ini` too, and clears the APK and data paths
when a profile has no `profile.ini` ("paths from another version never
carry over"), and `if (has_on) cfg.online_mode = on`. **Resolved:**
upstream's structure and the path clearing; ours for the id check and
Online mode (`off` applies, `on` is only reported). Upstream's "no
`profile.ini` → `online_mode = false`" kept: it only turns it off.

**9. `dist_tools.cpp`, `DeleteVersionProfile`.** Ours: the V4 checks and
save backup. Theirs: reworded the messages of its own unchecked version.
**Resolved:** ours, with upstream's wording ("is already gone",
"Deleted versions/<id>." + backup note).

**10. `dist_tools.cpp`, `ExtractApkToVersionProfile`, the same-folder
branch.** Ours: no auto-on, clear the data folder for a new PRR folder.
Theirs: `if (is_prr && cfg.readonly_files_dir.empty()) online_mode =
true`. **Resolved:** neither assignment; see item 16.

**11. `configurator.cpp`, `BtnExtractApk`, after the result box.** Ours:
the Yes/No Online question. Theirs: box retitled "APK unpacked".
**Resolved:** ours with upstream's title.

**12. `configurator.cpp`, `BtnBrowseData`.** Ours: V5 check and note,
`profile.ini` saved only for a named version. Theirs: `profile.ini`
saved for the legacy profile too, toast "Data folder set". **Resolved:**
ours, saving for both (legacy goes to `<base>\profile.ini`), upstream's
toast.

**13. `configurator.cpp`, `BtnOpenVersionDir` and `BtnDeleteVersion`,
first lines.** Ours: `ReadEditsToConfig()`, `base`, the safe-id check.
Theirs: dropped `ReadEditsToConfig()` (edit-box text is no longer
copied to the config without Extract). **Resolved:** upstream's removal;
our `base` and safe-id check kept.

**14. `configurator.cpp`, Delete box text.** Ours: lists the folders,
where saves are backed up, "nothing is deleted if a check or the backup
fails". Theirs: "This removes: …", "Export your save first if you want
to keep it". **Resolved:** upstream's "This removes:" layout with our
paths (legacy: `<base>\userdata` and `<base>\work_bins`, what is really
deleted; upstream shows `cfg.userdata_dir`) and our backup lines;
upstream's "export first" dropped, since the backup is automatic:

```
Delete version

Delete "RR3-v14.0.1"?

This removes:
C:\RR3PC\versions\RR3-v14.0.1

Your saves (userdata\doc) are backed up first, to a zip in:
C:\RR3PC
If a folder check or the backup fails, nothing is deleted.

Your other versions won't be touched.
                                         [ Yes ]  [[ No ]]
```

**15. `configurator.cpp`, `BtnPlay`, after the player said Yes.** Ours:
move the Online switch. Theirs: save `profile.ini` (legacy too).
**Resolved:** both.

### Conflicts that merged cleanly but undid ours

**16. S1, Extract.** Upstream's new target choice adds a
"switching to a new folder" branch that sets `cfg.online_mode = true` for
a Project Resurrection lib with no `profile.ini`. It merged cleanly.
**Fixed:** removed (the data folder is still cleared there, as before).
After this merge `ExtractApkToVersionProfile` has no `online_mode = true`;
the launcher asks after Extract, as before
([../pc-online-safety.md](../pc-online-safety.md)). Loading the target's
`profile.ini` inside Extract can only turn it off.

**17. S1, the launcher's start.** New: on `WM_CREATE` the launcher loads
the active version's `profile.ini` (`LoadVersionProfileMeta`, no
question). Through our `LoadVersionProfileMeta` it can turn Online mode
off, never on. Kept; the player's `rr3_pc.ini` choice stands.

**18. S1, New version.** `CreateVersionProfile` sets `online_mode =
false` and clears the APK and data paths. Kept (off is the safe way).

**19. S4, legacy `profile.ini` in `userdata`.** Upstream's legacy profile
keeps its `profile.ini` in `<base>\userdata`, which is the game's
writable `files/` folder (`vfs.cpp` `ResolveWrite`). Its
`readonly_files_dir` becomes the folder the game may read
([../pc-file-access.md](../pc-file-access.md)), and `apk_path` the file
`/storage/rr3/base.apk` maps to. So a game lib could write
`readonly_files_dir=C:\Users` there and read the player's files the next
time "Default (legacy)" is picked. **Fixed:** the legacy profile's
`profile.ini` is `<base>\profile.ini` (`LegacyProfileIniPath`: the legacy
profile's root, as `versions\<id>\profile.ini` is a version's), used by
`SaveVersionProfileMeta`, `LoadVersionProfileMeta`, `ListVersionProfiles`
and the launcher's start. A `userdata\profile.ini` is ignored. Delete of
the legacy profile removes `<base>\profile.ini` after the folders are
deleted (upstream's went with `userdata`).

**20. Folder names typed by the player (`CreateVersionProfile`).**
Checked against `..`, separators, drive letters, device names and
trailing dots or spaces:
- `SanitizeVersionProfileId` keeps only `A-Z a-z 0-9 . _ -`, turns
  spaces into `-`, trims leading and trailing `.`/`-`, and cuts at 48. So
  `..\..\Documents` → `Documents`, `C:\Users\me` → `CUsersme`, `14.0.1. .`
  → `14.0.1`, all inside `versions\`. No change needed.
- Device names: our `SanitizeVersionProfileId` (since the last merge)
  turns `CON`, `nul.txt`, `COM1` into `RR3-Custom`, so **New** with
  `CON` would quietly create `versions\RR3-Custom`. **Fixed** (Tom, 2026-12-03:
  refuse with a message, don't rewrite): new
  `VersionProfileIdFromName(raw, id, error)` gives the folder name or a
  reason ("'CON' is a name Windows reserves for devices. Pick another
  name."). Used by `CreateVersionProfile`, the popup's OK, and the
  popup's live preview, so all three agree.
- An existing link at `versions\<id>` counts as "already exists".
- Delete of a created folder: the V4 path, unchanged (item 21).

**21. V4 on the new folders.** Upstream's `CreateVersionProfile` made
`userdata`, `work_bins\lib\arm64-v8a` and `profile.ini` with no marker.
They hold only port files, so Delete would have accepted them, but a
first game start fills `userdata` with the game's files. **Fixed:** the
version folder, its `userdata` and its `work_bins` root are marked
(`MarkPortFolderIfOurs`), as Extract does. Every delete path after the
merge: **Delete** (Version row) → `DeleteVersionProfile` (legacy:
`ClearPortRuntimeFolders`; version: `CheckClearTarget` +
`ResolveClearTargets` + `BackupSavesThenRemove`). Upstream added no
other `remove_all` on a version or user folder (its Extract still only
removes its own `versions\.staging`).

**22. Extract with an unsafe `active_version`.** Upstream's new target
choice uses `versions\<active_version>` as a path. `active_version` is
already dropped by `ApplyPortableDefaultPaths` when it fails
`IsSafeVersionProfileId`, but Extract now treats any such id as the
legacy root too, so it never becomes a path.

### Our changes on the new code

| Change | Check | Result |
|---|---|---|
| Updater off | `updater.cpp` diff | text only (status lines, "Update" box title); the three `kUpdaterEnabled` gates and their callers unchanged; no new caller |
| Dependencies | includes, `CMakeLists.txt` | none new |
| TLS, S3, S6, V3 | request path, `bionic_libc.cpp`, `discord_rpc.cpp` | not changed upstream |
| S1 | every `online_mode = true`, every place a file sets it | 1 ini read, 1 switch, 3 Yes/No boxes (Extract, Play, version switch / Delete), 1 `--online`. `profile.ini` (versions and legacy) only turns it off. Fixed: 16 |
| S4 | allowed folders | follow `cfg.userdata_dir` / `cfg.readonly_files_dir`; a created version sets both (`versions\<id>\userdata`, empty). Fixed: 19 |
| V4 | every delete path | 21 |
| V5 | depot stamp | per version, unchanged; Extract's note kept |
| V6 | browser opens | none added |

### Safety note on the new code

Not a full review (none was asked); what the merge checked in upstream's
new code beyond our changes:
- **New version popup:** the name is read with a buffer sized from
  `GetWindowTextLengthW`; the folder name is limited as in item 20; it
  goes through `create_directories` only. Fine.
- **Extract's target choice** reads the previous version's `profile.ini`
  (`apk_path`) and opens that APK to name it
  (`SuggestVersionProfileId` → `DetectApkManifestInfo`, the bounds-checked
  reader). A version's `profile.ini` sits outside the game's folders, so
  only the player edits it. Fine.
- **Legacy `profile.ini`:** was game-writable; fixed (19).
- **Path clearing on load** (no `profile.ini` → no APK, no data folder):
  safer than before, no change.
- **Wording:** no new link, command or path in the texts.

### Tests

- `tests/test_input_resize.cpp` (upstream's, Windows): upstream's new
  checks expected Online mode on after a Project Resurrection Extract and
  after loading a `profile.ini` with `online_mode=true`; changed to off
  (+ `out_wants_online` reported), with `PRR:` comments. The legacy case
  also checks `<base>\profile.ini` exists and `userdata\profile.ini`
  doesn't. The APK block still called `DeleteVersionProfile` with the
  old 4 arguments (left by the last merge; that block only builds, and
  runs, with upstream's own APKs on `D:\`); now the V4 signature.
- `tests/test_clear_data.cpp` (Windows), new cases: names refused by
  `VersionProfileIdFromName` (empty, spaces, `---`, `CON`, `nul.txt`,
  `com1`, `LPT9`, `  aux  `) and the names others become
  (`..\..\Documents`, `C:\Users\me`, `/etc/x`, `14.0.1. .`, `CONSOLE`);
  `CreateVersionProfile("CON")` makes no folder (not `RR3-Custom`
  either); `..\..\port\evil` lands in `versions\portevil`, nothing
  outside; a created version is offline, has no paths, and its three
  folders are marked; created twice refused; Delete of it backs up its
  saves and removes it; legacy `profile.ini` in `<base>`, a
  `userdata\profile.ini` ignored, `online_mode=true` only reported.
- **Run here** (clang 18, Linux): `test_version_profiles` and
  `test_depot_stamp` pass. The name logic (`TrimAscii`,
  `SanitizeVersionProfileId`, `VersionProfileIdFromName`, copied verbatim
  into a scratch harness) gives the results above for every case.
  `test_clear_data` and `test_input_resize` need Windows: not run.

### Compile check

**Not run.** zig was downloaded (pip `ziglang`) but running it was
refused by the session's permission check, as in the last merge. Only
the Linux checks above ran. Not built with MSVC, not linked, not run.

md5 after the merge: `configurator.cpp` `f45ab979a91b61f806ae67cc69034e56`,
`dist_tools.cpp` `405b5195cc56defede39f5d70dc8eaae`, `dist_tools.h`
`4d22f2ae2acf82eea49e334388afc791`, `updater.cpp`
`1250a893a5e0ad196c046e41ffaeeeb1`.

### Untested assumptions

- An empty version folder made by **New**, then filled by a game start,
  is accepted by Delete through its markers (`CheckClearTarget`), as an
  Extracted one is.
- A player's existing `<base>\userdata\profile.ini` from upstream's build
  is not read: the legacy profile starts with the paths in `rr3_pc.ini`
  and writes `<base>\profile.ini` from then on.

### Test on Windows (when Tom builds)

1. **New**, type `CON`: the popup shows the reason, OK refuses; no
   `versions\CON` or `versions\RR3-Custom`.
2. **New**, type `..\..\Test`: preview `versions/Test`; created there;
   `versions\Test` has `.prr-port-folder`, as do its `userdata` and
   `work_bins`.
3. Extract a Project Resurrection APK into it: the Online question
   shows (default No); No keeps it off.
4. Play once, then **Delete** it: the box says "This removes:" and the
   backup line; Yes deletes it and writes `prr_clear_backup_*.zip`.
5. "Default (legacy)": set a data folder; `<base>\profile.ini` holds it,
   `userdata\profile.ini` doesn't exist.

## 2026-12-02: `294e0ba` → `072a2b1` (upstream v1.3.1)

- **Base:** fork `294e0ba`, the commit the last merge followed. Checked
  first: every file of `pc_port/port/` that differs from `294e0ba` is one
  of ours (a `PRR:` change or our own new file); `fork-root/` equals it.
- **Ours:** `main` at `8c4acc7`, with our changes since the import:
  updater off, pinned dependencies, TLS our-CA, S1 + S3, V6, S4, S6, V3,
  V4, V5 (one doc each in `pc_port/docs/`).
- **Theirs:** fork `072a2b1` (upstream v1.3.1), `git diff --stat 294e0ba
  072a2b1`: 15 files, +1360 −280. Commits: `ef1dc33` FUNDING.yml,
  `06aedd5` README, `f3c3c22` "Publish 1.3.1" (version folders
  `versions/<id>/{userdata,work_bins}` with `profile.ini`, Delete version,
  second key bindings, About tab with GitHub and donate buttons, Open
  version folder, car LOD tuning on High/Ultra, game version read from
  the APK manifest), `072a2b1` updater helper fixes.

### Files

| How | Files |
|---|---|
| Taken from upstream (we hadn't changed them) | root `README.md`, `src/input_pc.cpp/.h`, `src/config.cpp` (then changed, below) |
| New from upstream | `.github/FUNDING.yml` (in `fork-root/`) |
| Merged, clean | `package_dist.cmd`, `src/dist_tools.h`, `src/java_firemint.cpp`, `src/java_offline_stubs.cpp`, `src/main.cpp`, `src/updater.cpp`, `tests/test_input_resize.cpp` |
| Merged, conflicts | `src/config.h` (1), `src/dist_tools.cpp` (1), `src/configurator.cpp` (4) |
| Ours only, unchanged by the merge | everything else (`build.cmd`, `fetch_deps.*`, `third_party.lock.json`, `bionic_libc.*`, `vfs.cpp`, `discord_rpc.cpp`, `prr_*.h`, tests) |

Then changed for our fixes (below): `config.h`, `config.cpp`,
`dist_tools.h`, `dist_tools.cpp`, `configurator.cpp`,
`port_folder_marker.h`, `CMakeLists.txt` (one test target),
`tests/test_clear_data.cpp`, new `tests/test_version_profiles.cpp`.

### Textual conflicts

**1. `config.h`, after `kGithubRepoSlug`.** Ours: `kUpdaterEnabled =
false`. Theirs: new `kDonationUrl`. **Resolved:** both.

**2. `dist_tools.cpp`, `ClearPortRuntimeFolders`.** Theirs only reworded a
comment in the old work_bins search loop, which V4 had replaced.
**Resolved:** ours.

**3. `configurator.cpp`, Updates card (Files & saves).** Ours: the
toggle and Check button only if `kUpdaterEnabled`, a wider status line.
Theirs: everything moved up 2 px, and a new About tab after it.
**Resolved:** our structure at upstream's new positions (`499`, `468`,
`487`, `483`), then upstream's About tab as it is.

**4. `configurator.cpp`, `BtnExtractApk`.** Ours: `ExtractArm64LibsFromApk`
into `work_bins_dir`, the V5 cleared-cache note, no auto-on, the "Clear
data" tip. Theirs: `ExtractApkToVersionProfile` (a version folder per
APK), refresh of the version list and the Online switch, no tip (the
button is gone). **Resolved:** upstream's call; our Yes/No Online
question after the "Extraction complete" box kept (it now also records
the choice in `profile.ini`); the V5 note moved into
`ExtractApkToVersionProfile`; the tip dropped with the button.

**5. `configurator.cpp`, `BtnBrowseData`.** Ours: the V5 check with note.
Theirs: save the data folder to the version's `profile.ini`.
**Resolved:** both, ours first.

**6. `configurator.cpp`, `BtnClearData`.** Upstream removed **Clear data**
(button and `HitKind`) and added **Open** (version folder) and
**Delete** (version) in the new Version row. Ours: the V4 Clear data
(checks, list, backup). **Resolved:** upstream's buttons; Delete goes
through V4 (below), its box lists what goes and where the saves are
backed up. Our Clear data code stays in `dist_tools.cpp`, used by
Delete (`ClearPortRuntimeFolders` for the legacy folders,
`ResolveClearTargets` inside a version folder).

### Conflicts that merged cleanly but undid ours

**7. S1, Extract turned Online mode on.** `ExtractApkToVersionProfile`
(new, `dist_tools.cpp`) set `cfg.online_mode = true` twice for a Project
Resurrection lib (`is_prr && !had_meta`, and again for every `is_prr`).
**Fixed:** both removed; the launcher's question after Extract decides
([../pc-online-safety.md](../pc-online-safety.md)).

**8. S1, `profile.ini` turned Online mode on.** `LoadVersionProfileMeta`
copied `online_mode=` from `versions/<id>/profile.ini` into `cfg` when
the player switched versions (and after Extract or Delete, which load a
version). A file could switch Online mode on. **Fixed:** a value read
from `profile.ini` can turn it **off** but never **on**. When it says
`true` and Online mode is off, `LoadVersionProfileMeta` reports it
(`out_wants_online`) and the launcher asks, default No:

```
Online mode

The version "Project-Resurrection" was last used with Online mode on.

Turn on Online mode now?

Online mode connects to the internet: game servers and downloads.
Offline, the game makes no network connection.

You can change this any time with the Online mode switch (Graphics tab).

                                         [ Yes ]  [[ No ]]
```

Asked after a switch in the Version list and after **Delete** loads the
next version. Yes: on, saved to `rr3_pc.ini` and the version's
`profile.ini`. No: stays off. `SaveVersionProfileMeta` still writes the
current value, so `profile.ini` records the last choice. A direct launch
(`--play`) reads only `rr3_pc.ini`, never `profile.ini`. Proposal taken:
Tom's go-ahead on the plan (2026-12-02), which proposed this or ignoring
the key; this keeps upstream's per-version memory without letting a file
decide.

**9. V4, Delete version.** Upstream's `DeleteVersionProfile`:
- empty id ("Default (legacy)"): called the old 4-argument
  `ClearPortRuntimeFolders(userdata, work_bins, readonly, status)`, which
  V4 replaced (it would not compile against ours) and which had no checks
  or backup;
- a version: `remove_all(versions/<SanitizeVersionProfileId(id)>)` after
  a string-prefix test on canonical paths, no marker, no backup. The
  sanitized id can name **another** folder than the one shown
  (`My Version` → `My-Version`).

**Fixed** (`dist_tools.cpp`, `DeleteVersionProfile(base, id, guard,
backup_dir, status)`):
- empty id: `ClearPortRuntimeFolders(<base>\userdata,
  <base>\work_bins\lib\arm64-v8a, guard, backup_dir)`, the Clear data
  path unchanged (default userdata = `<base>\userdata`);
- a version id must pass `IsSafeVersionProfileId` (below) as it is;
  absent folder: nothing to do;
- `<base>\versions` must not be a link or junction;
- the version folder goes through `CheckClearTarget` with a new kind,
  `PortFolderKind::VersionRoot`: not a link, junction, file or drive
  root; no protected folder inside it (exe/base/ini folder, APK and its
  folder, data folder, home, shell folders, and now `<base>\versions`);
  not inside the data folder; marker, or only `userdata`, `work_bins`,
  `profile.ini` and the marker in it;
- it must lie inside `<base>\versions` (component-wise, case-insensitive)
  and not be it;
- its `userdata` and `work_bins` go through `ResolveClearTargets`, the
  same checks as Clear data; an older unmarked `userdata` with game files
  is accepted only as `versions\<id>\userdata` with the port's
  `_proc\cpuinfo`;
- saves backed up: `userdata\doc` zipped to
  `prr_clear_backup_<time>.zip` next to the exe, checked, then the
  version folder removed. Any failed check or backup: nothing deleted.

The backup-and-remove step is now one function,
`BackupSavesThenRemove`, used by Clear data and Delete.
`ExtractApkToVersionProfile` marks the new folders while they hold only
port files: the version's `work_bins` root and `userdata` after the copy,
and the version folder after `profile.ini` is written.
[../pc-clear-data.md](../pc-clear-data.md).

**10. Version ids from files.** `active_version` comes from `rr3_pc.ini`;
version ids from folder names under `versions\`. Upstream's check in
`ApplyPortableDefaultPaths` refused `/ \ : * ? " < > |`, `.` and `..`
but let through device names (`CON`, `NUL`, `COM1`, also `nul.txt`),
trailing dots and spaces, and control characters. **Fixed:** one rule,
`IsSafeVersionProfileId` (`config.h`, inline): 1–48 characters of
`A-Z a-z 0-9 . _ -`, not starting with `.` or `-`, not ending in `.`, not
a device name. That is the form `SanitizeVersionProfileId` produces (it
now also maps a device name to `RR3-Custom`). Used in
`ApplyPortableDefaultPaths` (unsafe: the version is dropped, as
upstream), `ListVersionProfiles` (unsafe folder names not listed),
`SaveVersionProfileMeta` and `LoadVersionProfileMeta` (refused, `cfg`
unchanged; upstream sanitized the id and switched to another folder),
`DeleteVersionProfile`, and **Open** (version folder).

**11. Open (version folder).** Upstream: `create_directories` then
`ShellExecuteW("open")` on `<base>\versions\<active_version>`. If that
path is a file, "open" runs it. **Fixed:** safe id only, opened only if
it is a folder, with the `explore` verb.

### Our changes on the new code

| Change | Check | Result |
|---|---|---|
| Updater off | callers of the three gated functions; new download code | gates in `updater.cpp` unchanged (clean merge). Upstream's changes there: the update zip now also skips `versions/`, the helper batch file uses delayed expansion, `/D` on `start`, `CREATE_NEW_PROCESS_GROUP` instead of `DETACHED_PROCESS`. All behind `kUpdaterEnabled`; no new caller. `DetectApkManifestInfo` reads the chosen APK, no network |
| Dependencies | new includes and libs | none: `dist_tools.h` in `java_firemint.cpp`/`java_offline_stubs.cpp` (ours). No `CMakeLists.txt` change upstream. `package_dist.cmd`: new `key_*_2` lines, no `D:\` |
| TLS | WinHTTP calls | same single path. New: the default User-Agent is `RealRacing3/<versionName> …`, `versionName` read from the APK manifest (`DetectInstalledGameVersion`, fallback `14.0.1`) |
| S1 | every `online_mode = true`, and every place a file sets it | 1 ini read, 1 switch, 3 Yes/No boxes (Extract, Play, version switch / Delete), 1 `--online`. `profile.ini` can only turn it off |
| S3 | redirects, `PrrHeaderOkCrossHost`, proxy | untouched (clean merge, PRR lines identical) |
| V6 | browser opens | unchanged in the game paths. The About tab's two buttons open fixed URLs (`https://github.com/PythonnXD/Real-Racing-3-PC-Port`, `kDonationUrl` `https://buymeacoffee.com/paithon_xd`) on the player's click; kept (Tom's brief) |
| S4 | the game's allowed folders | follow `cfg.userdata_dir` and `cfg.readonly_files_dir`, set from the active version by `ApplyPortableDefaultPaths` before `vfs.Initialize`. Nothing in `vfs.cpp` names `userdata` or `work_bins`. Covered |
| S6, V3 | `bionic_libc.cpp`, `discord_rpc.cpp` | not changed upstream |
| V4 | Clear data | button gone upstream; Delete version takes its checks (9) |
| V5 | stamp and cache | `EnsureDepotOverlayConsistent(cfg.readonly_files_dir, cfg.userdata_dir)`: per version, in `main.cpp`, Browse, and now inside `ExtractApkToVersionProfile` (note added to the Extract box when the cache is cleared). Each version has its own `userdata\.depot` and stamp |

### Tests

- `tests/test_version_profiles.cpp` (new target, plain C++): the ids
  `IsSafeVersionProfileId` accepts and refuses (traversal, separators,
  colons, spaces, device names with and without extension, 48/49
  characters, NUL inside); `VersionRoot` content check (Extract's layout
  accepted with and without marker; a stray file, an unknown folder, a
  file named `userdata.txt`, a folder named `profile.ini`, a link,
  refused; not a folder). **Run here** with clang 18 on Linux: passes.
  `test_depot_stamp` re-run: passes.
- `tests/test_clear_data.cpp` (Windows): new block for Delete version:
  unsafe ids refused (`..`, `../port`, `CON`, `My Version`); absent
  version; an unmarked 1.3.1 version folder accepted with backup; a stray
  file in it refused; a marked folder whose `userdata` lacks
  `_proc\cpuinfo` refused; a protected path inside refused; legacy empty
  id refused with a stray file, accepted without; `profile.ini`
  `online_mode=true` doesn't turn it on and is reported, `false` turns
  it off, an unsafe id leaves `cfg` unchanged; `SanitizeVersionProfileId`
  of `con`. **Not run** (Windows only).

### Compile check

**Not run in this session.** The zig/MinGW check of the earlier merges
needs zig; installing it (pip `ziglang`) was refused by the session's
permission check, and the container has no MinGW headers. Only the
portable parts were compiled (above). The Windows files (`config.cpp`,
`dist_tools.cpp`, `configurator.cpp`, …) are checked by reading only.
To do before or at Tom's build.

md5 after the merge: `configurator.cpp` `25674dc1cb59c350d3f74c5e1eebf5b6`,
`dist_tools.cpp` `092641cf4c0b02f6f6cf156ca46222eb`,
`dist_tools.h` `0d937a4708f64505316cab7449201f3e`,
`config.h` `c0d235cad974cb378f283a3dcf59efd5`,
`config.cpp` `34feb17c2ef7b14675a6df7a81bcb8bb`,
`port_folder_marker.h` `f044f8cd2617d25077f0af8e247d9a2b`.

### Left as upstream, noted

- **Clear data is gone** from the launcher (upstream). Its job is now
  **Delete** on the Version row, which deletes one version (or the legacy
  folders).
- **Extract with a stock lib** whose `profile.ini` says `online_mode=true`:
  Online mode stays off and nothing is asked (the Extract question is
  for patched and Project Resurrection libs only). The Graphics switch
  turns it on.
- `ExtractApkToVersionProfile` clears `versions\.staging` with
  `remove_all` at each Extract, and copies libs into an existing version
  folder with `overwrite_existing`. Port-owned names; left for the
  security review.
- The User-Agent's version now comes from the APK manifest (TLS row).
  Our CC sees `RealRacing3/14.0.1 …` for 14.0.1 APKs as before.
- Upstream's README and About tab call the port "Unofficial"; that is
  upstream's wording about itself, not ours.

### Untested assumptions

- The develified and PRR APKs' manifest `versionName` is `14.0.1`, so the
  User-Agent is unchanged for our server.
- MSVC's `remove_all` on a version folder removes a junction inside it
  without following it (same as V4).
- An install made by unmodified 1.3.1 has its version `userdata` without a
  marker; after the first start with this code it is marked if it holds
  only port files, otherwise Delete accepts it through `_proc\cpuinfo`.

### Test on Windows (when Tom builds)

1. Online mode off. **Extract** the PRR APK: "Extraction complete" (says
   `versions/Project-Resurrection/`), then the Online question; **No**:
   switch stays off. `versions\Project-Resurrection\` holds
   `.prr-port-folder`, `profile.ini`, `userdata\.prr-port-folder`,
   `work_bins\.prr-port-folder`.
2. Turn Online on, switch to another version, Online off, switch back:
   the "last used with Online mode on" box; **No**: stays off.
3. Edit a `profile.ini` to `online_mode=true`, switch to it: asked, not
   turned on.
4. **Delete** a version with saves: the box names the folder and the
   backup folder; Yes: folder gone, `prr_clear_backup_*.zip` next to the
   exe. Put a file `notes.txt` in a version folder: Delete refused,
   nothing deleted.
5. Default (legacy) with `userdata` and `work_bins`: Delete goes through
   Clear data's checks (box lists both, backup made).
6. Set `active_version=CON` in `rr3_pc.ini`: the launcher uses the legacy
   folders; no `versions\CON`.
7. **Open** on the Version row opens Explorer on the version folder.
8. About tab: both buttons open the browser on the fixed URLs.
9. Files & saves: Updates line "vX · Updater off in this build", no toggle
   or button.
10. Controls: second key bindings work (Up/Space/Left/Right, Del clears a
    secondary).

## 2026-12-01: `2ca4670` → `294e0ba` (upstream v1.3.0)

- **Base:** fork `2ca4670`, the commit `pc_port/` was imported from (PR
  #1260). Checked first: `c10b8a8`'s `pc_port/port/` and
  `pc_port/fork-root/` are byte-for-byte `2ca4670`.
- **Ours:** `main` at `26dce12`, with our four changes:
  `0a21f97` updater off, `a9c396e` dependencies, `4e201a1` TLS,
  `de57a4a` S1 + S3.
- **Theirs:** fork `294e0ba` (2026-12-01), `git diff --stat 2ca4670 294e0ba`:
  28 files, +15932 −300.

### Files

| How | Files |
|---|---|
| Taken from upstream (we hadn't changed them) | root `.gitignore`, root `README.md`, `port/.gitignore`, `CMakeLists.txt`, `bionic_libc.cpp`, `config.cpp`, `dist_tools.cpp/.h`, `gles_bridge.cpp`, `input_pc.cpp/.h`, `java_firemint.cpp/.h`, `jni_env.cpp/.h`, `main.cpp`, `vfs.cpp`, `tests/test_bionic_vfs.cpp`, `tests/test_input_resize.cpp`, `tests/test_smoke.cpp` |
| New from upstream | `assets/rr3_icon.png`, `assets/teto_assets.h`, `src/discord_rpc.cpp/.h` |
| Merged, clean | `package_dist.cmd`, `src/config.h`, `src/java_offline_stubs.cpp` |
| Merged, conflicts | `src/configurator.cpp` (2) |
| Ours only, unchanged by the merge | `build.cmd`, `fetch_deps.cmd`, `fetch_deps.py`, `third_party.lock.json`, `src/updater.cpp`, `src/prr_tls_pins.h` |

`main.cpp` and `java_firemint.cpp` were taken from upstream, then
changed for S1 (below). `fork-root/` equals the fork's root files again
(we had changed none of them).

### Textual conflicts (`configurator.cpp`)

**1. Updates section of the Files & saves tab.** Ours: the status line
says "Updater off in this build" and the Auto-update toggle and Check
button are drawn only if `kUpdaterEnabled`. Theirs: new theme colours
(`pal.alt ? kAltCrimson : kColAmber`, `pal.card_sub`, `pal.alt ?
br_card_txt : br_sec`).
**Resolved:** our structure with upstream's colours.

```cpp
if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
    ust = L"v" + Utf8ToWide(effective_version) + L" · Updater off in this build";
}
Gdiplus::SolidBrush br_ust(ToGdip(latest_release.update_available ? (pal.alt ? kAltCrimson : kColAmber) : pal.card_sub));
draw_txt(kContentX + 16, 501, kUpdaterEnabled ? 224 : 480, 18, ust.c_str(), f_sub, br_ust);

if (kUpdaterEnabled) {  // PRR: no update controls when the updater is off
    draw_txt(kContentX + 248, 470, 88, 62, L"Auto-update", f_sub, pal.alt ? br_card_txt : br_sec, &sf_right);
    DrawToggleSwitch(g, kContentX + 346, 489, sp_auto_update.val, HitKind::ToggleAutoUpdate);
    // Check button as before
}
```

**2. `HitKind::BtnExtractApk`, after a good extraction.** Ours: no
auto-on; the Yes/No question (default No) after the extraction box,
asked for `is_patched_14_0_1`. Theirs: auto-on for
`is_project_resurrection || is_patched_14_0_1`, plus a new "Clear data"
tip in the extraction box.
**Resolved:** no auto-on; upstream's tip kept; our question now asked
for both kinds of lib, `(is_project_resurrection || is_patched_14_0_1)
&& !online_mode`.

### Conflicts that merged cleanly but undid S1

S1 says the game makes no network connection unless the player chose
Online mode ([../pc-online-safety.md](../pc-online-safety.md)). Upstream
v1.3.0 broke that in three ways the line merge couldn't see.

**3. Play button, `configurator.cpp` `HitKind::BtnPlay`.** New upstream:
a Project Resurrection lib (`IsProjectResurrectionSo`) with no
`.depot` in Game Data turned Online mode on and saved it, without a word.
**Resolved:** the same kind of Yes/No box, default No:

```
Online mode

This Project Resurrection game lib downloads its game data online, so it
needs Online mode to start.

Turn on Online mode and play?

Online mode connects to the internet: game servers and downloads.

You can change this any time with the Online mode switch (Graphics tab).

                                         [ Yes ]  [[ No ]]
```

Yes: Online mode on (switch animates), saved, the game starts. No: the
launcher stays open, nothing changes. That lib with no `.depot` can't
start offline (upstream's own status line: "downloads assets online"),
so No can't mean "play offline".

**4. Direct launch, `main.cpp`** (`--play` or any game flag, no
launcher). New upstream: the same case turned Online mode on for that run
and printed "enabling Online mode".
**Resolved:** it doesn't start and exits with code 1:

```
[RR3] Project Resurrection lib with no local .depot: it downloads game data online, so it needs Online mode. Turn it on in the launcher or pass --online.
```

`--online` and `--offline` still win over the ini, as upstream.

**5. "Open in browser" paths.** Up to v1.2.0 every path that opens a web
page checked `online` first. v1.3.0 dropped the check from
`Platform.openURL` (`java_firemint.cpp`), `staticStartActivity` and
`UserInterfaceManager.WebBrowserOpenUrl`, and added unchecked ones:
`Context.startActivity`, `Intent.<init>` with a URI, `WebBrowserCreate`
static, `com/ea/nimble/WebView.display/show`, and `openURL`/`showWebView`
on `csdk/glucentralservices/util/AndroidPlatform`.
**Resolved:**
- `java_offline_stubs.cpp`: one check in `OpenBrowserUrlIfHttp`, which
  every one of those paths calls. `g_prr_online` is set from
  `cfg.online_mode` at the top of `RegisterOfflineStubs`. Offline, it
  logs `[OFFLINE] Browser URL suppressed: <url>`.
- `java_firemint.cpp` `Platform.openURL` (its own code, not
  `OpenBrowserUrlIfHttp`): the `cfg_.online_mode` check is back, log
  `[OFFLINE] Platform.openURL suppressed: <url>` as in v1.2.0.

The `ShellExecuteW` calls in `configurator.cpp` open the release page
(updater, off) and a local folder; not game paths, unchanged.

### Our changes on the new code

| Change | Check | Result |
|---|---|---|
| Updater off | every `CheckForUpdates`, `DownloadFileWithProgress`, `LaunchUpdateApplyHelper` caller; any new WinHTTP/URL download outside `updater.cpp` and `java_offline_stubs.cpp` | callers unchanged (launcher check, dialog, `--check-update`); all three gated in `updater.cpp`, which upstream didn't touch. New code has no other download. `discord_rpc.h` holds two GitHub URLs (icon, button) that it hands to the Discord app over a local pipe; the port fetches nothing |
| Dependencies | `#include`s and libraries upstream added; `D:\` paths | new: `windows.h`, `mmsystem.h`, `zlib.h` (pinned), standard headers, `assets/teto_assets.h` (in the repo). `CMakeLists.txt`: `discord_rpc.cpp` added to `rr3_config_lib`, `winmm` linked (Windows). No `third_party.lock.json` change. `build.cmd`, `package_dist.cmd`: no `D:\`. `package_dist.cmd` writes upstream's new `[discord] discord_rpc=true` default |
| TLS | WinHTTP calls in the new `java_offline_stubs.cpp` | one `WinHttpOpen` (`PrrOpenSession`), one `WinHttpConnect`/`SendRequest` (`PrrExecuteHop`), one caller (`ExecuteWinHttpRequest` from `HttpRequest.post`). Upstream's changes there are JNI stubs and browser opens, no HTTP |
| S1 | every `online_mode = true` | 1 ini read (`config.cpp`), 1 switch toggle, 2 Yes/No boxes (Extract, Play), 1 `--online` flag. No auto-on left |
| S3 | redirect loop, `PrrHeaderOkCrossHost`, proxy | untouched by upstream; `git merge-file` clean, PRR lines identical |

### Compile check

`zig c++ -target x86_64-windows-gnu -std=c++20 -Wall -Wextra -c` (zig
0.17.1, MinGW headers; headers from the pinned zlib 1.4, SDL2 2.32.10,
ANGLE 2026-11-22, `rg_etc1.h`, `stb_image.h`, all sha256-checked against
`third_party.lock.json`) on `config.cpp`, `updater.cpp`,
`discord_rpc.cpp`, `dist_tools.cpp`, `configurator.cpp`,
`java_offline_stubs.cpp`, `java_firemint.cpp`, `main.cpp`, ours and
upstream's side by side:

- All compile, except `dist_tools.cpp:374` in **both** trees:
  `std::to_string` of `last_write_time(...).count()`, a 128-bit integer
  in libc++. Upstream code; MSVC's count is `long long`, so it should
  compile there.
- Warnings: the same as upstream's (missing field initialisers), plus the
  TLS fix's MSVC-only `#pragma comment` (unknown to MinGW).
- Not built with MSVC, not linked, not run.

md5 after the merge: `configurator.cpp` `95d16a4b0aa86d070261d3ad1b4d8f67`,
`java_offline_stubs.cpp` `7752596e6e43264123e4f79112c2f252`,
`main.cpp` `ad90301b2f4ef1b6eae6e9fe075ef2a7`,
`java_firemint.cpp` `3e4eda96865e9d49b9822b058624d4a8`.

### Left as upstream, noted

- **Discord Rich Presence is on by default** (`discord_rpc = true`,
  `package_dist.cmd`). It talks only to a local Discord app, but shows
  the player's activity to their Discord friends. Kept as upstream: Tom
  wants it, on by default (2026-12-01).
- Tests still hold `d:\Real Racing 3\…` paths (`test_bionic_vfs.cpp`,
  `test_input_resize.cpp`, `test_elf_cpu.cpp`), as before the merge: the
  no-`D:\` change covered the build scripts only.

### Untested assumptions

- A Project Resurrection lib with no `.depot` really can't start offline
  (from upstream's status text and `CanLaunch`). If it can, the Play box
  and the direct-launch exit could let it start offline instead.
- `RegisterOfflineStubs` runs before the game can open a URL (it
  registers the classes that do), so `g_prr_online` is set in time.

### Test on Windows (when Tom builds)

1. Launcher, Online mode off, Project Resurrection APK, no `.depot`:
   **Extract** → extraction box (with the Clear data tip), then the Yes/No
   box; **No**. **Play** → the Play box; **No**: launcher stays, switch
   off. **Play** → **Yes**: switch on, game starts.
2. Same, `rr3_pc.exe --play` with Online mode off: exits 1 with the
   message above. `--play --online`: starts.
3. Offline with a stock lib: tap an in-game web link (news, support):
   no browser opens; log `[OFFLINE] … suppressed`. Online: it opens.
4. Files & saves tab, both themes: Updates line reads "vX · Updater off
   in this build", no toggle or button.
