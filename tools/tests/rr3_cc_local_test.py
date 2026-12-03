#!/usr/bin/env python3
"""Checks tools/rr3_cc_local.py on the develified library (no emulator):
- develified reads as develified, `contents()` gives '';
- part sync alone (the default) leaves the cdn string develified and
  `contents()` has no cdn entry;
- sync v2 (issue #197) also writes `mov w4, #PORT` at 0x1c7631c (the
  GET /time builder) and nothing else beyond v1; `contents()` gives
  cc-local=sync@v2=HOST:PORT live+sandbox; `--sync-version 1` writes v1
  (b20..b42: /time not moved), read back as cc-local=HOST:PORT live+sandbox;
- part cdn writes exactly the 25 bytes at 0x42dbec and nothing else, keeps
  the 0 at 0x42dc05, and `contents()` gives cc-local=cdn=HOST;
- sync and cdn together give cc-local=sync@v2=HOST:PORT live+sandbox+cdn=HOST;
- a --cdn-host that is not 25 characters, or has other characters, is
  refused; '@' (userinfo padding, b41) is allowed;
- `--cdn-short` pads a shorter host with NUL bytes and `contents()` marks
  it `+nulpad`;
- part fallback writes exactly the 25 bytes at 0x39f58d and nothing else,
  keeps the 0 at 0x39f5a6, `contents()` gives cc-local=fallback=HOST, and
  with sync and cdn cc-local=...+cdn=HOST+fallback=HOST; a fallback host
  that is not 25 characters or carries a port is refused;
- part https (#1015) writes exactly the two words at 0x1c75674
  (`cmp w21, #0x50`) and 0x1c75680 (`cset w9, ne`) and nothing else;
  `check` says so, `contents()` ends in `+https` (alone: cc-local=https),
  and with sync on port 62002 the sync line reads https://HOST:62002;
  without part https it reads http://; a lib with one of the two words
  changed is refused;
- `patch --parts sync,cdn,fallback,https --restore` gives back the develified library byte for
  byte.
It does not show that assets then download (from the CDN or the fallback), that the game takes the
server time from /time, or that it really connects over https, in game; only a test in game
does (analysis/asset-download.md).

Usage: python3 tools/tests/rr3_cc_local_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_local as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_cc_local.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
CDN = "servers.example.org:00443"          # 25 characters


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def diff(a, b):
    return [i for i in range(len(a)) if a[i] != b[i]]


develified = gzip.open(DEVELIFIED).read()
d = tempfile.mkdtemp()
src, sync, cdn, both, back = (os.path.join(d, n) for n in ("develified.so", "sync.so", "cdn.so", "both.so", "back.so"))
open(src, "wb").write(develified)

assert T.contents(bytearray(develified)) == ""
assert "cdn: develified" in run("check", src).stdout

run("patch", src, sync, "--host", "servers.example.org", "--port", "62002")
s = open(sync, "rb").read()
assert s[T.CDN_AT:T.CDN_AT + 26] == develified[T.CDN_AT:T.CDN_AT + 26]
assert T.contents(bytearray(s)) == "cc-local=sync@v2=servers.example.org:62002 live+sandbox", T.contents(bytearray(s))
assert T.word(s, T.TIME_AT) == 0x529E4644                  # mov w4, #62002 (0xf232)
assert "and /time" in run("check", sync).stdout

# Sync v1 (b20..b42): the /time builder stays develified; v2 differs from it only there.
v1 = os.path.join(d, "v1.so")
run("patch", src, v1, "--host", "servers.example.org", "--port", "62002", "--sync-version", "1")
o = open(v1, "rb").read()
assert T.word(o, T.TIME_AT) == T.TIME_DEVELIFIED
assert T.contents(bytearray(o)) == "cc-local=servers.example.org:62002 live+sandbox", T.contents(bytearray(o))
assert diff(o, s) == list(range(T.TIME_AT, T.TIME_AT + 4)), [hex(x) for x in diff(o, s)]
# A /time port other than the CC_Sync port is not ours.
bad = bytearray(s)
T.struct.pack_into("<I", bad, T.TIME_AT, T.movz_w(4, 8080))
assert T.contents(bad) is None

run("patch", src, cdn, "--parts", "cdn", "--cdn-host", CDN)
c = open(cdn, "rb").read()
changed = diff(develified, c)
assert changed and min(changed) >= T.CDN_AT and max(changed) < T.CDN_AT + 25, [hex(x) for x in changed]
assert c[T.CDN_AT:T.CDN_AT + 26] == CDN.encode() + b"\0"
assert T.contents(bytearray(c)) == "cc-local=cdn=" + CDN
assert f"asset downloads go to {CDN}" in run("check", cdn).stdout

run("patch", src, both, "--parts", "sync,cdn", "--host", "servers.example.org", "--port", "62002", "--cdn-host", CDN)
assert T.contents(bytearray(open(both, "rb").read())) == (
    "cc-local=sync@v2=servers.example.org:62002 live+sandbox+cdn=" + CDN)

for bad in ("servers.example.org", "servers.example.org:443", CDN + "0", "servers.example.org/00443"):
    r = run("patch", src, os.path.join(d, "bad.so"), "--parts", "cdn", "--cdn-host", bad, ok=False)
    assert "exactly 25" in r.stderr, r.stderr

# Userinfo padding (b41): '@' is allowed.
ui = os.path.join(d, "userinfo.so")
run("patch", src, ui, "--parts", "cdn", "--cdn-host", "rr3ad@servers.example.org")
assert T.contents(bytearray(open(ui, "rb").read())) == "cc-local=cdn=rr3ad@servers.example.org"

# --cdn-short (test only): a shorter host padded with NUL bytes.
short = os.path.join(d, "short.so")
run("patch", src, short, "--parts", "cdn", "--cdn-host", "servers.example.org", "--cdn-short")
c = open(short, "rb").read()
assert c[T.CDN_AT:T.CDN_AT + 26] == b"servers.example.org" + b"\0" * 7
assert T.contents(bytearray(c)) == "cc-local=cdn=servers.example.org+nulpad"
run("patch", src, os.path.join(d, "bad.so"), "--parts", "cdn", "--cdn-host", CDN + "0", "--cdn-short", ok=False)

# Part fallback: only the 25 bytes of "0037-assets.cloudcell.com".
FB = "cdn-assets-01.example.org"          # 25 characters
fb = os.path.join(d, "fallback.so")
run("patch", src, fb, "--parts", "fallback", "--fallback-host", FB)
f = open(fb, "rb").read()
changed = diff(develified, f)
assert changed and min(changed) >= T.FALLBACK_AT and max(changed) < T.FALLBACK_AT + 25, [hex(x) for x in changed]
assert f[T.FALLBACK_AT:T.FALLBACK_AT + 26] == FB.encode() + b"\0"
assert T.contents(bytearray(f)) == "cc-local=fallback=" + FB
assert f"asset fallback goes to {FB}" in run("check", fb).stdout
for bad in ("servers.example.org", "cdn-assets-01.example.org0", "servers.example.org:00443"):
    r = run("patch", src, os.path.join(d, "bad.so"), "--parts", "fallback", "--fallback-host", bad, ok=False)
    assert "exactly 25" in r.stderr, r.stderr
run("patch", both, both, "--parts", "fallback", "--fallback-host", FB)
assert T.contents(bytearray(open(both, "rb").read())) == (
    "cc-local=sync@v2=servers.example.org:62002 live+sandbox+cdn=" + CDN + "+fallback=" + FB)

# Part https (#1015): two words in the request constructor, nothing else.
hs = os.path.join(d, "https.so")
run("patch", src, hs, "--parts", "https")
h = open(hs, "rb").read()
assert diff(develified, h) and set(diff(develified, h)) <= set(
    range(0x1C75674, 0x1C75678)) | set(range(0x1C75680, 0x1C75684)), [hex(x) for x in diff(develified, h)]
assert T.word(h, 0x1C75674) == 0x710142BF and T.word(h, 0x1C75680) == 0x1A9F07E9
assert T.contents(bytearray(h)) == "cc-local=https", T.contents(bytearray(h))
assert "https: patched" in run("check", hs).stdout
assert "https: develified" in run("check", src).stdout
assert "go to http://servers.example.org:62002" in run("check", sync).stdout
run("patch", both, both, "--parts", "https")
b = open(both, "rb").read()
assert T.contents(bytearray(b)) == (
    "cc-local=sync@v2=servers.example.org:62002 live+sandbox+cdn=" + CDN + "+fallback=" + FB + "+https")
assert "go to https://servers.example.org:62002/CC_Sync.php" in run("check", both).stdout
half = bytearray(develified)
T.struct.pack_into("<I", half, 0x1C75674, 0x710142BF)    # one of the two words only
assert T.https_state(half) is None and T.contents(half) is None
hp = os.path.join(d, "half.so")
open(hp, "wb").write(bytes(half))
assert "https sites" in run("check", hp, ok=False).stderr

run("patch", both, back, "--parts", "sync,cdn,fallback,https", "--restore")
assert open(back, "rb").read() == develified

print("rr3_cc_local_test: all checks passed")
