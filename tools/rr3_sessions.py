#!/usr/bin/env python3
"""Race sessions on the PRR site: Practice -> Qualy -> Race (issue #1524).
Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

A session is an optional Practice, an optional Qualy and a Race, run by
one clock (#1524 S1). Practice and Qualy are runs: short OMP races a
registered driver joins any time in the phase, even alone (the lib patch
omp-session@v1, tools/rr3_omp_session.py). The best lap of Qualy sets the
grid. Sessions come two ways:
- one-off sessions, made by the server admin on the site (decision 22),
  kept here (data/rr3-sessions.json) and written for MP as room entries
  (data/rr3-custom-rooms-sessions.json, rr3_custom_rooms.py v1.7);
- championship rounds with a Practice or Qualy length (rr3_clubs.py
  v1.7): the round is the race; rr3_clubs.py keeps them, this module only
  times their runs (the "timing" part works for any entry id).

rr3_cc_server.py (v7.29) owns one Sessions object and calls it under its
server lock; nothing here opens a socket. Docs: docs/sessions.md and
docs/details/sessions-details.md.

Files (CC only):
- data/rr3-sessions.json (--sessions): {"v", "next_id", "sessions":
  {id: session}, "timing": {entry id: {"laps": [...], "cars": {...},
  "removed": [...]}}}, written by CC's data writer (DirtyFile).
- data/rr3-custom-rooms-sessions.json (--custom-rooms-sessions): one room
  entry per one-off session, from 24 h before its first phase until an
  hour after it ended (room_entries()).

Times (S7): MP v0.62 writes a lap row for every 54 of a run ("session",
"phase") and a row for every 57 (penalty). A 54 carries the driver's best
lap so far in that run; a 54 with a new best is a candidate lap (its time
is exact). A candidate lap counts when its row's time is inside the
phase, it isn't under the track's floor and the run's car was in the
session's group. A candidate lap with a 57 "on" from the same member since
the lap line before the previous one is flagged ("penalty in this lap"),
never dropped (decision 18). Staff can remove a lap (and put it back).
The best per member and phase is the fastest counted lap (ties: the
earlier one); linked phones count as one member (Ctx.primary).

The grid (decision 2): members with a qualy time, fastest first; then the
others by the server-wide rating (1000 with none), best first; ties by
registration time.

v1.0 (#1524 S10 step 2, 2026-12-09): first version. Untested in game.
v1.1 (#1524 decision 17, 2026-12-10): no session-patch check at Register:
any allowed build registers, iPhones included. Ctx.build_ok is now
Ctx.runs_ok, only told to the member (me(): "runs_ok", "runs_why"): with
no patched phone they race the Race but MP refuses them in Practice and
Qualy runs, and with no qualy time they start at the back by rating.
Untested in game.
v1.2 (#1524 decision 24, 2026-12-10): one car per driver. A one-off
session's Register takes the car ("car": a car id of the session's
group) and refuses builds that can't pick a group car (Ctx.build_ok: CC's
club_build_ok, Android b62+ or an iPhone with our groups and contact).
A championship round's entrant picks their car per round on the round's
session page (action "car"). The car can be changed (action "car") until
the session's first phase opens (t0; the Race alone: its race room),
locked after; a first pick (a late registration, or an entrant who had
not picked) is taken until the race start. Kept in data["picks"] {entry id: {member: car}}, written
into the room entries as "member_cars" (rr3_custom_rooms.py v1.8), where
MP (v0.65) refuses any other car in every run and the race. A round
entrant with no pick races any car of the group. me() gives "car",
"car_name", "car_lock_at", "car_locked"; page() gives "car_choices".
Untested in game.
v1.3 (#1269 decision 20, clubs v1.11): grid() takes cfg "rest_order":
drivers with no qualy time keep that order (a club round's grid by its
grid mode) instead of rating. One-off sessions don't pass it (rating, as
before). Untested in game.
"""
import json
import re
import time

import rr3_clubs
from rr3_custom_rooms import SESSION_ENTRIES_MAX, TRACK_IDS, ONLINE_OFF, check_rooms, size_max

VERSION = "1.3"

PRACTICE_MIN = (10, 120)            # S1: 0 = no Practice
QUALY_MIN = (5, 60)                 # S1: 0 = no Qualy
GRID_MIN = (3, 15)                  # S1: last phase end -> race start
GRID_MIN_DEFAULT = 5
RUN_LAPS = (1, 20)                  # S1: laps per run (the game's lap clamp, #116)
PRACTICE_LAPS_DEFAULT, QUALY_LAPS_DEFAULT = 5, 3
RACE_LAPS = (1, 20)                 # S1
AHEAD = (600, 90 * 86400)           # a one-off session's first phase: 10 min to 90 days ahead
LIST_S = 86400                      # S2: the room entry is written 24 h before the first phase
KEEP_ENTRY_S = 3600                 # S2: and kept an hour after the session ended
NOT_HELD_AFTER_S = 600              # no race room started this long after the start: not held
NEWS_EARLY_S = 3600                 # S8: the popup from T0 - 1 h until the race start
FILL_S = 30                         # the entry's "fill" (rr3_custom_rooms.py default)
NAME_MAX = 60
LAPS_KEPT = 5000                    # candidate laps kept per session
CARS_KEPT = 200                     # car checks kept per member and session
NO_TIME = 0xFFFFFFFF
DEFAULT_RATING = 1000
RUNS = ("practice", "qualy")
FINAL = ("held", "not_held", "cancelled")
ID_RE = re.compile(r"s-\d{1,9}")
NEWS_BASE = 0x20000000              # popup ids 0x20000000-0x2fffffff (clubs use 0x1...)


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def plan(t0, practice_min, qualy_min, grid_min, practice_laps, qualy_laps):
    """The clock (S1): {"t0", "phases": [{"kind", "from", "to", "laps"}],
    "race_open", "start"}, chained with no gaps."""
    t, phases = t0, []
    for kind, mins, laps in (("practice", practice_min, practice_laps), ("qualy", qualy_min, qualy_laps)):
        if mins:
            phases.append({"kind": kind, "from": t, "to": t + mins * 60, "laps": laps})
            t += mins * 60
    return {"t0": t0, "phases": phases, "race_open": t, "start": t + grid_min * 60}


def plan_back(start, practice_min, qualy_min, grid_min, practice_laps, qualy_laps):
    """plan() from the race start (a championship round's start)."""
    return plan(start - (practice_min + qualy_min + grid_min) * 60, practice_min, qualy_min, grid_min,
                practice_laps, qualy_laps)


def check_lengths(q, base=None):
    """(fields, None) or (None, (field, why)) for the phase lengths of a
    session or a round (S1): practice_min, qualy_min, grid_min,
    practice_laps, qualy_laps. base: the stored values (an edit)."""
    out = dict(base or {"practice_min": 0, "qualy_min": 0, "grid_min": GRID_MIN_DEFAULT,
                        "practice_laps": PRACTICE_LAPS_DEFAULT, "qualy_laps": QUALY_LAPS_DEFAULT})
    for k in ("practice_min", "qualy_min", "grid_min", "practice_laps", "qualy_laps"):
        if k in q and q[k] is not None:
            out[k] = q[k]
        if not is_int(out.get(k)):
            return None, (k, f"{k}: a whole number")
    if out["practice_min"] and not PRACTICE_MIN[0] <= out["practice_min"] <= PRACTICE_MIN[1]:
        return None, ("practice_min", f"Practice: 0 (none) or {PRACTICE_MIN[0]}-{PRACTICE_MIN[1]} minutes")
    if out["qualy_min"] and not QUALY_MIN[0] <= out["qualy_min"] <= QUALY_MIN[1]:
        return None, ("qualy_min", f"Qualy: 0 (none) or {QUALY_MIN[0]}-{QUALY_MIN[1]} minutes")
    if not GRID_MIN[0] <= out["grid_min"] <= GRID_MIN[1]:
        return None, ("grid_min", f"gap before the race: {GRID_MIN[0]}-{GRID_MIN[1]} minutes")
    for k in ("practice_laps", "qualy_laps"):
        if not RUN_LAPS[0] <= out[k] <= RUN_LAPS[1]:
            return None, (k, f"laps per run: {RUN_LAPS[0]}-{RUN_LAPS[1]}")
    return out, None


def fit_warning(lengths, lap_ms):
    """Decision 23: a warning for the admin when a qualy run of qualy_laps
    may not fit in grid_min (lap_ms: the track's usual lap), else ""."""
    if not lengths.get("qualy_min") or not lap_ms:
        return ""
    run_s = lengths["qualy_laps"] * lap_ms / 1000 + 60
    if run_s > lengths["grid_min"] * 60:
        return (f"a Qualy run of {lengths['qualy_laps']} laps takes about {round(run_s / 60)} min: a driver "
                f"who starts one at the end of Qualy may miss the race ({lengths['grid_min']} min gap)")
    return ""


def state_of(cfg, now):
    """S1's states: the stored final state, else by the clock: scheduled,
    practice, qualy, gridding (race room open), racing."""
    if cfg.get("state") in FINAL:
        return cfg["state"]
    for x in cfg["phases"]:
        if x["from"] <= now < x["to"]:
            return x["kind"]
    if now < cfg["t0"]:
        return "scheduled"
    if now < cfg["start"]:
        return "gridding"
    return "racing"


def grid_order(members, best, rating, registered, rest_order=None):
    """Decision 2 / S7: members with a qualy time (best: {member: (ms, t)})
    fastest first, ties by the earlier lap; then the rest by rating (best
    first; rating(m) None = 1000), ties by registration time (registered:
    {member: time}). v1.3 (#1269 decision 20): rest_order given (a club
    round's grid by its mode), the rest keep that order instead."""
    timed = sorted((m for m in members if m in best), key=lambda m: (best[m][0], best[m][1], m))
    if rest_order is not None:
        place = {m: i for i, m in enumerate(rest_order)}
        return timed + sorted((m for m in members if m not in best), key=lambda m: (place.get(m, len(place)), m))
    rest = sorted((m for m in members if m not in best),
                  key=lambda m: (-(rating(m) if rating(m) is not None else DEFAULT_RATING),
                                 registered.get(m, 1 << 62), m))
    return timed + rest


class Ctx:
    """What Sessions needs from CC (tests give their own); called under
    CC's server lock."""

    def __init__(self, **kw):
        self.name = lambda m: f"Player {m}"
        self.is_staff = lambda m: False
        self.blocked = lambda m: False
        self.runs_ok = lambda m: (True, "")         # (may run Practice and Qualy: omp-session, why not); v1.1
        self.build_ok = lambda m: (True, "")        # v1.2: (may pick a group car: CC's club_build_ok, why not)
        self.car_name = lambda car: f"Car {car}"    # v1.2: a car's name (clubs' car-pr.csv)
        self.primary = lambda m: m
        self.rating = lambda m: None                # the server-wide rating, None = none
        self.floor = lambda track: None             # --lb-floors minimum lap (ms)
        self.usual_lap = lambda track: None         # a track's usual lap (ms), for fit_warning
        self.tracks = {}                            # {id: {"name", "seats"}} (rr3_clubs.load_tracks)
        self.group_ok = lambda key: (True, "")      # a usable car group (rr3_clubs group_ready)
        self.group_cars = lambda key: None          # the group's car ids, None = unknown
        self.pay = lambda key: 1                    # the group's payout league (rr3_clubs pay)
        self.live_rooms = lambda eid: []            # MP's live rooms of an entry
        self.link = lambda eid, now: None           # the entry's rr3:// link while MP holds a room open
        self.club_sessions = lambda now: []         # championship rounds with phases, as cfgs
        self.log = print
        for k, v in kw.items():
            setattr(self, k, v)


class Sessions:
    """One-off sessions and the timing of every session's runs. data is
    the whole --sessions file; mark() (CC: DirtyFile.mark) says it
    changed. The caller holds the server lock."""

    def __init__(self, path=None, ctx=None):
        self.path, self.ctx = path, ctx or Ctx()
        self.on_mark = lambda: None
        self.stamp = 0
        self.data = {"v": 1, "next_id": 1, "sessions": {}, "timing": {}, "picks": {}}
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    d = json.load(f)
                if isinstance(d, dict) and isinstance(d.get("sessions"), dict):
                    self.data.update(d)
                    self.data.setdefault("timing", {})
                    self.data.setdefault("picks", {})          # v1.2
            except FileNotFoundError:
                pass
            except (OSError, ValueError) as e:
                raise ValueError(f"{path}: not read ({e})") from None
        self.runs = {}                  # (entry, run, member) -> {"best", "lines", "pens"} (memory only)
        self.entries_written = None

    def mark(self):
        self.stamp += 1
        self.on_mark()

    def encode(self):
        """DirtyFile's encode: (JSON text, (sessions, timed entries))."""
        return json.dumps(self.data, separators=(",", ":")), (len(self.data["sessions"]), len(self.data["timing"]))

    # --- one-off sessions ----------------------------------------------------------------------
    def session(self, sid):
        return self.data["sessions"].get(str(sid)[2:] if str(sid).startswith("s-") else str(sid))

    def cfg(self, s):
        """A one-off session as a cfg (the shape every view and check uses)."""
        p = plan(s["t0"], s["practice_min"], s["qualy_min"], s["grid_min"], s["practice_laps"], s["qualy_laps"])
        return dict(p, id=f"s-{s['id']}", kind="session", name=s["name"], track=s["track"], cars=s["cars"],
                    laps=s["laps"], contact=s["contact"], size=s["size"], rated=s["rated"],
                    registered={int(m): t for m, t in s["registered"].items()}, out=s.get("out", {}),
                    state=s.get("state"), grid=s.get("grid"), result=s.get("result"),
                    lengths={k: s[k] for k in ("practice_min", "qualy_min", "grid_min", "practice_laps",
                                               "qualy_laps")})

    def cfgs(self, now):
        out = [self.cfg(s) for s in self.data["sessions"].values()]
        try:
            out += list(self.ctx.club_sessions(now))
        except (KeyError, TypeError, ValueError) as e:
            self.ctx.log(f"sessions: club rounds not read ({e})")
        return out

    def get(self, eid, now):
        if ID_RE.fullmatch(str(eid)):
            s = self.session(eid)
            return self.cfg(s) if s else None
        return next((c for c in self.ctx.club_sessions(now) if c["id"] == eid), None)

    def fields(self, q, base=None):
        """(fields, None) or (None, (field, why)) from the admin form."""
        r = dict(base or {"contact": False, "rated": False, "size": 8, "laps": 5})
        for k in ("name", "track", "cars", "laps", "contact", "size", "rated"):
            if k in q:
                r[k] = q[k]
        if "t0" in q:
            r["t0"] = rr3_clubs.parse_start(q["t0"])
        name, why = rr3_clubs.clean_text(r.get("name"), NAME_MAX)
        if why:
            return None, ("name", why)
        r["name"] = name
        if not is_int(r.get("t0")):
            return None, ("t0", "start: UTC, like 2026-12-20T20:00Z")
        if not is_int(r.get("track")) or r["track"] not in TRACK_IDS or r["track"] in ONLINE_OFF \
                or (self.ctx.tracks and r["track"] not in self.ctx.tracks):
            return None, ("track", "pick an online track from the list")
        if not is_int(r.get("laps")) or not RACE_LAPS[0] <= r["laps"] <= RACE_LAPS[1]:
            return None, ("laps", f"race laps: {RACE_LAPS[0]}-{RACE_LAPS[1]}")
        for k in ("contact", "rated"):
            if not isinstance(r.get(k), bool):
                return None, (k, f"{k}: on or off")
        top = size_max([r["track"]])
        if not is_int(r.get("size")) or not 2 <= r["size"] <= top:
            return None, ("size", f"size: 2-{top} on this track")
        if not isinstance(r.get("cars"), str) or not r["cars"]:
            return None, ("cars", "pick a car group")
        ok, why = self.ctx.group_ok(r["cars"])
        if not ok:
            return None, ("cars", f"car group: {why}")
        lengths, bad = check_lengths(q, {k: r[k] for k in ("practice_min", "qualy_min", "grid_min", "practice_laps",
                                                           "qualy_laps") if k in r} or None)
        if bad:
            return None, bad
        r.update(lengths)
        return r, None

    def admin(self, member, action, sid, q, now):
        """POST admin/sessions/create, admin/sessions/<id>/<edit|cancel|
        remove_lap|restore_lap>: the server admin only (decision 22).
        Returns (HTTP status, answer, log note)."""
        if not self.ctx.is_staff(member):
            return 403, {"error": "only the server admin makes sessions"}, "not an admin"
        if action == "create":
            r, bad = self.fields(q)
            if bad:
                return 400, {"error": bad[1], "field": bad[0]}, bad[1]
            if not now + AHEAD[0] <= r["t0"] <= now + AHEAD[1]:
                return 400, {"error": "the start must be 10 minutes to 90 days from now", "field": "t0"}, "t0"
            n = self.data["next_id"]
            self.data["next_id"] = n + 1
            r.update(id=n, registered={}, out={}, state=None, grid=None, result=None, created=int(now),
                     by=member, told=[])
            self.data["sessions"][str(n)] = r
            self.mark()
            warn = fit_warning(r, self.ctx.usual_lap(r["track"]))
            return 200, {"ok": True, "id": f"s-{n}", "warning": warn}, f"session s-{n} created"
        if action in ("remove_lap", "restore_lap"):
            return self.lap_admin(member, action, sid, q, now)
        s = self.session(sid)
        if s is None:
            return 404, {"error": "no such session"}, "no session"
        st = state_of(self.cfg(s), now)
        if action == "cancel":
            if st in FINAL or st == "racing":
                return 409, {"error": f"the session is {st}"}, st
            s["state"], s["done_at"] = "cancelled", int(now)
            self.mark()
            return 200, {"ok": True}, f"session s-{s['id']} cancelled"
        if action == "edit":
            if st != "scheduled":
                return 409, {"error": "a session can be edited only before its first phase"}, st
            r, bad = self.fields(q, s)
            if bad:
                return 400, {"error": bad[1], "field": bad[0]}, bad[1]
            if r["t0"] != s["t0"] and not now + AHEAD[0] <= r["t0"] <= now + AHEAD[1]:
                return 400, {"error": "the start must be 10 minutes to 90 days from now", "field": "t0"}, "t0"
            if len(r["registered"]) > r["size"]:
                return 409, {"error": f"{len(r['registered'])} drivers are registered: size at least that"}, "size"
            s.update(r)
            self.mark()
            return 200, {"ok": True, "warning": fit_warning(s, self.ctx.usual_lap(s["track"]))}, \
                f"session s-{s['id']} edited"
        return 404, {"error": "unknown action"}, action

    # --- registration (S3) ---------------------------------------------------------------------
    def register(self, member, sid, action, now, q=None):
        """me/sessions/<id>/register|withdraw for a one-off session.
        Championship rounds: the championship's entrants (decision 19).
        v1.2: register takes q["car"]; me/sessions/<id>/car (q["car"])
        changes the car until the lock, for one-off sessions and rounds."""
        q = q if isinstance(q, dict) else {}
        if action == "car":
            return self.pick(member, sid, q.get("car"), now)
        if not ID_RE.fullmatch(str(sid)):
            return 409, {"error": "a championship round's drivers are its entrants: register on the "
                                  "championship page"}, "a round"
        s = self.session(sid)
        if s is None:
            return 404, {"error": "no such session"}, "no session"
        cfg = self.cfg(s)
        st = state_of(cfg, now)
        sm = str(member)
        if action == "withdraw":
            if sm not in s["registered"]:
                return 404, {"error": "you are not registered"}, "not registered"
            if st in FINAL or st == "racing":
                return 409, {"error": f"the session is {st}"}, st
            if now >= cfg["race_open"]:
                s.setdefault("out", {})[sm] = "withdrew"        # S3: "out", as a club round's
            else:
                del s["registered"][sm]
                self.data["picks"].get(cfg["id"], {}).pop(sm, None)     # v1.2
            self.mark()
            return 200, {"ok": True, "state": "withdrawn"}, "withdrew"
        if action != "register":
            return 404, {"error": "unknown action"}, action
        if st in FINAL or now >= cfg["start"]:
            return 409, {"error": "registration has closed" if st not in FINAL else f"the session is {st}"}, "closed"
        if sm in s["registered"] and sm not in s.get("out", {}):
            return 200, {"ok": True, "state": "registered"}, "already"
        if self.ctx.blocked(member):
            return 403, {"error": "blocked members can't register"}, "blocked"
        # v1.1 (decision 17): no session-patch check; any allowed build races the Race
        ok, why = self.ctx.build_ok(member)             # v1.2 (decision 24): a build that can pick a group car
        if not ok:
            return 409, {"error": why}, why
        if sm not in s["registered"] and len(s["registered"]) >= s["size"]:
            return 409, {"error": f"the session is full ({s['size']})"}, "full"
        car = q.get("car", self.picked(cfg["id"], member))
        why = self.car_why(cfg, car, now, member)       # v1.2: the car, picked now
        if why:
            return 400, {"error": why, "field": "car"}, why
        s.get("out", {}).pop(sm, None)
        s["registered"].setdefault(sm, int(now))
        self.data["picks"].setdefault(cfg["id"], {})[sm] = car
        self.mark()
        return 200, {"ok": True, "state": "registered", "car": car}, f"registered, car {car}"

    # --- the car (decision 24, v1.2) -----------------------------------------------------------
    @staticmethod
    def car_lock_at(cfg):
        """When a session's car locks: its first phase (t0); the Race
        alone: t0 is its race room's open."""
        return cfg["t0"]

    def picked(self, eid, member):
        """The member's car in a session, or None."""
        return self.data["picks"].get(eid, {}).get(str(member))

    def picks(self, eid):
        """{member id: car} of a session (for its room entry)."""
        return {int(m): c for m, c in self.data["picks"].get(eid, {}).items()}

    def car_why(self, cfg, car, now, member=None):
        """Why car can't be picked for cfg now, or "". The lock stops a
        change only: a driver's first pick (a late registration, decision
        10, or a round entrant who hadn't picked) is taken until the race
        start."""
        had = self.picked(cfg["id"], member) if member is not None else None
        if had is not None and car != had and now >= self.car_lock_at(cfg):
            return "the car is locked: the session's first phase has opened"
        if now >= cfg["start"]:
            return "the race has started"
        if not is_int(car):
            return "pick a car of the session's group"
        cars = self.ctx.group_cars(cfg["cars"])
        if not cars:
            return "the session's car group isn't known yet: try again later"
        if car not in cars:
            return f"car {car} is not in the session's group"
        return ""

    def pick(self, member, eid, car, now):
        """me/sessions/<id>/car: a driver's car, until the lock (one-off
        sessions: registered drivers; rounds: the championship's
        entrants)."""
        cfg = self.get(eid, now)
        if cfg is None:
            return 404, {"error": "no such session"}, "no session"
        if state_of(cfg, now) in FINAL:
            return 409, {"error": f"the session is {state_of(cfg, now)}"}, "final"
        if member not in self.members(cfg):
            return 403, {"error": "only the session's drivers pick a car"}, "not a driver"
        why = self.car_why(cfg, car, now, member)
        if why:
            return (409 if "locked" in why or "started" in why else 400), {"error": why, "field": "car"}, why
        self.data["picks"].setdefault(cfg["id"], {})[str(member)] = car
        self.mark()
        return 200, {"ok": True, "car": car}, f"car {car}"

    def members(self, cfg):
        """The drivers of a session: registered and not out."""
        return sorted(m for m in cfg["registered"] if str(m) not in cfg.get("out", {}))

    # --- the room entries for MP (S2) ----------------------------------------------------------
    def room_entries(self, now):
        out = []
        for s in self.data["sessions"].values():
            cfg = self.cfg(s)
            st = state_of(cfg, now)
            if st == "cancelled" or now < cfg["t0"] - LIST_S:
                continue
            if st in ("held", "not_held") and now >= (s.get("done_at") or cfg["start"]) + KEEP_ENTRY_S:
                continue
            members = self.members(cfg)
            if not members:
                continue
            out.append({"id": cfg["id"], "name": cfg["name"][:60], "open": iso(cfg["t0"]), "start": iso(cfg["start"]),
                        "track": cfg["track"], "laps": cfg["laps"], "league": self.ctx.pay(cfg["cars"]),
                        "cars": cfg["cars"], "size": cfg["size"], "min_players": 2, "private": True,
                        "members": members, "rated": cfg["rated"], "contact": cfg["contact"], "overflow": False,
                        "phases": [{"kind": x["kind"], "from": iso(x["from"]), "to": iso(x["to"]), "laps": x["laps"]}
                                   for x in cfg["phases"]],
                        "grid": s.get("grid"), "fill": FILL_S,
                        "member_cars": {str(m): c for m, c in self.picks(cfg["id"]).items()
                                        if m in members}})         # v1.2 (decision 24)
        return out

    def source(self, now_fn=time.time):
        """An object with base() for rr3_custom_rooms.CustomRoomsSet."""
        me = self

        class Source:
            cache = (None, None, None)

            def base(self, force=False):
                now = now_fn()
                at, stamp, out = self.cache
                if force or out is None or stamp != me.stamp or now - at >= 2:
                    out = check_rooms({"rooms": me.room_entries(now)}, limit=SESSION_ENTRIES_MAX)[0]
                    self.cache = (now, me.stamp, out)
                return out
        return Source()

    def write_rooms(self, path, now):
        """Write --custom-rooms-sessions when its entries changed."""
        data = self.room_entries(now)
        if data == self.entries_written or not path:
            return ""
        import os
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"rooms": data}, f, indent=1)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
        self.entries_written = data
        return f"sessions: {len(data)} room entr{'y' if len(data) == 1 else 'ies'} written to {path}"

    # --- the clock -----------------------------------------------------------------------------
    def tick(self, now):
        """CC's 15 s timer: the grid at the end of the last phase, not held
        when no race room started. Returns log notes."""
        notes = []
        for s in self.data["sessions"].values():
            if s.get("state") in FINAL:
                continue
            cfg = self.cfg(s)
            if now >= cfg["race_open"] and s.get("grid") is None:
                s["grid"] = self.grid(cfg)
                self.mark()
                notes.append(f"session {cfg['id']}: grid {', '.join(map(str, s['grid'])) or '(nobody)'}")
            if now >= cfg["start"]:
                rooms = [r for r in self.ctx.live_rooms(cfg["id"]) if r.get("phase") == "race"]
                started = any(r.get("state") == "started" for r in rooms)
                closed = rooms and all(r.get("state") == "closed" for r in rooms)
                if not started and (closed or now >= cfg["start"] + NOT_HELD_AFTER_S or not self.members(cfg)):
                    s["state"], s["done_at"] = "not_held", int(now)
                    s["note"] = "below the minimum at the start" if closed else "no race room started"
                    self.mark()
                    notes.append(f"session {cfg['id']}: not held ({s['note']})")
        return notes

    def grid(self, cfg):
        """The grid of a session (or a round's frozen drivers, cfg
        "drivers"), from its qualy table now."""
        members = cfg.get("drivers") or self.members(cfg)
        has_q = any(x["kind"] == "qualy" for x in cfg["phases"])
        best = {m: (x["best_ms"], x["t"]) for m, x in self.best(cfg, "qualy").items()} if has_q else {}
        return grid_order(members, best, self.ctx.rating, cfg.get("registered") or {}, cfg.get("rest_order"))

    def on_record(self, rec, now):
        """CC settled the race of a one-off session (its match is tagged
        "room" = the session id): its result. Returns a log note."""
        s = self.session(rec.get("room")) if ID_RE.fullmatch(str(rec.get("room"))) else None
        if s is None:
            return ""
        if s.get("state") in FINAL:
            return f"session s-{s['id']}: result of match {rec.get('id')} not taken ({s['state']})"
        cfg = self.cfg(s)
        rows = rr3_clubs.result_rows(rec, s.get("grid") or self.members(cfg), s.get("out", {}), {}, self.ctx.primary)
        s["result"] = {"rows": rows, "match": rec.get("id"), "settled": int(now)}
        s["state"], s["done_at"] = "held", int(now)
        self.mark()
        return f"session s-{s['id']}: held, result of match {rec.get('id')} copied"

    # --- timing (S7) ---------------------------------------------------------------------------
    def timing(self, eid):
        return self.data["timing"].setdefault(str(eid), {"laps": [], "cars": {}, "removed": []})

    def car_seen(self, eid, phase, rows, now, group_cars):
        """A run's StartMatch (S7 safeguard 3): rows [(member, car)];
        group_cars: the session group's car ids (None = unknown, not
        checked). Each member gets [time, ok, why]; a car outside the
        group makes that run's laps not count. The 4 car figures are not
        checked yet (#1498 D1)."""
        tm = self.timing(eid)
        notes = []
        for member, car in rows:
            m = self.ctx.primary(member)
            ok, why = True, ""
            if group_cars is not None and car not in group_cars:
                ok, why = False, f"car {car} is not in the session's group"
                notes.append(f"member {m}: {why}")
            lst = tm["cars"].setdefault(str(m), [])
            lst.append([int(now), ok, why, phase])
            del lst[:-CARS_KEPT]
        self.mark()
        return notes

    def car_at(self, eid, member, t_ms):
        lst = self.timing(eid)["cars"].get(str(member), [])
        hit = [x for x in lst if x[0] * 1000 <= t_ms + 1000]
        return hit[-1] if hit else None

    def on_row(self, x, cfg=None):
        """One --laps-file row of a session run (MP v0.62: "session",
        "phase" practice | qualy). Returns a log note or ""."""
        eid, phase = x.get("session"), x.get("phase")
        if phase not in RUNS or not eid:
            return ""
        try:
            phone, t, msg = int(x["member"]), int(x["t"]), x.get("msg")
        except (KeyError, TypeError, ValueError):
            return ""
        key = (str(eid), str(x.get("room")), phone)
        run = self.runs.setdefault(key, {"best": None, "lines": [], "pens": []})
        if len(self.runs) > 20000:
            self.runs.pop(next(iter(self.runs)))
        if msg == 57:
            if x.get("on"):
                run["pens"].append(t)
            return ""
        if msg != 54:
            return ""
        best = x.get("best_ms")
        lines, prev = run["lines"], run["best"]
        since = lines[-2] if len(lines) >= 2 else 0
        lines.append(t)
        del lines[:-3]
        if not is_int(best) or best in (0, NO_TIME) or (prev is not None and best >= prev):
            return ""
        run["best"] = best
        if cfg is None:
            cfg = self.get(eid, t // 1000)
        member = self.ctx.primary(phone)
        lap = {"member": member, "phase": phase, "run": str(x.get("room")), "lap": x.get("laps"), "ms": best,
               "t": t}
        if any(since < p <= t for p in run["pens"]):
            lap["flag"] = "penalty in this lap"
        why = ""
        ph = next((p for p in (cfg or {}).get("phases", []) if p["kind"] == phase), None)
        if ph is not None and t > ph["to"] * 1000:
            why = "after the window"
        floor = self.ctx.floor(cfg["track"]) if cfg else None
        if not why and floor and best < floor:
            why = f"under the track's floor ({floor} ms)"
        car = self.car_at(eid, member, t)
        if not why and car is not None and not car[1]:
            why = car[2]
        if why:
            lap["drop"] = why
        tm = self.timing(eid)
        tm["laps"].append(lap)
        del tm["laps"][:-LAPS_KEPT]
        self.mark()
        return (f"session {eid} {phase}: member {member} lap {best} ms" + (f" dropped: {why}" if why else "")
                + (" (flagged: penalty in this lap)" if lap.get("flag") else ""))

    def removed(self, eid, lap):
        return [lap["member"], lap["phase"], lap["t"]] in self.timing(eid)["removed"]

    def best(self, cfg, phase):
        """{member: {"best_ms", "t", "run", "lap", "flag"}} of a phase: the
        fastest counted lap per member (ties: the earlier)."""
        out = {}
        for lap in self.timing(cfg["id"])["laps"]:
            if lap["phase"] != phase or lap.get("drop") or self.removed(cfg["id"], lap):
                continue
            cur = out.get(lap["member"])
            if cur is None or (lap["ms"], lap["t"]) < (cur["best_ms"], cur["t"]):
                out[lap["member"]] = {"best_ms": lap["ms"], "t": lap["t"], "run": lap["run"], "lap": lap["lap"],
                                      "flag": lap.get("flag")}
        return out

    def lap_admin(self, member, action, eid, q, now):
        """Staff: remove a lap ({"member", "phase", "t"}) or put it back."""
        lap = next((x for x in self.timing(eid)["laps"]
                    if [x["member"], x["phase"], x["t"]] == [q.get("member"), q.get("phase"), q.get("t")]), None)
        if lap is None:
            return 404, {"error": "no such lap"}, "no lap"
        key = [lap["member"], lap["phase"], lap["t"]]
        rem = self.timing(eid)["removed"]
        if action == "remove_lap" and key not in rem:
            rem.append(key)
        elif action == "restore_lap" and key in rem:
            rem.remove(key)
        self.mark()
        return 200, {"ok": True}, f"{action} {eid} member {lap['member']} {lap['phase']} {lap['ms']} ms"

    # --- the site (S8) -------------------------------------------------------------------------
    def summary(self, cfg, now):
        return {"id": cfg["id"], "kind": cfg["kind"], "name": cfg["name"], "track": cfg["track"],
                "track_name": (self.ctx.tracks.get(cfg["track"]) or {}).get("name"),
                "cars": cfg["cars"], "group_name": rr3_clubs.group_title(cfg["cars"]), "laps": cfg["laps"],
                "t0": cfg["t0"], "race_open": cfg["race_open"], "start": cfg["start"],
                "phases": [dict(x) for x in cfg["phases"]], "size": cfg["size"],
                "registered": len(self.members(cfg)), "state": state_of(cfg, now), "contact": cfg["contact"],
                "rated": cfg["rated"], **({"round": cfg["round"]} if cfg.get("round") else {})}

    def list_view(self, now):
        """GET /prr/api/sessions: upcoming and live sessions, soonest first
        (ended ones for a day)."""
        out = []
        for cfg in self.cfgs(now):
            st = state_of(cfg, now)
            if st == "cancelled" or (st in FINAL and now > cfg["start"] + 86400):
                continue
            out.append(self.summary(cfg, now))
        out.sort(key=lambda x: (x["t0"], x["id"]))
        return {"sessions": out, "now": int(now)}, f"{len(out)} session(s)"

    def table(self, cfg, phase, staff=False):
        best = self.best(cfg, phase)
        laps = [x for x in self.timing(cfg["id"])["laps"] if x["phase"] == phase]
        rows = []
        for m in sorted(best, key=lambda m: (best[m]["best_ms"], best[m]["t"])):
            b = best[m]
            rows.append({"name": self.ctx.name(m), "best_ms": b["best_ms"], "lap": b["lap"], "flag": b["flag"],
                         "t": b["t"], **({"member": m} if staff else {})})
        dropped = [{"name": self.ctx.name(x["member"]), "ms": x["ms"], "t": x["t"],
                    "why": "removed by staff" if self.removed(cfg["id"], x) else x["drop"],
                    **({"member": x["member"]} if staff else {})}
                   for x in laps if x.get("drop") or self.removed(cfg["id"], x)]
        flagged = [{"name": self.ctx.name(x["member"]), "ms": x["ms"], "t": x["t"], "why": x["flag"],
                    **({"member": x["member"]} if staff else {})}
                   for x in laps if x.get("flag")]
        return {"rows": rows, "dropped": dropped, "flagged": flagged}

    def page(self, eid, now, staff=False):
        """GET /prr/api/sessions/<id>: the session page's data (S8)."""
        cfg = self.get(eid, now)
        if cfg is None or (cfg.get("state") == "cancelled" and not staff and now > cfg["start"] + 86400):
            return 404, {"error": "no such session"}, "no session"
        v = self.summary(cfg, now)
        v["now"] = int(now)
        v["drivers"] = sorted(({"name": self.ctx.name(m), "out": cfg.get("out", {}).get(str(m)),
                                **({"member": m} if staff else {})} for m in cfg["registered"]),
                              key=lambda x: x["name"].casefold())
        v["runs"] = [{"phase": r.get("phase"), "state": r.get("state"), "players": len(r.get("members") or []),
                      "names": [self.ctx.name(m) for m in r.get("members") or []], "fill_at": r.get("fill_at"),
                      "changed": r.get("changed")}
                     for r in self.ctx.live_rooms(cfg["id"]) if r.get("state") in ("open", "started")
                     and (r.get("members") or r.get("state") == "open")]
        v["tables"] = {k: self.table(cfg, k, staff) for k in RUNS if any(x["kind"] == k for x in cfg["phases"])}
        grid = cfg.get("grid") if now >= cfg["race_open"] else None
        v["grid"] = [{"pos": i + 1, "name": self.ctx.name(m)} for i, m in enumerate(grid or [])]
        res = cfg.get("result")
        v["result"] = None if not res else {
            "rows": [{"pos": x["pos"], "name": self.ctx.name(x["member"]), "status": x["status"],
                      "time_ms": x.get("time_ms"), "best_ms": x.get("best_ms"), "laps": x.get("laps"),
                      "note": x.get("note")} for x in res["rows"]], "settled": res["settled"]}
        cars = self.ctx.group_cars(cfg["cars"]) or []          # v1.2: the picker's choices
        v["car_choices"] = sorted(({"car": c, "name": self.ctx.car_name(c)} for c in cars),
                                  key=lambda x: (str(x["name"]).casefold(), x["car"]))
        if staff:
            v["lengths"] = cfg.get("lengths")
            v["cars_picked"] = {str(m): c for m, c in self.picks(cfg["id"]).items()}
            v["warning"] = fit_warning(cfg.get("lengths") or {}, self.ctx.usual_lap(cfg["track"]))
        return 200, v, f"session {cfg['id']}"

    def me(self, member, eid, now):
        """GET /prr/api/me/sessions/<id>: the member's registration, why
        they can't register, and the join link while a phase or the race
        room is open (registered members only). v1.1: with a Practice or
        Qualy, "runs_ok" (a patched phone in the link group) and
        "runs_why" (empty when ok). v1.2: "car", "car_name",
        "car_lock_at", "car_locked"; can_register false for a build that
        can't pick a group car (Ctx.build_ok)."""
        cfg = self.get(eid, now)
        if cfg is None:
            return 404, {"error": "no such session"}, "no session"
        st = state_of(cfg, now)
        mine = member in self.members(cfg)
        v = {"registered": mine, "out": cfg.get("out", {}).get(str(member)), "state": st,
             "round": cfg.get("round"), "link": None}
        if cfg["kind"] == "session" and not mine and st not in FINAL and now < cfg["start"]:
            why = ""
            if self.ctx.blocked(member):
                why = "blocked members can't register"
            elif len(cfg["registered"]) >= cfg["size"] and str(member) not in {str(m) for m in cfg["registered"]}:
                why = f"the session is full ({cfg['size']})"
            v["can_register"], v["why"] = not why, why
        if st not in FINAL and any(x["kind"] in RUNS for x in cfg["phases"]):     # v1.1 (decision 17)
            ok, why = self.ctx.runs_ok(member)
            v["runs_ok"] = ok
            v["runs_why"] = "" if ok else (why + ": you can race the Race, but not run Practice or Qualy "
                                           "(you start at the back, by rating)")
        if mine and st in ("practice", "qualy", "gridding"):
            v["link"] = self.ctx.link(cfg["id"], now)
        car = self.picked(cfg["id"], member)        # v1.2 (decision 24)
        v.update(car=car, car_name=self.ctx.car_name(car) if car is not None else None,
                 car_lock_at=self.car_lock_at(cfg), car_locked=car is not None and now >= self.car_lock_at(cfg))
        if cfg["kind"] == "session" and not mine and v.get("can_register"):
            ok, why = self.ctx.build_ok(member)
            if not ok:
                v["can_register"], v["why"] = False, why
        return 200, v, f"session {cfg['id']}: " + ("registered" if mine else "not registered")

    def news_items(self, member, now, popup_item):
        """S8: a popup once per registered member of a one-off session, at
        game start between T0 - 1 h and the race start, with the join link
        when MP holds a room open (as #1109's notice). Championship rounds
        keep rr3_clubs' round popups (which count from the first phase)."""
        if not member:
            return [], ""
        items, names = [], []
        for cfg in self.cfgs(now):
            if cfg["kind"] != "session":            # rounds: rr3_clubs' own round popups
                continue
            if state_of(cfg, now) in FINAL or member not in self.members(cfg):
                continue
            if not cfg["t0"] - NEWS_EARLY_S <= now < cfg["start"]:
                continue
            told = self.told(cfg)
            if member in told:
                continue
            link = self.ctx.link(cfg["id"], now) or ""
            first = cfg["phases"][0]["kind"].capitalize() if cfg["phases"] else "The race room"
            when = time.strftime("%H:%M", time.gmtime(cfg["t0"]))
            text = (f"{(self.ctx.tracks.get(cfg['track']) or {}).get('name') or 'Track ' + str(cfg['track'])}, "
                    f"{cfg['laps']} laps. {first} opens {when} UTC, the race starts "
                    f"{time.strftime('%H:%M', time.gmtime(cfg['start']))} UTC. "
                    + ("Tap VIEW CONTENT, then CONFIRM, to join." if link else "Join from the session page."))
            nid = NEWS_BASE + (rr3_clubs.news_id(f"{cfg['id']}:{member}") - rr3_clubs.CLUB_NEWS_BASE)
            items.append(popup_item(nid, int(now), int(cfg["start"]), cfg["name"], text, url=link))
            told.append(member)
            names.append(cfg["id"])
            self.mark()
        return items, ("session popups: " + ", ".join(names)) if items else ""

    def told(self, cfg):
        if cfg["kind"] == "session":
            return self.session(cfg["id"]).setdefault("told", [])
        return self.timing(cfg["id"]).setdefault("told", [])
