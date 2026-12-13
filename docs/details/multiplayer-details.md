# Multiplayer and leaderboards: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

[Summary](../multiplayer.md)

Static analysis only (2026-10-14), nothing tested on the network. Library:
`libRealRacing3.so` from the latest `develified.apk` (one APK for every GPU), RR3
14.0.1, develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. All addresses are
virtual addresses in that file (`.rodata` file offset = address; `.data.rel.ro`
file offset = address - 0x1000, pointers there are filled from
`R_AARCH64_RELATIVE` relocations). Where a meaning is inferred rather than
read directly from code, it says so.

## 1. Two network paths

| | Cloudcell sync | Online Multiplayer race |
|---|---|---|
| Source files (from assert paths) | `src\Cloudcell\CloudcellApi\SyncManager\SyncManagerV34.cpp`, `SubSync.cpp`, `src\Cloudcell\CC_Helpers.cpp` | `src\net\...`, classes `OnlineComm`, `MultiplayerReplicationListener`, `fmRUDP::*`, `P2PMultiplayerMode` |
| Transport | HTTP(S) POST through the Java `com.firemonkeys.cloudcellapi.HttpRequest` class (JNI callbacks `HttpRequest_completeCallback` / `dataCallback` / `headerCallback`) | UDP, Firemonkeys reliable UDP (`fmRUDP`, packets such as `ClockSyncPacket`, `POS_UPDATE`, `LOBBY_*`) |
| Endpoint | `<sync domain>/.../CC_Sync.php` | master server, then a game server it assigns |
| Used for | leaderboards, ghost/result uploads, OMP match bookkeeping, cloud save, server time | the live race |

## 2. Cloudcell sync (leaderboards)

### 2.1 Where the requests go

- Default domain: `GetDefaultDomain` in `EnvironmentManager.cpp`
  (code around 0x1cf0aa8-0x1cf0e6c) formats `%04u-%s%s.cloudcell.com`
  (string 0x40c8a1) with the game id 37, `connect` (or `assets`) and an
  environment suffix (`""`, `-stage`, `-be`, `-lt`). Live result:
  `0037-connect.cloudcell.com` (also stored as a plain string at 0x3a8447).
  Other environments in the same function: `connect-dev-ss.cloudcell.com`,
  `connect-sandbox.cloudcell.com`, `stage-connect.rr3.exos.fm`.
- The environment name comes from Java (`getCloudcellEnvironment`, JNI
  lookup at 0x12b6d88). When it changes, the lib logs
  `CC: Cloudcell Environment changed from [%s] to [%s]` (0x1cf1b44) and
  `CC: Server Environment Updated. SyncManager updating SyncDomain to: %s`
  (0x1d02868 / 0x1d028f8).
- The request file name `CC_Sync.php` (0x3e3551) is used at 0x1d006a8 and
  0x1d035c8, with method `POST`.
- Every sync is logged unconditionally at 0x1d0399c:
  `__android_log_print(4 /*INFO*/, "CC Trace", "CC: [%d] Syncing [domain: %s]")`.
  So `logcat` on the phone shows which host the game really sends to.
- `http://` or `https://` is picked by a flag in the URL builder
  (0x1c757d0-0x1c757e0, `csel`); which one live uses was not traced. Over
  HTTPS the Java side validates the certificate with Android's trust store
  (inferred, Java code not read).

### 2.2 Request format

One sync = one POST holding several "subsyncs" (`CC: Sending Sync with
SubSyncs:` 0x458563, `CC: SubSync Received: %d`). Each subsync object keeps
two 32-bit values at `+0x8` / `+0xc` (set by its constructor, read by the
send helper 0xcf1018: `ldp w8, w3, [x0, #0x8]`), then serialises its payload
into a `BinaryBlob` (`src\Cloudcell\CloudcellApi\BinaryBlob.cpp`) of 32-bit
fields with the writer 0x1cbdd28.

Example, `LeaderBoardGroupSync` payload writer 0xce1c10 writes, in order:
`[this+0x50]` (int), count of the int list at `[this+0x58..0x60]`, each list
entry, `[this+0x70]` (int). The meaning of the fields was not traced yet.

### 2.3 Request types (subsync ids)

First value = the subsync's request type (inferred from the numbering; the
second value's meaning is unknown). Read from the 8-byte constant each
constructor stores at `+0x8`:

| Class (`CC_Helpers::`) | Constant at | Values |
|---|---|---|
| `PlayerRankSync` | 0x49c350 | 10452, 6 |
| `DownloadRandomProgressSaveGameSync` | | 10469, 3496 |
| `LeaderBoardSync` | | 10477, 3573 |
| `LeaderBoardGroupSync` | 0x49c608 | 10484, 3574 |
| `LeaderBoardFriendsSync` | 0x49b718 | 10486, 5040 |
| `LeaderBoardEntrySync` | 0x49be38 | 10514, 1468 |
| `LeaderBoardCCMemberIdSync` | 0x49c520 | 10516, 1900 |
| `OnlineMultiplayerFinishedMatchSync` / `OnlineMultiplayerDisconnectionSync` | | 10532, 5431 |
| `UploadVehiclesSync` | | 10545, 2387 |
| `OnlineMultiplayerMemberStatusSync` | | 10548, 1731 |
| `GetPlayerGarageSync` | | 10607, 3491 |
| `OnlineMultiplayerStartMatchSync` | | 10626, 2218 |
| `GetCustomisationInfoSync` | | 10630, 2322 |
| `PingTestGetServersSync` (`RR3_SUB_SYNC_TYPE_GET_PVP_SERVERS`) | | 10768, 0 |
| `LeaderBoardValidateSync` | 0x49c2b0 | 10788, 5338 |
| Ghost download (`ReplayCache`, 0x137c390) | | 10476, 5005 |
| Ghost upload slot (0x1c7729c) | | 10695, 5763 |
| Ghost upload done (0xf4edb0) | | 10694, 6061 |
| Ghost upload failed (0x1c77e40) | | 10696, 5764 |

Ghost rows added 2026-10-19 (issue #94, from the code that queues them, not
from constructors); see [analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md).

Not found by the same method (set elsewhere): `LeaderBoardPlayerResultSync`,
`DownloadSavedGameSync`, `OnlineMultiplayerEndTournamentSync`.

How the table was made: typeinfo name string, then typeinfo, then vtable
(via relocations), then the GOT slot holding the vtable, then the
constructor code that loads it; the `ldr d0` just before the vtable store
gives the constant. Vtables: `LeaderBoardGroupSync` 0x1e5abe8,
`LeaderBoardEntrySync` 0x1e5ac58, `LeaderBoardFriendsSync` 0x1e5ac20,
`LeaderBoardValidateSync` 0x1e5abb0, `LeaderBoardCCMemberIdSync` 0x1e5ac90,
`PlayerRankSync` 0x1e5a970, `PingTestGetServersSync` 0x1e53290.

### 2.4 Leaderboard screens

Strings show these leaderboard kinds: Time Trial global and friends
(`LeaderboardRow_TimeTrial*.xml`, `GAMETEXT_TT_LEADERBOARD_PR_NUMBER`), LTS /
TTC global rank (`GAMETEXT_LTS_TTC_GLOBAL_LEADERBOARD_RANK_VALUE`), Race
Teams (`RaceTeamLeaderboardTab*.xml`), TSM (time-shifted multiplayer, the
ghost opponents: `TSM_LEADERBOARD`, `TSM Friends Leaderboard`), Online
Multiplayer results (`OMP_RESULT_LEADERBOARD`, `OMP_FULL_LEADERBOARD`),
eSports (`ESportsLeaderboard`). Screen code: `src\frontend2\EventLeaderboardScreen.cpp`.

Local leaderboard: `localleaderboard.bin`, read at 0xa54344 and written at
0xa544fc with a fixed encryption key string (binary data at 0x4a7aab, passed to 0x15a9e94),
shown with `Leaderboard_Local.xml` (0xf356ec). Works without a server.

Result upload: `UploadResultTask` (`Skipped upload because TSM is disabled
for this event.`, 0x417717) sends race results; `Upload Ghost File Corrupt
or Hacked` suggests the server checks uploaded ghosts.

## 3. Online Multiplayer (real-time race)

### 3.1 Master server address

Host getter at 0xbb4450:

```
if ([GOT 0x1f6fb90] != 0)            ; override flag
    return override string at 0x1f98330
env = 0xcd6b68() & 1                 ; environment selector (meaning not traced)
i = counter % 6, counter = i         ; counter at [global]+0x10cf8, round robin
return table[env][i]                 ; table at 0x1f983c0 + env*0x30
```

The two tables are copied at start-up (static initialiser 0xbb4a60) from
`.data.rel.ro` 0x1e52b30 and 0x1e52b60:

| Index | Table 0 (0x1e52b30) | Table 1 (0x1e52b60) |
|---|---|---|
| 0 | `0037-mp6.cloudcell.com` | `be01prr3mp01.cloudcell.com` |
| 1 | `0037-mp6.cloudcell.com` | `be01prr3mp01.cloudcell.com` |
| 2 | `0037-mp3.cloudcell.com` | `0037-mp3.cloudcell.com` |
| 3 | `be01prr3mp01.cloudcell.com` | `0037-mp6.cloudcell.com` |
| 4 | `159.153.46.7` | `159.153.46.7` |
| 5 | `159.153.46.8` | `159.153.46.8` |

The override flag and string are written only by 0xbb40e0
(`flag, bool, bool, int, host, string2`), which has no direct caller in the
lib (probably reached through a function pointer or a bot / test start-up
path). Nothing found that sets it in normal play.

Callers: 0xf764c4 and 0xf769b4 get the host from 0xbb4450 and pass it to
0xff2274, which calls `ConnectInternet` (0xbb0ed8). `ConnectInternet` builds
the address with the constant 60000 (`mov w3, #0xea60` at 0xbb0f88 and
`mov w2, #0xea60` at 0xbb1020), the UDP port (confirmed 2026-10-21, b34: the game's datagrams arrive on UDP 60000; transport read in code, §7). The debug
menu also connects through 0xbb4450 / 0xbb0ed8 (0x12e2a1c, `OMP|MP Server:`,
`OMP|Dedicated Servers:` entries).

### 3.2 Flow (from log strings)

1. `RR3_SUB_SYNC_TYPE_GET_PVP_SERVERS` Cloudcell subsync returns a list of
   (host, port) pairs; `PingTestService` pings them (server variables
   `PingServerTestCount`, `PingServerFrequencyMS`, ...). Inferred to pick the
   best region.
2. `%s> MasterServer Connect` / `Connected`; master server returns a game
   server list (`Didn't receive game server list` if not).
3. `%s> Connecting to Game Server: %s`, `GameServer Connected`; lobby
   packets (`LOBBY_CAR_CHANGED`, `LOBBY_TRACK_CHANGED`,
   `LOBBY_NUM_LAPS_CHANGED`, `recv LOBBY_PLAYER_READY`), race packets
   (`POS_UPDATE`), disconnects (`Received disconnect (COM_MODE_INTERNET_P2P)
   from game server (abort code: %d reason: %s)`).
4. Match bookkeeping through Cloudcell: `OnlineMultiplayerStartMatchSync`,
   `MemberStatusSync`, `FinishedMatchSync`, `DisconnectionSync`,
   `EndTournamentSync`; the schedule comes from `OnlineMultiplayerSchedule`.

The same `fmRUDP` code also runs local Wi-Fi races (`P2PLanCommunicationInterface.cpp`,
broadcast discovery), which need no server.

## 3a. Observed log (Tom's phone, 2026-10-13 23:02-23:04)

Command: `./rish -c 'logcat -d' | grep "CC: "`. Lines in order:

- 23:02:07.087 `CC: Cloudcell constructing...`; seed file
  `files/.depot/CC_SeedData.bin`; `SyncManager initialized with version: 34`.
- 23:02:07.101 `SyncDomain to: 0037-connect.cloudcell.com`, `Active
  Environment: [Live]`. GameConfig values 1-91 load from local data
  (iTunes, BlackBerry push, `0037-youku-be.cloudcell.com`, keys).
- 23:02:07.135 `CC: Member Id: 1`.
- 23:02:07.188 `[1] POST request [https://0037-connect.cloudcell.com:443/time]`,
  subsyncs 10790 and 10795 queued.
- 23:02:07.194 `Cloudcell Environment changed from [Live] to [Sandbox]`,
  `SyncDomain to: connect-sandbox.cloudcell.com` (environment 4 branch of
  `GetDefaultDomain`, 0x1cf0b04). No response had arrived yet ([1]
  completes at .251), so the switch is local.
- 23:02:07.251 `[1] POST complete [Succeeded=False]`; from then on every
  `CC_Sync.php` and `/time` POST goes to `connect-sandbox.cloudcell.com`
  and fails within 2-60 ms (40 of 40 POSTs failed).
- `Unable to send Sync, Social Media not initialised.`,
  `AssetManager::CallbackAssetUpdatesSync() : ERROR! Assets Update sync failed!`,
  `Invalid DeviceId! Have we connected to cloudcell yet?` (23:03:00).
- 23:03:39-23:03:46 leaderboard screen: subsyncs 10484 + 10477 queued and
  "received" (as failures) four times.
- Successful: 3 GETs to `https://draper-staging.popcap.com:443/2/real-racing-3/android/en/interstitial_{startup,resume,mailbox}/...`.

All subsync types seen: 2, 11, 13, 20, 25, 68 (17x, stats), 80, 10448,
10449, 10451, 10459, 10477, 10480, 10484, 10536, 10547, 10555, 10609,
10631, 10663, 10673, 10688, 10695 (22x), 10712, 10715, 10735, 10737,
10738, 10739, 10742, 10748, 10765, 10781, 10790, 10795, 10797, 10806.

Debug menu entries in the same lib (setup code 0xe1ac38-0xe1ac9c):
`Cloudcell|Connect Stage`, `Cloudcell|Connect Sandbox`,
`Cloudcell|Change sandbox host name` (keyboard input stored as setting
`Cloudcell sandbox host name`, 0xa715a8). Whether the custom name replaces
`connect-sandbox.cloudcell.com` in `GetDefaultDomain` was not traced.

## 4. What a community server would need

| Feature | Server side | Game side |
|---|---|---|
| Leaderboards (Time Trial first) | Answer `CC_Sync.php` subsyncs 10477 / 10484 / 10486 / 10514 / 10516 / 10788 (and accept result uploads) | Nothing, if Cloudcell traffic already reaches the community server. Otherwise patch the sync domain (one string or `GetDefaultDomain`) to the community host |
| Online Multiplayer | Write a master server + game server speaking `fmRUDP` (protocol not documented, must be reversed from the lib), plus the OMP Cloudcell subsyncs | Patch the 6-entry host table (or force the override) to the community host; DNS can't redirect the two raw IPs |

Open questions:

- Does the community server already receive `0037-connect.cloudcell.com`
  traffic? Check with `logcat` (line `CC: [n] Syncing [domain: ...]`) and ask
  the server team.
- Field meaning of each leaderboard request and of the replies (next step:
  read the payload writers 0xce1c10, 0xce3838, 0xce2224, 0xce126c, 0xce45f4
  and their reply parsers, method 4 of each vtable).

## 5. OMP schedule reply (10536)

Sent by `schedule_reply()` in `tools/rr3_cc_server.py` when started with
`--omp FILE`. Reader 0xf711fc, validation 0xf75238; full field list and
evidence in [analysis/online-multiplayer.md](../../analysis/online-multiplayer.md)
("10536 schedule"). The request has no payload. The reply is one record of
44 fields, u32 little-endian; "str" = u32 length + bytes. Untested in game.

| # | Sent | From the schedule file |
|---|---|---|
| 1 | 4 | fixed: version, anything else is read as a status |
| 2 | week | `week` (default 1; -1 is rejected) |
| 3 | event length in seconds | `seconds` (default 604800 = 7 days) |
| 4-6 | str ×3 | `cars` three times (v5.15): the event's car-group key from `onlinemp.dat`; the three lists are one per league and the game only uses league 1 (0xf746ec) |
| 7-16 | u32 ×10 | `place_rewards` (default 0; meaning guessed) |
| 17 | reward | `reward` (default 2000; guessed) |
| 18 | empty str | - |
| 19 | `period` (default 0 = 300 s) | seconds each race is current (0xf74168, v5.15; untested in game) |
| 20, 24, 28 | track id of race 1, 2, 3 | `races[n].track`, must be in `ttk.dat` (163 ids, list in `TRACK_IDS`) |
| 21, 25, 29 | laps (guessed) | `races[n].laps` (default 3) |
| 22-23, 26-27, 30-31 | the race's laps (v6.35; 0 before), or `races[n].settings` when given | the laps for the lib's leagues 2 and 3 (0xf74168 reads word 1 / 2 / 3 for league 1 / 2 / else; #961) |
| 32 | the player's league in the lib's numbering: 3 (C League), 2 (B), 1 (A); a guest 3 (v6.35, #961; 0 before) | "Player Group" (`omp+0x1a8`), no reader in develified; `rr3_omp_league.py` v1 makes Race Now play it |
| 33 | the member's stored rating with `--ratings on` (1000 unrated or guest), else 0 | the card's CURRENT RATING (`omp+0x1ac`; v6.33, #927) |
| 34-36 | players racing now, all leagues (`/prr/api/live` "racing") | players racing in leagues 1-3; the card shows 34 as CURRENTLY RACING (getter 0xf74d0c, league 1; v6.33, #927) |
| 37-40 | 0, then 1 only if `reward` is 0, 0, 0 | field 38 must be non-zero when field 17 is 0 (0xf75238) |
| 41-43 | 0 | - |
| 44 | event length in seconds | `seconds` again (second expiry check 0xf81eb8) |

Checks at start-up (`load_schedule()`): exactly 3 races, each track id in
`ttk.dat`, the event's `cars` a string; with `--omp-data` (decrypted
`onlinemp.dat`, `RRCE` v5 groups read by `omp_groups()`) the key must be
in the file; `period`, when given, a whole number of at least 1. A `cars`
in a race as well as for the event is refused. A v5.14 schedule (`cars`
per race, none for the event) loads with race 1's group.

Car lists (traced 2026-10-27, Tom's swap test the same day): list 1, 2, 3
= league 1, 2, other (getters 0xf746ec and 0xf74570); both callers found
pass league 1, so only list 1 is ever used. v5.14 and older sent a
different group per race; the game showed race 1's group on every track
([analysis](../../analysis/online-multiplayer.md), "Car list per
league"). Test with made-up data:
`python3 tools/tests/rr3_cc_omp_test.py`.

### 5a. StartMatch reply (10626, `rr3_cc_server.py` v5.2; in game since 2026-10-21: the phones load the race it names)

Sent by the phone right after the game server's `LOBBY_START_RACE`. With
`--omp`, the server reads the request (u32 7469, 2 u32, **week** at byte
12, u32, flag, local slot, **n players** at byte 28, then n x (u32 player
value, u32 car), ...) and answers 9 u32:

| # | Value | Why |
|---|---|---|
| 1 | match id: CRC-32 of (week, `time // period`, the players' values sorted), never 0 | must not be 0; the same for every phone of one match |
| 2 | track of the current race | must not be 0 |
| 3 | laps of the current race (`laps`, default 3) | must not be 0 |
| 4 | the lib's league for the asker's served league: 3 (C League), 2 (B), 1 (A); a guest 3; Race Selector P2P rooms 0 (v6.33, #927; 0 before) | copied to `mp+0x120` (0xf7af04), which picks the payout rate (1 = A, 2 = B, else C; 0xf7f71c); the phone sends it back in its next request |
| 5 | the week from the request | must equal it |
| 6-8 | 0 | not traced |
| 9 | n rows (v6.26, ratings on); else 0 | per-player rows: u32 key, u32 rating, u32 file length L (and with L > 0 a file and a u32; we send L = 0). Read by 0xce76a8 into both rating columns of the match copy |

Current race = `(1 + now // 300) % 3`, the rule the game itself uses to
rotate the three races (0xf74168 with league 1, as the matchmaking screen
calls it; period 300 s because field 19 of our 10536 is 0;
`OMP_ScheduleOffset`, a server variable we don't send, assumed 0). `now`
is the server time the reply carries, so phone and server agree except
for a request sent right at a 5-minute boundary. The game also needs **at
least one other player in the room** (check 5 in
[analysis](../../analysis/online-multiplayer.md), "Q9"), so this needs
two phones. Test with made-up data: `python3 tools/tests/rr3_cc_omp_test.py`.

v5.3 answers the same and adds to the log lines of 10536 and 10626 the
server time, the second of the 5-minute slot and the race it picks, e.g.
`(OMP StartMatch: ... ; time 1792624532, second 32 of 300, race 1 track
26)`, to compare with the race the phone's pop-up shows.

v5.4: **one event window for every phone.** Windows start at multiples
of `seconds` (the event length, default 604800 = 7 days, i.e. every
Thursday 00:00 UTC) in Unix time; 10536 fields 3 and 44 carry the seconds
left in the current window instead of the full length from each reply.
**v5.75 (#574):** the schedule's `offset` (seconds, 0 to `seconds` - 1)
moves the windows: window n = (now - offset) // seconds, start = now -
(now - offset) % seconds. `432000` (5 days) starts 7-day weeks on Tuesday
00:00 UTC. Tuesday window n starts two days before Thursday window n, so
CC with the offset deployed between Tuesday and Thursday 00:00 keeps the
current window's number (week id) and event and only lengthens it to the
next Tuesday; deployed between Thursday and Tuesday it would go back one
window (the previous event, and its week id reused for OMP results). The
phone only gets the seconds left (fields 3 and 44); the race inside the
window is still `(1 + now / period) % 3`, which no weekday changes.
The race rule counts from the window start: race `(1 + (now - start) /
300) % 3` (the same as from 1970 when the length is a multiple of 900 s).
Reason: with v5.3 the phones' OMP cards showed different current races,
each apparently rotating from its own last schedule reply (analysis,
"Test of v0.7 with two phones"; inferred). `seconds` below 900 is refused.

v5.15: with `period` in the schedule, the period above is `period`
instead of 300 s (sent as 10536 field 19, so the game rotates at the same
rate), and the race is counted from 1970 as the game does: race `(1 + now
// period) % 3`. (v5.4 to v5.14 counted from the event start; the same
result for 300 s with a length that is a multiple of 900 s.)

v5.18 (issue #227, option C): the schedule file may hold `events`, a list
of objects that may set `name`, `week`, `cars`, `races`, `reward`,
`place_rewards` and `period` (anything else, `seconds` included, is
refused). The file's own values of those keys, except `week` and
`name`, are defaults for every event. For server time `now`, window `n = now // seconds` answers
event `n % count` (`omp_event()`); its week id (10536 field 2) is `n`
unless the event sets `week`. 10536, the race rule and StartMatch all use
that event, so its own `period` and `races` apply. Each event is checked
at start-up like a single schedule (3 races, track ids, `cars` in
`onlinemp.dat` with `--omp-data`, `period` >= 1, week not -1); an event
that sets `races` with a `cars` per race and no `cars` of its own uses
race 1's (v5.14 style). Without `events` nothing changes.

### 5b. FinishedMatch reply (10532, `rr3_cc_server.py` v5.19 / v5.20; confirmed in game 2026-11-03)

Issue #233. At race end each phone sends FinishedMatch (built by 0xf7a694,
class ctor 0xce8a14, writer 0xce85dc), two or three times, and sets its OMP
state `omp+0x4cc` to 5 ("syncing results"). Until v5.18 the server did not
answer it, so the phone stayed in state 5: its matchmaking screen
(0xf36894) returns at once in state 5 and never runs its retry (0xf7a5d8),
so matchmaking again only worked after entering OMP from the main menu
(0xf77724 resets the state to 0).

Request (all u32 little-endian):

| # | Value |
|---|---|
| 1 | 7469 |
| 2, 3 | `mp+0x11c`, `mp+0x120` (field 4 of the StartMatch reply) |
| 4 | week id (`omp+0x70`) |
| 5 | `omp+0x4c0` |
| 6 | flag (0x12ea148) |
| 7 | local slot |
| 8 | current car id (-1 without one) |
| 9-12 | 4 floats: the car's top speed, acceleration, braking, grip as the race mode keeps them (`[game+0x10d88]` +0xa0/+0xb8/+0xd0/+0xe8, protected floats read by 0xb2df00; set at 0xf14ce4.. from the car stats +0x4c4/+0x4c8/+0x4cc/+0x4d0). Not lap times. The same 4 values go with Time Trial uploads (`analysis/online-multiplayer.md` "OMP lap times", #523) |
| 13 | n players (`mp+0x128`) |
| n x | u32 player value (`[slot+0x290]`, the same as in StartMatch), u32 **status** that phone gives the player (`omp+0x5c8`: 1 finished, 2 left, 3 disconnected, 4 `[slot+0x7f]` not traced, 0 nothing yet), u32 **race time ms** (`omp+0x5b0`, 0xFFFFFFFF = none yet), u8 `[slot+0x7e]` (disconnected) as u32 (logged since v5.43). Read from the writer 0xce85dc, 2026-11-09 (#521, `analysis/online-multiplayer.md` "FinishedMatch reply rows"); all 9 logged rows fit. *Old guesses, wrong:* v5.43–v5.66 read the 2nd as the **position** that phone gives the player (from the live log, 2026-11-05); v5.20–v5.42 read it as the time and the time as the status |
| last 2 | u8 flags as u32 (`+0xa8`, `omp+0x4d0` or `omp+0x4d1`) |

Reply (reader 0xce8e3c; the head is the StartMatch reply's, copied to
`omp+0x3f0` by 0xf7af54 as StartMatch's is):

| # | Sent | Read to |
|---|---|---|
| 1 | match id of this match (from its StartMatch) | R+0x00, must not be 0 |
| 2 | its track | R+0x08 (protected int), must not be 0 |
| 3 | its laps | R+0x20, must not be 0 |
| 4 | the request's field 3 | R+0x24 |
| 5 | the request's week | R+0x28 |
| 6-8 | 0 | R+0x2c, R+0x30 (protected), R+0x48 |
| 9 | n = the request's player count (v5.20; 0 in v5.19) | n rows of 6 u32 |
| row (v5.67, #521) | player value; **place** (1-based, 1..n, each once, never 0); **status** (0 empty time, 1 normal, 2 left / 3 disconnected: DNF row, other codes as the phone sent); **time ms** (0xFFFFFFFF empty cell, 0xFFFFFFFE DNF); **rating before** 1000; **rating after** 1000 (with `--omp-rating-test`: player 0 1217 / 1234, player 1 996 / 987, others 1000 / 1000 + index) | key; maps R+0x50 (place = the table row + 1), R+0x68 (status), R+0x80 (time), R+0x98 (rating before), R+0xb0 (rating after: the rating column; the row whose key is the **local member id** goes to `omp+0x1ac`, logged as `MatchmakingELO`; never sent back, issue #261). The change column = after − before |
| last | 0 | final flag, R+0xc8 = (value > 0) |

The callback 0xf7b22c: OMP state 5 and fields 1-3 not 0 → state **6**
(results done); a field 0 → 7; state not 5 → 0. In state 6 the "server
verifying results" screen (0xf39b80) waits for **0xf7e540**, which needs
the rows: it returns false while there are none or the first row's
place is 0, and otherwise builds the phone's results table that the
results screen fills from (0x1003c84: table row = place − 1; full map
list and status codes: `analysis/online-multiplayer.md` "FinishedMatch
reply rows"). **v5.19 sent no rows, so phones stayed on "server
verifying results" while the cars kept driving (Tom, 2026-10-29); v5.20
sends one per player.**

**v5.20–v5.66 sent the row as key, place, time, the request's 2nd field,
0, 1000** (*old guess, wrong:* "column 8 = rating change, column 9 =
rating"). The screen read the 2nd field (the status, 1 / 2 / 3) as the
time, so it showed **00:00:00.001 / .002 / .003** (Tom, 2026-11-09, #521),
and 1000 − 0 as a rating change of **+1000**. **Since v5.67** (#521; untested
in game):

- **Status and time** per player: their own report (this request when
  they sent it, else one kept for the match, open or settled in the last
  2 h), else the best other report (status 1 with a time, then any other
  non-zero status, then 0; ties: this request, then the earliest kept).
  Sent as: status 0 (or 1 with no time) → 0 and 0xFFFFFFFF (empty time);
  status 1 with a time ≤ 0 or above laps × 10 min (#143) → 1 and
  0xFFFFFFFE (DNF); anything else as reported (2 / 3 = DNF row).
- **Place**: finished players (status 1 with a good time) by time, then
  the rest by time, then request order; 1..n.
- **Ratings** 1000 / 1000 (change 0) with `--ratings off` or `shadow`;
  `on` (v5.79, #263): the player's stored rating as both (change 0; the
  room is rated at settle, after the reply; guests 1000). §5g.
- Final flag 0 (a non-zero one takes the local player out of the race
  list).

The CC log line names the sender's slot (= the player value of that row,
assumed: rows in slot order) and each player's place, status, time and
flag, and what was sent when it differs (`sent status 1, 23151 from
1000's report`); the StartMatch line the sorted player values. The server keeps each
StartMatch (week, sorted player values → match id, track, laps) so the
reply names the raced track even after the rotation moved on: until v5.46
in memory only (2 hours, at most 1000), since v5.47 as an open match in
`data/rr3-omp-matches.json`, which survives a restart (§5c); without one
it sends the current race (since v5.47 a second report of the same roster
gets the first report's race and id). A request with only 10532 got no reply at all before
v5.19 (the server answers nothing when no subsync is answered).

Confirmed in game 2026-11-03 on b50 (#259): the results screen comes up and
the phones matchmake again from it. Untested in game: the v5.67 row layout
(times, DNF, change 0; #259) and whether a quitter in a 3+ player race
reports status 2. Not traced: status 4. Test with made-up data:
`python3 tools/tests/rr3_cc_omp_test.py`.

### 5c. Match store, settle and the results API (`rr3_cc_server.py` v5.47, issue #360)

Spec: #359 (decisions 1–13, R1–R11, "Stored match record", "Endpoints").
Not deployed, not tested in game. Test with made-up data:
`python3 tools/tests/rr3_cc_results_test.py`.

**Files** (both with `--answer`; paths are options):

| File | Option | Holds |
|---|---|---|
| `data/rr3-omp-matches.json` | `--omp-matches` | open (not yet settled) matches only, `{"<week>:<sorted values>": match}`; rewritten (tmp + rename) on every change, reloaded at start. At most 1000 (`MATCH_MAX`); a new one past that settles the oldest early |
| `data/rr3-omp-results.jsonl` | `--omp-results` | one settled record per line, **appended once, never rewritten**; loaded at start (a line that doesn't read is logged and skipped), indexed by id, by member and by UTC day |
| `data/public-hidden.txt` | `--public-hidden` | admin: `member N` per line, `#` comments; re-read within a second of a change; missing = nobody hidden |
| `data/mp-laps.jsonl` | `--mp-laps` (MP: `--laps-file`) | v5.95 / MP v0.31 (#638 S1): written by MP, only read by CC. One line per relayed 54 or own 14: `{"room", "launch" (61's Unix ms), "members", "member", "slot", "t" (receive Unix ms), "msg", "laps"/"race_ms", "best_ms"}`; member ids only, no addresses. Appended, never rewritten; CC reads what was added since its last read and keeps rooms 3 h after their launch |
| `data/replays/YYYY-MM-DD/<race id>.rpl.gz` | MP: `--replays`, `--replay-days`, `--replay-max-mb` | MP v0.33 (#691): one file per public OMP race (JSON header + `<BBI kind, slot, ms>` records of relayed 12/14/15/35/54/57 and the launch time); written by MP; served by CC in a later step. Layout: [multiplayer.md](../multiplayer.md) "Race replays" |

**Open match** (one per room; key = week + sorted player values, as the
reply's match id):

    {"id": record id, "match": the id the phones got, "week", "track", "laps",
     "started": server time of the first StartMatch,
     "starters": [[player value, car or null], ...],
     "first_report": server time of the first FinishedMatch or null,
     "reports": {"<sender's player value>": [[value, status, time ms, flag], ...]},
     "sent": {"<sender's player value>": {"start": [u32, 4 floats], "finish": [car, 4 floats]}}}

- **Car data (v5.93, #638 S3):** each phone's own car figures are kept in
  `sent`: `start` = the StartMatch request's u32 and 4 floats after the rows
  (the u32 is 0xca3d64 of the current car, not traced; the floats are car
  figures from 0x12f5028), `finish` = the FinishedMatch request's car id
  (offset 28) and its 4 floats (top speed, 0-100, braking, grip;
  `analysis/online-multiplayer.md`). A float that isn't finite is `null`.
  The settled record's player row carries the same `sent` for that player
  (only the keys their own phone sent). The public API doesn't show it.

- **StartMatch** (10626) opens it from its rows (player value, car); the
  room's other phones (same key, same match id) change nothing. The same
  roster with a new match id (their next race) settles the open one first.
  Only stored when the request's own row (offset 24, local slot) is the
  asking phone's member id or a guest value (≥ 0x80000000); otherwise
  logged `not stored: sender … is not member …`.
- **FinishedMatch** (10532) is still **answered at once with the same
  bytes** (§5b). Its rows are kept as the sender's report (sender = the
  row at the local slot; the same member check); a newer report from the
  same sender replaces the older one, keeping its place in the order. A
  report for a roster with no open match opens one (cars unknown); a
  report for a room settled in the last 2 hours is logged as late and not
  stored.

**Settle** (`OmpStore.settle_due`, run on every CC request, every web
request and every 15 s by a timer thread):

- `all`: every starter's value has sent a report;
- `timeout`: `SETTLE_AFTER_S` (300 s; v5.47-v5.81: 120 s) after
  `first_report`, or `settle_cap(laps)` after
  `started`, whichever is first. The cap (v5.78, #86) is laps × 300 s,
  at least 600 s and at most 3600 s (unknown laps: 600 s); up to v5.77 it
  was a flat 600 s, so a race over 10 min lost its late reports (also used when the roster's next race starts and
  when the 1000 cap is hit).
- `first_report` (v5.82, #360) is the time of the first report with a
  row that reads `finished` (`omp_row_status`); a report with none (a
  quitter's, status 2, sent at once) starts no timer. Up to v5.81 any
  first report started the 120 s: on 2026-11-10 (match 149698606) a
  quitter's report at 153 s settled the room at 311 s, and the two
  finishers' reports (424 s, 441 s) came in as `late report`, not stored.
- A match with **no report at all** is dropped (logged `dropped: no
  reports`): nothing is known about it.

Per starter: their **own** report's row for themselves sets status and
time. Otherwise the rows other phones sent for them: the most common
(status, time) wins; on a tie, the one from the earliest report. Nobody
reported them: `dnf`, `reports` 0. `reports` = how many reports gave the
chosen value. A row's (status, time), `omp_row_status`, by its status
code (v5.67, #521; `OMP_STATUS`):

| Status code | Status | Time |
|---|---|---|
| 1, time known, > 0, at least laps × 15 000 ms (`MIN_LAP_MS`; v5.82: 30 000 ms, v6.90: 15 000 ms, #1284; or the track's `--lb-floors` minimum when higher) and at most laps × 600 000 ms (#143) | `finished` | the time |
| 1, other time | `dnf` | null |
| 2 (left) | `left` | null |
| 3 (disconnected), 0 (nothing yet) | `dnf` | null |
| any other (4: not traced) | `finished` (as code 1), then the time rule below | the time |

The flag (4th u32) is not used: the phone turns it into code 3 itself.
**Quits (v5.67):** a player whose own report (or most reports) says
status 2 is `left`. In Tom's quit races (2026-11-03, 2026-11-06) the
quitter's own row and the finisher's row for him both say 2.
*Old guess, wrong:* v5.43–v5.66 read the code as the phone's position;
v5.51–v5.66 found the quitter by time (a finished player with a shorter
time than one placed ahead of him = `left`). That **time rule** is kept
only as a fallback for a code not in `OMP_STATUS` (4 and up): such a
player with a shorter time than a status-1 finisher is `left`. The settle
log says which decided: `left (status 2)` or `left (time rule)`.
**Positions** are the server's: finished players by time, then everyone
else by time (then player value) (v5.49–v5.66: by the code, read as the
phone's position, then time).

**Record** (one line of the `.jsonl`; #359's record, `league` and the
ratings `null`, `ranked` `false` unless rated with `--ratings on`, §5g):

    {"id": 123456789, "week": 2967, "track": 24, "laps": 3, "league": null,
     "started": 1793900000, "settled": 1793900420, "settled_by": "all",
     "ranked": false,
     "players": [{"member": 910001, "car": 201, "position": 1, "status": "finished",
                  "time_ms": 182345, "reports": 2, "rating_before": null, "rating_after": null}]}

**Lap times (v5.95, #638 S1):** at settle CC joins MP's room with the
same member ids whose launch (61) is nearest after the match's start (2
min before .. 30 min after) and adds to each player row it has lines for:
`"best_lap_ms"` (the own 14's best lap, else the last 54's), `"laps_ms"`
and `"laps_how"`, one per lap:
- `best`: exact. A 54 whose best lap went down (or the first one) ended
  a lap of exactly that time.
- `gap`: estimated. The time between two 54s arriving at MP (relay
  jitter, tens of ms).
- `total`: the own 14's race time minus the other laps, for a missing
  last lap or the one `gap` lap. Exact if the race time is the sum of the
  laps (assumed, untested).

At most `laps` laps. Guests (no member id) and phones MP has no lines for
get no lap fields. The settle log line ends `; laps for N player(s)`. The
public API doesn't show them yet. All 54/14 layouts are from the lib only
(#523): untested in game.

`member` 0 = a starter without a member (a guest value). The record id is
the match id the phones got, unless that id is already used (another
race with the same crc), then the next free one. Names and `pid`s are
not stored.

**For other features:** `races_finished(member)` = settled rooms where
the member is a **valid finisher** (`OmpStore.valid_finishers`, v5.82,
#360): a public room (not `private`, not `selector`) of 2+ starters,
status `finished` and a time `omp_time_ok` takes (so a record stored
before v5.82 with an impossible time doesn't count). A solo finisher
counts (v5.51-v5.81: only rooms with 2+ finishers; v5.47-v5.50: ≥ 2
starters; #258 B5, leagues #264). A race ended by the other quitting
still counts for nobody: the game gives the remaining player the time
of the quit (~23 s for 3 laps in Tom's races), below the floor;
`settled_on("YYYY-MM-DD")` = rooms settled that UTC day (#374
`races_today`); `page(indexes, before, limit)` for paging.

**`pid`** (R1): `HMAC-SHA256(server key, b"pid" + u32 LE member)`, first 12
hex digits. Computed, never stored; a `pid → member` map is built from the
members in the records at load and on every append. Only players with a
settled race have one that resolves.

**API** (`web_answer`, under `/prr/api/`, read-only GET; the public list
`PUBLIC_RE` is checked **before** the cookie test, R11):

| Path | Login | Answer |
|---|---|---|
| `matches?before=<id>&limit=<n>` | no | `{"matches": [{id, date, track, track_name, laps, league, ranked, starters, winner: {name, pid, time_ms} or null}], "next": id or null}`; newest first; limit 20, at most 50 |
| `match/<id>` | no | `{id, date, track, track_name, laps, league, ranked, players: [{position, name, pid, car, car_name, status, time_ms}]}` (+ `rating_before/after` when ranked); 404 for an unknown or unsettled id |
| `player/<pid>/matches?before=&limit=` | no | `{name, pid, matches: [{id, date, track, track_name, laps, league, ranked, starters, position, status, time_ms, car, car_name}], next}`; 404 for an unknown, hidden or shadowed player |
| `players?q=<name>` | no | `{"players": [{name, pid}]}`: at most 10 players with a settled race whose current name contains `q` (case-insensitive, `q` ≥ 2 characters); two players with one name are two entries; hidden and shadowed players left out |
| `me/matches?before=&limit=` | cookie | `{member, pid, name, races_finished, matches: [... as the player page, plus started and settled], next}`; works for a hidden or shadowed player |

- Public answers: the race **date** (UTC, from `started`) only; never
  `started`, `settled` or a member id. Headers `Cache-Control: max-age=30`
  and `X-Robots-Tag: noindex` (instead of `no-store`); a POST gets 405;
  more than 120 a minute from one IP gets 429 (`RateLimit`; the address
  from `CF-Connecting-IP` / `X-Forwarded-For` behind Caddy). Cookie
  answers keep `no-store`. Both keep the v5.44 frame headers.
- Names (#359 "Names"): the current display name; `member` 0 → "Guest";
  a shadowed player (`times.hidden`) or one in `public-hidden.txt` →
  "Player"; both with `pid` null (no link). In `me/matches` your own name
  is your real one.
- `track_name`: from the OMP schedule's race names (`(file)` part cut);
  since CC v7.26 (#1302), for an id the schedule doesn't name (a race
  without `"name"`, a track no longer in the schedule, a room or selector
  race elsewhere), from `tables/track-names.csv` (`--clubs-track-names`,
  missing: the repo's table; `off`: schedule names only), named as clubs
  name them: "Red Bull Ring GP (morning)". The schedule's name wins. The
  start log says how many names were read and lists any schedule track
  still unnamed (`track names: track N: no name, the site shows Track N`).
  An id in neither is `null` and the site shows "Track N". The same names
  serve `/live`, replays, `/prr/api/rooms`, the ROOMS panel and room
  popups. `car_name`: from
  `--cars` (`car-index.csv`), else `null`.
- `before` is a record id; an unknown one gives an empty page.

**Site** (`tools/prr_site/index.html`): tabs Results (list, More → race
detail with car, time, gap to the winner, DNF/Left, "Unranked"), Players
(search → player page, More), My races (login; link to your public page)
and Friends (login). Addresses `#results`, `#match/<id>`, `#players`,
`#player/<pid>`, `#me`, `#friends`. The API path is absolute,
`/prr/api/…` (since 2026-11-06; relative `api/…` before): the page is live
as devel's Jekyll page `https://site.example.org/dashboard/`, and the
login cookie (`Path=/prr/`) only reaches `/prr/…`, so the API stays there
wherever the page is ([prr3-site.md](../prr3-site.md)). The footer says
results and names are public and how to ask for removal. v5.79 (#263):
a ranked race shows a Rating column (after and change) in race detail and
"Rating ±N" on player pages; the Top 10 gets a Rating tab (§5g).

**MP status file** (`rr3_mp_server.py` v0.28, #374, #542; untested):

- `--status-file FILE` (default `data/mp-status.json` next to the
  script; only the game port's `Server` gets it). `tick()` writes it at
  its first call and then every `STATUS_S` (10 s), after the race starts
  of that tick: its folder is made if missing, `json.dump` to `FILE.tmp`,
  then `os.replace` (a reader
  never sees half a file). A write error prints `could not write …`
  and the server goes on.
- `open_rooms()`: the rooms still filling (`self.rooms`), the private
  rooms not locked (`self.private`) and every `c.room` of a connected
  phone (locked and started rooms are in neither dict), kept if `live()`
  (connected, not gone) is not empty.
- `join()` now sets `room.created` (monotonic) on a new public or
  selector room; private rooms had it already (v0.24). `seconds` =
  `int(now - created)`.
- Entry: `state` (`started` if `room.started`, `locked` if `room.lobby`,
  else `filling`), `private` (`room.private` or event < 0), `league`,
  `players` = `len(live())`, `max` (`room.size` for an invite room, else
  `--max-players`), `seconds`, `members`. List sorted oldest first.
- `members`: for each live phone in join order, `c.member` if it is set,
  `0 <= id < UID_NO_MEMBER` and not already listed: the roster's rule
  (`player()`), so the list is never longer than the room and no id
  appears twice.
- Counts: `rooms` = entries, `in_rooms` = sum of `players`, `searching` =
  phones with a held join (36 waiting for 29) + `players` of `filling`
  rooms. Top level also has `version` and `updated` (unix seconds).
- Test: `tools/tests/rr3_mp_server_test.py` `check_status`.

**Live status** (v5.68, #522; no MP change, no new flag; v5.71 adds
lobby rooms, names, `/prr/api/top` and `/prr/api/status`, #542, #374;
untested):

- **Last seen:** `answer_for` (every game sync that passed the blocklist,
  build and attestation gates and the new-player cap) calls
  `LIVE_SEEN[0].seen(member, key, now)`: `{member id: unix time}` in
  memory (`LiveSeen`), re-inserted on each request so the dict is oldest
  first. A request with no phone id (player key `unknown`, member
  `NO_MEMBER`) is not counted: all such phones share that key, and the IP
  is not used. A player key stands in only if a member id is missing.
  `/prr/api/…` site calls and `/time` don't count. **v5.69:** the handler
  also calls `seen(member, None, now)` for every request that names a
  member and isn't refused: `POST /prr/attest` (member of the proof's
  player key), `GET` / `PUT /save/<key>` (the slot's or restore's member,
  not blocked), `PUT /ghost/<key>` (the slot's member, not blocked), CC's
  asset downloads and the asset gate (`ASSET_GATE_PATH`, 204) by the
  `X-PRR-Att` token's member, and an ok `/prr/api/att/check` (the token's
  member, asked by another server). No token = member 0 = not counted.
  At most 20000 players kept
  (oldest forgotten). Not written to disk.
- **Online** = entries with `now - last < LIVE_ONLINE_S` (300 s); older
  ones are dropped when counted.
- **Rooms** = `OmpStore.open` matches with some car not null (a
  StartMatch was seen; a match opened by a FinishedMatch alone has every
  car null and is not listed), oldest first. `players` = number of
  starters (guests included); `minutes` = `floor((now - started) / 60)`.
  `racing` = sum of `players`. A room leaves when it is settled (every
  starter reported, first report + 120 s, or start + 600 s).
- **API** `GET /prr/api/live` (in `PUBLIC_RE`, no cookie, the same
  120-a-minute `RateLimit`, POST 405), headers `Cache-Control: max-age=15`,
  `X-Robots-Tag: noindex`:

      {"online": 5, "racing": 3,
       "rooms": [{"league": 2, "track": 24, "track_name": "Bathurst", "laps": 3,
                  "players": 3, "minutes": 2, "private": false},
                 {"private": true, "players": 2, "minutes": 1}],
       "window_s": 300}

  An invite (`private`) or Race Selector (`selector`) room has only
  `private`, `players`, `minutes`. No member ids, pids, match ids or
  timestamps (`minutes` is the stated exception: whole minutes since
  the start). v5.68 sent no names; **v5.71 (#542 D3) adds them**, below.
- **v5.71 (#542): lobby rooms, names, max.** New keys only, so a v5.68
  page still works:
  - Every racing room gets `"state": "racing"` and `"max"`: the `max` of
    the MP room sharing a member with it, else `null`.
  - A public racing room gets `"names"`: `card_names(members of the
    starters)`.
  - `"lobby"`: MP's rooms (`MpStatus`, `--mp-status`, default
    `data/mp-status.json`, re-read when its mtime/size changes, at most
    once a second; ignored when missing, not JSON, or `updated` older than
    `MP_STATUS_STALE_S` = 60 s) that are not `started`, have players, and
    share no member with a racing room (a room in both shows once, as
    racing). Oldest first: `{"state": "lobby", "private", "players",
    "max", "minutes" (= seconds // 60)}`, plus `"league"` and `"names"`
    when not private. A private room never gets `names` or `league`.
    Bad entries (missing keys, non-numbers) are skipped; at most
    `MP_ROOMS_MAX` (200) rooms; ids outside 1..0x7FFFFFFF are dropped.
  - `card_names(members, players)`: each member's `public_person` name;
    "Player" (hidden in `--public-hidden`, shadowed, or unknown) becomes
    `"Player N"`, N = its place in the card (1-based); member 0 =
    "Guest"; padded with "Guest" to `players` (MP leaves out players
    without a member id). Never member ids or pids. The site writes them
    with `textContent` only.
  - `"in_lobby"` = sum of the lobby rooms' `players`; `"rooms_open"` =
    racing rooms + lobby rooms.
- **`/prr/api/top` (v5.71, #542 D5):** `{"wins", "podiums", "races":
  [{"pos", "name", "value"}] (at most TOP_N = 10 each), "races_counted",
  "updated"}`. `OmpStore.count_top(rec, i)` runs in `index()`, so the
  counts are built from `--omp-results` at start and kept up to date on
  every settle; no work per request but the names. A record counts when
  has a valid finisher (`valid_finishers`, v5.82; v5.71-v5.81: 2+
  `finished` players). Each valid finisher with a member: races +1 (a
  solo finisher too); with 2+ valid finishers also place 1 = a win, 1-3
  = a podium, placed among the valid finishers. Per member and board `[value,
  record index when the value was reached]`; `top()` sorts by (value
  desc, that index asc), so in a tie whoever got there first ranks
  higher, and caches the result until the next counted record. Names as
  `card_names`: a hidden or shadowed player is `"Player N"` (N = their
  place) and keeps the rank. `updated` = the last counted race's settle
  time to the minute (`YYYY-MM-DDTHH:MMZ`). Headers `max-age=60`,
  noindex. All-time, one board for every league; the Rating tab comes
  from `/prr/api/ratings` and shows only once ratings are on (§5g).
- **`/prr/api/status` (v5.71, #374):** `{"online_5m", "online_1h",
  "players_today", "races_today", "rooms", "in_rooms", "searching",
  "since", "updated"}`. `LiveSeen` now keeps last-seen times for
  `LIVE_KEEP_S` (1 h) and counts the newest from the end of the dict;
  `online(now, window)` = 5 min by default, 1 h for `online_1h`.
  `players_today` = distinct players seen since 00:00 UTC (a set reset
  when the UTC day changes, at most `LIVE_KEYS_MAX`). `races_today` =
  `OmpStore.settled_on(today)`. `rooms`, `in_rooms`, `searching` come
  from MP's file, `null` when it is missing or stale. `since` = CC start,
  `updated` = now, both to the minute. Hidden and shadowed players are
  counted (counts show no one). Headers `max-age=30`, noindex.
  **v5.77:** adds `"registered"` = `len(Times.by_member)`, the number of
  member ids CC has given out (each phone or player key that ever got
  one; never reused, so it only grows), hidden and shadowed players
  included; a number only. Counted on each request (a dict length, no
  file read). The log line ends `registered N`. Named `registered`, not
  `members`: public answers never carry a `members` key (it would be a
  list of ids).
- **Log:** the 15 s settle timer prints
  `[----] HH:MM:SS.mmm live: online N, racing M, rooms K, lobby L`
  (v5.71: `lobby`) about once a minute (`LIVE_LOG_S`), so the count can be
  compared with who is really on and idle phones dropping off can be
  seen.
- **Site:** the Results page's **Live** box (`loadLive()` in
  `tools/prr_site/index.html`): fetched on the Results page, every 30 s
  and when the page becomes visible; hidden on any error (an older CC
  answers 401 or 404).

### 5d. Leagues (`rr3_cc_server.py` v5.48, `rr3_mp_server.py` v0.23, issue #264)

No lib change: 14.0.1 reads only 10536's league-1 car list (field 4).
The CC server sends each member their own league's group there.

- **Schedule:** an event (or the file's defaults) may set `"leagues":
  [group1, group2, group3]` (car-group keys from `onlinemp.dat`, each
  checked at start like `cars`) and `"league_rewards": [r1, r2, r3]`.
  Without `leagues`, `cars` goes to every league (older files unchanged).
- **iPhones (v5.66):** `"ios_cars": group` or `"ios_leagues": [g1, g2,
  g3]` (event or file-wide) is the group an iPhone's 10536 gets instead
  (`ios_leagues` first, by the member's league). An iPhone is a sync with
  an IDFV (header type-1 entry) or a `PRR iNN-…` build label. iPhones get
  no asset update (v5.66), so they never have our `PRR_` groups: an event
  whose `cars` or a `leagues` entry starts with `PRR_` must set one of
  these, and neither may be a `PRR_` group (both refused at start). The
  10536 log line adds `; ios`.
- **10536:** for a request with a member id, the member's league is
  worked out (below) and written to `data/rr3-omp-leagues.json` as
  `served` (only when it changed); fields 4-6 = that league's group, field
  7 = its reward (field 38 = 1 when the reward is 0, as before). The log
  line says `league N`. No member id: league 1.
  Note (2026-11-06, PR #391): field 7 does not drive the payout; it comes
  from `onlinemp.dat`'s `event_reward_*` settings (analysis
  `online-multiplayer.md`, "OMP rewards: where they come from").
- **League file** (`--omp-leagues`): `{"<member>": {"pick": 0-3, "served":
  1-3, "at": unix time}}`. `pick` 0 or missing = automatic. A bad file is
  logged and read as empty (everyone league 1).
  v5.50: an admin `"force": 1-3` (edited by hand on the box, never by the
  API) puts that member in that league whatever their unlocks, for testing
  leagues 2/3 and our car groups (5e); CC reads the file again when it
  changes (at most once a second), so no restart; a bad edit keeps the
  last good copy. Remove the entry after the test.
- **Unlocks:** `unlocked = 1 + (races ≥ 10) + (races ≥ 20)`, races =
  `races_finished(member)` (5c: settled rooms the member finished
  together with at least one other finisher, v5.51). League = `pick` if 1 ≤ pick ≤ unlocked, else
  `unlocked`.
- **API:** `GET /prr/api/me/league`, `POST /prr/api/me/league {"league":
  n}` (cookie; POST with `X-PRR: 1`; 400 bad body, 409 locked or not 0-3).
- **Results:** an open match takes `league` = the `served` league of its
  lowest member id among the starters (1 without members); the settled
  record keeps it.
- **Game server** (`rr3_mp_server.py` v0.23, `--leagues`, default
  `data/rr3-omp-leagues.json`, read again when it changes; `--no-leagues`
  = v0.22's one room per event): rooms are keyed (kind, event, league),
  league = the member's `served`. League 1 for: no member id, an unknown
  member, a `served` outside 1-3, or a member id another connected phone
  already uses. A 36 that arrives before the phone's 29 is held up to 2 s
  (`JOIN_HOLD_S`) and placed when the 29 comes; after 2 s it goes to
  league 1 (logged). The v0.19 event ± 1 merge stays within one league;
  59 counts the player's own league's room.
- **Dashboard** (`tools/prr_site/index.html`, My races): the current
  league, the unlock counts, and a pick (Automatic / League 1-3, locked
  ones disabled with the races still needed).

### 5d-2. Car check in public rooms (`rr3_mp_server.py` v0.51, `rr3_cc_server.py` v6.88, issue #1271)

Research: [analysis/omp-wrong-league-cars.md](../../analysis/omp-wrong-league-cars.md).

**CC v6.88** (`omp_league_car_ids`, `omp_league_cars`, `OmpLeagueCarsFile`):
- `--omp-league-cars FILE` (default `data/rr3-omp-league-cars.json`,
  `off` = not written). Written `.tmp` then renamed, mode 0644, at start
  and on the 15 s settle timer, only when the content changes; log line
  `omp league cars: FILE written, leagues 1, 2, 3`.
- Content: `{"1": [car ids], "2": [...], "3": [...]}`, our numbering
  (1 = C), ids sorted.
- League n's list = `room_cars(cfg, n, t)` (the event's `leagues[n-1]`
  and `ios_leagues[n-1]` groups from `--omp-data`), plus the `ios_cars`
  group when the event has `ios_cars` and no `ios_leagues` (older iPhones
  get that one group in every league). Taken at t = now and t = now -
  1200 s (`OMP_LEAGUE_CARS_GRACE_S`) and joined: a phone's car list can be
  from a sync up to 20 min old (`docs/omp-league.md`, v3).
- A league is left out when either time has no list: no `leagues`, no
  `--omp-data` groups, or a group key (or `ios_cars`) not in them.
- Nothing CC answers changes.

**MP v0.51** (`LeagueCars`, `Server.public_car_refused`):
- `--league-cars FILE` (default `data/rr3-omp-league-cars.json`, read
  again when its mtime changes; `off` = no reader). Missing or bad file,
  or no list for a league: any car.
- **At the join (36)**, for an OMP event (`omp_event`), after the room
  league is known (`room_league`) and before a room is found: a lobby car
  (msg 4) not in the league's list gets 47 (`MSG_ROOM_UNAVAILABLE`) and no
  room. A phone still in a filling public room (a rematch) leaves it.
  Log: `OMP join from IP:PORT (member M, event E) refused: car C is not in
  league L's cars (a league X car)` (or `(in no league's cars)`).
- **A car after the join (4 in a filling public OMP room):** the same
  check; the phone leaves the room (`leave()`: the fill timer stops below
  `--min-players`, an empty room is deleted) and gets 47. Log: `OMP public
  room (league L, event E): member M taken out: …`.
- The phone sends 4 before 36 on one reliable sequence
  ([analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
  "Who joins a room"); a lost 4 resent after the 36 is caught by the
  second check.
- Not checked: no car (none sent, -1, or not in `--cars`), selector and
  detached rooms (non-OMP events), invite and custom rooms (their own
  checks), a locked room (roster sent). Merged leagues (#1212) are joined
  at lock, after each phone passed its own league's check.
- The phone is never moved to its car's league: CC's match league
  (`served` of the lowest member), pay, tracks (`omp_room_league`) and
  contact group (`omp_room_group`) all come from the served league (Tom,
  2026-12-01: refuse only).

Untested in game.

### 5e. Our car groups in `onlinemp.dat` (`tools/rr3_onlinemp.py` v2, issues #383, #1270)

`data/onlinemp.dat.nct` is RC4 (`rr3_nct.py`); decrypted (EA's file: md5
`2c1843fd…`, 18,395 bytes; encrypted `2ff21644…`) it is `RRCE`, u32 5, u32
group count (395), then per group u32 key length, key, u32 n, n u32 car
ids, then the settings block (from offset 17,349: u32 25 settings, e.g.
`league_b_race_unlock_count`).

`rr3_onlinemp.py apply IN OUT` keeps EA's 395 groups and the settings
block byte for byte and writes our groups (`tools/rr3-omp-groups.json`,
keys `PRR_…`, 1-20 cars from `tables/car-index.csv` (v2, #1270; v1:
2-20), no car twice) after
them, raising the count; `add` / `remove` change one of ours; an EA key is
refused. OUT is encrypted when IN was. With `PRR_L3_HYPERCAR` (559, 563,
567, 570, 605) the file grows by 43 bytes to 396 groups; with
`PRR_NASCAR_NEXTGEN` (524, 525, 526, 556, 557, 558) too, by 93 bytes to
397 groups; with `PRR_L1_MODERN_MUSCLE` (9, 273, 7; #705) too, by 40
bytes more to 398 groups (18,528 bytes; decrypted md5
`063c37ff94fa5d8b0da3c01b33efae08`, encrypted
`a981da2ddccebc3cc58eddce4dd15383`; removing that group gives the
2-group file `6d029be3…` back byte for byte). `rr3_cc_server.py
--omp-data` takes the decrypted copy, so a schedule naming our group
passes its start-up check.

With the twelve groups of `tools/rr3-omp-groups.json` after #1270 (the
six class groups `PRR_GT3_2018_19`, `PRR_GT4_2018_19`, `PRR_GTE_2016_18`,
`PRR_LMP2`, `PRR_LMDH`, `PRR_DPI_LMP2_2017_18` added after `PRR_LMP3`),
`apply` on EA's file gives 407 groups, 18,879 bytes: encrypted md5
`4310af6807684f258b5180e282a85b4e`, decrypted
`1e01daf8c9b50c9322773439bb749e97`. `PRR_LMP2` is one car (569): 4 + 8
key bytes + 4 + 4 = 20 bytes. A one-car group needs nothing else on the
server: `omp_groups()` reads any count, and `check_classes()` (v6.22)
accepts a class of one car (checked with this file, 2026-11-30).

`PRR_GT3_2018_22` (319, 321, 376, 377, 483; #1270 decision 5 update, Tom
2026-12-06) is group 13, after `PRR_DPI_LMP2_2017_18`: 4 + 15 key bytes +
4 + 5 × 4 = 43 bytes. `apply` on EA's file gives 408 groups, 18,922 bytes:
encrypted md5 `b0b102c9af2da24fd549d60a49a089c0`, decrypted
`def34519e5ad5163a405bcf648775db8` (2026-12-06). It is the GT3 class from
now on; `PRR_GT3_2018_19` (seven cars, shipped 2026-12-01) stays in the
file, so phones keep it and a club championship saved with it still
finds it in CC's `--omp-data`. Removing it later is a separate change.
Its stock PR spread is 1.65, over the 0.5 rule; the exception rests on
AI lap times (`docs/ai-bench.md`). Clubs `rr3_clubs.py` v1.3 listed it as
needing staff approval, as `PRR_LMDH` (1.18); v1.4 (no staff approval)
lets clubs use it once shipped, its spread shown as a reference.

Delivery: the encrypted file goes into the box's asset set
(`assets/data/onlinemp.dat.nct`, or first the tester set
`test/data/`, `docs/server-box.md`). **Tested 2026-11-06** (#383, CC
v5.50, tester set `cc29b10d…`, members 1000/1001 forced to league 3, this
week's league 3 = `PRR_L3_HYPERCAR`): the A32 downloaded the list and the
18.2 MB pack; after a full game restart the OMP card showed the five
prototypes, so the game loads an `onlinemp.dat` from an asset update (at
start; a reload in the same session was not seen) and a `PRR_` key works.
The two phones then raced match 586176931 (Spa, 3 laps, league 3) in
cars 605 and 570.

**Test 3, 2026-11-08 (#383): a phone without the group crashes.** With the
current week naming `PRR_NASCAR_NEXTGEN` (all three leagues, track 94, 5
laps; CC v5.58, `--omp-data onlinemp-prr-nascar.dat`), the A32 (1001, b52)
got the new asset update at 18:14:08 UTC (`837355417b2ae45190af51bd0f26c1f2`),
wrote `.depot/data/onlinemp.dat.nct` (18,488 B, `59fae661…`) at 18:14:10,
and crashed on touching the OMP card at 18:14:46 in the same session:
SIGSEGV, null pointer, backtrace `0xaa2d84 ← 0xaa30dc ← 0xaa43b8 ←
0x10bda9c`. The game reads `onlinemp.dat` at start only, so the session
still had the old file; the week's group gave no cars, the card's car
(`widget+0x3a0`) stayed NULL (`x22 = 0`) and 0xaa2bdc reads its
description at 0xaa2d84 without a check. Not missing car data: the A32
has all six NASCAR `.bin.nct` files. The week was rolled back the same
evening (`docs/server-box.md`). Rule: a week names a `PRR_` group no
earlier than a week after the file is in `assets/data/`.

### 5f. Pending matches 10785 (`rr3_cc_server.py` v5.52)

The phone keeps a list of match ids (`omp+0x6a8`): one is added when a
match starts (0xf77fbc) and erased when its FinishedMatch result is
processed (0xf7b4c8). While the list isn't empty it sends 10785
(`SyncPendingMatches`, 0xf755e4): u32 n, then n u32 ids. The reply
(reader 0xf840b8) is u32 n, then the ids to erase. Up to v5.51 nothing
answered it, so an id whose result the phone never processed (after a
quit) stayed for good. **v5.52** answers with every id the
request lists (at most 64), so the list empties; the log line says `OMP
PendingMatches: N dropped (ids)`. Only with `--omp`. **Confirmed
2026-11-06** on the A15: its first 10785 listed 16 ids, Unix times from
2026-10-21 to 2026-10-25 (the races before v5.19 answered FinishedMatch;
the id is a time, not our match id); after a restart the card showed
CURRENT RATING / REWARD instead of **RATING PENDING**, so a non-empty
list is what shows it. 10548 (MemberStatus)
stays unanswered: its reply reader reads nothing and every caller's
callback is empty. Research: `analysis/online-multiplayer.md`
"MemberStatus 10548 and pending matches 10785".

### 5g. Ratings (`rr3_cc_server.py` v5.79, issue #263)

Spec: #263 (body + Tom's decisions of 2026-11-09), #258 A2–A8, #359 d12.
**Untested in game.**

**Switch.** `--ratings off|shadow|on` (default `off`) and
`--ratings-start YYYY-MM-DD`.

| Mode | Room snapshot | Settle | Files written | FinishedMatch rating | `/prr/api/ratings` |
|---|---|---|---|---|---|
| `off` | none | not rated | none | 1000 / 1000 | `{"ranked": false, "starts"}` |
| `shadow` | shadow table | rated into the shadow table | `--ratings-shadow-file` + its `.jsonl` | 1000 / 1000 | `{"ranked": false, "starts"}` (shadow numbers never served) |
| `on` | real table | rated into the real table; record `ranked` + `rating_before/after` | `--ratings-file` | stored rating / same (change 0) | the table |

- **Start by date (Tom, decision 5):** with `shadow` and
  `--ratings-start`, the mode in force is `on` from **00:00 UTC** that
  day (`OmpRatings.mode_at`), no restart. The 15 s settle timer logs
  `ratings: now on (--ratings-start …)` once. `on` given directly is on at
  once; `off` ignores the date (only shown).
- **The real table starts empty**, so everyone is at 1000 at their first
  ranked room; the shadow files are kept for analysis and never read in
  `on`. Once on, the real file is never reset (A4).
- **A room is rated in the mode it opened in** (the snapshot's `mode`): a
  room that opened in shadow and settles after the start date stays
  unranked (shadow-rated). Rooms opened before v5.79 have no snapshot and
  are never rated. With `--ratings off` at settle nothing is rated.

**Snapshot (A8).** When a room opens (its first StartMatch, or its first
report when no StartMatch was seen) the open match gets
`"rating": {"mode", "ratings": {"<member>": rating}}` from the table of
the mode in force (new player 1000). Saved with the open match, so it
survives a restart. Invite (`private`) and Race Selector (`selector`)
rooms get none (decision 6).

**Rating step** (`rating_changes`, inside `OmpStore.settle`, before the
record is appended, under the server lock). From the record's rows
(`status`, `position`) and the snapshot:

- **v6.69 (#1177, Tom 2026-11-27, option A).** Replaces v6.24's R3
  (finishers rated among themselves only) and the quitter formula below.
  One multiplayer Elo over every **starter** (no-shows left out): the
  finishers ordered by `position`, every non-finisher (`left` or `dnf`)
  last, below all finishers.
  `change_i = round(32 / (S − 1) × Σ_j (S_ij − E_ij))`, S = the starters,
  the sum over every other starter except that **two non-finishers are
  not rated against each other** (so a non-finisher never gains, whatever
  the ratings). Kept: the quorum (without it, or with a lone finisher, the
  finishers don't change; the non-finishers lose as above), R2 (a forfeit
  winner never gains), no-shows not rated (#891), K 32, floor 100.
  Why (Laguna Seca 2026-11-27, 4 starters, 2 finished, ratings
  1030 / 1016 / 984 / 992): v6.68 gave +15 / **−15** / −14 / −15, so 2nd
  lost like a quitter; v6.69 gives +15 / +5 / −9 / −10. Equal ratings:
  4 starters, 2 finish +16 / +5 / −11 / −11; 3 starters, 1 quits
  +16 / 0 / −16; 1 of 3 finishes (no quorum) quitters −8 each (v6.68:
  −16). Rooms settled before the deploy are not re-rated; the stored
  ratings are kept. **Forfeit win that counts** (Tom 2026-11-27): with
  one finisher, 3+ starters and a non-finisher whose `laps_ms` (from
  `OmpLaps.join`, before the rating step) holds at least
  `FORFEIT_WIN_LAPS` = 2 laps, the finisher is rated like any finisher,
  quorum or not (1 of 3 equal: +16 / −8 / −8). Fewer laps, a 1v1, or no
  lap data (guest, `--mp-laps` off): R2 as before. `omp_forfeit` (Top 10
  wins, no time shown) is unchanged. Tests: `rating_math_checks` in
  `tools/tests/rr3_cc_results_test.py`.
- **v6.24 (#765 R1–R3, Tom 2026-11-17).** Replaces the 2026-11-09
  decisions 2–3 (only `left` lost; a `dnf` lost nothing; finishers beat
  the quitters in a quorum room).
  - **Quitters (R1):** every non-finisher (`left`, or `dnf`: an
    unreported or dropped phone, status 3, or v5.51's time rule) loses to
    every finisher: `change = round(32 / F × Σ_finishers (0 − E_ij))`,
    F = the finishers. Quitters are not rated against each other. No
    finisher = nothing rated. Equal ratings: −16 whatever F.
  - **Finishers (R3):** with a **quorum** they are rated among themselves
    only, by `position`, with `n − 1 = F − 1`. Without a quorum they don't
    change. Quorum since **v6.28** (Tom, 2026-11-17: "half rounded up"):
    `2 × F ≥ starters`, i.e. F ≥ ⌈starters / 2⌉ (1 of 2, 2 of 4, 3 of 6
    rated; odd rooms unchanged). v5.79–v6.27 (A3): F > starters / 2. Rooms
    settled before the v6.28 deploy are not re-rated (Tom). So nobody gains
    because someone quit, and a **forfeit winner** (the only finisher)
    never gains (R2, pinned by `tools/tests/rr3_cc_results_test.py`).
  - **Not yet (R4/R5):** the 1v1 half loss before the remaining player's
    first lap and the forfeit races-finished credit need MP to write
    msg 15 / 35 lines with a time to `--laps-file`. Until then the full
    loss applies (fail toward the penalty, as R1 says).
  - **#870 (fixed in MP v0.36, §5j):** with MP v0.34–v0.35 the remaining
    players never saw the race end and quit by hand. Their own reports
    then said `left`, the room had no finisher and nothing was rated.
- Example (equal ratings, v6.24–v6.68): a 1v1 quit: winner 0, quitter −16; 3 starters,
  one quits: +16 / −16 for the finishers, −16 for the quitter (v6.69: +16 / 0 / −16).
- **Formula (A2, iRating-style multiplayer Elo):** for each pair,
  `E_ij = 1 / (1 + 10^((R_j − R_i)/400))`, `S_ij` = 1 / 0.5 / 0 (ahead /
  tied / behind); `change_i = round(32 / (n − 1) × Σ_j (S_ij − E_ij))`,
  rounded half away from zero. R = the snapshot (a guest or a member
  missing from it = 1000). New rating = **current stored** rating +
  change, **at least 100**. Guests count as opponents but are never
  stored. Examples: 2 equal players ±16; 3 equal +16 / 0 / −16; 1000
  beating 1200 +24 / −24.
- Each rated member: `races` + 1, `finished` + 1 if they finished,
  `updated` = settle time.
- **`on`:** the record gets `rating_before` / `rating_after` for the
  rated rows and `ranked` = true when any row was rated (v6.24; v5.79:
  the quorum), so a quitter's loss shows on the site and a forfeit
  winner's row shows no change; the log line ends
  `rated: <member> <before>-><after>, …` (`rated, quitters only` without
  a quorum). **`shadow`:** the record stays unranked; the log says
  `rated (shadow)` and one line goes to the room log.
- Multiclass (#327) is postponed: one rating whatever the car.

**Files** (written to `.tmp`, then renamed, so a copy taken at any time
is whole; one global rating, decision 1):

| File | Option | Content |
|---|---|---|
| `data/rr3-omp-ratings.json` | `--ratings-file` | `{"version": 1, "mode": "on", "updated", "players": {"<member>": {"rating", "races", "finished", "updated"}}}`; written in `on` only |
| `data/rr3-omp-ratings-shadow.json` | `--ratings-shadow-file` | the same shape, `"mode": "shadow"` |
| `data/rr3-omp-ratings-shadow.jsonl` | (the shadow file's name, `.jsonl`) | one line per shadow-rated room: `{"id", "settled", "n", "quorum", "players": [{"member", "before", "after", "change"}]}` |

The ratings can also be rebuilt from `rr3-omp-results.jsonl`
(`rating_before/after` per ranked row).

**Shadow week check:** `python3 rr3_cc_server.py --ratings-report
data/rr3-omp-ratings-shadow.json` (add the usual `--answer` options for
names) prints the top and bottom 10 and the 10 largest swings from the
`.jsonl`, then exits.

**Public `/prr/api/ratings?limit=&offset=`** (no cookie, `PUBLIC_RE`,
same per-IP limit, `max-age=60`, noindex): while not on
`{"ranked": false, "starts": "YYYY-MM-DD" or null}`; on
`{"ranked": true, "starts", "players": [{"pos", "name", "pid", "rating",
"races", "finished"}], "total", "next"}` (limit 50 by default, 100 at
most; `next` = the next offset or null). Best first: rating, then more
races, then the lower member id. Hidden or shadowed players are
"Player" with no pid and keep their place. No member ids.

**v6.25 (#263, Tom 2026-11-17): the ratings board.**
- `player/<pid>/matches` and `me/matches` add `rating`, `rating_pos` and
  `rating_total` (`rating_place`): the player's current rating and place
  on the same board `/prr/api/ratings` lists (banned players left out,
  hidden ones keep their place). A member not rated yet gets `null` /
  `null`; while ratings are not on, the keys are left out.
- Site: a **Ratings** page (`#ratings`, nav tab): position, driver (linked
  to the player page), rating, races, finished; 50 a page with More;
  "Ratings start <date>." while not on. Under the Top 10, "Full ratings"
  links to it, and an empty Rating tab says "No rated races yet.".
  Player pages and My races show "Rating N (#pos of M)" or "Not rated
  yet".
- Ratings stay one global table with no reset (A4); one rated race is
  enough to be listed (Tom gave no minimum).

**Site** (`tools/prr_site/index.html`): the Top 10 box asks
`/prr/api/ratings?limit=10`; `ranked: true` adds a **Rating** tab
(#542 D5), `ranked: false` shows "Ratings start soon.". Race detail adds
a Rating column (after, change) for ranked races; player pages show
"Rating ±N".

**The OMP card (v6.26, #263 item B; untested in game).** The card's
CURRENT RATING is 0xf7c078: the local member's rating row of the match
copy `omp+0x3f0`, else `omp+0x1ac`. The game zeroes `omp+0x1ac` at every
start (constructor 0xf723bc), never saves it, and only the FinishedMatch
reply sets it, so a restarted phone showed 0
(`analysis/online-multiplayer.md` "The OMP card's CURRENT RATING"). With
the mode `on` (off and shadow: both answered as before):

- **OMP tournament leaderboard** (10477 with word 0 = 2, asked by the
  card, `omp_board_rows`): the `on` table best first, rows in the Time
  Trial shape (`s1` name as on the TT boards, `i18` member id, `i84` rank
  from 0, **`i88` rating**, no car, time 0.0), at most `LB_ROWS` + the
  asker's own. Players hidden from the asker (shadowed, banned, testers)
  are left out, never the asker. Header A = the asker's row; an unrated
  asker gets one at the end with 1000 (not stored). The card's callback
  (0xa9d000) shows that row's `i88` as CURRENT RATING when `i84` ≠ -1.
  The log adds `(OMP ratings)` to the board note.
- **StartMatch rows** (`start_match_ratings`): field 9 = n, then per
  starter in request order u32 player value, u32 stored rating (guest or
  unrated 1000), u32 0. Not for Race Selector rooms. The phone puts the
  rating in both rating columns of its match copy, so the card and the
  player rows show it from the race's start to the next matchmaking. The
  StartMatch log line ends `ratings <value> <rating>, …`.

Limits: other card redraws read the getter again (between races
`omp+0x1ac`), so after a restart the card can drop back to 0 until the
leaderboard is fetched again. That 10477 word 0 = 2 is the card's board
is from the log, not traced in the widget. The FinishedMatch reply is
unchanged: stored rating, change 0, so after a race the card is still
one race behind until the leaderboard or the next StartMatch.

**Not known yet:** whether the results screen shows a rating the phone
gets in the reply's before / after the way it shows 1000 / 1000 (#259).

**No-shows (`rr3_cc_server.py` v6.30, issue #891).** MP v0.37 writes a
`--laps-file` line `{"msg": "noshow", "why", "member", "slot", "t",
"launch" (null before the 61), "members"}` for each phone it dropped
from the grid. CC:
- `OmpLaps.noshows(m, players)`: the members with such a line in the
  match's lap room (`find()`, which now also takes a room with no launch
  yet, by its first line's `t`, `first_t`).
- `settle()`: before the sort, those players get status `noshow`
  (`OMP_NOSHOW`), no time, sorted after the other non-finishers. The log
  says `noshow (never loaded, dropped by MP)`. The phones' own reports
  (left, from MP's 15) are overridden.
- `rating_changes()`: `n` (the quorum's starters) leaves out no-shows,
  and they are not rated.
- `omp_starters(rec)` (rows without no-shows) is used by `omp_forfeit()`,
  by `valid_finishers()`'s 2-starter minimum, by `disputes()`'s forfeit
  check and by the API's `starters`.
- Site: status `noshow` = "Did not start" (`index.html`, `replay.html`).

Without a noshow line (a guest, or `--mp-laps` off) the player keeps
the phones' status (left: the quitter rule). Tests:
`tools/tests/rr3_cc_results_test.py` (`rating_math_checks`) and
`tools/tests/rr3_cc_omp_laps_test.py` (`noshow_checks`).

### 5h. No waiting at race end (`rr3_mp_server.py` v0.30, issue #359)

**The wait (develified lib, static; analysis/online-multiplayer.md "Race
end: what the finisher waits for"):** the race-end screen update
0xf36894, while nothing is sent yet (`[screen+0x2a4]` 0), calls 0x12ea148
on the network session `[[game]+0x54c0]+0x188`. False: it shows
`GAMETEXT_OMP_WAITING_FOR_OPPONENTS` and sends nothing. True: it shows
`GAMETEXT_OMP_SYNCING_RESULTS`, builds the phone's result (0xf7d894) and
sends FinishedMatch 10532 (0xf7a5d8; up to 10 tries), then waits for CC's
reply (§5b). 0x12ea148 is true when the session byte `+0x124` is set, or
when every roster slot (43 × 0x308 from `+0x158`, used ones only) has
`+0x7c` (finished), `+0x7d` (left), `+0x7e` (disconnected) or `+0x74`.

**The message:** the parser 0xbafca0, case 14 (0xbaff50), reads u32 slot,
u32 race time ms, u32 best lap ms; finds the slot by the forward address
(0x12e8428), else by the payload slot (0x12e6524); sets `+0x7c` = 1,
`+0xb4` = time, `+0xb8` = best. No check of the values.

**What MP v0.30 sends (`Server.finish_release`):** after relaying a 14
from phone X whose time is not 0 or 0xFFFFFFFF (a real finish; a quitter
sends 15, then 14 with time 0), MP sends X alone, for every slot i of the
room that is not X, has sent no real 14 and no 15 (`room.done`) and is not
gone: a reliable 55 = `37` + `10.0.0.(i+1):60001` + `0e` + u32 i + u32
0xFFFFFFFF + u32 0xFFFFFFFF. Logged once per finish: `OMP race end: slot
N (...) finished; sent it slot(s) ... as finished with no time (still
racing), v0.30`. `--no-finish-release` (Server `release=False`) sends
nothing extra.

**Effect, by reading (untested in game):**
- X's wait ends; X's 10532 lists those players with status 1 and time
  0xFFFFFFFF. CC (`omp_row_status`) reads that as no time (dnf); its reply
  (`omp_reply_cell`) sends status 0 and no time, which the results screen
  draws as an empty time cell, not DNF (§5b status codes).
- At settle each player's own report wins (`OmpStore.resolve`), so a
  player who finishes later gets their own place and time; one who never
  reports is dnf, as before. X's report has a finished row, so the CC
  v5.82 timer (5 min) starts; the cap is unchanged.
- The other phones get only X's real 14, as before. MP still relays every
  real 14 and 15 to everyone.

### 5i. Selector rooms detached from OMP (`rr3_mp_server.py` v0.32, `rr3_cc_server.py` v5.98, issue #689)

Summary: [../multiplayer.md](../multiplayer.md) "Selector rooms detached
from OMP". Design and decisions: #689.

**MP v0.32.**
- `omp_event(e)`: `0 <= e < 10000 and e % 100 in (0, 1)`, the shape of
  `([omp+0x4c8] % 10) × 1000 + env × 100 + part` with part 0 or 1
  (v0.45, #1198: 0..3, section 5i-2).
- `Room.detached` (property): `not private and not omp_event(event)`.
  Invite rooms (event 0, `private`) never are.
- `room_league()`: `SELECTOR_LEAGUE` (0) for a non-OMP event (v0.26: only
  for a negative one).
- `find_room()`: exact key only for a non-OMP event, so no ±1 merge.
- The 59 path compares events exactly for a non-OMP event.
- `lock()`: `save_selector()` for every detached room (v0.26: event < 0).
  `save_selector()` writes every room. When `selector_choice()` gives
  None, the entry is `{"members", "track": null, "laps": null, "event",
  "created", "isolated": true}`.
- `open_rooms()` drops detached rooms, so `status()` lists and counts none.
  `searching` counts only held joins (waiting for a member id) with an OMP
  event.
- `record_lap()` returns at once for a detached room: no `--laps-file`
  row.
- `lock()` of an OMP (not detached) public room calls `drop_selector()`:
  `--selector-rooms` entries that share a member with the room are
  removed and the file is rewritten (`write_selector()`). CC matches
  selector rooms by member set, so this keeps those players' OMP race
  from being taken for a selector one.

**CC v5.98.**
- `OmpSelectorRooms.room_for()` also takes an entry with `"isolated":
  true` and null track and laps, and gives `(None, None)`. `max()` now
  compares the creation time only.
- `start_match_reply()`: when `room_for()` is not None, the reply is
  built as before:
  - a v2 room gets its track and laps, an isolated room the rotation's;
  - the match id comes from the week, the rotation slot and the values.

  But `OmpStore.started()` is not called. `SELECTOR_MATCHES[0].put()`
  keeps `(match, track, laps, started)` in memory under `OmpStore.key(week,
  ids)` for `MATCH_KEEP_S`. The log line says `Race Selector P2P room
  (MP)` or `detached room (MP, not an OMP event)` and `not stored (#689)`.
  - StartMatch looks the room up with `within = SELECTOR_START_S` (600 s
    after the lock; `SELECTOR_ROOM_S`, 30 min, for FinishedMatch).
  - An OMP StartMatch drops the same key from `SELECTOR_MATCHES`.
- `finished_match_reply()`: a roster in `SELECTOR_MATCHES`, or (when
  `OmpStore.known()` has no match for it, e.g. after a restart) one that
  `room_for()` finds, is answered with the remembered match, track and
  laps (else the current race, as for an unknown match).
  `OmpStore.report()` is not called (`Race Selector room: not stored
  (#689)`).
- `OmpStore.load()`: a results line with `"selector": true` goes to
  `hidden_ids` instead of the indexes, so it is not in `records`,
  `by_id`, `by_member`, `by_day` or the Top 10. `free_id()` skips those
  ids. The file is not rewritten.
- `OmpStore.settle()`: an open match with `"selector"` (opened before
  v5.98) is dropped, with no record and no rating.
- `live_answer()` skips open matches with `"selector"`.
- `mp_rooms()` skips entries with `private` true and `league` 0 (MP
  v0.26–v0.31's selector rooms), for the Live box and `in_room`.

**Tests:** `tools/tests/rr3_mp_server_test.py` (`check_detached`, and the
v0.19 merge and v0.28 status checks updated);
`tools/tests/rr3_cc_selector_p2p_test.py`;
`tools/tests/rr3_cc_results_test.py` (Live box, ratings).

**Untested:** that the game accepts a FinishedMatch answer for a match CC
never opened (the reply has the same shape and match id as before).

### 5i-2. League B and C events (`rr3_mp_server.py` v0.45, `rr3_cc_server.py` v6.72, issue #1198)

Summary: [../multiplayer.md](../multiplayer.md) "League B and C races
were filed as selector rooms".

- **The event's part.** Matchmaking builds the event as
  `([omp+0x4c8] % 10) × 1000 + env × 100 + [mp+0x120]` (builders
  0xf761a0 and 0xf766ac; [selector-p2p-details.md](selector-p2p-details.md)
  step 3). `[mp+0x120]` is copied from every StartMatch reply's field 4
  ([analysis/omp-card-leagues.md](../../analysis/omp-card-leagues.md)).
  - Before CC v6.33 field 4 was 0; since then it is `lib_league(member)`:
    3 for our league 1 (C), 2 for B, 1 for A.
  - `omp-league@v1+` writes the 10536 field 32 league there at Race Now.
- **Before (MP v0.32–v0.44):** `omp_event()` was `e % 100 in (0, 1)`.
  - `8003` (race slot 8, C) and `xx02` (B) were detached: an exact room,
    league 0, in `--selector-rooms` with `"isolated": true`.
  - CC v5.98+ answered the StartMatch as `detached room (MP, not an OMP
    event)` and put it into `SELECTOR_MATCHES`. FinishedMatch then logged
    `(Race Selector room, its StartMatch …)` and `not stored (#689)`.
- **MP v0.45:**
  - `OMP_EVENT_PARTS = range(4)`; `omp_event(e)` = `0 <= e < 10000 and
    e % 100 in OMP_EVENT_PARTS`; `omp_base(e)` = `e - e % 100`.
  - `find_room()`: exact key, else the open rooms
    `(kind, omp_base(e) + p, league)` for p 0..3 other than e, the fullest
    first (v0.19–v0.44: e − 1 and e + 1).
  - The 59 path treats the phone's room as near when both events are OMP
    and have the same `omp_base()`.
- **CC v6.72:** `omp_league_event(e)` (same rule, int only).
  `OmpSelectorRooms.room_for()` skips an entry with `"isolated": true`,
  null track and laps, and `omp_league_event(event)`. Such a StartMatch
  opens an OMP match and its reports are stored.
- **Tests:** `tools/tests/rr3_mp_server_test.py` (`check_detached`: parts
  0–3 are OMP, 5004/5005 are detached; the #280 check: 5003 merges into
  5000's room, 8003 and 8001 meet, 9001 doesn't);
  `tools/tests/rr3_cc_selector_p2p_test.py` (old MP's isolated 8003/8002
  entries skipped, the race stored).
- **Untested:** in game. The b55 cost is as in the summary.

**Recount (`tools/rr3_omp_recount.py` v1.0).** Run it with the box's CC
Python (it imports `rr3_cc_server`):

    venv/bin/python3 rr3_omp_recount.py --results data/rr3-omp-results.jsonl \
        --leagues data/rr3-omp-leagues.json \
        --mp-log ~/logs-archive/mp.log.20261115-0606.gz \
        --mp-log ~/logs-archive/mp.log.20261125-2002.gz --mp-log mp.log \
        ~/logs-archive/cc.log.*.gz cc.log

- **Lines read** (by substring, so glued lines count, #1149):
  - `OMP StartMatch: match M, N players V, …, track T, laps L; detached
    room (MP, not an OMP event); time S,`: one room per match id; the
    room's other phones are skipped.
  - `OMP FinishedMatch: match M, … (Race Selector room, its StartMatch);
    from slot k = V; rows; Race Selector room: not stored`: the rows
    `V: place (status C, ms ms, flag F` are the request's own, as CC got
    them. A row set that isn't the StartMatch's roster is skipped.
  - `OMP selector room (event E, …) locked with … members …` (MP): a
    room is recounted only when its members (guests left out) equal a
    lock whose E is `omp_league_event(E)`.
- **Replay:**
  - `OmpStore.started(0, [(V, None)…], M, T, L, S)`.
  - Each report goes to `OmpStore.report(0, rows, M, T, L, now, V,
    member)` with now = S + the slowest finished time + 20 s, so the O3
    timing check (#606) sees a plausible report time.
  - Rooms not settled by "all" are settled at S + `settle_cap(L)` as
    CC's timer would.
  - Ratings: a fresh `OmpRatings()` (off), so no record is rated.
  - League: `--leagues`' served league now (not at race time).
  - Ids: `free_id()` against the loaded `--results`, so no id is used
    twice.
- **Output:** each new record gets `"recount": 1198` and `"week": null`.
  The dry run prints the counts and the first and last start time.
  `--write OUT` refuses an existing file. Appending OUT to
  `--omp-results` with CC stopped is the deploy coordinator's step.
- **Tests:** `tools/tests/rr3_omp_recount_test.py` (log lines made by CC
  and MP themselves).

### 5j. Nothing relayed after a player leaves (`rr3_mp_server.py` v0.34, issue #774)

**What a quitting phone sends** (replay `20261115-132721-631`, match
1083775405, Bathurst 3 laps; times in ms after the start lights; slot 0
= the quitter, slot 1 = the leader):

| t | from slot 0 |
|---|---|
| 185 002–188 330 | 12 positions, the car slows to 0 km/h at node 258, (-3192, 4937) |
| 188 763 | 15 left |
| 188 765 | 14: u32 slot 0, race ms 188 749 (the time so far), best 137 613 |
| 188 954–189 818 | 12 positions, still at node 258 (≤ 25 km/h) |
| 190 010–190 749 | 12 positions at (4303, 7702), node 391, 0 km/h: the leader's spot (slot 1 at node 390–392 at t 189 072–189 280) |

The leader's own quit (slot 1, t 229 334) shows 15, then 14 (race ms
229 235) a millisecond later. Its last position comes at 229 344, with no
jump (it was the leader). Tom's 2026-10-22 log had the 14 with time 0
instead. Either way it is not a finish.

**What MP v0.34 does (`Server.relay`):** after relaying a 15 from phone
X (to everyone, recorded as before), MP adds X to `room.left`. Every
later race message from X (12, 14, 15, 35, 54, 57) is dropped before the
relay checks:
- not relayed;
- not written to `--laps-file` (`record_lap`) or the replay (`Replays.record`);
- no `finish_release` (§5h).

Logged once per phone: `not relayed: msg N from ADDR (slot S) after it
left; nothing more from it is relayed or recorded (v0.34, #774)`.
- A 35 (disconnected), even one naming the sender's own slot, does not
  add to `room.left`. A dropped phone sends nothing more anyway, and a
  phone that names itself in a 35 and races on (never seen) must not
  freeze for the others.
- `--relay-after-leave` (Server `drop_left=False`) relays and records
  everything, as v0.33.
- Test: `tools/tests/rr3_mp_server_test.py` `check_after_leave` (the
  quitter's 14 and the jump position from the replay above) and
  `check_finish_release` (the quitter's 14 is no longer relayed).

**Effect, by reading (untested in game):** the other phones keep the
quitter's car where its last position before the 15 put it. CC is
unchanged: results come from FinishedMatch (status 2 = `left`). Replays
recorded from v0.34 end each quitter at the 15. Older replays still show
the jump.

**Wrong assumption, fixed in v0.36 (#870):** v0.34's note said "the 15
alone marks it left" for the race-end wait (§5h). In game (Tom,
2026-11-16) the others kept driving after the race should have ended once
someone had quit: the 15 alone does not end their wait (what a received
15 sets was never traced). Up to v0.33 the quitter's own 14 (sent 2 ms
after its 15) set `+0x7c` on the other phones; v0.34 dropped it.

**MP v0.36 (`Server.quit_release`):** right after relaying a quitter's
15, MP sends every other live phone a reliable 55 = `37` +
`10.0.0.(slot+1):60001` + `0e` + u32 slot + u32 0xFFFFFFFF + u32
0xFFFFFFFF (the §5h message, for the quitter's slot). Not sent when the
quitter had already finished (a real 14: its time on the others must
stay), not for a second 15, not with `--relay-after-leave` (its own 14 is
relayed then) or `--no-finish-release`. Not recorded (replay, laps file).
Logged once per quitter: `OMP quit: slot N (...) left; sent the K other
phone(s) its slot as finished with no time (v0.36, #870)`. The others'
FinishedMatch still lists the quitter as left: 0xf7d894 takes `+0x7d`
(2) before `+0x7c` (1). Test: `tools/tests/rr3_mp_server_test.py`
`check_finish_release`, `check_after_leave`.

**Correction (2026-11-17, #891, `analysis/omp-grid-wait.md` §3):** the
race-end wait 0x12ea148 does accept `+0x7d`, and a relayed 15 sets it
(0xbaffb8 → 0xbade68). What v0.34 broke was the **forfeit end** in
0x10045b8: the last player's race ends at once only when every other slot
is `+0x7e`, or `+0x7c` short of the laps. `+0x7d` alone stops that walk.
v0.36's no-time 14 sets `+0x7c`, so the fix holds. A no-time 14 never
starts the 30 s finish timer (signed max of `+0xb4`, -1 < 1).

### 5l. Grid timeout (`rr3_mp_server.py` v0.37, issue #891)

Research: `analysis/omp-grid-wait.md` (develified lib, static).

**The waits.** A phone's countdown needs:
- a launch time from MP's 61, which MP sends only when every live phone
  of the room has sent 10 (`Server.countdown`);
- its own check 0xbaed1c: its own state 3, and every other used slot in
  state 3 (from that slot's relayed 10, case 0xbb0334) or with `+0x7c`,
  `+0x7d` or `+0x7e`.

**MP v0.37.**
- `--grid-timeout S` (default `GRID_TIMEOUT_S` = 30; 0 = off, as v0.36).
  `Room.intro_at` is the monotonic time of the room's first 10.
- `tick()`: for a started room with no launch yet, `grid_timeout_due()`
  gives the live phones with no 10 once `S` has passed. For each:
  - `grid_drop(room, addr, "not loaded after S s")`;
  - `room.gone`;
  - an Abort with reason 1 (`ABORT_DISCONNECT`, the lib's own
    disconnect code), and its connection is removed (not restorable).

  Then `countdown()` sends the 61 to the phones left.
- `forget()` (Abort, idle, re-Init) of a phone in a started room before
  the launch also calls `grid_drop(..., "dropped before the launch")`,
  even before anyone's 10.
- `grid_drop()`, once per phone:
  - adds it to `room.noshow`, `room.left` (nothing more relayed or
    recorded) and `room.done` (not "still racing" for `finish_release`);
  - sends every other live phone two reliable 55s from its slot address
    `10.0.0.(slot+1):60001`: `0f` + u32 slot (15: `+0x7d`, reported as
    left, status 2), then `0e` + u32 slot + u32 0xFFFFFFFF + u32
    0xFFFFFFFF (14: `+0x7c`). Both go before the 61, on the same reliable
    channel.
  - It stays in `room.players`, so slots don't shift.
- Why 15 and 14, not 15 alone: the forfeit end in 0x10045b8 counts a
  slot as gone only with `+0x7e`, or `+0x7c` short of the laps; a slot
  with `+0x7d` alone stops its walk for the rest of the race. -1 in
  `+0xb4` never starts the 30 s finish timer (signed max, needs 1 or
  more). A 35 would also pass 0xbaed1c (sets `+0x7e`, payload = the
  slot's address) but reports the player as disconnected (3).
- Log: `OMP grid: slot N (ip:port, member M) not loaded after 30 s;
  dropped, sent the K other phone(s) its slot as left (v0.37, #891)`, or
  `... dropped before the launch; ...`.
- `--laps-file`:
  - a line `{"room", "launch", "members", "member", "slot", "t", "msg":
    "noshow", "why"}` per dropped phone with a member id;
  - `members` in every line is now `Room.members`, the member ids of the
    roster sent in 8 (v0.31-v0.36: the phones still connected, which
    broke CC's exact member match after any drop).
  - `launch` is null on a noshow line written before the 61.
- Not in the replay (like `quit_release`).
- Test: `tools/tests/rr3_mp_server_test.py` `check_grid_timeout`; the
  v0.14 re-Init check now expects the 15 and 14.

**Untested in game:**
- the countdown starts on the loaded phones after the 15, 14 and 61;
- what the dropped phone shows after the Abort;
- the 1v1 forfeit end at once;
- the no-show's parked car is ghosted.

### 5k. Multiclass races (`rr3_cc_server.py` v6.22, issue #327)

Spec: #327 (decisions D1–D8, Tom 2026-11-15/16). Untested in game.

**Schedule key `classes`** (an event entry may set it, like `leagues`):
`[{"name": "LMP3", "cars": [603, 598]}, {"name": "GT4", "cars": [336, 333, 334, 337, 335]}]`.
`check_classes` refuses, with the reason:
- fewer than 2 classes; a name empty, over 24 characters or used twice;
  a class with keys other than `name` and `cars`; a car id that is not a
  whole number of 0 or more; a car in two classes;
- with `--omp-data` only: a used group (`cars`, `leagues`, `ios_cars`,
  `ios_leagues`) that holds a class car and a car in no class; a class
  car in none of the used groups; a league whose group has classes while
  its iPhone group has a car in no class.

**StartMatch (10626):** when one of the starters' cars is in a class of
the current event, the open match keeps the event's `classes`
(`OmpStore.started(..., classes=)`). A room of unclassed cars is stored
as before.

**Settle (`omp_set_classes`):** after the overall order is set, each
player row gets `class` (the class name, `null` for a car in no class or
unknown) and `class_position` (1..k in overall order within the class,
`null` without a class). The record gets `classes` (the names in schedule
order) and, when the players are in 2 or more classes, `multiclass: true`.
A multiclass record is never rated (D2), like `contact`. A room whose
cars are all in one class is not multiclass and is rated as before.

**Top 10 (`count_top`):** a multiclass record counts wins and podiums
within each class (`class_groups`): the first of each class with 2+
valid finishers gets a win. `races` is counted once per finisher, as
before.

**Public API** (only for a multiclass record; nothing changes otherwise):

| Answer | Added |
|---|---|
| every race head (`race_head`) | `multiclass: true`, `classes` |
| `matches` | `class_winners`: the first finisher of each class, `{name, pid, time_ms, class}`, in class order |
| `match/<id>` rows, `player/<pid>` and `me/matches` rows, replay rows | `class`, `class_position`, `class_starters` (`class_fields`) |

Site (`tools/prr_site/`): the race list shows "LMP3: Ann, GT4: Cy" as
winners; the race page adds "Multiclass: LMP3, GT4" to its tag line and a
Class column ("GT4 1"); My races and player pages show "2 / 3 GT4 (5
overall)"; the replay page shows "(GT4 1)" after the car.

**`--omp-classes`** (default `data/rr3-omp-classes.json`, `off` = not
written): written at start and whenever it changes (checked every 15 s
with the settle timer), `.tmp` then renamed, mode 0644:

```json
{"version": 1, "windows": [{"from": 1794096000, "until": 1794700800, "week": 7,
  "classes": ["LMP3", "GT4"], "cars": {"333": 2, "334": 2, "335": 2, "336": 2, "337": 2, "598": 1, "603": 1}}]}
```

Only the current and next event windows that have classes are listed;
class numbers are 1..k in `classes` order, a car not listed is 0 (no
class).

**MP (`rr3_mp_server.py` v0.35):** `--classes` (default
`data/rr3-omp-classes.json`, `off` = never) is read again when it
changes; a missing or bad file means no classes. `Classes.of(cars)` takes
the window whose `from <= now < until` and gives each car's class number
(0 for a car not listed or unknown). When at least one car of the room has
a class and the room is an OMP room (not private, not detached), messages
6 and 8 (`lobby_record`) set flag bit 11 (`0x800`) and write one u32 per
slot after bit 9's unique id and before bit 22's grid position:

| Per slot (flags 0x400A30) | Bytes |
|---|---|
| bit 5 car id | u32 |
| bit 9 unique id | u32 |
| **bit 11 class number** | **u32** (stored at `slot+0x2e4`, read by `omp-classpos@v1`) |
| bit 22 grid position | u32 |

The lobby log line: `OMP room classes (bit 11): slot 0 LMP3, slot 1 GT4`.
Rooms without a classed car, Race Selector / detached and invite rooms
send messages 6 and 8 exactly as v0.34. Test:
`tools/tests/rr3_mp_server_test.py` `check_classes`.

**Not changed:** the FinishedMatch reply (in-game results screen, overall
order, D8), payout (the phone's `onlinemp.dat`), ratings of other races.

Test: `tools/tests/rr3_cc_omp_classes_test.py`.

### 5m. Two leagues in one race (`rr3_cc_server.py` v6.75, `rr3_mp_server.py` v0.46, issue #1212)

Spec: #1212 (Tom, 2026-11-28). Research: `analysis/online-multiplayer.md`
"Merged league rooms". Untested in game.

**Schedule keys** (an event entry may set them):
- `merge`: `[[a, b], ...]`, pairs of our league numbers (1 = C, 2 = B,
  3 = A). `check_merge` refuses, with the reason: a pair that isn't two
  different leagues from 1 to 3; a league in two pairs; no `leagues`; no
  `classes`; the same car group for a and b; `league_races` entries that
  differ for a and b (both must be equal, or both absent). With
  `--omp-data`: a paired league whose cars (its `leagues` group and its
  `ios_leagues` group) are not all in one class; two paired leagues in
  the same class.
- `merge_contact`: true (default) or false.

Example, the week of 2026-12-01 (League C GT4 + League B LMP3; League A
keeps its own races; the iPhone entries are for iPhones that don't load
our groups and must pass the same checks):

```json
{"name": "GT4 + LMP3 (shared rooms) / F1 2024",
 "leagues": ["OMP_V800_TOURNAMENT_003", "PRR_LMP3", "OMP_V1310_TOURNAMENT_006"],
 "ios_leagues": ["OMP_V800_TOURNAMENT_003", "<an EA group within the LMP3 class>", "OMP_V1310_TOURNAMENT_006"],
 "classes": [{"name": "LMP3", "cars": [603, 598]},
             {"name": "GT4", "cars": [336, 333, 334, 337, 335]}],
 "merge": [[1, 2]],
 "league_races": [
  [{"name": "Sebring (sebring-circuit-noon-202)", "track": 202, "laps": 3},
   {"name": "Spa (spa-circuit-noon-26)", "track": 26, "laps": 3},
   {"name": "Nurburgring GP (nuerburgring-gp-noon-72)", "track": 72, "laps": 3}],
  [ "...the same three races..." ],
  [ "...League A's three races..." ]]}
```

The cars of the iPhone group for League B must be added to the LMP3
class's `cars` (CC says which are missing).

**Laps per class (CC v6.85, Tom 2026-11-30):** a class may have `"laps"`
(1 to 20), e.g. `{"name": "LMP3", "cars": [603, 598], "laps": 4}` and
`{"name": "GT4", "cars": [...], "laps": 3}`, so both classes race about as
long. GT4-class laps take about 20% longer than LMP3-class laps (CC's
results on 2026-11-30: NASCAR 2023 cars, PR 46.7, against the 2018–19
GTEs, PR about 79: Laguna Seca 1.21, track 81 1.20, Yas Marina 1.19).
Tom chose 4 / 3 on every track (2026-11-30): estimated LMP3 / GT4 race
times Spa 7:42 / 6:56, Nürburgring GP 6:29 / 5:50, Sebring 6:56 / 6:14
(Sebring has no data), so the GT4s finish about 40 to 46 s before the
LMP3s (25 to 65 s if the real ratio is 1.25 to 1.15; 5 / 4 would halve
the gap, 6 / 5 would match). StartMatch gives each phone its own class's laps (the
phone races the laps of its StartMatch answer); the match keeps
`class_laps` {player value: laps}; the settle cap uses the largest, the
time checks, disputes, the lap-time join and the FinishedMatch rows use
each player's own laps, and the head of a FinishedMatch reply has the
asker's. A record row of such a player gets `"laps"`. Custom and selector
rooms keep their own laps. Untested in game: one race whose phones have
different lap counts (the HUD's lap counter for other cars, the race end).

**The classes file** (`--omp-classes`): a window with `merge` carries it,
`"merge": [[1, 2]]`, next to `classes` and `cars`. Version stays 1; an
older MP ignores the key.

**MP v0.46, at lock time** (`Server.lock` → `merge_partner`,
`merge_rooms`): for a public OMP room (not an invite, custom or detached
room) whose league is in a pair of the current window:
1. the partner is the other league's open room of the same race slot
   (`find_room`, so 8003 and 8002 meet);
2. both rooms need `--min-players` live phones; together they must fit
   `--max-players`; the finisher release must be on. Otherwise the room
   locks alone and, for the last two reasons, the log says why;
3. the partner's phones move into the locking room, and the players are
   ordered by class number (1 first; a car in no class last; join order
   within a class). Slot = grid place − 1, so the first class is in front;
4. one roster (message 6, then 8) goes to all, with bit 11 per slot as in
   §5k. Log: `OMP rooms joined (v0.46, #1212): league 1 (event 8003, 2
   phone(s)) + league 2 (event 8002, 2 phone(s)) = one room of 4`.
   `--status-file` rooms get `"merged": <the other league>`.

With `--fill-time 0` a room locks the moment it has `--min-players`, so
the other room can never be ready: joined rooms need a fill time.

**CC v6.75:**
- **A joined room** is one whose member starters are served exactly the
  two leagues of a pair (`omp_merge_pair`; guests are not counted).
- **StartMatch:** the race is the pair's shared one (`league_races` of
  the pair's first league); field 4 is the asker's own league as before
  (the payout rate); field 6 is `omp_contact` with contact wanted unless
  `merge_contact` is false, so the build rule decides. The open match
  keeps `"merge": [a, b]`. Log: `joined room of leagues 1 + 2 (#1212)`.
- **FinishedMatch reply:** rows for every player, places 1..n, each once
  (a missing row makes the phone write outside its results table). The
  order is: the asker's own class (finished by time, then the rest), then
  the other class the same way. The phone keeps the first reply it gets
  and pays the place in it, so a finisher's class place is fixed when
  they finish. Log: `places by class, GT4 first (joined room, #1212)`.
  A reply after the match settled (2 hours) uses the same order.
- **Settle** (`OmpStore.settle_at`): every report with a finished row
  for a player of a class sets that class's first finish
  (`class_first`). The room is settled when every starter has reported,
  or 5 min (`SETTLE_AFTER_S`) after the **last** class's first finish, at
  the latest at the cap (`settle_cap`). While a class has no finisher the
  room waits for the cap. Phones never wait for this: each got its reply
  when it reported.
- **Record:** `"merge": [a, b]` next to the class fields of §5k.
- **Ratings:** not for a contact race. Otherwise each class with 2+
  players is rated as its own race (`rating_changes` on that class's
  rows, so the quorum and the forfeit rules apply per class). The log
  names the class before each note.
- Unchanged: one-league rooms in a merge week, weeks without `merge`,
  multiclass groups inside one league (§5k: overall order, unrated).

**Why nobody waits:** before the start a ready room never waits for the
partner (step 2). At the finish, MP's release (§5h) sends a finisher
"finished, no time" for every player still racing, of either class, and
CC answers each report at once. A phone that never loads is dropped by
the grid timeout (§5l) for the whole room.

**Not covered:** three leagues in one room; grid seats per track (MP
uses `--max-players`, 22, which fits every track in the rotation; v0.56
also needs the merged roster within the byte cap, §5n); the
race page naming each class's league.

Tests: `tools/tests/rr3_cc_merge_test.py`,
`tools/tests/rr3_mp_server_test.py` `check_merge`.

### 5n. Roster byte cap (`rr3_mp_server.py` v0.56, issue #1112 option B)

Spec: issue #1112 (Tom, 2026-12-07). Research: `analysis/mp-player-limit.md`
§8. Server only: every build, iPhones too. Untested in game.

**Why.** The phone's receive loop reads at most 512 bytes of a datagram
(`recvfrom` length 0x200 at 0x12e1fb8). The roster record (msg 6
`LOBBY_SETTINGS` / msg 8 `LOBBY_START_RACE`, from the msg byte on, as
`lobby_record()` builds it) starts 10 bytes into the datagram (Data
header), so it must be **at most 502 bytes**. Past that the reader keeps
the previous slot's values; two or more cut slots share a unique id and
the match creation refuses them ("Duplicate players").

**The count** (`roster_bytes(names, classes)`, next to `lobby_record()`):

| Part | Bytes |
|---|---|
| header: msg, u32 flags, u32 me, i8 players, i8 slots | 11 |
| per slot: used 1, name length 1, address flag 1, address 6, state 1, car 4, unique id 4, grid position 4 | 22 + name |
| per slot with bit 11 (class number) | + 4 |
| unused slot (a room of 1: the game takes 2 slots) | 1 |

The car is always counted (cars come after the join; bit 5 is set once
every phone has one). Bit 11 is counted when the room could get it
(`room_classes()`: `--classes` on, not private, not detached), as
`roster()` decides. The name is the one `player()` sends now: the
leaderboard name, else the msg 19 name, else "Guest" (1–24 printable
ASCII). `Server.roster_size(room, addrs)` applies it to a room's phones;
`roster_over(room, addr)` gives the size with addr seated when that is
over `ROSTER_MAX`, else 0.

**Where it applies:**

| Path | v0.55 | v0.56 |
|---|---|---|
| public OMP / Race Selector P2P (`join()`) | seat; lock at `room_max()` | the same, but when the joiner's slot doesn't fit, the room locks now without them (`lock()`, roster to its phones) and the joiner gets a new room. Log: `OMP join from A (member M, event E) doesn't fit the room (event E, league L): roster bytes (S/502); it locks at N, the phone gets a new room` |
| two leagues' rooms (`merge_partner()`) | joined within `--max-players` | also only when the merged roster, bit 11 included, fits: else `not joined: a + b phones are over the roster bytes (S/502)` |
| custom, site, club (`seat_custom()`) | first open room with a seat under `size`, else overflow (clubs: 47) | a room with a seat under `size` that the slot doesn't fit is passed over: its `size` drops to its phones (`custom room X/i (id): join from A (member M) over the roster bytes (S/502): size 22 -> 10`) and `fill()` runs, so a room without `start` starts; the joiner goes to the next room, an overflow room (`opened as overflow: the entry's rooms are full (roster bytes)`), or gets 47 when the entry has `"overflow": false` (`refused: room full: roster bytes (no overflow)`) |
| invite (`join_private()`) | 47 when `size` phones are in | also 47 when the slot doesn't fit (`refused: room full: roster bytes (S/502)`), after the league, link-group and invite checks; `size` drops to the phones in it (`size 22 -> 10 (roster bytes)`) and `fill()` runs, since a private room waits for `size` phones |
| send time (`roster()`) | as built | if a record is still over 502 (a name changed after the join), `fit_roster()` shortens the longest name by one character at a time (each kept at 1 or more) until it fits; one line per room: `roster S/502 bytes, longest names shortened by K character(s) to T bytes`. With the checks above it should never fire |
| lock lines | `invite room R full (n): roster sent`, `custom room ... started with n phone(s): roster sent`; nothing for public rooms | the same + `, roster S/502 bytes`; public rooms: `OMP room (event E, league L) locked at N: roster S/502 bytes` |

`room_max()` (grid seats, `--max-players`) still applies; the byte cap
only decides below it. A size lowered for bytes is what `--private-rooms`
and `--custom-rooms-live` show.

**Room sizes** (every player with the same name length):

| Names | Bytes per slot | Players | With bit 11 |
|---|---|---|---|
| 5 ("Guest") | 27 | 18 (497 bytes) | 15 (476) |
| 8 | 30 | 16 (491) | 14 (487) |
| 9 | 31 | 15 (476) | 14 (501) |
| 24 | 46 | 10 (471) | 9 (461) |

**Deploy:** `--max-players` back to 22 (the grid seats on every rotation
track) once v0.56 runs; the byte cap decides below that. Box start line:
Tom; recorded by the deploy coordinator.

**Not covered:** the lib's 512-byte buffer itself (option D, a lib patch:
0x12e1f84, 0x12e1fb0, 0x12e214c); #1488 (CC refusing StartMatch in big
rooms). **Untested assumptions:** the 502-byte limit and the slot size
come from static reading and a model of the reader (§8 of the analysis;
the 500-byte (OK) and 673-byte (failed) datagrams fit it); the phone's
other lobby messages stay well under 512 bytes.

Test: `tools/tests/rr3_mp_server_test.py` `check_roster_bytes` (22
phones with 24-character names in public, selector, merged, custom with
and without overflow, and invite rooms; every record at most 502 bytes;
every phone seated where there is overflow; the send-time guard).

### 5o. Split messages: fmRUDP pieces (`rr3_mp_server.py` v0.57, issue #1112 option E)

Spec: issue #1112 (Tom, 2026-12-07). Research: `analysis/mp-player-limit.md`
§10 (static). Server only: no lib change, no build. Untested in game.

**Why.** fmRUDP, the phone's reliable UDP layer, already splits its own
reliable messages into 502-byte pieces (sender 0x1466e34) and joins
pieces it receives (Data handler 0x1468ce0; the joined stream goes to
the parser 0xbb2664). Until v0.56 MP sent every message in one piece, so
a roster over 502 bytes was cut (§5n). If MP splits the same way, every
phone reads a roster of any size.

**The Data packet's flags byte** (header: u8 type 3, u32 connection id,
u8 flags, u32 seq; then the piece):

| Bit | Meaning |
|---|---|
| 0 (0x01) | first piece (not checked by the receiver) |
| 1 (0x02) | last piece: the receiver joins every queued piece up to this seq |
| 2 (0x04) | reliable (acked, ordered by seq) |

| Message | Flags |
|---|---|
| one piece (MP before v0.57, every phone message seen) | 0x07 |
| first piece | 0x05 |
| middle piece | 0x04 |
| last piece | 0x06 |
| unreliable (positions, never split) | 0x03 |

**What MP does** (`Server.data()`; it now returns a list of datagrams at
every call site, `sends()` gives (addr, datagram) pairs):

1. `split_for(conn)`: the piece size, `--split-size`, or 0 (one piece)
   when splitting is off or `--split-members` is given and the
   connection's member id (msg 29) isn't in it.
2. A payload longer than that goes out as pieces of that size, the last
   one shorter, each a Data packet with **its own consecutive sequence
   number** (one `data()` call takes them all, so nothing else gets a
   number in between). Flags as in the table.
3. Each piece goes into `unacked` and is resent on its own (every
   `RESEND_S`, at most `RESEND_MAX`), as before. A piece dropped after
   `RESEND_MAX` leaves a gap: the phone waits at it, as it would for a
   lost one-piece message. No new handling.
4. One log line per split message:
   `OMP msg 8 to A: 1111 bytes in 3 pieces (seq n..n+2)`.

**The flags:**

| Flag | Values |
|---|---|
| `--split-size N` | 0 = off (default; v0.56's packets byte for byte); **502** = on; 64–501 = test sizes (split small messages on purpose); 1–63 and over 502 refused at start (the phone reads at most 502 bytes a piece) |
| `--split-members ID,ID,...` | member ids, comma-separated; needs `--split-size`. Only those members' connections get pieces; the others get one piece |

The start line names the split size and the member list ("every phone"
without `--split-members`).

**The byte cap (§5n).** `split_room(addrs)` is true when every phone in
addrs gets split messages. Such a room has no `ROSTER_MAX` budget:
`roster_over()` returns 0, `merge_partner()` skips the byte check and
`roster()` never shortens names. Only `room_max()` (grid seats,
`--max-players`) limits it. Any other room (one phone not split) keeps
v0.56's checks exactly, so a room of split members locks without a
joiner who isn't one when the roster would pass 502.

**Pieces from phones.** MP doesn't join incoming pieces (phones send
small messages; every logged phone Data packet has 0x07 or 0x03). A
Data packet with any other flags is logged once per connection
(`sent a Data packet with flags 0x05 (seq s, n bytes): a piece of a
split message? MP doesn't join pieces`) and handled as before.

**Sizes:** 22 phones with 24-character names and bit 11 = 1111 bytes =
3 pieces at 502; 43 phones = 2161 bytes = 5 pieces. Every datagram stays
at most 512 bytes (540 with IP and UDP headers): no IP fragmentation.

**Deploy:** default off, so deploying v0.57 needs no start-line change.
In-game test 1: `--split-size 64 --split-members <two testers>`; test 2:
the same members with a roster over 502 bytes; then `--split-size 502`
for everyone with `--max-players 22` once #1488 holds with a big room.
Box start line: Tom; recorded by the deploy coordinator.

**Untested assumptions:** all of §10 of the analysis (static): the phone
joins MP's pieces like its own; bit 0 isn't checked; no limit on the
joined size. iPhones run the same fmRUDP code (iOS binary not read).

Test: `tools/tests/rr3_mp_server_test.py` `check_split` (503, 1004, 1111
and 2161 bytes at 502, and test sizes at 64: piece count, sizes, flags,
consecutive seqs, `unacked`; a Python copy of the phone's join rule in
any arrival order gives the payload back; `--split-members`; an
all-split room seats 22 phones with 24-character names and bit 11 and
merges 5 + 5; a mixed room keeps the v0.56 cap; incoming pieces logged
once; `--split-size 0` gives v0.56's one 0x07 packet; bad flag values
refused).

## 6. Race Now without a social log-in (`rr3_omp.py`)

Part `nosocial` of `tools/rr3_omp.py`. `rr3_build.py patches` shows
`omp=nosocial` for v1 and `omp=nosocial@v2` for v2;
`--nosocial-version 1` still writes v1. Research and the full flow:
[analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Q8".

| Address (file offset = address) | Develified | Patched | Version | Path |
|---|---|---|---|---|
| 0xf37448 | `60 00 00 37` `tbnz w0, #0, 0xf37454` | `03 00 00 14` `b 0xf37454` | v1, v2 | OMP entry task 0xf373a8 |
| 0x149ae2c | `20 0c 00 36` `tbz w0, #0, 0x149afb0` | `1f 20 03 d5` `nop` | v2 | OMP event screen 0x149ade0, state 3 |
| 0x14ca1bc | `00 07 00 36` `tbz w0, #0, 0x14ca29c` | `1f 20 03 d5` `nop` | v2 | OMP launch from car select (0x14ca1b8) |

v1 (b32) had only the first row; in game Race Now still showed the pop-up
(2026-10-21), from one of the other two paths. Each of them calls 0xcd8578
just before the patched branch; develified, false jumps to the
`GAMETEXT_OMP_SOCIAL_MEDIA_NOT_AUTHENTICATED` pop-up (Later / Login) at
0x149afb0 / 0x14ca29c; patched, it falls through to the logged-in path.

The OMP entry task 0xf373a8 calls 0xcd8578 at 0xf37444 (true when
Facebook, type 0; Google Play Games, type 12, when enabled; or Apple Sign
In, type 13, is logged in). Develified: true goes to 0xf37454 (schedule expiry
0xf747bc / 0xf81f18 / 0xf81eb8, car servicing 0xca4f20, matchmaking);
false falls through to the bypass flag at task `+0x20` and, with it clear,
to the `GAMETEXT_OMP_SOCIAL_MEDIA_NOT_AUTHENTICATED` pop-up at 0xf37570.
Patched: always 0xf37454. 0xcd8578 and its other 33 callers are not
changed. Patch sites listed in `tables/lib-patch-sites.csv`
(`rr3_omp.py,nosocial-v1` and `nosocial-v2`).

To make v2 by hand on the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`): write `03 00 00 14` at file offset
0xf37448, and `1f 20 03 d5` at 0x149ae2c and at 0x14ca1bc.
Undo: `rr3_omp.py patch IN OUT --parts nosocial --restore`.

Untested: whether matchmaking or the master server connect needs a social
id or name later.

## 7. Our master server address (`rr3_omp.py` part `host`)

Research: [analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Q6". `rr3_build.py patches` shows `omp=...+host=HOST`.

The master server host comes from two 6-entry pointer tables
(`.data.rel.ro` 0x1e52b30 normal, 0x1e52b60 China), copied at start-up to
0x1f983c0 / 0x1f983f0 and read by the getter 0xbb4450 (matchmaking
connect, debug menu) and by 0xbb3d20, 0xbb4424 and 0xbb44e8. Their 12
slots are 0 in the file; the dynamic linker fills them from 12
`R_AARCH64_RELATIVE` entries in `.rela.dyn`. The patch:

| File offset | Develified | Patched |
|---|---|---|
| addends at 0xa10e8, 0xa1100, 0xa1118, 0xa1130, 0xa1148, 0xa1160, 0xa1178, 0xa1190, 0xa11a8, 0xa11c0, 0xa11d8, 0xa11f0 (8 bytes each, = entry 0xa10d8 + 24*n, +16) | 0x47ae0c, 0x47ae0c, 0x3b0293, 0x3c13e6, 0x38db19, 0x3a7a1b, 0x3c13e6, 0x3c13e6, 0x3b0293, 0x47ae0c, 0x38db19, 0x3a7a1b | all 0x3c13e6 (3 of them already were) |
| 0x3c13e6, 27 bytes | `be01prr3mp01.cloudcell.com\0` | HOST, then 0 bytes up to 27 (HOST at most 26 characters) |

The other four strings (`0037-mp6.cloudcell.com`, `0037-mp3.cloudcell.com`,
`159.153.46.7`, `159.153.46.8`) stay but are no longer used. The port is
60000 (`mov #0xea60` at 0xbb0f88, 0xbb1020, 0xbb4504), not changed. The
connect (0xbb0ed8) takes an IPv4 literal (`inet_pton`) or a name
(`getaddrinfo`). The traffic is UDP: the fmRUDP code sends with `sendto`
(0x146c808) and receives with `recvfrom` (0x146c71c).

To make it by hand: write the 8-byte little-endian value
`e6 13 3c 00 00 00 00 00` at each addend offset above, and HOST padded
with 0 to 27 bytes at 0x3c13e6. Undo: `rr3_omp.py patch IN OUT --parts
host --restore`. Patch sites: `rr3_omp.py,host` in
`tables/lib-patch-sites.csv`.

Untested: that the dynamic linker uses these addends as written (plain
`.rela.dyn`, no packed relocations, so it should).

### 7.1 Second host and port (`--mp-host2`, `--mp-port`, 2026-10-25)

Untested in game. `rr3_build.py patches` shows `host=HOST/HOST2:PORT`
(the parts left out when not used, so one host on 60000 reads as before).

Which entry the game uses: the getter 0xbb4450 returns entry
`[Character+0x10cf8] % 6` of the selected table (and stores the remainder
back). That counter is written in three places only:

- the getter itself;
- 0xbb4620 (counter + 1, mod 12), called only from 0xa68544, the debug
  menu `OMP|MP Server:` button callback (next to the other debug menu
  code at 0xa685e4);
- 0xbb3cfc..0xbb3eb4, a debug panel titled "Online Master Server"
  (string 0x450f14): it lists the six entries with 0xb720d0 (a selectable
  item: label, selected = counter == i; returns true when picked) and
  sets the counter to the one picked. Corrects the earlier "start-up
  reachability check" guess in the analysis.

So the counter starts at 0 (not traced where it is first set; no code
writes another start value) and only the debug menu moves it. The patch
with `--mp-host2`:

| File offset | Patched |
|---|---|
| addends of entries 0, 2, 4 of each table (0xa10e8, 0xa1118, 0xa1148, 0xa1178, 0xa11a8, 0xa11d8) | 0x3c13e6 (HOST) |
| addends of entries 1, 3, 5 (0xa1100, 0xa1130, 0xa1160, 0xa1190, 0xa11c0, 0xa11f0) | 0x47ae0c (HOST2) |
| 0x47ae0c, 23 bytes | HOST2, then 0 bytes up to 23 (develified `0037-mp6.cloudcell.com\0`, so at most 22 characters) |

Each tap of the button moves to the other parity, so it switches host.

`--mp-port PORT` (1 to 65535) rewrites the three port loads, keeping their
register: `mov wN, #imm16` = `52800000 | PORT << 5 | N`.

| Address | Develified | PORT 60100 |
|---|---|---|
| 0xbb0f88 (connect by IPv4, w3) | `529d4c03` mov w3, #0xea60 | `529d5883` mov w3, #0xeac4 |
| 0xbb1020 (connect by name, w2) | `529d4c02` | `529d5882` |
| 0xbb4504 (start-up `getaddrinfo`, w4) | `529d4c04` | `529d5884` |

The game server's port is not in the lib: our master server sends it in
the game server list (msg 26), so `rr3_mp_server.py --game-port` alone
moves it. Patch sites: `rr3_omp.py,host2-port` in
`tables/lib-patch-sites.csv`. Check: `tools/tests/rr3_omp_test.py`.

`tools/rr3_mp_server.py` is a plain UDP socket on 0.0.0.0:60000. Each
datagram, received (`<-`) or sent (`->`), is printed with its fmRUDP
packet type and fields; with `--save` (the default up to v0.4) received
ones are saved as `logs-mp/NNNN-IP-PORT.bin`, and every one is a line in
`logs-mp/log.txt`
(time, in/out, peer, size, full hex). Packet layouts:
[analysis/online-multiplayer.md](../../analysis/online-multiplayer.md),
"Q2 (part)".

v0.1 answered nothing. v0.2 answers (all little-endian, first byte = type):

| Received | Sent back | Bytes |
|---|---|---|
| Init, version 2 | InitAck with the Init's id | `01` + id (u32) |
| Init, other version | Abort, reason 0 | `02` + `00 00 00 00` + id |
| Data with flags bit 2 (reliable) | DataAck: the peer's Init id, the packet's sequence | `04` + id + seq |
| Ping (u32 a, u32 b) | PingAck: a, b, milliseconds since the server started, 0 | `06` + a + b + time + `00 00 00 00` |
| Abort | nothing; the peer's Init id is forgotten | - |

v0.3 adds, on the master port (60000):

| Received | Sent back |
|---|---|
| Data whose payload starts with `19` (message 25, hello) | DataAck as above, then a reliable Data packet of ours: `03`, the peer's Init id, flags `07`, our sequence (from 0), payload **message 26** = `1a` + string(game host) + u16 game port. Strings are an i8 length + bytes. For `198.51.100.8:60001` the payload is `1a 0c` "198.51.100.8" `61 ea` |
| DataAck for one of ours | that packet is not resent any more |

Our Data packets are resent every second until acked (at most 10 sends).
In v0.3 the game port (60001) answered the transport only. The game host
defaults to this PC's address on the route to the phone
(a routing lookup: a UDP socket `connect()` and `getsockname()`, no packet
sent), so with Tailscale it is the PC's Tailscale IP.

Replies go out of the same socket (port 60000), which the phone requires
(the InitAck handler 0x1469878 matches the sender's address). The PingAck
time field is a guess (its source in the lib is not traced). Test with
made-up packets: `python3 tools/tests/rr3_mp_server_test.py`.

v0.4 adds (tested in game 2026-10-21, one phone: roster and race start accepted). On both ports:

| Received | Sent back | Bytes |
|---|---|---|
| ClockSync | ClockSyncAck: server time, ms since 1970 | `08` + u64 |
| Abort | as before, and the phone leaves a room that is still filling | - |

On the game port (60001), inside Data payloads (strings = u8 length +
bytes; our own messages go out as reliable Data packets as above):

| Received (message) | What the server does |
|---|---|
| 19 `SET_PLAYER_NAME` (`13` + string) | keeps the name ("Guest" today) |
| 29 `SET_CLOUDCELL_MEMBER_ID` (`1d` + u32 + ...) | keeps the member id (1000 in the v0.3 test) |
| 4 `LOBBY_CAR_CHANGED` (`04` + i16 car + i16 paint) | keeps the car |
| 36 `JOIN_PUBLIC_ROOM` (`24` + u8 kind + i16 + i32 event) | seats the phone in the room for (kind, event); with `--min-players` phones (default 2) the roster goes to every phone in it |
| 59 `REQUEST_ROOM_PLAYER_COUNT` (`3b` + u8 kind + i32 event) | `3b` + kind + i32 event + **i32 count** of phones in that room |

The roster, message 6 `LOBBY_SETTINGS`, and `--start-delay` seconds
(default 5) later message 8 `LOBBY_START_RACE` with the same bytes:

| Field | Bytes | Value |
|---|---|---|
| type | u8 | `06` or `08` |
| flags | u32 | `0x10` names + `0x20` cars + `0x200` unique ids + `0x400000` grid positions (v0.6: `0x230`, v0.9: `0x400230`); cars only when every phone sent one |
| local slot | u32 | this phone's slot (join order, from 0) |
| players | i8 | phones in the room |
| slots | i8 | players, at least 2 |
| per used slot | `01`, string name, `01`, address, `01` state In Lobby, u32 car, **u32 unique id** (v0.6), **u32 grid position** (v0.9) | unique id = the member id, else `0x80000001` + slot; grid position = slot + 1 (v0.10; 1 = pole) |
| per unused slot | `00` | |

Address = u32 IPv4 + u16 port, little-endian of the host-order value; each
slot gets a made-up one, `10.0.0.N:60001` (N = slot + 1): `01 00 00 0a 61
ea` for slot 0. The OMP phone reads this record with 0xbad530 (lobby
role 6, see [analysis](../../analysis/online-multiplayer.md), "Test with
two phones"): the unique id is the slot's `+0x290`, and the match
creation refuses two slots with the same one ("Duplicate players").
v0.4/v0.5 sent no unique id (flags `0x30`), which failed with two phones.
Two phones, v0.6, as phone A (slot 0) gets it:

    06 30 02 00 00 00 00 00 00 02 02
    01 0a "GodOfWards"  01 01 00 00 0a 61 ea 01 e3 01 00 00 e8 03 00 00
    01 0b "GodOfWards2" 01 02 00 00 0a 61 ea 01 e3 01 00 00 e9 03 00 00

v0.9 added flag bit 22 and, after each unique id, the slot's grid
position (u32, read into the slot's `+0xac`; the race puts each car on
the grid place it gives, 0x1002054 and 0x12e8240). Grid places count
from 1 (1 = pole, 0x12e8204 and its callers); 0 is no place, and a car
without one stays at the origin, in the air. v0.9 sent the slot (0, 1):
the second phone started on pole, the first in the air (test
2026-10-22). v0.10 (tested 2026-10-22: both cars start on the grid) sends slot + 1. Same two phones,
v0.10, as phone A gets it:

    06 30 02 40 00 00 00 00 00 02 02
    01 0a "GodOfWards"  01 01 00 00 0a 61 ea 01 e3 01 00 00 e8 03 00 00 01 00 00 00
    01 0b "GodOfWards2" 01 02 00 00 0a 61 ea 01 e3 01 00 00 e9 03 00 00 02 00 00 00

### Relay (v0.7; tested in game 2026-10-21, both phones reach the start lights)

Once a room's roster is out, every message a phone sends on the game
port, except the ones the server reads itself (19, 29, 36, 59; and 25,
55), goes to every other phone of the room as message 55:

    37  <sender's slot address, 6 bytes>  <the message as sent>

The slot address is the one the roster gave the sender (`10.0.0.N:60001`,
N = slot + 1): each phone finds the sender's slot by it (0xbb31ac, then
0x12e8428). A message that came reliable (flags bit 2) goes out as a
reliable Data packet (resent until acked); an unreliable one (the
positions, msg 12, flags `03`) goes out unreliable: `03`, the receiver's
Init id, flags `03`, our own unreliable sequence (from 0), payload; not
resent (the phone only orders reliable packets, 0x1468ce0). Messages
longer than 512 bytes are not relayed (the phone's are 1-42 bytes).
The relay passes the bytes on unchanged: what one phone sends (its car
position, a lap time) reaches the other as is, unchecked (see
analysis/server-safety.md).

### Relay limits and connection checks (v0.11 confirmed in game 2026-10-22; v0.12)

Issue #143, analysis/server-safety.md
section 7. v0.7-v0.10 relayed every message but a few, so one phone
could send the others server messages (roster, race start, start time,
rewards) inside 55. v0.11:

| What | v0.10 | v0.11 |
|---|---|---|
| messages relayed | all but 19, 29, 36, 59, 25, 55; up to 512 bytes | only these, at exactly this size (bytes, type included), as the phones sent them in the two-phone tests: 7 (2), 9 (5), 10 (9), 12 (32, unreliable), 14 (13), 15 (5), 35 (7), 54 (7); since v0.12 also 57 (6). Others are dropped and printed once per type and size: `[----] not relayed: msg N of M bytes` |
| relay rate | no limit | at most `--relay-rate` (default 30) per second per phone; positions come ~4.5 per second |
| connection id | not checked | Data (`id`), DataAck and Abort (their id field) from a known phone must carry its Init id, else ignored (no ack). `--no-id-check` turns it off |
| member id already in the room, or 0x80000000 and above | sent twice: the game refuses the match ("Duplicate players") | the later phone is sent as one without a member id: unique id `0x80000001` + slot, its own name (message 19) or "Guest" |
| silent phone | kept for ever: a room waited for its intro for ever | forgotten after `--idle` seconds (default 30) without a datagram; a room still filling drops it (and is deleted when empty); a started room sends the start time once every phone left has sent its intro |
| a second Init from one address (v0.14, #143 8.3) | replaced the connection without cleaning up: one phone could join a room twice, and a locked room kept waiting for it | the same id again: InitAck, connection kept (our InitAck was lost). A new id: the old connection is forgotten first (out of a filling room, which is deleted when empty; marked gone in a locked room, which then no longer waits for it or relays to it). An address is never in a room twice. A spoofed Init still drops the real phone (needs IP spoofing; no fix without authentication) |
| Ping, ClockSync from an address with no connection (v0.15, #143 8.4) | answered (a small reflector) | no answer; the phones always send Init first (2026-10-21/22 logs: 1,291 ClockSync, all on a connection; no Ping at all) |
| Init when full (v0.15) | always a new connection | no answer past `--max-conns` (default 64) connections, or `--max-per-ip` (default 4) on one IP |
| `--min-players` / `--max-players` over 43 (v0.16, #143 8.6) | accepted | refused at start-up (the lobby reader takes 2..43 slots) |
| message contents (v0.22, #143 item 5) | passed on as sent | 9: its u32 must be the sender's slot (index from 0), else dropped; 57: its first byte must be 0 or 1, else dropped; 35: an address other than the sender's slot (`10.0.0.N:60001`, N = slot + 1) is logged once per room and phone and still relayed (log only until the #259 test). 7, 10, 12, 14, 15, 54 unchanged. Lobby car (msg 4) not in `--cars`: no car. Every roster name passes `clean_name` |
| datagrams with no connection and no answer (v0.15) | each printed (and saved with `--save`) | neither; every 10 s: `[----] ignored N datagram(s) from M address(es) with no connection (no answer)` |

**v0.55** (pc-threat-model.md 4; untested in game):

| What | v0.54 | v0.55 |
|---|---|---|
| connections per port | `--max-conns` 64 | 256 (rooms of 11 and 14 raced live on 2026-12-03; three full 22-player rooms are 66); `--max-per-ip` stays 4 |
| `--laps-file` | a 54 / own 14 written before the relay rate check | written only when relayed (`--relay-rate`), so a flood of them doesn't grow the file |
| log | every datagram printed (`mp.log` ~2.4 GB a day) | `--datagram-log summary` (default): positions (12), forwards (55), DataAck, Ping, PingAck, ClockSync, ClockSyncAck and empty Data keep-alives are counted, not printed: `[----] HH:MM:SS.mmm datagrams :62001 not printed (--datagram-log summary): N in, M out (<- Ping 2, -> DataAck 9, ...)` every 10 s per port; every other datagram (Init, 36, 19, 29, 6, 8, 14, 15, 54, ...) is printed as before. `--save` still saves every one. `all` = as v0.54 (traffic tests) |
| control messages | no limit | per connection and type, at most `--control-rate` (20) in 10 s: 4, 19, 29, 36, 39, 48, 59 on the game port, 25 (hello) on the master. Phones poll 59 about once a second (multiplayer.md), the rest come once or twice per room. `--control-mode log` (default): counted only, `[----] ... OMP game: control messages past 20 per 10 s (log, nothing ignored): N from K connection(s) (msg 59: n); since start T` once a minute; `enforce`: acked and ignored; `off` |
| admit by range | one admitted sync admits its /24 (/64) for 15 min, any number of IPs | the same, and `--range-admit-max` (8) distinct IPs per range per 15 min: the next one logs `[----] ... OMP game port: a range admit reached 9 distinct IPs in 15 min (cap 8, log only)` once per range (no IP or range in it); `--range-admit-mode enforce` refuses the extra IPs. Carrier NAT moves a phone within the range (#614), so log first. The real fix is the MP ticket (R8 in the threat model) |

Test of v0.11 (Tom, 2026-10-22, A15 + A32, b34, `logs-mp` of
2026-10-21/22): a full two-phone race as with v0.10. Every Data (13958),
DataAck (353) and Abort (69) the phones sent carries their Init id, so
the connection id check holds (`--no-id-check` is only a fallback now).
The logs also hold 57 `GAME_PLAYER_PENALISED`, 6 bytes, sent 10 times on
2026-10-21 (`39 01 f4 01 00 00` .. `39 00 00 00 00 00`: on with 500,
2000 or 5000, then off; meaning inferred, not traced): not on v0.11's
list, so a penalty would not have reached the other phone. v0.12 relays
it. Every other type the phones sent in those logs is relayed or read by
the server. Still untested: a message no test has shown yet (a
checkpoint 31, say) is dropped; its line in the server window names it.
Test: `tools/tests/rr3_mp_server_test.py`.

### Start time (v0.8; tested in game 2026-10-21, the lights and the race timer run together)

When every phone of a started room (after message 8) has sent
`FINISHED_INTRO` (10), each gets, once, a reliable:

    3d  01  <u64 launch time>          SET_COUNTDOWN

Launch time = the server's Unix time in ms + `--countdown` (default 5000).
The phones' clocks are our ClockSyncAck time, so they agree; the race
shows the start lights for the last 3000 ms (`TimeTillRaceStarts()`,
0xbaecc0 = launch time - synced time, -1 without one) and starts at the
launch time (analysis, "Test of v0.7 with two phones").

Names: the member id looked up in `rr3_cc_server.py`'s files (read only):
`--members` gives the player key, then `--names`, the in-game username
(`--usernames`) or `Racer` + the key's last 4 characters, as on the
leaderboard; no member id, or an unknown one: the name from message 19.
**The member id is not verified** (see
[analysis](../../analysis/online-multiplayer.md), "Q11").

v0.5 (issue #143, analysis/server-safety.md
2.1 and 2.5) checks what a phone sends before it reaches other phones:

| Received | v0.4 | v0.5 |
|---|---|---|
| 4 `LOBBY_CAR_CHANGED`, car < 0 (i16) | kept; `struct.pack("<I", -1)` raised in `tick()` and the server stopped | kept as no car: the roster goes out without the `0x20` car flag |
| 19 `SET_PLAYER_NAME` | any bytes, cut to 24 characters | kept only if 1-24 printable ASCII characters (0x20-0x7e) after trimming spaces; else no name ("Guest") |
| any datagram that raises | the exception left `serve()` | logged as `[----] ... failed, dropped: ...`; the next datagram is answered |

Saving is opt-in: `--save` writes the files above; `--no-save` is
accepted and changes nothing. Test: `tools/tests/rr3_mp_server_test.py`
(car -1 and a name with a zero byte reach the race start; a datagram
that raises is dropped and the next one answered).

## 8. Stock cars in OMP (`rr3_omp.py` part `stock`)

Version `stock` v1 (issue #227), untested in game. Research:
[analysis](../../analysis/online-multiplayer.md), "Stock cars in OMP
without touching the garage" and "Design proposal".

**Where.** 0x1311b30(record, &car state) fills a car performance record
from the car (`[car+0x190]`): 0x1311b84 `bl 0x1551688` copies the car's
upgrade set into `record+0x348`; 0x1311b88 / 0x1311b8c load the tuning
pointer (`x21 = [[x20]+0x10]`); 0x1311b90 `cbz x21, 0x1311d18` takes the
"no tuning" path, which builds default tuning from the car description
(0x131310c). It is the only code found that reads a car's upgrades and
tuning into a record (others copy record to record, 0x12fc9e0, or build a
stock record from the description, 0x13116d0), so the race car's record
goes through it whichever caller builds it.

**Bytes** (develified → patched):

| Address | Develified | Patched |
|---|---|---|
| 0x1311b84 | `c1 fe 08 94` `bl 0x1551688` | `e0 c9 09 94` `bl 0x1584304` |
| 0x1311b88 | `88 02 40 f9` `ldr x8, [x20]` | `1f 20 03 d5` `nop` |
| 0x1311b8c | `15 09 40 f9` `ldr x21, [x8, #0x10]` | `1f 20 03 d5` `nop` |
| 0x1584304..0x1584350 | 19 words of the dead physics-state compare (cave 0x1583704..0x15846a8) | the code below |

**Code** (`tools/asm/rr3_omp_stock.s`, built with `llvm-mc` and `ld.lld
-Ttext=0x1584304`; words in `STOCK[1]` of the tool):

    0x1584304  stp  x29, x30, [sp, #-16]!
    0x1584308  mov  x29, sp
    0x158430c  bl   0x1551688              ; the original copy
    0x1584310  adrp x8, 0x1f6d000
    0x1584314  ldr  x8, [x8, #0xac0]       ; GOT: OMP object pointer
    0x1584318  ldr  x8, [x8]
    0x158431c  cbz  x8, 0x1584340
    0x1584320  ldr  w9, [x8, #0x4cc]       ; OMP state
    0x1584324  sub  w9, w9, #3
    0x1584328  cmp  w9, #5                 ; 3..8: a match in progress
    0x158432c  b.hi 0x1584340
    0x1584330  add  x0, x19, #0x348
    0x1584334  bl   0x155354c              ; record's upgrade levels to 0
    0x1584338  mov  x21, xzr               ; no tuning: default tuning
    0x158433c  b    0x1584348
    0x1584340  ldr  x8, [x20]              ; moved from 0x1311b88
    0x1584344  ldr  x21, [x8, #0x10]       ; moved from 0x1311b8c
    0x1584348  ldp  x29, x30, [sp], #16
    0x158434c  ret

**Why it is safe for the garage.** 0x1551688 copies level by level into
the record's own arrays (`+0x30` levels, `+0x38` / `+0x40` timers, `+0x48`
flags); only the area definitions (`+0x28`) are shared pointers. 0x155354c
(the debug menu's Remove Upgrades) writes only those own arrays, `+0x60`
and `+0x20` of the record. x19 (record) and x20 are callee-saved in
0x1311b30 and kept by 0x1551688; x21 is set in both paths, as 0x1311b8c
set it.

**Gate.** OMP state `[[GOT 0x1f6dac0]]+0x4cc`: 0 idle, 1 match creation,
3 StartMatch sent, 4 match started, 5-8 later stages; set back to 0 on the
exit paths (0xf77758, 0xf7aa04, 0xf7ad4c, 0xf7b07c, 0xf7cfac, 0xf7d054,
...). Stock when 3 <= state <= 8. Not used: `mp+0x118` = 6 (set when
matchmaking starts, reset to 2 only by the multiplayer object's init
0x12e58ac, so it may stay 6 after OMP).

**Check, undo, patch sites.** `rr3_omp.py check LIB` reports `stock:
develified / patched v1`; `rr3_omp.py patch IN OUT --parts stock
--restore` puts the develified words back. Patch sites: `rr3_omp.py,
stock-v1` in `tables/lib-patch-sites.csv` (0x1311b84..0x1311b90 and
0x1584304..0x1584350). The cave requires nothing (`REQUIRES = []`).

**Test** (`tools/tests/rr3_omp_test.py`, needs `unicorn`): the bytes
written, opt-in, restore, and the hook plus cave run in an emulator from
0x1311b84 to 0x1311b90 with the copy and reset stubbed, for OMP states 0
to 9 and no OMP object.

### 8.1 Version 2: WTT and TTC too (issue #325)

Research: [analysis/wtt-time-trial-rules.md](../../analysis/wtt-time-trial-rules.md).
Same three sites as v1, the `bl` goes to the new cave code:

| Address | Develified | v2 |
|---|---|---|
| 0x1311b84 | `9408fec1` `bl 0x1551688` | `9409ca54` `bl 0x15844d4` |
| 0x1311b88 | `f9400288` `ldr x8, [x20]` | `d503201f` `nop` |
| 0x1311b8c | `f9400915` `ldr x21, [x8, #0x10]` | `d503201f` `nop` |
| 0x15844d4..0x158456c | dead physics-state compare (38 words) | `tools/asm/rr3_omp_stock_v2.s` |

v1's slice 0x1584304..0x1584350 stays develified with v2 (v1's slice could
not grow: `rr3_username.py` v5 starts at 0x1584350). The code: the copy
(0x1551688), then stock if the OMP state is 3..8 (as v1), or if
`game = [[GOT 0x1f6d5d8]]` is set, `[game+0x10d88]` (current game mode,
cleared by the race end at 0x10af2e4) is set, and `0xc4080c` on the stream
id `[[[game+0x113a0]+0x130]+0x108]+0x10` returns true (the stream's LTS
record has sub type 2: WTT or TTC; the same test as the penalty-mode code
0x1040cb8). Each pointer is null-checked; any null means "not stock".
Stock = `0x155354c` on record+0x348 and x21 = 0, as v1; else the two moved
loads. x8..x10 are scratch (reloaded by 0x1311b30 after the call);
x19/x20 are callee-saved and kept by both calls.

Emulator check: `tools/tests/rr3_omp_test.py` (both versions; v2: OMP
states, a competition race, a normal Time Trial, no game, no mode, no event,
no stream at each level).

## 9. OMP at any player level (`rr3_omp.py` part `nolevel`)

Version `nolevel` v1, untested in game.

The OMP card (`OnlineMultiplayerCard`, 0xa99bd4) reads the unlock level
from `[[GOT 0x1f6d960]]+0x574` (the economy data object, made by 0xd0ff48;
the value is read from the game's data by 0xd0bf10) and the player level
with 0xd20d54. Below it, it builds the locked landing page (0xa9a924,
`OnlineMultiPlayerLandingPage.xml`, `GAMETEXT_OMP_UNLOCK_DRIVER_LEVEL`
"Reach Player Level [nLevel] to unlock Online Multiplayer"; the level in
`GAMETEXT_OMP_LOCKED_ERROR` is 6) instead of the OMP screens. 0x10b11f0
can replace the level with `omp_unlock_level_override` when
`override_client_unlock_levels` is true, but both are Firebase Remote
Config keys (as `wtt_championship_unlock_level_override`,
`analysis/weekly-time-trial.md`), so no server of ours can send them.

| Address | Develified | Patched |
|---|---|---|
| 0xa99cac | `aa 01 00 54` `b.ge 0xa99ce0` (level reached → OMP) | `0d 00 00 14` `b 0xa99ce0` |

Other users of the level: 0x9e2ba0 (the "You have unlocked Online
Multiplayer!" pop-up, left as is), 0x1477634 / 0x1477718 (compare the
whole economy object, not the level check). The invite path (0xf7a1dc,
`GAMETEXT_OMP_LOCKED_ERROR`) has its own checks, not the level.

Check, undo, patch sites: `rr3_omp.py check LIB` (`nolevel: develified /
patched v1`); `rr3_omp.py patch IN OUT --parts nolevel --restore`;
`rr3_omp.py,nolevel-v1` in `tables/lib-patch-sites.csv`. Test:
`tools/tests/rr3_omp_test.py`.

## 10. Master build allowlist (`rr3_mp_server.py` v0.17)

`--build-allowlist FILE` enables exact build-label checking on the master
server. It shares the same line format and `BuildAllowlist` implementation
as `rr3_cc_server.py`: UTF-8, one `PRR bNN-channel` label per line, with
blank lines and `#` comments ignored. The file is loaded at startup and
checked at most once per second when a build check runs. Invalid/missing
files after startup produce an empty in-memory set, which denies all labels.

On a reliable DataPacket whose payload is message 25, the server reads the
length-prefixed build/version text at payload offset 13 and extracts the
single bracketed PRR label. If the label is absent or is not allowlisted,
the server sends the transport DataAck already required by fmRUDP, removes
the master connection, and does not send message 26 (the game-server list).
The default without the option still sends message 26 as before.

This only gates endpoint discovery through the master. The subsequent game
connection uses a new fmRUDP connection and current game-server messages do
not carry the build label. Existing races and direct connections to the
game-server port are not stopped by this v0.17 option. No client patch or
APK build is part of this change.

## How this was found

1. `strings -t x` on the develified lib, search for `leaderboard`, `cloudcell`,
   `matchmak`, `MasterServer`, `SubSync`.
2. `llvm-objdump -d`, then a small script that pairs `adrp` + `add`/`ldr`
   to find which code uses each string or table.
3. Relocations (`readelf -r`) to read pointer tables in `.data.rel.ro`
   (host table) and to go from RTTI names to vtables.

[Summary](../multiplayer.md)
