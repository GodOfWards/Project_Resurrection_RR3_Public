# OMP "NASCAR mode": slipstream, rolling start, collisions (research, 2026-11-30)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tom, 2026-11-23: NASCAR mode in OMP = **slipstream on, collisions on,
rolling start**, for the NASCAR league only (League C), live 2026-12-07.
Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`). Nothing here is
tested in game. "Inferred" marks a reading not traced to the end.

## Summary

| Part | How the game does it | No-build route | Lib route |
|---|---|---|---|
| Collisions | `omp-contact@v2` (#471, #807), StartMatch field 6 | already live for b58+ (CC `--omp-contact-build 58`, `"contact": true`) | done |
| Slipstream | every game mode answers "is slipstream on?" (vtable slot `+0x68`), asked **every frame**; OMP's answer is `onlinemp.dat` `enable_slipstreaming` (0 in our file) | `enable_slipstreaming` 1 in our `onlinemp.dat`: **all OMP races, all leagues** (not wanted) | OMP's answer also reads a bit of StartMatch field 6: **per match**, 3 instructions + a short cave |
| Rolling start | `RuleSet_RollingStartIntro`, added only by the career event behaviour `RollingStart` (`CustomDesignData::CustomBehaviour_AddRollingStart`); OMP never applies event behaviours | none | large: build the rule set in the OMP mode and keep the phones' starts in step; needs its own research |

## 1. Slipstream

- **Setting:** the `onlinemp.dat` loader (`0xf735d8`, key
  `enable_slipstreaming`) stores the value as a byte at `omp+0x3df`
  (`0xf737f0`; `omp = [[GOT 0x1f6dac0]]`, the same object whose `+0x3d4`
  is `corner_cutting_penalty` and `+0x41c` is StartMatch field 6).
- **Its only reader** is `0x1005e84`:
  `adrp x8; ldr x8,[x8,#0xac0]; ldr x8,[x8]; ldrb w0,[x8,#0x3df]; ret`.
  It is vtable slot `+0x68` of `P2PMultiplayerMode` (vtable addr point
  `0x1ea5818`) and of its LAN, LANCamera and RaceMetrics variants.
- **The same slot in other modes:** the base (`0xf17050`, StandardRace,
  Cup, H2H and most modes) returns the debug setting
  `TWEAKABLE_CAR_SLIPSTREAMING_ALL_MODES` (`+0x6e68`); `NASCARMode`
  (`0x10000f8`) returns `TWEAKABLE_NASCAR_SLIPSTREAMING_ENABLED`
  (`+0x130f0`). So the slot is "is slipstream on in this mode".
- **Asked every frame:** `GameModeHelper` (`0xf1c450`) calls the slot for
  the car physics (`0x15936b4`, which then loads the slipstream
  parameters, `0xc4dd24`) and for the slipstream code around `0xc4e188`
  .. `0xc4edf4`, `0xf61108`, `0x13456dc`. A value that changes per match
  after StartMatch is therefore picked up (inferred: nothing caches it at
  race start).
- **Parameters:** `0xc4dd24` loads the slipstream numbers from
  `TWEAKABLE_CAR_SLIPSTREAMING_*` (`+0x6ee0` ..) when the mode type
  (`[[GOT 0x1f6d5d8]] + 0x10c78`, the same field `omp-contact@v2` tests;
  `mov w9,#0xc78; movk w9,#0x1,lsl #16`) is 24, OMP, and from
  `TWEAKABLE_NASCAR_SLIPSTREAMING_*` (`+0x13168` ..) in every other mode.
  So OMP gets the normal car slipstream numbers, not NASCAR's (static
  reading; how strong it feels is checked in game, e.g. with the debug
  render `TWEAKABLE_NASCAR_SLIPSTREAMING_DEBUG_RENDER_EFFECT_VALUES`,
  "SLIPSTREAMING EFFECT: %d%%").

### Per-league switch (lib design)

StartMatch field 6 (`omp+0x41c`) is set per match by CC (v6.04) and today
means contact. Proposal: **bit 1 = slipstream**, bit 0 = contact.

- Done as `rr3_omp_slipstream.py` v1 (#1256): `0x1005e90` becomes
  `b 0xfee430`, and the cave answers `enable_slipstreaming` OR bit 1 of
  field 6 (5 words).
  The cave is the free part of the dead benchmark filler
  `0xfedf4c..0xfeeb98` (`rr3_patch_sites.py caves`); `check`: no overlaps.
- **Compatibility with `omp-contact@v2`:** v2 turns contact on for any
  field 6 ≠ 0. So CC must never send bit 1 without bit 0. NASCAR rooms
  want both, so CC sends 3 there: a v2 phone gets contact and ignores
  bit 1; a phone with the new patch gets both. CC gates bit 1 on a new
  `--omp-slipstream-build` (the first build with the patch), like
  `--omp-contact-build`, and turns it on per room with an event key like
  `slipstream_groups` (the `contact_groups` rule, v6.17).
- A room with one phone below the build: field 6 without bit 1 (or 0
  when contact is off too), as for contact.

## 2. Rolling start

- Career events turn it on with their option string
  (`RollingStart;WarmUpTopSpeed:%.3f;...`, `FrontCarStartNodeOffset`,
  `NodesBetweenCars`; tweakables `TWEAKABLE_ROLLING_START_*`).
  `CustomDesignData::CustomBehaviour_AddRollingStart(GameMode*,
  CareerEvent const*)` adds a `RuleSet_RollingStartIntro` (vtable addr
  point `0x1e970b8`, built in `0xf0906c` / `0xf09f8c` / `0xf0a048`, the
  behaviour's lambdas). `NASCARMode` checks the behaviour by name
  (`0xffffb0`, `HasBehaviour("RollingStart")`, `0xf031a0`).
- **OMP doesn't use it:** none of the 20 callers of `0xf031a0` is in the
  `P2PMultiplayerMode` code; the OMP race takes no career event, so no
  event behaviour reaches it. Today's OMP start is a standing start after
  the network countdown.
- **What a lib route needs** (not designed): create a
  `RuleSet_RollingStartIntro` in the OMP mode with the warm-up numbers,
  place the grid on the warm-up nodes, and make every phone release the
  cars at the same moment (each phone drives only its own car; remote
  cars are network positions). The start timing between phones is the
  main risk. This is a research task of its own (trace the rule set's
  update and release, and the OMP countdown).

## 3. Collisions

Done by `omp-contact@v2` (b58+) and CC v6.04/v6.17. NASCAR's own collision
rules (`RuleSet_CollisionResponse`, built only by `NASCARMode`, #838) are
not used in OMP and not needed for contact.

## Open questions

1. ~~Is mode type 24 the online mode?~~ Yes: `0xc4dd24` reads
   `game+0x10c78` (the earlier `+0x11c78` was a misreading), so OMP uses
   the normal car slipstream numbers. How it feels: in-game check.
2. Does any caller cache the slipstream answer at race start? (Static
   reading says no; the in-game test with the patch settles it.)
3. Rolling start: trace `RuleSet_RollingStartIntro` (update, release) and
   the OMP start countdown before any design.
