# OMP league from the server (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Online Multiplayer (OMP) still has EA's three leagues inside the game:
each league has its own car list, lap count, pay rate and player counter.
EA removed the screen to pick one in August 2018, and 14.0.1 always plays
league 1 ([analysis/omp-card-leagues.md](../analysis/omp-card-leagues.md)).
Our server decides each player's league (C, B or A League, #264).

`tools/rr3_omp_league.py` **v3** (`omp-league@v3`; v2 or v1 with
`--version 2` / `--version 1`; issues #961, #1109) makes the game use the
server's league:

- **Race Now takes the league from the server.** The schedule the server
  sends (message 10536) carries the player's league in a field the game
  copies but doesn't use (field 32). Race Now now uses it instead of the
  fixed 1. The game reports it to the server right after (MemberStatus
  10548), as before.
- **One track rotation for every league.** The game works out the current
  track as "league + time", so each league would be on a different track.
  The patch makes every screen use the league-1 rule, the one our server
  uses to start a race. Without it, a B League player could see a
  different current track on the car-select and pit-lane screens than the
  race used.
- **Invites and matchmaking too (v2).** The game picks the car list for
  the host's invite, the invited friend's join and matchmaking from a
  value only Race Now set. So an invite offered the cars of whatever
  league the player's last race left: C's after a Race Selector race.
  v2 makes all of them use the server's league. With the server's
  invite change, a friend who has the host's league unlocked races in it
  (analysis/mp-invites.md section 6). Needs a new build.
- **An invite link syncs first (v3, for b62).** Opening an
  `rr3://MultiplayerInvite` link (a custom room, or a friend's invite from
  the site) shows the CONFIRM popup. The game never fetched the schedule
  there, so car select offered the cars of the phone's last sync (at game
  start, or up to 20 minutes old). v3 asks the server for the schedule
  (10536) when the popup opens, as the debug menu's Force Schedule Sync
  does, so a room's car group or the host's league is in before CONFIRM.
  There's no wait: the reply has to arrive before the player taps CONFIRM
  (normally well under a second). If it doesn't, the multiplayer server
  refuses a wrong car. Older builds and iPhones: restart the game after
  joining on the site.
- **Numbering:** the game counts 1 = A, 2 = B, 3 = C, the reverse of our
  site and server files (1 = C). The server converts.
- **Without the server change** (field 32 = 0, every server before it),
  Race Now plays league 1 as before; only the track rule changes.

Server side: `rr3_cc_server.py` v6.35 sends field 32 (PR #972).
Since `rr3_cc_server.py` v6.88 and `rr3_mp_server.py` v0.51 (#1271) a
public room also refuses a car that isn't in its league's cars, so a
phone whose own league differs from the server's (a stale car list, a
refused card tap) can't bring an F1 into a C League race
([multiplayer.md](multiplayer.md), "Cars of another league in public
rooms").
Later stages of #961 add the three-row C / B / A card and a picker.

Every changed byte: [details/omp-league-details.md](details/omp-league-details.md).

Not tested in game.
