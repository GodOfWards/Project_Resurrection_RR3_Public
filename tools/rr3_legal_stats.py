#!/usr/bin/env python3
"""Legal car stats of a Legacy car: every (top speed, 0-60, braking, grip)
the official game data allows, grouped by PR (issue #1498, proposal D1).

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

A Legacy car's (CarDesc+0x70 = 1) 4 stats and its PR are fixed functions of
its upgrade levels, one level per part of its upgrade plan
(analysis/legal-car-stats.md §2-3). This module walks every level
combination of one car in float32, in the lib's order, and keeps the
tuples as the 10451 record carries them (stats rounded to 3 decimals, PR to
2, as CC's --race-history stores them). CC (rr3_cc_server.py v7.17, rule
t11, --legal-stats-report) uses it; nothing here is a hold.

Power2 cars (desc+0x70 = 2) are not covered (their stats also depend on
Motorsport Crew levels and economy.bin values not mapped yet, §4):
LegalStats.check() answers "power2" for them.

Data: a folder with carupgrade.upgrades and the car files <id>_*.bin, as
the phones have them (game/vehicles/data/). Either decrypted (what
`decrypt` writes; CC's box has no lib) or still .nct, then decrypted with
the lib's key (rr3_nct.py, --lib).

Usage:
  rr3_legal_stats.py decrypt SRC DST [--lib LIB]   decrypt the car files and
                                                   carupgrade.upgrades.nct for CC
  rr3_legal_stats.py show CAR [--data DIR] [--pr PR]   combinations, PR groups;
                                                   with --pr the tuples at that PR
  rr3_legal_stats.py check CAR PR TOP Z60 BRAKE GRIP [--data DIR]
"""
import argparse
import glob
import hashlib
import os
import re
import struct
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

VERSION = "1"
ROOT = os.path.join(HERE, "..")
LIB = os.path.join(ROOT, "game", "develified-libRealRacing3.so.gz")
DATA = os.path.join(ROOT, "game", "vehicles", "data")
UPGRADES = "carupgrade.upgrades"
UPGRADES_VERSION = 1005
CAR_FORMAT = 0x47
CAR_NAME = re.compile(r"^(\d+)_\d{4}_.+\.bin(\.nct)?$")
STATS = {"Top Speed": 0, "Acceleration": 1, "Brakes": 2, "Grip": 3}
STAT_UP = (1, -1, -1, 1)        # which way is better: top speed and grip up, 0-60 and braking down
STAT_SLACK = 1                  # thousandths: a stat may differ by 0.001 (rounding), §6
PR_SLACK = 1                    # hundredths: the PR by 0.01
CACHE_CARS = 16                 # cars whose legal sets stay in memory (LegalStats)

_F = struct.Struct("<f")


def f32(x):
    """x rounded to float32, as the lib's float arithmetic does after every operation."""
    return _F.unpack(_F.pack(x))[0]


class Reader:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def u32(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]
        self.p += 4
        return v

    def f32(self):
        v = struct.unpack_from("<f", self.b, self.p)[0]
        self.p += 4
        return v

    def string(self):
        n = self.u32()
        if n > len(self.b) - self.p:
            raise ValueError(f"string length {n} at {self.p - 4:#x} runs past the end")
        s = self.b[self.p:self.p + n].decode("latin-1")
        self.p += n
        return s


# ------------------------------------------------------------- carupgrade.upgrades

def parse_upgrades(b):
    """carupgrade.upgrades (decrypted): {"curves": {name: [10 ints]},
    "parts": {part: weight}, "w5": float, "plans": {name: [part dicts]}}.
    Layout: analysis/car-upgrade-prices.md §1, analysis/legal-car-stats.md §3.
    Each part: name, curve, stats [(stat index, pct)], n (levels)."""
    r = Reader(b)
    ver = r.u32()
    if ver != UPGRADES_VERSION:
        raise ValueError(f"{UPGRADES}: version {ver}, expected {UPGRADES_VERSION}")
    n0 = r.u32()
    names = [r.string() for _ in range(n0)]
    cols = [[r.u32() for _ in range(n0)] for _ in range(10)]      # column by column
    curves = {nm: [cols[k][i] for k in range(10)] for i, nm in enumerate(names)}
    for _ in range(2):                                             # cost table, time table
        n = r.u32()
        for _ in range(11 * n):
            r.u32()
    w5 = r.f32()                                                   # manager +0x104 (5.0)
    parts = {}
    for _ in range(r.u32()):
        name, _key, _m1, _m2, w = r.string(), r.string(), r.f32(), r.f32(), r.f32()
        parts[name] = w                                            # map +0x150: the PR weight
    for _ in range(r.u32()):                                       # M$ level fractions
        r.f32()
    plans = {}
    for _ in range(r.u32()):
        name = r.string()
        pnames = [r.string() for _ in range(8)]
        cnames = [r.string() for _ in range(8)]
        sa = [r.string() for _ in range(8)]
        sb = [r.string() for _ in range(8)]
        items = []
        for _lvl in range(10):
            items.append([r.string() for _ in range(8)])
            for _ in range(8):
                r.string()                                         # level codes " G", " L": no effect (§2)
        out = []
        for i, pn in enumerate(pnames):
            if not pn:
                continue
            if pn not in parts:
                raise ValueError(f"plan {name}: unknown part {pn!r}")
            if cnames[i] not in curves:
                raise ValueError(f"plan {name}: unknown curve {cnames[i]!r}")
            stats = []
            for s in (sa[i], sb[i]):
                if not s.strip():
                    continue
                st, _, pct = s.partition(";")
                if st.strip() not in STATS:
                    raise ValueError(f"plan {name}: unknown stat {s!r}")
                stats.append((STATS[st.strip()], int(pct.strip() or 0)))
            n = 0
            while n < 10 and items[n][i]:
                n += 1
            out.append(dict(name=pn, curve=cnames[i], stats=stats, n=max(n, 1)))
        plans[name] = out
    if r.p != len(b):
        raise ValueError(f"{UPGRADES}: layout check stopped at {r.p:#x}, file is {len(b):#x} bytes")
    return dict(curves=curves, parts=parts, w5=w5, plans=plans)


def curve_shares(c, n):
    """Per-level share of a part's gain (0x1552e2c): p_k = c_k / sum(c) in
    float32; n = 10 gives p_l; otherwise g = 10 // n levels of p are summed
    per level and re-normalised."""
    tot = float(sum(c))
    p = [f32(x / tot) for x in c]
    if n >= 10:
        return p
    g = 10 // n
    v = []
    for j in range(n):
        s = 0.0
        for k in range(g):
            s = f32(s + p[j * g + k])
        v.append(s)
    sv = 0.0
    for x in v:
        sv = f32(sv + x)
    return [f32(x / sv) for x in v]


# ------------------------------------------------------------------- car files

def car_desc(b):
    """The fields of one decrypted car file the legal set needs, read in
    CarDesc::load's order (analysis/hidden-cars.md, car-physics-data.md §2;
    the same reads as rr3_balance_report.car_stats, kept here so CC's box
    needs this file only; the test compares the two on every car). The two
    PR floats follow the CAR_MANUFACTURER_ string (rr3_car_pr.parse)."""
    r = Reader(b)
    fmt, car_id = r.u32(), r.u32()
    if fmt != CAR_FORMAT:
        raise ValueError(f"car file format {fmt:#x}, expected {CAR_FORMAT:#x}")
    year, make, model = r.string(), r.string(), r.string()
    r.u32(), r.string()
    perf, _x74, _mass, top, top_max, _x368, _x36c = [r.u32() for _ in range(7)]
    z60, z60_max, brake, brake_max, grip, grip_max = [r.f32() for _ in range(6)]
    r.string()
    for n, kind in ((3, "s"), (4, "u"), (2, "s"), (3, "u"), (6, "s"), (12, "u"), (2, "s"), (4, "u")):
        for _ in range(n):
            r.string() if kind == "s" else r.u32()
    for _ in range(2):
        for _ in range(2 * r.u32()):
            r.string()
    r.u32(), r.string(), r.string()
    gears = [r.u32() for _ in range(12)][0]
    if not 1 <= gears <= 10:
        raise ValueError(f"car {car_id}: gear count {gears}")
    for _ in range(gears + 1):
        r.f32()
    plan = r.string()
    q = b.find(b"CAR_MANUFACTURER_")
    if q < 4:
        raise ValueError(f"car {car_id}: no CAR_MANUFACTURER_ string")
    r = Reader(b, q - 4)
    for _ in range(5):
        r.string()
    lo, hi = r.f32(), r.f32()
    return dict(car_id=car_id, name=f"{year} {make} {model}", perf={1: "Legacy", 2: "Power2"}.get(perf, str(perf)),
                pr=lo, max_pr=hi, top=top, top_max=top_max, z60=z60, z60_max=z60_max,
                brake=brake, brake_max=brake_max, grip=grip, grip_max=grip_max, plan=plan)


def legal_set(desc, upg):
    """Every legal (PR, stats) of a Legacy car: {pr key: {stats key}}, with
    pr key = round(PR, 2) * 100 and stats key = 4 ints, round(stat, 3) *
    1000 (the rounding CC's race history keeps). Also returns how many
    level combinations were walked. §2 in float32, parts in plan order."""
    plan = upg["plans"].get(desc["plan"])
    if plan is None:
        raise ValueError(f"car {desc['car_id']}: plan {desc['plan']!r} not in {UPGRADES}")
    stock = (float(desc["top"]), f32(desc["z60"]), f32(desc["brake"]), f32(desc["grip"]))
    rng = (float(desc["top_max"] - desc["top"]), f32(desc["z60_max"] - desc["z60"]),
           f32(desc["brake_max"] - desc["brake"]), f32(desc["grip_max"] - desc["grip"]))
    total = [0, 0, 0, 0]
    for p in plan:
        for st, pct in p["stats"]:
            total[st] += pct
    w5 = upg["w5"]
    parts = []      # per part: n, w, [per level: [(stat, share)]]
    den = 0.0
    for p in plan:
        n, w = p["n"], upg["parts"][p["name"]]
        sh = curve_shares(upg["curves"][p["curve"]], n)
        frac = [(st, f32(pct / total[st]) if total[st] else 0.0) for st, pct in p["stats"]]
        levels = [[(st, f32(sh[lv] * fr)) for st, fr in frac] for lv in range(n)]
        wn = 0.0
        for _ in range(n):
            wn = f32(wn + w)
        full = f32(wn + f32(w5 * w))
        prt = []    # PR term per fitted level L = 0..n
        for L in range(n + 1):
            if L >= n:
                prt.append(full)
            else:
                wl = 0.0
                for _ in range(L):
                    wl = f32(wl + w)
                prt.append(f32(wl + f32(w5 * f32(w * f32(L / n)))))
        den = f32(den + full)
        parts.append((n, levels, prt))
    lo, hi = desc["pr"], desc["max_pr"]
    span = f32(hi - lo)
    out, count = {}, [0]

    def finish(acc, num):
        count[0] += 1
        f = min(max(f32(num / den), 0.0), 1.0) if den else 0.0
        pr = max(f32(lo + f32(span * f)), f32(0.1)) if hi != lo else 0.0
        s = tuple(round(f32(stock[i] + f32(acc[i] * rng[i])), 3) for i in range(4))
        out.setdefault(int(round(round(pr, 2) * 100)), set()).add(tuple(int(round(x * 1000)) for x in s))

    def walk(k, acc, num):
        if k == len(parts):
            finish(acc, num)
            return
        n, levels, prt = parts[k]
        a = list(acc)
        for L in range(n + 1):
            if L:
                for st, v in levels[L - 1]:
                    a[st] = f32(a[st] + v)
            walk(k + 1, a, f32(num + prt[L]))

    walk(0, (0.0, 0.0, 0.0, 0.0), 0.0)
    return out, count[0]


# ------------------------------------------------------------------ the checker

def stat_keys(stats):
    return tuple(int(round(round(float(x), 3) * 1000)) for x in stats)


def compare(got, legal):
    """Does got (stats key) beat legal on every stat it differs on? -1 when
    legal is at least as good on every stat (got = legal with wear), +1
    otherwise (got beats it on at least one stat)."""
    for g, l, up in zip(got, legal, STAT_UP):
        if (g - l) * up > STAT_SLACK:
            return 1
    return -1


class LegalStats:
    """Legal sets of the Legacy cars in a data folder, computed on demand
    and cached (CACHE_CARS cars). check() is thread-safe."""

    def __init__(self, data_dir, lib=LIB, cache_cars=CACHE_CARS):
        self.data_dir, self.lib_path, self.cache_cars = data_dir, lib, cache_cars
        self.lock = threading.Lock()
        self.lib = None
        self.files = {}
        for path in glob.glob(os.path.join(data_dir, "*.bin*")):
            m = CAR_NAME.match(os.path.basename(path))
            if m:
                cid = int(m.group(1))
                if cid not in self.files or not path.endswith(".nct"):    # decrypted first
                    self.files[cid] = path
        up = os.path.join(data_dir, UPGRADES)
        if not os.path.exists(up):
            up += ".nct"
        self.upgrades_path = up
        raw = self.read(up, b"\xed\x03\x00\x00")
        self.upgrades_md5 = hashlib.md5(raw).hexdigest()           # of the decrypted file
        self.upg = parse_upgrades(raw)
        self.cache, self.descs = {}, {}

    def read(self, path, magic):
        b = open(path, "rb").read()
        if b[:4] != magic:
            import rr3_nct
            if self.lib is None:
                if not self.lib_path or not os.path.exists(self.lib_path):
                    raise ValueError(f"{path} is encrypted and no lib to decrypt it (use `decrypt`)")
                self.lib = rr3_nct.read_lib(self.lib_path)
            b = rr3_nct.crypt(b, self.lib)
            if b[:4] != magic:
                raise ValueError(f"{path}: not a {magic[:4].hex()} file after decrypting")
        return b

    def describe(self):
        return f"{len(self.files)} car file(s), {len(self.upg['plans'])} upgrade plans " \
               f"({UPGRADES} md5 {self.upgrades_md5} decrypted)"

    def desc(self, car):
        if car not in self.descs:
            path = self.files.get(car)
            self.descs[car] = car_desc(self.read(path, struct.pack("<I", CAR_FORMAT))) if path else None
        return self.descs[car]

    def legal(self, car):
        """(perf, {pr key: {stats key}}) of car; perf None = no car file.
        Power2 cars have no set (None)."""
        with self.lock:
            if car in self.cache:
                self.cache[car] = self.cache.pop(car)       # most recent last
                return self.cache[car]
            d = self.desc(car)
            if d is None:
                v = (None, None)
            elif d["perf"] != "Legacy":
                v = (d["perf"], None)
            else:
                v = ("Legacy", legal_set(d, self.upg)[0])
            self.cache[car] = v
            while len(self.cache) > self.cache_cars:
                self.cache.pop(next(iter(self.cache)))
            return v

    def check(self, car, pr, stats):
        """One record (car id, PR, stats = the 4 stats): a dict with
        "result" = "legal" (matches a legal tuple at its PR, ±0.01 PR and
        ±0.001 per stat), "better" (no legal tuple at the PR is as good on
        every stat: an edited car), "worse" (some legal tuple at the PR is
        as good or better on every stat: possibly wear or servicing,
        analysis/legal-car-stats.md §5), "no_pr" (the car can't have this
        PR at all), "power2" (not covered), "no_car" (no car file) or
        "bad" (unreadable record). "near": the legal tuple closest to the
        record at its PR (stats, as floats), when there is one."""
        try:
            car = int(car)
            pk = int(round(round(float(pr), 2) * 100))
            got = stat_keys(list(stats)[:4])
            if len(got) != 4:
                raise ValueError
        except (TypeError, ValueError, OverflowError):
            return {"result": "bad"}
        perf, sets = self.legal(car)
        if perf is None:
            return {"result": "no_car"}
        if sets is None:
            return {"result": "power2"}
        group = set()
        for dp in range(-PR_SLACK, PR_SLACK + 1):
            group |= sets.get(pk + dp, set())
        if not group:
            return {"result": "no_pr"}
        near = min(group, key=lambda t: sum(abs(a - b) / max(abs(b), 1) for a, b in zip(got, t)))
        res = {"near": [x / 1000 for x in near]}
        if all(abs(a - b) <= STAT_SLACK for a, b in zip(got, near)) or any(
                all(abs(a - b) <= STAT_SLACK for a, b in zip(got, t)) for t in group):
            res["result"] = "legal"
        else:
            res["result"] = "worse" if any(compare(got, t) < 0 for t in group) else "better"
        return res


# ------------------------------------------------------------------------- CLI

def decrypt(src, dst, lib_path):
    import rr3_nct
    lib = rr3_nct.read_lib(lib_path)
    os.makedirs(dst, exist_ok=True)
    n, md5 = 0, {}
    for path in sorted(glob.glob(os.path.join(src, "*.nct"))):
        base = os.path.basename(path)[:-4]
        if not (CAR_NAME.match(base) or base == UPGRADES):
            continue
        raw = open(path, "rb").read()
        md5[base] = hashlib.md5(raw).hexdigest()
        open(os.path.join(dst, base), "wb").write(rr3_nct.crypt(raw, lib))
        n += 1
    if UPGRADES not in md5:
        raise SystemExit(f"no {UPGRADES}.nct in {src}")
    print(f"legal-stats v{VERSION}: decrypted {n} file(s) to {dst} "
          f"({UPGRADES}.nct md5 {md5[UPGRADES]}, {n - 1} car files)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--lib", default=LIB)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("decrypt")
    d.add_argument("src")
    d.add_argument("dst")
    s = sub.add_parser("show")
    s.add_argument("car", type=int)
    s.add_argument("--data", default=DATA)
    s.add_argument("--pr", type=float)
    c = sub.add_parser("check")
    c.add_argument("car", type=int)
    c.add_argument("pr", type=float)
    c.add_argument("stats", type=float, nargs=4)
    c.add_argument("--data", default=DATA)
    a = ap.parse_args(argv)
    if a.cmd == "decrypt":
        return decrypt(a.src, a.dst, a.lib)
    ls = LegalStats(a.data, a.lib)
    if a.cmd == "check":
        r = ls.check(a.car, a.pr, a.stats)
        print(f"car {a.car} PR {a.pr:g} stats {' '.join(f'{x:g}' for x in a.stats)}: {r['result']}"
              + (f" (closest legal: {' '.join(f'{x:g}' for x in r['near'])})" if r.get("near") else ""))
        return 0 if r["result"] == "legal" else 1
    dsc = ls.desc(a.car)
    if dsc is None:
        print(f"{a.car}: no car file", file=sys.stderr)
        return 1
    if dsc["perf"] != "Legacy":
        print(f"{a.car} {dsc['name']}: {dsc['perf']}, not covered")
        return 1
    sets, n = legal_set(dsc, ls.upg)
    print(f"{a.car} {dsc['name']}: plan {dsc['plan']}, {n} combinations, {len(sets)} PR groups, "
          f"{sum(len(v) for v in sets.values())} (PR, stats) tuples")
    if a.pr is not None:
        pk = int(round(a.pr * 100))
        for t in sorted(sets.get(pk, ())):
            print(f"  PR {pk / 100:.2f}: " + " ".join(f"{x / 1000:g}" for x in t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
