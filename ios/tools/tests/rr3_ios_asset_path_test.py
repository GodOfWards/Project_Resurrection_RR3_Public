#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_asset_path.py (issue #401 option (a),
`asset-path@v1`) on a synthetic file, then runs the game's own code in an
arm64 emulator (unicorn), with i00's words (written below) and with the
patch. No game file needed.

- the tool: i00 bytes read as original; patching gives 'asset-path@v1';
  patching again is fine; --restore gives the original bytes back; a file
  with the site overwritten is refused; the hook reaches the cave; the
  cave stays in this tool's slot 0x102b4eb60..0x102b4ec00; the embedded
  code is what the asm file builds (when llvm-mc, ld.lld and llvm-objcopy
  are installed); no byte is shared with another iOS tool (every tool of
  rr3_ios_build.TOOLS patched with its defaults on one synthetic file);
- emulator, Cloudcell init 0x10013f378..0x10013f388 with the real
  SetAssetsDownloadPath 0x1016c254c and its normaliser 0x1016dba38: i00
  stores `.../Library/Caches` in AM+0x120; patched stores
  `.../Library/Caches/` (the normaliser keeps one trailing `/`), and the
  caller goes on with x0 = AM, x19..x29 and sp kept, its own string
  ending in `/`;
- emulator, the update list: the .tmp writer's name (GetAssetsDownloadPath
  0x1016cc680 + name + ".tmp", as 0x1016c46bc) against the path the list
  lookup (AM vfunc +0xf0, 0x1016c3b80, real code) stats: different on i00
  (`Cachesasset_list_updates.txt.tmp`, the #401 bug), the same once
  patched;
- files already on iPhones: the cache list and a downloaded asset (names
  start with `/`) give `Caches//...`, the same file as before for POSIX.
libc++ and libc calls (append, operator=, erase, rfind, memchr, stat, ...)
are done in Python. It does not run on an iPhone; only a test there does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_asset_path_test.py (needs unicorn)
"""
import argparse
import os
import posixpath
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_asset_path as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_asset_path.s")
# i00's own code (read from the decrypted 14.0.1 executable, md5 07616e0d...)
GAME_CODE = {
    0x10013F378: bytes.fromhex(   # init: ldr x8,[x0]; ldr x8,[x8,#0x48]; add x1,sp,#0xf0; blr x8; ldr x8,[x0]; ldr x8,[x8,#0x50]
        "080040f9082540f9e1c3039100013fd6080040f9082940f9"),
    0x1016C254C: bytes.fromhex(   # SetAssetsDownloadPath (AM vfunc +0x48)
        "ff4302d1f65706a9f44f07a9fd7b08a9fd030291f40301aaf30300aa092052a91f0109eb60010054e88300b00a7d3b91"
        "e88300b008253b9149128052e9ab00a9e80300f9a07600f000d83a9143c12e94e8830091e00314aa256500946aa652a9"
        "5f0109eb02010054e00bc03de81b40f9480900f94001803d48610091689600f938000014e8f301b24855e1f26b9240f9"
        "4a010bcb4afd4393ecf301b26c5595f2547d0c9b8a0600915f0108eb6806005460c2049129010bcb29fd4393297d0c9b"
        "2bf97fd37f010aeb6a818a9aebf300b2abaae0f23f010beb4131889ae02f00f9610000b4d22c009402000014000080d2"
        "080380528902089b3500089be00bc03de81b40f9280900f92001803dffff02a9ff1300f936610091612252a9020101cb"
        "340102cbe00314aad1bf2e94689240f9745a12a9699a40f9759a00f9e8a704a9e8a303a9e0e30091fd20ef97e8dfc039"
        "769600f96800f836e01340f918ba2e94e00313aafd7b48a9f44f47a9f65746a9ff430291c0035fd6608204916afdff97"
        "200020d4f30300aae8dfc0396800f836e01340f90aba2e94e00313aa52b82e94"),
    0x1016DBA38: bytes.fromhex(   # path normaliser
        "fc6fbaa9fa6701a9f85f02a9f65703a9f44f04a9fd7b05a9fd430191f30308aa085cc039c800f8370000c03d6002803d"
        "080840f9680a00f904000014010840a9e00313aab206a597685ec039151d4092765e40a91f010071e9b2959a090600b4"
        "140080d2c8b2939af80580528a0600d1eb0309cb0c010a8b8c0540399fbd0071000100549f710171c00000544a050091"
        "6c010a8b9f0500b1e1feff5420000014490109cb3f0500b1a00300545f0900b16003005408010a8b180500395f0500b1"
        "c0010054685ec039690240f91f01007128b1939a08696a381fbd0071e100005454050091e00313aae10314aa22008052"
        "8a532e940200001454090091755e4039a81e0013765e40a91f010071c8b2939ae9b2959a3f0114eba8faff54140080d2"
        "a81e00131f010071d8b2939af9b2959adae58552280314cb1f0900f1eb0400541b03198b0003148b020500d1c1058052"
        "865a2e94200400b4080040791f011a6bc000005400040091680300cb1f0900f1cafeff54190000141f001bebe0020054"
        "140018cbf40000b49f0600b1600200548802188b08f15f381fbd007101010054e00313aae10314aa420080525b532e94"
        "755e4039765e40a902000014940a0091a81e00131f010071d8b2939af9b2959a3f0314eb02fbff54160080d2f5c58552"
        "d5e5a572280316cb1f1100f10b0600541403198b0003168b020d00d1e10580525a5a2e94400500b4080040b91f01156b"
        "c000005400040091880200cb1f1100f1cafeff54220000141f0014eb00040054160018cbd60200b4df0600b180030054"
        "c20600d1e00313aae1058052fa522e941f0400b120010054f40300aac80200cb01040091020d0091e00313aa2b532e94"
        "f60314aa06000014c2120091e00313aa010080d225532e94160080d2685e4039091d00136a2e40a93f01007158b1939a"
        "79b1889a3f0316ebe2f9ff54fd7b45a9f44f44a9f65743a9f85f42a9fa6741a9fc6fc6a8c0035fd6"),
    0x1016CC680: bytes.fromhex(   # GetAssetsDownloadPath (AM vfunc +0xe8)
        "ff0301d1f44f02a9fd7b03a9fdc30091f30300aa009040f9689640f91f0008eb81010054a88300900a293f91a8830090"
        "08d13e9189308052e9ab00a9e80300f9607600b000d83a91f7982e94609240f9fd7b43a9f44f42a9ff030191c0035fd6"),
    0x1016C3B80: bytes.fromhex(   # list lookup (AM vfunc +0xf0)
        "ff0302d1fa6703a9f85f04a9f65705a9f44f06a9fd7b07a9fdc30191f30302aaf40301aa280440391fe90071c1030054"
        "e0030091e10314aa20270094e8630091e00300919d5f0094685ec0396800f836600240f9cdb42e94e083c13c6002803d"
        "e81740f9680a00f9ffbf0039ff630039e85fc0396800f836e00340f9c3b42e94685ec039690240f91f01007121b1939a"
        "e063009109270094e0630091a858009456000014f50300aa092052a9080109cb08fd4393e9f301b2695595f2087d099b"
        "1f050071cb050054180080d219794092767500d0d6b61d91a89240f90101188be00313aa7ab32e94880240391fbd0071"
        "80000054e00313aae10316aa3bb32e94e00313aae10314aa38b32e94e8630091e00313aa695f0094685ec0396800f836"
        "600240f999b42e94e083c13c6002803de81740f9680a00f9685ec039690240f91f01007121b1939ae0630091db260094"
        "e06300917a580094f70300aae8bfc0396800f836e00f40f988b42e947705003718630091390700f101fbff5488024039"
        "1fbd007161040054e0030091e10314aaca260094e8630091e0030091475f0094685ec0396800f836600240f977b42e94"
        "e083c13c6002803de81740f9680a00f9ffbf0039ff630039e85fc0396800f836e00340f96db42e94685ec039690240f9"
        "1f01007121b1939ae0630091b3260094e063009152580094f30300aae8bfc039e800f836e00f40f960b42e9404000014"
        "130080520200001433008052e00313aafd7b47a9f44f46a9f65745a9f85f44a9fa6743a9ff030291c0035fd6"),
}
assert GAME_CODE[0x10013F378][8:12] == T.SITE_I00
GAME_DATA = {0x10257176D: b"/\0"}         # __cstring "/" (0x1016c3c50..0x1016c3c54)

INIT, SET, NORM, GET, FIND = 0x10013F378, 0x1016C254C, 0x1016DBA38, 0x1016CC680, 0x1016C3B80
AFTER_SET = 0x10013F388                    # ldr x8, [x0] after `blr x8` (the setter returns AM)
STUBS = {
    0x102270968: "append",                 # std::string::append(const char*)
    0x102270A4C: "assign",                 # std::string::operator=(const std::string&)
    0x102270950: "erase",                  # std::string::erase(pos, n)
    0x10227086C: "rfind",                  # std::string::rfind(char, pos)
    0x1022725A0: "memchr",
    0x1022725B8: "memcpy",
    0x102270F08: "delete",
    0x102272AA4: "printf",                 # the setters' "vector not empty" assert
    0x10001D544: "init",                   # std::string(const char*, size_t)
    0x1016CD838: "cstr",                   # std::string(const char*)
    0x1016CD978: "alloc",                  # allocator<std::string>::allocate(n)
    0x10128AA88: "nop",                    # ~__split_buffer
    0x1016D9EBC: "stat",                   # file exists (stat)
}
AM, VT, HEAP, STK, STOP = 0x20000000, 0x20010000, 0x20100000, 0x20200000, 0x100AF0000
CACHES = b"/var/mobile/Containers/Data/Application/0F1E2D3C-4B5A-6978-8796-A5B4C3D2E1F0/Library/Caches"
LIST = b"asset_list_updates.txt"
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731


class Emu:
    def __init__(self, patched):
        mu = self.mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        pages = {a & ~0xFFFF for a in list(GAME_CODE) + list(GAME_DATA)} | {a & ~0xFFFF for a in STUBS} | {T.CAVE & ~0xFFFF, STOP}
        for p in sorted(pages):
            mu.mem_map(p, 0x10000)
        for base, size in ((AM, 0x10000), (VT, 0x10000), (HEAP, 0x100000), (STK, 0x10000)):
            mu.mem_map(base, size)
        for a, w in list(GAME_CODE.items()) + list(GAME_DATA.items()):
            mu.mem_write(a, w)
        if patched:
            for a, _, new in T.SITES:
                mu.mem_write(a, new)
        mu.mem_write(AM, struct.pack("<Q", VT))
        for slot, fn in ((0x48, SET), (0x50, STOP), (0xE8, GET), (0xF0, FIND)):
            mu.mem_write(VT + slot, struct.pack("<Q", fn))
        self.heap, self.stats, self.calls = HEAP, [], []
        mu.hook_add(UC_HOOK_CODE, self.hook)

    def r(self, i):
        return self.mu.reg_read(X(i))

    def malloc(self, n):
        a, self.heap = self.heap, (self.heap + n + 15) & ~15
        return a

    def s_get(self, a):                     # libc++ std::string (arm64 Apple layout)
        raw = bytes(self.mu.mem_read(a, 24))
        if raw[23] & 0x80:
            p, n, _ = struct.unpack("<QQQ", raw)
            return bytes(self.mu.mem_read(p, n))
        return raw[:raw[23]]

    def s_set(self, a, b):
        if len(b) < 23:
            self.mu.mem_write(a, b + bytes(23 - len(b)) + bytes([len(b)]))
        else:
            p = self.malloc(len(b) + 1)
            self.mu.mem_write(p, b + b"\0")
            self.mu.mem_write(a, struct.pack("<QQQ", p, len(b), (len(b) + 16) | 1 << 63))

    def cstr(self, a):
        out = b""
        while True:
            ch = bytes(self.mu.mem_read(a + len(out), 1))
            if ch == b"\0":
                return out
            out += ch

    def hook(self, mu, addr, size, _):
        if addr == STOP:
            mu.emu_stop()
            return
        name = STUBS.get(addr)
        if name is None:
            return
        self.calls.append(name)
        x0, x1, x2, ret = self.r(0), self.r(1), self.r(2), None
        if name == "append":
            self.s_set(x0, self.s_get(x0) + self.cstr(x1))
            ret = x0
        elif name == "assign":
            self.s_set(x0, self.s_get(x1))
            ret = x0
        elif name == "erase":
            s = self.s_get(x0)
            n = len(s) - x1 if x2 >= 1 << 63 else x2
            self.s_set(x0, s[:x1] + s[x1 + n:])
            ret = x0
        elif name == "rfind":
            s = self.s_get(x0)
            ret = s.rfind(bytes([x1 & 0xFF]), 0, min(x2, len(s)) + 1)
            ret &= (1 << 64) - 1
        elif name == "memchr":
            buf = bytes(mu.mem_read(x0, x2)) if x2 else b""
            i = buf.find(bytes([x1 & 0xFF]))
            ret = 0 if i < 0 else x0 + i
        elif name == "memcpy":
            if x2:
                mu.mem_write(x0, bytes(mu.mem_read(x1, x2)))
            ret = x0
        elif name == "init":
            self.s_set(x0, bytes(mu.mem_read(x1, x2)))
            ret = x0
        elif name == "cstr":
            self.s_set(x0, self.cstr(x1))
            ret = x0
        elif name == "alloc":
            ret = self.malloc(x1 * 24)
        elif name == "stat":
            self.stats.append(self.s_get(x0))
            ret = 0                                         # "not there": try every folder
        elif name == "printf":
            raise AssertionError("SetAssetsDownloadPath: folder vector not empty")
        mu.reg_write(X(0), x0 if ret is None else ret)
        mu.reg_write(A.UC_ARM64_REG_PC, self.r(30))

    def call(self, fn, *argv):
        for i, v in enumerate(argv):
            self.mu.reg_write(X(i), v)
        self.mu.reg_write(X(30), STOP)
        self.mu.emu_start(fn, 0, count=200000)
        return self.r(0)

    def folders(self):
        b, e = struct.unpack("<QQ", self.mu.mem_read(AM + 0x120, 16))
        return [self.s_get(a) for a in range(b, e, 24)]


def set_folder(patched):
    """Cloudcell init's call of SetAssetsDownloadPath (0x10013f378..0x10013f388)."""
    e = Emu(patched)
    sp = STK + 0x8000
    e.s_set(sp + 0xF0, CACHES)                              # what 0x10013d6cc..0x10013d73c leave there
    e.mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        e.mu.reg_write(X(i), 0x5A5A0000 + i)
    e.mu.reg_write(X(0), AM)
    e.mu.reg_write(X(8), 0xBAD0)                            # reloaded by the code itself
    e.mu.emu_start(INIT, AFTER_SET, count=200000)
    assert e.mu.reg_read(A.UC_ARM64_REG_PC) == AFTER_SET
    assert e.r(0) == AM and e.mu.reg_read(A.UC_ARM64_REG_SP) == sp
    assert [e.r(i) for i in range(19, 30)] == [0x5A5A0000 + i for i in range(19, 30)]
    assert e.s_get(sp + 0xF0) == CACHES + (b"/" if patched else b"")
    assert e.calls.count("append") == (1 if patched else 0)
    return e


def lookup(e):
    """The .tmp writer's file against the file the list lookup looks for."""
    folder = e.s_get(e.call(GET, AM))
    written = folder + LIST + b".tmp"                       # 0x1016c466c..0x1016c46bc + ".tmp"
    name = e.malloc(64)
    e.mu.mem_write(name, LIST + b".tmp\0")
    out = e.malloc(24)
    e.mu.mem_write(out, bytes(24))
    e.stats.clear()
    assert e.call(FIND, AM, name, out) == 0                 # our stat says "not there"
    assert len(e.stats) == 1, e.stats
    return folder, written, e.stats[0]


def emu_test():
    old = set_folder(False)
    assert old.folders() == [CACHES]
    folder, written, looked = lookup(old)
    assert written == CACHES + b"asset_list_updates.txt.tmp" and looked == CACHES + b"/asset_list_updates.txt.tmp"
    new = set_folder(True)
    assert new.folders() == [CACHES + b"/"], new.folders()
    folder2, written2, looked2 = lookup(new)
    assert written2 == looked2 == CACHES + b"/asset_list_updates.txt.tmp", (written2, looked2)
    # files already on iPhones: EA's own paths add "/" (cache list) or names start with "/" (assets)
    for tail in (b"/asset_list_base.txtCache.txt", b"/vehicles/2012_audi_tt/2012_audi_tt_h.m3g",
                 b"/vehicles/2012_audi_tt/2012_audi_tt_h.m3g.ast"):
        assert posixpath.normpath(folder2 + tail) == posixpath.normpath(folder + tail) == folder + tail
    print("  init: i00 -> AM folder .../Caches; patched -> .../Caches/ (normaliser keeps it), AM and "
          "x19..x29, sp kept; update list: i00 writes Cachesasset_list_updates.txt.tmp and looks for "
          "Caches/asset_list_updates.txt.tmp, patched writes and looks for the same file")


def tool_test():
    u.round_trip(T, u.args(), "asset-path@v1")
    u.foreign(T)
    d = c.fake([T])
    d += bytes(c.off(T.CAVE_END) + 16 - len(d))
    orig = bytes(d)
    c.patch(T, d, ["asset-path"], u.args())
    changed = [c.BASE + i for i in range(len(d)) if d[i] != orig[i]]
    assert all(T.SITE <= a < T.SITE + 4 or T.CAVE <= a < T.CAVE + len(T.CODE) for a in changed), changed
    assert T.CAVE + len(T.CODE) <= T.CAVE_END and len(changed) <= 4 + len(T.CODE)
    w = struct.unpack("<I", T.SITES[0][2])[0]
    assert w & 0xFC000000 == 0x94000000 and T.SITE + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == T.CAVE
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("a.o", "a.elf", "a.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--defsym=APPEND={T.APPEND:#x}", "-e", "asset_path",
                            "-o", e, o], check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.CODE, "asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip, foreign bytes refused, hook -> cave, asm = embedded code")


EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "8", "--trim-version", "15"],
}


def overlap_test():
    """Every other iOS tool patched with its defaults: our bytes stay ours, theirs stay theirs."""
    import rr3_ios_build as B
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS, "rr3_ios_asset_path missing from rr3_ios_build.TOOLS"
    d = c.fake(B.TOOLS)
    skipped = []
    for t in others:
        ap = argparse.ArgumentParser()
        if hasattr(t, "add_args"):
            t.add_args(ap)
        ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
        a = ap.parse_args(EXTRA.get(t.NAME, []))
        try:
            c.patch(t, d, a.parts.split(","), a)
        except SystemExit as e:
            skipped.append(f"{t.NAME} ({e})")
    assert c.contents(T, d) == ""
    before = {t.NAME: c.contents(t, d) for t in others}
    c.patch(T, d, ["asset-path"], u.args())
    assert c.contents(T, d) == "asset-path@v1"
    assert {t.NAME: c.contents(t, d) for t in others} == before
    c.patch(T, d, ["asset-path"], u.args(), restore=True)
    assert {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    tool_test()
    overlap_test()
    emu_test()
    print("rr3_ios_asset_path_test: OK")


if __name__ == "__main__":
    main()
