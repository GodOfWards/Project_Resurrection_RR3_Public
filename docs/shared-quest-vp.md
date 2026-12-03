# Shared quests pay VP to every Seasons round they sit in

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #648. Tool: `tools/rr3_shared_vp.py` (v1). Details:
[details/shared-quest-vp-details.md](details/shared-quest-vp-details.md).
Research: [analysis/reused-series-vp.md](../analysis/reused-series-vp.md).

**Credit:** the problem was reported by PhilouFox (Discord, 2026-11-13).

**Status:** v1 written 2026-11-19, checked against the game data
(`tools/tests/rr3_shared_vp_test.py`). Not deployed, not tested in game.
No build: it goes out with the server's asset update.

## Why

32 quests (Hybrid Highway, Divo, Jesko, Path of Defiance, …) sit in two or
three Seasons rounds: EA re-ran them in later seasons. Each VP reward names
one round, and EA gave every one of these quests' VP to its **newest**
round only. Finishing the quest in Season 1 showed it done there, but the
VP went to Season 4, and Season 1's round could never reach its top
rewards. That is what PhilouFox saw.

## What it does

In the served `jobs.bin`, each VP reward of those 32 quests pays **every
round the quest sits in**, the same amount to each. Example, Hybrid
Highway (Season 1 Round 1, Season 2 Round 5, Season 4 Round 8): a goal
that paid 250 VP to S4 R8 now pays 250 VP to each of the three rounds.

- Only the VP of these 32 quests changes. Everything else in the file
  stays as it was, including `rr3_economy.py`'s ×3.
- **Paid once:** a goal or stage the player already finished before the
  update pays nothing again. They can use the debug menu's Add VP
  ([add-vp.md](add-vp.md)) for the missing VP.
- Android only (the asset update doesn't reach iPhones).

## Make the files

Run it **last**, after the other tools that write `jobs.bin`:

```sh
python3 tools/rr3_quests.py ...            # if Featured quests are served
python3 tools/rr3_economy.py patch assets  # economy (#797)
python3 tools/rr3_shared_vp.py patch assets
python3 tools/rr3_shared_vp.py check assets
```

`rr3_economy.py patch` refuses a `jobs.bin` this tool has changed. To run
it again: `rr3_shared_vp.py patch assets --restore`, then
`rr3_economy.py patch assets`, then `rr3_shared_vp.py patch assets`.

`rr3_shared_vp.py list` prints each quest, its rounds and its VP.

## Test in game (#259)

On a phone that took the asset update:

1. Play a goal of a shared quest not finished before (e.g. Hybrid Highway
   in Season 1 Round 1). The VP shows in that round's Round Hub, and the
   same amount in its other rounds (Season 2 Round 5, Season 4 Round 8).
2. A goal finished before the update stays finished, with no new VP.
3. Other quests pay as before.
