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
| [docs/](docs/) | feature docs, `X.md` (summary) + `details/X-details.md` (every step), like `docs/`: [pc-updater-off.md](docs/pc-updater-off.md) (self-updater off in PRR builds), [pc-online-safety.md](docs/pc-online-safety.md) (online mode only by choice, safe redirects and proxy), [pc-upstream-merges.md](docs/pc-upstream-merges.md) (upstream updates merged in), [pc-file-access.md](docs/pc-file-access.md) (the game lib reads only its own folders; S4), [pc-bounds-checks.md](docs/pc-bounds-checks.md) (libc shims: fortify size checks, no `%n`), [pc-clear-data.md](docs/pc-clear-data.md) ("Clear data" deletes only the port's own folders, saves backed up first; V4), [pc-depot-cache.md](docs/pc-depot-cache.md) (download cache cleared only when the data folder changes; V5), [pc-discord-pipe.md](docs/pc-discord-pipe.md) (Discord pipe: SQOS flags, same-user check; V3), [pc-stack-canary.md](docs/pc-stack-canary.md) (full-entropy stack canary; X5), [pc-extract-copy-first.md](docs/pc-extract-copy-first.md) (Extract copies the new libs before deleting the old; X2), [pc-libc-sizes.md](docs/pc-libc-sizes.md) (`scanf` `%p` and `localeconv` sized for bionic; X7, X8) |
| [port/](port/) | the port's code (loader, Dynarmic CPU, shims, GLES bridge, tests), a copy of the fork's `port/` tree. Built on Windows with MSVC (`port/build.cmd`) |
| [fork-root/](fork-root/) | the fork's root files (`LICENSE` GPL-3.0, `README.md`, `CONTRIBUTING.md`, `.gitignore`, `.github/FUNDING.yml`), kept so the fork can be rebuilt from here |
| [tools/](tools/) | PC tools of our own (scripts, checks) with their tests. None yet |
| [tables/](tables/) | PC builds and tables. None yet |

**Status (2026-12-04):** the port's code is imported and brought up to
upstream `5b2326b` (after v1.4.0: input rework, controller rumble,
Winter theme without its music; below); PRR changes so far: the self-updater is off,
pinned dependencies, TLS with our CA for our CC, online mode only by
choice with safe redirects, file reads confined to the port's folders. Nothing built or tested by us. The decisions waiting for
Tom are listed in #1063 and #1223.

**Imported code:** `port/` and `fork-root/` follow upstream at commit
`5b2326b` (2026-12-04: keyboard, mouse steering and wheel scrolling,
controller deadzone, sensitivity and rumble, gamepad cursor hidden
without a pad, Winter theme), merged three-way into our changes on
2026-12-04 (base `cc69c45`, the previous upstream merge; issue #1223).
Upstream's `assets/winter_bgm.mp3` is not imported (source and licence
not stated): kept out (Tom, 2026-12-04) until PythonnXD states its source and licence.
Upstream files are byte-for-byte the fork's except where a `PRR:`
comment marks our change; our own files are new (`fetch_deps.*`,
`third_party.lock.json`, `src/prr_tls_pins.h`, `src/prr_depot_stamp.h`,
`src/port_folder_marker.h`, `tests/test_clear_data.cpp`,
`tests/test_depot_stamp.cpp`, `tests/test_version_profiles.cpp`). The merge, its conflicts
and how our changes were checked on the new code:
[docs/pc-upstream-merges.md](docs/pc-upstream-merges.md).
To copy our work to the fork, Tom copies
`pc_port/port/` to the fork's `port/` and `pc_port/fork-root/*` to its
root (steps: [docs/pc-upstream-merges.md](docs/pc-upstream-merges.md),
"Copying our work to the fork").
**Fork in sync (2026-12-04):** the fork's `main` at `77274bb` (our
copy of the upstream `5b2326b` merge, #1448, on top of `bce8ecd`) has a
`port/` identical to `main`'s `pc_port/port/` and a `README.md`
identical to `pc_port/fork-root/README.md` at `8b3d76c`. The fork's
history doesn't hold upstream's 9 commits (copied, not synced), so GitHub
shows it behind upstream; don't press "Sync fork". The next upstream
merge uses `5b2326b` as its base ("Which base" in
[docs/pc-upstream-merges.md](docs/pc-upstream-merges.md)). Third-party dependencies (`port/third_party/`), builds and user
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

## History (merged PRs, from the start)

Everything below is untested in game until Tom builds the port.

**Setup and process**

| PR | Date | What |
|---|---|---|
| #1224 | 2026-11-29 | Review of the community Windows port (`analysis/pc-community-port.md`) |
| #1240 | 2026-11-30 | Fork `GodOfWards/PRR-PythonnXD-PC-Port` recorded |
| #1259 | 2026-11-30 | Work in the private repo; Tom pushes to the fork by hand |
| #1260 | 2026-11-30 | Port code imported into `port/` |
| #1418 | 2026-12-03 | First fork sync recorded; copy steps (`docs/pc-upstream-merges.md`) |
| #1420 | 2026-12-03 | "Project Resurrection changes" section in the fork's README (`fork-root/README.md`) |

**Our fixes in the port**

| PR | Date | What |
|---|---|---|
| #1261 | 2026-11-30 | Self-updater off |
| #1262 | 2026-11-30 | Dependencies pinned with SHA-256, `fetch_deps`, no `D:\` paths |
| #1264 | 2026-11-30 | TLS certificate checks again; only our CA for our CC (S2) |
| #1267 | 2026-11-30 | Online mode only by choice (S1); safe redirects, no WPAD proxy (S3) |
| #1305 | 2026-12-01 | Game lib file reads confined to the port's folders (S4, V9) |
| #1306 | 2026-12-01 | Fortify size checks enforced, `%n` refused (S6, V9) |
| #1327 | 2026-12-02 | Discord pipe: SQOS flags, same-user check (V3) |
| #1328 | 2026-12-02 | Depot cache cleared only when the data folder changes (V5) |
| #1329 | 2026-12-02 | "Clear data" deletes only the port's own folders, saves backed up first (V4) |
| #1415 | 2026-12-03 | Full-strength stack canary (X5) |
| #1416 | 2026-12-03 | Extract copies the new libs before deleting the old (X2) |
| #1417 | 2026-12-03 | `scanf %p` and `localeconv` sized for bionic (X7, X8) |

**Upstream merges** (our fixes kept; details in `docs/pc-upstream-merges.md`)

| PR | Date | Upstream | Also fixed in the merge |
|---|---|---|---|
| #1303 | 2026-12-01 | v1.3.0: Discord, Clear data, PRR APK detection | V1 (online mode on by itself), V6 (links only online) |
| #1360 | 2026-12-02 | v1.3.1: version folders | Online mode from Extract or `profile.ini`; S4, V4, V5 for version folders |
| #1386 | 2026-12-03 | Manual version folders, rewritten texts | Online mode, folder names, delete checks |
| #1409 | 2026-12-03 | v1.4.0: 32-bit ARMv7 support | S4/S6 on the 32-bit shims (X1), lib-folder deletes checked (X2) |
| #1448 | 2026-12-04 | `5b2326b`: input rework, rumble, gamepad cursor, Winter theme | Code-patch sites checked inside the lib's code; Winter music not imported |

**Reviews and analysis** (no code)

| PR | Date | What |
|---|---|---|
| #1265 | 2026-11-30 | Security review of v1.2.0, S1–S17 (`analysis/pc-security-review.md`) |
| #1301 | 2026-12-01 | Review of v1.3.0, V1–V10 |
| #1359 | 2026-12-02 | Review of v1.3.1, W findings |
| #1408 | 2026-12-03 | Review of v1.4.0, X1–X10 |
| #1387 | 2026-12-03 | Threat model: PC clients on CC and MP (`analysis/pc-threat-model.md`); design issue #1385 |

**Server hardening from the threat model** (deployed 2026-12-03, #1410)

| PR | Date | What |
|---|---|---|
| #1390 | 2026-12-03 | CC v7.02: player secret checked on every sync (`--secret-check`, log first); iOS exemption checks the key |
| #1392 | 2026-12-03 | CC v7.03: invite address must be MP's; livery car list and per-member cap; ghost positions checked |
| #1395 | 2026-12-03 | CC v7.04: rate limits and disk caps (log first) |
| #1396 | 2026-12-03 | MP v0.55: control-message and range-admit limits, 256 connections, smaller log |

