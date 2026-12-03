#!/usr/bin/env python3
"""Community screen on iOS: our links and labels (RealRacing3 14.0.1). The
iOS twin of tools/rr3_community.py v2 (issue #145; v2 Party Play #126).
Every byte: ios/docs/details/ios-patch-details.md (rr3_ios_community.py).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-10, i07): community v2 (= Android v2), default;
`--community-version 1` writes v1 (= Android v1: Invite hidden). `check`
knows both (`community`, `community@v2`). Not tested on an iPhone.

`--site-url` (2026-12-02, #1366, as Android's rr3_community.py
--site-url): another site for Visit the PRR website, at most 47
characters. Not a new patch version: the default writes the same bytes.
Another URL goes in the slot's free tail 0x102b52510..0x102b52540 (after
v2's code; 48 bytes, its zero included) and the website stub's
`adr x9` / `mov x10, #len` (cave +0x0c, +0x10) point at it; the default
URL's place in the code is zeroed. `patches` reads `community@v2 url=URL`
(v1: `community url=URL`); the default entries are unchanged.

Decided by Tom (2026-11-09), as on Android. Every link opens in the
phone's browser (cc::LaunchExternalBrowser 0x10170a87c, the iOS twin of
Android 0x1cbc61c), not logged in, after the screen's own connection check:

  Button (widget id)                  Label                        Link
  Like us on Facebook (0x4e3a)        Join the Facebook community  https://www.facebook.com/share/g/1KJpECnfwj/
  Get Support (0x5254d3ea)            Real Racing 3 on Reddit      https://www.reddit.com/r/RealRacing3/
  Invite Facebook Friends (0x4e3d)    v2: Party Play               opens PartyPlayLocalScreen
                                      (v1: hidden, unused)
  Follow us on Twitter (0x4e43)       unchanged                    https://x.com/RR3PR3official
  Subscribe to our YouTube (0x4e45)   unchanged                    https://www.youtube.com/@ProjectRessurection-3
  Follow us on Instagram (0x5fd172e8) Join our Discord             https://discord.gg/project-resurrection-official-server-1482888689854971997
  Visit the R3 Website (0x5fd172f0)   Visit the PRR website        https://site.example.org/

The EA Help logo above Get Support (0x4e40) is hidden. The iOS click
handler has the same seven cases (same ids); the label and logo ids are
Android's layout's (the iOS CommunityScreen.gui is in the IPA, not read):
a missing child is skipped, nothing else happens.

The Community click handler is 0x100223ad4 (CommunityScreen vtable
0x102b7e528 slot +0x2b8), its setup 0x100224388 (slot +0x210). Android
writes in place in EA Help code it no longer reaches; here every game site
is one word and the new code is in the cave 0x102b52200..0x102b52540
(ios/tools/asm/rr3_ios_community.s, v1 752 bytes, v2 784 bytes; the slot
ended at 0x102b52a00 until 2026-11-26, when its unused tail went to
rr3_ios_omp_league.py and rr3_ios_omp_leaguecard.py):

  0x100223d60 / 0x100223cc0 / 0x100223c00 / 0x100223e00 / 0x100223b78 /
  0x100223ea0  Facebook / R3 Website / Twitter / YouTube / Get Support /
               Instagram, the first instruction after the case's check ->
               `b` its stub: long std::string over our URL at x29-0x80,
               bl 0x10170a87c, b 0x100224208 (the handler's exit).
  0x100223f48  v2: Invite's case, its first instruction `mov w0,#1` ->
               `b pp`: OpenScreen(this->+0x138, "PartyPlayLocalScreen")
               (0x1007a5cb8, name 0x10257707b), b exit. No connection check.
  0x100224408  setup: `bl 0x100537b54` (hides the support ticket dot) ->
               `bl com_hook` (same call, then labels and hides).

Usage:
  rr3_ios_community.py check EXE
  rr3_ios_community.py patch IN OUT [--community-version 1|2] [--site-url URL] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import rr3_ios_common as c  # noqa: E402
import rr3_url_slot as U  # noqa: E402  (tools/: the URL checks shared with Android)

NAME = "community"
VERSION = "1.0"
LATEST = 2
VERSIONS = (1, 2)
CAVE, SLOT_END = 0x102B52200, 0x102B52540   # was 0x102b52a00; the tail went to the league ports (2026-11-26)
EXIT = 0x100224208
URLS = {
    "fb": "https://www.facebook.com/share/g/1KJpECnfwj/",
    "web": "https://site.example.org/",
    "tw": "https://x.com/RR3PR3official",
    "yt": "https://www.youtube.com/@ProjectRessurection-3",
    "sup": "https://www.reddit.com/r/RealRacing3/",
    "dc": "https://discord.gg/project-resurrection-official-server-1482888689854971997",
}
LABELS = {0x4E32: "Join the Facebook community", 0x4E34: "Real Racing 3 on Reddit",
          0x5FD17249: "Join our Discord", 0x5FD1724C: "Visit the PRR website"}
LABELS_V2 = {**LABELS, 0x4E3E: "Party Play"}
# ios/tools/asm/rr3_ios_community.s linked at 0x102b52200 (build line there);
# v1 md5 65a60f8aca4bbb67172e9e9fde690bdd, v2 (--defsym=V2=1) md5 1c8fbc425956706ef52d52040833c832
CODE_V1 = bytes.fromhex(
    "890c00108a0580d211000014890d00302a0380d20e000014e90d00708a0380d2"
    "0b000014890e0010ca0580d208000014890f0070aa0480d20500001469100030"
    "6a0980d202000014f0475b17081080d2080141b2a92b38a9a80319f8a00302d1"
    "87e1ae97e9475b17fd7bbfa9fd03009139966797e00313aa41c68952c2100030"
    "17000094e00313aa81c689522211003013000094e00313aa21498e5221faab72"
    "421100300e000094e00313aa81498e5221faab722211005009000094e00313aa"
    "01c8895228000094e00313aaa1c7895225000094fd7bc1a8c0035fd6fd7bbca9"
    "fd030091e20b00f9080040f9081540f9e2031f2ae3031f2a00013fd6000300b4"
    "610300b021c00e91820300b042a00e91e3031faa3c7bdc97200200b4e00f00f9"
    "ff7f02a9ff1b00f9e0830091e10b40f99a79dc97e00f40f90940447908884839"
    "224108aae18300915e426797e8df403968003836e01340f9ec7adc97fd7bc4a8"
    "c0035fd6fd7bbfa9fd030091080040f9081540f9e2031f2ae3031f2a00013fd6"
    "fd7bc1a8400000b432ba6617c0035fd668747470733a2f2f7777772e66616365"
    "626f6f6b2e636f6d2f73686172652f672f314b4a7045436e66776a2f00687474"
    "70733a2f2f707272332e646576656c36302e6e65742f0068747470733a2f2f78"
    "2e636f6d2f5252335052336f6666696369616c0068747470733a2f2f7777772e"
    "796f75747562652e636f6d2f4050726f6a656374526573737572656374696f6e"
    "2d330068747470733a2f2f7777772e7265646469742e636f6d2f722f5265616c"
    "526163696e67332f0068747470733a2f2f646973636f72642e67672f70726f6a"
    "6563742d726573757272656374696f6e2d6f6666696369616c2d736572766572"
    "2d31343832383838363839383534393731393937004a6f696e20746865204661"
    "6365626f6f6b20636f6d6d756e697479005265616c20526163696e672033206f"
    "6e20526564646974004a6f696e206f757220446973636f726400566973697420"
    "74686520505252207765627369746500")
CODE_V2 = bytes.fromhex(
    "290d00108a0580d215000014290e00302a0380d212000014890e00708a0380d2"
    "0f000014290f0010ca0580d20c00001429100070aa0480d20900001409110030"
    "6a0980d206000014609e40f921d1ffb021ec0191994e7197ec475b17081080d2"
    "080141b2a92b38a9a80319f8a00302d183e1ae97e5475b17fd7bbfa9fd030091"
    "35966797e00313aa41c68952e210003018000094e00313aa81c6895242110030"
    "14000094e00313aa21498e5221faab72621100300f000094e00313aa81498e52"
    "21faab72421100500a000094e00313aa01c8895229000094e00313aac1c78952"
    "2211001003000094fd7bc1a8c0035fd6fd7bbca9fd030091e20b00f9080040f9"
    "081540f9e2031f2ae3031f2a00013fd6000300b4610300b021c00e91820300b0"
    "42a00e91e3031faa377bdc97200200b4e00f00f9ff7f02a9ff1b00f9e0830091"
    "e10b40f99579dc97e00f40f90940447908884839224108aae183009159426797"
    "e8df403968003836e01340f9e77adc97fd7bc4a8c0035fd6fd7bbfa9fd030091"
    "080040f9081540f9e2031f2ae3031f2a00013fd6fd7bc1a8400000b42dba6617"
    "c0035fd668747470733a2f2f7777772e66616365626f6f6b2e636f6d2f736861"
    "72652f672f314b4a7045436e66776a2f0068747470733a2f2f707272332e6465"
    "76656c36302e6e65742f0068747470733a2f2f782e636f6d2f5252335052336f"
    "6666696369616c0068747470733a2f2f7777772e796f75747562652e636f6d2f"
    "4050726f6a656374526573737572656374696f6e2d330068747470733a2f2f77"
    "77772e7265646469742e636f6d2f722f5265616c526163696e67332f00687474"
    "70733a2f2f646973636f72642e67672f70726f6a6563742d7265737572726563"
    "74696f6e2d6f6666696369616c2d7365727665722d3134383238383836383938"
    "3534393731393937004a6f696e207468652046616365626f6f6b20636f6d6d75"
    "6e697479005265616c20526163696e672033206f6e20526564646974004a6f69"
    "6e206f757220446973636f726400566973697420746865205052522077656273"
    "69746500506172747920506c61790000")
assert len(CODE_V1) == 752 and len(CODE_V2) == 784 and CAVE + len(CODE_V2) <= SLOT_END
# stub offsets in the cave (the same in v1 and v2), com_hook per version
STUB = {"fb": 0x00, "web": 0x0C, "tw": 0x18, "yt": 0x24, "sup": 0x30, "dc": 0x3C, "pp": 0x48}
COM_HOOK = {1: CAVE + 0x68, 2: CAVE + 0x78}
OPEN_SCREEN, PP_NAME = 0x1007A5CB8, 0x10257707B   # "PartyPlayLocalScreen"
for k, u in URLS.items():
    assert u.encode() + b"\0" in CODE_V1 and u.encode() + b"\0" in CODE_V2, k
for t in LABELS.values():
    assert t.encode() + b"\0" in CODE_V1
assert b"Party Play\0" in CODE_V2 and b"Party Play\0" not in CODE_V1


# --site-url: the website stub (cave +0x0c: adr x9, url; mov x10, #len) and
# the URL slot after v2's code, up to the slot's end
WEB_ADR, WEB_MOV = 0x0C, 0x10
URL_AT = CAVE + len(CODE_V2)                        # 0x102b52510
URL_SIZE = SLOT_END - URL_AT                        # 48
WEB_URL_MAX = URL_SIZE - 1                          # 47
assert URL_AT == 0x102B52510 and URL_SIZE == 48
for _code in (CODE_V1, CODE_V2):
    assert _code[WEB_ADR:WEB_ADR + 4] == struct.pack(
        "<I", U.adr_x(9, CAVE + WEB_ADR, CAVE + _code.find(URLS["web"].encode() + b"\0")))
    assert _code[WEB_MOV:WEB_MOV + 4] == struct.pack("<I", U.movz_x(10, len(URLS["web"])))


def check_url(url):
    """url as bytes (SystemExit with the reason if the slot can't take it)."""
    try:
        return U.check_url(url, WEB_URL_MAX, "--site-url")
    except ValueError as e:
        raise SystemExit(str(e))


def code_for(v, url=URLS["web"]):
    """(cave code, URL slot) of version v for the website url."""
    code = CODE_V2 if v >= 2 else CODE_V1
    if url == URLS["web"]:
        return code, bytes(URL_SIZE)
    raw, b = check_url(url), bytearray(code)
    at = code.find(URLS["web"].encode() + b"\0")
    b[at:at + len(URLS["web"]) + 1] = bytes(len(URLS["web"]) + 1)
    b[WEB_ADR:WEB_ADR + 4] = struct.pack("<I", U.adr_x(9, CAVE + WEB_ADR, URL_AT))
    b[WEB_MOV:WEB_MOV + 4] = struct.pack("<I", U.movz_x(10, len(raw)))
    return bytes(b), U.slot(raw, URL_SIZE)


def web_url(d):
    """The website URL of a patched file: the default, another one in the
    URL slot, or None when the slot holds something else."""
    if c.get(d, URL_AT, URL_SIZE) == bytes(URL_SIZE):
        return URLS["web"]
    url = U.read(d, c.off(URL_AT), URL_SIZE)
    try:
        return url if url and url != URLS["web"] and check_url(url) else None
    except SystemExit:
        return None


def branch(src, dst, link=False):
    """b / bl from src to dst (both in the 128 MB range)."""
    d = (dst - src) >> 2
    assert -(1 << 25) <= d < (1 << 25) and not (dst - src) & 3
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (d & 0x3FFFFFF))


STP = bytes.fromhex("bf7f38a9")        # stp xzr, xzr, [x29, #-0x80]
# (name, address, i00 bytes): the case sites, after each case's check
CASES = [
    ("fb", 0x100223D60, STP),                       # Like us on Facebook (0x4e3a)
    ("web", 0x100223CC0, STP),                      # Visit the R3 Website (0x5fd172f0)
    ("tw", 0x100223C00, STP),                       # Follow us on Twitter (0x4e43)
    ("yt", 0x100223E00, STP),                       # Subscribe to our YouTube (0x4e45)
    ("sup", 0x100223B78, bytes.fromhex("888101d0")),  # Get Support (0x5254d3ea): adrp x8, 0x103255000
    ("dc", 0x100223EA0, STP),                       # Follow us on Instagram (0x5fd172e8)
]
INVITE = 0x100223F48, bytes.fromhex("20008052")     # Invite (0x4e3d) case: mov w0, #1
SETUP = 0x100224408, bytes.fromhex("d34d0c94")      # bl 0x100537b54 (hide the ticket dot)
REQUIRES = []                                       # the cave needs no other tool


def sites(v, url=URLS["web"]):
    code, tail = code_for(v, url)
    ss = [(a, o, branch(a, CAVE + STUB[k])) for k, a, o in CASES]
    ss.append((SETUP[0], SETUP[1], branch(SETUP[0], COM_HOOK[v], True)))
    if v >= 2:
        ss.append((INVITE[0], INVITE[1], branch(INVITE[0], CAVE + STUB["pp"])))
    ss.append((CAVE, bytes(len(CODE_V2)), code + bytes(len(CODE_V2) - len(code))))
    ss.append((URL_AT, bytes(URL_SIZE), tail))
    return ss


class Community:
    def __init__(self):
        self.sites = sites(LATEST)                  # every address any version writes

    def state(self, d):
        if all(c.get(d, a, len(o)) == o for a, o, _ in self.sites):
            return "original", None
        url = web_url(d)
        for v in (2, 1):
            on = sites(v, url) if url else []
            if on and all(c.get(d, a, len(n)) == n for a, _, n in on) and \
                    (v >= 2 or c.get(d, INVITE[0], 4) == INVITE[1]):
                det = ("" if v == 1 else f"@v{v}") + ("" if url == URLS["web"] else f" url={url}")
                return "patched", det or None
        return "unknown", None

    def apply(self, d, a, restore):
        v = getattr(a, "community_version", None) or LATEST
        if v not in VERSIONS:
            raise SystemExit("--community-version must be 1 or 2")
        new = sites(v, getattr(a, "site_url", None) or URLS["web"])     # checks the URL first
        for at, o, _ in self.sites:
            c.put(d, at, o)
        if not restore:
            for at, _, n in new:
                c.put(d, at, n)

    def plant(self, d):
        for at, o, _ in self.sites:
            c.put(d, at, o)

    def end(self):
        return max(at + len(o) for at, o, _ in self.sites)


PARTS = {"community": Community()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--community-version", type=int, choices=VERSIONS, default=LATEST,
                   help=f"1 = Invite Facebook Friends hidden (Android v1); 2 = Invite opens "
                        f"Party Play (Android v2; default {LATEST})")
    p.add_argument("--site-url", default=URLS["web"],
                   help=f"the page Visit the PRR website opens (default {URLS['web']}; at most "
                        f"{WEB_URL_MAX} characters)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
