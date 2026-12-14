#!/usr/bin/env python3
"""Fit any car's factory wheels on any car: each car's own rim becomes a
catalogue wheel, in one wheel tab per brand, with EA's wheels in one STANDARD
tab (game data only, no lib change). v1. Guide: docs/customisation-unlock.md.

A car's rim is in its model `vehicles/<group>/<group>_shared.m3g`: meshes
LOD_A..F_WHEEL_mm_wheel, LOD_*_WHEEL_BLUR_mm_wheel and ..._mm_wheel_blur, the
same parts, scale and origin as EA's catalogue wheels
(`vehicles/wheels/wheel_*/wheel_*_wheels.m3g`, LOD_A..E_WHEEL_*_c1_mm_*).
The models are Firemint's JSR-184 (M3G): header object, then per mesh 8
objects (5 vertex arrays, vertex buffer, triangle list, mesh), then a list of
material names (object type 24). For each car this tool:

  - copies the 15 wheel meshes (LOD A..E; a missing LOD takes the nearest more
    detailed one) into a new model laid out like wheel_sports1's, with the
    object references renumbered, each mesh's material index (u32 before its
    name) moved to the new 2-name list, and the mesh name ("_c1_" inserted)
    and its length (u32 at +38) rewritten. A stale material index or name
    length crashes the game when the car is rebuilt (seen);
  - writes vehicles/wheels/wheel_f_<group>/: that model, the car's own
    <group>_wheel and _wheel_blur textures (every GPU variant present), and a
    .points like wheel_sports1's; vehicles/data/wheels/wheel_f_<group>.liveries.bin.nct
    from wheel_sports1's;
  - draws an icon: the front faces of LOD_B as one white SVG path
    (vector_images/rim_icon_f_<group>.svg). The game draws no image embedded in
    an SVG (seen with EA's own rim_icon_gen_nw.svg), so it is pure vector.

Catalogue: custom.wheels.nct (version 12) keeps every wheel it has, moved to
pack 50 STANDARD, and gets one record per factory wheel (ids 1000.., pack
100.. by brand, priced like the RACING wheels, icon set). custom.wheelpacks.nct
gets STANDARD and one pack per brand, names + NUL (as rr3_brand_paints.py: the
tab shows gametext(name + "_NAME")). Identical rims (same model and texture)
are kept once. Run rr3_customisation_unlock.py first if the catalogue should
include EA's reward wheels on sale, and for the cars that hide wheels.

Usage:
  rr3_factory_wheels.py build VEHICLES OUT [--standard-name NAME]
VEHICLES is `.depot/vehicles/` as on the phone (data/, wheels/, the car
folders); data/custom.wheels.nct may be the output of rr3_customisation_unlock.py.
OUT gets vehicles/... and vector_images/... in game paths, factory-wheels.csv,
skipped.txt and asset_list_vector_images.add.txt: the lines to append to
`files/apk/res/asset_list_vector_images.txt` (path, md5, size, size), where the
game lists its vector images.
"""
import argparse
import glob
import hashlib
import os
import re
import shutil
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402
import rr3_brand_paints as paints  # noqa: E402
from rr3_customisation_unlock import parse_wheels, serialise_wheels, RACING_PACK  # noqa: E402

VERSION = "1"
LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
M3G_ID = b"\xabJSR184\xbb\r\n\x1a\n"
TEMPLATE = "wheel_sports1"
LODS = "ABCDE"
KINDS = ("WHEEL_BLUR_mm_wheel", "WHEEL_BLUR_mm_wheel_blur", "WHEEL_mm_wheel")   # catalogue order per LOD
NAME_LEN_AT = 38                    # u32 mesh name length inside a Mesh object
STD_PACK, BRAND_PACK0, WHEEL_ID0 = 50, 100, 1000
LABEL_MIN = 40                      # wheel names padded, as the paint names (substr in the buy code)


# --- M3G -----------------------------------------------------------------

def m3g_read(b):
    if b[:12] != M3G_ID:
        raise ValueError("not an M3G file")
    p, objs = 12, []
    while p < len(b):
        comp = b[p]
        total, size = struct.unpack_from("<II", b, p + 1)
        if zlib.adler32(b[p:p + total - 4]) != struct.unpack_from("<I", b, p + total - 4)[0]:
            raise ValueError("M3G section checksum")
        body = b[p + 9:p + total - 4]
        data = zlib.decompress(body) if comp == 1 else body
        if len(data) != size:
            raise ValueError("M3G section size")
        q = 0
        while q < len(data):
            n = struct.unpack_from("<I", data, q + 1)[0]
            objs.append((data[q], data[q + 5:q + 5 + n]))
            q += 5 + n
        p += total
    return objs


def m3g_section(objs):
    body = b"".join(bytes([t]) + struct.pack("<I", len(o)) + o for t, o in objs)
    head = b"\0" + struct.pack("<II", 9 + len(body) + 4, len(body))
    return head + body + struct.pack("<I", zlib.adler32(head + body))


def m3g_write(objs):
    hdr = bytearray(objs[0][1])
    total = len(M3G_ID) + len(m3g_section([objs[0]])) + len(m3g_section(objs[1:]))
    struct.pack_into("<II", hdr, 3, total, total)     # TotalFileSize, ApproximateContentSize
    out = M3G_ID + m3g_section([(0, bytes(hdr))]) + m3g_section(objs[1:])
    assert len(out) == total
    return out


def mesh_name(o):
    m = re.search(rb"LOD_[A-Za-z0-9_]+", o)
    return m.group(0).decode() if m else None


def materials(objs):
    t24 = next(o for t, o in objs if t == 24)
    return t24[4:].split(b"\0")[:struct.unpack_from("<I", t24)[0]]


def wheel_meshes(objs):
    found = {}
    for i, (t, o) in enumerate(objs):
        m = re.fullmatch(r"LOD_([A-F])_(%s)" % "|".join(sorted(KINDS, key=len, reverse=True)), mesh_name(o) or "") if t == 14 else None
        if m and (m.group(1), m.group(2)) not in found:
            found[(m.group(1), m.group(2))] = i
    return found


def copy_mesh(objs, mi, first, src_mats, dst_mats, new_name):
    """The 8 objects ending at mesh mi, renumbered to start at object `first` (1-based)."""
    blk = objs[mi - 7:mi + 1]
    if [t for t, _ in blk] != [20, 20, 20, 20, 20, 21, 11, 14]:
        raise ValueError("mesh is not 5 arrays + buffer + triangles + mesh")
    lo, shift, out = mi - 6, first - (mi - 6), []
    for t, o in blk:
        o = bytearray(o)
        if t == 21:                                 # vertex buffer: positions, normals, colours, texcoords
            for off in (16, 36, 40, 48):
                v = struct.unpack_from("<I", o, off)[0]
                if lo <= v <= lo + 7:
                    struct.pack_into("<I", o, off, v + shift)
                elif v:
                    raise ValueError("vertex buffer refers outside its mesh")
        if t == 14:
            vb, n, tsa, app = struct.unpack_from("<4I", o, len(o) - 16)
            if not (lo <= vb <= lo + 7 and lo <= tsa <= lo + 7 and n == 1 and app == 0):
                raise ValueError("mesh has more than one part")
            struct.pack_into("<4I", o, len(o) - 16, vb + shift, n, tsa + shift, app)
            old = mesh_name(bytes(o))
            at = bytes(o).index(old.encode() + b"\0")
            struct.pack_into("<I", o, at - 4, dst_mats.index(src_mats[struct.unpack_from("<I", o, at - 4)[0]]))
            if struct.unpack_from("<I", o, NAME_LEN_AT)[0] != len(old):
                raise ValueError("mesh name length not where expected")
            o[at:at + len(old) + 1] = new_name.encode() + b"\0"
            struct.pack_into("<I", o, NAME_LEN_AT, len(new_name))
        out.append((t, bytes(o)))
    return out


def factory_model(car_objs, template_objs):
    found = wheel_meshes(car_objs)
    have = [lod for lod in "ABCDEF" if all((lod, k) in found for k in KINDS)]
    if "A" not in have:
        raise ValueError("no LOD_A wheel meshes")
    filled, last = [], "A"
    objs = [template_objs[0]]
    for lod in LODS:
        if lod in have:
            last = lod
        else:
            filled.append(lod)
        for k in KINDS:
            objs += copy_mesh(car_objs, found[(last, k)], len(objs) + 1, materials(car_objs),
                              materials(template_objs), f"LOD_{lod}_{k}".replace("_mm_", "_c1_mm_"))
    objs.append(next((t, o) for t, o in template_objs if t == 24))
    return m3g_write(objs), filled


# --- icon ----------------------------------------------------------------

def mesh_triangles(objs, name):
    for t, o in objs:
        if t == 14 and mesh_name(o) == name:
            vb_ref, _, tsa_ref, _ = struct.unpack_from("<4I", o, len(o) - 16)
            vb = objs[vb_ref - 1][1]
            bias, scale = struct.unpack_from("<3f", vb, 20), struct.unpack_from("<f", vb, 32)[0]
            va = objs[struct.unpack_from("<I", vb, 16)[0] - 1][1]
            size, comps, n = va[12], va[13], struct.unpack_from("<H", va, 15)[0]
            raw = struct.unpack_from("<%d%s" % (n * comps, {4: "f", 2: "h", 1: "b"}[size]), va, 17)
            pts = [tuple(raw[i * comps + k] * scale + bias[k] for k in range(3)) for i in range(n)]
            ts = objs[tsa_ref - 1][1]
            at = ts.index(b"\x82")                 # explicit 16-bit indices: a triangle list
            ni = struct.unpack_from("<I", ts, at + 1)[0]
            idx = struct.unpack_from("<%dH" % ni, ts, at + 5)
            return [(pts[idx[j]], pts[idx[j + 1]], pts[idx[j + 2]]) for j in range(0, ni - 2, 3)]
    raise KeyError(name)


def icon_svg(model_objs):
    tris = mesh_triangles(model_objs, "LOD_B_WHEEL_c1_mm_wheel")
    area = [(b[1] - a[1]) * (c[2] - a[2]) - (c[1] - a[1]) * (b[2] - a[2]) for a, b, c in tris]
    side = 1 if sum(x for x in area if x > 0) >= -sum(x for x in area if x < 0) else -1   # the face, not the barrel
    r = max(max(abs(p[1]), abs(p[2])) for t in tris for p in t) or 1
    k = 300.0 / r
    d = "".join("M%.1f %.1fL%.1f %.1fL%.1f %.1fZ" % sum(((375 + p[1] * k, 375 - p[2] * k) for p in t), ())
                for t, a in zip(tris, area) if a * side > 0)
    return ('<svg width="750" height="750" viewBox="0 0 750 750" fill="none" xmlns="http://www.w3.org/2000/svg">\n'
            f'<path d="{d}" fill="white"/>\n</svg>\n').encode()


# --- build ---------------------------------------------------------------

def s(t):
    t = t.encode("utf-8")
    return struct.pack("<I", len(t)) + t


def build(veh, out, lib_bytes, standard_name):
    data = os.path.join(veh, "data")
    tdir = os.path.join(veh, "wheels", TEMPLATE)
    template = m3g_read(open(os.path.join(tdir, f"{TEMPLATE}_wheels.m3g"), "rb").read())
    t_liv = rr3_nct.crypt(open(os.path.join(data, "wheels", f"{TEMPLATE}.liveries.bin.nct"), "rb").read(), lib_bytes)
    made, skipped, seen = [], [], {}
    for d in sorted(glob.glob(os.path.join(veh, "*"))):
        g = os.path.basename(d)
        if not re.match(r"\d{4}_", g):
            continue
        sh = os.path.join(d, f"{g}_shared.m3g")
        tex = sorted(glob.glob(os.path.join(d, f"{g}_wheel.*.z")))
        blur = sorted(glob.glob(os.path.join(d, f"{g}_wheel_blur.*.z")))
        if not (os.path.exists(sh) and tex and blur):
            skipped.append((g, "no _shared.m3g or wheel textures")); continue
        try:
            model, filled = factory_model(m3g_read(open(sh, "rb").read()), template)
        except (ValueError, KeyError, IndexError, struct.error) as e:
            skipped.append((g, str(e))); continue
        h = hashlib.sha1(model + open(tex[0], "rb").read()).hexdigest()
        if h in seen:
            skipped.append((g, "same rim as " + seen[h])); continue
        seen[h] = g
        name = f"wheel_f_{g}"
        wd = os.path.join(out, "vehicles", "wheels", name)
        os.makedirs(wd, exist_ok=True)
        open(os.path.join(wd, f"{name}_wheels.m3g"), "wb").write(model)
        for f in tex + blur:
            shutil.copy(f, os.path.join(wd, name + os.path.basename(f)[len(g):]))
        shutil.copy(os.path.join(tdir, f"{TEMPLATE}.points"), os.path.join(wd, f"{name}.points"))
        lv = t_liv
        for old, new in ((TEMPLATE, name), (f"{TEMPLATE}_wheel_blur.ptc.pvr.z", f"{name}_wheel_blur.ptc.pvr.z"),
                         (f"{TEMPLATE}_wheel.ptc.pvr.z", f"{name}_wheel.ptc.pvr.z")):
            if lv.count(s(old)) != 1:
                raise SystemExit(f"{TEMPLATE}.liveries.bin: unexpected layout")
            lv = lv.replace(s(old), s(new))
        os.makedirs(os.path.join(out, "vehicles", "data", "wheels"), exist_ok=True)
        open(os.path.join(out, "vehicles", "data", "wheels", f"{name}.liveries.bin.nct"), "wb").write(rr3_nct.crypt(lv, lib_bytes))
        os.makedirs(os.path.join(out, "vector_images"), exist_ok=True)
        open(os.path.join(out, "vector_images", f"rim_icon_f_{g}.svg"), "wb").write(icon_svg(m3g_read(model)))
        brand, model_name = paints.brand_model(g)
        made.append((g, name, brand, model_name, "".join(filled)))

    ver, recs = parse_wheels(rr3_nct.crypt(open(os.path.join(data, "custom.wheels.nct"), "rb").read(), lib_bytes))
    price = next((x["nums"][2:4] for x in recs if x["nums"][4] == RACING_PACK and x["for_sale"] and not x["reward"]), None)
    if price is None:
        raise SystemExit("custom.wheels.nct: no RACING wheel on sale to take the price from")
    if any(x["id"] >= WHEEL_ID0 for x in recs):
        raise SystemExit("custom.wheels.nct already has wheels from id 1000 (built before?): start from EA's or the unlock output")
    for x in recs:
        x["nums"][4] = STD_PACK
    brands = sorted({m[2] for m in made})
    pack_of = {b: BRAND_PACK0 + i for i, b in enumerate(brands)}
    rows, used = [], {}
    for i, (g, name, brand, model_name, filled) in enumerate(sorted(made, key=lambda m: (m[2], m[3], m[0]))):
        label = model_name if model_name != brand else g.split("_")[0]
        used[(brand, label)] = used.get((brand, label), 0) + 1
        if used[(brand, label)] > 1:
            label = f"{label} {g.split('_')[0]}"
        recs.append(dict(id=WHEEL_ID0 + i, model=name, pack="GAMETEXT_CUSTOMISATION_WHEELS_SPECIAL_NAME",
                         name=label.ljust(LABEL_MIN), nums=[0, 0, price[0], price[1], pack_of[brand], 0],
                         icon=f"rim_icon_f_{g}.svg", colour1="190,190,190", colour2="190,190,190",
                         car_locked=0, u2=0, cars="0", for_sale=1, reward=0, card="", round=""))
        rows.append((brand, WHEEL_ID0 + i, label, g, filled))
    cat = serialise_wheels(ver, recs)
    parse_wheels(cat)
    os.makedirs(os.path.join(out, "vehicles", "data"), exist_ok=True)
    open(os.path.join(out, "vehicles", "data", "custom.wheels.nct"), "wb").write(rr3_nct.crypt(cat, lib_bytes))
    packs = rr3_nct.crypt(open(os.path.join(data, "custom.wheelpacks.nct"), "rb").read(), lib_bytes)
    if struct.unpack_from("<I", packs)[0] != paints.PACKS_FORMAT:
        raise SystemExit("custom.wheelpacks.nct must be version 4")
    pk = bytearray(packs[:4]) + struct.pack("<I", 1 + len(brands))       # EA's tabs replaced
    for pid, title in [(STD_PACK, standard_name)] + [(pack_of[b], b) for b in brands]:
        pk += struct.pack("<i", pid) + s(title + "\0") + struct.pack("<4i", -1, -1, -1, -1) + struct.pack("<4i", 1, 0, 0, 0)
    open(os.path.join(out, "vehicles", "data", "custom.wheelpacks.nct"), "wb").write(rr3_nct.crypt(bytes(pk), lib_bytes))

    with open(os.path.join(out, "asset_list_vector_images.add.txt"), "w", newline="\n") as f:
        for g, *_ in sorted(made):
            b = open(os.path.join(out, "vector_images", f"rim_icon_f_{g}.svg"), "rb").read()
            f.write(f"/vector_images/rim_icon_f_{g}.svg\t{hashlib.md5(b).hexdigest()}\t{len(b)}\t{len(b)}\n")
    with open(os.path.join(out, "factory-wheels.csv"), "w", newline="\n", encoding="utf-8") as f:
        f.write("brand,wheel_id,label,car,filled_lods\n")
        for r in rows:
            f.write(",".join(map(str, r)) + "\n")
    with open(os.path.join(out, "skipped.txt"), "w", encoding="utf-8") as f:
        for g, why in skipped:
            f.write(f"{g}\t{why}\n")
    return made, skipped, brands


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lib", default=LIB, help="develified lib for the .nct key")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("build")
    p.add_argument("vehicles")
    p.add_argument("out")
    p.add_argument("--standard-name", default="STANDARD", help="tab name of EA's wheels")
    a = ap.parse_args()
    made, skipped, brands = build(a.vehicles, a.out, rr3_nct.read_lib(a.lib), a.standard_name)
    print(f"factory-wheels v{VERSION}: {len(made)} wheels in {len(brands)} brand tabs, {len(skipped)} cars skipped -> {a.out}")


if __name__ == "__main__":
    main()
