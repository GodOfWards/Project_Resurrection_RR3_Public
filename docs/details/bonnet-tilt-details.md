# Horizon Tilt in the bonnet camera: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../bonnet-tilt.md](../bonnet-tilt.md). Issue: public repo #2.
Research: [`analysis/camera.md`](../../analysis/camera.md), Horizon Tilt
section. Lib addresses are develified (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Static reading was done on the b57 arm64
lib: none of the code below is in `tables/lib-patch-sites.csv`, so it is the
same bytes. The per-view check was also run in unicorn.

## 1. Symptom

With tilt steering and the Horizon Tilt setting on, the cockpit (IN_CAR),
chase (BEHIND) and bumper views roll the picture by the device's tilt. BONNET
and BONNET_HIGH do not. Tilt steering means the device is tilted in every
corner, so in the bonnet view the horizon leans as much as you steer.
Reported as "bumper camera" in issue #2. In game, the reporter confirmed it
is the bonnet camera.

## 2. The path in the lib

| Address | What |
|---|---|
| `global+0x131` | Horizon Tilt setting (menu toggle 0xd9f7cc; save key `horizonTiltOn`, settings+0x11, 0x12f125c) |
| 0xb18638 `(global, raceCam)` | Per frame: is the roll on? Stores the answer at `[global+0x128]+0x30`. Called from 0xb1665c, 0xb16c1c and 0xb1e2a0 |
| 0x1347148 `(cam, view)` | The only view-dependent input of 0xb18638 (its only caller) |
| 0x133c8e4 | If the flag and `cam+0x68e` are set: `cam+0x690` = tilt angle (`[obj+0x28]` × 360 / 2²⁴ degrees), else 0 |
| renderer vtable +0x498 | Rolls the picture by `cam+0x690` (read at 0x133ad94, 0x133b158, 0x1344ac8, ...) |

0xb18638 combines the setting, the control method (not 5, 6 or 7), a few
state bytes and `0x1347148(cam, view)`. Only the last one depends on the
view. The angle comes only from the device, never from the car's speed, yaw
or slip. So the roll doesn't depend on how fast you go, whether the car
drifts, or the track's banking.

## 3. The per-view check and the car data

0x1347148 takes the car appearance record
`[[[[cam+0x6a0]+0x278]]+0x4938]+0x670` (`CarAppearance+0x4938` is the
CarDesc; `CarDesc+0x670` is linked by 0xc60e84 to the record whose id
matches `CarDesc+0x13c`) and switches on the view:

| View | Returns |
|---|---|
| BEHIND, IN_CAR, REAR (and views < 3) | 1 |
| BONNET (3) | flags bit 5 |
| BUMPER (4) | flags bit 0 |
| BONNET_HIGH (5) | flags bit 7 |
| BUMPER_HIGH (6) | flags bit 3 |
| TV and other views | 0, or 1 by mask 0x047fedaa |
| no record | mask 0x047fedaa (BUMPER 1, BUMPER_HIGH 1, BONNET 0, BONNET_HIGH 0) |

`flags` is the u32 at record +0x190. It comes straight from the file: the
loader is 0xc59310 (`carappearances.appearances.nct`, records of 0x1a8
bytes) and the record parser 0xc5dbb8 (version 23 only, "Unsupported car
appearance version") stores it at 0xc5e25c.

The even bits say whether a view is available for the car: next-view
0x134091c and the correction 0x133b3ac (high bonnet/bumper preference at
`global+0x11d15`/`+0x11d16`). Together:

| Bit | Meaning | Cars with it set (EA, 2026-12-14) |
|---|---|---|
| 0 | BUMPER available | 540 |
| 1 | BUMPER horizon tilt | 540 |
| 2 | BUMPER_HIGH available | 540 |
| 3 | BUMPER_HIGH horizon tilt | 540 |
| 4 | BONNET available | 477 |
| 5 | BONNET horizon tilt | **0** |
| 6 | BONNET_HIGH available | 540 |
| 7 | BONNET_HIGH horizon tilt | **0** |

EA's file has only two values, 0x5f (477 cars) and 0x4f (63 cars). So the
bonnet views never roll, because of the data.

Side note: for BUMPER, 0x1347148 reads bit 0 (available) instead of bit 1
(tilt), unlike the other three views. Every car has both bits set, so it
changes nothing today and the tool leaves the code alone.

## 4. The file and the change

`carappearances.appearances.nct` (EA, md5
`56376a5cc8ed91d530420cbdd3742d1d`, 162,235 bytes) is RC4 (`rr3_nct.py`),
then:

```
u32 version (23)   u32 count
count x { u32 id; str name; 10 u32; 2 u8; 9 u32; str; u32 n; n str;
          u32; u32; u32 b; b ? 8 u32; 4 str; u32; 3 u8; f32; 3 u8; f32;
          u32; u32; u32 flags; 4 u32 }
str = u32 length + bytes
```

The reader in `rr3_bonnet_tilt.py` reads EA's file to its last byte
(540 records). `patch` ORs 0xa0 into each `flags`: one byte per record, 540
in total. The output (md5 `397bd1657710392e80185b4911123de1`) is the file
tested in game. `--restore` clears the two bits and gives EA's md5 back. The
tool refuses: another version, bytes left over, a truncated file, flags with
bits above 7, and a file where some cars have the bonnet bits and others
don't.

## 5. Tests

`tools/tests/rr3_bonnet_tilt_test.py`:
- a made-up v23 file (runs without game files): only the flag bytes change,
  `--restore` round trip, decrypted in and out, every refusal above;
- EA's file and lib (`game/develified-libRealRacing3.so.gz`,
  `game/vehicles/data/carappearances.appearances.nct`): 540 cars, only 0x5f
  and 0x4f, 540 bytes changed, still encrypted, `--restore` gives EA's file
  back;
- the lib's 0x1347148 run in unicorn on every car's flags: before the patch
  BONNET and BONNET_HIGH 0, BUMPER and BUMPER_HIGH 1; after it all four 1.

In game, 2026-12-14 (Galaxy Tab S6 Lite, Android 13, PRR b57, tilt steering,
Horizon Tilt on, Brands Hatch, screenshots over adb):
- EA's file: the bonnet view stays level with the screen while the cockpit
  and chase views roll at the same device tilt;
- patched file, after a restart: the bonnet view rolls with the device like
  the others. The game kept the file through its start-up update check (md5
  unchanged).

Not yet checked: BONNET_HIGH, more cars and tracks, a server asset update.
