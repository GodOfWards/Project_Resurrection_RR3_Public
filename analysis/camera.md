# Race camera tweaks (CamTweaks) in develified libRealRacing3.so

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts. Based on the latest develified.apk
from the Project Resurrection Discord, one APK for every GPU (develified md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Addresses are virtual.

Goal: custom camera FOV and position for the player views (cockpit, bonnet,
bumper, chase) beyond the in-game presets. Research only, no patch yet.
Issue: [#120](https://github.com/GodOfWards/Project-Resurrection-RR3/issues/120). Sub-issues: #121 (HUD drift at low FOV), #122
(Camera window: no typing, save stub), #123 (unused views), #124 (player
tool, design).

## What the ImGui Camera window shows (in game)

Screenshots: `analysis/images/Screenshot_20261020_2057*` to `_2101*`
(Laguna Seca, BMW M4 GT3, car id 483, `CAM_VIEW_IN_CAR`). The window
appears during a race; it reads the race camera, which only exists in a race.

- **Followed Player Race Cam**: view dropdown (all `CAM_VIEW_*`), live
  Speed, FOV-Y (60.000) and Tweak Pos (0.000, 62.357849, 70.271484).
- **Directed TV Camera**: TV/replay camera, own JSON load/save
  ("0 cameras loaded"). Not part of this work.
- **Cam Tweaks**: `Save Cam Tweaks` button, then
  - **Per View** (for the current view): Start Speed 0 km/h, End Speed
    214 km/h, Zoom Start Offset 0.000, Zoom End Offset 1.500, Start FOV-Y
    60.000, End FOV-Y 66.000.
  - **Per Car** (current car and view): Position 0.000 / 62.358 / 70.271,
    Rotation Pitch -0.001, Yaw 0.000, Roll 0.000 (each with -/+ buttons).
- Value fields don't bring up the keyboard on the phone, so values can't be
  typed. The -/+ buttons were not tried yet.
- Pressing Save Cam Tweaks wrote no file under `Android/data` (Tom,
  2026-10-20). Explained below: save is a stub.

View ids (dropdown order; `1: CAM_VIEW_IN_CAR` is shown by the window, the
rest assumes the dropdown is in enum order): 0 BEHIND, 1 IN_CAR,
2 DEPRECATED, 3 BONNET, 4 BUMPER, 5 BONNET_HIGH, 6 BUMPER_HIGH, 7 TV,
8 REAR, 9 BEZ_ANIM, 10 BEZ_ANIM_CAR_TRANSITION_FOV,
11 BEZ_ANIM_CAR_TRANSITION_SWEEP, 12 ORBIT, 13 CUTSCENE, 14 CAR_SELECT,
then DEBUG_ORBIT, PHOTO_MODE, FIXED, CUBE_MAP_*, WHEEL_LEFT/RIGHT, HELI,
ROOF, DASH, SPOILER, BLIMP.

## Code (`src/CamTweaks.cpp`)

Classes from RTTI: `CamTweaks::Controller`, `R3CamTweaksController`,
`CamTweaks::EditMenu`. Global instance pointer: GOT `0x1f6f300`.

| Address | What |
|---|---|
| 0xc23740 | **Load** `camTweaks.dat` (string 0x4c14d9). Called at game init (0x10ac8bc) and by both "Load Cam Tweaks" buttons. |
| 0xc23f80 | Serialise one per-view record (read and write share it) |
| 0xc24378 | Serialise one per-car record |
| 0xc24848 | **Save: a bare `ret`.** Called by the ImGui Save button (0x133b868) and 0xc26664. Nothing is written in this build. |
| 0xc2484c | Get (create if missing) the tweak for (view, car); returns `{perView*, perCar*}` |
| 0x12a48f8 | Opens the file via `LoadReadOnlyMappedFile` (same loader as `whatsnew.dat`, `CC_SeedData.bin`): a read-only game data file, not a save |
| 0x133b6b0.. | ImGui Camera window, Cam Tweaks part (0x133b79c computes Tweak Pos) |

Load errors (logged): "Unable to load cam tweaks file." (missing),
"...File Corrupt" (bad magic), "...Version mismatch, expected %d, loaded %d".

### `camTweaks.dat` format (from the loader, little-endian)

```
"RRCT"                       4 bytes magic
u32 version                  must be 5
u32 nViews
nViews x per-view record     28 bytes in file
u32 nCars
nCars  x per-car record      40 bytes in file
```

Per-view record: `i32 slot` (index into the table at 0x1f81e00 =
`{0,1,2,3,4,7,8,5,6,14}` → view id), then 6 floats at +4..+0x18:
start speed, end speed, zoom start, zoom end, start FOV-Y, end FOV-Y.
Order of the first four is confirmed by the camera code below; the FOV pair
matches the menu (IN_CAR 60/66 in both the file and the menu). Only these 10 views can have per-view
tweaks: BEHIND, IN_CAR, DEPRECATED, BONNET, BUMPER, TV, REAR, BONNET_HIGH,
BUMPER_HIGH, CAR_SELECT.

Per-car record: `i32 slot` (same table), `i32 car id`, then 7 floats
+8..+0x20: position x, y, z, then rotation as a **quaternion x, y, z, w**
(every record in the shipped file has norm 1; the menu's "Pitch / Yaw /
Roll" fields are the raw x, y, z). The serialiser does something extra
with the car id at the end (0xc24804); not followed yet.

Speeds are **m/s x 256** (IN_CAR end speed 15210 / 256 = 59.4 m/s =
214 km/h, as the menu shows).

### How the race camera uses it

The race camera keeps the current view at `+0x634` and the tweak pointer
pair at `+0x640` (set by 0xc2484c whenever the view or car changes:
0x134459c, 0x13446b8, 0x13449ac, 0x1345130). At 0x1341adc:

```
t     = clamp((speed - startSpeed) / (endSpeed - startSpeed), 0, 1)
zoom  = zoomStart + t * (zoomEnd - zoomStart)
pos  += right*x/8 + up*y/8 + forward*(z + zoom)/8   (car axes)
```

then the rotation floats are copied out. FOV is read through 0xc25630
(from 0x1340e34) with the same speed; not followed yet.

## The shipped file

Tom found `camTweaks.dat` in the game data on his phone (2026-10-21) and
it parses exactly with the format above. 131,072 bytes, md5
`5c1799e56e0093fe0f8ac0790c8109a5`. The data ends at 92,932; the rest looks
like leftover memory (pointer-like values) that the loader never reads.

- 9 per-view records (all slots except 5 = TV):

  | View | Start speed | End speed | Zoom start | Zoom end | FOV-Y start | FOV-Y end |
  |---|---|---|---|---|---|---|
  | BEHIND | 0 | 23166 (326 km/h) | 0 | 299.5 | 66 | 60 |
  | IN_CAR | 0 | 15210 (214 km/h) | 0 | 1.5 | 60 | 66 |
  | BONNET | 0 | 23166 | 0 | 2 | 60 | 66 |
  | BUMPER | 0 | 23166 | 0 | 2 | 60 | 66 |
  | BONNET_HIGH | 1521 | 14274 | 0 | 2 | 60 | 66 |
  | BUMPER_HIGH | 1521 | 14274 | 0 | 2 | 60 | 66 |
  | REAR | 1603 | 14382 | 0 | 2 | 44 | 47 |
  | DEPRECATED, CAR_SELECT | 4000 | 9000 | -100 | 300 | 66 | 60 |

  The chase cam (BEHIND) narrows its FOV and pulls back with speed; the
  others widen.
- 2574 per-car records for 555 car ids (plus car id -1, likely the
  default). Per view: IN_CAR 553, BONNET_HIGH 549, BONNET 492, BEHIND 475,
  BUMPER 420, BUMPER_HIGH 49, REAR 32.
- BMW M4 GT3 (483): BEHIND 0/515/1223.24, IN_CAR 0/62.358/70.271 (matches
  the menu), BONNET 0/260.989/-199.539, BUMPER 0/139/-390.829,
  BONNET_HIGH 0/334.191/-59.330.

**So FOV and position can be changed by editing this data file, without a
lib patch.**

**Confirmed in game (Tom, 2026-10-21):** `files/.depot/camTweaks.dat` with
IN_CAR FOV-Y changed from 60/66 to 40/46 (md5
`d5a74771904e5edc0e4608098b89b9ce`, only those two floats changed). The
Camera window showed FOV-Y 40.000 and the cockpit view was zoomed in
(Laguna Seca, BMW M4 GT3). The game took the edited file as it was. Whether
it gets restored later (asset re-download) is not checked yet. Tom's
first impression: around 30 may be the right cockpit FOV. Also tried
30/33 (works, but loses the HUD, see below) and 37/40 (md5
`1ded487bb60656df87a9db9815888ef5`): **37/40 is Tom's pick** for the
cockpit view.

## Side effect: HUD drifts out of frame at low FOV (not investigated, #121)

Seen by Tom, 2026-10-21, cockpit view, BMW M4 GT3:

- FOV-Y 40/46 (`images/camera-fov40-hud.jpg`): lap time (top left) and
  speed (top right) sit further out than usual but are still on screen.
- FOV-Y 30/33 (`images/camera-fov30-hud.jpg`): lap time and speed are
  gone. Only the pause, centre and camera buttons remain.

Lower FOV pushes these HUD elements toward the screen edges and then off
screen. The pause/camera buttons stay put.

**Hypothesis (untested):** the lap time and speed readouts are placed in
3D, as points fixed in front of the camera (view space) and projected
with the camera's FOV, instead of in fixed screen coordinates. A narrower
FOV magnifies everything off-centre, so they move outward. A fix would mean
finding where those HUD planes are positioned ("Reload HUD planes" in the
debug menu points at a HUD-plane system) and either scaling their offsets
by the FOV or projecting them with the develified FOV.

## Horizon Tilt per view (2026-12-14, public issue #2)

With tilt steering, the **Horizon Tilt** setting (`global+0x131`, save key
`horizonTiltOn`) rolls the picture by the device's tilt so the horizon
stays level. 0xb18638 decides each frame whether the roll is on (stored at
`[global+0x128]+0x30`). 0x133c8e4 then sets `cam+0x690` to the angle, or to
0, and the renderer (vtable +0x498) rolls the picture. The only
view-dependent input is **0x1347148(cam, view)**:
BEHIND/IN_CAR/REAR always, and for the car-mounted views one bit of the car
appearance record's flags (`carappearances.appearances.nct`, record +0x190).
The flags hold one pair of bits per view, (available, may roll):
BUMPER 0/1, BUMPER_HIGH 2/3, BONNET 4/5, BONNET_HIGH 6/7. The even bits are
used by the view switch (0x134091c, 0x133b3ac).

In EA's file the bonnet pair's roll bit (5, 7) is off for all 540 cars
and the bumper's is on, so **the bonnet views never level the horizon**.
Confirmed in game (Tab S6 Lite, b57); fixed by data with
`tools/rr3_bonnet_tilt.py` ([docs/bonnet-tilt.md](../docs/bonnet-tilt.md)).
0x1347148 reads bit 0 (available) for BUMPER instead of bit 1. Every car has
both, so it makes no difference. The view enum (0 BEHIND, 1 IN_CAR,
3 BONNET, 4 BUMPER, 5 BONNET_HIGH, 6 BUMPER_HIGH, 7 TV, 8 REAR, 24
WHEEL_LEFT … 30 BLIMP) is confirmed by running the view-name function
0x13404b8 in unicorn.

## Open questions

1. Whether the game re-downloads or checksums the file (an edit could be
   overwritten or rejected). The path is known: `files/.depot/camTweaks.dat`
   (confirmed in game, see above; note 2026-11-06). Test in #259.
2. HUD drift at low FOV (section above): where the HUD planes are placed.
3. FOV path (0xc25630) is not followed. The table suggests the FOV-Y
   values are used directly.
4. Position units (the camera multiplies by 1/8) and the car id -1 fallback.
5. Do the -/+ rotation buttons work on the phone (live test of tweaks)?
