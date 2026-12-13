# OMP car contact, switched on by the server (details)

Summary: [../omp-contact.md](../omp-contact.md). Issue #471. Research:
[`analysis/omp-contact.md`](../../analysis/omp-contact.md) (steps 1-4) and
`analysis/online-multiplayer.md` ("Remote cars never collide",
"Follow-up", "Server switch for contact"). Tool:
`tools/rr3_omp_contact.py` v3 (`omp-contact@v3`, #1524; `--version 2`
writes v2, `--version 1` v1), code `tools/asm/rr3_omp_contact.s` (v3; v1's
is in git history), check `tools/tests/rr3_omp_contact_test.py`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Develified `libRealRacing3.so` (RR3 14.0.1, arm64, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Addresses are file offsets (= VMA in
`.text`).

## Why opponents are ghosted

- **The OMP race mode is `P2PMultiplayerMode`** (constructor 0x1000ec0).
  It creates `RuleSet_P2P_AntiGriefing` (default mode `+0x50` = 6).
- Every frame, the rule set's tick 0xb2bdfc goes through the remote
  players' cars and calls `SetCollisionMode` 0xc280e4 on each one:
  - mode **4** (0xb2c048) when the slot is lagging (connection state 1),
    when the car is in the rule set's ghost map (players who left,
    penalties), or with `enable_opp_penalty_ghost`;
  - else the rule set's mode `[x19+0x50]` = **6** (0xb2c050).
- Modes 3-7 clear `+0x6da`, and the car-pair loop (0xb157e0) and pair
  check (0x1595e98) skip such a car: no contact.
- The same mode sets how the car is drawn (0x159bea4 →
  `[[car+0x278]]+0x5318`): 6 = faded by the distance to your car, 4 = 0.5,
  0 = 1.0 (inferred, step 3).
- A connected opponent is **not** network-controlled (`+0x6cc` = 0; only
  empty slots and disconnected players are), so v1's changes, which were
  all about network-controlled cars, never applied (step 2).
- The car-to-car impulse 0x15974ac scales the hit by
  `car_collision_force_percentage / 100` (`omp+0x3d0`, getter 0xf7f978)
  when the game mode (`[[GOT 0x1f6d5d8]]+0x10c78`) is 0x18 (OMP) and either
  car has `+0x690` set (and `[[x23]+0x54d0]` is 0).

## The switch

StartMatch 10626 reply field 6 (u32): the reply record R+0x2c, copied by
0xf7af54 (from the callback 0xf7acd4) with fields 3-6 in one 16-byte copy
to `omp+0x41c` (`omp = [[GOT 0x1f6dac0]]`). No reader of `omp+0x41c` was
found in develified. Each StartMatch reply overwrites it; it is not
cleared after the race, which is why the patch also checks the game mode (the force cave is only
reached in OMP mode).
`rr3_cc_server.py` sends 0 there unless contact is on.

**Bits (v3, 2026-12-09, #1524):** bit 0 = contact (this patch), bit 1 =
slipstream (`omp-slipstream@v1`), bit 2 = session run
(`omp-session@v1`, [../omp-session.md](../omp-session.md)). v2 tests the
whole word (`cbz` / `cbnz`), so any set bit turns contact on; v3 tests
bit 0 only (`tbz` / `tbnz w8, #0`), so a contact-off session run (field
6 = 4) stays ghosted.

## Changed bytes (v3; v2 the same but two cave words)

| Address | Develified | v2 | Effect |
|---|---|---|---|
| 0xb2c050 | `61 52 40 b9` ldr w1, [x19, #0x50] | `ec 03 13 14` b 0xfed000 | anti-griefing mode → cave `cave_mode` |
| 0x1597624 | `68 42 5a 39` ldrb w8, [x19, #0x690] | `88 56 e9 17` b 0xfed044 | force scale → cave `cave_force` |
| 0xfed000..0xfed074 | dead benchmark table filler | 29 words | the cave below |

v3 differs from v2 in two cave words only:

| Address | v2 | v3 |
|---|---|---|
| 0xfed038 (`cave_mode` word 14) | `48 00 00 34` cbz w8, +8 | `48 00 00 36` tbz w8, #0, +8 |
| 0xfed068 (`cave_force` word 26) | `48 00 00 35` cbnz w8, +8 | `48 00 00 37` tbnz w8, #0, +8 |

0xb15808, 0xb15828, 0xb15844 and 0x1595ee4 keep their develified bytes
(v1 changed them; patching a v1 library to v2 puts them back). The words
0xfed074..0xfed080 keep their develified bytes too. The instructions after
0x1597624 (0x1597628..0x1597630) no longer run.

## Cave (0xfed000..0xfed080)

Part of the dead function 0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`,
requires nothing). #639 uses 0xfed080 onwards (agreed 2026-11-13).

`cave_mode` (0xfed000, 17 words; x19 = the rule set, x21 = the car; w1 =
the mode for `SetCollisionMode`; uses x8/x9, free here, step 4):

```
ldr w1,[x19,#0x50]                       (as develified: 6)
[[GOT 0x1f6d5d8]]+0x10c78 != 0x18  -> back   (not OMP)
[[GOT 0x1f6dac0]] == 0             -> back
[omp+0x41c] bit 0 clear            -> back   (server: ghosted; v2: whole word == 0)
mov w1, wzr                              (contact on: mode 0)
back: b 0xb2c054                         (mov x0, x21; bl SetCollisionMode)
```

0xb2c050 is reached only on the "normal" path, so lagging players, cars
in the ghost map and penalty ghosts keep mode 4 (Tom, 2026-11-16). It runs
every frame, so a later race with the switch off goes back to 6.

Mode 0 sets `+0x6da` = 1: the pair loop and pair check then run as for two
local cars, and 0x159bea4 gives opacity 1.0 (drawn solid). Other effects
of mode 0 on an opponent: [analysis/omp-contact.md](../../analysis/omp-contact.md)
step 4 (the only one found: a car snapped by a far network sample is solid
again on the next frame instead of ghosting for a moment).

`cave_force` (0xfed044, 12 words; x19 / x20 = the two cars; uses x8,
reloaded after both exits):

```
[x19+0x690] != 0 or [x20+0x690] != 0      -> b 0x1597634  (scale, as develified)
omp != 0 and [omp+0x41c] bit 0 set        -> b 0x1597634  (new: contact race, 45%; v2: != 0)
else                                      -> b 0x1597664  (full force)
```

## Checked (emulator, `tools/tests/rr3_omp_contact_test.py`)

- Collision mode from 0xb2c050, 32 cases (OMP mode or not × omp set or
  NULL × field 6 = 0..7): develified and v1 give 6; v2 gives 0 in OMP with
  omp set and any field 6 bit; v3 only with bit 0. x19/x21 unchanged at
  0xb2c054.
- Force scale, 256 cases (each car's `+0x690` and `+0x6cc` × omp set ×
  field 6 = 0..7): v2 scales with `+0x690` or any field 6 bit, v3 with
  `+0x690` or bit 0; `+0x6cc` no longer matters.
- Pair loop and pair check: v2 and v3 behave as develified; v1 as before.
- v3 changes only 0xb2c050, 0x1597624 and 0xfed000..0xfed080; v3 and v2
  differ only in cave words 14 and 26; a v2 library patched to v3 equals
  develified patched to v3; a v1 library patched to v2 equals develified
  patched to v2; `--version 2` / `1` write v2 / v1; the v3 cave words match
  the assembly source; `--restore` gives develified back byte for byte from
  v1, v2 or v3.

## Not known / untested

- In game: v2 and v3 not tested. How contact feels with relay latency (one-sided
  hits, snap-back) is only inferred (#471, "How it will feel").
- `[[car+0x278]]+0x5318` being the shader's `car_alpha` is inferred.
- 0xb1c3f0 calls 0xc2bf0c for mode-0 cars when `[game+0x10ba9]` is set
  (as for local cars); not traced further.
- A reader of `omp+0x41c` that gets `omp` from far away is not ruled out.
- The byte 0x1f9fae0 (skips creating the rule set) is assumed 0 in play.
- How the pair loop behaves with many solid opponents (up to 43 cars).

## v1 (`omp-contact@v1`, b57, kept for the record)

v1 changed the pair loop and pair check for network-controlled cars and
scaled hits when a car was network-controlled. Tested 2026-11-15 (two
phones, CC sending field 6 = 1): no collisions, opponents still
see-through, because connected opponents are not network-controlled and
the anti-griefing rule set keeps them at mode 6.

### Changed bytes (v1)

| Address | Develified | v1 | Effect |
|---|---|---|---|
| 0xb15808 | `2a ff ff 35` cbnz w10, 0xb157ec | `1f 20 03 d5` nop | car A may be a network car |
| 0xb15828 | `09 01 00 34` cbz w9, 0xb15848 | `08 00 00 14` b 0xb15848 | car B may be a network car |
| 0xb15844 | `49 ff ff 35` cbnz w9, 0xb1582c | `1f 20 03 d5` nop | same, for the next car B |
| 0x1595ee4 | `88 32 5b 39` ldrb w8, [x20, #0x6cc] | `47 5c e9 17` b 0xfed000 | pair check → cave `pair_check` |
| 0x1597624 | `68 42 5a 39` ldrb w8, [x19, #0x690] | `8d 56 e9 17` b 0xfed058 | force scale → cave `force_scale` |
| 0xfed000..0xfed080 | dead benchmark table filler | 32 words | the cave below |

The pair loop still checks `+0x6da` (the car's collision mode allows
contact) and the distance (0x5db on each axis). The instructions after the
two hooked words (0x1595ee8..0x1595ef0, 0x1597628..0x1597630) are left as
they are and no longer run.

### v1 cave (0xfed000..0xfed080)

Part of the dead function 0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`,
requires nothing). #639 uses 0xfed080 onwards (agreed 2026-11-13).

`pair_check` (0xfed000, 22 words; x20 = car A, x19 = car B; uses only
w8/w9, which the code after both exits reloads):

```
ldrb w8,[x20,#0x6cc]; ldrb w9,[x19,#0x6cc]
both 0            -> b 0x1595f0c   (go on, as develified)
both 1            -> b 0x1595ef4   (skip, as develified)
one network car:
  [[GOT 0x1f6d5d8]]+0x10c78 != 0x18     -> skip   (not OMP)
  [[GOT 0x1f6dac0]] == 0                -> skip
  [omp+0x41c] == 0                      -> skip   (server: ghosted)
  else                                  -> b 0x1595f0c
```

`force_scale` (0xfed058, 10 words; x19 / x20 = the two cars; uses w8):
scale (b 0x1597634) when either car has `+0x690` or `+0x6cc` set, else
b 0x1597664. 0x1597624 is reached only in OMP mode (0x1597618..0x1597620).

