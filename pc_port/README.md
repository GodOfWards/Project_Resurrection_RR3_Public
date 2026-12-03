# PC port

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Everything about RR3 on **PC** (Windows, Linux, Macs) is kept here,
separate from the Android work (`tools/`, `docs/`, `analysis/`) and the
iOS work (`ios/`). Only GitHub issues are shared with the rest of the
repo. Issue #1063.

| Folder | What |
|---|---|
| [analysis/](analysis/) | research notes: [pc-port.md](analysis/pc-port.md) (the routes: emulator, Apple Silicon Mac, loader port, static recompilation, the community Windows port; the lib measured), [pc-community-port.md](analysis/pc-community-port.md) (review of the community Windows port, #1223) |
| [docs/](docs/) | feature docs, `X.md` (summary) + `details/X-details.md` (every step), like `docs/`: [pc-updater-off.md](docs/pc-updater-off.md) (self-updater off in PRR builds), [pc-online-safety.md](docs/pc-online-safety.md) (online mode only by choice, safe redirects and proxy), [pc-upstream-merges.md](docs/pc-upstream-merges.md) (upstream updates merged in), [pc-file-access.md](docs/pc-file-access.md) (the game lib reads only its own folders; S4), [pc-bounds-checks.md](docs/pc-bounds-checks.md) (libc shims: fortify size checks, no `%n`), [pc-clear-data.md](docs/pc-clear-data.md) ("Clear data" deletes only the port's own folders, saves backed up first; V4), [pc-depot-cache.md](docs/pc-depot-cache.md) (download cache cleared only when the data folder changes; V5), [pc-discord-pipe.md](docs/pc-discord-pipe.md) (Discord pipe: SQOS flags, same-user check; V3) |
| [port/](port/) | the port's code (loader, Dynarmic CPU, shims, GLES bridge, tests), a copy of the fork's `port/` tree. Built on Windows with MSVC (`port/build.cmd`) |
| [fork-root/](fork-root/) | the fork's root files (`LICENSE` GPL-3.0, `README.md`, `CONTRIBUTING.md`, `.gitignore`, `.github/FUNDING.yml`), kept so the fork can be rebuilt from here |
| [tools/](tools/) | PC tools of our own (scripts, checks) with their tests. None yet |
| [tables/](tables/) | PC builds and tables. None yet |

**Status (2026-12-03):** the port's code is imported and brought up to
upstream `4de1e25` (v1.3.1 plus New version; below); PRR changes so far: the self-updater is off,
pinned dependencies, TLS with our CA for our CC, online mode only by
choice with safe redirects, file reads confined to the port's folders. Nothing built or tested by us. The decisions waiting for
Tom are listed in #1063 and #1223.

**Imported code:** `port/` and `fork-root/` follow the fork at commit
`4de1e25` (2026-12-03, upstream after v1.3.1: New version, rewritten
launcher texts), merged three-way into our changes on 2026-12-03 (base
`072a2b1`, upstream v1.3.1, the previous merge; issue #1223).
Upstream files are byte-for-byte the fork's except where a `PRR:`
comment marks our change; our own files are new (`fetch_deps.*`,
`third_party.lock.json`, `src/prr_tls_pins.h`, `src/prr_depot_stamp.h`,
`src/port_folder_marker.h`, `tests/test_clear_data.cpp`,
`tests/test_depot_stamp.cpp`, `tests/test_version_profiles.cpp`). The merge, its conflicts
and how our changes were checked on the new code:
[docs/pc-upstream-merges.md](docs/pc-upstream-merges.md).
To copy our work to the fork, Tom copies
`pc_port/port/` to the fork's `port/` and `pc_port/fork-root/*` to its
root. Third-party dependencies (`port/third_party/`), builds and user
data are ignored by `port/.gitignore` and never committed. Every change we
make to `port/` is noted at the top of the file it touches or in the
fork's `README.md`, as GPL-3.0 asks (§6 of the review).

**We work in this private repo; Tom pushes to the fork by hand** (Tom,
2026-11-30).
- **Code location:** the PC port code is worked on in `pc_port/`, in the same
  layout as the fork's `port/` tree.
- **The fork:**
  [GodOfWards/PRR-PythonnXD-PC-Port](https://github.com/GodOfWards/PRR-PythonnXD-PC-Port),
  of PythonnXD/Real-Racing-3-PC-Port, GPL-3.0. Tom copies changes there
  himself when needed, and brings upstream changes back the same way.
- **Sessions never push, commit or open PRs on the fork.**
- **Never copy EA files to the fork** (lib, APK, game data, anything from
  `game/`).

Details: [analysis/pc-community-port.md](analysis/pc-community-port.md) §8.

**Input:** the PC work starts from the same develified lib as Android
(`../game/develified-libRealRacing3.so.gz`, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) and, for Macs, the iOS executable
(`../game/ios/`). Binaries made from them are not committed.

**Not in `pc_port/`:** emulator and Mac players reach the same servers.
Any server change for them (attestation policy, build allowlist) goes in
`tools/rr3_cc_server.py` like every other server change.
