# Asset download: update check, CDN, fallback server (research, 2026-10-26)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #167. Develified lib (develified, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis with `llvm-objdump`.
Tested in game 2026-10-26/27 (b38 to b42, §5); **working since b42**
(see "Working set-up" in §8). The Java side
(`com/firemonkeys/cloudcellapi/AndroidAssetManagerService`, `HttpRequest`) is
in the APK's dex files, which are not in the repo, and was not looked at.

Short answer: an asset download uses **three servers**. The update check is
a normal `CC_Sync.php` subsync (10449), so it goes to the sync server. The
files come from a separate **CDN** domain. A Cloudcell **fallback** domain is
used when the CDN fails. The CDN host is read at start-up, while Cloudcell
is still in Live, so it stays `firemonkeys.akamaized.net` (gone) after the
switch to Sandbox. Replacing that 25-character string sends downloads to
our host (`rr3_cc_local.py --parts cdn`; tested 2026-10-26, §5), but the
host must not carry a port: the lib adds `:443` itself, and
`servers.example.org:00443` gave `https://servers.example.org:00443:443//…`,
which fails before any connection. **Working (b42, 2026-10-27):** the
25-character name `cdn-assets-01.example.org`, behind Cloudflare, serves
the packs and a missing car downloads without WireGuard. **Broken again
2026-10-28** by devel's move to R2: the redirect keeps the `//` and every
pack gives 404 (§8, "404 after the move to R2").

## 1. Domains (EnvironmentManager.cpp)

`GetDefaultDomain(env, type)` 0x1cf098c; environment names 0x1cb1ab0.
Environments: 0 Live, 1 Stage, 2 Development, 3 Loadtest, 4 Sandbox,
5 ChinaLive, 6 StageAWS. Domain types: **0 sync** (`connect`), **1 CDN**,
**2 Cloudcell assets** (fallback).

| env | type 0 (sync) | type 1 (CDN) | type 2 (assets) |
|---|---|---|---|
| 0 Live | `0037-connect.cloudcell.com` | `firemonkeys.akamaized.net` | empty (set at start-up, below) |
| 1 Stage | `0037-connect-stage.cloudcell.com` | `firemonkeys.akamaized.net` | `0037-assets-stage.cloudcell.com` |
| 2 Development | `connect-dev-ss.cloudcell.com` | empty | `connect-dev-ss.cloudcell.com` |
| 3 Loadtest | `0037-connect-lt.cloudcell.com` | empty | `0037-assets-lt.cloudcell.com` |
| 4 Sandbox | `connect-sandbox.cloudcell.com` | empty | empty (port 80) |
| 5 ChinaLive | `0037-connect-be.cloudcell.com` | `firemonkeys.akamaized.net` | empty |
| 6 StageAWS | `stage-connect.rr3.exos.fm` | `firemonkeys.akamaized.net` | `0037-assets-stage.cloudcell.com` |

Type 1 picks by a jump table (0x604153). For Live and ChinaLive, type 2
returns empty (0x1cf0ba8 -> 0x1cf0bb4). The `%04u-%s%s.cloudcell.com`
names (0x40c8a1) use game id 37, the middle part (`connect` for type 0,
`assets` for type 2) and a suffix (`-stage`, `-lt`, `-be`). So b20's
format patch moves only the Live and ChinaLive **sync** domain. The
earlier note that it also moved "assets"
([cloudcell-test-server-details.md](../docs/details/cloudcell-test-server-details.md))
does not hold for Live, whose assets domain is set separately (below).

Defaults are registered by 0x1cf1174 through `AddDefault(env, type, port,
https)` 0x1cf1414. Every port is 443 (constant 0x5ff3d4), except Sandbox
type 2, which uses 80 (constant 0x5ff3d0). The https flag is
`port == 443 && flag`.

Environment manager vtable 0x1f65f50: `+0x28` domain of the current
environment for a type (0x1cf15c8), `+0x30` domain for (env, type),
`+0x38` SetDomain(env, entry) (0x1cf1838), `+0x40` set environment.

**Fallback override at start-up.** The Cloudcell init (0xcd1034) reads the
setting `CLOUDCELL_FallbackAssetServerEnabled` (default 1, 0xcd2ebc). If
it is ≥ 1, it calls `SetDomain(0 Live, {host "0037-assets.cloudcell.com"
(literal 0x39f58d), port 443, https, type 2})` (0xcd2f84..0xcd2fa4). That
is the only source of Live's assets domain, so **b20's format patch does
not move it**.

## 2. AssetManager set-up (Cloudcell init 0xcd1034)

`cloudcell->vfunc 0x90()` returns `cc::AssetManager` (vtable 0x1f64470).
The init sets:

| Setter | Field | Value |
|---|---|---|
| `+0x40` | `+0x220` | `asset_list_updates.txt` (GOT 0x1f6fda0) |
| `+0x58` | `+0x238` | game-side agent (`bl 0xbe228c`) |
| `+0x28` | `+0x98` | CDN path: env 0 `/rr3/live/`, env 1 `/rr3/stage/`, else `/gameasset/direct/realracing3/` (0xcd2da4..0xcd2dc8) |
| `+0x48`, `+0x50` | | download folders (`.../res`, not traced further) |

Note: the path is chosen from the environment **at init**. On the
installed build that is Live (the switch to Sandbox comes about 0.1 s
later, [docs/details/multiplayer-details.md](../docs/details/multiplayer-details.md) §3a),
so the path is `/rr3/live/`.

The hosts are read from the environment manager, not stored at init:
`AssetManager` 0x1cd1330..0x1cd139c and the environment-change refresh
0x1cddca0 copy type 1 (CDN) to `+0x78` with its port at `+0x90`, and
type 2 (fallback) to `+0x100` with its port at `+0x118`. Devel's working
build (2026-10-26) shows that the copy made at start-up, in Live, is the
one used: the Sandbox switch does not empty it. So 0x1cddca0 does not run
on that switch (inferred, its caller not traced).

The CDN string at 0x42dbec is copied as a fixed 25 bytes with the size 25
from a shared constant (0x388420), so a replacement must be exactly 25
characters. Details: [docs/details/cloudcell-test-server-details.md](../docs/details/cloudcell-test-server-details.md),
"Part cdn".

**Who else uses the CDN host** (traced 2026-10-26, so that part cdn does
not move anything but asset downloads):
- The string at 0x42dbec has one code reference (0x1cf0a10, in
  `GetDefaultDomain`, type 1 for envs 0, 1, 5 and 6 by the jump table)
  and no data pointer to it. `GetDefaultDomain` has one caller (0x1cf1460,
  registering the defaults).
- Reads of a type 1 domain through the environment manager (cloudcell
  `+0xc0`, then `+0x28`/`+0x30`): 0x1cd1338 (AssetManager set-up),
  0x1cddcc4 and 0x1cdddc0 (AssetManager refresh), 0x1cd7bbc
  (AssetManager::Update, type 1 or 2). All in AssetManager; the other
  lookups found ask for type 0 (sync) or 2.
- AssetManager's only accessor of `+0x78`/`+0x90` in its vtable is a
  setter (`+0x20`, 0x1cd017c); no caller of it was found.
- Not affected: other `firemonkeys` strings (Java class names, the news
  URL `http://firemonkeys.com.au/news/...`). EA's CDN itself answers the
  Audi pack with `403` (`AmazonS3`), so nothing that works today is lost.

So part cdn moves only asset downloads.

**Working, 2026-10-27 (Tom, b42):** with `--cdn-host
cdn-assets-01.example.org` (devel's Cloudflare name, exactly 25
characters; devel fixed the 502, his origin used a self-signed
certificate), without WireGuard, the missing Audi
pack downloads (`Downloading game assets 100%, 4/4MB`) and the game
shows `Real Racing 3 will now restart to load your newly downloaded
assets`. So the chain game → Cloudflare → devel's asset server works,
and no update check (10449) is needed for a missing pack. The 4 MB shown
is below the pack's 12,804,050 bytes; not checked why (likely the
download size from the list, or MB counted differently). Limit: the reads were found by
pattern (fetch the environment manager, call it); code that keeps the
manager in a pointer of its own would be missed. The Java side
(the APK's own code) was not checked.

## 3. Update check: subsync 10449/2448

Queued by the game's `AssetDownloadService::QueueAssetsUpdateSync`
(0xbe7e18): payload `u32 0`, type `10449`, type2 `2448`. It goes through
`CC_Sync.php` like every other subsync, so **it reaches the sync server**
(`rr3_cc_server.py` on our builds). It is in the 2026-10-14 captures
([docs/details/cloudcell-sync-format.md](../docs/details/cloudcell-sync-format.md)).

Reply, read by `AssetManager::CallbackAssetUpdatesSync` (0x1cd2250):

| Field | Meaning |
|---|---|
| string | asset list name |
| string | its md5, 32 hex characters |
| u32 (optional) | A/B test cohort id, kept in a global (GOT 0x1f7e0c8) |
| string (optional) | cohort name (global GOT 0x1f7e0d0); if the id is not 0, sent as telemetry `AB Test Cohort` `Id`/`Name` |

An empty reply logs `CC: AssetManager::CallbackAssetUpdatesSync() : ERROR!
Assets Update sync failed!`. That line is in Tom's log of 2026-10-13.

The two strings go to `AssetManager` vfunc `+0x188` (0x1cd27f0). It
returns early unless the md5 is 32 characters and the name is not empty.
It works out the list's local path (vfunc `+0x138`) and its md5
(0x1cb67cc):

- md5 equal: the list is up to date and is loaded (vfunc `+0x140`).
- md5 different: it writes `<cache>/<name>.tmp` with one line
  `name\tmd5\n` (format 0x3c90f3) and starts a list download of that temp
  list (vfunc `+0xa8`, 0x1cd33b0). The list file itself is then fetched
  like any asset.

## 4. Asset lists and the cache

- List format (`LoadAssetList`, 0x1cd3ec8, `%511[^\t]\t%n%63[^\n]\n`):
  one line per file, `path\tmd5\tdownload size\tunpacked size`. The lib
  reads the name, then the rest of the line. Example from the phone
  (2026-10-26, `files/apk/res/asset_list_vehicle_2012_audi_tt.txt`):
  `/vehicles/2012_audi_tt/2012_audi_tt_h.m3g  098694719ad8f186f459e2073f56ca06  1024  2599`.
  Texture entries name every GPU variant (`.atc`, `.dxt`, `.etc`, `.ptc`);
  the game keeps only the one for its GPU (§9, traced 2026-11-06).
- Where they are on the phone: the lists in `files/apk/res/`, the files
  themselves in `files/.depot/` (for example
  `files/.depot/vehicles/2012_audi_tt/`).
- Known names in the lib: `asset_list_base.txt`, `asset_list_updates.txt`,
  `asset_list_updates.info`, `asset_list_track_*`, `asset_list_vehicle_*`,
  `asset_list_lts_*`, `asset_list_quest_*`, `asset_list_audio*.txt`,
  `asset_list_gui_assets_core.txt`, `asset_list_menu.txt`, and others;
  `asset_packs.cfg` (0xbe6734).
- Cache list: `files/.depot/asset_list_base.txtCache.txt` (writer around
  0x1cd65e0): a few binary bytes, then `7469` on the first line (the
  cache version; 7469 is also the unknown header field at offset 8 of
  every `CC_Sync.php` request), then `path\tmd5` lines (114,310 on Tom's
  phone). A wrong version logs `Incorrect Asset cache version, or file is
  corrupt!`.
- **The game trusts the cache, not the disk.** A file moved out of
  `.depot/` is not noticed ("all files have been downloaded"). Removing
  its line from the cache list makes the game download it at the next
  start (tested 2026-10-26, below). No update check (10449) is needed for
  that.
- Files being downloaded are written as `<name>.ast`. When finished they
  are md5-checked (`didn't match its MD5, corrupt sync?`). If the file
  starts with `FMASZ1`, it is unpacked with zlib 1.2.8
  (`FinaliseDownloadedAssetFile`, about 0x1cdd7cc).

### 4.1 Pack format (`.bin`, decoded 2026-11-03, #292)

Pack fetched from devel's storage:
`https://rr3-assets.example.org/rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin`
(200, 12,804,050 bytes, md5 `1159da27cc0bd8ec8efb4699c967c7b3`). The `.txt`
at the same path is 404.

**A pack is every file of the list, one after the other, with an 8-byte
header each:**

| Bytes | What |
|---|---|
| u32 LE | **path hash**: djb2 of the list path (with its leading `/`), mod 0x106d643d |
| u32 LE | length of the body = the list's **download size** |
| body | the file as stored: `FMASZ1` + zlib, or plain (textures `.dds.z` are stored plain). md5 of the body = the list's **md5**; size after unpacking = the list's **unpacked size** |

The Audi pack has 85 entries and ends exactly at the last one. Entry 8
(offset 0x12a116) is `/vehicles/2012_audi_tt/2012_audi_tt_h.m3g`: hash
0x0f325ce1, 1,024 bytes, md5 `098694719ad8f186f459e2073f56ca06`, 2,599
bytes unpacked, the same as the list line on Tom's phone (§4).

From the lib:
- **Hash** (0x1cd0c00, builds each 0x38-byte pack entry): the md5 is read as
  four u32 with `strtoul(…, 16)` into `+0x00..+0x0c`, then
  `h = 5381; for c in path: h = h*33 + (signed char)c` (32-bit), then
  `h % 0x106d643d` into `+0x2c`.
  `djb2("/vehicles/2012_audi_tt/2012_audi_tt_h.m3g") % 0x106d643d = 0x0f325ce1`, as in the pack.
- **Reader** (0x1cdbf08, partial data from the CDN): it collects 8 header
  bytes at `+0x7c`, compares the first u32 with the next expected entry's
  `+0x2c`, and on a mismatch logs `Didn't match its hash. Corrupt Sync?`
  (0x3fc0fe) and fails the download (0x1cd8820). Then it writes `length`
  bytes to `<file>.ast`, which is md5-checked and unpacked when finished (§4).
- The list loader adds 8 to every download size (0x1cd3fbc), so a pack is
  `sum(download size + 8)` bytes, which is how the game asks for byte ranges.

**So we can build a pack:** for each file of our list, `hash(path)`,
`len(body)`, body. For `/data/events.dat.nct`, the hash is 0x09cf6b2d.

**Seen in game (Tom, 2026-11-03, b48, `rr3_cc_server.py` v5.31):** after
our 10449 answer the game logged `StartListDownload() : Downloading
asset_list_updates.txt.tmp` and fetched the list as
`//rr3/live/asset_list_updates/<list md5>.txt` (the single-file form). v5.31
sent the bare list and every try failed with `Didn't match its hash.
Corrupt Sync?` (`assetname: asset_list_updates.txt`, httpCode 200), 12 tries
about 1 s apart; then it logged `Downloading asset_list_updates.txt` with
`nTotalDownloadBytes = 123` (likely its own old list, not checked) and the
download screen stayed at 66.6%. **So a single `.txt` file also starts
with the 8-byte header**, and the list's entry is hashed by its name
without a leading `/`: djb2(`asset_list_updates.txt`) % 0x106d643d =
0x058e44f8. v5.32 sends that.

**Works (Tom, 2026-11-03, b48, v5.32):** the game took the list and our
`events.dat` and the WTT showed. Tom: "it works perfectly". Box log
(Tom's b50 phone, SM-A155M, 18:30 box time): 10449 answered with list
`d085b5fc…`, then `GET …/d085b5fc….txt -> 200, 80 bytes` (72-byte list +
8-byte header), then `GET …/d085b5fc….bin -> 200, 14465932 bytes`. The
phone's `files/.depot/data/events.dat.nct` is then md5 `506561dc…`, our
schedule file, and still is after later starts (the base list did not
put EA's file back, at least on this phone). The `.bin` is 4,435 bytes
larger than the file: `.nct` files are encrypted, so `FMASZ1` zlib does
not shrink them (harmless; plain bodies would save it).

Not checked yet: whether the entry order must be the list's order
(likely: the reader takes "the next expected entry"), and how the list
file itself is fetched after a 10449 answer (§3: a temp list
`name\tmd5`, so probably a one-entry pack named after the list; the URL
will show in the logcat and in our server's log).

## 5. CDN request (AssetManager::Update, 0x1cd693c)

- Method `GET` to the type 1 domain (0x1cd7b94..0x1cd7bd0), optional
  header `Range: bytes=%u-%u` for partial pieces of a pack, and
  `Accept-Encoding` (`AssetsSendIdentityEncodingHeader`, 0xbe6574).
- Path (0x1cd7884..0x1cd79fc): the CDN path (`+0x98`), then the list name
  without `.txt`, `/`, then `<md5>.txt` or `<md5>.bin`. **Confirmed in
  game** for `.bin` (below): a missing car file is fetched as that car's
  pack, `/rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin`.
  The md5 in the name is the md5 of the list file itself:
  `md5sum files/apk/res/asset_list_vehicle_2012_audi_tt.txt` gives
  `94760a94a27e46f16cca9cc397ed0210` (Tom, 2026-10-26; matches devel's
  description, `/rr3/live/<list name>/<md5 of the .txt>`). The progress screen showed 4/4 MB for one 1 KB
  file, so the whole pack (about the car's total size) is requested.
- URL: the request goes through the same constructor as sync (0x1c754a0,
  called at 0x1cd7c70 with host `+0x78`, port `+0x90`, https flag from
  the domain), whose builder 0x1c757c4 writes
  `scheme + host + ":" + port + "/" + path`. The path starts with `/`, so
  every URL has `//`. The full URL goes to Java `HttpRequest.init`
  (0x1ce3814).
- Failures: 12 attempts from the CDN, about 1 s apart, then `Reverting to
  Cloudcell server` (fallback) or, in Sandbox, `NO Cloudcell Fallback
  server` (seen in game).

### Test, 2026-10-26 (Tom, b39, no WireGuard)

`files/.depot/vehicles/2012_audi_tt/2012_audi_tt_h.m3g` moved to Download
and its line removed from the cache list. At the next start the game
offered a 1 MB download (mobile data warning), showed "Downloading game
assets 4/4MB", then "Download error" and "Download canceled". Logcat:

```
CC: DOWNLOADING ASSET: [Sent: 1] [Received: 0] … from [https://servers.example.org:00443:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin]
CC: ASSET DOWNLOAD ERROR! … [MSG: Download failed - incomplete Download.] , url: …, httpCode : 0, assetname: /vehicles/2012_audi_tt/2012_audi_tt_h.m3g
… Download attempt 1 of 12 from CDN has failed! … (to 11 of 12)
… Downloading from CDN has failed! NO Cloudcell Fallback server. …
[DOWNLOAD SUMMARY] file /vehicles/2012_audi_tt/2012_audi_tt_h.m3g was not successfully downloaded
```

So the double port (`host:PORT` in the CDN string plus the lib's own
`:443`) is real, and each attempt fails within about 10 ms with HTTP code
0: the URL is refused before any connection. **A CDN string with a port
in it cannot work.** What can: a 25-character host with no port (a DNS
name such as `cdn01.servers.example.org` (b42 used a 25-character
Cloudflare name); or userinfo padding `rr3ab@servers.example.org`, which
keeps the host and its certificate (b41: accepted by the game),
served on https 443, or on http with the CDN entry's port also patched.

### Test, 2026-10-26 (Tom, b40): a shorter host

b40 is b39 with the CDN host `servers.example.org` padded with 6 NUL bytes
to 25. Logcat: `CC: DOWNLOADING ASSET … from [https://servers.example.org]`,
then after about 10 s `ASSET DOWNLOAD ERROR! … [MSG: Unhealthy Download
Stream] , url: , httpCode : 0`. In memory the URL is
`https://servers.example.org\0\0\0\0\0\0:443//rr3/live/…` (the builder
appends by size). The log line is printed with `%s` and stops at the
first NUL, so it alone does not show what is sent. What does: the URL
reaches Java through JNI `NewStringUTF` (vtable offset 0x538, 0x1ce37a0,
before `HttpRequest.init` at 0x1ce3814), which also stops at the first
NUL, so Java gets `https://servers.example.org` with no path. The test
cannot tell this from the timeout on port 443, which does not answer.
**The CDN host must be exactly 25 characters with no port.**

### Reachability of devel's server, 2026-10-26 (Tom's phone, mobile data)

- VPS (`ss -tlnp`): listens on 443 and 8443. The Audi pack exists there at
  `server_assets/rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin`
  (also in `assets/` and `assets_from_server_v14/`, same layout as EA's
  CDN).
- `curl -sv -o /dev/null --max-time 20 https://servers.example.org/`:
  the name resolves, then `Connection timed out after 20005
  milliseconds` on port 443. A timeout, not "refused": nothing from
  outside reaches port 443 (no forward, firewall, or the ISP blocks it).
- `curl … https://servers.example.org:8443/…`: connects and does TLS, but
  the certificate has an empty subject and `unable to get local issuer
  certificate`. Our APK trusts only system certificates
  (`rr3_cleartext.py`), so the game would refuse it.
- `curl` on the double-port URL: `URL rejected: Port number was not a
  decimal number between 0 and 65535`, the same refusal as the game.

### Test, 2026-10-26 (Tom, b41): userinfo padding

b41 is b39 with the CDN host `rr3ad@servers.example.org` (25 characters,
no port). Logcat: `CC: DOWNLOADING ASSET … from
[https://rr3ad@servers.example.org:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin]`,
then about 10 s later `ASSET DOWNLOAD ERROR! … [MSG: Unhealthy Download
Stream] … httpCode : 0`, for every attempt. The refused URL of b39 failed
in about 10 ms; this one runs into the same 10 s timeout as b40's
connection to port 443. **So the userinfo URL is accepted and the game
connects to `servers.example.org:443`**; it fails only because that port
does not answer from outside. Not yet known: what Java sends for the
`rr3ad@` part (maybe a login a static server ignores), and whether the
10 s is the connection timeout or the game's own stream watchdog.

The same two URLs in `curl` on Tom's phone, without a time limit:
- `https://a@servers.example.org:443:443//…` (a 25-character host that
  carries its own port): `URL rejected: Port number was not a decimal
  number between 0 and 65535`. The lib adds `:443` itself, so any host
  with a port gives a double port and fails like b39.
- `https://rr3ad@servers.example.org:443//…` (b41's URL): `Failed to
  connect to servers.example.org:443 after 130010 ms`. 130 s is the
  system's TCP SYN retries running out: no answer at all, not "refused",
  so packets to port 443 are dropped on the way (firewall or the host's
  network). The game gives up sooner at its own 10 s.

So, besides the 25-character host, the server needs either public 443
with a certificate Android trusts (option A), or plain http on a public
port plus a lib patch of the CDN entry's port (option B, not written yet).
Not yet checked from a second network.

## 6. Cloudcell fallback

`POST /assetman/assetManDownloadPackHash.php` (0x1cd7154) to the type 2
domain. The body is a BinaryBlob (mode 1, zlib) holding md5 values
(`%08x%08x%08x%08x`). If the host is empty: `No Cloudcell Fallback
Server`. `/assetman/assetManGetUserList.php` (0xd441b4) exists too, not
traced. **Body and reply decoded 2026-11-06: §10.**

**The fallback host in the lib** (2026-10-28): the literal
`0037-assets.cloudcell.com` at 0x39f58d is 25 characters, followed by its
0. The init copies it the same way as the CDN string: into a 32-byte
`new` block with two 16-byte loads at +0 and +9 (25 bytes,
0xcd2f24..0xcd2f4c), a 0 at +0x19 and the size from the shared constant at
0x388420. Port from GOT 0x1f6e6d8 (443), https flag 1, type 2, then
`SetDomain(0 Live, …)` (0xcd2fa4). So a replacement must be exactly 25
characters with no port, like part cdn. `cdn-assets-01.example.org` is 25.
This moves only where the fallback **connects**: the server must still
answer a `POST` with a zlib BinaryBlob body, which a static bucket or a
redirect cannot do (reply format unknown, open question 3).

Seen in game 2026-10-28 (logcat from Tom): after CDN failures the game
does use this fallback in Live (`DOWNLOADING ASSET … from
[https://0037-assets.cloudcell.com:443//assetman/assetManDownloadPackHash.php]`,
then `incomplete Download`, httpCode 0: EA's host is gone).

Other `cloudcell.com` strings in the lib (for scope; none of them is an
asset host): `0037-connect.cloudcell.com` 0x3a8447 (sync, moved by part
sync), `connect-sandbox.cloudcell.com` 0x49b152, `0037-connect-stage…`
0x3fcc75, `connect-dev-ss…` 0x3b7585, the format `%04u-%s%s.cloudcell.com`
0x40c8a1 and `%04u-assets-stage.cloudcell.com` 0x458489, multiplayer
`0037-mp3…` 0x3b0293, `0037-mp6…` 0x47ae0c, `be01prr3mp01…` 0x3c13e6, an
image URL 0x3cb1f2 and a help path 0x3d6f5c. Uses not traced here.

## 7. Game side

`AssetDownloadService` drives it: initial download (`InitialAssetDownload`,
`PreMenuDownload`), Wi-Fi/mobile consent pop-ups
(`DL_MinSizeForDownloadConsent`), per-car, per-track, LTS and quest asset
checks (`CheckForLtsAssetDownload`, `CheckForQuestAssetDownload`), the
"Download All Assets" button, and debug menu entries `Assets|Check for
Asset Updates`, `Assets|Clean Cached Tracks/Cars/ALL`, `Assets|Get
Assets...`.

## 8. What this means for a community asset server

### Working set-up (b42, confirmed 2026-10-27)

```
game (any network, no WireGuard)
  → https://cdn-assets-01.example.org:443//rr3/live/<list>/<md5>.bin
  → Cloudflare (public 443, Cloudflare's trusted certificate)
  → devel's asset server → /srv/rr3/assets/rr3/live/…
```

How Cloudflare reaches devel's server (likely a Cloudflare Tunnel, not on
the `rr3` machine) is devel's set-up and not confirmed.

- **Lib:** `rr3_cc_local.py --parts sync,cdn --host servers.example.org
  --port 62002 --cdn-host cdn-assets-01.example.org`; the rest as b41
  (row b42 in `tables/builds.csv`).
- **Host:** any name of exactly 25 characters with no port. A subdomain
  of a domain on Cloudflare costs nothing; a shorter one can be padded
  with userinfo (`xx@name`, b41).
- **Server:** any web server that answers `/rr3/live/<list>/<md5>.bin`
  with the leading `//`. The phone only sees Cloudflare's certificate;
  between Cloudflare and the origin the 502 came from the origin's
  self-signed certificate until devel fixed it (plain http to the
  origin, or Cloudflare told not to check it, both work).
- **No 10449 needed** for a missing pack: the game asks for it on its own.
- **Next for devel:** a Cloudflare R2 bucket on the same name, so his
  home connection does not carry the downloads. Check first that R2
  answers the `//rr3/live/…` path (else a URL rewrite rule).
- The host shows in logcat, in the lib and in our docs; public builds may
  want a neutral name.

### Triage a player's failed download (2026-10-28)

From a session on 2026-10-28 (b45/b46), not yet used on a real report.
On the phone:
`./rish -c 'logcat -d' | grep -E "DOWNLOADING ASSET|ASSET DOWNLOAD ERROR|Fallback" | tail -20`

- Host `firemonkeys.akamaized.net`: a build before b46 (EA's host, gone).
- Our asset host plus `404`: that pack is missing from the bucket.
- `httpCode : 0`: the phone can't reach Cloudflare (DNS, VPN or carrier).
- Pack check: `M` = md5 of `files/apk/res/<list>.txt`, then
  `curl -IL https://rr3-assets.example.org/rr3/live/<list>/$M.bin`
  should give 200.

### 404 after the move to R2 (2026-10-28)

Tom's logcat: every pack fails with `Download failed - 404 Not Found`, for
example
`https://cdn-assets-01.example.org:443//rr3/live/asset_list_base_gui/e7d6672706905237da5f30f2d42713b4.bin`
(`/gui/processed/BuyCarScreen.gui` and others), then the game falls back
to `0037-assets.cloudcell.com` (§6), which is gone.

Checked with `curl` from a cloud machine the same day:
- `cdn-assets-01.example.org` now answers `302` with `location:
  https://rr3-assets.example.org//rr3/live/…`: the redirect keeps the `//`.
- `https://rr3-assets.example.org//rr3/live/<list>/<md5>.bin`: `404`.
- `https://rr3-assets.example.org/rr3/live/<list>/<md5>.bin` (one `/`):
  `200`, base_gui 24,809,971 bytes, Audi 12,804,050 bytes.
- `.txt` for base_gui: `404` either way (not asked for in the log).

So the packs are there; the store reads `//rr3/…` as a key that starts
with `/`, which does not exist. Every pack fails, not only GUI ones. The
game follows the 302 (the 404 comes from the second host). This is the
risk noted in "Next for devel" above. Fix on devel's side, nothing in the
lib: the redirect sends one `/` (for example a redirect rule matching
`https://cdn-assets-01.example.org//*` to
`https://rr3-assets.example.org/${1}`, untested), or the keys are stored
with a leading `/`. Done when
`curl -sIL "https://cdn-assets-01.example.org:443//rr3/live/asset_list_base_gui/e7d6672706905237da5f30f2d42713b4.bin"`
ends in `200`. With that fixed the fallback is not reached for these
packs.

### Update 2026-11-02 (issue #242, #248)

- The chain today: `cdn-assets-01.example.org` (the CDN host in builds up to
  b48) → Cloudflare → Caddy `http://:60205` on devel's box. There,
  `/rr3/live/*` is redirected to `https://rr3-assets.example.org{uri}`
  after `uri path_regexp /{2,} /`, so the doubled slash is collapsed:
  that is the fix for the 404 above. `/assetman/*` goes to
  `serve_assets.py` (9081), and everything else to devel's server (9080)
  (server-box.md).
- `rr3-assets.example.org` is static storage behind Cloudflare (R2 or
  similar). The Audi pack answers `200`, 12,804,050 bytes,
  `etag "1159da27cc0bd8ec8efb4699c967c7b3"` (= the md5 of the box's copy),
  `last-modified` 2026-10-28, `cf-cache-status` MISS (the first request).
  devel's APKs are on the same host (`rr3-b48.apk`, `etag` = APK md5).
- So downloads never reach a server we or devel run. A build gate for them
  has to run in Cloudflare (#248).

### The build tag in every asset request (2026-11-02, issue #248)

Static analysis (develified lib, and devel's `rr3-b48.apk` `classes2.dex`
read with androguard): every request of the Cloudcell HTTP client, asset
packs included, carries the build tag in its `User-Agent`.

- **Java** (`com/firemonkeys/cloudcellapi`):
  - `HttpRequest.init(userAgent, …)` calls `initUserAgent(userAgent)` once,
    which sets `s_userAgent = userAgent + " " + System.getProperty("http.agent")`
    and logs `User Agent: …`;
  - `HttpThread.GetHttpConnection` then does
    `addRequestProperty("User-Agent", s_userAgent)` on **every** connection.
- **Lib:** `AndroidHttpRequestWorker` (0x1ce36a0..0x1ce3850) passes as
  `userAgent` a `NewStringUTF` of the string at Cloudcell `+0x58` (Cloudcell
  object at GOT 0x1f6d5d0), then calls `HttpRequest.init`. The asset GET
  goes through the same constructor (0x1c754a0) and `HttpRequest.init`
  (§5), so it gets the same header.
- **That string is the build line:** `apk-identification.md` §1 records
  the User-Agent as `RealRacing3/14.0.1 [a527]`. Only 0x12c2008 reads `hbn`
  (`build-tag-details.md`), and `rr3_build_tag.py` patches 0x12c2008. So
  on a tagged build the header is
  `User-Agent: RealRacing3/14.0.1 [PRR bNN-channel] Dalvik/… (Linux; U; Android …)`.
  Which function writes Cloudcell `+0x58` is not traced; the conclusion
  rests on the single reader of `hbn`.
- **Builds that never sync declare it too:** b49-support
  (`cc-local=cdn=… ; build-tag=PRR b49-support`) sends its tag on every
  pack download.

**Seen on the wire (2026-11-02, CC requests saved with `--save` on devel's
box):** `User-Agent: RealRacing3/14.0.1 [PRR b48-alpha] Dalvik/2.1.0 (Linux; U;
Android 11; …)`, as read from the code. Asset GETs use the same Java client;
one seen in Cloudflare's request log for `rr3-assets.example.org` is still to
check.

So a build gate for assets needs no lib change: a Cloudflare rule on
`rr3-assets.example.org` can match the User-Agent against allowed tags
(option E in #248). Like every tag, it is a label: anyone can copy it.

### Private bucket: the 302 never ends (2026-11-09, #248)

Devel made the R2 bucket private (2026-11-08/09). `/rr3/live/*` on
`cdn-assets-01.example.org` now answers a 302 to a **presigned** R2 link,
`https://<account>.r2.cloudflarestorage.com/rr3/rr3/live/<list>/<md5>.bin?X-Amz-…`
(bucket `rr3`, key `rr3/live/…`: the path is right). Before, it was a 302 to
the public `rr3-assets.example.org`.

**Seen (Tom on the box, 2026-11-09; the iOS asset session saw the same):**
Audi TT pack, game URL form `//rr3/live/…`.

| Command | Result |
|---|---|
| `curl -r 0-1023 --max-time 15 -D -` (no follow) | `HTTP/2 302`, then `curl: (28) … 0 bytes received` |
| `curl -L -r 0-1023 --max-time 30` | `code=302 size=0 http=2`, timeout: R2 is never reached |
| `curl -D` without a time limit (iOS session) | headers with `Transfer-Encoding: chunked`, then `curl: (92) HTTP/2 stream 1 was not closed cleanly: INTERNAL_ERROR` |
| Same from Windows (HTTP/1.1) | `curl: (18) transfer closed with outstanding read data remaining` |

**So the redirect response itself never ends.** The handler sends the 302
headers and opens a body (chunked through Caddy and Cloudflare) that it
never closes. **Only iPhones are slowed down** (gate log, 2026-11-09): an
iPhone (CFNetwork) asks for a pack in 6 range GETs, waits, asks again
about 11 s later, then after another 11 s falls back to the Cloudcell POST
(`/assetman/`, §6, §10), which works: about 22 s lost per pack. Android
(b50, Pixel 10 Pro) never fell back (no `POST /assetman/` from a Dalvik
UA) and fetched its packs in quick bursts, so Android's client most
likely follows the 302 once the headers arrive and doesn't wait for the
body (inferred, not traced). curl waits like iOS.

The signed link is fine for `Range`: `X-Amz-SignedHeaders=host` (the
`Range` header isn't signed) and `X-Amz-Expires=60`, one link per request.

**Fix (devel's side):** send the 302 with `Content-Length: 0` and an
empty body, and end the response. In Python's `http.server` that is
`send_response(302)`, `send_header('Location', url)`,
`send_header('Content-Length', '0')`, `end_headers()`, with nothing
written to `wfile` afterwards. Without a length, an HTTP/1.1 handler
leaves the client (and Caddy) waiting for a body. An expiry of 300–900 s
leaves more room for slow phones and clock skew than 60 s.
**Check after the fix:** the `-L -r 0-1023` command gives
`code=206 size=1024` at once.

**Who sends the 302 (Caddyfile, 2026-11-09):** devel's
`serve_assets.py` on 9081. Caddy's `@rr3assets` matcher (`/rr3/live/*`,
`//rr3/live/*`, `/assetman/*`, `//assetman/*`) collapses the slashes and
`reverse_proxy`s to 127.0.0.1:9081; the old `redir` to `rr3-assets` is gone.
`//rr3/live/asset_list_updates*` still goes to CC first (double-slash form
only, which is what the game sends). So the same Python server sends the
hanging 302 and answers the `/assetman/` fallback. 9081 listens with a
backlog of 5 (`ss`: `LISTEN 0 5`, the `http.server` default); if it is
single-threaded, a hanging 302 also delays the fallback (not checked).

**Fallback folder (2026-11-09):** 9081 is
`/usr/bin/python3 -u asset_server/serve_assets.py --host 127.0.0.1 --port 9081 --asset-dir /srv/rr3/assets`
(pid 47007, cwd `/srv/rr3/app`). Files are at
`/srv/rr3/assets/rr3/live/<list>/<md5>.bin`. The Audi TT pack there is
12,804,050 bytes, md5 `1159da27…`, the same as the R2 copy. **Every
Android list has its pack there:** for all 1236 `asset_list_*.txt` in
`files/apk/res/` (Adreno copy on the box; the lists are the same for every
GPU, §9.1), `<list>/<md5 of the list>.bin` exists (Tom, 2026-11-09). File
md5s were checked only for the Audi TT pack.

**Gate (#452 phase 3):** the redirect is where devel's server checks
`X-PRR-Att` with CC's `POST /prr/api/att/check` (needs `data/prr-admin.key`,
read on the box, never copied into the repo). No phone sends the token yet
(`attest-dex@v2` is in no build), so the check must stay log-only.
CC's own update set (`/rr3/live/asset_list_updates*`, Caddy → CC) is
still ungated (#452 comment, 2026-11-08).

### Notes from getting there (2026-10-26)

- The **update check (10449)** must be answered by whatever answers
  `CC_Sync.php`. Today that is `rr3_cc_server.py`. It can be a small
  handler there that hands out a list name and md5 from another server's
  data.
- The **files** come from the CDN domain, which is separate from the sync
  domain. Any static web server can serve them (sunraku's included), as
  long as the URL layout in §5 is matched.
- **Lib:** `rr3_cc_local.py --parts cdn --cdn-host HOST` (exactly 25
  characters) replaces `firemonkeys.akamaized.net`. The request stays
  https on 443, so the server needs a certificate Android trusts. HOST
  must not contain a port: `servers.example.org:00443` (b38, b39) fails,
  see §5.
- **Server:** serve `/rr3/live/<list name>/<md5>.bin` (and `.txt` for
  lists), accepting the `//` at the start of the path.

On the VPS itself (SSH, no root, 2026-10-26):
- `ss -tln`: `*:443`, listening on every address.
- `curl -sk --resolve servers.example.org:443:127.0.0.1` on the Audi
  URL: Python `SimpleHTTP/0.6` serves the pack, `content-length:
  12804050`. The `//rr3/live/...` path works.
- The same without `-k`: `SSL certificate problem: unable to get local
  issuer certificate`. The 443 certificate is not trusted, like 8443's.

So the server and the file are fine; two things are missing: 443 is not
reached from outside (at least from Tom's mobile network; a firewall,
fail2ban, the provider's panel or the network itself, not known which
without root), and a trusted certificate. Still to check: 443 from other
networks (check-host.net, TCP port).

Devel's WireGuard set-up (devel, 2026-10-26): his downloads work only
through WireGuard, which sends the asset domain's requests to his asset
server inside the tunnel. Players have no WireGuard, so this does not
help them; it explains why 443 never had to be public for him.

**`rr3-upload.example.org`** (devel's suggestion; curl from a cloud
machine, 2026-10-26): behind Cloudflare (`server: cloudflare`,
`cf-ray`), certificate `CN=example.org` from Google Trust Services,
`SSL certificate verify ok`, answers at once on public 443, and accepts
`ab@` userinfo and the `//` path. The Audi pack gives `HTTP/2 404`
(empty), with or without the `//`: the host works, the packs are not
served there yet. `servers.example.org` from the same machine: no
answer on 443 (likely a DNS-only record to the VPS, as sync uses 62002,
which Cloudflare does not proxy).

So the remaining step is devel's: serve `/rr3/live/<list>/<md5>.bin`
on `rr3-upload.example.org` (a route to his packs, or a Cloudflare
Origin Rule to the VPS on 8443). Done when
`curl -sv -o /dev/null "https://ab@rr3-upload.example.org:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin"`
gives `200` with `content-length: 12804050`. Our side then needs only
`--cdn-host ab@rr3-upload.example.org` (25 characters): no tool change,
no port patch.

Processes on devel's machine (`ps` as `user`, 2026-10-26):
- devel's own server `private_server/server.py` (root), port 9080,
  public URL `https://rr3.example.org`, with `--cdn-dir
  /srv/rr3/assets/rr3`;
- `asset_server/serve_assets.py` (root) on `127.0.0.1:9081` only,
  `--asset-dir /srv/rr3/assets`: the asset server WireGuard's requests
  reach;
- ours: `rr3_mp_server.py` (62000) and `rr3_cc_server.py` (62002).

So the packs live in `/srv/rr3/assets/`. The listener on 443 was not
in the list (the search matched Python only). `https://rr3.example.org`
from a cloud machine: Cloudflare, trusted certificate, but `502` on every
path, `/` included: Cloudflare does not reach the server behind it. The
machine uses home-network addresses, so it is probably behind a home
router, with Cloudflare as the only public way in.

Two ways for devel to publish the packs:
1. fix the 502 on `rr3.example.org`, if `server.py` serves
   `/rr3/live/...` from its `--cdn-dir` (CDN host
   `rr3assets@rr3.example.org`, 25 characters);
2. route a Cloudflare name (`rr3-upload.example.org` or a new one) to
   `http://127.0.0.1:9081`, the asset server that already works.

Both local servers serve the pack (`curl -w "%{http_code}
%{size_download}"` as `user`, 2026-10-26):
`http://127.0.0.1:9081//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin`
and the same on 9080: both `200 12804050`, `//` path included. So only a
working public name in front of one of them is missing: the 502 on
`rr3.example.org` fixed (9080), or a new tunnel entry such as
`cdn.example.org` → `http://localhost:9081` (CDN host
`rr3assets@cdn.example.org`, 25 characters). The tunnel connects out
from devel's machine, so no port has to be opened. Whether devel uses
`cloudflared` is not confirmed.

### Server options (2026-10-26, nothing chosen yet)

The lib side works (b41). What is missing is a host that answers on
public 443 with a certificate Android trusts. Each option can be checked
with `curl -sv -o /dev/null "https://<cdn-host>:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin"`
before anything changes in the lib: when it returns the file, the game
should too.

1. **Fix devel's server.** Find what drops port 443 (firewall, the
   provider's security group, a router forward or the ISP if hosted at
   home), then a Let's Encrypt certificate for `servers.example.org`.
   Nothing changes on our side; b41's host stays.
2. **Cloudflare in front of devel's server.** `example.org` DNS on
   Cloudflare (free plan), a proxied record such as `cdn.example.org`
   pointing to the VPS. Cloudflare answers on 443 with its own trusted
   certificate; an Origin Rule sends requests to the VPS on 8443, which
   is reachable; SSL mode "Full" (not "Strict") accepts devel's current
   self-signed certificate. Our side: a new 25-character `--cdn-host`
   (e.g. `rr3assetsx@cdn.example.org`), no tool change. Unchecked:
   whether Cloudflare passes the `user@` part and the `//` path, and its
   terms for large files on the free plan.
3. **Static storage** (e.g. Cloudflare R2, or B2 behind Cloudflare): the
   packs uploaded once under `rr3/live/<list>/<md5>.bin`, no game server
   involved. R2 has no egress fees; 10 GB storage free, paid above.
   Unchecked: total pack size, and how the store handles the `//` path.
4. **Option B, plain http.** The lib picks http for any port other than
   443 (constructor 0x1c754a0), so no certificate is needed: devel serves
   http on a reachable port, `rr3_cc_local.py` gets a CDN port patch
   (0x1cf12c0, not written) and the APK must allow cleartext
   (`rr3_cleartext.py`).

Order suggested: 1, then 2 if 443 cannot be opened.

## 9. Texture variants per GPU (research 2026-11-06)

Static analysis of the develified lib, plus the four GPU data zips on
devel's site (`rr3-upload.example.org/asset_zips/`, read through their zip
directories with HTTP Range requests, without downloading the zips) and
the Audi pack on `rr3-assets.example.org`.

**Short answer:** every asset list names all four texture variants of a
file, the lists are the same on every GPU, and so are the packs. Each
phone downloads only the variant its GPU prefers, by asking for byte
ranges of the shared pack. The CDN gives Adreno, PowerVR and Xclipse phones
the right files today, as it does Mali, as long as it answers `Range`
(it does: `206`, checked 2026-11-06).

### 9.1 The lists are the same for every GPU

| Data zip | `.atc` | `.dxt` | `.etc` | `.ptc` | asset lists (`files/apk/res/` + `.depot/`) |
|---|---|---|---|---|---|
| `com.ea.games.r3_row_mali.zip` | 7 | 7 | 19,179 | 7 | 1,238 |
| `_adreno.zip` | 19,188 | 7 | 7 | 7 | 1,238, same CRC as Mali |
| `_powervr-002.zip` | 7 | 7 | 7 | 19,525 | 1,238, same CRC as Mali |
| `_xclipse-002.zip` | 7 | 19,575 | 7 | 7 | 1,238, same CRC as Mali |

(Counts of files ending `.<fmt>.dds.z`, `.<fmt>.pvr.z` or the same plus
`.bin`. The 7 of the other formats are splash screens in
`files/apk/res/gui_assets/`, shipped with the data.) All 1,238 lists,
including `asset_list_base.txtCache.txt` and `asset_list_updates.txt`, have
the same CRC in the four zips. So **the game data differs only by its
texture files**; the lists, and the pack names made from their md5 (§5),
are the same on every GPU.

The Audi TT list (`asset_list_vehicle_2012_audi_tt.txt`, md5
`94760a94…`, 85 lines) has 13 non-texture files and 18 textures in each
of the four formats:

| Entries | Bytes (download size) |
|---|---|
| 18 `.atc` | 2,559,815 |
| 18 `.dxt` | 2,632,302 |
| 18 `.etc` | 2,459,193 |
| 18 `.ptc` | 3,125,710 |
| 13 others (`.m3g`, `.points`) | 2,026,350 |

The pack is these 85 files in list order, 12,804,050 bytes (§4.1). Read
from the pack at the offsets the list gives (sum of `download size + 8`
of the lines before it): `2012_audi_tt_badges.atc.dds.z` at 2,026,454,
`.dxt` at 4,586,413, `.etc` at 7,218,859, `.ptc.pvr.z` at 9,678,196, each
with the right path hash and length in its 8-byte header. So **the pack
holds every GPU's files**.

The shipped cache list (`asset_list_base.txtCache.txt`, 12,280,588 bytes,
the same in every zip) also names all four variants (about 22,400 lines
each): it records every variant as downloaded, whatever the GPU.

This also answers the "4 MB" of open question 1: a Mali phone needs the
`.etc` and non-texture entries of the Audi list, 4,485,543 bytes plus 8
per entry, about 4.3 MiB of the 12.8 MB pack.

### 9.2 How the game picks the variant

- **Format table** 0x1ebf3a0: 14 entries of 16 bytes, `{char *suffix, u32
  GL capability id, u32 compressed}`:

  | Suffix | Id | GL extension it needs |
  |---|---|---|
  | `.ptc.pvr.z`, `.ptc.pvr` | 16 | `IMG_texture_compression_pvrtc` (PowerVR) |
  | `.atc.dds.z`, `.atc.dds` | 22 | `AMD_compressed_ATC_texture` (Adreno) |
  | `.dxt.dds.z`, `.dxt.dds` | 18 | `EXT_texture_compression_s3tc` (Xclipse) |
  | `.etc.dds.z`, `.etc.dds` | 21 | `OES_compressed_ETC1_RGB8_texture` (Mali, and nearly every GPU) |
  | `.rgb.pvr.z`, `.rgb.pvr`, `.rgbm.pvr.z`, `.rgbm.pvr` | 54 | none (always kept) |
  | `.pvr.z`, `.pvr` | 16 | as `.ptc` |

- **Capability check** 0x128ac48 (`id` → bool): reads a byte of the GL
  caps object (GOT 0x1f6f970): id 16 `+0x8e`, 18 `+0x81`, 21 `+0x35`, 22
  `+0x51`. Those bytes come from a table of GL extension names at
  0x1f88b80 (8-byte pointers; caps byte `+i` = extension `i`, e.g. entry
  0x35 → `OES_compressed_ETC1_RGB8_texture` at 0x1f88d28), so they are set
  from what the driver lists in `GL_EXTENSIONS`.
- **Preferred format** 0x11d097c (`name`, `contains`): the first of
  **PVRTC, ATC, DXT, ETC1** that the GPU supports is the preferred one; it
  returns true if `name` is a texture of that format (or `.rgb`/`.rgbm`,
  always true). With `contains` = 1 the suffix may sit anywhere in the
  name (so `_int_shadows.atc.dds.z.bin` counts as `.atc`); with 0 it must
  end the name. If the global at 0x1fb5c38 (GOT 0x1f6df38) points to a 0,
  it returns true for everything (likely: no renderer yet; not traced).
- **Is a texture** 0x11d02cc (`name`, `contains`): true if the name has
  any suffix of the table.
- **Download filter** `AssetDownloadService` vfunc 0xbec6d8 (vtable
  0x1e54550 slot 7, and slot 2 of the second base at 0x1e54628, thunk
  0xbec828): returns true ("skip this line") when the name is a texture
  (0x11d02cc, contains) that is **not** the preferred format (0x11d097c,
  contains), or when the name is in a skip set at `this+0x38`.
- **List loader** (`LoadAssetList`, 0x1cd3a54): for each line, after
  adding `download size + 8` to the running pack offset (0x1cd3fcc), it
  calls the filter of the request (`[request+0x18]`, vfunc `+0x10`,
  0x1cd3fe4..0x1cd4010). A skipped line is not added to the downloads,
  but **its bytes stay counted in the offset**, so the next kept line
  still points at its true place in the pack. Each kept line becomes a
  0x38-byte entry (built from the stack at 0x1cd4614..0x1cd47cc):

  | Offset | What |
  |---|---|
  | `+0x00..+0x0c` | md5 as four u32 (0x1cd0c00) |
  | `+0x10` | the list (its name string) |
  | `+0x18` | the asset path (a new string, 0x1cd4640) |
  | `+0x20` | download size + 8 |
  | `+0x24` | first byte in the pack |
  | `+0x28` | last byte in the pack |
  | `+0x2c` | path hash (§4.1) |

- **Loading** likely uses the same rule: 0x142a05c and 0x142a070 (after
  a directory scan, 0x12c0eec) and 0xbf86c0 call 0x11d097c with
  `contains` = 0, and
  0xc8a2c8 calls the "supported" check 0x11d05d8, which keeps any format
  the GPU supports, not only the preferred one. Not traced further.

So a Mali GPU (ETC1 only) keeps `.etc`; Adreno (ATC) keeps `.atc`;
PowerVR (PVRTC) keeps `.ptc`; Xclipse (S3TC, no ATC or PVRTC) keeps
`.dxt`. These match the four data zips. The rule is "best format the
driver reports", not the GPU's name.

### 9.3 How a pack is downloaded (StartListDownload, 0x1cd5800)

The kept entries are grouped into requests (0x1cd6030..0x1cd6304). An
entry joins the current request only if it is in the **same list**, starts
**right after** the previous one (`+0x24 == previous +0x28 + 1`,
0x1cd6178..0x1cd6198), the request stays under 512 KB (0x80000) and under
500 entries (or 1, 0x1cd5a8c). A gap (a skipped variant, a file already
on the phone) starts a new request. A file over 512 KB is split into
512 KB pieces (0x1cd5b4c..0x1cd5bb4). Each request is one
`GET …/<list>/<list md5>.bin` with `Range: bytes=<first +0x24>-<last
+0x28>` (0x1cd7a30..0x1cd7ad8, `CC: REQUESTING PARTIAL RANGE: %s`).
The reply must start exactly at that byte: the reader checks the first 8
bytes against the first entry's hash (§4.1).

**So the CDN must answer `Range` with the exact bytes** (`206`); a `200`
with the whole pack would fail every request that does not start at byte
0 with `Didn't match its hash`. R2 behind Cloudflare does
(`curl -r 0-15` on the Audi pack: `206`, `content-range: bytes
0-15/12804050`, 2026-11-06). CC's own packs answer `Range` too (v5.32+).

### 9.4 What this means

- **Our CDN set-up works for every GPU today**: one pack per list md5,
  the same for all GPUs; each phone takes its own byte ranges. Nothing in
  the lib, the CDN layout or CC depends on the GPU. Tested in game on
  Mali only.
- **Game data must match the GPU's preferred format.** The shipped cache
  list says every variant is present, so a phone never downloads textures
  its data zip lacks. A phone on the wrong zip (say an Adreno whose driver
  has no ATC, on the Adreno zip) would load a format whose files are not
  on disk. Then removing the cache lines (§4) would make it download the
  right ones from our CDN. Not tested.
- **A texture we ship through 10449** (CC `--asset-update`) needs a list
  line for each of the four variants (`.atc`, `.dxt`, `.etc`, `.ptc`), in
  one list for everyone. A phone keeps the line for its format; a texture
  listed in one format only is skipped by the other GPUs, which keep EA's
  file. Non-texture files (`events.dat`, `.gui`, audio) need one line.
- Whether a list requested by the 10449 path has the filter set
  (`[request+0x18]`) is not traced; without it the game would download
  every variant (more bytes, no harm).

## 10. Cloudcell fallback: body and reply (research 2026-11-06)

**When:** in `AssetManager::Update` (0x1cd693c), a request goes to the
CDN if the CDN host (AssetManager `+0x80`) is set and the request's "use
CDN" byte (`+0x34`) is set (0x1cd70cc..0x1cd711c); otherwise to the
fallback (0x1cd7134). The CDN is left after its tries fail (§5, `Reverting
to Cloudcell server`, 0x1cd8ac8). With no fallback host: `No Cloudcell
Fallback Server` (0x1cd7400..0x1cd7464). The fallback host exists only
when `CLOUDCELL_FallbackAssetServerEnabled` >= 1 (`rr3_cc_local.py` part
`fallback`). After more than 4 tries (`+0x28`, 0x1cd6e24) the asset is
abandoned (the Caddyfile notes the same: `Unhealthy Download Stream`,
retried 4 times).

**Request** (0x1cd714c..0x1cd73fc): `POST` (request type 2) to the type 2
domain, path `/assetman/assetManDownloadPackHash.php`, no `Range` header.
Body: a BinaryBlob made with wrap mode 1 (0x1cbd66c with 1): `u32
checksum, u32 mode = 1, u32 plain size, zlib data`
([rr3_cc_blob.py](../tools/rr3_cc_blob.py) can unwrap it). The plain data
is, for each entry of the request (the same group as a CDN `Range`, §9.3),
in order, all integers u32 little-endian:

| Field | Source |
|---|---|
| `u32 n`, `n` bytes | asset path, as in the list (`/vehicles/…`), entry `+0x18` |
| `u32 32`, 32 bytes | md5, lower-case hex (`%08x%08x%08x%08x` of entry `+0x00..+0x0c`) |
| `u32` | path hash, entry `+0x2c` (§4.1) |

No list name, pack name or byte offset is sent.

**Reply:** the fallback answer goes to the same reader as CDN data:
`CallbackAssetServerData` (0x1cd96fc) calls `ProcessAssetServerData`
(0x1cdbf08) whatever the request type. Nothing unwraps a BinaryBlob on that
path. So the reply is **the same stream as a pack range**: for each entry,
in the order sent, `u32 hash, u32 length, body` (§4.1: the body as stored,
`FMASZ1` + zlib or plain, md5 = the list md5), HTTP 200. A wrong first
hash gives `Didn't match its hash. Corrupt Sync?`.

Open: a piece of a file over 512 KB (request byte `+0x2` set) is read by
0x1cdb878, not 0x1cdbf08, and the POST carries no offset, so how the
fallback serves pieces is not known. Likely it is not meant to.

**What a fallback server needs** (proposed spec, not written):
1. Unwrap the body (checksum, mode 1, zlib); read `(path, md5, hash)`
   triples until the end.
2. Find each file by md5. For our own update files that is CC's store.
   For EA's files, an index `md5 → (list, offset, size)` built from the
   1,236 lists (the same for every GPU, §9.1), then the bytes read from
   the R2 pack with `Range`.
3. Answer 200 with `hash, length, body` per entry in request order. If
   any file is unknown, answer 404 (the game retries, then gives up as
   today).

Today the builds with part `fallback` (b46..b51,
`fallback=cdn-assets-01.example.org`) send this POST to devel's Caddy,
which routes `/assetman/*` to devel's `serve_assets.py` (not in this
repo; Caddyfile.prr3-r10). Whether it
answers in this format is unknown. With a working CDN the fallback is not
reached, so this matters only when R2 is down or a pack is missing.

## 11. When a single `.txt` is asked, and what can undo an update (2026-11-06)

**`.txt` vs `.bin`** (0x1cd6fd8..0x1cd70bc, 0x1cd7784..0x1cd79fc): the
game asks for `…/<name>/<md5>.txt` **only when the request's list name
ends in `.tmp`**, the temporary one-line list written after a 10449
answer (§3, `<cache>/<name>.tmp`). Then the md5 in the URL is the first
entry's md5 (the list's md5 from 10449), there is no `Range`, and the
`/<name>/` part is the list name without `.txt`. Every other request is
`<md5 of the list file>.bin` with `Range` (§9.3). So CC's `<file
md5>.txt` (one file, `cloudcell-test-server.md`) is never asked for a
normal file; only the list form `<list md5>.txt` is used.

**Can a later list put EA's file back?** In `LoadAssetList`, `w25` is
"this list is the update list" (its name equals AssetManager `+0x220`,
`asset_list_updates.txt`, 0x1cd3aa0..0x1cd3b1c). For each line whose path
is already in the asset map (0x1ce0ee8):

- loading the **update list**: if its md5 differs from the known one
  (0x1cdb468), the map entry is marked overridden (`+0x68` = 1, 0x1cd4184);
- loading **any other list**: a line whose path is marked overridden is
  skipped (0x1cd40c0..0x1cd40c4).

So once the update list has marked a path, a base, car or "Download All
Assets" list does not take EA's md5 for it again. Not traced: what happens
when another list is loaded before the update list in a session (the
mark is in memory only and set only for paths already in the map), and
what "Check for Asset Updates" loads first. Seen in game: Tom's b50
phone kept our `events.dat` over later starts (§4.1). An in-game test
of the two buttons (debug menu `Assets|Check for Asset Updates`, then
"Download All Assets") would settle it for #207.

## 12. Serving the screen songs as an asset update (#207, 2026-11-06)

Static, nothing tested in game. Recorded from the #207 research session;
the full plan and spec sketch are in #207.

- No `asset_list_*.txt` is in the repo, so which list names
  `audio/music/*.mp3`, the exact path spelling, md5 and sizes must come from
  a phone (command in #207, item 1).
- A served `/audio/music/…` file goes through the same path as `events.dat`
  (#292): list line, `.depot/<path>`, md5 check, `FMASZ1` unpack, cache md5.
  No audio-specific step was found. The path must be spelled exactly as in
  EA's list (case included): it is both the cache key and the djb2 hash input
  (§4.1).
- The server stores every body as `FMASZ1` + zlib; an MP3 hardly compresses,
  so a few hundred bytes are wasted. Harmless.
- Going back: a phone keeps a served file (it trusts its cache, §11), so the
  original must be served to it again. If EA's md5 is the md5 of the plain
  MP3, the originals could be served plain with EA's md5 to everyone, so only
  phones that opted in download anything. Needs a "store plain" rule in
  `AssetUpdate`; not built.

## 13. Startup-list files and `files/apk/res/` (#462, 2026-11-08)

Some files the game needs before any download are listed in
`asset_list_startup.txt` and shipped in `files/apk/res.zip`, which the game
unpacks to `files/apk/res/` at every start (fonts, `hbn`,
`gui/processed/LoadingScreen_Init.gui`, `asset_list_*.txt`). They are not in
`.depot/`. Tested in game (Tom, files copied by hand): **a copy in
`files/.depot/` under the same path wins over `apk/res/`**, for
`r3_symbols.ttf`, `r3_decals.ttf` (2026-11-07) and `LoadingScreen_Init.gui`
(2026-11-08), even for the first screen at start. The fonts are listed
compressed (`/r3_symbols.ttf 680bf1ac… 82896 126204`: list md5 ≠ file md5),
the Init layout plain. **A 10449 update delivers startup-list paths too**
(2026-11-08, A15, member 1000): served from `assets/` as
`/gui/processed/LoadingScreen_Init.gui`, `/r3_symbols.ttf` and
`/r3_decals.ttf`, the game wrote them into `.depot/` itself (owner the app)
and used them. Details:
[splash-screen.md](splash-screen.md).

## 14. Start-up download decision, restarts, progress (research 2026-11-09, #544)

Static, develified Android lib (md5 `0e8cc145…`), for #544: iOS i06 shows
EA's pack download popup from its second start, and once "relaunched to
the download screen" after idling on the menu. **seen** = instructions
read; **inferred** = from names and structure, not traced to the end.

**Summary:**
- the start-up check waits for the 10449 answer or its failure;
- the required set depends on `asset_packs.cfg`;
- lists already complete in the cache are dropped;
- 100 MB or more left means a consent popup, and consent is never saved;
- finished files are kept (fsync), so a list does not start over;
- the service's resume slot re-runs the check, which is the likely cause
  of "relaunched to the download screen";
- `skip-tutorial` writes nothing the service reads.

**iOS (i06-alpha, `b6de6581…`), first twins found:**
- `PreMenuDownload` (file offset 0x25c49b7) is referenced at 0x10072b528
  and 0x10072bc64, in the splash steps next to the `skip-tutorial` step
  0x10072bd98. That's the twin of Android splash step 12, 0x13ce5a0.
- `AssetDownloadService::OnAssetListsComplete` is referenced at 0x100679768,
  0x10067efc4 and 0x10067f290.
- `DL_MinSizeForDownloadConsent` is referenced at 0x100251dfc.

Everything below is Android only.

**CC v5.66 (no 10449 answer for iPhones):** an unanswered 10449 is read as
a failed update sync (§3: `ERROR! Assets Update sync failed!`, seen in
Tom's 2026-10-13 log before CC answered it). That clears `+0x89`, so the
start-up check below still runs. **inferred**

### 14.1 Objects

- `AssetDownloadService` (ADS) singleton = `[global 0x1fb2688] + 0x10518`
  (also GOT 0x1f6f230). Vtable 0x1e54550, listener sub-object at +0x28
  (vtable 0x1e54628). Constructor 0xbe2294. **seen**
- Slots: 2 `OnInitialise` 0xbe25dc, 3 `Update(dt ms)` 0xbe56a0, 5 0xbe7d00,
  6 0xbe7d50 (see Q3). **seen** (names of 5/6 inferred)
- AssetManager (AM) = `cloudcell->vfunc 0x90`, vtable 0x1f64470. Slots used:
  +0xa8 QueueAssetListDownload, +0x100(onWifi) remaining bytes (0x1cdb164),
  +0x140 IsListComplete (0x1cdb64c), +0x1a0 set paused `[+0x15d]`,
  +0x1a8 busy `[+0x240]`, +0x200 progress struct (`[+8]` total, `[+0x10]` done),
  +0xd8 load cache (0x1cd1440, returns `[+0xe1]`), +0xe0 load list,
  +0xe8 purge (0x1cdad30). **seen**

### 14.2 Q1. What opens the download popup at start-up

Call chain (all **seen**):

1. `OnInitialise` 0xbe25dc queues init tasks on a progressive queue (+0xa0):
   `InitialisationBegin` → lambda `$_0` 0xbeea70 (screen size, `+0x8c=0`) →
   0xbe275c: if AM `+0xd8` (load `asset_list_base.txtCache.txt`, 0x1cd1440)
   reports `+0xe1` (cache header version ≠ the client number, see below),
   add `GetAssetLists` 0xbf0f1c / `ProcessAssetLists` 0xbf1078 /
   `PurgeAssets` 0xbf1300 → `InitialisationEnd` → lambda `$_1` 0xbeec34:
   `+0x89 = 0`, `QueueAssetsUpdateSync(0)` 0xbe7e18.
2. `QueueAssetsUpdateSync` 0xbe7e18: unless AM busy or a min interval
   (`+0x100`) has not passed, sets `+0x89 = 1` and sends subsync 10449/2448.
   The reply handlers (0xbed730 "Already up to date", 0xbed87c "No updates
   found", 0xbedaec "Update Sync failed", 0xbea8dc for the update list) set
   `+0x89 = 0`.
3. `Update` 0xbe56a0, block at 0xbe5b48: when `+0x8a == 0`, `+0x89 == 0` and
   AM not busy → `StartInitialDownload` 0xbe64f4, then 0xbe6914, then
   `+0x8a = 1`. **So the start-up check waits for the 10449 answer (or its
   failure).**
4. `StartInitialDownload` 0xbe64f4: needs byte 0x1f81648 (=1 in `.data`) and
   feature 38. Group name `InitialDownload` (0xbe9c50, also resets consent
   `+0x114 = +0x11d*2`, i.e. 0). If feature 50: queue `asset_list_updates.txt`.
   Then the list set:
   - `asset_packs.cfg` (read only, 0xbe6730, 1 byte, feature 49; nothing in
     the lib writes it, so it is shipped data) == `"T"` → `+0x11a = 1` →
     **packs mode**: `RequiredLists(vec, 1)` 0xbe86a4;
   - otherwise (or `+0x11b`, no writer found) → **all mode** 0xbe2fa8:
     every `asset_list_*.txt` in the list directory (0xbe2954, skips
     `Cache.txt`, `asset_list_updates`, `asset_list_ads`, low/high track
     variants) + quest lists (0xbe2df8) + LTS lists (0xbe350c) from career
     data.
   - Both pass through 0xbe37d0: drop every list for which AM `+0x140`
     (0x1cdb64c → `LoadAssetList` 0x1cd3a54) says *all entries present in the
     cache*. The rest are queued (0xbe9fd8 → 0xbe9e28: name pushed on
     `+0xd8`, AM `QueueAssetListDownload`).
   - Free-space check (needed + 100 MB) → `+0x119`; else the
     "Insufficient space" popup (0xbe7998/0xbe6f2c).
5. Consent, in `Update` and 0xbe6914 (**seen**): while AM progress `[+8] >
   [+0x10]` (bytes outstanding) and consent `+0x114 == 0`:
   remaining < 100 MB (0x6400000) → `ConsentToDownload(1,0)` 0xbe5d30
   automatically; otherwise `ShowConsentMessage` 0xbe5eb4 (also every 15 s,
   timer `+0x10c`). With a front end it shows the in-game popup (0xcd80c0);
   without one a native message (Download / Exit / network settings).
   **274 MB and 661 MB are both over 100 MB, so both builds must ask.**
6. When `+0xd8` is empty: `OnAssetListsComplete` (string 0x462190) →
   0xbe6b90 → 0xbea53c / 0xbec410 (telemetry, error popups).

**Required lists (packs mode, 0xbe86a4, seen):** `asset_list_base`,
`track_common`, `track_data_common`, `vehicle_common/data/shaders`,
`audio_base`, `audio`, quest lists (`quests_v2`, `locked`,
`stage_backgrounds`, `flashback`, `quests_crew`, `rookie_rc/ms_*`,
`unleash_the_beast`, `raceday`, `trackday`, `clubday`, `f1_academy`,
`supergroup_motorsports`, `flashback_cd_buggati_divo`), LTS lists
(`weekly_time_trial`, `rookie_*`, `common`), `gui_assets_core`, `menu`,
`vector_images`, `vehicle_wheels`, `vehicle_decals`, tracks laguna_seca and
brands_hatch (0xbe3b70), `vehicle_2021_porsche_911_gt3`,
`vehicle_2000_nissan_silvias15`, stream group `STREAM_GROUP_FORMULA_1`
(0xbe4444/0xbe46b4), and the tutorial quest's tracks/cars (0x9a494c →
quest from 0x9a485c, F1Academy). The only argument is `w2` (1 initial,
0 pre-menu), which picks one of two near-identical branches.

**The screen does NOT show when:** every list of that set is complete in the
cache list (the cache is trusted, not the disk), or remaining < 100 MB
(auto-consent), or consent was given this session. **Consent is not saved**:
`+0x114` is zeroed by the constructor and by every group start (0xbe9c50).
No saved "initial download done" flag was found in the service. **seen**

**Cache header** (0x1cd1440, seen): u32 magic 0xa4f6f39d, u32 4, then a line
compared with `"%d"` of `[[cloudcell]+0x38]+4` (the 7469 in the analysis
note). Mismatch → `AM+0xe1 = 1` → purge task: deletes file and cache entry
for every cache entry no on-disk list references (`+0x69 == 0`), then
rewrites the cache (0x1cd64b4). Lines are still loaded on mismatch.

### 14.3 Q2. Tutorial state

- `RequiredLists` and 0x9a494c read **no tutorial state** (seen); the
  tutorial quest's lists are always in the set.
- The skip path (0xa69ff4) writes nothing the service reads: no ADS field,
  no `asset_packs.cfg`. **seen** (by the absence of any reference)
- What the tutorial does change is **when** a front end exists. Splash
  (0x13ce4c4, jump table 0x521586) step 11 = tutorial decision 0x13cead0,
  step 12 = **`PreMenuDownload`** 0x13ce5a0. Step 12 runs only if
  `Character+0xfb5` = `m_bHasSyncedSaveOnFreshInstall` (saved, serializer
  0x1530cdc; getter 0x152c380, setter 0x152c388) is 1. Then it builds
  `RequiredLists(vec, 0)` + the tutorial quest's first event + series
  `SERIES_TITLE_F1ACADEMY` and `F_1_EXHIBITION_SERIES_TITLE` (0xbe4df0) +
  active LTS lists (0xc41df4 → 0xbe350c), filters complete ones (0xbe37d0),
  and, if any remain, starts group `PreMenuDownload`, queues them, sets
  `ADS+0x11c = 1`. **seen**
- Setters of that flag (seen): `RookieChampionshipManager::LoadOffbo…`
  lambda 0x1386930 (onboarding), `ProfileLoadSaveScreen::
  LoadDownloadedMemberGameSave` 0xe99768 ("Load from Cloud Successful"),
  `CloudSaveListAsynchronous::checkForBetterSave` and CC_Helpers save
  paths (0xccd97c, 0xccdef4, 0xccebe4). Never cleared (only the Character
  constructor 0xd25a60 zeroes it). So: once a cloud save is loaded, or the
  onboarding passes that point, **every later start** checks the pre-menu
  set. The skip-tutorial patch bypasses the onboarding setter but not the
  cloud-save ones. **inferred** from the setters' owners.
- Race loading (`game_UpdateLevelLoading` 0xb05810, seen) has its own states
  `download_track`, `download_menu` (`asset_list_menu.txt`),
  `download_tutorial` (`asset_list_Tutorial.txt`, track `tutorial-noon`),
  `download_cars`, group `LevelLoading`. With the tutorial, the first front
  end only appears after the Startup Race; the consent box needs a front end
  for the in-game popup (else a native message). This fits i04 asking after
  the GT3 race. **inferred**

### 14.4 Q3. Restart / reload paths

No process restart was found in the service. What exists (seen):

- **In-process "restart" = splash step 8.** `0x13cf188` (show
  `LoadingScreen_Firemint.xml`) + `0x13b6000(global, 2)` +
  `0x13cda00(splash, 8)`. From step 8 the splash runs again through step 11
  (tutorial) and step 12 (`PreMenuDownload`). Callers:
  - `SettingsMenu` 0x1518118, the OK of `GAMETEXT_DOWNLOAD_RESTART_APP`
    (0x1517f50), shown after a `Settings_DownloadAll` run when
    `ADS+0x104` (bytes were downloaded this run) is set. This is "Real
    Racing 3 will now restart to load your newly downloaded assets" (key
    **inferred**; the text is in gametext);
  - `GuiEvent_ExitToMenu` 0x10e9324, `GuiEvent_QuitRace` 0x10e9480,
    `GameMode` end 0xf15284/0xf15358: **every return from a race**;
  - erase data 0x10a850c, save restore 0x13a5500, debug CC-server change
    0xe3b43c;
  - **resume**: the Android resume handler 0x12af358 ("RESUME SYSTEM
    START", ndActivity.cpp) calls 0x140578c: if feature 80 **and** game
    state `+0x1c0 == 1` **and** load state `+0x1b38 >= 34` → splash step 8.
    Feature 80 is off in normal play (analysis/tutorial.md list), so this
    should not fire.
- **Service resume (slot 6, 0xbe7d50)**: clears `AndroidAssetManagerService
  +0x29` (slot 5 0xbe7d00 sets it; so 5/6 = suspend/resume, **inferred**),
  then if `+0x8b` (a download run finished, set in 0xbea53c) **and** `+0x98`
  (initial group was started) → `+0x8a = +0x8b = 0`, `+0x8d = +0x8e = 0`.
  Next `Update` re-runs `StartInitialDownload`: the required set is checked
  again and, if anything is missing and ≥ 100 MB, the consent popup comes
  back. **seen** (instructions), trigger **inferred**.
- 0xbedc14 also restarts `StartInitialDownload` (clears `+0x8b/+0x8d`), but
  no caller or data reference to it was found (dead, or called through a
  pointer this scan misses).
- Start-up download errors with no front end: 0xbebc1c native box
  Retry / Exit; Exit → 0x12ac2b4 "Shutting game down due to download
  error." → 0x12b891c (app shutdown). Not a relaunch.
- `DownloadReminder` 0xbedd10 only schedules a local notification
  (`GAMETEXT_ASSET_DOWNLOAD_REMINDER`).

### 14.5 Q4. Progress across restarts

- Each finished file is md5-checked and **appended to the open cache file**
  (`m_fpCache` = AM+0x1d0), then fflush + fsync (ProcessAssetServerFile
  0x1cdc7ac, ~0x1cdcf40). StartListDownload 0x1cd5770 rewrites the cache from
  memory and keeps it open (0x1cd64b4 with 1). **seen**
- So finished files survive a restart; the next start's
  `IsListComplete` only counts what is missing. A list does not start over.
  A file in flight (`.ast`, 512 KB pieces) is not resumed: no code reading
  an old `.ast` back was found. **inferred**

### 14.6 Most likely explanations

**(a) Popup on i06's second start.** Two candidates, both from code:
1. `m_bHasSyncedSaveOnFreshInstall` got set in session 1 (a cloud save from
   the PRR server was loaded: ProfileLoadSaveScreen / checkForBetterSave),
   so from the 2nd start splash step 12 runs `PreMenuDownload` for the
   base set + F1Academy + F1 exhibition series + active LTS lists; anything
   the sideload lacks (≥ 100 MB) asks.
2. Session 1 never reached the check: `StartInitialDownload` waits for the
   10449 reply (`+0x89`), and a session where that never cleared does not
   ask. Session 2 got an answer (or a failure) and asked.
   Less likely: the list set grew after session 1 (all mode reads every
   `asset_list_*.txt` on disk plus quest/LTS lists from server data).
   Not established: which mode iOS is in (`asset_packs.cfg` = "T"?), and
   what the 274 MB are. An iOS log with `AssetDownloadService::
   QueueAssetsUpdateSync`, `Asset Update Complete`/`Update Sync failed`,
   `CC: AssetManager::StartListDownload() : Downloading %s` and
   `OnAssetListsComplete` names the lists.

**(b) "Relaunched to the download screen" after idling on the menu.** Most
likely the app was suspended (screen lock) and resumed: service slot 6
resets `+0x8a/+0x8b`, the initial check runs again and the consent popup
appears. A real splash restart on resume needs feature 80 (off). A splash
restart also happens on every race exit and after a Download-All. Not
established: whether iOS calls slot 6 on resume (the iOS lifecycle code is
not in this lib).

### 14.7 iOS functions to check next

Find each twin by the same strings/constants in the iOS binary (xref the
string, then compare the call shape):

| Android | What | How to find on iOS |
|---|---|---|
| 0xbe56a0 | ADS::Update | xref `AssetDownloadService::OnAssetListsComplete`, `ERROR: Asset sync timeout!`; const 0x6400000, 0x3a98 |
| 0xbe64f4 | StartInitialDownload | xref `InitialDownload` and `asset_packs.cfg` (`cmp w8,#0x54`) |
| 0xbe86a4 | RequiredLists | xref `asset_list_vehicle_2000_nissan_silvias15.txt` |
| 0xbe2fa8 | all-lists set | xref `asset_list_lts_`, `asset_list_quest_` near `asset_list_` |
| 0xbe7d50 | ADS slot 6 (resume) | ADS vtable slot 6; body `strh wzr,[x0,#0x8a]` after checking 0x8b/0x98 |
| 0xbe7e18 | QueueAssetsUpdateSync | xref `AssetDownloadService::QueueAssetsUpdateSync`, `mov w1,#0x28d1` |
| 0x13ce5a0 | splash step 12 PreMenuDownload | xref `PreMenuDownload` (2 refs), `SERIES_TITLE_F1ACADEMY` |
| 0x152c380/0x152c388 | m_bHasSyncedSaveOnFreshInstall get/set | serializer xref `m_bHasSyncedSaveOnFreshInstall`, field offset |
| 0x140578c | resume → splash step 8 | feature 0x50 check, `cmp …,#0x22`, `mov w1,#0x7d0` |
| 0x1cd1440 | cache load + version line | xref `/asset_list_base.txtCache.txt`, magic 0xa4f6f39d |
| 0x1518118 / 0x1517f50 | Download-All restart | xref `GAMETEXT_DOWNLOAD_RESTART_APP`, `LoadingScreen_Firemint.xml` |

Also worth checking in iOS data: whether `asset_packs.cfg` exists and holds
`T`; the first line of the sideloaded `asset_list_base.txtCache.txt` against
the iOS client number (if they differ, the first iOS start purges
unreferenced entries and rewrites the cache).

Not covered: the Java side, the iOS app lifecycle code, the exact game-mode
features on iOS, 0xc41df4 in detail, and what `+0x1b38 >= 34` means beyond
"late level-loading state".

## Open questions

1. ~~What the pack `.bin` contains~~: answered in §4.1 (2026-11-03).
   ~~When a `.txt` is asked instead~~: only for the `.tmp` list after a
   10449 answer (§11). ~~Why 4 MB for the Audi pack~~: a Mali phone takes
   only the `.etc` and non-texture entries, about 4.3 MiB (§9.1).
2. Which list name and md5 EA's server sent in the 10449 reply.
   `asset_packs.cfg` format.
3. ~~`assetManDownloadPackHash.php` body and reply~~: §10 (static, not
   tested). Still open: pieces of files over 512 KB.
4. TLS checks in the Java `HttpRequest` (no longer blocking: Cloudflare's
   certificate is trusted).
5. Where downloaded files land (`.depot/` or a separate cache), and
   whether they replace pre-installed files (also asked in
   [gametext.md](gametext.md)).
6. ~~How the game picks `.etc` over `.atc` entries on a Mali phone~~:
   the best format the GPU driver reports, in the order PVRTC, ATC, DXT,
   ETC1 (§9.2).
7. Whether "Check for Asset Updates" or "Download All Assets" can put
   EA's file back over one from our 10449 update (§11; in-game test).
8. iOS (#544): whether the iOS app calls the service's resume slot (§14),
   whether iOS ships `asset_packs.cfg` = `T`, and which lists make up
   i06's 274 MB.
