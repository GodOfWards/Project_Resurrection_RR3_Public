# Cloudcell test server on the phone (details)

> **One APK for every GPU.** Every address below is for the
> `develified.apk` library (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

[Summary](../cloudcell-test-server.md). Background and the log that showed
the game uses the Sandbox host: [multiplayer-details.md](multiplayer-details.md).

## Why these patch sites

- On the installed build the game switches Cloudcell to its Sandbox
  environment at start-up (log 2026-10-13), so the sync domain comes from
  the Sandbox branch of `GetDefaultDomain` (EnvironmentManager.cpp):
  `adrp/add x8, 0x49b152` ("connect-sandbox.cloudcell.com") at 0x1cf0b04 /
  0x1cf0b08, length `mov w9, #0x1d` (29) at 0x1cf0b10. The string has no
  other user.
- The URL is built at 0x1c757c4-0x1c7585c as
  `(req+0xb0 ? "https://" : "http://") + host + ":" + port + "/" + file`.
- The request constructor 0x1c754a0 takes the port in `w4` and stores it at
  `req+0x80`; it sets `req+0xb0` ("use https") to `port == 443`
  (`cmp w21, #0x1bb; cset w9, eq` at 0x1c75674 / 0x1c75680).
- The two `CC_Sync.php` request builders load the port from the constant
  `443` at 0x5ff3d4 through the GOT slot 0x1f6e6d8: `ldr w4, [x11]` at
  0x1d006b0 and `ldr w4, [x9]` at 0x1d035e8. Other users of that constant
  (assets, environment setup) are left alone; `/time` loads its port
  another way and moves since sync v2 (below, "Sync v2").

## Changes (rr3_cc_local.py, defaults)

| # | Address | Develified | New |
|---|---|---|---|
| 1 | 0x49b152 (30 bytes, .rodata) | `connect-sandbox.cloudcell.com\0` | `127.0.0.1` + 21 zero bytes |
| 2 | 0x1cf0b10 | `a9 03 80 52` `mov w9, #0x1d` | `29 01 80 52` `mov w9, #0x9` |
| 3 | 0x1d006b0 | `64 01 40 b9` `ldr w4, [x11]` | `04 f2 83 52` `mov w4, #0x1f90` (8080) |
| 4 | 0x1d035e8 | `24 01 40 b9` `ldr w4, [x9]` | `04 f2 83 52` `mov w4, #0x1f90` (8080) |

With 9 characters the Sandbox branch still takes its long-string path
(0x1cf0c0c): it allocates `(9 + 16) & 0x30 = 16` bytes, enough for 9
characters and the terminator.

`--host` (up to 23 characters since b20, for example a PC's LAN address) and
`--port` change the values; port 443 gives `https://` again. `--restore`
puts the develified bytes back. `check` prints the current state.

## Build b19 (first version of the script, Sandbox only)

```sh
python3 tools/rr3_cc_local.py patch libRealRacing3-b18-ai-menu-v3.so.gz libRealRacing3-b19-cc-local-test.so.gz
```

b18 md5 `8fb79795311ad590cddfaa0261cbe35b` -> b19 md5
`9adad522616428fbacafcfc7e5869336` (39 bytes differ). Disassembly of b19:
`0x1cf0b10 mov w9, #0x9`, `0x1d006b0 mov w4, #0x1f90`,
`0x1d035e8 mov w4, #0x1f90`. `--restore` on b19 gives back b18 byte for
byte.

## The recorder (rr3_cc_server.py)

Python standard library only. Listens on `127.0.0.1:8080` (`--port 8080`;
v7.01 defaults to 62002, `rr3_repoint.py`'s CC port); for each request
writes `NNNN-METHOD-path.bin` (body as received, chunked bodies joined) and
`NNNN-METHOD-path.txt` (time, headers, size, first 64 bytes in hex) into
`~/rr3-cc-log`, prints one line, and replies with an empty body and status
503 (`--status` changes it). Tested on Linux with a plain and a chunked
POST.

Since v5.1 the files are written only with `--save` (see "Limits" below).

## First test of b19 (2026-10-14): two problems

Log from Tom's phone (b19 installed, recorder running, nothing recorded):

1. This time Cloudcell stayed in **Live**, so requests went to
   `http://0037-connect.cloudcell.com:8080/CC_Sync.php`: the port and http
   patches worked, but b19 only changed the Sandbox host. Fixed in
   `rr3_cc_local.py` by also replacing the Live format
   `%04u-%s%s.cloudcell.com` (0x40c8a1) with the host (build b20).
2. Android blocked it: `E CCJ : [HttpRequest] HTTP IOException: Cleartext
   HTTP traffic to 0037-connect.cloudcell.com not permitted`. The APK does
   not allow plain http, so the APK's manifest (or its network security
   config) has to allow cleartext traffic. Next step, needs the manifest
   from `develified.apk`. Fixed in b20 with `tools/rr3_cleartext.py`
   (below).

## Build b20

```sh
python3 tools/rr3_cc_local.py patch libRealRacing3-b18-ai-menu-v3.so.gz libRealRacing3-b20-cc-local-test2.so.gz
```

b18 md5 `8fb79795311ad590cddfaa0261cbe35b` -> b20 md5
`13e56400be62e1ff3fab2eebc91e5b46` (62 bytes differ); `--restore` gives back b18. Changes 1-4 as in the table above, plus:

| # | Address | Develified | New |
|---|---|---|---|
| 5 | 0x40c8a1 (24 bytes, .rodata) | `%04u-%s%s.cloudcell.com\0` | `127.0.0.1` + 15 zero bytes |

0x40c8a1 is the Live domain format, used only at 0x1cf0e60 and printed with
`vsnprintf` (0x1cf0f1c). Without any `%`, the game id, `connect` and
`assets` arguments are ignored, so the Live sync domain becomes the host.
(Earlier versions of this note said the Live assets domain moved too. It
does not: `GetDefaultDomain` returns an empty assets domain for Live, and
the start-up code sets it from the literal `0037-assets.cloudcell.com`,
[analysis/asset-download.md](../../analysis/asset-download.md).)

## Allowing cleartext http (rr3_cleartext.py)

`AndroidManifest.xml` of `develified.apk` (targetSdk 36):
`android:usesCleartextTraffic="false"` and
`android:networkSecurityConfig="@7F15000A"`. A network security config
overrides the manifest attribute, so the manifest is left alone and the
config file is replaced. Which of `res/xml/network_security_config.xml`
(428 bytes) and `res/xml/network_security_config_ad_tech.xml` (800 bytes)
is resource 0x7F15000A is not checked (needs `resources.arsc`), so both are
replaced with the same 460-byte binary XML:

```xml
<network-security-config>
  <base-config cleartextTrafficPermitted="true">
    <trust-anchors>
      <certificates src="system"/>
    </trust-anchors>
  </base-config>
</network-security-config>
```

`cleartextTrafficPermitted` is written as a typed boolean (type 0x12,
0xffffffff), because Android reads it with `getAttributeBooleanValue`;
`src` is a string. No resource map is needed (no `android:` attributes).
The output decodes the same with the script's own reader and with
androguard 4.1.4. It allows http to every host, which is fine for a test
build; a release would limit it to the server's domain with a
`<domain-config>`.

Develified configs (`rr3_cleartext.py show develified.apk`, Tom's phone
2026-10-14):

```xml
<!-- res/xml/network_security_config.xml -->
<network-security-config>
  <domain-config cleartextTrafficPermitted="true">
    <domain includeSubdomains="true">127.0.0.1</domain>
  </domain-config>
</network-security-config>

<!-- res/xml/network_security_config_ad_tech.xml -->
<network-security-config>
  <domain-config cleartextTrafficPermitted="true">
    <domain includeSubdomains="true">127.0.0.1</domain>
  </domain-config>
  <base-config>
    <trust-anchors>
      <certificates src="system"/>
      <certificates src="user"/>
    </trust-anchors>
  </base-config>
</network-security-config>
```

So the develified APK already allows plain http to `127.0.0.1`; b19 was blocked
only because the game used the Live host (`0037-connect.cloudcell.com`).
With the b20 library (host 127.0.0.1) the develified config should be enough and
`rr3_cleartext.py` is probably not needed; it is still needed for any other
host (for example a PC's LAN address with `--host`). Not checked yet in
game which way works.

### Version 2: https with our own CA, no plain http (issue #1015)

Plan and research: [analysis/cc-https.md](../../analysis/cc-https.md) §2
and "Our own certificate in the APK"; keys and the CA tool:
[cc-https.md](../cc-https.md). `rr3_cleartext.py` v2 (`make DIR --ca
BUNDLE`, the default) writes:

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

into both XML files (852 bytes), and the CA bundle (`rr3_ca.py bundle`:
main + backup CA, PEM) into `res/raw/keep_arcore.xml`.

- **Which file the manifest uses:** `@7F15000A` is
  `res/xml/network_security_config.xml` (resolved in `resources.arsc`,
  2026-11-25). Both files are still written the same, as v1 did.
- **`res/raw/keep_arcore.xml` is resource `0x7f110006`**, a 9-byte
  build-tool "keep" marker (`0a 03 1a 01 78 1a 02 08 01`) that nothing
  reads at run time (the dex uses the id only as an `R.raw` field value).
  Its name, id and `resources.arsc` stay; only the file's content changes.
- **`src` is a typed reference** (`Res_value` type `0x01`, data
  `0x7f110006`, raw string -1): Android's config parser takes `system` /
  `user` from the string value and otherwise reads
  `getAttributeResourceValue("src")`, which needs a reference. The
  writer gained that type, and text nodes (CDATA chunk `0x0104`, 28 bytes)
  for the `<domain>` host.
- **Only our CAs for our host:** a `domain-config`'s trust anchors replace
  the base ones for that domain, so a public CA can't stand in for
  `servers.example.org`. Other hosts keep the system CAs.
- **No cleartext anywhere** (`base-config cleartextTrafficPermitted="false"`).
  `--http-host HOST` allows plain http to one host (on our own
  `domain-config` when it is `servers.example.org`).
- `check APK|DIR` names the config (develified, v1, `v2 HOST` [`http
  HOST`]), lists the SHA-256 of each certificate in `keep_arcore.xml`,
  and for an APK checks in `resources.arsc` that `0x7f110006` is
  `res/raw/keep_arcore.xml`; it fails for a v2 config whose raw file holds
  no certificate.
- `make --version 1` still writes v1 byte for byte (md5
  `e0f222fb3e2dfc523548dd3fdd84c0cb`).
- Test: `tools/tests/rr3_cleartext_test.py [resources.arsc]` (no extra
  packages; the resource id check runs when given a `resources.arsc`, run
  2026-11-25 with the one from `rr3-b61.apk`, md5
  `158b717b42eee824c41a5cdcd3b163bb`). The XML was read back with the
  tool's own reader only; no second AXML parser was run. **Not tested in
  game.**

APK step (with `rr3_cc_local.py` part `https`, attest-dex v5, updater-dex
v3 and a CC that serves https on 62002):

```sh
python3 tools/rr3_cleartext.py make . --ca keep_arcore.xml   # the rr3_ca.py bundle
zip game.apk res/xml/network_security_config.xml res/xml/network_security_config_ad_tech.xml res/raw/keep_arcore.xml
python3 tools/rr3_cleartext.py check game.apk
```

## Test of b20 (2026-10-14)

b20 works: the recorder got 27 `POST /CC_Sync.php` in 43 s, alternating a
small body (205 B to 2.8 KB) and a big one (about 30-33 KB). The bodies are
decoded in [cloudcell-sync-format.md](cloudcell-sync-format.md).

## Answering (rr3_cc_server.py --answer)

Every request is unwrapped with `tools/rr3_cc_blob.py`. A request that
holds any of these subsyncs gets a real reply (status 1, server time, member
id 1, then one answer per subsync of the request, in order; empty for the
others); all other requests still get 503:

| Subsync | Answer |
|---|---|
| 10451 race results (UploadResultTask) | `u32 1, u32 0`: accepted, the game drops them from its queue. The Time Trial records (mode 13) are stored first: best time per event in `~/rr3-leaderboard.json` (`{"<event>": {"<name>": {"time_ms", "car", "pr", "date"}}}`). Since v5.93 (#638 S2) every record of every mode is also appended to `data/rr3-race-history.jsonl` (`--race-history`, `off` = not kept): one line per record, `{"t" arrival Unix s, "member", "n" records in the upload, "i" its index (the last is the newest race), "build", "event", "mode", "f3", "f4", "f5", "time_ms", "f7", "f8", "car", "f10", "pr", "stats" [5 floats], "skipped" (only with `--skip-queued`)}`, member ids only. A record equal to one of the member's last 256 (event, mode, time, car, f7, f8) is a re-send and is not written again; the log adds `(history N[, M re-sent])`. Field meanings: `analysis/race-stats.md` §3 |
| 10477 LeaderBoardSync | rows for the event asked for (third u32 of the request), from the stored times, sorted by time; no rows if none (v5.30; five test rows before); each 10477 for its own event |
| 10484 LeaderBoardGroupSync | one band `ALL` TOP 100%, rank cutoff = entries + 1, for the event in its own payload (v5.30; test group `G1-name` before; an empty list crashes the groups tab) |

Steps of the 2026-10-14 tests, in order:

1. `--answer` with five labelled test rows: Global tab showed them, so the
   row fields were named (name, tag, car, PR, rank, time); groups tab
   crashed on the empty group list.
2. One test group and member id 1: groups tab works (`GROUP G1-name TOP
   0.5%`).
3. Stored times from the first 10451 seen (it was never answered, so it
   held 155 queued results): Mount Panorama showed `Tom, BMW M4 GT3,
   01:40.281` at rank 2 with gap `+01:40.280`. Rank was off by one (i84 is
   counted from 0) and the gap is measured from header field B (leader
   time). The 01:40.281 was a queued result from before the event reset,
   faster than the game's own best (01:48.559), and the game's new results
   never arrived because the queue was never accepted.
4. 10451 answered `1, 0` and the first upload skipped with `--skip-queued`:
   a new 01:47.878 lap showed at rank 1, gap `+00:00.000`, PR 66.9. The
   requests that carry 10451 also carry 23-24 ghost subsyncs (10695), which
   now get empty answers: no crash.

## Limits (rr3_cc_server.py v5.1, issue #143)

The review in analysis/server-safety.md
showed that one phone (or any program) could freeze or fill the server.
v5.1 changes nothing for a request the game sends; it refuses the rest.
Confirmed in game 2026-10-22 (Tom, two phones, b34, v5.4): 213 requests,
none refused, the largest 117 KB (subsync 68); leaderboards, results,
ghosts, OMP schedule and StartMatch answered as before.

| What | v5.0 | v5.1 |
|---|---|---|
| `Content-Length` | any; negative read until the connection closed | over 1 MB (`MAX_BODY`, the ghost limit) -> 413; negative or not a number -> 400; connection closed; a sync (`POST /CC_Sync.php`): over 8 MB (`SYNC_MAX_BODY`, v5.40) |
| chunked body | grew without a limit | total over 1 MB -> 413 (a sync: over 8 MB, v5.40); bad chunk size -> 400 |
| idle connection | held a thread forever | closed after 30 s (`TIMEOUT_S`, the handler's socket timeout); since v5.83 (#248) only before a connection's first request: after an answer it waits `--keepalive-s` (default 2, `KEEPALIVE_S`; 0 = `Connection: close` on every answer) for the next request line, then closes. Once a request line is in, the 30 s read timeout and the 60 s deadline apply again. Before v5.83 idle phones held every slot ([analysis/cc-overload.md](../../analysis/cc-overload.md)) |
| listen queue (v5.83, #248) | Python's default backlog of 5 (1.1M kernel `TcpExtListenOverflows` on devel's box) | `--listen-queue` (default 512, `LISTEN_QUEUE`) as `request_queue_size`; the kernel caps it at `net.core.somaxconn` (4096 on devel's box) |
| connections per IP (v5.83, #248) | no limit | `--per-ip N` phone connections open at once per IP (default 0 = no cap, `PER_IP`); one past it is closed at once (`[----] connection from IP refused: N so far (per-IP cap N reached)`, at 1, 10, 100 and every 1000). Connections from this machine (Caddy) are never capped. Players behind one carrier NAT share an IP: turn it on only if the `slots:` line shows one IP holding many slots |
| request timing (v5.83, #248) | none | each request is timed from its request line to its answer, with its wait for the server lock (`TimedLock`); one taking `SLOW_MS` (1000 ms) or more logs `[----] HH:MM:SS.mmm slow: POST /CC_Sync.php from IP took N ms (lock wait N ms)`, with no query and no save/ghost key. Once a minute (`STATS_S`): `[----] HH:MM:SS.mmm slots: phone B busy (peak P of 256), local b (peak p of 64); refused this minute: R phone, r local[, q per-IP] (since start ...); N requests, avg A ms, max M ms (what), lock wait max W ms; most from one IP K`. **v6.39 (#1008):** the `slow:` line ends `(lock wait N ms, lock held H ms)` and the `slots:` line adds `, lock held max H ms (what)` after the lock wait: how long a request held the server lock, so the request that keeps the others waiting shows in `cc.log` |
| lock watchdog (v6.87, #1295) | none | the server lock (`TimedLock`) notes its holder: thread name and, for a handler thread, its request (`METHOD path`, no query or key). A thread (`lock-watch`) checks every second; once one hold has lasted `--lock-watch-s` (default 10 s, `LOCK_WATCH_S`; 0 = off) it logs `[----] HH:MM:SS.mmm lock: held N ms by <thread> (<request>): file:line func < file:line func < ...` (the holder's stack, newest frame first, at most 15 frames, `LOCK_WATCH_FRAMES`), again every 30 s (`LOCK_WATCH_EVERY_S`) while the same hold lasts, and at the release `[----] HH:MM:SS.mmm lock: held N ms by <thread> (<request>), released`. Why: after each restart one holder kept the lock ~130 s and no request reported it ([analysis/cc-restart-rush.md](../../analysis/cc-restart-rush.md)); a background thread's hold never appears in `slow:` or `slots:`. Log only |
| slow request (v5.10, #143 8.5) | the 30 s timeout is per read: one byte every 29 s held a thread for ever | the whole request (headers and body) must arrive within 60 s (`REQUEST_S`); after that it is dropped unanswered (`[----] ... not complete within 60 s, dropped`) |
| connections at once (v5.10) | a thread each, no limit | at most `--max-connections` (default 64, `MAX_CONNECTIONS`; 256 since v5.83); a connection past that is closed at once (`[----] connection from IP refused: N so far`, printed at 1, 10, 100 and every 1000); since v5.81 connections from 127.0.0.1/::1 (Caddy) have their own `--local-connections` slots (default 64, `LOCAL_CONNECTIONS`; 0 = shared), logged `all N local slots busy` (#248) |
| wrapper layers (`rr3_cc_blob.unwrap`) | any number of XOR layers (30 KB took 11.5 s) | XOR only as the outer layer, then zlib or plain: at most 2 layers (the game sends XOR around zlib) |
| zlib (mode 1) | unpacked fully, size checked after (200 KB -> 200 MB) | declared size over 4 MB (`MAX_PLAIN`) refused; unpacks at most declared size + 1 byte; must end exactly there |
| where unwrapping runs | inside the server's one lock: every request waited | before the lock (a 1 MB body takes about 0.4 s) |
| 10451 Time Trial result | stored as sent | not stored if car id < 0, or PR NaN, infinite, < 0 or > 1000 (`PR_MAX`, loose) |
| new players (v5.12, #143 item 6) | any new Android id got a member id, kept for ever | one IP adds at most `--new-players-per-ip` (default 10, `NEW_PLAYERS_PER_IP`; 0 = no cap) new players per hour; a new player over it gets `--status`, unanswered (`player .. new: refused (...)`); known players and other IPs are served. Behind a reverse proxy every phone has the proxy's IP: use 0 there |
| request log number (v6.39, #1008) | every request took the server lock to number its log line: at 22h on 11-22, 20,019 `/time` requests waited 1 s or more for it, each holding a phone slot | its own small lock (`count_lock`); `/time` takes the server lock nowhere |
| data files written (v6.39, #1008) | the times file (`--times`, 13.8 MB), the ghost index (`ghosts/index.json`) and the attest state (`--attest-state`, 7.4 MB) were rewritten in full, indented and sorted with the pure-Python JSON encoder, at every change, the first two under the server lock (the ghost index three times per ghost upload: ~40 % of CC's working time on 11-22) | a change only marks the file (`DirtyFile`); the `data-writer` thread saves each at most every 30 s (`TIMES_WRITE_S`, `GHOST_INDEX_WRITE_S`, `rr3_attest.STATE_WRITE_S`) and the stop saves all, compact (`json.dumps`, the C encoder), copied under the lock and encoded and written outside it; **v6.42:** encoded under the lock instead (one compact string, no copy: v6.39's per-entry copies every 30 s fragmented the heap, ~1.3 GB more memory than v6.32 at the same uptime), only the write outside it (`.tmp`, then `os.replace`). Log: `times: saved N entries (K KB) in X ms`, `ghost index: saved N ghosts, S slots (K KB) in X ms`, `attest state: saved N players (K KB) in X ms`, `(stop)` at the stop; a failure: `<file>: save failed (...); kept in memory, tried again`. A crash loses at most 30 s: a time or ghost from then is gone, an upload key given out then is unknown, so that ghost's PUT fails |
| ghost upload keys (v5.12) | one per 10695, kept a day (1 MB each) | at most 2 open per player (`SLOTS_PER_PLAYER`) and 256 in all (`SLOTS_MAX`); a new key drops the oldest |
| request rates (v7.04, `pc_port/analysis/pc-threat-model.md` 4) | none: one client could send syncs as fast as the server answered, each taking the server lock | token buckets (`RequestRate`, own lock, checked **before** the server lock): per player key on a sync, right after unwrapping (`--sync-rate` 2/s sustained, `--sync-burst` 60; a sync with no key counts under `ip:` + its IP), and per IP (`web_client_ip`) on syncs, site, save and ghost requests (`--ip-rate` 20/s, `--ip-burst` 200; not `/time`, assets, plugin routes or the admin member move). `--rate-mode log` (default): nothing refused; `enforce`: 429 with `Retry-After: 10` and no request line; `off`: not checked. Once a minute, after the `slots:` line: `[----] HH:MM:SS.mmm rate (log, nothing refused): sync (limit 2/s burst 60): N past the limit from K key(s) (since start T), busiest this minute a, b, c, d, e; ip (...)` (request counts only: no member id, player key or IP). Why these numbers: ~30 syncs/s for ~650 online (`server-box.md`, a health check), so ~0.05/s per player; 2/s is ~40 times that. The per-player spread is not measured: the busiest counts are what enforce values get set from. Keys remembered: 50,000 per kind (`RATE_KEYS_MAX`). What the game does with a 429 is untested |
| race history (v7.04) | every 10451 record appended, no cap | at most `--race-history-day-max` (500, `RACE_HISTORY_DAY_MAX`) lines per member per UTC day, counted in memory from the start; the rest are not written and the sync line says `(history N, M past today's cap of 500)`; best times are stored as before. The lib uploads only improvements (`analysis/race-stats.md`), so real players stay far below it |
| cloud save upload keys (v7.04) | 2 per member, 64 in all; a new key dropped the oldest, anyone's | 2 per member (`SAVE_SLOTS_PER_MEMBER`), **256** in all (`SAVE_SLOTS_MAX`); the global cap drops the oldest only when it is older than `SAVE_SLOT_YOUNG_S` (300 s): a phone PUTs within seconds, so a younger key is a pending upload. When every key is that young, the 10660 gets status 1 (the phone shows "Cloud save failed" and sends no PUT, as with v5.63) and the line says `(save upload slot: all 256 in use, refused)`. 300 s is not measured (the time from 10660 to PUT is not in the repo) |
| site member search (v7.04) | no limit; each search scans every member under the server lock | `--search-per-min` (10, `SEARCH_PER_MIN`) per member a minute, then 429 `{"error": "too many searches: wait a minute"}` (`Retry-After: 60`); the site searches on Enter, not per key |
| phone-link codes (v7.04, threat model 5.3) | 10 wrong codes per member an hour (`LINK_TRIES`) | also `--link-ip-tries` (20, `LINK_IP_TRIES`) wrong codes per IP an hour, then 429 "too many tries from this address"; and `--link-global-tries` (300, `LINK_GLOBAL_TRIES`) from everyone an hour: reaching it adds `(global cap of 300 wrong link codes an hour reached, log only)` to that line once; with `--rate-mode enforce` every code is refused ("linking is paused") until the hour's count drops. A code is 8 of 31 signs (~8.5 x 10^11), so guessing needs far more tries than these caps allow |
| leaderboard rows (v5.12) | every stored row of the event | the 100 fastest (`LB_ROWS`) plus the asking player's own row at the end; the header's player count stays the full count |
| events (v5.12, `--events FILE`) | any event id | with `--events` (`tables/event-index.csv`, column `event_id`): results and ghosts for other events are dropped (`dropped N result(s) for events not in --events`, `ghost event N dropped (not in --events)`). Without it, any event |
| `--names` (v5.12) | re-read once per leaderboard row, under the lock | re-read only when the file changes |
| leaderboard rows (10477) | every stored entry | entries with such a car id or PR (stored by v5.0) are left out |
| request copies in `--out` | saved unless `--no-save` | saved only with `--save` (`--no-save` accepted, changes nothing) |

A refused body gets its status and an empty body; the server prints
`[----] POST /CC_Sync.php from IP: body refused (413)`. A body that does
not unwrap is still counted and printed as `(decode failed: ...)` and
gets `--status`, as before.

Not done (issue #143): ghost files are stored and sent unchecked, car ids
are not checked against the car list (threads are capped since v5.10;
players, ghost slots, rows and events since v5.12). The threads still share one CPU (Python), so many 1 MB
requests at once still slow the server; a reverse proxy should limit
request rates. Test: `tools/tests/rr3_cc_limits_test.py`.

## Race Selector (rr3_cc_server.py v5.5, issue #153)

Every Debug Race Selector race is debug event 18130 (series 9995), whatever
the track and car ([race-selector-times.md](../race-selector-times.md)).
No normal event uses 18130, so the selector never reached the leaderboards
of real events, but on the server 18130 mixed every track and car into one
best per player (issue #106). Since v5.5 the server keeps nothing for it
(`IGNORED_EVENTS` in `rr3_cc_server.py`):

| Request | v5.4 | v5.5, event 18130 |
|---|---|---|
| 10451 race results | best stored | not stored; the reply is still status 1, so the game empties its queue; log: `(dropped N Race Selector result(s))` |
| 10477 leaderboard | stored entries | as for an event with no entries (the test rows); older 18130 entries stay in the times file but are not sent |
| 10694 ghost link | fastest ghost kept | answered 1, the uploaded file is deleted, nothing kept; log: `ghost event 18130 dropped (Race Selector)` |
| 10476 ghost download | stored ghost | "none" (status 0), also for ghosts stored before v5.5 |

Other events are answered as before. Old 18130 data is only ignored, not
deleted: remove the `"18130"` key from `rr3-leaderboard.json` and
`*_18130.bin` from the ghosts folder by hand if wanted.
Untested in game: that answering 1 for a dropped ghost doesn't make the
game retry. Test: `tools/tests/rr3_cc_selector_test.py`.

## Build b21: no "PLEASE LOG IN" pop-up (rr3_login_popup.py)

The pop-up (GAMETEXT_PLEASE_LOG_IN / GAMETEXT_LOG_IN_REQUIRED: "You need to
be logged in to submit Time Trial results to the leaderboards. Please log in
to a platform account or social network.") opens with the first Time Trial
leaderboard after each game start. The leaderboard screen code calls the
logged-in check 0x13833cc at 0xdcaba0 and skips the pop-up when it returns
true. One instruction changes:

| Address | Develified | b21 |
|---|---|---|
| 0xdcaba4 | `tbnz w0, #0, 0xdcad88` (`20 0f 00 37`) | `b 0xdcad88` (`79 00 00 14`) |

Made with `rr3_login_popup.py patch` from b20: b21, md5
`6a94badd9d62eb0f2a3e8243e7ee181b` (3 bytes differ from b20). `check`
tells the state of a library; `--restore` puts the develified instruction back.
The logged-in check itself (169 callers) is not changed, so the friends tab
still asks to log in. Confirmed in game 2026-10-14: no pop-up, and the
leaderboard works as on b20.

## Build b22: full debug menu + server patches (untested)

b18 to b21 use the debug menu limited of `rr3_debug_menu.py --limited` (then `rr3_ai_menu.py`) (only Debug Race
Selector, AI and Character). b22 puts the full debug menu (all 317 entries)
back and keeps everything else of b21. Made from b21:

```sh
python3 tools/rr3_debug_menu.py patch libRealRacing3-b21-login-popup-off.so.gz b22.so --parts nosales,trim,settings --restore
```

(The tool's `nosales` part was split out of `trim` for b23; with it the
command gives the same b22.) `settings` went with `trim` here: its code sits
in SetupSaleCheats (0xe2f2b4), which the full menu runs again. So AI Skill is no longer kept
between game starts (back to None at every launch); the game's skill
recalculation stays off (`noskillcalc`). Every changed place gets its develified
bytes back:

| Address | b21 | b22 |
|---|---|---|
| 0xbd3b68 | `b 0xe2f2b4` (settings: AI Skill setter) | develified |
| 0xe266d8 | `b 0xe2f40c` (trim: add-entry filter) | develified |
| 0xe27838 ... 0xe278cc (16 instructions) | `nop` (trim: Setup*Cheats calls) | develified `bl` |
| 0xe2f2b4 ... 0xe2f48f (476 bytes) | settings + filter code | develified SetupSaleCheats |
| 0x12f1c0c | `b 0xe2f2c4` (settings load) | develified `ret` |

b22, md5 `e5ae0a29e5801b5b5f7332c015ea3625`, 524 bytes differ from b21.
The same file comes out of b10 (full menu + race selector) +
`rr3_cc_local.py patch` + `rr3_login_popup.py patch` +
`rr3_debug_menu.py patch --parts noskillcalc`, which was checked.

## Build b23: full debug menu + AI Skill kept + server patches (untested)

b22 loses the AI Skill settings file because that code lives in
SetupSaleCheats. b23 keeps the file by keeping only the Sales category off:
`rr3_debug_menu.py` has a part `nosales` (one instruction, split out of `trim`)
that stops the menu builder calling SetupSaleCheats, so the settings code
can stay there while every other category comes back. Made from b21:

```sh
python3 tools/rr3_debug_menu.py patch libRealRacing3-b21-login-popup-off.so.gz b23.so --parts trim --restore
```

| Address | b21 | b23 |
|---|---|---|
| 0xe266d8 | `b 0xe2f40c` (trim: add-entry filter) | develified `str d12, ...` (`ec 0f 17 fc`) |
| 0xe27838 ... 0xe278cc (15 instructions, all but 0xe278c0) | `nop` (trim: Setup*Cheats calls) | develified `bl` |
| 0xe278c0 | `nop` (nosales) | `nop` (unchanged) |
| 0xe2f40c ... 0xe2f48f (33 words) | trim filter code | develified SetupSaleCheats words (never run) |

Kept from b21: `settings` (0xbd3b68, 0x12f1c0c, cave 0xe2f2b4), `race`,
`open`, `noskillcalc`, the server address patch and no log-in pop-up.
0xe278c0 is the only branch into 0xe2f2b4 ... 0xe2f490 and no relocation
points there (scanned on b10), so the settings code is never run as
SetupSaleCheats. b23, md5 `1c29a4848c26b3f26a50757b695016a9`. The same file
comes out of b10 + `rr3_debug_menu.py patch --parts nosales,settings,noskillcalc`
+ `rr3_cc_local.py patch` + `rr3_login_popup.py patch`, which was checked.

[Summary](../cloudcell-test-server.md)

## Part cdn: asset downloads (rr3_cc_local.py --parts cdn, issue #167)

| # | Address | Develified | New |
|---|---|---|---|
| 6 | 0x42dbec (25 bytes, .rodata; its 0 at 0x42dc05 kept) | `firemonkeys.akamaized.net` | `--cdn-host`, exactly 25 characters |

The string's only user is the CDN branch of `GetDefaultDomain` (domain
type 1, environments Live, Stage, ChinaLive and StageAWS):

```
1cf0a00  mov  w0, #0x20 ; bl malloc        new std::string buffer (32 bytes)
1cf0a08  adrp x9 ; add x9, #0xbec          x9 = 0x42dbec
1cf0a0c  adrp x8 ; ldr q0, [x8, #0x420]    q0 = {cap 33, size 25} (0x388420)
1cf0a18  ldur q1, [x9, #9] ; ldr q2, [x9]  25 bytes of the string
1cf0a24  str  q0, [x19]                    size 25, fixed
1cf0a30  strb wzr, [x0, #0x19]             terminator after byte 25
```

The size comes from the constant at 0x388420, which 118 sites share, and
the StageAWS sync branch (`stage-connect.rr3.exos.fm`, also 25 characters)
joins this code at 0x1cf0a14. So neither the constant nor the copy can
change for one host. The tool keeps the length and requires a 25-character
host. No other 16-byte {33, n} constant sits at a page offset of 0x420, so
the `adrp` at 0x1cf0a0c cannot be pointed at another size either.

The domain's port stays 443 (https). b38 and b39 used
`servers.example.org:00443` (port 443 padded with zeros to 25 characters),
and it fails, as below.

The asset GET goes through the same request constructor as sync
(0x1c754a0, called at 0x1cd7c70 with host `AssetManager+0x78`, port
`+0x90` = 443), and its URL builder 0x1c757c4 writes
`scheme + host + ":" + port + "/" + path`. The path already starts with
`/`, so the URL handed to Java `HttpRequest.init` (0x1ce3814) would be
`https://servers.example.org:00443:443//rr3/live/...`. Confirmed in game
2026-10-26 (b39): `CC: DOWNLOADING ASSET … from
[https://servers.example.org:00443:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94a27e46f16cca9cc397ed0210.bin]`,
then `httpCode : 0` within about 10 ms, 12 times
([analysis/asset-download.md](../../analysis/asset-download.md) §5). So
the CDN string must be a host with no port. And it must be 25 characters:
b40 (`servers.example.org` padded with NULs, `--cdn-short`) produced
`https://servers.example.org` and nothing after it (tested 2026-10-26). The same test shows that
`AssetManager` keeps the host it copied at start-up in Live: the switch
to Sandbox (whose CDN host is empty) does not empty it.

Userinfo padding works: b41's `rr3ad@servers.example.org` gave
`https://rr3ad@servers.example.org:443//rr3/live/…` and the game tried
to connect. **Working, b42 (2026-10-27):** `--cdn-host
cdn-assets-01.example.org`, a 25-character name behind Cloudflare; a
missing car pack downloads without WireGuard. Only AssetManager reads the
CDN host, so nothing else moves with it
([analysis/asset-download.md](../../analysis/asset-download.md) §2).

Test: `tools/tests/rr3_cc_local_test.py`.

## Part fallback: Cloudcell asset fallback (rr3_cc_local.py --parts fallback, issue #167)

| # | Address | Develified | New |
|---|---|---|---|
| 7 | 0x39f58d (25 bytes, .rodata; its 0 at 0x39f5a6 kept) | `0037-assets.cloudcell.com` | `--fallback-host`, exactly 25 characters, no port |

When a download from the CDN fails, the game sends
`POST /assetman/assetManDownloadPackHash.php` (0x1cd7154) to Live's
Cloudcell assets domain (type 2). That domain is not built by
`GetDefaultDomain`: the Cloudcell init sets it from this literal when the
setting `CLOUDCELL_FallbackAssetServerEnabled` is 1 or more (default 1):

```
cd2f14  mov  w0, #0x20 ; bl malloc        new std::string buffer (32 bytes)
cd2f24  adrp x9 ; add x9, #0x58d          x9 = 0x39f58d
cd2f30  adrp x8 ; ldr q0, [x8, #0x420]    q0 = {cap 33, size 25} (0x388420)
cd2f34  ldur q1, [x9, #9] ; ldr q2, [x9]  25 bytes of the string
cd2f40  ldr  w20, [GOT 0x1f6e6d8]         port 443
cd2f4c  strb wzr, [x0, #0x19]             terminator after byte 25
cd2f84  ... vtable +0xc0, then +0x38      SetDomain(0 Live, {host, 443, https, type 2})
```

It is the same fixed 25-byte copy as the CDN string (part cdn), so the
same rules hold: exactly 25 characters, no port (the URL builder adds
`:443`). 0xcd2f2c is the only `adrp`/`add` pair that reaches 0x39f58d,
and no data pointer to it was found, so only the asset fallback moves.
The other `cloudcell.com` hosts (sync, multiplayer, stage, sandbox) are
not touched.

Before this part, logcat 2026-10-28 (Tom) showed the fallback in use after
404s from the CDN: `DOWNLOADING ASSET … from
[https://0037-assets.cloudcell.com:443//assetman/assetManDownloadPackHash.php]`,
then `incomplete Download`, httpCode 0. With the part the URL becomes
`https://FALLBACK_HOST:443//assetman/assetManDownloadPackHash.php`. The
server must answer that POST: its body is a BinaryBlob (mode 1, zlib)
of md5 values; the reply the game expects is not known
([analysis/asset-download.md](../../analysis/asset-download.md) §6).
Not tested in game.

Test: `tools/tests/rr3_cc_local_test.py`.

## Part https: https on every port but 80 (issue #1015)

Research and plan: [analysis/cc-https.md](../../analysis/cc-https.md) §1.

Every Cloudcell request goes through the request constructor 0x1c754a0
(args: `x1`–`x3` strings, `w4` port, `w5`, `w6` flags). It stores the port
at `+0x80` and decides https from the port alone, then tail-calls the URL
builder 0x1c756d8:

```
1c75674  cmp  w21, #0x1bb           ; port == 443 ?
1c75680  cset w9, eq
1c75690  and  w8, w9, w19           ; +0xb5 = https & w5
1c756ac  strb w8, [x20, #0xb5]
1c756b0  str  w9, [x20, #0xb0]      ; +0xb0 = https

1c757c4  ldr  w8, [x20, #0xb0]      ; URL builder
1c757e0  csel x1, "http://", "https://"   (by +0xb0)
         ... host, ':', port (+0x80), '/', path
```

Callers: the two `CC_Sync.php` builders (0x1d006e8, 0x1d03608; port from
part sync), `GET /time` (tail call at 0x1c76344; port from sync v2), asset
packs (0x1cd7c70, port 443), a `GET` from a parsed address (0x1ca63a4;
host `+0x30`, port `+0x48`, path `+0x50`), and
`/assetman/assetManGetUserList.php` (0xd4422c, `mov w4, #80`). Forcing
https always would turn that port-80 request into https on port 80, so
the test becomes "port ≠ 80":

| Address | Develified | Part https |
|---|---|---|
| 0x1c75674 | `bf ee 06 71` `cmp w21, #0x1bb` | `bf 42 01 71` `cmp w21, #0x50` |
| 0x1c75680 | `e9 17 9f 1a` `cset w9, eq` | `e9 07 9f 1a` `cset w9, ne` |

8 bytes; both sites were free (`rr3_patch_sites.py find`), now listed as
`rr3_cc_local.py,https`. `+0xb5` gets the same value as for EA's own 443
requests (`w5` is 1 at every caller but the asset download, which passes
its own flag); where it is read was not followed.

With `--port 62002 --parts sync,https`, `check` reads
`Live and Sandbox syncs go to https://servers.example.org:62002/CC_Sync.php
and /time`. The TLS connection itself is made by the game's Java
`HttpRequest` (the "Cleartext HTTP traffic … not permitted" error came
from `CCJ`), so certificates follow the APK's network security config.

Test: `tools/tests/rr3_cc_local_test.py` (exactly these 8 bytes change;
`check`, `contents()` with `+https`; a half-patched lib refused;
`--restore`). **Not tested in game.**

## Sync v2: server time over /time (issue #197)

Research: [analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Why the cached time never refreshes: `/time` gets no answer" (2026-10-22).

`cc::ServerTimeManager` sends `GET /time` on the Cloudcell domain. The path
string is at 0x1cef164 and the URL builder is 0x1c762b8 (its only caller).
The builder gets the domain info from the environment manager and loads the
port from it, then tail-calls the request constructor 0x1c754a0:

```
1c76318  blr  x8                    x0 = host string, x22 = domain info
1c7631c  ldr  w4, [x22, #0x18]      port (443 for every Cloudcell domain)
1c76320  ldrb w5, [x22, #0x1c]
...
1c76344  b    0x1c754a0             request constructor (port in w4)
```

Sync v1 moved the host (same domain) but not this port, so on b20..b42
`/time` went to `https://HOST:443/time` and got no answer (Tom's curl to
`servers.example.org:443/time`, 2026-10-27).

| # | Address | Develified | New |
|---|---|---|---|
| 7 | 0x1c7631c | `c4 1a 40 b9` `ldr w4, [x22, #0x18]` | `mov w4, #PORT`, the same `--port` as #3 and #4 (8080: `04 f2 83 52`; 62002: `44 46 9e 52`) |

A port other than 443 makes the constructor build `http://` (as for
`CC_Sync.php`), so the request becomes `http://HOST:PORT/time`.
`rr3_cc_local.py check` prints `patched v2 (... and /time)`; `contents()`
gives `cc-local=sync@v2=HOST:PORT live+sandbox` (v1 keeps
`cc-local=HOST:PORT live+sandbox`). `--sync-version 1` writes v1, and
`--restore` puts this word back too. A lib whose `/time` port differs from
the `CC_Sync.php` port is not recognised.

**Server:** `rr3_cc_server.py` v5.14 answers `GET /time` (with or without a
query string, with or without `--answer`) with 200, an empty body and
`X-Request-Start: <time.time()>` (seconds, three decimals). The header
callback 0x1cef8a4 takes `strtod` of that header; `SetAveragedTimes`
0x1cefb80 averages up to 5 samples and drops outliers. Check:
`tools/tests/rr3_cc_time_test.py`.

**Untested assumptions:** the reply status and body do not matter (only
the header callback was read); a few samples are enough; once Cloudcell has
a time, 0x14163f4 goes live after its 9 s check and the online multiplayer
cards count down with Override Server Time OFF; 0x1c762b8 builds only
`/time`, so nothing else moves. Devel's server must answer `/time` the same
way, or the request fails as before (no worse than v1).

## Build allowlist (v5.21)

`--build-allowlist FILE` is opt-in and requires `--answer`. The file is
UTF-8, one exact `PRR bNN-channel` label per line; blank lines and `#`
comments are skipped. The shared `tools/rr3_build_policy.py` keeps the set
in memory and checks the file for changes no more often than once per
second. A valid empty list denies all builds. A missing/invalid file fails
startup; if it becomes unreadable or invalid after startup, the live policy
becomes empty (deny all) until a valid file is restored.

**v5.28 (issue #272):** before subsync 68, the handler reads the `User-Agent`
header. `user_agent_tag()` returns the one `[PRR bNN-channel]` in it
(`rr3_build_policy.BUILD_TAG_TEXT_RE`), else None (none, or two tags).
- With a tag, the gate decides on it (`BuildGate.check(key, tag, True)`), and
  an allowed tag is remembered for the player. When subsync 68 names another
  build, the log adds `(68 said PRR bXX)`.
- Without one, the rules below apply unchanged.

Log: `build PRR bNN-channel (ua)`, `(68)` or `(cached)`, with or without
`denied`. Seen on the wire on 2026-11-02:
`User-Agent: RealRacing3/14.0.1 [PRR b48-alpha] Dalvik/2.1.0 (Linux; U;
Android 11; …)`.

For an ordinary sync, the handler unwraps the request, walks the subsync
headers once, and checks type 68. Its payload has opaque framing followed by
a zlib stream. A b47 capture has an additional 8-byte framing header before
the stream (offset 12 rather than 4); the fields are not yet identified, and
the first u32 is not a reliable expanded-size field. `rr3_cc_blob.build_tag()`
supports both stream offsets and inflates at most 256 bytes, where the version line
`RealRacing3/14.0.1 [PRR b47-beta]` starts. The output limit is applied by
zlib, so the 400 KB profile is not fully inflated just to classify a build.
One unique exact embedded label must be found across type-68 records. An
absent, malformed, untagged or conflicting label in a request that contains
type 68 is refused with HTTP 403. A request without type 68 can reuse a
previously accepted label for the same HMAC-keyed player for up to 15 minutes
of inactivity; the server rechecks the live allowlist on every request.
Unknown players and players without a recent accepted label remain denied.
This check runs before `answer_for()` can create a member, update a
username/secret, store results, or issue replies.

When `answer_for()` issues a ghost slot, the slot stores the accepted build
label. `PUT /ghost/<key>` checks that stored label against the current
allowlist before writing the upload, so removing a build also refuses its
outstanding upload keys. Existing unbound slots have no build and are
refused while the option is enabled.

The option does not gate `GET /time` or `/prr/`: the former carries no build
label, while the latter is the independent browser friends service. The
default without `--build-allowlist` preserves v5.20 behavior. This label is
a client assertion; a modified client can claim an allowed value.

## WTT gold: prize list and reward bands (v5.76, issue #193)

**Prize table** (`rr3_wtt_dates.py` v6 `prizes IN OUT.csv`): columns
`event_id,start,end,start_utc,end_utc,lts_index`, one row per sub type 2
record with the WTT flag whose LTS index (the record key, the career
stream index) is in `analysis/wtt-schedule.csv`; start and end are the
record's u32 Unix times; sorted by start. On the file of PR #566 (md5
`1dea66e9…`): 384 rows, first 82870 (2026-11-02 18:05 → 2026-11-10 00:00),
then 74842, 83510, …

**10781 reply** (reader 0x14ca4fc): u32 count, then count × u32 event id.
For member M with player key K at time `now`, the ids are, by end time,
every table row with `end <= now`, `now - end <= days × 86400`, a stored
time of K on that event (`Times.rows`, the same entries the leaderboard
shows) and no entry for that event under M in the record. The record
(`{"<member>": {"<event>": unix time sent}}`, written with a temporary file
and `os.replace`) gets the listed ids. An empty list is still answered
(`00 00 00 00`); a request with no member (id 0 or 1, no key) is not.
`--prize-test` answers its members first, as in v5.39.

**10484 reply for a competition** (payload `05 00 00 00 01 00 00 00
<event> ff ff ff ff`): `0, 0, 8`, then per band string, f32, u32, u32:

| Band | Name | f32 | Rank cutoff (N entries) | Gold (`ttc_rewards_primary_640`) |
|---|---|---|---|---|
| 1 | `TOP 0.1%` | 0.1 | ceil(0.001 N), ≥ 1 | 300 |
| 2 | `TOP 1.5%` | 1.5 | ceil(0.015 N), ≥ 1 | 100 |
| 3 | `TOP 5%` | 5 | ceil(0.05 N), ≥ 1 | 50 |
| 4 | `TOP 10%` | 10 | ceil(0.1 N), ≥ 1 | 25 |
| 5 | `TOP 25%` | 25 | ceil(0.25 N), ≥ 1 | 18 |
| 6 | `TOP 50%` | 50 | ceil(0.5 N), ≥ 1 | 13 |
| 7 | `TOP 75%` | 75 | ceil(0.75 N), ≥ 1 | 8 |
| 8 | `TOP 100%` | 100 | max(N, 1) | 5 |

Second u32: the lap time in ms of the entry at that rank (rows sorted by
lap time), the last entry's when N is smaller, 0 when N = 0. Examples
(`tools/tests/rr3_cc_leaderboard_test.py`): N = 10 gives rank cutoffs
1, 1, 1, 1, 3, 5, 8, 10; N = 2000 gives 2, 30, 100, 200, 500, 1000, 1500,
2000. Untested: band i = tier i (fits the b42 screenshots), the off-by-one
of 0xce16dc ("first band whose cutoff is greater than the rank") with 1, 2
and 10 entries, and whether gold is paid on the phone's own end check.

## Cloud save backups (v5.63, issue #501)

Phase (a) of #501: backups only. **Tested in game 2026-11-09** (Tom, A32, member 1001, `PRR b53-alpha`, CC v5.64). The requests and
their readers are in [analysis/cloud-save.md](../../analysis/cloud-save.md)
(sections 2.1 to 2.4); the spec is the issue.

v5.64 (2026-11-09): the 10660 reply status is **0**, not 1, and 47 gets an
empty list. In Tom's first test (A32, member 1001, v5.63) the slot was
answered but the phone never PUT: the slot reply reader (0x1ce8d88) goes
on only on status 0 (`cbz` at 0x1ce8de4), the opposite of the ghost slot
10695. On any other status it calls the failure callbacks, the game shows
"Cloud save failed" and refreshes its list (47).

Off by default. `--cloud-save` (needs `--answer`) makes a `CloudSaves`
store; without it none of the steps below happen and every request is
handled exactly as in v5.62.

Options:

| Option | Default | Meaning |
|---|---|---|
| `--cloud-save` | off | turn cloud save phase (a) on |
| `--cloud-save-dir DIR` | `data/saves` | folder for the saves (private) |
| `--cloud-save-max-bytes N` | 9437184 (9 MB) | largest `PUT /save/<key>` body |
| `--cloud-save-versions N` | 3 | versions kept per member (a pinned one is extra, v5.65) |
| `--cloud-save-days N` | 7 | v6.55 (#979 D7): also keep each member's newest version of each of the last N UTC days, today included; 0 = only `--cloud-save-versions` |
| `--cloud-save-restore FILE` | none | v5.65: member ids (one per line, `#` comments, read again when the file changes) whose 47 gets their newest version and a download URL; needs `--cloud-save` |

(Named `--cloud-save-*` and not `--saves`, which would be one letter away
from `--save`, the option that records every request body.)

Steps:

1. **10660/5638, upload slot.** Payload u32 flag, str, str: only its length
   is logged. Reply, same layout as the ghost slot 10695 but with the
   opposite status: `u32 0, str key, str URL` (`SAVE_SLOT_OK`; 0 = go on
   and PUT, anything else = failure; v5.63 sent 1), URL = `<--ghost-url or http://Host>/save/<key>`. The key is 32
   hex characters, one use, dropped after 1 hour (`SAVE_SLOT_TTL`); a
   member holds at most 2 open keys (`SAVE_SLOTS_PER_MEMBER`, a new one
   drops the oldest), all members 64 (`SAVE_SLOTS_MAX`). Keys are kept in
   `<dir>/slots.json`, so they survive a restart. Since CC v7.12 (#1413
   F2), a change only marks `slots.json` and the data writer writes it
   (every ~5 s and at stop), outside the server lock and the saves lock.
   A crash loses at most those seconds of keys; the phone then gets 404
   and asks again. The sync has passed every
   gate before `answer_for()` runs (blocklist, build allowlist,
   attestation when enforced). A player without a player key (no Android
   or Synergy id, member 1) gets no slot: the 10660 is left unanswered and
   logged `no player key`.
2. **`PUT /save/<key>`.** Its own body limit (`body_limit()`:
   `--cloud-save-max-bytes`); every other PUT keeps 1 MB and syncs 8 MB. A
   blocked member (blocklist) gets 403, a key whose build is no longer
   allowed 403, an unknown or used key 404, an empty or too large body 413.
   Otherwise the key is used up and the body is stored **as received**
   (BinaryBlob mode 1, zlib, as the game wraps it) in
   `<dir>/<member>/<YYYYMMDDTHHMMSSffffffZ>-<md5>.bin`:
   - same md5 as the newest file of that member: not stored, still 200;
   - else written to `.<name>.tmp`, fsynced, renamed, the folder fsynced;
     only then are the versions not kept deleted (`trim()`). Kept: the
     newest `--cloud-save-versions` (3); since v6.55 (#979 D7) also the
     newest of each of the last `--cloud-save-days` (7) UTC days, today
     included, by the UTC time in the file name; the pinned version and
     the preset base (not counted). So at most about 11 per member: 3 +
     6 earlier days + pin + base. With an upload on every close (#1097),
     3 versions cover only the last few sessions; the daily ones give a
     week to go back. Files of days older than that go at the member's
     next upload or pin, not on a timer.
   The file is written outside the server's lock (the store has its own),
   so a 9 MB upload doesn't hold other requests. Since CC v7.12 (#1413
   F2), it is also written outside the store's own lock (`store_upload()`):
   - The write, the fsync and a `save_check` of the new version run
     before the saves lock is taken.
   - Under the lock run only the rename, the iPhone mark, the check
     result into the cache (so the next 47 doesn't unpack the file under
     both locks) and `trim()`.
   - The folder's fsync comes after.
   - Before, a slow disk kept the saves lock busy, and syncs with 10660,
     10661, 47 or 22 (and link) wait for it inside the server lock. `--save` never records a
   save PUT's body. Answer 200 (the phone takes 200..204 as done).
3. **10661/5639, upload done.** The payload starts with the slot key (str);
   the rest is only measured. Reply `u32 1`; the key is dropped. The log
   says whether the key was uploaded, never uploaded or unknown.
4. **22/2816, corrupt-save report.** Payload u32 bool, u32 bool, u32 size +
   save, str, str, u32 0, str. The save (as sent) goes to
   `<dir>/<member>/corrupt/`, same naming and same-as-newest rule, at most
   3 kept (`SAVE_CORRUPT_KEEP`), not counted toward the versions. Reply:
   an empty answer (its reader 0x1ce8c54 is not traced). The sync limits
   are not raised. The first test measured a save upload at about 573 KB
   wrapped and 746,924 bytes unpacked, so a corrupt-save report with that
   save inline should fit the limits (22's real size is not measured). A
   report over the 4 MB unpacked limit is refused as before (`decode failed: zlib size …
   over the limit`), and with `--cloud-save` the log adds the subsync types
   whose headers lie in the first 64 KB unpacked (`subsyncs seen: 22;
   corrupt-save report 22 refused for size`). A body over 8 MB is refused
   before it is read, so it can't be named.
5. **47/7277, list (v5.64):** a player with a key and member id gets a
   valid empty list, exactly 12 zero bytes (`SAVE_LIST_EMPTY`): u32 A 0,
   u32 B 0, u32 N 0. The reader (0x1ce9fb8) takes B ≠ 1 as ok with no
   saves (0x1cea6a4); unanswered it reads an empty blob and reports a
   failure. Without `--cloud-save`, `answer_for()` drops any 47 answer.
   **v5.65 (#514), restore:** a member listed in `--cloud-save-restore`
   who has a stored version gets one row instead (`save_list_reply()`;
   layout in [analysis/cloud-save.md](../../analysis/cloud-save.md) §2.3):
   `u32 0` (A), `u32 1` (B: a list), `u32 1` (N), `str "save"`, `u32 1`
   (M), then the entry `u32 0` (flag), `u32 id` (the first 8 hex digits of
   the version's md5), `u32 time` (its upload time from the file name,
   Unix seconds), `str ""` (meta: empty, so the row reads "Last Uploaded"
   with no progress and the game's own "better save" prompt shouldn't
   fire), `str ""`, `u32 0, 0, 0`, and the tail `str
   <--ghost-url or http://Host>/save/<key>`. The game shows only the first
   entry of the first save, so CC offers one version: always the
   **newest** in the member's folder. The key is one use, dropped after
   1 hour (`SAVE_RESTORE_TTL`), at most 2 per member and 64 in all, kept
   in `slots.json` under `restores` with the member, the file and the
   build of the sync. A member not listed, or with no version, gets the
   empty list; the log says which (`save list: empty (no version
   stored)`).
   **`GET /save/<key>` (v5.65):** the key is used up first. Blocked member
   (blocklist) 403, a build no longer allowed 403, an unknown or used key
   404, a file that is gone 404; otherwise 200, `application/octet-stream`,
   the stored bytes unchanged (read and sent outside the server lock).
   Once the whole body is written, the version is **pinned**: `pins.json`
   `{"<member>": "<file>"}`, written to a temporary file, fsynced and
   renamed. The pinned file is skipped by the rotation and not counted in
   `--cloud-save-versions`; a new pin returns the old one to the rolling
   versions, so it goes at the next rotation unless it is one of the
   newest 3 or the newest of its day in the last 7 days (v6.55). If sending fails, nothing is
   pinned. Log: `GET save: member M: <file>, N bytes md5 …; pinned <time>
   (was <time>), K rolling -> 200`, never the content.
   **Integrity checks (v5.70, #514):** `save_check(body, name)` runs
   before a version is offered (47) and again on the bytes about to be sent
   (GET), and refuses:
   1. an md5 that differs from the one in the file name;
   2. a BinaryBlob mode other than 1, or a wrong checksum;
   3. a zlib stream that doesn't end, or unpacks to a size other than the
      header's (it unpacks at most the declared size + 1);
   4. a bundle other than `u32 2, u32 3` + exactly `character.2.dat`,
      `player_profile.2.dat`, `nrc.bin.2.dat` with nothing left over
      ([analysis/cloud-save.md](../../analysis/cloud-save.md) §2.6), or a
      `character.2.dat` whose decrypted header isn't magic `0xabcffcba`,
      version 5 and its own length, or whose last byte isn't the XOR of the
      decrypted bytes before it (`dat_check`). The key is EA's save key,
      read at start from the player's own lib (`--save-key-lib LIB`) or a
      key file (`--save-key-file FILE`) the way `tools/rr3_dat.py` reads it
      (v6.97, #1346). Without it, the header and checksum checks are
      skipped, CC prints `[----] WARNING: no save key ...` at start, and
      v6.98 (#1350) still refuses a `character.2.dat` under 21 bytes (an
      empty one too).

   47 offers the newest version that passes, so a damaged newest one falls
   back to the one before it; none passing gives the empty list. A GET of a
   version that fails (damaged after the 47 answer) gets 404 and nothing is
   pinned. Failing files are never deleted or renamed. Each failure is
   logged as `save check failed: member M: <file>: <reason>`, never the
   content. For 47, results are remembered per file by size and mtime, so
   a version is unpacked once. A check takes about 90 ms for a 745 KB save
   (mostly the BinaryBlob checksum).
   **48/809 (download):** never answered (the entry has a URL, so the game
   GETs instead, 0x1ce926c).
6. **10555/5757 (validate):** never answered. `answer_for()` drops any
   answer for 10555 and 48 before building the reply. In a reply that
   answers other subsyncs, 10555's slot is empty, which the game reads as
   "valid" (0x1ceab68); 0 would delete the player's progress.
7. **Log** (one line per upload): `PUT save N bytes: member M: N bytes md5
   … (blob mode 1, unpacks to … bytes): stored | same as newest, K
   version(s) -> 200`. Never the content.

Files are only ever keyed by member id, never by GAID, Android id or
device id. A member moved with `rr3_member_move.py` does not take their
saves along yet: move `<dir>/<old>/` by hand.

First test in game (2026-11-09, Tom, A32, member 1001, `PRR b53-alpha`,
v5.64): three uploads, each `PUT save … stored -> 200`, 10661 `uploaded`,
47 `(save list: empty)`; logcat `PUT request […/save/<key>]` 4 ms after
`SubSync Received: 10660`, then `PUT complete [Succeeded=True]`. Each
upload was about 573 KB (746,924 bytes unpacked) and had a different md5,
even minutes apart. The game shows "Cloud save in progress" for a second
or two, then nothing (no error), and the Cloud Save screen says "No games
have been saved": that is the empty 47 list, as phase (a) intends. Logs and table: [analysis/cloud-save.md](../../analysis/cloud-save.md) §7.

Restore test in game (2026-11-09, Tom, A32, member 1001, `PRR b53-alpha`,
v5.65, `--cloud-save-restore` listing 1001): 47 offered the newest version;
"Restore To Device" asked first, then `GET save … -> 200` and the pin; the
game sent 10555 twice right after (unanswered, so "valid") and reloaded
with the restored career. Two uploads afterwards were stored, the pinned
version stayed, the oldest rolling one went. Details:
[analysis/cloud-save.md](../../analysis/cloud-save.md) §8.

Check: `tools/tests/rr3_cc_cloudsave_test.py`.


## https on the same port (v6.62, issue #1015)

What `rr3_cc_server.py` v6.62 does with `--tls-cert FILE --tls-key FILE`
(Tom, 2026-11-25: https on 62002 next to http, our own CA).

**Start.** `--tls-cert` and `--tls-key` go together (one alone: CC
exits). `TlsCerts.load()` builds an `ssl.SSLContext(PROTOCOL_TLS_SERVER)`
with `minimum_version = TLSv1_2` and `load_cert_chain(cert, key)`; any
error stops CC before it listens. It logs
`tls: certificate loaded: FILE (CN …), valid until YYYY-MM-DD HH:MM UTC`
(read with the `cryptography` package, else CPython's own decoder), and
`tls: WARNING …` when fewer than 30 days are left. The start line reads
`Listening on http://BIND:PORT/ and https (TLS 1.2+, same port)`.

**Each connection** (`Handler.setup()`, in the connection's own thread
after `process_request` gave it a slot and passed the per-IP cap):
1. socket timeout `TLS_PEEK_S` (10 s), `recv(1, MSG_PEEK)`;
   - nothing in 10 s: closed, logged `connection from IP sent nothing in
     10 s, closed: N so far` (1st, 10th, 100th, every 1000th). Before
     v6.62 such a connection waited `TIMEOUT_S` (30 s) and was closed
     with no answer, so this only frees the slot sooner;
   - closed by the client: dropped quietly.
2. first byte not `0x16`: plain http on the same socket, exactly as
   before (the peeked byte is still in the socket).
3. `0x16`: `wrap_socket(server_side=True)`, then `do_handshake()` with
   timeout `TLS_HANDSHAKE_S` (10 s). A failure is logged as `tls:
   handshake from IP failed: N so far (reason)` (same rate limit), the
   TLS socket is closed and the connection dropped.
4. The rest of the handler is unchanged on the TLS socket: `TIMEOUT_S`
   per read, the `REQUEST_S` deadline, keep-alive (`--keepalive-s`),
   64 KB pieces (`WRITE_CHUNK`, `ASSET_PIECE_S` for assets), the slots
   and `release()`. Two small changes make them TLS-safe: `finish()`
   closes the TLS socket (the server's own close reaches only the plain
   socket the wrapper detached), and `deadline()` uses
   `socket.socket.shutdown` (the plain socket call) so a running TLS
   read sees EOF.

A dropped connection raises `OSError` from `setup()`; the server's
`handle_error` ignores it and `process_request_thread` still calls
`release()`, so the slot and the per-IP count come back.

**Reload.** A thread checks both files' mtime and size every
`--tls-reload-s` (default 300 s). Changed: a new context is built and used
for connections accepted after it (open connections keep theirs), logged
`tls: certificate reloaded: …` with the end date. A pair that fails (for
example the key written before the chain) logs `tls: reload of … failed,
keeping the old certificate` once, and is tried again at the next
change. The under-30-days warning is repeated once a day.

**Ghost and cloud-save URLs.** `url_base(url, host, tls)` replaces
`self.url or f"http://{host}"` in `Ghosts.new_slot` (10695),
`CloudSaves.new_slot` (10660) and `CloudSaves.list_reply` (47's GET
URL). Over TLS, `http://` at the start becomes `https://`; host and port
stay. On the box `--ghost-url http://servers.example.org:62002` gives
b62 `https://servers.example.org:62002/ghost/<key>` and older builds the
same `http://` URL as before. A `--ghost-url` already `https://` is
left as it is for both. `answer_for(…, tls=)` passes the flag through.

**Log.** In `handle_any` the request's time stamp gets ` tls` for a TLS
connection, so every per-request line shows it: `[0042] 12:00:01.234 tls
POST /CC_Sync.php …`, `[0043] … tls GET /time -> …`, ghost and save PUTs
and GETs, `/prr/attest`, `/prr/update`. The saved `.txt` of `--save`
gets it too (`time: … tls`).

**Also in v6.62.** `end_headers()` read `self.path` before checking
it existed; a request line that isn't http (port scanners, or a TLS alert
on a plain socket) made a traceback instead of a 400. It now uses
`getattr`.

**Deploy (box).** Files in `/srv/rr3/tls/`: `server-chain.pem` and
`server.key` (mode 0600, owner `user`). Add `--tls-cert
/srv/rr3/tls/server-chain.pem --tls-key /srv/rr3/tls/server.key`
to CC's start line. Check:
`curl -i --cacert prr-ca.pem --resolve servers.example.org:62002:<ip>
https://servers.example.org:62002/time` (200, `X-Request-Start`) and
`curl -i http://<ip>:62002/time` (plain still answers). Renewal: replace
both files; no restart.

**Test.** `tools/tests/rr3_cc_tls_test.py` makes a throwaway CA and
server certificate with `cryptography` and checks: https and plain
`/time` on one port, TLS 1.2 minimum, a wrong-CA client refused and
logged, a silent client and a half handshake blocking nobody and giving
their slot back, keep-alive over TLS, https/http ghost and save URLs, a
200 KB save sent back in pieces over TLS, reload (new pair, broken pair,
the thread), the end date and warning, the `tls` log marker, and that
`main()` refuses a lone `--tls-cert` and a pair that doesn't load.
