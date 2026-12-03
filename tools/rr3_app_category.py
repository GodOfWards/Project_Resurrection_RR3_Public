#!/usr/bin/env python3
"""Mark RR3 as a game for Android: android:appCategory="game" on
<application> in the binary AndroidManifest.xml (issue #923).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Why: RR3 targets API 36 and asks for a fixed landscape, non-resizable
window (resizeableActivity=false, screenOrientation=sensorLandscape).
Android 16 and 17 ignore those requests on large screens (smallest width
600dp or more: tablets, unfolded foldables) unless the app is a game by
android:appCategory. RR3 only has the older isGame, so on an unfolded
Galaxy Z Fold 7 the game gets a nearly square window and stays on the EA
splash. docs/app-category.md.

What it writes (v1), and nothing else:
  <application ... android:appCategory="game">
  attribute name "appCategory", resource id 0x01010545, TYPE_INT_DEC (0x10),
  data 0 (game), raw value -1.

Binary XML details (docs/details/app-category-details.md):
- An attribute only counts if its name's string index is inside the
  resource map (string index -> attribute id). So "appCategory" is inserted
  into the string pool at index n = len(resource map), 0x01010545 is
  appended to the map, and every string reference >= n in the file moves
  up by one (element and attribute names, namespaces, raw values, string
  data, comments, namespace and text chunks). The pool's existing string
  bytes are kept; the new string's bytes go at the end of its data.
- Attributes are kept sorted by resource id: the new one goes before the
  first attribute with a larger id or with no id. The start tag's
  id/class/style attribute positions (1-based) move with it.
- Works on develified's manifest and on one changed by
  rr3_updater_dex.py manifest (#743), before or after it: the updater's
  permission strings are ordinary pool strings and move with the others.
- Refused: a pool with styles, not exactly one <application>, no android
  namespace, an appCategory that isn't "game". Already "game": written
  unchanged.
- After writing, the result is decoded again: the attribute must read
  back, and every other element and attribute must decode exactly as in
  the input.

Not a lib patch: no lib-patch-sites or code-cave rows, and
rr3_build.py patches can't see it. A build's builds.csv row names
"app-category@v1" by hand, like updater-dex. No --restore: keep the APK's
original manifest.

Versions (manifest_contents() reports "app-category@vN"; not contents(), which
rr3_build.py and rr3_patch_sites.py reserve for lib patch tools):
  v1  (issue #923): android:appCategory="game" on <application>.

Usage:
  rr3_app_category.py check MANIFEST|APK
  rr3_app_category.py apply IN OUT           (IN: binary AndroidManifest.xml or an APK)
"""
import argparse
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_axml as U  # noqa: E402  (binary XML helpers, #1376)

VERSION = 1
ANDROID = "http://schemas.android.com/apk/res/android"
ATTR_NAME = "appCategory"
ATTR_ID = 0x01010545            # android.R.attr.appCategory (API 26)
GAME = 0                        # appCategory enum: game
T_INT_DEC = 0x10
T_RESMAP, T_NS_START, T_NS_END, T_CDATA = 0x0180, 0x0100, 0x0101, 0x0104
CATEGORIES = {0: "game", 1: "audio", 2: "video", 3: "image", 4: "social", 5: "news",
              6: "maps", 7: "productivity", 8: "accessibility"}


# ---------- reading ----------

def resmap(d):
    """The resource map's ids (index = string index), [] if none."""
    for t, o, s in U.chunks(d):
        if t == T_RESMAP:
            hs = struct.unpack_from("<H", d, o + 2)[0]
            return list(struct.unpack_from(f"<{(s - hs) // 4}I", d, o + hs))
    return []


def attrs(d, o):
    """[(offset, ns, name, raw, type, data)] of the start tag at o."""
    ast, asz, cnt = struct.unpack_from("<HHH", d, o + 24)
    out = []
    for k in range(cnt):
        p = o + 16 + ast + k * asz
        ns, name, raw, _vs, _z, vt, vd = struct.unpack_from("<iiiHBBI", d, p)
        out.append((p, ns, name, raw, vt, vd))
    return out


def applications(d, strings):
    return [o for t, o, _s in U.chunks(d) if t == U.T_START and U.element_name(d, o, strings) == "application"]


def category(d):
    """(state, value): ("none", None), ("game", 0) or ("other", value)."""
    strings, _ = U.read_strings(d, 8)
    ids = resmap(d)
    apps = applications(d, strings)
    if len(apps) != 1:
        raise SystemExit(f"expected one <application>, found {len(apps)}; not changed")
    for _p, _ns, name, _raw, _vt, vd in attrs(d, apps[0]):
        if 0 <= name < len(ids) and ids[name] == ATTR_ID:
            return ("game", vd) if vd == GAME else ("other", vd)
    return "none", None


def decode(d):
    """Every element as a comparable tuple: (event, ns uri, name, attrs),
    attrs as (ns uri, name, resource id, raw, type, data); string refs are
    turned into their text, so two files compare by meaning."""
    strings, _ = U.read_strings(d, 8)
    ids = resmap(d)

    def s(i):
        return strings[i] if 0 <= i < len(strings) else None

    out = []
    for t, o, _sz in U.chunks(d):
        if t == U.T_START:
            a = []
            for _p, ns, name, raw, vt, vd in attrs(d, o):
                rid = ids[name] if 0 <= name < len(ids) else None
                a.append((s(ns), s(name), rid, s(raw), vt, s(vd) if vt == U.T_STRING else vd))
            ns, nm = struct.unpack_from("<ii", d, o + 16)
            out.append(("start", s(ns), s(nm), tuple(a)))
        elif t == U.T_END:
            ns, nm = struct.unpack_from("<ii", d, o + 16)
            out.append(("end", s(ns), s(nm)))
        elif t in (T_NS_START, T_NS_END):
            pre, uri = struct.unpack_from("<ii", d, o + 16)
            out.append(("ns", t, s(pre), s(uri)))
        elif t == T_CDATA:
            out.append(("text", s(struct.unpack_from("<i", d, o + 16)[0])))
    return out


def manifest_contents(d):
    """["app-category@v1"] when <application> is a game, else []."""
    return [f"app-category@v{VERSION}"] if category(d)[0] == "game" else []


# ---------- writing ----------

def shift(d, n):
    """d (bytearray, pool already replaced) with every string reference
    >= n in the element chunks moved up by one."""
    def bump(p):
        v = struct.unpack_from("<i", d, p)[0]
        if v >= n:
            struct.pack_into("<i", d, p, v + 1)

    for t, o, _s in U.chunks(bytes(d)):
        if t in (T_NS_START, T_NS_END, U.T_START, U.T_END, T_CDATA):
            bump(o + 12)                                # comment
        if t in (T_NS_START, T_NS_END, U.T_START, U.T_END):
            bump(o + 16)                                # prefix / ns
            bump(o + 20)                                # uri / name
        if t == U.T_START:
            for p, _ns, _name, _raw, vt, _vd in attrs(d, o):
                bump(p)
                bump(p + 4)
                bump(p + 8)
                if vt == U.T_STRING:
                    bump(p + 16)
        if t == T_CDATA:
            bump(o + 16)
            if d[o + 23] == U.T_STRING:
                bump(o + 24)
    return d


def pool_insert(d, o, size, n, s):
    """The string pool chunk at o with s inserted at index n; the other
    strings keep their bytes (their offsets just move in the table)."""
    _t, hs, _size, cnt, styles, flags, start, ss = struct.unpack_from("<HHIIIIII", d, o)
    if styles or ss:
        raise SystemExit("the manifest's string pool has styles; not changed")
    offs = list(struct.unpack_from(f"<{cnt}I", d, o + hs))
    data = d[o + start:o + size]
    utf8 = bool(flags & 0x100)
    offs.insert(n, len(data))
    data += U.encode(s, utf8)
    data += b"\0" * (-len(data) % 4)
    start = hs + 4 * len(offs)
    head = struct.pack("<HHIIIIII", U.T_POOL, hs, start + len(data), cnt + 1, 0, flags & ~1, start, 0)
    return head + d[o + 28:o + hs] + struct.pack(f"<{len(offs)}I", *offs) + data


def apply_category(d):
    """(new manifest, changed) with android:appCategory="game" on <application>."""
    state, val = category(d)
    if state == "game":
        return d, False
    if state == "other":
        raise SystemExit(f"<application> already has appCategory={CATEGORIES.get(val, val)}; not changed")
    cs = U.chunks(d)
    if [t for t, _o, _s in cs[:2]] != [U.T_POOL, T_RESMAP] or cs[0][1] != 8:
        raise SystemExit("expected the string pool, then the resource map, at the start; not changed")
    strings, _ = U.read_strings(d, 8)
    ids = resmap(d)
    n = len(ids)
    if n > len(strings):
        raise SystemExit("resource map longer than the string pool; not changed")
    uri = [struct.unpack_from("<i", d, o + 20)[0] for t, o, _s in cs if t == T_NS_START]
    android = [u for u in uri if 0 <= u < len(strings) and strings[u] == ANDROID]
    if not android:
        raise SystemExit("no android namespace; not changed")
    # 1. pool + resource map
    p_o, p_s = cs[0][1], cs[0][2]
    r_o, r_s = cs[1][1], cs[1][2]
    pool = pool_insert(d, p_o, p_s, n, ATTR_NAME)
    rhs = struct.unpack_from("<H", d, r_o + 2)[0]
    rmap = struct.pack("<HHI", T_RESMAP, rhs, r_s + 4) + d[r_o + 8:r_o + rhs] + d[r_o + rhs:r_o + r_s] \
        + struct.pack("<I", ATTR_ID)
    body = bytearray(d[r_o + r_s:])
    rest_at = 8 + len(pool) + len(rmap)
    out = bytearray(struct.pack("<HHI", U.T_XML, 8, 8 + len(pool) + len(rmap) + len(body))) + pool + rmap + body
    # 2. string references >= n move up by one (the pool and map are already new)
    shift(out, n)
    # 3. the attribute on <application>
    strings2, _ = U.read_strings(bytes(out), 8)
    app = applications(bytes(out), strings2)[0]
    ast, asz, cnt = struct.unpack_from("<HHH", out, app + 24)
    if asz != 20:
        raise SystemExit(f"<application> attributes are {asz} bytes, not 20; not changed")
    ids2 = ids + [ATTR_ID]
    pos = cnt
    for k, (_p, _ns, name, _raw, _vt, _vd) in enumerate(attrs(bytes(out), app)):
        rid = ids2[name] if 0 <= name < len(ids2) else None
        if rid is None or rid > ATTR_ID:
            pos = k
            break
    ns_uri = android[0] + (1 if android[0] >= n else 0)
    new = struct.pack("<iiiHBBI", ns_uri, n, -1, 8, 0, T_INT_DEC, GAME)
    at = app + 16 + ast + pos * asz
    size = struct.unpack_from("<I", out, app + 4)[0]
    tag = bytearray(out[app:app + size])
    tag[at - app:at - app] = new
    struct.pack_into("<I", tag, 4, size + len(new))
    struct.pack_into("<H", tag, 28, cnt + 1)
    for f in (30, 32, 34):                              # id/class/style attribute positions (1-based)
        v = struct.unpack_from("<H", tag, f)[0]
        if v > pos:
            struct.pack_into("<H", tag, f, v + 1)
    out[app:app + size] = tag
    struct.pack_into("<I", out, 4, len(out))
    assert rest_at <= app
    return bytes(out), True


def verify(before, after):
    """SystemExit unless after = before + the attribute, nothing else."""
    if category(after) != ("game", GAME):
        raise SystemExit("the written manifest doesn't read back with appCategory=game; not written")
    a, b = decode(before), decode(after)
    if len(a) != len(b):
        raise SystemExit("element count changed; not written")
    for x, y in zip(a, b):
        if x == y:
            continue
        new = (ANDROID, ATTR_NAME, ATTR_ID, None, T_INT_DEC, GAME)
        if x[0] == "start" and x[2] == "application" and x[:3] == y[:3] \
                and y[3].count(new) == 1 and [t for t in y[3] if t != new] == list(x[3]):
            continue
        raise SystemExit(f"something else changed: {x} -> {y}; not written")


# ---------- commands ----------

def check(path):
    d = U.read_manifest(path)
    state, val = category(d)
    perms = U.permissions(d)
    upd = all(p in perms for p in U.UPDATER_PERMISSIONS)
    label = {"none": "none", "game": "game", "other": f"other ({CATEGORIES.get(val, val)})"}[state]
    print(f"appCategory: {label}")
    print("updater permissions: " + ("present" if upd else "absent"))
    print("state: " + {(False, False): "plain", (True, False): "updater only", (False, True): "app-category only",
                       (True, True): "updater + app-category"}[(upd, state == "game")])
    print("contents: " + (", ".join(manifest_contents(d)) or "-"))
    print(f"md5 {hashlib.md5(d).hexdigest()}")
    return 0 if state == "game" else 1


def apply(src, dst):
    d = U.read_manifest(src)
    out, changed = apply_category(d)
    verify(d, out)
    with open(dst, "wb") as f:
        f.write(out)
    print("added android:appCategory=\"game\"" if changed else "already a game; written unchanged")
    print(f"wrote {dst} ({len(out)} bytes, md5 {hashlib.md5(out).hexdigest()})")
    return 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = a.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="appCategory and updater permissions of a manifest or APK")
    c.add_argument("path")
    p = sub.add_parser("apply", help="write IN with android:appCategory=\"game\" to OUT")
    p.add_argument("src")
    p.add_argument("dst")
    a.add_argument("--version", type=int, default=VERSION, choices=[1], help="write this version (only 1)")
    args = a.parse_args(argv)
    if args.cmd == "check":
        return check(args.path)
    return apply(args.src, args.dst)


if __name__ == "__main__":
    sys.exit(main())
