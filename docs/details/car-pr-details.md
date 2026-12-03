# Car PR (details)

Summary: [../car-pr.md](../car-pr.md). Research notes:
[../../analysis/car-pr.md](../../analysis/car-pr.md). Issue #719.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Everything here is from the develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, addresses are virtual addresses) and
the car files in `game/vehicles/data/` (format 0x47, 540 cars). Nothing in
the lib or the game data is changed.

## 1. The PR function

`0xca4400` (and its twin `0xca44d4`, which also returns the performance
object) gives a car's PR:

1. `0x1311b30` fills a global performance record (GOT `0x1f6db58`) from the
   car's state (`car+0x190`: its upgrade set and tuning).
2. `0xc5c558` looks up the car description by id (`car+0x40`).
3. `0xca79a8(slot 0x80, desc, 0x9ef050)` builds a CarPerformance object on
   the stack for the description's performance type `desc+0x70`
   (1 = Legacy, vtable `0x1ecb050`; 2 = Power2, vtable `0x1ecb990`), copies
   the record into it (`0x9ef050`) and calls its virtual at slot `0x80`:
   the upgrade progress `f`.
4. The PR:

```
ca447c  ldr  s0, [x0, #0x64c]     ; min PR
ca4480  ldr  s1, [x0, #0x650]     ; max PR
ca4490  fsub s1, s1, s0           ; range
ca4494  fmul s2, s8, s1           ; f × range
ca4498  fadd s0, s0, s2           ; min + f × range
ca44b0  fmax s0, s0, #0.1         ; (0x3dcccccd)
ca44bc  fcsel s0, s0, 0, hi       ; 0 if range <= 0
ca44c8  +0.01 if > 0              ; (0x3c23d70a)
```

## 2. Upgrade progress `f`

- **Legacy** (`0x12fc6e0` → `0x1555150(upgrade manager, set at +0x350, +0x550)`):
  for each upgrade area, `num += weight × level + k × weight × level/stages`,
  `den += weight × stages + k × weight` (`k` = manager `+0x104`,
  `weight` = area `+0x38`); `f = clamp(num / den, 0, 1)`. All levels 0 →
  `f = 0`.
- **Power2** (`0x130aac8`): `f = 0.01 × (a × w10 + b × w14 + c × w15)`, the
  `w` from virtual slot `0x90` with 10, 14, 15; `a = 0x1315988(+0x178)`
  (fitted stages / stages, same shape as Legacy), `b = 0x12ffed8(+0x10)`
  (fitted parts bitset count / parts), `c = 0x1300964(+0xa8)` (sum of four
  fitted counts / parts). Nothing fitted → `a = b = c = 0` → `f = 0`.

So for a stock car the function returns `max(min PR, 0.1) + 0.01`.

## 3. Where min and max PR are in the car file

`CarDesc::load` (`0xc64584`) reads the file in order with
`0x1375b70(reader, dst, n)` and strings with `0x137590c` (u32 length +
bytes). Start of the file:

| Offset | Field | desc |
|---|---|---|
| 0 | u32 format = 0x47 | |
| 4 | u32 car id | +0x0 |
| 8 | string year, string make, string model | |
| | u32 | +0x50 |
| | string class ("Prod", "Supercar", "Race") | +0x58 |
| | u32 performance type (1 Legacy, 2 Power2) | +0x70 |

Later, after five flag u32s (`+0x328..+0x32c`), come five strings: the
`CAR_MANUFACTURER_*` key, the `CAR_NAME_*` key and three more (the last at
`+0x690`). Right after them:

| Field | desc | Loader |
|---|---|---|
| f32 min PR | +0x64c | `c65cf4 str s0, [x20, #0x64c]` |
| f32 max PR | +0x650 | `c65d10 str s0, [x20, #0x650]` |
| 7 × u32 | +0x654, +0x658, +0x325, +0x326, +0x380, +0x381, +0x324 | |
| 2 strings | +0x90, +0xa8 | |
| 30 × u32 / f32 | +0x5f8 … +0x648 | |
| 2 strings | | end of file |

`rr3_car_pr.py` finds the `CAR_MANUFACTURER_` string, skips the five
strings, reads the two floats and then checks that the rest of the file
is exactly the fields in the table above. All 540 files pass.

Example, car 122 (1967 Shelby Cobra GT500, decrypted): min PR at file
offset `0x2c7` = `9a 99 59 40` = 3.4, max PR at `0x2cb` = `00 00 98 41` = 19.0.

## 4. Tool and test

- `tools/rr3_car_pr.py` v1: `table` writes `tables/car-pr.csv`, `show ID…`
  prints cars. Decrypts with `rr3_nct.py` (key from the lib).
- `tools/tests/rr3_car_pr_test.py`: the lib still has the loader and PR
  instructions above, every file passes the layout check, 465 Legacy and
  75 Power2, the four #705 muscle cars, `lib_pr()` against `0xca4400`, and
  the table matches the committed one.

## 5. Not checked yet

- Showroom PRs in game (Tom, #719): 119, 122, 123, 124, 38, 44, 382.
- The showroom's rounding (the +0.01 suggests the value is cut, not
  rounded, to two decimals; not traced).
- That every screen uses this function. The stock record builder
  `0x13116d0` (empty upgrade set) gives the same `f = 0`.
