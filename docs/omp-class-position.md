# OMP class position: the HUD shows your place in your class (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

In an Online Multiplayer (OMP) race with more than one car class, the
in-race position on the HUD ("3rd") counts the whole grid. #327 decided
(D4, Tom 2026-11-15) that it should show the player's **place within
their own class**.

`tools/rr3_omp_classpos.py` **v1** (`omp-classpos@v1`, issue #831) does
that with one changed call and a small code cave:

- The game sorts every car each update and, when the player's overall
  rank changes, calls the HUD's position setter. The patch sends that call
  to the cave instead.
- The cave counts the cars ahead of the player **in the player's class**
  and calls the setter with that count + 1.
- **Each player's class comes from our MP server**, one number per player
  in the room's roster (LOBBY_SETTINGS, message 6). Sending it is a
  separate MP change (#327).
- **No class sent = the overall position, as today.** If every player
  has class 0 (today's MP, and every room that isn't multiclass), nothing
  changes.
- **OMP only.** Career, Time Trials, Race Selector and every other mode
  go straight to the setter unchanged.
- Everything else stays overall: the game's own rank, results, the
  FinishedMatch report, payouts, "you're leading" events.
- The label over the player's own car (`HudOpponent`) gets the same class
  position; the setter fills both.
- **iPhones**: `ios/tools/rr3_ios_omp_classpos.py` v1.0 (the same
  `omp-classpos@v1`, the same `CLASS_FIELD`) ports it; no iOS build has it
  yet, so iPhones keep the overall position for now
  (`ios/docs/details/ios-patch-details.md` section 57).

## Roster field: bit 11 (#831 Q1, decided)

The class travels in roster field **`slot+0x2e4`, message 6 flag bit 11**,
which the phone stores and nothing else in the game reads. The tool keeps
it in one constant, `CLASS_FIELD`. Tom made it final on 2026-11-23, after
the in-game test. MP sends the class in bit 11 (v0.35 and later).

The other candidate, `slot+0x2e0` (bit 10), is printed next to each name
on the race loading screen. It isn't used.

## Use

```
python3 tools/rr3_omp_classpos.py check LIB
python3 tools/rr3_omp_classpos.py patch IN OUT          # IN may be .gz
python3 tools/rr3_omp_classpos.py patch IN OUT --restore
```

`check` says develified, patched v1, or refuses an unexpected library.
`rr3_build.py patches` lists it as `omp-classpos@v1`.

## Status

v1 written 2026-11-16, emulator check
`tools/tests/rr3_omp_classpos_test.py` (needs unicorn). In **b58 alpha**
and later.

**Tested in game (2026-11-16, b58 alpha, two phones, Spa, OMP league 3,
CC v6.22, MP v0.35 sending bit 11):** the GT4 phone showed "1st" while
behind the LMP3 phone (#831).

Still to test (#259): a same-class pass changes the number; a room with no
classes and other modes show the overall position; a b57 phone and an
iPhone in a classed room (no crash); players joining or leaving
mid-race.

Details: [details/omp-class-position-details.md](details/omp-class-position-details.md).
Research: [analysis/online-multiplayer.md](../analysis/online-multiplayer.md),
"Live race position per class".
