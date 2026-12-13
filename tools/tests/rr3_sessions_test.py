#!/usr/bin/env python3
"""Checks race sessions (issue #1524 S9) with made-up data (no game, no
network). Part of Project Resurrection's work on Real Racing 3. Not
affiliated with, endorsed or supported by Electronic Arts.

- rr3_custom_rooms.py v1.7: "phases" checked (kinds, order, overlap, the
  first not before open, the last not after start, laps 1-20, a start,
  private, not with every / race_now), "grid" kept in its order, "fill";
  phase_at() / race_open(); CustomRoomsSet joins the sessions file last.
- rr3_sessions.py v1.2:
  - the clock (plan, plan_back, state_of), the phase lengths
    (check_lengths), the admin's fit warning (decision 23);
  - admin create / edit / cancel: server admin only (decision 22);
  - register: cap at size, late (up to the race start), the blocklist;
    no build check (decision 17): an unpatched phone registers and its
    member view says "runs_ok": false with the reason; withdraw (before
    the race room: gone; after: "out");
  - room_entries() pass rr3_custom_rooms' check, members = registered;
  - qualy best laps: candidate laps only (a 54 with a new best), a lap with
    a 57 "on" flagged not dropped, staff removal and restore, the window,
    the track floor, the car check, linked phones as one member;
  - the grid: qualy time, then rating (1000 with none), then registration
    (an unpatched member, with no qualy time, behind the timed ones);
  - the page, the member view (join link only for registered members),
    the popup once per member.
- rr3_cc_server.py v7.32: StartMatch for a run: the phase's laps, field 6
  = 4 only when every phone is on --omp-session-build or later (contact
  off), unrated, tagged "session" / "phase", dropped at settle; the race:
  no bit 2; session_build_ok (only the page's runs_ok); the API (public
  list and page, me/sessions with runs_ok, an unpatched phone registers,
  register / withdraw, admin create; v7.32: register with a car,
  me/sessions/<id>/car refused once locked, car_choices).
- v1.2 (decision 24, check_cars): Register needs a car of the group and a
  build that can pick one (build_ok); the car changes until the first
  phase, then is locked (a first pick after it is taken: late
  registration); a round's entrants pick per round; "member_cars" in the
  sessions and clubs room entries (rr3_custom_rooms v1.8 checks it);
  withdraw before the race room drops the pick.
- rr3_clubs.py v1.7: a round with Practice / Qualy: its room entry opens
  with the first phase and carries the phases, the entry list freezes at
  the race room open with the grid from the qualy times, runs don't count
  as the race in check_racing, result unchanged.
Run: python3 tools/tests/rr3_sessions_test.py
"""
import json
import os
import struct
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_custom_rooms as cr  # noqa: E402
import rr3_sessions as ss  # noqa: E402
import rr3_clubs as clubs  # noqa: E402


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


T = 1798300800                          # 2026-12-27 00:00 UTC


def check_custom_rooms():
    base = {"id": "s-1", "name": "Sunday GT3", "open": iso(T), "start": iso(T + 3300), "track": 24, "laps": 5,
            "league": 2, "size": 8, "private": True, "members": [1001, 1013],
            "phases": [{"kind": "practice", "from": iso(T), "to": iso(T + 1800), "laps": 4},
                       {"kind": "qualy", "from": iso(T + 1800), "to": iso(T + 3000), "laps": 3}],
            "grid": [1013, 1001], "fill": 20}
    e, why = cr.check_entry(base)
    assert why is None, why
    assert e["phases"][0] == {"kind": "practice", "from": T, "to": T + 1800, "laps": 4}, e["phases"]
    assert e["grid"] == [1013, 1001] and e["fill"] == 20, "grid kept in its order"
    assert cr.race_open(e) == T + 3000 and cr.phase_at(e, T + 10) == ("practice", e["phases"][0])
    assert cr.phase_at(e, T + 1800)[0] == "qualy" and cr.phase_at(e, T + 3100) == ("race", None)
    assert cr.phase_at(e, T + 3300) == (None, None) and cr.phase_at(e, T - 1) == (None, None)
    assert cr.check_entry(dict(base, phases=None, grid=None))[0]["phases"] is None, "not a session"
    alone, why = cr.check_entry(dict(base, phases=[]))
    assert why is None and cr.race_open(alone) == T and cr.phase_at(alone, T + 5) == ("race", None)
    assert cr.check_entry({k: v for k, v in base.items() if k not in ("phases", "grid", "fill")})[0]["fill"] == 30
    p, q = base["phases"]
    for change, words in (
            ({"phases": [q, p]}, "practice before qualy"), ({"phases": [p, dict(p)]}, "each once"),
            ({"phases": [dict(p, kind="race")]}, "kind practice or qualy"),
            ({"phases": [p, dict(q, **{"from": iso(T + 1700)})]}, "no overlap"),
            ({"phases": [dict(p, **{"from": iso(T - 60)})]}, "not before open"),
            ({"phases": [p, dict(q, to=iso(T + 3400))]}, "not be after start"),
            ({"phases": [dict(p, laps=21)]}, "laps 1-20"), ({"phases": [dict(p, to=iso(T))]}, "from must be before"),
            ({"phases": [dict(p, extra=1)]}, "{kind, from, to, laps}"), ({"phases": "x"}, "a list of 0-2"),
            ({"start": None}, "needs a start"), ({"private": False, "members": None}, "a session is private"),
            ({"grid": [1, 1]}, "different member ids"), ({"grid": [0]}, "different member ids"),
            ({"fill": 2}, "fill: 5-300")):
        got, why = cr.check_entry(dict(base, **change))
        assert got is None and words in why, (change, why)
    s1 = types.SimpleNamespace(base=lambda force=False: [{"id": "a"}])
    s4 = types.SimpleNamespace(base=lambda force=False: [{"id": "a", "x": 1}, {"id": "s-1"}])
    assert cr.CustomRoomsSet(s1, None, None, s4).base() == [{"id": "a"}, {"id": "s-1"}], "sessions last"
    print("ok: rr3_custom_rooms v1.7: phases, grid, fill, phase_at, the sessions file")


def make(staff=9, builds=None, ratings=None, floor=None, groups=None, links=None, live=None, link="rr3://x",
         old=()):
    builds = builds if builds is not None else {}
    ctx = ss.Ctx(is_staff=lambda m: m == staff, blocked=lambda m: m == 666,
                 runs_ok=lambda m: (True, "") if builds.get(m, 70) >= 70 else (False, "Practice and Qualy need "
                                                                                      "Android b70"),
                 primary=lambda m: (links or {}).get(m, m), rating=lambda m: (ratings or {}).get(m),
                 floor=lambda t: floor, usual_lap=lambda t: 120000, tracks={24: {"name": "Bathurst", "seats": 22}},
                 group_ok=lambda k: (k in (groups or {"PRR_GT3": [1]}), "not shipped"), pay=lambda k: 2,
                 live_rooms=lambda k: list(live or []), link=lambda k, now: link,
                 group_cars=lambda k: {200, 201, 202} if k == "PRR_GT3" else None,     # v1.2
                 car_name=lambda c: {200: "Audi R8", 201: "BMW M4"}.get(c, f"Car {c}"),
                 build_ok=lambda m: (False, "club rounds need Android b62 or later (you have b61)") if m in old
                 else (True, ""))
    return ss.Sessions(None, ctx)


CAR = {"car": 200}


FORM = {"name": "Sunday GT3", "track": 24, "cars": "PRR_GT3", "laps": 5, "size": 3, "contact": True,
        "practice_min": 30, "qualy_min": 20, "grid_min": 5, "practice_laps": 4, "qualy_laps": 3}


def check_clock_and_admin():
    p = ss.plan(T, 30, 20, 5, 4, 3)
    assert [(x["kind"], x["from"], x["to"]) for x in p["phases"]] == [("practice", T, T + 1800),
                                                                      ("qualy", T + 1800, T + 3000)]
    assert (p["race_open"], p["start"]) == (T + 3000, T + 3300)
    assert ss.plan_back(T + 3300, 30, 20, 5, 4, 3) == p
    q = ss.plan(T, 0, 20, 5, 4, 3)
    assert [x["kind"] for x in q["phases"]] == ["qualy"] and q["start"] == T + 1500
    assert ss.plan(T, 0, 0, 5, 4, 3)["phases"] == [] and ss.plan(T, 0, 0, 5, 4, 3)["race_open"] == T
    for bad, field in (({"practice_min": 5}, "practice_min"), ({"qualy_min": 61}, "qualy_min"),
                       ({"grid_min": 2}, "grid_min"), ({"qualy_laps": 21}, "qualy_laps"),
                       ({"practice_min": "x"}, "practice_min")):
        assert ss.check_lengths(bad)[1][0] == field, bad
    assert ss.check_lengths({})[0] == {"practice_min": 0, "qualy_min": 0, "grid_min": 5, "practice_laps": 5,
                                       "qualy_laps": 3}
    assert "may miss the race" in ss.fit_warning({"qualy_min": 20, "qualy_laps": 3, "grid_min": 5}, 120000)
    assert ss.fit_warning({"qualy_min": 20, "qualy_laps": 1, "grid_min": 5}, 90000) == ""
    s = make()
    now = T - 86400
    assert s.admin(5, "create", None, dict(FORM, t0=iso(T)), now)[0] == 403, "server admin only (decision 22)"
    code, data, _ = s.admin(9, "create", None, dict(FORM, t0=iso(T), track=29), now)
    assert code == 400 and data["field"] == "track", data
    assert s.admin(9, "create", None, dict(FORM, t0=iso(T), cars="EA_X"), now)[1]["field"] == "cars"
    assert s.admin(9, "create", None, dict(FORM, t0=iso(T), laps=21), now)[1]["field"] == "laps"
    assert s.admin(9, "create", None, dict(FORM, t0=iso(T), size=23), now)[1]["field"] == "size"
    assert s.admin(9, "create", None, dict(FORM, t0=iso(T), qualy_min=3), now)[1]["field"] == "qualy_min"
    assert s.admin(9, "create", None, dict(FORM, t0=iso(now + 60)), now)[1]["field"] == "t0"
    code, data, _ = s.admin(9, "create", None, dict(FORM, t0=iso(T)), now)
    assert code == 200 and data["id"] == "s-1" and "may miss the race" in data["warning"], data
    cfg = s.get("s-1", now)
    assert ss.state_of(cfg, now) == "scheduled" and ss.state_of(cfg, T) == "practice"
    assert ss.state_of(cfg, T + 1800) == "qualy" and ss.state_of(cfg, T + 3000) == "gridding"
    assert ss.state_of(cfg, T + 3300) == "racing"
    assert s.admin(9, "edit", "s-1", {"laps": 6}, now)[0] == 200 and s.get("s-1", now)["laps"] == 6
    assert s.admin(9, "edit", "s-1", {"laps": 7}, T + 10)[0] == 409, "only before the first phase"
    print("ok: sessions: the clock, the phase lengths, the fit warning, admin create / edit (decision 22)")
    return s


def check_register():
    s = make(builds={1004: 69})
    s.admin(9, "create", None, dict(FORM, t0=iso(T)), T - 86400)
    reg = lambda m, now, a="register": s.register(m, "s-1", a, now, CAR)     # noqa: E731
    assert reg(1001, T - 3600)[0] == 200 and reg(1001, T - 3500)[2] == "already"
    # decision 17 (v1.1): no session-patch check; an unpatched phone registers and is told it races the Race only
    me4 = s.me(1004, "s-1", T - 3600)[1]
    assert me4["can_register"] is True and me4["runs_ok"] is False and "race the Race" in me4["runs_why"], me4
    assert reg(1004, T - 3600)[0] == 200, "any allowed build registers (decision 17)"
    me4 = s.me(1004, "s-1", T - 3590)[1]
    assert me4["registered"] and me4["runs_ok"] is False and "not run Practice or Qualy" in me4["runs_why"], me4
    assert s.me(1001, "s-1", T - 3590)[1]["runs_ok"] is True and s.me(1001, "s-1", T - 3590)[1]["runs_why"] == ""
    assert reg(1004, T - 3500, "withdraw")[0] == 200 and "1004" not in s.session("s-1")["registered"]
    assert reg(666, T - 3600)[0] == 403, "blocklisted"
    assert reg(1013, T + 100)[0] == 200, "late, during Practice (decision 10)"
    assert reg(1015, T + 2000)[0] == 200, "late, during Qualy"
    code, data, _ = reg(1016, T + 2000)
    assert code == 409 and "full (3)" in data["error"], "capped at size (decision 11)"
    assert reg(1013, T + 2100, "withdraw")[0] == 200 and "1013" not in s.session("s-1")["registered"]
    assert reg(1016, T + 2200)[0] == 200, "a free seat again"
    assert reg(1015, T + 3100, "withdraw")[0] == 200 and s.session("s-1")["out"]["1015"] == "withdrew"
    assert reg(1006, T + 3300)[0] == 409, "closed at the race start"
    assert s.register(1001, "c-1-2-3", "register", T)[0] == 409, "a round: the championship's entrants"
    ent = s.room_entries(T)
    got, bad = cr.check_rooms({"rooms": ent})
    assert not bad and got[0]["members"] == [1001, 1016] and got[0]["phases"][1]["kind"] == "qualy", (bad, got)
    assert got[0]["overflow"] is False and got[0]["private"] is True and got[0]["fill"] == 30
    assert s.room_entries(T - 86400 - 60) == [], "24 h before the first phase"
    assert s.admin(9, "cancel", "s-1", {}, T + 10)[0] == 200 and s.room_entries(T + 20) == []
    print("ok: sessions: register (cap, late, any build with runs_ok told, blocklist), withdraw (gone, then out), "
          "room entries")


def check_timing():
    s = make(floor=60000, links={2001: 1001})
    s.admin(9, "create", None, dict(FORM, t0=iso(T)), T - 86400)
    for m in (1001, 1013, 1015):
        s.register(m, "s-1", "register", T - 3600, CAR)
    cfg = s.get("s-1", T)
    row = lambda m, t, best, laps, room="r1", phase="qualy", msg=54, **kw: dict(   # noqa: E731
        session="s-1", phase=phase, room=room, member=m, t=t * 1000, msg=msg, laps=laps, best_ms=best, **kw)
    q0 = T + 1800
    # car check at the run's StartMatch: 1015's car is not in the group
    notes = s.car_seen("s-1", "qualy", [(1001, 100), (1015, 999)], q0 + 5, {100, 101})
    assert notes == ["member 1015: car 999 is not in the session's group"], notes
    for x in (row(1001, q0 + 100, 92000, 1), row(1001, q0 + 190, 92000, 2),      # same best: not a candidate
              row(1001, q0 + 280, 91000, 3),                                       # candidate
              row(1001, q0 + 300, None, 3, msg=57, on=1, ms=5000),                 # a penalty in lap 4
              row(1001, q0 + 370, 90500, 4),                                       # flagged (decision 18)
              row(1015, q0 + 100, 88000, 1),                                       # the car: dropped
              row(2001, q0 + 100, 89900, 1, room="r2"),                            # 1001's linked phone
              row(1013, q0 + 100, 59000, 1, room="r3"),                            # under the floor
              row(1013, q0 + 1300, 95000, 1, room="r4")):                          # after the window
        s.on_row(x, cfg)
    best = s.best(cfg, "qualy")
    assert best[1001]["best_ms"] == 89900 and 1013 not in best and 1015 not in best, best
    laps = s.timing("s-1")["laps"]
    assert [x["ms"] for x in laps] == [92000, 91000, 90500, 88000, 89900, 59000, 95000], laps
    assert laps[2]["flag"] == "penalty in this lap" and "drop" not in laps[2]
    assert "not in the session's group" in laps[3]["drop"] and "floor" in laps[5]["drop"]
    assert laps[6]["drop"] == "after the window"
    # staff remove the linked phone's lap: the flagged lap counts; restore
    assert s.admin(5, "remove_lap", "s-1", {"member": 1001, "phase": "qualy", "t": (q0 + 100) * 1000}, q0)[0] == 403
    assert s.admin(9, "remove_lap", "s-1", {"member": 1001, "phase": "qualy", "t": (q0 + 100) * 1000}, q0)[0] == 200
    assert s.best(cfg, "qualy")[1001]["best_ms"] == 90500 and s.best(cfg, "qualy")[1001]["flag"]
    tb = s.table(cfg, "qualy")
    assert [x["why"] for x in tb["dropped"]][-1] == "removed by staff" or "removed by staff" in \
        [x["why"] for x in tb["dropped"]], tb
    assert tb["flagged"][0]["ms"] == 90500 and "member" not in tb["rows"][0], "no member ids in public"
    s.admin(9, "restore_lap", "s-1", {"member": 1001, "phase": "qualy", "t": (q0 + 100) * 1000}, q0)
    assert s.best(cfg, "qualy")[1001]["best_ms"] == 89900
    # practice rows are a separate table
    s.on_row(row(1013, T + 100, 93000, 1, phase="practice", room="p1"), cfg)
    assert list(s.best(cfg, "practice")) == [1013] and 1013 not in s.best(cfg, "qualy")
    print("ok: sessions: candidate laps, flagged not dropped, staff removal, window, floor, car, linked phones")


def check_grid():
    best = {1: (90000, 5), 2: (89000, 9), 3: (89000, 3)}
    reg = {4: 10, 5: 5, 6: 7, 7: 1}
    order = ss.grid_order([1, 2, 3, 4, 5, 6, 7], best, {4: 1100, 5: 900, 6: None}.get, reg)
    assert order == [3, 2, 1, 4, 7, 6, 5], order          # ties: earlier lap; then rating (1000 if none), reg
    # v1.3 (#1269 decision 20): a club round passes its grid order for the drivers with no qualy time
    order = ss.grid_order([1, 2, 3, 4, 5, 6, 7], best, {4: 1100, 5: 900, 6: None}.get, reg, rest_order=[6, 5, 9, 4])
    assert order == [3, 2, 1, 6, 5, 4, 7], order          # 7 isn't in rest_order: after it
    s = make(ratings={1015: 1200}, builds={1015: 69})    # 1015: no session patch, so no qualy time (decision 17)
    s.admin(9, "create", None, dict(FORM, t0=iso(T), size=4), T - 86400)
    for m in (1001, 1013, 1015, 1004):
        s.register(m, "s-1", "register", T - 3600 + m, CAR)
    s.on_row({"session": "s-1", "phase": "qualy", "room": "q", "member": 1013, "t": (T + 1900) * 1000, "msg": 54,
              "laps": 1, "best_ms": 95000})
    assert s.tick(T + 2999) == [] and s.session("s-1")["grid"] is None
    notes = s.tick(T + 3000)
    assert s.session("s-1")["grid"] == [1013, 1015, 1001, 1004] and "grid 1013, 1015, 1001, 1004" in notes[0]
    assert s.me(1015, "s-1", T + 3001)[1]["runs_ok"] is False, "unpatched: behind the qualy times, by rating"
    assert s.room_entries(T + 3001)[0]["grid"] == [1013, 1015, 1001, 1004]
    assert "not held" in s.tick(T + 3300 + ss.NOT_HELD_AFTER_S)[0]
    print("ok: sessions: grid by qualy time, then rating (1000 with none), then registration")


def check_views():
    live = [{"entry": "s-1", "phase": "qualy", "state": "started", "members": [1001], "changed": T + 1900},
            {"entry": "s-1", "phase": "qualy", "state": "open", "members": [], "fill_at": None}]
    s = make(live=live)
    s.admin(9, "create", None, dict(FORM, t0=iso(T)), T - 86400)
    s.register(1001, "s-1", "register", T - 7200, CAR)
    code, page, _ = s.page("s-1", T + 1900)
    assert code == 200 and page["state"] == "qualy" and [r["state"] for r in page["runs"]] == ["started", "open"]
    assert set(page["tables"]) == {"practice", "qualy"} and page["grid"] == [] and "member" not in page["drivers"][0]
    assert s.page("s-1", T + 1900, staff=True)[1]["drivers"][0]["member"] == 1001
    assert s.page("s-9", T)[0] == 404
    me = s.me(1001, "s-1", T + 1900)[1]
    assert me["registered"] and me["link"] == "rr3://x", me
    other = s.me(1013, "s-1", T + 1900)[1]
    assert other["link"] is None and other["can_register"] is True, other
    assert s.me(1001, "s-1", T - 7200)[1]["link"] is None, "no link before the first phase"
    lst, _ = s.list_view(T)
    assert lst["sessions"][0]["id"] == "s-1" and lst["sessions"][0]["registered"] == 1
    items = []

    def popup(*a, **kw):
        items.append((a, kw))
        return b"x"
    assert s.news_items(1001, T - 7200, popup) == ([], ""), "from T0 - 1 h"
    its, note = s.news_items(1001, T - 1800, popup)
    assert len(its) == 1 and items[0][1]["url"] == "rr3://x" and "Practice opens" in items[0][0][4], items
    assert s.news_items(1001, T - 1700, popup) == ([], ""), "once per member"
    assert s.news_items(1013, T - 1700, popup) == ([], ""), "registered members only"
    print("ok: sessions: the page, the member view (link for registered members), the list, the popup once")


def check_cars():
    """v1.2 (decision 24): one car per driver, picked at registration, locked at the first phase."""
    s = make(old=(1019,))
    s.admin(9, "create", None, dict(FORM, t0=iso(T)), T - 86400)
    reg = lambda m, now, q=CAR: s.register(m, "s-1", "register", now, q)     # noqa: E731
    pick = lambda m, car, now: s.register(m, "s-1", "car", now, {"car": car})     # noqa: E731
    code, data, _ = reg(1001, T - 3600, {})
    assert code == 400 and data["field"] == "car", "Register needs a car"
    code, data, _ = reg(1001, T - 3600, {"car": 999})
    assert code == 400 and "not in the session's group" in data["error"], data
    code, data, _ = reg(1019, T - 3600)
    assert code == 409 and "b62" in data["error"], "a build that can't pick a group car is refused"
    me9 = s.me(1019, "s-1", T - 3600)[1]
    assert me9["can_register"] is False and "b62" in me9["why"], me9
    assert reg(1001, T - 3600)[0] == 200 and s.picked("s-1", 1001) == 200
    me1 = s.me(1001, "s-1", T - 3600)[1]
    assert (me1["car"], me1["car_name"], me1["car_lock_at"], me1["car_locked"]) == (200, "Audi R8", T, False), me1
    assert pick(1001, 201, T - 60)[0] == 200 and s.picked("s-1", 1001) == 201, "changed before the first phase"
    assert pick(1001, 999, T - 50)[0] == 400
    code, data, _ = pick(1001, 202, T)
    assert code == 409 and "locked" in data["error"] and s.picked("s-1", 1001) == 201, "locked at the first phase"
    assert pick(1001, 201, T + 10)[0] == 200, "the same car again is no change"
    assert s.me(1001, "s-1", T + 10)[1]["car_locked"] is True
    assert pick(1013, 200, T - 60)[0] == 403, "only the session's drivers"
    assert reg(1013, T + 100, {"car": 202})[0] == 200 and s.picked("s-1", 1013) == 202, \
        "a late registration's first pick after the lock (decision 10)"
    assert s.register(1013, "s-1", "car", T + 3300, {"car": 200})[0] == 409, "the race has started"
    ent = s.room_entries(T)
    assert ent[0]["member_cars"] == {"1001": 201, "1013": 202}, ent
    got, bad = cr.check_rooms({"rooms": ent})
    assert not bad and got[0]["member_cars"] == {1001: 201, 1013: 202}, (bad, got)
    page = s.page("s-1", T)[1]
    assert [x["car"] for x in page["car_choices"]] == [200, 201, 202] and "cars_picked" not in page
    assert s.page("s-1", T, staff=True)[1]["cars_picked"] == {"1001": 201, "1013": 202}
    # withdraw before the race room: the pick goes too
    s2 = make()
    s2.admin(9, "create", None, dict(FORM, t0=iso(T)), T - 86400)
    s2.register(1015, "s-1", "register", T - 3600, CAR)
    s2.register(1015, "s-1", "withdraw", T - 3500)
    assert s2.picked("s-1", 1015) is None and s2.room_entries(T - 3400) == []
    # a championship round: entrants pick per round on its session page
    ctx = clubs.Ctx(tracks={24: {"name": "Bathurst", "seats": 22}})
    cc = clubs.Clubs(None, None, ctx)
    S = T + 10 * 86400
    r = {"id": 7, "n": 1, "track": 24, "laps": 5, "start": S, "lead": 900, "contact": True, "state": "scheduled",
         "practice_min": 30, "qualy_min": 20, "grid_min": 5, "practice_laps": 4, "qualy_laps": 3}
    h = {"id": 2, "name": "GT3 Cup", "cars": "PRR_GT3", "cap": 10, "entrants": {"1001": 1, "1013": 2},
         "rounds": {"7": r}, "points": "f1"}
    cc.data["clubs"]["1"] = {"id": 1, "name": "Club", "champs": {"2": h}, "members": {"1001": {}, "1013": {}}}
    s3 = make()
    s3.ctx.club_sessions = cc.session_cfgs
    ctx.session_cars = s3.picks
    assert s3.register(1001, "c-1-2-7", "car", S - 3400, {"car": 201})[0] == 200
    assert s3.register(1015, "c-1-2-7", "car", S - 3400, {"car": 201})[0] == 403, "not an entrant"
    assert s3.register(1001, "c-1-2-7", "car", S - 3300, {"car": 200})[0] == 409, "locked at the first phase"
    ent = cc.room_entries(S - 3300)
    got, bad = cr.check_rooms({"rooms": ent})
    assert not bad and got[0]["member_cars"] == {1001: 201}, (bad, got)
    # rr3_custom_rooms v1.8: member_cars checks
    base = {"id": "x", "name": "X", "open": iso(T), "start": iso(T + 3300), "track": 24, "laps": 5,
            "league": 2, "private": True, "members": [1001], "phases": []}
    for mc, words in (({"1013": 200}, "not in members"), ({"1001": 40000}, "0-32767"), ({"a": 1}, "member ids"),
                      ([1], "null or")):
        e, why = cr.check_entry(dict(base, member_cars=mc))
        assert e is None and words in why, (mc, why)
    e, why = cr.check_entry(dict(base, phases=None, member_cars={"1001": 200}))
    assert e is None and "only in a session" in why, why
    print("ok: sessions v1.2: car at Register (group, build), change until the first phase, first pick after, "
          "rounds per entrant, member_cars in both room files, withdraw drops it")


def check_cc(d):
    import rr3_cc_server as server
    CFG = {"week": 7, "seconds": 604800, "cars": "G1", "period": 300, "leagues": ["G1", "G2", "G3"],
           "races": [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]}
    server.OMP_GROUPS[0] = {"G1": [100, 101], "PRR_GT3": [200, 201]}
    server.OMP_LEAGUES[0] = server.OmpLeagues(log=lambda *_: None)
    server.OMP_SELECTOR[0] = server.OmpSelectorRooms(None)
    server.OMP_STORE[0] = store = server.OmpStore(log=lambda *_: None)
    server.OMP_LAPS[0] = server.OmpLaps()
    for m, b in ((1001, "PRR b70-stable"), (1013, "PRR b70-stable"), (1015, "PRR b69-stable")):
        server.remember_member_build(m, b)
    server.OMP_SESSION_BUILD[0] = 0
    assert server.session_build_ok(1001)[0] is False, "--omp-session-build 0: none"
    server.OMP_SESSION_BUILD[0] = 70
    assert server.session_build_ok(1001) == (True, "")
    assert "b70 or later (you have b69" in server.session_build_ok(1015)[1]
    assert "isn't known yet" in server.session_build_ok(1019)[1]
    sess = make()
    sess.ctx.group_cars = lambda k: {200, 201}
    sess.ctx.runs_ok = server.session_build_ok              # as sessions_ctx wires it (v7.31)
    sess.ctx.build_ok = server.club_build_ok                # v7.32 (decision 24)
    server.SESSIONS[0] = sess
    now = int(time.time())
    sess.admin(9, "create", None, dict(FORM, t0=iso(now + 900), cars="PRR_GT3", size=4), now)
    sess.session("s-1")["t0"] = now - 1800 - 60          # now: Qualy (practice 30 min, qualy 20 min)
    for m in (1001, 1013, 1015):
        sess.session("s-1")["registered"][str(m)] = now - 3600
    live = os.path.join(d, "live.json")
    json.dump({"host": "1.2.3.4", "port": 62001, "rooms": [
        {"entry": "s-1", "room": 11, "link": 11, "key": 5, "state": "started", "index": 3, "members": [1001, 1013],
         "ready": [1001, 1013], "league": 2, "track": 24, "laps": 3, "size": 3, "start": now + 1500,
         "expires": now + 1500, "changed": now - 5, "phase": "qualy"},
        {"entry": "s-1", "room": 12, "link": 11, "key": 5, "state": "started", "index": 4, "members": [1001, 1015],
         "ready": [1001, 1015], "league": 2, "track": 24, "laps": 3, "size": 3, "start": now + 1500,
         "expires": now + 1500, "changed": now - 4, "phase": "qualy"}]}, open(live, "w"))
    rules = types.SimpleNamespace(group_ready=lambda k: (True, ""), pay=lambda k: 2)
    cc = server.CustomRooms(None, live, None, CFG, lambda *_: None, None, None, sess.source(lambda: now))
    cc.admin.rules = lambda: rules
    server.CUSTOM_ROOMS[0] = cc
    sm = lambda ms, car=200: struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, len(ms)) + b"".join(   # noqa: E731
        struct.pack("<2I", m, car) for m in ms) + bytes(24)
    r1, i1 = server.start_match_reply(CFG, sm([1001, 1013]), now, member=1001)
    f = struct.unpack("<9I", r1)
    assert f[1:3] == (24, 3) and f[5] == 4, (f, i1)            # the phase's laps; bit 2 only, contact off
    assert "session s-1 qualy run (unrated)" in i1 and "session run (bit 2)" in i1, i1
    m = next(iter(store.open.values()))
    assert m["session"] == "s-1" and m["phase"] == "qualy" and m["private"] is True and "round_settle" not in m
    r2, i2 = server.start_match_reply(CFG, sm([1001, 1015]), now, member=1001)
    assert struct.unpack("<9I", r2)[5] == 0 and "member 1015 on b69" in i2, i2      # an old build: no bit 2
    r3, i3 = server.start_match_reply(CFG, sm([1001, 1013], car=100), now + 1, member=1013)
    assert "member 1001: car 100 is not in the session's group" in i3, i3         # S7 safeguard 3
    k = next(k for k, x in store.open.items() if x.get("session") == "s-1")
    fin = (struct.pack("<6I", 0, 0, 0, 7, 0, 0) + struct.pack("<I", 0) + struct.pack("<I4f", 200, 0, 0, 0, 0)
           + struct.pack("<I", 2) + struct.pack("<4I", 1001, 1, 270000, 0) + struct.pack("<4I", 1013, 1, 275000, 0))
    server.finished_match_reply(CFG, fin, now + 290, member=1001)
    note = store.settle(k, now + 300, "test")
    assert "dropped: session s-1 qualy run" in note and not store.records, note
    # the race: no bit 2, contact as set
    data = json.load(open(live))
    data["rooms"].append({"entry": "s-1", "room": 13, "link": 11, "key": 5, "state": "started", "index": 5,
                          "members": [1001, 1013], "ready": [1001, 1013], "league": 2, "track": 24, "laps": 5,
                          "size": 3, "start": now, "expires": now, "changed": now + 2, "phase": "race"})
    json.dump(data, open(live, "w"))
    os.utime(live, (time.time() + 5, time.time() + 5))
    r4, i4 = server.start_match_reply(CFG, sm([1001, 1013]), now + 3, member=1001)
    f4 = struct.unpack("<9I", r4)
    assert f4[1:3] == (24, 5) and not f4[5] & 4 and "custom room s-1" in i4, (f4, i4)
    # the API
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", False,
                         server_key=server.load_server_key(os.path.join(d, "server.key")),
                         members_path=os.path.join(d, "members.json"), usernames_path=os.path.join(d, "u.json"))
    friends = server.Friends(os.path.join(d, "secrets.json"), os.path.join(d, "friends.json"))
    key = "ab" * 8
    me = times.member_id(key)
    server.remember_member_build(me, "PRR b70-stable")

    def web(method, what, body=None, login=True):
        h = {"X-PRR": "1"}
        if login:
            h["Cookie"] = f"prr_session={friends.new_session(key, now)}"
        raw = json.dumps(body).encode() if body is not None else b""
        code, _x, data, _i = server.web_answer(method, "/prr/api/" + what, {}, h, raw, "9.9.9.9", times, friends,
                                               now=now, store=store)
        return code, data
    code, data = web("GET", "sessions", login=False)
    assert code == 200 and data["sessions"][0]["id"] == "s-1", data
    code, data = web("GET", "sessions/s-1", login=False)
    assert code == 200 and data["state"] == "qualy" and len(data["drivers"]) == 3, data
    assert web("GET", "me/sessions/s-1", login=False)[0] == 401
    assert web("GET", "me/sessions/s-1")[1]["registered"] is False
    server.remember_member_build(me, "PRR b69-stable")      # v7.31 (decision 17): an unpatched phone registers
    assert web("GET", "me/sessions/s-1")[1]["runs_ok"] is False
    assert web("POST", "me/sessions/s-1/register")[0] == 400, "v7.32: a car is needed"
    code, data = web("POST", "me/sessions/s-1/register", {"car": 201})
    assert code == 200 and data["state"] == "registered" and data["car"] == 201, data
    assert web("GET", "sessions/s-1", login=False)[1]["car_choices"][0] == {"car": 200, "name": "Audi R8"}
    code, data = web("POST", "me/sessions/s-1/car", {"car": 200})
    assert code == 409 and "locked" in data["error"], "v7.32: the car is locked in Qualy"
    assert web("GET", "me/sessions/s-1")[1]["car"] == 201
    got = web("GET", "me/sessions/s-1")[1]
    assert got["runs_ok"] is False and "race the Race" in got["runs_why"], got
    server.remember_member_build(me, "PRR b70-stable")
    assert web("GET", "me/sessions/s-1")[1]["runs_ok"] is True
    assert web("POST", "me/sessions/s-1/register", login=False)[0] == 401
    assert web("GET", "me/sessions/s-1")[1]["registered"] is True
    assert web("POST", "admin/sessions/create", dict(FORM, t0=iso(now + 3600)))[0] == 403, "staff only"
    sess.ctx.is_staff = lambda m: m == me
    code, data = web("POST", "admin/sessions/create", dict(FORM, t0=iso(now + 3600)))
    assert code == 200 and data["id"] == "s-2", data
    assert web("GET", "admin/sessions/s-1")[1]["drivers"][0].get("member")
    server.MEMBER_BUILDS.clear()
    server.OMP_SESSION_BUILD[0] = 0
    server.SESSIONS[0] = server.CUSTOM_ROOMS[0] = None
    print("ok: CC v7.32: StartMatch bit 2 (every phone on the build), unrated, tagged, dropped at settle; "
          "the race without bit 2; session_build_ok (runs only); the API (an unpatched phone registers, the car, its lock)")


def check_clubs():
    ctx = clubs.Ctx(tracks={24: {"name": "Bathurst", "seats": 22}},
                    session_grid=lambda key, drivers, ent: sorted(drivers, reverse=True))
    cc = clubs.Clubs(None, None, ctx)
    S = T + 10 * 86400
    r = {"id": 7, "n": 1, "track": 24, "laps": 5, "start": S, "lead": 900, "contact": True, "state": "scheduled",
         "practice_min": 30, "qualy_min": 20, "grid_min": 5, "practice_laps": 4, "qualy_laps": 3}
    h = {"id": 2, "name": "GT3 Cup", "cars": "PRR_GT3", "cap": 10, "entrants": {"1001": 1, "1013": 2},
         "rounds": {"7": r}, "points": "f1"}
    c = {"id": 1, "name": "Club", "champs": {"2": h}, "members": {"1001": {}, "1013": {}}}
    cc.data["clubs"]["1"] = c
    assert cc.opens_at(r) == S - 3300 and cc.race_open_at(r) == S - 300
    assert cc.phase(r, S - 3300) == "listed" and cc.phase(r, S - 300) == "open"
    ent = cc.room_entries(S - 3300)
    got, bad = cr.check_rooms({"rooms": ent})
    assert not bad and got[0]["open"] == S - 3300 and [x["kind"] for x in got[0]["phases"]] == ["practice", "qualy"]
    assert got[0]["members"] == [1001, 1013] and got[0]["grid"] is None, "entrants are registered (decision 19)"
    assert cc.round_checks(c, h, dict(r, qualy_min=3), S - 30 * 86400) == \
        ("qualy_min", "Qualy: 0 (none) or 5-60 minutes")
    cc.tick(S - 300)
    assert r["grid"] == [1001, 1013] and r["order"] == [1013, 1001], r
    assert cc.room_entries(S - 200)[0]["grid"] == [1013, 1001]
    cfgs = cc.session_cfgs(S - 200)
    assert cfgs[0]["id"] == "c-1-2-7" and cfgs[0]["registered"] == {1001: 1, 1013: 2} and cfgs[0]["kind"] == "round"
    ctx.live_rooms = lambda key: [{"phase": "qualy", "state": "started", "members": [1001]}]
    assert cc.check_racing(c, h, r, "c-1-2-7", S + clubs.NOT_HELD_AFTER_S)[0].endswith("(no room started)")
    print("ok: clubs v1.7: a round with Practice / Qualy: entry, phases, freeze at the race room, grid, runs ignored")


def main():
    check_custom_rooms()
    check_clock_and_admin()
    check_register()
    check_timing()
    check_grid()
    check_views()
    check_clubs()
    check_cars()
    with tempfile.TemporaryDirectory() as d:
        check_cc(d)
    print("all checks passed")


if __name__ == "__main__":
    main()
