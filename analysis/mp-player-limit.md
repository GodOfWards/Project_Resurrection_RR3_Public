# Multiplayer player limit: what caps a room today (research, 2026-11-25)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Issue: #1112. Question (Tom, via the release coordinator, 2026-11-25): what caps the
number of players in an OMP race and a Race Selector P2P room, and what
would raising it take?

Sources: steps 1–2 (repo): `tools/rr3_mp_server.py` v0.40,
`tools/rr3_cc_server.py` v6.59, `docs/server-box.md`, earlier lib reads
in `analysis/online-multiplayer.md`, `analysis/omp-scheduled-events.md`
§2 and `analysis/omp-grid-wait.md`. Step 3 (Tom's go, 2026-11-25):
static reads of the develified lib and, for names, EA's v6.3.0 32-bit lib
(`game/32-bit/`, which still has symbols); section 4.

## 1. The cap today: one MP flag

| Layer | Limit | Where |
|---|---|---|
| **MP server, live** | **22** since 2026-11-27 (#1118; was 10), `--fill-time 30`; checked in `mp.args` 2026-12-06 | start line in `docs/server-box.md` |
| MP server, hard | 43 (`ROOM_MAX`); flags above it are refused at start | `rr3_mp_server.py` |
| MP private (invite) rooms | the phone's 48 `size`, 2..43 | `make_private()` |
| CC invites | 42 invitees + host (`ROOM_INVITES_MAX`) | `rr3_cc_server.py` |
| MP connections | 64 per port (`--max-conns`), 4 per IP (`--max-per-ip`) | `rr3_mp_server.py` |
| Lib lobby roster (msg 6) | slot count clamped to **2..43** (`mp+0x12c`) | online-multiplayer.md, record table |
| **Lib receive buffer** | **512-byte datagram** (`recvfrom` 0x200): the roster record (msg 6 / 8) must be **≤ 502 bytes**, about 15 players with 8–9 character names, 10 with 24 | §8 |
| Lib race cars | **43** × 0xaa0 at `game+0x5508`; the grid lookup walks 43 slots | omp-scheduled-events.md §2 |
| Lib OMP rewards | the [position][players] factor applies only for positions ≤ 7 and 2–8 players | online-multiplayer.md "OMP rewards" |

Public OMP rooms and Race Selector P2P rooms (joined with 36, negative
event) both use `--min-players` / `--max-players` (no separate selector
size). Invite rooms take the size the host picks.

**So up to 43 needs no build, as far as the code goes:** the lib already
has 43 roster slots and 43 race cars, and MP accepts 43. Nothing in
`onlinemp.dat` sets a player count (it holds car groups and settings;
`matchmaking_min_players` is a minimum). CC's StartMatch has no player
cap of its own.

## 2. What is not known (the real ceiling)

1. **Grid places per track.** Each car starts at grid place slot + 1.
   Whether every track has that many grid spots (road tracks have
   22-car career grids; ovals 43) is **not traced**. A car past a
   track's last spot may start at the origin or in the air, as grid
   place 0 did in the v0.9 test. This is the likely real limit for most
   tracks. **Step 3 (section 4): confirmed that a place with no spot
   starts at the origin; the count per track is still unknown.**
2. **Rooms over 2 have never been confirmed in a test.** Live has run
   with max 10 since some time before 2026-11-25; whether any room above
   2–4 actually raced cleanly is unknown. Tom can check `mp.log` on the
   box for the largest room that reached race start.
3. **HUD.** The in-race position shows only "Nth" (#831), so no
   "of n" to overflow. Not checked: the on-screen leaderboard list, the
   results screen and the loading-screen name list for more than 8–10
   rows.
4. **Phone load.** 43 race cars are always allocated, but drawing and
   simulating 20+ live cars on low-end phones is untested (frame rate,
   heat). AI career grids show the game can draw ~22.
5. **Bandwidth.** Positions (msg 12, 32 bytes) come about 4.5 times a
   second per phone. Per phone download ≈ (n − 1) × 4.5 × ~100 bytes on
   the wire: about 9 KB/s at 20, 19 KB/s at 43 (estimate). Box relay load
   is n × (n − 1) × 4.5 messages a second per room: 1,700/s at 20,
   8,100/s at 43, in one Python thread. Not measured
   (`docs/mp-traffic.md`).
6. **StartMatch liveries.** CC puts all players' liveries in the
   StartMatch reply, capped at 1 MB (`LIVERY_REPLY_MAX`); later rows get
   none. More players means more players without their livery.
7. **Rewards.** Above 8 players the room-size factor is not applied
   (amount not checked). Positions 8+ get no position factor either.

## 3. Options

See section 5 (updated after step 3).

## 4. Step 3: where a car's grid spot comes from (static, 2026-11-25)

### The mechanism (v6.3.0 names, same in the develified lib)

- v6.3.0 `RuleSet_P2PGrid::InitialiseCars(GameMode const*)` (0x102fee8):
  loads the mode's event data (`GetEventDataForMode`), and for each
  player takes its grid position + 1 and walks the event's locations
  (`CustomEventData::GetLocationCount` / `GetLocation`). A location whose
  key **`gridPosition`** equals that number gets the car
  (`Car::SetGridPosition(place, lapOffset - 1)`, world position and
  rotation, `MoveCarToGround`). Key **`lapOffset`** is read from the same
  location. **If no location matches, nothing is done**: the car is never
  placed.
- Event data file: `GetEventDataForMode` builds
  **`gamemodes/<track full name>[_<mode>].evt`** (strings `gamemodes/`,
  `_`, `.evt`; the mode part from a GameMode virtual, not traced).
  Menu examples in the develified lib: `gamemodes/garage.evt`,
  `gamemodes/menu-events.evt`.
- **Develified lib, 0x1020264** (the same rule set): event data from
  0xf05a68 (`GetEventDataForMode`); for each used roster slot
  (`mp+0x128` of them, 0x12e6828) with race car index ≥ 0 (0x12e7e4c)
  and grid place **`+0xac` ≥ 1** (0x10203d8), it walks the locations and
  compares `gridPosition` with `+0xac` (0x10204ac, string 0x47a918). On a
  match: `lapOffset` (0x3ed147), 0xc2e44c(car, place, lapOffset − 1),
  location position and rotation into the car, ground, physics. **No
  match: the slot is skipped and its car stays where it was created**,
  at the origin: the "in the air" car of the v0.9 test (grid place 0,
  online-multiplayer.md "Why: grid places count from 1").

### So the real ceiling per track

**A room can seat at most as many players as the track's OMP `.evt` has
`gridPosition` locations.** MP gives grid place = slot + 1, so in a room
bigger than that, the last players start in the air at the origin. The
lib has no fallback and no check. The count per track is in the track
data on the phone (`.depot/Tracks/…/gamemodes/*.evt`), not in the repo.
Career grids of 22 cars and NASCAR's 43 suggest 22 on most road tracks,
but **this is not checked**.

To get the counts: Tom copies the `gamemodes/*.evt` files of a few
tracks from a phone (`Android/data/com.ea.games.r3_row/files/.depot/`),
and a short reader built on v6.3.0
`CustomEventLocation::CustomEventLocation(Reader&)` counts the
`gridPosition` keys. Or a test: one room per track size, the last
player checks they're on the grid.

### Lists and HUD

- **Loading-screen grid list** (0xa3f480): one row per place from 1 to a
  count at `[global+0xbc]` (not traced), rows made at run time, "Empty"
  for a place no slot has. No fixed row limit found.
- **In-race position:** "Nth" only (#831).
- **Results screen, in-race leaderboard:** not traced. Per-car HUD items
  are made per race car (43), so no small fixed limit is expected.
  Needs a look in game with a full room.

## 4b. Census: grid spots per track (2026-11-25, Tom's go)

Tool `tools/rr3_track_grid.py` v1, table `tables/track-grid-spots.csv`,
doc `docs/track-grid.md`. Source: devel's Mali and Adreno data zips
(identical `.evt` files, now in `game/gamemodes/`).

- **Which file:** P2PMultiplayerMode's evt name (vtable +0x98, 0xb26b1c)
  is NULL, so OMP and Race Selector P2P load **`<layout>.evt`**. `_mp.evt`
  (4 spots on every track) is SplitScreenMode's (`"mp"`, 0x103b514).
- **Spots:** 22 on most road layouts; 24 on nine; 26 Monaco, Singapore;
  28 brazil-circuit, Sebring; 43 Daytona ×3, Indianapolis Speedway,
  Richmond; 44 Bathurst. Smallest: **sebring-johnson 14,
  sebring-school 20**. No gaps or duplicates anywhere.
- **So:** a room of up to **22** fits every OMP rotation track today and
  every race layout except those two. Race Selector P2P rooms know their
  track (the v2 room number), so MP can cap them exactly.
- Not checked: a phone's own `.evt` files (a later EA asset update could
  differ from the July 2026 zips).

## 5. Options (updated)

| | What | Reaches | Cost | Risk |
|---|---|---|---|---|
| **A** | Raise `--max-players` to a safe number for every track (e.g. 12–16 once the smallest track's grid is known; `--max-conns` stays 64 unless several big rooms run at once) | every build and iPhones | box start line (Tom) | phones with too few grid spots if the number is wrong; box CPU at 8,100 relays/s for 43 |
| **B** | MP caps each room by its track's grid size (a table of `gridPosition` counts per track, read from the `.evt` files once); public rooms lock at min(`--max-players`, the track's spots). CC already picks the track from server time; MP must pick the same one, or CC writes the rotation's track next to the room file | every build and iPhones | MP change, a table | MP's idea of the track has to match CC's StartMatch pick |
| **C** | Lib patch: when no `gridPosition` matches, use the last spot moved back by N car lengths (a cave at 0x102039c's skip) | Android builds with the patch only; iPhones and older builds still start in the air | patch, cave, build, test | placing cars outside the track's grid geometry (walls, pit lane) |
| **D** | More than 43 | — | roster, race cars, every 43-slot loop | not realistic |

Recommendation (after the census): **A at 22** for public OMP rooms
(every rotation track has 22+), and **B** for Race Selector P2P rooms,
which MP can cap by the decoded track (14 / 20 on the two small Sebring
layouts) and for ovals or Bathurst if bigger OMP rooms are wanted later. Both are
server-only, so they reach every phone. C is only worth it if some
popular track has a grid much smaller than the others.

## 6. Open

1. `gridPosition` count per track (needs the `.evt` files or a test).
2. Which `_<mode>` suffix OMP's game mode uses (GameMode vfunc +0x44 in
   v6.3.0); the file name follows from it.
3. The largest room in live `mp.log` that reached race start, and how
   it went.
4. Results screen and in-race list with 10+ players (test).
5. Box CPU with one 20-player room (`docs/mp-traffic.md`).

## 7. "Kicked after 14 players" (2026-12-06): no cap, CC refusing StartMatch

Report (Tom, 2026-12-06): Championship test players gathered about 20
people in a custom room; "after 14 join, the rest get kicked off or
denied access". A few matchmaking races also seemed to stop at 14.
Sources: MP v0.55 and CC v7.13 code; read-only commands Tom ran on the
box (`mp.args`, `mp.log`, `cc.log`, `data/rr3-omp-results.jsonl`).
Design follow-up: #1488.

### No 14 cap

- `mp.args`: `--max-players 22 --fill-time 30`.
- Custom rooms take their entry's size (2–43; site rooms 2–22, CC
  `PLAYER_ROOM_SIZE`). Club rounds use min(entry cap, the track's grid
  seats). Only sebring-johnson seats 14 (§4b), and it was not this track
  (track 163).
- Races in `rr3-omp-results.jsonl` by player count, all time: 14 players
  3 times, **16 once, 17 once**. MP's "started with N phone(s)" lines
  (custom rooms only; public rooms log no count when they lock): 11, 12,
  13, **16**.

### What happened

The two test rooms were player rooms from the site (`p-35647-…`, track
163, 8 laps): **12 phones at 17:00 UTC, 16 at 17:11 UTC**.

| step | 17:11 room (16 phones) |
|---|---|
| MP sends msg 8 `LOBBY_START_RACE` (500-byte Data, 16 players) | 17:11:03.098 to one of the dropped phones |
| Phones send StartMatch (10626) to CC | **10 lines in `cc.log`**, all answered, 03.8–06.5 s |
| Phones with no StartMatch | **6, exactly the 6 MP dropped** ("dropped before the launch", #891) |
| One dropped phone's Abort (reason 1, the game's own disconnect) | 17:11:04.181, **1.08 s after msg 8** |
| Their rejoins (39) | 47: "the session has started or ended" |

At 17:00 only 4 of 12 phones' StartMatch reached CC.

The dropped phones' later CC requests were type 68 (StatManager game
session), after their Abort. These requests waited 7–8 s for the
server lock.

CC `slots:` lines on the test day:

| minute (UTC) | phone slots busy (peak) | phone connections refused | lock wait max | lock held max |
|---|---|---|---|---|
| 17:00 | 243 (256 of 256) | 201 | 6.8 s | 1.0 s |
| 17:01 | 225 (256) | 231 | 8.7 s | 0.9 s |
| 17:11 | **256 (256)** | **473** | 9.8 s | 1.6 s |
| 17:12 | 244 (256) | 311 | 7.3 s | 0.8 s |

The same minutes on earlier days peaked at 100–190 slots, 0 refused.
No request held the lock longer than 1.6 s, so this is general
overload (#1413), not one long holder.

### Reading

1. CC refuses a phone connection at accept when all slots are busy
   (`process_request`: `slots.acquire(blocking=False)` fails →
   `shutdown_request`), before the request is read. It logs only the
   1st, 10th, 100th and every 1000th refusal. **A refused StartMatch
   leaves no line** (as in #1008).
2. The phone's match creation then fails, the phone sends Abort, MP
   drops it before the launch, and its rejoin is refused because the
   room has started. Players see a kick, then "denied".
3. Every phone of a room needs its StartMatch through in the same
   second. With a share *p* of connections refused, a room of *n* keeps
   everyone with probability (1 − *p*)^*n*. Big rooms lose players first,
   so it looks like a size limit.

### Not verified

- That the 6 StartMatch were refused at accept. This is inferred from:
  no 10626 line; Abort 1.08 s after msg 8, too fast for the 30 s
  give-up #1008 measured; 473 refusals that minute. A phone-side check
  failing before the request is sent is not ruled out (lib not read for
  this).
- Whether the 16 simultaneous StartMatch requests (each with up to 15
  liveries) add much to the load. Not measured per request.

Options (CC throughput, StartMatch not refused, more slots, rejoin before
launch) are in #1488.

## 8. "Duplicate players" in rooms of 21–22: the phone reads only 512 bytes (2026-12-07)

Question (Tom, via the brief, 2026-12-07): how large a roster message
(msg 6 `LOBBY_SETTINGS` / msg 8 `LOBBY_START_RACE`, built by
`lobby_record()` in `tools/rr3_mp_server.py` v0.55) can the phone read in
full, and what happens past that?

Box logs (2026-12-06/07): a **21-player** public room got a **673-byte**
msg 8 datagram (663-byte payload, flags 0x00400230: name, car, unique id
bit 9, grid bit 22). **19 of 21** phones sent Abort before the launch. A
player's screenshot from a 22-player room (Suzuka GP): the lobby with
names, then "Online matchmaking failed. Duplicate players have been found
in this match." The **16-player** room of §7 got a **500-byte** datagram
(490-byte payload) and parsed fine.

Sources: static reading of the develified lib (Tom's go, 2026-12-07), and
a Python model of the reader fed with the real `lobby_record()` output.
**Nothing tested in game.**

### The limit: a 512-byte receive buffer

| Step | Address | What it does |
|---|---|---|
| Socket read | **0x12e1fb8**: `recvfrom(fd, sp+0x138, 0x200, 0, …)` through the wrapper 0x146c6dc (`len` set at **0x12e1fb0**, `mov w2, #0x200`) | reads at most **512 bytes** of a datagram. Linux discards the rest of a longer UDP datagram, with no error; flags are 0, so the lib can't tell it was cut |
| Stack buffer | function 0x12e1f64, frame `sub sp, sp, #0x340` (**0x12e1f84**) / `add sp, sp, #0x340` (**0x12e214c**) | buffer sp+0x138 … sp+0x338, right below the stack canary (x29−0x10 = sp+0x338): exactly 512 bytes |
| Hand-off | 0x12e2198: `[+0x110]`→vfunc +0x20 (buffer, length, address) | vtable 0x1ed42a0 (`fmRUDP::Internal`), +0x20 = the packet dispatcher **0x1467e34** |
| Data packet | handler 0x1468ce0 | a reliable packet is **acked first** (0x1468ec0), then ordered by sequence; the payload is a heap copy of **length − 10** bytes (0x146913c–0x1469158). No fragment or reassembly logic: the handler only tests flag bit 2 |

The other `recvfrom` caller (0x989a04, also 0x200) is a different socket
(select loop, message types 1–4), not fmRUDP.

So **the phone sees at most 502 bytes of a Data payload**, and the roster
record (from the msg byte on, as `lobby_record()` returns it) must be
**≤ 502 bytes**. The phone acks the cut packet, so MP sees it delivered
and never resends.

### What the reader does past the end

The message stream's reads (u8 0x146300c / 0x1463168, u32 0x1463358,
string 0x146387c, address 0x14635f0) are bounded: past the end they
return false and **leave the destination as it was**. The roster reader
0xbad530 never checks the return value, and its slot loop keeps its
locals between slots:

| Field | Local | Past the end |
|---|---|---|
| used (u8) | sp+0x8c, not reset per slot | keeps the last value read (1): **the slot counts as used** |
| name (bit 4) | x29−0x98, first byte zeroed per slot | `""` |
| `+0x88` (u8) | sp+0x88 | last value read |
| address | sp+0x150, fresh per slot | empty; differs from the slot's old address, so the slot is reset (0x12eca64) |
| state (u8) | sp+0x84 | last value read (1, In Lobby): the slot is "used" (`+0x1c4` ≠ 0, 0x12eccd4) |
| car (bit 5), unique id (bit 9), class (bit 11), grid (bit 22) | **one scratch u32, sp+0x30**, for all four | the **last u32 read** (usually the previous slot's grid place) goes into the car, `+0x290` and `+0xac` |

The duplicate check in the match creation **0xf771c0** walks every pair
of the first `mp+0x128` used slots (0x12e6828, "used" = state ≠ 0),
skips empty ones, and fails on any two with the same `+0x290`
(0xf77298–0xf772a4). Every phone gets the same record (only "me"
differs), so every phone fails the same way.

Result, by how many slots the cut reaches:

- **None:** fine.
- **One slot cut:** no duplicate, but that slot is wrong: unique id =
  a stray u32 (e.g. 16), car id = the same stray value (car lookup
  0x992518 with it; not traced), grid place = the previous slot's (two
  cars on one spot), name maybe blank. Not tested.
- **Two or more:** they all share the same stray `+0x290` → **"Duplicate
  players"**, Abort, MP drops the phone. This is the 21/22-player
  failure.

Model check (`lobby_record()` with 21 players, 9-character names: a
641-byte record): slots 0–15 read correctly; slot 16 keeps its name but
gets unique id 16, grid 16; slots 17–20 get name "", unique id 16,
grid 16. Duplicate.

Not explained: why 2 of the 21 phones did not Abort (the model says all
fail alike). They may have left or been dropped another way; not checked.

### How many players fit

Record = 11-byte header + per used slot: 1 used + 1 + name + 1 (`+0x88`)
+ 6 address + 1 state + 4 car + 4 unique id + 4 grid = **22 + name
bytes**; **26 + name** with the class bit 11 (merged-class rooms).
Rule: **11 + Σ (22 + name length) ≤ 502**, i.e. Σ (22 + name) ≤ 491.
(Without the car bit, which MP drops when a player has no car, 4 bytes
less per slot.)

| Name length (every player) | Example | Players, no class bit | With class bit 11 |
|---|---|---|---|
| 5 | "Guest" | 18 | 15 |
| 8 | | 16 | 14 |
| 9 | (typical, the 21-player room averaged ~9) | 15 | 14 |
| 10 | "Racer NNNN" | 15 | 13 |
| 16 | longest leaderboard username | 12 | 11 |
| 24 | MP's cap (`clean_name`) | **10** | **9** |
| 1 | (shortest possible) | 21 | 18 |

So **22 never fits**, whatever the names: 22 slots need 484 + 22 bytes of
names (≥ 1 each) = 506 > 491. The 16-player room (490 bytes) fit; the
17-player race in the results log (§7) fits only if its names averaged
under 7 characters (not checked).

The same limit applies to msg 6 while a room fills (the lobby list), to
custom/site rooms (2–22), Club rounds and invite rooms (2–43): any room
whose roster passes 502 bytes.

### Options

> **Update (2026-12-07, §10):** fmRUDP splits reliable messages into
> 502-byte pieces and the phone joins them again; MP splitting msg 6/8
> (option E) removes the byte limit on every phone. "No fragment or
> reassembly logic" above is wrong (§10).

| | What | Reaches | Cost / risk |
|---|---|---|---|
| **A** | `--max-players` at a safe number: **9** for any names and any room (10 without merged-class rooms); 14–15 if names are known to be ≤ 9 characters | every phone, iPhones | start line only; smaller rooms |
| **B** | MP byte cap: a room locks (and refuses the next join) when the next player's slot would take the record over 502 bytes; same check for custom / invite rooms | every phone | MP change; room size depends on the names in it |
| **C** | MP shortens names only when the roster would pass 502: trim the longest names first until it fits (each ≥ 1 byte). Gives up to 21 players (18 with class bit), at 1–2 characters per name for 20+ | every phone | MP change; unreadable names in big rooms. Combine with B above some size |
| **D** | Lib patch: bigger buffer. Sites **0x12e1f84** `sub sp, sp, #0x340` → e.g. 0xa40, **0x12e1fb0** `mov w2, #0x200` → 0x900, **0x12e214c** `add sp, sp, #0x340` → 0xa40 (buffer at sp+0x138 unchanged, canary stays right after it). 2304 bytes holds 43 slots of 24-character names with the class bit (2161-byte record + 10) | patched Android builds only | build, test; MP can't tell a patched phone from an unpatched one, so B or C is still needed for mixed rooms and iPhones |

`tools/rr3_patch_sites.py find` (2026-12-07): 0x12e1f84, 0x12e1fb0,
0x12e214c and the whole function 0x12e1f64–0x12e21bc are **free**.

A name-less roster (bit 4 off, 21 bytes a slot, up to 23 players) was
considered: the reader then keeps each slot's old name only while the
slot's address stays the same, and that name comes from a msg 6 with the
same limit, so it doesn't help. Not tested.

### Static vs tested

- **Static (lib):** the 512-byte `recvfrom`, the stack frame, the hand-off
  to the fmRUDP dispatcher, the payload = length − 10, the ack before
  parsing, the bounded stream reads, 0xbad530's reused locals, the
  duplicate check.
- **Model:** the slot-by-slot result of a cut record (a Python copy of
  the reader's rules on `lobby_record()` output).
- **Fits the logs:** 500-byte datagram OK, 673-byte datagram → duplicate
  error.
- **Not tested:** a room of exactly one slot over (no duplicate, broken
  slot), the 2 phones of 21 that did not Abort, the send side (the
  phone's own Data writer was not read; phones send small messages), any
  of the options.

## 9. Track 1: leave the car out of the roster? (2026-12-07)

Question (#1112, research plan "20+ players", Tom's go 2026-12-07): if
each phone got the other players' cars from msg 4 (`LOBBY_CAR_CHANGED`)
instead, MP could drop bit 5 (u32 car, 4 bytes a slot) from msg 6/8.
Static reading of the develified lib only. **Nothing tested in game.**

### What the phone does with a msg 4

Handler **0xbafea8** (jump table 0x4beed8 in 0xbafca0, the game-level
messages under 0xbb2d98):

| Step | Address | What |
|---|---|---|
| Gate | 0xbafea8 | only while the phone's MP state (0x12e7824) is **1, In Lobby**; else ignored |
| Read | 0xbafebc, 0xbafec8 | i16 car, i16 paint |
| Slot | 0xbafed4 → 0x12e8428 | the slot whose address = the message's sender address (for a msg 55 relay, the slot address MP puts in it). None → log "LOBBY_CAR_CHANGED: couldn't find player" (0x3d29af), ignored |
| Car | 0xbb0778 → **0x992518**, stored at 0xbb078c | the car object for that id goes to **slot `+0x90`**, the old one is released (0x9926c4) |
| Paint | 0xbb079c | slot `+0xa8` (the field of roster bit 6) |
| Log | 0x4486d2 | "LOBBY_CAR_CHANGED: ID: %d PAINT: %d PLAYER: %s" |

The roster reader 0xbad530 puts bit 5's u32 through the **same lookup
0x992518 into the same `+0x90`** (§8 and `online-multiplayer.md`
"0xbad530 per-slot fields"). So a slot's car is the same object whichever
message set it; the readers of `+0x90` (match creation, grid, loading
list, StartMatch, liveries) don't need tracing for this question: they
can't tell the two apart.

### What it would take on MP's side

- **MP doesn't relay msg 4 today**: `MSG_CAR` is in `SERVER_READS`
  (`rr3_mp_server.py` v0.55, still in v0.56); MP reads the car and keeps no paint.
- A relayed msg 4 only lands when the **receiver is In Lobby** and
  **already has the sender's slot** (a msg 6 with that slot's address came
  first). A phone's own msg 4 often arrives before the others have its
  slot, so MP would have to send each car itself: after the msg 6 that
  adds a slot, a msg 55 (slot address + `04` + i16 car + i16 paint) to
  every phone, and every existing slot's car to the phone that joined.
  MP would also have to keep the paint.
- Then msg 6 and msg 8 can both leave bit 5 out. Not traced: a slot that
  has no car at race start (a phone that missed the msg 4), and whether a
  msg 8 sent at the moment the receiver leaves state 1 races the last
  msg 4.

### What it buys

Rule without bit 5: 11 + Σ (18 + name) ≤ 502; with class bit 11,
Σ (22 + name) ≤ 491.

| Name length (every player) | Today (§8) | Without bit 5 | Without bit 5, class bit |
|---|---|---|---|
| 5 ("Guest") | 18 | 21 | 18 |
| 8 | 16 | 18 | 16 |
| 9 (typical) | 15 | 18 | 15 |
| 10 | 15 | 17 | 15 |
| 16 | 12 | 14 | 12 |
| 24 (MP's cap) | 10 | 11 | 10 |

**Verdict:** possible (static), but it gives ~2–3 players, not 20+ with
readable names, and it costs an MP car relay with its own ordering
risks. §10 removes the byte limit altogether, so **Track 1 is not
proposed.** Kept here in case §10 fails its test.

## 10. Track 2: the receive buffer, and fmRUDP's own message split (2026-12-07)

Question (#1112, same plan): what a bigger receive buffer (option D)
needs, what else caps a message's size downstream, and how MP would tell
a patched phone apart. Static reading of the develified lib (names from
EA's v6.3.0 32-bit lib). **Nothing tested in game.**

### Short answer

**fmRUDP already splits big reliable messages into 502-byte pieces and
joins them back on receive.** The phone does it for its own messages;
MP doesn't. The 512-byte receive buffer is the protocol's design (502
payload + 10 header), not a mistake. If **MP splits msg 6/8 the same
way**, every phone (no build) reads a roster of any size: the byte limit
of §8 goes away, and the room size is decided by grid spots (22 on most
tracks, §4b) and #1488. No lib patch, no patched-phone detection, no IP
fragmentation (every datagram stays ≤ 512 + 28 bytes).

### The phone's sender splits at 502 bytes

`fmRUDP::DataPacket::DataPacket(conn id, u8 flags, u32 seq, data, len)`
= **0x146bafc**, called from the send function at 0x1466d70–0x14670a0:

| Path | Address | What |
|---|---|---|
| Reliable | 0x1466e34–0x1466e88 | loop over the message in pieces of `min(rest, 0x1f6)` = **502 bytes**; flags = **4** (reliable) **+ 1 on the first piece** (`cinc` at 0x1466e50, offset 0) **+ 2 on the last** (`orr #0x2` when offset + 502 ≥ length, 0x1466e54–0x1466e60); one sequence number per piece (`+0x188`) |
| Unreliable | 0x1467080–0x14670a0 | not split: a message over 0x200 bytes is **not sent**; flags 3 |

So the flags byte is: **bit 0 = first piece, bit 1 = last piece, bit 2 =
reliable**. A one-piece reliable message is 0x07, which is why MP
(`OUR_FLAGS = 0x07`) and the phone's messages always show 0x07.

### The receiver joins the pieces

Data handler **0x1468ce0** (from the dispatcher 0x1467e34, packet type 3;
header parsed by 0x146bbb0: u8 type, u32 conn id, u8 flags, u32 seq):

| Step | Address | What |
|---|---|---|
| Unreliable (bit 2 clear) | 0x1468eb0 → 0x146909c | delivered at once, payload = length − 10 (§8). No joining |
| Reliable | 0x1468ec0 | ack first (`DataAck`, 0x146bd14) |
| Old | 0x1468f70–0x1468f7c | seq < next expected (`conn+0x16c`) → dropped (already delivered) |
| Queue | 0x1468f80–0x14691e8 | kept in a map ordered by seq (`+0x170`/`+0x178`); a seq already queued is dropped |
| Walk | 0x1469220–0x1469354 | from the expected seq, over consecutive seqs: a piece **without bit 1** adds its length − 10 and the walk goes on; a gap stops it (wait for more) |
| Last piece (bit 1) | 0x1469360 | expected seq = this seq + 1; a new stream (0x1462e24) gets every queued piece up to this one appended in order (0x1462f24, which grows the buffer in 256-byte steps); the pieces are freed |
| Hand-off | 0x146924c–0x1469310 | one message object (0xb0 bytes: stream at `+0xa8`, seq at `+0xa4`) on the connection's list `+0x40` |
| Parser | 0xbb2664 | `[msg+0xa8]` (the joined stream) straight to 0xbb2d98 → 0xbafca0 → the msg 6/8 readers (0xbad530). No copy into a fixed buffer |

Bit 0 is not checked by the receiver (the walk starts at the expected
seq). §8's "no fragment or reassembly logic" was wrong: §8 read only the
unreliable branch and the one-piece case.

### Nothing else caps a message's size

- **Socket read:** 0x12e1f64 is the only fmRUDP receive function. It is
  called twice from the poll loop at 0x12e1778 / 0x12e179c (two sockets);
  the wrapper 0x146c6dc passes `len` through to `recvfrom` unchanged.
  The other `recvfrom` calls: 0x12e17c4 (1 byte from the wake-up fd
  `+0xfc`), 0x12e5530 (a small wrapper with no callers or pointers found),
  0x989a04 (another socket, §8), 0x1a82b1c (HTTP library), 0x19ac144 /
  0x19ad7c4 (`recv`, not UDP).
- **Copies:** the stream (0x1462e24), the payload copy (0x1469158), the
  join (0x1462f24) and the lag simulator branch of 0x12e1f64 (0x12e20d0,
  only when `+0x128` ≥ 1) all allocate by the actual length.
- **Readers:** the stream reads are bounded (§8); strings are i8 length
  (≤ 127). The slot loop is clamped to 2..43 (`online-multiplayer.md`).

### The frame of 0x12e1f64 (for option D, if it is ever wanted)

| Area | Where (after `sub sp, #0x340`) |
|---|---|
| saved d8, x29/x30, x19–x28 | above the frame: entry sp − 0x60 … entry sp; x29 = entry sp − 0x58 |
| canary | **x29 − 0x10 = sp + 0x338** (the only x29-relative slot) |
| receive buffer | sp + 0x138 … sp + 0x338 (512) |
| sender address (`std::string` + sockaddr_storage) | sp + 0xa0 … sp + 0x138 |
| string temp, q-register copies | sp + 0x8 … sp + 0xa0 |

Every local except the canary is sp-relative and below the buffer, so
§8's option D is exact: `sub/add sp` +N and `len` +N keeps the buffer
ending right at the canary (0xa40 / 0x900: 0x138 + 0x900 = 0xa38 =
0x338 + 0x700). The 12-bit immediate allows up to `sub sp, #0xff0`, i.e.
`len` ≤ 0xeb0 (3760). Not checked: the stack size of the network thread.
**With the split below, option D is not needed**, and the bigger buffer
would only help messages sent in one piece.

### Proposal for MP (option E, for Tom to decide)

MP sends a reliable message longer than 502 bytes as pieces, exactly as
the phone does:

- pieces of 502 bytes (the last one shorter), **consecutive sequence
  numbers, nothing else sent on that connection in between**;
- flags: first **0x05**, middle **0x04**, last **0x06** (one piece stays
  0x07);
- each piece is resent on its own until acked (MP already resends per
  packet); the phone acks every piece.

Then for msg 6 and msg 8 (and anything else MP builds): no byte budget.
Sizes for comparison: 22 players with 24-character names and the class
bit = 1111 bytes = **3 pieces**; 43 players = 2161 bytes = 5 pieces. Each
datagram ≤ 512 bytes (540 with IP/UDP headers), under every path MTU, so
**no IP fragmentation** and no datagram cap to add.

What this changes in #1112:

- **Option B (byte cap)** is in MP v0.56 (#1504, `ROSTER_MAX = 502`,
  `roster_bytes()`, the send-time name trim). With E, the cap would apply
  only to messages MP still sends in one piece: E would either replace
  the cap or raise it (e.g. a `--roster-split` flag that turns the budget
  off for msg 6/8). Then a room's size is `room_max()` (grid seats,
  `--max-players`) again. Until E is tested, B stays as it is.
- **Option D (lib patch)** and "how MP tells a patched phone apart" are
  not needed: E works on every phone, since EA's own code does the
  joining. iPhones: same fmRUDP code expected, not checked (no iOS
  binary read).
- **#1488** (CC refusing StartMatch at race start) still comes first for
  rooms past ~16.

### Smallest test

1. MP with a test option that **splits every msg 6/8, even small ones**
   (e.g. at 64 bytes), and two phones: the lobby shows both names and the
   race starts as usual. If it works, the join works.
2. Then a real big room: 17+ players, or fewer phones with long names
   (24 characters) so the roster passes 502 bytes: no "Duplicate players",
   everyone races.

### Static vs tested

- **Static (lib):** the sender's 502-byte split and the meaning of flag
  bits 0–2; the receiver's seq map, join and hand-off; the hand-off
  of the joined stream to the parser; the other `recvfrom` calls; the
  frame of 0x12e1f64; the msg 4 handler (§9).
- **Not tested:** all of it. Not read: the iOS binary; the network
  thread's stack size; what a race does with a slot that has no car (§9).
