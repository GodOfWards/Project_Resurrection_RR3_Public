# Car PR formula (research, 2026-11-13, issue #719)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Develified lib, static analysis (capstone / llvm-objdump). Asked from #705:
the stock PR of every car, to balance OMP car groups.

## Answer

Stock PR is stored in the car file: it is the **min PR** float that
`CarDesc::load` (0xc64584) stores at `desc+0x64c`; max PR is at `+0x650`.
The PR function 0xca4400 / 0xca44d4 returns
`max(min + f × (max − min), 0.1) + 0.01`, and the upgrade progress `f`
(CarPerformance vtable slot 0x80) is 0 without upgrades for both
performance types (`desc+0x70`: 1 Legacy, 465 cars; 2 Power2, 75 cars).

The earlier note in [online-multiplayer.md](online-multiplayer.md)
("Stock cars in OMP …") called `+0x64c` / `+0x650` "min/max PR of the
record"; they are fields of the car **description** returned by 0xc5c558,
not of the performance record.

## Path

- 0xca4400: `0x1311b30(global record GOT 0x1f6db58, car+0x190)`, then
  `desc = 0xc5c558(mgr, car+0x40)`, then
  `f = 0xca79a8(0x80, 1, desc, 0x9ef050)`.
- 0xca79a8 switches on `desc+0x70`: 2 → stack object with vtable
  0x1ecb990 (Power2CarPerformance), 1 → vtable 0x1ecb050
  (LegacyCarPerformance), both built by 0x12f4a68; calls 0x9ef050 (copies
  the global record in through vslots 0xf0 and 0xd0) and then vslot 0x80.
- Legacy vslot 0x80 = 0x12fc6e0 → 0x1555150 (Character/Upgrade weighted
  fraction; 0 levels → 0).
- Power2 vslot 0x80 = 0x130aac8 → `0.01 × (a·w10 + b·w14 + c·w15)` with
  0x1315988, 0x12ffed8, 0x1300964 (fitted / total; nothing fitted → 0).
- Loader read order around the PR floats: see
  [docs/details/car-pr-details.md](../docs/details/car-pr-details.md) §3.

## Data

`tables/car-pr.csv` (540 cars, `tools/rr3_car_pr.py` v1). Stock PR ranges
0.1 to 130.31 (F1 cars 115–116, max ~136). #705 muscle cars: 119 Camaro SS
3.4, 122 Cobra GT500 3.4, 123 Charger R/T 1.9, 124 Challenger R/T 0.2.

## Open

- In-game check of showroom PRs (asked in #719).
- Showroom rounding (likely two decimals after the +0.01).
- Not traced: the `w10/w14/w15` weights and the Legacy weights; not needed
  for stock PR.
