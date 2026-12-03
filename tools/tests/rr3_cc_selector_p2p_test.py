#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v5.60 / v5.98 Race Selector P2P rooms
(issue #469 part 3, #689) with made-up data (no game, no network):
- OmpSelectorRooms reads rr3_mp_server.py v0.26's --selector-rooms file
  and gives (track, laps) for the members of a room locked at most
  SELECTOR_ROOM_S ago: the exact member set first, else the newest room
  holding them all; nothing for other members, old rooms, a missing or
  broken file, or bad entries; the file is read again when it changes;
- start_match_reply: two phones of a selector room get the room's track
  and laps instead of the rotation's (same match id), the log says so;
  v5.98 (#689): no OMP match is opened for them; other players get the
  rotation and an open match;
- v5.98: their FinishedMatch gets the StartMatch's match id, track and
  laps (SelectorMatches) and is not stored; after a restart (memory
  empty) the room is still found and not stored; the rotation room is
  settled and counts;
- v5.98: the same players' StartMatch more than SELECTOR_START_S after the
  lock is OMP's (stored) and drops the memory, so their FinishedMatch is
  stored too;
- v5.98: an MP v0.32 "isolated" room (event 5005) gives (None, None): the
  rotation's track, logged as a detached room, not stored;
- v6.72 (#1198): an isolated room an older MP wrote for an OMP event of
  league B / C (8003, 8002) is skipped: its StartMatch opens an OMP match
  and its FinishedMatch is stored;
- v5.98: a results file record with "selector": true is not loaded (not
  in by_id, pages, by_member), its id is not given out again, and the
  file is not rewritten.
Uses the MP side for real: the file is the one rr3_mp_server.Server
writes when a selector room locks.

Usage: python3 tools/tests/rr3_cc_selector_p2p_test.py
"""
import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_mp_server as mp  # noqa: E402

NOW = 1794160000
CFG = {"week": 7, "seconds": 604800, "cars": "OMP_GT4", "period": 300,
       "races": [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]}


def start_match(members, week=7):
    """A StartMatch request (writer 0xce70f8): 7469, 2 u32, week, u32,
    flag, local slot, n, n x (value, car)."""
    rows = b"".join(struct.pack("<2I", m, 483) for m in members)
    return struct.pack("<8I", 7469, 0, 0, week, 0, 1, 0, len(members)) + rows + bytes(24)


def finished(members, slot, week=7):
    """A FinishedMatch request (writer 0xce85dc): 2 u32, f3, week, 2 u32,
    local slot, car id + 4 floats, n, n x (value, status, ms, flag)."""
    rows = b"".join(struct.pack("<4I", m, 1, 90000 + 1000 * i, 0) for i, m in enumerate(members))
    return (struct.pack("<6I", 0, 0, 0, week, 0, 0) + struct.pack("<I", slot) + struct.pack("<I4f", 483, 0, 0, 0, 0)
            + struct.pack("<I", len(members)) + rows)


def mp_locks(path, members, track=0, laps=0, event=None):
    """rr3_mp_server (v0.26; v0.32 for a detached event) seats
    len(members) phones on the selector event and locks the room: it
    writes `path`."""
    init = lambda i: struct.pack("<BII", 0, 2, i)                                   # noqa: E731
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay           # noqa: E731
    srv = mp.Server("game", min_players=len(members), selector_path=path)
    event = -1000 - 4096 * track - 16 * laps if event is None else event
    with contextlib.redirect_stdout(io.StringIO()):
        for k, m in enumerate(members, 1):
            addr = ("10.9.0.%d" % k, k)
            srv.answer(init(0x900 + k), addr)
            srv.answer(dat(0x900 + k, 0, struct.pack("<BI", mp.MSG_MEMBER_ID, m)), addr)
            srv.answer(dat(0x900 + k, 1, struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, event)), addr)
    return srv


with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "rr3-omp-selector-rooms.json")
    R = server.OmpSelectorRooms
    assert R(None).room_for([1000, 1001], NOW) is None
    assert R(path).room_for([1000, 1001], NOW) is None                          # no file
    open(path, "w").write("{broken")
    assert R(path).room_for([1000, 1001], NOW) is None

    # --- the reader ------------------------------------------------------------------
    t = int(time.time())
    json.dump({"a": {"members": [1000, 1001], "track": 26, "laps": 5, "event": -107576, "created": t - 60},
               "b": {"members": [1000, 1001, 900002], "track": 72, "laps": 7, "event": 0, "created": t - 30},
               "c": {"members": [1000, 1001], "track": 9, "laps": 2, "event": 0, "created": t - server.SELECTOR_ROOM_S - 5},
               "d": {"members": [900003, 1004], "track": 1, "laps": 0, "event": 0, "created": t},
               "e": {"members": "900005", "track": 1, "laps": 1, "event": 0, "created": t},
               "f": [1, 2]}, open(path, "w"))
    rooms = R(path)
    assert rooms.room_for([1000, 1001], t) == (26, 5)              # exact set beats the newer bigger room
    assert rooms.room_for([1001, 900002], t) == (72, 7)              # held by the bigger room
    assert rooms.room_for([1000, 0x80000001, 0], t) == (72, 7)     # guests and 0 dropped: {1000} in both, newest
    assert rooms.room_for([900003, 1004], t) is None                 # laps 0: bad entry
    assert rooms.room_for([900005], t) is None and rooms.room_for([], t) is None
    assert rooms.room_for([900009, 1000], t) is None
    assert rooms.room_for([1000, 1001], t + server.SELECTOR_ROOM_S) is None    # too old by then
    json.dump({}, open(path, "w"))
    os.utime(path, (t + 5, t + 5))
    assert rooms.room_for([1000, 1001], t) is None                 # read again when it changes

    # --- MP writes it, CC answers StartMatch ---------------------------------------------
    os.remove(path)
    mp_locks(path, [1000, 1001], 26, 5)
    saved = list(json.load(open(path)).values())
    assert len(saved) == 1 and saved[0]["members"] == [1000, 1001], saved
    old_sel, old_store, old_mem = server.OMP_SELECTOR[0], server.OMP_STORE[0], server.SELECTOR_MATCHES[0]
    try:
        server.OMP_SELECTOR[0] = server.OmpSelectorRooms(path)
        server.OMP_STORE[0] = store = server.OmpStore()
        server.SELECTOR_MATCHES[0] = server.SelectorMatches()
        now = int(time.time())
        r1, i1 = server.start_match_reply(CFG, start_match([1000, 1001]), now, member=1000)
        r2, i2 = server.start_match_reply(CFG, start_match([1000, 1001]), now + 1, member=1001)
        f1, f2 = struct.unpack("<9I", r1), struct.unpack("<9I", r2)
        assert f1[1:3] == (26, 5) and f1[0] == f2[0] and f2[1:3] == (26, 5), (f1, f2)
        assert "track 26, laps 5; Race Selector P2P room (MP); " in i1 and "not stored (#689)" in i1, i1
        assert store.open == {}, "v5.98 (#689): no OMP match for a selector room"
        r3, i3 = server.start_match_reply(CFG, start_match([900002, 900003]), now, member=900002)
        rot = CFG["races"][server.omp_current_race(CFG, now)]
        assert struct.unpack("<9I", r3)[1:3] == (rot["track"], rot["laps"]) and "Race Selector" not in i3, i3
        assert len(store.open) == 1 and not any(m.get("selector") for m in store.open.values())

        # --- FinishedMatch: answered with the StartMatch's match, track, laps; nothing stored -----
        for sender in (1000, 1001):
            out, info = server.finished_match_reply(CFG, finished([1000, 1001], 0 if sender == 1000 else 1),
                                                    now + 200, member=sender)
            assert struct.unpack_from("<3I", out) == f1[:3], (struct.unpack_from("<3I", out), f1)
            assert "Race Selector room, its StartMatch" in info and "not stored (#689)" in info, info
        for sender in (900002, 900003):
            server.finished_match_reply(CFG, finished([900002, 900003], 0 if sender == 900002 else 1), now + 200,
                                        member=sender)
        assert [sorted(p["member"] for p in r["players"]) for r in store.records] == [[900002, 900003]], store.records
        assert store.open == {} and store.races_finished(1000) == 0 and store.races_finished(900002) == 1
        # a FinishedMatch with no StartMatch in memory (CC restarted) still finds the room: not stored
        server.SELECTOR_MATCHES[0] = server.SelectorMatches()
        out, info = server.finished_match_reply(CFG, finished([1000, 1001], 0), now + 300, member=1000)
        assert "not stored (#689)" in info and store.open == {} and len(store.records) == 1, info

        # --- the same players race OMP later: stored as OMP ------------------------------------
        # (a) more than SELECTOR_START_S after the lock: the StartMatch is OMP's, and it drops the memory
        late = now + server.SELECTOR_START_S + 60
        r5, i5 = server.start_match_reply(CFG, start_match([1000, 1001]), late, member=1000)
        assert "not stored" not in i5 and server.SELECTOR_MATCHES[0].get(7, [1000, 1001], late) is None, i5
        assert len(store.open) == 1
        out, info = server.finished_match_reply(CFG, finished([1000, 1001], 0), late + 200, member=1000)
        assert "not stored (#689)" not in info and "its StartMatch" in info, info
        store.open.clear()

        # --- MP v0.32 isolated room (an event that isn't v2's): rotation track, nothing stored ---
        os.remove(path)
        mp_locks(path, [1004, 900005], event=5005)            # v6.72: 5003 is OMP since MP v0.45
        saved = list(json.load(open(path)).values())
        assert saved[0]["isolated"] is True and saved[0]["track"] is None, saved
        assert server.OMP_SELECTOR[0].room_for([1004, 900005], now) == (None, None)
        r4, i4 = server.start_match_reply(CFG, start_match([1004, 900005]), now, member=1004)
        assert struct.unpack("<9I", r4)[1:3] == (rot["track"], rot["laps"]), i4
        assert "detached room (MP, not an OMP event)" in i4 and "not stored (#689)" in i4, i4
        assert len(store.open) == 0 and len(store.records) == 1

        # --- v6.72 (#1198): an old MP's isolated room of an OMP event (league C 8003, B 8002): stored ---
        for ev in (8003, 8002, 3):
            assert server.omp_league_event(ev), ev
        for ev in (5005, 8004, -1029, 10003, None, "8003"):
            assert not server.omp_league_event(ev), ev
        with open(path, "w") as f:
            json.dump({f"{now}-1": {"members": [1006, 1007], "track": None, "laps": None, "event": 8003,
                                    "created": now, "isolated": True},
                       f"{now}-2": {"members": [1006, 1007, 1008], "track": None, "laps": None, "event": 8002,
                                    "created": now, "isolated": True}}, f)
        assert server.OMP_SELECTOR[0].room_for([1006, 1007], now) is None
        r6, i6 = server.start_match_reply(CFG, start_match([1006, 1007]), now, member=1006)
        assert "detached room" not in i6 and "not stored" not in i6 and len(store.open) == 1, i6
        out, info = server.finished_match_reply(CFG, finished([1006, 1007], 0), now + 200, member=1006)
        assert "(its StartMatch" in info and "not stored (#689)" not in info, info
        store.open.clear()
    finally:
        server.OMP_SELECTOR[0], server.OMP_STORE[0], server.SELECTOR_MATCHES[0] = old_sel, old_store, old_mem

    # --- results stored before v5.98 with "selector": true: kept in the file, not loaded ---------
    res = os.path.join(d, "rr3-omp-results.jsonl")
    pl = [{"member": 1000, "status": "finished", "time_ms": 90000}, {"member": 1001, "status": "finished",
                                                                    "time_ms": 91000}]
    with open(res, "w") as f:
        f.write(json.dumps({"id": 77, "track": 26, "laps": 5, "started": NOW, "settled": NOW, "selector": True,
                            "players": pl}) + "\n")
        f.write(json.dumps({"id": 78, "track": 24, "laps": 3, "started": NOW, "settled": NOW, "players": pl}) + "\n")
    st = server.OmpStore(None, res, log=lambda m: None)
    assert list(st.by_id) == [78] and st.hidden_ids == {77} and len(st.records) == 1
    assert st.page(st.by_member.get(1000))[0][0]["id"] == 78 and st.free_id(77) != 77
    assert len(open(res).read().splitlines()) == 2, "the file is never rewritten"

print("all checks passed")
