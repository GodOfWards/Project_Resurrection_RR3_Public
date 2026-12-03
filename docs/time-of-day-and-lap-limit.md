# Track time of day and the 20-lap limit (summary)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research only: **nothing is patched yet.** Static analysis of
`libRealRacing3.so` from the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU, RR3 14.0.1, develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
Detailed version: [details/time-of-day-and-lap-limit-details.md](details/time-of-day-and-lap-limit-details.md).

## Time of day: fixed per track variant, no day/night cycle

- Every time of day is a **separate track** with its own ID and its own data
  file, for example `lemans-circuit-dawn`, `-noon`, `-sunset`, `-night`. The
  game knows 7 times of day: noon, dawn, morning, afternoon, sunset, night,
  overcast. 167 track files, 21 of them night.
- The lighting is **baked** into each variant: its own lightmaps and
  shadowmaps, sky model, sun or moon, fog and light colours, and track lamps
  that only glow in the night version.
- Each event picks one variant (`track` column of
  `tables/event-index.csv`, for example "Le Mans Circuit Night"), so the
  time of day is decided by the event, before the race loads. Nothing
  changes it during a race, and the game has no code to swap track variants
  mid-race.

**Could a day/night cycle be done?**

| Option | Result | Effort |
|---|---|---|
| Real cycle (sun moves, shadows and lights change) | Needs lighting computed live instead of baked, and new night data for tracks that have none. Not realistic with patches. | Very large |
| Fake it by dimming during a race | The lighting colours (ambient, sun, fog) are plain numbers the game reads at run time, so a patch could fade them lap by lap. The baked lightmaps, sky and track lamps stay daytime, so it would look like a dark filter, not night. Inferred, not tested. | Medium |
| Change time of day per event | Edit an event's track to another variant (for example a Le Mans event to Le Mans Night) in `events.dat.nct`. A series of races can step through dawn, noon, sunset, night. Uses EA's real art. | Small (data edit) |

## The 20-lap limit

- There is **one** hard limit: `SetRaceLapCount` clamps every race to
  1..20 laps. The event data can hold any number; the event loader only
  logs a warning above 20 and keeps the value.
- In the game's own data the biggest lap count is 20 (151 events).
- The code that uses the lap count (race-finish check, results screen,
  multiplayer results, analytics) reads it as a normal number. No list
  sized for 20 laps was found on those paths.

**Raising it** would take two parts:

1. A lib patch: change the two `20`s in `SetRaceLapCount` (one compare, one
   value) to a higher number, for example 99.
2. A data edit: set the lap count of the events you want in
   `events.dat.nct` (`laps` is a plain number per event).

**Race Selector (2026-10-20, issue #116):** its lap slider is a second
limit, **1..10** (`mov w2,#0xa` at `0xd98974`). For more laps from the
selector, both the slider and the clamp need changing. Decided (Tom): a
**new tool** raising both to **99**: `tools/rr3_race_laps.py`
([race-laps.md](race-laps.md)), written 2026-11-05, not tested in game. Replay recording
is not a risk on long races (issue #117, closed): it stops cleanly after
about 10 minutes and is never saved. Research notes:
[analysis/lap-limit.md](../analysis/lap-limit.md),
[analysis/race-replay.md](../analysis/race-replay.md).

Things to check in game once built: the HUD lap counter and results screen
with 2-digit laps, fuel events (the tank would run dry), very long races
(memory, replay), and the Time Trial patches (unaffected: Time Trial does
not use this count). Not built, on Tom's request.

---

Detailed version: [details/time-of-day-and-lap-limit-details.md](details/time-of-day-and-lap-limit-details.md). Every detailed doc is in
[`details/`](details/).
