#!/usr/bin/env python3
"""Checks rr3_cc_server.py v6.41 --asset-uptake and --asset-uptake-report
(#822 follow-up: the asset download check instead of the 7-day wait).
- AssetUptake: a 10449 records the list offered and the member's latest
  sync; a .txt / .bin GET of an offered list records the list and pack
  (first time only); a GET with no member counts as unknown; a GET of a
  md5 never offered is not recorded; a 10449 at least 60 s after the pack
  marks the restart, an earlier one doesn't; "ios" and "none" syncs
  record only the member;
- the file is written (DirtyFile) and read back;
- offered_md5 reads the md5 out of a 10449 answer;
- through answer_for: a 10449 with --asset-update records the offer;
- the report: OMP racers of the last 14 days only; ready / downloaded /
  list only / offered / another list / not seen; READY yes only when
  nobody blocks and tracking began before the list shipped; unknown
  downloads shown; the default list is the newest offered.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 tools/tests/rr3_cc_asset_uptake_test.py
"""
import http.client
import json
import os
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402
import rr3_cc_blob as blob  # noqa: E402

T0 = 1795000000
A = "a" * 32
B = "b" * 32
DAY = 86400
M = server.FIRST_MEMBER


def path(md5, ext):
    return f"/rr3/live/asset_list_updates/{md5}.{ext}"


def write_results(p, rows):
    with open(p, "w") as f:
        for i, (t, members) in enumerate(rows, 1):
            f.write(json.dumps({"id": i, "settled": t, "players": [{"member": m} for m in members]}) + "\n")


def main():
    assert server.offered_md5(blob.string("asset_list_updates.txt") + blob.string(A)) == A
    assert server.offered_md5(None) is None and server.offered_md5(b"x" * 50) is None

    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, "uptake.json")
        u = server.AssetUptake(f, log=lambda *_: None, now=T0)
        u.offer(M + 1, A, T0 + 10)
        u.offer(M + 2, A, T0 + 11)
        u.offer(M + 3, "ios", T0 + 12)
        u.offer(server.NO_MEMBER, A, T0 + 13)                   # no member: nothing
        u.fetched(path(A, "txt"), M + 1, T0 + 20)
        u.fetched(path(A, "bin"), M + 1, T0 + 21)
        u.fetched(path(A, "bin"), M + 1, T0 + 99)               # first time kept
        u.fetched(path(A, "bin"), 0, T0 + 22)                   # no token: unknown
        u.fetched(path(A, "txt"), 0, T0 + 22)
        u.fetched(path(B, "bin"), M + 2, T0 + 23)               # never offered: not recorded
        u.fetched(path(A, "txt"), M + 2, T0 + 24)
        e = u.data["lists"][A]
        assert e["offered"] == T0 + 10 and e["unknown_bin"] == 1 and e["unknown_txt"] == 1, e
        assert e["members"][str(M + 1)] == {"offered": T0 + 10, "list": T0 + 20, "pack": T0 + 21}, e
        assert B not in u.data["lists"] and u.data["seen"][str(M + 3)] == [T0 + 12, "ios"]
        u.offer(M + 1, A, T0 + 50)                              # too soon after the pack
        assert "restart" not in e["members"][str(M + 1)]
        u.offer(M + 1, A, T0 + 21 + 60)
        assert e["members"][str(M + 1)]["restart"] == T0 + 81
        assert u.save(force=True) is not None
        u2 = server.AssetUptake(f, log=lambda *_: None, now=T0 + 999)
        assert u2.data["since"] == T0 and u2.data["lists"][A]["members"][str(M + 1)]["restart"] == T0 + 81
        print("ok: offers, fetches, unknowns, restart, file")

        # through answer_for
        assets_dir = os.path.join(d, "assets", "data")
        os.makedirs(assets_dir)
        open(os.path.join(assets_dir, "events.dat.nct"), "wb").write(b"x" * 100)
        assets = server.AssetSets(os.path.join(d, "assets"), None, None, None)
        key = server.load_server_key(os.path.join(d, "server.key"))
        times = server.Times(os.path.join(d, "times.json"), None, "PRR", False, server_key=key,
                             members_path=os.path.join(d, "members.json"),
                             usernames_path=os.path.join(d, "usernames.json"))
        h = blob.u32(34, 37, 7469, 0) + blob.string("com.ea.games.r3_row")
        h += b"".join(blob.string(s) for s in ("02:00:00:00:00:00", "aaaaaaaaaaaaaab3",
                                               "11111111-2222-3333-4444-555555555555",
                                               "1234567890123", "Android", "Phone", "14"))
        h += blob.u32(0, 5) + b"".join(blob.u32(i) + blob.string("") * 4 for i in (0, 12, 6, 3, 13))
        h += blob.u32(0xFFFFFFFF)

        def req(*subs):
            body = b"".join(blob.u32(t, t2, 0, len(p)) + p for t, t2, p in subs)
            return blob.wrap(blob.wrap(h + body, 1), 2)
        server.answer_for(req((10459, 1603, blob.u32(0))), times)          # gets a member id
        saved = server.ASSET_UPTAKE[0]
        try:
            server.ASSET_UPTAKE[0] = live = server.AssetUptake(None, log=lambda *_: None)
            reply, info = server.answer_for(req((10449, 2448, blob.u32(0))), times, assets=assets,
                                            build="PRR b60-stable")
            assert "asset update" in info, info
            assert len(live.data["lists"]) == 1 and len(live.data["seen"]) == 1, live.data
            md5 = next(iter(live.data["lists"]))
            assert list(live.data["seen"].values())[0][1] == md5
            # HTTP: a pack GET with no token counts as unknown; a later Range piece doesn't count
            srv = server.CappedHTTPServer(("127.0.0.1", 0), server.make_handler(None, 503, times, assets=assets))
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                for rng in (None, "bytes=0-7", "bytes=8-"):
                    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    c.request("GET", path(md5, "bin"), headers={"Range": rng} if rng else {})
                    r = c.getresponse()
                    r.read()
                    assert r.status in (200, 206), r.status
                    c.close()
            finally:
                srv.shutdown()
            assert live.data["lists"][md5]["unknown_bin"] == 2, live.data       # whole + bytes=0-7
        finally:
            server.ASSET_UPTAKE[0] = saved
        print("ok: answer_for records the 10449 offer; HTTP fetches are counted")

        # the report
        res = os.path.join(d, "results.jsonl")
        now = T0 + 3 * DAY
        write_results(res, [(now - 20 * DAY, [M + 9]),                    # too old: not counted
                            (now - DAY, [M + 1, M + 2]), (now - 2 * DAY, [M + 3, M + 4, 0])])
        text, ok = server.asset_uptake_report(f, res, None, now=now)
        assert not ok and "READY: no (1 racer(s) without the file loaded)" in text, text
        assert "OMP racers of the last 14 days: 4" in text and str(M + 9) not in text, text
        assert f"list only, no pack: 1 ({M + 2})" in text, text
        assert f"on another list (tester, iPhone): 1 ({M + 3})" in text, text
        assert f"not seen since the list shipped: 1 ({M + 4})" in text, text
        assert "list 1, pack 1" in text, text
        u.fetched(path(A, "bin"), M + 2, T0 + 200)
        u.offer(M + 2, A, T0 + 300)
        u.save(force=True)
        text, ok = server.asset_uptake_report(f, res, A, now=now)
        assert ok and "READY: yes" in text and "ready: 2" in text, text
        u.data["since"] = T0 + 11
        u.file.mark()
        u.save(force=True)
        text, ok = server.asset_uptake_report(f, res, A, now=now)
        assert not ok and "tracking began after" in text, text
        text, ok = server.asset_uptake_report(f, res, B, now=now)
        assert not ok and "never offered" in text, text
        text, ok = server.asset_uptake_report(os.path.join(d, "none.json"), res, None, now=now)
        assert not ok and "not read" in text, text
        print("ok: report and READY verdict")
    print("all checks passed")


if __name__ == "__main__":
    main()
