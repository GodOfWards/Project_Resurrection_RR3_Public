#!/usr/bin/env python3
"""The APK's network security config: which hosts may use plain http and
which certificates https trusts (develified.apk, v14.0.1).

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

develified.apk blocks cleartext traffic: AndroidManifest.xml has
android:usesCleartextTraffic="false" and
android:networkSecurityConfig="@7F15000A", which is
res/xml/network_security_config.xml (resolved in resources.arsc,
2026-11-25; analysis/cc-https.md). The config overrides the manifest
attribute, so this tool does not touch the manifest. It writes BOTH
res/xml/network_security_config.xml and ..._ad_tech.xml with the same
content, as v1 always did.

v2 (default, issue #1015, docs/cc-https.md): https to our server with our
own CA, no plain http:

  <network-security-config>
    <base-config cleartextTrafficPermitted="false">
      <trust-anchors><certificates src="system"/></trust-anchors>
    </base-config>
    <domain-config>
      <domain includeSubdomains="false">servers.example.org</domain>
      <trust-anchors><certificates src="@raw/keep_arcore"/></trust-anchors>
    </domain-config>
  </network-security-config>

- For servers.example.org (--host) ONLY our CAs are trusted (a domain's own
  trust anchors replace the base ones), so no public CA can stand in for
  our server. Every other host: the system CAs, as before.
- Our CA certificates (the file `rr3_ca.py bundle` writes: main + backup
  CA, PEM) go into res/raw/keep_arcore.xml, resource 0x7f110006, an unused
  build-tool "keep" marker (9 bytes in develified; only an R.raw field
  value in the dex). `src` is written as a typed reference to 0x7f110006:
  Android reads it with getAttributeResourceValue.
- No plain http anywhere. --http-host HOST allows plain http to that one
  host only (cleartextTrafficPermitted="true" on its domain-config), e.g.
  servers.example.org while old CC answers only http.
- Works with rr3_cc_local.py part https (sync and /time over https on
  62002) and attest-dex v5 / updater-dex v3 (https://servers.example.org:62002).

v1 (`make --version 1`, b20 on): cleartext to every host, system CAs:

  <network-security-config>
    <base-config cleartextTrafficPermitted="true">
      <trust-anchors><certificates src="system"/></trust-anchors>
    </base-config>
  </network-security-config>

The XML files are Android binary XML (AXML), written by this script; no
Android build tools are needed. Replace the three files in the APK with
`zip` before zipalign and apksigner (docs/commands.md, docs/cc-https.md).

Usage:
  rr3_cleartext.py show APK|FILE       print the network security config(s) as text
  rr3_cleartext.py make DIR --ca FILE [--host servers.example.org] [--http-host HOST]
                                       v2: DIR/res/xml/network_security_config*.xml
                                       and DIR/res/raw/keep_arcore.xml
  rr3_cleartext.py make DIR --version 1
                                       v1: the two XML files, cleartext everywhere
  rr3_cleartext.py check APK|DIR       which version the config is (develified,
                                       v1, v2 + host), the CA certificates in
                                       keep_arcore.xml (SHA-256), and for an APK
                                       that 0x7f110006 is res/raw/keep_arcore.xml
"""
import argparse
import base64
import hashlib
import os
import re
import struct
import sys
import zipfile

VERSION = 2
FILES = ["res/xml/network_security_config.xml",
         "res/xml/network_security_config_ad_tech.xml"]
RAW = "res/raw/keep_arcore.xml"
RAW_ID = 0x7F110006                # resources.arsc of develified.apk 14.0.1
RAW_DEVELIFIED = b"\n\x03\x1a\x01x\x1a\x02\x08\x01"   # the build-tool keep marker
HOST = "servers.example.org"

T_REF, T_STRING, T_BOOL = 0x01, 0x03, 0x12


# ---------- writer ----------

def string_pool(strings):
    data = b""
    offs = []
    for s in strings:
        b = s.encode()
        assert len(s) < 128 and len(b) < 128
        offs.append(len(data))
        data += bytes([len(s), len(b)]) + b + b"\0"
    data += b"\0" * (-len(data) % 4)
    hdr = 28
    start = hdr + 4 * len(strings)
    body = b"".join(struct.pack("<I", o) for o in offs) + data
    return struct.pack("<HHIIIIII", 1, hdr, hdr + len(body), len(strings), 0,
                       0x100, start, 0) + body


def build(tree):
    """tree = (name, [(attr, type, value)], [children]); a child that is a
    str is the element's text (a CDATA chunk)."""
    strings = []

    def idx(s):
        if s not in strings:
            strings.append(s)
        return strings.index(s)

    chunks = []

    def walk(node, line):
        name, attrs, kids = node
        a = b""
        for an, t, v in attrs:
            if t == T_STRING:
                raw = data = idx(v)
            else:
                raw, data = 0xFFFFFFFF, v
            a += struct.pack("<iIIHBBI", -1, idx(an), raw, 8, 0, t, data)
        ext = struct.pack("<iIHHHHHH", -1, idx(name), 20, 20, len(attrs), 0, 0, 0) + a
        chunks.append(struct.pack("<HHIIi", 0x0102, 16, 16 + len(ext), line, -1) + ext)
        line += 1
        for k in kids:
            if isinstance(k, str):
                i = idx(k)
                chunks.append(struct.pack("<HHIIiIHBBI", 0x0104, 16, 28, line, -1, i, 8, 0, T_STRING, i))
                continue
            line = walk(k, line)
        chunks.append(struct.pack("<HHIIiiI", 0x0103, 16, 24, line, -1, -1, idx(name)))
        return line + 1

    walk(tree, 1)
    body = string_pool(strings) + b"".join(chunks)
    return struct.pack("<HHI", 3, 8, 8 + len(body)) + body


CONFIG = ("network-security-config", [], [            # v1
    ("base-config", [("cleartextTrafficPermitted", T_BOOL, 0xFFFFFFFF)], [
        ("trust-anchors", [], [
            ("certificates", [("src", T_STRING, "system")], []),
        ]),
    ]),
])


def config_v2(host=HOST, http_host=None):
    """v2: no cleartext, system CAs, our CAs only for host; http_host may use http."""
    domain = [("domain-config", [], [
        ("domain", [("includeSubdomains", T_BOOL, 0)], [host]),
        ("trust-anchors", [], [("certificates", [("src", T_REF, RAW_ID)], [])]),
    ])]
    if http_host:
        if http_host == host:
            domain = [("domain-config", [("cleartextTrafficPermitted", T_BOOL, 0xFFFFFFFF)],
                       domain[0][2])]
        else:
            domain.append(("domain-config", [("cleartextTrafficPermitted", T_BOOL, 0xFFFFFFFF)], [
                ("domain", [("includeSubdomains", T_BOOL, 0)], [http_host])]))
    return ("network-security-config", [], [
        ("base-config", [("cleartextTrafficPermitted", T_BOOL, 0)], [
            ("trust-anchors", [], [("certificates", [("src", T_STRING, "system")], [])]),
        ]),
    ] + domain)


# ---------- reader ----------

def read_pool(d, o):
    _, hs, _, n, _, flags, start, _ = struct.unpack_from("<HHIIIIII", d, o)
    utf8 = flags & 0x100
    out = []
    for i in range(n):
        p = o + start + struct.unpack_from("<I", d, o + hs + 4 * i)[0]
        if utf8:
            p += 2 if d[p] & 0x80 else 1
            ln = d[p]
            if ln & 0x80:
                ln = ((ln & 0x7F) << 8) | d[p + 1]
                p += 1
            out.append(d[p + 1:p + 1 + ln].decode("utf-8", "replace"))
        else:
            ln = struct.unpack_from("<H", d, p)[0]
            out.append(d[p + 2:p + 2 + 2 * ln].decode("utf-16-le", "replace"))
    return out


def dump(d):
    if struct.unpack_from("<H", d, 0)[0] != 3:
        return "(not binary XML)"
    o, pool, depth, lines = 8, [], 0, []
    s = lambda i: pool[i] if 0 <= i < len(pool) else ""
    while o < len(d):
        t, hs, size = struct.unpack_from("<HHI", d, o)
        if t == 1:
            pool = read_pool(d, o)
        elif t == 0x0102:
            name, ast, asz, cnt = struct.unpack_from("<iHHH", d, o + 20)
            attrs = []
            for i in range(cnt):
                p = o + 16 + ast + i * asz
                _, an, raw, _, _, vt, vd = struct.unpack_from("<iiiHBBI", d, p)
                if vt == T_STRING:
                    v = s(vd)
                elif vt == T_BOOL:
                    v = "true" if vd else "false"
                elif vt == 0x01:
                    v = f"@{vd:08X}"
                else:
                    v = f"0x{vd:x} (type {vt:#x})"
                attrs.append(f' {s(an)}="{v}"')
            lines.append("  " * depth + f"<{s(name)}{''.join(attrs)}>")
            depth += 1
        elif t == 0x0103:
            depth -= 1
            lines.append("  " * depth + f"</{s(struct.unpack_from('<i', d, o + 20)[0])}>")
        elif t == 0x0104:
            lines.append("  " * depth + s(struct.unpack_from("<i", d, o + 16)[0]).strip())
        o += size
    return "\n".join(lines)


# ---------- CA certificates (res/raw/keep_arcore.xml) ----------

PEM_RE = re.compile(rb"-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+?)-----END CERTIFICATE-----")


def pem_certs(data):
    """DER of each PEM certificate in data ([] if none or not PEM)."""
    out = []
    for m in PEM_RE.finditer(data):
        try:
            der = base64.b64decode(b"".join(m.group(1).split()), validate=True)
        except ValueError:
            return []
        if der[:1] != b"\x30":
            return []
        out.append(der)
    return out


def raw_state(data):
    """'develified', a list of SHA-256 fingerprints, or None (unknown)."""
    if data == RAW_DEVELIFIED:
        return "develified"
    certs = pem_certs(data)
    return [hashlib.sha256(c).hexdigest() for c in certs] or None


# ---------- resources.arsc: which file a raw resource id is ----------

def arsc_raw_path(d, resid):
    """The file path resources.arsc gives resource id resid (None if absent)."""
    def pool(off):
        _, hs, sz, cnt, _, flags, sstart, _ = struct.unpack_from("<HHIIIIII", d, off)
        offs = struct.unpack_from(f"<{cnt}I", d, off + hs)
        out = []
        for o in offs:
            p = off + sstart + o
            if flags & 0x100:
                p += 2 if d[p] & 0x80 else 1
                n = d[p]
                if n & 0x80:
                    n, p = ((n & 0x7F) << 8) | d[p + 1], p + 2
                else:
                    p += 1
                out.append(d[p:p + n].decode("utf-8", "replace"))
            else:
                n = struct.unpack_from("<H", d, p)[0]
                out.append(d[p + 2:p + 2 + 2 * n].decode("utf-16-le", "replace"))
        return out, off + sz
    hs = struct.unpack_from("<H", d, 2)[0]
    gstr, p = pool(hs)
    pid, tid, eid = resid >> 24, (resid >> 16) & 0xFF, resid & 0xFFFF
    while p < len(d):
        t, h, size = struct.unpack_from("<HHI", d, p)
        if t == 0x200 and struct.unpack_from("<I", d, p + 8)[0] == pid:
            q = p + h
            while q < p + size:
                ct, ch, cs = struct.unpack_from("<HHI", d, q)
                if ct == 0x201 and d[q + 8] == tid:
                    count, start = struct.unpack_from("<II", d, q + 12)
                    if eid < count:
                        o = struct.unpack_from("<I", d, q + ch + 4 * eid)[0]
                        if o != 0xFFFFFFFF:
                            e = q + start + o
                            esz = struct.unpack_from("<H", d, e)[0]
                            vt, vd = struct.unpack_from("<BI", d, e + esz + 3)
                            if vt == T_STRING:
                                return gstr[vd]
                q += cs
        p += size
    return None


# ---------- check ----------

def config_state(blob):
    """'develified', 'v1', 'v2 HOST' (+ ' http HOST2'), or None."""
    if blob == build(CONFIG):
        return "v1"
    text = dump(blob)
    hosts = re.findall(r"<domain [^>]*>\n\s*(\S+)", text)
    if hosts:
        host = hosts[0]
        http = hosts[1] if len(hosts) > 1 else (host if re.search(
            r'<domain-config cleartextTrafficPermitted="true">\n\s*<domain [^>]*>\n\s*' + re.escape(host), text) else None)
        if blob == build(config_v2(host, http)):
            return f"v2 {host}" + (f" http {http}" if http else "")
    if "127.0.0.1" in text:
        return "develified"
    return None


def read_files(path):
    """{name: bytes} for the config files, the raw file and resources.arsc."""
    names = FILES + [RAW, "resources.arsc"]
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        return {n: z.read(n) for n in names if n in z.namelist()}
    out = {}
    for n in names:
        f = os.path.join(path, n)
        if os.path.isfile(f):
            out[n] = open(f, "rb").read()
    return out


def check(path):
    files = read_files(path)
    bad = False
    states = []
    for f in FILES:
        if f not in files:
            print(f"{f}: missing")
            continue
        st = config_state(files[f])
        states.append(st)
        print(f"{f}: {st or 'unknown'}")
        bad |= st is None
    if RAW in files:
        rs = raw_state(files[RAW])
        if rs == "develified":
            print(f"{RAW}: develified (build-tool keep marker)")
        elif rs:
            print(f"{RAW}: {len(rs)} CA certificate(s)")
            for fp in rs:
                print(f"  sha256 {fp}")
        else:
            print(f"{RAW}: unknown content")
            bad = True
    else:
        print(f"{RAW}: missing")
    if "resources.arsc" in files:
        at = arsc_raw_path(files["resources.arsc"], RAW_ID)
        ok = at == RAW
        print(f"resources.arsc: 0x{RAW_ID:08x} = {at} ({'ok' if ok else 'NOT ' + RAW})")
        bad |= not ok
    if any(st and st.startswith("v2") for st in states):
        if RAW not in files or not isinstance(raw_state(files[RAW]), list):
            print(f"BAD: config v2 trusts {RAW}, which holds no CA certificate")
            bad = True
    if bad:
        sys.exit(1)


def make(a):
    if a.version == 1:
        blob, what = build(CONFIG), "v1: cleartext allowed to every host"
    else:
        if not a.ca:
            sys.exit("make v2 needs --ca FILE (the CA bundle from rr3_ca.py bundle)")
        data = open(a.ca, "rb").read()
        certs = pem_certs(data)
        if not certs or len(certs) != data.count(b"-----BEGIN"):
            sys.exit(f"{a.ca}: not a PEM file of certificates only (rr3_ca.py bundle writes one)")
        for h in (a.host, a.http_host):
            if h and not re.fullmatch(r"[a-z0-9.-]{1,100}", h):
                sys.exit(f"bad host name {h!r}")
        blob = build(config_v2(a.host, a.http_host))
        what = (f"v2: https to {a.host} with our CA only, no cleartext"
                + (f" except to {a.http_host}" if a.http_host else ""))
        out = os.path.join(a.dir, RAW)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(data)
        print(f"wrote {out} ({len(data)} bytes): {len(certs)} CA certificate(s)")
        for c in certs:
            print(f"  sha256 {hashlib.sha256(c).hexdigest()}")
    for f in FILES:
        out = os.path.join(a.dir, f)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "wb").write(blob)
        print(f"wrote {out} ({len(blob)} bytes): {what}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show")
    p.add_argument("path")
    p = sub.add_parser("make")
    p.add_argument("dir")
    p.add_argument("--version", type=int, choices=(1, 2), default=VERSION)
    p.add_argument("--ca", help="v2: the CA bundle (PEM) for res/raw/keep_arcore.xml")
    p.add_argument("--host", default=HOST, help=f"v2: the host that trusts only our CAs (default {HOST})")
    p.add_argument("--http-host", help="v2: the one host still allowed plain http (default none)")
    p = sub.add_parser("check")
    p.add_argument("path")
    a = ap.parse_args()
    if a.cmd == "make":
        make(a)
    elif a.cmd == "check":
        check(a.path)
    elif zipfile.is_zipfile(a.path):
        z = zipfile.ZipFile(a.path)
        for f in FILES:
            print(f"== {f}")
            print(dump(z.read(f)) if f in z.namelist() else "(missing)")
    else:
        print(dump(open(a.path, "rb").read()))


if __name__ == "__main__":
    main()
