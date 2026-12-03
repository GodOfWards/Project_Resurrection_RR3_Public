# Track time of day and the 20-lap limit (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

How the game decides a track's time of day, whether it can change during a
race, and what limits the lap count. Research only: no patch. Summary:
[time-of-day-and-lap-limit.md](../time-of-day-and-lap-limit.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU; `libRealRacing3.so` v14.0.1, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, the same lib as
`game/develified-libRealRacing3.so.gz`). Addresses are for that build only.
Static analysis only (2026-10-14); nothing here was tested in game.

## 1. Time of day

### 1.1 Track variants

Track data lives in `files/.depot/Tracks/data/*.bin.nct`, one file per
track **and** time of day. The file name ends in the time of day and the
track ID, for example:

    lemans-circuit-dawn-<id>.bin.nct
    lemans-circuit-noon-<id>.bin.nct
    lemans-circuit-sunset-<id>.bin.nct
    lemans-circuit-night-<id>.bin.nct
    bathurst-circuit-night-198.bin.nct
    bathurst-circuit-noon-24.bin.nct

From the 167 track files (list from the music research,
[`analysis/track-music.csv`](../../analysis/track-music.csv)): 61 noon, 37 sunset, 20
morning, 21 night, 14 afternoon, 13 dawn. Tracks with a night version:
Bathurst, Daytona road course and speedway, Hockenheim (3 layouts), Le Mans
(circuit and Sarthe), Lime Rock (3), Nurburgring (3), Richmond, Sebring (3),
Singapore, Yas Marina (2).

Events refer to one variant. `tools/rr3_event_index.py` prints it as the
`track` name, for example `Le Mans Circuit Night`, `Hockenheim GP Night`,
`Nurburgring GP Dawn`. So the time of day is chosen by the event.

### 1.2 Time-of-day names in the lib

A static initializer at `0x142ba00` fills a table of `std::string` at
`0x1fb5700` (24 bytes each). Entries 0 to 2 are quality names (`low`,
`med`, `high`); from `+0x48` the time-of-day names:

| Index | Name | Table offset |
|---:|---|---|
| 0 | noon | `+0x48` |
| 1 | dawn | `+0x60` |
| 2 | morning | `+0x78` |
| 3 | afternoon | `+0x90` |
| 4 | sunset | `+0xa8` |
| 5 | night | `+0xc0` |
| 6 | overcast | `+0xd8` |

`0x142b6bc(index)` returns name `index` (`0x1fb5748 + index * 24`).
`TrackDesc::GetTimeOfDayCutsceneName` (`0x141e288`, log strings at
`0x3a2613` "time of day = '[0]'" and `0x44c05c`) reads the track's index
from `TrackDesc+0xc`, then inserts `_<name>` before `.banim` to pick the
grid and fly-by cutscene for that time of day. `GetFlybyTimeOfDayCutsceneFilenameList`,
`GetGridCutsceneTimeOfDayList` and `GetHalfGridTimeOfDayCutsceneList` do the
same for lists. The index is a single value per track description: there
is no field for a start and end time, a speed, or a second time of day.

### 1.3 How a variant is lit

`TrackDesc::load` (around `0x141b000` to `0x141e200`, error string
`0x3e8309` "TrackDesc::load unable to load track desc file") reads a
key/value text file (keys are matched by hash, so their names are not in
the lib). Values are read with `atoi`, `atof`, `sscanf("%d,%d,%d")` and
`sscanf("%u,%u,%u")` (colours, divided by 255, stored in the `TrackDesc`,
for example `+0x1b0`). It also builds paths under the variant's
`/processed` folder for the track model, `_variation` model, `.rr_ai`
splines, `_sun`, `_sky` and `_sky_hills` models, and a `/shadowMaps`
folder (`0x14202d0`). A sun material can be `sun` or `moon` (`0x141c250`,
`0x141c264`; error "Unknown common material name referenced as Sun
Material").

What this means:

- **Baked:** lightmaps and shadowmaps (`Lightmaps and Shadowmaps`,
  `ModelLightmaps`, `lightmaps size (bytes)`), the sky and sun/moon models,
  and night-only emissive parts (`NIGHT_GLOW`, `glass_night`).
- **Run-time numbers:** the renderer's lighting values have debug
  "tweakables": `TWEAKABLE_LIGHTING_AMBIENT_R/G/B`, `_DIRECT_R/G/B`,
  `_DIRECT_INTENSITY`, `_DIFFUSE_*`, `_SPECULAR_*`, `_FOG_*`,
  `_FOG_SUN_*`, `_LIGHTMAP_INTENSITY`, `_LIGHTMAP_BRIGHT/DARK_TINT_*`,
  `_SKY_MULTIPLIER`, `_SUN_ASIMUTH`, `_SUN_ELEVATION`, `_IS_RAINING`,
  `_WETNESS`, plus tone maps `TONE_MAP_LATESUNSET` and `TONE_MAP_MOONLIGHT`
  (registration around `0x1438578` to `0x1439ea8`). These are filled from
  the track description at load and used by shaders
  (`u_LightDirWorldSpace`, `u_LightAmbientInteriorColour`,
  `u_LightmapTintColour0/1`). Inferred from names and the load code, not
  traced frame by frame.
- **No swap:** track loading is progressive at race start
  (`Track::LoadM3GTrackProgressively`, `CGlobal::renderer_LoadTrackProgressively`).
  No code was found that unloads one variant and loads another while a race
  runs.

### 1.4 Options for a day/night cycle

1. **Real cycle.** Would need live lighting instead of baked lightmaps, new
   art for tracks without a night version, and moving shadows. Not
   realistic as a lib patch.
2. **Fade the run-time values.** A code cave in the race tick could
   interpolate ambient, direct light, fog and sky multiplier towards darker
   values as laps pass (and switch on car headlights, which have their own
   `TWEAKABLE_HEADLIGHT_*` and `u_HeadLightMatrix`). The baked lightmaps,
   sky and lamps stay daytime, so the result is a darkening filter. Needs
   the exact addresses of the live lighting values (next step if wanted).
3. **Per-event variant.** Change the track of chosen events in
   `events.dat.nct` to another variant of the same circuit. `track` is a
   string in each event record (`tools/rr3_event_index.py read_event`),
   so this needs a tool that rewrites the record with a different string
   length, then re-encrypt with `tools/rr3_nct.py`. A multi-race series can
   then go dawn, noon, sunset, night with EA's real art.

## 2. The 20-lap limit

### 2.1 Where the limit is

`SetRaceLapCount(game, n)` at `0x10b2d18`:

    10b2d24  cmp   w1, #0x1
    10b2d28  csinc w3, w1, wzr, gt      ; n = max(n, 1)
    10b2d2c  cmp   w3, #0x15            ; n >= 21 ?
    10b2d34  b.lt  0x10b2d58
    10b2d4c  mov   w4, #0x14            ; log "The lap count, %d, is too large.
    10b2d50  bl    0x109f730            ;      Limiting this to %d." (0x3a9e3a)
    10b2d54  mov   w3, #0x14            ; n = 20
    10b2d58  str   w3, [game + 0x10c80]

It is called at race setup (`0xb08944`) with `GetModeLapCount` (`0xb05704`),
which for career race types returns the event's lap count (`event+0x20`).
See [time-trial-laps-details.md](time-trial-laps-details.md) for the mode
switch.

### 2.2 The event loader only warns

`CareerEvent` load (`CareerEvent.cpp:130`, `0xc67a0c`) reads the lap count
as a 4-byte value, stores it at `event+0x20`, and if it is 21 or more logs
"Warning: The event with ID %d has a lap count of %d, but the maximum is
%d." (`0x405c9d`) with 20. It does **not** change the value. So the clamp
in 2.1 is the only limit. In the game's own `events.dat` the largest value is 20
(151 events); counts above 11 are rare.

### 2.3 Who reads the race lap count

All direct readers of `game+0x10c80` (built as `mov #0xc80; movk #0x1, lsl
#16`):

| Address | What |
|---|---|
| `0xff167c` | Race-finish check: per-car laps done (`+0x528`) + 1, compared with the lap count; sets finished flag `+0x52c` |
| `0xb2fa28` | P2P multiplayer results |
| `0x134b114` | `RaceMetricsScreen` (`GAMETEXT_LAPS_NUMBER`) |
| `0x10057a0` | Analytics event field "Laps" |
| `0x14e23c0` | Analytics "% of race completed" |
| `0x159e1c4` | Copied into a crash/diagnostic header |
| `0xcfecb8` | Written directly by `DemoManager` (demo preset, no clamp) |
| `0x143ea9c` | Written at game-state init |

All use it as a plain integer. No fixed-size array indexed by lap number
was found on these paths. Per-car lap counters (for example around
`0xfec554`, 43 cars, `0x2b`) count laps and do not store a list per lap.
The HUD reads the count through `GAMETEXT_HUD_LAP_COUNT` (`0xf6c96c`,
`0xf6ee2c`, `0xf6fb10`), formatted as a number.

### 2.4 What raising it would take

1. **Lib:** at `0x10b2d2c` change `cmp w3, #0x15` to a higher limit + 1
   and at `0x10b2d54` change `mov w3, #0x14` to the new limit (and
   `0x10b2d4c` for the log). For example 99 laps: `cmp w3, #0x64`,
   `mov w3, #0x63`. Two instructions, no code cave.
2. **Data:** raise `laps` for the chosen events in `events.dat.nct`
   (plain 4-byte value per event; backlog item, no tool yet), or give the
   Debug Race Selector a lap option.

### 2.5 Race Selector lap slider (2026-10-20, issue #116)

The Debug Race Selector's lap slider (widget 20040) has its own range,
set at screen setup: `0xd98970` `mov w1,#1`, `0xd98974` `mov w2,#0xa`,
then `bl 0x107e538` (slider SetRange). So the develified selector stops at
**10 laps**. The value goes to `screen+0x298`, then event 18130 `+0x20`
(`0x9f5b0c`), then `SetRaceLapCount`. Patch for 99 laps: `tools/rr3_race_laps.py`
([race-laps-details.md](race-laps-details.md), 2026-11-05, not tested in game):

| Address | Develified | 99 laps |
|---|---|---|
| `0xd98974` | `mov w2,#0xa` | `mov w2,#0x63` |
| `0x10b2d2c` | `cmp w3,#0x15` | `cmp w3,#0x64` (`7101907f`) |
| `0x10b2d4c` | `mov w4,#0x14` | `mov w4,#0x63` (log only) |
| `0x10b2d54` | `mov w3,#0x14` | `mov w3,#0x63` |

The clamp's `cmp` takes a 12-bit immediate, so this shape allows at most
4094 laps. Replay recording is safe on long races (issue #117).
Full notes: [analysis/lap-limit.md](../../analysis/lap-limit.md),
[analysis/race-replay.md](../../analysis/race-replay.md).

To check in game after a build:

- HUD lap counter and results screen with 2-digit lap counts.
- Fuel events: tank size and burn are per event and there are no pit stops
  ([fuel-consumption-details.md](fuel-consumption-details.md)), so long
  fuel races would run dry.
- Long races: memory use, replay and ghost recording length.
- Time Trial is unaffected (it ends on its own lap timer, not this count).
- Whether `.depot` data edits survive server resync (unconfirmed, see
  [game-data-details.md](game-data-details.md)).

---

Summary: [time-of-day-and-lap-limit.md](../time-of-day-and-lap-limit.md).
