#!/usr/bin/env python3
"""Build the game data for the Project Resurrection main-menu tile (issue
#1141): EA's NFS No Limits picture replaced by our P:R emblem. Guide:
docs/prr-tile.md. The lib side (the tap opens our site) is
tools/rr3_prr_tile.py.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The tile's layout (early_access_track/nfs_ad.gui) draws the sprite
nfs_ad.png of the atlas common/maintainance, with nfs_ad_tag.png (the
"EARN 50 [gold] IN RR3" ribbon) over its top 40 %. The atlas is one
uncompressed .rgb.pvr.z sheet per GUI size, the same file on every GPU.

Inputs (in the repo, game/gui/nfs-tile/, see its README):
  - EA's common/maintainance atlas, 960x640 (Tom's phone) and 2048x1536
    (devel's data zip com.ea.games.r3_row_mali-alternate-001.zip);
  - tools/prr-logo.svg; the emblem is its subpaths 32, 33, 20, 21, 0, 1
    (the P:R box; the "Project: Resurrection" text left out, Tom
    2026-11-26).

Output, in the folder layout of rr3_cc_server.py --asset-update DIR and
--asset-update-ios DIR (the game's paths under files/.depot/ on Android,
Library/Caches/ on iOS):
  gui_assets/960x640/common/maintainance/sprites_0.rgb.pvr.z
  gui_assets/960x640/common/maintainance/sprites.android.atlas
  gui_assets/960x640/common/maintainance/sprites.ios.atlas      (v4)
  gui_assets/2048x1536/common/maintainance/sprites_0.rgb.pvr.z
  gui_assets/2048x1536/common/maintainance/sprites.android.atlas
  gui_assets/2048x1536/common/maintainance/sprites.ios.atlas    (v4)
v4 (default; 2026-11-26, iOS port of #1141): v3's sheets, unchanged, plus
the iOS index sprites.ios.atlas beside each, so iPhones on the asset update
(a build with asset-path, ios/tools/rr3_ios_asset_path.py) show the
emblem too. iOS reads sprites.ios.atlas where Android reads
sprites.android.atlas; they differ only in texture_formats (Android
".ptc.pvr .atc.dds .dxt.dds .etc.dds" -> iOS ".ptc.pvr", as
ios/tools/rr3_ios_packs.py converts). EA's tile index says ".rgb.pvr"
(one uncompressed sheet for every device), so the iOS index is EA's
Android index byte for byte. The sheet (.rgb.pvr.z, PVR v2 RGBA8888) is a
format iOS lists carry too, at the two sizes iPhones keep (2048x1536, or
960x640 without ALLOW_RETINA). The same 6 files serve both sets.
Each sheet (v3, `--version 3`: the same sheets without the iOS index; Tom 2026-11-26): as v2, plus
  - the background pitch black #000000;
  - the emblem moved up (its centre 110/1024 of the tile above the middle);
  - "PRR WEBSITE" at the bottom right, "PRR " in the logo's orange #ff6720
    and "WEBSITE" in white #fbfbfb, in the game's tile font Conduit ITC Pro
    Bold (game/fonts/ConduitITCPro-Bold.otf, as "WEEKLY TIME TRIAL"),
    right edge at 89 % and baseline at 86 % of the tile, 12 % of the tile
    high.
v2 (`--version 2`, tested in game 2026-11-26; Tom: "the colors we have on our site"):
  - nfs_ad.png: the site's background #2c2d2d, the emblem 80 % of the
    tile's width, centred, coloured as the site's header logo
    (/assets/PRLogo.png): the box, frame and colon dots blue #0067fe, the
    "P" orange #ff6720 (subpath 20 with its counter 21), the "R" and the
    gaps showing the background;
  - nfs_ad_tag.png: fully transparent (the ribbon is gone even on a build
    without rr3_prr_tile.py);
  - under_maintainance_bg.png and every other pixel: EA's, unchanged.
v1 (`--version 1`, tested in game 2026-11-26 at both sizes): the same,
with the whole emblem white #fbfbfb (the site's text colour).
The .atlas index is EA's, copied unchanged, so each size's folder on the
phone is complete (the GUI loader takes the first folder whose atlas
loads, largest first: analysis/asset-zips.md).
480x320 is not built: no data we know has it, and the loader never
reaches it while a larger folder fits (analysis/nfs-promo-tile.md).

Needs cairosvg and svgpathtools (pip). Output bytes depend on cairosvg's
rendering: `check` compares with the md5s in docs/prr-tile.md.

Usage:
  rr3_prr_tile_data.py build OUT [--png] [--version 1|2|3|4]
  rr3_prr_tile_data.py check OUT [--version 1|2|3|4]
"""
import argparse
import hashlib
import io
import os
import struct
import sys
import zlib

VERSION = 4
VERSIONS = (1, 2, 3, 4)
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "game", "gui", "nfs-tile")
LOGO = os.path.join(HERE, "prr-logo.svg")
ATLAS_DIR = "gui_assets/{size}/common/maintainance"
ATLAS_ANDROID = b'texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds"'   # as ios/tools/rr3_ios_packs.py
ATLAS_IOS = b'texture_formats=".ptc.pvr"'

BG = "#2c2d2d"                        # site background (assets/main.css body)
FG = "#fbfbfb"                        # site text colour (v1 emblem)
BLUE = "#0067fe"                      # site header logo: box (v2)
ORANGE = "#ff6720"                    # site header logo: the "P" (v2)
P_SUBPATHS = (20, 21)                 # the "P" and its counter (evenodd)
BLACK = "#000000"                     # v3 background (Tom: pitch black)
FONT = os.path.join(HERE, "..", "game", "fonts", "ConduitITCPro-Bold.otf")
FONT_MD5 = "f8d98c996ceb0fcd9f874602ec595d6e"
TEXT = (("PRR ", ORANGE), ("WEBSITE", FG))
EMBLEM_UP = 110 / 1024                # v3: emblem centre above the middle, of the tile
TEXT_RIGHT, TEXT_BASE, TEXT_SIZE = 0.89, 0.86, 0.12   # v3, of the tile
EMBLEM_SUBPATHS = (32, 33, 20, 21, 0, 1)
EMBLEM_BOX = (4.0, 4.0, 288.4, 173.9)  # x0, y0, x1, y1 in the SVG's units
EMBLEM_WIDTH = 0.80                   # of the tile's width

# per GUI size: sheet md5 (EA's, as in the cache list), sheet w x h, and the
# rectangles (x, y, w, h) from sprites.android.atlas
SIZES = {
    "960x640": dict(md5="65063ad11fc02c1674e09ef674a10661", wh=(976, 512),
                    nfs_ad=(0, 0, 512, 512), tag=(512, 301, 208, 174),
                    bg=(512, 0, 464, 301)),
    "2048x1536": dict(md5="1ec59b52fcb4bcad76dfd259b43cf93c", wh=(1951, 1024),
                      nfs_ad=(0, 0, 1024, 1024), tag=(1024, 601, 416, 348),
                      bg=(1024, 0, 927, 601)),
}


def read_sheet(data):
    """(header, RGBA bytes top-down, w, h) of a .rgb.pvr.z sheet."""
    size = struct.unpack_from("<I", data)[0]
    p = zlib.decompress(data[4:])
    assert len(p) == size and p[44:48] == b"PVR!", "not a .rgb.pvr.z sheet"
    hlen, h, w, _, flags = struct.unpack_from("<5I", p)
    assert hlen == 52 and flags & 0xFF == 0x12, "not PVR v2 RGBA8888"
    rows = [p[52 + y * w * 4: 52 + (y + 1) * w * 4] for y in range(h)]
    return p[:52], b"".join(reversed(rows)), w, h       # stored bottom-up


def write_sheet(header, rgba, w, h):
    rows = [rgba[y * w * 4:(y + 1) * w * 4] for y in range(h)]
    p = header + b"".join(reversed(rows))
    return struct.pack("<I", len(p)) + zlib.compress(p, 9)


def emblem_svg(side, version=VERSION):
    """An SVG of side x side: background and the emblem, centred."""
    from svgpathtools import svg2paths2
    paths, attrs, _ = svg2paths2(LOGO)
    subs = paths[0].continuous_subpaths()
    d = " ".join(subs[i].d() for i in EMBLEM_SUBPATHS)
    fr = attrs[0].get("fill-rule", "nonzero")
    if version == 1:
        body = f'<path d="{d}" fill="{FG}" fill-rule="{fr}"/>'
    else:   # the "P" is a hole in the evenodd emblem: fill it orange on top
        p = " ".join(subs[i].d() for i in P_SUBPATHS)
        body = (f'<path d="{d}" fill="{BLUE}" fill-rule="{fr}"/>'
                f'<path d="{p}" fill="{ORANGE}" fill-rule="evenodd"/>')
    x0, y0, x1, y1 = EMBLEM_BOX
    s = side * EMBLEM_WIDTH / (x1 - x0)
    tx = (side - (x1 - x0) * s) / 2 - x0 * s
    ty = (side - (y1 - y0) * s) / 2 - y0 * s - (side * EMBLEM_UP if version >= 3 else 0)
    bg = BLACK if version >= 3 else BG
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{side}" height="{side}" '
            f'viewBox="0 0 {side} {side}"><rect width="{side}" height="{side}" fill="{bg}"/>'
            f'<g transform="translate({tx:.4f},{ty:.4f}) scale({s:.6f})">'
            f'{body}</g></svg>')


def tile_rgba(side, version=VERSION):
    import cairosvg
    from PIL import Image
    png = cairosvg.svg2png(bytestring=emblem_svg(side, version).encode(), output_width=side, output_height=side)
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    if version >= 3:
        draw_text(im, side)
    return im


def draw_text(im, side):
    """v3: "PRR WEBSITE" right-aligned on a baseline, in the game's tile font."""
    from PIL import ImageDraw, ImageFont
    font_data = open(FONT, "rb").read()
    assert hashlib.md5(font_data).hexdigest() == FONT_MD5, "not the game's ConduitITCPro-Bold.otf"
    font = ImageFont.truetype(io.BytesIO(font_data), round(side * TEXT_SIZE))
    d = ImageDraw.Draw(im)
    x = side * TEXT_RIGHT - sum(d.textlength(t, font=font) for t, _ in TEXT)
    for t, colour in TEXT:
        d.text((x, side * TEXT_BASE), t, font=font, fill=colour, anchor="ls")
        x += d.textlength(t, font=font)


def ios_atlas(android):
    """v4: the iOS index of an Android one (rr3_ios_packs.to_ios_atlas's rule). EA's tile index
    says texture_formats=".rgb.pvr", so it comes back unchanged."""
    assert b'texture_formats=".rgb.pvr"' in android or ATLAS_ANDROID in android, "unexpected atlas"
    return android.replace(ATLAS_ANDROID, ATLAS_IOS)


def build_size(size, version=VERSION):
    from PIL import Image
    c = SIZES[size]
    folder = os.path.join(SRC, "gui_assets-" + size, "common", "maintainance")
    sheet = open(os.path.join(folder, "sprites_0.rgb.pvr.z"), "rb").read()
    assert hashlib.md5(sheet).hexdigest() == c["md5"], f"{size}: not EA's sheet"
    header, rgba, w, h = read_sheet(sheet)
    assert (w, h) == c["wh"]
    im = Image.frombytes("RGBA", (w, h), rgba)
    x, y, tw, th = c["nfs_ad"]
    assert tw == th
    im.paste(tile_rgba(tw, version), (x, y))
    x, y, tw, th = c["tag"]
    im.paste(Image.new("RGBA", (tw, th), (0, 0, 0, 0)), (x, y))
    out = im.tobytes()
    # EA's maintenance art (and the rest outside our two rectangles) unchanged
    bx, by, bw, bh = c["bg"]
    old = Image.frombytes("RGBA", (w, h), rgba)
    assert im.crop((bx, by, bx + bw, by + bh)).tobytes() == old.crop((bx, by, bx + bw, by + bh)).tobytes()
    rel = ATLAS_DIR.format(size=size)
    atlas = open(os.path.join(folder, "sprites.android.atlas"), "rb").read()
    files = {rel + "/sprites_0.rgb.pvr.z": write_sheet(header, out, w, h),
             rel + "/sprites.android.atlas": atlas}
    if version >= 4:
        files[rel + "/sprites.ios.atlas"] = ios_atlas(atlas)
    return files, im


def outputs(version=VERSION):
    files, images = {}, {}
    for size in SIZES:
        f, im = build_size(size, version)
        files.update(f)
        images[size] = im
    return files, images


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out")
    b.add_argument("--png", action="store_true", help="also write each sheet as PNG (not for the game)")
    c = sub.add_parser("check")
    c.add_argument("out")
    for q in (b, c):
        q.add_argument("--version", type=int, choices=VERSIONS, default=VERSION,
                       help=f"output version (default {VERSION}; 3 = v4's sheets without the iOS index; "
                            "1 = the white emblem tested in game)")
    a = ap.parse_args()
    files, images = outputs(a.version)
    if a.cmd == "build":
        for rel, data in files.items():
            path = os.path.join(a.out, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").write(data)
            print(f"{rel}  {len(data)} bytes  md5 {hashlib.md5(data).hexdigest()}")
        if a.png:
            for size, im in images.items():
                path = os.path.join(a.out, f"prr-tile-{size}.png")
                im.save(path)
                print(f"{path} (preview, not for the game)")
        print(f"prr-tile data v{a.version}")
        return
    bad = 0
    for rel, data in files.items():
        path = os.path.join(a.out, rel)
        ok = os.path.exists(path) and open(path, "rb").read() == data
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {rel}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
