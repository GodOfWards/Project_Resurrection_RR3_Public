#!/usr/bin/env python3
"""Checks tools/rr3_dat.py v3 (#1350; v2 #1346) with a made-up key (no game):
- key files: 64 raw bytes or 128 hex digits; a wrong or unreadable one
  raises KeyNotFound with the fingerprint in the message;
- a lib (.gz) with the key at the 64-bit offset is found; a lib without
  it raises KeyNotFound saying to supply your own lib or a key file;
- source order: --key-file, --lib, RR3_KEY_FILE, RR3_LIB, the default lib;
  an explicit --lib beats RR3_KEY_FILE (v3);
- no source at all: KeyNotFound naming game/ and the options;
- main: header / tables on decrypted files need no key (v3); on an
  encrypted file without a key: exit 2 and one line, no traceback;
  decrypt round trip with --key-file;
- rr3_wallet.py / rr3_events.py / rr3_cars.py v2: --lib / --key-file are
  accepted, and a missing key is one line on stderr, exit 2.

EA's key is never used: rr3_dat's fingerprint is pointed at the made-up
key for the in-process checks.

Usage: python3 tools/tests/rr3_dat_test.py
"""
import contextlib
import gzip
import hashlib
import io
import os
import struct
import subprocess
import sys
import tempfile

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, TOOLS)
import rr3_dat  # noqa: E402

assert rr3_dat.VERSION == "3"
REAL_FP = rr3_dat.KEY_SHA256
K = bytes((i * 37 + 11) & 0xFF for i in range(63)) + b"\0"    # made up
rr3_dat.KEY_SHA256 = hashlib.sha256(K).hexdigest()[:16]
for v in ("RR3_KEY_FILE", "RR3_LIB"):
    os.environ.pop(v, None)

d = tempfile.mkdtemp()
rr3_dat.DEFAULT_LIB = os.path.join(d, "no-game", "develified-libRealRacing3.so.gz")


def write(name, data, mode="wb"):
    path = os.path.join(d, name)
    with open(path, mode) as f:
        f.write(data)
    return path


RAW = write("key.bin", K)
HEX = write("key.hex", K.hex() + "\n", "w")
WRONG = write("wrong.bin", bytes(64))
BADHEX = write("bad.hex", "zz" * 64, "w")
lib = bytearray(0x52fa90 + 4096)
lib[0x52fa90:0x52fa90 + 64] = K
LIB = os.path.join(d, "lib.so.gz")
with gzip.open(LIB, "wb", compresslevel=1) as f:
    f.write(bytes(lib))
NOLIB = write("nokey.so", bytes(4096))


def raises(fn, *words):
    try:
        fn()
    except rr3_dat.KeyNotFound as e:
        for w in words:
            assert w in str(e), (w, str(e))
        return str(e)
    raise AssertionError("no KeyNotFound")


# key files
assert rr3_dat.key_from_file(RAW) == K
assert rr3_dat.key_from_file(HEX) == K
raises(lambda: rr3_dat.key_from_file(WRONG), "is not the save key", rr3_dat.KEY_SHA256)
raises(lambda: rr3_dat.key_from_file(BADHEX), "is not the save key")

# libs
assert rr3_dat.key_from_lib(LIB) == (K, 0x52fa90)
raises(lambda: rr3_dat.key_from_lib(NOLIB), "not at any known offset", "--lib / RR3_LIB", "--key-file / RR3_KEY_FILE")

# source order
assert rr3_dat.find_key(key_file=RAW) == (K, RAW)
assert rr3_dat.find_key(lib=LIB)[1] == f"{LIB} @ 0x52fa90"
assert rr3_dat.find_key(lib=LIB, key_file=HEX)[1] == HEX            # --key-file before --lib
os.environ["RR3_KEY_FILE"] = WRONG                                   # a wrong env key file ...
assert rr3_dat.find_key(lib=LIB)[1].startswith(LIB)                  # ... loses to an explicit --lib (v3)
assert rr3_dat.find_key(key_file=RAW)[1] == RAW
raises(lambda: rr3_dat.find_key(), "is not the save key")            # no option: RR3_KEY_FILE is used
os.environ["RR3_KEY_FILE"] = HEX
os.environ["RR3_LIB"] = NOLIB
assert rr3_dat.find_key()[1] == HEX                                  # RR3_KEY_FILE before RR3_LIB
del os.environ["RR3_KEY_FILE"]
raises(lambda: rr3_dat.find_key(), "not at any known offset")       # then RR3_LIB
os.environ["RR3_LIB"] = LIB
assert rr3_dat.find_key()[1].startswith(LIB)
del os.environ["RR3_LIB"]
raises(lambda: rr3_dat.find_key(), "needs game/develified-libRealRacing3.so.gz", "--lib / RR3_LIB")


# main
def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = rr3_dat.main(["rr3_dat.py", *argv])
    rr3_dat.set_source()
    return code, out.getvalue(), err.getvalue()


def save(n, seed):
    body = b"".join(hashlib.sha256(seed + i.to_bytes(4, "little")).digest() for i in range(n // 32 + 1))
    body = body.replace(b"\x01", b"\x02")
    tail = b"IDX:[3].x\x01\x05m_cars:[id]\x01\x07"
    return struct.pack(">IIIII", 0xABCFFCBA, 5, n, 7, 0) + tail + body[:n - 20 - len(tail)]


plain_a, plain_b = save(4000, b"a"), save(4000, b"b").replace(b"\x01\x07", b"\x01\x09")
A, B = write("a.dec", plain_a), write("b.dec", plain_b)
code, out, err = run("header", A)                                     # decrypted, no key anywhere
assert code == 0 and "'version': 5" in out and "'file_size': 4000" in out, (code, out, err)
code, out, err = run("tables", A, B)
assert code == 0 and "m_cars:[id]" in out and "IDX:[3].x" not in out, (code, out, err)

ENC = os.path.join(d, "a.dat")
code, out, err = run("--key-file", RAW, "decrypt", A, ENC)            # XOR: decrypt also encrypts
assert code == 0 and open(ENC, "rb").read() != plain_a
code, out, err = run("header", ENC)                                   # encrypted, no key: one line, exit 2
assert code == 2 and out == "" and err.count("\n") == 1 and err.startswith("rr3_dat.py: needs game/"), err
code, out, err = run("--lib", LIB, "header", ENC)
assert code == 0 and "'file_size': 4000" in out, (out, err)
BACK = os.path.join(d, "back.dec")
code, out, err = run("--key-file", HEX, "decrypt", ENC, BACK)
assert code == 0 and open(BACK, "rb").read() == plain_a
os.environ["RR3_KEY_FILE"] = WRONG
code, out, err = run("--lib", LIB, "key-check")                       # --lib beats RR3_KEY_FILE
assert code == 0 and "save key OK" in out and LIB in out, (out, err)
code, out, err = run("key-check")
assert code == 2 and "is not the save key" in err, err
del os.environ["RR3_KEY_FILE"]
code, out, err = run("--lib", os.path.join(d, "missing.so"), "key-check")
assert code == 2 and "missing.so" in err and "Traceback" not in err, err

# the save editors: a missing key is one line, not a traceback (real fingerprint: subprocess)
assert REAL_FP != rr3_dat.KEY_SHA256
env = {k: v for k, v in os.environ.items() if k not in ("RR3_LIB", "RR3_KEY_FILE")}
for tool, args in (("rr3_wallet.py", ["show", ENC]), ("rr3_events.py", ["list", ENC]),
                   ("rr3_cars.py", ["list", ENC])):
    for extra in (["--key-file", WRONG], ["--lib", NOLIB]):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, tool), *args, *extra],
                           capture_output=True, text=True, env=env)
        assert r.returncode == 2 and "Traceback" not in r.stderr and r.stderr.count("\n") == 1, (tool, r.stderr)
        assert r.stderr.startswith(f"{tool}: "), r.stderr
    r = subprocess.run([sys.executable, os.path.join(TOOLS, tool), "--help"], capture_output=True, text=True)
    assert "--lib" in r.stdout and "--key-file" in r.stdout, tool

print("rr3_dat_test: all checks passed")
