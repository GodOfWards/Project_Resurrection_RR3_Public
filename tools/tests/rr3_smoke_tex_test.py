#!/usr/bin/env python3
"""Checks tools/rr3_smoke_tex.py (v1) on a made-up texture (no game files):
- gain 1, gamma 1 writes the input back byte for byte;
- boost changes only alpha bytes, keeps 0 at 0, clips at 255, and the
  header, colour and size prefix stay valid;
- presets writes medium/ and strong/ with both names, strong >= medium;
- a non-RGBA8888 PVR is refused.

Usage: python3 tools/tests/rr3_smoke_tex_test.py
"""
import os
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "rr3_smoke_tex.py")
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_smoke_tex as t  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)


def texture(fmt=0x12, max_alpha=156):
    w = h = 16
    hdr = struct.pack("<13I", 52, h, w, 0, 0x18000 | fmt, w * h * 4, 32,
                      0xff, 0xff00, 0xff0000, 0xff000000, 0x21525650, 1)
    px = bytearray()
    for i in range(w * h):
        px += bytes((200, 200, 200, (i * 7) % (max_alpha + 1)))
    raw = hdr + bytes(px)
    return struct.pack("<I", len(raw)) + zlib.compress(raw, 9)


def alphas(path):
    raw = t.unwrap(open(path, "rb").read())
    return raw, raw[52:][3::4]


def main():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "in", "particle_smoke.rgb.pvr.z")
        os.makedirs(os.path.dirname(src))
        open(src, "wb").write(texture())
        open(os.path.join(d, "in", "particle_smoke_thick.rgb.pvr.z"), "wb").write(texture(max_alpha=254))

        same = os.path.join(d, "same.z")
        r = run("boost", src, same)
        assert r.returncode == 0, r.stdout
        assert open(same, "rb").read() == open(src, "rb").read()

        out = os.path.join(d, "out.z")
        r = run("boost", src, out, "--gain", "2", "--gamma", "0.7")
        assert r.returncode == 0, r.stdout
        a_raw, a_in = alphas(src)
        b_raw, a_out = alphas(out)
        assert a_raw[:52] == b_raw[:52]
        for i in range(len(a_raw)):
            if i >= 52 and (i - 52) % 4 != 3:
                assert a_raw[i] == b_raw[i]
        for x, y in zip(a_in, a_out):
            assert (x == 0) == (y == 0)
            assert y >= x
        assert max(a_out) == 255
        r = run("info", out)
        assert r.returncode == 0 and "alpha 0..255" in r.stdout, r.stdout

        r = run("presets", os.path.join(d, "in"), os.path.join(d, "p"))
        assert r.returncode == 0, r.stdout
        for name in t.NAMES:
            _, m = alphas(os.path.join(d, "p", "medium", name))
            _, s = alphas(os.path.join(d, "p", "strong", name))
            assert sum(s) >= sum(m), name

        bad = os.path.join(d, "bad.z")
        open(bad, "wb").write(texture(fmt=0x10))
        r = run("boost", bad, out)
        assert r.returncode == 1 and "not RGBA8888" in r.stdout, r.stdout
    print("rr3_smoke_tex_test: ok")


if __name__ == "__main__":
    main()
