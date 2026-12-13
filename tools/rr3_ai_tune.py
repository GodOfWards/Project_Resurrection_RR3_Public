#!/usr/bin/env python3
"""AI overhaul phase A: constant patches to the opponent AI, in
libRealRacing3.so (v14.0.1, arm64, develified build). Issues #1548 (home),
#1549 (phase A spec and decisions). Research: analysis/ai-pace.md,
analysis/ai-racecraft.md. Guide: docs/ai-tune.md; every word and the site
checks: docs/details/ai-tune-details.md.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

TEST BUILDS ONLY until the whole overhaul is tested (Tom, 2026-12-08).

One part per item, so each can be tested alone (`--parts`):

  a1    corner-speed target factor (BrakeEstimate 0xbd416c): develified
        0.5 + 0.5 x skill/100, now E + (1 - E) x skill/100 (`--easy E`,
        default 0.80; skill 0 -> E, 85 -> 0.97 at E 0.80, 100 -> 1.0). The
        6 words become `ldr s1, c; ldr s8, E; fmadd s8, s0, s1, s8; b
        0xbd4184; .word c; .word E`. The player's brake-assist path
        (0xbd410c, b 0xbd416c) is sent to a copy of the develified block
        in the cave 0x1151ca8..0x1151cc4, so the assist is unchanged.
  a1b   braking factor at every skill = 1.0 (0xbd4308 fmul s8, s8, s0 ->
        nop). Not in the default parts: the decision is to test both.
  menu  debug menu AI Skill: Hard sets 85 instead of 100 and still reads
        "Hard" (0xa685a0, 0xa67068 mov w0,#100 -> #85; 0xa66f88 cmp w1,#100
        -> #85). A saved 100 reads "Adaptive" until tapped.
  a2    slide lift at 500 for every AI car (0xbd41d4 fmov s0,#0.5 ->
        #1.0): the downforce-flag cars (every NASCAR car) lifted at 250.
  a3    first-lap follow window T (0x1008bc0 ClassicAI factory, 0x1008da0
        AI1pt5 factory, fmov s0,#5.0): `--follow-window T`, default 1.5 s
        (fmov values only: 1.0-1.9375 by 1/16, 2.0-3.875 by 1/8, 4-5 by 1/4).
  a4    follow brake -> lift (0xbccda0..0xbccdb3, 5 words): a car blocked
        by the car ahead gets decision 2 (lift) instead of 1 (full brake),
        except when its decision was already 1 (braking for a corner) or it
        is reversing out of a stuck spot (state [AI+8+0xfc] == 1), which
        share the same "blocked" byte. 1pt5 AI only.
  a5    stagger (None / Set skill): the step between AI cars (0x135a240
        scvtf s0,w8) divided by `--stagger-div` 2, 4 or 8 (default 4,
        scvtf s0,w8,#2): the field spans about 23-30 skill points instead
        of about 84. The 42 budget stays (lowering it makes 16- and 22-car
        fields flat and can loop forever in Add Random Opponents).
  a6    off-line cut dead zone (0xbd4370 fmov s1,#-0.25): `--deadzone D`,
        default 1.0 m; the full x0.9 cut is reached at D + 1 m (fmov
        values only).
  a7    1pt5 lateral filter (0xbcdc88/0xbcdc90 and 0xbcdca8/0xbcdcb0, two
        mov/movk pairs): `--dodge A`, default 0.05 (develified 0.025): the
        share of the way to the target lateral offset per AI update.

  rr3_ai_tune.py check LIB
  rr3_ai_tune.py patch IN OUT [--parts a1,menu,...] [--easy E] [--follow-window T]
                              [--stagger-div N] [--deadzone D] [--dodge A]
  rr3_ai_tune.py patch IN OUT --restore

`patch` writes the parts named (default: every part but a1b) and leaves the
others as they are; `--restore` puts every part back to develified.
"""
import argparse
import gzip
import struct
import sys

VERSION = 1
REQUIRES = []                          # cave 0x11517a4..0x1152138 requires nothing
PARTS = ("a1", "a1b", "menu", "a2", "a3", "a4", "a5", "a6", "a7")
DEFAULT_PARTS = ("a1", "menu", "a2", "a3", "a4", "a5", "a6", "a7")
DEFAULTS = {"a1": 0.80, "a3": 1.5, "a5": 4, "a6": 1.0, "a7": 0.05}

NOP = 0xD503201F
A1_BLOCK, A1_NEXT, ASSIST = 0xBD416C, 0xBD4184, 0xBD410C
CAVE = 0x1151CA8                       # free end of the 0x11517a4 cave (omp-leaguecard ends at 0x1151bf4,
CAVE_END = 0x1151CC4                   # gearbox starts at 0x1151cc4)
A1_DEVELIFIED = [0x52A85908, 0x1E270101, 0x1E211800, 0x1E2C1001, 0x1E210800, 0x1E212808]
CAVE_DEVELIFIED = [0x6EA1BB81, 0x6EA1BA5C, 0x6EA1B800, 0x3D800BE0, 0xAD485FE0, 0x6EA1BAF7, 0x3D8047F7]

A4_SITE = 0xBCCDA0
A4_DEVELIFIED = [0xAA1603E0, 0x9400058E, 0xF9402EA3, 0x7200001F, 0x1A9F06F7]
A4_NEW = [0x340000A0,                  # cbz  w0, 0xbccdb4      not blocked: decision unchanged
          0xB940FEC9,                  # ldr  w9, [x22, #0xfc]  steering state (1 = stuck reverse)
          0x7100053F,                  # cmp  w9, #1
          0x7A411AE4,                  # ccmp w23, #1, #4, ne   stuck: Z set; else decision == 1?
          0x1A800417]                  # cinc w23, w0, ne       1 + 1 = 2 (lift), or 1 (full brake)

MENU = [(0xA685A0, 0x52800C80, 0x52800AA0),   # handler, Easy -> Hard: mov w0,#100 -> #85
        (0xA67068, 0x52800C80, 0x52800AA0),   # label "Toggle to [next]": mov w0,#100 -> #85
        (0xA66F88, 0x7101903F, 0x7101543F)]   # level name: cmp w1,#100 -> #85 ("Hard")
A1B = (0xBD4308, 0x1E200908, NOP)
A2 = (0xBD41D4, 0x1E2C1000, 0x1E2E1000)
A3_SITES, A3_RD = (0x1008BC0, 0x1008DA0), 0
A5 = (0x135A240, 0x1E220100)
A5_DIV = {2: 1, 4: 2, 8: 3}           # divisor -> fbits
A6, A6_RD = (0xBD4370, 0x1E3A1001), 1
A7_KEEP = (0xBCDC88, 0xBCDC90, 12)     # movz/movk of the share kept (0.975)
A7_STEP = (0xBCDCA8, 0xBCDCB0, 9)      # movz/movk of the share moved (0.025)
A7_DEVELIFIED = [0x5293334C, 0x72A7EF2C, 0x52999809, 0x72A79989]


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f32_bits(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def bits_f32(w):
    return struct.unpack("<f", struct.pack("<I", w))[0]


def b(at, to):
    off = (to - at) >> 2
    assert -(1 << 25) <= off < (1 << 25)
    return 0x14000000 | (off & 0x3FFFFFF)


def _exp(n):
    """Exponent for bits b:c:d of an fmov imm8 (ARM VFPExpandImm, single):
    NOT(b):c:d - 3, so b = 0 gives 1..4 and b = 1 gives -3..0."""
    return ((n ^ 4) & 7) - 3


def fmov_imm8(x):
    """imm8 of `fmov s, #x`, or None when x is not encodable."""
    for imm8 in range(256):
        if fmov_value(0x1E201000 | (imm8 << 13)) == x:
            return imm8
    return None


def fmov_s(rd, x):
    imm8 = fmov_imm8(x)
    if imm8 is None:
        raise ValueError(f"{x} can't be written as one fmov immediate")
    return 0x1E201000 | (imm8 << 13) | rd


def fmov_value(w):
    """The value of `fmov s, #imm` word w, or None if w isn't one."""
    if w & 0xFFE01FE0 != 0x1E201000:
        return None
    imm8 = (w >> 13) & 0xFF
    return (-1) ** (imm8 >> 7) * (16 + (imm8 & 15)) / 16 * 2.0 ** _exp((imm8 >> 4) & 7)


def movz(rd, imm16):
    return 0x52800000 | (imm16 << 5) | rd


def movk16(rd, imm16):
    return 0x72A00000 | (imm16 << 5) | rd


def a1_words(e):
    """The 6 block words for E: ldr s1, c; ldr s8, E; fmadd; b; c; E."""
    if not 0.0 < e < 1.0:
        raise ValueError("--easy must be between 0 and 1")
    ew = f32(e)
    c = f32((1.0 - ew) / 100.0)
    # fmadd rounds once: 100 x c + E must be exactly 1.0 in float32 (nudge c by one ulp if not)
    for _ in range(4):
        if f32(100.0 * c + ew) == 1.0:
            break
        c = bits_f32(f32_bits(c) + (1 if f32(100.0 * c + ew) < 1.0 else -1))
    else:
        raise ValueError(f"no float32 step gives exactly 1.0 at skill 100 for E = {e}")
    return [0x1C000081,                # ldr  s1, 0xbd417c (c)
            0x1C000088,                # ldr  s8, 0xbd4180 (E)
            0x1F012008,                # fmadd s8, s0, s1, s8  (E + skill x c)
            b(A1_BLOCK + 12, A1_NEXT),  # b 0xbd4184
            f32_bits(c), f32_bits(ew)]


def a7_words(a):
    if not 0.0 < a < 0.5:
        raise ValueError("--dodge must be between 0 and 0.5")
    keep = f32(1.0 - a)
    step = f32(1.0 - keep)             # exact (Sterbenz): the two add up to 1.0 as in develified
    kw, sw = f32_bits(keep), f32_bits(step)
    return [movz(12, kw & 0xFFFF), movk16(12, kw >> 16), movz(9, sw & 0xFFFF), movk16(9, sw >> 16)]


def a7_value(ws):
    """The share moved per update for the 4 words, or None."""
    lo_k, hi_k, lo_s, hi_s = ws
    def imm(w, base, rd):
        return (w >> 5) & 0xFFFF if w & 0xFFE0001F == base | rd else None
    parts = [imm(lo_k, 0x52800000, 12), imm(hi_k, 0x72A00000, 12), imm(lo_s, 0x52800000, 9), imm(hi_s, 0x72A00000, 9)]
    if None in parts:
        return None
    keep, step = bits_f32(parts[1] << 16 | parts[0]), bits_f32(parts[3] << 16 | parts[2])
    return step if f32(keep + step) == 1.0 and f32(1.0 - step) == keep else None


def sites(part, value=None):
    """[(address, develified word, patched word)] of one part (value: its option)."""
    if part == "a1":
        e = DEFAULTS["a1"] if value is None else value
        copy = A1_DEVELIFIED + [b(CAVE + 24, A1_NEXT)]
        return ([(ASSIST, b(ASSIST, A1_BLOCK), b(ASSIST, CAVE))]
                + [(A1_BLOCK + 4 * i, o, n) for i, (o, n) in enumerate(zip(A1_DEVELIFIED, a1_words(e)))]
                + [(CAVE + 4 * i, o, n) for i, (o, n) in enumerate(zip(CAVE_DEVELIFIED, copy))])
    if part == "a1b":
        return [A1B]
    if part == "menu":
        return list(MENU)
    if part == "a2":
        return [A2]
    if part == "a3":
        t = DEFAULTS["a3"] if value is None else value
        if not 1.0 <= t <= 5.0:
            raise ValueError("--follow-window must be 1.0..5.0 s")
        return [(a, 0x1E229000, fmov_s(A3_RD, t)) for a in A3_SITES]
    if part == "a4":
        return [(A4_SITE + 4 * i, o, n) for i, (o, n) in enumerate(zip(A4_DEVELIFIED, A4_NEW))]
    if part == "a5":
        n = DEFAULTS["a5"] if value is None else value
        if n not in A5_DIV:
            raise ValueError("--stagger-div must be 2, 4 or 8")
        return [(A5[0], A5[1], 0x1E020100 | ((64 - A5_DIV[n]) << 10))]
    if part == "a6":
        dz = DEFAULTS["a6"] if value is None else value
        if not 0.25 < dz <= 4.0:
            raise ValueError("--deadzone must be above 0.25 and at most 4 m")
        return [(A6[0], A6[1], fmov_s(A6_RD, -dz))]
    if part == "a7":
        a = DEFAULTS["a7"] if value is None else value
        addrs = [A7_KEEP[0], A7_KEEP[1], A7_STEP[0], A7_STEP[1]]
        return [(ad, o, n) for ad, o, n in zip(addrs, A7_DEVELIFIED, a7_words(a))]
    raise KeyError(part)


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def word(d, a):
    return struct.unpack_from("<I", d, a)[0]


def part_state(d, part):
    """'develified', ('patched', value) or None (unrecognised)."""
    dev = sites(part)
    if all(word(d, a) == o for a, o, _ in dev):
        return "develified"
    if part == "a1":
        e = bits_f32(word(d, A1_BLOCK + 20))
        try:
            want = sites("a1", e)
        except ValueError:
            return None
        return ("patched", round(e, 4)) if all(word(d, a) == n for a, _, n in want) else None
    if part == "a3":
        vs = {fmov_value(word(d, a)) for a in A3_SITES}
        if len(vs) == 1 and None not in vs and all(word(d, a) & 0x1F == A3_RD for a in A3_SITES):
            return ("patched", vs.pop())
        return None
    if part == "a5":
        w = word(d, A5[0])
        for n, fb in A5_DIV.items():
            if w == 0x1E020100 | ((64 - fb) << 10):
                return ("patched", n)
        return None
    if part == "a6":
        w = word(d, A6[0])
        v = fmov_value(w)
        return ("patched", -v) if v is not None and v < -0.25 and w & 0x1F == A6_RD else None
    if part == "a7":
        v = a7_value([word(d, a) for a in (A7_KEEP[0], A7_KEEP[1], A7_STEP[0], A7_STEP[1])])
        return ("patched", round(v, 4)) if v is not None and v != a7_value(A7_DEVELIFIED) else None
    return ("patched", None) if all(word(d, a) == n for a, _, n in dev) else None


def write(d, part, value=None, restore=False):
    for a, o, n in sites(part, value):
        struct.pack_into("<I", d, a, o if restore else n)


def label(part, st):
    v = st[1]
    return part if v is None else f"{part}:{v:g}" if isinstance(v, float) else f"{part}:{v}"


def state(d):
    s = {p: part_state(d, p) for p in PARTS}
    if any(v is None for v in s.values()):
        return None
    on = [label(p, v) for p, v in s.items() if v != "develified"]
    return "develified (EA's AI constants)" if not on else "patched v1 (TEST BUILDS ONLY): " + ", ".join(on)


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    s = {p: part_state(d, p) for p in PARTS}
    if any(v is None for v in s.values()):
        return None
    on = [label(p, v) for p, v in s.items() if v != "develified"]
    return "ai-tune=" + "+".join(on) if on else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(DEFAULT_PARTS),
                   help=f"comma-separated, from {', '.join(PARTS)} (default: all but a1b)")
    p.add_argument("--easy", type=float, default=DEFAULTS["a1"], help="a1: corner factor at skill 0 (default 0.80)")
    p.add_argument("--follow-window", type=float, default=DEFAULTS["a3"], help="a3: first-lap follow window, s (default 1.5)")
    p.add_argument("--stagger-div", type=int, default=DEFAULTS["a5"], choices=sorted(A5_DIV), help="a5: step divisor (default 4)")
    p.add_argument("--deadzone", type=float, default=DEFAULTS["a6"], help="a6: off-line dead zone, m (default 1.0)")
    p.add_argument("--dodge", type=float, default=DEFAULTS["a7"], help="a7: lateral share per update (default 0.05)")
    p.add_argument("--restore", action="store_true", help="put every part back to develified")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    if state(d) is None:
        bad = [p for p in PARTS if part_state(d, p) is None]
        sys.exit(f"unexpected bytes in part(s) {', '.join(bad)}: not the v14.0.1 develified build, "
                 "or another tool wrote there?")
    if a.cmd == "check":
        print(state(d))
        return
    values = {"a1": a.easy, "a3": a.follow_window, "a5": a.stagger_div, "a6": a.deadzone, "a7": a.dodge}
    parts = PARTS if a.restore else [x.strip() for x in a.parts.split(",") if x.strip()]
    for x in parts:
        if x not in PARTS:
            sys.exit(f"unknown part {x!r} (parts: {', '.join(PARTS)})")
    try:
        for x in parts:
            write(d, x, values.get(x), restore=a.restore)
    except ValueError as e:
        sys.exit(str(e))
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
