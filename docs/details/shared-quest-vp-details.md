# Shared quests pay VP to every round (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every step and every changed byte of `tools/rr3_shared_vp.py` v1. Summary:
[shared-quest-vp.md](../shared-quest-vp.md). Issue #648. Research and the
full list of quests and rounds:
[analysis/reused-series-vp.md](../../analysis/reused-series-vp.md).

Game data: develified `data/jobs.bin.nct` (md5 `857b634f…`, 3,559,930
bytes), RC4 like every `.nct` (`tools/rr3_nct.py`, key from the develified
lib). Static analysis and data checks only; nothing here was tested in
game.

## 1. How the game credits VP

A reward string `vp:<amount>:<ROUND_ID>:<bonus|regular>` is parsed by
`Reward_VP` (`0x9d3c44`, exactly three fields; the round must exist,
`0x9a8cac`). Applying it (`0x9d3f94`) gets or creates that round's state
(`0x9ae77c`) and adds the amount through `0x9b4848`. The round comes only
from the string. Several rewards in one string are `;`-separated, and each
is applied.

## 2. The reward table in jobs.bin

The game reads `jobs.bin` in sequence (JobReader `0x1170d74`, values
through the stream reader `0x1375b70`); there is no offset table, so a
longer string only moves what follows it. The reward table follows the
quest stages:

- **u32 count** (1229) at 0x32fdb8 in develified. Other tools can move it
  (`rr3_economy.py` lengthens `MDOLLARS:` strings before it), so the tool
  finds it by its first bytes: the count, then the u32 length 59 and the
  first name `2021_F1_ESPORTS_GLOBAL_CHALLENGE_STAGE_01_GOAL_04_REWARD_01`.
  It must occur exactly once.
- Per record: u32-length **name**, u32-length **description**, **three
  u32**, u32-length **reward string**.
- All 694 `vp:` tokens of the file are in reward strings of this table.

Name → quest:
- goal rewards `<QUEST>_STAGE_nn_GOAL_mm_REWARD_kk` (and `_alt`, `_ALT`,
  `_alt_2` after it) → `<QUEST>`;
- stage rewards `reward_<quest>_stage_N` (and `_alt`, `_alt_2`,
  `_REWARD_2` after it) → `stage:<quest>`.

## 3. The 32 quests

`SHARED` in the tool: each series that sits in more than one round of
`championships.bin` (`analysis/championship-rounds.csv`) and whose quest
pays VP; rounds oldest first. A series key `X_SERIES_TITLE` maps to the goal
quest `X`, `SERIES_TITLE_X` to the stage quest `stage:x`.
`tools/tests/rr3_shared_vp_test.py` derives the list from the data again
and requires it to be exactly `SHARED`. The table, with EA's VP per quest,
is in analysis/reused-series-vp.md §2.

In develified, every VP token of these quests names the quest's newest
round (the last of its tuple).

## 4. The change

For each table record whose name maps to a quest of `SHARED`, the reward
string is split on `;`. Each part that is exactly a `vp:` token naming the
quest's **newest** round is replaced by one token per round of the quest,
same amount and type, joined with `;`. Other parts (`car:`, `MDOLLARS:`,
an empty part after a trailing `;`) are kept. The string's u32 length is
rewritten; nothing else in the file changes.

```
HYBRID_HIGHWAY_STAGE_01_GOAL_01_REWARD_01
  vp:250:2024_ROUND_08:bonus;
  -> vp:250:2021_ROUND_1:bonus;vp:250:2022_ROUND_05:bonus;vp:250:2024_ROUND_08:bonus;
```

On develified: **222** reward strings change, the file grows by **7,744
bytes**, the table keeps 1229 records. The amount is the one in the file,
so `rr3_economy.py`'s ×3 stays (on top of it, each round gets 3× EA's VP).

- **Re-run:** a string whose tokens already cover every round is left as
  it is, so `patch` twice gives the same file.
- **`--restore`:** the tokens for a quest's other rounds are taken out;
  on a develified-based file the result is develified byte for byte.
- A token naming a round its quest is not in would be left and reported
  (`note:`); develified has none.

## 5. Order with other tools

- `rr3_quests.py` (Featured quest dates, in place) and `rr3_economy.py`
  (skip costs, ×3 rewards) run **before** this tool.
- `rr3_economy.py patch` requires each reward string to match develified
  apart from its amounts, so it refuses a file this tool has changed: run
  `rr3_shared_vp.py patch OUT --restore` first.
- `rr3_economy.py check` reads the first VP token of each string (changed
  with this tool), so it still reports `quest VP (x3)` on a folder with
  both.

## 6. Checks

`tools/tests/rr3_shared_vp_test.py`: `SHARED` matches the data; develified
names the newest round only; `patch` changes 222 strings, each token pays
every round with its own amount and type, every other record is unchanged,
each round of a quest gets the VP its newest round had; re-run and
`--restore`; on top of `rr3_economy.py` (`quests,rewards`) the ×3 amounts
stay, its `check` says ×3 and its `patch` refuses the file.

## 7. Not checked

- In game: the Round Hub of each round after one finish.
- Players who finished a goal before the update (paid once, inferred from
  the reward being claimed per goal).
- The meaning of the alt. records and of the three u32 per record.
