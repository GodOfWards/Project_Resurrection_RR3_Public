# Multiplayer and leaderboards: how the game talks to servers

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research and work in progress (issue #86): the leaderboards run on our own
server; for Online Multiplayer the game gets its schedule, skips the social
log-in, connects to our own master server and races on it: two-phone races
confirmed 2026-10-26 (b37), the results screen and matchmaking again from it
confirmed 2026-11-03 (b50, CC v5.19/v5.20; #259). Leagues are built
(#264). Opponents are ghosted (no car contact), as in EA's OMP since its
2018 relaunch; kept for now. Contact switched on by the server per
week, or per car group (CC v6.17 `contact_groups`, #821: NASCAR rooms
always): lib patch `rr3_omp_contact.py`
([omp-contact.md](omp-contact.md), #471); the CC side follows. Open: ratings (#263), Sunday specials (#477), the traffic test with more phones and the in-game
checks in #259. Latest state and next work: #86. The server versions of today are in
server-box.md. Sections below that describe an earlier
state name their date. Static analysis of
`libRealRacing3.so` from the latest `develified.apk` (one APK for every GPU, RR3
14.0.1, develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) plus tests on Tom's
phones.
Full addresses and evidence: [details/multiplayer-details.md](details/multiplayer-details.md).
Earlier network notes: [analysis/network.md](../analysis/network.md).

## Short answer

The game has two separate network paths:

| Path | Used for | Protocol | Server address comes from |
|---|---|---|---|
| **Cloudcell sync** | All leaderboards (Time Trial, LTS / TTC, Race Teams, TSM friends), TSM ghost results, Online Multiplayer match start/finish/results, cloud saves | HTTP POST of a binary blob to `CC_Sync.php` on the "sync domain" | `0037-connect.cloudcell.com` (built as `%04u-%s%s.cloudcell.com`, game id 37) unless the environment changes it |
| **Online Multiplayer race** (real-time, "OMP") | The live race itself: lobby, positions, finish | Firemonkeys' own reliable-UDP protocol (`fmRUDP`) to a "master server", which hands out a "game server" | A table hard-coded in the lib: `0037-mp6`, `0037-mp3`, `be01prr3mp01` (`.cloudcell.com`) and two raw EA IPs `159.153.46.7`, `159.153.46.8`; UDP port 60000 (confirmed); `rr3_omp.py` part `host` points it at our server |

So:

- **Leaderboards can work from the community server with no change to the
  game**, as long as the community server receives the game's Cloudcell
  traffic and answers the leaderboard requests (list of request types in the
  details doc). This is server work: the game already sends everything.
  If the community redirect does not cover `0037-connect.cloudcell.com`, a
  small lib patch can point the sync domain at the community host instead.
- **Real-time Online Multiplayer is much harder.** The server would have to
  speak EA's undocumented UDP race protocol (master server + game server).
  Two of the six hard-coded addresses are raw EA IP addresses, so DNS
  redirection alone can't catch them; a lib patch would have to replace the
  table.

## Leaderboards in the lib

- Time Trial global and friends leaderboards, LTS / TTC global rank, Race
  Team leaderboards, Online Multiplayer results, eSports leaderboard and a
  "TSM Friends Leaderboard" all go through `CC_Helpers::LeaderBoard*Sync`
  requests (one request type per class, see details).
- There is also a **local leaderboard** file, `localleaderboard.bin`
  (encrypted, in the game's doc folder), shown with `Leaderboard_Local.xml`.
  It needs no server.

## What the phone does today (log from 2026-10-13, 23:02-23:04)

A `logcat` from the installed build (Tom's phone) shows:

- Cloudcell starts in environment `Live` (`0037-connect.cloudcell.com`),
  then 0.1 s later, before any server has answered, switches itself to
  `Sandbox`: `CC: Cloudcell Environment changed from [Live] to [Sandbox]`,
  sync domain `connect-sandbox.cloudcell.com`. So the switch is decided on
  the phone (APK/Java side or a saved setting), not by a server. Cause not
  known yet.
- All 40 Cloudcell POSTs fail (`Succeeded=False`): 32 to
  `connect-sandbox.cloudcell.com/CC_Sync.php` and 8 to `/time`. They fail
  within 2-60 ms, too fast for a real round trip, so the host most likely
  doesn't resolve or refuses the connection (inferred).
- Opening the leaderboards queues subsyncs **10484** and **10477** (four
  times), which match `LeaderBoardGroupSync` and `LeaderBoardSync` in the
  details doc. They fail like the rest.
- The only requests that succeed are 3 GETs to `draper-staging.popcap.com`
  (EA's staging server for startup/resume/mailbox pop-ups).

So today **no server answers the game's Cloudcell requests**, including the
leaderboard ones. The community server's features reach the game some other
way (the Java/Nimble side). Leaderboards need a server that answers
`CC_Sync.php`, and the game pointed at it.

**Done on the phone (2026-10-14):** build b21 points the game at a server
running in Termux, which answers the Time Trial leaderboards with your own
real times. See [cloudcell-test-server.md](cloudcell-test-server.md).

The EA debug menu in the lib already has `Cloudcell|Connect Sandbox` and
`Cloudcell|Change sandbox host name` (text input, setting
`Cloudcell sandbox host name`). That is probably the easiest way to point
Cloudcell at a community host for testing; a lib patch could make it
permanent. Not tested.

## Online Multiplayer on our own server: how it fits together

Where it stood on 2026-10-21 (setup used for Tom's tests; build b34; history,
the current box is in server-box.md):

| Piece | Address and port | What it listens for | What it answers |
|---|---|---|---|
| The game (b34) | phone; sends to Tom's PC over Tailscale (`198.51.100.8` here stands in for its Tailscale address: 12 characters, the same length) | - | sends Cloudcell to TCP 8080 (http), OMP to UDP 60000, from its UDP port 60002; skips the social log-in for OMP |
| `tools/rr3_cc_server.py` v5.2 | PC, TCP 8080 | `POST /CC_Sync.php` | leaderboards, results, ghosts, the **OMP schedule** and **StartMatch** (`--omp`) |
| `tools/rr3_mp_server.py` v0.6, master server | PC, UDP 60000 | the game's fmRUDP connect and its "hello" | connect / acks / pings / clock sync; the **game server list** = this PC, UDP 60001 |
| `tools/rr3_mp_server.py` v0.6, game server | PC, UDP 60001 | the game's connect and room join | the room's player count; with enough players the **roster** (names, cars, unique ids), then the **race start** |

Open UDP 60000 and 60001 (and TCP 8080) on the PC. On Race Now: the
schedule is already loaded, the game connects to 60000 and says hello, we
send it to 60001, it connects there and asks to join a lobby; nothing
answers that yet, so it waits on "Matchmaking". Next steps: "What we'd
need next" below; full handoff for the next session: "Resume here" in
[analysis/online-multiplayer.md](../analysis/online-multiplayer.md).

Our live server (ports, start command, update): server-box.md.

### Build allowlist on the MP master and game port (`rr3_mp_server.py` v0.17, v0.18)

The message-25 hello contains the same PRR version label shown in Settings.
With `--build-allowlist FILE`, the master returns the game-server list only
when that exact label is present in the UTF-8 file (one `PRR bNN-channel`
per line). Missing or unknown labels get no game-server list. The policy is
reloaded about once a second and held in memory between reload checks.
Omitting the option leaves current behavior unchanged. Use the same file
with `rr3_cc_server.py --build-allowlist FILE` to apply the same selected
builds to Cloudcell sync.

Since v0.18 (issue #242) the game port is checked too: it answers an Init
only from an IP whose master hello named an allowed build in the last 15
minutes (one shared [build gate](build-policy.md)). Phones behind one router
share that admission, and a phone already in a race is not removed when the
allowlist changes.

**Room and invite links (v0.48, issue #1109):** a room or invite link
sends the phone straight to the game port, with no hello on the master.
Until v0.47 the game port then refused it (`OMP game port denied build
unknown`) unless the phone had tapped Race Now in the last 15 minutes,
and the game said "online matchmaking failed" after CONFIRM (first room
test, 2026-11-28). With `--admit-file`, the game port now takes the build
label CC admitted the phone's address (or its range) with, when the
allowlist allows that label; the log says `had no hello on the master;
build … from CC's admit file`. Untested in game.

### Blocklist (`rr3_mp_server.py` v0.21, issue #332)

The same `data/blocklist.txt` as CC: an `ip` rule gets no answer on the
master or the game port (summed up in the log every 10 s); a `member` rule
drops a phone on the game port when its message 29 names that member id
(not verified, so it only stops a phone sending its own id). See
blocklist.md.

### Client value checks (`rr3_mp_server.py` v0.22, issue #143 item 5)

What one phone sends that the others see is checked where its meaning is
known (analysis/server-safety.md 2.5):

- **Lobby car (msg 4):** a car not in the game's car list counts as no
  car, as -1 does since v0.5. The list is `data/car-index.csv` next to
  the server (a copy of `tables/car-index.csv`), the same file as CC's;
  `--cars FILE`, `--no-cars`. Without the file MP starts with
  `WARNING: car ids not checked`.
- **Roster names:** every name goes through the msg 19 rule (1-24
  printable ASCII), the ones from CC's `--names` and usernames files too;
  a name that fails becomes "Racer " + the last 4 characters of the
  player key, then "Guest".
- **Relay:** a 9 `FINISHED_LEVEL_LOADING` must carry the sender's own
  slot, a 57 `GAME_PLAYER_PENALISED` an on/off byte of 0 or 1; others are
  dropped (`[----] not relayed: msg 9 from ... (slot 0): slot 1, not the
  sender's 0`, once per type and phone). A 35 `GAME_PLAYER_DISCONNECTED`
  naming another player's slot is **only logged** (`[----] relayed: msg
  35 ... names 10.0.0.2:60001, not its own slot`) and still relayed: the
  one test (2026-10-22) saw a phone name its own slot, but whether a phone
  ever reports someone else is not known. The #259 test decides.
  12 (positions), 14 and 54 are passed on as sent: their layout is not
  decoded.

Untested in game. Details:
[details/multiplayer-details.md](details/multiplayer-details.md), "Relay
limits".

### Cars of another league in public rooms (`rr3_mp_server.py` v0.51, `rr3_cc_server.py` v6.88, issue #1271)

Public OMP rooms are split by the league CC last served the player
(v0.23), but until v0.51 MP checked the car against a league only in
invite and custom rooms. So on 2026-11-29 an F1 raced a C League room, a
B car an A room, NASCARs a B room, and a Koenigsegg Jesko finished a
ranked C race ([analysis/omp-wrong-league-cars.md](../analysis/omp-wrong-league-cars.md)).
The phone picks its car from its own idea of the league (its last
schedule, or a card tap CC refused), which can differ from the server's.

- **CC** writes `data/rr3-omp-league-cars.json` (`--omp-league-cars`, at
  start and on the 15 s timer when it changes): each league's car ids,
  from the event's `leagues` and `ios_leagues` groups, plus `ios_cars` in
  every league when the event has no `ios_leagues`. The cars of the window
  of 20 minutes ago count too, so a phone that synced before a new week
  isn't refused. A league without groups is left out.
- **MP** reads it (`--league-cars`) and answers 47 (room unavailable) to a
  public OMP join (36) whose lobby car isn't in the list of the player's
  league. A car that comes after the join and isn't in the list takes the
  phone out of its room (47). Logged: `refused: car 579 is not in league
  1's cars (a league 3 car)`, or `(in no league's cars)`.
- **Refuse only** (Tom, 2026-12-01): MP never moves a phone to its car's
  league, because CC takes a race's league, pay, tracks and contact from
  the players' served league.
- **Not checked:** no car yet, no file, a league without a list, Race
  Selector rooms, a car change after the roster is out. Invite and custom
  rooms keep their own check (v0.39, v0.43).
- **Off:** `--omp-league-cars off` on CC or `--league-cars off` on MP, or
  delete the file.

Untested in game. What the phone shows after the 47 is not checked.
Details: [details/multiplayer-details.md](details/multiplayer-details.md),
section 5d-2.

### Rematch paths and room events (`rr3_mp_server.py` v0.19, issue #280)

After a race, a phone that taps **Race Now** on the results screen re-queues
with the room event of the race slot it just raced (e.g. 5000). A phone that
goes back to the menu first picks up the current slot (5001) when the
300-second rotation has moved on. Up to v0.18 MP kept one room per
`(kind, event)`, so the two waited alone ("Players currently matchmaking:
1"; seen 2026-11-03 on b50). Since v0.19 a join for event e with no room
for e goes to the open room of the same kind for e−1 or e+1, and the log
says `OMP join for event 5001 merged into the open room of event 5000`.
The track and laps come from CC's StartMatch reply by server time, not
from the room event, so a merged room races one track
([`analysis/online-multiplayer.md`](../analysis/online-multiplayer.md),
"Rematch from the results screen"). Not tested in game yet.

### Private rooms for invites (`rr3_mp_server.py` v0.24, issue #427)

OMP › **Invite friends** asks the game server for a private room (message
48, with the number of phones including the host). Up to v0.23 nothing
answered, so the game hung on "Creating invite match…". Since v0.24 the
server makes a room with a random **room id** and **pass key** and sends
them back (49). The host's game joins it (39) and, per invited friend,
sends the invite to CC (subsync 10455; handled in phase 2).

- **Friends join** with 39 (room id + pass key), which their game sends
  after **Confirm** on an `rr3://MultiplayerInvite/<IP>:<port>:<room>:<key>:<event>:<n>`
  link (the game's own invite popup; tested with adb, see
  [`analysis/online-multiplayer.md`](../analysis/online-multiplayer.md)
  "OMP invites"). Getting that link to the friend is phases 2–3 (CC and
  the PRR site's Invites card; a one-time news popup tells them).
- **The race starts when every invited phone has joined and picked a
  car** (v0.27). No timer; a friend who doesn't come means the host
  cancels and invites fewer. The friend's game joins straight from the
  popup, before car select, with "no car" (message 4, car -1); v0.24–v0.26
  started the race then, without cars, and both phones crashed
  (2026-11-08, #427). Since v0.27 a full room waits for each phone's car
  (`mp.log`: "full, waiting for a car from member(s) …") and starts when
  the last one arrives.
- **Refused joins** (wrong key, room closed, started or full, another
  league, or not on CC's invite list) get **47 ROOM_UNAVAILABLE**, which
  the game shows as a failed join. (Message 40's numeric reasons are not
  known, so it is not used.)
- **Closing:** when the host leaves before the room is full, or after
  **15 min** (`--private-ttl 900`), the room closes and the phones in it
  get 47.
- **Files:** `--private-rooms` (default `data/rr3-omp-private-rooms.json`)
  is written with the open rooms (kind, size, league, host, members,
  created) for CC; `--invites` (default `data/rr3-omp-invites.json`) is
  written by CC (phase 2) and read here. Without it the pass key alone
  admits.
- **Invite address (CC v7.03):** CC keeps an invite only when the link's
  `<IP>:<port>` is MP's game server (`--omp-game-addr`, else the
  `host`/`port` MP writes in `--custom-rooms-live` from `--game-host` and
  `--game-port`), and the invitee's link is built from that address.
  Before, a friend's crafted invite could send the invitee's game to any
  address. With neither known, every invite is refused; the start line
  says which address CC uses. MP writes that file only once a custom room
  changes, so a server should set `--omp-game-addr` to MP's
  `--game-host:--game-port`.
- **Reconnect:** after Confirm the invited phone opened the game port,
  aborted 0.3 s later, then sent Data on the same connection (v0.23 ignored
  it). v0.24 restores a connection the phone itself aborted when Data with
  its id comes within 10 s (never one the server dropped, e.g. blocked).
  The "ignored … datagram(s)" line now shows a sample.
- Private races are kept unranked by CC (v5.56). **Tested 2026-11-08**
  (CC v5.60, MP v0.26): invite, notice, Join from the site and the game's
  popup work; the race start crashed (no cars). **v0.27 passed in game
  (2026-11-09, A15 + A32, CC v5.60):** the room waited for the friend's
  car, the race ran, and it was settled with `"private": true`, unranked.
  Not tried yet: a stranger's join in game, the refusals (host cancels,
  other league, 15-min close).
- **The host's status and Cancel room** (MP v0.38 + CC v6.49, #1072).
  MP also writes, for each open room, which members have a car (`ready`)
  and when it closes (`expires`). On the PRR site, **Your invite** shows
  the host each friend as ⏳ invited, 🟡 in the room or ✅ ready, with the
  minutes left and a **Cancel room** button. Cancel writes
  `"cancelled": true` to the invites file; MP closes the room on its next
  tick (47 to the phones in it, log "closed: the host cancelled on the
  site") and the friends' popups and Invites card drop it.
- **Which league: the friend follows the host** (CC v6.52 + MP v0.39 +
  `omp-league@v2`, #961, Tom 2026-11-25, option B).
  - The room is in the host's league, as before: MP reads the host's
    served league from CC.
  - While a friend has a pending invite to a room MP still lists, and
    that league is unlocked for them (not forced elsewhere), CC serves
    them the room's league in their 10536. On the phone, field 32 sets
    the car list (with `omp-league@v2`). In CC's file, `served` lets MP
    admit the join.
  - Nothing is stored: when the invite ends, the friend is back in their
    own league.
  - A friend whose phone hasn't synced its schedule since the invite is
    still refused by MP's league check (47), as before. A friend with
    the league locked is refused too.
  - **Car guard (MP v0.39):** with `--omp-data`, CC lists the room
    league's car ids as the room's `cars` in the invites file. MP takes
    an invitee out of the room with 47 when their lobby car isn't in it,
    logged "car N is not in the room's league L cars". The host isn't
    checked, because older builds pick by the last race's league.
  - Research: `analysis/mp-invites.md` §6. Not tested in game.
- **The popup comes back** (CC v6.49, #1072). A friend who taps CANCEL
  (or only closes the news popup) gets it again at each game start, under
  a new popup id, until they are in the room, the room is gone or
  cancelled, or the 15 min are over. Not tested in game.

### Race Selector P2P rooms (`rr3_mp_server.py` v0.26, issue #469)

The Debug Race Selector's P2P mode joins with message 36 like OMP, with
an event that is not an OMP event ([selector-p2p.md](selector-p2p.md)):
a leftover around -1000 on a develified lib, `-1000 - 4096 × track - 16 ×
laps` with `rr3_selector_p2p.py` v2.

- **Rooms:** every negative event gets a room of exactly that event: no
  ±1 merge (v0.19 is for OMP rematches) and no league split (P2P is free
  play; the room's league is 0). 59 counts that room.
- **File:** when a selector room locks, MP prints it (`OMP selector room
  (event -107576: track 26, laps 5) locked with 2 player(s), members …`)
  and, for a v2 event, writes it to `--selector-rooms` (default
  `data/rr3-omp-selector-rooms.json`): `{"<created>-<n>": {"members",
  "track", "laps", "event", "created"}}`, entries kept 30 min. CC v5.60
  reads it to answer that room's StartMatch with its track and laps.
- A v1 event (`-1000 - 1024 × track`, never in a build) can decode as
  laps 64 for some tracks. Not tested in game.

### Selector rooms detached from OMP (`rr3_mp_server.py` v0.32, `rr3_cc_server.py` v5.98, issue #689)

A player in the selector's P2P mode landed in a League 1 OMP room with
their own car (Tom, 2026-11). The likely cause: `selector-p2p@v2` only
builds its own event when the OMP race slot is below 0. After an OMP race
in the same game session the slot is left over, so the selector sends
`slot × 1000 + laps`, for example 5001. MP and CC can't tell that apart
from OMP: the kind and the messages are the same. Tom's decision (#689):
the server keeps the rooms apart now, and the lib fix (`selector-p2p@v3`)
comes in b57. **Selector races appear nowhere on the site.**

- **MP v0.32:** a public join is OMP only when its event has an OMP
  event's shape: `0 ≤ e < 10000` and `e % 100` is 0 or 1 (`omp_event()`;
  seen: 1001, 5000, 5001, 6000, 6001). Since v0.45 (#1198), 0–3.
  - Every other event is **detached**: a room of exactly that event,
    league 0, no ±1 merge. Such a phone is isolated, not refused.
  - Detached rooms are left out of `--status-file` (no entry, no counts)
    and `--laps-file`.
  - Every detached room that locks goes to `--selector-rooms`. An event
    that doesn't decode as v2 is written with `"track": null, "laps":
    null, "isolated": true`.
  - When an OMP room locks, its members' entries are removed from that
    file, so their next OMP race isn't taken for a selector one.
- **CC v5.98:** a StartMatch or FinishedMatch whose members are a room
  in that file opens and stores **no OMP match**.
  - A v2 room gets its own track and laps; an isolated room gets the
    rotation's.
  - The answers come from memory (`SelectorMatches`, 2 h). Nothing is
    written: not `--omp-matches`, `--omp-results`, ratings, Top 10, the
    Live box, results or player pages.
  - A StartMatch counts as a selector one only within 10 min of the
    room's lock. An OMP StartMatch from the same players clears the
    memory.
  - Results stored earlier with `"selector": true` stay in the file but
    are not loaded, and their ids aren't given out again. An open
    selector match from before settles to nothing.
  - MP status entries that are private with league 0 (selector rooms of
    MP v0.26–v0.31) are skipped.
- **Not covered without v3:** a selector phone that sends exactly an OMP
  event (laps 0 or 1 with a leftover slot) still joins OMP.
- Deploy order: CC first, then MP (CC v5.98 reads MP v0.31's file as
  before). Not tested in game.

### League B and C races were filed as selector rooms (`rr3_mp_server.py` v0.45, `rr3_cc_server.py` v6.72, issue #1198)

From 2026-11-18, about 60% of the OMP race reports were never stored. That
meant no league count, rating, public race list or "currently racing"
entry for those races.

- **Cause.** The last part of the matchmaking event is the phone's league
  in the lib's numbering (`[mp+0x120]`: 1 = A, 2 = B, 3 = C; 0 after a
  selector race).
  - CC v6.33 (#927, deployed 2026-11-18) sends the league in StartMatch
    field 4, and the phone copies it there. `omp-league@v1+` (b59+;
    public with b61 on 2026-11-24) sets it at Race Now too.
  - So a C player's join is, for example, `8003`. MP v0.32 took only
    parts 0 and 1 as OMP. MP detached the room and wrote it to
    `--selector-rooms` as `"isolated"`, and CC answered it as a selector
    room and stored nothing.
  - B and C players were also cut off from the A players and from each
    other.
- **MP v0.45:** `omp_event()` takes parts 0–3. A join goes to the open
  room of its exact event, else to the fullest open room of the same race
  slot (`omp_base()`) and league. This widens the ±1 merge of v0.19
  (#280). MP splits leagues itself.
- **CC v6.72:** `OmpSelectorRooms.room_for()` skips an `isolated` entry
  whose event is an OMP event with part 0–3 (`omp_league_event()`), so
  entries from an older MP don't matter. Real selector rooms are still
  not stored (#689).
- **Cost:** a b55 phone (`selector-p2p@v2`) with a leftover slot and 2 or
  3 laps looks like OMP again. b56+ send negative selector events.
- The lost races are recovered by `tools/rr3_omp_recount.py` (below).
  Not tested in game.
- **Recount (`tools/rr3_omp_recount.py` v1.0):** a one-time, offline
  tool. It reads `cc.log` and its archives (oldest first) and takes each
  StartMatch logged as `detached room (MP, not an OMP event)`.
  - With `--mp-log`, it keeps only the rooms MP's log locked with an OMP
    league event (e.g. 8003), so selector-p2p@v2 leftovers such as x05
    stay out. Race Selector P2P rooms are never taken.
  - It settles each room's FinishedMatch reports through CC's own
    `OmpStore`. The logs have no cars, week, lap times or car figures, so
    the records have car and week null. They are not rated and carry
    `"recount": 1198`.
  - It never writes `--omp-results`. The dry run (default) prints the
    rooms, reports, records and how many members' `races_finished` go up
    (`--members` lists each). `--write OUT` writes the records to a new
    file, which is appended to `--omp-results` with CC stopped. Tom
    approves the dry run first.

### Room size, grid spots and roster bytes (`rr3_mp_server.py` v0.42, v0.56, v0.57, issue #1112)

- A race puts each car on the track spot whose `gridPosition` equals
  its grid place (MP sends slot + 1). A car whose place has no spot starts
  at the origin, in the air. OMP and Race Selector P2P use the track's
  `gamemodes/<layout>.evt`. Spots per track:
  [track-grid.md](track-grid.md) (22 on most tracks; sebring-johnson 14,
  sebring-school 20; 43–44 on the ovals, Daytona and Bathurst).
- **Race Selector P2P rooms (v0.42):** a room whose event decodes to a
  track locks at the smaller of `--max-players` and that track's grid
  seats (`GRID_SEATS`, from `tables/track-grid-spots.csv`). OMP rooms,
  invite rooms and undecoded events keep `--max-players`.
- **Public OMP rooms:** `--max-players 22` fits every track in the
  rotation (Tom, 2026-11-25, option A of #1112; a box start-line change).
- **Roster byte cap (v0.56, Tom 2026-12-07, option B):** the phone reads
  at most 512 bytes of a datagram, so the roster (msg 6 / 8) must stay at
  or under 502 bytes (`ROSTER_MAX`; past it the phones read stale slots:
  "Duplicate players", `analysis/mp-player-limit.md` §8). MP counts each
  room's roster: 11 + per slot 22 + the name (car always counted), + 4 per
  slot when the room could get the class bit. Every room type keeps to it:
  - public OMP and Race Selector rooms: a room the next phone doesn't fit
    locks without it, and that phone gets a new room;
  - two leagues' rooms (v0.46) are not joined over the cap;
  - custom, site and club rooms: "space" means a seat under `size` that
    also fits the cap ([custom-rooms.md](custom-rooms.md));
  - invite rooms: a phone that doesn't fit gets 47, and the room's size
    drops to the phones in it, so it starts;
  - a name that grows after the join (a late msg 19): MP shortens the
    longest names when it builds the roster, logged once per room.

  The lock line says `locked at N: roster X/502 bytes`. Room sizes:

  | Names | Players | With class bit |
  |---|---|---|
  | 5 ("Guest") | 18 | 15 |
  | 8–9 | 15–16 | 14 |
  | 24 (MP's cap) | 10 | 9 |

  With it, `--max-players` goes back to 22 (the grid seats); the byte cap
  decides below that. Untested in game. Details:
  [multiplayer-details.md](details/multiplayer-details.md) §5n.
- **Split messages (v0.57, Tom 2026-12-07, option E):** the phone's own
  network layer (fmRUDP) sends a reliable message over 502 bytes as
  pieces and joins pieces it receives (`analysis/mp-player-limit.md`
  §10). With `--split-size N` MP does the same: a reliable message over N
  bytes goes out as pieces of N bytes (flags first 0x05, middle 0x04, last
  0x06; consecutive sequence numbers; each resent on its own). Then the
  roster has no byte limit, and a room is only as big as `room_max()`
  (22 on every rotation track).
  - `--split-size 0` (default): off, v0.56 byte for byte. `502`: on.
    `64`–`501`: test sizes, to split small messages on purpose. Over 502
    is refused at start.
  - `--split-members ID,ID,...`: split only for these members; the others
    get one piece, as before. For a test on the live box.
  - A room whose phones **all** get split messages has no byte cap; any
    other room keeps the v0.56 cap above.
  - Log: `OMP msg 8 to A: 1111 bytes in 3 pieces (seq n..n+2)`; a piece
    *from* a phone is logged once per connection (MP doesn't join them;
    phones send small messages).

  Untested in game (pending in-game tests in #259). Details:
  [multiplayer-details.md](details/multiplayer-details.md) §5o.
- Untested with more than 2 phones: the box CPU (about n × (n − 1) × 4.5
  relayed messages a second per room) and the results screen with a full
  room.

### Linked members (`rr3_mp_server.py` v0.40, issue #1099)

MP reads CC's link groups (`--member-links`, default
`data/rr3-member-links.json`): a blocklist `member N` rule covers N's
group, the roster name and the league are the group's, an invite to one
member admits each of its phones, and only one phone per group may be in
a room or race at a time (47 to the other). Untested in game. Details:
[member-link.md](member-link.md),
[details/member-link-details.md](details/member-link-details.md#omp-in-mp-rr3_mp_serverpy-v040-1099).

### Custom rooms and scheduled sessions (`rr3_mp_server.py` v0.43, `rr3_cc_server.py` v6.60, issue #1109)

An admin lists races in `data/rr3-custom-rooms.json` on the box (name,
track, laps, league class, size, `open`, and a `start` time or "when
full"). From `open`, MP holds a keyed room per entry, like an invite room
with no host 48 and no owner, and writes `data/rr3-custom-rooms-live.json`.
Players join with the entry's `rr3://MultiplayerInvite/…` link (39), from
the site's Rooms card (`/prr/api/rooms`, no login) or a link an admin
hands out.

- **Join:** room id and pass key; a private entry with `members` admits
  only them. The served league is not checked; the lobby car is (CC
  writes the entry league's car ids to `data/rr3-custom-rooms-cars.json`;
  a wrong car gets 47). A full room seats the next 39 in an overflow room
  (same link).
- **Start:** with `start`, each room with `min_players` phones with a car
  races at that time; a room with fewer closes (47). Without `start`, a
  room races when full with every car picked (as v0.27) and closes 15 min
  (`--private-ttl`) after `open`.
- **CC:** the room's StartMatch gets the entry's track and laps (and its
  `contact` when set); the race is stored tagged `room`, unrated unless
  the entry is `rated`. CC v6.64: the room is an invite-style popup at
  game start between `open` and `start` (entries with a `notice`, and
  players who tapped Join on the site), again at each start until the
  player is in the room; on b62+ (`rrtv-link@v2`) it carries the room's
  `rr3://` link, so VIEW CONTENT → the game's invite popup → CONFIRM
  joins in game. Friend invite popups carry the link on b62+ too. Older
  builds join from the site (Join via Chrome).
- Custom rooms stay out of the Race Now pool, the status counts (a
  separate `custom` count) and the laps file. Their races are recorded
  as private replays since MP v0.64 (#1565; below).
- Untested in game. Summary: [custom-rooms.md](custom-rooms.md); every
  step: [details/custom-rooms-details.md](details/custom-rooms-details.md).

## Online Multiplayer schedule from our server (issue #86, step 2)

**Goal:** get as close as we can to what Online Multiplayer was like before
EA's servers were shut down. Where a value isn't known yet, the server
sends a guess, and the guess is marked as one.


`tools/rr3_cc_server.py --answer --omp FILE` (server v5.0) answers the OMP schedule
(Cloudcell subsync 10536). That is the only reply the OMP card needs before
matchmaking; without it the card says "no event". **Tested 2026-10-21 on two phones (server v5.0): the card works.**

1. Copy `tools/rr3-omp-schedule.example.json` to
   `tools/data/rr3-omp-schedule.json`. It holds the first schedule (below);
   to change it:
   - `track`: a track id. Track file names in
     `files/.depot/Tracks/data/` end in it
     (`bathurst-circuit-noon-24.bin.nct` = 24). List the ones you need:
     `./rish -c 'ls /sdcard/Android/data/com.ea.games.r3_row/files/.depot/Tracks/data' | grep -i -e spa -e nurburg`.
   - `cars`: **one** car-group key from `data/onlinemp.dat` for the whole
     event (server v5.15; the game uses one car list for all three races,
     see below). A decrypted copy
     is in the repo (`game/data/decrypted/onlinemp.dat`);
     `python3 tools/rr3_cc_server.py --omp-groups game/data/decrypted/onlinemp.dat`
     lists every group with its car names.
   - `period` (optional, v5.15): seconds each race stays current before
     the next one; 300 when left out. Untested in game.
2. Start the server as usual with
   `--omp tools/data/rr3-omp-schedule.json --omp-data game/data/decrypted/onlinemp.dat`
   (`--omp-data` checks the car groups at start-up: a key the phone doesn't
   have makes the card say "version error").
3. Open Online Multiplayer. Expected: the card shows the three races.
   Matchmaking still fails, because the game's master server address is not
   patched yet (step 3). If the card asks for a social login instead, that
   check is on the phone (Q8 in issue #86).

First schedule (Tom, 2026-10-21), one week. It was written with one car
group per race; the game showed only the first group (GT3) on every track.
The example file keeps the tracks with the GT3 group for the whole event:

| Race | Track (id) | Car group used (whole event) | Cars |
|---|---|---|---|
| 1 | Bathurst, noon (24) | `OMP_V1070_TOURNAMENT_005` | McLaren 720S GT3, Porsche 911 GT3 R, Bentley Continental GT3, BMW M4 GT3 |
| 2 | Spa, noon (26) | same | same |
| 3 | Nürburgring GP, noon (72) | same | same |

Other groups from the first schedule: `OMP_V1010_TOURNAMENT_005` (GTE:
BMW M8 GTE, Ferrari 488 GTE EVO, Ford GT Le Mans, Aston Martin Vantage
GTE, Porsche 911 RSR), `OMP_V800_TOURNAMENT_003` (GT4: Audi R8 LMS GT4,
Aston Martin Vantage GT4, Porsche 718 Cayman GT4 Clubsport, Chevrolet
Camaro GT4R, Mercedes AMG GT4).

**One car class per event (2026-10-27).** The reply has three car lists,
but they are one per league (A, B, C in `onlinemp.dat`), not one per race,
and 14.0.1 only uses league 1. Tom's swap test on the community server
confirmed it: with GTE as list 1, every track offered GTE. Since v5.15 the
schedule takes one `cars` for the event and sends it in all three lists; a
schedule written for v5.14 (a `cars` per race) still loads and uses race
1's group, which is what the game showed anyway. The three tracks rotate
in order every 300 s (or `period`), the same on every phone.

**Rotating car classes (server v5.18, issue #227 option C).** Instead of
editing the schedule and restarting the server for each new class, start
from `tools/rr3-omp-events.example.json`: a list of `events`, each with
its own `cars` (and, if wanted, its own `races`, `reward`,
`place_rewards`, `period`, `week`, `name`). The keys outside the list are
defaults for every event. Every event window (`seconds`, e.g. 604800 = one
week from Thursday 00:00 UTC; with `"offset": 432000`, v5.75 (#574), from
Tuesday 00:00 UTC) the server answers the next event, and after
the last one it starts over; phones pick it up at their next sync (the
event they hold expires at the window's end). The week id is the window
number unless an event sets `week`, so each event is a new week on the
phone. The log line of each schedule sync names the event, e.g. `(OMP
schedule week 2964, event 2 of 3 (GT3); time ..., race 1 track 26)`.
`seconds` stays one value for the file. Untested in game.

Track ids from the file names on Tom's phone: Bathurst noon 24 / night
198; Spa noon 26 / sunset 166; Nürburgring GP noon 72 / dawn 75 / night 78,
Mullenbach 73 / 76 / 79, Sprint 74 / 77 / 80.

The event length is counted from each reply (so it never runs out while
the server runs).
Every field sent: [details](details/multiplayer-details.md#5-omp-schedule-reply-10536).

**Matchmaking again after a race (server v5.19, issue #233).** At race end
the phone sends FinishedMatch (10532) and waits for the reply in a
"syncing results" state; until v5.18 the server didn't answer, so its
matchmaking screen never matchmade again until OMP was entered from the
main menu. v5.19 answers it with the match's id, track and laps; that
left phones on "server verifying results" (the cars kept driving),
because the phone also needs a result row per player. v5.20 adds them
(position, the status and time each phone sent, a rating of 1000), which
brings up the results screen and lets players matchmake again from
it (confirmed 2026-11-03 on b50, #259; mixed paths split the phones until MP
v0.19, #280). **v5.43 (#262)** read each phone's row as the position that
phone gives the player and the race time; v5.20–v5.42 took one for the
other. *That "position" was wrong too (#521):* it is the player's
**status** (1 finished, 2 left, 3 disconnected, 0 nothing yet). A player
who quits still reports, with status 2.

**Results screen times (v5.67, #521; untested in game).** Up to v5.66 the
results screen showed 00:00:00.001 / .002 / .003 as the times and +1000 as
the rating change: the rows sent the status where the phone reads the time.
Since v5.67 each row is key, place, status, time, rating before, rating
after (lib read in `analysis/online-multiplayer.md` "FinishedMatch reply
rows"): each player's total time, a quitter shown as DNF, and rating
1000 / 1000 (change 0) until ratings exist (#263). The server ranks
finishers by time and marks a player whose own report says status 2 as
`left`. The CC log shows each player's status, time and flag.

**Rating display test (v5.43, `--omp-rating-test`).** Start CC with it and
race two phones: the first player of each result gets rating before 1217 and
after 1234 (change +17), the second 996 / 987 (−9), others 1000 / 1000 + n
(v5.67; v5.43–v5.66 sent change / rating, which the screen reads as
before / after). Note where each number shows on the results screen
(#259 "Rating columns 8/9"). Don't leave it on for players. Every field: [details](details/multiplayer-details.md#5b-finishedmatch-reply-10532-rr3_cc_serverpy-v519--v520-confirmed-in-game-2026-11-03).

**Leagues (`rr3_cc_server.py` v5.48, `rr3_mp_server.py` v0.23, issue #264; League 3 raced with `force` 2026-11-06 (#383 test 2), the other league checks wait in #259).**
Leagues are all on our servers: the phone stays on its one league, and the
server decides what that league means for each player.
- **Three leagues by car class:** League 1 mostly road cars, League 2 GT
  cars, League 3 GTP / Hypercars or F1. **Names (#927, Tom 2026-11-18):**
  players see them as **C League** (1), **B League** (2) and **A League**
  (3), as in the game's own texts ("You start in C League"); the site
  shows these names, while the API, files and logs keep 1 / 2 / 3. Each schedule event names one car
  group per league (`leagues`) and one reward per league
  (`league_rewards`, e.g. 1000 / 1500 / 2000); the three rotate together.
  Tracks and laps are the same for every league unless the event sets
  `league_races` (CC v6.45, Tom 2026-11-23): one entry per league in our
  order (league 1, 2, 3 = the card's C, B, A, like `leagues`), each `null`
  (the event's `races`) or its own 3 races. A phone's schedule (10536)
  shows its league's tracks, and a match takes them from the league its
  players were served (rooms are split by league); players of different
  leagues in one match get the event's `races`. First use: C league NASCAR
  on Daytona road course 95, Indianapolis road course 32 and Laguna Seca
  21 while B and A keep the week's tracks:

  ```json
  "league_races": [[{"name": "Daytona road course (daytona-roadcourse-noon-95)", "track": 95, "laps": 3},
                    {"name": "Indianapolis road course (indianapolis-roadcourse-noon-32)", "track": 32, "laps": 3},
                    {"name": "Laguna Seca (laguna-seca-noon-21)", "track": 21, "laps": 3}], null, null]
  ```

  An event may also set `league_titles` (CC v6.48, #961): one title per
  league in the same order, each `null` or a text of at most 40
  characters without `|`, e.g. `["NASCAR 2023", "GT3", "LMP3 / GT4"]`.
  Only phones with the league card's titles and tracks
  (`omp-leaguecard@v6`, `--omp-card-tracks-build`) get them, at the top
  of each league's row ([omp-league-card.md](omp-league-card.md)).

  Since 2026-11-17 each event has its own tracks and League 1 group
  ("Weekly rotation" below).
  **Note (2026-11-06, PR #391):** `league_rewards` (field 7) is sent but
  does not change what a race pays. The OMP payout comes from
  `onlinemp.dat`'s `event_reward_RD_A/B/C` and `event_rewards_FAME_A/B/C`,
  picked by the phone's own league value (`mp+0x120`), not our server
  league ([analysis](../analysis/online-multiplayer.md), "OMP rewards: where
  they come from").
  **Since CC v6.33 (#927; untested in game)** the StartMatch reply sets that
  value from the player's league, so a race pays its league's rate: C
  League 1000 R$ / 150 fame, B 1500 / 225, A 2000 / 300 (base amounts,
  before laps, track and position). Before v6.33 every race paid the C rate.
  The lib numbers the other way round (its 1 = A), so CC sends 3 / 2 / 1 for
  C / B / A.
  **CC v6.35 (#961 stage 1; untested in game)** also tells the phone its
  league in the schedule (field 32). With `rr3_omp_league.py` v1 in the
  build, Race Now plays that league instead of league 1
  ([omp-league.md](omp-league.md)); other builds ignore it.
- **Unlocks:** League 2 opens after **10** finished online races (a
  settled race that you and at least one other player finished; since
  v5.51 a race ended by everyone else quitting doesn't count), League 3
  after **20**, counting races in any league. An open league stays open:
  no weekly reset, no demotion.
- **Picking:** on the PRR dashboard, **My races › League**: Automatic (your
  highest open league) or any open league. A change applies from the
  game's next schedule sync (it keeps the schedule up to 20 minutes).
- **Rooms:** the game server puts you in a room of the league you were
  sent at your last schedule sync, so your cars and your room match. A
  phone with no member id is in League 1.
- Tested in game (2026-11-06): a phone moved from League 1 to League 3
  in the same week got League 3's cars at its next sync while another
  phone stayed in League 1, and two phones raced in League 3 (#383). Not
  tested: the car the game lends to a player who owns none of the group
  (#327).
- **Quits** (CC v5.51): the game doesn't mark a quit (it reports the
  quitter as last, with the time they quit, and ends the race for the
  last remaining player). The server spots it: last on the phones but
  with a shorter time than someone ahead = **Left** on the results page,
  no time, no unlock.

**RATING PENDING on the OMP card (`rr3_cc_server.py` v5.52, fixed 2026-11-06).**
After races it never got the result of (on Tom's A15: 16 races from the
first tests, 21–25 October, before the server answered race results), a
phone kept showing RATING PENDING instead of its rating and reward: it
keeps such races on a pending list and asks the server about them
(10785), which we never answered. Since v5.52 the server answers, the
phone clears the list, and the card shows CURRENT RATING / REWARD again
(details §5f). The REWARD shown is still 0: where the card reads it is
not known yet (the per-place rewards and field 17 are not it).

**Our own car groups (`tools/rr3_onlinemp.py` v2, issue #383; tested in game 2026-11-06).**
The cars an OMP week allows come from a named group in the phone's
`data/onlinemp.dat` (395 groups from EA). We add our own groups, named
`PRR_…`, listed in `tools/rr3-omp-groups.json`; the first is
`PRR_L3_HYPERCAR` (Porsche 963, BMW M Hybrid V8, Acura ARX-06, Ferrari
499P, Peugeot 9X8), a modern GTP/Hypercar grid for league 3 that no EA
group has. The second is `PRR_NASCAR_NEXTGEN` (2022 and 2023 Ford
Mustang, Toyota Camry and Chevrolet Camaro ZL1 NASCAR): EA's file has no
group with any NASCAR car (2026-11-08). The third is
`PRR_L1_MODERN_MUSCLE` (#705, Tom 2026-11-14): 2010 Ford Shelby GT500,
2017 Chevrolet Camaro SS and 2013 Chevrolet Camaro ZL1, stock PR 27.5,
27.49 and 26.2 (`tables/car-pr.csv`, #719), for league 1 (every week from
2026-11-14; since 2026-11-17 the American and V8 weeks only). No
EA group has modern muscle cars of similar PR together. The first car,
the GT500, is the one lent to a player who owns none of the three. The
rotation (`tools/rr3-omp-leagues.example.json`) gives iPhones
`OMP_V1040_TOURNAMENT_005` instead (2010 Shelby GT500, Lexus IS-F, Golf
GTI XL Sport; 27.5, 28.3, 23.7). The fourth is `PRR_NASCAR_NEXTGEN_2023`
(#822, Tom 2026-11-16): the 2023 Ford Mustang, Toyota Camry and Chevrolet
Camaro ZL1 NASCAR only (556, 557, 558; stock PR 46.7, against 45.3 for the
2022 cars in `PRR_NASCAR_NEXTGEN`, which stays as it is). EA has no
NASCAR group, so an event using it gives iPhones the week's EA group for
that league (`ios_leagues`). No schedule may use it before its asset
list has shipped (below). The fifth is `PRR_MC_GT4_LMP3` (#327
D6, Tom 2026-11-16), the first multiclass group: LMP3 (603 Ligier JS
P320, 598 Duqueine D08 LMP3; stock PR 78.83, 78.46) and GT4 (336 Mercedes
AMG GT4, 333 Porsche 718 Cayman GT4 Clubsport, 334 Aston Martin Vantage
GT4, 337 Audi R8 LMS GT4, 335 Chevrolet Camaro GT4R, and since the
2026-12-07 group file 369 BMW M4 GT4 (#327, Tom 2026-12-06: the fastest
GT4 in the AI bench, #1433); 48.32 to 48.7). The Ligier is first, so a
player who owns none of the eight is lent an LMP3. Its 8 cars are the
most of any group (no limit known, untested). Until 2026-12-06 its GT4s
were EA's five in `OMP_V800_TOURNAMENT_003`, so that iPhones on that EA
group raced the same cars; i15 iPhones get our groups now, and an iPhone
on the EA group would lack the M4 GT4. Classes and results per class are server work still
being designed in #327; no schedule may use the group before its asset
list has shipped (below). The sixth is `PRR_LMP3` (#1212, Tom
2026-11-28): the two LMP3 cars alone (603 Ligier JS P320 first, the loan
car; 598 Duqueine D08 LMP3; stock PR 78.83 and 78.46, spread 0.37). It is
League B's group in a week where League B and League C share rooms
("Two leagues in one race" below). EA's groups are used only when they
meet our balance rule (stock PR spread at most 0.5, #1024; Tom
2026-11-30), as the GT4 `OMP_V800_TOURNAMENT_003` (0.38) and the 2024 F1
`OMP_V1310_TOURNAMENT_006` (0.40) do; otherwise a week uses our own group,
iPhones included. With `--omp-groups-ios-build` (CC v6.81, on `main`
2026-11-30, not on the box yet) a week of our groups needs no EA group for
iPhones (below). The changed file reaches phones through the server's asset
update, like the WTT `events.dat`, with no lib patch or new build.
Tested 2026-11-06 on two phones through the tester set: after the download
and a game restart the OMP card showed the five prototypes, and the two
phones raced a League 3 race in the 9X8 and the 499P. **A phone without
the group crashes** (#383 test 3, 2026-11-08): when a week names one of
our groups, a phone whose loaded `onlinemp.dat` doesn't have it crashes
on the OMP card instead of showing "no event". The game reads the file
only at start, so this also happens in the session that downloads it.
So a new group goes into the asset set first, and a week names it only
once that asset list has shipped. **No uptake check** (Tom 2026-12-07,
#1269, #1212): a new asset list can't be declined; the game holds every
phone on the asset download screen (like the first download) until it
has the files, so a group that has shipped is on every phone that can
reach online. The one gap: a phone already in game when the list ships
may only be held at its next start, not at its next sync (untested,
#259). So the procedure is: **ship the list at least a day before the
first week (or club round) that names the group.** From 2026-11-23 to
2026-12-07 (CC v6.41) a week named a new group only once
`rr3_cc_server.py --asset-uptake-report` printed `READY: yes`; the
report stays, as information only (who has downloaded and loaded the
list): [asset-uptake.md](asset-uptake.md). Since 2026-11-08 every player's asset set
holds the first two groups; no week names them yet (first planned: a
Sunday special, #477). `PRR_L1_MODERN_MUSCLE` goes into the asset set
first; league 1 switches to it a week later (#705).

**Car classes (issue #1270, Tom 2026-11-30; groups 7 to 12).** One
balanced group per real-world class, for the league rotation (#1024),
custom rooms (#1109, #1218) and multiclass races (#327, #1212). Each class
keeps the stock PR spread at most 0.5 (`tables/car-pr.csv`), except LMDh
(1.18, accepted) and GT3 (1.65, accepted on lap times, below). The first
car is the loan car.

| Group | Cars (stock PR) | Spread |
|---|---|---|
| `PRR_GT3_2018_22` (GT3 since 2026-12-06, group 13) | 319 Huracán GT3 65.22, 321 488 GT3 65.20, 376 911 GT3 R 65.30, 377 720S GT3 65.40, 483 M4 GT3 (2022) 66.85 | 1.65 |
| `PRR_GT3_2018_19` (GT3 until 2026-12-06; kept, not a class) | 319 Huracán GT3 65.22, 320 NSX GT3 65.20, 321 488 GT3 65.20, 322 M6 GT3 65.21, 376 911 GT3 R 65.30, 377 720S GT3 65.40, 414 Continental GT3 65.40 | 0.20 |
| `PRR_GT4_2018_19` | 334 Vantage GT4 48.55, 336 AMG GT4 48.32, 333 718 Cayman GT4 Clubsport 48.41, 337 R8 LMS GT4 48.55, 369 M4 GT4 48.67, 335 Camaro GT4R 48.70 | 0.38 |
| `PRR_GTE_2016_18` | 251 911 RSR 2017 78.17, 214 Ford GT Le Mans 2016 77.91, 215 488 GTE 77.96, 265 Vantage GTE 2017 78.17, 299 M8 GTE 78.25 | 0.34 |
| `PRR_LMP3` (group 6) | 603 Ligier JS P320 78.83, 598 Duqueine D08 LMP3 78.46 (the only LMP3 cars in the game) | 0.37 |
| `PRR_LMP2` | 569 Oreca 07 LMP2 78.46 (one car) | 0 |
| `PRR_LMDH` | 567 Acura ARX-06 84.53, 563 BMW M Hybrid V8 84.24, 559 Porsche 963 LMDh 85.42 | 1.18 |
| `PRR_DPI_LMP2_2017_18` (spare, not a class) | 323 Acura ARX-05 78.46, 324 Cadillac DPi-V.R 78.45, 325 Mazda RT24-P 78.45, 569 Oreca 07 78.46 | 0.01 |

**GT3 changed on 2026-12-06** (#1270 decision 5 update, Tom), chosen by
AI lap times (`docs/ai-bench.md`, #1433), not by stock PR: the Bentley
Continental (fastest on all three benched tracks), Acura NSX and BMW M6
(slowest) are out, the 2022 BMW M4 GT3 is in (stock PR 1.45 above the
rest, but level with them on lap times). Lap-time spread of the five:
Daytona Road Course 0.88 %, Laguna Seca 0.81 %, Silverstone GP 0.87 %.
The new group is a new key, `PRR_GT3_2018_22`; `PRR_GT3_2018_19` stays in
the file because phones have had it since 2026-12-01 and saved club
championships may name it. Ships with the 2026-12-07 group file (below). In clubs the 0.5 spread is a
reference only since `rr3_clubs.py` v1.4 (no staff approval;
`docs/clubs.md`), so it is usable once shipped, as LMDh is.
Left out: the Ferrari 499P (90.93) and Peugeot 9X8 (87.32), which are
LMH, not LMDh.
`PRR_LMP2` is our first **one-car group**: `rr3_onlinemp.py` v2 accepts 1
car (v1 wanted 2-20); CC and MP have no minimum. Untested in game: a
one-car group on the OMP card, in car select and in a race (#259). For
multiclass, **LMP2, LMP3 and GTE have the same stock PR (~78)**, so a pair
of them is one race, not two classes. Pairs with a real gap: LMP3 + GT4
(~30), LMDh + GT3 (~19), GT3 + GT4 (~17), LMP2 + GT3 (~13), GTE + GT3
(~12.5); LMDh + LMP2 or GTE is only ~6. Which weeks and leagues use them:
not decided (#1270). Each group's asset list still ships a day before
the first week that names it (above).

**Rotation groups (issue #1024, Tom 2026-11-23; groups 14 to 16).** Our
groups for League C and A weeks of the rotation, each within 0.5 stock PR
(`tables/car-pr.csv`); the first car is the loan car.

| Group | Cars (stock PR) | Spread | Planned |
|---|---|---|---|
| `PRR_CLASSICS_67_92` | 125 911 Carrera RS 2.7 (1972) 3.3, 119 Camaro SS (1967) 3.4, 122 Shelby Cobra GT500 (1967) 3.4, 289 190E 2.5-16 Evolution II 3.5, 468 M3 E30 3.6 | 0.30 | League C, Dec 15 |
| `PRR_CLASSICS_70S` | 126 911 Targa (1974) 0.1, 247 Skyline 2000 GT-R (KPGC10) 0.1, 255 RX-3 0.1, 532 MX-5 (1989) 0.1, 124 Challenger R/T 0.2, 305 240Z (S30) 0.6 | 0.50 | League C, Dec 29 |
| `PRR_F1_2020` | 396–405, the ten 2020 F1 cars (R.S. 20 first), 115.6–116.0 | 0.40 | League A, Jan 5 |

**Group file of 2026-12-07** (`tools/rr3_onlinemp.py apply` on EA's
`onlinemp.dat.nct`, md5 `2ff21644…`, 395 groups): 411 groups, 16 ours.
New since the 2026-12-01 file (`4310af68…`, 12 ours): `PRR_GT3_2018_22`,
`PRR_CLASSICS_67_92`, `PRR_CLASSICS_70S`, `PRR_F1_2020`, and the M4 GT4 in
`PRR_MC_GT4_LMP3`. Phones' `onlinemp.dat.nct`: md5
`4a8ef8db4690b96414a4fd57a6fd7cfd`; CC's decrypted `--omp-data` copy:
`393b50eb6015b7149b91237ce13abcf7` (both 19,079 bytes). Every group of the
older file is in it unchanged except `PRR_MC_GT4_LMP3`, so groups phones
already had stay usable while the new file downloads. A week may name a
new group once this file has shipped, at least a day before (above).

**iPhones before i15 never get our groups** (CC v5.66, 2026-11-09):
those iPhones are not offered the asset update at all (they had never
fetched it anyway, #401), so a week that names a `PRR_` group must also
give iPhones an EA group: `"ios_cars": "<group>"` (all leagues) or
`"ios_leagues": [g1, g2, g3]`, per event or for the whole file. CC refuses
to start with a `PRR_` week that has neither, or with a `PRR_` group as
the iPhone one. An iPhone's schedule (10536) gets that group; the log line
says `ios`. Not tested: whether an iPhone and an Android phone on
different groups can be in the same match. **CC v6.81** (Tom 2026-11-30:
"we are not using EA's groups any more, iPhones get our updates"; on
`main`, not on the box yet): with `--omp-groups-ios-build` set, a `PRR_`
week no longer needs `ios_cars` / `ios_leagues`, and those may name `PRR_`
groups. An iPhone below that build then gets Android's groups too, which
its data doesn't have (a phone without the group crashes on the OMP card,
above): older iPhone builds are being disconnected.

**i15 iPhones get Android's groups** (CC v6.73, `--omp-groups-ios-build
15`; 2026-11-28; **live**: `cc.args` has the flag, server-box.md
entries of 2026-11-29, and the box log shows an i15 phone getting `ios
groups as Android`). i15 has `asset-path` and is served the iOS asset set
([ios-asset-set.md](ios-asset-set.md), `--asset-update-ios-build 15`),
which carries our `data/onlinemp.dat.nct` with the `PRR_` groups. With the
flag, an iPhone whose label is `PRR iNN` with NN >= 15 gets the event's own
groups (`cars` / `leagues`) in 10536, league card included, exactly as an
Android phone; the log says `ios groups as Android`. Older iPhones and
iPhones without a label keep `ios_cars` / `ios_leagues` (log `ios`), so
those keys stay required in a `PRR_` week (until CC v6.81, above). 0 (default) = off, as before.
CC refuses to start with the flag unless iPhones from that build get the
asset update (`--asset-update-ios`, with `--asset-update-ios-build` 0 or
not above it). The 10548 league pick carries only the league, and invite
and custom rooms' car list for MP's lobby check is already `leagues` +
`ios_leagues`, so an i15 iPhone and an Android phone end up on the same
group. **Untested in game:** an i15 iPhone in an OMP week with a `PRR_`
group, and an i15 iPhone and an Android phone in one match. An i15 phone
that hasn't finished the asset download yet has no `PRR_` groups (as a
fresh Android install).

**Weekly rotation: tracks and League 1 cars (#266, #705; Tom, 2026-11-17; on the box since then).**
Each of the six events has its own three tracks (`races`) and its own
League 1 car group, so both change every Tuesday 00:00 UTC with the
event and nobody edits the schedule by hand. No code change: CC already
picks event n % 6 for window n and reads an event's own `races`. The
rotation is `tools/rr3-omp-leagues.example.json` (merged as in
server-box.md "Leagues schedule"); the box's file matches
it. Track id = the number at the end of the track file name
(`sebring-circuit-noon-202.bin.nct` = 202); all races 3 laps.

| Event | Tracks | League 1 group | League 1 cars (stock PR) |
|---|---|---|---|
| Week 1: JDM / GT4 / DPi | Red Bull Ring 111, Yas Marina 139, Melbourne 30 | `OMP_V900_TOURNAMENT_007` | Integra DC2 Type-R 4.9, Skyline GT-R R33 V-Spec 2.3, S2000 GT 5.1 |
| Week 2: 90s legends / GT3 / LMP1 | Bathurst 24, Spa 26, Nürburgring GP 72 | `OMP_V860_TOURNAMENT_007` | 360 Modena 28.5, Diablo SV 32.1, EB110 SS 34.7 |
| Week 3: American / GTE / F1 2024 | Sebring 202, Lime Rock 176, Daytona road course 95 | `PRR_L1_MODERN_MUSCLE` (iPhones `OMP_V1040_TOURNAMENT_005`) | Shelby GT500 27.5, Camaro SS 27.49, Camaro ZL1 26.2 |
| Week 4: V8 sports cars / GT3 / Group C | Silverstone GP 45, Suzuka GP 38, Monza 59 | `PRR_L1_MODERN_MUSCLE` (iPhones as above) | as above |
| Week 5: Japanese coupes / GTE / LMP1 | Hockenheim GP 41, Catalunya GP 55, COTA GP 127 | `OMP_V900_TOURNAMENT_002` | Skyline 2000 GT-R (KPGC10) 0.1, RX-3 0.1, 240Z (S30) 0.6 |
| Week 6: Sports cars / GT1 / Ferrari F1 | Interlagos 199, Indianapolis road course 32, Dubai GP 160 | `OMP_V1000_TOURNAMENT_006` | M2 Competition 28.2, 4C Competizione 29.4, RS 5 Coupe 33.2 |

- **League 1 groups** are EA's, chosen for close stock PR inside the group
  (`tables/car-pr.csv`; list them with `rr3_cc_server.py --omp-groups`).
  EA groups are on every phone, so they need no asset update, no 7-day wait
  and no separate iPhone group (`ios_leagues[0]` = the same group). Pace
  changes from week to week: EA's all-Japanese groups are slow (PR 0–5),
  the others about 27–35.
- **Tracks:** 18 different ones, no ovals (all three leagues race the same
  tracks), no Le Mans (3 laps too long) and no Monaco.
- **To change a week:** edit that event in the example and on the box, check
  with `load_schedule` against CC's `--omp-data` file, restart CC. Change a
  race's `name` with its `track`: the Live box and Recent races take track
  names from these names. On 2026-11-17 Week 4 still had "Bathurst", "Spa"
  and "Nurburgring GP" on tracks 45, 38 and 59 (from a hand edit), and the
  site showed those names. Since CC v6.27, `load_schedule` refuses a
  schedule where one name has two track ids, one id has two names, or a
  `(file-NN)` part names another id.
- **Untested:** the 12 tracks other than 24, 26, 72, 45, 38 and 59 have not
  been raced in OMP (a phone without the track downloaded: not known), and
  the loan car (a group's first car, for a player who owns none of it) has
  been seen only with our groups (#327). First week with both: Week 5, from
  Tue 2026-11-24.
- The track pool of #266 (CC picks 3 of a list each window) is not built and
  stays on hold.

**Ratings, leagues and better rotations (designed 2026-11-02; leagues built in v5.48/v0.23, ratings in CC v5.79; track rotation by event since 2026-11-17, the #266 pool not built).**
The decisions are in issue #258 and the coding specs in #262–#266; the
in-game tests waiting are in #259. What the research found (static, see
`analysis/online-multiplayer.md`):
- The rating in each result row (column 9) is shown on the results screen
  and kept by the phone only until it closes; **the phone never sends it
  back**, so our server alone owns OMP ratings. The local player's row
  must be keyed by their member id (as the server already does).
- The server knows who started a race: every phone's StartMatch lists all
  players by member id.
- Which race the OMP card shows depends only on the phone's clock (no
  per-phone event start); with b48 every phone on network time shows the
  same race.
- The game server learns a player's member id before they join a room,
  so leagues can be split on the server without a lib change.

**Ratings (`rr3_cc_server.py` v5.79, issue #263; quitter rules v6.24, #765; every starter rated v6.69, #1177; untested in game).**
- **One rating per player**, for all leagues. Everyone starts at **1000**.
- **The first week after the release is unranked.** The server works the
  ratings out in the background ("shadow") so the team can check the
  maths, but nobody sees those numbers. On the start date (`--ratings-start`,
  release + 7 days, 00:00 UTC) ratings turn on by themselves and
  **everyone starts again at 1000**. Until then the site says "Ratings
  start soon".
- **Who is rated (CC v6.24, #765; Tom 2026-11-17: "quitters lose rating,
  the winner by forfeit doesn't win rating"):** public races only (invite,
  Race Selector, car-contact and multiclass races are never rated).
  - **Everyone who started is rated (CC v6.69, #1177; Tom 2026-11-27).**
    The finishers are ranked by position and everyone who didn't finish
    (quit, or phone dropped: the server can't tell them apart) is ranked
    last, below every finisher. So finishing **2nd of 4 when two others
    quit gains rating** (before v6.69 it lost as much as the quitters:
    the finishers were only rated against each other). Quitters are not
    rated against each other, so quitting never gains anything.
  - **Quitting always costs**, in any race with at least one finisher,
    and costs more than finishing last (between equal ratings).
  - **Quorum:** the finishers' ratings change only when **at least half
    the starters finish, rounded up** (1 of 2, 2 of 3, 2 of 4, 3 of 5…;
    CC v6.28). Without it only the quitters lose. A **win by forfeit**
    (everyone else quit) gains no rating, except (CC v6.69, Tom
    2026-11-27) when **3 or more drivers started** and the quitter who
    lasted longest completed **at least 2 laps**: then the winner is
    rated as a normal win. Laps come from MP's lap file; when they are
    unknown (a guest, `--mp-laps` off) the forfeit gains nothing. The
    Top 10 still doesn't count a forfeit as a win.
  - Example, 4 equal drivers, 2 finish: **+16, +5, −11, −11**. A 1v1
    quit: winner 0, quitter −16. Races before v6.69 are not re-rated;
    ratings are kept.
  - Not yet: the smaller loss for quitting a 1v1 before the other player's
    first lap, and counting a forfeit win as a race finished (#765 R4/R5,
    need MP to log when a player quit). Until then a quitter always takes
    the full loss.
  - **A no-show is not a starter (CC v6.30, #891).** A player MP drops
    from the grid for never loading (MP v0.37 `--grid-timeout`, or a drop
    after the race loads but before the start) shows as **"Did not
    start"**. They are not rated (no loss: a crash on the loading screen
    isn't a choice), don't count among the starters for the quorum or the
    forfeit check, and never get a race finished. This needs MP's lap
    file. Without it (a guest, `--mp-laps` off) the player counts as a
    quitter, as before. Untested in game.
- **How much:** like iRating: beating someone rated above you gains more
  than beating someone below you; about ±16 for a win or loss between two
  equal players. Never below 100.
- **In game:** the results screen shows your rating (the change shows 0
  there: the race is rated a moment later, when every phone has reported).
  On the site: the change and new rating per race, a **Rating** tab in
  the Top 10, and (CC v6.25) a **Ratings** page with every rated driver
  (`#ratings`, 50 a page) plus "Rating N (#pos of M)" on player pages and
  My races.
- **OMP card (CC v6.26, #263; untested in game):** the card's CURRENT
  RATING used to show **0** after a game restart, and the rating from before
  the last race otherwise. Once ratings are on, the OMP tournament
  leaderboard on the card lists everyone by rating, and the card takes your
  rating from your own row. A player with no rated race yet shows 1000. At
  the start of each race the server also sends every starter's rating, so
  the lobby and the card show it during the race. The REWARD on the card
  stays 0: that is tournament Gold, which we don't pay.
- **OMP card from the schedule (CC v6.33, #927; untested in game):** the
  schedule answer (10536) also carries the card's CURRENT RATING (field 33)
  and **CURRENTLY RACING** (field 34). Both were sent as 0, so every
  schedule sync put the rating back to 0 and the racing count was always 0.
  Now, with ratings on, field 33 is your stored rating (1000 before your
  first rated race), and fields 34-36 are the players racing right now in
  every league (the site's "M racing"; players still in a lobby are not
  counted). The phone asks for the schedule at the menu and then every 20
  minutes, so the count can be up to 20 minutes old. Research:
  [analysis/omp-card-leagues.md](../analysis/omp-card-leagues.md).
- Details: [details](details/multiplayer-details.md#5g-ratings-rr3_cc_serverpy-v579-issue-263).

**Multiclass races (`rr3_cc_server.py` v6.22, issue #327; untested in game).**
Each roster slot already carries its own car, so a mixed grid needs no
lib change, only a week whose car group holds cars of two classes. The
first such group is `PRR_MC_GT4_LMP3` (LMP3 + GT4, PR #860). The week
names the classes:

```json
"classes": [{"name": "LMP3", "cars": [603, 598]},
            {"name": "GT4", "cars": [336, 333, 334, 337, 335]}]
```

- **Checks at start** (with `--omp-data`): every car of a group that has
  class cars must be in a class (the iPhone group too, here
  `OMP_V800_TOURNAMENT_003`, the same five GT4s), and every class car must
  be in one of the week's groups.
- **Results:** the race keeps its overall order (also on the in-game
  results screen). The site adds each player's class and place in it:
  the race page has a Class column, the race list names one winner per
  class, My races and player pages say "2 / 3 GT4 (5 overall)", and the
  replay page shows the class next to the car.
- **Ratings:** a race with cars of 2+ classes is never rated (#327 D2).
  The Top 10 counts wins and podiums within each class.
- **Live position per class** (`rr3_mp_server.py` v0.35): CC writes
  `data/rr3-omp-classes.json` (`--omp-classes`), the classes of the
  current and next week. MP reads it (`--classes`) and, in a multiclass
  OMP room, sends each player's class number to the phones in the lobby
  roster (flag bit 11). Phones with `rr3_omp_classpos.py` (#831) then show
  the position within the class during the race; other phones ignore it
  and show the overall position, as do iPhones.
- Details: [details](details/multiplayer-details.md#5k-multiclass-races-rr3_cc_serverpy-v622-issue-327).

**Two leagues in one race (`rr3_cc_server.py` v6.75, `rr3_mp_server.py` v0.46, issue #1212; untested in game).**
In a week that pairs two leagues, their rooms can share one grid: each
league races its own cars as its own class. Server only: no lib change,
no build.

- **For players:** you pick a car from your own league, as always. If
  your league's room and the paired league's room are both ready (2 or
  more players each) at the same moment, everyone starts in one race, the
  faster class in front. You race your own class: your place, your
  rating and your reward count within it. On the results screen your
  class is listed first; the other class is listed below it, with places
  that carry on counting (an LMP3 winner shows as 4th on a GT4 phone
  after three GT4s). If the other league has no room ready, your race
  starts as usual, with your league only. Nobody waits for the other
  class, before the start or at the finish.
- **The week** names the pair and the classes, and both leagues get the
  same three races:

  ```json
  "leagues": ["OMP_V800_TOURNAMENT_003", "PRR_LMP3", "..."],
  "classes": [{"name": "LMP3", "cars": [603, 598]},
              {"name": "GT4", "cars": [336, 333, 334, 337, 335]}],
  "merge": [[1, 2]]
  ```

  League numbers are ours (1 = C, 2 = B, 3 = A). The first class listed
  starts in front. CC refuses a week whose paired leagues have the same
  group, different races, or cars outside one class each.
- **Joining the rooms (MP):** each league still fills its own room and
  shows its own "players matchmaking" count. When one room locks and the
  other league's room for the same race slot has `--min-players`, and the
  two fit `--max-players` and (v0.56) the roster byte cap, MP locks both
  as one room. This needs
  `--fill-time` above 0 and the finisher release (never with
  `--no-finish-release`).
- **Results and rewards:** CC sends each phone every player's row, its
  own class first. The phone shows and pays the place it is sent, so a
  class winner is shown and paid as 1st. The reward's room-size factor
  still counts the whole room.
- **Late finishers:** each class has its own 5 minutes from its class
  winner's finish before the rest are settled as not finished.
- **Contact** is on in a joined room when every phone in it has the
  contact build (`"merge_contact": false` switches it off). **Ratings:**
  each class is rated as its own race; a race with contact is not rated.
- Details: [details](details/multiplayer-details.md#5m-two-leagues-in-one-race-rr3_cc_serverpy-v675-rr3_mp_serverpy-v046-issue-1212).

### Test result (2026-10-21, Tom, two phones, server v5.0)

- Both phones asked for 10536 during start-up (in the same request as 68,
  10480, 10748, ...) and got the schedule.
- The OMP card shows **"Tournament ends in 7 days"**, a **"New
  tournament!"** pop-up, and the Online Event tab: current track **Circuit
  de Spa-Francorchamps** (id 26), next track **Nürburgring Grand Prix
  Circuit** (id 72) "starts in 4m 1s", cars McLaren 720S GT3, Porsche 911
  GT3 R, Bentley Continental GT3, BMW M4 GT3 (car group 1).
- So the **tracks rotate on a timer** (every few minutes), and the car list
  shown does **not** follow the track: car group 1 is shown with track 2.
  The "car group n goes with race n" assumption is wrong; the three groups
  are probably per league (A, B, C), the player in league A. What sets
  the rotation time is not known.
- **Race Now is blocked by the social login check**: "Please log in to a
  social network account to enter Online Multiplayer" (Later / Login).
  This is the phone-side check (0xcd8578), not our server.
- The Leaderboard tab sends **10477** and got the Time Trial test rows
  ("[PRR] Driver 1..5", Sesto Elemento; the lap time in ms is shown as the
  rating) up to `rr3_cc_server.py` v5.29; since v5.30 it gets no rows. The OMP leaderboard needs its own reply. Its request payload is
  8 u32: `2, 2, 1, 0, a, b, 0, 0`, sent twice with `a, b` = `1, 1` and
  `21, 0` (a Time Trial request is 7 u32: `0, 1, event, a, b, 0, 0`). So
  the first word is probably the leaderboard type (2 = OMP) and the `1`
  probably the schedule week (1 in our schedule); not traced. The server
  v5.0 reads the third word as a Time Trial event id (here 1, no stored
  times), hence the test rows (no rows since v5.30).
- Other subsyncs in the same requests (not answered): 10748, 10781 (empty),
  47, 10545, 10606, 10715, 10739.
- "Currently racing 0" and "Race now to earn gold!" are shown; where they
  come from is not traced.

## Full race results on the PRR site (`rr3_cc_server.py` v5.47, issue #360)

Design: #359. Server and site only (no build, no lib change). Not
deployed and not tested in game yet.

- **For players:** the game's results screen shows what your phone knew
  when you left. The full finishing order of every online race,
  **including players who finished after you left**, is on the PRR site
  (**`https://site.example.org/dashboard/`**, since 2026-11-06; the old
  `/prr/` addresses lead there). Nothing changes in game.
- **Results are public:** the race list, each race, and each player's
  races can be read by anyone, without login, with the players' current
  names (never member ids; only the race date, not the time of day).
  Players without a member show as "Guest". To have your name taken off
  the public pages, ask the team: you then show as "Player" (admin file,
  server-box.md "Hide a player from the public results").
- **Track names** (CC v7.26, #1302): from the schedule's race names, else
  from `tables/track-names.csv` ("Red Bull Ring GP (morning)"), so races
  on tracks outside the schedule (rooms, the Race Selector, old weeks)
  show a name instead of "Track N". Untested on the box.
- **My races** (login from the game) lists your own races with full times
  and links to your public page; Friends works as before.
- **When a race shows:** once it is settled: everyone reported, or 5 min
  after the first report with a finished player (CC v5.82; before: 2 min
  after any first report), at the latest 5 min per lap after the start
  (10 min at least, 60 min at most; CC v5.78).
  A player who never reported is DNF. Results start from the deploy; older
  races were never stored.
- **Unranked:** every race says "Unranked" until ratings are switched on
  (#263, decision 12 in #359). See "Ratings" below.
- **Status codes are a best guess:** every finished report counts as
  finished, so a player who quit by hand before the winner finished may
  show ahead of them until the quit flag is known (#259, #263).

How it works (store, settle rules, record, API): 
[details/multiplayer-details.md](details/multiplayer-details.md) §5c.
Endpoints and files: [community-leaderboard-server.md](community-leaderboard-server.md) §5 (friends site).

## No waiting at race end (`rr3_mp_server.py` v0.30, issue #359)

Server only (no build, no lib change). Untested in game.

- **For players:** when you cross the line, the results screen comes up
  at once instead of "WAITING FOR OPPONENTS" until everyone has
  finished. Players still racing show an **empty time** on your screen
  (not DNF); their real result is on the PRR site once the race settles.
- **Why it waited:** your phone sends its result to CC only once every
  player of the room is marked finished, left or disconnected, and it
  learns that from MP's relayed messages. So no CC reply could end the
  wait.
- **What MP does:** when it relays your "finished" message (14, with a
  real time), it also sends **your phone only** a "finished, no time"
  message for every player still racing. The others' phones get nothing
  extra and keep racing as before.
- **Results stay right:** each player's own report decides their place
  and time at settle (CC); a "no time" row from your phone counts as no
  result, never as a finish. CC's settle rules are unchanged (5 min after
  the first finished report, CC v5.82).
- `--no-finish-release` turns it off (the old wait).

Details (what the phone waits for, the message, the checks):
[details/multiplayer-details.md](details/multiplayer-details.md) §5h;
research: [analysis/online-multiplayer.md](../analysis/online-multiplayer.md)
"Race end: what the finisher waits for".

## A quitter no longer jumps to the front (`rr3_mp_server.py` v0.34, issue #774)

Server only (no build, no lib change). Untested in game.

- **What players saw:** when someone quit, their car showed up next to
  the race leader, so the others saw the quitter in front. Results were
  never affected: the quitter is `left` on the site and gets no finish.
- **Why (Bathurst replay, 2026-11-15):** the quitting phone sends "left"
  (15), 2 ms later a "finished" (14) with the time raced so far, and
  about 1.2 s later a position (12) that puts its car on the leader's
  spot. MP relayed all of it.
- **What MP does now:** once a phone has sent "left", MP still passes on
  that message but nothing more from that phone: no positions, no
  "finished", no laps. They aren't recorded in the replay or the lap
  file either. The others keep seeing the quitter where they stopped.
- A "disconnected" message (35) doesn't count: a phone that really
  dropped sends nothing more anyway.
- `--relay-after-leave` turns it off (as v0.33).
- **Fix in v0.36 (#870):** v0.34 left the other players driving after
  the race should have ended, and they had to quit by hand. The quitter's
  dropped "finished" (14) was what let their phones end the race. Now MP
  itself sends the others a "finished, no time" for the quitter's slot
  right after its "left" (the same message as v0.30's race-end release).
  The quitter still shows as left in results. Untested in game.

Details: [details/multiplayer-details.md](details/multiplayer-details.md) §5j.

## No endless wait on the grid (`rr3_mp_server.py` v0.37, issue #891)

Server only (no build, no lib change). Untested in game.

- **What players saw:** everyone sat on the starting grid for ever when
  one player never finished loading.
- **Why** (research: [../analysis/omp-grid-wait.md](../analysis/omp-grid-wait.md)):
  - Each phone starts its countdown only when every other player has
    finished loading, or is marked finished, left or disconnected.
  - MP sends the start time only once every phone has finished loading.
  - A phone that stayed connected without loading blocked both. One that
    dropped blocked the phones' own check, because nobody told them.
- **What MP does now:** 30 s after the first phone in the room finishes
  loading (`--grid-timeout`, 0 = wait for ever as before), MP:
  - drops every phone that still hasn't, and disconnects it;
  - tells the others that player left, with a "left" (15) and a
    "finished, no time" (14), the same pair v0.36 sends for a quitter;
  - sends the start time, and the race starts for everyone who loaded.
- A phone that drops after the race loads but before the start is
  released the same way at once.
- One log line per dropped phone. A `noshow` line in the lap file lets
  CC count the player as a no-show, not a starter.
- **1v1:** if the other player never loads, the race ends at once for the
  player who did (the game's forfeit end). Nothing is counted.
- **Lap file:** every line now lists the players as the race started.
  Before, a player who dropped was left out, and CC lost everyone's lap
  times for that race.
- What the dropped phone shows (presumably "connection lost" and the
  menu) is untested.

Details: [details/multiplayer-details.md](details/multiplayer-details.md) §5l.

## MP status file (`rr3_mp_server.py` v0.28, issues #374 and #542)

Server only (no build). **Untested.** Every 10 s MP writes
`--status-file` (default `data/mp-status.json`, next to the script),
atomically: the counts `rooms`, `in_rooms` (players in a room) and
`searching` (players in a room still filling, plus joins waiting for their
member id), and `room_list`, one entry per room with a phone in it:

    {"state": "filling", "private": false, "league": 2, "players": 3,
     "max": 10, "seconds": 41, "members": [1001, 900007, 900012]}

- `state`: `filling` (still taking players), `locked` (roster sent, race
  about to start) or `started`. A started room stays listed while its
  phones are connected; CC shows racing rooms from its own StartMatch.
- `private`: an invite room (`max` = its size) or a Race Selector room
  (`max` = `--max-players`, league 0).
- `members`: member ids by the roster's rule: an id already in the room,
  or one `>= 0x80000000`, is left out (that player has no name). The ids
  are not verified (#452).
- No names, IPs, ports, room ids, pass keys or tracks: MP doesn't know a
  public room's track before StartMatch. The file stays on the box; CC
  reads it and never passes member ids on.
- Details: [details/multiplayer-details.md](details/multiplayer-details.md)
  "MP status file".

## Race replays: recording (`rr3_mp_server.py` v0.33, issue #691)

MP records every **public OMP race** so the PRR site can show it as an
animated replay later (the CC endpoints and the page are separate steps of
#691). Race Selector rooms are not recorded (Tom, 2026-11-12: OMP only for
now). Club rounds are recorded since v0.52 (#1269).
Since v0.59 (#1565 part 3, Tom 2026-12-09) **invite (private) rooms** are
recorded too, with `"private": true` in the header: CC leaves them out of
the public list and links them only from the race result (below).
Since v0.64 (#1565, Tom 2026-12-10) **every custom room** is recorded
(player rooms from the Rooms tab, admin rooms, a session's race room),
not only club rounds; v0.52-v0.63 left them out, so their races had
`"replay": null`. A custom room is a private room, so its file has
`"private": true` too and is unlisted like an invite room, kept
`--replay-days` (14). A club round's file is as before: `"round"` and,
since v0.59, `"private": true` as well (unlisted; kept 90 days). A
session's Practice and Qualy runs are never recorded (v0.62). Research and field meanings:
[analysis/omp-replays.md](../analysis/omp-replays.md).

- **When:** from the race start (`LOBBY_START_RACE`, 8) until every phone
  has finished (14), left (15) or disconnected; or after 120 s without new
  data; 30 min at most.
- **Where:** `--replays` (default `data/replays/`), one file per race:
  `YYYY-MM-DD/<race id>.rpl.part` while it runs, gzipped to
  `<race id>.rpl.gz` at the end. A `.part` left by a restart is gzipped at
  the next start-up. The race id is the UTC start time and a counter, for
  example `20261112-130855-3`.
- **What:** one JSON header line, then one record per relayed message:

  | Part | Content |
  |---|---|
  | header | `format` 1, `mp` version, `id`, `event`, `league`, `kind`, `start` (Unix ms), `players` (`slot`, `member` or null, `name`, `car`, as in the roster), `sizes` (body bytes per kind); `round` for a club round (v0.52), `private: true` for an invite room (v0.59) |
  | record | `<BBI` kind, slot, ms since the start; then the message body without its type byte |
  | kinds | 12 position (31 bytes), 54 lap line, 14 finish, 15 left, 35 disconnected, 57 penalty; 61 launch time (slot 255, `01` + u64 Unix ms) |

  Position body (live check, analysis §8): i32 x, i32 y (/256, m), i16
  node, i16 vx, i16 vy (/256, m/s), i16 heading (whole degrees, keeps
  counting over the race), 3 × i16 not used, u8 flags (bit 0 brake, bit 1
  throttle), u64 the phone's clock (Unix ms).
- **No addresses, ports or connection ids** are written. Member ids,
  names and cars are the ones the dashboard already shows; replays are
  meant to be public (Tom, 2026-11-12).
- **Size and retention:** about 37 bytes per position, about 4.8 positions
  a second per driver: roughly 140 KB per race before gzip. Measured
  (#1565, 2026-12-09): ~1,130 public races a day at ~73-83 KB on disk,
  so ~85-95 MB a day (the first estimate, 12-15 MB, was low).
  `--replay-days` (14) deletes the files of older days and
  `--replay-max-mb` the oldest files past the cap, at start-up and
  hourly. The cap is 4096 MB since v0.61 (was 1024, which held public
  races to about 11.5 days). Since v0.60 (#1565, Tom 2026-12-09) a club
  round's file (`"round"` in the header) is kept `--replay-round-days`
  (90) and goes last under the cap: every other file is deleted first,
  then, if club rounds alone are over it, the oldest rounds. `--replays
  off` records nothing.
- A write error is printed and ends that race's file; the race itself is
  not affected.

Tests: `python3 tools/tests/rr3_mp_server_test.py` (`check_replays`).
Not deployed, not tested with phones.

### Serving them (`rr3_cc_server.py` v5.99, step 2)

CC reads MP's folder (`--replays`, default `data/replays`, read only;
`off` = none) and answers two public GETs: no login, the same per-IP limit
as the results.

Since CC v7.05 (#1413), CC reads the folder in its own thread, outside
the server lock:
- It looks for new files every 10 s.
- It keeps each race's summary in `--replays-cache` (default
  `data/replays-index.json`; `off` = none), so after a restart it reads
  only new files.
- Until the first scan after a start is done, races not in that file have
  `"replay": null`.
- Before v7.05, the first match list after a start read all ~10k files
  under the lock (about 2 min, every phone waiting).

| Path | Answer |
|---|---|
| `/prr/api/replays?offset=&limit=` | newest first (20, at most 50): `id`, `date`, `time` (UTC), `match` (the settled race's id, or null), `track`, `track_name`, `laps`, `players` (names). Private (invite) races are left out, and out of the paging (v7.23) |
| `/prr/api/replay/<id>` | `private` (true for an invite room's race, v7.23), `players` (`slot`, `name`, `pid`, `car`, `car_name`, and from the settled race `position`, `status`, `time_ms`), `slots` (per slot, columns `t` ms after the lights by the phone's clock, `x`/`y` dm, `h` degrees, `v` km/h, `n` node, `f` bit 0 brake / bit 1 throttle), `lap_lines`, `finish`, `left` (`t` by MP's clock), `outline` (`[[x, y], …]` dm, the shortest full lap of any car; a stretch where the car rolled back over the line is no lap, v7.22), `units`; `Cache-Control: max-age=300` |
| `/prr/api/trackline/<track_id>` | v7.24 (#1565 part 2): the track's own line from `--track-lines` (`tables/track-lines.csv`, `rr3_track_lines.py`, [track-lines.md](track-lines.md)): `track`, `layout`, `nodes`, `line`, `left`, `right` (`[[x, y], …]` dm, index = node = the replay's `n`), `units`; the track id finds its layout in `--clubs-track-names`; 404 `{"error": "no track line"}` for an id without one; `Cache-Control: max-age=86400` |

- A replay is matched to its settled race by the **member ids** and the
  **launch time** (2 min before to 30 min after the StartMatch, as the lap
  times). Every public race head (`matches`, `match/<id>`, player pages,
  `me/matches`) gets `"replay"`: the id, or null. The dashboard can show a
  "Watch replay" link from it.
- **Private races (v7.23, #1565 part 3):** an invite room's (since MP
  v0.64 also any custom room's, club rounds included) replay is not in
  `/prr/api/replays`; `replay/<id>` answers it and its race head (already
  public, `"private": true`) carries `"replay"` as any race, so the only
  way to it is the race result. The id is a timestamp: unlisted, not
  secret (open question in #1565). Same retention as every replay (MP's
  `--replay-days`, 14). The `--replays-cache` summaries carry `private`;
  the cache file is format 2 since v7.23, so a v7.05-v7.22 cache is read
  again once (in the scan thread). An older CC (v7.22) reads a private race
  file without error but lists it, so CC v7.23 goes on the box before MP
  v0.59.
- Names follow the site's public rules ("Guest", "Player" for hidden
  players); no member ids.
- The folder is listed again at most every 10 s; a file MP's retention
  deleted drops out; a broken file is skipped and logged. The last 8
  decoded replays are kept in memory.

- **Track lines (v7.24, #1565 part 2):** `--track-lines` (default
  `data/track-lines.csv`, a copy of the repo's `tables/track-lines.csv`;
  missing: the repo's table; `off` = none) is read once at start, with
  `--clubs-track-names` for track id → layout. A missing or broken file
  leaves no lines (logged); every id then answers 404 and the page keeps
  the replay's `outline`. The replay JSON is unchanged. The table only
  changes when `rr3_track_lines.py build` is run again, so the answer is
  cached for a day.
- **v7.25 (review of #1573):** each layout is kept only as its answer's
  ready-made JSON bytes, built at load (about 1 MB for the 60 layouts,
  was about 13 MB of Python lists); a request adds only `"track"`. The
  answers are the same as v7.24. The start log names the files read, e.g.
  `track lines: reading …/tables/track-lines.csv (…/data/track-lines.csv
  missing: the repo's table); track ids from …/data/track-names.csv`; a
  `--track-lines` or `--clubs-track-names` given on the command line but
  missing is a `WARNING` naming it (the repo's table is read instead).

Tests: `python3 tools/tests/rr3_cc_replays_test.py` (the race file is
written by MP's own code), `python3 tools/tests/rr3_cc_trackline_test.py`.
Not deployed.

### The page (`tools/prr_site/replay.html`, step 3)

One plain HTML and JavaScript file, nothing loaded from elsewhere, for
devel's site next to the dashboard (assumed at `/replay/`; devel pastes it
into a Jekyll page like `index.html`). Public, no login.

- **Without an id:** the recorded races, newest first (date and time UTC,
  track, laps, players), 20 a page with "More". Private (invite) races are
  not in this list (CC v7.23); the page opens them with `?id=` from the race
  result's **Watch replay** like any other.
- **`?id=<replay id>`:** the race on a map.
  - The track (#1565 part 2): the game's own line from
    `/prr/api/trackline/<track id>` (CC v7.24), the road filled between its
    two edges with a 6 px grey centre line under it (so it shows at the
    whole-track view), the edges as thin lines and the lap line across the
    road at node 0. A track without one (404, or a CC before v7.24) falls
    back to the race's fastest lap (CC's `outline`) as before. Each car is
    a coloured dot with its place and an arrow for its direction, moved in
    a straight line between the 208 ms samples.
  - Play / pause, speed 1×–8×, a timeline to scrub, space and the arrow
    keys (±5 s).
  - **Zoom and follow** (#1565 part 1): mouse wheel or pinch zooms around
    the pointer (pinch centre), drag with mouse or one finger pans, **Fit**
    brings back the whole track. Click or tap a car, or its row in the side
    table, to follow it: the view stays centred on it while playing and
    scrubbing (zoomed to 3× if it was at the whole-track view) and its row
    is highlighted; click it again, pan by hand, Esc or Fit to stop. Keys:
    `+` / `-` zoom, `F` follows the car leading at that moment, `Esc` stops
    following. The road, dots and labels keep their on-screen size; Mirror
    works zoomed. Checked in Chromium (desktop and Pixel 7 emulation) with
    a real Sebring race (9 cars); live on the site since 2026-12-09 (works).
  - Side table: the running order (laps and track node), the gap to the
    leader (when the leader passed the same point), speed, and the
    throttle / brake lights as the phones sent them. A player who left is
    greyed out.
  - Result table: place, car, time and status from the race results; when
    no results record is linked, from the replay's own finish messages.
  - The game's map axes are **mirrored** against x right / y up: on real
    races (2026-11-13) Spa and the Nürburgring GP, both driven clockwise,
    came out anticlockwise, and Bathurst (anticlockwise) clockwise. So the
    page draws the map flipped by default; **Mirror** flips it back (kept
    in that browser).
  - A phone that quits sends a finish (14, with its time so far) and a
    leave (15) in the same moment: the page shows it as **Left**. When
    the race result is linked, its status decides.
- **Dashboard:** race detail (`#match/<id>`) shows **Watch replay** when
  the race has one (`"replay"` from CC v5.99), linking to `/replay/?id=…`.

Checked in Chromium with a made-up 3-car race written by MP's code and
served by CC's own `web_answer`, at desktop and phone widths (no sideways
scroll, no script errors). Not tested with a real race yet.

## Live box on the PRR site (`rr3_cc_server.py` v5.68, issue #522; v5.71, #542)

Server and site only (no build, no lib change). **Untested.**

- **What it shows:** on the site's Results page, a **Live** box:
  "5 online · 3 racing", then one line per race running now:
  "Bathurst, 3 laps · league 2 · 3 players · 2 min". An invite or Race
  Selector room shows only "Private room · 2 players · 1 min". Refreshed
  every 30 s; the box hides itself when the server doesn't answer.
- **Online** = players whose game made **any request to our server in the
  last 5 minutes** that names them: syncs, and since v5.69 also
  attestation, cloud saves, ghost uploads and asset downloads (counted by
  member id; opening the site doesn't count; a refused request doesn't).
  It is kept in memory only: after a server restart it starts from 0.
- **Racing** = players in a room whose race has started (the room's first
  StartMatch). A room stays listed until its result is settled: everyone
  reported, or 5 min after the first report with a finished player (CC
  v5.82; before: 2 min after any first report, a quitter's too), at the
  latest 5 min per lap after the start (10 to 60 min; CC v5.78, before
  that a flat 10 min).
- **Names (v5.71, #542; replaces v5.68's "counts only"):** public rooms
  show their players' names, as on the Results pages. A player in
  `data/public-hidden.txt` (or shadowed) shows as "Player N"; a player
  without a member id as "Guest". **Invite and Race Selector rooms never
  show names.** Still no member ids and no times of day.
- **Lobby rooms (v5.71, #542, needs MP v0.28):** rooms still waiting for
  players show as "In lobby" (league, players / max, minutes waiting,
  names). They come from MP's status file; if it is missing or older than
  60 s, only racing rooms are shown. MP doesn't know a public room's track
  before the race, so lobby cards have none.
- **Top 10 (v5.71, #542):** `/prr/api/top`, Wins / Podiums / Races
  finished, all-time, public rooms of 2+ starters only. **Races
  finished** (CC v5.82, #360) counts every valid finish, a solo finisher
  too (as "races finished" on the player pages and for league unlocks);
  **Wins / Podiums** need 2+ valid finishers. A valid finish = status
  finished and a time between laps × 15 s (or the track's `--lb-floors`
  minimum when higher) and laps × 10 min. v5.82 set the floor at 30 s a
  lap (a 0:51 for 3 laps, the time the game gives the remaining player
  when the other quits, was no finish); v6.90 lowered it to 15 s because
  Richmond laps are about 20–25 s (#1284), so that 0:51 now needs a track
  floor to be caught. In a tie, whoever got there
  first ranks higher. Hidden players show as "Player N" and keep their
  place. Updated when a race settles.
- **Public numbers (v5.71, #374):** `/prr/api/status`: players online in
  the last 5 min and 1 h, players and races today (UTC), MP's rooms,
  players in rooms and players searching. Counts only. v5.77 adds
  `registered`: how many member ids CC has given out (every player that
  ever synced, hidden players included); a number only.
- **Known gap:** an idle phone in the menus may make no request for
  5 minutes (the one known periodic call, the OMP schedule, comes every
  20 min); it then drops from "online". The server logs
  `live: online N, racing M, rooms K` once a minute so this can be checked.
- Details: [details/multiplayer-details.md](details/multiplayer-details.md) §5c.

## Race Now without a social log-in (issue #86, `rr3_omp.py`)

Race Now asks for a social network log-in ("Please log in to a social
network account to enter Online Multiplayer"). The game accepts Facebook,
Google Play Games or Apple Sign In, none of which is expected to work on
develified.apk. `tools/rr3_omp.py` part `nosocial` changes the three OMP
places that show this pop-up so they go on as if logged in; every other
feature that asks for a log-in (friends leaderboards, LTS, Race Teams, ...)
is unchanged.

- **v1** (b32, 2026-10-21) changed only the OMP entry task. **Failed:**
  Race Now still showed the pop-up, which comes from two other places.
- **v2** (default) changes all three. **Confirmed in game (b33,
  2026-10-21).**

Test of b33 with the schedule from the server (Tom, 2026-10-21):

1. Race Now opens **Select Car**: "MULTIPLAYER", "Laps: 3", "Circuit de
   Spa-Francorchamps", "TRACK CHANGES: 4m" (the laps come from the
   schedule; all three races have 3, so which field is not known yet).
2. A car of the group the player doesn't own is **lent**: "You have been
   lent a car. VIP, Upgrades, Tuning, Driver and Principal XP, and
   customizations will remain on the car permanently." (BMW M4 GT3, VIP).
3. **Matchmaking** screen: the player shows as **"Guest"** (no social
   name), READY, "Players currently matchmaking: -".
4. **CONNECTION ERROR** "Unable to connect to game server, please check
   your network settings and try again." Expected: the game still asks
   EA's master servers (step 3 of issue #86).

    python3 tools/rr3_omp.py check LIB
    python3 tools/rr3_omp.py patch IN OUT --parts nosocial

Expected in game: Race Now goes past the log-in pop-up to matchmaking,
which still fails until the master server address is patched (step 3).
Every byte: [details](details/multiplayer-details.md#6-race-now-without-a-social-log-in-rr3_omppy).

## Our master server address and the UDP recorder (issue #86, steps 3-4)

The game looks for EA's OMP master servers on UDP port 60000. Two new
pieces send that traffic to a PC of ours and record it. **Untested in
game.**

- `tools/rr3_omp.py` part **`host`** (`--mp-host HOST`, at most 26
  characters, a name or an IPv4 address): every master server entry in the
  game (normal and China tables, 12 entries) now points to HOST. The port
  stays 60000.

      python3 tools/rr3_omp.py patch IN OUT --parts nosocial,host --mp-host 198.51.100.8

  Since 2026-10-25 (untested in game) two more options:
  - `--mp-host2 HOST2` (at most 22 characters): a second master server.
    HOST is the default; each tap on the debug menu's `OMP|MP Server:`
    button switches between HOST and HOST2.
  - `--mp-port PORT`: the master server UDP port (default 60000). Run
    `rr3_mp_server.py --port PORT`. The game server port is only ours:
    `rr3_mp_server.py --game-port`, nothing in the lib.

        python3 tools/rr3_omp.py patch IN OUT --parts nosocial,host \
            --mp-host rr3.example.org --mp-host2 198.51.100.8 --mp-port 60100
        python rr3_mp_server.py --port 60100 --game-port 60101

- `tools/rr3_mp_server.py`: listens on UDP 60000 (v0.54 and later default
  to 62000 / 62001, `rr3_repoint.py`'s ports: pass `--port 60000
  --game-port 60001` as below for a lib made with `rr3_omp.py` alone) and logs every datagram,
  decoded by packet type (printed, and with `--save` saved in
  `tools/logs-mp/`; v0.4 and older saved by default).
  - v0.1 (b34 test) recorded only.
  - **v0.2** also answers the game's network layer (fmRUDP): the connect
    request (Init -> InitAck echoing its id), acks for reliable data
    packets, and pings. It does not answer the matchmaking messages inside
    the data packets yet; it logs them in full. `--record-only` behaves as
    v0.1. **Tested with b34 (Tom, 2026-10-21): the connection works.**

Test of v0.2 with b34 (2026-10-21), one Race Now:

1. Init (version 2, a new random id) -> our InitAck: **accepted**, the
   game connected.
2. **Data seq 0, 53-byte payload: the game's first matchmaking message.**
   It starts `19 1f 00 00 00 00 00 00 00 2d 1d 00 00 1b` and then the text
   "Real Racing 3 14.0...". Guesses: `2d 1d 00 00` = 7469, the build
   number the game also sends to Cloudcell; `1b` = 27, the length of the
   version text. Not decoded yet.
3. Data seq 1 to 29: **empty** reliable packets, about one per second
   (keep-alive while it waits for an answer, inferred). Each got our
   DataAck; nothing was resent.
4. The phone stayed on "Matchmaking ... Players currently matchmaking: -"
   until Tom pressed Cancel, which sent **Abort reason 1** (the reason the
   lib's own disconnect uses, 0x1467c3c).

So the transport works; the matchmaking message needs an answer next.

- **v0.3** (untested) answers that message (the game's "hello") with the
  **game server list**: one server, this PC, UDP port **60001**. The game
  should then leave the master server and connect to port 60001, where
  v0.3 runs a second listener that keeps the connection up and logs what
  the game sends (the lobby join, not decoded yet). Allow UDP **60000 and
  60001** in the PC's firewall. `--game-host` sets the address sent
  (default: the address of this PC the phone's packets arrived on),
  `--game-port` the port.

      python rr3_mp_server.py --port 60000 --game-port 60001   # on the PC, next to rr3_cc_server.py

  **Tested with b34 (Tom, 2026-10-21): the master server part works.** The
  game took the server list, closed the master connection and connected to
  port 60001. There it sent its player name ("Guest"), member id, car,
  points, then **"join public room"** (message 36), and from then on asked
  for the room's **player count** (message 59) every 2 seconds, with a
  keep-alive in between. Nothing answered, so the phone stayed on
  matchmaking until Tom pressed Cancel after about 17 seconds. What each
  message means and what the game server has to send back: research in
  [analysis/online-multiplayer.md](../analysis/online-multiplayer.md)
  ("Q2 (part): game server messages"). In short: the room is built by a
  "lobby settings" message from the server, and the server relays the
  other players' messages.

- **v0.4** (untested in game) answers the game server side for the first
  time:
  - the clock sync, and the room's player count (the "Players currently
    matchmaking" number, inferred);
  - when a room has enough players (`--min-players`, default 2 as in the
    game's own data), every phone in it gets the **roster** ("lobby
    settings": each player's name and car), and `--start-delay` seconds
    later (default 5) the **race start**;
  - names: each player's leaderboard username, read from
    `rr3_cc_server.py`'s files in `data\` (see "Player names in races"
    below), else "Guest".
- **v0.5** (2026-10-21, issue #143) changes nothing the game sees when it
  sends what it should. It checks what phones send before passing it on: a
  negative car id counts as no car (car -1 stopped v0.4), a name from
  message 19 is kept only if it is 1-24 printable ASCII characters (else
  "Guest"), and a datagram that makes the server fail is logged and
  dropped instead of stopping it. Datagrams are saved only with `--save`.

  Test with one phone (no new build, b34):

      python rr3_mp_server.py --port 60000 --game-port 60001 --min-players 1 --save

  What to look for: after the join, `msg 6 LOBBY_SETTINGS: ... you are slot
  0, 1 players [...]` goes out, then `msg 8 LOBBY_START_RACE`. Does the
  phone leave matchmaking, show a lobby, or start loading a race? The race
  start will probably also make the game ask our Cloudcell server for
  StartMatch (10626), which is not answered yet, so an error after that
  point is expected.

  **Tested (Tom, 2026-10-21, v0.5 and `rr3_cc_server.py` v5.1, b34, one
  phone, `--min-players 1 --save`):**
  1. Master server and connect as in the v0.3 test.
  2. Right after "join public room", our roster went out with the name
     **GodOfWards**: the leaderboard username, found from member id 1000.
     The phone acked it and synced its clock (8 rounds, all answered).
  3. It kept asking for the player count; our answer (1) was acked.
  4. 5 s later our race start went out and was acked. The phone synced
     its clock again and, 0.15 s after the race start, **sent StartMatch
     (10626) to our Cloudcell server**, which does not answer it yet.
  5. 0.02 s later the phone closed the game server connection (Abort
     reason 1, the code a normal close or a Cancel uses).

  On the phone, the matchmaking screen listed **"GodOfWards  READY"**
  (our roster), "Players currently matchmaking: 1" (our count) and the
  track, Circuit de Spa-Francorchamps. After the race start it showed:
  **"ERROR. Online matchmaking failed. Please check your connection and
  try again."** (CONTINUE).

  So the roster and the race start work as decoded, and the screen shows
  both. The error most likely comes from the unanswered StartMatch
  (inferred from the timing; not traced), so the next thing to build is
  the StartMatch reply.

  Allow UDP port 60000 in the PC's firewall. The saved packets may carry
  phone or account ids: keep them private and out of the repo.

**Tested with b34 (Tom, 2026-10-21): it works.** On Race Now the recorder
printed one datagram from the phone, sent from its UDP port 60002:

    00 02 00 00 00 a7 3f 70 93        (9 bytes)

Only one arrived; the game did not resend it. The phone then showed a
**different error** from b33: a dark OMP pop-up "Unable to connect to game
server. Please try again later." (CONFIRM), instead of b33's white
"CONNECTION ERROR ... please check your network settings" (where the
packets went to EA's dead hosts). So the game now reaches a host and gives
up waiting for its reply. Meaning not decoded yet
(guess: `00 02` a packet type such as "connect", then a sequence or flags,
then 4 bytes of a random connection id or time). Every byte:
[details](details/multiplayer-details.md#7-our-master-server-address-rr3_omppy-part-host).

## Stock cars in OMP, WTT and TTC (issue #227, #325, `rr3_omp.py` part `stock`)

v1 (OMP only) is confirmed in game (Tom, 2026-11-04). **v2** (the default
since issue #325, untested in game) also makes **Weekly Time Trials and
other Time Trial Competitions (TTC)** stock: any race whose event belongs
to a competition series (sub type 2 limited-time series). Normal Time
Trials, career, menus and the garage keep the real upgrades.
`--stock-version 1` writes v1. `rr3_build.py patches` shows `stock@v2`.

Without it, every car a player owns races OMP with its
upgrades and tuning (only one car of the group is ever lent, and a lent car
becomes a garage car for good). With part `stock`, an OMP race is stock for
everyone: **no upgrades and default tuning**, owned cars included. Only the
race changes: the garage, the save and every other mode keep the real
upgrades and tuning, since nothing is written to the car.

How: the game builds a "performance record" of the car for the race, with
its own copy of the upgrades. The part lets that copy happen, then, while
an OMP match is in progress (from StartMatch sent to results), sets the
copy's upgrade levels to 0 and takes the game's own "no tuning" path.

    python3 tools/rr3_omp.py patch IN OUT --parts stock
    python3 tools/rr3_omp.py patch IN OUT --parts nosocial,host,stock --mp-host HOST

`stock` is not in the default parts (`nosocial,host`): it is only written
when named. `rr3_build.py patches` shows `omp=...+stock@v2` (`+stock` for v1).

v2 in WTT/TTC: the record is reset while a game mode is running and the
event being raced is a competition; the race-end code clears the game mode,
so the garage afterwards shows the real PR. What to check in game (v2): a
WTT with an upgraded car drives stock and its result uploads; a normal Time
Trial and a career race with the same car keep the upgrades; OMP still
stock. Not known: whether the race's record is built after the game mode is
set (if not, WTT would stay upgraded).

Known gap: OMP car select (before matchmaking) still shows the upgraded
PR; the race itself is stock.

What to check in game: an upgraded, tuned car drives like stock in OMP;
the same car still has its upgrades and tuning in career afterwards; after
quitting an OMP race halfway, a career race has the upgrades again. If the
OMP race is still upgraded, the race record is built before the match
starts and the gate has to start earlier.
Every byte: [details](details/multiplayer-details.md#8-stock-cars-in-omp-rr3_omppy-part-stock).

## OMP at any player level (`rr3_omp.py` part `nolevel`)

Untested in game. Players below the game's OMP unlock level (Player Level
6, from the game's economy data) don't get the OMP card: they get a locked
page, "Reach Player Level [n] to unlock Online Multiplayer". EA could
lower it remotely (`omp_unlock_level_override`), but that is a Firebase
Remote Config key, which no server of ours answers, so the fix is in the
lib: part `nolevel` makes the card's level check always pass.

    python3 tools/rr3_omp.py patch IN OUT --parts nolevel

Like `stock`, it is only written when named. Only the card changes; the
"You have unlocked Online Multiplayer!" pop-up still follows the real
level. Every byte: [details](details/multiplayer-details.md#9-omp-at-any-player-level-rr3_omppy-part-nolevel).

## What we'd need next

Leaderboards: done, see [cloudcell-test-server.md](cloudcell-test-server.md)
and [community-leaderboard-server.md](community-leaderboard-server.md).

Online Multiplayer (issue #86), in order:

1. ~~Test `rr3_mp_server.py` v0.3~~ **done 2026-10-21**: the game moves
   to port 60001 and joins a public room.
2. ~~**The lobby**~~ **one phone done 2026-10-21** (v0.4/v0.5): roster
   and race start accepted, the game moves on to StartMatch. The
   StartMatch (10626) reply is decoded: our Cloudcell server has to answer
   it with a match id, the track, the laps and the week, and the game only
   goes on with **at least one other player in the room**, so the next
   test needs two phones (or a made-up opponent from our server).
   **`rr3_cc_server.py` v5.2 answers StartMatch** (untested): the
   schedule's current race (track and laps, rotated as the game does every
   5 minutes) and the week. Next test: **two phones** (Tom's A15 and A32),
   both with b34, both on Tailscale:

       python rr3_cc_server.py --port 8080 --answer --bind 0.0.0.0 --skip-queued --omp data\rr3-omp-schedule.json --omp-data onlinemp.dat --save
       python rr3_mp_server.py --port 60000 --game-port 60001 --save

   (`rr3_mp_server.py` with its default `--min-players 2`.) Press Race Now
   on both phones within a few seconds, in the same event. What to look
   for: both get the roster with both names, then the race start; on the
   Cloudcell side `10626 ... (OMP StartMatch: match ..., 2 players, track
   ..., laps ...)` twice with the same match id. Does the race load? The
   game server does not relay race messages yet, so the race itself
   is expected to stop there; the log shows which messages the phones
   send next.

   **Tested (Tom, 2026-10-21, A15 + A32, v5.2 and v0.5):** with
   `--min-players 1` by mistake each phone got a room of its own and
   failed the "another player" check. With the default, both phones
   listed **"GodOfWards"** and **"GodOfWards2"**, "Players currently
   matchmaking: 2" and the current track (Nürburgring Grand Prix
   Circuit), then: **"Online matchmaking failed. Duplicate players have
   been found in this match."** Cause: the OMP phone reads the roster
   with a second reader that wants a unique id per player, which v0.5 did
   not send, so both players had the same one.
   **`rr3_mp_server.py` v0.6** sends each player's member id as that id.

   **Tested (Tom, 2026-10-21, A15 + A32, v5.2 and v0.6): both phones
   loaded the race.** The pop-up listed "GodOfWards READY" and
   "GodOfWards2 READY", "Players currently matchmaking: 2", Nürburgring
   Grand Prix Circuit; both StartMatch requests got the same match
   (1443993970, 2 players, track 26, laps 3); both phones loaded **Spa**
   (track 26, our answer) and showed the start grid with "lap 1/3",
   "00.000" and a nonsense speed (909128762 kph): the race never started.
   The phones told the game server "finished loading" (msg 9) and
   "finished intro" (msg 10) and then sent their car position (msg 12)
   about 4 times a second; our server answers none of these yet and
   passes nothing between the phones, so each waited for the start. The
   A15 left after about 40 s (msgs 15 and 14, then FinishedMatch 10532 to
   the Cloudcell server). Two things to fix: the race start (what the
   server must send after "finished intro", and passing positions on), and
   the track: the pop-up showed Nürburgring but our rotation picked Spa.

   **`rr3_mp_server.py` v0.7** (untested) passes each phone's lobby and
   race messages on to the other phone (wrapped in the game's "forwarded
   from player" message, with the sender's slot address). Each phone starts
   its countdown only when it has the other's "finished intro", and it
   shows the other car from the forwarded positions. `rr3_cc_server.py`
   **v5.3** answers as v5.2 and only logs more, for the track question
   below. Same commands as before (`rr3_mp_server.py --save`, default
   `--min-players 2`).

   What to look for: does the countdown start on both phones, does each
   phone see the other car move, does the race finish, and what comes
   after the finish line (results screen, errors)? Send both logs and
   photos.

   **The track: data to collect in the same tests.** The pop-up shows a
   track before the race; the server picks one for StartMatch; they can
   differ (2026-10-21: pop-up Nürburgring, race Spa). To find out why,
   compare them a few times:

   1. Note the PC's clock when you open the OMP card and when you press
      Race Now. The game changes race every 5 minutes, at :00, :05, :10
      ... past the hour. Do **three or more matches**, one starting about
      1 minute after such a mark, one about 2-3 minutes after, one about
      4 minutes after (not right on a mark).
   2. For each match, **photograph or screenshot the matchmaking pop-up**
      (the track name under "CANCEL") on both phones.
   3. For each match, copy the **`rr3_cc_server.py` lines** that end in
      `(OMP schedule week 1; time ..., second ... of 300, race ... track
      ...)` (sent when the OMP card opens) and `(OMP StartMatch: match
      ..., track ..., laps ...; time ..., second ... of 300, race ...
      track ...)` (sent at the race start).
   4. Write down which track the race actually loaded.

   Send it as a small table, one line per match: PC time you pressed Race
   Now, pop-up track (A15 / A32), loaded track, and the two log lines. The
   track ids: 24 Bathurst, 26 Spa, 72 Nürburgring GP (our schedule).

   **Tested (Tom, 2026-10-21, v0.7 and v5.3, two matches):** the relay
   works (each phone got the other's "finished loading" and "finished
   intro"), and both phones now showed the **start lights** with a normal
   speed, but the lights never lit. The game waits for a start time from
   the server (`SET_COUNTDOWN`), which v0.7 does not send. Track data:
   at 20:48:38 the A15's card showed Spa with Nürburgring next in 4 min
   1 s, the A32's (one second later) Nürburgring with Bathurst next in
   12 s; the race loaded Spa (our StartMatch pick). Each phone runs its own
   rotation phase, apparently counted from its own last schedule sync.
   (Corrected 2026-11-02: the phase follows each phone's *time*, which
   was then a frozen saved server time; b48 aligns it. See
   [analysis](../analysis/online-multiplayer.md#event-start-and-per-phone-phase-research-2026-11-02-issues-257-258-c2).)

   **`rr3_mp_server.py` v0.8 and `rr3_cc_server.py` v5.4** (untested):
   v0.8 sends the start time once both phones have finished their intro
   (the lights should run and the race start 5 s later, `--countdown`
   in ms to change it); v5.4 gives every phone the same event window, so
   all OMP cards and the server should show the same race. Same commands
   as before. What to look for: do the lights light and the race start on
   both phones at the same moment, does each see the other car move, how
   does the race end? And for the track: photograph the **OMP card** (the
   screen with CURRENT TRACK and NEXT TRACK STARTS IN) on **both phones
   at the same moment**, then the matchmaking pop-up, and note the loaded
   track; the `rr3_cc_server.py` lines with `second ... of 300` as
   before. If the cards now agree with each other and with the server's
   `race ... track ...`, the shared window was the fix.

   **Tested (Tom, 2026-10-21, v0.8 and v5.4, three matches):** **the
   start lights lit and the race timer started on both phones at the same
   moment**, but nobody could move: both cars were put at the same point
   off the track (the camera hangs over the landscape, the other player's
   marker shows "+0m", the positions sent never change). The server has
   to give every player a grid position in the roster, which it does not
   yet. The OMP cards showed exactly the same times as in the previous
   test (A15 "Spa, next in 4 min 1 s", A32 "Nürburgring, next in 12 s"):
   the card's clock does not move on these phones, so it cannot match the
   server; the race always loads our StartMatch track.

   **Tested (Tom, 2026-10-22, `rr3_mp_server.py` v0.9):** the A32
   **started on the grid, on pole, and could drive normally** at Spa;
   the A15 was still in the air. v0.9 numbered grid places from 0, the
   game from 1 (1 = pole, 0 = no place), so the first phone got none.

   **`rr3_mp_server.py` v0.10:** grid place = join order counted from 1
   (first phone on pole). **Tested (Tom, 2026-10-22, two matches): both
   cars start on the grid and drive, each phone sees the other car move
   smoothly, and the race positions follow who is ahead.** A car left
   standing still for 10 s gets a 5 s countdown and is disqualified; the
   debug menu's **OMP > Disable Idle Disq** turns that off until the game
   restarts. Longer limits would need a lib patch (not decided).

   **`rr3_mp_server.py` v0.11** (2026-10-22, issue #143): safety for a
   shared server. The relay passes on only the race
   messages the phones sent in our tests, at their size and at most 30
   per second per phone; packets with another phone's connection id are
   ignored; a second phone with the same member id races as a guest
   instead of blocking the match; a phone silent for 30 s is dropped, so
   it no longer holds up the race start. Test it like v0.10. If a
   `not relayed` line shows up in the server window during a normal race,
   or the phones get no answers at all (then try `--no-id-check`), tell
   us: [details](details/multiplayer-details.md), "Relay limits".
   **Tested (Tom, 2026-10-22, two phones):** the race ran as with v0.10.
   **v0.12** (untested) also passes on penalties (message 57), which
   v0.11 left out.
   **v0.13** (2026-10-25, untested in game) can wait for more players:
   `--fill-time T` keeps a room open up to T seconds once it has
   `--min-players`, `--max-players M` locks it at once at M phones. The
   defaults (no wait, max = min) work as v0.12. Example, rooms of 2 to 6
   waiting up to 30 s:

       python3 rr3_mp_server.py --port 62000 --game-port 62001 --game-host 203.0.113.9 --min-players 2 --max-players 6 --fill-time 30

   (`203.0.113.9` stands for the box's public address; the real one is in
   server-box.md.)

   **On devel's box (b37, 2026-10-26): confirmed** with two phones,
   `servers.example.org`, UDP 62000/62001, v0.13: a full race as on
   Tom's PC. Ports and checks:
   [community-leaderboard-server.md](community-leaderboard-server.md) §5.
   Rooms of more than 2 (`--max-players`, `--fill-time`) not tested yet.

   **v0.14** (2026-10-27, issue #143, untested in game): a phone that
   connects again from the same address (a new Init) is handled cleanly.
   Its old connection is dropped first, it never counts twice in a room,
   and a locked room it left no longer waits for it. Before, one phone
   could fill a room of 2 on its own, and a room could wait for a phone
   that had already gone. In-game check: leave a lobby and join again; the
   race should still start.

   **v0.15** (2026-10-27, issue #143, untested in game): flood limits.
   Ping and ClockSync are answered only once a phone has connected (the
   phones always connect first, 2026-10-21/22 logs); at most
   `--max-conns` (default 64) connections and `--max-per-ip` (default 4)
   per IP address; packets from strangers that get no answer are no
   longer printed or saved, one line every 10 s counts them.

   **v0.55** (2026-12-03, PC threat model, untested in game): `--max-conns`
   defaults to 256; the laps file is written only after the relay rate
   check; `--datagram-log summary` (default) counts positions, forwards,
   acks, pings and keep-alives every 10 s instead of printing each (`all`
   for traffic tests); control messages (4, 19, 29, 36, 39, 48, 59, 25)
   past `--control-rate 20` per 10 s are counted (`--control-mode log`) or
   ignored (`enforce`); a range admit letting in more than
   `--range-admit-max 8` IPs is logged (`--range-admit-mode log`) or
   refused (`enforce`). Details:
   [multiplayer-details.md](details/multiplayer-details.md), "v0.55".

   **v0.57** (2026-12-07, #1112 option E, untested in game):
   `--split-size` and `--split-members` send big reliable messages as
   fmRUDP pieces, as the phone does; an all-split room has no roster byte
   cap. Default off. See "Room size, grid spots and roster bytes" above and
   [multiplayer-details.md](details/multiplayer-details.md) §5o.

   **v0.66** (2026-12-10, #1638, untested in game): position stats.
   From a room's launch time MP counts each phone's positions (message
   12) and prints one `OMP positions:` line when the phone finishes,
   leaves or drops: positions received and per second, the mean and
   largest gap between arrivals, gaps over 400 ms and over 1 s, positions
   lost on the way to MP (gaps in the phone's own unreliable sequence
   numbers), out of order, and over `--relay-rate`. Room, slot and member
   id; no IP. Works with `--datagram-log summary`. What the numbers mean
   for how opponents move on screen:
   [analysis/omp-netcode.md](../analysis/omp-netcode.md).

   **v0.69** (2026-12-11, #1638, untested in game): relay delay. For the
   positions counted above, MP times each one from the datagram reaching
   the box to MP sending its copies to the other phones. Once every phone
   of the room has its `OMP positions:` line, one `OMP relay delay:` line
   per race: positions timed, MP's own receive → send (p50, p95, max),
   and on Linux the time the datagram waited in the socket before MP read
   it (the kernel's arrival time, `SO_TIMESTAMPNS`) and both together. No
   IP, no new flags. It shows whether MP adds delay when many rooms race
   at once.

   **v0.70** (2026-12-11, #1638, untested in game): receive buffer.
   `--rcvbuf BYTES` (default 4 MiB, `0` = the system's) is asked for on
   both ports, so a pause in MP's loop delays datagrams instead of
   dropping them. The Linux default (208 KB) holds about a second of a
   busy hour, and the old MP socket had dropped 2,590 datagrams in about 8
   hours. At start MP prints one `receive buffer :PORT:` line per port with
   what the system gave. Linux caps the request at `net.core.rmem_max`;
   when it does, the line names the fix:
   `sudo sysctl -w net.core.rmem_max=4194304` (put the same setting in
   `/etc/sysctl.d/` to keep it after a reboot). Check the drops with
   `ss -uamn 'sport = :62001'` (`d` in `skmem`).

   **v0.71** (2026-12-11, #1638, untested in game): dated log lines. The
   time on MP's `[----]` lines (`OMP positions:`, `OMP relay delay:`,
   refusals, custom rooms, …) now carries the date, e.g.
   `[----] 2026-12-11 18:41:04.505 OMP positions: …`, because `mp.log`
   runs over many days. Datagram lines (`[0042] 20:15:03.123 …`) keep the
   time only. To pick a day: `grep '\] 2026-12-11 ' mp.log`.
   `rr3_box_check.py` v1.6 reads both forms.

   **v0.67** (2026-12-10, #1227, untested on the box): custom room leave
   lines. A phone that leaves a custom room still open is logged with
   the time, member, why and the players left:
   `OMP custom room <entry>/<n> (<room>): member M left: <why> (k/size)`.
   Why: `silent for 60 s` (no packet for `--idle`), `Abort (the phone
   ended the connection)`, `blocked`, `a new connection from the same
   address`, `moved to custom room …` (a join of another room),
   `joined invite room N`, `joined a public room`. Every custom room line
   (opened, joined, refused, taken out, closed, started) now has the
   time, as refusal lines have had since v0.29, so a `taken out` line can
   be matched with CC's 10536 answers in `cc.log`. Log only. See
   [custom-rooms.md](custom-rooms.md), "Reading the log".

   **v0.56** (2026-12-07, #1112 option B, untested in game): a byte cap
   on the roster (`ROSTER_MAX` 502) in every room type; see "Room size,
   grid spots and roster bytes" above and
   [multiplayer-details.md](details/multiplayer-details.md) §5n.

   **v0.16** (2026-10-27): `--min-players` and `--max-players` can't be
   over 43, the most slots the game's lobby takes; the server refuses to
   start otherwise.

   The phones ask for the player count (message 59) about once a second
   while they wait and see it grow; whether the game gives up on its own
   after a long wait is not known (it waited minutes in the 2026-10-25
   logs).

   **Race end (Tom, 2026-10-22):** the results screen shows both drivers
   and their times, but says **DNF** even for the winner, and the
   RATING circles keep spinning: our server does not answer the game's
   race result (FinishedMatch 10532) yet. Your own name shows as
   "Guest" on your phone. Online racing works without Override Server
   Time. With Disable Idle Disq on, the winner may have to wait for the
   others to finish (the switch also turns off a 30 s "finish after the
   winner" timer). **Work paused here** (2026-10-22). Since then: results
   screen and rematch (CC v5.19/v5.20, confirmed 2026-11-03), own name
   (`username@v5`, b50), build gate (#242), MP v0.19 room merge (#280).

   **OMP card times:** the debug menu's **Time > Override Server Time**
   (YES on both phones) makes the cards count down and agree. With it on,
   the game uses **the phone's own clock** (plus the menu's Server Time
   Offset), not the server's, so the phone's date and time must be set
   automatically. The game forgets it at every start; `rr3_debug_menu.py`
   part `settings` v4 (issue #195 closed; in every build since b43) keeps it
   and makes it YES unless the player sets it to NO.
3. **The race**: positions (`POS_UPDATE`), relayed by the server between
   phones (the game expects a relay), then the race results and the
   Cloudcell match records (StartMatch 10626, FinishedMatch 10532).
4. **As close to the old Online Multiplayer as we can get**: the OMP
   leaderboard, player names instead of "Guest" (below), the real schedule
   values (rewards, laps, track rotation), the community server.

### Player names in races (`rr3_mp_server.py` v0.4 and later; name lookup confirmed 2026-10-21)

The phone tells the game server its leaderboard **member id** (1000 in
the test, the first id our leaderboard server gives out) and a name
("Guest", because there is no social log-in). The names other players see
in a race come from our server, so the plan is to show each player's
**leaderboard username** (the ENTER RACING CODE name,
[leaderboard-username.md](leaderboard-username.md)), else `Racer NNNN`.
No lib change. Things to know:

- **Anyone could pretend to be someone else.** The game server can't check
  the member id a phone sends; a modified game could race under another
  player's name. Fine for our own tests; a public server needs a check
  first (not designed yet).
- **Both servers have to run on the same PC** (or share their data
  folder): the game server reads the names the leaderboard server keeps.
- **A new username shows after a game restart**, as on the leaderboard.
- **Your own screen showed "Guest"** (results screen, 2026-10-22): each
  phone showed its own local name; the others saw your username. Fixed by
  the lib patch `rr3_username.py` v5 (issue #156), confirmed on b50
  (2026-11-03).

Research and the full list of caveats:
[analysis/online-multiplayer.md](../analysis/online-multiplayer.md)
("Q11: player names and member ids").

[Details](details/multiplayer-details.md)
