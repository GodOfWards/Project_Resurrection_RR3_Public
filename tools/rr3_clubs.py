#!/usr/bin/env python3
"""Clubs, championships and rounds on the PRR site (issue #1269, phase 1
"v1 core"). Part of Project Resurrection's work on Real Racing 3. Not
affiliated with, endorsed or supported by Electronic Arts.

Club -> Championship -> Round (after iRacing's League -> Season ->
Session). Hosts (a role staff grant) create clubs; club admins run
championships whose rounds are scheduled custom rooms (rr3_custom_rooms.py
v1.5 "round" entries) that drivers join from the game's ROOMS tab.

rr3_cc_server.py (v6.89; v6.93 for v1.1) owns one Clubs object and calls it under its
server lock; nothing here opens a socket. The pure parts (checks,
classification, points, standings, the .ics feed) are plain functions so
tests can call them alone. Docs: docs/clubs.md and
docs/details/clubs-details.md.

Files (CC only):
- data/rr3-clubs.json (--clubs): everything, in memory, written by CC's
  data writer (DirtyFile: .tmp, then rename). encode() gives its text.
- data/rr3-clubs-log.jsonl (--clubs-log): one line per change, appended,
  never edited: {"t", "by", "action", "club", "champ", "round", "before",
  "after"}. It feeds "Changes by admins" on the pages.
- data/rr3-custom-rooms-clubs.json (--custom-rooms-clubs): each round as
  a room entry, from 24 h before its start until an hour after it ended
  (room_entries(), written by CC when it changes; MP v0.52 reads it).

v1.0 (#1269): first version.
v1.1 (#1269 follow-up, Tom 2026-12-02: "serve all tracks in the
championship page ... grabbing our existing groups + #1270 ones"):
- Tracks: names from tables/track-names.csv (load_tracks(..., table=)):
  circuit, course and time of day per track id ("Bathurst (night)"), so
  the 163 ids aren't "Bathurst Circuit (198)" any more; ids marked
  online=no there (29, a second hatch-indy noon; 143, the Yas Marina
  tutorial piece) are left out of rounds; clubs/options lists each track
  with circuit / course / time / seats, and the left-out ones with why.
- Car groups: a PRR_ group is "on every phone" per group, not by the
  newest asset list (group_uptake(): every OMP racer of the last 14 days
  who was offered a list made since the group shipped has loaded one;
  ship times from tables/omp-group-shipped.csv). Once a group passes it
  stays ready (data["uptake_ready"]). EA groups (in every phone's own
  file) need staff approval only; a PRR_ group needs the check AND
  (spread <= 0.5 or staff approval), as #1269 point 3 says (v1.0 let an
  approval skip the check). clubs/options lists the waiting groups too
  ("waiting": key, cars, PR, why), for the site to grey out.
v1.2 (#1362): the .ics feed's UID host is Ctx.site_host (CC's --site-host).
v1.3 (#1269 decision 19, Tom 2026-12-03: "car groups are checked per
entrant, not on every phone"; live 2026-12-03 every PRR_ group waited on
the global check, 399 of about 4,480 recent racers):
- A group a championship can use (group_ready) = in the asset set;
  a PRR_ group also shipped (a date in omp-group-shipped.csv, or kept in
  uptake_ready, and at least one asset list offered since); and balanced
  (PRR_, spread <= 0.5) or approved by staff. No global on-every-phone
  check: group_uptake() and data["uptake_ready"] stay, shown to staff
  (staff_view "on_phones") and for public rooms.
- Per entrant (member_group): for a PRR_ group, registering and an admin
  adding a member to a picked entry list need one of the member's phones
  (Ctx.phones: the link group) to have loaded (pack + restart) a list
  offered since the group shipped, in the --asset-uptake record
  (Ctx.uptake). No record: refused with point 3's message. EA groups: no
  check.
- At the window: window() serves the group only to an entrant who passes
  and only on a phone that loaded it (CC passes the syncing phone); at
  room open freeze() leaves out an entrant who doesn't pass ("left out:
  needs the data update", DNS) with a popup. The record can't show a
  phone that lost the group (a reinstall): offers and fetches keep their
  first time per list and member, and an offer of a newer list is the
  normal wait for the next update (the phone keeps the older list), so
  such a phone still passes (untested assumption in #1269).
- clubs/admin dashboard: "group_loaded" {key: {"loaded", "members"}} per
  PRR_ group (counts only); the championship page marks entrants who
  don't pass ("needs_update"); set_uptake() also takes the ship dates.
v1.4 (#1269, Tom 2026-12-07: "remove the car group staff approval
system completely"; every group is tested on the lap-time bench,
#1433/#1435): no staff approval. A group a championship can use
(group_ready) = a PRR_ group in the asset set, shipped (as v1.3). The
stock PR spread is a reference only (shown, why notes a spread over
PR_SPREAD_MAX 0.5), never a rule. EA (non-PRR_) groups are never usable
and not listed. admin/groups is gone; group rows lose "approved".
Approvals stored in an older data file ("groups") are ignored and left
as they are; a new file has none.
v1.5 (#1269, #1212; Tom 2026-12-07: "disable the car group uptake
checks": a new asset list can't be declined, the game holds every phone
on the asset download screen until it has the files, so a shipped group
is on every phone that can reach online): no per-entrant check. A
shipped PRR_ group in the asset set (group_ready, as v1.4) is usable by
everyone: registering, an admin adding an entrant, the car list window
and room open no longer look at the --asset-uptake record per phone
(member_group, phone_state and group_loaded are gone; window()'s phone
is ignored, kept for CC v7.10-v7.17). The dashboard loses
"group_loaded", championship entrants lose "needs_update"; nobody is
left out for the data update. group_uptake() and data["uptake_ready"]
stay as information (staff_view "on_phones", --asset-uptake-report).
Gap (untested; Tom 2026-12-07, #1269): a phone already in game when the
list shipped may only be held at its next start; procedure: ship the
list at least a day before a group is first raced.
v1.6 (#1269, Tom 2026-12-08: "championships ... may use a balanced EA
group"): an EA (non-PRR_) group in the asset set is usable (group_ready)
when its stock PR spread is at most PR_SPREAD_MAX 0.5 (#1024), the rule
the weekly OMP rotation uses for EA groups. EA groups are in every
phone's own onlinemp.dat: no ship date, no asset list. Over 0.5, or a car
without a stock PR in car-pr.csv: refused, why gives the spread (or the
cars). PRR_ groups are unchanged (shipped; spread a reference). The
lists (group_list, ready_groups, staff_view) hold every PRR_ group and
the balanced EA groups; an unbalanced EA group isn't listed (it never
becomes ready). Every listed group has a readable "name" (group_title):
PRR_ keys lose the prefix ("PRR_F1_2020" -> "F1 2020"); EA keys come from
GROUP_NAMES ("OMP_V1310_TOURNAMENT_006" -> "F1 2024"), else from the
cars (a shared make: "2024 Porsche"), else the key with spaces.
v1.7 (#1524 S2, race sessions): a round may have a Practice and a Qualy
before its race (round editor: practice_min 0 or 10-120, qualy_min 0 or
5-60, grid_min 3-15 (default 5), practice_laps and qualy_laps 1-20,
rr3_sessions.check_lengths). The round's start stays the race start; the
phases come before it (rr3_sessions.plan_back): the first phase opens at
start - (practice + qualy + grid) min and the race room at start - grid.
For such a round: the room entry opens with the first phase and carries
"phases", "fill" and, once frozen, "grid" (rr3_custom_rooms.py v1.7); the
entrants are its registered drivers (decision 19); the entry list freezes
when the race room opens (not "lead" before the start), and then the grid
is ordered by Ctx.session_grid (the Qualy times, CC's rr3_sessions); the
car list window and the popups count from the first phase; check_racing
ignores the Practice and Qualy runs. session_cfgs() gives such rounds to
rr3_sessions (timing, the session page). Rounds without phases are
unchanged. Untested in game.
v1.8 (Tom 2026-12-10: remove the "every phone" note from the Admin tab):
staff_view's groups lose "on_phones" and "on_phones_why" (the global
on-every-phone verdict). Nothing used them since v1.5: no room, club or
championship reads the verdict. Clubs no longer keep the latest verdicts
(self.uptake is gone). set_uptake() still keeps a passing group in
data["uptake_ready"] (group_ready's ship fallback for a group without a
date) and logs it; --asset-uptake-report is unchanged.
v1.9 (#1524 decision 24, 2026-12-10): a round with a Practice or Qualy
carries its drivers' cars in its room entry ("member_cars",
rr3_custom_rooms.py v1.8) from Ctx.session_cars (CC: rr3_sessions v1.2
picks: each entrant picks a car per round on the round's session page,
until the first phase opens). Entrants who are no longer in the entry
list are left out. Rounds without phases are unchanged. Untested in game.
v1.10 (#1269, Tom 2026-12-12: "fix the cut-off classification"; System
design point 5, item 2): the game's 30 s countdown after the winner stops
the last car still racing, and its phone reports status 2 ("left") with
the winner's time + about 30 s (seen 2026-12-04, Richmond 25 laps).
result_rows made every "left" row DNF; now a "left" row whose own time
(CC v7.44: "cut_ms") is at or after the first finisher's time is
"running" (by laps, note "cut off 30 s after the leader") and scores.
A "left" row with no time stays DNF. Race sessions' races use the same
rows. Untested assumption: a real quitter's own row carries no time.
v1.11 (#1269 decision 20, point 10; Tom 2026-12-12): the starting grid.
A championship has grid_mode (standings, the default also for older
championships; reverse; manual; random) and grid_n (reverse: the top N
reversed, 0 = all); a round may override both (null = the
championship's) and, for manual, holds grid_manual (entrants, in order;
the admin action round_grid, until the room opens; also on round_create).
freeze() computes the grid for every round (start_grid, grid_for):
standings = the standings order of drivers with a held result, the rest
a draw seeded from the round key and the freeze time; round 1 is a draw;
manual with no order = standings. A round with a Qualy: the Qualy times
first, then the mode (Ctx.session_grid, CC v7.45 / rr3_sessions v1.3).
Stored as r["order"] and r["grid_label"], logged (grid_frozen), written
to the room entry as "grid" (MP v0.72 seats in that order), shown on the
round page ("start_grid", names) and as each round's "grid_mode" label.
Untested in game.
"""
import calendar
import csv
import json
import os
import random
import re
import time
import zlib

from rr3_custom_rooms import TRACK_IDS, check_rooms, CLUB_ENTRIES_MAX

VERSION = "1.11"    # v1.11: the starting grid set by the club (#1269 decision 20)

# --- limits (#1269 "Decided" and "System design") ----------------------------------------------
HOST_CLUBS_MAX = 3                  # decision 2: a host owns at most 3 clubs
CLUB_MEMBERS_MAX = 200              # decision 15
CLUB_CHAMPS_MAX = 5                 # decision 7: running at once
CLUB_WEEK_ROUNDS_MAX = 7            # decision 14: per club, Monday to Sunday UTC
SERVER_ROUNDS_MAX = 3               # decision 14: club rounds overlapping on the server, all clubs
NAME_MAX, DESC_MAX, CHAMP_NAME_MAX = 40, 500, 40    # point 8 rule 6
WHY_MAX = 200                       # a penalty's or a manual result's reason
LAPS = (1, 99)                      # decision 10
SIZE = (2, 22)                      # entry cap
LEADS = (15, 30, 60)                # point 2: lead time, minutes
AHEAD = (3600, 90 * 86400)          # point 7: a round is 1 h to 90 days ahead
LIST_S = 86400                      # point 2: the room entry is written at T - 24 h
WINDOW_EARLY_S = 600                # point 3: the group is served from 10 min before the room opens
SETTLE_AFTER_S = 600                # decision 18: 10 min after the first finisher
SETTLE_FALLBACK_S = 1800            # point 5: nobody finished: estimated length + 30 min
NO_REPORT_GRACE_S = 900             # then this long more: the round is held with nothing reported
KEEP_ENTRY_S = 3600                 # point 2: the room entry leaves the file an hour after the round ended
NOT_HELD_AFTER_S = 600              # no MP room started this long after the start: not held
LOCK_S = 7 * 86400                  # point 6 rule 7: penalties until 7 days after the last round
SOFT_DELETE_S = 30 * 86400          # point 1: a deleted club / championship is removed after 30 days
DEFAULT_LAP_MS = 120000             # point 7: 2 min a lap with no data
FLOOR_FACTOR = 1.3                  # point 7: the track's minimum lap x 1.3
JOIN_REQUESTS_DAY = 20              # point 8 rule 7
ADMIN_ACTIONS_MIN = 60              # point 8 rule 7
CHANGES_KEPT = 500                  # log lines kept in memory per championship (and per club)
F1_POINTS = (25, 18, 15, 12, 10, 8, 6, 4, 2, 1)
POINTS_PRESETS = ("full_grid", "f1", "custom")
PR_SPREAD_MAX = 0.5                 # #1024: stock PR max - min inside a group (PRR_: a reference; v1.6 EA: the rule)
PRR_PREFIX = "PRR_"                 # our own groups (#383); any other key is EA's
# v1.6: readable names of EA groups (docs/multiplayer.md); others come from their cars
GROUP_NAMES = {"OMP_V1310_TOURNAMENT_006": "F1 2024", "OMP_V800_TOURNAMENT_003": "GT4",
               "OMP_V1070_TOURNAMENT_005": "GT3", "OMP_V1010_TOURNAMENT_005": "GTE"}
PAY_BANDS = ((1, 50.0), (2, 80.0), (3, 1e9))    # point 3: C 0-50, B 56-80, A 78-116 (by the group's max PR)
LEAGUE_NAMES = {1: "C League", 2: "B League", 3: "A League"}
TIMES_OF_DAY = ("dawn", "morning", "noon", "afternoon", "sunset", "night", "overcast")   # v1.1: track-names.csv
SESSION_KEYS = ("practice_min", "qualy_min", "grid_min", "practice_laps", "qualy_laps")     # v1.7 (#1524)
# v1.11 (decision 20, point 10): the starting grid
GRID_MODES = ("standings", "reverse", "manual", "random")
GRID_LABELS = {"standings": "standings", "reverse": "reverse standings", "manual": "manual", "random": "random draw"}
GRID_KEYS = ("grid_mode", "grid_n", "grid_manual")      # a round's settings (null = the championship's)
UPTAKE_DAYS = 14                    # v1.1: racers of this many days count (as --asset-uptake-report)
CLUB_NEWS_BASE = 0x10000000         # popup ids 0x10000000-0x1fffffff (CC's other popups are above)
LINK_RE = re.compile(r"://|www\.|\b[a-z0-9-]+\.(com|net|org|gg|io|me|co|tv|ly|xyz|link)\b", re.I)
ID_RE = re.compile(r"\d{1,9}")
FINAL = ("held", "dropped")         # a round that will not race again
STATES = ("scheduled", "listed", "open", "racing", "held", "not_held", "cancelled", "dropped")


# --- small helpers -------------------------------------------------------------------------------
def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def parse_start(v):
    """A round's start from the site: Unix seconds, or "YYYY-MM-DDTHH:MM[:SS]Z"
    (UTC). None when it is neither."""
    if is_int(v):
        return v
    if isinstance(v, str):
        m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d)(?::(\d\d))?Z", v)
        if m:
            y, mo, d, h, mi, s = (int(x or 0) for x in m.groups())
            try:
                time.strptime(v[:10], "%Y-%m-%d")
            except ValueError:
                return None
            if h < 24 and mi < 60 and s < 60:
                return calendar.timegm((y, mo, d, h, mi, s, 0, 0, 0))
    return None


def clean_text(v, limit, name="name", blank=False):
    """(text, None) or (None, why): plain text, trimmed, control characters
    out, at most limit characters, no links (point 8 rule 6)."""
    if not isinstance(v, str):
        return None, f"{name}: text"
    t = "".join(c for c in v if c == "\n" or c >= " ").strip()
    t = re.sub(r"[ \t]+", " ", t)
    if not t and not blank:
        return None, f"{name}: 1-{limit} characters"
    if len(t) > limit:
        return None, f"{name}: at most {limit} characters"
    if LINK_RE.search(t):
        return None, f"{name}: no links"
    return t, None


def week_of(t):
    """The Monday 00:00 UTC that starts the week of Unix time t."""
    day = t - t % 86400
    return day - ((time.gmtime(day).tm_wday) * 86400)


def rel_time(secs):
    """"5 h 20 min", "12 min" (rounded up, at least 1 min)."""
    m = max(1, -(-int(secs) // 60))
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def round_key(club, champ, rnd):
    return f"c-{club}-{champ}-{rnd}"


def news_id(key):
    return CLUB_NEWS_BASE + zlib.crc32(key.encode()) % (1 << 28)


def load_car_pr(path):
    """{car id: (name, stock PR)} from tables/car-pr.csv; {} when missing."""
    try:
        with open(path, newline="", encoding="utf-8") as f:
            out = {}
            for r in csv.DictReader(f):
                try:
                    out[int(r["car_id"])] = (r.get("name") or f"Car {r['car_id']}", float(r["stock_pr"]))
                except (KeyError, ValueError, TypeError):
                    continue
            return out
    except OSError:
        return {}


def load_track_names(path):
    """{track id: row} from tables/track-names.csv (v1.1): layout, time,
    circuit, course, online ("yes" / "no"), why_not. {} when missing."""
    out = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    out[int(r["track_id"])] = r
                except (KeyError, ValueError, TypeError):
                    continue
    except OSError:
        pass
    return out


def track_label(row):
    """ "Bathurst (night)", "Daytona Speedway (sunset)" from a track-names.csv
    row (v1.1)."""
    place = " ".join(x for x in (row.get("circuit") or "", row.get("course") or "") if x) or "Track"
    return f"{place} ({row['time']})" if row.get("time") else place


def load_tracks(path, names=None, table=None, out=None):
    """{track id: {"name", "seats", "circuit", "course", "time"}} for the
    tracks a round may use: the game's schedule tracks (TRACK_IDS) with
    grid spots (tables/track-grid-spots.csv, column seats). v1.1: table =
    tables/track-names.csv's path; its names win, and its online=no ids
    are left out (with out = a dict, they go there: {id: {"name", "why"}}).
    Without the table: names = {id: name} known from the schedule, else
    the layout's name ("bathurst-circuit" -> "Bathurst Circuit (24)"). A
    missing grid file gives the schedule's named tracks with 22 seats."""
    names = names or {}
    tn = load_track_names(table) if table else {}
    res = {}

    def put(tid, seats, layout=""):
        row = tn.get(tid)
        if row is not None and (row.get("online") or "yes").strip().lower() == "no":
            if out is not None:
                out[tid] = {"name": track_label(row), "why": row.get("why_not") or "not for online rooms"}
            return
        if row is not None:
            res[tid] = {"name": track_label(row), "seats": seats, "circuit": row.get("circuit") or "Track",
                        "course": row.get("course") or "", "time": row.get("time") or ""}
        else:
            name = names.get(tid) or f"{layout or 'Track'} ({tid})"
            res[tid] = {"name": name, "seats": seats, "circuit": name, "course": "", "time": ""}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                try:
                    tid, seats = int(r["track_id"]), int(r["seats"] or 0)
                except (KeyError, ValueError, TypeError):
                    continue
                if tid in TRACK_IDS and seats >= 2:
                    put(tid, seats, (r.get("layout") or "").replace("-", " ").title())
    except OSError:
        res = {}
        for t in sorted(set(names) | set(tn)):
            if t in TRACK_IDS and (t in names or t in tn):
                put(t, 22)
    return res


def track_sort(x):
    """Sort key for a track of load_tracks(): circuit, course, time of day."""
    t = x.get("time") or ""
    return (x["circuit"].casefold(), x["course"].casefold(),
            TIMES_OF_DAY.index(t) if t in TIMES_OF_DAY else len(TIMES_OF_DAY), x.get("track", 0))


def load_group_shipped(path):
    """{group key: unix time it reached every asset set} from
    tables/omp-group-shipped.csv (v1.1; column shipped = YYYY-MM-DDTHH:MM[:SS]Z).
    {} when missing."""
    out = {}
    try:
        with open(path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                t = parse_start((r.get("shipped") or "").strip())
                if (r.get("group") or "").strip() and is_int(t):
                    out[r["group"].strip()] = t
    except OSError:
        pass
    return out


def group_uptake(uptake, racers, shipped, now=None):
    """v1.1: is each shipped PRR_ group on every recent racer's phone?
    uptake = the --asset-uptake file's data ({"since", "lists", "seen"});
    racers = member ids in an OMP race of the last 14 days; shipped =
    load_group_shipped(). A list counts for a group when it was first
    offered at or after the group shipped and after tracking began (every
    such list carries the group: every asset set got it at once). A racer
    blocks when they were offered such a list but have loaded none
    (pack, then a game restart); racers on no such list (iPhones before
    i15, not seen since) don't block, as --asset-uptake-report.
    {key: (ok, why)}."""
    lists = (uptake or {}).get("lists") or {}
    since = int((uptake or {}).get("since") or 0)
    out = {}
    for key, t in shipped.items():
        use = [e for e in lists.values() if int(e.get("offered") or 0) >= max(t, since)]
        if not use:
            out[key] = (False, "the asset download check has no list since the group shipped yet")
            continue
        ready = blocking = 0
        for m in racers:
            rs = [e.get("members", {}).get(str(m)) for e in use]
            rs = [r for r in rs if r]
            if any(r.get("pack") and r.get("restart") for r in rs):
                ready += 1
            elif rs:
                blocking += 1
        if blocking:
            out[key] = (False, f"not on every phone yet: {blocking} recent racer(s) haven't loaded the asset "
                               f"update with it ({ready} have)")
        else:
            out[key] = (True, f"on every phone: {ready} recent racer(s) loaded it")
    return out


def shipped_lists(uptake, t):
    """v1.3: the --asset-uptake lists that carry a group shipped at t: first
    offered at or after t and after tracking began (as group_uptake)."""
    lists = (uptake or {}).get("lists") or {}
    since = int((uptake or {}).get("since") or 0)
    return [e for e in lists.values() if int(e.get("offered") or 0) >= max(t, since)]


# --- groups (point 3) ----------------------------------------------------------------------------
def is_prr(key):
    return isinstance(key, str) and key.startswith(PRR_PREFIX)


def group_title(key, cars=None):
    """v1.6: a car group's readable name. PRR_ keys lose the prefix
    ("PRR_F1_2020" -> "F1 2020"); EA keys: GROUP_NAMES, else from the cars
    (group_info rows; names "YEAR MAKE MODEL"): a make every car shares,
    after their year when they share one ("2024 Porsche"); else the key
    with spaces."""
    k = str(key or "")
    if k.startswith(PRR_PREFIX):
        return k[len(PRR_PREFIX):].replace("_", " ").strip() or k
    if k in GROUP_NAMES:
        return GROUP_NAMES[k]
    words = [str(c.get("name") or "").split() for c in (cars or [])]
    if words and all(len(w) >= 2 and re.fullmatch(r"\d{4}", w[0]) for w in words):
        makes, years = {w[1] for w in words}, {w[0] for w in words}
        if len(makes) == 1:
            return (years.pop() + " " if len(years) == 1 else "") + makes.pop()
    return k.replace("_", " ").strip() or k


def group_info(key, cars, car_pr):
    """A car group as the site lists it: cars with stock PR, spread, the
    payout league. Cars without a PR are listed with None (spread from the
    others). v1.6: "name" (group_title), "ea" (not a PRR_ group)."""
    rows = [{"car": c, "name": car_pr.get(c, (f"Car {c}", None))[0], "pr": car_pr.get(c, (None, None))[1]}
            for c in sorted(set(cars))]
    prs = [r["pr"] for r in rows if r["pr"] is not None]
    spread = round(max(prs) - min(prs), 3) if prs else None
    return {"key": key, "name": group_title(key, rows), "ea": not is_prr(key), "cars": rows, "spread": spread,
            "pr_min": min(prs) if prs else None, "pr_max": max(prs) if prs else None, "league": pay_league(prs)}


def ea_ready(info):
    """v1.6 (#1269, Tom 2026-12-08): (usable, why) for an EA group (its
    group_info): balanced = every car has a stock PR and the spread is at
    most PR_SPREAD_MAX (#1024), as the weekly OMP rotation's rule."""
    missing = [r["car"] for r in info["cars"] if r["pr"] is None]
    if not info["cars"]:
        return False, "EA group with no cars"
    if missing:
        return False, ("EA group: no stock PR for car(s) " + ", ".join(map(str, missing[:5]))
                       + " in car-pr.csv, so its balance can't be checked")
    if info["spread"] > PR_SPREAD_MAX:
        return False, (f"EA group: stock PR spread {info['spread']} is over {PR_SPREAD_MAX} "
                       "(EA groups need a balanced grid)")
    return True, f"EA group, balanced (stock PR spread {info['spread']})"


def pay_league(prs):
    """Our league (1 = C) whose payout a group earns: the band of its
    highest stock PR (C up to 50, B up to 80, A above; point 3)."""
    top = max(prs) if prs else 0.0
    return next(n for n, cap in PAY_BANDS if top <= cap)


# --- classification and points (points 5 and 6) -------------------------------------------------
def classify(rows):
    """Rows [{member, status, time_ms, laps, at_ms, best_ms, ...}] in
    classification order: finished by time; running by laps (more first),
    then by when they completed their last lap; then dnf, dsq, dns. Adds
    "pos" (1.. for classified rows, None otherwise)."""
    order = {"finished": 0, "running": 1, "dnf": 2, "dsq": 3, "dns": 4}

    def key(r):
        st = r["status"]
        if st == "finished":
            return (0, r.get("time_ms") or 1 << 62, 0, r["member"])
        if st == "running":
            return (1, -(r.get("laps") or 0), r.get("at_ms") or 1 << 62, r["member"])
        return (order.get(st, 5), 0, 0, r["member"])
    out = sorted((dict(r) for r in rows), key=key)
    n = 0
    for r in out:
        if r["status"] in ("finished", "running"):
            n += 1
            r["pos"] = n
        else:
            r["pos"] = None
    return out


def apply_penalties(rows, penalties):
    """A round's copied result with its penalties (point 6 rule 1): "result"
    replaces the driver's row, "time" adds ms to a finisher's time, "dsq"
    takes the driver out (status dsq). Returns classify()'s order. The
    stored rows are never changed."""
    by = {r["member"]: dict(r) for r in rows}
    for p in penalties:
        m = p.get("member")
        if p.get("type") == "result":
            row = by.get(m, {"member": m, "car": None, "best_ms": None})
            row.update(status=p["status"], time_ms=p.get("time_ms"), laps=p.get("laps"), at_ms=p.get("at_ms"),
                       manual=True)
            by[m] = row
    for p in penalties:
        r = by.get(p.get("member"))
        if r is None:
            continue
        if p.get("type") == "time" and r["status"] == "finished" and r.get("time_ms") is not None:
            r["time_ms"] = r["time_ms"] + p["ms"]
            r["penalty_ms"] = r.get("penalty_ms", 0) + p["ms"]
        elif p.get("type") == "dsq":
            r["status"] = "dsq"
    return classify(by.values())


def round_points(classified, champ):
    """{member: points} of one held round (point 6 rule 2): full grid (P1 =
    the starters, -1 per place), F1 (top 10) or custom; dnf / dsq / dns 0;
    the optional fastest-lap bonus (+1, classified drivers only)."""
    starters = sum(1 for r in classified if r["status"] in ("finished", "running", "dnf", "dsq"))
    preset = champ.get("points", "full_grid")
    table = F1_POINTS if preset == "f1" else tuple(champ.get("custom") or ()) if preset == "custom" else None
    out = {}
    for r in classified:
        p = 0
        if r["pos"] is not None:
            if table is None:
                p = max(0, starters - r["pos"] + 1)
            else:
                p = table[r["pos"] - 1] if r["pos"] <= len(table) else 0
        out[r["member"]] = p
    if champ.get("fl_bonus"):
        best = [r for r in classified if r["pos"] is not None and r.get("best_ms")]
        if best:
            fl = min(best, key=lambda r: (r["best_ms"], r["pos"]))
            out[fl["member"]] += 1
    return out


def standings(champ, rounds_held, names=lambda m: str(m)):
    """The drivers' standings (point 6): rounds_held = [(round, classified
    rows)] in start order. Drop rounds from champ "drops_from" (worst
    "drops", never a DSQ), ties by countback then the latest round.
    Withdrawn drivers keep their points. -> [row], best first."""
    drivers = set(int(m) for m in champ.get("entrants", {})) | set(int(m) for m in champ.get("withdrawn", {}))
    per = []
    for rnd, cl in rounds_held:
        pts = round_points(cl, champ)
        drivers |= set(pts)
        per.append((rnd, cl, pts))
    drops = champ.get("drops", 0) or 0
    active = drops > 0 and len(per) >= max(champ.get("drops_from", 0) or 0, 1)
    rows = []
    for m in drivers:
        results = []
        for rnd, cl, pts in per:
            row = next((r for r in cl if r["member"] == m), None)
            results.append({"round": rnd["id"], "n": rnd.get("n"), "pos": row["pos"] if row else None,
                            "status": row["status"] if row else None, "points": pts.get(m, 0),
                            "dropped": False})
        if active:
            can = [i for i, x in enumerate(results) if x["status"] != "dsq"]
            for i in sorted(can, key=lambda i: (results[i]["points"], i))[:drops]:
                results[i]["dropped"] = True
        total = sum(x["points"] for x in results if not x["dropped"])
        poses = [x["pos"] for x in results if x["pos"] is not None]
        rows.append({"member": m, "name": names(m), "points": total, "wins": poses.count(1),
                     "withdrawn": str(m) in champ.get("withdrawn", {}) and str(m) not in champ.get("entrants", {}),
                     "results": results, "_cb": [poses.count(k) for k in range(1, 23)],
                     "_late": [(-(x["pos"] or 99)) for x in reversed(results)]})
    rows.sort(key=lambda r: (-r["points"], [-c for c in r["_cb"]], [-x for x in r["_late"]], r["name"].casefold()))
    for i, r in enumerate(rows, 1):
        r["pos"] = i
        del r["_cb"], r["_late"]
    return rows


def result_rows(rec, grid, out, left_out, primary=lambda m: m):
    """A round's copied result (point 5) from a settled OMP record (CC's
    OmpStore: players with member, car, status, time_ms, code, laps_ms,
    best_lap_ms) and the frozen entry list: finished; running (not
    finished, not quit, not disconnected, at least one lap in MP's lap
    rows: by laps); dnf; dns for entrants who never started (grid members
    missing, noshow, left out, out after the room opened).
    v1.10: a "left" row with a "cut_ms" (CC v7.44: the phone's own status-2
    row carried a time) at or after the first finisher's time was cut off
    by the game's 30 s countdown, not quit: running, by laps, even with no
    lap rows (then 0 laps, last among the running)."""
    rows, seen = [], set()
    first = min((p["time_ms"] for p in (rec or {}).get("players", [])
                 if p.get("status") == "finished" and p.get("time_ms")), default=None)
    for p in (rec or {}).get("players", []):
        m = primary(p.get("member") or 0) if p.get("member") else 0
        if not m or m in seen:
            continue
        seen.add(m)
        laps_ms = p.get("laps_ms") or []
        st = p.get("status")
        row = {"member": m, "car": p.get("car"), "best_ms": p.get("best_lap_ms"), "time_ms": None,
               "laps": len(laps_ms), "at_ms": sum(laps_ms) if laps_ms else None}
        if st == "finished":
            row.update(status="finished", time_ms=p.get("time_ms"), laps=(rec or {}).get("laps"))
        elif st == "noshow":
            row.update(status="dns", note="never loaded")
        elif st != "left" and p.get("code") != 3 and laps_ms:
            row.update(status="running")
        elif st == "left" and first is not None and (p.get("cut_ms") or 0) >= first:   # v1.10: cut off
            row.update(status="running", note="cut off 30 s after the leader")
        else:
            row.update(status="dnf")
        rows.append(row)
    for m in grid:
        if m not in seen:
            seen.add(m)
            rows.append({"member": m, "car": None, "best_ms": None, "time_ms": None, "laps": 0, "at_ms": None,
                         "status": "dns", "note": out.get(str(m)) or "did not start"})
    for m, why in left_out.items():
        if int(m) not in seen:
            seen.add(int(m))
            rows.append({"member": int(m), "car": None, "best_ms": None, "time_ms": None, "laps": 0,
                         "at_ms": None, "status": "dns", "note": why})
    return classify(rows)


def ics(champ, club_name, rounds, track_name, est, host):
    """The championship's calendar feed (point 9 rule 5): one VEVENT per
    round not cancelled or dropped, UTC times, CRLF lines. host: the site's
    host name in each UID (v1.2: from the caller, CC's --site-host)."""
    def esc(s):
        return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Project Resurrection//Clubs//EN", "CALSCALE:GREGORIAN",
             f"X-WR-CALNAME:{esc(champ['name'])}"]
    for r in rounds:
        if r["state"] in ("cancelled", "dropped"):
            continue
        t = lambda x: time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(x))     # noqa: E731
        desc = (f"{club_name}. {track_name(r)}, {r['laps']} laps. The room opens {r['lead'] // 60} min before: "
                "Online Multiplayer > ROOMS > JOIN.")
        lines += ["BEGIN:VEVENT", f"UID:{r['key']}@{host}", f"DTSTAMP:{stamp}", f"DTSTART:{t(r['start'])}",
                  f"DTEND:{t(r['start'] + est(r))}",
                  f"SUMMARY:{esc(champ['name'] + ' - Round ' + str(r.get('n')))}",
                  f"DESCRIPTION:{esc(desc)}", f"LOCATION:{esc(track_name(r))}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return ("\r\n".join(lines) + "\r\n").encode()


# --- the store -----------------------------------------------------------------------------------
def start_grid(mode, n, drivers, ranked, manual=None, seed=""):
    """v1.11 (decision 20, point 10): the starting grid of drivers (member
    ids), P1 first. ranked = the standings order of the drivers with a
    result in a held round (others: a random draw after them, seeded).
    standings: ranked, then the draw; reverse: ranked with its first n
    reversed (n 0 or more than the ranked: all of them), then the draw;
    manual: the manual list (drivers only), then the rest as standings
    (an empty list: standings); random: one draw of every driver."""
    ds = sorted(set(drivers))
    have = set(ds)
    rk = [m for m in dict.fromkeys(ranked) if m in have]
    rs = set(rk)
    rest = [m for m in ds if m not in rs]
    random.Random(seed).shuffle(rest)
    if mode == "random":
        random.Random(seed).shuffle(ds)
        return ds
    if mode == "reverse":
        k = len(rk) if not n or n > len(rk) else n
        return rk[:k][::-1] + rk[k:] + rest
    if mode == "manual" and manual:
        head = [m for m in dict.fromkeys(manual) if m in have]
        hs = set(head)
        return head + [m for m in rk + rest if m not in hs]
    return rk + rest


class Ctx:
    """What Clubs needs from CC (tests give their own). Every function is
    called under CC's server lock."""

    def __init__(self, **kw):
        self.name = lambda m: f"Player {m}"         # display name (public-hidden -> "Player")
        self.is_staff = lambda m: False             # --lb-admins
        self.blocked = lambda m: False              # data/blocklist.txt
        self.build_ok = lambda m, strict=True: (True, "")   # (may race club rounds, why not); strict=False:
                                                            # an unknown build passes (room open)
        self.primary = lambda m: m                  # a linked phone's group member (CC's link_primary)
        self.groups = lambda: {}                    # --omp-data's groups {key: [car ids]}
        self.assets_ready = lambda: False           # the newest asset list READY (--asset-uptake-report;
                                                    # v1.1: shown to staff only, groups use set_uptake())
        self.car_pr = {}                            # {car: (name, stock PR)}
        self.tracks = {}                            # {track id: {"name", "seats", "circuit", "course", "time"}}
        self.tracks_out = {}                        # v1.1: ids left out of rounds {id: {"name", "why"}}
        self.usual_lap = lambda track: None         # median best lap (ms) on the track, or None
        self.floor = lambda track: None             # --lb-floors minimum lap (ms), or None
        self.live_rooms = lambda key: []            # MP's live rooms of an entry
        self.session_grid = lambda key, drivers, entrants: list(drivers)   # v1.7 (#1524): the grid order
        self.session_cars = lambda key: {}          # v1.9 (#1524 decision 24): {member: car} of a round
        self.find = lambda name: None               # member id of a username (exact), or None
        self.site_host = "example.com"              # v1.2: the site's host (CC: --site-host), in .ics UIDs
        self.uptake = lambda: None                  # v1.3: the --asset-uptake data, or None (tracking off)
        self.log = print
        for k, v in kw.items():
            setattr(self, k, v)


class Clubs:
    """Clubs, championships, rounds and their results (#1269). data is the
    whole --clubs file; mark() (set by CC: DirtyFile.mark) says it changed.
    log_path: --clubs-log. The caller holds the server lock."""

    def __init__(self, path=None, log_path=None, ctx=None):
        self.path, self.log_path, self.ctx = path, log_path, ctx or Ctx()
        self.on_mark = lambda: None     # CC: its DirtyFile's mark()
        self.stamp = 0                  # bumped by every mark() (the room source's cache)
        self.data = {"v": 1, "next_id": 1, "hosts": {}, "clubs": {}, "notices": {},
                     "uptake_ready": {}}        # v1.1: PRR_ groups found on every phone {key: {"at", "why"}}
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict) and isinstance(d.get("clubs"), dict):
                    self.data.update(d)
                    self.data.setdefault("uptake_ready", {})     # v1.1: a v1.0 file
            except FileNotFoundError:
                pass
            except (OSError, ValueError) as e:
                raise ValueError(f"{path}: not read ({e})") from None
        self.changes = {}               # "club" or "club-champ" -> [log rows], newest last
        self.joins = {}                 # member -> request times (point 8 rule 7)
        self.actions = {}               # member -> admin action times
        self.cache = {}                 # "club-champ" -> (version, standings)
        self.version = 0
        self.entries_written = None
        self.shipped = {}               # v1.3: {group key: ship time} (set_uptake; omp-group-shipped.csv)
        self._load_log()

    # --- files --------------------------------------------------------------------------------
    def mark(self):
        self.stamp += 1
        self.on_mark()

    def encode(self):
        """DirtyFile's encode: (compact JSON text, (clubs, rounds))."""
        n = sum(len(h["rounds"]) for c in self.data["clubs"].values() for h in c["champs"].values())
        return json.dumps(self.data, separators=(",", ":")), (len(self.data["clubs"]), n)

    def _load_log(self):
        if not self.log_path:
            return
        try:
            with open(self.log_path, encoding="utf-8") as f:
                for line in f:
                    try:
                        self._index(json.loads(line))
                    except (ValueError, KeyError, TypeError):
                        continue
        except OSError:
            pass

    def _index(self, row):
        keys = ["staff"] if row.get("club") is None else [str(row["club"])]
        if row.get("club") is not None and row.get("champ") is not None:
            keys.append(f"{row['club']}-{row['champ']}")
        for k in keys:
            lst = self.changes.setdefault(k, [])
            lst.append(row)
            if len(lst) > CHANGES_KEPT:
                del lst[:len(lst) - CHANGES_KEPT]

    def changed(self, by, action, now, club=None, champ=None, rnd=None, before=None, after=None):
        """Every write (point 1, point 8 rule 8): a log line, the file marked,
        cached standings dropped."""
        row = {"t": int(now), "by": by, "action": action, "club": club, "champ": champ, "round": rnd,
               "before": before, "after": after}
        if self.log_path:
            try:
                os.makedirs(os.path.dirname(os.path.abspath(self.log_path)), exist_ok=True)
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row, separators=(",", ":")) + "\n")
            except OSError as e:
                self.ctx.log(f"clubs: log write failed ({e})")
        self._index(row)
        self.version += 1
        self.mark()

    def new_id(self):
        n = self.data["next_id"]
        self.data["next_id"] = n + 1
        return n

    # --- lookups -------------------------------------------------------------------------------
    def club(self, cid, deleted=False):
        c = self.data["clubs"].get(str(cid))
        if c is None or (c.get("deleted_at") and not deleted):
            return None
        return c

    def champ(self, cid, hid, deleted=False):
        c = self.club(cid, deleted)
        h = c["champs"].get(str(hid)) if c else None
        if h is None or (h.get("deleted_at") and not deleted):
            return None
        return h

    def rounds_of(self, h):
        return sorted(h["rounds"].values(), key=lambda r: (r["start"], r["id"]))

    def all_rounds(self, live_only=True):
        """(club, champ, round) for every round of clubs and championships
        not deleted (live_only) or all of them."""
        for c in self.data["clubs"].values():
            if live_only and c.get("deleted_at"):
                continue
            for h in c["champs"].values():
                if live_only and h.get("deleted_at"):
                    continue
                for r in h["rounds"].values():
                    yield c, h, r

    def role(self, c, member):
        """owner, admin, member or None; staff count as admins."""
        if not member:
            return None
        if c["owner"] == member:
            return "owner"
        if member in c["admins"]:
            return "admin"
        if str(member) in c["members"]:
            return "member"
        return None

    def can_admin(self, c, member):
        return self.role(c, member) in ("owner", "admin") or self.ctx.is_staff(member)

    def is_host(self, member):
        return str(member) in self.data["hosts"]

    def owned(self, member):
        return [c for c in self.data["clubs"].values() if c["owner"] == member and not c.get("deleted_at")]

    def running(self, c):
        return [h for h in c["champs"].values() if not h.get("deleted_at") and self.status(h) == "running"]

    def status(self, h):
        rs = list(h["rounds"].values())
        return "finished" if rs and all(r["state"] in FINAL for r in rs) else "running"

    def finished_at(self, h):
        if self.status(h) != "finished":
            return None
        return max((r.get("done_at") or r["start"]) for r in h["rounds"].values())

    def locked(self, h, now):
        f = self.finished_at(h)
        return f is not None and now > f + LOCK_S

    def ship_time(self, key):
        """v1.3: when a PRR_ group reached every asset set (omp-group-shipped.csv),
        0 for one kept in uptake_ready without a date, or None."""
        if key in self.shipped:
            return self.shipped[key]
        return 0 if key in self.data["uptake_ready"] else None

    def group_ready(self, key):
        """(usable, why) for a car group (point 3; v1.3, decision 19; v1.4:
        no staff approval). Usable by a championship = a PRR_ group in the
        current asset set, shipped (a ship date and at least one asset list
        offered since); its stock PR spread is a reference only: why says
        when it is over PR_SPREAD_MAX. v1.5: no per-entrant check, a usable
        group is usable by everyone. v1.6: an EA group in the asset set is
        usable when balanced (every car has a stock PR, spread at most
        PR_SPREAD_MAX); it needs no ship date (on every phone)."""
        if not isinstance(key, str) or not key:
            return False, "pick a car group"
        groups = self.ctx.groups() or {}
        if key not in groups:
            return False, "not in the current asset set (the server's --omp-data)"
        if not is_prr(key):
            return ea_ready(group_info(key, groups[key], self.ctx.car_pr))
        t = self.ship_time(key)
        if t is None:
            return False, "no ship date in omp-group-shipped.csv: not in an asset update yet"
        if key not in self.data["uptake_ready"] and not shipped_lists(self.ctx.uptake(), t):
            return False, "shipped, but no asset update with it has been offered to phones yet"
        info = group_info(key, groups[key], self.ctx.car_pr)
        if info["spread"] is not None and info["spread"] > PR_SPREAD_MAX:
            return True, f"PRR_ group, shipped; stock PR spread {info['spread']} (wider than the {PR_SPREAD_MAX} reference)"
        return True, "PRR_ group, shipped"

    def set_uptake(self, verdicts, now, shipped=None):
        """v1.1: CC's hourly group_uptake() result. A group that passes is
        kept in data["uptake_ready"] (logged once; group_ready's ship
        fallback; v1.8: no longer shown to staff, the verdicts aren't kept).
        v1.3: shipped = the ship dates (load_group_shipped) for group_ready.
        Returns notes for CC's log."""
        if shipped is not None:
            self.shipped = dict(shipped)
        notes = []
        for k, (ok, why) in sorted(verdicts.items()):
            if ok and k not in self.data["uptake_ready"]:
                self.data["uptake_ready"][k] = {"at": int(now), "why": why}
                self.changed(0, "group_on_phones", now, after={"key": k, "why": why})
                notes.append(f"car group {k} is on every phone ({why})")
        return notes

    def listed_groups(self):
        """v1.6: [(key, group_info, ready, why)] for the lists, sorted by
        name: every PRR_ group of the asset set and the balanced EA groups
        (an unbalanced EA group never becomes ready, so it isn't listed)."""
        groups = self.ctx.groups() or {}
        out = []
        for k in sorted(groups):
            info = group_info(k, groups[k], self.ctx.car_pr)
            if is_prr(k):
                ok, why = self.group_ready(k)
            else:
                ok, why = ea_ready(info)
                if not ok:
                    continue
            out.append((k, info, ok, why))
        out.sort(key=lambda x: (x[1]["name"].casefold(), x[0]))      # v1.6: by readable name
        return out

    def group_list(self):
        """v1.1: the groups the site lists, each with ready and why: every
        PRR_ group of the asset set (v1.4: EA groups not listed; v1.6: and
        the balanced EA groups, listed_groups)."""
        return [dict(info, ready=ok, why=why) for _k, info, ok, why in self.listed_groups()]

    def ready_groups(self):
        return [g for g in self.group_list() if g["ready"]]

    def pay(self, key):
        groups = self.ctx.groups() or {}
        return group_info(key, groups.get(key, []), self.ctx.car_pr)["league"]

    def est(self, r):
        """A round's estimated length in seconds (point 7): laps x the
        track's usual lap + the settle wait."""
        lap = self.ctx.usual_lap(r["track"])
        if not lap:
            fl = self.ctx.floor(r["track"])
            lap = fl * FLOOR_FACTOR if fl else DEFAULT_LAP_MS
        return int(r["laps"] * lap / 1000) + SETTLE_AFTER_S

    def track_name(self, r):
        t = self.ctx.tracks.get(r["track"])
        return t["name"] if t else f"Track {r['track']}"

    def seats(self, track):
        t = self.ctx.tracks.get(track)
        return t["seats"] if t else 22

    def phase(self, r, now):
        """A round's state at now: the stored state for held, not held,
        cancelled and dropped; else by the clock (scheduled, listed, open,
        racing)."""
        if r["state"] in ("held", "not_held", "cancelled", "dropped"):
            return r["state"]
        opens = self.race_open_at(r)                # v1.7 (#1524): a session round's race room
        p = self.session_plan(r)
        if now < (p["t0"] if p else r["start"]) - LIST_S:
            return "scheduled"
        if now < opens:
            return "listed"
        if now < r["start"]:
            return "open"
        return "racing"

    def size(self, h, r):
        return min(h["cap"], self.seats(r["track"]))

    # --- v1.7 (#1524): rounds with a Practice and a Qualy ------------------------------------------
    @staticmethod
    def session_plan(r):
        """The round's session clock (rr3_sessions.plan_back) when it has a
        Practice or a Qualy, else None."""
        if not (r.get("practice_min") or r.get("qualy_min")):
            return None
        import rr3_sessions                         # here: rr3_sessions imports this module
        return rr3_sessions.plan_back(r["start"], r.get("practice_min") or 0, r.get("qualy_min") or 0,
                                      r.get("grid_min") or rr3_sessions.GRID_MIN_DEFAULT,
                                      r.get("practice_laps") or rr3_sessions.PRACTICE_LAPS_DEFAULT,
                                      r.get("qualy_laps") or rr3_sessions.QUALY_LAPS_DEFAULT)

    def opens_at(self, r):
        """When the round's room entry opens: the first phase, else start - lead."""
        p = self.session_plan(r)
        return p["t0"] if p else r["start"] - r["lead"]

    def race_open_at(self, r):
        """When the round's race room opens: the last phase's end, else start - lead."""
        p = self.session_plan(r)
        return p["race_open"] if p else r["start"] - r["lead"]

    def session_cfgs(self, now):
        """Rounds with phases as rr3_sessions cfgs (timing, the session
        page): not cancelled or dropped, from 24 h before the first phase
        until a day after the start."""
        out = []
        for c, h, r in self.all_rounds():
            p = self.session_plan(r)
            if p is None or r["state"] in ("cancelled", "dropped") or not p["t0"] - LIST_S <= now <= r["start"] + 86400:
                continue
            key = round_key(c["id"], h["id"], r["id"])
            out.append(dict(p, id=key, kind="round", name=f"{h['name']} - R{r.get('n')}"[:60], track=r["track"],
                            cars=h["cars"], laps=r["laps"], contact=bool(r["contact"]),
                            size=r.get("size") or self.size(h, r), rated=False,
                            registered={int(m): t for m, t in h["entrants"].items()}, out=r.get("out", {}),
                            state={"held": "held", "not_held": "not_held"}.get(r["state"]),
                            grid=r.get("order"), result=None, drivers=r.get("grid"),
                            round={"club": c["id"], "champ": h["id"], "round": r["id"]},
                            lengths={k: r.get(k) for k in SESSION_KEYS}))
        return out

    # --- v1.11 (decision 20, point 10): the starting grid --------------------------------------------
    def grid_setting(self, h, r):
        """(mode, n, label) of round r: its own mode, else the championship's
        (default standings). A manual mode with no order set is standings."""
        mode = r.get("grid_mode") or h.get("grid_mode") or "standings"
        n = (r.get("grid_n") if r.get("grid_mode") else h.get("grid_n")) or 0
        if mode == "manual" and not r.get("grid_manual"):
            return "standings", 0, "manual (no order set): standings"
        return mode, n, GRID_LABELS[mode] + (f", top {n}" if mode == "reverse" and n else "")

    def ranked_members(self, h):
        """The standings order of the drivers with a result in a held round."""
        held = [(x, apply_penalties(x["result"]["rows"], x.get("penalties", [])))
                for x in self.rounds_of(h) if x["state"] == "held" and x.get("result")]
        return [x["member"] for x in standings(h, held)
                if any(y["status"] is not None for y in x["results"])]

    def grid_for(self, h, r, drivers, key, now):
        """(grid, label) for round r's frozen drivers at now (point 10)."""
        mode, n, label = self.grid_setting(h, r)
        ranked = [] if mode == "random" else self.ranked_members(h)
        if mode in ("standings", "reverse") and not ranked and drivers:
            label += " (no round held yet: random draw)"
        return start_grid(mode, n, drivers, ranked, r.get("grid_manual"), f"{key}-{int(now)}"), label

    def grid_fields(self, q, t, h, rnd):
        """Check and set grid_mode / grid_n (championship and round; a
        round's null = the championship's) and a round's grid_manual from q
        into t. None or (field, why)."""
        if "grid_mode" in q:
            m = q["grid_mode"]
            if not (m in GRID_MODES or (rnd and m is None)):
                return "grid_mode", "grid: standings, reverse, manual or random"
            t["grid_mode"] = m
        if "grid_n" in q:
            v = q["grid_n"]
            if v is None and rnd:
                t["grid_n"] = None
            elif not is_int(v) or not (v == 0 or 2 <= v <= h["cap"]):
                return "grid_n", f"reverse grid: top 0 (all) or 2-{h['cap']}"
            else:
                t["grid_n"] = v
        if rnd and "grid_manual" in q:
            g = q["grid_manual"]
            if not g:
                t["grid_manual"] = None
            elif not (isinstance(g, list) and all(is_int(x) for x in g) and len(set(g)) == len(g)):
                return "grid_manual", "manual grid: a list of different drivers"
            elif any(str(x) not in h["entrants"] for x in g):
                return "grid_manual", "manual grid: only the championship's entrants"
            else:
                t["grid_manual"] = list(g)
        return None

    def entry_list(self, h, r):
        """The round's drivers: the frozen grid once the room opened (minus
        those out since), else the championship's entrants."""
        if r.get("grid") is not None:
            return [m for m in r["grid"] if str(m) not in r.get("out", {})]
        return sorted(int(m) for m in h["entrants"])

    # --- the clock -----------------------------------------------------------------------------
    def tick(self, now):
        """CC's 15 s timer: freeze entry lists at room open, mark rounds not
        held, the no-report fallback, remove soft-deleted clubs and
        championships after 30 days. Returns log notes."""
        notes = []
        for c, h, r in list(self.all_rounds()):
            if r["state"] not in ("scheduled", "listed", "open", "racing"):
                continue
            key = round_key(c["id"], h["id"], r["id"])
            ph = self.phase(r, now)
            if ph in ("open", "racing") and r.get("grid") is None:
                notes.append(self.freeze(c, h, r, now))
                if r["state"] == "not_held":
                    continue
            if ph != r["state"]:
                r["state"] = ph
                self.mark()
            if r["state"] == "racing":
                notes += self.check_racing(c, h, r, key, now)
        for c in list(self.data["clubs"].values()):
            if c.get("deleted_at") and now - c["deleted_at"] > SOFT_DELETE_S:
                del self.data["clubs"][str(c["id"])]
                notes.append(f"club {c['id']} removed (deleted 30 days ago)")
                self.mark()
                continue
            for h in list(c["champs"].values()):
                if h.get("deleted_at") and now - h["deleted_at"] > SOFT_DELETE_S:
                    del c["champs"][str(h["id"])]
                    notes.append(f"championship {c['id']}-{h['id']} removed (deleted 30 days ago)")
                    self.mark()
        return [n for n in notes if n]

    def freeze(self, c, h, r, now):
        """Room open (point 2): the entry list freezes; old builds and
        blocklisted members are left out (DNS, point 8 rules 3-4; v1.5:
        nobody is left out for the car group); min_players = half the entry list + 1, at
        least 2, at most the size."""
        entrants = sorted(int(m) for m in h["entrants"])
        left = {}
        for m in entrants:
            if self.ctx.blocked(m):
                left[str(m)] = "left out: blocked"
            else:
                ok, why = self.ctx.build_ok(m, strict=False)
                if not ok:
                    left[str(m)] = "left out: " + why
                    self.notice(m, f"old-{c['id']}-{h['id']}-{r['id']}", f"{h['name']} - Round {r.get('n')}",
                                "You were left out of this club round: your game is too old. "
                                "Update to b62 to race club rounds.", now, r["start"] + 3600)
        r["grid"] = [m for m in entrants if str(m) not in left]
        key = round_key(c["id"], h["id"], r["id"])
        order, label = self.grid_for(h, r, r["grid"], key, now)     # v1.11 (decision 20): every round
        if self.session_plan(r) is not None:        # v1.7 (#1524): the Qualy times first, then the mode (v1.11)
            order = list(self.ctx.session_grid(key, order, {int(m): t for m, t in h["entrants"].items()}))
            label = "qualifying, then " + label
        r["order"], r["grid_label"] = order, label
        if order:
            self.changed(0, "grid_frozen", now, c["id"], h["id"], r["id"], after={"mode": label, "grid": order})
        r["left_out"] = left
        r.setdefault("out", {})
        r["size"] = self.size(h, r)
        r["min_players"] = min(r["size"], max(2, len(entrants) // 2 + 1))
        self.mark()
        if not r["grid"]:
            r["state"], r["done_at"], r["note"] = "not_held", int(now), "nobody to race"
            self.version += 1
            return f"round {round_key(c['id'], h['id'], r['id'])}: not held (nobody to race)"
        return (f"round {round_key(c['id'], h['id'], r['id'])}: entry list frozen, {len(r['grid'])} driver(s), "
                f"min {r['min_players']}" + (f", {len(left)} left out" if left else ""))

    def check_racing(self, c, h, r, key, now):
        """A racing round: not held when MP closed its room below the
        minimum (no room started); the no-report fallback after the
        estimated length + 30 min + NO_REPORT_GRACE_S."""
        rooms = [x for x in self.ctx.live_rooms(key) if x.get("phase") not in ("practice", "qualy")]   # v1.7
        started = [x for x in rooms if x.get("state") == "started"]
        if not started:
            closed = rooms and all(x.get("state") == "closed" for x in rooms)
            if closed or now >= r["start"] + NOT_HELD_AFTER_S:
                r["state"], r["done_at"] = "not_held", int(now)
                r["note"] = "below the minimum at the start" if closed else "no room started"
                self.version += 1
                self.mark()
                return [f"round {key}: not held ({r['note']})"]
            return []
        if now >= r["start"] + self.est(r) + SETTLE_FALLBACK_S + NO_REPORT_GRACE_S:
            members = sorted({m for x in started for m in (x.get("members") or [])})
            rec = {"players": [{"member": m, "status": "dnf"} for m in members], "laps": r["laps"]}
            self.settle(c, h, r, rec, now, note="no phone reported: results to be set by hand")
            return [f"round {key}: held with no reports"]
        return []

    def settle_plan(self, key, started):
        """For CC's OmpStore: (seconds after the first finished report,
        latest settle time) of a club round's match, or None."""
        found = self.by_key(key)
        if found is None:
            return None
        _c, _h, r = found
        return SETTLE_AFTER_S, int(started) + self.est(r) + SETTLE_FALLBACK_S

    def by_key(self, key):
        m = re.fullmatch(r"c-(\d+)-(\d+)-(\d+)", key or "")
        if not m:
            return None
        c = self.club(m.group(1), deleted=True)
        h = c["champs"].get(m.group(2)) if c else None
        r = h["rounds"].get(m.group(3)) if h else None
        return (c, h, r) if r else None

    def on_record(self, rec, now):
        """CC settled a club round's match (OmpStore.settle): copy the result
        into the round. Returns a log note."""
        found = self.by_key(rec.get("room"))
        if found is None:
            return ""
        c, h, r = found
        if r["state"] not in ("open", "racing"):
            return f"round {rec.get('room')}: result of match {rec.get('id')} not taken (round {r['state']})"
        self.settle(c, h, r, rec, now)
        return f"round {rec.get('room')}: held, result of match {rec.get('id')} copied"

    def settle(self, c, h, r, rec, now, note=None):
        if r.get("grid") is None:
            self.freeze(c, h, r, now)
        rows = result_rows(rec, r.get("grid") or [], r.get("out", {}), r.get("left_out", {}), self.ctx.primary)
        r["result"] = {"rows": rows, "match": rec.get("id"), "settled": int(now)}
        if note:
            r["result"]["note"] = note
        r["state"], r["done_at"], r["match"] = "held", int(now), rec.get("id")
        if h.get("group_fixed") is None:
            h["group_fixed"] = int(now)             # point 3: fixed once the first round is held
        self.changed(0, "round_held", now, c["id"], h["id"], r["id"], None,
                     {"match": rec.get("id"), "drivers": len(rows)})

    # --- the room file (point 2) ---------------------------------------------------------------
    def room_entries(self, now):
        """Room entries for --custom-rooms-clubs: rounds from T - 24 h until
        an hour after they ended; cancelled, dropped and deleted ones not."""
        out = []
        for c, h, r in self.all_rounds():
            ph = self.phase(r, now)
            if ph in ("scheduled", "cancelled", "dropped"):
                continue
            if ph in ("held", "not_held") and now >= (r.get("done_at") or r["start"]) + KEEP_ENTRY_S:
                continue
            members = self.entry_list(h, r)
            if not members:
                continue
            size = r.get("size") or self.size(h, r)
            mp = r.get("min_players") or min(size, max(2, len(h["entrants"]) // 2 + 1))
            p = self.session_plan(r)                # v1.7 (#1524)
            key = round_key(c["id"], h["id"], r["id"])
            extra = {} if p is None else {
                "phases": [{"kind": x["kind"], "from": iso(x["from"]), "to": iso(x["to"]), "laps": x["laps"]}
                           for x in p["phases"]], "grid": r.get("order"), "fill": 30,
                "member_cars": {str(m): car for m, car in (self.ctx.session_cars(key) or {}).items()
                                if m in members}}                     # v1.9 (decision 24)
            if r.get("order") is not None:          # v1.11 (decision 20): every round's grid
                extra["grid"] = r["order"]
            out.append({"id": round_key(c["id"], h["id"], r["id"]),
                        "name": f"{h['name']} - R{r.get('n')}"[:60], **extra,
                        "open": iso(self.opens_at(r)), "start": iso(r["start"]),
                        "track": r["track"], "laps": r["laps"], "league": self.pay(h["cars"]),
                        "size": max(2, size), "min_players": max(2, min(mp, max(2, size))),
                        "private": True, "members": members, "rated": False, "contact": bool(r["contact"]),
                        "cars": h["cars"], "round": {"club": c["id"], "champ": h["id"], "round": r["id"]},
                        "overflow": False})
        return out

    def source(self, now_fn=time.time):
        """An object with base() for rr3_custom_rooms.CustomRoomsSet: the
        checked room entries, computed again after a change or 2 s."""
        clubs = self

        class Source:
            cache = (None, None, None)

            def base(self, force=False):
                now = now_fn()
                at, stamp, out = self.cache
                if force or out is None or stamp != (clubs.stamp, clubs.version) or now - at >= 2:
                    out = check_rooms({"rooms": clubs.room_entries(now)}, limit=CLUB_ENTRIES_MAX)[0]
                    self.cache = (now, (clubs.stamp, clubs.version), out)
                return out
        return Source()

    def write_rooms(self, path, now):
        """Write --custom-rooms-clubs when its entries changed (.tmp, rename,
        0644). Returns a log note or ""."""
        data = self.room_entries(now)
        if data == self.entries_written or not path:
            return ""
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"rooms": data}, f, indent=1)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
        self.entries_written = data
        return f"club rounds: {len(data)} room entr{'y' if len(data) == 1 else 'ies'} written to {path}"

    # --- the car list window (point 3) ---------------------------------------------------------
    def window(self, member, now, phone=None):
        """(group key, our payout league, round key) to serve member's 10536
        while a round they race is in its window (10 min before the room
        opens until the start), else None. The soonest round wins. v1.5:
        phone (the syncing phone, CC v7.10+) is ignored: no per-phone
        check of the group."""
        best = None
        for c, h, r in self.all_rounds():
            if r["state"] in ("held", "not_held", "cancelled", "dropped"):
                continue
            opens = self.opens_at(r)                # v1.7 (#1524): from the first phase
            if not opens - WINDOW_EARLY_S <= now < r["start"]:
                continue
            if member not in self.entry_list(h, r):
                continue
            if best is None or r["start"] < best[0]:
                best = (r["start"], h["cars"], self.pay(h["cars"]), round_key(c["id"], h["id"], r["id"]))
        return best[1:] if best else None

    # --- notices (point 9) ---------------------------------------------------------------------
    def notice(self, member, nid, title, text, now, until):
        """Queue a change popup for member's next game start (once)."""
        q = self.data["notices"].setdefault(str(member), [])
        if any(x["id"] == nid for x in q):
            return
        q.append({"id": nid, "title": title, "text": text, "at": int(now), "until": int(until)})
        del q[:-20]
        self.mark()

    def news_items(self, member, now, popup_item, in_room):
        """[(item bytes)], note: the round popups (at most two per round per
        entrant) and the queued change popups for member at this 10748.
        popup_item = CC's popup_item; in_room(key, member)."""
        if not member:
            return [], ""
        items, names = [], []
        for c, h, r in self.all_rounds():
            if r["state"] in ("held", "not_held", "cancelled", "dropped") or member not in self.entry_list(h, r):
                continue
            key = round_key(c["id"], h["id"], r["id"])
            opens = self.opens_at(r)                # v1.7 (#1524): a session round opens with its first phase
            told = r.setdefault("told", {}).setdefault(str(member), [])
            track = self.track_name(r)
            if r["start"] - LIST_S <= now < opens - 3600 and 1 not in told:
                text = (f"{track}, {r['laps']} laps. Starts in {rel_time(r['start'] - now)} "
                        f"({time.strftime('%H:%M', time.gmtime(r['start']))} UTC). The room opens "
                        f"{(r['start'] - opens) // 60} min before: Online Multiplayer > ROOMS > JOIN.")
                items.append(popup_item(news_id(f"{key}:1:{member}"), int(now), int(opens),
                                        f"{h['name']} - Round {r.get('n')}", text))
                told.append(1)
                names.append(f"{key} reminder")
            elif opens <= now < r["start"] and 2 not in told and not in_room(key, member):
                text = (f"{track}, {r['laps']} laps, starts in {rel_time(r['start'] - now)}. "
                        "Join now: Online Multiplayer > ROOMS > JOIN.")
                items.append(popup_item(news_id(f"{key}:2:{member}"), int(now), int(r["start"]),
                                        f"Round {r.get('n')} is open", text))
                told.append(2)
                names.append(f"{key} open")
            else:
                continue
            self.mark()
        q = self.data["notices"].pop(str(member), [])
        for x in q:
            if x["until"] > now:
                items.append(popup_item(news_id(f"n:{x['id']}:{member}"), int(now), int(x["until"]), x["title"],
                                        x["text"]))
                names.append(x["id"])
        if q:
            self.mark()
        return items, ("club popups: " + ", ".join(names)) if items else ""

    # --- rate limits ---------------------------------------------------------------------------
    def allow(self, table, member, now, n, window):
        hits = [t for t in table.get(member, []) if now - t < window]
        ok = len(hits) < n
        table[member] = hits + [now] if ok else hits
        if len(table) > 50000:
            table.pop(next(iter(table)))
        return ok

    # --- views ---------------------------------------------------------------------------------
    def round_view(self, c, h, r, now, full=False):
        v = {"id": r["id"], "key": round_key(c["id"], h["id"], r["id"]), "n": r.get("n"), "track": r["track"],
             "track_name": self.track_name(r), "laps": r["laps"], "start": r["start"], "lead": r["lead"],
             "opens": r["start"] - r["lead"], "contact": r["contact"], "state": self.phase(r, now),
             "moved": r.get("moved", 0), "size": r.get("size") or self.size(h, r), "est_s": self.est(r),
             "note": r.get("note"),
             "grid_mode": r.get("grid_label") or self.grid_setting(h, r)[2]}      # v1.11 (decision 20)
        p = self.session_plan(r)                    # v1.7 (#1524): the session's phases (its page: /sessions/<key>)
        v["session"] = None if p is None else {"phases": p["phases"], "t0": p["t0"], "race_open": p["race_open"],
                                               **{k: r.get(k) for k in SESSION_KEYS}}
        if p is not None:
            v["opens"] = p["race_open"]
        if full:
            v["min_players"] = r.get("min_players")
        return v

    def club_summary(self, c, now):
        champs = [h for h in c["champs"].values() if not h.get("deleted_at")]
        nxt = []
        for h in champs:
            for r in self.rounds_of(h):
                if self.phase(r, now) in ("scheduled", "listed", "open", "racing"):
                    nxt.append(dict(self.round_view(c, h, r, now), champ=h["id"], champ_name=h["name"]))
                    break
        nxt.sort(key=lambda x: x["start"])
        return {"id": c["id"], "name": c["name"], "desc": c["desc"], "listed": c["listed"], "joining": c["joining"],
                "members": len(c["members"]), "frozen": c.get("frozen", False),
                "champs": [{"id": h["id"], "name": h["name"], "season": h["season"], "status": self.status(h)}
                           for h in sorted(champs, key=lambda h: h["id"])],
                "next": nxt[:3]}

    def change_rows(self, key, limit=100):
        out = []
        for row in reversed(self.changes.get(key, [])[-limit:]):
            if row["action"] in ("round_held",):
                continue
            out.append({"t": row["t"], "by": self.ctx.name(row["by"]) if row["by"] else "server",
                        "action": row["action"], "round": row["round"], "after": row["after"]})
        return out

    def standings_of(self, c, h):
        k = f"{c['id']}-{h['id']}"
        hit = self.cache.get(k)
        if hit and hit[0] == self.version:
            return hit[1]
        held = [(r, apply_penalties(r["result"]["rows"], r.get("penalties", [])))
                for r in self.rounds_of(h) if r["state"] == "held" and r.get("result")]
        rows = standings(h, held, self.ctx.name)
        for x in rows:
            del x["member"]
        self.cache[k] = (self.version, rows)
        if len(self.cache) > 2000:
            self.cache.pop(next(iter(self.cache)))
        return rows

    def champ_view(self, c, h, now):
        rounds = self.rounds_of(h)
        groups = self.ctx.groups() or {}
        return {"id": h["id"], "key": f"{c['id']}-{h['id']}", "name": h["name"], "desc": h.get("desc", ""),
                "club": {"id": c["id"], "name": c["name"]}, "season": h["season"], "prev": h.get("prev"),
                "next": h.get("next"), "status": self.status(h), "finished_at": self.finished_at(h),
                "locked": self.locked(h, now),
                "lock_at": (self.finished_at(h) + LOCK_S) if self.finished_at(h) else None,
                "cars": group_info(h["cars"], groups.get(h["cars"], []), self.ctx.car_pr),
                "pay": LEAGUE_NAMES[self.pay(h["cars"])],
                "points": h["points"], "custom": h.get("custom"), "fl_bonus": h.get("fl_bonus", False),
                "drops": h.get("drops", 0), "drops_from": h.get("drops_from", 0), "entry": h["entry"],
                "cap": h["cap"], "deleted": bool(h.get("deleted_at")),
                "grid_mode": h.get("grid_mode") or "standings", "grid_n": h.get("grid_n") or 0,    # v1.11
                "entrants": sorted(({"name": self.ctx.name(int(m))} for m in h["entrants"]),
                                   key=lambda x: x["name"].casefold()),
                "withdrawn": sorted(self.ctx.name(int(m)) for m in h.get("withdrawn", {})
                                    if m not in h["entrants"]),
                "calendar": [self.round_view(c, h, r, now) for r in rounds],
                "standings": self.standings_of(c, h),
                "penalties": [dict(self.penalty_view(p), round=r["id"], n=r.get("n"))
                              for r in rounds for p in r.get("penalties", [])],
                "changes": self.change_rows(f"{c['id']}-{h['id']}")}

    def penalty_view(self, p):
        v = {"type": p["type"], "name": self.ctx.name(p["member"]), "why": p.get("why", ""),
             "by": self.ctx.name(p["by"]), "at": p["at"]}
        for k in ("ms", "status", "time_ms", "laps"):
            if k in p:
                v[k] = p[k]
        return v

    def round_page(self, c, h, r, now, admin=False):
        v = dict(self.round_view(c, h, r, now, full=True), champ={"id": h["id"], "name": h["name"]},
                 club={"id": c["id"], "name": c["name"]}, result=None)
        if r.get("result"):
            cl = apply_penalties(r["result"]["rows"], r.get("penalties", []))
            pts = round_points(cl, h)
            lead = next((x for x in cl if x["status"] == "finished"), None)
            rows = []
            for x in cl:
                row = {"pos": x["pos"], "name": self.ctx.name(x["member"]), "status": x["status"],
                       "time_ms": x.get("time_ms"), "laps": x.get("laps"), "best_ms": x.get("best_ms"),
                       "car": self.ctx.car_pr.get(x.get("car"), (None,))[0] if x.get("car") else None,
                       "points": pts.get(x["member"], 0), "note": x.get("note"),
                       "penalty_ms": x.get("penalty_ms"), "manual": x.get("manual", False)}
                if lead and x["status"] == "finished" and x is not lead:
                    row["gap_ms"] = x["time_ms"] - lead["time_ms"]
                if lead and x["status"] == "running":
                    row["laps_down"] = (lead.get("laps") or r["laps"]) - (x.get("laps") or 0)
                if admin:
                    row["member"] = x["member"]
                rows.append(row)
            v["result"] = {"rows": rows, "note": r["result"].get("note"), "settled": r["result"]["settled"]}
        v["penalties"] = [dict(self.penalty_view(p), index=i) for i, p in enumerate(r.get("penalties", []))]
        v["changes"] = [x for x in self.change_rows(f"{c['id']}-{h['id']}") if x["round"] == r["id"]]
        v["locked"] = self.locked(h, now)
        v["start_grid"] = None if r.get("order") is None else [self.ctx.name(m) for m in r["order"]]   # v1.11
        return v

    # --- writes: clubs and members -------------------------------------------------------------
    def create_club(self, member, q, now):
        if not self.is_host(member):
            return 403, {"error": "only championship hosts can create clubs (apply in our Discord)"}, "not a host"
        if len(self.owned(member)) >= HOST_CLUBS_MAX:
            return 409, {"error": f"a host owns at most {HOST_CLUBS_MAX} clubs"}, "3 clubs"
        name, why = clean_text(q.get("name"), NAME_MAX)
        desc, why2 = clean_text(q.get("desc", ""), DESC_MAX, "description", blank=True)
        if why or why2:
            return 400, {"error": why or why2, "field": "name" if why else "desc"}, why or why2
        if any(c["name"].casefold() == name.casefold() for c in self.data["clubs"].values()
               if not c.get("deleted_at")):
            return 409, {"error": "a club with that name exists", "field": "name"}, "name taken"
        joining = q.get("joining", "request")
        listed = q.get("listed", True)
        if joining not in ("request", "invite") or not isinstance(listed, bool):
            return 400, {"error": "joining: request or invite; listed: true or false"}, "bad options"
        cid = self.new_id()
        c = {"id": cid, "name": name, "desc": desc, "owner": member, "admins": [], "listed": listed,
             "joining": joining, "members": {str(member): int(now)}, "requests": {}, "invites": {},
             "frozen": False, "deleted_at": None, "created": int(now), "champs": {}}
        self.data["clubs"][str(cid)] = c
        self.changed(member, "club_create", now, cid, after={"name": name})
        return 200, {"ok": True, "id": cid}, f"club {cid} created"

    def member_action(self, member, cid, action, now):
        """me/clubs/<id>/request|cancel|accept|decline|leave."""
        c = self.club(cid)
        if c is None:
            return 404, {"error": "no such club"}, "no club"
        if c.get("frozen"):
            return 409, {"error": "this club is frozen"}, "frozen"
        sm = str(member)
        if action == "request":
            if sm in c["members"]:
                return 409, {"error": "you are already a member"}, "member"
            if c["joining"] != "request":
                return 409, {"error": "this club joins by invite only"}, "invite only"
            if self.ctx.blocked(member):
                return 403, {"error": "blocked"}, "blocked"
            if not self.allow(self.joins, member, now, JOIN_REQUESTS_DAY, 86400):
                return 429, {"error": f"at most {JOIN_REQUESTS_DAY} join requests a day"}, "rate"
            if sm in c["invites"]:
                return self.member_action(member, cid, "accept", now)
            c["requests"][sm] = int(now)
            self.changed(member, "request", now, c["id"], after={"member": member})
            return 200, {"ok": True, "state": "requested"}, "requested"
        if action == "cancel":
            if c["requests"].pop(sm, None) is None:
                return 404, {"error": "no request"}, "no request"
            self.changed(member, "request_cancel", now, c["id"], after={"member": member})
            return 200, {"ok": True}, "cancelled"
        if action in ("accept", "decline"):
            if sm not in c["invites"]:
                return 404, {"error": "no invite"}, "no invite"
            del c["invites"][sm]
            if action == "accept":
                if len(c["members"]) >= CLUB_MEMBERS_MAX:
                    return 409, {"error": f"the club is full ({CLUB_MEMBERS_MAX} members)"}, "full"
                c["members"][sm] = int(now)
                c["requests"].pop(sm, None)
            self.changed(member, "invite_" + action, now, c["id"], after={"member": member})
            return 200, {"ok": True}, action
        if action == "leave":
            if c["owner"] == member:
                return 409, {"error": "the owner can't leave: transfer the club first"}, "owner"
            if sm not in c["members"]:
                return 404, {"error": "not a member"}, "not a member"
            self.drop_member(c, member, now, "left the club")
            self.changed(member, "leave", now, c["id"], after={"member": member})
            return 200, {"ok": True}, "left"
        return 404, {"error": "unknown"}, "unknown"

    def drop_member(self, c, m, now, why):
        """Out of the club and its entry lists (point 8 rule 5); a round
        whose room is open keeps them as DNS."""
        sm = str(m)
        c["members"].pop(sm, None)
        if m in c["admins"]:
            c["admins"].remove(m)
        for h in c["champs"].values():
            self.withdraw(c, h, m, now, why)

    def withdraw(self, c, h, m, now, why):
        sm = str(m)
        if h["entrants"].pop(sm, None) is None:
            return False
        h.setdefault("withdrawn", {})[sm] = int(now)
        for r in h["rounds"].values():
            if r.get("grid") is not None and m in r["grid"] and r["state"] in ("open", "racing"):
                r.setdefault("out", {})[sm] = why
        self.version += 1
        return True

    def register(self, member, cid, hid, action, now):
        """me/championships/<club>-<champ>/register|withdraw."""
        c, h = self.club(cid), self.champ(cid, hid)
        if c is None or h is None:
            return 404, {"error": "no such championship"}, "no champ"
        if c.get("frozen"):
            return 409, {"error": "this club is frozen"}, "frozen"
        sm = str(member)
        if action == "withdraw":
            if not self.withdraw(c, h, member, now, "withdrew"):
                return 404, {"error": "you are not entered"}, "not entered"
            self.changed(member, "withdraw", now, c["id"], h["id"], after={"member": member})
            return 200, {"ok": True}, "withdrew"
        if sm not in c["members"]:
            return 403, {"error": "only club members can register"}, "not a member"
        if self.status(h) != "running":
            return 409, {"error": "this championship has finished"}, "finished"
        if h["entry"] != "open":
            return 409, {"error": "the club's admins pick the entry list"}, "picked"
        if sm in h["entrants"]:
            return 200, {"ok": True, "state": "entered"}, "already"
        why = self.entry_problem(h, member, own=True)
        if why:
            return 409, {"error": why}, why
        h["entrants"][sm] = int(now)
        h.get("withdrawn", {}).pop(sm, None)
        self.version += 1
        self.changed(member, "register", now, c["id"], h["id"], after={"member": member})
        return 200, {"ok": True, "state": "entered"}, "registered"

    def entry_problem(self, h, member, own=False):
        """Why member can't be entered, or "" (cap, smallest track, builds,
        blocklist; point 8 rules 3-4; v1.5: no car group check). own:
        member registers (else an admin enters them)."""
        if self.ctx.blocked(member):
            return "blocked members can't register"
        ok, why = self.ctx.build_ok(member)
        if not ok:
            return why
        if len(h["entrants"]) >= h["cap"]:
            return f"the entry list is full ({h['cap']})"
        smallest = min((self.seats(r["track"]) for r in h["rounds"].values()
                        if r["state"] not in ("held", "dropped", "cancelled", "not_held")), default=99)
        if len(h["entrants"]) >= smallest:
            return f"a round's track seats {smallest}: the entry list is full"
        return ""

    # --- writes: club admin --------------------------------------------------------------------
    def admin(self, member, cid, action, q, now):
        """POST clubs/<id>/admin/<action> (point 8's table). Returns (HTTP
        status, answer, log note)."""
        c = self.club(cid)
        if c is None:
            return 404, {"error": "no such club"}, "no club"
        staff = self.ctx.is_staff(member)
        role = self.role(c, member)
        if role not in ("owner", "admin") and not staff:
            return 403, {"error": "club admins only"}, "not an admin"
        if c.get("frozen") and not staff:
            return 409, {"error": "this club is frozen (read-only)"}, "frozen"
        if not staff and not self.allow(self.actions, member, now, ADMIN_ACTIONS_MIN, 60):
            return 429, {"error": f"at most {ADMIN_ACTIONS_MIN} admin actions a minute"}, "rate"
        owner = role == "owner" or staff
        fn = getattr(self, "a_" + action, None)
        if fn is None:
            return 404, {"error": "unknown action"}, f"unknown {action}"
        try:
            return fn(member, c, q, now, owner, staff)
        except (KeyError, TypeError, ValueError) as e:
            return 400, {"error": f"bad request ({e.__class__.__name__}: {e})"}, f"{action}: bad body"

    def _member_arg(self, c, q):
        m = q.get("member")
        if is_int(m):
            return m
        name = q.get("name")
        if isinstance(name, str) and name.strip():
            return self.ctx.find(name.strip())
        return None

    def a_edit(self, by, c, q, now, owner, staff):
        before = {k: c[k] for k in ("desc", "listed", "joining")}
        if "desc" in q:
            desc, why = clean_text(q["desc"], DESC_MAX, "description", blank=True)
            if why:
                return 400, {"error": why, "field": "desc"}, why
            c["desc"] = desc
        if "listed" in q:
            if not isinstance(q["listed"], bool):
                return 400, {"error": "listed: true or false"}, "listed"
            c["listed"] = q["listed"]
        if "joining" in q:
            if q["joining"] not in ("request", "invite"):
                return 400, {"error": "joining: request or invite"}, "joining"
            c["joining"] = q["joining"]
        self.changed(by, "club_edit", now, c["id"], before=before, after={k: c[k] for k in before})
        return 200, {"ok": True}, "edited"

    def a_approve(self, by, c, q, now, owner, staff):
        m = self._member_arg(c, q)
        if str(m) not in c["requests"]:
            return 404, {"error": "no such request"}, "no request"
        if len(c["members"]) >= CLUB_MEMBERS_MAX:
            return 409, {"error": f"the club is full ({CLUB_MEMBERS_MAX} members)"}, "full"
        del c["requests"][str(m)]
        c["members"][str(m)] = int(now)
        self.notice(m, f"approved-{c['id']}", f"Welcome to {c['name']}",
                    "Your request to join was approved. See its championships on the PRR site > Clubs.",
                    now, now + 14 * 86400)
        self.changed(by, "approve", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"approved {m}"

    def a_decline(self, by, c, q, now, owner, staff):
        m = self._member_arg(c, q)
        if c["requests"].pop(str(m), None) is None:
            return 404, {"error": "no such request"}, "no request"
        self.changed(by, "decline", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"declined {m}"

    def a_invite(self, by, c, q, now, owner, staff):
        m = self._member_arg(c, q)
        if not is_int(m) or m <= 0:
            return 404, {"error": "no such player"}, "no player"
        if str(m) in c["members"]:
            return 409, {"error": "already a member"}, "member"
        if len(c["invites"]) >= CLUB_MEMBERS_MAX:
            return 409, {"error": "too many open invites"}, "invites"
        c["invites"][str(m)] = int(now)
        self.changed(by, "invite", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"invited {m}"

    def a_uninvite(self, by, c, q, now, owner, staff):
        m = self._member_arg(c, q)
        if c["invites"].pop(str(m), None) is None:
            return 404, {"error": "no such invite"}, "no invite"
        self.changed(by, "uninvite", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"uninvited {m}"

    def a_remove(self, by, c, q, now, owner, staff):
        m = self._member_arg(c, q)
        if str(m) not in c["members"]:
            return 404, {"error": "not a member"}, "not a member"
        if m == c["owner"] or (m in c["admins"] and not owner):
            return 403, {"error": "admins can't remove the owner or another admin"}, "protected"
        self.drop_member(c, m, now, "removed from the club")
        self.changed(by, "remove", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"removed {m}"

    def a_admin_add(self, by, c, q, now, owner, staff):
        if not owner:
            return 403, {"error": "only the owner names admins"}, "not owner"
        m = self._member_arg(c, q)
        if str(m) not in c["members"] or m == c["owner"]:
            return 409, {"error": "pick a club member"}, "not a member"
        if m not in c["admins"]:
            c["admins"].append(m)
        self.changed(by, "admin_add", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"admin {m}"

    def a_admin_remove(self, by, c, q, now, owner, staff):
        if not owner:
            return 403, {"error": "only the owner removes admins"}, "not owner"
        m = self._member_arg(c, q)
        if m not in c["admins"]:
            return 404, {"error": "not an admin"}, "not admin"
        c["admins"].remove(m)
        self.changed(by, "admin_remove", now, c["id"], after={"member": m})
        return 200, {"ok": True}, f"admin {m} removed"

    def a_delete(self, by, c, q, now, owner, staff):
        if not owner:
            return 403, {"error": "only the owner deletes the club"}, "not owner"
        self.soft_delete(c, None, now)
        self.changed(by, "club_delete", now, c["id"])
        return 200, {"ok": True}, "deleted"

    def soft_delete(self, c, h, now):
        """Hidden at once, removed after 30 days; rounds not yet raced are
        cancelled (their room entries go, MP closes an open room)."""
        targets = [h] if h is not None else list(c["champs"].values())
        for x in targets:
            for r in x["rounds"].values():
                if r["state"] in ("scheduled", "listed", "open"):
                    r["state"], r["note"] = "cancelled", "deleted"
        if h is None:
            c["deleted_at"] = int(now)
        else:
            h["deleted_at"] = int(now)
        self.version += 1

    def a_transfer(self, by, c, q, now, owner, staff):
        if not owner:
            return 403, {"error": "only the owner transfers the club"}, "not owner"
        m = self._member_arg(c, q)
        if not is_int(m) or not self.is_host(m):
            return 409, {"error": "the new owner must be a championship host"}, "not a host"
        if len(self.owned(m)) >= HOST_CLUBS_MAX:
            return 409, {"error": f"that host already owns {HOST_CLUBS_MAX} clubs"}, "3 clubs"
        old = c["owner"]
        c["owner"] = m
        c["members"].setdefault(str(m), int(now))
        if m in c["admins"]:
            c["admins"].remove(m)
        if old not in c["admins"] and str(old) in c["members"]:
            c["admins"].append(old)
        self.changed(by, "transfer", now, c["id"], before={"owner": old}, after={"owner": m})
        return 200, {"ok": True}, f"transferred to {m}"

    # --- writes: championships -----------------------------------------------------------------
    def champ_fields(self, q, h, now):
        """Check and set a championship's settings from q (create and edit).
        Returns None or (status, answer, note)."""
        if "name" in q or h.get("name") is None:
            name, why = clean_text(q.get("name"), CHAMP_NAME_MAX)
            if why:
                return 400, {"error": why, "field": "name"}, why
            h["name"] = name
        if "desc" in q:
            desc, why = clean_text(q["desc"], DESC_MAX, "description", blank=True)
            if why:
                return 400, {"error": why, "field": "desc"}, why
            h["desc"] = desc
        if "cars" in q or h.get("cars") is None:
            key = q.get("cars")
            if h.get("group_fixed") and key != h.get("cars"):
                return 409, {"error": "the car group is fixed once the first round is held", "field": "cars"}, \
                    "group fixed"
            ok, why = self.group_ready(key) if isinstance(key, str) else (False, "pick a car group")
            if not ok:
                return 400, {"error": f"car group: {why}", "field": "cars"}, why
            h["cars"] = key
        if "points" in q:
            if q["points"] not in POINTS_PRESETS:
                return 400, {"error": "points: full_grid, f1 or custom", "field": "points"}, "points"
            h["points"] = q["points"]
        if h.get("points") == "custom":
            vals = q.get("custom", h.get("custom"))
            if not (isinstance(vals, list) and 1 <= len(vals) <= 22 and all(is_int(v) and 0 <= v <= 1000
                                                                             for v in vals)):
                return 400, {"error": "custom points: 1-22 whole numbers (0-1000)", "field": "custom"}, "custom"
            h["custom"] = list(vals)
        for k, lo, hi in (("drops", 0, 20), ("drops_from", 0, 99)):
            if k in q:
                if not is_int(q[k]) or not lo <= q[k] <= hi:
                    return 400, {"error": f"{k}: {lo}-{hi}", "field": k}, k
                h[k] = q[k]
        if "fl_bonus" in q:
            if not isinstance(q["fl_bonus"], bool):
                return 400, {"error": "fl_bonus: true or false", "field": "fl_bonus"}, "fl"
            h["fl_bonus"] = q["fl_bonus"]
        if "entry" in q:
            if q["entry"] not in ("open", "pick"):
                return 400, {"error": "entry: open or pick", "field": "entry"}, "entry"
            h["entry"] = q["entry"]
        if "cap" in q:
            cap = q["cap"]
            smallest = min((self.seats(r["track"]) for r in h["rounds"].values()
                            if r["state"] not in FINAL), default=SIZE[1])
            if not is_int(cap) or not SIZE[0] <= cap <= SIZE[1]:
                return 400, {"error": f"entry cap: {SIZE[0]}-{SIZE[1]}", "field": "cap"}, "cap"
            if cap > smallest:
                return 400, {"error": f"entry cap: at most {smallest} (the smallest grid in the calendar)",
                             "field": "cap"}, "cap"
            if cap < len(h["entrants"]):
                return 400, {"error": f"entry cap: {len(h['entrants'])} are entered", "field": "cap"}, "cap"
            h["cap"] = cap
        bad = self.grid_fields(q, h, h, False)      # v1.11 (decision 20)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        return None

    def a_champ_create(self, by, c, q, now, owner, staff):
        if len(self.running(c)) >= CLUB_CHAMPS_MAX:
            return 409, {"error": f"at most {CLUB_CHAMPS_MAX} championships running at once"}, "5 running"
        h = {"id": None, "name": None, "desc": "", "season": 1, "prev": None, "next": None, "deleted_at": None,
             "cars": None, "points": "full_grid", "custom": None, "fl_bonus": False, "drops": 0, "drops_from": 0,
             "entry": "open", "cap": SIZE[1], "entrants": {}, "withdrawn": {}, "created": int(now), "rounds": {},
             "group_fixed": None, "next_n": 1, "grid_mode": "standings", "grid_n": 0}
        bad = self.champ_fields(q, h, now)
        if bad:
            return bad
        h["id"] = self.new_id()
        c["champs"][str(h["id"])] = h
        self.changed(by, "champ_create", now, c["id"], h["id"], after={"name": h["name"], "cars": h["cars"]})
        return 200, {"ok": True, "id": h["id"], "key": f"{c['id']}-{h['id']}"}, f"champ {h['id']} created"

    def _champ(self, c, q):
        h = c["champs"].get(str(q.get("champ")))
        return h if h is not None and not h.get("deleted_at") else None

    def a_champ_edit(self, by, c, q, now, owner, staff):
        h = self._champ(c, q)
        if h is None:
            return 404, {"error": "no such championship"}, "no champ"
        before = {k: h.get(k) for k in ("name", "desc", "cars", "points", "custom", "fl_bonus", "drops",
                                        "drops_from", "entry", "cap", "grid_mode", "grid_n")}
        q = {k: v for k, v in q.items() if k != "champ"}
        if "name" in q and not staff:
            q.pop("name")                       # point 8: renaming is staff's
        work = json.loads(json.dumps(h))
        bad = self.champ_fields(q, work, now)
        if bad:
            return bad
        h.update(work)
        self.changed(by, "champ_edit", now, c["id"], h["id"], before=before,
                     after={k: h.get(k) for k in before})
        return 200, {"ok": True}, "edited"

    def a_champ_delete(self, by, c, q, now, owner, staff):
        h = self._champ(c, q)
        if h is None:
            return 404, {"error": "no such championship"}, "no champ"
        self.soft_delete(c, h, now)
        self.changed(by, "champ_delete", now, c["id"], h["id"])
        return 200, {"ok": True}, "deleted"

    def a_champ_next(self, by, c, q, now, owner, staff):
        """Seasons by duplicate (decision 12): same settings, no rounds, no
        entrants, linked to the previous season."""
        h = self._champ(c, q)
        if h is None:
            return 404, {"error": "no such championship"}, "no champ"
        if h.get("next"):
            return 409, {"error": "the next season exists already", "next": h["next"]}, "exists"
        if len(self.running(c)) >= CLUB_CHAMPS_MAX:
            return 409, {"error": f"at most {CLUB_CHAMPS_MAX} championships running at once"}, "5 running"
        ok, why = self.group_ready(h["cars"])
        if not ok:
            return 409, {"error": f"car group: {why}"}, why
        n = {k: json.loads(json.dumps(h[k])) for k in ("name", "desc", "cars", "points", "custom", "fl_bonus",
                                                         "drops", "drops_from", "entry", "cap")}
        n.update(grid_mode=h.get("grid_mode") or "standings", grid_n=h.get("grid_n") or 0)     # v1.11
        n.update(id=self.new_id(), season=h["season"] + 1, prev=f"{c['id']}-{h['id']}", next=None, deleted_at=None,
                 entrants={}, withdrawn={}, created=int(now), rounds={}, group_fixed=None, next_n=1)
        c["champs"][str(n["id"])] = n
        h["next"] = f"{c['id']}-{n['id']}"
        self.changed(by, "champ_next", now, c["id"], n["id"], after={"prev": h["id"], "season": n["season"]})
        return 200, {"ok": True, "id": n["id"], "key": f"{c['id']}-{n['id']}"}, f"season {n['season']}"

    def a_entrant_add(self, by, c, q, now, owner, staff):
        h = self._champ(c, q)
        m = self._member_arg(c, q)
        if h is None:
            return 404, {"error": "no such championship"}, "no champ"
        if str(m) not in c["members"]:
            return 409, {"error": "only club members can be entered"}, "not a member"
        if str(m) in h["entrants"]:
            return 200, {"ok": True}, "already"
        why = self.entry_problem(h, m)
        if why:
            return 409, {"error": why}, why
        h["entrants"][str(m)] = int(now)
        h.get("withdrawn", {}).pop(str(m), None)
        self.changed(by, "entrant_add", now, c["id"], h["id"], after={"member": m})
        return 200, {"ok": True}, f"entered {m}"

    def a_entrant_remove(self, by, c, q, now, owner, staff):
        h = self._champ(c, q)
        m = self._member_arg(c, q)
        if h is None or not self.withdraw(c, h, m, now, "taken off the entry list"):
            return 404, {"error": "not entered"}, "not entered"
        self.changed(by, "entrant_remove", now, c["id"], h["id"], after={"member": m})
        return 200, {"ok": True}, f"removed {m}"

    # --- writes: rounds (points 2 and 7) -------------------------------------------------------
    def round_checks(self, c, h, r, now, skip=None):
        """Point 7's checks for round r (a dict with track, laps, start,
        lead, contact). None, or (field, why)."""
        start = r.get("start")
        if not is_int(start):
            return "start", "date and time: UTC, like 2026-12-20T21:00Z"
        if not now + AHEAD[0] <= start <= now + AHEAD[1]:
            return "start", "the start must be 1 hour to 90 days from now"
        if not is_int(r.get("track")) or r["track"] not in self.ctx.tracks:
            return "track", "pick a track from the list"
        if not is_int(r.get("laps")) or not LAPS[0] <= r["laps"] <= LAPS[1]:
            return "laps", f"laps: {LAPS[0]}-{LAPS[1]}"
        if r.get("lead") not in [m * 60 for m in LEADS]:
            return "lead", "the room opens 15, 30 or 60 minutes before"
        if not isinstance(r.get("contact"), bool):
            return "contact", "contact: on or off"
        if any(r.get(k) is not None for k in SESSION_KEYS):     # v1.7 (#1524): Practice and Qualy
            import rr3_sessions
            _x, bad = rr3_sessions.check_lengths({k: r.get(k) for k in SESSION_KEYS})
            if bad:
                return bad
        seats = self.seats(r["track"])
        if seats < len(h["entrants"]):
            return "track", f"this track seats {seats}; your championship has {len(h['entrants'])} entrants"
        ok, why = self.group_ready(h["cars"])
        if not ok and not h.get("group_fixed"):
            return "cars", f"car group: {why}"
        wk = week_of(start)
        n = sum(1 for x in (r2 for h2 in c["champs"].values() if not h2.get("deleted_at")
                            for r2 in h2["rounds"].values())
                if x is not skip and x["state"] not in ("cancelled", "dropped") and week_of(x["start"]) == wk)
        if n >= CLUB_WEEK_ROUNDS_MAX:
            return "start", f"at most {CLUB_WEEK_ROUNDS_MAX} rounds per club per week (Monday to Sunday UTC)"
        a0, a1 = self.opens_at(r), start + self.est(r)
        mine = set(int(m) for m in h["entrants"])
        busy = 0
        for c2, h2, x in self.all_rounds():
            if x is skip or x["state"] in ("cancelled", "dropped", "held", "not_held"):
                continue
            b0, b1 = self.opens_at(x), x["start"] + self.est(x)
            if b0 < a1 and a0 < b1:
                busy += 1
                if c2 is c and mine & set(self.entry_list(h2, x)):
                    return "start", "it overlaps another round of this club with the same drivers"
        if busy >= SERVER_ROUNDS_MAX:
            return "start", f"{SERVER_ROUNDS_MAX} club rounds already race at that time on the server; pick another"
        return None

    def _round(self, c, q):
        h = self._champ(c, q)
        r = h["rounds"].get(str(q.get("round"))) if h else None
        return h, r

    def round_input(self, q, base=None):
        r = dict(base or {"lead": 900, "contact": True})
        if "start" in q:
            r["start"] = parse_start(q["start"])
        for k in ("track", "laps", "contact"):
            if k in q:
                r[k] = q[k]
        if "lead" in q:
            r["lead"] = q["lead"] * 60 if is_int(q["lead"]) else None
        for k in SESSION_KEYS:                      # v1.7 (#1524)
            if k in q:
                r[k] = q[k]
        return r

    def a_round_create(self, by, c, q, now, owner, staff):
        h = self._champ(c, q)
        if h is None:
            return 404, {"error": "no such championship"}, "no champ"
        r = self.round_input(q)
        bad = self.round_checks(c, h, r, now)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        r.update({k: None for k in GRID_KEYS})
        bad = self.grid_fields(q, r, h, True)       # v1.11 (decision 20)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        rid = self.new_id()
        n = h.get("next_n", len(h["rounds"]) + 1)
        h["next_n"] = n + 1
        r.update(id=rid, n=n, state="scheduled", moved=0, size=None, min_players=None, grid=None, left_out={},
                 out={}, result=None, penalties=[], done_at=None, match=None, created=int(now), told={})
        h["rounds"][str(rid)] = r
        self.changed(by, "round_create", now, c["id"], h["id"], rid,
                     after={k: r.get(k) for k in ("track", "laps", "start", "lead", "contact") + SESSION_KEYS
                            + GRID_KEYS if r.get(k) is not None})
        return 200, {"ok": True, "id": rid, "key": round_key(c["id"], h["id"], rid)}, f"round {rid} created"

    def use_move(self, r, now, why):
        """The round's one reschedule (decision 17, point 2). None or why not."""
        if r.get("moved", 0) >= 1:
            return f"this round was already rescheduled once ({why}): drop it instead"
        return None

    def tell_entrants(self, c, h, r, nid, title, text, now):
        for m in self.entry_list(h, r):
            self.notice(m, nid, title, text, now, max(now + 3600, r["start"]))

    def a_round_edit(self, by, c, q, now, owner, staff):
        h, r = self._round(c, q)
        if r is None:
            return 404, {"error": "no such round"}, "no round"
        if self.phase(r, now) not in ("scheduled", "listed"):
            return 409, {"error": "the round can be edited only until its room opens"}, "opened"
        new = self.round_input(q, r)
        before = {k: r.get(k) for k in ("track", "laps", "start", "lead", "contact") + SESSION_KEYS}   # v1.7
        after = {k: new.get(k) for k in before}
        if before == after:
            return 200, {"ok": True}, "no change"
        late = now >= r["start"] - LIST_S or (new["start"] != r["start"] and now >= new["start"] - LIST_S)
        if late:
            why = self.use_move(r, now, "a change in the last 24 h")
            if why:
                return 409, {"error": why}, why
        bad = self.round_checks(c, h, new, now, skip=r)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        r.update(after)
        if late:
            r["moved"] = r.get("moved", 0) + 1
            r["told"] = {}
        if new["start"] != before["start"] and self.phase(r, now) == "scheduled":
            r["state"] = "scheduled"
        if late or before["start"] != r["start"]:
            self.tell_entrants(c, h, r, f"moved-{r['id']}-{r['start']}", f"{h['name']} - Round {r.get('n')}",
                               f"Rescheduled: now {time.strftime('%a %d %b %H:%M', time.gmtime(r['start']))} UTC, "
                               f"{self.track_name(r)}, {r['laps']} laps.", now)
        self.changed(by, "round_edit", now, c["id"], h["id"], r["id"], before=before, after=after)
        return 200, {"ok": True, "moved": r["moved"]}, "edited"

    def a_round_grid(self, by, c, q, now, owner, staff):
        """v1.11 (decision 20, point 10): a round's grid mode, top N and
        manual order (null = the championship's), until the grid freezes
        when the race room opens. Not a reschedule."""
        h, r = self._round(c, q)
        if r is None:
            return 404, {"error": "no such round"}, "no round"
        if r.get("grid") is not None or self.phase(r, now) not in ("scheduled", "listed"):
            return 409, {"error": "the grid is frozen (the room is open)"}, "grid frozen"
        before = {k: r.get(k) for k in GRID_KEYS}
        work = dict(before)
        bad = self.grid_fields({k: q[k] for k in GRID_KEYS if k in q}, work, h, True)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        if work == before:
            return 200, {"ok": True, "grid_mode": self.grid_setting(h, r)[2]}, "no change"
        r.update(work)
        self.changed(by, "round_grid", now, c["id"], h["id"], r["id"], before=before, after=work)
        return 200, {"ok": True, "grid_mode": self.grid_setting(h, r)[2]}, "grid set"

    def a_round_cancel(self, by, c, q, now, owner, staff):
        h, r = self._round(c, q)
        if r is None:
            return 404, {"error": "no such round"}, "no round"
        if self.phase(r, now) not in ("scheduled", "listed", "open"):
            return 409, {"error": "a racing or finished round can't be cancelled"}, "too late"
        why = self.use_move(r, now, "a cancel")
        if why:
            return 409, {"error": why}, why
        r["state"], r["moved"], r["note"] = "cancelled", r.get("moved", 0) + 1, "cancelled"
        r["grid"], r["left_out"], r["out"], r["told"] = None, {}, {}, {}
        r["order"], r["grid_label"] = None, None    # v1.11
        self.tell_entrants(c, h, r, f"cancel-{r['id']}", f"{h['name']} - Round {r.get('n')}",
                           "This round was cancelled. The club may set a new date.", now)
        self.changed(by, "round_cancel", now, c["id"], h["id"], r["id"])
        return 200, {"ok": True}, "cancelled"

    def a_round_reschedule(self, by, c, q, now, owner, staff):
        """A round not held or cancelled gets a new date (once)."""
        h, r = self._round(c, q)
        if r is None:
            return 404, {"error": "no such round"}, "no round"
        if r["state"] not in ("not_held", "cancelled"):
            return 409, {"error": "only a round not held or cancelled can be rescheduled (edit it instead)"}, \
                "state"
        if r["state"] == "not_held":
            why = self.use_move(r, now, "after not held")
            if why:
                return 409, {"error": why}, why
        new = self.round_input(q, r)
        bad = self.round_checks(c, h, new, now, skip=r)
        if bad:
            return 400, {"error": bad[1], "field": bad[0]}, bad[1]
        before = {"start": r["start"], "state": r["state"]}
        if r["state"] == "not_held":
            r["moved"] = r.get("moved", 0) + 1
        r.update({k: new[k] for k in ("track", "laps", "start", "lead", "contact")})
        r.update(state="scheduled", grid=None, left_out={}, out={}, told={}, done_at=None, note=None,
                 size=None, min_players=None, order=None, grid_label=None)       # v1.11: order, grid_label
        self.tell_entrants(c, h, r, f"moved-{r['id']}-{r['start']}", f"{h['name']} - Round {r.get('n')}",
                           f"New date: {time.strftime('%a %d %b %H:%M', time.gmtime(r['start']))} UTC, "
                           f"{self.track_name(r)}, {r['laps']} laps.", now)
        self.changed(by, "round_reschedule", now, c["id"], h["id"], r["id"], before=before, after={"start": r["start"]})
        return 200, {"ok": True}, "rescheduled"

    def a_round_drop(self, by, c, q, now, owner, staff):
        h, r = self._round(c, q)
        if r is None:
            return 404, {"error": "no such round"}, "no round"
        ph = self.phase(r, now)
        if ph not in ("scheduled", "listed", "not_held", "cancelled"):
            return 409, {"error": "only a round not raced yet, not held or cancelled can be dropped"}, "state"
        r["state"], r["done_at"] = "dropped", int(now)
        self.version += 1
        self.changed(by, "round_drop", now, c["id"], h["id"], r["id"])
        return 200, {"ok": True}, "dropped"

    # --- writes: penalties and results (point 6) -----------------------------------------------
    def _held(self, c, q, now, staff):
        h, r = self._round(c, q)
        if r is None or r["state"] != "held":
            return None, None, (404, {"error": "no such held round"}, "no held round")
        if self.locked(h, now) and not staff:
            return None, None, (409, {"error": "locked: 7 days after the last round, only staff can change it"},
                                "locked")
        return h, r, None

    def a_penalty_add(self, by, c, q, now, owner, staff):
        h, r, bad = self._held(c, q, now, staff)
        if bad:
            return bad
        m, kind = self._member_arg(c, q), q.get("type")
        if m not in [x["member"] for x in r["result"]["rows"]]:
            return 404, {"error": "that driver isn't in the round"}, "not in round"
        why, w = clean_text(q.get("why", ""), WHY_MAX, "reason", blank=True)
        if w:
            return 400, {"error": w}, w
        p = {"type": kind, "member": m, "why": why, "by": by, "at": int(now)}
        if kind == "time":
            if not is_int(q.get("ms")) or not 1000 <= q["ms"] <= 3600000:
                return 400, {"error": "time penalty: 1 s to 1 h (ms)"}, "ms"
            p["ms"] = q["ms"]
        elif kind != "dsq":
            return 400, {"error": "type: time or dsq"}, "type"
        r.setdefault("penalties", []).append(p)
        self.version += 1
        self.changed(by, "penalty_add", now, c["id"], h["id"], r["id"], after=p)
        return 200, {"ok": True}, f"{kind} for {m}"

    def a_result_set(self, by, c, q, now, owner, staff):
        h, r, bad = self._held(c, q, now, staff)
        if bad:
            return bad
        m = self._member_arg(c, q)
        if m not in self.entry_list(h, r) and m not in [x["member"] for x in r["result"]["rows"]]:
            return 404, {"error": "that driver wasn't on the entry list"}, "not entered"
        st = q.get("status")
        why, w = clean_text(q.get("why", ""), WHY_MAX, "reason", blank=True)
        if w:
            return 400, {"error": w}, w
        p = {"type": "result", "member": m, "status": st, "why": why, "by": by, "at": int(now)}
        if st == "finished":
            if not is_int(q.get("time_ms")) or not 1000 <= q["time_ms"] <= 24 * 3600000:
                return 400, {"error": "a finisher needs a time (ms)"}, "time"
            p["time_ms"], p["laps"] = q["time_ms"], r["laps"]
        elif st == "running":
            if not is_int(q.get("laps")) or not 0 <= q["laps"] < r["laps"]:
                return 400, {"error": f"laps completed: 0-{r['laps'] - 1}"}, "laps"
            p["laps"], p["at_ms"] = q["laps"], q.get("at_ms") if is_int(q.get("at_ms")) else None
        elif st not in ("dnf", "dns"):
            return 400, {"error": "status: finished, running, dnf or dns"}, "status"
        r.setdefault("penalties", []).append(p)
        self.version += 1
        self.changed(by, "result_set", now, c["id"], h["id"], r["id"], after=p)
        return 200, {"ok": True}, f"result for {m}"

    def a_penalty_remove(self, by, c, q, now, owner, staff):
        h, r, bad = self._held(c, q, now, staff)
        if bad:
            return bad
        i = q.get("index")
        ps = r.get("penalties", [])
        if not is_int(i) or not 0 <= i < len(ps):
            return 404, {"error": "no such penalty"}, "no penalty"
        p = ps.pop(i)
        self.version += 1
        self.changed(by, "penalty_remove", now, c["id"], h["id"], r["id"], before=p)
        return 200, {"ok": True}, "removed"

    # --- staff ---------------------------------------------------------------------------------
    def staff(self, member, action, q, now):
        """POST admin/hosts, admin/clubs/<freeze|restore|rename|delete> (v1.4: no admin/groups)."""
        if action == "hosts":
            m, grant = q.get("member"), q.get("grant")
            if not is_int(m) or m <= 0 or not isinstance(grant, bool):
                return 400, {"error": "member and grant (true or false)"}, "bad body"
            if grant:
                self.data["hosts"][str(m)] = {"by": member, "at": int(now)}
            elif self.data["hosts"].pop(str(m), None) is None:
                return 404, {"error": "not a host"}, "not a host"
            self.changed(member, "host_" + ("grant" if grant else "remove"), now, after={"member": m})
            return 200, {"ok": True}, f"host {m} {'granted' if grant else 'removed'}"
        c = self.club(q.get("club"), deleted=True)
        if c is None:
            return 404, {"error": "no such club"}, "no club"
        h = c["champs"].get(str(q["champ"])) if q.get("champ") is not None else None
        if q.get("champ") is not None and h is None:
            return 404, {"error": "no such championship"}, "no champ"
        if action == "freeze":
            if not isinstance(q.get("frozen"), bool):
                return 400, {"error": "frozen: true or false"}, "bad body"
            c["frozen"] = q["frozen"]
        elif action == "restore":
            x = h if h is not None else c
            if not x.get("deleted_at"):
                return 409, {"error": "not deleted"}, "not deleted"
            x["deleted_at"] = None
        elif action == "delete":
            if (h or c).get("deleted_at"):
                return 409, {"error": "already deleted"}, "deleted"
            self.soft_delete(c, h, now)
        elif action == "rename":
            name, why = clean_text(q.get("name"), CHAMP_NAME_MAX if h is not None else NAME_MAX)
            if why:
                return 400, {"error": why}, why
            (h or c)["name"] = name
        else:
            return 404, {"error": "unknown"}, "unknown"
        self.version += 1
        self.changed(member, "staff_" + action, now, c["id"], h["id"] if h else None,
                     after={k: q[k] for k in ("frozen", "name") if k in q})
        return 200, {"ok": True}, f"{action} {c['id']}" + (f"-{h['id']}" if h else "")

    def staff_view(self, now):
        cands = []
        for k, info, ok, why in self.listed_groups():   # v1.4: EA groups not listed; v1.6: balanced ones are
            cands.append({"key": k, "name": info["name"], "ea": info["ea"], "ready": ok, "why": why,
                          "shipped": self.ship_time(k) if is_prr(k) else None,
                          "spread": info["spread"], "pr_min": info["pr_min"], "pr_max": info["pr_max"],
                          "cars": len(info["cars"])})
        clubs = []
        for c in sorted(self.data["clubs"].values(), key=lambda c: c["id"]):
            clubs.append(dict(self.club_summary(c, now), owner=self.ctx.name(c["owner"]), owner_member=c["owner"],
                              deleted_at=c.get("deleted_at"),
                              all_champs=[{"id": h["id"], "name": h["name"], "deleted_at": h.get("deleted_at")}
                                          for h in c["champs"].values()]))
        return {"hosts": [{"member": int(m), "name": self.ctx.name(int(m)), "at": x["at"],
                           "by": self.ctx.name(x["by"]), "clubs": len(self.owned(int(m)))}
                          for m, x in sorted(self.data["hosts"].items(), key=lambda kv: int(kv[0]))],
                "groups": cands, "clubs": clubs, "assets_ready": self.ctx.assets_ready()}

    # --- the API -------------------------------------------------------------------------------
    def public(self, what, now):
        """GET under /prr/api/ with no login. (status, answer, note); bytes
        for the .ics feed."""
        if what == "clubs":
            out = [self.club_summary(c, now) for c in self.data["clubs"].values()
                   if c["listed"] and not c.get("deleted_at")]
            out.sort(key=lambda x: (x["next"][0]["start"] if x["next"] else 1 << 40, x["name"].casefold()))
            return 200, {"clubs": out, "now": int(now)}, f"{len(out)} club(s)"
        if what == "clubs/options":
            gl = self.group_list()
            return 200, {"groups": [g for g in gl if g["ready"]],
                         "waiting": [g for g in gl if not g["ready"]],         # v1.1: greyed out on the site
                         "tracks": sorted((dict(x, track=t) for t, x in self.ctx.tracks.items()), key=track_sort),
                         "tracks_out": [{"track": t, "name": x["name"], "why": x["why"]}
                                        for t, x in sorted(getattr(self.ctx, "tracks_out", {}).items())],
                         "points": {"full_grid": "Full grid: P1 = starters, -1 per place",
                                    "f1": "F1: " + "-".join(map(str, F1_POINTS)), "custom": "Custom"},
                         "leads": list(LEADS), "laps": list(LAPS), "cap": list(SIZE),
                         "limits": {"host_clubs": HOST_CLUBS_MAX, "members": CLUB_MEMBERS_MAX,
                                    "champs": CLUB_CHAMPS_MAX, "week_rounds": CLUB_WEEK_ROUNDS_MAX,
                                    "server_rounds": SERVER_ROUNDS_MAX, "ahead_s": list(AHEAD),
                                    "name": NAME_MAX, "desc": DESC_MAX, "champ_name": CHAMP_NAME_MAX}}, "options"
        m = re.fullmatch(r"clubs/(\d{1,9})", what)
        if m:
            c = self.club(m.group(1))
            if c is None:
                return 404, {"error": "no such club"}, "no club"
            v = self.club_summary(c, now)
            v["owner"] = self.ctx.name(c["owner"])
            v["admins"] = [self.ctx.name(a) for a in c["admins"]]
            v["member_list"] = sorted(({"name": self.ctx.name(int(x)),
                                        "role": self.role(c, int(x))} for x in c["members"]),
                                      key=lambda x: ({"owner": 0, "admin": 1}.get(x["role"], 2), x["name"].casefold()))
            v["champs"] = [dict(x, rounds=len(c["champs"][str(x["id"])]["rounds"]),
                                cars=c["champs"][str(x["id"])]["cars"],
                                entrants=len(c["champs"][str(x["id"])]["entrants"])) for x in v["champs"]]
            return 200, v, f"club {c['id']}"
        m = re.fullmatch(r"championships/(\d{1,9})-(\d{1,9})(\.ics)?", what)
        if m:
            c, h = self.club(m.group(1)), self.champ(m.group(1), m.group(2))
            if h is None:
                return 404, {"error": "no such championship"}, "no champ"
            if m.group(3):
                rs = [dict(r, key=round_key(c["id"], h["id"], r["id"])) for r in self.rounds_of(h)]
                return 200, ics(h, c["name"], rs, self.track_name, self.est, self.ctx.site_host), f"ics {c['id']}-{h['id']}"
            return 200, self.champ_view(c, h, now), f"champ {c['id']}-{h['id']}"
        m = re.fullmatch(r"rounds/(\d{1,9})-(\d{1,9})-(\d{1,9})", what)
        if m:
            h = self.champ(m.group(1), m.group(2))
            r = h["rounds"].get(m.group(3)) if h else None
            if r is None:
                return 404, {"error": "no such round"}, "no round"
            return 200, self.round_page(self.club(m.group(1)), h, r, now), f"round {what[7:]}"
        return 404, {"error": "unknown"}, "unknown"

    def me(self, member, now):
        """GET me/clubs: the logged-in member's clubs, invites, requests,
        entries and next rounds."""
        mine, invites, requests, nxt = [], [], [], []
        for c in self.data["clubs"].values():
            if c.get("deleted_at"):
                continue
            role = self.role(c, member)
            sm = str(member)
            if role:
                mine.append({"id": c["id"], "name": c["name"], "role": role, "frozen": c.get("frozen", False)})
            if sm in c["invites"]:
                invites.append({"id": c["id"], "name": c["name"]})
            if sm in c["requests"]:
                requests.append({"id": c["id"], "name": c["name"]})
            for h in c["champs"].values():
                if h.get("deleted_at") or sm not in h["entrants"]:
                    continue
                for r in self.rounds_of(h):
                    if self.phase(r, now) in ("scheduled", "listed", "open", "racing") and \
                            member in self.entry_list(h, r):
                        nxt.append(dict(self.round_view(c, h, r, now), champ=h["id"], champ_name=h["name"],
                                        club=c["id"], club_name=c["name"]))
                        break
        nxt.sort(key=lambda x: x["start"])
        ok, why = self.ctx.build_ok(member)
        return {"member": member, "host": self.is_host(member), "staff": bool(self.ctx.is_staff(member)),
                "owned": len(self.owned(member)), "can_race": ok and not self.ctx.blocked(member),
                "why": why if not ok else ("blocked" if self.ctx.blocked(member) else ""),
                "clubs": sorted(mine, key=lambda x: x["name"].casefold()), "invites": invites, "requests": requests,
                "entered": [f"{c['id']}-{h['id']}" for c in self.data["clubs"].values() if not c.get("deleted_at")
                            for h in c["champs"].values() if str(member) in h["entrants"]
                            and not h.get("deleted_at")],
                "next": nxt, "now": int(now)}

    def dashboard(self, member, cid, now):
        """GET clubs/<id>/admin: the club admin dashboard (member ids for
        the actions; club admins and staff only)."""
        c = self.club(cid, deleted=self.ctx.is_staff(member))
        if c is None:
            return 404, {"error": "no such club"}, "no club"
        if not self.can_admin(c, member):
            return 403, {"error": "club admins only"}, "not an admin"

        def who(m, at=None):
            return {"member": int(m), "name": self.ctx.name(int(m)), "at": at}
        champs = []
        for h in sorted(c["champs"].values(), key=lambda h: h["id"]):
            if h.get("deleted_at") and not self.ctx.is_staff(member):
                continue
            v = self.champ_view(c, h, now)
            v["entrant_ids"] = [who(m, t) for m, t in sorted(h["entrants"].items(), key=lambda kv: kv[1])]
            v["rounds"] = []
            for r in self.rounds_of(h):
                rv = self.round_page(c, h, r, now, admin=True)
                rv["grid"] = [who(m) for m in (r.get("grid") or [])]
                rv["left_out"] = r.get("left_out") or {}
                rv.update(grid_own={k: r.get(k) for k in ("grid_mode", "grid_n")},         # v1.11
                          grid_manual=[who(m) for m in (r.get("grid_manual") or [])])
                v["rounds"].append(rv)
            champs.append(v)
        return 200, {"id": c["id"], "name": c["name"], "desc": c["desc"], "listed": c["listed"],
                     "joining": c["joining"], "frozen": c.get("frozen", False), "role": self.role(c, member),
                     "staff": bool(self.ctx.is_staff(member)), "owner": who(c["owner"]),
                     "admins": [who(a) for a in c["admins"]],
                     "members": [dict(who(m, t), role=self.role(c, int(m)))
                                 for m, t in sorted(c["members"].items(), key=lambda kv: kv[1])],
                     "requests": [who(m, t) for m, t in c["requests"].items()],
                     "invites": [who(m, t) for m, t in c["invites"].items()],
                     "champs": champs, "running": len(self.running(c)), "changes": self.change_rows(str(c["id"])),
                     "now": int(now)}, f"dashboard {c['id']}"
