# Time Trial: speed carried over from an invalid lap (research, 2026-12-01)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1290. Question (Tom, 2026-12-01): with `rr3_tt_laps.py --laps best`, an invalid
lap no longer voids the session. What stops a player from cutting the last
chicane (Spa's Bus Stop), giving up that lap, and starting the next lap
faster than a clean exit allows?

Static analysis of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`,
`.text` address = file offset). Nothing tested in game, nothing patched, no
build. `TT` = `TimeTrialMode`, `timer` = its lap timer at `TT+0x1b0`.

## 1. Answer: the hole comes from our own `best@v4`

| Lib | Invalid lap | Exploit |
|---|---|---|
| Develified (1 timed lap) | the session is void: "Time not recorded" | no: there is no next lap |
| `best@v2`/`v3` | voids every later lap too (issue #6) | no |
| `best@v4`/`v5` (b30 on, every current build) | the cave resets the validity field to `-1` and restarts the lap (`docs/details/time-trial-laps-details.md` §1) | **yes**: the next lap starts valid with whatever speed the cut gave |

`docs/details/time-trial-laps-details.md` §8 already lists the edge case
("an off-track that starts just before the line may be flagged on the old
lap only, so the new lap starts valid"). Nothing in the game checks the
entry speed of a timed lap.

## 2. What the lib does with validity

- `TT+0x5fc` (= `timer+0x44c`): `-1` valid, `0` off track, `2` damage.
  Set to `-1` once when timing starts (`0x1043388`) and by the `best` cave
  after an invalid lap.
- Writers: the off-track handler `0x1041a74` (`str wzr` at `0x1041b1c`) and
  the damage handler (`0x104205c`). Both act **only while the field is
  `-1`**, so a second cut on an already invalid lap does nothing.
- Every other reader is in the finish/results code `0x1043b64`
  (`0x1043c4c` … `0x10457ac`). With `best`, the cave decides before them.

The off-track handler only invalidates when its 4th argument `w3 == 4` and
its 3rd `w2 != 1` (`0x1041b00..0x1041b0c`). What 4 means (a surface or
wheel-count class) was not traced. A cut that the game doesn't class as
"4" is never flagged at all, which no lap rule can fix (§5).

## 3. WTT and TTC: time penalties, same hole (inferred here; static in §7.2)

Competition events run in penalty mode 2 (`analysis/wtt-time-trial-rules.md`
§1). There an off-track goes to `0x1041c60`: it adds
`TT_OffTrackPenaltyMs` through `0x102d884` (`[obj+0x54] += ms` on the object
at `TT+0x5e8`) and **leaves `+0x5fc` at `-1`**. The `best` cave sits in
the shared lap timer (`0x102eab4`), so it very likely runs in a WTT too:
a lap that is slower than the stored best (the cut lap, with its penalty)
restarts, and the next lap starts with the cut's speed and no penalty.

Not traced: whether the penalty is part of the lap time the cave reads
(`0x102e5bc`), and whether a WTT really keeps lapping with `best`. A
validity-only fix (§4) would **not** close the WTT case: the field never
leaves `-1` there.

## 4. Lib fix: the lap after an invalid lap doesn't count (`best@v6` sketch)

Usual sim rule (ACC, iRacing, F1 games): a cut also voids the next lap.

State: one byte, **`timer+0x15d`** ("carry"). It is padding after the
Watch Replay flag `timer+0x15c`; nothing in the lib reads `0x15d..0x15f`
of the timer (only `ldrb/strb #0x15c` at `0x102e56c`, `0x102eb08`,
`0x102eb78`, `0x102ec58`). The TT object comes from `new`, so the byte must
be set: change the timer constructor's `0x102ec58 strb w21, [x20, #0x15c]`
to `strh` (`w21 = w4 & 1`, so it writes the flag and a 0 at `+0x15d`).
`rr3_patch_sites.py find 0x102ec58 0x102ec5c`: free.

Cave logic at the lap end (after the Watch Replay check, before the best
lookup):

```
if field != -1:   field = -1; carry = 1; discard (clear, restart)
elif carry:       carry = 0;            discard (clear, restart)
else:             as v5 (best lookup)
```

The field stays `-1` during the carry lap, so a cut there is flagged and
voids the lap after it too: chaining cuts doesn't help. The v5 cave has no
room left (`0x1ac0b40..0x1ac0be4`, `username@v5` at `0x1ac0be8`): the
validity block can branch out to a free cave, e.g. `0x1151bf4..0x1151cc4`
(208 bytes free, `rr3_patch_sites.py find`: free) or `0xfee444` (1876).

For WTT (§3), the carry would also have to be set when the lap got a time
penalty: read `[[TT+0x5e8]+0x54]` at the lap end, or hook `0x1041c90`.
Needs tracing first.

Open for design:

1. Always void the next lap, or only when the cut is near the line (needs
   the node at the time of the cut; more state)?
2. The HUD shows "OFF TRACK" / "INVALID LAP" only from the two handlers;
   the carry lap would show nothing. Call the HUD message (`0xf56948`,
   10 s) from the cave, or accept a silent "this lap doesn't count"?
3. With no stored best, `best` finishes on the first valid lap. With the
   carry, the lap after a cut doesn't count either; same rule.
4. Old builds (b57 and older) keep the hole until players update; only
   the server can catch them (§5).

## 5. Server check: entry speed from the ghost

> **Decided 2026-12-01 (#1290):** flying laps stay. The server compares
> the ghost's entry speed with the **same ghost's** speed where its finishing
> lap crosses the line (rule t10). The field baseline below is only a
> fallback idea; the spec is in #1290.

The uploaded ghost holds one lap, the one that finished the session
(`analysis/tt-best-ghost.md` §2), with samples every 208 ms (f32 x, f32 y;
`analysis/ghost-files.md` §1.2). Sample 0 is written at the lap start
(`0x159fca4`). So **the distance from sample 0 to sample 1 (or 0 to 2) /
0.208 s is the speed over the line**, and CC can compute it like #771's
top speed.

- Baseline: per event and car, from trusted ghosts. Lap 1 starts from the
  game's rolling start; later `best` laps start flying, so the baseline is
  a mix. Compare against a high percentile of trusted ghosts, not the
  median.
- Works for every build, WTT ghosts included (uploaded since
  `competition-ghosts`, #392; #771 already scanned WTT 74842).
- Fuzzy: a clean, very good last corner is fast too. Hold for an admin
  (like t8 in #771), don't reject.
- It also catches a cut the game never flags (§2): it still shows as a
  fast start.

Recommended: both. The lib rule makes clean play fair; the server check
catches old builds, modded libs and unflagged cuts.

## 6. To check in game

1. Spa, `best`, normal TT: cut the Bus Stop, then does the next lap start
   valid and faster? (expected yes)
2. Same in a WTT: does a slower lap restart (WTT keeps lapping)? Does the
   cut lap show the penalty in its lap time?
3. Which cuts at the Bus Stop show "OFF TRACK" at all (the `w3 == 4` rule).

## 7. Follow-up research (sub-session, 2026-12-01)

Same lib, static only. For the t10 spec in #1290 and `best@v6`.

### 7.1 Is the ghost's end under the player's control? (t10)

**Sample 0 is at the line** (static). In the timer tick `0x102ea04`, the
crossing test (`0x102d5d4` at `0x102ea70`) and the lap start happen in the
same tick: `0x102eb08` starts the lap clock (`0x102da60`), then calls the
lap-start callback (`0x102eb48` → `0x10453e8`), which resets the recorder
and writes sample 0 (`0x159fe00`, `0x159fca4`) with the car's current
position. Sample 0 is therefore the first frame past the line (one frame:
about 1–3 m at racing speed).

**The finish is seen in the crossing tick, and recording does not stop
there** (static):
- The TT tick `0x1043420` runs the timer tick (`0x1043444`) and then, in
  the same frame, `0x102e5d4` (timer state == 2) → finish handler
  `0x1043b64(TT, 3)` (`0x104346c`).
- The timer's own finish callback (`timer+0x40`) is a no-op `std::function`
  (vtable from GOT `0x1f6dae0`, set at `0x1040fb0`).
- The recorder ticks through TT vtable slot `+0x178` = `0x1044d94`, which
  calls `0x1025494` → `0x159f504` while `TT+0x180` is 1 (racing) **or 2**.
  The finish handler sets `TT+0x180 = 2` (`0x10449fc`), so recording goes
  on after the line.
- `0x159f504` writes a sample every ≥ 201 ms of its own clock (`+0x1c`,
  global frame dt, GOT `0x1f6d660`) until 3000 samples.
- The recorder is never stopped at the finish: the only state-0 writer
  `0x159eb1c` is called on the **playback** ghost (`+0x88`, `0x1025520`,
  `0x1025b9c`) or by another class (`0x1027fb4`).
- The ghost is packed later by `0x10455b0` (the save: `0x10247ac` at
  `0x1045814`). The finish handler queues it as a step of the end-of-race
  sequence at `TT+0x4a8` (`0xf31824` with GOT `0x1f747c0` → `0x10455b0`,
  `0x1043fac`), after other steps (`0xf35e94`, `0xf36aa0`). That is why
  the last sample is 1.01–1.08 × lap: the samples past `lap_ms` cover the
  time until that step runs.

**Who drives after the line: not traced.** The finish handler fires race
event 3 to its listeners (`0x12ed244(TT, 3, …)` at `0x10449ec`; event 1 at
the race start, `0x10433ac`), and the lib has an `AI_CONTROL_PLAYER_CAR`
string (`0x4644b0`, no direct reference found). A hand-over to the AI after
the line is possible.

**For t10:** every sample with a time ≤ `lap_ms` was recorded while the
timed lap ran, so it is player-driven. Interpolating at `lap_ms` uses at
most one sample after it (≤ 208 ms later, mostly momentum). The spec's
"use the approach to the line, not the stretch after it" holds. Sample and
lap clocks both start in the crossing tick, but they are fed separately
(recorder: frame dt; lap clock: `0x102e048`). Expect a few ms of drift;
match on position, not only on time.

### 7.2 WTT/TTC with `best`

**The `best` cave runs in competition events** (static). The finish path
`0x102ea8c` → `0x102eab4` depends only on the timer's crossing count
(`+0x154`) and lap-started field (`+0x98`). Penalty mode (`TT+0x5f8`) is
not read there; it only changes the off-track handler. With a stored best,
a slower WTT lap restarts.

**The penalty is part of the lap time and is reset every lap** (static):
- The penalty object `TT+0x5e8` is `TT+0x220` = **`timer+0x70`, the lap
  clock itself** (`0x1041468`).
- `0x102d884` adds the penalty to `+0x54` and advances the clock through
  `0x102d980`, the same call the clock tick uses (`0x102e078`). So a
  penalty is extra elapsed lap time.
- The cave's lap time `0x102e5bc` reads that clock (`timer+0x9c/+0xa8/+0xc0`
  = clock `+0x2c/+0x38/+0x50`).
- Each lap start resets the clock (`0x102da60` → `0x102db10`: value =
  0).

So the cut lap carries the penalty, is slower, and is discarded. The next
lap starts clean with the cut's speed. **The WTT hole is real (static)**,
and t10 covers it like a normal TT.

For `best@v6` in WTT: `+0x54` (the penalty total) is **not** reset by the
lap start (`0x102da60` writes `+0x58`, `+0x69`, `+0x6c`, `+0x28`,
`+0x78..+0xa8`). "This lap got a penalty" therefore needs the value at the
lap start, i.e. one more stored word, or a flag set in the penalty branch
(`0x1041c90`). `TT+0x5f0` is not it: it means "currently off track" and is
cleared on return (`0x1041c68`).

### 7.3 What the off-track handler's arguments mean

`0x1041a74` is TT vtable slot `+0x148` (vtable `0x1ea9bd0`, GOT
`0x1f74788`; entry `0x1ea9d18`). The damage handler is `+0x150`. **Caller
not found:** none of the 244 `ldr xN, [xM, #0x148]` sites in the lib clearly
passes three int arguments (17 candidates checked; none fits).

Inferred from the handler alone:
- `w1 == 0` is required (likely the car index: player only).
- In penalty mode, `w2 == 1` clears `TT+0x5f0` ("back on track"), so `w2`
  is likely on-track (1) / off-track (0).
- `w3 == 4` is required to invalidate or penalise: **likely the number of
  wheels off track, i.e. all four**.

If so, a cut that keeps one wheel on the track surface (kerbs, a chicane
taken over its inside kerb) is never flagged. **Not traced; needs the
caller or an in-game test.** Strings for later: `TIME_OFF_TRACK_INSTANCE`
(`0x38d6c7`), `FRAME_OFFTRACK_PENALITY` (`0x396df1`), `Surface State`
(`0x3c4ddd`).

### 7.4 Effect on #1290

Nothing changes the t10 spec. It confirms:
- the sample 0 position;
- the "approach, not after" rule;
- the position match, because of clock drift;
- the WTT coverage.

The likely "4 wheels" rule makes the stage-2 line check (cuts the game
doesn't flag) more important.
