# Weekly Time Trial ghosts: Watch Replay for WTT and TTC (detailed)

Every change the patch makes and the game code around it. Summary:
[competition-ghosts.md](../competition-ghosts.md). Issue #392; research in
[analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md) §3.3.

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Made on the `develified.apk` library (md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`). The tool checks the bytes it changes
> and refuses any library that doesn't match. See `analysis/gpu-variants.md`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What this changes

One instruction, 4 bytes, no code cave:

| Address | Develified | Patched |
|---|---|---|
| 0x10459bc | `77 00 00 36` `tbz w23, #0, 0x10459c8` | `03 00 00 14` `b 0x10459c8` |

Tool: `tools/rr3_comp_ghost.py` (`contents()`: `comp-ghost`). Site listed
in `tables/lib-patch-sites.csv`; it doesn't overlap any other tool.

## Why the ghost was never uploaded

Seen on the server (`cc.log`, 2026-11-05/06): a normal Time Trial sends
`10455`, `10695` (upload slot), PUT, `10694` (link), `10451` (result). A
WTT run (event 82870) sends only `10451`. No WTT ghost was ever stored, so
10476 answers `none` and Watch Replay can't load.

At the end of the Time Trial finish function (0x10458c8..0x10459c8):

```
0x10458c8  w23 = 0xc4080c([[event+0x130]+0x108]+0x10)   ; 0 if a pointer is null
           ...                                           ; set x0..x6, s0..s3
0x10459bc  tbz w23, #0, 0x10459c8
0x10459c0  bl  0xf4e898      ; competition: hold the ghost
0x10459c4  b   0x10459cc
0x10459c8  bl  0xf4e708      ; normal: queue the ghost, save ughd.bin
...
0x1045a40  bl  0xf4ee58      ; send every queued ghost: 10695 -> PUT -> 10694
```

- 0xc4080c is true for an LTS stream of sub type 2 (competition: WTT, TTC);
  see `analysis/wtt-time-trial-rules.md` §1.
- 0xf4e898 replaces the single held ghost (pointer at GOT 0x1f736b0). Only
  0xf4ea14 sends it, and only from 0xf4d870, the reply handler of
  `CompetitionUploadResultTask`'s 10451.
- That task is created only for a registered competition: LTS record
  `+0x10` indexes three sign-up descriptors (CRI, Formula E TTC, Road to
  Riyadh TTC). All 384 WTT records in `events.dat` have -1, so the task is
  never created. The time goes up through the normal `UploadResultTask`.
  The held ghost is never sent and is freed at the next Time Trial set-up
  (0xf4e9c0 from 0x10416cc).

## How the patch works

The branch always goes to 0xf4e708, so a competition finish queues its
ghost and 0xf4ee58 sends it right away, like any Time Trial ghost.

Why this is safe (develified lib, static analysis):

- **Same arguments.** Both targets get w0 (event id), x1/w2 (ghost data
  and size), x3, w4..w6 and s0..s3, set at 0x1045990..0x10459b8. Both build
  the same 0x50-byte record (data copy, event at +0x10, string at +0x18,
  values at +0x30..+0x48), so the queued item is what a normal Time Trial
  queues.
- **w23** isn't read after the branch (only restored in the epilogue).
- **The held ghost.** The only call to 0xf4e898 is at 0x10459c0, so after
  the patch the held slot stays empty. Its two readers check for null:
  0xf4ea14 (`cbz` at 0xf4ea40) and 0xf4e9c0 (`cbz` at 0xf4e9d8). Nothing
  is freed twice.
- **The result.** The 10451 result upload is created in another function
  (0x1044780 area) and doesn't read this branch, so WTT results and
  rewards are unchanged.
- **Event id.** The ghost carries the event id of the run (`[event]`), the
  same id the leaderboard row uses. `rr3_wtt.py` (`wtt@v2`) and a served
  `events.dat` only move dates, not ids.

## Server side (no change)

`rr3_cc_server.py` (v5.52) has nothing specific to event types:

- `Ghosts.link` (10694) drops only Race Selector ghosts (18130), events
  outside `--events` (WTT 82870 is in `tables/event-index.csv`: 1 lap), cars
  outside the car list, and files that fail `validate_ghost`.
- `validate_ghost` checks the file's own lap ms (`+0x60`): samples ≤ lap /
  208 + 50, last sample < 1.5 × lap, and event, car and lap equal to the
  link. A WTT ghost is one lap. Its record and the 10694 link are built from
  the same values, so they match. With time penalties, the lap ms is at
  least the driven time, which only makes the checks easier to pass.
  Untested with a real WTT ghost.
- `find` (10476) serves `<member>_<event>.bin` for any event but 18130.

## Check

- `python3 tools/tests/rr3_comp_ghost_test.py` (needs unicorn). It checks
  the develified bytes around the site and runs the branch in an emulator:
  develified sends bit 0 of w23 to 0xf4e898 and a clear bit to 0xf4e708;
  patched always reaches 0xf4e708 with the arguments unchanged. It also
  checks that only 4 bytes change and that `--restore` gives back the
  develified lib.
- In game (#259): after a WTT finish, `cc.log` shows `10695`, PUT and
  `10694 (ghost event <WTT id> … kept)`. Another phone's Watch Replay on
  that row plays the ghost once.
