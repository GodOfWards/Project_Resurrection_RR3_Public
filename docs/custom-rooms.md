# Custom rooms and scheduled sessions

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Details: [details/custom-rooms-details.md](details/custom-rooms-details.md).
Spec: issue #1109 (option A). Research: `analysis/custom-rooms.md`.

## What it is

An admin sets up online races in a file on the server: a name, a track,
laps, a class, a size, and either a start time (a **scheduled session**)
or "when full". From the entry's `open` time, the server holds a room for
it. Players join it in game, like a friend invite: the room pops up at
game start (VIEW CONTENT → the game's invite popup → CONFIRM), they pick
a car of the room's class and wait in the lobby. At the start time the
race starts on the room's track.

Server side only. The in-game join needs build **b62** or later
(`rrtv-link@v2` and `omp-league@v3`); older builds join from the PRR
site's **Rooms** card with Join via Chrome, iPhones with the plain
`rr3://` link. Only admins make rooms (v1).

## How it works

1. The admin edits `data/rr3-custom-rooms.json` on the box
   (example: `tools/rr3-custom-rooms.example.json`). Both servers read it
   again when it changes; a bad entry is logged and skipped.
2. **MP** (`rr3_mp_server.py` v0.43) opens one keyed room per entry at
   `open`, like an invite room with no host. It writes every room to
   `data/rr3-custom-rooms-live.json` for CC.
3. **CC** (`rr3_cc_server.py` v6.60):
   - lists the public entries on `GET /prr/api/rooms` (no login), with the
     `rr3://MultiplayerInvite/…` join link while the room is open;
   - sends the room as an invite-style popup at game start, between `open`
     and `start` (CC v6.64): to everyone for an entry with a `notice`
     (a private entry only to its `members`), and to each player who
     tapped Join on the site; again at each start until the player is in
     the room. Title: the room's name; text: track, laps, start time, the
     notice and how to join. A b62+ phone gets the room's `rr3://` link,
     so VIEW CONTENT opens the game's invite popup; older builds get the
     site's way (Join via Chrome, "build b62 or later joins in game");
   - writes the car ids of the entry league's group this week to
     `data/rr3-custom-rooms-cars.json`, so MP can check each lobby car;
   - answers the room's StartMatch with its track and laps, and stores the
     race tagged with the room, unrated unless the entry says `rated`.
4. **The site** (`tools/prr_site/index.html`) shows a Rooms card with a
   countdown and players per room. **Join** depends on the logged-in
   player's latest build (CC v6.64, `GET /prr/api/me/rooms`):
   - **b62 or later:** Join queues the room's popup for them
     (`POST /prr/api/me/rooms/join`) and the card says "Open or restart
     RR3 to join". Nothing opens Chrome.
   - **No restart (CC v6.67, b62 with `news-poll@v1`):** in the game's
     browser, a successful Join closes the browser (`close://`). The game
     then asks for its news again and the room's popup shows at once,
     on the OMP screen too. The card says "Close this page: the room pops
     up in the game".
   - **Older Android builds** (and logged out): Join via Chrome, as the
     Invites card, with a line saying b62 joins in game.
   - **iPhones:** the plain `rr3://` link.

   `#rooms` shows the card alone, for a `/rooms` page and the ROOMS tab.
   The ROOMS tab opens it logged in: `prr-login@v5` adds `&next=rooms`,
   and CC v6.67 sends a login with it to `/prr/#rooms`.
5. **Race Now joins (MP v0.44, CC v6.68; #1109 D3):** an entry with
   `"race_now": true` (public entries only) also takes plain **Race Now**
   taps. Between `open` and `start`, MP seats a Race Now join from a
   player whose OMP league is the entry's `league` in the entry's room
   (overflow as for link joins). No link, no browser, no restart, every
   build, iPhones included. CC's StartMatch gives the room's track, laps
   and contact as for link joins. `/prr/api/rooms` marks the entry
   `race_now` and the Rooms card says "Or just tap Race Now … if your
   league is …".

## Repeating rooms (`rr3_custom_rooms.py` v1.2, MP v0.47, CC v6.76; issue #1218)

One entry can open a room again and again, all day. Untested in game.
Needs `rr3_custom_rooms.py` v1.4 or later: with v1.2–v1.3 a repeating
entry stopped MP's timers (no OMP room locked or started) and CC's timer
thread an hour after its first start (#1238).

```json
{"id": "nascar", "name": "NASCAR ovals",
 "open": "2026-12-08T00:15:00Z", "start": "2026-12-08T00:20:00Z", "every": 1200,
 "races": [{"track": 92, "laps": 8}, {"track": 31, "laps": 8}, {"track": 87, "laps": 16}],
 "league": 1, "size": 22, "min_players": 2, "contact": true}
```

- **`every`** (seconds, 300 to 86400): a race starts at `start`, then
  every `every` seconds. Each room opens `start − open` before its start
  (here 5 minutes; at most `every`).
- **`races`** replaces `track` and `laps`: the list is used in turn, one
  per start (here Daytona Speedway 8 laps, Indianapolis Speedway 8,
  Richmond 16, then Daytona again). Without `races` every start uses the
  entry's `track` and `laps`.
- **`until`** (optional UTC time): the last start. Without it the entry
  runs until it is taken out of the file.
- **No `notice`:** a popup per start would be spam, so a repeating entry
  with a notice is refused. Players find the rooms in the ROOMS tab and
  on the site's Rooms card, which list the open room and the next two
  starts.
- Every start is an ordinary room with the id `<id>-<MMDDHHMM>` (the
  start, UTC): the same joins, car check, overflow, start, and close
  below `min_players` as any other room. Results name the room.
- **Cars are the entry league's group of the week,** as for every room.
  A room for every player therefore uses League C (`"league": 1`, which
  everyone has) in a week whose League C group is the wanted one: the
  entry above is for a week where League C races the NASCAR group. In any
  other week it would race that week's League C cars. A room with its own
  car group is not possible without a lib change: car select shows the
  lists of the phone's last schedule sync
  (`analysis/custom-rooms.md` §7).

## Player rooms (`rr3_cc_server.py` v6.78, `rr3_mp_server.py` v0.49, `rr3_custom_rooms.py` v1.3; issue #1227)

Players make their own rooms on the PRR site's Rooms page, from the game's
browser (ROOMS tab › OPEN SITE) or any browser. Untested in game.

- **Who:** logged in, on Android build b62 or later. One room waiting for
  players per player; 30 player rooms open at once; 10 a day per player.
- **The form:** a league they have unlocked (League C first), one of that
  league's three tracks this week, laps 1 to 20, 2 to 22 players, and a
  start: "when the room is full" or in 5 to 120 minutes. Public, or
  private for the PRR friends they tick.
- **The room:** named "<username>'s room", always unrated, car contact as
  the week says. It opens at once, and the creator's own join popup is
  queued as with the site's Join: closing the game's browser shows it on
  news-poll builds, otherwise the next game start.
- **Only players of the room's league can race in it**, as for every room:
  car select shows a player their own league's cars.
- **Private rooms** are not listed on the site or in anyone else's ROOMS
  tab. The friends see them on the Rooms page (logged in) and in their
  ROOMS tab, and can join them.
- **Ending a room:** the creator's **Close room** (before it starts); by
  itself, as admin rooms (a "when full" room 15 minutes after opening if
  it isn't full; a timed room at its start with fewer than 2 players); an
  admin's **Delete (admin)** on the Rooms page, any time. A started race
  always runs to the end. After that the creator can make another room.
- **Files:** CC writes `data/rr3-custom-rooms-players.json`
  (`--custom-rooms-players`); MP reads it with the admin file. An admin
  entry wins over a player entry with the same id. Ended player rooms
  leave the file an hour after they end.

## Club rounds (`rr3_custom_rooms.py` v1.5, MP v0.52, CC v6.89; issue #1269)

Club championship rounds are custom rooms too: CC writes each round to a
third file, `data/rr3-custom-rooms-clubs.json` (`--custom-rooms-clubs`),
from 24 h before its start; MP reads it with the other two. Three new
entry keys, for every file: `cars` (the room's own car group instead of
the league's of the week), `round` (`{club, champ, round}`: CC files the
result under that round) and `overflow` (default true; false: a full room
refuses the next join). Club rooms get replays and lap rows, and stay in
the live file until CC settled the round. See [clubs.md](clubs.md).

## Tested in game (2026-11-29, b62)

After CC v6.77 to v6.80 and MP v0.48 to v0.50: **ROOMS › JOIN › CONFIRM,
car, GO** works. A lone player waits on the matchmaking screen; with two
phones (members 1000 and 1001) a private room of size 2 filled, MP sent
the roster and the race started on the room's track and laps (Daytona
Speedway, 8 laps), and both phones reported their result. Known gaps:

- **Room popups (VIEW CONTENT) do nothing on b62**: the link arrives while
  the popup is still open, and the game drops a join link while a popup
  shows. The site's Join for b62 builds relies on that popup, so on b62 the
  ROOMS tab is the way in. Not fixed.
- **A join link that opens car select from the main menu** (adb) crashed
  the game once in the graphics driver (`analysis/custom-rooms.md` §11).
  The ROOMS tab didn't crash.
- **Another league's room** needs the player to pick that league on the
  card first (about 15 s) unless CC switches it (site Join, private
  rooms); #1233 proposes a ROOMS-panel change.
- Player-created rooms (CC v6.78) were not tested in game; the site form
  needs the new dashboard page.

## Rules

- **Join:** the link's room id and pass key. A private entry with a
  `members` list admits only those members. The player's league is not
  checked; their car is.
- **Car:** a lobby car outside the room's class gets 47 (the game shows
  a failed join). Car select shows the league the server last gave the
  phone. Since CC v6.80 the server gives a player the room's league after
  their site Join, for private rooms that list them, and while they are in
  the room. From the in-game ROOMS tab it can't know the room in advance:
  the row then says "pick C League first", and the player taps the C row
  on the Online Multiplayer card before JOIN.
- **Full room:** the next player goes to an overflow room of the same
  entry (same link, a new room inside MP).
- **With `start`:** at that time each room with `min_players` or more
  phones with a car races. A phone still without a car is sent 47 first.
  A room with fewer closes (47).
- **Without `start`:** a room races when it is full and every car is
  picked. Rooms not full 15 min (`--private-ttl`) after `open` close.
- **Race Now (`race_now` entries):** only joins of the entry's league
  are pooled, so car select already shows the room's class; players of
  other leagues get normal public rooms. Selector joins are never pooled.
  The event id a Race Now join carries rotates every 300 s; MP doesn't
  compare it, so phones with different event ids share one room (the
  roster carries no event, and CC finds the room by its members). The
  car check is the same: a car outside the class gets 47. Outside the
  window, and with no `race_now` entry open, Race Now is unchanged. With
  two `race_now` entries of one league open at once, the first in the
  file takes the joins. There is no "any league" option: the car check
  would refuse other leagues' cars anyway.
- **Kept apart:** custom rooms are not in the Race Now pool (except
  `race_now` entries' own joins, above), the status
  counts (a separate `custom` count), the lap times file or the replays.
- **Results:** like an invite race (private, unrated) unless `rated`; a
  public entry's races show the room's name on the results pages.

## Status

| Part | State |
|---|---|
| Admin file, MP rooms, live file, car check, overflow, start and close | MP v0.43, not deployed, untested in game |
| StartMatch, unrated results, `/prr/api/rooms`, notice popup, cars file | CC v6.60, not deployed, untested in game |
| In-game join: per-build popup link, re-offers, site Join queues the popup | CC v6.64, not deployed, untested in game (needs b62) |
| No restart: room and invite popups first, a 120 s hold on re-offers, Join closes the browser, login `next=rooms` | CC v6.67, not deployed, untested in game (needs b62 with `news-poll@v1` and `prr-login@v5`) |
| Race Now joins `race_now` entries (league, window, overflow, cars; counted `custom`); API flag | MP v0.44, CC v6.68, `rr3_custom_rooms.py` v1.1, not deployed, untested in game |
| Player rooms: create, close, private, admin delete, site form | CC v6.78, MP v0.49, `rr3_custom_rooms.py` v1.3, `prr_site/index.html`, not deployed, untested in game |
| Repeating entries (`every`, `races`, `until`) | `rr3_custom_rooms.py` v1.2, MP v0.47, CC v6.76, deployed 2026-11-28, broke on the box an hour after the first start (#1238; entry taken out 2026-11-30 00:13 UTC) |
| Repeating entries with the servers' float clock | `rr3_custom_rooms.py` v1.4 (#1238), not deployed |
| Rooms card and `#rooms` page | `prr_site/index.html`, not deployed |
| Club rounds: third file, `cars`, `round`, `overflow` (#1269) | `rr3_custom_rooms.py` v1.5, MP v0.52, CC v6.89, not deployed, untested in game ([clubs.md](clubs.md)) |
| ROOMS tab on the OMP screen (opens the site) | `omp-leaguecard@v8` + data v10/v11, in b62 |
| ROOMS tab's native room list: up to 5 rooms, JOIN → the game's invite popup, OPEN SITE | lib `omp-leaguecard@v9` + data v12 + CC v6.70 `--omp-rooms-build`, not built, untested in game ([omp-league-card.md](omp-league-card.md)) |

**Untested assumptions** (in-game checks in #259 after the deploy):
a room made by MP with no host 48 works for phones joining by link;
phones wait in the lobby until `start` (no cached
`OMP_MatchmakingTimeoutMS`); 3–8 phones per room work; iPhones join from
a plain `rr3://` link; on b62, a room popup's VIEW CONTENT opens the
game's invite popup and car select shows the room league's cars without
a restart; Race Now phones (state 1) wait in a `race_now` room until
`start` as link-joined phones do.
