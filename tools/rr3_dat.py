#!/usr/bin/env python3
"""Decrypt / re-encrypt RR3 character.*.dat saves and summarize differences.

The file is XORed with a fixed 64-byte key (same key for every save seen).
XOR is symmetric, so `decrypt` also re-encrypts.

v2 (#1346): the key is not in this file. It is read at run time from the
player's own libRealRacing3.so (`.rodata`, 64-bit develified v14.0.1 file
offset 0x52fa90: 63 bytes and the NUL the game counts, strlen + 1, in the
save stream constructor 0x15a9e94), or from a key file. Each known offset is
checked against a SHA-256 fingerprint of the key before it is used.
Where the key comes from, first match wins (v3, #1350: an option given on
the command line beats both environment variables):
  --key-file FILE    64 raw bytes, or 128 hex digits
  --lib LIB          a libRealRacing3.so (.gz is fine)
  RR3_KEY_FILE       as --key-file
  RR3_LIB            as --lib
  game/develified-libRealRacing3.so.gz next to tools/, if present
v3: `header` and `tables` on files that are already decrypted (they start
with ab cf fc ba) need no key, as in v1. The key is looked up only when a
file is encrypted.

Usage:
  rr3_dat.py [--lib LIB | --key-file FILE] decrypt IN OUT
  rr3_dat.py [--lib LIB | --key-file FILE] header FILE   (encrypted or decrypted)
  rr3_dat.py [--lib LIB | --key-file FILE] tables A B    (compare IDX:/[id] entry counts)
  rr3_dat.py [--lib LIB] key-check                       (where the key was found)
"""
import gzip
import hashlib
import os
import re
import struct
import sys

VERSION = "3"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LIB = os.path.join(HERE, "..", "game", "develified-libRealRacing3.so.gz")
KEY_LEN = 64
# File offsets of the key in known libs (analysis/save-key.md).
KEY_OFFSETS = (
    0x52fa90,   # 64-bit (arm64-v8a) v14.0.1, develified
    0x3c3ff5,   # 32-bit (armeabi-v7a) v14.0.1, develified
    0x157cb32,  # 32-bit (armeabi-v7a) v6.3.0
)
KEY_SHA256 = "4452b425fd2e0aef"  # first 16 hex digits of SHA-256(key): a check, not the key
MAGIC = bytes.fromhex("abcffcba")


class KeyNotFound(Exception):
    pass


def key_ok(key):
    return len(key) == KEY_LEN and hashlib.sha256(key).hexdigest()[:16] == KEY_SHA256


def read_lib(path):
    return (gzip.open if path.endswith(".gz") else open)(path, "rb").read()


def key_from_lib(path):
    """The save key read from a libRealRacing3.so. -> (key, offset)."""
    lib = read_lib(path)
    for off in KEY_OFFSETS:
        k = lib[off:off + KEY_LEN]
        if key_ok(k):
            return k, off
    raise KeyNotFound(f"save key not at any known offset in {path}; "
                      "supply your own lib (--lib / RR3_LIB) or a key file (--key-file / RR3_KEY_FILE)")


def key_from_file(path):
    raw = open(path, "rb").read()
    try:
        k = raw if len(raw) == KEY_LEN else bytes.fromhex(raw.decode("ascii", "replace").strip())
    except ValueError:
        k = b""
    if not key_ok(k):
        raise KeyNotFound(f"{path} is not the save key (64 bytes, fingerprint {KEY_SHA256})")
    return k


def find_key(lib=None, key_file=None):
    """The save key from the first source that is given (see the module doc):
    explicit key_file, explicit lib, RR3_KEY_FILE, RR3_LIB, the default lib.
    -> (key, where). Raises KeyNotFound with what to supply."""
    if key_file:
        return key_from_file(key_file), key_file
    if not lib:
        env_key = os.environ.get("RR3_KEY_FILE")
        if env_key:
            return key_from_file(env_key), env_key
        lib = os.environ.get("RR3_LIB")
    if not lib:
        if not os.path.exists(DEFAULT_LIB):
            raise KeyNotFound("needs game/develified-libRealRacing3.so.gz for the save key; supply your "
                              "own lib (--lib / RR3_LIB) or a key file (--key-file / RR3_KEY_FILE)")
        lib = DEFAULT_LIB
    k, off = key_from_lib(lib)
    return k, f"{lib} @ {off:#x}"


_key = None
_source = (None, None)  # (lib, key_file) set by set_source() / use_key()


def set_source(lib=None, key_file=None):
    """Remember --lib / --key-file; the key is looked up on first use."""
    global _key, _source
    _key, _source = None, (lib, key_file)


def use_key(lib=None, key_file=None):
    """Load the key now (from --lib / --key-file); later xor() calls use it."""
    global _key, _source
    _source = (lib, key_file)
    _key = find_key(lib, key_file)[0]
    return _key


def key():
    """The save key, found on first use and kept in memory only."""
    return _key if _key is not None else use_key(*_source)


def add_key_args(ap):
    """Add --lib / --key-file to an argparse parser (tools that read saves)."""
    ap.add_argument("--lib", help="your libRealRacing3.so(.gz), for the save key (default: RR3_LIB, "
                    "then game/develified-libRealRacing3.so.gz)")
    ap.add_argument("--key-file", help="the save key as 64 raw bytes or 128 hex digits (default: RR3_KEY_FILE)")


def key_error(tool, e):
    """One clear line for a missing or wrong key (no traceback). -> exit code 2."""
    print(f"{tool}: {e}", file=sys.stderr)
    return 2


def xor(data):
    k = key()
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(data))


def load(path):
    data = open(path, "rb").read()
    return data if data[:4] == MAGIC else xor(data)


def leb128(p, o):
    v = s = 0
    while True:
        b = p[o]
        o += 1
        v |= (b & 0x7F) << s
        s += 7
        if b < 0x80:
            return v, o


def header(p):
    magic, version, size, names, unk = struct.unpack(">IIIII", p[:20])
    return {"magic": hex(magic), "version": version, "file_size": size,
            "name_count?": names, "unknown_0x10": hex(unk)}


def tables(p):
    out = {}
    for m in re.finditer(rb"([A-Za-z0-9_:\[\]\.\*]+)\x01", p[:0x60000]):
        name = m.group(1).decode()
        if name.startswith("IDX") or name.endswith(":[id]"):
            out[name] = leb128(p, m.end())[0]
    return out


def main(argv):
    global _key
    args = list(argv[1:])
    lib = key_file = None
    while args and args[0] in ("--lib", "--key-file") and len(args) > 1:
        opt, val = args.pop(0), args.pop(0)
        lib, key_file = (val, key_file) if opt == "--lib" else (lib, val)
    cmd = args[0] if args else ""
    if cmd not in ("decrypt", "header", "tables", "key-check"):
        print(__doc__)
        return 0
    set_source(lib, key_file)
    try:
        if cmd == "key-check":
            k, where = find_key(lib, key_file)
            _key = k
            print(f"save key OK (fingerprint {KEY_SHA256}) from {where}")
        elif cmd == "decrypt":
            open(args[2], "wb").write(xor(open(args[1], "rb").read()))
        elif cmd == "header":
            print(header(load(args[1])))
        elif cmd == "tables":
            a, b = tables(load(args[1])), tables(load(args[2]))
            for name in sorted(set(a) | set(b)):
                if a.get(name) != b.get(name):
                    print(f"{name:55s} {a.get(name)!s:>6} {b.get(name)!s:>6}")
    except (KeyNotFound, OSError, ValueError) as e:
        return key_error("rr3_dat.py", e)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
