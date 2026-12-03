#!/usr/bin/env python3
"""Checks tools/rr3_build_policy.py v1.5 (issues #242, #332, #1310):
- BuildAllowlist: exact labels only; comments and blank lines skipped; a
  bad label or a missing file at start raises; after start a missing or
  bad file denies every build (fail closed) and a fixed file allows again;
  log and clock are injected (no globals);
- BuildGate.check: a listed label is allowed and remembered for the key;
  an unlisted one is denied; a report without a label is denied; no
  report reuses the key's remembered label (cached=True) until cache_s
  passes without use; "unknown"/None keys are never cached; a remembered
  label taken off the list is denied; cache_max drops the oldest key;
- BuildGate.check_cached (MP game port): only a remembered, still listed
  label;
- rr3_mp_server v0.18: the game port answers Init only from an IP the
  master allowed; master denies a hello without an allowed label;
- v1.1 AdmitFile: a writer gate's admit() is seen by another gate reading
  the same file (another process); entries expire after ttl_s; a
  delisted build is denied; a broken or missing file admits nobody; an
  unchanged entry is not rewritten within write_s; ip_key() maps
  ::ffff:1.2.3.4 to 1.2.3.4 and lower-cases IPv6;
- v1.3 Blocklist (issue #332): a missing file blocks nobody; member and
  ip rules (single, range, IPv6, IPv4-mapped), comments, case; a bad line
  is logged and skipped, the rest applies; a changed file is re-read
  after refresh_s (log line), a removed one blocks nobody again; an
  unreadable one keeps the last rules;
- rr3_mp_server v0.21: a blocked IP gets no answer on either port and
  loses its connection; a blocked member id (message 29) is dropped on
  the game port and never joins a room; others are unchanged.
- v1.5 (#1310) MP-only rules: ``mp member N`` / ``mp ip …`` (ranges, IPv6,
  case) are read, counted apart ("…, N mp-only rule(s)" in describe() and
  the reload line) and match only with mp=True, named "mp member N" /
  "mp ip …"; a plain rule wins over an mp one; group coverage applies to
  mp member rules; plain rules and the junk lines are unchanged (``mp``
  alone, ``mp ban …``, ``mp mp member …`` are skipped too); a mixed file
  reloads; rr3_mp_server v0.53 refuses on mp rules (ip on both ports,
  member at 29) while a CC-side (mp=False) list does not.

Usage: python3 tools/tests/rr3_build_policy_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_build_policy as P  # noqa: E402
import rr3_mp_server as mp  # noqa: E402


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def main():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "allow.txt")
        clock, logs = Clock(), []
        write(path, "# comment\n\nPRR b47-beta\nPRR b50-stable\n")
        al = P.BuildAllowlist(path, refresh_s=1, clock=clock, log=logs.append)
        assert al.count == 2
        assert al.allows("PRR b47-beta") and not al.allows("PRR b47-alpha")
        assert not al.allows(" PRR b47-beta") and not al.allows(None)

        # iOS labels (v1.2, #299)
        assert P.BUILD_TAG_RE.match("PRR i01-alpha") and not P.BUILD_TAG_RE.match("PRR x01-alpha")
        assert P.BUILD_TAG_TEXT_RE.findall("14.0.1 [PRR i01-alpha]") == ["PRR i01-alpha"]
        write(os.path.join(d, "ios.txt"), "PRR i01-alpha\n")
        ios = P.BuildAllowlist(os.path.join(d, "ios.txt"), log=logs.append)
        assert ios.allows("PRR i01-alpha") and not ios.allows("PRR b01-alpha")

        # start-up errors raise
        for bad in ("PRR b4-beta\n", "nonsense\n"):
            write(os.path.join(d, "bad.txt"), bad)
            try:
                P.BuildAllowlist(os.path.join(d, "bad.txt"), log=logs.append)
                raise AssertionError("bad file accepted")
            except ValueError:
                pass
        try:
            P.BuildAllowlist(os.path.join(d, "none.txt"), log=logs.append)
            raise AssertionError("missing file accepted")
        except ValueError:
            pass

        # reload, fail closed, recover
        write(path, "PRR b48-beta\n")
        assert al.allows("PRR b47-beta"), "reloaded before refresh_s"
        clock.t += 1.1
        assert al.allows("PRR b48-beta") and not al.allows("PRR b47-beta")
        assert any("reloaded" in m for m in logs), logs
        os.remove(path)
        clock.t += 1.1
        assert not al.allows("PRR b48-beta") and al.count == 0
        assert any("denying every build" in m for m in logs), logs
        write(path, "PRR b48-beta\nPRR b47-beta\n")
        clock.t += 1.1
        assert al.allows("PRR b48-beta")

        # the gate
        gate = P.BuildGate(al, cache_s=900, cache_max=3, clock=clock)
        assert gate.check("k1", "PRR b48-beta", True) == (True, "PRR b48-beta", False)
        assert gate.check("k2", "PRR b49-beta", True) == (False, "PRR b49-beta", False)
        assert gate.check("k1", None, True) == (False, None, False), "report without label"
        assert gate.check("k1", None, False) == (True, "PRR b48-beta", True), "cached"
        assert gate.check("k2", None, False) == (False, None, False), "denied label not cached"
        clock.t += 800
        assert gate.check("k1", None, False)[0], "use refreshes the cache"
        clock.t += 901
        assert gate.check("k1", None, False) == (False, None, False), "cache expiry"
        for k in ("unknown", None):
            gate.check(k, "PRR b48-beta", True)
            assert gate.check(k, None, False) == (False, None, False)
        gate.check("k1", "PRR b47-beta", True)
        write(path, "PRR b48-beta\n")
        clock.t += 1.1
        assert gate.check("k1", None, False) == (False, "PRR b47-beta", True), "delisted"
        for k in ("a", "b", "c", "d"):
            gate.check(k, "PRR b48-beta", True)
        assert gate.recall("k1") is None and gate.recall("a") is None and gate.recall("d")
        assert gate.check_cached("d") == (True, "PRR b48-beta")
        assert gate.check_cached("zz") == (False, None)
        assert gate.allows("PRR b48-beta") and gate.check_label("PRR b48-beta") and gate.count == 1

        # MP v0.18: the game port admits only IPs the master allowed
        gate = P.BuildGate(al, clock=clock)
        master = mp.Server("master", game_host="10.0.0.1", build_policy=gate)
        game = mp.Server("game", build_policy=gate)
        init = struct.pack("<BII", mp.INIT, 2, 7)
        phone_m, phone_g = ("1.2.3.4", 5000), ("1.2.3.4", 5001)
        assert game.answer(init, phone_g) == [], "game port before the master"
        hello = (struct.pack("<BIII", 25, 31, 0, 7469) + mp.string("RR3 [PRR b48-beta]")
                 + struct.pack("<III", 1, 2, 3))
        bad = (struct.pack("<BIII", 25, 31, 0, 7469) + mp.string("RR3 [PRR b11-beta]")
               + struct.pack("<III", 1, 2, 3))
        data = lambda pay: struct.pack("<BIBI", mp.DATA, 7, 0x04, 0) + pay  # noqa: E731
        other = ("5.6.7.8", 5000)
        master.answer(init, other)
        assert len(master.answer(data(bad), other)) == 1, "denied hello: DataAck only"
        assert game.answer(init, ("5.6.7.8", 5001)) == []
        master.answer(init, phone_m)
        assert len(master.answer(data(hello), phone_m)) == 2, "allowed hello: DataAck + list"
        assert game.answer(init, phone_g) == [struct.pack("<BI", mp.INIT_ACK, 7)]
        assert mp.Server("game").answer(init, ("9.9.9.9", 1)), "no allowlist: unchanged"

        # v1.1: admit file shared between processes
        assert P.ip_key("::ffff:1.2.3.4") == "ip:1.2.3.4" == P.ip_key(" 1.2.3.4 ")
        assert P.ip_key("2001:DB8:0::1") == "ip:2001:db8::1" and P.ip_key("junk") == "ip:junk"
        wall, logs = Clock(), []
        admit = os.path.join(d, "admit.json")
        writer = P.BuildGate(al, clock=clock, admit_file=P.AdmitFile(admit, clock=wall, log=logs.append))
        reader = P.BuildGate(al, clock=clock, admit_file=P.AdmitFile(admit, clock=wall, log=logs.append))
        assert reader.check_cached("ip:1.2.3.4") == (False, None), "no file yet"
        writer.admit("ip:1.2.3.4", "PRR b48-beta")
        assert reader.check_cached("ip:1.2.3.4") == (True, "PRR b48-beta")
        assert reader.check_cached("ip:9.9.9.9") == (False, None)
        stamp = os.stat(admit).st_mtime_ns
        wall.t += 10
        writer.admit("ip:1.2.3.4", "PRR b48-beta")
        assert os.stat(admit).st_mtime_ns == stamp, "rewritten within write_s"
        writer.admit("ip:1.2.3.4", "PRR b47-beta")
        assert reader.check_cached("ip:1.2.3.4") == (False, "PRR b47-beta"), "delisted build"
        writer.admit("ip:1.2.3.4", "PRR b48-beta")
        wall.t += 901
        assert reader.check_cached("ip:1.2.3.4") == (False, None), "expired"
        writer.admit("ip:5.5.5.5", "PRR b48-beta")
        assert "ip:1.2.3.4" not in open(admit).read(), "expired entries pruned"
        write(admit, "{broken")
        assert reader.check_cached("ip:5.5.5.5") == (False, None)
        assert any("nobody admitted" in m for m in logs), logs
        writer.admit("ip:5.5.5.5", "PRR b48-beta")
        assert reader.check_cached("ip:5.5.5.5")[0], "writer recovers a broken file"
        os.remove(admit)
        assert reader.check_cached("ip:5.5.5.5") == (False, None), "missing file"
        # v1.3 Blocklist (#332)
        bpath = os.path.join(d, "blocklist.txt")
        clock, logs = Clock(), []
        bl = P.Blocklist(bpath, refresh_s=1, clock=clock, log=logs.append)
        assert bl.counts == (0, 0) and bl.ip("1.2.3.4") is None and bl.member(900025) is None, "no file"
        assert logs == [], logs
        write(bpath, "# admin list\n\nmember 900025   # cheated\nMEMBER 7\nip 203.0.113.7  # flood\n"
                     "ip 198.51.100.0/24\nip 2001:db8::/32\nip ::ffff:192.0.2.9\n"
                     "member x\nmember 0\nip 300.1.1.1\nban 1.2.3.4\nip 1.2.3.4 extra\n")
        clock.t += 1
        assert bl.counts == (2, 4), bl.counts
        assert bl.member(900025) == "member 900025" and bl.member("7") == "member 7"
        assert bl.member(1026) is None and bl.member(None) is None and bl.member("junk") is None
        assert bl.ip("203.0.113.7") == "ip 203.0.113.7" and bl.ip("203.0.113.8") is None
        assert bl.ip("198.51.100.200") == "ip 198.51.100.0/24"
        assert bl.ip("::ffff:198.51.100.1") == "ip 198.51.100.0/24", "IPv4-mapped address"
        assert bl.ip("2001:db8:1::5") == "ip 2001:db8::/32" and bl.ip("2001:db9::1") is None
        assert bl.ip("192.0.2.9") == "ip 192.0.2.9", "IPv4-mapped rule"
        assert bl.ip("junk") is None and bl.ip("") is None
        bad = sorted(int(m.split("line ")[1].split()[0]) for m in logs if "not understood" in m)
        assert bad == [9, 10, 11, 12, 13], logs
        assert any("reloaded blocklist" in m and "2 member(s), 4 ip rule(s), 0 mp-only rule(s)" in m
                   for m in logs), logs
        write(bpath, "member 99\n")
        assert bl.member(900025) == "member 900025", "not re-read before refresh_s"
        clock.t += 1
        assert bl.member(900025) is None and bl.member(99) == "member 99" and bl.ip("203.0.113.7") is None
        os.chmod(bpath, 0)
        if not os.access(bpath, os.R_OK):           # (root can still read it)
            clock.t += 1
            os.utime(bpath, None)
            assert bl.member(99) == "member 99", "unreadable: last rules kept"
            assert any("keeping the last rules" in m for m in logs), logs
        os.chmod(bpath, 0o600)
        os.remove(bpath)
        clock.t += 1
        assert bl.member(99) is None and bl.counts == (0, 0), "removed file: nobody blocked"
        assert any("removed: nobody blocked" in m for m in logs), logs

        # v1.5 (#1310): mp-only rules, on a CC-side (mp=False) and an MP-side (mp=True) list
        logs_mp = []
        write(bpath, "member 900025\nip 203.0.113.7\nmp member 902048  # MP only\nMP Member 7\n"
                     "mp ip 192.0.2.0/24\nmp ip 2001:db8::/32\nmp ip ::ffff:198.51.100.9\nmp member 900025\n"
                     "mp\nmp ban 1.2.3.4\nmp mp member 5\nmp member 0\nmp ip 300.1.1.1\nmp member 9 extra\n")
        clock.t += 1
        blm = P.Blocklist(bpath, refresh_s=1, clock=clock, log=logs_mp.append, mp=True)
        for b in (bl, blm):
            assert b.counts == (1, 1) and b.mp_count == 6, (b.counts, b.mp_count)
            assert b.describe() == "1 member(s), 1 ip rule(s), 6 mp-only rule(s)", b.describe()
            assert b.member(900025) == "member 900025", "a plain rule wins and stays on both"
            assert b.ip("203.0.113.7") == "ip 203.0.113.7"
        assert bl._members == frozenset({900025}), "CC's _members: plain rules only (#607 hiding)"
        assert bl.member(902048) is None and bl.member(7) is None and bl.ip("192.0.2.5") is None, "CC ignores mp"
        assert bl.ip("2001:db8::1") is None and bl.ip("198.51.100.9") is None
        assert blm.member(902048) == "mp member 902048" and blm.member("7") == "mp member 7"
        assert blm.ip("192.0.2.5") == "mp ip 192.0.2.0/24" and blm.ip("::ffff:192.0.2.5") == "mp ip 192.0.2.0/24"
        assert blm.ip("2001:db8::1") == "mp ip 2001:db8::/32" and blm.ip("198.51.100.9") == "mp ip 198.51.100.9"
        assert blm.member(902049) is None and blm.ip("192.0.3.1") is None and blm.member(5) is None
        bad_mp = sorted(int(m.split("line ")[1].split()[0]) for m in logs_mp if "not understood" in m)
        assert bad_mp == [9, 10, 11, 12, 13, 14], logs_mp
        assert any("reloaded blocklist" in m and "1 member(s), 1 ip rule(s), 6 mp-only rule(s)" in m
                   for m in logs), logs
        # group coverage (#979 D5) for mp member rules: 902049 is linked to 902048
        blm.group = bl.group = lambda m: {902048, 902049} if m in (902048, 902049) else {m}
        assert blm.member(902049) == "mp member 902048" and bl.member(902049) is None
        assert blm.member(1026) is None
        blm.group = bl.group = None
        # reload: mp rules gone, plain ones kept; removed file clears both
        write(bpath, "member 900025\nmp ip 192.0.2.1\n")
        clock.t += 1
        assert blm.member(902048) is None and blm.ip("192.0.2.5") is None and blm.ip("192.0.2.1") == "mp ip 192.0.2.1"
        assert blm.mp_count == 1 and bl.ip("192.0.2.1") is None
        os.remove(bpath)
        clock.t += 1
        assert blm.mp_count == 0 and blm.ip("192.0.2.1") is None and blm.counts == (0, 0)
        assert any("removed: nobody blocked" in m for m in logs_mp), logs_mp

        # rr3_mp_server v0.53 with mp-only rules: refused like plain ones; a CC-side list lets them in
        write(bpath, "mp ip 6.6.6.6\nmp member 900025\n")
        clock.t += 1
        for b, blocked in ((blm, True), (bl, False)):
            master = mp.Server("master", game_host="10.0.0.1", blocklist=b)
            game = mp.Server("game", min_players=2, blocklist=b)
            init = struct.pack("<BII", mp.INIT, 2, 7)
            data = lambda pay, seq=0: struct.pack("<BIBI", mp.DATA, 7, 0x04, seq) + pay  # noqa: E731
            assert (master.answer(init, ("6.6.6.6", 5000)) == []) == blocked, "mp ip: master"
            assert (game.answer(init, ("6.6.6.6", 5001)) == []) == blocked, "mp ip: game port"
            phone = ("5.6.7.8", 5001)
            game.answer(init, phone)
            game.answer(data(struct.pack("<BI", mp.MSG_MEMBER_ID, 900025), 0), phone)
            assert (phone not in game.conns) == blocked, "mp member at 29"

        # rr3_mp_server v0.21 with the blocklist
        write(bpath, "ip 6.6.6.6\nmember 900025\n")
        clock.t += 1
        master = mp.Server("master", game_host="10.0.0.1", blocklist=bl)
        game = mp.Server("game", min_players=2, blocklist=bl)
        init = struct.pack("<BII", mp.INIT, 2, 7)
        data = lambda pay, seq=0: struct.pack("<BIBI", mp.DATA, 7, 0x04, seq) + pay  # noqa: E731
        assert master.answer(init, ("6.6.6.6", 5000)) == [] and not master.conns, "blocked ip: master"
        assert game.answer(init, ("6.6.6.6", 5001)) == [] and not game.conns, "blocked ip: game port"
        assert master.answer(init, ("1.2.3.4", 5000)), "other ip: answered"
        good, bad_phone = ("1.2.3.4", 5001), ("5.6.7.8", 5001)
        for addr, member in ((good, 1001), (bad_phone, 900025)):
            assert game.answer(init, addr) == [struct.pack("<BI", mp.INIT_ACK, 7)]
            game.answer(data(struct.pack("<BI", mp.MSG_MEMBER_ID, member), 0), addr)
            game.answer(data(struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 1, 0, 42), 1), addr)
        assert good in game.conns and bad_phone not in game.conns, "blocked member dropped at 29"
        assert all(bad_phone not in r.players for r in game.rooms.values()), "never joins a room"
        assert any(good in r.players for r in game.rooms.values())
        write(bpath, "ip 1.2.3.4\n")
        clock.t += 1
        assert game.answer(data(b"x", 2), good) == [] and good not in game.conns, "blocked later: dropped"
    print("rr3_build_policy_test: all OK")


if __name__ == "__main__":
    main()
