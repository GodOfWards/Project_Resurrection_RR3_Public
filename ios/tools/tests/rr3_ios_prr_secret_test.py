#!/usr/bin/env python3
"""Test for ios/tools/rr3_ios_prr_secret.py v1.0.

Always: a round trip on a synthetic Mach-O (no game file).
With the i00 executable as argument (needs unicorn and capstone): runs the
REAL i00 __TEXT (md5 checked) from the
hook 0x10170c89c in cc::sync::ManagerV34::PackBlobHeader, with:
- our hook word and code (s.bin, built from rr3_ios_prr_secret.s) put in
  memory at 0x10170c89c / 0x102b50800,
- rr3_ios_username.py's V1 sites (name_hdr at 0x10170c8bc and its cave),
  so the two hooks run together,
- the libc / game callees replaced by Python (DOC_DIR, snprintf, fopen,
  fread, fwrite, fclose, arc4random_buf, BinaryBlob::PackData) working on a
  real temp folder,
- the game's own string helper 0x1016c117c running for real (it appends the
  DeviceInfo vfunc +0x80 string),
and stops at 0x10170c8c8 (the auth block's `blr`).

Checks: no file -> secret from arc4random_buf, file = exactly the 32 bytes,
"rrsecret:<64 lowercase hex>" in the blob as one u32-sized string that
tools/rr3_cc_blob.header() reads as `secret`; file present -> read, not
regenerated; short / empty / long file -> made again (Android); fopen "wb"
fails / short fwrite / fclose fails -> header unchanged; order rrsecret,
+0x80 string, rrname (Android's); files made by tools/rr3_prr_secret.py
write are sent as its `show` prints; callee-saved regs, x18, x29, sp kept;
snprintf gets 256, "%s/prr_secret.dat" and the Documents path at [sp].

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Usage: python3 ios/tools/tests/rr3_ios_prr_secret_test.py [path/to/i00/RealRacing3]
"""
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, os.path.join(REPO, "ios", "tools"))
import ios_test_util as u  # noqa: E402
import rr3_ios_prr_secret as T  # noqa: E402

u.round_trip(T, u.args(), "prr-secret")
u.foreign(T)
assert T.PARTS["prr-secret"].sites[0][2] == bytes.fromhex("d90f5114")
if len(sys.argv) < 2:
    print("rr3_ios_prr_secret_test: OK (round trip; pass the i00 executable for the emulator run)")
    sys.exit(0)

import capstone  # noqa: E402
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402
import rr3_cc_blob  # noqa: E402
import rr3_ios_username as U  # noqa: E402

EXE = sys.argv[1]
B = 0x100000000
TEXT_END = 0x102B54000
HOOK, BACK, STOP = 0x10170C89C, 0x10170C8A0, 0x10170C8C8
CAVE, CAVE_END = 0x102B50800, 0x102B50C00
HOOK_WORD = bytes.fromhex("d90f5114")

exe = open(EXE, "rb").read()
assert hashlib.md5(exe).hexdigest() == "07616e0d167ff131019fb0cb305e37e5"
CODE = T.CODE
assert len(CODE) <= CAVE_END - CAVE
assert exe[HOOK - B:HOOK - B + 4] == bytes.fromhex("a80240f9")          # ldr x8, [x21]
assert exe[CAVE - B:CAVE_END - B] == bytes(CAVE_END - CAVE)             # free
assert exe[0x10170C8BC - B:0x10170C8C0 - B] == bytes.fromhex("a00240f9")

STUBS = dict(DOC_DIR=0x1005E0884, SNPRINTF=0x102272EAC, FOPEN=0x1022717E4, FREAD=0x102271820,
             FWRITE=0x1022718B0, FCLOSE=0x102271778, RANDOM=0x1022711F0, APPEND=0x101726078)
BY = {v: k for k, v in STUBS.items()}

# No instruction of ours writes x18 (Apple's platform register).
md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
md.detail = True
for ins in md.disasm(CODE[:0x140], CAVE):
    assert not any(ins.reg_name(r) in ("x18", "w18") for r in ins.regs_access()[1]), ins

DIR = tempfile.mkdtemp()             # a real folder, no trailing '/'
SECRET = DIR + "/prr_secret.dat"
NAMEF = DIR + "/leaderboard_username.dat"

mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
mu.mem_map(B, TEXT_END - B)
mu.mem_write(B, exe[:TEXT_END - B])
mu.mem_write(HOOK, HOOK_WORD)
mu.mem_write(CAVE, CODE)
for site, old, new in U.V1:
    assert exe[site - B:site - B + len(old)] == old
    mu.mem_write(site, new)
RET_INS = struct.pack("<I", 0xD65F03C0)
for a in STUBS.values():
    mu.mem_write(a, RET_INS)

DATA = 0x60000000
mu.mem_map(DATA, 0x10000)
DOCS, CC, DEVINFO, VT_CC, VT_DI, STR80 = (DATA + o for o in (0, 0x1000, 0x2000, 0x3000, 0x4000, 0x5000))
INST = DATA + 0x6000                    # stands for the global 0x103287ff0
FN80 = DATA + 0x7000
mu.mem_write(DOCS, DIR.encode() + b"\0")
mu.mem_write(INST, struct.pack("<Q", CC))
mu.mem_write(CC, struct.pack("<Q", VT_CC))
mu.mem_write(CC + 0x30, struct.pack("<Q", DEVINFO))
mu.mem_write(DEVINFO, struct.pack("<Q", VT_DI))
mu.mem_write(VT_DI + 0x80, struct.pack("<Q", FN80))
mu.mem_write(FN80, RET_INS)
DEV = b"iPhone14,2"                     # iOS short std::string: 23 bytes + size at +0x17
mu.mem_write(STR80, DEV.ljust(23, b"\0") + bytes([len(DEV)]))
STK = 0x70000000
mu.mem_map(STK - 0x20000, 0x20000)
SP0 = STK - 0x1000

st = {}


def x(i):
    return mu.reg_read(getattr(R, f"UC_ARM64_REG_X{i}"))


def rstr(a):
    b = bytearray()
    while (c := mu.mem_read(a, 1)[0]):
        b.append(c)
        a += 1
    return b.decode()


def hook(mu, addr, size, u):
    if addr == FN80:
        mu.reg_write(R.UC_ARM64_REG_X0, STR80)
        return
    n = BY.get(addr)
    if not n:
        return
    a = [x(i) for i in range(4)]
    st["calls"].append(n)
    r = 0
    if n == "DOC_DIR":
        r = DOCS
    elif n == "SNPRINTF":               # Apple arm64: the variadic argument at [sp]
        sp = mu.reg_read(R.UC_ARM64_REG_SP)
        fmt = rstr(a[2])
        assert a[1] == 256 and fmt in ("%s/prr_secret.dat", "%s/leaderboard_username.dat"), fmt
        doc = struct.unpack("<Q", mu.mem_read(sp, 8))[0]
        assert doc == DOCS, hex(doc)
        s = fmt.replace("%s", rstr(doc))
        mu.mem_write(a[0], s.encode() + b"\0")
        r = len(s)
    elif n == "FOPEN":
        p, m = rstr(a[0]), rstr(a[1])
        assert p in (SECRET, NAMEF) and m in ("rb", "wb"), (p, m)
        st["opens"].append((os.path.basename(p), m))
        if (m == "rb" and not os.path.exists(p)) or (m == "wb" and st.get("fail") == "fopen"):
            r = 0
        else:
            h = 0x100 + len(st["files"]) + 1
            st["files"][h] = open(p, m)
            r = h
    elif n == "FREAD":
        d = st["files"][a[3]].read(a[1] * a[2])
        mu.mem_write(a[0], d)
        r = len(d) // a[1]
    elif n == "FWRITE":
        want = bytes(mu.mem_read(a[0], a[1] * a[2]))
        if st.get("fail") == "fwrite":
            want = want[:5]
        st["files"][a[3]].write(want)
        r = len(want) // a[1]
    elif n == "FCLOSE":
        st["files"].pop(a[0]).close()
        r = 1 if st.get("fail") == "fclose" and st["opens"][-1][1] == "wb" else 0
    elif n == "RANDOM":
        assert a[1] == 32
        mu.mem_write(a[0], st["rand"])
    elif n == "APPEND":
        assert a[0] == BLOB, hex(a[0])
        st["blob"] += bytes(mu.mem_read(a[1], a[2] & 0xFFFFFFFF))
    mu.reg_write(R.UC_ARM64_REG_X0, r)


mu.hook_add(UC_HOOK_CODE, hook)
BLOB = 0xB10B0000
KEEP = {i: 0xC0DE0000 + i for i in [18, 20] + list(range(22, 30))}


def run(rand=None, fail=None):
    st.update(calls=[], opens=[], files={}, blob=b"", fail=fail,
              rand=rand if rand is not None else os.urandom(32))
    mu.reg_write(R.UC_ARM64_REG_SP, SP0)
    mu.mem_write(SP0 - 0x1000, b"\xaa" * 0x1000)
    for i, v in KEEP.items():
        mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), v)
    mu.reg_write(R.UC_ARM64_REG_X19, BLOB)
    mu.reg_write(R.UC_ARM64_REG_X21, INST)
    mu.reg_write(R.UC_ARM64_REG_X30, 0xFEEDFACE)
    for i in list(range(0, 18)):
        mu.reg_write(getattr(R, f"UC_ARM64_REG_X{i}"), 0x5A5A0000 + i)
    mu.emu_start(HOOK, STOP)
    assert mu.reg_read(R.UC_ARM64_REG_PC) == STOP
    for i, v in KEEP.items():
        assert x(i) == v, f"x{i} not kept"
    assert x(19) == BLOB and x(21) == INST
    assert mu.reg_read(R.UC_ARM64_REG_SP) == SP0, "sp"
    assert x(0) == CC, "x0 after ldr x0,[x21]"
    assert not st["files"], "file left open"
    return strings(st["blob"])


def strings(b):
    out, i = [], 0
    while i < len(b):
        n = struct.unpack_from("<I", b, i)[0]
        out.append(b[i + 4:i + 4 + n].decode())
        i += 4 + n
    assert i == len(b)
    return out


def server_secret(blob):
    return rr3_cc_blob.header(blob + struct.pack("<i", -1))["secret"]


def android_tool(*args):
    return subprocess.run([sys.executable, "-B", os.path.join(REPO, "tools", "rr3_prr_secret.py"), *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def main():
    # 1. no file: made from arc4random_buf, kept, sent
    r1 = bytes(range(0xE0, 0x100))      # high nibbles a..f: lowercase checked
    s = run(rand=r1)
    assert s == [f"rrsecret:{r1.hex()}", DEV.decode()], s
    assert open(SECRET, "rb").read() == r1
    assert st["calls"].count("RANDOM") == 1
    assert st["opens"] == [("prr_secret.dat", "rb"), ("prr_secret.dat", "wb"),
                           ("leaderboard_username.dat", "rb")], st["opens"]
    assert st["blob"][:4] == struct.pack("<I", 73) and len(st["blob"]) >= 77
    assert server_secret(st["blob"]) == r1.hex()
    assert android_tool("show", SECRET) == f"rrsecret:{r1.hex()}"

    # 2. file present: read, not regenerated, same string every time
    for _ in range(2):
        s = run(rand=b"\x11" * 32)
        assert s[0] == f"rrsecret:{r1.hex()}" and "RANDOM" not in st["calls"]
        assert open(SECRET, "rb").read() == r1
        assert ("prr_secret.dat", "wb") not in st["opens"]

    # 3. a file written by the Android tool is sent as its `show` says
    hx = "0123456789abcdef" * 4
    shown = android_tool("write", SECRET, hx.upper())
    assert shown == f"rrsecret:{hx}"
    s = run()
    assert s[0] == shown and "RANDOM" not in st["calls"]

    # 4. bad files: made again (Android: anything but exactly 32 bytes)
    for body, why in ((b"", "empty"), (b"\x01" * 10, "short"), (b"\x02" * 31, "31 bytes"),
                      (b"\x03" * 33, "33 bytes"), (b"\x04" * 64, "long")):
        open(SECRET, "wb").write(body)
        r = os.urandom(32)
        s = run(rand=r)
        assert s[0] == f"rrsecret:{r.hex()}", why
        assert open(SECRET, "rb").read() == r, why
        assert server_secret(st["blob"]) == r.hex(), why

    # 5. can't keep it: nothing sent, header otherwise unchanged
    for fail in ("fopen", "fwrite", "fclose"):
        if os.path.exists(SECRET):
            os.remove(SECRET)
        s = run(rand=os.urandom(32), fail=fail)
        assert s == [DEV.decode()], (fail, s)
        assert server_secret(st["blob"]) == ""

    # 6. with a username: order rrsecret, +0x80 string, rrname (Android's order)
    os.path.exists(SECRET) and os.remove(SECRET)
    open(NAMEF, "wb").write(struct.pack("<4sII16s", b"RRUN", 1, 5, b"Tommy"))
    r = os.urandom(32)
    s = run(rand=r)
    assert s == [f"rrsecret:{r.hex()}", DEV.decode(), "rrname:Tommy"], s
    h = rr3_cc_blob.header(st["blob"] + struct.pack("<i", -1))
    assert h["secret"] == r.hex() and h["username"] == "Tommy", h
    s = run()
    assert s == [f"rrsecret:{r.hex()}", DEV.decode(), "rrname:Tommy"], s
    shutil.rmtree(DIR)
    print("rr3_ios_prr_secret_test: all checks passed")


if __name__ == "__main__":
    main()
