#!/usr/bin/env python3
"""Framerate Target (60 / 120 FPS on 120 Hz screens) and Max Graphics for RR3
iOS (RealRacing3 14.0.1). Made by hand by Simon (the iOS dev team) for
i11-beta (2026-11-12); this tool writes the same bytes, so `patches` reads
i11 and later builds. iOS only. Every byte:
ios/docs/details/ios-patch-details.md section 40.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.6 (2026-11-26): also accepts debug-menu `trim@v17` (v1.13: trim
v16, Android trim v13's Reset Events, with this tool's check at the same
+0x44, as v15). No byte of this tool changed.
Version 1.5 (2026-11-26): also accepts debug-menu `settings@v10` and
`@v12` (v1.12: settings v8 + PRR|Old soundtrack, #957; this tool's two
hooks at the same offsets, and the soundtrack's flag is bit 4 of the same
word, next to this tool's bits 2 and 3, which its save code keeps). No
byte of this tool changed.
Version 1.4 (2026-11-19): also accepts debug-menu `trim@v15` (v1.11: trim
v14, Android trim v10's Add VP, with this tool's check at the same +0x44,
so its jump back to `skip` 0x102b5144c still lands right). No byte of this
tool changed.
Version 1.3 (2026-11-19): also accepts debug-menu `settings@v8` (v1.10:
settings v7, AI Skill Dead survives profile saves, #911, + this tool's two
hooks at the same offsets). No byte of this tool changed.
Version 1.2 (2026-11-15): revision `graphics@v2` = Simon's new i11
(2026-11-15, md5 c6a51dc7917f417592bced503b95fdfc, with AppData removed):
v1 plus a **startup toast** that shows "Project: Resurrection", "This is a
non-profitable project" and "From the community, for the community" one
after another, drawn with UIKit (UIView, UILabel, fade animations),
1,805 bytes at 0x102b4ec00 hooked from this tool's own code (0x102b53b78),
state in 0x10332f720..0x10332f740. Needs trim v13 (or v9/v11). The default;
`--graphics-version 1` writes v1 (i11-beta, i12-beta). Section 48.
Version 1.1 (2026-11-13): also accepts debug-menu `trim@v11` (v1.7: trim
v10, Android trim v9's list, with this tool's check; same code at the same
address, so the check's jump back to the filter's `skip` 0x102b5144c still
lands right). No byte of this tool changed.
Version 1.0 (2026-11-13). Not tested by us; the effects below are read
from the instructions, not confirmed on an iPhone.

One part, `graphics`. Needs rr3_ios_debug_menu.py `settings@v6`, `@v8`, `@v10` or `@v12` and
`trim@v9` or `trim@v11` (Simon's hooks in that tool's code, which jump into
this one): patch the debug menu with `--settings-version 6 --trim-version
11` (or 9) first.
  Framerate Target  debug menu `System|Toggle Framerate Cap - Capped:`
                    becomes "PRR|Framerate Target (60 in TT/OMP): " with
                    the values "60 FPS" / "120 FPS"; its handler
                    (0x100931350) flips the byte 0x10332f700 and saves the
                    settings file (bit 2 of its flag word). The code checks
                    once whether the screen does 120 Hz (UIScreen
                    maximumFramesPerSecond >= 120, cached in 0x10332f712)
                    and sets the display link's preferred frame rate range
                    with setPreferredFrameRateRange: (30/60/60 or
                    60/120/120), from the display-link setup (0x1009266e8)
                    and the game's frame-rate change (0x10092876c). Below
                    120 Hz the entry is hidden (trim v9's / v11's check). The label
                    says Time Trials and OMP stay at 60 (not traced here).
  Max Graphics      `System|Show Load State` becomes "PRR|Max Graphics
                    (restart): " (byte 0x10332f710, bit 3 of the settings
                    flag word; shown ON while the byte is 0). At start
                    (0x1007297b4, graphics settings init), while ON, a block
                    of quality fields of that settings object are set to
                    their highest; four quality getters and a texture-size
                    and a scale getter are replaced by constants
                    (0x10092623c..0x10092721c) whatever the setting.
The flag bytes 0x10332f700..0x10332f712 are in the zero-filled tail of the
__DATA segment after __bss (ends 0x10332f6d0). The code is at
0x102b539a0..0x102b53e68 (slot 0x102b539a0..0x102b54000, after
rr3_ios_lts_filter.py's 1,688 bytes). It holds an unused earlier copy of the
settings hooks (0x102b53bc0..0x102b53be8); kept as Simon wrote it.

Usage:
  rr3_ios_graphics.py check EXE
  rr3_ios_graphics.py patch IN OUT [--graphics-version 1|2] [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402
import rr3_ios_debug_menu as dm  # noqa: E402

NAME = "graphics"
VERSION = "1.6"
CAVE = 0x102B539A0
CAVE_END = 0x102B54000
FPS_FLAG, MAXGFX_FLAG = 0x10332F700, 0x10332F710
# Simon's bytes from i11-beta (2026-11-12)
CODE = bytes.fromhex(
    "363020465053000031323020465053007365745072656665727265644672616d"
    "655261746552616e67653a0000000000f000001409015c3949020034e83700d0"
    "083147f9a80100b409eb9f520901098b2a0140b95f490071600000545f610071"
    "c10000542b8d40f9cb0000b50bc141b97f0d007161000054000f8052c0035fd6"
    "80078052c0035fd6f657bda9f44f01a9fd7b02a9fd830091f30300aaf403012a"
    "c82f00b0091587b92a0080526a6a29380a3400f054b90fb9090d87b9756a69f8"
    "950500b4e83e0090140507b9e00315aa827e4093eb0fdf97e83e0090168543f9"
    "f60100b560f9ff10d07cdc97f60300aae00315aa612e00d021b841f9e20316aa"
    "100000f010f244f900023fd64000003516008092e83e0090168503f9df0600b1"
    "c00200549ff20071e1000054083ea8520001271e084ea8520101271e2240201e"
    "06000014084ea8520001271e085ea8520101271e2240201ee00315aae10316aa"
    "100000f010f244f900023fd603000014e83e00901f0507b9fd7b42a9f44f41a9"
    "f657c3a8c0035fd6f44fbea9fd7b01a9fd430091f30300aaa6ffff97e103002a"
    "e00313aafd7b41a9f44fc2a8b7ffff17fd7bbfa9fd0300919effff97e83e0090"
    "090547b91f00096b80000054e103002ae00315aaadffff97e00315aafd7bc1a8"
    "c0035fd6fd7bbfa9fd030091e83e009009015c392901005209011c391f0507b9"
    "98f6ff97682f00b000e141f92541df973c2fdd97cb8bdd97fd7bc1a8c999dc17"
    "0d0100392e090253ef3e0090ee011c39ff0507b9cdf6ff17ec3e00908c015c39"
    "08090c2a0a200229c0035fd6fd7bbfa9fd0300918300001469860039698a0039"
    "698e00396992003969960039699a0039699e003969d2003969d6003969da0039"
    "6932013969360139693a0139699e013969a2013969b2063969c2063969c60639"
    "7fa600397fa207397f3a00b97f3e00b97f4200b97f4600b97f4a00b97f5200b9"
    "7f5600b97f7a00b909008012698a01b909f0a752696e00b9697200b9697600b9"
    "69aa01b9000080520b277797200080520c277797fd7bc1a8e8370090c7566f17"
    "5052527c4d6178204772617068696373202872657374617274293a2000000000"
    "e83e009009495c39890000343f090071e0179f1ac0035fd6f44fbea9fd7b01a9"
    "fd43009133008052742f00b080fe41f9200200b4282e00f002fd40f9c1d5dd97"
    "a001003480fe41f9ae18de97fd031daa057bdc97400100b4f40300aa811dde97"
    "1fe001f14800805213a1931ae00314aaf17adc97e83e009013491c397f0a0071"
    "e0179f1afd7b41a9f44fc2a8c0035fd62b0140f9ac0100587f010ceb01010054"
    "e007bea9e27b01a9d6ffff97e903002ae27b41a9e007c2a8a9b6fe34ff8306d1"
    "cb2f5e171f2003d55052527c4672616dfd7bbfa9fd030091caffff97fd7bc1a8"
    "00e4ff34e83e009009015c39a9e3ff340bffff170d0100392e0902532f0d0353"
    "e83e00900e011c391f0507b90f411c392e0080520e451c394cf6ff17ec3e0090"
    "8d015c39ad01001208090d2a8d415c39ad010012080d0d2a0a200229c0035fd6"
    "e83e009009455c39690200352900805209451c39ff8300d1ff7f00a9ff7f01a9"
    "e00300915ff6ff97e80340f9a9d2fe581f0109ebe1000054e91740b92a090253"
    "2b0d0353e83e00900a011c390b411c39ff830091e83e009009415c39c9f1ff35"
    "2900805265ffff17")
assert len(CODE) == 1224 and CAVE + len(CODE) <= CAVE_END
SITES = [
    (0x1002BAE78, bytes.fromhex("a87c01d008213991080140f9097144b93f010071e9179f1a097104b9"),
     bytes.fromhex("a88301b008411c91090140392901005209010039655aa2141f2003d5")),   # Max Graphics entry handler (was System|Show Load State's): flip 0x10332f710, b toggle_saved
    (0x1002EC414, bytes.fromhex("e81401b008712b91e91401b029612b91"),
     bytes.fromhex("284301f008812691294301f029a12691")),   # Framerate entry value text: "No"/"Yes" -> "60 FPS"/"120 FPS"
    (0x1002EC7FC, bytes.fromhex("287b019008213991080140f9087144b9"),
     bytes.fromhex("088201f008411c91080140391f2003d5")),   # Max Graphics entry value: read 0x10332f710
    (0x1002EC820, bytes.fromhex("0101899a"),
     bytes.fromhex("0111899a")),   # ... shown inverted (flag 0 = ON)
    (0x100314FC4, bytes.fromhex("20038052"),
     bytes.fromhex("00048052")),   # Show Load State label: 32-byte buffer
    (0x100314FD0, bytes.fromhex("a003d53c80c6843d881301f008b13891"),
     bytes.fromhex("a003d63c80c6843de84101f008813291")),   # ... label -> "PRR|Max Graphics (restart): "
    (0x100314FE8, bytes.fromhex("08f140f808f000f8"),
     bytes.fromhex("00c1c03c00c0803c")),   # ... copy 28 bytes
    (0x100314FF8, bytes.fromhex("1f5c0039"),
     bytes.fromhex("1f700039")),   # ... terminator at +0x1c
    (0x1006E3410, bytes.fromhex("09708252090aa9722101271e090080d20020211e"),
     bytes.fromhex("0820201e4d020054080440f9000140b9c0035fd6")),   # frame-time function 0x1006e3408 rewritten: s0 > 0 returns [[x0+8]]
    (0x1007297B4, bytes.fromhex("285901d0"),
     bytes.fromhex("0ea99014")),   # graphics settings init: b 0x102b53bec (Max Graphics block)
    (0x10092623C, bytes.fromhex("c402f897"),
     bytes.fromhex("80008052")),   # quality getter call -> mov w0,#4
    (0x1009262B8, bytes.fromhex("8602f897"),
     bytes.fromhex("20008052")),   # quality getter call -> mov w0,#1
    (0x1009266E8, bytes.fromhex("e00315aa"),
     bytes.fromhex("1ab58894")),   # display-link setup: bl 0x102b53b50 (apply the frame-rate range)
    (0x100926FF0, bytes.fromhex("74fff797"),
     bytes.fromhex("00102e1e")),   # scale getter call -> fmov s0,#1.0
    (0x1009271C0, bytes.fromhex("c4fef797"),
     bytes.fromhex("20008052")),   # quality getter call -> mov w0,#1
    (0x10092721C, bytes.fromhex("ccfef797"),
     bytes.fromhex("00408052")),   # texture size getter call -> mov w0,#0x200
    (0x10092876C, bytes.fromhex("28410190"),
     bytes.fromhex("efac8814")),   # frame-rate change: b 0x102b53b28
    (0x100931350, bytes.fromhex("fd7bbfa9"),
     bytes.fromhex("0d8a8814")),   # Toggle Framerate Cap handler: b 0x102b53b84 (flip 0x10332f700, save)
    (0x100931374, bytes.fromhex("fd7bbfa9fd030091684001f0"),
     bytes.fromhex("e84f01d000015c39c0035fd6")),   # frame-rate cap getter: return the byte 0x10332f700
    (0x10258802D, b"System|Toggle Framerate Cap - Capped:", b"PRR|Framerate Target (60 in TT/OMP): "),   # entry label
    (CAVE, bytes(len(CODE)), CODE),   # new code and strings, 1,224 bytes (Simon's)
]


# graphics@v2 (v1.2): Simon's i11 of 2026-11-15 (md5 c6a51dc7...): v1 plus the
# startup toast. The rate-apply path's last `mov x0, x21` (0x102b53b78, in
# CODE) becomes `bl 0x102b4ec00`; the toast (1,805 bytes at 0x102b4ec00,
# after __eh_frame) runs once per frame from there, ends with `mov x0, x21;
# ret`, and keeps its state in 0x10332f720..0x10332f740 (state, timer, start
# time, the UIView).
TOAST_CAVE = 0x102B4EC00
TOAST = bytes.fromhex(
    "083f00b008811c91090140b93f210071c2140054ff4302d1ee3f006dec37016d"
    "ea2f026de827036df96b04a9f76305a9f55b06a9f35307a9fd7b08a9fd030291"
    "f30308aaf51100b4e00315aaadc3df97f40300aa741100b4d781dc970840601e"
    "690240b9090200343f050071200400543f090071400500543f0d0071e0060054"
    "3f110071a00800543f150071400a00543f190071000c00543f1d0071a00d0054"
    "78000014690a40fd2821601e61000054680a00fd0941601ee00314aa71fcdc97"
    "4820601eed0d00544020631eac0000540039691ee127005c0020611e2b0d0054"
    "680600fd29008052690200b965000014690640fd0039691e0127005c0020611e"
    "0b0c0054772d0030980000947f0600f949008052690200b95a00001465000094"
    "690640fd2821601e61000054680600fd540000140039691e4125005c0020611e"
    "0b0a0054630000947f0600f969008052690200b94b000014690640fd2821601e"
    "61000054680600fd460000140039691e8124005c0020611e4b08005470000094"
    "372a0070790000947f0600f989008052690200b93b00001446000094690640fd"
    "2821601e61000054680600fd350000140039691ea121005c0020611e2b060054"
    "440000947f0600f9a9008052690200b92c000014690640fd2821601e61000054"
    "680600fd270000140039691ea120005c0020611e6b0400545100009477270010"
    "5a0000947f0600f9c9008052690200b91c00001427000094690640fd2821601e"
    "61000054680600fd160000140039691e011e005c0020611e4b02005425000094"
    "7f0600f9e9008052690200b90d000014690640fd2821601e61000054680600fd"
    "080000140039691ec11c005c0020611e8b0000543200009409018052690200b9"
    "fd7b48a9f35347a9f55b46a9f76345a9f96b44a9e827436dea2f426dec37416d"
    "ee3f406dff430291e00315aac0035fd6fd7bbfa9fd030091620e40f9620000b4"
    "e00314aaeffcdc97fd7bc1a8c0035fd6fd7bbfa9fd030091760e40f9d60200b4"
    "001c0010518edc97f90300aac01c0070b68fdc97e10300aae00319aae2031faa"
    "e3031faa648edc97e00319aaa017005c6ccdde97e00316aae003679e01cdde97"
    "001c0010a98fdc97e10300aae00319aa598edc97fd7bc1a8c0035fd6fd7bbfa9"
    "fd030091760e40f9d60000b47f0e00f9e00316aae38ede97e00316aa668edc97"
    "fd7bc1a8c0035fd6fd7bbea9e80b00fdfd030091e00314aac2fbdc974940601e"
    "6a40601e2821601eed1100544821601ead110054e00314aa12adde974b40601e"
    "00160010218edc97f90300aae68ddc97f60300aa961000b4760e00f9e00316aa"
    "02008052cf47df97e00316aa220080525cdbde97c0140070148edc97fa0300aa"
    "4011005c6111005cb616dd97e20300aae00316aa43d2de97e00316aae003679e"
    "c8ccde9700130070088edc97ce8ddc97f80300aa980a00b4e00318aa02008052"
    "b847df97e0031aaa260fdd97e20300aae00318aa33d2de97e0031aaa89c1df97"
    "e20300aae00318aa1e3fdf9740110070f68ddc97200e005c428cdf97e20300aa"
    "e00318aad7f4de97e00318aa220080d20c3fdf97e00318aa220080d2c919df97"
    "e00f0050e98ddc97e20317aa4d86df97e20300aae00318aafa3edf97e00318aa"
    "8061df97e00318aa76fbdc97a00b005c4c28601e600c005c2039601e8c79601e"
    "8c41641e200b005c6d28601ead41641e2e396c1ea00b005cce09601ece41641e"
    "800a005c6029601e810a005c0068611e4f396d1eef39601eef41641ee00316aa"
    "c041601ee141601e8241601ea341601e4cf5de97e00318aae003679ee103679e"
    "8241601ea341601e46f5de97e00316aa6c12de97fa0300aa8108005ca009611e"
    "70e1de97e0031aaa8008005cdd4fdf97e00316aae20318aa82d9dc97e00318aa"
    "e58ddc97e00314aae20316aa7dd9dc97e00314aae20316aa42fcdc9740080070"
    "128fdc97e10300aae00319aae2031faae3031faac08ddc97e00319aae002005c"
    "c8ccde97e00316aa4005005c5dccde9780070010058fdc97e10300aae00319aa"
    "b58ddc97e80b40fdfd7bc2a8c0035fd6000000000000f03f000000000000d03f"
    "0000000000000040000000000000004000000000000008407b14ae47e17ac43f"
    "0ad7a3703d0ac73f9a9999999999b93f3d0ad7a3703dea3f0000000000002e40"
    "0000000000004640000000000000344000000000000040400000000000004640"
    "0000000000004040000000000000e03f000000000000f03f000000008087c340"
    "5549566965770055494c6162656c005549436f6c6f72005549466f6e74004e53"
    "537472696e6700626567696e416e696d6174696f6e733a636f6e746578743a00"
    "636f6d6d6974416e696d6174696f6e730050726f6a6563743a20526573757272"
    "656374696f6e00546869732069732061206e6f6e2d70726f66697461626c6520"
    "70726f6a6563740046726f6d2074686520636f6d6d756e6974792c20666f7220"
    "74686520636f6d6d756e697479")
assert len(TOAST) == 1805 and TOAST_CAVE + len(TOAST) <= 0x102B4F400
TOAST_HOOK = 0x102B53B78
CODE_V2 = bytearray(CODE)
CODE_V2[TOAST_HOOK - CAVE:TOAST_HOOK - CAVE + 4] = bytes.fromhex("22ecff97")   # mov x0,x21 -> bl 0x102b4ec00
assert CODE[TOAST_HOOK - CAVE:TOAST_HOOK - CAVE + 4] == bytes.fromhex("e00315aa")
TOAST_FLAGS = (0x10332F720, 0x10332F740)
SITES_V2 = SITES[:-1] + [(CAVE, bytes(len(CODE)), bytes(CODE_V2)), (TOAST_CAVE, bytes(len(TOAST)), TOAST)]


class Graphics(dm.Versioned):
    def apply(self, d, args, restore):
        if not restore and (dm.settings_version(d) not in dm.SETTINGS_GRAPHICS
                            or dm.trim_version(d) not in dm.TRIM_GRAPHICS):
            raise SystemExit("graphics needs rr3_ios_debug_menu.py settings v6, v8, v10 or v12 and trim v9, v11, "
                             "v13, v15 or v17 (their hooks jump into this code): patch the debug menu with --parts "
                             "...,settings,trim --settings-version 12 --trim-version 17 first")
        v = getattr(args, "graphics_version", None) or self.latest
        if not restore and v == 2 and dm.trim_version(d) in (10, 11):
            raise SystemExit("graphics@v2's toast sits where trim v10/v11 keep their list: use "
                             "--trim-version 13 (the same menu, list at 0x102b4f400)")
        super().apply(d, args, restore)


PARTS = {"graphics": Graphics({1: SITES, 2: SITES_V2}, {2: "@v2"}, "graphics_version", default=2,
                                 shared=[TOAST_CAVE])}   # i12-beta: trim v11's list sits there


def add_args(p):
    p.add_argument("--graphics-version", type=int, choices=[1, 2], default=2,
                   help="2 (default): Simon's i11 of 2026-11-15, with the startup toast; 1: i11-beta's")
DEFAULT_PARTS = list(PARTS)


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
