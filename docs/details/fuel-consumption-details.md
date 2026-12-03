# Fuel consumption (detailed)

Which events use fuel, where the settings live, and exactly how the game
drains it. Research only: no patch yet. Summary:
[fuel-consumption.md](../fuel-consumption.md). This is also the research
note (the `analysis/` copy was removed on 2026-10-19 as an exact duplicate).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU; `libRealRacing3.so` v14.0.1, the same lib as
`game/develified-libRealRacing3.so.gz`). Addresses are for that build only.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Which events

`tables/fuel-events.csv` lists all 265 events that use fuel, built from the
decrypted `events.dat`:

    python3 tools/rr3_nct.py events.dat.nct events.dat
    python3 tools/rr3_fuel.py events.dat tables/fuel-events.csv

| Event type  | Events | Examples |
|-------------|-------:|----------|
| Cup         | 205 | F1 Invitationals 2022 to 2024, Rd F1 2019 to 2024, Tuned Quests, Le Mans 2015, Rd Le Mans 2020 (event 41947) |
| Fuel        | 37  | Endurance Quest, Endurance Bootcamp, Le Mans 2016 Ford/Ferrari, Sab1000 2016, Ride The Storm, Path Of Defiance |
| NASCAR      | 18  | Nascar Quests, Daytona, Rd 2020 to 2023 Daytona/Richmond |
| Endurance   | 3   | Formula Future, Td V12 Speedster |
| Elimination | 2   | Rd Bmw M4 Gt3, Td Black Series |

Columns: event id, series, tier, track, laps, type, `fuel` (tank),
`consumption_rate`, `slipstream_rate`, `slipstreaming`, `throttle_seconds`
(tank / rate: seconds of driving until empty) and the raw options string.

## Where the settings live

Each event in `events.dat` has an options string (the event reader at
0xc678b8 reads it as the `options` field in `tools/rr3_event_index.py`; format in [game-data-details.md](game-data-details.md)), for
example:

    Fuel:8;forceManual;ConsumptionRate:0.056
    Fuel:8;ConsumptionRate:0.12;SlipstreamingConsumptionRate:0.03;...;NASCARGrid
    SlipstreamingEnabled;...;Fuel:23.5;ConsumptionRate:0.05;LapCountOffset:47

Fuel keys, read by the `RuleSet_Fuel` constructor (0x101ce50):

| Key | Stored at | Meaning |
|-----|-----------|---------|
| `Fuel` | +0x20 | Starting fuel (default 120) |
| `ConsumptionRate` | +0x24 (× 0.001) | Fuel used per second of driving |
| `SlipstreamingConsumptionRate` | +0x28 (× 0.001) | Rate while fully in a slipstream; defaults to `ConsumptionRate` |
| `ProgressHudIndex` | +0xc4 | HUD slot for the fuel gauge (default 1) |

Other options that often appear with fuel: `forceManual`, `SlipstreamingEnabled`,
`EmptyFinishState` (finish state used when the tank runs dry; names from the
table built at 0xf040c0), `LapCountOffset`, `RollingStart`.

## How it is switched on

- **Type 14 `Fuel` events** use `FuelMode` (constructor 0xffb1fc, vtable
  0x1ea49f0). It always builds a `RuleSet_Fuel` at +0x300. Event type names
  come from the string table at 0xc68978 (`Fuel` = 14).
- **Any other event type** gets the same rule set when its options contain a
  `Fuel` key: the options applier 0xf02518 (called from the race start at
  0xb05be8) looks up `Fuel` and calls 0xf032fc, which builds a `RuleSet_Fuel`
  and adds it to the mode as rule set `fuel`.

So fuel is data driven: adding `Fuel:N;ConsumptionRate:R` to an event's
options should turn it on for that event (not tested).

## How it drains

Update handler 0x101d344 (event 4, the per-tick update, with the tick in ms):

```
rate = 0
if car[+0x7f0] > 0.1 or car[+0x80c]:          # likely throttle above 10 % (inferred)
    rate = ConsumptionRate
    if car[+0x300] > 0:                        # slipstream amount 0..1
        rate += car[+0x300] * (SlipstreamingConsumptionRate - ConsumptionRate)
fuel -= rate * tick_ms                         # rate already × 0.001, so per second
```

- Lifting off the throttle uses no fuel; slipstreaming uses the slipstream
  rate in proportion to how deep you are in the tow (NASCAR: 0.12 alone,
  0.03 in a full tow).
- The HUD shows the remaining fuel as `%0.2f` with icon
  `hud//quest_hud_fuel.png`.
- Example: Endurance Bootcamp event 5871 (Dubai GP, 2 laps) has `Fuel:8`,
  `ConsumptionRate:0.056`, so about 143 seconds of throttle.

## Running empty

When fuel reaches 0 it is clamped to 0 and the handler calls 0xc280e4 on the
player car with state 8 (probably engine cut / out of fuel; inferred), then
fires two one-shot callbacks set by the mode. In `FuelMode` one of them
(0xffb498) sets a flag and calls the mode's finish routine (vtable +0x1e0), so
the race ends; the other (0xffb414) does nothing. For other event types the
callbacks come from 0xf040c0, which uses `EmptyFinishState`.

## Pit stops

None found. The lib has no in-race refuel or pit stop code or strings (all
`PITLANE_*` strings are the garage menu). The tank only goes down; the event
is tuned so the starting fuel just covers the laps if you drive efficiently.

## Not done

No lib or save patch. Candidates if wanted later: set `Fuel` higher or
`ConsumptionRate` to 0 in `events.dat` options (needs re-encrypting with
`rr3_nct.py`), or patch 0x101d344 so fuel never drops.

PR #23.
