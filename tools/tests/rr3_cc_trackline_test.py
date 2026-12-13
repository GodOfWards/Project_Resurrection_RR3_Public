#!/usr/bin/env python3
"""Checks /prr/api/trackline/<track_id> of tools/rr3_cc_server.py v7.25
(issue #1565 part 2) with made-up tables (no game, no network), plus one
run on the repo's real tables:
- TrackLines reads a track-lines.csv (rr3_track_lines.py v1 columns) and
  a track-names.csv; a track id answers its layout's "line", "left",
  "right" ([[x, y], ...] dm, nodes in order even when the file's rows are
  not), "nodes", "layout", "track"; two ids of one layout share the line;
- v7.25: the body is prebuilt JSON bytes (Content-Type application/json),
  each layout kept only as bytes (no lists left in memory);
- public: no cookie, max-age=86400, noindex; not GET 405;
- an id with no layout, a layout with no line, a layout whose nodes have
  a gap: 404 "no track line"; a non-numeric id is not public (401);
- a missing table or names file, or a broken row: no lines (every id
  404), logged, no crash; --track-lines off: no lines; the data/ copy
  falls back to the repo's table when missing;
- v7.25: the start log names the files read; a --track-lines given on
  the command line but missing is a WARNING naming it;
- the repo's tables: Sebring (202) has 736 nodes, the same values as the
  table's first row.

Usage: python3 tools/tests/rr3_cc_trackline_test.py
"""
import csv
import json
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
T0 = 1_800_000_000
HEAD = "layout,node,x,y,left_x,left_y,right_x,right_y\n"


def write(path, text):
    with open(path, "w") as f:
        f.write(text)
    return path


def main():
    with tempfile.TemporaryDirectory() as d:
        lines = write(os.path.join(d, "track-lines.csv"), HEAD +
                      "sebring-circuit,1,10,0,10,50,10,-50\n"       # rows out of order on purpose
                      "sebring-circuit,0,0,0,0,50,0,-50\n"
                      "sebring-circuit,2,20,5,20,55,20,-45\n"
                      "gappy-layout,0,1,1,1,1,1,1\n"
                      "gappy-layout,2,2,2,2,2,2,2\n")
        names = write(os.path.join(d, "track-names.csv"),
                      "track_id,layout,time,circuit,course,online,why_not\n"
                      "202,sebring-circuit,noon,Sebring,,yes,\n"
                      "203,sebring-circuit,night,Sebring,,yes,\n"
                      "9,gappy-layout,noon,Gap,,yes,\n"
                      "10,spa-circuit,noon,Spa,,yes,\n")
        log = []
        server.TRACK_LINES[0] = server.TrackLines(lines, names, log.append)
        assert any("gappy-layout: nodes not 0..1, left out" in x for x in log), log
        assert any("1 layouts (0 KB), 2 of 4 track ids have one" in x for x in log), log

        friends = server.Friends(os.path.join(d, "s.json"), os.path.join(d, "f.json"))
        times = server.Times(os.path.join(d, "t.json"), None, "PRR", True, server_key=b"k" * 32,
                             members_path=os.path.join(d, "m.json"))
        store = server.OmpStore(None, None, b"k" * 32, log=log.append)

        def get(path, method="GET"):
            st, h, b, i = server.web_answer(method, path, {}, {}, b"", "9.9.9.9", times, friends, T0,
                                            store=store, track_names={}, car_names={})
            if isinstance(b, bytes):            # v7.25: prebuilt JSON
                assert h["Content-Type"] == "application/json", h
                b = json.loads(b)
            return st, h, b, i

        lay = server.TRACK_LINES[0].layouts["sebring-circuit"]
        assert isinstance(lay, tuple) and lay[0] == 3 and isinstance(lay[1], bytes), lay
        assert isinstance(server.TRACK_LINES[0].answer(202), bytes)
        assert not hasattr(server.TRACK_LINES[0], "cache")

        st, h, body, info = get("/prr/api/trackline/202")
        assert st == 200, (st, body)
        assert h["Cache-Control"] == "max-age=86400" and h["X-Robots-Tag"] == "noindex", h
        assert body["track"] == 202 and body["layout"] == "sebring-circuit" and body["nodes"] == 3, body
        assert body["line"] == [[0, 0], [10, 0], [20, 5]], body["line"]
        assert body["left"] == [[0, 50], [10, 50], [20, 55]], body["left"]
        assert body["right"] == [[0, -50], [10, -50], [20, -45]], body["right"]
        assert "sebring-circuit, 3 nodes" in info, info
        b2 = get("/prr/api/trackline/203")[2]
        assert b2["track"] == 203 and b2["line"] == body["line"], b2
        assert get("/prr/api/trackline/202")[2]["track"] == 202       # the cache keeps no track id
        print("ok   track id -> layout line, edges, nodes in order, shared by two ids, headers; bytes body")

        for tid in ("9", "10", "999"):
            st, _h, b, _i = get("/prr/api/trackline/" + tid)
            assert st == 404 and b == {"error": "no track line"}, (tid, st, b)
        assert get("/prr/api/trackline/abc")[0] == 401
        assert get("/prr/api/trackline/1234567")[0] == 401
        assert get("/prr/api/trackline/202", "POST")[0] == 405
        print("ok   404 without a line (no layout, no file row, a node gap); bad id 401; POST 405")

        log = []
        tl = server.TrackLines(os.path.join(d, "nope.csv"), names, log.append)
        assert tl.answer(202) is None and any("not read" in x for x in log), log
        bad = write(os.path.join(d, "bad.csv"), HEAD + "sebring-circuit,0,x,0,0,0,0,0\n")
        log = []
        tl = server.TrackLines(bad, names, log.append)
        assert tl.answer(202) is None and any("ValueError" in x for x in log), log
        log = []
        tl = server.TrackLines(lines, os.path.join(d, "nope.csv"), log.append)
        assert tl.answer(202) is None and any("not read" in x for x in log), log
        assert server.TrackLines().answer(202) is None
        print("ok   a missing or broken file: no lines, logged")

        log = []
        a = types.SimpleNamespace(track_lines="off", clubs_track_names=names)
        assert server.track_lines_from_args(a, log.append).answer(202) is None
        assert log == ["track lines: off (--track-lines off)"], log
        log = []
        a = types.SimpleNamespace(track_lines=lines, clubs_track_names=names)
        assert json.loads(server.track_lines_from_args(a, log.append).answer(202))["nodes"] == 3
        assert log[0] == f"track lines: reading {lines}; track ids from {names}", log
        repo_lines = os.path.join(REPO, "tables", "track-lines.csv")
        repo_names = os.path.join(REPO, "tables", "track-names.csv")
        log = []
        given = os.path.join(d, "missing", "track-lines.csv")
        a = types.SimpleNamespace(track_lines=given,
                                  clubs_track_names=os.path.join(d, "missing", "track-names.csv"))
        real = server.track_lines_from_args(a, log.append)        # the repo's tables
        assert log[0].startswith(f"track lines: reading {repo_lines} (WARNING: --track-lines {given} "
                                 "given but missing; the repo's table instead); track ids from "
                                 f"{repo_names} (WARNING: --clubs-track-names"), log
        here = os.path.dirname(os.path.abspath(server.__file__))
        default = os.path.join(here, "data", "track-lines.csv")
        if not os.path.exists(default):         # the default data/ copy missing: no warning
            log = []
            a = types.SimpleNamespace(track_lines=default, clubs_track_names=names)
            server.track_lines_from_args(a, log.append)
            assert log[0] == f"track lines: reading {repo_lines} ({default} missing: the repo's table); " \
                             f"track ids from {names}", log
        print("ok   --track-lines off; a missing data/ copy falls back to the repo's tables; "
              "the log names the files, a given-but-missing file is a WARNING")

    seb = json.loads(real.answer(202))
    with open(os.path.join(REPO, "tables", "track-lines.csv"), newline="") as f:
        first = next(r for r in csv.DictReader(f) if r["layout"] == "sebring-circuit")
    assert seb["layout"] == "sebring-circuit" and seb["nodes"] == 736, (seb["layout"], seb["nodes"])
    assert seb["line"][0] == [int(first["x"]), int(first["y"])], seb["line"][0]
    assert seb["left"][0] == [int(first["left_x"]), int(first["left_y"])]
    assert seb["right"][0] == [int(first["right_x"]), int(first["right_y"])]
    size = sum(len(b) for _n, b in real.layouts.values())
    assert size < 2_500_000, size
    print(f"ok   repo tables: {len(real.layouts)} layouts ({size // 1024} KB as JSON), {len(real.ids)} track ids; "
          "Sebring 202 has 736 nodes")
    print("\nall ok")


if __name__ == "__main__":
    main()
