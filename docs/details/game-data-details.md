# Game data files (detailed)

The `.nct` encryption, the `events.dat` layout, and how each table in
`tables/` is built. Summary: [game-data.md](../game-data.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU). Addresses are in its `libRealRacing3.so` (v14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Where the files are

Under `Android/data/com.ea.games.r3_row/files/` (in `.depot` or `apk`), or
in the `files` zip:

| File | Contents |
|---|---|
| `data/events.dat.nct` | Every event: series, tier, track, laps, type, options |
| `vehicles/data/cardesc.list.nct` | List of car description file names |

## `.nct` encryption

RC4 with two changes, taken from the loader at `0x12bc330`:

1. The S-box does not start as 0..255. It starts as a fixed 256-byte
   permutation made of sixteen 16-byte blocks in `.rodata`, in this order:
   `0x38b600, 0x38bcb0, 0x3884d0, 0x38b610, 0x38be50, 0x38bad0, 0x389a70,
   0x3882d0, 0x38aab0, 0x38a860, 0x38a3a0, 0x38a870, 0x389a80, 0x389a90,
   0x388060, 0x388810`.
2. Standard RC4 key schedule with the 8-byte key at `0x49c8f8`.
3. The first 133 output steps are run and thrown away.
4. Then each data byte is XORed with the keystream as in normal RC4.

`.rodata` address = file offset in this build, so `tools/rr3_nct.py` reads
the S-box and key straight from the library (`--lib`, e.g. `develified-libRealRacing3.so` from
[getting-files.md](../getting-files.md); default: the repo copy
`game/develified-libRealRacing3.so.gz`). The cipher is symmetric: the same command
re-encrypts. A correctly decrypted `events.dat` starts with `RRCE`.

## `events.dat` layout

From the loader at `0xc74fb8` (tier reader `0xc6da90`, event reader
`0xc678b8`). Little-endian. Strings are u32 length + bytes; bools are one
byte (0/1).

1. Header `RRCE`, version `0x82`, then other tables, then the series list.
2. A u32 tier count, then the tiers. `tools/rr3_event_index.py` finds the
   tier list by scanning for a count (1,000..100,000) whose tiers all parse.
3. Tier: name, second name, u32, **tier id**, **series id**, u32, u32, bool,
   a list of (u32, u8) pairs, sponsor string, two strings, u32 event count,
   events.
4. Event: **type** u32, **event id** u32, **track** string, **laps** u32,
   six u32s, **options** string, then a fixed run of further fields (see
   `read_event` in the tool for the exact sequence).

Series names: the series list holds `u32 series id + text key` such as
`SERIES_TITLE_JAPANESE_SPORT_SHOWDOWN`; the tool takes the first match
before the tier list and turns it into a readable name (prefixes like
`SERIES_TITLE_`, `STREAM_` and suffix `_TITLE` dropped, title case). The
translated names are in another file, not found yet.

Event types (string table at `0xc68978`): 0 Elimination, 1 H2H, 2 Cup,
3 HotLaps, 4 Endurance, 5 SpearASpud, 6 BellRing, 7 SpeedRecord,
8 ConeChallenge, 9 Autocross, 10 SpeedSnap, 11 DragRace, 12 Hunter,
13 TimeTrial, 14 Fuel, 15 NASCAR, 16 SpeedGate.

The event loader warns when laps exceed 20 (`0xc67a2c`).

## Tables built from it

| Table | Tool | Rows | Columns |
|---|---|---|---|
| `tables/event-index.csv` | `rr3_event_index.py events.dat OUT` | 50,374 events in 21,767 tiers | event_id, series_id, series_key, series_name, tier_id, event_no, track, laps, type |
| `tables/fuel-events.csv` | `rr3_fuel.py events.dat OUT` | 265 events | see [fuel-consumption-details.md](fuel-consumption-details.md) |
| `tables/car-index.csv` | `rr3_car_index.py cardesc.list OUT` | 540 cars | see [car-index-details.md](car-index-details.md) |

`tables/event-ids.txt` is different: the 31,537 event ids in the community
maxed save (31,536 of them are in the index; 69361 is not).

## Editing events

An edited, re-encrypted `events.dat.nct` copied over
`files/.depot/data/events.dat.nct` **loads** (tested 2026-11-03, #191 test 2,
develified lib): the game checks no md5 or signature and keeps the file.
`tools/rr3_wtt_dates.py` changes WTT dates this way
([weekly-time-trial.md](../weekly-time-trial.md)). Other edits (lap counts,
fuel options) are not tried yet; changes that keep the file size are the
safe kind. Keep a backup of the original.

PRs: #14 (decryption, event index), #22 (car index), #23 (fuel list).
