#!/usr/bin/env python3
"""Checks tools/rr3_prr_tile_data.py (issue #1141):
- `build` writes the 4 files (v4: 6, with each size's sprites.ios.atlas);
  `check` passes on them and fails on a changed one;
- each sheet decodes back (4-byte size prefix, zlib, PVR v2 RGBA8888,
  bottom-up) to EA's size and header;
- for each version (v1 white, v2 the site logo's blue and orange, v3 = v2
  on pitch black, emblem higher, "PRR WEBSITE" bottom right, v4 = v3's
  sheets plus the iOS index):
- nfs_ad.png: the site background #2c2d2d in the corners, the emblem's
  colours (v1 #fbfbfb; v2 #0067fe and #ff6720) across its middle;
- nfs_ad_tag.png: every pixel transparent;
- every pixel outside those two rectangles (the maintenance art and the
  rest) is EA's, byte for byte;
- each .atlas is EA's, unchanged; v4's sprites.ios.atlas is EA's
  Android index byte for byte (texture_formats=".rgb.pvr"), v1-v3 write
  none; an Android-format index (".ptc.pvr .atc.dds .dxt.dds .etc.dds")
  would get iOS's ".ptc.pvr", as rr3_ios_packs.py converts;
- the output md5s are the ones in docs/prr-tile.md (rendering depends on
  cairosvg: a mismatch with all other checks passing means a new cairosvg,
  not a broken tool).

Usage: python3 tools/tests/rr3_prr_tile_data_test.py (needs cairosvg, svgpathtools, Pillow)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("gui/nfs-tile",
          "fonts/ConduitITCPro-Bold.otf")  # #1350: every game/ file it reads
import hashlib
import os
import subprocess
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_prr_tile_data as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_prr_tile_data.py")
DOC = os.path.join(HERE, "..", "..", "docs", "prr-tile.md")


def rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (1, 3, 5))


def main():
    a = b'<atlas_images texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds" linear_filter="True">'
    assert T.ios_atlas(a) == b'<atlas_images texture_formats=".ptc.pvr" linear_filter="True">'
    try:
        T.ios_atlas(b'<atlas_images texture_formats=".etc.dds">')
        raise SystemExit("an unknown atlas format was accepted")
    except AssertionError:
        pass
    md5s = {}
    for v in T.VERSIONS:
        md5s.update(one(v))
    doc = open(DOC).read()
    for key, m in md5s.items():
        if m not in doc:
            print(f"note: {key} sheet md5 {m} not in docs/prr-tile.md (another cairosvg?)")
            sys.exit(1)
    print("all checks passed")


def one(version):
    colours = [rgb(T.FG)] if version == 1 else [rgb(T.BLUE), rgb(T.ORANGE)]
    with tempfile.TemporaryDirectory() as t:
        ver = ["--version", str(version)]
        r = subprocess.run([sys.executable, TOOL, "build", t, *ver], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        assert subprocess.run([sys.executable, TOOL, "check", t, *ver], capture_output=True).returncode == 0
        other = [str(x) for x in T.VERSIONS if x != version]
        assert subprocess.run([sys.executable, TOOL, "check", t, "--version", other[0]],
                              capture_output=True).returncode == 1
        md5s = {}
        for size, c in T.SIZES.items():
            rel = T.ATLAS_DIR.format(size=size)
            folder = os.path.join(T.SRC, "gui_assets-" + size, "common", "maintainance")
            ea = open(os.path.join(folder, "sprites_0.rgb.pvr.z"), "rb").read()
            new = open(os.path.join(t, rel, "sprites_0.rgb.pvr.z"), "rb").read()
            md5s[f"v{version} {size}"] = hashlib.md5(new).hexdigest()
            eh, ergba, w, h = T.read_sheet(ea)
            nh, nrgba, nw, nhh = T.read_sheet(new)
            assert (nw, nhh) == (w, h) == c["wh"] and nh == eh
            old, im = Image.frombytes("RGBA", (w, h), ergba), Image.frombytes("RGBA", (w, h), nrgba)
            x, y, s, _ = c["nfs_ad"]
            bg = rgb(T.BLACK if version >= 3 else T.BG) + (255,)
            for px in ((x + 1, y + 1), (x + s - 2, y + 1), (x + 1, y + s - 2), (x + s - 2, y + s - 2)):
                assert im.getpixel(px) == bg, (size, px, im.getpixel(px))
            # across the middle: the frame/box and (v2) the P, in solid colours
            row = [im.getpixel((xx, y + s // 2)) for xx in range(x, x + s)]
            for col in colours:
                assert col + (255,) in row, (version, size, col)
            if version >= 3:   # "PRR " orange and "WEBSITE" white, just above the baseline
                ty_ = y + int(s * (T.TEXT_BASE - T.TEXT_SIZE * 0.3))
                row = [im.getpixel((xx, ty_)) for xx in range(x, x + s)]
                for col in (rgb(T.ORANGE), rgb(T.FG)):
                    assert col + (255,) in row, (version, size, "text", col)
                # nothing drawn right of the text's right edge but the background
                right = [im.getpixel((xx, ty_)) for xx in range(x + int(s * T.TEXT_RIGHT) + 2, x + s)]
                assert set(right) == {bg}, (version, size)
            tx, ty, tw, th = c["tag"]
            assert set(im.crop((tx, ty, tx + tw, ty + th)).tobytes()) == {0}, size
            # outside the two rectangles: EA's pixels
            mask = Image.new("1", (w, h), 1)
            mask.paste(0, (x, y, x + s, y + s))
            mask.paste(0, (tx, ty, tx + tw, ty + th))
            blank = Image.new("RGBA", (w, h))
            assert Image.composite(im, blank, mask).tobytes() == Image.composite(old, blank, mask).tobytes(), size
            ea_atlas = open(os.path.join(folder, "sprites.android.atlas"), "rb").read()
            assert open(os.path.join(t, rel, "sprites.android.atlas"), "rb").read() == ea_atlas
            ios = os.path.join(t, rel, "sprites.ios.atlas")
            if version >= 4:
                assert b'texture_formats=".rgb.pvr"' in ea_atlas
                assert open(ios, "rb").read() == ea_atlas, size
            else:
                assert not os.path.exists(ios), (version, size)
        if version >= 4:
            ios = os.path.join(t, T.ATLAS_DIR.format(size="2048x1536"), "sprites.ios.atlas")
            os.remove(ios)
            assert subprocess.run([sys.executable, TOOL, "check", t, *ver], capture_output=True).returncode == 1
            assert subprocess.run([sys.executable, TOOL, "check", t, "--version", "3"],
                                  capture_output=True).returncode == 0      # v3 = v4 minus the iOS index
        open(os.path.join(t, T.ATLAS_DIR.format(size="960x640"), "sprites.android.atlas"), "ab").write(b" ")
        assert subprocess.run([sys.executable, TOOL, "check", t, *ver], capture_output=True).returncode == 1
    return md5s


if __name__ == "__main__":
    main()
