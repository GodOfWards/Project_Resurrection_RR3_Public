#!/usr/bin/env python3
"""Checks the ghost upload and download of tools/rr3_cc_server.py --answer
(issue #94) with made-up requests (no game; HTTP only on 127.0.0.1):
- each 10695 in a request gets its own key and a URL on the Host asked;
- the PUT to that URL stores the file; an unknown key gets 404;
- 10694 links it: the fastest ghost per member and event is kept;
- 10476 sends it back inline (status 1) with the owner's name; another
  car, another event or no ghost gets status 0; member 0 = the asker;
- 10696 drops the key; keys and ghosts survive a restart;
- v5.42 (issue #357): malformed files get 400 on PUT, a file that doesn't
  match its 10694 link is dropped, stored files that fail move to
  rejected/ at start; real server files pass (optional folder argument);
- v5.45 (issue #143 item 5): with a car list, a ghost whose car is not in
  it is dropped at 10694, and a stored one moves to rejected/ at start.
- v7.03 (threat model 3.1): a sample x or y that is NaN, infinite or
  beyond GHOST_COORD_MAX is refused; positions within +-1000 pass. Run it
  with FOLDER to check that no real ghost fails the new check.

Usage: python3 tools/tests/rr3_cc_ghosts_test.py [FOLDER]
  FOLDER: real ghost files (<member>_<event>.bin + index.json from a
  server's data/ghosts; private, never in the repo). Skipped if absent.
"""
import http.client
import http.server
import os
import struct
import sys
import tempfile
import threading

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.WRITE_AT_ONCE[0] = True     # v6.39 (#1008): this test reads the data files right after a change
from rr3_ghost_sample import make_ghost  # noqa: E402

EVENT, CAR = 65371, 483
G1, G2, G3, G5 = (make_ghost(EVENT, CAR, ms) for ms in (60000, 61000, 50000, 59000))


def request(android_id, *subs):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           "1234567890123", "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    """Reply payloads, one per subsync of the request."""
    plain, _ = blob.unwrap(reply)
    i, out = 28, []                         # status, time, 5 u32 auth block
    while i < len(plain):
        n = struct.unpack_from("<I", plain, i)[0]
        out.append(plain[i + 4:i + 4 + n])
        i += 4 + n
    return out


def slot(p):
    status = struct.unpack_from("<I", p)[0]
    key, i = server.read_string(p, 4)
    url, _ = server.read_string(p, i)
    return status, key, url


def link(key, lap_ms, event=EVENT, car=CAR):
    return 10694, (blob.u32(event) + blob.string(key) + blob.string("ab" * 16)
                   + blob.u32(lap_ms, 7, car) + struct.pack("<4f", 1, 2, 3, 4))


def download(member, event=EVENT, car=server.NO_CAR):
    return 10476, blob.u32(member, event, car, 1)


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
A, B = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb"
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
ghosts = server.Ghosts(os.path.join(d, "ghosts"), None)
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, ghosts))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]


def http_req(method, path, body):
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request(method, path, body, {"Host": f"127.0.0.1:{port}"})
    r = c.getresponse()
    return r.status, r.read()


ASK = (10695, blob.string("RR3 Time Trial Ghost"))
status, reply = http_req("POST", "/CC_Sync.php", request(A, ASK, ASK))
assert status == 200
(s1, k1, u1), (s2, k2, u2) = map(slot, payloads(reply))
assert s1 == s2 == 1 and k1 != k2, (k1, k2)
assert u1 == f"http://127.0.0.1:{port}/ghost/{k1}", u1
member_a = times.members[server.private_player_key(key, "a", A)]

server.LIVE_SEEN[0] = server.LiveSeen()                # v5.69 (#522): a ghost upload counts as online
assert http_req("PUT", "/ghost/" + k1, G1)[0] == 200
assert list(server.LIVE_SEEN[0].last) == [member_a], server.LIVE_SEEN[0].last
assert http_req("PUT", "/ghost/" + k1, G1)[0] == 404    # one use
assert http_req("PUT", "/ghost/nokey", b"x")[0] == 404
assert http_req("PUT", "/ghost/" + k2, G2)[0] == 200

# k1 = 60000 ms, then k2 = 61000 ms (slower: k1's file stays)
status, reply = http_req("POST", "/CC_Sync.php", request(A, link(k1, 60000), link(k2, 61000)))
assert payloads(reply) == [blob.u32(1), blob.u32(1)]
assert ghosts.ghosts[f"{member_a}_{EVENT}"]["lap_ms"] == 60000
assert not ghosts.slots                                          # both keys used up
assert sorted(os.listdir(ghosts.dir)) == [f"{member_a}_{EVENT}.bin", "index.json"]

# another player downloads A's ghost
status, reply = http_req("POST", "/CC_Sync.php", request(B, download(member_a)))
p = payloads(reply)[0]
assert struct.unpack_from("<I", p)[0] == 1
name, _ = server.read_string(p, 4)
assert name == times.display_name(server.private_player_key(key, "a", A)), name
assert p.endswith(blob.u32(len(G1)) + G1), p
# own ghost with member 0; Watch Replay with the right car; misses
for sub, want in ((download(0), 1), (download(member_a, car=CAR), 1),
                  (download(member_a, car=CAR + 1), 0), (download(member_a, event=1), 0)):
    _, reply = http_req("POST", "/CC_Sync.php", request(A, sub))
    assert struct.unpack_from("<I", payloads(reply)[0])[0] == want, sub

# a key from another player, an unknown key, and 10696
_, reply = http_req("POST", "/CC_Sync.php", request(A, ASK))
_, k3, _ = slot(payloads(reply)[0])
assert http_req("PUT", "/ghost/" + k3, G3)[0] == 200
_, reply = http_req("POST", "/CC_Sync.php", request(B, link(k3, 50000), link("nokey", 1)))
assert payloads(reply) == [blob.u32(0), blob.u32(0)]
assert ghosts.ghosts[f"{member_a}_{EVENT}"]["lap_ms"] == 60000
_, reply = http_req("POST", "/CC_Sync.php", request(A, ASK))
_, k4, _ = slot(payloads(reply)[0])
http_req("POST", "/CC_Sync.php", request(A, (10696, blob.string(k4))))
assert k4 not in ghosts.slots

# faster ghost replaces; state survives a restart
_, reply = http_req("POST", "/CC_Sync.php", request(A, ASK))
_, k5, _ = slot(payloads(reply)[0])
assert http_req("PUT", "/ghost/" + k5, G5)[0] == 200
ghosts2 = server.Ghosts(ghosts.dir, "https://lb.example.org/")
assert ghosts2.slots[k5]["put"]
ok, _ = ghosts2.link(link(k5, 59000)[1], server.private_player_key(key, "a", A))
assert ok == 1 and ghosts2.find(member_a, EVENT, server.NO_CAR) == G5
assert ghosts2.new_slot("p", 1000, "ignored")[1].startswith("https://lb.example.org/ghost/")

# v5.42 validator: each bent field is refused with a reason
assert server.validate_ghost(G1, EVENT, CAR, 60000)[1] is None
bad = dict(checksum=dict(checksum_ok=False), mode0=dict(mode=0), huge=dict(stated=1 << 30),
           tail=dict(plain_tail=5), n_off=dict(rec_n_delta=1),
           version=dict(version=19), flags=dict(flags=2), many=dict(samples=3001, lap_ms=700000),
           too_many_for_lap=dict(samples=400), k_off=dict(size_delta=4), sixteen=dict(sixteen=17),
           backwards=dict(last=1), slow_last=dict(last=90000), no_samples=dict(samples=0),
           nan_x=dict(at=(5, float("nan"), 0.0)), inf_y=dict(at=(0, 1.0, float("-inf"))),   # v7.03
           far=dict(at=(9, 0.0, server.GHOST_COORD_MAX * 2)))
for name, kw in bad.items():
    info, why = server.validate_ghost(make_ghost(**kw))
    assert why, (name, info)
import zlib  # noqa: E402
tiny = struct.pack("<I", 16) + zlib.compress(b"\0" * 16)
assert server.validate_ghost(struct.pack("<II", blob.checksum(tiny), 1) + tiny)[1] == "record too short"
assert server.validate_ghost(make_ghost(at=(5, float("nan"), 0.0)))[1].startswith("sample 5: position")
assert server.validate_ghost(make_ghost(at=(5, -999.5, 999.5)))[1] is None             # real range: +-1000
for what, kw in (("event", dict(event=EVENT + 1)), ("car", dict(car=CAR + 1)), ("lap", dict(lap_ms=60001))):
    assert server.validate_ghost(G1, **kw)[1].startswith(what), what
_, reply = http_req("POST", "/CC_Sync.php", request(A, ASK))
_, k6, _ = slot(payloads(reply)[0])
assert http_req("PUT", "/ghost/" + k6, make_ghost(samples=3001, lap_ms=700000))[0] == 400
assert not ghosts.slots[k6]["put"] and not os.path.exists(ghosts.upload_path(k6))
assert http_req("PUT", "/ghost/" + k6, b"x" * (server.GHOST_MAX + 1))[0] == 413
assert http_req("PUT", "/ghost/" + k6, G1)[0] == 200
_, reply = http_req("POST", "/CC_Sync.php", request(A, link(k6, 58000)))   # link says 58000, file 60000
assert payloads(reply) == [blob.u32(1)] and ghosts.ghosts[f"{member_a}_{EVENT}"]["lap_ms"] == 60000
assert k6 not in ghosts.slots and not os.path.exists(ghosts.upload_path(k6))
httpd.shutdown()

# stored files: a bad one moves to rejected/ at start, a good one stays
gdir = ghosts.dir
with open(os.path.join(gdir, f"{member_a}_{EVENT}.bin"), "wb") as f:
    f.write(make_ghost(EVENT, CAR, 59000, samples=3001))
ghosts3 = server.Ghosts(gdir, None)
assert f"{member_a}_{EVENT}" not in ghosts3.ghosts
assert os.path.exists(os.path.join(gdir, "rejected", f"{member_a}_{EVENT}.bin"))
assert server.Ghosts(gdir, None).ghosts == ghosts3.ghosts

# v5.45: car list. A ghost with a car not in it is dropped at 10694 (the
# file itself is fine) and moves to rejected/ at start.
OTHER = 2
cdir = os.path.join(d, "ghosts-cars")
gc = server.Ghosts(cdir, None, cars=frozenset([CAR]))
times_c = server.Times(os.path.join(d, "times-c.json"), None, "PRR", False, server_key=key,
                       members_path=os.path.join(d, "members-c.json"), cars=frozenset([CAR]))
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times_c, gc))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]
for car, kept in ((OTHER, False), (CAR, True)):
    _, reply = http_req("POST", "/CC_Sync.php", request(A, ASK))
    _, k, _ = slot(payloads(reply)[0])
    assert http_req("PUT", "/ghost/" + k, make_ghost(EVENT, car, 60000))[0] == 200
    _, reply = http_req("POST", "/CC_Sync.php", request(A, link(k, 60000, car=car)))
    assert payloads(reply) == [blob.u32(1)]
    assert (len(gc.ghosts) == 1) == kept, (car, gc.ghosts)
    assert k not in gc.slots
httpd.shutdown()
name = next(iter(gc.ghosts))
assert server.Ghosts(cdir, None, cars=frozenset([CAR])).ghosts                 # car still listed: kept
assert not server.Ghosts(cdir, None, cars=frozenset([OTHER])).ghosts           # car dropped from the list
assert os.path.exists(os.path.join(cdir, "rejected", name + ".bin"))

# v6.39 (#1008): the ghost index and the times are saved in the background:
# a change only marks them; save_index / save_times write them compact, at
# most every 30 s (or force: the stop), copied under the lock, and a failed
# write stays marked. The writer's log lines come from save_data_logged.
import json  # noqa: E402
server.WRITE_AT_ONCE[0] = False
bd = tempfile.mkdtemp()
bt = server.Times(os.path.join(bd, "times.json"), None, "PRR", False, server_key=key,
                  members_path=os.path.join(bd, "members.json"))
bgh = server.Ghosts(os.path.join(bd, "ghosts"), None)
idx = os.path.join(bd, "ghosts", "index.json")
k1, _url = bgh.new_slot("a:x", 1001, "h")
assert not os.path.exists(idx), "new_slot writes nothing itself"
assert bgh.put(k1, b"x" * 10, None) in (200, 400) and not os.path.exists(idx), "nor put"
bt.data.setdefault(str(EVENT), {})["a:x"] = {"time_ms": 50000, "car": 1, "pr": 1, "date": "2026-11-23"}
bt.save()
assert not os.path.exists(bt.path), "Times.save writes nothing itself"
lk = server.TimedLock()
r = bgh.save_index(lk, now=1000.0)
assert r and r[1] == 1 and os.path.exists(idx), r
assert json.load(open(idx)) == {"slots": bgh.slots, "ghosts": bgh.ghosts}
assert "\n" not in open(idx).read(), "compact"
r = bt.save_times(lk, now=1000.0)
assert r and r[0] == 1 and json.load(open(bt.path)) == bt.data, r
assert bgh.save_index(lk, now=1001.0) is None and bt.save_times(lk, now=1001.0) is None, "unchanged"
k2, _url = bgh.new_slot("a:y", 2001, "h")
assert bgh.save_index(lk, now=1010.0) is None, "within GHOST_INDEX_WRITE_S"
assert bgh.save_index(lk, now=1000.0 + server.GHOST_INDEX_WRITE_S) is not None, "after it"
assert k2 in json.load(open(idx))["slots"]
bgh.slots[k1]["path"] = 5                   # v6.42: encoded under the lock, nothing copied
bgh.save()
logs = []
savers = server.data_savers(bt, bgh, None)
assert server.save_data_logged(savers, lk, logs.append, force=True) == ["ghost index"]
assert logs and logs[0].startswith("ghost index: saved 0 ghosts, 2 slots (") and logs[0].endswith("(stop)"), logs
gpath = bgh.index.path
bgh.index.path = os.path.join(bd, "is-a-dir")
os.makedirs(bgh.index.path)
bgh.save()
logs = []
assert server.save_data_logged(savers, lk, logs.append, force=True) == []
assert "ghost index: save failed (" in logs[0] and bgh.index.dirty, logs
bgh.index.path = gpath


def raising():
    raise RuntimeError("dictionary changed size during iteration")


df = server.DirtyFile(os.path.join(bd, "x.json"), 30, raising)
df.mark()
try:
    df.save(force=True)
    raise AssertionError("a failed copy raises")
except RuntimeError:
    pass
assert df.dirty and not os.path.exists(df.path), "a failed copy stays marked"
server.WRITE_AT_ONCE[0] = True
print("background saves: ok")

# real files (optional): every one passes and matches its index entry
if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):
    import json  # noqa: E402
    index = json.load(open(os.path.join(sys.argv[1], "index.json")))["ghosts"]
    names = sorted(f[:-4] for f in os.listdir(sys.argv[1]) if f.endswith(".bin"))
    for name in names:
        g = index[name]
        body = open(os.path.join(sys.argv[1], name + ".bin"), "rb").read()
        info, why = server.validate_ghost(body, int(name.split("_")[1]), g["car"], g["lap_ms"])
        assert why is None, (name, why)
    print(f"{len(names)} real ghost files pass")
else:
    print("real ghost files: skipped (no folder given)")
print("all checks passed")
