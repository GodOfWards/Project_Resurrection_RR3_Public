#!/usr/bin/env python3
"""Checks tools/rr3_member_move.py v4 on made-up server files (no game,
no network): member 900025 (new key) moved onto 1001 (old key), with the CLI
(CC stopped) and with the module (as CC v5.91 calls it).
- dry run writes nothing;
- members: the new key holds 1001, the old key is gone, "next" kept;
- best times: the faster of the two per event, under the new key;
- username of 1001 kept; the new key's secret kept, file mode 0600;
- mail box merged (one per event, latest), senders renamed;
- friends and requests renamed, no self-pairs, duplicates merged;
- ghosts: 1025_* renamed to 1001_* when faster (file too), slower dropped,
  pending uploads of both keys dropped;
- v1.1 cloud saves: 1001's versions and pin stay; 900025's versions and
  corrupt reports move into saves/1001/moved-from-900025/; 900025's pin
  dropped; site.json merged (opt-in, picks), 900025's entry gone; open slots
  and restore keys of both dropped, others kept; a dry run moves nothing;
  an existing moved-from folder stops the move before anything is written;
- v2 claims (#178): 1001 keeps its claim, 900025's is freed; with no claim
  for 1001, 900025's claim and its "taken" (name shown with a suffix) go to
  1001;
- v2 OMP: 1001's league kept (900025's dropped), or 900025's moved when 1001
  has none; open matches and invites holding 900025 or 1001 dropped, others
  kept; results (rr3-omp-results.jsonl) untouched;
- v2 refusals: FROM = TO, an unknown or already moved id (nothing written);
- v2 backup: data/member-moves/<time>-900025-1001/ holds the files as they
  were (incl. the ghost .bin files moved, replaced or deleted) and
  files.json; one row in data/rr3-member-moves.jsonl, counts only (no key);
- v2 module: merge() on in-memory data returns the same counts and file
  operations and touches no file;
- v3 race history (#638 S2): 900025's lines in rr3-race-history.jsonl become
  1001's, every other line (a bad one too) byte for byte; the dry run
  counts them and changes nothing; the backup holds the file as it was.
- v4 (#1098, #979 D6): merge() is per-store helpers (STORES); the move is
  unchanged (all of the above). merge(..., link=True) retires nothing:
  both keys stay in members with their ids and secrets; times (faster,
  and the ones only FROM had), username, claims, mail, friends, ghosts and
  league go under TO's own key and id; ghost uploads, shadowed list, pins,
  open save keys, saves folders, open OMP matches and invites and race
  history are untouched; site picks and opt-in go to TO, FROM's base stays;
  check(link=True) ignores a moved-from folder.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_member_move_test.py
"""
import json
import os
import subprocess
import sys
import tempfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rr3_member_move.py")
O, N, X = "h:old", "h:new", "h:x"
HIST = ('{"t":1,"member":900025,"event":9,"mode":13,"time_ms":500,"car":1,"f7":0,"f8":0}\n'
        'not json\n'
        '{"t":2, "member": 1001, "event": 9, "mode": 13, "time_ms": 600, "car": 1, "f7": 0, "f8": 0}\n'
        '{"t":3,"member":1000,"event":9,"mode":13,"time_ms":700,"car":1,"f7":0,"f8":0}\n'
        '{"t":4,"member":900025,"event":8,"mode":5,"time_ms":800,"car":2,"f7":0,"f8":0}\n')
HIST_AFTER = HIST.replace('"member":900025', '"member":1001')     # the others byte for byte


sys.path.insert(0, os.path.dirname(TOOL))
import rr3_member_move as mm  # noqa: E402


def run(d, *extra, src="900025", dst="1001", ok=True):
    r = subprocess.run([sys.executable, TOOL, src, dst, "--data", d, "--no-running-check", *extra],
                       capture_output=True, text=True)
    assert (r.returncode == 0) == ok, (r.stdout, r.stderr)
    return r.stdout if ok else r.stderr


def module_check():
    """merge() on in-memory data: claims and leagues when TO has none, no file touched."""
    state = {"members": {"next": 1026, "members": {O: 1001, N: 900025}},
             "times": {}, "usernames": {N: "Neo (2)"},
             "claims": {"claims": {"neo": {"member": 900025, "name": "Neo", "since": "2026-11-01"},
                                   "x": {"member": 1000, "name": "X", "since": "2026-11-01"}},
                        "taken": {"900025": "Zed"}},
             "omp_leagues": {"900025": {"pick": 2}}, "omp_matches": {}, "omp_invites": {}}
    c, ops = mm.merge(state, 900025, 1001)
    assert state["claims"] == {"claims": {"neo": {"member": 1001, "name": "Neo", "since": "2026-11-01"},
                                          "x": {"member": 1000, "name": "X", "since": "2026-11-01"}},
                               "taken": {"1001": "Zed"}}, state["claims"]
    assert c["claim"] == "from moved" and state["usernames"] == {N: "Neo (2)"}
    assert state["omp_leagues"] == {"1001": {"pick": 2}} and c["league"] == "from moved"
    assert ops == [] and "save_files_moved" not in c
    assert mm.to_after(state, 1001)["username"] == "Neo (2)"
    for a, b, why in ((1001, 1001, "same"), (900025, 1001, "unknown"), (1001, 999, "unknown")):
        try:
            mm.check(state, a, b)
            raise AssertionError(f"{a}->{b} not refused")
        except mm.Refused as e:
            assert e.reason == why, e.reason


def link_check():
    """v4: merge(..., link=True), the non-retiring mode (#979 D6)."""
    state = {"members": {"next": 1026, "members": {O: 1001, N: 900025, X: 1000}},
             "times": {"1": {O: {"time_ms": 100}, N: {"time_ms": 90}}, "2": {O: {"time_ms": 50}},
                       "3": {N: {"time_ms": 70}}, "4": {O: {"time_ms": 10}, N: {"time_ms": 20}}},
             "usernames": {N: "other"},
             "claims": {"claims": {"oth": {"member": 900025, "name": "other", "since": "2026-11-01"}}, "taken": {}},
             "mail": {O: [{"event": 1, "time": 5, "sender": X}], N: [{"event": 1, "time": 7, "sender": X},
                                                                     {"event": 2, "time": 3, "sender": X}],
                      X: [{"event": 3, "time": 1, "sender": N}]},
             "friends": {"friends": [[N, O, 1], [N, X, 2]], "requests": [[X, O, 3]]},
             "secrets": {O: "so", N: "sn"},
             "shadowed": [N],
             "ghosts": {"slots": {"k1": {"player": N, "member": 900025}},
                        "ghosts": {"900025_1": {"lap_ms": 5}, "1001_1": {"lap_ms": 9}, "900025_3": {"lap_ms": 7}}},
             "saves": {"pins": {"900025": "p.bin", "1001": "q.bin"},
                       "site": {"members": {"900025": {"optin": True, "picks": [5], "base": "b.bin"},
                                            "1001": {"picks": [4]}}},
                       "slots": {"slots": {"a": {"member": 900025}}, "restores": {"b": {"member": 1001}}}},
             "omp_leagues": {"900025": {"pick": 2}},
             "omp_matches": {"w:900025,1000": {}}, "omp_invites": {"i": {"owner": 900025, "members": [1000]}}}
    before = json.loads(json.dumps(state))
    with tempfile.TemporaryDirectory() as sd:
        os.makedirs(os.path.join(sd, "900025"))
        os.makedirs(os.path.join(sd, "1001", "moved-from-900025"))
        open(os.path.join(sd, "900025", "x.bin"), "w").close()
        hist = os.path.join(sd, "h.jsonl")
        open(hist, "w").write(HIST)
        mm.check(state, 900025, 1001, sd, link=True)          # a moved-from folder doesn't matter
        c, ops = mm.merge(state, 900025, 1001, sd, hist, link=True)
        assert open(hist).read() == HIST and os.listdir(os.path.join(sd, "900025")) == ["x.bin"]
    assert c["mode"] == "link"
    assert state["members"] == before["members"]                            # both keys and ids kept
    assert state["secrets"] == before["secrets"] and state["shadowed"] == before["shadowed"]
    assert state["times"] == {"1": {O: {"time_ms": 90}}, "2": {O: {"time_ms": 50}},
                              "3": {O: {"time_ms": 70}}, "4": {O: {"time_ms": 10}}}, state["times"]
    assert (c["times_kept"], c["times_from_faster"], c["times_from_only"]) == (2, 1, 1)
    assert state["usernames"] == {O: "other"} and c["username"] == "other"
    assert state["claims"]["claims"]["oth"]["member"] == 1001 and c["claim"] == "from moved"
    assert state["mail"][O] == [{"event": 1, "time": 7, "sender": X}, {"event": 2, "time": 3, "sender": X}]
    assert N not in state["mail"] and state["mail"][X] == [{"event": 3, "time": 1, "sender": O}]
    assert state["friends"] == {"friends": [[O, X, 2]], "requests": []}, state["friends"]   # now friends
    assert state["ghosts"] == {"slots": {"k1": {"player": N, "member": 900025}},
                               "ghosts": {"1001_1": {"lap_ms": 5}, "1001_3": {"lap_ms": 7}}}
    assert "ghost_uploads_dropped" not in c
    assert state["saves"]["pins"] == before["saves"]["pins"] and state["saves"]["slots"] == before["saves"]["slots"]
    assert state["saves"]["site"]["members"] == {"900025": {"optin": True, "base": "b.bin"},
                                                 "1001": {"optin": True, "picks": [4, 5]}}
    assert state["omp_leagues"] == {"1001": {"pick": 2}} and c["league"] == "from moved"
    assert state["omp_matches"] == before["omp_matches"] and state["omp_invites"] == before["omp_invites"]
    assert ("secret" not in c and "shadowed" not in c and "history_moved" not in c
            and "omp_matches_dropped" not in c and "save_files_moved" not in c)
    assert ops == [("move", "ghosts", "900025_1.bin", "1001_1.bin"), ("move", "ghosts", "900025_3.bin", "1001_3.bin")]
    lines = mm.describe(c)
    assert lines[0] == "members: 900025 and 1001 both kept (link); shared data under 1001", lines
    assert lines[1].endswith(", 1 only 900025 had") and any("versions, pin and keys kept" in x for x in lines), lines
    assert mm.to_after(state, 1001) == {"times": 4, "ghosts": 2, "mail": 2, "friends": 1, "username": "other"}
    assert [f.__name__ for f in mm.STORES][0] == "merge_members" and len(mm.STORES) == 12


def main():
    with tempfile.TemporaryDirectory() as d:
        w = lambda p, x: json.dump(x, open(os.path.join(d, p), "w"))
        r = lambda p: json.load(open(os.path.join(d, p)))
        os.makedirs(os.path.join(d, "ghosts"))
        w("rr3-members.json", {"next": 1026, "members": {O: 1001, N: 900025, X: 1000}})
        w("rr3-leaderboard.json", {"1": {O: {"time_ms": 100}, N: {"time_ms": 90}},
                                   "2": {O: {"time_ms": 50}}, "3": {N: {"time_ms": 70}},
                                   "4": {O: {"time_ms": 10}, N: {"time_ms": 20}, X: {"time_ms": 5}}})
        w("rr3-usernames.json", {O: "Tom2", N: "other"})
        w("rr3-username-claims.json", {"claims": {"tom2": {"member": 1001, "name": "Tom2", "since": "2026-11-01"},
                                                  "other": {"member": 900025, "name": "other", "since": "2026-11-09"}},
                                       "taken": {}})
        w("rr3-omp-leagues.json", {"1001": {"pick": 1, "served": 1}, "900025": {"pick": 3}, "1000": {"pick": 0}})
        w("rr3-omp-matches.json", {"7:1000,900025": {"id": 5, "starters": [[1000, 1], [900025, 2]], "reports": {}},
                                   "7:1000,900002": {"id": 6, "starters": [[1000, 1], [900002, 2]], "reports": {}}})
        w("rr3-omp-invites.json", {"11": {"owner": 1000, "members": [1001]}, "12": {"owner": 1000, "members": [900002]},
                                   "13": {"owner": 900025, "members": [1000]}})
        open(os.path.join(d, "rr3-omp-results.jsonl"), "w").write('{"id": 1, "players": [{"member": 900025}]}\n')
        open(os.path.join(d, "rr3-race-history.jsonl"), "w").write(HIST)          # v3
        w("rr3-mail.json", {X: [{"time": 5, "event": 1, "sender": O}],
                            O: [{"time": 3, "event": 2, "sender": X}],
                            N: [{"time": 4, "event": 2, "sender": X}]})
        w("rr3-friends.json", {"friends": [[O, X, 1], [N, X, 2]], "requests": [[N, O, 3], [O, "h:y", 4]]})
        w("rr3-secrets.json", {O: "a", N: "b", X: "c"})
        w("rr3-shadowed.json", [O])
        w("ghosts/index.json", {"slots": {"u1": {"player": N}, "u2": {"player": X}},
                                "ghosts": {"900025_1": {"lap_ms": 5}, "1001_1": {"lap_ms": 9},
                                           "900025_3": {"lap_ms": 7}, "900025_4": {"lap_ms": 99},
                                           "1001_4": {"lap_ms": 1}}})
        for f in ("900025_1", "1001_1", "900025_3", "900025_4", "1001_4", "upload_u1", "upload_u2"):
            open(os.path.join(d, "ghosts", f + ".bin"), "w").write(f)
        sv = os.path.join(d, "saves")
        for mem, names in (("1001", ["20261101T000000000000Z-" + "a" * 32 + ".bin"]),
                           ("900025", ["20261109T000000000000Z-" + "b" * 32 + ".bin",
                                     "20261109T010000000000Z-" + "c" * 32 + ".bin",
                                     "corrupt/20261109T020000000000Z-" + "d" * 32 + ".bin"])):
            for n in names:
                os.makedirs(os.path.dirname(os.path.join(sv, mem, n)), exist_ok=True)
                open(os.path.join(sv, mem, n), "w").write(n)
        w("saves/pins.json", {"1001": "20261101T000000000000Z-" + "a" * 32 + ".bin",
                              "900025": "20261109T000000000000Z-" + "b" * 32 + ".bin"})
        w("saves/site.json", {"members": {"900025": {"optin": True, "picks": [5.0], "base": "x.bin",
                                                   "on_preset": True, "presets": {"y.bin": "full"}},
                                          "1000": {"optin": True}}})
        w("saves/slots.json", {"slots": {"s1": {"member": 900025}, "s2": {"member": 1000}},
                               "restores": {"r1": {"member": 1001}, "r2": {"member": 1000}}})
        before = {p: open(os.path.join(d, p)).read() for p in ("rr3-members.json", "ghosts/index.json",
                                                               "saves/pins.json", "saves/site.json",
                                                               "rr3-race-history.jsonl")}

        out = run(d)
        assert "DRY RUN" in out and "nothing written" in out and "3 file(s) of 900025 into" in out, out
        assert "username claim: to kept" in out and "omp league: to kept, from dropped" in out, out
        assert "omp open matches: 1 dropped" in out and "omp invites: 2 dropped" in out, out
        assert "race history: 2 line(s) of 900025 now 1001" in out, out                 # v3
        assert not os.path.exists(os.path.join(d, "member-moves"))
        for p, s in before.items():
            assert open(os.path.join(d, p)).read() == s, f"dry run changed {p}"
        assert os.path.isdir(os.path.join(sv, "900025"))

        os.makedirs(os.path.join(sv, "1001", "moved-from-900025"))      # in the way: refused, nothing written
        assert "already exists" in run(d, "--apply", ok=False)
        assert open(os.path.join(d, "rr3-members.json")).read() == before["rr3-members.json"]
        os.rmdir(os.path.join(sv, "1001", "moved-from-900025"))
        assert "same" in run(d, "--apply", dst="900025", ok=False)
        assert "not found" in run(d, "--apply", src="1999", ok=False)
        assert not os.path.exists(os.path.join(d, "member-moves"))
        snap = {p: open(os.path.join(d, p)).read() for p in ("rr3-leaderboard.json", "rr3-username-claims.json",
                                                             "rr3-omp-invites.json", "saves/site.json")}

        run(d, "--apply")
        m = r("rr3-members.json")
        assert m == {"next": 1026, "members": {N: 1001, X: 1000}}, m
        t = r("rr3-leaderboard.json")
        assert {e: v[N]["time_ms"] for e, v in t.items()} == {"1": 90, "2": 50, "3": 70, "4": 10}, t
        assert all(O not in v for v in t.values()) and t["4"][X]["time_ms"] == 5
        assert r("rr3-usernames.json") == {N: "Tom2"}
        assert r("rr3-secrets.json") == {N: "b", X: "c"}
        assert oct(os.stat(os.path.join(d, "rr3-secrets.json")).st_mode & 0o777) == "0o600"
        mail = r("rr3-mail.json")
        assert mail[N] == [{"time": 4, "event": 2, "sender": X}], mail
        assert mail[X][0]["sender"] == N and O not in mail
        fr = r("rr3-friends.json")
        assert fr["friends"] == [[N, X, 1]], fr
        assert fr["requests"] == [[N, "h:y", 4]], fr
        assert r("rr3-shadowed.json") == [N]
        g = r("ghosts/index.json")
        assert g["slots"] == {"u2": {"player": X}}, g
        assert g["ghosts"] == {"1001_1": {"lap_ms": 5}, "1001_3": {"lap_ms": 7}, "1001_4": {"lap_ms": 1}}, g
        files = sorted(os.listdir(os.path.join(d, "ghosts")))
        assert files == ["1001_1.bin", "1001_3.bin", "1001_4.bin", "index.json", "upload_u2.bin"], files
        assert open(os.path.join(d, "ghosts", "1001_1.bin")).read() == "900025_1"
        assert open(os.path.join(d, "ghosts", "1001_4.bin")).read() == "1001_4"
        # cloud saves (v1.1)
        assert not os.path.exists(os.path.join(sv, "900025"))
        assert os.listdir(os.path.join(sv, "1001")) and sorted(os.listdir(os.path.join(sv, "1001"))) == \
            sorted(["20261101T000000000000Z-" + "a" * 32 + ".bin", "moved-from-900025"])
        mv = os.path.join(sv, "1001", "moved-from-900025")
        assert sorted(os.listdir(mv)) == ["20261109T000000000000Z-" + "b" * 32 + ".bin",
                                          "20261109T010000000000Z-" + "c" * 32 + ".bin", "corrupt"]
        assert os.listdir(os.path.join(mv, "corrupt")) == ["20261109T020000000000Z-" + "d" * 32 + ".bin"]
        assert r("saves/pins.json") == {"1001": "20261101T000000000000Z-" + "a" * 32 + ".bin"}
        assert r("saves/site.json") == {"members": {"1000": {"optin": True},
                                                    "1001": {"optin": True, "picks": [5.0]}}}
        assert r("saves/slots.json") == {"slots": {"s2": {"member": 1000}}, "restores": {"r2": {"member": 1000}}}
        # v2: claims, OMP
        assert r("rr3-username-claims.json") == {"claims": {"tom2": {"member": 1001, "name": "Tom2",
                                                                     "since": "2026-11-01"}}, "taken": {}}
        assert r("rr3-omp-leagues.json") == {"1001": {"pick": 1, "served": 1}, "1000": {"pick": 0}}
        assert list(r("rr3-omp-matches.json")) == ["7:1000,900002"]
        assert r("rr3-omp-invites.json") == {"12": {"owner": 1000, "members": [900002]}}
        assert oct(os.stat(os.path.join(d, "rr3-omp-invites.json")).st_mode & 0o777) == "0o600"
        assert open(os.path.join(d, "rr3-omp-results.jsonl")).read() == '{"id": 1, "players": [{"member": 900025}]}\n'
        assert open(os.path.join(d, "rr3-race-history.jsonl")).read() == HIST_AFTER    # v3
        # v2: backup and log
        bk = os.listdir(os.path.join(d, "member-moves"))
        assert len(bk) == 1 and bk[0].endswith("-900025-1001"), bk
        b = os.path.join(d, "member-moves", bk[0])
        for p, s0 in snap.items():
            assert open(os.path.join(b, p)).read() == s0, p
        assert open(os.path.join(b, "rr3-members.json")).read() == before["rr3-members.json"]
        assert open(os.path.join(b, "rr3-race-history.jsonl")).read() == HIST          # v3
        assert sorted(os.listdir(os.path.join(b, "ghosts"))) == [
            "1001_1.bin", "900025_1.bin", "900025_3.bin", "900025_4.bin", "index.json", "upload_u1.bin"]
        assert open(os.path.join(b, "ghosts", "1001_1.bin")).read() == "1001_1"
        man = json.load(open(os.path.join(b, "files.json")))
        assert man["rr3-members.json"] == os.path.abspath(os.path.join(d, "rr3-members.json"))
        assert not os.path.exists(os.path.join(b, "saves", "900025")), "saves/ is renamed, not copied"
        rows = open(os.path.join(d, "rr3-member-moves.jsonl")).read().splitlines()
        assert len(rows) == 1
        row = json.loads(rows[0])
        assert row["from"] == 900025 and row["to"] == 1001 and row["how"] == "cli" and row["backup"] == b
        assert row["counts"]["times_kept"] == 2 and "h:" not in rows[0], rows[0]
        assert "not found" in run(d, ok=False), "900025 is gone after the move"
    module_check()
    link_check()
    print("rr3_member_move_test: all checks passed")


if __name__ == "__main__":
    main()
