# https for the iPhone's server traffic (research, 2026-11-26)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The iOS twin of [analysis/cc-https.md](../../analysis/cc-https.md) (#1015):
Android b62 talks to CC over https on `servers.example.org:62002`, with
our own CA pinned in the APK. Tom (2026-11-26): iOS i15 should work the
same way.

Sources: i00 (md5 `07616e0d…`, rebuilt from
`game/ios/RealRacing3-i09-alpha.gz` with every tool's `--restore`),
disassembled with `ios/tools/research/rr3dis.py`; the bind tables
(`llvm-objdump --macho --bind --lazy-bind`); the Objective-C class data;
`ios/tables/ios-symbols.csv`; `tools/rr3_cc_server.py` v6.64. **Nothing
tested on an iPhone.**

## Short answer

- **Scheme: clean, 3 instructions.** iOS builds every Cloudcell URL in
  `cc::HttpRequest`'s constructor, the same as Android, and picks https
  only for port 443. `rr3_ios_cc_local.py` v1.2 part `https` makes every
  port except 80 use https (written, with test).
- **Trust: a small patch, written.** iOS requests use NSURLSession.
  EA's session delegate trusts **any** certificate for hosts ending in
  `cloudcell.com` or `ea.com`. Every other host, ours included, gets the
  system's checks, and the system doesn't know our CA. So `https` alone
  makes every sync fail. `rr3_ios_cc_trust.py` v1.0 fixes that: for our
  host, only our CAs (pinned by SHA-256) are trusted. That is the same
  pinning as Android's network config. 576 bytes in SetupSaleCheats
  (needs `debug-menu` `nosales`; assigned by the coordinator).
- **ATS: nothing to change.** The 14.0.1 IPA has
  `NSAllowsArbitraryLoads = true`, so plain http keeps working for old
  builds and for the one port-80 request. Our server certificate (P-256,
  SHA-256, SAN, serverAuth, 397 days) meets Apple's TLS rules anyway.
- **The box needs nothing more** than Android's b62 setup: the same
  certificate on the same port. CC v6.62+ already answers `https://`
  ghost and save URLs to TLS requests.

## 1. The scheme

### The constructor 0x1016e2754 (= Android 0x1c754a0)

`cc::HttpRequest::HttpRequest(host, path, method, int port, bool, bool)`
(symbol at 0x1016e2754, its C1 alias 0x1016e2a88 is just a `b`).
It stores the port at `+0x80` and calls `BuildFormattedUrl` 0x1016e28fc:

```
1016e282c  str  w22, [x19, #0x80]      ; port
1016e2844  cmp  w22, #0x1bb            ; port == 443 ?      dfee0671
1016e2848  cset w8, eq                 ; https              e8179f1a
1016e284c  csel w9, wzr, w21, ne       ; +0xb5 = 443 ? w5:0 e913951a
1016e2850  strb w9, [x19, #0xb5]
1016e2854  strb w20, [x19, #0xb6]
1016e2858  str  w8, [x19, #0xb0]       ; "https"
1016e2860  bl   0x1016e28fc            ; BuildFormattedUrl
```

`BuildFormattedUrl` reads `+0xb0`: `"https://"` (0x1027c5a38) or
`"http://"` (0x1026a93d9) + host (`+0x38`) + `:` + port (`+0x80`) + `/`
+ path (`+0x50`). This is the same layout as Android.

### Callers (5, all checked)

| Caller | What | Port | With `https` |
|---|---|---|---|
| 0x10170bb10, 0x10170e134 | `CC_Sync.php` builders (Android 0x1d006e8, 0x1d03608) | `--port` (62002) | **https** |
| 0x1016e32c4 (`b`) | `FromDefaults`, `GET /time` (Android tail call 0x1c76344) | `--port` (sync v2) | **https** |
| 0x1016c7fe8 | `cc::AssetManager::Update`, asset packs, `GET` (Android 0x1cd7c70) | domain port 443 | https, as today |
| 0x1001f8770 | `POST /assetman/assetManGetUserList.php` (Android 0xd4422c) | `mov w4, #0x50` | http, as today |

Android's sixth caller (a `GET` from a parsed address, 0x1ca63a4) has no
twin here. iOS builds URL-string requests with the other constructor
0x1016e2a8c → `cc::HttpRequest::SetUrl` 0x1016e2bf8. `SetUrl` reads the
scheme from the URL (`http://` → port 80, https 0; `https://` → 443,
https 1, `+0xb5` = 1) and then a `:port` from the URL. So those
requests (most likely ghosts and cloud saves, from CC's URLs) **follow
the URL's own scheme**. CC v6.62+ (`url_base`, `tools/rr3_cc_server.py`)
answers `https://` to a request that came over TLS. A sync over https
therefore gets https ghost and save URLs, and the trust patch below
covers them, because all of these requests share one session. On
Android the same requests get https from the port alone.

### The patch (`rr3_ios_cc_local.py` v1.2 part `https`)

| Address (file offset) | i00 | New |
|---|---|---|
| 0x1016e2844 (0x16e2844) | `dfee0671` `cmp w22, #0x1bb` | `df420171` `cmp w22, #0x50` |
| 0x1016e2848 (0x16e2848) | `e8179f1a` `cset w8, eq` | `e8079f1a` `cset w8, ne` |
| 0x1016e284c (0x16e284c) | `e913951a` `csel w9, wzr, w21, ne` | `e903951a` `csel w9, wzr, w21, eq` |

Android changes 2 instructions. iOS needs a third, because it computes
`+0xb5` from the flags, not from the https value. With the third,
`+0xb5` = https & `w5`, the same as Android (and the same as EA's own
443 requests). Off by default, like Android's part. For i15:
`--parts sync,cdn,fallback,https --host servers.example.org --port 62002`,
**only together with the trust patch**.

## 2. Trust

### What the game does today

One shared `NSURLSession` for every Cloudcell request
(`cc::AppleHttpRequestWorker` ctor 0x10172ed54:
`defaultSessionConfiguration`, then
`sessionWithConfiguration:delegate:delegateQueue:` at 0x10172edfc, with a
nil queue). The delegate is an **`AppleHttpSessionDelegate`** (class
0x1031ae4b8, classref 0x103145280). It has 3 methods: `init`, `dealloc`
and `URLSession:didReceiveChallenge:completionHandler:` **0x10172ec6c**:

```
if CloudcellConfig+0x14a:                     ; "CC: Ignoring SSL errors!"
    handler(0 UseCredential, [NSURLCredential credentialForTrust: space.serverTrust])
elif [space.host hasSuffix:@"cloudcell.com"] or [space.host hasSuffix:@"ea.com"]:
    handler(0 UseCredential, credentialForTrust: serverTrust)   ; not evaluated
else:                                          ; 0x10172ed40
    handler(1 PerformDefaultHandling, nil)     ; the system's trust
```

- `CloudcellConfig+0x14a` is 0 in `CloudcellConfig::CloudcellConfig()`
  (0x1017263f0). The game's start-up code also writes 0 to it
  (0x100557b24, a config on the stack). The flag is off.
- `servers.example.org` takes the last branch. iOS checks the
  certificate against the system's CAs, our CA isn't one of them, and
  the TLS handshake fails: no sync, no `/time`, no ghosts.
- `cdn-assets-01.example.org` (CDN, fallback) uses the same delegate and
  the same last branch. Its certificate is Cloudflare's public one, so
  the system accepts it. Nothing changes for it.
- The game never checks `authenticationMethod`. Every challenge is
  answered with the server trust.

### The options

| | What | Verdict |
|---|---|---|
| **(a) trust patch** | for our host only: our two CAs as the only anchors, then the system's evaluation (hostname, dates, chain) | **Recommended.** Same pinning as Android (`rr3_cleartext.py` v2: only our CAs for `servers.example.org`). Needs a cave. |
| (a′) add our host to EA's suffix list (point a CFString at `example.org`) | no code | **No.** It trusts *any* certificate for our host, so anyone on the same Wi-Fi can read or change the traffic. That defeats #1015. |
| (b) players install a profile with our CA | no patch | Bad UX: Settings › Profile, then Settings › General › About › Certificate Trust Settings. Easy to get wrong. It also trusts our CA for every app and website on the phone, which is worse than pinning. |
| (c) Let's Encrypt for `servers.example.org` | no iOS trust patch | Conflicts with Android b62: its network config trusts **only** our CAs for that host, so a public certificate would break Android. One host, one port, one certificate. Tom chose our own CA (2026-11-25, `docs/cc-https.md`). |

### (a) The trust patch (`rr3_ios_cc_trust.py` v1.0)

Written as below, except for the anchors: instead of embedding both CA
certificates (460 + 466 bytes in DER; no free area holds them), it pins
them **by SHA-256**. The last certificate the server sends (CC's
`server-chain.pem`: server, CA) must hash to one of our fingerprints, and
only then does it become the only anchor. The security is the same, and
the patch is 576 bytes instead of about 1.25 KB. The hook is the first
instruction of the "default" branch, 0x10172ed40 (`ldr x3, [x19,
#0x10]` → `b 0x1002e8af4`): a `cbz` at 0x10172ecfc can't reach the cave.
Every byte: `ios/docs/details/ios-patch-details.md` section 75.

The first design, for the record:

A hook at **0x10172ecfc** `cbz w0, 0x10172ed40` (the "no EA suffix"
branch) becomes `cbz w0, CAVE`. At that point x19 is the completion
block and x20 the challenge. x21 and x22 were saved by the method's
prologue, so they are free to use. The cave:

1. `host = [[challenge protectionSpace] host]`, then `UTF8String`;
   `strcasecmp(host, "servers.example.org")`. On no match, go to
   0x10172ed40 (the system's handling, as today).
2. `trust = [space serverTrust]`. If it is nil, cancel.
3. Anchors: for each CA (DER, stored in the cave)
   `SecCertificateCreateWithData(NULL, CFDataCreate(NULL, der, len))`;
   `CFArrayCreate(NULL, certs, n, &kCFTypeArrayCallBacks)`.
4. `SecTrustSetAnchorCertificates(trust, anchors)`;
   `SecTrustSetAnchorCertificatesOnly(trust, true)`.
5. `SecTrustEvaluate(trust, &result)`. Status 0 and result 1 (Proceed) or
   4 (Unspecified) count as OK; release the CF objects.
6. OK: go to 0x10172ed00 (EA's own `credentialForTrust:` + handler(0, …)).
   Not OK: `handler(2 CancelAuthenticationChallenge, nil)` through the
   method's epilogue (0x10172ed30, `br x3`).

Every import is already in i00, so no new load commands are needed:

| What | Stub / GOT |
|---|---|
| `_CFDataCreate` | 0x10226f60c |
| `_CFArrayCreate` | 0x10226f558 |
| `_CFRelease` | 0x10226f84c |
| `_SecCertificateCreateWithData` | 0x1022705fc |
| `_SecTrustSetAnchorCertificates` | 0x102270710 |
| `_SecTrustSetAnchorCertificatesOnly` | 0x10227071c |
| `_SecTrustEvaluate` | 0x1022706ec |
| `_strcasecmp` | 0x10227311c |
| `_kCFTypeArrayCallBacks` | GOT 0x102b55f60 |
| `protectionSpace` / `host` / `serverTrust` / `UTF8String` | objc stubs 0x1022edca0 / 0x1022bb5a0 / 0x1022ff960 / 0x10227d160 |
| `NSURLCredential` | classref 0x1031428b0 (EA's code at 0x10172ed00 uses it) |

- **The system still checks** the hostname (the session's trust carries
  the SSL policy for the host), the dates and the chain. Only the anchors
  change. A certificate from a public CA is refused for our host, as on
  Android.
- `SecTrustEvaluate` is deprecated since iOS 13 but still works.
  `SecTrustEvaluateWithError` isn't imported, and importing it would need a
  new bind. It runs on NSURLSession's delegate queue, not the main thread
  (nil queue).
- **Size of that design:** about 1.25 KB (the two DER certificates are
  926 bytes). The cave survey (2026-11-26) found no free area that size,
  hence the hash pinning above.
- The tool reads the CAs from the `rr3_ca.py bundle` file (`--ca`, as
  `rr3_cleartext.py` v2). It needs the real CAs before a build, as
  Android does.

### App Transport Security

- `Info.plist` (14.0.1 IPA): `NSAppTransportSecurity` =
  `{NSAllowsArbitraryLoads: true}` (Tom, 2026-11-03,
  `ios/docs/details/ios-patch-details.md` section 7). Plain http keeps
  working, both before https is switched on and for the port-80 request.
  No Info.plist change is needed.
- If ATS were on, it would still accept our server (TLS 1.2+, ECDHE,
  SHA-256, P-256, SAN). Python's default server context meets that.
  Apple's rules for all TLS certificates (SAN, serverAuth EKU, at most
  825 days) are met by `rr3_ca.py server` (397 days).

## 3. Everything else that talks to our servers

| Traffic | Today (i14) | With `https` + trust patch |
|---|---|---|
| `CC_Sync.php`, `/time` (CC 62002) | http | **https**, pinned |
| Ghosts, cloud saves (CC's URLs, `SetUrl`) | http (CC answers `http://`) | **https** (CC answers `https://` to TLS requests, v6.62+), pinned |
| Asset packs, fallback (`cdn-assets-01.example.org`, Cloudflare, 443) | https, public certificate | unchanged |
| `/assetman/assetManGetUserList.php` (port 80) | http | http, as on Android |
| Multiplayer (MP, UDP 62000) | UDP, not encrypted | unchanged (not https; the same on Android) |
| Links opened in Safari (`update-link` `https://site.example.org/ios/`, `prr-tile`, `prr-login` `https://rr3-upload.example.org/prr/login`, `community`, `browser-rr3`) | https, outside the game | unchanged |
| RRTV `url`s (CC `--news`) | whatever the server sends | unchanged |
| attest, updater | no iOS twin (no dex; `ios/analysis/ios-attestation.md`) | n/a |

## 4. What the box needs

Nothing beyond Android's b62 setup: CC with `--tls-cert` / `--tls-key`
on 62002 (v6.62+), using the same `cc-tls/server-chain.pem`. iPhones and
Android phones check the same certificate against the same CAs.

## Decided

- Tom (2026-11-26): i15 works the same as Android, nothing left out.
- iOS coordinator (2026-11-26): the trust patch is its own tool
  (`rr3_ios_cc_trust.py`, like Android's `rr3_cleartext.py`), pinned by
  CA hash, in SetupSaleCheats 0x1002e8af4..0x1002e8e10 (needs
  `nosales`).

## Cave survey (2026-11-26)

No new zero area of 0x600 bytes or more in the r-x `__TEXT` segment.
The scan checked zero runs ≥ 0x130 for `adr`, `adrp` page, `adrp` +
`add`/`ldr` and 8-byte data pointers. The runs of about 600 bytes in
`__const` (0x1023f0a20..0x102407d4b) sit inside const tables, the 813
bytes at 0x102acb9f0 are in `__unwind_info`, and 0x10244d950 (1,776) is
referenced. Unassigned gaps left: 0x102341ec4 (316), 0x102b4f30d (243),
0x102b4f707 (249), 0x102b53170 (144), 0x102b532c0 (64).

## Open questions

- None for the patch.

## Untested / unknown

- Everything on an iPhone: the handshake with CC's TLS, what the game
  does when the trust patch cancels (expected: a failed sync, retried, as
  with no server), and whether the ghost and save GETs are the
  `SetUrl` requests (CC's `tls` log marker answers this).
- What `+0xb5` does (13 `ldrb/strb #0xb5` sites in the binary, none
  followed). After the patch it has the same value as on EA's own https
  requests.
