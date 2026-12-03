# PC port: certificate checks, our CA for our server

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**What:** in online mode the upstream port turned off every TLS certificate
check, for every host (`ExecuteWinHttpRequest` in
`port/src/java_offline_stubs.cpp`; review §4 and §5.4,
`../analysis/pc-community-port.md`). Anyone on the network path (a shared
Wi-Fi, a hostile router) could then read or change a player's Cloudcell
traffic: the device id, the player secret, ghosts, cloud saves. PRR builds
check certificates again.

| Host | Accepted |
|---|---|
| `servers.example.org` (our CC, `:62002`) | only a chain that ends at **our own CA**, the one b62's APK trusts (Project Resurrection CA, SHA-256 `ba7f7179…a448801`, `docs/cc-https.md`). The Windows store is not used for it, so a certificate from any public CA is refused too |
| every other host | normal Windows validation (the Windows certificate store, host name, dates). Hosts a PRR lib or the develified lib asks for over https all have public certificates: `cdn-assets-01.example.org` (assets, Cloudflare), EA's `*.cloudcell.com` and `firemonkeys.akamaized.net` |

**When a check fails**, the request fails (the game sees a network error,
as when the server is down) and the console logs one line, always, not only
with `verbose_logs`:

```
[PRR TLS] servers.example.org: refused, not our server: none of our CAs in the server's chain. Request not sent.
[PRR TLS] example.com: Windows rejected the certificate (flags 0x00000008). Request failed.
```

There is no fallback to "no check".

**How it works (short):** WinHTTP can't be given its own trust root. For
our host only, it is told to accept an unknown CA, and a status callback
checks the chain itself after the TLS handshake and **before** the request
(headers, body) is sent. The CA certificate CC sends with its server
certificate must have our CA's SHA-256 fingerprint. It then becomes the
chain's only root, and Windows checks the signatures, dates, server use and
host name. A bad chain aborts the send. Redirects are off for our host.
This is the iOS `cc-trust` design (`ios/tools/rr3_ios_cc_trust.py`).

**Only public data in the source:** the CA's fingerprint
(`port/src/prr_tls_pins.h`). No key, no certificate file. A new server
certificate (yearly) needs no change. A new or backup CA needs its
fingerprint added there and a new exe.

**Not covered:**
- plain `http://` requests, which have no certificate to check. A lib
  without `cc-local` part `https` (the develified lib, PRR builds before
  b62) talks plain http to CC.
- redirects for other hosts followed upstream's policy, which allowed
  https → http. Fixed since (2026-11-30): WinHTTP follows no redirect,
  the port follows only safe ones, each with these checks
  ([pc-online-safety.md](pc-online-safety.md)).
- Windows 7 can't do the CA-only check (`hExclusiveRoot` needs Windows 8 or
  later): there, requests to our host fail with a log line.

**Status:** **not built or tested.** Nothing can be compiled here
(Windows/MSVC only). The file compiles against MinGW's Windows headers
(clang, syntax and types only). Untested assumptions and test steps are in
the details. Issue #1223.

Every changed line: [details/pc-tls-our-ca-details.md](details/pc-tls-our-ca-details.md).
