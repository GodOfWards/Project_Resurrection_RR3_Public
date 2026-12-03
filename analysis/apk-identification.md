# APK identification: telling devel's APK from others (research, 2026-10-27)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #143 (design section "APK signature check"; `server-safety.md` §5).
Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with `llvm-objdump`,
the develified APK's dex with androguard 4.1.4, and Tom's request captures
(about 3000 requests, `rr3_cc_server.py` v5.4–v5.8; not in the repo).
Nothing tested in game.

Short answer: **the game never reports its signature today.** The
cheapest way to make it do so is a **Java-only change**: make
`GetInfo.GetDeviceMacAddress()` return the signing-certificate hash. The
lib already puts that value in **every Cloudcell request**, so the server
reads it with no lib patch. Like any value the phone computes, a modder
can fake it: it catches re-signed and other providers' APKs, not someone
who sets out to fake it. Real proof needs key attestation (§5).

## 1. What the server sees today

| Where | Value | Tells APKs apart? |
|---|---|---|
| HTTP `User-Agent` of every request | `RealRacing3/14.0.1 [a527]` | No: `a527` is the text of `files/apk/res/hbn`, the same in every copy, and the game rewrites it at start (`docs/details/builds-details.md`, #202) |
| Subsync 80/1079 (`cc::PiracyManager`, each launch) | u32 25 + the same build line | No (same string) |
| Subsync 68 | the same build line | No |
| Cloudcell request header, first device string | `02:00:00:00:00:00` (`GetDeviceMacAddress`) | No: Android has returned this constant MAC on every phone since Android 6 |
| Header: Android id | 16 hex digits | No: differs per signing key *and* per phone, and the phone reports it, so it proves nothing |

The Java side has two signature helpers, neither reaching the server:

- `FacebookSdk.getApplicationSignature(Context)`: Base64 SHA-1 of the
  signing certificate; needs a Context and the Facebook SDK started.
- `BaseCore.isAppSigned`: only checks for the Android debug certificate.

## 2. How the MAC string travels (lib)

`cc::DeviceInfo` (typeinfo `N2cc10DeviceInfoE`, vtable address point
0x1f63db0, constructor 0x1cbfbc4) calls the static Java methods of
`com/firemonkeys/cloudcellapi/util/GetInfo` by name:

| Slot | Function | Java method / what it does |
|---|---|---|
| 0x20 | 0x1cbfc08 | `GetLocalIp` |
| 0x28 | 0x1cbfd6c | `GetDeviceUID` (Java: `Settings.Secure` `android_id`) |
| **0x30** | **0x1cbfed0** | **`GetDeviceMacAddress`**; the result is cached in a global string (GOT 0x1f7e028), fetched once per run |
| 0x38 | 0x1cc006c | hash (0x1cb6ab8) of slot 0x30, cached at 0x1fc6fa0 |
| 0x40 | 0x1cc01b8 | `GetAdvertisingID` |
| 0x68 | 0x1cc0894 | hash (0x1cb6ab8) of slot 0x28; **slot 0x30 only if `android_id` is empty**; cached at 0x1fc6fe8 |
| 0x48–0x80, 0x98–0xd0 | | device name, code, brand, model, firmware, tablet, TV, country, language |

Who reads the MAC (every reader of the cached global and every call of
slot 0x30 found):

1. **The Cloudcell request header**: the first device string, right
   after the app id (`rr3_cc_blob.header()`). In all 574 captures that
   hold it, it is `02:00:00:00:00:00`.
2. **A "Device Identifier" info panel** (0x1cc8b98): label/value rows
   "Device Id", "Cloudcell Id", **"MAC address"**, slot 0x38's hash,
   "Vendor Id". Display only.
3. **Slot 0x38** (hash of the MAC). Its callers were not traced (virtual
   calls); the panel above is one. The hash (MD5/SHA-1/SHA-256 of the
   MAC, hex) appears in **none** of the ~3000 captured requests.
4. **Slot 0x68**, as a fallback only when `android_id` is empty, which
   does not happen on a normal phone.

No reader was found that keys a save, a login or an encryption on the MAC.
Since the MAC is the same constant on every phone, anything keyed on it
would already be the same for all players; changing it per APK cannot
make two phones collide that don't already.

## 3. Proposed route A: signing-cert hash in place of the MAC (Java only)

Replace the body of `GetInfo.GetDeviceMacAddress()` (classes2.dex) with:

1. `CC_Component.GetActivity()` → `getPackageManager()`,
   `getPackageInfo(getPackageName(), GET_SIGNATURES)` (or
   `GET_SIGNING_CERTIFICATES` on API 28+);
2. SHA-256 of the first certificate's bytes;
3. return `"sig:" + <64 lowercase hex>`; on any exception return
   `"sig:none"` (today's code returns `""` on errors).

Server side (`rr3_cc_server.py`, not designed): read the header string
starting with `sig:`, compare it with a list of devel's certificate
digests (a `--trusted-sig` option or file), and label the request
`devel`, `other` or `none` in the log; what to do with `other` (log only,
keep off the leaderboards, refuse) is a #143 decision.

Constraints found:

- **Don't return 16 hex digits or 8–20 digits**: `rr3_cc_blob.header()`
  takes the first such string as the Android id / Synergy id. The `sig:`
  prefix and 64 digits avoid both.
- The string travels as a u32-length string; EA's servers are gone, so no
  length limit on their side matters. Our parser reads strings up to 127
  bytes (`sig:` + 64 = 68).
- The value also shows on the "Device Identifier" panel as "MAC address".
- The certificate digest is public (anyone can read it from devel's
  APK), so this is a label, not a secret (§5).
- Every APK devel signs gets it once the smali change is in; it needs no
  lib patch, so it does not touch `tables/lib-patch-sites.csv`.

To confirm in game: one request from an APK with the change shows the
`sig:` string where `02:00:00:00:00:00` was; the game starts, syncs and
races as before; the panel shows the new value.

**Update 2026-10-27:** decided (issue #143 spec) and written up in
[`docs/apk-signature-label.md`](../docs/apk-signature-label.md); the
smali uses `GET_SIGNATURES` on every Android version. Server:
`rr3_cc_server.py` v5.11 `--trusted-sig`, log only.

## 4. Other routes (not proposed)

- **Build marker in the build line** (#202): a lib patch replacing the
  `hbn` text. Tells *builds* apart, but a re-signed copy of devel's APK
  carries the same marker. Useful alongside route A, not instead.
- **Native hash in the lib** (OpenSSL is linked in): the lib would read
  the APK's signing block itself. Harder to fake than a Java method only
  by a little, and needs a lib patch and a code cave. Not worth it before
  attestation.
- **Lib secret / HMAC of requests**: the key ships in every APK, so
  anyone can lift it (`server-safety.md` §5).
- **`FacebookSdk.getApplicationSignature`**: SHA-1 only, and needs the
  Facebook SDK started; route A computes the same thing without it.

## 5. What real proof would need

Only **Android key attestation** gives the server something the phone
cannot simply make up: a hardware-backed key made on a server challenge,
with a certificate chain to Google's root whose `AttestationApplicationId`
lists the app's signing-certificate digests (`server-safety.md` §5).
Limits: rooted phones can fake the application id; many players of this
build may be rooted; it needs Java changes and real server work. Route A
can come first and attestation later, reporting in the same `sig:` slot.

## 6. Not traced

- The callers of `DeviceInfo` slot 0x38 (hash of the MAC) other than the
  info panel, and what 0x1cb6ab8 is exactly (MD5-like from its structure).
- How to open the "Device Identifier" panel in game.

## 7. b47 APK verification (2026-10-31)

The b47 `base.apk` supplied for this investigation has MD5
`8de0e3b1dca7c24576d8d7f3b29062e0`. Its `classes2.dex` SHA-256 is
`e9a6eaf454a975460a197a4aa273ae3ca07ab588ba7c0a4178721e1eb9b25287`;
that DEX contains the `GetDeviceMacAddress()` implementation described in
section 3: SHA-256 of `signatures[0].toByteArray()`, formatted as
`sig:` plus lowercase hex, with `sig:none` on failure.

The APK's arm64 library MD5 is `9433e3fdbc274722e8ce0e947dcc2a12`.
Running the repository's read-only `rr3_build_tag.py` check on that library
returns `PRR b47-beta`. Its APK MD5 and library MD5 differ from the registered
b47 artifact in `tables/builds.csv`, so this confirms the label in the
supplied APK, not byte identity with the registered release artifact.
The JNI call was verified directly in that library:

- `cc::DeviceInfo` vtable slot `0x30` points to function `0x1cbfed0`.
- At `0x1cbff34`, native code passes
  `com/firemonkeys/cloudcellapi/util/GetInfo` to the class lookup helper.
- At `0x1cbff4c` and `0x1cbff50`, it supplies
  `GetDeviceMacAddress` and `()Ljava/lang/String;` to JNI
  `GetStaticMethodID` (JNI table offset `0x388`).
- The method is invoked through a wrapper that calls JNI
  `CallStaticObjectMethodV` (table offset `0x398`). The returned `jstring`
  is read with `GetStringUTFChars` (offset `0x548`), copied into a native
  string cached for the process, then released with
  `ReleaseStringUTFChars` (offset `0x550`).

This confirms the b47 native-to-Java call and the cached native value. The
Cloudcell request uses this DeviceInfo value as its first device string in
the serialized request header; it is not an HTTP header. The relevant b47
native code range `0x1cb9000..0x1cc0000` and DeviceInfo vtable bytes match the
repository's develified library byte-for-byte, so the request-path finding
in section 2 applies to this b47 library as well.

The supplied APK is not byte-for-byte the b47 artifact recorded in
`tables/builds.csv` (recorded APK MD5
`3d7e558305ef2e33c6f5536ac1f15e42`; recorded arm64 library MD5
`69feb64593bea89eb5ec54bbfe409401`). The verified JNI path is unchanged in
the supplied APK, but findings here should be attributed to that supplied
APK rather than to the registered artifact. No native or APK changes were
made.
