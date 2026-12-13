# Race Selector runs: which modes upload, the improvement key, ghosts (issue #1507)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research for the design of verified Race Selector runs (#1507, context
#1498). Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) and
`game/data/events.dat.nct` (decrypted with `rr3_nct.py`), CC v7.15.
Static reading only; **nothing here is tested in game.** No code, no build.

Marks: **[dis]** read in the disassembly for this note, **[data]** read
from events.dat, **[inf]** inferred, not followed to the end.

Earlier notes: [race-stats.md](race-stats.md) §3 (10451 fields and gates),
[race-selector-tt.md](race-selector-tt.md) (event 18130, f3 = track),
[debug-menu.md](debug-menu.md) (selector start 0x9f5634, mode table),
[ghost-files.md](ghost-files.md), [leaderboard-ghosts.md](leaderboard-ghosts.md) §3.

## Short answers

1. **Speed Record is a Race Selector mode** (game mode 6, list entry
   `GAMETEXT_SPEED_RECORD`) and the selector can start it. Its 10451 record
   has event mode (f2) **7**, and f6 = the run's **peak speed**, stored as an
   int in what looks like 1/256 m/s, so km/h = f6 × 3.6 / 256 [inf, unit].
2. **Every playable selector mode passes the gates**, not just TT: event
   18130 has `+0xa1` = 1 (events.dat), so the TSM gate lets every mode
   through. The selector puts the player's car into 18130's eligible-car
   list, so the "car not eligible" gate passes too. Each record is
   f1 = 18130, f2 = the mode, f3 = track, f5 = 1 (series 9995 is stream
   type 4). CC recognises them by **event id 18130 only** (`IGNORED_EVENTS`).
   `Times` drops them. `RaceHistory` (`--race-history`) already keeps every
   one with all fields.
3. **Improvement key = the event id (18130): one record for every track,
   car and mode.** The "better" test depends on the mode: score modes
   (Speed Record among them) compare the record's best score, the others
   its best time. With `selector-times@v2/v3` the record is swapped per
   (track, car), but still not per mode. So a slower run never uploads,
   **unless** the record's `bCompleted` byte (+0x31) is 0: then every run
   uploads (who sets +0x31 for 18130 is not traced). Time Trial skips this
   test (its finish passes "always better").
4. **Ghosts only for Time Trial.** Only the TT finish queues a ghost
   (0x10459c0 / 0x10459c8). A selector TT ghost goes out as event 18130,
   and CC accepts it but drops it. Speed Record and every other mode upload
   no ghost. A TT ghost holds x, y every 208 ms, so a speed can be
   estimated. A Speed Record result has nothing to check its peak speed
   against.
5. **Minimal lib change:** force "better" for event 18130 in
   `UploadResultTask::Start` (one hook at 0xf4ce20, about 7 instructions in
   a cave). Then every selector run uploads. A peak-speed check for Speed
   Record would need a ghost or speed trace from that mode: a much larger
   change (§5).

## 1. Race Selector modes

Mode list: 31 ints at .data VA 0x1f80b20, `16, 0..15, 17, 18, 22..29, 20,
21, 19, 30` [dis]. Names come from 0x9f5194: entry m of a 31-entry table
built on first use (strings at +0x28 + m×8) [dis]. The numbers are **game
modes** (`game_DoSetupGameMode` 0xb088fc), not event modes.

| Mode | Name | Selector start (0x9f5634) | Event mode written to 18130 `+4` |
|---|---|---|---|
| 0 | GAMETEXT_ELIMINATION | race | 0 |
| 1 | GAMETEXT_HEAD_TO_HEAD | race | 1 |
| 2 | GAMETEXT_CUP | race | 2 |
| 3 | GAMETEXT_ENDURANCE | race | 4 |
| 4 | GAMETEXT_SPEAR_A_SPUD | race | 5 |
| 5 | GAMETEXT_BELL_RING | race | 6 |
| **6** | **GAMETEXT_SPEED_RECORD** | **race** | **7** |
| 7 | GAMETEXT_CONE_CHALLENGE | race | 8 |
| 8 | GAMETEXT_HILL_CLIMB | race | 9 |
| 9 | GAMETEXT_SPEED_SNAP | race | 10 |
| 10 | GAMETEXT_DRAG_RACE | race | 11 |
| 11 | GAMETEXT_HOT_LAPS | hidden by `modes@v1` (#40) | (3) |
| 12 | GAMETEXT_TOURNAMENT | hidden by `modes@v1` (#40) | dialog |
| 13 | GAMETEXT_REPLAY_CAPS | "Non-career Race Type" dialog | — |
| 14 | TUTORIAL | dialog | — |
| 15 | DEMO | dialog | — |
| 16 | SANDBOX | sandbox start 0x9f60ac (no event) | — |
| 17 | Hunter | race | 12 |
| 18 | Time Trial | race | 13 |
| 19 | FUEL | race | 14 |
| 20 | GAMETEXT_ROBERT | race | 15 |
| 21 | GAMETEXT_SPEED_GATE | race | 16 |
| 22 | PROMO | dialog | — |
| 23 | SPLIT SCREEN MP | dialog | — |
| 24 | GAMETEXT_P2P | P2P branch at 0x9f5664 (Race Selector P2P, #469) | — |
| 25 | PROMO SPEED SNAP | dialog | — |
| 26 | PROMO AUTOCROSS | dialog | — |
| 27 | CAR DEBUG VIEWER | dialog | — |
| 28 | TRACK PROFILING | dialog | — |
| 29 | TRACK PREVIEW | dialog | — |
| 30 | CAR RENDER | sandbox start 0x9f60ac | — |

How the start picks [dis]: `0xc735c8(mode)` maps game mode → event mode
(table at 0x4c42f4, 22 entries; anything over 21 → 17). Result 17 means
"not a career race type": modes 16 and 30 go to 0x9f60ac, the rest show
the dialog. Any other result is written to `18130+4` at 0x9f5ab0. The
reverse map (event → game) is `0xc735b8`, table 0x4c4268. With `modes@v1`
the combo shows 29 entries. **17 of them start an event-18130 race** (the
"race" rows), plus Sandbox, Car Render and P2P.

## 2. Which selector races send a 10451 record

Callers of the constructor 0xf4bc44 (args: `w2` result → task +0x10, `w3`
→ +0x14, `w4` → +0x18, `w5..w7` → bytes +0x1c..+0x1e) [dis]: SRM race end
0x103d338, TT 0x1044c2c / 0x1044d2c, Speed Record **0x1035c8c**
(`SpeedRecordMode`, vtable slot 38 at 0x1ea8590, function 0x103481c),
Speed Snap 0x10390ac, Drag 0xff6d00, others at 0xfefaac, 0xff1904,
0xffa2d4, 0xffea30, 0x1032cc4, 0xb23520, 0xb25dc0, 0xb2c724.

Gates in `UploadResultTask::Start` (0xf4bca0), in order, with source
lines from the log strings [dis]:

| # | Gate | Selector race |
|---|---|---|
| 1 | no current event, or game mode (`game+0x10c78`) = 14 Tutorial → "not a career event" (:388) | passes (event 18130) |
| 2 | distance driven < 300 m (:402) | passes for a normal run |
| 3 | car id not in `0xc6f82c(event+0x130)`, i.e. the tier's list at `+0xc0` → "not eligible … Cheated/debugged" (:430) | **passes**: the selector start writes the player's current car into the 18130 tier's `+0xc0` (and +0xa8, +0xd8, +0xf0) at 0x9f5cc8..0x9f5d48 [dis] |
| 4 | degraded car, every mode but TT (game mode 18) (:458) | same as career |
| 5 | **TSM gate** 0xf4ce60: `event+0xa1`; if 0, only an LTS stream in state 2 or event mode 13 passes (:672/:684) | **passes, every mode**: 18130 `+0xa1` = 1 (below) |
| 6 | not better than the previous result (:758) | §3 |
| 7 | result skill f8 > 100 (:762) | not traced per mode (Speed Record: 0x1348240 with 36) |

**`event+0xa1`** [dis, data]: the event constructor sets `+0xa0` = 0x100
(0xc677ec, so +0xa1 = 1). The events.dat reader 0xc678b8 then sets
**`+0xa1` = NOT the first of the two bools before the `u32` at +0xc0**
(0xc67cdc..0xc67cfc; `+0xa2` = the second bool). 0xc67fb4 clears it for a
stream of type 7 that isn't a competition, and for type 9. Event 18130
(file offset 0xc698fb) has that bool = 0 → `+0xa1` = 1. Series 9995
`DEBUG_RACE_SELECTOR` has type **4** (the u32 after its key; LTS series
read 7 there), so nothing clears it.

**Correction candidate for race-stats.md §1:** the same reading gives
`+0xa1` = 1 for most career events (bool = 0 in 13369 of 18597 type-2
events, all event types alike; every TT event has bool = 1). So gate 5
alone does not explain "career sends nothing". Check
`data/rr3-race-history.jsonl` on the box for records whose mode isn't 13;
it would show which is right.

**The record a selector race sends** (builder at 0xf4ce9c, fields as in
race-stats.md §3):

| Field | Value |
|---|---|
| f1 | 18130 (every selector race) |
| f2 | event mode from §1 (TT 13, Speed Record 7, Cup 2, …) |
| f3 | track id (+1 with the debug toggle *Modify Track Id On Upload*) |
| f5 | 1 (stream type 4) |
| f6 | the mode's result (TT: lap ms; Speed Record: peak speed, below) |
| f9, f11, f13–16 | car id, PR, 4 car stats |

**Speed Record f6** [dis]: `w2 = [SpeedRecordMode+0x304]` at 0x1035c6c.
+0x304 is reset to 0 (0x10341dc). During the run it takes the max of the
car's int `[[mode+0x2f0]+0x288]+0x124` while 0x158369c is true
(0x1035594..0x10355ec; presumably inside the speed zone [inf]). The HUD
reads it as `f6 / 256 / 83.333` (0x10353fc..0x103541c; 83.333 m/s =
300 km/h, a gauge fraction). So f6 is a speed in 1/256 m/s, km/h =
f6 × 0.0140625 [inf]. Career Speed Record events (event mode 7) in the
race history file would confirm the unit.

**CC today:** `IGNORED_EVENTS = {18130}` (`rr3_cc_server.py`).
`Times.add_history` keeps only mode 13, skips 18130 and logs `(dropped N
Race Selector result(s))`. Ghost 10694 for 18130 is accepted and not kept.
`RaceHistory` (v5.93, `--race-history`) writes every 10451 record (18130
included) with event, mode, f3..f5, f6, f7, f8, car, f10, PR and stats. So
CC can already tell a selector run (f1 = 18130) and its mode, track and car,
with no lib change.

## 3. "Upload only on improvement": the key

At 0xf4c2c0 the task looks up the event's progress record:
`0x9bb760(0x152dc60(game+0x478), event)`, a map keyed by **`[event]` =
the event id** [dis]. Then [dis]:

- no record, or task byte `+0x1d` set → "better" (w25 = 1, 0xf4ce1c..0xf4ce28);
- else `0x9ba5c0(record, result, 0xc68d5c(event))`:
  - `record+0x31` (`m_bCompleted`) = 0 → better;
  - type 1 (**score**, higher is better): `record+0xc` (`m_bestScore`) <
    result;
  - type 0 (**time**): `record+0x8` (`m_bestRaceTime`) > result, or -1.
- `0xc68d5c`: type 1 for event modes 0, 4, 7, 10, 12, 16 (mask 0x11491):
  Elimination, Endurance, **Speed Record**, Speed Snap, Hunter, Speed Gate.
  Every other mode is type 0.

`+0x1d` (constructor `w6`): **1** from the TT finish (0x1044c18,
0x1044d1c), **0** from Speed Record (0x1035c84), SRM race end and the
other modes [dis].

So:

- **Without `selector-times`**, every selector race (any track, car or mode)
  shares the one 18130 record. Score modes share `m_bestScore`, time modes
  `m_bestRaceTime`. Once a 300 km/h Speed Record is stored, a 290 km/h run
  on another track or car doesn't upload. Neither does a Speed Snap below
  that number (different units, same field).
- **With `selector-times@v2/v3`** (`rr3_selector_times.py`), the whole
  56-byte record is swapped per (track, car) at the start 0x9f5dc8. The key
  becomes (track, car), still shared by every mode on that pair.
- **TT** skips this test. Whether the TT finish creates the task for every
  valid lap or only for a new best is decided before 0x1044c2c and not
  traced here (0x1044aac..0x1044adc compares two values and checks
  `TT+0x5fc` = -1).
- **Open:** who sets `m_bCompleted` for 18130. If a selector race never sets
  it, every non-TT selector run uploads; the reset paths set it to 0
  (`0x9b9d84`, `selector-times`). An in-game test answers it (§6).
- **Order (untested):** if a mode's race end updates the record before
  `Start` runs, an improved result reads "not better" against itself.
  Career uploads presumably work, so the record is likely updated later.

## 4. Ghosts

- Only the TT finish calls the ghost queue: 0xf4e898 (competition) or
  0xf4e708 (every other TT) at 0x10459c0 / 0x10459c8 [dis]. It needs no
  replay (`TT+0x6f`, `TT+0x70` = 0), `TT+0x5fc` = -1 (valid lap) and the
  ghost flag `[ghost+0xf4]` (0x10247a4), which 0x10251c8 sets; that it
  means "new best" is [inf]. `Start` ends with 0xf4ee58, which only sends
  ghosts already queued.
- **Selector TT (event 18130):** ghost uploaded with event 18130 and the
  car; the record's `+0x54` holds the track (race-selector-tt.md §3).
  CC: `ghost event 18130 dropped (Race Selector)`.
- **Speed Record and every other mode:** no ghost. Nothing in those modes
  calls the queue.
- **What a ghost carries** (ghost-files.md): x, y every 208 ms, three u16
  (unknown), time, node times. A speed can be estimated from the distance
  between two samples. That is coarse, and only for a TT lap.

## 5. Minimal lib change (sites only, no patch)

**A. Every selector run uploads** (fixes §3):

- Hook **0xf4ce20** `ldrb w8, [x19, #0x1d]` → `b cave`. Cave: `ldrb w8,
  [x19, #0x1d]`; `ldr w9, [x20]` (x20 = the event here, see 0xf4ce34);
  `mov w10, #18130`; `cmp w9, w10`; `csinc w8, w8, wzr, ne` (w8 = 1 for
  18130); `b 0xf4ce24`. About 6 to 7 instructions.
- `rr3_patch_sites.py find 0xf4ce1c 0xf4ce30`: free (the whole Start
  0xf4bca0–0xf4d330 is free). Caves with room: 0xfeea40 (204 B), 0x1151bf4
  (208 B), 0x9876c4 (324 B).
- Effect: every selector race that passes gates 1–5 and 7 sends a record,
  slower runs too. Career and other events are unchanged. The phone's
  `rres.bin` queue grows by one record a run until sent.
- Narrower option: change `mov w6, wzr` → `mov w6, #1` at **0x1035c84**
  (Speed Record only; find: free). One word, but it also covers career
  Speed Record events.

**B. A peak-speed check for Speed Record:** needs data from the run
itself, either a ghost or replay recorded in `SpeedRecordMode` or a speed
trace in a new PRR subsync (race-stats.md §5 has the same shape for laps).
That is large lib work. The ghost queue items have a TT-only layout and the
recorder runs in TT. Not designed here.

**C. Run identity:** 10451 has no timestamp or run id. CC stamps the
arrival. Today a record and its TT ghost are matched by event, car and lap
ms (10694). For a page per run, CC's arrival time + member + f-fields is
the key; no lib change needed.

## 6. Open, for an in-game test (#259)

1. One selector Speed Record run, then one slower one (same track and
   car): does the second reach CC (`--race-history`)? This answers who sets
   `m_bCompleted` and confirms the key.
2. f6 of a Speed Record run vs the speed shown on screen (unit).
3. The `[SKILL]` log line for a Speed Record run: does f8 stay ≤ 100?
4. Do other selector modes (Cup, Speed Snap) reach CC with f1 = 18130
   and the expected f2?
5. race-stats.md §1 vs §2 here: do career races reach CC's race history?

## 7. Not traced

- 0x158369c (the condition for taking the max), the car field `+0x124`.
- The result-skill function 0x1348240 for Speed Record.
- Whether the TT finish builds the task only for a new best.
- The other constructor callers at 0xfefaac, 0xff1904, 0xffa2d4,
  0xffea30, 0x1032cc4, 0xb23520, 0xb25dc0 (modes not named here).
