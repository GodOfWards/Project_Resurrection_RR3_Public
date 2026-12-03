#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_lts_filter.py v1.1 (no game file):
- the hook is a `b` to the cave; both versions' caves exit to 0x1002e8798
  (go on) and 0x1002e8754 (skip);
- v2 (`lts-filter@v2`, default), run with unicorn on records like the game's
  (u32 type, folder std::string at +0x20, short and long form): type 2 goes
  on; a folder whose basename (after '/' or '\\') is in SKIP is skipped, in
  any letter case; every other folder goes on, also an empty one and the
  171 series v1 left out (a sample), and the 188 v1 kept (the known names);
- v1 (`--version 1`, Simon's i09 bytes) as before: only its 188 go on;
- fnv() is the cave's hash; SKIP is the 7 folders without an iOS list;
- patch / check / restore on a synthetic Mach-O for both versions, v1 <-> v2
  over each other, check reads `lts-filter` (v1) and `lts-filter@v2`;
- asm/rr3_ios_lts_filter.s (v2) and _v1.s assemble to each version's code
  and constants (when llvm-mc, ld.lld and llvm-objcopy are installed);
- i15-shaped overlap: every other iOS tool patched (nothing skipped);
  v1, v2 and restore change no byte outside lts-filter's own.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_lts_filter_test.py
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ios_test_util as u  # noqa: E402
import rr3_ios_lts_filter as tool  # noqa: E402

c = u.c
KEEP, SKIP = 0x1002E8798, 0x1002E8754
MISSING_SAMPLE = ["season_4", "koenigsegg", "flag_laferrari", "turboburst_formulae", "corvette_cr7",
                  "maplethorpe_2020_mclaren_senna_gtr", "bathurst_ford", "quanticfire_veneno"]
SKIP_NAMES = ["rookie_ms_mini_series", "rookie_rc_mini_series", "season_2", "season_3",
              "supercheap_ford2017", "supercheap_holden2017", "limited_time_series"]


def branch_target(addr, word):
    imm = word & 0x3FFFFFF
    return addr + 4 * (imm - (1 << 26) if imm & (1 << 25) else imm)


def run(blob, rtype, folder, long_form=False):
    """Run a cave on a record; returns (address it branches back to, w8)."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_W8
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    base = tool.CAVE & ~0xFFF
    mu.mem_map(base, 0x2000)
    mu.mem_write(tool.CAVE, blob)
    rec, heap = 0x10000, 0x20000
    mu.mem_map(rec, 0x1000)
    mu.mem_map(heap, 0x1000)
    data = folder.encode()
    if long_form or len(data) > 22:                 # libc++ long: ptr, size, cap | 0x80.. in byte 23
        mu.mem_write(heap, data)
        s = struct.pack("<QQQ", heap, len(data), (1 << 63) | 0x40)
    else:                                           # short: chars, size in byte 23
        s = data.ljust(23, b"\0") + bytes([len(data)])
    mu.mem_write(rec, struct.pack("<I", rtype))
    mu.mem_write(rec + 0x20, s)
    mu.reg_write(UC_ARM64_REG_X0, rec)
    out = []

    def hook(uc, addr, size, _):
        w = struct.unpack("<I", uc.mem_read(addr, 4))[0]
        if w >> 26 == 0x05:                         # b imm26
            t = branch_target(addr, w)
            if not tool.CAVE <= t < tool.CAVE + len(blob):
                out.append((t, uc.reg_read(UC_ARM64_REG_W8)))
                uc.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(tool.CAVE, tool.CAVE + len(blob))
    assert len(out) == 1, out
    return out[0]


def tables_test():
    (hook, orig, new), (cave, zeros, img) = tool.PARTS["lts-filter"].sites
    assert hook == tool.HOOK and cave == tool.CAVE and zeros == bytes(1688)
    assert img == tool.BLOB_V2 + bytes(1688 - 240) and tool.BLOB == tool.BLOB_V2
    assert orig == bytes.fromhex("080040b9")                       # ldr w8, [x0]
    w = struct.unpack("<I", new)[0]
    assert w >> 26 == 0x05 and branch_target(hook, w) == tool.CAVE
    assert tool.CAVE + 1688 <= tool.CAVE_END == 0x102B539A0
    for code in (tool.CODE_V1, tool.CODE_V2):                      # the last two words: exits
        exits = {branch_target(tool.CAVE + o, struct.unpack("<I", code[o:o + 4])[0]) for o in (160, 164)}
        assert exits == {KEEP, SKIP}
    assert tool.fnv("Weekly_Time_Trial") == tool.fnv("weekly_time_trial") and tool.fnv("") == tool.FNV_BASIS
    assert tool.SKIP == SKIP_NAMES and tool.SKIP_HASHES == [tool.fnv(n) for n in SKIP_NAMES]
    assert all(tool.fnv(n) in tool.TABLE_V1 for n in tool.KNOWN)
    assert not any(tool.fnv(n) in tool.TABLE_V1 for n in MISSING_SAMPLE + SKIP_NAMES)
    print("  tables: v1 188 KEEP, v2 7 SKIP, same hash, exits")


def emu_test():
    try:
        import unicorn  # noqa: F401
    except ImportError:
        print("rr3_ios_lts_filter_test: unicorn not installed, filter run skipped")
        return
    v1, v2 = tool.BLOB_V1, tool.BLOB_V2
    # v2: everything goes on but SKIP
    assert run(v2, 2, "") == (KEEP, 2) and run(v2, 2, "limited_time_series/season_2") == (KEEP, 2)
    for n in SKIP_NAMES:
        assert run(v2, 0, "limited_time_series/" + n)[0] == SKIP, n
        assert run(v2, 1, n.upper())[0] == SKIP, n                  # upper case, no folder part
    assert run(v2, 0, "ltd\\Season_3")[0] == SKIP                   # backslash
    assert run(v2, 0, "a/very/long/path/that/is/not/short/rookie_rc_mini_series", True)[0] == SKIP
    for n in MISSING_SAMPLE + tool.KNOWN:
        assert run(v2, 0, "limited_time_series/" + n) == (KEEP, 0), n
    assert run(v2, 1, "ltd\\Porsche_963_LMDH") == (KEEP, 1)
    assert run(v2, 0, "")[0] == KEEP and run(v2, 0, "limited_time_series/")[0] == KEEP   # v1: skipped
    assert run(v2, 0, "season_22")[0] == KEEP and run(v2, 0, "season_2/x")[0] == KEEP    # basename only
    # v1: as Simon's i09
    assert run(v1, 2, "") == (KEEP, 2) and run(v1, 2, "limited_time_series/season_2") == (KEEP, 2)
    assert run(v1, 0, "limited_time_series/mastare_xjr9lm") == (KEEP, 0)
    assert run(v1, 1, "ltd\\Porsche_963_LMDH")[0] == KEEP
    assert run(v1, 0, "a/very/long/path/that/is/not/short/f1_2023_williams", True)[0] == KEEP
    for n in MISSING_SAMPLE + SKIP_NAMES:
        assert run(v1, 0, "limited_time_series/" + n)[0] == SKIP, n
    assert run(v1, 0, "")[0] == SKIP and run(v1, 0, "limited_time_series/")[0] == SKIP
    print("  emulator: v2 skips only the 7, v1 keeps only its 188")


def asm_test():
    if not (shutil.which("llvm-mc") and shutil.which("ld.lld") and shutil.which("llvm-objcopy")):
        print("rr3_ios_lts_filter_test: llvm tools not installed, asm check skipped")
        return
    adir = os.path.join(os.path.dirname(os.path.abspath(tool.__file__)), "asm")
    for name, blob in (("rr3_ios_lts_filter.s", tool.BLOB_V2), ("rr3_ios_lts_filter_v1.s", tool.BLOB_V1)):
        with tempfile.TemporaryDirectory() as t:
            o, e, b = (os.path.join(t, n) for n in ("o.o", "o.elf", "o.bin"))
            subprocess.check_call(["llvm-mc", "-triple=aarch64", "-filetype=obj", os.path.join(adir, name), "-o", o])
            subprocess.check_call(["ld.lld", f"-Ttext={tool.CAVE:#x}", f"--defsym=LOOP_GO_ON={KEEP:#x}",
                                   f"--defsym=LOOP_NEXT={SKIP:#x}", "-e", "filter", "-o", e, o])
            subprocess.check_call(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b])
            assert open(b, "rb").read() == blob[:184], f"{name} differs from the tool's code"
    print("  asm: both versions assemble to the tool's bytes")


def versions_test():
    u.round_trip(tool, u.args(), "lts-filter@v2")
    u.round_trip(tool, u.args(version=1), "lts-filter")
    d = c.fake([tool])
    orig = bytes(d)
    for v, want in ((1, "lts-filter"), (2, "lts-filter@v2"), (1, "lts-filter")):
        c.patch(tool, d, ["lts-filter"], u.args(version=v))
        assert tool.contents(d) == want and tool.version_of(d) == v
    c.patch(tool, d, ["lts-filter"], u.args(), restore=True)
    assert bytes(d) == orig
    u.refuses(lambda: c.patch(tool, d, ["lts-filter"], u.args(version=3)), "--version 3")
    u.foreign(tool)
    d = c.fake([tool])                                  # a v2 cave with a changed table: unrecognised
    c.patch(tool, d, ["lts-filter"], u.args())
    c.put(d, tool.CAVE + 200, b"\xff")
    assert tool.contents(d) is None
    print("  versions: v1, v2, v1 over v2 and back, restore")


EXTRA = {                                   # i15-shaped options (as rr3_ios_omp_leaguecard_test.py)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback,https", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "17"],
}


def overlap_test():
    """Every other iOS tool patched (i15-shaped, nothing skipped): lts-filter v1, v2 and
    restore change no byte outside its own (the hook word and 0x102b53300..0x102b53998)."""
    sys.path.insert(0, os.path.join(HERE, "..", "mods"))
    import rr3_ios_build as B
    T = tool
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS
    EXTRA["cc-trust"] = ["--ca", u.ca_bundle()]
    d = c.fake(B.TOOLS)
    todo = list(others)
    while todo:                             # tools that need another first are tried again
        left = []
        for t in todo:
            ap = argparse.ArgumentParser()
            if hasattr(t, "add_args"):
                t.add_args(ap)
            ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
            a = ap.parse_args(EXTRA.get(t.NAME, []))
            try:
                c.patch(t, d, a.parts.split(","), a)
            except SystemExit as e:
                left.append((t, e))
        assert len(left) < len(todo), [f"{t.NAME} ({e})" for t, e in left]
        todo = [t for t, _ in left]
    before = {t.NAME: c.contents(t, d) for t in others}
    assert all(before.values()), [n for n, v in before.items() if not v]    # every one patched
    assert before["debug-menu"].endswith("trim@v17+nophysfix+nowin+noplayerai")
    ours = [(c.off(tool.HOOK), 4), (c.off(tool.CAVE), tool.CAVE_LEN)]

    def outside(buf):
        b = bytearray(buf)
        for o, n in ours:
            b[o:o + n] = bytes(n)
        return bytes(b)
    ref = outside(d)
    for v, want in ((2, "lts-filter@v2"), (1, "lts-filter"), (2, "lts-filter@v2")):
        c.patch(T, d, list(T.PARTS), u.args(version=v))
        assert c.contents(T, d) == want and outside(d) == ref, v
        assert {t.NAME: c.contents(t, d) for t in others} == before, v
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert c.contents(T, d) == "" and outside(d) == ref
    assert {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools, every one patched (i15-shaped)")


def main():
    tables_test()
    emu_test()
    asm_test()
    versions_test()
    overlap_test()
    print("rr3_ios_lts_filter_test: OK")


if __name__ == "__main__":
    main()
