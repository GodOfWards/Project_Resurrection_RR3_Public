# HUD radar: HudMinimap and drawing a new HUD widget (research, 2026-12-07)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1520 (HUD side of the radar design #1519). The car side (every
car's position, heading and class each frame) is #1521 and not covered here.

**Method:** static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone, function bounds from
`.eh_frame_hdr`, classes from RTTI names, vtables through `.rela.dyn` and the
GOT. EA's `DisplayMenu.gui` decrypted with `rr3_nct.py`. Nothing was run in
an emulator or in game. **Verified** = read in the code; **inferred** = the
most likely reading, not proven.

## Summary

- **The minimap is a normal HUD item in 14.0.1.** Every HUD layout embeds a
  `HudMinimap` at `hud+0xd60`. It is drawn when Settings › Display › Map
  Display is ON (`bShowMinimap`). EA's Display menu also has a Map Zoom
  switch (Half / Full), a colour (4 choices) and an opacity setting.
- **It already turns with the player's car and is centred on it.** The
  view is translated by the player's position and rotated by the player's
  heading each frame (verified). Its range is set by one float and the zoom
  switch, so zooming to about 50 m is a constant change.
- **The car markers are one colour.** All opponents are drawn in one batch
  (one draw call) in the Map Display colour. Class colours need the batch
  split into one draw per colour (a hook on one loop).
- **The track outline is a separate draw call**, so it can be skipped.
- **The minimap is the cheapest base for the radar** (option A below). A new
  widget (option B) uses the same parts (HudImage, the renderer's colour
  call, `hud/white.pvr`), but it also needs its own plane, delegate and
  state.
- **Screen places:** the planes in `car.hudplanes` are tilted 3D panels
  projected with the camera (#121). Bonnet view: the HUD is in the top half,
  the minimap top left beside lap and lap time. Chase view: the HUD is around
  the car in the lower middle, the minimap just left of the car (§4,
  checked against Tom's screenshots). Map Display is ON by default.
- **Blue flag:** no flag texture and no blue flag text in the game data or
  lib. The closest existing item is `HudWrongWay`: a blinking HudImage
  whose text is baked into its PNG. A blue flag item done the same way needs
  one new PNG (game data) and about 60 instructions.
- **Rear indicator (§5c, #1536):** a GUI widget can be moved every frame
  (store x at `widget+0x198`, call `0x10ba9f4`, as the game does) and tinted
  from code (`0x10d4b0c`, `0x00BBGGRR`). The `.gui` format has bottom
  anchors and widths relative to the screen. About 50 more instructions.
- **Cost:** the free space in the tracked caves is about 850 bytes, split
  over many caves (largest 324). The radar plus the blue flag will probably
  need a new cave. None of the planned sites clashes with an existing patch,
  including `mods/rr3_gearbox.py`.

## 1. HudMinimap

### Who creates it (verified)

| What | Address |
|---|---|
| `HudMinimap` RTTI name / typeinfo / vtable | `0x4f4820` / `0x1e9f680` / `0x1e9f660` (GOT `0x1f73968`); no base class, 2 virtuals (destructors `0xf5b6cc`, `0xf5b900`) |
| Constructor `HudMinimap(this, rotate=1, w2=2, s0=range=1.0)` | `0xf59cd8` |
| Called from the base HUD layout constructor (`CustomisableHud`, vtable `0x1e9e7c8`) | `0xf52884`, call at `0xf52944` with `this = hud+0xd60` |
| Base-class constructor called by | `StandardHud` (`0xf6ed90`) and the other layouts: `0xaf9ba4`, `0xf51cf4`, `0xf555d8`, `0xf56384`, `0xf6c8cc`, `0xf6e168`, `0xf6e778`, `0xf704b4` (time trial, `hud_timetrial.hudplanes`) |
| Load (`HudLayout` virtual, slot 5 of `CustomisableHud`) | `0xf53a04`: track's `_minimap` model path (`0x141f4c0`), then `HudMinimap::Init` `0xf59f00` |
| Load callers | `StandardHud` `0xf6f8f4` (vtable slot `0x1ea0200`) and `0xf55c38`; both then add every car (vfunc +0x10, cars at `game+0x5508`, stride `0xaa0`, count `game+0x10c84`) |

So every HUD layout has a minimap, and the race-start virtual loads it.

### What gates it (verified)

The draw wrapper `0xf5446c` (registered as HUD item **0**, see §3) calls
`0x12f1df4(game+0x10ca4)` and draws only if it returns true:

```
return settings[+0x8c] ? settings[+0x8e] : settings[+0x67]
```

`game+0x10ca4` is the options block saved in the profile. Names from the
save function `0x12f1130`:

| Offset | Name | Used by the minimap |
|---|---|---|
| `+0x49` | `bHudVisible` | |
| `+0x66` | `bShowRaceInfo` | |
| `+0x67` | `bShowMinimap` | on/off |
| `+0x68` | `nMinimapColor` | index 0..3 into the table at `0x1f83540`: white, red, yellow, green (stored `0xBBGGRRxx`) |
| `+0x6c` | `nMinimapOpacity` | 0..255, the whole minimap's alpha |
| `+0x73` | `bMapZoom` | range ×0.5 or ×1 |
| `+0x8c` / `+0x8e` | (unnamed) | override flag / override value (inferred: a temporary hide, e.g. replays or photo mode; not traced) |

These are the "minimap" fields in `player_profile.2.dat`
([cloud-save.md](cloud-save.md)).

**Who sets it:** EA's Display menu. `0xd9efd4` (Display menu, Map Display
switch handler, called from `0xd9e62c`) writes `bShowMinimap`, logs
"Minimap" On/Off, and shows or hides the panel `[menu+0x3b0]`. In EA's
`DisplayMenu.gui` (decrypted):

| Widget | id | Field |
|---|---|---|
| `SWITCH_DISPLAY_MAP` (labels swapped: OnLabel = OFF) | `1376020068` (`0x52046664`) | `[menu+0x2c8]` |
| `SWITCH_DISPLAY_MAP_ZOOM` (HALF / FULL) | `1376446279` | |
| `LBL_MINIMAP_PREVIEW` (`symbol="MapPreview"`) | `1377751405` (`0x521ed16d`) | `[menu+0x3b0]` |

This is the same Display menu that `mods/rr3_gearbox.py` hooks
(`0xd9de84`, `0xd9e298`). The minimap code does not overlap those sites.

**In game (Tom, 2026-12-07):** Map Display is **ON by default**, and the
minimap shows in races: a thin line of the track ahead with an orange dot,
no frame or background (screenshots of a Time Trial, chase and bonnet
view). So taking it over for a radar changes what every player sees today.

### What it draws (verified unless marked)

`HudMinimap::Init` `0xf59f00` creates:

| Field | What |
|---|---|
| `+0x18` / `+0x20` | materials `minimap_stencil_writer_interior` / `_exterior` (picked by `hud+0x39`, inferred: cockpit vs outside view) |
| `+0x28`, `+0x30` | two more materials (`+0x30` = `alpha_colour`) |
| `+0x40` | marker array: 43 entries × `0x18` bytes (see below) |
| `+0x48` | `HudImage` `hud/hud_player_indicator.png` (the player's arrow) |
| `+0x50` / `+0x90` | `hud/hud_opponent_indicator.png` (opponent marker texture) |
| `+0x68` | marker vertex buffer |
| `+0x98` | `hud/white.pvr` |
| `+0xe0` | the track model (`<track>_minimap`, `files/.depot/Tracks/data/*`) |

Per frame, `0xf5a5e4` (called from the draw) fills the marker array from
the car list `game+0x5510` (43 slots):

| Marker entry | |
|---|---|
| `+0x00` u8 | shown (car not hidden: `car+0x6cc == 0` and `car+0x6d4 != 3`) |
| `+0x01` u8 | is the player (same `car+0x49c` as the player's car; the player goes to slot 42) |
| `+0x04`, `+0x08` f32 | x, y = `car+0xc8`, `car+0xcc` × 0.125 |
| `+0x10` | image pointer (player / opponent) |

The draw `0xf5ab5c` (entry `0xf5ab54`):

1. **Transform:** push matrix, translate to the plane centre (`+0xe8`),
   rotate −90° about X (top-down), rotate by **−heading** (`+0x10` =
   `car+0x104` × 2⁻²⁴ × 360, only when `+0xdc` = the constructor's
   `rotate=1`), scale, translate by **−player position** (`car+0xc8` ×
   0.125). Two tracks (`0x257`, `0x1b7`) use a fixed centre instead.
2. **Stencil:** the interior/exterior writer draws the map's shape
   (`0xf5ad0c`..`0xf5ade0`).
3. **Track:** the track model `+0xe0` in the Map Display colour × opacity
   (`0xf5af04`..`0xf5b044`, two `0x137871c` calls; the second, offset, pass
   only when `+0x74` `bAutoContrast` is set: inferred).
4. **Markers:** `0xf5b24c`..`0xf5b33c` builds one 256×256-unit quad per shown
   opponent (player skipped) into `+0x68`. Then **one** colour call
   (renderer vfunc `+0x360`, the Map Display colour) and **one** indexed draw
   (`+0xe8`, triangles, 6 × count).
5. **Objective markers** (`+0xc8`/`+0xd0`, count `+0xd8`) for game modes
   that add them (`0xf5a988`, `0xf5aa84`).
6. **Player arrow:** `HudImage` `+0x48` at the plane centre (`0xf58cc8`), in
   white.

**Range:** the scale is `plane_size / (range × 256 × 27)` × zoom, where
`range` = `+0xf0` (1.0 from the constructor) and zoom = 0.5 or 1.0
(`bMapZoom`). Minimap units are `car+0xc8` × 0.125, i.e. 32 units per world
unit (`car+0xc8` is 24.8 fixed point, [omp-replays.md](omp-replays.md)). So
the plane spans 6912 / 32 = **216 world units** at zoom 1 and 432 at zoom
0.5. A marker quad is 256 / 32 = **8 world units** square. If world units
are metres (#1521 owns that question), the map shows about ±108 m.

## 2. Can the minimap be the radar?

| Need (#1519) | Today | Change |
|---|---|---|
| Centred on the player | yes | none |
| Turns with the car (car points up) | yes (`rotate=1`) | none |
| About 50 m across | 216 m | the range float: the constructor's `s0` at `0xf52928` (`fmov s0, #1.0`; a 1-instruction change works for the values `fmov` can encode, e.g. 0.25 → 54 m) or the constant `27.0` at `0xf5ac60` / `0xf5b50c` |
| More range behind than ahead | centred | one extra translate along Y after the heading rotation (renderer `+0x438`), at both transform blocks (`0xf5ae9c`, `0xf5b190`) |
| Track outline hidden | drawn | skip step 3: branch over `0xf5af04`..`0xf5b044` (keep the stencil, which clips the markers to the map's shape) |
| Cars as rectangles | 8 × 8 dots, axis-aligned in the map | change the quad's size in the loop (e.g. 2 × 4.5 m: different X and Y offsets at `0xf5b2d4`..`0xf5b31c`). They stay aligned with the player's car, not each car's own heading. Per-car heading needs a sin/cos per car (more code) |
| Colour per car / class | one colour, one draw | rewrite the marker loop: for each class colour, set the colour (`+0x360`) and draw that class's quads. The class per car comes from #1521 |
| Shown only when a car is close | always while Map Display is on | an early return in the draw wrapper `0xf5446c` when no opponent is within range (the distance test needs the marker array or #1521's data) |
| Side warning (box edge lights up) | none | a filled rectangle along the edge: `hud/white.pvr` (already loaded, `+0x98`) tinted with `+0x360`, or a HudImage |
| Off switch | Map Display switch | reuse it: the radar replaces the minimap, so Map Display OFF turns it off. The #1519 open question 4 may not need a new button |

**Effects on players (inferred):** taking over the minimap removes the track
map in every race type, not only OMP. If only OMP should get the radar,
the hooks check the mode as `omp-classpos@v1` does (mode `0x18`, mp set),
and other races keep EA's minimap.

## 3. Drawing a new widget

### How HUD items are drawn (verified)

- **Items are keyed by an id** in a `std::map` at `hud+0xbb0`/`+0xbb8`.
  `0xf53074(hud, id, f1, f2, f3)` registers three `std::function`s for one
  id. In the base constructor: id 0 = the minimap (draw functor = GOT
  `0x1f73778` → `0xf5446c`); ids 1, 9, 8, `0x1a`, `0x1b`, `0x1c` through
  `0xf53388`.
- **Each id draws on a named plane** from `car.hudplanes` (one file for every
  layout, loaded by `0xf6b574`; version check "Wrong version of car
  hudplanes"). The plane list is built in `0xf65274`. The order matches
  the ids for the first entry (id 0 = `minimap`); the rest is inferred:
  `minimap`, `countdown`, `distance`, `distance_mi_km`, `laplabel`, `lap`,
  `laptime`, `message`, `mphkmph`, `speed`, `splittime`, `timebonus`,
  `timemessage`, `infinite_timer`, `position`, `position_th`, `topspeed`,
  `speed_topspeed`, `elimination_position`, `elimination_positionof`,
  `dragrace_tacho`, `dragrace_gear`, `dragrace_gear_label`,
  `laptime_dragrace`, `bounds_left`, `bounds_right`, the `quest_*` planes,
  `formula_e_battery`, `timetrial_penalty`.
- **The draw functor** gets `(hud, player car, HudPlane const&, float alpha)`
  (`0xf5446c`: `x1` is used as a car, `car+0xc8`; `x2` as the plane). Item code
  draws in plane-local units: `HudPlane+0x40` and `+0x44` = size, `+0x48` =
  anchor bits (`0xf6b338`, `0xf6b36c`, `0xf6b39c` return the anchor point).
  The plane itself is placed by the HUD-plane system (inferred: in 3D in
  front of the camera, which fits #121's drift at low FOV; not traced).
- **Per-frame update:** separate from the draw. `HudWrongWay::Update(dt_ms)`
  `0xf64bb4` is an example: it runs a timer and sets a "visible" byte that the
  draw `0xf64ae4` reads.

### Primitives (verified)

| Primitive | How |
|---|---|
| Sprite | `HudImage` (RTTI `8HudImage`, vtable `0x1e9f630`): constructor `0xf58cdc(this, path_std_string, 0)`, 21 callers; draw `0xf58920(this, rgb24, x, y, sx, sy, alpha?, …)`; short form `0xf58cc8(this, rgb24, x, y, scale)`; size `0xf58694` (w) / `0xf58670` (h) |
| Filled rectangle | no own class: a quad with `hud/white.pvr`, tinted. The minimap does this with its own vertex buffer. Simplest in a patch: a `HudImage` of `hud/white.pvr` drawn with `sx`/`sy` and a colour |
| Text | `HudText` (`7HudText`, vtable `0x1e9f788`, constructors `0xf6297c`, `0xf629e8`, `0xf62aa4`), `HudLabel` (`8HudLabel`), `HudTimedText` (`12HudTimedText`, a text with a lifetime) |
| Colour and alpha | `HudImage` draw takes `0xRRGGBB` and an alpha. Raw drawing: renderer object (GOT `0x1f6df50`) vfunc `+0x360` = colour (r, g, b, a as floats 0..1), `+0x508` = global alpha |
| Transform | renderer vfuncs `+0x3c8` push, `+0x3d0` identity, `+0x3d8` pop, `+0x438` translate, `+0x418` / `+0x420` rotate, `+0x430` scale, `+0xe8` draw indexed (4 = triangles) |

**PhilouFox's tachometer:** his widgets are created in a cave at the end of
the `StandardHud` constructor (`0xf6f628`) in **his** lib only
([philoufox-lib.md](philoufox-lib.md)). His caves (`0x387200`..,
`0x987700`..) are not in develified, and `0x9876c4`.. is our own cave with
other users. In develified, `0xf6f628` is free.

### Option B: a new widget, if the minimap is not used

Create two `HudImage`s (`white.pvr`, a car marker) at the end of the
`StandardHud` constructor (or in the race-start virtual `0xf6f8f4`), register
a draw functor for a free id on a plane, and in the draw: frame, side
warnings, one tinted quad per nearby car. It needs a plane: an existing one that OMP
doesn't use, moved in `car.hudplanes` (a new plane name also needs a lib
change, §4), and a
`std::function` object built by hand, so it costs more than option A.

## 4. Where on screen

Source: `car.hudplanes` (md5 `bba2ebb6ab549a5f8fbe45483875ce3f`, 10465
bytes, 85 planes) and `hud_timetrial.hudplanes` (md5
`b2cbd137114a390542f1bf3390218081`, 4024 bytes, 33 planes), from Tom's
phone, `files/.depot/` (2026-12-07). Copies in `game/hud/`.

### Format (verified against the field reads in the lib)

Not encrypted. Little-endian.

| Field | Type | Notes |
|---|---|---|
| version | u32 | 5 (the loader `0xf6b574` rejects older: "Wrong version of car hudplanes") |
| then per plane, to the end of the file: | | |
| name | C string | `ext_<plane>` or `bump_<plane>` |
| matrix | 16 × f32 | 4×4, rows 0–2 = the plane's X, Y, Z axes, row 3 = position (the plane's top-left corner) |
| width, height | 2 × f32 | `HudPlane+0x44`, `+0x40` in the lib (inferred order) |
| three u32 | | the second and third are anchor bits like `HudPlane+0x48` (15 = centre both ways; 5, 6, 9, 10, 11, 13, 14 also occur); the first is 0 (1 on `ext_formula_e_battery`) |
| font scale | f32 | negative on image items (minimap, tacho, countdown) |
| font | C string | `EuroFont`, `EuroFont_Demi`, `EuroFont_Bold`, `Minion_Italic`, `R3_Symbols` |
| colour | 3 bytes | always `ff ff ff` |

Pos = top-left corner: `ext_message` x = −67.71, width 135.42, so it's
centred on x = 0. The plane's Y axis points down (row 1 ≈ (0, −0.97, …)).

### Planes are 3D (verified from the data)

Every plane has its own tilt and turn (e.g. the right cluster's X axis is
(0.966, −0.023, 0.256): turned about 15° towards the viewer). The
`bump_` set sits at z ≈ −47..−58 in front of an origin, the `ext_` set at
other depths. So the HUD is drawn as tilted panels in 3D and projected,
which explains #121: a lower FOV magnifies off-centre planes and pushes them
off screen. **Which set is which (Tom's screenshots, 2026-12-07):** `bump_`
= bonnet view (and, inferred, bumper and cockpit): the HUD is at the top of
the screen. `ext_` = chase view: the HUD sits **around the car** in the
lower middle of the screen. There, the minimap and lap/lap time are just left
of the car and the speed is just right of it. So the `ext_` planes are placed
relative to the car or chase camera, not at the screen's edges.

### Where the `bump_` planes land (inferred: camera at the origin looking down −z)

Values are screen tangents (x/−z, y/−z), the same at every FOV. The
screen's edge is at tan(FOV/2) (vertical) and that × aspect (horizontal).
With a vertical FOV of 60° the top edge is at 0.58 and, on a 20:9 phone, the
side edges at ±1.28.

| Area | Planes | x | y |
|---|---|---|---|
| top left | `minimap` | −0.69..−0.34 | +0.21..+0.51 |
| top left | `dragrace_tacho` (drag races) | −0.74..−0.39 | +0.25..+0.52 |
| top left | `lap`, `laplabel`, `laptime`/`splittime`/`infinite_timer` | −0.66..−0.41 | +0.31..+0.47 |
| top right | `position`, `position_th`, `speed`, `mphkmph`, `distance`, `topspeed` | +0.25..+0.67 | +0.29..+0.48 |
| top centre | `message` | −0.43..+0.43 | +0.15..+0.22 |
| top centre | `timemessage`, `timebonus` | −0.09..+0.09 | +0.22..+0.33 |
| top centre | `quest_*` (quests only) | −0.26..+0.20 | +0.26..+0.45 |
| right | `formula_e_battery` (Formula E only) | +0.34..+0.62 | +0.20..+0.28 |
| centre | `countdown` (race start), `challenge` | −0.16..+0.16 | −0.20..+0.12 |

**Checked against the bonnet-view screenshot (2000×923):** with the
centre at (1000, 461) and about 800 px per tangent unit, the minimap lands
at x 450..725, y 53..293 (seen: about 450..600, 50..290: the track line
doesn't fill its plane) and `0 kph` at x 1200..1496, y 165..229 (seen: 1375..1470,
165..210, right-aligned). 800 px per unit puts the top edge at
461 / 800 = 0.58 = tan 30°, so the bonnet camera's vertical FOV is about
**60°** here, and the side edges are at ±1.25.

**In the bonnet view the lower half (y < 0) is empty** apart from `challenge`
and the touch pedal (bottom right). In the chase view it's the other way
round: the HUD is in the lower middle around the car and the **upper half is
empty** (only the pause, mirror and camera buttons along the top edge). The minimap is
the `bump_` item **furthest from the centre** (x −0.69), so it's the first to
go off screen at low FOV (#121).

### What this means for the radar and the blue flag

- **Planes are fixed by name in the lib.** The binder `0xf65274` creates the
  44 names in §3, so a new plane name in the file isn't used without a lib
  change. A radar either draws on an existing plane or draws relative to
  one.
- **Radar on the minimap plane:** no data change. In the bonnet view it sits
  top left beside lap/lap time, about 0.35 × 0.30 tangent units (about 280 ×
  240 px on a 923 px tall screen, about a quarter of the height). In the chase view
  it's just left of the car, about 125 × 130 px. Both are where the
  player already looks. Moving or resizing it = changing `bump_minimap` and
  `ext_minimap` in `car.hudplanes` (game data for every player, through the
  asset update).
- **Free spots:** the lower half in the bonnet view, the upper half in the
  chase view: no single spot is free in both, so the `bump_` and `ext_`
  planes need separate places. Planes for modes OMP doesn't run
  (`formula_e_battery`, `dragrace_*`, `quest_*`, `challenge`) could be moved
  there and drawn on by the patch in OMP. Whether those planes stay unused
  in an OMP race (no HUD item registered for them in `StandardHud`) is
  inferred.
- **Blue flag:** `message` (top centre, wide) is EA's race message line.
  In the bonnet view, a blue flag just under it (y ≈ +0.10, centre) would be
  in view without covering lap or position. In the chase view, the
  same spot is the sky above the car, also free. It needs a plane: e.g.
  `quest_goal_status_center` moved there, or drawn as an offset from
  `message`.
- `hud_timetrial.hudplanes` (Time Trial layout) has its own `minimap` at
  the same place (identical matrix).

## 5. Blue flag item

| Candidate | Finding |
|---|---|
| Flag or blue flag texture | none: the lib's `hud/` paths are accel, brake, battery, steering, `hud_left_arrow`/`hud_right_arrow`, `hud_collision_penalty`, `penalty_ico`, `hud_wrong_way`, player/opponent indicator, quest items, `white.pvr`. The game data in the repo has no flag textures either (file names only; the atlases weren't opened) |
| Blue flag text | none: `gametext.txt` has `GAMETEXT_CUSTOMISATION_COLOUR_BLUE` ("BLUE") and flag-racing event names only. A label needs our own string |
| `HudWrongWay` (`11HudWrongWay`, a `HudImage`, `hud+0xcc8`) | `hud/hud_wrong_way.png`, its text baked in. Update `0xf64bb4`: after 400 ms of wrong way it blinks 500 ms on / 500 ms off; draw `0xf64ae4` at the plane's anchor. Reusing it would mix with real wrong-way warnings. **Copying its pattern** (HudImage + blink timer) for a blue flag is the cheapest new item |
| `message` / `timemessage` planes, `HudTimedText` | a text slot with a lifetime exists (`HudTimedText` constructors `0xafa1c4`, `0xafa2c0`; used by `0xb24d5c`). Not traced which layout fills `message`. It could show a short text, but not a blue square |
| Blue square + label (no new asset) | a `HudImage` of `hud/white.pvr` drawn blue (`0x0000FF`-style colour), plus `HudText` for the label. More code than one PNG |

**Cheapest:** a new PNG `hud/prr_blue_flag.png` (blue flag with "LET FASTER
CAR PASS" or similar baked in) in the game data, and one `HudImage` drawn
like `HudWrongWay`: about 60 instructions plus the path string. When to show
it is the trigger logic of #1519 item 8 and #1521's data.

## 5b. A flat flag indicator: the in-race GUI layer (research, 2026-12-08)

Tom's idea (2026-12-08): the blue flag (and any later flag) as a **flat
indicator on the left side of the screen**, not a 3D HUD plane. Source
files from Tom's phone, `files/.depot/gui/processed/` (copies in
`game/gui/`): `InGameScreen.gui` (md5 `c2e4f1acc0fe5fe4d7a013769cbd87bb`)
and `OnlineMultiplayerInGameScreen.gui` (md5
`1f12b9a2be5865c19dc26b0f3755a43f`), decrypted with `rr3_nct.py`.

### The in-race buttons are a normal GUI screen (verified)

- **`InGameScreen`** (RTTI `12InGameScreen`, vtable `0x1e747e8`) loads
  `InGameScreen.xml` → `gui/processed/InGameScreen.gui`. Constructor
  `0xdf4004`, created for every race by `0xb1d054` (from the race setup
  `0xb05810`), size `0x550`.
- **The game keeps it at `game+0x10558`** (`game` = `[[0x1f6d5d8]]`, the same
  global the HUD code uses; read e.g. at `0xf15178`). So a hook anywhere in
  race code can reach it.
- **Per-frame update:** vtable slot 21, `0xdf4d34(this, dt_ms)`. It already
  runs a 600 ms blink timer (`+0x300`).
- **Layout** (`InGameScreen.gui`, widget tree): `ANIM_IN` › `FRAME` (20000) ›
  a `GuiFillFrame` (1517548745, 1116 × 620 screen-scaled, 10 px edges) with
  `BTN_PAUSE` (20007, top left), `BTN_CAMERA` (20009, top right) and
  `BTN_REAR_VIEW` (20011, top centre: the "mirror" icon). Next to it are the
  control-method buttons, replay controls (`REPLAY_FRAME`), Party Play
  frames and the Formula E `ERS_FRAME`. Widgets use relative transforms
  (`xRel`/`yRel`, anchors such as `TopLeft`, `CenterLeft`), so they stay put
  on every screen size and **don't move with the camera or FOV**.

### GUI calls a patch would use (verified, hundreds of callers each)

| Call | Address |
|---|---|
| Find a child by id | vfunc `+0x28`(this, id, 0, 0), then `__dynamic_cast` `0x1e17c80` |
| Find a child by name (`id_string`) | vfunc `+0x30`(this, "NAME", 0, 0) (used by the OMP screen, `0x1006098`) |
| Show / Hide / SetVisible(bool) | `0x10bd3d8` / `0x10bd5f0` / `0x10bd714`; visibility is bit `0x8000` of `+0x208` |
| Label text | `0x10d63f0`(label, C string, colour24) or `0x10d5f38`(label, std::string, colour24); colour24 from `label+0x240..0x242` |

### OMP has its own in-race screen (verified)

`P2PMultiplayerInGameScreen` (RTTI `26P2PMultiplayerInGameScreen`, base
`GuiScreen`, not `InGameScreen`) loads `OnlineMultiplayerInGameScreen.xml`.
It finds its widgets by name in `0x1005f30` and updates them in slot 21,
`0x1006554`. Its **`OMP_GAME_MESSAGE_FRAME`** (`+0x290`; label
`OMP_GAME_MESSAGE` `+0x298`; `OMP_ALERT_ICON`) is EA's OMP message bar: a
full-width strip along the **bottom**, 7% of the screen height, black at
50%. It shows `GAMETEXT_OMP_PLAYER_HAS_LEFT_RACE`,
`…_HAS_BEEN_DISQUALIFIED`, `…_ALL_OPPONENTS_HAVE_LEFT` and
`…_YOU_HAVE_DISCONNECTED_FROM_THE_RACE` for 3 s or 5 s (`+0x2ec` / `+0x2f0`
timers), then fades. Where the game keeps this screen was not traced.

### Options for a flat flag on the left

| Option | How | Notes |
|---|---|---|
| **A. New widget in `InGameScreen.gui`** (proposed) | Game data: add a group `PRR_FLAGS` inside the `GuiFillFrame`, anchored `CenterLeft` (left edge, mid-height), holding e.g. `PRR_FLAG_BLUE` (a `GuiImageWithColor` with a flag PNG, or a blue `GuiFillRect` plus a `GuiLabel`). Lib: from a per-frame hook, `game+0x10558` → find `PRR_FLAG_BLUE` by name → SetVisible(on/off), and blink with a timer like `HudWrongWay` | Every race type, same place in every camera view, no FOV drift. More flags later = more children of `PRR_FLAGS`. The `.gui` change goes out like `PRR_OMPLeagueCard` (`rr3_omp_leaguecard_data.py`, asset update). The lib must hide the widget at race start (or the `.gui` must start it hidden: not checked whether the format has a hidden attribute) |
| B. Reuse `OMP_GAME_MESSAGE_FRAME` | Set the label to our text and show the bar | No new data, but it's a full-width bar at the bottom, not a flag on the left, and it clashes with EA's own OMP messages. OMP only |
| C. New widget in `OnlineMultiplayerInGameScreen.gui` | as A, in the OMP layout | OMP only, and the screen's pointer still has to be found |

**Why the left side works** (from the screenshots): bonnet view, the
minimap and lap time end at about a third of the screen height (minimap
bottom ≈ 293 of 923 px), so the left edge from mid-height down is free.
Chase view, the HUD is in the lower middle around the car, and the
left edge is free. **Not checked:** the touch controls. Some control methods
put buttons in the bottom corners (`BTN_CONTROL_METHOD1..3`, the brake
pedal), so the flag should sit at mid-height, not low.

**Cost (inferred):** game data: one `.gui` (+ a PNG if a picture). Lib: one
hook in a per-frame path (`InGameScreen` slot 21 `0xdf4d34`, or the radar's
draw), find by name + SetVisible + a blink timer: about 25–35 instructions
plus the name string. That is cheaper than the `HudImage` route of §5
(~60 instructions) and leaves the 3D HUD alone. Planned sites:
`0xdf4004`..`0xdf4a70` and `0xdf4d34`..`0xdf5528`
(`tools/rr3_patch_sites.py find`: free).

## 5c. Rear indicator: a marker on an invisible bar at the bottom edge (research, 2026-12-08)

Issue #1536 (#1519 item 6, optional). An invisible bar along the bottom
edge of the screen. It shows one marker in the class colour of the nearest
car that will pass the player, placed along the bar by the side that car
comes from. This builds on §5b (the `InGameScreen` GUI layer). Static
reading of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) and
`InGameScreen.gui` / `OnlineMultiplayerInGameScreen.gui` (md5s in §5b),
decrypted with `rr3_nct.py`. Nothing was run.

### Answers

| Q | Answer |
|---|---|
| 1. Move a widget every frame | Write the float into the widget's transform and call **`0x10ba9f4(widget, 0, 1)`**, which recomputes its rect. The game does exactly this every frame in `InGameScreen`'s update (verified). Cheap: no allocation, a parent-rect call and the transform maths; the marker has no children to lay out |
| 2. Colour at run time | Yes, one widget, tinted from code. `GuiImageWithColor`: **`0x10d4b0c(widget, 0x00BBGGRR)`**, 63 callers; alpha `0x10d4c10(widget, 0..255)`. `GuiFillRect`: `0x10cde1c(widget, 0x00BBGGRR)`. Both only store fields; the draw reads them. No widget or image per class needed |
| 3. Bottom edge space | No HUD plane or `InGameScreen` button is at the bottom edge (bonnet/cockpit: lower half empty, §4 and `camera-fov40-hud.jpg`; chase: HUD around the car, not at the edge, inferred). The touch pedal areas are invisible (whole screen or halves), and the gas and brake icons sit around (0.88 W, 0.73 H) and (0.15 W, 0.80 H) and follow the finger ([touch-shift-zones.md](touch-shift-zones.md) §2). **The bar should run from about 25 % to 75 % of the screen width.** It doesn't take touches (below) |
| 4. Layout | Yes. `child_anchor`/`parent_anchor` = `BottomCenter`, `widthRel` = a fraction of the parent, `screenWidthRel` = a fraction of the screen, plus safe-area flags (`yBottomSafeRel`, `safeClampX`, …). **No attribute starts a widget hidden**: start it with `a="0"` and let the lib set the alpha, or hide it from the hook |
| 5. Cost | About 45–60 instructions (~200–250 bytes) plus a 9-byte name, on top of the radar's per-car loop and P7 trigger. Radar + flag + rear indicator ≈ **1100–1350 bytes** (estimate) |

### Moving a widget (verified)

A widget's `GuiTransform` (the `.gui` element of the same name) lives at
**widget+0x190**:

| Offset | Field | `.gui` attribute |
|---|---|---|
| +0x198 | x (f32) | `x` |
| +0x19c | y | `y` |
| +0x1a0 | width | `width` |
| +0x1a4 | height | `height` |
| +0x1a8 | flags (u32) | bit 0 `xRel`, 1 `yRel`, 2 `widthRel`, 3 `heightRel`, 4 `widthAspect`, 5 `heightAspect`, 6 `yAspect`, 7 `xAspect`, 8 `xLeftSafeRel`, 9 `xRightSafeRel`, 10 `yTopSafeRel`, 11 `yBottomSafeRel`, 12 `widthLeftSafeRel`, 13 `widthRightSafeRel`, 14 `heightTopSafeRel`, 15 `heightBottomSafeRel`, 16 `screenWidthRel`, 17 `screenHeightRel`, 18 `screenXRel`, 19 `screenYRel`, 20 `safeClampX`, 21 `safeClampY` |
| +0x1ac | anchors (u16) | bits 0–3 `child_anchor`, 4–7 `parent_anchor` (5 TopLeft, 6 TopRight, 7 TopCenter, 9 BottomLeft, 10 BottomRight, 11 BottomCenter, 13 CenterLeft, 14 CenterRight, 15 Center); bit 8 `fullscreen`, bit 10 `screen_scaled` |
| +0x170 | the computed rect | - |

Source: the transform writer `0x10e476c` (attribute names and bits, table of
anchor names at `0x1eb8948`); SetRect `0x10bc860` passes `widget+0x190` to
the transform maths `0x10e2cec`. `touch-shift-zones.md` §2 found the same
offsets on the pedal widgets (`0x10b20c8` writes +0x198..+0x1ac).

**The game's own per-frame pattern** (`InGameScreen` update `0xdf4d34`):

```
df50a8  mov  w2, #1
df50ac  mov  w1, wzr
df50b0  str  s0, [x0, #0x19c]   ; y
df50b4  bl   0x10ba9f4
...
df5140  str  s0, [x21, #0x1a0]  ; width (a fill bar)
df5144  bl   0x10ba9f4
```

`0x10ba9f4(widget, force, children)`: returns at once if the widget is
hidden (bit 7 of `+0x209`, the same bit as §5b's `0x8000` of `+0x208`)
and `force` = 0. Otherwise it gets the parent's rect (`0x10bcaa0`, parent at
`+0x150`, vfunc `+0x50`) and calls the widget's SetRect (vfunc `+0x80`,
`0x10bc860`): transform maths, then each child (vector `+0x1e0`). 1020
callers. **So: Show first (or pass `force` = 1), then move.**

For the marker: `x` with `xRel`, both anchors `BottomCenter`, so x = 0 is
the middle of the bar and ±(0.5 − marker width / 2) are the ends
(inferred from how the anchors and `xRel` read; not run).

### Colour and alpha (verified)

| Widget | Colour | Alpha |
|---|---|---|
| `GuiImageWithColor` (`17GuiImageWithColor`, vtable `0x1eb6d40`) | `0x10d4b0c(w, c)`: byte 0 → r `+0x2dc`, byte 1 → g `+0x2e0`, byte 2 → b `+0x2e4` (floats 0..1). Get: `0x10d4ac0`. By colour name: `0x10d4b4c` | `0x10d4c10(w, int 0..255)` → `+0x2d8`; float set/get `0x10d4bf0` / `0x10d4be8` |
| `GuiFillRect` (`11GuiFillRect`, vtable `0x1eb5880`) | `0x10cde1c(w, c)`, 24 callers: 3 bytes to `+0x240`, clears the colour name, alpha byte forced to 255 | `alpha` attribute in the `.gui` (`OMP_GAME_MESSAGE_FRAME` uses 0.5); its field was not traced |

The draw `0x10d4940` reads `+0x2dc/+0x2e0/+0x2e4` and `+0x2d8` every frame,
so the setters take effect at the next frame with no relayout. **Byte
order:** `c` = `0x00BBGGRR` (red in the low byte). That is the reverse of
`HudImage`'s `0xRRGGBB` (§3), so a shared class colour table needs one of
the two orders swapped.

**Recommendation: `GuiImageWithColor`.** Colour and alpha are both known,
and it can start invisible with `a="0"`. Image: a white PNG. The game data
has `online_multiplayer/white_lozenge_big.png` (55 × 42, white, used by
`OMP_TIMEOUT_FRAME` with `mode="STRETCHED_PARALLELOGRAM"`), which gives a
short rounded bar. A round dot needs a new PNG (asset update).

### Layout: the `.gui` format can do it (verified)

- Anchors: `BottomCenter`, `BottomLeft` and `BottomRight` exist and are used
  (`REPLAY_CONTROL_BAR` is `BottomCenter`; `OMP_GAME_MESSAGE_FRAME` is
  `BottomLeft`, full width).
- Width: `widthRel` = fraction of the parent; `screenWidthRel` /
  `screenHeightRel` = fraction of the screen (used by `ANIM_FADEIN`'s fill).
  So "50 % of the screen wide, 1.5 % high, on the bottom edge" fits every
  aspect ratio.
- Safe area: `yBottomSafeRel` and `safeClampX` keep it off a cut-out or
  rounded corners (flags above; none of the in-race layouts uses them).
- **No hidden-at-start attribute.** The generic widget loaders
  (`0x10baa6c`, `0x10c07e8`, `0x10c235c`) read only `id`, `id_string`,
  `type`, the touch padding and add-ons. Widgets start visible.
- **Touches:** only widgets with `consumeTouches="true"` (the buttons) take
  touches. Plain components and images cover the whole screen in this
  layout (`FRAME`, `REPLAY_FRAME`, `PARTY_PLAY_FRAME`) and the pedals still
  work, so a bar of plain widgets doesn't block the pedals (inferred).

Proposed layout (game data, next to `PRR_FLAGS` inside `FRAME`, outside
the screen-scaled `GuiFillFrame`):

```
GuiComponent PRR_REAR         BottomCenter/BottomCenter, x 0, y 0,
                              width 0.5 (screenWidthRel), height 0.015
                              (screenHeightRel), yBottomSafeRel
  GuiImageWithColor PRR_REAR_MARK  image white_lozenge_big.png (or a dot PNG),
                              r/g/b 255, a 0, BottomCenter/BottomCenter,
                              x 0 (xRel), width 0.04 (widthRel), height 1
```

The names are proposals. `PRR_REAR` itself draws nothing.

### Bottom edge space

| View / control | What is at the bottom edge |
|---|---|
| Bonnet, bumper, cockpit (`bump_`) | Nothing. The HUD is in the top half (§4). `camera-fov40-hud.jpg` (cockpit) shows the dashboard there |
| Chase (`ext_`) | The HUD sits around the car in the lower middle. No plane is known to reach the edge (the `ext_` projection isn't worked out, §4). **To check on a screenshot** |
| Tilt A / B / C | Pedal areas are invisible (whole screen, halves or thirds). The pedal icons start at (0.88 W, 0.73 H) and (0.15 W, 0.80 H) and follow the finger |
| Wheel A / B, Buttons | Steering on the left half or in side strips; gas on the right (Wheel B: bottom third of the right half). The thumbs rest low in the corners |
| OMP | EA's `OMP_GAME_MESSAGE_FRAME` (bottom 7 %, full width, 3–5 s, §5b) would cover the bar while a message shows. Not known whether that screen draws over `InGameScreen` |

So keep the bar off the corners: **x 25–75 %**, a thumb's width in from
the pedal icons. It only displays, so a thumb over it hides the marker but
doesn't break the controls.

### From car to marker (design, inferred)

Per car the radar loop already has `right` and `ahead` (player frame,
`car-positions.md` §2a) and the P7 "will pass" test (faster class closing,
or lapping). For the rear indicator:

1. **Choose:** among cars with P7 true and `ahead < 0` (behind), keep the
   one with the smallest gap (seconds, as P7) or distance². About 6–10
   instructions inside the loop.
2. **Side, without trig:** `s = right / (|right| + |ahead|)`, in −1..+1.
   s = 0 means straight behind (centre), ±1 means level with the player at
   the side (bar ends). Right is positive, so a car coming up on the right
   shows on the right half. s goes the same way as the angle but isn't
   linear in it, which a marker doesn't need. 4 FP instructions.
3. **Place:** `x = s × (0.5 − mark_w / 2)`; store `+0x198`; `0x10ba9f4(w, 0, 1)`.
4. **Tint:** class → `0x00BBGGRR` from the colour table (P4); call
   `0x10d4b0c` only when the class changes.
5. **Fade (optional):** alpha from the gap, e.g. 255 at ≤ 1 s and 0 at N s,
   `0x10d4c10`. With no candidate, alpha 0 (or Hide).
6. **Find the widget once per race:** `[game+0x10558]` → vfunc `+0x30`
   ("PRR_REAR_MARK"), cached together with the `InGameScreen` pointer
   (the screen is created again for every race, §5b). Shared with
   `PRR_FLAG_BLUE`'s lookup.

| Part | Instructions |
|---|---|
| Choose the nearest passing car (in the radar loop) | ~8 |
| Look up and cache the widget, check the screen pointer | ~12 + 16-byte name |
| Side `s`, scale, store, relayout call | ~10 |
| Colour on class change | ~6 |
| Alpha (fade or 0 when there's no car) | ~8 |
| Register save, gate shared with the radar | ~8 |
| **Total** | **~50 (≈ 200–250 bytes)** |

### Open (rear indicator)

- Chase view: whether any `ext_` plane reaches the bottom edge (a
  screenshot answers it).
- Whether `P2PMultiplayerInGameScreen` (and its message bar) draws over
  `InGameScreen` in OMP.
- How `x` with `xRel` and `BottomCenter` lands on screen (offset from the
  centre is assumed); a test layout settles it.
- `GuiFillRect`'s alpha field (only needed if the marker is a fill rect).
- Design (Tom): the bar's width (25–75 % proposed), dot or short bar, fade
  with the gap or not, and whether it shows only beyond the radar's range or
  always (#1519 open question 0).

## 6. Cost and sites

**Planned sites (`tools/rr3_patch_sites.py find`, 2026-12-07): all free.**

| Range | Use |
|---|---|
| `0xf52884`..`0xf53074` | base constructor (minimap range at `0xf52928`) |
| `0xf53a04`..`0xf53a80` | minimap load |
| `0xf5446c`..`0xf544ec` | draw wrapper (OMP check, "only when close") |
| `0xf59cd8`..`0xf5b924` | HudMinimap (range, track skip, marker loop) |
| `0xf64ae4`..`0xf64dc0` | HudWrongWay (pattern for the blue flag) |
| `0xf6ed90`..`0xf6f630`, `0xf6f8f4`..`0xf6f978` | StandardHud constructor / race start (new HudImages) |
| `0x12f1df4`..`0x12f1e1c` | minimap getter |
| `0xd9ddb0`..`0xd9f168` | Display menu: only `0xd9de84` and `0xd9e298` are taken (`rr3_gearbox.py` v2/v3 `switch`); the Map Display code (`0xd9efd4`, `0xd9de94`) is free |

**Caves (`tools/rr3_patch_sites.py caves --kind code`):** free space is
324 bytes (`0x987ec0`), 208 (`0x1151bf4`), 188 (`0xfeea50`), and 24 bytes or
less in each of the others: about 850 bytes, not contiguous.

**Size estimate (inferred, no code written):**

| Part | Instructions | Bytes |
|---|---|---|
| Range + track skip + rectangle size | in place, ~4 changed words | 0 cave |
| Asymmetric range (two translates) | ~12 | ~50 |
| Marker loop per class colour (2–4 colours, class lookup from #1521) | ~80–120 | ~320–480 |
| "Only when close" + OMP check in `0xf5446c` | ~30 | ~120 |
| Side warnings (two tinted quads) | ~40 | ~160 |
| Blue flag HudImage (create, timer, draw) + path string | ~60 + 24 | ~270 |
| **Total** | | **~900–1100** |

That is more than the largest free cave. A patch will need a **new cave**
(an unreferenced function like the existing caves) or must be split across
three caves, which is harder to keep track of.

## Open

- Bumper and cockpit views: assumed to use `bump_` like the bonnet view;
  not seen in game. The `ext_` set's exact projection.
- Whether world units are metres (#1521).
- `settings+0x8c` / `+0x8e` override: who sets it.
- Which item ids beyond 0 map to which plane (the order above is inferred).
- Which code fills the `message` plane, and whether a PRR text could use
  it.
