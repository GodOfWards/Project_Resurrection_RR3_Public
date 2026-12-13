#!/usr/bin/env python3
"""Checks --liveries of tools/rr3_cc_server.py v6.43 (issue #1027 step 1,
"CC stores only") with made-up data (no game, no network):
- without --liveries, 10545 is not answered (as before);
- with it, a member's 10545 (u32 flag, u32 n, n x (car, L, bytes, 0,
  flag)) is answered u32 1, u32 0 (status ok, no reported cars) and each
  car's file is kept byte for byte (v6.51: as entry <car>.cc_cust of
  DIR/<member>.zip);
- the same file again is "unchanged"; a new one replaces it (no .tmp
  left); another member's file for the same car is kept apart;
- not kept: over --liveries-max-bytes, empty, car id 0 or >= 100000; the
  rest of the request still is;
- a cut or oversized request: status 0, nothing kept;
- a sync with no member (no ids): 10545 not answered, nothing kept;
- the log line has counts and sizes, no player key or phone id;
- member move: FROM's files go to TO, TO keeps its own for a car both
  have; the move handler calls it (source check).
Step 2 (v6.44):
- StartMatch (OMP and a Race Selector P2P room): field 9 has a row per
  starter in request order (key, rating, L, file + u32 0 when L > 0);
  the stored file for the car each one races; none for a guest, the
  asking member's own row, a car with nothing stored, a blocked member or
  member+car (blocked.txt re-read when it changes), or past the reply cap;
  rating RATING_START while ratings are off; log "liveries N sent";
- --liveries-no-relay and no --liveries: n 0 (ratings off), as before;
- 10565 report: answered empty, one line in reports.jsonl;
  livery_report_text counts reports and reporters.
One zip per member (v6.51, #1085):
- one 10545 writes the member's zip once, deflated, one entry per car,
  nothing else in DIR but <member>.zip;
- --liveries-pack: every v6.43-v6.50 folder DIR/<member>/ becomes
  DIR/<member>.zip (a folder file wins over a zip entry for the same car),
  the folder moves to DIR/.migrated/ (nothing deleted); a second run
  finds nothing; a folder written again later (an older CC still
  running) is packed by the next run without losing the zip's other cars;
- an unpacked folder is still read (get, StartMatch) and folded into the
  zip at the member's next upload or move;
- a damaged zip is moved to DIR/.bad/ and logged, and the next upload
  starts a new one;
- CC start packs leftover folders (source check); --liveries-pack exits.
Writes outside the server lock (v6.54, #1085 follow-up):
- with defer (as CC runs it) a put changes only memory: get, cars and
  StartMatch see the new file at once, nothing is on disk until flush();
- all 10545 subsyncs of one request make ONE zip write ("N subsyncs, one
  write"); each gets its own reply; an unreadable one gets status 0;
- a failed write is logged and kept, the next flush writes it;
- the handler's flush doesn't wait for another flush already writing
  (wait=False): it returns and the entry is written later;
- a change made while a flush is writing stays pending and is written by
  the next flush (never lost);
- the handler flushes after leaving `with lock:`, and CC flushes at stop
  (source checks).
v7.03 (threat model pc-threat-model.md 3.3):
- with a car list (--cars) a car not in it is not kept ("not in --cars")
  and a stored file for it is not sent in StartMatch; without one, as
  before;
- --liveries-max-cars: a further car past the cap is not kept, a new file
  for a car already kept still replaces it;
- a `build PREFIX` line in blocked.txt: uploads from a matching build
  label are answered status 1 and nothing is kept; other builds, and a
  sync with no label, as before; the handler passes the sync's build
  (source check).
v7.47 (#1413 F13): the member's cars read before the server lock:
- after prefetch(member), upload_many reads nothing from disk (no zip or
  folder read) and gives the same replies, notes, cars and zip as without
  it, on a store with a zip, a pending state and an old folder;
- a state changed between prefetch and put (another put, a flush that
  wrote the zip, the zip replaced, the old folder retired) is not used:
  read again, same result as without prefetch;
- a prefetch is per thread and used once; another member's, None,
  NO_MEMBER or a dropped one is not used;
- the handler prefetches before `with lock:` for a sync with 10545 and
  drops it when the request ends (source checks).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_liveries_test.py
"""
import os
import shutil
import struct
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402


def request(android_id, *subs):
    """A made-up sync request (as tests/rr3_cc_race_history_test.py)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id, "", "", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def upload(*cars):
    """10545 with (car id, file bytes) pairs."""
    return 10545, blob.u32(0, len(cars)) + b"".join(
        blob.u32(car, len(data)) + data + blob.u32(0, 1) for car, data in cars)


def reply_of(wrapped):
    """The answers of a reply, in request order (as tests/rr3_cc_sig_test.py);
    these requests hold only 10545."""
    plain, _ = blob.unwrap(wrapped)
    i, out = 28, []
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def main():
    d = tempfile.mkdtemp()
    key = server.load_server_key(os.path.join(d, "server.key"))
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", True, server_key=key,
                         members_path=os.path.join(d, "members.json"))
    a, b = "a" * 16, "b" * 16
    f1, f2 = b"CC_CUST" + bytes(range(200)), b"CC_CUST" + b"\x01" * 3000

    # off: not answered
    server.LIVERIES[0] = None
    r, log = server.answer_for(request(a, upload((483, f1))), times)
    assert "liveries" not in log, log

    root = os.path.join(d, "liveries")
    server.LIVERIES[0] = store = server.LiveryStore(root, max_bytes=4096)
    member = times.member_id(server.player_key(blob.unwrap(request(a))[0], key))
    r, log = server.answer_for(request(a, upload((483, f1), (12, f2))), times)
    assert "(liveries: 2 kept, 0 unchanged, sizes 0.2/2.9 KB)" in log, log
    assert a not in log and "h:" not in log, log
    got = reply_of(r)
    assert got == [blob.u32(1, 0)], got
    with server.zipfile.ZipFile(os.path.join(root, f"{member}.zip")) as z:
        assert sorted(z.namelist()) == ["12.cc_cust", "483.cc_cust"] and z.read("483.cc_cust") == f1
        assert all(i.compress_type == server.zipfile.ZIP_DEFLATED for i in z.infolist())
    assert sorted(os.listdir(root)) == [f"{member}.zip"], os.listdir(root)
    assert store.get(member, 12) == f2

    # same again: unchanged; a new file replaces, no temp file left
    _, log = server.answer_for(request(a, upload((483, f1))), times)
    assert "(liveries: 0 kept, 1 unchanged)" in log, log
    _, log = server.answer_for(request(a, upload((483, f2))), times)
    assert "1 kept" in log and store.get(member, 483) == f2, log
    assert not any(n.endswith(".tmp") for n in os.listdir(root))

    # another member, same car: apart
    other = times.member_id(server.player_key(blob.unwrap(request(b))[0], key))
    server.answer_for(request(b, upload((483, f1))), times)
    assert other != member and store.get(other, 483) == f1 and store.get(member, 483) == f2

    # refused files; the rest is kept
    _, log = server.answer_for(request(a, upload((1, b"x" * 5000), (2, b""), (0, f1), (100000, f1), (3, f1))), times)
    assert "(liveries: 1 kept, 0 unchanged, sizes 0.2 KB, 4 not kept (car 1: 5000 bytes, over 4096, ...))" in log, log
    assert store.get(member, 1) is None and store.get(member, 2) is None and store.get(member, 3) == f1

    # cut or oversized request: status 0, nothing kept
    t, p = upload((7, f1))
    r, log = server.answer_for(request(a, (t, p[:-10])), times)
    assert "request not read (cut), status 0" in log and reply_of(r) == [blob.u32(0)], log
    assert store.get(member, 7) is None
    r, log = server.answer_for(request(a, (10545, blob.u32(0, server.LIVERY_CARS_MAX + 1))), times)
    assert "status 0" in log, log
    r, log = server.answer_for(request(a, (10545, b"\x00")), times)
    assert "request not read (1 bytes)" in log, log

    # no member: not answered
    r, log = server.answer_for(request("", upload((9, f1))), times)
    assert "(liveries: no member, not answered)" in log, log
    assert not os.path.exists(os.path.join(root, "1.zip"))

    # member move: FROM's files to TO, TO keeps its own
    assert store.moved(member, other) == 2          # 3 and 12 move; 483 both have, stays
    assert store.get(other, 483) == f1 and store.get(other, 12) == f2 and store.get(other, 3) == f1
    assert store.get(member, 483) == f2 and store.get(member, 12) is None
    assert store.moved(424242, other) == 0
    src = open(os.path.join(HERE, "..", "rr3_cc_server.py")).read()
    assert 'answer["liveries_moved"] = LIVERIES[0].moved(src, dst)' in src

    # parser
    assert server.livery_upload(upload((5, b"ab"))[1]) == [(5, b"ab")]
    try:
        server.livery_upload(blob.u32(0, 1) + blob.u32(5, 10) + b"ab")
        raise AssertionError("cut request read")
    except ValueError:
        pass
    assert struct.unpack("<2I", blob.u32(1, 0)) == (1, 0)
    server.LIVERIES[0] = None
    step2(d, times, key)
    step3(d)
    step4(d, times, key)
    step5(d)
    step6(d)
    print("rr3_cc_liveries_test: all checks passed")


CFG = {"week": 7, "seconds": 604800, "cars": "OMP_GT4", "period": 300,
       "races": [{"track": 24, "laps": 3}, {"track": 21, "laps": 3}, {"track": 216, "laps": 3}]}


def start_match(rows):
    """A StartMatch request (writer 0xce70f8): 7469, 2 u32, week, u32,
    flag, local slot, n, n x (value, car), then car + 4 floats."""
    return (struct.pack("<8I", 7469, 0, 0, 7, 0, 1, 0, len(rows))
            + b"".join(struct.pack("<2I", v, c) for v, c in rows) + bytes(20))


def field9(r):
    """[(key, rating, file or b"")] of a StartMatch reply."""
    n = struct.unpack_from("<I", r, 32)[0]
    i, out = 36, []
    for _ in range(n):
        k, rating, size = struct.unpack_from("<3I", r, i)
        i += 12
        data = r[i:i + size]
        if size:
            i += size
            assert struct.unpack_from("<I", r, i)[0] == 0
            i += 4
        out.append((k, rating, data))
    assert i == len(r), (i, len(r))
    return out


def step2(d, times, key):
    import json
    import time as _time
    root = os.path.join(d, "liveries2")
    server.OMP_STORE[0] = server.OmpStore()
    server.OMP_SELECTOR[0] = server.OmpSelectorRooms(None)
    logged = []
    server.LIVERIES[0] = store = server.LiveryStore(root, max_bytes=4096, log=logged.append)
    fa, fb, fc = b"A" * 100, b"B" * 200, b"C" * 300
    for m, car, data in ((1000, 483, fa), (1001, 12, fb), (900002, 483, fc), (1001, 483, b"x")):
        assert store.put(m, car, data) == "kept"
    guest = server.GUEST_VALUE + 5
    rows = [(1000, 483), (1001, 12), (guest, 483), (900002, 483), (900003, 483)]
    now = int(_time.time())

    r, info = server.start_match_reply(CFG, start_match(rows), now, member=900002)
    got = field9(r)
    assert [(k, x) for k, _r, x in got] == [(1000, fa), (1001, fb), (guest, b""), (900002, b""), (900003, b"")], got
    assert {rt for _k, rt, _x in got} == {server.RATING_START}, got
    assert "liveries 2 sent (0.3 KB)" in info, info

    # blocked: a member, then one car; the list is read again when it changes
    blocked = os.path.join(root, "blocked.txt")
    open(blocked, "w").write("# staff\nmember 1000\nnonsense\n")
    store.blocks.next_check = 0
    got = field9(server.start_match_reply(CFG, start_match(rows), now, member=900002)[0])
    assert [bool(x) for _k, _r, x in got] == [False, True, False, False, False], got
    assert any("line 3 not read" in m for m in logged) and any("1 member(s), 0 car(s)" in m for m in logged), logged
    open(blocked, "w").write("member 1001 car 12\n")
    os.utime(blocked, (now + 9, now + 9))
    store.blocks.next_check = 0
    got = field9(server.start_match_reply(CFG, start_match(rows), now, member=900002)[0])
    assert [bool(x) for _k, _r, x in got] == [True, False, False, False, False], got
    os.remove(blocked)
    store.blocks.next_check = 0

    # cap: past the limit, later rows get none
    assert set(store.for_match(rows, 0, limit=350)) == {0, 1}
    assert set(store.for_match(rows, 0, limit=250)) == {0}
    assert set(store.for_match(rows, 0)) == {0, 1, 3}

    # Race Selector P2P room: the same rows
    path = os.path.join(d, "rooms.json")
    json.dump({"a": {"members": [1000, 1001, 900002], "track": 26, "laps": 5, "event": -107576,
                     "created": now - 60}}, open(path, "w"))
    server.OMP_SELECTOR[0] = server.OmpSelectorRooms(path)
    server.SELECTOR_MATCHES[0] = server.SelectorMatches()
    r, info = server.start_match_reply(CFG, start_match(rows[:2] + rows[3:4]), now, member=1000)
    assert "Race Selector P2P room" in info and "liveries 2 sent" in info, info
    assert [x for _k, _r, x in field9(r)] == [b"", fb, fc]
    server.OMP_SELECTOR[0] = server.OmpSelectorRooms(None)

    # no relay (step 1) and no --liveries: no rows, as before (ratings off)
    store.relay = False
    assert field9(server.start_match_reply(CFG, start_match(rows), now, member=900002)[0]) == []
    server.LIVERIES[0] = None
    assert field9(server.start_match_reply(CFG, start_match(rows), now, member=900002)[0]) == []
    server.LIVERIES[0] = store

    # report 10565
    a = "c" * 16
    _, log = server.answer_for(request(a, (10565, blob.u32(1001, 12))), times)
    assert "(livery report: member 1001 car 12)" in log, log
    _, log = server.answer_for(request("d" * 16, (10565, blob.u32(1001, 12)), (10565, blob.u32(1000, 483))), times)
    lines = [json.loads(x) for x in open(os.path.join(root, "reports.jsonl"))]
    assert [(x["member"], x["car"]) for x in lines] == [(1001, 12), (1001, 12), (1000, 483)], lines
    text = server.livery_report_text(os.path.join(root, "reports.jsonl"))
    assert text.splitlines() == ["member 1001 car 12: 2 report(s) from 2 player(s)",
                                 "member 1000 car 483: 1 report(s) from 1 player(s)"], text
    assert server.livery_report_text(os.path.join(root, "none.jsonl")) == "no livery reports"
    _, log = server.answer_for(request(a, (10565, b"\x01")), times)
    assert "livery report of 1 bytes not read" in log, log
    server.LIVERIES[0] = None



def step3(d):
    """v6.51 (#1085): one zip per member, --liveries-pack."""
    root = os.path.join(d, "liveries3")
    logged = []
    store = server.LiveryStore(root, log=logged.append)

    def old_file(m, car, data):         # a v6.43-v6.50 per-car file
        os.makedirs(os.path.join(root, str(m)), exist_ok=True)
        with open(os.path.join(root, str(m), f"{car}.cc_cust"), "wb") as f:
            f.write(data)

    for car in range(1, 59):            # a typical member: 58 cars
        old_file(2000, car, b"L%d" % car * 20)
    old_file(2001, 5, b"five")
    old_file(2001, 6, b"six")
    open(os.path.join(root, "2001", "6.cc_cust.tmp"), "wb").write(b"half")    # a crash leftover: not packed
    store.put(2001, 7, b"seven-zip")    # 2001 has a zip already (its folder is packed with it)
    assert not os.path.isdir(os.path.join(root, "2001"))       # the upload folded the folder in
    old_file(2001, 7, b"seven-new")     # an older CC wrote car 7 again after that
    old_file(2002, 9, b"nine")

    # unpacked folders are read
    assert store.get(2000, 58) == b"L58" * 20 and store.get(2001, 7) == b"seven-new"
    assert store.unpacked() == [2000, 2001, 2002]

    note = store.pack()
    assert note.startswith("liveries pack: 3 member(s), 60 file(s)") and "moved to" in note, note
    assert sorted(n for n in os.listdir(root)) == [".migrated", "2000.zip", "2001.zip", "2002.zip"], os.listdir(root)
    moved = sorted(os.listdir(os.path.join(root, ".migrated")))
    assert moved[:2] == ["2000", "2001"] and moved[2].startswith("2001.") and moved[3:] == ["2002"], moved
    assert len(os.listdir(os.path.join(root, ".migrated", "2000"))) == 58          # nothing deleted
    assert store.cars(2000) == {car: b"L%d" % car * 20 for car in range(1, 59)}
    assert store.cars(2001) == {5: b"five", 6: b"six", 7: b"seven-new"}            # folder file won
    assert store.unpacked() == [] and store.pack().startswith("liveries pack: 0 member(s), 0 file(s)")

    # a folder written again later: packed into the existing zip, the 2nd move keeps both
    old_file(2000, 1, b"edited")
    assert store.get(2000, 1) == b"edited"
    assert store.pack().startswith("liveries pack: 1 member(s), 1 file(s)")
    assert store.get(2000, 1) == b"edited" and store.get(2000, 58) == b"L58" * 20
    assert len([n for n in os.listdir(os.path.join(root, ".migrated")) if n.startswith("2000")]) == 2

    # StartMatch reads the zip
    assert store.for_match([(2000, 58), (2002, 9)], 0) == {0: b"L58" * 20, 1: b"nine"}

    # member move with an unpacked folder on FROM
    old_file(2003, 9, b"other-nine")
    old_file(2003, 10, b"ten")
    assert store.moved(2003, 2002) == 1                  # 10 moves; 9: 2002 keeps its own
    assert store.cars(2002) == {9: b"nine", 10: b"ten"} and store.cars(2003) == {9: b"other-nine"}
    assert not os.path.isdir(os.path.join(root, "2003"))

    # a damaged zip: moved aside, logged; the next upload starts a new one
    open(os.path.join(root, "2002.zip"), "wb").write(b"not a zip")
    assert store.get(2002, 9) is None
    assert store.put(2002, 11, b"eleven") == "kept"
    assert store.cars(2002) == {11: b"eleven"}
    assert any(".bad" in m and "2002.zip" in m for m in logged), logged
    assert len(os.listdir(os.path.join(root, ".bad"))) == 1

    # CC start packs leftovers; --liveries-pack exits after packing
    src = open(os.path.join(HERE, "..", "rr3_cc_server.py")).read()
    assert "left = LIVERIES[0].unpacked()" in src and "boxlog(LIVERIES[0].pack())" in src
    assert 'print(LiveryStore(a.liveries, a.liveries_max_bytes).pack())' in src



def step4(d, times, key):
    """v6.54: zips written by flush(), outside the server lock."""
    root = os.path.join(d, "liveries4")
    logged = []
    store = server.LiveryStore(root, log=logged.append, defer=True)
    writes = []
    real_write = store._write_zip
    store._write_zip = lambda m, cars: (writes.append(m), real_write(m, cars))[1]

    # a put changes memory only; reads see it; flush writes it
    assert store.put(3000, 5, b"five") == "kept"
    assert store.get(3000, 5) == b"five" and store.cars(3000) == {5: b"five"}
    assert store.for_match([(3000, 5)], 0) == {0: b"five"}
    assert not os.path.exists(os.path.join(root, "3000.zip")) and writes == []
    assert store.flush() == 1 and writes == [3000] and not store.pending
    assert store._read_zip(3000) == {5: b"five"}
    assert store.flush() == 0

    # one request with three 10545 subsyncs: one write, three replies
    server.LIVERIES[0] = store
    a = "e" * 16
    member = times.member_id(server.player_key(blob.unwrap(request(a))[0], key))
    writes.clear()
    r, log = server.answer_for(request(a, upload((1, b"one")), upload((2, b"two")), upload((1, b"uno"), (3, b"three"))),
                               times)
    assert "(liveries: 4 kept, 0 unchanged" in log and "(3 subsyncs, one write)" in log, log
    assert reply_of(r) == [blob.u32(1, 0)] * 3, reply_of(r)
    assert writes == [] and store.get(member, 1) == b"uno"          # nothing written under the lock
    assert store.flush() == 1 and writes == [member]
    assert store._read_zip(member) == {1: b"uno", 2: b"two", 3: b"three"}
    # one unreadable subsync among good ones
    t, p = upload((4, b"four"))
    r, log = server.answer_for(request(a, upload((5, b"five")), (t, p[:-6])), times)
    assert reply_of(r) == [blob.u32(1, 0), blob.u32(0)] and "1 subsync(s) not read (cut), status 0" in log, log
    store.flush()
    assert store.get(member, 5) == b"five" and store.get(member, 4) is None

    # a failed write: logged, kept, written next time
    def broken(m, cars):
        raise OSError("disk full")
    store._write_zip = broken
    store.put(3001, 7, b"seven")
    assert store.flush() == 0 and 3001 in store.pending
    assert any("member 3001 zip not written (OSError: disk full)" in m for m in logged), logged
    assert store.get(3001, 7) == b"seven"
    store._write_zip = real_write
    assert store.flush() == 1 and store._read_zip(3001) == {7: b"seven"} and not store.pending

    # a change while the flush writes: kept pending, written by the next flush
    def racing(m, cars):
        real_write(m, cars)
        if m == 3002 and not racing.done:
            racing.done = True
            store.put(3002, 9, b"nine")         # another request, meanwhile
    racing.done = False
    store._write_zip = racing
    store.put(3002, 8, b"eight")
    store.flush()
    assert store.pending[3002][1] == {8: b"eight", 9: b"nine"}
    store.flush()
    assert store._read_zip(3002) == {8: b"eight", 9: b"nine"} and not store.pending
    store._write_zip = real_write

    # wait=False: another flush is writing -> return at once, the entry stays for later
    store.put(3003, 1, b"x")
    store.write_lock.acquire()
    assert store.flush(wait=False) == 0 and 3003 in store.pending
    store.write_lock.release()
    assert store.flush(wait=False) == 1 and not store.pending
    server.LIVERIES[0] = None

    # the handler flushes after the server lock; CC flushes at stop; CC runs it deferred
    src = open(os.path.join(HERE, "..", "rr3_cc_server.py")).read().split("\n")
    i = next(n for n, l in enumerate(src) if "reply, names = answer_for(body" in l)
    w = next(n for n in range(i, 0, -1) if src[n].strip() == "with lock:")
    f = next(n for n in range(i, i + 20) if "LIVERIES[0].flush(wait=False)" in src[n])
    ind = lambda l: len(l) - len(l.lstrip())                            # noqa: E731
    assert ind(src[f - 1]) == ind(src[w]) and src[f - 1].strip().startswith("if LIVERIES[0]"), src[f - 1]
    text = "\n".join(src)
    assert "zip(s) written at stop" in text and "log=boxlog, defer=True," in text



def step5(d):
    """v7.03: car list, cars per member, build lines."""
    root = os.path.join(d, "liveries5")
    logged = []
    store = server.LiveryStore(root, log=logged.append, cars=frozenset((12, 483, 700)), max_cars=2)
    f = b"CC_CUST" + b"\x02" * 50
    assert store.put_many(9000, [(483, f), (999, f), (12, f)]) == ["kept", "car 999: not in --cars", "kept"]
    assert store.put(9000, 700, f) == "car 700: member has 2 cars, max 2"
    assert store.put(9000, 483, f + b"x") == "kept"                    # a kept car may still change
    assert sorted(store.cars(9000)) == [12, 483]
    with server.zipfile.ZipFile(os.path.join(root, "9001.zip"), "w") as z:   # stored before v7.03
        z.writestr("999.cc_cust", f)
        z.writestr("12.cc_cust", f)
    p1, p2 = 9001, 9000                                                  # player value = member id
    assert sorted(store.for_match([(p1, 999), (p1, 12), (p2, 12)], 0)) == [1, 2]
    loose = server.LiveryStore(os.path.join(d, "liveries5b"))           # no --cars: any id 1..99999
    assert loose.put(9000, 999, f) == "kept" and loose.max_cars == server.LIVERY_MEMBER_CARS

    with open(os.path.join(root, "blocked.txt"), "w") as fh:
        fh.write("build PRR p  # PC builds\nbuild\n")
    store.blocks.refresh(force=True)
    assert store.blocks.builds == ("PRR p",) and any("line 2 not read" in l for l in logged), logged
    up = upload((12, f + b"y"))[1]
    replies, note = store.upload_many(9000, [up, up], "PRR p01-beta")
    assert replies == [blob.u32(1, 0)] * 2 and "build blocked" in note, note
    assert store.get(9000, 12) == f
    for i, build in enumerate(("PRR b60-beta", None, "")):             # other builds, no label: as before
        g = f + bytes([i]) * 3
        replies, note = store.upload_many(9000, [upload((12, g))[1]], build)
        assert replies == [blob.u32(1, 0)] and note.startswith("liveries: 1 kept"), (build, note)
        assert store.get(9000, 12) == g
    src = open(os.path.join(HERE, "..", "rr3_cc_server.py")).read()
    assert "LIVERIES[0].upload_many(member, [p for t, _t2, _z, p in subs if t == 10545], build)" in src
    assert "cars=cars, max_cars=a.liveries_max_cars)" in src



def step6(d):
    """v7.47 (#1413 F13): prefetch before the server lock."""
    base = os.path.join(d, "liveries6-base")
    seed = server.LiveryStore(base)
    seed.put(7000, 5, b"five")
    seed.put(7000, 6, b"six")
    os.makedirs(seed.folder(7001))                     # an old v6.43-v6.50 folder
    with open(os.path.join(seed.folder(7001), "9.cc_cust"), "wb") as fh:
        fh.write(b"nine-folder")
    ups = [upload((5, b"five"), (6, b"SIX"), (8, b"eight"))[1], upload((9, b"nine"))[1]]

    def fresh(name, defer=True):
        root = os.path.join(d, name)
        shutil.copytree(base, root)
        return server.LiveryStore(root, defer=defer)

    def outcome(st, member):
        replies, note = st.upload_many(member, ups)
        st.flush()
        return replies, note, st.cars(member), sorted(os.listdir(st.dir))

    for member in (7000, 7001, 7002):                  # zip, old folder, nothing stored
        for defer in (True, False):
            want = outcome(fresh(f"l6-plain-{member}-{defer}", defer), member)
            st = fresh(f"l6-pre-{member}-{defer}", defer)
            assert st.prefetch(member)
            reads = []
            for name in ("_read_zip", "_read_folder"):
                real = getattr(st, name)
                setattr(st, name, lambda m, real=real, name=name: (reads.append(name), real(m))[1])
            replies, note = st.upload_many(member, ups)
            assert reads == [] and st.prefetch_used == 1, (member, reads)
            for name in ("_read_zip", "_read_folder"):
                del st.__dict__[name]
            st.flush()
            assert (replies, note, st.cars(member), sorted(os.listdir(st.dir))) == want, (member, defer)

    # a pending state: prefetch sees it, a put after the prefetch makes it stale
    want_st = fresh("l6-pend-plain")
    want_st.put(7000, 5, b"pending5")
    want = outcome(want_st, 7000)
    st = fresh("l6-pend")
    st.put(7000, 5, b"pending5")
    assert st.prefetch(7000)
    assert outcome(st, 7000) == want and st.prefetch_used == 1

    def stale(change, name):
        w = fresh(name + "-plain")
        change(w)
        want = outcome(w, 7000)
        st = fresh(name)
        assert st.prefetch(7000)
        th = threading.Thread(target=change, args=(st,))     # another request's thread
        th.start()
        th.join()
        got = outcome(st, 7000)
        assert got == want and st.prefetch_stale == 1 and st.prefetch_used == 0, name

    stale(lambda st: st.put(7000, 6, b"other"), "l6-put")              # another put
    stale(lambda st: (st.put(7000, 6, b"other"), st.flush()), "l6-flush")   # a flush wrote the zip

    def replace_zip(st):
        z = st.zip_path(7000)
        server.LiveryStore(os.path.join(d, "l6-tmp-" + os.path.basename(st.dir))).put(7000, 5, b"outside")
        shutil.copy(os.path.join(d, "l6-tmp-" + os.path.basename(st.dir), "7000.zip"), z + ".x")
        os.replace(z + ".x", z)
    stale(replace_zip, "l6-zip")                                       # the zip replaced

    w = fresh("l6-retire-plain")
    want = outcome(w, 7001)
    st = fresh("l6-retire")
    assert st.prefetch(7001)
    th = threading.Thread(target=lambda: (st.put(7001, 4, b"four"), st.flush()))   # retires the folder
    th.start()
    th.join()
    got = outcome(st, 7001)
    assert st.prefetch_stale == 1 and got[2] == {**want[2], 4: b"four"}, got

    # used once, per member, per thread; dropped; no member
    st = fresh("l6-misc")
    assert st.prefetch(7000)
    st.upload_many(7001, ups[1:])                     # another member: not used, and gone
    assert st.prefetch_used == 0 and st._pre.v is None
    assert st.prefetch(7000)
    st.drop_prefetch()
    st.upload_many(7000, ups[1:])
    assert st.prefetch_used == 0
    assert not st.prefetch(None) and not st.prefetch(server.NO_MEMBER) and st._pre.v is None
    assert st.prefetch(7000)
    th = threading.Thread(target=lambda: st.upload_many(7000, [upload((10, b"ten"))[1]]))
    th.start()
    th.join()
    assert st.prefetch_used == 0 and st._pre.v is not None        # another thread's put didn't take it
    st.upload_many(7000, ups[:1])
    assert st.prefetch_stale == 1                                  # that put changed the state meanwhile

    src = open(os.path.join(HERE, "..", "rr3_cc_server.py")).read()
    i = src.index("LIVERIES[0].prefetch(times.members.get(player_key(plain, times.server_key)))")
    assert src.index("reply, names = answer_for(body, times, ghosts,") - i < 300
    assert "LIVERIES[0].drop_prefetch()" in src


if __name__ == "__main__":
    main()
