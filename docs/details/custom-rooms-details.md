# Custom rooms and scheduled sessions: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../custom-rooms.md](../custom-rooms.md). Spec: issue #1109
(option A, decided by Tom on 2026-11-25). Code: `tools/rr3_custom_rooms.py`
v1.0, `tools/rr3_mp_server.py` v0.43, `tools/rr3_cc_server.py` v6.60 (in-game join: v6.64),
`tools/prr_site/index.html`. Tests: `tools/tests/rr3_mp_server_test.py`
(`check_custom_rooms`), `tools/tests/rr3_cc_custom_rooms_test.py`.

No lib change and no game data change: everything is on the servers.

## 1. Files

| File | Written by | Read by | Mode |
|---|---|---|---|
| `data/rr3-custom-rooms.json` (`--custom-rooms` on both) | the admin, by hand | MP, CC | any |
| `data/rr3-custom-rooms-live.json` (MP `--custom-rooms-live`, CC `--custom-rooms-live`) | MP | CC | 0600 (pass keys) |
| `data/rr3-custom-rooms-cars.json` (CC `--custom-rooms-cars`, MP `--custom-rooms-cars`) | CC | MP | 0644 |

`--custom-rooms off` turns the feature off on either server. A missing
admin file is no rooms. Files are written atomically (temp file, rename).

## 2. The admin file (`rr3_custom_rooms.py` v1.0, v1.1)

```json
{"rooms": [{"id": "sat-1128", "name": "Saturday Night Race",
  "open": "2026-11-28T23:50:00Z", "start": "2026-11-29T00:00:00Z",
  "track": 26, "laps": 3, "league": 1, "size": 8, "min_players": 2,
  "private": false, "members": null, "rated": false, "contact": null,
  "notice": "Saturday race at 21:00 (UTC-3)."}]}
```

| Key | Required | Default | Check |
|---|---|---|---|
| `id` | yes | | 1–40 of `A-Z a-z 0-9 - _`, unique in the file |
| `name` | yes | | 1–60 characters |
| `open` | yes | | UTC, `YYYY-MM-DDTHH:MM[:SS]Z`, a real date |
| `start` | no | null | as `open`, after `open` |
| `track` | yes | | in `TRACK_IDS` (the schedule's track check) |
| `laps` | yes | | 1–99 |
| `league` | yes | | 1–3 (1 = C) |
| `size` | no | 8 | 2–43 |
| `min_players` | no | 2 | 2–`size` |
| `private` | no | false | bool |
| `members` | no | null | null or a non-empty list of member ids |
| `rated` | no | false | bool |
| `contact` | no | null | null or bool |
| `notice` | no | null | null or 1–200 characters |
| `race_now` | no | false | bool; true only with `private` false (v1.1: "race_now: only for a public entry") |

Keys starting with `_` are comments; other unknown keys skip the entry.
At most 50 entries. `CustomRoomsFile` checks the file's mtime at most once
a second, logs `custom rooms: entry X skipped: why` for each bad entry and
`custom rooms: N entries from PATH` after each read. `TRACK_IDS` moved
here from CC (CC imports it), so MP and CC skip the same entries.

### 2b. Repeating entries (v1.2, issue #1218)

Keys (`check_entry`), all optional:
- `every`: whole seconds, 300 to 86400. Needs `start`. Refused when
  `start − open` is longer than `every`, when the id is over 31
  characters (the start is appended), or with a `notice`.
- `until`: a UTC time, not before `start`. Only with `every`.
- `races`: 1 to 12 `{"track": id, "laps": n}`, each a known track and
  laps 1 to 99. Only with `every`, and instead of `track` / `laps` (both
  together are refused).

`expand(entries, now)` turns a repeating entry into plain entries, one
per start k (0, 1, 2, ...):
- `start_k = start + k × every`, `open_k = open + k × every`;
- track and laps: `races[k mod len(races)]`, or the entry's own;
- id `<id>-<MMDDHHMM>` of `start_k` in UTC; `repeat_of` = the entry's id;
- listed while `open_k ≤ now + 2 × every` and `start_k ≥ now − 3600`
  (`EXPAND_AHEAD`, `EXPAND_PAST_S`), and `start_k ≤ until`.

So at any moment the servers see the starts of the last hour, the open
room and the next two, about 6 entries for `every` 1200. The file keeps
one entry. `CustomRoomsFile.entries()` expands at its clock (the wall
clock; MP passes its own tick time, tests set `clock`); `base()` gives
the file's own entries.

v1.4 (#1238): `expand()` starts with `now = int(now)`. Both servers pass
`time.time()`, a float; in v1.2–v1.3 `first` (the ceil of `(now − 3600 −
start) / every`) was then a float as soon as it was above 0, an hour after
the first start, and `range(first, last + 1)` raised `TypeError: 'float'
object cannot be interpreted as an integer`. On MP that dropped every
`tick()` (no room locked or started, "timers failed" every 0.2 s); on CC
it ended the 15 s timer thread (`update_cars` catches only `OSError`) and
would stop CC at start. Whole seconds change nothing else: `last` already
used `int(now)`.

Both servers compute the same starts from the same file, so they agree
on ids, tracks and laps without talking. A start leaves the list an hour
after it began: MP has ended it by then (a room below `min_players`
closes at its start; a started room no longer needs the entry), and CC's
StartMatch looks at rooms started in the last 10 minutes.

**MP v0.47:** `custom_tick(unix)` asks for `entries(now=unix)`; nothing
else changed. **CC v6.76:** no code change; `/prr/api/rooms`, the ROOMS
panel, the cars file, the site's Join and StartMatch get the expanded
entries. Site: no change (the Rooms card lists what the API gives).

Tests: `tools/tests/rr3_cc_custom_rooms_test.py` ("repeating entries"),
`tools/tests/rr3_mp_server_test.py` `check_repeat_rooms`.

### 2c. Club rounds (v1.5, issue #1269)

A third source, the clubs file (`data/rr3-custom-rooms-clubs.json`,
written by CC v6.89 only; 500 entries at most), joined by
`CustomRoomsSet(admin, players, clubs)`: an earlier source wins on an id
clash. New keys, checked in every file:

| Key | Default | Check |
|---|---|---|
| `cars` | null | null or a group key, 1-64 of `A-Z a-z 0-9 _` |
| `round` | null | null or `{"club", "champ", "round"}`, whole numbers above 0; not with `every` |
| `overflow` | true | bool; false: no overflow room (MP v0.52 answers 47 when full) |

Everything else about club rounds: [clubs-details.md](clubs-details.md).

### 2d. Any track, any car group (v1.6, MP v0.58, CC v7.19; issue #1532)

Spec: issue #1532 ("Decided", Tom 2026-12-08). Server only.

**`rr3_custom_rooms.py` v1.6, `check_entry()`** (both servers, every
file: admin, players, clubs):

| Rule | Refusal text |
|---|---|
| `track` (or a `races` track) in `ONLINE_OFF` = {29, 143} (track-names.csv `online=no`; the other `no` rows, 48, 58 and 138, aren't in `TRACK_IDS`) | `track N is not an online race layout` / `races: each needs a known online track id and laps 1-99` |
| `size` over `size_max(tracks)` = min(`ROOM_SIZE_MAX` 22, `GRID_SEATS` of each track) | `size: 2-22`, `size: 2-14 (the track's grid seats)`, `size: 2-N (the smallest grid of races)` |
| `cars` with `race_now: true` | `race_now: not with cars (Race Now seats players with their league's cars)` |

With `cars` set and `league` missing or null, `league` is filled with 1
(a placeholder: CC replaces it, MP only logs it). `GRID_SEATS` moved here
from `rr3_mp_server.py` (v0.42 table, from `tables/track-grid-spots.csv`);
MP imports it. The group itself is not checked here (the file check can't
see `--omp-data` or the ship dates): only the key's spelling (`CARS_RE`).

**CC v7.19, `RoomGroups`** wraps the `CustomRoomsSet` as
`CustomRooms.admin` (`base()`, `entries()`, `get()`, and the set's
`admin` / `players` / `clubs` through `__getattr__`). For each entry with
`cars` that isn't a club round (`round` set: clubs check their own
groups):
1. `CLUBS[0].group_ready(key)` (cached 1 s): a `PRR_` key, in
   `--omp-data`, with a ship date (`--clubs-groups-shipped`, loaded at
   start since v7.19, then hourly as before) and an asset list offered
   since (or kept in `uptake_ready`). `--clubs off`: not usable ("car
   groups need clubs (--clubs off)").
2. Not usable: the entry is dropped from every CC view (API, ROOMS panel,
   popups, Join, `--custom-rooms-cars`, StartMatch), and CC logs once per
   (entry or repeating entry, key, why):
   `custom rooms: <id>: cars <key> not a shipped group, skipped (<why>)`.
3. Usable: a copy with `league` = `CLUBS[0].pay(key)` (the band of the
   group's highest stock PR: C up to 50, B up to 80, A above), so
   StartMatch pays that league.

`update_cars()` writes the group's cars (`OMP_GROUPS[0][key]`) for such an
entry, as for club rounds since v6.89. `create()` calls it at once, so MP
has the list before anyone joins.

**`CustomRooms.follow(member, now)`** returns `(league, entry id, group)`
(v6.80 gave `(league, entry id)`): group = the entry's `cars` or None.
Same three cases (MP has them in an open room; their newest site Join
for a room still waiting; private rooms that list them from
`CUSTOM_FOLLOW_EARLY_S` 600 s before they open, when they share one
league **and group**). Club round entries are skipped (clubs' `window()`
covers them).

**10536 handler:** when `follow` has a group, the league passed to
`OmpLeagues.serve` is None (the member's own league stays served, so
their Race Now and public rooms don't move), and unless a club round
window applies the reply is built as for a club round:
`schedule_reply(..., league=<payout league>, group=<key>)`: fields 4-6
are the group key, field 32 the payout league. Log:
`(custom room <id>: group <key> served, pay league <n>)`.

**Lists:** `/prr/api/rooms` items and `me/rooms` room views add `"cars"`
(key or null) and `"group_name"` (`group_title()`: `PRR_F1_2020` →
`F1 2020`), and `"class"` is the group's name for such rooms. The ROOMS
panel row reads `Track - N laps - F1 2020 - …` and never ends in "pick X
first" for a `cars` room.

**Site Join (`me/rooms/join`) of a `cars` room** (not a club round):
`club_build_ok(member)` (strict): every phone of the link group seen
since CC started is Android ≥ `--rr3-link-build` or an iPhone with
`--omp-groups-ios-build` and `--omp-contact-ios-build`; else 409 with the
reason ("this room's car group needs Android b62 or later (you have
b61)"). #1532 named clubs' `member_group`; clubs v1.5 (CC v7.18) removed
that per-member asset check (a shipped group is on every phone that can
reach online), so the build check is what is left of it.

**MP v0.58:**
- `join_custom`: an entry with `cars` whose id has no list in
  `--custom-rooms-cars` (CC skipped it) gets 47, logged
  `refused: its car group <key> is not served (not a shipped group)`.
  Without `--custom-rooms-cars` nothing changes.
- Car refusals name the group: `car N is not in the custom room's car
  group PRR_X` (`custom_cars_label`); the open line says `car group
  PRR_X` instead of `league N`.
- The v0.51 public league check never ran for custom rooms; unchanged.

Tests: `tools/tests/rr3_cc_custom_rooms_test.py` (v1.6 entry checks, CC
v7.19 group rooms through `answer_for`, MP v0.58),
`tools/tests/rr3_cc_player_rooms_test.py` (the form and create).

### 2e. Race sessions (v1.7, MP v0.62, CC v7.29; issue #1524)

Keys `phases`, `grid`, `fill` (v1.8: `member_cars`, a session's car per
driver, decision 24) and the fourth file
`data/rr3-custom-rooms-sessions.json` (`SESSION_ENTRIES_MAX` 200): the
checks, `phase_at()`, `race_open()` and what MP and CC do with them are in
[sessions-details.md](sessions-details.md) §3-§5.

## 3. MP (`rr3_mp_server.py` v0.43, v0.44)

**Flags:** `--custom-rooms`, `--custom-rooms-live`, `--custom-rooms-cars`
(defaults in `data/`). Rooms run only on the game port.

**State:** `Server.custom` = {entry id: {`entry`, `link`, `key`, `rooms`,
`ended`}}; `Server.custom_links` = {link room id: entry id}. Each room is
a `Room` with `private = True`, `owner = None`, kind 3 and the new fields
`custom` (entry id), `custom_index` (0 = the first room, 1+ = overflow),
`custom_state` (`open`, `started`, `closed`) and `custom_at` (Unix time of
the last state change).

**Tick (`custom_tick`, every `tick()`):**
- An entry with `open ≤ now < end` and no state yet gets a state: a random
  pass key and its first room (random room id ≠ 0, not used by any other
  room). The first room's id is the entry's **link** id. `end` is `start`,
  or `open + --private-ttl` without `start`.
- An entry still in the file gets the admin's latest settings until it ends.
- `start` reached: `custom_start` on each open room (below); the entry ends.
- No `start` and `end` reached: each open room closes ("not full N s after
  it opened"); the entry ends.
- The entry left the file: its open rooms close ("its entry was removed
  from the admin file"); the entry ends.
- An ended entry is forgotten `CUSTOM_KEEP_S` (30 min) later.
- The live file is written when something changed.

**Join (39, `join_custom`):** a 39 whose room id is a link id. Refused
with 47 and a log line when: the key is wrong; the entry ended; another
phone of the joiner's link group is in a room (v0.40 rule); the entry is
`private` with `members` and the joiner (or its link group) isn't listed.
The served league is **not** checked. Seat: the joiner's own open room of
the entry, else the first open room with a free seat, else a new
**overflow** room (same key, new room id; log "opened as overflow"). The
link stays the entry's first room id for everyone.

**Roster bytes (v0.56, #1112):** a free seat also needs the joiner's slot
to keep the room's roster at or under 502 bytes (`roster_over()`; 11 +
per slot 22 + name length; custom rooms are private, so no class bit;
multiplayer-details.md §5n). A room with a seat under `size` that fails
it is passed over: its `size` is set to its phone count, the live file
is written, and `fill()` runs (a room without `start` locks once every
car is in; a room with `start` waits for it). Log: `custom room X/i (id):
join from A (member M) over the roster bytes (S/502): size 22 -> 10`.
Then the next room, an overflow room (`opened as overflow: the entry's
rooms are full (roster bytes)`), or, with `"overflow": false`, 47
(`refused: room full: roster bytes (no overflow)`).

**Race Now (36, v0.44, #1109 D3):** `join()` asks `race_now_entry`
first, after the link-group check. An entry is picked when:
- MP holds it and it hasn't ended (from `open` until `start`, or until
  `open + --private-ttl` without `start`, as `custom_tick` ends it);
- it has `race_now` true and is public;
- its `league` is the phone's `league_of` (the served league from
  `--omp-leagues`; league 1 without one);
- and the 36's event is an OMP event (`omp_event`; selector joins never).

The first such entry in the admin file wins. `join_race_now` then refuses
a lobby car already sent that isn't in the entry's cars (47, log "Race
Now join from … refused: car N is not in the custom room's league L
cars"), else `seat_custom` seats it as a 39 would (own open room, first
room with a free seat, else an overflow room), log "member M joined by
Race Now (event E) (n/size)". The event id is not stored or compared: the
roster (6, 8) has no event, 59 for a private room counts its room, and
CC's `room_for` matches by members, so a room can mix events 5000, 5001
and a link join's 6001. A car sent later is checked as for link joins.
The "opened" log line adds ", takes Race Now joins". An "any league"
option was left out: the car check would refuse other leagues' cars.

**Car (4):** in an open custom room, a car not in `--custom-rooms-cars`'s
list for the entry gets 47; the phone leaves the room (log "car N is not
in the custom room's league L cars"). No list: any car. "No car" (-1) is
never refused.

**Start:**
- With `start` (`custom_start`): phones still without a car get 47 (a
  roster without cars crashed both phones, v0.27). Then a room with
  `min_players` phones or more is locked (roster 6, then 8 after
  `--start-delay`, as every room) and logged "started with N phone(s)";
  otherwise it closes "below the minimum at the start (n of m phone(s))".
  A full room waits for `start`; the next joiner overflows.
- Without `start`: `fill()` uses the invite rule (v0.27): full and every
  car picked, then lock.

**Kept apart:** `status()` leaves custom rooms out of `rooms`, `in_rooms`,
`searching` and `room_list` and adds `"custom": {"rooms", "players"}`;
`record_lap` and `lap_line` write nothing for them; replays: since MP
v0.64 (#1565) `replayable` takes every custom room but a session's
Practice and Qualy runs (v0.43-v0.63: club rounds only), and its file has
`"private": true` (custom rooms are private); the roster's class bit 11 is never set
(private).

**Live file:**

```json
{"version": "0.43", "updated": 1795909801, "host": "203.0.113.9", "port": 62001,
 "rooms": [{"entry": "sat-1128", "room": 123, "link": 123, "key": 456, "state": "open",
            "index": 0, "members": [1001, 910001], "ready": [1001], "league": 1, "track": 26,
            "laps": 3, "size": 8, "start": 1795910400, "expires": 1795910400,
            "changed": 1795909800}]}
```

`host` is MP's `--game-host` (null without it: CC then builds no link).
`members` are the member ids of the room's phones still connected,
`ready` those with a car. v0.44 writes the same fields (Race Now
members are listed like link joiners). v0.68 (#1651) adds `"seats":
[[member, unix], ...]`: every member MP seated in the room (39 or Race
Now), with the time of their last seat (seconds, 3 decimals), kept after
a 47 or a leave while the room is in the file. CC v7.35 reads a seat it
never saw in `members` as one (the room it keeps serving after a 47),
unless the member queued a site Join after that time.

## 4. CC (`rr3_cc_server.py` v6.60, v6.64, v6.68)

**Flags:** `--custom-rooms`, `--custom-rooms-live`, `--custom-rooms-cars`.

**`race_now` (v6.68, #1109 D3):** each `/prr/api/rooms` entry has
`"race_now": true|false` (the admin file's; false when unset). StartMatch
is unchanged: a room of Race Now joiners is found by its members like
any custom room and gets the entry's track, laps, contact and payout.
`CUSTOM_ROOMS[0]` is a `CustomRooms` (None with `--custom-rooms off`).

**Cars file (`update_cars`):** at start and on the 15 s timer, `{entry id:
room_cars(schedule, league, now)}` (the event's `leagues` / `ios_leagues`
groups of that league, needs `--omp-data`). Written only when it changes.
An entry with no group is left out (MP: any car).

**StartMatch (`start_match_reply`):** `CustomRooms.room_for(ids, now)`
looks for a live room in state `started`, changed at most
`SELECTOR_START_S` (10 min) ago, whose `members` equal the request's
member ids (else the newest holding them all). When found (checked before
the selector rooms):
- track and laps are the entry's;
- field 4 (payout league) is the entry league's (lib numbering 3/2/1);
- contact: `true` = on when every starter's build has it (`omp_contact`),
  `false` = off, null = the week's rule;
- the open match gets `room`, `room_name`, `room_private` and is
  `private` (unrated) unless the entry is `rated`;
- the log says `custom room <id> (unrated)` or `(rated)`.
An entry removed from the file after its start still gives the live
room's track and laps, unrated.

**Results:** the settled record keeps `room`, `room_name`, `room_private`.
`race_head` (results pages) adds `"room": <name>` for a public entry.

**`GET /prr/api/rooms`** (public, no login, `max-age=15`, the public rate
limit): `{"rooms": [...], "now"}`, soonest first. Private entries are
never listed. Each item: `id`, `name`, `track`, `track_name`, `laps`,
`league`, `class` (the event's `league_titles` entry, else "C/B/A
League"), `open`, `start`, `size`, `min_players`, `rated`, `state`
(`upcoming` before `open`; `open` while MP holds an open room; `opening`
in the window before MP wrote one; `started` or `closed` up to 30 min
after the window), `rooms` (`players`, `ready`, `state` per open or
started room; counts only, no member ids), `link` and `intent` (only
while `open`). The link is
`rr3://MultiplayerInvite/<host>:<port>:<link id>:<key>:6001:1`: event 6001
and int 6 = 1 as the invite link tested in game on 2026-11-09 (the game
checks a car for `event % 100`).

**Room popup (10748), v6.64 (#1109: an invite popup):**
`news_items(member, now, build, ios)`, for each entry the member is a
target of: one with a `notice` (a private entry only to its `members`,
nobody without a list), or one they queued from the site (Join, below).
- **When:** inside the window (`open` .. `start`, or MP's `expires`), at
  every game start (10748) until the member is in one of the entry's MP
  rooms (`members` of an open or started room in the live file). Each
  offer is counted per (entry, member) in memory and gets a new item id,
  `0x70000000 + (crc32(id) + 0x9E3779B1 × (k + salt)) % 2^28`, as invite
  re-offers do (#1072 A2): the game shows an id once. `salt` is random per
  CC start, so a restart doesn't reuse ids already shown. (v6.60–v6.63:
  once per member, id `0x70000000 + crc32(id) % 2^28`.)
- **Title:** the room's name. **Text:** `<track>, <N> laps, starts HH:MM
  UTC.` (or `starts when the room is full.`), then the `notice` if any,
  then the way to join per build:
  - **b62+** (`rr3_link_build`: label `PRR bNN-` with NN ≥
    `--rr3-link-build`, default 62, the first build with `rrtv-link@v2`):
    "Tap VIEW CONTENT, then CONFIRM, to join." String 2 = the room's
    `rr3://` link. Such a phone gets the popup only while MP holds the
    room open (no link before that).
  - **Older Android builds:** "To join, open site.example.org > Rooms and
    tap Join via Chrome. Build b62 or later joins in game." No link.
  - **iPhones:** "To join, open site.example.org > Rooms and tap Join." No link.
    CC v6.65: an iPhone whose label is `PRR iNN-` with NN ≥
    `--rr3-link-ios-build` (default 0: none) is treated as b62+ above.
- Merged into the news room answer after `--news` and `--news-test`,
  before invites. Log: `room notice: sat, rated, 1 again`.

**News-poll builds (v6.67, #1109, analysis/custom-rooms.md §8):**
`news-poll@v1` (b62) sends 10748 again each time the game's browser
closes and clears the game's once-per-session popup latch. After that the
game shows only the **first** item it hasn't shown yet, and a 10748 is no
longer always a game start. For a phone whose label is `PRR bNN-` with
NN ≥ `--news-poll-build` (default 62; 0 = none; Android only;
`news_poll_build`):
- **Order:** room popups (the member's queued Join first, then notices),
  friend invites, the login code, then `--news` and `--news-test`. Older
  builds keep the old order.
- **Hold:** an entry offered to the member less than `--news-poll-hold-s`
  (default 120 s) ago keeps its last id, so the game doesn't show it again
  at every browser close (it shows it only if it hasn't yet). After the
  hold, or when the member taps Join on the site after that offer, the
  next 10748 gives a new id. Log: `room notice: rated, sat, 1 again, 1
  kept`. Friend invites get the same hold (`offered_at` per invitee in the
  invites file). Older builds: a new id at every 10748, as before.

**Site Join (v6.64), login (cookie):**
- `GET /prr/api/me/rooms` → `{"join", "build", "queued", "game_build"}`.
  `join` comes from the member's latest build label (`MEMBER_BUILDS`, kept
  in memory from each sync): `game` (b62+; v6.65: or `iNN` at or above
  `--rr3-link-ios-build`), `ios` (an older `iNN` label),
  `chrome` (an older Android build, or none seen since CC started).
  `build` is e.g. `"b62"` or null; `queued` the entry ids they queued that
  are still open and that they aren't in yet.
- `POST /prr/api/me/rooms/join {"id"}` (header `X-PRR: 1`) queues the
  entry's popup for the member: 200 `{"ok": true, "queued", "text": "Open
  or restart RR3 to join", "close": false}`, the same for a repeat (still
  one popup per start). v6.67: a repeat re-arms the queue (time = now), so
  a news-poll build gets a new popup id at its next 10748; for a member
  whose latest build has `news-poll@v1` (`member_news_poll`) `"close"` is
  true and the text "Close this page: the room pops up in the game". 404 for an unknown or private entry; 409 for a `chrome`/`ios`
  member ("joining in game needs build b62 or later", with `join`), a
  member already in the room, a closed window; 400 for a bad body; 401
  without login. Queued joins live in memory and are dropped when the
  entry closes or leaves the file.
- `GET /prr/api/rooms` also gives `"game_build"` (the
  `--rr3-link-build` number) for the site's texts; v6.65 adds
  `"game_build_ios"` (`--rr3-link-ios-build`) here and in `me/rooms`.
  v6.67: `me/rooms` adds `"close"` (`join` is `game` and the latest build
  has `news-poll@v1`).

**Login for the ROOMS tab (v6.67, §8.4):** `GET /prr/login?…&next=rooms`
(sent by `prr-login@v5`'s `login_rooms`) redirects to `/prr/#rooms`, also
for the same tap while logged in; a failed login goes to
`/prr/?login=failed[&reason=…]#rooms`. `next` is checked against a fixed
list (`LOGIN_NEXT`: only `rooms`); anything else is ignored.

**The join link (v6.77, v6.79):** `rr3://MultiplayerInvite/<host>:<port>:<room>:<key>:<event>:<size>`.
The last field is the room's size from MP's live file (v6.79; 1 until
v6.78). The game stores it as the room capacity (`omp+0x594`) and, in
car select, ends the match with "Online matchmaking failed" when the
players in the room equal it and nobody else is there (0x149bc48 →
0x149bde0), so with 1 every phone joining alone failed 11 ms after its
join (test 2026-11-29). The event is `event = (week % 10) × 1000 + 1`, the week being the id CC sends
that moment in 10536 field 2 (`custom_link_event`). The game's invite
handler (0xf790ac) drops a link without any message unless:
- `event % 10 == 1` (0xf79870);
- the hundreds digit is the server env, 0 on our servers (0xf798bc);
- the thousands digit is the phone's schedule week id % 10 (0xf798d4..0xf79924).

v6.60 to v6.76 sent the fixed 6001, the week digit of the 2026-11-09
invite test. In the first in-game room test (Tom, 2026-11-28, b62, week
2968) ROOMS › JOIN, the site's Join and the popup's VIEW CONTENT all did
nothing and MP got no 39. A phone that still holds last week's schedule
drops the link the same way until it syncs. Research:
`analysis/custom-rooms.md` §10.

**The game port's build gate (MP v0.48):** a link join connects to the
game port directly. MP's gate there wanted a hello on the master port
from the same address within 15 minutes (`BuildGate.check_cached`), which
a link join never sends. v0.48: when the master has no label for the
address and `--admit-file` is set, the label CC admitted the address
with is used if the allowlist allows it, and remembered. First room test
(2026-11-28): CONFIRM → "online matchmaking failed", MP log `OMP game
port denied build unknown from …`, no 39.

### 4b. Player rooms (CC v6.78, issue #1227)

**Flag:** `--custom-rooms-players` (default
`data/rr3-custom-rooms-players.json`; `off` = no player rooms). CC is the
only writer (`PlayerRooms`: in memory, saved `.tmp` then renamed, mode
0644). `CustomRooms.admin` is a `CustomRoomsSet` of the admin file and the
player rooms, so every other part (API, ROOMS panel, cars file, popups,
StartMatch) treats a player room as a room.

**Entry:** `{"id": "p-<member>-<unix s>", "name": "<username>'s room",
"open": <now>, "start": null or a time, "track", "laps", "league",
"cars" (v7.19: the group; league = its payout league), "size", "min_players": 2, "private", "members": null or [creator +
friends], "rated": false, "contact": null, "notice": null, "race_now":
false, "owner": <member>}`.

**`GET /prr/api/me/rooms`** adds:
- `own`: the member's room still waiting (window open and no room of it
  started), else null;
- `invited`: private rooms a friend put them in, still waiting;
- `create` (v7.19, #1532): `{"allowed", "tracks": [{"track", "name",
  "size"}], "groups": [{"key", "name", "cars", "league"}], "laps": [1,
  20], "size": [2, 22, 8], "start": [120, 7200]}`; tracks = clubs'
  `ctx.tracks` (`TRACK_IDS` with grid seats, less track-names.csv
  `online=no`; names from track-names.csv), sorted as the Clubs page,
  size = min(22, grid seats); groups = `CLUBS[0].ready_groups()` sorted
  by name, league = payout league. Both empty with `--clubs off`.
  (v6.78-v7.18: `"leagues": [{"league", "class", "tracks": [{"track",
  "name", "laps"}]}]`, the unlocked leagues and their three races this
  week.)
- `friends`: `[{"member", "name"}]`; `admin`: `--lb-admins`.

**`POST /prr/api/me/rooms/create`** `{"cars", "track", "laps", "size",
"start", "private", "members"}` (v7.19; `league` is no longer read).
Refused, with a reason: player rooms off (404); not Android with in-game
join (`member_join` "game", label `b…`; 409); a room already waiting
(409, with its id); 30 open (503); 10 in 24 h (429); a field of the wrong
type or no `cars` (`cars?`), a group not in `create`'s groups ("pick one
of the shipped car groups"), a track not in its tracks ("pick one of the
online tracks"), laps outside 1-20, size outside 2 to the track's
`size` ("players: 2 to 14 on this track"), a start not 120 s to 2 h
ahead, a private room with no friend or a non-friend (400); a link group
phone on an older build (`club_build_ok`, 409). Made: the entry is
written, the cars file updated, the creator's popup queued (`queued`),
and the answer is the Join's (`text`, `close`). Log: `created <id>: track
T, N lap(s), group K (pay league L), size S, …`.

**`POST me/rooms/close`** `{"id"}`: the creator's own room, before a room
of it started (409 after). **`POST admin/rooms/delete`** `{"id"}`
(`--lb-admins`): any player room. Both remove the entry and its queued
popups; MP then closes an open room ("its entry was removed from the
admin file"). A started race is not stopped.

**Pruning:** `update_cars` (15 s timer) removes player entries an hour
after their window ended. `/prr/api/rooms` items get `"player": true`.
`me/rooms/join` also takes a private entry for its `members`.

**MP v0.49:** `--custom-rooms-players` (same default), read with the admin
file through `CustomRoomsSet` (`rr3_custom_rooms.py` v1.3; the players
file may hold 300 entries). Nothing else changed.

Test: `tools/tests/rr3_cc_player_rooms_test.py`.

**Clock sync after the phone's own Abort (MP v0.49):** in the room test of
2026-11-29 the phone connected to the game port, synced its clock twice,
sent Abort (reason 1), then went on with another ClockSync on the same
address. MP had forgotten the connection and ignored it, and the game said
"Online matchmaking failed". Since v0.24 MP restored a just-aborted
connection only on Data with its id. Now a ClockSync or Ping from that
address within `RECONNECT_S` (10 s) is answered; Data restores the
connection as before. Two other attempts aborted 0.1 s after InitAck with
no clock sync; their cause is not known yet (lib trace pending).

**The phone's 30 s launch timer (MP v0.50):** a link join arms the
phone's launch timer for 30 s at CONFIRM, and when it runs out the phone
leaves with "You have been disconnected from this online match", car
picked or not (test 2026-11-29: exactly 30.0 s). MP now sends message 61
with set 0 (`clear_countdown`, 10 bytes) to a phone right after seating it
in a custom room, before anything else; the room's own countdown (61 set
1) arms it again when the race starts. Research: `analysis/custom-rooms.md`
§12.

**The room's league (CC v6.80):** car select shows the league of the
phone's last schedule answer (10536 field 32), and MP refuses a car outside
the room's league ("taken out: car 576 is not in the custom room's league 1
cars", test 2026-11-29). CC now serves a member the room's league
(`CustomRooms.follow`, through `OmpLeagues.serve` as for invites, only when
that league is unlocked for them):
1. while MP has them in an open room of the entry;
2. after their site Join, for a room still waiting;
3. for private rooms that list them, from 10 minutes before the room
   opens until it starts, when those rooms share one league.

The served league also decides their Race Now league meanwhile, as for
invites. A public room joined from the in-game ROOMS tab can't be known in
advance (the panel's JOIN reaches no server, and the forced schedule sync
of `omp-league@v3` is bundled with other subsyncs, so it can't be told
apart): the panel row then ends in "pick C League first" when the room's
league isn't the member's, and `me/rooms` gives `league` for the same hint
on the site. Test: `tools/tests/rr3_cc_player_rooms_test.py`.

## 5. Site

`tools/prr_site/index.html`: a `#rooms` box above the tabs, shown while
`/prr/api/rooms` lists an entry, polled every 15 s while the page is
visible; countdowns tick every second. While logged in, each poll also
reads `/prr/api/me/rooms` (v6.64) and Join follows its `join`:
- `game`: for an `open` or `opening` room, a **Join** button that POSTs
  `me/rooms/join`; a queued room shows "Open or restart RR3 to join"
  instead. No link at all.
- `ios`, or a non-Android browser: the plain `rr3://` link.
- `chrome`, or logged out: as the Invites card: "Join via Chrome" in the
  game's browser (`externalbrowser://…#join=<link>&room=<name>`, which
  shows a one-room Join box in Chrome), the `intent://` link on Android
  Chrome (plus "other link"), then a line: "Update to build b62 or later
  to join in game" (an older build seen), "open the game once, then
  reload this page" (no build seen since CC started), or "log in to join
  in game" (logged out).

**Race Now (v6.68):** a room with `race_now` adds a line while it is
upcoming ("Once it opens, you can also just tap Race Now …"), opening or
open ("Or just tap Race Now in Online Multiplayer if your league is
<class>: you land in this room."). The card's footnote says rooms that
say so take a plain Race Now tap from their league, on any build.

**Group rooms (CC v7.19, #1532):** the Create a room form has **Cars**
(`create.groups`: "F1 2020 (2 cars)"), **Track** (`create.tracks`; the
Players field's max follows the track's `size`), Laps, Players, Start and
Private; no League. The body sends `cars` instead of `league`. Room rows
show `group_name` + " cars" instead of the class (`roomCars`), and the
"This room races … cars; your league is …" hint is left out for a room
with `cars`.

The Invites card follows the same `join`: for `game` each invite shows
"Open or restart RR3 to join" (its popup carries the link from b62) and
no Chrome link.

**No restart (CC v6.67):** when `me/rooms` (or the Join answer) says
`"close": true` and the page is in the game's browser, a successful Join
shows the text and a **Close** link, then goes to `close://` after 1.2 s.
The browser closes through EA's own path, `news-poll@v1` sends 10748, and
the queued room's popup (first in the answer) shows. Queued rooms and
invites there say "Close this page: it pops up in the game", with the
same Close link. The address `#rooms` hides the tabs and shows the card
alone.

## 6. Deploy

MP first, then CC (CC answers nothing special until MP writes the live
file). Both find the files in `data/` by default; no new flag is needed
on the box. Nothing changes until an entry is added to
`data/rr3-custom-rooms.json`. MP needs `--game-host` (the box has it) for
the join link.

v0.58 / v7.19 / `rr3_custom_rooms.py` v1.6 (#1532): copy
`rr3_custom_rooms.py` with both servers (MP imports `GRID_SEATS` from
it). MP first, then CC; no new flags or files. CC needs `--clubs` on for
any group (it is on the box). Existing admin entries with `size` over 22
(or over the track's grid), on track 29 or 143, or with `cars` and
`race_now`, are now skipped and logged by both servers: check
`data/rr3-custom-rooms.json` before the restart. Open player rooms made
by CC v7.18 or older (no `cars`) keep working as league rooms.

v0.44 / v6.68 (#1109 D3): MP first, then CC; no new flags or files.
Race Now changes only for an entry with `"race_now": true`, while it is
open.
