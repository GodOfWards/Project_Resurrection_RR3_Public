#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.22 (#327): multiclass OMP races.
- schedule: an event's "classes" ([{"name", "cars"}] x 2+) is checked:
  names unique, car ids, one class per car; with car groups (--omp-data),
  a used group with a class car has all its cars in classes, every class
  car is in a used group, the iPhone group of a league with classes is
  all in classes; an event entry may set it;
- StartMatch keeps the event's classes in the open match only when a
  starter's car is in a class;
- settle: each row gets "class" and "class_position" (overall order kept),
  the record "classes" and "multiclass" with 2+ classes; one class only:
  no "multiclass"; a multiclass room is never rated, a plain one is;
- Top 10: wins / podiums per class in a multiclass race;
- public API: race list "class_winners", race rows and player rows
  "class", "class_position", "class_starters"; nothing for a plain race;
- --omp-classes: the current and next window with classes, written once
  per change (.tmp, then renamed).

Usage: python3 tools/tests/rr3_cc_omp_classes_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

NOW = 1794160000
RACES = [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]
LMP3, GT4 = [603, 598], [336, 333, 334, 337, 335]
CLASSES = [{"name": "LMP3", "cars": LMP3}, {"name": "GT4", "cars": GT4}]
GROUPS = {"PRR_MC_GT4_LMP3": LMP3 + GT4, "OMP_V800_TOURNAMENT_003": [337, 334, 333, 335, 336],
          "PRR_L1_MODERN_MUSCLE": [9, 273, 7], "OMP_V1040_TOURNAMENT_005": [9, 1, 2],
          "OMP_GT3": [377, 483], "OMP_MIXED_IOS": [336, 999]}
CFG = {"week": 7, "seconds": 604800, "period": 300, "races": RACES,
       "leagues": ["PRR_L1_MODERN_MUSCLE", "PRR_MC_GT4_LMP3", "OMP_GT3"],
       "ios_leagues": ["OMP_V1040_TOURNAMENT_005", "OMP_V800_TOURNAMENT_003", "OMP_GT3"],
       "classes": CLASSES}
QUIET = dict(log=lambda *_: None)
B = server.FIRST_MEMBER            # member ids start here (omp_member)


def load(d, cfg, name="s.json", groups=GROUPS):
    path = os.path.join(d, name)
    json.dump(cfg, open(path, "w"))
    return server.load_schedule(path, groups)


def refused(d, cfg, words, groups=GROUPS):
    try:
        load(d, cfg, "bad.json", groups)
    except ValueError as e:
        assert words in str(e), (words, str(e))
        return
    raise AssertionError(f"not refused: {words}")


def start_match(rows, week=7):
    body = b"".join(struct.pack("<2I", v, c) for v, c in rows)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, 0, len(rows)) + body + bytes(24)


def race(store, cfg, rows, times_ms, now=NOW):
    """StartMatch for rows [(value, car)], then every phone reports
    finished with times_ms (by value); returns the settled record."""
    server.start_match_reply(cfg, start_match(rows), now, store=store)
    k = store.key(7, [v for v, _c in rows])
    m = store.open[k]
    rep = [(v, 1, times_ms[v], 0) for v, _c in rows]
    for v, _c in rows:
        store.report(7, rep, m["match"], m["track"], 3, now + 400, sender=v)
    return store.records[-1], m


def main():
    server.OMP_LEAGUES[0] = server.OmpLeagues(None)
    with tempfile.TemporaryDirectory() as d:
        cfg = load(d, CFG)
        assert server.omp_class_map(cfg) == {603: 1, 598: 1, 336: 2, 333: 2, 334: 2, 337: 2, 335: 2}
        load(d, CFG, "nogroups.json", groups=None)
        per = load(d, dict({k: v for k, v in CFG.items() if k != "classes"},
                           events=[{"name": "multiclass", "classes": CLASSES}, {"name": "plain"}]), "e.json")
        assert per["_events"][0]["classes"] == CLASSES and "classes" not in per["_events"][1]
        refused(d, dict(CFG, classes=CLASSES[:1]), "at least 2 classes")
        refused(d, dict(CFG, classes=[CLASSES[0], {"name": "LMP3", "cars": GT4}]), "different from the others")
        refused(d, dict(CFG, classes=[CLASSES[0], {"name": "GT4", "cars": GT4 + [603]}]), "car 603 is in classes")
        refused(d, dict(CFG, classes=[CLASSES[0], {"name": "GT4", "cars": ["336"]}]), "must be a list of car ids")
        refused(d, dict(CFG, classes=[CLASSES[0], {"name": "GT4", "cars": GT4, "pr": 48}]), "class 2 must be")
        refused(d, dict(CFG, classes=[CLASSES[0], {"name": "GT4", "cars": GT4[:-1]}]),
                "has class cars and cars in no class (335)")
        refused(d, dict(CFG, classes=[{"name": "LMP3", "cars": LMP3 + [12345]}, CLASSES[1]]),
                "class car(s) 12345 in none of the event's car groups")
        refused(d, dict(CFG, ios_leagues=["OMP_V1040_TOURNAMENT_005", "OMP_GT3", "OMP_GT3"]),
                "league 2 has classes, so its iPhone group OMP_GT3 needs all its cars in classes")
        refused(d, dict(CFG, ios_leagues=["OMP_V1040_TOURNAMENT_005", "OMP_MIXED_IOS", "OMP_GT3"]),
                "OMP_MIXED_IOS has class cars and cars in no class (999)")
        print("ok: classes are checked at load (names, cars, groups, iPhone group)")

        # StartMatch keeps the classes only for a room with a class car
        store = server.OmpStore(ratings=server.OmpRatings(mode="on"), **QUIET)
        server.start_match_reply(cfg, start_match([((B + 201), 9), ((B + 202), 273)]), NOW, store=store)
        assert "classes" not in store.open[store.key(7, [(B + 201), (B + 202)])]
        rows = [((B + 101), 603), ((B + 102), 336), ((B + 103), 598), ((B + 104), 333), ((B + 105), 334)]
        times = {(B + 101): 300000, (B + 103): 301000, (B + 102): 330000, (B + 104): 331000, (B + 105): 332000}
        rec, m = race(store, cfg, rows, times, NOW + 10)
        assert m["classes"] == CLASSES
        order = [(q["member"], q["position"], q["class"], q["class_position"]) for q in rec["players"]]
        assert order == [((B + 101), 1, "LMP3", 1), ((B + 103), 2, "LMP3", 2), ((B + 102), 3, "GT4", 1), ((B + 104), 4, "GT4", 2),
                         ((B + 105), 5, "GT4", 3)], order
        assert rec["classes"] == ["LMP3", "GT4"] and rec["multiclass"] is True
        assert not rec.get("ranked") and all(q["rating_after"] is None for q in rec["players"]), rec
        print("ok: settle gives class and class position, keeps the overall order, never rates multiclass")

        one, _m = race(store, cfg, [((B + 111), 336), ((B + 112), 333)], {(B + 111): 330000, (B + 112): 331000}, NOW + 20)
        assert one["classes"] == ["LMP3", "GT4"] and "multiclass" not in one, one
        assert [q["class_position"] for q in one["players"]] == [1, 2]
        assert one.get("ranked") is True, "one class only: rated as before"
        plain, _m = race(store, cfg, [((B + 201), 9), ((B + 202), 273)], {(B + 201): 330000, (B + 202): 331000}, NOW + 30)
        assert "classes" not in plain and all("class" not in q for q in plain["players"])
        print("ok: a one-class room is not multiclass (rated); a room of unclassed cars is unchanged")

        # Top 10: wins / podiums per class
        top = store.top()
        wins = dict(top["wins"])
        assert wins.get((B + 101)) == 1 and wins.get((B + 102)) == 1 and (B + 103) not in wins, wins
        assert dict(top["podiums"]).get((B + 105)) == 1, top["podiums"]
        print("ok: Top 10 counts a win and podiums per class in a multiclass race")

        # public API
        tm = server.Times(os.path.join(d, "t.json"), None, "PRR", False, server_key=b"k" * 32,
                          members_path=os.path.join(d, "m.json"))
        hidden = server.HiddenList(None)

        def api(what, q=None):
            return server.public_answer(what, q or {}, tm, store, hidden, {}, {})
        st, body, _ = api("match/" + str(rec["id"]))
        assert st == 200 and body["multiclass"] is True and body["classes"] == ["LMP3", "GT4"], body
        p3 = body["players"][2]
        assert (p3["class"], p3["class_position"], p3["class_starters"]) == ("GT4", 1, 3), p3
        st, body, _ = api("match/" + str(plain["id"]))
        assert "multiclass" not in body and all("class" not in p for p in body["players"]), body
        st, body, _ = api("matches")
        row = next(r for r in body["matches"] if r["id"] == rec["id"])
        assert [(c["class"], c["time_ms"]) for c in row["class_winners"]] == [("LMP3", 300000), ("GT4", 330000)], row
        assert all("class_winners" not in r for r in body["matches"] if r["id"] != rec["id"])
        mine = server.my_matches((B + 104), "player-key-1234", {}, tm, store, {}, {})
        r104 = next(r for r in mine["matches"] if r["id"] == rec["id"])
        assert (r104["position"], r104["class"], r104["class_position"], r104["class_starters"]) == (4, "GT4", 2, 3)
        print("ok: public race list, race and my races carry the class fields of a multiclass race")

        # --omp-classes
        path = os.path.join(d, "data", "rr3-omp-classes.json")
        logs = []
        f = server.OmpClassesFile(path, logs.append)
        assert f.update(cfg, NOW) is True and f.update(cfg, NOW + 60) is False
        data = json.load(open(path))
        start = server.omp_event_start(cfg, NOW)
        assert data["version"] == 1 and [w["from"] for w in data["windows"]] == [start, start + 604800], data
        w = data["windows"][0]
        assert w["classes"] == ["LMP3", "GT4"] and w["cars"]["603"] == 1 and w["cars"]["335"] == 2, w
        assert not os.path.exists(path + ".tmp") and oct(os.stat(path).st_mode & 0o777) == "0o644"
        assert server.omp_classes_file(per, NOW)["windows"] == [
            x for x in server.omp_classes_file(per, NOW)["windows"] if x["classes"] == ["LMP3", "GT4"]]
        assert len(server.omp_classes_file(per, NOW)["windows"]) == 1, "one of the two windows has classes"
        assert server.OmpClassesFile(None).update(cfg, NOW) is False
        print("ok: --omp-classes holds the windows with classes, written once per change")
    print("all checks passed")


if __name__ == "__main__":
    main()
