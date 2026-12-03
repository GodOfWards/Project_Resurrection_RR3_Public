#!/usr/bin/env python3
"""Checks that what tools/rr3_cc_server.py v5.89 keeps in memory stays
bounded under many made-up requests (issue #664: CC grew ~60 MB/h), and
the hourly "mem:" line:
- Friends (v5.89): wrong login codes from 20,000 IPs and 3,000 player
  keys keep at most FRIENDS_IPS_MAX IPs; once their windows pass (15 min
  per key, 1 h per IP, 1 day for friend requests) prune() empties fails,
  ip_fails and sent; a sweep runs at most once every PRUNE_S;
- CloudSaves.checked (v5.89): the check cache keeps SAVE_CHECK_CACHE_MAX
  files, the newest;
- capped since earlier versions (kept here so a change can't lose the cap):
  Times.allow_new IPs (NEW_PLAYER_IPS_MAX), RateLimit IPs, LiveSeen
  players, ghost upload slots (SLOTS_MAX), OMP open matches (MATCH_MAX) and
  settled heads (MATCH_KEEP_S), login sessions per player;
- mem_sizes() finds the dicts / lists / sets of the objects it is given and
  of CC's own objects inside them (Friends.fails, the handler's limiter;
  v6.99, #1353: a plugin's handler state, the attestation plugin's
  gate_cache, when rr3_attest.py is here), with the inner count of a dict
  of containers; mem_line()
  gives rss, threads, gc and sizes; start_mem(.., 0) starts nothing;
- --mem-s is accepted by the argument parser (default MEM_S).

Usage: python3 tools/tests/rr3_cc_memory_test.py
"""
import contextlib
import io
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402

FAILS = []


def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def quiet(*_a, **_k):
    pass


def friends_test():
    f = server.Friends()
    now = 1_000_000.0
    for i in range(20000):
        f.check_login(f"k{i % 3000}", 1000 + i % 3000, "0" * 32, f"10.{i // 65536}.{i // 256 % 256}.{i % 256}",
                      now + i * 0.01)
    check(f"ip_fails capped at FRIENDS_IPS_MAX ({len(f.ip_fails)})", len(f.ip_fails) <= server.FRIENDS_IPS_MAX)
    check(f"fails: one entry per key at most ({len(f.fails)})", len(f.fails) <= 3000)
    for i in range(50):
        f.act("request", f"s{i}", f"t{i}", now)
    check("sent counted", len(f.sent) == 50)
    f.prune(now + 400, force=True)
    check("prune keeps counters still in their window", len(f.fails) > 0 and len(f.ip_fails) > 0)
    f.prune(now + 200 + server.LOGIN_LOCK_S + 1, force=True)
    check("fails empty after LOGIN_LOCK_S", not f.fails)
    check("ip_fails still kept inside the hour", len(f.ip_fails) > 0)
    f.prune(now + 200 + 3600 + 1, force=True)
    check("ip_fails empty after 1 h", not f.ip_fails)
    check("sent kept inside the day", len(f.sent) == 50)
    f.next_prune = 0.0
    f.check_login("x", 1, "0" * 32, "10.9.9.9", now + 86401)       # a sweep through the normal path
    check("sent empty after a day (swept by check_login)", not f.sent)
    f.fails["late"] = [now]
    f.check_login("y", 2, "0" * 32, "10.9.9.8", now + 86402)      # within PRUNE_S: no sweep
    check("no second sweep within PRUNE_S", "late" in f.fails)
    for i in range(30):
        f.new_session("p", now + i)
    check("sessions per player capped", len(f.sessions) <= server.SESSIONS_PER_PLAYER)


def cloud_save_test(tmp):
    old = server.SAVE_CHECK_CACHE_MAX
    server.SAVE_CHECK_CACHE_MAX = 40
    try:
        saves = server.CloudSaves(os.path.join(tmp, "saves"), "http://x")
        folder = os.path.join(tmp, "files")
        os.makedirs(folder)
        for i in range(100):
            with open(os.path.join(folder, f"f{i}.bin"), "wb") as fh:
                fh.write(b"junk %d" % i)
            with saves.lock:
                saves.checked(folder, f"f{i}.bin")
        check(f"check cache capped ({len(saves.check_cache)})", len(saves.check_cache) == 40)
        check("check cache keeps the newest", os.path.join(folder, "f99.bin") in saves.check_cache
              and os.path.join(folder, "f0.bin") not in saves.check_cache)
    finally:
        server.SAVE_CHECK_CACHE_MAX = old


def older_caps_test(tmp):
    old = server.NEW_PLAYER_IPS_MAX
    server.NEW_PLAYER_IPS_MAX = 500
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            times = server.Times(os.path.join(tmp, "times.json"), "PRR", "", 0)
        for i in range(2000):
            times.allow_new(f"key{i}", f"ip{i}", 1000.0 + i)
        check(f"Times.new_by_ip capped ({len(times.new_by_ip)})", len(times.new_by_ip) <= 500)
    finally:
        server.NEW_PLAYER_IPS_MAX = old
    rl = server.RateLimit(n=5, window=60, ips_max=300)
    for i in range(3000):
        rl.allow(f"ip{i}", float(i))
    check(f"RateLimit IPs capped ({len(rl.hits)})", len(rl.hits) <= 300)
    live = server.LiveSeen(keys_max=200)
    for i in range(3000):
        live.seen(1000 + i, None, time.time())
    check(f"LiveSeen capped ({len(live.last)})", len(live.last) <= 200)
    with contextlib.redirect_stdout(io.StringIO()):
        ghosts = server.Ghosts(os.path.join(tmp, "ghosts"), "http://x")
        for i in range(server.SLOTS_MAX * 2):
            ghosts.new_slot(f"p{i}", 1000 + i, "x")
    check(f"ghost slots capped ({len(ghosts.slots)})", len(ghosts.slots) <= server.SLOTS_MAX)
    store = server.OmpStore(log=quiet)
    now = 2_000_000
    for i in range(server.MATCH_MAX + 300):
        store.started(1, [(10 * i + 1, 5), (10 * i + 2, 6)], 7000 + i, 3, 2, now + i)
    check(f"OMP open matches capped ({len(store.open)})", len(store.open) <= server.MATCH_MAX)
    check(f"OMP settled heads kept ({len(store.recent)})", len(store.recent) >= 300)
    store.started(1, [(99991, 5), (99992, 6)], 1, 3, 2, now + 2 * server.MATCH_KEEP_S + 10_000)
    check(f"OMP settled heads expire after MATCH_KEEP_S ({len(store.recent)})",
          len(store.recent) <= server.MATCH_MAX + 1)


def mem_line_test():
    f = server.Friends()
    f.fails["k"] = [1.0, 2.0]

    import argparse

    class Holder:
        pass
    h = Holder()
    h.friends = f
    h.other = argparse.Namespace(big=[1, 2, 3])
    try:
        import rr3_attest                       # v6.99 (#1353): an optional plugin
    except ImportError:
        rr3_attest = None
    handler = server.make_handler(None, 200, plugins=[rr3_attest.CCAttest(server)] if rr3_attest else [])
    roots = {"friends": f, "handler": handler.mem_state, "x": {"a": {1: 2, 3: 4}, "b": [1]}}
    sizes = server.mem_sizes(roots)
    check("mem_sizes: friends.fails found", sizes.get("friends.fails") == (1, 2))
    check("mem_sizes: a dict root and its inner count", sizes.get("x") == (2, 3))
    if rr3_attest:
        check("mem_sizes: the plugin's handler.gate_cache found", "handler.gate_cache" in sizes)
    else:
        check("mem_sizes: no plugin, no handler.gate_cache", "handler.gate_cache" not in sizes)
    check("mem_sizes: handler limiter's hits found (one level down)", "handler.limiter.hits" in sizes)
    sizes2 = server.mem_sizes({"h": h})
    check("mem_sizes: CC's objects inside a root are walked", "h.friends.fails" in sizes2)
    check("mem_sizes: objects of other modules are not walked", "h.other.big" not in sizes2)
    line = server.mem_line(roots, time.time() - 7200)
    print("     " + line)
    check("mem_line: rss, up, threads, gc, sizes", all(w in line for w in ("rss ", "up 2.0 h", "threads ",
                                                                             "gc ", "sizes: ", "friends.fails 1/2")))
    check("start_mem(.., 0) starts nothing", server.start_mem(roots, 0) is None)
    check("rss_kb reads /proc (Linux)", server.rss_kb() is None or server.rss_kb() > 0)


def args_test():
    import argparse
    seen = {}
    orig = argparse.ArgumentParser.parse_args

    def grab(self, *a, **k):
        ns = orig(self, ["--mem-s", "120"])
        seen["mem_s"] = ns.mem_s
        raise SystemExit(0)
    argparse.ArgumentParser.parse_args = grab
    try:
        with contextlib.suppress(SystemExit):
            server.main()
    finally:
        argparse.ArgumentParser.parse_args = orig
    check("--mem-s accepted", seen.get("mem_s") == 120)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        friends_test()
        cloud_save_test(tmp)
        older_caps_test(tmp)
        mem_line_test()
        args_test()
    print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
