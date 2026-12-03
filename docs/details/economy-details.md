# Economy: every changed byte (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../economy.md](../economy.md). Issue #797. Tool
`tools/rr3_economy.py` v1, test `tools/tests/rr3_economy_test.py`. Research
(how each field was found, and PhilouFox's files):
[analysis/philoufox-lib.md](../../analysis/philoufox-lib.md). Every address
is in the develified lib (md5 `0e8cc145…`). Every file is RC4 like the
`.nct` files (`rr3_nct.py`, key in the lib); the tool decrypts, changes and
re-encrypts. No file changes size.

## 1. Inputs and output

| Input (develified) | Default path | md5 |
|---|---|---|
| car files | `game/vehicles/data/` (540) | per file, `game/README.md` |
| `jobs.bin.nct` | `game/data/jobs.bin.nct` | `857b634f…` |
| `economy.bin` | `game/depot/economy.bin` | `181ca31176e86ccfcb2facb1e65eec52` |
| `ttr.dat.nct` (v3) | `game/data/ttr.dat.nct` | `db7163fb550a403f4ca9ac25b5d53a72` |

`patch OUT` writes `OUT/vehicles/data/<name>`, `OUT/data/jobs.bin.nct` and
`OUT/economy.bin`, the paths CC's asset update offers them under
(`/vehicles/data/…`, `/data/jobs.bin.nct`, `/economy.bin`).

**Layering.** For each file, if OUT already has it (written by another
tool), the tool reads it from OUT, otherwise from `game/`. New values are
always computed from the develified values and written as absolute values.
So:
- other tools' changes in the same file are kept: `rr3_car_unlocks.py`
  dates or locks, `rr3_quests.py` quest dates;
- running `patch` twice gives the same bytes;
- a file in OUT whose R$ price, size or layout differs from develified is
  refused.

## 2. Part `cars`

The car file is read by `CarDesc::load` (0xc645a0, version 0x47). After
the three i64 dates (`rr3_car_unlocks.py`: available from, sale ends,
reveal) come i32s. With `at` = the end of the reveal date:

| Offset | Field | Develified example (333 Cayman GT4 CS) | `cars` |
|---|---|---|---|
| `at+0` | R$ price | 2,000,000 | kept |
| `at+4` | second gold value (not traced; 288 cars) | 0 | ÷ divisor |
| `at+8` | M$ price | 1,000,000 | ÷ divisor |
| `at+12` | gold price | 0 | ÷ divisor |
| `at+16` | second M$ value (not traced; M$ cars only) | 1,300,000 | ÷ divisor |
| `at+20` | not changed (small numbers, e.g. 57) | 57 | kept |

Each non-zero value becomes `max(1, value // divisor)`. Of develified's 540
car files, every one has a gold or an M$ price, and all 540 are written.
PhilouFox halved only the cars with a second gold value or an M$ price,
and his set misses 139, 363, 572 and 587. Tom chose every car
(2026-11-16).

Only those 16 bytes change per car (test). Every written car still reads
as `CarDesc::load` reads it (`rr3_car_unlocks.parse`).

## 3. Part `quests`

`jobs.bin` holds each quest goal's skip cost as a length-prefixed string
`GOLD:<n>` (u32 length, then the text). Develified has 4,235 of them, from
`GOLD:5` to `GOLD:150`. `quests` writes `0` over every digit:
`GOLD:30` → `GOLD:00`. The length and every offset stay as they are, as in
PhilouFox's file.

Why it is the skip cost (inferred):
- **The skip screen:** `QuestEventScreen` (0xeaa1fc, `quest_skip_goals_`,
  `ERROR: Attempting to skip a quest goal without enough money`) reads the
  goal's cost and accepts purchase type 1 or 3.
- **The currency names** are parsed at 0x9d1a40: `GOLD` and `PREMIUM` → 1,
  `RDOLLARS` → 2, `MDOLLARS` → 3.
- **Not traced:** the link from the string to the field the screen reads.

## 4. Part `upgrades`

`economy.bin` is read field by field by `Economy::Economy` (from about
0xd0bf10; first u32 = version 97, checked at 0xd0f7f4). The fields around
the change:

| File offset | Develified | Member | Read at |
|---|---|---|---|
| `0x1049a` | 100000 | `+0x310` | 0xd0d7a4 |
| `0x1049e` | 3600 | `+0x314` | 0xd0d7c0 |
| **`0x104a2`** | **1** | **`+0x318`** | **0xd0d7dc** |
| `0x104a6` | 0 | `+0x31c` | 0xd0d7f8 |
| `0x104ae` | 0.05f | `+0x324` | 0xd0d830 |

`Economy::getConvertedUpgradeCost(currency, cost)` (0xd10aa0) does, per
currency:
- **1 (gold):** `cost / [+0x314]`, at least 1, then rounded to 5s between
  10 and 49.
- **2 (R$):** `cost` unchanged.
- **3 (M$):** `cost / [+0x318]`.

`upgrades` writes `--divisor` at 0x104a2, so M$ upgrade costs are divided
by it. Before writing, the tool checks the version (97) and three
neighbouring values (100000, 3600, 0.05f), so another layout is refused.
With divisor 2, the file is byte for byte PhilouFox's `economy.bin`
(`b19906df…`, test).

## 5. Part `rewards` (on request only since v5)

**Not used (Tom 2026-11-20: rewards stay ×1, VP too).** Since v5 the
default parts are `cars,quests,upgrades`, so a plain `patch` multiplies no
reward and writes no `events.dat` or `ttr.dat`. `--parts rewards` still
works for testing. `--reward-multiplier 1` writes develified's values
everywhere it touches, which puts a folder an older run left ×3 back to
EA's values (with `--rewards-version 4`, `ttr.dat` too).

**`--parts rewards` in v5 (Tom's VP-only choice earlier the same day):** it multiplies
only the VP amounts (§5.3b): 868 in `events.dat`, 694 in `jobs.bin`. Every
race prize factor, gold/R$/M$ amount and `ttr.dat` band is written as
develified's. So a folder an older run left ×3 goes back to EA's values,
and `ttr.dat` is put back only if the folder already has one; v5 doesn't add
it. `--rewards-version N` writes the older ones:

| Version | Race factors (§5.1) | gold/R$/M$ (§5.2, §5.3) | VP (§5.3b) | ttr.dat (§5.4) |
|---|---|---|---|---|
| 2 | ×3 | ×3 | kept | not written |
| 3 (`--keep-vp`) | ×3 | ×3 | kept | ×3 |
| 4 | ×3 | ×3 | ×3 | ×3 |
| **5 (default with `--parts rewards`)** | kept | kept | **×3** | not written (put back if present) |

The rest of this section describes what each version can touch.

### History: v2 (Tom 2026-11-18: ×3, except VP)

Research: [analysis/economy-rewards.md](../../analysis/economy-rewards.md).
Three changes, all from develified values × `--reward-multiplier` (default 3).

**5.1 Race prize factors** (`events.dat`, file `0x8`..`0x908`): after
`RRCE` and the version u32 `0x82`, three blocks (R$ → CareerEvents `+0x90`,
M$ → `+0x228`, fame → `+0x3c0`). Each block has 17 event types, each a u32
count and that many floats. Every float (525) becomes develified × 3 (float32), in
place. A race pays base prize × factor[position] (`0xc6881c`, rounded to 50)
and base fame × factor (`0xc68734`, rounded to 10), so both triple. The
caller's bonuses (sales, crew) still apply on top. Races whose currency is
gold (event `+0x128` = 1) use factor 1.0 and are unchanged.

**5.2 Completion rewards** (`events.dat`): every `gold:<n>`, `r$:<n>` and
`mdollars:<n>` inside the 2,473 u32-length-prefixed reward strings (4,843
amounts) becomes n × 3. The string is rewritten and its length u32 updated,
so the file grows (develified: +1,970 bytes, 14,461,497 → 14,463,467).
`vp:` and `car:` are kept. Amounts are read only up to the string's own
length: the next field can begin with digit bytes.

**5.3 Quest rewards** (`jobs.bin`): the 235 `MDOLLARS:<n>` strings, the same
way (+95 bytes). The skip costs (`quests`) are found in the file as it is
now, so `quests` and `rewards` work in either order.

**5.3b VP** (v4, Tom 2026-11-19): every `vp:<n>:<ROUND>:regular|bonus` amount
is ×3 too: 868 in 753 strings in `events.dat` (series completion and LTS
participation, field 14) and 694 quest-goal VP strings in `jobs.bin`. The
round name and type are kept. Totals with v4: 5,711 amounts in
`events.dat`, 929 in `jobs.bin`. `--keep-vp` writes v3's files (VP as
develified). Effect on the Seasons rounds: [../economy.md](../economy.md),
#648.

**5.4 WTT/TTC prize gold** (v3, `ttr.dat`): after u32 version 1 and u32
table count (7), each table is a u32-length name, a u32 band count and
12-byte bands (float top-%, u32 gold, u32 0). The 52 gold u32s become
develified × 3, in place; nothing else changes. CC (v5.76) sends only the
band, so the server is unchanged. Tables:
[analysis/economy-rewards.md](../../analysis/economy-rewards.md) §4.

**Layering and checks:**
- Reward strings are matched with develified's in file order. Their
  number and their text apart from the amounts must be the same, so a
  file re-dated by `rr3_wtt_dates.py` or `rr3_quests.py` is accepted
  and its dates are kept.
- The factor tables must have develified's shape.
- Putting develified's strings and factors back into the output gives
  the input file byte for byte (test), so nothing else moves.

## 6. Not done (Tom, 2026-11-16 and 2026-11-18)

- **Gold upgrades** (`+0x314`), **R$ upgrades**
  (`vehicles/data/carupgrade.upgrades.nct`) and **`crew.bin`** (3 values
  PhilouFox lowered, meaning not traced): not changed.
- **Slipstream in every event** (PhilouFox's `events.dat`) and his empty
  achievements list: not taken.
- **Gold-paying races** (factor fixed at 1.0). VP was left out by v2/v3
  (Tom 2026-11-18) and is ×3 since v4 (Tom 2026-11-19).
- **Seasons rounds all open** (his `championships.bin`): taken, in
  `rr3_championships.py` v3 `open`
  ([limited-time-series-details.md](limited-time-series-details.md) §5).

## 7. Check

`tools/tests/rr3_economy_test.py`, on the real files:
- only the expected bytes change in each file;
- the values are right for every car;
- `economy.bin` equals PhilouFox's;
- running twice gives the same bytes;
- layering on `rr3_car_unlocks.py` output and on a re-dated `jobs.bin`;
- `--divisor 4`, `--parts` and `check`;
- `rewards`: ttr.dat's 52 gold amounts ×3 and nothing else; every factor ×3, every amount ×3 (VP too; `--keep-vp` keeps it), the
  restore-to-develified check, layering on a re-dated `events.dat` and with
  `quests` in either order;
- the refusals.

Nothing is tested in game yet (#259 once deployed).
