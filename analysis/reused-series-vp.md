# Re-used Seasons series: where their VP goes (research, 2026-11-18)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Issue #648 (Tom, 2026-11-18: research the real fix). Report by PhilouFox
(Discord, 2026-11-13): "for each duplicate event, once finished, the game
only look for the most recent one … and award the VP there instead of
season 1". Stopgap meanwhile: [docs/add-vp.md](../docs/add-vp.md).

Static reading of the develified lib (md5 `0e8cc145…`) and Tom's game data
(`championships.bin`, `events.dat.nct` `0a21c68a…`, `jobs.bin.nct`
`857b634f…`). Nothing tested in game. Corrected 2026-11-19 after
decoding jobs.bin's reward table (section 2): every shared series is a
quest, and all 32 with VP name their newest round.

## Short answer

- **No code picks a season.** A VP reward names its round in the data
  (`vp:<amount>:<ROUND_ID>:<bonus|regular>`), and the game credits exactly
  that round. PhilouFox's "most recent one" is what the **data** says.
- **33 series sit in two or three rounds; all are quests.** 32 of them pay
  VP (goal rewards or stage rewards in `jobs.bin`), and **every one names
  only its newest round**. EA re-tagged the VP each time it re-ran a quest.
  A quest pays once, so its **39 older round slots** never get that VP.
  (`RD_F1_2024_INTERLAGOS`, 1522, has no quest VP.)
- So **a lib fix can't do it**: the reward carries no round context, and
  with every round open at once (#809, `rr3_championships.py` v3 `open`)
  there is no single live round to pick.
- **Fix (Tom, 2026-11-19): data, in `jobs.bin`.** Each VP token of a
  shared quest pays **every** round the quest sits in. Finishing a goal or
  stage once fills all its rounds. Tool: `tools/rr3_shared_vp.py` v1
  ([docs/shared-quest-vp.md](../docs/shared-quest-vp.md)).

## 1. The code (develified lib)

**Parser** (`Reward_VP`, `Character/Reward_VP.cpp`, `0x9d3c44`..`0x9d3e94`):
a `vp:` reward takes exactly three fields, or it fails with "Invalid
number of parameters when constructing a reward VP object!" (`:53`):

1. the amount, kept at `+0x10`;
2. the round id, kept at `+0x28`. It must be a known round (`0x9a8cac`),
   or the parser fails with "VP Reward was created with an invalid round id!" (`:55`);
3. `bonus` or `regular` (`+0x40`), or the `:48` error.

**Apply** (`0x9d3f94`):

```
0x9d3fb0  bl   0x991c8c            ; amount = this+0x10
0x9d3fb8  ldr  x0, [x19, #0x1330]  ; the character's championships
0x9d3fbc  add  x1, x20, #0x28      ; the round id from the string
0x9d3fc0  bl   0x9ae77c            ; get or create that round's state
0x9d3fc4  ldr  w2, [x20, #0x40]    ; type
0x9d3fd8  b    0x9b4848            ; add-VP routine (round, amount, type)
```

`0x9ae77c` finds the round state by id (`0x9b0174`), or creates it. No
event, series or "current round" is used on the way. The debug menu's Add
VP (`0xa81a5c`) uses the same lookup, with the round of its menu entry.

## 2. The data: jobs.bin's reward table

Every reward of every quest is a record in one table, right after the quest
stages (count at **0x32fdb8** in develified, **1229** records; read in
sequence like the rest of the file, JobReader `0x1170d74`, stream reader
`0x1375b70`):

| Field | Example |
|---|---|
| u32-length name | `HYBRID_HIGHWAY_STAGE_03_GOAL_02_REWARD_01`, `reward_path_of_defiance_stage_4`, `…_alt`, `…_ALT`, `…_alt_2`, `…_REWARD_2` |
| u32-length description | mostly empty; `GAMETEXT_REWARD_DESCRIPTION_…` on some |
| three u32 | not traced |
| u32-length reward string | `vp:250:2024_ROUND_08:bonus;`, `car:595;vp:2000:2024_ROUND_05:regular` |

All **694** `vp:` tokens of `jobs.bin` are in this table, one per record.
Goal rewards are named `<QUEST>_STAGE_nn_GOAL_mm_REWARD_kk`, stage rewards
`reward_<quest>_stage_N` (the goal records name the stage reward they lead
to). The first write-up of this note (2026-11-18) paired names and values
one record off and missed the stage rewards, so it reported 9 shared series
as "no quest VP" and gave 1522 a round it isn't in.

Series that sit in more than one round (`analysis/championship-rounds.csv`,
from `championships.bin`), the quest that pays their VP (series key
`X_SERIES_TITLE` → goal rewards `X_…`; `SERIES_TITLE_X` → stage rewards
`reward_x_stage_N`) and where EA's VP goes:

| Series | Quest (reward names) | Rounds it sits in | EA's VP goes to | Records |
|---|---|---|---|---|
| 251 | `reward_path_of_defiance_stage_N` | 2022_ROUND_03, 2024_ROUND_08 | `2024_ROUND_08` 5,000 (+1,000 alt.) | 9 |
| 257 | `reward_furai_rising_stage_N` | 2022_ROUND_01, 2024_ROUND_03 | `2024_ROUND_03` 5,000 (+1,000 alt.) | 9 |
| 332 | `reward_inheritance_stage_N` | 2021_ROUND_4, 2023_ROUND_06 | `2023_ROUND_06` 5,000 (+1,000 alt.) | 9 |
| 379 | `reward_motorfiesta_2_stage_N` | 2021_ROUND_5, 2023_ROUND_02 | `2023_ROUND_02` 5,000 (+1,000 alt.) | 10 |
| 589 | `reward_trackday_f8tributo_stage_N` | 2021_ROUND_10, 2024_ROUND_03 | `2024_ROUND_03` 3,250 (+1,000 alt.) | 7 |
| 643 | `reward_aggressive_ambition_stage_N` | 2021_ROUND_2, 2023_ROUND_05 | `2023_ROUND_05` 5,000 (+1,250 alt.) | 8 |
| 693 | `reward_pinnacle_of_performance_stage_N` | 2021_ROUND_2, 2022_ROUND_04, 2023_ROUND_07 | `2023_ROUND_07` 5,000 (+1,250 alt.) | 8 |
| 748 | `reward_brabham_royale_stage_N` | 2021_ROUND_6, 2023_ROUND_04 | `2023_ROUND_04` 5,000 (+1,200 alt.) | 8 |
| 828 | `reward_first_flight_stage_N` | 2021_ROUND_8, 2023_ROUND_06 | `2023_ROUND_06` 5,000 (+1,250 alt.) | 8 |
| 852 | `RD_LONGTAIL_LEGACY` | 2021_ROUND_7, 2023_ROUND_05, 2025_ROUND_02 | `2025_ROUND_02` 4,250 | 6 |
| 863 | `CIRCUIT_BREAKER` | 2021_ROUND_7, 2024_ROUND_02 | `2024_ROUND_02` 5,000 (+1,250 alt.) | 8 |
| 877 | `CD_VENOM_F5` | 2021_ROUND_6, 2022_ROUND_06, 2024_ROUND_04 | `2024_ROUND_04` 4,250 | 6 |
| 905 | `CD_DIVO` | 2021_ROUND_9, 2023_ROUND_08 | `2023_ROUND_08` 4,250 | 6 |
| 960 | `HYBRID_HIGHWAY` | 2021_ROUND_1, 2022_ROUND_05, 2024_ROUND_08 | `2024_ROUND_08` 7,000 | 8 |
| 1001 | `CD_LA_VOITURE_NOIRE` | 2021_ROUND_3, 2022_ROUND_05, 2024_ROUND_05 | `2024_ROUND_05` 4,250 | 6 |
| 1016 | `TUNED_QUEST_BOLIDE` | 2021_ROUND_4, 2022_ROUND_06, 2024_ROUND_03 | `2024_ROUND_03` 4,250 | 6 |
| 1041 | `RD_BLACKWING` | 2021_ROUND_7, 2022_ROUND_08 | `2022_ROUND_08` 4,225 | 6 |
| 1060 | `CD_APOLLO_INTENSA_EMOZIONE` | 2021_ROUND_6, 2023_ROUND_04 | `2023_ROUND_04` 3,250 (+1,000 alt.) | 6 |
| 1084 | `TUNED_QUEST_JESKO` | 2021_ROUND_7, 2022_ROUND_08, 2025_ROUND_03 | `2025_ROUND_03` 4,250 | 6 |
| 1124 | `TUNED_QUEST_VALHALLA` | 2021_ROUND_9, 2023_ROUND_01 | `2023_ROUND_01` 4,175 | 6 |
| 1155 | `TD_BLACK_SERIES` | 2021_ROUND_10, 2024_ROUND_02 | `2024_ROUND_02` 4,500 | 6 |
| 1157 | `TUNED_QUEST_STRADALE` | 2022_ROUND_01, 2024_ROUND_02 | `2024_ROUND_02` 6,250 | 8 |
| 1207 | `TUNED_QUEST_DAYTONASP3` | 2022_ROUND_03, 2024_ROUND_06 | `2024_ROUND_06` 6,250 | 8 |
| 1213 | `TD_NISMO_R33` | 2022_ROUND_04, 2025_ROUND_02 | `2025_ROUND_02` 4,250 | 6 |
| 1256 | `TUNED_QUEST_HUAYRA_R` | 2022_ROUND_05, 2024_ROUND_01 | `2024_ROUND_01` 4,250 | 6 |
| 1260 | `TD_V12_SPEEDSTER` | 2022_ROUND_05, 2024_ROUND_06 | `2024_ROUND_06` 4,250 | 6 |
| 1287 | `TD_MONZA_SP1` | 2022_ROUND_06, 2024_ROUND_01 | `2024_ROUND_01` 4,250 | 6 |
| 1303 | `TDRADICALSR10XXR` | 2022_ROUND_07, 2024_ROUND_08 | `2024_ROUND_08` 4,500 | 6 |
| 1415 | `TD_MCLAREN_ARTURA` | 2023_ROUND_04, 2025_ROUND_01 | `2025_ROUND_01` 4,250 | 6 |
| 1416 | `TUNED_QUEST_PAGANI_UTOPIA` | 2023_ROUND_04, 2025_ROUND_02 | `2025_ROUND_02` 4,250 | 6 |
| 1436 | `TUNED_QUEST_JESKO_ABSOLUT` | 2023_ROUND_05, 2025_ROUND_01 | `2025_ROUND_01` 8,500 | 6 |
| 1457 | `RACE_DAY_ACURA_ARX_06` | 2023_ROUND_06, 2025_ROUND_01 | `2025_ROUND_01` 4,250 | 6 |
| 1522 | `RD_F1_2024_INTERLAGOS` | 2024_ROUND_01, 2024_ROUND_07 | no VP (its goals pay none; `RD_F1_2024_INTERLAGOS_GP` is another series) | 0 |

"alt." = records named `_alt`, `_ALT`, `_alt_2` or `…_REWARD_2` next to a
main reward: probably an alternative (for a player who already owns the
reward car, inferred), not paid on top. Not traced.

- **All 32** name the newest of their own rounds; no token names another
  round. Their older rounds: **39 round slots** (7 quests in three rounds,
  25 in two).
- This is the mechanism #648 found as "EA moved VP when it re-ran a quest"
  (RD_BLACKWING, RD_LONGTAIL_LEGACY, TUNED_QUEST_JESKO, …), listed for
  every shared quest.

## 3. Fix options

**A. Data, `jobs.bin` (chosen, Tom 2026-11-19; `tools/rr3_shared_vp.py`
v1).** Each VP token of the 32 quests becomes one token per round of the
quest, same amount and type:

```
vp:250:2024_ROUND_08:bonus;
  -> vp:250:2021_ROUND_1:bonus;vp:250:2022_ROUND_05:bonus;vp:250:2024_ROUND_08:bonus;
```

- 222 reward strings (goal, stage and alt. records) change; the table keeps
  its 1229 records and the file grows (+7,744 bytes from develified).
- Rewards in one string were `;`-separated already (e.g.
  `car:595;vp:2000:2024_ROUND_05:regular`).
- **Paid once:** a player who already finished a goal or stage gets
  nothing more; the Add VP stopgap (`docs/add-vp.md`) covers them.
- No build: served by the asset update (Android only, as #797 and #809).
- It runs after `rr3_economy.py` (whose VP ×3 it keeps).

**B. Lib: credit the round being played.** Not workable: `Reward_VP` has
only the round id from the string, the quest system holds no round, and
with every round open (#809) there is no single live round to pick.

**C. #648 option A (lower the tier thresholds).** Not needed for this
case; `rr3_economy.py` v4 (VP ×3) already covers most short rounds.

## 4. VP above a round's top tier (checked 2026-11-20)

PhilouFox asked what happens when a round gets more VP than its top tier
needs (more likely now: `rr3_economy.py` v4 triples VP and
`rr3_shared_vp.py` pays shared quests into every round). Static reading:
**nothing breaks; the extra VP is just kept.**

- **Total:** `0x9b5140` = VP Permanent (`+0x80`) + VP Other (`+0x98`), a
  32-bit int. Each counter is clamped at `0x7fffffff` when VP is added
  (`0x9b4848`); real totals are far below that.
- **Tiers:** `0x9ac0e8` marks a tier locked only when the total is below its
  threshold (`cmp w0, w9` → `lt`). Above the top tier every tier is simply
  unlocked; claiming (`0x9b4984`) only records the tier index and refuses a
  second claim ("Reward already claimed!"), with no VP arithmetic.
- **Next tier:** `0x9ac2ec(vp, round, data, &prev)` returns the first tier
  whose threshold is above the VP, or NULL when the VP is at or above the
  top tier (`prev` = the last tier reached).
- **VP bar** (`GuiChampionshipRoundVpBar`, update `0xa19864`): with no next
  tier it skips the reward text (`0xa1989c`), takes the "no next tier" path
  (`0xa19bf4`) and sets the fill to exactly 1.0 (`0xa19998`). Only with a
  next tier does it divide, (VP − previous threshold) / (next − previous),
  which stays in 0..1. No division by zero, no fill above 100 %.
- **Season total:** `0x9ac420` sums the rounds' totals; no cap, no check.

Not tested in game: how the hub's VP number looks with a large total.

## Open

- In game: one finish credits every round (Round Hub of an older season),
  and an already-finished quest stays paid once.
- The meaning of the alt. records and of the three u32 per record.

## Method

- **Lib:** the `Reward_VP.cpp` strings led to the parser `0x9d3c44`, the
  apply `0x9d3f94` and the lookup `0x9ae77c` (capstone).
- **Data:** `rr3_nct.py` on `game/data/jobs.bin.nct`; the reward table
  parsed from its count (record layout above); each record name mapped to
  its quest; series and rounds from `analysis/championship-rounds.csv`.
  `tools/tests/rr3_shared_vp_test.py` derives the 32 quests again from the
  data.
