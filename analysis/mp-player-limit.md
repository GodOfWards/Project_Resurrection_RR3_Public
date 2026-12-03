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
| **MP server, live** | **10** (`--max-players 10 --fill-time 30`) | start line in `docs/server-box.md` |
| MP server, hard | 43 (`ROOM_MAX`); flags above it are refused at start | `rr3_mp_server.py` |
| MP private (invite) rooms | the phone's 48 `size`, 2..43 | `make_private()` |
| CC invites | 42 invitees + host (`ROOM_INVITES_MAX`) | `rr3_cc_server.py` |
| MP connections | 64 per port (`--max-conns`), 4 per IP (`--max-per-ip`) | `rr3_mp_server.py` |
| Lib lobby roster (msg 6) | slot count clamped to **2..43** (`mp+0x12c`) | online-multiplayer.md, record table |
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
