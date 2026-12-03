# Online Multiplayer: how the game picks its race server (research, 2026-10-19)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Resume here (2026-10-22, paused by Tom)

> **Superseded (2026-11-04):** this handoff is history (MP v0.10 / CC v5.4). The versions running today are in `docs/server-box.md`; the FinishedMatch reply, own name (`username@v5`) and build gate are done and confirmed (#259, 2026-11-03); what is still open is in #86, #256–#258 and #259.

**Paused 2026-10-22.** Two phones race each other on our servers (grid,
driving, relay, positions, results screen). Open, in order: the
FinishedMatch 10532 reply (DNF and the spinning rating), the phone's own
name ("Guest"), the idle disqualification limits (Tom to choose), the
`/time` request (waits for an https server on 443). Sections at the
end of this file, from "Test of v0.9" on. Tools: `rr3_mp_server.py`
v0.10, `rr3_cc_server.py` v5.4 (PR #148).

Issue #86 holds the plan and the questions. This section is the handoff:
where things stand, how the pieces fit, what to do next. Every finding is
in the sections below (newest at the end of the file); user-facing docs:
[docs/multiplayer.md](../docs/multiplayer.md) and
[details](../docs/details/multiplayer-details.md) §5-7.

### How it fits together (Tom's test setup)

| Piece | Where | Listens / talks to | Answers / does |
|---|---|---|---|
| Phone, build **b34** (confirmed) | Tom's phone, Tailscale | Cloudcell to `198.51.100.8:8080` (http, `rr3_cc_local.py`; APK needs `rr3_cleartext.py`); OMP to `198.51.100.8` UDP **60000** (`rr3_omp.py` part `host`), from its own UDP port 60002 | social log-in check skipped for OMP (`rr3_omp.py` part `nosocial` v2) |
| `rr3_cc_server.py` **v5.4** | Tom's PC, TCP 8080 | `POST /CC_Sync.php` | leaderboards, results, ghosts, **OMP schedule 10536** and **StartMatch 10626** (confirmed; FinishedMatch 10532 not answered) (`--omp data\rr3-omp-schedule.json --omp-data onlinemp.dat`) |
| `rr3_mp_server.py` **v0.10** (was v0.5), master | Tom's PC, UDP **60000** | fmRUDP from the phone | Init -> InitAck, Data -> DataAck, Ping -> PingAck, ClockSync -> ClockSyncAck; hello (msg 25) -> **game server list (msg 26) = this PC : 60001** |
| `rr3_mp_server.py` v0.10, game server | Tom's PC, UDP **60001** | fmRUDP from the phone | room join (36), player count (59); roster (6, names, unique ids, grid) and race start (8) when 2 phones (`--min-players`) are in; relay of every other message (55); start time (61) after the intros. **Confirmed** with two phones (2026-10-22). v0.11 (confirmed 2026-10-22): relays only 7, 9, 10, 12, 14, 15, 35, 54 at their sizes, checks connection ids, forgets silent phones (`analysis/server-safety.md` section 7); v0.12 (untested) adds 57 (penalty, 6 bytes) |

Firewall on the PC: UDP 60000 and 60001 inbound. Logs (since v0.5 only
with `--save`): `tools/logs-mp/`
(may hold ids: never in the repo).

Race Now order: schedule (already synced on :8080) -> connect to :60000,
hello -> we send "go to :60001" -> the game should leave the master and
connect to :60001 -> lobby join -> (nothing answers) -> waits / error.

### Status

| Step (issue #86 plan) | State |
|---|---|
| 1 research (Q1, Q4, Q5, Q7) | done |
| 2 schedule reply (`rr3_cc_server.py` v5.0 `--omp`) | **confirmed** on two phones: card "Tournament ends in 7 days", tracks rotate (~5 min), car group 1 shown |
| social log-in (Q8, `rr3_omp.py nosocial` v2, b33) | **confirmed**: Race Now reaches car select (car lent if not owned) and matchmaking (name "Guest") |
| 3 master server address (Q6, `rr3_omp.py host`, b34) | **confirmed**: the game's UDP reaches our PC |
| 4 recorder / transport (`rr3_mp_server.py` v0.1, v0.2) | **confirmed**: handshake accepted, hello received, keep-alives acked |
| 5 master server reply (v0.3, msg 26) | **confirmed** (b34, 2026-10-21): the game moves to :60001 |
| 5 game server (lobby, race) | **confirmed with two phones** (v0.10, 2026-10-22): lobby, StartMatch, start lights, both cars on the grid, driving, other car visible, positions, results screen |
| community server (b37, devel's box, UDP 62000/62001, v0.13) | **confirmed 2026-10-26**: two-phone race on `servers.example.org` |
| 6 race end (FinishedMatch 10532, results) | **open**: results screen shown, but "DNF" and the rating spinner (10532 not answered) |
| idle disqualification | traced (0x10045b8, 15 s); debug menu OMP > Disable Idle Disq; longer limits not decided |
| OMP card time | traced (`/time` unanswered on 443); debug menu Time > Override Server Time; not needed for racing |

### Next steps, in order

1. ~~Test v0.3~~ **done 2026-10-21**: the game takes our game server list,
   connects to :60001, joins a public room (36) and polls the player
   count (59). Every message: section "Q2 (part): game server messages".
2. ~~Decode the lobby join~~ **done** (same section). Q3: **relay** (the
   server forwards each player's messages in message 55). The join strings
   listed here before ("SendJoinRequest ...", "ObserverList updated")
   belong to `P2PLanComm`, the local Wi-Fi mode, not to online.
3. ~~Read `LOBBY_SETTINGS`, write and test v0.4~~ **done** (v0.5 test
   2026-10-21, section "Test of v0.5 with one phone" at the end): the
   roster (with the leaderboard name) and the race start are accepted; the
   game then sends **StartMatch 10626** and closes the game server
   connection. ~~Q9, the StartMatch reply~~ **decoded** (section "Q9:
   StartMatch 10626"): our server sends 503; a good reply needs a match
   id, track, laps and the week id echoed, **and another player in the
   room**. Decided (Tom, 2026-10-21): the schedule's current race, test
   with two phones (phone A and phone B). **`rr3_cc_server.py` v5.2 written**
   (untested): the current race is picked with the game's own rotation
   (section "Which race is current" below). Two-phone test 2026-10-21:
   both names listed, then "Duplicate players": the OMP phone reads the
   roster with 0xbad530 and needs a unique id per slot (section "Test with
   two phones ..."). **`rr3_mp_server.py` v0.6 written** (untested): the
   member id as unique id. Tested 2026-10-21: both phones load the race
   and wait on the grid (section "Test of v0.6 with two phones").
   **`rr3_mp_server.py` v0.7 written** (untested): relays every message
   after the roster in msg 55 (section "Race start, position relay and the
   pop-up's track"); `rr3_cc_server.py` v5.3 logs the rotation. **Next:
   the two-phone race test**, and the track data (pop-up vs server, three
   or more matches at different seconds of the slot; how to collect it:
   `docs/multiplayer.md`, "What we'd need next" item 2). Tested 2026-10-21
   (section "Test of v0.7 ..."): relay works, start lights shown, no start
   time (`SET_COUNTDOWN` needed); phones' rotation phases differ.
   **`rr3_mp_server.py` v0.8 (sends `SET_COUNTDOWN`) and
   `rr3_cc_server.py` v5.4 (one event window for every phone) written**
   (2026-10-22). Tested: the lights and the race start work; both cars
   are off the grid (section "Test of v0.8 / v5.4 ..."): the roster needs
   grid positions (flag bit 22). The OMP cards are frozen per phone.
   **`rr3_mp_server.py` v0.9 written** (2026-10-22, untested): bit 22,
   grid position = slot. Tested 2026-10-22 (section "Test of v0.9 ..."):
   phone B (grid 1) on pole and driving, phone A (grid 0) in the air:
   grid places count from 1. **`rr3_mp_server.py` v0.10 written**
   (untested): grid = slot + 1. Tested 2026-10-22: **both cars on the
   grid, both drive, smooth, positions follow the race** (section "Test
   of v0.10 ..."). **Next:** the FinishedMatch 10532 reply and the
   results; the idle disqualification limits (section "The idle
   disqualification", Tom to decide). The OMP card time: debug menu Time > Override
   Server Time (section "Debug menu Time ..."); keeping it on is open.
   **Next (proposed): `rr3_mp_server.py` v0.9 with grid positions.**
4. **Later, needed for a real race and for the goal (as close to the old
   OMP as possible):**
   - StartMatch 10626 reply (Q9, reader 0xce76a8) on `rr3_cc_server.py`;
     FinishedMatch / Disconnection 10532, MemberStatus 10548, pending
     matches 10785 (section "Q5").
   - OMP leaderboard: 10477 with payload `2, 2, week, 0, a, b, 0, 0`
     (type 2 = OMP, inferred) currently gets the Time Trial test rows.
   - Player name: matchmaking shows "Guest" (the social name we skip);
     use the leaderboard username (`rr3_username.py`) instead.
   - Schedule fields still guessed (Q10): rewards, laps per race, the
     track rotation time (field 19, found 2026-10-27), car group per
     league (fields 4-6 = leagues 1-3, found 2026-10-27; section "Car list
     per league").
   - ~~Community server~~ **done 2026-10-26:** devel's box
     `servers.example.org` (DNS-only, not `rr3.example.org`, which is behind
     Cloudflare), master server UDP 62000 (`rr3_omp.py --mp-port 62000`),
     game server UDP 62001, `rr3_mp_server.py` v0.13; b37 raced two
     phones there.

### Builds of this work (tables/builds.csv)

b32 failed (nosocial v1), b33 confirmed (nosocial v2), **b34 confirmed**
(b33 + host 198.51.100.8). Base for all: b30 rebuilt from develified with the
tools (md5 matched). Every APK for an http server needs the
`rr3_cleartext.py` lines (docs/commands.md template 1).

### Files and method

- Game data in the repo: `game/data/onlinemp.dat.nct`,
  `game/Tracks/ttk.dat.nct`, each with a decrypted copy
  (`tools/rr3_nct.py IN OUT`). Copy again from a phone with
  `./rish -c 'find /sdcard/Android/data/com.ea.games.r3_row/files -iname "onlinemp.dat*" -o -iname "ttk.dat*" | while read f; do cp "$f" /sdcard/Download/; done'`.
  Track ids: the number at the end of each file name in
  `.depot/Tracks/data/` (e.g. `spa-circuit-noon-26`).
- **Method** (scripts were throwaway): `llvm-objdump -d` of the develified lib
  (`gunzip -c game/develified-libRealRacing3.so.gz`); pair `adrp` + `add`/`ldr`
  to find code using a string, GOT slot or vtable; `readelf -r` /
  `.rela.dyn` for pointer tables and vtables (RTTI name -> typeinfo ->
  vtable); jump tables: u16 entries x4 from the `adr` base. **Search
  callers with the full list** (`grep -c` first): a cut-off list cost a
  build (b32).
- Debug menu entries that affect OMP are on #44's risky list.

Issue #86, research step 1: questions Q1 (does `GET_PVP_SERVERS` pick the
race server?) and Q4 (UDP port). Static analysis of the **develified** lib
(develified, RR3 14.0.1, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
Nothing tested on the network. Background:
[docs/multiplayer.md](../docs/multiplayer.md),
[docs/details/multiplayer-details.md](../docs/details/multiplayer-details.md).

## Short answer

- **Q1: No.** The `GET_PVP_SERVERS` reply only feeds `PingTestService`, a
  network-quality telemetry test. It never reaches the connect code.
- The **master server** host always comes from the getter 0xbb4450: the
  override string if its flag is set, otherwise the hard-coded 6-entry table.
- The **game server** (lobby and race) is whatever the master server tells
  the game: the reply carries a name, an address string and a port. So once
  the game reaches our master server, our server decides where the race
  runs. Only the master server address needs a lib patch.
- **Q4: port 60000** for the master server, confirmed in code. The game
  server port comes from the master server reply.
- Table 0 / table 1 is a **China switch**: debug item 298
  `Uncommon|Deprecated|CRI|Is In China: `. Normal players get table 0
  (inferred: the automatic check is not fully traced, see below).

## 1. `GET_PVP_SERVERS` goes to the ping test only

- Reply callback 0xbc0a40 (`PingTestService::PerformGetServerSync` lambda
  `$_1`, signature `void(const vector<pair<string,int>>&)`): copies the
  (host, port) list into the service at +0x8 (`m_vPingTestList`), sets the
  halfword at +0x4 to 0x0100, logs `... subsync has returned a list size: %u`
  (0x38db3e, only when the byte at 0x1f98420 is set), then refreshes the
  debug menu label (0xe32728).
- Every string the `PingTestService` code uses (0xbbb000-0xbc1400) is about
  the test itself: server variables `PingServer*` (`PingServerTestEnabled`,
  `...Count`, `...FrequencyMS`, ...), `wifi` / `ethernet`, and one
  telemetry event `Network Test` with fields `server_ip`,
  `packet_response`, `connection_type`, `connection_type_detail`,
  `average_fps`, `test_interrupted`. No string or call there is about
  matchmaking or connecting.
- A failed `GET_PVP_SERVERS` is retried (`... subsync has timed out.
  Retrying.`, 0xbbc924). Whether a failed ping test blocks the OMP menu is
  part of Q5 (not looked at yet).

## 2. Master server connect

All callers of the host getter 0xbb4450:

| Caller | What it does |
|---|---|
| 0xf764c4, 0xf769b4 | Matchmaking start: host from 0xbb4450 straight into 0xff2274, which calls `ConnectInternet` 0xbb0ed8 |
| 0x12e2a1c | Debug menu connect (`OMP|MP Server:`) |
| 0xe32e40 | Debug menu label: only displays the current host |

Getter 0xbb4450, re-read (same as the details doc): if `[GOT 0x1f6fb90]`
is non-zero, return the override string (`[GOT 0x1f6fbd0]`); otherwise
`i = counter % 6` (counter at `[0x1fb2688] + 0x10cf8`, stored back) and
return `table[env][i]` (`0x1f983c0 + env*0x30 + i*8`), with
`env = 0xcd6b68() & 1`.

Two more readers of the same table, both via 0xcd6b68: 0xbb4424 returns
entry 0 of the current table; 0xbb3d30 runs a reachability check named
`Online Master Server` (0x450f14) on entry 0.

`ConnectInternet` 0xbb0ed8 (`this`, `const char *host`):

1. 0x1465060(addr, family 2 = AF_INET, host, port **60000**,
   `mov w3, #0xea60` at 0xbb0f88): `inet_pton` on the host, so a literal
   IPv4 address works as is.
2. If that gave no address (family 0, test 0x14654e4), 0x1464e68(addr, host,
   port **60000**, 0xbb1020): `getaddrinfo`, so a host name works too.
3. Address copied to `this+0x328`, socket set up (0x1463ba8), log
   `%s> MasterServer Connect` (0x3b8c27), state `[this+0x314] = 1`.

So any host string we put in the table, a name or an IP, is used on port
60000. Transport is UDP (inferred from the `fmRUDP` class names; the
socket type was not read).

## 3. Game server comes from the master server

- Master server packet handler around 0xbb2700-0xbb28cc: resolves the
  received address with 0x1464e68 (the same `getaddrinfo` path, port
  from the packet), logs `Received primary server: %s address: %s prt: %d`
  (0x459bf4, a name, the address and a 16-bit port), clears the old list,
  logs `Received server list: %d servers` (0x448737), then calls the
  game-server connect 0xbb1210.
- 0xbb1210 (`this`, address): logs `%s> Connecting to Game Server: %s`
  (0x4269d6) and `Connecting to game server: %s` (0x3b8c41), stores the
  address at `this+0x3c0`.
- Other callers of 0xbb1210: 0xbb3064, 0xbb350c (0xbb350c is in the code
  next to `Unknown Packet` 0x4269b7, likely the packet dispatcher) and
  0xff2848 (`JOINING_PRIVATE_ROOM`, `Game Server`). Their address source was
  not traced, but none is in the `PingTestService` code.
- `Didn't receive game server list` (0xbb3738) is logged after a check of
  the override flag 0x1f6fb90 (what triggers that path was not traced).

The packet layout (Q2) was not decoded; that is the next research step.

## 4. Table 0 or table 1: the China switch

Selector 0xcd6b68:

```
if (app->vfunc[0x148]()->vfunc[0x78]())  return 1   ; not traced
mode = [0x1f9bdc0]                       ; GOT 0x1f6e6c0
if (mode == 1) return 1
if (mode == 2) return 0
return ([[0x1fb2688] + 0x10500] + 0x58 -> +0x58) == 3   ; not traced
```

- The only write to 0x1f9bdc0 is 0xa7134c, which cycles it 0 -> 1 -> 2 -> 0
  and refreshes the label. 0xa7134c is the handler of debug item **298**
  (member-pointer table 0x1e78b70 + 298*16 = 0x1e79e10), whose label
  (slot 298 of the label array, written at 0xe1ce40) is
  `Uncommon|Deprecated|CRI|Is In China: ` (0x4171b2). So 0 = automatic,
  1 = force China (table 1), 2 = force not China (table 0).
- Table 1 is therefore the China list (`be01prr3mp01` first). Table 0 is
  the normal list (`0037-mp6` first). Inferred: a normal player outside
  China gets table 0; the two automatic checks were not traced.
- Both tables hold the same 4 hosts plus the 2 raw EA IPs, only the order
  differs. For a patch, all 12 entries (or the 6 strings they point to)
  must lead to our host.

## Consequences for issue #86

- Step 2 (point the game) is needed: the master server address has to be
  patched. The `GET_PVP_SERVERS` route doesn't work.
- Only the master server address needs patching. The game server address
  is ours to hand out from the master server reply.
- Patch options to weigh in the design (not decided): rewrite the table
  strings or their `R_AARCH64_RELATIVE` addends, or make 0xbb4450 return
  the override (flag 0x1f6fb90, string 0x1f98330) filled with our host.
  Run `tools/rr3_patch_sites.py find` on whatever is picked.
- Port 60000 is fixed in code; our master server must listen on UDP 60000
  (or the two `mov #0xea60` are patched too).

## How this was found

`llvm-objdump -d` of the develified lib; a script that pairs `adrp` + `add`/`ldr`
to find code using a string or GOT slot; `readelf -r` for the debug menu
handler table and GOT targets; the label array layout from
[analysis/debug-menu.md](debug-menu.md).

# Q5: what the game needs before it connects (research, 2026-10-19)

Same lib, static analysis only. Short answer: **one Cloudcell reply, the
OMP schedule (subsync 10536)**, plus two checks on the phone. None of the
other OMP subsyncs is needed before the master server connect.

## Order of checks

1. **Schedule sync 10536** (`OnlineMultiplayerScheduleSync`, vtable
   0x1ea0600; sent by `OnlineMultiplayerSchedule::SyncData` 0xf753d4,
   already seen in our captures as `10536/4977`). Its result decides the
   OMP card: no or failed reply = `GAMETEXT_OMP_NO_EVENT`, reply status 1 =
   `GAMETEXT_OMP_MAINTENANCE`, a reply that fails validation =
   `GAMETEXT_OMP_VERSION_ERROR` (card 0xaa06d8, state read by 0xf75230).
2. **Social login** (0xcd8578): at least one social account on the app's
   social object (`[GOT 0x1f6d5d0]+0x28`, providers at vfuncs 0x10 / 0x38 /
   0x58) must report "logged in", otherwise
   `GAMETEXT_OMP_SOCIAL_MEDIA_NOT_AUTHENTICATED` (task 0xf373a8). Which
   networks these are (Facebook, Google Play, ...) was not traced. This is
   on the phone (Java side), not our server.
3. **Schedule not expired** (0xf747bc, 0xf81eb8, 0xf81f18), else
   `GAMETEXT_OMP_DISCONNECTED_SCHEDULE_EXPIRED`.
4. **Car not servicing** (0xca4f20), else `GAMETEXT_OMP_CAR_IS_SERVICING`.
5. `StartMatchmaking` 0xf7608c: with the "dedicated servers" byte 0x1f81594
   (starts as 1 in `.data`, toggled only by debug 0xbb4410) it goes to
   0xf766ac (or 0xf761a0 when a list at `+0x58` is not empty), both of which
   connect to the master server (section 2). With the byte at 0 it logs
   `No valid matchmaking system available`.

## Other OMP subsyncs: all after the connect, or optional

| Type | Class | When | Gates the connect? |
|---|---|---|---|
| 10536 / 4977 (2637 if byte 0x1f81594 = 0) | ScheduleSync | menu, then every 1200 s or when the event expires | **Yes** |
| 10768 / 0 | PingTestGetServersSync | only if server variable `PingServerTestEnabled` | No (telemetry, section 1) |
| 10785 / 5070 | `SyncPendingMatches` (0xf755e4) | only when the pending-match list `+0x6a8` is not empty | No |
| 10548 / 1731 | MemberStatusSync (ctor 0xce9f6c) | from 0xf76bf8 only when its first argument is set; the connect paths pass 0 | No |
| 10626 / 2218 | StartMatchSync (ctor 0xce738c) | from the match-creation handler 0xf771c0 (`Duplicate Players` check), i.e. after the game server formed a match | No (needed later, reply not decoded) |
| 10532 / 5431 | FinishedMatch / Disconnection (ctors 0xce8a14, 0xce9e84) | race end, disconnect | No |

10785 reply (0xf840b8): `u32 n`, then `n` match ids to drop from the
pending list. An empty answer leaves the list alone.

## 10536 schedule: request and reply

Request: no payload (writer 0xf710f0 sends only the type pair).

Reply reader 0xf711fc, inside the normal Cloudcell reply (u32 size +
bytes per subsync, see `docs/details/cloudcell-sync-format.md` 3). One
fixed record, all u32 little-endian; "str" = u32 length + bytes (no 0).
`S` = the schedule record (copied to the schedule object at `+0x70`).
Meanings marked (?) are guesses from the debug log
`OnScheduleSyncComplete: OK week %d track %d laps %d reward %d`
(0x12e35d8: week = S+0, track = S+4, laps = the word at S+0x20, reward = S+0xb0)
and from the checks below.

| # | Type | Goes to | Meaning |
|---|---|---|---|
| 1 | u32 | - | version, **must be 4** (else the value is returned as the status) |
| 2 | u32 | S+0x00 | week / schedule id; must not be -1 |
| 3 | u32 | S+0x90 | seconds the event lasts after the sync (expiry: sync time + this < server time) |
| 4-6 | str ×3 | car lists S+0x48, S+0x60, S+0x78 | car group keys, looked up in the map at schedule `+0x288` (0xf83d9c); a key that is not found makes the reply invalid; empty = no list. **One list per league** (1, 2, other), not per race: see "Car list per league" below |
| 7-16 | u32 ×10 | protected ints, array at S+0x98 (stride 0x18) | (?) rewards per place |
| 17 | u32 | S+0xb0 | (?) reward; if 0, the protected int at S+0xf0 (#38) must be non-zero |
| 18 | str | S+0xb8 | unknown |
| 19 | u32 | S+0xd0 | **race rotation period** in seconds; below 1 = 300 s (0xf74168, section "Which race is current") |
| 20 | u32 | S+0x04 | track id 1, must exist (0x1422da4) |
| 21-23 | u32 ×3 | S+0x20, +0x24, +0x28 | (?) laps and settings for track 1 |
| 24 | u32 | S+0x08 | track id 2, must exist |
| 25-27 | u32 ×3 | S+0x2c, +0x30, +0x34 | (?) settings for track 2 |
| 28 | u32 | S+0x0c | track id 3, must exist |
| 29-31 | u32 ×3 | S+0x38, +0x3c, +0x40 | (?) settings for track 3 |
| 32-36 | u32 ×5 | second block, copied to schedule `+0x1a8` (0xf75764) | 32 "Player Group" (`+0x1a8`), **33 Player Rating** (`+0x1ac`, the card's CURRENT RATING), **34-36 players racing per league** (`+0x1b0/+0x1b4/+0x1b8`; the card shows 34 as CURRENTLY RACING). Found 2026-11-18, [omp-card-leagues.md](omp-card-leagues.md) |
| 37-40 | u32 ×4 | protected ints S+0xd8, +0xf0, +0x108, +0x120 | Elo Gold reward: offset, div, min, max (the card's REWARD; section "The OMP card's CURRENT RATING", 2026-11-17) |
| 41-43 | u32 ×3 | S+0x10, +0x14, +0x18 | unknown |
| 44 | u32 | S+0x1c | second expiry: sync time + this < server time = expired (0xf81eb8) |

Validation (0xf75238): week ≠ -1, track id 1 ≠ 0, the three track ids
exist, the S+0xb0 / S+0xf0 rule, and every car in the three lists resolved.
After it: status 4 = OK, kept for 1200 s (then re-synced) or until the event
expires.

Not traced: what the map at schedule `+0x288` holds (the schedule code
also loads `data/onlinemp.dat.nct`, 0xf729dc, probably its source), the
valid track ids, and the protected-int format (0xb5741c / 0x992518).

## Consequences for issue #86

- The leaderboard server (`rr3_cc_server.py`) has to answer 10536 with a
  valid record before the OMP card shows anything but "no event". This is
  testable on its own, without any UDP server: the card should change.
- The social-login check is on the phone and may block OMP even with a
  good schedule. Not tested.
- StartMatch (10626) is the next reply needed, after the game server.

# Q7 (part): `data/onlinemp.dat.nct` (decoded 2026-10-19)

File from Tom's phone (game data, not in the repo), decrypted with
`tools/rr3_nct.py`: 18,395 bytes, `RRCE` format, read by loader 0xf7284c
(the one that fills the car-group map at schedule `+0x288`; a car id it
can't find logs `Failed to find car from the online multiplayer data: %d`).

Layout (little-endian, string = u32 length + bytes):

1. `RRCE`, u32 version **5**.
2. u32 group count (**395**), then per group: string key, u32 n, n u32 car
   ids. All car ids are in `tables/car-index.csv`.
   - 13 `LEAGUE_A_*` groups (e.g. `LEAGUE_A_GT1_1998` = cars 194, 286, 285;
     `LEAGUE_A_GTE_2016`, `LEAGUE_A_MAX_PR_91`, `LEAGUE_A_MODERN_F1`).
   - 382 `OMP_V<version>_TOURNAMENT_<nnn>` groups, from `V650` to `V1370`,
     3-8 per version (e.g. `OMP_V1370_TOURNAMENT_008` = cars 184, 182, 473).
3. u32 setting count (25), then per setting: string key, u32 value:
   `league_b/c_race_unlock_count` 10, `event_reward_RD_A/B/C` 2000 / 1500 /
   1000, `event_rewards_FAME_A/B/C` 300 / 225 / 150,
   `matchmaking_min_players` 2, `enable_post_race_join_lobby` 0,
   `results_sync_repeat_time(_max)` 5000 / 10000,
   `car_collision_force_percentage` 45, `corner_cutting_penalty` 2,
   `corner_cutting_angle_tolerance` 14, `show_opp_penalty_ui` 1,
   `enable_opp/player_penalty_ghost` 0, `revert_to_gamecenter_omp` 0,
   `enable_slipstreaming` 0, `enable_new_interpolation_logic` 1,
   `enable_quick_post_race_flow` 0, **`disable_omp` 0**,
   `enable_server_latency_fix` 0, `enable_pre_race_quit_penalty` 1.
4. 260 more bytes: counted blocks of floats (e.g. `8, 1, 1.0 ×7`,
   `2, 0, 0.5, 0.7, 0.75, ...`). Not decoded.

So the three schedule strings (#4-6) are keys from this list, e.g.
`OMP_V1370_TOURNAMENT_006`. Three lists and the A/B/C rewards suggest the
three leagues A, B, C (inferred).

`data/early_access_track.dat.nct` (1,717 bytes, `RRCE` v1) was also
checked: only the Sebring early-access promo (text keys and image paths),
no track ids.

Still open: valid **track ids** for the schedule. They are numeric; the
lookup 0x1422da4 compares each track's id (protected int at track `+0x30`).
Probable source: `trackVariationList.txt` (string at 0x411524), not read yet.

# Q7 (rest): track ids from `Tracks/ttk.dat.nct` (decoded 2026-10-19)

The track list file is `.depot/Tracks/ttk.dat.nct` (opened by 0x10b08dc;
the lib also tries `/res/Tracks/ttk.dat.nct`). `trackVariationList.txt`
is not an input: 0x1402dc4 writes it as a debug dump next to
`tierIdList.txt` and `eventIdList.txt`.

Decrypted with `tools/rr3_nct.py` (6,528 bytes, no `RRCE` header): u32
version 1, u32 count **163**, then per track u32 **track id** + string (a
32-character hex md5, the collision hash checked by game_share.cpp:2126;
variations of one layout share a hash). Track ids:

21, 22, 24, 26, 29-32, 38-47, 49-57, 59, 60, 62, 64-104, 111-116, 122,
126-128, 130, 133-136, 139-169, 171-216.

These are the ids the schedule's track lookup 0x1422da4 can find (it
compares each loaded track's `ID`, protected int at track `+0x30`). Which
id is which track is not in this file: the per-track definitions (keys
`ID`, `File_Name`, `Home_Dir`, `Variation_Dir`, `Display_Name`,
`Playable_Track`, ..., key table 0x1ed3788, parser 0x141b1e0) were not
read. For a first schedule test any id above should pass; the OMP card
then shows which track it is.

# Q8: the social login check (research, 2026-10-21)

Develified lib (develified, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
static analysis. Tom's test (docs/multiplayer.md, "Test result") showed
"Please log in to a social network account to enter Online Multiplayer"
on Race Now. Short answer: **the check wants Facebook, Google Play Games or
Apple Sign In**; none can work on our re-signed APK (inferred, see below),
so OMP needs a lib patch. **Three OMP paths** show the pop-up; one
instruction in each skips it for OMP only (0xf37448, 0x149ae2c,
0x14ca1bc). The first write-up found only 0xf37448 (the caller list was
cut short); b32 with only that one still showed the pop-up on Race Now.

## The check: 0xcd8578 "logged in to any social account?"

`app = [GOT 0x1f6d5d0]`, `social = app+0x28` (class `cc::social::SocialMedia`,
vtable 0x1f66df8). Its vfuncs 0x10 ... 0x58 are one-liners
`GetManager(type)` (vfunc 0x60, 0x1d064dc: the manager in a vector at
`+0x8`, index = type). The check asks `manager->vfunc 0x30` (logged in) of:

| Order | Social vfunc | Type | Manager (type from the manager's own `mov w0, #type; ret` vfunc) | When |
|---|---|---|---|---|
| 1 | 0x10 | 0 | Facebook (`cc::social::facebook::FacebookManager`, vtable 0x1f61548) | always |
| 2 | 0x38 | 12 | Google Play Games (`google::GooglePlayManager`, vtable 0x1f62668) | only if `[[GOT 0x1f6d5d8] + 0x10500] + 0xe4` == 1 (not traced) |
| 3 | 0x58 | 13 | Apple Sign In (`apple::AppleSignInManager`, vtable 0x1f67520) | only if `app->vfunc 0x158()->vfunc 0x58()->vfunc 0x18()` (not traced) |

It returns true if any of them is logged in. Other types, for reference:
1 Twitter, 3 Game Center, 6 Google+ (types 0, 12, 6, 3, 13 are the five
social id blocks in every Cloudcell request header).

Why none can pass on our APK (inferred, not tested): Google Play Games
sign-in is tied to EA's app signing certificate, and develified.apk is
re-signed; Facebook login goes through EA's Facebook app; Apple Sign In is
for iOS.

## Who calls it

**36 callers** (0xcd8498 is a sibling check with 35 callers, not traced).
Most are not OMP: friends tab of the leaderboards (0xda2aac, 0xda307c), LTS / TTC
(0xc4149c, 0xc417b4, 0xdcabec), Race Teams (0xeade70, 0xfa9444 ...
0xfc5480), achievements (0xd3e680), garage (0xe6c75c), a login popup
(0xa32194), cloud save toaster (0x13a12ac), 0x150fd38 (no strings
nearby). **Patching 0xcd8578 itself would make all of these think a
social account is logged in** and then call the social APIs; not
recommended.

OMP callers:

- **0xf37444, the OMP entry task 0xf373a8** (Race Now). Flow:
  1. A bypass flag at task `+0x20` is set when (a) byte `ctx+0x114f6` is 0
     or `ctx+0x11c78` != 0x18, or (b) `0x14654e4(omp+0x4e0)` is false and
     `omp+0x578`, `omp+0x58c` are both non-zero (`omp = [GOT 0x1f6dac0]`).
     Meaning not traced; the flag was clear in Tom's test.
  2. `bl 0xcd8578` at 0xf37444, then **0xf37448 `tbnz w0, #0, 0xf37454`**
     (bytes `60 00 00 37`): logged in goes on to 0xf37454; else the flag
     decides, and with the flag clear 0xf37570 shows
     `GAMETEXT_ONLINE_MULTIPLAYER_CAPS` /
     `GAMETEXT_OMP_SOCIAL_MEDIA_NOT_AUTHENTICATED` (the popup Tom saw).
  3. 0xf37454 on: schedule expiry (0xf747bc, 0xf81f18, 0xf81eb8) and car
     servicing (0xca4f20), then matchmaking.
- **0x149ae28, OMP event screen** (function 0x149ade0; runs when the
  screen's state `+0x2d0` is 3; state 4 goes elsewhere): `tbz w0, #0,
  0x149afb0` at **0x149ae2c** (`20 0c 00 36`) jumps to the pop-up with
  `GAMETEXT_LOGIN` / `GAMETEXT_LATER`; logged in falls through to
  0x149ae30 (the same expiry / servicing texts follow). Probably the Race
  Now press (inferred from the Later / Login buttons in Tom's screenshot).
- **0x14ca1b8, OMP launch from car select** (strings `CarSelectScreen`,
  `GAMETEXT_ONLINE_REQUIRES_AN_INTERNET_CONNECTION`,
  `GAMETEXT_ONLINE_MULTIPLAYER_REQUIRES_4G`): after a network check
  (0xcd80c0) and two more (0xcd9380, 0xcd0c28), `tbz w0, #0, 0x14ca29c` at
  **0x14ca1bc** (`00 07 00 36`) jumps to the same pop-up; logged in falls
  through to 0x14ca1c0.
- 0xa9c818 (OMP event select screen): combines the result with 0xf75370
  into display flags for `GAMETEXT_OMP_EVENT_SELECT_TUTORIAL_CALLOUT` /
  `..._RETURNING_PLAYER_CALLOUT`. Display only.
- 0xf2faf4 (function 0xf2fad0): when not logged in it skips a request built
  by 0xce1d00 (a leaderboard sync, inferred). Not a gate.

## Patch: `rr3_omp.py` part `nosocial`

- v1 (b32): 0xf37448 `tbnz w0, #0, 0xf37454` (`60 00 00 37`) -> `b 0xf37454`
  (`03 00 00 14`). **Failed in game 2026-10-21:** Race Now still showed
  the pop-up.
- v2 (confirmed with b33, 2026-10-21): v1 plus 0x149ae2c and 0x14ca1bc `tbz` -> `nop`
  (`1f 20 03 d5`). `rr3_patch_sites.py find`: both free.

Every other feature keeps its own check.

Untested: whether matchmaking or the master server connect later needs a
social id or name (not traced; the Cloudcell header already carries the
Synergy and Android ids).

# Q6: how to point the game at our master server (research, 2026-10-21)

Develified lib (develified, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
static analysis. Short answer: **patch the table, not the override.** Point
all 12 table entries (`R_AARCH64_RELATIVE` addends in `.rela.dyn`) at one
string and write our host into that string. 9 addends + 1 string, every
reader covered, host up to 26 characters. Made as `rr3_omp.py` part
`host` (2026-10-21, untested in game).

## The host getter 0xbb4450

```
if ([[GOT 0x1f6fb90]] != 0)              ; override flag (int)
    return c_str([GOT 0x1f6fbd0])        ; override std::string
sel = 0xcd6b68()                          ; China switch, 0 or 1
i   = ctx[0x10cf8] % 6, stored back       ; round-robin counter
return [0x1f98370 + 0x50 + sel*0x30 + i*8]   ; runtime copy of the table
```

The runtime copy (0x1f983c0 table 0, 0x1f983f0 table 1, 6 pointers each)
is filled at start-up from `.data.rel.ro` 0x1e52b30 / 0x1e52b60, whose 12
slots are 0 in the file and set by the dynamic linker from 12
`R_AARCH64_RELATIVE` (type 1027) entries in `.rela.dyn`:

| `.rela.dyn` file offset | r_offset | addend = string |
|---|---|---|
| 0xa10d8 | 0x1e52b30 | 0x47ae0c `0037-mp6.cloudcell.com` (22) |
| 0xa10f0 | 0x1e52b38 | 0x47ae0c |
| 0xa1108 | 0x1e52b40 | 0x3b0293 `0037-mp3.cloudcell.com` (22) |
| 0xa1120 | 0x1e52b48 | 0x3c13e6 `be01prr3mp01.cloudcell.com` (26) |
| 0xa1138 | 0x1e52b50 | 0x38db19 `159.153.46.7` (12) |
| 0xa1150 | 0x1e52b58 | 0x3a7a1b `159.153.46.8` (12) |
| 0xa1168 | 0x1e52b60 | 0x3c13e6 |
| 0xa1180 | 0x1e52b68 | 0x3c13e6 |
| 0xa1198 | 0x1e52b70 | 0x3b0293 |
| 0xa11b0 | 0x1e52b78 | 0x47ae0c |
| 0xa11c8 | 0x1e52b80 | 0x38db19 |
| 0xa11e0 | 0x1e52b88 | 0x3a7a1b |

(Each entry is 24 bytes: r_offset, r_info, addend; the addend is the last 8.)
The five strings are used only by these relocations: no code `adrp`
reference, no other relocation into them, a 0 byte before each (no tail
merging with another string).

## Who reads the hosts

Not only the getter. Code using the runtime table copy directly:

- 0xbb3d20: ~~start-up reachability check~~ corrected 2026-10-25: the
  debug panel "Online Master Server" (0xbb3cfc), which lists all six
  entries and sets the counter to the one picked
  (`docs/details/multiplayer-details.md` §7.1).
- 0xbb4424: returns entry 0 of the selected table.
- 0xbb44e8: `getaddrinfo` on table 0 entry 0 (0x1f983c0), port 60000,
  stores the address family / first field at `[GOT 0x1f6fbe0]`.
- 0xbb4450 (getter, above): matchmaking connect 0xf764c4 / 0xf769b4 and
  the debug menu `OMP|MP Server:`.

(0x1e52a40, next to the tables, is a different list of 21 names, "Optimus
Prime" ... "Dagger", used by 0xbb416c: guest player names, not hosts.)

## The options

| | Override (flag + string) | Getter returns our string | **Table (12 addends + 1 string)** |
|---|---|---|---|
| Where | flag `[GOT 0x1f6fb90]` and `std::string` `[GOT 0x1f6fbd0]`, both in memory, set only by 0xbb40e0 (no normal caller) | first instructions of 0xbb4450: `adrp x0, S; add x0, x0, #lo; ret` | `.rela.dyn` addends + one `.rodata` string |
| Needs | new code that runs at start-up and fills a `std::string` (a code cave + a hook) | 3 instructions + a string | 9 addends (3 already point to 0x3c13e6) + the string |
| Covers 0xbb3d20, 0xbb4424, 0xbb44e8 | no (they read the table) | no | **yes** |
| Host length | any | any (string space) | up to 26 (the `be01prr3mp01.cloudcell.com` slot) |

**Recommended: table.** Set all 12 addends to 0x3c13e6 and write HOST +
NUL there (at most 26 characters, rest of the 27 bytes NUL). The China
switch and the round-robin counter then always land on our host. An IPv4
literal works (ConnectInternet 0xbb0ed8 uses `inet_pton` first, else
`getaddrinfo`); `198.51.100.8`, standing in for Tom's Tailscale address
(the same length), is 12 characters,
`rr3.example.org` 15.

`rr3_patch_sites.py find`: 0xa10d8 ... 0xa11f8 and 0x3c13e6 ... 0x3c1401
are free.

Port stays 60000 (`mov #0xea60` at 0xbb0f88, 0xbb1020; also 0xbb4504):
our master server listens on UDP 60000. A port option would need those
three instructions too; not needed for a first test.

Transport: the fmRUDP code (0x146xxxx, where the connect 0x1465060 is)
sends with `sendto` (0x146c808) and receives with `recvfrom` (0x146c71c),
so UDP (the "Transport is UDP" assumption, now read in code).

Untested: that the dynamic linker uses these RELA addends as they are (no
packed relocations in this lib: plain `.rela.dyn`, the slots are 0 in the
file, so it must).

# Q2 (part): the fmRUDP packets and the connect handshake (research, 2026-10-21)

Develified lib, static analysis, starting from the first datagram b34 sent to
our recorder (`00 02 00 00 00 a7 3f 70 93`, 9 bytes). Short answer: it is
an **InitPacket** (type 0, protocol version 2, connection id
0x93703fa7). The game waits for an **InitAckPacket** echoing the id,
`01 a7 3f 70 93`, from the address it sent to. Then it connects and sends
DataPackets, which must be acked.

## Packet classes and layouts

Classes `fmRUDP::*Packet` (RTTI). Each has a fixed size method (vtable
+0x18) and a writer/reader pair using a little-endian byte stream
(0x14627c4 init, 0x1462950 write u8, 0x1462a50 write u32, 0x146298c read
u8, 0x1462a8c read u32). First byte = type; the receive dispatcher
0x1467e34 switches on it (types 0-9, jump table at 0x523c8e).

| Type | Class | Size | Layout (after the type byte) | Writer / reader | Handler |
|---|---|---|---|---|---|
| 0 | InitPacket | 9 | u32 version (must be 2), u32 connection id | 0x146b740 / 0x146b7d8 | 0x146876c |
| 1 | InitAckPacket | 5 | u32 connection id (echo) | 0x146b890 / 0x146b910 | 0x1469878 |
| 2 | AbortPacket | 9 | u32 reason, u32 connection id | 0x146b9b4 / 0x146ba4c | 0x1469b04 |
| 3 | DataPacket | 10 + n | u32 id, u8 flags (bit 2 = reliable, 0x146bd08), u32 sequence, payload | 0x146bafc / 0x146bbb0 (growable stream 0x14630c8 u8, 0x1463398 u32) | 0x1468ce0 |
| 4 | DataAckPacket | 9 | u32 connection id, u32 sequence | 0x146bd14 / 0x146bda0 | 0x1469564 |
| 5 | PingPacket | 9 | u32, u32 | 0x146be60 / 0x146bef8 | 0x1468504 |
| 6 | PingAckPacket | 17 | u32 ping field 1, u32 ping field 2, u32 time (inferred), u32 0 | 0x146bfa8 / 0x146c070 | - |
| 7 | ClockSyncPacket | 1 | - | 0x146c130 / 0x146c19c | - |
| 8 | ClockSyncAckPacket | 9 | (not read: written with helpers not listed above) | 0x146c234 / 0x146c2b8 | - |
| 9 | BroadcastDiscoveryPacket | var | (local Wi-Fi discovery) | - / 0x146c4b4 | 0x1469e80 |

Our datagram: `00` Init, `02 00 00 00` version 2, `a7 3f 70 93` id
0x93703fa7 (random per connect, inferred).

## The handshake (the lib's own server side, used for local Wi-Fi races)

Init handler 0x146876c:
1. Not accepting connections -> **Abort reason 4** (0x1468b38).
2. `version != 2` -> **Abort reason 0** (0x1468bf8).
3. Finds or creates the connection for the sender's address (map lookup,
   compare 0x1465328), then sends **InitAck with the Init's id**
   (`ldr w1, [init, #0x18]` -> 0x146b890 at 0x14689c8) and raises an
   AcceptEvent.

InitAck handler 0x1469878 (the client side, what the phone runs):
- Looks up the connection by the **sender's address**. Unknown -> sends
  **Abort reason 3** with the ack's id.
- Known and state `+0xb8` == 0 -> state 1 (connected), 0x1466c10, queues
  a **ConnectEvent** (vtable `[GOT 0x1f6fbe8]`, event type 4). The ack's
  id is not compared in this path.

So the reply must come **from the address the phone sent to** (our
host:60000, i.e. the same socket) to the phone's source address
(port 60002 in the b34 test).

## After the connect

- Data handler 0x1468ce0: a reliable DataPacket (flags bit 2) is answered
  with **DataAck(connection `+0xbc`, packet sequence)** (0x1468ec0).
  Without acks the sender is expected to resend (not traced).
- Ping handler 0x1468504: answered with **PingAck(ping field 1, ...)**
  (0x14685c0).
- The matchmaking messages themselves (master server reply "Received
  primary server: %s address: %s prt: %d", handler around 0xbb2700) are
  in the DataPacket payloads; not decoded yet.

## Next

`rr3_mp_server.py` v0.2 (written 2026-10-21, untested) answers Init with
InitAck (echo id, Abort 0 if version != 2), acks reliable DataPackets
with DataAck(Init id, sequence) (the server side sets connection `+0xbc`
from the Init id: 0x14689a8 / 0x14689b8; the DataAck handler 0x1469564
matches by address and sequence), answers Pings, and logs every packet
decoded by type.

**Tested 2026-10-21 (b34 + v0.2):** InitAck accepted; Data seq 0 carried a
53-byte payload starting `19 1f 00 00 00 00 00 00 00 2d 1d 00 00 1b`
"Real Racing 3 14.0..." (7469 = build number, 27 = text length, guessed);
then empty reliable Data every ~1.07 s (seq 1-29, keep-alive, inferred),
all acked; Cancel sent Abort reason 1. Data flags were 0x07 (bit 2
reliable; bits 0 and 1 not traced). Next: decode that message (writer of
the matchmaking request, the master server reply handler around 0xbb2700)
and answer it.

Not traced: what `+0xbc` holds (probably the connection id), the resend
timer, ClockSync, the DataPacket `id` field.

# Q2 (part): master server messages (research, 2026-10-21)

Develified lib, static analysis, starting from the first DataPacket payload
of the b34 + `rr3_mp_server.py` v0.2 test. Short answer: the game sends a
**hello (message 25)** and waits; the master server's job is to answer
with **message 26, the game server list** (address + port). The game
then closes the master connection and connects to that game server.

## Framing

One message per DataPacket payload (the 53-byte hello filled payload of
seq 0 exactly). First byte = message type. Growable stream helpers:
0x14630c8 write u8, 0x1463308 write u32, 0x1463944 write string; 0x1463168
read u8, 0x14632c8 read u16, 0x1463358 read i32, 0x1463714 read string,
0x146387c read C string (max 512). **String = i8 length (1-127) + bytes,
no 0** (0x1463714, 0x1463944). All little-endian.

## Message 25: hello (game -> master), writer 0xbb14c8

| Field | b34 test | Source |
|---|---|---|
| u8 25 | `19` | |
| u32 31 | `1f 00 00 00` | constant: protocol version (inferred; message 27 checks >= 31) |
| u32 0 | `00 00 00 00` | constant |
| u32 build | `2d 1d 00 00` = 7469 | `[[GOT 0x1f6d5d0] + 0x38] + 0x4` |
| string | `1b` + "Real Racing 3 14.0..." (27) | 0x12c1af8(`[+0x1c0] + 0x108`) |
| u32 | (not seen yet) | table 0x4bf058[`+0x31c`] |
| u32 | (not seen yet) | the function's argument (request kind, inferred) |
| u32 | (not seen yet) | `+0x320` |

1 + 4 + 4 + 4 + 28 + 12 = 53 bytes, as received. Sent reliable on the
master connection (`+0x328`, vfunc 0x98).

## Messages the master server can send (parser 0xbb25bc)

Only for data from the master connection (`+0x328`); data from the game
server connection (`+0x3c0`) goes to 0xbb2d98. Type read as u8,
`type - 0x12` through jump table 0x4befce (types 18-44, others ignored):

| Type | Handler | Layout after the type byte | What the game does |
|---|---|---|---|
| 18 | 0xbb2624 | (whole payload) | passed to every listener (vfunc 0x48) |
| **26** | 0xbb26bc | **string address, u16 port**, then more (string, u16) pairs while >= 6 bytes remain | logs "Received primary server: %s address: %s prt: %d", keeps the list (`+0x458`), **closes the master connection** (0x1463e90) and **connects to the first game server** (0xbb1210) |
| 27 | 0xbb267c | i32 a, i32 b | refused if a < 31 or b < 0 (listeners vfunc 0x58 with the flag); always closes the master connection. Version check reply (inferred); not needed |
| 32 | 0xbb28e4 | C string, C string (max 512 each), u8 | listeners vfunc 0x60; the u8 set = disconnect. Server message (inferred) |
| 44 | 0xbb2928 | i32 kind, i32 n, n x (i32, i32) | listeners vfunc 0x70. Player counts per kind (inferred: "Players currently matchmaking") |

## Next

`rr3_mp_server.py` v0.3 (written 2026-10-21, untested): answers message 25 with a reliable DataPacket
carrying message 26 = `1a` + string(our host) + u16 game server port.
Our DataPackets: `03`, u32 Init id, u8 flags 0x07 (as the phone sends),
u32 own sequence from 0, payload. Then run a second listener for the game
server port (e.g. 60001) with the same transport answers, and record what
the game sends there: the lobby join ("SendJoinRequest to %s with",
"ParseJoinRequestReply ... Race reply: %d" in the strings), the next
thing to decode.

Not traced: the three u32 at the end of the hello, whether the master is
expected to send 44 (counts) first, what 0xbb1210 checks.

# Q2 (part): game server messages, after the v0.3 test (research, 2026-10-21)

Develified lib (develified, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
static analysis, starting from the v0.3 test below. Short answer: the game
**joins a public room and polls the room's player count**; nothing answers,
so it waits. A room reply message (`ROOM_JOINED`) exists but the game
**ignores it**; the lobby is built by **`LOBBY_SETTINGS` (6)**, a roster
record from the server. Other players' messages reach a phone **relayed by
the server**, each wrapped in **`FORWARDING_PACKET_FROM_PLAYER` (55)** with
an address that stands for the player (Q3: relay, not P2P). ClockSync wants
a **ClockSyncAck with the server time in ms**.

## Test of v0.3 (b34, Tom, 2026-10-21, one Race Now)

| # | Port | Packet | Meaning (this section) |
|---|---|---|---|
| 1-2 | 60000 | Init / InitAck | connect |
| 3-6 | 60000 | hello (25) in, **game server list (26) out**, acks | master server reply **accepted** |
| 7 | 60000 | Abort reason 1 | game closes the master connection (normal) |
| 8-9 | 60001 | Init / InitAck | **game connects to our game server** |
| 10 | 60001 | ClockSync (1 byte) | not answered |
| 11 | 60001 | 19 `SET_PLAYER_NAME` "Guest" | |
| 13 | 60001 | 29 `SET_CLOUDCELL_MEMBER_ID` 1000 + 8 empty strings / u8 | |
| 15 | 60001 | 4 `LOBBY_CAR_CHANGED` car 483 | |
| 17 | 60001 | 58 `SET_CLOUDCELL_POINTS` 0, 0 | |
| 19 | 60001 | **36 `JOIN_PUBLIC_ROOM`** kind 3, -1, event 1001 | the join |
| 21+ | 60001 | empty Data every ~1.6-2 s; **59 `REQUEST_ROOM_PLAYER_COUNT`** 3, 1001 every ~2 s | keep-alive and poll, all acked, nothing answered |
| 55 | 60001 | Abort reason 1 | Tom pressed Cancel after ~17 s |

The phone showed matchmaking until Cancel. All reliable Data was acked;
no resends. The game did not give up on its own within 17 s.

## Message names

The game server parser has a name table (0x1e52c78, `.rela.dyn`
pointers, index = type - 3) used for its log lines. All 64 names:

| Type | Name | Type | Name | Type | Name |
|---|---|---|---|---|---|
| 3 | LOBBY_TRACK_CHANGED | 25 | REQUEST_SERVER_LIST | 47 | ROOM_UNAVAILABLE |
| 4 | LOBBY_CAR_CHANGED | 26 | GAME_SERVER_LIST | 48 | REQUEST_INVITE_ROOM |
| 5 | LOBBY_NUM_LAPS_CHANGED | 27 | SERVER_VERSION_MISMATCH | 49 | INVITE_ROOM |
| 6 | LOBBY_SETTINGS | 29 | SET_CLOUDCELL_MEMBER_ID | 51 | SERVER_QUERY_ROOM_NAME |
| 7 | LOBBY_PLAYER_READY | 30 | MATCH_REWARDS | 52 | TOURNAMENT_JOINEDMATCH |
| 8 | LOBBY_START_RACE | 31 | GAME_PLAYER_PASSED_CHECKPOINT | 53 | TOURNAMENT_TOOLATE |
| 9 | FINISHED_LEVEL_LOADING | 32 | SERVER_MESSAGE | 54 | CURRENT_LAP_COUNT |
| 10 | FINISHED_INTRO | 33 | LOBBY_SET_MIN_TELEPORT_DISTANCE | 55 | FORWARDING_PACKET_FROM_PLAYER |
| 12 | GAME_POS_UPDATE | 35 | GAME_PLAYER_DISCONNECTED | 56 | GAME_PLAYER_DISQUALIFIED |
| 14 | GAME_PLAYER_FINISHED_RACE | 36 | JOIN_PUBLIC_ROOM | 57 | GAME_PLAYER_PENALISED |
| 15 | GAME_PLAYER_LEFT | 38 | TOURNAMENT_PROGRESSED | 58 | SET_CLOUDCELL_POINTS |
| 18 | SERVER_FULL | 39 | JOIN_RESTRICTED_ROOM | 59 | REQUEST_ROOM_PLAYER_COUNT |
| 19 | SET_PLAYER_NAME | 40 | JOIN_ERROR | 60 | IDENTIFY_USER |
| 21 | ROOM_FULL | 41 | INVITE_TO_GAME | 61 | SET_COUNTDOWN |
| 22 | ROOM_JOINED | 43 | SCHEDULE_REQUEST | 62 | GRID_POSITION |
| 23 | ROOM_FOUND | 44 | EVENT_SCHEDULE | 64 | LAUNCH_GAME_AT_TIME |
| | | 45 | GAME_TIME_PENALTY | 65 | CANCEL_SCHEDULED_LAUNCH |
| | | 46 | JOIN_SPECIFIC_ROOM | 66 | ALL_PLAYERS_IN_INTRO |

(11, 13, 16, 17, 20, 24, 28, 34, 37, 42, 50, 63: "Unknown Packet".)

## Who handles what

Class `OnlineComm` (vtable 0x1e528c8). Data from the game server
connection (`+0x3c0`) goes to **0xbb2d98** (jump table 0x4bf004, types
18-59); anything it does not take is rewound and passed to the shared
lobby/race parser **0xbafca0** (jump table 0x4beed8, types 3-66), which
logs `ERROR: Unknown gameplay packet ID %s(%d)` for room messages.
`P2PLanComm` (vtable 0x1e52e80, types 100-108: join request, peer
connection confirm, observer list) is the local Wi-Fi mode, not used here.

Game server connected (0xbb3be4 -> 0xbb3c64): state `+0x310` = 2, sends
19 (0xbb1a4c) and 29 (0xbb1b80), then calls every listener's vfunc 0x38.
The OMP listener is `NetEventListener_PresetCup` (vtable 0x1ea3bd8); its
0x38 (0xff38f0) sends 4, 58, **36** (0xbb1e80 via 0xff3b94) and starts the
**59 poll**: 0xff3bf4 sends 59 when `time() - [+0xe8] >= 2` s.

Writers (all reliable on `+0x3c0`, string = i8 length + bytes):

| Type | Writer | Layout after the type byte | Test |
|---|---|---|---|
| 19 | 0xbb1a4c | string name | "Guest" |
| 29 | 0xbb1b80 | u32 member id, 4 strings, u8 (0, 1 or 2 from flag `[GOT 0x1f6fbb0]`), 3 strings | 1000, all empty, 0 |
| 58 | 0xbb1ddc | u32, u32 | 0, 0 |
| 36 | 0xbb1e80 | u8 `0x4bf058[kind]`, i16, u32 event | 3, -1, 1001 |
| 59 | 0xbb2260 | u8 `0x4bf058[kind]`, u32 event | 3, 1001 |

## What the game server can send (0xbb2d98)

| Type | Layout after the type byte | What the game does |
|---|---|---|
| 59 `REQUEST_ROOM_PLAYER_COUNT` | u8 kind, i32 event, **i32 count** | listeners vfunc 0x78; PresetCup 0xff389c stores the count at `+0xe4` (the "Players currently matchmaking" line, inferred). Does not move matchmaking on |
| 23 `ROOM_FOUND` | address | closes the game server connection, **connects to that address** (`+0x3c0`, state 1); on connect the burst above is sent again |
| 47 `ROOM_UNAVAILABLE` | (none read) | listeners vfunc 0x20: PresetCup error `FAILED_TO_JOIN_MATCH` / `ROOM_UNAVAIABLE` |
| 40 `JOIN_ERROR` | i8 reason | listeners vfunc 0x28: `FAILED_TO_JOIN_MATCH`, reasons include `ROOM_FULL`, `INCORRECT_PASSKEY`, `ROOM_DOES_NOT_EXIST`, `SERVER_SHUTDOWN`, `CANNOT_JOIN_NEW_PLAYERS` |
| 18 `SERVER_FULL` | (none read) | closes the connection, tries the next game server in the list |
| 41 / 49 | invite records (address inside) | private rooms (PresetCup 0xff2c74, `PRIVATE_ROOM_CREATED`) |
| 30 `MATCH_REWARDS` | u32 n (<= 43), n x u32 | rewards table |
| 32 `SERVER_MESSAGE` | string, string | listeners vfunc 0x60 (text pop-up, inferred) |
| 51 | string | room name |
| **55 `FORWARDING_PACKET_FROM_PLAYER`** | **address, then a whole message** | parses the inner message as if it came **from that address** (0xbb2d98 called again with it) |
| 21, 22, 38, 52, 53 | - | **ignored** (return at once): `ROOM_JOINED` is not needed |

## Build-label allowlist investigation (2026-10-31)

The b47 master hello (message 25) already carries the version/build text
`Real Racing 3 14.0.1 [PRR b47-beta]`; `rr3_mp_server.py` decodes it for its
message description but does not authorize on it. A master-side exact-tag
allowlist can withhold message 26 from builds not selected by the operator.

That does not cover a direct connection to the game port. The OMP game
connection sends message 29 (`SET_CLOUDCELL_MEMBER_ID`) before message 36
(`JOIN_PUBLIC_ROOM`). Message 29 contains four strings before a flag and
three strings after it; the b34 capture has all eight empty. The current
Python server reads only the member ID and ignores those strings. A
candidate client change is to put the same `PRR bNN-channel` label in one
designated message-29 string, then have the game server check it before
accepting the room join. This message belongs to `OnlineComm`; local Wi-Fi
uses the separate `P2PLanComm` protocol, so an OMP-only change at this
writer is not expected to affect LAN play.

Candidate native writer: `0xbb1b80`. The b47 library supplied for analysis
matches the develified library byte-for-byte at this writer. The patch-site
registry query `python tools/rr3_patch_sites.py find 0xbb1a00 0xbb1c00`
reports `free`; the existing OMP host patch sites are elsewhere. The
registry also lists 856 bytes free at `0x1584350..0x15846a8` in its code
cave. These are collision checks only, not proof that a patch is safe or
correct. Before writing a patch tool, inspect the writer's exact string
arguments and choose the unused field, confirm the server-side message-29
layout against a current b47 capture, and ensure denied builds cannot join
through another message order. No native or server patch has been made.
| anything else | | lobby/race parser 0xbafca0 |

**Address** (reader 0x14635f0): u32 IPv4 then u16 port, both
little-endian of the host-order value (bytes reversed before the
`sockaddr_in`): 198.51.100.8:60001 = `08 64 33 c6 61 ea`. Used for
`ROOM_FOUND`, message 55 and the player entries below.

## The lobby: `LOBBY_SETTINGS` (6) / `LOBBY_START_RACE` (8)

Lobby/race messages find the sender among the game's players by address
(0x12e8428: player array in the MP game object, stride 0x308, address at
`+0x320`). In the online mode players are not added by a join handshake
(that is `P2PLanComm`); they come from **`LOBBY_SETTINGS`**, parsed by
0xbacd04 -> 0xbacd80 when the game is a client (`[+0x20]+0x118 == 1`;
otherwise 0xbad530, not read). Partly read, flag-driven:

1. u32 flags.
2. bit 2: u8, then u64 (0x1463570); u8 set -> 0x12eaab8, else 0x12e92c0.
3. u32, i8 (0x12e8a28), i8 (0x12e8a08).
4. bit 0: track; bit 1: i8 (0x12e8ec4, laps, inferred); bit 3: i16.
5. Per player (count from 0x12e8a30): bit 4: C string name (max 126);
   u8 present; address (the player's id); u8 -> `+0x1c4`; then per-player
   fields on bits 5-8, 22, 23 (u32 at `+0xa8`, u8 at `+0x89`, ...).

`LOBBY_START_RACE` parses the same record, then tells the race listeners
(`+0x138`, vfunc 0x20) to start.

## ClockSync

ClockSync (7, 1 byte) is answered by **ClockSyncAck (8): u8 8, u64
server time** (writer 0x146c234 / reader 0x146c2b8; time from 0x146d014 =
`gettimeofday` in **ms since 1970**). The game's handler 0x146a344 takes
round trip = now - send time, offset = now - server time - round trip
(stored at `+0x190`), and sends the next ClockSync, up to 8 samples. Not
traced: what uses the offset (probably `LAUNCH_GAME_AT_TIME` / countdown).
No sign that it gates matchmaking.

## Next

- `rr3_mp_server.py` v0.4 (design first): ClockSyncAck; answer 59 with
  the count of players waiting; then, with one phone, a `LOBBY_SETTINGS`
  with that phone as the only player to see whether the lobby screen
  opens. The record still needs a full read of 0xbacd80 (all flag bits,
  the track field, the 0x12eaab8 / 0x12e92c0 calls) and of what makes
  PresetCup leave matchmaking (state `0x12e7824`, `MP STATE CHANGE: %s ->
  %s` 0xbafc64, names from 0xbaa0bc).
- Two phones: relay each phone's lobby/race messages to the others in
  message 55, with a per-player address.

Not traced: the meaning of the kind table `0x4bf058` (kinds 0-5 ->
-1, 0, -1, 1, 2, 3; PresetCup passes 5, sent as 3), what the u64 in
`LOBBY_SETTINGS` bit 2 is (a match id, inferred), `IDENTIFY_USER` (60).

# Q2 (part): `LOBBY_SETTINGS` and how a race starts (research, 2026-10-21)

> **Correction (2026-10-21, two-phone test):** OMP phones read this
> message with the other reader, 0xbad530, not 0xbacd80 described here:
> see "Test with two phones and the second `LOBBY_SETTINGS` reader" at the
> end. The fields our roster uses read the same; the unique id does not.

Develified lib, static analysis, continuing the section above. Short answer:
the game's **MP state is the state byte of its own slot** in the
`LOBBY_SETTINGS` roster, so that one message puts it "In Lobby".
**`LOBBY_START_RACE` (8)** carries the same record and makes the OMP
listener create the match (the Cloudcell StartMatch 10626) and load the
race. No lobby screen of its own was found for OMP (inferred: matchmaking
goes straight to the race, as in the old OMP).

## The record (reader 0xbacd80, called for 6 and 8)

All little-endian; string = i8 length + bytes; "mp" = the MP game object
(`OnlineComm+0x188`), slot i = `mp + 0x158 + i*0x308`.

| # | Field | When | Goes to / meaning |
|---|---|---|---|
| 1 | u32 flags `F` | always | bits below |
| 2 | u8 set, u64 time | F bit 2 | set: launch time stored with the local time (`mp+0x83e0`, 0x12eaab8), the countdown ("Counting"); 0: cleared (0x12e92c0) |
| 3 | u32 local slot | always | the slot with this index gets "this is me" (`+0x8b`) |
| 4 | i8 players | always | `mp+0x128` (players in the room) |
| 5 | i8 slots | always | `mp+0x12c`, clamped to 2..43: the slot loop count |
| 6 | track | F bit 0 | if `[+0x40]->vfunc 0x30` is true: i16 track id (-1 = none) -> "LobbyTrack" setting; else per player (count = #4): string name, i16 track (votes, inferred) |
| 7 | laps | F bit 1 | same test: i8 laps (0x12e8ec4); else per player: string name, i8 |
| 8 | i16 | F bit 3 | `+0x38` of the comm (not traced) |
| 9 | per slot, #5 times: | | |
| | u8 used | | 0: an active slot is cleared (0x12eca64), next slot |
| | string name (u8 length + bytes, at most 126 kept; reader 0x146387c) | F bit 4 | slot name (`+0x260`) |
| | u8 | | `+0x88` (read by the state getter when no slot is "me"; meaning not traced) |
| | address | | the player's id (`+0x1c8`); a new address re-initialises the slot |
| | u8 state | | `+0x1c4`: 0 empty, **1 In Lobby** (or "Counting" with a launch time), 2 Loading, 3 In Race, 4 Race Finished (names from 0xbaa0bc) |
| | u32 car id | F bit 5 | the slot's car (car lookup 0x992518 -> `+0x90`) |
| | u32 | F bit 6 | `+0xa8` (paint, inferred from the `LOBBY_CAR_CHANGED` log "ID %d PAINT %d") |
| | u8 ready | F bit 7 | `+0x89` (ready = state 1 and this set, 0x12eccb4) |
| | u8 | F bit 8 | `+0x8a` |
| | u32 | F bit 22 | `+0xac` |
| | u8, u8, u8, u32, u32, u32, u32 | F bit 23 | `+0x7c`, `+0x7d`, `+0x7e`, `+0xb0`, `+0xb4`, `+0xb8`, `+0x1b8` |
| 10 | i8 n, n x i8 | F bit 16 | a list in mp (0x12e99a8 / 0x12e99c8, not traced) |
| 11 | i8, i8 | F bit 19 | 0x12e9fac (not traced) |
| 12 | u32 | F bit 20 | `mp+0x11c` if >= 1 (not traced) |

The MP state (0x12e7824) = `+0x1c4` of the slot marked "me" (0x12e653c),
else of the first non-empty slot with `+0x88` set, else 0. The OMP code
(0xf7ad28, 0xf7b058, 0xf7cf88) and the frame update 0xbafb1c (`MP STATE
CHANGE: %s -> %s`) read it.

## Race start

`LOBBY_START_RACE` (0xbb027c): reads the record above, then every race
listener (`+0x138`, vfunc 0x20). For OMP that is `NetEventListener_PresetCup`
(second base, thunk 0xff2b2c -> 0xff296c): it sends one message on the
comm (vfunc 0x78) and, when the OMP state `[GOT 0x1f6dac0]+0x4cc` is 1,
calls the match creation 0xf771c0 (`Duplicate Players` check, then
StartMatch 10626, section "Q5") and 0x14beab0(54) (a screen change,
inferred: the race loading). The countdown message the game itself sends
is `SET_COUNTDOWN` (61, 0xbaebc0).

Not traced: what `[+0x40]->vfunc 0x30` returns in OMP (shared track and
laps, or per-player votes), the other race messages (9, 10, 12, 14, 61,
62, 64, 66), whether the matchmaking screen shows the roster.

# Q11: player names and member ids on the game server (2026-10-21)

Short answer: the phone sends its **Cloudcell member id** (message 29;
1000 in the v0.3 test = the first id `rr3_cc_server.py` hands out) and a
**name** (message 19, "Guest"). The names the other players see are the
**slot names in `LOBBY_SETTINGS`, written by our server**. So the game
server can show each player's leaderboard username, with no lib patch.

## Where the phone's values come from

- Message 29 (writer 0xbb1b80): the u32 is a member id read through the app
  object (`[GOT 0x1f6d5d0]+0x28` ... vfunc 0x80, 0x20), or `+0x2f0` when the
  override flag `[GOT 0x1f6fb90]` is set (no normal caller, section "Q6").
  1000 matches our server's first member id (inferred: the game's Cloudcell
  member id).
- Message 19 (writer 0xbb1a4c): the name from OnlineComm vfunc 0x70
  (0xbb1974 -> 0xbae7a8 -> 0x135e944), which reads the social-account object
  (`[GOT 0x1f6d5d0]+0x28`). With no social log-in it is "Guest" (inferred;
  not traced to the string).

## Plan (proposed for `rr3_mp_server.py`, not decided)

1. Key each game-server player by the member id from message 29.
2. Name = the same rules the leaderboard uses in `rr3_cc_server.py`:
   `--names` file, else the in-game username (`--usernames`, from the
   `rr3_username.py` patch), else `Racer` + the last 4 characters of the
   player key. The member id -> player key link is the `--members` file
   (`{"next": .., "members": {"<player key>": id}}`), read backwards.
3. Put that name in the player's `LOBBY_SETTINGS` slot (flag bit 4).
4. No member id, or one not in `--members`: use the name from message 19.

## Caveats

- **The member id is not verified.** Message 29 is whatever the phone
  sends; a modified client can claim another player's id and show up
  under their name (and later, have races counted for them). Acceptable
  for tests between us. Before a public server: tie the UDP player to a
  Cloudcell player, e.g. the game server only accepts a member id that the
  same address used on `rr3_cc_server.py` shortly before (both servers see
  the phone's address), or a token the Cloudcell server hands out. Not
  designed yet.
- **Both servers must share the data.** `rr3_mp_server.py` reads the
  `--members`, `--usernames` and `--names` files that `rr3_cc_server.py`
  writes, so both run on one PC (or share the folder). The files are read
  again when they change; a username set during a session shows from the
  next room. If the community server runs them apart, this needs another
  route (not designed).
- **A new username needs a game restart** to reach `rr3_cc_server.py`
  (`docs/leaderboard-username.md`); until then the old name is shown.
- **The phone's own screen shows "Guest"** (results screen, 2026-10-22):
  each phone shows its own local name, not the slot name from
  `LOBBY_SETTINGS`; the other players get the server's name.
- **Name rules differ.** Usernames are 3-16 characters; the slot name is a
  C string of at most 126, so they fit. "Racer NNNN" names are not unique
  across players with the same last 4 characters (cosmetic).
- **Private data:** member ids and player keys stay in the data files and
  logs on the PC, never in the repo.

# Test of v0.5 with one phone (b34, Tom, 2026-10-21)

`rr3_mp_server.py` v0.5 `--min-players 1 --save` and `rr3_cc_server.py`
v5.1 `--answer --omp ...`, one phone, Race Now. Times are seconds after
18:51 on the PC.

| Time | Port / server | Packet | Note |
|---|---|---|---|
| 58.644-58.695 | :60000 | Init, hello, msg 26, Abort 1 | as in the v0.3 test |
| 58.697 | :60001 | Init / InitAck | |
| 58.706 | :60001 | ClockSync -> ClockSyncAck | answered (v0.4 and later) |
| 58.708-58.721 | :60001 | 19 "Guest", 29 member **A**, 4 car 483, 58, 36 join (kind 3, event 1001) | as in the v0.3 test |
| 58.724 | :60001 | **our msg 6 `LOBBY_SETTINGS`**: flags 0x30, slot 0, 1 player **"Player A"**, 2 slots, car 483 | the name came from the leaderboard files (member A) |
| 58.725-58.785 | :60001 | DataAck for msg 6; **9 ClockSync**, all answered | the game syncs its clock right after the roster |
| 00.418, 02.410 | :60001 | 59 -> our 59 with count 1 | acked; the poll goes on |
| 03.832 | :60001 | **our msg 8 `LOBBY_START_RACE`** (same roster) | 5 s after msg 6 |
| 03.888-03.956 | :60001 | DataAck for msg 8; 10 ClockSync, all answered | |
| 03.979 | Cloudcell :8080 | **request 10626** (StartMatch), not answered | 147 ms after msg 8: the match creation 0xf771c0 ran |
| 04.001 | :60001 | **Abort reason 1** from the phone | 22 ms after the StartMatch request was sent |

Earlier on :8080 the phone also sent 10548 (MemberStatus) at 18:51:42,
before Race Now.

Reading:

- `LOBBY_SETTINGS` and `LOBBY_START_RACE` are accepted as decoded, and the
  leaderboard name lookup works.
- The 8-round clock sync runs after each of our roster messages
  (inferred: the countdown and launch use the server time).
- StartMatch follows the race start as the static reading said (section
  "`LOBBY_SETTINGS` and how a race starts"). The game server connection
  closes right after it; whether that is normal (the race goes on without
  the game server, or it reconnects later) or the game giving up because
  StartMatch failed is not known from the log alone.
- **Phone screen** (Tom's screenshots): the matchmaking pop-up listed
  **"Player A  READY"**, "Players currently matchmaking: 1" and the
  track "Circuit de Spa-Francorchamps"; then **"ERROR. Online matchmaking
  failed. Please check your connection and try again."** (CONTINUE). So
  the screen shows the `LOBBY_SETTINGS` roster (Q12: yes) and our 59
  count. "READY" showed although we did not send the ready bit (F bit 7);
  what the screen reads for it is not traced. The error, right after the
  unanswered StartMatch, is most likely the match creation failing
  (inferred; which text key and which check were not traced; the match
  creation texts include `GAMETEXT_OMP_MATCH_CREATION_FAILED_*`).
- Abort reason 1 is the code the lib uses for its own disconnect and for
  Cancel; it does not name a cause.

# Q9: StartMatch 10626, request and reply (research, 2026-10-21)

Develified lib, static analysis, after the v0.5 test. Short answer: StartMatch
is sent by the OMP match creation right after `LOBBY_START_RACE`; our
Cloudcell server answers it with **HTTP 503** (`rr3_cc_server.py` sends
`--status` for every request it does not answer), so match creation fails.
A good reply needs **five checks to pass**, one of which **cannot pass with
one phone**: the room must hold at least one player besides the phone
itself.

## Who sends it

Class `CC_Helpers::OnlineMultiplayerStartMatchSync` (ctor 0xce738c,
vtable 0x1e5af40: request writer 0xce70f8 at +0x20, reply reader 0xce76a8
at +0x28). On `LOBBY_START_RACE` the PresetCup listener (0xff296c) checks
the override flag (0xbb13b0 = `[GOT 0x1f6fb90]`, 0 in normal play) and the
OMP state `omp+0x4cc` (`omp = [GOT 0x1f6dac0]`): state 1 -> match creation
0xf771c0 (the `Duplicate Players` check) -> 0xf778dc, which stores
`omp+0x70` in `omp+0x4c4`, sends StartMatch and sets state **3** (waiting
for StartMatch). Its reply goes to **0xf7acd4** (or 0xf7b004 for the other
variant, flag argument 0). (With the override flag set, 0xff296c sends its
own StartMatch whose callback 0xff49f8 only copies track and laps.)

## Request (writer 0xce70f8; all u32 little-endian)

| # | Field | Source |
|---|---|---|
| 1 | 7469 | constant (the build number) |
| 2 | `mp+0x11c` | `LOBBY_SETTINGS` flag bit 20 field |
| 3 | `mp+0x120` | field 4 of the last StartMatch reply |
| 4 | **`omp+0x70`** | the reply must echo it (check 1 below); `omp+0x70` is where the 10536 schedule record starts, so this is the **schedule week id** (inferred; 1 with our schedule) |
| 5 | `omp+0x4c0` | not traced |
| 6 | u8 as u32 | ctor argument (1 here) |
| 7 | local slot | 0x12e653c |
| 8 | n = players | `mp+0x128` (the `LOBBY_SETTINGS` player count) |
| 9 | n x (u32 `+0x290`, u32 car id) | per player, the i-th used slot (0x12e6828) |
| 10 | u32 | 0xca3d64 of the current car (not traced) |
| 11 | 4 x f32 | car figures from 0x12f5028 (PR and stats, inferred) |
| 12 | u8 as u32 | ctor argument |

**0x12e6828 returns NULL when there are fewer used slots than n**, and the
writer reads `+0x290` from it: a roster whose player count is larger than
its used slots would crash the phone. Never send that.

## Reply (reader 0xce76a8, inside the normal Cloudcell reply)

Fields go into a result record R. An empty body skips the parse (R stays
zero, which fails check 2).

| # | Type | Goes to | Meaning / check |
|---|---|---|---|
| 1 | u32 | R+0x00 | **must not be 0** (match id, inferred) |
| 2 | u32 | R+0x08 (protected int) | **must not be 0**: the race **track id** (it becomes the lobby track, 0x12e8ebc; a debug override `[GOT 0x1f6dc20]` wins when it is not -1) |
| 3 | u32 | R+0x20 | **must not be 0**: **laps** (`WiFiGame::SetNumLaps`, 0x12e8ec4) |
| 4 | u32 | R+0x24 | copied to `mp+0x120`, sent back in the next request (field 3); probably the **league** (inferred: the car-list getter 0xf746ec is called with a `+0x120` that 0x14ca1d8 sets to 1 before matchmaking, section "Car list per league") |
| 5 | u32 | R+0x28 | **must equal request field 4** (the week id) |
| 6 | u32 | R+0x2c | not traced |
| 7 | u32 | R+0x30 (protected int) | not traced |
| 8 | u32 | R+0x48 | not traced |
| 9 | u32 n, then n x: u32, u32 id, u32 len + len bytes, u32 | maps in R; the bytes are written as a file under `/customisation/omp/` | per-player car customisation (liveries, inferred); n = 0 is read fine |

## The checks (callback 0xf7acd4)

Only when `omp+0x4cc` is 3 and the MP state is not 2 or 3. Then R is
copied to `omp+0x3f0` and the match goes on only if all hold:

1. `omp+0x4c4` (the week id sent) == R field 5;
2. R field 1 != 0;
3. R field 2 (track) != 0;
4. R field 3 (laps) != 0;
5. **players in the room other than this phone >= 1**:
   `mp+0x128 - (this phone has a slot ? 1 : 0) >= 1`.

Pass: track and laps set, `mp+0x120` = field 4, OMP state **4**, and the
race setup goes on (0x152de3c, 0x135a8dc: not traced). Fail: state 7,
then a retry check (0xf77a44, needs state 4, so not after a failure) and
the pop-up `GAMETEXT_ERROR` / `GAMETEXT_OMP_MATCH_CREATION_FAILED`.

Whether the HTTP 503 path reaches this callback at all, and which text key
is the "Online matchmaking failed. Please check your connection and try
again." Tom saw, were not traced (the game texts are encrypted, #92).

## Consequences

- `rr3_cc_server.py` has to answer 10626: field 1 a non-zero match id,
  field 2 the race track id, field 3 the laps, field 5 = request field 4,
  the rest 0, n = 0. Where the track and laps should come from is a design
  question: the schedule's track rotates (about every 5 minutes in our
  test), and the phone's pop-up named a track (Spa) before StartMatch.
- **One phone can't pass check 5.** A one-phone test needs a second used
  slot in the roster (a server-made opponent, with its own made-up
  address), which also has to survive the race messages that follow; or
  the test needs two phones. A larger player count without the slot would
  crash the phone (request writer, above).

# Which race is current (research, 2026-10-21)

Develified lib, static analysis, for the StartMatch reply. The game picks one
of the schedule's three races with **0xf74168** (S = the schedule record,
w1 = league, w3 = flag):

```
period = S+0xd0 (10536 field 19) if >= 1, else 300 s
offset = server variable "OMP_ScheduleOffset" (default 0; skipped when a
         mode vfunc returns 0 or 5, not traced)
t      = server time in seconds (0x14163f4: time() under a debug flag,
         else the Cloudcell time)
i      = ((w3 & 1) + w1 + (offset + t) / period) % 3
laps   = S+0x20 + i*0xc + {league 1: 0, 2: 4, else 8}, at least 1
return   track S+0x04 + i*4
```

The matchmaking screen (0xf36d14, next to `OMP_LOADING_ICON`) calls it
through 0xf74118 with league 1 and flag 0: race `(1 + t / 300) % 3` with
our schedule (field 19 = 0), which matches the ~5-minute rotation seen
on the OMP card. Other callers pass a league from `+0x120` (0xed0e6c,
0xf20a74, through 0xf7431c with flag 1). So each race has three lap
counts, one per league; our 10536 sends `laps` as the league-1 value and
`settings` as the other two.

`rr3_cc_server.py` v5.2 uses the league-1 rule with `time.time()`, the
same time its replies send as server time.

# Test with two phones and the second `LOBBY_SETTINGS` reader (2026-10-21)

## Tests (phone A and phone B, b34, `rr3_cc_server.py` v5.2, `rr3_mp_server.py` v0.5)

1. **First run, `--min-players 1` (by mistake):** both phones joined room
   (3, 1001) 0.12 s apart (19:51:28) and each got a roster of its own
   (phone A "Player A" member A, phone B "Racer NNNN" member B); both
   StartMatch requests were answered (match 1176943749, track 72, laps 3)
   but said 1 player, so both failed check 5 ("Online matchmaking
   failed. Please check your connection ..."). Phone B later showed up as
   "Player B" (its new username).
2. **Second run, default `--min-players 2`:** both phones listed
   **"Player A  ERROR"** and **"Player B  ERROR"**, "Players currently
   matchmaking: 2", track "Nürburgring Grand Prix Circuit" (72, the
   current race), then **"Online matchmaking failed. Duplicate players
   have been found in this match."**: the match creation check 0xf771c0
   (`GAMETEXT_OMP_MATCH_CREATION_FAILED_DUPLICATE_PLAYERS`), before
   StartMatch.

## Why: OMP uses the other reader

0xbacd04 reads `LOBBY_SETTINGS` with 0xbacd80 only when
`mp+0x118 == 1`; otherwise with **0xbad530**. The OMP listener sets
`mp+0x118` to **6** (0x12e5f64 at 0xff458c and 0x12e8a38 at 0xff45c4 when
matchmaking starts, 0xff3928 when the game server connects), so **the OMP
phone uses 0xbad530**. The section "`LOBBY_SETTINGS` and how a race
starts" above described 0xbacd80; the parts our v0.4/v0.5 roster uses
(flags 0x30) read the same in both, which is why names, cars and states
worked. The difference that matters:

- 0xbacd80, on a new slot address, sets the slot's **unique id**
  (`+0x290`) = hash of the address string (0xd34f18 of "IP:port",
  `SetUniqueIDFromAddress`).
- **0xbad530 does not**: it only stores the address string (0x12ecef0)
  and reads the unique id as **a u32 behind flag bit 9**.

Our roster has no bit 9, so both slots kept the same `+0x290`, and the
duplicate check (any two used slots with the same `+0x290`) fails.

## 0xbad530 per-slot fields (flags bits)

After `used` (u8), [bit 4] name, u8 `+0x88`, address, state (u8), as in
0xbacd80:

| Bit | Field | Goes to |
|---|---|---|
| 5 | u32 car id | `+0x90` |
| 6 | u32 | `+0xa8` (paint, inferred) |
| 7 | u8 | `+0x89` (ready) |
| 8 | u8 | `+0x8a` |
| **9** | **u32** | **`+0x290`: the unique id** (checked by the duplicate check, sent in StartMatch as each player's value) |
| 10 | u32 | `+0x2e0` |
| 11 | u32 | `+0x2e4` |
| 15 | (not read here) | |
| 22 | u32 | (not read here) |

The header of 0xbad530 reads, with flags 0x30 only: u32 flags, u32 local
slot, i8 players, i8 slots, as before (bits 0-3 branch elsewhere, not
read). 0xbacd80's bit 23 does not exist in 0xbad530.

## Fix: `rr3_mp_server.py` v0.6 (2026-10-21, untested)

Flag bit 9 set; each slot's unique id = the player's member id (unique
per leaderboard player; StartMatch then carries the member ids as each
player's value), or `0x80000001` + slot for a phone without one. Two
phones claiming the same member id get the same unique id and the game
refuses the match (the member id is not verified, section "Q11").
Flags are now `0x230`.

# Test of v0.6 with two phones: the race loads (2026-10-21)

phone A (member A, 198.51.100.75) and phone B (member B, 198.51.100.17),
b34, `rr3_cc_server.py` v5.2, `rr3_mp_server.py` v0.6, default
`--min-players 2`. Times on the PC (20:15-20:16).

| Time | Who | Message | Note |
|---|---|---|---|
| 27.039-27.160 | both | connect, 19, 29 (member A / B), 4 car 483, 58, 36 join (3, 1001) | 0.1 s apart |
| 27.164 | server | **msg 6 to both** (flags 0x230, slots 0 and 1, "Player A" / "Player B", unique ids = the member ids of A / B) | pop-up: both READY, count 2, Nürburgring GP |
| 28-32 | both | 59 polls, answered with 2 | |
| 32.313 | server | **msg 8 to both** | |
| 32.427, 32.600 | Cloudcell | **10626 from both: match 1443993970, 2 players, track 26, laps 3** | no duplicate error: the unique ids work |
| 32.5-37.9 | Cloudcell | 10548, 10545, 10449 from both | after StartMatch (not traced) |
| 37.959 / 46.370 | phone A / phone B | **msg 9 `FINISHED_LEVEL_LOADING`** `09` + u32 slot (0 / 1) | the race loaded on both (Spa, our track 26) |
| 47.009 / 55.403 | phone A / phone B | **msg 10 `FINISHED_INTRO`** `0a` + u64 (a time in ms, the game's clock: 0x1a160bfe845 = Unix ms) | |
| 47.458 on | phone A, then phone B | **msg 12 `GAME_POS_UPDATE`**, **unreliable** (flags 0x03), 32 bytes, ~4.5 per second | first fields constant while waiting on the grid; last u64 a time in ms |
| 14.706 | phone A | **msg 15 `GAME_PLAYER_LEFT`** `0f` + u32 0, **msg 14 `GAME_PLAYER_FINISHED_RACE`** `0e` + u32 0 + u32 0 + i32 -1 | Tom left; then **10532** (FinishedMatch / Disconnection) to the Cloudcell server |
| 21.930 | phone B | **msg 35 `GAME_PLAYER_DISCONNECTED`** `23` + address 10.0.0.2:60001 | a slot address of our roster (10.0.0.2 is phone B's own slot, inferred from the bytes) |
| 21.934 / 28.541 | phone B / phone A | msg 7 `LOBBY_PLAYER_READY` `07 00` | back to the lobby state |

Screens: both phones on the start grid with "lap 1/3", "00.000" and a
speed of 909128762 kph (uninitialised: the race had not started).

Reading:

- **The whole matchmaking path works with two phones**: room, roster,
  unique ids, race start, StartMatch, track and laps from our reply.
- **The race does not start.** After msg 10 the phones wait. What the
  server has to send is the next research step: candidates from the name
  table are 66 `ALL_PLAYERS_IN_INTRO`, 61 `SET_COUNTDOWN`, 64
  `LAUNCH_GAME_AT_TIME` (with the ClockSync time), 62 `GRID_POSITION`;
  and the other phones' msg 12 must reach each phone, wrapped in msg 55
  with the sender's slot address (section "Q2 (part): game server
  messages").
- **Track mismatch:** at server time 1792624527 s (27 s into its 300 s
  slot) our rule `(1 + t / 300) % 3` gave race 1 (Spa, 26); the pop-up
  showed race 2 (Nürburgring, 72), i.e. `(2 + t / 300) % 3`: the pop-up
  reads the race through another path than the one traced (league or
  flag 1, or a non-zero `OMP_ScheduleOffset`). The StartMatch track wins:
  the race loaded Spa. Car 483 is in race 0's car group
  (`OMP_V1070_TOURNAMENT_005`), so the car group does not follow the
  track index either (as noted before).

# Race start, position relay and the pop-up's track (research, 2026-10-21)

Develified lib, static analysis, after the v0.6 two-phone test.

## Race start: everyone must reach state 3, through the relay

- When a phone finishes its intro it sends `FINISHED_INTRO` (writer
  0xbac00c) and **sets its own slot state (`+0x1c4`) to 3** (In Race).
- When a phone **receives** `FINISHED_INTRO` (handler 0xbb0334 in
  0xbafca0: u64, then the slot found **by the sender address**, 0x12e8428)
  it sets **that slot's state to 3**.
- The race mode (`P2PMultiplayerMode`, debug labels "m_eState",
  "Countdown Has Started", "Everyone Has Loaded", "Player Ready to start",
  `TimeTillRaceStarts()`, `GetSynchronizedServerTimeMs64()`) starts the
  countdown (`+0x348` = 1, state `+0x170` = 1, 0x1002598 / 0x100261c)
  only when **0xbaed1c** is true: the phone's own MP state is 3 and
  **every other player's slot** (0x12e7ea0) is state 3 or has one of the
  flags `+0x7c/+0x7d/+0x7e` (the `LOBBY_SETTINGS` bit 23 bytes, inferred:
  left / bot / spectator).
- So the start needs **each phone's `FINISHED_INTRO` to reach the other
  phones from that player's slot address**: in `FORWARDING_PACKET_FROM_PLAYER`
  (55) = `37` + address (the slot's `10.0.0.N:60001`) + the message
  (0xbb31ac parses the inner message as if it came from that address). No
  message with a start time from the server is needed for this; the
  countdown runs on the phone. (`SET_COUNTDOWN` 61, `3d` + u8 set + u64
  launch time in synchronized server ms, also exists: the update 0xbafb1c
  fires listeners vfunc 0x18 when the synced clock passes it; and
  `ALL_PLAYERS_IN_INTRO` 66 calls the race listeners `+0x138` vfunc 0x38.
  Not needed by the path above; not traced further.)
- The phone's clock (comm vfunc 0x88 -> 0x146a53c) is local ms minus the
  ClockSync offset, i.e. **our ClockSyncAck time** (Unix ms); the u64 in
  `FINISHED_INTRO` and at the end of `GAME_POS_UPDATE` is that clock.

## Position relay

- `GAME_POS_UPDATE` (12, handler 0xbab894) arrives **unreliable** (flags
  0x03). The fmRUDP data handler (0x1468ce0) checks sequence order only
  for reliable packets (bit 2): reliable ones must come in order from the
  expected sequence (`+0x16c`, out-of-order ones are held), unreliable ones
  are delivered as they come (0x146909c). So the server can forward
  positions **unreliable**, with its own sequence numbers, not resent.
- Each phone needs the other's 12, wrapped in 55 with the sender's slot
  address. The 32-byte body was not decoded (it is forwarded as is).

## The pop-up's track

The matchmaking pop-up (0x1502a84, "Players currently matchmaking")
takes its track from **0xf74118 with league 1 and flag 0** (0x1503820)
followed by the track lookup 0x1422da4: the same rule our StartMatch uses,
`(1 + (t + OMP_ScheduleOffset) / 300) % 3`. Yet in the test it showed race
2 where our server's clock gave race 1. The difference is the time `t`:
0x14163f4 returns, unless a debug flag makes it `time()`, a **cached
Cloudcell server time** (`+0x14` of a time object, from the Cloudcell
manager's vfuncs 0x168 / 0x170, with a 9 s check against `+0xc`), not the
PC's clock directly. Which value our Cloudcell replies set there, and when
it is refreshed, was not traced (our reply sends `int(time.time())` as its
second u32, "server time assumed"). One sample only (27 s into the slot):
not enough to tell a fixed shift from a stale cached time.

## Consequences for the next server versions (proposed, not decided)

- `rr3_mp_server.py`: forward every in-race message a phone sends (9, 10,
  12, 14, 15, 31, 35, 45, 54, 56, 57, 62, and the lobby ones 3-7) to the
  other phones of its room, wrapped in 55 with the sender's slot address;
  reliable ones as reliable Data, 12 as unreliable.
- Track: either find what `t` the phone uses (more research), or log the
  pop-up's track against the server's choice in a few tests at different
  times in the 5-minute slot.

# Test of v0.7 with two phones; the start time; the track phases (2026-10-21)

phone A + phone B, b34, `rr3_cc_server.py` v5.3, `rr3_mp_server.py` v0.7, two
matches (20:48:53 and 20:50:19).

## What happened

- Room, roster (phone B slot 0, phone A slot 1 in the first match), StartMatch
  (match 1009152275, 2 players, track 26; then 1270391779, track 72) as
  before. Both races loaded the StartMatch track (Spa, then Nürburgring).
- **The relay worked**: each phone's `FINISHED_LEVEL_LOADING` (9) and
  `FINISHED_INTRO` (10) went to the other in msg 55 from its slot address
  and were acked; later 15, 14 and 7 too. Each phone sent 10 twice (about
  5 s apart, the second right after the other's arrived).
- **New on screen: the start lights** (three dark lights) and a normal
  speed (0 / -1 kph instead of 909128762): the race got past "everyone
  loaded". **The lights never lit**; after ~30 s the players left (15, 14,
  then 10532 to the Cloudcell server, three per phone).

## Why the lights don't light: no launch time

`TimeTillRaceStarts()` (0xbaecc0) = `launch[8] - launch[0]` of the struct
at `mp+0x83e0` (launch time, current synced time), **-1 when no launch
time is set**. The race code (0xf06730, 0x100660c) shows the lights when
it is between 1 and ~3000 ms (3 lights over the last 3 s) and waits while
it is 3001 or more. The struct is set only by `SET_COUNTDOWN` (61, handler
0xbb04b4: `3d`, u8 set, u64 launch time) or `LOBBY_SETTINGS` flag bit 2;
`launch[0]` is refreshed each frame from the synchronized clock (the
ClockSync offset, so our server's Unix ms). Our server sends neither, so
the race waits for ever. Fix: once every phone of the room has sent
`FINISHED_INTRO`, send each `3d 01 <u64 server ms + a few seconds>`.

## Track data (Tom)

| Phone | Screenshot (PC time) | OMP card | Server rule at that moment |
|---|---|---|---|
| phone A | 20:48:38 | current Spa, Nürburgring next in **4 min 1 s** (second ~59 of its slot) | second ~218, race 1 Spa |
| phone B | 20:48:39 | current Nürburgring, Bathurst next in **12 s** (second ~288) | second ~219, race 1 Spa |

The race loaded our StartMatch track (Spa, chosen at 20:48:58, second
238, race 1). The two phones are in **different phases** from each other
and from the server: the rotation time is per phone. Phone A's slot
started at about 20:47:39, three seconds before its last schedule reply
(20:47:41.98, `rr3_cc_server.py` sends the event length "counted from
each reply"): consistent with **the rotation counting from the event
start the phone derives from our 10536 reply** (sync time + length - 7
days, i.e. the sync time). Phone B does not fit that alone (its last
reply was at 20:47:54; a phase from an earlier session or a card not
refreshed are possible). Inferred, not traced in the lib.
**Corrected 2026-11-02:** 0xf74168 has no event start; the phase came
from each phone's frozen saved server time (section "Event start and
per-phone phase" below).

# Test of v0.8 / v5.4 with two phones: the race starts, cars off the grid (2026-10-22)

phone A + phone B, b34, `rr3_cc_server.py` v5.4, `rr3_mp_server.py` v0.8, three
matches (21:25:57, 21:27:00, 21:28:07; the PC's clock, 2026-10-21 local).

## What happened

- Matches 2 and 3: room, roster, StartMatch (both: match 2124933625, 2
  players, Bathurst 24, laps 3), race loaded on both, 9 and 10 relayed;
  **v0.8's `SET_COUNTDOWN` went to both phones** (e.g. 21:27:33.262,
  launch 1792628858261 = 5 s later). **The start lights lit and the race
  timer started on both phones at the same moment** (Tom). Both then sent
  `CURRENT_LAP_COUNT` (54, `36 ff ff 00 00 00 00`), relayed.
- **Nobody could move.** Phone A's screenshot (21:27:47) shows the camera
  far off the track over a blurred landscape, lap 1/3 at 06.834 s,
  "1st", 0 kph, and the other player's marker "Player B +0m". The
  positions both phones sent (msg 12, relayed 474 times) stayed at about
  `x 11, y 1, z 185` for the whole race: **both cars were put at the same
  point outside the track**, not on the grid.
- Match 1: phone A dropped and re-joined before its intro, so phone B
  alone got the countdown (21:26:26) and left; v0.8 counts the phones
  still connected.
- After ~25 s the players left (15, 14 with a time, 7; 10532 three times
  per phone).

## Why: no grid positions

Each slot has a grid position at `+0xac`. The race code looks players up
by it (0x1002054, 0x12e8240: "the player whose `+0xac` is n", for each
grid place n) and copies it into the race car (0x100630c `+0x360`). In the
OMP reader 0xbad530 it is set only by **`LOBBY_SETTINGS` flag bit 22, a
u32 per slot** (0xbad99c -> `+0xac`); the lobby host side writes it
(0xbac978), and so must our server. Our roster has no bit 22, so both
slots keep the same default, no car gets a grid place, and both stay at
the origin. Fix: flag bit 22 with each slot's grid position (0, 1, ...; corrected 2026-10-22: from 1, see "Why: grid places count from 1").

## Track: the OMP cards are frozen

Tom: "Timers on the OMP card seem to be the exact same as last test".
The screenshots (21:25:23) show **exactly the same** as the previous
test's (20:48:38): phone A "current Spa, Nürburgring in 4 min 1 s", phone B
"current Nürburgring, Bathurst in 12 s", a day of server time and a new
event window later. So each phone's card uses **a time that does not
advance** (the cached value in 0x14163f4, or a time kept on the phone),
not our server time, and v5.4's shared window cannot change it. The
race track is our StartMatch pick in every test (Bathurst this time,
race 0 at second 63/125/193 of the slot), so the card is cosmetic for
now. Where that frozen time comes from was not traced (candidates: the
time object's `+0x14` cache set once, a save-file value, the develified
lib's own changes).

## Test of v0.9 with two phones (Tom, 2026-10-22)

`rr3_mp_server.py` v0.9 and `rr3_cc_server.py` v5.4, phone A (Player A,
member A, slot 0) and phone B (Player B, member B, slot 1), three
matches (21:45, 21:49, 21:50). Roster flags `0x400230`, grid positions 0
and 1; `SET_COUNTDOWN` went out to both; StartMatch picked Spa (track 26).

- **Phone B started on the grid and could drive normally** at Spa, **on
  pole**, although the board showed phone A on pole.
- **Phone A was still in the air**, as both cars were in the v0.8 test.
- Each phone sent FinishedMatch 10532 two or three times per match
  (21:46:40, 21:50:20); not answered yet.

## Why: grid places count from 1

The race looks a grid place up with 0x12e8204 (slot whose `+0xac` equals
n; -1 if none). Its callers count from 1: the grid list at 0xa3f5b4
starts its loop at 1 (`add w20, w20, #1` before the first call) and
shows "Empty" for a place no slot has. So 1 = pole, and 0 is no place:
the v0.9 slot 0 (phone A), and both slots before v0.9 (unset), got no grid
spot and stayed at the origin in the air. Phone B's 1 made it pole.
Fix (`rr3_mp_server.py` v0.10): grid position = slot + 1. The board's
order (phone A first) is the slot order, which then matches the grid.

## Debug menu Time: "Override Server Time" (2026-10-22)

Tom: turning **Time > Override Server Time** on, on both phones, made the
OMP cards count down and agree. What it does:

- The switch is a byte at **0x1fb5520** (GOT 0x1f6dcf8, `.bss`, so 0 =
  NO at every game start). The menu toggles it (handler 0xa68848, `eor
  #1`); its label (YES/NO) comes from 0xe32d00. "Server Time Offset
  (seconds)" is an int at **0x1fb5524** (GOT 0x1f6e5b8; the menu's
  Add / Remove Days, Hours, Minutes, Seconds buttons 0xa68878 and Reset
  0xa688cc change it; there is no slider in the menu), "Force Unreliable
  Time" a byte at 0x1fb5521, which has no effect in develified libs
  (correction 2026-11-09: [debug-menu.md](debug-menu.md), "Time submenu").
- The game's time function **0x14163f4** (the time the OMP card and the
  race rotation use, section "Which race is current") returns, when the
  byte is set, **`time(NULL)` + the offset: the phone's own clock**, not
  the server's. When it is not set, it returns the Cloudcell time
  object's cached value (`+0x14`, stored once when 0, 0x14164c8..0x14164d4,
  then clamped to its `+0x10` .. `+0x10` + 7 days): that cache is what
  froze the cards.
- So the cards agree with each other and with our server only as long as
  the phones' clocks are right (normally automatic network time). A
  player who changes the phone's clock changes their own card, not the
  race (the server's StartMatch picks the track).
- Nothing in the game saves the byte. The only other writer is the
  constructor of `MachineLearningEnvironment` (0x9fd278, sets it to 1), a
  test mode.

How we could keep it on (not decided, a design question for Tom): add it
to our own settings file, `rr3_debug_menu.py` part `settings`
(`files/doc/debug_menu_settings.dat`, now AI Skill + Race Selector): a
new version would store the byte on each toggle (a hook at the handler's
`strb`, 0xa68858, as for the Race Selector at 0xa685e4) and set
0x1fb5520 at the load point (0x12f1c0c); "YES by default" would be the
value used when the file has no entry. The other way is to find why the
cache `+0x14` never refreshes (our server's time answer?) and fix that on
the server, with no lib change. Not traced.

Done 2026-10-27 (issue #195): `rr3_debug_menu.py` part `settings` v4, YES
by default for everyone, a saved NO is kept (Tom). The hook is on the
handler's tail call `0xa6885c` `b 0xe32728` instead of its `strb` (the
handler has no frame). Not tested in game.

## Why the cached time never refreshes: `/time` gets no answer (2026-10-22)

Option (b) of "Debug menu Time" (Tom: research first). The time object
read by 0x14163f4 is saved with the profile (serializer 0x1415b10, field
names in the lib): `+0x8` m_nTimeLocalHighest, `+0x10`
m_nTimeServerReliable, **`+0x14` m_nTimeServerCached**, `+0x18`
m_nTimeFirstVerified, `+0x30` m_nLocalClockModifiedCount, `+0x34`
m_nTimeServerOnClockModified, `+0x38` m_nLocalToServerTimeDelta, `+0x3c`
m_bHasLocalToServerTimeDelta.

0x14163f4 (override off): if `+0x3e` ("live") is set it returns
Cloudcell's synchronized server time (vfunc 0x168). Otherwise it reads
that time (vfunc 0x170) and sets `+0x3e` only once it has moved at least
9 s past the mark `+0xc` (stored at load, 0x1415d44); until then it
returns the saved `+0x14`. So the cards stay frozen while Cloudcell has
no synchronized time.

Cloudcell's time comes from `cc::ServerTimeManager` (vtable 0x1f65b88,
ServerTimeManager.cpp):

- It sends its own request, **`GET /time`** on the Cloudcell domain
  (0x1cef164: the path "time"; URL builder 0x1c762b8, its only caller),
  and records the local send time (`+0x78`).
- On the reply (header callback 0x1cef8a4) it stores the local receive
  time (`+0x80`) and **`strtod` of the `X-Request-Start` header**
  (`+0x88`), so the value is a plain number of **seconds** (Unix time;
  decimals allowed). 0x14163f4 turns the result into a u32 of seconds,
  so it cannot be milliseconds.
- `SetAveragedTimes` (0x1cefb80) averages up to 5 samples (median, drops
  outliers, logs "CC: Server time returned; server time: %f ..."). The
  getter 0x1cefa94 returns 0 until there is an average (`+0xa8` 0).

**Why it fails here:** `rr3_cc_local.py` moves the host for every
Cloudcell request but changes the port and scheme only for CC_Sync.php.
The `/time` URL builder loads the port from the domain info
(0x1c7631c `ldr w4, [x22, #0x18]`, 443), and the request constructor
uses https when the port is 443 (0x1c75674). So `/time` goes to
`https://198.51.100.8:443/time`, where nothing listens. None of Tom's
`rr3_cc_server.py` logs show a `GET /time`. No sample, no synchronized
time, cards frozen at the saved `+0x14`.

Decided (Tom, 2026-10-22): no lib change for now; wait for a proper
https server on 443 (like devel's), which must answer `GET /time` with
`X-Request-Start` in seconds. Until then, tests use the debug menu's
Override Server Time. The fix considered for http:8080 setups:

1. Lib: 0x1c7631c `ldr w4, [x22, #0x18]` -> `mov w4, #PORT` (8080), so
   `/time` goes to the same http server as CC_Sync.php (https only on
   443). One instruction; 0x1c762b8 is used only by `/time`. Free in
   `tables/lib-patch-sites.csv`. Would be a new version of
   `rr3_cc_local.py` part `port`.
2. Server: `rr3_cc_server.py` answers `GET /time` with 200 and
   `X-Request-Start: <Unix time in seconds>`.

Untested assumptions: that the reply status and body do not matter (only
the header callback was read), that a few samples are enough, and that
once Cloudcell has a time the cards go live (the 9 s check above). A
real server time also decides which limited-time events are live
(`docs/community-leaderboard-server.md`): it should be the real time.

**Implemented (2026-10-27, issue #197):** both, as `rr3_cc_local.py` sync
v2 (`mov w4, #PORT` at 0x1c7631c, same `--port` as the syncs) and
`rr3_cc_server.py` v5.14 (`GET /time` -> 200, `X-Request-Start`). Not
tested in game. Docs: `docs/cloudcell-test-server.md`, "Server time";
details in `docs/details/cloudcell-test-server-details.md`, "Sync v2".

## Test of v0.10 with two phones (Tom, 2026-10-22)

`rr3_mp_server.py` v0.10, `rr3_cc_server.py` v5.4, phone A + phone B, two
matches (22:23 Nürburgring GP, track 72; 22:30 Spa, track 26).

- **Both cars start on the grid and both can drive.** Each phone sees
  the other car (screenshot: "Player B +9m" beside the car on the
  straight).
- **Movement is smooth** (Tom) and **the race positions change with who
  is ahead**.
- Round trip, our reliable packets to each phone's DataAck
  (`mp_server.txt`, about 25 samples per phone, Tailscale): median 7 ms
  (phone A) / 8 ms (phone B), up to about 100 ms. Positions (msg 12) are
  unreliable and have no ack, so this is not a measure of them.
- A car left standing still is disqualified: a 5 s countdown starts
  after 10 s without moving, any movement clears it (Tom). Only the
  standing car; the other carries on.
- Each phone sent FinishedMatch 10532 two or three times per match; not
  answered yet.

## The idle disqualification (2026-10-22)

The HUD's OMP check, 0x10045b8, every frame:

- Returns at once when the byte **0x1f9fae1** is set (GOT 0x1f6e6f8).
  That is the debug menu's **OMP > Disable Idle Disq** (handler 0xa717e0,
  label 0xe33710); the eSports setup 0xd007bc also sets it. Not saved,
  like Override Server Time.
- Idle timer: `+0x368` adds the frame time (ms) while the car counts as
  not moving; it is reset to 0 when the car's `+0xecc` is 33 or more and
  its `+0xe50` is below 2 (0x1004608..0x1004624; probably speed and a
  state, not traced). Time left = **15000** ms (0x1004630 `mov w10,
  #0x3a98`) minus the timer.
- When the time left is **4999** ms or less (0x1004750 `mov w8,
  #0x1387`), the HUD shows GAMETEXT_OMP_DISQUALIFICATION_IN_SECONDS with
  the seconds left; at 0 or below it disqualifies the player (vfunc
  0x250 with 1).
- A second timer in the same function: once some player has a value at
  `+0xb4` (probably the first finish), the others get **30000** ms
  (0x1004718) and the same countdown. Looks like "30 s to finish after
  the winner"; not tested.

How the limits could change (not decided, Tom's call):

- **Switch it off:** 0x10045ec `cbnz w8, ...` -> `b 0x10047c4` (always
  skip). Also skips the 30 s finish timer above.
- **Longer limits:** change the two constants. `mov` takes 16 bits,
  shifted by 0 or 16, so the total can be at most 65535 ms or a multiple
  of 65536 ms: for Tom's "3 minutes, then 30 s", the nearest values are
  196608 ms (`mov w10, #3, lsl #16`: 2 min 47 s idle + 30 s) or 262144 ms
  (3 min 52 s idle + 30 s), and the countdown threshold 29999 (`mov w8,
  #0x752f`). The countdown text uses the low 16 bits of the time left,
  which is fine below 65536 ms.
- All three sites (0x1004630, 0x1004750, 0x10045ec) are free. It would
  be a new part of `rr3_omp.py`. No server can change it: the limits are
  in the lib, not in any message.

## Race end and results screen (Tom, 2026-10-22)

Two phones, `rr3_mp_server.py` v0.10, Mount Panorama, debug menu OMP >
Disable Idle Disq on, Time > Override Server Time **off** on both.

- **Online racing works without Override Server Time.** The race track
  is our StartMatch pick; the time switch only fixes the OMP card.
- **The results screen comes up** ("ONLINE MULTIPLAYER / MOUNT
  PANORAMA"), POS / DRIVER / RATING / TIME: 1 "Guest" BMW M4 GT3
  05:38.532, 2 Player B BMW M4 GT3 11:35.448.
- **The phone's own name is "Guest"**: its local name (no social log-in),
  not the slot name we send. The other player's name is ours.
- **Heading "DNF" although the phone is 1st, and both RATING circles
  keep spinning.** Both phones sent FinishedMatch 10532 two or three
  times; `rr3_cc_server.py` does not answer it. Likely the game waits for
  that reply for the rating and the result (not traced).
- With Disable Idle Disq on, the first car seemed to wait for the other
  to finish before its results (Tom, unsure). Fits the lib: the switch
  skips the whole check 0x10045b8, including the 30 s "finish after the
  winner" timer (section "The idle disqualification"). So the plan there
  is longer idle limits, not switching the check off. Not tested.

Next when resumed: decode the FinishedMatch 10532 request and reply
(writer/reader in CC_Helpers, as StartMatch 10626 in "Q9"), answer it in
`rr3_cc_server.py`, then the own name ("Guest") and the idle limits.

# Remote cars and the AI Skill override "Dead" (research, 2026-10-26, issue #168)

Develified lib, static analysis only. Question from #168: player 910001 (b37,
debug menu `settings@v2` saves AI Skill) sees the other OMP cars stand
still although the server relays their positions. Does a saved AI Skill
**Dead** (`-2`) also stop remote players' cars, not only AI cars?

## Three flags on each race car

Race cars are `game+0x5508`, 43 of them, 0xaa0 bytes each (the same
object the AI notes call `car`, `docs/details/ai-difficulty-details.md`).

| Flag | Set by | Meaning |
|---|---|---|
| `+0x459`, `+0x45a` | 0xc2d77c `SetDriving(car, on)` | the car may drive |
| `+0x45b` | 0xc2d804 `SetPlayerControlled(car, on)`: `on` and a game byte is 0 | driven by this phone's player |
| `+0x6cc` | 0xc2d734 `SetNetworkControlled(car, on)` (also tells the car's `+0x278` / `+0x270` objects) | driven by another phone (OMP) |

- `SetDriving` (0xc2d77c): when `on`, `+0x45b` is 0 and the effective AI
  override (0xbd3b90 on `car+0x738`) is `-2`, it **returns without setting
  `+0x459`/`+0x45a`**. It does not look at `+0x6cc`.
- `IsDriving` (0xc2d7c4): `+0x459` and `+0x45a` and (global
  `[0x1f6f930] != 0` or `+0x45b`).
- The OMP lobby reader marks each remote slot's car network-controlled:
  0xbadfbc..0xbadfd0 (`game+0x10c78` mode 0xc or 0x18, the slot not this
  phone's) calls `SetNetworkControlled(car, 1)`. Nothing there sets
  `+0x45b`, which only `SetPlayerControlled` writes, so a **remote car is
  not exempt from Dead**: for `SetDriving` it is an AI car.

## What happens to a car that is not driving

The race update loops over all 43 cars at 0xb15788..0xb157dc. For each
car where `IsDriving` is false (and two bytes at `[x23]`, `[x23+1]` are
0), it zeroes the car's motion: `car[0]+0x124 = 0`, `car[0]+0x100..0x108`
= the zero vector at GOT 0x1f6f1d0, `car[0]+0x134 = 0`. No `+0x6cc` check,
so remote cars get this too.

Opponent grid setup (0x10299ec loop, and a second one at 0x1029ab8) calls
`SetDriving(car, 1)` and then `SetPlayerControlled(car, 0)` for each
opponent: under Dead their driving flags stay off.

## Reading

With AI Skill saved as Dead, a remote car's `+0x459`/`+0x45a` stay off
(`SetDriving` treats it as AI), `IsDriving` is false, and every frame the
race update zeroes its motion. That fits #168: positions arrive (the
server log shows them), the cars don't move, and member 910001's own car (with
`+0x45b`) drives and sends normally. The offline symptom (AI cars stay
on the grid) is the documented Dead behaviour.

Not shown (gaps):
- That OMP's race start goes through `SetDriving(car, 1)` for remote cars
  (0x10299ec is an opponent grid setup; which modes use it was not traced).
- That zeroing the motion is what freezes a network car, rather than the
  path that applies msg 12 samples also checking the driving flags. The
  msg 12 handler 0xbab894 stores the samples in the vector at `car+0x38`
  (`+0x28` object, ctor 0x1580f48, entries of 0x60 bytes); its reader was
  not found.
- Either way the cause is the same: a remote car is not exempt from Dead.
  The cheap confirmation is #168 step 1 (AI Skill back to None on member 910001's
  phone, then an OMP race).

## Fix options (design question for Tom, not decided)

1. `rr3_debug_menu.py` part `settings`: don't keep Dead across starts
   (load reads `-2` as None, or the setter doesn't save it). Dead stays
   usable for one session. Smallest change; also stops the offline case.
2. A lib patch so remote cars are exempt: in `SetDriving` also skip the
   Dead check when `+0x6cc` is set (0xc2d794..0xc2d798, needs a few
   instructions, so a cave). Keeps Dead for AI in OMP rooms that have
   AI, if any.
3. Both.

# Car list per league (research, 2026-10-27)

Develified lib, static analysis, after Tom's swap test on the community
server (`rr3_cc_server.py` v5.14).

**Test.** The schedule sent GT3 (`OMP_V1070_TOURNAMENT_005`) as car list 1,
GTE (`OMP_V1010_TOURNAMENT_005`) as list 2, GT4 (`OMP_V800_TOURNAMENT_003`)
as list 3; every track offered only GT3s. With lists 1 and 2 swapped, every
track offered only GTEs (Nürburgring, then Bathurst on the next rotation).
So the cars do not follow the race: the game uses car list 1 for all three.

**Why.** The three car lists (10536 fields 4-6, resolved to car vectors at
S+0x48, +0x60, +0x78 by the code at 0xf7ff3c..0xf80260; schedule `+0xb8`, `+0xd0`,
`+0xe8`) are read by two getters, both with a league argument w1:

| Getter | Does | League 1 | League 2 | Other |
|---|---|---|---|---|
| 0xf746ec | copies the car list (into x8) | `+0xb8` (field 4) | `+0xd0` (field 5) | `+0xe8` (field 6) |
| 0xf74570 | true if any car of the list passes 0xcc7a10 / 0x153eb20 (owned or lendable, not traced) | same | same | same |

Both need the schedule state `+0x1cc` = 4 (synced). This is the same
league switch as the laps in 0xf74168 (`S+0x20 + i*0xc + {1: 0, 2: 4,
else 8}`). Callers of 0xf746ec:

- 0xa9c2c0: league **1** (constant).
- 0x14ca448: league from `[[GOT 0x1f6d5d8]+0x54c0]+0x188` `+0x120`, which
  the same function sets to **1** at 0x14ca1d8 just before (Race Now
  path; the string checks before it are the OMP availability checks).

0xf74570 has no direct `bl` callers (called through a pointer, not traced).

**Reading (inferred).** The schedule describes three leagues, matching
the A/B/C settings in onlinemp.dat (`league_b/c_race_unlock_count` 10,
`event_reward_RD_A/B/C`, `event_rewards_FAME_A/B/C`, the 13 `LEAGUE_A_*`
groups). Each league has its own car list and its own lap count per race,
and the current race is `(flag + league + t / period) % 3`, so at any
moment the three leagues are on three different tracks of the same three.
Develified 14.0.1 only ever passes league 1, so:

- field 4 is the only car list used; 5 and 6 only have to be valid keys
  (or empty);
- one car class per event; the three tracks rotate under it every
  field-19 seconds (300 s when 0);
- per-race laps: only the first of the three words per race (fields 21,
  25, 29) is used.

If `mp+0x120` (StartMatch reply field 4, we send 0) is the same object as
the one set at 0x14ca1d8, a StartMatch reply would set the league for the
race itself: 0 = "other", i.e. list 3 and the third lap word. Not traced,
not tested; our races so far kept the car picked before matchmaking.

**Consequences for `rr3_cc_server.py`.** The schedule file's "car group n
goes with race n" is wrong: `cars` belongs to the event (league 1), not to
a race. The format should take one car group for the event (sent as field
4; fields 5 and 6 the same key or empty) and could expose field 19 as the
rotation period (StartMatch's race pick, `OMP_PERIOD`, must use the same
value). Done in `rr3_cc_server.py` v5.15 (one `cars` per event, sent in
fields 4-6; optional `period` in field 19 and the StartMatch race);
untested in game.

## League unlock: no reader found (2026-10-27)

Asked: were leagues based on rating? The onlinemp.dat loader (0xf7284c,
key compares from 0xf73094) stores `league_b_race_unlock_count` at
schedule `+0x2a4` and `league_c_race_unlock_count` at `+0x2a0` (both 10 in
Tom's file; the constructor 0xf728fc zeroes `+0x2a0..+0x2bf` first). The
other words nearby (`+0x2a8..+0x2bc`) are the `event_reward_RD_*` /
`event_rewards_FAME_*` keys loaded by the same switch.

No code was found that reads `+0x2a0` / `+0x2a4` of the schedule: no
32-bit load from those offsets in the OMP code (0xf60000..0xf90000), no
small getter returning them, and the only load after taking the schedule
pointer (GOT 0x1f6dac0) at 0xf39818 is a different object's `+0x2a0`.
Indexed reads (base + league * 4) were not searched exhaustively.

So (inferred): the names say leagues B and C opened after a **race
count**, not a rating, but in 14.0.1 the unlock is dead data: nothing
reads it and both car-list callers pass league 1. No link from the OMP
rating to the league was found either.

# Loaned OMP car: stock cars for everyone? (research, 2026-10-28, issue #227)

Develified lib, static analysis. Question (Tom): can OMP force stock cars?
The lead: Race Now lends a car when you own none of the schedule's group.

## The loan

Race Now (0x14ca0fc, the function that also sets the league to 1) copies
the schedule's car list (0xf746ec, league 1) into the car-select object
(`[x20+0xe78]`, list at `+0x2e0..+0x2e8`), then calls **0x149de80**, which
picks at most **one** car of the list to lend:

1. Reads two server variables (0x13c2654): `OMP_LoanCarIndexMap`
   (default `-1`; a comma list, `,`-separated, not decoded) and
   `OMP_LoanSlowestOrFastestCar` (default `slowest`; compared lower-case
   with `fastest` at 0x149e7bc: `fastest` = the last car of the list,
   else the first, inferred from `w23 - 1` / `w25`).
2. 0x149e7e4: car = list[index]; its id via 0xca3d64.
3. 0x149e820: **0x153ea90(garage, id, 0)**: true when the player owns that
   car; then **no loan** (`tbnz w0, #0` at **0x149e824** jumps to the end).
4. Not owned: 0xc95318(x28, garage, 0x10aba08(), car, 0, 0) makes a new car
   object (through 0xc9538c: car description lookup 0x153ecd0 /
   0x153ebb0, new object, constructor 0xca430c; the two zero arguments
   go to bytes `+0x384` / `+0x385`, loan flags, inferred), and 0x149e888
   puts it in the list slot instead of the description.

Strings next to it: `m_bShownLoanedCarPopup`,
`m_nLastScheduleWeekWhereLoanPopupWasShown`, `m_vShowLoanPopupForCar`
(the "car lent" pop-up, once per schedule week).

## What this means for "stock only" (inferred, untested)

- Only one car of the group is ever lent, and only when not owned. Every
  other car in the group, and the lent one once owned, is the player's
  own garage car with its upgrades.
- A lent car is a new object built from the car description, not a copy
  of a garage car, so it is **probably stock** (no upgrades exist for a
  car the player doesn't own). Not confirmed: whether 0xc9538c copies
  anything from the garage (0x153ecd0 / 0x153ebb0 not traced).

## Patch idea (not designed yet)

1. At **0x149e824**, never skip the loan (e.g. `tbnz` → `nop`): the
   chosen car is lent even when owned, so that one car is stock for
   everyone.
2. Make the group **one car** wide, so there is nothing else to pick:
   onlinemp.dat groups have 2-11 cars, so either a group edit (game data
   on every phone, `rr3_nct.py`) or a lib change that keeps only the lent
   car in the list (after 0x149e888).
3. Or lend **every** car: loop 0x149e7e4..0x149e888 over the whole list
   (a cave; more work).

Checks before a design: an in-game test of what a lent car drives like
(a player who doesn't own the group's first car: PR shown in car select,
upgrade screen); whether car select lets a player pick an owned car
instead of the lent one; who reads `+0x384` / `+0x385`; whether results
or the game server see upgrades at all (the other phones only get
positions, so "stock" is only enforced on each phone itself).

# Stock cars in OMP without touching the garage (research, 2026-10-28, issue #227)

Develified lib, static analysis. Question (Tom): can multiplayer race
every car stock, owned cars included, without losing anyone's upgrades?

## Owned cars today

The loan (section above) only replaces one unowned car. The lent car is
added to the garage for good (the pop-up we saw in the b33 test: "VIP,
Upgrades, Tuning, Driver and Principal XP, and customizations will remain
on the car permanently"), so lending owned cars is no route to stock. Every
owned car of the group races with its upgrades.

## Where upgrades live

- **Per car:** `[car+0x190]` is the car's state ("power player state",
  the save's `m_PowerPlayerState`); its upgrade set is at `+0x20`
  (getter 0xca4650: `ldr x8, [x0, #0x190]; add x0, x8, #0x20`), tuning
  data behind `+0x10`.
- **Upgrade set** (Character/Upgrade.cpp): `+0x28` area pointers, `+0x30`
  level per area (`IDX:[k]` in the save), `+0x38`/`+0x40` timers, `+0x48`
  flags, `+0x50` area count; each area's stages at area `+0x60..+0x68`,
  40 bytes each. Functions: level of area k 0x15546bc, total upgrades
  0x1554634, **reset all to 0** 0x155354c (the debug menu's Remove
  Upgrades), copy 0x1551688 (dst, src), constructor (empty set)
  0x1555934.
- **Car performance** (power/CarPerformance.cpp, Legacy and Power2
  variants, factory 0x12f486c, constructors 0x12f4a68 and inline): an
  object that holds **its own copy** of an upgrade set (constructed empty
  at `+0x350`) and the other inputs. The car's real levels are copied in by
  **0x1311b30**(record, &car+0x190): `0x1311b84` copies the car's upgrade
  set into `record+0x348`, then tuning from `[state+0x10]` into
  `record+0x170...`. A sibling, **0x13116d0**, fills the same record from
  the car description with an **empty** upgrade set (0x13118a4 copies a
  fresh 0x1555934 set): a stock record already exists in the game.
- Callers of 0x1311b30: 0x9e67e4, 0x9e6c2c, 0xa92974, 0xa92a14, 0xa98e50,
  0xca4420 and 0xca450c (Car PR from the record: `+0x64c`/`+0x650` =
  the car's min/max PR), 0xca76c4, 0xddb770, 0xddb7dc, 0xeda220,
  0xf4cf7c, 0x1312278. Which one builds the **race** car's physics is
  not traced yet.

Not for us: OMP sends the car's total upgrades only to EA analytics
(0xf780ec: "Multiplayer" event with "Upgraded Count", "MatchmakingELO";
0xf7816c), not to the game or Cloudcell server. `GAMETEXT_STOCK` /
"USE STOCK" is the stock livery, not performance. The event "rental"
code (0x1496c08) resets a showroom car's upgrades (0x155354c) and sets a
fixed ratio (0x1555514); it writes the car itself, so it is no model for
owned cars.

## Patch idea (not designed)

While an OMP race (or the OMP car select) is active, make the performance
record ignore the car's upgrades: at **0x1311b84**, copy an empty set (or
call 0x155354c on `record+0x348` after the copy) instead of the car's,
and decide whether tuning (`[state+0x10]`) is skipped too. The garage,
the save and every other mode keep the real upgrades, since only the
record is changed. Needs a cave (a flag test plus a call).

Still to find before a design:
1. Which 0x1311b30 caller builds the race car (and whether the record
   is rebuilt during a race).
2. A reliable "OMP active" flag readable there (candidates: the OMP
   state at schedule `+0x1cc` = 4 is only "schedule synced"; the
   multiplayer object `[[GOT 0x1f6d5d8]+0x54c0]+0x188`, whose `+0x120` is
   set at Race Now; the game mode of the race).
3. Whether car select's PR and the race agree (both should read stock).
4. In-game check of the result: same PR for an upgraded and a stock copy
   of one car in OMP; the garage still upgraded afterwards.

## Design proposal: `rr3_omp.py` part `stock` (2026-10-28, not built)

Decided (Tom, 2026-10-28): stock in OMP = **no upgrades and no tuning**;
the garage keeps both.

**Why 0x1311b30.** It is the only code found that reads a car's upgrade
set and tuning (`[car+0x190]`) into a performance record; the other
record writers copy record to record (0x12fc9e0) or build a stock record
from the car description (0x13116d0). So whichever caller builds the race
car's record, a gate inside 0x1311b30 applies. The copy into the record is
deep (0x1551688 copies level by level into the record's own arrays; only
the area definitions at `+0x28` are shared pointers), so resetting the
record's levels with 0x155354c can't touch the car's.

**Gate.** The OMP state `[ [GOT 0x1f6dac0] ]+0x4cc` is 0 when idle, 1
match creation, 3 StartMatch sent, 4 match started, 5-8 later stages
(race, results), and is set back to 0 on the many exit paths (0xf77758,
0xf7aa04, 0xf7ad4c, 0xf7b07c, 0xf7cfac, 0xf7d054, ...). Gate: **state 3
to 8** (an OMP match in progress). Car select comes before (state 0), so
its PR still shows the upgraded car; the race is stock. Rejected:
`mp+0x118` = 6 (set when matchmaking starts, reset to 2 only by the
multiplayer object's init 0x12e58ac, so it may stay 6 after OMP).

**Patch** (3 sites, all free in `tables/lib-patch-sites.csv`):

| Address | Develified | Patched |
|---|---|---|
| 0x1311b84 | `bl 0x1551688` (copy the car's upgrades) | `bl CAVE` |
| 0x1311b88 | `ldr x8, [x20]` | `nop` |
| 0x1311b8c | `ldr x21, [x8, #0x10]` (tuning pointer) | `nop` |
| 0x1311b90 | `cbz x21, 0x1311d18` | unchanged: x21 = 0 takes the "no tuning" path, which builds default tuning from the car description (0x131310c) |

CAVE (in the unreferenced debug function cave 0x1583704-0x15846a8, free
from 0x1584304; 19 instructions, 0x1584304-0x1584350):

    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   0x1551688              ; the original copy (x0 = record+0x348, x1 = car's set)
    adrp x8, 0x1f6d000
    ldr  x8, [x8, #0xac0]       ; GOT: OMP object pointer
    ldr  x8, [x8]
    cbz  x8, real
    ldr  w9, [x8, #0x4cc]       ; OMP state
    sub  w9, w9, #3
    cmp  w9, #5                 ; 3..8: match in progress
    b.hi real
    add  x0, x19, #0x348
    bl   0x155354c              ; record's levels to 0 (stock)
    mov  x21, xzr               ; no tuning: default tuning
    b    out
    real:
    ldr  x8, [x20]              ; the two instructions moved from 0x1311b88
    ldr  x21, [x8, #0x10]
    out:
    ldp  x29, x30, [sp], #16
    ret

(x19 = record and x20 = &car state are callee-saved in 0x1311b30 and
kept by 0x1551688; x21 is set at 0x1311b8c in the original, so the cave
sets it in both paths.)

**Tool (done 2026-10-28, `rr3_omp.py` part `stock` v1, untested in
game; every byte in `docs/details/multiplayer-details.md` section 8):** a new part `stock` in `tools/rr3_omp.py` (parts `nosocial`,
`host`), version `stock@v1`, `check` / `--restore` as for the others,
the cave in `REQUIRES`; `rr3_patch_sites.py update` + `check`; test in
`tools/tests/rr3_omp_test.py` (bytes at the 3 sites and the cave, and an
emulated run of the cave with state 0 and 4 if the test harness allows).

**What to check in game** (needs a build, Tom's call):
1. An upgraded, tuned car in OMP drives like stock (top speed, PR on the
   results screen if shown); the same car in career afterwards still has
   its upgrades and tuning.
2. Quitting mid-race, then a career race: upgrades back (the state reset).
3. The race record is built at state >= 3. If the race is still
   upgraded, the record was built earlier (car select) and the gate has
   to widen (e.g. Race Now's car select).

# Matchmaking again after a race only works from the main menu (research, 2026-10-28)

Reported by Tom: after an OMP race, matchmaking again does nothing for
every player; going back to the main menu first works. Develified lib,
static analysis, and a read of `rr3_mp_server.py` v0.16.

## Not the master server (inferred from the code)

`rr3_mp_server.py` deletes a room from its list when it locks (`lock()`:
"the next phone gets a new room"), and a JOIN_PUBLIC_ROOM on the same
connection after a race makes a new room (`game_message`, 36). Nothing
there keeps a raced phone out. Not checked against a log of a failed try.

## The phone waits for the FinishedMatch reply

- At race end **0xf7a694** builds FinishedMatch 10532 (ctor 0xce8a14),
  with reply callback **0xf7b22c** (pointer at 0x1f73c98, next to
  0xf79e38 at 0x1f73c90), and sets the OMP state `omp+0x4cc` to **5**
  (0xf7a830).
- 0xf7b22c, on the reply: state 5 and the reply's checks pass (`[x19]`,
  0x991c8c, `[x19+0x20]`) → **6** (0xf7b3a0); otherwise → **7**
  (0xf7b43c).
- `rr3_cc_server.py` does not answer 10532, so the state **stays 5**.
- The matchmaking screen's update **0xf36894** (strings
  `GAMETEXT_OMP_SYNCING_RESULTS`, `GAMETEXT_OMP_WAITING_FOR_OPPONENTS`):
  state 6 with 0xf7e540, or 7 with its flag, ends the wait; **state 5
  returns at once** (0xf36934 `b.eq 0xf369dc`) and never reaches the
  periodic retry at 0xf369ac..0xf36a3c (0xf7d894, then 0xf7a5d8 with up
  to 10 tries). So a phone in state 5 shows the matchmaking screen and
  never matchmakes.
- The main menu path resets the state: **0xf77724** (state 0, `+0x590`
  0; 29 callers, among them the car select and OMP entry screens) runs
  when OMP is entered from the menu, so the next match starts from 0.
- The same unanswered 10532 explains the race-end symptoms seen on
  2026-10-22 ("DNF" heading, rating circles spinning, 10532 sent two or
  three times per phone): section "Race end and results screen".

Other checks of the state: 0xf79c90 and 0xf77314 act only in states
1, 2, 3, 5 (mask 0x2e); 0xf39b80 (`GAMETEXT_OMP_VERIFYING`) also waits
in state 5.

## Fix options

1. **Answer 10532 in `rr3_cc_server.py`** (recommended): a reply that
   0xf7b22c accepts moves the state to 6, which should also end the
   "DNF" and the spinning rating. Even a reply it rejects moves it to 7,
   which lets the matchmaking screen retry. Needs the 10532 request and
   reply layouts (CC_Helpers class with ctor 0xce8a14, reader in its
   vtable, as StartMatch 10626 in "Q9"). Not decoded yet.
2. A lib patch treating state 5 like 7 on the matchmaking screen
   (0xf36934). Only hides the problem; not proposed.

## FinishedMatch 10532 decoded, answered by `rr3_cc_server.py` v5.19

Class ctor 0xce8a14, vtable 0x1e5af88 (GOT 0x1f70938): writer 0xce85dc
(+0x10), reader 0xce8e3c (+0x18). Request and reply fields:
`docs/details/multiplayer-details.md` section 5b. The reply's head is the
StartMatch reply's (the callback copies it to `omp+0x3f0` the same way);
after it come n player rows (u32 key + 5 u32 into maps R+0x50, +0x68,
+0x80, +0x98, +0xb0) and a final flag. The reader never rejects: after the
rows it always calls the callback (an empty payload too, with every field
0, which gives state 7). The callback needs fields 1-3 non-zero for state
6. v5.19 sends the head with the match's own id, track and laps (kept from
its StartMatch, the per-player value `[slot+0x290]` being the same in both
requests) and no rows. **That was not enough** (Tom, 2026-10-29: phones stuck on "server
verifying results", cars driving on): in state 6 the verifying screen
0xf39b80 waits for 0xf7e540, which needs rows (first row's position not
0) and builds the results table from them. Row values, from the results
filler 0x1003c84 and the phone's own maps: position (row index + 1),
status (the request's `omp+0x5c8` value; 0 shows no time, 2 skips the
row), time (the request's `omp+0x5b0` value), column 8, column 9 (the
local player's goes to `omp+0x1ac`, logged as `MatchmakingELO`; guessed
rating). v5.20 sends one row per player of the request. Untested in game.

# Room starter count for ratings (research, 2026-11-02, issues #256, #258)

Question (#258 A3, A7, B5): how does our server know how many players
started a room, and who they were? Read from the code and the notes
above only (no lib work, no test). Short answer: **the CC server already
has it, from StartMatch 10626.** No master/game server link is needed.

## What the CC server sees
- **StartMatch request** (section "Q9"): field 8 = n players
  (`mp+0x128`, the `LOBBY_SETTINGS` player count), then per player the
  unique id `[slot+0x290]` and car. Every phone of the room sends it.
- **The unique id is the member id.** `rr3_mp_server.py` (v0.6+) sends it
  in the roster (flag bit 9): the phone's claimed member id (msg 29), or
  `0x80000001 + slot` for a phone without one or claiming an id already in
  the room (v0.11). So StartMatch's list = the starters, by member id.
- **The room is already identified across phones:** `rr3_cc_server.py`
  keys each match by (week, sorted unique ids) and derives the same match
  id for every phone (`start_match_reply`, `OMP_MATCHES`, v5.19).
- **FinishedMatch request** (`docs/details/multiplayer-details.md` §5b)
  carries the same n and ids, plus each player's time and status *as
  that phone saw them*, and the sender's local slot (field 7). So each
  report says who sent it and what it saw of everyone.

## Consequences for the design (proposed)
- Starters = the n ids of the match's StartMatch. Finished / left = from
  the FinishedMatch reports, by local slot (one report per phone). A
  phone that never reports by the A7 timeout = DNF.
- Ids `0x80000000 + k` are not members: they count as starters (for the
  50 % + 1 quorum and the B5 "2 starters"), but get no rating / unlock.
- `OMP_MATCHES` is memory only (2 h): a CC server restart mid-race loses
  the match. Settling needs it kept (in `data/` or until settled).

## Still open (untested)
- **Leaving before StartMatch:** whether a phone that left the locked
  room (`rr3_mp_server.py` v0.14 `gone`) is still in the other phones'
  roster, so in n. Not traced; a two-phone test would tell.
- **Status codes:** which `omp+0x5c8` values mean finished, DNF or left
  (only 0 = no time and 2 = skip row are known). *2026-11-05: the live log
  shows these two fields are position and time; see "FinishedMatch fields
  read from the live CC log" below.* Needed to tell a finisher
  from a leaver in another phone's report.
- Whether a leaver's phone sends FinishedMatch at all (inferred: no).
- Two phones' reports may disagree; proposed rule: a player's own report
  wins for themselves.

## Test to settle the open points (proposed, not run)
Current servers (`rr3_cc_server.py` v5.20+, `rr3_mp_server.py` v0.14+),
any build that already races OMP; no new build. The CC log already prints
`OMP StartMatch: match M, n players` and, per FinishedMatch, each player's
`id: place (time ms, status S)`. Keep both servers' logs and note the
clock time of each step.

1. **Both finish** (2 phones): race to the end on both. Expect two
   FinishedMatch lines; note the status each phone gives each player
   (= the "finished" code).
2. **One quits mid-race** (2 phones): phone B leaves through the pause
   menu after lap 1; A finishes. Note: does B send FinishedMatch (a line
   with B's local slot)? Which status does A report for B?
3. **One drops mid-race** (2 phones): B kills the app or turns on
   airplane mode after lap 1; A finishes. Same notes as 2 (is "dropped"
   a different code from "quit"?).
4. **One leaves before the start** (3 phones): after the room locks
   (roster shown), C backs out before the race loads. Note `n players` in
   A's and B's StartMatch lines (2 or 3?) and whether the race starts.
   With only 2 phones, A alone fails StartMatch check 5, so 3 are needed.

Report: the log lines of each case. They answer "status codes", "leaver
sends FinishedMatch" and "left before StartMatch" above.

# FinishedMatch fields read from the live CC log (research, 2026-11-05, issues #262, #359)

Source: the 9 `OMP FinishedMatch` lines and their StartMatch lines in
`cc.log` on devel's box (CC v5.20+), four 2-player races on track 24/26,
3 laps: three on 2026-11-03 (b50, members 1000 and 1001; **1001 quit
each race by hand**, Tom) and one on 2026-11-04 (b48, members 910001 and
1004, both finished). No lib work. The log prints each player as
`id: place (A ms, status B)`, where `place` is the server's own ranking,
A is the row's 2nd u32 and B its 3rd; the 4th (the u8 `[slot+0x7e]`) is
never logged.

| Race | Sender | Its row for itself (A, B) | Its row for the other (A, B) |
|---|---|---|---|
| 11-03 02:56 | 1001 (quit) | 2, 22942 | 1000: 0, 0xFFFFFFFF |
| | 1000 (×2) | 1, 23151 | 1001: 2, 22942 |
| 11-03 02:59 | 1001 (quit) | 2, 72074 | 1000: 0, 0xFFFFFFFF |
| | 1000 (×2) | 1, 73080 | 1001: **2, 0** |
| 11-03 03:15 | 1001 (quit) | 2, 35876 | 1000: 0, 0xFFFFFFFF |
| | 1000 (×2) | 1, 36176 | 1001: 2, 35876 |
| 11-04 08:26 | member 910001 (×2) | 1, 341662 | 1004: 0, 0xFFFFFFFF |
| | 1004 | 2, 371762 | member 910001: 1, 341662 |

## Findings
1. *(Corrected 2026-11-09, #521: the 2nd u32 is the **status**, 1 finished / 2 left / 0 none; see "FinishedMatch reply rows" below.)* **The 2nd u32 is the finishing position the phone gives that player**
   (1-based; **0 = not finished yet**), **the 3rd is the race time in ms**
   (**0xFFFFFFFF = no time yet**). Proof: the b48 race, both finished:
   member 910001 position 1 at 341.7 s, 1004 position 2 at 371.8 s, and 1004's
   report reached the server 30 s after member 910001's (= the 30.1 s gap). The
   phone's own report for itself always has a position and a time.
2. **`rr3_cc_server.py` (v5.20–v5.42) reads them the other way round**
   (`finished_match_reply` unpacks `(value, time, status)`): its logged
   `place` and the positions it sends back are sorted on the wrong field,
   and `docs/details/multiplayer-details.md` §5b names the row "time
   (`omp+0x5b0`), status (`omp+0x5c8`)". Either those two maps are named
   the wrong way round, or the writer stores them in the other order; not
   traced. The reply echoes the two values in request order (row: key,
   position, B, A, 0, 1000) and the results screen came up with rows on
   2026-11-03 (#259 "Race end"); **whether it showed the right times** was
   not noted.
3. **A player who quits by hand still sends FinishedMatch**, once (the
   finisher's phone sends 2–3), with **the last position** and **the time
   at which they quit**. Their opponent's phone reports the quitter the
   same way (in one race with time 0).
4. **With only these two fields, a quit looks like a slow finish.** In
   the three quit races the quitter is position 2 with a time 0.2–1.0 s
   below the other player's, and both times (23–72 s) are far too short
   for 3 laps.
   **The game then ends the remaining player's race** (Tom, 2026-11-05:
   member A did not quit), 0.2–1.0 s later, with position 1 and that
   time: a "win" by the opponent leaving. Once the flag tells a quit, the
   quorum (#258 A3: finishers > starters / 2) keeps such a 2-player room
   unrated, if the quitter counts as left.
5. A report sent before an opponent has finished shows them as
   (0, 0xFFFFFFFF): the server must keep later reports (or the player's
   own) for that player.

## Consequences
- **#262** (log + test option) also: log the 4th u32 of each row (the
  likely finished / DNF / left flag), read the 2nd and 3rd as position and
  time, compute the logged and sent positions from them; keep the reply's
  byte order unless a test shows the times are wrong on screen.
- **Status codes are still open**: whether the 4th u32 tells a quit from a
  finish is the first thing to read once #262 is live. #259 "Ratings":
  "one quits mid-race" is partly answered (it reports, as last, with its
  quit time).
- **#360 / #263**: until the flag is known, a time far below the other
  finishers' or a time with no laps' worth of race is not proof of a quit;
  the settle step takes status from `OMP_STATUS` on the 4th u32.

Untested assumptions: that a dropped phone (app killed, no network)
sends nothing; that the game also ends the race when the last opponent
drops (not only quits).

## Update 2026-11-06: the flag doesn't mark a quit (CC v5.43+ log, #264, #259)

Match 586176931 (Spa, 3 laps, league 3, CC v5.50; Tom: member A
quit mid-race by hand, member B finished), as logged (member ids
replaced by A and B):

    from slot 0 = A; A: 1 (phone 2, 23759 ms, flag 0), B: 2 (phone 0, - ms, flag 0)
    from slot 1 = B; A: 2 (phone 2, 23759 ms, flag 0), B: 1 (phone 1, 23932 ms, flag 0)

The quitter's own row and the finisher's both have **flag 0**, so the
4th u32 is not a finished / left status (at least for a hand quit). The
quitter is last on both phones with the time he quit; the finisher's race
was ended by the game 0.17 s later. **Consequence (CC v5.51):** the server
marks a finished player `left` when a player the phones placed ahead of
him has a longer time (the only sign a quit leaves), and a race counts
for unlocks only when at least 2 players finished it. Still open: a
dropped phone (#259 "One drops mid-race"), and whether the flag means
anything else.

# FinishedMatch reply rows: what the results screen does with each value (research, 2026-11-09, #521)

Develified lib, static. Read: reply reader 0xce8e3c, callback 0xf7b22c,
0xf7e540, the results-table builder around 0x1003c84, the row drawer
0xf38a64..0xf39110, the phone's own result pass 0xf7d894 and the request
writer 0xce85dc / ctor 0xce8a14. **Corrects** the 2026-11-05 reading
above (request field 2 is not a position) and the guess in "Rating
columns 8/9" (column 8 is not the change).

## The reply row
Reader 0xce8e3c: head (u32 match id `R+0`, u32 track `R+8`, u32 laps
`R+0x20`, 4 more u32, as before), u32 n, n rows of 6 u32, u32 final
flag (`R+0xc8` = value > 0). Each row's values 2-6 go into maps keyed by
value 1. The callback copies R to `omp+0x3f0`; 0xf7e540 copies the maps
into the results maps the screen reads:

| Row value | Reply map | Results map (getter) | Meaning | Screen |
|---|---|---|---|---|
| 1 key | | | member id (`[slot+0x290]`) | row key (column 7) |
| 2 | R+0x50 | `omp+0x5e0` (0xf7edf0) | **place**, 1-based | table row = place − 1; the shown place is row + 1 |
| 3 | R+0x68 | `omp+0x610` (0xf7eef4) | **status** (codes below) | DNF / blank time / column 6 flag |
| 4 | R+0x80 | `omp+0x5f8` (0xf7eff8) | **race time ms** | columns 1 and 2 (the times) |
| 5 | R+0x98 | (used in 0xf7e540 only) | **rating before** | |
| 6 | R+0xb0 | `omp+0x628` (0xf7f0fc) | **rating after** | column 8; the local player's also goes to `omp+0x1ac` (`MatchmakingELO`, 0xf7b34c) |
| 5, 6 | | `omp+0x640` (0xf7f200) = **value 6 − value 5** | rating change | column 9 |

So the 4th value is the time: v5.20-v5.65 send the request's 2nd field
there (1, 2, 3 per player), which is the **.001 / .002 / .003** of #521.

## Status codes (value 3)
The builder, per row (0x1003cc4..0x1003f04):
- **0**: the time is replaced by -999991 (0xFFF0BDC9), drawn as an
  empty cell: no time, no DNF.
- **1**: a normal row (time shown).
- **2** or **3**: column 5 = 1, and the drawer (0xf38bbc) then shows
  **no place** (-1), **`GAMETEXT_DNF`** (-999992) as the time and an
  empty second time: the DNF row. The time sent is not shown.
- **4**: column 6 = 1 (not traced further).
- A time of **0xFFFFFFFE** (-2) also sets column 5 (DNF), any status.
- Any other value (e.g. a time in ms, as sent until now) counts as a
  normal row.

The phone builds the same codes for itself in 0xf7d894 (map
`omp+0x5c8`), from the per-player flags of the room roster
(0xbad2f0, msg flag bit 23): `[slot+0x7e]` **disconnected** ("Peer
Disconnected", 0xbb6fb8) → 3; `[slot+0x7f]` (set at 0xbae154, next to
"Player Has Left") → 4; `[slot+0x7d]` **left** ("Player Has Left",
0xbaded4) → 2; `[slot+0x7c]` **finished** → 1; none → no entry (0).
Its time map `omp+0x5b0` gets `[slot+0xb4]` (default -1).

## Time 0xFFFFFFFF
In the drawer (0xf38fe8, 0xf39030) a time of -1 is drawn as the empty
cell (-999991), not as DNF. A status 0 row shows an empty time anyway.
To show **DNF**, send status 2 (left) or 3 (disconnected); the time is
then ignored. Special values of the time cell formatter (0xdfc730):
-999993 `GAMETEXT_DISQUALIFIED_SHORT`, -999992 `GAMETEXT_DNF`, -999991
empty. A row whose status is 2/3 also loses its place number.

## Where the places come from
The builder uses the reply's place, status and time only when the
phone's race-entry map `omp+0x598` (count 0xf7f304 = `omp+0x5a8`) has at
least 2 players and the screen flag `+0x35a` is set; otherwise it uses
the phone's own maps (place `omp+0x658`, status `omp+0x5c8`, time
`omp+0x5b0`). Columns 8 and 9 always come from the reply. A row is drawn
only for a player the phone itself placed (0xf7d718 ≥ 1). With the reply
in use, **the shown place is our value 2** (it is the table row), so:
- places must be 1..n, **each once** (two rows with one place overwrite
  each other);
- **never 0**: place 0 gives row −1, and the setter 0xf44878 then writes
  before the table (out of bounds). 0xf7e540 also needs the first row
  (lowest key) non-zero.

## The request's fields, re-read
Request rows (writer 0xce85dc): key, **status** (`omp+0x5c8`, ctor arg
x6 → request `+0x78`, written first), **time** (`omp+0x5b0`, x5 →
`+0x60`), `[slot+0x7e]` (disconnected; 0 when `[slot+0x8b]` is clear and
0x12e7644 is true). So the field read on 2026-11-05 as "position" is the
**status**: 1 finished, 2 left, 0 nothing yet (all 9 logged rows fit).
In the 11-04 race 1004 reported itself as **2 (left)** at 371.8 s, not
"2nd": it left after member 910001 finished (or the game ended its race).

## Final flag and head
- Final flag ≠ 0 (0xf7b3a4): the local player's entry in `omp+0x598`
  becomes -1 (out of the race list) and `[[0x1f6d5d8]+0x10d88]+0x6f` = 1,
  which the builder reads as a DNF for a row with column 0 = 0
  (0x1003ef4). **Send 0.**
- Head: 0xf7e540 needs `omp+0x3f0` (match id), the track check
  (0x991c8c on `omp+0x3f8`) and `omp+0x410` (laps) non-zero, and at
  least one row. The tail call 0xf7b6a4 after the callback reads the
  head and value 2 of the local player for an analytics event (EA
  telemetry; not traced further).

## Row to send
`key, place, status, time ms, rating before, rating after`, final flag 0:
- place: 1..n, unique; finishers (status 1) by time, then the others.
- status: the player's own report when there is one (1 / 2 / 3), else
  the best other report; 0 only for "nothing known" (empty time).
- time: as reported; ignored for status 2/3.
- rating before / after: the change shown is after − before. Today's
  0 / 1000 would show a change of **+1000**; with no rating, send the
  same value twice (change 0).

Untested in game; status 4's meaning and the analytics tail are not
traced.

**Implemented in CC v5.67** (#521): rows as above, ratings 1000 / 1000,
place by time for status 1, the 2nd request field read as the status
(settle: 2 = `left`; v5.51's time rule only for a code not in the table).
Untested in game.

# MemberStatus 10548 and pending matches 10785 (research, 2026-11-06, #264)

Why phone A's OMP card said **RATING PENDING** after the league-3 tests
(Tom, 2026-11-06; phone B's card earlier showed CURRENT RATING 0 / REWARD
0). Develified lib, static, narrow: the MemberStatusSync class, its four
callers, the pending-match list and its 10785 sync. The CC log of that
morning: phone A sent 10545, 10785, 10548 and 10609 unanswered.

## 10548 MemberStatusSync: fire-and-forget
- Ctor 0xce9f6c (obj, bool flag, callback): type pair 10548 / 1731 (the
  double at 0x49c2b8), `+0x14` = the flag, `+0x40` = the callback.
  Vtable 0x1e5aff8 (GOT 0x1f70948 + 0x10): writer 0xce9eb8 (+0x10),
  reader 0xcea000 (+0x18).
- **Request** (writer): u32 = the multiplayer object's `+0x120`
  (`[[[0x1f6d5d8]]+0x54c0]+0x188`, the same object as FinishedMatch's
  `mp`), u32 = the flag; then the common header (0xcf1018).
- **Reply** (reader): **reads nothing**. It only checks whether the reply
  has unread bytes and calls the callback with true (bytes left) or
  false.
- **Callers:** 0xf76c88 (flag 0, inside 0xf76bf8 when its first argument
  is set), 0xf77f34 (flag 1, right after a match id is added to the
  pending list, below), 0xf7ab2c (flag 0) and 0x14ca204 (flag 0, after
  setting `mp+0x120` = 1). **All four pass the same callback** (functor
  vtable GOT 0x1f6dd88 → 0x1e200f8), whose call operator (+0x30,
  0xa053dc) is `ret`.
- So **no answer to 10548 changes anything on the phone**. It is a status
  report: leaving it unanswered is fine.

## 10785 SyncPendingMatches and the pending-match list
- The list is a `vector<u32>` at `omp+0x6a8` (begin), `+0x6b0` (end),
  `+0x6b8` (capacity).
- **Added:** 0xf77fbc (push_back), called once, from 0xf77edc, with
  `mp+0x11c`: when a match starts (the function also copies the match's
  fields and then sends MemberStatus with flag 1).
- **Removed** at 0xf7b4c8, in the FinishedMatch result handling: the
  entry equal to `mp+0x11c` is erased.
- **10785** (`SyncPendingMatches` 0xf755e4, type 10785 / 5070) is sent
  only while the list is not empty. **Request:** u32 n, then the n ids.
  **Reply** (0xf840b8): u32 n, then n ids; each is erased from the list.
  An empty or missing reply leaves the list as it is. Our CC has never
  answered 10785.
- `mp+0x11c` is the value FinishedMatch sends as its field 2 (#262).
  StartMatch's reply field 4 is the likely source; our server sends 0
  there, so the ids are probably 0 (not checked).

## Reading
A phone that started a match but never processed its FinishedMatch
result keeps that id in the list for good: for example after a quit
(phone A quit match 586176931), or races from before CC v5.19 answered
FinishedMatch. It then sends 10785 at every chance, and nothing ever
removes the id. **That the card shows RATING PENDING while the list is
not empty is likely but not traced**: the card's own code was not found.
`GAMETEXT_OMP_LOADING_RATING` (the only OMP rating text key besides
`GAMETEXT_OMP_RATING_INCREASE`) is used at 0xf12a64, formatted with a
number.

## Result (CC v5.52, 2026-11-06, Tom's phone A, member A)
Phone A's first 10785 after the deploy listed **16 ids**: 1792624528 …
1792965485, i.e. **Unix times from 2026-10-21 23:15 to 2026-10-25 21:58
UTC**, the first OMP tests, before CC answered FinishedMatch (v5.19,
2026-10-29). So `mp+0x11c` holds a time (likely the match start), not
our match id, and the stuck entries were those early races, **not** the
2026-11-06 quit (its result was processed). v5.52 dropped all 16; after a
game restart the card showed **CURRENT RATING 0 / REWARD 0** instead of
RATING PENDING: **the non-empty pending list is what showed RATING
PENDING** (confirmed). Phone B had no such entries (it never sent 10785).

Same card, place-rewards test (schedule `place_rewards` 101…110, league
3's field 17 = 2000): REWARD still shows **0**, so the card's reward
comes neither from fields 7-16 nor from field 17. Not traced; candidates:
the protected ints 37-40, or a value worked out from the rating.

## Consequence (done in CC v5.52)
The server owns OMP results (#359, #360), so the phone's pending list
serves no purpose with our servers. **CC answers 10785 with every id the
request lists** (all dropped), and logs them. If the card then shows
REWARD again on phone A, the link is confirmed, and the place-rewards
test can run. Untested assumptions: that phone A's request carries the
id(s) (its payload was not logged), and that the card reads the list.

# OMP rewards: where they come from (research, 2026-11-06, #264)

Why the OMP card's REWARD stayed 0 with `place_rewards` 101…110 and
field 17 = 2000 in the schedule (Tom's phone A, CC v5.52). Develified lib,
static, narrow: the `onlinemp.dat` settings loader and the reward
functions.

## The settings block of `onlinemp.dat`
After the 395 groups (offset 17,349 in EA's file): u32 25 settings, each
a string key + u32 value, then a table (u32 8, then 8 rows of u32 + 7
floats). Rewards and unlocks:

| key | value | stored at (OMP object) |
|---|---|---|
| `league_c_race_unlock_count` | 10 | `+0x2a0` |
| `league_b_race_unlock_count` | 10 | `+0x2a4` |
| `event_reward_RD_A` / `_B` / `_C` | 2000 / 1500 / 1000 | `+0x2a8` / `+0x2ac` / `+0x2b0` |
| `event_rewards_FAME_A` / `_B` / `_C` | 300 / 225 / 150 | `+0x2b4` / `+0x2b8` / `+0x2bc` |

Loader: 0xf73070 on (key compare, then a store per key). Other keys:
`matchmaking_min_players` 2, `results_sync_repeat_time` 5000,
`results_sync_repeat_time_max` 10000, `enable_pre_race_quit_penalty` 1,
penalty and ghost switches. The float table goes to `+0x2c0` (8 × 8
floats, read as [position][players - 1]).

## The reward functions
- **R$: 0xf7f71c** (OMP object, position):
  - **league** = `mp+0x120` (the value MemberStatus 10548 sends): 1 → RD_A, 2 → RD_B, anything else → RD_C;
  - × laps (`mp+0xf0`) × a per-track value (the track record, via 0x1422da4) when both are known;
  - × the table value for (position, players in the room `omp+0x5a8`) when position ≤ 7 and 2-8 players.
- **FAME: 0xf7f840:** the same with FAME_A/B/C.
- **Only caller:** 0xf2b600 / 0xf2b61c, in the race-end payout for event type 0x18 (OMP). It multiplies once more (a float from the caller) and rounds to tens.

## Consequences
- **The OMP payout does not use the schedule's reward fields** (10536 fields 7-17). It uses `onlinemp.dat`'s settings and the player's league as the phone sees it (`mp+0x120`). That league is **not** our server league (#264): our 10536 can't change it.
- **To change OMP rewards per league**, change the settings in `onlinemp.dat`. That's possible with `rr3_onlinemp.py` (#383) if it learns to edit settings.
- `mp+0x120` is set to 1 at 0x14ca1d8 (just before a MemberStatus). Where else it's set was not traced, so which RD (A or C) a phone pays is open.
  *Traced 2026-11-18 (#927): StartMatch and FinishedMatch replies copy their field 4 into `mp+0x120`; CC sends 0, so every phone pays RD_C / FAME_C. The lib's 1 = A, 2 = B, else C. See [omp-card-leagues.md](omp-card-leagues.md), "Which league value pays A, B and C".*
- **The card's REWARD number** comes from somewhere else, not found yet. The R$ / FAME functions have only the race-end caller.
  *Found 2026-11-17 (#263 B): tournament Gold from the rating, 10536 fields 37-40 (0xf73f14); see "The OMP card's CURRENT RATING".*

## Test (proposed)
Race two phones in OMP. Note each phone's **R$ and fame (XP)** before and after, and its position. With 2 players and the table, the expected R$ for 1st place = RD × laps × track value × 0.0 (?). The table's first row for 2 players reads 0.0 at index 0, so whether it pays anything at all is the test.

# Rating columns 8/9: who reads them (research, 2026-11-02, issue #261)

Develified lib, static only, narrow (string and offset xrefs). Short
answer: **column 9 is a per-player rating, shown on the results screen;
the local player's goes to `omp+0x1ac`; it is never sent back to our
servers** (only into EA analytics events, which go nowhere for us).
Nothing saves or resets it.

## Where column 9 lives
FinishedMatch rows fill five maps in the reply record R (+0x50 position,
+0x68 status, +0x80 time, **+0x98 column 8**, **+0xb0 column 9**), keyed
by the row's u32 key. R is copied to `omp+0x3f0`, so the column 9 map is
at `omp+0x4a0` (tree root `+0x4a8`) and column 8 at `omp+0x488`.

- **0xf7c134** (omp, id): column 9 of player `id` from that map, **-1**
  when the match copy is empty or the id has no row.
- **FinishedMatch callback 0xf7b22c**: looks up the **local member id**
  (app object vfunc 0x80 -> 0x20, the msg 29 source) in R's column 9
  map and, if found, writes it to **`omp+0x1ac`** (0xf7b34c); no row for
  that id = `omp+0x1ac` unchanged. So the row key must be the member id;
  our server keys rows by the slot's unique id (`+0x290`), which
  `rr3_mp_server.py` sets to the member id: same value when the phone has
  one; a no-member phone (`0x8000000x`) never updates it.

## Readers
| Site | What | Use |
|---|---|---|
| 0x1001c34-0x1001c50 | results screen: local slot's `+0x290` -> 0xf7b53c (arg 0) and 0xf7c134 -> screen `+0x35c` | **shown** after the race (0xf7b53c presumably column 8; not traced) |
| 0xf12580 | per-player row builder: 0xf7c134 and 0xf7d490 per player | a player list (results / lobby) shows each player's rating (inferred) |
| 0xf782c8 | analytics event "Multiplayer" / "Matchmaking Time": `MatchmakingELO` = `omp+0x1ac`, plus min / max / average of the other players' 0xf7c134 | EA telemetry only |
| 0xf7682c | analytics event "Multiplayer" / "Matchmaking": keys Type ("Dedicated Servers"), League (`mp+0x120`), **Rating** = `omp+0x1ac`, Server | EA telemetry only |
| 0xf81784 | debug dump: "Player Rating" = `omp+0x1ac`, then "Current Match" (`omp+0x3f0`) | debug text |

Not found: any request writer (StartMatch 0xce70f8, FinishedMatch
0xce85dc, 10536, 10477) reading `omp+0x1ac`, and any other store to it
(so no save, no reset on entering OMP; the value lives until the app
closes). Search: every `[..., #0x1ac]` access near the OMP code; other
hits use other objects (0xf30088 GOT 0x1f6e608, 0xf64c34 `+0x288`).
*Corrected 2026-11-17 (#263 B): the OMP object's constructor zeroes
`omp+0x1ac` (0xf72430), and the card and other readers reach it through
`add #0x1ac` (getter 0xf7c078); see "The OMP card's CURRENT RATING".*

## Consequences
- The server is the only owner of the rating: nothing comes back, so the
  design (#258 A) stands. The phone shows what the reply's rows say.
- The row key must equal the player's member id (as v5.20 does).
- Column 8 is read by the results screen through 0xf7b53c (inferred
  rating change; display not traced). *Corrected 2026-11-09 (#521): the
  screen shows value 6 as the rating and value 6 − value 5 as the
  change; see "FinishedMatch reply rows".* The in-game test (#259) settles it.

# Event start and per-phone phase (research, 2026-11-02, issues #257, #258 C2)

Develified lib, static (0xf74168 re-read) plus the sections "Which race
is current", "Debug menu Time" and "Why the cached time never refreshes"
above. Short answer: **there is no per-phone event start.** The current
race depends only on the time 0x14163f4 returns, so phones disagree only
when their *time* differs. b48 already removes the known causes; **no
fixed event start is needed** (#258 C2's goal holds, the mechanism
changes).

## The rule, confirmed
0xf74168: `period` = S+0xd0 (or 300); `offset` = server variable
**`OMP_ScheduleOffset`** (string 0x4396c7, read through 0x9a2530 into a
local that starts at 0, skipped when the mode vfunc returns 0 or 5);
`t` = **0x14163f4(1)**; race = `((flag & 1) + league + (offset + t) /
period) % 3`. Nothing from the 10536 reply time or an event start enters
it. So slots begin at multiples of `period` since 1970 (+ offset): the
same for every phone with the same time, and the same as
`rr3_cc_server.py` v5.15+ (`omp_current_race`).

## Why phones were out of phase (2026-10-22) and why b48 shouldn't be
- Then: 0x14163f4 returned the **saved, frozen** `m_nTimeServerCached`
  (no `/time` answer), different per phone.
- b48 (`tables/builds.csv`): **`debug-menu settings@v4`** turns
  Override Server Time on by default, so 0x14163f4 returns the **phone's
  clock** (`time(NULL)` + the debug offset, 0 by default); and **`cc-local
  sync@v2`** + `rr3_cc_server.py` v5.14+ answer `GET /time`, for phones
  that set the override back to NO. Phones on network time agree to about
  a second.
- Left: a phone whose clock is set by hand, or a non-zero debug offset,
  shows another card. The race loaded is still the server's StartMatch
  pick, so this is cosmetic.

## Card refresh
With the override on (Tom, 2026-10-22) the cards counted down and changed
race without a new 10536: the card recomputes from 0x14163f4 on its own
(observed, not traced).

## Consequences
- #258 C2: keep "same phase for everyone"; done by b48's time sources,
  not by sending an event start (10536 has no field for one in this rule).
- C3 (900 s): only field 19 and the server's `period` change; the slot
  edges stay aligned on both sides.
- `OMP_ScheduleOffset` could shift every phone's phase at once (a server
  variable); who sends server variables was not traced. Not needed.

# Who joins a room: member id before the join? (research, 2026-11-02, issues #227 A, #258)

Code and notes only (no new lib work). Short answer: **yes, in normal
order the game server knows the member id before the room join**, so
leagues can be split at join time on the game server. One loss case
needs a small rule.

## Order on the game-server connection
- On connect (0xbb3be4 -> 0xbb3c64) the phone sends **19** (name) and
  **29** (member id, writer 0xbb1b80) itself, *then* calls the listeners;
  the OMP listener (0xff38f0) sends 4, 58 and only then **36
  `JOIN_PUBLIC_ROOM`** (section "Who handles what").
- Seen so in both logged tests (v0.3 and v0.5: 19, 29, 4, 58, 36 within
  ~15 ms). After a `ROOM_FOUND` reconnect the same burst is sent again.
- All are reliable, in one sequence. But `rr3_mp_server.py` handles each
  Data packet as it arrives (no reorder buffer): if the 29 datagram is
  lost, its resend can arrive **after** 36. Then `c.member` is still
  `None` at the join (rare, inferred).

## The master port
Hello (25) carries version, build and the build string only: **no member
id**. Splitting must happen on the game port (where rooms already are).

## What the server has for a league lookup
- `c.member` (msg 29, unverified; #242) per connection; rooms are keyed
  `(kind, event)` at msg 36 (`game_message`).
- `rr3_mp_server.py` already reads `rr3_cc_server.py`'s `--members` file
  (class `Names`, reloads on change). A league stored by the CC server in
  `data/` could be read the same way: **no new server link needed**.
- v0.11 rule: a member id already in the room, or in the no-member range,
  is treated as no member.

## Proposed for #227 A (design, not decided)
1. Room key `(kind, event, league)`; league = the player's stored league
   for `c.member`.
2. **No member id yet at 36:** hold the join until 29 arrives (short
   wait, e.g. 2 s), then place it; still none: league 1.
3. No member / unknown member / duplicate id (v0.11): league 1.

# Rematch from the results screen vs from the menu: different room events (research, 2026-11-03, issue #280)

Develified lib, static, plus the b50 two-phone log (Tom, 2026-11-03
03:16–03:18, MP v0.18, CC v5.29).

## What the log shows
After a race, phone B used Race Now on the results screen and kept asking
`REQUEST_ROOM_PLAYER_COUNT kind 3, event 5000`. Phone A went to the main
menu, re-synced (10536 at 03:17:22, "race 1 track 26") and asked for
`kind 3, event 5001`. MP keys rooms `(kind, event)`, so each phone stayed
alone ("Players currently matchmaking: 1"), and `--fill-time` can't help.
Both using Race Now (both on the same event) matched (#259).

## Where the event in 36 / 59 comes from
- The OMP listener (0xff39a4..0xff39c4) passes **0xf7c078(omp)** as the
  event of the join (0xbb1ddc).
- 0xf7c078 returns **`omp+0x1ac`**. After a match (`omp+0x3f0` set, the
  StartMatch result R) it first looks the member id up in a map at
  `omp+0x4a8` (filled from R); with our replies (n = 0 players in field 9)
  that map is empty, so it is `omp+0x1ac` in practice.
- `omp+0x1ac` is written at **0xf7b34c** from a map entry (`+0x20` of the
  node for key w23, tree at `+0xb0/+0xb8`) in OMP state code. What the key
  is and when that runs was not traced. So the exact meaning of 5000/5001
  is open (it matches "a base + the current race slot": race 1 → 5001 in
  the log, and the old test's 1001; inferred).
- The phone on the results screen doesn't refresh it before re-queuing;
  the menu path does. So a rotation turnover between race end and rematch
  splits the phones.

## Where the race track comes from
Not from the room event: **the StartMatch reply (10626) sets track and
laps** (field 2 and 3, `WiFiGame` lobby track, section "Q9"), and
`rr3_cc_server.py start_match_reply` picks them from **server time**
(`omp_current_race`) at the moment of the request. Phones of one room send
StartMatch within ms of each other, so they get the same track whatever
event id they joined with (except across a slot boundary in those ms, as
today).

## Consequence for #280
Putting both phones in one room is safe for the track. The design question
is only which events MP may treat as one room (the formula of the event id
is not known, so "the same thousand" or "within ±1" are guesses).

# OMP card hidden below the unlock level (research, 2026-10-29)

Report (Tom): some players get no OMP card, others join at level 1.
Develified lib, static analysis. `OnlineMultiplayerCard` (0xa99bd4,
OnlineMultiplayerCard.cpp) shows the locked landing page (0xa9a924,
"Reach Player Level [nLevel] to unlock Online Multiplayer") when the
player level (0xd20d54) is below `[[GOT 0x1f6d960]]+0x574` (0xa99ca8 /
0xa99cac). That level comes from the game's economy data (0xd0bf10;
`GAMETEXT_OMP_LOCKED_ERROR` says 6) and can only be overridden by Firebase
Remote Config (`override_client_unlock_levels`, `omp_unlock_level_override`,
0x10b11f0), which we don't serve. Why some level-1 players get in was not
traced (their player level may differ from what they call their level).
Fix: `rr3_omp.py` part `nolevel` (0xa99cac `b.ge` → `b`); details in
`docs/details/multiplayer-details.md` section 9. Untested in game.

The same game texts confirm the league unlock reading of "League unlock:
no reader found": `GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE` "FINISH
[nCount] MORE RACES IN [sLeague] LEAGUE".

# Multiclass races: what exists (research, 2026-11-05, issue #327)

Question (Tom): how plausible are multiclass OMP races? Develified lib
data plus the earlier sections of this note. No new disassembly, nothing
tested in game.

## Findings

- **Each slot has its own car.** The roster (msg 6, lobby settings) has
  a `u32 car id` per slot (F bit 5, car lookup 0x992518 -> `+0x90`), and
  `rr3_mp_server.py` relays each phone's own pick. No check that slots
  share a class was found (none searched for; inferred).
- **One car list per event.** Only league 1's list (0xf746ec) is used
  (section "Car list per league"), so the cars a player can pick are one
  `onlinemp.dat` group.
- **EA's groups already mix classes.** From
  `rr3_cc_server.py --omp-groups game/data/decrypted/onlinemp.dat`:

  | Group | Cars | Mix |
  |---|---|---|
  | `OMP_V900_TOURNAMENT_004` | 161 Aston Martin V12 Vantage GT3, 334 Vantage GT4, 263 Vantage AMR Pro | GT3 + GT4 + road |
  | `OMP_V900_TOURNAMENT_001` | 350 Ferrari 488 GTE EVO, 351 Ford GT Le Mans (2019), 330 Lancia LC2 Coupe | GTE + Group C |
  | `OMP_V740_TOURNAMENT_005` | 195 McLaren P1 GTR, 323 Acura ARX-05, 330 Lancia LC2 Coupe | track hyper + DPi + Group C |
  | `OMP_V740_TOURNAMENT_001` | 265 Aston Martin Vantage GTE, 299 BMW M8 GTE, 252 Jaguar CX75 R3 | GTE + hyper |
  | `OMP_V840_TOURNAMENT_002` | 240 Huracan LP610-4 R3, 302 BMW M4 DTM, 303 Mercedes AMG C63 DTM | DTM + R3 |
  | `OMP_V850_TOURNAMENT_003` | 223 Jaguar F-Type SVR, 161 Aston Martin V12 Vantage GT3, 367 BMW M5 | GT3 + road |

  So EA's own OMP very likely raced mixed grids, with each player picking
  any car of the group (inferred). Groups hold 3-5 cars, so a wide "any
  GT3 or any GT4" event would need a changed `onlinemp.dat` on every
  phone (a key the phone doesn't have = "version error").
- **Results are ours.** The FinishedMatch (10532) result rows (position,
  rating) come from `rr3_cc_server.py`, and the phone never sends the
  rating back (section "Rating columns 8/9"). Per-class positions,
  ratings and rewards are server work, if the results screen accepts
  them.
- **Rooms are ours.** The game server has the member id before the
  join (section "Who joins a room"), so classes can share a room or be
  split.
- **Live position is not.** The race display's position almost
  certainly counts the whole grid; per-class would be a lib change. Not
  researched.

## Open questions (issue #327)

1. Does the results screen order rows by the position we send or by
   finish time? Do two P1s (one per class) break it?
2. Class source: a server-side table of car id -> class, or a class read
   from the game's car data?
3. One OMP rating for everyone, or one per class?
4. Balance on 3-lap races when a faster class laps a slower one.
5. Per-class live position: research worth doing, or results-only?

## Untested assumptions

- Phones load and show any car id another slot sends (lobby, race,
  replay), including cars outside their own group's lent-car logic.
- EA ran mixed groups as mixed grids, not split rooms.

## First test (proposed, no build)

Schedule `cars: OMP_V900_TOURNAMENT_004` (or `_001`), two phones, one
GT3 and one GT4. Check that each phone shows the other's car in the
lobby, race and replay, and that the results screen comes up.

# OMP invites: private rooms and the invite link (#427, 2026-11-06)

Static reading of the develified lib (md5 `0e8cc145…`), after Tom's b52
test: "Creating invite match…" never ends and the friend gets nothing.
`mp.log` shows the phone's request (below); MP v0.23 answers nothing.

## The flow, as the lib does it

1. **Inviter → game server: 48 `REQUEST_INVITE_ROOM`** (writer 0xbb219c,
   reliable on the game-server connection `+0x3c0`): `u8 48, u8 kind
   (0x4bf058[kind], 3 for OMP), u32 a, u32 b`. Seen: `30 03 00000000
   03000000` with two invitees and `… 02000000` with one, so **b = room
   size, host included**; a = 0 (meaning not traced; maybe "no room yet").
2. **Game server → inviter: 49 `INVITE_ROOM`** (dispatcher 0xbb2d98, case
   0xbb2f54): `i32 room id, u8 ok, u32 pass key`. The room's address is
   **the connection it came from** (the game server). With ok = 0 nothing
   happens. With ok ≠ 0 every listener's vfunc 0x10 gets the record
   {room id at +0xa0, pass key at +0xa4, address}.
3. **OMP listener 0xff2c74** (`NetEventListener_PresetCup` vfunc 0x10):
   logs analytics `Multiplayer` / `Invite` with `Description
   PRIVATE_ROOM_CREATED`, `Room Id`, `Pass Key`, `Game Server`, then
   **sends 39 `JOIN_RESTRICTED_ROOM`** (0xbb205c: `u8 39, u32 room id, u32
   pass key`) and hands the record to the invite sender 0xf78628.
4. **Invite sender 0xf78628** builds the link
   `<prefix>MultiplayerInvite/<server>:<port>:<room id>:<pass key>:<i>:<i>`
   (format at 0x46baa0; prefix from `[GOT 0x1f6e7f8]`, set at run time;
   the parser looks for `rr3://MULTIPLAYERINVITE/`, 0x3b1d7c / 0x404ba3),
   a text with `[szPlayerName]`, and analytics `NumPlayers`. Then, **for
   each invited member id** (vector `+0x688`), it queues a Cloudcell
   request (0xcd5e6c, unless offline/flags) of class
   **`CC_Helpers::SyncUserPNE`** (vtable 0x1e5b538, ctor 0xcf14b8).
5. **`SyncUserPNE` = subsync 10455** (second id 4240; the pair at
   0x49c468). Serializer 0xcf1a28: `u32 invitee member id, u32 91184
   (0x16430; meaning not traced), u32 len + the link`, then the text's
   replacements (a vector of string pairs, `[szPlayerName]` → name) and a
   u32 list. EA's server turned this into a **push notification** to the
   invitee ("Friends must have notifications enabled to receive an
   invite").
6. **Invitee:** the push opened the link; the game parses
   `MULTIPLAYERINVITE` (0xf78d80…, handler 0xf790ac), shows the "OMP
   Invite" popup (Accept / Decline Invite, 0xf8199c) and joins with 39
   (room id, pass key) on the game server in the link (not traced step by
   step).
7. **41 `INVITE_TO_GAME`** (case 0xbb2ecc): `u32, address, u32 room id
   (+0xa0), u32 (+0xa8)` (pass key left -1), to the same listeners. So the
   game server can also tell a phone that is **already connected** to join
   a room (inferred; who sent it with EA is not traced).

## What our servers would need (for the design in #427)

- **MP:** answer 48 with 49 (`room id`, `ok` 1, `pass key`) and keep a
  private room of size b; accept 39 with the right room id and pass key
  (else 40 `JOIN_ERROR` `INCORRECT_PASSKEY` / `ROOM_DOES_NOT_EXIST`), then
  run the lobby as for public rooms.
- **CC:** take 10455 (store: inviter, invitee, link, time) and get it to
  the invitee **without push**. Options, none checked: (a) 41 from the MP
  server to the invitee while it is connected (only in the OMP screens);
  (b) open the `rr3://MULTIPLAYERINVITE/…` link from outside the game, if
  the APK's manifest registers the `rr3` scheme (not checked); (c) an
  in-game mail (10459) telling the invitee to open OMP, combined with (a).

## How a link gets into the game (dex + test, 2026-11-06)

**Test (Tom, phone A, b52, adb):** `cmd package resolve-activity -a VIEW -d
rr3://MULTIPLAYERINVITE/test` → `com.ea.games.r3_row/com.firemint.realracing.UnpackAssetsActivity`:
the APK registers the `rr3` scheme. `am start -a VIEW -d "rr3://…"` cold and
warm: the game starts or reloads and logs `NIMBLE::setBackgroundLaunchURL`;
nothing shows on screen.

**Java (`classes2.dex`):**
- `MainActivity.onNewIntent` → `HandleLaunchURL(intent)` then native
  `HandleIntent(intent)`.
- `MainActivity.HandleLaunchURL`: link = extra **`deepLinkUrl`**, else extra
  **`launchURL`**, else **the intent's data** (`getDataString`, our `rr3://`
  link); text = extra **`alert`**. If the link is not empty:
  `HandleDeepLink(alert, link)` → (on the GL thread) native
  `setBackgroundLaunchURL(alert or "", link, Platform.IsInForeground())`.
- `DelayedNotificationService.onHandleWork` (local and forwarded push
  notifications): extras `id`, `message`, `deepLinkUrl`. With the game in
  front (window focus) it calls `HandleDeepLink(message, deepLinkUrl)` at
  once; else it posts a notification (`MultiplayerInvite` / `RaceTeamsAdmin`
  links get a ticker) whose tap opens `UnpackAssetsActivity` with
  `deepLinkUrl`. EA's push (`com.ea.eadp.pushnotification` …
  `RRPushTNGBroadcastForwarder.showMessage`) also uses `deepLinkUrl`.

**Native `setBackgroundLaunchURL`** (0x12b36cc): logs
`NIMBLE::setBackgroundLaunchURL::Message = %s` and `…::URL = %s`, builds a
map (`alert` → text, …) and passes it with the in-front flag to 0xcd8950,
the in-game notification handler (as for a push that arrives while
playing). Not traced from there to the "OMP Invite" popup.

**So a link from outside reaches the lib by the same road EA's push took**
(intent data, `deepLinkUrl` or `launchURL`). Whether the lib then shows the
invite needs a test with a real-shaped link and an `alert` text.

## The working link and Confirm (tests + static, 2026-11-07)

**The link** (sent by the inviter as `%sMultiplayerInvite/%s:%u:%i:%i:%i:%i`,
read by 0xf790ac with `%[^:]:%u:%i:%i:%i:%i`):

| Field | Meaning | Check on the invitee |
|---|---|---|
| host | game server, **numeric IP** (`203.0.113.9`) | Confirm returns if the address is invalid (0x14654e4) |
| port | game port (62001) | |
| room id | from 49 | Confirm returns if 0 |
| pass key | from 49 | sent back in 39 |
| event id | OMP event (6001), PresetCup `+0x10` | **last digit 1; hundreds = server env (0 on our hosts, 0xf7a4a8); thousands = `[manager+0x70] % 10`**, else dropped before the popup |
| int 6 | PresetCup `+0x20` (init 0xff4544 arg 2; meaning not traced) | Confirm returns if 0 |

**Confirm** (popup 0x150e920, title `GAMETEXT_ONLINE_MULTIPLAYER_CAPS`, button
`GAMETEXT_ACCEPT`; functor → manager member **0xf79e38**): if
`[game+0x1c0]` = 1 (in a race) it keeps the invite and leaves the race;
else it checks address, room id and int 6, checks for a car for
`event id % 100` (0xf7a1d8), then connects **straight to the game server
in the link** (no master server).

**Tests** (Tom2's phone, b52; `am start -n …/UnpackAssetsActivity --es
deepLinkUrl … --es alert …`):
- `…:6001:0` with a host name: popup shows; Confirm does nothing (int 6 = 0).
- `203.0.113.9:62001:1:1:6001:1`: popup, Confirm → `Connecting to Game
  Server: 203.0.113.9:62001`, `GameServer Connected`, `CAR CHANGED: ID: -1`,
  `In Lobby`, then **"Online matchmaking failed, check your connection"**.
  `mp.log`: Init → InitAck → ClockSync → Abort (reason 1) 0.34 s later; the
  phone logs `GameServer Connected` again, and its next datagram is
  **ignored** by MP v0.23 ("no connection"). No 39 reached the server.

**So the invitee side works with no lib change**; what is missing is ours:
MP private rooms (48 → 49, 39 → join, 40 errors), accepting the phone's
quick close-and-reconnect, and CC delivering the link (10455 → site link or
`deepLinkUrl`).

## Mail research R1 (#427 D, started 2026-11-07, static)

**The mailbox can't carry an invite.** `FrontEnd2::MailScreen`
(`MailScreen.xml`, rows `MailScreen_ItemRow.xml`, around 0xe01700–0xe03eac)
knows only the "someone beat your time" kinds
(`GAMETEXT_SOMEONE_BEAT_YOU_MAILBOX_HEADER/_BODY`, `…_GHOST_…`, `…_WTT`,
`…_TTC`), filled from templates (`[szPlayerName]`, `[szTierName]`,
`[szStreamName]`, `[szEventType]`, `[szTrackName]`); tapping one enters its
event ("Unable to enter event (Doesn't exist or expired)"). No free text,
no link. Our 10459 feeds exactly this.

**Candidate: the news room (10748/5646, `NewsRoomManager`,
`analysis/social-login.md` §5.5).** It keeps news items (vector `+0x70`,
0xf0 bytes each, id at `+0`), popups shown once per id (`m_seenPopupIds`,
`IDX:[id]`), shows non-key strings as they are (0x10aa8c8), and has a
`Deep-Link` item action (0x118e154 → 0x118b380 with the current item).

**Deep links in the lib:** 0xcd8768 only parses `rr3://<command>/<params>`
into two strings; each caller dispatches itself. The debug entry "Main
Menu | Enter Deep Link (rr3:// will be added)" (0xa75780 / 0xa7c848) passes
its result to the main-menu dispatcher **0x14c7a7c** (`MainMenuManager`:
`EnterGroup`, `EnterSuperGroup`, car screens, `GAMETEXT_LAUNCH_URL_LEAVE_EVENT_*`).
`MULTIPLAYERINVITE` is only checked in the invite manager (0xf78c4c, from
the Android launch path 0xcd8950). **Not known yet:** whether a news item's
`Deep-Link` goes to 0x14c7a7c (no invite) or to the launch path (invite).

### News items can open the invite popup (static, 2026-11-07)

**Deep links in the main menu.** The main-menu dispatcher 0x14c7a7c maps the
command name through a table of 32 names (`.rela.dyn` pointers at
0x1e25fa8, lookup 0xa3b74c): `GARAGE, UPGRADES, SERVICING, CARS, CARMAKE,
CARMODEL, CARMODEL_POSTRACE, EVENT, STREAM, STREAM_CARD, GROUP, TIMETRIAL,
MULTIPLAYER, **MULTIPLAYERINVITE** (13), TSM, PACKS, BANK, STORE, **URL**
(18), PROMOCODE, GHOSTCHALLENGE, ACHIEVEMENTS, CUSTOMISATION, RACETEAMS,
RACETEAMSADMIN, OFFERWALL, LTS, NEWSROOM, RRTV, RRTV_VIDEO, TELEMETRY,
EARLYACCESSTRACK`. It stores the command and params at manager+0x8078 /
+0x8090 (0x14c7ed4); the main menu runs them in 0x14c21b0 (switch at
0x529038). **Case 13 (0x14c2a20) calls 0xf790ac(invite manager, NULL,
params)**, the same invite popup the Android launch path reaches. So any
caller of this dispatcher can open an invite, including news items
(`RealRacingTvWebHelper::AttemptPostVideoAction` → 0x14c7a7c at 0xa6670c)
and the debug entry "Main Menu | Enter Deep Link".

**10748 reply (reader 0x118c94c; partial, static):**

| Part | Fields |
|---|---|
| header | u32 number of categories; per category: str, u32, str (a list of 3 built-in categories ALL / FEATURED / UNWATCHED is added first) |
| items | u32 number of items; per item below |

Per item (str = u32 length + bytes), → `NewsItem` field (ctor 0x118a684):

| # | Field | → |
|---|---|---|
| 1 | u32 id | +0x0 |
| 2 | u32 (type? content / video / live stream, see analytics 0x118b380) | +0x8 |
| 3 | u32 0/1 (asserts otherwise) | +0x4 |
| 4 | u32 **start time** (items shown when start ≤ now) | +0xc |
| 5 | u32 **end time** (now < end) | +0x10 |
| 6–10 | 5 str | +0x18, +0x30, +0x48, **+0x60 (must not be empty, else the item is skipped)**, +0x78 |
| 11 | u32 | +0x90 |
| 12 | str category name (looked up in the categories) | +0x98 (pointer) |
| 13 | u32 0/1 | +0xa0 (filter flag in the item list, 0x118b930) |
| 14 | u32 0/1 | +0xa1 (if 1 the item is always available; else only when `[[game+0x10500]+0xe4]` = 2, 0x118a948) |
| 15 | str **deep link** (`rr3://<COMMAND>/<params>`), parsed into +0xc0 / +0xd8 by 0xcd8768 | +0xc0, +0xd8 |
| 16 | str | +0xa8 |

**Not traced yet:** which string is title / text / image, which type value
makes an item a deep-link item, and what shows an item as the one-time
popup (`RealRacingTvItemHighlightPopup.xml`, `m_seenPopupIds`) rather than
only in the RRTV list. A test answer from CC (one item, deep link
`rr3://MULTIPLAYERINVITE/<IP>:<port>:<room>:<key>:<event>:<n>`) would settle
these faster than more static reading.

### News test results (CC v5.55 `--news-test`, Tom2's phone, b52, 2026-11-07)

Items sent with `tools/rr3-news-test.example.json` and variants (member B):

- **A one-time popup at main-menu load:** an item with **`flag_a0` = 1**
  (field 13, item `+0xa0`) shows as `RealRacingTvItemHighlightPopup`
  ("REAL RACING TV" header) as soon as the main menu loads; `flag_a0` = 0
  did not pop up. Each id pops once (a new id pops again: seen-popup ids).
- **Text:** **string 4 is the title** (large), **string 5 the line below**;
  strings 1–3 did not show (one of them is the YouTube id for videos; the
  picture box stayed empty).
- **Type (field 2, item `+0x8`):** 0 = video (button WATCH NOW, opens
  YouTube with one of strings 1–3: "video unavailable"); 1 = live stream
  (same, plus a LIVE badge); **2 = content** (button **VIEW CONTENT**, popup
  `+0x3a8` = 2 at 0xabad68).
- **The popup's buttons never run the deep link.** The click handler
  (0xabaf1c) logs analytics, then 0x14ea7cc calls the popup's callback
  (`+0x280`) and closes it; the queue function (0xaba788, callers 0x9e238c /
  0x9e2a24) creates the popup with the functor from GOT 0x1f6dae0, whose call
  operator 0x9e3d54 is a bare `ret`. Tested: `rr3://STORE/` in the link, in
  the last string and in strings 1–3: VIEW CONTENT only closed the popup.
- The deep link is used by the RRTV hub as a "post video action"
  (`RealRacingTvWebHelper::AttemptPostVideoAction`), which needs the RRTV
  screens; Tom found no RRTV entry on the main menu (probably the server
  variable `RRTV_Enabled`, not sent by our server; not traced).

**So for invites:** the news popup works as the **in-game notice** ("Tom2
invited you", shown once when the friend's main menu loads, from CC's 10748
answer), but **not as the join button**; joining stays with the PRR site's
Invites card (`intent://` / `rr3://` link → the game's own invite popup).

### The game's browser and links (static, 2026-11-08)

Test (Tom2, b52): the PRR dashboard opened in the game's own browser (the
"Project Real Resurrection" window with the RR3 logo and the close button);
Join (`intent://…`) gave `net::ERR_UNKNOWN_URL_SCHEME`, the `rr3://` link
did nothing.

That browser is CloudCell's (`UserInterfaceManager$14`, a `WebView` with
`UserInterfaceManager$14$1` as client). Its `shouldOverrideUrlLoading(view,
String)` asks the lib (`WebBrowserLoadShouldStartCallback`, 0x1cfa028),
which finds the browser by its element id and calls the callback stored in
it; for this browser that is `LoadShouldStartCallback` (0x1cbbaa0,
`Cloudcell/CloudcellApi` assert name), which returns whether the WebView may
load the URL:

1. A hook at `this+0x60`, when set, is asked first; false = not loaded.
   (Not traced who sets it; the `rr3://` test fits a hook that swallows the
   link.)
2. `close://` (exactly) closes the browser (vtable +0x50); not loaded.
3. `externalbrowser://X`: when a CloudCell check (`vtable+0x98` object,
   `+0x18` == 1; not traced) holds, a message is shown (text ids 7652 and
   10029) and nothing opens; else `http://` + X goes to
   `LaunchExternalBrowser` (0x1cbc61c: `Uri.parse`, `Intent(ACTION_VIEW)`,
   `CC_Component.staticStartActivity`), i.e. the phone's browser. Not loaded.
4. Anything else is loaded in the WebView, which knows only http(s), so
   `intent://` and `rr3://` fail there.

So a page in the game's browser can reach the game's invite popup only
through the phone's browser: the PRR dashboard's Join is
`externalbrowser://<page>#join=<rr3 link>&from=<name>`, and the page opened
in Chrome shows the `intent://` Join (`docs/prr3-site.md`). The `http://` is
forced; Caddy redirects it to https and the `#…` part stays.

### Joining from the game's own browser (static, 2026-11-09)

Goal: the friend taps Join in the game's browser and gets the game's invite
popup, with no trip to Chrome. Two routes checked:

**1. The browser hook (`this+0x60` in `LoadShouldStartCallback`
0x1cbbaa0).** It is a `std::function<bool(const std::string&)>` (the call
goes through its `__f_` at `+0x60`, vtable `+0x30`); who sets it is still
not traced. Whatever it does, the callback has no branch that hands a link
to the game: only `close://`, `externalbrowser://` and "load in the
WebView". **No server-only route here.** The callback sits in a table of
callbacks at 0x1f7df38 (`.rela.dyn`).

**2. RRTV (`RRTV_Enabled`).** The string (0x3c472d) is read in the news
room (0x118a9b4, 0x118c724) through the server-variable getter 0x9a2530
(default 1). A news item's deep link runs only as the RRTV hub's **post-video
action** (`AttemptPostVideoAction` → 0xa6670c), i.e. after a video plays.
Even with RRTV on, joining would mean "watch a video, then the popup".
**Not a usable route;** not traced further.

**Lib route (works by construction): the debug menu's "Enter Deep Link" in
the browser callback.** The debug entry (0xa7c82c–0xa7c85c) already does
exactly what is needed:

    0xcd8768(url, &cmd, &params)      parse "rr3://<cmd>/<params>" into two std::strings
    mgr = 0x10ab9c4()                 the MainMenuManager
    0x14c7a7c(mgr, &cmd, &params, 0)  the main-menu dispatcher: command lookup
                                      0xa3b74c upper-cases (so "MultiplayerInvite" works);
                                      case 13 MULTIPLAYERINVITE -> 0xf790ac invite popup

Proposed patch (new tool, design for Tom): at 0x1cbbae8 (right after the
hook check, x19 = the URL string, x20 = the browser), branch to a cave. If
the URL starts with `rr3://`: parse and dispatch as above, free the two
strings, close the browser as `close://` does (`[x20]` vtable `+0x50`), and
return false (not loaded). Anything else: the original instructions and
back. The site's Join in the game's browser then becomes the plain
`rr3://MultiplayerInvite/…` link; Chrome and PCs keep theirs.
- Site: 0x1cbbae8 is free in `tables/lib-patch-sites.csv`. Cave: about 45
  instructions; the 0x158456c cave has 316 bytes free.
- **Open:** the browser callback runs on Android's UI thread; the debug
  entry calls the dispatcher from the game thread. The Android launch path
  (also UI thread) calls the invite manager directly, so EA did the same,
  but a crash here would show up in the first test. The invite popup
  waits while another popup is up; closing the browser first should let it
  show at once (the invite was kept until the debug menu closed, test 1).
- **Cheap check without a build:** if "Main Menu | Enter Deep Link" is in
  the debug menu of the phone's build, typing
  `MultiplayerInvite/<IP>:<port>:<room>:<key>:<event>:1` there should show the
  popup (the same dispatcher).

### Join in the game's browser still goes through Chrome (2026-11-09)

Report (Tom, 2026-11-09, b53): an invite's Join in the game's browser opens
Chrome first, then the game. Expected with b53: `browser-rr3@v1` is in it,
but **the site never sends the game's browser an `rr3://` link.**

What happens on tap (`tools/prr_site/index.html`, `loadInvites`):
1. The site detects the game's browser by the Android WebView user agent
   (`; wv)`), and there Join is `chromeJoin()`:
   `externalbrowser://<page>#join=<rr3 link>&from=<name>`.
2. `LoadShouldStartCallback` (0x1cbbaa0) hands `externalbrowser://X` to
   `LaunchExternalBrowser` as `http://X`: Chrome opens the site's one-invite
   box (`showJoinOne`). The patch's `rr3://` branch is never reached.
3. Chrome's Join is the `intent://MultiplayerInvite#Intent;scheme=rr3;
   package=com.ea.games.r3_row;S.deepLinkUrl=…;S.alert=…;end` link; Android
   starts the game with that deep link and the invite popup shows. A deep
   link through an Android intent, not an App Link.

The site change was left out of PR #495 on purpose (on b52 a plain `rr3://`
Join fails in the WebView) and waits for a build with `browser-rr3@v1`
(#492 handoff). `main` still has the old Join. The live page could not be
fetched from a cloud session (a bot check sits in front of it); devel's
deploy follows this file, so it is the same unless deployed otherwise.

**Fix (decided, Tom 2026-11-09: option (a), site only).** In the game's
browser each invite shows two links: **Join (in game)** = the plain
`rr3://MultiplayerInvite/…` link (needs `browser-rr3@v1`, b53 on) and
**Join via Chrome** = today's `externalbrowser://…#join=`. The site cannot
tell a patched lib from the user agent, so the fallback stays visible.
Chrome, other phone browsers and PCs are unchanged (`intent://`, or
`rr3://` off Android). On b52 or older, Join (in game) shows
`ERR_UNKNOWN_URL_SCHEME` in the WebView (close or go back, then use Join
via Chrome). No lib change unless the in-game test fails.

**Risk to v1 the test will show:** the b52 test saw a plain `rr3://` link
"do nothing", which fits the unset-or-unknown hook at `this+0x60`
swallowing it **before** the patch site (0x1cbbae8). If Join (in game) on
b53 also does nothing (no close, no popup, no error page), the hook is
taking it and a v2 has to hook earlier; trace the hook's setter then.
If the browser closes but no popup shows, it is the dispatcher or popup
timing (see the open points above).

### Invite from the news popup: VIEW CONTENT hands the link back to RR3 (dex, 2026-11-18, #918)

Goal (Tom, 2026-11-17): join an invite from inside the game, with no
browser. With `rrtv-link@v1` (#888) VIEW CONTENT on a type 2 news item
opens the item's string 2 through 0x1cbc61c (`Uri.parse`, `ACTION_VIEW`,
`CC_Component.staticStartActivity`, which is `Activity.startActivity`
from the game's activity; no flags added in Java). CC v6.32 puts the
invite's `rr3://MultiplayerInvite/…` link there. Static dex reading
(`classes2.dex`, develified):

- Android resolves `rr3://` to `UnpackAssetsActivity` (test 2026-11-06).
- `UnpackAssetsActivity.onCreate`: `m_startupIntent = getIntent()`,
  `CheckStorage`, `ExtractAndLaunch`. With the game running
  (`IsGameRunning` = `MainActivity.instance` set) it calls
  `TransitionToGameActivity`: `m_startupIntent.setClass(MainActivity)`,
  `startActivity` (data and extras kept), `overridePendingTransition`,
  `finish`. No unpacking screen.
- `MainActivity.onNewIntent` → `HandleLaunchURL` then `HandleIntent`.
  `HandleLaunchURL`: `deepLinkUrl`, else `launchURL`, else
  `getDataString()`; `alert` only from the extra. A plain `rr3://` intent
  has no extras, so the link is the data string and the alert is empty.
- From there it is the known road: `HandleDeepLink` → GL thread →
  `setBackgroundLaunchURL` → 0xcd8950 (needs `MultiplayerInvite`
  case-sensitive) → 0xf78bcc → 0xf78c4c → 0xf790ac (invite popup).

**Not checked:** `MainActivity`'s launch mode (the manifest isn't in the
repo). The adb tests (2026-11-06/07) and the b53 Chrome Join reached the
running game's popup, which fits `onNewIntent` rather than a second
`MainActivity`. Also untested: how the invite popup reads with an empty
alert. If the in-game test shows a restart, a chooser or no popup, the
fallback is `rrtv-link@v2`: `rr3://` strings go to 0xcd8768 → 0x10ab9c4 →
0x14c7a7c (case 13 → 0xf790ac) inside the game, as `browser-rr3@v1` does.

## Race Selector P2P mode and the room key (issue #469, 2026-11-08)

Report (Tom): the Debug Race Selector's P2P mode (`GAMETEXT_P2P`, mode
table entry 24) meets other phones through MP, but phones that picked
different tracks still meet, and each then races its own track.

- **Logs** (`mp.log`): selector joins are `36 JOIN_PUBLIC_ROOM kind 3, -1,
  event E` with E = -1000 for both of Tom's phones while they met, then
  -1000 / -1717590329 and -1000 / -1029 (didn't meet); another player sent
  8191124, -976, -1076. No StartMatch reached CC during these joins: the
  room comes from E alone.
- **The join** (one writer, `0xbb1e80`: kind from the table at `0x4bf058`,
  an i16 from `0x991c8c` of a holder, the event) takes its event from the
  listener (`+0x10`, set at `0xff4574`). The three callers of `0xff4528`
  build it as `([omp+0x4c8] % 10) × 1000 + env × 100 + part`: part = 1
  (`0xf81aec`, the 5001/6001 of OMP races), or `[mp+0x120]` with
  `mp = [[game+0x54c0]+0x188]` (`0xf76238` and `0xf76984`; the selector
  goes through these via `0xf76084`). `[omp+0x4c8]` is -1 in the selector,
  and `[mp+0x120]` is written only at `0x12e33d4` (online-mode master
  connect, from the global at `0x1f81588`, initial value 3). So the
  selector's event is -1000 plus a leftover.
- **The selector's P2P start** (`0x9f5664`): needs a current car, puts the
  picked track into a track holder (GOT `0x1f6dc20`), calls `0xf76084`.
  It reads no laps.
- **Race start** (`0xf7add4`, on CC's StartMatch answer): a set track
  holder overrides CC's track (`mp+0xd8`) and is reset; the laps always
  come from CC's answer (`mp+0xf0`), read by P2P races at `0x1005dd8`.
  The lap slider is greyed out in P2P mode (Tom).
- **The P2P phones do send StartMatch** (cc.log 15:33–15:55, with the
  room's members); CC answered its rotation (`track 26, laps 3`) and
  stored the races as online results on that track.
- **Lap slider:** greyed out by the mode properties (`0x9f636c`, modes
  above 20 get `+0x20 = 0` at `0x9f63c0`; ImGui copy `0x9f64f4`).
- **Fix (design B in #469):** `tools/rr3_selector_p2p.py` v2 turns the
  slider on for mode 24, copies the slider's laps to `mp+0x120` at P2P
  start (`0x9f5678`) and makes the selector's part `-(track × 4096 + laps
  × 16)` (`docs/selector-p2p.md`; v1: `-(track × 1024)`). MP (v0.26)
  decodes track and laps from the join and CC (v5.60) answers the room's
  StartMatch with them, unranked. Server-only fixes don't work: the track
  is in nothing the phone sends to MP or CC before the race.

## Not traced

- Field a of 48, int 6 of the link, 91184 in 10455, the u32 list after the
  replacements.
- Why the phone closes and reopens the game-server connection on Confirm,
  and what its first datagram after that is (MP logs it only as ignored).
- What the game-state flags below mean (see "From the link to the popup").

## From the link to the popup (static, 2026-11-06)

Tests (Tom, phone A, b52, at the main menu): `am start -n …/UnpackAssetsActivity
--es deepLinkUrl "rr3://MultiplayerInvite/servers.example.org:62001:1:1:0:0"
--es alert "…"`: the lib logs `setBackgroundLaunchURL::Message = …` and
`::URL = rr3://MultiplayerInvite/…`; the EA splash shows for a moment, then
the main menu; **no popup, no 39 in `mp.log`**. (A first try with
`MULTIPLAYERINVITE` in capitals could not match, see below.)

1. **0xcd8950** (in-game notification handler): takes `URL` from the map;
   if the link contains **`MultiplayerInvite`** (case-sensitive, 17 bytes)
   it calls 0xf78bcc(text, link) (text "" when `[[game+0x10500]+0x90]` is
   set); a link with `RaceTeamsAdmin` goes to 0xfbf8a8 (Race Teams);
   anything else is only stored (0x14068e8) or handled by 0xcd8768.
2. **0xf78bcc:** if the OMP manager (`[GOT 0x1f6dac0]`) does not exist yet,
   text and link are kept in three globals for later; else 0xf78c4c.
3. **0xf78c4c** (parser): `strtok(link, "://")` must give `rr3`, then
   `strtok(NULL, "/")` the command, then the rest = parameters
   (`server:port:room:passkey:i:i`). The command, upper-cased, must equal
   `MULTIPLAYERINVITE` (0x404ba3); then **0xf790ac(text, parameters)**.
4. **0xf790ac** (invite popup, analytics `Multiplayer` / `Invite`) has
   gates before anything shows; the invite is **dropped silently (returns
   0)** when `[game+0x1248]` is 0 (game = `[GOT 0x1f6d5d8]`), or when
   `[game+0x1c0]` is 1 and `[game+0x10c78]` is 0x18. Before that, unless the
   manager's byte `+0x3e1` is set, it checks 0xcfea60(…, 13), a vfunc on
   `[GOT 0x1f6dac8]`, `[GOT 0x1f6e540]`, 0x12acf1c (`[0x1f78e88]`) and
   0xbb4404 (`[0x1f81594]`). With `[game+0x1c0]` = 1 and `[game+0x1b18]` = 2
   it builds the popup text; else it looks for the current screen
   (`CarSelectScreen`, 0x45038c) and continues there. Meaning of these flags
   not traced (online state? front-end screen?).
- Whether the inviter waits for the friends in the private room or starts
  alone; what "online" on a friend means (likely the friend record's
  "last seen" from 10472).

# Remote cars never collide: network cars skip every car-to-car check (research, 2026-11-08, #471)

> **Correction (2026-11-16, [omp-contact.md](omp-contact.md) "Step 2"):**
> in OMP a *connected* remote player's car is **not** network-controlled
> (`+0x6cc` follows the slot's "disconnected" flag, `P2PMultiplayerMode`
> 0x1001cbc). What ghosts connected opponents is the anti-griefing rule
> set's collision mode (6 or 4). The reading below holds for empty and
> disconnected cars.

Develified lib, static analysis only. Symptom (Tom, 2026-11-08): in OMP on
our servers every opponent is ghosted for the whole race (cars drive
through each other). Question: is a server field missing (CC or MP), or is
it the game?

## The collision setting is read, but only for local cars

- `onlinemp.dat` settings loader (string compares at 0xf73404..0xf7341c):
  `car_collision_force_percentage` -> `omp+0x3d0` (u32, 45 in our file);
  `enable_opp_penalty_ghost` -> `omp+0x3dd`, `enable_player_penalty_ghost`
  -> `omp+0x3de` (bytes). `omp` = `[GOT 0x1f6dac0]`.
- Getter 0xf7f978 returns `omp+0x3d0 / 100.0`. Its only caller is the
  car-to-car impulse 0x15974ac (at 0x1597650): when the game mode
  (`game+0x10c78`) is **0x18** (OMP) and either car has byte `+0x690` set
  (and `[x0]+0x54d0` is 0), the impulse is scaled by it.

## Who reaches the impulse

- Race update pair loop 0xb157e0..0xb158ac: for each pair of the 43 race
  cars (`game+0x5510` pointer list), a car is **skipped when `+0x6cc` is
  set** (0xb15804, 0xb15824, 0xb15840) or `+0x6da` is 0, and the pair must
  be within 0x5db on each axis; then `bl 0x1595e98`.
- Pair check 0x1595e98: returns when `+0x694` differs, when 0xbd723c is
  true, or when **either car's `+0x6cc` is set** (0x1595ee4, 0x1595eec);
  then the overlap test and one of three responses (0x159684c, 0x1597af4,
  or 0x15974ac, chosen by 0xcfe478 == 9 and a byte at
  `[GOT 0x1f6d670]+0x87b8`).
- 0x15974ac has one caller (0x1596318). So **a network-controlled car never
  reaches any car-to-car response.**
- `+0x6cc` is `SetNetworkControlled` (0xc2d734, section "Remote cars and
  the AI Skill override"). The OMP lobby reader sets it on every remote
  slot's car (0xbadfd0, modes 0xc and 0x18); the race mode's slot setup
  (0x100fcdc, 0x100fd24, ...) sets it on every car that is not this
  phone's. The other per-car physics paths also skip `+0x6cc` cars
  (0x1587000 at 0x158702c, 0x1585a2c at 0x1585a50, 0x159bf9c).
- `+0x690` writers: 0xb272c0 / 0xb308e8 clear it on the car of a slot with
  `+0x7c` set (left, inferred). So the OMP-scaled impulse is for pairs of
  non-network cars in an OMP race: the local car against a car no longer
  driven over the network (inferred: a player who left, taken over by AI).

## Reading

On every phone, all other players' cars are network-controlled, and every
car-to-car path found skips network-controlled cars. Nothing a server
sends (CC StartMatch, MP `LOBBY_SETTINGS`, race messages) changes
`+0x6cc` for a connected player. **So the ghosting is the game's own OMP
behaviour in this lib, not a missing CC or MP field.** Collisions with
connected players would need a lib patch.

Gaps (not shown):
- About 100 other readers of `+0x6cc` were not checked one by one. A
  separate contact path for network cars (e.g. driven by a race message
  between phones) was not found but is not ruled out.
- Whether EA's OMP had car-to-car contact with connected players. The
  code above suggests not; `car_collision_force_percentage` fits contact
  with AI-driven cars in an OMP race.

## Patch idea (not designed)

Let network cars into the pair loop and pair check (0xb15804, 0xb15824,
0xb15840, 0x1595ee4, 0x1595eec). Each phone would then push only its own
car: the remote car's position is overwritten by the next relayed sample,
so contact would be one-sided and may look jumpy at our relay latency.
Both phones decide each contact on their own, so they can disagree.
Needs Tom's design decision, then patch sites (`rr3_patch_sites.py find`).

## Follow-up (research, 2026-11-10, #471)

Develified lib, static only. Closes the gaps above and adds what a patch
would need.

**EA turned contact off on purpose.** EA's notes for the OMP relaunch
(21 August 2018, "competition update" page on ea.com): "Colliding with
opponents has been disabled, opponents will be ghosted when you pass
through them". So the skips above are EA's 2018 design, not a fault of
our servers or of the develified lib. Contact with real players
(Tom's memory) would date from the 2013-2018 Game Center mode, which
used other code.

**No other contact path.** Of the 101 `ldrb [x, #0x6cc]` (3 `strb`, all
in `SetNetworkControlled` 0xc2d734 or the slot setup), only the
following are car-to-car:
- the pair check 0x1595e98 has one caller (0xb158a8, the pair loop);
  each of the three responses has one caller (0x15962e0, 0x15962f8,
  0x1596318). No other path reaches them.
- 0x159bf9c is a distance search from one car to the others (skips
  `+0x6cc` cars and cars with `+0x6da` = 0; result not traced:
  drafting or AI avoidance). No response is applied there.
- 0x159f6e0 only packs the flag into a per-frame record (bit 4 of a
  u16 at `+0x15f98`; replay or telemetry, not traced).
- The rest are outside the physics code and were not checked one by
  one.

**Per-car collision mode.** 0xc280e4 `SetCollisionMode(car, mode)`
writes `car+0x6d4` = mode, sets `+0x6d9`/`+0x6da` to 1 and clears
`+0x6db`, then: mode 1 clears `+0x6d9`; **modes 3-7 clear `+0x6da`**
(mode 1 also sets `+0x6db`). The pair loop needs `+0x6da` on both cars,
so modes 3-7 mean "no contact". Callers pass 0 (solid; race start
0xb28964, 0xb29028, 0xb29f18, 0xafd318), 3 (0xb29f94), 4, 7 (0xb0b0d0)
and 8 (0xb294f4, 0xb299e0).
- `enable_player_penalty_ghost` (`omp+0x3de`, readers 0x1002f44 and
  0x1003050): while a penalty timer runs, the local car gets mode 4; at
  the end, mode 0.
- `enable_opp_penalty_ghost` (`omp+0x3dd`, reader 0xb2bfe4): in the OMP
  slot code, a car gets mode 4 instead of its normal mode
  (0xb2c048..0xb2c058).
- Both settings are 0 in our `onlinemp.dat`. They only matter for cars
  that can collide at all (non-network cars), so they don't change
  anything for connected players.

**How a remote car moves.** The `GAME_POS_UPDATE` handler 0xbab894 does
not set the car's position. It appends a 0x60-byte sample to a per-car
queue (`car+0x28` object, vector at `+0x38`/`+0x40`). The sample holds
two u32s (position, inferred), several i16s (more position, heading,
speed, inferred), two flag bits, the arrival time (0x1462744) and the
sender's time. The handler also keeps the average time between samples
of each sender over 16 samples (`conn+0x64`). So remote cars are played
back from a buffer (interpolated, inferred; the reader of the queue was
not traced). On each phone a remote car is shown a little in the past,
by about one relay trip plus the buffer delay.

**What a patch would touch (sketch, not designed).** Allow pairs where
at least one car is local, not just pairs of two local cars:
- pair loop: 0xb15808 `cbnz` -> `nop`; 0xb15828 `cbz w9` -> `b
  0xb15848`; 0xb15844 `cbnz` -> `nop` (all cars enter, `+0x6da` is
  still checked).
- pair check 0x1595ee4..0x1595ef0 (4 instructions, in place, no cave):
  `ldrb w8,[x20,#0x6cc]; ldrb w9,[x19,#0x6cc]; and w8,w8,w9;
  cbz w8,0x1595f0c`, so only pairs of two network cars are skipped.
- The response then also writes the remote car's state
  (`car+0x288` `+0x100..`). Assumed: the next sample from the buffer
  overwrites it. Not shown.
- The OMP force scale (0xf7f978, 45%) only applies when one car has
  `+0x690` set; whether a connected player's car has it was not traced.

Consequences: each phone resolves contact against a remote car that it
shows slightly in the past. Only the local car is pushed, the two phones
can disagree, and the car that is behind on the network is the one that
"wins". Nothing on the server can see or check contact (MP relays only
samples, CC gets only results).

## Server switch for contact (research, 2026-11-13, #471)

Develified lib, static only. Tom (2026-11-12/13): contact should be
switched on **from the server, per rotation or league**, first for the
NASCAR special week. So the patch needs a value that CC sends **for each
race** and that the contact check can read.

**The StartMatch reply has a free field.** The 10626 reply (section "Q9")
is copied by 0xf7af54 (called from the callback 0xf7acd4 at 0xf7ad80) to
`omp+0x3f0` (`omp = [[GOT 0x1f6dac0]]`):

| Reply field | R | omp | Readers |
|---|---|---|---|
| 3 laps, 4 league, 5 week, **6** | R+0x20..+0x2f (one 16-byte copy) | +0x410, +0x414, +0x418, **+0x41c** | **+0x41c: none found** |
| 7 (protected int) | R+0x30 | +0x420 | used as a track id: 0xf7a998 passes `omp+0x420` to `SetTrack` (0x12e8ebc); 0xf7ac24 needs it non-zero |
| 8 | R+0x48 | +0x438 | **overwritten** by laps (`omp+0x410`) at 0xf7af18 |

- Field 6 (`omp+0x41c`) has no reader: none of the 55 `[x, #0x41c]`
  loads in the lib sits near an `omp` GOT load, and nothing in the OMP
  code (0xf60000..0xf90000) reads it. Gap: a reader that gets `omp` as an
  argument from far away is not ruled out.
- `rr3_cc_server.py` sends fields 6-8 as 0 today, so **0 = ghosted** keeps
  every current server and unpatched phone as now.
- The value is fresh for each match: every StartMatch reply overwrites it.
  It is not cleared after the race, so the patch must also check the game
  mode (`[[GOT 0x1f6d5d8]]+0x10c78` == 0x18, OMP), as the force-scale code
  at 0x1597600..0x1597620 does. Selector P2P and LAN races then stay
  ghosted whatever the last OMP race sent.
- Per rotation or league: CC already knows the week (request field 4),
  the league (request field 3) and the race it answers with (track, laps),
  so it can set field 6 per week, per league or per race of the rotation.
  The NASCAR week is an ordinary 10536 week (`PRR_NASCAR_NEXTGEN`,
  `docs/details/multiplayer-details.md`).

**Patch sketch with the switch (not designed, b57 at the earliest).**
- Pair loop: as in "Follow-up" (0xb15808 `nop`, 0xb15828 `b 0xb15848`,
  0xb15844 `nop`), in place. Every race then calls the pair check for
  pairs with a network car; the check below sends them back unless the
  switch is on.
- Pair check: 0x1595ee4 `b cave`; cave (about 21 instructions, 84 bytes,
  only w8/w9, which are reloaded after 0x1595f0c and at 0x1595f28):
  both cars local -> 0x1595f0c (as now); both network -> 0x1595ef4
  (skip); one network car -> skip unless mode == 0x18 and `omp` != 0 and
  `[omp+0x41c]` != 0, else 0x1595f0c.
- Room: 0xfed000..0xfede6c (3692 bytes free, `rr3_patch_sites.py caves`).
  `find` on 0xb15800..0xb15850 and 0x1595ee0..0x1595ef4: free
  (2026-11-12).

**Force scale (`+0x690`).** Byte and word writers of car `+0x690`: only
the two clears (0xb272c0, 0xb308e8). The other stores to `+0x690` found
are on other objects (settings tables at 0xb04c38, 0xc15334, 0x12d3650).
Where it is set to 1 was not found (maybe a wider store in the car setup).
If it stays 0 for connected players, 0x1597624 leaves the scale at 1.0, so
**player-vs-player hits get full force, not 45%** (inferred). The cave
could force the 45% instead; that is a design choice.

**Not traced this time:** the reader of the remote-car sample queue
(whether a pushed remote car snaps back to its next sample), and whether
opponents are drawn see-through (Tom can tell from a race).

# OMP lap times (research, 2026-11-09, issue #523)

Develified lib, static only (no test). Question: where per-lap and best
lap times live in an OMP race and whether anything sends them.

**Short answer: the best lap already travels through our MP server.**
Every phone sends its own best lap (ms) in `CURRENT_LAP_COUNT` (54) at
each lap line and again in `GAME_PLAYER_FINISHED_RACE` (14) at the
finish; `rr3_mp_server.py` relays both but does not decode them. No lib
patch is needed for "fastest lap per player". FinishedMatch carries no
lap time.

## FinishedMatch's 4 floats: car stats, not laps
- 0xf7a694 reads them from the current race mode `m = [game+0x10d88]`
  at `m+0xa0, +0xb8, +0xd0, +0xe8` with 0xb2df00 (protected-float
  getter, re-keys on read) and passes them to the ctor 0xce8a14, which
  stores them at request `+0x94..+0xa4`; writer 0xce85dc sends
  `+0x98..+0xa4` after the car id.
- They are set at 0xf14ce0..0xf14f20 from the car's stats object
  (`[x+0x2d8]`): `+0x4c4` (0x12f4df4), `+0x4c8` (0x12f4dfc), `+0x4cc`
  (0x12f4d4c), `+0x4d0` (0x12f4d44); `m+0x88` gets
  `0.4 * (0.1*a + 8*(20-b) + 0.2*(250-c) + 25*d)`, the PR formula. So
  the 4 floats are **top speed, 0-100 time, braking distance, grip**
  (order inferred from the formula). An anti-cheat check of the car.
- Time Trial uploads send the same 4 values (0x104593c..; item
  `+0x3c..+0x48` in `analysis/leaderboard-ghosts.md` §3.1).
- Side result: the row writer looks up `omp+0x5c8` first (2nd u32,
  position) and `omp+0x5b0` second (3rd u32, time): those two maps are
  named the wrong way round in older notes; the bytes were always in this
  order.

## Where the race keeps lap times
- The race mode keeps one **`RuleSet_StandardRaceTiming`** (typeinfo name
  at 0x4fc511, vtable 0x1ea76e0, ctor 0x102e388, 0xb8 bytes) **per car**,
  array at `rules+0x88` (`rules = mode+0x178` in P2PMultiplayerMode;
  element = 0x101691c(rules, car index)). Time Trial embeds the same class
  at timing `+0x70` (so `rr3_tt_laps.py`'s 0x102e5bc is this class's race
  time seen from the TT object).
- Fields (ms, int): `+0x50` race time (`m_nRaceTime`, protected at
  `+0x38` when `+0x2c` is set; vfunc 0x28), `+0x58` current lap (vfunc
  0x10), **`+0x60` last lap** (vfunc 0x20), **`+0x64` best lap** (vfunc
  0x18, -1 = none), **`+0xa0..+0xa8` vector of every lap time** (vfunc
  0x58 = count), `+0x70` vector (not traced; adjusted with the lap).
- Lap line handler 0x1016b8c (rules, car): counts the crossing in
  `rules+0x40[car]`; a lap of >= 10 s is recorded by **0x102dc10**
  (last = lap, best = min, push to the vector); the last lap also calls
  0x102dd6c (finish). It runs for every car index, so each phone has a
  timer for remote cars too, fed by relayed positions (inferred: an
  approximation, not the owner's time).

## What the phones send (MP relay)
| Msg | Writer | Layout after the type byte | Sent |
|---|---|---|---|
| 54 `CURRENT_LAP_COUNT` | 0xbabdd4 | i16 laps, **u32 best lap ms** (vfunc 0x18 of the sender's own timer) | at each lap line of the local car in an OMP race (0x1017078, 0x1017294; needs event type 0x18 and the local slot); at race start with u32 0 (0x1015a74) |
| 14 `GAME_PLAYER_FINISHED_RACE` | 0xbac2a0 | u32 local slot, **u32 race time ms** (`slot+0xb4`), **u32 best lap ms** (`slot+0xb8`) | at the finish (0x10037a8 fills both from car 0's timer, vfuncs 0x28 / 0x18); also 0xff40d0 |
| 31 `GAME_PLAYER_PASSED_CHECKPOINT` | 0xbac0fc | u32 slot, u32 checkpoint | no caller found; the receiver reads and ignores it |

Receivers (parser 0xbafca0): 54 -> sender's slot `+0x1b8` = laps,
`+0xb8` = best; 14 -> `+0x7c` = 1 (finished), `+0xb4` = time,
`+0xb8` = best. So **every phone knows every player's best lap** (slot
`+0xb8`), and its own full lap list; the other players' lap lists only
as its own approximate timers.

`rr3_mp_server.py` (v0.27) relays 14 (13 bytes) and 54 (7 bytes) with
fixed sizes (`RELAYED`) and knows which member sent each; it does not
read them.

## Recommended path
1. **No lib change for the fastest lap.** MP server: decode 54 and 14
   per member (best lap = the last non-zero, non -1 value; 14 is final)
   and hand it to the CC results (the servers are separate; how is a
   design point: e.g. the MP server writes a per-room file the CC server
   reads when it settles the match, keyed by member ids).
2. **Per-lap list without a patch:** lap 1 is exact (the first 54 after
   the start gives best = lap 1); a lap that lowers the best is exact;
   the others only as the time between two 54 arrivals at the server
   (relay jitter, tens of ms). Total time from 14 checks the sum.
3. **Exact per-lap list (lib patch, design only):** make 54 send the last
   lap instead of the best: vtable offset 0x18 -> 0x20 in the
   `ldr x8, [x8, #0x18]` at **0x1017064** and **0x1017280** (2 x 4
   bytes, `rr3_patch_sites.py find`: free; no cave). The server then has
   every lap; best = min. Cost: during the race other phones' slot
   `+0xb8` holds the last lap, not the best (14 at the finish puts the
   best back). Who reads `slot+0xb8` mid-race is not traced; check that
   first. Only patched phones send last laps, so the server must know
   the sender's build (or keep both readings).
4. **In game:** not traced whether the OMP results screen (0x1003c84,
   built from the FinishedMatch reply rows) can show a lap column; the
   reply's columns 8/9 are taken by rating. Separate research if wanted.

Untested: every field above is static; one race with the MP server
logging 54 / 14 confirms it (values should match the in-game lap times).

# Live status: what MP and CC know (research, 2026-11-09, #522)

Read from the code on main (`rr3_mp_server.py` v0.27, `rr3_cc_server.py`
v5.65) and the notes above. No test, no lib work.

## MP: who is "connected"

- **The master port is not a presence signal.** A phone opens it only to
  get the game server list: Init, hello (25), list (26), then Abort
  reason 1 within ~50 ms ("Test of v0.3", "Test of v0.5").
- **The game port holds a connection only while the phone is in OMP**:
  matchmaking, lobby, race (keep-alives every ~1-2 s; silent 30 s =
  forgotten, `IDLE_S`; Cancel = Abort reason 1, `forget()`). So
  `len(conns)` on the game port = **players in online multiplayer now**,
  not players in the game. Whether a phone keeps it on the results screen
  and drops it in the main menu is inferred (rematch 36 on the same
  connection, "Matchmaking again after a race"), not checked in a log.
- **Per connection:** name (19), member id (29, not verified), car (4),
  room, last datagram time.
- **Per room** (`Room`): kind, event, league, players (addresses, join
  order), `lobby` (locked: roster sent), `started` (8 sent),
  `launch` (61 sent), `gone`, `private`/`room_id`/`size`/`created`
  (invite rooms), selector = negative event. A room still filling is in
  `self.rooms` / `self.private`; **a locked room is in neither**: it lives
  only in its phones' `c.room` (`tick()` collects them that way) and
  disappears when they are all forgotten.
- **States MP can tell:** filling (matchmaking) / locked (roster, the 5 s
  `--start-delay`) / started (race loading or on). **MP does not know when
  a race ends**: 14 `GAME_PLAYER_FINISHED_RACE` and 15 `GAME_PLAYER_LEFT`
  are only relayed. No track or laps either (public rooms: the room event;
  the track comes from CC's StartMatch). Selector events decode to track
  and laps (`selector_choice`).

## CC: open matches (`OmpStore`, #360)

- An open match is created by the **first StartMatch 10626** of the room
  (sent at race start, after 8) or, without one, by the first FinishedMatch
  (cars all null: no StartMatch seen; `started` = that report's time).
  Fields: id, match, week, track, laps, `started` (unix), starters
  `[[value, car]]` (member ids; >= 0x80000000 = guest), `first_report`,
  `reports`, league, `private` (invite group, v5.56), `selector` (v5.60).
  Kept in `data/rr3-omp-matches.json`, rewritten on every change.
- **It always closes within 10 min:** `settle_due` (every request and a
  15 s timer) settles at min(every starter reported, first report + 120 s,
  start + 600 s) (`SETTLE_AFTER_S`, `SETTLE_CAP_S`). So "a room that never
  settles" cannot stay open longer than ~10 min 15 s today. Side effect,
  not checked in game: a race longer than 10 min is settled before it ends
  and its reports arrive as "late report ... not stored".
- **CC has no per-player last-seen time.** The admit file
  (`data/rr3-admit.json`) holds one time per **IP** of the last allowed
  sync (15 min), not per player. The one periodic call known is 10536
  (menu, then every 1200 s, "Other OMP subsyncs"); how often a phone syncs
  otherwise is not measured.

## How the two run (docs/server-box.md)

Same box, both as `user`, both started from `/srv/rr3`, sharing
`data/`. MP already writes `data/rr3-omp-private-rooms.json` and
`data/rr3-omp-selector-rooms.json` for CC and reads CC's leagues, invites
and admit files, all with temp file + rename. A status file follows the
same pattern; MP has no TCP listener (UDP only, one `select` loop).

# Lobby rooms for the dashboard: does MP know member ids? (research, 2026-11-09, #542)

Read from the code on main (`rr3_mp_server.py` v0.27) and the notes above
("Q11", "Live status"). No test, no lib work.

**Short answer: yes.** MP holds each waiting phone's claimed member id
before the phone is seated in a room, so a status file can list lobby
rooms with their members' ids.

- **Order:** the OMP game connection sends 29 `SET_CLOUDCELL_MEMBER_ID`
  before 36 `JOIN_PUBLIC_ROOM` (b34 capture, "Q11"; tested with real
  phones 2026-10-21). `game_message()` stores it as `Conn.member`.
- **Join hold (v0.23):** with `--leagues` on, a 36 that arrives before its
  29 waits up to `JOIN_HOLD_S` (2 s). Only after that does MP seat the
  phone with no member id (league 1), and it logs "OMP join from ...
  without a member id after 2 s". That log line counts how often a lobby
  card would have a nameless player.
- **Per room:** `Room.players` = addresses in join order; each address's
  `Conn.member` gives the id. MP already does this lookup for the roster
  (`player()`) and for `save_private()` / `save_selector()`.
- **Same rules as the roster:** an id already claimed in the room, or
  `>= 0x80000000`, is sent as no member (v0.11). A dashboard should use
  the same rule, so one phone can't make a second copy of a name appear.
- **Not verified:** message 29 is what the phone claims ("Q11"). A
  modified game could show another member's name in a lobby card. That
  is the same weakness the roster and Results (StartMatch ids) already
  have; key attestation (#452) is the fix, not this feature.

What a status file needs that MP does not have yet:

- **A creation time for public rooms.** Only private rooms set
  `created` / `created_unix` (`make_private()`). "Minutes waiting" needs
  the same in `join()` when a public room is made.
- **Locked rooms are in no list.** A room that has locked (roster sent,
  the `--start-delay` before race start) leaves `self.rooms` /
  `self.private` and lives only in its phones' `c.room` ("Live status").
  The status file must collect rooms the way `tick()` does, from
  `self.conns`.
- **Track and laps of a public lobby room:** MP knows only the room's
  event; the track comes from CC's StartMatch. A lobby card shows league,
  `n/max` and minutes, and the track only once racing. Selector rooms
  decode to track and laps (`selector_choice`) but are private on the
  dashboard anyway. Whether the event maps to the rotation's track (#266)
  was not checked.
- **max:** `--max-players` for public rooms, `Room.size` for invite rooms.

# Race end: what the finisher waits for (research, 2026-11-11, #359)

Develified lib, static. Question (Tom, 2026-11-10): finishers wait on the
race-end screen until everyone has finished; can a server end the wait?

- **Screen update 0xf36894** (strings at 0x3a6c4c
  `GAMETEXT_OMP_WAITING_FOR_OPPONENTS`, 0x3b1c24
  `GAMETEXT_OMP_SYNCING_RESULTS`): while `[screen+0x2a4]` (sent) is 0 it
  calls **0x12ea148** on `[[game]+0x54c0]+0x188`; false = WAITING FOR
  OPPONENTS and nothing else; true = SYNCING RESULTS, then the state
  checks of "The phone waits for the FinishedMatch reply" above: in a
  state other than 5-7, a countdown (`+0x2a8`, tries `+0x2ac` < 10) runs
  0xf7d894 (own result) and 0xf7a5d8 (send 10532) and sets `+0x2a4`.
- **0x12ea148:** returns 1 when the session byte `+0x124` is set; else
  for each of the `+0x128` used slots (found among 43 × 0x308 from
  `+0x158` with 0x12eccd4) returns 0 as soon as one has none of `+0x7c`,
  `+0x7d`, `+0x7e`, `+0x74`; when all have one, it computes the places
  (0x12e8040, `+0x208`), sets `+0x124` and returns 1.
- `+0x124` is also set by 0x12e9fc8 (same place pass); no direct call
  and no pointer to it found, so no message reaches it (not a lever).
- **So the finisher sends nothing until every slot is finished, left or
  disconnected**: no CC reply can end the wait. Log of 2026-11-10 (match
  149698606) fits: 1078 finished at 424 s and sent 10532 again 17 s
  later, when member 910001 finished.
- **Message 14 on the receiving phone** (parser 0xbafca0, case
  0xbaff50): u32 slot, u32 time, u32 best; slot by the 55's address
  (0x12e8428), else the payload slot (0x12e6524); `+0x7c` = 1, `+0xb4` =
  time, `+0xb8` = best; no check. A 14 with time -1 marks a slot finished
  with no time.

Options (#359): A, MP sends the finisher alone a 14 with no time for
every player still racing (done in `rr3_mp_server.py` v0.30, Tom
2026-11-11); B, a lib patch making 0x12ea148 return 1 once the local
slot is done (needs a build); C, CC only: not possible.

# OMP card missing for one player: the Event Map page needs tutorial tips (research, 2026-11-10, #608)

Report (Tom): a b47 tester never sees the OMP card, and b55-stable (with
`nolevel`, #238) doesn't change it. Develified lib `0e8cc145…`, static
analysis with `llvm-objdump`. Nothing tested in game.

## Where the card is created

`FrontEnd2::OnlineMultiplayerCard` (vtable 0x1e35540, ctor 0xa99b6c) has
**one creator**: 0xdacc2c on the Event Map screen. It attaches the card to
`EventMapScreen_event_page_OnlineMultiplayer.xml` (0x484556). The screen's
refresh 0xdac56c calls 0xdac984 (FTUE), 0xdacc2c (OMP page), then
0xdacd1c, 0xdacdec and 0xdacf08 (other pages, not read).

0xdacc2c creates the page only if all of these hold:

| Check | Address | Kind |
|---|---|---|
| Character tutorial state (Character+4) == 20 | 0xdacc44 | save |
| tutorial tip 133 seen | 0xdacc50 / 0xdacc58 `tbz` | save |
| no page yet (+0x300 == 0), list +0x310..+0x318 empty | 0xdacc5c | screen |
| 0xf73e6c "OMP available" | 0xdacc80 | global |

0xf73e6c returns false if the schedule's byte +0x3e1 is set, game-mode
feature 13 is off, the vfunc +0x68 on `[GOT 0x1f6dac8]` is true,
`[GOT 0x1f6e540]` is null, or the byte `[0x1f78e88]` (0x12acf1c) is set.
Otherwise it returns the dedicated-servers byte (0xbb4404). Not
player-specific.

## Who sets tips 119 and 133

- **0xdac984** (Event Map FTUE): with its widget present and (state != 20
  or tip 133 unseen), it needs **tip 119 seen**. Then, when the Rookie
  manager (0x13833cc) is not active, it sets tip 133 (0xdacb84) and shows
  a callout. With the Rookie manager active it does nothing (the 0xdacb44
  result is ANDed with "not active").
- **Rookie manager finish paths** 0x13830f4 and 0x1383318: tips 133, 119,
  70 and others.
- **Debug "Skip Persistent Content FTUE"** (0x153aee0): tips 119, 120, 121,
  133 (analysis/tutorial.md).
- **0x9e1f20** writes tips 119 and 120 = `0x9adc3c()` (player level ≥
  0x9adacc, the persistent-content unlock level from
  `override_client_unlock_levels`) whenever tip 121 is unseen. It can
  clear them as well as set them.

## Consequence

A save with state 20 but no tip 133, and no tip 119 either, never gets the
OMP page, at any level and on any build. `nolevel` doesn't help because
it is inside the card, which is never created. The likely ways into that
state are untested: the tutorial finished through `CompleteTutorial` (EA
demos, debug "Skip Tutorial", garage) instead of the Rookie finish, or a
restored save.

Both reference saves (`saves/reference`, `saves/community`) have state 20
and tips 119/120/121/133 set: m_TutorialTipDisplayState words, bit
`tip % 32` of word `tip // 32`.

## Fix options (#608)

1. Per player: set tips 119 and 133 in a copy of the save (backup first),
   delivered by cloud-save restore.
2. Lib: skip the tip-133 test at 0xdacc58 (`tbz w0, #0, 0xdacd0c` → `nop`).
   Then the page needs only state 20 and "OMP available". Not designed:
   the patch site and the FTUE callout's behaviour are still to check.

# Live race position per class (research, 2026-11-16, issue #795)

Question (Tom, #327 D4): in a multiclass OMP race, can the in-race
position on the HUD show the player's place **within their class**?
Develified lib, static reading only (llvm-objdump, RTTI, relocations).
Nothing patched, nothing tested in game.

## Short answer

- **One place computes the order, one call shows it.** The race's rule set
  object (`R = mode+0x178`, the object that owns the per-car
  `RuleSet_StandardRaceTiming` array at `R+0x88`) sorts every car each
  update in **0x10177e4**. It writes each car's rank to `R+0x28`. For
  each local player whose rank changed, it calls the HUD setter
  **0xf6fef8** `StandardHud::SetPosition(hud, car, rank+1, cars)` at
  **0x1017b30**. The same code runs in career (StandardRaceMode_Base,
  NASCAR, Demo, Promotional), OMP (`P2PMultiplayerMode`) and the AI
  benchmark mode.
- **A per-class position is a small change, made at the HUD call only.**
  Replace the `bl 0xf6fef8` at 0x1017b30 with a `bl` to a cave. The cave
  counts the cars ahead of the player in the player's class and calls
  0xf6fef8 with that number + 1. `R+0x28`, the sort and every other
  reader stay overall. Both addresses are free (`rr3_patch_sites.py
  find`), and cave 0xfec9c4 had 2540 bytes free on 2026-11-16 (from 0xfed480; PR #805 `rr3_update_link.py` takes 0xfed480..0xfed4cc). Nothing is reserved: the patch session takes its start from `rr3_patch_sites.py caves` at patch time.
- **The class has to come from somewhere.** The best candidate is a roster
  field that the phone stores but nothing reads: `LOBBY_SETTINGS` (msg 6)
  flag **bit 11**, a u32 per slot stored at `slot+0x2e4`. Our MP server
  would send each slot's class number there. If nothing is sent, every car
  is class 0 and the HUD shows the overall position. That is also what
  happens in every room that isn't multiclass.
  *(Corrected 2026-11-16 after a whole-lib check: the first draft named
  bit 10 / `+0x2e0`, but the race loading screen shows that one. See
  "Whole-lib check of the spare roster fields" below.)*
- **iPhones** get no lib change: they show the overall position
  (inferred; the iOS binary was not read).

## Q1: where the HUD position comes from

- **HUD:** `StandardHud` (RTTI 0x4f58c6, vtable 0x1ea01d0), a
  `CustomisableHud` (0x4f3611). One HUD object per local player, 0x1fb0
  bytes each, array `{count, base}` at `[R+0x10]`.
- **Setter 0xf6fef8**(hud, car, pos, n):
  - `hud+0x1740`: the number, via 0xf609fc (`vsnprintf "%d"`, format at
    0x38c97f).
  - `hud+0x1868`: the ordinal suffix, via 0xf60df8 → 0x14a9f48
    (`GAMETEXT_ORDINAL_RANK_1/2/3/N`, built at 0x14aa270).
  - If `pos` differs from the old value at `hud+0x17a8`, it plays the
    change animation (0xf60b18 / 0xf60e84).
  - It then looks the car up in the HUD's per-car item map (0xf52594) and
    sets the same `pos` there (0xf5f748: number and suffix).
  - **`n` (the car count) is passed but not used**: 0xf5f748 ignores its
    third argument, and 0xf6fef8 uses `n` nowhere else. So this setter
    shows only "3rd", not "3/8". Whether another HUD item shows the grid
    size was not traced.
- **Show flag:** `hud+0x1fa8` = `ShowPositionHUD` (string 0x43137d, set
  for every HUD at 0x10189d8).
- **Other callers of 0xf6fef8:** only `SpeedGateMode` (0x10309c0,
  0x10310e4, 0x10312d8). `HunterMode` has its own ranking (0x1021c50)
  and HUD setter (0xf6d2d0). None of these is OMP.
- **The per-car item is a `HudOpponent`** (2026-11-16, #831 Q4): the map
  at `hud+0xd48` (keyed by car, filled by 0xf53d6c) holds items whose
  vtable is 0x1e9f6d8 (RTTI name 0x4f484b `11HudOpponent`, set in
  0xf5e4b4), the label over a car. 0xf5f748 sets its number
  (`item+0x168`) and suffix (`item+0x170`). Its only callers are 0xf6fef8
  and HunterMode's setter (0xf6d518), both for the local player's own car,
  so a class position there matches the HUD.

## Q2: how the order is worked out (0x10177e4)

- It is called from the rule set's update 0x1017364. In OMP the callers
  are `P2PMultiplayerMode` slot 45 (0x10022d8, 0x10023f8) and slots 60,
  61 and 74. In career it is `StandardRaceMode_Base` slot 45 (0x103ca90,
  0x103cb20).
- For each car i (`R+0x18` cars, car = `[game+0x5508] + i*0xaa0`), it
  builds:
  - a **progress** value: laps `R+0x40[i]` × track length
    `[[car0+0x288]+0x198]` + spline node `[[car+0x288]+0x1a8]`, with a
    start-line wrap fix in OMP only (`[game+0x10c78] == 0x18`, the OMP
    value of that field in the notes above); stored in `R+0x70[i]`;
  - the race time (timing vslot 0x28) and timing vslot 0x18.
- **Sort:** if `[[game+0x10d88]+0x10c] == 1`, a time-based sort at
  0x1018d9c; otherwise an insertion sort (0x10179d8..0x1017aec). Its keys
  are:
  - the car flag `+0x6cc`;
  - laps done against the race laps (`R+0x40` vs `R+0x20`);
  - race time for cars that have finished;
  - progress;
  - a tie-break on `[car+0x288]+0x1c8`.
  The result is `order[rank] = car` on the stack (`x29-0xbc`).
- **Write-back (0x1017af0..0x1017b9c):** `R+0x28[car] = rank` (0-based).
  For a changed rank of a local player (rank index < vfunc 0x10 of
  `[game+0x10d88]`) with a HUD, it calls 0xf6fef8 at **0x1017b30** with
  `w2 = rank+1` and `w3 = R+0x18`.
- After the loop: event **10** with `(count, R+0x28)` to the rule set's
  listeners (0x12ed244).
- **Getters:** 0x101690c count (`R+0x18`), 0x1016968 rank of car i
  (`R+0x28[i]`), 0x1016938 the leader (the car with rank 0), 0x101691c a
  car's timing object.
- **The grid is counted in one place:** `R+0x18`. In OMP, a car index
  is **not** the roster slot number. The game maps each slot to its car
  through a map (see "From a car index to its roster slot" below).
  Remote cars are ranked from their relayed spline node (msg 12), so
  every phone computes its own order.

## Q3: limiting the count to one class

**Hook:** 0x1017b30 `bl 0xf6fef8` → `bl CAVE`. At that point the
registers are:

| Register | Holds |
|---|---|
| x0 | HUD |
| x1 | the car object |
| w2 | rank + 1 |
| w3 | car count |
| x19 | R |
| x20 | rank (0-based) |
| x21 | the order array (`order[k]` = car index, k < rank are the cars ahead) |
| w8 | this car's index (also `[x21 + x20*4]`) |

x19 to x21 are callee-saved, so the cave can read them.

**Cave (sketch, about 40 instructions plus a 43-word table on the stack):**

1. **Gate.** If no OMP match is in progress, branch to 0xf6fef8
   unchanged. Use the `stock` gate (`[[GOT 0x1f6dac0]]+0x4cc` in 3..8) or
   `[game+0x10c78] == 0x18`, which the ranking itself already reads.
2. **Build `cls[car]`**, a table of 43 u32 on the stack, zeroed. For each
   slot s = 0..42, `slot = mp + 0x158 + s*0x308`:
   - skip the slot if it is empty (`[slot+0x1c4] == 0`, the test in
     0x12eccd4);
   - otherwise `ci = 0x12e7e4c(mp, slot)`;
   - if `0 <= ci < [R+0x18]`, then `cls[ci] = [slot+0x2e4]`.
3. **Count.** `c = cls[order[rank]]`, then
   `pos = 1 + the number of k < rank with cls[order[k]] == c`.
4. Set `w2 = pos`, restore x0, x1 and w3, and branch to 0xf6fef8.

A car with no slot (no map entry) stays class 0. A room where no slot
has bit 11 is all class 0, so the HUD shows the overall position.

### From a car index to its roster slot (2026-11-16)

**Pointer path (the same one P2P uses at 0x10023a0..0x10023a8):**

| Step | Value | How |
|---|---|---|
| 1 | `game` | `[[GOT 0x1f6d5d8]]` (`adrp x8, 0x1f6d000; ldr x8, [x8, #0x5d8]; ldr x8, [x8]`). The ranking's `[R+0x8]` holds the same `game` (it reads `[[R+0x8]+0x5508]` for the cars) |
| 2 | `oc` | `[game+0x54c0]` (OnlineComm) |
| 3 | `mp` | `[oc+0x188]`, the MP game object; null outside multiplayer, so check it |
| 4 | slot s | `mp + 0x158 + s*0x308`, s < 43 (the getter 0x12e6524 does the same and returns 0 for s > 42) |
| 5 | class | `[slot+0x2e4]`, u32 (msg 6 bit 11) |

The "own slot" getter 0xbac004 confirms the chain: `[(oc+0x168)+0x20]`
is `oc+0x188`, then 0x12e64f0.

**The car index for a slot is not s.** The game keeps a std::map at
**`mp+0x83b0`**:

- **Key:** the player's address string (`slot+0x278`).
- **Value:** the car index (`node+0x38`).
- **Lookup:** **0x12e7e4c(mp, slot)** returns the car index, or -1 when
  the slot is not in the map.
- **Insert:** 0x12e9b20(mp, slot, car index), at race setup in OMP mode
  (mode 0x18):
  - 0xb095cc (in 0xb091d4) maps the phone's **own** slot (0xbac004) to
    the local player's car (SetPlayerControlled 1, SetNetworkControlled
    0);
  - 0xb0a6c0 (in 0xb0a584) maps each opponent's slot (`[entry+0xb0]` of
    the race's opponent list, 0x135b9a8) to that opponent's car.
- **Pruning:** 0x12e9310 → 0x12e9358 drops entries whose player left
  the roster.
- **The relay uses the same map.** The `GAME_POS_UPDATE` reader 0xbab894
  finds the sender's slot (0x12e8428), then the car index (0x12e7e4c),
  then `car = cars + index*0xaa0`.
- **Why a lookup in this direction.** The map goes slot → car, so the
  cave loops over the 43 slots once per call instead of looking up each
  car. It runs only when the local player's overall rank changes.
- **Slot reordering is safe.** The roster sort (0x12eab10) moves whole
  slots, but the map is keyed by address, not slot number, so it is
  unaffected.

**Registers.** The cave calls 0x12e7e4c, which clobbers x0..x18. It must
save x0 (HUD), x1 (car) and w3 (count), or reload them: x1 =
`[[R+0x8]+0x5508] + order[rank]*0xaa0`, w3 = `[R+0x18]`. x19..x21 are
callee-saved, so R, rank and the order pointer survive.

**Why bit 11:** the OMP roster reader stores it (0xbad8e4 → `+0x2e4`),
and nothing in the lib reads it (see the next section). Bit 10
(`+0x2e0`) was the first choice, but the race loading screen shows it.

### Whole-lib check of the spare roster fields (2026-11-16)

**Method:**

- A plain grep for `[xN, #0x2e0]` finds 619 loads in 393 functions, most
  of them on other objects. So the check follows **roster slot pointers**
  through the whole `.text` instead (one linear pass per function,
  scratch script, not kept).
- **Where a slot pointer comes from:**
  - the slot getters' return value: 0x12e6524 (slot i), 0x12e64f0 (own
    slot), 0x12e6828 (nth used slot);
  - inline `base + 0x158 + i*0x308` loops;
  - `mov` and `add` from another slot pointer;
  - `x0` at the start of any function that is called with a slot in `x0`
    (slot methods, found until no new ones appear).
- **What counts as a hit:** any load or store on a slot pointer that
  touches the field's bytes, at any width (byte loads, `ldp`, 16-byte
  `q` loads included).
- **Checking the method:** run on `+0x88` (a field known to be used), it
  finds about 20 readers across the MP and OMP code.

**Results:**

| Field | Hits | Verdict |
|---|---|---|
| bit 10, `+0x2e0` | written by the roster reader (0xbad8c8), cleared (0x12ecb4c), and **read at 0xf14318** | **in use**: see below |
| **bit 11, `+0x2e4`** | written by the roster reader (0xbad8e4), cleared (0x12ecb4c) | **no reader**: the carrier for the class |
| bit 8, `+0x8a` (u8) | written (0xbad270, 0xbad890), cleared (0x12eca98, 0x12ecd10, 0x12ecd58) | no reader (a u8 also works) |

**The bit 10 reader.** 0xf14318 is in 0xf14180, called from
`RaceLoadingScreen` vtable slot 2 (0xf13f24 → 0xf14070):

- For each player in the room (`mp+0x128`), it loads one row from
  `PreRace_Intro_Tournament_OpponentItem.xml`.
- It fills GUI element 20005 with the slot's name (`+0x260`) and element
  20008 with **`slot+0x2e0` printed as `"%d"`**.
- So bit 10 is a number shown next to each player on the multiplayer
  race loading screen, probably what EA's OMP showed there (a rating or
  level; not known).
- Our MP server doesn't send bit 10 today, so that number should read 0
  if the layout shows element 20008. This hasn't been seen in game.
- Sending a class number in bit 10 would print it on that screen. That
  could even be a way to show the class, but it isn't what was asked.

**The slot copy.** 0x12eb2f0 (in 0x12eb1bc, the slot copy routine) copies
the 16 bytes at `+0x2e0`. Its only caller, 0x12eab10 (called from
0xbb2ec4), reorders the 43 slots in place through a stack temp. So these
fields move with their player and are never read through a copy.

**Not covered:**

- slot pointers kept in memory and read back later (no such store was
  found in the slot functions);
- indirect calls that receive a slot;
- the iOS binary.

**Sending bit 11:** the roster reader reads the per-slot u32s in bit
order. Bit 11's u32 comes after bit 10's, which comes after bit 9's
unique id. `rr3_mp_server.py` sends bits 4, 5, 9 and 22 today, so bit 11
goes between bit 9's id and bit 22's grid position.

### Bit 10 on the race loading screen: a class number with no lib patch? (2026-11-16)

Question (#327 design session, Tom's go): can the server show each
player's class on the multiplayer race loading screen through bit 10,
without a lib patch? Static reading only.

**1. Type and how it is printed.**

- The reader 0xf14180 (row filler for `RaceLoadingScreen`, whose layout is
  `PreRace_IntroScreen_Tournament.xml`) runs once per player in the room
  (`mp+0x128`).
  - Each row is a `PreRace_Intro_Tournament_OpponentItem.xml` item.
  - The slot is `0x12e6524(mp, row)`.
- **Element 20005:** the slot name (`+0x260`), set through 0x10d5f38.
- **Element 20008:** `ldr w4, [slot, #0x2e0]` (0xf14318), then 0xf145ac,
  which is `vsnprintf(buf, 256, "%d", value)` (format at 0x38c97f), then
  0x10d5f38 with the row's colour (`+0x240`).
  - The value is a **signed 32-bit integer printed in decimal**.
  - There is no table, no game-text lookup, and no hiding by value. The
    row is only skipped if the layout has no element 20008.
- So **only a number can go there.** A text label such as "GT3" is not
  possible. "1" and "2", or any number such as a PR value, is.

**2. What it normally holds.**

- **EA's server:** unknown. No EA capture of a filled bit 10 is in the
  repo. The screen and row names ("Tournament" intro, opponent item)
  suggest a per-player figure such as a rating or rank (inferred, not
  found in any string).
- **The lib's own lobby host (LAN, writer 0xbac734)** never sends it. Per
  slot it writes `+0x88`, the address (`+0x1c8`), the state, the car
  (`+0x90`), paint `+0xa8`, ready, `+0x8a` and the grid position `+0xac`,
  plus the name. So only an online server ever filled bit 10.
- **`rr3_mp_server.py` today** sends bits 4, 5, 9 and 22, not 10. The slot
  clear (0x12ecb4c) zeroes `+0x2e0`, so the screen prints **0** for every
  player, if the layout makes element 20008 visible. Not seen in game.

**3. Can a class number go there, and does anything else read it?**

- **Yes, a number.** For example 1 and 2, in the order of the event's
  `classes` list, or any number the design picks. It is shown once per
  row while the race loads.
- **No other reader.** The whole-lib slot-pointer check above found only
  0xf14318. The slot sort only moves it with its player.
  - Lobby: there is no OMP lobby screen.
  - Results and replays come from our server (CC) and don't use it.
- **One field can serve both uses.** Since the loading screen is bit
  10's only reader, the class cave (Q3 above) can read `+0x2e0` instead
  of `+0x2e4`: one number per slot, shown on the loading screen with no
  patch and counted by the cave on patched phones. Bit 11 stays the
  choice only if the loading-screen number should mean something other
  than the class.
- **iPhones** (not read): if their roster reader and loading screen match
  Android's, they would show the number too, with no patch. Untested.

**Sending it:** `rr3_mp_server.py` would add flag bit 10 and, per used
slot, one u32 right after bit 9's unique id (before bit 11's u32, if that
is sent, and bit 22's grid position).

**To check in game (cheap, no build):** does an OMP race show
`PreRace_IntroScreen_Tournament` with one row per player, and is there a
"0" next to each name today? If not, element 20008 is hidden by the
layout or the screen isn't used in OMP. Static reading found no direct
caller of its constructor (0xf14400 / 0xf1446c are reached indirectly),
so **whether OMP shows this screen at all is not confirmed.**

**Other class sources (not preferred):**

- **A car id → class table in the cave:** it needs a new lib for every
  class change. The car id is at `slot+0x90`.
- **A value in the car data:** no class field was looked for. EA's
  groups are not real classes anyway (#327).

**Rank changes:**

- The setter is only called when the player's **overall** rank changes,
  and a change in class position always comes with one, so no update is
  missed.
- A car of the other class passing the player calls the setter with the
  same class position: no animation (0xf6fef8 compares with `+0x17a8`).
- Cars that have finished stay in the order (by time), so class positions
  stay right after the finish.

## Q4: what else uses the position (all stay overall with the hook above)

| Reader | Where | With the hook |
|---|---|---|
| `R+0x28` rank array | 0x1016968 / 0x1016938 callers, event 10 | unchanged |
| P2P events **4** (car 0's rank changed) and **5** (leader changed) | 0x1002498, 0x10024c0 | unchanged |
| P2P "car 0 leads" flag | 0x10024f0 → mode vslot 0x208 | unchanged |
| Career race end and results | `StandardRaceMode_Base` 0x103cb04..0x103cfc4 | unchanged |
| OMP results screen | rows and places from our server (FinishedMatch 10532 reply, #521) | unchanged |
| OMP R$ payout | 0xf7f71c, position from the results | unchanged |
| Phone's own FinishedMatch row | 2nd u32 is the status, not a position (#521) | unchanged |
| Debug car table | 0xb27a80 (`[Position] Car`) | unchanged |

**Not traced:**

- the listeners of events 4, 5 and 10 (audio, commentary or metrics,
  inferred);
- `HudOpponent` (the labels over cars);
- the minimap (`HudMinimap`);
- whether any HUD item shows the grid size `n`.

## Q5: OMP only

The ranking is shared with career, so the cave needs the OMP gate (the
`stock` test above). Even inside OMP, a room with no bit 11 shows the
overall position, because every car is class 0.

## Q6: iPhones

The iOS binary can't be patched, so iPhones show the overall position in
a mixed room. This is inferred: the iOS lib was not read. Sending bit 11
to an iPhone should change nothing (its reader stores the value, if it
matches Android; not checked).

## Open questions

1. ~~Is bit 10 (`slot+0x2e0`) really unread everywhere?~~ Answered
   2026-11-16: no. The race loading screen shows it. Use **bit 11**
   (`+0x2e4`), which has no reader.
2. Who sends the class number: our MP server, from a classes list the CC
   event gives it (MP knows no events today)? That is a design question
   for #327.
3. ~~The exact pointer path from the cave to the roster slots.~~
   Answered 2026-11-16: see "From a car index to its roster slot".
4. Does any HUD item show "/ n"? If one does, should it show the class
   size?
5. Should the "you're leading" logic (events 4/5, vslot 0x208) also
   follow the class? Not proposed; it stays overall.

## Untested assumptions

- ~~In OMP, car index = roster slot.~~ Wrong (corrected 2026-11-16):
  cars are mapped to slots through `mp+0x83b0`. Still untested: that every
  opponent's slot gets a map entry before the first ranking with a HUD
  update (static reading of 0xb0a584).
- Sending bit 11 changes nothing else on the phone (no reader in the
  whole-lib slot-pointer check; see its limits above).
- The loading screen shows a 0 next to each player today (element 20008
  with no bit 10 sent). Not seen in game.
- The HUD shows only "Nth" (from the setter's code, not a screenshot).
- The insertion sort's `+0x6cc` key: by an earlier note, `+0x6cc` is "network
  controlled" (remote car). How the sort treats it was not worked out;
  positions with two phones looked right in game (2026-10-22).

# The OMP card's CURRENT RATING (research, 2026-11-17, #263 item B)

Why the OMP card shows the wrong **CURRENT RATING** (one race behind with
CC v6.24 `--ratings on`; **0** after a game restart, 2026-11-06), and what
CC can do without a lib change. Develified lib, static, narrow: the card
code (`OnlineMultiplayerCard_Details`), the OMP object's constructor and
save, every access to `omp+0x1ac` (searched again, `add #0x1ac`
included), the StartMatch reply reader and the card's leaderboard.
Nothing tested in game.

## Short answer
- The card shows **`0xf7c078(omp)`**: the local player's rating row of
  the **current match copy** (`omp+0x3f0`), else **`omp+0x1ac`**.
- `omp+0x1ac` is **0 at every game start** (the OMP object's constructor
  zeroes it) and is **written only by the FinishedMatch reply** (row value
  6, "rating after"). It is not saved. **No sync at login sets it.** So
  after a restart the card shows 0 until the first FinishedMatch reply of
  that session. This is the 2026-11-06 "CURRENT RATING 0".
  *Corrected 2026-11-18: every valid schedule sync (10536) also writes
  it, from field 33 (block copy at 0xf75764, missed by the store search).
  CC sends 0 there, so each sync resets the card to 0. See
  [omp-card-leagues.md](omp-card-leagues.md).*
- CC v6.24 answers FinishedMatch with the **stored** rating, before the
  room is rated, so the card is always one race behind (as expected).
- **The card has a second source:** the OMP tournament leaderboard
  (10477, word 0 = 2). When the reply holds the asking player's own row,
  the card is redrawn with that row's **score** as the rating. CC answers
  that 10477 with Time Trial rows today.
- The card's **REWARD** is tournament Gold worked out from the rating with
  10536 fields 37-40, which CC sends as 0, so REWARD is always 0.

## What the card draws (0xa9c7b0)
`OnlineMultiplayerCard_Details`, draw function 0xa9c7b0 (card, rating):

- **Rating label:** the number given (0xd37600 formats it).
- **REWARD label:** `0xf73f14(omp+0x70, rating)` (below).
- **"Next reward increase at [rating:n]"** (`GAMETEXT_OMP_RATING_INCREASE`):
  `0xf73fb4(omp+0x70, rating, &next)`, shown when it differs from the
  reward.
- **Rating Pending** while the pending-match list (`omp+0x6a8`/`+0x6b0`)
  is not empty (section "MemberStatus 10548 and pending matches 10785").

The text keys (`GAMETEXT_OMP_CURRENT_RATING`, `GAMETEXT_OMP_RATING_PENDING`)
are not in the lib: the card's layout (`OnlineMultiplayerLandingCardActive.xml`
and others) names them, and it is not in the repo.

Callers (8):
- 0xa9af34, 0xa9b008, 0xa9b07c, 0xa9b0a0, 0xa9b4d8, 0xa9bcac and 0xa9bd04
  pass **`0xf7c078(omp)`**. These cover card setup, state changes, a
  change of social log-in and the pending-list sync (0xa9bcf0 sends 10785
  first).
- **0xa9d0a4** passes the **leaderboard row's +0x88**: the card's
  `CreateLeaderboard` callback `$_2` (0xa9d000), below.

## The getter 0xf7c078
```
if match copy (omp+0x3f0) has match id, track (protected, +0x3f8) and laps (+0x410) != 0
   and its rating map (omp+0x4a0, root +0x4a8) has a row for the local member id:
       return that row
return omp+0x1ac
```
This is the same rule as 0xf7c134 (any player). The analytics sites
(0xf78214 "Matchmaking Time", 0xf7b7b4 "Progression" after FinishedMatch,
0xf7682c) and the debug dump "OMP Rating" (0xf81614) inline it. Earlier
searches only found `[x, #0x1ac]`, and these use `add x, x, #0x1ac`.

## `omp+0x1ac`: every writer
| Site | What |
|---|---|
| 0xf72430 (`stp xzr, xzr, [x19, #0x1a8]`) | **constructor** of the OMP object (`OnlineMultiplayerSchedule`, 0xf723bc; called from 0x10ac998 and 0x10b1fac): 0 at every game start |
| 0xf7b34c | FinishedMatch callback 0xf7b22c: row value 6 of the local member id. Done **before** the state check, so **every** reply writes it (the phone sends FinishedMatch 2-3 times, and the last reply wins) |

No other store (whole-lib search of `#0x1a8`/`#0x1ac` stores, `stp`
pairs and `add #0x1ac` in 0xef0000-0xfa0000). *This corrects "Rating
columns 8/9" ("nothing saves or resets it"): the constructor resets it.*

## The match copy `omp+0x3f0`
- Cleared (0xce8108) by the constructor and by **matchmaking start**
  0xf76bf8 (state 2).
- Replaced by 0xf7af54 with the **StartMatch** reply (0xf7ad80, 0xf7b0b0)
  and the **FinishedMatch** reply (0xf7b398).

So between races the card reads `omp+0x1ac`. From a StartMatch reply to
the next matchmaking it reads the match copy.

## StartMatch reply rows (reader 0xce76a8)
Field 9 is a row count. Each row:

| Value | Read to |
|---|---|
| u32 key (member id) | |
| u32 **rating** | **both** R+0x98 (rating before) and R+0xb0 (rating after) |
| u32 length L | |
| if L > 0: L bytes, then a u32 | customisation file of a non-local player (not traced) |

With L = 0 a row is 3 u32 and nothing else is read. CC sends n = 0
(§5a: "no per-player customisation files"). Rows with the stored rating
would give the card and the lobby's player rows (0xf12580, 0xf7c134) every
starter's rating from the race's start. They are not kept after the next
matchmaking.

## The card's leaderboard (10477, word 0 = 2)
- `CreateLeaderboard` (0xa9b8d4-0xa9bab8) makes a leaderboard widget
  (`card+0x2e8`, 0xda39e4) for the week, seeded with the last seen
  position (`0xf7513c`: `omp+0x270` when `omp+0x274` is this week) and an
  empty row (0xce4438: rank +0x84 = -1). It registers functor `$_2`
  (vtable 0x1e362b0) on the widget's signal at `+0x2b0` (0xa9cc6c).
- When the leaderboard sync completes, 0xda7294 takes the result's
  **player index A** (`+0`, 0xcdf5e4). If A ≠ -1 it copies row A (200-byte
  rows at `+0x18`, 0xcdf6bc) to `widget+0x3f8`, then calls every listener
  with it (0xda72d8).
- `$_2` (0xa9d000) copies the row to the card and, **if the row's rank
  (+0x84) ≠ -1**, calls **0xa9c7b0(card, row +0x88)**, then 0xf751b4(omp,
  rank). 0xf751b4 saves the rank as the last seen position (`omp+0x270`,
  `+0x274` = week).
- These are the 10477 reply's header A and row fields i84 (rank) and i88
  (score) (`tools/rr3_cc_blob.py` `leaderboard_rows`). For OMP, **i88 is
  the rating**.
- That the widget sends **10477 with word 0 = 2** is from the CC log
  ("Next steps", payload `2, 2, week, 0, a, b, 0, 0`), not traced in the
  widget.
- Limit: the 7 other callers redraw with `0xf7c078`. A state change after
  the leaderboard arrives puts the card back to `omp+0x1ac` (0 after a
  restart) until the leaderboard is fetched again (not traced how often).

## The OMP save `omps.bin`
The OMP object saves itself as `ompSchedule` in `omps.bin` (0xf80434 ..
0xf80758). Keys include `m_lastPlayedEventRewards`, `m_nLastSeenScheduleWeek`,
`m_nLastSeenPlayerPositionWeek` (`+0x274`), `m_nLastSeenPlayerPosition`
(`+0x270`), `m_nLastCurrentScheduleWeek`, tournament-end notice flags and
`m_pendingMatchResults` (the 10785 list). **No rating.** The rewards record
holds `m_nRewardGD`, `m_nWeekIndex`, `m_nRewardRDMultiplier`,
`m_nEloOffset`, `m_nEloDivVariable`, `m_nEloMinGoldReward`,
`m_nEloMaxGoldReward`.

## REWARD = tournament Gold from the rating (0xf73f14)
With S = `omp+0x70` (the 10536 record), the protected ints S+0xd8
(**offset**), S+0xf0 (**div**), S+0x108 (**min**) and S+0x120 (**max**)
are 10536 fields **37-40** ("unknown" in "10536 schedule: request and
reply"):
```
r = clamp(rating, 0, 2000)
gold = min            if r <= 500
gold = clamp(ceil((r - offset)^2 / div), min, max)   otherwise
```
0xf73fb4 gives the next rating where the Gold goes up (the "Next reward
increase at" line). CC v6.24 sends 37-40 as `0, 0 or 1, 0, 0`, so the
Gold is always 0. This explains the REWARD 0 left open in "OMP rewards:
where they come from". Paying that Gold at the tournament's end
(`m_lastPlayedEventRewards`, `OnlineMultiplayerEndTournamentSync`) is not
traced. Showing a reward we don't pay would mislead, so this stays out of
#263.

## Options for CC (no lib change)
| # | What | Fixes | Risk / open |
|---|---|---|---|
| 1 | **Answer the OMP 10477 (word 0 = 2)** with the ratings table: rows by rating (name, i84 rank from 0, **i88 rating**), header A = the asking player's row (or -1 when unrated), only in `on` | **0 after a restart** (the card shows the rating as soon as the leaderboard loads) and a real tournament leaderboard | 10477 word 0 = 2 inferred from the log; other card redraws may put 0 back (above); the row's other fields (car i8c, `time` float) shown as for TT, not checked; 1000 for an unrated player? (decide) |
| 2 | **Estimated "rating after" in the FinishedMatch reply:** run `rating_changes` on the merged reports already in (the same per-player status/time v5.67 sends) and the room's snapshot; send stored rating as "before" and stored + estimate as "after" | **one race behind** (every reply overwrites `omp+0x1ac`, the last of the 2-3 wins); the results screen shows the change | The estimate can differ from the settled change: a player still racing reads as a non-finisher. Example: the first of 3 to finish has no quorum yet and sees 0, though +16 may come at settle. Never holds a reply (A7 kept). Needs Tom's OK, because #263 item 3 said change 0 |
| 3 | **StartMatch reply rows** (key, stored rating, 0) for every member starter (guests 1000) | the lobby / pre-race rows show each player's rating; the card is right from the start of a race to the next matchmaking | Small; the 3-u32 row with L = 0 is from the reader only (untested); changes no phone state outside the match copy |
| 4 | 10536 fields 37-40 (Gold from rating) | REWARD on the card | Out of scope: the payout is not traced (above) |

**Proposed:** 1 + 3 first. They send only settled numbers, so nothing
can be shown wrong. 2 only if Tom accepts an estimate. Each is a separate
CC PR after Tom's go. The in-game check for any of them is the card after
a restart and after a race (#259).

## Untested assumptions
- The card's rating label is the number from 0xa9c7b0's first argument
  (the label's text key is in a layout file we don't have; the formatter
  0xd37600 and the reward/next-reward use of the same value support it).
- The OMP leaderboard widget asks 10477 with word 0 = 2 (log, not code).
- StartMatch rows with L = 0 are read as 3 u32.

# Merged league rooms: where the payout position comes from, and a reply with fewer rows (research, 2026-11-28, #1212)

Question for #1212 (two leagues share one race, each its own class): CC
answers FinishedMatch (10532) per phone, so can it give each phone a
per-class results screen and a per-class payout with no lib patch?
Develified lib, static, `llvm-objdump`; nothing tested in game. Builds on
"FinishedMatch reply rows" and "OMP rewards: where they come from" above.

## The payout position is the reply's place
- The race-end payout 0xf2b508 has two callers: 0xf2e774
  (`CareerEventCompleteTask`'s run method 0xf2e750, which passes
  `[task+0x3c]`) and 0x1522c40 (a loop over positions with no career
  event behind it; not traced).
- The task's constructor 0xf2b310 stores its w5 at `+0x3c`. The OMP
  caller is 0x10051c4 in `P2PMultiplayerMode::EndRace_FinalTasks`
  (0x1004dfc, vtable slot 0x210), with w5 = w21.
- 0x1004e60..0x1004e90: w21 = `0xf7edf0(omp, own member id
  [slot+0x290]) − 1`, and only when 0xf7e540 returns true; otherwise −1.
  So the position is **the place our reply sent** (`omp+0x5e0`), made
  0-based. The phone's own place map `omp+0x658` and the live rank are
  not used.
- 0xf7f71c (R$) and 0xf7f840 (fame) take it 0-based: `cmp w19, #7;
  b.hi`, then the table at `omp + 0x2c0 + pos*0x20 + (players − 1)*4`,
  with players = `omp+0x5a8` in 2..8.
- A negative position skips both reward calls (0xf2b5ec → 0xf2bbd4; what
  0xf2bbd4 still pays is not traced). With `[mode+0x6f]` set the task is
  not created at all (0x10050dc).

## It is read after the reply
- Slot 0x208 (0x1004d24) queues the wait task (ctor 0xf35e94, update
  0xf36894) and sets `[mode+0x170]` = 2. The mode update calls slot 0x210
  only when that queue is done (0x1002314..0x10025bc).
- The wait ends on state 6 with 0xf7e540 true and 3000 ms elapsed, on
  state 7 with its flag, after 10 retries, or when the local slot is
  disconnected. Without a usable reply the position is −1: no OMP R$ or
  fame.
- 0x1004e48 then calls `0xf7a5d8(omp, 1)`, which sends 10532 again.
  0xf7e540 returns early once `omp+0x5f0` ≠ 0, so the **first** copied
  reply is the one used.

## A reply with rows for only some players writes out of bounds
- The results-table builder loops over every key of the phone's
  race-entry map `omp+0x598` (0xf7f30c, 0x1003ca0): the whole room. It
  skips only ids the phone itself did not place (0xf7d718 < 1).
- With the reply in use (`+0x35a` set, `omp+0x5a8` ≥ 2) the place is
  0xf7edf0, which returns **−1 for an id missing from the reply**
  (0xf7ee4c); the status is 0 (0xf7eef4). Row = place − 1 = −2.
- The setter 0xf44878 compares signed (`cmp w9, w1; b.gt`), so it does
  not grow the table and writes at `begin + row*52 + col*4`: 8 words
  (columns 8, 9, 0, 1, 2, 5, 6, 7), 104..68 bytes before the row buffer,
  for each missing player.
- So a missing player is neither skipped nor drawn from the phone's own
  maps. Heap corruption, or a crash if the buffer is still null when a
  missing id (lowest key) comes first (inferred; the buffer's first
  state was not read).
- A missing **local** row: 0x1004e8c gives −2, which takes the
  `GAMETEXT_DNF` path (0x1004f1c) with position −1 and no OMP R$ or
  fame; its table row is also written out of bounds.

## What else reads the counts
- `omp+0x5a8` (the phone's own player count) is read only by the two
  reward functions, the builder (0x1003df4, 0x100404c) and 0xf3980c
  (checks == 1). The reply's row count is never compared with it.
- 0xf7e540 needs the head fields, at least one row (`omp+0x450`) and a
  non-zero place for the lowest key (0xf7e58c).
- The callback 0xf7b22c and the analytics call 0xf7b6a4 look the local
  id up with guarded map searches (0xf7b284, 0xf7b77c): missing means
  skipped.

## Consequences for #1212
- **Per-class payout needs no lib patch:** a phone is paid for the place
  CC sends it.
- **Never send fewer rows than the room has players.** Every phone gets
  all rows, places 1..n, each once (the #521 rule stands).
- **Per-class results by row order per phone:** CC sends each phone its
  own class first (places 1..k), then the other class (k+1..n). The
  phone shows itself at its class place and is paid for it. The other
  class is listed below with continuing places.
- **The room-size factor stays room-wide:** the table column is
  `omp+0x5a8`, so class place k in a 3 + 3 room pays as "k of 6"; above
  8 players the factor is not applied.
- This also corrects #327 "the in-game screen can only show one order":
  one order **per phone**, and CC answers each phone separately.

## Not determined
- The table buffer's first state; what 0xf7d57c returns per slot (the
  phone seems to place every roster slot in `omp+0x658`, loop
  0xf7e1ac..0xf7e3b4, read in part).
- The second builder path 0x1003f08 (same getters at 0x1004060).
- Whether a per-phone row order shows and pays as read (never tried in
  game).
