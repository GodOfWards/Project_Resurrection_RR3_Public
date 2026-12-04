# Car group balance (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../group-balance.md](../group-balance.md). Issue #1433. Tool:
`tools/rr3_balance_report.py` v1, test `tools/tests/rr3_balance_report_test.py`.
Findings: [../../analysis/group-balance.md](../../analysis/group-balance.md).
Read-only: no lib, APK, game data or server file is changed.

## 1. Groups

`GROUP` is a key of `tools/rr3-omp-groups.json` (`--groups`), e.g.
`PRR_GT3_2018_19`, or car ids `319,320,…`. The group's cars make the
median; `stats --extra ID,…` adds cars shown with `*`, outside the median.

## 2. `stats`: the car files

Each car file `vehicles/data/<id>_<year>_<make>_<model>.bin.nct` is
decrypted with the lib's `.nct` key (`rr3_nct.py`, default lib
`game/develified-libRealRacing3.so.gz`) and checked by `rr3_car_pr.parse`
(format `0x47`, whole layout). The stats are read in `CarDesc::load`'s
order ([../../analysis/hidden-cars.md](../../analysis/hidden-cars.md),
[../../analysis/car-physics-data.md](../../analysis/car-physics-data.md) §2):

| Read | Field | Used |
|---|---|---|
| u32 version, u32 id, str year, make, model, u32, str class | | |
| u32 ×7 | +0x70 performance model, +0x74, **+0x5dc mass lb**, **top speed mph stock**, **max**, +0x368, +0x36c | mass, top |
| f32 ×6 | **0-60 s** stock/max (+0x360/+0x364), **braking ft** (+0x370/+0x374), **grip g** (+0x378/+0x37c) | z60, brake, grip |
| str | drivetrain | drive |
| str ×3, u32 ×4, str ×2, u32 ×3, str ×6, u32 ×12, str ×2, u32 ×4 | sounds and others | skipped |
| u32 n + n × 2 str, twice | | skipped |
| u32, str, str | | skipped |
| u32 ×12 | +0x570 = gear count | gears |
| f32 × gears, f32 | ratios, +0x5d8 | skipped |
| str | upgrade plan (`carupgrade.upgrades.nct`) | plan |

Checked against the three cars decoded by hand in `car-physics-data.md`
§2 (Z4 GT3 101, M3 Coupé 109, Fusion NASCAR 188: mass, top speed, 0-60,
braking, grip and ratios all match). Stock PR is the file's min PR
(`rr3_car_pr.py`, #719).

## 3. `laps`: CC's files

Defaults are `data/<file>` beside the script, as CC's (on the box: copy
`rr3_balance_report.py` beside `rr3_cc_server.py`; it imports
`rr3_build_policy.py` from there for the blocklist). The `.csv` tables
fall back to the repo's `tables/`. `--groups` defaults to
`rr3-omp-groups.json` beside the script; on the box give car ids or
`--groups PATH`.

| Option | Default | Used for |
|---|---|---|
| `--omp-results` | `data/rr3-omp-results.jsonl` | OMP laps (`off` to skip) |
| `--race-history` | `data/rr3-race-history.jsonl` | TT and Race Selector laps (`off` to skip) |
| `--lb-banned`, `--lb-testers`, `--blocklist` | `data/lb-banned.txt`, `data/lb-testers.txt`, `data/blocklist.txt` | members left out |
| `--members N,…` | none | only these members; the three lists are then ignored |
| `--event-index` | `data/event-index.csv` | TT event → track name |
| `--track-names` | `data/track-names.csv` | track id → name (OMP, Race Selector) |
| `--car-pr` | `data/car-pr.csv` | stock PR per car |
| `--cars` | `data/car-index.csv` | car names |
| `--top`, `--min-members` | 5, 3 | the "top" figure |
| `--since YYYY-MM-DD` | none | races (`started`) and records (`t`) from that UTC day on |

### 3.1 Sources

| Source | Records | Lap | Track | Left out |
|---|---|---|---|---|
| `omp` | each player row of each settled race | `best_lap_ms` (MP's lap rows, CC v5.95; `0xFFFFFFFF` = none) | the race's `track` id | disputed races; guests (no member); untrusted members |
| `tt` | race history lines, `mode` 13, event ≠ 18130 | `time_ms` | the event's `track` name in `event-index.csv` | events not in the index; not stock; car stats off; untrusted |
| `selector` | race history lines, event 18130 | `time_ms` | `f3` (track id, #725) | no `f3`; not stock; car stats off; untrusted |

- **Stock:** `|pr − stock PR| ≤ 0.05` (`PR_TOL`, like CC's t6). OMP rows have
  no PR; OMP races are stock on every Android PRR build since b51
  (`omp=…+stock@v2`).
- **Car stats off:** the record's 4 stats (`stats[1:5]`, rounded to 3
  places as CC's `stats_tuple`) differ from the car's most common stats
  among the kept records. A modified car shows other stats; a record
  without stats is kept.
- **Lap range:** 0 < ms ≤ 30 min (CC's `TIME_MAX_MS`).
- The sources stay apart: TT event tracks are named by time of day
  (`Bathurst Night`), OMP and Race Selector by track id.

### 3.2 Figures

For each source and track, each member's best lap per car, then per car:

- **Members, Best:** members with a best; the fastest of them (may be a
  cheat or an outlier; for reading only).
- **Top:** median of the `--top` fastest bests, with `--min-members` or
  more; **Gap:** top / median of the cars' tops − 1 (needs 2+ cars).
- **Paired (n):** for every member with bests in 2+ group cars on the
  track: best / that member's median over their cars − 1; the median of
  those per car, n = members.

Per source, **paired over every track**: the same values, all tracks
together (each member-track counts once).

Output: totals first and last, a "left out" line with counts, then per
source. Member ids, names, keys and IPs are never printed.

## 4. Test

`python3 tools/tests/rr3_balance_report_test.py`: made-up OMP results, race
history and lists (gaps, paired figures, every "left out" rule, Race
Selector by `f3`, `--members`, `--since`, no member ids); with `game/`
present, the GT3 stats (720S 176 mph, Bentley 100 ft / 1.70 g, stock PR
spread 0.20). 18 checks, all passing (2026-12-03).
