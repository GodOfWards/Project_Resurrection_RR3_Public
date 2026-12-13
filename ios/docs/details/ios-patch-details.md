# iOS patch: every step and byte

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../ios-patch.md](../ios-patch.md). Research log:
[../../analysis/ios-binary.md](../../analysis/ios-binary.md). Tool:
one tool per feature in `ios/tools/` (v1.0 each, 2026-11-04;
[`ios/tools/README.md`](../../tools/README.md)). They were the parts of a
single `rr3_ios_patch.py` (v1 … v1.8, 2026-11-03..04) until the split; the
bytes didn't change. The sections below still use the old part names:

| Section | Old part | Tool now |
|---|---|---|
| 3, 7 | `cdn`, `sync`, `fallback` | `rr3_ios_cc_local.py` (parts `cdn`, `sync`, `fallback`) |
| 4, 5 | `menu`, `race` | `rr3_ios_debug_menu.py` (parts `menu`, `race`) |
| 6 | `store` (open, buy, valid, list) | `rr3_ios_mtx.py` (parts `open`, `buy`, `valid`, `list`) |
| 8 | `tag` | `rr3_ios_build_tag.py` |
| 9 | `drive` | `rr3_ios_drive_cost.py` |
| 9 | `laps` | `rr3_ios_tt_laps.py` (`best@v2`; `best@v1` crashed) |
| 10 | `popup` | `rr3_ios_login_popup.py` |
| 11 | `name` | `rr3_ios_username.py` |
| 13 | (new, 2026-11-05) | `rr3_ios_omp.py` (parts `nosocial`, `host`, `nolevel`) |
| 16 | (new, 2026-11-05) | `rr3_ios_noinject.py` (parts `ipastore-fix`, `appdata`) |

On an iPhone: `menu`, `race` and `tag` confirmed; `laps best@v1` crashed
(fixed in v2); the rest not tested.

## 1. The binary

- `RealRacing3` from the 14.0.1 IPA: 55 977 264 bytes, md5
  `07616e0d167ff131019fb0cb305e37e5`.
- Thin arm64 Mach-O (`0xfeedfacf`, cputype `0x0100000c`),
  `LC_ENCRYPTION_INFO_64` `cryptid 0` (decrypted).
- `__TEXT` at vmaddr 0x100000000, file offset 0:
  **file offset = address - 0x100000000**. `__text` 0x100004000, size
  0x226908c; `__cstring` 0x102555870.
- Any byte change invalidates `LC_CODE_SIGNATURE`: re-sign the IPA.

## 2. How the sites were found

1. Strings and their code references (ADRP + ADD pairs scanned in
   `__text`), compared with the Android analysis.
2. Callers of a function: scan for `bl` to its address.
3. Disassembly of each site with capstone; shapes compared with the
   develified Android lib (`game/develified-libRealRacing3.so.gz`).

## 3. Part `cdn`

| Address | File offset | Old | New |
|---|---|---|---|
| 0x102745e41 | 0x2745e41 | `firemonkeys.akamaized.net` (25 bytes + NUL) | HOST, padded with NULs to 25 bytes |

- One code reference: 0x10172da90 (`adrp/add x1`), the type 1 (CDN) case
  of `GetDefaultDomain`, like Android 0x1cf0a10.
- The string becomes a `std::string` via 0x1016cd838, which calls
  `_strlen` (stub 0x1022731ac). So a shorter host is fine; 25 is the
  max because the next string (`connect-dev-ss.cloudcell.com`) starts
  right after the NUL at +25.
- CDN path `/rr3/live/` (0x10257124c, code 0x10013f2ac) is the same as
  Android; not changed.
- Fallback host `0037-assets.cloudcell.com` (0x102571288, code
  0x10013f434, copied as a fixed 25 bytes, `mov w2,#0x19`): not changed,
  as on Android.

## 4. Part `menu`

Same design as Android (`analysis/debug-menu.md`): `GuiCheatProtector`
tap counter, gate byte `+0x561` of the game settings object
(`[[0x103287ff0]+0x48]` vfunc 0x80 -> vfunc 0x20), password `Ironmint`
(0x1025a1806, checked by the native callback 0x100540d80), cheat screen at
`manager+0x420` vtable `+0x128`, "unlocked" flag byte 0x103251cd8.

| Address | File offset | Old | New | Function |
|---|---|---|---|---|
| 0x10054146c | 0x54146c | `08845539` `ldrb w8,[x0,#0x561]` | `28008052` `mov w8,#1` | release handler 0x100541430 (Android 0x10e8dbc): taps count |
| 0x100541258 | 0x541258 | `08845539` | `28008052` | open 0x100541218 (Android 0x10e8aa0): gate 1 |
| 0x100541278 | 0x541278 | `a8040036` `tbz w8,#0,0x10054130c` | `1f2003d5` `nop` | skip the password prompt (0x10054130c) |
| 0x1005412a0 | 0x5412a0 | `08845539` | `28008052` | open: gate 2, then opens the menu and sets the flag |

Android jumps over the prompt with one branch; on iOS the same result
takes the two gates and the flag test above.

## 5. Part `race`

Cheats getter 0x100540ec8 (Android 0x10e87c4), 12 callers. Three match
the Android race sites:

| Address | File offset | Old | New | Android | Where |
|---|---|---|---|---|---|
| 0x10019eb84 | 0x19eb84 | `d1880e94` `bl 0x100540ec8` | `20008052` `mov w0,#1` | 0xd9bfe8 | Sigma button show, after the toggle byte 0x103250884 |
| 0x1002691f8 | 0x2691f8 | `345f0b94` | `20008052` | 0xdb6e20 | same, second screen (button id 0x4f4c = 20300) |
| 0x10024a97c | 0x24a97c | `53d90b94` | `20008052` | 0xd983b0 | DebugRaceSelectScreen: if false pops all screens (0x1007a25d4) |

## 6. Part `store` (= Android `rr3_mtx.py`)

Same three layers as Android: game C++ (`MTXManager`), EA's NimbleMTX
(C++, `src/MTX/NimbleMTX.cpp` in the iOS build paths), and the platform
store (here `NimbleMTXITunes`, StoreKit). The patch cuts at NimbleMTX, so
StoreKit is never called.

**NimbleMTX vtable** at 0x102c121e0 (typeinfo 0x102c12308, name
`9NimbleMTX` 0x1023c7370). Slots as Android: 4 PurchaseStoreProduct
0x100af7f20 (log `NimbleMTX:PurchaseStoreProduct`), 5 validated count
0x100afa9b0 (`+0x50`), 6 static count 0x100afa9f4 (`+0x38`), 9
GetProductByID 0x100afa4bc, 10 validated[i] 0x100afa72c, 11 static[i]
0x100afa788, 14 RefreshStoreCatalog 0x100afb2d0, 16 RefreshStorePurchases
0x100afb67c. MTXManager pointer: global 0x1031d10e0.

| Sub-part | Address (file offset) | Old | New |
|---|---|---|---|
| open | 0x100afb2d0 (0xafb2d0), 0x100afb67c (0xafb67c) | function start (48 bytes each) | call the `std::function<void(bool)>` in x1 with true, return |
| buy | 0x100af7fe0..0x100af8037 (0xaf7fe0) | `tbz w0` (valid?) and the "transaction in progress" log (88 bytes) | award directly (below) |
| valid | 0x100af1404 (0xaf1404) | `28444239` `ldrb w8,[x1,#0x91]` | `28008052` `mov w8,#1` |
| valid | 0x100af1438 (0xaf1438) | `08444239` `ldrb w8,[x0,#0x91]` | `28008052` `mov w8,#1` |
| list | file 0x2c12208 (slot 5) | `0x100afa9b0` | `0x100afa9f4` |
| list | file 0x2c12230 (slot 10) | `0x100afa72c` | `0x100afa788` |

`valid`: the two MTXManager functions at 0x100af1400 / 0x100af1418 are the
same as Android's 0xb84368 / 0xb84384 (found by Android's bytes at
0xb84344, which match 0x100af13e0 exactly). Same `+0x91` flag.

`list`: the binary uses `LC_DYLD_INFO_ONLY` rebases, so a vtable entry in
the file is the plain address; dyld adds the slide. Changing the value
keeps its rebase entry.

`open`: iOS libc++ keeps `std::function`'s `__f_` at +0x18 (Android
+0x20), `operator()` at vtable +0x30 as on Android. Code:

```
stp  x29, x30, [sp, #-0x20]!
mov  x29, sp
ldr  x0, [x1, #0x18]     ; callback's __f_
cbz  x0, 1f
mov  w8, #1
strb w8, [sp, #0x10]     ; bool true
add  x1, sp, #0x10
ldr  x8, [x0]
ldr  x8, [x8, #0x30]     ; operator()(bool&&)
blr  x8
1: ldp x29, x30, [sp], #0x20
ret
```

`buy` (x19 this, x20 sku, x22 id, x23 store product from
MTXManager GetProduct 0x100af13f0). Calls found in NimbleMTX::AwardProduct
(0x100af9f98..0x100afa1b0): RR3Product ctor 0x100164128 (Android
0xcee2e0), dtor 0x10011f3b4 (0xa36fec), MTXManager::AwardProduct
0x100af24b0 (0xb86174), same arguments as Android.

```
cbz  x23, 0x100af8068    ; unknown product -> original error popup
sub  sp, sp, #0x140
add  x0, sp, #0x20       ; RR3Product (<= 0x100 bytes on iOS)
add  x1, x23, #0x98
add  x2, x23, #0x10
ldr  w3, [x23, #8]
bl   0x100164128
stp  xzr, xzr, [sp]      ; empty std::string
str  xzr, [sp, #0x10]
adrp x8, 0x1031d1000
ldr  x0, [x8, #0xe0]     ; MTXManager
add  x1, sp, #0x20
mov  x2, x23
mov  w3, #0
mov  x4, sp
mov  x5, x20
mov  x6, sp
bl   0x100af24b0
add  x0, sp, #0x20
bl   0x10011f3b4
add  sp, sp, #0x140
b    0x100af810c         ; the function's own tail
```

Risks (untested): the NimbleMTX mutex (0x1032a8350) is held while
AwardProduct runs, as on Android (works there); iOS-only StoreKit code
(restore at start-up, promoted purchases) is not patched.

## 7. Parts `sync` and `fallback` (= Android `rr3_cc_local.py`)

Same `EnvironmentManager` code as Android (`analysis/asset-download.md`
§1). `GetDefaultDomain` is at 0x10172d9xx..0x10172dc44 (type 1 = the CDN,
§3).

**sync** (host + port, like Android sync v1):

| What | Address (file offset) | Old | New |
|---|---|---|---|
| Live format | 0x102745edf (0x2745edf) | `%04u-%s%s.cloudcell.com` (23) | HOST, NUL-padded (max 23, no `%`) |
| Sandbox host | 0x102745eb2 (0x2745eb2) | `connect-sandbox.cloudcell.com` (29) | HOST, NUL-padded |
| CC_Sync.php builder 1 | 0x10170baf4 (0x170baf4) | `040140b9` `ldr w4,[x8]` | `mov w4,#PORT` |
| CC_Sync.php builder 2 | 0x10170e118 (0x170e118) | `040140b9` `ldr w4,[x8]` | `mov w4,#PORT` |

- Live: the format's only user is 0x10172dbd8: `snprintf(buf, 0x80, fmt,
  37, "connect", suffix)` (stub `_snprintf` 0x102272eac), then a
  `std::string` from `buf`. A format without `%` gives HOST.
- Sandbox: user 0x10172d9d4, `std::string` built through `strlen`
  (0x1016cd838), so unlike Android no length constant needs changing.
- Port: both builders (string `CC_Sync.php` 0x1027439de, refs 0x10170bad8,
  0x10170e100) load 443 from the constant at 0x102415080 and call the
  request constructor 0x1016e2a88 (`b 0x1016e2754`). The constructor
  sets https = `port == 443 && w5` (`cmp w22,#0x1bb` at 0x1016e2844), as
  on Android: any other port is plain http.
- **iOS App Transport Security** blocks plain http unless `Info.plist`
  allows it. The 14.0.1 IPA already does: `NSAppTransportSecurity` =
  `{'NSAllowsArbitraryLoads': True}` (Tom, `RealRacing3_14.0.1_ipa.store.ipa`,
  2026-11-03), so plain-http sync needs no `Info.plist` change.
- Not moved: the iOS literal `0037-connect.cloudcell.com` at
  0x102571565 (user 0x1001437fc; Android has the same literal at
  0x3a8447 and doesn't patch it either).

**sync v2: the server time request** (`rr3_ios_cc_local.py` v1.1,
2026-11-05, = Android `rr3_cc_local.py` sync v2, issue #197 there):

| What | Address (file offset) | Old | New |
|---|---|---|---|
| `/time` builder port | 0x1016e329c (0x16e329c) | `c41a40b9` `ldr w4,[x22,#0x18]` | `mov w4,#PORT` (the sync port) |

- `cc::ServerTimeManager` (0x1016f4180.., log strings at 0x102742df2:
  `ServerTimeManager.cpp`, "CC: Server time returned…", `X-Request-Start`)
  builds a `std::string` "time" (0x10256f258) and calls the builder
  0x1016e3234 at 0x1016f4254 (its **only** caller, same in i00 and i03).
- The builder takes the current environment's sync domain from the
  environment manager (vtable `+0x18`, `+0x40`: our HOST with `sync`) and
  its domain info (`+0xc0`, `+0x18`): port `[x22,#0x18]` (443), https flag
  `[x22,#0x1c]`, then jumps to the request constructor 0x1016e2754. As on
  Android, the port becomes the sync port, so https is off and the request
  goes to `http://HOST:PORT/time`. CC answers `/time` (GET and POST) with
  `X-Request-Start` since v5.14/v5.36.
- Why: without it the request goes to `https://HOST:443/time`, fails, and
  the server time is never "reliable"; the i03 test (2026-11-05) showed
  multiplayer needs it (the debug menu's Time reset was the workaround).
- On i03: only these 4 bytes change (md5 `81a72b92…` with v2);
  `--restore` gives back `ldr w4,[x22,#0x18]`. `check` reports v1 as
  `servers.example.org:62002` and v2 as `@v2=servers.example.org:62002`;
  the `patches` entry is `cc-local=sync@v2=HOST:PORT+…`.

**fallback:**

| What | Address (file offset) | Old | New |
|---|---|---|---|
| Fallback host | 0x102571288 (0x2571288) | `0037-assets.cloudcell.com` | FALLBACK_HOST, exactly 25 characters |

Copied as a fixed 25 bytes (`ldr q0,[x8]` / `ldur q0,[x8,#9]`, NUL at
+0x19, `mov w2,#0x19` at 0x10013f458), as on Android, so the host must be
exactly 25 characters. Port 443, https.

## 8. Part `tag` (= Android `rr3_build_tag.py`)

Settings and subsync 68 show `14.0.1 [BUILD]`; BUILD is the text of the
file `hbn` in the app, read by `GetBuildNoFromFile` (string
`ERROR: GetBuildNoFromFile(): Build number file empty?` 0x1025b1622).

- `GetBuildNoFromFile` 0x1005f3b50..0x1005f3c18 (0xc8 bytes): if `hbn`
  exists (flag 0x10329ab60, set once by 0x1005f3c18 from the initializer
  0x102267960), reads it (0x10092451c) and copies up to 0x80 bytes into
  the caller's buffer x1, NUL-terminated (`_memcpy` 0x1022725b8).
- Callers 0x1005f37b4 and 0x1005f3a2c (128-byte zeroed buffers) then
  `snprintf(obj+0x10 / obj+0x90, 0x80, "[%s]", buf)` (format 0x10258dd0a);
  an empty buffer takes the date fallback (`GetBuildNumString`). Same two
  callers as Android (0x12c1be0, 0x12c1e6c).

| Address (file offset) | Old | New |
|---|---|---|
| 0x1005f3b50 (0x5f3b50), 0x90 bytes | function start | `e00301aa` `mov x0,x1`; `61000010` `adr x1,0x1005f3b60`; `021080d2` `mov x2,#0x80`; `97fa7114` `b 0x1022725b8` (`_memcpy`), then TAG + NULs to 128 bytes |

TAG: 1..127 printable ASCII characters, no `;`. The rest of the function is
no longer reached; `hbn` isn't read.

**To the server:** subsync 68 carries the version line (as on Android).
The `User-Agent`: not found. Android's Cloudcell client sends the build
line as its User-Agent (`analysis/asset-download.md`); iOS's client is
Objective-C, and the binary has 22 users of the `User-Agent` NSString
(cfstring 0x102d13e60), most in ad SDKs. If iOS uses the system default,
the header is `RealRacing3/14.0.1 CFNetwork/… Darwin/…` without the tag.
To check on a test: the CC log's build label for the phone (`(ua)` = from
the User-Agent, `(68)` = from subsync 68).
Found 2026-11-13 (#741, `ios/analysis/ios-user-agent.md`): every
Cloudcell request goes through `cc::AppleHttpRequestWorker` 0x10172ed54,
which sets no User-Agent, so the system default is sent.

**Server:** `rr3_build_policy.py` v1.1 and `rr3_cc_blob.py` only
matched `PRR b[0-9]{2,}-…`. From `rr3_build_policy.py` v1.2, CC v5.33 and
MP v0.20 they match `PRR [bi][0-9]{2,}-…`, so `PRR i01-alpha` is read
from subsync 68 (and the User-Agent / MP hello, if they carry it). Then
devel adds `PRR i01-alpha` to `data/build-allowlist.txt`.

## 9. Parts `drive` and `laps`

**drive** (= `rr3_drive_cost.py`): the event's drive-point cost, Android
0xc68c88, is iOS **0x1000d4538** (18 callers). Found by its checks: global
`[0x103251fa8]` flags `+0x598` / `+0x599`, `[event+4] == 0xd`,
`[[event+0x130]+0x108]+0x30 == 8`, else 0; identical to Android's.

| Address (file offset) | Old | New |
|---|---|---|
| 0x1000d4538 (0xd4538) | `ffc300d1 f44f01a9` (`sub sp,sp,#0x30`; `stp x20,x19,[sp,#0x10]`) | `e0031f2a c0035fd6` (`mov w0,wzr`; `ret`) |

**laps** (= `rr3_tt_laps.py --laps N` / `reset`): the lap-timing tick,
Android 0x102ea04, is iOS **0x1004aa53c** (caller 0x1004d6ce8 passes
TimeTrialMode+0x1b0, as on Android). Same code with the timing object's
fields 0x20 lower (crossings `+0x134` vs `+0x154`, `+0x130` vs `+0x150`,
`+0x108` vs `+0x128`, `+0x78` vs `+0x98`, `+0x50` vs `+0x70`). Found by the
shape `tbnz w8,#31` followed by `mov w8,#2; str w8,[x19]` (state 2 =
finished).

| Mode | Address (file offset) | Old | New |
|---|---|---|---|
| 2/3/5/9/17/unlimited | 0x1004aa5b4 (0x4aa5b4) | `2802f837` `tbnz w8,#31,0x1004aa5f8` | `tbz w8,#k,0x1004aa5f8`, k = 0/1/2/3/4/30 (e.g. 9 laps: `28021836`) |
| reset | 0x1004aa5b4 | same | `23000014` `b 0x1004aa640` (start-of-timed-lap path, Android 0x102eb08) |

**`best`** (= Android `best` v4, the confirmed one). Every value the
Android cave uses, found on iOS:

| Android (x19 = timing = TT+0x1b0) | iOS | Where found |
|---|---|---|
| validity `[x19+0x44c]` (TT+0x5fc) | `[x19+0x42c]` (TT+0x5dc) | `cmn #1` checks at 0x1004d55dc, 0x1004d59a8; off-track writes 0 at 0x1004d55e8 |
| lap getter 0x102e5bc | 0x1004aa3bc (`[x0+0x7c]`, then 0x100029548 on `x0+0x88`) | next to the tick |
| game `[x19-0x28]` (TT+0x188) | same | finish handler `ldr x8,[x19,#0x188]` |
| event `[game+0x113a0]` | `[game+0x10680]` (`mov w9,#0x680; movk w9,#1,lsl #16`) | 0x1004d74a0..0x1004d74ac |
| records 0x152dc60 (`+0x9f0`), lookup 0x9bb760, best `[+8]` | 0x10075c75c (`+0x9f0`), 0x100ab75e8 (same code), `[+8]` | finish handler 0x1004d752c..0x1004d7544 |
| finish: `ldr x0,[x19,#0x60]` then `b 0x102eab8` | `mov w8,#2` then `b 0x1004aa5e0` | the tick (iOS sets the state first) |
| recorder `[x19+0x1d8]` (TT+0x318 ghost +0x70) | `[x19+0x1b8]` (TT+0x2f8 ghost +0x70) | `add x0,x19,#0x2f8` → 0x1004a1040 → `ldr x0,[x0,#0x70]` → recorder tick 0x1009925a0 |
| recording `+0x10`, node times `+0x17708`/`+0x17710` | same | recorder tick 0x1009927c4..0x1009927f4 |
| restart 0x102eb08 | 0x1004aa640 | the tick |

**`best` v3** (`rr3_ios_tt_laps.py` v1.1, 2026-11-06, = Android `best` v5,
issue #5, the default): one check first. When the timing object's **Watch
Replay flag** is set, the lap finishes as usual (`mov w8,#2 ; b
0x1004aa5e0`), so a replay plays once and ends; no lookup, no validity
change. The flag is `timing+0x13c` on iOS (Android `+0x15c`): the timing
constructor stores its 5th argument there (0x1004aa79c `strb w19,[x21,#0x13c]`
= Android 0x102ec58); its only caller passes `cmp w21,#1 ; cset w4,eq`
(0x1004d4a50, w21 the mode at TT+0x5d4, Android TT+0x5f4); the restart path
reads it (0x1004aa640 `ldrb w8,[x19,#0x13c]` = Android 0x102eb08). Android
v5 dropped v4's x21 save/restore to fit; on iOS the tick 0x1004aa538 saves
only x19, x20, d8, d9 (x21 is its caller's), but **x20** is saved by its
prologue, restored by every epilogue and used nowhere else, so v3 keeps the
lap time in w20 and uses no stack. Same hook and cave address; 40
instructions, **160 bytes** (v1/v2: 168), so `check` compares and `patch`
clears the cave over 168 bytes; `--best-version 2` writes v2 (i04's
bytes, checked). Mapped by a research agent (emulator: replay, invalid,
slower, tied, faster, no best, best 0; sp and x21 kept), every byte
re-read from the binary. **Not tested on an iPhone.**

Cave at **0x102341700** (file offset 0x2341700), 168 bytes, in the zero gap
of the r-x `__TEXT` segment between `__objc_stubs` (ends 0x1023416c0) and
`__const` (0x102342000): 2,368 zero bytes, in no section.

| Address (file offset) | Old | New |
|---|---|---|
| 0x1004aa5dc (0x4aa5dc) | `48008052` `mov w8,#2` | `495c7a14` `b 0x102341700` |
| 0x102341700 (0x2341700), 168 bytes | zeros | the cave below |

```
ldr  w9, [x19, #0x42c] ; cmn w9, #1 ; b.eq ok   ; invalid lap?
mov  w9, #-1 ; str w9, [x19, #0x42c] ; b clear  ; -> valid again, restart
ok:  str x21, [sp, #-0x10]!
mov  x0, x19 ; bl 0x1004aa3bc ; mov w21, w0     ; lap ms
ldur x8, [x19, #-0x28]                          ; game
mov  w9, #0x680 ; movk w9, #1, lsl #16    ; v1: #0x1680 (wrong)
ldr  x1, [x8, x9] ; cbz x1, fin                 ; event
add  x0, x8, #0x478 ; bl 0x10075c75c ; bl 0x100ab75e8
cbz  x0, fin ; ldr w9, [x0, #8]                 ; stored best
cmp  w9, #0 ; b.le fin ; cmp w21, w9 ; b.lt fin
ldr  x21, [sp], #0x10 ; b clear                 ; slower: restart
fin: ldr x21, [sp], #0x10 ; mov w8, #2 ; b 0x1004aa5e0
clear: ldr x8, [x19, #0x1b8] ; cbz x8, rst      ; recorder
ldr  x8, [x8, #0x10] ; cbz x8, rst              ; recording
add  x8, x8, #0x17, lsl #12 ; add x8, x8, #0x708
ldp  x9, x10, [x8] ; mov w11, #-1
loop: cmp x9, x10 ; b.hs rst ; str w11, [x9], #4 ; b loop
rst: b 0x1004aa640
```

**best@v2 (tool v1.8, 2026-11-04).** best@v1 (tool v1.5..v1.7, build
i01) had `mov w9,#0x1680`: the event offset `0x10680` misread as `0x11680`.
The cave then passed a wrong pointer to the map lookup, which read
memory through it: a hard crash at the first finish line (i01 test,
2026-11-04). v2 changes that one word at cave +0x2c (`09d08252` →
`09d08052`); everything else in the cave was re-checked against the game
code. `check` recognises v1 as `best@v1`.

x21 is saved because the iOS tick doesn't save it (it saves x19, x20, d8,
d9). The cave isn't in `tables/lib-code-caves.csv` (Android only).

## 10. Part `popup` (= `rr3_login_popup.py`)

Android 0xdcaba0 calls the logged-in check and skips the pop-up when it is
true. iOS has the same code at 0x10027cb2c..0x10027cb8c (strings
`GAMETEXT_LOG_IN_REQUIRED` 0x102582b24 at 0x10027cb8c and
`GAMETEXT_PLEASE_LOG_IN` 0x10256c2e0 at 0x10027cbc4), with the same checks
after it (`mov w1,#0x19`, the once-per-start flag 0x103290c90, event type
`0xd`).

| Address (file offset) | Old | New |
|---|---|---|
| 0x10027cb38 (0x27cb38) | `e00d0037` `tbnz w0,#0,0x10027ccf4` (after `bl 0x1003c752c`) | `6f000014` `b 0x10027ccf4` |

The logged-in check itself is untouched.

## 11. Part `name` (= `rr3_username.py` v5, partly)

Code: `ios/tools/asm/rr3_ios_username.s` (build line in the file), 748
bytes at **0x102341800** (file offset 0x2341800) in the same `__TEXT` gap
as `laps best` (its cave ends at 0x1023417a8). Calls: the docs getter
**0x1005e0884** (`NSSearchPathForDirectoriesInDomains(9 = Documents, user,
YES)`, cached, then `UTF8String`; the twin of the "Cache Directory" getter
0x1005e091c, both next to the strings at 0x1002496fc..0x100249788),
`_snprintf` 0x102272eac, `_fopen` 0x1022717e4, `_fwrite` 0x1022718b0,
`_fread` 0x102271820, `_fclose` 0x102271778, blob append **0x101726078**
`(blob, ptr, len)` (Android 0x1cbdd28; the string helper 0x1016c117c calls
it for length, then bytes).

| Site (file offset) | Old | New | Android |
|---|---|---|---|
| 0x100808ed4 (0x808ed4) | `080000b0 08a10191` `adrp/add x8` = promo handler 0x100809068 | `c8d900b0 08012091` = name_set 0x102341800 | 0x1516438 |
| 0x10080875c (0x80875c) | `27008052` `mov w7,#1` (password field) | `07008052` `mov w7,#0` | 0x151646c |
| 0x100808730 (0x808730) | `40ee00f0 00803f91` = `GAMETEXT_PROMO_ENTRY_HEADING` | `c0d900b0 00242b91` = our title (0x102341ac9) | 0x1516440/0x151644c |
| 0x10170c8bc (0x170c8bc) | `a00240f9` `ldr x0,[x21]` | `f6d33014` `b 0x102341894` (name_hdr) | 0x1d04b80 |
| 0x1016e6b88 (0x16e6b88) | `ff4301d1` `sub sp,sp,#0x50` | `596b3114` `b 0x1023418ec` (name_get) | 0x1caf450 |
| v2: 0x1008071d0 (0x8071d0) | `604601f9` `str x0,[x19,#0x288]` | `4cea6c94` `bl 0x102341b00` (show_btn) | 0x1518468 (Show) |
| v2: 0x102341b00 (0x2341b00) | 28 zero bytes | show_btn (`asm/rr3_ios_username_button.s`) | - |
| v4: 0x10080aed8 (0x80aed8) | `01008052` `mov w1,#0` | `21008052` `mov w1,#1` | 0x1518470 (`mov w1,#1`) |

- **v4, the button stays shown** (`rr3_ios_username.py` v1.3, 2026-11-06):
  the iOS `SettingsMenu.gui` has the button (id 1374796876, label
  `GAMETEXT_ENTER_PROMO_CODE` 1374796877) in `CLOUDCELL_ROW`, a horizontal
  flow between Load/Save and Download All, so Download All takes its place
  while it is hidden. The screen refresh 0x10080adf0 (called from
  0x10080b344 and tail-called from 0x10080b358) runs
  `ldr x0,[x19,#0x288]` ; `cbz` ; `mov w1,#0` ; `bl 0x100500d1c`
  (SetVisible(widget, on): bit 15 of `+0x1e8`, parent `+0x130`), the twin
  of Android 0x1518468..0x1518474, which passes 1. v4 writes 1 there.
  The other uses of `+0x288` are Android's two Hides (0x10080b494 when
  `[app+0x1c0] == 1`, 0x10080b5b0 when `[app+0x14a8] != -1`), kept. The
  click case 0x1008086fc checks `0x10016d020(obj, 0x1e)` before the popup,
  as Android does (0x1516420). v4 keeps v3's bytes (btn's Show at setup
  is now redundant, its label text still needed). **Not tested on an
  iPhone.**
- **v2, the Settings button** (`rr3_ios_username.py` v1.1, 2026-11-05):
  on i03 testers couldn't find ENTER RACING CODE. The Settings setup
  (0x1008071bc) finds the button (id 0x51f1bc4c, FindChild = screen vtable
  `+0x28`) and keeps it at screen `+0x288` (Android `+0x2a8`), but no iOS
  code reads that slot again. **Wrong (2026-11-06):** the screen refresh
  hides it at 0x10080aed8 (`mov w1,#0` before SetVisible 0x100500d1c;
  Android `mov w1,#1`), so this Show is undone; see
  `ios/analysis/ios-binary.md`, "Correction". Android shows it after the social row
  refresh, `0x1518468` `Show(+0x2a8, 1)` (0x10bd714), and hides it only
  when `[app+0x1c0] == 1` (0x151926c) or `[app+0x14a8] != -1`
  (0x1519390); the layout starts it hidden. iOS has no such code (likely
  removed for Apple's rule on code redemption), so it stays hidden.
  show_btn stores the widget as the replaced `str` did, then calls Show
  **0x100500a90** (the twin of Android 0x10bd3d8: `tbnz` bit 15 of `+0x1e8`
  (Android `+0x208`), parent at `+0x130` (Android `+0x150`); Hide is
  0x100500c50 = Android 0x10bd5f0; 0x100500f74 is a different flag,
  bit 16). The `blr x8` (FindChild) just before already clobbers the
  caller-saved registers and the setup saves x30 in its prologue, so the
  `bl` is safe. Not shown when the layout has no such widget (`cbz`). On
  i03, v2 changes 29 bytes; `--username-version 1` gives back i03's md5.
  Not tested: that the iOS `SettingsMenu.gui` has the button at all (if
  it doesn't, nothing changes) and where it sits.

- **Popup:** the ENTER RACING CODE case (event 0x51f1bc4c) is at
  0x1008086fc in the Settings screen's handler. The helper 0x100808ea4
  builds a heap `std::function` (vtable 0x102be6058) whose target is a
  member pointer {0x100809068, 0} bound to the screen; the handler is
  called as (screen, C string), as on Android (`cbz x1` / `ldrb w8,[x1]`
  at its start).
- **Header:** the writer appends the last device string with the helper
  0x1016c117c at 0x10170c8b8, then `ldr x0,[x21]` (Android `[x25]`) →
  vfunc `+0xa0` → vfunc `+0x18(blob)` = the auth block. x19 = blob, as on
  Android.
- **Own name:** `cc::social::MemberManager` vtable 0x102c5f0b0 (typeinfo
  name 0x102415298), slot 6 = 0x1016e6b88; same fields as Android
  (`[x0+0x10]`, `+0x584`, name at `+0x5a0`).
- **iOS differences in the code:** the path format is
  `"%s/leaderboard_username.dat"` (the Documents path has no trailing
  `/`); `_snprintf`'s variadic argument goes on the stack (Apple arm64);
  `name_get` builds the iOS libc++ short string (data at `+0`, size at
  `+0x17`; Android: size `<< 1` at `+0`, data at `+1`).
- **v3** (`rr3_ios_username.py` v1.2, 2026-11-06, = Android v3's `chk` +
  v4's `btn`): 244 bytes at **0x102b50310** (`ios/tools/asm/rr3_ios_username_v3.s`;
  research and code by agents, emulator-tested, reassembled and re-read by
  the coordinator).
  - **chk** (0x102b50310, 84 bytes). iOS has no Java keyboard: the text box
    is the ObjC class `iOSKeyboardInput`; its `updateLabelFromTextField:`
    (0x10038ef68, registered for EditingChanged) calls the check
    **0x10038f06c** (= Android 0xee94f4: display label popup+0x320, red
    `LBL_INVALID_USERNAME` popup+0x330 shown/hidden by 0x100500d1c, flags
    popup+0x390, `valid` in the global 0x103250b63). Hook **0x10038f1c4**
    `a85e4039` `ldrb w8,[x21,#0x17]` (the start of the empty/all-space
    test) → `53049f14` `b 0x102b50310`. Our popup is recognised by its
    callback: `[[popup+0x350]]` == 0x102be6058 (the `std::function` vtable
    written at 0x100808ecc..0x100808ed4) and `[[popup+0x350]+8]` == name_set
    0x102341800; then w20 = valid AND name_ok(text) and the game continues
    at 0x10038f498 (shows/hides the red line, stores `valid`). Other popups
    run the replaced `ldrb` and go back to 0x10038f1c8. x19 = popup, x21 =
    the text (iOS libc++ string, always NUL-terminated), x30 saved.
  - **btn** (0x102b50364, 160 bytes) replaces v2's 28-byte show_btn (zeroed
    in v3): 0x1008071d0 → `65248d94` `bl 0x102b50364`. It stores and Shows
    the button as v2 did, then finds the label child 0x51f1bc4d through
    the screen's FindChild (vtable `+0x28` = 0x1004ff888, `(screen, id,
    0, 0)` like the game's own lookup), casts it with `___dynamic_cast`
    (0x102271004) from `12GuiComponent` 0x102bbf3b0 to `8GuiLabel`
    0x102bc33a8, assigns the title (0x102341ac9) to a string
    (`basic_string::assign(const char*)` 0x102270998), calls SetText
    **0x100522cc0** (label, string, format bytes `+0x220..+0x222`), and
    frees the string if SetText left it (`operator delete` 0x102270f08).
    forceUppercase is label `+0x2ba`.
  - Differences from Android: the red line appears after the first edit
    (iOS runs the check at open only when there is starting text); there
    is no Back key, and the popup's BTN_BACK (0x100390560) calls our
    callback with NULL, so the old name is kept. Unknown from the
    executable: whether the iOS `SettingsMenu.gui` has the button and its
    label (without the label btn only shows the button), the label's case
    and fit, and the red line's text (`TextEntryPopup.gui`).
  - Tests: `ios/tools/tests/rr3_ios_username_test.py` (versions, switching),
    `rr3_ios_username_v3_test.py` (unicorn: chk 108 runs incl. other popups,
    btn 6 runs; with the i00 path it also runs the game's real check 27
    times). On i04 `--username-version 2` gives back i04's md5. **Not
    tested on an iPhone.**
- **Not ported before v3:** v3's live check (`chk`, the red "Invalid username" line;
  the popup's input check wasn't found on iOS, its loop is compiled
  differently; `name_set` still refuses a bad name, so it is only the live
  hint that's missing) and v4's Settings button label. The Race Teams
  popup's password flag (Android v3, a Java keyboard quirk, #110) doesn't
  apply to iOS.
- **Assumed, not checked on iOS:** that the text lookup 0x1000662cc
  returns a string that is not a key as it is (true on Android).
- The file: `<app>/Documents/leaderboard_username.dat`, the same 28 bytes
  as Android, so `tools/rr3_username.py show` / `write` work on it.

## 13. Multiplayer: `rr3_ios_omp.py` (= Android `rr3_omp.py`, 2026-11-05)

Parts `nosocial`, `host` (with the port), `stock` (2026-11-06, = Android
`stock` v2) and `nolevel`.

**nosocial.** The social check is 0x1001447d0 (Android 0xcd8578; on iOS
it also asks Game Center). Its three OMP callers branch to the "Please log
in to a social network" pop-up:

| Site (file offset) | Old | New | Android | Pop-up |
|---|---|---|---|---|
| 0x1003d2fc8 (0x3d2fc8) | `60000037` `tbnz w0,#0,0x1003d2fd4` | `03000014` `b 0x1003d2fd4` | 0xf37448 | 0x1003d305c (`GAMETEXT_OMP_SOCIAL_MEDIA_NOT_AUTHENTICATED`) |
| 0x100796268 (0x796268) | `e00c0036` `tbz w0,#0,0x100796404` | `1f2003d5` `nop` | 0x149ae2c | 0x100796404 (same text) |
| 0x1007c3270 (0x7c3270) | `80060036` `tbz w0,#0,0x1007c3340` | `1f2003d5` `nop` | 0x14ca1bc | 0x1007c3340 (`GAMETEXT_OMP_SOCIAL_MEDIA_GC_NOT_AUTHENTICATED`, iOS only) |

Found from the two references to the NOT_AUTHENTICATED key (0x102592876)
and the GC variant (0x1025d169a, one reference); the callers of
0x1001447d0 are listed with the instruction after each call.

**host.** Strings `0037-mp6` / `0037-mp3` / `be01prr3mp01.cloudcell.com`,
`159.153.46.7`, `159.153.46.8` at 0x1025e95c5..0x1025e9627. Two 6-entry
tables of plain pointers (dyld rebases them) at 0x102bf9ab0 (normal) and
0x102bf9ae0 (China), the same layout as Android's, read only at 0x1009a9334
/ 0x1009a9348. All twelve become 0x1025e95f3 (`be01prr3mp01…`, 26
characters + NUL; the next string starts 27 bytes later), which becomes
HOST. Port `mov wN,#0xea60` (60000):

| Site (file offset) | Old | Use | Android |
|---|---|---|---|
| 0x1009a625c (0x9a625c) | `034c9d52` `mov w3,#0xea60` | connect by IPv4 (`mov w1,#2` before) | 0xbb0f88 |
| 0x1009a630c (0x9a630c) | `024c9d52` `mov w2,#0xea60` | connect by name | 0xbb1020 |
| 0x1009a8e10 (0x9a8e10) | `084c9d52` `mov w8,#0xea60` | `snprintf(buf, 0x20, "%d", port)` for the address lookup | 0xbb4504 |

New: `mov wN,#PORT` (`0x52800000 | PORT << 5 | N`). The game server port
comes from our master server's list, as on Android.

**stock** (`rr3_ios_omp.py` v1.1, = Android `stock` v2, issues #227,
#325; only with `--parts`): OMP and WTT/TTC races use stock cars (upgrade
levels 0, default tuning); the car, the garage and the save are never
written.

| Android | iOS | How found |
|---|---|---|
| record fill 0x1311b30, hook 0x1311b84 `bl 0x1551688`, 0x1311b88 `ldr x8,[x20]`, 0x1311b8c `ldr x21,[x8,#0x10]` | **0x100ad01e8**, **0x100ad0230** `bl 0x1007830d0` (`a8cbf297`), **0x100ad0234** (`880240f9`), **0x100ad0238** (`150940f9`) | the same words `add x0,x0,#0x348 ; add x1,x8,#0x20 ; bl ; ldr x8,[x20] ; ldr x21,[x8,#0x10] ; cbz x21` |
| upgrade copy 0x1551688 | **0x1007830d0** | the hook's `bl` |
| upgrade reset 0x155354c (Remove Upgrades) | **0x10078462c** | identical leaf: zero the arrays at `+0x30/+0x38/+0x40/+0x48` for `+0x50` areas, then `str wzr,[x0,#0x60]`, `strb wzr,[x0,#0x20]` |
| OMP state `[[GOT 0x1f6dac0]]+0x4cc` | **`[0x103250cf0]+0x4cc`** | the OMP event screen loads 0x103250cf0 where Android loads that GOT (0x10079626c vs 0x149ae30); its callees 0x10044e834 / 0x10045b064 (= 0xf747bc / 0xf81f18) use the same offsets `+0x1cc`, `+0x4c8`, `+0x6c0`; 25 stores to `+0x4cc` |
| game `[[GOT 0x1f6d5d8]]` | **`[0x103251e60]`** | 0x1004a419c `adrp/add x21` then `ldr x8,[x21]` |
| game mode `game+0x10d88` | **`game+0x10070`** | **not** the event's shift (`-0xd20` would give 0x10068, never read): the "Event Name" / "Result Achieved" code reads `[game+0x113a0]` and `[game+0x10d88]+0x30` on Android (0x102790c..), `[game+0x10680]` and `[game+0x10070]+0x30` on iOS (0x1004a4340..); 0x10070 is iOS's second most used game offset (197 builds; Android 0x10d88: 208) |
| event `game+0x113a0` | `game+0x10680` | as `tt-laps` |
| stream `[[event+0x130]+0x108]+0x10` | same | the callers of 0x1000eb7cc (e.g. 0x1004d8f2c..0x1004d8f54) |
| competition test 0xc4080c | **0x1000eb7cc** | the same lookup, records of 0x108 bytes (`/0x108` by multiplying with 0x0f83e0f83e0f83e1), `cmp w8,#2 ; cset w0,eq`; keeps x19/x20 |

Cave **0x102341d00**, 144 bytes (`ios/tools/asm/rr3_ios_omp_stock.s`), after
`debug-menu` `settings` (ends 0x102341ce4). Same logic as Android v2:
copy, then stock when the OMP state is 3..8, or when a game mode runs and
the event's stream is a competition LTS; else the two moved instructions.
The hook word is `b4c66194` (`bl 0x102341d00`), the two loads become `nop`.
On i04: 137 bytes change; `--restore` gives back i04's md5. Emulator test:
`ios/tools/tests/rr3_ios_omp_stock_test.py` (unicorn). **Not tested on an
iPhone** (Android v1 was confirmed in OMP on 2026-11-04; v2's WTT/TTC case
is untested on Android too).

**nolevel.** The OMP card at 0x1001bc120..: `ldr w21,[x8,#0x574]` (unlock
level), player level via `game+0x478` → 0x10075bdd8 → 0x100136c5c, `cmp`,
then **0x1001bc140** `aa010054` `b.ge 0x1001bc174` → `0d000014`
`b 0x1001bc174` (Android 0xa99cac). Below the level the original code
allocates the locked landing page (`OnlineMultiPlayerLandingPage.xml`).
The other `+0x574` compare (0x1009ea640.., `b.lt`) is the "unlocked" pop-up,
not changed (as on Android).

Checked on the real binary: all three parts with `--mp-host
servers.example.org --mp-port 62000` on top of the full build
(`898f6f62…`) give `fb44c838cfe81e2db1cae5863700d186`; every table entry
points to the host, the next string is intact, the ports read 62000;
`--restore` gives back `898f6f62…`.

## 14. What an iPhone sends in the request header (2026-11-05, static)

The header writer 0x10170c600.. builds six (type, string) entries, then
three plain strings; most come from `cc::DeviceInfo` (vtable 0x102c640d0,
typeinfo `N2cc10DeviceInfoE`):

| Entry | Source | Value on an iPhone |
|---|---|---|
| first string | DeviceInfo `+0x30` (0x10172bbbc) | MAC of `en0`: `02:00:00:00:00:00` (iOS hides it), the field Android's signature dex replaces |
| type 1 | DeviceInfo `+0x28` (0x10172bb0c) | **`identifierForVendor`** (`UIDevice`), as a UUID string, cached |
| type 3 | DeviceInfo `+0x40` (0x10172be04) | advertising id (`ASIdentifierManager`), UUID; all zeros when tracking is denied |
| type 6, type 5 | `[cloudcell+0x58]+0xa8`, `+0x90` | Cloudcell's stored strings (on Android the Synergy id is one of them); filled at run time, not known statically |
| type 4 | DeviceInfo `+0x88` (0x10172c284) | a cached string, not decoded |
| then | DeviceInfo `+0x58`, `+0x78` (`hw.machine`), `+0x80` (`systemVersion`) | platform, model (e.g. `iPhone14,2`), iOS version |

Our server keys a player by a 16-hex-digit Android id, else an 8–20 digit
Synergy id (`rr3_cc_server.player_key`), else (**CC v5.46**) the IDFV.
The IDFV is stable for the app on one device while its signing team stays
the same (a re-sign with another Apple ID, or deleting every app of that
team, changes it).

The layout, from the writer (0x10170c7d8 builds the 6 entries; 0x10170c800
writes their count with 0x101726078, then per entry `u32 type`
(0x10170c840) and the string (0x1016c117c: u32 length + bytes); then
0x10170c878.. the three plain strings): `06000000`, `01000000 24000000
<IDFV, 36 chars>`, `03000000 24000000 <ad id>`, … Before v5.46 CC's
header parser read `01000000` as a 1-byte string (`$`, the first byte of
`24000000`) and lost the IDFV: the i03 test's shapes `text22 text1 text3
text10 text6 text10 text34`. `rr3_cc_blob.header()` (CC v5.46) reads typed
entries (`typed_at()`; the count before the first entry is skipped) and
returns the type-1 UUID as `idfv`.

## 15. Store: iOS-only checks (2026-11-05, static)

No `canMakePayments` call in the binary. `restoreCompletedTransactions`
has one caller (0x100011be0, the store's Restore path, user action only).
`addTransactionObserver:` is called at start-up (0x10000fe3c and two SDKs);
registering an observer shows nothing by itself. NimbleMTX's own catalog
request (`refreshAvailableCatalogItems`) may still run and fail quietly;
the patched store uses the static product list either way. Nothing
blocking found; the iPhone test decides.

## 16. The ipa.store injection: `rr3_ios_noinject.py` (2026-11-05)

**Found after the i02 test**: the game never reached CC, although the
iPhone's browser did. The base executable (`i00`, from an ipa.store IPA)
loads two libraries that are not RR3's, as its last two load commands,
after `LC_CODE_SIGNATURE` (an injector's append):

| # | File offset | Size | Path |
|---|---|---|---|
| 125 | 0x3340 | 72 | `@executable_path/Frameworks/AppData.dylib` |
| 126 | 0x3388 | 80 | `@executable_path/Frameworks/iPASTORERR3Fix.dylib` |

Header: ncmds 127, sizeofcmds 0x33b8; zeros after the last command (0x33d8)
up to `__text` (0x4000).

What they do (their symbols and strings, extracted from the IPA by Tom,
2026-11-05):

- **`iPASTORERR3Fix.dylib`** (249,264 bytes, md5 `9b21a437…`): category
  `NSURLSession(CRBypass)` swizzles `sessionWithConfiguration:…` and
  `defaultSessionConfiguration` / `ephemeralSessionConfiguration`; an
  `NSURLProtocol` subclass (`LocalServerManager`, `shouldHandleRequest:`)
  with `RR3IsCloudcellHost`, `RR3ShouldInterceptCloudcellRequest`,
  `RR3IsCloudcellTimeRequest`, `RR3DeliverCloudcellOKResponse`
  (`RR3CloudcellOKResponseBody`), `RR3DeliverCannotConnectToHostError`,
  `kRR3CloudcellProxiedKey`, strings `.cloudcell.com`, `https://ipa.store`.
  So it **answers the game's Cloudcell requests on the phone** (a canned
  OK, or "cannot connect"): how the ipa.store build runs without EA, and
  why our patched syncs never left the phone. The `-1004` of the first test
  (`ios/analysis/ios-binary.md`) is likely its fake error.
- **`AppData.dylib`** (731,720 bytes, md5 `d6869ce3…`): `AppDataPlugin`
  with its own `NSURLSession` download task, zip/unzip, a document picker
  and a gesture window (`SwizzleRootViewController`): an in-app
  download/import helper. It doesn't touch the game's requests.

**The tool** drops the chosen commands, keeps the others in order, lowers
ncmds and sizeofcmds, and zeroes the freed bytes. Default part:
`ipastore-fix` only; `appdata` is optional. `--restore` writes the
original commands back. On i02 (`1deb8213…`), `ipastore-fix` gives
`fdb4d62ff9c86689effb2ef8739a6496`: `llvm-objdump` lists only
`AppData.dylib` from `@executable_path`, and `--restore` gives back
`1deb8213…`.

**Untested:** whether the game needs anything else from the fix to start
(its own bypasses beyond Cloudcell). With `sync` patched, our CC answers
what the fake did, as on Android. A tester may delete
`Frameworks/iPASTORERR3Fix.dylib` too; nothing loads it after the patch.

## 12. Results

- Default parts (`cdn,menu,race`) on the original with `--cdn-host
  cdn-assets-01.example.org`: md5 `bbb6b8e081039b4af4d1605b4db3afb9`.
- With `store` too: md5 `8c64ea5764ba535904e95f8eafa809a5`.
- All six parts (`--host servers.example.org --port 62002 --fallback-host
  cdn-assets-01.example.org`, CDN as above): md5
  `13a4ccdcab0b38b23cdc05b34c749cb4`.
- `cdn,menu,race,sync,fallback,tag` (same hosts, `--tag "PRR i01-alpha"`,
  no store): md5 `8a5c530a967a3ba9190b5110a2f8d3f0`.
- All nine parts (as above, plus `store`, `drive`, `--laps 9`): md5
  `5de13735221d00f89b4ced4260186d8b`.
- All ten parts (as above, plus `popup`): md5
  `8ecfdc2df93efeacb0edab6947facd61`.
- The same with `--laps best` instead of `9`: md5
  `abe3bd62b90e4ab11ba53365e1d003a2`.
- All eleven parts (`--laps best`, plus `name`): md5
  `630b702d7d15c2461cc498eee806545c`.
- `--restore` gives back md5 `07616e0d167ff131019fb0cb305e37e5`.
- Split tools (2026-11-04): the eight tools in turn, as
  `ios/tools/README.md` "A full build", give md5
  `898f6f62ebe3c8d66a1f7713cb02aa96`, byte for byte the old tool's output
  with every part and `best@v2`. After the first three (cc-local,
  debug-menu, store) it is `13a4ccdc…`, the six-part md5 above.
- Tests: `ios/tools/tests/rr3_ios_*_test.py`, one per tool (synthetic file).

## 17. Part `settings` of `rr3_ios_debug_menu.py` (= Android `settings` v4, 2026-11-05)

Why: on i03 multiplayer worked only after the debug menu's Time was set so
the game's time counts as reliable (iOS dev, 2026-11-05), and that was lost
at every start. As on Android (issue #195), **Time > Override Server Time
YES** makes the game's time the phone's clock plus the offset. The part
keeps it (YES unless the player saved NO), AI Skill and the Debug Race
Selector toggle in our own file `<app>/Documents/debug_menu_settings.dat`,
Android's 20-byte format (`"RRDM"`, version 3, AI Skill, Race Selector,
Override Server Time). `cc-local` `sync@v2` also moves `/time` to our
server; with both, the time is reliable either way.

| Android | iOS | What |
|---|---|---|
| 0xbd3b68 / `ret` 0xbd3b74 | **0x1000b7c18** / `ret` **0x1000b7c20** | AI Skill setter (`adrp x8` ; `str w0,[x8,#0x180]` = 0x1031d1180, start value -1); only caller the button handler 0x1002ba300; getter 0x1000b7c24 (3 callers incl. the label "AI Skill: [0]" 0x1002fc7f4) |
| 0xa685c4, `bl 0xe32728` at 0xa685e8 | **0x1002ba314**, `bl 0x1002ec014` at **0x1002ba330** | Debug Race Selector toggle (byte **0x103250884**, the byte the `race` part's notes name) |
| 0xa68848, `b 0xe32728` at 0xa6885c | **0x1002ba568**, `b 0x1002ec014` at **0x1002ba57c** | Override Server Time toggle (no frame; byte **0x103252c60**, registered as "Override Server Time" at 0x1007469e8, "Server Time Offset" at +4; the next handler 0x1002ba580 is Force Unreliable, byte +1) |
| 0x12f1130, last `ret` 0x12f1c0c | **0x1006f80f8**, last `ret` **0x1006f8b68** | profile load/save (keys `quickRaceOpponentsEnabled` … `m_ThirdPartyMarketingState`, the same list); ends `bl 0x10016cd68` ; `mov w0,#1` ; `ret` like Android; callers 0x100646248, 0x100649090 |
| 0xe32728 | **0x1002ec014** | cheat menu refresh (43 toggle handlers `ldrb`/`eor #1`/`strb` then jump to it) |

| Address (file offset) | Old | New |
|---|---|---|
| 0x1000b7c20 (0xb7c20) | `c0035fd6` `ret` | `c8278a14` `b 0x102341b40` (settings_save) |
| 0x1002ba330 (0x2ba330) | `39c70094` `bl 0x1002ec014` | `5d1e8294` `bl 0x102341ca4` (toggle_saved) |
| 0x1002ba57c (0x2ba57c) | `a6c60014` `b 0x1002ec014` | `ca1d8214` `b 0x102341ca4` (toggle_saved) |
| 0x1006f8b68 (0x6f8b68) | `c0035fd6` `ret` | `07247114` `b 0x102341b84` (settings_load) |
| 0x102341b40 (0x2341b40) | 420 zero bytes | `asm/rr3_ios_debug_menu_settings.s` |

- Same logic as Android v4: `settings_load` fills the record with the
  current values and Override Server Time 1, reads the file over it, and
  sets the three bytes only with the right magic (Override Server Time is
  set either way: YES with a wrong magic); a saved Dead (-2) loads as None;
  values other than 0/1 read as 1. `toggle_saved` keeps `x0` (the cheat
  screen) and `x30`, writes the file and jumps to the refresh.
- iOS differences: values reached by `adrp`/`add` (no GOT); the Documents
  getter 0x1005e0884 returns no trailing `/`, so the format is
  `%s/debug_menu_settings.dat`; `_snprintf`'s variadic argument is stored
  at `[sp]`, so `open_file` keeps x29/x30 at the top of its frame (`[sp]`
  would overwrite a saved x29, the bug username's first draft had);
  fopen modes `wb`/`rb` are in the cave.
- On i03: 374 bytes change; `--restore` gives back i03's md5.
- Test: `ios/tools/tests/rr3_ios_debug_menu_settings_test.py` (unicorn)
  runs the four original snippets with the hooks: no file, each toggle,
  the setter, restarts, saved NO/YES, Dead, short/wrong files, the
  `[sp]` variadic argument, callee-saved registers and sp.
- Not tested on an iPhone; assumed as on Android: the profile load comes
  before the game first reads the bytes (the OMP cards, the Sigma button).

## 18. `rr3_ios_wtt.py` (= Android `rr3_wtt.py` v2, 2026-11-06)

`wtt@v1`. Since v1.1 (2026-11-25) the tool writes `wtt@v2` (WTT only,
section 61) by default; `--version 1` writes this one.

Moves EA's limited-time series to new dates while the records load:
Weekly Time Trials (`--start`, a Tuesday), plain LTS and TTC
(`--lts-start`), Seasons LTS (`--round-start`); all default 2026-11-17.
Same shifts, cutoffs and date rules as Android (the tool imports
`tools/rr3_wtt.py` for them). Records after EA's last (ours, from our
`events.dat`) are kept as written. On iOS the game still needs our data
files, which iPhones don't download yet (#401).

**The parser.** LTS parser **0x1000df704** (= Android 0xc32f70): its strings
"Loaded an LTS which has an undefined sub type", "series index %d is out
of range" and "is not a limited time series" are used only there; fields
are read in Android's order; only caller 0x100027018 (= Android 0xc76610,
the same arguments). Records: 0x108 bytes, WTT flag `+0x70`, round string
`+0xc0`, window start `+0` / end `+8` / lead start `+0x10`, as on Android.

**Hook.** **0x1000dfa58** (file 0xdfa58) `6b0219cb` `sub x11, x19, x25`
(the lead time; = Android 0xc33358 `sub x19, x24, x21`) → `d2888994`
`bl 0x102341da0`. Every field is read by then; both window stores
(0x1000dfa68 fast, 0x1000dfc08 grow) follow it, and no path reaches them
around it.

| Value | Android | iOS at the hook | Proof |
|---|---|---|---|
| sub type | w28 | **w27** | `ldr w27,[sp,#0x68]` at 0x1000df8a4, clamped at 0x1000df8d8 |
| start | x24 | **x19** | `ldrsw x19` at 0x1000df8f0, stored at window +0 |
| end | `[sp+0x90]` | **`[sp+0x58]`** | `str` at 0x1000df90c, read at both stores |
| lead | x21 | **x25** | `ldrsw x25` at 0x1000df93c |
| WTT flag | `[sp+0xa4]` | **`[sp+0x4c]`** | `str w8,[sp,#0x4c]` at 0x1000df9b4 |
| round (field 17) | string `[x29-0xd0]` | **string `[sp+0x1a0]`** | built at 0x1000dfa0c, copied to record `+0xc0` at 0x1000dfd68.. |

iOS libc++ string: size byte at `+0x17` (bit 7 = long, size at `+8`), so
"has a round" is `ldrsb w8,[sp,#0x1b7] ; tbz w8,#31 ; ldr x8,[sp,#0x1a8] ;
cbz x8` (the parser makes the same test at 0x1000df964 and 0x1000dfd68).
Free at the hook: x8, x9 (reloaded at 0x1000dfa5c), x10 (written before
read), x12–x17 (unused); x11 is the replaced instruction's output; x30 is
saved in the prologue.

**Cave** **0x102341da0**, 124 bytes (`ios/tools/asm/rr3_ios_wtt.s`), after
`omp` `stock`: Android's v2 logic (33 instructions there, 31 here: no
`lsr` for the size). The five date constants are `movz`/`movk` pairs at
words 8–9 (SHIFT_WTT), 10–11 (CUTOFF_WTT), 17–18 (SHIFT_ROUND), 20–21
(SHIFT_LTS), 22–23 (CUTOFF_LTS); `check` reads them back. `patches` entry
`wtt=2026-11-17+lts=2026-11-17+rounds=2026-11-17`. On i04: 111 bytes
change; `--restore` gives back i04's md5. Test
`ios/tools/tests/rr3_ios_wtt_test.py`: round trip and dates, plus the 12
emulator cases of the research (only x8–x11, x19 and `[sp+0x58]` change).
Mapping by a research agent (2026-11-06), every byte re-read from the
binary. **Not tested on an iPhone.** Not mapped: the later readers of the
window (live check, "ends in" timer), which read the stored window as on
Android.

## 19. `rr3_ios_discount_popup.py` (= Android `rr3_discount_popup.py`, 2026-11-06)

The main menu crash at driver level 4 (issue #234) is on iOS too. The
upgrade discount pop-up's update **0x100b4abf0** (= Android 0x1528f64;
`data/upgrade_discount_popups.dat.nct` is loaded by 0x100b4a4b8, whose
first call is the Seasons-unlock gate 0x100ab06bc = Android 0x9adc3c)
asks ChampionshipData (lookup **0x100aad708**, the same code as Android
0x9a8cac, null when the championship is missing) and reads start `+0x50`
and duration `+0x58` at **0x100b4ac70** with no null check.

The fix is Android's (no championship = offer expired, `+0xb = 1`), in
place, 9 words, with other freed slots: on iOS `mov w20,w20` is needed
(x20 comes from `mov x20,x0`) and there is no `ldr x9`/`mov x0,x9` pair.
`add x8,#0xc58` + `ldr x0,[x8]` become `ldr x0,[x8,#0xc58]` (the time
function 0x100745b04 doesn't read x8 first), and `mov x20,x0` +
`mov w20,w20` become `mov w20,w0`. w22 holds the result: saved by the
prologue, next written at 0x100b4ad48. Nothing branches into
0x100b4ac30..0x100b4ac8c.

| Address (file offset) | Old | New |
|---|---|---|
| 0x100b4ac34 (0xb4ac34) | `08613191` `add x8,x8,#0xc58` | `002d46f9` `ldr x0,[x8,#0xc58]` |
| 0x100b4ac38 (0xb4ac38) | `000140f9` `ldr x0,[x8]` | `36008052` `mov w22,#1` |
| 0x100b4ac44 (0xb4ac44) | `f40300aa` `mov x20,x0` | `f403002a` `mov w20,w0` |
| 0x100b4ac70 (0xb4ac70) | `082840f9` `ldr x8,[x0,#0x50]` | `c00000b4` `cbz x0,0x100b4ac88` |
| 0x100b4ac74 (0xb4ac74) | `095880b9` `ldrsw x9,[x0,#0x58]` | `082840f9` `ldr x8,[x0,#0x50]` |
| 0x100b4ac78 (0xb4ac78) | `0801098b` `add x8,x8,x9` | `095880b9` `ldrsw x9,[x0,#0x58]` |
| 0x100b4ac7c (0xb4ac7c) | `f403142a` `mov w20,w20` | `0801098b` `add x8,x8,x9` |
| 0x100b4ac84 (0xb4ac84) | `e8c79f1a` `cset w8,le` | `f6c79f1a` `cset w22,le` |
| 0x100b4ac88 (0xb4ac88) | `682e0039` `strb w8,[x19,#0xb]` | `762e0039` `strb w22,[x19,#0xb]` |

Mapped by a research agent (emulator: with a championship the expired
byte, x20 and x8 are as before, before, at and after the end; without one
the original faults at 0x100b4ac70 and the patch sets `+0xb = 1`); every
word re-read from the binary. On i04: 27 bytes change; `--restore` gives
back i04's md5. **Not tested on an iPhone**; whether players reach it
depends on the championship data, as on Android (#287).

## 20. `rr3_ios_debug_menu.py` parts `nosales`, `noskillcalc`, `modes` (v1.2, 2026-11-06)

The iOS twins of Android `rr3_debug_menu.py` parts `nosales`, `noskillcalc`
and `modes` (issue #40). Mapped by a research agent, every word re-read
from the binary. **Not tested on an iPhone.**

**nosales.** The menu builder makes the same 19 Setup calls in Android's
order; SetupSaleCheats **0x1002e8af4** is the only code that references
the three Sales labels (it builds the `Sales|` prefix inline) and the last
call before the macro buttons (0x1002e8e10). **0x1002e0cf0** `811f0094`
`bl 0x1002e8af4` → `1f2003d5` `nop`: only the 3 Sales entries go (the macro
buttons' indexes move by 3, as on Android). The function becomes
unreachable: 0x1002e8af4..0x1002e8e10, 796 bytes, no other branch and no
pointer to it, no landing pads; a possible cave for later (`settings`
doesn't need it on iOS).

**noskillcalc.** The skill manager constructor **0x100a27c80** (single
caller, the guard thunk 0x10226acb0 of the getter 0x100a25da4) stores
0x101 at `+4`, i.e. the Skill Calculation byte `+5` = 1 (the "Skill
Calculation %s" log reads it, the post-race `[SKILL]` update at
0x1003e90dc is guarded by it, the menu toggle 0x1002c2020 is its only
other writer). **0x100a27cc4** `28208052` `mov w8,#0x101` → `28008052`
`mov w8,#1`. iOS skips the update when the byte is not 1 (Android: when 0);
with 0 both skip.

**modes.** Hot Laps (11, crashes) and Online Multiplayer Tournament (12)
leave the Debug Race Selector. The mode table (31 ints) is read-only on
iOS (`__TEXT,__const` 0x1023bf440, the same values as Android's), and iOS
also has an **inverse table** (mode → index, 31 ints at 0x1023bf5f8) that
indexOf **0x100a6006c** reads (Android searches the main table), so it is
patched too.

| What | Address | Change |
|---|---|---|
| mode table slots 12..30 | 0x1023bf470 (76 bytes) | 11, 12 out, the rest moved up, 16 twice at the end (as Android) |
| inverse table | 0x1023bf5f8 (124 bytes) | 11, 12 → -1; every other mode → its first index in the new table's 29 rows (the test recomputes it) |
| ImGui combo | 0x100a61a78 | `5f7f00f1` → `5f7700f1` `cmp x26,#0x1d` |
| selector rows | 0x10024afbc / 0x10024afc4 / 0x10024afd8 / 0x10024afe0 | `cmp x10,#0x1c` / `mov w8,#0x1d` / `cmp x9,#0x488` / `add x22,x8,#0x488` (29 × 0x28 instead of 31) |
| fill loop | 0x10024b024..0x10024b060 (16 words) | indexOf first, `tbnz w0,#31,0x10024b018` skips a removed mode before any string is made; `stp x21,xzr,[sp,#0x20]` stores the mode and the zero the original stored separately (x21 is set with 32-bit ops, so its upper half is 0; the 4 pad bytes at sp+0x24 now become 0) |
| cfg loader | 0x100a5fc78 (in 0x100a5fa60, the only reference to `/DebugRaceSelect.2.cfg`) | `c0466094` `bl _fclose` → `6a886394` `bl 0x102341e20` |
| clamp | 0x102341e20, 20 bytes (`ios/tools/asm/rr3_ios_debug_menu_modes.s`) | `[cfg+0xc]` (the saved mode index) ≥ 29 unsigned → 0, then `b _fclose` |

The clamp lives in the `__TEXT` gap (after `wtt`), so `modes` doesn't need
`nosales`. On i04, the three parts plus `race-laps` change 133 bytes;
`--restore` gives back i04's md5.

## 21. `rr3_ios_race_laps.py` (= Android `rr3_race_laps.py`, 2026-11-06)

Race Selector laps up to 99. SetRaceLapCount **0x10007b408** holds the only
reference to "The lap count, %d, is too large" (game_share.cpp:2773 on both
platforms; 3 callers on each). iOS keeps the logged and the clamped value
in one register (w20), so it needs two clamp sites where Android has
three. The slider is set up in the DebugRaceSelectScreen setup: of the 8
`mov #0x4e48` (widget 20040) it is the only one followed by `mov #10`;
SetRange 0x10054b5c4 and GetValue 0x10054beac match Android's; the value
goes to screen `+0x278` (the cfg's `+0x10`), read by race start at
0x100a60948 (= Android 0x9f5b08).

| Address (file offset) | Old | New |
|---|---|---|
| 0x10024af30 (0x24af30) | `42018052` `mov w2,#10` | `620c8052` `mov w2,#99` |
| 0x10007b424 (0x7b424) | `3f540071` `cmp w1,#0x15` | `3f900171` `cmp w1,#0x64` |
| 0x10007b42c (0x7b42c) | `94028052` `mov w20,#0x14` | `740c8052` `mov w20,#0x63` |

Mapped by a research agent, every word re-read from the binary. **Not
tested on an iPhone.**

## 22. `rr3_ios_friends_mail.py` (= Android `rr3_friends_mail.py`, 2026-11-06)

Keeps "someone beat your time" mail for every event (issue #163). The mail
reader **0x100624c04** (its sender, just before it, sends subsync 10459
with `mov w2,#0x28db` and builds a callback holding 0x100624c04) keeps a
mail only when the event has an entry in RacerManager's friends map
(**RM+0x100**, Android `+0xf8`; the reader sets `x22 = x19+0x100` and keeps
it at `[sp,#8]`) or a `res_<event>.pld` file (loader **0x100624728**, the
only user of `res_%d.pld`, 7 callers as on Android). As on Android, the
reader's own lookup is skipped and the map getter **0x100620284**(RM,
event, create = 1) (= Android 0x1351d90: the same body; it uses the map at
`x0+0x100`; every path returns entry+0x28) is called instead of the
loader.

| Address (file offset) | Old | New |
|---|---|---|
| 0x100624cfc (0x624cfc) | `c90240f9` `ldr x9,[x22]` | `22008052` `mov w2,#1` |
| 0x100624d00 (0x624d00) | `a90100b4` `cbz x9,0x100624d34` | `0d000014` `b 0x100624d34` |
| 0x100624d3c (0x624d3c) | `7bfeff97` `bl 0x100624728` | `52edff97` `bl 0x100620284` |

x0 = x19 (RM), x1 = x21 (event) are set at 0x100624d34/0x100624d38, and
nothing between writes w2; no branch from outside enters the skipped
range. Mapped by a research agent, every word re-read from the binary. On
i04 `--restore` gives back i04's md5. **Not tested on an iPhone.**

## More code-cave space (survey, 2026-11-06)

The `__TEXT` gap after `__objc_stubs` (0x1023416c0..0x102342000) is used up
to 0x102341e34 (since 2026-11-25 up to 0x102341ec4: `wtt@v2`, section 61;
its 0x102341da0 is then zero). Other zero areas inside the r-x `__TEXT` segment (vmaddr
0x100000000..0x102b54000, file 0..0x2b54000, protection r-x), each checked
all zero and not referenced (no `adr`, `adrp`+`add`, `adrp` page, or data
pointer into it), by a research agent:

| Range | Size | Where |
|---|---|---|
| 0x102b50010..0x102b54000 | 16,368 bytes | the tail of `__TEXT` after `__oslogstring` (0x102b50000..0x102b5000e); the only `adrp` to that page reach its two strings. **Used: `selector-times` 0x102b50010, `prr-secret` 0x102b50800, `prr-login` 0x102b50c00, `prr-social` 0x102b51000 (388 bytes); since 2026-11-26 `gearbox` 0x102b50480..0x102b50624 and 0x102b52ec0..0x102b53170 (section 67), `debug-menu` settings v11/v12's new song paths 0x102b50980..0x102b50b60 and soundtrack code 0x102b518b0..0x102b51a08 (section 66).** |
| ~0x102b4eb60..0x102b50000 | ~5,280 bytes | after `__eh_frame` (leave a zero word after it). **Used: `debug-menu` `trim` v10/v11's prefix list 0x102b4ec00..0x102b4ef07 (section 41); since 2026-11-15 Simon's toast 0x102b4ec00..0x102b4f30d and `trim` v12/v13's list 0x102b4f400..0x102b4f707 (section 48); since 2026-11-23 `asset-path` 0x102b4eb60..0x102b4eb8c, slot up to 0x102b4ec00 (section 60); since 2026-11-26 `debug-menu` settings v9..v12's old song paths 0x102b4fc80..0x102b4ff64 (section 66; `omp-contact`'s slot now ends 0x102b4fc80).** |
| 0x101ae2870..0x101ae3000 | 1,936 bytes | padding in `__text` after a `ret`, before a constant table. **Used: `omp-leaguecard` 0x101ae2870..0x101ae2e30 (1,472 bytes, 2026-11-26; section 65); the last word stays zero.** |
| 0x101bec80c..0x101bec940 | 308 bytes | before the Keccak round constants |
| 0x101a383a0..0x101a38400 | 96 bytes | before byte-shuffle masks |
| 0x1002e8af4..0x1002e8e10 | 796 bytes | SetupSaleCheats, dead only with `debug-menu` `nosales` (a cave there must declare it). **Used: `cc-trust` 0x1002e8af4..0x1002e8d34 (576 bytes, 2026-11-26; section 75).** |

Not usable: the header padding 0x1000033d8..0x100004000 (load-command
injectors write there).

## 23. `rr3_ios_selector_times.py` (= Android `rr3_selector_times.py` v2, 2026-11-06)

A Time Trial best per track and car in the Debug Race Selector (issues
#48, #106). Same behaviour and file as Android v2:
`<app>/Documents/race_selector_times.dat` ("RRST", version 2, entries of
track, car id and the 56-byte record; `tools/rr3_selector_times.py list`
reads it).

**Hook.** **0x100a60b24** `c11def97` `bl 0x100628228` (START) → `3bbd8394`
`bl 0x102b50010`: the second of the selector's two START calls in
0x100a6009c (found by "Car needed", "Event not found" and series 9995),
the twin of Android 0x9f5dc8. Before it: `ldr x21,[x26]` (the game) ;
`add x0,x21,#0x478 ; bl 0x10075c89c ; bl 0x100641960 ; mov x2,x0` (the
skill) ; `add x8,x21,#0x12,lsl #12 ; add x0,x8,#0x30` (game+0x12030) ;
`mov x1,x19` (the event). START copies x2 as 64 bits (0x100628238
`mov x19,x2`), so the cave keeps it whole.

| Value | Android | iOS | Proof |
|---|---|---|---|
| game | `[[GOT 0x1f6d5d8]]` | `[0x103251e60]` | the selector's `adrp x26 ; add #0xe60` (0x100a600d0) |
| START | 0x135a844 | 0x100628228 | same body; event id `ldr w1,[x21]` |
| track id | 0x991c8c(event+8) | 0x100029548(event+8) | same body (encrypted int); the selector's event loop reads event+8 |
| current car | game+0xcd8 index, list game+0xae8/+0xaf0 (24-byte entries), car id instance+0x40 | the same offsets | twin at 0x10076b070 |
| records | 0x152dc60 (`+0x9f0`), lookup 0x9bb760 | 0x10075c75c (`+0x9f0`), lookup 0x100ab75e8 | same code; the record is node+0x28 on both, and the code around the lookups allocates nodes of the same sizes (0x70 ×4, 0x48, 0x28 …), so the 56-byte copy is as safe as on Android |
| file | doc dir + `debug_…` | Documents 0x1005e0884, `"%s/race_selector_times.dat"` | no trailing `/` on iOS |
| libc | | `_malloc` 0x102272588, `_free` 0x10227182c, `_snprintf`/`_fopen`/`_fwrite`/`_fread`/`_fclose` | the stub table |

**Cave** **0x102b50010**, 756 bytes (Android v2: 780), in the zero tail of
the r-x `__TEXT` segment after `__oslogstring` (see "More code-cave
space"); `ios/tools/asm/rr3_ios_selector_times.s` (build line there,
md5 of the code `e2833a2b…`). Differences from Android: a frame of 0x170
with x29/x30 at its top so `[sp]` is free for `_snprintf`'s variadic
argument, the path built inline, the game via `adrp`+`ldr`, x2 kept whole;
x18 never written.

Test `ios/tools/tests/rr3_ios_selector_times_test.py` (unicorn): runs the
game's 9 words before the hook with the hook word, and covers Android's
cases (no file, first race, a second car on the same track (#106), restart,
version 1 file, other event, no current car, malloc failure, full file,
truncated file), the file bytes (read by the Android tool's `list`), START
getting the whole x2, callee-saved registers and sp, and the `[sp]`
argument. Written and emulator-checked by a research agent (it also broke
the code five ways to see the test fail); bytes reassembled and every
address re-read by the coordinator. On i04 `--restore` gives back i04's md5.
**Not tested on an iPhone**; assumed as on Android: the selector race uses
the car at game+0xcd8.

## 24. `rr3_ios_prr_secret.py` (= Android `rr3_prr_secret.py`, 2026-11-06)

The player secret for the PRR website login (issues #163, #220): 32
random bytes, made once and kept in `<app>/Documents/prr_secret.dat` (the
same 32-byte file as Android, so `tools/rr3_prr_secret.py show` / `write`
work on it), sent as `rrsecret:<64 lowercase hex>` in every request
header (CC reads it with `rr3_cc_blob.header()` `secret`).

**Hook.** The header writer is `cc::sync::ManagerV34::PackBlobHeader`
**0x10170c4d8** (name from the rebuilt export-trie symbols; x19 = the
blob, x21 = `cc::Cloudcell::Instance` 0x103287ff0, no other write to
either and no branch onto the hook). **0x10170c89c** `a80240f9`
`ldr x8,[x21]`, the start of the DeviceInfo vfunc `+0x80` string (the
same place as Android 0x1d04b24) → `d90f5114` `b 0x102b50800`; the code
ends with the replaced `ldr` and `b 0x10170c8a0`. The username hook
0x10170c8bc is a later, separate word, so the header order is Android's:
…, `+0x78` string, rrsecret, `+0x80` string, rrname, auth block.

**Code** **0x102b50800**, 372 bytes (`ios/tools/asm/rr3_ios_prr_secret.s`),
the `__TEXT` tail. As Android: read the file ("rb", up to 33 bytes; exactly
32 are used as they are); otherwise make 32 new bytes and write them
("wb"); send only when the write worked (fopen, fwrite = 32, fclose = 0),
else leave the header unchanged and try again on the next request. The
string is one 77-byte append (u32 73 + `rrsecret:` + 64 hex), the game's
own framing (the string helper 0x1016c117c writes a u32 size, then the
bytes, through `cc::BinaryBlob::PackData` 0x101726078). Differences:
`_arc4random_buf` (stub 0x1022711f0; never fails) instead of getrandom;
`"%s/prr_secret.dat"` (no trailing `/`); `_snprintf`'s argument at `[sp]`
with x29/x30 at `[sp+0x20]`; the fopen modes in the cave. Uses x0–x17 only;
x18 never written. Stubs matched with `llvm-objdump --macho --lazy-bind`
(fopen 0x1022717e4, fread 0x102271820, fwrite 0x1022718b0, fclose
0x102271778, snprintf 0x102272eac, arc4random_buf 0x1022711f0).

Test `ios/tools/tests/rr3_ios_prr_secret_test.py`: a round trip; with the
i00 path it runs the real `__TEXT` from the hook (the game's string
helper for real, username's hook too) through to the auth block:
- no file: a new secret, saved and sent;
- file present: read, not remade;
- short, long or empty files: remade;
- write failures: header unchanged;
- the header order, the Android tool's `show`/`write` interplay, and
  `rr3_cc_blob.header()` reading `secret`.

Written and emulator-checked by an agent; reassembled (same md5) and every
address re-read by the coordinator. On i04 `--restore` gives back i04's
md5.

**Not tested on an iPhone.** The secret is lost when the app is deleted, as
`leaderboard_username.dat` is (#402). It may be backed up to iCloud with
Documents. Whether it shows in the Files app depends on the IPA's
`UIFileSharingEnabled` (not checked).

## 25. `rr3_ios_prr_login.py` (= Android `rr3_prr_login.py` v1, 2026-11-06)

The PRR website login entry in the debug menu (issues #163, #220). The
debug menu's "Web Browser|F1 Signup / Internal Browser" entry becomes
**"Web Browser|PRR Website / Friends, Login"** and opens
`https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>` in the
game's internal browser, with the code made from the player secret exactly
as on Android (HMAC-SHA256 with the 32-byte secret over `"login"` + u32
member + u64 time/60, 17 bytes; hex of the first 16 bytes). Needs
`prr-secret`'s file; with no secret, or member id 1 (none), it does
nothing, as on Android.

| Site | Old (i00) | New |
|---|---|---|
| 0x100311070, the F1 Internal entry's body (only reached through the `std::function` vtable slot 0x102b977e8; no branch into it) | `ff0301d1` `sub sp,sp,#0x40` | `e4fea014` `b 0x102b50c00` |
| 0x102589947, its label (one user, 0x1002e7bc4, copies a fixed 38 bytes) | "Web Browser\|F1 Signup\nInternal Browser" | "Web Browser\|PRR Website\nFriends, Login" (Android's `LABEL_NEW`, 38 bytes) |
| 0x102b50c00, 516 bytes (`ios/tools/asm/rr3_ios_prr_login.s`) | zero | the login code |

Values: member id `[0x103287ff0]` (`cc::Cloudcell::Instance`) `+0x48` →
vfunc `+0x80` → vfunc `+0x20` → u32 (the same chain as
`LegacyManager::UnpackAuthenticationData` 0x10172cec4..); `hmac_sha256`
**0x1012b6c80** (out, data, len, key, keylen: the same asserts and order as
Android 0x163651c); `cc::LaunchInternalBrowser` **0x10170a980** (url,
title; copies both); `_time` 0x1022737b8; iOS long string
`{data, size, cap | 1<<63}` (the game's constant at 0x102342b10).
Differences from Android: the frame keeps `[sp]`/`[sp+8]` free for
`_snprintf`'s two arguments; `"%s/prr_secret.dat"`; `"rb"` in the cave.
x18 never written.

Tests: `ios/tools/tests/rr3_ios_prr_login_test.py` (round trip, label =
Android's, URL and title in the code). The cross-check
`rr3_ios_prr_login_crosscheck.py IOS_I00 ANDROID_LIB` (not in the test
loop; it needs both game files and `llvm-objdump`) runs the real code of
both platforms under unicorn for the same member, time and secret. iOS
enters through the vtable slot, with the game's own hmac. The URLs are
byte-identical to each other and to the Android tool's `url`, and the
server's `login_code` / `check_login` accept them. No-secret, short and
long secret, and member-1 cases match too.

Written and cross-checked by an agent; reassembled (same md5) and the sites
re-read by the coordinator. **Not tested on an iPhone.** iOS has no limited
debug menu, so the entry shows in every build. The External Browser twin
(#345) for later: body 0x1003111d0 (`ffc300d1`, vtable 0x102b97828 slot
`+0x40`), label 0x10258996e "Web Browser|F1 Signup\nExternal Browser",
opener 0x10170a87c `cc::LaunchExternalBrowser(const string&)`
(UIApplication `openURL:`).

### prr-login v3 (`rr3_ios_prr_login.py` v1.1 = Android `rr3_prr_login.py` v3, 2026-11-10, i07)

Settings > Facebook Logout (widget 0x186d4, the social row) opens the PRR
website, logged in, in the in-game browser, with v1's `login` code
(unchanged). Its label 0x186ba reads "PRR Friends / Login" and the
Facebook logo on it (0x186bb) is hidden; the button stays. The game shows
it only while Facebook counts as logged in (`prr-social`) and the refresh
0x100807ea4 shows it (0x100807fe8, see section 28). v3 keeps all of v1
(the debug menu entry). Android v2 also took Community > Get Support;
Android v3 leaves it to `rr3_community.py`, and iOS never had v2, so the
iOS tool has v1 and v3 only (`--login-version 1` writes v1; `check` knows
`prr-login` and `prr-login@v3`). Android v2's `open_sel`, `login_ext` and
`com_hook` are not ported: with no Community site they only ever take the
in-game path.

| Site | Old (i00) | New | Android |
|---|---|---|---|
| 0x1008088a8 (0x8088a8), Settings click case 0x186d4 | `606a41f9` `ldr x0,[x19,#0x2d0]` | `d6208d94` `bl 0x102b50c00` (login) | 0x1515e98 |
| 0x1008088ac (0x8088ac) | `400000b4` `cbz x0,0x1008088b4` | `c0000014` `b 0x100808bac` (exit) | 0x1515e9c |
| 0x10080725c (0x80725c), Settings setup 0x1008070e4 | `606601f9` `str x0,[x19,#0x2c8]` | `ea268d94` `bl 0x102b50e04` (set_hook) | 0x1514be0 |
| 0x102b50e04 (0x2b50e04), 256 bytes (`asm/rr3_ios_prr_login_v3.s`, md5 e088a98558576f24c0cccd45bbfc1951) | zero | set_hook, relabel, hide, "PRR Friends / Login" | 0x1583b40.. |

How proven (all bytes read from i00):

- **Click case.** The Settings click handler's dispatch
  0x1008084a8..0x1008084b4 is `mov w8,#0x86d4; movk w8,#1,lsl #16;
  cmp w21,w8; b.eq 0x1008088a8`, the only branch into 0x1008088a8 (all
  b/b.cond/cbz/tbz/adr in `__text` scanned; none into 0x1008088ac). The
  case is the twin of Android 0x1515e98: `ldr x0,[x19,#0x2d0]; cbz; bl
  Show 0x100500a90` (Login button), `ldr x0,[x19,#0x2c8]; cbz; bl
  0x100500fd0`, then `[[0x103287ff0]+0x48]` vfunc `+0x10` and the
  Facebook manager's vfunc `+0x78` (logout) with a `std::function`
  (Android: `+0x2f0`/`+0x2e8`, `[GOT]+0x28`, the same vfuncs).
  0x100808bac is the handler's exit (stack guard `[x29-0x28]` against
  `[[0x102b56a20]]`, epilogue, `ret`; 17 branches go there, e.g.
  0x1008085e0), the twin of Android 0x1516394. `login` keeps x19, x20 and
  x29, so the exit's frame is intact; x30 is restored by the epilogue.
- **Setup.** 0x1008070e4 builds the social row's ids from `w20 = 0x186a8`:
  `+0x30` (0x186d8 Login) stored at `+0x2c0` (0x10080723c), `+0x2c`
  (0x186d4 Logout) at `+0x2c8` (0x10080725c), `+0x34` at `+0x2d8`; Android
  0x1514bc0..0x1514c00 does the same with `+0x2e0/+0x2e8/+0x2f8`. The
  `blr x8` (FindChild) just before clobbers x0..x17; the setup saved x30
  (0x1008070e8); x19 = the screen, x20 = 0x186a8 is read again at
  0x100807268 (callee-saved, kept by every call in set_hook);
  0x100807260 reloads x8 itself (Android's set_hook ends with `ldr x8,
  [x19]` because 0x1514be4 expects it; iOS doesn't need it).
- **relabel / hide** are `rr3_ios_username_v3.s` `btn`'s calls (section
  11): FindChild = screen vtable `+0x28` (SettingsMenu 0x1004ff888, called
  `(screen, id, 0, 0)`), `___dynamic_cast` 0x102271004 from
  `12GuiComponent` 0x102bbf3b0 to `8GuiLabel` 0x102bc33a8,
  `basic_string::assign(const char*)` 0x102270998, SetText 0x100522cc0
  (label, string, format bytes label `+0x220..+0x222`), `operator delete`
  0x102270f08 when SetText left the string (iOS long flag: bit 7 of
  `+0x17`), Hide 0x100500c50 (= Android 0x10bd5f0). A missing child or a
  non-label is skipped.
- The label and logo ids (0x186ba, 0x186bb) are Android's
  `SettingsMenu.gui` ids; the iOS layout is in the IPA and was not read.
  The button and dispatch ids match Android's exactly, so the same layout
  ids are expected; if they differ, nothing is relabelled or hidden and
  the button still opens the site.

Refusal: v3 is not written when 0x100807fe8 holds `1ae3f397` (`bl Hide`,
`rr3_ios_no_gplay.py` part `fblogout`), which would hide this button.

Tests: `ios/tools/tests/rr3_ios_prr_login_test.py` (v1/v3 round trips and
switching, mixed sites refused, the fblogout refusal, branch targets,
Android's label; unicorn: set_hook from the patched word 0x10080725c with
stubbed FindChild/cast/assign/SetText/delete/Hide: store at `+0x2c8`,
SetText "PRR Friends / Login" with the label's format bytes, logo hidden,
missing children skipped, back at 0x100807260 with x19..x29 and sp kept;
the click words reach login with lr 0x1008088ac and then the exit).
`rr3_ios_prr_login_crosscheck.py` (v1's `login` against Android's and the
server) passes unchanged; it now writes Android's v1 bytes with
`by.get(1, dev)`, since Android v2/v3 have sites v1 doesn't write.
On i06 (with `fblogout` restored first), prr-login v3 changes only the
three sites and 0x102b50e04..0x102b50f04; `--login-version 1` gives back
the input md5. **Not tested on an iPhone.**

### prr-login v4 (`rr3_ios_prr_login.py` v1.2 = Android `rr3_prr_login.py` v4, 2026-11-13)

The project's new name in the in-game browser's title: v4 = v3 with
**"Project Resurrection"** (was "Project Real Resurrection"). Same sites as
v3; in v1's 516 bytes at 0x102b50c00 only two things change, so the code
stays 516 bytes and `set_hook` stays at 0x102b50e04:

| Where | v1, v3 | v4 |
|---|---|---|
| `mov x9, #len` (title size) | `290380d2` (`#25`) | `890280d2` (`#20`) |
| `title`, 26 bytes | `"Project Real Resurrection\0"` | `"Project Resurrection"` + 6 zero bytes |

`asm/rr3_ios_prr_login.s` now holds v4 (title padded with `.space 5`) and
builds exactly the tool's `CODE_V4`, which the tool makes from `CODE`
(`retitle`). `--login-version 4` is the default; 3 and 1 still write the old
title; `check` names `prr-login@v4`. Test: v4 in the round trips and
switches (1 ↔ 3 ↔ 4), and v4's code differs from v1's only in the title and
the `mov`. The crosscheck (v1's `login` against Android's) needs the i00
executable and was not re-run; v1's bytes are unchanged. **Not tested on an
iPhone.**

## 26. `rr3_ios_prr_social.py` (v1.1 = Android `rr3_prr_social.py` v3, 2026-11-06)

**v1.1 (#403, #278)** adds Android v2's gate and v3's string order:

| Site | Old (i00) | New |
|---|---|---|
| 0x10061f350, RacerManager friends sync 0x10061f230 (= Android 0x1350ca4) | `41010054` `b.ne 0x10061f378` | `0a000014` `b 0x10061f378` (Android's word) |
| 0x102b51000 words 82..84 (before `bl` the setter) | v1.0 `e1c30091 e2230191 e3830191` (x1/x2/x3 = +0x30 "prr", +0x48 id, +0x60 name) | `e1230191 e2830191 e3e30191` (x1/x2/x3 = +0x48 id, +0x60 name, +0x78 "") |

- **Gate:** the twin is instruction for instruction: the in-flight byte
  (`+0x4128`, Android `+0x4120`), the three "friends arrived" flags
  (`+0x4109` Facebook, `+0x410a` Game Center, `+0x410b` the third, set to
  1 by every refresh at 0x10061e03c), `_time`, `cmp #0x258` (600 s), the
  three id lists `+0x8/+0x20/+0x38`, the Race Team test 0x100461dac (word
  for word Android 0xfaaa18), `+0x50`, and the request writer 0x100622664
  (`mov w2,#0x28e8`, 10472). Only this `b.ne` reads the flags of 0x10061f34c;
  no branch lands in 0x10061f354..0x10061f374. 10472 then goes out on the
  first visit, after 600 s or when forced. A player really logged in to
  Game Center already sent 10472 (with GC ids, which our server ignores).
- **Strings:** the setter's log "CC Changing Authenticator (%s) - ID: %s
  Name: %s Token: %s" prints the network name first, so its arguments are
  (id, name, token, fourth), at manager +0xb0/+0xc8/+0xe0/+0xf8. v1.0 set
  id "prr", name "prr:<member>", token = the username; v1.1 sets id
  "prr:<member>", name = the username, "" and "". The emulator run of the
  game's own setter logs `Facebook, prr:42, "", ""` with no name file.
- `check` knows v1.0 (`prr-social`), the gate without the new order
  (`prr-social@v2`, `--social-version 2`) and v1.1 (`prr-social@v3`).

### v1.0

Our account in the game's Facebook slot (issues #220 part 3, #163 option B;
Android: `docs/prr-social.md`, `analysis/social-login.md`). On the first
Cloudcell reply of each game start, and whenever the member id changes,
the Facebook user becomes authenticator `"prr"`, id `"prr:<member>"`, name
= the leaderboard username (`Documents/leaderboard_username.dat` from
`rr3_ios_username.py`; empty without a valid file) and token `""`: the
same strings, file and rules as Android. Member 1 (none) leaves it alone.

| Site | Old (i00) | New |
|---|---|---|
| 0x10172cf2c, `cc::auth::LegacyManager::UnpackAuthenticationData` 0x10172ce98 (= Android 0x1cfb838), the member id store | `d50200b9` `str w21,[x22]` | `35905094` `bl 0x102b51000` |
| 0x102b51000, 388 bytes (`ios/tools/asm/rr3_ios_prr_social.s`) | zero | the replaced store; member 1 → return; else the game's setter 0x1016e9cc4 on the Facebook manager |
| 0x1016fdf28, `FacebookManager::IsLoggedIn` 0x1016fdf08 | `600640f9` `ldr x0,[x19,#8]` | `07000014` `b 0x1016fdf44` (the worker's `GetSessionValid` is skipped, so "prr" stays logged in) |
| 0x10170fd44, `AppleFacebookWorker::LoadFriendVector` (vtable 0x102c620e0 `+0x58`) | `ff0301d1 f65701a9 f44f02a9 fd7b03a9 fdc30091` | the fail stub |
| 0x10170fa04, `AppleFacebookWorker::PermissionCheck` (`+0x40`) | `f44fbea9 fd7b01a9 fd430091 f30300aa 080040f9` | the fail stub |
| 0x10171008c, `AppleFacebookWorker::LoadAvatarUrl` (`+0xe8`) | `ff8301d1 f65703a9 f44f04a9 fd7b05a9 fd430191` | the fail stub |

Fail stub: `080440f9 29008052 09490039 1f0400f9 c0035fd6` (`ldr x8,[x0,#8]`;
`mov w9,#1`; `strb w9,[x8,#0x12]`; `str xzr,[x0,#8]`; `ret`): the action
is marked done and the worker's request cleared, the same words as the
default `SocialWorker::PermissionCheck` 0x1016eb6f0 and `LoadFriendVector`
0x1016eb72c. No Facebook SDK call. On iOS `LoadAvatarUrl` always calls the
Facebook Graph API (no session check), so this stub matters most here.

Values: manager = `[[0x103287ff0]+0x48]` (`SocialMedia`, as the hooked
reader loads it) → vfunc `+0x10` (`GetSocialManager` 0x1016e0ccc) minus
0xa8 (Android 0x88); strings at manager `+0xb0/+0xc8/+0xe0/+0xf8` as iOS
libc++ short strings. The setter saves (vfunc `+0xb0`) and posts one
`SocialAuthPackage` (network 0) when the user changed. `_snprintf` gets its
arguments at `[sp]`; `"%s/leaderboard_username.dat"`, `"rb"` in the cave.
x18 never written; x19..x28 kept.

Test: `ios/tools/tests/rr3_ios_prr_social_test.py` (round trip; with the
i00 path, an emulator run of the game's own code with the patch in memory:
the setter's four strings for several names and ids, bad name files, same
user again (no post), member 1, a null manager; IsLoggedIn with and
without the branch; each stub through the game's action queue, compared
with the game's own failure paths; and the friends path
`UpdateCloudcellFriends` → stub → `LoadFriendVectorCallback(null)` → sync
10556/4776 with blob `00000000 00000000`, as on Android).

Two findings on the way that hold on Android too: the "own id" part of
10556 lists only networks that appear in the friends list, so with a null
Facebook list our user is not sent; and that id is the authenticator
`"prr"` (manager `+0xb0` iOS, `+0x90` Android, vfunc `+0x68`), not
`"prr:<member>"`. `analysis/social-login.md` §5 point 3 and §7 say
otherwise.

Written and emulator-tested by an agent; reassembled (code md5
62071ec8da1519ca692e4db0c163d9c3) and the sites re-read by the
coordinator. **Not tested on an iPhone.** Open: threads (the network
thread writes the strings, the UI thread reads them; the same on Android,
which works on b48); the player's own Facebook Login button is untouched,
so a real Facebook login could replace our user until the next reply;
whether friends then show in game is #278 (open on Android too).

## 27. `rr3_ios_comp_ghost.py` (= Android `rr3_comp_ghost.py` v1, 2026-11-06)

WTT and TTC Time Trial ghosts are uploaded right after the run, like a
normal Time Trial's (issue #392; Android: `docs/competition-ghosts.md`,
`analysis/leaderboard-ghosts.md` 3.3).

| Site | Old (i00) | New |
|---|---|---|
| 0x1004d9030 (0x4d9030), in the Time Trial finish 0x1004d8c70 (= Android 0x10455b0) | `76000034` `cbz w22,0x1004d903c` | `03000014` `b 0x1004d903c` |

The finish tests the event stream with the competition test 0x1000eb7cc
(0x1004d8f54, result in w22; Android `tbz w23,#0`). A competition holds
one ghost (0x1004d9034 `bl 0x1003eb638` = Android 0xf4e898, slot
0x103250c80); a normal Time Trial queues it (0x1004d903c
`bl 0x1003eb4e8` = 0xf4e708: a 0x50-byte record in the list 0x103250c68,
saved to `ughd.bin` by 0x1003eb398 = 0xf4e598) and 0x1004d90a4
`bl 0x1003ebbfc` (= 0xf4ee58) sends the queue (10695 → PUT → 10694). The
held ghost is sent only by 0x1003eb790 (= 0xf4ea14) from the 10451 reply
handler 0x1003ea72c (= 0xf4d9a8) for a registered competition, which a WTT
never is.

Twins proven by call pattern, the `ughd.bin` and "RR3 Time Trial Ghost"
strings, the record size and field layout; every caller matches Android
one to one. Safe as on Android: x0..x6 and s0..s3 are set before the
branch (0x1004d9004..0x1004d902c) and both targets take the same
arguments; w22 isn't read after it; the hold function's only caller
becomes dead; its readers (0x1003eb740 `cbz` 0x1003eb754, 0x1003eb790
`cbz` 0x1003eb7bc) check for an empty slot.

Test: `ios/tools/tests/rr3_ios_comp_ghost_test.py` (round trip, branch
targets). Found by an agent; the site re-read by the coordinator. **Not
tested on an iPhone.**

## 28. `rr3_ios_no_gplay.py` part `fblogout` (= Android `rr3_no_gplay.py` v1, 2026-11-06)

No Facebook Logout button in Settings (issue #348): with `prr-social` the
game counts as logged in to Facebook, and Logout would log our account
out.

| Site | Old (i00) | New |
|---|---|---|
| 0x100807fe8, in the social row refresh 0x100807ea4 (= Android 0x1515764) | `aae2f397` `bl 0x100500a90` (Show) | `1ae3f397` `bl 0x100500c50` (Hide) |

On the logged-in branch (Facebook manager vfunc `+0x10` → `+0x30`,
IsLoggedIn) the refresh hides Login (`+0x2c0`, widget 0x186d8) at
0x100807fe0 and shows Logout (`+0x2c8`, widget 0x186d4) here; the setup
0x1008070e4 builds both ids from 0x186a8. The Logout click (case 0x186d4,
0x1008088a8) calls the manager's vfunc `+0x78`. x0 is the widget (checked
at 0x100807ec4); Show and Hide take only x0; no other code shows `+0x2c8`.

Android's `ui` part (Google Play buttons) has nothing to patch on iOS:
the twin of its test 0xcd77e0 is the call at 0x100807ffc to 0x1001106dc,
already `mov w0,#0 ; ret` (a shared "return 0" with 67 callers). The iOS
row has three pairs: Facebook `+0x2c0/+0x2c8`, Google Play
`+0x2d8/+0x2e0`, Apple `+0x2e8/+0x2f0` (gate 0x100144344 = Android
0xcd7808); network names from `cc::strings::EnumToString` 0x10171fbc8
(0 Facebook, 3 Game Center, 12 Google Play, 13 Apple). Game Center has no
Settings button. The executable's entitlements are EA's
(`VGR54S52YT.com.ea.realracing3.inc`, team 7TY2SGRF49,
`com.apple.developer.game-center`); on a re-signed app Game Center most
likely fails to log in (untested), which leaves both patches harmless.

Test: `ios/tools/tests/rr3_ios_no_gplay_test.py`. Found by an agent; the
site re-read by the coordinator. **Not tested on an iPhone.**

## 29. `rr3_ios_skip_tutorial.py` (= Android `rr3_skip_tutorial.py` v1, 2026-11-08)

A new player skips the tutorials (the Rookie Championship onboarding),
issue #429; research on Android: `analysis/tutorial.md`. Same behaviour as
Android v1: EA's own dead auto-skip runs instead of the onboarding, and
its developer money grant is dropped.

| Site | Old (i00) | New |
|---|---|---|
| 0x10072be80, splash step 0x10072bd98 (= Android 0x13cead0) | `c1000054` `b.ne 0x10072be98` (onboarding) | `1f2003d5` `nop` |
| 0x1002bbdec, auto-skip 0x1002bbccc (= Android 0xa69ff4) | `cff5ff97` `bl 0x1002b9528` (money) | `1f2003d5` `nop` |

How the twins were proven (all on i00):

- **CompleteTutorial** 0x1006a5c38 (= Android 0xc7ae50): it follows the
  logging variant 0x1006a5bf4, the only user of
  `"…CareerHelper.cpp:234"` and of `"The tutorial has been completed
  without being in the 'orientation' state. Current state=%d"`; it
  returns if `[char+4] == 0x14`, stores a time at `+0xe04`, then
  sets state `0x14` (`mov w1,#0x14; bl 0x10075b1d8`).
- **Money grant** 0x1002b9528 (= Android 0xa675a8): `mov w2,#0x4b40;
  movk w2,#0x4c,lsl#16` (5,000,000), credit `bl 0x10075b0d8` with
  `w3 = 3` (source 3) and type 2, as Android. Callers: 0x1002b9234,
  0x1002b9274 (debug menu entries, kept) and 0x1002bbdec (the skip).
- **Auto-skip** 0x1002bbccc: one caller (0x10072be84). `[global+0x47c]
  == 0x14` → return; `0x100761524(char, 1)` (service/upgrade FTUE);
  garage count `0x10076d1c0` == 0 → car `0x72` (114, Silvia S15) looked up
  with flags 2 then 7 and added; `0x1007748d0(global+0xa50, 0, 1)`;
  `0x10075b55c(char, 1)`; `0x1009c613c` (tutorial quests);
  CompleteTutorial; money; tail call `0x100645574`. Same order as Android.
- **Splash step** 0x10072bd98 (called from 0x10072bb50, next to the two
  `"…splash.cpp:729"` references): mode feature check `0x10016d0f8` →
  return 1; tutorial state `[[x19+0x10]+0x47c] != 0` → return 0; the four
  unidentified checks (0x100672c2c, 0x100735b5c, `[+0x78]+0x18`,
  0x1009a660c); feature 87 (`mov w1,#0x57; bl 0x10016d020`); then the
  byte 0x103250ae5 (one reference, 0x10072be74; nothing writes it):
  `cmp w8,#1; b.ne 0x10072be98` (onboarding) else `bl 0x1002bbccc`;
  return 0. Android tests its byte with `cbz w8`; iOS with
  `cmp`/`b.ne`, so the nop is on the `b.ne`.

Test: `ios/tools/tests/rr3_ios_skip_tutorial_test.py` (round trip, the two
branch targets). **Not tested on an iPhone** (Android v1 passed in game,
#429).

## 30. `rr3_ios_debug_menu.py` part `trim` (= Android trim v6, 2026-11-08)

The limited debug menu of Android's beta and public builds (issues #215,
#225, #318; Android: `docs/details/ai-difficulty-details.md`,
`tools/rr3_debug_menu.py`). Kept: Debug Race Selector, AI, Character ›
Unlock (blue submenu: Unlock Everything, Unlock Next Series), Character
Save game / Validate user data / Give driver levels, Web Browser › PRR
Website (`rr3_ios_prr_login.py`), the Time submenu, Time Trials › WTT, Car
Damage / Degrade / Repair Car / Remove Upgrades From Car, Party Play and a
`PRR|` category for our own entries. Every other entry keeps its index
but gets no button. Not in the default parts: `--parts …,trim`.

| Site | Old (i00) | New |
|---|---|---|
| 0x1002dfca8, AddCheat (= Android 0xe266d8) | `ff8306d1` `sub sp,sp,#0x1a0` | `d6c5a114` `b 0x102b51400` |
| 0x102b51400..0x102b5155c | zeros | filter, 348 bytes (`ios/tools/asm/rr3_ios_debug_menu_filter.s`) |
| 0x102586acb, in `"Character|Unlock Everything"` | `" Eve"` | `"|Eve"` |
| 0x102586b02, in `"Character|Unlock Next Series"` | `" Nex"` | `"|Nex"` |
| 0x1002e0c68, 0x1002e0c70, 0x1002e0c80, 0x1002e0c88, 0x1002e0c98, 0x1002e0ca0, 0x1002e0cb0, 0x1002e0cb8, 0x1002e0cc0, 0x1002e0cc8, 0x1002e0cd8, 0x1002e0ce8 | the menu builder's `bl` (`82050094`, `13070094`, `8b9dff97`, `119fff97`, `d20a0094`, `b20e0094`, `6f110094`, `2d160094`, `78160094`, `de170094`, `2c1c0094`, `749aff97`) | `nop` |

How the twins were proven:

- **Menu builder.** The `nosales` site 0x1002e0cf0 (SetupSaleCheats) ends
  a run of 19 `mov x0,x19; bl` pairs at 0x1002e0c60 + 8k, as Android's
  0xe27830 + 8k ends with 0xe278c0. Each callee's label strings match
  Android's order: k 0 `Career|Super Group…` (Streams), 1 (Car Market
  on Android; `[0]|New This Update|…`), 2 `Rec Packs|…`, 3 `Character|Wallet|…`, 4
  `Championships|Season [0]|Round [1]|…VP`, 5 `Career|Tutorial|…`, 6 `AI
  Skill: …` (SetupAiCheats), 7 `Metagame Debugging|`, 8 `…|Balance
  Pass|`, 9 `Time|…`, 10 Championships, 11 `Cloudcell|…`, 12 `Daily
  Rewards|`, 13 (no strings, = Android 0xe27898), 14 `Spectating|…` (the
  group with Web Browser and Clear purchased packs), 15 `OMP|…`, 16
  `LTS|Community|`, `Time Trials|WTT|`, 17 `Products` (MTX), 18 Sales.
  k 1, 10 and 13 have no telling strings and are matched by position
  only. The backward calls (k 3, 4, 5, 17) are the same as Android's. Trim
  nops the 12 Android nops (k 1, 2, 4, 5, 7, 8, 10, 11, 12, 13, 15, 17)
  and runs Time (9) and Time Trials (16), as Android v2+.
- **AddCheat** 0x1002dfca8: 51 callers. The label wrappers 0x1002e9174
  (24 calls in five Setup functions) and 0x1002e9398 call it with
  (menu, label, std::function). It splits the label on `|` (`0x7c`),
  stores the button at `[menu+0x430][index]` and returns
  `[menu+0x4c8]` after adding 1 (0x1002e0554..0x1002e055c; Android
  +0x450 and +0x4e8). An empty label takes the same path the filter takes
  for a hidden entry.
- **The label.** Apple's libc++ `std::string`: AddCheat itself reads
  `ldrsb [x1,#0x17]`, long form if negative (pointer at +0, size at +8);
  short: characters at +0. The filter reads it that way (Android: bit 0 of
  byte 0, characters at +1 or a pointer at +0x10).
- **Labels.** Every prefix's label is in `__cstring` with Android's text
  (`Character|Save game` 0x102586bdf, `Car|Damage Car` 0x102586fae, …).
  The two Unlock strings have one reference each (0x100312df8,
  0x100312e64, the static initializer) and no other `adrp`/pointer into
  them, so the edits change only those labels.
- **Cave.** 0x102b51400, after `prr-social`'s slot (0x102b51000..
  0x102b51400, 388 bytes used); zeros on i00 ("More code-cave space").

Test: `ios/tools/tests/rr3_ios_debug_menu_test.py` runs the filter in
unicorn on short and long labels (16 kept, 15 hidden: hidden ones return
the old counter and add 1, kept ones resume AddCheat at 0x1002dfcac with
`sp` lowered by 0x1a0). **Not tested on an iPhone.**

## 31. `rr3_ios_debug_menu.py` part `settings` v5 (= Android settings v5, issue #309, 2026-11-10)

As v4 (section 17), plus two Project Resurrection entries in a `PRR`
category of the debug menu, kept in the same file
`<app>/Documents/debug_menu_settings.dat`, now Android's 28-byte format:
`"RRDM"`, version 4, AI Skill, Race Selector, Override Server Time, +20
flags (bit 0 Offline, bit 1 Pin date), +24 pinned time (unix seconds).
A v4 file (20 bytes) loads with no flags.

- **PRR|Offline (restart)**: static entry 196 (i00 label `System|GameText
  Errors: `). Its byte **0x103251cb0** (`__DATA,__common`) is the offline
  flag `rr3_ios_offline.py` reads (`OFFLINE_FLAG` in the tool).
- **PRR|Pin date (restart)**: static entry 186 (i00 `Crew|Disp Random
  Timer: `), byte **0x10324f9f0** (`PIN_FLAG`). Turning it on saves the
  game's time (`time(NULL)`, plus Server Time Offset 0x103252c64 when
  Override Server Time is on) as the pinned time; turning it off keeps the
  file's time. Other saves keep the file's time.
- At start (`settings_load`), when both are on: Override Server Time YES
  and Server Time Offset = pinned time − `time(NULL)`, so the game's clock
  (0x100745b04: `time(NULL)` + offset when Override is on) starts at the
  pinned time every start.

| Site | Old (i00) | New | What |
|---|---|---|---|
| 0x1000b7c20 | `c0035fd6` `ret` | `7866aa14` `b 0x102b51600` | AI Skill setter → settings_save |
| 0x1002ba330 | `39c70094` `bl 0x1002ec014` | `3c5da294` `bl 0x102b51820` | Race Selector handler → toggle_saved |
| 0x1002ba57c | `a6c60014` `b 0x1002ec014` | `a95ca214` `b 0x102b51820` | Override Server Time handler → toggle_saved |
| 0x1006f8b68 | `c0035fd6` `ret` | `c0629114` `b 0x102b51668` | profile load/save last `ret` → settings_load |
| 0x1002bc3f8 | `07bf0014` `b 0x1002ec014` | `0a55a214` `b 0x102b51820` | entry 196 handler (0x1002bc3e4) → toggle_saved |
| 0x1002c2134 | `c0035fd6` `ret` | `bf3da214` `b 0x102b51830` | entry 186 handler (0x1002c2120) → pin_saved |
| 0x100538d34 | `08c17239` `ldrb w8,[x8,#0xcb0]` | `08008052` `mov w8,#0` | the game's only reader of 0x103251cb0 |
| 0x1007f2978 | `08014039` `ldrb w8,[x8]` | `08008052` `mov w8,#0` | the game's only reader of 0x10324f9f0 |
| 0x102587d8b | `System|GameText Errors: ` | `PRR|Offline (restart):  ` | entry 196 label, 24 characters |
| 0x102587c7c | `Crew|Disp Random Timer: ` | `PRR|Pin date (restart): ` | entry 186 label, 24 characters |
| 0x102b51600..0x102b518ac | 684 zero bytes | `asm/rr3_ios_debug_menu_settings.s` | settings_save +0, settings_load +0x68, fill_record +0x14c, read_record +0x1a0, open_file +0x1e0, toggle_saved +0x220, pin_saved +0x230, data +0x280 |
| 0x102341b40..0x102341ce4 | v4's code (if present) | 420 zero bytes | v5 doesn't use v4's cave |

How the twins were proven (all read from i00):

- **Entry numbers.** The label initializer stores label *k* at
  `[x20 + k*0x18]` (Apple std::string, 24 bytes): `Time|Override Server
  Time: ` (ref 0x100313ea4) at `x20+0xa38` = 109 × 0x18, Android's entry
  109. `System|GameText Errors: ` (0x102587d8b, only ref 0x100314eb0) goes
  to the long-form pointer at `x20+0x1260` = 196 × 0x18; `Crew|Disp
  Random Timer: ` (0x102587c7c, only ref 0x100314c88) to `x20+0x1170` =
  186 × 0x18. Both are copied as 24 bytes (`ldr q0` + `ldr x8,#0x10`,
  `strb wzr,[x0,#0x18]`), the size word coming from a constant, so the new
  labels keep exactly 24 characters (as on Android). No other `adrp`/`add`
  or data pointer reaches into either string.
- **Handlers.** The static handler table is at 0x102b90968, 16 bytes per
  entry: entry 0 = 0x1002ba314 (Debug Race Selector, known), 109 =
  0x1002ba568 (Override Server Time, known), 110 = 0x1002ba580 (Force
  Unreliable, byte +1). Entry 196 = 0x1002bc3e4 (`adrp/add 0x103251cb0;
  ldrb; eor #1; strb; b 0x1002ec014`) = Android 0xa6a91c (GOT 0x1f6e5e0,
  same shape, tail `b` to the refresh); entry 186 = 0x1002c2120 (flips
  0x10324f9f0, then `ret`) = Android 0xa71158 (GOT 0x1f6e6b8, `ret`).
- **The bytes** are in `__DATA,__common` (0x10324f440..0x10328a958, zero
  at start). A scan of every `adrp`+`add`/`ldrb` in `__text` finds three
  references each: the handler, the menu refresh (0x1002ec70c /
  0x1002ec960, the Y/N text) and one game reader: 0x100538d30 (`cbz w1;
  ldrb w8,[x8,#0xcb0]; cmp w8,#1; b.eq`, right after the same `tbz w0 / b
  / mov w0,#1 / ret` neighbour as Android 0x106ca10) and 0x1007f2970
  (after a call with `x3 = 0` and `cbz x0`, then `ldrb; cmp #1; b.ne`, as
  Android 0x14ff740). Both readers become `mov w8,#0`, as Android does, so
  the bytes mean only Offline / Pin date to the game.
- **Server Time Offset**: 0x103252c64 is registered as "Server Time Offset
  (seconds)" (0x1007469fc, right after "Override Server Time" at
  0x103252c60); the game's time function 0x100745b04 (`ldrb [0xc60]; cmp
  #1; b.ne; bl _time; ldr w8,[0xc64]; add w0,w8,w0`) is the twin of
  Android 0x14163f4. `_time` stub 0x1022737b8 (section 25).
- Branch words computed for each site and checked by the test (each hook
  lands on its function in the cave).

Checks: on a copy of i06-alpha, `--parts settings,trim` changes only the
sites above (1192 bytes, incl. trim v7's 190); `check` reads `settings
patched (@v5)` / `trim patched (@v7)`; `rr3_ios_build.py patches` gives
`debug-menu=menu+race+settings@v5+nosales+noskillcalc+modes+trim@v7` and
the other tools' entries unchanged; `--settings-version 4 --trim-version 6`
on that file gives i06-alpha back byte for byte (md5 b6de6581…).
`tests/rr3_ios_debug_menu_settings_test.py` (unicorn) runs v4 and v5 with
the game's own handler code: no file, every toggle, the setter, restarts,
Dead, short/wrong files; for v5 Offline on/off, Pin date on (with and
without Override, offset added), a save keeping the pinned time, a load
with both flags (Override YES, offset = pinned − now), with one flag (the
offset stays), a v4 file (no flags). **Not tested on an iPhone.**

Not ported: nothing of Android v5's behaviour is left out. Layout
differs: Android splits the code over four places (SetupSaleCheats, its
gap, a dead benchmark function, the `modes` cave); iOS has it in one cave
and needs no `nosales`.

## 32. `rr3_ios_debug_menu.py` part `trim` v7 (= Android trim v7, issue #590, 2026-11-10)

As v6 (section 30), plus three changes in the filter's prefix list (Tom,
2026-11-09): **`Character|Clear money & gold`** (entry 27, 0x102586bc2),
**`Car|Toggle VIP`** (entry 75, 0x1025870a3), and **`Time Trials|`**
instead of `Time Trials|WTT|`: the whole Time Trials menu shows (static
`Time Trials|EnableLiveDON` 0x102586e9a, `|Force Version Reset`
0x102586eb4, `|Force Season Reset` 0x102586ed4, `|Clear Formula E Signup`
0x102586ef3, and the TTC / WTT entries the Time Trials setup call
0x1002e0ce0 (k 16) adds; `trim` still runs that call). Same code, same
cave and the same other sites as v6.

| Site | Old (i00) | New |
|---|---|---|
| 0x102b51400..0x102b51584 | zeros | filter v7, 388 bytes (`ios/tools/asm/rr3_ios_debug_menu_filter.s`; v6 was 348 bytes, its words stay in the tool) |
| 0x1002dfca8, 0x102586acb, 0x102586b02, the 12 menu builder calls | as section 30 | as section 30 |

The v6 asm (git history) rebuilds to the tool's v6 bytes; v7 differs only
from the prefix list on (+0x60). `tests/rr3_ios_debug_menu_test.py` runs
both filters in unicorn: v7 keeps the v6 list plus Clear money & gold,
Toggle VIP, TTC and the four static Time Trials entries, and still hides
Clear local save, Give money, Wallet, `Car|Toggle`, `Time Trials`
(without `|`). **Not tested on an iPhone.**

## 33. `rr3_ios_community.py` (= Android `rr3_community.py` v2, 2026-11-10, i07)

The Community screen's buttons point at our links (issue #145; Tom,
2026-11-09), and Invite Facebook Friends opens Party Play (v2, #126). Every
link opens in the phone's browser, not logged in, after the screen's own
connection check, as on Android:

| Button (widget id) | Label | Link |
|---|---|---|
| Like us on Facebook (0x4e3a) | Join the Facebook community | https://www.facebook.com/share/g/1KJpECnfwj/ |
| Get Support (0x5254d3ea) | Real Racing 3 on Reddit | https://www.reddit.com/r/RealRacing3/ |
| Invite Facebook Friends (0x4e3d) | v2: Party Play (v1: hidden) | opens PartyPlayLocalScreen |
| Follow us on Twitter (0x4e43) | unchanged | https://x.com/RR3PR3official |
| Subscribe to our YouTube (0x4e45) | unchanged | https://www.youtube.com/@ProjectRessurection-3 |
| Follow us on Instagram (0x5fd172e8) | Join our Discord | https://discord.gg/project-resurrection-official-server-1482888689854971997 |
| Visit the R3 Website (0x5fd172f0) | Visit the PRR website | https://site.example.org/ |

The EA Help logo above Get Support (0x4e40) is hidden.

**The screen.** `FrontEnd2::CommunityScreen` (typeinfo 0x102b7e810, name
"N9FrontEnd215CommunityScreenE", base `9GuiScreen` 0x102b8ae50; vtable
0x102b7e528): click handler 0x100223ad4 (slot `+0x2b8`; the
GuiEventListener thunk 0x1002242dc `sub x0,x0,#0x220; b 0x100223ad4`),
setup 0x100224388 (slot `+0x210`; loads "CommunityScreen.xml" with
0x10029e568). Found by the strings: `CommunityFacebookLink`,
`...TwitterLink`, `...YouTubeLink`, `...InstagramLink`,
`...R3WebsiteLink` and EA's default URLs are referenced only from
0x100223c1c..0x100223ee0; "CommunityScreen.xml" from 0x1002243e0 and
0x100224450.

**The handler** (event 1 only, widget id at `+0x34`, as Android) has the
**same seven cases with the same ids** (compare chain 0x100223b30..
0x100223cb0 instead of Android's jump table). Each case starts with the
connection check `mov w0,#1; bl 0x1001452bc; cbz w0, 0x100224208` (=
Android `bl 0xcd906c`). The link cases then build the key and EA's
default on the stack, call 0x1000ed010 (GetString; out string at
`x29-0x80`) and join at 0x100223f2c: `sub x0,x29,#0x80; bl 0x10170a87c`,
free the string, exit. 0x10170a87c is **cc::LaunchExternalBrowser(const
std::string&)** (export-trie name; its body reads only the data pointer,
`csel` on bit 7 of `+0x17`, makes an NSString and calls UIApplication
`openURL:`), the twin of Android 0x1cbc61c. Get Support (0x100223b6c):
after the check, flag `[0x103255dd8] == 1` → tail call of
`[[0x103255dd0]]+0xc0` (the other help path), else 0x100223fc8: EA's help
URL (0x10014469c) opened with `cc::LaunchInternalBrowser` 0x10170a980 and
title `GAMETEXT_HELPSCREEN_SUPPORT`, error popup on failure (= Android
0xd6d704 with GOT 0x1f6e630). Invite (0x100223f48): check, 0x100807064,
the Facebook invite (= Android 0xd6d510). The exit 0x100224208 (stack
guard `[x29-0x28]`, epilogue, `ret`; 21 branches go there).

**Placement.** Android writes in place, in EA Help code it no longer
reaches. On iOS every game site is one word (`b`/`bl`) and all new code is
in the cave **0x102b52200..0x102b52a00** (zero in i00 and i06, r-x
`__TEXT` tail; the coordinator's slot). Every b/b.cond/cbz/tbz/adr in
`__text` was scanned: no branch targets a replaced word except the
dispatch into Invite's first word (wanted) and the setup's own flow.

| Site | Old (i00) | New (v1 and v2) | Android |
|---|---|---|---|
| 0x100223d60, Facebook case after its check | `bf7f38a9` `stp xzr,xzr,[x29,#-0x80]` | `b 0x102b52200` (fb) | 0xd6d350 |
| 0x100223cc0, R3 Website | `bf7f38a9` | `b 0x102b5220c` (web) | 0xd6d44c |
| 0x100223c00, Twitter | `bf7f38a9` | `b 0x102b52218` (tw) | 0xd6d578 |
| 0x100223e00, YouTube | `bf7f38a9` | `b 0x102b52224` (yt) | 0xd6d644 |
| 0x100223b78, Get Support | `888101d0` `adrp x8,0x103255000` | `b 0x102b52230` (sup, Reddit) | 0xd6d710 |
| 0x100223ea0, Instagram | `bf7f38a9` | `b 0x102b5223c` (dc, Discord) | 0xd6d748 |
| 0x100223f48, Invite, first instruction (v2 only) | `20008052` `mov w0,#1` | `b 0x102b52248` (pp) | 0xd6d510 |
| 0x100224408, setup | `d34d0c94` `bl 0x100537b54` | v1 `bl 0x102b52268`, v2 `bl 0x102b52278` (com_hook) | 0xd6de34 |
| 0x102b52200, cave | zero (784 bytes) | v1 752 bytes (md5 65a60f8aca4bbb67172e9e9fde690bdd) + 32 zero; v2 784 bytes (md5 1c8fbc425956706ef52d52040833c832), `asm/rr3_ios_community.s` | in place 0xd6db3c.. |

The tool computes each branch word from the addresses; read on a patched
i00: the eight words disassemble to the targets above.

**Stubs** (12 bytes each: `adr x9, url; mov x10, #len; b open`), **open**:
long std::string `{url, len, 0x80 | 1<<63}` at `x29-0x80` (the case's own
out string, the frame is the handler's), `bl 0x10170a87c`, `b 0x100224208`.
The game's join (which would `operator delete` the string) is not reached;
LaunchExternalBrowser copies the text into an NSString.

**pp (v2)**: `ldr x0,[x19,#0x138]; adrp/add x1, 0x10257707b
("PartyPlayLocalScreen"); bl 0x1007a5cb8; b 0x100224208`. Proof:
0x100207794 is the twin of Android 0xd51d7c (Party Play from the main
menu): `ldr x0,[x0,#0x138]; adrp/add x1,"PartyPlayLocalScreen"; bl
0x1007a5cb8; ldr [0x103251e60]; add x0,x8,#0x478; mov w1,#0x3c; mov
w2,#1; b 0x10075b440` against Android's `ldr x0,[x0,#0x158]; ...; bl
0x14a7f90; ...; #0x478; #0x3c; #1`. 0x1007a5cb8 has Android 0x14a7f90's
body (find the screen 0x1007a5a10, `strb wzr,[x0,#0x244]`,
`strb wzr,[x19,#0x470]`, `[x19,#0x3b8]` × 0x30 stack walk). 10 of its 31
callers pass a screen's `+0x138` (`ldr x0,[x19|x0,#0x138]` just before).
The screen manager offset `+0x138` vs Android `+0x158` is the same 0x20
shift as the widget parent (`+0x130` vs `+0x150`). x19 = the screen in
every case (0x100223b00). No connection check (Party Play is local, as
Android v2). PartyPlayLocalScreen is registered on iOS (0x1007b9e08).

**com_hook** (bl from 0x100224408): the replaced call first. The setup is
`mov x0,sp` (holds `this`), `w1 = 0x656a7c99`, `bl 0x100537b54` =
FindChild + Hide of the support ticket dot, the twin of Android 0xd6de28..
0xd6de34 `bl 0x106aa4c` (same id, same body: `ldr x0,[x0]`, vtable
`+0x28`, `b` Hide). Then relabel 0x4e32, 0x4e34, 0x5fd17249, 0x5fd1724c
(v2 also 0x4e3e "Party Play") and hide 0x4e40 (v1 also 0x4e3d). x19 = the
screen (0x100224398), x30 saved by the setup (0x100224390), x19 used
again at 0x100224410 (kept). relabel/hide: the same calls as
`rr3_ios_username_v3.s` btn (FindChild = CommunityScreen vtable `+0x28`
0x1004ff888, the same function as SettingsMenu's; `___dynamic_cast`
0x102271004, GuiComponent 0x102bbf3b0 → GuiLabel 0x102bc33a8, assign
0x102270998, SetText 0x100522cc0 with label `+0x220..+0x222`, delete
0x102270f08, Hide 0x100500c50).

**Not checked (left as on Android, harmless if wrong):** the label and logo
ids (0x4e32, 0x4e34, 0x5fd17249, 0x5fd1724c, 0x4e3e, 0x4e40) come from
Android's `CommunityScreen.gui`; the iOS layout is in the IPA and was not
read. The button ids in the iOS code are the same seven, so the same
layout is expected; a missing child is skipped. Whether the iOS layout
shows all seven buttons (Instagram/YouTube/website rows) is likewise not
known from the executable. The Discord logo over the Instagram button is
game data (left for later, as on Android). Labels are English in every
language. A Party Play race still needs two controllers or the debug
menu's Party Play > Force 2 Players.

Not ported: Android's `check` handling of prr-login v2 at Get Support (iOS
prr-login has no v2; v3 leaves the Community sites alone).

Tests: `ios/tools/tests/rr3_ios_community_test.py [i00]`: v1/v2 round
trips and switching, unknown bytes refused, branch words; unicorn from
each patched game word with the cave code and stubbed game functions:
every link case calls LaunchExternalBrowser once with `x0 = x29-0x80`
holding exactly its URL as a long string and ends at 0x100224208; v2
Invite calls OpenScreen(screen+0x138, "PartyPlayLocalScreen") then the
exit; the setup calls the ticket-dot hide with the game's x0/w1, sets the
four (v2: five) labels with their format bytes, hides 0x4e40 (v1 also
0x4e3d), skips missing children and returns to 0x10022440c; x19..x29 and
sp kept everywhere. With the i00 path it also checks the original bytes,
the zero cave and the Party Play name. On i06 (+ prr-login v3) community
v2 changes only the eight words and the cave; `--restore` gives back the
input md5. **Not tested on an iPhone.**

## 34. `rr3_ios_selector_p2p.py` (= Android `rr3_selector_p2p.py` v2, 2026-11-10)

The Debug Race Selector's P2P mode (mode 24) joins an MP room keyed by an
event that, as on Android, is -1000 + a leftover: any track meets any
track (issue #469, `docs/details/selector-p2p-details.md`). Same patch as
Android v2: the two OMP event builders use `-(track × 4096 + (laps & 0xff)
× 16)` when the slot is negative, the lap slider is on in P2P mode, and
P2P start copies the slider's laps where the builders read them. v1
(track only) is kept as `--version 1`; `check` knows both.

**How the iOS twins were found** (every word read in the i00 file):

| Android | iOS | Proof |
|---|---|---|
| selector start 0x9f5634, `cmp w1, #0x18` at 0x9f5664 | **0x100a6009c**, `cmp w1, #0x18` at 0x100a600dc | the function the selector-times hook lives in (section 23); its mode-24 branch has the same calls in the same order: `add x0, x8, #0xa50` + `bl` twice, car check, 0x100029748 (new encrypted int, = 0x991eac), 0x1000297c0 loop (= 0x992b40), 0x1000295cc(…, track) (= 0x992518), store into the holder, then the OMP call; callers 0x10024a720 (screen, `this` = screen+0x268) and 0x100a61e34 (ImGui, `this` = obj+8), as Android |
| track holder, GOT 0x1f6dc20 cell | **0x103250cf8** (plain global) | written by the start at 0x100a60150 `str x20, [x21]`; read at 0x1004549f0 → 0x100029548, `cmn w0, #1`, 0x1006115fc (track setter), reset at 0x100454a24: the twin of Android 0xf7add4..0xf7ae08 (StartMatch answer) |
| track-id getter 0x991c8c | **0x100029548** | same body (section 23); called on the holder's address at 0x1004549f8 as Android at 0xf7addc |
| OMP matchmaking 0xf76084 | **0x100450074** | the start's tail call `b 0x100450074` with x0 = [0x103250cf0] (OMP); `mov w1, #1 ; b` into 0x10045007c as 0xf76084 |
| builder 1 0xf761a0 | **0x10045015c** | the `bl` from 0x1004500e4 (vector path), `add x0, x0, #0x688`, then game → `+0x47a0` → `+0x188` → `ldr w20, [x8, #0x120]`, `ldrsw [x19, #0x4c8]`, `% 10` by 0x66666667, env 0x100454188, `madd #0x3e8`, `madd #0x64` |
| builder 2 0xf766ac | **0x100450658** | the tail call at 0x100450154 (empty-vector path), same load chain into x22/w26 and `ldrsw x27, [x0, #0x4c8]`, env call |
| mp = `[[game+0x54c0]+0x188]` | `[[game+0x47a0]+0x188]` | both builders' load chain (game = [0x103251e60]) |
| OMP slot `omp+0x4c8` | `omp+0x4c8` (same) | both builders (not the state +0x4cc) |
| env 0xf7a4a8 | 0x100454188 | called in both builders between the load and the madds, result × 100 |
| screen mode properties 0x9f636c (leaf) | **0x100a60f10** (leaf) | the only caller is the selector screen 0x10024a8e4 (`add x0, x19, #0x268`), then reads `[x19, #0x288]` = this+0x20; same mode table 0x1023bf440, same stores (`+0x20` 0x101 for modes 2/16/20, d0 into `+0x10` for 16, `+0x14` = 7 for mode 0, `+0x58`, `+0x22`, mask 0x20740); compiled with compares instead of Android's jump table |
| ImGui setup 0x9f6494.. | **0x100a60fb4** (mode part 0x100a61030..) | same code on `x19` with all offsets +8 (`[x19, #0x14]` mode index, `+0x28` slider bytes, `+0x1c`, `+0x60`, `+0x2a`, `+0x30`), the same as Android's ImGui copy |
| slider laps `this+0x10` | `this+0x10` | the race start reads it at 0x100a60948 `ldr w8, [x25, #0x10]` (x25 = this) |

**Sites**

| Address (file offset) | Old | New |
|---|---|---|
| 0x1004501b4 (0x4501b4) | `142141b9` `ldr w20, [x8, #0x120]` | `130a9c94` `bl 0x102b52a00` (A) |
| 0x100450694 (0x450694) | `da2241b9` `ldr w26, [x22, #0x120]` | `ea089c94` `bl 0x102b52a3c` (B; v1: `e7089c94` `bl 0x102b52a30`) |
| 0x100a60f78 (0xa60f78) | `1f400079` `strh wzr, [x0, #0x20]` | `c1c68314` `b 0x102b52a7c` (C) |
| 0x100a610bc (0xa610bc) | `7f520079` `strh wzr, [x19, #0x28]` | `74c68314` `b 0x102b52a8c` (D) |
| 0x100a600e4 (0xa600e4) | `00412991` `add x0, x8, #0xa50` | `6eca8394` `bl 0x102b52a9c` (E) |
| 0x102b52a00..0x102b52ab8 | zero | v2 code, 184 bytes, md5 `91d4f341930e86ac8e5248b491f4d173` (v1: 100 bytes, md5 `c57cba23c57297d00aae6c2dc443db9d`, rest of the 184 zero) |

v1 writes A and B (A's word is the same) and leaves C, D, E original.

**Code** (`ios/tools/asm/rr3_ios_selector_p2p.s`, build line there;
v1 = the same file with `--defsym V1=1`):

    ; A, 0x102b52a00 (builder 1)
    102b52a00  142141b9  ldr   w20, [x8, #0x120]   ; the replaced load (laps, from E)
    102b52a04  69ca84b9  ldrsw x9, [x19, #0x4c8]   ; the slot (x19 = omp)
    102b52a08  4900f8b7  tbnz  x9, #63, 102b52a10  ; slot < 0: the selector
    102b52a0c  c0035fd6  ret
    102b52a10  fd7bbfa9  stp   x29, x30, [sp, #-0x10]!
    102b52a14  fd030091  mov   x29, sp
    102b52a18  e03700d0  adrp  x0, 0x103250000
    102b52a1c  00e03391  add   x0, x0, #0xcf8      ; the track holder
    102b52a20  ca5a5397  bl    0x100029548         ; track id (x20 callee-saved)
    102b52a24  941e0012  and   w20, w20, #0xff
    102b52a28  946e1c53  lsl   w20, w20, #4        ; laps × 16
    102b52a2c  9432000b  add   w20, w20, w0, lsl #12  ; + track × 4096
    102b52a30  f403144b  neg   w20, w20
    102b52a34  fd7bc1a8  ldp   x29, x30, [sp], #0x10
    102b52a38  c0035fd6  ret

    ; B, 0x102b52a3c (builder 2)
    102b52a3c  da2241b9  ldr   w26, [x22, #0x120]
    102b52a40  69ca84b9  ldrsw x9, [x19, #0x4c8]
    102b52a44  4900f8b7  tbnz  x9, #63, 102b52a4c
    102b52a48  c0035fd6  ret
    102b52a4c  fd7bbfa9  stp   x29, x30, [sp, #-0x10]!
    102b52a50  fd030091  mov   x29, sp
    102b52a54  e03700d0  adrp  x0, 0x103250000
    102b52a58  00e03391  add   x0, x0, #0xcf8
    102b52a5c  bb5a5397  bl    0x100029548
    102b52a60  5a1f0012  and   w26, w26, #0xff
    102b52a64  5a6f1c53  lsl   w26, w26, #4
    102b52a68  5a33000b  add   w26, w26, w0, lsl #12
    102b52a6c  fa031a4b  neg   w26, w26
    102b52a70  e00313aa  mov   x0, x19             ; 0x100450698 reads [x0, #0x4c8]
    102b52a74  fd7bc1a8  ldp   x29, x30, [sp], #0x10
    102b52a78  c0035fd6  ret

    ; C, 0x102b52a7c (screen UI; 0x100a60f10 is a leaf: entered with b)
    102b52a7c  1f610071  cmp   w8, #0x18           ; w8 = the mode
    102b52a80  e9179f1a  cset  w9, eq
    102b52a84  09400079  strh  w9, [x0, #0x20]     ; laps slider on for P2P only
    102b52a88  3d397c17  b     0x100a60f7c

    ; D, 0x102b52a8c (ImGui UI)
    102b52a8c  1f610071  cmp   w8, #0x18
    102b52a90  e9179f1a  cset  w9, eq
    102b52a94  69520079  strh  w9, [x19, #0x28]
    102b52a98  8a397c17  b     0x100a610c0

    ; E, 0x102b52a9c (P2P start; x0 = this, x8 = game)
    102b52a9c  091040b9  ldr   w9, [x0, #0x10]     ; the slider's laps
    102b52aa0  0ad163f9  ldr   x10, [x8, #0x47a0]
    102b52aa4  4ac540f9  ldr   x10, [x10, #0x188]  ; mp
    102b52aa8  4a0000b4  cbz   x10, 102b52ab0      ; (iOS only) no mp: nothing written
    102b52aac  492101b9  str   w9, [x10, #0x120]   ; read by A/B inside 0x100450074
    102b52ab0  00412991  add   x0, x8, #0xa50      ; the replaced instruction
    102b52ab4  c0035fd6  ret

v1: A1 0x102b52a00 = A's first 9 words, `neg w20, w0, lsl #10`
(`f42b004b`), `ldp`, `ret`; B1 0x102b52a30 the same with w26 and
`mov x0, x19` (`fa2b004b`, `e00313aa`).

**Registers.** iOS loads the slot just *after* the hooked load (builder 1:
0x1004501b8 `ldrsw x8, [x19, #0x4c8]`; builder 2: 0x100450698 `ldrsw x27,
[x0, #0x4c8]`), where Android had it in x9 / x27 before: A and B read it
themselves from x19 (= omp: `mov x19, x0` at 0x10045017c / 0x10045067c).
At 0x1004501b4 every caller-saved register is dead (x8 is rewritten at
0x1004501b8, x9/x10 at 0x1004501bc.., x0 is not read before the env
getter, which takes no argument), so A saves nothing but x29/x30 (Android
saved x9..x11). At 0x100450694, x0 is read next, so B puts it back from
x19. C: w9 is written at 0x100a60f80 before any read (the 0x100a60fa8 path
returns without reading it). D: w9 is written at 0x100a610c8, or never read
again on the 0x100a610a0 path (up to the `ret` at 0x100a61190). E: x9, x10
are dead (0x100a600e8 is a call); 0x100a6009c saved x30 in its prologue.
x18 is never written.

**Differences from Android:** the slot is read in the cave; B restores x0;
the holder is reached with `adrp + add` (no GOT); A/B keep a frame record
(`mov x29, sp`); E skips the store when mp is null (Android stores
unconditionally; the builders read it unconditionally on both). The
events are the same as Android's.

**Test** `ios/tools/tests/rr3_ios_selector_p2p_test.py` (unicorn): runs
the game's own words (embedded from i00) around each site, original, v1 and
v2: builder 1 (0x1004501a0..0x1004501f0) and builder 2
(0x10045067c..0x1004506a4) with the track and env getters stubbed (they
clobber x1..x17): OMP slots give the original event and never ask for the
track; slot -1/-7 give -1000 + leftover, v1 -1000 - 1024 × track, v2
-1000 - 4096 × track - 16 × (laps & 0xff), env on top; the getter gets
0x103250cf8; callee-saved registers and sp as in the original run (but the
event register); builder 2's slot load still reads the slot. P2P start
(0x100a600d0..0x100a600e8): v2 stores this+0x10 at mp+0x120, x0 = game +
0xa50, then builder 1 gives the v2 key; null mp left alone. Mode
properties, screen leaf and ImGui part, all 31 indexes: v2 turns the laps
slider byte on for mode 24 only, everything else as original; v1 =
original. v2 keys for tracks 0..300 × laps 1..99 are distinct and ≥ 16
apart. The tool: round trip, v1 → v2 = v2, `--restore`, half-patched and
foreign files refused, hook targets, and the embedded code = the asm file
rebuilt (llvm-mc + ld.lld). Six broken versions of the code (B without
`mov x0, x19`, C on the wrong mode, E storing at the wrong offset, A
without the `& 0xff`, A with `tbz`, E without the null check) each fail it.

On i06 the tool changes only its 5 sites and the cave (`rr3_ios_build.py
patches` otherwise unchanged); `--restore` gives back i06's md5; v1
patched again gives exactly v2.

**Untested assumptions** (as on Android): the holder still holds the
picked track when the join is built; this+0x10 holds the slider's laps at
P2P start, also when C just turned the slider on; `[omp+0x4c8]` is negative
in the selector and never for OMP races; writing mp+0x120 is harmless for
its other readers. **Not tested on an iPhone.**

## 35. `rr3_ios_browser_links.py` (= Android `rr3_browser_links.py` v1, 2026-11-10): rr3:// links in the game's browser

Android twin: `tools/rr3_browser_links.py` v1 (`docs/details/browser-links-details.md`).
Issue #492 (#427). Not tested on an iPhone.

**Where the iOS browser asks about a link.** The WebView is Objective-C
(`RegisterLoadShouldStartCallback:`), but it only forwards to C++:
`cc::ui::WebBrowser::LoadShouldStartCallback` 0x1017309ec calls the
std::function at `this+0x28` (`ldr x0,[x0,#0x28]` ; vtable `+0x30`; none:
return true). `cc::WebBrowserManager::InitialiseBrowser` (0x101708820)
binds `cc::WebBrowserManager::LoadShouldStartCallback(int, const
std::string&)` 0x101709d8c into a std::function (0x101708f84 `adrp x9` /
`add x9,#0xd8c`, with `this` = x19), as Android's 0x1cbbaa0 is bound. Names
from `ios/tables/ios-symbols.csv`; proven by the code:

| iOS 0x101709d8c | Android 0x1cbbaa0 |
|---|---|
| `(this, int, const string& url)`: `mov x19,x2 ; mov x20,x0` | same |
| hook: `ldr x0,[x0,#0x40]`, cbz, vtable `+0x30`; false → return 0 (0x10170a0c0) | `this+0x40` std::function (`__f_` +0x60), false → 0x1cbbe60 |
| guards 0x1032eb378 / 0x1032eb398 init strings 0x1032eb360 = "close://" (0x10274389c, only code ref 0x10170a0ec) and 0x1032eb380 = "externalbrowser://" (0x1027438a5, only ref 0x10170a13c) | guards 0x1fc6e58 / 0x1fc6e60 |
| url == close:// (size + memcmp 0x1022725ac) → 0x10170a050 `ldr x8,[x20] ; ldr x8,[x8,#0x50] ; mov x0,x20 ; blr x8`, return 0 | close via vtable +0x50, return false |
| externalbrowser:// prefix (find 0x102270a28) → opens outside, return 0; else return 1 | same |

Those two strings are referenced nowhere else in the executable, so this is
the one place iOS handles close:// links.

**How the game takes a deep link on iOS.** "Main Menu|Enter Deep Link"
(0x1025877a1, ref 0x1003144e4) opens a text box (0x1002c6224, prompt
"Enter Deep Link (rr3:// will be added):" 0x102586258) whose std::function
(vtable 0x102b8ed90, call slot +0x30 = 0x1002cd410) does, like Android
0xa7c7ec..0xa7c85c:

    strlen/copy the text, insert(0, [0x1031d7ab0] = "rr3://" 0x1025c10b1)
    0x100144888(&text, &cmd, &params)   strncpy 0x200, strtok "://" (0x102571769),
                                        strcmp "rr3" (0x102571765), strtok "/" -> cmd,
                                        strtok "" -> params           (= Android 0xcd8768)
    0x100074d44()                       [[0x103251e60]+0x17f8], 0 without a game
                                                                    (= Android 0x10ab9c4)
    0x1007c0e6c(mgr, &cmd, &params, 0)  lookup 0x10024da28: toupper loop, 32 names at
                                        0x102b83200; MULTIPLAYERINVITE pointer at
                                        0x102b83268 = index 13      (= Android 0x14c7a7c)
    free the long strings with 0x102270f08 (operator delete stub)

**The patch (v1).**

| Address | i00 (read from the file) | Patched |
|---|---|---|
| `0x101709dc4` | `08df00d0` `adrp x8, 0x1032eb000` | `0f245114` `b 0x102b52e00` |
| `0x102b52e00..0x102b52ebc` | 188 zero bytes (cave slot 0x102b52e00..0x102b53200) | `asm/rr3_ios_browser_links.s` (47 words) |

At the site (right after the hook check): x19 = url, x20 = this; the
function's frame (0x90) is made; sp+0x00..0x2f is not live yet (first
written at 0x101709f64 / 0x101709f88); no stack guard in this function;
x8..x12 scratch (x8 set by the replaced adrp, x9..x11 set before read, x12
unused).

Cave:
1. iOS libc++ string: `ldrb w11,[x19,#0x17]`, sign bit = long form (data
   [x19], size [x19+8]); else data x19, size = that byte.
2. Size < 6, or the first 6 bytes are not `rr3://` (`0x3a337272` + `0x2f2f`,
   unaligned loads): the replaced `adrp x8, 0x1032eb000`, `b 0x101709dc8`.
   Upper case `RR3://` is not taken (as Android).
3. Two empty strings at sp+0 (cmd) and sp+24 (params), `bl 0x100144888(url,
   sp, sp+24)`, `bl 0x100074d44`; if it returns 0, skip the dispatch (iOS
   addition: Android v1 has no such check); else `bl 0x1007c0e6c(x0, sp,
   sp+24, 0)`.
4. Each string in long form (bit 7 of byte +0x17) is freed: `bl 0x102270f08`.
5. `ldr x8,[x20] ; ldr x8,[x8,#0x50] ; mov x0,x20 ; blr x8` (close, the
   same words as the close:// path 0x10170a050), then `b 0x10170a0bc`
   (`mov w0,#0` and the function's own epilogue: return false).

Cave words (little-endian, as the tool embeds them):

```
6b5e4039 681d0013 690640f9 6a0240f9 1f010071 29b18b9a 4ab1939a 3f1900f1
a3040054 4b0140b9 4c4e8e52 6c46a772 7f010c6b 01040054 4b094079 ece58552
7f010c6b 81030054 ff7f00a9 ff0b00f9 ffff01a9 ff1700f9 e00313aa e1030091
e2630091 89c65797 b7875497 a00000b4 e1030091 e2630091 e3031f2a fcb77197
e85f4039 68003836 e00340f9 1f78dc97 e8bf4039 68003836 e00f40f9 1b78dc97
880240f9 082940f9 e00314aa 00013fd6 83dcae17 c83c00b0 c4dbae17
```

Built with llvm-mc + ld.lld (build line in the .s), checked with
llvm-objdump. Does not overlap any other iOS tool (no tool writes
0x101709d8c..0x10170a218 or the slot); needs no other tool (`REQUIRES = []`).

**Emulator check** (`ios/tools/tests/rr3_ios_browser_links_test.py`,
unicorn): runs the game's own words 0x101709d8c..0x101709dc8 (prologue,
hook check, site) and 0x10170a0bc..0x10170a0d4 (return-false epilogue),
embedded in the test (checked against the i00 file when `RR3_IOS_EXE` is
set), with stubs for the parser, manager getter, dispatcher and operator
delete:
- rr3:// links (short and long cmd/params): parser with the URL and two
  empty strings, dispatcher with the manager, those strings and 0, exactly
  the long strings freed, close once with the browser, return 0, sp and
  x19..x29 as on entry; manager 0: no dispatch, rest the same;
- hook at this+0x40 says no: return 0, nothing else called; says yes: the
  rr3:// link is taken;
- https://, close://, externalbrowser://, "", "rr3:/", "rr3:x//",
  "rr3//x", "RR3://x", "rr3:/x/", a long https URL: reach 0x101709dc8 with
  x8 = 0x1032eb000, the same registers and frame bytes as the unpatched
  code, no stub called.
Also on a copy of i06-alpha: `check` reads `patched (@v1)`; only
0x101709dc4 and the cave changed (173 bytes differ); `--restore` gives the
i06-alpha bytes back; the other tools' `patches` entries are unchanged.

**Open points** (as Android, plus iOS):
- Thread: the WebView delegate runs on iOS's main (UI) thread; the debug
  entry calls the dispatcher from wherever the debug menu's text box
  callback runs. Whether the dispatcher is safe from the WebView's thread
  is only shown by a test on an iPhone.
- The hook at this+0x40 is asked first; who sets it is not traced. If it
  refused rr3://, the patch would never see the link.
- iOS may hand some rr3:// links to the app's URL scheme handler before
  the WebView delegate is asked (not checked); the patch only covers links
  that reach the C++ callback.
- Popup timing: the invite popup waits while another popup is up; the
  browser is closed first (as Android).

## 36. `rr3_ios_offline.py` (= Android `rr3_offline.py` v1, issue #309, 2026-11-10)

Twin of Android `tools/rr3_offline.py` v1 (`docs/offline-mode.md`,
`docs/details/offline-mode-details.md`, `analysis/offline-mode.md` §4, §6).
Every original value below was read from i00 (md5 `07616e0d…`). Static
work and an emulator run only; **not tested on an iPhone**.

### The flag

Byte **0x103251cb0** (`__DATA,__common`, zero at start), found and proven
by the debug-menu settings v5 port and checked again here:

- static label table: "System|GameText Errors: " (0x102587d8b, only code
  ref 0x100314eb0) is stored at `x20+0x1260` = 196 × 0x18 → entry 196;
- static handler table 0x102b90968 (16 bytes per entry): entry 0 =
  0x1002ba314 (Race Selector), entry 109 = 0x1002ba568 (Override Server
  Time, byte 0x103252c60), entry 196 = **0x1002bc3e4**;
- 0x1002bc3e4: `adrp x8,0x103251000; add x8,x8,#0xcb0; ldrb w9,[x8];
  eor w9,w9,#1; strb w9,[x8]; b 0x1002ec014` = Android 0xa6a91c
  (`ldr x8,GOT 0x1f6e5e0; ldrb; eor #1; strb; b 0xe32728`), same shape.

The new code reads it with `adrp x9,0x103251000; ldrb w9,[x9,#0xcb0]`.
The tool takes it from `rr3_ios_debug_menu.OFFLINE_FLAG` and asserts it is
this address (the code is linked for it); `patch` refuses a file unless
`rr3_ios_debug_menu.settings_version(d) == 5`.

### Sites

| Hook | iOS address | Original (i00) | New | Android twin | Confidence |
|---|---|---|---|---|---|
| H1 | 0x1016c67f0 | `88864039` `ldrb w8,[x20,#0x21]` | `84325294` `bl 0x102b53200` (h1) | 0x1cd59b0 | high |
| H2 | 0x101731e70 | `f40301aa` `mov x20,x1` | `ea845094` `bl 0x102b53218` (h2) | 0x1ce1c5c | high |
| H3 | 0x1017113a0 | `e00314aa` `mov x0,x20` | `b1075114` `b 0x102b53264` (h3) | 0x1cf53a8 | high |
| H4 | 0x1009a61b8 | `f40301aa` `mov x20,x1` | `33b48694` `bl 0x102b53284` (h4) | 0xbb0f00 | high |
| code | 0x102b53200..0x102b532c0 | 192 zero bytes | `asm/rr3_ios_offline.s` | 0xfec9c8 | — |

**H1, CC_AssetManager_Class::StartListDownload.** Proof: the string
"\n*** CC_AssetManager_Class::StartListDownload() : Asset download skipped -
load only!\n\n" (0x10274016c) has one code ref, 0x1016c67fc, right after
the test. iOS i00:

```
1016c67d4  ldr  w8, [x27, #0x28c]      ; assets done   (Android [x23,#0x28c])
1016c67d8  ldr  w9, [x27, #0x288]      ; assets total  (Android [x23,#0x288])
1016c67dc  cmp  w8, w9 ; b.ne 0x1016c67f0   ; else "all files up to date"
1016c67f0  ldrb w8, [x20, #0x21]       ; load only?    <- H1 (Android same offset)
1016c67f4  cmp  w8, #1
1016c67f8  b.ne 0x1016c6824            ; -> mov w1,#1; bl 0x1016c70bc (start download)
1016c67fc  adrp x0, ...; add x0, #0x16c ; "load only!" log, return
```

Same order and same offsets (+0x288/+0x28c, +0x21) as Android
0x1cd594c..0x1cd59ec. iOS tests `== 1` where Android tests `!= 0`, so h1
writes `w8 = 1` (not an `orr`) when the flag is set. x30 is saved in the
frame (epilogue `ldp x29,x30,[sp,#0x110]`), x9 is dead.

**H2, cc::HttpRequestManager::BeginPostLocked 0x101731e0c** (symbol
`__ZN2cc18HttpRequestManager15BeginPostLockedEPNS_20ActiveRequest_StructE`,
`ios/tables/ios-symbols.csv`; one caller, 0x101731da0). Proof: "CC:
HttpRequestManager - Failed to post HTTP request, shutting down"
(0x102746208, ref 0x101731e54) after the `ldrb w8,[x0,#0x58]; cmp w8,#1`
shutting-down test (Android: the same `+0x58` byte), and "CC: [%llu] %s
request [%s]" (0x10274624d, ref 0x101732018) printing the URL copied from
`ActiveRequest+0x10`. The first instruction after the shutting-down
return is `mov x20, x1` at 0x101731e70 (x1 = the ActiveRequest; Android
`mov x21, x0` at the same point, request in x1). x30 is saved in the frame,
x0 is kept (the next instruction is `mov x21, x0`), x9..x13 are scratch.

On iOS the request is sent by **cc::AppleHttpRequestWorker** (ctor
0x10172ed54, only constructed here via 0x10172f548 at 0x101731f20), not
Java: one shared `NSURLSession` (`defaultSessionConfiguration`,
`setTimeoutIntervalForRequest:` from a Cloudcell config value when
non-zero, `setRequestCachePolicy:`, `sessionWithConfiguration:delegate:
delegateQueue:`), then per request `requestWithURL:` with the URL from
**cc::AppleHttpRequestWorker::GetUrl 0x10172f080**, which reads the
std::string at `[worker+8]+0x10` (= ActiveRequest+0x10; size byte +0x27)
and calls `URLWithString:`; then `setHTTPMethod:`, headers, body,
`dataTaskWithRequest:completionHandler:`, `resume`. (Selectors read from
the `__objc_stubs` the calls go through.) So rewriting ActiveRequest+0x10
before the worker is made changes the URL NSURLSession connects to.

Apple libc++ string at +0x10: long when bit 7 of byte +0x27 is set
(pointer +0x10, size +0x18, capacity|1<<63 +0x20; capacity ≥ 23), short
otherwise (text at +0x10, size byte +0x27). h2 writes the 20 bytes of
"http://127.0.0.1:1/" + NUL into the buffer and size 19.

Fails fast: the URL is a numeric loopback address, so no DNS; port 1 on
127.0.0.1 has no listener, so the kernel answers the SYN with a reset at
once and NSURLSession reports `NSURLErrorCannotConnectToHost` to the
completion handler (the default configuration does not set
`waitsForConnectivity`, and the loopback interface is always up, so it does
not wait). If App Transport Security refused cleartext HTTP to that
address, the task would also fail at once (`-1022`) before connecting; our
`cc-local` HTTP syncs already work, and either way nothing leaves the
phone. Loopback is not "local network", so the iOS 14 local-network
permission prompt does not apply. Reasoned, not measured on an iPhone.

**H3, cc::ConnectionTypeManager::GetConnectionType.** iOS has no Java
`NetworkStatusMonitor`: reachability comes from `SCNetworkReachability`
(callback 0x101711300 maps the flags to 1 none / 2 Wi-Fi / 3 / 4 / 5 and
calls the setter through vtable +0x30). Proof of the twin:

- symbols `cc::ConnectionTypeManager::{ConnectionTypeManager 0x101711230,
  Initialize 0x101711288, GetConnectionType 0x101711348 (+thunk
  0x10171137c), SetConnectionType 0x1017113b0}`;
- the setter logs "CC: Cloudcell is Online" (0x1027446d9, ref
  0x1017113ec) and "CC: Cloudcell is Offline" (0x1027446bf, ref
  0x101711448), as Android's 0x1cf53b4; state word `+0x88` under the mutex
  `+0x90` (Android +0x68/+0x6c), initial state 6 (ctor `mov w9,#6; str
  w9,[x0,#0x88]`, as Android);
- vtables: main 0x102c62218 (slot 5 = 0x101711348, getter; Android slot 5
  0x1cf5344), second base at +0x78 0x102c62268: +0x10 Initialize thunk,
  **+0x18 = 0x10171137c** (getter), +0x20 = 0x101711510 (setter) =
  Android's interface +0x10 / +0x18 (0x1cf537c) / +0x20.

0x10171137c is a full function like Android 0x1cf537c (`stp x20,x19,
[sp,#-0x20]!; stp x29,x30,[sp,#0x10]; lock [x0+0x18]; ldr w20,[x19,#0x10];
unlock; mov x0,x20; ldp x29,x30,[sp,#0x10]; ldp x20,x19,[sp],#0x20; ret`).
Hook: `mov x0,x20` at 0x1017113a0 → `b h3`, which does `mov x0,x20`, sets
`w0 = 1` when the flag is set, then the function's own epilogue. As on
Android only the interface getter is hooked (the main getter 0x101711348
has no direct `bl` caller; it is vtable slot 5, as on Android). Readers
were not re-counted on iOS.

**H4, the OMP master connect 0x1009a619c.** Proof: it logs with the string
"ConnectInternet" (0x1025e92ca, `ldr x0,[x0,#0x160]; adrp/add x1`) exactly
as Android 0xbb0ed8 (`ldr x0,[x0,#0x160]`, "ConnectInternet" 0x4269c6),
takes the host C string in x1, copies it into a std::string and connects by
IPv4 (`mov w1,#2; mov w3,#0xea60` at 0x1009a625c) then by name (`mov
w2,#0xea60` at 0x1009a630c) — the two port words `rr3_ios_omp.py` `host`
already maps to Android 0xbb0f88 / 0xbb1020. One caller (0x100480ed4).
Hook `mov x20,x1` at 0x1009a61b8 → `bl h4` (x30 saved at 0x1009a61b0; x8,
x9 dead: x8 is reloaded at 0x1009a61c0). h4 sets x20 = "127.0.0.1" (in the
cave) when the flag is set. Not touched: the host table
0x102bf9ab0..0x102bf9b10, the host string 0x1025e95f3, the port words and
the table readers 0x1009a9334/0x1009a9348.

### Left out: H5

Android H5 hooks the cached MAC getter 0x1cbfed0 so Java
`GetDeviceMacAddress()` is never called, because the attest dex starts
`PrrAttest` (which sends `/prr/attest`) from there. iOS has no dex, no
`GetDeviceMacAddress` string, no `PrrAttest` / `prr/attest` string and no
attestation code (`ios/analysis/ios-attestation.md`: App Attest is
research only). Nothing to stop, so no hook; the iOS "Mac Address"
device-info string (0x102742fd9) is a local value, not traffic.

### New code (0x102b53200, 192 bytes, `asm/rr3_ios_offline.s`)

```
102b53200 h1: ldrb w8,[x20,#0x21]; adrp x9,0x103251000; ldrb w9,[x9,#0xcb0]; cbz w9,1f; mov w8,#1; 1: ret
102b53218 h2: mov x20,x1; adrp/ldrb flag; cbz w9,9f
              ldrb w10,[x1,#0x27]; tbz w10,#7,1f
              ldr x12,[x1,#0x10]; mov x10,#19; str x10,[x1,#0x18]; b 2f      ; long
          1:  add x12,x1,#0x10; mov w10,#19; strb w10,[x1,#0x27]            ; short
          2:  adr x13,url; ldp x10,x11,[x13]; stp x10,x11,[x12]; ldr w10,[x13,#16]; str w10,[x12,#16]
          9:  ret
102b53264 h3: mov x0,x20; adrp/ldrb flag; cbz w9,1f; mov w0,#1
          1:  ldp x29,x30,[sp,#0x10]; ldp x20,x19,[sp],#0x20; ret
102b53284 h4: mov x20,x1; adrp/ldrb flag; cbz w9,1f; adr x20,loopback; 1: ret
102b532a0 url: "http://127.0.0.1:1/\0"   102b532b4 loopback: "127.0.0.1\0"
```

Words (as the tool embeds them):
`88864039e93700d029c172394900003428008052c0035fd6f40301aae93700d0
29c17239e90100342a9c4039aa0038362c0840f96a0280d22a0c00f904000014
2c4000916a0280522a9c0039ad020010aa2d40a98a2d00a9aa1140b98a1100b9
c0035fd6e00314aae93700d029c172394900003420008052fd7b41a9f44fc2a8
c0035fd6f40301aae93700d029c172394900003414010010c0035fd61f2003d5
687474703a2f2f3132372e302e302e313a312f003132372e302e302e31000000`

Build: `llvm-mc -triple=aarch64 -filetype=obj rr3_ios_offline.s -o o.o;
ld.lld -Ttext=0x102b53200 --defsym=OFFLINE_FLAG=0x103251cb0 -e h1 -o o.elf
o.o; llvm-objcopy -O binary --only-section=.text o.elf o.bin` (the test
re-links it and compares).

### Test

`ios/tools/tests/rr3_ios_offline_test.py`: unicorn runs each hook from a
stand-in with the real frame, flag 0 and 1 (H1 byte 0/1; H2 short and long
URL, x0/x20 kept, method string untouched; H3 states 1/2/4/6 and the
epilogue; H4 host), on a synthetic file: refused without debug-menu settings and on settings
v4, `offline` on settings v5, re-patch, restore, unknown bytes refused, and
the asm re-link. On a copy of i06-alpha: `rr3_ios_debug_menu.py --parts
settings` (v5), then this tool: 181 bytes change, all inside the five
sites (0x1009a61b8..0x102b532bc); `rr3_ios_build.py patches` is unchanged
apart from `offline` once the tool is in its TOOLS list.

### Not covered (as Android)

The SDKs' own traffic (Firebase, ads, Helpshift, AppLovin, ...) and the
OMP master's DNS lookup at start. Pin date is part of debug-menu settings
v5, not of this tool.

## 37. `rr3_ios_lts_filter.py` v1.0 (iOS only, Simon's i09 edit, issues #544, #400, 2026-11-12)

**Why:** with every LTS record enabled, the game requires the art of all of
them at start, including 171 old series whose iOS art no longer exists in
any set we have (Simon's list, #544). The start-up download then stalls
(1.2 GB fresh, 274 MB after sideloading). Simon (the iOS dev team) wrote
this filter by hand into i09-alpha. It keeps only the series whose folder
is in the iOS LTS art. **His test on i09:** the stall is gone, and a listed
series downloads its art and plays (Senna drag race, 309 MB).

| Site | Old (i00) | New |
|---|---|---|
| 0x1002e8794 | `ldr w8, [x0]` (`080040b9`): the record type, in the loop over LTS records (next record: 0x1002e8754) | `b 0x102b53300` (`dbaaa114`) |
| 0x102b53300..0x102b53998 | zeros | 168 bytes of code (`ios/tools/asm/rr3_ios_lts_filter.s`), FNV-1a-64 basis `0xcbf29ce484222325` and prime `0x100000001b3`, 188 u64 hashes |

**What the code does:**
- A record of type 2 goes on as before.
- Any other record: the basename of its folder string is taken (record +0x20, an Apple libc++ `std::string`; the text after the last `/` or `\`). It is lowercased (A-Z only) and hashed with FNV-1a-64.
- If the hash is in the table, the record goes on: back to 0x1002e8798 (`cmp w8, #1`) with w8 = its type.
- Otherwise, or when the folder is empty, the record is skipped (0x1002e8754).

**The table's names:**
- Known so far: `weekly_time_trial`, `mastare_xjr9lm`, `porsche_963_lmdh`, `f1_2023_ferrari`, `f1_2023_williams`, `f1_2023_aston_martin`, `f1_2023_alfa_romeo`.
- None of the 152 folder names in Simon's list of 171 missing series is in it.
- The rest needs the list of LTS folders in the iOS art.

**Slot:** 0x102b53300..0x102b54000 is zeros in i00. `rr3_ios_offline.py`'s code ends at 0x102b532c0, so its slot now ends at 0x102b53300 (it was 0x102b53800).

**Since v1.1** (2026-11-26) this is `--version 1`; the default is v2 (`lts-filter@v2`, section 76: every LTS but 7).

**Test:** `tests/rr3_ios_lts_filter_test.py` runs the cave in unicorn on game-like records (short and long strings, `/` and `\`, upper case, empty) and does a patch, check and restore round trip. **The bytes are Simon's**: i09 rebuilt with the tools is byte-identical (`28bd72f3…`).

## 38. `rr3_ios_debug_menu.py` part `trim` v8 (Simon's i09 edit, issue #544, 2026-11-12)

As v7 (section 32), plus Simon's three changes:

| Site | Old | New |
|---|---|---|
| 0x102b51400..0x102b51595 | zeros (v7: 388 bytes) | filter v8, 405 bytes: v7's, with two more kept prefixes **`LTS|`** and **`Car Market|`** |
| 0x1002e0c68 (k = 1, Setup Car Market cheats, `bl 0x1002e2270`) | `82050094` | **kept** (v6/v7 turn it into `nop`) |
| 0x1002e23a0 (in that setup, the end of its first entry loop) | `b.eq 0x1002e2690` (`80170054`) | `b.eq 0x1002e288c` (`60270054`): past the third entry group (labels `[0]|[1]|[2] [3] [4]`), so only the first group (`[0]|[1]|[2] [3]`) is built |

The other sites are as v7. Every revision is now checked over v8's 405 bytes (v6 and v7 end in zeros there). `tests/rr3_ios_debug_menu_test.py` runs the v8 filter in unicorn: it keeps v7's list plus `LTS|…` and `Car Market|…`. Android has no trim v8. **On an iPhone:** in i09 (Simon); not tested by us.

## 39. `rr3_ios_debug_menu.py` parts `settings` v6 and `trim` v9 (Simon's i11 edit, 2026-11-13)

Simon (the iOS dev team) made two edits inside this tool's own code. Both jump into `rr3_ios_graphics.py`'s code (section 40), so they are **not the defaults**: they are written only with `--settings-version 6` / `--trim-version 9`, together with that tool.

| Site | v5 / v8 | v6 / v9 |
|---|---|---|
| 0x102b51704 (settings load: `strb w13, [x8]`) | `0d010039` | `b 0x102b53db4` (`ac090014`): stores the byte as before, and also takes bits 2 and 3 of the file's flag word into the Framerate Target (0x10332f700) and Max Graphics (0x10332f710) bytes; marks the file read (0x10332f711) |
| 0x102b51798 (settings save: `stp w10, w8, [x0, #0x10]`) | `0a200229` | `b 0x102b53ddc` (`91090014`): ORs the two bytes into bits 2 and 3, then the same `stp` |
| 0x102b51444 (trim filter, keep path: `sub sp, sp, #0x1a0; b 0x1002dfcac`) | `ff8306d1193a5e17` | `b 0x102b53d50; nop` (`430a00141f2003d5`): a label starting `PRR|Fram` is kept only when the screen does 120 Hz; then the same two instructions |

The settings file format is unchanged; bits 2 and 3 of its flag word were zero before. `rr3_ios_offline.py` accepts settings v5 or v6 (same `PRR|Offline` entry). **On an iPhone:** in i11 (Simon); not tested by us.

## 40. `rr3_ios_graphics.py` v1.0 (iOS only, Simon's i11 edit, 2026-11-13)

**Framerate Target** (60 or 120 FPS on 120 Hz screens) and **Max Graphics**, written by hand by Simon for i11-beta. The tool writes his bytes; i11 rebuilt with the tools is byte-identical (`59daec6b…`, with the tag fixed to `PRR i11-beta`). The effects below are read from the instructions; **only Simon has run it.**

| Site | Old (i00) | New |
|---|---|---|
| 0x10258802d | `System|Toggle Framerate Cap - Capped:` | `PRR|Framerate Target (60 in TT/OMP): ` (same length) |
| 0x100931350 | the Toggle Framerate Cap handler's first instruction | `b 0x102b53b84`: flip 0x10332f700, reset the applied rate, save the settings file, re-apply |
| 0x100931374..0x100931380 | the cap getter | return the byte 0x10332f700 |
| 0x1002ec414..0x1002ec424 | the entry's values "No" / "Yes" | "60 FPS" / "120 FPS" (strings in the new code) |
| 0x10092876c | the game's frame-rate change | `b 0x102b53b28`: pick 60 or 120 (0x102b539d0) and apply it (0x102b53a28) |
| 0x1009266e8 | display-link setup, `mov x0, x21` | `bl 0x102b53b50`: apply the rate when it differs from the last one applied (0x10332f704) |
| 0x1006e3410..0x1006e3424 | frame-time function 0x1006e3408's float clamp | for s0 > 0, return `[[x0 + 8]]` (not traced further) |
| 0x100314fc4..0x100314ffc | the `System|Show Load State` entry's label (25-byte buffer) | a 32-byte buffer with `PRR|Max Graphics (restart): ` |
| 0x1002bae78..0x1002bae94 | that entry's handler | flip 0x10332f710, then `b 0x102b51820` (settings v5/v6 `toggle_saved`: save the file) |
| 0x1002ec7fc..0x1002ec80c, 0x1002ec820 | that entry's value | read 0x10332f710; shown ON while it is 0 |
| 0x1007297b4 | graphics settings init | `b 0x102b53bec`: once the settings file is read, while Max Graphics is ON, set a block of quality fields of the settings object (bytes +0x21..+0x1b1 to 1, some words to 0, -1 or 1.0f), then two setters (0x10091d8b4 with 0, 0x10091d8c0 with 1); back to 0x1007297b8 |
| 0x10092623c, 0x1009262b8, 0x1009271c0 | `bl` quality getters | `mov w0, #4` / `#1` / `#1` |
| 0x100926ff0 | `bl` scale getter | `fmov s0, #1.0` |
| 0x10092721c | `bl` texture-size getter | `mov w0, #0x200` |
| 0x102b539a0..0x102b53e68 | zeros | the new code and strings, 1,224 bytes |

**The new code** (0x102b539a0, slot to 0x102b54000):
- **Strings:** `60 FPS`, `120 FPS`, `setPreferredFrameRateRange:`, `PRR|Max Graphics (restart): ` and the filter's `PRR|Fram` key.
- **120 Hz check (0x102b53cc0):** UIScreen `maximumFramesPerSecond >= 120`, cached in 0x10332f712.
- **Rate choice:** 120 only on such a screen with Framerate Target set, else 60.
- **Apply:** the selector on the game's display link, with the range min/max/preferred 30/60/60 or 60/120/120 (selector cached in 0x10332f708; -1 when the link doesn't respond to it).
- **Unused bytes:** an earlier copy of the settings hooks at 0x102b53bc0..0x102b53be8, kept as written.

**Flag bytes:** 0x10332f700 (Framerate Target), 0x10332f704 (rate applied), 0x10332f708 (selector), 0x10332f710 (Max Graphics), 0x10332f711 (settings file read), 0x10332f712 (120 Hz cache). They are in the zero-filled tail of `__DATA` after `__bss` (which ends at 0x10332f6d0).

**The tool:** refuses unless the debug menu has `settings@v6` and `trim@v9` (v1.1: or `trim@v11`, section 41).

**Test:** `tests/rr3_ios_graphics_test.py` checks the branch targets, that the code touches only flag bytes 0x700..0x712, the strings, the refusal, and a patch/restore round trip.

**Not known:**
- whether Time Trials and OMP really stay at 60, as the label says;
- what each quality field and getter controls.

## 41. `rr3_ios_debug_menu.py` v1.7: `menu` v2, `nophysfix`, `nowin`, `trim` v10/v11 (= Android b56, 2026-11-13)

The b56 debug-menu changes. Not tested on an iPhone.

**`menu` v2** (= Android menu v2, issue #635, anti-cheat): the corner-tap
release handler 0x100541430 (= Android 0x10e8dbc), which every corner tap
of the main menu and of the pause menu goes through, reads the gate byte
at 0x10054146c and counts the tap when it is 1 (0x100541470 `cmp w8,#1;
b.ne`). v1 wrote `mov w8,#1`; v2 calls a check that returns w8.

| Address | i00 | v1 | v2 |
|---|---|---|---|
| 0x10054146c | `08845539` `ldrb w8,[x0,#0x561]` | `28008052` `mov w8,#1` | `e5419894` `bl 0x102b51c00` |
| 0x102b51c00..0x102b51c9c | zeros | zeros | the check, 156 bytes (`ios/tools/asm/rr3_ios_debug_menu_gate.s`) |

The other three `menu` sites (0x100541258, 0x100541278, 0x1005412a0, the
open function) are v1's in both. The check returns 0 (blocked):
- in an OMP match: OMP state `[[0x103250cf0]+0x4cc]` in 3..8 (as `omp`
  `stock`);
- in a running race (`[[0x103251e60]+0x10070]` != 0, Android +0x10d88)
  whose race mode `[game+0xff58]` (Android +0x10c78) is 24 (online, Race
  Selector P2P too), or 18 (Time Trial) with an event (`[game+0x10680]`,
  Android +0x113a0) other than the Race Selector's (id 18130), or whose
  event stream `[[event+0x130]+0x108]` has type `+0x30` == 7 (LTS: WTT,
  TTC, community, Seasons rounds).
The race-mode offset: iOS has 189 `mov wN,#0xff58` (48 followed by `cmp
#0x18`), Android 207 `mov wN,#0xc78; movk #1,lsl 16` (54); the shift
-0xd20 is the event's. The handler saved x30 and keeps only x19 and w8
after the call; the check is a leaf using x9..x15. Test: an emulator run
over every case (`tests/rr3_ios_debug_menu_test.py` `gate_test`).

**`nophysfix`** (= Android, #635, #613): the pause tweak panel's "Fix
Physics Steps" (label 0x1025d210e, made at 0x1007d8b0c) is a std::function
(vtable 0x102bdfe70) whose call operator 0x1007e01e8 flips the byte
0x10324f640: the same 6 instructions as Android 0x14e935c.

| Address | i00 | Patched |
|---|---|---|
| 0x1007e01e8 | `685301f0` `adrp x8, 0x10324f000` | `c0035fd6` `ret` |

**`nowin`** (= Android, #606 A8): the pause tweak panel's "Win" (label
0x10259eb50, button made at 0x1007d7954) runs the member function
0x1007df44c, bound just before (0x1007d78b4, its only reference); its code
is Android 0x14e889c's (race object, 0x1005c32b4(x, 1), close the panel
+0x270 / Android +0x290). The callback bound after the button
(0x1007da7f4) is the next button's (Lose; Android 0x14e2af0).

| Address | i00 | Patched |
|---|---|---|
| 0x1007df44c | `f44fbea9` `stp x20,x19,[sp,#-0x20]!` | `c0035fd6` `ret` |

**`trim` v10** (the default; = Android trim v9, #690 and #717): Android
v9's prefix list, byte for byte (each label checked in i00: the same
counts as in Android's lib): Time Trials > Time Penalty hidden (the other
Time Trials labels listed in full), LTS and Car Market (as iOS v8: the
call 0x1002e0c68 kept, its first entry group only), Quests 48, Car 60,
61, 68, 72, 76, 77, Customisation 239, 240, 242, 243, 245 and Character >
Wallet. The list is 775 bytes, too long for the slot
0x102b51400..0x102b51600 (settings v5 follows), so it sits at 0x102b4ec00
after `__eh_frame`; the filter code stays at 0x102b51400 (96 bytes; only
its `adr x10, prefixes` at +0x14 changes, `6a020010` -> `6abffe10`), so
`skip` stays at 0x102b5144c.

| Address | v8 | v10 |
|---|---|---|
| 0x1002dfca8 | `b 0x102b51400` | same |
| 0x102b51400..0x102b51460 | filter code | same but +0x14 `adr x10, 0x102b4ec00` |
| 0x102b51460..0x102b51595 | v8's prefixes | zeros |
| 0x102b4ec00..0x102b4ef07 | zeros | Android v9's prefixes (`ios/tools/asm/rr3_ios_debug_menu_filter_v10.s`) |
| call nops, Car Market loop, label edits | v8's | same |

**`trim` v11** = v10 with v9's keep path (+0x44 `b 0x102b53d50; nop`)
through `rr3_ios_graphics.py`'s check. That check's `cbz` back to `skip`
(0x102b5144c) still lands right because the code did not move;
`rr3_ios_graphics.py` v1.1 accepts v9 or v11.

## 42. `rr3_ios_mtx.py` v1.1 part `online` (= Android `rr3_mtx.py` v2, issue #634, 2026-11-13)

Store purchases with no connection. Before MTXManager's purchase
(0x100af13e0 / 0x100af13f0 = Android 0xb84344 / 0xb84354), each Buy calls
EA's connection check 0x100144e60 (= Android 0xcd80c0: feature 24 via
0x10016d020, the community gate 0x100745db8, reachability
`[0x103287ff0]` vfunc +0x98 then +0x18; the popup
`GAMETEXT_PROMPT_CONNECTION_ERROR` 0x1025714d8 is loaded at 0x100144f5c;
a pass returns 1 at 0x100144f4c). Found from the popup strings, then every
`bl` to the check followed by a purchase call.

| Address | i00 | Patched | Android | Where |
|---|---|---|---|---|
| 0x10038adf4 | `1be8f697` `bl 0x100144e60` | `20008052` `mov w0,#1` | 0xee4e9c | Store Buy (purchase 0x10038ae80) |
| 0x100b406fc | `d911d897` `bl 0x100144e60` | `20008052` | 0xa09098 | Purchase/Restore screen, `BTN_PURCHASE` (purchase 0x100b4077c) |
| 0x1009b0ba0 | `b050de97` `bl 0x100144e60` | `20008052` | 0xaf0618 | StorePackCard2 (purchase 0x1009b0d20) |
| 0x10038c260 | `0e000094` `bl 0x10038c298` | `20008052` | 0xee63b4 | store opening with no pack listed (0x10038c298 = Android 0xee6540 calls the check at 0x10038c2d8) |

Not changed: Restore (`BTN_RESTORE`, check at 0x100b407d0) and the ~50
other callers, as on Android. `store@v2`; `--version 1` writes v1
(`store`). Not tested on an iPhone.

## 43. `rr3_ios_no_gplay.py` v1.1 parts `keep` and `fblogin` (= Android `rr3_no_gplay.py` v3 / v4, issues #627, #464, 2026-11-13)

**`keep`** (#627): `cc::social::AchievementManager::OnEvent` 0x1017230f0
(vtable 0x102c62f98 +0x90) and its thunk 0x101723130 (+0xb8) handle CC
event 7 (social authenticator changed): +0x80 `ClearUnlockedAchievements`
0x101722bf8 (`[this+0xc0]=[this+0xb8]`), then +0x88
0x101722c04, which sends the now empty unlocked list to CC (request
0x14/0x1dc; its callback 0x101722e04 unlocks each id of the reply). After
that every achievement counts as new again. Event 7 comes from
LegacyManager / FederatedManager `AuthenticationFinished` (0x10172d028 /
0x10170e4c0, dispatcher 0x101723b9c(7)); on iOS `prr-social` setting the
Facebook-slot user triggers it, as on Android. Same code shape and vtable
slots as Android 0x1d0a638 / 0x1d0a678.

**`fblogin`** (#464): the Settings social refresh 0x100807ea4 (= Android
0x1515764). Logged out (0x100807fdc `cbz w20`) it shows Login (+0x2c0) and
hides Logout; the free-gold banner (`GAMETEXT_FACEBOOK_LOGIN_FREE_GOLD`) is
hidden at 0x1008080e4 and shown again unless `tbnz w20` at 0x1008080e8
skips it. The Logout button (prr-login v3/v4's PRR button) is not touched.

| Part | Address | i00 | Patched |
|---|---|---|---|
| keep | 0x1017230f0 | `3f1c0071` `cmp w1,#7` | `c0035fd6` `ret` |
| keep | 0x101723130 | `3f1c0071` `cmp w1,#7` | `c0035fd6` `ret` |
| fblogin | 0x100807ff0 | `a8e2f397` `bl 0x100500a90` (Show Login) | `18e3f397` `bl 0x100500c50` (Hide) |
| fblogin | 0x1008080e8 | `94040037` `tbnz w20,#0,0x100808178` | `24000014` `b 0x100808178` |

Default `keep,fblogin` (`no-gplay=keep+fblogin`); `fblogout` (v1.0,
0x100807fe8) stays a part, not in the default, and is now refused when
prr-login v3/v4's hook (0x10080725c) is present. Not known: what our CC
answers to 0x14/0x1dc; whether a Game Center player change posts event 7;
the third social row (probably Game Center) keeps its Login button (2026-11-26: it is the Apple pair; iOS has no Game Center button, section 72). Note:
Android's docs (no-gplay-details §2b) call +0x88 "Save"; on both it is
this refresh. Not tested on an iPhone.

## 44. `rr3_ios_selector_p2p.py` v1.1, `selector-p2p@v3` (= Android `rr3_selector_p2p.py` v3, issue #689, 2026-11-13)

v2 gave the selector its own event only while the OMP slot `[omp+0x4c8]`
was below 0; after an OMP race in the same session the slot stays set and
the selector sent `slot*1000+laps` (an OMP room). v3 marks the selector's
own matchmaking call. On iOS the selector start 0x100a6009c tail-calls the
matchmaking (0x100a6019c `b 0x100450074`; Android: a `bl` at 0x9f5700);
only the P2P path reaches it. The other callers of 0x100450074
(0x1003d3194, 0x100796688, 0x100797124, 0x10079bc58) are unmarked, so OMP
races are never changed.

| Address | i00 | v3 |
|---|---|---|
| 0x1004501b4 | `142141b9` `ldr w20,[x8,#0x120]` | `bl 0x102b52a00` (A3) |
| 0x100450694 | `da2241b9` `ldr w26,[x22,#0x120]` | `bl 0x102b52a54` (B3) |
| 0x100a60f78 | `1f400079` `strh wzr,[x0,#0x20]` | `b 0x102b52aac` (C, as v2) |
| 0x100a610bc | `7f520079` `strh wzr,[x19,#0x28]` | `b 0x102b52abc` (D, as v2) |
| 0x100a600e4 | `00412991` `add x0,x8,#0xa50` | `bl 0x102b52acc` (E, as v2) |
| 0x100a6019c | `b6bfe717` `b 0x100450074` | `b 0x102b52ae8` (F, new) |
| 0x102b52a00..0x102b52b40 | zeros | 320 bytes (`ios/tools/asm/rr3_ios_selector_p2p.s`) |

- **F** (entered by `b`, x0 = omp): mp = `[[[0x103251e60]+0x47a0]+0x188]`;
  if not null, `[mp+0x120] = 0x5e1e0000 | laps`; `bl 0x100450074`; then
  `[mp+0x120] &= 0xff` whatever happened; return.
- **A3 / B3**: the replaced load; if the marker is there, laps, track
  (0x100029548 on 0x103250cf8), the event `-(track*4096 + laps*16)`, x8 /
  x27 = -1, and return to lr+4 (past the builders' slot loads at
  0x1004501b8 / 0x100450698). Event = `-1000 + env*100 - 4096*track -
  16*laps`, the number Android v2/v3 and iOS v2 send.
- The marker never leaves the phone: the servers see the same numbers as
  from Android. Assumed as on Android: the builder runs inside the call,
  nothing else reads `[mp+0x120]` meanwhile.
`--version 2` / `1` write v2 / v1. Not tested on an iPhone.

## 45. `rr3_ios_lb_tab.py` v1.0 (= Android `rr3_lb_tab.py` v1, issue #609, 2026-11-13)

Event leaderboards open on Global, not Friends. The leaderboard set-up
0x100254c84 (Android 0xda2780) takes the tab in w6 (0 Global, 1 Friends, 2
Group) and calls the open/redraw 0x100255398 (Android 0xda2e24; found from
the `BTN_GLOBAL_ON` / `BTN_FRIENDS_ON` / `BTN_GROUP_ON` strings
0x10258108f / 0x10258109d / 0x1025810ac). Of its six callers five pass 0;
EventLeaderboardWithGroups passes its field +0x3c0 (Android +0x3e0), set
to 1 by its constructor (0x10025b9d4 / 0x10025b9d8) and never written
again.

| Address | i00 | Patched |
|---|---|---|
| 0x10025b878 | `66c243b9` `ldr w6,[x19,#0x3c0]` | `e6031f2a` `mov w6,wzr` |

The five instructions up to `bl 0x100254c84` (0x10025b890) set only
x1..x5. Tapping Friends or Group works as before. Not tested on an
iPhone.

## 46. `rr3_ios_vinyl_limit.py` v1.0 (= Android `rr3_vinyl_limit.py` v1, issue #601, 2026-11-13)

The livery editor's vinyl limit per car is one read-only int32, 50, at
0x102347c10 (`__TEXT,__const`; Android `.rodata` 0x4c66a0). Found from
`GAMETEXT_OUT_OF_LAYERS_TITLE` (0x10257fac8): its three references
(0x100237d4c, 0x100239ad4, 0x10023a538) follow `adrp x9,0x102347000; add
x9,x9,#0xc10; ldr w9,[x9]; cmp x9,x8,asr #6` (64-byte vinyls). Nine
readers, as on Android: the layer bar 0x100235eac, the counter text
0x100237164, the add checks 0x100237c68, 0x10023982c, 0x10023a344, the
debug Customisation entries 0x1002f60a0, 0x1002f63c8, 0x1002f64d8,
0x1002f6634; no pointer to it.

| Address | i00 | Patched |
|---|---|---|
| 0x102347c10 | `32000000` (50) | `2c010000` (300; `--limit N`, 51..1000) |

The tool checks the 16 bytes before it (`000000000000803f000000000000803f`).
The decal texture cache (50) is not changed, as on Android; the save
loader was not re-traced on iOS. Not tested on an iPhone.

## 47. `rr3_ios_wtt_winner_popup.py` v1.0 (= Android `rr3_wtt_winner_popup.py` v1, issue #596, 2026-11-13)

The WTT/TTC "WINNER … contact us" popup and its notification.

| Part | Address | i00 | Patched | Android |
|---|---|---|---|---|
| `link` | 0x10257b91e..0x10257b96c (79 bytes) | `https://media.contentapi.ea.com/content/dam/eacom/APAC/Winner-Instructions.pdf` | Android's link + NULs | 0x3daea9 |
| `hide` | 0x100202c64 | `80010054` `b.eq 0x100202c94` | `0c000014` `b 0x100202c94` | 0xd4cf18 |

- `link`: the string's only reference is the popup constructor
  (0x1001e61c0, = Android 0xabf2dc), which passes it as a C string; the
  next string `TTC_WinnerURL` (0x10257b96d) is untouched, and that server
  variable (read at 0x1001e61d8) still overrides the default.
- `hide`: the notification builder's last loop (0x100202c70..0x100202c90)
  adds a type-0x13 notification (`GAMETEXT_MENU_NOTIFICATION_BAR_TTC_WINNER`,
  0x10257cec7, only reference 0x100202c68) per id in the prize list
  (`+0xa8`); the `b` skips it to the epilogue, where an empty list goes.
  The prize list (and the gold) is not changed.
Not traced: the CONTACT US click handler. Not tested on an iPhone.


## 48. Simon's startup toast: `rr3_ios_graphics.py` v1.2 `graphics@v2`, and `rr3_ios_debug_menu.py` v1.8 `trim` v12/v13 (2026-11-15)

Simon (the iOS dev team) sent a new i11 (`RealRacing3-i11-beta`, md5
`c6a51dc7917f417592bced503b95fdfc`, 2026-11-15). Compared with i11-beta
(`59daec6b…`) it has two changes:

1. **No AppData.dylib load command.** These are the same header bytes as
   `rr3_ios_noinject.py --parts ipastore-fix,appdata` (0x100000010..0x100000015,
   0x100003340..0x100003380), so `patches` now reads
   `noinject=ipastore-fix+appdata`.
2. **A startup toast.** Three messages appear one after another near the
   bottom of the screen, each fading in and out: "Project: Resurrection",
   "This is a non-profitable project" and "From the community, for the
   community". The toast is 1,805 bytes of new code at 0x102b4ec00, in the
   zero area after `__eh_frame`, using UIKit classes and selectors by name
   (`UIView`, `UILabel`, `UIColor`, `UIFont`, `NSString`,
   `beginAnimations:context:`, `commitAnimations`).

| Address | i11-beta | Simon's i11 |
|---|---|---|
| 0x102b53b78 (in `graphics`' code, end of the rate-apply path 0x102b53b50) | `e00315aa` `mov x0, x21` | `22ecff97` `bl 0x102b4ec00` |
| 0x102b4ec00..0x102b4f30d | zeros | the toast (code, doubles, strings) |

**How it runs.** The rate-apply path runs from the display-link setup on
every frame, and the toast is called from it.
- Its state is in the zero-filled `__DATA` tail: 0x10332f720 holds the
  step (0..8), +8 a time stamp, +0x10 the start time and +0x18 the view.
- Step 0 waits until the screen has a size and at least 1.0 s has passed.
- Each message is then built (`UIView` with a `UILabel`, centred near the
  bottom), faded in (0.16 s), shown (2.0 or 3.0 s), faded out (0.18 s) and
  removed.
- From step 8 the toast only does `mov x0, x21; ret` (0x102b4eea8), which
  is the instruction it replaced.

Not traced: the exact layout constants (0x102b4f208..0x102b4f258).

**In the tools:**
- **`rr3_ios_graphics.py` v1.2, revision `graphics@v2`:** v1's sites, with
  the hook word in v1's code and the toast at 0x102b4ec00. Because the
  hook is inside graphics' own code, the toast is a graphics revision, not
  a separate tool: no byte is written by two tools. `graphics@v2` is the
  default; `--graphics-version 1` writes i11-beta's v1. The tool refuses
  v2 when the debug menu has trim v10 or v11, whose list sits at
  0x102b4ec00.
- **`rr3_ios_debug_menu.py` v1.8, trim v12 and v13:** the same as v10 and
  v11 (Android trim v9's list), with the 775-byte list moved to
  0x102b4f400..0x102b4f707. Only the filter's `adr` at 0x102b51414
  changes: `6abffe10` (v10) becomes `6afffe10` `adr x10, 0x102b4f400`.
  v12 is the default; v13 adds the graphics check, as v11 and v9 do.
  v10 and v11 (i12-beta) are still read. Their list address is declared
  `shared` in both tools, so a file whose 0x102b4ec00 holds the other
  tool's bytes is neither refused nor overwritten.

**Checks:**
- From i00 with the i11 sequence (`--menu-version 1`, `--settings-version 6
  --trim-version 9`, `mtx --version 1`, `selector_p2p --version 2`,
  `prr_login --login-version 3`, `noinject --parts ipastore-fix,appdata`,
  `graphics` v2, tag `PRR i11-beta`), the tools rebuild Simon's file byte
  for byte (`c6a51dc7…`).
- Every tool's `--restore` on his file gives i00.
- i11-beta (`graphics`, `trim@v9`) and i12-beta (`graphics`, `trim@v11`)
  still read as before.
- Tests: `tests/rr3_ios_graphics_test.py` (v1, v2, the hook target, the
  refusal over trim v11) and `tests/rr3_ios_debug_menu_test.py` (v12's
  `adr`, the filter run against the moved list, the shared address left
  alone).

Not tested by us on an iPhone. Simon reports his i11 runs on iPhone X, XR,
11, 13 Pro, 14 Pro Max, 17, 18 Pro and an 11th-gen iPad.

## 49. `rr3_ios_selector_times.py` v1.1, `selector-times@v3` (= Android `rr3_selector_times.py` v3, issue #725, 2026-11-15)

Android v3 (commit 194e1ab; research #725, `analysis/race-selector-tt.md`
section 6) fixes two reasons a Race Selector Time Trial ended after every
first lap: the leaderboard row reset event 18130's record to -1 each time
the TT loading or results screen loaded the board (CC sends no 18130 rows),
and v2 wrote 0 as "never raced", which the game's best update never
replaces. The iOS port does the same.

**The leaderboard row (how the twin was found).** Android's row setup
0xda2954 has three callers (0xda2848, 0xda60bc, 0xda72c0). On iOS, the only
place where the records getter 0x10075c75c (= Android 0x152dc60, section
23) is followed within three instructions by the record lookup 0x100ab75e8
(= 0x9bb760) in the leaderboard code near the set-up 0x100254c84 (= Android
0xda2780, section 45) is 0x100254ef8, in **0x100254e04**. It is the twin
of 0xda2954 instruction for instruction: five string copies (Android +0x3f8
.. +0x490, iOS +0x3c0 .. +0x458, everything 0x38 lower), the rank stored
at +0x3d8 (Android +0x410), the `+0x2b8` state check against 5 (Android
+0x2d8), the event lookup 0x100023fbc (= 0xc73828) on `[0x103250e48]+0x10090`
(Android `[[GOT 0x1f6dc88]]+0x10da8`: the same 0xd18 shift as game
+0x10d88 = +0x10070), records 0x10075c75c on that pointer +0x478,
lookup 0x100ab75e8, then:

```
100254f00  mov  x20, x0                 ; record
100254f04  bl   0x1003e7edc             ; upload queue   (Android 0xf4ae94)
100254f08  ldr  w1, [x21]               ; event id
100254f0c  bl   0x1003e8860             ; result still unsent? (0xf4b960)  <- hooked
100254f10  tbz  w0, #0, 0x100254f24     ; 1 -> return, record untouched
100254f24  rank [x19+0x3d8] >= 0 -> b 0x100ab6074(rec, 0, 0, [x19+0x448], 0, 1)   (0x9b9e04)
100254f54  else bl 0x1001447d0 (0xcd8578); 1 -> b 0x100ab5ff4(rec, 0)              (0x9b9d84)
```

It has three callers too (0x100254d28, 0x100258300, 0x100259560); the
first follows the same `ldr x0,[x19,#0x398] ; ... ; bl ; mov x0,x19 ; mov
x1,x21 ; bl` as Android 0xda2848. The callees were checked by body:
0x1003e7edc and 0x1003e8860 test the same guard byte (0x103294260; Android
0x1f9fa08 in both), and 0x1003e8860 walks 0x44-byte entries comparing
their +4 with w1, as 0xf4b960. 0x100ab5ff4 writes -1 to record +0..+0x17
and 0x1d2d to +0x1c, as 0x9b9d84. 0x100ab6074 stores a value at +0 or +4
only when the old one is -1 or larger (`cmn w8,#1 ; ccmp w8,w24,#0,ne ;
ccmp w23,#0,#0,le`, the same test as Android's branches) and writes 0 to
+0xc, as 0x9b9e04: the record layout and the "-1 = no time" rule are the
same on both.

| Address | i00 | v3 |
|---|---|---|
| 0x100254f0c | `554e0694` `bl 0x1003e8860` | `4feda394` `bl 0x102b50448` (`sel_gate`) |
| 0x100a60b24 | `c11def97` `bl 0x100628228` | `3bbd8394` `bl 0x102b50010` (as v2) |
| 0x102b50010..0x102b50304 | zeros | 756 bytes, `sel_start` (v2's, 6 words changed, below) |
| 0x102b50410..0x102b50460 | zeros | 80 bytes: `fix` 0x102b50410, `sel_gate` 0x102b50448 |

**Cave.** v2's 756 bytes end at 0x102b50304 and `rr3_ios_username.py` v3
(section 11) has 0x102b50310..0x102b50404, so v3 keeps `sel_start` the
same size and puts its new code in a second block after username's, at
0x102b50410 (12 zero bytes left between). Free after it:
0x102b50460..0x102b50800 (`prr-secret` starts at 0x102b50800). Source
`ios/tools/asm/rr3_ios_selector_times.s`, two sections (`.text` at
0x102b50010, `.selext` at 0x102b50410; build line there); md5 of the
main block `896d2360…`, of the second `9305084a…`.

**`sel_gate`** (= Android 0x1ac0f7c; entered by `bl` from 0x100254f0c,
x0 = upload queue, w1 = event id, lr = 0x100254f10):

```
102b50448  mov  w9, #18130     ; 49 da 88 52
102b5044c  cmp  w1, w9         ; 3f 00 09 6b
102b50450  b.eq 102b50458      ; 40 00 00 54
102b50454  b    0x1003e8860    ; 03 61 62 17   other events: the original call
102b50458  mov  w0, #1         ; 20 00 80 52   18130: "result still unsent"
102b5045c  ret                 ; c0 03 5f d6
```

Only w0, w9 and the flags change, all free at a call.

**`sel_start` changes** (step 6 of section 23): after the stored entry is
copied in, `bl fix`; with no entry, the game's own "never raced" state:

| Address | v2 | v3 |
|---|---|---|
| 0x102b501e0 | `a00000b4` `cbz x0, +0x14` | `c00000b4` `cbz x0, +0x18` |
| 0x102b501f0 | `08000014` `b 0x102b50210` | `88000094` `bl 0x102b50410` (`fix`) |
| 0x102b501f4 | `ff0200b9` `str wzr,[x23]` | `07000014` `b 0x102b50210` |
| 0x102b501f8 | `ff0a00b9` `str wzr,[x23,#8]` | `08008092` `mov x8,#-1` |
| 0x102b501fc | `ff0e00b9` `str wzr,[x23,#0xc]` | `e82200a9` `stp x8,x8,[x23]` |
| 0x102b50200 | `ff1200b9` `str wzr,[x23,#0x10]` | `e80a00f9` `str x8,[x23,#0x10]` |

So a new track and car gets record +0..+0x17 = -1 (as 0x100ab5ff4),
`bCompleted` 0, `bPreviouslyCompleted` 1. **`fix`** (x0 = the record, still
there after `copy56`; leaf, w8/w9) turns each of `m_bestResult` (+0),
`m_bestRaceTime` (+8), `m_bestScore` (+0xc) and `m_completionTime` (+0x10)
that is 0 into -1, which heals entries v2 wrote (bytes:
`09008012 080040b9 48000035 090000b9` and the same for +8, +0xc, +0x10,
then `c0035fd6`). As on Android, a real record's +0xc (always 0 after the
game's update) also becomes -1; the game's reset leaves -1 there too.
File and file version (2) unchanged.

**Versions.** `check` and `contents()`: v3 `selector-times@v3`, v2 (tool
v1.0) still plain `selector-times`, so builds with v2 read as before.
`patch` writes v3 over i00 or v2; `--version 2` writes v2 (byte for byte
what tool v1.0 wrote). The v2 words rebuilt from the v1.0 source match.

**Checks.** `rr3_ios_selector_times_test.py` (unicorn) as before plus: the
"never raced" record is -1 at +0..+0x17; a v2 file's 0 bests load as -1
and an entry with a time keeps it; the game's own i00 code
0x100254f00..0x100254f74 runs with the hook word: 18130 returns from the
row setup with no call to 0x1003e8860, the store or the reset, whatever
the rank; other events reach 0x1003e8860 with the same x0/w1 as a tail
call (lr 0x100254f10) and then go exactly as with the original word
(return, store, reset, nothing); with the original word 18130 reaches the
reset (the bug). Six code mutations (the gate's `b.eq`, its event number,
`fix`'s loads and stores, the `bl fix`, the -1 fill) each fail the test.
On a copy of i00 with every current tool (README "A full build" with the
b56 steps, `debug-menu` settings v6 / trim v11, `selector-times
--version 2`): patching v3 changes only this tool's bytes listed above,
and `rr3_ios_build.py patches` changes only `selector-times` →
`selector-times@v3`; `--version 2` gives that build back byte for byte;
`--restore` on i00 + v2 or v3 gives `07616e0d…`. Every
`ios/tools/tests/*_test.py` passes. **Not tested on an iPhone.**

## 50. `rr3_ios_omp_contact.py` v1.0, `omp-contact@v1` (= Android `rr3_omp_contact.py` v1, issue #471, 2026-11-15)

OMP car contact switched on by the server. In OMP every other player's car
is network-controlled and the car-pair code skips those cars, so opponents
are ghosted (EA's design since 2018). With the patch a local car and a
remote car collide only when the game mode is OMP and the StartMatch reply's
field 6 is not 0; otherwise nothing changes. Android research:
`analysis/online-multiplayer.md` ("Remote cars never collide",
"Follow-up", "Server switch for contact"); Android doc
`docs/details/omp-contact-details.md`. Not tested on an iPhone.

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| `onlinemp.dat` loader: `car_collision_force_percentage` -> `omp+0x3d0`, `enable_opp_penalty_ghost` -> `+0x3dd`, `enable_player_penalty_ghost` -> `+0x3de` | the same offsets | the strings (0x10259801a, 0x102598083, 0x10259809c) have one reference each, in the settings loader's string compares (0x10044da78, 0x10044db6c, 0x10044db94), followed by `str w23,[x8,#0x3d0]`, `strb [x9,#0x3dd]`, `strb [x9,#0x3de]` |
| getter 0xf7f978 (`omp+0x3d0 / 100.0`) | **0x100459298** (`omp+0x3d0 * 0.01`) | of i00's 32 loads of `+0x3d0`, the only one converted (`scvtf`) and scaled by 0.01 (`0x3c23d70a`) before `ret`; one caller, as on Android |
| car-to-car impulse 0x15974ac | **0x10098b9c8** | the getter's caller 0x10098bb68; before it the same shape as 0x1597600..0x1597664: game mode `[[0x103251e60]+0xff58]` == 0x18, `ldrb [x19,#0x698]` / `[x20,#0x698]`, `[[x0]+0x47b0]` (Android `+0x54d0`, the game shift -0xd20), the getter on `[0x103250cf0]` |
| response chooser 0x15962c0..0x1596318 | 0x10098a990..0x10098a9fc | the impulse's only caller 0x10098a9fc; the same `bl` of a getter `cmp w0,#9` and three responses (0x10098aec0, 0x10098bfc4, 0x10098b9c8), each with one caller |
| pair check 0x1595e98 | **0x10098a61c** | the function holding 0x10098a9fc; the same steps: `+0x69c` (Android `+0x694`) equal, `bl` 0x100672c2c (Android 0xbd723c) on `[[x0]+0x68]`, **either car's `+0x6d8` skips**, `+0x6a4` (Android `+0x69c`) against 0x7d0/0x7d1, byte `[[x0]+0x1069e]`. One caller (0x100097ff8), as on Android |
| pair loop 0xb157e0..0xb158ac | **0x100097f34..0x100098000** | the pair check's caller: 43 cars from `[game+0x47f0]` (Android `+0x5510`), A up to 0x29, skips on `+0x6d8` and `+0x6e6` (Android `+0x6cc`, `+0x6da`), 0x5db on each axis of `+0xd0..+0xd8` (Android `+0xc8..`). iOS has **two** network checks where Android has three: the compiler laid the B loop out once, not as a first pass plus a loop |
| `SetNetworkControlled` 0xc2d734 (`strb [x0,#0x6cc]`, then `+0x278`, `+0x270`) | 0x10094ecf4 (`strb w1,[x0,#0x6d8]`, then `+0x280`, `+0x278`) | the only `strb` to `+0x6d8` in i00; the same two object calls, shifted by 8 |
| `SetCollisionMode` 0xc280e4 (`+0x6d4`, `+0x6d9..+0x6db`) | 0x10094a358 (`+0x6e0`, `+0x6e5..+0x6e7`) | same code; only `strb wzr` to `+0x6e6` in i00 (modes 3..7 clear it), so `+0x6e6` = Android `+0x6da` |
| StartMatch class: ctor 0xce738c (ids 10626, 2218), reply reader 0xce76a8 | ctor at 0x10015a6c0 (`mov x8,#0x2982; movk x8,#0x8aa,lsl 32` at 0x10015a6e4), reader **0x10015a78c** | the only 10626 immediate in i00; the reader follows it and reads, as Android: field 1 -> R+0, field 2 (protected) -> R+8, **fields 3..6 -> R+0x20, +0x24, +0x28, +0x2c** (0x10015a8a0..0x10015a8f4), field 7 (protected) -> R+0x30 |
| reply copy 0xf7af54, called from the callback 0xf7acd4 at 0xf7ad80 | **0x100454b88**, called at 0x1004549a0 from the callback 0x1004548f0 | the only `add x0,xN,#0x3f0` followed by a load of `+0x4c4`; the callback checks `[this+0x4cc]` == 3 (OMP state) first; the copy is instruction for instruction Android's: `ldr q0,[R,#0x20]; str q0,[omp+0x3f0+0x20]`, so **field 6 lands at `omp+0x41c`** |
| `omp` = `[[GOT 0x1f6dac0]]`, game = `[[GOT 0x1f6d5d8]]`, mode `game+0x10c78` | `[0x103250cf0]`, `[0x103251e60]`, `game+0xff58` | section 13 and section 41; the impulse itself loads both |

No reader of `omp+0x41c`: of i00's `[x,#0x41c]` loads (10 word, 8 byte),
none is in the OMP code (0x100440000..0x100460000) or after a load of
0x103250cf0; the two nearest (0x1006c2b00 `[x20,#0x41c]` with x20 =
`[[x19+8]+0x1840]`, 0x1015024f8) are other objects. The same gap as on
Android: a reader that gets `omp` from far away is not ruled out.

**The server switch reaches iOS the same way:** the same message (StartMatch
10626 reply, parsed by the same reader), the same field (6, the u32 after
the week id), the same copy to the same `omp` offset (+0x41c). Each reply
overwrites it; it is not cleared after the race, so the cave also checks the
game mode, as on Android.

**Changed bytes (v1):**

| Address | i00 | v1 | Effect | Android |
|---|---|---|---|---|
| 0x100097f5c | `29ff0737` `tbnz w9,#0,0x100097f40` | `1f2003d5` nop | car A may be a network car | 0xb15808 |
| 0x100097f90 | `49ff0737` `tbnz w9,#0,0x100097f78` | `1f2003d5` nop | car B may be a network car | 0xb15828, 0xb15844 |
| 0x10098a668 | `88625b39` `ldrb w8,[x20,#0x6d8]` | `66158714` `b 0x102b4fc00` | pair check -> cave `pair_check` | 0x1595ee4 |
| 0x10098bb3c | `68625a39` `ldrb w8,[x19,#0x698]` | `44108714` `b 0x102b4fc4c` | force scale -> cave `force_scale` | 0x1597624 |
| 0x102b4fc00..0x102b4fc78 | zeros | 30 words (`ios/tools/asm/rr3_ios_omp_contact.s`) | the cave below | 0xfed000..0xfed080 |

The pair loop still checks `+0x6e6` (the car's collision mode allows
contact), A's index and the distance. The pair check's words after the hook
(0x10098a66c..0x10098a674) and the impulse's (0x10098bb40..0x10098bb4c) are
left as they are and no longer run.

**Cave** (0x102b4fc00, this tool's slot 0x102b4fc00..0x102b50000 of the
`__TEXT` gap after `__eh_frame`; 120 bytes used, no flag bytes):

`pair_check` (0x102b4fc00, 19 words; x20 = car A, x19 = car B; only w8/w9,
which 0x10098a678 / 0x10098a690 reload before use):

```
ldrb w8,[x20,#0x6d8]; ldrb w9,[x19,#0x6d8]      (bit 0, as i00 tests it)
both 0                       -> b 0x10098a678   (go on, as i00)
both 1                       -> b 0x10098ab5c   (skip: the epilogue, as i00)
one network car:
  [[0x103251e60]+0xff58] != 0x18     -> skip    (not OMP)
  [0x103250cf0] == 0                 -> skip
  [omp+0x41c] == 0                   -> skip    (server: ghosted)
  else                               -> b 0x10098a678
```

`force_scale` (0x102b4fc4c, 11 words; x19 / x20 = the two cars; w8 only):
scale (b 0x10098bb50) when car B's `+0x698` bit 0 is set or car A's
`+0x698` is 1 (i00's two tests, kept as they are), or either car's `+0x6d8`
bit 0 is set; else b 0x10098bb74. 0x10098bb3c is reached only in OMP mode
(0x10098bb28..0x10098bb38). Both targets set w8 / the flags before reading
them.

**Checked** (`ios/tools/tests/rr3_ios_omp_contact_test.py`, unicorn on
i00's own words, embedded in the test): pair loop over 43 cars (i00 calls
the check for the 3 pairs of local cars, v1 for all 15 contact-mode pairs);
pair check, 64 cases (each car local or network x OMP mode or not x omp set
or NULL x field 6 = 0 or 1 x the `+0x6a4` check), skips restore the frame,
a pair that goes on has i00's registers but w8/w9; force scale, 64 cases
(1000 becomes 450 when scaled). The cave words match the asm source;
`--restore` gives i00 back; stacked on a full build (every current tool,
i12's options) no byte is changed by two tools and `rr3_ios_build.py
patches` only gains `omp-contact@v1`.

**Server side for iPhones:** nothing new in what CC sends: field 6 = 1
works for an iPhone as for Android. But `rr3_cc_server.py` v6.04's
`omp_contact()` turns contact on only when every starter's latest build
label is `PRR bNN-` with NN >= `--omp-contact-build`; an iPhone's label is
`PRR iNN-channel`, so **any iPhone in the room turns contact off** for the
whole room (and `remember_member_build` forgets the member's build on an
iOS label). For iPhones with this patch, CC would need an iOS threshold too
(the first `iNN` with `omp-contact@v1`). Not changed here.

**Not known / untested:** in game (no iPhone test); whether a pushed remote
car snaps back to its next relayed sample; opponents stay half-transparent;
how the pair loop behaves with 43 cars when all of them can collide. As on
Android.

## 51. `rr3_ios_clear_time.py` v1.0 (= Android `rr3_clear_time.py` v1, issue #639, 2026-11-15)

Clear your own time from the debug menu: **PRR|Clear my time (tap)** and
**PRR|Clear ALL my times** (EA's static entries 43 and 142 relabelled;
`trim` keeps "PRR|"). After one of them, the next event tapped in a career
event list opens EA's "Are you sure?" popup with our message; Yes sets the
phone's best on that event (or every event) to -1, the game's own "no
time" (completion kept), saves, appends `<event or all> <16 hex nonce>
<unix time>` to `<Documents>/prr_clear.dat` and disarms. Every request
header then carries `rrclear:<event or all>:<nonce>` for each line less
than 24 h old (at most 16); CC v5.90 on removes the time and ghost on the
server once per nonce. Behaviour and file format as Android
(`docs/details/clear-time-details.md` §8): `tools/rr3_clear_time.py show`
reads the iOS file too.

| Address | i00 | Patched | Android | What |
|---|---|---|---|---|
| 0x102586d8e (24 bytes) | `Career\|Win tapped event` + NUL | `PRR\|Clear my time (tap)` + NUL | 0x45ac01 | entry 43's label |
| 0x102587761 (23 bytes) | `OMP\|Display p2p timing` + NUL | `PRR\|Clear ALL my times` + NUL | 0x3fe97d | entry 142's label |
| 0x1002bbbd0 | `a87c01b0` `adrp x8, 0x103250000` | `0c4fa214` `b 0x102b4f800` (arm_one) | 0xa69ef4 | entry 43's handler |
| 0x1002c27cc | `687c01d0` `adrp x8, 0x103250000` | `1534a214` `b 0x102b4f820` (arm_all) | 0xa717c8 | entry 142's handler |
| 0x10027c43c | `21442691` `add x1, x1, #0x991` | `014da394` `bl 0x102b4f840` (pick_msg) | 0xdca5c0 | the popup's message |
| 0x1002815d8 | `ff4305d1` `sub sp, sp, #0x150` | `a038a314` `b 0x102b4f858` (clear_cb) | 0xdcded0 | the popup's Yes (EA's `operator()`) |
| 0x10037adc8 | `13014039` `ldrb w19, [x8]` | `13008052` `mov w19, #0` | 0xed88b4 | series list: "complete this series" never |
| 0x10170c8a0 | `001940f9` `ldr x0, [x8, #0x30]` | `3d0c5114` `b 0x102b4f994` (rrclear_hdr) | 0x1d04b28 | request header writer |
| 0x102b4f800..0x102b4fc00 | zeros | 920 bytes of `asm/rr3_ios_clear_time.s`, then zeros | 0xfed080 | arm_one +0, arm_all +0x20, pick_msg +0x40, clear_cb +0x58, rrclear_hdr +0x194, make_path +0x2b0, strings +0x2e4 |

The whole 1 KB cave is this tool's (`--restore` puts zeros back); it lies
in the zero gap of r-x `__TEXT` after `__eh_frame` (ends 0x102b4eb54) and
before `__oslogstring` (0x102b50000). No flag bytes of our own: the two
bytes are EA's (below).

How each twin was found (all read in i00):

- **Entries 43 and 142.** Static handler table 0x102b90968, 16 bytes per
  entry (section 31): entry 43 = 0x1002bbbd0 (`adrp/add 0x103250894;
  ldrb; eor #1; strb; b 0x1002ec014`, the shape of Android 0xa69ef4, tail
  call to the menu refresh), entry 142 = 0x1002c27cc (`adrp; ldrb/eor/strb
  [x8,#0x8c1]; ret`, Android 0xa717c8). Labels: the initializer stores
  `Career|Win tapped event` (only ref 0x1003132e8) at `x20+0x408` = 43 ×
  0x18, long form, 23 characters copied (`ldr q0` + `ldur x8,[x8,#0xf]`);
  `OMP|Display p2p timing` (only ref 0x100314464) at `x20+0xd50` = 142 ×
  0x18, short form, 22 characters, size byte set from a register (22).
  The new labels have exactly those lengths. Only data pointers to the
  handlers: their table slots (0x102b90c18, 0x102b91248).
- **The tapped byte 0x103250894.** References: entry 43's handler, the
  menu refresh 0x1002ecda0 (label + ON/off), the tap handler 0x10027c318
  and the series list 0x10037adc0, as Android's four (GOT 0x1f6e5c8:
  0xa69ef4, 0xe333fc, 0xdca468, 0xed88ac).
- **Tap handler 0x10027c2e8** (= Android 0xdca43c; x0 screen, x1 event):
  `ldrb [0x894]`; `cbz x1` / `tbnz w8,#0` → 0x10027c3ec; that builds the
  `std::function` (vtable 0x102b86080; +0x8 screen, +0x10 event: `stp x8,
  x20` / `stp x19, …` then copied to sp+0x48) and calls the popup
  0x1007feee0 with `Are you sure?` (0x10258e9b4, = Android 0x43067c) and
  `Are you sure you really want to complete this event?` (0x102582991,
  only ref 0x10027c438/0x10027c43c, = Android 0x494f69). `pick_msg`
  changes only x1, x16, x17 (x8 and x19 are live). Its normal path has the
  Android calls in the same order: `ldr x0,[x20,#0x268]` (the character;
  Android `+0x288`), 0x10075c75c (`add x0,x0,#0x9f0`, = Android
  0x152dc60), 0x100ab75e8 (the record lookup, = Android 0x9bb760, the same
  instructions), 0x100991710 (`ldrb w0,[x0,#0x31]`, = Android 0x9ba278).
- **Yes, 0x1002815d8.** The vtable 0x102b86080 is libc++'s `__func`:
  +0x00 dtor `ret`, +0x08 `b operator delete`, +0x10/+0x18 clone (both
  write 0x102b86080 and copy +0x8..+0x18), +0x20 `ret`, +0x28 `b operator
  delete`, **+0x30 operator() 0x1002815d8** (`sub sp,sp,#0x150`, then `ldr
  x21,[x0,#8]`, `ldr x2,[x19,#0x10]` and a race-result build with `fmov
  s0,#1.0; mov w4,#-1`, the code of Android 0xdcded0). Only reference: the
  vtable slot 0x102b860b0.
- **Series list 0x10037ad94** (= Android 0xed8884): `ldrb w19,[0x894]; cmp
  w19,#1; b.ne 0x10037aec4`, then the "complete this series?" popup
  (0x10258e9c2). w19 is also the function's return value (`mov x0,x19` at
  0x10037aedc), so `mov w19,#0` returns what an unarmed byte returns.
- **The record.** The record serializer (string refs 0x100ab670c..0x100ab6874) writes `m_bestResult` at +0,
  `+4`, `m_bestRaceTime` (0x1025f7995, ref 0x100ab6768) at `x20+8`, all
  with default -1, as Android 0x9ba608. Map node: key +0x20, record +0x28
  (lookup 0x100ab75e8); begin node at progress+0x8, end node progress+0x10.
- **Save.** Entry 28 (`Character|Save game`, label ref 0x100313008 at
  `x20+0x2a0` = 28 × 0x18) is 0x1002b97b4: `adrp/add 0x103251ea0; ldr
  x0,[x8]; b 0x100645574`, Android 0xa67880's shape.
- **Header hook 0x10170c8a0** in `cc::sync::ManagerV34::PackBlobHeader`
  (section 24): `ldr x0,[x8,#0x30]`, the DeviceInfo load of the `+0x80`
  string, the twin of Android 0x1d04b28 `ldr x0,[x8,#0x10]`. prr-secret's
  hook 0x10170c89c returns here with x8 = `[x21]` (as Android 0x1d04b24 →
  0x1d04b28); without it the original `ldr x8,[x21]` runs. x19 = the blob.
  No branch reaches 0x10170c8a0 in i00. The header order becomes
  …, `+0x78` string, rrsecret, rrclear…, `+0x80` string, rrname, auth.
- **Stubs** (`llvm-objdump --macho --lazy-bind`, then the `__stubs` entry
  loading that pointer): fgets 0x1022717b4 (0x103100740), fprintf
  0x1022717fc (0x103100770), sscanf 0x1022730ec (0x103101810), remove
  0x102272d74 (0x1031015c0); fopen, fclose, snprintf, time, arc4random_buf
  as sections 24, 31. Documents getter 0x1005e0884; `PackData`
  0x101726078.

iOS differences in the code: the bytes by `adrp/add` (no GOT); character
at screen+0x268; `arc4random_buf` (never fails) instead of getrandom;
`%s/prr_clear.dat`; `fprintf`, `snprintf` and `sscanf` get their variadic
arguments in 8-byte slots at `[sp]` (Apple arm64), so every frame keeps
them free at its bottom. x18 is never written.

**Entry 142's byte is not unused** (on iOS or Android): the OMP in-race
overlay code reads it with entry 141's byte (iOS 0x100089974..0x100089988,
Android 0x13bad68..0x13bad8c: shown when either is set; Android's
`docs/details/clear-time-details.md` says "read by nothing else"). With
this patch it is 1 only between PRR|Clear ALL my times and the Yes, so an
OMP race in that window shows that overlay. Also as on Android: EA's tap
handler opens the same popup when an event is not supported on the
device and not completed (`tbz w21,#0` at 0x10027c538 = Android's `w23`
path); with this patch Yes there clears that event's time.

**Test** `ios/tools/tests/rr3_ios_clear_time_test.py` (unicorn, i00's real
`__TEXT`, `__DATA_CONST` and `__DATA`): entry 43 and 142 handlers (armed,
not toggled, the refresh gets x0); the tap handler's popup (title, both
messages, the function object); EA's `operator()` via the vtable on one
event (only that record's +0x08; the game's lookup runs), an event with no
record, ALL on an unbalanced tree and on an empty map; the save argument;
the file lines; the header from 0x10170c89c to 0x10170c8bc alone and with
prr-secret's hook (rrsecret, rrclear…, the `+0x80` string; read back by
`rr3_cc_blob.header()` and compared with the Android tool's
`header_strings()`), old, future, bad and over-long lines, the cap of 16,
the file removed when nothing is fresh; registers, x18 and sp kept.
Stacked on i00 with every current tool (and on the i12 set with
`graphics`): no byte shared with another tool, `rr3_ios_build.py
patches` gains only `clear-time`, `--restore` gives the file back. **Not
tested on an iPhone.**

## 52. `rr3_ios_omp_contact.py` v1.1, `omp-contact@v2` (= Android `rr3_omp_contact.py` v2, issue #471, 2026-11-19)

v1 (section 50) gives no contact on Android in game (Tom, two phones,
2026-11-15). Connected OMP opponents are not network-controlled, and the
rule set `RuleSet_P2P_AntiGriefing` sets each remote player's car to
collision mode 6 every frame. v2 does what Android v2 does: when contact
is on, the rule set's "normal" path gives mode 0 (solid, collides, drawn
at full opacity) instead of 6. Lagging players and cars in its ghost map
keep mode 4, and player-vs-player hits are scaled to 45% whenever contact
is on. "Contact on" is as in v1: the game mode is OMP (0x18), `omp` is set
and the StartMatch reply's field 6 (`omp+0x41c`) is not 0. Android research:
`analysis/omp-contact.md` (steps 3 and 4); Android doc
`docs/details/omp-contact-details.md`. Not tested on an iPhone.

`--version 1` still writes v1, so i13 can be rebuilt. `check` reads i00, v1
and v2. Patching a v1 file to v2 puts i00's bytes back at v1's pair-loop
and pair-check sites. The same holds the other way.

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| anti-griefing tick 0xb2bdfc | **0x10049ed14** | among the 25 calls of `SetCollisionMode` 0x10094a358 (section 50), the only one whose mode is a load, `ldr w1,[x19,#0x50]` (0x10049ef78), right after a `mov w1,#4` call (0x10049ef6c). The function is Android's tick step for step: `[x0+0x38]` check, players `+0x40` (begin/end calls), cars every 0xab0 (Android 0xaa0), player id `+0x4a4` (Android `+0x49c`), the log `no net player for car %d` (0x10259b019, the same text as Android 0x41df5c), lag flags `+0x7c..+0x7e`, `+0x8b`, the ghost map at `+0x28` (a tree keyed at node `+0x1c`, new node 0x28 bytes, count `+0x30`), `enable_opp_penalty_ghost` `[omp+0x3dd]` and its check 0x100614b38, then mode 4 or `[x19+0x50]` |
| the class `RuleSet_P2P_AntiGriefing` | vtable at 0x102bb4ae0 | the typeinfo name `24RuleSet_P2P_AntiGriefing` (0x102382e7d) is referenced by the typeinfo at 0x102bb4b48. That typeinfo sits in the vtable whose slot 7 (0x102bb4b28) is **0x10049ed14**, the tick's only data reference. Slot 6 (0x10049eccc, `str q0,[x0,#0x40]`) matches Android's 0xb2bdb8 one slot before |
| site 0xb2c050 `ldr w1,[x19,#0x50]` | **0x10049ef78** | the "normal" path, reached only when the lag flag (w25), the ghost-map hit and the penalty-ghost check are all clear (0x10049ef18..0x10049ef64); mode 4 is 0x10049ef68 |
| mode → opacity 0x159bea4 | 0x10098f2e0 | of i00's 25 loads of `+0x6e0` (= Android `+0x6d4`), the only one followed by Android's decisions: modes 4 and 5 → 0.5, 1 and 3 → 0 / their own path, 6 → the per-car path (0x10098f368 = Android 0x159bf24), 7 → the `+0x850` timer (Android `+0x848`), **anything else (mode 0) → 1.0** (0x10098f3a4). So a mode-0 opponent is drawn solid, as on Android. Not patched |
| impulse force scale 0x1597624 | 0x10098bb3c (v1's site) | section 50 |

**Registers.** At 0x10049ef78, x19 = the rule set and x21 = the car. After
`bl SetCollisionMode` (which writes w8, w9 itself) the tick branches to
0x10049ed94 (next car). Before reading w8 again it writes it at 0x10049ed84
or 0x10049edbc, and w9 at 0x10049ede8 or 0x10049ef20. So the cave may use
x8/x9, as Android's does.

**Changed bytes (v2):**

| Address | i00 | v2 | Effect | Android |
|---|---|---|---|---|
| 0x10049ef78 | `615240b9` `ldr w1,[x19,#0x50]` | `22c39a14` `b 0x102b4fc00` | anti-griefing "normal" mode → cave `cave_mode` | 0xb2c050 |
| 0x10098bb3c | `68625a39` `ldrb w8,[x19,#0x698]` | `3f108714` `b 0x102b4fc38` | force scale → cave `cave_force` | 0x1597624 |
| 0x102b4fc00..0x102b4fc68 | zeros | 26 words (`ios/tools/asm/rr3_ios_omp_contact.s`) | the cave below; the rest of the slot up to 0x102b4fc78 (v1's length) stays zeros | 0xfed000..0xfed074 |

v1's sites 0x100097f5c, 0x100097f90 and 0x10098a668 keep i00's bytes in v2.

**Cave** (0x102b4fc00, this tool's slot 0x102b4fc00..0x102b50000; 104 bytes,
no flag bytes):

`cave_mode` (0x102b4fc00, 14 words; w1, x8, x9):

```
ldr w1,[x19,#0x50]                      (as i00, 6)
[[0x103251e60]+0xff58] != 0x18  -> keep (not OMP)
[0x103250cf0] == 0              -> keep
[omp+0x41c] == 0                -> keep (server: ghosted)
else w1 = 0                             (contact on: mode 0)
b 0x10049ef7c                           (mov x0,x21; bl SetCollisionMode)
```

`cave_force` (0x102b4fc38, 12 words; w8 only): scale (b 0x10098bb50) when
car B's `+0x698` bit 0 is set or car A's `+0x698` is 1 (i00's own tests,
as in v1), or `omp` is set and `[omp+0x41c]` is not 0; else b 0x10098bb74.
The site is reached only in OMP mode (0x10098bb28..0x10098bb38), so, as on
Android, the cave doesn't check the mode again. v1's "or a network car" is
dropped.

**Checked** (`ios/tools/tests/rr3_ios_omp_contact_test.py`, unicorn on
i00's own words, embedded in the test):
- the tick's choice (0x10049eefc..0x10049ef88), 64 cases: lagging, in the
  ghost map, penalty flag, its check, OMP mode or not, field 6. i00 and v1
  give mode 4 or 6. v2 gives 0 exactly in the 3 cases on the normal path
  in OMP with field 6 set. Every run returns to 0x10049ed94 with i00's
  registers apart from x8..x11.
- the cave alone with `omp` NULL keeps 6.
- v1's pair loop and pair check as before; v2 leaves the pair check as
  i00.
- force scale, 128 cases × i00/v1/v2: 1000 becomes 450 when scaled.
- both versions' cave words match the asm source.
- v1 ↔ v2 ↔ i00 round trips.

Stacked on i13 (rebuilt from i00 by README's i11 and i13 sequences, md5
`48516711…`), v2 changes only this tool's addresses: no byte that another
tool writes. `rr3_ios_build.py patches` changes only `omp-contact@v1` →
`omp-contact@v2`. `--version 1` on that file gives i13 back byte for byte,
and every tool's `--restore` gives i00 (`07616e0d…`).

**Server side for iPhones:** CC v6.11's `--omp-contact-ios-build` counts an
iPhone member as patched when its label is `PRR iNN-` with NN at least the
value. Once a build with `omp-contact@v2` exists, set it to that build's
NN. Leave it unset (0) while the newest iOS build is i13, because i13's v1
gives no contact.

**Not known / untested:** in game (no iPhone test). Step 4's two open
points were checked on i00's code (`analysis/omp-contact.md` step 5,
2026-12-09, static):
- the twin of Android's 0xb1c3f0 reader is 0x10009e018 (flag
  `[game+0xfe89]`, then `bl 0x10094dcf8`). It only draws the view's own
  car, so it is harmless for contact;
- the snap is as on Android. The sample path 0x10094f380 calls
  `SetPosition` 0x10094ee50 with `w5` = 1 (0x10094f448), and a mode-0 car
  goes to mode 5 with `+0x850` = 1500 (0x10094eeec..0x10094ef44). The
  tick stores mode 0 again on its next call, so the car is solid at once.
  Whether that push feels bad is for the game test. A possible v3 (keep
  mode 5 while the timer runs) costs two words in `cave_mode` (28 of the
  slot's 32).

## 53. `mods/rr3_ios_vip_always.py` v1.0 (= Android `tools/mods/rr3_vip_always.py` v1, 2026-11-19)

The VIP offer pops up after **every paid car purchase**, so the player can
take VIP and get the car without the delivery wait (Android:
`docs/vip-always.md`). Based on PhilouFox's mod (lib v15j, Discord,
2026-11-19); re-made by Project Resurrection. PhilouFox's permission is
recorded in #931 (relayed by Tom, 2026-12-09). A new
folder, `ios/tools/mods/`, as Android's `tools/mods/`.

**How the twin was found.** The Android handler 0xd65758 uses the
analytics strings "Premium Unlock", "Free Sale", "Purchase Referrer", "Car
Purchase" and "Credit Type". In i00 the first, second and fourth have one
code reference each (0x10021d208, 0x10021d3b4, 0x10021d968), all in one
function (frame `sub sp, sp, #0x2e0` at 0x10021d0ac). Its decision:

```
10021d160  str  w21, [sp, #0x24]      ; w21 = x2, the second argument (Android [sp+0x1c])
10021d558  str  w27, [sp, #0x20]      ; w27 = 0x1005e9ed4(character) = ldrb [x0, #0x1c] (Android 0x152c2d8)
10021dba0  ldr  w20, [sp, #0x20]
10021dba4  tbnz w20, #0, ...          ; first purchase: set the byte to 1 (0x10075b55c strb [x0, #0x1c])
10021dbdc  mov  w1, #0x21
10021dbe0  bl   0x10016d020           ; game feature 0x21 on? (Android 0xcfea60)
10021dbe4  ldr  w8, [sp, #0x24]       ; w2
10021dbe8  cbz  w0, no_offer
10021dbec  eor  w8, w8, #1
10021dbf0  and  w8, w20, w8           ; byte AND NOT w2 (Android: bic w20, w20, w8)
10021dbf4  cbz  w8, no_offer          ; 0x10021dc88
10021dbf8  ...                        ; the VIP pop-up
```

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x10021dbec | `08010052` `eor w8, w8, #1` | `28008052` `mov w8, #1` | 0xd66214 `bic` → `nop` |

`and w8, w20, w8` is then the byte's bit 0, as Android's `tbz w20, #0`
after its nop: the offer comes whenever the byte was set and the feature
is on, `w2` either way. `contents()` gives `vip-always`;
`rr3_ios_build.py` lists the tools in `mods/` after the others.

**Test** `ios/tools/tests/rr3_ios_vip_always_test.py`: round trip; with
`RR3_IOS_I00`, the handler's stores and words above, then
0x10021dbe4..0x10021dbf8 run in unicorn from i00's own code for all eight
cases of the byte, `w2` and the feature. i00 offers only for byte 1, `w2`
0, feature on; patched, for byte 1 and feature on. Stacked on i13: 3 bytes
change, `patches` gains only `vip-always`, `--restore` gives the file back.
**Not tested on an iPhone.** What `w2` means is not traced (as on Android).

## 54. `rr3_ios_debug_menu.py` v1.9 part `noplayerai` (= Android `rr3_debug_menu.py` part `noplayerai`, issue #635, 2026-11-19)

The pause tweak panel's **Player AI** button does nothing (every build, in
the default parts, as on Android). On Android it toggled tweakable #46, a
byte of the global tweakables table that every race start reads and only a
restart resets, so turned on in a career race (where `menu@v2` lets the
panel open) it stayed on in a later WTT, TTC or OMP race
(`docs/details/debug-menu-details.md`, part `noplayerai`).

**How the twin was found.** The panel builder (0x1007d8xxx, the same
function as `nophysfix`'s and `nowin`'s buttons, section 41) creates each
button's std::function just before the button: for "Fix Physics Steps"
the vtable 0x102bdfe70 at 0x1007d8ad4, then the label at 0x1007d8b0c. The
label "Player AI" (0x1025d2040) has one reference, 0x1007d8194; the
function object made just before it (0x1007d8158) has vtable
**0x102bdfaf0**, and the next one ("Debug pause", 0x1025d204a, ref
0x1007d8204) 0x102bdfb70: the same 0x80 apart as Android's 0x1edf280 /
0x1edf300. Slot 6 (the call operator, as `nophysfix`'s 0x1007e01e8 in
0x102bdfe70) is **0x1007dfacc**, and its body is Android 0x14e8df8's
instruction for instruction (without Android's stack guard):
`mov w19,#0x2e; mov w0,#0x2e; bl 0x100041f74` (toggle tweakable #46 =
Android 0x146007c(46)); the global tweakables table
`[[0x10324f478]+0x15f8]` (Android `[[GOT 0x1f6d670]+0x15f8]`, the same
offset) into a `GuiEvent_TweakableUpdate` posted by 0x100545fec (Android
0x10e9650); then `GuiEvent_ResumeGame` (event at 0x102bc7760, Android's
second event) by 0x100545f48 (Android 0x10e939c). "Debug pause"'s call
operator 0x1007dfc30 only posts that resume event, as on Android 0x14e8f34:
left as it is. The vtable pointer is the only reference to 0x1007dfacc.

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x1007dfacc | `ff4301d1` `sub sp, sp, #0x50` | `c0035fd6` `ret` | 0x14e8df8 |

The button still shows and does nothing; #46 stays at its default.

**Test** `ios/tools/tests/rr3_ios_debug_menu_test.py` `noplayerai_test`:
the site and its bytes; with `RR3_IOS_I00` set to i00, the vtable's slot 6,
the label, the `#0x2e` arguments, and unicorn runs the patched function
from i00's own `__TEXT` to its `ret` (sp kept). Stacked on i13
(`485167114ff2838b…`): 4 bytes change, `rr3_ios_build.py patches` gains
only `+noplayerai` in the `debug-menu` entry, and every tool's
`--restore` gives i00. **Not tested on an iPhone.**

## 55. `rr3_ios_debug_menu.py` v1.10 parts `settings` v7 / v8: AI Skill Dead survives profile saves (= Android settings v6, issue #911, 2026-11-19)

**The bug (as on Android, `analysis/ai-skill-dead.md`).** Part `settings`
hooks the last `ret` of 0x1006f80f8 (`b settings_load`, section 31). That
function has two callers on iOS too, both in SaveManager:

| Caller | Strings near it | Path | Android |
|---|---|---|---|
| 0x100646248 | `SaveManager.cpp:387`, "SaveManager should only be updated from the main thread.", `player_profile` | update/save | 0x13a2038 |
| 0x100649090 | `SaveManager.cpp:912`, "You can not load save data on a non main thread.", `player_profile`, `character` | load | 0x13a5260 |

So `settings_load` runs after every profile save as well as at start. v4,
v5 and v6 turned a saved Dead (-2) into None (-1) on every load
(`cmn w9,#2; csinv w9,w9,wzr,ne`). A Dead set in the menu was therefore
None again after the next profile save, before the race.

**The fix (= Android settings v6).** One word of the settings code: a
saved Dead skips the AI Skill store, so AI Skill stays as it is. At start
that is None (AI Skill's start value, so a saved Dead still starts as
None, the reason for the old conversion: Dead also stops other players'
cars in OMP); after a save in the same session it stays Dead.

| Address | v5 / v6 | v7 / v8 |
|---|---|---|
| 0x102b516c0 (+0xc0) | `29119f5a` `csinv w9, w9, wzr, ne` | `80000054` `b.eq 0x102b516d0` (past `str w9, [AI Skill]`) |

Everything else is v5's (v7) or v6's (v8) bytes. **Revision numbers:** iOS
v6 is Simon's graphics revision (v5 + two hooks into
`rr3_ios_graphics.py`, section 39), so Android's v6 is iOS **v7** (= v5 +
the fix) and **v8** (= v7 + the graphics hooks, at the same offsets
0x104 / 0x198). The default is v7 (`settings@v7`); `--settings-version 8`
goes with `rr3_ios_graphics.py`, which v1.3 accepts over v6 or v8 (no
byte of that tool changed). `rr3_ios_offline.py` v1.1 accepts v5 or later
(the PRR|Offline entry and flag are the same in v5..v8). `check` still
reads v4..v6 as before (i13 reads `settings@v6`). The asm file
`ios/tools/asm/rr3_ios_debug_menu_settings.s` is now v7; it links to
`SETTINGS_V7_CODE` with its build line.

**Not ported: Android settings v7's PRR|Log (#904).** That entry switches
`log-dex`, a dex (Java) logger that only Android has. iOS has no dex and
no game-side log of ours to switch, so there is no iOS twin.

**Test** `ios/tools/tests/rr3_ios_debug_menu_settings_test.py` (unicorn)
now also runs v7: every v5 check, plus a saved Dead leaves AI Skill at
Dead over a load (the load after a profile save) and at None after a
"restart"; v5 still turns Dead into None. v7 / v8 differ from v5 / v6 in
that one word only. `rr3_ios_debug_menu_test.py` (defaults `settings@v7`;
v6 and v8 still read), `rr3_ios_graphics_test.py` (accepts v8, refuses v7)
and `rr3_ios_offline_test.py` (v6..v8). Stacked on i13 with
`--settings-version 8`: 4 bytes change, `rr3_ios_build.py patches` changes
only `settings@v6` to `settings@v8`, `graphics` and `offline` patch over
it, and every tool's `--restore` gives i00. **Not tested on an iPhone.**

## 56. Add VP stopgap: `rr3_ios_debug_menu.py` v1.11 `trim` v14 / v15 and `mods/rr3_ios_vp_listener.py` v1.0 (= Android trim v10 and `tools/mods/rr3_vp_listener.py` v1, issue #648, 2026-11-19)

The limited menu shows **Championships > Season N > Round M > Add VP**:
one tap adds round(top slider x 10,000) VP Other to that round, so
players can add the VP that a re-used event credits to the wrong season
(PhilouFox's report; Android: `docs/add-vp.md`). Without the mod, a tap
on Add VP crashes the game, on iOS as on Android.

**The twins.**

| What | iOS | Android | How it was matched |
|---|---|---|---|
| SetupChampionshipCheats | 0x1002c82ac | 0xa7786c | the only code reference to "Championships\|Season [0]\|Round [1]\|Add VP" (0x10258646a, ref 0x1002c85f0) and to "...\|Current VP" (ref 0x1002c8374) is in it; the menu builder calls it at 0x1002e0c80, call k = 4 of 0x1002e0c60 + 8k (Android 0xe27830 + 8k: 0xe27850), the one trim nops |
| Add VP handler | 0x1002d3320 | 0xa81a5c | same shape: round lookup `[[..]+0x1330]` (0x100ab0ad0 = 0x9ae77c), `mov w1,#0; mov w2,#0x2710` slider value (0x1002f4bf4 = 0xe3b40c), then `mov w2,#1; bl add_vp` (0x1002d336c = 0xa81aa8), then the menu refresh 0x1002ec014 |
| add-VP routine | 0x100ab5658 | 0x9b4848 | `cmp w2,#1`: VP Other `+0x98` / Permanent `+0x80`, the same 0x7fffffff clamp, then the listener loop over the std::list at this+8 (std::function pointer at node+0x28 on iOS, +0x30 on Android: Apple's std::function is 8 bytes smaller), `cbz x0` to `bl` __throw_bad_function_call (0x100ab57a8) |

Four more calls reach 0x100ab5658 (0x100ab5188, 0x100ac97ac, 0x100acc9bc,
0x100af45e0), as on Android every VP award goes through it. A "VP
Persistent" function near it (0x100ab54a8) has its own inlined copy of the
loop (`cbz x0, 0x100ab5648`). It is not on the Add VP path and Android's
mod has no twin of it, so it is left as it is.

**`mods/rr3_ios_vp_listener.py` v1.0** (`vp-listener`; based on
PhilouFox's mod, Discord, 2026-11-13; re-made by Project Resurrection; a
new folder `ios/tools/mods/`, as `tools/mods/`): an empty listener goes on
to the next one instead of throwing.

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x100ab5774 | `a00100b4` `cbz x0, 0x100ab57a8` | `800000b4` `cbz x0, 0x100ab5784` (`ldr x19, [x19, #8]`: next node) | 0x9b494c, the same two words |

`rr3_ios_build.py` lists the mod tools after the others (`patches` gains
`vp-listener` at the end) and prints a warning (stderr) from
`rr3_ios_debug_menu.problems()` when trim v14/v15 is there without
`vp-listener` (as Android's `problems()`).

**`trim` v14** (the default) = v12 plus:
- the menu builder's call 0x1002e0c80 (`bl 0x1002c82ac`) is kept (not
  turned into `nop`): Current VP and Add VP are built per season and round;
- the filter's `cbz w11, skip` (+0x1c, 0x102b5141c; end of the prefix list)
  becomes `cbz w11, pairs`. `pairs` (164 bytes at 0x102b51460, after the 96
  bytes of filter code in trim's own slot 0x102b51400..0x102b51600; v8's
  prefixes were there, zeros since v10) keeps a label that starts with a
  pair's prefix and ends with its suffix, else goes to `skip`. Its one pair
  is Android v10's: "Championships|Season " + "|Add VP". The label's length
  comes from the Apple libc++ string (byte 23 bit 7 clear: the size is byte
  23; set: the size is at +8). Current VP and the static
  Championships|Placeholder stay hidden. Code:
  `ios/tools/asm/rr3_ios_debug_menu_filter_v14.s` (links to `.text` +
  `.prrpairs` = `TRIM_FILTER_V14`, `.prefixes` = v12's list at 0x102b4f400).

| Address | v12 / v13 | v14 / v15 |
|---|---|---|
| 0x1002e0c80 | `1f2003d5` `nop` | `8b9dff97` `bl 0x1002c82ac` (i00's) |
| 0x102b5141c | `8b010034` `cbz w11, 0x102b5144c` (skip) | `2b020034` `cbz w11, 0x102b51460` (pairs) |
| 0x102b51460..0x102b51504 | zeros | the pair check and its list |

**`trim` v15** = v14 with v13's keep path through `rr3_ios_graphics.py`'s
check (+0x44). `rr3_ios_graphics.py` v1.4 accepts v15 (no byte of that
tool changed). The `pairs` code reaches `keep` (0x102b51444) and `skip`
(0x102b5144c) at their v12 addresses, so with v15 an Add VP label also
goes through the graphics check. The check only hides
"PRR|Framerate Target", so Add VP passes it.

v1.8's command line still defaulted to `--trim-version 10` while the part
said 12. Both are 14 now.

**Tests.**
- `ios/tools/tests/rr3_ios_debug_menu_test.py` `trim_v14_test`:
  - the call kept and its target;
  - one word of the code changed, and its branch lands on `pairs`;
  - the filter run in unicorn: Add VP (long labels) kept with every v12
    label, and Current VP, Placeholder and near misses hidden (a short
    `|Add VP`, a trailing space, `Add VPs`);
  - v12 hides Add VP;
  - `problems()` warns for v14/v15 without the mod, not for v12;
  - graphics over v15;
  - i13's `trim@v13` still read.
- `ios/tools/tests/rr3_ios_vp_listener_test.py`:
  - round trip;
  - both branch targets;
  - with `RR3_IOS_I00`, i00's own listener loop run in unicorn over a fake
    std::list: an empty listener reaches the throw in i00 and is skipped
    after the patch, and the other listeners are called in order.
- Stacked on i13 with `--trim-version 15` and the mod: 163 bytes change,
  `patches` changes `trim@v13` to `trim@v15` and gains `vp-listener`.
  With `graphics` re-applied, the filter run on the stacked file's own
  bytes keeps Add VP and AI, hides Current VP and Cloudcell, and hides
  Framerate Target (the 120 Hz cache byte is 0 in the file). Every tool's
  `--restore` (the mod's too) gives i00.

**Not tested on an iPhone.**
## 57. `rr3_ios_omp_classpos.py` v1.0, `omp-classpos@v1` (= Android `rr3_omp_classpos.py` v1, issue #831, 2026-11-19)

OMP live position per class. In an OMP race the HUD position ("3rd") is
the player's place among the cars of their own class. Each player's class
comes from the MP server, one u32 per roster slot in LOBBY_SETTINGS (msg 6).
With every class 0 (today's MP, or any room that isn't multiclass) it is
the overall position, as i00. Other modes are unchanged. Android doc:
`docs/details/omp-class-position-details.md`. Not tested on an iPhone.

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| ranking 0x10177e4, call **0x1017b30** `bl 0xf6fef8` | **0x100492700** `bl 0x10040baa0` | of i00's loads of the car list `[game+0x47e8]` (Android `+0x5508`) followed by `smaddl` and a `bl`, the only one with `ldr w3,[x19,#0x18]` and `add w2,w20,#1` before the call. The loop around it is Android's instruction for instruction: `order[x20]` from x21, `[R+0x28]` rank store, the vfunc `+0x10` compare, the `[R+0x10]` HUD map, car size 0xab0 (Android 0xaa0) in w23. Same registers at the call: x0 HUD, x1 car, w2 rank+1, w3 count, x19 R, x20 rank, x21 order (iOS: sp+0x224) |
| `StandardHud::SetPosition` 0xf6fef8 | **0x10040baa0** | the call's target. The same body: the per-car map at `hud+0x1c68` (Android `+0x1c48`, key at node `+0x20`), last number `hud+0x17b8` (Android `+0x17a8`) |
| mp = `[[game+0x54c0]+0x188]` | `[[game+0x47a0]+0x188]` | the iOS callers of the lookup load it so (0x100490760, 0x100491a4c and others: `ldr x8,[x8,#0x47a0]; ldr x0,[x8,#0x188]; bl 0x100610398`), the game shift −0xd20 |
| lookup 0x12e7e4c (slot → car index) | **0x100610398** | the same steps, with Android's helper 0x12ec4a0 inlined: `cbz x1` → -1, the map at `mp+0x83b0` (root `+0x83b8`), key = the slot's string at `+0x278`, value `[node+0x38]`, -1 when not found. 27 callers, Android's 0x9fba4c, 0xb2f5ac and others among them |
| roster: slot = `mp+0x158+s*0x308`, 43 slots, used = byte `+0x1c4` (0x12eccd4) | the same | 0x1006101a0 (= Android 0x12e7ea0): `add x19,x0,#0x158`, `mov w22,#0x2b`, `add x19,x19,#0x308`, the used test 0x1006144ec `ldrb w8,[x0,#0x1c4]; cmp; cset eq` |
| msg 6 bit 10 → `slot+0x2e0` (0xbad8c8), bit 11 → `slot+0x2e4` (0xbad8e4) | 0x100607844, **0x100607860** | the only `str` to `+0x2e0` with a `tbz #0xa` just before it, then `tbz #0xb` → `str [x24,#0x2e4]`, in the same reader as `+0x290` (bit 9) |
| game mode `game+0x10c78`, game `[[GOT 0x1f6d5d8]]` | `game+0xff58`, `[0x103251e60]` | sections 41, 50 |

**Changed bytes:**

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x100492700 | `e8e4fd97` `bl 0x10040baa0` | `80fd9a94` `bl 0x102b51d00` | 0x1017b30 |
| 0x102b51d00..0x102b51dfc | zeros | 63 words (`ios/tools/asm/rr3_ios_omp_classpos.s`) | 0xfed4cc..0xfed5d0 |

The cave is in this tool's slot 0x102b51d00..0x102b52000 of the `__TEXT`
gap (zeros in i00). It is two words shorter than Android's: the game
pointer is one `adrp`/`ldr`, with no GOT step. No flag bytes.

**Cave `classpos`** (0x102b51d00), the same steps as Android
(`docs/details/omp-class-position-details.md` §3):
1. **Gate** (x9, x10 only): game = `[0x103251e60]`. If `[game+0xff58]` is
   not 0x18 (OMP), or OnlineComm `[game+0x47a0]` is NULL, or mp
   `[OnlineComm+0x188]` is NULL, it does `b 0x10040baa0` with every
   register as the ranking left it.
2. **Frame** of 0xf0 bytes: x29/x30, x0/x1, x3, and x22..x24 (the
   ranking's). `cls[43]` sits at `sp+0x40`, zeroed.
3. **Class per car.** For each used slot, `ci = 0x100610398(mp, slot)`. If
   `ci < [R+0x18]` and `ci < 43`: `cls[ci] = [slot+CLASS_FIELD]`.
4. **Position.** `pos = 1 + #{k < rank : cls[order[k]] == cls[order[rank]]}`.
5. **Back.** x0, x1, x3, x22..x24, x29 and x30 are restored, `w2 = pos`,
   then `b 0x10040baa0`. x30 is still 0x100492704.

`CLASS_FIELD` is 0x2e4 (bit 11), final as on Android (#831 Q1, Tom
2026-11-23). Only the word at 0x102b51d84
depends on it: `b942e6e9` for 0x2e4, `b942e2e9` for 0x2e0. The tool
computes it from its constant, and the asm takes it with
`--defsym=CLASS_FIELD=`. Keep the two tools the same.

**Checked** (`ios/tools/tests/rr3_ios_omp_classpos_test.py`, unicorn):
- i00's ranking block 0x1004926ec..0x100492704 runs into the cave. The
  lookup is answered from a table and scrambles x1..x18.
- These cases are the same as Android's test: i00, career mode, no
  OnlineComm, no mp, every class 0, two classes at every rank, empty /
  unmapped / out-of-range slots, a car with no slot, the class in the
  other field only, a full 43-slot roster.
- Each run checks the HUD, car, count, position, return address, sp and
  x19..x29.
- The cave matches the asm.

Stacked on i13: only 0x100492700 and the cave change, both i00 bytes in
i13. `rr3_ios_build.py patches` gains only `omp-classpos@v1`. Every tool's
`--restore` gives i00.

**Untested assumptions:** as on Android (§6 there), plus that the iPhone's
MP roster gets the same msg 6 fields (the reader's code is the same).

## 58. `rr3_ios_update_link.py` v1.0, `update-link@v1` (= Android `rr3_update_link.py` v1, issue #783, 2026-11-19)

The game's two update popups open our download page instead of the App
Store:
- **Update Now** on "NEW UPDATE AVAILABLE" (CC `--update-callout`,
  subsync 10715);
- **OK** on "Update Required" (10790, which CC never sends).

The page is `--url`, by default **`https://site.example.org/ios/`**: the
site's iOS page with both IPAs (Tom, 2026-11-19). Android opens `/update`,
a redirect to the current Android download page. A URL other than the
default is shown in the `patches` entry, as `update-link@v1 url=URL`
(Android's form since 2026-12-02, #1366; was `update-link@v1=URL`). Android
research: `analysis/update-required.md` §9. Android doc
`docs/details/update-link-details.md`. Not tested on an iPhone.

**How each twin was found** (i00):

| Android | iOS | How |
|---|---|---|
| Update Now handler 0x13c1568 (`ldr x8,[x0,#8]; ldr w9,[x0,#0x10]; str w9,[x8,#0xfc8]; b 0x12babbc`) | **0x1007245ac**, `b` at **0x1007245b8** | the only place in i00 with these four instructions in a row (the same offsets: the version is stored at `+0xfc8`, then a tail call) |
| store redirect 0x12babbc (an AppPromptManager object: vfunc `+0x78`, then that result's vfunc `+0x98` = Java `OpenStorePage()`) | **0x1005ebd1c** | the handler's tail-call target: `[0x103287ff0]`, vfunc `+0x78`, then the result's vfunc `+0x98` by `br`. These are the same two calls, without Android's null and `+0x4c1` checks. Callers: this `b` and two `bl`s, as on Android (0x13c1574, 0x13c117c, 0xcdc468) |
| Update Required OK 0x13c117c `bl 0x12babbc` | **0x10072419c** | in the function just before the Update Now handler, as on Android: it is reached when the pressed button's string matches either of two strings (`[0x103288140]`, `[0x1032880e0]`, both compared with memcmp). Android's two byte loops 0x13c10c8 / 0x13c1148 do the same |
| other caller 0xcdc468 | 0x100149370 | not patched, as on Android |
| open URL 0x1cbc61c | **0x10170a87c** `cc::LaunchExternalBrowser(const std::string&)` | sections 33 and 36 (`browser-rr3`, `community`). It takes the string's data pointer (`ldrsb [x0,#0x17]` long flag → `[x0]`), makes an NSString of it (0x10170b204) and calls UIApplication openURL |

**Changed bytes:**

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x1007245b8 | `d91dfb17` `b 0x1005ebd1c` | `92b69014` `b 0x102b52000` | 0x13c1574 |
| 0x10072419c | `e01efb97` `bl 0x1005ebd1c` | `99b79094` `bl 0x102b52000` | 0x13c117c |
| 0x102b52000..0x102b52100 | zeros | 48 bytes of code, the URL, a NUL, then zeros | 0xfed480..0xfed4cc |

The cave is this tool's slot 0x102b52000..0x102b52100 of the `__TEXT` gap
(zeros in i00; the whole slot is the tool's, and `--restore` writes zeros
back). No flag bytes.

**Cave `update_link`** (0x102b52000, `ios/tools/asm/rr3_ios_update_link.s`):

```
stp x29,x30,[sp,#-0x30]!; mov x29,sp
adr x9, url                       (0x102b52030)
mov x10, #LEN                     (+0xc, written by the tool from --url)
mov x8, #0x100; orr x8,x8,#1<<63  (cap | long flag; URLs < 0x100)
stp x9,x10,[sp,#0x10]; str x8,[sp,#0x20]
add x0,sp,#0x10; bl 0x10170a87c   (cc::LaunchExternalBrowser)
ldp x29,x30,[sp],#0x30; ret
url: the URL, NUL
```

The string is an Apple libc++ long `std::string` `{data, size, cap |
1<<63}` (long flag in bit 7 of byte 23). It lives on the cave's own frame
and is never freed. Both callers go on as after the store redirect:
- Update Now returns to the popup code (a tail call, as before).
- Update Required returns to 0x1007241a0, which reloads w20 from its own
  frame.

`check` reads the URL back from the cave and accepts it only if the size
word matches. The URL must start with `http://` or `https://`, be
printable ASCII with no spaces or `;` (the `patches` column's
separator), and be at most 207 characters.

**Checked** (`ios/tools/tests/rr3_ios_update_link_test.py`, unicorn on
i00's own words):
- Update Now: i00 stores the version and goes to the store redirect. The
  patched code stores the version and calls `LaunchExternalBrowser` once,
  with a long string whose data is the URL and whose size is its length.
  It then returns to the caller with sp and x19..x28 kept.
- Update Required OK: the same, back at 0x1007241a0.
- URLs: the default, `/update`, and a 207-character one.
- Tool round trips, with the default URL and with `--url`.
- Bad URLs are refused.
- The cave matches the asm.

Stacked on i13: only the two sites and the slot change, all i00 bytes in
i13. `rr3_ios_build.py patches` gains only `update-link@v1`. Every tool's
`--restore` gives i00.

**Not known:** whether iOS shows the 10715 popup the same way (the
ServerMessageChecker code around it is the same shape; the callout's
targets in CC decide which phones get it). Not tested on an iPhone.

## 59. `rr3_ios_rrtv_link.py` v1.0, `rrtv-link@v1` (= Android `rr3_rrtv_link.py` v1, issue #888, 2026-11-19), and how an `rr3://` link comes back on iOS (#918)

The "REAL RACING TV" popup (CC's news answer 10748) shows VIEW CONTENT for
content items (type 2). In i00 its click reaches the RRTV web helper,
which opens YouTube for videos but returns at once for content. With the
patch, a content item whose string 2 is not empty opens string 2 in the
phone's browser. The server sends it per item (CC `--news` key `url`).
An empty string 2 works as before. Android research:
`analysis/rrtv-view-content.md`. Android doc
`docs/details/rrtv-link-details.md`. Not tested on an iPhone.

**How each twin was found** (i00):

| Android | iOS | How |
|---|---|---|
| RRTV web helper 0xa648a4 | **0x1001b9424** | the only code reference to `https://www.youtube.com/watch?v=` (0x102578a71; Android 0x3dabc4) is at 0x1001b9590, in this function. The body matches Android's step for step: the item copied to `this+0x28..` (`+0x38`, then strings at +0x40, **+0x58** (string 2), +0x70, +0x88, +0xa0, +0xd0, +0xe8, +0x100, +0x118), `strb [x19,#0x130]`, the flag check 0x1005d14c4 (Android 0x118a948), `ldr w8,[x19,#0x30]; cmp w8,#2; b.eq` (content → return 1), then the YouTube URL + string 2 → `cc::LaunchExternalBrowser` |
| its one caller 0x118b3d0 (NewsRoomManager) | 0x1005d1e64 | the only `bl 0x1001b9424` |
| site 0xa649fc `b.eq 0xa64a94` | **0x1001b9574** `b.eq 0x1001b960c` | right after `cmp w8,#2`; 0x1001b960c is `mov w0,#1` and the helper's epilogue |
| string 2 in x21 (`this+0x58`) | **x20** = `this+0x58` (0x1001b94e8 `add x20,x19,#0x58`) | x20 is still that pointer at the site (only read since). 0x1001b95a4..0x1001b95b8 reads it as an Apple libc++ string: byte `+0x17` signed, long → data `[x20]`, size `[x20+8]`; short → data x20, size = that byte |
| open URL 0x1cbc61c | 0x10170a87c `cc::LaunchExternalBrowser(const std::string&)` | the helper's own video path calls it (0x1001b95f0); sections 33, 36 and 58 (`update-link`) |

**Changed bytes:**

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x1001b9574 | `c0040054` `b.eq 0x1001b960c` | `e362a614` `b 0x102b52100` | 0xa649fc |
| 0x102b52100..0x102b52128 | zeros | 10 words (`ios/tools/asm/rr3_ios_rrtv_link.s`) | 0xfed5d0..0xfed5fc |

The cave sits in this tool's slot 0x102b52100..0x102b52200 (zeros in i00;
the spare 0x102b50460..0x102b50800 is not needed). No flag bytes. `b.cond`
can't reach the cave, so the site is a plain `b` and the cave tests the
flags itself:

```
b.eq 1f ; b 0x1001b9578                 (types 0/1: the video path, as i00)
1: ldrsb w8,[x20,#0x17] ; ldr x9,[x20,#8]
   cmp w8,#0 ; csel x8,x9,x8,lt          (size: long [x20+8], short byte 23)
   cbz x8, 2f                            (empty: as i00)
   mov x0,x20 ; bl 0x10170a87c           (the phone's browser)
2: b 0x1001b960c                         (return 1, as i00)
```

x0, x8, x9 and the call's scratch registers change. The helper saved
x30 in its prologue, and its epilogue (0x1001b9618..) reloads x8 and x9
before reading them.

**Checked** (`ios/tools/tests/rr3_ios_rrtv_link_test.py`, unicorn on
i00's words 0x1001b956c..0x1001b9578): 3 types × 5 strings (empty short,
empty long, a 22-character short, a 23-character long, a long URL) ×
i00 and patched.
- Videos reach 0x1001b9578 in both.
- Content reaches 0x1001b960c in both. Only the patched code calls
  `LaunchExternalBrowser`, once, with x0 = string 2, and only when the
  string is not empty.
- x19..x29, x30 and sp are kept.
- The cave matches the asm.

Stacked on i13, only the site and the cave change, both i00 bytes in
i13. `rr3_ios_build.py patches` gains only `rrtv-link@v1`. Every tool's
`--restore` gives i00.

### 59.1 #918: does the running iPhone app take its own `rr3://` link?

On Android, `rr3://MultiplayerInvite/…` in string 2 goes to
`Activity.startActivity`, comes back into the running game through
`onNewIntent` → `HandleLaunchURL`, and reaches the invite popup (#918).
On iOS, `LaunchExternalBrowser` calls UIApplication `openURL:` with the
same string. This is what the iOS executable does with it (static
reading of i00, not tested):

1. **The way in.** `RealRacingAppDelegate` (class name from its class_ro;
   method list 0x102dcdb18, 34 methods) implements:
   - `application:openURL:options:` at **0x10092cbac**;
   - the old `application:openURL:sourceApplication:annotation:` at
     0x10092ccbc.

   iOS 9 and later call the first. It passes the URL to two SDKs
   (`[… sharedInstance] application:openURL:sourceApplication:annotation:`
   and `[… getComponent] notifyApplicationOpenedByUrlWithApplication:…`).
   Then it **only stores the link**: `self.launchURL =
   url.absoluteString`, `self.launchDictionary = options`,
   `self.launchUrlAvailable = YES`, and it returns YES. (The selectors
   were read from the `__objc_stubs` the code calls.)
2. **Where it is used.** `applicationDidBecomeActive:` **0x10092d300**
   (method list entry 0x102dcdc68) checks the stored link
   (0x10092d390). If one is there, it:
   - copies `launchDictionary` into its C++ object (`+0x1a0`);
   - makes a std::string of `launchURL` and calls **0x1000904d8(url, "",
     1)**;
   - clears all three properties.

   0x1000904d8 copies the URL into the game's launch-URL string
   0x10324f618. With the flag set, it also hands it to the platform
   object `[0x103287ff0]` (vfuncs +0x110 and +0x130) when that object's
   +0x491 is 1.
3. **To the game's rr3:// dispatcher.** The deep-link object
   (`[game+0xf7e0]`) reads 0x10324f618 back through its getter
   0x100090578, at 0x1001422cc in 0x1001421fc (also at 0x10013fa14 and
   0x10013e0b8). Then:
   - **0x100144888** splits it into command and parameters (`strtok
     "://"`, `rr3`, `/`; = Android 0xcd8768, section 35) at `+0x98` and
     `+0xb0`;
   - **0x100142848** calls **0x1007c0e6c([game+0x17f8], cmd, params,
     1)**: the deep-link dispatcher, where `MULTIPLAYERINVITE` is case 13
     (section 35; = Android 0x14c7a7c → the invite popup);
   - it clears the URL with 0x1000904d8("", "", 0).

   0x100142848 is also called from 0x10046183c, 0x1007bb0ec and
   0x1007be074 (each with `[game+0xf7e0]`), so a pending command is run
   when the game reaches those points.

So the code path exists: an `rr3://MultiplayerInvite/…` link that
reaches the app delegate ends in the same dispatcher as Android's. Two
things are not known:
- **The URL scheme.** Whether the IPA's `Info.plist` lists `rr3` under
  `CFBundleURLTypes` is not known: the plist is not in the repo. If it
  doesn't, `openURL:` with `rr3://` does nothing. To check, run
  `plutil -p Payload/RealRacing3.app/Info.plist` and look for
  `CFBundleURLSchemes`.
- **Timing (most likely a problem).** When a foreground app opens its own
  scheme, UIKit calls `application:openURL:options:` directly. The app
  doesn't go inactive, so `applicationDidBecomeActive:` doesn't run
  again. This is general iOS behaviour, not read from this binary. The
  link is then only stored and acted on the next time the game becomes
  active (after the player leaves the app and comes back, or after a
  notification or Control Center pull). For a 15-minute invite, that may
  be too late or confusing.

**If the iPhone test shows nothing, or a late popup:** port #918's
fallback (`rrtv-link@v2`) to iOS. For `rr3://` strings, the cave would
call the parser 0x100144888, the manager getter 0x100074d44 and the
dispatcher 0x1007c0e6c itself, as `rr3_ios_browser_links.py` does
(section 35). That needs no URL scheme and runs at once. Another option:
call 0x1000904d8(url, "", 1), which takes the same path as
`applicationDidBecomeActive:`, but the pending link would still wait for
the deep-link object's next check. Not done here (research only, as
asked).

**Done since:** `rrtv-link@v2` (v1.1, 2026-11-26) takes the first way;
section 68.

## 60. `rr3_ios_asset_path.py` v1.0, `asset-path@v1` (issue #401 option (a), 2026-11-23)

iPhones never downloaded our asset update (#401 since i03). The cause is
a missing `/` in EA's iOS code (#401, comment of 2026-11-23):
- **The folder.** Cloudcell init 0x10013d548 sets the AssetManager's
  download folder to
  `NSSearchPathForDirectoriesInDomains(NSCachesDirectory)[0]`
  (0x1005e091c, called at 0x10013d6cc), i.e. `.../Library/Caches` with
  **no trailing `/`**. It goes to SetAssetsDownloadPath (AM vfunc `+0x48`
  0x1016c254c, `blr` at 0x10013f384), which normalises it (0x1016dba38)
  and pushes it onto the folder vector `AM+0x120`.
- **The writer.** The 10449 md5 check 0x1016c4454 writes the update list
  as `GetAssetsDownloadPath()` (`+0xe8` 0x1016cc680) + name + `".tmp"`,
  with nothing in between (append 0x1016c46bc, `fopen "wb"` 0x1016c46d8):
  `.../Library/Cachesasset_list_updates.txt.tmp`.
- **The reader.** LoadAssetList 0x1016c4fc8 finds lists with `+0xf0`
  0x1016c3b80, which builds folder + `/` + name: `Asset List not found`
  (0x1016c5bb4), nothing is downloaded.

Android's folder is `<files>/.depot/`, **with** the `/` (develified lib
0x12a59a4 builds it from `"/.depot/"` 0x3990f0; `+0x48` at 0xcd2e84), so
the same writer gives `.depot/asset_list_updates.txt.tmp` there.

**Fix (option (a), Tom 2026-11-23):** the iOS folder ends in `/` too, so
the AssetManager is in Android's state. One `bl` replaces
`add x1, sp, #0xf0` just before the setter; the new code appends `"/"`
to the caller's folder string and sets `x1` as the replaced instruction
did. No Android twin (Android needs nothing). Not tested on an iPhone.

**Changed bytes:**

| Address | i00 (= i13) | Patched |
|---|---|---|
| 0x10013f380 | `e1c30391` `add x1, sp, #0xf0` | `f83da894` `bl 0x102b4eb60` |
| 0x102b4eb60..0x102b4eb8c | zeros | 10 words + `"/"` (`ios/tools/asm/rr3_ios_asset_path.s`) |

```
stp  x29, x30, [sp, #-0x20]!
mov  x29, sp
stp  x0, x8, [sp, #0x10]        ; AM, its vfunc +0x48 (both live into blr x8)
add  x0, sp, #0x110             ; the caller's std::string at its sp+0xf0
adr  x1, "/"
bl   0x102270968                ; std::string::append(const char*)
ldp  x0, x8, [sp, #0x10]
add  x1, sp, #0x110             ; x1 = the caller's sp+0xf0
ldp  x29, x30, [sp], #0x20
ret
"/\0"
```

The cave is this tool's slot 0x102b4eb60..0x102b4ec00, after `__eh_frame`
(ends 0x102b4eb54; one zero word left after it) and before Simon's toast
at 0x102b4ec00; zeros in i00 and i13; 44 bytes used. No flag bytes. The
caller's sp is unchanged across the `bl`, so its string is at
`sp + 0x20 + 0xf0` in the cave's frame. Every other caller-saved register
is dead at the site: the next instruction is a call. The caller saved
x30 in its prologue. 0x102270968 is the `__stubs` entry of
`std::string::append(const char*)` (indirect symbol 2544), the call EA
makes at 0x1016c3c7c.

### 60.1 Checks before writing the code

**1. `sp+0xf0` holds only the Caches path at the setter.** From
0x10013d73c (`strb wzr` ends the copy) to 0x10013f380, the only
instructions that name `sp+0xf0..0x107` are 0x10013dd7c
`add x1, sp, #0xf0` → 0x10013dd80 `bl 0x102270a4c`
(`std::string::operator=(const string&)`: it copies the folder into a
config struct at `sp+0x360+0x60` and doesn't change it). No other base
register points into it (the neighbour strings are `sp+0xd8` and
`sp+0x108`; no `x29`-relative access to `x29-0x490`). Every branch out of
the range goes to 0x10013fd98 (`length_error`); no branch from outside
enters it. After the setter, init uses the string once more:
0x10013f844..0x10013f8c4 `[NSURL fileURLWithPath:[NSString
stringWithUTF8String:]]`, `fileExistsAtPath:` on its `path`, then
`setResourceValue:@YES forKey:… error:` (the folder excluded from
backup). A directory path with a trailing `/` gives the same URL and
`path`, so this is unchanged. The config copy at `sp+0x3c0` was made
before the hook and keeps the old value.

**2. The normaliser keeps one trailing `/`.** 0x1016dba38: a copy of the
string, then (1) every `/` or `\` becomes `/`, and a `/` right after a
`/` is erased (`//` → `/`); (2) `./` at the start or after a `/` is
erased; (3) `/../` goes up one level (`rfind('/')` + `erase`). None adds or
removes a final `/` that follows a name. The setter 0x1016c254c only
checks the vector is empty (assert), normalises and pushes; it returns
`this` (the caller's next `ldr x8, [x0]` needs AM). Emulated in the test:
`.../Library/Caches/` in, `.../Library/Caches/` in `AM+0x120`.

**3. Every user of the folder works with the trailing `/`.** Searched the
whole executable: every `blr` and `br` through a `+0xe8` vtable slot (81 +
13 sites), every reference to `AM+0x120`/`+0x128`, and every pointer to
0x1016cc680, 0x1016c3b80 and 0x1016c254c (each only in the AM vtable
0x102c5dc98). Only AssetManager code (0x1016c0000..0x1016d0000) calls
`+0xe8` on AM and uses the result as a string; the other `+0xe8` sites
are other classes (their result is not a string, or the object is not AM:
e.g. the `br` thunks 0x101700430 and 0x10016d424). The users:

| Where | What it builds | With `Caches/` |
|---|---|---|
| 0x1016c254c `+0x48` / 0x1016c279c `+0x50` | push onto `AM+0x120` (`+0x50` adds the second, read-only folder) | normalised, kept |
| 0x1016c3b80 `+0xf0` (list lookup) | each folder + `/` (when the name has none) + name, **normalised**, then `stat` | `Caches//x` → `Caches/x`: unchanged |
| 0x1016c466c (md5 check, the bug) | folder + name + `.tmp`, `fopen "wb"` | `Caches/asset_list_updates.txt.tmp`: **now the file `+0xf0` finds** |
| 0x1016c2af4 | folder + `/` + name, `remove` | `Caches//x` |
| 0x1016c35d0 (cache load) / 0x1016c711c (cache save) | folder + `"/asset_list_base.txtCache.txt"`, `fopen "rt"` / `"wt"` | `Caches//asset_list_base.txtCache.txt` |
| 0x1016c50a0 | folder + `/` + `[AM+0x220]`, `stat`, then LoadAssetList | `Caches//x` |
| 0x1016c53fc (cache entries) | folder + entry name, `stat` ("Untracked asset file in cache") | names start with `/` (`/vehicles/…`): `Caches//vehicles/…` |
| 0x1016c5638 | folder + name + `.ast` (concatenation 0x1016caaf0), `stat` | as above |
| 0x1016c578c (space left) | `find(folder)` in the list path from `+0xf0`; at position 0 = a list in the download folder | `Caches/` is still a prefix of the (normalised) `Caches/x` |
| 0x1016c5cd8 | free space of the folder (platform vfunc `+0x90`) | a directory path; a trailing `/` is accepted (the syscall not traced) |
| 0x1016c991c, 0x1016cb39c, 0x1016cb8c8 | folder + name + `.ast`, `stat` / `remove` / `fopen "rb"` | `Caches//…` |
| 0x1016ca0b0, 0x1016ca4ac | folder + `/name` (a `/` added when the name has none), `remove`; the AM map is then searched by the **relative** name only | `Caches//…` |
| 0x1016cae0c (download write) | folder + name + `.ast`; the directory part (cut at the last `/`) is made with mkdir -p 0x1016dbd24 **from index len(folder)**, then `fopen "w+b"` | the only length cut: it starts after the folder, so it skips `Caches/` and makes `/vehicles/…` below it, as before. A `//` in the path is a `mkdir` of an existing directory (`EEXIST`, accepted) |

No code compares the folder with a full path other than 0x1016c578c's
prefix search, and nothing cuts a relative name or a cache key out of a
full path by the folder's length: the AM map (`AM+0x198`) and the cache
file's entries use the list's relative names (`/vehicles/…`), never the
folder. Android runs the same code with `.depot/`, i.e. exactly this
state.

**4. Files already on iPhones are still found.** Asset names in the lists
and the cache start with `/` (`/vehicles/2012_audi_tt/2012_audi_tt_h.m3g`,
`analysis/asset-download.md` §4), and EA adds the `/` itself before
`asset_list_base.txtCache.txt`. Before the patch those were
`Caches/vehicles/…` and `Caches/asset_list_base.txtCache.txt`; now they
are `Caches//vehicles/…` and `Caches//asset_list_base.txtCache.txt`, the
same files for POSIX (`fopen`, `stat`, `remove`, `mkdir`). Lists found by
`+0xf0` are normalised to the same path as before. So no download starts
again, and the cache (which the game trusts over the disk) is read from
the same file. The stray `Library/Cachesasset_list_updates.txt.tmp`
written by earlier builds stays where it is, unused.

### 60.2 Tests

`ios/tools/tests/rr3_ios_asset_path_test.py` (unicorn, on i00's own words
for the init site 0x10013f378..0x10013f390, SetAssetsDownloadPath, the
normaliser, GetAssetsDownloadPath and `+0xf0`; libc++/libc calls done in
Python):
- i00: AM folder `.../Library/Caches`; the writer's file
  `…/Cachesasset_list_updates.txt.tmp`, the lookup's
  `…/Caches/asset_list_updates.txt.tmp` (the bug, reproduced).
- Patched: AM folder `.../Library/Caches/`; the writer's and the
  lookup's file are both `…/Caches/asset_list_updates.txt.tmp`. The
  caller goes on at 0x10013f388 with x0 = AM, x19..x29 and sp kept.
- The tool round trip, foreign bytes refused, the asm builds the
  embedded bytes, and no byte is shared with the 37 other tools (all of
  `rr3_ios_build.TOOLS` patched on one synthetic file).

On the real files: on i13 (`48516711…`, rebuilt from i09 with the tools,
same md5) the patch changes 42 bytes, at 0x10013f380 and in the cave;
`rr3_ios_build.py patches` gains only `asset-path@v1`; `--restore` gives
i13 back; every tool's `--restore` gives i00. On i00, `patch` then
`--restore` gives i00.

## 61. `rr3_ios_wtt.py` v1.1, `wtt@v2`: WTT only (Simon, i14-beta, 2026-11-22)

This new version keeps the limited series and TTC at the original dates
EA gave them. Version 1.0 (`wtt@v1`, section 18) moved the Weekly Time
Trials (WTT), plain limited-time series (LTS), Seasons LTS and Time Trial
Competitions (TTC) together, using one hook.

**Device tests showed (Simon):**

- Moving plain LTS and Seasons LTS dates triggers the 274 MB download
  screen at boot.
- Moving TTC dates shows a 74 MB download screen instead.
- The WTT-only build boots the game without that screen. The WTT card is
  active.

`wtt@v2` moves only the WTTs. Plain LTS, Seasons LTS and TTC keep their
EA dates (shift 0). It is the tool's default since v1.1; `--version 1`
still writes `wtt@v1` (with `--lts-start` and `--round-start`, which v2
refuses), and `check` recognises both.

**Cave and hook, v1 vs v2:**

| | `wtt@v1` (v1.0) | `wtt@v2` (v1.1) |
|---|---|---|
| Hook site (`sub x11, x19, x25`, `6b0219cb`) | 0x1000dfa58 | 0x1000dfa58 (unchanged) |
| Replacement `bl` | `d2888994` (`bl 0x102341da0`) | `f7888994` (`bl 0x102341e34`) |
| Cave | 0x102341da0..0x102341e1c, 124 bytes (31 words) | 0x102341e34..0x102341ec4, 144 bytes (36 words) |
| Code | `ios/tools/asm/rr3_ios_wtt_v1.s` | `ios/tools/asm/rr3_ios_wtt.s` |
| TTC (sub type 2 without the WTT flag) | takes the LTS shift | its own block (words 31-35), shift 0 |
| Shifts written | WTT, LTS, round from the three options | WTT from `--start`; LTS, round, TTC 0 |
| `patches` entry | `wtt=2026-11-17+lts=2026-11-17+rounds=2026-11-17` | `wtt@v2=2026-11-17` |

**Why the cave moved:** the TTC block needs more room than the old cave
had: 0x102341da0 has only 128 zero bytes before the debug menu's `modes`
clamp (0x102341e20, 20 bytes, section 20). The free zeros after it start
at 0x102341e34, so the new cave sits there. The debug menu code is not
overwritten. The `bl` encoding changes because the target address
changes; the hook site itself is unchanged. v2's code is v1's with one
word changed (word 7, `cbz w8` now goes to the TTC block: `a8010034` ->
`08030034`) and the five-word TTC block added; with every non-WTT shift
0 the `add`s add nothing, so those records keep EA's dates.

**What v1.1 changed in Simon's v2.0 tool** (his commit `c930509e`, same
bytes): the version is 1.1 (a new revision in the same tool, as the other
iOS tools number them); v1 is kept (`--version 1`, its own cave, `check`
and `contents()` still read it); the `patches` entry is `wtt@v2=DATE`
(his read `wtt=2026-11-17+lts=2016-03-10+rounds=2021-01-06`, EA's first
dates printed for a shift of 0, which looked as if LTS were moved); a v2
cave is recognised only with the non-WTT shifts 0; `--restore` clears
either cave; `--wtt-only` is gone (v2 is the default); the asm is in the
repo.

**How to use** (from `ios/tools/`):

```bash
python3 rr3_ios_wtt.py check EXE
python3 rr3_ios_wtt.py patch IN OUT                       # wtt@v2, WTT week 1 = 2026-11-17
python3 rr3_ios_wtt.py patch IN OUT --start 2026-11-17    # a Tuesday
python3 rr3_ios_wtt.py patch IN OUT --version 1 [--lts-start D] [--round-start D]
python3 rr3_ios_wtt.py patch IN OUT --restore
```

After patching, re-sign the IPA before installing.

**Checks (2026-11-25):** `tests/rr3_ios_wtt_test.py`: round trip for both
revisions, v1 -> v2 -> v1, `--restore` from either gives the original,
both asm files build the two templates, and the twelve emulator cases of
section 18 on each cave (v2: only the WTT cases move). On i13 the tool
writes 126 bytes and gives the same file as Simon's tool (md5
`edd652f3…`); that plus `champ-claim` and the tag is i14-beta (section
63).

## 62. Round Hub unlock (`championships.bin.nct`, data; Simon, i14-beta)

**i14 only; superseded.** Simon's Roundhub unlock for i14 (with
`champ-claim`, section 63). Android does the same without a lib change:
`tools/rr3_championships.py` v3 `open` puts every round live 2026-11-01 ->
2037-01-01 and CC serves that file in the asset update; iPhones get it once
a build has `asset-path` (section 60). Tom's decision (2026-11-25): stay
with the Android version, so this IPA edit is left out of new builds.

Base IPA: `RR3 14.0.1.ipa` (clean IPA).
Game binary (`Payload/RealRacing3.app/RealRacing3`): this edit doesn't
touch it. i14-beta's binary also has `champ-claim` (section 63), which
goes with this edit (Simon, 2026-11-25).

Round Hub, Seasons 1-5.
File: `Payload/RealRacing3.app/res/data/championships.bin.nct`, 157,656
bytes. Output: `championships.bin.nct` (in the i14-beta IPA; no tool
writes it yet).

| Change | Field | Old value | New value |
|---|---|---|---|
| Round start time, all 39 rounds (2021 to 2025) | round field 4 | original dates | 1795096846 (19 Nov 2026, 14:00:46 UTC) |
| Round duration, all 39 rounds | round field 5 | original durations | 1577880000 s (50 years) |
| Extra round date, 33 rounds (2021 R1 to 2024 R7) | round field 9 | 2022 to 2026 dates (already past) | 3372976846 (start + 50 years) |

The 4 rounds that showed before (2025 R1-3, 2024 R8) have no field 9 and
were not changed. The 2024 Rookie rounds have a different layout and were
not changed. Fields: `analysis/championship-data.md` ("Round").

**Result:** all Seasons 1-5 rounds show as open and playable from the new
date, 19/11/2026.

(Simon's first version of this section was headed "... and audio
changes", with nothing under it; the heading is dropped until he
describes them.)

## 63. `rr3_ios_champ_claim.py` v1.0, `champ-claim@v1` (Simon's edit in i14-beta, 2026-11-25)

i14-beta has two changed words in EA's championship code
(`ChampionshipLogic.cpp`) that no tool or doc had. This tool writes them.

**i14 only; superseded.** Simon's Roundhub unlock for i14, with his
championships.bin edit (section 62). Simon (2026-11-25): "Enables all
roundhub from the 19th November with a 50 year expiration. This was
before I knew you got it to work properly on Android." Superseded by
Android's served championships.bin (`tools/rr3_championships.py` v3
`open`). Tom's decision (2026-11-25): stay with the Android version; the
patch is left out of new builds. The tool is kept so `patches` reads
i14. What the code does, read from i13 and from the Android twin:

| Address | i00 | i14-beta |
|---|---|---|
| 0x100aaed70 | `321c0094` `bl 0x100ab5e38` | `00008052` `mov w0, #0` |
| 0x100aaee90 | `ea1b0094` `bl 0x100ab5e38` | `00008052` `mov w0, #0` |

**0x100ab5e38** (= Android 0x9b50b4) is a `std::find` over the 32-bit
ids in the vector at `[x0+0x50..+0x58]` of a round's progress object:
the reward tiers already claimed. It returns 1 if the id is there.
(Android's other per-round fields, `analysis/reused-series-vp.md` 4: VP
at +0x80 and +0x98, total 0x9b5140.)

**TierState 0x100aaed4c** (= Android 0x9ac0e8, the call at 0x9ac10c),
`(progress, round, tier)` -> state bits, or-ed:
- 4 = claimed: the tier's id is in the claimed list (the patched call;
  `cmp w0, #0; mov w8, #4; csel w19, w8, wzr, ne`);
- 2 = locked: the round's VP (0x100ab5eec) is below the tier's threshold
  (tier +4);
- 1 = timed out: the tier has a time (+0x38 >= 1) and round start
  (+0x50) + that time < now.

Callers: 0x100ac1b14, 0x100ac8b74, 0x100b16234 (Android 0xa1a898,
0xa1a8c0, 0xa27c34, 0xa2dad8; the first two are next to the VP bar's
update 0xa19864, `GuiChampionshipRoundVpBar`).

**NextTier 0x100aaee34** (= Android 0x9ac1c4, the call at 0x9ac220),
`(progress, round, &prev)`: walks the round's tiers (+0x78..+0x80) and
returns the first that is neither claimed nor timed out; a claimed tier
is written to `prev` and passed over; NULL when none is left. Callers:
0x100ac1aec, 0x100aeef58 (Android 0xa1a874, 0xa58750).

**With the patch:** state 4 is never set, so every tier reads as not
claimed: claimed tiers show as claimable (or locked) again, and NextTier
returns the first tier not timed out, claimed or not (so a round whose
tiers were all claimed in EA's time still has a "next" tier). **Claiming
is not changed:** the claim function 0x100ab57ac (= Android 0x9b4984)
checks the claimed list itself (its own find, not 0x100ab5e38) and
refuses a second claim with "Reward already claimed!" (0x1025f78e0). The
other eleven callers of 0x100ab5e38 are not changed. With every round
reopened (section 62), rounds a player finished in EA's time don't count
as claimed or completed.

**Android twin:** the same two calls, `bl 0x9b50b4` at 0x9ac10c and
0x9ac220 (the Android code tests `tst w0, #1` instead of `cmp w0, #0`;
`mov w0, #0` works the same). No Android tool writes them
(`tables/lib-patch-sites.csv`), and none is needed: Android reopens the
rounds with the served data alone.

**Checks (2026-11-25):** `tests/rr3_ios_champ_claim_test.py`: round
trip, foreign bytes refused, both i00 words are `bl 0x100ab5e38`, no
byte shared with the 38 other tools of `rr3_ios_build.TOOLS`, and the
emulator runs TierState's first five words (i00's own) with the find
stubbed to "in the list": i00 gives 4, patched 0, the find not called.

**i14-beta rebuilt byte for byte:** i09 (`game/ios/`) -> Simon's i11
(`c6a51dc7…`) -> i13 (`48516711…`) with the README recipes, then
`rr3_ios_wtt.py` (v2, default), `rr3_ios_champ_claim.py` and
`rr3_ios_build_tag.py --tag "PRR i14-beta"`: md5
`dfea12461357ff40daca22ff88094b88`, 135 bytes from i13 (wtt 126,
champ-claim 8, tag 1). `rr3_ios_build.py patches` reads every part (no
"unrecognised"); `--restore` of `wtt` and `champ-claim` and the i13 tag
give i13; every tool's `--restore` gives i00. i14 has no `asset-path`
(section 60): it still doesn't load our asset update (#401).

## 64. `rr3_ios_omp_league.py` v1.0, `omp-league@v3` (= Android `rr3_omp_league.py` v3, issues #961, #1109, 2026-11-26)

OMP league from the server. Race Now plays the league the server puts in
10536 field 32, every screen shows the same current track whatever the
league (v1), invites and matchmaking pick their car list by that league
too (v2), and opening an invite link asks the server for the schedule
first (v3, the default). `--version 1` / `2` write the older revisions:
each revision only adds a site and a cave, so all three port cleanly.
Android doc: `docs/omp-league.md`, `docs/details/omp-league-details.md`.
Not tested on an iPhone.

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| Race Now 0x14ca1d0 `mov w8, #1` before `str w8, [x22, #0x120]`; x24 = GOT 0x1f6dac0 (&schedule) | **0x1007c3284** `mov w8, #1`, `str w8, [x24, #0x120]` | the only `ldr [x8,#0x47a0]` → `ldr x24,[x8,#0x188]` → `cbz` → `mov w8,#1` → `str w8,[x24,#0x120]` in i00 (game shift −0xd20 as in section 57); the same three calls before it (Android 0xcd9380 / 0xcd0c28 / 0xcd8578), and `mov w0, #0x38; bl` operator new after it. x23 = adrp/add **0x103250cf0** at 0x1007c3250 (Android's x24 = GOT 0x1f6dac0) |
| schedule object `[[GOT 0x1f6dac0]]` | **`[0x103250cf0]`** | the debug menu's Force Schedule Sync 0x10030a200 (= Android 0xe4e5b0): adrp/add 0x103250cf0, `ldr x0, [x8]`, `mov w1, #1`, `b` SyncData; also 0x10045af8c |
| `OnlineMultiplayerSchedule::SyncData` 0xf753d4 | **0x10044f3d4** | the only `mov #0x2928` (10536) in i00, with `mov #0xa4d` / `mov #0x1371` (4977) and `csel`, as Android's; the same tests of +0x1c8, +0x1d0, +0x3e1, +0x1cc == 4, +0x100 + +0x26c, 0x3d and 0x4b0 |
| field 32 = schedule +0x1a8 (reply handler 0xf7570c copies 20 bytes at 0xf75764) | the same, **+0x1a8** | the reply handler 0x10044f70c: the same stores (+0x1c8, +0x1cc, +0x1c0), the same parse call (0x10044f8c8 = 0xf758b8, which copies the same 0x44 bytes to +0x70), then `add x8, x19, #0x1a8` and the 20-byte copy. Every schedule offset read here is Android's |
| the current race 0xf74168, `add w9, w9, w21` (flag + league) at **0xf7426c** | 0x10044e468, **`add w9, w21, w22` at 0x10044e560** | the only i00 `mov #0x5556` (÷3) within 12 instructions after a call to the time 0x100745b04 (= 0x14163f4); `mov #0x12c` (300 s), `ldr [x19,#0xd0]`, `ldr [x19,#0xb0]` as Android. iOS keeps the flag in w21 (Android masks it, `and w9, w22, #1`) and the league in w22 |
| 0xf76bf8 (every OMP entry before car select), `ldr w20, [x9, #0x120]` at **0xf76e18** | 0x100450b3c, **`ldr w20, [x8, #0x120]` at 0x100450d1c** | the only `mov w21, #-0x309` in i00 (Android has it twice, both in 0xf76bf8); before it the same mp load (`[[game+0x47a0]+0x188]`) and the same car-list choice (state +0x1cc == 4; league 2 → +0xd0, 1 → +0xb8, else +0xe8). **On iOS x8 = mp** (Android: x9 = mp, x8 = the GOT slot); x8 is reloaded with the schedule at 0x100450d20 |
| the invite handler 0xf790ac, `adrp x8, 0x1f6d000` at **0xf790e8** | 0x100452eb8, **`adrp x8, 0x103287000` at 0x100452ef8** | of i00's three `mov #0x6e49; movk #0x6976` ("Invite"), the third, in the same order as Android's three (0xf7626c, 0xf78810, 0xf79124); the same frame (0x230 below the saves), the same first call `[[0x103287ff0]]->vtable[+0x28]` (Android `[[GOT 0x1f6d5d0]]`) |

**Changed bytes:**

| Address | i00 | v1 | v2 | v3 | Android |
|---|---|---|---|---|---|
| 0x1007c3284 | `28008052` `mov w8, #1` | `af3c8e94` `bl 0x102b52540` | = v1 | = v1 | 0x14ca1d0 |
| 0x10044e560 | `a902160b` `add w9, w21, w22` | `a9060011` `add w9, w21, #1` | = v1 | = v1 | 0xf7426c |
| 0x100450d1c | `142141b9` `ldr w20, [x8, #0x120]` | = i00 | `11069c94` `bl 0x102b52560` | = v2 | 0xf76e18 |
| 0x100452ef8 | `a87101b0` `adrp x8, 0x103287000` | = i00 | = i00 | `a6fd9b94` `bl 0x102b52590` | 0xf790e8 |
| 0x102b52540..0x102b52560 | zeros | `league_from_server` (8 words) | = v1 | = v1 | 0xfed84c |
| 0x102b52560..0x102b52590 | zeros | zeros | `league_for_entry` (12 words) | = v2 | 0x1584674 |
| 0x102b52590..0x102b525b0 | zeros | zeros | zeros | `sync_on_invite` (8 words) | 0x1b4ff48 |

Code: `ios/tools/asm/rr3_ios_omp_league.s`. The caves are the first 112
bytes of the space the coordinator gave the league ports,
0x102b52540..0x102b52a00: the unused tail of `rr3_ios_community.py`'s old
slot (its code ends 0x102b52510), whose `SLOT_END` is now 0x102b52540.
No flag bytes.

**The routines** (the same steps as Android's):
- `league_from_server`: `ldr x8, [x23]` (the schedule; null → 1), w8 =
  `+0x1a8` when 1..3, else 1. x8, x9 only; x9 is dead (operator new at
  0x1007c3290 is the next call).
- `league_for_entry`: one word longer than Android's: x8 is mp here, so it
  loads the schedule itself (`adrp`/`ldr` 0x103250cf0) into x10. w20 =
  `+0x1a8` when 1..3, stored in mp+0x120 too; else w20 = mp+0x120. x10,
  x11 only (written before any read after the call).
- `sync_on_invite`: `SyncData([0x103250cf0], 1)`, then the moved `adrp`.
  At 0x100452ef8 the handler has saved x19..x30, moved its arguments to
  x19..x21, set x26 and stored the stack guard. Up to its next call it
  reads only x8. sp is 16-aligned (0x60 + 0x230). No null check, as the
  debug menu's call.

**Checked** (`ios/tools/tests/rr3_ios_omp_league_test.py`, unicorn, on
i00's own code at each site): Race Now with field 32 = 1, 2, 3, 0, 4, −1
and no schedule object; the current race for both flags, leagues 1-3 and
five times; the car-list entry with field 32 1..3 from an old 0 or 3, and
0, 4, −1, no object; the invite handler (one SyncData call with the
schedule and 1, sp aligned, then x8 and x0 as i00, x19..x29 and sp
unchanged; no call in i00, v1, v2). The tool: each version round trip,
v1 ↔ v2 ↔ v3, `--restore`, the caves match the asm. No byte shared with
any other tool of `rr3_ios_build.TOOLS` (each tool alone on i00, with the
i15 options). On an i15-style file (every tool, `wtt --version 1`,
`debug-menu` settings v8 / trim v15, `vp-listener`, `vip-always`), this
tool and `omp-leaguecard` patch and `--restore` back to the same md5.

**Server:** as Android (`rr3_cc_server.py` v6.35+ sends field 32 to every
member, iPhones included; MemberStatus 10548 reports it). iPhones get one
car group in fields 4-6 (`ios_leagues` / `ios_cars`), so the league
changes the payout and the rooms, not the cars offered.

**Untested:** everything on an iPhone. Assumed as on Android: the reply to
v3's sync lands before the player taps CONFIRM.

## 65. `rr3_ios_omp_leaguecard.py` v1.0, `omp-leaguecard@v6` (= Android `rr3_omp_leaguecard.py` v6, issue #961, 2026-11-26)

EA's 2018 C / B / A league card on the OMP screen, as Android's v6: each
row shows its league's title and three tracks, CURRENTLY RACING, and its
lock with "FINISH X MORE RACES IN C LEAGUE"; the header shows the time
left; a tap on a row plays that league (with `omp-league`); EA's EVENT
SELECT / LEADERBOARD buttons act as today's tabs. Without our layout the
card loads today's again, in the player's league. Android docs:
`docs/omp-league-card.md`, `docs/details/omp-league-card-lib-details.md`.
Not tested on an iPhone.

**Only v6 is ported.** Android's v1-v5 were steps to v6 found in game: v1
crashed without the layout, v2 never got EA's button taps, v4 showed the
`std::string` header in car names, and v5's car names were replaced by
v6's titles and tracks (Tom, 2026-11-24, option A). None reached an
iPhone, so the iOS tool writes v6 only (`check` names it `@v6`, as
Android's `contents()`).

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| card setup 0xa9ae7c: layout name adrp/add 0xa9aeb4/0xa9aeb8, load **0xa9aec4** `bl 0x106966c` (x0 = card+0x270, x2 = x20) | 0x1001bd0d0/0x1001bd0d4, **0x1001bd0dc** `bl 0x100536ff0` (x0 = card+0x250, x2 = card+0x220) | the only code reference to i00's `online_multiplayer/OnlineMultiplayerLandingCardActive.xml` (0x102578eb5); the second load after it, as Android. **The card's layout fields are Android's − 0x20** (root +0x250, second root +0x258) |
| loader 0x106966c; children vector +0x138/+0x140 (0x10696d4) | **0x100536ff0**; **+0x118/+0x120** | the call's target, the same body; its sibling 0x100537058 (= 0x10696d4) reads `ldp x9, x8, [x19, #0x118]` after the load. GuiComponent fields are Android's − 0x20 there (visibility flags +0x1e8, Android +0x208) |
| find by name `root->vtable[+0x30](root, name, 0, 0)`; the name std::string at +0x38 | the same slot; the name at **+0x38** (iOS form) | GuiComponent's vtable (ctor 0x1004fe48c stores 0x102bbf1c8; Android's ctor 0x10ba7ec, GOT 0x1f75468): slot +0x30 = 0x1004ff95c (= 0x10bbe20): `strcmp` with the name at +0x38 (byte +0x4f bit 7 = long), then the children, `vtable[+0x30](child, name, depth+1, 0)` |
| today's fill 0xa9c290: `mov w1, #1` **0xa9c2c0**, `ldr x0, [x0, #0x420]` 0xa9c2c8, `bl 0xf746ec` | 0x1001be380: `ldr x0, [x0, #0x3e8]` 0x1001be3a4, **`mov w1, #1` 0x1001be3ac**, `bl 0x10044e73c` | the only `ldr x0, [x0, #0x3e8]` followed by `mov w1, #1` and a call within 3 words; the call's other caller is Race Now (Android 0x14ca458, iOS 0x1007c34f8). **The card's omp is card+0x3e8** (Android +0x420): the tap handler and the draw read it there too |
| draw 0xa9c7b0, **0xa9cac8** `bl 0xf74d0c` (COUNT) | 0x1001be868, **0x1001beb40** `bl 0x10044ecc8` | COUNT's twin 0x10044ecc8: `cmp w1, #3 / #2 / #1` → `ldr w0, [x0, #0x1b8 / #0x1b4 / #0x1b0]`, else 0, as 0xf74d0c; its only caller. x19 = card there (`ldr x0, [x19, #0x250]` / `#0x3e8` just before); no early exit before it (every branch from 0x1001be868 rejoins) |
| SETTEXT 0x106a368 (label or null, std::string*) | **0x10053779c** | the draw's next call takes the label and the count's string, as Android's 0x106a368 (0xa9cadc); `cbz x0` → `ret` first, then the iOS string copy (`ldrsb [x1,#0x17]`) |
| SHOW 0x106d1fc (`cbz x0`; `and w1, #1`; `b 0x10bd714`) | none: iOS inlines it; **SETVIS 0x100500d1c** (= 0x10bd714) | the only i00 function reading `[x0,#0x1e8]` then `and #0x8000` and `cmp w1, w9, lsr #15` (Android: +0x208); used by today's tap handler (0x1001bd664). It has no null check, so the cave's `show` adds Android's |
| SETSPRITE 0x10cfd8c (GuiImage*, path) | **0x10051ae24** | Android's callers pass path literals; i00's references to the same literals (`common/menu_bar_black.png`, `store/store_image_cash_stack.png`, `customisation/swatch_overlay_default.png`) all call 0x10051ae24. The same entry: a global byte → w2, w3 = 0, then `cbz x1` and `strlen` |
| COUNT 0xf74d0c, NOW 0x14163f4 (`[[GOT 0x1f6d5b8]]`, 1) | **0x10044ecc8**, **0x100745b04** (`[0x103252c58]`, 1) | above; NOW from SyncData and the reply handler (section 64) |
| GETTEXT 0x10aa8c8 | **0x1000662cc** (the port brief's text lookup) | Android callers passing a `GAMETEXT_…` literal: i00's references to the same keys call 0x1000662cc (e.g. `GAMETEXT_SHOW_MORE` 0x100adfbb4, `GAMETEXT_ONLINE_MULTIPLAYER_CAPS` 0x100374738) |
| track strip 0xa9bd0c: TRACK 0x1422da4(`[[GOT 0x1f6d648]]`, id), name key = std::string at track+0x378 | 0x1001bddd8 `bl` **TRACK 0x10074fb7c**(`[0x103252c80]`, id), key at **track+0x398** | the strip's find of id 0x5b28844c (`mov w1, #0x844c; movk #0x5b28`, the same in both) right after the TRACK call; then the id 0x5bd67b94 find, then `GETTEXT(track+0x398)` (Android +0x378) |
| tap handler 0xa9b4dc: low branch **0xa9b574** `b.ne 0xa9b83c`, high branch **0xa9b5c4** `b.ne 0xa9b83c`; tab 0xa9b578, invite 0xa9b5c8, LEADERBOARD 0xa9b650, MAIN_BTN 0xa9b6f8, end 0xa9b83c | 0x1001bd4f0: **0x1001bd588** and **0x1001bd600** `b.ne 0x1001bd910`; 0x1001bd58c, 0x1001bd604, 0x1001bd6a8, 0x1001bd75c, 0x1001bd910 | the only i00 compare tree with Android's ids: 0x5b304ff5 split, 0x5282c80f, 0x5b2c91d8, 0x5b304fec (low); 0x5b304ff6, 0x5b31be2e, 0x5c527279 (high); the same `[x0,#0x34]` id after the same `dynamic_cast`. MAIN_BTN calls the Race Now delegate card+0x2a0 (Android +0x2d0), vtable +0x30. iOS's branches are tail calls in the handler's frame, like Android's |
| race start 0xf7f60c: field 18 (omp+0x128) copied; **0xf7f650** `cbz x8, 0xf7f6a8` (empty → default sponsorship) | 0x100458f48: **0x100458f88** `cbz x8, 0x100458fe8` (short) and **0x100458fe4** `cbnz x8, 0x100458f8c` (long) | of the three reads of `[x0,#0x13f]` (the iOS size byte of +0x128) among the schedule's functions, the one that copies +0x128; then the same two calls (0x100730588, 0x100731480 = 0x13dad9c, 0x13dbb74) with the copy, and the default path at 0x100458fe8 via `[game+0x10090]` (Android +0x10da8). iOS tests the size twice (short / long copy), so two words |
| schedule fields +0x80 (41), +0x84..+0x8b (42, 43), +0x100 (3), +0x128 (18), +0x1a8 (32), +0x1b0..+0x1b8 (34-36), +0x1cc, +0x26c | the same | section 64 (the same parse and the same 0x44-byte copy) |

**libc++ strings:** iOS's `std::string` is short = characters at +0, size
at byte +0x17; long = data +0, size +8, capacity +0x10 with bit 63 set
(Android: flag in byte 0). The code reads field 18, the component's name
and the track's name key the iOS way, and `settext` builds a long iOS
string (data, size, capacity | 1 << 63) on fill's frame for SETTEXT,
which copies it.

**Changed bytes:**

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x1001bd0dc | `c5e70d94` `bl 0x100536ff0` | `3555a694` `bl 0x102b525b0` (`load_card`) | 0xa9aeb4/0xa9aeb8 + 0xa9aec4 |
| 0x1001be3ac | `21008052` `mov w1, #1` | `8f50a694` `bl 0x102b525e8` (`league`) | 0xa9c2c0/0xa9c2c8 |
| 0x1001beb40 | `62400a94` `bl 0x10044ecc8` | `4c8f6494` `bl 0x101ae2870` (`fill`) | 0xa9cac8 |
| 0x1001bd588 | `411c0054` `b.ne 0x1001bd910` | `a9956414` `b 0x101ae2c2c` (`tap_low`) | 0xa9b574 |
| 0x1001bd600 | `81180054` `b.ne 0x1001bd910` | `89956414` `b 0x101ae2c24` (`tap`) | 0xa9b5c4 |
| 0x100458f88 | `080300b4` `cbz x8, 0x100458fe8` | `18000014` `b 0x100458fe8` | 0xf7f650 |
| 0x100458fe4 | `48fdffb5` `cbnz x8, 0x100458f8c` | `1f2003d5` `nop` | (none: Android tests once) |
| 0x101ae2870..0x101ae2e30 | zeros (padding in `__text`) | `fill`, `tap`, helpers, strings (1,472 bytes) | 0xfed86c (1,532 bytes) |
| 0x102b525b0..0x102b528a0 | zeros | `load_card`, `league`, `unlock`, `rowtext`, strings (752 bytes) | 0xfed7c4, 0xfecaa8, 0x11517a4, 0x1151938 |

The layout name is not patched in place: `load_card` passes ours itself
and today's (i00's own string 0x102578eb5) for the fallback, so the setup's
`adrp`/`add` stay i00's. Code: `ios/tools/asm/rr3_ios_omp_leaguecard.s`
(Android's three files in one; `fill` is v6's, `unlock` and `rowtext` the
v4 / v6 routines). No flag bytes.

**Code space** (given by the iOS coordinator): A1 = 0x101ae2870..0x101ae3000,
padding in `__text` after a `ret` and before a constant table (section
"More code-cave space"); 1,472 of its 1,932 usable bytes, its last word
(0x101ae2ffc) left zero. A2 = 0x102b52540..0x102b52a00, the unused tail of
`community`'s slot: `omp-league` 0x102b52540..0x102b525b0, this tool
0x102b525b0..0x102b528a0 (752 bytes), 0x102b528a0..0x102b52a00 free (352
bytes). The tool's slots: A1 up to 0x101ae2ffc, A2 0x102b525b0..0x102b52a00.

**The routines** (Android's steps; differences only):
- `fill` (x0 = omp, x19 = card; frame 0x100; uses x19..x28 saved): root
  = card+0x250; rows n = 1..3 (C, B, A), L = 4 − n: labels 1-4 from
  `rowtext` (title, three tracks), 5-6 hidden, all hidden when not synced;
  the counter digits; the lock (bit n−1 of field 41), the frame through
  `unlock`, the row images; the timer; then COUNT(omp, `league`(omp)).
- `tap` / `tap_low`: on "equal" back to i00's branch (invite / ONLINE
  EVENT tab), else the name checks: `ONLINE_MP_LEAGUE_BTN_n` → when synced
  and not locked, omp+0x1a8 = 4 − n and MAIN_BTN (Race Now plays it with
  `omp-league`); `ONLINE_MP_LEADERBOARD_BTN` / `ONLINE_MP_EVENT_SELECT_BTN`
  → today's tabs; else the handler's end. x8-x15 and x30 only (the
  handler saved x30).
- `load_card`: ours, then today's when the component has no children.
- `league`: field 32 when 1..3, else 1; w1, w9 only (x8 is the car list's
  result pointer at 0x1001be3ac and is kept).
- `unlock`, `rowtext`: Android's v4 / v6 routines with iOS strings.

**Checked** (`ios/tools/tests/rr3_ios_omp_leaguecard_test.py`, unicorn):
`fill` against a fake layout and stubbed game calls (titles from short and
long field 18, fewer parts, 47-character cap; tracks by id with short and
long keys, id 0 and no track; counters clamped to 9999; locks with 7, 1
and 0 races left; images; timer; the returned count; unsynced; today's
layout; sp and x19..x28 kept); i00's tap handler 0x1001bd548.. with the
real ids (rows, locks, unsynced, no omp, wrong names, EA's tabs with
long names, today's six ids unchanged, ids on both sides of the split);
the setup's load with and without our layout; today's car list for
leagues 1-3, 0, 4, −1; the draw block; race start with empty, short and
long field 18 (i00 names a sponsorship, patched never; a long copy is
freed). The tool: round trip, `--restore`, every hook's target, the code
inside A1 / A2, the code matches the asm. No byte shared with any other
tool (section 64's check).

**What iPhones need besides the executable** (not done; CC not changed):
- **Game data, same files as Android's** (`rr3_omp_leaguecard_data.py`):
  `gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui` (the layout;
  the iOS loader is Android's twin, so the same RC4 / XML format is
  assumed, not checked against an iOS `.gui`) and EA's 2018 atlas
  `sprites_0.rgb.pvr.z` with its index as **`sprites.ios.atlas`**. EA's
  2018 iOS index is byte-identical to the Android one
  (`game/gui/omp-2018/v6.2.0-2018/assets_960x640/online_multiplayer/`,
  `texture_formats=".rgb.pvr"`), so iPhones read the same uncompressed
  texture; no `.ptc.pvr` conversion is needed.
- **The GUI size:** an iPhone keeps `gui_assets/2048x1536/` files
  (`ios/analysis/ios-binary.md`, 2026-11-07: 2,758 of 2,762 GUI files),
  and today's OMP atlas exists there. The 2018 atlas is only 960x640 and
  480x320. Served only at 960x640, an iPhone would most likely keep
  today's 2048x1536 atlas: no row art, digits or lock images (missing
  images are skipped, no crash). Open: serve a 2048x1536 copy (texture
  scaled ×2.13, index positions scaled) or check how iOS picks the size.
  Asset updates reach iPhones only with `asset-path` (#401).
- **CC's 10536 fields:** v6.36+ sends the card's data only to Android
  league-card builds (`--omp-card-build`, `--omp-card-tracks-build`, label
  `PRR bNN`, `not ios`): an iPhone gets one group in fields 4-6, no counts
  per league, no locks, an empty field 18 and no track ids. It would need
  an iOS build threshold (labels `PRR iNN`) for fields 4-6 (from
  `ios_leagues`), 34-36, 41 (locks, races left, C's track ids), 42-43 and
  18 (titles), and the card's tap (MemberStatus 10548 flag 0) accepted
  from those builds. Until then the card shows on an iPhone with the
  layout but no titles, tracks, locks or per-league counts, and a tap
  plays field 32's league as Race Now does.

**Untested:** everything on an iPhone; the layout and atlas on iOS.
## 66. `rr3_ios_debug_menu.py` v1.12, `settings@v9`..`@v12`: PRR › Old soundtrack (= Android `rr3_debug_menu.py` settings v8 and v9, issue #957, 2026-11-26)

**PRR › Old soundtrack** switches between RR3's 2013 soundtrack (ON, the
default) and EA's 14.0.1 one, as on Android
([music.md](../../../docs/music.md),
[debug-menu-details.md](../../../docs/details/debug-menu-details.md#the-soundtrack-switch-part-settings-v8-issue-957),
[analysis/music-switch.md](../../../analysis/music-switch.md) §6).

| iOS revision | Base | New soundtrack's race music | = Android |
|---|---|---|---|
| `settings@v9` | v7 | the track's 3 songs (the game's own shuffle) | settings v8 |
| `settings@v10` | v8 (graphics hooks) | the same | settings v8 |
| `settings@v11` (the default) | v7 | EA's 12 race songs, shuffled | settings v9 |
| `settings@v12` | v8 (graphics hooks) | the same | settings v9 |

The old soundtrack is the same in all four: the 13 old race songs,
shuffled; the garage plays the menu song; the loading and intro film songs
are the 2013 ones. The menu and intro logos songs never change. iOS has
no PRR › Log (Android settings v7, the Android-only dex logger), so these
carry everything of Android v8 / v9 but the log. A build with
`rr3_ios_graphics.py` takes v12 (`--settings-version 12`).

### The switch: static entry 216

Proved by the entry table: the menu builder copies entry 216's label from
0x102587f77 into the entry at +0x1440 (216 × 0x18, 0x10031524c), and the
handler table (16-byte members from 0x102b90968; entry 196 = 0x1002bc3e4
and 186 = 0x1002c2120, both known) gives 216 = 0x1002b9090.

| Site | i00 | v9..v12 |
|---|---|---|
| label 0x102587f77 (32 bytes; the builder adds the 33rd, a space, itself: `mov w9, #0x20; strb w9, [x0, #0x20]`) | `System\|Simulate Track Load Fail:` | `PRR\|Old soundtrack:` + 13 spaces |
| handler 0x1002b9090 tail 0x1002b90a4 | `dccb0014` `b 0x1002ec014` (refresh) | `df61a214` `b 0x102b51820` (toggle_saved) |
| refresh 0x1002ed0ac (the entry's case; `csel` at 0x1002ed348 picks "ON" 0x1025735b8 on ne) | `3f010071` `cmp w9, #0` | `3f050071` `cmp w9, #1` (ON at 0) |
| track load 0x1006649f4, 0x100664cc8 (the byte's two game readers: when 1 they clear a pointer, the simulated failure) | `08a17b39` `ldrb w8, [x8, #0xee8]` | `08008052` `mov w8, #0` |

Byte **0x103251ee8** (`__common`): **0 = old, 1 = new**, as Android's
(0 before the settings load, so a start's first songs are already the old
ones). The byte's references in i00 are exactly these four (handler,
refresh, two readers). Entry 216 loses its own use (Simulate Track Load
Fail), as on Android.

**File:** the same 28-byte `Documents/debug_menu_settings.dat`, version 4.
Flags (+0x14) **bit 4** = old soundtrack OFF (= the byte), so no file or
an older one means ON. **Android uses bit 3**; on iOS bits 2 and 3 are
Simon's graphics flags (`rr3_ios_graphics.py`, section 40), whose save code
(0x102b53ddc) ORs them into the same word and keeps the others.

Two words of the settings code (section 31) change; the rest is v7's or
v8's:

| Word | v7 / v8 | v9..v12 |
|---|---|---|
| 0x102b51740 (settings_load's label 9) | `20008052` `mov w0, #1` | `62000014` `b music_load` (0x102b518c8) |
| 0x102b51794 (fill_record) | `08050b2a` `orr w8, w8, w11, lsl #1` | `47000014` `b music_fill` (0x102b518b0) |

`music_fill` does the replaced `orr`, ORs in bit 4 and goes back to
0x102b51798 (the store, or v8's `b` to the graphics save code).
`music_load` sets the byte from bit 4 (0 when the magic isn't `RRDM`) and
returns `w0 = 1` through 0x102b51744. The load hook also runs after every
profile save (section 55); the file is written on every tap, so it holds
the current value.

### The songs

The iOS song sites have Android's shape: `adrp x1; add x1, x1, #lo`, then
the music player's queue call `blr x8` (x8 = vfunc +0x30, x30 saved by the
screen function). The string references (xref of the five
`audio/music/…` strings at 0x102563f75..0x102563fed) are one each.

| Site | i00 | v9..v12 |
|---|---|---|
| garage 0x10007c104 | `21d43d91` `add x1, x1, #0xf75` | `0056ab94` `bl pick_garage` (0x102b51904) |
| loading 0x10007c19c | `21b43e91` `add x1, x1, #0xfad` | `e155ab94` `bl pick_loading` (0x102b51920) |
| intro film 0x10007c260 | `21383f91` `add x1, x1, #0xfce` | `b755ab94` `bl pick_intro` (0x102b5193c) |
| race 0x100077c98 | `e9daff97` `bl 0x10006e83c` | `3067ab14` `b race_music` (0x102b51958) |

**The race-music function** (0x100077b64; = Android 0x10af030's) differs
from Android in two ways:
- the player is the object at **x19+0x148** (Android `[x19]`): queue =
  `[[x19+0x148]]+0x30` with `x0 = x19+0x148`, play `0x1009369d0` with the
  same `x0`;
- the three gains are copied (`memcpy` 0x1022725dc, 12 bytes) from
  0x102343390 and read per song; i00's three are 1.0, so 1.0 is used, as
  Android.

The random routine is 0x10006e83c (the function's two shuffle calls:
0x100077c98 `& 1`, 0x100077cb0 `% 3`). The hook replaces the first.
`race_music`:
- new soundtrack, v9/v10: the replaced call, then back to 0x100077c9c (the
  game's own shuffle of the track's 3 songs);
- otherwise: a table of offsets → 13 (old) or 12 (new, v11/v12) paths on
  its own stack, Fisher–Yates with 0x10006e83c (`j = random % (i + 1)`),
  all queued, gain 1.0; `x25`..`x27` saved and restored; then 0x100077d20
  (the function's play call and its string clean-up).

The 13th old song is the menu song file (`Menu_Music.mp3`, the 2013
Psychemagik remix, #207); the 12th new one is the game's own
`Ryan_Kurt_Connected.mp3` (0x102563fed). The other paths are Android's,
byte for byte.

### Code and space

`ios/tools/asm/rr3_ios_debug_menu_music.s` (`SHUFFLE=0` v9/v10,
`SHUFFLE=1` v11/v12; build line in the file):

| Range | What | Bytes |
|---|---|---|
| 0x102b518b0..0x102b51a08 | code (this part's slot, after the settings code 0x102b51600..0x102b518ac; slot up to 0x102b51c00) | 344 |
| 0x102b4fc80..0x102b4ff64 | `.songs`: the old songs' table, 12 `audio/music/2013/…` paths, `audio/music/2013/IntroCinematic.mp3`, `audio/music/LoadingScreen_EA.mp3` (slot up to 0x102b50000; the word before `__oslogstring` stays zero) | 740 |
| 0x102b50980..0x102b50b60 | `.songs_new` (v11/v12 only): EA's 12 songs' table and 11 paths (slot up to 0x102b50c00) | 480 |

The two path ranges were given by the iOS coordinator (2026-11-26): the
unused tails of `rr3_ios_omp_contact.py`'s slot (now
0x102b4fc00..0x102b4fc80) and of `rr3_ios_prr_secret.py`'s area (code
0x102b50800..0x102b50974, now up to 0x102b50980; 0x102b50974..0x102b50980
stays zero). No flag bytes. No byte shared with another iOS tool (every
iOS test passes).

### Files on the iPhone

The switch needs the files Android serves (analysis/music-switch.md §6.3):
the 12 `audio/music/2013/*.mp3`, `audio/music/2013/IntroCinematic.mp3`,
`audio/music/LoadingScreen_EA.mp3`, and #207's old `Menu_Music.mp3` and
`LoadingScreen.mp3`.
- **Base songs:** the paths in the executable are Android's, and the iOS
  pack coverage found every iOS audio file in Android's packs with the
  same path and md5 (`ios/tables/ios-missing-assets.txt` lists no audio),
  so the menu, garage, loading, intro film and the 12 EA race songs are on
  iPhones as on Android.
- **2013 songs and `LoadingScreen_EA.mp3`:** only from our asset update,
  which reaches iPhones with `rr3_ios_asset_path.py` (section 60, not
  tested on an iPhone). They must be in the update list served to iPhones
  too (deploy). Without them the patched phone asks for files it doesn't
  have; what the game then does is not traced (as on Android).

### Checks (2026-11-26)

`tests/rr3_ios_debug_menu_music_test.py` (unicorn, i00's own words
embedded; with `RR3_IOS_I00` it compares them and every site's original
with the executable):
- the asm builds the embedded bytes (both `SHUFFLE` values);
- the switch on v9..v12 (v10/v12 with the graphics code): no file = old;
  entry 216's handler flips the byte, writes bit 4, calls the refresh; a
  restart keeps it; the other toggles keep the bit; a wrong magic or a
  20-byte file gives old; with graphics, bits 2, 3 and 4 round-trip
  together; v7 code ignores bit 4;
- the three screen songs, both soundtracks, and i00's;
- the race music from 0x100077c84 to 0x100077d28: unpatched, and the new
  soundtrack on v9/v10, give i00's queue for the same random numbers; the
  old soundtrack queues all 13 songs once each in the Fisher–Yates order;
  v11/v12's new soundtrack all 12; then the play call; registers and `sp`
  kept.

`tests/rr3_ios_debug_menu_test.py`: every revision reads back, switching
between them leaves no bytes of another, and `--restore` gives the
original bytes. **Not tested on an iPhone.** Untested: the music player
with 12 or 13 queued songs, the served files on an iPhone, a change
applying at the next song.

## 67. `mods/rr3_ios_gearbox.py` v1.0, `gearbox@v2`: manual gearbox for touch players (= Android `tools/mods/rr3_gearbox.py` v2, issue #955, 2026-11-26)

Based on PhilouFox's mod (Discord, 2026-11-19); re-made by Project
Resurrection. Summary and design:
[gearbox.md](../../../docs/gearbox.md),
[gearbox-details.md](../../../docs/details/gearbox-details.md) (Android v2;
v1 in b61-stable never set manual). Settings › Display › HUD gets a
Transmission switch (Auto / Manual); with Manual and a tilt control method
the player's car has a manual gearbox and invisible zones shift up and
down. The same parts, zones, flag and file format as Android v2;
`patches` entry `gearbox@v2=switch+zones+mode` (Android's).

### Sites

Every iOS twin was found by the same call shapes, strings and constants as
Android's (research of 2026-11-26; each word read from i00).

| Part | Android | iOS site | i00 | patched |
|---|---|---|---|---|
| `switch` | 0xd9de84 | 0x10024f4c4 (Display setup 0x10024f3fc, its `[x19+0x2b0]` switch) | `85050c94` `bl 0x100550ad8` (set-state) | `7f0ea494` `bl gb_setup` 0x102b52ec0 |
| `switch` | 0xd9e298 | 0x10024f7f4 (button handler 0x10024f7b8, after its cast) | `013440b9` `ldr w1, [x0, #0x34]` | `cb0da414` `b gb_handler` 0x102b52f20 |
| `zones` | 0xb1db08 | 0x10009f684 (OnTouchBegin 0x10009f5f4) | `f55a40f9` `ldr x21, [x23, #0xb0]` | `57ceaa94` `bl gb_zones` 0x102b52fe0 |
| `mode` | 0xc29378 | 0x10094b45c (car input update 0x10094b400, the mode test) | `08a142b9` `ldr w8, [x8, #0x2a0]` | `cc1e8894` `bl gb_mode_pre` 0x102b52f8c |
| `mode` | 0xc294b0 | 0x10094b59c (the touch write) | `1fa102b9` `str wzr, [x8, #0x2a0]` | `881e8894` `bl gb_mode` 0x102b52fbc |

Functions and fields (Android → iOS):

| What | Android | iOS | Proof |
|---|---|---|---|
| switch set-state | 0x1084230 | 0x100550ad8 (no `& 1` on the state: 0 or 1 is passed) | the setup's calls per switch |
| find-by-id | vtable +0x28 (screen, id, 0, 0) | the same | the constructor 0x10024ea9c |
| cast to GuiSwitch | `__dynamic_cast` + GOT pair | stub 0x102271004, typeinfos 0x102bbf3b0 → 0x102bc9cf8, hint 0 | the constructor 0x10024eac4 (three switches) |
| switch state | +0x2a1 | **+0x281** | the other switches' handler cases |
| handler: event, back, done | w20, 3; 0xd9e29c; 0xd9e590 | w20, 3; 0x10024f7f8; 0x10024fb14 (undoes the 0x20-byte prologue) | the handler 0x10024f7b8 |
| touch block | x23 = G+0x10560 | **x23 = G+0xf840**; listeners +0/+8, brake +0x18, gas +0x20, hit +0xb0 the same; w25/w24 = touch +0x10/+0x14 | OnTouchBegin's prologue 0x10009f618..0x10009f658 |
| car 0 | [G+0x5508] | **[G+0x47e8]** | race update 0x100098c6c (= 0xb16554) |
| transmission | car+0x450 | **car+0x468** | the input update 0x10094b454 |
| reversing | car+0x80c | **car+0x814** | 0x10094b564, 0x10094b784 |
| gear count, gear, requested, limit | +0x28, +0x2c, +0x54, +0xa4 | the same | 0x10094b4fc, 0x10094b584, 0x10094b6cc |
| GetControlMethod, IsTiltMethod | 0x10b2c04, 0x12f0ee0 | 0x10007b3c8, 0x1006f7ed4 (mask 0x305: 0, 2, 8, 9) | IsTiltMethod's words |
| ChangeGear, over-rev trio | 0x15a7df0; 0x15a6e8c, 0x15a5a18, 0x15a4d64 | 0x10099f3b4; 0x10099e39c, 0x10099d1e8, 0x10099c6ec | the input update 0x10094b6a0..0x10094b7e0 |
| screen object | `*[0x1fb5c10]` (GOT) | `*[0x103255e40]`, W/H +8/+0xc | ApplyControlLayout twin 0x10007b184; touches converted with the same object |
| tweakables | `[[GOT 0x1f6d670]]` | `[0x10324f478]`; 0x267's value +0x12088, value pointer +0x12090 | registration 0x100058ff8 |

**Registers that differ from Android:** at 0x10094b45c `x0` (the car) and
`x1` (dt) are still live (the function moves them at 0x10094b464), and at
0x10094b59c `x0` is live (0x10094b5a4 reads `[x0+0x368]`): `gb_mode_pre`
keeps `x0`, `x1`, `x8`; `gb_mode` keeps `x0`, `x8`. Android had nothing
live there.

### The flag and the file

As Android: tweakable 0x267's value (bit 31 = read, bit 0 = Manual). Its
one game reader, 0x10099cb6c (transmission setup, = 0x15a5260), copies
`*ptr` into the value and logs a gear report when it is >= 1; the copy is
a no-op (the pointer is the value's own address) and the value is
negative, so nothing changes. The tweakables reset 0x10003da10 writes 0:
the next user reads the file again. No flag bytes of our own.

`<Documents>/gearbox.dat` (12 bytes, "RRGB", 1, manual). The Documents
getter 0x1005e0884 has no trailing `/`, so the format is
`"%s/gearbox.dat"`, and `_snprintf` 0x102272eac takes the folder at `[sp]`
(Apple arm64), as `debug-menu` `settings` does; the fopen modes `"wb"` /
`"rb"` are in the code.

### Code and space

`ios/tools/asm/rr3_ios_gearbox.s` (build line in the file):

| Range | What | Bytes |
|---|---|---|
| 0x102b52ec0..0x102b53170 | gb_setup, gb_handler, as_switch, want_mode, gb_mode_pre, gb_mode, gb_zones (slot up to 0x102b53200: the unused tail of `rr3_ios_browser_links.py`'s slot, whose code ends 0x102b52ebc; its `CAVE_END` is now 0x102b52ec0) | 688 |
| 0x102b50480..0x102b50624 | flag_ptr, gb_flag, gb_set, open_file, read_file, write_file, the strings (slot up to 0x102b50800, after `rr3_ios_selector_times.py`'s EXT block, which ends 0x102b50460; **0x102b50460..0x102b50480 stays zero**, noted in both tools) | 420 |

Both ranges were assigned by the iOS coordinator (2026-11-26). Every part
writes the shared code; it stays while any part is on and goes with the
last part's `--restore`. No flag bytes. No byte shared with another iOS
tool.

### The GUI file

The lib parts need EA's `DisplayMenu.gui` with the switch: Android's
`tools/mods/rr3_gearbox.py gui` output (PhilouFox's layout, md5
`71c4ff842a19708d8c0bd2c34e8c5544`). iOS loads `gui/processed/*.gui` the
same way (`DisplayMenu.xml` → `.gui`, the same RC4 key, built in code at
0x100504388, the same 133-byte drop) and the Display screen has the same
widget ids, so that file should load on iOS (static). **Not known:** the
md5 of the iOS IPA's own `DisplayMenu.gui` (the `gui` command refuses
anything but Android's EA file), and that our asset update delivers it to
an iPhone's `Library/Caches/gui/processed/` (with `rr3_ios_asset_path.py`).
Without the file nothing changes on screen: no switch, and the flag stays
as the file says (Auto when there is no file).

### Checks (2026-11-26)

`tests/rr3_ios_gearbox_test.py` (unicorn, i00's own words embedded; with
`RR3_IOS_I00` they and every original are compared with the executable):
- the tool: every part alone and together, the shared code kept until the
  last `--restore`, foreign bytes refused, the slots, the asm build, no
  byte shared with the other tools;
- the mode: the input update 0x10094b454..0x10094b5a4 (touch, no
  bindings) from mode 0, 2 and 7, every method, Manual on and off: i00 ends
  in 0; patched, 2 only with Manual and a tilt method; `x0`, `x1` and the
  callee-saved registers kept;
- the zones: 1,980 touches (methods 0..10, every zone edge, two screen
  sizes) against Android's table, with i00's IsTiltMethod; top gear,
  neutral, over-rev (the trio called as 0x10094b69c..), Auto mode,
  reversing, shift under way, no car / transmission, pedal and other
  widgets, drag race listener, Manual off; i00 leaves `x21` as loaded;
- the file: valid, no file, bad magic, version 0, short and empty file;
  read once; no tweakables = Auto;
- the switch: setup (with and without the widget) and handler (our tap
  writes the file and returns through 0x10024fb14; other widgets and
  events go on at 0x10024f7f8).

A file with every iOS tool (the i15 set: settings v12, trim v15,
`wtt --version 1`, vp-listener, vip-always, asset-path, the ported tools,
no champ-claim) plus gearbox reads as one `patches` line, and every
tool's `--restore` gives i00. **Not tested on an iPhone.** Open, as on
Android (gearbox-details.md §8): reverse in Manual, HUD buttons under a
zone, standing starts, gamepads.

## 68. `rr3_ios_rrtv_link.py` v1.1, `rrtv-link@v2` (= Android `rr3_rrtv_link.py` v2, issue #918, 2026-11-26)

v1 (section 59) opens every non-empty string 2 with
`cc::LaunchExternalBrowser`, `rr3://` links included. On Android that
round trip paused and resumed the game and crashed b61-stable (#918). On
iOS, `openURL:` with the app's own scheme only stores the link until the
next `applicationDidBecomeActive:` (section 59.1), if the scheme is
registered at all. v2 does what Android v2 does and what 59.1 proposed:
an `rr3://` string 2 goes straight to the game's deep-link dispatcher, as
the debug menu's "Main Menu > Enter Deep Link" sends it. Other URLs open
in the phone's browser as in v1. `--version 1` still writes v1. Not
tested on an iPhone.

**The twins** (all already proven; i00 bytes read again for this port):

| Android v2 | iOS | How |
|---|---|---|
| site 0xa649fc, string 2 in x21 | 0x1001b9574, string 2 in **x20** | section 59 (unchanged) |
| parser 0xcd8768 | **0x100144888** | section 35 (`browser-rr3`, the same call) and 59.1 (the deep-link object's own call at 0x1001422cc..) |
| MainMenuManager 0x10ab9c4 | **0x100074d44** (`[[0x103251e60]+0x17f8]`, 0 without a game) | section 35 |
| dispatcher 0x14c7a7c | **0x1007c0e6c** (MULTIPLAYERINVITE = name 13 of its lookup 0x10024da28) | sections 35, 59.1 |
| operator delete 0x1e17b50 | 0x102270f08 | section 35 |
| open URL 0x1cbc61c | 0x10170a87c | section 59 |

**Thread.** VIEW CONTENT reaches the helper from NewsRoomManager
(0x1005d1e64), a UI click the game loop handles. The game's main thread
is UIKit's main thread on iOS: the pause save `SaveManager::Update`
asserts "SaveManager should only be updated from the main thread" and EA
calls it from `applicationWillResignActive:` (section 69). The game's own
deep-link object calls the same parser and dispatcher (59.1). Android v2
runs on the GL (game) thread too.

**Changed bytes:**

| Address | i00 | v2 | v1 | Android v2 |
|---|---|---|---|---|
| 0x1001b9574 | `c0040054` `b.eq 0x1001b960c` | `e362a614` `b 0x102b52100` | the same | 0xa649fc |
| 0x102b52100..0x102b521c4 | zeros | 49 words (196 bytes, `ios/tools/asm/rr3_ios_rrtv_link.s`) | 10 words + zeros | 0x987cd4..0x987d94 |

Both versions start at 0x102b52100, in this tool's slot
0x102b52100..0x102b52200 (60 bytes left). Each version's image covers
the 196 bytes, so v1 and v2 replace each other cleanly. Unlike Android
(v2 in a new cave, v1's cave restored), iOS keeps one slot. No flag
bytes.

The cave (v2):

```
b.eq 1f ; b 0x1001b9578                 (types 0/1: the video path, as i00)
1: size/data of string 2 (byte 23 signed: long [x20+8]/[x20], short byte 23/x20)
   cbz size, done                        (empty: as i00)
   size >= 6 and "rr3:" "//" ?  else ext
   sub sp,#0x40 ; cmd = "" at sp, params = "" at sp+24
   0x100144888(x20, sp, sp+24)          (parse)
   x0 = 0x100074d44() ; cbz x0, skip     (MainMenuManager)
   0x1007c0e6c(x0, sp, sp+24, 0)        (dispatch)
   skip: free cmd / params when long (bit 7 of byte 23) ; add sp,#0x40 ; b done
ext:  mov x0,x20 ; bl 0x10170a87c        (the phone's browser, as v1)
done: b 0x1001b960c                      (return 1, as i00)
```

x20 is callee-saved and the helper saved x30 in its prologue; only
scratch registers change, as with v1's call.

**Checked** (`ios/tools/tests/rr3_ios_rrtv_link_test.py`, unicorn on
i00's words 0x1001b956c..0x1001b9578 and the cave, stubs for the five
calls): 3 types × 11 strings × i00, v1 and v2.
- Videos reach 0x1001b9578 in all.
- Content reaches 0x1001b960c in all. i00 opens nothing; v1 opens every
  non-empty string 2. v2 opens web links (and `rr3:/x`, `rr3:`,
  `http://`), but parses and dispatches `rr3://…` (short and long form):
  the parser gets x0 = string 2 and two empty strings 24 bytes apart;
  the dispatcher gets the manager, the same two strings and w3 = 0.
- No dispatch when the manager getter returns 0; strings the parser made
  long are freed with their data pointers, short ones aren't.
- x19..x29, x30 and sp kept; both versions' code matches the asm (v1
  from its commented block); v1 ↔ v2 ↔ i00 round trips; no byte shared
  with the 42 other tools of `rr3_ios_build.TOOLS`.

**Not tested:** on an iPhone, whether the invite popup opens from the
RRTV popup (the dispatcher is called with w3 = 0, as Android v2 and
`browser-rr3`; the game's own deep-link object passes 1).

## 69. `rr3_ios_cloud_sync.py` v1.0, `cloud-sync=timer+pause` (= Android `rr3_cloud_sync.py` v1, issue #1097, 2026-11-26)

Android v1 has three parts (`docs/details/cloud-sync-details.md`):
`timer` (automatic upload every 4 h), `startcheck` (the cloud list 47
after every start) and `pause` (an upload when the game goes to the
background, skipped within 5 minutes of the last). On iOS, **`timer` and
`pause` are ported; `startcheck` is not needed**: iOS already does it.
Not tested on an iPhone.

**How each twin was found** (i00; symbol names from
`ios/tables/ios-symbols.csv`):

| Android | iOS | How |
|---|---|---|
| `GameSaveManager::Upload` 0x1ce842c (GSM vtable +0x38) | **`cc::GameSaveManager::QueueUpload(bool,bool,bool,bool,std::function<void(bool)>&&)` 0x101702188** | symbol; vtable `ZTVN2cc15GameSaveManagerE` 0x102c61410, +0x10+0x38 = 0x102c61458 holds 0x101702188 |
| timer 0x1ce849c `mov w9, #0xa8c0` | **0x1017021ec** `09189552` | the only `mov w9, #0xa8c0` in QueueUpload; the same compare: Cloudcell vfunc 0x168 (clock) → d0, `ldr w8,[x19,#0x110]`, add, ucvtf, fcmp, `b.pl`, then the force / corrupt tests |
| last upload `[gsm+0x180]` | **`[gsm+0x110]`** | QueueUpload 0x1017021e8 |
| Cloudcell global (GOT 0x1f6d5d0) | **`cc::Cloudcell::Instance` 0x103287ff0** | symbol; QueueUpload 0x1017021d0..0x1017021d8 reads it |
| Cloudcell vfunc 0x50 → `[cc+0x248]` | vfunc 0x50 = 0x1016d2338 `ldr x0,[x0,#0x200]` → **`[cc+0x200]`** | vtable `ZTVN2cc9CloudcellE` 0x102c5e028 (+0x10) |
| Cloudcell vfunc 0x168 (clock) | vfunc 0x168 = 0x1016d2418 (`add x0,x0,#0x480`, tail call) | the same vtable; QueueUpload calls it |
| sync wrapper `[cc+0x210]` vfunc 0x20 | **`[cc+0x1c8]` vfunc 0x20** = `cc::sync::SyncManager::QueueSync` 0x1016fd480 → `[+0x10]` vfunc 0x20 (`ManagerV34::QueueSync` 0x10170b7a0) | `cc::Cloudcell::OnAppResumed` (0x1016d1b64, vtable +0x110) calls `[x19+0x1c8]` vfunc 0x20 at 0x1016d1bd4, as Android's resume; vtable `ZTVN2cc4sync11SyncManagerE` 0x102c60b70 +0x10+0x20 |
| Settings button `Upload(1,1,0,1)` 0xe98708 | 0x10033cc28 | the only `QueueUpload(1, 1, 0, 1)` call (cc vfunc 0x50, then GSM vfunc 0x38) |
| std::function pointer at +0x20 | **+0x18** | the Settings button's callback at sp+0x60 has its pointer at sp+0x78 (0x10033cc04); QueueUpload moves it with 0x1016e07b4, which reads `[x1+0x18]` |
| "SUSPEND SYSTEM" 0x12ad14c, site 0x12ad1e0 after `bl 0x1405348` | **the tail call 0x10092cf64 `b 0x10008f2f4`** ending `applicationWillResignActive:` 0x10092cf30 | the delegate's method list (selector `applicationWillResignActive:` 0x10289ddf4, entry 0x102dcdbf8, imp 0x10092cf30); it calls 0x10008f2f4 with x0 = the game object |
| pause save 0x1405348 | **0x10008f2f4** | the same body: the 0x20 / 0x58 singletons, `add x0,x19,#0x478; bl`, then `[0x103254ab8]` cbz + call (Android 0xe6e4c0), **SaveManager `[0x103251ea0]`: RequestSave 0x100645574, Update(…, 0) 0x10064605c** (Android 0x13a14b8 / 0x13a1e20), `[x19+0xf7f8]`, the OMP state `+0x4cc` 4 / 1 test |
| its other caller 0x109d848 | 0x1006c232c | the same shape (`ldrb [x19,#0x448]`, 0x43, two checks, then the save and `(1,1)`, `(0,0)` calls); not changed, as on Android |
| `startcheck` 0xccef94 `bl 0x12acf1c` (Android TV) | **none needed**: 0x10013ac08..0x10013ac28 | the save loader (only code reference to `m_bPromptToDownloadCloudSave` 0x102571106, at 0x10013abd8): after reading the flag, `ldr w8,[x20,#8]; cbz w8 → sturb w21(=1),[x19,#1]`: every successful load sets the flag, with no TV test |

**Thread.** `SaveManager::Update` checks that it runs on the game's
main thread (0x10064606c..: `pthread_self` against `[sm+0x158]`,
"SaveManager should only be updated from the main thread.",
`SaveManager.cpp:387`). EA calls it from `applicationWillResignActive:`,
so on iOS the game's main thread is UIKit's main thread. The cave runs
there, as Android's runs on the GL thread.

**Changed bytes:**

| Part | Address | i00 | Patched | Android |
|---|---|---|---|---|
| timer | 0x1017021ec | `09189552` `mov w9, #0xa8c0` (43,200) | `09088752` `mov w9, #0x3840` (14,400) | 0x1ce849c |
| pause | 0x10092cf64 | `e488dd17` `b 0x10008f2f4` | `2afe4a14` `b 0x101bec80c` | 0x12ad1e0 |
| pause | 0x101bec80c..0x101bec8bc | zeros | 44 words (176 bytes, `ios/tools/asm/rr3_ios_cloud_sync.s`) | 0x987d94..0x987e38 |

The cave is in the slot the iOS coordinator gave this port,
0x101bec80c..0x101bec940 (unreferenced zero padding before the Keccak
round constants; 132 bytes left). No flag bytes: the flag range given
with it (0x10332f7d0..0x10332f7e0) is not zero in i00 (string bytes), so
it is not used.

The cave (entered with x0 = the game object; the delegate's frame is
already gone, x30 = its caller):

```
sub sp,#0x50 ; stp x29,x30,[sp,#0x30] ; stp x22,x23,[sp,#0x40] ; add x29,sp,#0x30
bl 0x10008f2f4                          (the replaced tail call: the pause save)
x22 = [0x103287ff0] ; cbz              (Cloudcell)
x23 = cc->vfunc 0x50() ; cbz           (GSM)
d0 = cc->vfunc 0x168()                  (now)
if d0 < [x23+0x110] + 300: done         (b.mi; D14)
[sp+0x18] = 0                           (empty std::function at sp)
w0 = x23->vfunc 0x38(1, 1, 0, 1, sp)    (QueueUpload, force)
tbz w0, done
x0 = [x22+0x1c8] ; cbz ; x0->vfunc 0x20()   (QueueSync)
done: restore ; ret                      (to the delegate's caller)
```

**Where iOS differs from Android:**
- **When it runs.** `applicationWillResignActive:` runs not only when
  the app goes to the background but also for the app switcher, Control
  Center, Notification Center, an incoming call or a system alert. EA's
  pause save runs then too, so the upload follows it each time; D14's
  5-minute skip keeps it to one upload per 5 minutes. Android's
  `onPause` is similar but fires less often.
- **Network after the app goes to the background.** iOS suspends an app
  a few seconds after `applicationDidEnterBackground:` unless it asks
  for background time. Whether the 10660 reply and the PUT finish
  before that is not known (Android: the HTTP thread keeps running;
  `analysis/member-link.md` 2.2). Not read from this binary which HTTP
  stack Cloudcell uses on iOS or whether it asks for background time.
- **`startcheck`.** Not needed (above). So `patches` reads
  `cloud-sync=timer+pause`, not Android's `timer+startcheck+pause`; the
  behaviour matches.

**Checked** (`ios/tools/tests/rr3_ios_cloud_sync_test.py`, unicorn on
i00's own words; no game file needed):
- the tool: round trip, each part alone changes only its own bytes,
  foreign bytes refused, the hook reaches the cave, the cave matches the
  asm and fits its slot, no byte shared with the 42 other tools of
  `rr3_ios_build.TOOLS`;
- timer: QueueUpload's check 0x1017021e8..0x101702208 goes ahead at
  14,400 s and not at 14,399 patched (i00: 43,200 / 43,199);
- pause: `applicationWillResignActive:` (i00's 17 words, its two
  Objective-C calls stubbed) with fake Cloudcell, GSM and wrapper: the
  pause save runs once with x0 = the game object, in i00 and patched;
  patched, 299 s or less since the last upload → no upload; 300 s or
  more → `QueueUpload(gsm, 1, 1, 0, 1, f)` with f's pointer (+0x18)
  zero, then QueueSync; upload refused → no sync; no Cloudcell, GSM or
  wrapper → only what needs them is skipped; no delegate object →
  nothing; always back at the caller with sp and x19..x29 kept.

On the real i00: `patch` then `--restore` gives `07616e0d…` back.

**CC (`tools/rr3_cc_server.py` v6.61, not changed here):** iPhone
uploads already work on the server side: 10660, the PUT and 10661 have
no iOS gate (only `--build-policy`), so an iPhone's saves are stored
per member like Android's. **Restores are not offered to iPhones:**
`CloudSave.may_restore` gives the 47 row under `--cloud-save-restore-all`
only when the sync's build label is not iOS (v5.73, Tom 2026-11-09:
"Android only for now"); the tester file (`--cloud-save-restore`) and
the site opt-in still work for an iPhone. That is the "save list: empty
(iOS: not for everyone yet)" line in cc.log. For iPhones to get the
cloud save back like Android, CC would need:
1. the iOS exclusion in `may_restore` dropped (or a flag for it);
2. an iPhone upload checked against `save_check` (the bundle of
   `character.2.dat`, `profile` and `nrc`): not seen yet;
3. a decision on link groups that mix an Android phone and an iPhone
   (#979): whether a save from one loads on the other is not known;
4. iPhones are keyed by identifierForVendor (v5.46): a re-sign with
   another Apple ID gives a new member, so their stored saves stay
   with the old one unless the member is moved.

## 70. `rr3_ios_debug_menu.py` v1.13, `trim@v16` / `@v17`: Reset Events (= Android `rr3_debug_menu.py` trim v13, issue #1139, 2026-11-26)

Android trim v13 (`analysis/event-replay.md`, `docs/event-progress.md`)
adds Career › Super Group › [group] › [series] › **Reset Events** to the
limited menu and makes every Set Progress row reset-only, relabelled
Reset Events. iOS trim v16 = v14 (Add VP) + that; **v17 = v16 + the
graphics check** (as v15 = v14 + it; with `rr3_ios_graphics.py` v1.6).
iOS has Android v10's Add VP (trim v14) but not Android v11/v12's fixed
1,000 VP, so **iOS v16 = Android v10 + v13's Reset Events**. The default
is now v16 (needs `vp-listener`, as v14). Not tested on an iPhone.

**How each twin was found** (i00):

| Android | iOS | How |
|---|---|---|
| Set Progress routine 0xa6e548(menu, %, stream) | **0x1002bfa48** | the three callbacks tail-call it; it starts with 0x100ab8af0(career, stream) (current %) and `cmp w0, w20` (the target), Android's step 1 |
| label `Set Progress` 0x3cbaf4 | **0x102588e2d** (one string, three references) | xrefs 0x1002e1cc0, 0x1002e2134, 0x1002f2e5c; no reference into the middle of the string |
| Super Group row (format 0x46326a, added at 0xe283e8) | format `Career|Super Group: [0]|[1]|[2] (id [3]) [4]|` 0x102588dd4 (at 0x1002e0f0c); label at **0x1002e1cc0** | the format's only reference; in the Streams setup 0x1002e0d88 (menu builder call k = 0, which trim keeps) |
| Early Access row (0xe28844) | format 0x102588e3a (at 0x1002e1eb0); label at **0x1002e2134** | the format's only reference, same function |
| WTT / TTC / LTS row (0xe39460 in 0xe38998) | label at **0x1002f2e5c** | the function that also adds LTS `Clear progression` (0x1025896d8, at 0x1002f3e68), as Android's 0xe38998 |
| callbacks 0xe3ff38 / 0xe40548 / 0xe503a8 | **0x1002f9878 / 0x1002fa328 / 0x10030c558** | slot 6 of the std::function vtables each row stores (0x102b92af8 at 0x1002e1ce0, 0x102b92cf8 at 0x1002e2154, 0x102b95d70 at 0x1002f2e78); the same 9 words: `ldp x8,x9,[x0,#8]; ldr w2,[x9,#0x10]; ldr s0,[x8,#0x514]; ×100.0; fcvtzs w1,s0; mov x0,x8; b 0x1002bfa48` |
| slider `[menu+0x534]` | `[menu+0x514]` | the callbacks |
| `fcvtzs w1, s0` 0xe3ff50 / 0xe40560 / 0xe503c0 | **0x1002f9890 / 0x1002fa340 / 0x10030c570** | +0x18 of each callback |

**The label differs from Android.** Android copies the 12-byte string.
iOS inlines the copy: each row loads the first 8 bytes ("Set Prog") from
0x102588e2d and writes the last 4 ("ress") as an immediate, `mov w9,
#0x6572; movk w9, #0x7373, lsl #16`, then `str w9, [x8, #8]` and the NUL.
So the string alone gives "Reset Evress": the two words change at each
row too ("ents" = `mov w9, #0x6e65; movk w9, #0x7374, lsl #16`).

**Changed bytes (v16 over v14; v17 over v15 the same):**

| Address | i00 | v16 | Android v13 |
|---|---|---|---|
| 0x1002f9890 | `0100381e` `fcvtzs w1, s0` | `01008052` `mov w1, #0` | 0xe3ff50 |
| 0x1002fa340 | `0100381e` | `01008052` | 0xe40560 |
| 0x10030c570 | `0100381e` | `01008052` | 0xe503c0 |
| 0x102588e2d | `Set Progress` | `Reset Events` | 0x3cbaf4 |
| 0x1002e1cd0 | `49ae8c52 696eae72` ("ress") | `a9cc8d52 896eae72` ("ents") | (none) |
| 0x1002e2144 | the same | the same | (none) |
| 0x1002f2e6c | the same | the same | (none) |
| 0x102b514e3..0x102b51528 | zeros | pair `Career|Super Group: ` + `|Reset Events` (and the list end) | PAIRS13 |

The filter (0x102b51400, 96 bytes) and the pair code (0x102b51460, 132
bytes) are v14's, byte for byte; only the pair list after them grows,
so trim's slot now holds 0x102b51400..0x102b51528 (296 bytes; the part
still checks its 405 bytes, all zero in i00 past that). Free in the slot:
0x102b51528..0x102b51600 (216 bytes). Asm:
`ios/tools/asm/rr3_ios_debug_menu_filter_v16.s` (build line there). No
cave outside trim's slot, no flags.

**Effect, as Android v13:** in a trimmed build, Career › Super Group ›
[group] › [series] shows only **Reset Events** (its Unlock, Make
Visible, View, Set Active and Unlock Tier stay hidden); every Set
Progress row (that one, Time Trials › WTT / TTC, LTS) reads Reset Events
and resets the series' events to not raced, whatever the slider says;
Early Access stays hidden. The full menu (no `trim`) keeps EA's label
and slider. The save side (record reset 0x9b9d84 on Android; on iOS
inside 0x1002bfa48) is EA's and was not traced again on iOS.

**Checked** (`ios/tools/tests/rr3_ios_debug_menu_test.py`
`trim_v16_test`, unicorn):
- the filter keeps Reset Events labels (and Add VP, the v14 list) and
  hides near-misses (Set Progress, Unlock, a missing `: `, Early Access,
  extra text);
- i00's three callbacks (embedded, the same words as in i00): slider
  0 / 0.37 / 1 → w1 0 / 37 / 100 in i00, always 0 in v16, menu and
  stream passed as before;
- i00's three label tails: "Set Progress" in i00, "Reset Events" in v16
  (13 bytes, nothing else written);
- v16 ↔ v15/v17 ↔ restore round trips; `graphics` accepts v17 and
  refuses v16; `problems()` reports v16 without `vp-listener`;
- with `RR3_IOS_I00`: every embedded word and every original byte of
  v16/v17 re-read from i00.

## 71. `rr3_ios_prr_tile.py` v1.0, `prr-tile@v1` (= Android `rr3_prr_tile.py` v1, issue #1141, 2026-11-26)

The main menu's NFS No Limits tile opens `https://site.example.org` in
the phone's browser; no 50-gold first-tap reward and no "EARN 50"
ribbon. Android: `analysis/nfs-promo-tile.md`, `docs/prr-tile.md`. In
place, no code cave, no flags. Not tested on an iPhone.

**How each twin was found** (i00):

| Android | iOS | How |
|---|---|---|
| banner type 10 → `NFSCrossPromotion` (0xa14028, new 0x280) | **0x1001fc340..0x1001fc354** (`cmp w25, #0xa`, new 0x258, `bl 0x100b4ae28`) | the ctor's only caller; the same type switch |
| ctor 0xa5f174 | **0x100b4ae28** | loads `early_access_track/nfs_ad.xml` (0x10260240d, its only reference 0x100b4ae70); type 10 at +0x240 |
| layout hook 0xa5f280 (vtable +0x1d0) | **0x100b4af30** | the only reference to `IMG_NFS_AD_TAG` (0x10260242b, at 0x100b4af48); tag → +0x248, tip 161 (`mov w1, #0xa1`, 0x10075b4d4 on game+0x478) → +0x250 |
| `tbz w0, #0, 0xa5f2e8` 0xa5f2d0 | **0x100b4af7c** `cbz w0, 0x100b4af94` | the hook hides the tag (0x100500d1c(tag, 0)) only when the tip is set |
| tap handler 0xa5f2f8 | **0x100b4afa4** | button `0x6914533d` (0x100b4affc), the same reward: `mov w2, #0x32` (50), 0x10075b0d8(game+0x478, …, 2, 3), popup (0x358 bytes), tip 161 set (0x10075b440), the tag hidden |
| reward check 0xa5f370 (`ldrb w8,[x19,#0x270]`; `cbnz`) | **0x100b4b00c** `ldrb w8, [x19, #0x250]`; `tbnz w8, #0, 0x100b4b1ac` | the handler |
| `bl 0x12ba8b4` (Java `RedirectToPlayStore`) 0xa5f530 | **`bl 0x1001e4128`** at 0x100b4b1ac | the only call to 0x1001e4128; it makes an NSURL from CFString 0x102d07bc0 (`https://apps.apple.com/in/app/need-for-speed-no-limits-game/id883393043`, 0x10257b7f6), `canOpenURL:`, then `openURL:options:completionHandler:` |
| exit 0xa5f534 | **0x100b4b1b0** | the epilogue after that call |
| open in the phone's browser 0x1cbc61c | `cc::LaunchExternalBrowser` **0x10170a87c** | the call `rr3_ios_update_link.py` (section 58) and `community` use |

**Changed bytes:**

| Address | i00 | v1 | Android v1 |
|---|---|---|---|
| 0x100b4af7c | `c0000034` `cbz w0, 0x100b4af94` | `1f2003d5` `nop` | 0xa5f2d0 |
| 0x100b4b00c..0x100b4b04c | the reward check and the reward's first 14 words | `prr_tile`, 9 words + the URL (16 words, `ios/tools/asm/rr3_ios_prr_tile.s`) | 0xa5f370..0xa5f3ac |

```
100b4b00c  adr  x9, url                  ; 0x100b4b030
100b4b010  mov  x10, #24
100b4b014  mov  x8, #0x20
100b4b018  orr  x8, x8, #0x8000000000000000   ; Apple libc++ long string: cap | 1<<63
100b4b01c  stp  x9, x10, [sp, #0x70]
100b4b020  str  x8, [sp, #0x80]
100b4b024  add  x0, sp, #0x70
100b4b028  bl   0x10170a87c              ; cc::LaunchExternalBrowser
100b4b02c  b    0x100b4b1b0              ; the exit, past the App Store call
100b4b030  "https://site.example.org", NUL
```

sp+0x70..0x88 are the reward block's own string temporaries (frame
0x110 bytes). No branch from outside lands in 0x100b4b00c..0x100b4b04c
(the handler's targets are 0x100b4b06c, 0x100b4b0fc, 0x100b4b1ac,
0x100b4b1b0); the rest of the reward block (0x100b4b04c..0x100b4b1ac)
is never reached.

**Where iOS differs from Android:** the store call is Objective-C
(`openURL:`), not Java; the reward check is `tbnz` on a byte, not
`cbnz`; the ribbon test is `cbz`. The effect is the same. The tap opens
the site in the phone's browser (Safari or the default browser); the
game goes to the background, as with Update Now (section 58).

**The picture (asset update; `tools/rr3_prr_tile_data.py` v1 is
Android's, not changed).** The tile draws `nfs_ad.png` and
`nfs_ad_tag.png` from the atlas `common/maintainance` (layout
`early_access_track/nfs_ad.gui`; the layout name is in the iOS
executable, the atlas name is only in the layout). What is known for
iPhones, and what is not:
- **Sheet:** `sprites_0.rgb.pvr.z` (uncompressed RGBA8888, PVR v2). iOS
  lists use the same `.rgb.pvr.z` format (`ios/analysis/ios-binary.md`),
  so the data tool's sheets should be usable as they are. Not checked
  against an iOS list or the IPA (neither is in the repo).
- **Index:** iOS reads `sprites.ios.atlas`, not `sprites.android.atlas`.
  EA's tile atlas says `texture_formats=".rgb.pvr"` (no Android-only
  formats), so `rr3_ios_packs.py`'s conversion leaves it unchanged: the
  iOS file is most likely the same bytes under the iOS name; in iOS
  lists `.ios.atlas` entries are compressed (FMASZ1 + zlib 6).
- **Sizes:** iPhones keep 2048x1536 or 960x640 (`ALLOW_RETINA` per
  device plist; the ipa.store iPhone kept 2048x1536), the two sizes the
  data tool builds.
- **What the data tool would need for iPhones:** write
  `sprites.ios.atlas` next to each sheet (the same bytes), and the
  iOS asset update must list both files with their md5s (the iOS
  update path needs `asset-path`, section 60, #401). Whether the IPA
  bundles `common/maintainance` in the app (then a served copy in
  `Library/Caches` must win over the bundle) or the base cache list
  names it, as on Android, is not checked: to read from the IPA's
  `asset_list_base` or an iPhone's `asset_list_base.txtCache.txt`.
- Without the picture, the NFS art stays on the tile and a tap opens
  our site; without the patch, our picture opens the NFS App Store
  page.
- **Done in section 73.1:** `tools/rr3_prr_tile_data.py` v4 writes
  `sprites.ios.atlas` beside each sheet.

**Checked** (`ios/tools/tests/rr3_ios_prr_tile_test.py`, unicorn on
i00's own code, 0x100b4af30..0x100b4b1cc embedded):
- the tool: round trip, only its 68 bytes change, foreign bytes refused,
  the originals are i00's, the stub matches the asm;
- layout hook: i00 hides the ribbon only with tip 161 set; v1 always
  (0x100500d1c(tag, 0));
- tap: i00 runs the reward on the first tap and calls 0x1001e4128 on
  later ones; v1, first tap or not, calls 0x10170a87c with a long
  std::string `{url, 24, 0x20 | 1<<63}` over `https://site.example.org`,
  never the reward or 0x1001e4128, and returns with sp and x19/x29 kept;
  other buttons and event types do nothing, as in i00;
- no byte shared with the 43 other tools of `rr3_ios_build.TOOLS`
  patched i15-style (debug-menu `settings@v12`, `trim@v17`).

On the real i00: every tool i15-style but `champ-claim` (left out of
new builds), plus `prr-tile` (43 tools, 18,374 bytes, none changed by
two tools), then every `--restore`, gives
`07616e0d…` back.

## 72. `rr3_ios_no_gplay.py` v1.2 part `update`: CHECK FOR UPDATES (= Android `rr3_no_gplay.py` v5 `update`, issue #743, 2026-11-26)

The green Google Play Sign in button in Settings comes back as **CHECK
FOR UPDATES**, green with its logo. A tap opens update-link's URL in the
phone's browser (default `https://site.example.org/ios/`, the same
`--url` as `rr3_ios_update_link.py`). Default parts are now
`keep,fblogin,update` (`no-gplay=keep+fblogin+update`); `--parts
keep,fblogin` writes v1.1. **Needs `update-link@v1`** in the same file:
patch refuses without it, and `rr3_ios_build.py` reports a file that has
`update` without it (`problems()`), as Android's tool does. iOS has no
in-game updater, so the tap always opens the browser.

### Which button: Google Play's, not Game Center's

The brief and PR #1135 asked whether iOS Settings has a Game Center
button. **It doesn't.** In i00:

- The Settings setup 0x1008070e4 looks up six social widgets (FindChild,
  screen vtable `+0x28`), the same ids as Android's `SettingsMenu.gui`:
  `+0x2c0` 0x186d8 `BTN_FACEBOOK_LOG_IN`, `+0x2c8` 0x186d4
  `BTN_FACEBOOK_LOG_OUT`, **`+0x2d8` 0x186dc `BTN_GOOGLE_PLUS_LOG_IN`**
  (0x10080727c), `+0x2e0` 0x51d22ef7 `BTN_GOOGLE_PLUS_LOG_OUT`, `+0x2e8`
  0x5d708564 `BTN_APPLE_SIGN_IN`, `+0x2f0` 0x5d70856a `BTN_APPLE_SIGN_OUT`.
  No other button id; no Game Center widget.
- The refresh 0x100807ea4 returns at once (0x100807ebc..0x100807ee8) if
  any of the six is missing, so the iOS GUI file has the green button
  (a PRR Friends button seen on an iPhone would prove it).
- The row layout 0x100807458 has four frames: Facebook 0x529415c6, Youku
  0x569c395b, Google Play 0x529415e5 (visible = 0x1001106dc, always 0),
  Apple 0x5d70855d (0x100144344).
- The click handler 0x100808408 sends 0x186dc and 0x51d22ef7 to one case,
  0x1008086e0, which only exits (0x100808bac): the Google Play code is
  compiled out of iOS.

So "Game Center" in the docs is the network name (`EnumToString` 3), not
a button. Section 43's "the third social row (probably Game Center)" is
the Apple pair.

### Sites

| Site | i00 | Patched | = Android |
|---|---|---|---|
| 0x100807500, row layout | `7724e497` `bl 0x1001106dc` | `20008052` `mov w0,#1` (frame 0x529415e5 shown and counted) | 0x1514e98 |
| 0x100807ffc..0x10080800c, refresh's Google Play block | `bl 0x1001106dc; cbz w0,0x100808050; ldr x8,[x21]; ldr x0,[x8,#0x48]; ldr x8,[x0]` | `ldr x0,[x19,#0x2d8]; bl 0x100500a90` (Show Sign in); `ldr x0,[x19,#0x2e0]; bl 0x100500c50` (Hide Sign out); `b 0x100808050` (on to Apple) | 0x15158c8 |
| 0x10080727c, setup | `606e01f9` `str x0,[x19,#0x2d8]` | `bl 0x102b50630` (set_hook) | 0x1514c00 |
| 0x1008086e0, click case | `88db9052` `mov w8,#0x86dc` | `b 0x102b50658` (tap) | 0x1515fe4 |
| 0x102b50630..0x102b50720 | zeros | 240 bytes, `ios/tools/asm/rr3_ios_no_gplay_update.s` | 0xfed700 |

The refresh block's i00 words are `b821e497 80020034 a80240f9 002540f9
080040f9`; patched `606e41f9 a4e2f397 607241f9 12e3f397 11000014`.
w20 ("logged in") is not touched, so
the banner logic is as before (`fblogin` skips it anyway). The cloud
row's refresh 0x10080b550 reaches the same pair only when 0x1001106dc is
true, so it never hides the button again.

### The cave code (0x102b50630, 240 bytes)

- **set_hook** (0x102b50630, from 0x10080727c): the replaced store, then
  `relabel(screen, 0x186dd, "CHECK FOR UPDATES")`. x19 = the screen;
  0x100807280 reloads x8 itself.
- **tap** (0x102b50658, `b` from 0x1008086e0; a `b.eq` can't reach the
  cave): `w21 == 0x186dc` → `bl 0x102b52000` (update-link: a std::string
  over the URL, then `cc::LaunchExternalBrowser` 0x10170a87c), then `b
  0x100808bac`; `w21 == 0x51d22ef7` → `b 0x100808bac` (as before); any
  other id → `b 0x1008086fc` (the case's next compare, which sets its own
  flags). The exit reloads x30 from the frame, so the `bl` is safe.
- **relabel**: `rr3_ios_prr_login_v3.s`'s code, copied so neither tool
  needs the other (FindChild, `___dynamic_cast` to GuiLabel, assign,
  SetText 0x100522cc0 with the label's format bytes `+0x220..+0x222`,
  delete if the string stayed long).
- The text, English in every language.

Slot 0x102b50630..0x102b50800 (from the iOS coordinator; after
`gearbox`'s 0x102b50480..0x102b50624, with 0x102b50624..0x102b50630 left
zero); 0x102b50720..0x102b50800 stays free. No flag bytes. 272 bytes in
all (4 sites, 32 bytes, + the cave).

### What differs from Android

- The button opens update-link's iOS URL (`/ios/` by default) in the
  browser; there is no updater to catch it (Android: `/update`, which
  the in-game updater v2 catches).
- No `ui` part: iOS's Google Play test is already off, so the row needs
  only the frame (0x100807500), not Android's 0xcd77e0 change.
- The click case is reached with a `b` to the cave, which redoes the two
  compares (Android writes `bl; b` in the case itself).
- The tap calls update-link's routine 0x102b52000 (Android 0xfed480).

### Checks (2026-11-26)

`ios/tools/tests/rr3_ios_no_gplay_test.py` (unicorn on i00's own code):
- layout: i00 asks 0x1001106dc and hides frame 0x529415e5; patched shows
  it with no test;
- refresh: i00 touches no Google Play widget; patched shows Sign in,
  hides Sign out and goes on to 0x100808050;
- setup: patched stores the button, then FindChild(screen, 0x186dd), the
  GuiLabel cast, assign of "CHECK FOR UPDATES" and SetText on the label
  (a wrong label id in the cave fails the test);
- tap: i00 exits on 0x186dc and 0x51d22ef7; patched calls 0x102b52000
  for 0x186dc only, then exits; another id still reaches 0x1008086fc;
- refused without `update-link@v1` (any `--url` accepted); `problems()`
  reports it when update-link is restored under it;
- no byte shared with the 43 other tools of `rr3_ios_build.TOOLS`
  patched i15-style (debug-menu `settings@v12`, `trim@v17`, every port
  incl. `prr-tile` and `gearbox`).

On the real i00: every tool i15-style but `champ-claim`, `no-gplay` after
`update-link`, gives one `patches` line with `no-gplay=keep+fblogin+update`
and no problems; every `--restore` gives `07616e0d…` back.

**Not checked / not tested:** on an iPhone (nothing); whether the IPA
has `social/btn_google_play_login.png` (Android's GUI names it; without
it the button has no picture); whether the label fits (Android's box,
auto-fit as PRR Friends). **Not tested on an iPhone.**
## 73. `rr3_ios_omp_leaguecard.py` v1.1, `omp-leaguecard@v7`: the ROOMS tab (= Android `rr3_omp_leaguecard.py` v7, issue #1109, 2026-11-26)

v6 (section 65) plus a **ROOMS** tab next to ONLINE EVENT and LEADERBOARD
on the OMP screen. A tap opens the PRR site's Rooms page
(`https://site.example.org/rooms`, without login; `--rooms-url` at patch
time, as Android) in the game's own browser; the OMP screen stays on its
tab. The tab bar is our layout `online_multiplayer/PRR_OMPTopBar`
(`tools/rr3_omp_leaguecard_data.py` v10); without it the card loads EA's
tab bar, so the phone shows today's two tabs. `--version 6` writes v6
(v1.0's bytes); `check` knows both. Android:
`docs/details/omp-league-card-lib-details.md` ("v7"). **Not tested on an
iPhone.**

**How each twin was found** (i00, static, then the emulator test below):

| Android | iOS | How |
|---|---|---|
| card constructor 0xa9a560: EA's tab bar `online_multiplayer/OnlineMultiplayerTopBarButton.xml` (0x40d5f1) loaded at **0xa9a5c4** `bl 0x106966c` into x0 = x19 = the card, x2 from a `csel`; then `tbz w0` and the find of `CONTENT_FRAME` 0x5b27367e | 0x1001bc9c0: the same name at **0x102578e6d**, its only code reference `adrp`/`add` 0x1001bca18/0x1001bca1c, then **0x1001bca20** `bl 0x100536ff0` (x0 = x19 = the card, x2 = `csel` at 0x1001bca14 of x20 + 0x220 or 0), then `cbz w0` and the find of 0x5b27367e | the string's only reference; the same id after the load |
| loader 0x106966c; children vector +0x138/+0x140 | 0x100536ff0; **+0x118/+0x120** | section 65; the loader keeps x19-x22 (saved at 0x100536ff0) |
| tap handler 0xa9b4dc, high branch **0xa9b5c4** (v6: `b tap`) after `cmp w8, w9` with the invite id 0x5c527279; invite 0xa9b5c8, exit 0xa9b83c | 0x1001bd4f0, **0x1001bd600** (v6: `b 0x101ae2c24`, `tap`) after `cmp w8, w9` at 0x1001bd5fc; invite 0x1001bd604, exit **0x1001bd910** (stack guard at x29−0x18, epilogue) | section 65; w8 = the id (`[x0, #0x34]`), x0 = the tapped component, x19 = the card |
| `tap_names` 0xfedc44 (v3-v6's name checks) | **0x101ae2c34** (`tap_low` + 8 in v6's code) | v6's own code |
| in-game browser 0x1cbcb14(&url, &title), Android long strings `{cap \| 1, size, data}` | **`cc::LaunchInternalBrowser` 0x10170a980**(&url, &title), iOS long strings `{data, size, cap \| 1 << 63}` | the call `prr-login`'s PRR Website entry makes (section 25: copies both strings); 0x10170a980 saves x19-x24 and x29/x30 |

PRR_ROOMS_BTN's id 1700000030 (0x6553f11e) is above the tree's split
0x5b304ff5, so the handler takes its high branch: not today's LEADERBOARD
(0x5b304ff6), Race Now (0x5b31be2e) or invite id, then 0x1001bd600.

**Changed bytes** (v7 = v6's, section 65, with these):

| Address | i00 | v6 | v7 | Android v7 |
|---|---|---|---|---|
| 0x1001bca20 | `74e90d94` `bl 0x100536ff0` | i00's | `04996494` `bl 0x101ae2e30` (`load_tab`) | 0xa9a5c4 |
| 0x1001bd600 | `81180054` `b.ne 0x1001bd910` | `89956414` `b 0x101ae2c24` (`tap`) | `1b966414` `b 0x101ae2e6c` (`rooms_tap`) | 0xa9b5c4 |
| 0x101ae2e30..0x101ae2f20 | zeros | zeros | `load_tab`, `rooms_tap`, `open_rooms`, the layout name, "ROOMS" (240 bytes) | 0x1151a50..0x1151b30 |
| 0x101ae2f20..0x101ae2fa0 | zeros | zeros | the URL, zero-padded (128 bytes) | 0x1151b30..0x1151bb0 |

Code: `ios/tools/asm/rr3_ios_omp_leaguecard_rooms.s` (Android's
`tools/asm/rr3_omp_leaguecard_rooms.s`, iOS strings and addresses).

**Code space:** the free tail of the tool's own space A1, right after
v6's code (0x101ae2e30); 0x101ae2fa0..0x101ae2ffc stays free (92 bytes)
and 0x101ae2ffc stays zero. A2's free tail 0x102b528a0..0x102b52a00 (352
bytes; `prr-tile` writes in place and took none of it) is not used.

**The routines** (Android's; differences only):
- `load_tab`: our layout into the card; if the card has no children
  (`[x19+0x118] == [x19+0x120]`), EA's (i00's own string 0x102578e6d) with
  the same x0 and x2 (kept on its stack). w0 is the last load's, for the
  `cbz w0` at 0x1001bca24.
- `rooms_tap`: `b.ne` over a `b 0x1001bd604` (a conditional branch can't
  reach i00's invite code from A1); then the id: PRR_ROOMS_BTN →
  `open_rooms`, then 0x1001bd910; else v6's name checks at 0x101ae2c34 with
  x0 unchanged. x9 and x30 only (the handler saved x30).
- `open_rooms`: a 0x40-byte frame (x29/x30 at +0x30); the URL's length is
  counted in the routine (no `strlen` call); two iOS long strings on its
  stack: the URL slot (cap 0x80) at sp, "ROOMS" (cap 0x10) at sp+0x18;
  then 0x10170a980(sp, sp+0x18). The strings are never freed (not on the
  heap), as `prr-login`'s.

**Checked** (`ios/tools/tests/rr3_ios_omp_leaguecard_test.py`, unicorn):
- the tool: v6 ↔ v7 both ways, `--rooms-url` written and read back
  (127 characters, the most), unusable URLs refused (`ftp://`, spaces,
  no scheme, too long, empty, not ASCII), a broken URL slot unrecognised,
  both hooks reach `load_tab` / `rooms_tap`, the code ends inside A1 with
  0x101ae2ffc zero, the asm builds the embedded bytes;
- i00's constructor 0x1001bca0c..0x1001bca28 with v7: our file present →
  one load (ours into the card, x2 as i00's); missing → ours, then EA's
  with the same x0 and x2; w0 at the `cbz` is the last load's; x19, x20
  and sp kept; i00 and v6 load EA's once;
- i00's tap handler 0x1001bd548.. with v7: id 1700000030 → 0x10170a980
  called once with long strings over the URL (the default and a 127-character
  one) and "ROOMS", sp 16-aligned at the call, then 0x1001bd910 with sp,
  x19 and x29 unchanged; i00 and v6 open nothing for that id; the tap is
  by id, not by name; every v6 tap case passes for v6 and v7;
- no byte shared with any other tool (`rr3_ios_build.TOOLS` patched
  i15-style: debug-menu `settings@v12`, `trim@v17`, every port including
  `prr-tile` and `no-gplay`'s `update`; a tool that needs another first is
  patched after it): v7, v6 and v7 again, then `--restore`, leave theirs as they
  were.

On the real i00: every tool i15-style but `champ-claim`, with
`omp-leaguecard@v7` and `no-gplay` v1.2's `update` (section 72; after
`update-link`), 43 tools, 18,866 bytes, none changed by two tools,
then every `--restore`, gives `07616e0d…` back. v7 → `--version 6` gives
the same file as v6 written directly.

**What iPhones need besides the executable** (not done; CC not changed):
- **`gui/processed/online_multiplayer/PRR_OMPTopBar.gui`** (data v10),
  the same file as Android's: the iOS loader is the twin (section 65's
  assumption: the same RC4 / XML `.gui`, not checked against an iOS
  `.gui`). It reaches iPhones only through the asset update, which needs
  a build with `asset-path` (section 60) and CC's `--asset-update-ios`
  set holding the file. The data fragment's "Android only: iPhones get no
  game-data updates" is out of date for such builds.
- **The tab art in iOS form.** The layout uses `tab_but_{up,dwn}_lhs.png`,
  `tab_but_{up,dwn}_rhs.png` and the 2018 middle tab
  `bot_tab_but_dwn_copy.png` / `bot_tab_but_up.png` from the
  `online_multiplayer` atlas. iPhones read **`sprites.ios.atlas`**:
  - EA's 2018 atlas has an iOS index, byte-identical to the Android one
    (`texture_formats=".rgb.pvr"`), at **960x640 and 480x320 only**
    (`game/gui/omp-2018/v6.2.0-2018/`). **There is no 2048x1536 2018
    art.** Data v10 ships the 2018 atlas at 960x640 with an Android index
    only (EA's, with `ver="0"` added to each image); for iPhones that keep
    960x640 the iOS set needs that index as `sprites.ios.atlas` too (the
    same bytes: its `texture_formats` is `".rgb.pvr"`). Not done here
    (`rr3_omp_leaguecard_data.py` is not changed by this port).
  - All six tab images are also in **today's** 14.0.1 OMP atlas (19
    images; seen in Android's 960x640 copy from Tom's phone,
    `game/gui/omp-2018/phone-14.0.1/`). An iPhone that keeps 2048x1536 (the
    ipa.store iPhone did) loads today's 2048x1536 atlas from its own data,
    so the tabs should draw from it if EA's iOS 2048x1536 copy has the same
    names (expected, not checked: no iOS 2048x1536 OMP atlas in the repo).
    The league card's 2018 row art stays missing there either way
    (section 65).
- **Nothing from CC for the tab itself:** the page opens from the lib;
  the Rooms page is the PRR site's, without login.

**Untested:** everything on an iPhone: the three tabs; that the game hands
a tap on the third button to the card's tap handler (as for EA's two;
assumed, as on Android); the browser over the OMP screen and Back
returning to it; the fallback to EA's tab bar without data v10.

### 73.1 The PRR tile's picture for iPhones: `tools/rr3_prr_tile_data.py` v4 (#1141, 2026-11-26)

Section 71's "what the data tool would need for iPhones", done: data v4
writes v3's two sheets (unchanged, same md5s) and, beside each, the iOS
index **`sprites.ios.atlas`**:

| File (under `gui_assets/{size}/common/maintainance/`) | 960x640 md5 | 2048x1536 md5 |
|---|---|---|
| `sprites_0.rgb.pvr.z` (v3's sheet) | `2c6d048f00c821429f98649291c7c371` | `cea12fc78bc53f88247e6da0488c123e` |
| `sprites.android.atlas` (EA's) | `e85ca8af20942af1d1986cb2ff5fb7be` | `5adb9f4a17bc1fea48fb00306e4d168f` |
| `sprites.ios.atlas` (new) | `e85ca8af…` (the same bytes) | `5adb9f4a…` (the same bytes) |

- **Index:** iOS and Android indexes differ only in `texture_formats`
  (Android `".ptc.pvr .atc.dds .dxt.dds .etc.dds"`, iOS `".ptc.pvr"`;
  `ios/analysis/ios-binary.md`, `rr3_ios_packs.py`). EA's tile index says
  `".rgb.pvr"` (one uncompressed sheet), so the conversion leaves it as
  it is. The tool applies `rr3_ios_packs.py`'s rule anyway and refuses an
  index in any other format.
- **Sheet:** `.rgb.pvr.z` (4-byte size, zlib, PVR v2 RGBA8888) is a
  format iOS lists carry (`ios-binary.md`: 18,825 plain `.pvr.z` entries).
- **Sizes:** the two an iPhone keeps (2048x1536; 960x640 on devices
  without `ALLOW_RETINA`); 480x320 is not built, as on Android.
- **Names:** `common/maintainance` (EA's spelling) is the atlas name in
  `early_access_track/nfs_ad.gui`; `nfs_ad.png` / `nfs_ad_tag.png` are its
  image names. Not checked against an iOS list or the IPA (neither is in
  the repo; no `maintainance` path in `ios/tables/`).
- **Served:** CC compresses each file itself (FMASZ1 + zlib) and writes
  the list. The six files go into the `--asset-update-ios` folder; the
  same six can go into the Android set too (an Android phone downloads
  the two 0.6 KB iOS indexes and never reads them). Not done here: a
  server change for the deploy coordinator.
- **Still open** (section 71): whether the IPA bundles
  `common/maintainance` under `res/` (then our copy in `Library/Caches`
  must win over the bundle; the asset update's other GUI files rely on the
  same order) or the base cache list names it, as on Android.

Test: `tools/tests/rr3_prr_tile_data_test.py` (v4 writes both indexes, the
iOS one EA's bytes; v1-v3 write none; `check --version 3` passes on a v4
folder without its iOS indexes; an Android-format index gets iOS's
`texture_formats`). **Not tested on an iPhone.**

## 74. `rr3_ios_cc_local.py` v1.2 part `https` (= Android `rr3_cc_local.py` part `https`, issue #1015, 2026-11-26)

Every Cloudcell request built from host + port uses `https://` unless the
port is 80. Research, callers and the trust question:
[`ios/analysis/ios-https.md`](../../analysis/ios-https.md). Off by default.
**Needs `rr3_ios_cc_trust.py`** (section 75): without it, iOS checks our
certificate against the system's CAs and every sync fails.
Not tested on an iPhone.

| Address (file offset) | Old | New |
|---|---|---|
| 0x1016e2844 (0x16e2844) | `dfee0671` `cmp w22, #0x1bb` | `df420171` `cmp w22, #0x50` |
| 0x1016e2848 (0x16e2848) | `e8179f1a` `cset w8, eq` | `e8079f1a` `cset w8, ne` |
| 0x1016e284c (0x16e284c) | `e913951a` `csel w9, wzr, w21, ne` | `e903951a` `csel w9, wzr, w21, eq` |

- The twin: `cc::HttpRequest::HttpRequest(host, path, method, port, bool,
  bool)` 0x1016e2754 (symbol table), the only `cmp wN, #0x1bb` in Cloudcell
  code. It stores the port at `+0x80`, https at `+0xb0` (read by
  `BuildFormattedUrl` 0x1016e28fc: `"https://"` 0x1027c5a38 or `"http://"`
  0x1026a93d9) and `+0xb5` = https ? `w5` : 0. This is Android 0x1c754a0
  field for field.
- The third instruction: iOS computes `+0xb5` from the flags (`csel`),
  Android from the https value (`and`). With `eq`, `+0xb5` = (port ≠ 80) &
  `w5`, the same as Android's patched value.
- Callers: `CC_Sync.php` 0x10170bb10, 0x10170e134 (62002 → https); `/time`
  0x1016e32c4 (62002 → https); asset packs 0x1016c7fe8 (443, https as
  before); `/assetman/assetManGetUserList.php` 0x1001f8770 (`mov w4,
  #0x50`, http as before).
- URL-string requests (`SetUrl` 0x1016e2bf8: ghosts and cloud saves from
  CC's URLs) keep their URL's scheme. CC v6.62+ gives `https://` URLs to
  TLS requests.
- `check` shows `https patched`; the `patches` entry gets `+https`
  (`cc-local=sync@v2=HOST:PORT+cdn=…+fallback=…+https`). `--restore`
  writes the three original words. On i00, all four parts patched and
  then restored give `07616e0d…` again (2026-11-26).

## 75. `rr3_ios_cc_trust.py` v1.0, `cc-trust`: our CA, and only it, for our CC host (issue #1015, 2026-11-26)

The trust side of https to CC, used with `rr3_ios_cc_local.py` part
`https` (section 74). It is the iOS twin of `tools/rr3_cleartext.py` v2,
which in the APK trusts only our CAs for `servers.example.org`. Research:
[`ios/analysis/ios-https.md`](../../analysis/ios-https.md). Code:
`ios/tools/asm/rr3_ios_cc_trust.s`. Not tested on an iPhone.

**Why it's needed.** Every Cloudcell request uses one NSURLSession whose
delegate `AppleHttpSessionDelegate` (class 0x1031ae4b8) answers
`URLSession:didReceiveChallenge:completionHandler:` (0x10172ec6c). For
hosts ending in `cloudcell.com` or `ea.com` it trusts any certificate
(`credentialForTrust:` without evaluation). Every other host gets
PerformDefaultHandling (1), so the system's CAs decide, and they don't
include ours.

| Address (file offset) | Old | New |
|---|---|---|
| 0x10172ed40 (0x172ed40) | `630a40f9` `ldr x3, [x19, #0x10]` (the start of the "default handling" branch, reached only from 0x10172ecfc) | `b 0x1002e8af4` |
| 0x1002e8af4..0x1002e8c70 (0x2e8af4) | SetupSaleCheats | the code, 380 bytes |
| 0x1002e8c70..0x1002e8cb0 | 〃 | HOST, 64 bytes, NUL padded (`--host`, default `servers.example.org`) |
| 0x1002e8cb0 | 〃 | count of fingerprints (u32, 1..4) |
| 0x1002e8cb4..0x1002e8d34 | 〃 | SHA-256 of each CA (DER), 32 bytes each, unused slots zero (`--ca`) |

**The code.** At the hook: x19 = the completion block, x20 = the
challenge. x21 and x22 were saved by the method's prologue (`stp x22,
x21, [sp, #-0x30]!`), so they are free. The code saves x23..x26.

1. `[[challenge protectionSpace] host]`, `UTF8String`, `strcasecmp` with
   HOST. For any other host (or a nil space, host or string), it runs the
   replaced `ldr x3, [x19, #0x10]` and goes back to 0x10172ed44,
   unchanged.
2. `[space serverTrust]`. It needs at least 2 certificates (CC's
   `server-chain.pem` sends the server's and our CA's). It takes the
   **last** one (`SecTrustGetCertificateAtIndex(count - 1)`) and hashes
   its DER: `SecCertificateCopyData`, the objc `length` / `bytes`, then
   `CC_SHA256`. It then releases the copy.
3. `memcmp` with each fingerprint. No match: cancel. A CA that isn't
   ours never becomes an anchor.
4. Match: `CFArrayCreate(NULL, &cert, 1, &kCFTypeArrayCallBacks)` (GOT
   0x102b55f60), `SecTrustSetAnchorCertificates` and
   `SecTrustSetAnchorCertificatesOnly(true)`: that certificate is the
   only anchor. Then `SecTrustEvaluate` checks the signatures, the host
   name (the session's SSL policy) and the dates. It releases the array.
5. Status 0 and result Proceed (1) or Unspecified (4): go to 0x10172ed00,
   EA's own `credentialForTrust:` + `handler(0 UseCredential, cred)`.
   Anything else: `handler(2 CancelAuthenticationChallenge, nil)` through
   the method's epilogue 0x10172ed30 (`br x3`). The request fails, the
   same as with no server.

Pinning by the CA's hash instead of embedding the certificates keeps the
data to 32 bytes per CA (a P-256 CA from `rr3_ca.py` is 460–466 bytes in
DER). The security is the same: the anchor is the presented certificate
only when its whole DER hashes to one of ours, and the leaf must chain
to it.

**Stubs** (read from i00's binds and selectors): `_CC_SHA256`
0x10226f4f8, `_CFArrayCreate` 0x10226f558, `_CFRelease` 0x10226f84c,
`_SecCertificateCopyData` 0x1022705e4, `_SecTrustEvaluate` 0x1022706ec,
`_SecTrustGetCertificateAtIndex` 0x1022706f8,
`_SecTrustGetCertificateCount` 0x102270704,
`_SecTrustSetAnchorCertificates` 0x102270710,
`_SecTrustSetAnchorCertificatesOnly` 0x10227071c, `_memcmp` 0x1022725ac,
`_strcasecmp` 0x10227311c; objc `UTF8String` 0x10227d160, `bytes`
0x10228f040, `host` 0x1022bb5a0, `length` 0x1022d3ec0, `protectionSpace`
0x1022edca0, `serverTrust` 0x1022ff960. No new load command or import.

**Space.** SetupSaleCheats 0x1002e8af4..0x1002e8e10 (796 bytes; 576 used,
assigned by the iOS coordinator on 2026-11-26) is dead only with
`debug-menu` `nosales` (section 22: its only call 0x1002e0cf0 becomes a
`nop`). `patch` refuses a file without `nosales`, and `problems()` warns
if `nosales` is restored later. `problems()` also warns about cc-local
`https` without `cc-trust`. `--restore` writes back the first 576 bytes
of SetupSaleCheats and the `ldr`.

**`--ca`:** the `tools/rr3_ca.py bundle` file (PEM, main CA first), the
same as `rr3_cleartext.py` v2's. 1..4 certificates, each with
BasicConstraints CA:TRUE. The tool refuses to patch without it. The
`patches` entry: `cc-trust=HOST,FP8,FP8` (the first 8 hex digits of each
SHA-256 fingerprint, as `rr3_ca.py show` prints it).

**Checks (2026-11-26).** On i00 with `nosales`, patching with two test
CAs, then `check`, then `--restore` of both tools gives `07616e0d…`
again. `ios/tools/tests/rr3_ios_cc_trust_test.py`:
- the tool's refusals;
- the asm rebuild;
- an emulator run of the cave with made-up stubs: other hosts as before;
  our CA trusted with result 1 or 4, any letter case; cancelled for
  result 3 or 5, an error status, a CA not ours, a single certificate or
  no server trust;
- no byte shared with the other 44 tools.

## 76. `rr3_ios_lts_filter.py` v1.1, `lts-filter@v2`: every LTS as on Android but 7 (issue #544, 2026-11-26)

**Why.** v1 (section 37, Simon's i09 edit) opens only the 188 LTS folders
whose iOS packs were hosted. It was the fix for the stalled start-up
download: with every LTS open, the game asks for the art of each open
series at start (`analysis/asset-download.md` 14.2: LTS lists from career
data), and 225 of the 1,179 iOS lists had no pack (404). The full iOS pack
set (1,179 packs, one per iOS list, every one checked entry by entry;
waiting for devel's upload) is built from **EA's own iOS lists**: each
pack is named by the md5 of the list in the IPA's `res/`, so the phone
already asks for exactly those names. No new list and no IPA change is
needed for the 171 series v1 left out, except for the 7 below. Research:
[`ios/analysis/ios-lts-art.md`](../../analysis/ios-lts-art.md) (PR #1076:
dry run on devel's packs, 366 of 367 LTS lists complete, every list of
the 171 series among them).

**What v2 does.** It turns the table round: every LTS record goes on, as
on Android (whose `events.dat`, `rr3_wtt_dates.py` v8 `open`, opens every
plain and Seasons LTS; i15 gets that file through the asset update), except
the folders in a 7-name SKIP table. These are the series whose art no iOS
asset list names, so an iPhone can't download it:

| Folder (FNV-1a-64 of the name) | Hash | Lists (box run 1, #544) |
|---|---|---|
| `rookie_ms_mini_series` | `fbbe311b97c77c75` | Android `asset_list_lts_rookie_ms_mini_series_assets`; no iOS list |
| `rookie_rc_mini_series` | `c46773057ec4bf02` | Android own list; no iOS list |
| `season_2` | `a06fb6c51f589fb5` | Android `asset_list_base_gui` only; no iOS list |
| `season_3` | `a06fb5c51f589e02` | 〃 |
| `supercheap_ford2017` | `904f4f3d37f6e6eb` | 〃 |
| `supercheap_holden2017` | `ca24cd2282a28eec` | 〃 |
| `limited_time_series` | `bfbffef4319e5095` | in no list on either side (Season 1, 2016) |

One series each (`ios/tables/ios-lts-no-art.csv`), so i15 opens 164 of
the 171 series v1 left out, plus v1's 188, plus every type-2 record
(WTT and TTC) as before.

| Address | i00 | v1 | v2 |
|---|---|---|---|
| 0x1002e8794 | `080040b9` `ldr w8, [x0]` | `dbaaa114` `b 0x102b53300` | the same |
| 0x102b53300..0x102b533a8 | zeros | code, 168 bytes (`asm/rr3_ios_lts_filter_v1.s`) | code, 168 bytes (`asm/rr3_ios_lts_filter.s`) |
| 0x102b533a8..0x102b533b8 | zeros | FNV-1a-64 basis and prime | the same |
| 0x102b533b8.. | zeros | 188 KEEP hashes, to 0x102b53998 | 7 SKIP hashes, to 0x102b533f0; zeros to 0x102b53998 |

v2's code is v1's with 4 words changed:

| Address | v1 | v2 |
|---|---|---|
| 0x102b53308 | `c0040054` `b.eq keep` (type 2) | `e0040054` `b.eq keep` (keep is now the last word) |
| 0x102b53388 | `2a811791` `add x10, x9, #0x5e0` (188 entries) | `2ae10091` `add x10, x9, #0x38` (7) |
| 0x102b533a0 | `fe545e17` `b 0x1002e8798` (keep) | `ed545e17` `b 0x1002e8754` (skip) |
| 0x102b533a4 | `ec545e17` `b 0x1002e8754` (skip) | `fd545e17` `b 0x1002e8798` (keep) |

So the branches that went to "skip" in v1 (an empty folder, nothing after
the last `/` or `\`, the end of the table) now land on "keep", and a
table match falls into "skip". An empty folder goes on in v2 (v1 skipped
it): Android has no filter, so it opens those records too.

**Versions.** `--version 1` writes v1 (Simon's bytes; i09 rebuilt with it
is byte-identical). Every version's image covers v1's 1,688 bytes, so v1
and v2 can be written over each other. `check` and `patches` read v1 as
`lts-filter` (as in i09..i14) and v2 as `lts-filter@v2`. The slot stays
0x102b53300..0x102b539a0 (`rr3_ios_graphics.py` from 0x102b539a0); v2
uses 240 bytes of it.

**Why not no filter at all (`--restore`).** It would also open the 7. For
5 of them Android has no LTS list either, and it works, so a missing list
is probably harmless (the same code on both). But on Android their art
comes from `asset_list_base_gui`; on iOS no list names it, so they would
open with art only if the IPA bundles it (not checked: the IPA isn't in
the repo). Skipping them costs 7 old series and keeps the start-up
download to what the packs cover. If a check of the IPA (`unzip -l` on
the box, ios-lts-art.md section 6) shows their art in `res/`, a v3 with a
shorter table (or `--restore`) opens them.

**Needs, outside the lib:**
- **devel's upload of the 1,179 packs** to the R2 bucket. Without it, v2
  brings back the stall: an iPhone asks for the 225 lists that were
  never hosted. i15 must not go out with v2 before the upload is live.
- Android's `events.dat` on the iPhone: i15's asset update (CC
  `--asset-update-ios-build 15`, `asset-path`). Without it the LTS keep
  EA's dates (`wtt@v2` moves WTT only) and v2 changes nothing visible.
- No IPA change, no change to the asset set (`docs/ios-asset-set.md`).

**Known gaps:**
- the 7 series above stay off on iOS;
- 2 packs of the set are bad at 480x320 only; no iPhone that runs 14.0.1
  keeps 480x320 (`ios/analysis/ios-binary.md`), so it isn't expected to
  matter;
- the start-up download on a fresh i15 grows with every series opened
  (about 1.4 MB per series of the 171 at the iPhone's GUI size, ~214 MB
  for all of them, ios-lts-art.md); over 100 MB the game asks before
  downloading (`analysis/asset-download.md` 14.2).

**Test:** `tests/rr3_ios_lts_filter_test.py` runs both caves in unicorn on
game-like records (short and long strings, `/` and `\`, upper case,
empty): v2 skips only the 7 and keeps v1's 188 and a sample of the 171;
v1 as before. Both `.s` files assemble to the tool's bytes. Round trips
for both versions and over each other; an i15-shaped overlap run (every
other tool patched, nothing skipped) where v1, v2 and `--restore` change
no byte outside the hook word and the 1,688-byte cave. On the real i09:
`check` reads `lts-filter`, v2 over it reads `lts-filter@v2`, and every
tool's `--restore` gives `07616e0d…` from both.

**Not tested on an iPhone:** whether the 164 series show with their art
after the upload, the size of the start-up download, and that the 7 stay
off.

## 77. URL options and `rr3_ios_repoint.py` v1.0 (issue #1366, 2026-12-02)

`rr3_ios_prr_tile.py --url`, `rr3_ios_community.py --site-url` and
`rr3_ios_prr_login.py --url-base` (new), `rr3_ios_update_link.py --url`
and `rr3_ios_omp_leaguecard.py --rooms-url` (Android's URL checks), and the
one-step `rr3_ios_repoint.py`. Every byte, the limits (27, 47, 65, 207,
127) and the slot tails they use (community 0x102b52510..0x102b52540,
login 0x102b50f04..0x102b51000; zero with the default URL):
`docs/details/repoint-details.md` section 8. The default output of every
tool is unchanged (pinned sha256 in the tests). Not tested on an iPhone.

## 78. `prr-login@v5` and `omp-leaguecard@v8`: the ROOMS tab logged in (= Android `rr3_prr_login.py` v5 and `rr3_omp_leaguecard.py` v8, issues #1109 and #1584, 2026-12-09)

In v7 (section 73), the ROOMS tab opens the fixed
`https://site.example.org/rooms`. That page is a 404 on the live site
(Tom, iPhone, 2026-12-09). The Rooms card is at `/dashboard/#rooms`.

As on Android b64, v8 opens the login URL with `&next=rooms` added. CC
then sends the player on to the Rooms card, logged in. Two tools change:

- **`rr3_ios_prr_login.py` v1.3, `prr-login@v5`**: adds `login_rooms`.
- **`rr3_ios_omp_leaguecard.py` v1.2, `omp-leaguecard@v8`**: calls
  `login_rooms` and falls back to v7's public page.

`omp-leaguecard` v8 needs `prr-login@v5`; its `patch` refuses a file
without it. `--login-version 4` and `--version 7` write the older
versions, and `check` knows every version.

Android: `docs/details/prr-login-details.md` and
`docs/details/omp-league-card-lib-details.md` ("v8").

**Not tested on an iPhone.**

### prr-login v5

**The change in `login`:** v4's `login` (0x102b50c00, section 25)
changes by one word. At +0x128 (**0x102b50d28**), `adr x2, url_fmt`
(`42040050` `adr x2, 0x102b50db2`) becomes `91000094` `bl pick_fmt`. The
rest of v4's 516 bytes, v3's `set_hook`, the debug entry and the Settings
button are unchanged.

**The marker:** `pick_fmt` picks the rooms format when x21 holds the
marker `0x4d525250` ("PRRM", as Android's MAGIC_ROOMS). Only
`login_rooms` sets it, and it puts the caller's x21 back. This works
because `login` saves only x19, x20, x29 and x30, and every function it
calls keeps x21.

**The slot's tail** (0x102b50f04..0x102b51000, 252 bytes). Until v4 it
held only `--url-base`'s format. Under v5 it holds
`ios/tools/asm/rr3_ios_prr_login_v5.s`:

| Address | Size | v5 |
|---|---|---|
| 0x102b50f04 | 80 | `--url-base`'s url_fmt (zero with the default base, whose format stays in `login`'s code) |
| 0x102b50f54 | 24 | `login_rooms`: `stp x21, x30, [sp, #-16]!`; x21 = "PRRM"; `bl login`; `ldp`; `ret` |
| 0x102b50f6c | 28 | `pick_fmt`: `adr x2, url_fmt` (0x102b50db2, or 0x102b50f04 with `--url-base`); `adr x10, url_fmt_rooms`; `cmp w21, "PRRM"`; `csel x2, x10, x2, eq`; `ret` |
| 0x102b50f88 | 120 | url_fmt_rooms: `https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s&next=rooms` (BASE + the path + `&next=rooms`), zero-padded |

**`--url-base` limit:** under v5 the base takes at most **54**
characters, not 65. `login` opens a URL of at most 127 characters
(snprintf into 128 bytes), and the rooms URL is 11 characters longer:
`54 + 17 + 10 (member) + 3 + 32 (code) + 11 = 127`. v1, v3 and v4 keep
65.

`patches` reads `prr-login@v5` (another base: `prr-login@v5 url=BASE`).

### omp-leaguecard v8

v7 with `rooms_tap`'s `bl open_rooms` changed to `bl open_rooms_login`.
The code is `ios/tools/asm/rr3_ios_omp_leaguecard_rooms_login.s`,
64 bytes at 0x101ae2fa0, right after v7's URL slot. It sits in the free
end of space A1, which runs up to 0x101ae2ffc; that word stays zero.
`open_rooms_login`:

1. Calls `login_rooms` (0x102b50f54).
2. Gets the browser: core `[0x103287ff0]` (cc::Cloudcell's instance, as
   `cc::LaunchInternalBrowser` 0x10170a9a0..0x10170a9a8 reaches it),
   then vfunc +0x30, which is `cc::WebBrowserManager`
   (0x10170a9d0..0x10170a9dc).
3. If `+0xa9` (open) is set, it returns: the login opened.
4. Otherwise (no core, no browser, or `+0xa9` = 0 because there is no
   member id yet or no `prr_secret.dat`), it tail-calls v7's
   `open_rooms` (0x101ae2e8c), which opens the public URL slot
   (`--rooms-url`).

**How the open flag was found** (i00, static). Android uses `+0x101`;
on iOS it is **`+0xa9`**:

- `cc::WebBrowserManager::InitialiseBrowser` 0x101708820 sets it at
  0x101708a20 (`strb w8, [x19, #0xa9]` with w8 = 1). It does so before it
  asks the UI to show the view, unless the flag is already set
  (0x101708a14 `tbnz`).
- `cc::WebBrowserManager::Close` 0x101708434 clears it at 0x101708468,
  after checking that it is 1.

**Why the flag is set before `login_rooms` returns:**
`LaunchInternalBrowser` opens through vtable +0x20 (0x1017096ac). The
calls +0x20 → +0x28 (0x101709968) → +0x30 (0x101709afc) → +0x38
(0x101709bc8) run on the calling thread, and +0x38 calls
`InitialiseBrowser` directly (0x101709c0c). This is the same chain as
Android's 0x1cbcb14 → 0x1cba7a8 → 0x1cbabf8. The WebBrowserManager
vtable is 0x102c619c8.

**Changed bytes** (v8 = v7's, section 73, with these):

| Address | v7 | v8 | Android v8 |
|---|---|---|---|
| 0x101ae2e84 | `02000094` `bl 0x101ae2e8c` (`open_rooms`) | `47000094` `bl 0x101ae2fa0` (`open_rooms_login`) | 0x1151aa4 |
| 0x101ae2fa0..0x101ae2fe0 | zeros | `open_rooms_login` (64 bytes) | 0x1151bb0 |

`patches` reads `omp-leaguecard@v8`.

### Not ported: Android v9 (the native room list)

v9 shows the rooms in a panel built from the layout
`online_multiplayer/PRR_OMPRooms`, which is in game data **v12**. iPhones
get the iOS asset set (`tools/rr3_ios_asset_set.py`,
`docs/ios-asset-set.md`), which carries `rr3_omp_leaguecard_data.py`
**v10** (`PRR_OMPLeagueCard.gui`, `PRR_OMPTopBar.gui`). That set has no
`PRR_OMPRooms`, and without it v9 behaves exactly as v8.

v9 can be ported once the iOS set carries data v12. It would need new
sites (the card's allocation, setup, both tabs, the draw) and a cave of
about 3 KB.

### Checks (2026-12-09)

`ios/tools/tests/rr3_ios_prr_login_test.py` (v5):

- v4's code differs only in the `bl pick_fmt` word.
- The tail is what the asm builds, and the default bytes are pinned.
- Unicorn runs of the URL block:
  - x21 ≠ marker opens `BASE/prr/login?...`, as v4;
  - the marker opens the same URL with `&next=rooms`, 127 characters with
    a 54-character base.
- A 55-character base is refused under v5 and accepted by v4.
- `login_rooms` calls `login` with x21 = "PRRM" and restores x21 and sp.

`ios/tools/tests/rr3_ios_omp_leaguecard_test.py` (v8):

- v8 is refused without `prr-login@v5`; v6 ↔ v7 ↔ v8 and restore work.
- The asm builds the embedded bytes.
- The tap handler, run in unicorn on i00's own code:
  - `login_rooms` is called once;
  - with +0xa9 set, nothing else opens;
  - otherwise, or with no browser or no core, v7's page opens;
  - then the handler's exit, with sp, x19 and x29 kept.
- Every other tap works as in v6 and v7.
- No byte is shared with the other 44 iOS tools (patched i15-style, with
  `prr-login@v5`).

**First check on an iPhone:** with a secret and a member id, tap ROOMS.
The site's Rooms card should open logged in, in the game's browser.

## 79. `rr3_ios_debug_menu.py` v1.14, `trim@v18` / `@v19`: Car › ALL ONE CAR and Car › RANDOM OPPONENT CARS (= Android `rr3_debug_menu.py` trim v14, issues #1473 and #1591, 2026-12-09)

Android trim v14 adds two Car entries to the limited menu, for the AI
lap-time bench (`docs/ai-bench.md`):

- **ALL ONE CAR**: every AI car takes the player's car.
- **RANDOM OPPONENT CARS**: each AI car gets a random car.

iOS trim v18 is v16 (section 70) plus these two entries. It was the
default in v1.14; since v1.15 the default is v20, which also makes both
entries readable (section 80). v19 is v17 (v16 + `rr3_ios_graphics.py`'s check) plus the two
entries. `--trim-version 16` / `17` write the older revisions, and
`check` knows every revision.

**Not tested on an iPhone.**

**The entries on iOS.** i00's menu builds both entries with Android's
labels: `Car|ALL ONE CAR` at 0x102586f30 and `Car|RANDOM OPPONENT CARS: `
at 0x102586f40 (the value follows the colon; until 2026-12-09 this
section said 0x102586f34 / 0x102586f44, the addresses of the text after
`Car|`). The builder copies them to x20+0x570 = 58 × 0x18 (0x1003135d4)
and x20+0x588 = 59 × 0x18 (0x100313600), Android's entries 58 and 59. The trim filter keeps an
entry when its label starts with a listed prefix. Android's two new
prefixes therefore match on iOS as they are.

**The list.** Both prefixes, `Car|ALL ONE CAR` and
`Car|RANDOM OPPONENT CARS`, go right after `Car|Load all LODs` in the
prefix list at 0x102b4f400. The list is then Android's v14 list byte for
byte (the test compares it with `tools/asm/rr3_debug_menu_filter.s`).

| Address | v16 / v17 | v18 / v19 |
|---|---|---|
| 0x102b4f400..0x102b4f707 | Android v9's list (775 bytes) | the first 775 bytes of the new list |
| 0x102b4f707..0x102b4f730 | zeros (i00: zeros) | the list's last 41 bytes |

The list ends at 0x102b4f730. Nothing else uses 0x102b4f707..0x102b4f800;
clear-time's cave starts at 0x102b4f800. The filter code, its
`adr x10, 0x102b4f400` and the pair list (Add VP, Reset Events) are
unchanged. The tool keeps the list as two sites (775 + 41 bytes), so every
revision has one original per address.

**Needs:** as v16, `mods/rr3_ios_vp_listener.py` (Add VP;
`TRIM_ADD_VP` lists 18 and 19). `rr3_ios_graphics.py` accepts v19
(`TRIM_GRAPHICS`).

**Not ported: Android trim v15.** On Android:

- EA's debug buttons size their text to fit, so the short "ALL ONE CAR"
  came out huge.
- EA's menu refresh has no value case for these two entries, so neither
  shows ON/OFF.

v15 fixes both with new code in the refresh (Android 0xe330ec →
`tools/asm/rr3_debug_menu_values.s`: "One Car: ON/OFF", "Random Opp:
ON/OFF"). iOS most likely shows the same: its label also ends in a bare
": ". Ported in v1.15 as trim v20 / v21 (section 80).

**Checks (2026-12-09)**, in `ios/tools/tests/rr3_ios_debug_menu_test.py`:

- The new list equals Android's v14 list.
- v16's filter code was run in unicorn with each list. With v18's list it
  keeps `Car|ALL ONE CAR` and `Car|RANDOM OPPONENT CARS: ` (with or
  without a value), still keeps the other Car entries and Add VP, and
  hides `Car|Own All Cars` and shorter look-alikes. With v16's list it
  hides the two new entries.
- v16 ↔ v18 ↔ v19 switching works: the 41-byte tail is written only by
  v18/v19.
- `graphics@v2` applies over v19 and is refused over v18.
- Restore gives the original bytes back.
- On the i06-alpha executable (debug-menu restored first): v16 → v18 →
  restore round trip.

**First check on an iPhone:** in the limited debug menu, Car shows ALL
ONE CAR and RANDOM OPPONENT CARS, after Load all LODs. Toggle ALL ONE CAR,
then start a Race Selector race: every AI car should be the player's car.

## 80. `rr3_ios_debug_menu.py` v1.15, `trim@v20` / `@v21`: the bench entries readable (= Android `rr3_debug_menu.py` trim v15, issues #1473 and #1591, 2026-12-09)

trim v18 (section 79) shows Car › ALL ONE CAR and Car › RANDOM OPPONENT
CARS as EA builds them. On Android, the first comes out huge and the
second ends in a bare ": " with no value, and iOS builds the same.
Android v15 fixes both, and iOS v20 / v21 port that fix:

- **v20** = v18 + the fix; the default.
- **v21** = v19 (with `rr3_ios_graphics.py`'s check) + the fix.

The buttons now read **One Car: ON/OFF** and **Random Opp: ON/OFF**.
`--trim-version 18` / `19` write the older revisions, and `check` knows
every revision.

**Not tested on an iPhone.**

**Why the labels are wrong.** EA's menu refresh, 0x1002ec014 (= Android
0xe32728, section 41's table), loops over the buttons and sets each
button's text: the label's last part, plus a value for the entries it
knows. Entries 58 and 59 have no value case. Every debug button sizes its
text to fit its box, so the short "ALL ONE CAR" is drawn huge.

**How each twin was found** (i00, static):

| Android | iOS | How |
|---|---|---|
| refresh 0xe32728; loop index w22, button x28 | 0x1002ec014; index **w25** (`ldr w25, [sp, #0x7c]`), button **x22** | section 41; the loop at 0x1002ec0c8 loads the button from `[x19+0x430]` |
| 0xe330ec `cmp w22, #0x2b`: the path for entries ≤ 185 that the switches don't handle, then `#0x55`, `#0x56` | **0x1002ec9a8** `cmp w25, #0x2b` (`3faf0071`), then `#0x55`, `#0x56`; reached only from 0x1002ec924 (`cmp w25, #0xb9; b.le`) | the same three compares in the same order |
| 0xe32f20: set text from x1 (C string), `w2 = -1`, `x0 = x28`, then free the label string if long | **0x1002ec840**: `mov x0, x22; mov w2, #-1; bl 0x1007b33dc`, then `[sp+0x77]` (the label string at sp+0x60) freed when long | 0x1002ec894 joins it the same way with a C string (`adrp x1; b 0x1002ec840`); case 0x2b (0x1002ecd8c) reads sp+0x60 on this path, so the string is live there |
| handlers of entries 58 / 59 flip game+0x16ea1 / +0x16ea2 | handler table 0x102b90968 (16 bytes per entry): 58 = **0x1002b9f24** (game+**0x16181**), 59 = **0x1002b9f48** (game+**0x16182**); game = `[0x103250e48]`; both `eor #1` the byte, then `b 0x1002ec014` | the table read at 16 × entry |

**The code** (`ios/tools/asm/rr3_ios_debug_menu_values.s`, 136 bytes at
**0x102b51a10**). It lives in this tool's settings slot, after the
soundtrack code (0x102b518b0..0x102b51a08); the slot runs to 0x102b51c00
and its tail is zero in i00.

- Entry 58: x1 = "One Car: ON" or "One Car: OFF", from game+0x16181.
- Entry 59: x1 = "Random Opp: ON" or "Random Opp: OFF", from
  game+0x16182.
- In both cases it then branches to 0x1002ec840.
- Any other entry runs the replaced `cmp w25, #0x2b` and goes on at
  0x1002ec9ac.
- x8..x11 are scratch on both paths.

| Address | v18 / v19 | v20 / v21 | Android v15 |
|---|---|---|---|
| 0x1002ec9a8 | `3faf0071` `cmp w25, #0x2b` | `1a94a114` `b 0x102b51a10` | 0xe330ec |
| 0x102b51a10..0x102b51a98 | zeros | the code and its 4 strings | 0xfeeb0c..0xfeeb98 |

**The tests' pinned sha256.** The hook site plants i00's word at
0x1002ec9a8 in the synthetic file that `ios_test_util.default_sha256`
builds from every tool's original bytes. Five tests' pins
(`community`, `omp-leaguecard`, `prr-login`, `prr-tile`, `update-link`)
were therefore updated. With that word zeroed, each tool's old pin comes
back exactly, so no tool's own bytes changed.

**Checks (2026-12-09)**, in `ios/tools/tests/rr3_ios_debug_menu_test.py`:

- The asm builds the embedded bytes.
- The patched word and the code were run in unicorn:
  - entry 58 gives "One Car: ON/OFF" from +0x16181 only;
  - entry 59 gives "Random Opp: ON/OFF" from +0x16182 only;
  - both reach 0x1002ec840;
  - entries 0x2b, 0x2a, 0x55, 57, 60 and 0 reach 0x1002ec9ac with the
    flags of `cmp w25, #0x2b`.
- v18 ↔ v20 ↔ v16 switching works, `graphics@v2` applies over v21, and
  restore gives the original bytes back.
- On the i06-alpha executable (debug-menu restored first): v20 → v18 → v20
  → restore round trip.

**First check on an iPhone:** in the limited debug menu, Car shows "One
Car: OFF" and "Random Opp: OFF" at normal size. A tap turns each to ON.
