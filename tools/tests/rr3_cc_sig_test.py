#!/usr/bin/env python3
"""Checks the APK signature label of tools/rr3_cc_server.py v5.11-v5.29 and
rr3_cc_blob.py (issue #143, docs/apk-signature-label.md) with made-up
requests (no game; HTTP only on 127.0.0.1):
- header() reads "sig:<64 hex>" as the digest, "sig:none" or a bad digest
  as "none", and no "sig:" string as "" (today's APKs, which send the
  MAC 02:00:00:00:00:00);
- a "sig:" string is never taken for the Android id or the Synergy id, so
  the player key is the same with and without it;
- apk_label(): the trusted key's name, other, unknown; trusted_digest() accepts the
  keytool form (upper case with colons) and refuses a bad one;
- over HTTP the log line carries "apk devel" / "apk other" / "apk
  unknown", and the answer is the same in all three cases (log only);
- v5.13 --shadow-other: a player whose latest request is "other" is
  shadowed: another player gets none of their leaderboard rows (10477,
  10516), ghosts (10476) or mail (10459), and they mail nobody; they still
  see all of it themselves; a devel or unknown request makes them visible
  again; the list survives a restart; without --shadow-other nothing is
  hidden; the log line says "(shadowed)";
- v5.29 --trusted-sigs FILE: each key logs its own name ("apk devel",
  "apk tom"), --trusted-sig keys log "apk trusted", the file wins for a
  digest in both; bad files (wrong field count, bad digest, bad or
  reserved name, a digest twice) are refused; an edited file is picked up
  without a restart, and a file broken later keeps the old list.

Usage: python3 tools/tests/rr3_cc_sig_test.py
"""
import contextlib
import hashlib
import http.client
import http.server
import io
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change

A = "aaaaaaaaaaaaaaaa"
DEVEL = hashlib.sha256(b"devel's certificate").hexdigest()
OTHER = hashlib.sha256(b"someone else's certificate").hexdigest()
MAC = "02:00:00:00:00:00"


def request(device, android_id=A):
    """A sync request whose first device string is `device` (the MAC slot),
    with a 10459 mail request (answered with no mail)."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in (device, android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    p = blob.u32(0)
    return blob.wrap(blob.wrap(h + blob.u32(10459, 1603, 0, len(p)) + p, 1), 2)


def head(device):
    return blob.header(blob.unwrap(request(device))[0])


# header(): the sig field, and nothing else changes
assert head("sig:" + DEVEL)["sig"] == DEVEL
assert head("sig:none")["sig"] == "none"
assert head("sig:" + DEVEL.upper())["sig"] == "none"          # the APK sends lower case
assert head("sig:" + DEVEL[:16])["sig"] == "none"
assert head(MAC)["sig"] == ""
for device in (MAC, "sig:" + DEVEL, "sig:none"):
    h = head(device)
    assert h["android_id"] == A and h["synergy_id"] == "1234567890123", (device, h)
# the header still ends where the -1 is: subsyncs are found
assert [s[0] for s in blob.subsyncs(blob.unwrap(request("sig:" + DEVEL))[0])] == [10459]

# player key: the same with and without the label
key = server.load_server_key(os.path.join(tempfile.mkdtemp(), "server.key"))
keys = {server.player_key(blob.unwrap(request(d))[0], key) for d in (MAC, "sig:" + DEVEL, "sig:none")}
assert len(keys) == 1 and "unknown" not in keys, keys

# labels and --trusted-sig values
trusted = {DEVEL: "devel"}
assert server.apk_label(DEVEL, trusted) == "devel"
assert server.apk_label(OTHER, trusted) == f"other (sig {OTHER[:8]}..)"
assert server.apk_label("none", trusted) == "other (sig:none)"
assert server.apk_label("", trusted) == "unknown"
assert server.apk_label(DEVEL, {}) == f"other (sig {DEVEL[:8]}..)"
assert server.apk_label(DEVEL, None) == f"other (sig {DEVEL[:8]}..)"
keytool = ":".join(DEVEL[i:i + 2] for i in range(0, 64, 2)).upper()
assert server.trusted_digest(keytool) == DEVEL
assert server.trusted_digest(DEVEL) == DEVEL
assert server.trusted_digest(DEVEL[:-2]) is None
assert server.trusted_digest("x" * 64) is None

# over HTTP: the label is in the log line, the answer doesn't change
d = tempfile.mkdtemp()
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, trusted=trusted))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]
replies = {}
with contextlib.redirect_stdout(io.StringIO()) as log:
    for device in ("sig:" + DEVEL, "sig:" + OTHER, "sig:none", MAC):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request("POST", "/CC_Sync.php", request(device))
        r = c.getresponse()
        replies[device] = (r.status, len(r.read()))
        c.close()
httpd.shutdown()
lines = [line for line in log.getvalue().splitlines() if "POST /CC_Sync.php" in line]
assert len(lines) == 4, log.getvalue()
for line, label in zip(lines, ("apk devel subsyncs", f"apk other (sig {OTHER[:8]}..) subsyncs",
                               "apk other (sig:none) subsyncs", "apk unknown subsyncs")):
    assert label in line, (label, line)
assert len(set(replies.values())) == 1 and replies[MAC][0] == 200, replies

# v5.13: --shadow-other
import struct  # noqa: E402

EVENT = 65371
S, V = "5555555555555555", "7777777777777777"      # shadowed player, viewer


def sync(android_id, *subs):
    """A request with the given (type, type2, payload) subsyncs."""
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(x) for x in (MAC, android_id, "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    return blob.wrap(blob.wrap(h + b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs), 1), 2)


def result(ms):
    p = blob.u32(1) + blob.RACE_RECORD.pack(7469, EVENT, blob.MODE_TIME_TRIAL, 0, 0, 0, ms,
                                            0, 0, 483, 0, 50.0, 0, 0, 0, 0, 0)
    return (10451, 4933, p)


LB = (10477, 3573, blob.u32(0, 1, EVENT, 1, 1, 0, 0))


def answers(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def board(android_id, shadow=None):
    """(player count, names) of the event's leaderboard as android_id sees it."""
    lb = answers(server.answer_for(sync(android_id, LB), t, shadow=shadow)[0])[0]
    _me, _best, total, n = struct.unpack_from("<iIII", lb)
    return total, n


d = tempfile.mkdtemp()
shadow_file = os.path.join(d, "shadowed.json")


def new_times(on=True):
    return server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                        members_path=os.path.join(d, "members.json"), mail=server.Mail(os.path.join(d, "mail.json")),
                        shadow_path=shadow_file, shadow_other=on)


t = new_times()
server.answer_for(sync(V, result(61000)), t, shadow=False)          # V: unknown APK
_, info = server.answer_for(sync(S, result(60000)), t, shadow=True)  # S: other APK, faster
kv, ks = (server.player_key(blob.unwrap(sync(x))[0], key) for x in (V, S))
assert ks in t.shadowed and kv not in t.shadowed
assert t.data[str(EVENT)][ks]["time_ms"] == 60000                    # still stored
assert not t.mail.data.get(kv), t.mail.data                          # S mailed nobody
assert board(V, shadow=False) == (1, 1)                               # V doesn't see S
assert board(S, shadow=True) == (2, 2)                                # S sees both
t.mail.add(kv, EVENT, ks, 60000, 483)                                 # a mail from S, from before
mail = answers(server.answer_for(sync(V, (10459, 1603, blob.u32(0))), t, shadow=False)[0])[0]
assert struct.unpack_from("<I", mail)[0] == 0, mail[:8].hex()
g = server.Ghosts(os.path.join(d, "ghosts"), None)
ms = t.members[ks]
g.ghosts[f"{ms}_{EVENT}"] = dict(lap_ms=60000, car=483, ghost_id="x", date="2026-10-27")
with open(os.path.join(g.dir, f"{ms}_{EVENT}.bin"), "wb") as f:
    f.write(b"ghost")
want = blob.u32(ms, EVENT, server.NO_CAR)
assert server.ghost_reply(want, t.members[kv], t, g)[0] == blob.u32(0)        # V: none
assert server.ghost_reply(want, ms, t, g)[0] != blob.u32(0)                   # S: own ghost
assert new_times().shadowed == {ks}                                            # survives a restart
assert board(S, shadow=False) == (2, 2) and ks not in t.shadowed              # devel/unknown: visible
assert board(V) == (2, 2)
t = new_times(on=False)
t.set_shadowed(ks, True)
assert board(V) == (2, 2)                                                      # option off: nothing hidden

# the log line
t = new_times()
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, t, trusted=trusted))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
with contextlib.redirect_stdout(io.StringIO()) as log:
    for device in ("sig:" + OTHER, "sig:" + DEVEL, MAC):
        c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        c.request("POST", "/CC_Sync.php", request(device))
        c.getresponse().read()
        c.close()
httpd.shutdown()
lines = [x for x in log.getvalue().splitlines() if "POST" in x]
assert "(shadowed)" in lines[0] and "(shadowed)" not in lines[1] + lines[2], lines

# v5.29: --trusted-sigs FILE with names
import time  # noqa: E402

TOM = hashlib.sha256(b"tom's certificate").hexdigest()
f = os.path.join(d, "trusted-sigs.txt")
open(f, "w").write(f"# trusted keys\ndevel {DEVEL}\n\ntom   {TOM.upper()}  # own-key builds\n")
ts = server.TrustedSigs([OTHER], f)
assert len(ts) == 3 and ts.names() == "devel, tom, trusted", ts.names()
assert server.apk_label(DEVEL, ts) == "devel"
assert server.apk_label(TOM, ts) == "tom"
assert server.apk_label(OTHER, ts) == "trusted"                   # --trusted-sig: no name
assert server.apk_label("none", ts) == "other (sig:none)" and server.apk_label("", ts) == "unknown"
assert server.TrustedSigs([DEVEL], f).get(DEVEL) == "devel"         # the file's name wins
assert server.TrustedSigs([DEVEL]).names() == "trusted"
assert not server.TrustedSigs()                                     # empty: no trusted key
for bad in (f"devel {DEVEL} x\n", "devel 1234\n", f"other {TOM}\n", f"otherkey {TOM}\n",
            f"unknown {TOM}\n", f"to m {TOM}\n", f"a {DEVEL}\nb {DEVEL}\n", f"x/y {TOM}\n"):
    g = os.path.join(d, "bad.txt")
    open(g, "w").write(bad)
    try:
        server.TrustedSigs((), g)
        raise AssertionError(bad)
    except ValueError:
        pass
# edited file: picked up without a restart; broken later: old list kept
with contextlib.redirect_stdout(io.StringIO()) as log:
    open(f, "w").write(f"devel {DEVEL}\n")
    os.utime(f, (time.time() + 5, time.time() + 5))
    ts.checked = 0
    assert ts.get(TOM) is None and ts.get(DEVEL) == "devel"
    open(f, "w").write("broken line here\n")
    os.utime(f, (time.time() + 10, time.time() + 10))
    ts.checked = 0
    assert ts.get(DEVEL) == "devel"
assert "re-read" in log.getvalue() and "keeping the old list" in log.getvalue(), log.getvalue()
# over HTTP: the names are in the log lines
open(f, "w").write(f"devel {DEVEL}\ntom {TOM}\n")
ts = server.TrustedSigs((), f)
t = new_times(on=False)
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, t, trusted=ts))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
with contextlib.redirect_stdout(io.StringIO()) as log:
    for device in ("sig:" + DEVEL, "sig:" + TOM, "sig:" + OTHER):
        c = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        c.request("POST", "/CC_Sync.php", request(device))
        c.getresponse().read()
        c.close()
httpd.shutdown()
lines = [x for x in log.getvalue().splitlines() if "POST" in x]
for line, label in zip(lines, ("apk devel subsyncs", "apk tom subsyncs", f"apk other (sig {OTHER[:8]}..)")):
    assert label in line, (label, line)
print("all checks passed")
