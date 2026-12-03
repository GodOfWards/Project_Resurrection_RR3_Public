# PC port: what is possible and what isn't (research, 2026-11-24)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1063. Question (Tom, 2026-11-24): how plausible is a PC port, with no limit on
time or people? Static reading only: the develified lib's ELF headers,
strings, unwind table and a full `.text` disassembly count (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), and the iOS i09-alpha executable's
linked frameworks. Web sources for §6 were found by a research agent and
not all opened by us. Nothing was patched or built. No earlier session or
issue covered this.

## 1. Answer

| Route | Runs on | Possible? | Cost |
|---|---|---|---|
| A. Android emulator (BlueStacks, LDPlayer, Android Studio) | any PC | yes, game side already works | a server decision + a guide |
| B. iOS build on Apple Silicon Macs (PlayCover) | M-series Macs | probably | one test, iOS team |
| C. Loader port: run the Android lib under our own shims | any PC with a JIT such as Dynarmic (natively on ARM PCs) | yes: a community port exists (route E) | months, 1–2 strong reversers |
| D. Native x86 build by static recompilation | any PC | possible, no ready tool | a year or more, a team (§6) |
| E. The community Windows port (loader + Dynarmic JIT, 2026-11-27) | Windows x64 | runs offline per its author; our review in [pc-community-port.md](pc-community-port.md) | a fork + a CC policy for PC (§8) |

A native x86 build (D) needs a static recompiler: arm64 machine code
translated ahead of time into x86-64. No public tool does this for an
Android game today, but 2026 Switch projects do arm64 → x86-64 for whole
games, and RR3's lib turns out to be a good candidate (§6). It is the
biggest route by far: the recompiler **plus** all of route C's platform
work.

## 2. What the lib depends on

`libRealRacing3.so` is ELF64 aarch64, stripped, 33,110,472 bytes. Its
`NEEDED` libraries are:

| Library | What for | On PC |
|---|---|---|
| `libGLESv2.so`, `libEGL.so` | renderer: 142 `gl*` and 3 `egl*` imports; shaders are `#version 300 es` (`MT_GL_ES_3`). No Vulkan string. | GLES 3.0: ANGLE or desktop GL 4.3+ maps it |
| `libfmodex.so` | audio (52 FMOD imports; FMOD Ex, end of life) | load the ARM Android `libfmodex.so` under the same shim (FMOD Ex is no longer sold, so no other build) |
| `libNimble.so` | EA Nimble SDK (also `EA::Nimble::getEnv`/`findClass`, i.e. JNI) | shim |
| `libarcore_sdk_c.so`, `libarcore_sdk_jni.so` | AR mode (19 `Ar*` imports) | stub |
| `libfuelmetrics.so` | telemetry | stub |
| `libc.so`, `libm.so`, `libdl.so`, `libc++_shared.so`, `libz.so`, `liblog.so`, `libandroid.so` | bionic libc, C++ runtime, logging | a bionic-to-host shim (as the Vita and Linux "so-loader" ports do) |

Also imported: Anzu (in-game ad textures, `Anzu_*`) and `Echo*` (stub
both), and `OpenSLResume`/`OpenSLSuspend`.

**The Java side is large.** The lib exports 124 `Java_*` functions (44 in
`com.firemint.realracing`, 33 in `cloudcellapi`, 13 in Nimble, the rest
Glu ads and consent) and has about 280 JNI method signature strings for
calls back into Java. Important parts of the game run in Java, not in the
lib:

- `cloudcellapi/HttpRequest`: **all HTTP** (CC sync, downloads)
- `realracing/Font`, `GlyphVector`: **text rendering** with Android fonts
- `realracing/AudioStreamManager`: music streaming
- `realracing/MoviePlayer`: videos
- `realracing/Input`, `ControllerManager`: touch and gamepads
- `realracing/CarLiveryBaker`, `Platform`, `cloudcellapi/AndroidAssetManagerService`,
  `AndroidAccountManager`, `UserInterfaceManager`, `GetInfo`

A loader port (C) has to rewrite each of these natively behind a fake JNI.
That is most of its cost.

## 3. Route A: emulators

- **Game side:** the APK has only an arm64 lib, but current emulators
  carry ARM translation (libhoudini / libndk_translation) and GLES 3, so
  RR3 runs. Not tested by us.
- **Our side, the blocker:** CC enforces key attestation
  (`--attest-enforce`, docs/key-attestation.md).
  An emulator has no TEE, so its chain is not Google-rooted and every
  sync is refused (`att fail … denied`). Offline play is unaffected.
- **Options (Tom's decision):**
  1. Leave emulators offline only. Nothing to build.
  2. An emulator exemption like `--attest-ios-exempt`: by label or by
     member allowlist. Emulators make memory editing easy, so an open
     exemption weakens the anti-cheat. An allowlist per member keeps it
     narrow.
  3. Emulator players on online modes only under the existing cheat holds
     (TT t9, OMP speed check).

## 4. Route B: Apple Silicon Macs

The iOS executable (Mach-O arm64) links Metal, MetalKit, OpenGLES,
GLKit, GameController and ARKit. M-series Macs run arm64 iOS code
natively. PlayCover runs decrypted IPAs on them and maps keyboard and
gamepad to touch. We already have a decrypted, patched executable
(i09-alpha), and CC already lets iPhones in under `--attest-ios-exempt`. If the
Mac sends the same IDFV header and iNN label, no server change is
needed.

iOS coordinator's answers (2026-11-24):

- **Install:** testers put our patched executable into a decrypted 14.0.1
  IPA, then sign and sideload it themselves (AltStore, Sideloadly,
  TrollStore; `ios/docs/ios-patch.md`). On Macs, PlayCover takes the
  same IPA. Nobody has tried a Mac yet.
- **Player secret:** device-independent: 32 random bytes in
  `Documents/prr_secret.dat`. **IDFV:** iOS apps on Apple Silicon get one
  too. Whether PlayCover changes it is unknown.
- **Touch/gyro:** our patches add no check. Whether EA's start-up code
  needs the gyro or accelerometer has not been researched.
- **CC:** `is_iphone()` matches an IDFV in the sync header or a
  `PRR iNN-channel` label, so a Mac running our build gets the iPhone
  exemption. Its iNN label must be in `data/build-allowlist.txt` (read from
  the code, not tested). If iPhones ever have to attest (#248), Macs
  would too.
- **Related:** #401 (iOS asset path fix, PR #1031 merged, in no build
  yet), #544 (iOS LTS art), #299/#399 (the iOS port).

**Untested.** The test: one M-series Mac, PlayCover, our latest iOS
build. Check that it starts, syncs with CC (`att none (ios exempt)` in
the log) and drives with keyboard or gamepad.

## 5. Route C: loader port

This is the approach of the PS Vita and ARM Linux "so-loader" ports of
Android games: load `libRealRacing3.so` with our own ELF loader, map
bionic calls to the host libc, provide GLES 3 through ANGLE or the host
driver, and answer every JNI call from native code (§2 list). Natively it
runs where the CPU is ARM64 (Windows on ARM, ARM Linux, Asahi Linux on
Macs). **Correction (2026-11-29, #1223):** this note first said x86 would
need a CPU translator "which defeats the point". That was wrong: a loader
plus a JIT translator such as Dynarmic (used by Switch and 3DS
emulators) runs the ARM lib on any x86-64 PC, with no Android OS or VM.
A community port does exactly that (route E, §8).

What helps: `game/32-bit/` has EA's v6.3.0 lib **with symbols**, which
names most of the engine's platform layer and makes the JNI surface
readable. What hurts: FMOD Ex has to be loaded as the ARM Android `.so`
too, Glu/Nimble/consent paths must be stubbed without breaking startup,
and every patch tool would have to keep working on the same lib (they
would: the lib is unchanged).

Rough size: weeks to first boot, months to a playable, online-capable
build. It needs 1–2 people with ARM reversing and graphics skill. With a JIT
(route E) it serves every PC, not only ARM ones.

## 6. Route D: static recompilation (research, 2026-11-24)

### 6.1 The lib, measured

| Measure | Value | What it means for a recompiler |
|---|---|---|
| `.text` | 21.5 MB, 5,389,504 instructions | large, but one fixed binary |
| Functions in the unwind table (`.eh_frame_hdr`) | 84,636 | function starts are known, stripped or not |
| Code pointers (RELATIVE relocations into `.text`) | 95,866, to 42,675 distinct targets; **42,633 are unwind-table function starts** | vtables and callbacks point at known functions: indirect calls can be resolved |
| `blr` (indirect calls) | 58,234 | targets come from the set above |
| `br` (indirect jumps) | 6,388: ~1,734 jump tables (`adr` + scaled index), ~4,654 others (mostly tail calls through pointers) | jump tables need bounds recovery; the rest go to known functions |
| NEON vector instructions | 235,866 (4.4 %) | every form used needs exact x86 (SSE/AVX) semantics |
| Scalar float instructions | 213,580 | IEEE semantics mostly match x86; NaN and rounding details must be checked (physics) |
| Exclusive-access atomics (`ldxr`/`stxr`, `ldaxr`/`stlxr`) | ~5,900 pairs, plus a few LSE `cas`/`ldadd` | LL/SC loops must become x86 `lock cmpxchg` |
| `mrs TPIDR_EL0` | ~14,600 | thread pointer (stack canary, bionic TLS): an emulated per-thread block |
| `svc` (raw syscalls) | 0 | everything goes through imported functions, so the platform layer is the import list (§2) |
| C++ exceptions | `.gcc_except_table` 51 KB | landing pads need unwinding support in the output |

The unwind table gives function boundaries and most indirect targets
up front. A Switch game, statically linked with its OS code, gives less.
No raw syscalls were seen. `mprotect` and `ptrace` are imported; what
they are used for (JIT, anti-debug) was not checked.

### 6.2 Tools and precedent (from web sources, not verified by us)

- **General lifters:** remill lifts AArch64 instruction by instruction
  to LLVM IR, with NEON coverage still growing. It recovers no control
  flow. McSema is archived (2022). rev.ng lists AArch64 input, but
  nothing confirms it handles a binary of this size with NEON. None of
  them is a ready recompiler.
- **arm64 → x86-64 game recompilers, all Switch, all 2026:**
  SuperMarioWonderRecomp (AArch64 → C++, recompiler not public), with
  ACNHRecomp and mk8-recomp built on it (experimental), plus
  SwitchRECOMP (ARM64 → C, still emulates the Switch OS and GPU;
  "compatibility unproven"). No Android or iOS game has been done.
- **Scale of the best-known recomp, Unleashed Recompiled (Xbox 360 →
  PC, 2025):** about 15–17 people over about 6 months. They had
  XenonRecomp, and wrote a kernel layer, a new renderer, audio, and a
  shader recompiler.

### 6.3 Older RR3 versions with an x86 lib

The Android APK shipped x86 from v1.4.0. The newest x86 version found is
**8.0.0 North America (2019-11-25)**, listed as arm64 + armeabi + v7a +
x86 + x86_64. Its APK size (~31 MB) suggests the x86 folders may hold
helper libs, not `libRealRacing3.so` (unverified). By **8.1.0
(2020-01-06)** only arm64 + v7a remain, and so does every version after.
A loader port of an x86 lib would run natively on PC with no
recompiler, but it would be a 2019 game (cars, events, data format and
CC protocol five years older), and none of our patches would apply.
**Not useful for PRR.**

### 6.4 What D would take

1. **Recompiler:** AArch64 → C (or LLVM IR), driven by the unwind table
   and relocations. It needs jump-table recovery, NEON, LL/SC atomics,
   TLS and exceptions, and either reuses a Switch recompiler (if one is
   published) or starts from remill's semantics.
2. **Platform layer (same as route C):** bionic libc, GLES 3 (ANGLE or
   desktop GL), FMOD Ex (the ARM `.so` can't run in a recompiled x86 build without a JIT, so it is
   recompiled too or replaced by FMOD Studio or our own mixer), and
   native rewrites of the ~280 Java calls (HTTP, fonts, music, video,
   input).
3. **Our patches:** apply them to the lib first, then recompile.
   `tools/` stay as they are. Every new build is a recompile.
4. **Online:** a PC client has no Android attestation, so CC needs a PC
   policy (like the iOS exemption).

Rough size: a year or more for a few people with recompiler and
graphics experience. That is a guess, set against Unleashed Recompiled
(15+ people, 6 months, with a finished recompiler). A sensible first
milestone is to recompile the lib and boot it to the first GL frame on
x86 Linux with stub JNI. That shows whether the recompiler part works
before any platform work.

## 7. Recommendation

(Written before route E was known; see §8.)

1. Decide the emulator policy (§3). That is the cheapest way to "RR3 on
   PC" for most players.
2. Test the iOS build on one M-series Mac with PlayCover (§4).
3. C and D are long projects that need volunteers. If anyone takes one,
   D is worth more (it runs on every PC), and C's platform layer is half
   of D anyway. First step for D: §6.4.

Untested assumptions: emulators run 14.0.1 develified without crashing;
PlayCover runs our IPA, keeps a stable IDFV, and EA start-up needs no gyro; FMOD Ex runs under
a bionic shim; the 2026 Switch recompilers work as reported (§6.2).

## 8. Route E: the community Windows port (2026-11-29)

[PythonnXD/Real-Racing-3-PC-Port](https://github.com/PythonnXD/Real-Racing-3-PC-Port)
(GPL-3.0, from 2026-11-27) is route C on x86: its own ELF loader,
Dynarmic, bionic and JNI shims, ANGLE (Direct3D 11) and SDL2. Our source
review, PRR compatibility, safety notes, GPL-3.0 notes and the run-test
steps are in [pc-community-port.md](pc-community-port.md) (#1223). Short
version: real code, believable, offline only for PRR because CC enforces
key attestation; recommendation: fork into `pc_port/` after Tom's run
test, and keep the recompile (#1065) paused.
