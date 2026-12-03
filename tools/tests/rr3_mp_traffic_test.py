#!/usr/bin/env python3
"""Checks tools/rr3_mp_traffic.py on a small made-up log (issue #86):
- the log lines are made with rr3_mp_server.py's own line(), so a change
  to the server's log format breaks this test;
- two rooms (A+B, C alone after a roster with other names), each found
  from its roster; traffic before the roster counts as "no room";
- totals, per port, per phone, per message type (a relay shows its inner
  message), the 1 s peaks and the race phases (lobby, loading, race,
  results);
- relay fan-out = 55 sent per relayed message received;
- server notes: ignored datagrams summed, a "not relayed" kind, a denied
  build, a dropped datagram; any prefix before a line is skipped;
- --from/--to keep only that span; a log that crosses midnight;
- --csv writes the same rows; a file with no datagram lines exits 1.
It does not show that the numbers match a real session; only a test run
on the server does.

Usage: python3 tools/tests/rr3_mp_traffic_test.py
"""
import csv
import io
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_mp_server as S  # noqa: E402
import rr3_mp_traffic as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_mp_traffic.py")
A, B, C, M = ("1.1.1.1", 5001), ("2.2.2.2", 5002), ("3.3.3.3", 5003), ("4.4.4.4", 5004)


def data(pay, reliable=True):
    return struct.pack("<BIBI", S.DATA, 7, S.OUR_FLAGS if reliable else S.UNRELIABLE_FLAGS, 1) + pay


def pos():
    return data(bytes([12]) + b"\0" * 31, reliable=False)


def fwd(inner):
    return data(bytes([S.MSG_FORWARD]) + S.address("10.0.0.1", S.SLOT_PORT) + inner)


class Log:
    def __init__(self):
        self.lines, self.n = [], 0

    def add(self, t, port, way, addr, d, prefix=""):
        self.n += 1
        h, rem = divmod(t, 3600)
        mi, s = divmod(rem, 60)
        now = f"2026-11-02T{int(h) % 24:02d}:{int(mi):02d}:{s:06.3f}"
        self.lines.append(prefix + S.line(self.n, now, port, "<-" if way == "in" else "->", addr, d))

    def text(self):
        return "\n".join(self.lines) + "\n"


def session(base=20 * 3600):
    """Master hello, two rooms, a race in room 1; returns the Log."""
    g = Log()
    g.add(base + 0.0, 60000, "in", M, struct.pack("<BII", S.INIT, 2, 7))
    g.add(base + 0.1, 60000, "out", M, struct.pack("<BI", S.INIT_ACK, 7))
    g.add(base + 1.0, 60001, "in", A, data(bytes([S.MSG_PLAYER_COUNT, 3]) + struct.pack("<i", 1001)))
    g.add(base + 1.2, 60001, "in", B, data(bytes([S.MSG_PLAYER_COUNT, 3]) + struct.pack("<i", 1001)))
    roster = [("Ann", 483, 1), ("Bob", 483, 2)]
    for i, who in enumerate((A, B)):
        g.add(base + 2.0, 60001, "out", who, data(S.lobby_record(S.MSG_LOBBY_SETTINGS, roster, i)))
    g.add(base + 2.5, 60001, "out", C, data(S.lobby_record(S.MSG_LOBBY_SETTINGS, [("Cat", 483, 3)], 0)))
    for i, who in enumerate((A, B)):
        g.add(base + 5.0, 60001, "out", who, data(S.lobby_record(S.MSG_START_RACE, roster, i)))
    g.add(base + 8.0, 60001, "out", A, data(S.set_countdown(1)))
    g.add(base + 8.0, 60001, "out", B, data(S.set_countdown(1)))
    for k in range(4):                                  # 4 positions from A in one second, each relayed to B
        g.add(base + 10.0 + k * 0.2, 60001, "in", A, pos())
        g.add(base + 10.0 + k * 0.2, 60001, "out", B, fwd(pos()[10:]))
    g.lines.append("[----] not relayed: msg 30 of 4 bytes (not a known race message of that size)")
    g.lines.append("[----] ignored 5 datagram(s) from 2 address(es) with no connection (no answer)")
    g.lines.append("[----] OMP master denied build unknown from 9.9.9.9")
    g.lines.append("[----] datagram from 9.9.9.9:1 failed, dropped: ValueError: x")
    g.add(base + 20.0, 60001, "in", A, data(bytes([14]) + b"\0" * 12))
    g.add(base + 20.0, 60001, "in", B, data(bytes([15]) + b"\0" * 4), prefix="Nov 02 mp[123]: ")
    g.add(base + 21.0, 60001, "in", A, struct.pack("<BII", S.PING, 1, 2))
    return g


def parse(text, **kw):
    tr = T.Traffic(**kw)
    for raw in text.splitlines():
        tr.feed(raw)
    return tr


def rows(tr):
    return {(s, n): r for s, n, r in tr.tables()}


def main():
    g = session()
    tr = parse(g.text())
    r = rows(tr)
    assert tr.lines == len([x for x in g.lines if not x.startswith("[----]")]), tr.lines
    tot = r[("total", "all")]
    assert tot["dgrams in"] + tot["dgrams out"] == tr.lines
    assert tot["seconds"] == 21.0, tot
    # Peak second (base+10): 4 positions in (42 bytes) and 4 relays out.
    assert tot["peak B/s in"] == 4 * 42, tot
    assert tot["peak dgrams/s"] == 8, tot
    assert r[("port", ":60000")]["dgrams in"] == 1 and r[("port", ":60000")]["dgrams out"] == 1
    # Rooms: R1 = A+B (2 players), R2 = C; the master and the first counts are "no room".
    r1, r2, nr = r[("room", "R1")], r[("room", "R2")], r[("room", "no room")]
    assert r1["players"] == 2 and r2["players"] == 1, (r1, r2)
    assert r1["relay fan-out"] == 0.67, r1               # 4 relays out for 6 relayable in (14, 15 not relayed here)
    assert nr["dgrams in"] == 3 and nr["dgrams out"] == 1, nr
    assert r2["dgrams out"] == 1 and r2["dgrams in"] == 0, r2
    assert r[("phone", "1.1.1.1:5001 :60001")]["room"] == "R1"
    assert r[("phone", "3.3.3.3:5003 :60001")]["room"] == "R2"
    # Phases of R1: rosters (lobby), start race (loading), countdown and race, then results.
    ph = {k[1]: v for k, v in r.items() if k[0] == "phase"}
    assert ph["lobby"]["dgrams out"] == 3, ph["lobby"]   # 2 rosters of R1 + the roster of R2
    assert ph["loading"]["dgrams out"] == 2, ph["loading"]
    assert ph["race"]["dgrams in"] == 6 and ph["race"]["dgrams out"] == 6, ph["race"]
    assert ph["results"]["dgrams in"] == 1, ph["results"]  # the ping after both finished/left
    # Message types: a relay names its inner message.
    assert r[("message", "in Data 12 GAME_POS_UPDATE")]["dgrams in"] == 4
    assert r[("message", "out Data 55 relay of 12 GAME_POS_UPDATE")]["dgrams out"] == 4
    assert r[("message", "in Ping")]["dgrams in"] == 1
    # Notes.
    assert tr.ignored == 5 and tr.denied == 1 and tr.failed == 1 and tr.not_relayed == {(30, 4)}
    # --from / --to: only the race second.
    cut = parse(g.text(), start=T.clock("20:00:10"), end=T.clock("20:00:11"))
    assert cut.lines == 8, cut.lines
    # Midnight: a log starting at 23:59:55 keeps counting after 00:00.
    late = parse(session(base=23 * 3600 + 59 * 60 + 55).text())
    assert rows(late)[("total", "all")]["seconds"] == 21.0
    # Printed tables and CSV through the command line.
    with tempfile.TemporaryDirectory() as d:
        log, out = os.path.join(d, "mp.log"), os.path.join(d, "t.csv")
        with open(log, "w") as f:
            f.write(g.text())
        p = subprocess.run([sys.executable, TOOL, log, "--csv", out], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        assert f"rr3_mp_traffic.py v{T.VERSION}" in p.stdout and "R1" in p.stdout and "ignored datagrams" in p.stdout
        with open(out) as f:
            got = list(csv.DictReader(f))
        assert len(got) == len(tr.tables()) and got[0]["section"] == "total", got[0]
        empty = os.path.join(d, "empty.log")
        with open(empty, "w") as f:
            f.write("hello\n")
        p = subprocess.run([sys.executable, TOOL, empty], capture_output=True, text=True)
        assert p.returncode == 1, p
        p = subprocess.run([sys.executable, TOOL, "-"], input=g.text(), capture_output=True, text=True)
        assert p.returncode == 0 and "R2" in p.stdout, p.stderr
    print("rr3_mp_traffic_test: OK")


if __name__ == "__main__":
    main()
