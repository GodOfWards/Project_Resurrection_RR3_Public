# Race sessions: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../sessions.md](../sessions.md). Design and decisions: issue
#1524 (decisions 1–23, server spec S1–S10). Research:
[../../analysis/race-sessions.md](../../analysis/race-sessions.md). Lib
side: [omp-session-details.md](omp-session-details.md).

Versions (all **untested in game**, not deployed):

| File | Version | What |
|---|---|---|
| `tools/rr3_custom_rooms.py` | v1.7, v1.8 | `phases`, `grid`, `fill`; the sessions file in `CustomRoomsSet` (v1.8: `member_cars`) |
| `tools/rr3_mp_server.py` | v0.62, v0.63, v0.65 | runs, the race room, lap and penalty rows, `phase` in the live file, the build check (v0.63: runs only; v0.65: the session car) |
| `tools/rr3_sessions.py` | v1.0 (new), v1.1, v1.2 | one-off sessions, registration, timing, grid, the site's data (v1.1: no build check at Register, `runs_ok`; v1.2: one car per driver) |
| `tools/rr3_cc_server.py` | v7.29, v7.31, v7.32 | StartMatch bit 2, settle, the API, the popup, wiring (v7.31: `session_build_ok` feeds `runs_ok` only; v7.32: the car API) |
| `tools/rr3_clubs.py` | v1.7, v1.9 | Practice and Qualy per championship round (v1.9: `member_cars` in the round's entry) |
| `tools/prr_site/index.html` | - | session page, admin form, round editor fields |

Tests: `tools/tests/rr3_sessions_test.py` (custom rooms, sessions, CC,
clubs) and `check_session_rooms` in `tools/tests/rr3_mp_server_test.py`.

## 1. Files and flags

| File | Written by | Read by | Default |
|---|---|---|---|
| `data/rr3-sessions.json` | CC (`--sessions`, background writer, every 30 s at most) | CC | empty: no sessions |
| `data/rr3-custom-rooms-sessions.json` | CC (`--custom-rooms-sessions`) | MP (`--custom-rooms-sessions`) | empty: no entries |
| `data/rr3-custom-rooms-live.json` | MP | CC | rooms now carry `phase`, runs `laps` and `fill_at` |
| `--laps-file` / `--mp-laps` | MP | CC | session rows carry `session`, `phase`; 57 rows |

New flags:

- CC `--sessions FILE|off`, `--custom-rooms-sessions FILE`,
  `--omp-session-build N` (first Android `bNN` with `omp-session@v1`;
  default 0 = none: StartMatch never sets bit 2 and the session page tells
  every member that Practice and Qualy need the patch; registration is
  open to any build since v7.31).
- MP `--custom-rooms-sessions FILE|off`, `--omp-session-build N` (the same
  N; default 0: every join to a Practice or Qualy run gets 47; the race
  room seats any registered member).

`data/rr3-sessions.json`:

```
{"v": 1, "next_id": 2,
 "sessions": {"1": {"id": 1, "name": "Sunday GT3", "t0": <unix>, "track": 24, "cars": "PRR_GT3_2018_19",
                    "laps": 5, "size": 8, "contact": true, "rated": false,
                    "practice_min": 30, "qualy_min": 20, "grid_min": 5, "practice_laps": 5, "qualy_laps": 3,
                    "registered": {"<member>": <unix>}, "out": {"<member>": "withdrew"},
                    "state": null | "cancelled" | "held" | "not_held", "grid": null | [members],
                    "result": null | {"rows", "match", "settled"}, "told": [members], "created", "by"}},
 "timing": {"<entry id>": {"laps": [{"member", "phase", "run", "lap", "ms", "t", "flag"?, "drop"?}],
                           "cars": {"<member>": [[unix, ok, why, phase]]},
                           "removed": [[member, phase, t]], "told"?: [members]}}}
```

Session ids: `s-N` (one-off), `c-<club>-<champ>-<round>` (a round).

## 2. The clock (S1, `rr3_sessions.plan`)

From T0: Practice `[T0, T0+P)`, Qualy `[T0+P, T0+P+Q)`, race room open
`[T0+P+Q, start)`, start `= T0+P+Q+G`. A round computes back from its
start (`plan_back`). Limits (`check_lengths`): Practice 0 or 10–120 min,
Qualy 0 or 5–60, gap 3–15 (default 5), laps per run 1–20 (defaults 5
and 3); race laps 1–20. States (`state_of`): scheduled → practice →
qualy → gridding → racing → held / not_held / cancelled. `fit_warning`:
`qualy_laps` × the track's usual lap + 60 s over the gap (decision 23).

## 3. Room entries (`rr3_custom_rooms.py` v1.7, S2)

New keys, for every rooms file:

- `phases`: null (not a session) or a list of 0–2
  `{"kind": "practice"|"qualy", "from", "to", "laps"}` (UTC strings in the
  file, Unix seconds after the check). Checks: practice before qualy,
  each kind once, `from < to`, the first `from` ≥ `open`, no overlap, the
  last `to` ≤ `start`, laps 1–20; a session needs `start`, `private: true`,
  no `every`, no `race_now`. `[]` = the Race alone (its room opens at
  `open`).
- `grid`: null or member ids in grid order (kept in that order).
- `fill`: 5–300 s (default 30).
- `member_cars` (v1.8, decision 24): null or `{member id: car id}`, only
  with `phases`; member ids must be in `members`, car ids 0–32767. Kept
  as `{int: int}` after the check.

`race_open(e)` = the last phase's `to` (else `open`); `phase_at(e, t)` =
`("practice"|"qualy", phase)`, `("race", None)` in `[race_open, start)`,
else `(None, None)`. `SESSION_ENTRIES_MAX` = 200. `CustomRoomsSet` takes a
fourth source, after clubs (an earlier source wins an id clash).

A one-off session's entry (CC, `Sessions.room_entries`) is written from
24 h before T0 until an hour after it ended, only with registered
drivers: `open` = T0, `start` = race start, `private`, `members` =
registered and not out, `overflow: false`, `min_players: 2`, `league` =
the group's payout league, `cars`, `contact`, `rated`, `phases`, `grid`
(from the end of the last phase), `fill: 30`, `member_cars` (v1.2: the
drivers' picked cars).

## 4. MP (`rr3_mp_server.py` v0.62, S4–S5)

Each entry state keeps `kind` = the phase now (`session_tick`, every
`custom_tick`). Rooms carry `session_phase` and, for a waiting run,
`fill_unix`.

- **Opening:** the entry opens at `open` as before; its first room is of
  the phase at that time. MP keeps one open room of the current phase
  (the link always finds a room; the race room only once).
- **Join (39):** as before (key, members, cars), plus: outside any phase:
  47 ("no session phase is open now"). In a **Practice or Qualy** phase
  only (v0.63, decision 17), a phone whose build label isn't `PRR bNN-…`
  with NN ≥ `--omp-session-build` gets 47 ("build X has no
  omp-session"); with 0, every run join gets 47. The label comes from the
  build gate's cache or CC's admit file (v0.48); with neither configured
  it isn't checked. The **race room** has no build check: any registered
  member's phone is seated (v0.62 refused unpatched phones there too).
- **The session car (v0.65, decision 24):** with `member_cars`, a car
  message (4) from a member (or a phone linked to them, `MemberLinks`)
  with another car than theirs gets 47 at once ("car X is not member M's
  session car Y"), in runs and the race room; at a run's or the race's
  start such a phone is taken out as one with no car. Members not in
  `member_cars` may race any car of the group.
- **Seat:** the open room of the current phase with space, else a new run
  ("opened as the next practice run"); the race room never overflows
  ("room full (no overflow)").
- **Run start (`run_fill`, `run_start`):** the first phone with a car
  sets `fill_unix = now + fill`; every registered member in with a car
  (linked phones count) starts it at once. At `fill_unix` phones without
  a car get 47 and the run locks with one phone or more.
- **Phase end:** open rooms of another phase close (47 to their phones:
  "the practice window ended: no new run starts"); started runs go on.
- **Race start (`custom_start`):** phones without a car get 47; with
  `min_players` (2) or more, `grid_order` sorts `room.players` by the
  entry's `grid` (a linked phone takes its member's place; others last, in
  join order), then `lock` sends the roster (slot = grid place).
- **Rows (`--laps-file`):** every row of a session room carries
  `"session": <entry id>`, `"phase"`; a run's rows never carry `round`. A
  relayed 57 from a run is a row too: `{"msg": 57, "on": <byte>, "ms":
  <u32>, member, slot, t, room, members, launch}`.
- **Live file:** every room has `phase` (null outside sessions); runs
  also `laps` (the phase's) and `fill_at`.
- Runs are never replayed (`replayable`). The race room is, since MP v0.64
  (#1565): a private replay, as every custom room's race.

## 5. CC (`rr3_cc_server.py` v7.29, S6–S8)

### StartMatch (S6)

`CustomRooms.room_for` finds the live room. When its `phase` is practice
or qualy (a run):

- track = the entry's, laps = the run's (the live room's `laps`);
- field 6 = 4 (bit 2) when every starter is an Android member whose
  latest build is ≥ `--omp-session-build` (`omp_session_bit`), else 0;
  contact bit 0 is always 0 (decision 20); no slipstream;
- the match is unrated (private), tagged `session` and `phase`, never
  given `round_settle`; at settle it is dropped ("dropped: session s-1
  qualy run"), so it is never on results or ratings;
- the cars of the starters are checked against the session's group
  (`Sessions.car_seen`); the 4 car figures are not checked yet (#1498 D1).

The race room (`phase` "race") is answered as any custom room: contact
as set, no bit 2, rated only with `rated`. A one-off session's settled
race goes to `Sessions.on_record` (rows by `rr3_clubs.result_rows`; since
clubs v1.10 / CC v7.44 a car cut off by the game's 30 s countdown is
running, not DNF: `clubs-details.md` §7).

### Times (S7, `Sessions.on_row`)

CC reads MP's rows every 15 s (`OmpLaps.poll`, `on_session`). Per
(entry, run, phone) it keeps, in memory, the best so far, the last three
lap-line times and the penalty times. A 54 is a **candidate** when its
`best_ms` is below the run's previous best (or the first). A candidate
lap is stored with:

- `flag: "penalty in this lap"` when a 57 with `on` from the same phone
  came after the lap line before the previous one (decision 18: flagged,
  counts);
- `drop`: "after the window" (row `t` past the phase's end), "under the
  track's floor (N ms)" (`--lb-floors`), or the car check's reason (the
  newest check of that member before the lap).

The member is `link_primary` of the phone. `best(cfg, phase)`: the
fastest lap per member not dropped and not removed (ties: earlier `t`).
Staff: `admin/sessions/<id>/remove_lap` and `restore_lap` with
`{"member", "phase", "t"}`.

### The grid

`grid_order`: members with a Qualy best by (ms, t); then the rest by the
server-wide rating (`OmpRatings.rating(m, "on")` while ratings are on;
1000 otherwise or with none), best first; then registration time.
One-off sessions: written at the end of the last phase (`Sessions.tick`)
and into the room entry. Rounds: `rr3_clubs` calls `Ctx.session_grid`
(CC: `club_session_grid`) when it freezes the entry list. v1.3 (clubs
v1.11, CC v7.45): CC passes the drivers in the club's grid order as
`rest_order`, and `grid_order` keeps that order for the drivers with no
Qualy best instead of rating (`clubs-details.md` §3b). One-off sessions
pass none: rating as before.

Not held: no race room started 10 min after the start, MP closed it, or
nobody registered.

### Registration (S3, decisions 10, 11, 17, 24)

`me/sessions/<id>/register` (body `{"car": id}`): logged in; before the
race start; not blocked; **a build that can pick a group car** (v1.2,
`Ctx.build_ok` = CC's `club_build_ok`: every phone of the link group seen
is Android ≥ `--rr3-link-build` (b62) or an iPhone with our groups and
contact; none seen: refused); the size cap; **a car of the session's
group** (v1.2; 400 with `"field": "car"` otherwise). No session-patch
check (v1.1, decision 17; v1.0 refused unless every phone of the link
group was Android ≥ `--omp-session-build`).

### The car (decision 24, v1.2)

- Kept in `data["picks"]` `{entry id: {member: car}}` of
  `data/rr3-sessions.json`, for one-off sessions (`s-N`) and championship
  rounds (`c-…`) alike.
- `me/sessions/<id>/car` (body `{"car": id}`): the session's drivers only
  (one-off: registered and not out; a round: the championship's entrants
  not out); a car of the group (`Ctx.group_cars`; unknown group: refused).
- **Lock:** a change is refused (409) from the session's first phase
  (`t0`; the Race alone: its race room's open). A **first pick** is taken
  until the race start: a late registration (decision 10) or a round
  entrant who hadn't picked. Picking the same car again is no change.
- Withdraw before the race room opens drops the pick.
- The picks go into the room entries as `member_cars` (one-off:
  `Sessions.room_entries`; rounds: `rr3_clubs.room_entries` from
  `Ctx.session_cars`, v1.9), drivers in `members` only. MP v0.65 refuses
  any other car (below).
- A round entrant with no pick races any car of the group (as before).
- **Not done (option 2):** showing only the driver's car at car select.
  10536 fields 4–6 are group keys the phone looks up in its own
  `data/onlinemp.dat` (`analysis/online-multiplayer.md`, field table and
  §Q7); an unknown key makes the reply invalid. A one-car list per driver
  needs one-car groups in the game data, not a server change.

`runs_ok` (Ctx, CC's `session_build_ok`, v7.31): some phone of the
member's link group seen since CC started is Android ≥
`--omp-session-build`. Not seen or 0: false. It only feeds the member
view: a member without it races the Race, MP refuses their phone in runs,
and with no qualy time `grid_order` puts them behind the timed drivers,
by rating (1000 with none), then registration. `withdraw`: before the race room opens the member is
removed, after it they are `out`. Rounds answer 409: register on the
championship.

### API (S8)

| Method and path | Login | Answer |
|---|---|---|
| GET `/prr/api/sessions` | no | `{"sessions": [summary], "now"}`: not cancelled, ended ones for a day |
| GET `/prr/api/sessions/<id>` | no | the page: summary, `now`, `drivers`, `runs`, `tables` {practice, qualy: rows, dropped, flagged}, `grid` (after the race room opened), `result`, `car_choices` (v1.2: `[{"car", "name"}]`, the group's cars; staff also `cars_picked`) |
| GET `/prr/api/me/sessions/<id>` | yes | `registered`, `out`, `state`, `can_register`, `why`, `link` (registered, a phase or the race room open); v1.1, when the session has a Practice or Qualy and isn't over: `runs_ok`, `runs_why` (the note the page shows; empty when ok); v1.2: `car`, `car_name`, `car_lock_at`, `car_locked` |
| POST `/prr/api/me/sessions/<id>/register` \| `withdraw` \| `car` | yes, `X-PRR: 1` | `{"ok", "state"}` (register: and `car`; `car`: `{"ok", "car"}`) or `{"error"}`; register and car take `{"car": id}` |
| POST `/prr/api/admin/sessions/create` | server admin | the form: `name`, `track`, `cars`, `laps`, `size`, `contact`, `rated`, `t0`, the lengths; `{"ok", "id", "warning"}` |
| POST `/prr/api/admin/sessions/<id>/edit` \| `cancel` \| `remove_lap` \| `restore_lap` | server admin | edit only before the first phase |
| GET `/prr/api/admin/sessions/<id>` | server admin | the page with member ids, lengths, warning |

Public answers carry no member ids. A successful POST rewrites
`--custom-rooms-sessions` at once (v7.32: a `car` POST also rewrites
`--custom-rooms-clubs`, for a round).

### Popup (S8)

`Sessions.news_items` (10748), one-off sessions only (championship rounds
keep the clubs popups, which count from the first phase): once per
registered member (`told`), at a
game start between T0 − 1 h and the race start; popup id `0x20000000 +
crc32`; text: track, laps, first phase and race times; the join link in
string 2 while MP holds a room open.

## 6. Championship rounds (`rr3_clubs.py` v1.7)

Round keys `practice_min`, `qualy_min`, `grid_min`, `practice_laps`,
`qualy_laps` (round editor; `check_lengths`). With a Practice or Qualy:

- `opens_at(r)` = the first phase; `race_open_at(r)` = start − gap;
- `phase()`: listed from 24 h before the first phase; "open" (and the
  freeze) at the race room open;
- the freeze also writes `r["order"]` (the grid); the room entry carries
  `phases`, `fill` and `grid` = `order`;
- the car list window and the popups count from the first phase;
- `check_racing` ignores runs; overlap checks use the first phase;
- `session_cfgs(now)` gives the round to `rr3_sessions` (timing, page).
- v1.9 (decision 24): the room entry carries `member_cars` from
  `Ctx.session_cars(key)` (CC: `Sessions.picks`), entry-list drivers only.

Rounds without phases are unchanged.

## 7. Site

`#session/<id>`; the Rooms card's "Race sessions" list; the round
page's session line and link; the round editor's fields; the Admin tab's
"Race sessions" list and create form; refresh every 15 s on the session
page. See the header comment in `tools/prr_site/index.html`.

## 8. Deploy

MP before CC. Copy `tools/rr3_sessions.py` next to CC (CC imports it).
Set `--omp-session-build` on both to the first build with
`omp-session@v1` once one exists (0 until then). New files start empty;
nothing changes until a session is made or a round gets a Practice or a
Qualy.
