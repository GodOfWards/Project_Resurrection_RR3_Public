# iOS

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Everything about RR3 on **iOS** (v14.0.1, `RealRacing3` arm64 Mach-O).
The Android work stays where it is (`tools/`, `docs/`, `analysis/`).
Issue #299.

| Folder | What |
|---|---|
| [docs/](docs/) | feature docs: [ios-patch.md](docs/ios-patch.md) (summary), [details/ios-patch-details.md](docs/details/ios-patch-details.md) (every byte) |
| [tools/](tools/) | patch tools, one per feature like Android (`rr3_ios_cc_local.py`, `rr3_ios_debug_menu.py`, `rr3_ios_mtx.py`, `rr3_ios_build_tag.py`, `rr3_ios_drive_cost.py`, `rr3_ios_tt_laps.py`, `rr3_ios_login_popup.py`, `rr3_ios_username.py`), `rr3_ios_build.py` and their tests ([README](tools/README.md)) |
| [analysis/](analysis/) | research notes: [ios-binary.md](analysis/ios-binary.md), [ios-user-agent.md](analysis/ios-user-agent.md) (User-Agent tag, #741), [ios-https.md](analysis/ios-https.md) (https to CC, #1015) |
| [tables/](tables/) | [builds.csv](tables/builds.csv): every iOS build (i00, i01, ...), by executable md5; `tools/rr3_ios_build.py`; [ios-missing-assets.txt](tables/ios-missing-assets.txt): asset files the iOS packs still miss (#400); [ios-missing-assets.csv](tables/ios-missing-assets.csv): the same with md5s (`rr3_ios_packs.py pick --need`) |

The iOS executable is in the repo only as i06-alpha,
`../game/ios/RealRacing3-i06-alpha.gz` (Tom, 2026-11-10; `--restore` gives
i00 from it). Builds made from it are not committed.

**Server side (not in `ios/`):** since CC v5.66 (`tools/rr3_cc_server.py`)
iPhones were not offered our asset update (data files, music, logo, our OMP
groups file). Since 2026-11-28 the box offers i15 and later the iOS set
(`--asset-update-ios assets-ios --asset-update-ios-build 15`,
[../docs/ios-asset-set.md](../docs/ios-asset-set.md)); i13 and i14 can't
load it (no `asset-path`). i15 gets Android's OMP groups (CC v6.73
`--omp-groups-ios-build 15`, live) and car contact (`--omp-contact-ios-build
15`, since 2026-11-29). Older iPhones still get an EA group in `PRR_` weeks
(`ios_cars` / `ios_leagues`, [../docs/multiplayer.md](../docs/multiplayer.md));
CC v6.81 (on `main`, not on the box yet) drops that. EA's game packs are
downloaded as before.
