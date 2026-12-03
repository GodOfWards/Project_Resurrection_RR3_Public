#!/usr/bin/env python3
"""Runs part `settings` of ios/tools/rr3_ios_debug_menu.py v1.10 in an arm64
emulator (unicorn: `python3 -m pip install unicorn`), with the game
functions it calls replaced by small Python versions (no game file needed).
The iOS AI Skill setter (0x1000b7c18), Debug Race Selector handler
(0x1002ba314), Override Server Time handler (0x1002ba568) and the profile
function's last `ret` (0x1006f8b68) run with the part's hooks:
- no file: load leaves AI Skill and the toggle as they are, sets Override
  Server Time to YES and returns 1;
- tapping Race Selector or Override Server Time flips the byte, writes the
  20-byte file (version 3) and still calls the menu refresh with the cheat
  screen (Race Selector: then its tail 0x1002b98d0);
- setting AI Skill writes all values; a "restart" + load brings them back;
- a saved NO stays NO, a saved YES YES; a short (Android v1/v2) file, a
  wrong magic and an empty file give YES; a saved Dead loads as None;
- snprintf gets the Documents folder as its variadic argument at [sp]
  (Apple arm64) and the format "%s/debug_menu_settings.dat";
- callee-saved registers, sp and lr are back as they were.
Those checks run on v4 (`--settings-version 4`, 20-byte file, version 3),
on v5 and on v7 (28-byte file, version 4). v7 (v1.10, = Android settings
v6, issue #911): a saved Dead leaves AI Skill as it is (None at start;
Dead set in the menu holds over the load that runs after a profile save). v5 (issue #309) also:
- PRR|Offline (entry 196 handler 0x1002bc3e4) flips OFFLINE_FLAG, writes
  flags bit 0 and calls the refresh with the cheat screen;
- PRR|Pin date (entry 186 handler 0x1002c2120) flips PIN_FLAG; turned on
  it saves time(NULL) (+ Server Time Offset when Override Server Time is
  on) as the pinned time, turned off it keeps the file's time; then the
  refresh;
- a save (setter, toggles) keeps the file's pinned time;
- load with Offline and Pin date: Override Server Time YES and Server Time
  Offset = pinned - now; with only one of them the offset stays;
- a v4 (20-byte) file loads with no flags.
It does not show that the game reads the bytes after the load moment; only
a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_debug_menu_settings_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_ios_debug_menu as M  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

SETTER, HANDLER, TIME_HANDLER, LOAD = 0x1000B7C18, 0x1002BA314, 0x1002BA568, 0x1006F8B68
OFF_HANDLER, PIN_HANDLER = 0x1002BC3E4, 0x1002C2120
ORIGINAL = {                            # the game's code around the hooks (i00)
    SETTER: [0xD00188C8, 0xB9018100, 0xD65F03C0],
    HANDLER: [0xA9BF7BFD, 0x910003FD, 0xD0017CA8, 0x91221108, 0x39400109, 0x52000129, 0x39000109,
              0x9400C739, 0xA8C17BFD, 0x17FFFD66],
    TIME_HANDLER: [0x90017CC8, 0x91318108, 0x39400109, 0x52000129, 0x39000109, 0x1400C6A6],
    LOAD: [0xD65F03C0],
    OFF_HANDLER: [0xB0017CA8, 0x9132C108, 0x39400109, 0x52000129, 0x39000109, 0x1400BF07],
    PIN_HANDLER: [0xB0017C68, 0x9127C108, 0x39400109, 0x52000129, 0x39000109, 0xD65F03C0],
}
REFRESH, TAIL = 0x1002EC014, 0x1002B98D0
STUBS = dict(DOC_DIR=0x1005E0884, SNPRINTF=0x102272EAC, FOPEN=0x1022717E4, FWRITE=0x1022718B0,
             FREAD=0x102271820, FCLOSE=0x102271778, REFRESH=REFRESH, TAIL=TAIL, TIMEF=0x1022737B8)
BY = {v: k for k, v in STUBS.items()}
AI, RACE, TIME, OFFSET = 0x1031D1180, 0x103250884, 0x103252C60, 0x103252C64
OFFL, PIN = M.OFFLINE_FLAG, M.PIN_FLAG
NOW = [1_800_000_000]                   # what time(NULL) returns
DIR = tempfile.mkdtemp()                # no trailing '/', like the iOS getter
F = DIR + "/debug_menu_settings.dat"
SCREEN, RET = 0x5C5C0000, 0xDEAD0000
STK = 0x80000000

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
CAVES = [(M.SETTINGS_V4_CAVE, 420), (M.SETTINGS_V5_CAVE, len(M.SETTINGS_V5_CODE))]
LABELS = [0x102587D8B, 0x102587C7C]
READERS = [0x100538D34, 0x1007F2978]          # game readers of the two bytes (-> mov w8, #0)
for page in sorted({a & ~0xFFF for a in list(STUBS.values()) + list(ORIGINAL) + [AI, RACE, TIME, OFFL, PIN]
                    + LABELS + READERS + [x for a, n in CAVES for x in (a, a + n)]}):
    mu.mem_map(page, 0x1000)
for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
mu.mem_map(RET, 0x1000)
mu.mem_write(RET, struct.pack("<I", 0xD65F03C0))
mu.mem_map(STK - 0x10000, 0x10000)
DOCS = 0x61000000
mu.mem_map(DOCS, 0x1000)
mu.mem_write(DOCS, DIR.encode() + b"\0")
files, calls = {}, []


def install(v):
    """The game's code with settings v's hooks and code (the other version's cave zeroed)."""
    for site, words in ORIGINAL.items():
        mu.mem_write(site, struct.pack(f"<{len(words)}I", *words))
    for a, n in CAVES:
        mu.mem_write(a, bytes(n))
    for site, _old, new in M.SETTINGS[v]:
        mu.mem_write(site, new)
    mu.ctl_flush_tb()                   # forget code translated from the other version


def rstr(a):
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def x(i):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}"))


def hook(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    a = [x(i) for i in range(4)]
    r = 0
    calls.append((n, a[0]))
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":                # Apple arm64: the variadic argument is at [sp]
        assert a[1] == 256 and rstr(a[2]) == "%s/debug_menu_settings.dat", rstr(a[2])
        doc = struct.unpack("<Q", mu.mem_read(mu.reg_read(R.UC_ARM64_REG_SP), 8))[0]
        s = rstr(doc) + "/debug_menu_settings.dat"
        mu.mem_write(a[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(a[0]), rstr(a[1])
        assert p == F and m in ("rb", "wb"), (p, m)
        if m == "rb" and not os.path.exists(p):
            r = 0
        else:
            h = len(files) + 1
            files[h] = open(p, m)
            r = h
    elif n == "FREAD":
        d = files[a[3]].read(a[1] * a[2])
        mu.mem_write(a[0], d)
        r = len(d)
    elif n == "FWRITE":
        files[a[3]].write(bytes(mu.mem_read(a[0], a[1] * a[2])))
        r = a[2]
    elif n == "FCLOSE":
        files.pop(a[0]).close()
    elif n == "TIMEF":
        assert a[0] == 0
        r = NOW[0]
    mu.reg_write(R.UC_ARM64_REG_X0, r)


mu.hook_add(UC_HOOK_CODE, hook)


def run(start, x0):
    mu.reg_write(R.UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(R.UC_ARM64_REG_X30, RET)
    for i in range(19, 30):
        mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), 0x1000 + i)
    mu.reg_write(R.UC_ARM64_REG_X0, x0)
    calls.clear()
    mu.emu_start(start, RET)
    for i in range(19, 30):
        assert x(i) == 0x1000 + i, f"x{i} not kept"
    assert mu.reg_read(R.UC_ARM64_REG_SP) == STK - 0x100, "sp"
    assert not files, "file left open"
    return x(0) & 0xFFFFFFFF


def get():
    return struct.unpack("<i", mu.mem_read(AI, 4))[0], mu.mem_read(RACE, 1)[0], mu.mem_read(TIME, 1)[0]


def put(ai, race, t):
    mu.mem_write(AI, struct.pack("<i", ai))
    mu.mem_write(RACE, bytes([race]))
    mu.mem_write(TIME, bytes([t]))


def get5():
    return get() + (mu.mem_read(OFFL, 1)[0], mu.mem_read(PIN, 1)[0],
                    struct.unpack("<i", mu.mem_read(OFFSET, 4))[0])


def put5(ai, race, t, off, pin, offset):
    put(ai, race, t)
    mu.mem_write(OFFL, bytes([off]))
    mu.mem_write(PIN, bytes([pin]))
    mu.mem_write(OFFSET, struct.pack("<i", offset))


def rec(ai, race, t, v=4, flags=0, pinned=0):
    if v == 4:
        return struct.pack("<4sIiii", b"RRDM", 3, ai, race, t)
    return struct.pack("<4sIiiiiI", b"RRDM", 4, ai, race, t, flags, pinned)


def common(v):
    """v1.1's checks, on settings v (file format of that version)."""
    install(v)
    if os.path.exists(F):
        os.remove(F)
    put5(-1, 0, 0, 0, 0, 0)
    assert run(LOAD, 1) == 1 and get() == (-1, 0, 1) and not os.path.exists(F), get()   # no file: YES

    run(HANDLER, SCREEN)                                         # Race Selector OFF -> ON
    assert get() == (-1, 1, 1) and open(F, "rb").read() == rec(-1, 1, 1, v)
    assert ("REFRESH", SCREEN) in calls and calls[-1][0] == "TAIL", calls

    run(TIME_HANDLER, SCREEN)                                    # Override Server Time YES -> NO
    assert get() == (-1, 1, 0) and open(F, "rb").read() == rec(-1, 1, 0, v)
    assert calls[-1] == ("REFRESH", SCREEN), calls

    run(SETTER, 100)                                             # AI Skill Hard
    assert get() == (100, 1, 0) and open(F, "rb").read() == rec(100, 1, 0, v)

    put(-1, 0, 0)                                                # "restart"
    assert run(LOAD, 1) == 1 and get() == (100, 1, 0), get()     # a saved NO stays NO
    run(TIME_HANDLER, SCREEN)
    put(-1, 0, 0)
    run(LOAD, 1)
    assert get() == (100, 1, 1), get()                           # a saved YES stays YES

    run(SETTER, -2)                                              # Dead: saved, loads as None
    assert open(F, "rb").read() == rec(-2, 1, 1, v)
    if v >= 7:                                                   # v7 (#911): AI Skill left as it is
        run(LOAD, 1)                                             # the load after a profile save
        assert get() == (-2, 1, 1), get()                        # Dead holds
        put(-1, 0, 0)                                            # "restart": AI Skill starts None
        run(LOAD, 1)
        assert get() == (-1, 1, 1), get()                        # a saved Dead starts as None
    else:
        put(5, 0, 0)
        run(LOAD, 1)
        assert get() == (-1, 1, 1), get()

    for body, why in ((struct.pack("<4sIii", b"RRDM", 2, 0, 1), "Android v2 file (16 bytes)"),
                      (struct.pack("<4sIi", b"RRDM", 1, 0), "v1 file (12 bytes)"),
                      (struct.pack("<4sIiii", b"XXXX", 3, 0, 1, 0), "wrong magic"),
                      (b"", "empty file")):
        open(F, "wb").write(body)
        put(7, 0, 0)
        run(LOAD, 1)
        ai, race, t = get()
        assert t == 1, f"{why}: Override Server Time {t}"
        if body[:4] == b"RRDM":
            assert ai == 0, f"{why}: AI Skill {ai}"
        else:
            assert (ai, race) == (7, 0), f"{why}: values changed"
    open(F, "wb").write(rec(0, 2, 5))                            # other than 0/1: ON / YES
    run(LOAD, 1)
    assert get() == (0, 1, 1), get()


def v5(v=5):
    """settings v5 (issue #309): PRR|Offline, PRR|Pin date, pinned time (v7: the same)."""
    install(v)
    os.remove(F)
    put5(-1, 0, 1, 0, 0, 0)
    run(OFF_HANDLER, SCREEN)                                     # Offline OFF -> ON
    assert get5() == (-1, 0, 1, 1, 0, 0) and open(F, "rb").read() == rec(-1, 0, 1, 5, 1, 0)
    assert calls[-1] == ("REFRESH", SCREEN), calls

    NOW[0] = 1_800_000_000
    mu.mem_write(OFFSET, struct.pack("<i", -3600))               # Override on, offset -1 h
    run(PIN_HANDLER, SCREEN)                                     # Pin date ON: game time pinned
    assert get5()[3:5] == (1, 1) and open(F, "rb").read() == rec(-1, 0, 1, 5, 3, NOW[0] - 3600)
    assert calls[-1] == ("REFRESH", SCREEN) and ("TIMEF", 0) in calls, calls

    NOW[0] += 500
    run(SETTER, 100)                                             # a save keeps the pinned time
    assert open(F, "rb").read() == rec(100, 0, 1, 5, 3, 1_800_000_000 - 3600)
    run(HANDLER, SCREEN)
    assert open(F, "rb").read() == rec(100, 1, 1, 5, 3, 1_800_000_000 - 3600)

    put5(-1, 0, 0, 0, 0, 0)                                      # "restart", one day later
    NOW[0] = 1_800_086_400
    assert run(LOAD, 1) == 1
    assert get5() == (100, 1, 1, 1, 1, 1_800_000_000 - 3600 - NOW[0]), get5()
    assert NOW[0] + get5()[5] == 1_800_000_000 - 3600            # the game's clock = the pinned time

    run(PIN_HANDLER, SCREEN)                                     # Pin date OFF: file's time kept
    assert get5()[4] == 0 and open(F, "rb").read() == rec(100, 1, 1, 5, 1, 1_800_000_000 - 3600)
    assert calls[-1] == ("REFRESH", SCREEN) and ("TIMEF", 0) not in calls, calls
    put5(-1, 0, 0, 0, 0, 77)                                     # only Offline: the offset stays
    run(LOAD, 1)
    assert get5() == (100, 1, 1, 1, 0, 77), get5()

    run(TIME_HANDLER, SCREEN)                                    # Override NO, then Pin ON: plain time(NULL)
    NOW[0] = 1_900_000_000
    run(PIN_HANDLER, SCREEN)
    assert open(F, "rb").read() == rec(100, 1, 0, 5, 3, 1_900_000_000)
    put5(-1, 0, 0, 0, 0, 0)
    NOW[0] = 1_900_000_100
    run(LOAD, 1)                                                 # both: Override YES even if saved NO
    assert get5() == (100, 1, 1, 1, 1, -100), get5()

    run(OFF_HANDLER, SCREEN)                                     # Offline OFF: only Pin date
    put5(-1, 0, 0, 0, 0, 5)
    run(LOAD, 1)
    assert get5() == (100, 1, 1, 0, 1, 5), get5()                # (the YES of the last load was saved)

    open(F, "wb").write(rec(3, 1, 0))                            # a v4 file (20 bytes): no flags
    put5(-1, 0, 0, 1, 1, 9)
    run(LOAD, 1)
    assert get5() == (3, 1, 0, 0, 0, 9), get5()
    run(SETTER, 3)                                               # rewritten as v4's 28 bytes, time 0
    assert open(F, "rb").read() == rec(3, 1, 0, 5, 0, 0)

    # the tool: labels 24 characters as before, handlers' words as in ORIGINAL
    sites = {a: (o, n) for a, o, n in M.SETTINGS[v]}
    for a in LABELS:
        assert len(sites[a][0]) == len(sites[a][1]) == 24 and sites[a][1].startswith(b"PRR|"), hex(a)
    assert struct.unpack("<I", sites[OFF_HANDLER + 20][0])[0] == ORIGINAL[OFF_HANDLER][5]
    assert struct.unpack("<I", sites[PIN_HANDLER + 20][0])[0] == ORIGINAL[PIN_HANDLER][5]


def main():
    common(4)
    common(5)
    v5()
    common(7)
    v5(7)
    # v7 / v8: one word from v5 / v6 (csinv -> b.eq over the AI Skill store)
    assert [i for i in range(684) if M.SETTINGS_V7_CODE[i] != M.SETTINGS_V5_CODE[i]] == list(range(M.DEAD_AT, M.DEAD_AT + 4))
    assert [i for i in range(684) if M.SETTINGS_V8_CODE[i] != M.SETTINGS_V6_CODE[i]] == list(range(M.DEAD_AT, M.DEAD_AT + 4))
    w = struct.unpack("<I", M.SETTINGS_V7_CODE[M.DEAD_AT:M.DEAD_AT + 4])[0]
    assert w & 0xFF00001F == 0x54000000 and M.DEAD_AT + ((w >> 5) & 0x7FFFF) * 4 == M.DEAD_AT + 0x10   # b.eq +0x10
    assert M.SETTINGS_V7_CODE[M.DEAD_AT + 4:M.DEAD_AT + 16] == M.SETTINGS_V5_CODE[M.DEAD_AT + 4:M.DEAD_AT + 16]
    print("rr3_ios_debug_menu_settings_test: all checks passed")


if __name__ == "__main__":
    main()
