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
| Staff (`--lb-admins`) | grant or remove the host role; approve car groups; freeze, restore (30 days), rename and delete clubs and championships; change results after the lock |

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
  b62 (or an iPhone build without our groups and contact), drivers whose
  phone hasn't loaded the data update with a `PRR_` car group, and
  blocked members are left out and get a popup saying why. The round needs half
  the entry list + 1 drivers at the start, else it is "not held".
- **The start:** the room starts at its time with the drivers who have a
  car. No overflow room: a full room refuses the next join.
- **One reschedule:** a change in the last 24 h, a cancel, or a new date
  after "not held" uses the round's one reschedule. After that the round
  can only be dropped.

## Car groups

A championship races one car group, chosen from the **usable groups**:
groups in the current asset set (`--omp-data`) that have **shipped** and
are balanced. "Shipped": a `PRR_` group has a ship date in
`tables/omp-group-shipped.csv` and at least one asset update with it has
been offered since. EA's groups are on every phone already.

**Car groups are checked per entrant, not on every phone** (v1.3,
decision 19, 2026-12-03). A round's group is served only to its entrants,
so only their phones need it. To **register** for a championship with a
`PRR_` group (or to be **added** by an admin), one of the member's phones
must have loaded the data update with it (download, then restart RR3);
otherwise: "Your game hasn't loaded the data update with this
championship's cars yet. Accept the download when RR3 starts, restart
RR3, then register again." The same check runs again at the round: the
group is served only to a phone that loaded it, and an entrant who
doesn't pass at room open is left out (DNS) with a popup. The club
admin's form shows each group as "loaded by X of Y club members"; the
championship page marks entrants who still need the update. The old
global check (every recent racer has it) is still worked out and shown to
staff, for public rooms. The server can't see a phone that lost the
group (a reinstall) until it loads an update again (untested assumption).
"Balanced": a `PRR_` group whose cars' stock PR are within 0.5 of each
other, or a group staff approved (EA groups, `PRR_LMDH` at 1.18). The
site lists the groups that aren't ready yet greyed out, with the reason,
so staff know what to approve or ship. During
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
pages are public. The club admin dashboard holds members and requests,
championships, rounds, results and penalties, and the club's settings.
The Admin tab adds hosts, car group approvals and the staff club tools.

## Status

| Part | State |
|---|---|
| Clubs, championships, rounds, checks, standings, popups, `.ics`, API | `rr3_clubs.py` v1.0, `rr3_cc_server.py` v6.89, deployed 2026-12-01 (CC v6.90 on the box), untested in game |
| Track names by circuit, per-group car readiness, greyed groups on the site | `rr3_clubs.py` v1.1, `rr3_cc_server.py` v6.93, not deployed, untested in game |
| Car groups checked per entrant (register, admin add, the window, room open), "loaded by X of Y club members", "needs the data update" | `rr3_clubs.py` v1.3, `rr3_cc_server.py` v7.10, site form, not deployed, untested in game |
| Club rounds file, no overflow, replays and lap rows for club rounds | `rr3_mp_server.py` v0.52, `rr3_custom_rooms.py` v1.5, deployed 2026-12-01 (MP v0.53 on the box), untested in game |
| Clubs tab and pages, Admin tab additions | `prr_site/index.html`, live since 2026-12-01 (`changelog.d/2026-12-01-site-clubs-rooms-tab.md`); the v1.1 form (tracks by circuit, greyed groups) not deployed |

**Untested assumptions** (from #1269): a phone that loaded the data update with a group keeps it until it is offered a list again (the server can't see a reinstall; v1.3); the forced schedule sync at ROOMS >
JOIN makes car select show the group served in all three league lists; a
popup's "starts in 5 h 20 min" is worked out at the sync; private room rows
show in the ROOMS tab for members; every race layout works in a room; 22
phones in one room work; laps over 20 (the Richmond lap test, after #1284).
