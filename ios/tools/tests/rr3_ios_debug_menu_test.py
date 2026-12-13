#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_debug_menu.py v1.15 on a synthetic Mach-O (no game file).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_debug_menu_test.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ios_test_util as u  # noqa: E402
import rr3_ios_debug_menu as tool  # noqa: E402


def run_filter(label, counter=41, filt=None, plist=None, list_at=None):
    """Run the trim filter (unicorn) on an Apple libc++ std::string label.
    Returns ("keep", sp delta) when it resumes AddCheat, or ("skip", w0, counter)."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_SP, UC_ARM64_REG_LR, UC_ARM64_REG_PC
    import struct
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cave, menu, strs, heap, stack, ret = tool.TRIM_CAVE, 0x10000, 0x20000, 0x30000, 0x80000, 0x40000
    resume = 0x1002DFCAC
    mu.mem_map(cave & ~0xFFF, 0x2000)
    mu.mem_map(resume & ~0xFFF, 0x1000)
    for a in (menu, strs, heap, stack - 0x8000, ret):
        mu.mem_map(a, 0x8000)
    mu.mem_write(cave, filt or tool.TRIM_FILTER)
    if plist or list_at:                               # v10..v13: the prefix list after __eh_frame
        at = list_at or tool.TRIM_LIST_CAVE
        mu.mem_map(0x102B4E000, 0x2000)
        mu.mem_write(at, plist or tool.TRIM_LIST_V10)
    mu.mem_write(menu + 0x4C8, struct.pack("<I", counter))
    b = label.encode()
    if len(b) <= 22:                                   # short: chars at +0, size in byte 23 (bit 7 clear)
        mu.mem_write(strs, b + bytes(23 - len(b)) + bytes([len(b)]))
    else:                                              # long: pointer, size, cap with bit 63 set
        mu.mem_write(heap, b + b"\0")
        mu.mem_write(strs, struct.pack("<QQQ", heap, len(b), (len(b) + 1) | (1 << 63)))
    mu.reg_write(UC_ARM64_REG_X0, menu)
    mu.reg_write(UC_ARM64_REG_X1, strs)
    mu.reg_write(UC_ARM64_REG_SP, stack)
    mu.reg_write(UC_ARM64_REG_LR, ret)
    mu.hook_add(UC_HOOK_CODE, lambda uc, addr, size, ud: uc.emu_stop() if addr in (resume, ret) else None)
    mu.emu_start(cave, 0, count=20000)                 # stops at RESUME (kept) or the caller (hidden)
    pc = mu.reg_read(UC_ARM64_REG_PC)
    if pc == resume:
        return ("keep", stack - mu.reg_read(UC_ARM64_REG_SP))
    assert pc == ret, hex(pc)
    return ("skip", mu.reg_read(UC_ARM64_REG_X0) & 0xFFFFFFFF,
            struct.unpack("<I", mu.mem_read(menu + 0x4C8, 4))[0])


V6_KEPT = ["AI|Skill", "Character|Unlock|Everything", "Character|Unlock|Next Series",
           "Character|Save game", "Character|Validate user data", "Character|Give driver levels",
           "Debug Race Selector", "Web Browser|PRR Website\nFriends, Login", "Time|Reset",
           "Time Trials|WTT|Week 1", "Car|Damage Car", "Car|Degrade Car", "Car|Repair Car",
           "Car|Remove Upgrades From Car", "Party Play|Force 1 Player", "PRR|Offline",
           "PRR|Offline (restart):  ", "PRR|Pin date (restart): "]
V6_HIDDEN = ["", "AI", "Character|Unlock Everything", "Character|Own All Cars", "Character|Wallet|R$|Spend",
             "Car|Remove Car", "Car|Remove All Cars", "Car|Remove Upgrades From All Cars",
             "Cloudcell|Country Code Info", "Web Browser|F1 Signup", "System|GameText Errors: ",
             "Crew|Disp Random Timer: ", "OMP|Force Schedule Sync", "Debug Race", "PRR"]
# trim v7 (issue #590): + Clear money & gold, Toggle VIP, the whole Time Trials menu
V7_ONLY = ["Character|Clear money & gold", "Car|Toggle VIP", "Time Trials|TTC|Force",
           "Time Trials|EnableLiveDON", "Time Trials|Force Version Reset", "Time Trials|Force Season Reset",
           "Time Trials|Clear Formula E Signup"]
# trim v8 (v1.5, Simon's i09): + the LTS and Car Market menus
V8_ONLY = ["LTS|Download ALL", "LTS|Formula 1 2023|Start", "Car Market|Ferrari|F40 [0]"]
# trim v10 (v1.7, = Android trim v9, #690/#717): no Time Penalty; + #683's list and Character > Wallet
V10_ONLY = ["Character|Wallet|R$|Spend", "Character|Wallet|Clear All", "Quests|Reload jobs data",
            "Car|ALL HIGH LOD", "Car|Load all LODs", "Car|Remove Upgrades From All Cars", "Car|Remove Car",
            "Car|Lend Car", "Car|Return All Cars", "Customisation|Unlock All", "Customisation|Lock All",
            "Customisation|Enable Tyres", "Customisation|Enable Ride Height", "Customisation|Enable Profiles",
            "Time Trials|Spectating|Start"]
V10_HIDDEN = ["Time Trials|Time Penalty|Allow Time Penalty", "Time Trials|Time Penalty|Force Time Penalty",
              "Car Market By Version|Ferrari", "Car|Remove All Cars", "Customisation|Add Decals Current Car",
              "Character|Wallet", "Quests|Complete"]
V7_HIDDEN = ["Character|Clear local save", "Character|Give money: ", "Character|Wallet|R$|Clear All",
             "Car|Toggle", "Time Trials", "Time"]


def trim_test():
    """part trim: v8 (Simon's i09), v7 (= Android trim v7) and v6 (filter, call nops, two label edits)."""
    import rr3_ios_prr_social as social
    assert tool.TRIM_CAVE >= social.CAVE + 0x400, "inside prr-social's slot"
    for v in (6, 7, 8):
        sites = {a: (o, n) for a, o, n in tool.TRIM[v]}
        w = int.from_bytes(sites[0x1002DFCA8][1], "little")
        assert w >> 26 == 0x05 and 0x1002DFCA8 + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == tool.TRIM_CAVE
        assert sites[0x1002DFCA8][0] == bytes.fromhex("ff8306d1")   # sub sp, sp, #0x1a0
    for a, _w in tool.TRIM_CALLS:                                  # the 12 calls: k of 0x1002e0c60 + 8k
        assert (a - 0x1002E0C60) % 8 == 0 and (a - 0x1002E0C60) // 8 in (1, 2, 4, 5, 7, 8, 10, 11, 12, 13, 15, 17)
    assert len(tool.TRIM_CALLS) == 12
    v8 = {a: (o, n) for a, o, n in tool.TRIM[8]}
    assert tool.CAR_MARKET_CALL not in v8 and tool.CAR_MARKET_CALL in {a for a, _, _ in tool.TRIM[7]}
    for word, to in ((v8[tool.CAR_MARKET_LOOP][0], 0x1002E2690), (v8[tool.CAR_MARKET_LOOP][1], 0x1002E288C)):
        w = int.from_bytes(word, "little")                         # b.eq imm19
        assert w & 0xFF00001F == 0x54000000, hex(w)
        assert tool.CAR_MARKET_LOOP + ((((w >> 5) & 0x7FFFF) ^ 0x40000) - 0x40000) * 4 == to
    v6_hidden10 = [x for x in V6_HIDDEN if x not in V10_ONLY + ["Car|Remove Upgrades From All Cars"]]
    for filt, plist, kept, hidden in (
            (tool.TRIM_FILTER_V6, None, V6_KEPT, V6_HIDDEN + V7_ONLY + V8_ONLY),
            (tool.TRIM_FILTER, None, V6_KEPT + V7_ONLY, V6_HIDDEN + V7_HIDDEN + V8_ONLY),
            (tool.TRIM_FILTER_V8, None, V6_KEPT + V7_ONLY + V8_ONLY, V6_HIDDEN + V7_HIDDEN),
            (tool.TRIM_FILTER_V10, tool.TRIM_LIST_V10, V6_KEPT + V7_ONLY + V8_ONLY + V10_ONLY,
             v6_hidden10 + [x for x in V7_HIDDEN if not x.startswith("Character|Wallet|")] + V10_HIDDEN)):
        for lab in kept:
            assert run_filter(lab, filt=filt, plist=plist) == ("keep", 0x1A0), lab
        for lab in hidden:
            assert run_filter(lab, 41, filt, plist) == ("skip", 41, 42), lab
    # v10: Android v9's list byte for byte, the same code (only the adr moved), the list after __eh_frame
    android = open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools", "asm",
                                "rr3_debug_menu_filter.s")).read()
    import re
    # Android v9's entries: the list as it is now, without those a later trim
    # version added (tagged "// v10".. in the asm; v14, #1473: ALL ONE CAR and
    # RANDOM OPPONENT CARS, which iOS has no port of yet)
    entries = re.findall(r'\.asciz "([^"]*)"(.*)', android.split("prefixes:")[1])
    labels = [x for x, rest in entries if not re.search(r"//\s*v(1\d|[2-9]\d)\b", rest)]
    assert tool.TRIM_LIST_V10 == b"".join(x.encode() + b"\0" for x in labels) + b"\0"
    assert [i for i in range(0x60) if tool.TRIM_FILTER_V10[i] != tool.TRIM_FILTER_V8[i]] == [0x15, 0x16]
    w = int.from_bytes(tool.TRIM_FILTER_V10[0x14:0x18], "little")          # adr x10
    imm = ((w >> 5) & 0x7FFFF) << 2 | (w >> 29) & 3
    assert w & 0x9F00001F == 0x1000000A and tool.TRIM_CAVE + 0x14 + imm - (1 << 21) == tool.TRIM_LIST_CAVE
    assert 0x102B4EB60 <= tool.TRIM_LIST_CAVE and tool.TRIM_LIST_CAVE + len(tool.TRIM_LIST_V10) <= 0x102B50000
    assert tool.TRIM_FILTER_V11[0x44:0x4C] == tool.TRIM_FILTER_V9[0x44:0x4C] and \
        tool.TRIM_FILTER_V11[:0x44] + tool.TRIM_FILTER_V11[0x4C:] == tool.TRIM_FILTER_V10[:0x44] + tool.TRIM_FILTER_V10[0x4C:]
    d = u.c.fake([tool])
    u.c.patch(tool, d, list(tool.DEFAULT_PARTS) + ["trim"], u.args())
    assert u.c.contents(tool, d) == ("debug-menu=menu@v2+race+settings@v11+nosales+noskillcalc+modes+trim@v20"
                                     "+nophysfix+nowin+noplayerai"), u.c.contents(tool, d)
    assert tool.trim_version(d) == 20 and tool.settings_version(d) == 11
    u.c.patch(tool, d, ["settings"], u.args(settings_version=5))
    u.c.patch(tool, d, ["menu", "trim"], u.args(trim_version=8, menu_version=1))
    assert u.c.contents(tool, d) == ("debug-menu=menu+race+settings@v5+nosales+noskillcalc+modes+trim@v8"
                                     "+nophysfix+nowin+noplayerai")
    assert u.c.get(d, tool.TRIM_LIST_CAVE, len(tool.TRIM_LIST_V10)) == bytes(len(tool.TRIM_LIST_V10)), "v10's list left"
    u.c.patch(tool, d, ["nophysfix", "nowin", "noplayerai"], u.args(), restore=True)
    u.c.patch(tool, d, ["trim"], u.args(trim_version=7))
    assert u.c.contents(tool, d) == "debug-menu=menu+race+settings@v5+nosales+noskillcalc+modes+trim@v7", "i07's entry"
    assert tool.trim_version(d) == 7 and u.c.get(d, tool.CAR_MARKET_LOOP, 4) == bytes.fromhex("80170054")
    u.c.patch(tool, d, ["settings", "trim"], u.args(settings_version=4, trim_version=6))
    assert u.c.contents(tool, d) == "debug-menu=menu+race+settings+nosales+noskillcalc+modes+trim", "i06's entry"
    assert tool.trim_version(d) == 6 and tool.settings_version(d) == 4
    # v6 -> v7 -> restore: the original bytes, nothing of either left
    e = u.c.fake([tool])
    orig = bytes(e)
    u.c.patch(tool, e, ["trim", "settings"], u.args(settings_version=4, trim_version=6))
    u.c.patch(tool, e, ["trim", "settings"], u.args())
    assert tool.trim_version(e) == 20 and tool.settings_version(e) == 11
    assert u.c.get(e, tool.SETTINGS_V4_CAVE, 420) == bytes(420), "v4's code left behind"
    u.c.patch(tool, e, ["trim", "settings"], u.args(), restore=True)
    assert bytes(e) == orig
    u.refuses(lambda: u.c.patch(tool, e, ["trim"], u.args(trim_version=5)), "trim v5 on iOS")
    # v1.6: settings v6 / trim v9 (Simon's i11 hooks into rr3_ios_graphics.py) only when asked for
    f = u.c.fake([tool])
    u.c.patch(tool, f, ["settings", "trim"], u.args())
    assert tool.settings_version(f) == 11 and tool.trim_version(f) == 20, "defaults: v11 / v20"
    u.c.patch(tool, f, ["settings", "trim"], u.args(settings_version=6, trim_version=9))
    assert tool.settings_version(f) == 6 and tool.trim_version(f) == 9
    assert u.c.contents(tool, f) == "debug-menu=settings@v6+trim@v9", u.c.contents(tool, f)
    for word, at, to in ((tool.SETTINGS_V6_CODE[0x104:0x108], tool.SETTINGS_V5_CAVE + 0x104, 0x102B53DB4),
                         (tool.SETTINGS_V6_CODE[0x198:0x19C], tool.SETTINGS_V5_CAVE + 0x198, 0x102B53DDC),
                         (tool.TRIM_FILTER_V9[0x44:0x48], tool.TRIM_CAVE + 0x44, 0x102B53D50)):
        w = int.from_bytes(word, "little")
        assert w >> 26 == 0x05 and at + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == to, hex(at)
    assert tool.TRIM_FILTER_V9[0x60:] == tool.TRIM_FILTER_V8[0x60:], "v9: same prefixes as v8"
    # v1.8: v12 / v13 = v10 / v11 with the list at 0x102b4f400 (Simon's toast took 0x102b4ec00)
    w = int.from_bytes(tool.TRIM_FILTER_V12[0x14:0x18], "little")
    imm = ((w >> 5) & 0x7FFFF) << 2 | (w >> 29) & 3
    assert tool.TRIM_CAVE + 0x14 + imm - (1 << 21) == tool.TRIM_LIST_CAVE_V12
    assert [i for i in range(0x60) if tool.TRIM_FILTER_V12[i] != tool.TRIM_FILTER_V10[i]] == [0x15]
    assert tool.TRIM_FILTER_V13[0x44:0x4C] == tool.TRIM_FILTER_V9[0x44:0x4C]
    for lab in ("Character|Wallet|R$|Spend", "Car|Lend Car"):
        mu_keep = run_filter(lab, filt=tool.TRIM_FILTER_V12, plist=None, list_at=tool.TRIM_LIST_CAVE_V12)
        assert mu_keep == ("keep", 0x1A0), lab
    assert run_filter("Time Trials|Time Penalty|Allow Time Penalty", 41, tool.TRIM_FILTER_V12, None,
                      list_at=tool.TRIM_LIST_CAVE_V12) == ("skip", 41, 42)
    # the old list address may hold another tool's bytes (the toast): not refused, not overwritten
    g = u.c.fake([tool])
    u.c.patch(tool, g, ["trim"], u.args(trim_version=12))
    u.c.put(g, tool.TRIM_LIST_CAVE, b"\x08\x3f\x00\xb0" * 16)
    assert tool.trim_version(g) == 12
    u.c.patch(tool, g, ["trim"], u.args(trim_version=13))
    assert tool.trim_version(g) == 13 and u.c.get(g, tool.TRIM_LIST_CAVE, 4) == b"\x08\x3f\x00\xb0"
    u.c.patch(tool, g, ["trim"], u.args(), restore=True)
    assert tool.trim_version(g) == 0 and u.c.get(g, tool.TRIM_LIST_CAVE, 4) == b"\x08\x3f\x00\xb0"
    u.c.patch(tool, f, ["trim"], u.args(trim_version=11))
    assert tool.trim_version(f) == 11 and u.c.contents(tool, f) == "debug-menu=settings@v6+trim@v11"
    u.c.patch(tool, f, ["settings", "trim"], u.args(), restore=True)
    assert tool.settings_version(f) == 0 and tool.trim_version(f) == 0
    trim_v14_test()
    trim_v16_test()
    trim_v18_test()
    trim_v20_test()
    # a v7 filter with v6's settings code half written: unknown
    u.c.put(e, tool.SETTINGS_V4_CAVE, tool.SETTINGS_V4[-1][2][:8])
    assert tool.settings_version(e) is None and u.c.contents(tool, e) is None


ADD_VP = ["Championships|Season 1|Round 1|Add VP", "Championships|Season 12|Round 10|Add VP"]
NOT_ADD_VP = ["Championships|Season 1|Round 1|Current VP", "Championships|Placeholder", "Championships|Season ",
              "Championships|Season |Add V", "|Add VP", "Championships|Add VP", "Championships|Seasons|Add VP x",
              "Championships|Season 1|Round 1|Add VP ", "Championships|Season 1|Round 1|Add VPs"]


def trim_v14_test():
    """trim v14 / v15 (v1.9, = Android trim v10, #648): Add VP via the (prefix, suffix) pairs."""
    import rr3_ios_graphics as gfx
    v12, v14 = ({a: (o, n) for a, o, n in tool.TRIM[v]} for v in (12, 14))
    assert set(v12) - set(v14) == {tool.CHAMPIONSHIP_CALL}, "v14 runs SetupChampionshipCheats again"
    assert v12[tool.CHAMPIONSHIP_CALL][0] == bytes.fromhex("8b9dff97")          # bl 0x1002c82ac
    w = int.from_bytes(v12[tool.CHAMPIONSHIP_CALL][0], "little")
    assert tool.CHAMPIONSHIP_CALL + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == 0x1002C82AC
    assert [i for i in range(0x60) if tool.TRIM_FILTER_V14[i] != tool.TRIM_FILTER_V12[i]] == [0x1C, 0x1D]
    w = int.from_bytes(tool.TRIM_FILTER_V14[0x1C:0x20], "little")                # cbz w11, pairs
    assert w & 0xFF00001F == 0x3400000B and tool.TRIM_CAVE + 0x1C + ((w >> 5) & 0x7FFFF) * 4 == tool.PAIRS_CAVE
    assert tool.TRIM_FILTER_V15[0x44:0x4C] == tool.TRIM_FILTER_V9[0x44:0x4C]
    assert tool.TRIM_CAVE + len(tool.TRIM_FILTER_V14) <= tool.SETTINGS_V5_CAVE, "inside trim's slot"
    for filt in (tool.TRIM_FILTER_V14,):
        for lab in ADD_VP + V6_KEPT + V10_ONLY:
            assert run_filter(lab, filt=filt, list_at=tool.TRIM_LIST_CAVE_V12, plist=tool.TRIM_LIST_V10) \
                == ("keep", 0x1A0), lab
        for lab in NOT_ADD_VP + V10_HIDDEN:
            assert run_filter(lab, 41, filt, tool.TRIM_LIST_V10, list_at=tool.TRIM_LIST_CAVE_V12) \
                == ("skip", 41, 42), lab
    # v12 hides Add VP
    assert run_filter(ADD_VP[0], 41, tool.TRIM_FILTER_V12, tool.TRIM_LIST_V10,
                      list_at=tool.TRIM_LIST_CAVE_V12) == ("skip", 41, 42)
    # problems(): v14 / v15 without vp-listener; graphics accepts v15
    d = u.c.fake([tool, gfx])
    u.c.put(d, tool.VP_LISTENER[0], bytes.fromhex("a00100b4"))
    u.c.patch(tool, d, ["trim"], u.args(trim_version=14))
    assert tool.trim_version(d) == 14 and tool.problems(d), "v14 without vp-listener"
    u.c.put(d, tool.VP_LISTENER[0], tool.VP_LISTENER[1])
    assert tool.problems(d) == []
    u.c.put(d, tool.VP_LISTENER[0], bytes.fromhex("a00100b4"))
    u.c.patch(tool, d, ["trim"], u.args(trim_version=12))
    assert tool.problems(d) == [], "v12 has no Add VP"
    u.c.patch(tool, d, ["settings", "trim"], u.args(settings_version=6, trim_version=15))
    u.c.patch(gfx, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=settings@v6+trim@v15" and u.c.contents(gfx, d) == "graphics@v2"
    assert tool.problems(d), "v15 without vp-listener"
    u.c.patch(tool, d, ["trim"], u.args(trim_version=13))
    assert u.c.contents(tool, d) == "debug-menu=settings@v6+trim@v13", "i13 still reads"
    u.c.patch(gfx, d, ["graphics"], u.args(), restore=True)
    u.c.patch(tool, d, ["settings", "trim"], u.args(), restore=True)
    assert tool.trim_version(d) == 0


RESET_EVENTS = ["Career|Super Group: Bonus|Exotic|Stream 3 (id 1042) Locked|Reset Events",
                "Career|Super Group: |Reset Events", "Career|Super Group: A|B|C (id 7) |Reset Events"]
NOT_RESET_EVENTS = ["Career|Super Group: A|B|C (id 7) |Unlock", "Career|Super Group: A|B|C (id 7) |Set Progress",
                    "Career|Super Group: A|B|C (id 7) |View", "Career|Super Group: A|B|C (id 7) |Set Active",
                    "Career|Super Group: A|B|C (id 7) |Reset Event", "Career|Super Group:|Reset Events",
                    "Character|Early Access|Streams: X (id : 3)|Reset Events", "Career|Reset Events",
                    "|Reset Events", "Career|Super Group: A|Reset Events x"]
# i00's own code (read from the file): a Set Progress callback (vtable slot 6; the
# three are the same but for the last word, the tail call to 0x1002bfa48) and the
# label tail of each row (add x8, ..; adrp/add x9 0x102588e2d; ldr x9; str x9;
# mov/movk w9 "ress"; str w9, [x8, #8]; (the third: adrp/add x9 of its vtable;) strb wzr, [x8, #0xc]).
CALLBACKS = {0x1002F9878: "08a440a9221140b9001545bd0959a8522101271e0008211e0100381ee00308aa6c18ff17",
             0x1002FA328: "08a440a9221140b9001545bd0959a8522101271e0008211e0100381ee00308aac015ff17",
             0x10030C558: "08a440a9221140b9001545bd0959a8522101271e0008211e0100381ee00308aa34cdfe17"}
LABELS = {0x1002E1CBC: "a802148b291501f029b53891290140f9090100f949ae8c52696eae72090900b91f310039",
          0x1002E2130: "0803158b291501d029b53891290140f9090100f949ae8c52696eae72090900b91f310039",
          0x1002F2E58: "4803198ba91401d029b53891290140f9090100f949ae8c52696eae72090900b9094501f029c135911f310039"}
SET_PROGRESS_FN = 0x1002BFA48


def run_callback(at, code, slider, stream=1042):
    """Run a Set Progress callback; returns (x0, w1, w2) at its tail call to 0x1002bfa48."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_PC
    import struct
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x1002BF000, 0x60000)
    mu.mem_write(at, code)
    clo, menu, obj = 0x10000, 0x20000, 0x30000
    for a in (clo, menu, obj):
        mu.mem_map(a, 0x1000)
    mu.mem_write(clo + 8, struct.pack("<QQ", menu, obj))
    mu.mem_write(menu + 0x514, struct.pack("<f", slider))
    mu.mem_write(obj + 0x10, struct.pack("<I", stream))
    mu.reg_write(UC_ARM64_REG_X0, clo)
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, ud: uc.emu_stop() if a == SET_PROGRESS_FN else None)
    mu.emu_start(at, 0, count=20)
    assert mu.reg_read(UC_ARM64_REG_PC) == SET_PROGRESS_FN
    return (mu.reg_read(UC_ARM64_REG_X0), mu.reg_read(UC_ARM64_REG_X1) & 0xFFFFFFFF,
            mu.reg_read(UC_ARM64_REG_X2) & 0xFFFFFFFF)


def run_label(at, code, string):
    """Run a row's label tail with the string at 0x102588e2d; returns the 13 bytes it writes."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X24, \
        UC_ARM64_REG_X25, UC_ARM64_REG_X26
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x1002E0000, 0x20000)
    mu.mem_map(0x102588000, 0x1000)
    mu.mem_write(at, code)
    mu.mem_write(tool.SET_PROGRESS, string + b"\0")
    buf = 0x40000
    mu.mem_map(buf, 0x1000)
    mu.mem_write(buf, b"\xee" * 0x40)
    base, off = {0x1002E1CBC: (UC_ARM64_REG_X21, UC_ARM64_REG_X20), 0x1002E2130: (UC_ARM64_REG_X24, UC_ARM64_REG_X21),
                 0x1002F2E58: (UC_ARM64_REG_X26, UC_ARM64_REG_X25)}[at]   # add x8, base, off
    mu.reg_write(base, buf)
    mu.reg_write(off, 0x10)                             # the format part's length
    mu.emu_start(at, at + len(code))
    out = bytes(mu.mem_read(buf + 0x10, 13))
    assert bytes(mu.mem_read(buf, 0x10)) == b"\xee" * 0x10 and bytes(mu.mem_read(buf + 0x1D, 3)) == b"\xee" * 3
    return out


def trim_v16_test():
    """trim v16 / v17 (v1.13, = Android trim v13, #1139): Reset Events."""
    import rr3_ios_graphics as gfx
    v14, v16 = ({a: (o, n) for a, o, n in tool.TRIM[v]} for v in (14, 16))
    v15, v17 = ({a: (o, n) for a, o, n in tool.TRIM[v]} for v in (15, 17))
    extra = {a for a, _, _ in tool.RESET_ONLY}
    assert set(v16) - set(v14) == extra and set(v14) <= set(v16) and set(v17) - set(v15) == extra
    for a in v14:
        if a != tool.TRIM_CAVE:
            assert v14[a] == v16[a] and v15[a] == v17[a], hex(a)
    # the filter and pair code: v14's, byte for byte; only the pair list grows
    assert tool.TRIM_FILTER_V16[:0x60 + 132] == tool.TRIM_FILTER_V14[:0x60 + 132]
    assert tool.TRIM_FILTER_V17[:0x60 + 132] == tool.TRIM_FILTER_V15[:0x60 + 132]
    assert tool.TRIM_FILTER_V17[0x44:0x4C] == tool.TRIM_FILTER_V9[0x44:0x4C]
    assert tool.PAIRS_CAVE + len(tool.TRIM_PAIRS_V16) == 0x102B51528 <= tool.SETTINGS_V5_CAVE
    # Android v13's pair list, read from tools/rr3_debug_menu.py (PAIRS13's strings)
    import struct
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools"))
    import rr3_debug_menu as android
    a13 = struct.pack(f"<{len(android.PAIRS13)}I", *android.PAIRS13)
    for text in (b"Championships|Season \0|Add VP\0Career|Super Group: \0|Reset Events\0",):
        assert text in a13 and text in tool.TRIM_PAIRS_V16
    assert [(hex(a), o, n) for a, o, n in android.RESET_ONLY][-1][1:] == \
        ((0x20746553, 0x676F7250, 0x73736572), (0x65736552, 0x76452074, 0x73746E65))
    # the filter: Reset Events kept, Add VP still kept, the rest as v14
    for filt in (tool.TRIM_FILTER_V16,):
        for lab in RESET_EVENTS + ADD_VP + V6_KEPT + V10_ONLY + ["LTS|Formula 1|Reset Events",
                                                                  "Time Trials|WTT|Week 1|Reset Events"]:
            assert run_filter(lab, filt=filt, list_at=tool.TRIM_LIST_CAVE_V12, plist=tool.TRIM_LIST_V10) \
                == ("keep", 0x1A0), lab
        for lab in NOT_RESET_EVENTS + NOT_ADD_VP + V10_HIDDEN:
            assert run_filter(lab, 41, filt, tool.TRIM_LIST_V10, list_at=tool.TRIM_LIST_CAVE_V12) \
                == ("skip", 41, 42), lab
    for lab in RESET_EVENTS:                            # v14 hides them
        assert run_filter(lab, 41, tool.TRIM_FILTER_V14, tool.TRIM_LIST_V10,
                          list_at=tool.TRIM_LIST_CAVE_V12) == ("skip", 41, 42), lab
    # i00's callbacks: the slider (0..1) x 100 -> w1; v16 passes 0, menu and stream as before
    for at, code in CALLBACKS.items():
        code = bytes.fromhex(code)
        old, new = v16[at + 0x18]
        assert code[0x18:0x1C] == old
        w = int.from_bytes(code[0x20:0x24], "little")
        assert w >> 26 == 0x05 and at + 0x20 + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == SET_PROGRESS_FN
        patched = code[:0x18] + new + code[0x1C:]
        for slider, want in ((0.0, 0), (0.37, 37), (1.0, 100)):
            assert run_callback(at, code, slider) == (0x20000, want, 1042), (hex(at), slider)
            assert run_callback(at, patched, slider) == (0x20000, 0, 1042), (hex(at), slider)
    # i00's label tails: "Set Progress" -> "Reset Events" with the string and the two words
    for at, code in LABELS.items():
        code = bytes.fromhex(code)
        old, new = v16[at + 0x14]
        assert code[0x14:0x1C] == old == tool.RESS
        patched = code[:0x14] + new + code[0x1C:]
        assert run_label(at, code, b"Set Progress") == b"Set Progress\0"
        assert run_label(at, patched, b"Reset Events") == b"Reset Events\0", hex(at)
    # contents, problems (Add VP), graphics accepts v17, older files still read
    d = u.c.fake([tool, gfx])
    u.c.put(d, tool.VP_LISTENER[0], bytes.fromhex("a00100b4"))
    u.c.patch(tool, d, ["trim"], u.args(trim_version=16))
    assert tool.trim_version(d) == 16 and u.c.contents(tool, d) == "debug-menu=trim@v16"
    assert tool.problems(d) and "v16" in tool.problems(d)[0]
    u.c.put(d, tool.VP_LISTENER[0], tool.VP_LISTENER[1])
    assert tool.problems(d) == []
    u.refuses(lambda: u.c.patch(gfx, d, ["graphics"], u.args()), "graphics over trim v16")
    u.c.patch(tool, d, ["settings", "trim"], u.args(settings_version=12, trim_version=17))
    u.c.patch(gfx, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=settings@v12+trim@v17" and u.c.contents(gfx, d) == "graphics@v2"
    u.c.patch(tool, d, ["trim"], u.args(trim_version=15))
    assert u.c.contents(tool, d) == "debug-menu=settings@v12+trim@v15", "v17 -> v15"
    for a in extra:
        assert u.c.get(d, a, len(v16[a][0])) == v16[a][0], hex(a)
    u.c.patch(tool, d, ["trim"], u.args(trim_version=17))
    u.c.patch(gfx, d, ["graphics"], u.args(), restore=True)
    u.c.patch(tool, d, ["settings", "trim"], u.args(), restore=True)
    assert tool.trim_version(d) == 0 and u.c.get(d, tool.SET_PROGRESS, 12) == b"Set Progress"
    exe = os.environ.get("RR3_IOS_I00")
    if exe:                                             # the embedded code and every original word are i00's
        e = bytearray(open(exe, "rb").read())
        for at, code in list(CALLBACKS.items()) + list(LABELS.items()):
            assert u.c.get(e, at, len(code) // 2).hex() == code, hex(at)
        for a, o, _n in tool.TRIM[16] + tool.TRIM[17]:
            assert u.c.get(e, a, len(o)) == o, hex(a)
    print("  trim v16/v17: Reset Events kept by the pairs; i00's callbacks pass 0, its labels read Reset Events"
          + ("" if exe else " (RR3_IOS_I00 not set: embedded i00 bytes not re-read)"))


def settings_test():
    """part settings v5 (issue #309): hooks into its cave, the two PRR entries."""
    s5 = {a: (o, n) for a, o, n in tool.SETTINGS[5]}
    code = s5[tool.SETTINGS_V5_CAVE][1]
    assert len(code) == 684 and code.count(b"RRDM\x04\0\0\0") == 1 and b"%s/debug_menu_settings.dat\0" in code
    assert tool.SETTINGS_V5_CAVE >= tool.TRIM_CAVE + len(tool.TRIM_FILTER) and tool.SETTINGS_V5_CAVE + 684 <= 0x102B51C00
    ends = {0x1000B7C20: 0, 0x1006F8B68: 0x68, 0x1002BA330: 0x220, 0x1002BA57C: 0x220,
            0x1002BC3F8: 0x220, 0x1002C2134: 0x230}          # settings_save, _load, toggle_saved, pin_saved
    for addr, rel in ends.items():
        w = int.from_bytes(s5[addr][1], "little")
        assert w >> 26 in (0x05, 0x25), hex(addr)
        assert addr + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == tool.SETTINGS_V5_CAVE + rel, hex(addr)
    assert s5[0x102587D8B][1] == b"PRR|Offline (restart):  " and s5[0x102587C7C][1] == b"PRR|Pin date (restart): "
    assert s5[0x100538D34][1] == s5[0x1007F2978][1] == bytes.fromhex("08008052")   # mov w8, #0
    assert (tool.OFFLINE_FLAG, tool.PIN_FLAG) == (0x103251CB0, 0x10324F9F0)
    # v4 (v1.1): its cave follows the username code, inside the __TEXT gap
    import rr3_ios_username as un
    assert tool.SETTINGS_V4_CAVE >= un.BTN_CAVE + len(un.BTN_CODE), "overlaps the username button cave"
    code = tool.SETTINGS_V4[-1][2]
    assert len(code) == 420 and code.count(b"RRDM") == 1 and b"%s/debug_menu_settings.dat\0" in code
    for addr, _old, new in tool.SETTINGS_V4[:4]:               # every hook lands in the cave
        w = int.from_bytes(new, "little")
        assert w >> 26 in (0x05, 0x25), hex(addr)
        t = addr + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4
        assert tool.SETTINGS_V4_CAVE <= t < tool.SETTINGS_V4_CAVE + 420, hex(t)
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["menu", "settings"], u.args(settings_version=4, menu_version=1))
    assert u.c.contents(tool, d) == "debug-menu=menu+settings"
    u.c.patch(tool, d, ["menu", "settings"], u.args(menu_version=1, settings_version=5))
    assert u.c.contents(tool, d) == "debug-menu=menu+settings@v5"
    u.c.patch(tool, d, ["settings"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=menu+settings@v11" and tool.settings_version(d) == 11
    u.c.patch(tool, d, ["settings"], u.args(settings_version=8))
    assert u.c.contents(tool, d) == "debug-menu=menu+settings@v8"
    u.c.patch(tool, d, ["settings"], u.args(settings_version=6))
    assert u.c.contents(tool, d) == "debug-menu=menu+settings@v6", "i11..i13 still read"
    # v1.12 (#957): settings v9..v12, PRR|Old soundtrack on v7 / v8; each reads back, the others'
    # bytes go, v7 / v8 put the soundtrack sites back, and a restore gives the original bytes
    for v in (9, 10, 11, 12, 7, 12, 8, 11, 9):
        u.c.patch(tool, d, ["settings"], u.args(settings_version=v))
        assert u.c.contents(tool, d) == f"debug-menu=menu+settings@v{v}" and tool.settings_version(d) == v, v
        new_songs = u.c.get(d, tool.NEW_SONGS_CAVE, len(tool.NEW_SONGS))
        assert new_songs == (tool.NEW_SONGS if v in (11, 12) else bytes(len(tool.NEW_SONGS))), v
        assert (u.c.get(d, tool.SONGS_CAVE, len(tool.SONGS)) == tool.SONGS) == (v in tool.SETTINGS_SOUNDTRACK), v
    s = {a: n for a, _, n in tool.SETTINGS[12]}
    assert s[tool.SETTINGS_V5_CAVE][:tool.MUSIC_LOAD_AT] == tool.SETTINGS_V8_CODE[:tool.MUSIC_LOAD_AT]
    diff = [i for i in range(0, 684, 4) if s[tool.SETTINGS_V5_CAVE][i:i + 4] != tool.SETTINGS_V8_CODE[i:i + 4]]
    assert diff == [tool.MUSIC_LOAD_AT, tool.MUSIC_FILL_AT], [hex(i) for i in diff]   # two words differ
    assert len(tool.SOUNDTRACK_LABEL) == 32 and tool.SOUNDTRACK_LABEL.startswith(b"PRR|Old soundtrack:")
    for a in (tool.MUSIC_CAVE, tool.SONGS_CAVE, tool.NEW_SONGS_CAVE):   # no other settings revision writes there
        assert all(a not in {x for x, _, _ in tool.SETTINGS[v]} for v in range(4, 9)), hex(a)
    u.c.patch(tool, d, ["menu", "settings"], u.args(), restore=True)
    assert u.c.contents(tool, d) == "" and tool.settings_version(d) == 0


def run_gate(omp_state=None, mode_obj=0, race_mode=0, event_id=None, stream_type=None):
    """Run menu v2's gate (unicorn) on a fake OMP and game object; returns w8."""
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X8, UC_ARM64_REG_LR, UC_ARM64_REG_PC
    import struct
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    ret, omp, game, ev, sobj, stream = 0x40000, 0x50000, 0x100000, 0x60000, 0x70000, 0x78000
    mu.mem_map(tool.MENU_GATE_CAVE & ~0xFFF, 0x1000)
    mu.mem_map(0x103250000, 0x3000)                   # OMP_PTR 0x103250cf0, GAME_PTR 0x103251e60
    for a in (ret, omp, ev, sobj, stream):
        mu.mem_map(a, 0x8000)
    mu.mem_map(game, 0x20000)
    mu.mem_write(tool.MENU_GATE_CAVE, tool.MENU_GATE)
    if omp_state is not None:
        mu.mem_write(0x103250CF0, struct.pack("<Q", omp))
        mu.mem_write(omp + 0x4CC, struct.pack("<I", omp_state))
    mu.mem_write(0x103251E60, struct.pack("<Q", game))
    mu.mem_write(game + 0x10070, struct.pack("<Q", mode_obj))
    mu.mem_write(game + 0xFF58, struct.pack("<I", race_mode))
    if event_id is not None:
        mu.mem_write(game + 0x10680, struct.pack("<Q", ev))
        mu.mem_write(ev, struct.pack("<I", event_id))
        if stream_type is not None:
            mu.mem_write(ev + 0x130, struct.pack("<Q", sobj))
            mu.mem_write(sobj + 0x108, struct.pack("<Q", stream))
            mu.mem_write(stream + 0x30, struct.pack("<I", stream_type))
    mu.reg_write(UC_ARM64_REG_LR, ret)
    mu.reg_write(UC_ARM64_REG_X8, 0x55)
    mu.hook_add(UC_HOOK_CODE, lambda uc, addr, size, ud: uc.emu_stop() if addr == ret else None)
    mu.emu_start(tool.MENU_GATE_CAVE, 0, count=200)
    assert mu.reg_read(UC_ARM64_REG_PC) == ret
    return mu.reg_read(UC_ARM64_REG_X8) & 0xFFFFFFFF


def gate_test():
    """part menu v2 (= Android menu v2, #635): no menu in OMP, online, LTS and Time Trial races."""
    v2 = {a: (o, n) for a, o, n in tool.MENU[2]}
    w = int.from_bytes(v2[0x10054146C][1], "little")
    assert w >> 26 == 0x25 and 0x10054146C + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == tool.MENU_GATE_CAVE
    assert [a for a, _o, _n in tool.MENU[1]] == [a for a, _o, _n in tool.MENU[2]][:4]
    assert tool.SETTINGS_V5_CAVE + 684 <= tool.MENU_GATE_CAVE
    assert run_gate() == 1, "menus (no game object mode)"
    assert run_gate(omp_state=2) == 1 and run_gate(omp_state=9) == 1
    for st in range(3, 9):
        assert run_gate(omp_state=st) == 0, st
    assert run_gate(mode_obj=1, race_mode=1, event_id=100) == 1, "career race, no stream"
    assert run_gate(mode_obj=1, race_mode=1, event_id=100, stream_type=3) == 1, "career race"
    assert run_gate(mode_obj=1, race_mode=24) == 0, "online"
    assert run_gate(mode_obj=1, race_mode=18, event_id=100) == 0, "Time Trial"
    assert run_gate(mode_obj=1, race_mode=18, event_id=18130) == 1, "the Race Selector's TT"
    assert run_gate(mode_obj=1, race_mode=1, event_id=100, stream_type=7) == 0, "LTS"
    assert run_gate(mode_obj=0, race_mode=24) == 1, "no race running"


def noplayerai_test():
    """part noplayerai (v1.9, = Android's, #635): the Player AI call operator returns at once.
    On i00 (RR3_IOS_I00 = the executable) the vtable's slot 6 is that function, the panel
    builds the button with it, and unicorn runs it to its first `ret`."""
    import struct
    exe = os.environ.get("RR3_IOS_I00")
    if not exe:
        print("  noplayerai: RR3_IOS_I00 not set, i00 checks skipped")
        return
    d = bytearray(open(exe, "rb").read())
    assert u.c.get(d, 0x1007DFACC, 4) == bytes.fromhex("ff4301d1")
    assert struct.unpack_from("<Q", d, u.c.off(0x102BDFAF0) + 6 * 8)[0] == 0x1007DFACC, "vtable slot 6"
    assert d.find(b"Player AI\0") == u.c.off(0x1025D2040)
    for at, word in ((0x1007DFADC, 0x528005D3), (0x1007DFAE0, 0x528005C0)):   # mov w19/w0, #0x2e (#46)
        assert struct.unpack_from("<I", d, u.c.off(at))[0] == word, hex(at)
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP
    u.c.patch(tool, d, ["noplayerai"], u.args())
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0x1007DF000, 0x2000)
    mu.mem_write(0x1007DF000, bytes(d[u.c.off(0x1007DF000):u.c.off(0x1007E1000)]))
    mu.mem_map(0x70000, 0x10000)
    mu.reg_write(UC_ARM64_REG_SP, 0x78000)
    mu.reg_write(UC_ARM64_REG_LR, 0x70000)
    hit = []
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, ud: hit.append(a) or (uc.emu_stop() if a == 0x70000 else None))
    mu.emu_start(0x1007DFACC, 0, count=10)
    assert hit == [0x1007DFACC, 0x70000] and mu.reg_read(UC_ARM64_REG_SP) == 0x78000


def trim_v18_test():
    """trim v18 / v19 (v1.14, = Android trim v14, #1473, #1591): Car > ALL ONE CAR and
    Car > RANDOM OPPONENT CARS for the AI bench."""
    import re
    import rr3_ios_graphics as gfx
    # the list: Android's current (v14) list byte for byte; v16's + the two prefixes
    android = open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools", "asm",
                                "rr3_debug_menu_filter.s")).read()
    labels = re.findall(r'\.asciz "([^"]*)"', android.split("prefixes:")[1])
    assert tool.TRIM_LIST_V18 == b"".join(x.encode() + b"\0" for x in labels) + b"\0"
    assert tool.TRIM_LIST_V18.replace(tool.BENCH, b"") == tool.TRIM_LIST_V10
    assert tool.TRIM_LIST_CAVE_V12 + len(tool.TRIM_LIST_V18) == 0x102B4F730
    # sites: v16's / v17's, with the list as two sites (775 + 41 bytes)
    for old, new in ((16, 18), (17, 19)):
        o, n = ({a: (x, y) for a, x, y in tool.TRIM[v]} for v in (old, new))
        assert set(n) - set(o) == {tool.TRIM_LIST_CAVE_V12 + 775}
        for a in o:
            if a != tool.TRIM_LIST_CAVE_V12:
                assert o[a] == n[a], hex(a)
        assert n[tool.TRIM_LIST_CAVE_V12][1] + n[tool.TRIM_LIST_CAVE_V12 + 775][1] == tool.TRIM_LIST_V18
    # the filter (v16's code, unchanged) with each list: the bench entries kept only by v18's
    bench = ("Car|ALL ONE CAR", "Car|RANDOM OPPONENT CARS: ", "Car|RANDOM OPPONENT CARS: YES")
    kept = ("Car|Load all LODs: ", "Car|Damage Car", "Party Play|Race", "Championships|Season 3|Round 2|Add VP")
    hidden = ("Car|Own All Cars", "Car|ALL ONE", "Car|RANDOM OPPONENT", "Time Trials|Time Penalty|Allow Time Penalty")
    for lab in bench:
        assert run_filter(lab, filt=tool.TRIM_FILTER_V16, plist=tool.TRIM_LIST_V18,
                          list_at=tool.TRIM_LIST_CAVE_V12) == ("keep", 0x1A0), lab
        assert run_filter(lab, 41, tool.TRIM_FILTER_V16, tool.TRIM_LIST_V10,
                          list_at=tool.TRIM_LIST_CAVE_V12) == ("skip", 41, 42), lab
    for lab in kept:
        assert run_filter(lab, filt=tool.TRIM_FILTER_V16, plist=tool.TRIM_LIST_V18,
                          list_at=tool.TRIM_LIST_CAVE_V12) == ("keep", 0x1A0), lab
    for lab in hidden:
        assert run_filter(lab, 41, tool.TRIM_FILTER_V16, tool.TRIM_LIST_V18,
                          list_at=tool.TRIM_LIST_CAVE_V12) == ("skip", 41, 42), lab
    # switching v16 <-> v18 <-> v19, graphics with v19, problems, restore
    d = u.c.fake([tool, gfx])
    orig = bytes(d)
    for v in (18, 16, 18, 17, 18):
        u.c.patch(tool, d, ["trim"], u.args(trim_version=v))
        assert tool.trim_version(d) == v and u.c.contents(tool, d) == f"debug-menu=trim@v{v}", v
        tail = u.c.get(d, tool.TRIM_LIST_CAVE_V12 + 775, 41)
        assert tail == (tool.TRIM_LIST_V18[775:] if v == 18 else bytes(41)), v
    assert tool.problems(d) and "v18" in tool.problems(d)[0]                  # Add VP still needs vp-listener
    u.refuses(lambda: u.c.patch(gfx, d, ["graphics"], u.args()), "graphics over trim v18")
    u.c.patch(tool, d, ["settings", "trim"], u.args(settings_version=12, trim_version=19))
    u.c.patch(gfx, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=settings@v12+trim@v19" and u.c.contents(gfx, d) == "graphics@v2"
    u.c.patch(gfx, d, ["graphics"], u.args(), restore=True)
    u.c.patch(tool, d, ["settings", "trim"], u.args(), restore=True)
    assert bytes(d) == orig, "restore"
    print("  trim v18/v19: Android v14's list (ALL ONE CAR, RANDOM OPPONENT CARS) kept by v16's filter; "
          "v16 <-> v18 <-> v19, graphics with v19, restore")


def run_values(index, one=0, rnd=0):
    """The patched refresh word 0x1002ec9a8 and the values code (unicorn), entry `index`,
    game+0x16181 = one, +0x16182 = rnd. Returns ("set", text) at the refresh's set-text
    0x1002ec840, or ("next", flags) at 0x1002ec9ac (NZCV of the replaced cmp)."""
    import struct
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X1, UC_ARM64_REG_X25, UC_ARM64_REG_X22, UC_ARM64_REG_NZCV
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    game = 0x20000000
    for page in (0x1002EC000, tool.VALUES_CAVE & ~0xFFF, 0x103250000, game, game + 0x16000):
        mu.mem_map(page, 0x1000)
    hook, (cave, _o, code) = [n for a, _o, n in tool.VALUES_SITES if a == tool.VALUES_HOOK][0], tool.VALUES_SITES[1]
    mu.mem_write(tool.VALUES_HOOK, hook)
    mu.mem_write(cave, code)
    mu.mem_write(0x103250E48, struct.pack("<Q", game))
    mu.mem_write(game + 0x16181, bytes([one, rnd]))
    mu.reg_write(UC_ARM64_REG_X25, index)
    mu.reg_write(UC_ARM64_REG_X22, 0x2222)
    got = []

    def stop(mu, pc, size, _):
        if pc == 0x1002EC840:
            p = mu.reg_read(UC_ARM64_REG_X1)
            got.append(("set", bytes(mu.mem_read(p, 32)).split(b"\0")[0].decode()))
            mu.emu_stop()
        elif pc == tool.VALUES_HOOK + 4:
            got.append(("next", mu.reg_read(UC_ARM64_REG_NZCV) >> 28))
            mu.emu_stop()
    mu.hook_add(UC_HOOK_CODE, stop)
    mu.emu_start(tool.VALUES_HOOK, 0, count=40)
    assert len(got) == 1 and mu.reg_read(UC_ARM64_REG_X22) == 0x2222 and mu.reg_read(UC_ARM64_REG_X25) == index
    return got[0]


def trim_v20_test():
    """trim v20 / v21 (v1.15, = Android trim v15, #1473, #1591): the bench entries readable."""
    import rr3_ios_graphics as gfx
    for old, new in ((18, 20), (19, 21)):
        o, n = ({a: (x, y) for a, x, y in tool.TRIM[v]} for v in (old, new))
        assert set(n) - set(o) == {tool.VALUES_HOOK, tool.VALUES_CAVE} and all(o[a] == n[a] for a in o)
    # the code: what the asm builds (when the LLVM tools are installed)
    import shutil
    import subprocess
    import tempfile
    if all(shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")):
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "asm", "rr3_ios_debug_menu_values.s")
        with tempfile.TemporaryDirectory() as t:
            o, e, b = (os.path.join(t, x) for x in ("v.o", "v.elf", "v.bin"))
            subprocess.run(["llvm-mc", "-triple=aarch64", "-filetype=obj", src, "-o", o], check=True)
            subprocess.run(["ld.lld", f"-Ttext={tool.VALUES_CAVE:#x}", "--defsym=GAME_PTR=0x103250e48",
                            "--defsym=REFRESH_NEXT=0x1002ec9ac", "--defsym=REFRESH_SET=0x1002ec840",
                            "-e", "menu_values", "-o", e, o], check=True)
            subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", e, b], check=True)
            assert open(b, "rb").read() == tool.VALUES_CODE, "asm build differs"
    # entries 58 / 59 get their value text; every other entry runs `cmp w25, #0x2b` and goes on
    assert run_values(58) == ("set", "One Car: OFF") and run_values(58, one=1) == ("set", "One Car: ON")
    assert run_values(58, rnd=1) == ("set", "One Car: OFF")
    assert run_values(59) == ("set", "Random Opp: OFF") and run_values(59, rnd=1) == ("set", "Random Opp: ON")
    assert run_values(59, one=1) == ("set", "Random Opp: OFF")
    for index, flags in ((0x2B, 0b0110), (0x2A, 0b1000), (0x55, 0b0010), (57, 0b0010), (60, 0b0010), (0, 0b1000)):
        assert run_values(index) == ("next", flags), (index, run_values(index))
    # switching, graphics with v21, restore
    d = u.c.fake([tool, gfx])
    orig = bytes(d)
    for v in (20, 18, 20, 16, 20):
        u.c.patch(tool, d, ["trim"], u.args(trim_version=v))
        assert tool.trim_version(d) == v and u.c.contents(tool, d) == f"debug-menu=trim@v{v}", v
        assert (u.c.get(d, tool.VALUES_CAVE, 136) == tool.VALUES_CODE) == (v == 20), v
    u.c.patch(tool, d, ["settings", "trim"], u.args(settings_version=12, trim_version=21))
    u.c.patch(gfx, d, ["graphics"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=settings@v12+trim@v21" and u.c.contents(gfx, d) == "graphics@v2"
    u.c.patch(gfx, d, ["graphics"], u.args(), restore=True)
    u.c.patch(tool, d, ["settings", "trim"], u.args(), restore=True)
    assert bytes(d) == orig, "restore"
    print("  trim v20/v21: entries 58 / 59 read One Car / Random Opp: ON/OFF, other entries as before; "
          "v18 <-> v20 <-> v21, graphics with v21, restore")


def main():
    u.round_trip(tool, u.args(), "debug-menu=menu@v2+race+settings@v11+nosales+noskillcalc+modes+trim@v20"
                                 "+nophysfix+nowin+noplayerai")
    assert "trim" not in tool.DEFAULT_PARTS, "trim only when asked for (as Android --limited)"
    trim_test()
    gate_test()
    settings_test()
    # v1.2: modes' clamp cave sits between wtt@v1's cave and wtt@v2's (wtt v1.1), inside the gap;
    # its hook calls it, and it ends in a b to _fclose
    import rr3_ios_wtt as wtt
    assert wtt.CAVE_V1 + wtt.CAVE_V1_LEN <= tool.MODES_CAVE and tool.MODES_CAVE + 20 <= wtt.CAVE_V2
    assert wtt.CAVE_V2 + wtt.CAVE_V2_LEN <= 0x102342000
    ms = {a: n for a, _o, n in tool.PARTS["modes"].sites}
    def tgt(at, word):
        w = int.from_bytes(word, "little")
        off = w & 0x3FFFFFF
        return at + ((off - (1 << 26)) if off & (1 << 25) else off) * 4
    assert tgt(0x100A5FC78, ms[0x100A5FC78]) == tool.MODES_CAVE
    assert tgt(tool.MODES_CAVE + 16, ms[tool.MODES_CAVE][16:20]) == 0x102271778
    # the new inverse table is the inverse of the new mode table (first index of each mode in 29 rows)
    import struct
    old_head = [16, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    new_fwd = old_head + list(struct.unpack("<19i", ms[0x1023BF470]))
    inv = list(struct.unpack("<31i", ms[0x1023BF5F8]))
    for m in range(31):
        want = new_fwd[:29].index(m) if m in new_fwd[:29] else -1
        assert inv[m] == want, (m, inv[m], want)
    assert inv[11] == inv[12] == -1
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["menu", "race", "settings"], u.args(settings_version=4, menu_version=1))
    assert u.c.contents(tool, d) == "debug-menu=menu+race+settings", "i04's entry unchanged"
    u.foreign(tool)
    d = u.c.fake([tool])
    u.c.patch(tool, d, ["race"], u.args())
    assert u.c.contents(tool, d) == "debug-menu=race"
    for part, at, old in (("nophysfix", 0x1007E01E8, "685301f0"), ("nowin", 0x1007DF44C, "f44fbea9"),
                          ("noplayerai", 0x1007DFACC, "ff4301d1")):
        assert tool.PARTS[part].sites == [(at, bytes.fromhex(old), bytes.fromhex("c0035fd6"))]
    assert "noplayerai" in tool.DEFAULT_PARTS, "every build, as Android"
    noplayerai_test()
    print("rr3_ios_debug_menu_test: OK")


if __name__ == "__main__":
    main()
