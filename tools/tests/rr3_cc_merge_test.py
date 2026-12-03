#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.75 (#1212): two leagues' rooms joined into
one multiclass race (each league its own class).
- schedule: an event's "merge" ([[a, b]]) is checked: two different
  leagues 1-3, a league in one pair, `leagues` with different groups,
  `classes`, equal `league_races` for the pair; with car groups, each
  paired league's cars (and its iPhone group's) in one class and the two
  leagues in different classes; "merge_contact" true / false;
- --omp-classes: the window carries "merge" for rr3_mp_server.py;
- StartMatch: starters from both leagues of a pair = a joined room: the
  pair's shared race, each asker's own pay league, contact by the build
  rule (off with merge_contact false), "merge" kept in the match; a room
  of one league is unchanged;
- FinishedMatch reply: every player keeps a row, places 1..n each once;
  the asking phone's own class first (finished, then still racing), then
  the other class; a one-league room keeps the overall order;
- settle: a class's 5 min count from that class's first finished row (the
  room waits for the last class; a class with no finisher waits for the
  cap); the record has "merge"; each class is rated as its own race; with
  contact nothing is rated.

Usage: python3 tools/tests/rr3_cc_merge_test.py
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
SHARED = [{"name": "Sebring", "track": 202, "laps": 3}, {"name": "Spa", "track": 26, "laps": 3},
          {"name": "Nurburgring GP", "track": 72, "laps": 3}]
OTHER = [{"name": "Yas Marina", "track": 139, "laps": 3}, {"name": "Interlagos", "track": 199, "laps": 3},
         {"name": "Suzuka", "track": 38, "laps": 3}]
LMP3, GT4, F1 = [603, 598], [336, 333, 334, 337, 335], [396, 397]
CLASSES = [{"name": "LMP3", "cars": LMP3 + [323]}, {"name": "GT4", "cars": GT4}]
GROUPS = {"PRR_LMP3": LMP3, "OMP_V800_TOURNAMENT_003": GT4, "OMP_F1": F1, "OMP_DPI": [323],
          "OMP_MIXED": [336, 603], "OMP_HALF": [336, 9]}
CFG = {"week": 7, "seconds": 604800, "period": 300, "races": SHARED,
       "leagues": ["OMP_V800_TOURNAMENT_003", "PRR_LMP3", "OMP_F1"],
       "ios_leagues": ["OMP_V800_TOURNAMENT_003", "OMP_DPI", "OMP_F1"],
       "league_races": [SHARED, SHARED, OTHER], "classes": CLASSES, "merge": [[1, 2]]}
QUIET = dict(log=lambda *_: None)
M = server.FIRST_MEMBER
C1, C2, C3, B1, B2, A1, A2 = (M + n for n in (1, 2, 3, 11, 12, 21, 22))    # league 1 (C), 2 (B), 3 (A)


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


def start_match(rows, slot=0, week=7):
    body = b"".join(struct.pack("<2I", v, c) for v, c in rows)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, len(rows)) + body + bytes(24)


def finished(results, slot, week=7):
    rows = b"".join(struct.pack("<4I", *r) for r in results)
    return (struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, 483) + struct.pack("<4f", 1, 2, 3, 4)
            + struct.pack("<I", len(results)) + rows + struct.pack("<2I", 0, 0))


def places(reply):
    """{player value: place} of a FinishedMatch reply."""
    n = struct.unpack_from("<I", reply, 32)[0]
    rows = [struct.unpack_from("<6I", reply, 36 + 24 * i) for i in range(n)]
    return {r[0]: r[1] for r in rows}


def main():
    saved = server.OMP_LEAGUES[0], dict(server.MEMBER_BUILDS), server.OMP_CONTACT_BUILD[0]
    server.OMP_LEAGUES[0] = lg = server.OmpLeagues(log=lambda *_: None)
    lg.data = {str(v): {"served": 1} for v in (C1, C2, C3)}
    lg.data.update({str(v): {"served": 2} for v in (B1, B2)})
    lg.data.update({str(v): {"served": 3} for v in (A1, A2)})
    try:
        with tempfile.TemporaryDirectory() as d:
            checks(d)
    finally:
        server.OMP_LEAGUES[0] = saved[0]
        server.MEMBER_BUILDS.clear()
        server.MEMBER_BUILDS.update(saved[1])
        server.OMP_CONTACT_BUILD[0] = saved[2]
    print("all checks passed")


def checks(d):
    cfg = load(d, CFG)
    load(d, CFG, "nogroups.json", groups=None)
    load(d, dict(CFG, merge_contact=False))
    no_lr = {k: v for k, v in CFG.items() if k != "league_races"}
    load(d, no_lr)                                          # no league_races: the event's races for all
    refused(d, dict(CFG, merge=[1, 2]), "must be two different leagues")
    refused(d, dict(CFG, merge=[[1, 1]]), "must be two different leagues")
    refused(d, dict(CFG, merge=[[1, 4]]), "must be two different leagues")
    refused(d, dict(CFG, merge=[]), "must be a list of league pairs")
    refused(d, dict(CFG, merge=[[1, 2], [2, 3]]), "a league can be in one pair only")
    refused(d, dict(CFG, merge_contact=1), "merge_contact must be true or false")
    refused(d, {k: v for k, v in CFG.items() if k != "classes"}, "merge needs classes")
    refused(d, dict({k: v for k, v in CFG.items() if k not in ("leagues", "ios_leagues")},
                    cars="OMP_V800_TOURNAMENT_003"), "merge needs leagues", groups=None)
    refused(d, dict(CFG, league_races=[SHARED, OTHER, OTHER]), "need the same league_races")
    refused(d, dict(CFG, league_races=[SHARED, None, OTHER]), "need the same league_races")
    refused(d, dict(CFG, leagues=["OMP_V800_TOURNAMENT_003", "OMP_V800_TOURNAMENT_003", "OMP_F1"],
                    ios_leagues=["OMP_V800_TOURNAMENT_003", "OMP_V800_TOURNAMENT_003", "OMP_F1"]),
            "have the same car group", groups=None)
    refused(d, dict(CFG, leagues=["OMP_V800_TOURNAMENT_003", "OMP_MIXED", "OMP_F1"],
                    classes=[{"name": "LMP3", "cars": [603, 323]}, CLASSES[1]]), "must all be in one class")
    refused(d, dict(CFG, merge=[[1, 3]], league_races=[SHARED, OTHER, SHARED]), "must all be in one class")
    refused(d, dict(CFG, classes=[{"name": "LMP3", "cars": LMP3 + [323] + GT4[:1]}, {"name": "GT4", "cars": GT4[1:]}]),
            "must all be in one class")
    refused(d, dict(CFG, leagues=["OMP_V800_TOURNAMENT_003", "OMP_DPI", "OMP_F1"],
                    classes=[{"name": "P", "cars": [323] + GT4}, {"name": "X", "cars": F1}]),
            "leagues 1 and 2 are both class P")
    print("ok: merge is checked at load (pairs, leagues, classes, races, one class per league)")

    f = server.omp_classes_file(cfg, NOW)
    assert f["windows"] and f["windows"][0]["merge"] == [[1, 2]], f
    plain = load(d, {k: v for k, v in CFG.items() if k != "merge"}, "plain.json")
    assert "merge" not in server.omp_classes_file(plain, NOW)["windows"][0]
    print("ok: --omp-classes carries the pairs for MP")

    assert server.omp_merge_pair(cfg, [C1, B1]) == [1, 2] and server.omp_merge_pair(cfg, [C1, C2]) is None
    assert server.omp_merge_pair(cfg, [C1, B1, A1]) is None and server.omp_merge_pair(plain, [C1, B1]) is None
    assert server.omp_merge_pair(cfg, [C1, B1, server.GUEST_VALUE + 1]) == [1, 2]

    # StartMatch of a joined room: LMP3 in front (MP's slot order), 2 + 2
    store = server.OmpStore(ratings=server.OmpRatings(mode="on"), **QUIET)
    rows = [(B1, 603), (B2, 598), (C1, 336), (C2, 333)]
    ids = [v for v, _c in rows]
    idx = server.omp_current_race(server.omp_event(cfg, NOW), NOW)
    server.MEMBER_BUILDS.clear()
    reply, text = server.start_match_reply(cfg, start_match(rows, 2), NOW, store=store, member=C1)
    head = struct.unpack_from("<9I", reply)
    assert head[1] == SHARED[idx]["track"] and head[2] == 3, head
    assert head[3] == 3 and head[5] == 0, head                 # C1 pays league C (lib 3); no build label: contact off
    assert "joined room of leagues 1 + 2" in text and "contact off" in text, text
    m = store.open[store.key(7, ids)]
    assert m["merge"] == [1, 2] and m["classes"] == CLASSES and "contact" not in m
    reply, _t = server.start_match_reply(cfg, start_match(rows, 0), NOW, store=store, member=B1)
    assert struct.unpack_from("<9I", reply)[3] == 2, "B1 pays league B (lib 2)"
    print("ok: StartMatch of a joined room: shared race, own pay league, merge kept")

    # contact: every phone on the contact build -> on (merge rule), off with merge_contact false
    server.OMP_CONTACT_BUILD[0] = 60
    for v in ids + [C3, A1, A2]:
        server.MEMBER_BUILDS[v] = ("b", 62)
    st2 = server.OmpStore(ratings=server.OmpRatings(mode="on"), **QUIET)
    reply, text = server.start_match_reply(cfg, start_match(rows, 0), NOW, store=st2, member=B1)
    assert struct.unpack_from("<9I", reply)[5] == 1 and "contact on" in text, text
    assert st2.open[st2.key(7, ids)].get("contact") is True
    reply, text = server.start_match_reply(dict(cfg, merge_contact=False), start_match(rows, 0), NOW,
                                           store=server.OmpStore(**QUIET), member=B1)
    assert struct.unpack_from("<9I", reply)[5] == 0, text
    reply, text = server.start_match_reply(cfg, start_match([(C1, 336), (C2, 333)], 0), NOW,
                                           store=server.OmpStore(**QUIET), member=C1)
    assert struct.unpack_from("<9I", reply)[5] == 0 and "joined room" not in text, "a one-league room: no merge contact"
    reply, text = server.start_match_reply(cfg, start_match([(A1, 396), (A2, 397)], 0), NOW,
                                           store=server.OmpStore(**QUIET), member=A1)
    assert struct.unpack_from("<9I", reply)[1] == OTHER[idx]["track"], "league 3 keeps its own races"
    print("ok: contact in a joined room follows the build rule; merge_contact false switches it off")

    # FinishedMatch replies, first store (no contact): B1 finishes first, the rest still racing
    NT = server.OMP_NO_TIME
    def rep(done):                      # rows in roster order; done = {value: ms}
        return [(v, 1, done[v], 0) if v in done else (v, 0, NT, 0) for v in ids]
    reply, text = server.finished_match_reply(cfg, finished(rep({B1: 300000}), 0), NOW + 300, store=store, member=B1)
    assert places(reply) == {B1: 1, B2: 2, C1: 3, C2: 4}, places(reply)
    assert "places by class, LMP3 first" in text, text
    # C2 is the first GT4 home (C1 still racing): 1st of GT4, the LMP3s below
    reply, text = server.finished_match_reply(cfg, finished(rep({B1: 300000, C2: 330000}), 3), NOW + 330,
                                              store=store, member=C2)
    got = places(reply)
    assert got == {C2: 1, C1: 2, B1: 3, B2: 4}, got
    assert sorted(got.values()) == [1, 2, 3, 4], "every player a row, places 1..n each once"
    assert "places by class, GT4 first" in text, text
    # B2 second of LMP3, although C2 finished before it
    reply, _t = server.finished_match_reply(cfg, finished(rep({B1: 300000, C2: 330000, B2: 340000}), 1), NOW + 340,
                                            store=store, member=B2)
    assert places(reply) == {B1: 1, B2: 2, C2: 3, C1: 4}, places(reply)
    print("ok: FinishedMatch reply: own class first, the other class below, all rows kept")

    # settle clocks: LMP3's first finish at +300, GT4's at +330 -> not at +300+300, but at +330+300
    m = store.open[store.key(7, ids)]
    assert m["class_first"] == {"LMP3": NOW + 300, "GT4": NOW + 330}, m.get("class_first")
    assert store.settle_at(m) == NOW + 330 + server.SETTLE_AFTER_S
    assert store.settle_due(NOW + 300 + server.SETTLE_AFTER_S + 1) == 0, "GT4 still has its 5 min"
    one = dict(m, class_first={"LMP3": NOW + 300})
    assert store.settle_at(one) == m["started"] + server.settle_cap(3), "a class with no finisher: the cap"
    assert store.settle_at(dict(m, merge=None)) == NOW + 300 + server.SETTLE_AFTER_S, "not joined: as before"
    # C1 finishes, everyone has reported: settled, each class rated on its own
    reply, _t = server.finished_match_reply(cfg, finished(rep({B1: 300000, C2: 330000, B2: 340000, C1: 350000}), 2),
                                            NOW + 350, store=store, member=C1)
    assert places(reply) == {C2: 1, C1: 2, B1: 3, B2: 4}, places(reply)
    rec = store.records[-1]
    assert rec["merge"] == [1, 2] and rec["multiclass"] is True and rec["ranked"] is True, rec
    by = {q["member"]: q for q in rec["players"]}
    assert [(q["class"], q["class_position"]) for q in (by[B1], by[B2], by[C2], by[C1])] == \
        [("LMP3", 1), ("LMP3", 2), ("GT4", 1), ("GT4", 2)]
    change = {v: by[v]["rating_after"] - by[v]["rating_before"] for v in ids}
    assert change[B1] == change[C2] > 0 and change[B2] == change[C1] < 0, change
    # a late reply for the settled match still puts the own class first
    reply, _t = server.finished_match_reply(cfg, finished(rep({B1: 300000, C2: 330000, B2: 340000, C1: 350000}), 2),
                                            NOW + 360, store=store, member=C1)
    assert places(reply) == {C2: 1, C1: 2, B1: 3, B2: 4}, places(reply)
    print("ok: settle: a 5 min clock per class, the record has merge, each class rated as its own race")

    # the contact room: settled, never rated
    for i, v in enumerate(ids):
        done = {B1: 300000, B2: 301000, C1: 330000, C2: 331000}
        server.finished_match_reply(cfg, finished(rep(done), i), NOW + 400, store=st2, member=v)
    rec = st2.records[-1]
    assert rec["contact"] is True and rec["merge"] == [1, 2] and not rec["ranked"], rec
    assert all(q["rating_after"] is None for q in rec["players"])
    print("ok: a joined room with contact is not rated")

    # a one-league room in a merge week: overall order, rated as before
    st3 = server.OmpStore(ratings=server.OmpRatings(mode="on"), **QUIET)
    two = [(C1, 336), (C3, 333)]
    server.MEMBER_BUILDS.clear()
    server.start_match_reply(cfg, start_match(two, 0), NOW, store=st3, member=C1)
    assert "merge" not in st3.open[st3.key(7, [C1, C3])]
    r2 = [(C1, 1, 331000, 0), (C3, 1, 330000, 0)]
    reply, text = server.finished_match_reply(cfg, finished(r2, 0), NOW + 340, store=st3, member=C1)
    assert places(reply) == {C3: 1, C1: 2} and "places by class" not in text
    server.finished_match_reply(cfg, finished(r2, 1), NOW + 341, store=st3, member=C3)
    assert st3.records[-1]["ranked"] is True and "merge" not in st3.records[-1]
    print("ok: a one-league room in a merge week is unchanged")

    # v6.85: laps per class (LMP3 4, GT4 3), so both classes race about as long
    lapped = [dict(CLASSES[0], laps=4), dict(CLASSES[1], laps=3)]
    refused(d, dict(CFG, classes=[dict(CLASSES[0], laps=21), CLASSES[1]]), "laps must be a whole number from 1 to 20")
    refused(d, dict(CFG, classes=[dict(CLASSES[0], laps="4"), CLASSES[1]]), "laps must be a whole number from 1 to 20")
    cl = load(d, dict(CFG, classes=lapped), "laps.json")
    st4 = server.OmpStore(ratings=server.OmpRatings(mode="on"), **QUIET)
    server.MEMBER_BUILDS.clear()
    rows = [(B1, 603), (B2, 598), (C1, 336), (C2, 333)]
    ids = [v for v, _c in rows]
    r_b, _t = server.start_match_reply(cl, start_match(rows, 0), NOW, store=st4, member=B1)
    r_c, _t = server.start_match_reply(cl, start_match(rows, 2), NOW, store=st4, member=C1)
    assert struct.unpack_from("<9I", r_b)[2] == 4 and struct.unpack_from("<9I", r_c)[2] == 3, "each phone its laps"
    m = st4.open[st4.key(7, ids)]
    assert m["laps"] == 3 and m["class_laps"] == {str(B1): 4, str(B2): 4}, m.get("class_laps")
    assert st4.laps_of(m, B1) == 4 and st4.laps_of(m, C1) == 3
    def rep4(done):
        return [(v, 1, done[v], 0) if v in done else (v, 0, server.OMP_NO_TIME, 0) for v in ids]
    times4 = {B1: 4 * 116000, B2: 4 * 117000, C1: 3 * 139000, C2: 3 * 140000}
    reply, _t = server.finished_match_reply(cl, finished(rep4(times4), 0), NOW + 500, store=st4, member=B1)
    assert struct.unpack_from("<9I", reply)[2] == 4 and places(reply)[B1] == 1, "the asker's own laps in the head"
    for i, v in enumerate(ids):
        server.finished_match_reply(cl, finished(rep4(times4), i), NOW + 510, store=st4, member=v)
    rec = st4.records[-1]
    by = {q["member"]: q for q in rec["players"]}
    assert rec["laps"] == 3 and by[B1]["laps"] == 4 and "laps" not in by[C1], rec["players"]
    assert all(q["status"] == "finished" for q in rec["players"]), "4-lap and 3-lap times pass the time checks"
    one = server.OmpStore(**QUIET)                      # a one-class room: no class_laps when its laps equal the race's
    server.start_match_reply(cl, start_match([(C1, 336), (C3, 333)], 0), NOW, store=one, member=C1)
    assert "class_laps" not in one.open[one.key(7, [C1, C3])]
    print("ok: laps per class: each phone gets its class's laps; settle and replies use them (v6.85)")


if __name__ == "__main__":
    main()
