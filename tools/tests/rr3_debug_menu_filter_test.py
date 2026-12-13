#!/usr/bin/env python3
"""Runs the limited debug menu's filter (tools/rr3_debug_menu.py part `trim`,
code tools/asm/rr3_debug_menu_filter.s) in an arm64 emulator (unicorn:
`python3 -m pip install unicorn`) on the develified lib patched with
`--limited`, and checks which labels get a button.
- The filter runs from AddCheat's first instruction (0xe266d8). A kept label
  runs the replaced `str d12, [sp, #-0x90]!` and goes on to 0xe266dc; any
  other label returns at once with the menu's next index (menu+0x4e8) and
  that counter one higher, so every index stays the same as in the full
  menu.
- Labels are libc++ std::strings, short (in place) and long (pointer).
- v15 (default, issue #1473) is v14 with both bench entries readable: the
  menu refresh's path at 0xe330ec branches to new code (0xfeeb0c), run in
  an emulator for entries 58, 59 and others with the game's bytes
  +0x16ea1 / +0x16ea2 at 0 and 1: 58 and 59 reach the refresh's set-text
  (0xe32f20) with "One Car: ON/OFF" / "Random Opp: ON/OFF", every other
  entry goes on at 0xe330f0 with the replaced `cmp w22, #0x2b`'s flags.
  Filter, labels and the rest as v14; v14 leaves both sites develified.
- v14 (`--trim-version 14`, issue #1473) is v13 plus Car > ALL ONE CAR and Car >
  RANDOM OPPONENT CARS (the AI bench's switches, entries 58 and 59; the
  label of 59 ends ": YES" / ": NO"); near misses stay hidden. Every other
  site is v13's.
- v13 (`--trim-version 13`, issue #1139) is v12 plus Career > Super Group > ... >
  Reset Events: the pairs keep labels starting "Career|Super Group: " and
  ending "|Reset Events" (its Unlock / Set Active / ... rows, Early Access
  and near misses stay hidden). EA's three Set Progress callbacks (Super
  Group 0xe3ff38, Early Access 0xe40548, WTT / TTC / LTS rows 0xe503a8)
  run in an emulator to their tail call of 0xa6e548: progress 0 whatever
  the slider in v13 (the slider x 100 in v12), the stream id unchanged;
  their shared label 0x3cbaf4 reads "Reset Events" (v13) or "Set
  Progress".
- v12 (`--trim-version 12`, issue #648) is v11 with the entry's label also reading
  1,000 (0xa81ba0, the label's own `bl 0xe3b40c` -> `mov w0, #1000`): the
  label builder runs in an emulator from 0xa81b88 to the number "Add VP:
  [0:n]" shows (1000 in v12, the slider amount in v11 and v10).
- v11 (`--trim-version 11`, issue #648) is v10 with Add VP's handler adding exactly
  1,000 VP per tap: 0xa81a98 `bl 0xe3b40c` (round(slider x 10,000)) ->
  `mov w0, #1000`; the handler runs in an emulator from 0xa81a8c to its
  call of the add-VP routine 0x9b4848 (amount 1000, type 1 in v11; the
  slider value in v10). Every other version leaves the word develified.
- v10 (`--trim-version 10`, issue #648) is v9 plus Championships > Season > Round >
  Add VP only: the filter's second list of (prefix, suffix) pairs keeps
  labels starting "Championships|Season " and ending "|Add VP" (Current VP,
  Placeholder and near misses stay hidden; v9 hides them all). The
  SetupChampionshipCheats call 0xe27850 runs again. The pair check sits in
  its own slice 0xfed600..0xfed700, develified in every other version.
- v9 (`--trim-version 9`, issue #717) is v8 plus "Character|Wallet|" (the whole
  Wallet submenu: one per wallet with Earn Capped / Earn Bonus / Spend /
  Reset Daily Earn / Use M$ popup, and Clear All). Same slice as v8.
- v8 (`--trim-version 8`, issue #690; the list ticked in #683) is v7 without Time
  Trials > Time Penalty ("Time Trials|" becomes the full labels of 53-56
  and "Time Trials|WTT|", "|TTC|", "|Spectating|"), plus "LTS|", "Car
  Market|" (its setup call 0xe27838 runs again; "Car Market By Version|"
  stays hidden), Quests 48, Car 60, 61, 68, 72, 76, 77 and Customisation
  239, 240, 242, 243, 245. Its filter has its own slice 0xfecc00..0xfed000
  (the hook branches there); v2-v7's stays develified.
- v7 (`--trim-version 7`, issue #590) is v6 plus the full labels "Character|Clear
  money & gold" (entry 27) and "Car|Toggle VIP" (75), and "Time Trials|"
  instead of "Time Trials|WTT|" (the whole Time Trials menu: TTC, Force
  Season / Version Reset, Clear Formula E Signup, EnableLiveDON, WTT).
- v6 (`--trim-version 6`, issue #215) is v5 plus the full label "Character|Give driver
  levels" (entry 22) and minus three Car labels: Remove Upgrades From All
  Cars (68), Remove Car (72), Remove All Cars (73). Car keeps Damage,
  Degrade, Repair Car and Remove Upgrades From Car.
- v5 (`--trim-version 5`, issue #215) is v4 plus the prefixes "Party Play|" (the ten
  static Party Play entries) and "PRR|" (our own category; no such label
  yet, so the test uses made-up ones).
- v4 (`--trim-version 4`, issue #318) is v3 with the labels "Character|Unlock
  Everything" / "Unlock Next Series" renamed in .rodata to
  "Character|Unlock|Everything" / "|Next Series" (a submenu) and one prefix
  "Character|Unlock|" for both; the test reads the renamed labels back.
- v3 (`--trim-version 3`, issue #215) keeps "AI|", four full Character labels,
  "Debug Race Selector", "Web Browser|PRR", "Time|", "Time Trials|WTT|"
  and seven "Car|..." labels; v2 (`--trim-version 2`, issue #225) keeps
  all of "Character|" and eight Car labels (Toggle VIP too); v1
  (`--trim-version 1`) keeps "AI|", "Character|" and Debug Race Selector.
- v2 and v3 run the Time (0xe27878) and Time Trials (0xe278b0) setup calls again;
  every other skipped call stays nop.
- `--parts trim` on a v6 or v7 lib (settings v5 or later) gives the v8 lib:
  settings v5+ code at 0xe2f40c is left alone.
Labels are the real ones from the develified lib's .rodata.
It does not show how the menu looks; only a test in game does.

Usage: python3 tools/tests/rr3_debug_menu_filter_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_debug_menu as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

LIB = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
ADD_CHEAT, RESUME = 0xE266D8, 0xE266DC
NOP = 0xD503201F

# Every label of the categories the filter decides on (develified .rodata,
# static labels as read by tools/rr3_debug_menu_entries.py), and a few others.
CAR_KEPT = ["Car|Damage Car", "Car|Degrade Car", "Car|Repair Car",
            "Car|Remove Upgrades From All Cars", "Car|Remove Upgrades From Car",
            "Car|Remove Car", "Car|Remove All Cars"]
VIP = ["Car|Toggle VIP"]                          # kept by v2 only
CHAR_KEPT = ["Character|Unlock Everything", "Character|Unlock Next Series", "Character|Save game",
             "Character|Validate user data"]
CHAR_HIDDEN = ["Character|Unlock + Own Everything", "Character|Own All Cars", "Character|Lock All Streams",
               "Character|Unlock All Tracks", "Character|Give XP ", "Character|Give driver levels ",
               "Character|Almost level ", "Character|Spend Money & Wrenches", "Character|Give money: ",
               "Character|Give gold: ", "Character|Clear money & gold", "Character|Clear local save",
               "Character|Graceful Resume", "Character|Gradual Resume",
               "Character|Simulate failed VIP purchase", "Character|Toggle Mtx Purchase Made",
               "Character|Check for update", "Character|View Server Popups",
               "Character|Export Save Size Breakdown", "Character|Early Access|Reset",
               "Character|Early Access|Enable", "Character|Early Access|Disable",
               # run time (Setup*Cheats), as templates
               "Character|Wallet|[0]|[1]", "Character|Wallet|[0]", "Character|Clear purchased packs",
               "Character|Early Access|Streams: [0] (id : [1])|", "Character|Unlock", "Character|Save"]
assert len(CHAR_KEPT) + len(CHAR_HIDDEN) - 6 == 26
CHAR_KEPT4 = ["Character|Unlock|Everything", "Character|Unlock|Next Series", "Character|Save game",
              "Character|Validate user data"]
CAR_HIDDEN = ["Car|ALL ONE CAR", "Car|ALL HIGH LOD", "Car|Load all LODs: YES",
              "Car|RANDOM OPPONENT CARS: NO", "Car|Upgrade all cars", "Car|Set Upgrade %",
              "Car|Disable Damage", "Car|+ Upgrade PR Weight: 1.0", "Car|- Upgrade PR Weight: 1.0",
              "Car|Lend Car", "Car|Show damage data postrace", "Car|Return All Cars",
              "Car|Set Rental Time Remaining", "Car|Play Animation"]
TIME = ["Time|Override Server Time: YES", "Time|Force Unreliable:", "Time|Add Days", "Time|Add Hours",
        "Time|Add Minutes", "Time|Add Seconds", "Time|Remove Days", "Time|Remove Hours",
        "Time|Remove Minutes", "Time|Remove Seconds", "Time|Reset"]
BASE = ["AI|AI Skill: None", "AI|Set skill (50)", "Debug Race Selector: ON"]
V2_ON = ["Web Browser|PRR Website\nFriends, Login", "Time Trials|WTT|Series 12|Set Active",
         "Time Trials|WTT|"] + TIME + CAR_KEPT    # v2 and v3
HIDDEN = ["Web Browser|F1 Signup\nExternal Browser", "Web Browser|F1 Signup\nInternal Browser",
          "Time Trials|TTC|", "Time Trials|Force Season Reset", "Time Trials|Force Version Reset",
          "Time Trials|Clear Formula E Signup", "Time Trials|EnableLiveDON", "Time Trials|",
          "Cloudcell|Reset", "System|Test Crash", "Career|Tutorial|Placeholder", "Car|", "Car",
          "Time", "TimeX|", "Tim", "", "ai|", "Character", "Web Browser|PR",
          "Time Trials|WTT", "Car|Remove", "Car|Damage", "Car|Toggle"] + CAR_HIDDEN
assert len(CAR_KEPT) + len(VIP) + len(CAR_HIDDEN) == 22
# v5: the ten static Party Play labels (entries 256-265) and our own category
PARTY = ["Party Play|Force 1 Player", "Party Play|Force 2 Players", "Party Play|Force 3 Players",
         "Party Play|Force 4 Players", "Party Play|Force Zero Players", "Party Play|Force Num Players",
         "Party Play|Force Max Players", "Party Play|Force AI Drivers", "Party Play|Enable AI Opponents: ",
         "Party Play|AI Opponent Count: "]
OURS = ["PRR|Offline mode: OFF", "PRR|Asset downloads: ON", "PRR|"]
V5_HIDDEN = ["Party Play", "Party Play ", "Party|", "PRR", "PRR Website", "PR|", "prr|", "Web Browser|PR"]
# v6: entry 22 kept (its static label has a trailing space), three Car labels hidden
GIVE_LEVELS = ["Character|Give driver levels ", "Character|Give driver levels"]
CAR_GONE6 = ["Car|Remove Upgrades From All Cars", "Car|Remove Car", "Car|Remove All Cars"]
V6_ON = [x for x in V2_ON if x not in CAR_GONE6]
V6_HIDDEN = ["Character|Give driver level", "Character|Give driver", "Character|Give XP ",
             "Car|Remove Upgrades From", "Car|Remove Upgrades From A"]
CHAR_HIDDEN6 = [x for x in CHAR_HIDDEN if x not in GIVE_LEVELS]
CHAR = CHAR_KEPT + CHAR_HIDDEN
# v7: entry 27, Toggle VIP and the whole Time Trials menu kept
CLEAR_MONEY = ["Character|Clear money & gold"]
TT_ALL = ["Time Trials|TTC|", "Time Trials|Force Season Reset", "Time Trials|Force Version Reset",
          "Time Trials|Clear Formula E Signup", "Time Trials|EnableLiveDON", "Time Trials|",
          "Time Trials|WTT"]
assert all(x in HIDDEN for x in TT_ALL)
HIDDEN7 = [x for x in HIDDEN if x not in TT_ALL]
CHAR_HIDDEN7 = [x for x in CHAR_HIDDEN6 if x not in CLEAR_MONEY]
# v7 and v8: the run-time Spectating / Time Penalty labels (0xe2d3b8, #683)
SPECT = ["Time Trials|Spectating|Allow Ghost Spectating", "Time Trials|Spectating|Ghost Spectating intro banim",
         "Time Trials|Spectating|Allow Full Customisations"]
PENALTY = ["Time Trials|Time Penalty|Allow Time Penalty", "Time Trials|Time Penalty|Force Time Penalty everywhere"]
# v8: Time Penalty hidden, the whole Car Market kept (per-car labels are made up: group, car, action)
CAR_MARKET = ["Car Market|New This Update|View All", "Car Market|Supercars|Ferrari 488 GTB|Ownership",
              "Car Market|New This Update|BMW M4 GT3 2021|Unlock", "Car Market|Hypercars|Koenigsegg Jesko|Set Upgrades"]
CM_HIDDEN = ["Car Market By Version|14.0.0|Porsche 911 GT3 RS|View Stats", "Car Market", "Car Marke|", "Car|Market",
             "Car market|New This Update|View All"]
TT8 = [x for x in TT_ALL if x not in ("Time Trials|", "Time Trials|WTT")] + SPECT + ["Time Trials|WTT|Series 12|Set Active",
                                                                                   "Time Trials|TTC|"]
TT8_HIDDEN = ["Time Trials|", "Time Trials|WTT"] + PENALTY + ["Time Trials|T", "Time Trials|Ti", "Time Trials|Time",
                                                             "Time Trials|Spectating", "Time Trials|Force"]
# v8, the rest of the list ticked in #683: LTS, Quests 48, six Car and five Customisation entries
LTS8 = ["LTS|Default Schedule", "LTS|Reload Ui Descriptions", "LTS|Community|1745 - 2026-11-17|Set Active",
        "LTS|Community|Disable Rewards Sync: 0", "LTS|Community|Download ALL", "LTS|"]
CAR8_ON = ["Car|ALL HIGH LOD", "Car|Load all LODs: YES", "Car|Remove Upgrades From All Cars", "Car|Remove Car",
           "Car|Lend Car", "Car|Return All Cars"]
CUST8 = ["Customisation|Unlock All", "Customisation|Lock All", "Customisation|Enable Tyres",
         "Customisation|Enable Ride Height", "Customisation|Enable Profiles"]
OTHER8_HIDDEN = ["LTS", "LTS Community|", "Quests|Reload", "Quests|Q1|Stage 1", "Metagame Debugging|Reload jobs data",
                 "Car|Remove All Cars", "Car|ALL ONE CAR", "Car|Load all LOD", "Car|Lend",
                 "Customisation|Enable Interface", "Customisation|Enable ", "Customisation|Unlock",
                 "Customisation|Add Decals All Cars", "Customisation|Force Upload"]
HIDDEN8 = [x for x in HIDDEN7 if x not in CAR8_ON]
# v9: the whole Wallet (run-time labels; the wallet names are made up)
WALLET = ["Character|Wallet|[0]|[1]", "Character|Wallet|[0]", "Character|Wallet|R$|Earn Capped",
          "Character|Wallet|Gold|Earn Bonus", "Character|Wallet|Gold|Spend", "Character|Wallet|Clear All"]
WALLET_HIDDEN = ["Character|Wallet", "Character|Walle|", "Character|wallet|Gold|Spend", "Character Wallet|Clear All"]
# v10: Championships > Season > Round > Add VP only (run-time labels from the template
# "Championships|Season [0]|Round [1]|Add VP"; all are long strings, 28+ characters)
ADD_VP = ["Championships|Season [0]|Round [1]|Add VP", "Championships|Season 1|Round 2|Add VP",
          "Championships|Season 12|Round 10|Add VP", "Championships|Season |Add VP"]
VP_HIDDEN = ["Championships|Season [0]|Round [1]|Current VP", "Championships|Season 1|Round 2|Current VP",
             "Championships|Placeholder", "Championships|[0]|[1]", "Championships|Career|Season 1|Add VP",
             "Championships|Season 1|Round 2|Add V", "Championships|Season 1|Round 2|Add VPs",
             "Championships|Season 1|Round 2|add VP", "Championships|Season", "Championships|Season 1",
             "Championships|", "Championships", "|Add VP", "Add VP", "Season 1|Round 2|Add VP",
             "championships|Season 1|Round 2|Add VP", "Championships|Season1|Round 2|Add VP"]
V7_HIDDEN = ["Time Trials", "Time Trial|", "Time trials|", "Character|Clear money", "Character|Clear money & gol",
             "Character|Clear local save", "Car|Toggle VI", "Car|Toggle"]


def build(version):
    out = os.path.join(tempfile.mkdtemp(), "lib.so")
    # settings v5 and later (the default) uses trim v1's slice: trim v1 goes with settings v4
    extra = ["--settings-version", "4"] if version == 1 else []
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_debug_menu.py"), "patch", LIB, out,
                        "--limited", "--trim-version", str(version)] + extra, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    d = open(out, "rb").read()
    assert T.trim_version(d) == version
    return d


def emulator(d):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    end = 0x1E1A000                               # .rodata .. .text (VMA == file offset)
    mu.mem_map(0, end)
    mu.mem_write(0, d[:end])
    mu.mem_map(0x70000000, 0x10000)               # stack, menu, strings
    return mu


STK, MENU, TEXT, STR = 0x70008000, 0x70009000, 0x7000A000, 0x7000B000


def add(mu, label, long):
    """Runs AddCheat's start; returns 'kept' or the index it returned."""
    b = label.encode()
    if long:
        mu.mem_write(TEXT, b + b"\0")
        mu.mem_write(STR, struct.pack("<QQQ", (len(b) + 16) | 1, len(b), TEXT))
    else:
        assert len(b) < 23
        mu.mem_write(STR, bytes([len(b) << 1]) + b + b"\0" * (23 - len(b)))
    mu.mem_write(MENU + 0x4E8, struct.pack("<I", 41))
    mu.reg_write(R.UC_ARM64_REG_X0, MENU)
    mu.reg_write(R.UC_ARM64_REG_X1, STR)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.reg_write(R.UC_ARM64_REG_D12, 0x1122334455667788)
    mu.reg_write(R.UC_ARM64_REG_X30, 0xDEAD0)     # a return address; run one instruction at a time
    pc = ADD_CHEAT
    for _ in range(20000):                        # v8: a longer list (214 words)
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
        if pc in (RESUME, 0xDEAD0):
            break
    count = struct.unpack("<I", mu.mem_read(MENU + 0x4E8, 4))[0]
    if pc == RESUME:
        assert count == 41 and mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x90
        assert struct.unpack("<Q", mu.mem_read(STK - 0x90, 8))[0] == 0x1122334455667788
        return "kept"
    assert pc == 0xDEAD0 and count == 42 and mu.reg_read(R.UC_ARM64_REG_SP) == STK
    return mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF


# v13: Career > Super Group > [group] > [stream] > Reset Events (run-time labels from
# "Career|Super Group: [0]|[1]|[2] (id [3]) [4]|" + the relabelled "Set Progress")
SG_RESET = ["Career|Super Group: Main|Bonus|Porsche Masters (id 507) |Reset Events",
            "Career|Super Group: Main|Main|Tier 1 (id 1) EXCL.|Reset Events",
            "Career|Super Group: |Reset Events"]
SG_HIDDEN = ["Career|Super Group: Main|Main|Tier 1 (id 1) |Unlock", "Career|Super Group: Main|Main|Tier 1 (id 1) |View",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Set Active",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Unlock Tier",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Make Visible",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Set Progress",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Reset Event",
             "Career|Super Group: Main|Main|Tier 1 (id 1) |Reset Events2",
             "Career|Super Group:Main|Reset Events", "Career|Super group: Main|Reset Events",
             "Character|Early Access|Streams: X (id : 3)|Reset Events", "Career|Reset Events",
             "Career|Bypass Locked Series", "Career|Win tapped event", "|Reset Events", "Reset Events"]
V9_KEPT = (BASE + CHAR_KEPT4 + GIVE_LEVELS + CLEAR_MONEY + WALLET + V6_ON + VIP + TT8 + CAR_MARKET + LTS8
           + ["Quests|Reload jobs data"] + CAR8_ON + CUST8 + PARTY + OURS)
V9_HIDDEN = (HIDDEN8 + [x for x in CHAR_HIDDEN7 if x not in WALLET] + CHAR_KEPT[:2] + V5_HIDDEN + V6_HIDDEN
             + V7_HIDDEN + TT8_HIDDEN + CM_HIDDEN + OTHER8_HIDDEN + WALLET_HIDDEN)
# v14: the AI bench's two Car switches (entries 58, 59; static labels, 59 with its value)
BENCH = ["Car|ALL ONE CAR", "Car|RANDOM OPPONENT CARS: NO", "Car|RANDOM OPPONENT CARS: YES"]
BENCH_HIDDEN = ["Car|ALL ONE CA", "Car|ALL ONE", "Car|ALL ", "Car|RANDOM OPPONENT CAR", "Car|RANDOM",
                "Car|ALL one CAR", "Car|Random Opponent Cars: NO", "ALL ONE CAR", "RANDOM OPPONENT CARS: NO"]
for version, kept, hidden in ((15, V9_KEPT + ADD_VP + SG_RESET + BENCH,
                               [x for x in V9_HIDDEN if x not in BENCH] + VP_HIDDEN + SG_HIDDEN + BENCH_HIDDEN),
                              (14, V9_KEPT + ADD_VP + SG_RESET + BENCH,
                               [x for x in V9_HIDDEN if x not in BENCH] + VP_HIDDEN + SG_HIDDEN + BENCH_HIDDEN),
                              (13, V9_KEPT + ADD_VP + SG_RESET, V9_HIDDEN + VP_HIDDEN + SG_HIDDEN + BENCH),
                              (12, V9_KEPT + ADD_VP, V9_HIDDEN + VP_HIDDEN + SG_RESET + SG_HIDDEN),
                              (11, V9_KEPT + ADD_VP, V9_HIDDEN + VP_HIDDEN + SG_RESET),
                              (10, V9_KEPT + ADD_VP, V9_HIDDEN + VP_HIDDEN + SG_RESET),
                              (9, V9_KEPT, V9_HIDDEN + ADD_VP + VP_HIDDEN + SG_RESET),
                              (8, BASE + CHAR_KEPT4 + GIVE_LEVELS + CLEAR_MONEY + V6_ON + VIP + TT8 + CAR_MARKET
                               + LTS8 + ["Quests|Reload jobs data"] + CAR8_ON + CUST8 + PARTY + OURS,
                               HIDDEN8 + CHAR_HIDDEN7 + CHAR_KEPT[:2] + V5_HIDDEN + V6_HIDDEN + V7_HIDDEN
                               + TT8_HIDDEN + CM_HIDDEN + OTHER8_HIDDEN),
                              (7, BASE + CHAR_KEPT4 + GIVE_LEVELS + CLEAR_MONEY + V6_ON + VIP + TT_ALL + SPECT + PENALTY
                               + PARTY + OURS,
                               HIDDEN7 + CHAR_HIDDEN7 + CHAR_KEPT[:2] + V5_HIDDEN + CAR_GONE6 + V6_HIDDEN + V7_HIDDEN
                               + CAR_MARKET + LTS8 + CUST8),
                              (6, BASE + CHAR_KEPT4 + GIVE_LEVELS + V6_ON + PARTY + OURS,
                               HIDDEN + VIP + CHAR_HIDDEN6 + CHAR_KEPT[:2] + V5_HIDDEN + CAR_GONE6 + V6_HIDDEN),
                              (5, BASE + CHAR_KEPT4 + V2_ON + PARTY + OURS,
                               HIDDEN + VIP + CHAR_HIDDEN + CHAR_KEPT[:2] + V5_HIDDEN),
                              (4, BASE + CHAR_KEPT4 + V2_ON, HIDDEN + VIP + CHAR_HIDDEN + CHAR_KEPT[:2] + PARTY + OURS),
                              (3, BASE + CHAR_KEPT + V2_ON, HIDDEN + VIP + CHAR_HIDDEN + PARTY + OURS),
                              (2, BASE + CHAR + V2_ON + VIP, HIDDEN + PARTY + OURS),
                              (1, BASE + CHAR, HIDDEN + V2_ON + VIP + PARTY + OURS)):
    d = build(version)
    mu = emulator(d)
    for long in (False, True):
        for label in kept:
            if not long and len(label) >= 23:
                continue
            assert add(mu, label, long) == "kept", (version, label, long)
        for label in hidden:
            if not long and len(label) >= 23:
                continue
            assert add(mu, label, long) == 41, (version, label, long)
    # v4 and v5 rename the two Unlock labels in place (same length), others leave them
    for at, old in ((0x4738F8, b"Character|Unlock Everything\0"), (0x4631A8, b"Character|Unlock Next Series\0")):
        want = old.replace(b"Unlock ", b"Unlock|") if version >= 4 else old
        assert d[at:at + len(old)] == want, (version, hex(at))
    # the setup calls: v2 runs Time and Time Trials again, the rest stay nop
    for site, bl in T.SKIPPED_CALLS:
        w = struct.unpack_from("<I", d, site)[0]
        run = version >= 2 and site in (T.TRIM10_RUN if version >= 10 else T.TRIM8_RUN if version >= 8
                                        else T.TRIM2_RUN)
        assert w == (bl if run else NOP), (version, hex(site))
    # v2 and later leave SetupSaleCheats' filter place to settings (v5 holds 0xe2f40c..0xe2f478, the rest
    # stays develified), v1 the new slice
    at, words = (0xE2F478, T.FILTER_DEVELIFIED[27:]) if version >= 2 else (T.FILTER2_AT, T.FILTER2_DEVELIFIED)
    assert struct.unpack_from(f"<{len(words)}I", d, at) == words, version
    # v8 has its own slice (0xfecc00..): v2-v7's stays develified in v8, and v1-v7 leave v8's alone
    if version >= 8:
        assert struct.unpack_from("<128I", d, T.FILTER2_AT) == T.FILTER2_DEVELIFIED, version
        assert struct.unpack_from("<I", d, 0xE266D8)[0] == 0x1407194A, version   # b 0xfecc00
        want = T.FILTER14 if version >= 14 else T.FILTER10 if version >= 10 else None
        if want:                                  # v14: two Car prefixes more, same code
            assert struct.unpack_from(f"<{len(want)}I", d, T.FILTER8_AT) == want, version
    else:
        assert struct.unpack_from("<256I", d, T.FILTER8_AT) == T.FILTER8_DEVELIFIED, version
    # v10's pair check has its own slice (0xfed600..0xfed700); every other version leaves it develified
    pairs = struct.unpack_from("<64I", d, T.PAIRS_AT)
    if version >= 13:
        assert pairs == T.PAIRS13 + (0,) * (64 - len(T.PAIRS13)), version
    elif version >= 10:
        assert pairs == T.PAIRS10 + (0,) * (64 - len(T.PAIRS10)), version
    else:
        assert pairs == T.PAIRS_DEVELIFIED, version
    if version >= 2:
        latest_cave = T.SETTINGS[T.SETTINGS_LATEST][0][2]                # the latest settings code at 0xe2f2b4
        assert T.settings_version(d) == T.SETTINGS_LATEST and d[0xE2F40C:0xE2F478] == struct.pack("<27I", *latest_cave[86:])
# `--parts trim` alone on a lib with settings v5 changes only trim: settings v5's code at 0xe2f40c (trim
# v1's old place) stays (the tool used to clear it back to develified, #590); v7 -> v8 also turns the Car
# Market call back on
latest = build(T.TRIM_LATEST)
for old in (6, 7, 8, 9, 10, 11, 12, 13, 14):
    src, out = os.path.join(tempfile.mkdtemp(), "old.so"), os.path.join(tempfile.mkdtemp(), "new.so")
    open(src, "wb").write(build(old))
    r = subprocess.run([sys.executable, os.path.join(HERE, "..", "rr3_debug_menu.py"), "patch", src, out,
                        "--parts", "trim"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert open(out, "rb").read() == latest, f"--parts trim on a v{old} lib is not the v{T.TRIM_LATEST} lib"


def add_vp_amount(d, slider):
    """Run Add VP's handler 0xa81a8c..0xa81aa8 (0xe3b40c, the slider read, is
    the lib's own code); return (w1, w2) at the call of 0x9b4848."""
    mu = emulator(d)
    mu.mem_write(MENU + 0x534, struct.pack("<f", slider))
    mu.reg_write(R.UC_ARM64_REG_X19, MENU)            # x19 = menu (handler's x0+8)
    mu.reg_write(R.UC_ARM64_REG_X20, STR)             # round state (not touched before the call)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.reg_write(R.UC_ARM64_REG_X30, 0xDEAD0)
    pc = 0xA81A8C
    for _ in range(200):
        if pc == 0xA81AA8:
            return mu.reg_read(R.UC_ARM64_REG_X1) & 0xFFFFFFFF, mu.reg_read(R.UC_ARM64_REG_X2) & 0xFFFFFFFF
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
    raise AssertionError(hex(pc))


def add_vp_label_amount(d, slider):
    """Run the label builder 0xa81b88..0xa81ba4 (the slider read 0xe3b40c is
    the lib's own code); return w0, the number "Add VP: [0:n]" shows (kept
    in w20 at 0xa81bac and formatted at 0xa81bf8)."""
    mu = emulator(d)
    mu.mem_write(MENU + 0x534, struct.pack("<f", slider))
    mu.reg_write(R.UC_ARM64_REG_X0, MENU)             # x0 = menu (loaded from [x0+8] at 0xa81b80)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.reg_write(R.UC_ARM64_REG_X30, 0xDEAD0)
    pc = 0xA81B88
    for _ in range(200):
        if pc == 0xA81BA4:
            return mu.reg_read(R.UC_ARM64_REG_X0) & 0xFFFFFFFF
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
    raise AssertionError(hex(pc))


for version in (12, 11, 10, 9):
    d = build(version)
    for site, since in ((T.ADD_VP_AMOUNT, 11), (T.ADD_VP_LABEL, 12)):
        word = struct.unpack_from("<I", d, site[0])[0]
        assert word == (site[2][0] if version >= since else site[1][0]), (version, hex(site[0]))
    for slider in (0.0, 0.25, 1.0):
        got = add_vp_amount(d, slider)
        assert got == ((1000, 1) if version >= 11 else (round(slider * 10000), 1)), (version, slider, got)
        label = add_vp_label_amount(d, slider)
        assert label == (1000 if version >= 12 else round(slider * 10000)), (version, slider, label)


def set_progress_args(d, callback, slider):
    """Run a Set Progress callback (its std::function operator()) to its tail
    call of 0xa6e548; return (w1 progress, w2 stream id)."""
    mu = emulator(d)
    obj, series = STR + 0x100, STR + 0x200
    mu.mem_write(MENU + 0x534, struct.pack("<f", slider))
    mu.mem_write(series + 0x10, struct.pack("<I", 507))
    mu.mem_write(obj + 8, struct.pack("<QQ", MENU, series))
    mu.reg_write(R.UC_ARM64_REG_X0, obj)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    mu.reg_write(R.UC_ARM64_REG_X30, 0xDEAD0)
    pc = callback
    for _ in range(50):
        if pc == 0xA6E548:
            assert mu.reg_read(R.UC_ARM64_REG_X0) == MENU
            return mu.reg_read(R.UC_ARM64_REG_X1) & 0xFFFFFFFF, mu.reg_read(R.UC_ARM64_REG_X2) & 0xFFFFFFFF
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
    raise AssertionError(hex(pc))


# v13: every Set Progress row is reset-only and reads "Reset Events"
for version in (15, 14, 13, 12):
    d = build(version)
    for site in T.RESET_ONLY:
        n = len(site[1])
        assert struct.unpack_from(f"<{n}I", d, site[0]) == (site[2] if version >= 13 else site[1]), (version, hex(site[0]))
    assert d[0x3CBAF4:0x3CBB01] == (b"Reset Events\0" if version >= 13 else b"Set Progress\0"), version
    for callback in (0xE3FF38, 0xE40548, 0xE503A8):
        for slider in (0.0, 0.5, 1.0):
            got = set_progress_args(d, callback, slider)
            assert got == ((0, 507) if version >= 13 else (int(slider * 100), 507)), (version, hex(callback), slider, got)

GAME = 0x71000000                                     # the game object (its bytes +0x16ea1, +0x16ea2)


def menu_value(d, index, one_car, random_opp):
    """Run the refresh from 0xe330ec for button `index`; return ("text", C
    string in x1) at the set-text 0xe32f20, or ("next", NZCV) at 0xe330f0."""
    mu = emulator(d)
    mu.mem_map(0x1F6D000, 0x1000)                     # GOT page
    mu.mem_write(0x1F6DC88, struct.pack("<Q", STR))   # GOT -> pointer to the game object
    mu.mem_map(GAME, 0x20000)
    mu.mem_write(STR, struct.pack("<Q", GAME))
    mu.mem_write(GAME + 0x16EA1, bytes([one_car, random_opp]))
    mu.reg_write(R.UC_ARM64_REG_X22, index)
    mu.reg_write(R.UC_ARM64_REG_SP, STK)
    pc = 0xE330EC
    for _ in range(40):
        if pc == 0xE32F20:
            x1 = mu.reg_read(R.UC_ARM64_REG_X1)
            return "text", bytes(mu.mem_read(x1, 32)).split(b"\0")[0].decode()
        if pc == 0xE330F0:
            return "next", mu.reg_read(R.UC_ARM64_REG_NZCV)
        mu.emu_start(pc, 0, count=1)
        pc = mu.reg_read(R.UC_ARM64_REG_PC)
    raise AssertionError(hex(pc))


def nzcv_cmp(a, b):
    """NZCV of `cmp wA, #b` (32-bit)."""
    r = (a - b) & 0xFFFFFFFF
    return ((r >> 31) << 31) | ((r == 0) << 30) | ((a >= b) << 29) | ((((a ^ b) & (a ^ r)) >> 31) << 28)


# v15: entries 58 and 59 show their switch; every other entry runs the replaced cmp
for version in (15, 14):
    d = build(version)
    for site in T.BENCH_VALUES:
        n = len(site[1])
        assert struct.unpack_from(f"<{n}I", d, site[0]) == (site[2] if version >= 15 else site[1]), (version, hex(site[0]))
    if version < 15:
        continue
    for one, rnd in ((0, 0), (1, 0), (0, 1), (1, 1)):
        assert menu_value(d, 58, one, rnd) == ("text", "One Car: " + ("ON" if one else "OFF")), (one, rnd)
        assert menu_value(d, 59, one, rnd) == ("text", "Random Opp: " + ("ON" if rnd else "OFF")), (one, rnd)
        for index in (0, 21, 43, 57, 60, 61, 85, 86, 185):
            assert menu_value(d, index, one, rnd) == ("next", nzcv_cmp(index, 0x2B)), (index, one, rnd)
print("all checks passed")
