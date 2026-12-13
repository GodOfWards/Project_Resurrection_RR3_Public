# Legal car stats: can CC tell, from the game data alone, which (top speed, 0-60, braking, grip) a car can have at a PR? (research, 2026-12-07)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1498, proposal D1 ("Exact legal stats", replacing t8's 2–3 %
tolerance and its trusted-members baseline; t8 history in #771). Related:
[car-pr.md](car-pr.md), [car-physics-data.md](car-physics-data.md),
[car-upgrade-prices.md](car-upgrade-prices.md), [omp-bop.md](omp-bop.md),
[imgui-stat-overrides.md](imgui-stat-overrides.md),
[race-stats.md](race-stats.md) §3,
../docs/details/cheat-detection-details.md §15–16.

**Method:** the develified lib (`libRealRacing3.so` md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) was disassembled with capstone, and
`carupgrade.upgrades.nct` plus the 540 car files from `game/vehicles/data/`
were decrypted with `tools/rr3_nct.py`. The formulas below were then
re-implemented in float32 (numpy, and plain Python with `struct`) and run
over every car. [dis] = read in code; [calc] = computed from the data with
that code; [I] = inferred. **Nothing here is tested in game or against
the box's race history.**

## Verdict

**Feasible for the 465 Legacy cars; partly for the 75 Power2 cars.**

- **Legacy (465 cars):** the 4 stats and the PR are fixed functions of
  the car's upgrade levels, one level per part. Every car has at most 7
  parts with up to 10 levels each, so a car has 400 to 230,400 level
  combinations, 27.1 million in all [calc]. Both checks pass: car 194 stock
  gives (225, 3.9, 99, 1.3) at PR 51.17, and car 61 fully upgraded gives
  (179, 4.5, 100, 1.07) at PR 29.6. In both cases it is the **only** legal
  tuple at that PR [calc].
- **One PR has many legal tuples.** At PR rounded to 0.01 there are 47 on
  average and up to 708 (exact float PR: up to 189). Different upgrade
  paths reach the same PR, which is why t8 v6.14 flagged honest cars
  (#771). Even so, **a single-stat edit never landed on a legal tuple:**
  0 of 5,000 samples on each of 5 cars for 0-60 −0.05 s and −0.01 s,
  top speed +1 mph, grip +0.01 g and braking −1 ft [calc]. That held with
  a rounding slack of ±0.001 per stat and ±0.01 PR (0 of 3,000 on 3 cars,
  down to +0.5 mph and +0.005 g).
- **Power2 (75 cars):** the formula is traced (§4), but it depends on
  numbers not read here: three `economy.bin` floats, a static-data list
  length, and the car's **Motorsport Crew** levels (crew member level,
  principal points). The data alone doesn't give the legal set yet.
- **Two other legal sources can move the stats outside upgrades** (§5):
  car servicing and wear (a percent-of-stock modifier) and the
  `STATS_OVERRIDE` feat (career jobs). Neither has been seen in a record,
  and both are open.
- **Correction:** the 10451 stats are **not** the garage car's (as
  [imgui-stat-overrides.md](imgui-stat-overrides.md) §6 says). They are a
  snapshot of the race car's performance, taken when the track loads (§1).
  The conclusion there still holds: the debug override is attached later,
  so the record never shows it.

## 1. What the 10451 record carries

`UploadResultTask::Start` 0xf4bca0 fills a 0x44-byte record at
`x29-0x90` [dis]:

| Memory | Wire (CC `race_history`) | Source |
|---|---|---|
| `-0x6c` | r[9] car | `[[car+0x4938]]` (car id) |
| `-0x68` | r[12] ("stats[0]", 0 in practice) | `car+0x4990` or `+0x4998` by byte `car+0x4996` |
| `-0x64` | r[10] | `fcvtzs` of protected float `[game+0x10d88]+0x88` |
| `-0x60` | r[11] **PR** | `0xca433c(desc, f)` = `max(minPR + (maxPR − minPR)·f, 0.1)`, float32; 0 if max = min. **No +0.01.** `f` = upgrade fraction of the garage car (0xca79a8 slot 0x80, after `0x1311b30` copies the car into the global record) |
| `-0x5c..-0x50` | r[13..16] **stats** | protected floats `[game+0x10d88]+0xa0/+0xb8/+0xd0/+0xe8`: top speed mph, 0-60 s, braking ft, grip g, float32 |

The builder 0xf4b520 writes the fields in the order m0, m1, m3, m4, m5, m2,
m6..m9, m11, m12, m10, m13..m16. That is why CC's indexes don't follow
memory order [dis].

**Where `[game+0x10d88]+0x88..+0xe8` come from:** `GameMode::TrackLoaded`
0xf14940 (called from level load 0xb05810 at 0xb07e00) reads the player's
race car `[[cars]+0x5508]`, its performance object `car+0x2d8`, through
the getters 0x12f4df4 / dfc / d4c / d44, and stores the 4 stats plus a
score in protected floats [dis]. The score is
`0.4 × (0.1·top + 8·(20 − 0-60) + 0.2·(250 − braking) + 25·grip)` (the
same constants as at 0xf4c098).

**Precision:** the stats and PR travel as float32. CC rounds them when it
stores the race history: stats to 3 decimals (`rr3_cc_server.py`
`stats_tuple`, race-history line writer), PR to 2. At that rounding,
12,957 of the 27.1 M legal tuples merge with another one at the same PR.
Both are legal, so this does no harm [calc].

**OMP uses the same snapshot.** FinishedMatch's 4 stats and `m+0x88`
are read at 0xf14ce0..0xf14f20 ([omp-bop.md](omp-bop.md) §8,
[online-multiplayer.md](online-multiplayer.md) "OMP lap times"). That range
is inside `GameMode::TrackLoaded` 0xf14940 [dis], so FinishedMatch
reports the load-time stats too [I]. #1498 D2 would then catch edited
files but **not** a debug override attached during the race. That
corrects the "OMP FinishedMatch: yes" row of
[imgui-stat-overrides.md](imgui-stat-overrides.md) §6.

**The garage-car object** that 0xf4c03c..0xf4c094 builds (0x12f5028 →
0x12f443c) feeds only the **degraded-car gate**. Outside Time Trial, the
upload is skipped when the race car's score is below the garage car's
("Skipped upload because player raced with a degraded car") [dis].

## 2. Legacy stats (465 cars, `desc+0x70` = 1)

Recompute, `LegacyCarPerformance` slot 0xe0 = 0x12fc5b0 [dis]:

```
s = stock                     # +0x498..: (float)topMin, 0-60, braking, grip (init 0x12f4b8c)
apply(+0x4f8)                 # upgrades, type 1
apply(+0x520)                 # type 4 with all values 0 (0x13115ec): no effect
apply(+0x50c)                 # servicing/wear, type 2 (0xca5308, §5)
apply(+0x4b0)                 # one extra modifier (setter 0x12f4c68; its callers not traced)
apply(each in list +0x538)    # feats etc. (omp-bop.md §1–2)
```

Type 1 (0x1309aa8): `s_i += v_i × (max_i − min_i)`, float32. For top
speed the range is `(float)(int max − int min)` from the protected
`desc+0x348` / `+0x330`.

**Upgrade modifier** (0x1311660 → 0x15548ec → 0x1551130 per part) [dis]:
`v_stat` = the sum, over parts in plan order and over levels
`l < fitted level`, of the per-level share of that part for that stat.
Each level adds its share of stat A, then of stat B, in float32. An
8th slot (plan `+0x58`, level `+0x60`) holds a built-in "Top Speed 1.0,
Brakes 2.0" entry (0x155572c), the **buff**. Its level is the save field
`m_nBuffLevel` (§11): 0 on an honest car, so it adds nothing there.

**Per-level share** (0x1552bf8):
`share(part, l, stat) = curve(part.curve, l, n) × (pct / total_pct[stat])`,
float32, where:
- `pct` = the part's `"Stat; N"` integer for that stat (A first, else
  B);
- `total_pct[stat]` = the sum of those integers over the plan's parts (100
  in the plans checked);
- `n` = the part's level count: the levels before the first empty level
  name, 1..10.

**Curve** (0x1552e2c): `p_k = c_k / Σc` (float32, `c` = one of the 5 curves
FAST, SLOW, SLOWER, LINEAR, ANTISLOWER, 10 ints each). With `n` = 10 the
share is `p_l`. Otherwise `g = 10 // n`, `v_j = Σ_{k<g} p_{j·g+k}` for
`j < n` (sums from 0 in order), then each `v_j / Σv`. With `n` = 3, `p_9`
is dropped and the rest are re-normalised.

**PR fraction** (slot 0x80 → 0x1555150, Legacy) [dis]:

```
num = Σ_part  (L ≥ n ? w·n + 5w : w·L + 5·(w·(L/n)))     # w added L times, in order
den = Σ_part  (w·n + 5w)
f   = clamp(num / den, 0, 1)
```

Here `w` is the part's weight: the third float of the parts table
(Engine 48, Drivetrain 45, Body 36, Suspension 41, Exhaust 41, Brakes 32,
Tires & Wheels 38; map `+0x150`, loaded at 0x1558024), and 5 is the
file's float at `+0x104`. The PR then follows from §1.

Level codes `" G"`, `" L"` (and `" L G"`) set per-level flags
(0x1552998: `L` → `+0x18`, `G` → byte `+0x24`). They don't enter any of
the above [dis].

## 3. `carupgrade.upgrades.nct`: plan layout (0x155191c)

After the header in [car-upgrade-prices.md](car-upgrade-prices.md) §1,
each of the 329 plans is laid out as follows (all strings are `u32 len +
bytes`; parsed to the exact end of the file, 603,513 bytes) [dis + calc]:

```
str name
8 × str part name          (Engine, Drivetrain, …; empty = unused; used ones come first)
8 × str curve name
8 × str "Stat A; pct"      (Top Speed | Acceleration | Brakes | Grip)
8 × str "Stat B; pct"
10 levels × (8 × str level item name, 8 × str code)
```

Each car's plan is the string after `u32 +0x5d8` in its file (`desc+0x5e0`;
read order in [hidden-cars.md](hidden-cars.md)). All 540 car files name a
plan that exists. Plans use 4 to 7 parts (7: 370 Legacy cars). There are no
unknown curves, parts or stat names.

## 4. Power2 (75 cars, `desc+0x70` = 2): traced, not reproduced

Recompute `Power2CarPerformance` slot 0xe0 = 0x130dbc4 [dis]:

```
s = stock + A(+0x178) + B(+0x10) + C(+0xa8)   then +0x510 (servicing), +0x4b0, list
A: per stat i, its own level L_i (protected int):  frac_i = clamp(T10·0.01 / N · L_i, 0, 1) × (max_i − min_i)   (0x1313218, 0x1316864)
B: MotorsportCrewMember (0x12f594c): (max − min) × (crew level / count) × T14 × 0.01, when enabled (0x12fff2c)
C: MotorsportCrewPrincipal (0x1300774): (max − min) × clamp(points_i / (count/4)) × T15 × 0.01 (0x1300a00)
```

- `T10`, `T14`, `T15` are slot `+0x90` tunables (0x1309f18): floats at
  economy object `+0x4bc`, `+0x4c0`, `+0x4c4`, loaded from `economy.bin`
  at 0xd0dc78..0xd0dcc4. `rr3_economy.py` doesn't map them yet.
- `N` = `[0x1f89628]`, the length of a static-data list (set at
  0x1316554). Its source file was not traced.
- So a Power2 car's stats depend on 4 per-stat levels plus its crew state,
  which is player progress stored with the garage car (0x12fc9e0 copies
  it). The set is finite in principle but has more dimensions. PR: 0x130aac8
  ([car-pr.md](car-pr.md)).

## 5. What else moves the reported stats

| Source | In the 10451 stats? | Legal? | Notes |
|---|---|---|---|
| Upgrades (Legacy parts; Power2 per-stat levels) | yes | yes | §2, §4 |
| Motorsport Crew (Power2 only) | yes | yes | §4 B, C |
| Servicing/wear items (`+0x50c` / `+0x510`, 0xca5308) | **yes** (race car built by 0x12f5170 calls slot 0xd8) | yes | Items in the garage car (`record+0x1a0`, stride 0xb0, and `+0x1b8`). Type 1: wear, gated by economy byte `+0x25c` and feature 0x23, makes the car **slower** (economy floats `+0x234..+0x240`). Type 2: a lerp by stat `+0x70` (sign not traced). Clamped to ±50 %. The degraded-car gate skips such uploads outside TT, **not in TT** [dis] |
| `STATS_OVERRIDE` feat (type 3, flat add, §11) | yes, when the job has feat 0xc7 (0xb09bfc) | yes | Career jobs only [I]; whether any TT/WTT event uses it is open |
| Opponent modifiers | no | – | AI cars only |
| `car+0x298` view layers (`RuleSet_Degradation`, 0x1573600) | no | – | Not on `car+0x2d8`, which the snapshot reads |
| Debug override (ImGui / Tweakables, `DebugCarPerformance`) | no | no | Attached after TrackLoaded; the snapshot is already taken (§1) |
| Edited car file or `carupgrade.upgrades.nct` | yes | no | What D1 catches |
| Mass, gearbox, suspension, memory edits | no | no | Not in the 4 stats ([car-physics-data.md](car-physics-data.md)); needs D3/B1 |

No crew, VIP or tuning bonus touches Legacy cars: their 0xd0 slot adds
only the upgrade modifier and a zero type-4 modifier (0x12fc908) [dis].

## 6. What CC would need for D1

- **Data:** `carupgrade.upgrades.nct` and the 540 `vehicles/data/<id>_*.bin.nct`
  files, exactly as the phones have them (`game/vehicles/data/`, md5 in
  `game/README.md`), and the `.nct` key (`rr3_nct.py`). If either file
  changes (an EA or PRR asset update), the sets change with it.
- **No table file:** the full set is 27.1 M tuples (~540 MB packed),
  too big to ship. Build it on demand instead: a stdlib depth-first walk
  over one car's level combinations takes **0.5 s for car 194** (100,800
  combinations) in plain Python with float32 rounding through `struct`,
  and gives the same sets as numpy [calc]. The worst car (230,400) takes
  about 1–1.5 s [I]. Keep only the (car, PR) groups that records ask for
  (≤ 708 tuples each).
- **Check:** a record is legal when its 4 stats (3 decimals, ±0.001) match
  a tuple in the group for its car and PR (2 decimals, ±0.01). This needs
  no trusted members and no tolerance.
- **Stock events:** if an event fixes the car's upgrades (stock, or fully
  upgraded like event 3642's car 61 at PR 29.6), the group has one tuple.
  The general check already covers that without event data.
- **Power2 cars, servicing, feats:** until §4 and §5 are resolved, CC should
  keep t8 for Power2 cars and treat "worse than every legal tuple at this
  PR" as possible wear (log, don't hold).

**Built (2026-12-07):** `tools/rr3_legal_stats.py` v1 and CC v7.17 rule
t11, log only, plus `--legal-stats-report` for question 1 below
(cheat-detection-details.md §21).

## 7. Open questions

1. Does the box's race history agree? Run the calculator over
   `data/rr3-race-history.jsonl` (read-only): every honest Legacy record
   should match a legal tuple. That would be the real test of the float32
   order and of §5.
2. Power2: map `economy.bin` `+0x4bc/+0x4c0/+0x4c4`, find the static list
   behind `N`, and find the crew limits (level count, principal points).
3. Servicing: are type-1/type-2 items live in 14.0.1 with our servers
   (economy byte `+0x25c`, feature 0x23)? What sign does type 2 have?
4. `STATS_OVERRIDE`: which events or jobs carry feat 0xc7?
5. Does an event ever give the player a loaner or a fixed-upgrade car,
   and does the record's PR come from that car (0x1547e68(`game+0xa50`))?
6. Do level codes `L` / `G` lock any level from honest players (e.g.
   gold-only)? A locked level would make some tuples unreachable. They stay
   in the set, which is harmless.
7. What makes top speed `max + range` for a few members (§10)?
   Answered in §11: `m_nBuffLevel` = 1 in the save; the community save
   has it on 11 cars. Open: car 236's 188 (+20, not +26). §10 also answers
   part of 1: for those six cars, honest records at max PR carry the
   legal top speed.

## 8. Untested assumptions

- The float32 operation order above matches the device's. NEON float32
  is IEEE, and the emulation follows the instruction order. Not checked
  against a real record beyond the two known cases (both are end points,
  stock and max, which any order gets right).
- No code path in the develified lib sets `m_nBuffLevel` above 0 (§11:
  only the save loader and copies write it), so a nonzero buff comes from
  the save file.
- Track load (TrackLoaded) runs once per race load, so a Restart keeps the
  first snapshot.
- Plans and car files on every phone match `game/vehicles/data/` (same on
  every GPU, [gpu-variants.md](gpu-variants.md)).

## 9. Reproduce

```bash
zcat game/develified-libRealRacing3.so.gz > lib.so     # md5 0e8cc145c5a8b5d9e8ee9a4cb9483793
python3 tools/rr3_nct.py game/vehicles/data/carupgrade.upgrades.nct upg.bin
python3 tools/rr3_nct.py game/vehicles/data/194_1995_mclaren_f1_gtr.bin.nct 194.bin
```

- Disassemble the addresses above with capstone (`.text` from 0x988000,
  file offsets equal addresses; function bounds from `.eh_frame_hdr`
  0x616db8; vtables from `.rela.dyn`, as in
  [imgui-stat-overrides.md](imgui-stat-overrides.md) §9).
- Parse `upg.bin` as in §3, the car's stats as in
  [car-physics-data.md](car-physics-data.md) §2 (top speed min/max are the
  two u32 after mass), and min/max PR with `rr3_car_pr.py`.
- Enumerate the levels `0..n` of each part. Compute §2 in float32 (round
  after every operation), then the PR as in §1. Car 194 (plan
  `MCLAREN_F1_GTR_1995`, levels 8/4/6/4/3/3/3): 100,800 combinations,
  21,714 distinct PR floats, 1,742 PR groups at 0.01.

## 10. "One stat off" records: top speed = max + range (2026-12-08)

The first `--legal-stats-report` on the box (CC v7.19, #1498) flagged
records that differ from the closest legal tuple **only in top speed**,
with the same value for several members. Read-only runs on the box by Tom
(report grep, then `data/rr3-race-history.jsonl`) give [calc]:

| Car | Stock → max top (mph) | Range | Boosted top | max + range | Boosted records / members | Records at the legal max (max PR) |
|---|---|---|---|---|---|---|
| 6 Focus RS | 163 → 183 | 20 | 203 | 203 ✓ | 39 / 13 | ~20,700 |
| 34 Challenger RT | 170 → 183 | 13 | 196 | 196 ✓ | 7 / 4 | ~18,300 |
| 61 1 Series M | 155 → 179 | 24 | 203 | 203 ✓ | 8 / 5 | ~28,400 |
| 114 Silvia S15 | 151 → 168 | 17 | 185 | 185 ✓ | 14 / 7 | ~26,600 |
| 575 Vulcan AMR Pro | 215 → 243 | 28 | 271 | 271 ✓ | 13 / 5 | ~2,300 |
| 236 Formula E | 142 → 168 | 26 | 188 | 194 ✗ | 9 / 9 | ~350 |

Stock = the most common top speed at the lowest PRs; max = the legal
top at max PR (both from records, not from the car files).

- **The tool is right for honest players.** Every car has thousands of
  members at the legal max top speed at max PR. Nothing in the game data
  gives every fully upgraded car the higher value, so `rr3_legal_stats.py`
  v1 misses no ordinary legal tuple here.
- **For 5 of 6 cars the boost is exactly one more upgrade range**, on top
  speed only: the top-speed upgrade counts twice (`v_top` = 2.0 instead of
  1.0, §2). The values are exact integers, as `stock + 2.0 × range` gives
  in float32.
- **Two groups of members:**
  - **A, per player:** four players have the
    boosted value on 2–4 different cars (114, 6, 34, 61), mostly in the
    Pure Stock Challenge Time Trials 3639–3642 (types 13), some in other
    events. One of them is banned or a tester. A per-player cause,
    not an event one.
  - **B, per event:** car 236 at 188 only in event 17994 (High Voltage
    TT, 9 members once each, also below max PR); car 6 at 203 in events
    84639–84651 (not in `event-index.csv`; 5 members once); car 575 at
    271 in events 79000, 78852/78864 and 18130 (5 members). Member 1161 is in
    both groups.
- **Candidates for "+1.0 × range on top speed only"** (none confirmed):
  the built-in 8th upgrade slot "Top Speed 1.0" (§2; assumed level 0, §8)
  if a save edit or a copy path sets its level; the extra modifier at
  `+0x4b0` (setter 0x12f4c68, callers not traced, §2); a servicing type-2
  item (§5); `STATS_OVERRIDE` (§5; would also fit group B's per-event
  values and car 236's 188 at several PRs); an edited car file whose top
  max is `max + range`. Only the lib (who writes those modifiers) or the
  event data (feats on 17994, 84639, 79000) can tell them apart.
- **Not the clear edits.** The same report also flags one-off values:
  grip 7.9–9999, top speed values such as 500, 768 or 2000, braking
  15–82 ft, 0-60 0.1–3.4 s. Those differ per record and per member.

**For t11:** keep "better" records of this shape (only top speed, equal to
`max + range`) log only until the cause is known. If it turns out legal,
`rr3_legal_stats.py` would need a second top-speed value per tuple
(`v_top + 1.0`), only for the source that grants it (version bump, test
updated in place).

## 11. The buff: `m_nBuffLevel` (lib trace, 2026-12-08)

Lib trace of §10's candidates (develified lib, capstone) [dis]:

**Modifier types** (apply 0x1309aa8; a modifier is `u32 type` then 4
floats: top speed, 0-60, braking, grip):

| Type | Effect per stat |
|---|---|
| 0 | none (logs an error if a value is not 0) |
| 1 | `s += v × (max − min)` (fraction of the upgrade range) |
| 2 | `s += v × stock / 100` (percent of stock) |
| 3 | `s += v` (flat add) |
| 4 | `s × (1 + v × 0.01)` |

So §5's "STATS_OVERRIDE type 3, absolute" is a flat add, not an
override.

**The 8th slot is the buff.** The upgrade modifier 0x15548ec adds the
plan's parts (0x1551130 each), then calls 0x1551564(buff entry, buff
level, out). That function sets the modifier type to 1 and, for the
first `min(level, 2)` of the entry's two lines, adds the line's value to
its stat: line 1 "Top Speed" 1.0, line 2 "Brakes" 2.0 (0x155572c builds
the entry). So:

- buff level 1: top speed `+1.0 × (max − min)`, nothing else;
- buff level 2: also braking `+2.0 × (max − min)` (braking max − min is
  negative, so shorter braking).

PR is computed from the part levels only (0x1555150 doesn't read the
buff), so a buffed car keeps its PR. Level 1 at full upgrade gives
exactly the records in §10: top speed `max + range`, PR = max, other
stats legal (cars 6, 34, 61, 114, 575).

**Who writes the buff level (`upgrades+0x60`):**

- The save serializer 0x1554a48 reads and writes it as **`m_nBuffLevel`**
  (int, string 0x4875fe), next to `m_upgradeCurrentStage` (`IDX:`,
  `TIME:`, `WAIT:` per part) and `m_bVIPService`, in each garage car's
  `m_PowerPlayerState.m_Upgrades` (`character.2.dat`,
  [character.2.dat.md](character.2.dat.md)).
- Copies only otherwise: 0x1551688 (callers 0x12fcca0, 0x13118a4,
  0x1311b84), 0x155179c, 0x1554c5c, 0x1555a18 copy it from another
  upgrade state. Resets to 0: plan reader 0x155191c, 0x155339c,
  0x155354c, 0x1555934.
- A plain setter 0x1555d24 (`str w1, [x0, #0x60]`) has no caller, no
  relocation and no `adrp/add` reference: dead code in this lib.
- 0x155495c (full upgrade with buff level 2) is reached only from
  0x1311698, which nothing references either.

So in this lib **only a save can carry a nonzero buff** [dis]. No event,
server reply or feat sets it. A player gets it by editing
`character.2.dat` (or by installing a save that has it).

**The other candidates, for completeness:**
- `+0x4b0` (setter 0x12f4c68): callers 0x12fc46c, 0x130a988 and
  0x13098d4 copy it from another performance object. The only source
  is 0xbda364 in 0xbd9b1c, a mode switch that sets type 2 (percent of
  stock) with grip 80 in some modes when 0x1347d18 or 0x1347df4 is true.
  It never touches top speed.
- Servicing type 2 and `STATS_OVERRIDE` (type 3) would add a fixed
  percent or a fixed amount, not exactly one range per car, so they
  can't give §10's five exact matches.

**The saves in `saves/` (2026-12-11, read with `rr3_cars.py`'s parser,
Tom's go) [calc]:**

| Save | Live cars | `m_nBuffLevel` = 1 |
|---|---|---|
| `community` | 540 | **11 live cars:** 6, 34, 61, 114, 143, 186, 201, 467, 575, 598, 601 |
| `reference`, `edited` | 33 | none live; the same 11 cars in stale slots |
| `outdated` | 80 | none |

- **The community save carries the buff** on 11 cars, among them exactly
  the five cars of §10 (6, 34, 61, 114, 575). Players who installed it
  have these cars buffed without editing anything themselves. That fits
  group A (the same members on several of these cars) and the small
  numbers: only members who started from that save and raced those cars
  fully upgraded.
- **`rr3_cars.py own` passes the buff on:** a car arrives as its stale
  copy (§ "own" in `character.2.dat.md`), so on a save built on the
  community save, cars 6, 34, 61, 114, 143, 186, 201, 467, 575, 598 and
  601 arrive with buff 1. `stock` resets the stages and timers but not
  `m_nBuffLevel`, so a "stock" car keeps the buff. Not tested in game.
- **Cars to expect next** in "better" lines of the same shape: 143, 186,
  201, 467, 598, 601 (top speed = max + range, PR = max).

**Still open:**
- Car 236 in event 17994 (+20 where one range is +26) is not the buff (236
  isn't buffed in any save here). Event feats or another source, not traced.
- Whether every buffed record comes from the community save, or some from
  hand edits. The race history can't tell them apart.

**For t11 / `rr3_legal_stats.py`:** the buff is not in the game data, but
a save the community passes around has it, so players carry it without
editing anything. Holding them would hit honest players. Two ways (Tom's
call, then a separate patch PR):
1. **Accept buff 1 on the 11 cars:** `rr3_legal_stats.py` adds a "buff 1"
   variant (`v_top + 1.0`) for those cars only (version bump, test updated
   in place).
2. **Strip the buff from saves:** `rr3_cars.py` learns to reset
   `m_nBuffLevel` (and `stock` resets it too), and players are told how.
   t11 then flags only new buffs.
