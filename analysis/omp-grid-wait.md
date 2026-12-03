# OMP: stuck on the starting grid when one phone never loads (research, 2026-11-17)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Problem (Tom, 2026-11-17): in OMP, everyone sits on the grid forever when
one player never finishes loading. Wanted: after at most 20-30 s the race
starts for those who loaded, and the missing player is dropped and never
counted as a finisher. Issue: #891.

Develified lib, static reads (Tom's OK, 2026-11-17), plus
`tools/rr3_mp_server.py` v0.36 and `tools/rr3_cc_server.py` v6.29.

## 1. What the phones wait for

Two gates, both needed for the start lights:

1. **MP's launch time.** The lights need a launch time (`SET_COUNTDOWN`
   61; `analysis/online-multiplayer.md` "Why the lights don't light").
   MP sends 61 (`Server.countdown`) only when **every live phone of the
   room** has sent `FINISHED_INTRO` (10). A phone that stays connected but
   never sends 10 holds the room for ever. A phone that drops is
   forgotten after `IDLE_S` (30 s) and then no longer counted, so MP does
   send 61 in that case.
2. **The phone's own check, 0xbaed1c** (read 2026-11-17, confirms the
   2026-10-21 note): true when the phone's own slot state (0x12e7824 =
   `[own slot+0x1c4]`) is 3, and every other used slot (0x12e7ea0: state
   not 0, `+0x8b` clear) has `+0x7e`, `+0x7d` or `+0x7c` set, or state
   `+0x1c4` = 3. A slot gets state 3 only from its relayed 10 (case 10,
   0xbb0334, slot by sender address). The countdown waits on this check.

So when a phone drops, MP sends 61 to the others after 30 s, but their own
check still fails: **nothing ever tells them about the missing slot.**
When the phone stays connected without loading, even 61 never comes.
MP v0.36 has nothing for either case.

The order the phones send things in: 9 `FINISHED_LEVEL_LOADING` (relayed,
read by listeners only, 0xbb02e0), then 10 `FINISHED_INTRO` (state 3).
61 must come after both checks pass. Only 10 counts for the start.

## 2. What sets the flags (parser 0xbafca0; jump table 0x4beed8)

| Msg | Case | Effect on the named slot |
|---|---|---|
| 14 | 0xbaff50 | slot by sender address (0x12e8428), else by payload slot (0x12e6524); `+0x7c` = 1, `+0xb4` = race ms, `+0xb8` = best. No checks. |
| 15 | 0xbaffb8 | only when the phone's own state is not 0; slot **by sender address only**; then 0xbade68: unless state 0 or `+0x7d` already set, `+0x7d` = 1, a "player has left" line, and in an OMP event (type 0x18 or 0xc), when the slot has no `+0x7c` and no `+0x8b`, 0xc2d734(car, 1) on its car (not traced). |
| 35 | 0xbb0038 | payload = an fmRUDP address (u32 IP, u16 port), not a slot; slot by that address; unless `+0x7e` or `+0x8b`: `+0x7e` = 1, then the peer is dropped from the connection list (0x1463e90) and listeners are told (vfunc 0xb8). |

So MP can mark a missing slot itself, wrapped in 55 from that slot's
address (`10.0.0.(slot+1):60001`), as it already does for quitters:
- 15 then a no-time 14 (`0e` + u32 slot + 0xFFFFFFFF + 0xFFFFFFFF): sets
  `+0x7d` and `+0x7c`. FinishedMatch (0xf7d894) takes `+0x7d` before
  `+0x7c`, so the others report the player as **left** (status 2).
- 35: sets `+0x7e`. Reported as **disconnected** (status 3; CC: dnf).

Either one passes 0xbaed1c.

## 3. The 30 s finish timer and the forfeit end (0x10045b8)

Read 2026-11-17 (0x1004640-0x10047bc). Each frame it walks the other
slots:
- `+0x7c` (finished): keeps the **signed** maximum of `+0xb4` and counts
  the slot when its lap count `+0x1b8` is below the race's laps
  (`[this+0x198]`).
- `+0x7e` (disconnected): counts the slot.
- Anything else (still racing, **or `+0x7d` alone**): the maximum is set
  to 0 and the walk stops.

Then:
- **When every other slot is counted** (all disconnected or "finished"
  short of the laps), it calls `[this]` vfunc with 0 (0x10047bc). This is
  the race ending at once for the last player (the forfeit end seen
  2026-11-03 / 11-06 / 11-15; inferred from the effect).
- **Otherwise, when the maximum is 1 or more** (a real finish time), the
  others get 30 000 ms minus the time since then: the "30 s after the
  winner" timer.

Consequences:
- **A no-time 14 never starts the 30 s timer**: 0xFFFFFFFF is -1 signed,
  below 1. Safe before the race and in the middle of one (this also
  covers MP v0.36's `quit_release`).
- **A 15 alone never counts a quitter as gone** here, so it never gives
  the forfeit end. **This is what #870 really was**: in a 1v1 with a quit,
  the remaining player's forfeit end needs the quitter's `+0x7c` (or
  `+0x7e`). The race-end wait (0x12ea148) accepts `+0x7d` (read
  2026-11-17: `+0x7c`, `+0x7d`, `+0x7e`, `+0x74`), so #870's stated
  cause ("a 15 alone doesn't satisfy the wait") was wrong. The v0.36 fix
  was right anyway, because it sets `+0x7c`.
- For a no-show, **15 alone would break later forfeit ends** for the
  whole race: the walk stops at that slot for ever. Use 15 + no-time 14
  (or 35).
- **A 1v1 whose other player is a no-show ends at once** for the player
  who loaded, with either message: every other slot is counted at the
  first frame. CC then has a forfeit with no lap (#765 R4: nothing
  counted).

Ghosting: a slot with `+0x7c/+0x7d/+0x7e` may have its car put in the
ghost map (`analysis/omp-contact.md`), so the no-show's parked car
should not block the grid. That rule also needs `[car+0x288]+0xec8` and
`+0x1ac` ≥ 3, which were not traced.

## 4. The late phone

Once dropped, MP ignores it: a 10 from a phone in `room.gone` is not
counted, and `relay` drops everything from a gone phone. Without more, it
would sit on its own grid for ever: it never gets 61, and its own check
waits for nobody's slot. MP should end its connection with an Abort
(reason 1, the code the lib uses for its own disconnect). What the phone
shows then (a "connection lost" screen and back to the menu, presumably)
is **untested**. Nothing in the lib lets it join a race already
launched: the launch time and the roster are set once.

## 5. CC today, for a no-show

- **Starters** = the StartMatch roster (every slot of msg 8), so the
  no-show counts as a starter.
- The others' FinishedMatch rows give it status 2 (left) after 15 + 14,
  or 3 (dnf) after a 35. It sends no report itself, or, if it loaded late
  and still reports, its own report says whatever its phone saw.
- `rating_changes` (v6.24-v6.28): it is a non-finisher, so it **loses
  to every finisher** (#765 R1). The quorum is `2 × finishers >= n`, with
  n counting it. **A no-show makes quorum harder**: in a 4-room with 1
  no-show and 2 finishers out of 3 racers, quorum holds (2 ≥ 4/2). With
  1 no-show and 1 finisher out of 3, it does not.
- **`--laps-file`: an existing problem.** `record_lap` writes
  `members` from the phones **still connected**. After a phone drops,
  later lines list fewer members, `OmpLaps.poll` keeps the newest list,
  and `OmpLaps.find` (exact member set) no longer matches the match. A
  dropped no-show (or a quitter who disconnects before the others'
  last lap line) would cost everyone their lap times. Fix: `members`
  from the roster as locked, not from live connections.

## 6. Proposal

**MP (`--grid-timeout`, default 30 s; 0 = off, as v0.36):**
- The timer starts at the room's first 10. When it runs out with live
  phones that have not sent 10, MP drops each one (`room.gone`, Abort
  reason 1 to it, nothing more relayed). It sends every phone that did
  load a reliable 55 with a 15 and then a no-time 14 for that slot (the
  v0.36 quitter messages), then the 61 countdown as usual. The 15 and 14
  go out before the 61 on the same reliable channel, so they arrive first.
- **The same release when a phone drops before the launch** (Abort, or
  `IDLE_S` silence), which already lets MP send 61 but leaves the others
  waiting today. A drop before 10 can be a crash on load.
- One log line per dropped phone: `OMP grid timeout: slot N (addr,
  member M) not loaded after 30 s; dropped, sent the K other phone(s) its
  slot as left (vX, #891)`. For a drop before the launch: `OMP grid: slot N (...)
  dropped before the launch; ...`.
- A `--laps-file` line `{"msg": "noshow", "member", "slot", "t",
  "launch", "members"}` for each no-show with a member id, and
  `members` from the locked roster in every line (the §5 fix).
- Not recorded in the replay (like `quit_release`). The replay header
  already lists the player.

**Which message: 15 + 14 (recommended), not 35.** It is the quitter
pattern the phones already get from MP v0.36 mid-race, it reports the
player as left (2), and it leaves the forfeit end working. A 35 would
also work and would also drop the peer on each phone (0x1463e90). But it
was never sent by MP, and it makes the player dnf (3).

**CC: a no-show is not a starter (recommended).** From the `noshow`
lap line: status `noshow` (the site: "did not start"). It is left out of
n for the quorum, never rated, and gets no race finished, win or podium.
- Why not the quitter rule (#765 R1): a crash or a slow phone on the
  loading screen is not a choice. A dodge here (killing the app during
  loading) gains nothing beyond skipping the race.
- Without the line (a guest with no member id, or `--mp-laps` off), CC
  can't tell a no-show from a quitter, and today's rule applies (left,
  quitter rule).

**Lib: no change needed.** Nothing in the race start hard-waits beyond
0xbaed1c and the launch time, and MP can satisfy both.

## Untested

- U1: a 15 + no-time 14 relayed **before the countdown** is handled as
  mid-race (same handlers; own state is 3 once the phone's intro is
  done, and the 15 handler only needs it non-zero).
- U2: the phones start the countdown when 61 arrives after those flags
  are set (0xbaed1c true, launch time set).
- U3: what the dropped phone shows after the Abort.
- U4: a 1v1 with a no-show ends at once for the remaining player
  (forfeit end), and the results screen and FinishedMatch look like a
  quit.
- U5: a no-show's parked car becomes a ghost.
