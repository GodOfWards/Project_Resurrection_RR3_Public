# Time Trial `best`: the multi-lap ghost and Watch Replay (research, 2026-11-05)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #5 (release item, #288 decision 6). Static analysis of the develified
lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; `.text` address = file offset).
Nothing tested in game, nothing patched, no build. `TT` = `TimeTrialMode`,
`timer` = its lap-timing object at `TT+0x1b0` (the `best` cave's `x19`).

## 1. Answer

**The uploaded and saved ghost already holds one lap: the best one.** The
recording is reset at the start of every lap, including the laps the `best`
cave restarts. What Tom saw on 2026-10-20 (Watch Replay on the A32 showing
"both laps" of the A15's ghost) is most likely **the `best@v4` cave
restarting the Watch Replay itself**: Watch Replay runs through the same lap
timer and the same finish hook, and the cave compares the replayed lap with
the *viewer's* stored best for that event. A replayed lap that isn't faster
than the viewer's own best is "not a best", so the cave restarts the lap and
the ghost plays again from its start. The replay loops until the viewer
leaves.

So the fix is not in the recorder. `best@v5` must leave Watch Replay
develified (always finish), a two-instruction check. It fits in v4's own
cave space (section 5).

This replaces the handoff's assumption in #5 ("the ghost covers the whole
session") and confirms [race-replay.md](race-replay.md) §7.

## 2. The recording is reset every lap (handoff cause 1 and 2: ruled out)

The restart path the cave jumps to calls the lap-start callback, and that
callback resets the recorder:

```
102eb08  start a new timed lap (cave `restart`, also the first crossing)
102eb38  ldr x0, [x19, #0x30]          ; std::function __f_ of timer+0x10
102eb48  blr [x0]+0x30                 ; its operator()
```

- `0x102e8b4(timer, f1, f2)`, called from TT setup at `0x1040fb8`, copies
  `f1` into `timer+0x10` (its `__f_` pointer lands at `timer+0x30`) and `f2`
  into `timer+0x40` (`__f_` at `timer+0x60`, the finish callback the hook
  site `0x102eab4` loads).
- `f1`'s vtable is `0x1ea9e50` (GOT `0x1f74790`); slot `+0x30` is
  `0x1045bec`, which calls the stored member pointer, `0x10453e8` (GOT
  `0x1f74798`) on `TT`.
- `0x10453e8` (every lap start): reloads the ghost into `+0x80` and restarts
  its playback (`0x102502c` at `0x104544c`), then, if `TT+0x5f4 == 0`, calls
  `0x102515c` at `0x10454ac`: `0x159fe00` (reset) then `0x159fca4` (start).
- `0x159fe00` zeroes the clock (`+0x18`), last sample (`+0x20`), node
  (`+0x2c` = -1) and, while recording (`+0x3c == 2`), the sample count
  (`[recording+0]`). `0x159fca4` sets state 2, writes sample 0 (time 0 at
  `recording+0x130b8`, start position and speeds) and sets the count to 1
  (`0x159fdf4`) **unconditionally**. So the sample buffer starts over every
  lap whatever the recorder's state was.
- Only the node-time vector (`recording+0x17708`) survives, which v3/v4
  already clear.

`TT+0x5f4` is set once in the TT constructor (`0x1040f18`) from its 3rd
argument; the only caller (`0x1040c48`) passes `record+0x198 == 2` for the
event (`0x152dc90` / `0xcb66a4`). It is 1 only in **Watch Replay** (no
player car on car 0, no recording, no save: `0x10455e4` skips the whole
finish save when it is not 0). Every ghost that is saved or uploaded is
therefore recorded with `TT+0x5f4 == 0`, i.e. with the per-lap reset.

Handoff cause 3 (packed from something else): ruled out too. Both the
in-memory ghost (`0x10251c8` → `0x159dc90` at `0x10252bc`) and the upload
record (`0x10247ac` → `0x159dc90`, at `0x1045814`) pack the recorder
`[TT+0x318+0x70]`, the one reset above. The local file
`replays/event_<event>_member_0.replay` is saved from that record
(`0x137d750` at `0x1045a10`).

### 2.1 The game would not even accept a two-lap ghost

Every downloaded ghost (Watch Replay, Ghost Challenge, mail) goes through
`0x137e438`, which calls `0x159da1c` at `0x137e98c`: it parses the samples
and returns false unless the **last sample time < 1.5 × the record's lap
ms** (`0x159da3c..0x159da74`: `15·lap / 10`). A ghost holding two laps has
its last sample near 2 × lap and is rejected (`0x137eadc`). The A15 ghost
played on the A32, so it held less than 1.5 laps. The 8 server files
decoded on 2026-11-05 ([ghost-files.md](ghost-files.md) §1.2) all have last
sample / lap 1.012..1.081, and `rr3_cc_server.py` v5.42's `validate_ghost`
rejects ≥ 1.5 × lap as well.

## 3. Watch Replay runs through the `best` cave

- The timer is built with `w4 = (TT+0x5f4 == 1)` (`0x1040e4c..0x1040e64`),
  stored at **`timer+0x15c`** (`0x102ec58`). `0x102eb08` already branches on
  it (`0x102eb0c`). So `ldrb [x19, #0x15c]` in the cave is the Watch Replay
  flag.
- The lap timer is ticked in Watch Replay too (`0x1043444`, no `0x5f4` check
  in the TT tick), and the only place that sets `timer` state 2 (finished)
  is `0x102eabc`, right after the hook at `0x102eab4`. (`0x102e7f8` also
  stores 2, into a new buffer in the uncalled save `0x102e758`.) So a Watch
  Replay can only end through the cave.
- In Watch Replay, `0x10453e8` (`0x10454c8..0x10454e4`) attaches the camera
  player to car 1 (`[game+0x5508]+0xaa0`), the ghost car, and restarts the
  ghost playback at every lap start.
- The cave reads the lap just timed and the stored best of
  `[game+0x113a0]` (the event being watched) **from the viewer's save**.
  Lap ≥ that best → `clear` + `restart` → `0x10453e8` → `0x102502c`
  reloads and replays the ghost from sample 0. The viewer sees the ghost
  start another lap.

Result with v2–v4:

| Viewer's own best for the event | Replayed lap | Watch Replay |
|---|---|---|
| none | any | one lap, then results (develified) |
| slower than the ghost | faster | one lap, then results |
| faster or equal | slower | **loops** (the "second lap") |

Not saved in Watch Replay either way (`0x10455e4`), so the loop costs
nothing but the viewer's time. The v4 validity reset could also restart a
replay whose ghost car goes off track (expected, not traced).

## 4. Open questions in #5

| Question | Answer | Basis |
|---|---|---|
| Which lap is the best in a "two-lap" ghost? | There is no two-lap ghost. The file holds the lap that ended the session, which with `best` is the new best | static (§2, §2.1) |
| Live delta on lap 2+ against the wrong part of the ghost? | No: every lap start reloads `+0x80` and restarts the ghost playback (`0x104544c`), and the lap clock restarts. Fits Tom's "deltas work" | static + Tom |
| Does a one-lap session give a one-lap replay? | Yes (same path); the replay still loops on a viewer with a faster own best | static |
| Own ghost car in the next session drives every lap? | It drives one lap, and restarts with you at each lap start (`0x102502c` per lap) | static, untested |
| Stored multi-lap ghosts on the server? | None expected: the phone rejects them (§2.1) and CC v5.42 validates the same rule. Nothing to remove | static + ghost-files.md |

Corrections for the docs (patch session): `docs/details/time-trial-delta-details.md`
§3 says `0x104544c` is "when the session starts" and "nothing else reloads
`+0x80`"; `0x104544c` is inside the lap-start callback `0x10453e8`, so the
ghost reloads every lap. Its §6 item 4 is right about the samples.
[leaderboard-ghosts.md](leaderboard-ghosts.md) §8 "Multi-lap" bullet is
wrong (corrected there).

## 5. `best@v5` spec (for the patch session)

**What changes:** one check at the cave's entry: in Watch Replay
(`timer+0x15c` set) take the develified finish, before the validity check and
the best lookup. To stay inside v4's bytes, the `x21` save/restore goes:
`x21` is callee-saved (kept across the cave's three calls) and is
`timer+0x70` on entry (`0x102ea50`); the finish path doesn't read it before
the tick's epilogue restores it (`0x102eab8..0x102ead0`, `0x102eb50..`),
and the restart path needs it (`0x102eb30 mov x0, x21`), so `restart`
recomputes it. `b.lt finish` + `b clear` becomes `b.ge clear`.

**Sites:** hook unchanged (`0x102eab4`, `b 0x1ac0b40`). Cave
`0x1ac0b40..0x1ac0be4`, **164 bytes** (v4: 168), inside v4's own range.
`rr3_patch_sites.py find 0x1ac0b40 0x1ac0be4` and `find 0x102eab4 0x102eab8`:
only `rr3_tt_laps.py` best v2–v4. `username@v5` starts at `0x1ac0be8`,
`selector-times@v2` at `0x1ac0c40` (b51 stack): no overlap. No new cave,
`REQUIRES` unchanged. `state()` must still see v4 (its 168 bytes) and v2/v3.

```
1ac0b40  69 72 45 39  ldrb w9, [x19, #0x15c]   ; Watch Replay (TT+0x5f4 == 1)
1ac0b44  09 03 00 35  cbnz w9, finish          ; -> develified finish
1ac0b48  69 4e 44 b9  ldr  w9, [x19, #0x44c]   ; validity TT+0x5fc (v4)
1ac0b4c  3f 05 00 31  cmn  w9, #1
1ac0b50  80 00 00 54  b.eq valid
1ac0b54  09 00 80 12  mov  w9, #-1
1ac0b58  69 4e 04 b9  str  w9, [x19, #0x44c]
1ac0b5c  14 00 00 14  b    clear
valid:
1ac0b60  e0 03 13 aa  mov  x0, x19
1ac0b64  96 b6 d5 97  bl   0x102e5bc           ; lap ms
1ac0b68  f5 03 00 2a  mov  w21, w0
1ac0b6c  68 82 5d f8  ldur x8, [x19, #-0x28]   ; game
1ac0b70  09 74 82 52  mov  w9, #0x13a0
1ac0b74  29 00 a0 72  movk w9, #1, lsl #16
1ac0b78  01 69 69 f8  ldr  x1, [x8, x9]        ; event
1ac0b7c  41 01 00 b4  cbz  x1, finish
1ac0b80  00 e1 11 91  add  x0, x8, #0x478
1ac0b84  37 b4 e9 97  bl   0x152dc60
1ac0b88  f6 ea bb 97  bl   0x9bb760            ; event record or 0
1ac0b8c  c0 00 00 b4  cbz  x0, finish
1ac0b90  09 08 40 b9  ldr  w9, [x0, #8]        ; stored best
1ac0b94  3f 01 00 71  cmp  w9, #0
1ac0b98  6d 00 00 54  b.le finish
1ac0b9c  bf 02 09 6b  cmp  w21, w9
1ac0ba0  6a 00 00 54  b.ge clear               ; not a best
finish:
1ac0ba4  60 32 40 f9  ldr  x0, [x19, #0x60]    ; replaced instruction
1ac0ba8  c4 b7 d5 17  b    0x102eab8
clear:                                         ; node-time clear, as v3/v4
1ac0bac  68 ee 40 f9  ldr  x8, [x19, #0x1d8]
1ac0bb0  68 01 00 b4  cbz  x8, restart
1ac0bb4  08 09 40 f9  ldr  x8, [x8, #0x10]
1ac0bb8  28 01 00 b4  cbz  x8, restart
1ac0bbc  08 5d 40 91  add  x8, x8, #0x17, lsl #12
1ac0bc0  08 21 1c 91  add  x8, x8, #0x708
1ac0bc4  09 29 40 a9  ldp  x9, x10, [x8]
1ac0bc8  0b 00 80 12  mov  w11, #-1
loop:
1ac0bcc  3f 01 0a eb  cmp  x9, x10
1ac0bd0  62 00 00 54  b.hs restart
1ac0bd4  2b 45 00 b8  str  w11, [x9], #4
1ac0bd8  fd ff ff 17  b    loop
restart:
1ac0bdc  75 c2 01 91  add  x21, x19, #0x70     ; what the tick expects
1ac0be0  ca b7 d5 17  b    0x102eb08
```

Hex (assembled with llvm-mc, external branches fixed up for `0x1ac0b40`,
checked with llvm-objdump on a patched copy of the develified lib):

```
6972453909030035694e44b93f0500318000005409008012694e04b914000014
e00313aa96b6d597f503002a68825df8097482522900a072016969f8410100b4
00e1119137b4e997f6eabb97c00000b4090840b93f0100716d000054bf02096b
6a000054603240f9c4b7d51768ee40f9680100b4080940f9280100b4085d4091
08211c91092940a90b0080123f010aeb620000542b4500b8fdffff1775c20191
cab7d517
```

Option (not recommended): keep v4's `x21` save/restore and put the check
elsewhere. That needs 176 bytes and runs into `username@v5` at `0x1ac0be8`.

**Untested assumptions**

1. ~~Tom's loop: on 2026-10-20 the A32's own best on event 39675 was faster
   than (or equal to) the A15 ghost's lap.~~ **Confirmed by Tom
   (2026-11-05):** the A32 had a faster time on event 39675 (Vtec for
   Victory, Classic Honda Clash, Brands Hatch), so it is the "loops" row of
   §3. That the loop is the cause stays untested until test 1 below.
2. `timer+0x15c` is set only for Watch Replay (`TT+0x5f4 == 1`). Ghost
   Challenge and normal Time Trials have it 0 (inferred from the single
   constructor caller; not traced per menu entry).
3. With v5, a Watch Replay ends after one lap like the develified game and shows
   the replay results (develified path `0x1043b98`, `TT+0x5f4 == 1`).
4. Leaving `x21` = lap ms on the finish path is harmless (epilogue restores
   it; read from the listing above).

**Test plan (#259 items)**

1. Watch Replay of a ghost slower than your own best for that event
   (the A15/A32 case, event 39675 or any event where you hold the faster
   time): v4 loops (expected; confirms §3), v5 stops after one lap.
2. Watch Replay of a ghost faster than your best, and one for an event
   where you have no time: one lap on v4 and v5.
3. `best` session with two or more restarted laps then a new best: the
   saved ghost (own ghost car next session) drives one lap and the delta
   is right from the first corner (regression of v3/v4).
4. Off-track lap mid-session: only that lap is lost (v4 regression).
5. Optional: decode the new ghost on the server; last sample / lap ≈ 1.0x.

**Docs for the patch session:** `docs/time-trial-laps.md`,
`docs/details/time-trial-laps-details.md` §1 (v5 listing),
`docs/details/time-trial-delta-details.md` §3 (per-lap ghost reload),
tool docstring and `--best-version 5`, `tools/tests/` for `rr3_tt_laps.py`,
`rr3_patch_sites.py update` + `check`.
