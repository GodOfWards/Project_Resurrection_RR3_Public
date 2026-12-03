# PC port: pinned third-party dependencies

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1223. Every step and hash: [details/pc-dependencies-details.md](details/pc-dependencies-details.md).

## What it is

The community Windows port builds against seven third-party projects that
it expects in `port/third_party/`. Upstream doesn't record which versions
they are, and nothing fetches them. Now:

- **`port/third_party.lock.json`** pins each one: source URL, exact
  commit or release, SHA-256, and licence.
- **`port/fetch_deps.cmd`** (which runs `port/fetch_deps.py`) downloads
  exactly those into `port/third_party/` and checks every hash. Any
  mismatch stops it with an error, and nothing half-made is left in place.
- **`port/build.cmd`** and **`port/package_dist.cmd`** no longer have hard-coded
  `D:\` paths. They work from wherever the port folder is.

The dependencies are still never committed (`port/.gitignore`).

## The pins (chosen 2026-11-30)

| Folder in `third_party/` | What | Pin | Licence |
|---|---|---|---|
| `dynarmic/` | ARM64 → x86-64 JIT (azahar-emu fork) + 10 submodules | commit `a466015` (2026-09-26) | 0BSD; submodules MIT, BSL-1.0, BSD-3-Clause |
| `boost/` | Boost headers (azahar-emu/ext-boost) | commit `6a85c31`, Boost 1.90.0 | BSL-1.0 |
| `zlib/` | zlib source | release 1.4 (2026-11-04) | Zlib |
| `SDL2/` | SDL2 VC prebuilt (`lib/x64/SDL2.dll`) | release 2.32.10 | Zlib |
| `angle/angle-x64/` | ANGLE prebuilt DLLs (mmozeiko/build-angle) + `d3dcompiler_47.dll` | build `2026-11-22` (ANGLE `b7a90a6`) | BSD-3-Clause; `d3dcompiler_47.dll` is Microsoft's |
| `single_header/` | `rg_etc1.{h,cpp}` + `stb_image.h` | rg-etc1 `701f354`; stb `6b5799b` (stb_image v2.34) | Zlib; MIT or public domain |

**Assumption, untested:** the upstream author's real versions are
unknown. Each pin is the newest release or commit from before the port
started (2026-11-27). The exceptions are dynarmic and Boost, which are
simply their current `master`. Whether the port builds and runs with them is untested.

## How to use (Windows)

Needs Python 3.8+ (`py` or `python` on PATH) and Git for Windows.

```
cd <repo>\pc_port\port
fetch_deps.cmd            :: fetch + check (skips what is already current)
build.cmd rr3_pc          :: from any prompt; finds Visual Studio itself
fetch_deps.cmd verify     :: re-hash everything in third_party\
```

If `third_party\` already holds folders you put there by hand,
`fetch_deps.cmd` refuses to touch them. With `--replace` it moves them
aside (`<name>.old-<time>`) and fetches the pins.

## Status

- **Fetch script:** works on Linux. A full fetch in our session matched
  every pin. Its test is `pc_port/tools/tests/fetch_deps_test.py`, which
  runs offline and passes.
- **Not run on Windows yet:** `build.cmd`, `package_dist.cmd`,
  `fetch_deps.cmd`, and the build itself. Nothing can be compiled in our
  sessions (MSVC only). They stay untested until Tom builds the port.

## Open

- **Licences in builds we hand out:** the upstream release zip ships the
  SDL2, ANGLE and `d3dcompiler_47.dll` binaries without any licence texts.
  Any build we hand out should add them (SDL2 `LICENSE.txt`, ANGLE
  `LICENSE`, the GPL-3.0 text, and the source offer).
  `package_dist.cmd` doesn't do that yet.
- **`d3dcompiler_47.dll`:** it comes inside the ANGLE zip and is Microsoft's
  redistributable from the Windows SDK. It isn't open source. Its terms
  have not been checked line by line.
