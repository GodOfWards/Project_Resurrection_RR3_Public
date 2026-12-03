#!/usr/bin/env python3
"""Android binary XML (AndroidManifest.xml) helpers shared by the manifest
tools: rr3_app_category.py, rr3_trackers.py and the in-game updater's
manifest step.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

v1 (issue #1376, part of #1343): chunks(), read_strings(), encode(),
pool_add(), element_name(), name_attr(), permissions(), read_manifest()
and the chunk type constants, moved unchanged out of the updater's tool
so the published manifest tools don't need it. UPDATER_PERMISSIONS: the
two permissions the in-game updater adds (rr3_app_category.py's `check`
reports them).
"""
import struct
import zipfile

VERSION = 1
UPDATER_PERMISSIONS = ["android.permission.REQUEST_INSTALL_PACKAGES",
                       "android.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION"]
T_POOL, T_XML, T_START, T_END = 0x0001, 0x0003, 0x0102, 0x0103
T_STRING = 0x03


def chunks(d):
    """[(type, offset, size)] of the chunks inside the XML chunk."""
    if len(d) < 8 or struct.unpack_from("<HHI", d, 0) != (T_XML, 8, len(d)):
        raise SystemExit("not a binary AndroidManifest.xml (take it from the APK with unzip)")
    out, o = [], 8
    while o < len(d):
        t, hs, size = struct.unpack_from("<HHI", d, o)
        if size < 8 or o + size > len(d):
            raise SystemExit(f"broken chunk at {o:#x}")
        out.append((t, o, size))
        o += size
    return out


def read_strings(d, o):
    """The string pool at o: (strings, utf8)."""
    _t, hs, _size, n, styles, flags, start, _ss = struct.unpack_from("<HHIIIIII", d, o)
    utf8 = bool(flags & 0x100)
    out = []
    for i in range(n):
        p = o + start + struct.unpack_from("<I", d, o + hs + 4 * i)[0]
        if utf8:
            p += 2 if d[p] & 0x80 else 1                # length in characters
            ln = d[p]
            if ln & 0x80:
                ln = ((ln & 0x7F) << 8) | d[p + 1]
                p += 1
            out.append(d[p + 1:p + 1 + ln].decode("utf-8", "replace"))
        else:
            ln = struct.unpack_from("<H", d, p)[0]
            if ln & 0x8000:
                ln = ((ln & 0x7FFF) << 16) | struct.unpack_from("<H", d, p + 2)[0]
                p += 2
            out.append(d[p + 2:p + 2 + 2 * ln].decode("utf-16-le", "replace"))
    return out, utf8


def encode(s, utf8):
    """One pool entry (s shorter than 128 characters and bytes)."""
    if utf8:
        b = s.encode("utf-8")
        assert len(s) < 128 and len(b) < 128
        return bytes([len(s), len(b)]) + b + b"\0"
    assert len(s) < 0x8000
    return struct.pack("<H", len(s)) + s.encode("utf-16-le") + b"\0\0"


def pool_add(d, o, size, new):
    """The string pool chunk at o with the strings new appended (styles
    refused); the existing strings keep their bytes and indexes."""
    _t, hs, _size, n, styles, flags, start, ss = struct.unpack_from("<HHIIIIII", d, o)
    if styles or ss:
        raise SystemExit("the manifest's string pool has styles; not changed")
    offsets = d[o + hs:o + hs + 4 * n]
    data = d[o + start:o + size]
    utf8 = bool(flags & 0x100)
    for s in new:
        offsets += struct.pack("<I", len(data))
        data += encode(s, utf8)
    data += b"\0" * (-len(data) % 4)
    start = hs + len(offsets)
    head = struct.pack("<HHIIIIII", T_POOL, hs, start + len(data), n + len(new), 0, flags & ~1, start, 0)
    return head + d[o + 28:o + hs] + offsets + data


def element_name(d, o, strings):
    i = struct.unpack_from("<i", d, o + 20)[0]
    return strings[i] if 0 <= i < len(strings) else None


def name_attr(d, o, strings):
    """(attr offset, value) of the one android:name string attribute of the
    start tag at o, or None if the tag has anything else."""
    ast, asz, cnt = struct.unpack_from("<HHH", d, o + 24)
    if cnt != 1 or asz != 20:
        return None
    p = o + 16 + ast
    _ns, an, raw, _vs, _z, vt, vd = struct.unpack_from("<iiiHBBI", d, p)
    if strings[an] != "name" or vt != T_STRING or raw != vd:
        return None
    return p, strings[vd]


def permissions(d):
    """The android:name of every <uses-permission>, in order."""
    cs = chunks(d)
    strings, _ = read_strings(d, next(o for t, o, _s in cs if t == T_POOL))
    out = []
    for t, o, _s in cs:
        if t == T_START and element_name(d, o, strings) == "uses-permission":
            a = name_attr(d, o, strings)
            out.append(a[1] if a else "?")
    return out


def read_manifest(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return z.read("AndroidManifest.xml")
    with open(path, "rb") as f:
        return f.read()
