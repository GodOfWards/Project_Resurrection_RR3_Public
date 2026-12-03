#!/usr/bin/env python3
"""Custom rooms and scheduled sessions: the admin file (issue #1109, option A).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

One module that both servers import: rr3_mp_server.py makes the rooms,
rr3_cc_server.py answers their StartMatch, lists them on the site and sends
the notice popup. Both read the same admin file, ``data/rr3-custom-rooms.json``
(an admin edits it on the box; tools/rr3-custom-rooms.example.json):

    {"rooms": [{"id": "sat-1128", "name": "Saturday Night Race",
      "open": "2026-11-28T23:50:00Z", "start": "2026-11-29T00:00:00Z",
      "track": 26, "laps": 3, "league": 1, "size": 8, "min_players": 2,
      "private": false, "members": null, "rated": false, "contact": null,
      "notice": "Saturday race at 21:00 (UTC-3): join from the site from 20:50."}]}

Times are UTC (ending in "Z"). Defaults: size 8, min_players 2, rated
false, private false, members null (anyone with the link), contact null
(the week's setting), start null (the room starts when it is full and
every car is picked), notice null (no popup). A bad entry is logged and
skipped; a bad or missing file is no rooms. Nothing here writes a file.

"race_now": true (default false; public entries only) lets MP v0.44 seat
Race Now joins from the entry's league in the entry's room during its
window (#1109 D3).

v1.0 (#1109): first version. TRACK_IDS moved here from rr3_cc_server.py
(the tracks the schedule may name), so both servers check `track` alike.
v1.1 (#1109 D3): the "race_now" key (true or false, default false; true
only on a public entry).
v1.2 (#1218): repeating entries. "every": N (seconds, 300-86400) repeats
the entry: start number k is start + k x N and its room opens at open +
k x N (so start - open is the lead time, at most N). "until" (a UTC time,
optional) is the last start allowed. "races": [{"track", "laps"}, ...]
(1-12, only with "every") replaces track / laps and is used in turn, one
per start. A repeating entry needs a start and has no notice (a popup
per start would be spam). CustomRoomsFile.entries() gives one plain entry
per start near now (EXPAND_PAST_S after its start to two periods before
its open), with the id "<id>-<MMDDHHMM of the start, UTC>" and "repeat_of":
"<id>"; everything that reads entries sees ordinary rooms.
v1.3 (#1227): player rooms. A second file, data/rr3-custom-rooms-players.json
(written only by rr3_cc_server.py v6.78 from the site's Create room), holds
rooms players made, in the same format plus "owner" (the creator's member
id). CustomRoomsSet joins the admin file and the players file: entries()
gives both, an admin entry winning on an id clash. The players file may
hold PLAYER_ENTRIES_MAX entries (ended ones stay up to an hour).
v1.4 (#1238): expand() takes a float now (the servers pass time.time())
and works in whole seconds. v1.2-v1.3 raised TypeError once a repeating
entry was more than EXPAND_PAST_S past its first start (range() got a
float), which stopped MP's timers and CC's timer thread.
v1.5 (#1269, clubs v1): club rounds. A third file,
data/rr3-custom-rooms-clubs.json (written only by rr3_cc_server.py: each
club round from 24 h before its start until an hour after it ended),
joined by CustomRoomsSet with the admin and players files (ids "c-..."
never clash; an admin entry, then a player entry, wins on a clash). The
file may hold CLUB_ENTRIES_MAX entries. Three new keys, for every file:
"cars" (null or a car group key, the room's own group instead of the
league's this week), "round" (null or {"club", "champ", "round"}, whole
numbers above 0: CC files the race under that round) and "overflow"
(default true; false: a join to a full room is refused, never seated in
an overflow room).
"""
import calendar
import json
import os
import re
import time

VERSION = "1.5"

# Track ids the game's schedule lookup finds (0x1422da4); moved from
# rr3_cc_server.py v6.59 (which imports it from here since v6.60).
TRACK_IDS = frozenset([21, 22, 24, 26, *range(29, 33), *range(38, 48), *range(49, 58), 59, 60,
                       62, *range(64, 105), *range(111, 117), 122, *range(126, 129), 130,
                       *range(133, 137), *range(139, 170), *range(171, 217)])

ROOM_MAX = 43                   # the game's lobby slots
LEAGUES = 3                     # our numbering: 1 = C, 2 = B, 3 = A
DEFAULTS = {"start": None, "size": 8, "min_players": 2, "private": False, "members": None,
            "rated": False, "contact": None, "notice": None, "race_now": False,
            "every": None, "until": None, "races": None, "owner": None,
            "cars": None, "round": None, "overflow": True}                     # v1.5 (#1269)
KEYS = {"id", "name", "open", "start", "track", "laps", "league", "size", "min_players", "private",
        "members", "rated", "contact", "notice", "race_now", "every", "until", "races", "owner",
        "cars", "round", "overflow"}
PLAYER_ENTRIES_MAX = 300                # v1.3 (#1227): entries the players file may hold
CLUB_ENTRIES_MAX = 500                  # v1.5 (#1269): entries the clubs file may hold
CARS_RE = re.compile(r"[A-Za-z0-9_]{1,64}")     # v1.5: a car group key (onlinemp.dat)
ROUND_KEYS = ("club", "champ", "round")         # v1.5: a club round's numbers
EVERY_MIN, EVERY_MAX = 300, 86400       # v1.2 (#1218): seconds between a repeating entry's starts
RACES_MAX = 12                          # v1.2: races a repeating entry rotates through
REPEAT_ID_MAX = 31                      # v1.2: a repeating entry's id (40 less "-MMDDHHMM")
EXPAND_PAST_S = 3600                    # v1.2: a start stays an entry this long (MP and CC still need it)
EXPAND_AHEAD = 2                        # v1.2: starts listed before their room opens, in periods
ID_RE = re.compile(r"[A-Za-z0-9_-]{1,40}")
TIME_RE = re.compile(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)(?::(\d\d))?Z")
NAME_MAX, NOTICE_MAX = 60, 200
ENTRIES_MAX = 50


def parse_time(text):
    """Unix seconds of a UTC time "YYYY-MM-DDTHH:MM[:SS]Z"; ValueError else."""
    m = TIME_RE.fullmatch(text) if isinstance(text, str) else None
    if not m:
        raise ValueError(f"{text!r} is not a UTC time like 2026-11-28T23:50:00Z")
    y, mo, d, h, mi, s = (int(x or 0) for x in m.groups())
    t = time.struct_time((y, mo, d, h, mi, s, 0, 0, 0))
    try:
        time.strptime(text[:10], "%Y-%m-%d")        # a real date
    except ValueError:
        raise ValueError(f"{text!r}: no such date") from None
    if h > 23 or mi > 59 or s > 59:
        raise ValueError(f"{text!r}: no such time")
    return calendar.timegm(t)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_entry(e, track_ids=TRACK_IDS):
    """(entry, None) with defaults filled and times as Unix seconds
    ("open", "start"), or (None, why) for an entry that can't be used."""
    if not isinstance(e, dict):
        return None, "not an object"
    extra = sorted(k for k in set(e) - KEYS if not str(k).startswith("_"))
    if extra:
        return None, f"unknown key(s) {', '.join(map(str, extra))}"
    r = dict(DEFAULTS)
    r.update({k: v for k, v in e.items() if k in KEYS})
    if not isinstance(r.get("id"), str) or not ID_RE.fullmatch(r["id"]):
        return None, "id: 1-40 letters, digits, - or _"
    if not isinstance(r.get("name"), str) or not 1 <= len(r["name"].strip()) <= NAME_MAX:
        return None, f"name: 1-{NAME_MAX} characters"
    r["name"] = r["name"].strip()
    try:
        r["open"] = parse_time(r.get("open"))
        r["start"] = None if r["start"] is None else parse_time(r["start"])
    except ValueError as x:
        return None, f"time: {x}"
    if r["start"] is not None and not r["open"] < r["start"]:
        return None, "open must be before start"
    if r["every"] is None:                  # v1.2 (#1218)
        if r["until"] is not None or r["races"] is not None:
            return None, "until and races need every"
    else:
        if not is_int(r["every"]) or not EVERY_MIN <= r["every"] <= EVERY_MAX:
            return None, f"every: {EVERY_MIN}-{EVERY_MAX} seconds"
        if r["start"] is None:
            return None, "every needs a start (the first one)"
        if r["start"] - r["open"] > r["every"]:
            return None, "every: start - open (the lead time) can't be longer than every"
        if len(r["id"]) > REPEAT_ID_MAX:
            return None, f"id: at most {REPEAT_ID_MAX} characters with every"
        if e.get("notice") is not None:
            return None, "notice: not with every (a popup per start)"
        try:
            r["until"] = None if r["until"] is None else parse_time(r["until"])
        except ValueError as x:
            return None, f"time: {x}"
        if r["until"] is not None and r["until"] < r["start"]:
            return None, "until must not be before start"
        races = r["races"]
        if races is not None:
            if "track" in e or "laps" in e:
                return None, "races: instead of track and laps, not with them"
            if not isinstance(races, list) or not 1 <= len(races) <= RACES_MAX:
                return None, f"races: a list of 1-{RACES_MAX} {{track, laps}}"
            for x in races:
                if (not isinstance(x, dict) or set(x) != {"track", "laps"} or not is_int(x["track"])
                        or x["track"] not in track_ids or not is_int(x["laps"]) or not 1 <= x["laps"] <= 99):
                    return None, "races: each needs a known track id and laps 1-99"
            r["races"] = [{"track": x["track"], "laps": x["laps"]} for x in races]
            r["track"], r["laps"] = races[0]["track"], races[0]["laps"]
    if not is_int(r.get("track")) or r["track"] not in track_ids:
        return None, f"track {r.get('track')!r} is not a known track id"
    if not is_int(r.get("laps")) or not 1 <= r["laps"] <= 99:
        return None, "laps: 1-99"
    if not is_int(r.get("league")) or not 1 <= r["league"] <= LEAGUES:
        return None, f"league: 1-{LEAGUES} (1 = C)"
    if not is_int(r["size"]) or not 2 <= r["size"] <= ROOM_MAX:
        return None, f"size: 2-{ROOM_MAX}"
    if not is_int(r["min_players"]) or not 2 <= r["min_players"] <= r["size"]:
        return None, "min_players: 2-size"
    for k in ("private", "rated", "race_now", "overflow"):
        if not isinstance(r[k], bool):
            return None, f"{k}: true or false"
    if r["race_now"] and r["private"]:
        return None, "race_now: only for a public entry (private: false)"
    if r["contact"] is not None and not isinstance(r["contact"], bool):
        return None, "contact: true, false or null"
    m = r["members"]
    if m is not None and not (isinstance(m, list) and m and all(is_int(x) and x > 0 for x in m)):
        return None, "members: null or a list of member ids"
    if m is not None:
        r["members"] = sorted(set(m))
    if r["owner"] is not None and not (is_int(r["owner"]) and r["owner"] > 0):     # v1.3 (#1227)
        return None, "owner: null or a member id"
    if r["cars"] is not None and not (isinstance(r["cars"], str) and CARS_RE.fullmatch(r["cars"])):   # v1.5
        return None, "cars: null or a car group key (letters, digits, _)"
    rd = r["round"]
    if rd is not None:                                                                  # v1.5 (#1269)
        if not (isinstance(rd, dict) and set(rd) == set(ROUND_KEYS) and all(is_int(rd[k]) and rd[k] > 0
                                                                             for k in ROUND_KEYS)):
            return None, "round: null or {club, champ, round} (numbers above 0)"
        if r["every"] is not None:
            return None, "round: not with every"
        r["round"] = {k: rd[k] for k in ROUND_KEYS}
    n = r["notice"]
    if n is not None and not (isinstance(n, str) and 1 <= len(n.strip()) <= NOTICE_MAX):
        return None, f"notice: null or 1-{NOTICE_MAX} characters"
    if n is not None:
        r["notice"] = n.strip()
    return r, None


def check_rooms(data, track_ids=TRACK_IDS, limit=ENTRIES_MAX):
    """([entries], [(index or id, why)]) from the file's JSON. Bad entries
    and repeated ids are skipped; a file that isn't {"rooms": [...]} has no
    entries and one problem. v1.3: limit = entries kept at most."""
    if not isinstance(data, dict) or not isinstance(data.get("rooms"), list):
        return [], [("file", 'not {"rooms": [...]}')]
    out, bad, seen = [], [], set()
    for i, e in enumerate(data["rooms"]):
        r, why = check_entry(e, track_ids)
        label = e.get("id") if isinstance(e, dict) and isinstance(e.get("id"), str) else f"#{i + 1}"
        if r is not None and r["id"] in seen:
            r, why = None, "id used twice"
        if r is not None and len(out) >= limit:
            r, why = None, f"more than {limit} entries"
        if r is None:
            bad.append((label, why))
            continue
        seen.add(r["id"])
        out.append(r)
    return out, bad


def expand(entries, now):
    """v1.2 (#1218): the entries as rooms at time now (Unix s): a plain
    entry as it is; a repeating one ("every") as one plain entry per start
    k with open_k <= now + EXPAND_AHEAD x every and start_k >= now -
    EXPAND_PAST_S (and start_k <= until): id "<id>-<MMDDHHMM>", open and
    start moved by k x every, track / laps = races[k % len] when it has
    races, "repeat_of": "<id>", every / until / races None. v1.4 (#1238):
    now may be a float (time.time()); it is truncated to whole seconds."""
    now = int(now)
    out = []
    for e in entries:
        n = e.get("every")
        if not n:
            out.append(e)
            continue
        first = max(0, -((now - EXPAND_PAST_S - e["start"]) // -n))            # ceil
        last = (now + EXPAND_AHEAD * n - e["open"]) // n
        if e["until"] is not None:
            last = min(last, (e["until"] - e["start"]) // n)
        for k in range(first, last + 1):
            start = e["start"] + k * n
            race = e["races"][k % len(e["races"])] if e["races"] else {"track": e["track"], "laps": e["laps"]}
            out.append(dict(e, id=f"{e['id']}-{time.strftime('%m%d%H%M', time.gmtime(start))}",
                            open=e["open"] + k * n, start=start, track=race["track"], laps=race["laps"],
                            repeat_of=e["id"], every=None, until=None, races=None))
    return out


class CustomRoomsFile:
    """The admin file, read again when its mtime changes (at most once a
    second). entries() -> [entry]; each problem is logged once per read
    ("custom rooms: entry X skipped: why"). A missing file is no rooms,
    not logged; a file that isn't JSON keeps no entries and is logged.
    v1.2 (#1218): entries() expands repeating entries for the time now
    (default: clock(), the wall clock; tests set clock or pass now)."""

    def __init__(self, path, log=print, track_ids=TRACK_IDS, limit=ENTRIES_MAX):
        self.path, self.log, self.track_ids, self.limit = path, log, track_ids, limit
        self.mtime, self.checked, self.rooms = None, 0.0, []
        self.clock = time.time

    def entries(self, force=False, now=None):
        return expand(self.base(force), self.clock() if now is None else now)

    def base(self, force=False):
        """The file's own entries (a repeating one once, not expanded)."""
        if not self.path:
            return []
        now = time.monotonic()
        if not force and now - self.checked < 1.0:
            return self.rooms
        self.checked = now
        try:
            mtime = os.path.getmtime(self.path)
        except OSError:
            if self.mtime is not None:
                self.log(f"custom rooms: {self.path} is gone: no rooms")
            self.mtime, self.rooms = None, []
            return self.rooms
        if mtime == self.mtime:
            return self.rooms
        self.mtime = mtime
        try:
            with open(self.path) as f:
                data = json.load(f)
        except (OSError, ValueError) as x:
            self.log(f"custom rooms: {self.path} not read ({x}): no rooms")
            self.rooms = []
            return self.rooms
        self.rooms, bad = check_rooms(data, self.track_ids, self.limit)
        for label, why in bad:
            self.log(f"custom rooms: entry {label} skipped: {why}")
        self.log(f"custom rooms: {len(self.rooms)} entr{'y' if len(self.rooms) == 1 else 'ies'} from {self.path}")
        return self.rooms

    def get(self, entry_id):
        return next((r for r in self.entries() if r["id"] == entry_id), None)


class CustomRoomsSet:
    """v1.3 (#1227): the admin file and the players file as one source,
    with CustomRoomsFile's entries() / base() / get(). admin and players:
    anything with base(force) (a CustomRoomsFile, or CC's in-memory player
    rooms), or None. An admin entry wins over a player entry of the same
    id; entries() expands repeating entries at clock() or now.
    v1.5 (#1269): clubs, the club rounds file (the same kinds of source),
    after the other two (an earlier source wins on an id clash)."""

    def __init__(self, admin=None, players=None, clubs=None):
        self.admin, self.players, self.clubs = admin, players, clubs
        self.clock = time.time

    def base(self, force=False):
        out = list(self.admin.base(force)) if self.admin is not None else []
        ids = {e["id"] for e in out}
        for src in (self.players, self.clubs):
            if src is not None:
                more = [e for e in src.base(force) if e["id"] not in ids]
                out += more
                ids |= {e["id"] for e in more}
        return out

    def entries(self, force=False, now=None):
        return expand(self.base(force), self.clock() if now is None else now)

    def get(self, entry_id):
        return next((r for r in self.entries() if r["id"] == entry_id), None)
