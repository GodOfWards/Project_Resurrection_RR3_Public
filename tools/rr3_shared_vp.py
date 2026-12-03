#!/usr/bin/env python3
"""Give the VP of a quest that sits in several Seasons rounds to every one of
those rounds, in data/jobs.bin.nct sent by the server's asset update (issue
#648). v1 (Tom, 2026-11-19). No lib patch. Part of Project Resurrection's
work on Real Racing 3. Not affiliated with, endorsed or supported by
Electronic Arts.

Reported by PhilouFox (Discord, 2026-11-13). Research:
analysis/reused-series-vp.md. Guide: docs/shared-quest-vp.md.

Why: a `vp:<amount>:<ROUND>:<bonus|regular>` reward credits exactly the round
it names (Reward_VP, 0x9d3f94 -> round lookup 0x9ae77c). 32 quests sit in
two or three rounds (championships.bin round streams), and EA tagged every
VP reward of each one with its newest round only. A quest pays once, so its
older rounds never get that VP.

What v1 does: in jobs.bin's reward table, every `vp:` token of those 32
quests that names the quest's newest round becomes one token per round of
the quest, same amount and type:

  vp:250:2024_ROUND_08:bonus
    -> vp:250:2021_ROUND_1:bonus;vp:250:2022_ROUND_05:bonus;vp:250:2024_ROUND_08:bonus

Finishing a goal (or stage) once then credits all the quest's rounds. Other
tokens of the string (car:, MDOLLARS:, ...) are kept, and so is the amount
found in the file (rr3_economy.py's multiplier stays).

The reward table (decoded 2026-11-19): right after the quest stages, at
0x32fdb8 in develified (found by its start, since rr3_economy.py's longer
strings before it move it): u32 count (1229), then per record a u32-length
name (`<QUEST>_STAGE_nn_GOAL_mm_REWARD_kk`, `reward_<quest>_stage_N`, each
with `_alt`/`_ALT`/`_alt_2`/`_REWARD_2` variants), a u32-length
description (mostly empty), three u32 and the u32-length reward string. All
694 `vp:` tokens of jobs.bin sit in it. The game reads jobs.bin in sequence
(JobReader 0x1170d74, stream reader 0x1375b70), so the file can grow; it
already does under rr3_economy.py v2+.

**Order:** run this tool LAST on a folder: after rr3_quests.py and
rr3_economy.py. rr3_economy.py refuses a reward string that differs from
develified beyond its amounts; to run it again, first `patch OUT --restore`
(back to one round per token), then rr3_economy.py, then this tool.

  rr3_shared_vp.py patch OUT [--jobs FILE] [--restore]
  rr3_shared_vp.py check DIR
  rr3_shared_vp.py list [--jobs FILE]

`patch` reads OUT/data/jobs.bin.nct if another tool put it there, else
--jobs (develified: game/data/jobs.bin.nct), and writes OUT/data/jobs.bin.nct.
Running it twice gives the same file. `check` says whether a folder's
jobs.bin has it. `list` prints each quest, its rounds and its VP per round.
The .nct key comes from the develified lib (--lib).
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rr3_nct  # noqa: E402

VERSION = 1
GAME = os.path.join(HERE, "..", "game")
LIB = os.path.join(GAME, "develified-libRealRacing3.so.gz")
JOBS = os.path.join(GAME, "data", "jobs.bin.nct")
TABLE_AT = 0x32FDB8                      # reward table count in develified; other tools' strings before it
TABLE_COUNT = 1229                       # can move it (rr3_economy.py), so it is found by its start:
TABLE_START = struct.pack("<II", TABLE_COUNT, 59) + b"2021_F1_ESPORTS_GLOBAL_CHALLENGE_STAGE_01_GOAL_04_REWARD_01"

# Quests that sit in more than one round: championships.bin round streams
# (analysis/championship-rounds.csv) with the series key -> quest name
# (`X_SERIES_TITLE` -> goal rewards `X_STAGE_..`; `SERIES_TITLE_X` -> stage
# rewards `reward_x_stage_N`). Rounds oldest first; EA's VP names the last.
# tools/tests/rr3_shared_vp_test.py derives this list from the data again.
SHARED = {
    "stage:path_of_defiance": ("2022_ROUND_03", "2024_ROUND_08"),            # series 251
    "stage:furai_rising": ("2022_ROUND_01", "2024_ROUND_03"),                # 257
    "stage:inheritance": ("2021_ROUND_4", "2023_ROUND_06"),                  # 332
    "stage:motorfiesta_2": ("2021_ROUND_5", "2023_ROUND_02"),                # 379
    "stage:trackday_f8tributo": ("2021_ROUND_10", "2024_ROUND_03"),          # 589
    "stage:aggressive_ambition": ("2021_ROUND_2", "2023_ROUND_05"),          # 643
    "stage:pinnacle_of_performance": ("2021_ROUND_2", "2022_ROUND_04", "2023_ROUND_07"),  # 693
    "stage:brabham_royale": ("2021_ROUND_6", "2023_ROUND_04"),               # 748
    "stage:first_flight": ("2021_ROUND_8", "2023_ROUND_06"),                 # 828
    "RD_LONGTAIL_LEGACY": ("2021_ROUND_7", "2023_ROUND_05", "2025_ROUND_02"),  # 852
    "CIRCUIT_BREAKER": ("2021_ROUND_7", "2024_ROUND_02"),                    # 863
    "CD_VENOM_F5": ("2021_ROUND_6", "2022_ROUND_06", "2024_ROUND_04"),       # 877
    "CD_DIVO": ("2021_ROUND_9", "2023_ROUND_08"),                            # 905
    "HYBRID_HIGHWAY": ("2021_ROUND_1", "2022_ROUND_05", "2024_ROUND_08"),    # 960
    "CD_LA_VOITURE_NOIRE": ("2021_ROUND_3", "2022_ROUND_05", "2024_ROUND_05"),  # 1001
    "TUNED_QUEST_BOLIDE": ("2021_ROUND_4", "2022_ROUND_06", "2024_ROUND_03"),  # 1016
    "RD_BLACKWING": ("2021_ROUND_7", "2022_ROUND_08"),                       # 1041
    "CD_APOLLO_INTENSA_EMOZIONE": ("2021_ROUND_6", "2023_ROUND_04"),         # 1060
    "TUNED_QUEST_JESKO": ("2021_ROUND_7", "2022_ROUND_08", "2025_ROUND_03"),  # 1084
    "TUNED_QUEST_VALHALLA": ("2021_ROUND_9", "2023_ROUND_01"),               # 1124
    "TD_BLACK_SERIES": ("2021_ROUND_10", "2024_ROUND_02"),                   # 1155
    "TUNED_QUEST_STRADALE": ("2022_ROUND_01", "2024_ROUND_02"),              # 1157
    "TUNED_QUEST_DAYTONASP3": ("2022_ROUND_03", "2024_ROUND_06"),            # 1207
    "TD_NISMO_R33": ("2022_ROUND_04", "2025_ROUND_02"),                      # 1213
    "TUNED_QUEST_HUAYRA_R": ("2022_ROUND_05", "2024_ROUND_01"),              # 1256
    "TD_V12_SPEEDSTER": ("2022_ROUND_05", "2024_ROUND_06"),                  # 1260
    "TD_MONZA_SP1": ("2022_ROUND_06", "2024_ROUND_01"),                      # 1287
    "TDRADICALSR10XXR": ("2022_ROUND_07", "2024_ROUND_08"),                  # 1303
    "TD_MCLAREN_ARTURA": ("2023_ROUND_04", "2025_ROUND_01"),                 # 1415
    "TUNED_QUEST_PAGANI_UTOPIA": ("2023_ROUND_04", "2025_ROUND_02"),         # 1416
    "TUNED_QUEST_JESKO_ABSOLUT": ("2023_ROUND_05", "2025_ROUND_01"),         # 1436
    "RACE_DAY_ACURA_ARX_06": ("2023_ROUND_06", "2025_ROUND_01"),             # 1457
}

GOAL_NAME = re.compile(r"(.+?)_STAGE_\d+_GOAL_\d+_REWARD_\d+(?:_alt.*)?$", re.I)
STAGE_NAME = re.compile(r"reward_(.+?)_stage_\d+(?:_.*)?$")
VP = re.compile(rb"vp:(\d+):([0-9A-Za-z_]+):(bonus|regular)")


class Bad(Exception):
    pass


def quest_of(name):
    """SHARED key a reward record name belongs to, or None."""
    m = GOAL_NAME.match(name)
    if m:
        return m.group(1)
    m = STAGE_NAME.match(name)
    return "stage:" + m.group(1) if m else None


def records(d):
    """[(name, reward string offset, reward string)] of the reward table;
    also the table's end."""
    at = d.find(TABLE_START)
    if at < 0 or d.find(TABLE_START, at + 1) >= 0:
        raise Bad(f"jobs.bin: reward table ({TABLE_COUNT} records) not found once (not develified's layout?)")
    p, out = at + 4, []

    def string(p):
        n = struct.unpack_from("<I", d, p)[0]
        s = d[p + 4:p + 4 + n]
        if n > 4096 or len(s) != n or not all(32 <= c < 127 for c in s):
            raise Bad(f"jobs.bin: bad string at 0x{p:x}")
        return s, p + 4 + n

    for _ in range(TABLE_COUNT):
        name, p = string(p)
        _, p = string(p)                       # description
        p += 12                                # three u32
        at = p
        reward, p = string(p)
        out.append((name.decode(), at, reward))
    return out, p


def rewrite(reward, rounds, restore):
    """The reward string with each `vp:` token for the quest's newest round
    expanded to one token per round (or, with restore, the tokens for its
    other rounds taken out again). Rewards are `;`-separated."""
    newest = rounds[-1].encode()
    others = {r.encode() for r in rounds[:-1]}
    parts = reward.split(b";")
    toks = [VP.fullmatch(x) for x in parts]
    if restore:
        keep = [x for x, t in zip(parts, toks) if not (t and t.group(2) in others)]
        return b";".join(keep)
    if {t.group(2) for t in toks if t} >= {r.encode() for r in rounds}:
        return reward                          # already expanded
    out = []
    for x, t in zip(parts, toks):
        if t and t.group(2) == newest:
            out += [b"vp:%s:%s:%s" % (t.group(1), r.encode(), t.group(3)) for r in rounds]
        else:
            out.append(x)
    return b";".join(out)


def patch(d, restore=False):
    """(new jobs.bin, records changed, tokens for a round other than the
    newest seen, so left as they are)."""
    recs, _ = records(d)
    out, prev, changed, odd = [], 0, 0, []
    for name, at, reward in recs:
        q = quest_of(name)
        if q not in SHARED or b"vp:" not in reward:
            continue
        rounds = SHARED[q]
        for t in VP.finditer(reward):
            if t.group(2).decode() not in rounds:
                odd.append(f"{name}: {t.group(0).decode()}")
        new = rewrite(reward, rounds, restore)
        if new != reward:
            changed += 1
            out += [d[prev:at], struct.pack("<I", len(new)), new]
            prev = at + 4 + len(reward)
    out.append(d[prev:])
    return b"".join(out), changed, odd


def state(d):
    """(records expanded, records with a shared quest's VP)."""
    recs, _ = records(d)
    expanded = total = 0
    for name, _, reward in recs:
        q = quest_of(name)
        if q in SHARED and b"vp:" in reward:
            total += 1
            got = {t.group(2).decode() for t in VP.finditer(reward)}
            expanded += all(r in got for r in SHARED[q])
    return expanded, total


def per_round(d):
    """{quest: {round: VP}} of the shared quests."""
    recs, _ = records(d)
    out = {q: {} for q in SHARED}
    for name, _, reward in recs:
        q = quest_of(name)
        if q in SHARED:
            for t in VP.finditer(reward):
                r = t.group(2).decode()
                out[q][r] = out[q].get(r, 0) + int(t.group(1))
    return out


def crypt(b, lib):
    return rr3_nct.crypt(b, lib)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", default=LIB, help="develified lib, for the .nct key")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("patch")
    p.add_argument("out", help="folder laid out as the phone's .depot/")
    p.add_argument("--jobs", default=JOBS, help="jobs.bin.nct to start from when OUT has none (develified)")
    p.add_argument("--restore", action="store_true", help="back to one round per token (EA's)")
    c = sub.add_parser("check")
    c.add_argument("dir")
    l_ = sub.add_parser("list")
    l_.add_argument("--jobs", default=JOBS)
    a = ap.parse_args()
    lib = rr3_nct.read_lib(a.lib)
    try:
        if a.cmd == "patch":
            dst = os.path.join(a.out, "data", "jobs.bin.nct")
            src = dst if os.path.exists(dst) else a.jobs
            new, k, odd = patch(crypt(open(src, "rb").read(), lib), a.restore)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, "wb").write(crypt(new, lib))
            e, t = state(new)
            print(f"{dst}: shared-vp v{VERSION} {'restored' if a.restore else 'patched'}: {k} reward strings changed, "
                  f"{e} of {t} expanded" + (" (on top of OUT's jobs.bin)" if src == dst else ""))
            for o in odd:
                print(f"note: {o} names a round its quest is not in; left as it is")
        elif a.cmd == "check":
            p_ = os.path.join(a.dir, "data", "jobs.bin.nct")
            if not os.path.exists(p_):
                sys.exit(f"{a.dir}: no data/jobs.bin.nct")
            e, t = state(crypt(open(p_, "rb").read(), lib))
            print(f"shared-vp: {'patched v1' if e == t else 'develified' if e == 0 else 'partly patched'} "
                  f"({e} of {t} reward strings of the {len(SHARED)} shared quests pay every round)")
        else:
            d = crypt(open(a.jobs, "rb").read(), lib)
            for q, by in per_round(d).items():
                print(f"{q}: rounds {', '.join(SHARED[q])}; VP (with _alt alternatives) " + ", ".join(f"{r} {v}" for r, v in sorted(by.items())))
    except Bad as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
