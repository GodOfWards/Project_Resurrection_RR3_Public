# 32-bit-only phones: which lib they run (research, 2026-11-24)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1070. Static research from one player's crash logs and EA's 14.0.1
APK on the Internet Archive. Nothing here is tested in game.

## The case

A player on an **Infinix Smart 9 (X6532)** (Helio G81, Mali-G52,
Android 14):

- `getprop ro.product.cpu.abilist` prints `armeabi-v7a,armeabi`: the phone
  runs **32-bit apps only**, although the CPU is 64-bit. Termux on it also
  fetches `stable/main arm` packages.
- The game's own asset download stays at 0 % ("download failed"); VPN,
  DNS, Wi-Fi/mobile data and a reinstall changed nothing.
- After a manual Mali data install ([manual-install.md](../docs/manual-install.md);
  zip and GPU checked), the game shows the PRR toasts, the studio logo
  for about 40 s, the RR3 logo and safety text, then closes.
- 12 tombstones (2026-11-23/24), all identical:

```
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x00000004
Cause: null pointer dereference
name: GLThread NNN, ABI: 'arm', uptime 17-83 s
#00 pc 00d19248  lib/arm/libRealRacing3.so (BuildId: be0523be417fdab9f20b68f3cb7cadfa)
#01 pc 00d1e2f5  #02 pc 00d49451  #03 pc 00618ae1  #04 pc 005359ad
#05 pc 005332e3  #06 pc 00980b8d  #07 pc 00bcdee9  #08 pc 00c09141
#09 pc 00b04f63  (all libRealRacing3.so)
#11 base.odex (com.firemint.realracing.GLRenderer.onDrawFrame+136)
```

Odd addresses (`…2f5`, `…451`) are Thumb return addresses. The log only
has the crash buffer, so it doesn't show what was loading.

## EA's 14.0.1 APK on the Internet Archive

Item `com.ea.games.r3_row` (<https://archive.org/details/com.ea.games.r3_row>,
uploaded 2025-12-19, the day after the delisting), file
`com.ea.games.r3_row.apk`, 105,189,283 bytes. It holds every native lib
twice, `lib/arm64-v8a/` and `lib/armeabi-v7a/`, stored (method 0).

| Lib | Bytes | CRC32 | md5 | BuildId |
|---|---|---|---|---|
| `lib/armeabi-v7a/libRealRacing3.so` | 23,652,940 | `dfdf1342` | not downloaded | `be0523be417fdab9f20b68f3cb7cadfa` |
| `lib/arm64-v8a/libRealRacing3.so` | 33,110,472 | `a6e7ef86` | `31be4b2e5f0c18ae5ad8333d55005739` | `2de55b89018a3c996c8ef863db591296` |
| develified (`game/develified-libRealRacing3.so.gz`), for comparison | 33,110,472 | `0c825841` | `0e8cc145c5a8b5d9e8ee9a4cb9483793` | `2de55b89018a3c996c8ef863db591296` |

**develified.apk ships EA's 32-bit lib unchanged** (Tom, 2026-11-24,
`unzip -lv develified.apk`):

```
23652940  Stored 23652940   0% 2026-07-17 15:51 dfdf1342  lib/armeabi-v7a/libRealRacing3.so
33110472  Stored 33110472   0% 2026-07-17 15:51 0c825841  lib/arm64-v8a/libRealRacing3.so
```

The 32-bit CRC is EA's (`dfdf1342`); only the arm64 lib is develified
(`0c825841`). So the player's lib (BuildId `be0523be…`) is EA's original
14.0.1 32-bit lib, with neither the develified changes nor ours.

How it was read without downloading the whole APK: HTTP range requests
for the zip's central directory, then the lib's ELF notes (BuildId), then
the whole arm64 lib (stored, CRC checked).

## develified vs EA (arm64): 12 bytes

A byte compare of EA's arm64 lib with develified finds two sites and
nothing else:

| Address | EA | develified | What |
|---|---|---|---|
| `0x1416554` | `adrp x8,…; ldr x8,[x8,…]` | `mov w0,#1; ret` | Offline progress gate, "time reliable" always yes ([offline-mode.md](offline-mode.md) §1, [daily-rewards.md](daily-rewards.md)). Listed in `tables/lib-patch-sites.csv` as tool `develified`. |
| **`0xa8579c`** | `cbz x0, 0xa857b0` (`a00000b4`) | `b 0xa857b0` (`05000014`) | In the function at `0xa85774` (called from `0xa85620`), which uses `MDollarPopupFrame.cpp:622` and "Falling back to generic Offline M$ Forfeit logic…". EA calls the handler object at `this+0x300` (vtable `+0x30`) when it exists; develified always skips it and takes the generic offline M$ forfeit path. **Not in `lib-patch-sites.csv`**; `rr3_patch_sites.py find 0xa8579c 0xa857a0`: free. |

Consequences:
- The develified lib changes nothing about servers, downloads or the
  community text. The redirect to our servers is **our** lib patch
  `rr3_cc_local.py` (below), not develified's.
- On a 32-bit phone the only develified lib changes missing are these two
  offline M$ tweaks: gameplay, not a crash or download cause.
- `0xa8579c..0xa857a0` belongs in `HAND` of `tools/rr3_patch_sites.py`
  (tool `develified`), so no tool writes over it.

## What a 32-bit-only phone runs

Android picks the lib folder by the phone's ABI list. With only
`armeabi-v7a`, it loads `lib/armeabi-v7a/libRealRacing3.so` and never
touches `lib/arm64-v8a/`. **Every PRR lib patch** (37 tools in
`tables/lib-patch-sites.csv`, plus `rr3_build_tag.py`) is written for the
arm64 lib only, so none of them run on such a phone. Dex patches
(`classes*.dex`) are not ABI-specific and do run.

## Key attestation on 32-bit

key-attestation.md: `attest-dex` is Java in
`classes2.dex`, so it runs on a 32-bit phone too. But:

1. It waits for `files/doc/prr_secret.dat` and binds the proof to that
   secret (challenge SHA-256(nonce ‖ secret ‖ Android id)).
2. That file, and the `rrsecret:` header CC matches syncs against, come
   from a **lib** patch: `rr3_prr_secret.py`, code cave `0x1583704`
   (arm64) ([prr-secret.md](../docs/prr-secret.md)).

So on the 32-bit lib there is no secret file, the attestation thread
waits for good, and the phone never gets an `X-PRR-Att` token:
- CC with `--attest-enforce` refuses its syncs (`att none denied`);
- its pack downloads reach the asset gate without a token
  (asset-gate-tokenless.md).

Attestation itself is not the blocker; the player secret is. (The
asset gate is out of Caddy since 2026-11-10, `docs/server-box.md`, so
downloads are not refused for a missing token.) The download stuck at
0 % has a more basic cause: see the next section.

## Minimum patch set (2026-11-25)

Read from `rr3_cc_server.py` v6.54 (the sync handler: blocklist → build
gate → attestation → answer) and the start line in `docs/server-box.md`
(`--build-allowlist`, `--attest-enforce`, `--attest-ios-exempt`).

**A 32-bit phone never reaches our servers.** EA's 32-bit lib has the same
host strings as the arm64 lib (`%04u-%s%s.cloudcell.com`,
`connect-sandbox.cloudcell.com`, `firemonkeys.akamaized.net`; no
`prrhost`). On arm64 our builds move them with `rr3_cc_local.py`. Without
it, syncs go to EA's `0037-connect.cloudcell.com` and pack downloads to
`firemonkeys.akamaized.net`, both shut down. That alone explains the
download stuck at 0 %: no CC log needed.

What each step of CC's sync handler needs from the lib, in order:

| # | CC step | Needs | Lib patch (arm64 today) |
|---|---|---|---|
| 1 | Reach CC at all (`CC_Sync.php`, `GET /time`) | host + port | `rr3_cc_local.py` part `sync` v2 (Live + Sandbox host, two port loads, `/time` port) |
| 2 | Download packs | asset host | `rr3_cc_local.py` parts `cdn` and `fallback` (25-character host strings) |
| 3 | Build gate (`--build-allowlist`): the label from the User-Agent, else subsync 68; no label = `build unknown denied`, 403 | `PRR bNN-channel` tag | `rr3_build_tag.py` (one function, `GetBuildNoFromFile`; feeds Settings, the User-Agent and 68) |
| 4 | Attestation (`--attest-enforce`): a passing proof within 24 h | `prr_secret.dat` + `rrsecret:` header (the dex does the rest) | `rr3_prr_secret.py` (header writer hook + 380-byte cave) |

These four tools are the **minimum** for a 32-bit phone to sync, download
and play online. Steps 3 and 4 also need the APK signed by devel, which a
32-bit phone gets anyway (one APK).

Not needed to sync, but worth a look for a usable game (each is one
small site on arm64):
- the two develified offline M$ tweaks (`0x1416554`, `0xa8579c`): without
  them the 32-bit game behaves like EA's offline;
- `rr3_omp.py` part `host`: Online Multiplayer's own server
  (`servers.example.org:62000`); without it OMP finds no match;
- `rr3_no_gplay.py`, `rr3_login_popup.py`: Google Play and log-in pop-ups
  that EA's servers used to answer.

Everything else in b61 (debug menu, Time Trial laps, usernames, league
card, …) is a feature, not needed to play; it stays arm64-only unless
ported later.

Toolchain: `clang` and `llvm-mc` are installed and can assemble Thumb-2
(`--target=armv7a-linux-androideabi -mthumb`); `tools/asm/*.s` are
arm64 only today.

## Ways forward

**Decided (Tom, 2026-11-24): option B**, a minimal 32-bit port. Its spec
is worked out in #1070 before any tool is written.


| Option | What | Cost / risk |
|---|---|---|
| A. Tell players | 32-bit-only phones are not supported; how to check (`getprop ro.product.cpu.abilist`) | None; guides session (`known-issues-players.md`, `troubleshoot.md`) |
| B. Minimal 32-bit port | Port `rr3_prr_secret.py` (and whatever CC needs to answer: build tag, …) to the armeabi-v7a lib: Thumb-2 code, new addresses, a 32-bit cave table | New tooling for a second lib; every later patch either gets a 32-bit twin or is arm64-only |
| C. Secret in the dex | `attest-dex` makes `prr_secret.dat` itself when missing | The native `rrsecret:` header on syncs still needs the lib, so CC can't tie syncs to the proof; not enough alone |
| D. Server exemption | Let 32-bit phones in without a proof (like `--attest-ios-exempt`) | Needs something to identify them; weakens enforcement |

## Open questions

1. ~~Does develified.apk ship `lib/armeabi-v7a/`, and is it EA's
   unchanged?~~ Yes, EA's unchanged (CRC `dfdf1342`, 2026-11-24). Still
   open: do our bNN APKs keep it (built from develified.apk, so most
   likely yes)?
2. ~~Is the asset gate enforcing?~~ No: out of Caddy since 2026-11-10.
   This player's syncs never reach CC (EA hosts in the 32-bit lib), so
   there is nothing to find in `cc.log`.
3. What the crash at `0xd19248` (32-bit) is, and whether it follows from a
   CC answer that only our patched lib expects. The 32-bit lib is in
   `game/32-bit/` since 2026-11-25; a full logcat is still needed. Since
   the phone never reached our servers, the crash is EA's lib running
   offline with our game data.
4. ~~Which patches a 32-bit phone needs at minimum to play.~~
   `cc-local` (sync, cdn, fallback), `build-tag`, `prr-secret`
   (2026-11-25, above). Still open: whether OMP host, the develified
   offline tweaks, `no-gplay` and `login-popup` go in the first 32-bit
   build.
5. Tooling layout (Tom): an ABI option per tool, or separate 32-bit
   tools; a 32-bit patch-site and code-cave table; `rr3_build.py` and
   `builds.csv` for a second lib.

## Untested assumptions

- The phone's TEE can do key attestation (Android 14 with Google services
  normally can).
- The Internet Archive APK is EA's original 14.0.1 (not compared with a
  Play Store copy). Its arm64 lib differs from develified only at the two
  known community sites, which supports it.
