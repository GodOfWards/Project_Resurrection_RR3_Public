# The servers: every flag, endpoint, request and file

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary and index: [server.md](../server.md). This page is the reference
for what our two servers answer, read from the code of **CC v6.85**
(`tools/rr3_cc_server.py`) and **MP v0.50** (`tools/rr3_mp_server.py`) on
`main`, 2026-12-01. `line` is the line in that file at those versions; it
moves with every change, so search for the flag or path when the numbers
no longer match. What the box actually runs (its `cc.args` / `mp.args`)
is in server-box.md; `tools/rr3_box_check.py` prints
it from the box.

When a server change adds a flag, an endpoint, a subsync answer or a data
file, add its row here in the same PR.

**Contents:** [CC](#cc-toolsrr3_cc_serverpy-v685): flags, HTTP endpoints,
Cloudcell subsyncs, data files, threads and ports.
[MP](#mp-toolsrr3_mp_serverpy-v050): flags, ports, messages, files, link
to CC. [Other parts](#other-parts): `rr3_cc_blob.py`, `rr3_cc_local.py`,
config examples, start files.

## CC: `tools/rr3_cc_server.py` v6.85

Structure: argparse in `main()` (17131-17653), the request handler
`make_handler()` (15987-16990), the site API `web_answer()` (15076-15456),
the Cloudcell answers `answer_for()` (13194-13512), start-up (17654-18227).
Version history: the comment block at lines 556-2193, `VERSION` at 2194.
Imports: `rr3_build_policy` and `rr3_custom_rooms` (needed to start),
`rr3_cc_blob` (needed for `--answer`), `rr3_attest` (attestation; needs
`cryptography`, which is why CC runs from `venv/`), `rr3_member_move`
(member move and link). CC reads no environment variables.
Since v6.99 (#1353) `rr3_attest` and `rr3_cc_update` are optional plugins
([CC plugins](#cc-plugins)); the line numbers below are v6.85's.

### CC plugins

v6.99 (#1353, part of #1343). `PLUGIN_MODULES = ("rr3_attest",
"rr3_cc_update")`: `main()` imports each one whose file is next to
`rr3_cc_server.py` (`plugin_modules()`), in that order, before the
argument parser. A plugin that `requires` a missing one stops CC:
"rr3_cc_update.py is a plugin that needs rr3_attest.py next to
rr3_cc_server.py".

v7.0 (#1357): that refusal comes only when CC is going to serve
(`plugin_unmet()`, `plugin_refused()`, `report_mode()`): `--help` and the
report modes run, and a plugin whose required one is missing is not set
up. A plugin file must carry `CC_PLUGIN["api"] == PLUGIN_API` (1); a
file without it (a partial deploy: `rr3_attest.py` v1.7 has no
`CC_PLUGIN`, v1.8 and `rr3_cc_update.py` v1.0 no `"api"`) stops CC, before
`--help`, with one line: "rr3_attest.py v1.7 is not a plugin for
rr3_cc_server.py v7.0 (its plugin API: none; this CC needs 1,
rr3_attest.py v1.9): copy the rr3_attest.py of this CC's release next to
it, or remove rr3_attest.py" (`PLUGIN_NEEDS` names the version). A
plugin's answer writes its body with the handler's `body()` (v6.86, #1294
K4), so HEAD gets the status and headers only; v6.99's plugins wrote it
with `wfile.write()`, and the extra bytes after a HEAD answer broke the
next answer on Caddy's keep-alive connection.

What a plugin module gives CC:

| name | what CC does with it |
|---|---|
| `CC_PLUGIN` | `{"name", "api", "step", "requires", "metrics_reasons", "doc"}`: `api` = `PLUGIN_API` (v7.0), the start step its set-up is timed in (`attestation`, as before), the modules it needs, its refusal reasons (added after `blocked`, `build`), its `--help` paragraphs (put back before "Secret reset", so `--help` reads as in v6.98) |
| `cc_add_args(parser, cc)` | its flags, added after `--admin-key` |
| `cc_refused(args)` | optional: a flag check run with CC's own (`--update-rules needs --answer`) |
| `cc_setup(args, cc, ctx)` | after the admin key is loaded; returns the hooks object, kept in `PLUGINS`; `ctx` = trusted sigs, admin key, log, the plugins set up before it |

The hooks object may have any of these; CC calls one only when a plugin
has it (`plugin_hooks(name)`), so without plugins nothing happens there:

| hook | where CC calls it |
|---|---|
| `bind(env)` | `make_handler()`: the stores (times, friends, blocklist, build policy, admin key, news_last); per-server state starts here |
| `raw_routes` / `routes` | `handle_any()`: a path answered before the body is read (`/prr-gate/asset`) / after it (`/prr/attest`, `/prr/attest/challenge`, `/prr/api/att/check`, `/prr/update`, `/prr/update/report`) |
| `sync_check(h, i, now, body, sync)` | a sync past the build gate: True = it answered (the 403 or news-only refusal of `--attest-enforce`) |
| `sync_passed(h, sync)` | after the admit file is written (the asset gate's IP grace) |
| `sync_note(h, sync)` | the sync's log line (` att devel (tee, locked)`) |
| `asset_check(h, i, now)` | CC's own `asset_list_updates` (the gate, log only or 403) |
| `start_note()` | the start line (key attestation, asset gate) |
| `data_savers()`, `mem_roots()`, `mem_handler()` | the data writer (attest state), the `mem:` line |
| `status_fields()` | `/prr/api/status` (`"update"`) |
| `skip_update_callout(member, now)` | 10715: no callout for a phone with the updater |
| `Friends.reset_proofs` | set by `bind()`: the proofs of a reset request's new secret (`get`, `forget`) |

Without a plugin: its flags are unknown, its paths (`PLUGIN_PATHS`)
answer 404, a reset request has no `"proof"` and no proof warning,
`/prr/api/admin/stats` lists only CC's reasons in `"refused_reasons"`.
`--admin-key FILE` (alias `--att-admin-key`) and `load_key_file()` are
CC's own since v6.99 (they were `rr3_attest`'s); the key is loaded with
`--answer`, as v5.91..v6.98 did whenever `rr3_attest.py` was there.

### CC 1. Command-line flags (157 `add_argument` calls)

`D/x` = default path is `<tools dir>/data/x` (next to the script). "needs --answer"
means main() exits without it; "(ignored w/o --answer)" means it is accepted but does
nothing without `--answer` (no error). Constant defaults resolved from their definitions.
**v6.86 (#1294):** the rows marked "v6.86" changed after this table was read from v6.85
(their line numbers are v6.85's). The flags that did nothing without `--answer`
(`--asset-update`, `--asset-test`, `--liveries`, `--news`, `--server-vars`,
`--update-callout`, `--race-teams`, `--race-teams-test`, `--custom-rooms`) now refuse to
start without it when given on the command line (`start_refused()`; not in a report
mode); `--ghosts off` and `--omp-results off` refuse a normal start.

#### CC 1a. Listener, connections, TLS, request saving

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17133 | `--port` | 62002 (v7.01, #1362; was 8080) | listen port (HTTP, and HTTPS on the same port with --tls-cert); `rr3_repoint.py`'s CC port. A lib from `rr3_cc_local.py` alone: `--port 8080` | help text since v6.86 |
| - | `--site-host` | `site.example.org` (`SITE_HOST`) | the site named in the login code popup (was `CODE_HOST`), the room popups (`ROOM_JOIN_TEXT`), the invite popups (`INVITE_NEWS_TEXT`, `_IOS`) and the clubs' `.ics` UIDs (`rr3_clubs.py` v1.2 `Ctx.site_host`); a scheme, path or space stops CC with one line (`site_host_refused()`, in `start_refused()`) | v7.01 #1362 |
| 17134 | `--bind` | 127.0.0.1 | listen address; 0.0.0.0 for other devices | - |
| 17137 | `--out` | `<tools>/logs` | folder for saved requests (only with --save) | - |
| 17139 | `--status` | 503 | HTTP status for any request not answered | - |
| 17140 | `--max-connections` | 256 (`MAX_CONNECTIONS`, 4401) | phone connections handled at once; more closed | v5.10; 256 since v5.83 |
| 17142 | `--mem-s` | 3600 (`MEM_S`) | "mem:" log line + malloc_trim every S s; 0 = off | v5.89 #664 |
| 17145 | `--tls-cert` | none | PEM chain; with --tls-key the port also speaks TLS (first byte 0x16) | v6.62 #1015 |
| 17150 | `--tls-key` | none | private key for --tls-cert | v6.62 #1015 |
| 17152 | `--tls-reload-s` | 300 (`TLS_RELOAD_S`) | cert/key change check interval | v6.62 #1015 |
| 17322 | `--lock-watch-s` | 10 (`LOCK_WATCH_S`) | log the server lock's holder (thread, request, stack) once a hold reaches S s, again every 30 s (`LOCK_WATCH_EVERY_S`), and its length at the release; 0 = off | v6.87 #1295 (line number v6.87) |
| 17155 | `--keepalive-s` | 2 (`KEEPALIVE_S`) | idle wait for next request; 0 = close after each; max 30 (`TIMEOUT_S`) | v5.83 #248 |
| 17159 | `--listen-queue` | 512 | listen backlog | v5.83 #248 |
| 17162 | `--per-ip` | 0 (`PER_IP`) | phone connections per IP; 0 = no cap | v5.83 #248 |
| - | `--rate-mode` | log (`RATE_MODE`) | request rate limits (sync, IP, link codes' global cap): log = counted in a once-a-minute `rate:` line only; enforce = 429 (Retry-After 10); off | v7.04 |
| - | `--sync-rate` / `--sync-burst` | 2 / 60 (`SYNC_RATE`, `SYNC_BURST`) | syncs a second per player key (sustained) and at once; a sync with no key counts under its IP; 0 = off | v7.04 |
| - | `--ip-rate` / `--ip-burst` | 20 / 200 (`IP_RATE`, `IP_BURST`) | syncs, site, save and ghost requests a second per IP and at once (not `/time`, assets or plugin routes); 0 = off | v7.04 |
| 17165 | `--local-connections` | 64 | separate slots for 127.0.0.1/::1 (Caddy); 0 = shared pool | v5.81 #248 |
| 17250 | `--save` | off | save every request body/headers (+ `-reply.bin`) in --out | v5.1 (off by default) |
| 17253 | `--no-save` | off | no-op, kept for old command lines (mutually exclusive with --save) | v5.1 |

#### CC 1b. Core answering, players, times, ghosts, mail

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17169 | `--answer` | off | answer syncs (leaderboards, results, ghosts, friends site, ...); needs rr3_cc_blob.py | base |
| 17171 | `--name` | none | name for players with no --names entry and no username | - |
| 17174 | `--names` | none | JSON {id: name}, re-read per request (mtime-cached, 3746) | - |
| 17176 | `--tag` | PRR | team tag `[TAG]` | - |
| 17177 | `--times` | D/rr3-leaderboard.json | stored best times | - |
| 17180 | `--usernames` | D/rr3-usernames.json | in-game usernames by player key | - |
| 17182 | `--username-claims` | D/rr3-username-claims.json | which member holds each username | v5.74 #178 |
| 17184 | `--members` | D/rr3-members.json | member ids by player key | #95 |
| 17186 | `--server-key` | `<tools>/server.key` | HMAC secret for player keys; created on first start | - |
| 17189 | `--times-cleared` | D/rr3-times-cleared.jsonl | cleared times/ghosts log for undo | v5.90 #639 |
| 17192 | `--event-names` | D/event-index.csv | event names/tracks for site My times + WTT board | v5.90 |
| 17195 | `--wtt-plan` | D/wtt-plan.csv | WTT week track/cars for site WTT board | v6.15 #362 |
| 17199 | `--ghosts` | D/ghosts | ghost folder; `off` only in a report mode, a normal start refuses (v6.86) | #94 |
| 17201 | `--ghost-url` | Host header | base of ghost (and cloud-save) upload URLs | - |
| 17240 | `--mail` | D/rr3-mail.json | "someone beat your time" mail | v5.6 |
| 17242 | `--mail-all` | off | mail every passed player, not only PRR friends | v6.0 #703 |
| 17245 | `--rivals` | off | **ignored** since v5.30 (stored in `Times.rivals`, never read) | v5.30 |
| 17246 | `--skip-queued` | off | accept a player's first multi-result upload without storing | - |
| 17556 | `--events` | none | store results/ghosts only for event_ids in this CSV | - |
| 17559 | `--cars` | D/car-index.csv | refuse results/rows/ghosts with car ids not in list | v5.45 |
| 17564 | `--no-cars` | off | check only car >= 0 | v5.45 |
| 17566 | `--new-players-per-ip` | 10 | new players one IP may add per hour; 0 = no cap | v5.12 |
| 17586 | `--shadow-other` | off | shadow players on non-trusted APK sigs; needs --trusted-sig(s) | v5.13 |
| 17633 | `--shadowed` | D/rr3-shadowed.json | shadowed players' keys | v5.13 |

#### CC 1c. Cloud save

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17203 | `--cloud-save` | off | 10660/10661/22/47, PUT/GET /save/<key>; needs --answer; v6.86 help: 47 offers restores to --cloud-save-restore members (all with --cloud-save-restore-all), others an empty list | v5.63 #501 |
| 17208 | `--cloud-save-dir` | D/saves | saves by member | v5.63 |
| 17210 | `--cloud-save-max-bytes` | 9 MiB (`SAVE_MAX`) | largest save PUT | v5.63 |
| 17212 | `--cloud-save-versions` | 3 | versions kept per member | v5.63 |
| - | (constants) | 256 / 300 s (`SAVE_SLOTS_MAX`, `SAVE_SLOT_YOUNG_S`) | open save upload keys in all (was 64); another member's key younger than 300 s is never dropped: when all are, the 10660 gets status 1 | v7.04 |
| 17214 | `--cloud-save-days` | 7 | also keep newest per UTC day for N days | v6.55 #979 D7 |
| 17217 | `--cloud-save-presets` | none | preset character.2.dat list for the site; needs --cloud-save | v5.72 #530 |
| 17221 | `--cloud-save-restore-all` | off | every member gets restores (not iOS); needs --cloud-save | v5.73 #530 |
| 17225 | `--cloud-save-restore-cross` | off | drop own-platform filter (untested); needs --cloud-save | v6.65 |
| 17231 | `--cloud-save-restore-ios` | off | iPhones get restores too; needs --cloud-save-restore-all | v6.65 |
| 17236 | `--cloud-save-restore` | none | member-id file that gets restores; needs --cloud-save | v5.65 #514 |
| 18413 | `--save-key-lib` | none | the player's own libRealRacing3.so (.gz fine) to read EA's save key from at start (`rr3_dat.find_key`); without it or `--save-key-file`, the character.2.dat header and checksum checks are skipped, presets are off and CC prints a WARNING line at start (v6.98: too-short files still refused) | v6.97 #1346, v6.98 #1350 |
| 18417 | `--save-key-file` | none | the save key as 64 raw bytes or 128 hex digits, instead of `--save-key-lib` | v6.97 #1346 |

#### CC 1d. Online multiplayer (OMP), rooms, ratings

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17416 | `--omp` | none | OMP schedule JSON: answer 10536/10548/10626/10532/10785; needs --answer; read at start only | v5.0 #86 |
| 17418 | `--omp-data` | none | decrypted onlinemp.dat: check group keys at start; kept for room_cars | - |
| 17554 | `--omp-groups` | none | print groups of an onlinemp.dat, exit (tool mode) | - |
| 17255 | `--omp-invites` | D/rr3-omp-invites.json | OMP invites from 10455 (private 0600) | v5.56 #427 |
| 17258 | `--omp-private-rooms` | D/rr3-omp-private-rooms.json | MP's open private rooms (read) | v5.56 #427 |
| - | `--omp-game-addr IP:PORT` | none: `host`/`port` of `--custom-rooms-live` | MP's game server; a 10455 whose link names another address is refused, a kept invite carries this address (`OmpInvites.mp_addr()`); neither known: every invite refused; a name or bad port stops CC | v7.03 (threat model §3.3) |
| 17261 | `--omp-selector-rooms` | D/rr3-omp-selector-rooms.json | MP's locked Race Selector rooms (read) | v5.60 #469 |
| 17265 | `--custom-rooms` | D/rr3-custom-rooms.json | admin custom rooms; `off` = none; given on the command line it needs --answer (v6.86; the default file does not) | v6.60 #1109 |
| 17269 | `--custom-rooms-players` | D/rr3-custom-rooms-players.json | written: players' site-made rooms; `off` = no player rooms | v6.78 #1227 |
| 17273 | `--custom-rooms-live` | D/rr3-custom-rooms-live.json | MP's live custom rooms (read) | v6.60 #1109 |
| 17275 | `--custom-rooms-cars` | D/rr3-custom-rooms-cars.json | written: each entry's car ids for MP | v6.60 #1109 |
| 17278 | `--rr3-link-build` | 62 | first Android bNN with rrtv-link@v2 (rr3:// links, site Join popup) | v6.64 #1109 |
| 17282 | `--news-poll-build` | 62 | first Android bNN with news-poll@v1 | v6.67 #1109 |
| 17288 | `--news-poll-hold-s` | 120 | seconds a popup keeps its id for news-poll builds | v6.67 |
| 17292 | `--omp-contact-build` | 57 | first Android bNN with omp-contact; contact only if all starters >= | v6.04 #471 |
| 17296 | `--omp-card-build` | 0 | first bNN with omp-leaguecard@v1 (league card in 10536, pick in 10548) | v6.36 #961 |
| 17300 | `--omp-card-tracks-build` | 0 | first bNN with omp-leaguecard@v6 (titles/tracks fields 18, 41-43) | v6.48 #961 |
| 17304 | `--omp-rooms-build` | 0 | first bNN with omp-leaguecard@v9 (ROOMS tab list) | v6.70 #1109 D1 |
| 17309 | `--rr3-link-ios-build` | 0 | iOS iNN for rrtv-link@v2 | v6.65 |
| 17313 | `--omp-card-ios-build` | 0 | iOS iNN for league card | v6.65 |
| 17318 | `--omp-contact-ios-build` | 0 | iOS iNN for contact | v6.11 #471 |
| 17322 | `--omp-slipstream-build` | 0 | first bNN with omp-slipstream@v1 | v6.82 #1254 |
| 17395 | `--omp-groups-ios-build` | 0 | iPhones iNN >= N get Android OMP groups; needs --asset-update-ios | v6.73 (v6.81) |
| 17420 | `--omp-rating-test` | off | made-up rating columns in FinishedMatch rows | v5.43 #262 |
| 17425 | `--ratings` | off | OMP ratings mode off/shadow/on | v5.79 #263 |
| 17429 | `--ratings-start` | none | YYYY-MM-DD; shadow turns on at 00:00 UTC that day | v5.79 #263 |
| 17433 | `--ratings-file` | D/rr3-omp-ratings.json | real ratings | v5.79 |
| 17435 | `--ratings-shadow-file` | D/rr3-omp-ratings-shadow.json | shadow ratings (+ `.jsonl` room log) | v5.79 |
| 17438 | `--ratings-report` | none | print ratings report of a file, exit (tool mode) | v5.79 |
| 17441 | `--omp-matches` | D/rr3-omp-matches.json | open OMP matches, reloaded at start | v5.47 #360 |
| 17444 | `--omp-results` | D/rr3-omp-results.jsonl | settled OMP races, appended; `off` only in a report mode, a normal start refuses (v6.86) | v5.47 #360 |
| 17468 | `--omp-leagues` | D/rr3-omp-leagues.json | league picks / served league (MP reads it) | v5.48 #264 |
| 17720 | `--omp-league-cars` | D/rr3-omp-league-cars.json | written: each league's car ids (this window + last 20 min) for MP's public car check; `off` | v6.88 #1271 |
| 17472 | `--omp-classes` | D/rr3-omp-classes.json | written: classes of current/next window for MP; `off` | v6.22 #327 |
| 17476 | `--mp-status` | D/mp-status.json | MP status file (read; stale > 60 s ignored) | v5.71 #542 #374 |
| 17480 | `--mp-laps` | D/mp-laps.jsonl | MP lap lines (read, tail); `off` | v5.95 #638 S1 |
| 17484 | `--replays` | D/replays | MP replay folder (read); `off` | v5.99 #691 |
| - | `--replays-cache` | D/replays-index.json | replay summaries kept across restarts; `off` | v7.05 #1413 |
| 17541 | `--omp-speed-report` | off | print OMP speed report from replays, exit | v6.31 #914 |
| 17545 | `--omp-speed-flag` | 1.25 | ratio flagged by --omp-speed-report | v6.31 |

#### CC 1e. Liveries

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17450 | `--liveries` | none (off) | answer 10545 / 10565; store per member zip; relay in StartMatch; needs --answer (v6.86; was ignored without it) | v6.43 #1027 |
| 17453 | `--liveries-max-bytes` | 64 KiB (`LIVERY_MAX`) | largest cc_cust kept | v6.43 |
| - | `--liveries-max-cars` | 600 (`LIVERY_MEMBER_CARS`) | cars kept per member; a further car is not kept (a kept car may still change). Also v7.03: a car not in `--cars` is not kept nor sent | v7.03 (threat model §3.3) |
| 17455 | `--liveries-no-relay` | off | store only, no StartMatch relay | v6.43 behaviour |
| 17457 | `--liveries-blocked` | DIR/blocked.txt | liveries never sent (`member N`, `member N car C`); v7.03 `build PREFIX`: uploads from matching build labels not kept | v6.44 era; v7.03 |
| 17459 | `--liveries-pack` | off | pack DIR/<member>/ into zips, exit (tool mode) | v6.51 #1085 |
| 17462 | `--liveries-report` | off | list DIR/reports.jsonl, exit (tool mode) | v6.44 #1027 |

#### CC 1f. News, server vars, callouts, Race Teams, updater, prizes

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17327 | `--news` | none | popup broadcast in 10748 (re-read on change); needs --answer (v6.86) | v5.85 #644 |
| 17331 | `--news-refused` | off | refused syncs with 10748 get a news-only 200 (1 per player per 10 min); needs --news | v6.07 #762 |
| 17370 | `--news-test` | none | 10748 test file for listed members (read every request) | v5.55 #427 |
| 17335 | `--update-callout` | none | answer 10715 (NEW UPDATE AVAILABLE); needs --answer (v6.86) | v6.12 #783 |
| 17340 | `--server-vars` | none | answer 10712 with a KEY:value map; needs --answer (v6.86) | v6.40 #838 |
| 17345 | `--race-teams-test` | none | Race Teams probe 10673/10675/10676 for listed members; needs --answer (v6.86) | v6.61 #1115 B0 |
| 17350 | `--race-teams` | none | Race Teams on CC (list/create/join/leave/info/members/edit/max); needs --answer (v6.86) | v6.71 #1115 A |
| 17356 | `--update-rules` | none | GET /prr/update, POST /prr/update/report; needs --answer + attestation; the `rr3_cc_update` plugin's since v6.99 (with `--update-testers`, `--update-signer`) | v6.16 #743 |
| 17360 | `--update-testers` | D/update-testers.txt | members for "to": "testers" rules | v6.16 #743 |
| 17365 | `--update-signer` | devel | trusted-sig names an attested token must show (comma list) | v6.16; list v6.29 |
| 17373 | `--prize-test` | none (append) | MEMBER:EVENTS for 10781 test answers | v5.39 #193 |
| 17376 | `--prize-events` | none | WTT prize table for 10781 | v5.76 #193 |
| 17379 | `--prize-days` | 14 | days an ended WTT stays in the list | v5.76 |
| 17381 | `--prize-sent` | `<dir of --times>/prize-sent.json` | record of prizes sent | v5.76 |

#### CC 1g. Asset updates and asset gate

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17384 | `--asset-update` | none | answer 10449 and serve /rr3/live/asset_list_updates*; needs --answer (v6.86; was ignored without it) | v5.31 #292 |
| 17387 | `--asset-update-ios` | False (`nargs=?`, const True) | iPhones get the update; with DIR their own set | v5.66, v6.02 #544 |
| 17391 | `--asset-update-ios-build` | 0 | only iPhones iNN >= N get it | v6.66 |
| 17400 | `--asset-test` | none | tester set for --asset-testers members; needs --answer (v6.86) | v5.35 #311 |
| 17403 | `--asset-packs` | none | write each built pack to DIR/<md5>.bin | v6.23 #857 |
| 17406 | `--asset-r2` | none | md5 list whose pack GET gets 302 to --asset-r2-url | v6.23 #857 |
| 17410 | `--asset-r2-url` | `https://cdn-assets-01.example.org//rr3/live/prr_updates` (2475) | R2 base URL | v6.23 #857 |
| 17412 | `--asset-testers` | none | tester member ids / `PRR bNN-label` lines | v5.35 #311; labels v6.50 #1082 |
| 17530 | `--asset-uptake` | D/rr3-asset-uptake.json | record offers/downloads per list; `off` | v6.41 |
| 17534 | `--asset-uptake-report` | None (`nargs=?`, const "") | print uptake for an md5, exit (tool mode) | v6.41 |
| 17604 | `--asset-gate-enforce` | off | 403 on failed asset gate (else log only); needs attestation | v5.62 #248 |
| 17608 | `--asset-gate-grace` | 15 (min) | tokenless gate request passes N min after IP's attested sync; 0 = off | v6.84 #248 |

#### CC 1h. Signatures, build gate, attestation, blocklist, admin keys

Since v6.99 the attestation flags here (`--no-attest` .. `--asset-gate-grace`,
`--att-token-key`, `--attest-state`, `--attest-status`) are the
`rr3_attest` plugin's, and `--att-admin-key` is CC's `--admin-key` (same
flag, both names accepted).

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17570 | `--trusted-sigs` | none | `name SHA256` file, re-read on change; needs --answer | v5.29 |
| 17574 | `--trusted-sig` | [] (append) | trusted cert digest ("apk trusted"); needs --answer | v5.11 #143 |
| 17578 | `--build-allowlist` | none | enforce PRR build labels on syncs/ghost uploads; needs --answer | #242 |
| 17582 | `--build-admit-file` | none | write allowed sync IPs (15 min) for other servers; needs --build-allowlist | v5.23 #242 |
| 17589 | `--blocklist` | D/blocklist.txt | `member N` / `ip A.B.C.D[/24]` refused with 403 | v5.37 #332 |
| 17594 | `--no-attest` | off | turn key attestation off | v5.38 #204 |
| 17597 | `--attest-enforce` | off | 403 syncs without passing attestation in 24 h; exit if attestation off | v5.57 #452 |
| 17600 | `--attest-ios-exempt` | off | answer iPhones that can't attest; needs --attest-enforce **and --build-allowlist** (17908); the help says so since v6.86 | v5.59 #451 |
| 17612 | `--att-token-key` | D/prr-att.key | token signing key, made on first start | v5.58 #452 |
| 17615 | `--att-admin-key` | D/prr-admin.key | X-PRR-Admin secret (att/check, member move/link/unlink; the help names all four since v6.86) | v5.58 #452 |
| 17618 | `--member-moves` | D/member-moves | backups of admin member moves | v5.91 #275 |
| 17621 | `--member-links` | D/rr3-member-links.json | link groups | v6.56 #1098 #979 |
| 17625 | `--member-moves-log` | D/rr3-member-moves.jsonl | one line per move/link | v5.91 #275 |
| 17628 | `--attest-state` | D/rr3-attest.json | latest attestation per player (private) | v5.38 |
| 17630 | `--attest-status` | D/attest-status.json | Google revocation list cache, refreshed daily | v5.38 |

#### CC 1i. Friends site, secrets, sessions

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17635 | `--secrets` | D/rr3-secrets.json | first player secret per key (0600) | #218 v5.16 |
| 17638 | `--friends` | D/rr3-friends.json | friends and requests | #218 |
| 17640 | `--friend-details` | D/rr3-friend-details.json | stats/cars from 10472 | v5.53 #278 |
| 17643 | `--secret-resets` | D/rr3-secret-resets.txt | admin member ids to reset; **emptied by CC** | v5.25 #163 |
| 17646 | `--secret-reset-requests` | D/rr3-secret-reset-requests.json | reset requests (0600) | v5.54 #423 |
| 17650 | `--web-sessions` | D/rr3-web-sessions.json | website sessions as token hashes (0600) | v5.96 #345 |

#### CC 1j. Leaderboard moderation, holds, metrics

| line | flag | default | what it enables | version / issue |
|---|---|---|---|---|
| 17464 | `--metrics` | D/metrics | 5-min/daily counts for /prr/api/stats; `off` = memory | v6.05 #739 |
| 17489 | `--public-hidden` | D/public-hidden.txt | members shown as "Player" publicly | v5.47 #359 R6 |
| 17492 | `--lb-banned` | D/lb-banned.txt | leaderboard ban + approve/reject lines; **appended by the site's admin actions** | v5.80 #607; v6.09 |
| 17500 | `--lb-testers` | D/lb-testers.txt | testers: times seen by self/friends only | v5.84 #606 |
| 17503 | `--lb-admins` | D/lb-admins.txt | members allowed on the admin page | v5.84 #606 |
| 17506 | `--lb-floors` | D/lb-floors.csv | min lap times (tt/omp) | v5.86 #606 |
| 17510 | `--event-index` | D/event-index.csv | event -> track, for TT floors | v5.86 |
| 17512 | `--floors-suggest` | none | write suggested floors CSV, exit (tool mode) | v5.86 #606 |
| 17515 | `--no-lb-holds` | off | hold rules off | v5.84 #606 |
| 17517 | `--no-hold-no-ua` | off | rule t7 off | v5.97 #606 |
| 17519 | `--no-hold-stats` | off | rule t8 off | v6.14 #771 |
| 17522 | `--no-hold-ghost-top` | off | rule t9 hold off (log only) | v6.37 #771 |
| 17525 | `--ghost-top-report` | off | print t9 ghost report, exit | v6.37 #771 |
| 17528 | `--ghost-top-event` | none | limit --ghost-top-report to an event | v6.37 |
| 17538 | `--stats-report` | off | print t8 report from --race-history, exit | v6.14 #771 |
| 17548 | `--held-report` | off | print held times, exit | v5.84 #606 |
| 17551 | `--lb-banned-report` | off | print stored data of banned/blocked members, exit | v5.80 |
| 17447 | `--race-history` | D/rr3-race-history.jsonl | every 10451 record appended; `off` | v5.93 #638 |
| - | `--race-history-day-max` | 500 (`RACE_HISTORY_DAY_MAX`) | race history lines per member per UTC day (in memory, from the start); more not written; 0 = no cap | v7.04 |

Tool modes that print and exit (no server): `--liveries-pack` (17655), `--asset-uptake-report`
(17659), `--omp-groups` (17751), `--floors-suggest` (17816), `--stats-report` (17827),
`--liveries-report` (17832), `--omp-speed-report` (17837), `--ghost-top-report` (17846),
`--held-report` (17853), `--lb-banned-report` (17858), `--ratings-report` (17931).

### CC 2. HTTP endpoints

One handler for all methods: `do_POST = do_GET = do_PUT = do_HEAD = handle_any` (16983).
Order in `handle_any` (16275-16675). Before any route: body read (413 >1 MB, syncs 8 MB,
save PUT --cloud-save-max-bytes; 408 drop at 60 s), then **IP blocklist -> 403 for
everything** (16309-16318), then optional `--save` copy (16319-16330; not /prr/*, not /save/*).
Every `/prr/*` answer gets `Content-Security-Policy: frame-ancestors 'none'` and
`X-Frame-Options: DENY` (end_headers, 16211-16219). No static files/HTML are served by CC
(the site page tools/prr_site/index.html is served elsewhere).
Since v6.86 (#1294 K4) a HEAD under `/prr/` (site API, attest, att/check, update, member
move/link/unlink) gets the status and headers of the GET, with no body
(`handler.body()`); the asset branch already did this.

#### CC 2a. Game / infrastructure endpoints (handle_any)

Since v6.99 `/prr-gate/asset`, `/prr/attest*` and `/prr/api/att/check` are
the `rr3_attest` plugin's routes and `/prr/update*` the `rr3_cc_update`
plugin's; without the plugin each answers 404.

| line | method + path | auth | returns | gate |
|---|---|---|---|---|
| 16276, 16934 | any `/prr-gate/asset` | peer must be 127.0.0.1/::1 (else 403); phone's `X-PRR-Att` token; uses X-Forwarded-Uri (`/rr3/live/`, `/assetman/` only) | 204 (+`X-PRR-Member`) or 403 JSON `{"ok":false,"reason"}` | 403 only with --asset-gate-enforce; grace --asset-gate-grace; handled before body read and before IP blocklist |
| 16333 | GET/POST `/time` | none | 200, empty body, header `X-Request-Start: <unix s>` | always (after IP blocklist) |
| 16343, 16687 | GET `/prr/attest/challenge` | none | `{"v":1,"nonce"}` | attestation on (--answer, no --no-attest, cryptography); else 503 |
| 16343, 16687 | POST `/prr/attest` | proof bound to player's rrsecret | `{"ok":true[,"token"]}` / `{"ok":false,"reason"}`; 503 "no secret" | same; body <= 64 KB |
| 16346, 16772 | POST `/prr/api/att/check` | `X-PRR-Admin` = base64(--att-admin-key) | 200 `{"ok","member","build","level","signer","exp"}` / 401 / 403 | attestation + token key |
| 16349, 16818 | GET `/prr/update?apk=<md5>` | `X-PRR-Att` token with signer in --update-signer (else `{"offer":null}`) | `{"offer":..., "current"?}` | --update-rules |
| 16349, 16818 | POST `/prr/update/report` | same token (403 otherwise) | `{"ok":true}`; result counted in memory | --update-rules |
| 16352, 16878 | POST `/prr/api/member/move` | `X-PRR-Admin` | dry run unless `"apply"`; JSON counts | --answer + rr3_member_move + admin key; else 503 |
| 16352, 16878 | POST `/prr/api/member/link` | `X-PRR-Admin` | same | same (v6.56) |
| 16352, 16878 | POST `/prr/api/member/unlink` | `X-PRR-Admin` | same | same (v6.56) |
| 16355-16426 | GET/HEAD `/rr3/live/asset_list_updates*/<md5>.txt|.bin` | asset gate on `X-PRR-Att` (403 only if enforced) | list / pack / single file with 8-byte header; Range (206/416); 302 to R2 for listed packs; 404 | --asset-update or --asset-test, and --answer |
| 16427-16465 | any `/prr/login`, `/prr/api/*` | see 2b | JSON | --answer (friends present); otherwise falls through to the sync path (-> --status) |
| 16466 | GET `/save/<key>` | one-use restore key | stored save bytes (pinned once sent) / 403 blocked | --cloud-save |
| 16496 | PUT `/save/<key>` | one-use upload key from 10660 | 2xx/4xx empty | --cloud-save |
| 16513 | PUT `/ghost/<key>` | upload key from 10695 | status from Ghosts.put | --answer |
| 16527-16674 | POST (any path, normally `/CC_Sync.php`) with body | build allowlist, attestation, member blocklist | 200 wrapped Cloudcell reply, or 403, or --status empty | --answer (see section 3) |
| 16671 | anything else | - | --status (503) empty | - |

#### CC 2b. Friends site and API (`web_answer`, 15076-15456; prefix `/prr/`)

Cookie `prr_session` (Path=/prr/, Secure, HttpOnly, SameSite=Lax). POSTs that need the
cookie also need header `X-PRR: 1` (15301). Admin = member in --lb-admins (`is_admin`, 14976).

| line | method + path (`/prr/` + ...) | auth | returns | gate |
|---|---|---|---|---|
| 15102 | GET `login?v=1&m=&c=[&next=rooms]` | in-game HMAC login code | 302 to /prr/ (+ Set-Cookie) or `?login=failed[&reason=]` | --answer |
| 15133, 15034 | POST `api/login-code/request` | none (X-PRR: 1; per-member/IP limits) | always `{"ok":true,"message"}`; code delivered via 10748 popup | --answer |
| 15133, 15034 | POST `api/login-code/check` | code | Set-Cookie (30 days) / 401 / 429 | --answer |
| 15140 | GET `api/live` | public, 120/min/IP | online/racing/rooms/lobby | --answer (store) |
| 15143 | GET `api/top` | public | top 10 wins/podiums/races | --answer |
| 15146 | GET `api/ratings` | public | ratings board | --answer |
| 15149 | GET `api/replays`, `api/replay/<YYYYMMDD-HHMMSS-N>` | public | replay list / one decoded replay; 404 if replays off | --answer, --replays |
| 15155 | GET `api/stats` | public | metrics (no syncs/refused/builds) | --answer |
| 15158, 14787 | GET `api/wtt`, `api/wtt/weeks`, `api/wtt/<event>` | public | WTT board | --answer (--prize-events, --wtt-plan) |
| 15161 | GET `api/rooms` | public | custom rooms (public entries); empty if off | --answer, --custom-rooms |
| 15166 | GET `api/status` | public | counts (online 5 min/1 h, today, MP rooms, registered) | --answer |
| 15169, 14888 | GET `api/matches`, `api/match/<id>`, `api/player/<pid>/matches`, `api/players?q=` | public | OMP results, no member ids | --answer |
| 15183 | GET `api/me` | cookie | member, name, admin?, name_taken? | --answer |
| 15190 | GET `api/me/matches` | cookie | own OMP races | --answer |
| 15193 | GET `api/me/times` | cookie | own times and clears | --answer |
| 15196 | GET `api/admin/times?member=` | cookie + admin | a member's times/clears | --answer |
| 15208 | GET `api/me/league` | cookie | league info | --answer |
| 15211 | GET `api/me/cloudsave` | cookie | versions/picks (404 if cloud save off) | --cloud-save |
| 15213 | GET `api/me/links` | cookie | link group (404 if off) | rr3_member_move present |
| 15218 | GET `api/me/rooms` | cookie | join method, queued rooms, own/invited rooms, league | --answer |
| 15239 | GET `api/me/invites` | cookie | pending OMP invites | --answer |
| 15250 | GET `api/me/invites/sent` | cookie | host's sent invites | --answer |
| 15256 | GET `api/friends` | cookie | friends, incoming, outgoing | --answer |
| 15262 | GET `api/search?q=` | cookie | up to 20 names | --answer |
| - | `--search-per-min` | 10 (`SEARCH_PER_MIN`) | searches per member a minute, then 429 (Retry-After 60); 0 = no cap | v7.04 |
| 15279 | GET `api/admin/held` | cookie + admin | held times | --answer |
| 15288 | GET `api/admin/stats` | cookie + admin | metrics incl. syncs/refusals/builds | --answer |
| 15293 | GET `api/admin/resets` | cookie + admin | open secret-reset requests | --answer |
| 15303 | POST `api/logout`, `api/logout-all` | cookie + X-PRR | clears cookie | --answer |
| 15307 | POST `api/me/link/code`, `me/link/check`, `me/link/join`, `me/unlink` | cookie + X-PRR | link answers (`link_answer`, 15546) | rr3_member_move |
| - | `--link-ip-tries` / `--link-global-tries` | 20 / 300 (`LINK_IP_TRIES`, `LINK_GLOBAL_TRIES`) | wrong link codes per IP an hour (then 429) / from everyone an hour (logged once; refused under `--rate-mode enforce`); 0 = no cap | v7.04 |
| 15311 | POST `api/me/cloudsave/preset`, `/own`, `/optout` | cookie + X-PRR | cloud save page actions (`cloudsave_answer`, 15610) | --cloud-save |
| 15315 | POST `api/me/rooms/join` `{"id"}` | cookie + X-PRR | queue room popup | --custom-rooms |
| 15328 | POST `api/me/rooms/create`, `api/me/rooms/close` | cookie + X-PRR | player rooms | --custom-rooms + --custom-rooms-players |
| 15328 | POST `api/admin/rooms/delete` | cookie + X-PRR + admin | close any room | same |
| 15352 | POST `api/me/invites/cancel` `{"room"}` | cookie + X-PRR | cancel own invite | --answer |
| 15365 | POST `api/me/league` `{"league"}` | cookie + X-PRR | set league pick | --answer |
| 15379 | POST `api/me/times/restore` / `api/admin/times/restore` | cookie + X-PRR (+admin) | restore a cleared time within 24 h | --answer |
| 15398 | POST `api/admin/held` `{"action": approve|reject|ban|mail, ...}` | cookie + X-PRR + admin | writes a line to --lb-banned (14981-15030) or mails | --answer |
| 15412 | POST `api/admin/resets` | cookie + X-PRR + admin | approve/reject reset requests | --answer |
| 15444 | POST `api/request|accept|reject|cancel|remove` `{"member"}` | cookie + X-PRR | friend actions | --answer |

### CC 3. Cloudcell subsync IDs answered (`answer_for`, 13194-13512)

All need `--answer` (the sync path runs only when `times` exists, 16527). The reply is
wrapped and returned as 200; with no answered subsync the request gets `--status`.
Before `answer_for`: member blocklist 403 (16529-16541), build gate 403 (16542-16578),
attestation 403 under --attest-enforce (16583-16620); a refused sync carrying 10748
can get a news-only 200 (--news-refused / build-gate news, `refused_news`, 12483).

| line | id | name / meaning | what CC answers | gate |
|---|---|---|---|---|
| 13247 | 10451 | UploadResultTask (race results) | `u32(1,0)` (accepted); stores TT bests, appends race history, holds (t1-t9) | --answer; --events, --cars, --skip-queued, --race-history |
| 13275 | 68 | StatManager game sessions (also build tag) | `u32(1)`; stats not kept | --answer |
| 13282 | 10695 | ghost upload slot | `u32 1` + key + URL `<--ghost-url or http(s)://Host>/ghost/<key>` | --answer |
| 13285 | 10694 | link uploaded ghost | `u32 ok` | --answer |
| 13294 | 10696 | ghost upload failed | empty; key dropped | --answer |
| 13298 | 10476 | ghost download (Watch Replay) | ghost inline | --answer |
| 13308 | 10660 | cloud save upload slot | `u32 0` + key + URL `/save/<key>` | --cloud-save |
| 13312 | 10661 | cloud save upload done | `u32 1` | --cloud-save |
| 13315 | 47 | cloud save list | empty list (12 zero bytes) or one restore row | --cloud-save (+restore flags) |
| 13304-13321 | 22 | corrupt-save report | empty; kept in `<member>/corrupt/` | --cloud-save |
| 13505 | 48 | cloud save download | never answered (popped) | - |
| 13505 | 10555 | save validate | never answered (0 would wipe progress) | - |
| 13322 | 10545 | car customisation upload | per-file replies; zip per member | --liveries |
| 13329 | 10565 | livery report | empty; line in DIR/reports.jsonl | --liveries |
| 13334 | 10548 | MemberStatus (league card pick) | no own answer; sets league pick | --omp (+ card builds) |
| 13339 | 10536 | OMP schedule card | schedule, league, card fields, rooms | --omp; --omp-card-*, --omp-rooms-build, iOS flags |
| 13378 | 10626 | StartMatch | match id, track, laps (per class v6.85), contact/slipstream bits, liveries | --omp |
| 13383 | 10532 | FinishedMatch | result rows (ratings) | --omp; --ratings, --omp-rating-test |
| 13388 | 10785 | pending matches | all dropped | --omp |
| 13394 | 10459 | mail ("beat your time") | newer mail | --answer; --mail-all |
| 13398 | 10486 | friends leaderboard tab | friends' rows | --answer |
| 13402 | 10516 | Ghost Challenge rows | rows by member id | --answer |
| 13406 | 10419 | friends' results per event | friends' rows | --answer |
| 13410-13420 | 10449 | asset update check | list name + md5 (or none; iPhones withheld) | --asset-update / --asset-test; iOS: --asset-update-ios(-build) |
| 13421 | 10712 | server variables | KEY/value map | --server-vars |
| 13426-13435 | 10715 | new version callout | callout once per version (suppressed when --update-rules has an updater for the member) | --update-callout |
| 13436 | 10748 | news room (popups) | merged: --news, --news-test, invites, login-code popup, room notices | --answer (any of these sources) |
| 13446 | 10455 | OMP invite (host) | never answered; kept in --omp-invites | --answer |
| 13453 | 10781 | competition prize winners | event list | --prize-test / --prize-events |
| 13458 | 10556 | social friends' member ids | ids | --answer |
| 13462 | 10472 | friends' details | per-friend stats/cars | --answer |
| 13474 | 10673, 10675, 10676 | Race Teams schedule / team info / score (probe) | test team/goal | --race-teams-test (listed members) |
| 13476 | 10669, 10670, 10671, 10672, 10674, 10675, 10682, 10725, 10726 (`RT_TEAM_TYPES`, 11859) | team list, create, join, members, leave, team info, update team, validate, max members | team answers; file written | --race-teams |
| 13466-13485 | 10678-10681, 10683-10687, 10689, 10690, 10766 (`RT_NAMES`, 11683) | results, kick, join request, invite, accept/decline request/invite, requests, wall post, wall, restore clamp | logged "not answered" | - |
| 13487 | 10477 | LeaderBoardSync | top 100 + own row (OMP rating boards since v6.26) | --answer |
| 13494 | 10484 | LeaderBoardGroupSync | group bands | --answer |

Header strings read from every sync (blob.header): Android/Synergy id, IDFV, `rrsecret:`,
`sig:`, username, `rrclear:` (time clears, 13241-13244), build tag (68 / User-Agent).

### CC 4. Data files and directories

R = read, W = written. "start" = loaded once at start; "change" = re-read when mtime/size
changes (checked per request or per timer). Defaults are next to the script (`<tools>/`).

| line(s) | file / dir | flag | R/W | when |
|---|---|---|---|---|
| 2370-2385 | `server.key` | --server-key | R/W | read at start; created (`xb`) on first start with --answer |
| 3454, 2307 | `data/rr3-leaderboard.json` | --times | R/W | start; written by data-writer at most every 30 s + at stop |
| 3497-3516 | `<times>.bak-v<VERSION>`, `<times>.rejected.json` | (--times) | W | start, only if stored times fail checks |
| 3448, 3796 | `data/rr3-usernames.json` | --usernames | R/W | start; on change of a username |
| 3811, 3837 | `data/rr3-username-claims.json` | --username-claims | R/W | start (built if missing); on claim |
| 3460, 3721 | `data/rr3-members.json` | --members | R/W | start; on new member |
| 3435, 3577 | `data/rr3-shadowed.json` | --shadowed | R/W | start; on change |
| 3751 | --names JSON | --names | R | per request (mtime-cached) |
| 6176, 6183 | `data/rr3-mail.json` | --mail | R/W | start; on new mail |
| 4734-4860, 5098, 5145 | `data/ghosts/` (`<member>_<event>.bin`, `upload_<key>.bin`, `index.json`, `checked.json`, `rejected/`, `cleared/`) | --ghosts | R/W | index read at start; ghosts on PUT/link; index via data-writer (30 s); checked.json via checked-writer (300 s); at stop |
| 5199-5237 | `data/rr3-times-cleared.jsonl` | --times-cleared | R/A | start; append on clear |
| 3291, 3326 | `data/rr3-member-links.json` | --member-links | R/W | start; on link change |
| 15826-15875 | `data/member-moves/<move>/`, `data/rr3-member-moves.jsonl` | --member-moves, --member-moves-log | W/A | on applied admin move/link/unlink |
| 6425-6762 | `data/rr3-secrets.json` (0600), `rr3-friends.json`, `rr3-friend-details.json`, `rr3-secret-reset-requests.json` (0600), `rr3-web-sessions.json` (0600) | --secrets, --friends, --friend-details, --secret-reset-requests, --web-sessions | R/W | start; on change (friend details via details-writer every 30 s + at stop) |
| 6660-6665 | `data/rr3-secret-resets.txt` | --secret-resets | R + truncated | per request when non-empty; emptied after applying |
| 5654-5706, 5818-5838 | `data/saves/<member>/...`, `slots.json`, `pins.json`, `site.json`, `<member>/corrupt/` | --cloud-save-dir | R/W | start; on PUT/restore/site actions |
| 5549 | --cloud-save-restore member file | --cloud-save-restore | R | change |
| 5511-5521 | --cloud-save-presets JSON + preset files | --cloud-save-presets | R | start |
| 5792 | the player's lib or a key file, for the save key (key kept in memory only) | --save-key-lib, --save-key-file | R | start |
| 2943, 11125 | `data/car-index.csv` | --cars | R | start |
| 17753 | `../tables/car-index.csv` (repo) | (none; --omp-groups only) | R | tool mode |
| 17735 | --events CSV | --events | R | start |
| 5325, 14748 | `data/event-index.csv` | --event-names | R | start |
| 2857 | `data/event-index.csv` | --event-index | R | start (Floors) |
| 14732 | `data/wtt-plan.csv` | --wtt-plan | R | start |
| 2882 | `data/lb-floors.csv` | --lb-floors | R | change |
| 14590 | `data/public-hidden.txt`, `lb-banned.txt`, `lb-testers.txt`, `lb-admins.txt`, `update-testers.txt` | --public-hidden, --lb-banned, --lb-testers, --lb-admins, --update-testers | R | change (<= 1/s) |
| 15017-15020 | `data/lb-banned.txt` | --lb-banned | **A** | site admin action approve/reject/ban |
| rr3_build_policy | `data/blocklist.txt` | --blocklist | R | change |
| rr3_build_policy | --build-allowlist file; --build-admit-file JSON | --build-allowlist, --build-admit-file | R / W | ~1 s reload / on allowed sync |
| 3215-3236 | --trusted-sigs file | --trusted-sigs | R | change (<= 1/s) |
| rr3_attest | `data/rr3-attest.json`, `data/attest-status.json` | --attest-state, --attest-status | R/W | start; state via data-writer; revocation list fetched from android.googleapis.com daily (rr3_attest.py:100, 405-411) |
| rr3_attest | `data/prr-att.key`, `data/prr-admin.key` (0600) | --att-token-key, --att-admin-key | R/W | start; made on first start |
| 7555 | --omp schedule JSON | --omp | R | **start only** |
| 7233 | --omp-data onlinemp.dat | --omp-data | R | start |
| 10134-10175 | `data/rr3-omp-matches.json`, `data/rr3-omp-results.jsonl` | --omp-matches, --omp-results | R/W/A | start; matches rewritten on change; results appended at settle |
| 12666-12739 | `data/rr3-race-history.jsonl` | --race-history | R/A | start (t8 table); append per 10451 |
| 8241-8257 | `data/rr3-omp-leagues.json` | --omp-leagues | R/W | change; on pick/serve |
| 8411-8429 | `data/rr3-omp-invites.json` (0600); `rr3-omp-private-rooms.json` | --omp-invites; --omp-private-rooms | R/W; R | start/on change; private rooms read on every check (no cache) |
| 8613 | `data/rr3-omp-selector-rooms.json` | --omp-selector-rooms | R | change |
| 7537-7542 | `data/rr3-omp-classes.json` | --omp-classes | W | start + settle timer (15 s) when changed |
| 7375-7400 | `data/rr3-omp-league-cars.json` | --omp-league-cars | W | start + settle timer (15 s) when changed (v6.88) |
| rr3_custom_rooms; 8765, 8789, 8697-8720 | `data/rr3-custom-rooms.json` (R), `-live.json` (R), `-cars.json` (W), `-players.json` (R/W) | --custom-rooms, --custom-rooms-live, --custom-rooms-cars, --custom-rooms-players | as listed | change / 15 s timer / on site create/close |
| 9399-9474 | `data/rr3-omp-ratings.json`, `rr3-omp-ratings-shadow.json`, `rr3-omp-ratings-shadow.jsonl` | --ratings-file, --ratings-shadow-file | R/W/A | start; at rated settle |
| 14002 | `data/mp-status.json` | --mp-status | R | per use (stale > 60 s ignored) |
| 10715 | `data/mp-laps.jsonl` | --mp-laps | R (tail) | poll |
| 10865 | `data/replays/YYYY-MM-DD/<id>.rpl.gz` | --replays | R | rescanned every REPLAY_SCAN_S (10 s); v7.05: in the `replay-scan` thread, outside the server lock |
| - | `data/replays-index.json` | --replays-cache | RW | v7.05 (#1413): each replay file's path, mtime, size and summary; read at start, written by the `replay-scan` thread at most every 60 s; `off` = none |
| 14238-14306 | `data/metrics/5m-YYYY-MM.jsonl`, `daily.jsonl`, `day.json`, `backfill.jsonl` (R) | --metrics | R/A/W | start; 5-min tick; day roll |
| 12530-12593 | --prize-events CSV (R, change); `prize-sent.json` next to --times | --prize-events, --prize-sent | R/W | change / on send |
| 11504, 11646, 11780, 11991-12008, 12234, 12403, 11337 | --news, --server-vars, --race-teams-test, --race-teams (W too), --update-callout, --update-rules, --news-test | (same) | R (RaceTeams R/W) | change (news-test: every request) |
| 2496-2513 | --asset-update / --asset-test / --asset-update-ios DIR trees | (same) | R | rescanned at most once a second on request |
| 2638 | --asset-testers file | --asset-testers | R | change |
| 2569-2603 | --asset-r2 list (R); `<--asset-packs>/<md5>.bin` (W) | --asset-r2, --asset-packs | R / W | change / when a pack is built |
| 3003, 3022 | `data/rr3-asset-uptake.json` | --asset-uptake | R/W | start; data-writer (30 s) |
| 12856-13132 | `<liveries>/<member>.zip`, `blocked.txt`, `reports.jsonl`, `.migrated/`, `.bad/` | --liveries, --liveries-blocked | R/W/A | start; flushed after each request outside the lock; at stop |
| 4565, 4603 | --tls-cert / --tls-key | (same) | R | start; reload thread every --tls-reload-s |
| 16324-16330, 16663 | `logs/NNNN-METHOD-path.bin/.txt/-reply.bin` | --out (with --save) | W | per request |
| 13544 | `/proc/self/statm` | - | R | mem line |

Env vars read: **none**.

### CC 5. Threads, timers, ports, logs

**Ports:** one listener, `CappedHTTPServer((--bind, --port))` (18113), a
`ThreadingHTTPServer` subclass (13654). Plain HTTP; with --tls-cert/--tls-key the **same
port** also speaks TLS 1.2+ (first byte 0x16 peeked in `setup`, 16118-16129; `TlsCerts.accept`,
4679). No other listening socket. `address_family` is not overridden (IPv4 only).
Outbound: rr3_attest's revocation list fetch (android.googleapis.com). R2 is only a 302.

| line | thread / timer | runs when | period | does |
|---|---|---|---|---|
| 13654-13818 | per-connection handler threads (daemon) | always | per connection | capped by --max-connections / --local-connections / --per-ip |
| 2357 | `lock-watch` thread (`start_lock_watch`, v6.87 #1295) | --lock-watch-s > 0 (default 10) | 1 s | logs the server lock's holder and stack once a hold reaches --lock-watch-s, again every 30 s; the release logs the hold's length |
| 16143 | `threading.Timer(REQUEST_S, deadline)` | per request | 60 s | shuts a request socket that has not arrived in full |
| 4654-4659 | TLS reload thread | --tls-cert | --tls-reload-s (300 s) | reloads changed cert/key; expiry warning (< 30 days) |
| 13731-13737 | `start_stats` | always | 60 s | "slots:" log line |
| 18073-18110 | `settle_timer` | --answer | 15 s (`SETTLE_TICK_S`) | ratings mode switch at --ratings-start, OMP settle, --omp-classes write, --omp-league-cars write (v6.88), --custom-rooms-cars write, metrics tick, "live:" line ~60 s |
| 17015-17024 | `details-writer` | --answer | check 5 s, write <= 30 s | --friend-details |
| 17042-17051 | `checked-writer` | --answer | check 50 s, write <= 300 s | ghosts/checked.json |
| 17091-17100 | `data-writer` | --answer | check 5 s, write <= 30 s each | --times, ghosts/index.json, --attest-state, --asset-uptake |
| 13635-13650 | `start_mem` | --mem-s > 0 | 3600 s | "mem:" line + malloc_trim |
| rr3_attest.py:405-411 | revocation refresh thread | attestation on | daily | --attest-status |
| 18138, 16994 | SIGTERM handler | always | - | stop like Ctrl+C; final saves 18210-18225 (friend details, ghost check, data savers, livery zips) |

**Logs:** CC writes its log only to **stdout** (`print(..., flush=True)`; lines
`[NNNN] HH:MM:SS.mmm ...` per request, `[----] ...` for timers/start). No log file is
opened. Since v6.86 (#1294 K16) `main()` replaces `sys.stdout` with `WholeLines`: each
thread's text is held until its newline and whole lines are written under one lock, so
two threads' lines no longer join on one line (imported modules' prints too). A blocked
ghost PUT logs one line, `PUT ghost N bytes: blocked (rule) -> 403` (K5). Start-up steps
timed by `StartSteps` (17103). Request copies only with --save (--out).
JSONL records it appends (not logs as such): race history, OMP results, ratings shadow
room log, times cleared, member moves, livery reports, metrics.

## MP: `tools/rr3_mp_server.py` v0.50

Docstring 2-223, version history comment 224-549, imports 552-570 (stdlib + `rr3_build_policy`,
`rr3_custom_rooms`; optional `from rr3_cc_server import private_player_key` at 986-990, ImportError -> None).
`main()` 2902; argparse 2903-3041; validation 3042-3056; socket setup 3079-3098; `serve()` 2818.

### MP 1a. CLI flags

Defaults with `data/...` are relative to the script's folder (`here`, line 2956), not the CWD.

| flag | line | default | meaning |
|---|---|---|---|
| `--bind` | 2904 | `0.0.0.0` | listen address (both ports) |
| `--port` | 2906 | 62000 (v0.54, #1362; was 60000) | master server UDP port; `rr3_repoint.py`'s MP port. A lib from `rr3_omp.py` alone (the game's 60000): `--port 60000` |
| `--game-port` | 2907 | 62001 (v0.54; was 60001) | game server UDP port (also sent to phones in msg 26) |
| `--game-host` | 2908 | none = per-phone routing lookup (`local_address`, 976) | game server address sent in msg 26; also `host` in custom-rooms-live |
| `--out` | 2910 | `logs-mp/` next to script | folder for saved datagrams (only with `--save`) |
| `--save` | 2913 | off | save every datagram (`NNNN-PORT-IP-PEERPORT.bin` + `log.txt`) |
| `--no-save` | 2915 | off | no-op, kept for old command lines (mutually exclusive with `--save`) |
| `--record-only` | 2917 | off | answer nothing (v0.1 mode) |
| `--min-players` | 2918 | 2 | phones before roster is sent (1..43) |
| `--max-players` | 2921 | = `--min-players` | lock size; rooms can grow to it with `--fill-time` (<= 43) |
| `--fill-time` | 2924 | 0.0 | s a room with min players waits for more |
| `--countdown` | 2927 | 5000 | ms from last FINISHED_INTRO to launch (msg 61) |
| `--grid-timeout` | 2930 | 30.0 (`GRID_TIMEOUT_S`, 626) | s after first 10 before no-show phones are dropped; 0 = off |
| `--relay-rate` | 2934 | 30 | relayed msgs/s/phone |
| `--idle` | 2936 | 30.0 | s silent before a phone is forgotten |
| `--max-conns` | 2938 | 256 (v0.55; was 64) | connections per port |
| `--max-per-ip` | 2940 | 4 | connections per source IP |
| `--datagram-log` | - | summary (`DATAGRAM_LOG`) | v0.55: summary counts positions (12), forwards (55), acks, pings, clock syncs and empty keep-alives in a `datagrams:` line every 10 s per port; all prints every datagram (`rr3_mp_traffic.py` needs it) |
| `--control-rate` / `--control-mode` | - | 20 / log (`CONTROL_RATE`) | v0.55: control messages (4, 19, 29, 36, 39, 48, 59; master 25) per connection and type per 10 s; log counts them in a `control:` line once a minute, enforce ignores them (acked), off |
| `--range-admit-max` / `--range-admit-mode` | - | 8 / log (`RANGE_ADMIT_MAX`) | v0.55: distinct IPs one /24 (/64) admit lets in per 15 min; past it logged once (no IP), enforce refuses the extra IPs; 0 = no cap |
| `--no-id-check` | 2942 | off | accept Data/DataAck/Abort with any connection id |
| `--build-allowlist FILE` | 2944 | none | master returns game-server list only for allowed PRR build labels; game port Init only from IP the master allowed in last 15 min |
| `--blocklist FILE` | 2949 | `data/blocklist.txt` | shared with CC; `ip` rules on both ports, `member` rules on game port |
| `--start-delay` | 2954 | 5.0 | s between roster (6) and race start (8) |
| `--cars` | 2957 | `data/car-index.csv` | valid lobby car ids; missing = only car >= 0 (warning) |
| `--no-cars` | 2961 | off | skip car list check |
| `--members` | 2963 | `data/rr3-members.json` | CC member ids file (names), read only |
| `--usernames` | 2965 | `data/rr3-usernames.json` | CC usernames file, read only |
| `--names` | 2967 | none | CC's `--names` file |
| `--member-links` | 2968 | `data/rr3-member-links.json` | CC link groups (v0.40); `off` = none |
| `--leagues` | 2974 | `data/rr3-omp-leagues.json` | CC's `--omp-leagues` file (league per member), read only |
| `--classes` | 2978 | `data/rr3-omp-classes.json` | CC's `--omp-classes` file (multiclass, merge pairs); `off` = never |
| `--no-leagues` | 2982 | off | no league split |
| `--invites` | 2984 | `data/rr3-omp-invites.json` | CC-written invite list (who may join private rooms, cars, cancelled) |
| `--private-rooms` | 2987 | `data/rr3-omp-private-rooms.json` | MP writes open private rooms for CC |
| `--private-ttl` | 2990 | 900 (`PRIVATE_TTL_S`, 582) | s a private room waits before closing |
| `--selector-rooms` | 2992 | `data/rr3-omp-selector-rooms.json` | MP writes locked selector/detached rooms for CC |
| `--custom-rooms` | 2996 | `data/rr3-custom-rooms.json` | admin custom rooms (hand-edited); `off` = none |
| `--custom-rooms-players` | 2999 | `data/rr3-custom-rooms-players.json` | player rooms written by CC v6.78; `off` = none |
| `--custom-rooms-live` | 3003 | `data/rr3-custom-rooms-live.json` | MP writes every custom room incl. pass keys (mode 0600) for CC |
| `--custom-rooms-cars` | 3006 | `data/rr3-custom-rooms-cars.json` | CC-written allowed car ids per entry |
| `--league-cars` | 3097 | `data/rr3-omp-league-cars.json` | CC-written car ids per league; a public OMP join or car outside the room's league gets 47 (v0.51); `off` = no check |
| `--status-file` | 3009 | `data/mp-status.json` | MP writes room counts every 10 s for CC `/prr/api/status`, `/live` |
| `--laps-file` | 3014 | `data/mp-laps.jsonl` | MP appends lap/finish/noshow lines for CC; `off` = not written |
| `--replays DIR` | 3019 | `data/replays` | MP writes per-race `.rpl.part` -> `.rpl.gz`; `off` = none |
| `--replay-days` | 3023 | 14 | retention days |
| `--replay-max-mb` | 3025 | 1024 | replay folder cap |
| `--relay-after-leave` | 3027 | off | pre-v0.34 behaviour (relay after msg 15) |
| `--no-finish-release` | 3031 | off | disable v0.30 finisher release (also disables v0.46 merge, v0.36 quitter 14) |
| `--admit-file FILE` | 3034 | none | CC's `--build-admit-file`; hello + game Init only from IP (or /24, /64) admitted by CC in last 15 min |
| `--server-key` | 3038 | `server.key` next to script | CC's key, read only, to hash `--names` keys |

### MP 1b. Ports / protocols

| what | line | detail |
|---|---|---|
| Sockets | 3080-3082 | two `AF_INET` / `SOCK_DGRAM` sockets bound to `(--bind, --port)` (role master) and `(--bind, --game-port)` (role game). IPv4 only. |
| Transport | 572-580 | fmRUDP (Firemonkeys reliable UDP): first byte = packet type 0-9; Init version must be 2 (`VERSION_RUDP`, 576) |
| Reliability | docstring 76-78 | MP's own Data packets resent every 1 s until acked, max 10 times |
| No TCP/HTTP | 552-570 | no HTTP client/server; all CC exchange is via files |

### MP 1c. Packet / message types handled

fmRUDP packet types (first byte, 572-575):

| type | name | MP response |
|---|---|---|
| 0 | Init | InitAck (1) for version 2; Abort (2) reason 0 otherwise; refused past `--max-conns`/`--max-per-ip`, by admit file, blocklist, build gate |
| 1 | InitAck | sent by MP |
| 2 | Abort | forget connection and room seat; MP sends Abort reason 1 (`ABORT_DISCONNECT`, 627) on grid drop |
| 3 | Data | DataAck (4); payload = message below |
| 4 | DataAck | stop resending |
| 5 | Ping | PingAck (6), only on a connection (or just-aborted within 10 s, v0.49) |
| 7 | ClockSync | ClockSyncAck (8) with server ms since 1970; same connection rule |
| 9 | BroadcastDiscovery | named only (574-575) |

Messages (first payload byte; constants 599-674):

| msg | name | port | handling | line |
|---|---|---|---|---|
| 25 | REQUEST_SERVER_LIST (hello) | master | -> 26 GAME_SERVER_LIST (one server `--game-host:--game-port`); build label read (`build_tag_from_hello`, 867) for allowlist | 599, 711 |
| 19 | SET_PLAYER_NAME | game | kept for roster; 1-24 printable ASCII else "Guest" | 603, 690 |
| 29 | SET_CLOUDCELL_MEMBER_ID | game | member id (not verified); blocklist member rule | 603 |
| 4 | LOBBY_CAR_CHANGED | game | lobby car; checked vs `--cars`, invite/custom `cars` lists (47 if not allowed) | 601 |
| 36 | JOIN_PUBLIC_ROOM | game | seat in (kind, event, league) room; selector/detached; race_now custom rooms | 603 |
| 59 | REQUEST_ROOM_PLAYER_COUNT | game | 59 back with count | 603, 738 |
| 58 | SET_CLOUDCELL_POINTS | game | read, not relayed (in `SERVER_READS`) | 603, 623 |
| 48 | REQUEST_INVITE_ROOM | game | -> 49 INVITE_ROOM (room id, ok, pass key) | 608 |
| 39 | JOIN_RESTRICTED_ROOM | game | join private/custom room; refused -> 47 ROOM_UNAVAILABLE | 608 |
| 55 | FORWARDING_PACKET_FROM_PLAYER | game | MP sends relayed msgs wrapped in 55 | 604 |
| 6 / 8 | LOBBY_SETTINGS / LOBBY_START_RACE | game | sent by MP (roster, flag bits name/car/uid/class/grid 670-671) | 601 |
| 61 | SET_COUNTDOWN | game | sent by MP after every phone's 10 (set 1 + launch ms); set 0 on custom-room seat (v0.50) | 602, 722, 728 |
| 7, 9, 10, 12, 14, 15, 35, 54, 57 | race msgs | game | relayed to room as 55 at fixed sizes `RELAYED` (618), rate-limited; 9 must carry own slot, 57 on/off 0/1 | 618 |
| 14 / 15 | FINISHED / LEFT | game | also synthesized by MP (finisher release v0.30, quitter v0.36, grid drop v0.37), `NO_TIME` 0xFFFFFFFF | 620-621 |
| 10 | FINISHED_INTRO | game | triggers 61 when all phones have it; starts grid timeout | 601 |
| 47 | ROOM_UNAVAILABLE | game | sent by MP on refusal/close | 608 |
| other | - | game | dropped, each kind printed once | 610-617 |

### MP 1d. Files read / written

| file (default) | flag | R/W | how | line |
|---|---|---|---|---|
| `data/car-index.csv` | `--cars` | R | once at start (`load_cars`) | 697-701, 3065 |
| `data/rr3-members.json`, `data/rr3-usernames.json`, `--names` | `--members`, `--usernames`, `--names` | R | cached by mtime (`Names`) | 1037-1059 |
| `server.key` | `--server-key` | R | for `--names` key hashing | 1069 |
| `data/rr3-member-links.json` | `--member-links` | R | mtime reload | 996-1035 |
| `data/rr3-omp-leagues.json` | `--leagues` | R | mtime reload | 1089-1110 |
| `data/rr3-omp-classes.json` | `--classes` | R | mtime reload | 1120-1139 |
| `data/rr3-omp-invites.json` | `--invites` | R | mtime reload | 1178-1205 |
| `data/rr3-custom-rooms-cars.json` | `--custom-rooms-cars` | R | mtime reload | 1237-1253 |
| `data/rr3-omp-league-cars.json` | `--league-cars` | R | mtime reload | 1279-1314 |
| `data/rr3-custom-rooms.json`, `data/rr3-custom-rooms-players.json` | `--custom-rooms`, `--custom-rooms-players` | R | via `rr3_custom_rooms.CustomRoomsFile` | 3071-3074 |
| `data/blocklist.txt` | `--blocklist` | R | `rr3_build_policy.Blocklist`, reload on change | 3058 |
| build allowlist | `--build-allowlist` | R | `BuildAllowlist`, reload ~1/s | 3054 |
| admit file | `--admit-file` | R | `RangeAdmitFile(AdmitFile)` | 901, 3060 |
| `data/rr3-omp-selector-rooms.json` | `--selector-rooms` | R+W | read, then tmp + `os.replace` | 1800-1824 |
| `data/rr3-omp-private-rooms.json` | `--private-rooms` | W | tmp + `os.replace` | 1985-1987 |
| `data/rr3-custom-rooms-live.json` | `--custom-rooms-live` | W | tmp opened 0600 + `os.replace` | 2217-2220 |
| `data/mp-laps.jsonl` | `--laps-file` | W (append) | one JSON line per 54/own 14/noshow | 2441-2442 |
| `data/mp-status.json` | `--status-file` | W | every 10 s, tmp + `os.replace` | 2781-2783 |
| `data/replays/YYYY-MM-DD/<id>.rpl.part` -> `.rpl.gz` | `--replays` | W | `Replays` class; pruned at start + hourly | 1264-1343 |
| `logs-mp/NNNN-*.bin`, `logs-mp/log.txt` | `--out` + `--save` | W | per datagram | 2809-2814 |

### MP 1e. How it talks to the CC server

No network link. Only shared files in the same `data/` folder, plus a Python import:

| direction | file | CC flag (rr3_cc_server.py) |
|---|---|---|
| CC -> MP | `rr3-admit.json` (box) | `--build-admit-file` (17582) -> MP `--admit-file` |
| CC -> MP | `rr3-omp-leagues.json` | `--omp-leagues` (17468) -> MP `--leagues` |
| CC -> MP | `rr3-omp-classes.json` | `--omp-classes` (17473) -> MP `--classes` |
| CC -> MP | `rr3-omp-league-cars.json` | `--omp-league-cars` (17720) -> MP `--league-cars` (v6.88 / v0.51) |
| CC -> MP | `rr3-omp-invites.json` | CC `--omp-invites` (17255) -> MP `--invites` |
| CC -> MP | `rr3-member-links.json` | CC `--member-links` (17621) -> MP `--member-links` |
| CC -> MP | `rr3-custom-rooms-players.json`, `rr3-custom-rooms-cars.json` | CC `--custom-rooms-players` (17269), `--custom-rooms-cars` (17275) |
| CC -> MP | `rr3-members.json`, `rr3-usernames.json`, `blocklist.txt`, `server.key` | CC's own data files |
| shared | `rr3-custom-rooms.json` (admin, hand-edited) | both `--custom-rooms` (CC 17265, MP 2996) |
| MP -> CC | `rr3-omp-private-rooms.json`, `rr3-omp-selector-rooms.json`, `mp-status.json`, `mp-laps.jsonl`, `replays/`, `rr3-custom-rooms-live.json` | CC `--omp-private-rooms` (17258) / `--omp-selector-rooms` (17261) / `--mp-status` (17476) / `--mp-laps` (17480) / `--replays` (17484) / `--custom-rooms-live` (17273) |
| import | `rr3_cc_server.private_player_key` | MP 986-990 imports the whole CC module (guarded by `except ImportError`) |

- Version history: the comment block at lines 224-549 of `tools/rr3_mp_server.py`.

## Other parts

### `tools/rr3_cc_blob.py` (443 lines, no VERSION constant)

What it is: a library + small CLI that decodes/encodes the Cloudcell BinaryBlob sync format
(`CC_Sync.php` bodies): checksum (`checksum`, 51), unwrap of XOR (mode 2) / zlib (mode 1) / plain (mode 0)
with limits (`unwrap`, 75; `MAX_PLAIN` 4 MiB, 68), `wrap` (115), header parsing incl. PRR header strings
`rrname:` / `sig:` / `rrsecret:` / `rrclear:` (132-149, `header` 182), subsync list (`subsyncs` 258),
build tag (`build_tag` 275, `BUILD_REPORT_RE` 69), leaderboard rows (334), race history 10451 (364),
reply builder (`reply` 391). Subsync names table `NAMES` (29).

| command | line | does |
|---|---|---|
| `show FILE... [--hex]` | 415-422 | list subsyncs of each saved request |
| `plain FILE OUT` | 423-426 | write decoded request (contains device ids) |
| `history FILE...` | 427-437 | list Time Trial records of subsync 10451 |
| anything else | 438-439 | prints docstring, exit |

Runs on the box: yes, as a module, not as a process. `rr3_cc_server.py` 2233-2236 does
`import rr3_cc_blob as blob` (ImportError -> `blob = None`); CC refuses `--trusted-sig(s)` (17788),
`--build-allowlist` (17792) and `--answer` (17917) when it is missing. So it must be deployed next to
`rr3_cc_server.py`. MP does not import it. No test named after it, but many CC tests import it (e.g. `tools/tests/rr3_cc_ghosts_test.py`, `rr3_attest_test.py`).

### `tools/rr3_cc_local.py` (344 lines; lib patch tool, not a server)

Points the game's Cloudcell HTTP traffic at our CC server. It does NOT touch the MP master server:
that is `tools/rr3_omp.py` part host (`--mp-host` default `127.0.0.1`, line 354; `--mp-port` default 60000,
line 359, patching `mov wN,#0xea60` at 0xbb0f88 / 0xbb1020 / 0xbb4504); the game port is only sent by MP in
msg 26 (`rr3_omp.py` 51-55).

| part | line(s) | lib sites | default value written | notes |
|---|---|---|---|---|
| `sync` (default part) | 9, 22-39, 123-130, 310, 321-344 | host string 0x49B152 (Sandbox), format 0x40C8A1 (Live), len `mov w9` 0x1CF0B10, port `ldr w4` 0x1D006B0 / 0x1D035E8 -> `mov w4,#PORT` | `--host 127.0.0.1` (256), `--port 8080` (257) | host max 23 chars (`HOST_MAX`, 127); port 443 = https, else http unless part https |
| `sync` v2 time | 40-55, 131, 330 | GET /time port 0x1C7631C -> `mov w4,#PORT` | same `--port` | `--sync-version {1,2}` (259), default 2 (`SYNC_LATEST`, 133) |
| `cdn` | 56-75, 134, 293-303 | "firemonkeys.akamaized.net" at 0x42DBEC | none: `--cdn-host` required (261), exactly 25 chars | `--cdn-short` (262) test-only NUL padding |
| `fallback` | 77-89, 137, 304-309 | "0037-assets.cloudcell.com" at 0x39F58D | none: `--fallback-host` required (264), exactly 25 chars | no `:` allowed (line 306 regex) |
| `https` | 90-105, 142-143, 312-314 | 0x1C75674 `cmp w21,#0x1bb`->`#0x50`; 0x1C75680 `cset eq`->`ne` | n/a | every port but 80 is https |
| `--restore` | 266 | - | puts develified bytes back for the given parts | |

Versions: only part sync has revisions: v1 (host + port, b20..b42) and v2 (+ /time, "Not tested in game",
lines 50-53). `check` recognises both (`state`, 174-205); `patch` writes v2 unless `--sync-version 1`.
`contents()` (226-245) reports e.g. `cc-local=sync@v2=HOST:PORT live+sandbox+cdn=...+fallback=...+https`
(v1 entries carry no `sync@` prefix). No module-level VERSION constant.
Lib-patch-sites rows: `tables/lib-patch-sites.csv` 259-273 (variants host, host-https, cdn, fallback, https).
Test: `tools/tests/rr3_cc_local_test.py`.

Default host/port vs the box: tool defaults are `127.0.0.1:8080` (on-phone test server: start CC with
`--port 8080`, since CC v7.01 defaults to 62002); the box's CC
listens on `--port 62002` (`tools/systemd/cc.args.example` line 3) and `--ghost-url http://servers.example.org:62002`.
The CDN examples in the docstring are `cdn-assets-01.example.org` (b42) and `rr3ad@servers.example.org`
(b41), lines 66-68.

### Config example files (`tools/`)

| file | consumed by (flag, line) | configures |
|---|---|---|
| `rr3-cloud-presets.example.json` | CC `--cloud-save-presets FILE` (17217; needs `--cloud-save`) | preset `character.2.dat` saves members can pick on the site (`presets`: id, name, file) |
| `rr3-custom-rooms.example.json` | CC `--custom-rooms` (17265) and MP `--custom-rooms` (2996), both default `data/rr3-custom-rooms.json`; checked by `rr3_custom_rooms.py` (line 10) | admin custom rooms / scheduled sessions (`rooms`: id, open, start, track, laps, league, size, min_players, private, members, race_now, ...) |
| `rr3-news.example.json` | CC `--news FILE` (17327) | server-side popup broadcast via subsync 10748 (`messages` with targets) |
| `rr3-news-test.example.json` | CC `--news-test FILE` (17370) | test news room items for listed members (`members`, `categories`, `items`) |
| `rr3-omp-schedule.example.json` | CC `--omp FILE` (17416, help names it; needs `--answer`) | OMP schedule, single-car-group form (`week`, `seconds`, `reward`, `place_rewards`, `cars`, `races`) |
| `rr3-omp-events.example.json` | CC `--omp FILE` (not named in CC help; `docs/multiplayer.md` 504; `tests/rr3_cc_omp_test.py` 402 loads it with `server.load_schedule`) | OMP schedule with rotating `events` list (`seconds`, rewards, `races`, `events`); its `_help` says copy to `data/rr3-omp-schedule.json` |
| `rr3-omp-leagues.example.json` | merged into the CC `--omp` schedule (`docs/multiplayer.md` 776, `docs/server-box.md` "Leagues schedule"; `tests/rr3_cc_omp_test.py` 410-412) | weekly league rotation: `events` (per-league car groups, `races`, `ios_leagues`) and `league_rewards`. NOT the `--omp-leagues` file (see section 6) |
| `rr3-omp-groups.json` (not `.example`) | not read by CC. `tools/rr3_onlinemp.py apply --groups` default (`GROUPS_FILE`, line 55); `tests/rr3_cc_omp_test.py` 408 | our `PRR_` OMP car groups (11 keys: PRR_L3_HYPERCAR ... PRR_LMDH) written into `onlinemp.dat.nct` for the asset update |
| `rr3-race-teams-test.example.json` | CC `--race-teams-test FILE` (17345) | Race Teams probe answers (10673/10675/10676) for listed members (`members`, `leave`, `team`, `goal`) |
| `rr3-race-teams.example.json` | CC `--race-teams FILE` (17350) | Race Teams store (`max_members`, `creators`, `next_team`, `teams`, `names`) |
| `rr3-server-vars.example.json` | CC `--server-vars FILE` (17340) | server variables answer (subsync 10712), e.g. `OMP_DamagePenaltyThreshold`, `MDOLLARS_MaxDailyEarn` |
| `rr3-trusted-sigs.example.txt` | CC `--trusted-sigs FILE` (17570; needs `--answer`) | trusted APK signing keys, `name SHA256` per line |
| `rr3-update-callout.example.json` | CC `--update-callout FILE` (17335) | "NEW UPDATE AVAILABLE" callout, subsync 10715 (`version`, `text`, `targets`) |
| `rr3-update-rules.example.json` | CC `--update-rules FILE` (17356; needs attestation) | in-game updater `GET /prr/update`: `apks` and `rules` per APK md5 / member |
| `systemd/cc.args.example` | `rr3-cc.service` `EnvironmentFile` -> `$CC_ARGS` | CC command line (see 5) |
| `systemd/mp.args.example` | `rr3-mp.service` `EnvironmentFile` -> `$MP_ARGS` | MP command line (see 5) |

None of the `.example` files is consumed by MP except `rr3-custom-rooms.example.json` (as a template for `data/rr3-custom-rooms.json`).

### Start / deploy scripts

| file | line | content |
|---|---|---|
| `tools/systemd/rr3-cc.service` | whole (21 lines) | systemd user unit (user `user`): `WorkingDirectory=/srv/rr3`, `EnvironmentFile=/srv/rr3/cc.args`, `ExecStart=/srv/rr3/venv/bin/python3 rr3_cc_server.py $CC_ARGS`, stdout append `/srv/rr3/cc.log`, `Restart=always`, `RestartSec=5`, `StartLimitBurst=5`/300 s, `UMask=0027`, `NoNewPrivileges=yes`. Install doc: `docs/server-autostart.md` (exists). |
| `tools/systemd/rr3-mp.service` | whole (24 lines) | same shape; `After=`/`Wants=rr3-cc.service`; `ExecStart=/usr/bin/python3 rr3_mp_server.py $MP_ARGS`; stdout append `/srv/rr3/mp.log` |
| `tools/systemd/cc.args.example` | 3 | `CC_ARGS=--port 62002 --answer --bind 0.0.0.0 --ghost-url http://servers.example.org:62002 --trusted-sigs data/trusted-sigs.txt --build-allowlist data/build-allowlist.txt --build-admit-file data/rr3-admit.json`; line 2 says the live args are in `docs/server-box.md` "Start CC and MP" and "this example may be older" |
| `tools/systemd/mp.args.example` | 4 | `MP_ARGS=--port 62000 --game-port 62001 --game-host 203.0.113.9 --min-players 2 --max-players 10 --fill-time 30 --build-allowlist data/build-allowlist.txt --admit-file data/rr3-admit.json` (word for word; `203.0.113.9` is a documentation address standing in for the box's own, in the example file too; lines 2-3 say to set it) |
| `tools/prr_site/build-dashboard.py` | 1-30 | not a deploy script: splices `prr_site/index.html` into devel's live dashboard page (local file in/out) |

No shell scripts (`*.sh`), timers, or rsync/scp/ssh deploy scripts under `tools/` or `tools/prr_site/`.

Checking the box: `tools/rr3_box_check.py` (read-only report, run as `user`
in `~/rr3`; [server.md](../server.md) "Checking the box").

