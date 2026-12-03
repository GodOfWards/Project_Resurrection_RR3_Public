#!/usr/bin/env python3
"""Manual gearbox for touch players in RR3 iOS (RealRacing3 14.0.1). The iOS
twin of tools/mods/rr3_gearbox.py v2 (`gearbox@v2=switch+zones+mode`, b61's
v1 fixed; issue #955). Every byte: ios/docs/details/ios-patch-details.md
section 67.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Based on PhilouFox's mod (Discord, 2026-11-19); re-made by Project
Resurrection as our own patch. A mod's tool, so it lives in ios/tools/mods/
(ios/tools/mods/README.md); same rules as every iOS patch tool.

Version 1.0 (2026-11-26). Not tested on an iPhone.

Settings > Display > HUD gets a Transmission switch (Auto / Manual). With
Manual and a tilt control method (Tilt A, B, C, C flipped), the player's
car has a manual gearbox and invisible zones on the screen shift up and
down. AI cars, Wheel and Buttons players stay automatic. The same parts,
zones, flag and file format as Android v2; `contents()` reports
`gearbox@v2=switch+zones+mode` (= Android's entry).

Parts (--parts, comma-separated; default switch,zones,mode). Every part
also writes the shared code (ios/tools/asm/rr3_ios_gearbox.s):
  0x102b52ec0..0x102b53170  the hooks' routines (688 bytes; slot up to
                            0x102b53200, the unused tail of
                            rr3_ios_browser_links.py's slot, whose CAVE_END
                            is now 0x102b52ec0)
  0x102b50480..0x102b50624  the flag and the file (420 bytes; slot up to
                            0x102b50800, after rr3_ios_selector_times.py's
                            code, which ends 0x102b50460;
                            0x102b50460..0x102b50480 stays zero)
The code is written while any part is on and put back to zeros with the
last part's --restore.

  switch  0x10024f4c4  bl 0x100550ad8 -> bl 0x102b52ec0 (gb_setup)
              [Android 0xd9de84] The Display screen's setup 0x10024f3fc
              sets its switch [x19+0x2b0], then finds widget 0x520aea0e
              (SWITCH_MANUAL_GEARBOX; vtable +0x28) and dynamic_casts it to
              GuiSwitch (typeinfos 0x102bbf3b0 -> 0x102bc9cf8, as the
              constructor 0x10024eac4), and sets it from the flag. No such
              widget (EA's DisplayMenu.gui): nothing more happens.
          0x10024f7f4  ldr w1, [x0, #0x34] -> b 0x102b52f20 (gb_handler)
              [0xd9e298] The screen's button handler 0x10024f7b8: event 3
              on widget 0x520aea0e stores the switch's new state (+0x281,
              1 = Manual) in the flag, writes the file and returns
              (0x10024fb14); anything else goes on at 0x10024f7f8.
  zones   0x10009f684  ldr x21, [x23, #0xb0] -> bl 0x102b52fe0 (gb_zones)
              [0xb1db08] OnTouchBegin 0x10009f5f4 (x23 = G+0xf840). As
              Android: a touch that hits nothing or a pedal widget, with no
              drag race listener, the flag on, a tilt method
              (GetControlMethod 0x10007b3c8, IsTiltMethod 0x1006f7ed4) and
              in a zone gets x21 = 0 (no pedal) and shifts car 0
              ([G+0x47e8]) once: mode 2 only, not reversing (car+0x814),
              no shift under way; up while gear < count-1; down as the
              input update does (0x10094b69c..: not from neutral, refused
              if it would over-rev: 0x10099e39c, 0x10099d1e8, 0x10099c6ec),
              ChangeGear 0x10099f3b4. Zones: fractions of the screen
              object [0x103255e40]'s +8 / +0xc:
                Tilt A (0), C (8), C flipped (9): x 80-100%,
                  up y 0-50%, down y 50-100%
                Tilt B (2): x 29-71%, up y 42-70%, down y 70-98%
  mode    0x10094b45c  ldr w8, [x8, #0x2a0] -> bl 0x102b52f8c (gb_mode_pre)
              [0xc29378] The car input update 0x10094b400 reads the mode
              (transmission car+0x468, +0x2a0) and skips its manual path
              when it is 0; with the flag on and a tilt method it now stores
              2 first. x0 (car) and x1 (dt) are kept.
          0x10094b59c  str wzr, [x8, #0x2a0] -> bl 0x102b52fbc (gb_mode)
              [0xc294b0] Further on (touch: actions 0x22/0x23 unbound) it
              writes mode 0 every frame; now 2 with Manual and a tilt
              method, else 0. x0 (car) is kept.

The flag: the value of the debug tweakable 0x267
(TWEAKABLE_TRANSMISSION_REPORTING), [0x10324f478] + 0x12088, through its
value pointer at +0x12090 (Android's layout). Bit 31 = the file was read,
bit 0 = Manual. The one game reader (0x10099cb6c) logs a gear report when
the value is >= 1; with bit 31 set it is negative, so no report. 0 = not
read yet. No flag bytes of our own.

<Documents>/gearbox.dat (not the game save), 12 bytes: "RRGB", version 1,
manual (0 Auto, 1 Manual). No file or another magic = Auto.

The GUI file: the same DisplayMenu.gui as Android (tools/mods/rr3_gearbox.py
`gui`, md5 71c4ff842a19708d8c0bd2c34e8c5544). iOS loads gui/processed/*.gui
with the same RC4 key and the screen has the same widget ids, so that file
should load (static check; the iOS DisplayMenu.gui's own md5 is not
known). Without it nothing changes on screen.

Usage:
  rr3_ios_gearbox.py check EXE
  rr3_ios_gearbox.py patch IN OUT [--parts switch,zones,mode] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_common as c  # noqa: E402

NAME = "gearbox"
VERSION = "1.0"
REVISION = "@v2"                      # = Android rr3_gearbox.py v2
CAVE, CAVE_END = 0x102B52EC0, 0x102B53200
CAVE_B, CAVE_B_END = 0x102B50480, 0x102B50800
GB_SETUP, GB_HANDLER, GB_MODE_PRE, GB_MODE, GB_ZONES = 0x102B52EC0, 0x102B52F20, 0x102B52F8C, 0x102B52FBC, 0x102B52FE0
SWITCH_ID = 0x520AEA0E                # 1376446990, SWITCH_MANUAL_GEARBOX
TWEAKS = 0x10324F478                  # the tweakables object's pointer
FLAG_VALUE, FLAG_PTR = 0x12088, 0x12090
CODE = bytes.fromhex(                 # .text, 0x102b52ec0
    "fd7bbea9fd030091f40b00f903f76797680240f9081540f9e00313aac1419d524141aa72"
    "e2031f2ae3031f2a00013fd6200100b417000094e00000b4f40300aa67f5ff97e103002a"
    "e00314aae2031f2af2f66797f40b40f9fd7bc2a8c0035fd6013440b9c9419d524941aa72"
    "3f00096b800a437a4000005430f25b1705000094600000b400044a3964f5ff97f2f25b17"
    "1f2003d5e12236101f2003d5e26c3b10e3031faa2878dc17fd7bbfa9fd0300914bf5ff97"
    "8000003414a15497d6936e9700781f53fd7bc1a8c0035fd6fd7bbda9fd030091e00701a9"
    "e81300f9f3ffff97e81340f94000003400a102b908a142b9e00741a9fd7bc3a8c0035fd6"
    "fd7bbea9fd030091e02301a9e8ffff97e80f40f900a102b9e00b40f9fd7bc2a8c0035fd6"
    "f55a40f9b50000b4e9aa41a9bf0209eba4124afac10b0054e92a40a93f010aeb610b0054"
    "fd7bbda9fd030091fa6f01a9fc1300f922f5ff97400a0034eba05497fa03002aac936e97"
    "c0090034083800d0082147f9680900b40a2d41295f01007164c9407aed0800548c0c8052"
    "2d7f0c1b0e7f0c1b5f0b007161020054ac0380524f7d0c1bbf010f6bcb070054ec088052"
    "4f7d0c1bbf010f6b4a0700544c0580526f7d0c1bdf010f6bcb0600544c0c80526f7d0c1b"
    "df010f6b4a060054cc088052060000140c0a80524f7d0c1bbf010f6b8b0500544c068052"
    "6f7d0c1bdf010f6bfbb79f1af5031faa88f663f9a80400b409516039690400351c3542f9"
    "3c0400b489a342b93f090071c1030054892b45298b5740b95f010b6b41030054db000035"
    "290500515f01096bca02005421008052120000145f05003140020054e0031caa9f2c7997"
    "e0031caa812f40b9e2031f2a2e287997812f40b921040051e0031caae2031f2a6a257997"
    "81a740bd0020211e8500005401008012e0031caa96307997fa6f41a9fc1340f9fd7bc3a8"
    "c0035fd6")
CODE_B = bytes.fromhex(               # .text_b, 0x102b50480
    "e83700f0083d42f9680000b408494091084940f9e00308aac0035fd6fd7bbea9fd030091"
    "f30b00f9f6ffff97f30300aae00000b4680240b98800f8372400009408000132680200b9"
    "00010012f30b40f9fd7bc2a8c0035fd6fd7bbea9fd030091f30b00f913000012e6ffff97"
    "600000b468020132080000b9e003132a2f000094f30b40f9fd7bc2a8c0035fd6ff0305d1"
    "fd7b13a9fdc30491e10f00f9da406a97e00300f9e0c30091012080d2020700105f8adc97"
    "e0c30091e10f40f9aa84dc97fd7b53a9ff030591c0035fd6fd7bbda9fd030091ffff01a9"
    "21060050ecffff97800200b4e00b00f9e30300aae0630091210080d2820180d2aa84dc97"
    "e00b40f97e84dc97e82743294a4a8a52ea48a8721f010a6b2409407aa0000054e82340b9"
    "1f010071e0079f1a02000014e0031f2afd7bc3a8c0035fd6fd7bbda9fd030091484a8a52"
    "e848a87229008052e827032908000012e82300b901020070ccffff97200100b4e00b00f9"
    "e30300aae0630091210080d2820180d2ae84dc97e00b40f95e84dc97fd7bc3a8c0035fd6"
    "25732f67656172626f782e64617400776200726200000000")
assert len(CODE) == 688 and CAVE + len(CODE) <= CAVE_END
assert len(CODE_B) == 420 and CAVE_B + len(CODE_B) <= CAVE_B_END


def _branch(src, dst, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((dst - src) >> 2) & 0x3FFFFFF))


HOOKS = {
    "switch": [(0x10024F4C4, bytes.fromhex("85050c94"), _branch(0x10024F4C4, GB_SETUP, True)),     # bl set-state
               (0x10024F7F4, bytes.fromhex("013440b9"), _branch(0x10024F7F4, GB_HANDLER))],        # ldr w1,[x0,#0x34]
    "zones": [(0x10009F684, bytes.fromhex("f55a40f9"), _branch(0x10009F684, GB_ZONES, True))],     # ldr x21,[x23,#0xb0]
    "mode": [(0x10094B45C, bytes.fromhex("08a142b9"), _branch(0x10094B45C, GB_MODE_PRE, True)),   # ldr w8,[x8,#0x2a0]
             (0x10094B59C, bytes.fromhex("1fa102b9"), _branch(0x10094B59C, GB_MODE, True))],      # str wzr,[x8,#0x2a0]
}
assert _branch(0x10024F4C4, 0x100550AD8, True) == HOOKS["switch"][0][1]
CAVE_SITES = [(CAVE, bytes(len(CODE)), CODE), (CAVE_B, bytes(len(CODE_B)), CODE_B)]


class GearPart(c.Part):
    """A part's own hooks, plus the code every part shares: the part is
    patched when its hooks are; the shared code must then be ours."""

    def __init__(self, name):
        super().__init__(HOOKS[name] + CAVE_SITES)
        self.name, self.hooks = name, HOOKS[name]

    @staticmethod
    def _code(d):
        st = {"original" if c.get(d, a, len(o)) == o else "patched" if c.get(d, a, len(n)) == n else "unknown"
              for a, o, n in CAVE_SITES}
        return st.pop() if len(st) == 1 else "mixed"

    def state(self, d):
        st = {"original" if c.get(d, a, 4) == o else "patched" if c.get(d, a, 4) == n else "unknown"
              for a, o, n in self.hooks}
        hooks = st.pop() if len(st) == 1 else "mixed"
        code = self._code(d)
        if hooks == "patched" and code == "patched":
            return "patched", REVISION
        if hooks == "original" and code in ("original", "patched"):
            return "original", None
        return "unknown" if "unknown" in (hooks, code) else "mixed", None

    def apply(self, d, args, restore):
        for a, o, n in self.hooks:
            c.put(d, a, o if restore else n)
        others = any(c.get(d, a, 4) == n for p, ss in HOOKS.items() if p != self.name for a, _, n in ss)
        if not restore or not others:          # the last part restored takes the code with it
            for a, o, n in CAVE_SITES:
                c.put(d, a, o if restore else n)


PARTS = {p: GearPart(p) for p in HOOKS}
DEFAULT_PARTS = list(PARTS)


def contents(d):
    """`gearbox@v2=switch+zones+mode` (Android's entry), '' none, None unrecognised."""
    s = c.states(sys.modules[__name__], d)
    if any(st not in ("original", "patched") for st, _ in s.values()):
        return None
    on = [p for p, (st, _) in s.items() if st == "patched"]
    return f"{NAME}{REVISION}=" + "+".join(on) if on else ""


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
