"""Builds ghost files in the shape the game uploads (analysis/ghost-files.md
1), for the CC server tests. make_ghost() gives a valid file; its keyword
arguments bend one field at a time for the rejection tests."""
import struct
import zlib


def make_ghost(event=65371, car=483, lap_ms=60000, samples=None, nodes=300, version=20,
               flags=0, step=208, sixteen=16, last=None, size_delta=0, rec_n_delta=0,
               plain_tail=4, mode=1, stated=None, checksum_ok=True, scale=1.0, fast=None, at=None,
               path=None):
    """scale: metres between samples x sqrt(2) (1.0 = 6.8 m/s; t9 tests).
    fast: (first, last, factor): the steps from sample first to sample last
    are factor x longer (a stretch at a higher speed; t9 hold tests).
    at: (i, x, y): sample i is at x, y instead (CC v7.03 position tests).
    path: f(i, t) -> (x, y), the samples' positions instead (CC v7.09
    entry/exit tests: a loop that comes back to the start line)."""
    import rr3_cc_blob as blob
    n_samples = lap_ms // step + 5 if samples is None else samples
    data = struct.pack("<IIH", version, n_samples, flags)
    pos = 0.0
    for i in range(n_samples):
        t = i * step if last is None or i < n_samples - 1 else last
        if i:
            pos += fast[2] if fast and fast[0] < i <= fast[1] else 1.0
        x, y = (at[1], at[2]) if at and at[0] == i else path(i, t) if path else (scale * pos, -scale * pos)
        data += struct.pack("<ffHHHIH", x, y, 0, 0, 3000, t, 0)
    data += struct.pack("<II", nodes, sixteen) + b"".join(struct.pack("<I", 160 * (i + 1)) for i in range(nodes))
    data += b"\0" * size_delta
    rec = bytearray(0x90)
    rec[8:8 + 12] = b"PRR_TEST_GT\0"
    struct.pack_into("<IIIIII", rec, 0x48, event, 0x12, 1, 0x18, car, 0)
    struct.pack_into("<I", rec, 0x60, lap_ms)
    struct.pack_into("<I", rec, 0x8c, len(data) + rec_n_delta)
    plain = bytes(rec) + data + b"\xaa" * plain_tail
    if mode == 1:
        body = struct.pack("<I", len(plain) if stated is None else stated) + zlib.compress(plain, 9)
    else:
        body = plain
    chk = blob.checksum(body) ^ (0 if checksum_ok else 1)
    return struct.pack("<II", chk, mode) + body
