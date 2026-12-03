#!/usr/bin/env python3
"""Checks tools/rr3_cleartext.py (no game files needed, no extra packages):
- `make --version 1` still writes the v1 config byte for byte (md5 of the
  460-byte file from b20 on) and `check` calls it v1;
- `make` (v2, #1015) with a CA bundle writes both XML files and
  res/raw/keep_arcore.xml; the XML reads back as: base-config no
  cleartext + system CAs, a domain-config for servers.example.org
  (includeSubdomains false, the host as element text) trusting
  `certificates src` = a typed reference (type 0x01) to 0x7f110006;
  `check` calls it "v2 servers.example.org" and lists the certificates;
- `--http-host` (same host, or another one) is written and recognised;
- the develified config (cleartext to 127.0.0.1 only) reads as
  develified, the develified keep marker as develified;
- `check` fails for a v2 config whose keep_arcore.xml holds no
  certificate; `make` refuses a missing or non-PEM --ca.
With a path to a resources.arsc (e.g. from develified.apk or a PRR APK) as
the first argument, it also checks that 0x7f110006 is
res/raw/keep_arcore.xml and 0x7f15000a res/xml/network_security_config.xml.

Not shown here: that Android accepts the config and our CA (b62 test).

Usage: python3 tools/tests/rr3_cleartext_test.py [resources.arsc]
"""
import hashlib
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cleartext as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_cleartext.py")
V1_MD5 = "e0f222fb3e2dfc523548dd3fdd84c0cb"
# Two made-up "certificates": DER SEQUENCEs, enough for the tool's PEM check.
FAKE = (b"-----BEGIN CERTIFICATE-----\nMAMCAQE=\n-----END CERTIFICATE-----\n"
        b"-----BEGIN CERTIFICATE-----\nMAMCAQI=\n-----END CERTIFICATE-----\n")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def attrs(blob, element):
    """[(name, type, data)] of the first start tag named element."""
    o, pool = 8, []
    while o < len(blob):
        t, hs, size = struct.unpack_from("<HHI", blob, o)
        if t == 1:
            pool = T.read_pool(blob, o)
        elif t == 0x0102 and pool[struct.unpack_from("<i", blob, o + 20)[0]] == element:
            _, ast, asz, cnt = struct.unpack_from("<iHHH", blob, o + 20)
            out = []
            for i in range(cnt):
                _, an, _, _, _, vt, vd = struct.unpack_from("<iiiHBBI", blob, o + 16 + ast + i * asz)
                out.append((pool[an], vt, vd))
            return out
        o += size
    return None


d = tempfile.mkdtemp()

# v1 unchanged
v1 = os.path.join(d, "v1")
run("make", v1, "--version", "1")
for f in T.FILES:
    assert hashlib.md5(open(os.path.join(v1, f), "rb").read()).hexdigest() == V1_MD5
assert not os.path.exists(os.path.join(v1, T.RAW))
r = run("check", v1)
assert "network_security_config.xml: v1" in r.stdout and f"{T.RAW}: missing" in r.stdout, r.stdout

# v2
bundle = os.path.join(d, "bundle.pem")
open(bundle, "wb").write(FAKE)
v2 = os.path.join(d, "v2")
r = run("make", v2, "--ca", bundle)
assert "2 CA certificate(s)" in r.stdout, r.stdout
assert open(os.path.join(v2, T.RAW), "rb").read() == FAKE
blob = open(os.path.join(v2, T.FILES[0]), "rb").read()
assert blob == open(os.path.join(v2, T.FILES[1]), "rb").read()
text = T.dump(blob)
expect = """<network-security-config>
  <base-config cleartextTrafficPermitted="false">
    <trust-anchors>
      <certificates src="system">
      </certificates>
    </trust-anchors>
  </base-config>
  <domain-config>
    <domain includeSubdomains="false">
      servers.example.org
    </domain>
    <trust-anchors>
      <certificates src="@7F110006">
      </certificates>
    </trust-anchors>
  </domain-config>
</network-security-config>"""
assert text == expect, text
assert attrs(blob, "base-config") == [("cleartextTrafficPermitted", T.T_BOOL, 0)]
assert attrs(blob, "domain") == [("includeSubdomains", T.T_BOOL, 0)]
src = [a for a in attrs(blob, "domain-config") or []]
assert src == [], src                                    # no cleartext on our host by default
# the second <certificates> is ours: find it by scanning for the reference
assert struct.pack("<HBBI", 8, 0, T.T_REF, T.RAW_ID) in blob
r = run("check", v2)
assert "network_security_config.xml: v2 servers.example.org\n" in r.stdout, r.stdout
assert f"{T.RAW}: 2 CA certificate(s)" in r.stdout
for c in T.pem_certs(FAKE):
    assert hashlib.sha256(c).hexdigest() in r.stdout

# --http-host: same host (cleartext on our domain-config) and another host
for http, want in (("servers.example.org", "v2 servers.example.org http servers.example.org"),
                   ("old.example.org", "v2 servers.example.org http old.example.org")):
    out = os.path.join(d, "h-" + http)
    run("make", out, "--ca", bundle, "--http-host", http)
    b = open(os.path.join(out, T.FILES[0]), "rb").read()
    assert T.config_state(b) == want, (T.config_state(b), T.dump(b))
    assert ("cleartextTrafficPermitted", T.T_BOOL, 0xFFFFFFFF) in attrs(b, "domain-config") or http != T.HOST

# develified config and keep marker
dev = ("network-security-config", [], [
    ("domain-config", [("cleartextTrafficPermitted", T.T_BOOL, 0xFFFFFFFF)], [
        ("domain", [("includeSubdomains", T.T_BOOL, 0xFFFFFFFF)], ["127.0.0.1"])])])
assert T.config_state(T.build(dev)) == "develified"
assert T.raw_state(T.RAW_DEVELIFIED) == "develified"
assert T.raw_state(b"not a certificate") is None

# check fails: v2 config with the develified keep marker
bad = os.path.join(d, "bad")
run("make", bad, "--ca", bundle)
open(os.path.join(bad, T.RAW), "wb").write(T.RAW_DEVELIFIED)
r = run("check", bad, ok=False)
assert "holds no CA certificate" in r.stdout, r.stdout

# make refuses a missing or bad --ca
run("make", os.path.join(d, "x"), ok=False)
junk = os.path.join(d, "junk.pem")
open(junk, "wb").write(b"-----BEGIN PRIVATE KEY-----\nMAMCAQE=\n-----END PRIVATE KEY-----\n")
assert "not a PEM file of certificates" in run("make", os.path.join(d, "y"), "--ca", junk, ok=False).stderr

if len(sys.argv) > 1:
    arsc = open(sys.argv[1], "rb").read()
    assert T.arsc_raw_path(arsc, T.RAW_ID) == T.RAW
    assert T.arsc_raw_path(arsc, 0x7F15000A) == T.FILES[0]
    print("resources.arsc: 0x7f110006 and 0x7f15000a ok")
else:
    print("(no resources.arsc given: resource id check skipped)")

print("rr3_cleartext_test: all checks passed")
