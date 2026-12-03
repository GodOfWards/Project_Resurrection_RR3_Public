# WTT race rules: time penalties vs. invalid laps (research, 2026-11-04)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Design #325: a WTT should race like a normal Time Trial (laps, invalid laps
for offs and contacts), with stock cars. Develified lib, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, static analysis. Not tested in game.

## 1. Penalty mode (step 1, done)

**0x1040cb8 (event) returns the event's penalty mode:**

| Returns | When |
|---|---|
| 0 | 0xcb66a4(manager 0x152dc90, event id) is true and `[manager+0x198] == 2` (not identified) |
| 1 (normal: invalid laps, inferred) | "Allow Time Penalty" off; or no stream (`[event+0x130]` = 0) and Force off; or the stream is not a competition |
| 2 (time penalty) | Allow on **and** (Force on, or 0xc4080c(stream id `[[event+0x130]+0x108]+0x10`) is true) |

- **Allow Time Penalty**: byte at 0x1f83980 (GOT 0x1f722c0), **default 1**
  (initialised data). Toggled by the debug menu `Time Penalty|Allow Time
  Penalty` (callback near 0xe52d08).
- **Force Time Penalty everywhere**: byte at 0x1fa0724 (GOT 0x1f722c8,
  .bss, default 0). Debug menu `Time Penalty|Force Time Penalty everywhere`
  (0xe52f80 flips it).
- **0xc4080c (stream id)**: looks the stream up in the LTS object
  (`singleton 0x10ab914 + 0x5e8`, map at `+0x70`/`+0x78`) and returns
  true when its LTS record (`+0x18` vector, 0x108 bytes each) has **sub
  type 2**, i.e. a competition (WTT and TTC). It has **23 callers** (menus,
  rewards, ...): never patch it.
- Penalty sizes come from server variables `TT_OffTrackPenaltyMs`,
  `TT_OffTrackContinuousPenaltyMs`, `TT_OffTrackPenaltyIntervalMs`,
  `TT_CollisionPenaltyMs` (read near 0x1041324..0x1041368).
- 0x1040cb8 has 2 callers: 0xc68144 and 0x1040c34 (not traced).

So WTT and TTC race with time penalties because their stream is a
competition LTS; a normal Time Trial gets mode 1.

**Candidate patch (not written):** 0x1040d3c `bl 0xc4080c` → `mov w0, #0`.
Competition streams then get mode 1 like a normal Time Trial, Force still
works from the debug menu, and the 23 other users of 0xc4080c are not
touched. Also affects TTC (the other sub type 2 LTS), which is the same
competition type.

**Decided (Tom, 2026-11-04): keep the penalties** (WTT/TTC stay 1 lap
with time penalties, as EA made them). The fix candidate above is not
wanted. Stock cars for **OMP, WTT and TTC** (all competition streams), not
normal Time Trials.

## 2. Stock for WTT and TTC: telling the hook which event is raced (step 3)

OMP stock (`rr3_omp.py` part `stock`, `tools/asm/rr3_omp_stock.s`) hooks
0x1311b30, which builds a car performance record and has **13 callers**
(race and menus), and goes stock only while an OMP match runs. For WTT and
TTC it needs "the event being raced is a competition":

- **Current event:** `game = [[GOT 0x1f6d5d8]]`, `event = [game+0x113a0]`.
  The Time Trial results read it there (0x1043bf4: `[mode+0x188]` is the
  same game object), and 0xcad010 reads it through the GOT after checking
  `[game+0x1c0] == 1`. The pattern `+0x113a0` appears 196 times.
- **Its stream:** `[[event+0x130]+0x108]+0x10`, as in 0x1040cb8.
- **Competition:** `0xc4080c(stream id)` (sub type 2 LTS), callable from a
  cave (it calls the singleton 0x10ab914 itself).

**In a race now (traced 2026-11-04):** the game keeps its current game
mode (`m_pCurrentGameMode`) at **`[game+0x10d88]`** (`game + 0x10378` +
`0xa10`). The race-end function around 0x10af21c (x19 = game, which also
holds `+0x113a0`) calls the mode's destructor and stores 0 there
(0x10af2e4); the event pointer `+0x113a0` is **not** cleared, so it goes
stale after the race. `[game+0x1c0]` is a separate game state number
(compared with 3, 1, 2), not needed.

**Stock condition (proposed):** OMP match running (as `stock` v1), **or**
`game = [[GOT 0x1f6d5d8]]`, `[game+0x10d88] != 0` and
`0xc4080c([[[game+0x113a0]+0x130]+0x108]+0x10)` is true, with null checks on
each pointer. Menus and the garage build records with no mode, so they keep
the real upgrades.

**Not known:** whether the race's car record is built after the mode is set
(else stock would not apply in WTT/TTC); the in-game test answers it.

## 3. Still to look at



- One lap: the WTT event has laps = 1 in `events.dat`; check whether
  `rr3_tt_laps.py` (0x102ea8c) applies to competition events or is skipped
  for them, and whether `rr3_drive_cost.py` covers the WTT entry.
- What mode 1 vs 2 changes besides penalties (invalid-lap marking, the
  results screen, the 10451 upload).
