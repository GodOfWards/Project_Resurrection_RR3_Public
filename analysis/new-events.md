# New events in events.dat (research, started 2026-11-03)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Deferred** (Tom, 2026-11-03): issue #300 holds the open questions.

Design #191 (a WTT with other cars needs its own event id, so old bests,
server times and ghosts don't mix) and #284 (custom career series). Question:
can we **add** a stream, tier, event and LTS record to `events.dat`, with
new ids, and does the game (and an existing save) accept it?

## What a WTT is made of (from the data, develified `events.dat`)

| Part | Where | WTT example (event 82870) |
|---|---|---|
| **Stream** (a career series) | stream table, before the tier list (records from about 0x1bf8; ids 0, 1, 2, … up to 9999 for internal ones) | stream (series) id **1671**, name `WTT_EVENT_NAME`, type **7** (limited-time series), then `NO_REWARD` |
| **Tier** | tier list at 0x34988 (21,767 tiers) | tier **123948**, series 1671, the car list (analysis/wtt-cars.md), one event |
| **Event** | inside its tier | event **82870**, Nürburgring GP Dawn, Time Trial, 1 lap |
| **LTS record** | LTS block at 0xd9b58e (805 records) | key **1520** = the stream's **index** in the stream table (not its id); dates, WTT flag |

So a new WTT is four new records with new ids: a stream (new id, appended
so its index is new), a tier (new tier id, its series = the new stream id),
an event (new event id), and an LTS record keyed by the new stream index.
Other files key streams by id too (`ltscol.dat`, `lud.dat`, `ttr.dat`:
analysis/weekly-time-trial.md §1); a WTT uses the common WTT folder and
reward key, so probably none of them needs a new entry (not checked).

WTT stream records look like this (bytes, 82870's neighbours):
`u32 650 · u8 0 · u32 id · string WTT_EVENT_NAME · u32 7 · 28 bytes 0 ·
u8 1 · u8 1 · u32 0 · string NO_REWARD`. Other streams have other fields;
the exact layout needs the stream reader (called from the events.dat
loader at 0xc755bc, `bl 0xc6aa04`; not traced yet).

## Next steps

1. Trace the stream reader and the stream table's count, so a tool can
   append a stream record safely.
2. Find what an existing save keeps per stream or per event (arrays sized
   by the stream count would break old saves): `character.2.dat`
   ([docs/save-file.md](../docs/save-file.md)).
3. Phone test (one phone, never the server first): a copy of WTT 82870
   as a new stream, tier, event and LTS record with the GTE cars and new
   ids; check that it shows, races, uploads (new event id on the
   leaderboard), and that career and the save still work.

Car-swap feasibility test (same cars list edit, existing event) in
[docs/weekly-time-trial.md](../docs/weekly-time-trial.md); result pending.
