#!/usr/bin/env python3
"""Trust our own CA for our CC host on iOS, and only it (iOS RealRacing3
14.0.1; issue #1015, ios/analysis/ios-https.md). The trust side of https to
CC: the iOS twin of what tools/rr3_cleartext.py v2 does in the APK's
network config. Use it with rr3_ios_cc_local.py part https.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-26). Every Cloudcell request goes through one
NSURLSession whose delegate (AppleHttpSessionDelegate,
URLSession:didReceiveChallenge:completionHandler: 0x10172ec6c) trusts any
certificate for hosts ending in "cloudcell.com" or "ea.com" and leaves
every other host to the system's CAs, which don't know ours. The hook
0x10172ed40 (`ldr x3, [x19, #0x10]`, the start of that "system" branch)
becomes `b 0x1002e8af4`; the new code (asm/rr3_ios_cc_trust.s, 380 bytes +
196 bytes of data) does, for --host only:

  - the last certificate the server sent (CC's server-chain.pem: server,
    CA) must have the SHA-256 of one of our CAs (from --ca);
  - it becomes the trust's only anchor; SecTrustEvaluate checks the chain,
    the host name and the dates;
  - OK: EA's own credentialForTrust: + UseCredential (0x10172ed00);
    otherwise the challenge is cancelled (the request fails).

Every other host (the CDN on Cloudflare, ...) is handled as before.

Code space: SetupSaleCheats 0x1002e8af4..0x1002e8e10 (796 bytes; 576
used), dead only with rr3_ios_debug_menu.py part `nosales` (its only call,
0x1002e0cf0, becomes a nop). `patch` refuses a file without `nosales`
(`--restore` doesn't need it).

--ca: the CA bundle `tools/rr3_ca.py bundle` writes (PEM, main CA first,
1..4 CA certificates), the same file as rr3_cleartext.py v2's. No default:
the tool refuses to patch without our real CAs. --host: default
servers.example.org (1..63 characters).

`patches` entry: cc-trust=HOST,FP8,FP8 (the first 8 hex digits of each CA's
SHA-256 fingerprint, as `rr3_ca.py show` prints it).

Usage:
  rr3_ios_cc_trust.py check EXE
  rr3_ios_cc_trust.py patch IN OUT --ca BUNDLE [--host HOST] [--restore]
"""
import base64
import hashlib
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402
import rr3_ios_debug_menu as dm  # noqa: E402  (part nosales frees the cave)
import rr3_ios_cc_local as cc  # noqa: E402  (part https: what this tool is for)

NAME = "cc-trust"
VERSION = "1.0"
REQUIRES = ["debug-menu nosales"]

SITE = 0x10172ED40                     # ldr x3, [x19, #0x10]: the "system's CAs" branch
SITE_I00 = bytes.fromhex("630a40f9")
CAVE = 0x1002E8AF4                     # SetupSaleCheats (dead with nosales)
CAVE_END = 0x1002E8E10
HOST_AT, COUNT_AT, FPS_AT = 0x1002E8C70, 0x1002E8CB0, 0x1002E8CB4
HOST_MAX, FPS_MAX = 63, 4
RET_DEFAULT, RET_CRED, RET_HANDLER = 0x10172ED44, 0x10172ED00, 0x10172ED30
DEFAULT_HOST = "servers.example.org"


def b(at, to):
    return struct.pack("<I", 0x14000000 | (((to - at) >> 2) & 0x3FFFFFF))


# asm/rr3_ios_cc_trust.s linked at 0x1002e8af4 (build line there): the code only
CODE = bytes.fromhex(
    "f85fb9a9fa6701a9fd7b02a9fd830091e00314aa66148094f50300aa600a00b4"
    "a34a7f94200a00b491517e94e00900b4610a00107d297e9480090035e00315aa"
    "8b5b8094200800b4f60300aaf11e7e941f0800f1ab070054010400d1e00316aa"
    "e91e7e94200700b4f70300aaa11e7e94c00600b4f80300aad5ac7f94f90300aa"
    "e00318aa32997e94e103192ae20301915d1a7e94e00318aa301b7e9438090010"
    "f908001839050034e0030191e10318aa020480d281267e948000003418830091"
    "39070051f8ffff17f71f00f9000080d2e1e30091220080d2634301b063b047f9"
    "611a7e94200300b4f80300aae10300aae00316aaca1e7e94e00316aa21008052"
    "ca1e7e94ff3300b9e00316aae1c30091ba1e7e94f903002ae00318aa0f1b7e94"
    "59010035e83340b91f050071600000541f110071a1000054fd7b42a9fa6741a9"
    "f85fc7a832185114fd7b42a9fa6741a9f85fc7a8630a40f9e00313aa41008052"
    "020080d236185114fd7b42a9fa6741a9f85fc7a8630a40f936185114")
IMAGE_LEN = FPS_AT + 32 * FPS_MAX - CAVE          # code + host + count + 4 fingerprints
# i00's SetupSaleCheats, the first IMAGE_LEN bytes (written back by --restore)
CAVE_I00 = bytes.fromhex(
    "ff4303d1f85f09a9f6570aa9f44f0ba9fd7b0ca9fd030391f30300aa684301d0"
    "081145f9080140f9a8831cf8c8008052e81f0139762a8c5296adac72f63300b9"
    "778e8f52f76b0079ffdb0039e1c30091ea2100941504805200048052f7207e94"
    "f40300aae00f00f9c80201d000c1c23de003803de003823c160000b917080079"
    "081501b008410e910001c03d0060803c080940f9086001f81f78003968450190"
    "08c13d91a8cf3aa9a86301d1a8031cf86845019008c13f91f6230191e82700f9"
    "f63300f9e1630091a26301d1e3230191e00313aa6b010094e03340f91f0016eb"
    "60000054a00000b415058052080040f9086975f800013fd6a0035cf8a86301d1"
    "1f0008eb80000054e00000b4080580520200001408048052090040f9286968f8"
    "00013fd6e00314aabb207e941504805200048052c1207e94f40300aae00f00f9"
    "e003c03de003823c682a8c5288adac72080000b9688e8f5208080079081501b0"
    "08a50e910001c03d0060803c080940f9086001f81f780039684501b008c10191"
    "a8cf3aa9a86301d1a8031cf8684501b008c10391f6230191e82700f9f63300f9"
    "e1630091a26301d1e3230191e00313aa34010094e03340f91f0016eb60000054"
    "a00000b415058052080040f9086975f800013fd6a0035cf8a86301d11f0008eb"
    "80000054e00000b4080580520200001408048052090040f9286968f800013fd6"
    "e00314aa84207e94200380528b207e94f40300aae00f00f9c80201d00009c33d"
    "e003823c682a8c5288adac72080000b9688e8f5208080079e80d8052082c0079")
assert len(CODE) == HOST_AT - CAVE == 380 and IMAGE_LEN == 576 and CAVE + IMAGE_LEN <= CAVE_END
assert len(CAVE_I00) == IMAGE_LEN
assert CODE[0x144:0x148] == b(CAVE + 0x144, RET_CRED) and CODE[0x164:0x168] == b(CAVE + 0x164, RET_HANDLER)
assert CODE[0x178:0x17c] == b(CAVE + 0x178, RET_DEFAULT)
HOOK = b(SITE, CAVE)

PEM_RE = re.compile(rb"-----BEGIN CERTIFICATE-----\s+([A-Za-z0-9+/=\s]+?)-----END CERTIFICATE-----")


def ca_fingerprints(path):
    """SHA-256 of each CA certificate (DER) in a PEM bundle; refuses anything else."""
    if not path:
        raise SystemExit("--ca BUNDLE is needed (our CA certificates, from tools/rr3_ca.py bundle)")
    data = open(path, "rb").read()
    ders = []
    for m in PEM_RE.finditer(data):
        try:
            der = base64.b64decode(b"".join(m.group(1).split()), validate=True)
        except ValueError:
            raise SystemExit(f"{path}: a certificate isn't valid base64")
        ders.append(der)
    if not 1 <= len(ders) <= FPS_MAX:
        raise SystemExit(f"{path}: {len(ders)} certificates; 1..{FPS_MAX} CA certificates expected")
    try:
        from cryptography import x509
    except ImportError:
        raise SystemExit("the cryptography package is needed to check --ca (pip install cryptography)")
    for der in ders:
        try:
            cert = x509.load_der_x509_certificate(der)
            ca = cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
        except Exception:                                   # noqa: BLE001 (no extension, bad DER)
            ca = False
        if not ca:
            raise SystemExit(f"{path}: not a CA certificate (BasicConstraints CA:TRUE needed)")
    return [hashlib.sha256(der).digest() for der in ders]


def data_image(host, fps):
    hb = c.check_host(host, HOST_MAX)
    return hb.ljust(64, b"\0") + struct.pack("<I", len(fps)) + b"".join(fps).ljust(32 * FPS_MAX, b"\0")


def read_data(d):
    """(host, [fingerprints]) from a patched cave, None if the data isn't ours."""
    raw = c.get(d, HOST_AT, 64)
    host = raw.split(b"\0", 1)[0]
    n = struct.unpack("<I", c.get(d, COUNT_AT, 4))[0]
    if not host or raw[len(host):] != bytes(64 - len(host)) or not 1 <= n <= FPS_MAX:
        return None
    fps = [c.get(d, FPS_AT + 32 * i, 32) for i in range(n)]
    if c.get(d, FPS_AT + 32 * n, 32 * (FPS_MAX - n)) != bytes(32 * (FPS_MAX - n)):
        return None
    return host.decode("ascii", "replace"), fps


def nosales(d):
    return dm.PARTS["nosales"].state(d)[0] == "patched"


class Trust:
    def __init__(self):
        self.sites = [(SITE, SITE_I00, HOOK), (CAVE, CAVE_I00, CODE)]

    def state(self, d):
        site, cave = c.get(d, SITE, 4), c.get(d, CAVE, IMAGE_LEN)
        if site == SITE_I00 and cave == CAVE_I00:
            return "original", None
        if site == HOOK and cave[:len(CODE)] == CODE:
            got = read_data(d)
            if got:
                host, fps = got
                return "patched", ",".join([host] + [f.hex()[:8] for f in fps])
        return "unknown", None

    def apply(self, d, a, restore):
        if restore:
            c.put(d, SITE, SITE_I00)
            c.put(d, CAVE, CAVE_I00)
            return
        if not nosales(d):
            raise SystemExit("cc-trust needs rr3_ios_debug_menu.py part nosales (its cave is SetupSaleCheats, "
                             "dead only then): patch the debug menu first")
        fps = ca_fingerprints(getattr(a, "ca", None))
        img = CODE + data_image(getattr(a, "host", None) or DEFAULT_HOST, fps)
        c.put(d, CAVE, img)
        c.put(d, SITE, HOOK)

    def plant(self, d):
        c.put(d, SITE, SITE_I00)
        c.put(d, CAVE, CAVE_I00)

    def end(self):
        return max(SITE + 4, CAVE + IMAGE_LEN)


PARTS = {"cc-trust": Trust()}
DEFAULT_PARTS = list(PARTS)


def problems(d):
    """https to CC without this tool fails every sync; this tool without nosales runs into live code."""
    out = []
    https = cc.PARTS["https"].state(d)[0] == "patched"
    st = PARTS["cc-trust"].state(d)[0]
    if https and st != "patched":
        out.append("cc-local https without cc-trust: iOS doesn't trust our CA, every sync fails "
                   "(rr3_ios_cc_trust.py)")
    if st == "patched" and not nosales(d):
        out.append("cc-trust without debug-menu nosales: SetupSaleCheats is called again and runs cc-trust's "
                   "code (crash)")
    return out


def add_args(p):
    p.add_argument("--ca", help="our CA bundle (PEM, from tools/rr3_ca.py bundle; 1..4 CAs, main first)")
    p.add_argument("--host", default=DEFAULT_HOST, help=f"the CC host to pin (default {DEFAULT_HOST})")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
