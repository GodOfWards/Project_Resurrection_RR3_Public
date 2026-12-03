#!/usr/bin/env python3
"""Checks part `settings` v9..v12 of ios/tools/rr3_ios_debug_menu.py v1.12
(PRR|Old soundtrack, issue #957; the iOS port of Android rr3_debug_menu.py
settings v8 and v9) in an arm64 emulator (unicorn), on i00's own code
(words read from the decrypted 14.0.1 executable, md5 07616e0d..., written
below), with the game's functions it calls done in Python. No game file
needed; with RR3_IOS_I00 set to the i00 executable the embedded words are
compared with it.

- the code: what ios/tools/asm/rr3_ios_debug_menu_music.s builds (when
  llvm-mc, ld.lld and llvm-objcopy are installed), in its slots
  (0x102b518b0..0x102b51c00, 0x102b4fc80..0x102b50000 with the last word
  zero, 0x102b50980..0x102b50c00); the sites' original words are i00's;
- the switch (v9, v11; v10 and v12 with rr3_ios_graphics.py's code too),
  through the settings code of rr3_ios_debug_menu_settings_test.py: no
  file = old soundtrack (byte 0); entry 216's handler (i00's 0x1002b9090)
  flips the byte, writes flags bit 4 and calls the refresh with the cheat
  screen; a restart + load brings it back; saves from the other toggles keep
  the bit; a wrong magic or a v4 (20-byte) file gives old; v7 code ignores
  bit 4; with graphics, bits 2, 3 and 4 are saved and loaded together;
- the screen songs (i00's garage, loading and intro film sequences): the
  queue call gets the right path for both soundtracks, x0, x8 and s0 as on
  i00;
- the race music (i00's 0x100077c84..0x100077d24: the gains' memcpy, the
  shuffle, three queue calls, the play call): unpatched and with the new
  soundtrack on v9/v10 the same queue as i00 for the same random numbers;
  with the old soundtrack all 13 old songs once each, in the Fisher-Yates
  order of the random numbers, gain 1.0; on v11/v12 the new soundtrack
  queues EA's 12 songs the same way; then the play call; x19..x29 and sp
  as on i00.
It does not show what the iPhone's music player does with 12 or 13 queued
songs, or that the served files are on the phone; only a test there does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_debug_menu_music_test.py (needs unicorn)
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_ios_debug_menu as M  # noqa: E402
import rr3_ios_graphics as G  # noqa: E402
import rr3_ios_debug_menu_settings_test as ST  # noqa: E402  (its emulator, stubs and file)
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402

mu = ST.mu
ASM = os.path.join(HERE, "..", "asm", "rr3_ios_debug_menu_music.s")
# i00's own code and data (read from the decrypted 14.0.1 executable, md5 07616e0d...)
I00 = {
    0x100077C84: bytes.fromhex(   # race music: gains' memcpy, shuffle of the 3 songs, 3 queue calls, play
        "6116019021400e91e05301918201805252ea8794e9daff9708000012b64301d1c95a68f8a9831bf8d45a28f8"
        "e3daff97685595524855b572087ca89b08fd61d30805080b0800084bc95a68f8a9031cf8d55a28f8a1035bf8"
        "e05740bd68a640f9081940f96022059100013fd6a1835bf8e05b40bd68a640f9081940f96022059100013fd6"
        "a1035cf8e05f40bd68a640f9081940f96022059100013fd6602205912bfb2294"),
    0x1002B9090: bytes.fromhex("c87c019008a13b91090140392901005209010039dccb0014"),   # entry 216 handler
    0x10007C0F8: bytes.fromhex("68a640f9081940f9212701f021d43d916022059100102e1e00013fd6"),   # garage
    0x10007C190: bytes.fromhex("68a640f9081940f9212701f021b43e916022059100102e1e00013fd6"),   # loading
    0x10007C254: bytes.fromhex("68a640f9081940f9212701f021383f916022059100102e1e00013fd6"),   # intro film
    0x102563F75: b"audio/music/Garage_Music.mp3\0audio/music/Menu_Music.mp3\0audio/music/LoadingScreen.mp3"
                 b"\0\0\0\0audio/music/IntroCinematic.mp3\0audio/music/Ryan_Kurt_Connected.mp3\0",
    0x102343390: struct.pack("<3f", 1.0, 1.0, 1.0),                                   # the 3 race gains
    0x1006649F4: bytes.fromhex("08a17b39"), 0x100664CC8: bytes.fromhex("08a17b39"),   # track-load readers
    0x1002ED0AC: bytes.fromhex("3f010071"),                                           # refresh compare
    0x102587F77: b"System|Simulate Track Load Fail: \0",
}
GARAGE, MENU, LOADING, INTRO, CONNECTED = 0x102563F75, 0x102563F92, 0x102563FAD, 0x102563FCE, 0x102563FED
MEMCPY, RAND, PLAY = 0x1022725DC, 0x10006E83C, 0x1009369D0
QUEUE, OBJ, VT = 0x5D000000, 0x5E000000, 0x5E100000
BYTE = M.SOUNDTRACK_FLAG
H216, REFRESH = 0x1002B9090, ST.REFRESH
OLD = ["audio/music/2013/" + n + ".mp3" for n in (
    "Cern_Insignificance", "Cut_Copy_Take_Me_Over_Mylo_Remix", "HxdB_3rdeye_Transpacific",
    "Joelistics_Modern_World_Inst", "Johnathan_Boulet_Youre_A_Animal_Inst",
    "Midnight_Juggernauts_Road_To_Recovery_Inst", "Oplympic_Ayers_Lose_You_Inst", "Rusko_Everyday_Netsky_Remix",
    "Strange_Talk_Eskimo_Boy_Inst", "Triage_and_Chewie_Tesseract", "Van_She_Strangers_Inst",
    "Worlds_End_Press_Second_Day_Uptown_Inst")] + ["audio/music/Menu_Music.mp3"]
NEW = ["audio/music/" + n + ".mp3" for n in (
    "Ryan_Kurt_Connected", "Ryan_Kurt_Further", "Ryan_Kurt_Further_Corrupt_Remix", "Ryan_Kurt_Red_Green",
    "Ryan_Kurt_Strike", "Ryan_Kurt_Taplein", "Ryan_Kurt_Taplein_SIPPY_Remix", "Ryan_Kurt_Time",
    "Ryan_Kurt_Time_RICCI_Remix", "Formula_E_EJ_Buenos_Aires", "Formula_E_EJ_Clear_Blue_Sky",
    "Formula_E_EJ_Ignition")]


def asm_check():
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if not all(tools):
        print("  asm: llvm-mc / ld.lld / llvm-objcopy not installed, rebuild check skipped")
        return
    syms = dict(SOUNDTRACK=BYTE, RAND=RAND, FILL_BACK=0x102B51798, LOAD_BACK=0x102B51744,
                RAND_BACK=0x100077C9C, RACE_PLAY=0x100077D20, GARAGE_SONG=GARAGE, MENU_SONG=MENU,
                LOADING_SONG=LOADING, INTRO_SONG=INTRO, CONNECTED_SONG=CONNECTED)
    with tempfile.TemporaryDirectory() as t:
        for sh in (0, 1):
            o, e = os.path.join(t, f"m{sh}.o"), os.path.join(t, f"m{sh}.elf")
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", f"--defsym=SHUFFLE={sh}", ASM, "-o", o],
                           check=True)
            subprocess.run([tools[1], f"-Ttext={M.MUSIC_CAVE:#x}", f"--section-start=.songs={M.SONGS_CAVE:#x}",
                            f"--section-start=.songs_new={M.NEW_SONGS_CAVE:#x}", "-e", "music_fill", "-o", e, o]
                           + [f"--defsym={k}={v:#x}" for k, v in syms.items()], check=True)
            out = {}
            for sec in (".text", ".songs", ".songs_new"):
                b = os.path.join(t, sec)
                subprocess.run([tools[2], "-O", "binary", f"--only-section={sec}", e, b], check=True)
                out[sec] = open(b, "rb").read()
            assert out[".text"].ljust(344, b"\0") == M.MUSIC_CODE[bool(sh)], f"asm SHUFFLE={sh}: .text differs"
            assert out[".songs"] == M.SONGS, f"asm SHUFFLE={sh}: .songs differs"
            assert out[".songs_new"] == (M.NEW_SONGS if sh else b""), f"asm SHUFFLE={sh}: .songs_new differs"
    print("  asm: the embedded code is what the asm file builds")


def i00_check():
    exe = os.environ.get("RR3_IOS_I00")
    if not exe:
        print("  i00: RR3_IOS_I00 not set, the embedded words are not compared with the executable")
        return
    d = open(exe, "rb").read()
    for a, b in I00.items():
        assert d[a - 0x100000000:a - 0x100000000 + len(b)] == b, hex(a)
    for v in M.SETTINGS_SOUNDTRACK:
        for a, o, _ in M.SETTINGS[v]:
            assert d[a - 0x100000000:a - 0x100000000 + len(o)] == o, (v, hex(a))
    print("  i00: the embedded words and every original are i00's")


def tool_check():
    for a, o, n in M.MUSIC_SITES:
        if a in I00:
            assert I00[a][:len(o)] == o, hex(a)
        for b, w in I00.items():
            if b <= a < b + len(w) and b != a:
                assert w[a - b:a - b + len(o)] == o, hex(a)
    assert M.SONGS_CAVE + len(M.SONGS) <= M.SONGS_END - 4 and M.NEW_SONGS_CAVE + len(M.NEW_SONGS) <= M.NEW_SONGS_END
    assert M.MUSIC_CAVE + 344 <= M.MUSIC_END == 0x102B51C00 and M.MUSIC_CAVE >= M.SETTINGS_V5_CAVE + 684


# --- emulator set-up (on ST's unicorn instance) -----------------------------------------------
_mapped = set()


def mapr(a, n=1):
    for p in range(a & ~0xFFF, (a + n + 0xFFF) & ~0xFFF, 0x1000):
        if p not in _mapped:
            try:
                mu.mem_map(p, 0x1000)
            except Exception:   # already mapped by ST
                pass
            _mapped.add(p)


for a, b in I00.items():
    mapr(a, len(b))
for v in M.SETTINGS_SOUNDTRACK:
    for a, o, _ in M.SETTINGS[v]:
        mapr(a, len(o))
mapr(G.CAVE, G.CAVE_END - G.CAVE)
mapr(0x10332F700, 0x20)
for a in (QUEUE, MEMCPY, RAND, PLAY):
    mapr(a, 4)
    mu.mem_write(a, struct.pack("<I", 0xD65F03C0))
mu.mem_map(OBJ, 0x1000)
mu.mem_map(VT, 0x1000)
mu.mem_map(0x5F000000, 0x1000)                 # the track's 3 song strings (TSTR)
mu.mem_write(OBJ + 0x148, struct.pack("<Q", VT))
mu.mem_write(VT + 0x30, struct.pack("<Q", QUEUE))
queued, randoms, plays = [], [], []


def hook(mu, addr, size, u):
    x0 = mu.reg_read(R.UC_ARM64_REG_X0)
    if addr == QUEUE:
        s0 = struct.unpack("<f", struct.pack("<I", mu.reg_read(R.UC_ARM64_REG_S0) & 0xFFFFFFFF))[0]
        queued.append((x0, ST.rstr(mu.reg_read(R.UC_ARM64_REG_X1)), s0))
    elif addr == RAND:
        mu.reg_write(R.UC_ARM64_REG_X0, randoms.pop(0))
    elif addr == MEMCPY:
        n = mu.reg_read(R.UC_ARM64_REG_X2)
        mu.mem_write(x0, bytes(mu.mem_read(mu.reg_read(R.UC_ARM64_REG_X1), n)))
    elif addr == PLAY:
        plays.append(x0)


mu.hook_add(UC_HOOK_CODE, hook)


def install(v):
    """i00's words, then settings v (ST.install writes its sites over them; v10/v12 with graphics)."""
    for a, b in I00.items():
        mu.mem_write(a, b)
    for vv in M.SETTINGS_SOUNDTRACK:                  # the other revisions' bytes back to i00's
        for a, o, _ in M.SETTINGS[vv]:
            mu.mem_write(a, o)
    mu.mem_write(G.CAVE, bytes(G.CAVE_END - G.CAVE))
    ST.install(v) if v else mu.ctl_flush_tb()
    if v in M.SETTINGS_GRAPHICS:
        for a, _, n in G.SITES:
            if G.CAVE <= a < G.CAVE_END:
                mu.mem_write(a, n)
        mu.ctl_flush_tb()


def byte():
    return mu.mem_read(BYTE, 1)[0]


def flags():
    return struct.unpack("<I", open(ST.F, "rb").read()[20:24])[0]


# --- the switch -------------------------------------------------------------------------------
def switch(v):
    install(v)
    if os.path.exists(ST.F):
        os.remove(ST.F)
    mu.mem_write(BYTE, b"\x05")
    assert ST.run(ST.LOAD, 1) == 1 and byte() == 0, f"v{v}: no file = old soundtrack"
    ST.run(H216, ST.SCREEN)                                       # tap: old -> new
    assert byte() == 1 and flags() & 0x10, f"v{v}: tap writes bit 4"
    assert ("REFRESH", ST.SCREEN) == ST.calls[-1], ST.calls
    mu.mem_write(BYTE, b"\0")                                     # restart
    ST.run(ST.LOAD, 1)
    assert byte() == 1, f"v{v}: new survives a restart"
    ST.run(ST.HANDLER, ST.SCREEN)                                 # another toggle keeps the bit
    ST.run(ST.SETTER, 100)
    assert flags() & 0x10, f"v{v}: other saves keep bit 4"
    ST.run(H216, ST.SCREEN)                                       # new -> old
    assert byte() == 0 and not flags() & 0x10
    mu.mem_write(BYTE, b"\x01")
    ST.run(ST.LOAD, 1)
    assert byte() == 0, f"v{v}: old survives a restart"
    for body, why in ((ST.rec(0, 1, 1, 5, 0x10).replace(b"RRDM", b"XXXX"), "wrong magic"),
                      (ST.rec(0, 1, 1), "v4 file (20 bytes)")):
        open(ST.F, "wb").write(body)
        mu.mem_write(BYTE, b"\x01")
        ST.run(ST.LOAD, 1)
        assert byte() == 0, f"v{v}: {why} gives old"
    open(ST.F, "wb").write(ST.rec(0, 1, 1, 5, 0x13))              # Offline, Pin date, new soundtrack
    ST.run(ST.LOAD, 1)
    assert byte() == 1 and mu.mem_read(ST.OFFL, 1)[0] == 1 and mu.mem_read(ST.PIN, 1)[0] == 1
    if v in M.SETTINGS_GRAPHICS:                                  # graphics bits 2, 3 next to bit 4
        mu.mem_write(0x10332F700, b"\x01")
        mu.mem_write(0x10332F710, b"\x01")
        ST.run(ST.SETTER, 0)
        assert flags() & 0x1C == 0x1C, hex(flags())
        mu.mem_write(0x10332F700, b"\0")
        mu.mem_write(0x10332F710, b"\0")
        mu.mem_write(BYTE, b"\0")
        ST.run(ST.LOAD, 1)
        assert (mu.mem_read(0x10332F700, 1)[0], mu.mem_read(0x10332F710, 1)[0], byte()) == (1, 1, 1)


def v7_ignores_bit4():
    install(7)
    open(ST.F, "wb").write(ST.rec(0, 1, 1, 5, 0x10))
    mu.mem_write(BYTE, b"\0")
    ST.run(ST.LOAD, 1)
    assert byte() == 0, "v7 code reads no bit 4"
    ST.run(ST.SETTER, 0)
    assert not flags() & 0x10, "v7 code writes no bit 4"


# --- the screen songs -------------------------------------------------------------------------
def screen(start, v, new):
    install(v)
    mu.mem_write(BYTE, bytes([new]))
    queued.clear()
    mu.reg_write(R.UC_ARM64_REG_X19, OBJ)
    mu.reg_write(R.UC_ARM64_REG_X30, 0x1234)
    mu.reg_write(R.UC_ARM64_REG_SP, ST.STK - 0x100)
    mu.emu_start(start, start + 0x1C)
    (x0, path, s0), = queued
    assert x0 == OBJ + 0x148 and s0 == 1.0
    return path


# --- the race music ---------------------------------------------------------------------------
RACE, RACE_END = 0x100077C84, 0x100077D28
TRACK = ["audio/music/Track_A.mp3", "audio/music/Track_B.mp3", "audio/music/Track_C.mp3"]
TSTR = 0x5F000000


def race(v, new, rnd):
    install(v)
    mu.mem_write(BYTE, bytes([new]))
    queued.clear()
    plays.clear()
    randoms[:] = list(rnd)
    sp = ST.STK - 0x1000
    x29 = sp + 0xB0
    ptr = []
    for i, s in enumerate(TRACK):
        mu.mem_write(TSTR + 0x40 * i, s.encode() + b"\0")
        ptr.append(TSTR + 0x40 * i)
    mu.mem_write(x29 - 0x50, struct.pack("<3Q", *ptr))
    regs = {i: 0x7000 + i for i in range(19, 29)}
    regs.update({19: OBJ, 20: ptr[1], 21: ptr[2]})
    for i, val in regs.items():
        mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), val)
    mu.reg_write(R.UC_ARM64_REG_X29, x29)
    mu.reg_write(R.UC_ARM64_REG_SP, sp)
    mu.emu_start(RACE, RACE_END)
    assert mu.reg_read(R.UC_ARM64_REG_SP) == sp and mu.reg_read(R.UC_ARM64_REG_X29) == x29
    for i in (19, 20, 21, 25, 26, 27, 28):        # x22..x24 are the function's own; x25..x27 ours to keep
        assert mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}")) == regs[i], f"x{i}"
    assert plays == [OBJ + 0x148], plays
    assert all(q[0] == OBJ + 0x148 and q[2] == 1.0 for q in queued)
    return [q[1] for q in queued], randoms


def fisher_yates(lst, rnd):
    a, r = list(lst), list(rnd)
    for i in range(len(a) - 1, 0, -1):
        j = r.pop(0) % (i + 1)
        a[i], a[j] = a[j], a[i]
    return a


def main():
    asm_check()
    i00_check()
    tool_check()
    for v in M.SETTINGS_SOUNDTRACK:
        switch(v)
    v7_ignores_bit4()
    for v in M.SETTINGS_SOUNDTRACK:
        assert screen(0x10007C0F8, v, 0) == "audio/music/Menu_Music.mp3"
        assert screen(0x10007C0F8, v, 1) == "audio/music/Garage_Music.mp3"
        assert screen(0x10007C190, v, 0) == "audio/music/LoadingScreen.mp3"
        assert screen(0x10007C190, v, 1) == "audio/music/LoadingScreen_EA.mp3"
        assert screen(0x10007C254, v, 0) == "audio/music/2013/IntroCinematic.mp3"
        assert screen(0x10007C254, v, 1) == "audio/music/IntroCinematic.mp3"
    for start, want in ((0x10007C0F8, "audio/music/Garage_Music.mp3"), (0x10007C190, "audio/music/LoadingScreen.mp3"),
                        (0x10007C254, "audio/music/IntroCinematic.mp3")):
        assert screen(start, 0, 0) == want, "i00"
    seqs = [[7, 1], [0, 0], [0xFFFFFFFF, 12345]]
    for rnd in seqs:
        base, left = race(0, 0, rnd)
        assert sorted(base) == sorted(TRACK) and not left
        for v in (9, 10):
            assert race(v, 1, rnd) == (base, []), f"v{v} new = i00"
    long = [[(i * 2654435761) & 0xFFFFFFFF for i in range(1, 20)], [0] * 19, [0xFFFFFFFF - i for i in range(19)]]
    orders = set()
    for v in M.SETTINGS_SOUNDTRACK:
        for rnd in long:
            got, left = race(v, 0, rnd)
            assert got == fisher_yates(OLD, rnd) and sorted(got) == sorted(OLD), f"v{v} old"
            assert len(left) == len(rnd) - 12
            orders.add(tuple(got))
            if v in (11, 12):
                got, left = race(v, 1, rnd)
                assert got == fisher_yates(NEW, rnd) and sorted(got) == sorted(NEW), f"v{v} new"
                assert len(left) == len(rnd) - 11
    assert len(orders) == 3, "different random numbers give different orders"
    print("rr3_ios_debug_menu_music_test: all checks passed")


if __name__ == "__main__":
    main()
