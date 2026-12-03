# Server diagnostic, 2026-12-01: code, tests and docs

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A check of what the repo says the server runs and serves, against the
code on `main` (CC v6.85, MP v0.50), against itself, and against the box
(section 6: `tools/rr3_box_check.py` report, run by Tom 2026-12-01).

Index of the server side: [docs/server.md](../docs/server.md). Every
flag, endpoint, subsync and file:
[docs/details/server-details.md](../docs/details/server-details.md).

## 1. Tests and a local start

- **All 51 server tests pass** on `main` `26dce12` (49 `rr3_cc_*_test.py`,
  `rr3_mp_server_test.py`, `rr3_mp_traffic_test.py`; about 100 s in
  total). Python 3.13 here; the box has 3.14.
- **CC v6.85 starts** with `--answer` and no data in 4 ms and answers
  `/time` (`X-Request-Start`), `/prr/api/status`, `live`, `stats`, `top`,
  `matches`, `rooms`, `wtt` (200), `/prr/api/me` (401 without a login),
  `/prr/attest/challenge` (200) and an unknown path (503, `--status`).
- **MP v0.50 starts** and listens on both UDP ports; it writes
  `data/mp-status.json`.

## 2. In the code (observed, with lines at CC v6.85 / MP v0.50)

None of these breaks the box today; each is small. Ranked by how likely
it is to bite.

| # | Where | What |
|---|---|---|
| K1 | CC 17384, 18116, 18006 | `--asset-update`, `--asset-test`, `--liveries`, `--news`, `--server-vars`, `--update-callout`, `--race-teams`, `--custom-rooms` do nothing without `--answer`, with no error and nothing in the start line. `--omp`, `--cloud-save`, `--update-rules`, `--trusted-sigs`, `--build-allowlist` refuse to start instead. A typo'd `cc.args` could silently drop a feature. |
| K2 | CC 17847, 4731; 17842 | `--ghosts off` and `--omp-results off` work only in the report modes; in a normal start they create a folder / file literally named `off`. |
| K3 | CC 3482, 3500 | The times file backup is documented as `<times>.bak-v5.45`, but the code writes `.bak-v{VERSION}`: every version that rejects stored entries leaves one more full copy of the leaderboard file. |
| K4 | CC 16427-16464 | `HEAD /prr/api/...` gets 405 **with** a JSON body (seen in the local start). Harmless for browsers; wrong HTTP. |
| K5 | CC 16521-16522 | A blocked ghost upload logs two lines (`blocked ... -> 403`, then `PUT ghost ... -> 403`). |
| K6 | CC 13654, 13762 | CC listens on IPv4 only; its `::1` checks (local slots, asset gate, client IP) can never match. Same in MP (3081), although MP v0.29 matches IPv6 /64 ranges. |
| K7 | CC 17192, 17510, 17556; 17753 | `--event-names` and `--event-index` both default to `data/event-index.csv`; `--omp-groups` reads `../tables/car-index.csv` instead of `--cars`. |
| K8 | CC 6660; 14981-15030 | CC writes two files admins edit by hand: it empties `--secret-resets` after applying it, and site admin actions append to `--lb-banned`. An editor open on either can lose lines. |
| K9 | CC 2475 | The default `--asset-r2-url` has `//rr3/live/` in its path. **To confirm:** may be on purpose (Caddy routes `//rr3/live/*`, the game asks with a double slash). |
| K10 | MP 2441 | `--laps-file` (`data/mp-laps.jsonl`) is only appended to, never trimmed; replays have a retention, laps don't. |
| K11 | MP 3042-3056 | Negative `--grid-timeout`, `--countdown`, `--start-delay`, `--idle`, `--private-ttl`, `--relay-rate` are not refused. |
| K12 | MP 986-990 | MP imports the whole CC module (18,000 lines) for `private_player_key`; MP runs on `/usr/bin/python3`, CC on the venv, so an import that only works in the venv fails quietly in MP. |
| K13 | `tools/rr3-omp-leagues.example.json` | Same name as the default of CC `--omp-leagues` / MP `--leagues` (`data/rr3-omp-leagues.json`), a different format: the example is a schedule rotation, the data file per-member league picks. Copying the example there would feed both servers the wrong file. `rr3-omp-groups.json` vs CC `--omp-groups` is a similar near-clash. |
| K14 | help and usage texts | CC: `--attest-ios-exempt` also needs `--build-allowlist`; `--att-admin-key` also authorises member move, link, unlink; `--cloud-save` help still says lists are always empty; `--port` has no help; the docstring's file list and usage cover a subset. MP usage leaves out `--grid-timeout`, `--leagues`, `--classes`, `--no-leagues`, `--custom-rooms-players`, `--laps-file`. CC's version history has v6.79 after v6.81; MP has two separate changes under v0.49. `rr3_cc_local.py` still says sync v2 is "not tested in game", though every build since b43 uses `/time`. |
| K15 | `rr3_cc_blob.py` | No `VERSION` and no test of its own (the CC tests cover it), though CC refuses `--answer` without it. |

## 3. In the docs: what disagrees

The deploy record (server-box.md) is current
(CC v6.85, MP v0.50, 2026-11-30 23:55 UTC). Most other server text was
right when written and was not updated when the feature went live.

**Deployed versions and state**

| # | Says | But |
|---|---|---|
| D1 | `docs/README.md` server-box row: "Current (2026-11-05: CC v5.45, MP v0.22, policy v1.3)"; build-policy row: "v1.2 live" | box: CC v6.85, MP v0.50, policy v1.4 |
| D2 | `server-box.md` "Deployed files" table: CC v6.72, MP v0.45, attest v1.5; no `rr3_custom_rooms.py` row | its own first line and deploy log: CC v6.85, MP v0.50, attest v1.7, custom rooms v1.4 |
| D3 | `details/server-box-details.md` (whole page, CC v5.23 to v5.37): `--max-connections 64`, `--max-players 10`, `--build-admit-file` "not used", tester set "off", blocklist "not made yet", "no restart after a reboot or crash" | 256 since v5.83; 22 since 2026-11-27; admit file in use; tester set on; 2 members and 4 IP rules; systemd units since 2026-11-10 |
| D4 | `server-box.md` nohup start lines (CC `--omp-data onlinemp-prr-nascar.dat`, MP `--max-players 10`), which `server-autostart.md` names for rollback; `tools/systemd/*.args.example` | the units run `cc.args` / `mp.args`; **no doc holds the full current lines** (the box check prints them) |
| D5 | `server-box.md` "Update and restart": "all four files are needed" (CC, blob, MP, policy) | also `rr3_custom_rooms.py` (both servers refuse to start without it), `rr3_attest.py`, `rr3_member_move.py` |
| D6 | `server-box.md` build allowlist: 7 builds (dated 11-12), 6 builds (first line) | 5 builds in the 2026-11-30 log entry |
| D7 | `server-box.md` Caddy table still routes `firemonkeys.akamaized.net` and `rr3-ddns-01.example.org` | same page: those blocks were gone by 2026-11-10 |
| D8 | `server-box.md` first line: MP loads custom rooms v1.4 "at its next restart" | its log: MP restarted 23:54 UTC to load it |

**Features documented as "not deployed" that the deploy record shows live**

| # | Doc (and its `docs/README.md` row) | Deployed with |
|---|---|---|
| D9 | `cc-https.md`, `analysis/cc-https.md`, `cloudcell-test-server.md` ("today's CC is plain http"): no CA, nothing on the box | TLS on :62002 since CC v6.67, 2026-11-27 (key path `cc-tls/` in the doc, `/srv/rr3/tls/` on the box) |
| D10 | `cc-memory.md`: v5.89 "not deployed yet" | 2026-11-12 |
| D11 | `cc-start.md`: v6.38 "not deployed" | v6.39, 2026-11-23 |
| D12 | `multiplayer.md`: CC v5.47, v5.99, MP v0.33 replays, CC v6.81 "not deployed"; `ios-asset-set.md`: v6.81 "not on the box yet" | 2026-11-06, 2026-11-12, 2026-11-30 |
| D13 | `race-teams.md`, `member-link.md`, `custom-rooms.md`, `mdollar-daily-cap.md`, `metrics.md`, `lb-ban.md`, `news-broadcast.md`, `omp-liveries.md`, `cheat-detection.md` (v5.94), `key-attestation.md`, `auto-update.md` | all in deploys between 2026-11-10 and 2026-11-30 |

**Older text not marked as history**

| # | Says | But |
|---|---|---|
| D14 | `community-leaderboard-server.md` (2026-10-28): `/time` unanswered, ports 80/443 unreachable, no block for `servers.example.org` | `/time` answered since b43; Caddy on 80/443 |
| D15 | `analysis/server-safety.md`: "box runs CC v5.35 / MP v0.20" | a review of that era; still valid as a review, not as state |
| D16 | `tools/README.md` CC row jumps from v6.81 to v6.85; attest row ends at v1.4, policy at v1.3 | v6.82 slipstream, v6.83 login cap, v6.84 asset gate grace; attest v1.7, policy v1.4 |

## 4. Organisation

- **`docs/README.md` has no Server section.** The box, autostart, https,
  site and test-server rows sit under "Game library patches"; start-up,
  memory, overload and safety under "Game data and research". This PR adds
  one row at the top pointing to [docs/server.md](../docs/server.md) and
  moves nothing.
- **`server-box.md` is a deploy log.** Its first line is 7 KB, and one
  line under "Start CC and MP" is 150 KB (every deploy since 2026-11-03 in
  one paragraph). It reads poorly and every deploy edits that same line,
  so two deploy PRs conflict. Suggestion for the deploy coordinator
  (not done here): current state at the top as a short table, the log as
  dated entries, newest first, one paragraph each, or in its own
  `docs/details/server-box-log.md`.
- **No doc listed every flag, endpoint and subsync together.** That is now
  [docs/details/server-details.md](../docs/details/server-details.md),
  built from the code.

## 5. Follow-ups (not done, each Tom's call)

1. Docs: update the stale statuses D9 to D13 and the `docs/README.md`
   rows D1, D16 (a docs-only PR, one sweep).
2. Deploy coordinator: D2 to D8 in `server-box.md` and
   `details/server-box-details.md` (or mark that page as dated
   2026-11-05 at its top), and the reshaping in section 4.
3. Code, small: K1 (log the ignored flags in the start line, or refuse),
   K2, K4, K5, K14; K13 (rename the example to
   `rr3-omp-league-rotation.example.json`).
4. Code, to decide: K3 (one backup, not one per version), K8 (CC
   appending to admin files), K10 (trim `mp-laps.jsonl`), K6 (IPv6).
5. Box: rotate `mp.log` (W1); decide W7 (`PRR b61-stable` in the tester
   set); run the box check now and then to see how fast `data/saves`
   grows (W6).
7. Code, to decide: restarts refuse phones for 3 to 5 minutes (W2).
   Shorter starts (`cc-start.md`) or a gentler first minute (e.g. a
   short `Retry-After`/503 instead of a closed connection while slots
   are full) would soften every deploy.
6. Code, small: K16 (one write per log line).

## 6. The box (`rr3_box_check.py` v1.0, 2026-12-01 12:36 UTC)

Run by Tom as `user` in `~/rr3`: 76 OK, 2 WARN, 1 FAIL. The FAIL and one
WARN were the script's, not the box's (B1, B2); fixed in v1.1.

**As expected**

- Units `rr3-cc` (since 2026-12-01 00:01:21) and `rr3-mp` (since
  2026-11-30 23:55:27) active, 0 automatic restarts, linger on; in 7 days
  23 CC and 10 MP starts, all by hand (deploys), no failures in the
  journal.
- **Every server file equals `main`:** CC v6.85, MP v0.50, blob, policy
  v1.4, custom rooms v1.4, attest v1.7, member move v4 (same md5s as in
  section 1). Also on the box: `rr3_cloud_preset.py` v1,
  `rr3_metrics_backfill.py` v1, `rr3_omp_recount.py` v1.0.
- Both processes run exactly `cc.args` / `mp.args`, and every file they
  name is there. Python 3.14.4, venv `cryptography` 50.0.2.
- Ports 62002 (TCP), 62000 and 62001 (UDP) listening; Caddy 80, 8444,
  60205; Jekyll 4000; devel's 9080, 9081.
- Local CC, Caddy and public requests all answer as `server-box.md`
  says (`/prr/` → `/dashboard/`, `/update` → getting started, `:80
  /prr/login` → prr3, `:60205` packs → `rr3-assets`). CC's clock matches
  the box.
- TLS on 62002: TLS 1.3, certificate `CN=servers.example.org` from
  `Project Resurrection CA`, ends 2027-12-29 (393 days).
- Load at the time: 415 online (1,219 in the hour), 7,898 players and
  538 races today, 2 OMP rooms, 39,433 registered.

**The current command lines** (resolves D4; `cc.args` changed
2026-11-29 15:00, `mp.args` 2026-11-27 01:43 UTC):

```
CC_ARGS=--port 62002 --answer --bind 0.0.0.0 --ghost-url http://servers.example.org:62002 --omp data/rr3-omp-schedule.json --omp-data onlinemp-prr.dat --trusted-sigs data/trusted-sigs.txt --build-allowlist data/build-allowlist.txt --asset-update assets --attest-enforce --attest-ios-exempt --build-admit-file data/rr3-admit.json --cloud-save --cloud-save-restore data/cloud-save-restore.txt --cloud-save-presets data/cloud-presets.json --cloud-save-restore-all --prize-events data/prize-events.csv --asset-test test --asset-testers data/asset-testers.txt --news data/rr3-news.json --news-refused --asset-update-ios assets-ios --update-callout data/rr3-update-callout.json --ratings on --ratings-start 2026-11-17 --update-rules data/rr3-update.json --omp-card-build 60 --server-vars data/rr3-server-vars.json --liveries data/liveries --omp-contact-build 58 --omp-card-tracks-build 61 --tls-cert /srv/rr3/tls/server-chain.pem --tls-key /srv/rr3/tls/server.key --asset-update-ios-build 15 --omp-card-ios-build 15 --omp-rooms-build 62 --race-teams /srv/rr3/data/rr3-race-teams.json --race-teams-test /srv/rr3/data/race-teams-test.json --asset-packs data/asset-packs --asset-r2 data/asset-r2.txt --omp-groups-ios-build 15 --omp-contact-ios-build 15
MP_ARGS=--port 62000 --game-port 62001 --game-host 203.0.113.9 --min-players 2 --max-players 22 --fill-time 30 --build-allowlist data/build-allowlist.txt --admit-file data/rr3-admit.json
```

(`--game-host` is shown as the documentation address `203.0.113.9`; the
box's real address is in `docs/server-box.md`.)

Not set: `--omp-slipstream-build` (slipstream off, as recorded),
`--custom-rooms` (default file), `--asset-gate-enforce` (no gate in Caddy).

**To look at (box)**

| # | Seen | Why it matters |
|---|---|---|
| W1 | `mp.log` **23.5 GB**, `cc.log` 3.1 GB, rotated only by hand | 176 GB free now (35%). MP's log grows fastest. A rotation by hand (or a user cron with copy and truncate; the units append, so truncating is safe) would do. |
| W2 | CC refused **12,228 phone connections** since its 00:01 start (all 256 slots busy at some point); now 79 busy, peak 117 | **Answered (second run):** all within 5 minutes after the 00:01 restart; see below. |
| W3 | CC RSS **1.9 GB** after 12 h (peak 2.2 GB); 8 GB box, 1 GB swap in use; load 4.0 on 4 CPUs | **Answered (second run):** 1.5 to 2.0 GB, no steady growth. |
| W4 | In the last 16 MB of `cc.log`: 602 slow syncs, 394 slow `PUT /save`, slowest request 14.4 s, lock wait up to 0.7 s | Same window as W2; `analysis/omp-match-creation.md` (lock behind leaderboard rebuilds) may be the same story. |
| W5 | Two log lines on one line, dozens of times (K16 below) | Log lines lost to `grep`; the box check splits them again since v1.1. |
| W6 | `data/` is **45.9 GB in 246,164 files** | **Answered (second run):** 42.8 GB are cloud saves. |
| W7 | `data/asset-testers.txt` holds `PRR b61-stable`, and b61-stable is on the allowlist | `server-box.md` (CC v6.50): "remove before b61 goes public". Every b61-stable phone gets the tester asset set. Tom's call. |
| W8 | The unit files on the box differ from `tools/systemd/` by md5 | **Settled:** the box's copies are the repo's without the comment lines at the top (md5 of the repo files without `#` lines = the box's). Nothing to do. |
| W9 | `/etc/caddy/Caddyfile` md5 `6aee11f1…`, changed 2026-11-16 | Matches neither copy in `docs/details/` (expected: they are from 11-06). |

**Second run (v1.1, 12:53 UTC): W2, W3, W6 answered**

- **W2, refused connections: a stampede after each CC restart, not
  load.** The last 3 GB of `cc.log` (7,267 minutes, about 5 days, 16
  starts) has 128,211 refused phone connections in 100 minutes. The worst
  minutes are 15:03, 19:39, 20:48, 23:46 and 00:04:56, each 3 to 4 minutes
  after a restart in the journal (2026-11-29 15:00:15, 19:36:40, 20:45:07;
  2026-11-30 23:45:58; 2026-12-01 00:01:21, which also came right after
  the new asset list at 00:00). The last refused minute was 00:05:56;
  none in the 12 hours since, with at most 117 of 256 slots busy. While CC
  starts (about 45 s), every phone's sync fails; they all come back at
  once and fill the slots for a few minutes. Every deploy costs that.
  The same stretch has the slowest request (2,209,560 ms, 37 min) and the
  longest lock wait (136 s); which requests those were isn't in the
  `slots:` lines. v1.2 prints how long after a start each refused minute
  came.
- **W3, memory: no leak.** Since the 00:01 start, RSS goes up and down
  between 1,511 and 2,002 MB hour to hour (1,409 to 1,874 MB after
  `malloc_trim`), with no steady rise over 12 hours. v1.1's "+285 MB/h"
  compared only the last two hours; v1.2 fits a slope over the whole run
  instead.
- **W6, disk: cloud saves are 42.8 GB of the 45.9 GB in `data/`**
  (`data/saves`, 101,321 files). Since CC v6.55 each member keeps the 3
  newest uploads plus the newest of each of the last 7 UTC days, plus the
  pin and the preset base: up to about 11 saves of up to 4.3 MB each.
  Old files go only when that member uploads again, so it grows with the
  number of players. At 176 GB free that is not urgent. Running the box
  check now and then shows the growth; `--cloud-save-days` (default 7) is
  the knob if it gets close. **Saves per member** (Tom, 2026-12-01,
  `.bin` files per folder in `data/saves`): 31,391 members, 100,812
  files; 1: 5,107, 2: 4,183, 3: 12,058, 4: 4,387, 5: 2,596, 6: 1,562,
  7: 921, 8: 403, 9: 140, 10: 29, 11: 4. Only 21,039 files (21%, about
  9 GB) are beyond the 3 newest, so D7's daily versions are not what
  fills the disk; the 3-per-member base times the number of players is.
  Back to 3 (`--cloud-save-days 0`) would free at most ~9 GB, slowly.
  The larger lever would be dropping saves of members who haven't synced
  in N days (new code, a policy to design first). The rest: liveries 1.0 GB, ghosts 0.7 GB,
  replays 0.6 GB, asset packs 0.3 GB, race history 0.25 GB, member-move
  backups 0.23 GB.
- **K16 confirmed:** 136 joined log lines in the last 16 MB of `cc.log`.
- Also seen: a few `save check failed: member N: …bin: bundle files
  [...]` lines (cloud save uploads refused by the integrity check, #514);
  expected behaviour, 2 lines each.

**In the docs (adds to section 3)**

| # | Says | But |
|---|---|---|
| D17 | `server-box.md`: Caddy on TCP 80, **443**, 60205 (+ UDP 443) | nothing listens on 443 (the Caddy-CA sites on 443 were removed by 2026-11-10) |
| D18 | `server-box.md`: allowlist 6 builds (b57, b61, b62, i13, i14, i15) | 5: b57-stable, b62-stable, i15-beta, b61-stable, b63-alpha (2026-11-30 23:18) |

**In the code (adds to section 2)**

| # | Where | What |
|---|---|---|
| K16 | CC, every `print(..., flush=True)` from handler threads | Python's `print` writes the text and the newline separately, so two threads' lines interleave: `POST /time -> 1796….0[----] 12:… slow: PUT /save/…` on one line. Fix: one write per line (`sys.stdout.write(line + "\n")`, or a lock in one log function). |

**In the script (fixed in v1.1)**

- B1: the public TLS request was checked against the system's CAs, which
  don't know ours, so it FAILed. v1.1 checks it against the CA in
  `--tls-cert`'s chain file.
- B2: TCP 443 was expected (from `server-box.md`); dropped (D17).
- v1.1 adds: a scan of the last 3 GB of `cc.log` for `slots:`, `mem:`
  and start lines (refused minutes, worst minutes, memory per hour);
  `data/` summed by sub-folder; joined log lines split again.
