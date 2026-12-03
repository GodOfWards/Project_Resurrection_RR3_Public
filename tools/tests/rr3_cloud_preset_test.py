#!/usr/bin/env python3
"""Checks tools/rr3_cloud_preset.py v3 (#1350; v1 #530) with made-up saves (no game):
- build: preset + the other two files -> a bundle CC's save_check accepts,
  with the preset unchanged inside; a bad preset is refused;
- install --from-newest: the member's own player_profile/nrc are reused,
  the result is the member's newest version, the pin is untouched;
- install without any upload of the member: refused with a clear message;
- promote: an earlier upload becomes the newest again (going back);
- check / show on a good and a damaged upload;
- v3 (#1350): every command takes --lib / --key-file; without a key
  (a wrong key file, a lib that is not there) every command, show and
  promote too, stops with one clear message.

Usage: python3 tools/tests/rr3_cloud_preset_test.py
"""
import contextlib
import hashlib
import io
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_cc_server as server  # noqa: E402
server.SAVE_DAT_KEY = bytes(range(1, 64)) + b"\0"   # #1346: a made-up key (EA's is read from the lib)
import rr3_cloud_preset as preset  # noqa: E402


def dat(n, seed):
    body = b"".join(hashlib.sha256(seed + i.to_bytes(4, "little")).digest() for i in range(n // 32 + 1))
    dec = bytearray(struct.pack(">III", server.SAVE_DAT_MAGIC, server.SAVE_DAT_VERSION, n) + body[12:n - 1])
    dec.append(server.xor_fold(bytes(dec)))
    k = server.SAVE_DAT_KEY
    return bytes(b ^ k[i % len(k)] for i, b in enumerate(dec))


def run(*argv):
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out):
        try:
            code = preset.main(list(argv)) or 0
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            print(e.code)
    return code, out.getvalue()


d = tempfile.mkdtemp()
saves_dir = os.path.join(d, "saves")
own = preset.bundle(dat(5000, b"own"), b"P" * 1186, b"N" * 436)       # the member's own upload
P = os.path.join(d, "preset.dat")
with open(P, "wb") as f:
    f.write(dat(7000, b"preset"))

# build: the preset, unchanged, plus the other two from --from
U = os.path.join(d, "own.bin")
with open(U, "wb") as f:
    f.write(own)
OUT = os.path.join(d, "out.bin")
code, text = run("build", P, OUT, "--from", U)
assert code == 0 and "check: ok" in text, text
files = preset.unbundle(open(OUT, "rb").read())
assert files["character.2.dat"] == open(P, "rb").read()
assert files["player_profile.2.dat"] == b"P" * 1186 and files["nrc.bin.2.dat"] == b"N" * 436
assert list(files) == ["character.2.dat", "player_profile.2.dat", "nrc.bin.2.dat"]

# a preset the game wouldn't accept is refused
bad = bytearray(open(P, "rb").read())
bad[-1] ^= 1
BAD = os.path.join(d, "bad.dat")
with open(BAD, "wb") as f:
    f.write(bad)
code, text = run("build", BAD, OUT, "--from", U)
assert code != 0 and "checksum byte" in text, text

# install without an upload of the member: refused
code, text = run("install", P, "--member", "1001", "--saves-dir", saves_dir)
assert code != 0 and "Backup To Cloud" in text, text

# the member's own upload, stored as CC would, and pinned
cs = server.CloudSaves(saves_dir, None)
with cs.lock:
    cs.store(1001, own)
first = cs.stored(cs.member_dir(1001))[0]
cs.pins["1001"] = first
cs.save_pins()

# install --from-newest (default): the preset becomes the newest version
code, text = run("install", P, "--member", "1001", "--saves-dir", saves_dir, "--dry-run")
assert code == 0 and "dry run" in text and len(cs.stored(cs.member_dir(1001))) == 1, text
code, text = run("install", P, "--member", "1001", "--saves-dir", saves_dir)
assert code == 0 and "stored" in text, text
names = cs.stored(cs.member_dir(1001))
assert len(names) == 2
newest = open(os.path.join(cs.member_dir(1001), names[-1]), "rb").read()
assert server.save_check(newest, names[-1]) is None
nf = preset.unbundle(newest)
assert nf["character.2.dat"] == open(P, "rb").read() and nf["player_profile.2.dat"] == b"P" * 1186
s2 = server.CloudSaves(saves_dir, None)
assert s2.pinned(1001) == first                         # the pin is untouched

# CC offers the preset (the newest) to a listed member
restore = os.path.join(d, "restore.txt")
with open(restore, "w") as f:
    f.write("1001\n")
s3 = server.CloudSaves(saves_dir, None, restore=server.MemberFile(restore))
reply, info = s3.list_reply(1001, "127.0.0.1:1")
assert reply is not None and names[-1][:22] in info, info

# promote: the member's own upload becomes the newest again
code, text = run("promote", os.path.join(cs.member_dir(1001), first), "--member", "1001",
                 "--saves-dir", saves_dir)
assert code == 0, text
names = cs.stored(cs.member_dir(1001))
assert hashlib.md5(open(os.path.join(cs.member_dir(1001), names[-1]), "rb").read()).hexdigest() == \
    hashlib.md5(own).hexdigest()

# check / show
code, text = run("check", OUT)
assert code == 0 and text.startswith("ok"), text
dmg = bytearray(open(OUT, "rb").read())
dmg[30] ^= 0xFF
DMG = os.path.join(d, "dmg.bin")
with open(DMG, "wb") as f:
    f.write(dmg)
code, text = run("check", DMG)
assert code == 1 and text.startswith("refused"), text
code, text = run("show", OUT)
assert "character.2.dat" in text and "check: ok" in text, text

# v3 (#1350): --lib / --key-file
assert preset.VERSION == "3"
code, text = run("check", OUT, "--lib", os.path.join(d, "unused.so"))     # key already loaded: accepted
assert code == 0 and text.startswith("ok"), text
made_up = server.SAVE_DAT_KEY
WRONG = os.path.join(d, "wrong.key")
with open(WRONG, "wb") as f:
    f.write(bytes(64))
for argv in (("check", OUT), ("show", OUT), ("build", P, OUT, "--from", U),
             ("install", P, "--member", "1001", "--saves-dir", saves_dir),
             ("promote", OUT, "--member", "1001", "--saves-dir", saves_dir)):
    for opt in (("--key-file", WRONG), ("--lib", os.path.join(d, "missing.so"))):
        server.SAVE_DAT_KEY = None
        code, text = run(*argv, *opt)
        assert code != 0 and text.startswith("rr3_cloud_preset.py: the save key is needed"), (argv, opt, text)
        assert server.SAVE_DAT_KEY is None
server.SAVE_DAT_KEY = made_up

print("rr3_cloud_preset_test: all checks passed")
