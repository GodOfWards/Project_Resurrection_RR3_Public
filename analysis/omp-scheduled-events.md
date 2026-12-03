# OMP scheduled events: lobby timeout, room size, invites (research, 2026-11-10)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

For the design of a scheduled "mass" OMP event (issue #629) (a room opens at T-10 min,
the race starts at T). Static reading of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) with `llvm-objdump`, plus
`rr3_mp_server.py` v0.29 and `rr3_cc_server.py` v5.82. **Nothing here
was tested in game.** Background: [online-multiplayer.md](online-multiplayer.md).

## 1. The client's lobby timeout

OMP state `omp+0x4cc` (`omp = [GOT 0x1f6dac0]`), timer `omp+0x6a0` (ms).
Frame update **0xf7c254**(omp, dt ms):

| State | Meaning (from online-multiplayer.md and this read) | Timer |
|---|---|---|
| 2 | matchmaking starting (set at 0xf76c40, timer reset 0xf76c44) | **30 s fixed** (`0x7530` at 0xf7c298): state 7, analytics `MATCH_CONNECTION_TIMEOUT` (0x4200b9) |
| 1 | in matchmaking, waiting for `LOBBY_START_RACE` (set at 0xf7a8c4, timer reset 0xf7a8cc; only when the "dedicated servers" byte `0x1f81594` is set) | **`omp+0x6c4`**, see below |
| 3 | StartMatch sent (0xf77a0c / 0xf7d0f4, timer reset) | **30 s fixed**, same branch as state 2 |

State 1 (0xf7c4b0..0xf7c4e8): while `0x1f81594` is set, `+0x6a0 += dt`;
when `+0x6c4 >= 1` and `+0x6a0 >= +0x6c4` → state 7 and analytics
`MATCHMAKING_TIMEOUT` (0x4283fb). **`+0x6c4 = 0` means no timeout.**

`+0x6c4` is set at OMP manager start (0xf7262c to 0, then 0xf72958..0xf729c8):
the **server variable `OMP_MatchmakingTimeoutMS`** (0x3d4602), read with the
int getter 0x9a2530 (`ServerVariableService::GetString` + `atoi`, default
"0"). A negative value logs `Invalid matchmaking timeout defined by server
variable OMP_MatchmakingTimeoutMS - specifying no timeout` (0x441c35) and
is set to 0.

**Consequences**
- With no server variable the phone waits **forever** in state 1. That fits
  the one measured wait (17 s, Tom cancelled; online-multiplayer.md "Test of
  v0.3") and the live `--fill-time 30`.
- `rr3_cc_server.py` does not answer 10712 (server variables), so a phone
  uses its saved `vars.dat`. **A phone that once synced with EA may have an
  EA value cached**; which value, if any, is unknown. Check on a phone:
  debug menu `server_variables` window (community-screen.md, ServerVariableService).
- The timer counts from the state-1 entry, i.e. from Race Now, not from
  the room's lock. A 10-minute event lobby needs either no variable or one
  above 600000.
- After the roster (state 3), StartMatch must answer within 30 s. With
  many rooms starting at once that's CC's StartMatch load at T.

## 2. How many players per room

- **Lobby record:** slot count clamped to **2..43** (`mp+0x12c`; MP's
  `ROOM_MAX = 43`). Race cars: `game+0x5508`, **43** of 0xaa0 bytes. The
  grid lookup 0x1002034..0x1002078 walks slots up to 43 (`0x2b`).
- **Rewards:** R$ / fame use a table [position][players-1] only for
  **position ≤ 7 and 2-8 players** (online-multiplayer.md "OMP rewards").
  A 9+ room pays without that factor (amount not checked). Suggests EA's
  rooms were ≤ 8.
- **Grid places per track:** the race puts each car on grid place
  slot + 1. Whether every track has that many grid spots (road tracks with
  22-car career grids, ovals with 43) is **not traced**. A car past a
  track's last spot may start in the air, as with place 0 (v0.9).
- **Tested so far:** 2 phones per room. 3+ never confirmed; live rooms on
  the box may have had more (check `mp.log`).
- **MP caps:** `--max-conns` 64 connections per port, `--max-per-ip` 4.
  An event with 40+ phones needs `--max-conns` raised. Relay load per room
  is about n × (n-1) × 4.5 messages/s (8 phones ≈ 250/s); no box numbers yet
  (docs/mp-traffic.md).

## 3. Public rooms and the rotating event id

A phone's 36 `JOIN_PUBLIC_ROOM` carries the OMP event id of the current
300 s slot (5000, 5001, …). MP keeps one room per (kind, event, league) and
merges only ±1 (v0.19). **Over a 10-min lobby, phones joining at different
times carry 2-3 different event ids**, and leagues split them too. An
event mode must pool by time window, not by event id. Track and laps come
from CC's StartMatch by server time (or a room file, as for selector rooms,
CC v5.60), not from the event id.

## 4. Invites and non-friends

- The game's invite popup comes from the `rr3://MultiplayerInvite/<host>:<port>:<room>:<key>:<event>:<n>`
  link (0xf78c4c, 0xf790ac). The link carries **no host member id**; the
  lib checks no friendship (gates are online/screen state,
  online-multiplayer.md "From the link to the popup").
- The friends check is **ours only**: CC `OmpInvites.add(..., friends_ok)`
  keeps a 10455 only between PRR friends, and MP admits a 39 only for
  members in `--invites` (without that file the pass key alone admits).
- The 10748 "invite" is our own news popup (type 2, title + text), not the
  game's invite popup. It can go to any member CC chooses.
- So an **event room joinable by link** is server-only: MP makes the room
  itself (no host 48), CC publishes the link on the site and in a popup.
  Joining from the site uses the tested intent:// path (Chrome, #492 for
  the game's browser). The phone joins with no car; MP v0.27 waits for its
  car.

## 5. Telling players

- **10748 news popup** (CC v5.56 mechanism): one item per member, shown once
  at main-menu load. Reaches players who start the game in the window.
- **Site:** Results page Live box (CC v5.68/v5.71) already shows lobby
  rooms from MP's status file.
- **10536 schedule** is re-synced about every 20 min or at game start
  (docs/multiplayer.md "Live box", #477). A class or track for the event
  needs #477-style specials, with the window edge sent so phones re-sync.
- **Discord:** by hand.

## Not traced

- What sets state 1 (0xf7a86c has no direct caller; a listener or
  function pointer).
- Whether `OMP_MatchmakingTimeoutMS` is in EA's cached `vars.dat`.
- Grid spot count per track; 9+ player payout.
- What a phone does when the app goes to the background during a long lobby
  (MP forgets a phone after 30 s without a datagram).
