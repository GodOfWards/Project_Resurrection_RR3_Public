# PC port: upstream updates merged in

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

How upstream's changes (PythonnXD/Real-Racing-3-PC-Port, through our fork
GodOfWards/PRR-PythonnXD-PC-Port) are brought into `pc_port/` without
losing ours. Issue #1223.

## How a merge is done

1. Read-only clone of the fork; never push there (`../README.md`).
2. Three-way merge per file, `git merge-file`: **base** = the fork commit
   `pc_port/` last followed, **ours** = `main`'s `pc_port/port/` and
   `pc_port/fork-root/`, **theirs** = the new fork commit. Files only
   upstream changed are taken as they are; files only we changed stay.
3. Conflicts resolved by hand, each one listed in the details.
4. Each PRR change checked against the new code, not only the merged
   lines: upstream may add a new path (a new update call, a new request,
   a new place that turns online mode on, a settings file the game lib
   can write, a folder made without the V4 marker) that merges cleanly
   and still undoes ours.
5. zig/clang compile check against MinGW headers, ours and upstream side
   by side. Not built with MSVC, not run.
6. `../README.md` records the new base commit.

**Base after a fork sync:** once our work is copied to the fork (below),
the fork's new commit is the base for the next merge, not the upstream
commit before it. Its `port/` equals ours, so only upstream's new
changes show up as "theirs".

## Copying our work to the fork

Tom does this by hand (sessions never push to the fork). A session
packs `pc_port/port/` from `main` (`git archive origin/main pc_port/port`,
re-rooted to `port/`) as `prr-port.tgz` with its md5; Tom runs, in
Termux:

1. `md5sum ~/storage/downloads/prr-port.tgz`: matches the md5 given.
2. Fresh clone of the fork; `git log -1 --oneline` shows the commit
   `pc_port/` last followed (else stop: upstream moved, merge first).
3. `git rm -rq port`, then `tar xzf ~/storage/downloads/prr-port.tgz -C .`,
   then **`git add -A -f port`**. The `-f` matters: `port/.gitignore`
   ignores `*.png`, so a plain `git add -A` leaves tracked images such
   as `assets/pcport.png` (the README banner) deleted. That happened on
   the first sync (2026-12-03) and was fixed by `a01c6f0`.
4. `git status --short | grep '^D'` prints nothing (no file dropped).
5. Commit, push, delete the clone.
6. A session checks the fork's `port/` against `main`'s
   `pc_port/port/` (`diff -rq` of both archives) and records the sync
   below and in `../README.md`.

`fork-root/` is copied the same way when it differs from the fork's
root files: a session sends the changed file with its md5, Tom replaces
it in a fresh clone (step 2's check first), `git diff --stat` shows only
that file, then commit and push.

## Fork syncs

| Date | Fork before → after | `main` copied | Notes |
|---|---|---|---|
| 2026-12-03 | `cc69c45` → `b7e77f9`, `a01c6f0` | `5772635` | First sync: every PRR change so far. `a01c6f0` restores `port/assets/pcport.png`, dropped by `git add -A` without `-f`. Checked identical afterwards |
| 2026-12-03 | `a01c6f0` → `bce8ecd` | `96b2594` | `README.md` only: our "Project Resurrection changes" section (`fork-root/README.md`, #1420). Checked identical afterwards (md5 `7d0ce762…`) |

## Merges

| Date | Base → new | Upstream | Conflicts | Details |
|---|---|---|---|---|
| 2026-12-03 | `4de1e25` → `cc69c45` | v1.4.0 "32-bit Supports": ARMv7 guest (Dynarmic A32+A64, ELF32, 32-bit shims, JNI, audio, GL), Extract takes either ABI and deletes the other ABI's folder | 7 textual (`bionic_libc.cpp` ×4, `dist_tools.cpp` ×2, `test_bionic_vfs.cpp`), 5 that merged cleanly but skipped S4, S6 or V4 on the 32-bit paths | [details](details/pc-upstream-merges-details.md) |
| 2026-12-03 | `072a2b1` → `4de1e25` | New version (create an empty version folder by name), Extract fills the active empty or custom folder, the legacy profile gets its own `profile.ini`, launcher texts rewritten | 16 textual (`dist_tools.h` ×3, `dist_tools.cpp` ×7, `configurator.cpp` ×6), 3 that merged cleanly but undid S1 or S4 or skipped V4 | [details](details/pc-upstream-merges-details.md) |
| 2026-12-02 | `294e0ba` → `072a2b1` | v1.3.1: version folders (`versions/<id>`, `profile.ini`), Delete version (Clear data removed), second key bindings, About tab (GitHub, donate), updater helper fixes | 6 textual (`config.h`, `dist_tools.cpp`, `configurator.cpp` ×4), 5 that merged cleanly but undid S1 or V4 or skipped checks | [details](details/pc-upstream-merges-details.md) |
| 2026-12-01 | `2ca4670` → `294e0ba` | v1.3.0: Discord Rich Presence, launcher themes, "Clear data", stale-cache clearing, Project Resurrection APK detection, v7.6.0 support | 2 textual (`configurator.cpp`), 3 that merged cleanly but undid S1 | [details](details/pc-upstream-merges-details.md) |

**`cc69c45` (v1.4.0, 32-bit) in one line each, for our changes:**
- **Updater off, TLS, S3, V3, V5:** still hold. The one request path is
  unchanged; upstream's new `CC_HttpRequest_Class` (older libs) is a copy
  of the same class, so it uses it too.
- **Dependencies:** Dynarmic now builds with `"A32;A64"`. Our pinned
  commit has the A32 frontend and every A32 name upstream uses (read, not
  built): no new pin.
- **S1, online mode by choice:** upstream's auto-on in Extract came back
  in the conflict; dropped again. No new path turns it on.
- **S4, file access:** every new or changed path shim still goes through
  the VFS (`chown`, `utime` are no-ops). Our refused-path errno now
  reaches the 32-bit game too (`SetBionicErrno`).
- **S6, bounds:** on 32-bit, `__memcpy_chk`, `__memmove_chk`,
  `__memset_chk`, `__strlen_chk` were the plain functions: now checked.
  `%n` is refused on both; its argument is skipped at the guest's width.
  `__fwrite_chk`/`__read_chk` limits use the guest's 32-bit `size_t`.
  32-bit guest pointers are zero-extended where our checks read them.
- **V4, deletes:** Extract's new deletes of `lib\<abi>` folders now
  refuse links/junctions and folders with the player's files (nothing
  deleted then). The marker and Delete checks know `librmeabi-v7a`, so
  a 32-bit version is marked and deletable like a 64-bit one.

**Compile check for `cc69c45`: not run** (zig refused in this session);
portable tests run on Linux. See details.

**`4de1e25` in one line each, for our changes:**
- **Updater off:** still holds; upstream changed only its texts.
- **Dependencies, TLS, S3, S6, V3, V5:** untouched.
- **S1, online mode by choice:** Extract into a new folder turned it on
  again for a Project Resurrection lib. Fixed: removed; the launcher asks
  as before. The legacy profile's `profile.ini`, like a version's, can
  turn it off, never on.
- **S4, file access:** upstream put the legacy profile's `profile.ini`
  (which sets the data folder the game may read) inside `userdata`, which
  the game can write. Fixed: it lives in the port's base folder.
- **V4, Delete:** New version's folders weren't marked. Fixed: marked as
  Extract's are; every delete path still goes through the Clear data
  checks and save backup. The box takes upstream's "This removes:"
  wording with our paths and backup lines.
- **Folder names (New version):** upstream's sanitizer already keeps
  every typed name inside `versions\` (no `..`, separators, drive letters,
  trailing dots). Windows device names (`CON`, `NUL`, `COM1`) are now
  refused with a message instead of becoming `RR3-Custom`.

**Safety note on upstream's new code** (no separate review): the New
popup reads its text safely and makes folders only under `versions\`;
Extract's new target choice reads only the player's own `profile.ini`
files; nothing else new touches files, the network or links. Details:
[details](details/pc-upstream-merges-details.md#safety-note-on-the-new-code).

**Compile check for `4de1e25`: not run** (zig refused in this session);
portable tests and the name check run on Linux. See details.

**v1.3.1 in one line each, for our changes:**
- **Updater off:** still holds; upstream's helper fixes merged, all behind
  `kUpdaterEnabled`.
- **Dependencies, TLS, S3, S6, V3:** no new library, same request path,
  untouched. The User-Agent's version now comes from the APK manifest.
- **S1, online mode by choice:** Extract into a version folder turned it
  on for a Project Resurrection lib, and a version's `profile.ini` turned
  it on when switching. Fixed: Extract asks as before; `profile.ini` can
  turn it off, never on; when it says on, the launcher asks (default No).
- **S4, file access:** follows the active version's `userdata` and data
  folder; covered without change. Version ids are now limited to the
  names the port makes (no device names, no traversal).
- **V4, Clear data:** upstream replaced it with Delete version, which had
  no checks and no backup (and the legacy path called the old Clear
  data). Fixed: Delete takes Clear data's checks and save backup; new
  version folders are marked.
- **V5, depot cache:** per version (each has its own `userdata\.depot`
  and stamp); Extract shows the cleared-cache note.
- **Donate, GitHub, Open folder buttons:** kept; fixed URLs, and Open
  opens only a version folder.

**Compile check for v1.3.1: not run** (no zig or MinGW headers in this
session); portable tests run. See details.

**v1.3.0 in one line each, for our changes:**
- **Updater off:** still holds. Every update path still ends in the three
  gated functions in `updater.cpp`, which upstream didn't change.
- **Dependencies:** no new third-party library. `discord_rpc.cpp` needs
  only Windows headers; `winmm` is a Windows system lib. `D:\` paths
  stay gone from `build.cmd` and `package_dist.cmd`.
- **TLS:** still on the only request path (`ExecuteWinHttpRequest` →
  `PrrExecuteHop`); upstream's changes to `java_offline_stubs.cpp` add no
  HTTP request.
- **S1, online mode by choice:** upstream added two places that turn it
  on by themselves for a Project Resurrection lib without a local
  `.depot`, and dropped the offline check on every "open in browser" path.
  Fixed: the launcher asks, the direct launch stops with a message, and
  browser links stay closed offline ([pc-online-safety.md](pc-online-safety.md)).
- **S3, redirects and proxy:** untouched by upstream, still in place.

**Not looked at here:** the security of upstream's new code (Discord RPC,
embedded images, "Clear data"). A separate review covers it.

**Status:** untested until Tom builds it.
