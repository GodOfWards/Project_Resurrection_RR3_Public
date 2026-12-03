#!/usr/bin/env python3
"""Checks tools/rr3_apk_zipfix.py on made-up zips (no game files):
- an entry with bit 3 set but no data descriptor (what Windows PowerShell's
  ZipArchive leaves) is found by check and cleared by fix, in both the
  local header and the central directory; the data and CRC still read back;
- an entry written with a real data descriptor is left alone;
- a clean zip passes check and fix changes nothing.

Usage: python3 tools/tests/rr3_apk_zipfix_test.py
"""
import io
import os
import struct
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "rr3_apk_zipfix.py")


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)


def stray_zip():
    """A zip whose first entry has bit 3 set but no descriptor."""
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("classes.dex", b"dex\n" * 500)
        z.writestr("res/a.xml", b"<a/>")
    d = bytearray(b.getvalue())
    struct.pack_into("<H", d, 6, struct.unpack("<H", d[6:8])[0] | 8)   # local header of entry 0
    eocd = d.rfind(b"PK\x05\x06")
    cd_off, = struct.unpack("<I", d[eocd + 16:eocd + 20])
    struct.pack_into("<H", d, cd_off + 8, struct.unpack("<H", d[cd_off + 8:cd_off + 10])[0] | 8)
    return bytes(d)


def main():
    with tempfile.TemporaryDirectory() as t:
        bad = os.path.join(t, "bad.apk")
        out = os.path.join(t, "out.apk")
        open(bad, "wb").write(stray_zip())
        r = run("check", bad)
        assert r.returncode == 1 and "1 entries" in r.stdout, r.stdout
        r = run("fix", bad, out)
        assert r.returncode == 0 and "cleared bit 3 on 1 entries, left 0; testzip: ok" in r.stdout, r.stdout
        z = zipfile.ZipFile(out)
        assert all(not i.flag_bits & 8 for i in z.infolist())
        assert z.read("classes.dex") == b"dex\n" * 500
        d = open(out, "rb").read()
        assert not struct.unpack("<H", d[6:8])[0] & 8
        r = run("check", out)
        assert r.returncode == 0 and "(ok)" in r.stdout, r.stdout

        # a real data descriptor (streamed write) is kept
        real = os.path.join(t, "real.apk")
        with open(real, "wb") as fh:
            class NoSeek(io.RawIOBase):
                def writable(self):
                    return True

                def write(self, b):
                    return fh.write(b)
            with zipfile.ZipFile(NoSeek(), "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("x.bin", b"x" * 100)
        assert zipfile.ZipFile(real).infolist()[0].flag_bits & 8
        r = run("fix", real, out)
        assert "cleared bit 3 on 0 entries, left 1" in r.stdout, r.stdout
        assert open(out, "rb").read() == open(real, "rb").read()
    print("rr3_apk_zipfix_test: ok")


if __name__ == "__main__":
    main()
