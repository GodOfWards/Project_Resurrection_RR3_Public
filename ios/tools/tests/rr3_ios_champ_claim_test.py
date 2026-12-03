#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_champ_claim.py v1.0 (no game file):
- round trip on a synthetic Mach-O: i00 bytes read as original, patching
  gives 'champ-claim@v1', patching again is fine, --restore gives the
  original bytes back, a file with a site overwritten is refused;
- both original words are `bl 0x100ab5e38` and the new word is
  `mov w0, #0`;
- no byte is shared with another iOS tool (every tool of
  rr3_ios_build.TOOLS patched with its defaults on one synthetic file),
  and the tool is in TOOLS;
- emulator (unicorn, if installed): TierState's first five words
  (0x100aaed6c..0x100aaed80, i00's own bytes, below) with 0x100ab5e38
  stubbed to answer "in the list": i00 gives state 4 (claimed), patched
  gives 0, and the stub is never called.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_champ_claim_test.py
"""
import argparse
import os
import struct
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_champ_claim as T  # noqa: E402

c = u.c
# ldr w1,[x2]; bl 0x100ab5e38; cmp w0,#0; mov w8,#4; csel w19,w8,wzr,ne
GAME_CODE = bytes.fromhex("410040b9321c00941f0000718800805213119f1a")
START = 0x100AAED6C
assert GAME_CODE[T.SITES[0][0] - START:][:4] == T.SITES[0][1]


def tool_test():
    u.round_trip(T, u.args(), "champ-claim@v1")
    u.foreign(T)
    for at, old, new in T.SITES:
        w = int.from_bytes(old, "little")
        off = w & 0x3FFFFFF
        assert w >> 26 == 0x25 and at + (off << 2) == T.IN_LIST, hex(at)
        assert new == bytes.fromhex("00008052")
    assert T.TIER_STATE < T.SITES[0][0] < T.NEXT_TIER < T.SITES[1][0]


EXTRA = {
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "8", "--trim-version", "15"],
}


def overlap_test():
    """Every other iOS tool patched with its defaults: our bytes stay ours, theirs stay theirs."""
    import rr3_ios_build as B
    assert T in B.TOOLS, "rr3_ios_champ_claim missing from rr3_ios_build.TOOLS"
    others = [t for t in B.TOOLS if t is not T]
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
    c.patch(T, d, ["champ-claim"], u.args())
    assert c.contents(T, d) == "champ-claim@v1"
    assert {t.NAME: c.contents(t, d) for t in others} == before
    c.patch(T, d, ["champ-claim"], u.args(), restore=True)
    assert {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def emu_test():
    try:
        from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
        from unicorn import arm64_const as A
    except ImportError:
        print("  (unicorn not installed: emulator part skipped)")
        return
    page = START & ~0xFFF
    end = START + len(GAME_CODE)
    TIER = 0x20000000

    def run(code):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.mem_map(page, 0x1000)
        mu.mem_write(START, code)
        mu.mem_map(T.IN_LIST & ~0xFFF, 0x1000)
        mu.mem_write(T.IN_LIST, bytes.fromhex("20008052c0035fd6"))    # mov w0,#1; ret: "in the list"
        mu.mem_map(TIER, 0x1000)
        mu.mem_write(TIER, struct.pack("<I", 7))
        mu.reg_write(A.UC_ARM64_REG_X2, TIER)
        mu.reg_write(A.UC_ARM64_REG_X19, 0x55)
        calls = []
        mu.hook_add(UC_HOOK_CODE, lambda m, a, s, ud: calls.append(a), begin=T.IN_LIST, end=T.IN_LIST)
        mu.emu_start(START, end)
        return mu.reg_read(A.UC_ARM64_REG_X19), mu.reg_read(A.UC_ARM64_REG_X1), len(calls)

    assert run(GAME_CODE) == (4, 7, 1), run(GAME_CODE)
    k = T.SITES[0][0] - START
    patched = GAME_CODE[:k] + T.SITES[0][2] + GAME_CODE[k + 4:]
    assert run(patched) == (0, 7, 0), run(patched)
    print("  emulator: i00 says claimed (4), patched says not (0)")


def main():
    tool_test()
    overlap_test()
    emu_test()
    print("rr3_ios_champ_claim_test: OK")


if __name__ == "__main__":
    main()
