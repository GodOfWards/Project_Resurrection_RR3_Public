# Economy: cheaper cars, free quest skips, cheaper M$ upgrades (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #797. Tool: `tools/rr3_economy.py` (v5). Details:
[details/economy-details.md](details/economy-details.md). Research:
[analysis/philoufox-lib.md](../analysis/philoufox-lib.md),
[analysis/economy-rewards.md](../analysis/economy-rewards.md) (rewards).

**Credit:** based on PhilouFox's economy rework (Project Resurrection
Discord, 2026-11-13), which he offered for us to use. The tool re-makes it
on develified game data, with Tom's choices.

**Status:** v5 (rewards stay ×1, VP too, Tom 2026-11-20) written 2026-11-20; v4 (VP ×3 too, PR #949) written 2026-11-19; v3 (WTT/TTC prize gold, PR #946) written 2026-11-19; v2 (`rewards`, Tom
2026-11-18, PR #943) written 2026-11-18; v1
(PR #809) written 2026-11-16. Checks only. Not deployed, not tested in game.

## What it does

Changes game data files only. The server sends them through its asset update, so **no build is needed**.

| Part | File | Change |
|---|---|---|
| `cars` | `vehicles/data/*.bin.nct` (all 540 cars) | Gold and M$ prices divided by 2 (rounded down, at least 1). R$ prices unchanged |
| `quests` | `data/jobs.bin.nct` | Skipping a quest goal costs nothing (all 4,235 skip costs set to 0) |
| `upgrades` | `.depot/economy.bin` | M$ upgrade costs divided by 2. Gold and R$ upgrade costs unchanged |
| `rewards` (on request only) | `data/events.dat.nct`, `data/jobs.bin.nct` | **Not used: rewards stay as EA's** (Tom 2026-11-20). Since v5 it isn't a default part, so a plain `patch` multiplies no reward. `--parts rewards` still writes VP ×3 (or `--rewards-version 2`–`4`: the older ×3 versions) for testing. `--reward-multiplier 1` puts a folder an older run left ×3 back to EA's values (details §5) |

`--divisor N` divides by another number instead of 2 (cars and M$ upgrades).
`--reward-multiplier N` (with `--parts rewards`) multiplies by another number instead of 3; 1 restores EA's values.

**VP and the Seasons rounds (#648):** VP stays as EA's, so the short rounds
listed in #648 stay short (every round being open only helps the WTT/TTC
VP arrive in time). VP ×3 would have made 37 of 39 rounds reachable
(`--parts rewards`), but Tom chose ×1 (2026-11-20).

## Who gets it

- Android phones that take CC's asset update. Not iPhones (CC sends them no asset updates).
- The change shows after the game restarts.

## Make the files

```sh
# Car files first from rr3_car_unlocks.py, jobs.bin from rr3_quests.py and events.dat from rr3_wtt_dates.py, if those are served too:
python3 tools/rr3_car_unlocks.py patch game/vehicles/data assets --parts dates
# then the economy on top (it keeps what is already in assets/):
python3 tools/rr3_economy.py patch assets
python3 tools/rr3_economy.py check assets
# last: shared quests pay VP to every round they sit in (#648, shared-quest-vp.md)
python3 tools/rr3_shared_vp.py patch assets
```

`assets/` is then laid out like the phone's `.depot/`
(`vehicles/data/…`, `data/jobs.bin.nct`, `economy.bin`; `data/events.dat.nct` and `data/ttr.dat.nct` only with `--parts rewards`). Copy it into the
asset update folder. Try the tester set (`--asset-test`) first.

**Order matters.** `rr3_car_unlocks.py`, `rr3_quests.py` and
`rr3_wtt_dates.py` read EA's files from `game/` and would put EA's values
back. Run them first, then this tool. `rr3_shared_vp.py` runs after this tool; to run
this tool again on the same folder, first `rr3_shared_vp.py patch assets
--restore` (this tool refuses its longer VP strings).

## Side effects and open points

- **Car prices:** the meaning of two of the four changed fields (a second
  gold value and a second M$ value) is not traced. All four are halved
  together, as PhilouFox did.
- **Quest skips:** that the `GOLD:<n>` string is the skip cost is
  inferred from the skip code (it takes gold or M$). It is not traced from
  the string to the screen.
- **`economy.bin` is new to our asset update:** it sits in `.depot/`
  itself, not `data/`. Whether the asset update can replace it is untested.
- **OMP, WTT, leaderboards:** nothing changes on the server. Prices only
  change what a car or upgrade costs on the phone.
- **events.dat** isn't written by the default parts. Only `--parts rewards`
  rewrites it (longer amounts, file grows).
- **The store is still free** (`store@v2`), so the cheaper prices mostly
  matter for players who don't use it (#797).

---

Detailed version: [details/economy-details.md](details/economy-details.md).
