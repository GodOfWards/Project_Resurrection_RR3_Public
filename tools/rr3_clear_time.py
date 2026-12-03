#!/usr/bin/env python3
"""Clear your own time from the debug menu (issue #639), by patching
libRealRacing3.so (v14.0.1, arm64, develified build). Version 1, untested
in game. Part of Project Resurrection's work on Real Racing 3. Not
affiliated with, endorsed or supported by Electronic Arts.
Guide: docs/clear-time.md (details: docs/details/clear-time-details.md;
research: analysis/clear-own-time.md).

Two debug menu entries in the PRR category (kept by the limited menu,
rr3_debug_menu.py trim, which keeps "PRR|"):
  PRR|Clear my time (tap)  EA's static entry 43 (was "Career|Win tapped
                           event"; same length): arms EA's tapped-event flag.
  PRR|Clear ALL my times   static entry 142 (was "OMP|Display p2p timing";
                           its byte is read by nothing else): arms it too,
                           plus "all".
The next event tapped in a career event list opens EA's "Are you sure?"
popup with our message; Yes resets the phone's best (m_bestRaceTime = -1,
the game's own "no time"; completion is kept, so no reward is given again)
on that event or on every event, saves the game, appends an order to
files/doc/prr_clear.dat and disarms. Every Cloudcell request header then
carries "rrclear:<event or all>:<nonce>" for each order less than 24 h old;
tools/rr3_cc_server.py v5.90 removes the time and ghost on the server once
per nonce. EA's own "Win tapped event" and "complete this series" cheats
are gone with this patch (the series list's reader of the flag reads 0).

  0x45ac01   label of entry 43 -> "PRR|Clear my time (tap)"
  0x3fe97d   label of entry 142 -> "PRR|Clear ALL my times"
  0xa69ef4   entry 43 handler -> b arm_one
  0xa717c8   entry 142 handler -> b arm_all
  0xdca5c0   tap handler: the popup message (add x1, x1, #0xf69) -> bl pick_msg
  0xdcded0   the popup's Yes (EA's operator(), "complete this event") -> b clear_cb
  0xed88b4   series list tap handler: ldrb w25, [x8] -> mov w25, #0
  0x1d04b28  Cloudcell request header writer: ldr x0, [x8, #0x10] -> b rrclear_hdr
             (after rr3_prr_secret.py's hook 0x1d04b24, which returns here)
  0xfed080   new code (tools/asm/rr3_clear_time.s), this tool's slice
             0xfed080..0xfed480 of cave 0xfec9c4..0xfede6c; the rest of the
             slice is zeroed so rr3_patch_sites.py shows it as ours.

File format (prr_clear.dat): text lines "<event id or all> <16 hex> <unix time>".

Usage:
  rr3_clear_time.py check LIB
  rr3_clear_time.py patch IN OUT [--restore]
  rr3_clear_time.py show FILE      (a prr_clear.dat: the header strings the server gets now)
  rr3_clear_time.py words BIN      (the CODE tuple from the assembled code, for maintainers)
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys
import time

VERSION = 1
CAVE, SLICE_END = 0xFED080, 0xFED480
ARM_ONE, ARM_ALL, PICK_MSG, CLEAR_CB, RRCLEAR_HDR = 0xFED080, 0xFED0A0, 0xFED0C0, 0xFED0DC, 0xFED220
# tools/asm/rr3_clear_time.s linked for 0xfed080 (build lines in that file).
CODE = (
    0xB0007C08, 0xF942E508, 0x52800029, 0x39000109, 0xB0007C08, 0xF9437908,
    0x3900011F, 0x17F915A3, 0xB0007C08, 0xF942E508, 0x52800029, 0x39000109,
    0xB0007C08, 0xF9437908, 0x39000109, 0xD65F03C0, 0xB0007C10, 0xF9437A10,
    0x39400211, 0x10001401, 0x34000051, 0x30001561, 0xD65F03C0, 0xA9AC7BFD,
    0x910003FD, 0xA90153F3, 0xA9025BF5, 0xF9400408, 0xF9400814, 0xF9414508,
    0x9127C113, 0xB0007C08, 0xF9437908, 0x39400115, 0x12800016, 0x350000F5,
    0xAA1303E0, 0xAA1403E1, 0x97E73992, 0xB40002A0, 0xB9000816, 0x14000013,
    0xF9400669, 0x9100426A, 0xEB0A013F, 0x540001E0, 0xB9003136, 0xF940052B,
    0xB40000CB, 0xAA0B03E9, 0xF940012B, 0xB4FFFF2B, 0xAA0B03E9, 0x17FFFFFD,
    0xF940092B, 0xF940016C, 0xEB09019F, 0xAA0B03E9, 0x54FFFE40, 0x17FFFFFB,
    0x90007C08, 0xF9440D08, 0xF9400100, 0x940ED0CF, 0xD28022C0, 0x9100C3E1,
    0xD2800102, 0xD2800003, 0x9438B1F0, 0xF100201F, 0x54000301, 0x910103E0,
    0x94000060, 0x910103E0, 0x50001201, 0x9438AACD, 0xB4000240, 0xAA0003F6,
    0xD2800000, 0x9438AAAD, 0xAA0003E4, 0xF9401BE3, 0xAA1603E0, 0x350000B5,
    0x30000EE1, 0xB9400282, 0x9438AC1E, 0x14000005, 0x30000EE1, 0xAA0303E2,
    0xAA0403E3, 0x9438AC19, 0xAA1603E0, 0x9438AABF, 0xB0007C08, 0xF942E508,
    0x3900011F, 0xB0007C08, 0xF9437908, 0x3900011F, 0xA9425BF5, 0xA94153F3,
    0xA8D47BFD, 0xD65F03C0, 0xA9A17BFD, 0x910003FD, 0xF9000BE8, 0x910403E0,
    0x9400003C, 0x910403E0, 0x10000DA1, 0x9438AAA9, 0xB4000680, 0xF9000FE0,
    0xD2800000, 0x9438AA89, 0xF90013E0, 0xF90017FF, 0x9100C3E0, 0x52800A01,
    0xF9400FE2, 0x9438AE1B, 0xB4000480, 0x9100C3E0, 0x50000AE1, 0x910203E2,
    0x910243E3, 0x9102E3E4, 0x9438ABDC, 0x71000C1F, 0x54FFFE81, 0xF94013E8,
    0xF9405FE9, 0xCB090108, 0xD28A3009, 0xF2A00029, 0xEB09011F, 0x54FFFDA2,
    0x910313E0, 0xD2800781, 0x10000962, 0x910203E3, 0x910243E4, 0x9438B15D,
    0x7100241F, 0x54FFFCAB, 0x7100EC1F, 0x54FFFC6C, 0xB900C3E0, 0x11001002,
    0xAA1303E0, 0x910303E1, 0x94334292, 0xF94017E8, 0x91000508, 0xF90017E8,
    0xF100411F, 0x54FFFB23, 0xF9400FE0, 0x9438AA7D, 0xF94017E8, 0xB5000068,
    0x910403E0, 0x9438ADCD, 0xF9400BE8, 0xA8DF7BFD, 0xF9400900, 0x14345E04,
    0xA9BE7BFD, 0x910003FD, 0xF9000BE0, 0x940AE131, 0xAA0003E3, 0xF9400BE0,
    0xD2801C01, 0x50000582, 0x9438B13C, 0xA8C27BFD, 0xD65F03C0, 0x61656C43,
    0x6F792072, 0x62207275, 0x20747365, 0x656D6974, 0x206E6F20, 0x73696874,
    0x65766520, 0x202C746E, 0x65726568, 0x646E6120, 0x6C6E6F20, 0x3F656E69,
    0x656C4300, 0x41207261, 0x79204C4C, 0x2072756F, 0x74736562, 0x6D697420,
    0x202C7365, 0x65726568, 0x646E6120, 0x6C6E6F20, 0x3F656E69, 0x20752500,
    0x36313025, 0x20786C6C, 0x0A646C25, 0x6C6C6100, 0x31302520, 0x786C6C36,
    0x646C2520, 0x3125000A, 0x25207335, 0x20733933, 0x00646C25, 0x6C637272,
    0x3A726165, 0x253A7325, 0x00610073, 0x73250072, 0x5F727270, 0x61656C63,
    0x61642E72, 0x00000074,
)
# The words of the dead function in this tool's slice (256 words).
CAVE_DEVELIFIED = (
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008,
    0x910043E1, 0xAA1303E0, 0x94000763, 0x394063E8, 0x36000068, 0xF94017E0,
    0x9438AA9C, 0x910043F8, 0x91002314, 0xF0FF9D81, 0x0F030480, 0x52800028,
    0x91208821, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B3D6, 0xB0FF9CE8, 0x3DC3DD00, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909,
    0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x94000736,
    0x394063E8, 0x36000068, 0xF94017E0, 0x9438AA6F, 0x910043F8, 0x91002314,
    0xD0FFA101, 0x0F030480, 0x52800028, 0x91334421, 0xAA1403E0, 0xA901FFFF,
    0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B3A9, 0xF0FF9CE8,
    0x3DC04500, 0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008,
    0x910043E1, 0xAA1303E0, 0x94000709, 0x394063E8, 0x36000068, 0xF94017E0,
    0x9438AA42, 0x910043F8, 0x91002314, 0x90FFA2A1, 0x0F030480, 0x52800028,
    0x91388021, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B37C, 0xF0FF9CC8, 0x3DC20900, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909,
    0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x940006DC,
    0x394063E8, 0x36000068, 0xF94017E0, 0x9438AA15, 0x910043F8, 0x91002314,
    0x90FF9F81, 0x0F030480, 0x52800028, 0x911FA421, 0xAA1403E0, 0xA901FFFF,
    0xF90017FF, 0xA903FFFF, 0xFD001BE0, 0xB90013E8, 0x9417B34F, 0x90FF9CE8,
    0x3DC37500, 0x52A80008, 0xB90043E8, 0x3D800FE0, 0xF94002E8, 0xF94002A9,
    0xEB09011F, 0x54000222, 0xB94013E9, 0x9100830A, 0xB9000109, 0xF9400A89,
    0x3DC00280, 0xF9000D09, 0x3C808100, 0xA900FE9F, 0xF900029F, 0xF9400949,
    0x3DC00140, 0x9100E10A, 0xF9001909, 0x3D800900, 0xF90002EA, 0x14000008,
    0x910043E1, 0xAA1303E0, 0x940006AF, 0x394063E8, 0x36000068, 0xF94017E0,
    0x9438A9E8, 0x910043F8, 0x91002314, 0x90FF9DE1, 0x0F030480, 0x52800028,
    0x91242821, 0xAA1403E0, 0xA901FFFF, 0xF90017FF, 0xA903FFFF, 0xFD001BE0,
    0xB90013E8, 0x9417B322, 0xF0FF9CC8, 0x3DC02900, 0x52A80008, 0xB90043E8,
    0x3D800FE0, 0xF94002E8, 0xF94002A9, 0xEB09011F, 0x54000222, 0xB94013E9,
    0x9100830A, 0xB9000109, 0xF9400A89, 0x3DC00280, 0xF9000D09, 0x3C808100,
    0xA900FE9F, 0xF900029F, 0xF9400949, 0x3DC00140, 0x9100E10A, 0xF9001909,
    0x3D800900, 0xF90002EA, 0x14000008, 0x910043E1, 0xAA1303E0, 0x94000682,
    0x394063E8, 0x36000068, 0xF94017E0, 0x9438A9BB, 0x910043F8, 0x91002314,
    0xD0FFA041, 0x0F030480, 0x52800028, 0x910D9421,
)
SLICE_WORDS = (SLICE_END - CAVE) // 4


def b(src, dst, link=False):
    """b / bl from src to dst."""
    return (0x94000000 if link else 0x14000000) | (((dst - src) >> 2) & 0x3FFFFFF)


def text(s, n):
    """s as n bytes (NUL padded) for a byte part."""
    return s.encode().ljust(n, bytes(1))


# Word parts: (address, develified words, {version: words}). .text VMA == file offset.
PARTS = [
    (CAVE, CAVE_DEVELIFIED, {1: CODE + (0,) * (SLICE_WORDS - len(CODE))}),
    (0xA69EF4, (0xB000A828,), {1: (b(0xA69EF4, ARM_ONE),)}),          # entry 43: adrp -> b arm_one
    (0xA717C8, (0xB000A7E8,), {1: (b(0xA717C8, ARM_ALL),)}),          # entry 142: adrp -> b arm_all
    (0xDCA5C0, (0x913DA421,), {1: (b(0xDCA5C0, PICK_MSG, True),)}),   # add x1, x1, #0xf69 -> bl pick_msg
    (0xDCDED0, (0xD10543FF,), {1: (b(0xDCDED0, CLEAR_CB),)}),         # sub sp, sp, #0x150 -> b clear_cb
    (0xED88B4, (0x39400119,), {1: (0x52800019,)}),                    # ldrb w25, [x8] -> mov w25, #0
    (0x1D04B28, (0xF9400900,), {1: (b(0x1D04B28, RRCLEAR_HDR),)}),    # ldr x0, [x8, #0x10] -> b rrclear_hdr
]
# Byte parts (.rodata labels; the initializer copies the old length, so
# the new label has the same length): (address, develified, {version: bytes}).
BYTE_PARTS = [
    (0x45AC01, text("Career|Win tapped event", 24), {1: text("PRR|Clear my time (tap)", 24)}),
    (0x3FE97D, text("OMP|Display p2p timing", 23), {1: text("PRR|Clear ALL my times", 23)}),
]
# The cave (tables/lib-code-caves.csv) requires nothing.
REQUIRES = []
FRESH_S = 24 * 3600


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def words(part, v):
    addr, develified, by_version = part
    return by_version.get(v, develified)


def version(d):
    """0 develified, 1 patched, None unrecognised."""
    have = [struct.unpack_from(f"<{len(p[1])}I", d, p[0]) for p in PARTS]
    have_b = [bytes(d[p[0]:p[0] + len(p[1])]) for p in BYTE_PARTS]
    for v in (0, 1):
        if all(h == words(p, v) for h, p in zip(have, PARTS)) and \
                all(h == words(p, v) for h, p in zip(have_b, BYTE_PARTS)):
            return v
    return None


def state(d):
    v = version(d)
    if v is None:
        return None
    return f"patched v{v} (PRR|Clear my time, PRR|Clear ALL my times)" if v else "develified"


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised."""
    v = version(d)
    return None if v is None else "" if v == 0 else "clear-time"


def apply(d, v):
    for p in PARTS:
        w = words(p, v)
        struct.pack_into(f"<{len(w)}I", d, p[0], *w)
    for p in BYTE_PARTS:
        bb = words(p, v)
        d[p[0]:p[0] + len(bb)] = bb


def header_strings(path, now=None):
    """What rrclear_hdr sends for a prr_clear.dat: lines < 24 h old, at most 16."""
    now = int(time.time() if now is None else now)
    out = []
    for line in open(path, encoding="ascii", errors="replace"):
        f = line.split()
        if len(f) < 3:
            continue
        try:
            t = int(f[2])
        except ValueError:
            continue
        if 0 <= now - t < FRESH_S and len(out) < 16:
            out.append(f"rrclear:{f[0][:15]}:{f[1][:39]}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    sub.add_parser("show").add_argument("file")
    sub.add_parser("words").add_argument("bin")
    a = ap.parse_args()

    if a.cmd == "show":
        print("\n".join(header_strings(a.file)) or "nothing to send (no line under 24 h old)")
        return
    if a.cmd == "words":
        raw = open(a.bin, "rb").read()
        print(", ".join(f"0x{w:08X}" for w in struct.unpack(f"<{len(raw) // 4}I", raw)))
        return
    d = load(a.lib if a.cmd == "check" else a.inp)
    s = state(d)
    if s is None:
        sys.exit("unexpected bytes at a patch site or in the code area: not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(s)
        return
    apply(d, 0 if a.restore else VERSION)
    open(a.out, "wb").write(gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d))
    print(f"{a.out}: {state(d)}")


if __name__ == "__main__":
    main()
