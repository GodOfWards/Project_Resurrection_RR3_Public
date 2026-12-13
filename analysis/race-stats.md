# Race stats: what the game sends per race, and where every lap time lives

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research for Tom's request of 2026-11-10: get **every lap time** of an event
to our server, and find what else the game must send for player pages,
leaderboards and anti-cheat (#606). Design issue:
#638. Develified lib (md5 `0e8cc145…`), static reading only;
**nothing here is tested in game.**

Marks: **[doc]** read in an earlier note, **[dis]** confirmed by disassembly
for this note, **[inf]** inferred.

## 1. What each mode sends today

| Mode | Per-race upload | Lap data in it | CC keeps |
|---|---|---|---|
| Time Trial | 10451 record (mode 13), ghost (10695 slot, PUT, 10694 link) | result = one lap ms; ghost = best lap only | best per event per player (`--times`); fastest ghost per event |
| WTT / TTC | same 10451 (mode 13); ghost only with the competition-ghost patch | same | same |
| LTS | 10451 only when its stream is in state 2 (TSM gate, §3) [dis] | result value | dropped unless mode 13 (`add_history`, `rr3_cc_server.py:1810`) |
| Career / offline races | **probably uploaded** (corrected 2026-12-07, #1498): SRM race end builds an `UploadResultTask` and the TSM gate passes when `event+0xa1` is set, which the event constructor does for every event (0xc677ec); only inactive LTS and stream type 9 clear it ([imgui-stat-overrides.md](imgui-stat-overrides.md) §10.3) [dis]. Not seen on the server: CC keeps only mode 13 | — | dropped (`add_history` keeps mode 13 only) |
| OMP | StartMatch 10626, FinishedMatch 10532 (CC); MP msgs 54 and 14 (relay) | 54: lap count + **best** lap ms at each lap line; 14: race ms + best lap ms | `rr3-omp-results.jsonl`: position, status, time_ms, ratings. Car id + 4 floats of FinishedMatch dropped. MP decodes neither 54 nor 14 |
| Any (cloud save on) | `character.2.dat` via 10660/PUT/10661, at most every 12 h | per event: best position, best score, best race time, total race time; per car: times raced / won | newest 3 raw saves per member |

Never sent anywhere: per-lap list, sector times, assists, damage, upgrade
levels, wall-clock race duration, any per-race timestamp (the 10451 record
has none; CC stamps the arrival).

Subsync 68 (StatManager sessions, 0x78-byte records, zlib) is sent but not
decoded past the version line; CC keeps nothing (`stat-manager-sync.md`).
It might hold per-session counters; it needs its own research before use.

## 2. Where every lap time lives: `RuleSet_StandardRaceTiming`

Vtable 0x1ea76e0, 0xb8 bytes, one per car; built by 0x102e388 / 0x102e290.
Times are int32 ms [dis].

| Offset | Meaning |
|---|---|
| +0x28 | state: 0 idle, 1 running, 2 finished (0x102dd6c) |
| +0x50 | total race time (vslot +0x28 = 0x102e500) |
| +0x54 | penalty total (0x102d904, only caller 0x100a0c4) |
| +0x58 | current lap clock |
| +0x5c | penalty in the current lap (zeroed at lap end, not kept) |
| +0x60 / +0x64 | last lap / best lap (-1 at reset) |
| **+0x70 / +0x78** | **split vector**: cumulative time at each of 3 split nodes per lap (0x102e0d8; nodes at game+0x10360). Getters: count 0x102e540, element 0x102dddc |
| +0x88 / +0x90 | reference splits (loader 0x102e5e4 has no caller) |
| **+0xa0 / +0xa8** | **lap vector** (std::vector<int32>): 0x102dc10 pushes every lap; count = vslot 0x58 (0x102e550) |

Penalties are already inside the lap times (0x102d904 adds to the clocks).
Invalid laps are not kept per lap: one session flag, TT+0x5fc [doc].
`reset` 0x102da60 empties the split and lap vectors [dis].

**How to reach it at race end** [dis]:
- **Career (StandardRaceMode_Base; NASCAR, HeadToHead, Fuel, Demo share the
  race end 0x103cf04):** player timing object at `SRM+0x60` (stored by the
  constructor at 0x103bd40). All cars: `[[SRM+0x178]+0x88] + i*0xb8`, player
  = 0. Lap end: crossing handler 0x1016b98 → 0x102dc10 at 0x1016cfc (laps
  under 10 s are not recorded, 0x1016ccc).
- **Time Trial:** timing object embedded at `TT+0x220` (outer timer TT+0x1b0,
  +0x70). The timed-lap restart 0x102eb08 calls `reset`, so with
  `rr3_tt_laps.py` `best`/`reset` the vector holds **only the last lap**; a
  full list for a TT session must be collected in the `best` cave (0x1ac0b40)
  before it branches to 0x102eb08. The fixed-count variants skip 0x102dc10 on
  earlier laps [doc].
- **OMP:** same class per car (#523). Each phone has an exact list for its own
  car only.

Correction: the "finish check 0xff1674" in `lap-limit.md` and
`race-replay.md` is in ConeChallengeMode (vtable 0x1ea38a0, slot 0x168),
not every race; the 0xff0xxx timing code next to it is CarDebugViewerMode [dis].

## 3. The 10451 upload (`UploadResultTask`)

Builder 0xf4b520: u32 count, then count × 17 u32 (0x44-byte records), queued
as subsync 10451 at 0xf4b78c. Unsent records persist in **`rres.bin`**
(0xf4af90) [dis]. CC's `race_history` (`rr3_cc_blob.py:353`) rejects any
payload whose length isn't exactly `4 + n*68`.

| Field | Source [dis] |
|---|---|
| f0 | constant 7469 |
| f1 | event id |
| f2 | event mode (`event+4`, 13 = TT) |
| f3 | **track id**: 0x991c8c(`[[GOT 0x1f6d648]]+0x30`, the current track object), +1 if byte `[GOT 0x1f722d8]` set (debug toggle Cloudcell › Modify Track Id On Upload; [race-selector-tt.md](race-selector-tt.md) §3, #725) |
| f4 | int of an event float (0x0c69770): unknown |
| f5 | stream type `[[event+0x130]+0x108]+0x30 == 4` |
| f6 | result passed to the task (TT: lap ms) |
| f7 / f8 | player skill after the race / this race's skill result (log `[SKILL] Pre %d [Result %d] Post %d`, 0xf4c428); f8 > 100 skips the upload |
| f9 | car id |
| f10 | int of protected float `[game+0x10d88]+0x88`: unknown |
| f11 | PR |
| f12 | `car+0x4990` or `+0x4998` by byte `car+0x4996` |
| f13–16 | car stats (top speed, 0-100, braking, grip) |

Gates in Start (0xf4bca0) [dis]: no event or mode type 14; distance < 300 m;
degraded car (except TT); **TSM gate 0xf4ce60** (goes on only if
`event+0xa1`, or LTS stream state 2, or mode 13); result not better than the
previous one; f8 > 100. Callers of the constructor 0xf4bc44 include SRM race
end (0x103cf04 → 0x103d338), TT (0x1044c2c, 0x1044d2c), competition
(0x1044780 via 0xb2c704), and Autocross, Endurance, BellRing, Drag,
Elimination, Hunter, SpeedGate, SpeedRecord, SpeedSnap.

The task holds only `game`, not the mode: the timing object must be read at
the race-end function, not in Start [dis].

## 4. What the server can derive without a lib change

- **OMP best lap:** exact, from 14 (final) or the last 54 [doc, #523].
- **OMP lap 1 and every lap that sets a new best:** exact from 54. Other laps
  only as the gap between 54 arrivals at the server (tens of ms jitter)
  [inf]. The MP server must decode 54/14 and timestamp them; it has no
  match key that CC knows yet (#523 gap).
- **TT/WTT best lap splits:** the ghost's K node times are cumulative times
  along the lap; differences at chosen nodes give splits. Mapping to the
  game's 3 split nodes is untraced [inf].
- **Run history:** CC could keep every 10451 record (not just the best), with
  its arrival time and f3–f10, today.
- **Car stats in OMP:** the FinishedMatch car id and 4 floats, today dropped.
- **Career totals:** from the cloud save's event progress (bests and totals,
  not lists), when cloud save is on.

## 5. Lib patch options (design only)

- **Every lap, every mode:** at race end copy the lap vector (+0xa0) and split
  vector (+0x70) with event, mode, car and total into a heap block and send a
  new PRR subsync. Hooks: career 0x103cf04 (`[x19+0x60]`), TT finish
  0x1043b64 (`x19+0x220`) plus an append step in the `best` cave. Leave the
  68-byte 10451 record and `rres.bin` alone. Free: 0xfec9c4 cave (4956 B
  from 0xfecb10). `find`: 0xf4b520–0xf4b7d8, 0xf4bca0–0xf4d330,
  0x102dc10–0x102dd6c, 0x103cf04–0x103d400, 0x1043b64–0x1045000 free;
  0x102ea8c and 0x102eab4 taken by `rr3_tt_laps.py`. Caves are r-x, so the
  block lives on the heap (operator new 0x1e17b40).
- **OMP only, 8 bytes:** 54 sends the last lap instead of the best (vtable
  offset 0x18 → 0x20 at 0x1017064 and 0x1017280, #523). Mid-race, other
  phones see the last lap as "best" until 14; who reads it is untraced.

## Done on the server

- **S2** (CC v5.93): every 10451 record, every mode, with all fields and
  its arrival time, in `data/rr3-race-history.jsonl` (`--race-history`).
- **S3** (CC v5.93): the OMP car id and car figures each phone sends
  (StartMatch tail, FinishedMatch car + 4 floats) in the match record's
  player rows (`sent`).
- **S1** (CC v5.95, MP v0.31): MP appends each relayed 54 and own 14 to
  `data/mp-laps.jsonl`; CC joins it at settle: `best_lap_ms` and every
  lap (`laps_ms`, with `laps_how` best / total / gap) per member in the
  OMP record. Untested in game.

## Open

- f3, f4, f10 of 10451; subsync 68's inner list.
- When `UploadResultTask::Start` runs relative to the mode's destruction.
- OMP race end function (for an OMP hook of the "every lap" patch).
- Where assists and upgrade levels are kept at race end (not traced).
- Ghost node → split mapping.
- All 54/14 layouts: confirm with one logged race.
