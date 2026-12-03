#!/usr/bin/env python3
"""Checks tools/rr3_wtt_winner_popup.py on the develified library (no extra
packages):
- develified reads as develified for both parts, `contents()` gives '';
- the link slot holds EA's PDF URL, ends with its NUL at 0x3daef7, and the
  string after it (0x3daef8) is not touched;
- `patch` (both parts, each part alone) changes only the 79-byte link slot
  and the word at 0xd4cf18; `contents()` gives wtt-winner=link+hide,
  =link, =hide; the patched link is the new URL then NULs to the slot end;
- the new word is `b` to the same target 0xd4cf48 as develified's `b.eq`;
- `--restore` gives back the develified library byte for byte;
- a lib with unexpected bytes at a part is refused.
It does not show the popup is gone in game; only a test in game does
(docs/details/wtt-winner-popup-details.md).

Usage: python3 tools/tests/rr3_wtt_winner_popup_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import gzip
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_wtt_winner_popup as T  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_wtt_winner_popup.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def diff(a, b):
    return [i for i in range(len(a)) if a[i] != b[i]] if len(a) == len(b) else None


def branch_target(word, at):
    if word >> 24 == 0x54:                                  # b.cond
        imm = (word >> 5) & 0x7FFFF
        imm -= (imm & 0x40000) << 1
    else:                                                   # b
        assert word >> 26 == 0x05
        imm = word & 0x3FFFFFF
        imm -= (imm & 0x2000000) << 1
    return at + imm * 4


def main():
    dev = bytes(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert T.describe(bytearray(dev)) == {"link": "develified", "hide": "develified"}
    assert T.contents(bytearray(dev)) == ""
    assert dev[0x3DAEF7] == 0 and dev[0x3DAEF8:0x3DAEFD] == b"unrel", "slot end / next string moved"
    assert branch_target(T.HIDE_DEVELIFIED, T.HIDE_AT) == 0xD4CF48
    assert branch_target(T.HIDE_PATCHED, T.HIDE_AT) == 0xD4CF48
    allowed = set(range(T.LINK_AT, T.LINK_AT + T.LINK_SLOT)) | set(range(T.HIDE_AT, T.HIDE_AT + 4))

    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "dev.so")
        open(src, "wb").write(dev)
        for parts, want in (("link,hide", "wtt-winner=link+hide"), ("link", "wtt-winner=link"),
                            ("hide", "wtt-winner=hide")):
            out = os.path.join(tmp, "out.so")
            run("patch", src, out, "--parts", parts)
            got = open(out, "rb").read()
            assert set(diff(dev, got)) <= allowed, parts
            assert T.contents(bytearray(got)) == want, (parts, T.contents(bytearray(got)))
            if "link" in parts:
                s = got[T.LINK_AT:got.index(b"\0", T.LINK_AT)]
                assert s == T.LINK_URL and got[T.LINK_AT + T.LINK_SLOT - 1] == 0
                assert got[0x3DAEF8:0x3DAF20] == dev[0x3DAEF8:0x3DAF20], "next string touched"
            if "hide" in parts:
                assert struct.unpack_from("<I", got, T.HIDE_AT)[0] == T.HIDE_PATCHED
            back = os.path.join(tmp, "back.so")
            run("patch", out, back, "--parts", "link,hide", "--restore")
            assert open(back, "rb").read() == dev, "restore is not byte for byte"

        bad = bytearray(dev)
        struct.pack_into("<I", bad, T.HIDE_AT, 0xD503201F)  # nop
        open(src, "wb").write(bad)
        run("patch", src, os.path.join(tmp, "x.so"), ok=False)
        assert T.contents(bad) is None
        run("patch", src, os.path.join(tmp, "x.so"), "--parts", "link")   # other part still fine
    print("rr3_wtt_winner_popup_test: OK")


if __name__ == "__main__":
    main()
