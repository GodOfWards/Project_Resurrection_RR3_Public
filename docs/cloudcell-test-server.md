# Cloudcell test server on the phone (summary)

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status: working (2026-10-14).** With build **b21** and
`rr3_cc_server.py --answer` running in Termux, the Time Trial leaderboards
show your own real best times, and the "PLEASE LOG IN" pop-up is gone.
Confirmed in game (Mount Panorama, Le Mans). Detailed version:
[details/cloudcell-test-server-details.md](details/cloudcell-test-server-details.md);
request and reply format:
[details/cloudcell-sync-format.md](details/cloudcell-sync-format.md).
Background: [multiplayer.md](multiplayer.md).

## What it does

The game sends its leaderboard requests and race results (and every other
Cloudcell "sync") to EA's Cloudcell servers, which no longer answer. The
library patch from `tools/rr3_cc_local.py` sends them to
`http://127.0.0.1:8080/CC_Sync.php` instead, where `tools/rr3_cc_server.py`
runs in Termux on the same phone (with `--port 8080`: since v7.01 the server
defaults to 62002, the port `rr3_repoint.py` writes):

- it accepts the race results the game uploads after every race, and keeps
  your best Time Trial time per event in `tools/data/rr3-leaderboard.json`
  (next to the script);
- it answers the leaderboard of an event with those times (your row shows
  your name, `[tag]`, car, PR, time and rank);
- it answers every other sync "unavailable", as the dead servers do
  today; with `--save` it also keeps a copy of every request in
  `tools/logs` (off by default since server v5.1: requests hold the
  phone's ids).
- since v5.1 it refuses requests no game sends (bodies over 1 MB; syncs over 8 MB from v5.40, wrong
  wrapper layers, packed data over 4 MB) and does not store a Time Trial
  result with an impossible car id or PR (issue #143); see
  [details](details/cloudcell-test-server-details.md), "Limits".
- since v5.5 it keeps nothing for Debug Race Selector races (event 18130,
  shared by every track and car; issue #153): their results and ghosts
  are accepted and dropped, and older 18130 entries are not shown. Each
  phone keeps its own bests per track and car
  ([race-selector-times.md](race-selector-times.md)); see
  [details](details/cloudcell-test-server-details.md), "Race Selector".


`tools/rr3_login_popup.py` removes the "PLEASE LOG IN" pop-up that opens
with the first leaderboard after each start. Android only lets the game use
plain `http://` if the APK allows it; the develified config already allows
`127.0.0.1`, and the build also replaces it with one from
`tools/rr3_cleartext.py` that allows any host.

Builds: **b21** = b18 + server address patch + no log-in pop-up (use this);
b20 = the same without the pop-up patch; b19 failed. **b22** (untested) =
b21 with the full debug menu (every category) instead of b18's debug menu
limited, AI Skill not kept; **b23** (untested) = full debug menu (all but
the Sales category) with AI Skill kept in `debug_menu_settings.dat`. For
b23 use `LIB=libRealRacing3-b23-full-menu-settings-cc-local.so.gz` and
`APK=rr3-b23.apk` in step 2 (b22 likewise). Saves are not touched.

Only your own phone's times are shown: the server runs on the phone, so
there is no one else's time to compare with. Sharing a leaderboard needs
the same server on a machine other players can reach (with `--host`), which
is not done yet.

## Steps

1. Back up the save ([commands.md](commands.md) template 3).
2. Put `libRealRacing3-b21-login-popup-off.so.gz` in Download and the repo
   tools in `~/rr3/tools/` (and `tables/builds.csv` in `~/rr3/tables/`).
   Build the APK (template 1 of [commands.md](commands.md) plus the
   `rr3_cleartext.py` lines):
   ```sh
   LIB=libRealRacing3-b21-login-popup-off.so.gz
   APK=rr3-b21.apk
   mkdir -p ~/rr3-apk/lib/arm64-v8a && cd ~/rr3-apk
   gunzip -c ~/storage/downloads/$LIB > lib/arm64-v8a/libRealRacing3.so
   python3 ~/rr3/tools/rr3_build.py id lib/arm64-v8a/libRealRacing3.so
   cp ~/storage/downloads/develified.apk game.apk
   python3 ~/rr3/tools/rr3_cleartext.py make .
   zip -d game.apk 'META-INF/MANIFEST.MF' 'META-INF/*.SF' 'META-INF/*.RSA' 'META-INF/*.EC'
   zip -0 game.apk lib/arm64-v8a/libRealRacing3.so
   zip game.apk res/xml/network_security_config.xml res/xml/network_security_config_ad_tech.xml
   zipalign -p -f 4 game.apk aligned.apk
   apksigner sign --key key.pk8 --cert cert.pem --out $APK aligned.apk
   python3 ~/rr3/tools/rr3_build.py id $APK
   cp $APK ~/storage/downloads/
   ```
   Both `id` lines should say b21. Install `rr3-b21.apk` with template 2.
3. Start the server in Termux the first time with `--skip-queued`:
   ```sh
   termux-wake-lock
   python ~/rr3/tools/rr3_cc_server.py --port 8080 --answer --name YOURNAME --skip-queued
   ```
   Open the game. Termux prints one line per request; one of the first says
   `skipped N queued result(s)`. These are results the game kept since the
   servers closed (they can be older than your current best times), so they
   are accepted but not stored.
4. From then on, start it without `--skip-queued`:
   ```sh
   python ~/rr3/tools/rr3_cc_server.py --port 8080 --answer --name YOURNAME
   ```
   Finish a Time Trial: a line says `stored 1 new best time(s)` and the
   leaderboard shows your time at rank 1. An event with no stored time
   shows 5 test drivers instead.

Options: `--name` is the name shown for every player not in `--names`
(without it: `Racer` + the last 4 characters of the player key);
`--names FILE` gives names per player for a shared server
([community-leaderboard-server.md](community-leaderboard-server.md));
players on a library with `rr3_username.py` set their own name in game, kept
in `--usernames FILE` ([leaderboard-username.md](leaderboard-username.md));
`--save` keeps a copy of every request in `tools/logs` (off by default
since v5.1; `--no-save` is still accepted and changes nothing); `--tag PRR` (default) is the team
tag shown as `[PRR]`;
`--rivals` is accepted and ignored since v5.30 (the five test drivers are
gone: an event with no times shows no rows); `--times FILE`
moves the times file; `--members FILE` moves the file with each player's
member id (default `tools/data/rr3-members.json`; ids from 1000, never
reused; [community-leaderboard-server.md](community-leaderboard-server.md)
section 3). On the first start with `--answer` the server creates
`server.key` next to the script: the secret that turns each phone's id into
its player key. Keep it private and back it up; with a new key every player
starts over (new member id, no times or ghosts). `--server-key FILE` moves
it. With a member id the game no longer finds Time Trial ghosts
saved before (they were saved under member 1); the ghost and live delta
start over at your next best. Leave Termux running while you play; stop with
Ctrl+C.

Tools to look inside the saved requests (start the server with `--save`):
```sh
python ~/rr3/tools/rr3_cc_blob.py show ~/rr3/tools/logs/*.bin      # subsyncs in each request
python ~/rr3/tools/rr3_cc_blob.py history ~/rr3/tools/logs/*.bin   # Time Trial results uploaded
```

If the leaderboard stays empty and Termux prints nothing, save a log with
`./rish -c 'logcat -d' | grep -E "CC Trace|CCJ"` and check for
`Cleartext HTTP traffic ... not permitted`.

## Server on a PC instead of the phone

The same server runs on a PC (Windows, Linux or macOS, Python 3, no extra
packages), so it does not need Termux running on the phone. Not tested in
game yet.

1. On the PC, install Python 3 (Windows: python.org, tick "Add python.exe
   to PATH"), put `rr3_cc_server.py` and `rr3_cc_blob.py` in one folder and
   start it there:
   ```sh
   python rr3_cc_server.py --port 8080 --answer --name YOURNAME --bind 0.0.0.0 --skip-queued
   ```
   The server keeps its files in that folder (`server.key`, `data/`,
   `logs/` with `--save`). `--bind 0.0.0.0` lets other devices reach it (the default only accepts
   the same device). Windows asks whether Python may use the network: allow
   **Private networks**. Find the PC's address on the home network
   (Windows: `ipconfig`, line `IPv4 Address`, for example
   `192.168.1.50`). Give the PC a fixed address in the router (DHCP
   reservation) so it does not change.
2. Check from the phone's browser: `http://192.168.1.50:8080/` should
   print one line in the PC's window (the browser shows an empty page).
3. Point the game at the PC: patch your current library (for example b23)
   with the PC's address and build the APK as in step 2 above, including
   the `rr3_cleartext.py` lines (the develified config only allows plain http to
   `127.0.0.1`):
   ```sh
   cd ~/rr3-apk
   gunzip -c ~/storage/downloads/libRealRacing3-b23-full-menu-settings-cc-local.so.gz > in.so
   python3 ~/rr3/tools/rr3_cc_local.py patch in.so lib/arm64-v8a/libRealRacing3.so --host 192.168.1.50 --port 8080
   ```
   then continue from `cp ~/storage/downloads/develified.apk game.apk`.
   Register the new library with `rr3_build.py add` so `id` knows it.

These steps need the phone and PC on the same Wi-Fi.

### Over the internet

Three ways; only Tailscale is tested (build b24, 2026-10-15):

- **Tailscale (easiest, for your own test; confirmed with b24).** Install Tailscale on the PC
  and the phone, signed in to the same account. Use the PC's Tailscale
  address (starts with `100.`) instead of `192.168.1.50` in steps 2 and 3.
  It works on mobile data, needs no router change and encrypts the
  traffic. Tailscale must be on on the phone while playing, and other
  players would have to join your tailnet.
- **Port forward + dynamic DNS.** Forward TCP 8080 on the router to the
  PC and use a free dynamic DNS name of at most 23 characters (for example
  `name.duckdns.org`) as `--host`. Does not work behind CGNAT (the router's
  WAN address differs from what whatismyip shows). Plain http then sends
  the phone's ids unencrypted over the internet.
- **Cloudflare Tunnel with your own domain.** Gives real https on port 443
  (`--port 443`, no `rr3_cleartext.py` lines needed). Needs a domain you
  own; the free `trycloudflare.com` names are longer than 23 characters.

See [community-leaderboard-server.md](community-leaderboard-server.md) for
what a shared server needs.

## Asset downloads (part cdn, issue #167)

The game downloads extra assets (cars, tracks, events) from a CDN,
`firemonkeys.akamaized.net`, which is gone. Part `cdn` points it at
another host:

```sh
python3 tools/rr3_cc_local.py patch in.so out.so --parts sync,cdn \
    --host servers.example.org --port 62002 --cdn-host cdn-assets-01.example.org
```

- `--cdn-host` must be **exactly 25 characters**, like the string it
  replaces. A shorter host is refused, because the game would keep NUL
  bytes in it. **No port in it**: the lib adds `:443` after the host, so
  `servers.example.org:00443` (b38, b39) gave a URL with two ports and
  every download failed (tested 2026-10-26). Use a 25-character DNS name
  (b42: `cdn-assets-01.example.org`, devel's), or pad a shorter one with
  userinfo, `xx@name.example.net` (b41).
- The request is https (the domain keeps port 443), so the server needs a
  certificate Android trusts for that host. Behind Cloudflare that is
  Cloudflare's own, at no cost (b42).
- Missing files download without the update check. The update check
  itself (new or changed packs) is subsync 10449 to the sync server
  (`--host`); `rr3_cc_server.py` does not answer it yet.
- `--parts cdn` alone changes only the CDN host and keeps the sync patch a
  library already has.

**Works** (b42, 2026-10-27): `--cdn-host cdn-assets-01.example.org`,
devel's Cloudflare name (Cloudflare forwards to his asset server, so
Cloudflare's certificate is the one the phone sees).
Without WireGuard, a missing car pack downloaded and the
game restarted to load it. What the game asks and when: [analysis/asset-download.md](../analysis/asset-download.md).
Since 2026-10-28 that name redirects to `rr3-assets.example.org`, static
storage behind Cloudflare (server-box.md; build gate for
downloads: #248).

### Asset fallback (part fallback, issue #167)

When a CDN download fails, the game tries Cloudcell's asset server,
`0037-assets.cloudcell.com` (gone), with
`POST /assetman/assetManDownloadPackHash.php`. Part `fallback` points
that host at ours:

```sh
python3 tools/rr3_cc_local.py patch in.so out.so --parts sync,cdn,fallback \
    --host servers.example.org --port 62002 --cdn-host cdn-assets-01.example.org \
    --fallback-host cdn-assets-01.example.org
```

- `--fallback-host` follows the same rules as `--cdn-host`: **exactly 25
  characters, no port**, https on 443.
- Only the asset fallback moves; sync, multiplayer and the other
  `cloudcell.com` hosts are not touched.
- The server has to answer that POST (body: a zlib BinaryBlob of
  `path, md5, hash` per file; reply: the same `hash, length, body` stream
  as a pack range; [asset-download.md](../analysis/asset-download.md) §10,
  static only). A plain file store cannot. CC does not answer it. A
  working CDN means the fallback is not used.
- **Not tested in game.**

### https on our port (part https, issue #1015)

Every Cloudcell request uses https only on port 443, so with
`--port 62002` sync and `/time` go out as plain http. Part `https` makes
**every port but 80** https:

```sh
python3 tools/rr3_cc_local.py patch in.so out.so --parts sync,cdn,fallback,https \
    --host servers.example.org --port 62002 --cdn-host cdn-assets-01.example.org \
    --fallback-host cdn-assets-01.example.org
```

- Sync and `/time` then go to `https://servers.example.org:62002/`. Asset
  packs stay https on 443; the one port-80 request (an asset list on EA's
  dead host) stays http.
- **The server must answer TLS on that port**, with a certificate the
  APK's network config trusts (our own CA, `rr3_ca.py`, and
  `rr3_cleartext.py` v2; [analysis/cc-https.md](../analysis/cc-https.md)).
  Today's CC (plain http) can't, so a build with this part can't sync
  until CC serves https.
- **Not in the default parts:** a test server on the phone
  (`127.0.0.1:8080`) would need TLS too.
- `check` shows `https: patched`; `rr3_build.py patches` lists it as
  `+https` at the end of `cc-local=…`.
- **Not tested in game.**

## Asset updates (v5.31, `--asset-update DIR`, issue #292)

Sends changed game files to every phone without a new build, through the
game's own update check. **Works in game** with v5.32 (Tom, b48,
2026-11-03: our `events.dat` downloaded and the WTT showed).

- Put the files under DIR with their game path: `DIR/data/events.dat.nct`
  is offered as `/data/events.dat.nct`. They are read again when they
  change (the next phone start picks up the new md5).
  - Since CC v7.11 (#1413), CC builds the sets once at start. After that,
    an `asset-scan` thread looks at the folders once a second and
    rebuilds a changed set outside the server lock.
  - Before, the asset GETs and update checks did this while holding the
    lock, so a rebuild (zlib level 9 of every file) kept every phone
    waiting.
- The server answers the update check (subsync 10449) with
  `asset_list_updates.txt` and the list's md5. A phone whose copy differs
  downloads the list and a pack from **its CDN host**, so that host must
  send `/rr3/live/asset_list_updates*` to this server. On devel's box that
  is one Caddy route on `:60205` to `localhost:62002` (devel's to add,
  placed before the `/rr3/live/*` redirect to R2).
- Served: `<list md5>.txt` (the list), `<list md5>.bin` (the pack),
  `<file md5>.txt` (one file), each after the 8-byte header the game
  checks (v5.32; v5.31 sent the bare list and the game refused it), with
  `Range`. Files are sent as `FMASZ1` +
  zlib. Pack format: [analysis/asset-download.md](../analysis/asset-download.md) §4.1.
- An empty or missing DIR: no answer, as before v5.31.
- Weekly Time Trial schedule made for this: [weekly-time-trial.md](weekly-time-trial.md).
- **Slow phones (v6.08):** before v6.08 a phone slower than about 200 KB/s
  never got the whole pack. The 60 s request deadline also ran while the
  answer was being written, and the answer went out in one `sendall()`,
  whose 30 s socket timeout covers the whole send (Python 3.5+). The
  phone retried and failed every time; Caddy logged `reading from
  backend: unexpected EOF`. Box test (2026-11-14): 200 KB/s through Caddy
  ended at 11.4 MB, curl exit 18. Since v6.08 the deadline stops once the
  request is in, and answers go out in 64 KB pieces with 30 s each.
- **Pauses and cut log (v6.20, #846):** finished pack sends take 2–3 min
  on the box (about 120–160 KB/s per phone), and a phone that stopped
  reading for 30 s (mobile network, app in the background) lost the whole
  answer with no line in `cc.log`; a phone that fetches the pack whole
  (no `Range`) then started again from 0 and could loop for hours. Since
  v6.20 an asset answer's 64 KB pieces get 120 s each (`ASSET_PIECE_S`);
  a reader gone for longer is still dropped. Every cut asset answer logs
  `GET <path> cut after N of M bytes, T ms (<error>)`, every finished
  `.bin` answer `GET <path> sent M bytes in T ms`. Count cuts with
  `grep -a ' cut after ' cc.log`.
- **Pack from R2 (v6.23, #857):** the pack went out over devel's home
  upload (about 4.2 MB/s for everyone), so every set change sent every
  phone back for 21 MB at 2–3 min each. Two flags move it to R2 (Cloudflare
  storage, where car and track packs already are):
  - `--asset-packs DIR`: every pack CC builds is also written to
    `DIR/<list md5>.bin`, once (the exact bytes to upload).
  - `--asset-r2 FILE`: list md5s whose pack is on R2, one per line (`#`
    comments), read again when it changes. A GET of such a pack (with or
    without `Range`) gets `302` to `--asset-r2-url` + `/<md5>.bin` (default
    `https://cdn-assets-01.example.org//rr3/live/prr_updates`, devel's
    `serve_assets.py`, which redirects to a presigned R2 link as for car
    packs); the log line ends `-> 302 r2`. A pack not listed is sent by CC
    as before, so a set change never breaks downloads; a listed old pack
    keeps working after a set change. The list (`.txt`) and single files
    stay on CC.
  - **Per set change:** CC writes the new pack; copy it to R2 with devel's
    rclone remote (`r2:` already holds the bucket `rr3`; destination
    `r2:rr3/live/prr_updates/`, `--s3-no-check-bucket`; lessons in issue
    #438), check it through the public route
    (`curl -sL -r 0-1023 -o /dev/null -w '%{http_code}' https://…//rr3/live/prr_updates/<md5>.bin`
    gives `206`), then add the md5 to the `--asset-r2` file. Undo: remove
    the line (CC sends the pack again at once).
  - Not tested in game: that the game follows CC's 302 and then devel's
    (two redirects) on the update pack. Try it on the tester set first
    (list only the tester set's md5).

### Tester set (v5.35, `--asset-test DIR --asset-testers FILE`, issue #311)

A second set of files for some players only, to try game files on
testers before everyone gets them.

- `--asset-test DIR`: built like `--asset-update`. `--asset-testers FILE`:
  member ids, one per line (`#` comments), read again when it changes.
- **Build labels (v6.50, #1082):** a line can also be a build label such as
  `PRR b61-stable` (the build allowlist's format, `PRR [bi]NN-alpha|beta|stable`).
  Every phone reporting that label gets the test set, so a whole dev-team
  build can test without listing each member id. A phone gets the test set
  when its member id **or** its label is listed; any other line is ignored
  and logged once when the file is read (`asset testers FILE: ignored ...`).
  Log: `asset update test (build PRR b61-stable) <md5>`. iPhones: a listed
  id or label wins over the iOS set, as before.
- **Remove a label line before that build goes public.** The public build
  reports the same label, so every player on it would get the tester set.
  Label lines are for unreleased builds only. The label is self-reported:
  a patched lib could claim it (accepted, the test files aren't secret).
- A listed member's update check gets the test list (log:
  `asset update test <md5>`); everyone else gets `--asset-update`'s, or
  nothing if there is none. Both sets are served (told apart by md5).
- The test DIR **replaces** the normal set for testers: put every file they
  should have in it (e.g. the WTT `events.dat` too).
- First use: the LTS / Seasons / Featured quest files of
  [limited-time-series.md](limited-time-series.md) (no lib patch).
- **Tested in game 2026-11-04** (#259, member 1000 on b50: the log shows
  `asset update test <md5>`, the 18 MB pack downloads, the three files
  match). A tester taken off the list keeps the files it
  already downloaded (the phone trusts its cache, asset-download.md §4);
  only a later list naming the same file with another md5 replaces it.

## Server time (sync v2, issue #197)

The game asks Cloudcell for the real time with `GET /time` and reads it
from the reply header `X-Request-Start` (Unix time in seconds). Until
`rr3_cc_local.py` sync v2 that request still went to `https://HOST:443/time`
and got no answer, so the online multiplayer cards stayed frozen unless
the debug menu's Time > Override Server Time was on.

- **Lib:** `rr3_cc_local.py` part `sync` v2 (the default) also sends
  `/time` to `--host` / `--port`, plain http like the syncs.
  `--sync-version 1` writes the old part (b20..b42).
- **Server:** `rr3_cc_server.py` v5.14 answers `GET /time` with 200 and
  `X-Request-Start: <its Unix time>`. Keep the server's clock right: that
  time decides which limited-time events are live. Devel's server on
  `servers.example.org:62002` needs the same answer.

In every build since b43; devel's box answers `/time` (#197 closed). Still
to check (#259, rotations): with Override Server Time OFF the online
multiplayer cards count down and agree on two phones. [Details](details/cloudcell-test-server-details.md), "Sync v2".

**v5.36 (2026-11-05):** the game sends **POST** `/time`, not GET (Tom's logcat,
2026-11-04: every `POST /time` ended `Succeeded=False`, and the box log showed
`POST /time 0 bytes`). Before v5.36 only GET was answered, so server time never
reached the game. v5.36 answers both the same way.

## Build allowlist (v5.21, `--build-allowlist`)

With `--answer`, the server can accept only exact PRR build labels. Give it a
UTF-8 text file with one allowed label per line, for example:

```text
PRR b47-beta
PRR b45-stable
```

Since v5.28 (issue #272) the label comes from the request's `User-Agent`
(`RealRacing3/14.0.1 [PRR bNN-channel] …`, sent by the running build on every
request). The User-Agent wins over subsync 68. Without a tag there, the
server reads subsync 68 as before.

Since v5.24 the server acknowledges subsync 68 (status 1), so the game
drops game sessions it already sent and the label belongs to the newest
session ([analysis/stat-manager-sync.md](../analysis/stat-manager-sync.md)).

Blank lines and `#` comments are ignored. A malformed or unlisted label in
subsync 68 is denied before Cloudcell sync side effects. The build label is
read from the beginning of subsync 68's compressed profile report. The server
inflates only the first 256 bytes to find the label. Requests without subsync
68 can reuse the last accepted label for that keyed player for up to 15
minutes of inactivity; the current allowlist is checked on every request.
Ghost upload keys are
bound to the build that received them and stop working when that build is
removed from the file. The file is checked for updates about once a second;
an empty, missing-after-startup or invalid file denies every build.

Start the CC server with `--build-allowlist FILE` to turn enforcement on.
Without that option, existing behavior is unchanged. `GET /time` and the
separate `/prr/` friends website are not build-gated by this option; `/time`
does not carry the label, and the website is a browser service rather than a
game-build request. The decision is the shared [build gate](build-policy.md)
(`rr3_build_policy.py`). Details: [Build allowlist](details/cloudcell-test-server-details.md#build-allowlist-v521).

## Blocklist (v5.37, `--blocklist`, issue #332)

`data/blocklist.txt` (the default) lists players (`member N`) and addresses
(`ip A.B.C.D`, `ip A.B.C.0/24`) that get 403; re-read when it changes, a
missing file blocks nobody. Shared with the MP server. See
blocklist.md.

## Key attestation (v5.38, issue #204)

With `--answer` and the `cryptography` package, `GET /prr/attest/challenge`
and `POST /prr/attest` check a phone's attestation chain and each sync's
log line adds `att …`; log only. Needs `rr3_attest.py` next to the server.
See key-attestation.md.

## WTT gold: prize list and reward bands (v5.76, issue #193)

The game pays a WTT's gold when the week has ended **and** the event is in
the player's prize list (subsync 10781, sent at every start); the amount is
the `ttr.dat` tier of the player's band (10484). Not tested in game yet.

- **Prize table:** `--prize-events FILE`, made on a PC from the served
  `events.dat` (the box has no lib to decrypt it):
  `python3 tools/rr3_wtt_dates.py prizes events.dat.nct prize-events.csv`
  (one row per WTT: event id, start, end). Make it again after every change
  to the served `events.dat`; the server reads it again when it changes.
- **10781:** each member gets the WTTs that ended within `--prize-days`
  (default 14), that they have a stored time in, and that they weren't sent
  before. What was sent is kept in `--prize-sent` (default
  `prize-sent.json` next to `--times`), so each event goes to a member
  once. TTC events are not in the table yet. `--prize-test` still wins for
  its members.
- **10484 for a competition** (first payload word 5): the 8 bands of
  `ttc_rewards_primary_640`, `TOP 0.1%` … `TOP 100%` (300, 100, 50, 25,
  18, 13, 8, 5 gold); rank cutoff = ceil(percent × entries / 100), at
  least 1; second cutoff = the lap time at that rank. A normal Time Trial
  keeps the one `ALL` band. Before v5.76 a WTT's reward strip showed `ALL`
  with tier 1's 300 and placeholder columns (`AMATEURX` 25,000; Tom's
  screenshot 2026-11-09, analysis/weekly-time-trial.md section 7). Every
  byte: [details](details/cloudcell-test-server-details.md#wtt-gold-prize-list-and-reward-bands-v576-issue-193).

## Cloud save backups (v5.63, `--cloud-save`, issue #501)

Phase (a): **backups only.** **Tested in game 2026-11-09** (Tom, A32, member 1001, `PRR b53-alpha`, CC v5.64): three uploads stored, about 573 KB
each ([analysis/cloud-save.md](../analysis/cloud-save.md) §7). The game
shows "Cloud save in progress", then no error; its Cloud Save screen
still says "No games have been saved", because the list (47) is always
empty in phase (a). Off unless the server is
started with `--cloud-save` (needs `--answer`); without it CC behaves as
v5.62. v5.64 fixes the slot reply: the game reads only status **0** as
success there, and v5.63's 1 made it show "Cloud save failed" without
uploading (Tom's A32 test, 2026-11-09). With it:

- The game's upload (at most every 12 h, or the Settings > Cloud Save
  button) asks for a slot (10660). CC answers status 0 (v5.64), a one-use key and
  `<--ghost-url or http://Host>/save/<key>`, like a ghost upload, only to
  players the gates admitted (build allowlist, attestation, blocklist).
- The phone PUTs its save there (up to 9 MB, `--cloud-save-max-bytes`).
  CC keeps it as received under the **member id**:
  `data/saves/<member>/<UTC time>-<md5>.bin` (`--cloud-save-dir`). The
  newest 3 are kept (`--cloud-save-versions`), and since v6.55 (#979 D7)
  also the newest of each of the last 7 UTC days (`--cloud-save-days`),
  plus the pinned version and the preset base: at most about 11 per
  member. An upload equal to the newest is not stored again.
- **The save key (v6.97, #1346; v6.98, #1350):** CC checks each
  `character.2.dat` with EA's save key, which is not in our files. Give
  it at start from your own lib, `--save-key-lib LIB` (a
  `libRealRacing3.so`, `.gz` fine), or a key file, `--save-key-file FILE`
  (64 raw bytes or 128 hex digits). Without either, CC starts, prints
  `[----] WARNING: no save key (--save-key-lib / --save-key-file): save
  checks of character.2.dat and cloud save presets are off`, skips the
  header and checksum checks of `character.2.dat` (an empty or too-short
  one is still refused) and offers no presets.
- A corrupt-save report (22) keeps its save under
  `data/saves/<member>/corrupt/` (3 kept, apart from the versions). A full
  save is usually over the sync limits (8 MB body, 4 MB unpacked); such a
  report is refused and logged.
- The game's list (47) gets a valid **empty list** (v5.64), so the game
  sees "no cloud save" instead of an error. Download by 48 stays
  unanswered.
- **Restore from the game (v5.65, phase (b), #514; **tested in game 2026-11-09** (Tom, A32, member 1001, `PRR b53-alpha`), [analysis/cloud-save.md](../analysis/cloud-save.md) §8):**
  only for the member ids in `--cloud-save-restore FILE` (one per line,
  `#` comments, read again when it changes). Their Cloud Save screen shows
  **one** row (the game shows only one): "Last Uploaded" and the age of
  their **newest** stored version. "Restore To Device" downloads it from a
  one-use `GET /save/<key>` on CC, the bytes exactly as uploaded; the game
  asks before replacing the local save. Everyone else keeps the empty list.
- **The pin (v5.65):** the version a restore downloaded is pinned in
  `data/saves/pins.json`: it's never rotated out and doesn't count toward
  the 3, so a few quick uploads after a restore can't delete it. The next
  restore moves the pin. Other versions are restored by hand.
- **Restores for every member (v5.73, #530; untested in game):** with
  `--cloud-save-restore-all`, every player's Cloud Save screen offers
  their own newest backup ("Restore To Device"), not only testers and
  players who picked a preset. Syncs from iPhone builds (`PRR iNN-…`) are
  left out for now (Tom: "Android only for now"); the tester file and site
  opt-ins still work for them. Off without the flag.
- **iPhones (CC v6.65; untested in game):** `--cloud-save-restore-ios`
  (with `--cloud-save-restore-all`) gives iPhones (an IDFV or a
  `PRR iNN-…` label) the same restores. Each version records where it was
  uploaded from (an empty `<version>.ios` file beside an iPhone's upload;
  older versions count as Android), and a phone is offered only versions
  from its own platform, so an Android save never goes to an iPhone or
  the reverse, even in a link group across platforms (for testers and
  site opt-ins too). An iPhone re-signed with another Apple ID has a new
  IDFV, so it is a new member with no backups until it is linked.
- **Cross-platform restores (CC v6.65; Tom 2026-11-26: "do it like
  Android"):** `--cloud-save-restore-cross` drops that filter. A phone is
  offered its link group's newest version whatever platform uploaded it,
  as between linked Android phones, both ways. iPhones may then pick
  presets on the site too. Without the flag the site lists no presets for
  an iPhone member (`presets_ios_off`) and a pick is refused. Log:
  `(cross-platform: from Android, untested)`. The site's version list (`me/cloudsave`) gives
  each version `platform`: false when this phone's platform isn't offered it.
  **Cross-platform restore is untested: test an Android save on an iPhone
  before turning it on.** No iPhone upload has been seen yet, so the
  formats were not compared. CC's checks (`save_check`: BinaryBlob mode 1
  and checksum, zlib size, bundle `2, 3` with the three save files, and
  `character.2.dat`'s magic and version) would pass an iPhone upload only
  if it has the same layout. iOS's upload code is the same Cloudcell C++
  (`ios/docs/details/ios-patch-details.md` section 69), so the bundle
  likely matches; whether the game takes the other platform's
  `character.2.dat` is the open part.
- **Ready-made saves from the site (v5.72, #530; tested in game 2026-11-09):** with
  `--cloud-save-presets FILE`, the PRR site's **Cloud save** tab lets a
  logged-in player put one of our preset saves in their cloud save (twice a
  day) and go back to their own one, which is kept meanwhile. Picking a
  preset turns restores on for that player. Details:
  [cloud-save-presets.md](cloud-save-presets.md).
- **Checks before a version is offered or sent (v5.70, #514; untested in
  game):** its md5 matches its file name, its BinaryBlob checksum is right,
  it unpacks completely to the size it declares, and it holds exactly the
  game's three save files with a valid `character.2.dat` (magic, version,
  size, checksum byte). A version failing any of them is never offered or
  downloaded: the next good one is offered instead (none good: "No Games
  have been saved"). The file stays on the box and `cc.log` says why
  (`save check failed: member M: <file>: <reason>`).
- Save check 10555 is **never answered**: an answer of 0 makes the game
  delete the player's progress.

`data/saves/` is private (a player's whole progress). Back it up with the
rest of `data/`. Details:
[Cloud save backups](details/cloudcell-test-server-details.md#cloud-save-backups-v563-issue-501);
research: [analysis/cloud-save.md](../analysis/cloud-save.md).

## Player liveries (v6.43 store, v6.44 relay; `--liveries DIR`, issue #1027)

See [omp-liveries.md](omp-liveries.md). Off unless the server is started
with `--liveries DIR` (needs `--answer`). Without it, 10545 is not
answered and StartMatch carries no liveries, as before.

- Every start, the game uploads the customisation of each car changed
  since its last good upload (subsync 10545, `UploadVehiclesSync`).
- CC answers `u32 1, u32 0`: done, no reported cars. The phone then only
  uploads a car again after it changes.
- CC keeps each car's file as received, under the **member id**, in one
  zip per member: `DIR/<member>.zip`, one entry `<car>.cc_cust` per car
  (v6.51, #1085; was one file per car, `DIR/<member>/<car>.cc_cust`). A
  new file replaces the old one.
- **Moving to v6.51:**
  1. Run `--liveries-pack` first (the same `--liveries DIR`). It can run
     while the old CC is still up, and exits when done.
  2. Restart CC on v6.51. It packs any folder the old CC wrote in
     between, at start.
  3. Old folders are kept in `DIR/.migrated/`. Delete it by hand once the
     zips are checked; that frees the inodes.
- **Since v6.54** a request writes each changed player's zip once, after
  the server lock is released, so a slow disk delays only that phone. Log:
  `(N subsyncs, one write)`; a failed write logs `zip not written ...
  kept in memory, tried again`.
- Not kept, but logged:
  - a file over `--liveries-max-bytes` (64 KB);
  - an empty file;
  - a car id outside 1..99999;
  - v7.03: a car not in `--cars`, or a further car once the member has
    `--liveries-max-cars` (600);
  - v7.03: anything from a build a `build PREFIX` line of the block list
    covers (answered status 1, so it is not resent).
- A request that can't be read gets status 0, and the phone sends it
  again later.
- A sync with no member gets no answer.
- Log: `(liveries: N kept, M unchanged, sizes 2.1/0.9 KB)`.
- A member move (`POST /prr/api/member/move`) moves FROM's files to TO.
  TO keeps its own for a car both have.
- **Relay:** the StartMatch reply (OMP and Race Selector P2P rooms) sends
  every other starter's stored file for the car they race, so the phone
  shows it on that opponent's car.
  - Nothing for guests or blocked liveries, and at most 1 MB per reply.
  - The log adds `liveries N sent (X KB)`.
  - `--liveries-no-relay` = store only.
- **Block list:** `DIR/blocked.txt` (`--liveries-blocked`), with
  `member N` or `member N car C` lines. It is re-read when it changes,
  with no restart.
- **Reports:** in-game reports (10565) go to `DIR/reports.jsonl`.
  `--liveries-report` lists them by count, then exits.

## Race Teams probe (v6.61, `--race-teams-test FILE`, issue #1115 B0)

CC answers no Race Teams subsync ([analysis/race-teams.md](../analysis/race-teams.md)).
Since v6.61 the sync log names each one, e.g. `rt 10673 schedule: not
answered`.

`--race-teams-test FILE` (example `tools/rr3-race-teams-test.example.json`)
is a test for the members the file lists. It finds out whether a team
challenge can become active on 14.0.1, where the game's job set for them
looks empty.

- **10673 (goal schedule):** one test goal (job id, score type, start and
  end in UTC, reward text).
- **10675 (own team info):** the player is in one test team. That is
  needed, because the game looks for an active challenge only for team
  members.
- **10676 (race score):** the score is added to the player's total (memory
  only). The log shows every field the phone sent.
- **What to look for:** a 10676 in the log after an eligible race means
  the challenge was active. No 10676, and no challenge on the card, means
  it never was.
- **Ending the test:** move the members to `"leave"`. Their next team info
  answer says "not in a team" and clears the test team from the phone.
  Then remove them.
- **Rewards:** the phone pays them from the reward text. Keep the amounts
  at 0.
- Unlisted members get no answer, as before. The file is re-read when it
  changes.

## https on the same port (v6.62, `--tls-cert`/`--tls-key`, issue #1015)

From b62 the phone talks to CC over https on port 62002; older builds
keep plain http on the same port. Plan and decisions:
[analysis/cc-https.md](../analysis/cc-https.md) §3 and
[cc-https.md](cc-https.md) (the CA and the certificates).

- **Turning it on:** `--tls-cert server-chain.pem --tls-key server.key`
  (both made offline by `rr3_ca.py`, signed by our own CA; the key is EC
  P-256). Without the two options CC is plain http only, as before. Given
  but unreadable (missing file, wrong key for the certificate), CC
  refuses to start.
- **One port, two protocols:** each connection's own thread looks at the
  first byte the phone sends. `0x16` (a TLS handshake) gets TLS; anything
  else is plain http. A connection that sends nothing for 10 s is closed,
  and a handshake must finish within 10 s. A slow or silent client
  holds only its own slot.
- **TLS 1.2 minimum**, Python's defaults otherwise.
- **New certificate without a restart:** CC checks both files every 5
  minutes (`--tls-reload-s`). When they change, new connections get the
  new certificate. A pair that doesn't load is logged and the old one stays.
  Write the key and the chain together; a check between the two writes
  only logs a failure and tries again at the next change.
- **End date:** logged at start and on every reload. Under 30 days left,
  a `tls: WARNING` line (also once a day).
- **Ghost and cloud-save URLs:** a request that came over TLS gets
  `https://` (`--ghost-url` with `http://` turned into `https://`, same
  host and port); a plain request keeps `http://`. Old builds see no
  change.
- **Log:** request lines of a TLS connection carry `tls` after the time
  (`[0042] 12:00:01.234 tls POST /CC_Sync.php …`). A failed handshake is
  logged at the 1st, 10th, 100th and every 1000th, with the reason.
- **Check from a PC:** `curl --cacert prr-ca.pem --resolve
  servers.example.org:62002:<ip> https://servers.example.org:62002/time`
  shows `X-Request-Start` with `-i`; plain `curl -i http://<ip>:62002/time`
  still answers.

Details: [cloudcell-test-server-details.md](details/cloudcell-test-server-details.md#https-on-the-same-port-v662-issue-1015).
Test: `tools/tests/rr3_cc_tls_test.py`. Untested in game (needs b62).

## Not working yet

- Friends tab: asks you to log in (friends and log-in syncs are not
  answered).
- Groups tab: should show one band, `GROUP ALL TOP 100%` (v5.30; not seen
  in game yet, check in #259; before, the test group `G1-name`). The WTT
  reward bands are #193.
- Other leaderboards (Race Teams, LTS, online multiplayer) are not
  answered. The online multiplayer schedule can be (`--omp`, see
  [multiplayer.md](multiplayer.md)), but races can't start yet.

To go back: install b18 (or any earlier build) the same way; the server is
then not needed.

Our live server (servers.example.org): server-box.md.

[Details](details/cloudcell-test-server-details.md)
