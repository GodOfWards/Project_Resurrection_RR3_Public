#!/usr/bin/env python3
"""Manual gearbox for touch players, in libRealRacing3.so (v14.0.1, arm64,
develified build) and DisplayMenu.gui. Issue #955, v3. Part of Project
Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
supported by Electronic Arts.

Based on PhilouFox's mod (Discord, 2026-11-19); re-made by Project
Resurrection as our own patch. A mod's tool, so it lives in tools/mods/
(tools/mods/README.md). His lib v15j sets the game-wide gear tweakable
0x268 (AI cars too) and keeps his flag in /sdcard; this one sets the
player's car only and keeps the flag in files/doc/gearbox.dat.

Settings > Display > HUD gets a Transmission switch (Auto / Manual). With
Manual and a tilt control method (Tilt A, B, C, C flipped), the player's
car has a manual gearbox and invisible zones on the screen shift up and
down. AI cars, Wheel and Buttons players stay automatic.

v2 (2026-11-25) fixes v1, which never set manual: b61-stable (v1) "stays on
automatic in every layout". The car input update 0xc29310 reads the mode at
0xc29378 and skips to 0xc294b4 when it is 0 (Auto), so v1's only mode write
(0xc294b0, after that test) was never reached by a car that starts in Auto,
i.e. every car. v2 adds a mode site at 0xc29378 that sets 2 before the
test. v1's zones also never matched: they read the screen size one pointer
short (GOT 0x1f6df18 holds the address of the variable that points to the
screen object), so in b61 every touch stayed a pedal ("just brake"). v2
reads it as the game does (0x13b913c, 0x10b22e8).

v3 (2026-11-28) fixes v2 (b62-stable): "using manual transmission causes
the bots in races to not be able to move". The input update runs for every
car of the race, AI cars too (only a car driven by an input callback,
[car+0x45d]: replays, remote players, leaves at 0xc29344), and v2's mode
write didn't check which car: every AI car went manual and nobody shifted
for it. v3 sets manual for car 0 ([G+0x5508], the car the touch controls
drive) only. v3 is not tested in game.

Lib parts (--parts, comma-separated; default switch,zones,mode). Every
part also writes the shared code in the cave 0x1151cc4..0x1152138 (v3: 285
words, tools/asm/rr3_gearbox.s; v2: 274 words at 0x1151cf0; v1: 257 words
at 0x1151d34), the end of the unreferenced SIMD routine
0x11517a4..0x1152138 (tables/lib-code-caves.csv, requires nothing).
omp-leaguecard uses its start (v9: 0x11517a4..0x1151bf4); the gap between
is left for it to grow. v3 addresses:

  switch  0xd9de84  bl 0x1084230 -> bl 0x1151cc4 (gb_setup)
              The Display screen's setup sets its last HUD switch, then
              finds widget 0x520aea0e (SWITCH_MANUAL_GEARBOX) through the
              screen's find-by-id (vtable +0x28) and dynamic_cast to
              GuiSwitch, and sets it from the flag. No such widget (EA's
              DisplayMenu.gui): nothing more happens.
          0xd9e298  ldr w1, [x0, #0x34] -> b 0x1151d24 (gb_handler)
              The screen's button handler: event 3 on widget 0x520aea0e
              stores the switch's new state (+0x2a1, 1 = Manual) in the
              flag, writes the file, and returns (0xd9e590); anything else
              goes on at 0xd9e29c with the original load done.
  zones   0xb1db08  ldr x21, [x23, #0xb0] -> bl 0x1151e04 (gb_zones)
              OnTouchBegin, after the GUI hit test. A new touch that hits
              nothing or a pedal widget, with no drag race listener
              (G+0x10560 empty), the flag on, a tilt method (0x10b2c04 /
              IsTiltMethod 0x12f0ee0) and in a zone, gets x21 = 0 (no pedal)
              and shifts car 0 ([G+0x5508]) once: only in mode 2, not
              reversing (car+0x80c), no shift under way (gear +0x2c ==
              requested +0x54); up while gear < count-1, down as the input
              update does (0xc29588..0xc295dc: not from neutral, refused if
              it would over-rev), ChangeGear 0x15a7df0(transmission, +/-1).
              Zones (fractions of the screen object's +8/+0xc, [lo, hi);
              the object is *[0x1fb5c10], GOT 0x1f6df18):
                Tilt A (0), C (8), C flipped (9): x 80-100%,
                  up y 0-50%, down y 50-100%
                Tilt B (2): x 29-71%, up y 42-70%, down y 70-98%
  mode    0xc29378  ldr w8, [x8, #0x2a0] -> bl 0x1151db4 (gb_mode_pre)
              The car input update 0xc29310(car) runs for every car of the
              race (0xb156e8), AI cars too; a car driven by an input
              callback leaves at 0xc29344. It reads the mode here and skips
              to 0xc294b4 when it is 0. For car 0 ([G+0x5508]) with the
              flag on and a tilt method it now stores 2 first; w8 = the
              mode, as the original load (v2; car 0 only since v3).
          0xc294b0  str wzr, [x8, #0x2a0] -> bl 0x1151de0 (gb_mode)
              Further on, with actions 0x22/0x23 unbound (touch, and AI
              cars), it writes mode 0 every frame. Now: 2 (manual) for car
              0 when the flag is on and the method is a tilt one, else 0 as
              develified. Tweakable
              0x268 (copied into every car, AI too, at 0x15a43ac) is not
              changed.

The flag: the value of the debug tweakable 0x267
(TWEAKABLE_TRANSMISSION_REPORTING), the int at tweakables + 0x12088,
through its value pointer at +0x12090 (GOT 0x1f6d670). Our caves are
read-only code, so the flag needs a writable word; this one is the
tweakable's own storage. Bit 31 = the file was read, bit 0 = Manual. The
lib's one reader of the value (0x15a5260, transmission setup) logs a gear
report when it is >= 1; with bit 31 set it is negative, so no report, as
in develified (value 0). 0 (its start value) = not read yet: the first
user (switch setup, a touch, the input update) reads the file.

files/doc/gearbox.dat (the doc folder of 0x12a57f0, as rr3_debug_menu.py
settings uses; not the game save), little-endian, 12 bytes:
  +0 "RRGB", +4 version 1, +8 manual (0 Auto, 1 Manual).
No file or another magic = Auto.

GUI part (`gui`, a data file, no lib change): DisplayMenu.gui = EA's file
(game/gui/DisplayMenu.gui, md5 ed4df075720067b48a828c084b3866eb) with
PhilouFox's changes: the HUD tab's label rows y -0.22 -> -0.27 and
0.135 -> -0.03, switch rows -0.1 -> -0.155 and 0.25 -> 0.09, then a label
"Transmission" (id 1376446991) and the GuiSwitch SWITCH_MANUAL_GEARBOX
(id 1376446990, OnLabel "Auto", OffLabel "Manual") after
SWITCH_AUTO_CONTRAST. The result is byte for byte PhilouFox's file
(md5 71c4ff842a19708d8c0bd2c34e8c5544). Written as
OUT/gui/processed/DisplayMenu.gui (the game path, for the asset update).

Research: analysis/touch-shift-zones.md, analysis/manual-transmission.md,
analysis/philoufox-lib.md (v15j). Guide: docs/gearbox.md; every byte:
docs/details/gearbox-details.md.

Usage:
  rr3_gearbox.py check LIB
  rr3_gearbox.py patch IN OUT [--parts switch,zones,mode] [--restore]
      [--version 1|2|3]
      (--restore without --parts restores every part; a lib with another
      version is first put back to develified, keeping its parts, so
      `patch` on b61's (v1) or b62's (v2) lib upgrades it to v3;
      --version 1 or 2 writes that version, for testing only: v1 never
      sets manual, v2 stops the AI cars)
  rr3_gearbox.py gui OUT [--gui EA_DisplayMenu.gui] [--lib LIB]
  rr3_gearbox.py gui-check FILE
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
ROOT = os.path.dirname(TOOLS)

VERSION = 3
REQUIRES = []                         # the cave needs nothing switched off first
PARTS = ("switch", "zones", "mode")

# Lib addresses the cave uses (tools/asm/rr3_gearbox.s --defsym).
SET_SWITCH = 0x1084230                # GuiSwitch set state(switch, state, animate)
DYNCAST = 0x1E17C80                   # __dynamic_cast (PLT)
GET_METHOD = 0x10B2C04                # GetControlMethod()
IS_TILT = 0x12F0EE0                   # IsTiltMethod(m): m in {0, 2, 8, 9}
CHANGE_GEAR = 0x15A7DF0               # ChangeGear(transmission, delta)
RPM_A, RPM_B, RPM_C = 0x15A6E8C, 0x15A5A18, 0x15A4D64   # over-rev check calls
DOC_DIR, SNPRINTF = 0x12A57F0, 0x1E19830
FOPEN, FWRITE, FREAD, FCLOSE = 0x1E17CE0, 0x1E17D80, 0x1E17EA0, 0x1E17CF0
MODE_W, MODE_R = 0x404CDA, 0x42E7FE   # "w", "r"
HANDLER_DONE, HANDLER_BACK = 0xD9E590, 0xD9E29C
SWITCH_ID = 0x520AEA0E                # 1376446990, SWITCH_MANUAL_GEARBOX
LABEL_ID = 1376446991                 # the "Transmission" label
FLAG_VALUE = 0x12088                  # tweakable 0x267's value in the tweakables object
FLAG_PTR = 0x12090                    # its value pointer
FILE_NAME = "gearbox.dat"

NOP = 0xD503201F
CAVE_END = 0x1152138                   # the end of the SIMD-routine cave; both versions end here


def b(at, to, link=False):
    return (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF)


def sites(cave, setup, handler, zones, mode, mode_pre=None):
    """part: [(address, develified word, patched word)] for code at cave."""
    m = [(0xC294B0, 0xB902A11F, b(0xC294B0, cave + mode, True))]          # str wzr, [x8, #0x2a0]
    if mode_pre is not None:
        m = [(0xC29378, 0xB942A108, b(0xC29378, cave + mode_pre, True))] + m   # ldr w8, [x8, #0x2a0]
    return {
        "switch": [(0xD9DE84, b(0xD9DE84, SET_SWITCH, True), b(0xD9DE84, cave + setup, True)),
                   (0xD9E298, 0xB9403401, b(0xD9E298, cave + handler))],     # ldr w1, [x0, #0x34]
        "zones": [(0xB1DB08, 0xF9405AF5, b(0xB1DB08, cave + zones, True))],  # ldr x21, [x23, #0xb0]
        "mode": m,
    }


# The cave's words: tools/asm/rr3_gearbox.s as built for each version, and
# develified's (the unused SIMD routine) over the larger range (v2's; v1's is
# its last 257 words). v1 is kept so `check` reads b61's lib and `patch`
# can upgrade or restore it; tools/asm/rr3_gearbox.s is the v2 source.
CAVE_V1 = (
    0xA9BE7BFD, 0x910003FD, 0xF9000BF4, 0x97FCC93C, 0xF9400268, 0xF9401508, 0xAA1303E0,
    0x529D41C1, 0x72AA4141, 0x2A1F03E2, 0x2A1F03E3, 0xD63F0100, 0xB4000120, 0x94000017,
    0xB40000E0, 0xAA0003F4, 0x94000091, 0x2A0003E1, 0xAA1403E0, 0x2A1F03E2, 0x97FCC92B,
    0xF9400BF4, 0xA8C27BFD, 0xD65F03C0, 0xB9403401, 0x529D41C9, 0x72AA4149, 0x6B09003F,
    0x7A430A80, 0x54000040, 0x17F1313C, 0x94000005, 0xB4000060, 0x394A8400, 0x9400008E,
    0x17F131F4, 0x900070E1, 0xF9464C21, 0x90007102, 0xF943C842, 0xAA1F03E3, 0x143317AA,
    0xA9BE7BFD, 0x910003FD, 0xF9000BE8, 0x94000074, 0x34000080, 0x97FD8385, 0x94067C3B,
    0x531F7800, 0xF9400BE8, 0xB902A100, 0xA8C27BFD, 0xD65F03C0, 0xF9405AF5, 0xB40000B5,
    0xA941AAE9, 0xEB0902BF, 0xFA4A12A4, 0x54000BA1, 0xA9402AE9, 0xEB0A013F, 0x54000B41,
    0xA9BD7BFD, 0x910003FD, 0xA9016FFA, 0xF90013FC, 0x9400005E, 0x34000A20, 0x97FD836F,
    0x2A0003FA, 0x94067C24, 0x340009A0, 0x900070E8, 0xF9478D08, 0x29412D0A, 0x7100015F,
    0x7A40C964, 0x540008ED, 0x52800C8C, 0x1B0C7F2D, 0x1B0C7F0E, 0x71000B5F, 0x54000261,
    0x528003AC, 0x1B0C7D4F, 0x6B0F01BF, 0x540007CB, 0x528008EC, 0x1B0C7D4F, 0x6B0F01BF,
    0x5400074A, 0x5280054C, 0x1B0C7D6F, 0x6B0F01DF, 0x540006CB, 0x52800C4C, 0x1B0C7D6F,
    0x6B0F01DF, 0x5400064A, 0x528008CC, 0x14000006, 0x52800A0C, 0x1B0C7D4F, 0x6B0F01BF,
    0x5400058B, 0x5280064C, 0x1B0C7D6F, 0x6B0F01DF, 0x1A9FB7FB, 0xAA1F03F5, 0xF96A8688,
    0xB40004A8, 0x39603109, 0x35000469, 0xF942291C, 0xB400043C, 0xB942A389, 0x7100093F,
    0x540003C1, 0x29452B89, 0xB940578B, 0x6B0B015F, 0x54000341, 0x350000DB, 0x51000529,
    0x6B09015F, 0x540002CA, 0x52800021, 0x14000012, 0x3100055F, 0x54000240, 0xAA1C03E0,
    0x941153D1, 0xAA1C03E0, 0xB9402F81, 0x2A1F03E2, 0x94114EB0, 0xB9402F81, 0x51000421,
    0xAA1C03E0, 0x2A1F03E2, 0x94114B7E, 0xBD40A781, 0x1E212000, 0x54000085, 0x12800001,
    0xAA1C03E0, 0x9411579B, 0xA9416FFA, 0xF94013FC, 0xA8C37BFD, 0xD65F03C0, 0x900070E8,
    0xF9433908, 0xF9400108, 0xB4000068, 0x91404908, 0xF9404908, 0xAA0803E0, 0xD65F03C0,
    0xA9BE7BFD, 0x910003FD, 0xF9000BF3, 0x97FFFFF5, 0xAA0003F3, 0xB40000E0, 0xB9400268,
    0x37F80088, 0x94000022, 0x32010008, 0xB9000268, 0x12000100, 0xF9400BF3, 0xA8C27BFD,
    0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BF3, 0x12000013, 0x97FFFFE5, 0xB4000060,
    0x32010268, 0xB9000008, 0x2A1303E0, 0x9400002E, 0xF9400BF3, 0xA8C27BFD, 0xD65F03C0,
    0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x94054DEF, 0xAA0003E3, 0x910083E0, 0xD2802001,
    0x10000722, 0x94331DFA, 0x910083E0, 0xF9400BE1, 0x94331723, 0xA8D27BFD, 0xD65F03C0,
    0xA9BD7BFD, 0x910003FD, 0xA901FFFF, 0x90FF96E1, 0x911FF821, 0x97FFFFED, 0xB4000280,
    0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021, 0xD2800182, 0x94331784, 0xF9400BE0,
    0x94331716, 0x294327E8, 0x528A4A4A, 0x72A848EA, 0x6B0A011F, 0x7A400924, 0x540000A0,
    0xB94023E8, 0x7100011F, 0x1A9F07E0, 0x14000002, 0x2A1F03E0, 0xA8C37BFD, 0xD65F03C0,
    0xA9BD7BFD, 0x910003FD, 0x528A4A48, 0x72A848E8, 0x52800029, 0x290327E8, 0x12000008,
    0xB90023E8, 0xD0FF9581, 0x91336821, 0x97FFFFCC, 0xB4000120, 0xF9000BE0, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800182, 0x9433171B, 0xF9400BE0, 0x943316F5, 0xA8C37BFD,
    0xD65F03C0, 0x65677325, 0x6F627261, 0x61642E78, 0x00000074,)
CAVE_V2 = (
    0xA9BE7BFD, 0x910003FD, 0xF9000BF4, 0x97FCC94D, 0xF9400268, 0xF9401508, 0xAA1303E0,
    0x529D41C1, 0x72AA4141, 0x2A1F03E2, 0x2A1F03E3, 0xD63F0100, 0xB4000120, 0x94000017,
    0xB40000E0, 0xAA0003F4, 0x940000A2, 0x2A0003E1, 0xAA1403E0, 0x2A1F03E2, 0x97FCC93C,
    0xF9400BF4, 0xA8C27BFD, 0xD65F03C0, 0xB9403401, 0x529D41C9, 0x72AA4149, 0x6B09003F,
    0x7A430A80, 0x54000040, 0x17F1314D, 0x94000005, 0xB4000060, 0x394A8400, 0x9400009F,
    0x17F13205, 0x900070E1, 0xF9464C21, 0x90007102, 0xF943C842, 0xAA1F03E3, 0x143317BB,
    0xA9BF7BFD, 0x910003FD, 0x94000086, 0x34000080, 0x97FD8397, 0x94067C4D, 0x531F7800,
    0xA8C17BFD, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BE8, 0x97FFFFF4, 0xF9400BE8,
    0x34000040, 0xB902A100, 0xB942A108, 0xA8C27BFD, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD,
    0xF9000BE8, 0x97FFFFEA, 0xF9400BE8, 0xB902A100, 0xA8C27BFD, 0xD65F03C0, 0xF9405AF5,
    0xB40000B5, 0xA941AAE9, 0xEB0902BF, 0xFA4A12A4, 0x54000BE1, 0xA9402AE9, 0xEB0A013F,
    0x54000B81, 0xA9BD7BFD, 0x910003FD, 0xA9016FFA, 0xF90013FC, 0x94000060, 0x34000A60,
    0x97FD8371, 0x2A0003FA, 0x94067C26, 0x340009E0, 0x900070E8, 0xF9478D08, 0xF9400108,
    0xB4000968, 0x29412D0A, 0x7100015F, 0x7A40C964, 0x540008ED, 0x52800C8C, 0x1B0C7F2D,
    0x1B0C7F0E, 0x71000B5F, 0x54000261, 0x528003AC, 0x1B0C7D4F, 0x6B0F01BF, 0x540007CB,
    0x528008EC, 0x1B0C7D4F, 0x6B0F01BF, 0x5400074A, 0x5280054C, 0x1B0C7D6F, 0x6B0F01DF,
    0x540006CB, 0x52800C4C, 0x1B0C7D6F, 0x6B0F01DF, 0x5400064A, 0x528008CC, 0x14000006,
    0x52800A0C, 0x1B0C7D4F, 0x6B0F01BF, 0x5400058B, 0x5280064C, 0x1B0C7D6F, 0x6B0F01DF,
    0x1A9FB7FB, 0xAA1F03F5, 0xF96A8688, 0xB40004A8, 0x39603109, 0x35000469, 0xF942291C,
    0xB400043C, 0xB942A389, 0x7100093F, 0x540003C1, 0x29452B89, 0xB940578B, 0x6B0B015F,
    0x54000341, 0x350000DB, 0x51000529, 0x6B09015F, 0x540002CA, 0x52800021, 0x14000012,
    0x3100055F, 0x54000240, 0xAA1C03E0, 0x941153D1, 0xAA1C03E0, 0xB9402F81, 0x2A1F03E2,
    0x94114EB0, 0xB9402F81, 0x51000421, 0xAA1C03E0, 0x2A1F03E2, 0x94114B7E, 0xBD40A781,
    0x1E212000, 0x54000085, 0x12800001, 0xAA1C03E0, 0x9411579B, 0xA9416FFA, 0xF94013FC,
    0xA8C37BFD, 0xD65F03C0, 0x900070E8, 0xF9433908, 0xF9400108, 0xB4000068, 0x91404908,
    0xF9404908, 0xAA0803E0, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BF3, 0x97FFFFF5,
    0xAA0003F3, 0xB40000E0, 0xB9400268, 0x37F80088, 0x94000022, 0x32010008, 0xB9000268,
    0x12000100, 0xF9400BF3, 0xA8C27BFD, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BF3,
    0x12000013, 0x97FFFFE5, 0xB4000060, 0x32010268, 0xB9000008, 0x2A1303E0, 0x9400002E,
    0xF9400BF3, 0xA8C27BFD, 0xD65F03C0, 0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x94054DEF,
    0xAA0003E3, 0x910083E0, 0xD2802001, 0x10000722, 0x94331DFA, 0x910083E0, 0xF9400BE1,
    0x94331723, 0xA8D27BFD, 0xD65F03C0, 0xA9BD7BFD, 0x910003FD, 0xA901FFFF, 0x90FF96E1,
    0x911FF821, 0x97FFFFED, 0xB4000280, 0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021,
    0xD2800182, 0x94331784, 0xF9400BE0, 0x94331716, 0x294327E8, 0x528A4A4A, 0x72A848EA,
    0x6B0A011F, 0x7A400924, 0x540000A0, 0xB94023E8, 0x7100011F, 0x1A9F07E0, 0x14000002,
    0x2A1F03E0, 0xA8C37BFD, 0xD65F03C0, 0xA9BD7BFD, 0x910003FD, 0x528A4A48, 0x72A848E8,
    0x52800029, 0x290327E8, 0x12000008, 0xB90023E8, 0xD0FF9581, 0x91336821, 0x97FFFFCC,
    0xB4000120, 0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021, 0xD2800182, 0x9433171B,
    0xF9400BE0, 0x943316F5, 0xA8C37BFD, 0xD65F03C0, 0x65677325, 0x6F627261, 0x61642E78,
    0x00000074,)
CAVE_V3 = (
    0xA9BE7BFD, 0x910003FD, 0xF9000BF4, 0x97FCC958, 0xF9400268, 0xF9401508, 0xAA1303E0,
    0x529D41C1, 0x72AA4141, 0x2A1F03E2, 0x2A1F03E3, 0xD63F0100, 0xB4000120, 0x94000017,
    0xB40000E0, 0xAA0003F4, 0x940000AD, 0x2A0003E1, 0xAA1403E0, 0x2A1F03E2, 0x97FCC947,
    0xF9400BF4, 0xA8C27BFD, 0xD65F03C0, 0xB9403401, 0x529D41C9, 0x72AA4149, 0x6B09003F,
    0x7A430A80, 0x54000040, 0x17F13158, 0x94000005, 0xB4000060, 0x394A8400, 0x940000AA,
    0x17F13210, 0x900070E1, 0xF9464C21, 0x90007102, 0xF943C842, 0xAA1F03E3, 0x143317C6,
    0x900070E8, 0xF942ED08, 0xF9400108, 0xB40001A8, 0xF96A8508, 0xEB00011F, 0x54000141,
    0xA9BF7BFD, 0x910003FD, 0x9400008A, 0x34000080, 0x97FD839B, 0x94067C51, 0x531F7800,
    0xA8C17BFD, 0xD65F03C0, 0x2A1F03E0, 0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BE8,
    0xAA1303E0, 0x97FFFFEA, 0xF9400BE8, 0x34000040, 0xB902A100, 0xB942A108, 0xA8C27BFD,
    0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BE8, 0xAA1303E0, 0x97FFFFDF, 0xF9400BE8,
    0xB902A100, 0xA8C27BFD, 0xD65F03C0, 0xF9405AF5, 0xB40000B5, 0xA941AAE9, 0xEB0902BF,
    0xFA4A12A4, 0x54000BE1, 0xA9402AE9, 0xEB0A013F, 0x54000B81, 0xA9BD7BFD, 0x910003FD,
    0xA9016FFA, 0xF90013FC, 0x94000060, 0x34000A60, 0x97FD8371, 0x2A0003FA, 0x94067C26,
    0x340009E0, 0x900070E8, 0xF9478D08, 0xF9400108, 0xB4000968, 0x29412D0A, 0x7100015F,
    0x7A40C964, 0x540008ED, 0x52800C8C, 0x1B0C7F2D, 0x1B0C7F0E, 0x71000B5F, 0x54000261,
    0x528003AC, 0x1B0C7D4F, 0x6B0F01BF, 0x540007CB, 0x528008EC, 0x1B0C7D4F, 0x6B0F01BF,
    0x5400074A, 0x5280054C, 0x1B0C7D6F, 0x6B0F01DF, 0x540006CB, 0x52800C4C, 0x1B0C7D6F,
    0x6B0F01DF, 0x5400064A, 0x528008CC, 0x14000006, 0x52800A0C, 0x1B0C7D4F, 0x6B0F01BF,
    0x5400058B, 0x5280064C, 0x1B0C7D6F, 0x6B0F01DF, 0x1A9FB7FB, 0xAA1F03F5, 0xF96A8688,
    0xB40004A8, 0x39603109, 0x35000469, 0xF942291C, 0xB400043C, 0xB942A389, 0x7100093F,
    0x540003C1, 0x29452B89, 0xB940578B, 0x6B0B015F, 0x54000341, 0x350000DB, 0x51000529,
    0x6B09015F, 0x540002CA, 0x52800021, 0x14000012, 0x3100055F, 0x54000240, 0xAA1C03E0,
    0x941153D1, 0xAA1C03E0, 0xB9402F81, 0x2A1F03E2, 0x94114EB0, 0xB9402F81, 0x51000421,
    0xAA1C03E0, 0x2A1F03E2, 0x94114B7E, 0xBD40A781, 0x1E212000, 0x54000085, 0x12800001,
    0xAA1C03E0, 0x9411579B, 0xA9416FFA, 0xF94013FC, 0xA8C37BFD, 0xD65F03C0, 0x900070E8,
    0xF9433908, 0xF9400108, 0xB4000068, 0x91404908, 0xF9404908, 0xAA0803E0, 0xD65F03C0,
    0xA9BE7BFD, 0x910003FD, 0xF9000BF3, 0x97FFFFF5, 0xAA0003F3, 0xB40000E0, 0xB9400268,
    0x37F80088, 0x94000022, 0x32010008, 0xB9000268, 0x12000100, 0xF9400BF3, 0xA8C27BFD,
    0xD65F03C0, 0xA9BE7BFD, 0x910003FD, 0xF9000BF3, 0x12000013, 0x97FFFFE5, 0xB4000060,
    0x32010268, 0xB9000008, 0x2A1303E0, 0x9400002E, 0xF9400BF3, 0xA8C27BFD, 0xD65F03C0,
    0xA9AE7BFD, 0x910003FD, 0xF9000BE1, 0x94054DEF, 0xAA0003E3, 0x910083E0, 0xD2802001,
    0x10000722, 0x94331DFA, 0x910083E0, 0xF9400BE1, 0x94331723, 0xA8D27BFD, 0xD65F03C0,
    0xA9BD7BFD, 0x910003FD, 0xA901FFFF, 0x90FF96E1, 0x911FF821, 0x97FFFFED, 0xB4000280,
    0xF9000BE0, 0xAA0003E3, 0x910063E0, 0xD2800021, 0xD2800182, 0x94331784, 0xF9400BE0,
    0x94331716, 0x294327E8, 0x528A4A4A, 0x72A848EA, 0x6B0A011F, 0x7A400924, 0x540000A0,
    0xB94023E8, 0x7100011F, 0x1A9F07E0, 0x14000002, 0x2A1F03E0, 0xA8C37BFD, 0xD65F03C0,
    0xA9BD7BFD, 0x910003FD, 0x528A4A48, 0x72A848E8, 0x52800029, 0x290327E8, 0x12000008,
    0xB90023E8, 0xD0FF9581, 0x91336821, 0x97FFFFCC, 0xB4000120, 0xF9000BE0, 0xAA0003E3,
    0x910063E0, 0xD2800021, 0xD2800182, 0x9433171B, 0xF9400BE0, 0x943316F5, 0xA8C37BFD,
    0xD65F03C0, 0x65677325, 0x6F627261, 0x61642E78, 0x00000074,)
CAVE_DEVELIFIED = (
    0x3DC057F7, 0x3DC0AFF2, 0x6EA1B818, 0x6F00E620, 0x6EA1BA7E, 0x3DC09FF3, 0x3DC087F4,
    0x3DC077F5, 0x6EA06C21, 0x6EA1BAEE, 0x3DC05FF7, 0x3D805FE1, 0x3DC03FE1, 0x6EA1BA10,
    0x6EA1BA52, 0x6EA1B949, 0x6EA1BBBD, 0x6EA1BA31, 0x6EA1BA73, 0x6EA1BA88, 0x3DC08FF4,
    0x6EA1BAAA, 0x3DC07FF5, 0x6EA1BACC, 0x3DC06FF6, 0x6EA06C42, 0x6EA06C63, 0x6EA06C84,
    0x6EA06CC6, 0x6EA06E10, 0x6EA06E52, 0x6EA06F18, 0x6EA06C39, 0x3DC0E3E1, 0x3D806FE2,
    0x3D8077E3, 0x6EA06FA3, 0x3D807FE4, 0x6EA06DA4, 0x6EA06CA5, 0x3D808FE6, 0x6EA06FE6,
    0x3D809FF0, 0x6EA06DF0, 0x6EA06E31, 0x3D80AFF2, 0x6EA06F92, 0x6EA06E7C, 0x3D80E3F8,
    0xAD40E3E2, 0x3D8073E3, 0x3D807BE4, 0xAD460FE4, 0xAD109BE5, 0x6EA06F65, 0x3D809BF0,
    0xAD14CBF1, 0x6EA06F51, 0x3DC0BBF2, 0x6EA06FD3, 0x3D8083E5, 0xAD4517E6, 0x3D80A3F1,
    0x3DC0B3F1, 0xAD1673F3, 0xAD43C3F3, 0x6EA1BA94, 0x6EA1BAB5, 0x6EA1BAD6, 0x6EA1BAF7,
    0x6EA06C42, 0x6EA06CE7, 0x6EA06E94, 0x6EA06EB5, 0x6EA06ED6, 0x6EA06EF7, 0x6EA06F18,
    0x3D806BE2, 0x3DC03BE2, 0x6EA06C7D, 0x6EA06C8D, 0xAD5A8FE4, 0x6EA06CDF, 0x3DC0CFE6,
    0x3D8097E7, 0x6EA06D67, 0x6EA06E0F, 0x3DC0BFF0, 0x6EA06E5C, 0x3DC0C7F2, 0x3D80BFF4,
    0x6EA06D14, 0x3D80C7F5, 0x6EA06D55, 0x3D80CFF6, 0x6EA06D96, 0xAD1ADFF8, 0x6EA06DD7,
    0x6EA06CBB, 0x3DC0D3E5, 0x3D8093E7, 0x3DC027E7, 0x6EA06E3A, 0x3DC0CBF1, 0x6EA06E7E,
    0x3DC0C3F3, 0x3D80BBF4, 0x3D80C3F5, 0xAD42D3F5, 0x3D80CBF6, 0xAD41DBF8, 0x3D80D3F7,
    0x6EA06C42, 0x6EA06F18, 0x3D8057E2, 0x3DC0DFE2, 0x6EA06CEB, 0x6EA06E88, 0xAD499FF4,
    0x6EA06EAA, 0xAD48D7F7, 0x6EA06ECC, 0x3DC05BF6, 0x6EA06EEE, 0x3D80DFF8, 0xAD4C5FF8,
    0x6EA06C21, 0x0E612821, 0x6EA06D29, 0x6EA06C42, 0x6EA06C63, 0x6EA06C84, 0x6EA06CA5,
    0x6EA06CC6, 0x6EA06CE7, 0x6EA06E10, 0x6EA06E31, 0x6EA06E52, 0x6EA06E73, 0x6EA06E94,
    0x6EA06EB5, 0x6EA06ED6, 0x6EA06EF7, 0x6EA06F00, 0x4E612B21, 0x3DC05FF8, 0x0E612939,
    0x0E612800, 0x4E612B19, 0x0E212B39, 0x4E212839, 0x0E612841, 0x3DC057E2, 0x4E612841,
    0xAD4D63E2, 0x0E612842, 0x4E612B02, 0x0E212842, 0x4E212822, 0x0E612861, 0xAD000819,
    0x4E612BA1, 0xAD4E0FE2, 0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822, 0x0E612881,
    0x3D800802, 0x4E6129A1, 0xAD4F0FE2, 0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822,
    0x0E6128A1, 0x3D800C02, 0x4E612B61, 0xAD500FE2, 0x0E612842, 0x4E612862, 0x0E212842,
    0x4E212822, 0x0E6128C1, 0x3D801002, 0x4E612BE1, 0xAD510FE2, 0x0E612842, 0x4E612862,
    0x0E212842, 0x4E212822, 0x0E6128E1, 0x3D801402, 0x4E612961, 0xAD520FE2, 0x0E612842,
    0x4E612862, 0x0E212842, 0x4E212822, 0x0E612A01, 0x3D801802, 0x4E6129E1, 0xAD530FE2,
    0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822, 0x0E612A21, 0x3D801C02, 0x4E612B41,
    0xAD540FE2, 0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822, 0x0E612A41, 0x3D802002,
    0x4E612B81, 0xAD550FE2, 0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822, 0x0E612A61,
    0x3D802402, 0x4E612BC1, 0xAD560FE2, 0x0E612842, 0x4E612862, 0x0E212842, 0x4E212822,
    0x0E612A81, 0x3D802802, 0x4E612901, 0xAD570FE2, 0x0E612842, 0x4E612862, 0x0E212842,
    0x4E212822, 0x0E612AA1, 0x3D802C02, 0x4E612941, 0xAD580FE2, 0x0E612842, 0x4E612862,
    0x0E212842, 0x4E212822, 0x0E612AC1, 0x3D803002, 0x4E612981, 0xAD590FE2, 0x0E612842,
    0x4E612862, 0x0E212842, 0x4E212822, 0x0E612AE1, 0x3D803402, 0x4E6129C1, 0x3DC0D3E2,
    0x3DC0DBE3, 0x0E612842, 0x4E612862, 0x0E212842, 0x3DC0D7E3, 0x4E212822, 0x3DC0DFE1,
    0x0E612863, 0x4E612820, 0x3DC0E3E1, 0x4E612823, 0x0E212861, 0x4E212801, 0xAD070402,
    0x910E43FF, 0xA9494FF4, 0xA94857F6, 0xA9475FF8, 0xA94667FA, 0xA9456FFC, 0xA9447BFD,
    0x6D4323E9, 0x6D422BEB, 0x6D4133ED, 0x6CCA3BEF, 0xD65F03C0,)

# version: cave start, words, sites (routine offsets from llvm-nm).
VERSIONS = {
    1: (0x1151D34, CAVE_V1, sites(0x1151D34, setup=0, handler=0x60, zones=0xD8, mode=0xA8)),
    2: (0x1151CF0, CAVE_V2, sites(0x1151CF0, setup=0, handler=0x60, zones=0x114, mode=0xF4,
                                  mode_pre=0xCC)),
    3: (0x1151CC4, CAVE_V3, sites(0x1151CC4, setup=0, handler=0x60, zones=0x140, mode=0x11C,
                                  mode_pre=0xF0)),
}
CAVE, CAVE_WORDS, SITES = VERSIONS[VERSION]          # the current version
GB_SETUP, GB_HANDLER, GB_MODE_PRE, GB_MODE, GB_ZONES = (
    CAVE, CAVE + 0x60, CAVE + 0xF0, CAVE + 0x11C, CAVE + 0x140)
CAVE_LO = min(c for c, _, _ in VERSIONS.values())    # CAVE_DEVELIFIED's start
for _v, (_c, _w, _s) in VERSIONS.items():
    assert _c + 4 * len(_w) == CAVE_END and _c >= CAVE_LO, _v
    assert _w[3] == b(_c + 12, SET_SWITCH, True)                       # gb_setup: the original call
    assert _w[0x78 // 4] == b(_c + 0x78, HANDLER_BACK)
    assert _w[0x8C // 4] == b(_c + 0x8C, HANDLER_DONE)
assert len(CAVE_V1) == 257 and len(CAVE_V2) == 274 and len(CAVE_V3) == 285 and CAVE_LO + 4 * len(CAVE_DEVELIFIED) == CAVE_END
assert CAVE_V1[0xA8 // 4] == 0xA9BE7BFD and CAVE_V1[0xD8 // 4] == 0xF9405AF5   # gb_mode, gb_zones
assert CAVE_V2[0xCC // 4] == CAVE_V2[0xF4 // 4] == 0xA9BE7BFD and CAVE_V2[0x114 // 4] == 0xF9405AF5
assert CAVE_V3[0xF0 // 4] == CAVE_V3[0x11C // 4] == 0xA9BE7BFD and CAVE_V3[0x140 // 4] == 0xF9405AF5


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def word(d, a):
    return struct.unpack_from("<I", d, a)[0]


def cave_dev(d):
    return all(word(d, CAVE_LO + 4 * i) == w for i, w in enumerate(CAVE_DEVELIFIED))


def cave_version(d):
    """0 develified, 1 or 2 when that version's code is in the cave, None otherwise."""
    if cave_dev(d):
        return 0
    for v, (c, words, _) in VERSIONS.items():
        if all(word(d, c + 4 * i) == w for i, w in enumerate(words)) and \
                all(word(d, CAVE_LO + 4 * i) == CAVE_DEVELIFIED[i] for i in range((c - CAVE_LO) // 4)):
            return v
    return None


def state(d):
    """(version, parts applied): (0, []) develified; None when unrecognised
    (a site or the cave is neither develified nor one version, or the cave
    doesn't match the parts)."""
    v = cave_version(d)
    if v is None:
        return None
    if v == 0:
        ok = all(word(d, a) == dev for ss in VERSIONS[VERSION][2].values() for a, dev, _ in ss)
        return (0, []) if ok else None
    on = []
    for p, ss in VERSIONS[v][2].items():
        words = [word(d, a) for a, _, _ in ss]
        if words == [x[2] for x in ss]:
            on.append(p)
        elif words != [x[1] for x in ss]:
            return None
    return (v, on) if on else None


def parts_on(d):
    st = state(d)
    return None if st is None else st[1]


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised.
    e.g. gearbox@v2=switch+zones+mode (v1, b61: gearbox=switch+zones+mode)."""
    st = state(d)
    if st is None:
        return None
    v, on = st
    if not on:
        return ""
    return ("gearbox=" if v == 1 else f"gearbox@v{v}=") + "+".join(on)


def problems(d):
    """Combinations that don't work, for rr3_build.py patches."""
    st = state(d) or (0, [])
    v, on = st
    out = []
    if v == 1:
        out.append("gearbox v1 never sets manual (the input update skips its write when the mode is "
                   "0, issue #955): patch again for v3")
    if v == 2:
        out.append("gearbox v2 puts AI cars in manual too, so they can't move (b62, issue #955): "
                   "patch again for v3")
    if "zones" in on and "mode" not in on:
        out.append("part zones without mode: the zones only shift in mode 2, so zone touches lose "
                   "their pedal and never shift")
    if "mode" in on and "zones" not in on:
        out.append("part mode without zones: with Manual on, tilt players get a manual gearbox "
                   "and no way to shift")
    return out


def write(d, parts, restore=False, version=VERSION):
    """Apply (or restore) parts in `version`. A lib with another version's
    code is first put back to develified, keeping its parts."""
    v, on = state(d)
    if v and v != version:
        for ss in VERSIONS[v][2].values():
            for a, dev, _ in ss:
                struct.pack_into("<I", d, a, dev)
        for i, w in enumerate(CAVE_DEVELIFIED):
            struct.pack_into("<I", d, CAVE_LO + 4 * i, w)
    else:
        on = [] if not v else on
    on = [p for p in PARTS if (p in on or p in parts) and not (restore and p in parts)]
    cave, words, ss = VERSIONS[version]
    for p in PARTS:
        for a, dev, new in ss[p]:
            struct.pack_into("<I", d, a, new if p in on else dev)
    for i, w in enumerate(CAVE_DEVELIFIED):
        struct.pack_into("<I", d, CAVE_LO + 4 * i, w)
    if on:
        for i, w in enumerate(words):
            struct.pack_into("<I", d, cave + 4 * i, w)


def describe(d):
    st = state(d)
    if st is None:
        return "unrecognised"
    v, on = st
    return f"patched v{v}: " + "+".join(on) if on else "develified"


# ---------------------------------------------------------------- GUI part
GUI_NAME = "DisplayMenu.gui"
GUI_PATH = "gui/processed/"
EA_GUI = os.path.join(ROOT, "game", "gui", GUI_NAME)
LIB = os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz")
EA_GUI_MD5 = "ed4df075720067b48a828c084b3866eb"     # EA's, from Tom's phone (40,984 bytes)
OURS_GUI_MD5 = {"v1": "71c4ff842a19708d8c0bd2c34e8c5544"}   # = PhilouFox's (42,041 bytes)

# PhilouFox's moves in the HUD tab (1-based line of EA's decrypted XML,
# its GuiTransform y, the new y).
GUI_MOVES = [
    (17, "-0.22", "-0.27"), (20, "0.135", "-0.03"), (23, "0.135", "-0.03"),
    (26, "0.135", "-0.03"), (29, "-0.22", "-0.27"), (32, "-0.22", "-0.27"),   # labels
    (35, "0.25", "0.09"), (38, "0.25", "0.09"), (41, "-0.1", "-0.155"),
    (44, "-0.1", "-0.155"), (47, "-0.1", "-0.155"), (68, "0.25", "0.09"),     # switches
]
GUI_AFTER = 69                        # EA's line 69: SWITCH_AUTO_CONTRAST's </GuiSwitch>
GUI_AFTER_TEXT = "\t\t\t\t</GuiSwitch>"
_T = ('<GuiTransform x="{x}" xRel="true" xAspect="false" y="{y}" yRel="true" yAspect="false" '
      'width="{w}" widthRel="true" widthAspect="false" height="{h}" heightRel="true" heightAspect="false" '
      'child_anchor="Center" parent_anchor="Center" />')
GUI_NEW = [
    f'\t\t\t\t<GuiLabel type="11" id="{LABEL_ID}" text="Transmission" font="Conduit_Medium" r="255" g="255" '
    'b="255" editor_only_text="false" anchor="8" wrapped="false" forceUppercase="false" wrapMode="WordWrap" '
    'leading="1" scrolling="false" anchorInBox="true" bestFit="true" bestFitLineCount="0" '
    'bestFitResizeRect="false" measureWithLineHeight="false" strike_through="false" rotation="0" style="">',
    "\t\t\t\t\t" + _T.format(x="0.0351288", y="0.24", w="0.25", h="0.07"),
    "\t\t\t\t</GuiLabel>",
    f'\t\t\t\t<GuiSwitch type="127" id="{SWITCH_ID}" id_string="SWITCH_MANUAL_GEARBOX" OnLabel="Auto" '
    'OffLabel="Manual" sound="menu_click_toggle">',
    "\t\t\t\t\t" + _T.format(x="0", y="0.36", w="0.180556", h="0.120643"),
    "\t\t\t\t</GuiSwitch>",
]


def make_gui(ea_xml):
    """EA's decrypted DisplayMenu.gui (str) -> ours (str)."""
    lines = ea_xml.split("\n")
    for n, old, new in GUI_MOVES:
        line = lines[n - 1]
        if "<GuiTransform " not in line or line.count(f' y="{old}" ') != 1:
            raise ValueError(f"{GUI_NAME} line {n}: no GuiTransform with y={old} (not EA's file?)")
        lines[n - 1] = line.replace(f' y="{old}" ', f' y="{new}" ')
    if lines[GUI_AFTER - 1] != GUI_AFTER_TEXT or 'id_string="SWITCH_AUTO_CONTRAST"' not in lines[66]:
        raise ValueError(f"{GUI_NAME}: SWITCH_AUTO_CONTRAST not at lines 67-69 (not EA's file?)")
    if 'id_string="SWITCH_MANUAL_GEARBOX"' in ea_xml:
        raise ValueError(f"{GUI_NAME}: already has SWITCH_MANUAL_GEARBOX")
    return "\n".join(lines[:GUI_AFTER] + GUI_NEW + lines[GUI_AFTER:])


def build_gui(out, ea_path=EA_GUI, lib_path=LIB):
    sys.path.insert(0, TOOLS)
    import rr3_nct
    raw = open(ea_path, "rb").read()
    if hashlib.md5(raw).hexdigest() != EA_GUI_MD5:
        raise ValueError(f"{ea_path}: md5 {hashlib.md5(raw).hexdigest()} is not EA's {GUI_NAME} ({EA_GUI_MD5})")
    lib = rr3_nct.read_lib(lib_path)
    xml = rr3_nct.crypt(raw, lib)
    if not xml.startswith(b"<?xml"):
        raise ValueError("not a .gui layout (no XML after decryption): wrong lib?")
    data = rr3_nct.crypt(make_gui(xml.decode("ascii")).encode("ascii"), lib)
    if hashlib.md5(data).hexdigest() != OURS_GUI_MD5["v1"]:
        raise ValueError("result differs from v1's DisplayMenu.gui (PhilouFox's file)")
    dst = os.path.join(out, GUI_PATH, GUI_NAME)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "wb").write(data)
    return dst


def describe_gui(path):
    h = hashlib.md5(open(path, "rb").read()).hexdigest()
    if h == EA_GUI_MD5:
        return f"EA's {GUI_NAME} (no Transmission switch)"
    for v, m in OURS_GUI_MD5.items():
        if h == m:
            return f"ours: {GUI_NAME} {v} (Transmission switch; = PhilouFox's file)"
    return "unknown"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--parts", default=None, help="comma-separated, from " + ",".join(PARTS) + " (default: all)")
    p.add_argument("--restore", action="store_true", help="put the develified bytes back")
    p.add_argument("--version", type=int, choices=sorted(VERSIONS), default=VERSION,
                   help="version to write (default: %(default)s; 1 never sets manual, 2 stops the AI cars)")
    g = sub.add_parser("gui")
    g.add_argument("out")
    g.add_argument("--gui", default=EA_GUI, help="EA's DisplayMenu.gui (default: %(default)s)")
    g.add_argument("--lib", default=LIB, help="lib with the .gui key (default: the develified lib)")
    gc = sub.add_parser("gui-check")
    gc.add_argument("file")
    a = ap.parse_args()

    if a.cmd in ("gui", "gui-check"):
        try:
            if a.cmd == "gui":
                dst = build_gui(a.out, a.gui, a.lib)
                print(f"{hashlib.md5(open(dst, 'rb').read()).hexdigest()}  {dst}")
            else:
                print(f"{a.file}: {describe_gui(a.file)}")
        except (ValueError, OSError) as e:
            sys.exit(f"gearbox gui: {e}")
        return

    d = load(a.lib if a.cmd == "check" else a.inp)
    if parts_on(d) is None:
        sys.exit("gearbox: unexpected bytes at a site (0xd9de84, 0xd9e298, 0xb1db08, 0xc29378, "
                 "0xc294b0) or the cave (0x1151cc4..0x1152138): not the v14.0.1 develified build?")
    if a.cmd == "check":
        print(f"gearbox (manual gearbox for touch players): {describe(d)}")
        return
    if a.parts is None:
        parts = list(PARTS)
    else:
        parts = [x for x in a.parts.split(",") if x]
        bad = [x for x in parts if x not in PARTS]
        if bad or not parts:
            sys.exit(f"--parts: unknown {bad}; choose from {','.join(PARTS)}")
    write(d, parts, a.restore, a.version)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: gearbox {describe(d)}")
    for x in problems(d):
        print("warning:", x)


if __name__ == "__main__":
    main()
