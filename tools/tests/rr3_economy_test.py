#!/usr/bin/env python3
"""Checks tools/rr3_economy.py v5 on develified game data (game/vehicles/data,
game/data/jobs.bin.nct, game/data/events.dat.nct, game/data/ttr.dat.nct,
game/depot/economy.bin;
issue #797):
- `patch --parts cars,quests,upgrades` (v1's parts, divisor 2) writes 540 car files, jobs.bin and
  economy.bin, laid out as .depot/, each still encrypted and of its size;
- cars: in every car, only the four price fields after the dates change
  (second gold value, M$ price, gold price, second M$ value), each non-zero
  value becomes value // 2 (at least 1), R$ price and everything else kept;
  every car still reads as CarDesc::load reads it;
- quests: the 4235 length-prefixed `GOLD:<n>` strings become all zeros of
  the same length, no other byte changes;
- upgrades: only the u32 at 0x104a2 changes, 1 -> 2, the same bytes as
  PhilouFox's economy.bin (md5 b19906df…, analysis/philoufox-lib.md);
- `patch` again on the same OUT gives the same bytes; a file already in OUT
  (rr3_car_unlocks.py `dates`, a re-dated jobs.bin) keeps its changes and
  gets the economy fields on top;
- `--divisor 4`, `--parts`, and `check` (parts and divisor found; nothing
  in a develified-only folder);
- `rewards` (v2, x3): the 525 race prize factors at the top of events.dat
  are develified's x3 (3.0 for 1st); the 5711 `gold:`/`r$:`/`mdollars:`/
  `vp:` amounts in events.dat and the 929 `MDOLLARS:`/`vp:` in jobs.bin
  are x3 (`--rewards-version 4`: VP too; with `--keep-vp`, v3: 4843 and 235, every `vp:`
  string as develified's); putting develified's strings and factors back gives
  develified's files byte for byte (nothing else moved); it layers on a
  re-dated events.dat and on `quests` (skip costs stay 0, in either order);
  running it again gives the same bytes; `check` reports x3;
- v5 default parts are cars,quests,upgrades: a plain `patch` writes no
  events.dat or ttr.dat and multiplies no reward (Tom 2026-11-20: rewards
  stay x1); `--parts rewards --reward-multiplier 1` over a folder v4 left
  puts events.dat, jobs.bin amounts and ttr.dat back to develified's;
- `rewards` on request (`--parts rewards`, VP only by default): the 868 + 694 `vp:` amounts are x3,
  every other amount and every race prize factor is develified's, ttr.dat
  is not written; run over a folder v4 left, it gives the same events.dat
  and jobs.bin as a fresh v5 run and puts ttr.dat back to develified's;
  `check` reports only VP; `--rewards-version 2` writes no ttr.dat;
- `rewards` (v3): ttr.dat keeps its size and its 7 tables; only the 52
  gold amounts change, each develified's x3 (top band of
  ttc_rewards_primary_640: 300 -> 900); `check` reports it;
- refused: unknown part, divisor 1, multiplier 1, a car whose R$ price was
  changed, an economy.bin of another layout, a jobs.bin with a missing skip
  cost, an events.dat of another version, a ttr.dat of another version.
It does not show a price in the game; only a test in game does.

Usage: python3 tools/tests/rr3_economy_test.py
"""
import os as _os, sys as _sys  # noqa: E401  (#1346: skip cleanly without game/)
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from needs_game import need_game  # noqa: E402
need_game("develified-libRealRacing3.so.gz",
          "vehicles/data",
          "data/jobs.bin.nct",
          "data/events.dat.nct",
          "data/ttr.dat.nct",
          "depot/economy.bin")  # #1350: every game/ file it reads
import glob
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_car_unlocks as U  # noqa: E402
import rr3_economy as E  # noqa: E402
import rr3_nct  # noqa: E402

TOOL = os.path.join(HERE, "..", "rr3_economy.py")
UNLOCKS = os.path.join(HERE, "..", "rr3_car_unlocks.py")
PHILOUFOX_ECONOMY_MD5 = "b19906df399a1319e39e752bc0e18e66"


def run(*args, ok=True, tool=TOOL):
    p = subprocess.run([sys.executable, tool, *args], capture_output=True, text=True)
    assert (p.returncode == 0) == ok, f"{args}: {p.stdout}{p.stderr}"
    return p.stdout


def files(d):
    return {os.path.relpath(p, d): open(p, "rb").read()
            for p in glob.glob(os.path.join(d, "**", "*"), recursive=True) if os.path.isfile(p)}


def main():
    lib = rr3_nct.read_lib(E.LIB)
    dec = lambda b: rr3_nct.crypt(b, lib)  # noqa: E731
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, "out")
        run("patch", out, "--parts", "cars,quests,upgrades")
        got = files(out)
        cars = {k: v for k, v in got.items() if k.startswith(os.path.join("vehicles", "data"))}
        assert len(cars) == 540, len(cars)
        assert set(got) - set(cars) == {"economy.bin", os.path.join("data", "jobs.bin.nct")}

        # Cars.
        changed_fields = 0
        for rel, raw in cars.items():
            orig = dec(open(os.path.join(E.CARS, os.path.basename(rel)), "rb").read())
            new = dec(raw)
            assert len(new) == len(orig)
            c, at = E.price_at(orig)
            U.parse(new)
            ov = struct.unpack_from("<5i", orig, at)
            nv = struct.unpack_from("<5i", new, at)
            assert nv[0] == ov[0], c["id"]
            for i in E.PRICE_FIELDS:
                assert nv[i] == (max(1, ov[i] // 2) if ov[i] > 0 else ov[i]), (c["id"], i)
                changed_fields += nv[i] != ov[i]
            diff = {i for i in range(len(orig)) if orig[i] != new[i]}
            assert diff <= set(range(at + 4, at + 20)), (c["id"], sorted(diff)[:4])
            assert any(ov[i] for i in (2, 3)), c["id"]                    # every car has gold or M$
        assert changed_fields > 900, changed_fields

        # Quests.
        jo = dec(open(E.JOBS, "rb").read())
        jn = dec(got[os.path.join("data", "jobs.bin.nct")])
        sites = E.gold_strings(jo)
        assert len(sites) == 4235 and len(jn) == len(jo)
        allowed = set()
        for at, digits in sites:
            assert jn[at:at + len(digits)] == b"0" * len(digits)
            allowed |= set(range(at, at + len(digits)))
        assert {i for i in range(len(jo)) if jo[i] != jn[i]} <= allowed

        # Upgrades.
        eo = dec(open(E.ECONOMY, "rb").read())
        en = dec(got["economy.bin"])
        assert [i for i in range(len(eo)) if eo[i] != en[i]] == [0x104a2]
        assert struct.unpack_from("<i", en, 0x104a2)[0] == 2
        assert hashlib.md5(got["economy.bin"]).hexdigest() == PHILOUFOX_ECONOMY_MD5

        # Same again; check.
        run("patch", out, "--parts", "cars,quests,upgrades")
        assert files(out) == got
        s = run("check", out)
        assert "cars (540 files, divisor 2)" in s and "4235 of 4235" in s and "M$ divisor 2" in s, s

        # Layering: rr3_car_unlocks.py dates first, a re-dated jobs.bin, then economy.
        lay = os.path.join(t, "lay")
        run("--now", "2026-11-10", "patch", E.CARS, lay, "--parts", "dates", tool=UNLOCKS)
        unl = files(lay)
        assert len(unl) == 54
        os.makedirs(os.path.join(lay, "data"))
        jd = bytearray(jo)
        struct.pack_into("<I", jd, 0x34d53c, 1793491200)                 # a quest date
        open(os.path.join(lay, "data", "jobs.bin.nct"), "wb").write(dec(bytes(jd)))
        out_l = run("patch", lay, "--parts", "cars,quests,upgrades")
        assert "54 on top of files already in OUT" in out_l and "on top of OUT's jobs.bin" in out_l, out_l
        for rel, raw in unl.items():
            n = dec(open(os.path.join(lay, rel), "rb").read())
            u, e = U.parse(dec(raw)), U.parse(n)
            assert (u["avail"], u["expire"], u["reveal"]) == (e["avail"], e["expire"], e["reveal"])
            assert n[e["reveal_at"] + 8:e["reveal_at"] + 28] == dec(cars[rel])[e["reveal_at"] + 8:e["reveal_at"] + 28]
        jl = dec(open(os.path.join(lay, "data", "jobs.bin.nct"), "rb").read())
        assert struct.unpack_from("<I", jl, 0x34d53c)[0] == 1793491200 and jl[:0x34d53c] == jn[:0x34d53c]

        # Divisor 4, one part.
        d4 = os.path.join(t, "d4")
        run("patch", d4, "--parts", "upgrades", "--divisor", "4")
        assert set(files(d4)) == {"economy.bin"}
        assert struct.unpack_from("<i", dec(open(os.path.join(d4, "economy.bin"), "rb").read()), 0x104a2)[0] == 4
        assert "M$ divisor 4" in run("check", d4)
        q = os.path.join(t, "q")
        run("patch", q, "--parts", "cars", "--divisor", "4")
        assert "divisor 4" in run("check", q)
        empty = os.path.join(t, "empty")
        os.makedirs(empty)
        assert "no economy change" in run("check", empty)

        # Rewards (v2).
        eo_ = dec(open(E.EVENTS, "rb").read())
        rw = os.path.join(t, "rw")
        os.makedirs(os.path.join(rw, "data"))
        ed = bytearray(eo_)
        lts_at = 0x908 + 64                                               # a byte after the factor tables
        ed[lts_at] ^= 0xff                                                # stands for rr3_wtt_dates.py's dates
        open(os.path.join(rw, "data", "events.dat.nct"), "wb").write(dec(bytes(ed)))
        s = run("patch", rw, "--parts", "quests,rewards", "--rewards-version", "4")
        assert "525 race prize factors and 5711 series rewards" in s and "929 quest rewards" in s, s
        assert "52 WTT/TTC prize bands" in s, s
        en_ = dec(open(os.path.join(rw, "data", "events.dat.nct"), "rb").read())
        jn_ = dec(open(os.path.join(rw, "data", "jobs.bin.nct"), "rb").read())
        assert en_[lts_at] == ed[lts_at]
        fs = E.factor_sites(eo_)
        assert len(fs) == 525 and fs == E.factor_sites(en_)
        for at in fs:
            want = struct.unpack("<f", struct.pack("<f", struct.unpack_from("<f", eo_, at)[0] * 3))[0]
            assert struct.unpack_from("<f", en_, at)[0] == want                # float32 of develified x3
        assert struct.unpack_from("<f", en_, fs[0])[0] == 3.0
        for name, base, new, tok, n in (("events", eo_, en_, E.EV_REWARD, 5711), ("jobs", jo, jn_, E.JOBS_REWARD, 929)):
            bs, ns = E.framed(base, tok), E.framed(new, tok)
            assert len(bs) == len(ns)
            k, back, prev = 0, [], 0
            for (b0, bn), (n0, nn) in zip(bs, ns):
                bt, nt = base[b0:b0 + bn], new[n0:n0 + nn]
                assert struct.unpack_from("<I", new, n0 - 4)[0] == nn
                bv = [(m.group(1), int(m.group(2))) for m in tok.finditer(bt)]
                nv = [(m.group(1), int(m.group(2))) for m in tok.finditer(nt)]
                assert nv == [(x, v * 3) for x, v in bv], (name, bt, nt)
                assert tok.sub(rb"\1:#", bt) == tok.sub(rb"\1:#", nt)          # VP round and type, car: kept
                k += len(bv)
                back += [new[prev:n0 - 4], struct.pack("<I", bn), bt]
                prev = n0 + nn
            back.append(new[prev:])
            back = bytearray(b"".join(back))
            assert k == n, (name, k)
            if name == "events":
                for at in fs:
                    back[at:at + 4] = base[at:at + 4]
                back[lts_at] = ed[lts_at]
                assert bytes(back) == bytes(ed)
            else:
                for at, dg in E.gold_strings(jn_):
                    assert set(jn_[at:at + len(dg)]) == {ord("0")}
                for at, dg in E.gold_strings(back):
                    back[at:at + len(dg)] = b"0" * len(dg)
                assert bytes(back) == jn                                   # quests alone, then rewards undone
        to_ = dec(open(E.TTR, "rb").read())
        tn_ = dec(open(os.path.join(rw, "data", "ttr.dat.nct"), "rb").read())
        ts = E.ttr_sites(to_)
        assert len(to_) == len(tn_) == 840 and len(ts) == 7 and sum(map(len, ts.values())) == 52
        allowed = set()
        for sites in ts.values():
            for at in sites:
                assert struct.unpack_from("<I", tn_, at)[0] == struct.unpack_from("<I", to_, at)[0] * 3
                allowed |= set(range(at, at + 4))
        assert {i for i in range(len(to_)) if to_[i] != tn_[i]} <= allowed
        assert struct.unpack_from("<I", tn_, ts["ttc_rewards_primary_640"][0])[0] == 900
        before = files(rw)
        run("patch", rw, "--parts", "rewards,quests", "--rewards-version", "4")   # again, other order
        assert files(rw) == before
        s = run("check", rw)
        assert "rewards (race prize factors x3)" in s and "quest rewards (x3)" in s and "4235 of 4235" in s, s
        assert "WTT/TTC prize gold (x3)" in s and "VP (x3)" in s and "quest VP (x3)" in s, s

        # --keep-vp: v3's rewards (VP as develified).
        kv = os.path.join(t, "kv")
        s = run("patch", kv, "--parts", "rewards", "--keep-vp")
        assert "VP kept" in s and "4843 series rewards" in s and "235 quest rewards" in s, s
        for f, base in (("events.dat.nct", eo_), ("jobs.bin.nct", jo)):
            new = dec(open(os.path.join(kv, "data", f), "rb").read())
            assert E.strings_tokens(new, E.VP) == E.strings_tokens(base, E.VP), f
            no_vp = E.EV_REWARD_NO_VP if f.startswith("events") else E.JOBS_REWARD_NO_VP
            assert [(k, int(v)) for k, v in E.strings_tokens(new, no_vp)] == \
                [(k, int(v) * 3) for k, v in E.strings_tokens(base, no_vp)], f
        s = run("check", kv)
        assert "VP (x" not in s and "quest rewards (x3)" in s, s

        # v5 (default): VP only.
        v5 = os.path.join(t, "v5")
        s = run("patch", v5, "--parts", "rewards")
        assert "VP only" in s and "0 race prize factors and 868 series rewards" in s and "694 quest rewards" in s, s
        assert not os.path.exists(os.path.join(v5, "data", "ttr.dat.nct"))
        e5 = dec(open(os.path.join(v5, "data", "events.dat.nct"), "rb").read())
        j5 = dec(open(os.path.join(v5, "data", "jobs.bin.nct"), "rb").read())
        for at in fs:
            assert e5[at:at + 4] == eo_[at:at + 4]
        for new, base, tok in ((e5, eo_, E.EV_REWARD), (j5, jo, E.JOBS_REWARD)):
            got = [(k, int(v)) for k, v in E.strings_tokens(new, tok)]
            want = [(k, int(v) * (3 if k == b"vp" else 1)) for k, v in E.strings_tokens(base, tok)]
            assert got == want
        s = run("check", v5)
        assert "VP (x3)" in s and "quest VP (x3)" in s and "race prize" not in s and "quest rewards (x" not in s, s
        # over v4's folder: back to v5, ttr.dat back to develified
        run("patch", rw, "--parts", "rewards")
        er = bytearray(dec(open(os.path.join(rw, "data", "events.dat.nct"), "rb").read()))
        assert er[lts_at] == ed[lts_at]                                      # the stand-in date byte is kept
        er[lts_at] = eo_[lts_at]
        assert bytes(er) == e5
        assert dec(open(os.path.join(rw, "data", "ttr.dat.nct"), "rb").read()) == to_
        jr = dec(open(os.path.join(rw, "data", "jobs.bin.nct"), "rb").read())
        for at, dg in E.gold_strings(jr):                                    # rw also has quests
            assert set(jr[at:at + len(dg)]) == {ord("0")}
        assert E.strings_tokens(jr, E.JOBS_REWARD) == E.strings_tokens(j5, E.JOBS_REWARD)
        # v5 default parts: no rewards; multiplier 1 restores.
        dp = os.path.join(t, "dp")
        s = run("patch", dp)
        assert "cars+quests+upgrades" in s and "x3" not in s, s
        assert set(os.listdir(os.path.join(dp, "data"))) == {"jobs.bin.nct"}
        jd_ = dec(open(os.path.join(dp, "data", "jobs.bin.nct"), "rb").read())
        assert E.strings_tokens(jd_, E.JOBS_REWARD) == E.strings_tokens(jo, E.JOBS_REWARD)
        assert "VP" not in run("check", dp) and "rewards" not in run("check", dp)
        run("patch", rw, "--parts", "rewards", "--rewards-version", "4")      # x3 everything again
        run("patch", rw, "--parts", "rewards", "--rewards-version", "4", "--reward-multiplier", "1")
        er = bytearray(dec(open(os.path.join(rw, "data", "events.dat.nct"), "rb").read()))
        er[lts_at] = eo_[lts_at]
        assert bytes(er) == eo_
        assert dec(open(os.path.join(rw, "data", "ttr.dat.nct"), "rb").read()) == to_
        jr = dec(open(os.path.join(rw, "data", "jobs.bin.nct"), "rb").read())
        assert E.strings_tokens(jr, E.JOBS_REWARD) == E.strings_tokens(jo, E.JOBS_REWARD)
        s = run("check", rw)
        assert "VP (x" not in s and "race prize" not in s and "quest rewards (x" not in s and "prize gold" not in s, s
        v2 = os.path.join(t, "v2")
        run("patch", v2, "--parts", "rewards", "--rewards-version", "2")
        assert not os.path.exists(os.path.join(v2, "data", "ttr.dat.nct"))
        bad_t = os.path.join(t, "bad_t", "data")
        os.makedirs(bad_t)
        open(os.path.join(bad_t, "ttr.dat.nct"), "wb").write(dec(struct.pack("<I", 2) + to_[4:]))
        run("patch", os.path.dirname(bad_t), "--parts", "rewards", ok=False)
        run("patch", os.path.join(t, "x"), "--parts", "rewards", "--reward-multiplier", "0", ok=False)
        bad_e = os.path.join(t, "bad_e", "data")
        os.makedirs(bad_e)
        open(os.path.join(bad_e, "events.dat.nct"), "wb").write(dec(eo_[:4] + struct.pack("<I", 0x81) + eo_[8:]))
        run("patch", os.path.dirname(bad_e), "--parts", "rewards", ok=False)

        # Refused.
        run("patch", os.path.join(t, "x"), "--parts", "fuel", ok=False)
        run("patch", os.path.join(t, "x"), "--divisor", "1", ok=False)
        bad = os.path.join(t, "bad")
        name = sorted(os.listdir(E.CARS))[0]
        shutil.copytree(os.path.join(out, "vehicles"), os.path.join(bad, "vehicles"))
        p = os.path.join(bad, "vehicles", "data", name)
        b = bytearray(dec(open(p, "rb").read()))
        _, at = E.price_at(bytes(b))
        struct.pack_into("<i", b, at, 1)                                   # R$ price changed
        open(p, "wb").write(dec(bytes(b)))
        run("patch", bad, "--parts", "cars", ok=False)
        open(os.path.join(t, "e.bin"), "wb").write(dec(bytes(4) + eo[4:]))
        run("--economy", os.path.join(t, "e.bin"), "patch", os.path.join(t, "y"), "--parts", "upgrades", ok=False)
        os.makedirs(os.path.join(t, "z", "data"))
        open(os.path.join(t, "z", "data", "jobs.bin.nct"), "wb").write(dec(jo.replace(b"GOLD:", b"GOLX:", 1)))
        run("patch", os.path.join(t, "z"), "--parts", "quests", ok=False)
    print("ok: rr3_economy.py")


if __name__ == "__main__":
    main()
