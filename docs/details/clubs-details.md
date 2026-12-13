# Clubs and championships: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../clubs.md](../clubs.md). Spec: issue #1269 ("Decided" 1-19,
"System design" 1-9). Code: `tools/rr3_clubs.py` v1.6 (the rules; v1.1
added track names and per-group readiness, v1.3 checked car groups per
entrant, v1.4 dropped staff approval, v1.5 drops the per-entrant uptake
check, v1.6 allows balanced EA groups, section 5), `tools/rr3_cc_server.py`
v7.20 (wiring; clubs since v6.89, per-entrant groups v7.10-v7.17, EA
groups and group names v7.20), `tools/rr3_mp_server.py` v0.52,
`tools/rr3_custom_rooms.py` v1.5, `tools/prr_site/index.html`. Tests:
`tools/tests/rr3_cc_clubs_test.py`, `tools/tests/rr3_mp_server_test.py`
(`check_club_rooms`), `tools/tests/rr3_cc_custom_rooms_test.py` ("club
rounds (v1.5)").

No lib change and no game data change.

## 1. Files

| File | Flag | Written by | Read by | Notes |
|---|---|---|---|---|
| `data/rr3-clubs.json` | CC `--clubs` | CC | CC | everything; in memory, saved by CC's data writer (DirtyFile, every 30 s at most and at the stop; `.tmp`, rename); `off` = no clubs |
| `data/rr3-clubs-log.jsonl` | CC `--clubs-log` | CC | CC (at start) | one line per change, appended, never edited |
| `data/rr3-custom-rooms-clubs.json` | CC and MP `--custom-rooms-clubs` | CC | MP | the rounds as room entries (section 4), mode 0644 |
| `data/car-pr.csv` | CC `--clubs-car-pr` | by hand | CC | a copy of `tables/car-pr.csv` (stock PR); the repo's table when missing |
| `data/track-grid-spots.csv` | CC `--clubs-tracks` | by hand | CC | a copy of `tables/track-grid-spots.csv` (seats); the repo's table when missing, else the schedule's tracks with 22 seats |
| `data/track-names.csv` | CC `--clubs-track-names` (v6.93) | by hand | CC | a copy of `tables/track-names.csv` (names, left-out ids; section 3a); the repo's table when missing, else the v1.0 names |
| `data/omp-group-shipped.csv` | CC `--clubs-groups-shipped` (v6.93) | by hand (deploy coordinator) | CC | a copy of `tables/omp-group-shipped.csv` (when each `PRR_` group reached every asset set; section 5); the repo's table when missing, else no `PRR_` group is ready |

Clubs need custom rooms on (`--custom-rooms` not `off`): the rounds are
room entries. Car groups need `--omp-data`.

### `rr3-clubs.json`

```json
{"v": 1, "next_id": 13,
 "hosts": {"1017": {"by": 1000, "at": 1796000000}},
 "uptake_ready": {"PRR_GT3_2018_19": {"at": 1796400000, "why": "on every phone: 41 recent racer(s) loaded it"}},
 "notices": {"1017": [{"id": "moved-4-1796590800", "title": "...", "text": "...", "at": 0, "until": 0}]},
 "clubs": {"12": {"id": 12, "name": "Southern Cross Racing", "desc": "...", "owner": 1017, "admins": [2210],
   "listed": true, "joining": "request", "members": {"1017": 1796000000}, "requests": {}, "invites": {},
   "frozen": false, "deleted_at": null, "created": 1796000000,
   "champs": {"3": {"id": 3, "name": "GT3 Sprint Cup", "desc": "", "season": 2, "prev": "12-2", "next": null,
     "deleted_at": null, "cars": "PRR_GT3_2018_19", "points": "full_grid", "custom": null, "fl_bonus": false,
     "drops": 1, "drops_from": 5, "entry": "open", "cap": 22, "entrants": {"1017": 1796000000}, "withdrawn": {},
     "group_fixed": null, "next_n": 5, "created": 1796000000, "grid_mode": "standings", "grid_n": 0,
     "rounds": {"4": {"id": 4, "n": 4, "track": 24, "laps": 12, "start": 1796590800, "lead": 900,
       "contact": true, "state": "scheduled", "moved": 0, "size": null, "min_players": null,
       "grid": null, "left_out": {}, "out": {}, "result": null, "penalties": [], "done_at": null,
       "match": null, "told": {}, "created": 1796000000,
       "grid_mode": null, "grid_n": null, "grid_manual": null, "order": null, "grid_label": null}}}}}}}
```

- Ids are numbers from one counter (`next_id`) for clubs, championships
  and rounds; `n` is the round's number in its championship (R1, R2, ...),
  given at creation and never changed. A championship's key is
  `<club>-<champ>`, a round's room id `c-<club>-<champ>-<round>`.
- Member ids are the link group's member (`times.data_member`, CC's
  `link_primary`), so a player's linked phones are one driver.
- `grid`: the frozen entry list (room open); `left_out`: `{member: why}`;
  `out`: drivers who withdrew or were removed after the room opened (DNS).
- v1.11: `grid_mode` / `grid_n` on a championship (default `standings`, 0;
  a championship without them reads as that) and on a round (`null` = the
  championship's); a round's `grid_manual` (member ids, in order); `order`
  (the starting grid, frozen at room open; v1.7 wrote it only for session
  rounds) and `grid_label` (its mode in words). §3b.
- `result`: `{"rows": [...], "match", "settled", "note"}`; each row
  `member, status (finished|running|dnf|dns), time_ms, laps, at_ms,
  best_ms, car, pos, note`. Penalties are a list beside it and never
  change it.
- `told`: `{member: [1, 2]}`, the round popups already sent.
- v1.0-v1.3 also had `"groups": {key: {"by", "at"}}`, the car groups staff
  approved. v1.4 neither reads nor writes it: a file that has it keeps it
  as it is (ignored), a new file has none.

## 2. Permissions (spec point 8)

`Clubs.role(club, member)`: `owner`, `admin`, `member` or none; staff
(`is_admin`, `--lb-admins`) act as owner everywhere, also on frozen clubs.
`Clubs.admin()` checks: club admin or staff; not frozen (staff excepted);
60 admin actions a minute per member (staff excepted). Owner-only actions
(`admin_add`, `admin_remove`, `delete`, `transfer`) check `owner`. An
admin can't remove the owner or another admin. Renaming a club or
championship is staff's (`admin/clubs/rename`); `champ_edit` ignores a
name from a non-staff admin. Join requests: 20 a day per member. Free text
(`clean_text`): club name 1-40, championship name 1-40, description 0-500,
a penalty's reason 0-200; control characters dropped; anything that looks
like a link (`://`, `www.`, `name.com` and a few other endings) refused.
The site shows every name with `textContent`.

## 3. Rounds (spec points 2 and 7)

`round_checks()` runs on create, edit and reschedule; a failure answers 400
with `error` and `field`:

| Check | Rule |
|---|---|
| start | Unix seconds or `YYYY-MM-DDTHH:MM[:SS]Z`; 1 h to 90 days from now |
| track | in `--clubs-tracks` (only `TRACK_IDS` with 2+ seats), not `online=no` in `--clubs-track-names` |
| laps | 1-99 |
| lead | 15, 30 or 60 (minutes; stored in seconds) |
| contact | true or false |
| track too small | seats < entrants: "this track seats N; your championship has M entrants" |
| car group | ready (section 5), unless already fixed |
| week | 7 rounds per club per Monday-Sunday UTC week (cancelled and dropped rounds don't count) |
| club clash | another round of the club overlapping (room open to start + estimated length) with a shared driver |
| server | 3 club rounds already overlapping that window, all clubs |

**Estimated length** (`Clubs.est`): laps x the track's usual lap + 600 s.
Usual lap: the median `best_lap_ms` of the newest 500 stored OMP results on
that track (`usual_lap`, read incrementally from `OmpStore.records`; the
best laps come from MP's lap rows); else the track's `--lb-floors` minimum
x 1.3; else 120 s.

**States** (`phase()`): `scheduled` (before T - 24 h), `listed` (T - 24 h
to the room's open), `open`, `racing` (from the start), then `held`,
`not_held`, `cancelled` or `dropped` (stored). `tick()` (CC's 15 s timer)
moves the stored state on, freezes the entry list at open, marks `not_held`
when MP's live file shows the room closed without starting (or no room
started 10 min after the start), and applies the no-report fallback.

**Room open (`freeze`)**: grid = the entrants minus the left out (blocked,
or `club_build_ok(m, strict=False)` false: a known build older than b62, or
an iPhone build below `--omp-groups-ios-build` / `--omp-contact-ios-build`;
an unknown build passes). `min_players` = min(size, max(2, entrants // 2 + 1))
with the entrants counted before leaving anyone out (decision 16: the entry
list). `size` = min(cap, the track's seats). No driver left: not held.

**Edits and the one reschedule** (`moved`): an edit is allowed until the
room opens. An edit whose old or new start is within 24 h, a cancel (before
the start), or a reschedule after "not held" sets `moved` to 1; a second
one is refused ("drop it instead"). Reschedule after a cancel doesn't add
a move (the cancel took it). Drop: a round not raced yet, not held or
cancelled. Deleting a club or championship cancels its rounds not yet
started.

### 3b. Starting grid (v1.11, #1269 decision 20, spec point 10)

- **Settings:** a championship's `grid_mode` (`standings` default,
  `reverse`, `manual`, `random`) and `grid_n` (`reverse`: 0 = all, or 2 to
  the entry cap), set with `champ_create` / `champ_edit` and copied by
  `champ_next`. A round's `grid_mode` / `grid_n` (`null` = the
  championship's) and `grid_manual` (entrants only, no repeats), set with
  `round_create` or the action `round_grid {champ, round, grid_mode,
  grid_n, grid_manual}` while the round is scheduled or listed and not
  frozen (409 "the grid is frozen" after). `round_grid` never uses the
  round's one reschedule. `grid_setting()`: the round's mode, else the
  championship's; `manual` with no list = standings ("manual (no order
  set): standings").
- **Freeze** (`freeze()`, room open; a session round's race room open):
  `grid_for()` on the frozen entry list (`grid`, left-out drivers already
  out) gives `order` and `grid_label`, logged as `grid_frozen` (by the
  server, `{"mode", "grid"}`). `start_grid()`:
  - `ranked` = `ranked_members()`: the standings order (penalties, drops,
    countback as §8) of the drivers with a result row in a held round;
  - **standings:** ranked, then the others in a draw;
  - **reverse:** ranked with its first N reversed (N 0 or more than the
    ranked = all), the rest of ranked, then the draw;
  - **manual:** `grid_manual` filtered to the drivers, then the rest as
    standings;
  - **random:** one draw of every driver;
  - draws: `random.Random("<round key>-<freeze time>")` (sorted ids
    shuffled), so a grid can be recomputed from the log; no ranked driver
    in standings / reverse adds " (no round held yet: random draw)" to
    the label.
- **Session rounds** (§4a): `Ctx.session_grid(key, order, entrants)`; CC's
  `club_session_grid` (v7.45) passes `order` as `rest_order` to
  `rr3_sessions.grid()` (v1.3): Qualy times first, then the drivers with
  no time in the club's order (before v1.11: by rating). The label reads
  "qualifying, then <mode>".
- **Out:** the room entry carries `"grid": order` for every club round
  (§4); `round_view` has `grid_mode` (the frozen label, else the
  setting's), `round_page` has `start_grid` (usernames, P1 first, `null`
  before the freeze), `champ_view` has `grid_mode` and `grid_n`; the
  dashboard's rounds add `grid_own {grid_mode, grid_n}` and `grid_manual`
  `[{member, name}]`.
- A cancel or a reschedule clears `order` and `grid_label`; the next room
  open computes them again.

### 3a. Track names (`tables/track-names.csv`, v1.1)

Each track id the game's schedule accepts (`TRACK_IDS`, 163 ids) is a
layout at one time of day, with its own data file
`<layout>-<time>-<id>.bin.nct` ([time-of-day-and-lap-limit.md](../time-of-day-and-lap-limit.md)).
What tells two ids of one layout apart is the **time of day** (dawn,
morning, noon, afternoon, sunset, night): nothing else in the file names
differs, and the grid (`.evt`) is the layout's, so the seats are the same.
No id is a mirrored layout or a weather variant. The table was made from
the 167 track file names in [`analysis/track-music.csv`](../../analysis/track-music.csv)
(id, layout, time of day) and the game's own track names in
`tables/event-index.csv` (circuit and course names: "Le Mans Bugatti
Circuit", "Daytona International Road Course", "Lime rock West", ...).

Columns: `track_id, layout, time, circuit, course, online, why_not`.
`course` is empty for a circuit with one layout. The name CC uses
everywhere (pages, popups, `.ics`) is `"<circuit> <course> (<time>)"`,
e.g. "Bathurst (night)", "Daytona Speedway (sunset)", "Sebring Johnson
Club (morning)". The table's names win over the schedule's (the box's
schedule called id 163 "Dubai Club"; 163 is the noon variant, 52 the
sunset one).

Left out (`online=no`), listed in `clubs/options` as `tracks_out` with why:

| Id | Why |
|---|---|
| 29 | `hatch-indy` at noon, the same as 22; only the music differs (what else differs is not known). 22 is listed |
| 143 | `yasmarina-tute`: the Yas Marina tutorial layout, not one of its race layouts; not tested in a room |
| 48, 58, 138 | tutorial, garage and render scenes: not in `TRACK_IDS`, no grid |

So 161 tracks are listed, grouped by circuit (28 circuits). Seats still
come from `track-grid-spots.csv`. Untested: every race layout in a room
(#1269's untested assumptions; seen so far: the rotation tracks and
Daytona Speedway).

## 4. Room entries (spec point 2, `rr3_custom_rooms.py` v1.5)

`Clubs.room_entries(now)` (written by `write_rooms` on CC's timer when it
changes; also given to `CustomRooms` as a `CustomRoomsSet` source, cached
2 s):

| Key | Value |
|---|---|
| `id` | `c-<club>-<champ>-<round>` |
| `name` | `<championship> - R<n>` (60 characters at most) |
| `open`, `start` | start - lead, start (UTC) |
| `track`, `laps` | the round's |
| `league` | the payout league (section 5) |
| `size`, `min_players` | as frozen; before that min(cap, seats) and half the entrants + 1 |
| `private`, `members` | true; the grid minus `out` (before the room opens: the entrants) |
| `rated` | false |
| `contact` | true or false |
| `cars` | the group key |
| `round` | `{"club", "champ", "round"}` |
| `overflow` | false |

Written from T - 24 h until an hour after the round was held or not held;
never for scheduled, cancelled or dropped rounds or deleted clubs and
championships, or a round with nobody to race. `rr3_custom_rooms.py` v1.5
checks the new keys (`cars`: 1-64 of `A-Z a-z 0-9 _`; `round`: three whole
numbers above 0, not with `every`; `overflow`: a bool) for every file, and
`CustomRoomsSet(admin, players, clubs)` joins the third file (an earlier
source wins on an id clash; the clubs file holds 500 entries at most).

CC v6.89 also:
- `update_cars`: an entry with `cars` gets that group's car ids
  (`--omp-data`) in `--custom-rooms-cars`, for MP's lobby car check.
- `panel_rooms` (ROOMS tab, field 18): open rooms first, club rounds first
  among them; no "pick X League first" hint for a club round.
- `follow`: club rounds are left out (the car-list window serves them).

## 5. Car groups and the car-list window (spec point 3)

**v1.3 (decision 19, Tom 2026-12-03): car groups are checked per entrant,
not on every phone.** On 2026-12-03 live `clubs/options` listed 0 groups
and 12 waiting: each failed the global check ("not on every phone yet:
4077 recent racer(s) haven't loaded the asset update with it (399 have)"),
so no championship could be created. A club round's group is served only
to its entrants, so only their phones need it.

**v1.5 (Tom 2026-12-07, #1269, #1212: "disable the car group uptake
checks"): no per-entrant check either.** A new asset list can't be
declined: the game holds every phone on the asset download screen (like
the first download) until it has the files, so a shipped group is on
every phone that can reach online. A usable group (`group_ready`, below)
is usable by every entrant (5a).

**v1.6 (Tom 2026-12-08, #1269: "championships ... may use a balanced EA
group").** The 2024 F1 cars (`OMP_V1310_TOURNAMENT_006`, spread 0.40)
couldn't be picked: only `PRR_F1_2020` showed. EA groups are in every
phone's own `onlinemp.dat`, so for them ready means balanced.

`group_ready(key)` (v1.3: "usable by a championship"; v1.4: no staff
approval; also CC's custom rooms with `cars`, CC v7.19) needs:

1. **A key:** an empty or non-string key: "pick a car group".
2. **In the asset set:** the key is in `--omp-data`'s groups, else "not
   in the current asset set (the server's --omp-data)".
3. **An EA (non-`PRR_`) group (v1.6): balanced** (`ea_ready()`): every
   car has a stock PR in `--clubs-car-pr`, and the spread (max - min) is
   at most `PR_SPREAD_MAX` 0.5, the bound included (#1024, the weekly
   rotation's rule for EA groups, `docs/multiplayer.md`). No ship date,
   no asset list. `why`: "EA group, balanced (stock PR spread 0.4)";
   refused: "EA group: stock PR spread 1.0 is over 0.5 (EA groups need a
   balanced grid)", "EA group: no stock PR for car(s) 999 in car-pr.csv,
   so its balance can't be checked", "EA group with no cars". The
   remaining steps are for `PRR_` groups only. v1.4-v1.5: every EA group
   was refused ("not a PRR_ group: clubs use PRR_ groups only") and none
   was listed.
4. **A `PRR_` group, shipped:** a ship date in `--clubs-groups-shipped` (or the group
   is in `uptake_ready`, then any tracked list counts), **and** at least
   one asset list first offered since then (`shipped_lists()`). Why
   otherwise: "no ship date in omp-group-shipped.csv: not in an asset
   update yet" or "shipped, but no asset update with it has been offered
   to phones yet".
The stock PR spread (`--clubs-car-pr`) is a reference only (v1.4, Tom
2026-12-07: every group is tested on the lap-time bench, #1433, #1435):
`why` of a ready group is "PRR_ group, shipped", or "PRR_ group, shipped;
stock PR spread 1.18 (wider than the 0.5 reference)" when the spread is
over `PR_SPREAD_MAX` (0.5). `why` of a group that isn't ready names the
first missing part. v1.0-v1.3 also needed "balanced or approved": a spread
<= 0.5 or staff approval (`groups` in the file, `admin/groups`), and EA
groups always needed approval. v1.1 and v1.2 also needed the global check (2. was "on every
phone": `uptake_ready` or `group_uptake()` passing), which blocked every
`PRR_` group (v1.3 above). In v1.0 an approval also
skipped the phone check, and a `PRR_` group passed it only while the
**newest** asset list was READY: every asset update (a WTT `events.dat`, a
new group) set it back to no for days, so groups phones had had for weeks
dropped out. That is why `clubs/options` served `"groups": []` on
2026-12-02 (the 2026-12-01 list with the #1270 groups is the newest).

**Lists and names (v1.6).** `listed_groups()` feeds `group_list()`
(`clubs/options`: `groups` ready, `waiting` not), `ready_groups()` (CC's
me/rooms "create") and the staff view: every `PRR_` group of the asset
set (ready or waiting) and the balanced EA groups; an unbalanced EA group
is left out (it never becomes ready, and EA has about 395 groups).
Sorted by name (case-folded), then key. Each row (`group_info()`) has
`name` and `ea` (true for a non-`PRR_` key); staff rows give `shipped`
null for EA groups. `group_title(key, cars)`:

1. `PRR_` key: the prefix dropped, `_` as spaces (`PRR_F1_2020` "F1
   2020", `PRR_GT3_2018_19` "GT3 2018 19"), as CC v7.19 did.
2. EA key in `GROUP_NAMES`: `OMP_V1310_TOURNAMENT_006` "F1 2024",
   `OMP_V800_TOURNAMENT_003` "GT4", `OMP_V1070_TOURNAMENT_005` "GT3",
   `OMP_V1010_TOURNAMENT_005` "GTE" (the EA groups `docs/multiplayer.md`
   names). Add a row when a new EA group is raced.
3. Else from the cars (car-pr.csv names are "YEAR MAKE MODEL"): when
   every car's name starts with a 4-digit year and they share the make
   (the second word), "YEAR MAKE" if they also share the year ("2023
   Porsche"), else "MAKE".
4. Else the key with spaces ("OMP V900 TOURNAMENT 001").

CC v7.20's `group_title(key)` (rooms' `group_name` and `class`) gives the
same name: for an EA key in `--omp-data` it asks clubs (`group_info`),
else `rr3_clubs.group_title(key)`. The site (`prr_site/index.html`) shows
`name` in the championship form's picker, the group notes and the
championship page, and searches by name, key and car names; the Admin
tab shows "key (name)". Older servers send no `name`: the key is shown.

### 5a. No per-entrant check (v1.5; per entrant in v1.3-v1.4)

v1.5 removes `member_group()`, `phone_state()` and `group_loaded()`.
Registering, an admin adding an entrant (`entry_problem()`), the car-list
window (`window()`) and room open (`freeze()`) no longer read the
`--asset-uptake` record per phone; nobody is left out "for the data
update" and no such popup is queued. `window(member, now, phone=None)`
still takes `phone` (CC v7.10-v7.17 pass the syncing phone) and ignores
it; CC v7.18 no longer passes it, and `clubs_ctx` no longer gives
`Ctx.phones`. API answers lose `group_loaded` (club admin dashboard) and
`needs_update` (championship page `entrants[]`, dashboard
`entrant_ids[]`). Rounds frozen under v1.3-v1.4 keep their stored
`left_out` notes ("left out: needs the data update").

**The gap (untested, #259):** a phone already in game when a new list
ships may only be held on the download screen at its next game start,
not at its next sync. Such a phone would lack a group first named while
it stayed in game (#383: a missing group crashes the OMP card). Procedure
(Tom 2026-12-07, #1269): a new group is first raced (OMP week or club
round) at least a day after its list ships. No code enforces it.

**v1.3-v1.4 (for reference):** for a `PRR_` group, one of the member's
phones (`Ctx.phones`, CC: `link_group`) had to have **loaded** (pack, then
a game restart) a list first offered at or after the ship date and after
`since`; with `phone` (the phone syncing at the window) that phone itself.
No ship date or tracking off: nobody passed. Refusals: register 409 "Your
game hasn't loaded the data update with this championship's cars yet.
Accept the download when RR3 starts, restart RR3, then register again.",
`entrant_add` 409 "<name>'s game hasn't loaded the data update …", the
window served the normal schedule, room open left the entrant out (DNS,
note "left out: needs the data update", popup "… Load the data update to
race this round …"), pages marked "needs the data update" and showed
"loaded by X of Y club members". The record could not show a phone that
lost the group (a reinstall): `AssetUptake` keeps the first time of each
step per list and member.

### 5b. The global check (staff and public rooms)

**Per-group check** (`group_uptake(uptake, racers, shipped)`): `shipped` =
when the group reached every asset set (`--clubs-groups-shipped`, one row
per group, written by the deploy coordinator when an asset update adds a
group). A list counts for the group when it was first offered at or after
that time and after tracking began (`since`): every such list carries the
group, since every set gets the new `onlinemp.dat.nct` at once. For each
member in an OMP race of the last 14 days (`--omp-results`):

| The racer | Counts as |
|---|---|
| loaded a counting list (pack, then a game restart) | has it |
| was offered a counting list, hasn't loaded one yet | **blocks** |
| on no counting list (an iPhone before i15: "ios"; not seen since) | doesn't block (their next start downloads it) |

No blocking racer = on every phone. No counting list yet = not yet. This
is `--asset-uptake-report`'s rule, per group and over every list since the
group shipped instead of one list. CC works it out at start and every hour
in its timer thread outside the lock (`clubs_group_verdicts()`), then
`Clubs.set_uptake()` under the lock. A group that passes is written to
`uptake_ready` (log `clubs: car group K is on every phone (...)`, a
`group_on_phones` line in `--clubs-log`) and stays there. v1.3: clubs no
longer need it (v1.5: no uptake check at all). v1.3-v1.7 showed it to
staff (Admin tab: "on every phone since", or the current verdict as
`on_phones_why`); v1.8 (2026-12-10) removed that: nothing read it. Only
`uptake_ready` stays, as `group_ready`'s ship fallback.
`set_uptake(verdicts, now, shipped)` also hands Clubs the ship dates
(CC: `clubs_shipped(a)`, read in the timer thread outside the lock). `ASSETS_READY` (the newest list) is still worked out, logged when
it changes and shown on the Admin tab; it no longer decides anything.

**Ship dates** (`tables/omp-group-shipped.csv`, from `docs/server-box.md`):

| Groups | Shipped (UTC) |
|---|---|
| `PRR_L3_HYPERCAR`, `PRR_NASCAR_NEXTGEN` | 2026-11-08 18:14:08 |
| `PRR_L1_MODERN_MUSCLE` | 2026-11-14 19:15 |
| `PRR_NASCAR_NEXTGEN_2023`, `PRR_MC_GT4_LMP3` | 2026-11-16 18:21:50 |
| `PRR_LMP3`, `PRR_GT3_2018_19`, `PRR_GT4_2018_19`, `PRR_GTE_2016_18`, `PRR_LMP2`, `PRR_LMDH`, `PRR_DPI_LMP2_2017_18` | 2026-12-01 00:00 |

Tracking began with CC v6.41 (2026-11-23), so the first five groups count
every list offered since then; the #1270 groups count the 2026-12-01 lists
(Android `c4c4d72c…`, iOS `fc8ac85b…`) and later ones. Assumption, not
checked: every list offered after a ship date carries the group (no set
got its `onlinemp.dat.nct` later than the others). A later ship date is
safe (fewer lists count); an earlier one is not.

`--asset-uptake-report` prints the same verdicts under "Car groups" after
the newest list's READY line (the ship dates from `--clubs-groups-shipped`
or the repo's table).

**Site:** `clubs/options` lists `groups` (usable) and `waiting` (each with
`why`); the championship form shows the waiting ones greyed out (disabled,
the reason as the option's tooltip) and a "Car groups" list under it with
every group's cars, stock PR and the reason. v1.3-v1.4: on the club admin
page each `PRR_` group also showed "loaded by X of Y club members" (the
dashboard's `group_loaded`) and the entry lists marked "needs the data
update" (gone in v1.5). The Admin tab lists every
group with its verdict and the ship date (v1.3-v1.7 also "on every phone
since" or the global verdict, gone in v1.8); v1.0-v1.3 also had Approve
(gone in v1.4).

**Search** (site only): the track and car group lists each have a search
box above them that narrows the list as you type (every word must match).
Tracks: circuit, course ("full circuit" for a circuit's main layout), time
of day, and "N+" for at least N seats (e.g. `sebring night`, `43+`). Car
groups: the key or a car's name (e.g. `911`); waiting groups that match
stay listed, greyed out. The options are rebuilt, not hidden (iOS Safari
ignores hidden options); the chosen entry stays while it matches, else
the first match is chosen.

**Payout** (`pay_league`): by the group's highest stock PR: up to 50 = C
(1), up to 80 = B (2), above = A (3). StartMatch field 4 is the entry
league's, as for every custom room (v6.60): lib numbering 3 / 2 / 1.

**Window** (`Clubs.window(member, now)`): from 10 min before the room opens
until the start, for a driver in the round's entry list (frozen grid minus
`out`, or the entrants before that), the soonest such round. The 10536
handler then answers `schedule_reply(..., league=pay, group=key)`: fields
4-6 = the group three times (card or not), field 32 = the payout league in
the lib's numbering. The served league in `--omp-leagues` is not changed.
Log: `(club round c-12-3-4: group PRR_GT3_2018_19, pay league 2)`.

### 4a. Practice and Qualy (v1.7, #1524)

Round keys `practice_min`, `qualy_min`, `grid_min`, `practice_laps`,
`qualy_laps` (checked by `rr3_sessions.check_lengths`). With a Practice or
a Qualy: `opens_at()` = the first phase (the entry's `open`, the car list
window, the popups, the overlap checks), `race_open_at()` = start − gap
(`phase()` "open" and the freeze); the freeze writes `order` (the grid,
`Ctx.session_grid`); the entry carries `phases`, `fill` 30 and `grid` =
`order`; `check_racing` skips run rooms (`phase` practice / qualy);
`session_cfgs()` hands the round to `rr3_sessions`. v1.11: `order` is
the Qualy order, then the club's grid mode (§3b). v1.9 (decision 24):
the entry also carries `member_cars` (`Ctx.session_cars`, the entrants'
per-round car picks from `rr3_sessions`). Full rules:
[sessions-details.md](sessions-details.md) §6.

## 6. MP (`rr3_mp_server.py` v0.52)

- `--custom-rooms-clubs` (default `data/rr3-custom-rooms-clubs.json`,
  `off` = none), read with the admin and players files.
- `seat_custom`: an entry with `"overflow": false` and no open room with a
  seat answers 47, logged `refused: room full (no overflow)`.
- `club_round(room)`: the room's entry has `round`. Such a room:
  - is `replayable`: its race file has `"round": <entry id>` in the header
    and closes after `CLUB_REPLAY_MAX_S` (4 h) instead of `REPLAY_MAX_S`
    (it still closes when every phone finished, left or is gone);
  - writes lap rows (54, own 14, noshow) to `--laps-file` with `"round"`;
  - stays in `--custom-rooms-live` after it started or closed until its
    entry leaves the clubs file, at most `CLUB_KEEP_MAX_S` (6 h) after its
    start; the live rooms carry `"round"`.
- Log lines name the room `custom room c-12-3-4/0 (<room id>)`.
- v0.72 (§3b): at the entry's `start`, `grid_order()` seats the phones in
  the entry's `"grid"` order (slot = grid place; a linked phone takes its
  member's place; phones not in it last, in join order) for any entry with
  a `"grid"`, not only session race rooms; logged `grid <member>, ...`.

## 7. Settling and classification (spec point 5)

- **StartMatch:** a custom room whose entry has `round` stores
  `round_settle = [600, started + est + 1800]` in the open match
  (`Clubs.settle_plan`). `OmpStore.settle_at` then gives `min(cap,
  first_report + 600)`, or the cap with no finished report yet. Every
  starter reported: settled at once (as before).
- **Settle:** for such a match each player row keeps `code`, the raw
  FinishedMatch status code from the player's own report, else from
  another phone's (`resolve()` gives 0 for every DNF), and the record gets
  `"round": true`. **CC v7.44:** in every custom room's race (club rounds,
  race sessions), a player whose **own** row has status 2 and a time CC
  accepts (`omp_time_ok` for the player's laps) also gets `cut_ms` = that
  time; the status stays `left` and nothing else in the record changes. After the record is appended, `Clubs.on_record` copies
  it into the round (`result_rows`):
  1. `finished` (CC's time checks passed): by time; laps = the race's;
  2. `running`: not finished, not `left` (quit), code not 3
     (disconnected), and at least one lap in MP's lap rows (`laps_ms` from
     `OmpLaps.join`): by laps completed (more first), then by the sum of
     its laps (when it completed its last lap);
     **cut off** (v1.10, CC v7.44): a `left` row with `cut_ms` at or after
     the first finisher's time is `running` too, with the note "cut off
     30 s after the leader" (0 laps, last of the running, if MP has no lap
     rows for it). The game's 30 s countdown after the winner
     (`analysis/lap-limit.md` §6.7–6.8) stops the last car still racing,
     and that phone's own row has status 2 with the winner's time + about
     30 s (seen 2026-12-04, Richmond 25 laps: 650.583 s after a 620.483 s
     win). `left` with no time, a time before the first finisher's, or no
     finisher at all stays `dnf`. Untested assumption: a real quitter's
     own row carries no time;
  3. `dnf`: the rest of the starters;
  4. `dns`: MP's noshow, entrants of the grid who never started, `out`
     and `left_out` (with the reason as `note`).
  The record is also in `rr3-omp-results.jsonl` (private, unrated, tagged
  with the room).
- `OmpLaps` keeps a club round's rows `CLUB_LAPS_KEEP_S` (7 h) instead of
  3 h, so a long race still finds its rows at settle.
- **No report at all** (OmpStore drops such a match): at start + est +
  30 min + 15 min, a round MP started is held with every starter DNF and
  the note "no phone reported: results to be set by hand".
- The first held round fixes the group (`group_fixed`).

## 8. Standings (spec point 6)

Computed on request from each held round's rows and penalties, cached
until anything changes (`Clubs.version`).

- `apply_penalties`: `result` rows replace the driver's row (status,
  time, laps), then `time` adds ms to a finisher's time, `dsq` sets status
  `dsq`; `classify` re-sorts (finished, running, dnf, dsq, dns).
- `round_points`: starters = finished + running + dnf + dsq; full grid
  P1 = starters, -1 per place, at least 0; F1 = the first 10; custom = the
  list (up to 22); dnf, dsq, dns 0; fastest-lap bonus +1 to the classified
  driver with the lowest `best_ms` (ties: the better place).
- Drops: once `max(drops_from, 1)` rounds are held, each driver's `drops`
  lowest-scoring rounds (a round they missed scores 0) are dropped,
  never one with `dsq`; ties drop the earlier round.
- Order: points, then countback on places 1..22 over all held rounds, then
  the better place in the latest round, then the name.
- Withdrawn drivers keep their points, marked `withdrawn`.
- Finished: every round held or dropped (at least one round); locked 7
  days after the last one's `done_at`: then only staff change penalties
  and results.

## 9. Popups (spec point 9)

`Clubs.news_items(member, now, popup_item, in_room)`, merged into CC's
10748 answer before the custom room popups (ids 0x10000000 +
crc32(key) % 2^28, below every other PRR range):
- reminder: from T - 24 h until an hour before the room opens, once:
  "<championship> - Round N" / "Bathurst, 12 laps. Starts in 5 h 20 min
  (21:00 UTC). The room opens 15 min before: Online Multiplayer > ROOMS >
  JOIN.";
- room open: while open, once, not to a driver already in the room:
  "Round N is open" / "Bathurst, 12 laps, starts in 12 min. Join now:
  Online Multiplayer > ROOMS > JOIN.";
- change notices (`notices` in the file, sent once, dropped after their
  `until`): rescheduled ("Rescheduled: now Sat 06 Dec 21:00 UTC, ..."),
  cancelled, left out ("Update to b62 to race club rounds"), request
  approved ("Welcome to <club>").

## 10. API

Public (no login, CC's public rate limit, `max-age=15`; usernames only, no
member ids; `public-hidden.txt` members are "Player"):

| GET `/prr/api/...` | Answer |
|---|---|
| `clubs` | listed clubs: name, desc, members, joining, champs, next rounds |
| `clubs/options` | `groups` (ready: key, name and ea (v1.6), cars with stock PR, spread, league, why; balanced EA groups too, v1.6), `waiting` (the same, not ready, with why; v1.1), `tracks` (track, name, circuit, course, time, seats; sorted by circuit, course, time of day; v1.1), `tracks_out` (track, name, why; v1.1), points presets, limits |
| `clubs/<id>` | a club (listed or not): owner, admins, `member_list` `[{name, role}]`, champs |
| `championships/<club>-<champ>` | settings, entrants, calendar, standings, penalties, changes |
| `championships/<club>-<champ>.ics` | `text/calendar`, one VEVENT per round not cancelled or dropped |
| `rounds/<club>-<champ>-<round>` | the round, its classified result with points, penalties, changes |

Logged in (cookie; POST needs `X-PRR: 1` and a JSON object of 4 KB at most):

| Request | Who |
|---|---|
| GET `me/clubs` | the member: clubs and role, invites, requests, `entered`, `next` rounds, `host`, `owned`, `can_race` and `why` |
| POST `me/clubs/<id>/request`, `cancel`, `accept`, `decline`, `leave` | member |
| POST `me/championships/<club>-<champ>/register`, `withdraw` | club member |
| POST `host/clubs` `{name, desc, listed, joining}` | host |
| GET `clubs/<id>/admin` | club admin, staff: the dashboard, with member ids |
| POST `clubs/<id>/admin/<action>` | club admin (owner for some), staff |
| GET `admin/clubs` | staff: hosts, `PRR_` groups and balanced EA groups (v1.6; key, name, ea, ready, why, shipped, on every phone, spread), every club |
| POST `admin/hosts` `{member, grant}` | staff (v1.4: `admin/groups` is gone, 404) |
| POST `admin/clubs/freeze` `{club, frozen}`, `restore`, `delete`, `rename` `{club, champ?, name}` | staff |

Club admin actions: `edit {desc, listed, joining}`, `approve`, `decline`,
`invite`, `uninvite`, `remove`, `admin_add`, `admin_remove` (owner),
`delete` (owner), `transfer` (owner; `member` or `name` of a host, who
must own fewer than 3; the old owner stays as an admin), `champ_create`,
`champ_edit`, `champ_delete`, `champ_next`, `entrant_add`,
`entrant_remove`, `round_create {champ, track, laps, start, lead
(minutes), contact, grid_mode?, grid_n?, grid_manual?}`, `round_edit`,
`round_grid {champ, round, grid_mode, grid_n, grid_manual}` (v1.11, until
the room opens), `round_cancel`, `round_reschedule`,
`round_drop`, `penalty_add {champ, round, member, type: time|dsq, ms,
why}`, `penalty_remove {champ, round, index}`, `result_set {champ, round,
member, status, time_ms | laps, why}`. A member is named by `member` (id)
or `name` (exact username, any case).

Every write appends a line to `--clubs-log`: `{"t", "by", "action",
"club", "champ", "round", "before", "after"}` (`by` 0 = the server). CC
reads it back at start for the pages' "Changes" (500 per club and per
championship in memory).

## 11. Site (`tools/prr_site/index.html`)

Addresses: `#clubs`, `#club/<id>`, `#champ/<club>-<champ>`,
`#round/<club>-<champ>-<round>`, `#clubadmin/<id>`; the Clubs tab sits
after Rooms. Times are entered in UTC (a date and a time field, the local
time shown under them) and shown in UTC and local time. v1.11: the
championship form has the default grid and top N; each round not yet open
has a grid editor (mode, top N, the manual order with up / down buttons);
the championship page shows the grid as a chip and each round's grid in
the calendar; the round page has a "Starting grid" panel. The Admin tab
(staff) starts with Clubs: hosts, car groups, all clubs. Layout after the
mockup of 2026-11-30 (five pages); the mockup's "Seats" field is not there
(the size comes from the cap and the track).

## 12. Deploy

MP first (v0.52 reads the clubs file; a missing file is no rooms), then CC
v6.89 with `rr3_clubs.py` and `rr3_custom_rooms.py` v1.5 next to it. Copy
`tables/car-pr.csv` and `tables/track-grid-spots.csv` to `data/` (or pass
`--clubs-car-pr` / `--clubs-tracks`). No flag is needed for the defaults.
v6.93 / v1.1: also copy `tables/track-names.csv` and
`tables/omp-group-shipped.csv` to `data/`. When an asset update adds a
`PRR_` group, add its row to `omp-group-shipped.csv` (the time the new
`onlinemp.dat.nct` went into every set) in the repo and on the box.
Nothing changes for players until staff grant a host role. Choices made
where the spec was silent are listed in the PR and on #1269.
v7.16 / v1.4: copy `rr3_clubs.py` and `rr3_cc_server.py`; no new flag,
no file to copy. The clubs file's `groups` (old approvals) is left as it
is and ignored. A championship that already uses an EA group can no
longer get new rounds or a next season (its group isn't usable); one
with a wide `PRR_` group now can.
v7.20 / v1.6: copy `rr3_clubs.py` and `rr3_cc_server.py` (and the site
file); no new flag, no file to copy (`data/car-pr.csv` must hold the EA
group's cars, as it does). A championship on an EA group within 0.5 can
get rounds again; one over 0.5 stays refused.
