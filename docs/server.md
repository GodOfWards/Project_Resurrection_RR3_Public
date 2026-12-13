# Our servers: what runs, what it serves, where it is written down

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Start here for anything about the server side. This page is an index: it
names every piece that runs, says in one line what it serves and points to
the doc that owns the details. It doesn't repeat deploy history (that is
server-box.md, kept by the deploy coordinator) or feature
specs (each feature's own doc).

- **Every flag, endpoint, Cloudcell request and data file** of CC and MP,
  read from the code: [details/server-details.md](details/server-details.md).
- **What the box runs right now:** run `tools/rr3_box_check.py` on the box
  ("Checking the box" below); the last recorded deploy is at the top of
  server-box.md.
- **Docs that disagree with the box or the code** (found 2026-12-01):
  [analysis/server-diagnostic.md](../analysis/server-diagnostic.md).

## At a glance

As recorded in server-box.md for 2026-11-30 23:55 UTC;
check the live state with `rr3_box_check.py`.

| | |
|---|---|
| Box | `servers.example.org` (`203.0.113.9` here stands in for its address), devel's machine; we are user `user`, folder `/srv/rr3` |
| CC | `rr3_cc_server.py` **v6.85**, systemd user unit `rr3-cc`, `venv/bin/python3`, flags in `cc.args`, log `cc.log` |
| MP | `rr3_mp_server.py` **v0.50**, systemd user unit `rr3-mp`, `/usr/bin/python3`, flags in `mp.args`, log `mp.log` |
| Helpers next to them | `rr3_cc_blob.py` (CC needs it for `--answer`), `rr3_build_policy.py` v1.4 and `rr3_custom_rooms.py` v1.4 (both servers need them to start), `rr3_attest.py` v1.7 (CC, key attestation), `rr3_member_move.py` v4 (CC, member move and link) |
| Not ours | Caddy (web entry, routes `/prr/api/*` to CC), the Jekyll site `site.example.org`, devel's own servers (9080, 9081): devel's, changed only with devel told |
| Asset packs, APKs | not on the box: `rr3-assets.example.org` and `rr3-apk.example.org` (Cloudflare storage) |

## What runs and what it serves

| Port | Process | Serves | Details |
|---|---|---|---|
| TCP 62002 (http and TLS on one port) | CC | the game's Cloudcell sync (`POST /CC_Sync.php`, about 50 subsync ids: results, leaderboards, ghosts, mail, friends, OMP schedule and matches, server variables, news popups, asset update, cloud save, Race Teams), `GET /time`, ghost and save uploads (`/ghost/`, `/save/`), asset lists and packs (`/rr3/live/asset_list_updates*`), key attestation (`/prr/attest*`), the in-game updater (`/prr/update*`) | [CC 2a](details/server-details.md#cc-2a-game--infrastructure-endpoints-handle_any), [CC 3](details/server-details.md#cc-3-cloudcell-subsync-ids-answered-answer_for-13194-13512) |
| same, reached through Caddy (`site.example.org/prr/...`) | CC | the website login and API: about 45 paths under `/prr/login` and `/prr/api/` (public status, live, stats, WTT, rooms, matches, ratings, replays; logged-in me, friends, rooms, cloud save, links; admin held times, resets, stats) and the asset gate `/prr-gate/asset` (Caddy only) | [CC 2b](details/server-details.md#cc-2b-friends-site-and-api-web_answer-15076-15456-prefix-prr) |
| UDP 62000 | MP master | room finding for Online Multiplayer, Race Selector P2P, custom rooms and invites | [MP 1b, 1c](details/server-details.md#mp-1b-ports--protocols) |
| UDP 62001 | MP game server | the race itself (relay between phones), countdown, results, replays | same |
| TCP 80, 443, 8444, 60205 | Caddy (devel) | `/prr/*` redirects and the site; asset requests 302 to `rr3-assets` | server-box.md "Caddy routes" |

**Defaults for a self-hosted server** (CC v7.01, MP v0.54, #1362): CC
listens on TCP 62002 and MP on UDP 62000 / 62001 without `--port`, the
ports `rr3_repoint.py` writes into the lib (before: 8080 / 60000 / 60001).
A lib made with `rr3_cc_local.py` or `rr3_omp.py` alone keeps their own
defaults (8080, 60000): then pass `--port 8080` to CC and `--port 60000`
to MP. CC's `--site-host HOST` (default `site.example.org`) is the site
named in the login code popup, the room and invite popups and the clubs'
`.ics` feed; a host name only, no `https://` and no path. The box passes
every port and no `--site-host`, so its start line is unchanged.

CC and MP never talk over the network: they share files in `data/`
(admit list, leagues, classes, invites, rooms, member links, MP status,
laps, replays). The list is in [MP 1e](details/server-details.md#mp-1e-how-it-talks-to-the-cc-server).

### CC's optional plugins (CC v6.99, #1353)

CC runs fully without key attestation and without the in-game updater's
server part. Both are plugins: a module next to `rr3_cc_server.py` that CC
loads at start when its file is there.

| Plugin | What it adds | Needs |
|---|---|---|
| `rr3_attest.py` (v1.9) | `--no-attest`, `--attest-enforce`, `--attest-ios-exempt`, `--asset-gate-enforce`, `--asset-gate-grace`, `--att-token-key`, `--attest-state`, `--attest-status`; `/prr/attest`, `/prr/attest/challenge`, `/prr/api/att/check`, the asset gate (`/prr-gate/asset` and CC's own asset lists), the sync gate, the `att` log label, the proofs in the Admin tab's reset list | the `cryptography` package (else "attestation disabled") |
| `rr3_cc_update.py` (v1.1) | `--update-rules`, `--update-testers`, `--update-signer`; `/prr/update`, `/prr/update/report` | `rr3_attest.py` (CC refuses to serve with it alone; `--help` and report modes still run, since v7.0) |

With both files, every flag, answer and log line is CC v6.98's: the
box's start line is unchanged. Without them, CC has none of those flags
(an unknown flag stops it, as any other), the paths answer 404, the start
line has no attestation or asset gate note, and CC needs no
`cryptography` (only TLS does, as before). The admin key is CC's own:
`--admin-key FILE` (default `data/prr-admin.key`, made on first start;
`--att-admin-key` is the same flag, kept for the live start line). It
guards the member move, link and unlink, and the attestation plugin's
`/prr/api/att/check`. How a plugin hooks into CC: [details/server-details.md](details/server-details.md#cc-plugins).

Since CC v7.0 (#1357) the plugin files must match CC's release: CC v7.0
needs `rr3_attest.py` v1.9 and `rr3_cc_update.py` v1.1. An older plugin
file (a partial deploy) stops CC with one line naming the file and the
version it needs. The other way works: CC v6.98 starts with
`rr3_attest.py` v1.9, which keeps `load_key_file()` for it, so rolling
back CC alone needs no older `rr3_attest.py` (v6.98 ignores
`rr3_cc_update.py`).

## Where each part is written down

**The box and its operation**

| Topic | Doc |
|---|---|
| Deploy record: current versions, ports, Caddy routes, update and restart steps, admin tasks, folder layout | server-box.md (deploy coordinator's; code PRs don't edit it) |
| Box details: argument tables, folders, the Caddyfile as read on 2026-11-05 (dated: CC v5.23 to v5.37) | details/server-box-details.md |
| systemd units, `cc.args` / `mp.args`, restart and rollback | [server-autostart.md](server-autostart.md), `tools/systemd/` |
| Health check of the box (read-only report) | `tools/rr3_box_check.py` ("Checking the box" below) |
| The public site and its Caddy block | [prr3-site.md](prr3-site.md), [website/](website/) |
| Version numbers of server files (`MAJOR.MINOR`) | [builds.md](builds.md) |
| Every server file's changes, version by version | [tools/README.md](../tools/README.md) (rows for `rr3_cc_server.py`, `rr3_mp_server.py`, `rr3_cc_blob.py`, `rr3_build_policy.py`, `rr3_attest.py`, `rr3_custom_rooms.py`, `rr3_member_move.py`) and each file's version comment block |

**Running CC: protocol, start-up, limits**

| Topic | Doc |
|---|---|
| The sync format (BinaryBlob, subsyncs) | [details/cloudcell-sync-format.md](details/cloudcell-sync-format.md) |
| CC feature by feature, with flags and versions (test server on a PC or phone, `/time`, asset update, allowlist, attestation, cloud save, TLS) | [cloudcell-test-server.md](cloudcell-test-server.md) |
| What a shared internet server needs | [community-leaderboard-server.md](community-leaderboard-server.md) |
| Start-up time, ghost check cache | [cc-start.md](cc-start.md) |
| Memory (`mem:` line, caps) | [cc-memory.md](cc-memory.md) |
| Connection limits (slots, keep-alive, listen queue) | [analysis/cc-overload.md](../analysis/cc-overload.md) |
| Load on the box: memory levels off (~2.5–2.9 GB, no leak), CPU at ~91% of a core (profile open), fix proposals (#1653) | [analysis/cc-load.md](../analysis/cc-load.md) |
| https on the CC port, our CA | [cc-https.md](cc-https.md), [analysis/cc-https.md](../analysis/cc-https.md) |
| Security review (CC v5, MP v0.1x era) | analysis/server-safety.md |

**Who gets in**

| Topic | Doc |
|---|---|
| Build allowlist, admit file | [build-policy.md](build-policy.md) |
| Key attestation, asset gate | key-attestation.md |
| APK signature label (`--trusted-sigs`) | [apk-signature-label.md](apk-signature-label.md) |
| Blocklist (member, IP) | blocklist.md |
| Leaderboard ban | lb-ban.md |
| Held times, cheat checks | cheat-detection.md |
| Website login and secret | [prr-secret.md](prr-secret.md), [prr-login.md](prr-login.md) |

**What CC answers (server-side features)**

| Topic | Doc |
|---|---|
| Online Multiplayer: schedule, leagues, StartMatch, results, ratings; MP master and game server | [multiplayer.md](multiplayer.md) |
| OMP league card and ROOMS tab data | [omp-league-card.md](omp-league-card.md), [omp-league.md](omp-league.md) |
| OMP contact, slipstream, liveries | [omp-contact.md](omp-contact.md), [omp-slipstream.md](omp-slipstream.md), [omp-liveries.md](omp-liveries.md) |
| Custom rooms, player rooms | [custom-rooms.md](custom-rooms.md) |
| Server variables (`--server-vars`): OMP penalty, M$ daily cap | [omp-penalties.md](omp-penalties.md), [mdollar-daily-cap.md](mdollar-daily-cap.md) |
| Asset update (our `events.dat`, OMP groups), iPhone set, uptake report | [cloudcell-test-server.md](cloudcell-test-server.md), [ios-asset-set.md](ios-asset-set.md), [asset-uptake.md](asset-uptake.md) |
| News popups, update callout | [news-broadcast.md](news-broadcast.md) |
| In-game updater offers | auto-update.md |
| Cloud save and presets | [cloud-save-presets.md](cloud-save-presets.md) |
| Friends, mail | [friends-mail.md](friends-mail.md), [prr-social.md](prr-social.md) |
| Clearing your own time | [clear-time.md](clear-time.md) |
| Member move and linked members | [member-move.md](member-move.md), [member-link.md](member-link.md) |
| Race Teams | [race-teams.md](race-teams.md) |
| Metrics, `/prr/api/stats` | [metrics.md](metrics.md) |
| Competition prizes, WTT | [weekly-time-trial.md](weekly-time-trial.md), [limited-time-series.md](limited-time-series.md) |

**Pointing the game at the servers (lib patches)**

| Topic | Doc |
|---|---|
| CC host and port, CDN host, fallback, https (`rr3_cc_local.py`) | [cloudcell-test-server.md](cloudcell-test-server.md) |
| MP master host and port (`rr3_omp.py` part `host`) | [multiplayer.md](multiplayer.md) |
| The APK's network security config (`rr3_cleartext.py`) | [cloudcell-test-server.md](cloudcell-test-server.md) |

## Checking the box

`tools/rr3_box_check.py` (v1.5) writes one read-only report: host
(memory, disk, Python, `cryptography` in the venv when `rr3_attest.py` is
there), both systemd units
(state, restarts, linger), the running commands compared with `cc.args` /
`mp.args`, every `rr3*.py` with its `VERSION` and md5, every file the
arguments name (size, md5; keys hidden), listening ports, local requests
to CC and through Caddy, the TLS certificate's end date, MP's status file,
the end of `cc.log` / `mp.log` (last start, `mem:`, `slots:`, `live:`
lines, tracebacks, the most frequent problem lines), refused connections
(and how long after a CC start they came) and memory per hour over the
last 3 GB of `cc.log`, the journal of the
last 7 days, the data folder by sub-folder and the admin lists (counts only). Each line
starts with OK, WARN, FAIL or INFO.

Copy it next to the servers and run it as `user`:

```bash
scp tools/rr3_box_check.py user@server:rr3/
```

```bash
cd ~/rr3 && python3 rr3_box_check.py > ~/box-check.txt; tail -3 ~/box-check.txt
```

It changes nothing on the box. Its requests to CC are ordinary log lines
in `cc.log`. Player addresses, Android ids and secrets are masked in the
report, so it can be pasted into a session or an issue; `--no-redact`
shows them (keep that output off GitHub). `--no-public` skips the requests
to the public names, `--only logs,http` runs some sections. The box's
own public address stays unmasked: v1.3 reads it from `mp.args`
(`--game-host`), or `--box-ip` gives it (v1.2 had it built in). Test:
`tools/tests/rr3_box_check_test.py`.

## Keeping this page current

- A server PR that adds a flag, an endpoint, a subsync answer or a data
  file adds its row to [details/server-details.md](details/server-details.md).
- A new server-side feature doc gets a row in "Where each part is written
  down".
- Deployed versions are not kept here (they would go stale): the deploy
  record is server-box.md, the live state is the box
  check.
