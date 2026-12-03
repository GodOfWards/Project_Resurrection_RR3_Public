#!/usr/bin/env python3
"""Checks tools/rr3_splash.py v3 on EA's real files in game/gui/ and
game/fonts/ (md5s in the tool):
- the Firemint layout is v3's md5 (d5898355..., notice "Project
  Resurrection ..."); with --notice-version 1 it is byte for byte the file
  tested in game (5d54b680..., "Project Real Resurrection ..."); the Init
  layout is v1's md5; all decrypt to XML that parses, with unique ids;
- Init: LOADING_FRAME holds the loading icon and one RealRacing3Logo label,
  no Firemonkeys or Slingshot label and no text label; everything else
  (background, DOWNLOADING_FRAME with its small logos) is EA's text;
- Firemint: LOADING_FRAME holds the icon (moved where screen 3 has it), one
  RealRacing3Logo label and the PRR_NOTICE label with the notice; there is
  no LOADING_TIP (the code would put the safety text in it);
- the logo and notice labels are screen 3's (EA's LoadingScreen_R3) labels:
  same element, same attributes and transform, except id, id_string, text;
- fonts (needs fontTools; skipped without it), for glyph v2 (default) and
  v1 (--glyph-version 1): only U+0032 (symbols) and U+00FC (decals)
  change, every other glyph's bytes and advance are EA's, the new glyph is
  that version's JSON, head's box covers it, maxp's point and contour
  limits are EA's or the logo's, whichever is larger (v2 symbols: raised
  to 3,835), and two builds give the same bytes; with fontTools 4.68.0,
  v1's fonts are v1's md5s (62a6439e..., 81b54eea...);
- the v2 glyph: 34 contours, 3,835 points, box from (0, 0), lsb 0;
- refused: an input that is not EA's file, an unknown part;
- check names EA's files, ours (layouts v1 or v3, font glyph v1 or v2) and the
  earlier test files.
It does not show what the game draws; only a test in game does.

Usage: python3 tools/tests/rr3_splash_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "gui",
          "gui/nfs-tile",
          "gui/omp-2018")  # #1350: every game/ file it reads
import contextlib
import hashlib
import io
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_nct  # noqa: E402
import rr3_splash as sp  # noqa: E402

GUI = os.path.join(HERE, "..", "..", "game", "gui")
FONTS = os.path.join(HERE, "..", "..", "game", "fonts")
LIB = rr3_nct.read_lib(sp.LIB)


def run(*args):
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(err):
        rc = sp.main(list(args))
    return rc, out.getvalue(), err.getvalue()


def xml_of(path):
    return rr3_nct.crypt(open(path, "rb").read(), LIB).decode("ascii")


def frame(root, id_string):
    return next(e for e in root.iter() if e.get("id_string") == id_string)


def children(frame_el):
    """The elements inside LOADING_FRAME's GuiComponent (not transforms)."""
    comp = frame_el.find("GuiComponent")
    return [e for e in comp if e.tag != "GuiTransform"]


def same_label(ours, ea, ignore=("id", "id_string", "text")):
    a = {k: v for k, v in ours.attrib.items() if k not in ignore}
    b = {k: v for k, v in ea.attrib.items() if k not in ignore}
    assert ours.tag == ea.tag and a == b, (ours.tag, a, b)
    assert ours.find("GuiTransform").attrib == ea.find("GuiTransform").attrib


def check_layouts(out, notice_version=sp.NOTICE_VERSION):
    lv = "v1" if notice_version == "1" else "v3"
    r3 = ET.fromstring(xml_of(os.path.join(GUI, "LoadingScreen_R3.gui")))
    r3_frame = frame(r3, "LOADING_FRAME")
    r3_logo = next(e for e in r3_frame.iter("GuiSymbolLabel") if e.get("symbol") == "RealRacing3Logo")
    r3_tip = frame(r3, "LOADING_TIP")
    r3_icon = frame(r3, "LOADING_ICON")

    for name, want in (("LoadingScreen_Init.gui", sp.OURS_MD5["LoadingScreen_Init.gui"]["v1"]),
                       ("LoadingScreen_Firemint.gui", sp.OURS_MD5["LoadingScreen_Firemint.gui"][lv])):
        p = os.path.join(out, "gui", "processed", name)
        assert hashlib.md5(open(p, "rb").read()).hexdigest() == want, name
        text = xml_of(p)
        root = ET.fromstring(text)
        ids = [e.get("id") for e in root.iter() if e.get("id")]
        assert len(ids) == len(set(ids)), (name, "duplicate ids")
        inside = children(frame(root, "LOADING_FRAME"))
        assert "FiremonkeyLogo" not in ET.tostring(frame(root, "LOADING_FRAME")).decode()
        assert "Slingshot" not in ET.tostring(frame(root, "LOADING_FRAME")).decode()
        assert not any(e.get("id_string") == "LOADING_TIP" for e in root.iter()), name
        icon = [e for e in inside if e.tag == "GuiLoadingIcon"]
        logos = [e for e in inside if e.tag == "GuiSymbolLabel"]
        labels = [e for e in inside if e.tag == "GuiLabel"]
        assert len(icon) == 1 and len(logos) == 1 and logos[0].get("symbol") == "RealRacing3Logo", name
        same_label(logos[0], r3_logo)
        assert icon[0].find("GuiTransform").attrib == r3_icon.find("GuiTransform").attrib, name
        ea = xml_of(os.path.join(GUI, name))
        tail = ea.index("</GuiFadeFrame>")
        assert text[text.index("</GuiFadeFrame>"):] == ea[tail:], (name, "after LOADING_FRAME changed")
        assert text[:text.index('<GuiFadeFrame')] == ea[:ea.index('<GuiFadeFrame')], (name, "background changed")
        if name == "LoadingScreen_Init.gui":
            assert labels == [], "Init should be logo only"
        else:
            assert len(labels) == 1 and labels[0].get("id_string") == "PRR_NOTICE"
            assert labels[0].get("text") == sp.NOTICES[notice_version]
            same_label(labels[0], r3_tip)


V1_FONT_MD5 = {"r3_symbols.ttf": "62a6439e5194ddeb37a9d7581c21ad0e", "r3_decals.ttf": "81b54eea3f6fd4b191df19a6fe0a860b"}


def check_glyph_v2():
    contours, adv, lsb = sp.load_glyph(sp.GLYPH_FILES["2"])
    pts = [p for ct in contours for p in ct]
    assert len(contours) == 34 and len(pts) == 3835, (len(contours), len(pts))
    assert min(p[0] for p in pts) == 0 == lsb and min(p[1] for p in pts) == 0
    assert adv == max(p[0] for p in pts) + 100 == 10901, adv
    assert all(len(ct) >= 3 and all(on in (0, 1) for _, _, on in ct) for ct in contours)


def check_fonts(out, version):
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        print("fontTools not installed: font checks skipped")
        return False
    import fontTools
    contours, adv, lsb = sp.load_glyph(sp.GLYPH_FILES[version])
    npts = sum(len(ct) for ct in contours)
    for name, cp in sp.FONT_GLYPH.items():
        ea = TTFont(os.path.join(FONTS, name), recalcBBoxes=False)
        new = TTFont(os.path.join(out, name), recalcBBoxes=False)
        assert ea.getGlyphOrder() == new.getGlyphOrder() and sorted(ea.keys()) == sorted(new.keys()), name
        target = ea.getBestCmap()[cp]
        for t in ea["cmap"].tables:
            assert t.cmap == new["cmap"].getcmap(t.platformID, t.platEncID).cmap, (name, "cmap changed")
        for g in ea.getGlyphOrder():
            if g == target:
                continue
            assert ea["glyf"][g].compile(ea["glyf"]) == new["glyf"][g].compile(new["glyf"]), (name, g)
            assert ea["hmtx"][g] == new["hmtx"][g], (name, g)
        data = open(os.path.join(out, name), "rb").read()
        assert sp.font_glyph_version(data, name) == version, name
        assert sp.font_glyph_version(open(os.path.join(FONTS, name), "rb").read(), name) is None, name
        for k in ("maxPoints", "maxContours"):
            want = max(getattr(ea["maxp"], k), npts if k == "maxPoints" else len(contours))
            assert getattr(new["maxp"], k) == want, (name, k)
        for k in ("maxCompositePoints", "maxCompositeContours", "maxComponentElements", "numGlyphs"):
            assert getattr(new["maxp"], k) == getattr(ea["maxp"], k), (name, k)
        for t in ("OS/2", "hhea", "name", "post", "cmap", "gasp"):
            if t in ea:
                assert ea[t].compile(ea) == new[t].compile(new), (name, t)
        if version == "1" and fontTools.version == "4.68.0":
            assert hashlib.md5(data).hexdigest() == V1_FONT_MD5[name], (name, "not v1's bytes")
        g = new["glyf"][target]
        g.recalcBounds(new["glyf"])
        h = new["head"]
        assert (h.xMin <= g.xMin and h.yMin <= g.yMin and h.xMax >= g.xMax and h.yMax >= g.yMax), name
        assert new["hmtx"][target] == (adv, lsb) and h.modified == ea["head"].modified, name
    return True


def main():
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, "a"), os.path.join(t, "b")
        have_fonts = True
        try:
            import fontTools  # noqa: F401
        except ImportError:
            have_fonts = False
        parts = "init,firemint,symbols,decal" if have_fonts else "init,firemint"
        check_glyph_v2()
        rc, msg, err = run("build", a, "--parts", parts)
        assert rc == 0, err
        assert run("build", b, "--parts", parts)[0] == 0
        for root, _, files in os.walk(a):
            for f in files:
                p = os.path.join(root, f)
                q = os.path.join(b, os.path.relpath(p, a))
                assert open(p, "rb").read() == open(q, "rb").read(), ("not the same twice", f)
        check_layouts(a)
        assert "Project Resurrection is" in sp.NOTICE and "Real" not in sp.NOTICE.split(".")[0]
        old = os.path.join(t, "old")
        assert run("build", old, "--parts", "init,firemint", "--notice-version", "1")[0] == 0
        check_layouts(old, "1")
        fonts_checked = check_fonts(a, "2") if have_fonts else False
        if have_fonts:
            v1 = os.path.join(t, "v1")
            assert run("build", v1, "--parts", "symbols,decal", "--glyph-version", "1")[0] == 0
            check_fonts(v1, "1")
            rc, msg, _ = run("check", os.path.join(a, "r3_symbols.ttf"), os.path.join(v1, "r3_decals.ttf"))
            assert "r3_symbols.ttf with our logo glyph v2" in msg and "r3_decals.ttf with our logo glyph v1" in msg, msg

        # check
        rc, msg, _ = run("check", os.path.join(GUI, "LoadingScreen_Init.gui"),
                         os.path.join(a, "gui", "processed", "LoadingScreen_Firemint.gui"))
        assert "EA's LoadingScreen_Init.gui" in msg and "ours: LoadingScreen_Firemint.gui v3" in msg, msg
        rc, msg, _ = run("check", os.path.join(old, "gui", "processed", "LoadingScreen_Firemint.gui"))
        assert "ours: LoadingScreen_Firemint.gui v1" in msg, msg

        # refused: an input that isn't EA's file, an unknown part
        bad = os.path.join(t, "bad")
        shutil.copytree(GUI, bad)
        with open(os.path.join(bad, "LoadingScreen_Init.gui"), "r+b") as f:
            f.seek(100)
            f.write(b"\0")
        rc, _, err = run("build", os.path.join(t, "c"), "--parts", "init", "--gui-dir", bad)
        assert rc == 1 and "is not EA's" in err, err
        rc, _, err = run("build", os.path.join(t, "c"), "--parts", "init,logo")
        assert rc == 1 and "unknown" in err, err
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                sp.main(["build", os.path.join(t, "c"), "--glyph-version", "3"])
            raise AssertionError("--glyph-version 3 accepted")
        except SystemExit as e:
            assert e.code == 2

    print("rr3_splash v3: layouts OK (v3, v1 notice)" + (", fonts OK" if fonts_checked else " (fonts skipped)") + ", glyph v2 OK")


if __name__ == "__main__":
    main()
