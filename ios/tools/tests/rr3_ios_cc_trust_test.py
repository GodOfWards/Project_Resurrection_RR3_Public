#!/usr/bin/env python3
"""Checks ios/tools/rr3_ios_cc_trust.py v1.0 (`cc-trust`, issue #1015) on a
synthetic file, then runs its new code in an arm64 emulator (unicorn) with
made-up stubs. No game file needed.

- the tool: i00 bytes read as original; patching needs debug-menu
  `nosales` and --ca (1..4 CA certificates; a non-CA certificate, 5
  certificates, no file and a 64-character host are refused); it gives
  'cc-trust=HOST,FP8,...'; patching again (other CAs, other host) is fine;
  --restore gives the original bytes back; a site overwritten is refused;
  problems() warns about cc-local https without cc-trust and cc-trust
  without nosales; the embedded code is what asm/rr3_ios_cc_trust.s builds
  (when llvm-mc, ld.lld and llvm-objcopy are installed); no byte is shared
  with another iOS tool (every other tool of rr3_ios_build.TOOLS patched,
  i15-shaped, none skipped);
- emulator: the cave entered as from the hook 0x10172ed40 with x19 = the
  completion block, x20 = the challenge:
  - another host (and no protection space, no host, no UTF-8 string): the
    replaced `ldr x3, [x19, #0x10]` and back to 0x10172ed44, no trust call;
  - our host, any letter case: the last certificate is hashed (its own
    DER, SHA-256), compared with each fingerprint; a match becomes the only
    anchor (CFArrayCreate of that one certificate with
    kCFTypeArrayCallBacks from the GOT, SetAnchorCertificates,
    ...Only(true)), then SecTrustEvaluate; Proceed (1) and Unspecified (4)
    go to EA's credential path 0x10172ed00; Deny (3), RecoverableTrustFailure
    (5), an error status, a fingerprint not ours, a single certificate and
    no server trust cancel: 0x10172ed30 with x0 = the block, w1 = 2,
    x2 = 0, x3 = the block's invoke; the copied DER and the array are
    released;
  - x19, x20, x23..x29 and sp as on entry (x21, x22 were saved by the
    method's prologue and are free; x30 is restored by its epilogue).
It doesn't make a TLS connection; only a test on an iPhone does.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Run: python3 ios/tools/tests/rr3_ios_cc_trust_test.py
"""
import argparse
import datetime
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ios_test_util as u  # noqa: E402
import rr3_ios_cc_trust as T  # noqa: E402
import rr3_ios_debug_menu as dm  # noqa: E402
import rr3_ios_cc_local as cc  # noqa: E402

from cryptography import x509  # noqa: E402
from cryptography.hazmat.primitives import hashes, serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.x509.oid import NameOID  # noqa: E402

TMP = tempfile.mkdtemp()


def cert(name, ca=True):
    key = ec.generate_private_key(ec.SECP256R1())
    n = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    t = datetime.datetime.now(datetime.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(n).issuer_name(n).public_key(key.public_key())
         .serial_number(x509.random_serial_number()).not_valid_before(t)
         .not_valid_after(t + datetime.timedelta(days=30))
         .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
         .sign(key, hashes.SHA256()))
    return c.public_bytes(serialization.Encoding.DER), c.public_bytes(serialization.Encoding.PEM)


CA1, CA2, CA3, LEAF = cert("Test CA"), cert("Test CA 2"), cert("Other CA"), cert("leaf", ca=False)


def bundle(name, *certs):
    p = os.path.join(TMP, name)
    open(p, "wb").write(b"".join(pem for _, pem in certs))
    return p


B12 = bundle("b12.xml", CA1, CA2)
FP = {k: hashlib.sha256(der).hexdigest()[:8] for k, (der, _) in (("1", CA1), ("2", CA2), ("3", CA3))}


def base():
    d = u.c.fake([T, dm, cc])
    u.c.patch(dm, d, ["nosales"], u.args())
    return d


def tool_test():
    d = u.c.fake([T, dm, cc])
    orig = bytes(d)
    assert u.c.contents(T, d) == ""
    u.refuses(lambda: u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host=None)), "without nosales")
    u.c.patch(dm, d, ["nosales"], u.args())
    with_ns = bytes(d)
    u.refuses(lambda: u.c.patch(T, d, ["cc-trust"], u.args(ca=None, host=None)), "without --ca")
    for name, certs, why in (("leaf.xml", (CA1, LEAF), "a non-CA certificate"),
                             ("five.xml", (CA1, CA2, CA3, CA1, CA2), "5 certificates"),
                             ("none.xml", (), "no certificate")):
        u.refuses(lambda: u.c.patch(T, d, ["cc-trust"], u.args(ca=bundle(name, *certs), host=None)), why)
    u.refuses(lambda: u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host="x" * 64)), "a 64-character host")
    assert bytes(d) == with_ns, "a refused patch wrote nothing"
    u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host=None))
    want = f"cc-trust=servers.example.org,{FP['1']},{FP['2']}"
    assert u.c.contents(T, d) == want, u.c.contents(T, d)
    u.c.patch(T, d, ["cc-trust"], u.args(ca=bundle("b3.xml", CA3), host="Example.org"))
    assert u.c.contents(T, d) == f"cc-trust=Example.org,{FP['3']}", u.c.contents(T, d)
    assert u.c.get(d, T.FPS_AT + 32, 96) == bytes(96), "unused fingerprint slots are zero"
    assert u.c.get(d, T.SITE, 4) == T.b(T.SITE, T.CAVE)
    assert T.CAVE + T.IMAGE_LEN <= T.CAVE_END
    assert not T.problems(d)
    u.c.patch(dm, d, ["nosales"], u.args(), restore=True)
    assert any("nosales" in w for w in T.problems(d)), "cc-trust without nosales: warned"
    u.c.patch(dm, d, ["nosales"], u.args())
    u.c.patch(cc, d, ["https"], u.args())
    assert not T.problems(d)
    u.c.patch(T, d, ["cc-trust"], u.args(), restore=True)
    assert any("https without cc-trust" in w for w in T.problems(d)), "https alone: warned"
    u.c.patch(cc, d, ["https"], u.args(), restore=True)
    u.c.patch(dm, d, ["nosales"], u.args(), restore=True)
    assert bytes(d) == orig, "restore"
    d = base()
    u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host=None))
    u.c.put(d, T.COUNT_AT, struct.pack("<I", 9))
    assert u.c.contents(T, d) is None, "a bad count: not guessed"
    u.refuses(lambda: u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host=None)), "patch over unknown data")
    d = base()
    u.c.put(d, T.SITE, b"\1\2\3\4")
    assert u.c.contents(T, d) is None
    print("  tool: OK")


def asm_test():
    tools = [shutil.which(t) for t in ("llvm-mc", "ld.lld", "llvm-objcopy")]
    if not all(tools):
        print("  asm: skipped (llvm-mc, ld.lld or llvm-objcopy missing)")
        return
    src = os.path.join(HERE, "..", "asm", "rr3_ios_cc_trust.s")
    syms = dict(RET_DEFAULT=0x10172ED44, RET_CRED=0x10172ED00, RET_HANDLER=0x10172ED30, PROTSPACE=0x1022EDCA0,
                HOSTSEL=0x1022BB5A0, SERVERTRUST=0x1022FF960, UTF8STRING=0x10227D160, LENGTH=0x1022D3EC0,
                BYTES=0x10228F040, STRCASECMP=0x10227311C, MEMCMP=0x1022725AC, CERTCOUNT=0x102270704,
                CERTATINDEX=0x1022706F8, CERTCOPYDATA=0x1022705E4, SHA256=0x10226F4F8, CFRELEASE=0x10226F84C,
                CFARRAYCREATE=0x10226F558, SETANCHORS=0x102270710, SETANCHORSONLY=0x10227071C,
                EVALUATE=0x1022706EC, CFTYPEARRAYCB_GOT=0x102B55F60)
    o, e, bn = (os.path.join(TMP, n) for n in ("t.o", "t.elf", "t.bin"))
    subprocess.run([tools[0], "-triple=aarch64", "-filetype=obj", src, "-o", o], check=True)
    subprocess.run([tools[1], f"-Ttext={T.CAVE:#x}", "-e", f"{T.CAVE:#x}"]
                   + [f"--defsym={k}={v:#x}" for k, v in syms.items()] + [o, "-o", e], check=True)
    subprocess.run([tools[2], "-O", "binary", "--only-section=.text", e, bn], check=True)
    built = open(bn, "rb").read()
    assert built[:len(T.CODE)] == T.CODE, "embedded code differs from the asm build"
    assert len(built) == T.IMAGE_LEN and built[len(T.CODE):] == bytes(T.IMAGE_LEN - len(T.CODE))
    global STUBS
    STUBS = syms
    print("  asm: the embedded code is the asm build")


STUBS = None


def emu_test():
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_X30
    X = lambda n: UC_ARM64_REG_X0 + n  # noqa: E731
    s = STUBS or dict(PROTSPACE=0x1022EDCA0, HOSTSEL=0x1022BB5A0, SERVERTRUST=0x1022FF960, UTF8STRING=0x10227D160,
                      LENGTH=0x1022D3EC0, BYTES=0x10228F040, STRCASECMP=0x10227311C, MEMCMP=0x1022725AC,
                      CERTCOUNT=0x102270704, CERTATINDEX=0x1022706F8, CERTCOPYDATA=0x1022705E4,
                      SHA256=0x10226F4F8, CFRELEASE=0x10226F84C, CFARRAYCREATE=0x10226F558,
                      SETANCHORS=0x102270710, SETANCHORSONLY=0x10227071C, EVALUATE=0x1022706EC)
    BLOCK, INVOKE, CHAL, SPACE, HOSTOBJ, TRUST, ARRAY, CBS = (
        0x200000, 0x2000F0, 0x201000, 0x202000, 0x203000, 0x204000, 0x205000, 0x206000)
    STR, CERTS, DATAS, DERS, STACK = 0x210000, 0x220000, 0x230000, 0x240000, 0x300000
    RETS = {T.RET_DEFAULT: "default", T.RET_CRED: "cred", T.RET_HANDLER: "handler"}

    d = base()
    u.c.patch(T, d, ["cc-trust"], u.args(ca=B12, host=None))
    cave = u.c.get(d, T.CAVE, T.IMAGE_LEN)

    def run(host="servers.example.org", chain=(LEAF, CA1), status=0, result=1, space=True, trust=True,
            hostobj=True, utf8=True):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        for base_, size in ((T.CAVE & ~0xFFF, 0x2000), (0x10172E000, 0x1000), (0x10226F000, 0x5000),
                            (0x10227D000, 0x1000), (0x10228F000, 0x1000), (0x1022BB000, 0x1000),
                            (0x1022D3000, 0x1000), (0x1022ED000, 0x1000), (0x1022FF000, 0x1000),
                            (0x102B55000, 0x1000), (0x200000, 0x50000), (STACK - 0x10000, 0x20000)):
            mu.mem_map(base_, size)
        mu.mem_write(T.CAVE, cave)
        for a in list(s.values()) + list(RETS):
            mu.mem_write(a, struct.pack("<I", 0xD65F03C0))               # ret (stubs; ends stop first)
        mu.mem_write(0x102B55F60, struct.pack("<Q", CBS))
        mu.mem_write(BLOCK + 0x10, struct.pack("<Q", INVOKE))
        mu.mem_write(STR, host.encode() + b"\0")
        for i, (der, _) in enumerate(chain):
            mu.mem_write(DERS + 0x1000 * i, der)
        calls = []
        regs0 = {n: 0x1000 + n for n in range(19, 31)}
        regs0[19], regs0[20] = BLOCK, CHAL
        for n, v in regs0.items():
            mu.reg_write(X(n), v)
        mu.reg_write(UC_ARM64_REG_SP, STACK)
        out = {}
        rev = {v: k for k, v in s.items()}

        def rd(a, n):
            return bytes(mu.mem_read(a, n))

        def cstr(a):
            return rd(a, 256).split(b"\0", 1)[0]

        def hook(uc, addr, size, _):
            x = [uc.reg_read(X(i)) for i in range(4)]
            if addr in RETS:
                out.update(end=RETS[addr], x=[uc.reg_read(X(i)) for i in range(31)],
                           sp=uc.reg_read(UC_ARM64_REG_SP))
                uc.emu_stop()
                return
            name = rev.get(addr)
            if not name:
                return
            calls.append((name, x))
            r = 0
            if name == "PROTSPACE":
                assert x[0] == CHAL
                r = SPACE if space else 0
            elif name == "HOSTSEL":
                assert x[0] == SPACE
                r = HOSTOBJ if hostobj else 0
            elif name == "UTF8STRING":
                assert x[0] == HOSTOBJ
                r = STR if utf8 else 0
            elif name == "STRCASECMP":
                a_, b_ = cstr(x[0]).lower(), cstr(x[1]).lower()
                r = 0 if a_ == b_ else 1
            elif name == "SERVERTRUST":
                assert x[0] == SPACE
                r = TRUST if trust else 0
            elif name == "CERTCOUNT":
                assert x[0] == TRUST
                r = len(chain)
            elif name == "CERTATINDEX":
                assert x[0] == TRUST and x[1] == len(chain) - 1, "the last certificate"
                r = CERTS + x[1]
            elif name == "CERTCOPYDATA":
                r = DATAS + (x[0] - CERTS)
            elif name == "LENGTH":
                r = len(chain[x[0] - DATAS][0])
            elif name == "BYTES":
                r = DERS + 0x1000 * (x[0] - DATAS)
            elif name == "SHA256":
                uc.mem_write(x[2], hashlib.sha256(rd(x[0], x[1] & 0xFFFFFFFF)).digest())
                r = x[2]
            elif name == "MEMCMP":
                r = 0 if rd(x[0], x[2]) == rd(x[1], x[2]) else 1
            elif name == "CFARRAYCREATE":
                assert x[0] == 0 and x[2] == 1 and x[3] == CBS
                out["anchor"] = struct.unpack("<Q", rd(x[1], 8))[0]
                r = ARRAY
            elif name == "SETANCHORS":
                assert x[0] == TRUST and x[1] == ARRAY
            elif name == "SETANCHORSONLY":
                assert x[0] == TRUST and x[1] & 0xFF == 1
            elif name == "EVALUATE":
                assert x[0] == TRUST
                uc.mem_write(x[1], struct.pack("<I", result))
                r = status
            uc.reg_write(X(0), r)

        mu.hook_add(UC_HOOK_CODE, hook)
        mu.reg_write(UC_ARM64_REG_PC, T.CAVE)
        mu.emu_start(T.CAVE, 0, count=5000)
        assert "end" in out, "the cave didn't return"
        for n in (19, 20, 23, 24, 25, 26, 27, 28, 29):    # x21, x22: saved by the method, free here
            assert out["x"][n] == regs0[n], f"x{n} changed"
        assert out["sp"] == STACK, "sp changed"
        names = [n for n, _ in calls]
        return out, names, calls

    TRUST_CALLS = {"SERVERTRUST", "EVALUATE", "SETANCHORS", "CERTCOUNT"}
    # other hosts
    for kw in (dict(host="cdn-assets-01.example.org"), dict(host="servers.example.org.evil"),
               dict(space=False), dict(hostobj=False), dict(utf8=False)):
        out, names, _ = run(**kw)
        assert out["end"] == "default" and out["x"][3] == INVOKE, kw
        assert not TRUST_CALLS & set(names), kw
    # ours, trusted
    for kw in (dict(), dict(result=4), dict(host="SERVERS.Example.ORG"), dict(chain=(LEAF, CA2))):
        out, names, calls = run(**kw)
        assert out["end"] == "cred", kw
        assert out["anchor"] == CERTS + 1, "the presented CA is the anchor"
        rel = [x[0] for n, x in calls if n == "CFRELEASE"]
        assert rel == [DATAS + 1, ARRAY], rel
        assert names.index("SETANCHORSONLY") < names.index("EVALUATE")
    # ours, refused
    for kw in (dict(result=3), dict(result=5), dict(status=-67808), dict(chain=(LEAF, CA3)),
               dict(chain=(CA1,)), dict(trust=False)):
        out, names, _ = run(**kw)
        assert out["end"] == "handler", kw
        assert out["x"][0] == BLOCK and out["x"][1] & 0xFFFFFFFF == 2 and out["x"][2] == 0 \
            and out["x"][3] == INVOKE, kw
        if "chain" in kw and len(kw["chain"]) == 2:
            assert "SETANCHORS" not in names, "a CA not ours never becomes an anchor"
    print("  emulator: other hosts as before; our CA trusted, anything else cancelled")


EXTRA = {                                   # i15-shaped options (as rr3_ios_omp_leaguecard_test.py)
    "tt-laps": ["--laps", "best"],
    "build-tag": ["--tag", "PRR test"],
    "cc-local": ["--parts", "sync,cdn,fallback,https", "--host", "servers.example.org", "--port", "62002",
                 "--cdn-host", "cdn-assets-01.example.org", "--fallback-host", "cdn-assets-01.example.org"],
    "omp": ["--parts", "nosocial,host,stock,nolevel", "--mp-host", "servers.example.org", "--mp-port", "62000"],
    "debug-menu": ["--parts", "menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai",
                   "--settings-version", "12", "--trim-version", "17"],
}


def overlap_test():
    """Every other iOS tool patched (i15-shaped): cc-trust shares no byte with any of them."""
    sys.path.insert(0, os.path.join(HERE, "..", "mods"))
    import rr3_ios_build as B
    others = [t for t in B.TOOLS if t is not T]
    assert T in B.TOOLS
    d = u.c.fake(B.TOOLS)
    todo = list(others)
    while todo:                             # tools that need another first are tried again
        left = []
        for t in todo:
            ap = argparse.ArgumentParser()
            if hasattr(t, "add_args"):
                t.add_args(ap)
            ap.add_argument("--parts", default=",".join(t.DEFAULT_PARTS))
            a = ap.parse_args(EXTRA.get(t.NAME, []))
            try:
                u.c.patch(t, d, a.parts.split(","), a)
            except SystemExit as e:
                left.append((t, e))
        assert len(left) < len(todo), [f"{t.NAME} ({e})" for t, e in left]
        todo = [t for t, _ in left]
    before = {t.NAME: u.c.contents(t, d) for t in others}
    assert before["cc-local"].endswith("+https") and "nosales" in before["debug-menu"]
    assert any("https without cc-trust" in w for w in T.problems(d))
    u.c.patch(T, d, list(T.PARTS), u.args(ca=B12, host=None))
    assert u.c.contents(T, d).startswith("cc-trust=servers.example.org,")
    assert {t.NAME: u.c.contents(t, d) for t in others} == before
    assert not T.problems(d)
    u.c.patch(T, d, list(T.PARTS), u.args(), restore=True)
    assert {t.NAME: u.c.contents(t, d) for t in others} == before
    print(f"  overlap: no byte shared with the {len(others)} other tools, every one patched (i15-shaped)")


def main():
    tool_test()
    asm_test()
    emu_test()
    overlap_test()
    shutil.rmtree(TMP, ignore_errors=True)
    print("rr3_ios_cc_trust_test: OK")


if __name__ == "__main__":
    main()
