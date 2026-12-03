#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_packs.py on made-up lists (no game file):
- lists are read from an .ipa-like zip and from a folder; a header line and
  junk lines are skipped; the list md5 is the md5 of the file;
- an iOS entry is covered when an Android list has the same path and md5
  (also when only the size field differs), "other md5" when the path has
  other bytes, "missing" when the path isn't in any Android list;
- per-list counts, FULL, the Android source lists, --list and --csv.
- v1.6 cache: the written asset_list_base.txtCache.txt starts with u32
  0xa4f6f39d, u32 4 and the client-number line (from the iOS lists' header,
  --client or --like), then "path<TAB>md5" lines sorted by path; a file is
  named only if it (plain or FMASZ1 + zlib 6) has the list md5; a missing
  file or another version is not named and makes its list incomplete
  (--csv rows, statuses); --size-only names a right-size file without the
  md5 check; a path two lists share is named once; lists with different
  header versions need --client; nothing found writes no file (exit 1);
  read_cache reads the written file back; a file without the header is
  refused by --like;
- v1.5 --fill-guard: a 480x320 entry with a 960x640 twin in any list is
  filled; one without stays missing (its list unwritten), counted as "not
  filled"; --fill-guard without --fill is refused;
- v1.4 build --fill: a missing entry under a fill folder is written as
  zeros of its download size (header right, offsets of the next entries
  unchanged), counted as "filled", listed in --filled-csv; a missing entry
  outside the fill folders still leaves the list unwritten; a folder name
  that only starts the same ("480x3200") is not filled; fill_prefixes
  normalises slashes;
- v1.3 pick: needed files found by path suffix in a zip (any prefix, a
  __MACOSX "._" twin ignored) and in a folder; taken only on the md5 (plain
  file, FMASZ1 + zlib 6 of it, or a stored FMASZ1 body unpacked); another
  version reported as "other"; the first --from wins; the out zip holds
  unpacked files at the list paths and works as a build --depot; --csv
  keeps the rows not taken;
- v1.2: pack bodies are found by md5 (headers 0xDEADBEEF as in devel's
  packs, or real hashes; a truncated last entry skipped);
- v1.1 build: a body from an unpacked file as is (plain) or FMASZ1 + zlib 6
  (compressed), an .ios.atlas converted from an .android.atlas (in a depot
  and inside an Android pack), a body cut from an Android pack (header
  checked), the IPA's copy; every body md5-checked (a wrong-version file
  isn't used); a list with an entry not found isn't written and leaves no
  .tmp; the written pack has djb2 headers and the bodies in list order;
  --dry-run writes nothing; asset_hash matches the known values.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_packs_test.py
"""
import contextlib
import csv
import hashlib
import io
import os
import sys
import struct
import tempfile
import zipfile
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_packs as P  # noqa: E402

A, B, C, D = "a" * 32, "b" * 32, "c" * 32, "d" * 32


def lst(*rows, header=True):
    out = b"\x9d\xf3\xf6\xa4\x04\x00\x00\x007469\n" if header else b""
    for path, md5, dl, un in rows:
        out += f"{path}\t{md5}\t{dl}\t{un}\n".encode()
    return out + b"junk line\n\n"


def main():
    with tempfile.TemporaryDirectory() as d:
        ipa = os.path.join(d, "x.ipa")
        ios_car = lst(("/vehicles/car/car.m3g", A, 100, 300), ("/vehicles/car/car.ptc.pvr.z", B, 50, 50))
        ios_trk = lst(("/Tracks/t/t.fmc", C, 10, 20), ("/Tracks/t/t.ptc.pvr.z", D, 5, 5), header=False)
        with zipfile.ZipFile(ipa, "w") as z:
            z.writestr("Payload/RealRacing3.app/res/asset_list_vehicle_car.txt", ios_car)
            z.writestr("Payload/RealRacing3.app/res/asset_list_track_t.txt", ios_trk)
            z.writestr("Payload/RealRacing3.app/res/other.txt", b"x")
        andir = os.path.join(d, "android", "res")
        os.makedirs(andir)
        open(os.path.join(andir, "asset_list_vehicle_car.txt"), "wb").write(lst(
            ("/vehicles/car/car.m3g", A, 100, 300), ("/vehicles/car/car.ptc.pvr.z", B, 50, 50),
            ("/vehicles/car/car.atc.dds.z", "e" * 32, 60, 60)))
        open(os.path.join(andir, "asset_list_track_t.txt"), "wb").write(lst(
            ("/Tracks/t/t.fmc", C, 11, 20), ("/Tracks/t/t.ptc.pvr.z", "f" * 32, 5, 5)))

        ios = P.read_lists(ipa)
        assert set(ios) == {"asset_list_vehicle_car", "asset_list_track_t"}, ios
        assert ios["asset_list_vehicle_car"][0] == hashlib.md5(ios_car).hexdigest()
        assert len(ios["asset_list_vehicle_car"][1]) == 2 and ios["asset_list_vehicle_car"][1][0] == (
            "/vehicles/car/car.m3g", A, 100, 300)
        android = P.read_lists(os.path.join(d, "android"))
        assert len(android) == 2

        report, rows = P.coverage(ios, android)
        r = {x["name"]: x for x in report}
        car, trk = r["asset_list_vehicle_car"], r["asset_list_track_t"]
        assert (car["entries"], car["covered"], car["other"], car["missing"]) == (2, 2, 0, 0), car
        assert car["sources"] == {"asset_list_vehicle_car"} and car["covered_bytes"] == 150
        assert (trk["covered"], trk["other"], trk["missing"]) == (1, 1, 0), trk   # size differs: still covered
        st = {(row[0], row[1]): row[4] for row in rows}
        assert st[("asset_list_track_t", "/Tracks/t/t.ptc.pvr.z")] == "other md5"

        open(os.path.join(andir, "asset_list_track_t.txt"), "wb").write(lst(("/Tracks/t/t.fmc", C, 10, 20)))
        report, _ = P.coverage(ios, P.read_lists(os.path.join(d, "android")), only={"asset_list_track_t"})
        assert len(report) == 1 and report[0]["missing"] == 1, report

        out = os.path.join(d, "o.csv")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert P.main(["coverage", "--ios", ipa, "--android", os.path.join(d, "android"), "--csv", out]) == 0
        text = log.getvalue()
        assert "asset_list_vehicle_car" in text and "FULL" in text and "1 fully covered" in text, text
        got = list(csv.reader(open(out)))
        assert got[0][:5] == ["ios_list", "path", "md5", "download_size", "status"] and len(got) == 5, got
        for bad in (os.path.join(d, "nope"), os.path.join(d, "o.csv")):
            try:
                P.read_lists(bad)
            except SystemExit:
                continue
            raise AssertionError(f"accepted {bad}")
    build_test()
    pick_test()
    fill_test()
    guard_test()
    cache_test()
    print("rr3_ios_packs_test: OK")


def md5(b):
    return hashlib.md5(b).hexdigest()


def line(path, body, unpacked_len):
    return f"{path}\t{md5(body)}\t{len(body)}\t{unpacked_len}\n".encode()


def build_test():
    assert P.asset_hash("/vehicles/2012_audi_tt/2012_audi_tt_h.m3g") == 0x0F325CE1
    assert P.asset_hash("/data/events.dat.nct") == 0x09CF6B2D
    AND = b'<atlas_images texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds" hash="x">\n<image/>\n'
    IOS = AND.replace(P.ATLAS_ANDROID, P.ATLAS_IOS)
    tex = b"PVR texture bytes" * 10                      # stored plain
    mdl = b"model data " * 50                            # stored compressed
    pk_only = b"only in the android pack " * 20          # compressed, not on disk
    atlas2_and = AND.replace(b'hash="x"', b'hash="y"')   # its iOS twin only in the pack
    ipa_file = b"ios only file" * 5
    with tempfile.TemporaryDirectory() as d:
        depot = os.path.join(d, "depot")
        os.makedirs(os.path.join(depot, "vehicles", "car"))
        open(os.path.join(depot, "vehicles/car/car.ptc.pvr.z"), "wb").write(tex)
        open(os.path.join(depot, "vehicles/car/car.m3g"), "wb").write(mdl)
        open(os.path.join(depot, "vehicles/car/sprites.android.atlas"), "wb").write(AND)
        z = lambda b: P.FMASZ + zlib.compress(b, 6)
        # Android list + its pack
        alist = (line("/gui/pk.bin", z(pk_only), len(pk_only)) + line("/gui/s.android.atlas", z(atlas2_and), len(atlas2_and)))
        adir = os.path.join(d, "alists")
        os.makedirs(adir)
        open(os.path.join(adir, "asset_list_gui.txt"), "wb").write(alist)
        packdir = os.path.join(d, "server_assets", "rr3", "live", "asset_list_gui")
        os.makedirs(packdir)
        # devel's packs carry 0xDEADBEEF, not djb2(path), in the header (box, 2026-11-07)
        pack = b"".join(struct.pack("<II", 0xDEADBEEF, len(b)) + b
                        for b in (z(pk_only), z(atlas2_and), z(b"other version of pk.bin")))
        open(os.path.join(packdir, md5(alist) + ".bin"), "wb").write(pack)
        # an EA-style pack (real hashes) is read the same way; a truncated last entry is skipped
        open(os.path.join(packdir, "ea.bin"), "wb").write(
            struct.pack("<II", P.asset_hash("/gui/x"), 3) + b"abc" + struct.pack("<II", 1, 99) + b"short")
        ipa = os.path.join(d, "x.ipa")
        with zipfile.ZipFile(ipa, "w") as zf:
            zf.writestr("Payload/RealRacing3.app/res/gui/only.ios.bin", ipa_file)
            zf.writestr("Payload/RealRacing3.app/res/vehicles/car/old.m3g", b"old version")
        IOS2 = atlas2_and.replace(P.ATLAS_ANDROID, P.ATLAS_IOS)
        car = (line("/vehicles/car/car.ptc.pvr.z", tex, len(tex)) + line("/vehicles/car/car.m3g", z(mdl), len(mdl))
               + line("/vehicles/car/sprites.ios.atlas", z(IOS), len(IOS)))
        gui = (line("/gui/pk.bin", z(pk_only), len(pk_only)) + line("/gui/s.ios.atlas", z(IOS2), len(IOS2))
               + line("/gui/only.ios.bin", ipa_file, len(ipa_file)))
        bad = line("/vehicles/car/old.m3g", b"new version", 11)     # the IPA has another version
        idir = os.path.join(d, "ios")
        os.makedirs(idir)
        for n, b in (("asset_list_vehicle_car", car), ("asset_list_gui", gui), ("asset_list_bad", bad)):
            open(os.path.join(idir, n + ".txt"), "wb").write(b)
        ios = P.read_lists(idir)
        src = P.Sources([depot], os.path.join(d, "server_assets"), adir, ipa)
        out = os.path.join(d, "out")

        rep = {r["name"]: r for r in P.build(ios, src, out, dry=True)}
        assert not os.path.exists(out), "dry run wrote"
        # pack bodies are found by md5, without any Android list or header hash (box bugs, 2026-11-05/07)
        nolist = P.Sources([depot], os.path.join(d, "server_assets"), None, ipa)
        assert (nolist.pack_files, nolist.pack_entries) == (2, 4), (nolist.pack_files, nolist.pack_entries)
        assert md5(b"abc") in nolist.by_md5 and md5(z(IOS2)) in nolist.by_md5
        assert {r["name"]: r["sources"] for r in P.build(ios, nolist, out, dry=True)}["asset_list_gui"] == {
            "android pack": 1, "android pack atlas": 1, "ipa": 1}
        assert rep["asset_list_vehicle_car"]["sources"] == {"depot": 2, "depot atlas": 1}, rep
        assert rep["asset_list_gui"]["sources"] == {"android pack": 1, "android pack atlas": 1, "ipa": 1}, rep
        assert rep["asset_list_bad"]["missing"] == [("/vehicles/car/old.m3g", md5(b"new version"))]

        rep = {r["name"]: r for r in P.build(ios, src, out)}
        assert rep["asset_list_bad"]["written"] is None
        assert not os.path.exists(os.path.join(out, "rr3", "live", "asset_list_bad")), "incomplete list left files"
        for name, lst, want in (("asset_list_vehicle_car", car, [tex, z(mdl), z(IOS)]),
                                ("asset_list_gui", gui, [z(pk_only), z(IOS2), ipa_file])):
            f = os.path.join(out, "rr3", "live", name, md5(lst) + ".bin")
            assert rep[name]["written"] == f and os.path.isfile(f), rep[name]
            data, off, got = open(f, "rb").read(), 0, []
            paths = [e[0] for e in P.parse_list(lst)]
            while off < len(data):
                h, n = struct.unpack_from("<II", data, off)
                assert h == P.asset_hash(paths[len(got)]), "entry hash"
                got.append(data[off + 8:off + 8 + n])
                off += 8 + n
            assert got == want, name
        with contextlib.redirect_stdout(io.StringIO()) as log:
            rc = P.main(["build", "--ios", idir, "--android-lists", adir, "--depot", depot, "--packs",
                         os.path.join(d, "server_assets"), "--ipa", ipa, "--out", os.path.join(d, "o2"),
                         "--csv", os.path.join(d, "miss.csv")])
        assert rc == 0 and "2 of 3 iOS lists written" in log.getvalue() and "incomplete asset_list_bad" in log.getvalue(), log.getvalue()
        assert len(list(csv.reader(open(os.path.join(d, "miss.csv"))))) == 2


def pick_test():
    z = lambda b: P.FMASZ + zlib.compress(b, 6)
    atlas = b'<atlas texture_formats=".ptc.pvr" hash="q"/>' * 3
    tex = b"PVR gui texture" * 9
    stored = b"stored compressed on the device" * 4
    with tempfile.TemporaryDirectory() as d:
        need = os.path.join(d, "need.csv")
        rows = [("/gui_assets/960x640/quests/a/sprites.ios.atlas", z(atlas), len(atlas)),
                ("/gui_assets/960x640/quests/a/sprites_0.rgb.pvr.z", tex, len(tex)),
                ("/gui_assets/2048x1536/events/b/s.ios.atlas", z(stored), len(stored)),
                ("/Tracks/spa/circuit/low/spa.pvs", b"new pvs", 7),
                ("/gui_assets/480x320/ltd_timed_series/c/x.pvr.z", b"never sent", 10)]
        with open(need, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["path", "md5", "download_size", "unpacked_size", "ios_lists"])
            for pth, body, un in rows:
                w.writerow([pth, md5(body), len(body), un, "asset_list_x"])
        src1 = os.path.join(d, "container.zip")
        with zipfile.ZipFile(src1, "w") as zf:
            pre = "036D/Library/Caches"
            zf.writestr(pre + "/gui_assets/960x640/quests/a/sprites.ios.atlas", atlas)       # unpacked on device
            zf.writestr("__MACOSX/036D/Library/Caches/gui_assets/960x640/quests/a/._sprites_0.rgb.pvr.z", b"junk")
            zf.writestr(pre + "/gui_assets/960x640/quests/a/sprites_0.rgb.pvr.z", tex)
            zf.writestr(pre + "/gui_assets/2048x1536/events/b/s.ios.atlas", z(stored))      # stored packed
            zf.writestr(pre + "/Tracks/spa/circuit/low/spa.pvs", b"old pvs")                # other version
            zf.writestr(pre + "/gui_assets/960x640/quests/a/unneeded.pvr.z", b"x")
        src2 = os.path.join(d, "phone")
        os.makedirs(os.path.join(src2, "Library", "Caches", "Tracks", "spa", "circuit", "low"))
        open(os.path.join(src2, "Library", "Caches", "Tracks", "spa", "circuit", "low", "spa.pvs"), "wb").write(b"new pvs")
        out, left = os.path.join(d, "extra.zip"), os.path.join(d, "left.csv")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert P.main(["pick", "--need", need, "--from", src1, "--from", src2, "--out", out, "--csv", left]) == 0
        text = log.getvalue()
        assert "needed 5, taken 4, other version 0, not found 1" in text, text
        with zipfile.ZipFile(out) as zf:
            got = {n: zf.read(n) for n in zf.namelist()}
        assert got == {"gui_assets/960x640/quests/a/sprites.ios.atlas": atlas,
                       "gui_assets/960x640/quests/a/sprites_0.rgb.pvr.z": tex,
                       "gui_assets/2048x1536/events/b/s.ios.atlas": stored,
                       "Tracks/spa/circuit/low/spa.pvs": b"new pvs"}, sorted(got)
        lrows = list(csv.DictReader(open(left)))
        assert [r["path"] for r in lrows] == ["/gui_assets/480x320/ltd_timed_series/c/x.pvr.z"], lrows
        assert set(lrows[0]) == {"path", "md5", "download_size", "unpacked_size", "ios_lists"}
        # only the other version: reported as such
        with contextlib.redirect_stdout(io.StringIO()) as log:
            P.main(["pick", "--need", need, "--from", src1, "--out", out])
        assert "taken 3, other version 1, not found 1" in log.getvalue(), log.getvalue()
        # the out zip, unzipped, is a build --depot: the pack bodies match the list md5s
        dep = os.path.join(d, "dep")
        with zipfile.ZipFile(out) as zf:
            zf.extractall(dep)
        src = P.Sources([dep])
        for pth, body, un in rows[:3]:
            b, how = src.find(pth, md5(body), len(body), un)
            assert b == body and how == "depot", pth


def fill_test():
    assert P.fill_prefixes(" gui_assets/480x320, /gui_assets/960x640/ ,") == (
        "/gui_assets/480x320/", "/gui_assets/960x640/")
    real = b"2048 texture" * 7
    with tempfile.TemporaryDirectory() as d:
        depot = os.path.join(d, "depot")
        os.makedirs(os.path.join(depot, "gui_assets", "2048x1536", "e"))
        open(os.path.join(depot, "gui_assets/2048x1536/e/a.pvr.z"), "wb").write(real)
        ok = (line("/gui_assets/480x320/e/a.pvr.z", b"small" * 3, 15)
              + line("/gui_assets/2048x1536/e/a.pvr.z", real, len(real))
              + line("/gui_assets/960x640/e/a.ios.atlas", b"FMASZ1zz", 40))
        bad = (line("/gui_assets/2048x1536/e/gone.pvr.z", b"gone", 4)
               + line("/gui_assets/480x320/e/b.pvr.z", b"bb", 2))
        near = line("/gui_assets/480x3200/e/c.pvr.z", b"cc", 2)
        idir = os.path.join(d, "ios")
        os.makedirs(idir)
        for n, b in (("asset_list_lts_ok", ok), ("asset_list_lts_bad", bad), ("asset_list_lts_near", near)):
            open(os.path.join(idir, n + ".txt"), "wb").write(b)
        out, fcsv = os.path.join(d, "out"), os.path.join(d, "filled.csv")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            rc = P.main(["build", "--ios", idir, "--depot", depot, "--out", out,
                         "--fill", "gui_assets/480x320,gui_assets/960x640", "--filled-csv", fcsv])
        text = log.getvalue()
        assert rc == 0 and "1 of 3 iOS lists written" in text, text
        assert "filled with zeros" in text and ": 3 entries; 1 of the complete lists" in text, text
        f = os.path.join(out, "rr3", "live", "asset_list_lts_ok", md5(ok) + ".bin")
        data, off, got = open(f, "rb").read(), 0, []
        while off < len(data):
            h, n = struct.unpack_from("<II", data, off)
            got.append((h, data[off + 8:off + 8 + n]))
            off += 8 + n
        assert got == [(P.asset_hash("/gui_assets/480x320/e/a.pvr.z"), bytes(15)),
                       (P.asset_hash("/gui_assets/2048x1536/e/a.pvr.z"), real),
                       (P.asset_hash("/gui_assets/960x640/e/a.ios.atlas"), bytes(8))], got
        assert not os.path.exists(os.path.join(out, "rr3", "live", "asset_list_lts_bad"))
        assert not os.path.exists(os.path.join(out, "rr3", "live", "asset_list_lts_near"))
        rows = list(csv.reader(open(fcsv)))
        assert rows[0] == ["ios_list", "path", "md5"] and len(rows) == 4, rows
        assert {r[1] for r in rows[1:]} == {"/gui_assets/480x320/e/a.pvr.z", "/gui_assets/960x640/e/a.ios.atlas",
                                            "/gui_assets/480x320/e/b.pvr.z"}, rows
        # without --fill nothing changes (v1.3 behaviour)
        rep = {r["name"]: r for r in P.build(P.read_lists(idir), P.Sources([depot]), out, dry=True)}
        assert len(rep["asset_list_lts_ok"]["missing"]) == 2 and not rep["asset_list_lts_ok"]["filled"]


def guard_test():
    real = b"2048 card" * 5
    with tempfile.TemporaryDirectory() as d:
        depot = os.path.join(d, "depot")
        for sub in ("a", "b"):
            os.makedirs(os.path.join(depot, "gui_assets", "2048x1536", sub))
            open(os.path.join(depot, "gui_assets", "2048x1536", sub, "s.pvr.z"), "wb").write(real)
        # list "twinned": its 480 file has a 960 twin (listed in another list); list "lone": no 960 twin
        twinned = line("/gui_assets/480x320/a/s.pvr.z", b"x" * 6, 6) + line("/gui_assets/2048x1536/a/s.pvr.z", real, len(real))
        other = line("/gui_assets/960x640/a/s.pvr.z", b"y" * 7, 7)
        lone = line("/gui_assets/480x320/b/s.pvr.z", b"z" * 8, 8) + line("/gui_assets/2048x1536/b/s.pvr.z", real, len(real))
        idir = os.path.join(d, "ios")
        os.makedirs(idir)
        for n, b in (("asset_list_group_twinned", twinned), ("asset_list_group_other", other),
                     ("asset_list_group_lone", lone)):
            open(os.path.join(idir, n + ".txt"), "wb").write(b)
        out = os.path.join(d, "out")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            P.main(["build", "--ios", idir, "--depot", depot, "--out", out, "--fill", "gui_assets/480x320",
                    "--fill-guard", "gui_assets/960x640"])
        text = log.getvalue()
        assert "1 of 3 iOS lists written" in text, text
        assert "not filled, no twin under /gui_assets/960x640/: 1 entries in 1 lists: asset_list_group_lone" in text, text
        live = os.path.join(out, "rr3", "live")
        assert os.listdir(live) == ["asset_list_group_twinned"], os.listdir(live)
        rep = {r["name"]: r for r in P.build(P.read_lists(idir), P.Sources([depot]), out, dry=True,
                                             fill=P.fill_prefixes("gui_assets/480x320"))}
        assert rep["asset_list_group_lone"]["filled"] and not rep["asset_list_group_lone"]["missing"], "no guard: filled"
        try:
            P.main(["build", "--ios", idir, "--out", out, "--fill-guard", "gui_assets/960x640"])
        except SystemExit as e:
            assert "needs --fill" in str(e)
        else:
            raise AssertionError("--fill-guard without --fill accepted")


def cache_test():
    plain = b"plain bytes " * 10
    big = b"compress me " * 200
    zbody = P.FMASZ + zlib.compress(big, P.ZLEVEL)
    with tempfile.TemporaryDirectory() as d:
        idir, files = os.path.join(d, "lists"), os.path.join(d, "Caches")
        os.makedirs(idir)
        for rel, data in (("vehicles/car/a.bin", plain), ("vehicles/car/b.m3g", big),
                          ("Tracks/t/old.bin", b"older version"), ("gui_assets/x.pvr.z", b"x" * 7)):
            full = os.path.join(files, *rel.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "wb").write(data)
        car = lst(("/vehicles/car/b.m3g", md5(zbody), len(zbody), len(big)),
                  ("/vehicles/car/a.bin", md5(plain), len(plain), len(plain)))
        track = lst(("/Tracks/t/old.bin", md5(b"new version"), 11, 11),
                    ("/vehicles/car/a.bin", md5(plain), len(plain), len(plain)),
                    ("/Tracks/t/gone.bin", C, 5, 5))
        gui = lst(("/gui_assets/x.pvr.z", D, 7, 7))
        for n, data in (("asset_list_vehicle_car.txt", car), ("asset_list_track_t.txt", track),
                        ("asset_list_gui.txt", gui)):
            open(os.path.join(idir, n), "wb").write(data)
        out, rows = os.path.join(d, "asset_list_base.txtCache.txt"), os.path.join(d, "not.csv")
        with contextlib.redirect_stdout(io.StringIO()) as o:
            assert P.main(["cache", "--ios", idir, "--files", files, "--out", out, "--csv", rows]) == 0
        data = open(out, "rb").read()
        assert data.startswith(struct.pack("<II", 0xA4F6F39D, 4) + b"7469\n"), data[:16]
        body = data[13:].decode().splitlines()
        assert body == [f"/vehicles/car/a.bin\t{md5(plain)}", f"/vehicles/car/b.m3g\t{md5(zbody)}"], body
        assert P.read_cache(out) == ("7469", {"/vehicles/car/a.bin": md5(plain), "/vehicles/car/b.m3g": md5(zbody)})
        text = o.getvalue()
        assert "complete 1" in text and "incomplete asset_list_track_t" in text and "named 3" in text, text
        got = {(r["path"], r["status"]) for r in csv.DictReader(open(rows))}
        assert got == {("/Tracks/t/old.bin", "other"), ("/Tracks/t/gone.bin", "missing"),
                       ("/gui_assets/x.pvr.z", "other")}, got
        # --size-only: the right-size GUI file is named without its md5
        with contextlib.redirect_stdout(io.StringIO()):
            P.main(["cache", "--ios", idir, "--files", files, "--out", out, "--size-only", "--client", "8000"])
        v, named = P.read_cache(out)
        assert v == "8000" and named["/gui_assets/x.pvr.z"] == D and "/Tracks/t/old.bin" not in named, named
        # --like takes the version of an existing cache; a file without the header is refused
        like = os.path.join(d, "like.txt")
        open(like, "wb").write(struct.pack("<II", 0xA4F6F39D, 4) + b"7470\n/x\t" + A.encode() + b"\n")
        with contextlib.redirect_stdout(io.StringIO()):
            P.main(["cache", "--ios", idir, "--files", files, "--out", out, "--like", like])
        assert P.read_cache(out)[0] == "7470"
        open(like, "wb").write(b"7469\n")
        try:
            P.main(["cache", "--ios", idir, "--files", files, "--out", out, "--like", like])
        except SystemExit as e:
            assert "not a cache list" in str(e)
        else:
            raise AssertionError("--like without header accepted")
        # lists that disagree on the version need --client
        open(os.path.join(idir, "asset_list_gui.txt"), "wb").write(
            struct.pack("<II", 0xA4F6F39D, 4) + b"9999\n/gui_assets/x.pvr.z\t" + D.encode() + b"\t7\t7\n")
        try:
            P.main(["cache", "--ios", idir, "--files", files, "--out", out])
        except SystemExit as e:
            assert "give --client" in str(e)
        else:
            raise AssertionError("mixed versions accepted")
        # nothing found: no file, exit 1
        empty, out2 = os.path.join(d, "empty"), os.path.join(d, "none.txt")
        os.makedirs(empty)
        with contextlib.redirect_stdout(io.StringIO()):
            assert P.main(["cache", "--ios", idir, "--files", empty, "--out", out2, "--client", "7469"]) == 1
        assert not os.path.exists(out2)


if __name__ == "__main__":
    main()
