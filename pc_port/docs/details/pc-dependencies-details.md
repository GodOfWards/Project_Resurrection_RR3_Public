# PC port dependencies: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-dependencies.md](../pc-dependencies.md). Issue #1223.

## 1. What the build expects

From `port/CMakeLists.txt` (unchanged) and the `#include`s in `port/src/`:

| Path under `port/third_party/` | Used as |
|---|---|
| `boost/` | `BOOST_ROOT` / `Boost_INCLUDE_DIR` (headers only, for Dynarmic) |
| `dynarmic/` | `add_subdirectory`, A64 frontend, `DYNARMIC_USE_BUNDLED_EXTERNALS ON` (its `externals/` submodules) |
| `zlib/` | `add_subdirectory`, target `zlibstatic`; options `ZLIB_BUILD_SHARED/STATIC/TESTING/EXAMPLES` (zlib ≥ 1.3.1.2 CMake) |
| `SDL2/` | `include/`, `lib/x64/SDL2.lib`, `lib/x64/SDL2.dll` |
| `angle/angle-x64/` | `include/`, `lib/libEGL.dll.lib`, `lib/libGLESv2.dll.lib`, `bin/libEGL.dll`, `bin/libGLESv2.dll`, `bin/d3dcompiler_47.dll` |
| `single_header/` | `rg_etc1.cpp` (compiled), `rg_etc1.h`, `stb_image.h` (`java_firemint.cpp` defines `STB_IMAGE_IMPLEMENTATION`) |

The review's §2.2 lists `stb_image` separately. The port expects it in
`single_header/`, next to `rg_etc1`, but the fork README's build list
leaves it out.

## 2. The pins

All of them were looked up on 2026-11-30 with `git ls-remote` and release
downloads. A version is marked "assumed" where the upstream author's
choice isn't known.

### dynarmic (git)
- URL: `https://github.com/azahar-emu/dynarmic.git`, commit
  `a46601580d5512d324104f985b5f0209dc980ddc` (master, 2026-09-26,
  "Delete redundant add_library alias"). Assumed: master at the time.
- Submodules (recursive, pinned by that commit):

| Path | Commit | Licence |
|---|---|---|
| `externals/biscuit` | `8bd0f7538b9e` (v0.16.0-4) | MIT |
| `externals/catch` | `76f70b1403db` (v3.8.0-1) | BSL-1.0 |
| `externals/fmt` | `7b273fbb541c` (11.1.4-12) | MIT |
| `externals/mcl` | `5fc4beaf3310` (0.1.14) | MIT |
| `externals/oaknut` | `94c726ce0338` (2.0.2-5) | MIT |
| `externals/robin-map` | `054ec5ad6744` (v1.3.0-6) | MIT |
| `externals/xbyak` | `8c0098b69f95` (v3.71-1656) | BSD-3-Clause (`COPYRIGHT`) |
| `externals/zycore` | `0b2432ced088` (v1.5.2) | MIT |
| `externals/zydis` | `bffbb610cfea` (v4.0.0-64) | MIT |
| `externals/zydis/dependencies/zycore` | `38d4f0285e61` (v1.5.0-4) | MIT |

- Dynarmic itself: 0BSD (`LICENSE.txt`, merryhime 2017).
- **A32 frontend (checked 2026-12-03, for upstream `cc69c45`):** the
  port now sets `DYNARMIC_FRONTENDS "A32;A64"`. At this commit the top
  `CMakeLists.txt` defaults to `"A32;A64"` itself, and
  `src/dynarmic/CMakeLists.txt` adds `frontend/A32/*` under
  `if ("A32" IN_LIST DYNARMIC_FRONTENDS)`. The A32 interface upstream
  uses is there (`interface/A32/a32.h`, `config.h`, `coprocessor.h`,
  `arch_version.h`: `Jit`, `Regs()`, `ExtRegs()`, `Cpsr()`, `Fpscr()`,
  the `UserConfig` fields it sets, `Coprocessor`, `Exception`). Read,
  not built (MSVC only). The pin stays.
- Tree digest: `ce4189ee6c2e1a0af72f5c5059803ef5bc62e48499485968aa0d32022c39b586`
  (2184 files). It came out the same from a full clone and from the
  script's shallow fetch.

### boost (git)
- URL: `https://github.com/azahar-emu/ext-boost.git`, commit
  `6a85c3100499e886e11c87a5c2109eedacea0a61` (master, 2026-03-27,
  "Workaround for LLVM 22 issues"). `BOOST_VERSION 109000` = 1.90.0. No
  submodules. Licence: BSL-1.0 (`LICENSE_1_0.txt`).
- Tree digest: `e47d90172cdfeac4ceb18d87b7441c1d0c5cc7e0ff6a855ae1cf7e999903cf09`
  (3686 files).

### zlib (archive)
- `https://github.com/madler/zlib/releases/download/v1.4/zlib-1.4.tar.gz`,
  SHA-256 `02dd159783677a749c04adbdd02b55b8a2bcc7e054f51b76b549199a916ad584`.
  Unpacked without its top folder `zlib-1.4/`.
- Why 1.4 (2026-11-04): it was the newest release when the port started.
  1.3.2 (`bb329a0a…9d16`) also has the four `ZLIB_BUILD_*` options and the
  `zlibstatic` target, so it would do as a fallback. Licence: Zlib.

### SDL2 (archive)
- `https://github.com/libsdl-org/SDL/releases/download/release-2.32.10/SDL2-devel-2.32.10-VC.zip`,
  SHA-256 `af347939395a58b365846aaea27391e69f9ec9d4dd650d6ac40802159b418a6e`
  (SDL git `5d249570393f7a37e037abf22cd6012a4cc56a71`). Unpacked without
  `SDL2-2.32.10/`.
- Why 2.32.10: newest 2.x. Licence: Zlib (`LICENSE.txt`, in the zip).
- Files checked after unpacking:
  - `lib/x64/SDL2.dll` `b37740a72a7a9706216df9f0134894bb7a850b356fd149398c67d874cbcfacb4`
  - `lib/x64/SDL2.lib` `361cceac30f75ee01e1aeeff5ce31a66b38eca037d03305d1202dd5b1d9355f0`

### angle (archive)
- `https://github.com/mmozeiko/build-angle/releases/download/2026-11-22/angle-x64-2026-11-22.zip`,
  SHA-256 `012d0f3fa2970a57acca967809d2c1962893ff4034a54561bde50b36b3ce4c02`.
  It keeps its top folder, so it lands in `angle/angle-x64/`.
  `angle-x64/commit.txt` = ANGLE `b7a90a6cc08e52857a6addc2bc2e569b7b01e9df`.
- Why 2026-11-22: build-angle publishes a weekly build, and this was the
  newest one before the port started (the 2026-11-29 build is ANGLE
  `b81797b`). Assumed.
- The zip also holds `d3dcompiler_47.dll`. build-angle's `build.cmd`
  copies it from the Windows SDK into `bin/`, so no separate download is
  needed.
- Files checked:
  - `bin/libEGL.dll` `6696620c4b3e11191c01bed9e47dd8a9f0f98665540dae0e6af5338ff0e0bdda`
  - `bin/libGLESv2.dll` `0a408d350990821376cc34fefa1044790e4e6d1c4fc30d5b620dff3fd16069ad`
  - `bin/d3dcompiler_47.dll` `d28d341306db9067c779d2cfe5865c3840e3a863efa47a2e0b0d4a1b906f6158`
  - `lib/libEGL.dll.lib` `d7968cb62098ff3798aaf2044484a9e4c502a9cd39bcfd7558811e2c4eda6f01`
  - `lib/libGLESv2.dll.lib` `faa7e937e037d5aeb75fda28e0ecd14f8afcaac54e1e1c13417fe4600be1ae85`
- Licence: ANGLE BSD-3-Clause (checked: `LICENSE` at `b7a90a6`). The zip
  carries no licence file. `d3dcompiler_47.dll` is Microsoft's Windows SDK
  redistributable, not open source.

### single_header (files)
- `rg_etc1.h` and `rg_etc1.cpp`, from
  `https://raw.githubusercontent.com/richgel999/rg-etc1/701f354e19f69f2b7f79cc5c6fdde870467f01bb/`
  (the repo's only branch tip, 2013-05-16):
  - `.h` `7a16b89b9fcd1b2be74e770d18493db43bf47c590bbddad379aba4757bda0585`
  - `.cpp` `9a6a117d18b9b590434e125f12438b997464a04ab6b3668a9001a8bfaf8bb2b0`
  - Licence: **Zlib** (text at the end of `rg_etc1.h`). The review guessed
    public domain/MIT.
- `stb_image.h` from
  `https://raw.githubusercontent.com/nothings/stb/6b5799bae8a1fe3792691ef4b72ae26434c3e799/stb_image.h`
  (master 2026-11-19, stb_image v2.34):
  `dfc2aadda6295f67f677587773f25e5bf8c8ad427ed0db7c518525c91e72e020`.
  Licence: MIT or public domain (Unlicense), the user's choice.

## 3. How `fetch_deps.py` (v1) works

- **Lock file:** `port/third_party.lock.json`, schema 1. One entry per
  folder. Its kind is `archive`, `git` or `files`.
- **archive:**
  1. Download into `third_party/.downloads/` and check the file's SHA-256.
     A mismatch renames the file to `*.bad` and stops.
  2. Unpack into `<dest>.partial`. It refuses absolute paths, `..`,
     symlinks and special files, and any entry outside the `strip` folder.
  3. Check the listed `files` hashes.
  4. Rename `<dest>.partial` to `<dest>`.
- **git:**
  1. `git init` in `<dest>.partial`.
  2. `fetch --depth 1 origin <commit>`, then `checkout FETCH_HEAD`.
  3. Check that `rev-parse HEAD` is the commit.
  4. With `submodules`: `submodule update --init --recursive --depth 1`.
  5. Check the tree digest, then rename.
  - Every git call runs with `-c core.autocrlf=false -c core.eol=lf`, so a
    Windows checkout has the same bytes as a Linux one. Catch2's
    `.gitattributes` would otherwise give CRLF on Windows.
- **files:** each file is downloaded and checked like an archive, then
  copied into the folder.
- **Tree digest:**
  - Covers every file under the folder except anything named `.git`.
  - Paths use `/` and are sorted. Each file contributes the line
    `"<path>\0<sha256 hex>\n"`, and the digest is the SHA-256 of all the
    lines.
  - A symlink counts as a file holding its target text. zydis has one,
    `subprojects -> dependencies/`, which Git for Windows checks out as a
    plain file with that text when symlinks are off. The digest is the
    same either way.
  - `fetch_deps.py digest DIR` prints it.
- **Stamps:**
  - After a pin is verified, the script writes
    `third_party/.prr-pins/<name>.json`. It holds the SHA-256 of the pin's
    JSON entry, so a changed pin is fetched again.
  - On a rerun, a folder with a matching stamp is skipped ("current").
  - A folder without a matching stamp is refused. With `--replace` it is
    moved to `<dest>.old-YYYYmmdd-HHMMSS` first, never deleted.
- **Other commands and options:**
  - `verify` re-hashes what is there.
  - `list` prints the pins.
  - `--only NAME…` limits a run to some dependencies.
  - `--lock` and `--dir` point at another lock file or folder.
- **Errors:**
  - A download is retried 4 times (5, 10 and 20 s apart) before it fails.
  - If git is missing, the script stops with a clear message.
  - Every failure exits with code 1.
- **Paths:** the longest path under `third_party/` is 104 characters
  (in Catch2's tests). Keep the checkout path short enough that it stays
  under Windows' 260-character limit.

### Changing a pin

1. Edit the entry: the URL, commit or version.
2. For an archive or file, put the new SHA-256 in the entry. For git, run
   `fetch_deps.py --only NAME`. It fails with `got <digest>`; check that
   commit by hand (diff or review), then write the digest in.
3. Update the tables here and in the summary.
4. Run the fetch again and then `verify`.

## 4. `build.cmd` and `package_dist.cmd`

Both changes are marked `PRR:` at the top of the file.

- **`build.cmd`:**
  - The port folder is `%~dp0`, and the build folder is `%~dp0build`.
  - It stops if `third_party\dynarmic\CMakeLists.txt` or
    `third_party\angle\angle-x64\bin\libEGL.dll` is missing.
  - Visual Studio, in this order:
    1. the one an x64 Native Tools prompt has already loaded
       (`VSCMD_ARG_TGT_ARCH=x64` and `VSINSTALLDIR`); vcvars is not run
       again;
    2. `PRR_VS_DIR`;
    3. `vswhere -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64`.
    - Then it runs `vcvars64.bat` (except in case 1).
  - CMake and Ninja are VS's bundled ones if present, else `cmake` and
    `ninja` from PATH.
  - The configure and build commands are as upstream.
  - It has no labels or `goto`. cmd can lose labels in LF-only `.cmd`
    files, and the repo stores these files with LF line endings.
- **`package_dist.cmd`:**
  - `BUILD_DIR` = `<port>\build`.
  - `DIST_ROOT` = `<port>\..\dist`, the same place as before relative to
    `port\`.
  - `README_DIST.txt` is read from the port folder.

## 5. Tests

- **`pc_port/tools/tests/fetch_deps_test.py`:**
  - Runs offline, with `file://` URLs and a local git repo with a
    submodule.
  - Covers fresh fetch and skip, `verify`, tampering, a wrong archive,
    file or tree hash, a wrong commit, a hand-made folder with and without
    `--replace`, `..` and symlink archives, and the digest rules.
  - Passes: 18/18, 2026-11-30.
- **Full fetch against the real URLs:** run in our Linux session on
  2026-11-30. All 6 pins matched, and a rerun skipped all of them.
- **Not tested:**
  - anything on Windows: the `.cmd` files, Git for Windows checkouts and
    the digest there;
  - building the port with these versions.
