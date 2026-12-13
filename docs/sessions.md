# Race sessions: Practice → Qualy → Race

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A **session** is an optional Practice, an optional Qualy and a Race on
one clock, like the sessions in sim racing games (design: issue #1524).
Practice and Qualy are **runs**: short online races a registered driver
joins any time in the phase, alone or with others, as often as they like.
The best Qualy lap sets the Race's grid.

**Status:** server side written 2026-12-09 (`rr3_sessions.py` v1.0,
`rr3_custom_rooms.py` v1.7, `rr3_mp_server.py` v0.62, `rr3_cc_server.py`
v7.29, `rr3_clubs.py` v1.7, the PRR site). **Not deployed, untested in
game.** Practice and Qualy runs need an Android build with the session
patch ([omp-session.md](omp-session.md), `omp-session@v1`); the Race
doesn't (decision 17, 2026-12-10: `rr3_sessions.py` v1.1, MP v0.63, CC
v7.31). No build has the patch yet. One car per driver for the whole
session (decision 24, 2026-12-10: `rr3_sessions.py` v1.2, MP v0.65, CC
v7.32, `rr3_custom_rooms.py` v1.8, `rr3_clubs.py` v1.9).
Detailed version (every rule, file and field):
[details/sessions-details.md](details/sessions-details.md) (every
detailed doc is in [`details/`](details/)). Research:
[../analysis/race-sessions.md](../analysis/race-sessions.md).

## The clock

| Phase | When | What happens |
|---|---|---|
| Practice (optional, 10–120 min) | from the start time T0 | runs of `practice_laps` laps (1–20, default 5) |
| Qualy (optional, 5–60 min) | right after Practice | runs of `qualy_laps` laps (1–20, default 3); the best lap counts |
| Gridding (3–15 min, default 5) | after the last phase | the race room is open; the grid is fixed |
| Race | at the race start | one room, grid from Qualy |

P → Q → R, Q → R, P → R or the Race alone all work. A driver still in a
Qualy run when the race starts misses the race start: their risk; the
admin's form warns when a Qualy run may not fit in the gap (decision 23).

## Who makes sessions

- **One-off sessions:** the server admin only, on the site (Admin tab,
  "Race sessions"): name, track, car group, race laps (1–20), size,
  contact in the race, rated or not, the start time and the phase lengths.
- **Championship rounds:** the round editor has Practice, Qualy, gap and
  laps per run. The round's start stays the race start; Practice and Qualy
  come before it. See [clubs.md](clubs.md).

## Registration

- On the session page, logged in, from creation until the race start (late
  registration is fine). Capped at the session's size: when full,
  Register is closed.
- **Pick your car when you register:** a car of the session's group. You
  race it in every phase; the game refuses any other car (you get "room
  unavailable"). You can change it on the session page until the first
  phase opens; after that it is locked. Registering late (after the first
  phase opened) is fine: that first pick counts.
- Refused for blocked members and for builds that can't pick a car of our
  groups: Android older than b62, or an iPhone build without our car
  groups and contact (the same rule as club rounds). No session-patch
  check (decision 17): iPhones and older Android builds race the Race.
- **Practice and Qualy need the session patch** (an Android build at
  least `--omp-session-build`). A member with no such phone in their link
  group is told so on the session page: they race the Race, but a run
  refuses their phone. With no qualy time they start at the back, by
  rating.
- Withdraw before the race room opens removes you; after, you are "out".
- **Championship rounds:** the championship's entrants are registered; no
  second sign-up. Each entrant picks a car **per round** on the round's
  session page, until its first phase opens. An entrant who doesn't pick
  can race any car of the group.
- Car select in game still lists the whole group: the server can't narrow
  it (the list comes from the phone's game data); only your car is let
  in.

## Practice and Qualy runs

- Tap the session's link (ROOMS tab, the popup or the site's Join now)
  during a phase and pick a car of the session's group.
- A run starts **30 s** after the first driver picks a car, even alone,
  or at once when every registered driver is in. Drivers who join a
  started run get the next run.
- No new run starts after the phase ends; a run already racing finishes.
- In a run, contact is off (other cars are ghosts), cut and off-track laps
  (and the lap after) never become your best lap, there is no R$ or fame,
  and a parked car is still disqualified after 15 s (all from the lib
  patch, [omp-session.md](omp-session.md)).
- Runs are unrated and never on the results pages or the ratings.

## Lap times and the grid

- Your best lap per phase is the fastest of your runs. Only laps that set
  a new best in their run count (their time is exact).
- **Don't count:** a lap after the phase ended, under the track's floor
  time, or in a run whose car isn't in the session's group. Staff can
  remove a lap too (and put it back).
- **Flagged, still counts:** a lap with a penalty message from your phone
  in it shows "penalty in this lap" for staff (a wall hit can cause one
  too; the game already voided cut laps).
- **Grid:** drivers with a Qualy time, fastest first (a tie goes to the
  earlier lap); then everyone else by their online rating (1000 if none),
  best first; ties by registration time. Without a Qualy, everyone is by
  rating. In a championship round, drivers with no Qualy time follow the
  round's starting grid mode instead (standings, reverse, manual or random;
  [clubs.md](clubs.md), `rr3_sessions.py` v1.3, clubs v1.11).

## The race

- The race room opens when the last phase ends: registered drivers only,
  one room, no overflow.
- At the start the grid order above is the starting order.
- As any custom room otherwise: contact as set, rated only when the
  session is rated, normal payout. A one-off session's result is on its
  page; a championship round's result is the round's, as before.

## On the site

`#session/<id>`: the timeline with countdowns, Register / Withdraw, the
join link while a phase or the race room is open, the runs now ("racing" /
"waiting"), Practice and Qualy best laps, the grid once Qualy has closed
and the race result; refreshed every 15 s. The Rooms card lists sessions;
a championship round with a Practice or Qualy links its session page.
A popup reaches each registered driver of a one-off session once, from
an hour before the first phase (championship rounds keep their club
popups).

## Untested

Everything: no build has the session patch, no session has run. The
assumptions in #1524 apply (runs following each other in one phase, the
link from the results screen, `best_lap_ms` matching the game's best).
