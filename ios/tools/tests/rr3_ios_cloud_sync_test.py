#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_cloud_sync.py v1.0 (the iOS port of
tools/rr3_cloud_sync.py v1, issue #1097, part 1 of #979) on a synthetic
file, then runs i00's own code (words read from the decrypted 14.0.1
executable, written below) in an arm64 emulator (unicorn), unpatched and
patched. No game file needed.

- the tool: i00 bytes read as original; patching gives
  'cloud-sync=timer+pause' (each part alone: 'cloud-sync=timer',
  'cloud-sync=pause', changing only its own bytes); patching again is
  fine; --restore gives the original bytes back; a file with a site
  overwritten is refused; the hook reaches the cave; the cave stays in
  its slot 0x101bec80c..0x101bec940; the embedded code is what the asm
  file builds (when llvm-mc, ld.lld and llvm-objcopy are installed); no
  byte is shared with another iOS tool (every tool of rr3_ios_build.TOOLS
  patched with its defaults on one synthetic file);
- emulator, timer: QueueUpload's interval check 0x1017021e8..0x101702208
  goes ahead 14,400 s after the last upload and not at 14,399 once
  patched (i00: 43,200 / 43,199);
- emulator, pause: applicationWillResignActive: 0x10092cf30 with its two
  Objective-C calls stubbed (the second returns a pointer to the game
  object) and fakes for the pause save 0x10008f2f4, Cloudcell::Instance,
  its vfuncs 0x50 (GSM) and 0x168 (clock), GSM's QueueUpload (vfunc 0x38)
  and the sync wrapper ([cc+0x1c8], vfunc 0x20):
  - i00 and patched: the pause save runs once with x0 = the game object;
  - i00: nothing else is called;
  - patched: 299 s or less since the last upload ([gsm+0x110]) -> no
    upload; 300 s or more -> QueueUpload(gsm, 1, 1, 0, 1, x5) with x5 an
    empty std::function (pointer at +0x18 zero), after the save, then
    QueueSync on the wrapper; QueueUpload refused -> no sync; no
    Cloudcell, no GSM or no wrapper -> the calls that need it are
    skipped; no delegate object -> nothing at all;
  - always back at the delegate's caller with sp, x19..x29 kept although
    the stubs clobber x0..x18.
It does not run on an iPhone; only a test there does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_cloud_sync_test.py (needs unicorn)
"""
import argparse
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
sys.path.insert(0, os.path.join(HERE, "..", "mods"))
import ios_test_util as u  # noqa: E402
import rr3_ios_common as c  # noqa: E402
import rr3_ios_cloud_sync as T  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as A  # noqa: E402

ASM = os.path.join(HERE, "..", "asm", "rr3_ios_cloud_sync.s")
# i00's own code (read from the decrypted 14.0.1 executable, md5 07616e0d...)
DELEGATE = 0x10092CF30                     # -[... applicationWillResignActive:]
DELEGATE_CODE = bytes.fromhex(
    "f44fbea9fd7b01a9fd430091f30300aa000840f902008052263f6594600a40f9bca86594a00000b4000040f9fd7b41a9"
    "f44fc2a8e488dd17fd7b41a9f44fc2a8c0035fd6")
OBJC_1, OBJC_2 = 0x10227CBE0, 0x102297240  # the delegate's two calls (stubbed)
CHECK = 0x1017021E8                        # QueueUpload: ldr w8,[x19,#0x110] .. b.pl
CHECK_CODE = bytes.fromhex("681241b9091895520801090b0101631e0020611e65000054")
GO, REFUSE = 0x101702208, 0x101702200      # b.pl target / fall-through
assert DELEGATE_CODE[T.PAUSE - DELEGATE:T.PAUSE - DELEGATE + 4] == T.PAUSE_I00
assert CHECK_CODE[T.TIMER - CHECK:T.TIMER - CHECK + 4] == T.TIMER_I00

DATA, STK = 0x20000000, 0x20200000
SELF, WRAP, GAME = DATA, DATA + 0x100, DATA + 0x200
CC, GSM, SYNC = DATA + 0x1000, DATA + 0x2000, DATA + 0x3000
CC_VT, GSM_VT, SYNC_VT = DATA + 0x4000, DATA + 0x4800, DATA + 0x5000
F_GSM, F_CLOCK, F_UPLOAD, F_SYNC = 0x30000000, 0x30000100, 0x30000200, 0x30000300
RET = 0x30001000                           # the delegate's caller
X = lambda i: getattr(A, f"UC_ARM64_REG_X{i}")  # noqa: E731
EXTRA = {                                   # options some tools need (as in ios/tools/README.md)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "15"],
}


def mapped(mu, addrs):
    for p in sorted({a & ~0xFFFF for a in addrs}):
        mu.mem_map(p, 0x10000)


def clobber(m):
    for i in range(1, 19):
        m.reg_write(X(i), 0xBAD00000 + i)


def timer_run(patched, elapsed):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mapped(mu, [CHECK, DATA])
    mu.mem_write(CHECK, CHECK_CODE)
    if patched:
        mu.mem_write(T.TIMER, T.TIMER_V1)
    mu.mem_write(GSM + 0x110, struct.pack("<I", 1_000_000))
    mu.reg_write(X(19), GSM)
    mu.reg_write(A.UC_ARM64_REG_D0, struct.unpack("<Q", struct.pack("<d", 1_000_000.0 + elapsed))[0])
    mu.emu_start(CHECK, 0, count=len(CHECK_CODE) // 4)
    return mu.reg_read(A.UC_ARM64_REG_PC) == GO


def timer_test():
    for patched, n in ((False, 43200), (True, 14400)):
        assert timer_run(patched, n) and not timer_run(patched, n - 1), (patched, n)
    print("  timer: QueueUpload goes ahead after 14,400 s patched (43,200 s on i00), not a second before")


def pause_run(patched, elapsed=600, cc=True, gsm=True, wrap=True, upload_ok=True, delegate=True):
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mapped(mu, [DELEGATE, T.PAUSE_SAVE, T.CAVE, T.TIMER, T.CC_INSTANCE, OBJC_1, OBJC_2, DATA, CC_VT, STK,
                F_GSM, RET])
    mu.mem_write(DELEGATE, DELEGATE_CODE)
    if patched:
        for part in T.PARTS.values():
            for a, _, new in part.sites:
                mu.mem_write(a, new)
    mu.mem_write(SELF + 0x10, struct.pack("<Q", WRAP if delegate else 0))
    mu.mem_write(WRAP, struct.pack("<Q", GAME))
    mu.mem_write(T.CC_INSTANCE, struct.pack("<Q", CC if cc else 0))
    mu.mem_write(CC, struct.pack("<Q", CC_VT))
    mu.mem_write(CC + 0x1C8, struct.pack("<Q", SYNC if wrap else 0))
    mu.mem_write(CC_VT + 0x50, struct.pack("<Q", F_GSM))
    mu.mem_write(CC_VT + 0x168, struct.pack("<Q", F_CLOCK))
    mu.mem_write(GSM, struct.pack("<Q", GSM_VT))
    mu.mem_write(GSM + 0x110, struct.pack("<I", 1_000_000))
    mu.mem_write(GSM_VT + 0x38, struct.pack("<Q", F_UPLOAD))
    mu.mem_write(SYNC, struct.pack("<Q", SYNC_VT))
    mu.mem_write(SYNC_VT + 0x20, struct.pack("<Q", F_SYNC))
    sp = STK + 0x8000
    mu.mem_write(sp - 0x100, b"\xAA" * 0x100)       # stale stack under sp
    mu.reg_write(A.UC_ARM64_REG_SP, sp)
    for i in range(19, 30):
        mu.reg_write(X(i), 0x5A5A0000 + i)
    mu.reg_write(X(0), SELF)
    mu.reg_write(X(30), RET)
    calls = []

    def ret(m, x0=None):
        clobber(m)
        if x0 is not None:
            m.reg_write(X(0), x0)
        m.reg_write(A.UC_ARM64_REG_PC, m.reg_read(X(30)))

    def hook(m, addr, size, _):
        if addr == OBJC_1:
            ret(m)
        elif addr == OBJC_2:                     # x0 = [self+0x10]: WRAP, or 0 without one
            ret(m, m.reg_read(X(0)))
        elif addr == T.PAUSE_SAVE:
            calls.append(("save", m.reg_read(X(0))))
            ret(m, 0xDEAD)
        elif addr == F_GSM:
            assert m.reg_read(X(0)) == CC
            calls.append(("gsm",))
            ret(m, GSM if gsm else 0)
        elif addr == F_CLOCK:
            assert m.reg_read(X(0)) == CC
            calls.append(("clock",))
            ret(m)
            m.reg_write(A.UC_ARM64_REG_D0,
                        struct.unpack("<Q", struct.pack("<d", 1_000_000.0 + elapsed))[0])
        elif addr == F_UPLOAD:
            x5 = m.reg_read(X(5))
            fn_ptr = struct.unpack("<Q", m.mem_read(x5 + 0x18, 8))[0]
            calls.append(("upload", m.reg_read(X(0)), *[m.reg_read(X(i)) & 0xFFFFFFFF for i in (1, 2, 3, 4)],
                          fn_ptr))
            ret(m, 1 if upload_ok else 0)
        elif addr == F_SYNC:
            calls.append(("sync", m.reg_read(X(0))))
            ret(m)
        elif addr == RET:
            calls.append(("back", m.reg_read(A.UC_ARM64_REG_SP), [m.reg_read(X(i)) for i in range(19, 30)]))
            m.emu_stop()
    mu.hook_add(UC_HOOK_CODE, hook)
    mu.emu_start(DELEGATE, 0, count=2000)
    back = calls.pop()
    assert back[0] == "back" and back[1] == sp and back[2] == [0x5A5A0000 + i for i in range(19, 30)], back
    return calls


def pause_test():
    save = [("save", GAME)]
    upload = [("upload", GSM, 1, 1, 0, 1, 0)]
    assert pause_run(False) == save
    assert pause_run(False, delegate=False) == [] and pause_run(True, delegate=False) == []
    assert pause_run(True, elapsed=299) == save + [("gsm",), ("clock",)]
    assert pause_run(True, elapsed=0) == save + [("gsm",), ("clock",)]
    for el in (300, 600, 43200):
        assert pause_run(True, elapsed=el) == save + [("gsm",), ("clock",)] + upload + [("sync", SYNC)], el
    assert pause_run(True, upload_ok=False) == save + [("gsm",), ("clock",)] + upload
    assert pause_run(True, wrap=False) == save + [("gsm",), ("clock",)] + upload
    assert pause_run(True, gsm=False) == save + [("gsm",)]
    assert pause_run(True, cc=False) == save
    print("  pause: save as i00; then upload + sync after 300 s or more (none within 299 s); refused "
          "upload, no Cloudcell / GSM / wrapper skip what needs them; back to the caller, registers kept")


def tool_test():
    u.round_trip(T, u.args(), "cloud-sync=timer+pause")
    u.foreign(T)
    for part in T.PARTS:
        d = c.fake([T])
        orig = bytes(d)
        c.patch(T, d, [part], u.args())
        assert c.contents(T, d) == f"cloud-sync={part}"
        changed = {i for i in range(len(d)) if d[i] != orig[i]}
        own = {c.off(a) + k for a, _, new in T.PARTS[part].sites for k in range(len(new))}
        assert changed <= own, part
    w = struct.unpack("<I", T.PAUSE_V1)[0]
    assert w >> 26 == 0x05 and T.PAUSE + (((w & 0x3FFFFFF) ^ 0x2000000) - 0x2000000) * 4 == T.CAVE
    assert T.CAVE == 0x101BEC80C and T.CAVE + len(T.CODE) <= T.CAVE_END == 0x101BEC940
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if all(tools):
        with tempfile.TemporaryDirectory() as tmp:
            o, e, bn = (os.path.join(tmp, n) for n in ("s.o", "s.elf", "s.bin"))
            subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", ASM, "-o", o], check=True)
            subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", f"--defsym=PAUSE_SAVE={T.PAUSE_SAVE:#x}",
                            f"--defsym=CC_INSTANCE={T.CC_INSTANCE:#x}", "-e", "cloud_sync", "-o", e, o],
                           check=True)
            subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
            assert open(bn, "rb").read() == T.CODE, "asm != embedded code"
    else:
        print("  (llvm-mc / ld.lld / llvm-objcopy missing: asm build not checked)")
    print("  tool: round trip, each part alone, foreign bytes refused, hook -> cave, asm = embedded code")


def overlap_test():
    """Every other iOS tool patched with its defaults: our bytes stay ours, theirs stay theirs."""
    import rr3_ios_build as B
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS, "rr3_ios_cloud_sync missing from rr3_ios_build.TOOLS"
    d = c.fake(B.TOOLS)
    skipped = []
    for t in others:
        ap = argparse.ArgumentParser()
        if hasattr(t, "add_args"):
            t.add_args(ap)
        ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
        a = ap.parse_args(EXTRA.get(t.NAME, []))
        try:
            c.patch(t, d, a.parts.split(","), a)
        except SystemExit as e:
            skipped.append(f"{t.NAME} ({e})")
    assert c.contents(T, d) == ""
    before = {t.NAME: c.contents(t, d) for t in others}
    c.patch(T, d, list(T.PARTS), u.args())
    assert c.contents(T, d) == "cloud-sync=timer+pause"
    assert {t.NAME: c.contents(t, d) for t in others} == before
    c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert {t.NAME: c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools"
          + (f"; not patched here: {', '.join(skipped)}" if skipped else ""))


def main():
    tool_test()
    timer_test()
    pause_test()
    overlap_test()
    print("rr3_ios_cloud_sync_test: OK")


if __name__ == "__main__":
    main()
