#!/usr/bin/env python3
"""Checks tools/rr3_wtt.py on the develified library (v1: issue #194; v2:
design #306):
- develified reads as develified, `contents()` gives '';
- v2 `patch` (defaults: all three starts 2026-11-17) writes only 0xc33358
  and the cave at 0x1584450 (33 instructions), and `contents()` gives
  wtt@v2=2026-11-17+lts=2026-11-17+rounds=2026-11-17;
- emulator (unicorn): from 0xc33358 with the parser's registers, stack
  slots and the round string at [x29-0xd0] set, the cave returns to
  0xc3335c and
  - shifts an old WTT by 430 weeks (EA's first and last week from
    analysis/wtt-schedule.csv; an end exactly at the cutoff);
  - shifts a plain LTS (EA's first, 2016-03-10) and a TTC without the WTT
    flag by 3904 days, and a TTC with a round string the same way;
  - shifts a plain LTS with a round string (short and long libc++ string
    forms) by 2141 days;
  - leaves the community LTS (sub type 1), the F1 2023 group (end 0) and
    records ending after EA's last ones unchanged;
  - always sets x19 = new start - lead (the replaced instruction);
  - touches no register but x8, x9, x10, x19, x24 and no memory but
    [sp+0x90];
- every LTS record of analysis/lts-schedule.csv run through the cave gets
  the shift its kind should get;
- v1 (`--version 1`) still writes and reads as before (wtt=2026-11-17);
  v1 -> v2 -> v1 re-patching clears the other cave;
- bad dates (not a Tuesday for --start, before EA's last series, past
  2^31) and a damaged cave are refused;
- `patch --restore` gives back the develified library byte for byte.
It does not show an LTS in the game; only a test in game does.

Usage: python3 tools/tests/rr3_wtt_test.py (needs unicorn)
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz")
import csv
import datetime
import gzip
import os
import subprocess
import sys
import tempfile

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X29

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_wtt as W  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_wtt.py")
DEVELIFIED = os.path.join(HERE, "..", "..", "game", "develified-libRealRacing3.so.gz")
SCHEDULE = os.path.join(HERE, "..", "..", "analysis", "wtt-schedule.csv")
LTS_CSV = os.path.join(HERE, "..", "..", "analysis", "lts-schedule.csv")
SHIFT = 430 * W.WEEK
SHIFT_LTS = 3904 * W.DAY
SHIFT_ROUND = 2141 * W.DAY
SP = 0x60008000
FP = 0x6000C000
LEAD = 3600


def run(*args, ok=True):
    r = subprocess.run([sys.executable, TOOL, *args], capture_output=True, text=True)
    assert (r.returncode == 0) == ok, r.stdout + r.stderr
    return r


def utc(s):
    return int(datetime.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=datetime.timezone.utc).timestamp())


def libcxx_string(s):
    """24-byte libc++ std::string: short form (size << 1 in byte 0) up to 22
    bytes, else long form (bit 0 set, size at +8, pointer at +16)."""
    if len(s) <= 22:
        return bytes([len(s) << 1]) + s + b"\0" * (23 - len(s))
    return (0x31).to_bytes(8, "little") + len(s).to_bytes(8, "little") + (0x70000000).to_bytes(8, "little")


def emulate(lib, sub_type, flag, start, end, round_=b""):
    """Run 0xc33358 to 0xc3335c. Returns (start, end, x19)."""
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(0, (len(lib) + 0xFFFF) & ~0xFFFF)
    mu.mem_write(0, bytes(lib))
    mu.mem_map(SP - 0x8000, 0x10000)
    stack = bytes(range(256)) * 256
    mu.mem_write(SP - 0x8000, stack)
    mu.mem_write(FP - 0xD0, libcxx_string(round_))
    regs = {i: 0x1111111100000000 + i for i in range(29)}     # x0..x28 (x29 is not X0 + 29 in unicorn)
    regs[28], regs[24], regs[21] = sub_type, start, LEAD
    for i, v in regs.items():
        mu.reg_write(UC_ARM64_REG_X0 + i, v)
    mu.reg_write(UC_ARM64_REG_X29, FP)
    mu.reg_write(UC_ARM64_REG_SP, SP)
    mu.mem_write(SP + 0xA4, flag.to_bytes(4, "little"))
    mu.mem_write(SP + 0x90, end.to_bytes(8, "little", signed=True))
    before = bytes(mu.mem_read(SP - 0x8000, 0x10000))
    mu.emu_start(W.SITE, W.SITE + 4, count=60)
    assert mu.reg_read(UC_ARM64_REG_PC) == W.SITE + 4, hex(mu.reg_read(UC_ARM64_REG_PC))
    after = bytes(mu.mem_read(SP - 0x8000, 0x10000))
    changed_mem = [i - 0x8000 for i in range(len(after)) if after[i] != before[i]]
    assert all(0x90 <= off < 0x98 for off in changed_mem), changed_mem
    changed = {i for i in range(29) if mu.reg_read(UC_ARM64_REG_X0 + i) != regs[i]}
    assert changed <= {8, 9, 10, 19, 24}, changed
    assert mu.reg_read(UC_ARM64_REG_SP) == SP and mu.reg_read(UC_ARM64_REG_X29) == FP
    new_start = mu.reg_read(UC_ARM64_REG_X0 + 24)
    new_end = int.from_bytes(bytes(mu.mem_read(SP + 0x90, 8)), "little", signed=True)
    x19 = mu.reg_read(UC_ARM64_REG_X0 + 19)
    assert x19 == (new_start - LEAD) & (2 ** 64 - 1), (x19, new_start)
    return new_start, new_end, x19


def shifted(lib, sub_type, flag, s, e, round_=b""):
    """The shift applied to (s, e), checking start and end moved together."""
    ns, ne, _ = emulate(lib, sub_type, flag, s, e, round_)
    assert ns - s == ne - e, (sub_type, flag, s, e, ns, ne)
    return ns - s


def main():
    dev = bytearray(gzip.decompress(open(DEVELIFIED, "rb").read()))
    assert W.contents(dev) == ""
    rows = list(csv.DictReader(open(SCHEDULE, newline="")))
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, "p.so")
        run("patch", DEVELIFIED, p)
        lib = bytearray(open(p, "rb").read())
        diff = [i for i in range(len(dev)) if dev[i] != lib[i]]
        assert all(W.SITE <= i < W.SITE + 4 or W.CAVE2 <= i < W.CAVE2 + W.CAVE2_LEN for i in diff), diff
        assert W.CAVE2 + W.CAVE2_LEN <= W.CAVE2_END
        assert W.contents(lib) == "wtt@v2=2026-11-17+lts=2026-11-17+rounds=2026-11-17", W.contents(lib)
        assert "patched v2" in run("check", p).stdout

        # WTTs: 430 weeks.
        for s, e in [(rows[0]["start_utc"], rows[0]["end_utc"]), (rows[-1]["start_utc"], rows[-1]["end_utc"])]:
            assert shifted(lib, 2, 1, utc(s), utc(e)) == SHIFT, s
        assert utc(rows[0]["start_utc"]) + SHIFT == utc("2026-11-17 00:00")
        assert shifted(lib, 2, 1, W.CUTOFF - W.WEEK, W.CUTOFF) == SHIFT
        # Plain LTS and TTC: 3904 days; EA's first plain LTS lands on 2026-11-17.
        assert shifted(lib, 0, 0, utc("2016-03-10 00:00"), utc("2016-03-14 00:00")) == SHIFT_LTS
        assert utc("2016-03-10 00:00") + SHIFT_LTS == utc("2026-11-17 00:00")
        assert shifted(lib, 2, 0, utc("2020-01-07 00:00"), utc("2020-01-21 00:00")) == SHIFT_LTS
        assert shifted(lib, 2, 0, utc("2023-01-07 00:00"), utc("2023-01-21 00:00"), b"2023_ROUND_02") == SHIFT_LTS
        assert shifted(lib, 0, 0, W.CUTOFF_LTS - W.WEEK, W.CUTOFF_LTS) == SHIFT_LTS
        # Seasons LTS (sub type 0 with a round): 2141 days, short and long strings.
        assert shifted(lib, 0, 0, utc("2021-08-22 00:00"), utc("2021-08-29 00:00"), b"2021_ROUND_7") == SHIFT_ROUND
        assert shifted(lib, 0, 0, utc("2025-01-27 00:00"), utc("2025-02-03 00:00"),
                       b"2024_ROUND_ROOKIE_01_LONG_NAME") == SHIFT_ROUND
        assert utc("2021-01-06 00:00") + SHIFT_ROUND == utc("2026-11-17 00:00")
        # Kept: community, end 0, after the cutoffs.
        kept = [(1, 0, utc("2017-10-14 00:00"), utc("2017-10-21 00:00"), b""),
                (0, 0, utc("2023-08-28 00:00"), 0, b"2023_ROUND_01"),         # F1 2023 group
                (0, 0, utc("2023-08-28 00:00"), 0, b""),
                (2, 1, W.CUTOFF + 100, W.CUTOFF + 1, b""),                     # our own WTT
                (0, 0, W.CUTOFF_LTS, W.CUTOFF_LTS + 1, b""),                   # our own LTS
                (0, 0, W.CUTOFF_LTS, W.CUTOFF_LTS + 1, b"2027_ROUND_01"),
                (2, 0, W.CUTOFF_LTS, W.CUTOFF_LTS + 1, b"")]
        for sub_type, flag, s, e, rnd in kept:
            assert emulate(lib, sub_type, flag, s, e, rnd) == (s, e, s - LEAD), (sub_type, flag, s, e, rnd)

        # Every record of lts-schedule.csv gets the shift of its kind.
        counts = {}
        for r in csv.DictReader(open(LTS_CSV, newline="")):
            s = utc(r["start_utc"])
            e = 0 if r["end_utc"].startswith("1970") else utc(r["end_utc"])
            sub_type, flag = int(r["sub_type"]), int(r["wtt"])
            want = (0 if sub_type == 1 or e == 0 else SHIFT if (sub_type == 2 and flag)
                    else SHIFT_ROUND if (sub_type == 0 and r["round"]) else SHIFT_LTS)
            got = shifted(lib, sub_type, flag, s, e, r["round"].encode()) if e else \
                emulate(lib, sub_type, flag, s, e, r["round"].encode())[0] - s
            assert got == want, (r["lts_index"], got, want)
            counts[want] = counts.get(want, 0) + 1
        assert counts == {SHIFT: 384, SHIFT_LTS: 295, SHIFT_ROUND: 115, 0: 11}, counts

        # v1 still available, and re-patching swaps caves cleanly.
        v1 = os.path.join(t, "v1.so")
        run("patch", p, v1, "--version", "1")
        l1 = bytearray(open(v1, "rb").read())
        assert W.contents(l1) == "wtt=2026-11-17", W.contents(l1)
        assert bytes(l1[W.CAVE2:W.CAVE2 + W.CAVE2_LEN]) == W.CAVE2_DEV
        assert shifted(l1, 2, 1, utc(rows[0]["start_utc"]), utc(rows[0]["end_utc"])) == SHIFT
        assert emulate(l1, 0, 0, utc("2016-03-10 00:00"), utc("2016-03-14 00:00"))[:2] == \
            (utc("2016-03-10 00:00"), utc("2016-03-14 00:00"))
        q = os.path.join(t, "q.so")
        run("patch", v1, q, "--start", "2027-01-05", "--lts-start", "2027-02-01", "--round-start", "2027-03-01")
        lq = bytearray(open(q, "rb").read())
        assert W.contents(lq) == "wtt@v2=2027-01-05+lts=2027-02-01+rounds=2027-03-01", W.contents(lq)
        assert lq[W.CAVE:W.CAVE + W.CAVE_LEN] == b"\0" * W.CAVE_LEN

        # Refused dates and a damaged cave.
        for bad in (["--start", "2026-11-18"], ["--start", "2025-12-09"], ["--start", "2030-10-01"],
                    ["--start", "17-11-2026"], ["--lts-start", "2025-12-20"], ["--lts-start", "2038-01-01"],
                    ["--round-start", "2026-01-20"], ["--round-start", "x"]):
            run("patch", p, q, *bad, ok=False)
        broken = bytearray(lib)
        broken[W.CAVE2 + 4 * 20] ^= 1
        bp = os.path.join(t, "b.so")
        open(bp, "wb").write(broken)
        assert W.contents(broken) is None
        run("check", bp, ok=False)
        r = os.path.join(t, "r.so")
        run("patch", p, r, "--restore")
        assert open(r, "rb").read() == bytes(dev)
        run("patch", v1, r, "--restore")
        assert open(r, "rb").read() == bytes(dev)
    print("ok: rr3_wtt.py")


if __name__ == "__main__":
    main()
