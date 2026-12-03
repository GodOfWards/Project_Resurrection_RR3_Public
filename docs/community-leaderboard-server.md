# Community leaderboard server: what the network team needs (summary)

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status: plan (2026-10-14); done since 2026-10-25.** The shared server runs on
devel's box (`servers.example.org`, b37 confirmed 2026-10-26; today's state,
versions and start commands: server-box.md). This page keeps
the plan and its history; where the two differ, server-box.md is right.
The plan: moving the leaderboard server that works on
one phone ([cloudcell-test-server.md](cloudcell-test-server.md), build b21)
to a server on the internet that all players share. Nothing in this page is
tested with a remote server yet. Wire format:
[details/cloudcell-sync-format.md](details/cloudcell-sync-format.md).

## 1. The endpoint

One URL, one method:

```
POST http(s)://HOST:PORT/CC_Sync.php
```

- Body and reply are binary "BinaryBlob" data (a checksum, XOR
  scrambling and zlib), not JSON. `tools/rr3_cc_blob.py` reads and writes it
  (`unwrap`, `wrap`, `subsyncs`, `reply`); `tools/rr3_cc_server.py` is a
  working single-player server to start from. Both are plain Python 3 with
  no extra packages.
- A reply is HTTP 200 with a body wrapped twice: `wrap(wrap(plain, 1), 2)`.
  Any other status makes the game treat the sync as failed and send it
  again later (that is safe).
- The game sends a sync every few seconds while it runs, 0.2 to 40 KB each.

**Transport.** The game picks the scheme from the port: port 443 means
https, any other port means plain http.

- https on 443 (recommended): needs a certificate Android trusts (for
  example Let's Encrypt). No other APK change.
- http on another port (for example 8080): works, but every request
  carries the phone's Android id, advertising id and Synergy id
  unencrypted, and the APK must allow cleartext traffic
  (`tools/rr3_cleartext.py`, already part of the b20/b21 builds).

**Host name.** At most **23 characters** (the patch reuses the space of a
23-character string in the library), or an IP address. Example:
`lb.example.org`.

**Same host, other paths.** The patch moves the whole Cloudcell domain, so
the game also sends `GET https://HOST/time` and Cloudcell asset requests
there (port 443, https). They fail today on EA's dead servers, so a 404 is
fine. Careful with `/time`: the native Cloudcell client takes server time
from the `X-Request-Start` reply header
([analysis/network.md](../analysis/network.md)), and that time decides
which limited-time events are live; do not send that header unless it is
the real time. It is read only from the `/time` reply (traced
2026-10-22: [analysis/online-multiplayer.md](../analysis/online-multiplayer.md),
"Why the cached time never refreshes"). Since `rr3_cc_local.py` sync v2
(issue #197) `/time` goes to `http://HOST:PORT/time` like the syncs, and
`rr3_cc_server.py` v5.14 answers it with its own clock
([cloudcell-test-server.md](cloudcell-test-server.md), "Server time").

## 2. What the server has to answer

Everything else can get HTTP 503 (as the test server does):

| Subsync | Sent when | Answer |
|---|---|---|
| 10451 race results | after every finished race; the game keeps them queued until accepted | store them, reply `u32 1, u32 0`. Each record: event id, mode (13 = Time Trial), time in ms, car id, PR |
| 10477 leaderboard | a leaderboard is opened | rows for the event id in the request, sorted by time: name, `[tag]`, car id, PR, rank (from 0), time in ms; header: index of the asking player's row, leader's time, number of players |
| 10484 leaderboard groups | with 10477 | at least one group (an empty list crashes the groups tab) |

A request mixes several subsyncs; the reply must have one answer per
subsync of the request, in the same order (empty for those it does not
handle). `blob.reply()` does this.

## 3. Telling players apart

`rr3_cc_server.py` (2026-10-15) keeps each player's own best time per
event, so it can run as the shared server:

- **Who is asking.** Every request header holds the package name, the
  phone's **Android id** (16 hex digits), an advertising UUID, the
  13-digit **Synergy id** (EA's player number, from the game's EA Nimble
  library; the same number shows as `Synergy Id` in the stats upload), the
  OS and the phone model. The server tells players apart by the Android id:
  Android gives every phone its own (per APK signing key), it stays the
  same across reinstalls of an APK signed with the same key, and no player
  has to set anything up. The Synergy id is the fallback only: Nimble gets
  it from EA's servers, which are gone, so new players may have none, and
  players who copied the community `files` folder may share one (neither
  checked). `blob.header()` reads both and also handles a header whose
  Synergy id is empty (the header then ends before offset 310).
- **Player key.** The server does not store the ids themselves: each
  request's Android id (or Synergy id) becomes a player key
  `h:<64 hex digits>`, an HMAC-SHA256 made with a 32-byte secret in
  `server.key` (`--server-key`, default next to the script, created on the
  first start with `--answer`). Times, usernames and member ids are kept
  by player key. Keep the key private and back it up: with a new key every
  player gets a new player key, so a new member id and no times or ghosts.
- **No usable id (iOS, issue #299).** A request with neither a 16-hex-digit
  Android id nor an all-digit Synergy id gets the player key `unknown`:
  every such phone would share one member. An iPhone has no Android id
  (its `identifierForVendor` is a UUID) and may send no Synergy id now
  that EA's servers are gone. From CC v5.34 such a request's log line shows
  the *shapes* of its header strings, never their values, e.g.
  `player unknown (ids text19 text17 uuid uuid0 text3 text10)`
  (`blob.id_shape()`: `uuid`, `uuid0` = all zeros, `16hex`, `digitsN`,
  `hexN`, `textN`). **From CC v5.46** an iPhone is keyed by its
  `identifierForVendor`: the iOS header holds a count and `u32 type` +
  string entries, type 1 = the IDFV (before v5.46 the parser read the
  type `1` as the 1-byte string `$` and lost the id: the `text1` of the
  first i03 test). The IDFV becomes the player key `h:…` like an Android
  id (identifier type `i`), so the iPhone gets its own member id and its
  syncs without a subsync 68 pass the build gate as `(cached)`. The IDFV
  stays the same while the app keeps its signing team; a re-sign with
  another Apple ID gives a new IDFV and so a new player. `--names` accepts
  an IDFV as a key. A typed entry's shape shows as `TYPE:shape` (e.g.
  `3:uuid0`, the advertising id with tracking denied).
- **Display name.** The unpatched game does not send the player's name (not
  found in any request); a library patched with `rr3_username.py` sends the
  name the player typed in ENTER RACING CODE, and the server keeps it in
  `--usernames` ([leaderboard-username.md](leaderboard-username.md);
  `--names` still wins). New players show as `Racer` + the last 4 characters of
  their player key. The server owner gives real names in a JSON file passed
  with `--names`, read again on every request:
  `{"<Android id>": "Tom"}` (a Synergy id or a player key works too). The
  server window prints the first and last
  characters of each request's player key and its member id, which helps
  match a player to an id.
- **Times file.** `{"<event>": {"<player key>": {"name", "time_ms",
  "car", "pr", "date"}}}`. Times stored by older versions are keyed by
  name; with `--name` the first player that connects takes them over.
- **Privacy.** Each request holds the phone's ids. Since v5.1 the
  server saves request bodies in `--out` only with `--save`; never use it
  on a shared server.
- **Race Selector** (v5.5, issue #153). Every Debug Race Selector race
  is event 18130, whatever the track and car, so the server keeps nothing
  for it: results (10451) and ghosts (10694) are accepted and dropped,
  and 18130 entries or ghosts stored before v5.5 are not sent. Bests per
  track and car stay on each phone
  ([race-selector-times.md](race-selector-times.md)). Details:
  [cloudcell-test-server-details.md](details/cloudcell-test-server-details.md),
  "Race Selector".
- **Limits** (v5.1, issue #143,
  analysis/server-safety.md). Every phone
  is untrusted. Bodies over 1 MB (syncs: 8 MB, v5.40, issue #299: iOS sends larger syncs) get 413, a bad `Content-Length` or chunk
  size 400, a connection idle for 30 s is closed; since v5.10 a request
  must arrive complete within 60 s and at most 64 connections are handled
  at once (`--max-connections`; 256 since v5.83); since v5.83 (#248) a
  connection idle after a request is closed after 2 s
  (`--keepalive-s`; 0 = after every answer), the listen queue is 512
  (`--listen-queue`), `--per-ip N` can cap one IP's phone connections
  (off by default), requests taking 1 s or more get a `slow:` log line and
  a `slots:` line once a minute shows slot use, refusals and request
  times (details: [cloudcell-test-server-details.md](details/cloudcell-test-server-details.md),
  "Limits"; why: [analysis/cc-overload.md](../analysis/cc-overload.md)); since v5.12 one IP adds at most 10 new
  players an hour (`--new-players-per-ip`; 0 behind a reverse proxy),
  open ghost upload keys are capped (2 per player, 256 in all), a
  leaderboard sends the 100 fastest rows plus your own, and with
  `--events tables/event-index.csv` (copy the file next to the server)
  only the game's real events are kept; a body must be wrapped
  as the game does (one XOR layer around zlib or plain, unpacked at most
  4 MB); a Time Trial result with a negative car id or a PR that is not a
  number from 0 to 1000 is not stored or shown. Since v5.42 ghost files
  are checked (issue #357); since v7.03 a ghost with a NaN, infinite or
  far-off position is refused too. A reverse proxy (Caddy or
  nginx, section 5) is still the better shield against floods than the
  server's own limits.
  Since v7.04 (PC threat model, `pc_port/analysis/pc-threat-model.md` §4)
  syncs are rate-limited per player (`--sync-rate 2 --sync-burst 60`)
  and syncs and site requests per IP (`--ip-rate 20 --ip-burst 200`),
  checked before the server lock. `--rate-mode log` (the default) refuses
  nothing: a `rate:` line once a minute counts requests past each limit
  and the busiest counts (numbers only), so the enforce values can be set
  from real traffic; `enforce` answers 429. Race history keeps at most
  500 lines per member a day (`--race-history-day-max`), cloud save
  upload keys are 256 and a pending one is never dropped for another
  member's, site search is 10 a minute per member (`--search-per-min`),
  and wrong link codes are capped per IP (`--link-ip-tries 20`) and for
  everyone (`--link-global-tries 300`). Details:
  [cloudcell-test-server-details.md](details/cloudcell-test-server-details.md), "Limits".
- **Car list and times** (v5.45, issue #143 item 5,
  analysis/server-safety.md 2.5). A Time
  Trial result is stored only if its car is in the game's car list, its
  PR is a number from 0 to 1000 and its time is from 1 ms to 30 min; rows
  that fail are not sent in 10477, 10516, 10419 or 10486 and mail no one,
  and a ghost whose car is not in the list is dropped at 10694. The list
  is `data/car-index.csv` next to the server (a copy of the repo's
  `tables/car-index.csv`, the game's 540 cars from `cardesc.list`, which
  match the car lists of every career tier in `events.dat`); `--cars FILE`
  names another file, `--no-cars` turns the check off. Without the file
  the server starts with `WARNING: car ids not checked` and checks only
  car >= 0, as before. At start, stored times that fail (or have missing
  or wrong-typed fields) leave the times file: the file is first copied
  to `<times>.bak-v5.45`, the entries go to `<times>.rejected.json` with
  the reason, and each one is logged (`time EVENT PLAYER rejected: ...`).
  Stored ghosts with a car not in the list move to `ghosts/rejected/`,
  as v5.42's checks do. A refused upload is logged on the sync line:
  `(refused N result(s): car 999 not in the car list)`. Untested in game.
- **APK signature label** (v5.11, issue #143,
  [apk-signature-label.md](apk-signature-label.md); works in game, b50 2026-11-03).
  `--trusted-sig <SHA-256>` (devel's signing certificate, repeatable)
  makes every log line say `apk devel`, `apk other` or `apk unknown`
  (APKs without the smali change). Log only; the digest is public, so
  it is a label, not proof. Devel's digest:
  `0000000000000000000000000000000000000000000000000000000000000000`; on devel's box add
  `--trusted-sig 0000000000000000000000000000000000000000000000000000000000000000` to the
  Cloudcell command once an APK with the smali change is out. Since
  v5.13 `--shadow-other` hides `apk other` players' times, ghosts and
  mail from everyone else (they still play normally).
- **Member id** (issue #95, 2026-10-19; confirmed in game with b30 on
  2026-10-20). Online ghosts
  are keyed by member id, so each player gets their own: whole numbers
  from 1000, handed out in order on a player's first request, never
  changed or reused. They are kept by player key in `--members` (default
  `tools/data/rr3-members.json`): `{"next": 1003, "members": {"<player key>":
  1000, ..}}`; `next` keeps a removed player's id from being handed out
  again. At start, every player in the times file without an id gets one,
  oldest first (earliest `date`); old entries keyed by name get none. The
  reply carries the asking player's id, and each leaderboard row carries
  its player's id as `i18` (0 for old entries keyed by name). A request
  without a player key gets 1, as before: the game treats 1 as "no member"
  (it never downloads a ghost of member 1 and hides the Cloudcell ID; a
  fixed 1 at 0x600f30, inferred). The server window prints the shortened
  player key and member id on each request. Ids are public (every row) and
  not derived from phone ids. **Effect for players:** the game names its
  own Time Trial ghost files after the member id (`tt_replay<member>_<car>`,
  so far `tt_replay1_<car>`); after the switch the old ghost and its live
  delta are probably not found and start over at the next best (accepted;
  manual import: issue #96). Research:
  [analysis/leaderboard-ghosts.md](../analysis/leaderboard-ghosts.md).
- **Ghosts** (issue #94, 2026-10-20; upload and Watch Replay tested in
  game, see below). After each Time
  Trial the game asks for an upload slot (10695); the server answers with a
  one-use key and the URL `http://<Host header>/ghost/<key>` (or
  `--ghost-url` + `/ghost/<key>`, for example `https://lb.example.org`
  behind a proxy). The phone PUTs the ghost file there (at most 64 KB since v5.42; an
  unknown or used key gets 404; a file that fails the ghost validator,
  `analysis/ghost-files.md` §4, gets 400), then links it (10694: event, lap time,
  car; since v5.42 the file's event, car and lap must match, else it is
  dropped). The server keeps one ghost per member id and event, the fastest
  (a tie replaces the old one), as `<member>_<event>.bin` in `--ghosts`
  (default `tools/data/ghosts`), with `index.json` holding the open keys
  and each ghost's lap time, car and date. Keys unused for a day are
  dropped; a failed upload (10696) drops its key. When a phone asks for a
  ghost (10476: member id, event, car or -1) it gets the file inline with
  the owner's name and tag and no livery, or "none" (also when a car is
  given and differs from the stored ghost's). The game asks for another
  player's ghost from the leaderboard row menu (Watch Replay) and for its
  own only when it has no local best for the event (a reinstall). **Ghost
  Challenge** first sends 10516 (member ids `[you, rival]`); since v5.6 the
  server answers it with one row per asked player who has a time on the
  event (name, member id, rank, lap time, car; Ghost Challenge itself worked
  in game 2026-10-23/24 on b34, but used 10476 and sent no 10516). A phone that has been offline uploads all its queued
  ghosts at once (33 on Tom's phone); only the fastest per event is kept.
  The ghost file is stored as sent; the phone itself checks event, car,
  track and that the time matches the leaderboard row. Formats:
  [analysis/leaderboard-ghosts.md](../analysis/leaderboard-ghosts.md).
  **Test, 2026-10-20, b30, two phones (members 1000 and 1001), Vtec for
  Victory (event 39675):** each phone uploaded its queued ghosts on first
  contact (40 and 12; every PUT 200, every link kept or "slower"); a new
  best uploaded its ghost and 10451 within seconds; Watch Replay on the
  other phone's row downloaded its ghost (10476, status 1) and played it,
  both ways, each ghost's time equal to its row; the ghost car follows a
  sensible line at the right speed and finishes where it should. Also seen: a phone asked
  for its own ghost (10476 with its own member id) and got it; one phone
  uploaded the same ghost twice in one request (both linked). Not
  explained: the first Watch Replay attempt, a few minutes earlier, sent no
  10476 and showed MISSING GHOST. Not tested: a ghost whose time differs
  from the row, Ghost Challenge.
- **Ghosts for later players** (2026-10-26, from the code, not tested).
  Ghosts live on the server, not in a build: a player who joins later,
  on any build that syncs to the same server, can Watch Replay the ghosts
  already stored (for example those recorded with b37 on
  `servers.example.org:62002`). To keep them, keep and back up
  `--ghosts`, `--members`, `--times` and `server.key` together; losing
  any of them loses ghosts or their link to the leaderboard rows.
  Limits (no row because of `--skip-queued`, car or time mismatch, Race
  Selector, multi-lap `best@v4` ghosts, no livery):
  [analysis/leaderboard-ghosts.md](../analysis/leaderboard-ghosts.md) §8.
- **Mail "someone beat your time"** (v5.6; shown in game with b37 and
  `rr3_friends_mail.py`, 2026-10-26). When a new
  best passes another player's best on an event (that player was ahead or
  level before), the server keeps a mail for that player in `--mail`
  (default `tools/data/rr3-mail.json`; at most 20 per player, 30 days, one
  per event). Since v5.9 one new best mails at most the 20 fastest
  players it passed, and the mail file is written once per request (a
  best passing thousands of players froze the server, #143). The phone
  asks with 10459 from the event map, at most every
  15 minutes, sending the time of its last check; the server sends the
  newer mails with the sender's name and member id. The phone shows a
  pop-up and a mail; tapping it opens Ghost Challenge against the sender.
  Only real players send mail (the test rows are gone since v5.30). **Tested 2026-10-23/24 (two
  phones):** the server sent 3 mails, the phones showed none. The phone
  keeps a mail only for an event it has friend results for (a
  `res_<event>.pld` file or that event in memory, 0x1357384), and only
  the reply to subsync 10419 makes them
  ([analysis/friends.md](../analysis/friends.md)). **v5.7** answers 10419
  (each event asked, no friends yet), so mail for those events should be
  kept; the phone sends 10419 only now and then (after some races, for
  some event cards). Not tested in game. Layouts:
  [analysis/leaderboard-ghosts.md](../analysis/leaderboard-ghosts.md) §7.
- **Friends' details** (v5.53, issue #278). The phone (with
  `rr3_prr_social.py` v2) sends 10472 from the event map at most every 10
  minutes, with its own 26 stats and a car list. The server keeps them in
  `--friend-details` (default `tools/data/rr3-friend-details.json`) and
  answers with one record per PRR friend: name, member id, and that
  friend's stored stats (27 in the reply: the friend's number of friends
  is added, v5.54) and cars. These records fill the friends screens
  and "N friends own this car". **v5.53 read 27 stats and refused every
  real request** (b52 test, 2026-11-06); v5.54 reads the real layout.
  The car list is, in practice, the owned garage (113 cars for Tom;
  analysis §9.9). Details: `docs/details/prr-social-details.md` §6. v5.54 live on
  the box since 2026-11-06 ~22:09; not tested in game. **v6.10** (#759)
  no longer rewrites the file on every change under the server lock: it
  is saved (compact JSON, same structure) at most every 30 s and at a
  clean stop (SIGTERM); a crash loses at most 30 s of details, which the
  phones send again.
- **Times, ghost index and attest state written in the background**
  (v6.39, issue #1008). The same as friend details since v6.10: a change
  only marks the file; it is saved (compact JSON, same structure) at most
  every 30 s and at a clean stop, outside the server lock. Before, every
  ghost upload rewrote the whole ghost index three times, indented, under
  the server lock; at peak on 11-22 that filled all 256 phone slots and
  phones lost the OMP StartMatch ("match creation failed"). A crash loses
  at most 30 s: a new best or ghost from then, or an upload key given out
  then (that ghost's upload fails). The request log number no longer takes
  the server lock, and `slow:` / `slots:` lines show how long a request
  held it (`lock held`). Details: `docs/details/cloudcell-test-server-details.md`,
  "Limits".
- **News room test** (v5.55, issue #427, test only, off by default).
  `--news-test FILE` answers the news room sync 10748 (sent at game
  start) for the member ids listed in the JSON file, with its categories
  and items (example `tools/rr3-news-test.example.json`; layout in
  `analysis/online-multiplayer.md` "News items can open the invite
  popup"). The file is read at every 10748, so edits need no restart;
  other members get no answer, as before. Used to find where a news item
  shows and whether its deep link (`rr3://MULTIPLAYERINVITE/…`) opens the
  OMP invite popup.
- **News broadcast** (v5.85, issue #644). `--news FILE` answers 10748
  with one-time popups from a JSON file (e.g. "please update"), targeted
  by build (`build_below`), member or platform, and merged with the test
  items and invite popups in one answer. Re-read on change, no restart.
  See [news-broadcast.md](news-broadcast.md). With `--news-refused`
  (v6.07, #762) a sync refused by the build gate or attestation also gets
  the popup: a 200 with only 10748, nothing else answered or stored.
- **OMP invites** (v5.56, issue #427 phase 2; needs `rr3_mp_server.py`
  v0.24). When a host taps Invite friends, MP makes a private room and the
  host's game sends one 10455 per friend: the friend's member id and an
  `rr3://MultiplayerInvite/<IP>:<port>:<room>:<pass key>:<event>:<n>` link.
  CC keeps it in `--omp-invites` (default `data/rr3-omp-invites.json`,
  mode 0600: it holds the pass key; MP's `--invites` reads its `members`
  to admit only invitees) when the room is in MP's `--omp-private-rooms`
  file (default `data/rr3-omp-private-rooms.json`) with this host and the
  two are PRR friends; otherwise the log says why it was not kept. An
  invite lasts 15 min. The friend gets:
  - a one-time **"X invited you to race" popup** at their next game start
    (answer to the news sync 10748; type 2, popup flag; "Tap VIEW CONTENT
    to join, or open site.example.org > Invites"). Since v6.32 (#918) the
    item's string 2 is the `rr3://` link: on builds with `rrtv-link@v1`
    VIEW CONTENT opens the game's own invite popup; on others the button
    only closes the popup;
  - the invite at **`GET /prr/api/me/invites`** (session cookie):
    `{"invites": [{"room", "from": {"member", "name"}, "event", "created",
    "expires", "link", "intent"}]}`; `link` is the `rr3://` link, `intent`
    an `intent://…;S.deepLinkUrl=…;S.alert=…;end` link that opens the game's
    own invite popup from Chrome (the site's Join button, phase 3; not
    tested in game).
  A match whose players are a host and their invitees (within 2 h of the
  invite) is settled with `"private": true`: unranked, not counted for
  league unlocks; the public results API shows `private`.
- **Race Selector P2P rooms** (v5.60, issue #469 part 3; needs
  `rr3_mp_server.py` v0.26 and phones with `rr3_selector_p2p.py` v2). The
  selector's P2P mode sends StartMatch like OMP. MP writes every locked
  selector room (members, track and laps decoded from the join) to its
  `--selector-rooms` file, which CC reads as `--omp-selector-rooms`
  (default `data/rr3-omp-selector-rooms.json`, read again when it
  changes). A StartMatch whose members are such a room (locked within
  30 min; the exact member set first, else the newest room holding them
  all) gets the **room's track and laps** instead of the rotation's (log:
  `… track 26, laps 5; Race Selector P2P room (MP), unranked; …`). The
  match is settled with `"selector": true`: unranked, not counted for
  league unlocks; the public results API shows `selector`. Without the
  file, or for other players, StartMatch answers the rotation as before
  (and a selector race is stored as a normal OMP race on the rotation's
  track, as it was before v5.60).
- **Trust.** Times are whatever the phone reports; there is no anti-cheat.
  The reply status 3 makes the game show "The server thinks that you were
  cheating. Result rejected." if the server wants to refuse a result.
- **Old queued results.** On first contact a phone uploads every result it
  has kept since EA shut down (155 on Tom's phone), possibly from before
  event resets. `--skip-queued` accepts each player's first upload without
  storing it when it holds more than one result.

## 4. Pointing the game at it

The address is built into `libRealRacing3.so`, so it needs a library patch
of the library players already use (for example b18, or the develified one) and
a new APK build, distributed like any other build:

```sh
python3 tools/rr3_cc_local.py patch current-lib.so out.so --host lb.example.org --port 443
python3 tools/rr3_cc_local.py check out.so
```

Then build and sign the APK as for b21
([cloudcell-test-server.md](cloudcell-test-server.md) step 2; the
`rr3_cleartext.py` lines are only needed for http). Add
`tools/rr3_login_popup.py` to remove the "PLEASE LOG IN" pop-up. Changing
the address later means a new build; for players on the official
Project Resurrection APK, the patch would ship in that APK.

Not tried: the EA debug menu's `Cloudcell|Change sandbox host name` could
set the host without a patch, but only for the Sandbox environment, and the
game used Live on Tom's phone.

## 5. Order of work

1. Server team: host the Python server at a short name with https on 443,
   for example behind Caddy or nginx with a Let's Encrypt certificate,
   forwarding `/CC_Sync.php` and `/ghost/` to
   `python3 rr3_cc_server.py --answer --port 8080 --skip-queued --names names.json --ghost-url https://HOST`.
   Community server: `rr3.example.org` (build b25).

   **Devel's box, in use since 2026-10-26 (b37, confirmed with two
   phones):** `servers.example.org`, plain http, no proxy. Devel gave the
   port range **62000-62100** (TCP and UDP); use them in order, no gaps:

   | Port | Protocol | Use |
   |---|---|---|
   | 62000 | UDP | OMP master server (`rr3_mp_server.py --port 62000`; the lib needs `rr3_omp.py --mp-port 62000`, the game's develified port is 60000) |
   | 62001 | UDP | OMP game server (`--game-port 62001`; the master server tells the phone) |
   | 62002 | TCP | Cloudcell, http (`rr3_cc_server.py --port 62002 --bind 0.0.0.0 --ghost-url http://servers.example.org:62002`; lib `rr3_cc_local.py --host servers.example.org --port 62002`) |
   | 62003 | | was planned for the asset CDN; dropped: packs are on `rr3-assets.example.org` behind Cloudflare (server-box.md) |
   | 62004-62100 | | free |

   - **Game traffic must not use `rr3.example.org`:** that name is
     proxied by Cloudflare (2026-10-26: https on 443 answers "error code:
     502"), and Cloudflare passes neither UDP nor ports like 62002.
     `servers.example.org` resolves straight to the box.
   - Checks that worked (2026-10-26): on the box `ss -tulpn | grep
     ':6200'` shows both servers on `0.0.0.0`; from a phone `curl
     http://servers.example.org:62002/` answers `503` (the server's
     answer to an empty request).
   - Plain http means phone ids travel in clear and the `/time` request
     stays unanswered (https on 443 only); see #143.

   **What else runs on the box** (Tom's look, 2026-10-28, read-only
   commands; devel's set-up, not ours to change):

   | What | Where |
   |---|---|
   | Caddy, config `/etc/caddy/Caddyfile` | ports 80 and 443 |
   | Port 80 | public file browser of `/var/www/uploads/files` (`apk/`, `asset_zips/`, `fixes/`, `saves/`, `server_and_files/`) |
   | Port 443 | only devel's own server's names, with `tls internal` (Caddy's own CA, not trusted by phones); **`servers.example.org` has no block yet** |
   | Devel's own private server (FastAPI) | localhost:9080, through Caddy |
   | Asset server (`serve_assets.py`) | localhost:9081; public as `cdn-assets-01.example.org` through Cloudflare |
   | Pi-hole (`pihole-FTL`) | ports 8080 / 8443, web root `/var/www/html` (its `admin/` pages) |
   | Our servers | `~/rr3`, ports 62000-62002 (above) |

   **Ports 80 and 443 don't reach the box from the internet** (Tom,
   2026-10-28, from his phone: `curl -sv --max-time 10
   http://servers.example.org/` → "Connection timed out", while
   `http://servers.example.org:62002/time` → 200). Caddy listens on 80/443
   inside, but only devel's 62000-62100 range is forwarded; his public web
   traffic (the asset server) comes in through Cloudflare. So Caddy can't
   get its own certificate for `servers.example.org`.

   **Since 2026-11-06 (#359 R10, #360):** the page is
   `https://site.example.org/dashboard/` (a page of devel's Jekyll site),
   the API and login are `https://site.example.org/prr/api/*` and
   `/prr/login`, and every `rr3-upload.example.org/prr/…` address
   redirects to prr3. Current routes: server-box.md,
   [prr3-site.md](prr3-site.md). The history below is how it started.

   **The friends site (#163): on devel's file site** (devel and Tom,
   2026-10-28). Devel: "I'll have it under rr3-upload.example.org, just
   put the website there and let me handle the rest."

   - **Where:** `https://rr3-upload.example.org/prr/` (already public
     through Cloudflare with a trusted certificate, Google Trust Services),
     served from **`/var/www/prr/`** (Tom, 2026-10-28; mapped by devel, see
     the Caddy routes in server-box.md). The file site itself serves `/var/www/uploads/files`, so
     devel adds, in its Caddy block and before the file browser:

         handle_path /prr/* {
                 header Content-Security-Policy "frame-ancestors 'none'"
                 header X-Frame-Options DENY
                 root * /var/www/prr
                 file_server
         }

     The two `header` lines (#359, 2026-11-05) stop other sites from
     putting the page in a frame (clickjacking, and the login cookie would
     be a blocked third-party cookie there); CC v5.44 sends the same on
     its `/prr/` answers. site.example.org links to the site instead
     ([prr3-site.md](prr3-site.md)).

     A folder of its own keeps our files out of the public, world-writable
     file browser. Planned as `sudo mkdir /var/www/prr && sudo chown
     user:user /var/www/prr`, but on the box (checked 2026-11-05) the folder
     and `index.html` are `root:root`: `user` can't change them, devel
     updates the page.
   - **Prefix `/prr/`, not `/rr3/`:** in that folder `rr3` is a link to
     the asset tree (`server_and_files/assets/rr3`), so `/rr3/...` already
     means game assets.
   - **Login URL:** `https://rr3-upload.example.org/prr/login?v=1&m=<member id>&c=<code>`.
   - **API:** `/prr/api/*` and `/prr/login` → `127.0.0.1:62002`
     (`rr3_cc_server.py` v5.16, issue #218). The server expects the
     `/prr/` prefix, so the forward keeps it (`reverse_proxy`, not
     `handle_path`), and must come before the `/prr/*` file block:

         handle /prr/api/* {
                 reverse_proxy 127.0.0.1:62002
         }
         handle /prr/login {
                 reverse_proxy 127.0.0.1:62002
         }

   - **The page:** `tools/prr_site/index.html` (barebones, plain HTML and
     JavaScript, nothing loaded from elsewhere) goes to
     `/var/www/prr/index.html`:

         scp ~/storage/downloads/index.html user@server:/var/www/prr/index.html

   - **Server files:** v5.16 keeps the player secrets in
     `data/rr3-secrets.json` (`--secrets`, mode 0600) and friends and
     requests in `data/rr3-friends.json` (`--friends`); login codes,
     sessions and lockouts are in memory only (a restart logs everyone
     out). Both start empty. **Secret reset** (v5.25, #163): for a
     reinstalled phone, `echo <member id> >> data/rr3-secret-resets.txt`
     (`--secret-resets`) in `~/rr3`; the next request drops that player's
     secret and website sessions, logs `secret reset for member(s) …` and
     empties the file. No restart. **Changed secret (v5.54, #423):** a
     phone that sends a different secret is logged once per run
     (`secret differs from the kept one`); a login code made with that
     newer secret logs `wrong code (phone's secret changed …; reset
     requested)`, redirects to `/prr/?login=failed&reason=secret-changed`
     and files a request in `data/rr3-secret-reset-requests.json`
     (`--secret-reset-requests`, mode 0600). Check with the player, then
     approve with the same `echo <member id> >> data/rr3-secret-resets.txt`:
     the requested secret is kept at once (`(requested secret kept)` in
     the log), so no other phone can get in first. List open requests:
     `python3 -c "import json; [print(m, v['asked'], v['ip']) for m, v in json.load(open('data/rr3-secret-reset-requests.json')).items()]"`. Logins need a lib that sends the secret and
     opens the login URL (not built yet); until then the site only shows
     "open this page from the game".
   - **Race results (CC v5.47, issue #360, spec #359):** public read-only
     GETs that need no cookie, checked before the cookie test:
     `/prr/api/matches?before=&limit=` (newest settled races, 20 a page,
     at most 50), `/prr/api/match/<id>`, `/prr/api/player/<pid>/matches`
     and `/prr/api/players?q=<name>` (at most 10). With the cookie:
     `/prr/api/me/matches` (your races with full times, member id and
     `pid`). **Leagues (v5.48, #264):** `GET /prr/api/me/league` (cookie)
     answers `league`, `pick` (0 = automatic), `served`, `unlocked`,
     `races_finished`, `next_unlock_at`, `unlock_at`; `POST
     /prr/api/me/league {"league": 0|1|2|3}` (cookie and `X-PRR: 1`)
     stores a pick, 409 for a locked league (the dashboard shows 1 / 2 / 3
     as C / B / A League, #927); picks and the league each
     member was last served are in `data/rr3-omp-leagues.json`
     (`--omp-leagues`), which `rr3_mp_server.py --leagues` reads. Public answers carry only names (never member ids), the race
     date (never the time of day), `Cache-Control: max-age=30` and
     `X-Robots-Tag: noindex`; 120 a minute per IP. Files: open matches in
     `data/rr3-omp-matches.json` (`--omp-matches`), settled races appended
     to `data/rr3-omp-results.jsonl` (`--omp-results`), and the admin list
     `data/public-hidden.txt` (`--public-hidden`, `member N` per line,
     re-read without a restart) of players shown as "Player".
     **Live and online numbers:** `/prr/api/live` (v5.68, #522; v5.71
     adds lobby rooms from `data/mp-status.json` (`--mp-status`, written
     by `rr3_mp_server.py` v0.28) and names in public rooms, #542;
     `max-age=15`), `/prr/api/top` (v5.71, #542: Top 10 wins / podiums /
     races finished, public rooms, `max-age=60`) and `/prr/api/status`
     (v5.71, #374: counts only, `max-age=30`; v5.77 adds `registered`,
     the number of member ids given out) and `/prr/api/ratings`
     (v5.79, #263: the OMP rating table once `--ratings` is on, else
     `{"ranked": false, "starts"}`; `max-age=60`); same per-IP limit, noindex,
     never member ids. Fields: `details/multiplayer-details.md` §5c "Live
     status".
     **WTT board on the site (v6.15, #362):** `/prr/api/wtt` (the home
     card: `live` = `event`, `track`, `cars`, `start`/`end` unix s,
     `drivers`, `bands` = 8 × `{name, rank, time_ms}` as the game's reward
     strip, `top` = 10 rows; `previous` = last week with its `winner`;
     either `null`), `/prr/api/wtt/weeks` (every WTT of `--prize-events`
     that has started and has times, newest first) and
     `/prr/api/wtt/<event>?limit=&offset=` (20 rows by default, 100 at
     most, any offset, `next`; 404 for an event not in that list). Row =
     `rank`, `name`, `pid` (only when the player has a player page, else
     `null`), `car`, `car_name`, `time_ms`, `date` (UTC day the time was
     set; `null` for times from before v5.84). The rows are the in-game
     board a stranger sees (held times as their previous best, no testers,
     banned or shadowed players); `public-hidden.txt` members are
     "Player". Track and cars from `--wtt-plan` (default
     `data/wtt-plan.csv`, a copy of `tables/wtt-plan.csv`), the track
     else from `--event-names`. Each event's rows are cached 300 s
     (v6.42, #1008; was 60 s); `max-age=300`, noindex, the same per-IP limit, never member ids.
     The page is
     `https://site.example.org/dashboard/` and the API stays under
     `https://site.example.org/prr/api/` (#359 R10, 2026-11-06); the page
     calls `/prr/api/…` on the same site, so no CORS. Details:
     [details/multiplayer-details.md](details/multiplayer-details.md) §5c.
   - **Never in that folder:** secrets, sessions, friend data, race
     results. They stay in `~/rr3/data`.
   - **Accepted (Tom, 2026-10-28):** the site shares its origin with the
     file site, so any `.html` someone with write access on the box puts
     anywhere in `uploads/files` would run as the friends site and could
     act for a logged-in player. A hostname of its own would avoid that;
     devel offered one ("unless you need a root domain"), not taken for
     now.
   - Behind Cloudflare and Caddy, `rr3_cc_server.py` sees every request
     from 127.0.0.1: per-IP rate limits read the client address from
     `CF-Connecting-IP` / `X-Forwarded-For`, trusted only from the proxy.
   - Later the game's own `/CC_Sync.php` and `/time` could go the same way
     (https, #143), with devel's routing and a lib built for that host on
     port 443.

   **Start and stop the servers on devel's box** (the commands Tom used on
   2026-10-27; in the SSH window, `ssh user@server`).
   **Superseded (2026-11-04):** the box runs CC v5.35, MP v0.20 and policy
   v1.2 with other arguments; the current commands, deployed versions and
   md5s are in server-box.md. What follows is history.
   Running: `rr3_cc_server.py` **v5.18** (since 2026-10-28, md5
   `87013728e991212c80032ca35168c009`; v5.18 answers the OMP schedule
   from a list of `events`, one per week, issue #227: the box's
   `data/rr3-omp-schedule.json` rotates GTE (`OMP_V1010_TOURNAMENT_005`),
   GT3 (`OMP_V1070_TOURNAMENT_005`), GT4 (`OMP_V800_TOURNAMENT_003`) on
   Bathurst, Spa and Nürburgring GP, week 2964 = GTE, the old schedule
   kept as `data/rr3-omp-schedule-before-v5.18.json`; v5.16 the
   same day added the friends site API and login under `/prr/`, issue
   #218; v5.17 counts a second login tap in the same minute as no failed
   try, issue #220; `GET /time` for b43 since v5.14, issue #197) with `--trusted-sig` (devel's digest,
   [apk-signature-label.md](apk-signature-label.md); log only, no
   `--shadow-other`), and `rr3_mp_server.py` v0.16; both later confirmed in
   game through b48/b50 (#259).
   v5.17 is kept as `~/rr3/old/rr3_cc_server-v5.17.py`, v5.16 as
   `~/rr3/old/rr3_cc_server-v5.16.py`, v5.14 as
   `~/rr3/old/rr3_cc_server-v5.14.py` (with `rr3_cc_blob-v5.14.py`).
   Checked on the box after the v5.18 upgrade: start-up line `v5.18 ...
   (and the OMP schedule)`, `/time` gives 200 (no phone sync of the
   events schedule yet).
   Checked on the box after the v5.17 upgrade (md5
   `a8bdef92103ec2ccedfc8373e0c122d4`): `/prr/api/me` gives 401 (not
   logged in), `/time` gives 200. Checked from
   Tom's phone after the upgrade: `curl -si
   http://servers.example.org:62002/time` gives 200 with an
   `X-Request-Start` header. Older server files are kept in `~/rr3/old/`, data
   backups as `~/rr3/backup-<date>.tgz`.
   Both run from `~/rr3`, the folder that holds `rr3_cc_server.py`,
   `rr3_cc_blob.py`, `rr3_mp_server.py`, `onlinemp.dat` and
   `data/`. The OMP server reads the Cloudcell server's `data/` files
   (members, usernames) for player names, so both use the same folder.
   `nohup ... &` keeps a server running after you log out; its output goes
   to `cc.log` or `omp.log`. Before each start the old log is kept under a
   name with the date and time (`cc-20261027-1430.log`), since a new start
   would overwrite it.

   Upgrade the server file (as done for v5.14 on 2026-10-27 and v5.17 and
   v5.18 on 2026-10-28): download `tools/rr3_cc_server.py` from `main` to the
   phone. The repository is private, so `curl` on the phone or the box
   gets only a 14-byte `404: Not Found` page: use the GitHub page's
   "Download raw file" in a logged-in browser, or a copy sent in chat,
   and check its size and md5 before sending it. Then

       scp ~/storage/downloads/rr3_cc_server.py user@server:~/rr3/rr3_cc_server.py.new

   and on the box (compare `md5sum rr3_cc_server.py.new` with the phone's)

       cd ~/rr3
       mkdir -p old && cp rr3_cc_server.py old/rr3_cc_server-vOLD.py
       mv rr3_cc_server.py.new rr3_cc_server.py

   then restart it as below. To check `/time` (v5.14) from the phone:
   `curl -si http://servers.example.org:62002/time` gives 200 and an
   `X-Request-Start` header.

   Cloudcell server (TCP 62002), start or restart:

       cd ~/rr3
       grep -m1 '^VERSION' rr3_cc_server.py
       pkill -f rr3_cc_server.py; sleep 1
       [ -f cc.log ] && mv cc.log cc-$(date +%Y%m%d-%H%M).log
       nohup python3 rr3_cc_server.py --port 62002 --answer --bind 0.0.0.0 --ghost-url http://servers.example.org:62002 --omp data/rr3-omp-schedule.json --omp-data onlinemp.dat --save --trusted-sig 0000000000000000000000000000000000000000000000000000000000000000 > cc.log 2>&1 &
       sleep 1; cat cc.log; pgrep -af rr3_cc_server

   OMP server (master UDP 62000, game server UDP 62001), start or restart:

       cd ~/rr3
       grep -m1 '^VERSION' rr3_mp_server.py
       pkill -f rr3_mp_server.py; sleep 1
       [ -f omp.log ] && mv omp.log omp-$(date +%Y%m%d-%H%M).log
       nohup python3 rr3_mp_server.py --port 62000 --game-port 62001 --game-host 203.0.113.9 --min-players 2 --max-players 6 --fill-time 5 --save > omp.log 2>&1 &
       sleep 1; cat omp.log; pgrep -af rr3_mp_server

   Stop one server:

       pkill -f rr3_cc_server.py     # Cloudcell server
       pkill -f rr3_mp_server.py     # OMP server

   Both at once (stop, keep the old logs, start, show the start-up lines
   and the running processes):

       cd ~/rr3
       grep -m1 '^VERSION' rr3_mp_server.py
       pkill -f rr3_mp_server.py; pkill -f rr3_cc_server.py; sleep 1
       for f in omp.log cc.log; do [ -f $f ] && mv $f ${f%.log}-$(date +%Y%m%d-%H%M).log; done
       nohup python3 rr3_mp_server.py --port 62000 --game-port 62001 --game-host 203.0.113.9 --min-players 2 --max-players 6 --fill-time 5 --save > omp.log 2>&1 &
       nohup python3 rr3_cc_server.py --port 62002 --answer --bind 0.0.0.0 --ghost-url http://servers.example.org:62002 --omp data/rr3-omp-schedule.json --omp-data onlinemp.dat --save --trusted-sig 0000000000000000000000000000000000000000000000000000000000000000 > cc.log 2>&1 &
       sleep 1; cat omp.log cc.log; pgrep -af rr3_

   Check and watch:

       ss -tulpn | grep ':6200'     # 62000, 62001 (udp) and 62002 (tcp), all on 0.0.0.0
       tail -f cc.log               # or omp.log; Ctrl+C stops the watching, not the server

   - Old logs are named by the minute: two restarts in the same minute
     overwrite the first renamed log (use `%H%M%S` to keep both).
   - The first line of each log is the server's start-up line, with its
     version; `pgrep -af rr3_` lists the running servers (nothing listed:
     it stopped, see the log).
   - `--game-host` is the address the phones are sent to for the game
     server: the box's public IP. After a network change on the box
     (2026-10-27 outage), check `curl -s ifconfig.me`: if the public IP
     changed, multiplayer stays broken even when the ports answer; put the
     new IP in `--game-host` and restart the OMP server.
   - `--min-players 2 --max-players 6 --fill-time 5`: a room starts with
     2 phones after up to 5 s of waiting for more, or at once with 6
     (v0.13; races of more than 2 not tested yet). Then the race starts
     `--start-delay` (default 5) s after the roster. Changed from 30 s to
     5 s by Tom on 2026-10-27.
   - Names: players set their own username in game (`rr3_username.py`,
     ENTER RACING CODE); the Cloudcell server keeps them in
     `data/rr3-usernames.json` and the OMP server reads the same file, so
     leaderboard and races show the same name. Neither command uses
     `--names` (dropped 2026-10-27; it would win over usernames on the
     leaderboard only).
   - `--save` keeps every request and datagram (with phone ids) in `logs/`
     and `logs-mp/`; leave it out once the server is public (#143).
2. Build a test library with `--host`/`--port` pointing there; test with
   two phones on the same event.
3. Then member ids (issue #95, confirmed in game with b30 on 2026-10-20),
   leaderboard ghosts (issue #94, upload and Watch Replay confirmed with
   b30 on 2026-10-20; Ghost Challenge worked 2026-10-23/24 and mail shows
   since b37, 2026-10-26) and
   friends/groups.
