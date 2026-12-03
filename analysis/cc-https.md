# https for the game's server traffic (research, 2026-11-25)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Follow-up of apk-safety.md (#1015): the game talks to CC
over plain http, so the Android id, `rrsecret:`, `X-PRR-Att`, ghosts,
cloud saves and the updater's offer can be read on shared Wi-Fi. Tom
(2026-11-25): move it to https for **b62**, **keeping today's address**
`servers.example.org:62002` (direct, no Cloudflare; devel can't use 443).

Sources: disassembly of the develified lib (md5 `0e8cc145…`, llvm-objdump),
`tools/rr3_cc_local.py`, `tools/rr3_cleartext.py`, `tools/rr3_cc_server.py`
v6.61, the attest and updater dex sources,
[asset-download.md](asset-download.md),
[cloudcell-test-server-details.md](../docs/details/cloudcell-test-server-details.md),
server-box.md. **Nothing tested on a phone or on
the box.**

## Short answer

Three things change: **the APK** (lib, two dex files, network config),
**CC** (TLS on 62002 next to plain http) and **a certificate** for
`servers.example.org`. Caddy and Cloudflare are not involved.

- **Lib: two instructions.** Every Cloudcell request is built by one
  constructor, which picks `https://` only when the port is 443. Changing
  that test to "every port except 80" makes sync and `/time` go to
  `https://servers.example.org:62002/…`.
- **TLS is Android's.** Cloudcell requests run in Java (`CCJ
  HttpRequest`) with the system CAs (our network config). Asset downloads
  have used https this way since b42. So the certificate must be one a
  phone trusts: Let's Encrypt, not self-signed.
- **CC serves both on 62002.** A TLS connection starts with byte `0x16`;
  an http request starts with a letter. CC peeks at the first byte and
  wraps only TLS connections, so b61 and older keep working unchanged.
  CC keeps seeing each phone's own IP (no proxy, none of the proxy
  problems of the Cloudflare plan).

## 1. The lib

### The request constructor 0x1c754a0

Arguments: `x1`–`x3` strings (host, path, …), `w4` port, `w5`, `w6` flags.
It stores the port at `+0x80` and tail-calls the URL builder 0x1c756d8.

```
1c75670  mov  w9, #0x3f800000
1c75674  cmp  w21, #0x1bb          ; port == 443 ?      7106eebf
1c75678  and  w8, w22, #0x1
1c7567c  str  w9, [x20, #0xa8]
1c75680  cset w9, eq               ; w9 = (port == 443)  1a9f17e9
…
1c75690  and  w8, w9, w19          ; +0xb5 = w9 & w5
1c756ac  strb w8, [x20, #0xb5]
1c756b0  str  w9, [x20, #0xb0]     ; +0xb0 = "https"
```

The URL builder (0x1c756d8):

```
1c757c4  ldr  w8, [x20, #0xb0]
1c757d0  add  x9,  …, "https://"   ; 0x41afad
1c757d4  add  x10, …, "http://"    ; 0x3e2e0f
1c757d8  cmp  w8, #0
1c757e0  csel x1, x10, x9, eq      ; scheme
…  host, ':', port (+0x80), '/', path
```

So the URL is `scheme + host + ":" + port + "/" + path`, and the scheme
comes only from `port == 443`. `+0xb5` (= https & `w5`) is not read near
the request code; it is likely handed to Java with the request (not
followed). With the patch it gets the same value as EA's own 443 requests.

### Callers (all six)

| Call | What | Port | With the patch |
|---|---|---|---|
| 0x1d006e8, 0x1d03608 | `CC_Sync.php` builders | `--port` (62002) | **https** |
| 0x1c76344 (`b`, tail call) | `GET /time` builder 0x1c762b8 | `--port` (sync v2) | **https** |
| 0x1cd7c70 | asset pack download (`.bin`, `bytes=%u-%u`) | domain port, 443 | https, as today |
| 0x1ca63a4 | a `GET` from a parsed address (host `+0x30`, port `+0x48`, path `+0x50`; parser 0x1c815d4). Likely the ghost/save downloads from CC's URLs (not confirmed) | from the address | https if the port isn't 80 |
| 0xd4422c | `/assetman/assetManGetUserList.php` (`AssetDownloadScreen.xml`) | `mov w4, #80` | http, as today |

A plain "always https" would break the port-80 caller, hence the test
becomes "port ≠ 80".

### The patch (2 instructions, both sites free in `lib-patch-sites.csv`)

| Address | Develified | New |
|---|---|---|
| 0x1c75674 | `cmp w21, #0x1bb` `bfee0671` | `cmp w21, #0x50` `bf420171` |
| 0x1c75680 | `cset w9, eq` `e9179f1a` | `cset w9, ne` `e9079f1a` |

(bytes little-endian, as in the file; words `0x710142bf`, `0x1a9f07e9`.)

As a new part of `rr3_cc_local.py` (e.g. `https`), off by default: a
local test server on the phone (`127.0.0.1:8080`) would otherwise need TLS
too. b62: `--parts sync,cdn,fallback,https --host servers.example.org
--port 62002`. Untested: what the game does if the TLS handshake fails
(expected: a failed sync, retried later, as today with no server).

## 2. The dex files and the network config

- **attest-dex v5** (`PrrAttest.java:102`) and **updater-dex v3**
  (`PrrUpdate.java:88`): `SERVER = "https://servers.example.org:62002"`.
  Java takes the port from the URL. Updater: closes the downgrade attack
  (apk-safety.md §3, weak point 1).
- **`rr3_cleartext.py` v2:** with the above, nothing of ours uses http.
  MP is UDP (not covered by the config). Write
  `cleartextTrafficPermitted="false"` (system trust anchors kept). The
  port-80 asset-list request would then be refused by Android; it goes to
  EA's dead asset domain, so nothing is lost (to confirm in a b62 test:
  logcat `Cleartext HTTP traffic … not permitted`). News links may be
  `http://` (`NEWS_URL_SCHEMES`); the in-game browser obeys the config, so
  such links stop opening. Safer variant: cleartext only for
  `servers.example.org` in b62, none in b63.

## 3. CC (new version)

- **TLS on the same port.** For each accepted connection, in the handler
  thread (not the accept loop, so a slow handshake blocks nobody): peek
  one byte with a short timeout; `0x16` → `SSLContext.wrap_socket(…,
  server_side=True)`, else plain as today. Python's `ssl` module, no new
  package. Options: `--tls-cert`, `--tls-key` (off without them).
- **Certificate reload:** check the files' mtime every few minutes and
  load a new `SSLContext` (Let's Encrypt renews every 60–90 days); no
  restart needed.
- **Ghost and cloud-save URLs:** today `--ghost-url
  http://servers.example.org:62002` for every build. For a request that
  came over TLS, answer `https://…`; plain requests keep `http://`. Old
  builds unchanged.
- **Log:** mark TLS requests (e.g. `tls` in the request line), so a b62
  test shows which requests are encrypted (sync, `/time`, ghosts, saves,
  attest, updater).
- Test in `tools/tests/` with a local self-signed certificate: TLS and
  plain on one port, reload.

## 4. The certificate

**Decided (Tom, 2026-11-25): our own CA in the APK** (below, "Our own
certificate in the APK"). Let's Encrypt is kept here as the alternative.

A phone must trust it, for the name `servers.example.org`:

- **Let's Encrypt with a DNS challenge**: needs no port 80
  or 443. With `acme.sh` (or certbot's Cloudflare plugin) and a Cloudflare
  API token limited to *Zone › DNS › Edit* on `example.org`. It can run as
  `user` without root, writing into `/srv/rr3/tls/`, renewing from a
  cron job. devel gives the token (or runs it himself).
- HTTP challenge: needs `servers.example.org:80` reachable and Caddy (which
  holds :80) to pass `/.well-known/acme-challenge/`. More moving parts.
- **Not usable:** a Cloudflare Origin CA certificate (only Cloudflare
  trusts it) or a self-signed one, unless the APK carries our own CA in
  its network config (`<trust-anchors>` with a raw resource). That would
  be stronger (pinned) and need no renewal, but it means adding a resource
  to `resources.arsc`. Later, not for b62.

### Our own certificate in the APK: a raw file to reuse (checked 2026-11-25)

Read from devel's `rr3-b61.apk` (zip directory and `resources.arsc` by
range requests, nothing installed) and the dex files in `game/dex/`.

`res/raw` holds 11 files (`0x7f110000`–`0x7f11000a`). Unused at run time:

| ID | File | Content | Used in the dex |
|---|---|---|---|
| **`0x7f110006`** | **`res/raw/keep_arcore.xml`** | 9 bytes, a compiled build-tool "keep" marker | only as an `R.raw` field value (classes3) |
| `0x7f110007` | `res/raw/keep_cronet_api.xml` | the same 9 bytes | only as an `R.raw` field value (classes5) |
| `0x7f110005` | `res/raw/firebase_crashlytics_keep.xml` | a `tools:keep` list | only as an `R.raw` field value (classes3) |

Not these: `0x7f110004` `firebase_common_keep` (7 other hits in
classes2), `0x7f110003` `checksum.md5` (read by code), `res.zip`,
`push_notification.wav`, the AppLovin and OM SDK files.

**Pick `keep_arcore` (`0x7f110006`):** RR3 has no AR, and the file is a
leftover of the Android build tools. Its contents become our CA
certificate (PEM); the name, ID and `resources.arsc` stay as they are, so
only one zip entry changes (stored, not compressed, like today).

The manifest's config `@7F15000A` is
**`res/xml/network_security_config.xml`** (resolved in `resources.arsc`;
`rr3_cleartext.py` didn't know which of the two it was and wrote both).
`rr3_cleartext.py` v2 would write:

```xml
<network-security-config>
  <base-config cleartextTrafficPermitted="false">
    <trust-anchors><certificates src="system"/></trust-anchors>
  </base-config>
  <domain-config>
    <domain includeSubdomains="false">servers.example.org</domain>
    <trust-anchors><certificates src="@raw/keep_arcore"/></trust-anchors>
  </domain-config>
</network-security-config>
```

- For `servers.example.org` **only our CA** is trusted (the domain's own
  trust anchors replace the base ones): a certificate from any public CA
  is refused there, so this pins our server.
- `src` must be a typed reference (`TYPE_REFERENCE`, `0x7f110006`):
  Android reads it with `getAttributeResourceValue`. The tool's AXML
  writer has string and boolean values today; a reference is a small
  addition.
- The dex files use Java's default https, which follows the same config,
  so attest and updater are covered without code changes.
- CC: a server certificate for `servers.example.org` signed by our CA
  (397 days), loaded the same way. The CA keys stay offline, never on the
  box. **A leaked server key stays trusted until its certificate ends:**
  Android doesn't check revocation for an app's own CA, and replacing the
  certificate on the box doesn't stop the old one; hence the short life.
  A leaked CA key: new APK for everyone.
- **Backup CA:** the raw file holds a second CA (own name, key kept
  elsewhere), so a **lost** main CA key needs no new APK; a leaked one
  still does. Tool: `tools/rr3_ca.py` (`ca`, `bundle`, `server`; PR
  #1126).

## 5. Order

1. Our CA and the server certificate for `servers.example.org` (made
   offline; the CA key never goes on the box or in the repo).
2. CC with TLS, deployed; check from a PC:
   `curl -si https://servers.example.org:62002/time` gives 200 and
   `X-Request-Start`; `curl -si http://…:62002/time` still works.
3. Patch PRs: `rr3_cc_local.py` part `https`, attest-dex v5, updater-dex
   v3, `rr3_cleartext.py` v2 (each with its test, `rr3_patch_sites.py
   update` + `check` for the lib).
4. b62 with all four. Test: CC's log shows `tls` on every request of the
   b62 phone; ghosts and saves download; the updater gets its offer.
5. Later: retire the http builds (allowlist), then CC can refuse plain
   http. iOS (`ios/`) is the same lib change in its own tool.

## Alternative kept: Cloudflare in front

If the direct way fails: a hostname through Cloudflare on 443 (the box
needs no 443; Cloudflare talks to Caddy `:8444`), lib `--port 443` with no
patch. Costs: CC behind a proxy (the new-player cap at
`answer_for(…, self.client_address[0])` would count every phone as
127.0.0.1, all phones in the 64 local slots, Caddy and Cloudflare rules).
Not needed with the plan above.

## Decided

- **Certificate: our own CA** in `res/raw/keep_arcore.xml`
  (`0x7f110006`), trusted only for `servers.example.org` by
  `rr3_cleartext.py` v2; no Let's Encrypt (Tom, 2026-11-25).
- **Port: 62002** for both http (old builds) and https (b62 on), told
  apart by the first byte (Tom, 2026-11-25). No second port, no firewall
  change.
- **Keys** (Tom, 2026-11-25): main CA key offline with Tom (encrypted,
  backed up, passphrase apart); backup CA key offline with **devel**
  (his own copy and passphrase, never on the box); only `server.key` on
  the box. Tom signs the yearly server certificate; devel's key is used
  only if Tom's is lost. CA 10 years, server certificate 397 days.

## Open questions

- Cleartext in b62: none, or `servers.example.org` only?
- Part name and default for `rr3_cc_local.py` (patch session).

## Untested / unknown

- What 0x1ca63a4 really fetches (ghosts, saves, something else), and how
  uploads (PUT) build their URL; CC's `tls` log marker answers it in the
  b62 test.
- Where `+0xb5` is used.
- Python TLS cost under load (expected small at our request rate).
