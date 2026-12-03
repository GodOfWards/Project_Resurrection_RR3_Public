#!/usr/bin/env python3
"""Cheaper cars, free quest skips and cheaper M$ upgrades, in the game data
files sent by the server's asset update (issue #797). v5 (Tom 2026-11-20:
rewards stay x1, VP too): `rewards` is no longer a default part, so a plain
`patch` multiplies no reward; `--parts rewards` still writes it on request
(default VP only, `--rewards-version 2|3|4` the older ones, and
`--reward-multiplier 1` puts a folder an older run left x3 back to EA's
values); v4
(`rewards` also triples VP, Tom 2026-11-19; `--keep-vp` writes v3); v3
(`rewards` also triples WTT/TTC prize gold in ttr.dat); v2 (rewards x3, Tom
2026-11-18); v1 (cars, quests, upgrades). No lib patch.

Based on PhilouFox's economy rework (Project Resurrection Discord,
2026-11-13), re-made on develified game data: every changed byte is listed in
analysis/philoufox-lib.md (`rewards` is ours: analysis/economy-rewards.md).
Four parts:

  part `cars`: vehicles/data/<id>_<year>_<make>_<model>.bin.nct
    After the three dates, CarDesc::load (0xc645a0) reads the prices as i32:
      +0  R$ price            kept
      +4  second gold value   divided (meaning not traced; 288 cars)
      +8  M$ price            divided
      +12 gold price          divided
      +16 second M$ value     divided (meaning not traced; M$ cars only)
    Every non-zero value of the four is divided by --divisor (default 2),
    rounded down, at least 1. Every car with a gold or M$ price (536 of
    develified's 540 files; the 4 others are not version 0x47 car files).

  part `quests`: data/jobs.bin.nct
    Every quest goal carries its skip cost as a length-prefixed string
    `GOLD:<n>` (4235 in develified). `quests` writes zeros over the digits
    (`GOLD:30` -> `GOLD:00`), so no length or offset changes. A goal is
    skipped in QuestEventScreen (0xeaa1fc, `quest_skip_goals_`) for currency
    1 (gold) or 3 (M$) (names parsed at 0x9d1a40: GOLD/PREMIUM 1, RDOLLARS
    2, MDOLLARS 3). That this string is the skip cost is inferred.

  part `rewards` (v2; not a default part since v5): data/events.dat.nct and
  data/jobs.bin.nct
    v5 (on request, --parts rewards): only VP times --reward-multiplier
    (default 3; 1 writes develified's everywhere): the 868
    `vp:` amounts in events.dat and the 694 in jobs.bin. Race prize factors,
    gold/R$/M$ amounts and ttr.dat are written as develified's (a file
    another run left x3 in OUT goes back to develified's values; ttr.dat
    only if OUT already has one). `--rewards-version` writes the older
    `rewards`: 4 = everything below x3 with VP, 3 = everything x3 but VP
    (`--keep-vp`), 2 = as 3 without ttr.dat. What each version touches:
    - Race prizes: a race pays the event's base prize (event+0x110) times a
      per-position factor, and fame the event's base fame (event+0x108)
      times another (0xc6881c, 0xc68734, payout 0xf2b508). The factors are
      read by CareerEvents (0xc75020) from the top of events.dat: after 4
      bytes and the version (0x82), three blocks (R$, M$, fame) of 17 event
      types, each a u32 count and that many floats (file 0x8..0x908).
      `rewards` multiplies every factor: 4 bytes each, in place.
    - Series and LTS completion rewards in events.dat: length-prefixed
      strings such as `gold:10;r$:40000;car:297;vp:2000:2024_ROUND_08:regular`
      (2473 strings). Every `gold:<n>`, `r$:<n>` and `mdollars:<n>` becomes
      n times the multiplier, and so does every `vp:<n>:<ROUND>:...` (868 VP
      amounts in 753 strings, v4); `car:` is kept. The string and its
      u32 length are rewritten, so **events.dat changes size** (the loader
      reads it in sequence).
    - Quest rewards in jobs.bin: the 235 `MDOLLARS:<n>` strings and (v4) the
      694 quest-goal `vp:<n>:<ROUND>:...` strings, the same way (jobs.bin
      changes size too).
    - WTT/TTC prize gold (v3), data/ttr.dat.nct: u32 version 1, u32 table
      count (7), then per table a u32-length name (`ttc_rewards_primary_640`
      ...), a u32 band count and per band a float top-% , a u32 gold amount
      and a u32 0 (52 bands). Every gold amount is multiplied, in place.
      CC sends only the band (percent and cutoff), so the server is
      unchanged.
    Races that pay gold use factor 1.0 (0xc6881c, currency types 0, 1, 4,
    5) and are not multiplied.

  part `upgrades`: economy.bin (in .depot/ itself, not data/)
    Economy::getConvertedUpgradeCost (0xd10aa0) divides an upgrade cost in
    currency 3 (M$) by Economy+0x318, read from file offset 0x104a2
    (develified: 1). `upgrades` writes --divisor there. Gold (+0x314, 3600)
    and R$ (unchanged) are not touched.

  rr3_economy.py patch OUT [--parts cars,quests,upgrades,rewards]
                           [--divisor 2] [--reward-multiplier 3]
                           [--cars DIR] [--jobs FILE] [--economy FILE]
                           [--events FILE] [--ttr FILE]
  rr3_economy.py check DIR

`patch` writes into OUT laid out as the phone's .depot/ (OUT/vehicles/data/,
OUT/data/jobs.bin.nct, OUT/data/events.dat.nct, OUT/data/ttr.dat.nct,
OUT/economy.bin), ready for CC's `--asset-update` or
`--asset-test`. **It builds on what is already in OUT**: a file another tool
put there (rr3_car_unlocks.py's car files, rr3_quests.py's jobs.bin,
rr3_wtt_dates.py's events.dat) is
read from OUT and only the economy fields change; otherwise the develified
copy in game/ is read. New values are always computed from the develified
values, so running `patch` again on the same OUT gives the same files. Run
rr3_car_unlocks.py, rr3_quests.py and rr3_wtt_dates.py before this tool,
never after: they read game/ and would put EA's values back.
rr3_shared_vp.py (#648) runs after this tool: it adds VP tokens to some
jobs.bin reward strings, which `patch` here then refuses (run its
`--restore` first); `check` reads the first token of each string.

`check DIR` compares a .depot-laid-out folder with develified and says which
parts are in it, and with which divisor or multiplier.

The .nct key comes from the develified lib (--lib).
"""
import argparse
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_car_unlocks as cu  # noqa: E402  (car file reader)
import rr3_nct  # noqa: E402

VERSION = "5"
GAME = os.path.join(HERE, "..", "game")
LIB = os.path.join(GAME, "develified-libRealRacing3.so.gz")
CARS = os.path.join(GAME, "vehicles", "data")
JOBS = os.path.join(GAME, "data", "jobs.bin.nct")
ECONOMY = os.path.join(GAME, "depot", "economy.bin")
EVENTS = os.path.join(GAME, "data", "events.dat.nct")
TTR = os.path.join(GAME, "data", "ttr.dat.nct")
PARTS = ("cars", "quests", "upgrades", "rewards")
DEFAULT_PARTS = ("cars", "quests", "upgrades")   # v5: rewards stay x1 unless asked for

PRICE_FIELDS = (1, 2, 3, 4)        # i32 index after the dates: gold2, M$, gold, M$2
ECON_DIVISOR_AT = 0x104a2          # Economy+0x318, read at 0xd0d7dc
ECON_CONTEXT = ((0x1049a, 100000), (0x1049e, 3600), (0x104ae, 0x3d4ccccd))  # +0x310, +0x314, +0x324 = 0.05f
ECON_VERSION = 97                  # first u32; Economy::Economy checks it (0xd0f7f4)
GOLD = re.compile(rb"GOLD:(\d+)")
EV_VERSION = 0x82                  # events.dat version, checked at 0xc750c0
EV_TYPES = 17                      # event types per factor block (0x11)
EV_BLOCKS = ("R$", "M$", "fame")   # CareerEvents +0x90, +0x228, +0x3c0
EV_REWARD = re.compile(rb"(gold|r\$|mdollars|vp):(\d+)")
JOBS_REWARD = re.compile(rb"(MDOLLARS|vp):(\d+)")
EV_REWARD_NO_VP = re.compile(rb"(gold|r\$|mdollars):(\d+)")      # v2/v3, --keep-vp
JOBS_REWARD_NO_VP = re.compile(rb"(MDOLLARS):(\d+)")
VP = re.compile(rb"(vp):(\d+)")


class Bad(Exception):
    pass


def crypt(b, lib):
    return rr3_nct.crypt(b, lib)


# ---------- cars ----------

def price_at(data):
    c = cu.parse(data)
    return c, c["reveal_at"] + 8


def prices(data):
    c, at = price_at(data)
    return c, at, list(struct.unpack_from("<5i", data, at))


def car_values(orig, divisor):
    """The four economy fields for this car, from its develified values."""
    return {i: (max(1, orig[i] // divisor) if orig[i] > 0 else orig[i]) for i in PRICE_FIELDS}


def patch_car(data, orig, divisor):
    """`data` (decrypted, maybe already changed by another tool) with the
    price fields set from the develified values `orig`."""
    c, at, now = prices(data)
    if now[0] != orig[0]:
        raise Bad(f"car {c['id']}: R$ price {now[0]} is not develified's {orig[0]}")
    b = bytearray(data)
    for i, v in car_values(orig, divisor).items():
        struct.pack_into("<i", b, at + 4 * i, v)
    return bytes(b)


def car_files(d):
    return {os.path.basename(p): p for p in glob.glob(os.path.join(d, "*")) if cu.NAME.match(os.path.basename(p))}


# ---------- quests ----------

def gold_strings(d):
    """(offset of digits, digits) of every length-prefixed `GOLD:<n>` string."""
    out = []
    for m in GOLD.finditer(d):
        s = m.start()
        if s >= 4 and struct.unpack_from("<I", d, s - 4)[0] == m.end() - s:
            out.append((m.start(1), m.group(1)))
    return out


def patch_jobs(d, base):
    """Zero every skip cost in `d` (a jobs.bin re-dated by rr3_quests.py or
    with `rewards` already in it is accepted); `base` (develified) says how
    many there must be."""
    sites, want = gold_strings(d), len(gold_strings(base))
    if len(sites) != want:
        raise Bad(f"jobs.bin: {len(sites)} skip costs, develified has {want}")
    b = bytearray(d)
    for at, digits in sites:
        b[at:at + len(digits)] = b"0" * len(digits)
    return bytes(b), len(sites)


# ---------- rewards ----------

def factor_sites(d):
    """Offsets of every per-position prize factor (float) at the top of a
    decrypted events.dat, block by block."""
    if len(d) < 8 or struct.unpack_from("<I", d, 4)[0] != EV_VERSION:
        raise Bad("events.dat: not version 0x82")
    p, out = 8, []
    for _ in EV_BLOCKS:
        for _ in range(EV_TYPES):
            n = struct.unpack_from("<I", d, p)[0]
            if n > 200:
                raise Bad(f"events.dat: bad factor count {n} at 0x{p:x}")
            out += [p + 4 + 4 * k for k in range(n)]
            p += 4 + 4 * n
    return out


def framed(d, tok):
    """(start, length) of every u32-length-prefixed printable string that
    holds a token of `tok`, in file order."""
    found = []
    seen = set()
    for m in tok.finditer(d):
        s = m.start()
        while s > 0 and 32 <= d[s - 1] < 127:
            s -= 1
        if s in seen:
            continue
        n = struct.unpack_from("<I", d, s - 4)[0] if s >= 4 else -1
        # the next field can start with digit bytes, so only the token's
        # first digit must be inside; amounts are read from the exact string
        if not (s + n > m.start(2) and s + n <= len(d) and all(32 <= c < 127 for c in d[s:s + n])):
            raise Bad(f"token at 0x{m.start():x} is not inside a length-prefixed string")
        seen.add(s)
        found.append((s, n))
    return found


def multiply_strings(d, base, tok, mult, what, kinds=None):
    """`d` with every token of `tok` in its length-prefixed strings set to
    the develified value (from `base`, same strings in the same order) times
    `mult` when its kind is in `kinds` (None = every kind), else to the
    develified value; lengths rewritten. Returns (bytes, tokens multiplied)."""
    bs, ds = framed(base, tok), framed(d, tok)
    if len(bs) != len(ds):
        raise Bad(f"{what}: {len(ds)} reward strings, develified has {len(bs)}")
    out, prev, k = [], 0, 0
    for (b0, bn), (d0, dn) in zip(bs, ds):
        bt, dt = base[b0:b0 + bn], d[d0:d0 + dn]
        if tok.sub(rb"\1:#", bt) != tok.sub(rb"\1:#", dt):
            raise Bad(f"{what}: reward string at 0x{d0:x} differs from develified's beyond its amounts")
        def one(m):
            f = mult if kinds is None or m.group(1) in kinds else 1
            return m.group(1) + b":" + str(int(m.group(2)) * f).encode()
        new = tok.sub(one, bt)
        k += sum(1 for x, _ in tok.findall(bt) if kinds is None or x in kinds)
        out += [d[prev:d0 - 4], struct.pack("<I", len(new)), new]
        prev = d0 + dn
    out.append(d[prev:])
    return b"".join(out), k


def patch_events(d, base, mult, kinds=None, factors=True):
    """Race prize factors x mult (`factors`) or as develified; reward
    amounts of `kinds` x mult, the others as develified."""
    bs, ds = factor_sites(base), factor_sites(d)
    if bs != ds:
        raise Bad("events.dat: prize factor tables differ in shape from develified")
    b = bytearray(d)
    for at in bs:
        struct.pack_into("<f", b, at, struct.unpack_from("<f", base, at)[0] * (mult if factors else 1))
    new, k = multiply_strings(bytes(b), base, EV_REWARD, mult, "events.dat", kinds)
    return new, (len(bs) if factors else 0), k


# --rewards-version: (race prize factors, kinds in events.dat, kinds in jobs.bin, ttr.dat)
NO_VP_EV, NO_VP_JOBS = {b"gold", b"r$", b"mdollars"}, {b"MDOLLARS"}
REWARDS = {
    2: (True, NO_VP_EV, NO_VP_JOBS, False),
    3: (True, NO_VP_EV, NO_VP_JOBS, True),
    4: (True, None, None, True),
    5: (False, {b"vp"}, {b"vp"}, False),
}


def ttr_sites(d):
    """{table name: [offset of each band's gold u32]} of a decrypted ttr.dat."""
    if len(d) < 8 or struct.unpack_from("<I", d, 0)[0] != 1:
        raise Bad("ttr.dat: not version 1")
    n, p, out = struct.unpack_from("<I", d, 4)[0], 8, {}
    if n > 64:
        raise Bad(f"ttr.dat: bad table count {n}")
    for _ in range(n):
        ln = struct.unpack_from("<I", d, p)[0]
        name = d[p + 4:p + 4 + ln]
        if ln > 64 or not all(32 <= c < 127 for c in name):
            raise Bad(f"ttr.dat: bad table name at 0x{p:x}")
        p += 4 + ln
        k = struct.unpack_from("<I", d, p)[0]
        if k > 64:
            raise Bad(f"ttr.dat: bad band count {k}")
        out[name.decode()] = [p + 4 + 12 * i + 4 for i in range(k)]
        p += 4 + 12 * k
    if p != len(d):
        raise Bad("ttr.dat: unexpected size")
    return out


def patch_ttr(d, base, mult):
    bs = ttr_sites(base)
    if ttr_sites(d) != bs:
        raise Bad("ttr.dat: tables differ in shape from develified")
    b = bytearray(d)
    for sites in bs.values():
        for at in sites:
            struct.pack_into("<I", b, at, struct.unpack_from("<I", base, at)[0] * mult)
    return bytes(b), sum(len(v) for v in bs.values())


def strings_tokens(d, tok):
    """(kind, amount) of every token of `tok`, read inside its length-prefixed
    string (a token at a string's end can be followed by digit bytes)."""
    return [(m.group(1), m.group(2)) for s, n in framed(d, tok) for m in tok.finditer(d[s:s + n])]


def first_tokens(d, tok):
    """(kind, amount) of the first token of `tok` in each length-prefixed string."""
    return [(m.group(1), m.group(2)) for s, n in framed(d, tok) for m in [tok.search(d[s:s + n])]]


def reward_multiplier(d, base):
    """The multiplier found in a decrypted events.dat (first R$ factor)."""
    at = factor_sites(d)[0]
    return round(struct.unpack_from("<f", d, at)[0] / struct.unpack_from("<f", base, at)[0], 3)


# ---------- upgrades ----------

def check_economy_layout(d):
    if len(d) < ECON_DIVISOR_AT + 4 or struct.unpack_from("<I", d, 0)[0] != ECON_VERSION:
        raise Bad("economy.bin: not the develified layout (version 97)")
    for at, v in ECON_CONTEXT:
        if struct.unpack_from("<I", d, at)[0] != v:
            raise Bad(f"economy.bin: unexpected value at 0x{at:x} (layout differs from develified)")


def patch_economy(d, divisor):
    check_economy_layout(d)
    b = bytearray(d)
    struct.pack_into("<i", b, ECON_DIVISOR_AT, divisor)
    return bytes(b)


def econ_divisor(d):
    check_economy_layout(d)
    return struct.unpack_from("<i", d, ECON_DIVISOR_AT)[0]


# ---------- commands ----------

def read_layered(out_path, base_path, lib):
    """Decrypted file from OUT if another tool already put it there, else
    from game/; also says where it came from."""
    p = out_path if os.path.exists(out_path) else base_path
    return crypt(open(p, "rb").read(), lib), p == out_path


def cmd_patch(a):
    parts = [p for p in a.parts.split(",") if p]
    if not parts or any(p not in PARTS for p in parts):
        sys.exit(f"--parts: choose from {','.join(PARTS)}")
    if not 2 <= a.divisor <= 100:
        sys.exit("--divisor: 2..100")
    if not 1 <= a.reward_multiplier <= 10:
        sys.exit("--reward-multiplier: 1..10 (1 = develified's values)")
    lib = rr3_nct.read_lib(a.lib)
    msgs = []
    if "cars" in parts:
        out = os.path.join(a.out, "vehicles", "data")
        os.makedirs(out, exist_ok=True)
        n = kept = 0
        for name, src in sorted(car_files(a.cars).items()):
            orig = crypt(open(src, "rb").read(), lib)
            try:
                _, _, ov = prices(orig)
            except ValueError:
                continue                                  # not a version 0x47 car file
            if not any(ov[i] > 0 for i in PRICE_FIELDS):
                continue
            data, layered = read_layered(os.path.join(out, name), src, lib)
            kept += layered
            new = patch_car(data, ov, a.divisor)
            cu.parse(new)                                 # still reads as the game reads it
            open(os.path.join(out, name), "wb").write(crypt(new, lib))
            n += 1
        msgs.append(f"cars: {n} car file(s) ({kept} on top of files already in OUT)")
    if "quests" in parts:
        base = crypt(open(a.jobs, "rb").read(), lib)
        dst = os.path.join(a.out, "data", "jobs.bin.nct")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        data, layered = read_layered(dst, a.jobs, lib)
        new, k = patch_jobs(data, base)
        open(dst, "wb").write(crypt(new, lib))
        msgs.append(f"quests: {k} skip costs set to 0" + (" (on top of OUT's jobs.bin)" if layered else ""))
    if "upgrades" in parts:
        dst = os.path.join(a.out, "economy.bin")
        os.makedirs(a.out, exist_ok=True)
        data, _ = read_layered(dst, a.economy, lib)
        open(dst, "wb").write(crypt(patch_economy(data, a.divisor), lib))
        msgs.append(f"upgrades: M$ upgrade cost divisor {a.divisor}")
    if "rewards" in parts:
        m = a.reward_multiplier
        rv = 3 if a.keep_vp else a.rewards_version
        factors, ev_kinds, jobs_kinds, with_ttr = REWARDS[rv]
        dst = os.path.join(a.out, "data", "events.dat.nct")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        base = crypt(open(a.events, "rb").read(), lib)
        data, layered = read_layered(dst, a.events, lib)
        new, nf, ke = patch_events(data, base, m, ev_kinds, factors)
        open(dst, "wb").write(crypt(new, lib))
        jdst = os.path.join(a.out, "data", "jobs.bin.nct")
        jbase = crypt(open(a.jobs, "rb").read(), lib)
        jdata, jl = read_layered(jdst, a.jobs, lib)
        jnew, kj = multiply_strings(jdata, jbase, JOBS_REWARD, m, "jobs.bin", jobs_kinds)
        open(jdst, "wb").write(crypt(jnew, lib))
        tdst = os.path.join(a.out, "data", "ttr.dat.nct")
        kt, ttr_note = 0, ""
        if with_ttr or os.path.exists(tdst):                  # v5: put back a ttr.dat an older run left
            tbase = crypt(open(a.ttr, "rb").read(), lib)
            tdata, _ = read_layered(tdst, a.ttr, lib)
            tnew, kt = patch_ttr(tdata, tbase, m if with_ttr else 1)
            open(tdst, "wb").write(crypt(tnew, lib))
            ttr_note = f", {kt} WTT/TTC prize bands in ttr.dat" if with_ttr else ", ttr.dat put back to develified"
            kt = kt if with_ttr else 0
        what = {2: "VP kept", 3: "VP kept", 4: "VP too", 5: "VP only"}[rv]
        msgs.append(f"rewards v{rv} x{m} ({what}): {nf} race prize factors"
                    f" and {ke} series rewards in events.dat"
                    f"{' (on top of OUT' + chr(39) + 's)' if layered else ''}, {kj} quest rewards in jobs.bin"
                    + ttr_note)
    mult = f", x{a.reward_multiplier}" if "rewards" in parts else ""
    print(f"economy v{VERSION} ({'+'.join(parts)}, /{a.divisor}{mult}): " + "; ".join(msgs))


def cmd_check(a):
    lib = rr3_nct.read_lib(a.lib)
    found = []
    cars_dir = os.path.join(a.dir, "vehicles", "data")
    divs = set()
    n = 0
    for name, p in sorted(car_files(cars_dir).items()):
        base = os.path.join(a.cars, name)
        if not os.path.exists(base):
            continue
        try:
            _, _, ov = prices(crypt(open(base, "rb").read(), lib))
            _, _, nv = prices(crypt(open(p, "rb").read(), lib))
        except ValueError:
            continue
        if nv == ov:
            continue
        n += 1
        d = {ov[i] // nv[i] for i in PRICE_FIELDS if nv[i] > 1 and ov[i] > 0}
        divs |= d
    if n:
        found.append(f"cars ({n} files, divisor {','.join(map(str, sorted(divs))) or '?'})")
    jobs = os.path.join(a.dir, "data", "jobs.bin.nct")
    if os.path.exists(jobs):
        d = crypt(open(jobs, "rb").read(), lib)
        g = gold_strings(d)
        zero = sum(1 for _, v in g if not v.strip(b"0"))
        if zero:
            found.append(f"quests ({zero} of {len(g)} skip costs 0)")
    if os.path.exists(jobs):
        jb = crypt(open(a.jobs, "rb").read(), lib)
        for tok, what in ((JOBS_REWARD_NO_VP, "quest rewards"), (VP, "quest VP")):
            # first token of each string: rr3_shared_vp.py adds VP tokens (one per round) to some strings
            ob, nb = [int(v) for _, v in first_tokens(jb, tok)], [int(v) for _, v in first_tokens(d, tok)]
            r = {n // o for o, n in zip(ob, nb) if o} if len(ob) == len(nb) else {"?"}
            if r != {1}:
                found.append(f"{what} (x{','.join(map(str, sorted(r, key=str)))})")
    events = os.path.join(a.dir, "data", "events.dat.nct")
    if os.path.exists(events):
        try:
            ed, eb = crypt(open(events, "rb").read(), lib), crypt(open(a.events, "rb").read(), lib)
            m = reward_multiplier(ed, eb)
            if m != 1:
                found.append(f"rewards (race prize factors x{m:g})")
            ob, nb = [int(v) for _, v in strings_tokens(eb, VP)], [int(v) for _, v in strings_tokens(ed, VP)]
            r = {n // o for o, n in zip(ob, nb) if o} if len(ob) == len(nb) else {"?"}
            if r != {1}:
                found.append(f"VP (x{','.join(map(str, sorted(r, key=str)))})")
        except Bad as e:
            found.append(f"events.dat unreadable: {e}")
    ttr = os.path.join(a.dir, "data", "ttr.dat.nct")
    if os.path.exists(ttr):
        try:
            td, tb = crypt(open(ttr, "rb").read(), lib), crypt(open(a.ttr, "rb").read(), lib)
            at = next(iter(ttr_sites(tb).values()))[0]
            r = struct.unpack_from("<I", td, at)[0] // struct.unpack_from("<I", tb, at)[0]
            if r != 1:
                found.append(f"WTT/TTC prize gold (x{r})")
        except (Bad, ZeroDivisionError) as e:
            found.append(f"ttr.dat unreadable: {e}")
    econ = os.path.join(a.dir, "economy.bin")
    if os.path.exists(econ):
        try:
            v = econ_divisor(crypt(open(econ, "rb").read(), lib))
            if v != 1:
                found.append(f"upgrades (M$ divisor {v})")
        except Bad as e:
            found.append(f"economy.bin unreadable: {e}")
    print(f"{a.dir}: " + ("; ".join(found) if found else "no economy change"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", default=LIB, help="develified lib, for the .nct key")
    ap.add_argument("--cars", default=CARS, help="develified car files (default game/vehicles/data)")
    ap.add_argument("--jobs", default=JOBS, help="develified jobs.bin.nct (default game/data)")
    ap.add_argument("--economy", default=ECONOMY, help="develified economy.bin (default game/depot)")
    ap.add_argument("--events", default=EVENTS, help="develified events.dat.nct (default game/data)")
    ap.add_argument("--ttr", default=TTR, help="develified ttr.dat.nct (default game/data)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("patch")
    p.add_argument("out")
    p.add_argument("--parts", default=",".join(DEFAULT_PARTS),
                   help=f"default {','.join(DEFAULT_PARTS)}; `rewards` only on request (choose from {','.join(PARTS)})")
    p.add_argument("--divisor", type=int, default=2, help="prices and M$ upgrade costs divided by this (default 2)")
    p.add_argument("--reward-multiplier", type=int, default=3,
                   help="with --parts rewards: times this (default 3; 1 puts every reward back to develified's)")
    p.add_argument("--rewards-version", type=int, choices=sorted(REWARDS), default=5,
                   help="5 (default): VP only; 4: everything incl. VP and ttr.dat; 3: everything but VP; 2: 3 without ttr.dat")
    p.add_argument("--keep-vp", action="store_true", help="the same as --rewards-version 3")
    p = sub.add_parser("check")
    p.add_argument("dir")
    a = ap.parse_args()
    try:
        {"patch": cmd_patch, "check": cmd_check}[a.cmd](a)
    except Bad as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
