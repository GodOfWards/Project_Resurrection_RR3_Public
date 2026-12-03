#!/usr/bin/env python3
"""Runs part `settings` v9, v8, v7, v6, v5, v4, v3 and v2 of tools/rr3_debug_menu.py in an arm64
emulator (unicorn: `python3 -m pip install unicorn`), with the game functions
it calls replaced by small Python versions, and checks what it does. The
develified AI Skill setter (0xbd3b68), the Debug Race Selector handler
(0xa685c4), the Override Server Time handler (0xa68848) and the profile
function's last `ret` (0x12f1c0c) run with each version's hooks:
- no file: load leaves AI Skill and the Debug Race Selector toggle as they
  are and returns 1; v4 sets Override Server Time to YES;
- tapping Debug Race Selector flips the flag, writes the file (v2/v3: 16
  bytes, file version 2; v4: 20 bytes, file version 3), and still calls the
  menu refresh with the cheat screen and tail-calls the common tail;
- setting AI Skill writes all values;
- load after a "restart" (values reset) brings them back;
- a v1 file (12 bytes) sets AI Skill and leaves the toggle alone; a wrong
  magic or a short file changes neither; a toggle value other than 0/1 is
  read as ON (1);
- v3 and v4: a saved Dead (-2) loads as None (-1), from a v2 or a v1 file,
  while setting Dead still writes -2 (Dead lasts the game start it was set
  in); v2 loads it as Dead;
- v6 (issue #911): a saved Dead leaves AI Skill as it is (None at a
  restart, any other value kept); a load right after setting Dead (the
  hook also runs after every profile save) keeps Dead, where v3-v5 turn it
  into None;
- v4, Override Server Time: tapping it flips the byte, writes the file and
  tail-calls the menu refresh with the cheat screen; a saved NO stays NO
  after a restart, a saved YES YES; a v1 or v2 file, a wrong magic and a
  short file give YES; a value other than 0/1 is read as YES (1);
- v3 code reads AI Skill and the toggle from a v4 file, v1 code reads AI
  Skill from a v2 and a v4 file;
- v5, the PRR entries (issue #309): tapping PRR|Offline (entry 196's
  handler) flips its byte, writes flags bit 0 and tail-calls the refresh;
  tapping PRR|Pin date (entry 186's handler, which only returned before)
  flips its byte, saves the game's time as the pinned time (time(NULL) +
  Server Time Offset with Override Server Time on, time(NULL) with it
  off), writes flags bit 1 and calls the refresh; other saves keep the
  file's pinned time; turning Pin date off keeps the time and clears the
  bit; at a restart with both bits Override Server Time is YES and Server
  Time Offset = pinned time - time(NULL); with only one bit the offset is
  untouched; a v4 file (20 bytes) gives both bytes 0; v4 code reads a v5
  file;
- v7, the game log entry (issue #904): every v6 check also passes with
  v7 code while the log is ON (the files are the same: bit 2 clear); no
  file, a v4-v6 file without bit 2, a short file and a wrong magic give
  the byte 1 (ON); tapping PRR|Log (entry 204's handler) flips its byte,
  writes flags bit 2 = OFF and tail-calls the refresh; a restart with bit
  2 set gives 0, without it 1; saves from the AI Skill setter and the
  other toggles keep the bit; Offline and Pin date are unaffected; v6 code
  reads a v7 file's Offline and Pin date and ignores bit 2; the byte's
  game reader (EA's info logger) reads 0; the label is the new one;
- v8, the soundtrack entry (issue #957): every v7 check also passes with
  v8 code while the old soundtrack is ON (bit 3 clear); no file, a v4-v7
  file, a short file and a wrong magic give the byte 0 (old soundtrack,
  ON); tapping PRR|Old soundtrack (entry 216's handler) flips the byte,
  writes flags bit 3 = OFF and tail-calls the refresh; a restart with bit 3
  set gives 1, without it 0; the other saves keep the bit; v7 code ignores
  bit 3 and the byte; the label, the refresh compare (ON at 0) and the two
  track-load readers; the garage, loading and intro film picks give the
  menu song / the 2013 intro / the develified paths with the old soundtrack
  and the develified paths / LoadingScreen_EA.mp3 with the new one, keeping
  x8; the race music with the new soundtrack calls the random routine once
  and goes back to 0x10af034 with nothing queued; with the old one it
  queues the 13 old race songs (each once, shuffled with the random
  routine) on the player with gain 1.0 and goes to the play call 0x10af0c4,
  with x19-x29 and sp as they were;
- v9 (issue #957, after PhilouFox's race-music mod): the whole v8
  soundtrack suite passes, except the race music with the new soundtrack:
  it queues all 12 of EA's race songs (9 Ryan Kurt, 3 Formula E; each
  once, shuffled with the random routine, a different order for other
  random values) and goes to the play call 0x10af0c4; the old soundtrack
  is still the default (no file: ON);
- callee-saved registers, sp and lr are back as they were.
It does not show that the game reads the flags after the load moment (see
docs/details/debug-menu-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_debug_menu_settings_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_debug_menu as M  # noqa: E402
from unicorn import *  # noqa: E402,F401,F403
from unicorn.arm64_const import *  # noqa: E402,F401,F403
from unicorn import arm64_const  # noqa: E402

LOAD, SETTER, HANDLER, TIME_HANDLER = 0x12F1C0C, 0xBD3B68, 0xA685C4, 0xA68848
OFF_HANDLER, PIN_HANDLER, LOG_HANDLER = 0xA6A91C, 0xA71158, 0xA690CC  # static entries 196, 186, 204
MUSIC_HANDLER = 0xA67140                                          # static entry 216 (v8)
# develified code the hooks go in: profile function's last `ret`, AI Skill
# setter, Debug Race Selector handler 0xa685c4..0xa685fc, Override Server
# Time handler 0xa68848..0xa68860
DEVELIFIED_CODE = {
    LOAD: [0xD65F03C0],
    SETTER: [0x90009CE8, 0xF9465508, 0xB9000100, 0xD65F03C0],
    HANDLER: [0xA9BE7BFD, 0xF9000BF3, 0x910003FD, 0xD000A828, 0xF942CD08, 0xAA0003F3, 0x39400109,
              0x52000129, 0x39000109, 0x940F2850, 0xAA1303E0, 0xF9400BF3, 0xA8C27BFD, 0x17FFFCEA],
    TIME_HANDLER: [0xB000A828, 0xF9467D08, 0x39400109, 0x52000129, 0x39000109, 0x140F27B3],
    OFF_HANDLER: [0x9000A828, 0xF942F108, 0x39400109, 0x52000129, 0x39000109, 0x140F1F7E],
    PIN_HANDLER: [0xB000A7E8, 0xF9435D08, 0x39400109, 0x52000129, 0x39000109, 0xD65F03C0],
    LOG_HANDLER: [0xB000A828, 0xF942E108, 0x39400109, 0x52000129, 0x39000109, 0x140F2592],
    MUSIC_HANDLER: [0xF000A828, 0xF942B108, 0x39400109, 0x52000129, 0x39000109, 0x140F2D75],
}
REFRESH, TAIL = 0xE32728, 0xA679A0
STUBS = dict(DOC_DIR=0x12A57F0, SNPRINTF=0x1E19830, FOPEN=0x1E17CE0, FWRITE=0x1E17D80,
             FREAD=0x1E17EA0, FCLOSE=0x1E17CF0, REFRESH=REFRESH, TAIL=TAIL, TIMEFN=0x1E17C70,
             RAND=0x10A2738, QUEUE=0x5D000000)
BY = {v: k for k, v in STUBS.items()}
RACE_GOT, RACE = 0x1F6E598, 0x1F9D460
AI_GOT, AI = 0x1F6FCA8, 0x1F815F0
TIME_GOT, TIME = 0x1F6DCF8, 0x1FB5520
OFFSET_GOT, OFFSET = 0x1F6E5B8, 0x1FB5524                         # Server Time Offset (int32)
OFF_GOT, OFF = M.OFFLINE_GOT, 0x1FA0B28                           # PRR|Offline byte
PIN_GOT, PIN = M.PIN_GOT, 0x1F9C1D0                               # PRR|Pin date byte
LOG_GOT, LOG = M.LOG_GOT, 0x1F83B80                               # PRR|Log byte (v7, 1 = ON)
MUSIC_GOT, MUSIC = M.MUSIC_GOT, 0x1FB56A0                         # PRR|Old soundtrack byte (v8, 1 = new)
PLAYER, VTABLE = 0x5D100000, 0x5D100100                           # the music player (race music)
RANDS = []                                                        # what the random stub returns, in turn
NOW = [0]                                                         # what the time() stub returns
DIR = tempfile.mkdtemp() + "/"
F = DIR + "debug_menu_settings.dat"
SCREEN = 0x5C5C0000

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
for page in sorted({a & ~0xFFF for a in list(STUBS.values()) + list(DEVELIFIED_CODE) + [
        0xE2F2B4, 0xE2F6CC, RACE_GOT, AI_GOT, TIME_GOT, AI, RACE, TIME, 0x404CDA, 0x42E7FE,
        OFFSET_GOT, OFFSET, OFF_GOT, OFF, PIN_GOT, PIN, LOG_GOT, LOG, MUSIC_GOT, MUSIC, PLAYER]
        + [s for s, _, _ in M.SETTINGS[5] + M.SETTINGS[7] + M.SETTINGS[8]]}):
    mu.mem_map(page, 0x1000)
for a in STUBS.values():
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
mu.mem_write(RACE_GOT, struct.pack("<Q", RACE))
mu.mem_write(TIME_GOT, struct.pack("<Q", TIME))
for got, at in ((OFFSET_GOT, OFFSET), (OFF_GOT, OFF), (PIN_GOT, PIN), (LOG_GOT, LOG), (MUSIC_GOT, MUSIC)):
    mu.mem_write(got, struct.pack("<Q", at))
mu.mem_map(0xDEAD0000, 0x1000)                          # return address; the handler's
mu.mem_write(0xDEAD0000, struct.pack("<I", 0xD65F03C0))  # tail stub returns there too
mu.mem_write(AI_GOT, struct.pack("<Q", AI))
mu.mem_write(PLAYER, struct.pack("<Q", VTABLE))
mu.mem_write(VTABLE + 0x30, struct.pack("<Q", STUBS["QUEUE"]))
mu.mem_write(0x404CDA, b"w\0")
mu.mem_write(0x42E7FE, b"r\0")
STK = 0x80000000
mu.mem_map(STK - 0x10000, 0x10000)
DOCS = 0x61000000
mu.mem_map(DOCS, 0x1000)
mu.mem_write(DOCS, DIR.encode() + b"\0")
files = {}
calls = []


def code(version):
    for site, words in DEVELIFIED_CODE.items():
        mu.mem_write(site, struct.pack(f"<{len(words)}I", *words))
    for site, _, patch in M.SETTINGS[version]:
        mu.mem_write(site, struct.pack(f"<{len(patch)}I", *patch))
    for site in [s for s, _, _ in M.settings_sites()] + list(DEVELIFIED_CODE):
        mu.ctl_remove_cache(site & ~0xFFF, (site & ~0xFFF) + 0x1000)  # unicorn would run old translations


def rstr(a):
    b = b""
    while (c := bytes(mu.mem_read(a, 1))) != b"\0":
        b += c
        a += 1
    return b.decode()


def hook(mu, addr, size, u):
    n = BY.get(addr)
    if not n:
        return
    x = [mu.reg_read(getattr(arm64_const, "UC_ARM64_REG_X%d" % i)) for i in range(4)]
    r = 0
    calls.append((n, x[0]))
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":
        assert x[1] == 256 and rstr(x[2]) == "%sdebug_menu_settings.dat"
        s = rstr(x[3]) + "debug_menu_settings.dat"
        mu.mem_write(x[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(x[0]), rstr(x[1])
        assert p == F and m in ("r", "w"), (p, m)
        if m == "r" and not os.path.exists(p):
            r = 0
        else:
            h = len(files) + 1
            files[h] = open(p, m + "b")
            r = h
    elif n == "FREAD":
        d = files[x[3]].read(x[1] * x[2])
        mu.mem_write(x[0], d)
        r = len(d)
    elif n == "FWRITE":
        files[x[3]].write(bytes(mu.mem_read(x[0], x[1] * x[2])))
        r = x[2]
    elif n == "FCLOSE":
        files.pop(x[0]).close()
    elif n == "TIMEFN":
        assert x[0] == 0
        r = NOW[0]
    elif n == "RAND":
        r = RANDS.pop(0)
    elif n == "QUEUE":
        assert x[0] == PLAYER
        assert struct.unpack("<f", struct.pack("<I", mu.reg_read(UC_ARM64_REG_S0)))[0] == 1.0
        calls[-1] = ("QUEUE", x[1])
    mu.reg_write(UC_ARM64_REG_X0, r)


mu.hook_add(UC_HOOK_CODE, hook)


def run(start, x0):
    mu.reg_write(UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(UC_ARM64_REG_X30, 0xDEAD0000)
    for i in range(19, 30):
        mu.reg_write(getattr(arm64_const, "UC_ARM64_REG_X%d" % i), 0x1000 + i)
    mu.reg_write(UC_ARM64_REG_X0, x0)
    calls.clear()
    mu.emu_start(start, 0xDEAD0000)
    for i in range(19, 30):
        assert mu.reg_read(getattr(arm64_const, "UC_ARM64_REG_X%d" % i)) == 0x1000 + i, i
    assert mu.reg_read(UC_ARM64_REG_SP) == STK - 0x100
    assert not files, "file left open"
    return mu.reg_read(UC_ARM64_REG_X0) & 0xFFFFFFFF


def get():
    return struct.unpack("<i", mu.mem_read(AI, 4))[0], mu.mem_read(RACE, 1)[0]


def put(ai, race, time=None):
    mu.mem_write(AI, struct.pack("<i", ai))
    mu.mem_write(RACE, bytes([race]))
    if time is not None:
        mu.mem_write(TIME, bytes([time]))


def time():
    return mu.mem_read(TIME, 1)[0]


def file():
    return open(F, "rb").read()


def v2(ai, race):
    return struct.pack("<4sIii", b"RRDM", 2, ai, race)


def v3(ai, race, t):
    return struct.pack("<4sIiii", b"RRDM", 3, ai, race, t)


def v4(ai, race, t, flags=0, pin=0):
    return struct.pack("<4sIiiiII", b"RRDM", 4, ai, race, t, flags, pin)


def prr(off=None, pin=None, offset=None):
    """Set and/or read the PRR bytes and Server Time Offset."""
    if off is not None:
        mu.mem_write(OFF, bytes([off]))
    if pin is not None:
        mu.mem_write(PIN, bytes([pin]))
    if offset is not None:
        mu.mem_write(OFFSET, struct.pack("<i", offset))
    return (mu.mem_read(OFF, 1)[0], mu.mem_read(PIN, 1)[0], struct.unpack("<i", mu.mem_read(OFFSET, 4))[0])


def log(v=None):
    """Set and/or read the PRR|Log byte (v7; 1 = ON)."""
    if v is not None:
        mu.mem_write(LOG, bytes([v]))
    return mu.mem_read(LOG, 1)[0]


def music(v=None):
    """Set and/or read the PRR|Old soundtrack byte (v8; 0 = old, 1 = new)."""
    if v is not None:
        mu.mem_write(MUSIC, bytes([v]))
    return mu.mem_read(MUSIC, 1)[0]


def saved(version, ai, race):
    """What `version` writes, with Override Server Time and the PRR bytes as they are now (no pinned time)."""
    if version >= 5:
        o, p, _ = prr()
        return v4(ai, race, time(), o | p << 1 | ((log() ^ 1) << 2 if version >= 7 else 0)
                  | ((music() & 1) << 3 if version >= 8 else 0))
    return v3(ai, race, time()) if version >= 4 else v2(ai, race)


def suite(version):
    code(version)
    if os.path.exists(F):
        os.remove(F)
    put(-1, 0, 0)
    assert run(LOAD, 0) == 1 and get() == (-1, 0) and not os.path.exists(F)        # no file
    assert time() == (1 if version >= 4 else 0)

    run(HANDLER, SCREEN)                                                       # tap: OFF -> ON
    assert get() == (-1, 1) and file() == saved(version, -1, 1)
    assert ("REFRESH", SCREEN) in calls and calls[-1][0] == "TAIL"
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")

    run(SETTER, 100)                                                                # AI Skill -> Hard
    assert get() == (100, 1) and file() == saved(version, 100, 1)

    put(-1, 0)                                                                      # restart
    assert run(LOAD, 0) == 1 and get() == (100, 1)

    run(HANDLER, SCREEN)                                                       # ON -> OFF
    assert get() == (100, 0) and file() == saved(version, 100, 0)
    put(-1, 1)
    run(LOAD, 0)
    assert get() == (100, 0)

    open(F, "wb").write(struct.pack("<4sIi", b"RRDM", 1, 0))                        # v1 file
    put(-1, 0)
    run(LOAD, 0)
    assert get() == (0, 0)
    put(-1, 1)
    run(LOAD, 0)
    assert get() == (0, 1)                                                          # toggle not touched

    for bad in (struct.pack("<4sIii", b"XXXX", 2, 0, 1), b"RRDM\2\0\0",           # wrong magic, short
                struct.pack("<4sIiii", b"XXXX", 3, 0, 1, 0)):
        open(F, "wb").write(bad)
        put(-1, 0, 0)
        assert run(LOAD, 0) == 1 and get() == (-1, 0)
        assert time() == (1 if version >= 4 else 0)

    open(F, "wb").write(v2(0, 5))                                                   # not 0/1: ON
    put(-1, 0)
    run(LOAD, 0)
    assert get() == (0, 1)
    run(HANDLER, SCREEN)
    assert get() == (0, 0)                                                          # and the next tap turns it OFF

    open(F, "wb").write(v2(-2, 1))                                              # saved Dead
    put(-1, 0)
    run(LOAD, 0)
    assert get() == (-1 if version >= 3 else -2, 1), (version, get())
    open(F, "wb").write(struct.pack("<4sIi", b"RRDM", 1, -2))                   # v1 file, Dead
    put(100, 0)
    run(LOAD, 0)
    assert get() == (100 if version >= 6 else -1 if version >= 3 else -2, 0), (version, get())
    run(SETTER, 0xFFFFFFFE)                                                     # set Dead: saved as -2,
    assert get() == (-2, 0) and file() == saved(version, -2, 0)                 # Dead until the restart
    run(LOAD, 0)                                                                # profile save (#911): v6
    assert get() == (-1 if 3 <= version <= 5 else -2, 0), (version, get())      # keeps Dead, v3-v5 reset it
    put(-1, 0)
    run(LOAD, 0)
    assert get() == (-1 if version >= 3 else -2, 0)


def time_suite(version):
    """v4 to v6: Override Server Time."""
    code(version)
    rec = (lambda ai, race, t: v4(ai, race, t)) if version >= 5 else v3
    os.remove(F)
    put(-1, 0, 0)
    run(LOAD, 0)
    assert time() == 1                                                          # no file: YES
    run(TIME_HANDLER, SCREEN)                                                   # tap: YES -> NO
    assert time() == 0 and file() == rec(-1, 0, 0)
    assert calls[-1] == ("REFRESH", SCREEN)
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")
    put(-1, 0, 1)                                                               # restart: NO stays
    run(LOAD, 0)
    assert time() == 0 and get() == (-1, 0)
    run(TIME_HANDLER, SCREEN)                                                   # NO -> YES
    assert time() == 1 and file() == rec(-1, 0, 1)
    put(-1, 0, 0)                                                               # restart: YES stays
    run(LOAD, 0)
    assert time() == 1

    put(-1, 1, 1)                                                               # other saves keep NO
    run(TIME_HANDLER, SCREEN)
    run(SETTER, 100)
    run(HANDLER, SCREEN)
    assert file() == rec(100, 0, 0)
    put(-1, 1, 1)
    run(LOAD, 0)
    assert time() == 0 and get() == (100, 0)

    for old in (v2(0, 1), struct.pack("<4sIi", b"RRDM", 1, 0)):                # v2, v1 file: YES
        open(F, "wb").write(old)
        put(-1, 0, 0)
        run(LOAD, 0)
        assert time() == 1 and get()[0] == 0
    open(F, "wb").write(v3(0, 1, 5))                                            # not 0/1: YES
    put(-1, 0, 0)
    run(LOAD, 0)
    assert time() == 1 and get() == (0, 1)
    run(TIME_HANDLER, SCREEN)
    assert time() == 0                                                          # and the next tap: NO


def prr_suite(version=5):
    """v5: PRR|Offline and PRR|Pin date (issue #309); v7 gives the same with the log ON."""
    code(version)
    os.remove(F)
    put(-1, 0, 0)
    prr(0, 0, 0)
    run(LOAD, 0)
    assert prr() == (0, 0, 0) and time() == 1                                   # no file

    run(OFF_HANDLER, SCREEN)                                                    # Offline: OFF -> ON
    assert prr()[:2] == (1, 0) and file() == v4(-1, 0, 1, 1, 0)
    assert calls[-1] == ("REFRESH", SCREEN)
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")

    NOW[0] = 1000                                                               # Pin date: OFF -> ON
    run(PIN_HANDLER, SCREEN)
    assert prr()[:2] == (1, 1) and file() == v4(-1, 0, 1, 3, 1000)
    assert calls[-1] == ("REFRESH", SCREEN)
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")

    NOW[0] = 5000                                                               # restart: pinned
    put(-1, 0, 0)
    prr(0, 0, 0)
    assert run(LOAD, 0) == 1
    assert prr() == (1, 1, 1000 - 5000) and time() == 1

    NOW[0] = 9999                                                               # other saves keep the time
    run(SETTER, 100)
    assert file() == v4(100, 0, 1, 3, 1000)
    run(HANDLER, SCREEN)
    assert file() == v4(100, 1, 1, 3, 1000)

    NOW[0] = 6000                                                               # off: time kept, bit cleared
    run(PIN_HANDLER, SCREEN)
    assert prr()[1] == 0 and file() == v4(100, 1, 1, 1, 1000)
    run(PIN_HANDLER, SCREEN)                                                    # on again: game time
    assert file() == v4(100, 1, 1, 3, 6000 - 4000)                              # 6000 + offset -4000

    put(-1, 0, 0)                                                               # Override NO: phone time
    prr(1, 0, 777)
    NOW[0] = 3000
    run(PIN_HANDLER, SCREEN)
    assert file() == v4(-1, 0, 0, 3, 3000)

    for flags in (1, 2, 0):                                                     # one bit or none: no pin
        open(F, "wb").write(v4(0, 0, 1, flags, 1000))
        put(-1, 0, 0)
        prr(1, 1, 55)
        NOW[0] = 5000
        run(LOAD, 0)
        assert prr() == (flags & 1, flags >> 1, 55) and time() == 1

    open(F, "wb").write(v4(0, 0, 0, 3, 1000))                                   # pinned beats a saved NO
    put(-1, 0, 1)
    prr(0, 0, 0)
    run(LOAD, 0)
    assert prr() == (1, 1, -4000) and time() == 1

    open(F, "wb").write(v3(0, 1, 1))                                            # v4 file: both 0
    put(-1, 0, 0)
    prr(1, 1, 9)
    run(LOAD, 0)
    assert prr() == (0, 0, 9) and get() == (0, 1)
    NOW[0] = 100                                                                # and a save writes 28 bytes,
    run(SETTER, 5)                                                              # pinned time 0
    assert file() == v4(5, 1, 1, 0, 0)

    open(F, "wb").write(struct.pack("<4sIiiiII", b"XXXX", 4, 0, 1, 0, 3, 1000))  # wrong magic: nothing
    put(-1, 0, 0)
    prr(0, 0, 0)
    run(LOAD, 0)
    assert prr() == (0, 0, 0) and get() == (-1, 0) and time() == 1


def log_suite():
    """v7: PRR|Log, the game log switch for log-dex (issue #904)."""
    code(7)
    words = {site: patch for site, _, patch in M.SETTINGS[7]}
    assert words[0x109FA60] == (0x52800008,), "EA's info logger reads 0"
    label = struct.pack("<6I", *words[0x3BA008])
    assert label[1:23] == b"PRR|Log (restart):   \0"
    if os.path.exists(F):
        os.remove(F)
    put(-1, 0, 0)
    prr(0, 0, 0)
    log(0)                                                                      # .bss: 0 at start
    assert run(LOAD, 0) == 1 and log() == 1 and prr() == (0, 0, 0)              # no file: ON

    run(LOG_HANDLER, SCREEN)                                                    # ON -> OFF
    assert log() == 0 and file() == v4(-1, 0, 1, 4, 0)
    assert calls[-1] == ("REFRESH", SCREEN)
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")
    put(-1, 0, 0)                                                               # restart: OFF
    log(0)
    assert run(LOAD, 0) == 1 and log() == 0
    run(LOAD, 0)                                                                # the load after a profile save
    assert log() == 0

    run(SETTER, 100)                                                            # other saves keep the bit
    assert file() == v4(100, 0, 1, 4, 0)
    run(HANDLER, SCREEN)
    assert file() == v4(100, 1, 1, 4, 0)
    run(OFF_HANDLER, SCREEN)
    assert file() == v4(100, 1, 1, 5, 0) and prr()[0] == 1
    NOW[0] = 1000
    run(PIN_HANDLER, SCREEN)
    assert file() == v4(100, 1, 1, 7, 1000)
    NOW[0] = 5000                                                               # restart: OFF, pinned
    put(-1, 0, 0)
    prr(0, 0, 0)
    log(1)
    run(LOAD, 0)
    assert log() == 0 and prr() == (1, 1, -4000) and get() == (100, 1)

    run(LOG_HANDLER, SCREEN)                                                    # OFF -> ON
    assert log() == 1 and file() == v4(100, 1, 1, 3, 1000)
    log(0)
    run(LOAD, 0)
    assert log() == 1

    for f, why in ((v4(0, 0, 1, 3, 1000), "v5/v6 file"), (v3(0, 1, 1), "v4 file, 20 bytes"),
                   (v2(0, 1), "v2 file"), (struct.pack("<4sIiiiII", b"XXXX", 4, 0, 1, 0, 7, 1000), "wrong magic")):
        open(F, "wb").write(f)
        put(-1, 0, 0)
        prr(0, 0, 0)
        log(0)
        run(LOAD, 0)
        assert log() == 1, why                                                  # ON

    code(6)                                                                     # v6 code, v7 file with bit 2
    open(F, "wb").write(v4(0, 0, 1, 5, 0))
    put(-1, 0, 0)
    prr(0, 0, 0)
    log(7)
    run(LOAD, 0)
    assert prr()[:2] == (1, 0) and log() == 7, "v6 ignores bit 2 and the log byte"


def stop_at(*addrs):
    """Run until the pc reaches one of addrs; returns it."""
    hit = []

    def h(mu, addr, size, u):
        if addr in addrs:
            hit.append(addr)
            mu.emu_stop()
    hh = mu.hook_add(UC_HOOK_CODE, h)
    return hit, hh


def pick(site, page, new):
    """Run the song site (adrp done: x1 = page) with the byte set to new; x1 after it."""
    music(new)
    mu.reg_write(UC_ARM64_REG_SP, STK - 0x100)
    mu.reg_write(UC_ARM64_REG_X1, page)
    mu.reg_write(UC_ARM64_REG_X8, 0x77770000)
    hit, hh = stop_at(site + 4)
    mu.emu_start(site, site + 0x100)
    mu.hook_del(hh)
    assert hit == [site + 4] and mu.reg_read(UC_ARM64_REG_X8) == 0x77770000
    return mu.reg_read(UC_ARM64_REG_X1)


def race(new, rands):
    """Run the race-music hook; (where it went, the paths queued, random calls)."""
    music(new)
    RANDS[:] = list(rands)
    mu.reg_write(UC_ARM64_REG_SP, STK - 0x100)
    for i in range(19, 30):
        mu.reg_write(getattr(arm64_const, "UC_ARM64_REG_X%d" % i), 0x1000 + i)
    mu.reg_write(UC_ARM64_REG_X19, PLAYER)
    calls.clear()
    hit, hh = stop_at(0x10AF034, 0x10AF0C4)
    mu.emu_start(0x10AF030, 0x10AF200)
    mu.hook_del(hh)
    assert mu.reg_read(UC_ARM64_REG_SP) == STK - 0x100
    assert mu.reg_read(UC_ARM64_REG_X19) == PLAYER
    for i in range(20, 30):
        assert mu.reg_read(getattr(arm64_const, "UC_ARM64_REG_X%d" % i)) == 0x1000 + i, i
    return hit[0], [{M_SONG: "MENU", C_SONG: "CONNECTED"}.get(c[1]) or rstr(c[1]) for c in calls if c[0] == "QUEUE"], \
        len(rands) - len(RANDS)


M_SONG = 0x48DD94                                                  # audio/music/Menu_Music.mp3
OLD_RACE = ["audio/music/2013/" + n + ".mp3" for n in (
    "Cern_Insignificance", "Cut_Copy_Take_Me_Over_Mylo_Remix", "HxdB_3rdeye_Transpacific",
    "Joelistics_Modern_World_Inst", "Johnathan_Boulet_Youre_A_Animal_Inst",
    "Midnight_Juggernauts_Road_To_Recovery_Inst", "Oplympic_Ayers_Lose_You_Inst",
    "Rusko_Everyday_Netsky_Remix", "Strange_Talk_Eskimo_Boy_Inst", "Triage_and_Chewie_Tesseract",
    "Van_She_Strangers_Inst", "Worlds_End_Press_Second_Day_Uptown_Inst")] + ["MENU"]
NEW_RACE = ["CONNECTED"] + ["audio/music/" + n + ".mp3" for n in (
    "Ryan_Kurt_Further", "Ryan_Kurt_Further_Corrupt_Remix", "Ryan_Kurt_Red_Green", "Ryan_Kurt_Strike",
    "Ryan_Kurt_Taplein", "Ryan_Kurt_Taplein_SIPPY_Remix", "Ryan_Kurt_Time", "Ryan_Kurt_Time_RICCI_Remix",
    "Formula_E_EJ_Buenos_Aires", "Formula_E_EJ_Clear_Blue_Sky", "Formula_E_EJ_Ignition")]
C_SONG = 0x48DDAF                                                  # audio/music/Ryan_Kurt_Connected.mp3


def music_suite(version=8):
    """v8/v9: PRR|Old soundtrack (issue #957); v9 also shuffles the new soundtrack."""
    code(version)
    words = {site: patch for site, _, patch in M.SETTINGS[version]}
    label = struct.pack("<9I", *words[0x473990])
    assert label[:34] == b"PRR|Old soundtrack:              \0"
    assert words[0xE33974] == (0x7100055F,), "refresh: cmp w10, #1 (ON at 0)"
    assert words[0x14297C8] == words[0x1429A94] == (0x52800008,), "track load fail reads 0"
    if os.path.exists(F):
        os.remove(F)
    put(-1, 0, 0)
    prr(0, 0, 0)
    log(0)
    music(0)                                                                    # .bss: 0 = old at start
    assert run(LOAD, 0) == 1 and music() == 0 and log() == 1                    # no file: old (ON)

    run(MUSIC_HANDLER, SCREEN)                                                  # old -> new
    assert music() == 1 and file() == v4(-1, 0, 1, 8, 0)
    assert calls[-1] == ("REFRESH", SCREEN)
    assert [c[0] for c in calls].index("FCLOSE") < [c[0] for c in calls].index("REFRESH")
    put(-1, 0, 0)                                                               # restart: new
    music(0)
    assert run(LOAD, 0) == 1 and music() == 1
    run(LOAD, 0)                                                                # the load after a profile save
    assert music() == 1

    run(SETTER, 100)                                                            # other saves keep the bit
    assert file() == v4(100, 0, 1, 8, 0)
    run(LOG_HANDLER, SCREEN)
    assert file() == v4(100, 0, 1, 12, 0) and log() == 0
    run(OFF_HANDLER, SCREEN)
    assert file() == v4(100, 0, 1, 13, 0)
    run(MUSIC_HANDLER, SCREEN)                                                  # new -> old
    assert music() == 0 and file() == v4(100, 0, 1, 5, 0)
    music(1)
    run(LOAD, 0)
    assert music() == 0 and log() == 0 and prr()[0] == 1

    for f, why in ((v4(0, 0, 1, 7, 1000), "v5-v7 file"), (v3(0, 1, 1), "v4 file, 20 bytes"),
                   (v2(0, 1), "v2 file"), (struct.pack("<4sIiiiII", b"XXXX", 4, 0, 1, 0, 8, 1000), "wrong magic")):
        open(F, "wb").write(f)
        put(-1, 0, 0)
        music(1)
        run(LOAD, 0)
        assert music() == 0, why                                                # old (ON)

    code(7)                                                                     # v7 code, v8 file with bit 3
    open(F, "wb").write(v4(0, 0, 1, 9, 0))
    put(-1, 0, 0)
    prr(0, 0, 0)
    music(7)
    run(LOAD, 0)
    assert prr()[:2] == (1, 0) and music() == 7, "v7 ignores bit 3 and the soundtrack byte"

    code(version)                                                               # the screen songs
    assert pick(0x10B3A64, 0x3BA000, 0) == M_SONG                               # garage, old: the menu song
    assert pick(0x10B3A64, 0x3BA000, 1) == 0x3BAF39                             # garage, new: Garage_Music
    assert pick(0x10B3B04, 0x420000, 0) == 0x420723                             # loading, old: LoadingScreen
    assert rstr(pick(0x10B3B04, 0x420000, 1)) == "audio/music/LoadingScreen_EA.mp3"
    assert rstr(pick(0x10B3C74, 0x431000, 0)) == "audio/music/2013/IntroCinematic.mp3"
    assert pick(0x10B3C74, 0x431000, 1) == 0x43178D                             # intro film, new: EA's

    if version == 8:
        to, queued, n = race(1, [5])                                            # new: the game's own shuffle
        assert to == 0x10AF034 and queued == [] and n == 1
    else:
        to, queued, n = race(1, [0] * 11)                                       # new: all 12, j = 0 every time
        assert to == 0x10AF0C4 and n == 11 and len(queued) == 12 and sorted(queued) == sorted(NEW_RACE)
        expect = list(range(12))
        for i in range(11, 0, -1):
            expect[i], expect[0] = expect[0], expect[i]
        assert queued == [NEW_RACE[k] for k in expect]
        to, queued2, n = race(1, [7, 3, 10, 2, 9, 1, 0, 5, 4, 6, 8])            # another race, another order
        assert to == 0x10AF0C4 and sorted(queued2) == sorted(NEW_RACE) and queued2 != queued
    to, queued, n = race(0, [0] * 12)                                           # old: j = 0 every time
    assert to == 0x10AF0C4 and n == 12 and sorted(queued) == sorted(OLD_RACE) and len(queued) == 13
    expect = list(range(13))
    for i in range(12, 0, -1):
        expect[i], expect[0] = expect[0], expect[i]
    assert queued == [OLD_RACE[k] for k in expect]
    to, queued2, n = race(0, [7, 3, 11, 2, 9, 1, 0, 5, 4, 6, 8, 10])            # another order, same songs
    assert to == 0x10AF0C4 and sorted(queued2) == sorted(OLD_RACE) and queued2 != queued
    music(0)


for version in (9, 8, 7, 6, 5, 4, 3, 2):
    log(1)
    music(0)
    suite(version)
for version in (4, 5, 6, 7, 8, 9):
    log(1)
    time_suite(version)
prr_suite()
log(1)
prr_suite(7)
log(1)
prr_suite(8)
log(1)
prr_suite(9)
log_suite()
music_suite(8)
music_suite(9)

code(4)                                                                         # v4 code, v5 file
open(F, "wb").write(v4(100, 1, 0, 3, 1000))
put(-1, 0, 1)
prr(0, 0, 0)
assert run(LOAD, 0) == 1 and get() == (100, 1) and time() == 0 and prr() == (0, 0, 0)

code(3)                                                                         # v3 code, v4 file
open(F, "wb").write(v3(100, 1, 0))
put(-1, 0, 1)
assert run(LOAD, 0) == 1 and get() == (100, 1) and time() == 1
code(1)                                                                         # v1 code, v2 and v4 files
for f in (v2(100, 1), v3(100, 1, 0)):
    open(F, "wb").write(f)
    put(-1, 0)
    assert run(LOAD, 0) == 1 and get() == (100, 0)
print("all checks passed")
