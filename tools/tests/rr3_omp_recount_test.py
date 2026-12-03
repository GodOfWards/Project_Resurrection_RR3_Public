#!/usr/bin/env python3
"""Checks tools/rr3_omp_recount.py v1.0 (issue #1198) with made-up data
(no game, no network). The cc.log lines are made by rr3_cc_server itself
(start_match_reply / finished_match_reply with an MP "isolated" room, as
CC v5.98-v6.71 logged a league B / C race), the mp.log lines by
rr3_mp_server's own lock message:
- a detached room whose members MP locked with an OMP league event
  (8003) is rebuilt: one record per room (every phone's StartMatch and
  repeated FinishedMatch reports counted once), its track and laps, the
  finishers by time, "recount": 1198, week null, car null, not rated;
  races_finished goes up for its members;
- a detached room MP locked with a selector-p2p@v2 leftover (5005), a
  "Race Selector P2P room (MP)" race and a room before --since are
  skipped; lines glued together (#1149) and gzipped logs are read;
- ids already in --results are not given out again; --results is never
  written; the dry run writes nothing, --write OUT writes the records as
  JSON lines and refuses an existing OUT; --mp-log takes one file per
  flag, so logs after it stay positional; without --mp-log or
  --no-mp-check it stops; --no-mp-check also takes the 5005 room.

Usage: python3 tools/tests/rr3_omp_recount_test.py
"""
import contextlib
import gzip
import io
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_omp_recount as rc  # noqa: E402

NOW = 1795600000
CFG = {"week": 7, "seconds": 604800, "cars": "OMP_GT4", "period": 300,
       "races": [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]}


def start_match(members, week=7):
    rows = b"".join(struct.pack("<2I", m, 483) for m in members)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, 0, len(members)) + rows + bytes(24)


def finished(members, slot, times, week=7):
    rows = b"".join(struct.pack("<4I", m, 1 if t else 0, t or server.OMP_NO_TIME, 0) for m, t in zip(members, times))
    return (struct.pack("<6I", 0, 0, 0, week, 0, 0) + struct.pack("<I", slot) + struct.pack("<I4f", 483, 0, 0, 0, 0)
            + struct.pack("<I", len(members)) + rows)


def mp_line(event, members):
    return (f"[----] OMP selector room (event {event}, not a v2 selector event) locked with {len(members)} "
            f"player(s), members {', '.join(map(str, members))}\n")


def race(sel_path, members, t, times, event=5005):
    """cc.log text of one detached race as CC v6.71 logged it: every
    phone's StartMatch, then each phone's FinishedMatch twice."""
    with open(sel_path, "w") as f:
        json.dump({f"{t}-1": {"members": members, "track": None, "laps": None, "event": event,
                              "created": t, "isolated": True}}, f)
    out = []
    for m in members:
        _r, info = server.start_match_reply(CFG, start_match(members), t, member=m)
        assert "detached room (MP, not an OMP event)" in info, info
        out.append(f"[x.x.x.x] member {m}: request 10626 ({info}) -> ANSWER\n")
    for _rep in range(2):
        for slot, m in enumerate(members):
            _r, info = server.finished_match_reply(CFG, finished(members, slot, times), t + 150, member=m)
            assert "Race Selector room, its StartMatch" in info, info
            out.append(f"[x.x.x.x] member {m}: request 10532 ({info}) -> ANSWER\n")
    return out


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc.main(argv)
    return buf.getvalue()


def main():
    old = server.OMP_SELECTOR[0], server.OMP_STORE[0], server.SELECTOR_MATCHES[0]
    with tempfile.TemporaryDirectory() as d:
        sel = os.path.join(d, "sel.json")
        try:
            server.OMP_SELECTOR[0] = server.OmpSelectorRooms(sel)
            server.OMP_STORE[0] = server.OmpStore(log=lambda *_: None)
            server.SELECTOR_MATCHES[0] = server.SelectorMatches()
            a = race(sel, [3001, 3002], NOW, [91000, 92500])                 # league C room (MP: 8003)
            b = race(sel, [3001, 3002, 3003], NOW + 600, [90000, None, 95000])   # 3 players, one left
            c = race(sel, [4001, 4002], NOW + 1200, [93000, 94000])          # selector v2 leftover (MP: 5005)
            e = race(sel, [5001, 5002], NOW - 86400, [93000, 94000])         # before --since
            # a real Race Selector P2P room: logged differently, never recounted
            v2 = -1000 - 4096 * 59 - 16 * 5
            with open(sel, "w") as f:
                json.dump({f"{NOW}-9": {"members": [6001, 6002], "track": 59, "laps": 5, "event": v2,
                                        "created": NOW + 1800}}, f)
            p = []
            for m in (6001, 6002):
                _r, info = server.start_match_reply(CFG, start_match([6001, 6002]), NOW + 1800, member=m)
                assert "Race Selector P2P room (MP)" in info, info
                p.append(f"member {m}: request 10626 ({info}) -> ANSWER\n")
            assert len(server.OMP_STORE[0].records) == 0
        finally:
            server.OMP_SELECTOR[0], server.OMP_STORE[0], server.SELECTOR_MATCHES[0] = old
        # the logs: e and a in a gzipped archive, then b (two lines glued, #1149), c and the P2P room
        arch, live, mpl = os.path.join(d, "cc.log.1.gz"), os.path.join(d, "cc.log"), os.path.join(d, "mp.log")
        with gzip.open(arch, "wt") as f:
            f.writelines(e + a)
        glued = b[0].rstrip("\n") + b[1]
        with open(live, "w") as f:
            f.writelines([glued] + b[2:] + c + p)
        with open(mpl, "w") as f:
            f.write(mp_line(8003, [5001, 5002]) + mp_line(8003, [3001, 3002]) + mp_line(8002, [3001, 3002, 3003])
                    + mp_line(5005, [4001, 4002]))
        # --results with one record whose id is a's match id, and one earlier race of 3001
        res = os.path.join(d, "results.jsonl")
        a_match = int(a[0].split("match ")[1].split(",")[0])
        with open(res, "w") as f:
            f.write(json.dumps({"id": a_match, "track": 24, "laps": 3, "started": NOW - 9999, "settled": NOW - 9000,
                                "players": [{"member": 3001, "status": "finished", "time_ms": 90000, "position": 1},
                                            {"member": 7001, "status": "finished", "time_ms": 91000,
                                             "position": 2}]}) + "\n")
        before = open(res).read()

        # without the MP check or --no-mp-check: refused
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc.main([arch, live])
            raise AssertionError("no --mp-log accepted")
        except SystemExit:
            pass

        # dry run
        out = run([arch, live, "--results", res, "--mp-log", mpl, "--since", str(NOW - 3600), "--members"])
        assert "dry run" in out and "rooms 4;" in out, out
        assert "not an OMP league event in MP's log 1, before --since 1" in out, out
        assert "rebuilt rooms 2" in out and "records 2 " in out, out
        assert "member 3001: 1 -> 3" in out and "member 3002: 0 -> 1" in out and "member 3003: 0 -> 1" in out, out
        assert "member 4001" not in out and "6001" not in out, out
        assert open(res).read() == before and not [x for x in os.listdir(d) if x.startswith("new")]

        # --mp-log is one file per flag: logs after it are still the positional logs (box run, 2026-11-28)
        out2 = run(["--results", res, "--mp-log", mpl, "--since", str(NOW - 3600), "--members", arch, live])
        assert out2 == out, out2
        # --write
        new = os.path.join(d, "new.jsonl")
        out = run([arch, live, "--results", res, "--mp-log", mpl, "--since", str(NOW - 3600), "--write", new])
        recs = [json.loads(x) for x in open(new)]
        assert len(recs) == 2 and open(res).read() == before, out
        ra, rb = recs
        a_track = int(a[0].split("track ")[1].split(",")[0])                 # the rotation's, as CC logged it
        assert ra["id"] != a_match and ra["track"] == a_track and ra["laps"] == 3 and ra["started"] == NOW, ra
        assert ra["recount"] == 1198 and ra["week"] is None and not ra.get("selector"), ra
        assert [(q["member"], q["position"], q["status"], q["time_ms"], q["car"]) for q in ra["players"]] == \
            [(3001, 1, "finished", 91000, None), (3002, 2, "finished", 92500, None)], ra["players"]
        assert all(q["rating_before"] is None and q["rating_after"] is None for q in ra["players"])
        assert ra["settled_by"] == "all" and ra["players"][0]["reports"] >= 1, ra
        assert [q["member"] for q in rb["players"]] == [3001, 3003, 3002] and rb["players"][2]["status"] != "finished"
        assert rb["started"] == NOW + 600, rb
        # a second write to the same file is refused
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc.main([arch, live, "--no-mp-check", "--write", new])
            raise AssertionError("existing OUT accepted")
        except SystemExit:
            pass
        # --no-mp-check: the 5005 room too (and the --since one without --since)
        out = run([arch, live, "--no-mp-check"])
        assert "rebuilt rooms 4" in out and "records 4 " in out, out
        # the store files CC reads are untouched; the recount's records load in CC's own store
        both = os.path.join(d, "both.jsonl")
        with open(both, "w") as f:
            f.write(before + open(new).read())
        st = server.OmpStore(None, both, log=lambda *_: None)
        assert len(st.records) == 3 and st.races_finished(3001) == 3 and st.races_finished(3003) == 1
    print("all checks passed")


if __name__ == "__main__":
    main()
