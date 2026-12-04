#!/usr/bin/env python3
"""Checks the OMP race replays of tools/rr3_cc_server.py v5.99 (issue
#691) with made-up data (no game, no network). The race file is written
by rr3_mp_server.py v0.33's own Replays class, so the two servers'
formats are checked against each other.
- /prr/api/replays (public, no cookie): newest first, id, date, time, the
  settled race's id, track and laps (matched by member ids and the launch
  time), player names by the public rules ("Player" without a site name,
  "Guest" without a member id); no member ids; offset/limit paging;
- /prr/api/replay/<id>: players with car, position, status and time from
  the settled race; per slot columns t (ms after the launch, from the
  phone's clock, sorted), x, y (dm), h, v (km/h), n, f; lap lines,
  finishes (own slot only), leaves; an outline from the shortest full lap;
  max-age=300; an unknown id 404; a malformed id is not public (401);
- every public race head (match/<id>, matches) carries "replay": the id;
  a race without a replay null;
- a file MP's retention deleted leaves the list at the next scan; a broken
  file is skipped and counted; --replays off answers 404.
- v7.05 (#1413 F6): with start() (the background scans) refresh() reads
  nothing; a scan reads the files without the server lock and only puts
  its result in place under it; until then a race has "replay": null.
  --replays-cache: a new index loads the summaries from the file and
  reads only new or changed files; a deleted file leaves it; another
  folder's or a broken cache file is ignored (every file read again).

Usage: python3 tools/tests/rr3_cc_replays_test.py
"""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_mp_server as mp  # noqa: E402

T0 = 1_800_000_000
NONE = server.OMP_LAPS_NONE
A, B = 7340001, 7340002


def start(week, rows, slot=0):
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, len(rows)) + b"".join(
        struct.pack("<2I", v, c) for v, c in rows)


def finished(week, results, slot=0):
    rows = b"".join(struct.pack("<4I", *r) for r in results)
    return (struct.pack("<8I", 7469, 0, 0, week, 0, 1, slot, 483) + struct.pack("<4f", 1, 2, 3, 4)
            + struct.pack("<I", len(results)) + rows + struct.pack("<2I", 0, 0))


def pos(x, y, node, clk, vx=2560, vy=0, hd=-6, fl=2):
    return struct.pack("<iihhhhhhhBQ", x, y, node, vx, vy, hd, 0, 0, 0, fl, clk)


def main():
    d = tempfile.mkdtemp()
    folder = os.path.join(d, "replays")
    log = []
    cfg = {"races": [{"track": 24, "laps": 2, "name": "Brands Hatch (bh)"}] * 3, "seconds": 604800, "period": 300}
    names = server.track_names(cfg)
    store = server.OmpStore(None, None, b"k" * 32, log=log.append)
    guest = server.GUEST_VALUE + 1
    server.start_match_reply(cfg, start(7, [(A, 201), (B, 202), (guest, 203)]), T0, store=store, member=A)
    server.finished_match_reply(cfg, finished(7, [(A, 1, 130000, 0), (B, 1, 140000, 0), (guest, 0, NONE, 0)]),
                                T0 + 200, store=store, member=A)
    server.finished_match_reply(cfg, finished(7, [(A, 1, 130000, 0), (B, 1, 140000, 0), (guest, 0, NONE, 0)],
                                              slot=1), T0 + 201, store=store, member=B)
    server.finished_match_reply(cfg, finished(7, [(A, 1, 130000, 0), (B, 1, 140000, 0), (guest, 0, NONE, 0)],
                                              slot=2), T0 + 202, store=store, member=None)
    rec = store.records[-1]

    # MP writes the race: launch 40 s after StartMatch; slot 0 drives two laps of 10 nodes (+3)
    launch = (T0 + 40) * 1000
    with contextlib.redirect_stdout(io.StringIO()):
        rep = mp.Replays(folder)
        room = mp.Room(3, 1001, 1)
        rid = rep.start(room, [("Ann", 483, A), ("Bob", 484, B), ("Gus", 485, None)], now=100.0, unix=T0 + 30)
        rep.record(room, 0xFF, mp.REPLAY_LAUNCH, b"\x01" + struct.pack("<Q", launch), now=110.0)
        clk = launch
        for i, n in enumerate(list(range(10)) + list(range(10)) + [0, 1, 2]):
            clk += 208
            rep.record(room, 0, 12, pos(1000 * n, 500 * (i // 10), n, clk), now=110.0 + i * 0.208)
        rep.record(room, 1, 12, pos(5, 6, 0, launch + 416), now=110.5)
        rep.record(room, 1, 12, pos(7, 8, 1, launch + 208), now=110.6)      # arrived out of order
        rep.record(room, 0, 54, struct.pack("<hI", 1, 2080), now=112.0)
        rep.record(room, 1, 14, struct.pack("<III", 0, 9, 9), now=113.0)    # about another slot: skipped
        rep.record(room, 0, 14, struct.pack("<III", 0, 130000, 2080), now=114.0)
        rep.record(room, 1, 15, struct.pack("<I", 1), now=114.5)
        rep.close(room, "test")
    idx = server.ReplayIndex(folder, log.append)
    server.REPLAYS[0] = idx
    friends = server.Friends(os.path.join(d, "s.json"), os.path.join(d, "f.json"))
    times = server.Times(os.path.join(d, "t.json"), None, "PRR", True, server_key=b"k" * 32,
                         members_path=os.path.join(d, "m.json"))

    def get(path, query=None):
        return server.web_answer("GET", path, query or {}, {}, b"", "9.9.9.9", times, friends, T0 + 300,
                                 store=store, track_names=names, car_names={483: "Car A"})

    # the list
    st, hdr, data, info = get("/prr/api/replays")
    assert st == 200 and hdr["Cache-Control"] == "max-age=30", (st, hdr)
    assert len(data["replays"]) == 1 and data["next"] is None, data
    row = data["replays"][0]
    assert row["id"] == rid and row["match"] == rec["id"] and row["track"] == 24, row
    assert row["track_name"] == "Brands Hatch" and row["laps"] == rec["laps"] and row["date"] == "2027-01-15", row
    assert row["players"] == ["Player", "Player", "Guest"], row
    assert str(A) not in json.dumps(data) and str(B) not in json.dumps(data)

    # one replay
    st, hdr, r, info = get(f"/prr/api/replay/{rid}")
    assert st == 200 and hdr["Cache-Control"] == "max-age=300", (st, hdr, info)
    assert r["match"] == rec["id"] and r["track_name"] == "Brands Hatch", r
    p0, p1, p2 = r["players"]
    assert (p0["slot"], p0["name"], p0["car"], p0["car_name"], p0["status"], p0["time_ms"]) == (
        0, "Player", 483, "Car A", "finished", 130000), p0
    assert p1["status"] == "finished" and p1["time_ms"] == 140000 and p2["name"] == "Guest" and "position" not in p2, (p1, p2)
    s0, s1 = r["slots"]["0"], r["slots"]["1"]
    assert s0["t"][0] == 208 and len(s0["t"]) == 23 and s0["x"][:3] == [0, 39, 78], s0["x"][:3]   # 1000/25.6
    assert s0["v"][0] == 36 and s0["h"][0] == -6 and s0["f"][0] == 2 and s0["n"][:3] == [0, 1, 2], s0
    assert s1["t"] == [208, 416] and s1["x"] == [0, 0], s1                    # sorted by the phone's clock
    assert [x["slot"] for x in r["lap_lines"]] == [0] and r["lap_lines"][0]["best_ms"] == 2080
    assert len(r["finish"]) == 1 and r["finish"][0]["race_ms"] == 130000, r["finish"]
    assert r["left"] == [{"slot": 1, "t": r["left"][0]["t"]}], r["left"]
    assert len(r["outline"]) == 11 and r["outline"][0] == [0, 20], r["outline"]   # the full lap 2: nodes 0..9, 0
    assert str(A) not in json.dumps(r)

    # race heads carry the replay id
    st, _h, m, _i = get(f"/prr/api/match/{rec['id']}")
    assert st == 200 and m["replay"] == rid, m
    st, _h, ms, _i = get("/prr/api/matches")
    assert ms["matches"][0]["replay"] == rid, ms

    # unknown id 404; malformed id is not a public path; paging
    assert get("/prr/api/replay/20270115-000000-99")[0] == 404
    assert get("/prr/api/replay/../../etc")[0] == 401
    assert get("/prr/api/replays", {"offset": ["1"]})[2]["replays"] == []

    # a broken file is skipped; a deleted one leaves the list at the next scan
    day = os.path.dirname(idx.entries[rid]["path"])
    with open(os.path.join(day, "bad.rpl.gz"), "wb") as f:
        f.write(b"not gzip")
    idx.scan_at = 0
    assert len(get("/prr/api/replays")[2]["replays"]) == 1 and idx.bad == 1, idx.bad
    os.remove(idx.entries[rid]["path"])
    idx.scan_at = 0
    assert get("/prr/api/replays")[2]["replays"] == []
    assert get(f"/prr/api/match/{rec['id']}")[2]["replay"] is None

    # v7.05 (#1413 F6): background scans and the cache file
    import threading
    with open(os.path.join(day, "bad.rpl.gz"), "wb") as f:
        f.write(b"not gzip")
    with contextlib.redirect_stdout(io.StringIO()):
        room2 = mp.Room(4, 1001, 1)
        rid2 = rep.start(room2, [("Ann", 483, A), ("Bob", 484, B)], now=200.0, unix=T0 + 30)
        rep.record(room2, 0xFF, mp.REPLAY_LAUNCH, b"\x01" + struct.pack("<Q", launch), now=210.0)
        rep.close(room2, "test")
    cache = os.path.join(d, "replays-index.json")
    lk = server.TimedLock()
    reads = []

    def counted(ix):
        real = ix.summary

        def summary(path):
            assert not lk.locked(), "a replay file read under the server lock"
            reads.append(path)
            return real(path)
        ix.summary = summary
        return ix

    bg = counted(server.ReplayIndex(folder, log.append, cache_path=cache))
    bg.background = True                            # as start() sets it, without the thread
    server.REPLAYS[0] = bg
    bg.refresh()
    assert reads == [] and bg.entries == {}, reads  # a request never scans
    assert get(f"/prr/api/match/{rec['id']}")[2]["replay"] is None      # not ready yet: null
    real_apply = bg.apply

    def apply(*a):
        assert lk.locked(), "a scan put in place without the server lock"
        return real_apply(*a)
    bg.apply = apply
    bg.scan_once(lk, now=T0)
    assert len(reads) == 2 and set(bg.entries) == {rid2} and bg.ready, (reads, bg.entries)
    assert get(f"/prr/api/match/{rec['id']}")[2]["replay"] == rid2
    assert os.path.exists(cache) and not bg.cache_dirty
    with open(cache) as f:
        assert len(json.load(f)["files"]) == 2              # the broken file is remembered too

    # a restart: everything from the cache, nothing read
    reads.clear()
    again = counted(server.ReplayIndex(folder, log.append, cache_path=cache))
    assert set(again.entries) == {rid2} and again.by_members == {(A, B): [again.entries[rid2]]}, again.entries
    again.scan_once(lk, now=T0 + 1)
    assert reads == [], reads
    # a changed file is read again; a deleted one leaves the index and the cache
    path2 = again.entries[rid2]["path"]
    st = os.stat(path2)
    os.utime(path2, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    again.scan_once(lk, now=T0 + 2)
    assert reads == [path2], reads
    os.remove(os.path.join(day, "bad.rpl.gz"))
    os.remove(path2)
    again.scan_once(lk, now=T0 + 3 + server.REPLAY_CACHE_WRITE_S)
    assert again.entries == {} and again.by_members == {}
    with open(cache) as f:
        assert json.load(f)["files"] == {}
    # the thread itself
    t = again.start(lk, every=3600)
    assert t is not None and again.background and t.name == "replay-scan"
    # another folder's cache file, or a broken one, is ignored
    other = os.path.join(d, "other")
    os.makedirs(other)
    assert server.ReplayIndex(other, log.append, cache_path=cache).entries == {}
    assert any("is not this folder's" in x for x in log), log[-3:]
    with open(cache, "w") as f:
        f.write("{")
    assert server.ReplayIndex(folder, log.append, cache_path=cache).entries == {}
    assert any("not read" in x for x in log), log[-3:]
    assert threading.active_count() >= 2

    # --replays off
    server.REPLAYS[0] = server.ReplayIndex(None)
    assert get("/prr/api/replays")[0] == 404
    assert get(f"/prr/api/match/{rec['id']}")[2]["replay"] is None
    print("rr3_cc_replays_test: all checks passed")


if __name__ == "__main__":
    main()
