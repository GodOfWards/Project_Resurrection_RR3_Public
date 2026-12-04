#!/usr/bin/env python3
"""Checks the asset update of tools/rr3_cc_server.py v5.31 (issue #292,
analysis/asset-download.md section 4.1) with a made-up file (no game):
- the path hash is the game's (djb2 % 0x106d643d): EA's Audi pack entry
  /vehicles/2012_audi_tt/2012_audi_tt_h.m3g is 0x0f325ce1;
- --asset-update DIR with DIR/data/events.dat.nct builds the list line
  `/data/events.dat.nct  md5  download size  unpacked size` and a pack of
  u32 hash, u32 length, FMASZ1 + zlib body whose md5 and sizes match the
  list and which unpacks to the file;
- 10449 is answered with asset_list_updates.txt and the list's md5; with
  no DIR, or an empty one, it is not answered;
- over HTTP: <list md5>.bin gives the pack (also with the doubled `//`
  of the game's URLs), <list md5>.txt the list and <file md5>.txt the
  body, each after the 8-byte header (v5.32: the list's hash is of
  `asset_list_updates.txt`, as the game names it in its log),
  a Range request gives 206 with Content-Range, an unknown md5 gives 404;
- a changed file gives a new list md5 at once;
- v5.35 (#311): with --asset-test and --asset-testers, a listed member's
  10449 gets the test list ("asset update test"), others the normal one;
  both sets are served; the testers file is read again when it changes;
  with only a test set, unlisted members get no answer.
- v7.11 (#1413 F3): AssetSets.start() builds the sets at once and then
  rebuilds them in its own thread: a request scans nothing, a scan runs
  without the server lock, only putting the result in place runs with it,
  and a changed file is picked up.
- v5.66: an iPhone's 10449 (IDFV header, or a PRR iNN build label) is
  not answered ("no asset update (ios)"), test set or not; an Android
  phone's still is; with --asset-update-ios (ASSET_UPDATE_IOS) iPhones get
  the list again.
- v6.02 (#544): with an iOS set (AssetSets ios_dir, --asset-update-ios DIR)
  and the flag on, an iPhone's 10449 gets the iOS list ("asset update
  ios"), an Android phone the normal one; both sets' files are served; a
  listed tester gets the test set, iPhone or not; without an iOS set an
  iPhone gets the normal list (bare flag); the flag parses with and
  without DIR.
- v6.66: with --asset-update-ios-build 15 an iPhone on i14, i09 or without
  a label gets "no asset update (ios; ... before i15)", tester or not; i15
  and i16 get the iOS set (a listed i15 tester the test set); Android and
  unlabelled non-iPhone syncs are not gated; without --asset-update-ios
  the log is v5.66's.
- v6.50 (#1082): an --asset-testers line can be a build label
  (`PRR b61-stable`): a phone on that build gets the test set ("asset
  update test (build PRR b61-stable)"), another label and no label do
  not; a member id line still works next to it; an invalid line is
  ignored (logged once) and doesn't block the valid ones; a changed file
  is picked up without a restart; an iPhone with a matching label gets the
  test set over the iOS set.
- v6.08: a pack read slowly, for longer than the request deadline
  (REQUEST_S) and the socket timeout (TIMEOUT_S, both cut to 1 s here),
  arrives whole (before: cut at REQUEST_S, and one sendall() got
  TIMEOUT_S for the whole answer); a client that stops reading is still
  dropped after TIMEOUT_S.
- v6.20 (#846): an asset answer's pieces get ASSET_PIECE_S, not
  TIMEOUT_S: a 3 s pause (> TIMEOUT_S, < ASSET_PIECE_S) still gets the
  whole pack; past ASSET_PIECE_S the reader is dropped. A finished .bin
  answer logs "sent N bytes in T ms", a cut one "cut after N of M bytes".
- v6.23 (#857): with --asset-packs every pack CC builds is written to
  DIR/<list md5>.bin (the same bytes, once); with --asset-r2 FILE a GET
  of a listed pack (Range or not, doubled `//` too) gets a 302 to
  --asset-r2-url/<md5>.bin, "-> 302 r2" in the log; the list (.txt) and
  an unlisted pack are still sent by CC; a listed old pack is still
  redirected after a set change; the file is read again when it changes.
It does not show that the game downloads and uses the files; the test
plan in #292 does.

Usage: python3 tools/tests/rr3_cc_assets_test.py
"""
import contextlib
import hashlib
import http.client
import io
import os
import socket
import struct
import sys
import tempfile
import threading
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_blob as blob  # noqa: E402
import rr3_cc_server as server  # noqa: E402
from rr3_cc_leaderboard_test import payloads, request  # noqa: E402
from rr3_cc_stats_test import IDFV, ios_request  # noqa: E402


def strings(payload):
    out, i = [], 0
    while i < len(payload):
        n = struct.unpack_from("<I", payload, i)[0]
        out.append(payload[i + 4:i + 4 + n].decode())
        i += 4 + n
    return out


def get(port, path, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    body = r.read()
    c.close()
    return r.status, dict(r.getheaders()), body


def main():
    assert server.asset_hash("/vehicles/2012_audi_tt/2012_audi_tt_h.m3g") == 0x0F325CE1
    assert server.asset_hash("/data/events.dat.nct") == 0x09CF6B2D

    d = tempfile.mkdtemp()
    root = os.path.join(d, "assets")
    os.makedirs(os.path.join(root, "data"))
    data = b"RRCE" + os.urandom(3000) + b"\0" * 50000
    path = os.path.join(root, "data", "events.dat.nct")
    open(path, "wb").write(data)
    a = server.AssetUpdate(root)

    # list and pack
    payload, info = a.reply_10449()
    name, md5 = strings(payload)
    assert name == "asset_list_updates.txt" and md5 == hashlib.md5(a.list_text).hexdigest(), (name, md5)
    line = a.list_text.decode()
    assert line.endswith("\n") and line.count("\n") == 1
    lp, lmd5, lsize, lunpacked = line.rstrip("\n").split("\t")
    h, n = struct.unpack_from("<II", a.pack, 0)
    body = a.pack[8:]
    assert lp == "/data/events.dat.nct" and h == 0x09CF6B2D and n == len(body) == int(lsize)
    assert hashlib.md5(body).hexdigest() == lmd5 and body[:6] == b"FMASZ1"
    assert zlib.decompress(body[6:]) == data and int(lunpacked) == len(data)

    # 10449 in a sync request
    key = server.load_server_key(os.path.join(d, "server.key"))
    times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                         members_path=os.path.join(d, "members.json"))
    check = (10449, blob.u32(0))
    reply, log = server.answer_for(request(check), times, assets=a)
    assert strings(payloads(reply)[0]) == [name, md5] and "asset update" in log, log
    reply, log = server.answer_for(request(check), times)
    assert reply is None, log
    empty = server.AssetUpdate(os.path.join(d, "nothing"))
    reply, log = server.answer_for(request(check), times, assets=empty)
    assert reply is None and "no asset update" in log, log

    # HTTP
    srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, assets=a))
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        st, hd, b = get(port, f"//rr3/live/asset_list_updates/{md5}.bin")
        assert st == 200 and b == a.pack and hd.get("Accept-Ranges") == "bytes", (st, hd)
        lst = get(port, f"/rr3/live/asset_list_updates/{md5}.txt")[2]
        assert lst == struct.pack("<II", server.asset_hash("asset_list_updates.txt"), len(a.list_text)) + a.list_text
        assert get(port, f"/rr3/live/asset_list_updates/{lmd5}.txt")[2] == a.pack
        st, hd, b = get(port, f"/rr3/live/asset_list_updates/{md5}.bin", {"Range": "bytes=0-7"})
        assert st == 206 and b == a.pack[:8] and hd["Content-Range"] == f"bytes 0-7/{len(a.pack)}", (st, hd)
        st, hd, b = get(port, f"/rr3/live/asset_list_updates/{md5}.bin", {"Range": "bytes=8-"})
        assert st == 206 and b == body
        assert get(port, f"/rr3/live/asset_list_updates/{'0' * 32}.bin")[0] == 404
        assert get(port, "/rr3/live/asset_list_vehicle_x/" + md5 + ".bin")[0] != 200

        # a changed file: new list md5 (files are checked at most once a second)
        open(path, "wb").write(data + b"x")
        time.sleep(1.1)
        new = strings(a.reply_10449()[0])[1]
        assert new != md5 and get(port, f"/rr3/live/asset_list_updates/{new}.bin")[0] == 200
        assert get(port, f"/rr3/live/asset_list_updates/{md5}.bin")[0] == 404
    finally:
        srv.shutdown()

    # v5.35 (#311): tester set for the members in --asset-testers.
    troot = os.path.join(d, "test")
    os.makedirs(os.path.join(troot, "data"))
    open(os.path.join(troot, "data", "jobs.bin.nct"), "wb").write(b"jobs" + os.urandom(500))
    testers = os.path.join(d, "testers.txt")
    sets = server.AssetSets(root, troot, testers)
    reply, log = server.answer_for(request(check), times, assets=sets)        # nobody listed yet
    main_md5 = strings(payloads(reply)[0])[1]
    assert main_md5 == strings(a.reply_10449()[0])[1] and "asset update test" not in log, log
    member = max(times.members.values())
    open(testers, "w").write(f"# testers\n{member}  # Tom\n")
    reply, log = server.answer_for(request(check), times, assets=sets)
    test_md5 = strings(payloads(reply)[0])[1]
    assert test_md5 != main_md5 and "asset update test" in log, log
    assert sets.get(f"/rr3/live/asset_list_updates/{test_md5}.bin") is not None
    assert sets.get(f"/rr3/live/asset_list_updates/{main_md5}.bin") is not None    # both served
    assert sets.get(f"/rr3/live/asset_list_updates/{'0' * 32}.bin") is None
    time.sleep(0.01)
    open(testers, "w").write("1\n")                                            # removed: normal set again
    os.utime(testers, ns=(time.time_ns() + 10 ** 9,) * 2)
    reply, log = server.answer_for(request(check), times, assets=sets)
    assert strings(payloads(reply)[0])[1] == main_md5 and "test" not in log, log
    only_test = server.AssetSets(None, troot, testers)                         # no normal set
    assert server.answer_for(request(check), times, assets=only_test)[0] is None
    open(testers, "w").write(f"{member}\n")
    os.utime(testers, ns=(time.time_ns() + 2 * 10 ** 9,) * 2)
    assert strings(payloads(server.answer_for(request(check), times, assets=only_test)[0])[0])[1] == test_md5

    # v5.66: no asset update for iPhones
    assert server.ASSET_UPDATE_IOS[0] is False
    reply, log = server.answer_for(ios_request(IDFV, check), times, assets=a)
    assert reply is None and "no asset update (ios)" in log, log
    reply, log = server.answer_for(request(check), times, assets=a, build="PRR i06-alpha")
    assert reply is None and "no asset update (ios)" in log, log
    iphone = times.member_id(server.player_key(blob.unwrap(ios_request(IDFV))[0], times.server_key))
    open(testers, "w").write(f"{iphone}\n")                                    # a listed iPhone: still none
    os.utime(testers, ns=(time.time_ns() + 3 * 10 ** 9,) * 2)
    reply, log = server.answer_for(ios_request(IDFV, check), times, assets=sets)
    assert reply is None and "no asset update (ios)" in log, log
    reply, log = server.answer_for(request(check), times, assets=a, build="PRR b53-alpha")
    assert strings(payloads(reply)[0]) == [name, strings(a.reply_10449()[0])[1]], log
    server.ASSET_UPDATE_IOS[0] = True                                          # --asset-update-ios
    try:
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=a)
        assert strings(payloads(reply)[0])[0] == name and "(ios)" not in log, log
    finally:
        server.ASSET_UPDATE_IOS[0] = False

    # v6.02 (#544): an iOS set for iPhones
    iroot = os.path.join(d, "assets-ios")
    os.makedirs(os.path.join(iroot, "data"))
    open(os.path.join(iroot, "data", "events.dat.nct"), "wb").write(b"ios events " + os.urandom(300))
    open(testers, "w").write("1\n")
    os.utime(testers, ns=(time.time_ns() + 4 * 10 ** 9,) * 2)
    isets = server.AssetSets(root, troot, testers, iroot)
    ios_md5 = strings(isets.ios.reply_10449()[0])[1]
    main_now = strings(isets.main.reply_10449()[0])[1]
    assert ios_md5 != main_now
    server.ASSET_UPDATE_IOS[0] = iroot
    try:
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=isets)
        assert strings(payloads(reply)[0])[1] == ios_md5 and "asset update ios" in log, log
        reply, log = server.answer_for(request(check), times, assets=isets, build="PRR i12-stable")
        assert strings(payloads(reply)[0])[1] == ios_md5 and "asset update ios" in log, log    # label alone
        reply, log = server.answer_for(request(check), times, assets=isets)
        assert strings(payloads(reply)[0])[1] == main_now and "ios" not in log, log
        assert isets.get(f"/rr3/live/asset_list_updates/{ios_md5}.bin") is not None
        assert isets.get(f"/rr3/live/asset_list_updates/{main_now}.bin") is not None
        open(testers, "w").write(f"{iphone}\n")                               # a listed iPhone: test set
        os.utime(testers, ns=(time.time_ns() + 5 * 10 ** 9,) * 2)
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=isets)
        assert "asset update test" in log, log
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=a)  # no iOS set: normal list
        assert strings(payloads(reply)[0])[0] == name and "(ios)" not in log, log
        # v6.50 (#1082): iPhone + a listed label: test set over the iOS set
        open(testers, "w").write("PRR i12-stable\n")
        os.utime(testers, ns=(time.time_ns() + 6 * 10 ** 9,) * 2)
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=isets, build="PRR i12-stable")
        assert strings(payloads(reply)[0])[1] == test_md5, log
        assert "asset update test (build PRR i12-stable)" in log, log
        # v6.66: --asset-update-ios-build 15 (asset-path): older and unlabelled iPhones get none
        open(testers, "w").write(f"{iphone}\n")
        os.utime(testers, ns=(time.time_ns() + 7 * 10 ** 9,) * 2)
        server.ASSET_UPDATE_IOS_BUILD[0] = 15
        for b in ("PRR i14-beta", "PRR i09-alpha", None):
            reply, log = server.answer_for(ios_request(IDFV, check), times, assets=isets, build=b)
            assert reply is None and f"no asset update (ios; {b or 'no build label'} before i15)" in log, log
        reply, log = server.answer_for(request(check), times, assets=isets, build="PRR i14-beta")
        assert reply is None and "no asset update (ios; PRR i14-beta before i15)" in log, log
        for b in ("PRR i15-beta", "PRR i16-alpha"):
            reply, log = server.answer_for(request(check), times, assets=isets, build=b)
            assert strings(payloads(reply)[0])[1] == ios_md5 and "asset update ios" in log, (b, log)
        reply, log = server.answer_for(ios_request(IDFV, check), times, assets=isets, build="PRR i15-beta")
        assert strings(payloads(reply)[0])[1] == test_md5, log         # a listed i15 iPhone: test set
        reply, log = server.answer_for(request(check), times, assets=isets, build="PRR b53-alpha")
        assert strings(payloads(reply)[0])[1] == main_now and "ios" not in log, log   # Android: no gate
        reply, log = server.answer_for(request(check), times, assets=isets)
        assert strings(payloads(reply)[0])[1] == main_now, log
        server.ASSET_UPDATE_IOS[0] = False                              # no flag: the gate changes nothing
        reply, log = server.answer_for(request(check), times, assets=isets, build="PRR i15-beta")
        assert reply is None and "(no asset update (ios))" in log, log
    finally:
        server.ASSET_UPDATE_IOS[0] = False
        server.ASSET_UPDATE_IOS_BUILD[0] = 0
    build_labels(times, check, root, troot, testers, test_md5, member)
    slow_reader(d, times)
    r2_packs(d, times)
    background(d)
    print("all checks passed")


def background(d):
    """v7.11 (#1413 F3): AssetSets.start() builds every set at once, then
    rebuilds in its own thread: requests no longer scan (refresh() does
    nothing), a scan runs without the server lock, only install() runs with
    it, and a changed file is picked up within a few seconds."""
    import threading
    import time
    root = os.path.join(d, "bg")
    os.makedirs(os.path.join(root, "data"))
    path = os.path.join(root, "data", "events.dat.nct")
    open(path, "wb").write(b"one" * 1000)
    sets = server.AssetSets(root)
    lk = server.TimedLock()
    scans, installs = [], []
    real_scan, real_install = sets.main.scan, sets.main.install
    sets.main.scan = lambda: (scans.append(lk.locked()), real_scan())[1]
    sets.main.install = lambda new: (installs.append(lk.locked()), real_install(new))[0]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        t = sets.start(lk, every=0.2)
        assert t is not None and t.name == "asset-scan" and sets.main.background
        first = sets.main.list_md5
        assert first and installs == [True] and not any(scans), (first, installs, scans)
        n = len(scans)
        sets.main.refresh()                             # a request: no scan
        sets.main.get("/rr3/live/asset_list_updates/" + first + ".bin")
        assert len(scans) == n or len(scans) == n + 1   # (the thread may have run once meanwhile)
        st = os.stat(path)
        open(path, "wb").write(b"two" * 1000)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        for _ in range(50):
            if sets.main.list_md5 != first:
                break
            time.sleep(0.1)
    assert sets.main.list_md5 != first, "the change was not picked up"
    assert installs == [True, True] and not any(scans), (installs, scans)
    assert "asset update: 1 file(s)" in out.getvalue()
    assert server.AssetSets(None, None).start(lk) is None
    assert threading.active_count() >= 2


def build_labels(times, check, root, troot, testers, test_md5, member):
    """v6.50 (#1082): build label lines in --asset-testers."""
    sets = server.AssetSets(root, troot, testers)
    main_md5 = strings(sets.main.reply_10449()[0])[1]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        open(testers, "w").write("# dev team\n1\nPRR b61-stable  # b61 testing\nPRR b61-gold\nb61-stable\n")
        os.utime(testers, ns=(time.time_ns() + 7 * 10 ** 9,) * 2)
        reply, log = server.answer_for(request(check), times, assets=sets, build="PRR b61-stable")
        assert strings(payloads(reply)[0])[1] == test_md5, log
        assert f"asset update test (build PRR b61-stable) {test_md5}" in log, log
        server.answer_for(request(check), times, assets=sets, build="PRR b61-stable")  # same file: no 2nd read
    read = out.getvalue()
    assert read.count("asset testers") == 1, read                              # logged once per read
    assert "line 4 'PRR b61-gold'" in read and "line 5 'b61-stable'" in read, read
    assert "line 3" not in read and "line 2" not in read, read
    reply, log = server.answer_for(request(check), times, assets=sets, build="PRR b60-stable")  # another label
    assert strings(payloads(reply)[0])[1] == main_md5 and "test" not in log, log
    reply, log = server.answer_for(request(check), times, assets=sets)          # no label
    assert strings(payloads(reply)[0])[1] == main_md5 and "test" not in log, log
    # a member id line still works next to a label (and logs as before)
    with contextlib.redirect_stdout(io.StringIO()):
        open(testers, "w").write(f"{member}\nPRR b61-stable\njunk\n")
        os.utime(testers, ns=(time.time_ns() + 8 * 10 ** 9,) * 2)
        reply, log = server.answer_for(request(check), times, assets=sets, build="PRR b60-stable")
    assert strings(payloads(reply)[0])[1] == test_md5, log
    assert f"asset update test {test_md5}" in log and "(build" not in log, log
    # the label line removed: picked up without a restart
    open(testers, "w").write("1\n")
    os.utime(testers, ns=(time.time_ns() + 9 * 10 ** 9,) * 2)
    reply, log = server.answer_for(request(check), times, assets=sets, build="PRR b61-stable")
    assert strings(payloads(reply)[0])[1] == main_md5 and "test" not in log, log
    # the label is matched exactly
    open(testers, "w").write("PRR b61-stable\n")
    os.utime(testers, ns=(time.time_ns() + 10 * 10 ** 9,) * 2)
    assert "test" in sets.reply_10449(None, False, "PRR b61-stable")[1]
    for other in ("PRR b61-stable ", "prr b61-stable", "PRR b61-stable-x"):
        assert "test" not in sets.reply_10449(None, False, other)[1], other


def r2_packs(d, times):
    """v6.23 (#857): --asset-packs and --asset-r2."""
    root = os.path.join(d, "r2set")
    os.makedirs(os.path.join(root, "data"))
    f = os.path.join(root, "data", "jobs.bin.nct")
    open(f, "wb").write(os.urandom(5000))
    packs, listed = os.path.join(d, "packs"), os.path.join(d, "asset-r2.txt")
    url = "https://assets.example//rr3/live/prr_updates"
    saved = server.ASSET_R2[0]
    server.ASSET_R2[0] = server.AssetR2(listed, url + "/", packs)
    log = io.StringIO()
    srv = None
    try:
        with contextlib.redirect_stdout(log):
            a = server.AssetUpdate(root)
            md5 = strings(a.reply_10449()[0])[1]
            written = os.path.join(packs, f"{md5}.bin")
            assert open(written, "rb").read() == a.pack, "pack file differs from CC's pack"
            assert f"asset pack {md5}: {len(a.pack)} bytes written" in log.getvalue()
            mtime = os.stat(written).st_mtime_ns
            a.sig = None                                    # rebuild: the file is not written again
            a.checked = 0
            a.refresh()
            assert os.stat(written).st_mtime_ns == mtime and os.listdir(packs) == [f"{md5}.bin"]

            srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, assets=a))
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            # not listed (no file yet): CC sends it
            st, hd, b = get(port, f"/rr3/live/asset_list_updates/{md5}.bin")
            assert st == 200 and b == a.pack, st
            # listed: 302 to R2, Range or not, doubled // too
            open(listed, "w").write(f"# uploaded 2026-11-16\n{md5.upper()}\n")
            for path, hdrs in ((f"/rr3/live/asset_list_updates/{md5}.bin", None),
                               (f"//rr3/live/asset_list_updates/{md5}.bin", {"Range": "bytes=0-1023"})):
                st, hd, b = get(port, path, hdrs)
                assert st == 302 and hd["Location"] == f"{url}/{md5}.bin" and b == b"", (st, hd)
                assert hd.get("Content-Length") == "0", hd
            assert " -> 302 r2 " in log.getvalue()
            # the list stays on CC
            st, _, b = get(port, f"/rr3/live/asset_list_updates/{md5}.txt")
            assert st == 200 and b.endswith(a.list_text), st
            # a set change: the new pack is sent by CC, the listed old one still redirected
            open(f, "ab").write(b"x")
            time.sleep(1.1)
            new = strings(a.reply_10449()[0])[1]
            assert new != md5 and os.path.exists(os.path.join(packs, f"{new}.bin"))
            st, _, b = get(port, f"/rr3/live/asset_list_updates/{new}.bin")
            assert st == 200 and b == a.pack, st
            assert get(port, f"/rr3/live/asset_list_updates/{md5}.bin")[0] == 302
            # the file changes: read again (old pack unlisted -> 404, it is no longer CC's)
            open(listed, "w").write(f"{new}\n")
            os.utime(listed, ns=(time.time_ns() + 5 * 10 ** 9,) * 2)
            assert get(port, f"/rr3/live/asset_list_updates/{new}.bin")[0] == 302
            assert get(port, f"/rr3/live/asset_list_updates/{md5}.bin")[0] == 404
            # no --asset-r2 at all: as before
            server.ASSET_R2[0] = None
            assert get(port, f"/rr3/live/asset_list_updates/{new}.bin")[0] == 200
    finally:
        server.ASSET_R2[0] = saved
        if srv:
            srv.shutdown()


def slow_reader(d, times):
    """v6.08: a slow phone gets the whole pack; a stalled one is dropped."""
    root = os.path.join(d, "big")
    os.makedirs(os.path.join(root, "data"))
    open(os.path.join(root, "data", "big.bin"), "wb").write(os.urandom(16 << 20))  # incompressible
    big = server.AssetUpdate(root)
    md5 = strings(big.reply_10449()[0])[1]
    saved = server.REQUEST_S, server.TIMEOUT_S
    server.REQUEST_S = server.TIMEOUT_S = 1             # read at class creation, in make_handler
    try:
        srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, assets=big))
    finally:
        server.REQUEST_S, server.TIMEOUT_S = saved
    server.REQUEST_S = 1                                # the deadline is read when it starts
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def fetch(pause):
        """GET the pack; `pause(got)` sleeps between reads. -> (body bytes, seconds)."""
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 64 << 10)
        s.settimeout(10)
        s.connect(("127.0.0.1", port))
        s.sendall(f"GET //rr3/live/asset_list_updates/{md5}.bin HTTP/1.1\r\nHost: x\r\n\r\n".encode())
        buf, t0 = b"", time.monotonic()
        while b"\r\n\r\n" not in buf:
            buf += s.recv(4096)
        head, body = buf.split(b"\r\n\r\n", 1)
        length = int(next(ln.split(b":")[1] for ln in head.split(b"\r\n")
                          if ln.lower().startswith(b"content-length")))
        got = len(body)
        while got < length:
            pause(got)
            chunk = s.recv(256 << 10)
            if not chunk:
                break
            got += len(chunk)
        s.close()
        return got, length, time.monotonic() - t0

    def stall_once(seconds):
        stalled = [False]

        def stall(got):
            if not stalled[0] and got > (1 << 20):
                stalled[0] = True
                time.sleep(seconds)
        return stall

    def wait_for(log, text):
        for _ in range(50):
            if text in log.getvalue():
                return
            time.sleep(0.1)
        raise AssertionError(f"no {text!r} line in: {log.getvalue()[-500:]}")

    saved_piece = server.ASSET_PIECE_S
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log):
            # steady but slow: about 3 s in all, never more than 0.05 s between reads
            got, length, took = fetch(lambda got: time.sleep(0.05))
            assert length == len(big.pack) and got == length, (got, length)
            assert took > 2, f"not slow enough to test the deadline ({took:.1f} s)"
            wait_for(log, f".bin sent {length} bytes in ")
            # v6.20: stops reading for 3 s (> TIMEOUT_S, < ASSET_PIECE_S): still whole
            server.ASSET_PIECE_S = 6
            got, length, _ = fetch(stall_once(3))
            assert got == length, f"a 3 s pause lost the pack ({got} of {length})"
            # stops reading for 3 s with ASSET_PIECE_S 1: dropped, the rest never comes
            server.ASSET_PIECE_S = 1
            got, length, _ = fetch(stall_once(3))
            assert got < length, "a stalled reader was not dropped"
            wait_for(log, f" of {length} bytes, ")
            assert ".bin cut after " in log.getvalue(), log.getvalue()[-500:]
    finally:
        server.ASSET_PIECE_S = saved_piece
        server.REQUEST_S = saved[0]
        srv.shutdown()


if __name__ == "__main__":
    main()
