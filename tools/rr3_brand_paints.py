#!/usr/bin/env python3
"""Paint the factory colours of any brand on any car: one paint tab per brand
in Customise > Paint, with every colour of that brand's factory liveries as a
gloss paint (game data only, no lib change). v1. Guide:
docs/customisation-unlock.md.

The colours come from the livery lists `vehicles/data/liveries/<group>.liveries.bin.nct`:
every livery record has a swatch colour (u32, bytes 1..3 = R, G, B;
analysis/livery-sharing.md 5.1). Per brand (from the group name, F1 and
Formula E as their own tabs) the colours are de-duplicated (RGB distance 18)
and sorted by hue. Each becomes a `car_paint_gloss` record (one material for
every colour, so the RGB is what the car shows). A dark green also kept its
colour as matte and as metallic with car_paint_metallic_white (candy was only
tried with the green car_paint_candy_emerald), but four finishes per colour
made the tabs too long, so v1 is gloss only; EA's car_paint_metallic_green
ignores the RGB.

Written into EA's files:
  custom.paintpacks.nct (version 4): one pack per brand, ids 100.., name
      = brand + NUL. The tab shows gametext(name + "_NAME"); an unknown key is
      printed as it is, and the NUL ends it before "_NAME". New gametext keys
      can't be added: the game rejects keys it doesn't know ("Invalid game
      text id found").
  custom.paints.nct (version 10): one paint per colour, ids -1000 down (in
      livery order, so a sort or a new brand doesn't renumber a paint), colour
      name = "<MODEL> <HUE WORD>" padded to 31 characters: the buy code takes
      substr(name, 30) (0xd8e5a4, the length of "GAMETEXT_CUSTOMISATION_COLOUR_")
      and a shorter name throws std::out_of_range, which ends the game.

Cars whose car file hides paints (CarDesc+0x328 = 0) need
rr3_customisation_unlock.py's part `cars` to show the tabs.

Usage:
  rr3_brand_paints.py list DATA
  rr3_brand_paints.py build DATA OUT
DATA is `vehicles/data/` as on the phone (custom.paints.nct,
custom.paintpacks.nct, liveries/). OUT gets vehicles/data/custom.paints.nct,
vehicles/data/custom.paintpacks.nct (encrypted) and brand-paints.csv.
"""
import argparse
import colorsys
import csv
import glob
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = "1"
LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
PAINTS_FORMAT, PACKS_FORMAT = 10, 4
PACK_ID0, PAINT_ID0 = 100, -1000
NAME_MIN = 31                       # > 30, see substr above
SAME = 18                           # RGB distance under which two swatches are one colour
GLOSS_KEY = "GAMETEXT_CUSTOMISATION_PAINTS_GLOSS_NAME"
GLOSS_MAT = "car_paint_gloss"
GLOSS_SWATCH = "customisation/swatch_overlay_gloss.png"
GLOSS_TAIL = bytes(8) + struct.pack("<ii", 2, 8)      # as EA's gloss paints (before the pack id)
ALWAYS = b"\x01\x01\x01\x01"
BRANDS = {"f1": "F1", "astonmartin": "ASTON MARTIN", "aston": "ASTON MARTIN", "alfa": "ALFA ROMEO",
          "automobili": "PININFARINA"}


def s(t):
    t = t.encode("utf-8")
    return struct.pack("<I", len(t)) + t


class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def take(self, n):
        if self.p + n > len(self.b):
            raise ValueError(f"file ends at {len(self.b)}, wanted {n} bytes at {self.p}")
        self.p += n
        return self.p - n

    def u32(self):
        return struct.unpack_from("<I", self.b, self.take(4))[0]

    def i32(self):
        return struct.unpack_from("<i", self.b, self.take(4))[0]

    def u8(self):
        return self.b[self.take(1)]

    def str(self):
        n = self.u32()
        return self.b[self.take(n):self.p].decode("utf-8", "replace")


def livery_colours(b):
    """(group, [rgb...]) from a decrypted <group>.liveries.bin (reader 0xc8dbd8)."""
    r = Reader(b)
    group = r.str()
    for _ in range(r.u32()):
        r.u32(); r.str()
    for _ in range(r.u32()):
        r.u32(); r.u32()
    for _ in range(r.u32()):
        r.u32(); r.u32(); r.u32()
    out = []
    for _ in range(r.u32()):
        r.str(); r.str(); r.u32(); r.take(4); r.str(); r.str(); r.u8(); r.str(); r.str(); r.take(3)
        c = r.u32()
        out.append(((c >> 8) & 255, (c >> 16) & 255, (c >> 24) & 255))
        for _ in range(r.u32()):
            r.u32(); r.str()
        for _ in range(r.u32()):
            r.u32(); r.u32()
    if r.p != len(b):
        raise ValueError(f"{len(b) - r.p} bytes left")
    return group, out


def brand_model(group):
    t = group.split("_")[1:]                     # drop the year
    if t[0] == "formula":
        return "FORMULA E", " ".join(t[2:4]).upper() or "GEN"
    if t[0] in ("aston", "alfa"):
        return BRANDS[t[0]], " ".join(t[2:4]).upper()
    m = [x for x in t[1:] if x != "r3"]
    b = BRANDS.get(t[0], t[0].upper())
    return b, " ".join(m[:2]).upper() or b


def hue_word(rgb):
    h, sat, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if sat < 0.18 or v < 0.08:
        return "BLACK" if v < 0.16 else "DARK GREY" if v < 0.45 else ("GREY" if sat < 0.08 else "SILVER") if v < 0.75 else "WHITE" if v > 0.9 else "SILVER"
    deg = h * 360
    word = next(n for lim, n in ((15, "RED"), (40, "ORANGE"), (68, "YELLOW"), (160, "GREEN"), (195, "TEAL"),
                                (255, "BLUE"), (290, "PURPLE"), (335, "PINK"), (361, "RED")) if deg < lim)
    if word == "ORANGE" and v < 0.55:
        word = "BROWN"
    return "DARK " + word if v < 0.4 else "LIGHT " + word if v > 0.85 and sat < 0.45 else word


def hue_key(rgb):
    h, sat, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if sat < 0.18 or v < 0.08:
        return (0, v, 0)                          # neutrals, black to white
    return (1, round(((h * 360 + 20) % 360) / 12), -v)


def collect(data_dir, lib_bytes):
    brands = {}
    files = sorted(glob.glob(os.path.join(data_dir, "liveries", "*.liveries.bin.nct")))
    if not files:
        sys.exit(f"no liveries/*.liveries.bin.nct in {data_dir}")
    for f in files:
        try:
            g, cols = livery_colours(rr3_nct.crypt(open(f, "rb").read(), lib_bytes))
        except (ValueError, UnicodeDecodeError, IndexError, struct.error):
            continue                              # default.liveries.bin has another layout
        if "_" not in g or not g[:4].isdigit():
            continue
        b, model = brand_model(g)
        for rgb in cols:                          # (0,0,0) = no swatch colour set
            lst = brands.get(b, [])
            if rgb != (0, 0, 0) and all(sum((x - y) ** 2 for x, y in zip(rgb, k[0])) ** 0.5 > SAME for k in lst):
                brands[b] = lst + [(rgb, model, g)]
    return brands


def build(data_dir, lib_bytes):
    brands = collect(data_dir, lib_bytes)
    P = rr3_nct.crypt(open(os.path.join(data_dir, "custom.paints.nct"), "rb").read(), lib_bytes)
    K = rr3_nct.crypt(open(os.path.join(data_dir, "custom.paintpacks.nct"), "rb").read(), lib_bytes)
    if struct.unpack_from("<I", P)[0] != PAINTS_FORMAT or struct.unpack_from("<I", K)[0] != PACKS_FORMAT:
        sys.exit("custom.paints.nct must be version 10 and custom.paintpacks.nct version 4")
    if any(i <= PAINT_ID0 for i in paint_ids(P)):
        sys.exit("custom.paints.nct already has paints with ids from -1000 (built before?): start from EA's")
    pa, ka = bytearray(P), bytearray(K)
    n_p, n_k = struct.unpack_from("<I", P, 4)[0], struct.unpack_from("<I", K, 4)[0]
    rows, pid = [], PAINT_ID0
    for i, b in enumerate(sorted(brands)):
        kid = PACK_ID0 + i
        ka += struct.pack("<i", kid) + s(b + "\0") + struct.pack("<4i", -1, -1, -1, -1) + struct.pack("<4i", 1, 0, 0, 0)
        n_k += 1
        used, items = set(), []
        for rgb, model, g in brands[b]:
            name = f"{model} {hue_word(rgb)}" if model != b else hue_word(rgb)
            base, k = name, 2
            while name in used:
                name, k = f"{base} {k}", k + 1
            used.add(name)
            items.append((pid, rgb, name, g)); pid -= 1
        for ip, rgb, name, g in sorted(items, key=lambda it: hue_key(it[1])):
            pa += (struct.pack("<i", ip) + s(GLOSS_KEY) + s(name.ljust(NAME_MIN)) + s("%d,%d,%d" % rgb)
                   + s(GLOSS_MAT) + s(GLOSS_SWATCH) + GLOSS_TAIL + struct.pack("<ii", kid, 0) + ALWAYS)
            n_p += 1
            rows.append((b, kid, ip, name, "#%02X%02X%02X" % rgb, g))
    struct.pack_into("<I", pa, 4, n_p)
    struct.pack_into("<I", ka, 4, n_k)
    paint_ids(bytes(pa))                          # reads back to the end
    return bytes(pa), bytes(ka), rows


def paint_ids(b):
    r = Reader(b)
    r.u32(); n = r.u32(); ids = []
    for _ in range(n):
        ids.append(r.i32())
        for _ in range(5):
            r.str()
        r.take(28)
    if r.p != len(b):
        raise ValueError("custom.paints: bytes left")
    return ids


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lib", default=LIB, help="develified lib for the .nct key")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("list"); c.add_argument("data")
    p = sub.add_parser("build"); p.add_argument("data"); p.add_argument("out")
    a = ap.parse_args()
    lib_bytes = rr3_nct.read_lib(a.lib)
    if a.cmd == "list":
        brands = collect(a.data, lib_bytes)
        for b in sorted(brands):
            print(f"{b:16} {len(brands[b])}")
        print(f"{len(brands)} brands, {sum(map(len, brands.values()))} colours")
        return
    pa, ka, rows = build(a.data, lib_bytes)
    out = os.path.join(a.out, "vehicles", "data")
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "custom.paints.nct"), "wb").write(rr3_nct.crypt(pa, lib_bytes))
    open(os.path.join(out, "custom.paintpacks.nct"), "wb").write(rr3_nct.crypt(ka, lib_bytes))
    with open(os.path.join(a.out, "brand-paints.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["brand", "pack_id", "paint_id", "name", "hex", "livery_group"])
        w.writerows(rows)
    print(f"brand-paints v{VERSION}: {len({r[0] for r in rows})} brands, {len(rows)} paints -> {out}")


if __name__ == "__main__":
    main()
