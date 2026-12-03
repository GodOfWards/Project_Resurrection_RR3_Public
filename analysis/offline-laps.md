# Offline races: where the lap count comes from (research, 2026-11-09)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #573. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) and of the develified
`data/events.dat.nct`. Nothing patched, nothing tested in game. "Inferred"
marks what the code or data suggests but was not followed to the end.
Builds on [lap-limit.md](lap-limit.md) and
[time-of-day-and-lap-limit-details.md](../docs/details/time-of-day-and-lap-limit-details.md) §2.

## Short answer

- **One source for every offline career event: `data/events.dat.nct`**, a
  4-byte `laps` per event (right after the track name). Career series,
  LTS, Seasons rounds and the Daily Race all race career events from this
  file (quests in `jobs.bin` point at career events too: inferred, not traced). No server reply carries a career event's lap count.
- **Only some race modes use it.** Cup, Head to Head, NASCAR and Fuel
  read the event's laps (23,451 of 50,374 events). Elimination, Endurance,
  Autocross, Speed Record, Speed Snap, Drag, Hunter, Bell Ring, Cone
  Challenge and Time Trial ignore it (hard-coded 1 or 3, or their own
  end rule).
- **Limit:** `SetRaceLapCount` clamps to 20 in the develified lib. The
  `race-laps` patch (already in b51, b52 and b53) raises the clamp to 99,
  so on those builds a data edit alone can go up to 99.
- **Cheapest route: edit `laps` in the served `events.dat`** (option a).
  The file already reaches every Android phone by asset update, so no
  build and no new patch are needed.

## 1. The data field

Event record in `events.dat` (reader `0xc678b8`, `tools/rr3_event_index.py`):
`u32 type, u32 id, str track, u32 laps, ...`. The loader
(`CareerEvent.cpp:130`, `0xc67a0c`) stores `laps` at `event+0x20`; above 20
it only logs a warning (`0x405c9d`) and keeps the value. The value is a
fixed 4 bytes, so an edit changes no length and moves no other data.

`tables/event-index.csv` already lists `laps` per event. In EA's data:
Cup 0–20 (126 at 20), H2H 1–10, NASCAR 1–20, Fuel 1–12; every other type
is 1.

Time Trial is the exception: the WTT/TTC schedule sync (`OnScheduleSyncComplete
... laps %d`) does carry laps, but Time Trial mode never reads them
([time-trial-laps-details.md](../docs/details/time-trial-laps-details.md)).

## 2. Which modes read it: `GetModeLapCount` (`0xb05704`)

Race setup (`0xb08944`) calls `GetModeLapCount`, a switch on the mode type
at `game+0x10c78` (byte table `0x4b7e24`, 25 entries; above 24 → 1), then
`SetRaceLapCount` (`0x10b2d18`). The mode classes come from the factory
switch at `0xb08994` (table `0x4b7e86`), matched to their vtables.

| Mode type | Class (factory ctor) | Laps |
|---|---|---|
| 0 | EliminationMode (`0xff90d0`) | 3 (ends by eliminations) |
| 1 | HeadToHeadMode (`0xffb4dc`) | **event `+0x20`** (1) |
| 2 | StandardRaceMode (`0x103d994`): Cup | **event `+0x20`** (1) |
| 3 | (`0xb248fc`, not named) | 1 |
| 4 | none (no mode object) | 1 |
| 5 | BellRingMode | 1 |
| 6 | SpeedRecordMode | 1 |
| 7 | ConeChallengeMode | event `+0x20`, or `+0x50` without an event |
| 8 | AutocrossMode | 1 |
| 9 | SpeedSnapMode | 1 |
| 10 | DragRaceMode | 1 |
| 11 | "Hot Laps Mode No Longer Supported" | 1 |
| 12 | "Online Multiplayer Tournament Mode No Longer Supported" | from online config |
| 13 | StandardRaceMode | 1 |
| 14 | TutorialMode | event `+0x20`, else 1 |
| 15 | DemoMode | 3 |
| 16 | SandboxMode | 1 |
| 17 | HunterMode | 1 |
| 18 | TimeTrialMode | 1 (own end rule) |
| 19 | FuelMode | **event `+0x20`** (1) |
| 20 | NASCARMode | **event `+0x20`** (1) |
| 21 | SpeedGateMode | event `+0x20` (1); no SpeedGate events in the data |
| 22 | PromotionalRaceMode | event `+0x20` |
| 23 | SplitScreenMode | 1 |
| 24 | online (`[game+0x54c0]` vfunc) | from online config |

(1) Unless byte `game+0x113b4` (`+0x73c` from the mode type) is set, then
1. Every race-start path found clears it (`0x9f6144`, `0xa4082c`,
`0xe60540`, `0xe68a9c`); no writer of a non-zero value found. Not a
concern for career races (inferred).

Without an event (`game+0x113a0` null) the count comes from `game+0x10c80`
(`+0x8`), which is how the Race Selector passes its slider value
([lap-limit.md](lap-limit.md) §2).

Event type → mode type is inferred from the data (Cup, H2H, NASCAR and
Fuel events carry laps above 1; all other types are always 1). The
converter itself was not traced.

## 3. What else reads the lap count

| Reader | Effect of more laps |
|---|---|
| Event card, `0xc7bd58` (`ldr w1,[event,#0x20]`, `GAMETEXT_LAPS_SUFFIX_COLON_W_VALUE`) | shows the data value as is, not the clamped one. Above the clamp the card and the race disagree. |
| HUD `GAMETEXT_HUD_LAP_COUNT` (`0xf6c96c` …) and race finish `0xff167c` | plain int ([time-of-day-and-lap-limit-details.md](../docs/details/time-of-day-and-lap-limit-details.md) §2.3) |
| Event option `LapCountOffset:N` (`0x10188d8`, per-car HUD `+0x218`) | 767 events show "lap N+1 of a longer race" (e.g. the last laps of a 200-lap race). Display only. Changing `laps` on those events keeps the offset. |
| Rewards (`gold:`, `mdollars:`, `vp:` options) | fixed per event, not per lap: a longer race pays the same (inferred from the data). |
| Save: `m_mEventProgress.m_bestRaceTime` | the best time stays the shortest race ever run on that event; after a raise the old short time stays as "best" (cosmetic). |
| Fuel (`Fuel:` / `ConsumptionRate:` options, 265 events) | tank and burn are per event, no pit stops: more laps can run dry ([fuel-consumption.md](../docs/fuel-consumption.md)). |
| TSM opponents (career races against other players' recorded results, via our sync server) | not traced. A result recorded at one lap count being raced against at another is a risk; see open questions. |

No per-lap array sized for 20 laps was found ([lap-limit.md](lap-limit.md) §4).

## 4. Options

| | (a) Edit `events.dat`, served by asset update | (b) Lib patch | (c) Server answer |
|---|---|---|---|
| What | set `laps` per event (or by series, track or type, or a multiplier) in the served `events.dat` | e.g. multiply in `GetModeLapCount` before `SetRaceLapCount`, or a PRR setting read there | the asset update is the server route; no sync reply carries career laps |
| Cost | small: one more write step next to `rr3_wtt_dates.py`; fixed 4-byte field | a new tool, code cave, patch sites, a build | same as (a) |
| Scope | per event (any grouping we want) | global (all lap-using modes), or a player setting | per event |
| Above 20 laps | needs `race-laps` (in b51–b53) | the tool can raise the clamp itself | needs `race-laps` |
| Event card | shows the new number | still shows the data number unless the card is patched too | shows the new number |
| Opt-in | no: every Android phone gets the same file (or testers only, CC tester set) | yes: debug menu / PRR setting possible | per player only if the server serves different files per player (CC tester set does this) |
| Reach | Android phones that took the asset update (a phone in Offline mode keeps the file it last downloaded: inferred); not iPhones | only phones with the build | as (a) |

Risks common to all: fuel events running dry, old "best" times staying
from shorter races, TSM results at another lap count, events with
`LapCountOffset` showing odd lap numbers if the total no longer matches
the story.

## 5. Recommendation

Option (a). It needs no build, reaches every Android phone with the file
already served, shows the right number on the event card, and can be
undone by serving EA's value again. Limit the first change to Cup, H2H and
NASCAR events (the modes that use laps), skip fuel events or raise their
tank, and keep within 20 laps until `race-laps` is tested in game (#259).
A lib patch (b) is only worth it for a per-player setting.

## 6. Open questions

- Which events: all career, only LTS / Seasons, or chosen series?
- Fixed values or a multiplier (e.g. ×2, capped at 20 or 99)?
- Same for everyone (served file) or a player setting (lib patch)?
- Fuel events: skip, or scale the tank with the laps?
- TSM: does a TSM opponent recorded at the old lap count still finish or
  behave correctly in a longer race? Needs a trace or an in-game test.
- Untested: an edited `laps` value in game (one event, below 20), and a
  value above 20 on a `race-laps` build.

Step 4 of the plan (emulator) was not run: a data edit adds no code to
emulate, and the loader keeps the value as is (§1). The real check is an
in-game race on one edited event.
