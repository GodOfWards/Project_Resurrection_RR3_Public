#!/usr/bin/env python3
"""Which LTS (limited-time series) records the game opens on iOS
(RealRacing3 14.0.1). iOS only. Every byte: ios/docs/details/
ios-patch-details.md sections 37 (v1) and 76 (v2).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-26, issue #544): v2, `lts-filter@v2`, the default.
Every LTS record goes on, as on Android, except the 7 series whose art no
iOS asset list names (SKIP below). Not tested on an iPhone.
Version 1.0 (2026-11-12, issues #544, #400): v1, `lts-filter`, Simon's
i09 edit (`--version 1` writes it). Only the 188 folders in TABLE_V1 go
on. Simon's test on i09: the LTS start-up download (1.2 GB / 274 MB,
stalling on art our iOS packs lacked) is gone; a series on the list
downloads its art and plays (Senna drag race, 309 MB).

Why v2: v1 left out 171 old series because their iOS packs weren't hosted
(225 of the 1,179 iOS lists returned 404; the start-up download stalled on
them). The full iOS pack set now builds every one of the 1,179 lists from
EA's own iOS lists (md5 of the IPA's list = the pack name), so the IPA's
lists are enough and the series can open as on Android, once devel's
upload is live. Left out are only the 7 folders with no iOS list (their
art can't be downloaded on iOS): the 2 rookie mini series, which have an
Android list only, and 5 with no LTS list on either side (Android has their
art in asset_list_base_gui). Research: ios/analysis/ios-lts-art.md.

One part, two versions (same hook, same cave address, same hash):
  0x1002e8794  `ldr w8, [x0]` (the record's type, in the loop over LTS
               records at 0x1002e8754..) -> `b 0x102b53300`
  0x102b53300  v2: 240 bytes (ios/tools/asm/rr3_ios_lts_filter.s): 168
               bytes of code, the FNV-1a-64 offset basis and prime, a
               SKIP table of 7 u64 hashes. v1: 1,688 bytes
               (asm/rr3_ios_lts_filter_v1.s), the same layout with a KEEP
               table of 188 hashes.
  A record of type 2 goes on as before. Any other record: the basename of
  its folder string (record +0x20, an Apple libc++ std::string; the text
  after the last '/' or '\\') is lowercased (A-Z only) and hashed with
  FNV-1a-64. v2: in the table -> skipped (b 0x1002e8754, the loop's next
  record), else it goes on (back to 0x1002e8798, `cmp w8, #1`, w8 = its
  type); an empty folder goes on. v1: in the table -> goes on, else (and
  an empty folder) skipped.
The tool's slot is 0x102b53300..0x102b539a0 (rr3_ios_graphics.py's starts
at 0x102b539a0). Every version's image covers v1's 1,688 bytes: v2 writes
zeros after its 240.

Usage:
  rr3_ios_lts_filter.py check EXE
  rr3_ios_lts_filter.py patch IN OUT [--version 1|2] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "lts-filter"
VERSION = "1.1"
LATEST = 2
HOOK = 0x1002E8794
CAVE = 0x102B53300
CAVE_END = 0x102B539A0                 # rr3_ios_graphics.py's slot starts here
FNV_BASIS, FNV_PRIME = 0xCBF29CE484222325, 0x100000001B3
HOOK_I00 = bytes.fromhex("080040b9")   # ldr w8, [x0]
HOOK_NEW = bytes.fromhex("dbaaa114")   # b 0x102b53300
# v1: ios/tools/asm/rr3_ios_lts_filter_v1.s at CAVE (Simon's bytes from i09, 2026-11-12)
CODE_V1 = bytes.fromhex(
    "080040b91f090071c00400540bdc8039098000910c3442a97f0100f189b1899a"
    "aab18b9a0a0400b42b010a8bec030baa9f0109ebe00000548dfd5f38bfbd0071"
    "60000054bf71017141ffff54890500913f010beb820200548e020058af020058"
    "2d154038b00501511f6a0071b1011b322d328d1ace010dcace7d0f9b3f010beb"
    "03ffff54a90100102a8117913f010aeba20000542b8540f87f010eeb81ffff54"
    "fe545e17ec545e17")
# v2: ios/tools/asm/rr3_ios_lts_filter.s at CAVE (2026-11-26)
CODE_V2 = bytes.fromhex(
    "080040b91f090071e00400540bdc8039098000910c3442a97f0100f189b1899a"
    "aab18b9a0a0400b42b010a8bec030baa9f0109ebe00000548dfd5f38bfbd0071"
    "60000054bf71017141ffff54890500913f010beb820200548e020058af020058"
    "2d154038b00501511f6a0071b1011b322d328d1ace010dcace7d0f9b3f010beb"
    "03ffff54a90100102ae100913f010aeba20000542b8540f87f010eeb81ffff54"
    "ed545e17fd545e17")
CODE = CODE_V2
TABLE_V1 = [
    0x00555f4be6b5802b, 0x00ec428d00a6653d, 0x01b64cf072cda5d6,
    0x01df9b679cd2d4f6, 0x04807db0afc7641e, 0x06b05ef9f8a568b6,
    0x0772ee7e4257006a, 0x0976036786382447, 0x09df8478dda4677a,
    0x0bb2004f7eb21511, 0x11362c97394ae5a5, 0x14f7a200680b3bad,
    0x179d2f286cd8f1c5, 0x1950d0b38d23f8ee, 0x19c662f8e09931d2,
    0x1c9aca048c087579, 0x1d0b17ba6d9606ba, 0x1f462aa3e3428d8c,
    0x206fe0093f2b7355, 0x2223f12fa52b5895, 0x2245a507e32faa3b,
    0x25458e8c0a26a669, 0x25b07e3bb887d296, 0x25ff579ede85c974,
    0x27ba64c92485c9fe, 0x2bcac41201bb1716, 0x2cfebebce7e3c2a5,
    0x305b093c01ce161a, 0x317f96dd373943fb, 0x3390161f972a74b0,
    0x3d1dcb00ab1074ce, 0x3d874a9144deca29, 0x3d8ca9399b759067,
    0x3e579ee3e4cbbc32, 0x3e67e2797b46e0b5, 0x4260e3d77b604c4d,
    0x42af77d767d552b2, 0x43fbf73d3fe8cd72, 0x448ed48fec7d25bf,
    0x468bc9e7df18f0a8, 0x4cb189fe83bdd540, 0x4cc331e296fa2d9f,
    0x4d21c9210542a12b, 0x4df683a257ceecec, 0x4ea65de19f4e8813,
    0x5051fde191e83af4, 0x51bce58be7b9d5fe, 0x5313dbb55fb2d380,
    0x5383ec19d9496820, 0x53f0dd0ea62de5ad, 0x5573fa19130e51da,
    0x55e8d73bbb6a9e75, 0x571fb7fe732c7015, 0x586ac8b1d35588c3,
    0x59b93cf82a817782, 0x5a9cd72c041f57fd, 0x5b19e21dc9a5b575,
    0x5c88cd63df94d9c3, 0x5d78750e544d8294, 0x5d991023ae24fc05,
    0x5fb9d7b83496d3cb, 0x61adcd7c50ca4e6e, 0x63a0ba9d03da1d48,
    0x63ae3a4358235e55, 0x642c0263a851f112, 0x642d1a97157d2059,
    0x6941e7b19157aab0, 0x6968ebac0354c53e, 0x6dc02c30dbad6466,
    0x6ec61a9fd67f8703, 0x6fc52ed00f2263db, 0x709ce782bf3dc9c1,
    0x7117bd66e30f31ed, 0x714e4b8378476d4d, 0x7176cbc21c9dfb81,
    0x724ef6784bfe2b0f, 0x728144f9ea7e4bb4, 0x72a03534a19c05e3,
    0x72e04b7286f8bc6b, 0x741f1e3b3b28d122, 0x7536a2bab51b64aa,
    0x79b341996b5230ad, 0x7ac4d650a01d7a99, 0x7b93b1cca78bde9d,
    0x7d901fd7b984f916, 0x7e875fd6cc72f452, 0x7ea56565541bd559,
    0x8145bf3161e8eb6a, 0x85da1127e54682e1, 0x89768d8a489450cc,
    0x898a1980ba6c3403, 0x8abbde9d713ded5d, 0x8b55e45e90524628,
    0x8c3e27e63fe69b55, 0x8dd8b7ea5ce871a5, 0x8e5b58e47ef69d89,
    0x8f6b5fc9ebabac5b, 0x90da56e1cffee4e1, 0x913a4f9dc8bd6105,
    0x91a7f3c101e01c4b, 0x93e66ba0b5305c28, 0x95a6ad5439e68f4c,
    0x96b3eb329ce0244e, 0x99bf749cd792825f, 0x9a3dba3554655383,
    0x9c3f10ea9f4c8788, 0x9df3bde808c7b438, 0x9fdfcc146420f495,
    0xa04a22e540ea758f, 0xa502498fefa1720c, 0xa6b4765b27ce1af7,
    0xa889bd27688fb09b, 0xa8d00f8f0169f7e2, 0xa8fd8b508af0050f,
    0xaa8d5001b42129f5, 0xaae0dc9f4abc90c4, 0xab8c746134a8bdb2,
    0xacfa2b28a7f0043e, 0xad8cac2d23ae6c3f, 0xadac83d13d26a92d,
    0xadb85e66bf1e552c, 0xb19edb6027fac313, 0xb1ed794e3a905761,
    0xb20c8cd2e869713e, 0xb5ba0e1496d62557, 0xb6357a174f8d836a,
    0xb6969d09a281258c, 0xb6c4d010873516bb, 0xb8dfdf2b6556dce1,
    0xba2e317241af9f6d, 0xbab07c3e7fc65535, 0xbbb8bb0a39a6e645,
    0xbcded63a2672b082, 0xbdc46388631c15ee, 0xbe91b46d2c611a9e,
    0xbec2068be1b53652, 0xbeeb6815524f8535, 0xc03fdc5727cce2ce,
    0xc084ef49b78c811d, 0xc25989e6fdb878e8, 0xc2a77879accee0ec,
    0xc35bd0ee276d9e89, 0xc4443bfab1c6eeaf, 0xc4859c06e998646a,
    0xc5926f340d3c1bf1, 0xc6942c0131152bca, 0xc6d929f36a39b2ed,
    0xc88213c389db9d6b, 0xca36ee0e0a30249f, 0xcad1fc383d6f6f62,
    0xcc66573b89648f0f, 0xcfffc11944031760, 0xd0b85dc5e8c53aa7,
    0xd2da1ea38119ece6, 0xd30c54726e447ceb, 0xd4d7ec4c38d68c3b,
    0xd7b2a1a41ca21601, 0xdadfe0bba474fe5c, 0xdd553ec43d83c1f9,
    0xde5c13142bc7c303, 0xdeda1cbfe4a355fd, 0xdfe42a914207d349,
    0xe03814d3a8ef0db1, 0xe43ffd7e37a49f83, 0xe4b5292ca4f0e028,
    0xe53bafcaa6e5b9c4, 0xe6c729e03e8abfb1, 0xe74f96c04c2e2cc6,
    0xe8ae4307e3ba3b04, 0xea360044c0dc51ef, 0xeb2a34b4683d3f5b,
    0xed246a79d85d604a, 0xeed6cf40deb6aafb, 0xf293af81ba63346c,
    0xf33241d9dc61bcc3, 0xf5078b42573571ca, 0xf5a35a113bd8957f,
    0xf61cb108d704bee9, 0xf689e7049a115b3a, 0xf6deb1f52f15c755,
    0xf8d8d6b9d03e8b67, 0xf9e8859c58c9a336, 0xfde9a6a70f8615bb,
    0xfe4aff7561dbdbc6, 0xfe9ddbb329b84641, 0xfec394ee9076fd03,
    0xff90738878da3cd9, 0xffd76bf24ed61272,
]
# v2's SKIP table: the LTS folders whose art no iOS asset list names
# (ios/analysis/ios-lts-art.md section 1; one series each in
# ios/tables/ios-lts-no-art.csv). Everything else goes on.
SKIP = [
    "rookie_ms_mini_series",   # Android list only (asset_list_lts_rookie_ms_mini_series_assets)
    "rookie_rc_mini_series",   # Android list only
    "season_2",                # Android: asset_list_base_gui only; iOS: no list
    "season_3",
    "supercheap_ford2017",
    "supercheap_holden2017",
    "limited_time_series",     # Season 1 (2016): in no list on either side
]
KNOWN = ["weekly_time_trial", "mastare_xjr9lm", "porsche_963_lmdh", "f1_2023_ferrari",
         "f1_2023_williams", "f1_2023_aston_martin", "f1_2023_alfa_romeo"]


def fnv(name):
    """The filter's hash of a folder basename: ASCII A-Z lowercased, FNV-1a-64."""
    h = FNV_BASIS
    for ch in name.encode("latin-1"):
        if 0x41 <= ch <= 0x5A:
            ch |= 0x20
        h = ((h ^ ch) * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return h


SKIP_HASHES = [fnv(n) for n in SKIP]
CONSTS = struct.pack("<QQ", FNV_BASIS, FNV_PRIME)
BLOB_V1 = CODE_V1 + CONSTS + struct.pack(f"<{len(TABLE_V1)}Q", *TABLE_V1)
BLOB_V2 = CODE_V2 + CONSTS + struct.pack(f"<{len(SKIP_HASHES)}Q", *SKIP_HASHES)
BLOB = BLOB_V2
CAVE_LEN = len(BLOB_V1)                # every version's image covers v1's bytes
TABLE = TABLE_V1                       # v1's name (older scripts)
assert len(CODE_V1) == len(CODE_V2) == 168 and len(TABLE_V1) == 188 and len(set(TABLE_V1)) == 188
assert len(BLOB_V1) == 1688 and len(BLOB_V2) == 240 and CAVE + CAVE_LEN <= CAVE_END
assert all(fnv(n) in TABLE_V1 for n in KNOWN) and not any(h in TABLE_V1 for h in SKIP_HASHES)
assert len(set(SKIP_HASHES)) == len(SKIP)
# the table end the code compares against (add x10, x9, #n*8) matches the table
assert CODE_V1[0x88:0x8c] == bytes.fromhex("2a811791") and CODE_V2[0x88:0x8c] == bytes.fromhex("2ae10091")


def image(v):
    """{address: bytes} for i00 (0) or a version."""
    if v == 0:
        return {HOOK: HOOK_I00, CAVE: bytes(CAVE_LEN)}
    blob = BLOB_V1 if v == 1 else BLOB_V2
    return {HOOK: HOOK_NEW, CAVE: blob + bytes(CAVE_LEN - len(blob))}


def version_of(d):
    for v in (0, 1, 2):
        if all(c.get(d, a, len(w)) == w for a, w in image(v).items()):
            return v
    return None


# (address, i00, latest) for every address any version writes (tests, rr3_ios_build)
SITES = [(a, w, image(LATEST)[a]) for a, w in image(0).items()]


class LtsFilter:
    def __init__(self):
        self.sites = SITES

    def state(self, d):
        v = version_of(d)
        if v is None:
            return "unknown", None
        # v1 keeps its entry `lts-filter` (i09..i14 read as before); revisions carry @vN
        return ("original", None) if v == 0 else ("patched", None if v == 1 else f"@v{v}")

    def apply(self, d, a, restore):
        v = 0 if restore else (getattr(a, "version", None) or LATEST)
        if v not in (0, 1, 2):
            raise SystemExit("--version must be 1 or 2")
        for at, w in image(v).items():
            c.put(d, at, w)

    def plant(self, d):
        for at, w in image(0).items():
            c.put(d, at, w)

    def end(self):
        return max(a + len(w) for a, w in image(0).items())


PARTS = {"lts-filter": LtsFilter()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(1, 2), default=LATEST,
                   help="2 (default): every LTS goes on except the 7 folders without an iOS list; "
                        "1: only the 188 folders of Simon's i09 table (v1.0)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
