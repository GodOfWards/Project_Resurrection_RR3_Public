# The community Windows port: source review (research, 2026-11-29)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1223 (umbrella #1063; our recompile #1065 is paused until this is
decided). Project reviewed:
[PythonnXD/Real-Racing-3-PC-Port](https://github.com/PythonnXD/Real-Racing-3-PC-Port),
commit `0f81374` (2026-11-29), port version 1.2.0 (`config.h`
`kPortVersion`). **Read-only review:** the source was cloned and read.
Nothing from it was built, run or downloaded (no release zip, no
dependencies). Our side was checked against the develified lib (md5
`0e8cc145…`) and `tools/rr3_cc_server.py` v6.77. Untested in game by us.

File references are to `port/src/` of that commit unless a path is given.

## 1. Answer

- **It is real code, not a shell.** About 20,400 lines of C++ that do what
  the README says: an ELF loader, Dynarmic (ARM64 → x86-64 JIT), about 325
  bionic libc functions, a fake JVM with ~40 Java classes, a GLES bridge
  over ANGLE (Direct3D 11), OpenSL ES → SDL2 audio, SDL2 input and a Win32
  launcher. It is route C of [pc-port.md](pc-port.md) on **x86**, which our
  earlier note wrongly said needs an ARM PC.
- **Whether it runs 14.0.1 well is believable from the code** (the details
  are too specific to be invented: RR3 addresses, GUI tiers, texture
  formats), but **unproven by us**. Step 3 of #1223 is the test.
- **A PRR-patched lib should load** (§4.1). **Online with PRR fails
  because of our server**, not the port: CC enforces key attestation, and
  attestation lives in our dex, which never runs on PC (§4.3).
- **Safety:** no registry, admin, AV or telemetry code. Two real
  concerns: the online mode **turns off TLS certificate checks for every
  host**, and the built-in updater installs whatever zip is on the
  author's GitHub release, with no hash or signature check (§3).
- **Recommendation (§8):** don't resume the recompile. Fork into
  `pc_port/` (GPL-3.0 kept), pin the dependencies, and decide the CC
  policy for PC clients. Talk to the author first (Tom's call).

## 2. Inventory

### 2.1 Code

| File (`port/src/`) | Lines | What |
|---|---|---|
| `bionic_libc.cpp/.h` | 3,115 | bionic libc/libm/pthread/socket shims (`BionicRuntime`), 325 `fn("…")` entries |
| `configurator.cpp/.h` | 2,554 | Win32/GDI+ launcher: settings, APK extract, saves, updates |
| `gles_bridge.cpp/.h` | 1,848 | EGL/GLES over ANGLE, ~217 `gl*` entries, CPU decoders for ATC, PVRTC, DXT |
| `java_firemint.cpp/.h` | 1,650 | `com/firemint/realracing/*` classes, DirectWrite fonts, GL-thread callback queue |
| `jni_env.cpp/.h` | 1,637 | fake `JavaVM`/`JNIEnv` (function table indices 4–235), objects, strings, arrays |
| `dist_tools.cpp/.h` | 1,423 | APK unzip, lib checks, `.depot` profile, save import/export |
| `main.cpp` | 1,135 | start-up, in-memory lib patches, main loop |
| `java_offline_stubs.cpp/.h` | 924 | Cloudcell/Nimble/Glu classes, **HttpRequest over WinHTTP** |
| `updater.cpp/.h` | 897 | GitHub release check, download, self-replace |
| `cpu_dynarmic.cpp/.h` | 668 | Dynarmic set-up, SVC trampolines, guest threads/stacks/TLS |
| `elf_loader.cpp/.h` | 549 | ELF64 loader, relocations, symbol resolution |
| `input_pc.cpp/.h` | 556 | keyboard → virtual gamepad, SDL game controllers |
| `config.cpp/.h` | 541 | `rr3_pc.ini` |
| `audio_opensl.cpp/.h` | 396 | OpenSL ES engine + buffer queue → SDL2 (WASAPI) |
| `vfs.cpp/.h` | 292 | Android paths → data folder (read-only) + `userdata/` (writes) |
| **Total `src/`** | **~18,180** | |

- **`port/tests/`** (1,809 lines): `test_smoke` (no checks),
  `test_elf_cpu` (17 checks), `test_bionic_vfs` (74), `test_gles_jni` (87),
  `test_input_resize` (124, also the updater's URL and JSON parsing). Plain
  executables with a `CHECK` macro; several need the game files. No CI.
- **`port/assets/`:** icon, `.rc`, application manifest (DPI awareness
  only; no `requireAdministrator`), README banner.
- **Build files:** `CMakeLists.txt`, `build.cmd` and `package_dist.cmd`
  (both hard-code `D:\Visual Studio\…` and `d:\Real Racing 3\port`),
  `rr3_pc.ini`, `README_DIST.txt`.
- **History:** 20 commits, 2026-11-27 to 2026-11-29; the code arrived in
  bulk uploads, so the history doesn't show how it was developed.

### 2.2 Third-party dependencies

**Not in the repo and not fetched by anything in it.** `port/third_party/`
is in `.gitignore`; `CMakeLists.txt` just expects these folders. The
README names the sources:

| Dependency | Source (README) | Version / hash pinned? |
|---|---|---|
| dynarmic | azahar-emu/dynarmic (fork of merryhime/dynarmic), A64 frontend, bundled externals | no |
| boost headers | azahar-emu/ext-boost | no |
| zlib | madler/zlib | no |
| SDL2 | libsdl-org/SDL, VC x64 **prebuilt** DLL | no |
| ANGLE | google/angle, **prebuilt** Win64 DLLs from mmozeiko/build-angle (+ `d3dcompiler_47.dll`) | no |
| rg_etc1 | richgel999/rg-etc1 (`single_header/rg_etc1.{h,cpp}`) | no |
| stb_image | nothings/stb | no |

Nobody can rebuild a given release byte for byte, and the release zip's
DLLs (SDL2, ANGLE, d3dcompiler) are binaries from third parties whose
versions are not recorded anywhere.

**Pinned since 2026-11-30** (#1223): `port/third_party.lock.json` and
`port/fetch_deps.cmd` fetch and check fixed versions (stb_image goes in
`single_header/` with rg_etc1). See
[../docs/pc-dependencies.md](../docs/pc-dependencies.md). The upstream
author's own versions are still unknown.

## 3. Implemented vs stubbed

### 3.1 ELF loader (`elf_loader.cpp`)

- `ElfLoader::LoadModule` maps all `PT_LOAD` segments into one
  `VirtualAlloc` block, **read-write** (no execute or read-only split; the
  JIT doesn't need host execute rights). Section headers are required
  (`.dynsym`, `.rela.dyn`, `.rela.plt`).
- `ApplyRelocations` handles only `RELATIVE`, `ABS64`, `GLOB_DAT` and
  `JUMP_SLOT`; anything else `abort()`s. Enough for our lib (no TLS
  relocations: bionic TLS is reached through `TPIDR_EL0`).
- `ResolveSymbol`: host shims first, then exports of the loaded guest
  modules, weak → 0, and an unknown strong symbol becomes a stub that logs
  `[UNRESOLVED SYMBOL CALL] name` and **returns 0**. The start-up line
  prints the count (`unresolved=N`). A dead variable (`weak_match`, never
  set) is left in it.
- `RunInitArrays` runs `DT_INIT` and `.init_array` for each module.
- Loads `libc++_shared.so`, `libfmodex.so` and `libRealRacing3.so`
  (`main.cpp`); `libNimble.so`, ARCore, fuelmetrics and Anzu are answered
  by host stubs, not loaded.

### 3.2 Dynarmic (`cpu_dynarmic.cpp`)

- `CpuRuntime::CallGuestWithFloats` makes one `Dynarmic::A64::Jit` per
  host thread and nesting depth, code cache 128 MB (16 MB when nested).
- **Memory:** flat "fastmem" with `fastmem_pointer = 0` and 64 address
  bits: a guest address *is* the host address. No page table, no
  isolation; the shims simply cast guest pointers. Reads below `0x10000`
  log and halt (`CheckAddr`).
- **Atomics:** a shared `Dynarmic::ExclusiveMonitor` with
  `fastmem_exclusive_access`, so `ldxr`/`stxr` loops are handled properly.
- **TLS:** per thread a TLS block with `TPIDR_EL0`/`TPIDRRO_EL0` pointing
  at it, bionic slot 1 = self, slot 5 = random stack canary
  (`GetOrCreateThreadState`). `__emutls_get_address` is a host shim with a
  per-thread map (`bionic_libc.cpp`).
- **Host calls:** each shim is an `svc #id` trampoline dispatched in
  `DispatchSvc`; `svc #0xFFFF` is the return sentinel.
- `mprotect` is a no-op and there is no code-cache invalidation, so code
  that rewrites itself at run time would not work (RR3 doesn't seem to).
- `InterpreterFallback` is fatal (an instruction Dynarmic can't translate
  ends the game with `[CPU FATAL]`).

### 3.3 bionic shims (`bionic_libc.cpp`)

- 325 functions: files (through `LayeredVfs`), `stat`/`fstat` (Windows
  `_stat64` copied into the arm64 bionic `struct stat` layout,
  `FillBionicStat`), memory (`mmap` = `VirtualAlloc`, file mappings read
  into memory; `munmap` frees the whole block, so a partial `munmap` would
  be wrong), strings, time, printf family with its own AAPCS64 `va_list`
  reader, `strtold` to binary128, `dlopen`/`dlsym`/`dl_iterate_phdr`,
  logging (`__android_log_print`), `sysconf`, `getauxval`.
- **pthreads:** real host threads (`std::thread`) that each get their own
  guest stack, TLS and JIT; mutexes, condition variables, keys and
  semaphores map to `std::` primitives by guest address. `pthread_exit`
  just halts the JIT.
- **`setjmp`/`longjmp`:** saves x19–x30, sp and d8–d15 in the guest's
  `jmp_buf` (works within one JIT run).
- **`ptrace`** returns 0, `__cxa_atexit` does nothing.
- **Sockets:** a table of fake fds (512–1023) over Winsock2, **only in
  online mode**; offline every socket call fails (`net_fail`).
- `usleep` can be skipped for one address range of the menu loop
  (`SetSkipMenuUsleep`, the "menu FPS unlock").

### 3.4 C++ exceptions

No host-side handling. `libc++_shared.so` runs as guest code with its own
unwinder, which finds `.eh_frame_hdr` through the `dl_iterate_phdr` shim.
That works for a throw and catch inside guest code. A throw that has to
pass through a host frame (guest → shim → nested `CallGuest` → throw)
can't unwind; whether RR3 ever does that is unknown.

### 3.5 JNI (`jni_env.cpp`, `java_firemint.cpp`, `java_offline_stubs.cpp`)

The fake `JNIEnv` covers the full function table. `FindClass` of an
unknown class raises `NoClassDefFoundError`; an unknown method of a known
class logs `[JNI STUB CALL] … -> returning 0/null`. Nimble's
`EA::Nimble::findClass` auto-creates empty classes instead.

Against the Java surface in [pc-port.md](pc-port.md) §2:

| Java side | In the port | Where |
|---|---|---|
| `cloudcellapi/HttpRequest` (all HTTP) | **implemented**: WinHTTP on a worker thread, callbacks run on the GL thread; offline: every request gets `errorCallback(-1)` | `java_offline_stubs.cpp` `ExecuteWinHttpRequest`, `RegisterOfflineStubs` |
| `realracing/Font`, `GlyphVector` | **implemented** with DirectWrite | `java_firemint.cpp` (~line 900–1004) |
| `realracing/AudioStreamManager` | **stub** (focus calls only; no Java-side streaming) | `java_firemint.cpp` |
| `realracing/MoviePlayer` | **stub**: skips straight to `OnCompletionNative` (no videos) | `java_firemint.cpp` |
| `realracing/Input` | **stub**: no accelerometer or gyro | `java_firemint.cpp` |
| `realracing/ControllerManager` | `isControllerConnected` always true; real input comes from `input_pc.cpp` | `java_firemint.cpp`, `input_pc.cpp` |
| `realracing/CarLiveryBaker` | **implemented** (ETC1 packing with rg_etc1) | `java_firemint.cpp` |
| `realracing/Platform`, `MainActivity`, `TextField`, `TextureInfo`, `AppProxy` | implemented as far as RR3 needs; `Platform.openURL` and text input work | `java_firemint.cpp` |
| `cloudcellapi/AndroidAssetManagerService` | **empty class** | `java_offline_stubs.cpp` |
| `cloudcellapi/GetInfo` | **fixed fake device**: Samsung SM-S918B, Android 12, `GetDeviceMacAddress` = `00:00:00:00:00:00`, `GetDeviceUID` = `rr3pc-<32 hex>` (online, kept in `userdata/device_uid.txt`) or `rr3pc-offline-0001` | `java_offline_stubs.cpp` |
| `AndroidAccountManager`, `GooglePlayWorker`, `FacebookWorker` | **stubs**: never signed in | `java_offline_stubs.cpp` |
| `UserInterfaceManager` (WebView) | `WebBrowserOpenUrl` opens the system browser (online only); no in-game browser | `java_offline_stubs.cpp` |
| Nimble, push, notifications, Glu analytics/ads/support | no-op stubs (`kStubClasses`) | `java_offline_stubs.cpp` |

### 3.6 Graphics, audio, input, files

- **GLES:** ANGLE on Direct3D 11, but an **ES 2.0 context**
  (`EGL_CONTEXT_CLIENT_VERSION 2`) and `glGetString(GL_VERSION)` reports
  "OpenGL ES 2.0 (ANGLE D3D11)" (`gles_bridge.cpp`). So RR3 runs its ES 2
  path, not the `#version 300 es` one we noted in pc-port.md §2. ATC,
  PVRTC and ETC textures are decoded on the CPU; DXT is passed through.
- **In-memory lib patches** (`main.cpp`, only for a lib it recognises,
  §4.1): `0xdf981c` (gamepad cursor), `0x12ae40c` (live resize),
  `0x12ad664`/`0x12adbd4` (quality tier), plus the `usleep` range
  `0x12af0d0–0x12af130`. None overlaps a site in
  `tables/lib-patch-sites.csv` (`rr3_patch_sites.py find`: all free).
- **Audio:** `audio_opensl.cpp` fakes `slCreateEngine` and the Android
  simple buffer queue and mixes into one SDL2 device. FMOD Ex runs as the
  ARM `libfmodex.so` under the JIT, which is what pc-port.md hoped.
- **Input:** keyboard mapped to a virtual gamepad with steering ramp
  (`input_pc.cpp`), SDL game controllers, mouse clicks as touches (`main.cpp`).
- **Files:** the APK's three libs are copied to `work_bins/lib/arm64-v8a/`;
  the player's `com.ea.games.r3_row/files` folder is read in place and
  never written; everything the game writes goes to `userdata/` next to
  the exe (`vfs.h`: `/storage/rr3` → data, overlay `userdata`). Saves are
  in `userdata/doc/`; import makes a timestamped backup first.

## 4. Network and safety

### 4.1 Hosts and URLs

| Where | Host | When |
|---|---|---|
| `updater.cpp` `CheckForUpdates` | `api.github.com` (`/repos/PythonnXD/Real-Racing-3-PC-Port/releases/latest`) | launcher start, `auto_check_updates=true` by default |
| `updater.cpp` `DownloadFileWithProgress` | `github.com`, `*.github.com`, `*.githubusercontent.com` (`IsTrustedGithubUrl`) | when the player accepts an update, or always with `auto_install_updates=true` (off by default) |
| `java_offline_stubs.cpp` `ExecuteWinHttpRequest` | **whatever the lib asks for** (our `servers.example.org:62002` with a PRR lib) | online mode only |
| `bionic_libc.cpp` sockets, `getaddrinfo` | whatever the lib asks for | online mode only |
| `ShellExecuteW` (browser) | any `http(s)://` URL the game opens | online mode only (`Platform.openURL`, `WebBrowserOpenUrl`, `staticStartActivity`) |

No telemetry, analytics, crash upload or other host of the author's own.
Offline (the default), the only traffic is the GitHub update check.

### 4.2 Safety findings

- **No** registry writes, admin rights, service install, driver,
  antivirus/Defender changes, `LoadLibrary` of downloaded code, or process
  injection (searched for `Reg*`, `HKEY_`, `Defender`, `MpPreference`,
  `requireAdministrator`, `CreateProcess`, `WriteProcessMemory`).
- **Updater runs downloaded code.** It downloads the release zip, checks
  for path traversal and an `rr3_pc.exe` in it, writes
  `_apply_update.cmd`, and starts it with `cmd.exe` (`LaunchUpdateApplyHelper`)
  to copy the new files over the old ones and restart. **No hash or
  signature check**: the test file mentions a `checksums.txt` asset, but
  the code never reads one. Whoever controls that GitHub account
  controls every installed copy that updates. TLS to GitHub is checked.
- **Online mode turns off certificate checks for every host**
  (`SECURITY_FLAG_IGNORE_UNKNOWN_CA | IGNORE_CERT_CN_INVALID |
  IGNORE_CERT_DATE_INVALID | IGNORE_CERT_WRONG_USAGE`). The comment says
  this copies Android's Cloudcell trust manager for our self-signed
  `servers.example.org:62002`. On a shared network it lets anyone
  in between read and change the player's sync traffic, player secret
  included.
- The launcher switches online mode on **by itself** when it detects a
  patched 14.0.1 lib (`configurator.cpp`, "Online mode enabled
  automatically for patched build"), while its own text says it is off by
  default.

### 4.3 What doesn't match the README

- "Online currently doesn't work" with PRR, but 1.2.0 ships an online mode
  (WinHTTP, sockets) and turns it on for patched libs. It reaches our
  server; our server refuses it (§5.3).
- "Tested perfectly on (Vanilla) v14.0.1": the exact hash it calls stock,
  SHA-256 `57edb631…`, is **not** our develified lib (`dd0f9db2…`); the
  develified lib is accepted as "patched-14.0.1" (§5.1).
- "Audio … match the original game": videos are skipped and the Java music
  stream is a stub; whether in-game music plays through FMOD is untested.
- The README calls itself "a native Windows x64 port"; it is an ARM
  translator (JIT), as its FAQ explains.

## 5. PRR compatibility

### 5.1 Does a PRR-patched lib load?

**Yes, as far as the code shows.** `IsCompatibleRr3_14_0_1So`
(`dist_tools.cpp`) accepts a lib that is either the exact SHA-256 above or
at least `0x1300000` bytes with five instruction words at the port's patch
sites (`0xdf981c`, `0x12ae40c`, `0x12ad664`, `0x12adbd4`, `0x12af0d0`). We
checked the develified lib: all five words match, so it passes, and none
of our patch sites or caves touch them. Our caves are all in the R+X
`PT_LOAD`, which the loader maps like the rest; no size or hash of the
whole file is required. An unrecognised lib still loads, just without the
port's own patches (and the launcher's status won't say "Ready").

Patch behaviour on PC:
- Lib-side PRR patches (build tag, player secret `rr3_prr_secret.py`,
  `rr3_cc_local.py` hosts and https, OMP, WTT, community, …) run, since
  they are ordinary ARM code.
- Patches that end in Java do what the port's stub does: links that use
  the WebView (`rr3_browser_links.py`, `rr3_prr_login.py`) open the system
  browser at most, `rr3://` links in the game browser can't work, and
  `Platform.RedirectToPlayStore` (`rr3_prr_tile.py`) returns nothing.

### 5.2 PRR features in the dex (never run on PC)

| Feature | Tool | On PC |
|---|---|---|
| APK signature label (`sig:` from `GetDeviceMacAddress`) | label smali (docs/apk-signature-label.md) | sends `00:00:00:00:00:00`: CC logs `apk unknown` |
| Key attestation, `X-PRR-Sig`, `X-PRR-Att` | `rr3_attest_dex.py`, `tools/attest-dex/` | none: no proof, no token |
| Game log | `rr3_log_dex.py`, `tools/log-dex/` | none (the port has its own console log) |
| In-game updater | `rr3_updater_dex.py`, `tools/updater-dex/` | none (the port's updater is for the port only) |
| 5G/LTE_CA count as 4G | `rr3_mobile_net_dex.py` | n/a (`getNetworkConnectivity` = Wi-Fi) |
| Network security config (http allowed, our CA) | `rr3_cleartext.py` (manifest/res) | n/a: the port allows http and trusts any certificate |

The **player secret is lib-side**, so it works: `prr_secret.dat` is made
in `userdata/doc/` and sent as `rrsecret:`.

### 5.3 Why online fails today

From the code (not seen in a CC log yet):
1. **Build gate:** passes if the lib's build tag is in the allowlist: the
   port forwards the lib's User-Agent (`HttpRequest.init`), which carries
   `[PRR bNN-channel]`.
2. **Attestation:** with `--attest-enforce` on devel's box, a sync from a
   player without a passing proof in the last 24 h gets 403 (`att none
   denied`). The PC never attests. **This is the blocker.**
3. **No Android id:** `GetDeviceUID` is `rr3pc-<32 hex>`, not 16 hex, so
   `rr3_cc_blob.header()` finds no Android id and `player_key()` is likely
   `unknown` (unless a Synergy id is sent). Every PC player would then
   share one key, or none. To confirm from the CC log (`ids …`).
4. **Asset downloads** that go through the asset gate need `X-PRR-Att` and
   fail too; with the full data folder on disk that may not matter.

### 5.4 What a PC client must do natively

- **A stable 16-hex device id** per install (what Android's id is to CC).
  The port's `GetDeviceUID` must return that shape.
- **The player secret:** already done by our lib patch.
- **The build label:** our lib's tag says `PRR bNN-…`, an Android build.
  A PC build should carry its own label (e.g. a `PRR pNN-…` form, to be
  decided) so CC can tell it apart, as `IOS_BUILD_RE` does for iPhones.
- **`X-PRR-Sig`/`X-PRR-Att`:** no equivalent exists. A PC has no
  Google-rooted attestation, and a signing-key digest proves nothing on
  PC. So CC needs a **PC policy**, like `--attest-ios-exempt`: a PC label
  + device id + player secret, ideally limited to a member allowlist, or
  a TPM-bound machine key (the open question in #1223/#1063). Memory
  editing is easy on a PC, so the TT/OMP cheat holds matter here.
- **`cc-local` hosts and https:** lib-side, already work. The port should
  trust only our CA for `servers.example.org`, not every certificate.

## 6. GPL-3.0, in practice (not legal advice)

- **Contributing upstream:** our contributions become GPL-3.0 there.
  Nothing else changes for us.
- **Forking into `pc_port/`:** allowed. The fork stays GPL-3.0: keep the
  licence and copyright notices, mark our changes. Our own *new* files in
  that fork that link into the exe are GPL-3.0 too. Our Python patch tools
  and the rest of the repo are separate programs and are not affected.
- **Handing out builds:** whoever gets a binary must get (or be offered)
  the complete corresponding source **of that build**, including our
  changes and the build scripts, under GPL-3.0. A private repo is fine
  while nothing is handed out; once players get a build, its source must
  go with it (a source zip next to the download on devel's site is
  enough).
- **The game's files** (lib, APK, data) are EA's and are not covered;
  the port loads them at run time, as it does now. We would still hand out
  no EA binaries with it.
- **Dependencies** (checked when pinning, 2026-11-30): Dynarmic (0BSD,
  its externals MIT, BSL-1.0 and BSD-3-Clause), SDL2 and zlib (Zlib),
  ANGLE (BSD-3-Clause), Boost (BSL-1.0), rg_etc1 (Zlib, not public
  domain), stb_image (MIT or public domain): all compatible with GPL-3.0.
  `d3dcompiler_47.dll` is Microsoft's redistributable from the Windows
  SDK, not open source; it ships beside the exe, not linked into it.
  Details: [../docs/pc-dependencies.md](../docs/pc-dependencies.md).

## 7. Quality

- **Real implementations, not stubs pretending:** the loader, JIT set-up,
  libc, HttpRequest, fonts, audio queue and texture decoders do real work.
  The stubs (Google, Facebook, ads, sensors, video) are labelled as stubs
  and return "not available", which RR3 handles on Android too.
- **AI-written signs:** very long files, over-commented code with
  exclamation marks, a dead variable (`weak_match`), `test_smoke` with no
  checks, hard-coded developer paths in the build scripts, and a
  "checksums.txt" in a test that the updater never uses. None of these
  means it doesn't work.
- **Error handling:** mostly "log and return 0": unresolved symbols, unknown
  JNI methods and bad memory reads continue quietly unless verbose logging
  is on, so a failure may show up as odd behaviour later rather than a
  crash. `InterpreterFallback` and unknown relocations abort.
- **"Runs 14.0.1":** believable. The code is full of RR3-specific details
  that only come from running it (GUI tier selection at `0x10f8cf8`,
  asset download service at `0xbec830`, a StatusIconBar crash on
  2048×1536 packs, the menu `usleep`). Dynarmic is mature (Switch/3DS
  emulators). Speed on ordinary PCs is unknown.

## 8. Recommendation

**Fork it as a separate repo; don't resume the recompile (#1065) for now.**

**Done (2026-11-30, Tom):** the fork is
[GodOfWards/PRR-PythonnXD-PC-Port](https://github.com/GodOfWards/PRR-PythonnXD-PC-Port).
It is a separate repo, not a copy inside `pc_port/` (this note first said
"fork into `pc_port/`"), because:
- **GPL-3.0:** every build we hand out needs its full source. This repo is
  private and holds EA binaries, so it can't be that source; the fork can
  be made public when the first build goes out.
- **Upstream:** a real fork merges the author's fixes with `git merge`; a
  copy would be re-copied by hand.
- ~~`pc_port/` keeps the notes, PC build rows and decisions; the C++ lives
  in the fork.~~ **Changed (Tom, 2026-11-30):** the work is done in this
  private repo, in `pc_port/`, and Tom pushes to the fork by hand when
  needed. Sessions never push to the fork. Never copy EA files (lib, APK,
  data) to the fork.

- The port already does what our route D would take a year to reach
  (a working platform layer), and route D's platform half is exactly this.
- Contributing upstream only is weaker for us: the online part needs our
  CC policy and PRR-specific choices (device id, label, our CA only, no
  open updater), which the author may not want, and we can't control
  what their updater pushes to our players.
- The fork's first changes (none made yet; each needs Tom's go-ahead): pin every dependency (commit + SHA-256), fix the
  certificate check and the device id, a PC build label, no self-updater
  (or one that checks our hashes), builds signed and hashed in
  `tables/builds.csv` like APKs, and source published with each build.
- **Before any of that:** step 3 (does it run on Tom's PC), and Tom's call
  on contacting the author. Working with the author on a shared upstream
  and keeping only PRR changes in our fork is the best outcome if he
  agrees.
- Keep #1065 paused, not closed: if the JIT is too slow on low-end PCs,
  static recompilation is the fallback.

## 9. Run test on Tom's Windows PC (#1223 step 3)

### 9.1 Getting the exe

**A. Build from source (preferred: you see exactly what runs).**
1. Visual Studio 2022 with "Desktop development with C++" (MSVC x64,
   CMake, Ninja).
2. `git clone https://github.com/GodOfWards/PRR-PythonnXD-PC-Port` (our
   fork; same code as upstream until we change it) and check out
   `0f81374` (the commit reviewed here) or note the one you use.
3. Since 2026-11-30: run `port\fetch_deps.cmd` (Python 3 and git
   needed). It fetches the pinned versions and checks their hashes
   ([../docs/pc-dependencies.md](../docs/pc-dependencies.md)); then
   `port\build.cmd rr3_pc` (no more `D:\` paths) replaces step 4. Before
   that, the manual way was: put the dependencies in `port/third_party/`
   yourself (§2.2), and write down each one's version/commit and the
   SHA-256 of every DLL:
   `dynarmic/` (azahar-emu fork, with externals), `boost/`, `zlib/`,
   `SDL2/` (VC x64 dev zip from the SDL2 releases page, 2.x),
   `angle/angle-x64/` (`bin/libEGL.dll`, `bin/libGLESv2.dll`,
   `bin/d3dcompiler_47.dll`, `include/`, `lib/*.dll.lib`, from
   mmozeiko/build-angle), `single_header/rg_etc1.h/.cpp`.
4. `build.cmd` has `D:\Visual Studio` and `d:\Real Racing 3\port`
   hard-coded. Instead, from an "x64 Native Tools Command Prompt":
   `cmake -S port -B port\build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo`
   then `cmake --build port\build --target rr3_pc`.
5. Copy `rr3_pc.exe` and the four DLLs into a fresh folder such as
   `C:\Games\RR3PC-test\`.

**B. Release zip (quicker, trust the author).**
1. Download `RealRacing3-PC-Port.zip` from the v1.2.0 release page.
2. `certutil -hashfile RealRacing3-PC-Port.zip SHA256`, and compare with
   the digest GitHub shows for the asset (if shown). Record it in #1223.
3. List it before extracting: it should hold only `rr3_pc.exe`,
   `SDL2.dll`, `libEGL.dll`, `libGLESv2.dll`, `d3dcompiler_47.dll`,
   `README.txt`, `rr3_pc.ini` (`package_dist.cmd`). Anything else: stop.
4. Hash every file (`certutil -hashfile <f> SHA256`) and upload the exe's
   hash to VirusTotal (hash search only, no upload needed).

Either way, **before the first start** edit `rr3_pc.ini`:
`auto_check_updates=false`, `auto_install_updates=false`,
`online_mode=false`, `verbose_logs=true`.

### 9.2 Test 1: develified APK, offline

1. Use a **copy** of the data folder (`com.ea.games.r3_row` with
   `files\.depot`) and a **copy** of a save. Never your phone's only save.
2. Start `rr3_pc.exe`, **Files & saves**: pick `develified.apk` → Extract;
   pick the data folder. Expect "Detected compatible patched RR3 v14.0.1
   build" and "Ready to launch".
3. Check **Online mode is still off** (the launcher may switch it on for a
   patched lib); turn it off and save.
4. Play. Watch: start-up time, intro (videos are skipped), menu, FPS in
   menus and in a race, a full race with keyboard and with a gamepad,
   sound and music, text, a car livery screen, quit and restart (save
   kept?).
5. Note from the console: the `[RR3] Loaded libRealRacing3.so … build=…,
   unresolved=N` line, the `[RR3] Depot profile:` line, any `[CPU FATAL]`,
   `[UNRESOLVED SYMBOL CALL]`, `[JNI STUB CALL]`, `[JNI WARN]`.

### 9.3 Test 2: a PRR-patched lib, offline

1. Extract our latest test APK (or put its `libRealRacing3.so` into
   `work_bins\lib\arm64-v8a\`). Note its md5 and the `rr3_build.py
   patches` list from `tables/builds.csv`.
2. Same checks as 9.2. Also: the build tag in Settings, the community
   menu, whether `userdata\doc\prr_secret.dat` is created.

### 9.4 Optional test 3: online (only with Tom's OK, and the CC log)

Online mode sends the player secret over a connection whose certificate
isn't checked; use a test member, not your main one. Turn online mode on,
start, open the community menu once, quit. Ask devel for the CC log lines
of that minute: we expect `att none denied` and want the `ids …` and
`build …` parts (§5.3).

### 9.5 Logs to collect

- The whole console output (verbose), saved to a file
  (`rr3_pc.exe --play > rr3pc.log 2>&1` from a command prompt).
- `rr3_pc.ini`, the exe/DLL hashes, the lib md5s, the commit or release
  used, CPU, GPU, Windows version, RAM.
- Screenshots of anything wrong. Delete `userdata\device_uid.txt` and
  `prr_secret.dat` contents from anything shared (private).

## 10. Untested assumptions

- The port runs 14.0.1 develified on Tom's PC at a playable speed.
- Our patched lib behaves on PC as on a phone (§5.1 is read from the code).
- `player_key()` is `unknown` for a PC sync (§5.3 point 3).
- The release zip was built from this source.
- The dependency licences in §6 (from memory).
