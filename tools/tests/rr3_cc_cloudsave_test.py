#!/usr/bin/env python3
"""Checks cloud save phase (a), backups only, of tools/rr3_cc_server.py
v5.73 --cloud-save (issue #501, analysis/cloud-save.md) with made-up
requests (no game; HTTP only on 127.0.0.1):
- 10660 gets status 0 (0 = success there, v5.64; v5.63 sent 1, which the
  game reads as a failure), a key and <ghost url>/save/<key>, like 10695;
  keys are one-use, expire, and a member holds at most 2;
- PUT /save/<key> takes up to 9 MB (its own limit; other PUTs keep 1 MB),
  stores the body as received under the member id, answers 200 for an
  upload with the newest md5 without storing it again, keeps the 3 newest;
- 10661 gets u32 1 and drops the key;
- 22 keeps its inline save under <member>/corrupt/ (3 kept, apart from the
  versions) and gets an empty answer;
- 47 gets exactly 12 zero bytes (an empty list, v5.64), only with
  --cloud-save and a player key;
- 48 and 10555 are never answered, alone or next to answered subsyncs;
- the blocklist and the build allowlist refuse the PUT;
- v5.65 --cloud-save-restore (#514): a listed member with a stored version
  gets exactly one row (newest version, id, upload time, empty meta, the
  GET URL in the tail); others and members without a version keep the
  empty list; GET /save/<key> sends the stored bytes, one use (404 after),
  403 for the blocklist and a build no longer allowed; the version sent is
  pinned, survives 4 uploads and isn't counted, the next restore moves the
  pin; no 48 / 10555 reply next to the row; restore keys and pins survive
  a restart;
- v5.70 (#514): save_check refuses a wrong md5, a bad blob checksum or
  mode, a cut or padded zlib stream, a bundle with other files or bytes
  left over, and a character.2.dat with a wrong magic, version, size field
  or checksum byte; a failing newest version is skipped for the next good
  one, none good = the empty list; a file damaged after the 47 answer gets
  404 on GET and no pin;
- v5.72 (#530): --cloud-save-presets leaves out a bad preset; the site
  API (login cookie, X-PRR) refuses a pick without an upload, stores the
  preset unchanged with the member's own player_profile/nrc as the newest,
  opts the member in (47 row without the tester file), keeps their last own
  upload as the base through 4 uploads, allows 2 picks per 24 h, goes back
  with "own", and optout empties the row;
- v7.08 (#1413 F1): a PUT or GET /save waiting for the saves lock
  doesn't hold the server lock;
- v7.12 (#1413 F2): with defer_slots() slots.json is only marked and the
  data writer's saver writes it; an upload is written and save_check'd
  outside the saves lock and the next 47 finds the check in the cache;
- v5.73: --cloud-save-restore-all gives a member neither listed nor opted
  in the row, not to a sync from an iOS build; without it nothing changes;
- v6.55 (#979 D7): retention is the 3 newest + the newest of each of the
  last 7 UTC days (today included) + the pin and the base; same-day
  uploads beyond the 3 newest go, older days keep one each, days 7+ go;
  --cloud-save-days 0 is the old rule;
- without --cloud-save (saves=None) nothing is answered or stored.

- v6.98 (#1350), CC without the save key (SAVE_DAT_KEY None): dat_check
  skips the key checks but still refuses an empty or too-short
  character.2.dat; save_check refuses a bundle with an empty one;
  load_presets offers none.

v7.36 (#1653): a PUT that passes save_check() is checksummed once, not
again for its log line; a failing one still logs "not a blob (checksum)".
Usage: python3 tools/tests/rr3_cc_cloudsave_test.py
"""
import contextlib
import hashlib
import http.client
import io
import http.server
import json
import os
import socket
import struct
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
server.SAVE_DAT_KEY = bytes(range(1, 64)) + b"\0"   # #1346: a made-up key (EA's is read from the lib)
from rr3_build_policy import Blocklist  # noqa: E402


def request(android_id, *subs, synergy="1234567890123"):
    h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
    h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", android_id,
                                           "11111111-2222-3333-4444-555555555555",
                                           synergy, "Android", "Phone", "14"))
    h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
    h += blob.u32(0xFFFFFFFF)
    body = b"".join(blob.u32(t, 0, 0, len(p)) + p for t, p in subs)
    return blob.wrap(blob.wrap(h + body, 1), 2)


def payloads(reply):
    plain, _ = blob.unwrap(reply)
    i, out = 28, []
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


def save_blob(n, seed):
    """A BinaryBlob mode 1 of n bytes that don't compress (the save is
    encrypted), as the game wraps a save."""
    data = b"".join(hashlib.sha256(seed + i.to_bytes(4, "little")).digest() for i in range(n // 32 + 1))
    return blob.wrap(data[:n], 1)


def dat(n, seed):
    """An encrypted character.2.dat of n bytes the game would accept: magic,
    version 5, size field n, last byte = XOR of the decrypted bytes before it."""
    body = b"".join(hashlib.sha256(seed + i.to_bytes(4, "little")).digest() for i in range(n // 32 + 1))
    dec = bytearray(struct.pack(">III", server.SAVE_DAT_MAGIC, server.SAVE_DAT_VERSION, n) + body[12:n - 1])
    x = 0
    for b in dec:
        x ^= b
    dec.append(x)
    k = server.SAVE_DAT_KEY
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(dec))


def bundle(n, seed, files=None, ver=2, extra=b""):
    """An upload as the game sends it (analysis/cloud-save.md 2.6): BinaryBlob
    mode 1 of u32 2, u32 3, then character.2.dat, player_profile.2.dat and
    nrc.bin.2.dat (name, size, bytes)."""
    if files is None:
        files = [("character.2.dat", dat(n, seed)), ("player_profile.2.dat", b"p" * 40 + seed),
                 ("nrc.bin.2.dat", b"n" * 20)]
    plain = blob.u32(ver, len(files)) + b"".join(blob.string(nm) + blob.u32(len(d)) + d for nm, d in files)
    return blob.wrap(plain + extra, 1)


ASK = (10660, blob.u32(0) + blob.string("Save") + blob.string("desc"))


def done(key):
    return 10661, blob.string(key) + blob.u32(1, 2, 3) + blob.string("extra")


def corrupt(data):
    return 22, (blob.u32(1, 0, len(data)) + data + blob.string("a") + blob.string("CORRUPT")
                + blob.u32(0) + blob.string(""))


d = tempfile.mkdtemp()
key = server.load_server_key(os.path.join(d, "server.key"))
A, B, U = "aaaaaaaaaaaaaaaa", "bbbbbbbbbbbbbbbb", ""
times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                     members_path=os.path.join(d, "members.json"))
saves = server.CloudSaves(os.path.join(d, "saves"), None)
assert saves.max_bytes == 9 << 20 and saves.versions == 3 and saves.days == 7
blocklist_path = os.path.join(d, "blocklist.txt")
blocklist = Blocklist(blocklist_path, refresh_s=0)
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(
    None, 503, times, None, blocklist=blocklist, saves=saves))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
port = httpd.server_address[1]


def http_req(method, path, body, port=port):
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request(method, path, body, {"Host": f"127.0.0.1:{port}"})
    r = c.getresponse()
    return r.status, r.read()


def declared(method, path, length, port=port):
    """Send only the headers of a body of `length` bytes; return the status."""
    with socket.create_connection(("127.0.0.1", port), timeout=10) as c:
        c.sendall(f"{method} {path} HTTP/1.1\r\nHost: x\r\nContent-Length: {length}\r\n\r\n".encode())
        return int(c.recv(1024).split()[1])


def ask(android_id=A):
    status, reply = http_req("POST", "/CC_Sync.php", request(android_id, ASK))
    assert status == 200, status
    return slot(payloads(reply)[0])


# 10660: status 0, a key, a URL on the Host asked
s, k1, u1 = ask()
assert payloads(http_req("POST", "/CC_Sync.php", request(A, ASK))[1])[0][:4] == blob.u32(0)
s, k1, u1 = ask()                                       # the extra slot above is still open: a member holds 2
assert s == 0 and len(k1) == 32 and u1 == f"http://127.0.0.1:{port}/save/{k1}", (s, k1, u1)
member_a = times.members[server.private_player_key(key, "a", A)]
mdir = os.path.join(saves.dir, str(member_a))

# PUT: stored as received, by member id; one use; unknown key
S1 = save_blob(4_300_000, b"one")
assert len(S1) > server.MAX_BODY                        # over the general 1 MB limit
server.LIVE_SEEN[0] = server.LiveSeen()                # v5.69 (#522): the upload alone counts as online
assert http_req("PUT", "/save/" + k1, S1)[0] == 200
assert list(server.LIVE_SEEN[0].last) == [member_a], server.LIVE_SEEN[0].last
assert http_req("PUT", "/save/" + k1, S1)[0] == 404    # one use
assert http_req("PUT", "/save/nokey", b"x")[0] == 404
assert list(server.LIVE_SEEN[0].last) == [member_a]     # an unknown key names no player
files = saves.stored(mdir)
assert len(files) == 1 and files[0].endswith(hashlib.md5(S1).hexdigest() + ".bin"), files
assert open(os.path.join(mdir, files[0]), "rb").read() == S1
assert not [n for n in os.listdir(mdir) if n.endswith(".tmp")]
assert A not in "".join(os.listdir(saves.dir))          # never by phone id

# v7.08 (#1413 F1): a PUT and a GET waiting for the saves lock (another
# upload writing) don't hold the server lock meanwhile
for method in ("PUT", "GET"):
    got = []
    with saves.lock:
        th = threading.Thread(target=lambda: got.append(http_req(method, "/save/unknown",
                                                                 b"x" if method == "PUT" else None)))
        th.start()
        time.sleep(0.5)
        assert th.is_alive() and not server.lock.locked(), f"{method} held the server lock while waiting"
    th.join(10)
    assert got and got[0][0] == 404, (method, got)

# 10661: u32 1, the key is dropped
status, reply = http_req("POST", "/CC_Sync.php", request(A, done(k1)))
assert payloads(reply) == [blob.u32(1)], payloads(reply)
assert k1 not in saves.slots

# same md5 as the newest: 200, not stored again
_, k2, _ = ask()
assert http_req("PUT", "/save/" + k2, S1)[0] == 200
assert len(saves.stored(mdir)) == 1

# 4 more different saves: the 3 newest are kept, oldest first gone
bodies = [save_blob(1000 + n, bytes([n])) for n in range(4)]
for b in bodies:
    _, k, _ = ask()
    assert http_req("PUT", "/save/" + k, b)[0] == 200
    time.sleep(0.002)
kept = saves.stored(mdir)
assert [n[-36:-4] for n in kept] == [hashlib.md5(b).hexdigest() for b in bodies[1:]], kept
assert len(os.listdir(mdir)) == 3

# 9 MB limit: just over -> 413 (and the general 1 MB limit for other PUTs)
_, k3, _ = ask()
assert declared("PUT", "/save/" + k3, (9 << 20) + 1) == 413
assert declared("PUT", "/ghost/x", server.MAX_BODY + 1) == 413
assert http_req("PUT", "/save/" + k3, save_blob(9 << 20, b"max")[:9 << 20])[0] == 200   # exactly 9 MB
assert len(saves.stored(mdir)) == 3
assert len(saves.stored(mdir)) == 3

# keys: at most 2 open per member (a new one drops the oldest), and they expire
saves.slots.clear()
_, a1, _ = ask()
_, a2, _ = ask()
_, a3, _ = ask()
assert a1 not in saves.slots and a2 in saves.slots and a3 in saves.slots
saves.slots[a2]["time"] -= server.SAVE_SLOT_TTL + 1
ask()
assert a2 not in saves.slots
assert http_req("PUT", "/save/" + a2, S1)[0] == 404

# another member's upload goes to their own folder
_, kb, _ = ask(B)
assert http_req("PUT", "/save/" + kb, bodies[0])[0] == 200
member_b = times.members[server.private_player_key(key, "a", B)]
assert member_b != member_a and len(saves.stored(os.path.join(saves.dir, str(member_b)))) == 1

# blocklist: a blocked member's PUT gets 403 and nothing is stored
_, kx, _ = ask(B)
with open(blocklist_path, "w") as f:
    f.write(f"member {member_b}\n")
time.sleep(0.15)                                        # Blocklist checks the file every 0.1 s
assert http_req("PUT", "/save/" + kx, bodies[1])[0] == 403
assert len(saves.stored(os.path.join(saves.dir, str(member_b)))) == 1
os.remove(blocklist_path)
time.sleep(0.15)


# build allowlist: a key handed out for a build no longer allowed gets 403
class Policy:
    def allows(self, build):
        return build == "PRR b52-beta"


_, kp, _ = ask()
saves.slots[kp]["build"] = "PRR b40-beta"
assert saves.put(kp, b"x", Policy())[0] == 403

# 22: inline save kept under corrupt/, apart from the versions; empty answer; 3 kept
cdir = os.path.join(mdir, "corrupt")
for n in range(4):
    data = save_blob(500 + n, b"c" + bytes([n]))
    status, reply = http_req("POST", "/CC_Sync.php", request(A, corrupt(data)))
    assert status == 200 and payloads(reply) == [b""], payloads(reply)
    time.sleep(0.002)
assert len(saves.stored(cdir)) == 3
assert open(os.path.join(cdir, saves.stored(cdir)[-1]), "rb").read() == data
assert len(saves.stored(mdir)) == 3                     # versions untouched
# a 22 over the sync's unpacked limit is refused, and the log names it
big = request(A, corrupt(b"\0" * (blob.MAX_PLAIN + 10)))
assert 22 in server.peek_subsync_types(big)
assert http_req("POST", "/CC_Sync.php", big)[0] == 503
assert len(saves.stored(cdir)) == 3

# a player without a key (no Android id) gets no slot
status, reply = http_req("POST", "/CC_Sync.php", request(U, ASK, synergy=""))
assert status == 503, status
status, reply = http_req("POST", "/CC_Sync.php", request(U, (47, blob.u32(1)), synergy=""))
assert status == 503, status                            # nor an empty list

# 47: exactly 12 zero bytes (A 0, B 0, N 0: an empty list), v5.64
# 10555, 48: never answered, alone or next to answered subsyncs
VALIDATE = (10555, blob.string("0123456789abcdef" * 2))
LIST, DOWNLOAD = (47, blob.u32(1)), (48, blob.u32(5, 0))
EMPTY = bytes(12)
status, reply = http_req("POST", "/CC_Sync.php", request(A, LIST))
assert status == 200 and payloads(reply) == [EMPTY], payloads(reply)
for subs in ((VALIDATE,), (DOWNLOAD,), (VALIDATE, DOWNLOAD)):
    status, reply = http_req("POST", "/CC_Sync.php", request(A, *subs))
    assert status == 503 and reply == b"", (subs, status)
status, reply = http_req("POST", "/CC_Sync.php", request(A, VALIDATE, LIST, DOWNLOAD))
assert payloads(reply) == [b"", EMPTY, b""], payloads(reply)
for k in list(saves.slots):                             # free the member's slots
    saves.slots.pop(k)
status, reply = http_req("POST", "/CC_Sync.php", request(A, VALIDATE, ASK, LIST, DOWNLOAD))
p = payloads(reply)
assert p[0] == b"" and slot(p[1])[0] == 0 and p[2] == EMPTY and p[3] == b"", p
# even when something put an answer in for them, answer_for drops it
r, _ = server.answer_for(request(A, VALIDATE, ASK), times, saves=saves)
assert payloads(r)[0] == b""

# cloud save off: 10660, 10661, 22, 47 unanswered, PUT /save/ keeps the 1 MB limit
off = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times))
threading.Thread(target=off.serve_forever, daemon=True).start()
po = off.server_address[1]
before = sorted(os.walk(saves.dir))
for sub in (ASK, done("k"), corrupt(b"x" * 10), LIST, VALIDATE, DOWNLOAD):
    assert http_req("POST", "/CC_Sync.php", request(A, sub), po)[0] == 503
assert declared("PUT", "/save/" + a3, len(S1), po) == 413
assert sorted(os.walk(saves.dir)) == before

r, _ = server.answer_for(request(A, LIST, VALIDATE, DOWNLOAD), times)    # saves=None
assert r is None
r, _ = server.answer_for(request(A, LIST), times, saves=saves)
assert payloads(r) == [EMPTY]

# slots survive a restart
s2 = server.CloudSaves(saves.dir, None)
assert s2.slots == saves.slots and saves.slots

# v5.65 (#514): --cloud-save-restore, its own store and server
d2 = tempfile.mkdtemp()
restore_path = os.path.join(d2, "restore.txt")
with open(restore_path, "w") as f:
    f.write(f"# testers\n{member_a}\n")
rs = server.CloudSaves(os.path.join(d2, "saves"), None, restore=server.MemberFile(restore_path))
bl2_path = os.path.join(d2, "blocklist.txt")
r_httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(
    None, 503, times, None, blocklist=Blocklist(bl2_path, refresh_s=0), saves=rs))
threading.Thread(target=r_httpd.serve_forever, daemon=True).start()
rp = r_httpd.server_address[1]
rdir = rs.member_dir(member_a)


def upload(body, android_id=A):
    status, reply = http_req("POST", "/CC_Sync.php", request(android_id, ASK), rp)
    s, k, _u = slot(payloads(reply)[0])
    assert s == 0 and http_req("PUT", "/save/" + k, body, rp)[0] == 200
    time.sleep(0.002)


def row(android_id=A, *extra):
    """The 47 answer for android_id -> (payload, (id, time, url) or None)."""
    status, reply = http_req("POST", "/CC_Sync.php", request(android_id, LIST, *extra), rp)
    assert status == 200, status
    ps = payloads(reply)
    p = ps[0] if not extra else ps
    one = ps[0]                                         # 47 is the first subsync
    if one == EMPTY:
        return p, None
    head = blob.u32(0, 1, 1) + blob.string("save") + blob.u32(1) + blob.u32(0)
    assert one.startswith(head), one[:40]
    sid, t = struct.unpack_from("<II", one, len(head))
    tail = blob.string("") + blob.string("") + blob.u32(0, 0, 0)
    i = len(head) + 8
    assert one[i:i + len(tail)] == tail, one[i:i + len(tail)]
    url, end = server.read_string(one, i + len(tail))
    assert end == len(one), (end, len(one))
    assert one == server.save_list_reply(sid, t, url)
    return p, (sid, t, url)


# a listed member with nothing stored, and a member not listed: the empty list
assert row()[1] is None
R = [bundle(2000 + n, b"r" + bytes([n])) for n in range(6)]
upload(R[0])
upload(R[1], B)
assert row(B)[1] is None                                # member B is not listed

# the row: newest version, id = first 8 hex of its md5, upload time, the URL
_p, (sid, t, url) = row()
assert sid == int(hashlib.md5(R[0]).hexdigest()[:8], 16)
assert abs(t - time.time()) < 60, t
key = url.rsplit("/", 1)[1]
assert url == f"http://127.0.0.1:{rp}/save/{key}" and key in rs.restores

# GET: the stored bytes unchanged, one use; the version is pinned
server.LIVE_SEEN[0] = server.LiveSeen()                # v5.69 (#522): a restore download counts too
st, got = http_req("GET", "/save/" + key, b"", rp)
assert st == 200 and got == R[0]
assert list(server.LIVE_SEEN[0].last) == [member_a], server.LIVE_SEEN[0].last
assert http_req("GET", "/save/" + key, b"", rp)[0] == 404
assert http_req("GET", "/save/nokey", b"", rp)[0] == 404
pin0 = rs.stored(rdir)[0]
assert rs.pinned(member_a) == pin0
assert json.load(open(rs.pins_path)) == {str(member_a): pin0}

# 4 more uploads: 3 rolling + the pinned one; the row offers the newest
for b in R[1:5]:
    upload(b)
names = rs.stored(rdir)
assert pin0 in names and len(names) == 4, names
assert [n[-36:-4] for n in names if n != pin0] == [hashlib.md5(b).hexdigest() for b in R[2:5]]
_p, (sid, _t, url) = row()
assert sid == int(hashlib.md5(R[4]).hexdigest()[:8], 16)

# restoring the newest moves the pin; the old pin rejoins the 3 rolling
# (R0, R2, R3) and rotates out at the next upload
st, got = http_req("GET", url[len(f"http://127.0.0.1:{rp}"):], b"", rp)
assert st == 200 and got == R[4]
names = rs.stored(rdir)
assert rs.pinned(member_a) == names[-1] and names[0] == pin0 and len(names) == 4, names
upload(R[5])
names = rs.stored(rdir)
assert pin0 not in names and rs.pinned(member_a) in names and len(names) == 4, names
assert [n[-36:-4] for n in names] == [hashlib.md5(b).hexdigest() for b in (R[2], R[3], R[4], R[5])]

# 48 and 10555 next to the row: never answered
p, _ = row(A, VALIDATE, DOWNLOAD)
assert p[0] != EMPTY and p[1] == b"" and p[2] == b"", p

# blocklist and build allowlist: 403, key used up, nothing pinned
_p, (_s, _t, url) = row()
key = url.rsplit("/", 1)[1]
with open(bl2_path, "w") as f:
    f.write(f"member {member_a}\n")
time.sleep(0.15)
pinned_before = rs.pinned(member_a)
assert http_req("GET", "/save/" + key, b"", rp)[0] == 403
os.remove(bl2_path)
time.sleep(0.15)
_p, (_s, _t, url) = row()
key = url.rsplit("/", 1)[1]
rs.restores[key]["build"] = "PRR b40-beta"
st, data, _info, pin = rs.get(key, Policy())
assert st == 403 and data is None and pin is None and key not in rs.restores
assert rs.pinned(member_a) == pinned_before

# keys: at most 2 per member, they expire
rs.restores.clear()
keys = [row()[1][2].rsplit("/", 1)[1] for _ in range(3)]
assert keys[0] not in rs.restores and keys[1] in rs.restores and keys[2] in rs.restores
rs.restores[keys[1]]["time"] -= server.SAVE_RESTORE_TTL + 1
row()
assert keys[1] not in rs.restores

# taken off the list: the empty list again; restore keys and pins survive a restart
s3 = server.CloudSaves(rs.dir, None)
assert s3.restores == rs.restores and s3.pins == rs.pins and s3.pins
with open(restore_path, "w") as f:
    f.write("# nobody\n")
assert row()[1] is None
r, _ = server.answer_for(request(A, LIST), times, saves=s3)     # no --cloud-save-restore
assert payloads(r) == [EMPTY]

# v5.70 (#514): save_check
def named(body):
    return f"20261109T000000000000Z-{hashlib.md5(body).hexdigest()}.bin"


good = bundle(3000, b"g")
assert server.save_check(good, named(good)) is None
for data in (b"", b"\x01", bytes(range(256)) * 9, os.urandom(1001)):
    naive = 0
    for b in data:
        naive ^= b
    assert server.xor_fold(data) == naive
assert server.save_check(good, named(good).replace(named(good)[-36:-4], "0" * 32)) == "md5 does not match the name"
bad = bytearray(good)
bad[0] ^= 1                                             # blob checksum
bad = bytes(bad)
assert server.save_check(bad, named(bad)) == "blob checksum wrong"
plain = blob.u32(2, 3)
mode2 = struct.pack("<II", blob.checksum(struct.pack("<I", 2) + plain), 2) + plain
assert server.save_check(mode2, named(mode2)).startswith("blob mode 2")
cut = good[:-40]                                        # zlib stream cut short: rewrap header checksum
cut = struct.pack("<I", blob.checksum(cut[4:])) + cut[4:]
assert server.save_check(cut, named(cut)).startswith("zlib"), server.save_check(cut, named(cut))
for b, want in ((bundle(3000, b"g", ver=3), "bundle header 3, 3"),
                (bundle(3000, b"g", extra=b"xx"), "bundle: 2 bytes after the last file"),
                (bundle(0, b"", files=[("character.2.dat", dat(3000, b"g")), ("x.dat", b"x"),
                                       ("nrc.bin.2.dat", b"n")]), "bundle files"),
                (bundle(0, b"", files=[("character.2.dat", dat(3000, b"g")), ("player_profile.2.dat", b"p")]),
                 "bundle header 2, 2")):
    assert server.save_check(b, named(b)).startswith(want), (server.save_check(b, named(b)), want)
d = bytearray(dat(3000, b"g"))
d[-1] ^= 1                                              # character.2.dat checksum byte
for dd, want in ((bytes(d), "character.2.dat checksum byte wrong"),
                 (bytes([d[0] ^ 1]) + bytes(d[1:]), "character.2.dat header"),
                 (dat(3000, b"g")[:-5], "character.2.dat size field")):
    b = bundle(0, b"", files=[("character.2.dat", dd), ("player_profile.2.dat", b"p"), ("nrc.bin.2.dat", b"n")])
    assert server.save_check(b, named(b)).startswith(want), (server.save_check(b, named(b)), want)

# a failing newest version is skipped; none passing = the empty list
with open(restore_path, "w") as f:
    f.write(f"{member_a}\n")
rdir_files = rs.stored(rdir)
newest = rdir_files[-1]
_p, (sid, _t, _u) = row()
assert sid == int(newest[-36:-28], 16)
broken = bundle(0, b"", files=[("character.2.dat", bytes(d)), ("player_profile.2.dat", b"p"),
                               ("nrc.bin.2.dat", b"n")])
bname = "29991231T000000000000Z-" + hashlib.md5(broken).hexdigest() + ".bin"   # sorts newest
with open(os.path.join(rdir, bname), "wb") as f:
    f.write(broken)
_p, (sid, _t, url) = row()
assert sid == int(newest[-36:-28], 16), "the broken newest one is skipped"
assert os.path.exists(os.path.join(rdir, bname)), "the bad file stays for a look by hand"
# damaged after the 47 answer: 404, no pin
key = url.rsplit("/", 1)[1]
pinned_before = rs.pinned(member_a)
path = os.path.join(rdir, newest)
orig = open(path, "rb").read()
with open(path, "r+b") as f:
    f.seek(100)
    f.write(b"\xff\xff\xff\xff")
st, got = http_req("GET", "/save/" + key, b"", rp)
assert st == 404 and got == b"" and rs.pinned(member_a) == pinned_before
with open(path, "wb") as f:
    f.write(orig)
# every version failing: the empty list
for n in rs.stored(rdir):
    p2 = os.path.join(rdir, n)
    data = bytearray(open(p2, "rb").read())
    data[20] ^= 0xFF
    with open(p2, "wb") as f:
        f.write(data)
assert row()[1] is None

# v5.72 (#530): preset saves from the site
d3 = tempfile.mkdtemp()
pdir = os.path.join(d3, "presets")
os.makedirs(pdir)
P1, P2 = dat(4000, b"preset1"), dat(4500, b"preset2")
for n, data in (("p1.dat", P1), ("p2.dat", P2), ("bad.dat", bytes(d))):
    with open(os.path.join(pdir, n), "wb") as f:
        f.write(data)
cfg = os.path.join(pdir, "presets.json")
with open(cfg, "w") as f:
    json.dump({"presets": [{"id": "fresh", "name": "Fresh start", "file": "p1.dat"},
                           {"id": "full", "name": "Everything completed", "file": "p2.dat"},
                           {"id": "bad", "name": "Bad", "file": "bad.dat"},
                           {"id": "Bad Id", "name": "x", "file": "p1.dat"},
                           {"id": "gone", "name": "Gone", "file": "nope.dat"}]}, f)
presets = server.load_presets(cfg)
assert [p["id"] for p in presets] == ["fresh", "full"], presets
ps = server.CloudSaves(os.path.join(d3, "saves"), None, presets=presets)
friends3 = server.Friends()
p_httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(
    None, 503, times, None, friends=friends3, saves=ps))
threading.Thread(target=p_httpd.serve_forever, daemon=True).start()
pp = p_httpd.server_address[1]
key_c = server.private_player_key(times.server_key, "a", "cccccccccccccccc")
C = "cccccccccccccccc"
status, reply = http_req("POST", "/CC_Sync.php", request(C, (10659, b"")), pp)     # makes member C
member_c = times.members[key_c]
cookie = server.COOKIE + "=" + friends3.new_session(key_c)


def site(method, what, body=None, xprr=True):
    c = http.client.HTTPConnection("127.0.0.1", pp)
    h = {"Cookie": cookie, "Content-Type": "application/json"}
    if xprr:
        h["X-PRR"] = "1"
    c.request(method, "/prr/api/" + what, json.dumps(body).encode() if body is not None else None, h)
    resp = c.getresponse()
    return resp.status, json.loads(resp.read() or b"{}")


st, info = site("GET", "me/cloudsave")
assert st == 200 and [p["id"] for p in info["presets"]] == ["fresh", "full"] and not info["has_upload"], info
assert info["picks_left"] == 2 and not info["optin"]
st, info = site("POST", "me/cloudsave/preset", {"id": "fresh"})
assert st == 409 and "Backup To Cloud" in info["error"], info            # no upload yet
assert site("POST", "me/cloudsave/preset", {"id": "fresh"}, xprr=False)[0] == 403
assert site("POST", "me/cloudsave/preset", {"id": "nope"})[0] == 404
# the member's own upload
OWN = bundle(3000, b"own-c")
status, reply = http_req("POST", "/CC_Sync.php", request(C, ASK), pp)
s_, k_, _u = slot(payloads(reply)[0])
assert http_req("PUT", "/save/" + k_, OWN, pp)[0] == 200
cdir = ps.member_dir(member_c)
own_name = ps.stored(cdir)[-1]
# 47 before opting in: the empty list
r47, _ = server.answer_for(request(C, LIST), times, saves=ps)
assert payloads(r47) == [EMPTY]
# pick "fresh": stored unchanged with the member's own other two files, opted in, base = own upload
st, info = site("POST", "me/cloudsave/preset", {"id": "fresh"})
assert st == 200 and info["optin"] and info["on_preset"] and info["has_base"] and info["picks_left"] == 1, info
newest = ps.stored(cdir)[-1]
files = server.save_unbundle(open(os.path.join(cdir, newest), "rb").read())
own_files = server.save_unbundle(OWN)
assert files["character.2.dat"] == P1
assert files["player_profile.2.dat"] == own_files["player_profile.2.dat"]
assert files["nrc.bin.2.dat"] == own_files["nrc.bin.2.dat"]
assert ps.site_member(member_c)["base"] == own_name
assert info["versions"][0]["kind"] == "preset" and info["versions"][0]["preset"] == "fresh"
r47, _ = server.answer_for(request(C, LIST), times, saves=ps)       # opted in: a real row
sid = struct.unpack_from("<I", payloads(r47)[0], 4 * 3 + 4 + len("save") + 4 + 4)[0]
assert sid == int(newest[-36:-28], 16)
# 4 uploads after the preset (the game's backups): the base is kept apart
for n in range(4):
    status, reply = http_req("POST", "/CC_Sync.php", request(C, ASK), pp)
    s_, k_, _u = slot(payloads(reply)[0])
    assert http_req("PUT", "/save/" + k_, bundle(3000 + n, b"after" + bytes([n])), pp)[0] == 200
    time.sleep(0.002)
assert own_name in ps.stored(cdir) and len(ps.stored(cdir)) == 4, ps.stored(cdir)
# second pick: base unchanged (already on a preset); then the limit
st, info = site("POST", "me/cloudsave/preset", {"id": "full"})
assert st == 200 and info["picks_left"] == 0 and ps.site_member(member_c)["base"] == own_name, info
st, info = site("POST", "me/cloudsave/preset", {"id": "fresh"})
assert st == 409 and "twice a day" in info["error"], info
# picks older than 24 h don't count
ps.site[str(member_c)]["picks"] = [t - server.SAVE_PRESET_WINDOW - 1 for t in ps.site[str(member_c)]["picks"]]
assert site("GET", "me/cloudsave")[1]["picks_left"] == 2
# back to my own save: the base content is the newest again, the base released
st, info = site("POST", "me/cloudsave/own")
assert st == 200 and not info["on_preset"] and not info["has_base"], info
newest = ps.stored(cdir)[-1]
assert open(os.path.join(cdir, newest), "rb").read() == OWN
assert site("POST", "me/cloudsave/own")[0] == 409
# opt out: the empty list again; state survives a restart
st, info = site("POST", "me/cloudsave/optout")
assert st == 200 and not info["optin"]
r47, _ = server.answer_for(request(C, LIST), times, saves=ps)
assert payloads(r47) == [EMPTY]
again = server.CloudSaves(ps.dir, None, presets=presets)
assert again.site == ps.site
# v5.73: --cloud-save-restore-all (member C has opted out above; a fresh store with no opt-ins)
ra = server.CloudSaves(ps.dir, None, presets=presets, restore_all=True)
ra.site = {}
ra.restore = None
r47, info47 = ra.list_reply(member_c, "127.0.0.1:1", "PRR b52-alpha")
assert r47 is not None and "save list: 20" in info47, info47
r47, info47 = ra.list_reply(member_c, "127.0.0.1:1", "PRR i06-alpha")
assert r47 is None and "iOS" in info47, info47
r47, info47 = ra.list_reply(member_c, "127.0.0.1:1", None)      # no label: not iOS
assert r47 is not None
off = server.CloudSaves(ps.dir, None, presets=presets)
off.site = {}
assert off.list_reply(member_c, "127.0.0.1:1", "PRR b52-alpha")[0] is None
# opt-ins still work for an iOS build, but v6.65: only an iPhone's own versions (these are Android's)
ra.site = {str(member_c): {"optin": True}}
r47, info47 = ra.list_reply(member_c, "127.0.0.1:1", "PRR i06-alpha")
assert r47 is None and "no cross-platform restore" in info47, info47
# through answer_for (build passed from the gate)
ra.site = {}
r47, _ = server.answer_for(request(C, LIST), times, saves=ra, build="PRR b52-alpha")
assert payloads(r47)[0] != EMPTY
r47, _ = server.answer_for(request(C, LIST), times, saves=ra, build="PRR i06-alpha")
assert payloads(r47) == [EMPTY]

# v6.65: --cloud-save-restore-ios; each version records its platform; no cross-platform restore
iosd = server.CloudSaves(os.path.join(tempfile.mkdtemp(), "ios"), None, restore_all=True)
assert iosd.list_reply(2001, "h:1", "PRR i15-beta")[0] is None                  # iPhones: off by default
iosd.restore_ios = True
assert iosd.may_restore(2001, "PRR i15-beta") and iosd.may_restore(2001, None, ios=True)
k, _url = iosd.new_slot(2001, "h:1", "PRR i15-beta")                            # label: an iPhone
assert iosd.slots[k]["ios"] and iosd.put(k, OWN)[0] == 200
ios_name = iosd.stored(iosd.member_dir(2001))[-1]
assert iosd.is_ios(iosd.member_dir(2001), ios_name)
k, _url = iosd.new_slot(2002, "h:1", None, ios=False)                           # an Android phone
assert "ios" not in iosd.slots[k] and iosd.put(k, OWN)[0] == 200
assert not iosd.is_ios(iosd.member_dir(2002), iosd.stored(iosd.member_dir(2002))[-1])
r47, info47 = iosd.list_reply(2001, "h:1", "PRR i15-beta")
assert r47 is not None and ios_name[:22] in info47, info47
r47, info47 = iosd.list_reply(2001, "h:1", None, ios=True)                      # IDFV, no label
assert r47 is not None, info47
r47, info47 = iosd.list_reply(2001, "h:1", "PRR b62-beta")                     # Android asking: refused
assert r47 is None and "from an iPhone only" in info47, info47
r47, info47 = iosd.list_reply(2002, "h:1", "PRR i15-beta")
assert r47 is None and "from Android only" in info47, info47
# the same bytes from the other platform are stored again, marked as that platform
k, _url = iosd.new_slot(2002, "h:1", "PRR i15-beta")
assert iosd.put(k, OWN)[1].endswith("stored, 2 version(s)"), iosd.put
assert iosd.list_reply(2002, "h:1", "PRR i15-beta")[0] is not None
# a link group across platforms: each phone is offered its own platform's newest
old_group = server.link_group
server.link_group = lambda m: [2001, 2002] if m in (2001, 2002) else [m]
try:
    r47, info47 = iosd.list_reply(2001, "h:1", "PRR i15-beta")
    assert r47 is not None and "from 2002" in info47, info47                    # 2002's iPhone version
    k, _url = iosd.new_slot(2001, "h:1", "PRR b62-beta")                        # newer, from Android
    assert iosd.put(k, OWN)[1].endswith("stored, 2 version(s)")             # same bytes, other platform
    newest = iosd.stored(iosd.member_dir(2001))[-1]
    assert not iosd.is_ios(iosd.member_dir(2001), newest)
    r47, info47 = iosd.list_reply(2002, "h:1", "PRR i15-beta")
    assert r47 is not None and "from" not in info47 and newest[:22] not in info47, info47   # its own
    r47, info47 = iosd.list_reply(2002, "h:1", "PRR b62-beta")
    assert r47 is not None and f"{newest[:22]}" in info47 and "from 2001" in info47, info47
finally:
    server.link_group = old_group
# --cloud-save-restore-cross (Tom 2026-11-26): the link group's newest, whatever platform
server.link_group = lambda m: [2001, 2002] if m in (2001, 2002) else [m]
try:
    iosd.restore_cross = True
    r47, info47 = iosd.list_reply(2002, "h:1", "PRR i15-beta")                 # 2001's Android one, newest
    assert r47 is not None and newest[:22] in info47 and "cross-platform: from Android, untested" in info47, info47
    r47, info47 = iosd.list_reply(2002, "h:1", "PRR b62-beta")
    assert r47 is not None and "cross-platform" not in info47, info47
finally:
    server.link_group = old_group
    iosd.restore_cross = False
k, _url = iosd.new_slot(2004, "h:1", "PRR i15-beta")                            # 2004: an iPhone's only
iosd.put(k, OWN)
r47, info47 = iosd.list_reply(2004, "h:1", "PRR b62-beta")
assert r47 is None and "from an iPhone only" in info47, info47
iosd.restore_cross = True
r47, info47 = iosd.list_reply(2004, "h:1", "PRR b62-beta")
assert r47 is not None and "cross-platform: from an iPhone, untested" in info47, info47
iosd.restore_cross = False
# presets are Android saves: an iPhone member gets none (and a pick is refused) without the flag
iosd.presets = presets
server.MEMBER_BUILDS[2001] = ("i", 15)
try:
    info = iosd.site_info(2001, 0)
    assert info["presets"] == [] and info["presets_ios_off"], info
    st, err, log = iosd.site_preset(2001, presets[0]["id"], 0)
    assert st == 409 and "iPhones" in err, (st, err, log)
    server.MEMBER_BUILDS[2001] = ("b", 62)
    assert iosd.site_info(2001, 0)["presets"] and not iosd.site_info(2001, 0)["presets_ios_off"]
    del server.MEMBER_BUILDS[2001]                                              # no label seen: the newest upload
    assert iosd.member_ios(2004) and not iosd.member_ios(2001) and not iosd.member_ios(2999)
    assert [v["platform"] for v in iosd.site_versions(2004)] == [True]           # its own iPhone version
    assert [v["platform"] for v in iosd.site_versions(2002)] == [True, False]    # iPhone (newest), Android
    assert iosd.site_info(2004, 0)["presets"] == []
    iosd.restore_cross = True
    info = iosd.site_info(2004, 0)
    assert info["presets"] and not info["presets_ios_off"], info
    assert all(v["platform"] for v in iosd.site_versions(2002))                  # cross: every version
finally:
    server.MEMBER_BUILDS.pop(2001, None)
    iosd.restore_cross = False
# trimming removes the mark with its version
for i in range(6):
    k, _url = iosd.new_slot(2003, "h:1", "PRR i15-beta")
    iosd.put(k, OWN + bytes([i]))
folder = iosd.member_dir(2003)
marks = [n for n in os.listdir(folder) if n.endswith(server.SAVE_IOS_SUFFIX)]
assert sorted(n[:-len(server.SAVE_IOS_SUFFIX)] for n in marks) == iosd.stored(folder), (marks, iosd.stored(folder))
assert all(iosd.is_ios(folder, n) for n in iosd.stored(folder))

# not logged in: 401
c = http.client.HTTPConnection("127.0.0.1", pp)
c.request("GET", "/prr/api/me/cloudsave")
assert c.getresponse().status == 401

# v6.55 (#979 D7): 3 newest + newest of each of the last 7 UTC days + pin
ts = server.CloudSaves(os.path.join(tempfile.mkdtemp(), "retention"), None)
T0 = 1795000000.0                       # a fixed "now" (2026-11-17 UTC)


def put_files(member, spec):
    """spec: (days ago, hour, tag); -> names written."""
    folder = ts.member_dir(member)
    os.makedirs(folder, exist_ok=True)
    names = []
    for ago, hour, tag in spec:
        when = server.datetime.datetime.fromtimestamp(T0 - ago * 86400, server.datetime.timezone.utc)
        name = when.strftime("%Y%m%d") + f"T{hour:02d}0000000000Z-" + hashlib.md5(tag.encode()).hexdigest() + ".bin"
        open(os.path.join(folder, name), "wb").write(b"x")
        names.append(name)
    return names


spec = [(0, h, f"today{h}") for h in (1, 2, 3, 4, 5)]               # 5 today
spec += [(d, h, f"d{d}h{h}") for d in range(1, 9) for h in (6, 7)]  # 2 a day, 1..8 days ago
names = put_files(900, spec)
with ts.lock:
    kept_n = ts.trim(900, now=T0)
left = set(ts.stored(ts.member_dir(900)))
# today: the 3 newest (the newest of today is one of them); days 1..6: the
# later upload of each day; days 7 and 8: nothing
expect = set(names[2:5]) | {names[5 + (d - 1) * 2 + 1] for d in range(1, 7)}
assert left == expect, (sorted(left), sorted(expect))
assert kept_n == 9

# the pin and the base are kept apart; a pinned old day doesn't take that day's slot
names = put_files(901, [(0, 1, "a"), (0, 2, "b"), (0, 3, "c"), (0, 4, "d"), (3, 9, "old"), (3, 10, "old2"),
                        (10, 1, "ancient")])
ts.pins[str(901)] = names[-1]                       # 10 days old, pinned
ts.site[str(901)] = {"base": names[5]}              # day 3, newest of that day, the base
with ts.lock:
    assert ts.trim(901, now=T0) == 4                # b, c, d + day 3's "old" (the base is not counted)
left = set(ts.stored(ts.member_dir(901)))
assert left == {names[1], names[2], names[3], names[4], names[5], names[6]}, sorted(left)

# --cloud-save-days 0: the old rule (3 newest only)
ts.days = 0
names = put_files(902, [(0, 1, "a"), (1, 1, "b"), (2, 1, "c"), (3, 1, "d"), (4, 1, "e")])
with ts.lock:
    assert ts.trim(902, now=T0) == 3
assert ts.stored(ts.member_dir(902)) == sorted(names)[-3:]
ts.days = 7

# v6.98 (#1350): no save key
made_up = server.SAVE_DAT_KEY
good_dat = dat(3000, b"nokey")
server.SAVE_DAT_KEY = None
assert server.dat_check(b"") == "character.2.dat too short (0 bytes)"
assert server.dat_check(b"x" * 20) == "character.2.dat too short (20 bytes)"
assert server.dat_check(b"x" * 21) is None                  # header and checksum need the key: skipped
assert server.dat_check(good_dat) is None


def files_with(char):
    return [("character.2.dat", char), ("player_profile.2.dat", b"p" * 40), ("nrc.bin.2.dat", b"n" * 20)]


empty_up = bundle(0, b"", files=files_with(b""))
why = server.save_check(empty_up, named(empty_up))
assert why is not None and "too short (0 bytes)" in why, why
ok_up = bundle(0, b"", files=files_with(good_dat))
assert server.save_check(ok_up, named(ok_up)) is None
out = io.StringIO()
with contextlib.redirect_stdout(out):
    assert server.load_presets(cfg) == []
assert "need the save key" in out.getvalue() and "none offered" in out.getvalue(), out.getvalue()
server.SAVE_DAT_KEY = made_up

# v7.12 (#1413 F2): slots.json by the data writer; the upload written and
# checked outside the saves lock; the next 47 finds the check cached
d2 = os.path.join(os.path.dirname(saves.dir), "f2")
sv2 = server.CloudSaves(d2, "http://h")
sv2.defer_slots()
k_f2, _url = sv2.new_slot(4242, "h")
assert k_f2 and not os.path.exists(sv2.slots_path)                  # marked, not written
r_f2 = sv2.save_slots_file()
assert r_f2[:2] == (1, 0) and k_f2 in json.load(open(sv2.slots_path))["slots"], r_f2
assert sv2.save_slots_file() is None                                 # nothing changed since
checks = []
real_check = server.save_check


def check_spy(body, name):
    checks.append(sv2.lock.locked())
    return real_check(body, name)


server.save_check = check_spy
try:
    body_f2 = save_blob(5000, b"f2")
    assert sv2.put(k_f2, body_f2)[0] == 200
    assert checks == [False], checks                                 # checked outside the saves lock
    folder_f2 = sv2.member_dir(4242)
    name_f2 = sv2.stored(folder_f2)[-1]
    with sv2.lock:
        sv2.checked(folder_f2, name_f2)
    assert checks == [False], checks                                 # the 47's check: from the cache
    assert sv2.put(k_f2, body_f2)[0] == 404                          # one use, as before
    assert not [n for n in os.listdir(folder_f2) if n.endswith(".tmp")]
    sv2.save_slots_file()
    assert json.load(open(sv2.slots_path))["slots"][k_f2]["put"] is True
    assert server.CloudSaves(d2, "http://h").slots[k_f2]["put"] is True     # survives a restart
finally:
    server.save_check = real_check
savers_f2 = server.data_savers(None, None, [], sv2)
assert [x[0] for x in savers_f2] == ["cloud save keys"]
assert server.data_savers(None, None, [], saves) == []               # not deferred: written at once, as before

# v7.36 (#1653): a PUT that passes save_check() is checksummed once (by
# save_check), not again for the log line; one that fails it still gets
# blob_note's own check ("not a blob (checksum)")
sums = []
real_sum = server.blob.checksum


def sum_spy(b):
    sums.append(len(b))
    return real_sum(b)


server.blob.checksum = sum_spy
try:
    body_36 = bundle(4000, b"v736")
    assert server.save_check(body_36, named(body_36)) is None
    k36, _url = sv2.new_slot(4243, "h")
    sums.clear()                                                     # the PUT's own from here
    code, text = sv2.put(k36, body_36)
    assert code == 200 and "(blob mode 1, unpacks to " in text and text.endswith("stored, 1 version(s)"), text
    assert sums == [len(body_36) - 8], sums                         # save_check's only
    sums.clear()
    bad_36 = body_36[:20] + bytes([body_36[20] ^ 1]) + body_36[21:]
    k36, _url = sv2.new_slot(4244, "h")
    code, text = sv2.put(k36, bad_36)
    assert code == 200 and "(not a blob (checksum))" in text, text
    assert len(sums) == 2, sums                                      # save_check's, then blob_note's
    assert server.blob_note(body_36, True) == server.blob_note(body_36)
finally:
    server.blob.checksum = real_sum

print("rr3_cc_cloudsave_test: all checks passed")
