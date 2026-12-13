# Clubs and championships

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Details: [details/clubs-details.md](details/clubs-details.md). Spec: issue
#1269 (design 2026-11-30, system design points 1-9). Built on
[custom rooms](custom-rooms.md). Server and site only: no lib change, no
build. v1 on the box since 2026-12-01 (CC v6.90, MP v0.53); v1.1 (CC v6.93) not deployed. Untested in game.

## What it is

Players run their own championships on the PRR site, in three levels (as
iRacing's League > Season > Session):

- **Club:** a group of members run by a host (its owner) and the co-admins
  the owner names. Listed on the Clubs page, or unlisted (by link).
  Players join by request (an admin approves) or by invite.
- **Championship:** a season inside a club: a car group, a points system,
  an entry list and a calendar. "Next season" copies its settings.
- **Round:** one scheduled race. At its time it is a private custom room
  for the championship's entrants, joined in the game from
  **Online Multiplayer > ROOMS > JOIN**.

Standings and results are public on the site (no login). Drivers get
popups in the game and can subscribe to a championship's calendar feed.

## Who does what

| Role | Can |
|---|---|
| Anyone | see listed clubs, championships, standings, results; unlisted clubs by their link |
| Member (logged in) | ask to join a club, accept an invite, leave; register for or withdraw from a championship of their club |
| Club admin | approve or decline requests, invite and remove members (not admins); create and edit championships (5 running at most) and rounds; penalties and results until 7 days after the last round |
| Club owner | all of the above; name or remove admins; delete the club; transfer it to another host |
| Host | create clubs (3 owned at most) |
| Staff (`--lb-admins`) | grant or remove the host role; freeze, restore (30 days), rename and delete clubs and championships; change results after the lock |

Hosts apply in our Discord; staff grant the role from the Admin tab.

## Rounds

- **Set up:** a date and time in UTC (the site shows the local time too),
  1 hour to 90 days ahead; a track (any track the game's schedule accepts,
  listed by circuit, course and time of day, e.g. "Bathurst (night)", with
  its grid seats: `tables/track-names.csv`; two ids are left out, see
  details §3a);
  1-99 laps; the room opens 15, 30 or 60 minutes before; car contact on or
  off. The car group is the championship's.
- **Checks:** at most 7 rounds per club per week (Monday to Sunday UTC);
  at most 3 club rounds racing at the same time on the server; two rounds
  of one club can't overlap when they share a driver; a track with fewer
  grid spots than the championship's entrants is refused.
- **24 hours before:** the round shows in its entrants' ROOMS tab.
- **Room open:** the entry list freezes. Drivers on a build older than
  b62 (or an iPhone build without our groups and contact) and blocked
  members are left out and get a popup saying why. The round needs half
  the entry list + 1 drivers at the start, else it is "not held".
- **The start:** the room starts at its time with the drivers who have a
  car. No overflow room: a full room refuses the next join.
- **One reschedule:** a change in the last 24 h, a cancel, or a new date
  after "not held" uses the round's one reschedule. After that the round
  can only be dropped.
- **Starting grid (`rr3_clubs.py` v1.11, #1269 decision 20):** the
  championship sets a default and each round can change it until its room
  opens (a grid change is not a reschedule):
  - **standings** (the default): the championship leader starts first;
    drivers with no result yet start behind, in a random draw (so round 1
    is a draw);
  - **reverse standings, top N:** the top N of the standings start in
    reverse order (N = 0: all of them), the rest in standings order;
  - **manual:** the admins put the entrants in order on the dashboard;
    entrants not in the list follow in standings order;
  - **random:** a draw when the room opens.
  The grid is fixed when the room opens (left-out drivers aren't on it),
  shown on the round page and logged; MP seats the phones in that order at
  the start (`rr3_mp_server.py` v0.72). A driver who doesn't join leaves no
  gap. Untested in game.
- **Practice and Qualy (optional, `rr3_clubs.py` v1.7, #1524):** the round
  editor's Practice (0 or 10-120 min), Qualy (0 or 5-60 min), gap before
  the race (3-15 min, default 5) and laps per run. The round's start stays
  the race start; the phases come before it, and "Room opens" is not used.
  The entrants are the session's registered drivers (no second sign-up);
  the entry list freezes when the race room opens (the end of the last
  phase), and the grid is the Qualy order, then the round's grid mode for
  drivers with no qualy time (v1.11; before: the online rating). The
  round page links the session page (times, grid). Each entrant picks
  their car for the round on the session page, until the first phase
  opens (v1.9, #1524 decision 24); MP lets in only that car. Details:
  [sessions.md](sessions.md). Untested in game; runs need a build with
  `omp-session@v1`.

## Car groups

A championship races one car group, chosen from the **usable groups**:
`PRR_` groups in the current asset set (`--omp-data`) that have
**shipped**: a ship date in `tables/omp-group-shipped.csv` and at least
one asset update with it offered since; and **balanced EA groups**
(v1.6, Tom 2026-12-08): an EA (non-`PRR_`) group in the asset set whose
stock PR spread is at most 0.5 (`tables/car-pr.csv`), the rule the
weekly OMP rotation uses for EA groups (#1024). EA groups are in every
phone's own `onlinemp.dat`, so they need no ship date. An EA group over
0.5 (or with a car that has no stock PR) is refused with the spread in
the reason, and isn't listed. First use: the 2024 F1 cars
(`OMP_V1310_TOURNAMENT_006`, 11 cars, spread 0.40). v1.4-v1.5 used no EA
group at all.

**Group names:** the site and the game's ROOMS list show a readable name:
`PRR_` groups lose the prefix (`PRR_F1_2020` is "F1 2020"); EA groups
take theirs from a small table in `rr3_clubs.py` (`GROUP_NAMES`:
`OMP_V1310_TOURNAMENT_006` is "F1 2024", plus the EA GT4, GT3 and GTE
groups of the first schedule), else from their cars when they all share
a make ("2023 Porsche"), else the key with spaces.

**No uptake check** (v1.5, Tom 2026-12-07): a usable group is usable by
everyone. A new asset list can't be declined: the game holds every phone
on the asset download screen until it has the files, so a shipped group
is on every phone that can reach online. Registering, an admin adding an
entrant, the round's window and room open don't look at who has loaded
the update. v1.3 (decision 19, 2026-12-03) checked each entrant's phone
("Your game hasn't loaded the data update with this championship's cars
yet", "loaded by X of Y club members", left out at room open). The
global check (every recent racer has it) is still worked out and shown
to staff as information. Gap (untested): a phone already in game when the
list shipped may only be held at its next start, so a new group is first
raced at least a day after its list ships (procedure, not code).
**No staff approval** (v1.4, Tom 2026-12-07): every group is tested on
the lap-time bench (#1433, #1435), so a shipped `PRR_` group is usable
whatever its stock PR spread (EA groups: the 0.5 rule above, v1.6). The spread is a reference only: groups
within 0.5 are tight, and a wider one (`PRR_LMDH` at 1.18, the GT3 class
`PRR_GT3_2018_22` at 1.65) says so in its reason ("wider than the 0.5
reference"). v1.0-v1.3 needed staff approval for a wider group and for
EA groups. The site lists the groups that aren't ready yet greyed out,
with the reason. During
a round's window (10 minutes before the room opens until the start), the
server gives each entrant the group in all three league lists, so car
select shows it whatever league they picked. The round pays like the
league whose stock PR band the group falls in (C up to 50, B up to 80, A
above). The group is fixed once the first round is held.

## Results and standings

- The race settles when every phone reported, else 10 minutes after the
  first finisher (if nobody finishes: the round's estimated length + 30
  min).
- **Classification:** finishers by time; cars still running by laps
  completed (from the server's lap rows), scored for their place; DNF
  (quit or disconnected) and DNS (didn't start, or left out): no points.
  The game ends the race of the last car still racing 30 seconds after it
  is the only one left; such a car is classified as running ("cut off 30 s
  after the leader"), not DNF (clubs v1.10, CC v7.44).
- **Points:** full grid (P1 = the number of starters, -1 per place; the
  default), F1 (25-18-15-12-10-8-6-4-2-1) or custom (up to 22 values),
  with an optional +1 for the fastest lap.
- **Drop rounds:** from a chosen round on, each driver's worst N rounds
  don't count; a disqualification is never dropped.
- **Ties:** more wins, then more 2nds, ...; then the better result in the
  latest round.
- **Penalties:** time (added to a finisher's time), disqualification, or a
  result set by hand (a phone that never reported). Every change shows on
  the round page with who made it.

## In the game

- **Popups:** a reminder from 24 h before the start (until an hour before
  the room opens) and "Round N is open" while the room is open (not to a
  driver already in it), each once; change notices once: rescheduled,
  cancelled, left out for an old build, join request approved. Penalties
  and results are on the site only.
- **ROOMS tab:** a club round is listed above public rooms once its room
  is open.

## On the site

The **Clubs** tab: your next round, your clubs, invites and requests, the
host's Create a club, and the listed clubs with a search box. Club,
championship (standings, calendar, penalties, the `.ics` feed) and round
pages are public; the round page lists the starting grid once the room
opens. The club admin dashboard holds members and requests,
championships, rounds (with each round's grid: mode, top N, manual order),
results and penalties, and the club's settings.
The Admin tab adds hosts, the car groups' state and the staff club tools.
Club round replays are kept 90 days (other races 14; `rr3_mp_server.py`
v0.60, #1565). Like every custom room's race, a club round's replay is
unlisted: it opens from the round's race result (`"private": true` in
its file since MP v0.59).

## Status

| Part | State |
|---|---|
| Clubs, championships, rounds, checks, standings, popups, `.ics`, API | `rr3_clubs.py` v1.0, `rr3_cc_server.py` v6.89, deployed 2026-12-01 (CC v6.90 on the box), untested in game |
| Track names by circuit, per-group car readiness, greyed groups on the site | `rr3_clubs.py` v1.1, `rr3_cc_server.py` v6.93, not deployed, untested in game |
| Car groups checked per entrant (register, admin add, the window, room open), "loaded by X of Y club members", "needs the data update" | `rr3_clubs.py` v1.3, `rr3_cc_server.py` v7.10, site form, not deployed, untested in game |
| No staff approval of car groups: shipped `PRR_` groups usable whatever their spread (a reference only), EA groups not used, `admin/groups` gone | `rr3_clubs.py` v1.4, `rr3_cc_server.py` v7.16, site Admin tab, not deployed, untested in game |
| No per-entrant uptake check: a shipped `PRR_` group is usable by everyone; no "needs the data update", no "loaded by X of Y", nobody left out for it | `rr3_clubs.py` v1.5, `rr3_cc_server.py` v7.18, site form, not deployed, untested in game |
| Balanced EA groups usable (stock PR spread at most 0.5, no ship date), readable group names (`F1 2024`) | `rr3_clubs.py` v1.6, `rr3_cc_server.py` v7.20, site form, not deployed, untested in game |
| Optional Practice and Qualy per round: entry opens with the first phase, freeze and grid at the race room open, Qualy times ([sessions.md](sessions.md), #1524) | `rr3_clubs.py` v1.7, `rr3_cc_server.py` v7.29, `rr3_mp_server.py` v0.62, `rr3_custom_rooms.py` v1.7, site round editor, not deployed, untested in game |
| Admin tab: the car groups' global "on every phone" verdict removed (nothing used it since v1.5) | `rr3_clubs.py` v1.8, site Admin tab, not deployed |
| Starting grid: championship default and per-round mode (standings, reverse top N, manual, random), frozen at room open, seated by MP; qualy rounds order untimed drivers by it | `rr3_clubs.py` v1.11, `rr3_cc_server.py` v7.45, `rr3_mp_server.py` v0.72, `rr3_sessions.py` v1.3, site dashboard and round page, not deployed, untested in game |
| Club rounds file, no overflow, replays and lap rows for club rounds | `rr3_mp_server.py` v0.52, `rr3_custom_rooms.py` v1.5, deployed 2026-12-01 (MP v0.53 on the box), untested in game |
| Clubs tab and pages, Admin tab additions | `prr_site/index.html`, live since 2026-12-01 (`changelog.d/2026-12-01-site-clubs-rooms-tab.md`); the v1.1 form (tracks by circuit, greyed groups) not deployed |

**Untested assumptions** (from #1269): every phone that goes online has the newest asset list's groups (the game holds it on the download screen; v1.5); a phone in game when a list ships is held at its next start at the latest; the forced schedule sync at ROOMS >
JOIN makes car select show the group served in all three league lists; a
popup's "starts in 5 h 20 min" is worked out at the sync; private room rows
show in the ROOMS tab for members; every race layout works in a room; 22
phones in one room work; laps over 20 (the Richmond lap test, after #1284);
the start positions follow the grid with many phones (slot = grid place was
seen with few phones, 2026-10-22).
