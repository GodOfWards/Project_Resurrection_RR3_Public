# OMP league from the server: every changed byte

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../omp-league.md](../omp-league.md). Issue #961 (stage 1),
#1109 (v3);
research [analysis/omp-card-leagues.md](../../analysis/omp-card-leagues.md)
(#927). Develified lib md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`.

## Patch

```sh
python3 tools/rr3_omp_league.py patch IN OUT      # v3, omp-league@v3
python3 tools/rr3_omp_league.py patch IN OUT --version 2   # v2, for testing
python3 tools/rr3_omp_league.py patch IN OUT --version 1   # v1, for testing
python3 tools/rr3_omp_league.py check LIB
python3 tools/rr3_omp_league.py patch IN OUT --restore
```

## v1 (`omp-league@v1`)

| Address | Develified | v1 | What |
|---|---|---|---|
| 0x14ca1d0 | `52800028` `mov w8, #1` | `97ec8d9f` `bl 0xfed84c` | Race Now: the league stored at `mp+0x120` (0x14ca1d8) comes from the cave |
| 0xf7426c | `0b150129` `add w9, w9, w21` | `11000529` `add w9, w9, #1` | the current race (0xf74168) = `(flag + 1 + t / period) % 3` for every league |
| 0xfed84c..0xfed86c | dead benchmark table filler (8 words) | the cave below | `tools/asm/rr3_omp_league.s` |

The cave (`league_from_server`, 0xfed84c):

```
ldr  x8, [x24]           // x24 = &the OMP schedule object (GOT 0x1f6dac0, 0x14ca1a0)
cbz  x8, 1f
ldr  w8, [x8, #0x1a8]    // 10536 field 32 (copied at 0xf75764 on each valid sync)
sub  w9, w8, #1
cmp  w9, #2
b.ls 2f                  // 1..3: keep
1: mov w8, #1            // else 1, as develified
2: ret
```

Words: `f9400308 b40000a8 b941a908 51000509 7100093f 54000049 52800028 d65f03c0`.
Develified words there: `b9000109 f9400a89 3dc00280 f9000d09 3c808100 a900fe9f f900029f f9400949`.

- The cave uses x8 and x9 only. x9 is dead at the call site: the next
  call (operator new at 0x14ca1dc) clobbers it. The calling function
  saved x30 on entry.
- Cave choice: free end of 0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`,
  requires nothing), right after `rr3_debug_menu.py` settings-v7
  (0xfed800..0xfed84c). `rr3_patch_sites.py check`: no overlaps.

## v2 (`omp-league@v2`): invites and matchmaking use the schedule's league

Tom, 2026-11-25: an invite race is in the host's league, and a friend
with that league unlocked follows the host (option B). Research:
[analysis/mp-invites.md](../../analysis/mp-invites.md) section 6.

**Why:** all three OMP entries call 0xf76bf8 before car select:
- matchmaking, from 0xf766ac;
- the host's invite room, from 0xf76198;
- the invited friend's CONFIRM, from 0xf79e38.

0xf76bf8 reads the league from `mp+0x120` (0xf76e18) and copies car list
1 (`omp+0xb8`), 2 (`+0xd0`) or any other value (`+0xe8`). Only Race Now
wrote `mp+0x120` first (v1's cave). So an invite used whatever the last
race left:
- CC's StartMatch league after an OMP race;
- 0 after a Race Selector race, which means C's cars.

v2 = v1 plus:

| Address | v1 (= develified) | v2 | What |
|---|---|---|---|
| 0xf76e18 | `b9412134` `ldr w20, [x9, #0x120]` | `94183617` `bl 0x1584674` | 0xf76bf8's league comes from the cave |
| 0x1584674..0x15846a0 | develified (11 words of an unreferenced physics-state compare routine) | the cave below | `tools/asm/rr3_omp_league.s`, section `.prr_entry` |

The cave (`league_for_entry`, 0x1584674; x8 = the GOT slot of the OMP
object, loaded at 0xf76e14; x9 = mp):

```
ldr  x10, [x8]            // the OMP schedule object
cbz  x10, 1f
ldr  w11, [x10, #0x1a8]   // 10536 field 32, or the league card's last tap
sub  w10, w11, #1
cmp  w10, #2
b.hi 1f
mov  w20, w11             // 1..3: this league
str  w20, [x9, #0x120]    //   and the phone's league follows
ret
1: ldr w20, [x9, #0x120]  // else as develified
ret
```

Words: `f940010a b400010a b941a94b 5100056a 7100095f 54000088 2a0b03f4 b9012134 d65f03c0 b9412134 d65f03c0`.
Develified words there: `90ff7600 9122cc00 97ec6ce7 2a1f03f5 bd4ede80 bd4ede61 1e212000 54ffb580 d0ff7740 9124a000 97ec6cdf`.

- x8 is kept: the caller reads it again at 0xf76e20. x10 and x11 are
  written before any read on every path after the call. 0xf76bf8 saved
  x30 on entry (0xf76bfc).
- **Cave choice:** the free end of 0x1583704..0x15846a8
  (`tables/lib-code-caves.csv`, requires nothing). The benchmark cave has
  no 44-byte gap left. `rr3_patch_sites.py check`: no overlaps.
- **Effect:**
  - the host's invite and the friend's CONFIRM offer the cars of
    `omp+0x1a8`, the league CC served at the last 10536 sync (or the
    card's last tap);
  - Race Now is unchanged: v1 already set the same value;
  - with CC's invite league switch, the friend's next 10536 sync brings
    the host's league.

## v3 (`omp-league@v3`): the invite popup forces a schedule sync

Tom, 2026-11-25 (#1109): in b62. Research:
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) section 7.

**Why:** the OMP invite handler 0xf790ac shows the CONFIRM popup for an
`rr3://MultiplayerInvite` link. It's reached from the deep link 0x14c2e20
and from 0xf78f60. Nothing on the friend's path (0xf790ac → Confirm
0xf79e38 → 0xf7a194 → 0xf76bf8) syncs the schedule, so car select used the
car lists and field 32 of the phone's last 10536: from game start, or the
OMP card's 1200 s timer while the card is shown. A room's car group or
the host's league (CC's invite switch) only arrived after a restart.

v3 = v2 plus:

| Address | v2 (= develified) | v3 | What |
|---|---|---|---|
| 0xf790e8 | `90007fa8` `adrp x8, 0x1f6d000` | `942f5b98` `bl 0x1b4ff48` | the invite handler calls the cave on entry |
| 0x1b4ff48..0x1b4ff6c | develified (9 zero words of padding) | the cave below | `tools/asm/rr3_omp_league.s`, section `.prr_sync` |

The cave (`sync_on_invite`, 0x1b4ff48):

```
stp  x29, x30, [sp, #-16]!
adrp x8, 0x1f6d000
ldr  x8, [x8, #0xac0]    // GOT 0x1f6dac0: &the OMP schedule object
ldr  x0, [x8]            // sched
mov  w1, #1              // force: send at once, even with a request in flight
bl   0xf753d4            // OnlineMultiplayerSchedule::SyncData(sched, force)
ldp  x29, x30, [sp], #16
adrp x8, 0x1f6d000       // the moved instruction
ret
```

Words: `a9bf7bfd d00020e8 f9456108 f9400100 52800021 97d0951e a8c17bfd d00020e8 d65f03c0`.
Develified words there: nine `00000000`.

- **Same call as the debug menu's OMP › Force Schedule Sync** (0xe4e5b0:
  `adrp`, `ldr [#0xac0]`, `mov w1, #1`, `ldr x0, [x8]`, `b 0xf753d4`).
- **Registers at 0xf790e8:** the handler has saved x19..x30 and d8
  (0xf790ac..0xf790c4), moved its arguments x0..x2 to x21 / x19 / x20
  (0xf790d8..0xf790e0) and stored the stack guard (0xf790e4). Up to its
  first call (0xf79100, `blr` to a getter that takes only x0, called with
  any x1 elsewhere, e.g. 0x995e18) it reads only x8, which the cave sets
  to 0x1f6d000 as the moved `adrp` did. SyncData keeps x19..x23 and x29;
  x24..x28 are not set yet (x27 = TPIDR is read again later; x28 is set at
  0xf790f0). x30 is overwritten by the `bl`; the handler saved its own on
  entry.
- **Stack:** 16-aligned at 0xf790e8 (0x70 + 0x230); the cave pushes 16
  bytes and pops them.
- **No null check:** the schedule object is created once in game init
  (0x10ac98c..0x10ac99c) before the main menu can dispatch a deep link,
  and 0xe4e5b0 doesn't check either.
- **Cave choice:** the free end of the zero padding 0x1b4ff08..0x1b4ff80
  after `rr3_wtt.py` wtt-v1 (`tables/lib-code-caves.csv`, requires
  nothing; 56 bytes free before, 20 after). `rr3_patch_sites.py check`:
  no overlaps.
- **Effect:** one extra 10536 per invite link opened. The reply (a room's
  car group, field 32's league) is applied when it lands; there is no
  wait, so it must arrive before CONFIRM. MP's car check (v0.39) refuses a
  wrong car with 47 when it doesn't.
- **Risk:** a `PRR_` group the phone doesn't have makes the reply invalid
  or crashes the card (#383 test 3): CC must serve only groups the phone
  has.

## What reads the league afterwards
- Race Now's car list 0xf746ec (0x14ca448, `mp+0x120`): field 4 / 5 / 6
  for league 1 / 2 / 3. CC sends the player's group in all three.
- MemberStatus 10548 (0x14ca204) sends it to CC.
- Car select / pit lane / race start screens (0x1493250, 0x14956dc,
  0x1498a80, 0x1498e34, 0x1498f04, 0xed0e5c, 0xf20a64) take track and
  laps from 0xf74168 with `mp+0x120`. After v1 the track is the same for
  every league, and the laps come from the league's lap word. CC v6.35+
  fills all three lap words with the race's laps.
- The StartMatch reply then sets `mp+0x120` for the payout (CC v6.33).

## Test
`python3 tools/tests/rr3_omp_league_test.py` (needs unicorn).
- It runs 0x14ca1d0..0x14ca1d8 in an emulator with field 32 = 1, 2, 3, 0,
  4, -1 and with no schedule object, and the rotation word.
- v2: it runs 0xf76e18 with field 32 = 1, 2, 3 (w20 and `mp+0x120` follow,
  from an old 0 or 3) and 0, 4, -1 or no object (as develified).
- v3: it runs 0xf790e8 and the cave with a stub at SyncData: one call,
  x0 = the schedule object, w1 = 1, sp 16-aligned; back at 0xf790ec with
  x8 = 0x1f6d000, x19..x29, sp and the frame unchanged. Develified and v2:
  no call.
- It checks the changed bytes, `--version 2`, `--version 1`, v1 → v2,
  v1 → v3, v2 → v3 and `--restore`, and the cave words against the asm.

## Untested
Everything in game (#259).
