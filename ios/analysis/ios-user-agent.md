# iOS: the User-Agent of Cloudcell requests

> Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
> endorsed or supported by Electronic Arts.

Issue #741 (links #299, #606, #682). Static research, 2026-11-13. No patch,
no build.

**Binary:** i09 executable (md5 `28bd72f3…`, `ios/tables/builds.csv`).
The worker function below is byte-identical in i06, and no iOS tool
patches it, so i00 should be the same (not checked: i00 isn't in `game/`).
Helpers: `ios/tools/research/` plus a selector/stub/bind scan (objc stubs →
selrefs, `bl` callers, dyld bind names for classrefs).

## Why it matters

Android sends `RealRacing3/14.0.1 [PRR bNN-channel] Dalvik/…` on every
Cloudcell request (`analysis/asset-download.md`, "The build tag in every
asset request"). An iPhone sends the CFNetwork default,
`RealRacing3/14.0.1 CFNetwork/… Darwin/…`. CC's `user_agent_tag()` needs
exactly one `[PRR [bi]NN-channel]` in the header. Without it, rule t7
(CC v5.97, #606) holds every Time Trial result (10451). The allowlist only
works for iOS because CC falls back to subsync 68's label.

## 1. One function sends every Cloudcell request

`cc::AppleHttpRequestWorker` (typeinfo `N2cc22AppleHttpRequestWorkerE`,
vtable 0x102c646a8) is the iOS twin of Android's
`AndroidHttpRequestWorker`. Its constructor **0x10172ed54** is reached only
from `cc::HttpRequestManager` (0x101731e0c, `bl` 0x10172f548 → `b
0x10172ed54`; log "CC: HttpRequestManager - Failed to post HTTP request").
The constructor:

1. Makes one shared `NSURLSession` the first time (global 0x1032883a8):
   `+[NSURLSessionConfiguration defaultSessionConfiguration]`,
   `setTimeoutIntervalForRequest:`, `setRequestCachePolicy:1`, delegate
   `AppleHttpSessionDelegate` (only a TLS challenge handler, 0x10172ec6c),
   `sessionWithConfiguration:delegate:delegateQueue:` at 0x10172edfc. It
   sets **no `HTTPAdditionalHeaders`**.
2. Per request, `+[NSMutableURLRequest requestWithURL:]` (0x10172ee28)
   → x20, `setHTTPMethod:`, `Content-Type`
   (`application/x-www-form-urlencoded` or empty) for POST/PUT, and
   `setHTTPBody:`.
3. A loop (0x10172ef98..0x10172efd0) copies the cc request's own header
   list (`[req+0xa0]` list, count `[req+0xa8]`; node key `+0x10`, value
   `+0x28`) with `setValue:forHTTPHeaderField:`. `Accept-Encoding` from
   `cc::AssetManager` arrives this way.
4. `dataTaskWithRequest:completionHandler:` and `resume` (0x10172f014).

Nothing sets `User-Agent`, so CFNetwork adds its default.

**What goes through it.** The cc request constructor 0x1016e2754 (directly,
or through 0x1016e2a88) is called by:

| Caller | Request |
|---|---|
| 0x10170ba60, 0x10170decc | the two `CC_Sync.php` builders (`rr3_ios_cc_local.py` sync): every subsync, 10451 included |
| 0x1016e3234 (from `cc::ServerTimeManager`) | `/time` |
| 0x1016c7464 `cc::AssetManager` | asset packs ("CC: DOWNLOADING ASSET", `assetManDownloadPackHash.php`) |
| 0x1001f8660 | `/assetman/assetManGetUserList.php` |

So one patch in the worker covers CC, `/time` and asset downloads, like
Android's `HttpThread.GetHttpConnection`.

**Not through it (keep the system UA, not ours):** ad and analytics SDKs
(GAD, MTG, IA/Fyber, FB, AWS, Firebase/GDT/RCN, Tapjoy, IronSource), Glu
consent (`GCS…`, `sharedSession` downloads), EA Nimble tracking
(`NimbleHttpRequest`, `NimbleCppHttpClient`). All 22 users of the
`User-Agent` cfstring (0x102d13e60) are in those SDKs; none are in `cc::`.
MP is not HTTP: its message-25 hello already carries the version label
(`docs/multiplayer.md`).

## 2. Options

| Option | Site | Cost | Risk |
|---|---|---|---|
| **A. Per request (proposed)** | 0x10172efd4 `08230091` `add x8,x24,#8` → `bl CAVE` | 4 bytes + ~48 bytes code + the UA string (≈200 bytes) | low |
| B. Session headers | before 0x10172edfc: `setHTTPAdditionalHeaders:` with `@{@"User-Agent": UA}` | one more call (an NSDictionary) | `User-Agent` in additional headers works but is less explicit; only runs once per session |
| C. cc header list | request constructor 0x1016e2754: insert a `std::string` pair | C++ allocations in a cave | high, nothing gained |
| D. UA built at run time from the tag at 0x1005f3b60 | as A | `snprintf` is variadic (Darwin arm64 passes varargs on the stack) or two NSString calls | more code; only saves writing the tag twice |

**A in detail.** 0x10172efd4 is the first instruction after the header
loop, reached from both exits (0x10172ef9c `cbz`, 0x10172efa8 `cbz`). The
request is in x20 and x24 holds the cc request; both are callee-saved. Cave:

```
stp  x29, x30, [sp, #-16]!
mov  x29, sp
adrp x0, 0x103140000 ; ldr x0, [x0, #0x280]   // NSString (classref 0x103140280)
adr  x2, UA                                   // C string in the cave
bl   0x1023309c0                              // objc_msgSend stringWithUTF8String:
mov  x2, x0
mov  x0, x20                                  // the NSMutableURLRequest
adrp x3, 0x102d13000 ; add x3, x3, #0xe60     // @"User-Agent"
bl   0x102321240                              // objc_msgSend setValue:forHTTPHeaderField:
ldp  x29, x30, [sp], #16
add  x8, x24, #8                              // the replaced instruction
ret
UA:  "RealRacing3/14.0.1 [PRR iNN-channel]\0"
```

Names checked from dyld bind info: 0x103140280 `_OBJC_CLASS_$_NSString`,
0x1031411a8 `NSMutableURLRequest`, 0x103140300
`NSURLSessionConfiguration`, 0x103140308 `NSURLSession`. The cfstring
0x102d13e60 is `User-Agent`. The returned string is autoreleased, like
`requestWithURL:`'s result in the same function. Because the call comes
after the loop, it also wins over a `User-Agent` in the cc list (none is
known).

## 3. The tag and the tool

- The tag already lives at 0x1005f3b60: `rr3_ios_build_tag.py` writes the
  bare tag (`PRR i09-alpha`, NUL-padded to 128 bytes) after its stub. The
  brackets come from the `snprintf("[%s]")` callers at run time. CC needs
  the brackets, so A writes its own UA string. The tool reads the tag from
  the build-tag site of the input file (`REQUIRES` build-tag), so `--tag`
  stays the only source, and `check` flags a mismatch.
- Fits the `ios/tools` layout: new `rr3_ios_user_agent.py` v1.0, part `ua`,
  `contents()` → `user-agent`, test in `ios/tools/tests/`. The cave is from
  the free list in `ios/tools/README.md` (0x102b51c9c..0x102b52200 or
  0x102b4ef08..0x102b50000; the coordinator picks). iOS sites aren't in
  `tables/lib-patch-sites.csv`.
- No CFNetwork/Darwin tail: the whole header is replaced. CC only reads the
  bracketed tag.

## 4. Untested

- That NSURLSession sends the request's `User-Agent` in place of its
  default. Apple reserves only `Authorization`, `Connection`, `Host`,
  `Proxy-*` and `WWW-Authenticate`. On a test: CC's log shows the
  iPhone's label as `(ua)`, not `(68)`, and t7 stops holding its bests.
