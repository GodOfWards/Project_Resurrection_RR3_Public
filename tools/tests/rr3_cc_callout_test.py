#!/usr/bin/env python3
"""Checks tools/rr3_cc_server.py v6.12 --update-callout (issue #783 option A,
analysis/update-required.md) with made-up requests (no game):
- tools/rr3-update-callout.example.json parses (version 57, Android builds
  below 57); bad files are refused (version, text, unknown keys, targets and
  window checked as one --news message);
- the 10715 reply reads back as the game's reader 0x13c11f0 does: u32 number
  (10000 + version), u32 length + text;
- the request's first word (the last number the phone stored, at least 7469)
  below the number gets the reply; equal or above, or a payload shorter than
  4 bytes, gets none; a higher version answers again;
- targets: b55 yes, b57 no, an iOS label no, the start/end window;
- a missing file answers nothing, a bad file keeps the last good callout,
  a changed file is read again;
- through answer_for: 10715 is answered only with the option and a match,
  the log line names it; status() and /prr/api/status "update_callout".

Usage: python3 tools/tests/rr3_cc_callout_test.py
"""
import json
import os
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402

EXAMPLE = os.path.join(HERE, "..", "rr3-update-callout.example.json")
NOW = 1794000000
B55, B57, IOS = "PRR b55-stable", "PRR b57-stable", "PRR i09-alpha"


def read_callout(r):
    """Read a 10715 reply as 0x13c11f0 does: u32 number, u32 len, text."""
    number, n = struct.unpack_from("<II", r, 0)
    assert len(r) == 8 + n, (len(r), n)
    return number, r[8:].decode()


def seen(v):
    """A 10715 request: u32 max(seen, 7469), then a string (not read)."""
    return blob.u32(v) + blob.string("en")


# --- the file ----------------------------------------------------------------
ex = server.update_callout_parse(json.load(open(EXAMPLE)))
assert ex["version"] == 57 and "site.example.org/update" in ex["text"], ex
assert ex["targets"] == {"build_below": 57, "platform": "android"}, ex


def bad(d, word):
    try:
        server.update_callout_parse(d)
    except ValueError as e:
        assert word in str(e), (word, e)
    else:
        raise AssertionError(f"accepted: {d}")


bad([], "object")
bad({"text": "t"}, "version")
bad({"version": 0, "text": "t"}, "version")
bad({"version": True, "text": "t"}, "version")
bad({"version": server.UPDATE_CALLOUT_VERSION_MAX, "text": "t"}, "version")
bad({"version": 57}, "text")
bad({"version": 57, "text": " "}, "text")
bad({"version": 57, "text": "t" * 501}, "longer")
bad({"version": 57, "text": "t", "title": "x"}, "unknown")
bad({"version": 57, "text": "t", "targets": {"build": 57}}, "targets")
bad({"version": 57, "text": "t", "start": 20, "end": 10}, "end")

# --- replies -----------------------------------------------------------------
d = tempfile.mkdtemp()
f = os.path.join(d, "callout.json")
logs, clock = [], [0.0]
uc = server.UpdateCallout(f, log=logs.append, clock=lambda: clock[0])
assert uc.reply(seen(7469), 1, B55, False, NOW) == (None, "") and "no file" in logs[-1], logs
assert uc.status() is None
json.dump(json.load(open(EXAMPLE)), open(f, "w"))
clock[0] += 2
r, info = uc.reply(seen(7469), 1, B55, False, NOW)
assert read_callout(r) == (10057, ex["text"]) and info == "update callout 57", (r, info)
assert "version 57 (sent as 10057)" in logs[-1], logs
assert uc.reply(seen(10056), 2, B55, False, NOW)[0] is not None      # an older callout seen
assert uc.reply(seen(10057), 3, B55, False, NOW) == (None, "update callout: seen 10057")
assert uc.reply(seen(20000), 3, B55, False, NOW)[1] == "update callout: seen 20000"
assert uc.reply(b"\x01", 3, B55, False, NOW) == (None, "update callout: request not read")
assert uc.reply(seen(7469), 4, B57, False, NOW) == (None, "")         # b57: not targeted
assert uc.reply(seen(7469), 5, IOS, True, NOW) == (None, "")          # iPhone: not targeted
assert uc.reply(seen(7469), 6, "", False, NOW)[0] is not None         # no label counts as below
assert uc.status() == {"version": 57, "sent": 3}, uc.status()

json.dump({"version": 58, "text": "b58", "start": NOW + 10, "end": NOW + 20}, open(f, "w"))
clock[0] += 2
assert uc.reply(seen(10057), 1, B57, False, NOW) == (None, "")        # before start
r, _ = uc.reply(seen(10057), 1, B57, False, NOW + 10)                 # no targets: everyone
assert read_callout(r) == (10058, "b58"), r
assert uc.reply(seen(10057), 1, B57, False, NOW + 20) == (None, "")   # end
assert uc.status() == {"version": 58, "sent": 1}, uc.status()         # new version: count again

open(f, "w").write("{bad json, and a longer file")
clock[0] += 2
uc.refresh()
assert "not used" in logs[-1] and "version 58" in logs[-1], logs
assert uc.callout["version"] == 58                                    # last good kept
os.remove(f)
clock[0] += 2
assert uc.reply(seen(7469), 1, B55, False, NOW) == (None, "") and uc.status() is None

# --- through answer_for ------------------------------------------------------
key = server.load_server_key(os.path.join(d, "server.key"))
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"),
                     usernames_path=os.path.join(d, "usernames.json"))


def request(*subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", "aaaaaaaaaaaaaab1",
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


server.answer_for(request((10459, 1603, blob.u32(0))), times)          # gets a member id
sync = request((10715, 3443, seen(7469)), (10739, 4188, blob.u32(0)))
reply, info = server.answer_for(sync, times, build=B55)
assert reply is None and "update callout" not in info, info           # option off: as before
json.dump(json.load(open(EXAMPLE)), open(f, "w"))
server.UPDATE_CALLOUT[0] = server.UpdateCallout(f, log=logs.append)
try:
    reply, info = server.answer_for(sync, times, build=B55)
    assert reply is not None and "(update callout 57)" in info, info
    p = payloads(reply)
    assert read_callout(p[0]) == (10057, ex["text"]) and p[1] == b"", p
    reply, info = server.answer_for(sync, times, build=B57)
    assert reply is None, info
    reply, info = server.answer_for(request((10715, 3443, seen(10057))), times, build=B55)
    assert reply is None and "seen 10057" in info, info

    class Live:
        since = NOW

        def online(self, now, s=300):
            return 0

        def players_today(self, now):
            return 0

    class Store:
        def settled_on(self, day):
            return 0
    st = server.status_answer(Store(), Live(), NOW)[0]
    assert st["update_callout"] == {"version": 57, "sent": 1}, st
finally:
    server.UPDATE_CALLOUT[0] = None
st = server.status_answer(Store(), Live(), NOW)[0]
assert "update_callout" not in st, st                                 # without the option: as before

print("all checks passed")
