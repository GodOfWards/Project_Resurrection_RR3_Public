#!/usr/bin/env python3
"""Checks tools/rr3_ios_asset_set.py (the iPhones' asset update folder,
docs/ios-asset-set.md):
- rule 3's atlas conversion is rr3_ios_packs.py's (Android's four formats
  -> ".ptc.pvr"); a ".rgb.pvr" index is kept byte for byte; any other
  index is refused;
- `ours` builds exactly OURS's 11 files with the repo's tools (card data
  v10, PRR tile data v4, gearbox DisplayMenu.gui), and the tools' own
  outputs agree;
- `build` on a made-up Android set: the flag images' .etc/.atc/.dxt
  variants are dropped and .ptc.pvr.z kept; events.dat and the car file
  copied unchanged; the Android set's older card layout replaced by ours;
  the tab bar, the tile files and DisplayMenu.gui added; the OMP atlas
  and a foreign Android-format atlas get their sprites.ios.atlas (the OMP
  one EA's bytes); nothing else;
- `check OUT --android` passes on it; a changed file, a GPU variant, a
  missing .ios.atlas, a changed one of ours each fail it; `check OUT`
  alone checks the rules;
- `build --ours DIR` (DIR from `ours`) writes the same folder; a changed
  file in DIR is refused;
- refusals: a non-empty OUT, --manifest inside OUT, a missing or wrong
  old-soundtrack file (--allow-missing builds anyway), an atlas index in
  another format;
- the list md5 the tool prints is the one CC v6.65 offers an iPhone from
  that folder (AssetSets ios_dir, "asset update ios <md5>"), and an
  Android phone still gets the normal set.

Usage: python3 tools/tests/rr3_ios_asset_set_test.py (needs the repo's
game/ data, cairosvg, svgpathtools, Pillow, as rr3_prr_tile_data_test.py)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "fonts/ConduitITCPro-Bold.otf",
          "gui/DisplayMenu.gui",
          "gui/nfs-tile",
          "gui/omp-2018")  # #1350: every game/ file it reads
import contextlib
import hashlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.join(TOOLS, "..", "ios", "tools"))
import rr3_ios_asset_set as T  # noqa: E402
import rr3_ios_packs  # noqa: E402

AND4 = b'<atlas_images texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds" linear_filter="True">\n</atlas_images>\n'
FAKE_MUSIC = {p: ("song " + p).encode() for p in T.MUSIC}


def md5(b):
    return hashlib.md5(b).hexdigest()


def run(*argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = T.main(list(argv))
    return rc, out.getvalue() + err.getvalue()


def write(root, files):
    for p, data in files.items():
        dst = os.path.join(root, *p.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(data)


def android_set(ours):
    files = dict(FAKE_MUSIC)
    files["data/events.dat.nct"] = b"events"
    files["vehicles/data/101_2010_bmw_z4_gt3.bin.nct"] = b"car"
    files["vehicles/data/custom.decals.nct"] = b"decals"
    for ext in (".etc.dds.z", ".atc.dds.z", ".dxt.dds.z", ".ptc.pvr.z"):
        files["vehicles/decals/flags/flag_chile" + ext] = b"flag" + ext.encode()
    files["gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui"] = b"card v4"
    for k in ("gui_assets/960x640/online_multiplayer/sprites.android.atlas",
              "gui_assets/960x640/online_multiplayer/sprites_0.rgb.pvr.z"):
        files[k] = ours[k]
    files["gui_assets/960x640/foo/sprites.android.atlas"] = AND4
    files["gui_assets/960x640/foo/sprites_0.ptc.pvr.z"] = b"foo sheet"
    return files


def main():
    T.MUSIC = {p: md5(b) for p, b in FAKE_MUSIC.items()}

    # rule 3
    assert T.ios_atlas(AND4) == rr3_ios_packs.to_ios_atlas(AND4) != AND4
    rgb = b'<atlas_images texture_formats=".rgb.pvr">'
    assert T.ios_atlas(rgb) == rgb
    try:
        T.ios_atlas(b'<atlas_images texture_formats=".etc.dds">')
        raise SystemExit("an unknown atlas format was accepted")
    except T.SetError:
        pass

    # ours
    ours = T.build_ours()
    assert {k: md5(v) for k, v in ours.items()} == {k: m for k, (m, _s) in T.OURS.items()}, \
        "built files differ from OURS (another cairosvg? see docs/prr-tile.md)"
    omp = "gui_assets/960x640/online_multiplayer/"
    assert b'texture_formats=".rgb.pvr"' in ours[omp + "sprites.android.atlas"]

    with tempfile.TemporaryDirectory() as t:
        A, OUT, O2, OD = (os.path.join(t, x) for x in ("android", "ios", "ios2", "ours"))
        android = android_set(ours)
        write(A, android)
        rc, text = run("build", A, OUT, "--manifest", os.path.join(t, "manifest.txt"))
        assert rc == 0, text
        got = T.read_tree(OUT)
        want = {k: v for k, v in android.items() if not k.endswith((".etc.dds.z", ".atc.dds.z", ".dxt.dds.z"))}
        want.update(ours)
        want[omp + "sprites.ios.atlas"] = ours[omp + "sprites.android.atlas"]
        want["gui_assets/960x640/foo/sprites.ios.atlas"] = rr3_ios_packs.to_ios_atlas(AND4)
        assert got == want, sorted(set(got) ^ set(want))
        assert "vehicles/decals/flags/flag_chile.ptc.pvr.z" in got
        assert got["gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui"] == ours[
            "gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui"]
        assert "replaced (ours)" in text and "dropped (Android GPU variant)" in text
        manifest = open(os.path.join(t, "manifest.txt")).read()
        lm = manifest.strip().split("CC list ")[-1]
        assert len(lm) == 32 and lm in text

        # CC offers that list to an iPhone (and the normal one to Android)
        import rr3_cc_server as cc
        with contextlib.redirect_stdout(io.StringIO()):
            sets = cc.AssetSets(main_dir=A, ios_dir=OUT)
            r, info = sets.reply_10449(1000, iphone=True, build="PRR i15-beta")
            r2, info2 = sets.reply_10449(1000, iphone=False, build="PRR b62-stable")
        assert info == f"asset update ios {lm}", (info, lm)
        assert r is not None and info2.startswith("asset update ") and lm not in info2

        # check
        rc, text = run("check", OUT, "--android", A)
        assert rc == 0 and text.rstrip().endswith("ok"), text
        rc, text = run("check", OUT)
        assert rc == 0, text

        def broken(change):
            shutil.rmtree(O2, ignore_errors=True)
            shutil.copytree(OUT, O2)
            change(O2)
            return run("check", O2, "--android", A)

        rc, text = broken(lambda d: write(d, {"data/events.dat.nct": b"other"}))
        assert rc == 1 and "differs from the Android set" in text, text
        rc, text = broken(lambda d: write(d, {"vehicles/decals/flags/flag_chile.etc.dds.z": b"x"}))
        assert rc == 1 and "Android GPU variant" in text, text
        rc, text = broken(lambda d: os.remove(os.path.join(d, *(omp + "sprites.ios.atlas").split("/"))))
        assert rc == 1 and "sprites.ios.atlas: missing" in text, text
        rc, text = broken(lambda d: write(d, {"gui/processed/DisplayMenu.gui": b"EA's"}))
        assert rc == 1 and "DisplayMenu.gui: md5" in text, text
        rc, text = broken(lambda d: write(d, {"gui_assets/960x640/foo/sprites.ios.atlas": AND4}))
        assert rc == 1 and "not the iOS index" in text, text

        # --ours DIR
        rc, text = run("ours", OD)
        assert rc == 0, text
        assert T.read_tree(OD) == ours
        shutil.rmtree(O2)
        rc, text = run("build", A, O2, "--ours", OD)
        assert rc == 0 and T.read_tree(O2) == got, text
        rc, text = run("check", OUT, "--android", A, "--ours", OD)
        assert rc == 0, text
        write(OD, {"gui/processed/DisplayMenu.gui": b"x"})
        shutil.rmtree(O2)
        rc, text = run("build", A, O2, "--ours", OD)
        assert rc == 2 and "not set v1's own files" in text and not os.path.exists(O2), text

        # refusals
        rc, text = run("build", A, OUT)
        assert rc == 2 and "not an empty folder" in text, text
        rc, text = run("build", A, O2, "--manifest", os.path.join(O2, "m.txt"))
        assert rc == 2 and "inside OUT" in text and not os.path.exists(O2), text
        song = "audio/music/2013/IntroCinematic.mp3"
        os.remove(os.path.join(A, *song.split("/")))
        rc, text = run("build", A, O2)
        assert rc == 2 and f"PROBLEM {song}: missing" in text and not os.path.exists(O2), text
        rc, text = run("plan", A)
        assert rc == 1 and "PROBLEM" in text and not os.path.exists(O2), text
        rc, text = run("build", A, O2, "--allow-missing")
        assert rc == 0 and "--allow-missing" in text and song not in T.read_tree(O2), text
        shutil.rmtree(O2)
        write(A, {song: b"another song"})
        rc, text = run("build", A, O2)
        assert rc == 2 and f"PROBLEM {song}: md5" in text, text
        write(A, {song: FAKE_MUSIC[song], "gui_assets/960x640/bar/sprites.android.atlas":
                  b'<atlas_images texture_formats=".etc.dds">'})
        rc, text = run("build", A, O2, "--allow-missing")
        assert rc == 2 and "bar/sprites.android.atlas: unexpected texture_formats" in text, text

    print("rr3_ios_asset_set: all checks passed")


if __name__ == "__main__":
    main()
