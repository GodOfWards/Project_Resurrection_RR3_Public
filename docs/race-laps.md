# Race Selector up to 99 laps

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #116. Tool: `tools/rr3_race_laps.py`. Details:
[details/race-laps-details.md](details/race-laps-details.md).
Research: [analysis/lap-limit.md](../analysis/lap-limit.md),
[time-of-day-and-lap-limit.md](time-of-day-and-lap-limit.md).

**Status:** v1 written 2026-11-05, emulator check
(`tools/tests/rr3_race_laps_test.py`). **Not tested in game** (test item
in #259).

## What it does

The Debug Race Selector's lap slider stops at **10** laps, and the game
cuts every race to at most **20** laps. This patch raises both to **99**:

- the slider goes from 1 to 99;
- a race of up to 99 laps runs as set (above 99 it is cut to 99, with the
  game's own log line).

Races of 20 laps or fewer are unchanged. The cut applies to every race,
so an event whose data asks for more than 20 laps (none in EA's data)
would now get up to 99.

At 99 the slider is a lot finer: each lap is a few pixels wide.

## Use

```sh
python3 tools/rr3_race_laps.py check LIB
python3 tools/rr3_race_laps.py patch IN OUT        # --restore puts develified back
```

Works on its own or with every other patch tool (no shared addresses,
`tables/lib-patch-sites.csv`; no code cave). `rr3_build.py patches` lists
it as `race-laps`.

## Still to check in game

- A long selector race finishes normally (lap count, finish, results).
- The HUD and results screen show 2-digit lap counts without clipping.
- The slider can be set to a chosen lap count by touch.
- Race clock on very long races: if it is kept as float milliseconds,
  precision drops after about 4.6 hours. Not traced in the lib.
