#!/usr/bin/env python3
"""Checks the start-up of tools/rr3_cc_server.py v6.18 and v6.38 (issue #833: a CC
start took ~3.5 min on devel's box) with made-up data (no game, no
network):
- a real start (a copy of the server in a temp folder, so every default
  data file is there) with a big generated --race-history (20,000 lines,
  one of them broken) and stored ghosts logs a `start <step>: ... in X ms`
  line for every load step and `start: ready in X ms (slowest: ...)`
  before "Listening"; the broken line is skipped and logged with its
  first bytes;
- ghosts/checked.json: the first start validates every stored ghost and
  writes it; the next start reads none again; a ghost file that changed
  is validated again (and rejected when bad); a car no longer in the car
  list is rejected without being read;
- v6.38: a ghost kept at 10694 goes into checked.json (written at most
  every GHOST_CHECKED_WRITE_S, forced at stop), so the next start reads
  none; a replaced ghost gets its new stamp, a forgotten or cleared one
  leaves the list; a failed write is tried again; a kept ghost whose file
  changes afterwards is still validated at start; the save's log line
  ("ghost check: saved N ghosts (K KB) in X ms (stop)");
- race history writes: whole lines in one write; after a file that ends
  in a cut line (no newline, as a stop before v6.18 could leave), the next
  line starts on a line of its own and reads back; the cut line is
  skipped at the next start and reported as having no newline;
- StartSteps: the log format;
- v6.98 (#1350): started without --save-key-lib / --save-key-file, CC
  prints its "WARNING: no save key" line before "Listening".
- v6.99 (#1353): the copy holds the plugin files that are next to this
  test's CC (rr3_attest.py, rr3_cc_update.py); with rr3_attest.py the
  "attestation" step is logged (started with --no-attest), without it
  there is no such step and no attestation flag.

Usage: python3 tools/tests/rr3_cc_start_test.py
"""
import json
import os
import random
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change
from rr3_ghost_sample import make_ghost  # noqa: E402

EV, CAR = 65371, 483
LINES = 20000
PLUGIN_FILES = [f for f in ("rr3_attest.py", "rr3_cc_update.py") if os.path.isfile(os.path.join(TOOLS, f))]
ATTEST = "rr3_attest.py" in PLUGIN_FILES        # v6.99 (#1353): the attestation plugin is here
STEPS = ("floors",) + (("attestation",) if ATTEST else ()) + (
    "server key", "times", "ghosts", "times cleared", "cloud saves", "friends", "held times", "omp results",
    "race history", "omp ratings", "omp leagues, invites, rooms", "mp laps", "replays", "metrics")


def history_line(i, rnd):
    return json.dumps(dict(t=1700000000 + i, member=rnd.randint(1, 3000), n=1, i=0, build=7469,
                           event=rnd.choice([EV, EV + 1, 82870]), mode=blob.MODE_TIME_TRIAL, f3=64, f4=90, f5=0,
                           time_ms=rnd.randint(50000, 70000), f7=82, f8=100, car=CAR, f10=90,
                           pr=rnd.choice([45.5, 50.1]), stats=[225.0, 4.1, 120.0, 1.1, 2.0]),
                      separators=(",", ":")) + "\n"


def put_ghost(gdir, name, body, car=CAR, lap_ms=60000):
    with open(os.path.join(gdir, name + ".bin"), "wb") as f:
        f.write(body)
    path = os.path.join(gdir, "index.json")
    d = json.load(open(path)) if os.path.exists(path) else {"slots": {}, "ghosts": {}}
    d["ghosts"][name] = dict(lap_ms=lap_ms, car=car, ghost_id=1, date="2026-11-16")
    with open(path, "w") as f:
        json.dump(d, f)


def start(folder, timeout=60):
    """Run the copied server until it listens; returns its output."""
    p = subprocess.Popen([sys.executable, "-u", os.path.join(folder, "rr3_cc_server.py"), "--answer"]
                         + (["--no-attest"] if ATTEST else []) + ["--port", "0"], cwd=folder, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    out, end = [], time.time() + timeout
    try:
        for line in p.stdout:
            out.append(line)
            if "Listening on" in line or time.time() > end:
                break
    finally:
        p.send_signal(signal.SIGTERM)
        rest, _ = p.communicate(timeout=20)
        out.append(rest)
    text = "".join(out)
    assert "Listening on" in text, text[-3000:]
    return text


def check_real_start():
    d = tempfile.mkdtemp()
    for f in ["rr3_cc_server.py", "rr3_cc_blob.py", "rr3_build_policy.py", "rr3_custom_rooms.py",
              "rr3_clubs.py", "rr3_sessions.py"] + PLUGIN_FILES:       # rr3_sessions: CC v7.29 (#1524)
        shutil.copy(os.path.join(TOOLS, f), d)
    data = os.path.join(d, "data")
    gdir = os.path.join(data, "ghosts")
    os.makedirs(gdir)
    rnd = random.Random(833)
    with open(os.path.join(data, "rr3-race-history.jsonl"), "w") as f:
        for i in range(LINES):
            f.write('{"t":1700000000,"member":7,"n":1,"i":0,"build":7469,"ev{"t":17\n' if i == 1234
                    else history_line(i, rnd))
    body = make_ghost(event=EV)
    for m in range(1, 41):
        put_ghost(gdir, f"{m}_{EV}", body)

    out = start(d)
    for step in STEPS:
        assert f" start {step}: " in out and any(
            line.split(" start " + step + ": ", 1)[-1].endswith(" ms") for line in out.splitlines()
            if " start " + step + ": " in line), (step, out)
    lines = out.splitlines()
    ready = [i for i, x in enumerate(lines) if " start: ready in " in x and "(slowest: " in x]
    listening = [i for i, x in enumerate(lines) if "Listening on" in x]
    assert ready and listening and ready[0] < listening[0], out
    assert f"start race history: {LINES - 1} line(s), car stats " in out, out
    assert "start ghosts: 40 ghost(s), 40 file(s) checked in " in out, out
    bad = [x for x in lines if "line 1235 not read, skipped" in x]
    assert len(bad) == 1 and "bytes):" in bad[0] and '\'{"t":1700000000,"member":7' in bad[0], bad
    assert os.path.exists(os.path.join(gdir, "checked.json"))
    warn = [i for i, x in enumerate(lines) if "[----] WARNING: no save key (--save-key-lib / --save-key-file): "
            "save checks of character.2.dat and cloud save presets are off" in x]
    assert len(warn) == 1 and warn[0] < listening[0], out           # v6.98 (#1350)

    out = start(d)                      # the ghosts already passed: none read again
    assert "start ghosts: 40 ghost(s), 0 file(s) checked in " in out, out
    return d


def check_ghosts():
    d = tempfile.mkdtemp()
    body = make_ghost(event=EV)
    put_ghost(d, f"1_{EV}", body)
    put_ghost(d, f"2_{EV}", body)
    put_ghost(d, f"3_{EV}", body, car=999)
    g = server.Ghosts(d, None, cars=frozenset([CAR]))
    assert g.checked == 2 and sorted(g.ghosts) == [f"1_{EV}", f"2_{EV}"], (g.checked, g.ghosts)
    assert os.path.exists(os.path.join(d, "rejected", f"3_{EV}.bin"))       # car list: not read
    checked = json.load(open(os.path.join(d, "checked.json")))
    assert sorted(checked) == [f"1_{EV}", f"2_{EV}"], checked

    g = server.Ghosts(d, None, cars=frozenset([CAR]))
    assert g.checked == 0 and len(g.ghosts) == 2, g.checked

    # same size, other bytes, newer mtime: validated again, rejected
    path = os.path.join(d, f"2_{EV}.bin")
    with open(path, "wb") as f:
        f.write(b"\0" * len(body))
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1000))
    g = server.Ghosts(d, None, cars=frozenset([CAR]))
    assert g.checked == 1 and list(g.ghosts) == [f"1_{EV}"], (g.checked, g.ghosts)
    assert sorted(json.load(open(os.path.join(d, "checked.json")))) == [f"1_{EV}"]

    # the car list changed: rejected at start without reading the file
    g = server.Ghosts(d, None, cars=frozenset([CAR + 1]))
    assert g.checked == 0 and not g.ghosts, g.ghosts

    # an unreadable checked.json: every ghost checked, as before v6.18
    d2 = tempfile.mkdtemp()
    put_ghost(d2, f"1_{EV}", body)
    with open(os.path.join(d2, "checked.json"), "w") as f:
        f.write("not json")
    g = server.Ghosts(d2, None)
    assert g.checked == 1 and len(g.ghosts) == 1


def link_payload(key, lap_ms, event=EV, car=CAR):
    return (blob.u32(event) + blob.string(key) + blob.string("ab" * 16) + blob.u32(lap_ms, 7, car)
            + struct.pack("<4f", 1, 2, 3, 4))


def keep(g, member, lap_ms, event=EV):
    key, _url = g.new_slot("p%d" % member, member, "127.0.0.1")
    assert g.put(key, make_ghost(event, CAR, lap_ms)) == 200
    status, info = g.link(link_payload(key, lap_ms, event), "p%d" % member)
    assert status == 1 and "kept" in info, info
    return info


def check_kept_ghosts():
    """v6.38 (#833): kept ghosts are not read again at the next start."""
    d = tempfile.mkdtemp()
    cpath = os.path.join(d, "checked.json")
    g = server.Ghosts(d, None)
    assert g.checked == 0 and not g.checked_dirty
    keep(g, 1, 60000)
    keep(g, 2, 61000)
    keep(g, 3, 62000)
    assert sorted(g.checked_map) == [f"1_{EV}", f"2_{EV}", f"3_{EV}"] and g.checked_dirty
    # not yet: the last write was just now (start), GHOST_CHECKED_WRITE_S not passed
    g.checked_saved = time.time()
    assert g.save_checked() is None
    r = g.save_checked(now=time.time() + server.GHOST_CHECKED_WRITE_S + 1)
    assert r and r[0] == 3 and not g.checked_dirty, r
    assert sorted(json.load(open(cpath))) == [f"1_{EV}", f"2_{EV}", f"3_{EV}"]
    assert not os.path.exists(cpath + ".tmp")
    assert g.save_checked(force=True) is None       # nothing changed

    # a faster ghost replaces 1's: new stamp; 2's is forgotten; 3's cleared (moved to cleared/)
    keep(g, 1, 59000)
    assert g.checked_map[f"1_{EV}"][3] == 59000
    assert g.forget(2, EV, 61000) and f"2_{EV}" not in g.checked_map
    tc = server.TimeClears(os.path.join(d, "clears.jsonl"), g)
    assert tc.take_ghost(3, EV, time.time()) and f"3_{EV}" not in g.checked_map
    assert g.save_checked(force=True)               # the stop
    assert sorted(json.load(open(cpath))) == [f"1_{EV}"]

    g = server.Ghosts(d, None)                      # the next start: nothing read
    assert g.checked == 0 and list(g.ghosts) == [f"1_{EV}"], (g.checked, g.ghosts)

    # kept, saved, then changed on disk: validated again at start (and rejected)
    keep(g, 4, 60000)
    assert g.save_checked(force=True)
    path = os.path.join(d, f"4_{EV}.bin")
    size = os.path.getsize(path)
    with open(path, "wb") as f:
        f.write(b"\0" * size)
    st = os.stat(path)
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1000))
    g = server.Ghosts(d, None)
    assert g.checked == 1 and list(g.ghosts) == [f"1_{EV}"], (g.checked, g.ghosts)

    # a failed write stays marked and is tried again
    keep(g, 5, 60000)
    os.makedirs(cpath + ".tmp")                     # open(tmp, "wb") fails
    try:
        g.save_checked(force=True)
        raise AssertionError("no OSError")
    except OSError:
        pass
    assert g.checked_dirty
    log = []
    assert server.save_checked_logged(g, None, log.append, force=True) is None
    assert log and log[0].startswith("ghost check: save failed"), log
    os.rmdir(cpath + ".tmp")
    log = []
    assert server.save_checked_logged(g, None, log.append, force=True)
    assert log[0].startswith("ghost check: saved 2 ghosts (") and log[0].endswith(" (stop)"), log
    g = server.Ghosts(d, None)
    assert g.checked == 0 and len(g.ghosts) == 2, (g.checked, g.ghosts)


def check_writes():
    d = tempfile.mkdtemp()
    path = os.path.join(d, "history.jsonl")
    rnd = random.Random(1)
    with open(path, "w") as f:
        f.write(history_line(0, rnd) + history_line(1, rnd)[:40])        # a cut last line, no newline
    log = []
    h = server.RaceHistory(path, log.append)
    assert h.lines == 1 and h.bad == 1 and h.cut, (h.lines, h.bad, log)
    assert "line 2 not read, skipped" in log[0] and "no newline at the end of the file" in log[0], log
    rec = blob.race_history(blob.u32(1) + blob.RACE_RECORD.pack(7469, EV, 13, 64, 90, 0, 61000, 0, 0, CAR, 90,
                                                                50.1, 0, 1, 2, 3, 4))[0]
    assert h.add([rec], 5) == (1, 0, 0) and not h.cut
    raw = open(path, "rb").read()
    assert raw.endswith(b"\n") and raw.count(b"\n") == 3, raw[-200:]
    log = []
    again = server.RaceHistory(path, log.append)
    assert again.lines == 2 and again.bad == 1 and not again.cut, (again.lines, log)
    assert "no newline" not in log[0], log
    assert again.recent[5] == h.recent[5]


def check_steps():
    log, now = [], [0.0]
    steps = server.StartSteps(log.append, clock=lambda: now[0])
    with steps.step("a") as s:
        now[0] += 0.25
        s.items = "3 thing(s)"
    with steps.step("b"):
        now[0] += 1.5
    steps.ready()
    assert log == ["start a: 3 thing(s) in 250 ms", "start b: in 1500 ms",
                   "start: ready in 1750 ms (slowest: b 1500 ms, a 250 ms)"], log


def main():
    check_steps()
    check_writes()
    check_ghosts()
    check_kept_ghosts()
    check_real_start()
    print("rr3_cc_start_test: all checks passed")


if __name__ == "__main__":
    main()
