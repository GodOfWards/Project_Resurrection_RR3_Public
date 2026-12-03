#!/usr/bin/env python3
"""More flag vinyls in the livery editor (game data only, no lib change).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

The editor's vinyls come from vehicles/data/custom.decals.nct (RC4, see
rr3_nct.py; format in analysis/flag-vinyls.md). Its Flags pack (pack 13)
has 27 records; EA hides Russia (field i3 = 1) and left Colombia's images
in the data without a record. This tool writes, from EA's catalogue in
game/vehicles/data/ and the PNGs in tools/flags/:

  vehicles/data/custom.decals.nct
      EA's 229 records, Russia shown (i3 = 0), Colombia back at id 176
      (EA's images), and one record per new flag (ids from 1000, Flags
      pack, any car, always available), in that order after Romania
  vehicles/decals/flags/flag_<key>.etc.dds.z, .atc.dds.z, .dxt.dds.z
      the new flag as EA stores flags: 512x512 RGBA4444 DDS, 10 mips,
      rows bottom-up, flag full width and centred, transparent above and
      below (edge colour repeated); 4-byte size + zlib
  vehicles/decals/flags/flag_<key>.ptc.pvr.z
      the same pixels in a PVR v2 container (OGL_RGBA_4444, mips), for
      PowerVR phones

It does NOT write asset_list_vehicle_decals.txt: that list is required at
start (analysis/asset-download.md section 14), and a changed md5 would make
the game ask the CDN for a pack that doesn't exist. The new files reach
phones through CC's update list, which names every file it serves.

  build OUT [--only KEYS]   OUT holds the game paths, for the server's asset
                            update folder (rr3_cc_server.py --asset-update)
                            or a phone's files/.depot/; --only argentina,...
                            limits the new flags (Colombia and Russia always)
  check FILE...             custom.decals.nct: EA's, ours (v1) or other;
                            a flag image: size and format
  show FILE                 lists a custom.decals.nct (encrypted or plain)
  image IN.png OUT.dds.z    one PNG to a flag file (.dds.z or .pvr.z)
  extract IN.z OUT.png      a flag file (ours or EA's) to PNG, top-down

Needs numpy and Pillow (pip install numpy pillow).

v1 (2026-11-23, issue #958, docs/flag-vinyls.md): Russia shown, Colombia
back, 53 new flags (47 countries from Wikimedia Commons, sources in
tools/flags/SOURCES.csv; 6 racing flags drawn here). Untested in game.
"""
import argparse
import csv
import hashlib
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = "1"
LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
EA_DECALS = os.path.join(HERE, "..", "game", "vehicles", "data", "custom.decals.nct")
FLAG_DIR = os.path.join(HERE, "flags")
SOURCES = os.path.join(FLAG_DIR, "SOURCES.csv")

DECALS_PATH = "vehicles/data/custom.decals.nct"
FLAG_PATH = "vehicles/decals/flags/"
# EA's custom.decals.nct (Tom's phone, 2026-11-22, develified Mali data).
EA_MD5 = "c4082864abd636b9dd76e00f512c9f3a"

FLAGS_PACK_KEY = "GAMETEXT_CUSTOMISATION_DECALS_FLAGS_NAME"
FLAGS_PACK_ID = 13
RUSSIA_ID = 170
ROMANIA_ID = 181           # last flag record; new ones follow it
COLOMBIA_ID = 176          # free id between Switzerland (175) and Turkey (177)
TEMPLATE_ID = 155          # Austria: a plain visible flag record
FIRST_NEW_ID = 1000

SIZE = 512
MIPS = 10

# New flags: key (file name and text key), shown name. Order = ids from 1000.
# The racing flags are drawn by draw_racing(); the rest are PNGs in tools/flags/.
NEW_FLAGS = [
    ("argentina", "Argentina"), ("chile", "Chile"), ("peru", "Peru"), ("uruguay", "Uruguay"),
    ("venezuela", "Venezuela"), ("ecuador", "Ecuador"), ("puerto_rico", "Puerto Rico"),
    ("portugal", "Portugal"), ("poland", "Poland"), ("czechia", "Czechia"), ("hungary", "Hungary"),
    ("finland", "Finland"), ("norway", "Norway"), ("ireland", "Ireland"), ("greece", "Greece"),
    ("croatia", "Croatia"), ("serbia", "Serbia"), ("slovakia", "Slovakia"), ("slovenia", "Slovenia"),
    ("bulgaria", "Bulgaria"), ("estonia", "Estonia"), ("latvia", "Latvia"), ("lithuania", "Lithuania"),
    ("luxembourg", "Luxembourg"), ("monaco", "Monaco"), ("iceland", "Iceland"), ("england", "England"),
    ("scotland", "Scotland"), ("wales", "Wales"), ("new_zealand", "New Zealand"),
    ("philippines", "Philippines"), ("thailand", "Thailand"), ("malaysia", "Malaysia"),
    ("singapore", "Singapore"), ("vietnam", "Vietnam"), ("pakistan", "Pakistan"),
    ("bangladesh", "Bangladesh"), ("kazakhstan", "Kazakhstan"), ("saudi_arabia", "Saudi Arabia"),
    ("uae", "United Arab Emirates"), ("qatar", "Qatar"), ("bahrain", "Bahrain"),
    ("azerbaijan", "Azerbaijan"), ("egypt", "Egypt"), ("morocco", "Morocco"), ("nigeria", "Nigeria"),
    ("kenya", "Kenya"),
    ("racing_chequered", "Chequered flag"), ("racing_green", "Green flag"),
    ("racing_yellow", "Yellow flag"), ("racing_blue", "Blue flag"), ("racing_red", "Red flag"),
    ("racing_white", "White flag"),
]
RACING = {"racing_chequered": None, "racing_green": (0, 154, 68), "racing_yellow": (255, 210, 0),
          "racing_blue": (0, 114, 206), "racing_red": (218, 37, 29), "racing_white": (255, 255, 255)}
RACING_RATIO = 1.5


def need_imaging():
    try:
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError:
        sys.exit("needs numpy and Pillow: pip install numpy pillow")


# ---------------------------------------------------------------- catalogue

class Reader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def str(self):
        n = self.u32()
        v = self.d[self.p:self.p + n].decode("latin-1")
        self.p += n
        return v

    def raw(self, n):
        v = self.d[self.p:self.p + n]
        self.p += n
        return v


FIELDS = ("id", "pack", "name", "glyph", "image", "packId", "i2", "i3", "cars", "i4", "i5", "dates")


def parse(plain):
    r = Reader(plain)
    version, count = r.u32(), r.u32()
    recs = []
    for _ in range(count):
        recs.append(dict(id=r.u32(), pack=r.str(), name=r.str(), glyph=r.str(), image=r.str(),
                         packId=r.u32(), i2=r.u32(), i3=r.u32(), cars=r.str(), i4=r.u32(), i5=r.u32(),
                         dates=tuple(r.raw(4))))
    if r.p != len(plain):
        raise ValueError("%d bytes left after %d records" % (len(plain) - r.p, count))
    return version, recs


def serialise(version, recs):
    def s(v):
        b = v.encode("latin-1")
        return struct.pack("<I", len(b)) + b
    out = [struct.pack("<II", version, len(recs))]
    for x in recs:
        out.append(struct.pack("<I", x["id"]) + s(x["pack"]) + s(x["name"]) + s(x["glyph"]) + s(x["image"])
                   + struct.pack("<III", x["packId"], x["i2"], x["i3"]) + s(x["cars"])
                   + struct.pack("<II", x["i4"], x["i5"]) + bytes(x["dates"]))
    return b"".join(out)


def decrypt_any(data, lib):
    """custom.decals.nct encrypted or already plain -> plain bytes."""
    if len(data) >= 8 and struct.unpack_from("<I", data)[0] < 1000:
        try:
            parse(data)
            return data
        except Exception:
            pass
    return rr3_nct.crypt(data, lib)


def flag_record(template, rid, key):
    rec = dict(template)
    rec.update(id=rid, name="GAMETEXT_CUSTOMISATION_VINYL_NAME_FLAG_" + key.upper(),
               image=FLAG_PATH + "flag_%s.pvr" % key, i2=0, i3=0)
    return rec


def our_catalogue(ea_plain, keys):
    version, recs = parse(ea_plain)
    by_id = {x["id"]: x for x in recs}
    for need in (RUSSIA_ID, ROMANIA_ID, TEMPLATE_ID):
        if need not in by_id:
            raise ValueError("EA's record %d is missing" % need)
    if COLOMBIA_ID in by_id:
        raise ValueError("id %d is already used" % COLOMBIA_ID)
    template = by_id[TEMPLATE_ID]
    if template["packId"] != FLAGS_PACK_ID or template["pack"] != FLAGS_PACK_KEY:
        raise ValueError("record %d is not a Flags pack record" % TEMPLATE_ID)
    out = []
    for x in recs:
        x = dict(x)
        if x["id"] == RUSSIA_ID:
            x["i3"] = 0
        if x["id"] == 177:          # Turkey: Colombia goes before it (ids in order)
            out.append(flag_record(template, COLOMBIA_ID, "colombia"))
        out.append(x)
        if x["id"] == ROMANIA_ID:
            for n, key in enumerate(keys):
                out.append(flag_record(template, FIRST_NEW_ID + n, key))
    return serialise(version, out)


# ---------------------------------------------------------------- images

def fit(rgba_top_down):
    """Any RGBA image -> 512x512 RGBA float array, top-down, as EA lays out a flag."""
    import numpy as np
    from PIL import Image
    im = rgba_top_down.convert("RGBA")
    w, h = im.size
    fh = max(2, min(SIZE, round(SIZE * h / w)))
    im = im.resize((SIZE, fh), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float32)
    out = np.zeros((SIZE, SIZE, 4), np.float32)
    top = (SIZE - fh) // 2
    out[top:top + fh] = a
    out[:top, :, :3] = a[0, :, :3]              # edge colour repeated, alpha 0
    out[top + fh:, :, :3] = a[-1, :, :3]
    out[:top, :, 3] = 0
    out[top + fh:, :, 3] = 0
    return out


def mip_chain(img):
    import numpy as np
    levels = [img]
    for _ in range(MIPS - 1):
        a = levels[-1]
        levels.append((a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4)
    return levels


def to4444(level_top_down):
    import numpy as np
    a = np.clip(np.rint(level_top_down[::-1] / 17.0), 0, 15).astype(np.uint16)   # rows bottom-up
    v = (a[..., 0] << 12) | (a[..., 1] << 8) | (a[..., 2] << 4) | a[..., 3]
    return v.astype("<u2").tobytes()


def dds_header():
    # As EA's flag files: caps+height+width+pixelformat+mipcount (0x21007),
    # RGB + alpha pixels, 16 bits, masks f000/0f00/00f0/000f, caps texture+mipmap+complex.
    h = struct.pack("<7I", 124, 0x21007, SIZE, SIZE, 0, 0, MIPS) + bytes(44)
    h += struct.pack("<2I4s5I", 32, 0x41, b"\0\0\0\0", 16, 0xF000, 0x0F00, 0x00F0, 0x000F)
    h += struct.pack("<4I", 0x401008, 0, 0, 0) + bytes(4)
    return b"DDS " + h


def pvr_header(datasize):
    # PVR v2 (legacy, as EA's decal_gradient_01.rgb.pvr): OGL_RGBA_4444 (0x10),
    # mipmaps (0x100) and the vertical-flip flag (0x10000) like the gradient.
    return struct.pack("<13I", 52, SIZE, SIZE, MIPS - 1, 0x10110, datasize, 16,
                       0xF000, 0x0F00, 0x00F0, 0x000F, 0x21525650, 1)


def pixels(img):
    return b"".join(to4444(l) for l in mip_chain(img))


def zwrap(data):
    return struct.pack("<I", len(data)) + zlib.compress(data, 9)


def unz(data):
    n = struct.unpack_from("<I", data)[0]
    out = zlib.decompress(data[4:])
    if len(out) != n:
        raise ValueError("size header %d, data %d" % (n, len(out)))
    return out


def flag_files(img):
    px = pixels(img)
    dds = zwrap(dds_header() + px)
    pvr = zwrap(pvr_header(len(px)) + px)
    return {".etc.dds.z": dds, ".atc.dds.z": dds, ".dxt.dds.z": dds, ".ptc.pvr.z": pvr}


def draw_racing(key):
    import numpy as np
    from PIL import Image
    h = round(SIZE / RACING_RATIO)
    if RACING[key] is None:                      # chequered: 12 x 8 squares
        sq = SIZE // 12
        yy, xx = np.mgrid[0:h, 0:SIZE]
        black = ((xx // sq) + (yy * 12 // h)) % 2 == 0
        a = np.where(black[..., None], [0, 0, 0, 255], [255, 255, 255, 255]).astype(np.uint8)
    else:
        a = np.zeros((h, SIZE, 4), np.uint8)
        a[...] = list(RACING[key]) + [255]
    return Image.fromarray(a, "RGBA")


def source_image(key):
    from PIL import Image
    if key in RACING:
        return draw_racing(key)
    path = os.path.join(FLAG_DIR, key + ".png")
    if not os.path.exists(path):
        sys.exit("missing %s (see tools/flags/SOURCES.csv)" % path)
    return Image.open(path)


def decode_flag(data):
    """A flag file (.dds.z or .pvr.z, RGBA4444) -> top-down RGBA uint8 array of the top level."""
    import numpy as np
    raw = unz(data)
    if raw[:4] == b"DDS ":
        hdr, fmt = 128, struct.unpack_from("<2I4s5I", raw, 76)
        if fmt[3] != 16 or fmt[4:8] != (0xF000, 0x0F00, 0x00F0, 0x000F):
            raise ValueError("not an RGBA4444 DDS")
    elif raw[44:48] == b"PVR!":
        hdr = 52
        if struct.unpack_from("<I", raw, 16)[0] & 0xFF != 0x10:
            raise ValueError("not an RGBA4444 PVR")
    else:
        raise ValueError("neither DDS nor PVR")
    v = np.frombuffer(raw, "<u2", SIZE * SIZE, hdr).reshape(SIZE, SIZE)[::-1]
    return (np.stack([(v >> 12) & 15, (v >> 8) & 15, (v >> 4) & 15, v & 15], -1) * 17).astype(np.uint8)


# ---------------------------------------------------------------- commands

def load_lib():
    return rr3_nct.read_lib(LIB)


def load_ea(lib):
    data = open(EA_DECALS, "rb").read()
    if hashlib.md5(data).hexdigest() != EA_MD5:
        sys.exit("%s is not EA's file (md5 %s)" % (EA_DECALS, EA_MD5))
    return rr3_nct.crypt(data, lib)


def keys_for(only):
    keys = [k for k, _ in NEW_FLAGS]
    if only:
        want = [k.strip() for k in only.split(",") if k.strip()]
        bad = [k for k in want if k not in keys]
        if bad:
            sys.exit("unknown flag(s): %s" % ", ".join(bad))
        keys = [k for k in keys if k in want]
    return keys


def cmd_build(a):
    need_imaging()
    lib = load_lib()
    keys = keys_for(a.only)
    plain = our_catalogue(load_ea(lib), keys)
    dst = os.path.join(a.out, DECALS_PATH)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(rr3_nct.crypt(plain, lib))
    print("wrote %s (%d records)" % (dst, len(parse(plain)[1])))
    fdir = os.path.join(a.out, FLAG_PATH)
    os.makedirs(fdir, exist_ok=True)
    for key in keys:
        for ext, data in flag_files(fit(source_image(key))).items():
            open(os.path.join(fdir, "flag_%s%s" % (key, ext)), "wb").write(data)
    print("wrote %d flags x 4 files in %s" % (len(keys), fdir))
    return 0


def describe_catalogue(plain, lib):
    ea = load_ea(lib)
    if plain == ea:
        return "EA's custom.decals.nct"
    if plain == our_catalogue(ea, keys_for(None)):
        return "ours, v%s (Russia shown, Colombia, %d new flags)" % (VERSION, len(NEW_FLAGS))
    _, recs = parse(plain)
    return "a custom.decals.nct, not EA's or ours (%d records)" % len(recs)


def cmd_check(a):
    lib = None
    for f in a.files:
        data = open(f, "rb").read()
        name = os.path.basename(f)
        try:
            if name.startswith("custom.decals"):
                lib = lib or load_lib()
                print("%s: %s" % (f, describe_catalogue(decrypt_any(data, lib), lib)))
            else:
                need_imaging()
                decode_flag(data)
                print("%s: flag image, 512x512 RGBA4444, %d bytes" % (f, len(data)))
        except Exception as e:  # noqa: BLE001
            print("%s: not recognised (%s)" % (f, e))
    return 0


def cmd_show(a):
    lib = load_lib()
    version, recs = parse(decrypt_any(open(a.file, "rb").read(), lib))
    print("version %d, %d records" % (version, len(recs)))
    for x in recs:
        print("%5d  pack %-2d  %-40s %-8s %-45s i2=%d i3=%d cars=%s dates=%s" % (
            x["id"], x["packId"], x["name"].replace("GAMETEXT_CUSTOMISATION_VINYL_NAME_", ""),
            x["glyph"], x["image"], x["i2"], x["i3"], x["cars"], ",".join(map(str, x["dates"]))))
    return 0


def cmd_image(a):
    need_imaging()
    from PIL import Image
    files = flag_files(fit(Image.open(a.png)))
    ext = ".ptc.pvr.z" if a.out.endswith(".pvr.z") else ".etc.dds.z"
    open(a.out, "wb").write(files[ext])
    print("wrote", a.out)
    return 0


def cmd_extract(a):
    need_imaging()
    from PIL import Image
    Image.fromarray(decode_flag(open(a.file, "rb").read()), "RGBA").save(a.png)
    print("wrote", a.png)
    return 0


def sources():
    with open(SOURCES, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("out")
    b.add_argument("--only")
    c = sub.add_parser("check")
    c.add_argument("files", nargs="+")
    s = sub.add_parser("show")
    s.add_argument("file")
    i = sub.add_parser("image")
    i.add_argument("png")
    i.add_argument("out")
    e = sub.add_parser("extract")
    e.add_argument("file")
    e.add_argument("png")
    a = ap.parse_args(argv)
    return {"build": cmd_build, "check": cmd_check, "show": cmd_show,
            "image": cmd_image, "extract": cmd_extract}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
