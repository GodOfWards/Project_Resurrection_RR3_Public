# AI lap-time bench for a test build (summary)

A library patch for **test builds only**. It turns every Debug Race
Selector race into an AI lap-time bench: every car on the grid is
AI-driven at one skill and runs on stock stats with no car-to-car
contact, and every car's lap times go to a file. Tom asked for it on
2026-12-03 (#1435), to compare cars inside our custom car groups without
relying on PR. v1 was written on 2026-12-03; it is not in a build and
not tested in game. Research:
[../analysis/ai-lap-bench.md](../analysis/ai-lap-bench.md). Detailed
version: [details/ai-bench-details.md](details/ai-bench-details.md).

> **Not for public builds.** With this patch, every Debug Race Selector
> race is a bench race and the player has no control.

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What it uses

EA left an AI benchmark game mode in the library,
`AiPerformanceMeasuringMode`. Nothing in the game switches it on. When it
is on, a race is built as this mode instead of its own mode, and the mode:

- makes **every car AI-driven**, the player's car included (inferred: the
  player's car is one of the 43 car slots);
- sets every car's AI skill to 100 (profile `Benchmark100`);
- appends one line per car per lap to a CSV file.

## What the patch changes

- **When:** in a Debug Race Selector race (event 18130), and never in
  online multiplayer (OMP). Career, Time Trial, OMP and other races are
  unchanged.
- **Stock cars:** EA's mode puts every car at 100 % upgrades; the patch
  makes it 0 % (stock stats).
- **No contact:** cars drive through each other. Walls still count.
- **One profile:** EA's mode would go on to eight "grip test" profiles
  after the first race. The patch keeps `Benchmark100` until the race is
  left.
- **EA's own test loop off:** with the mode on, a front-end hook would
  start career events by itself and close the app at the end. The patch
  skips it.
- **Output file:** `Android/data/<package>/files/doc/ai_bench_laptimes.csv`.
  EA's file names are relative, and an Android app can't write there. The
  mode's three other CSVs (`ai_bench_aiperformancepos.csv`,
  `ai_bench_performancenodebynode.csv`, `ai_bench_aidecisions.csv`) go to
  the same folder. If a file can't be opened, the write goes to
  `/dev/null` instead of crashing.

One line per car per lap (EA's format):

```
event id, profile, lap, car field +0xa90, lap ms
18130, Benchmark100, 2, 7, 93412
```

`car field +0xa90` is not identified yet (inferred: a car number or grid
spot).

## How to run a bench (planned, untested)

1. Pick the car in the garage. Race Selector gives the AI copies of it.
2. Debug Race Selector: a Cup race, 3 laps, 42 opponents, on a track with
   43 grid spots. Daytona Road Course is the only road course with 43
   (`tables/track-grid-spots.csv`).
3. Start the race and leave the phone. The player's car is driven by the
   AI too.
4. After lap 3, leave the race. The bench does not end the race by itself
   (unchecked).
5. Copy `files/doc/ai_bench_laptimes.csv` off the phone. Use each car's
   best lap from laps 2 and 3: lap 1 is slowed by 43 cars in traffic.

Repeat for each car in the group, on the same track. The spread of the
43 identical cars shows how much noise one car's run has.

## How to apply

```
python3 tools/rr3_ai_bench.py check libRealRacing3.so
python3 tools/rr3_ai_bench.py patch libRealRacing3.so libRealRacing3.patched.so
python3 tools/rr3_ai_bench.py patch libRealRacing3.patched.so back.so --restore
```

The input may be gzipped. Emulator check:
`python3 tools/tests/rr3_ai_bench_test.py` (needs unicorn).

## Open (test in game)

- Whether the player's car joins the bench (AI-driven) or is left out.
- Whether a Cup runs one bench race per round.
- Whether the race ends by itself after the last lap.
- What `car + 0xa90` is.
- Whether 43 identical cars at skill 100 finish close together. That
  shows whether AI lap times follow the car's stats.
