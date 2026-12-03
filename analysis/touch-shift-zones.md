# Touch shift zones: how race touch controls work (research, 2026-11-19)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static reading of the develified lib (md5 0e8cc145c5a8b5d9e8ee9a4cb9483793,
arm64). Nothing tested in game. **C** = confirmed from code, **I** = inferred.

Naming used below: `G` = the game's main object, `G = *(void**)0x1fb2688`
(GOT 0x1f6d5d8, R_AARCH64_RELATIVE → 0x1fb2688). Settings `S = G + 0x10ca4`.
Screen object `SCR = *(void**)0x1fb5c10` (GOT 0x1f6df18 → the variable
0x1fb5c10, which points to the object; corrected 2026-11-25, §3).

**Status (Tom, 2026-11-19):** manual gearbox for touch players is **not in b59**;
it stays open for the next build. Decided so far: v1 = a Settings switch
(Display › HUD, PhilouFox's `DisplayMenu.gui` layout) + invisible shift
zones for the four tilt modes, player's car only (AI keeps automatic); v2 =
drag-race paddles drawn on screen. Zone layouts (screen fractions):
Tilt A and Tilt C / C flipped: a right strip x 80–100%, upshift y 0–50%,
downshift y 50–100%; Tilt B: upshift x 29–71% y 42–70%, downshift x 29–71%
y 70–98%. Open: Tilt C keeps the game's 2/3–1/3 split or becomes halves;
Tilt B zones over the full-height pedal halves. Background:
[manual-transmission.md](manual-transmission.md),
[philoufox-lib.md](philoufox-lib.md) (v15j). Design issue: #955.

**Built (2026-11-24):** `tools/mods/rr3_gearbox.py` v1 (parts `switch`,
`zones`, `mode`, `gui`; [docs/gearbox.md](../docs/gearbox.md)) uses the
recommended hook below (Option A, `0xb1db08`) and the mode write at
`0xc294b0`; v2 also the mode test at `0xc29378` (v1, in b61-stable, did
nothing: see the correction under "Mode 2 for the player"). Tilt C keeps
2/3 brake + 1/3 gas (Tom). v2: emulator checks only; not tested in game.

## 1. Control-method enum (C)

Menu table built at 0xd70744 (entries `{int method; name; desc; int flipped}`),
icons picked by jump table at 0xd70934:

| int | GAMETEXT | Menu name / icon | flipped |
|---|---|---|---|
| 0 | CONTROL_METHOD_AUTO | **Tilt A** (control_method_a) | 0 |
| 2 | CONTROL_METHOD_MANUAL | **Tilt B** (control_method_b) | 0 |
| 8 | MANUAL_VERTICAL | **Tilt C** (control_method_tilt_c) | 0 |
| 9 | MANUAL_VERTICAL_FLIPPED | **Tilt C (Flipped)** (tilt_c_flipped) | 0 |
| 6 | TOUCH_WHEEL_STEER (+_FLIPPED) | Wheel A (control_method_c / c_flipped) | 0 / 1 |
| 7 | TOUCH_WHEEL_STEER_MANUAL (+_FLIPPED) | Wheel B (control_method_d / d_flipped) | 0 / 1 |
| 5 | TOUCH_STEER | Buttons (control_method_e) | -1 |
| 1, 3, 4, 10 | not in the touch menu (1/3/4 gamepad-ish icons; 10 = gamepad path, see §2) | | |

Tilt C flipped is its own method 9 (flipped byte 0), not "8 + controlsFlipped".
`IsTiltMethod(m)` exists: **0x12f0ee0** `m<=9 && (0x305>>m)&1` → {0,2,8,9}.

Reading it in race code (C):

- `0x10b2c04` **GetControlMethod()** (no args): `S = G+0x10ca4`, then
  0x12f1eb8: `return S[+0x9c] != -1 ? S[+0x9c] : S[+0x14]` (+0x9c = override,
  set by 0x10b2b74 / 0x12f1eec, e.g. gamepad). Clobbers x0, x8, x9 only.
  48 callers, incl. the per-frame dispatcher 0xb14454 and touch-begin 0xb1db1c.
- `0x10b2c28` raw `S[+0x14]` (menus).
- controlsFlipped `S[+0x18]` (byte) is read by the layout code at 0x10b21a4
  (`ldrb w8, [x20, #0x18]`, x20 = S).
- Setter 0x10b2048(_, method, flipped, apply) → 0x12f1edc (stores +0x14/+0x18),
  then, if no override, **ApplyControlLayout 0x10b20c8**.

## 2. Who decides brake / gas, and where the areas come from (C)

Three layers:

**a) Areas = GuiComponents with relative rects.** `G+0x10578` = brake widget,
`G+0x10580` = accel widget, `G+0x10588` = third widget (steer-wheel half on
Wheel A/B). ApplyControlLayout 0x10b20c8 copies, per method, a rect from a
static table `T = 0x1fa18e0 + method*0x60 + k*0x20` (k=0 brake, 1 accel, 2
third) into the component transform: +0x198 x, +0x19c y, +0x1a0 w, +0x1a4 h,
+0x1a8 flags (0xf000f = all four relative), +0x1ac. If flipped: `x = 1-x-w`.
Proof that +0x198.. is the hit rect: 0x10bef70 (touch → local coords)
subtracts +0x198/+0x19c and divides by +0x1a0/+0x1a4.

```
10b2158  ... x23 = 0x1fa1890 + method*0x60
10b2190  ldp  s0, s1, [x23, #0x50]   ; x, y   (brake rect)
10b21a0  ldr  s2, [x23, #0x58]       ; w
10b21a4  ldrb w8, [x20, #0x18]       ; controlsFlipped
10b21b8  fcsel s0, s0, s3, eq        ; s3 = 1-x-w
10b21c8  str  s1, [x0, #0x19c] ; str s2,[x0,#0x1a0] ; str s0,[x0,#0x198]
```

Table built once (static guard 0x1fa18a0) at 0x10b272c..0x10b2b5c from
16-byte rodata literals:

| method | k0 = brake (x,y,w,h) | k1 = accel | k2 |
|---|---|---|---|
| 0 Tilt A | **(0,0,1,1)** full screen ← 0x388b70, `ldr q3` @0x10b2744, stored @0x10b27e8 | (-100,-100,1,1) off | off |
| 2 Tilt B | **(0,0,0.5,1)** left half ← 0x38c080 | **(0.5,0,0.5,1)** right half ← 0x38c7a0 | off |
| 8 Tilt C | **(0,0,1,0.667)** top 2/3 ← 0x38b1b0, `ldr q1` @0x10b2a40, stored @0x10b2a58 | **(0,0.667,1,0.333)** bottom 1/3 ← 0x388c50, `ldr q2` @0x10b2a68, stored @0x10b2a80 | off |
| 9 Tilt C fl. | (0,0.667,1,0.333) bottom (same q2, @0x10b2ab8) | (0,0,1,0.667) top (same q1, @0x10b2ad4) | off |
| 5 Buttons | (0.1875,0,0.625,1) | (0,0,0.1875,1) | (0.8125,0,0.1875,1) |
| 6 Wheel A | (0.5,0,0.5,1) | off | (0,0,0.5,1) |
| 7 Wheel B | (0.5,0,0.5,0.667) | (0.5,0.667,0.5,0.333) | (0,0,0.5,1) |
| 4 | (0,0,1,1) (same q3) | off | off |

Corrections to the brief: **Tilt C is not halves: brake = top 2/3, gas =
bottom 1/3** (C). **Tilt B pedals are full-height halves** (left = brake,
right = gas), not corner pedals: the corner icons are only drawn where the
pedal is (default icon positions from 0x10b234c: gas (0.88W,0.73H), brake
(0.15W,0.80H); the icon then follows the finger, 0xb13594). So Tom's Tilt B
middle zones **do overlap both pedals**.

**b) Touch begin assigns a touch to a widget.** Game-state dispatcher
0x10b2d70 (state `G+0x1b18 == 1`) → **OnTouchBegin 0xb1da64(G, touch)**:
1. calls every listener in vector `G+0x10560..0x10568` (drag race registers
   its paddle handler here, 0x100fb94; removes it at 0x1010724);
2. GUI hit test `0x14a2988(G+0x10590, touch, 1)` (root component at
   manager+0x468, picks the topmost component) → hit at `[G+0x10610]`;
3. `0xb1db08 ldr x21, [x23, #0xb0]` (x23 = G+0x10560 → hit widget);
   `cbz x21` → skip; else store it in a free **slot** (3 slots: id at
   `G+0x10b10+n*0x18`, widget at `G+0x10b20+n*0x18`, x at `G+0x10b58+4n`,
   y at `G+0x10b64+4n`), with special rules for Buttons (5)/method 4.
4. then other managers `[G+0x10ba0]`, `[G+0x10b70]`, `[G+0x10d88]` vt+0x88.

Touch record: +0 id, **+0xc x, +0x10 y** (ints, pixels; `ldp w25, w24,
[x1, #0xc]` at 0xb1da90). Touch move 0xb1de70 does not re-assign slots;
touch end 0xb1deec frees the slot.

**c) Per frame, slots → pedal bits.** **UpdateTouchControls 0xb143fc(G, dt)**
(called from the race update at 0xb16580 when car0 flags +0x459/+0x45a):
jump table 0x4b7f02 on GetControlMethod():

| method | function |
|---|---|
| 0 Tilt A | 0xb13964: start with 1 (auto-accel); a slot holding the brake widget (`[G+0x10578]`) → 2 |
| 2, 8, 9 Tilt B/C | 0xb134bc: slot == accel widget → 1 (and +0x10 if HUD element 6 is touched, via the touch list), slot == brake → 2 |
| 1 / 3 / 5 / 6 / 7 / 10 | 0xb131b0 / 0xb137f0 / 0xb13bd8 / 0xb13ef8 / 0xb14098 / 0xf1c404 (G+0x10d90) |

Result stored at **0xb14594 `str w21, [x23]`** (x23 = G+0x52e4), then pedals
ramp: bit 1 (|0x40000) → accel value `G+0x10498`, bit 2 (|0x1000000) → brake
`G+0x1049c`, 0..0x1fe, by `dt` per frame.

### Minimal patches for "end at x = 80%"

Option A (recommended, see §4): don't touch the rects; drop zone touches in
OnTouchBegin. Effective result: Tilt A brake = x < 80% (zones cover the whole
right strip); Tilt C halves/thirds stop at 80%; Tilt B pedals = their halves
minus the middle zones.

Option B (rect edit, only if wanted): no rodata literal (0,0,0.8,1) or
(…,0.8,…) exists (searched; only (0,0,1,0.5) at 0x38a340). Put 16-byte
literals in a code cave (16-aligned) and repoint adrp+ldr pairs whose base
register is used only for that load:
- Tilt A: 0x10b2738 `adrp x12,#0x388000` + 0x10b2744 `ldr q3,[x12,#0xb70]`
  → (0,0,0.8,1). Also changes method 4's k0 (same q3, 0x10b28c8); method 4 is
  not in the touch menu.
- Tilt C/C fl.: 0x10b2a04 `adrp x13,#0x38b000` + 0x10b2a40 `ldr q1,[x13,#0x1b0]`
  → brake top; 0x10b2a64 `adrp x12,#0x388000` + 0x10b2a68 `ldr q2,[x12,#0xc50]`
  → gas bottom. Each literal feeds both 8 and 9 (swapped), so 2 literals cover
  both: e.g. (0,0,0.8,0.5) and (0,0.5,0.8,0.5) for halves at 80%.
- Tilt B: cannot be done this way cheaply: q1 (0,0,0.5,1) also feeds Wheel A/B's
  steering half (0x10b29d4, 0x10b2a34); the stores would need patching one by one.
- With controlsFlipped = 1 the 80% cut mirrors to the left (x' = 1-x-w). The
  menu always writes flipped 0 for tilt methods, but the byte is not checked.
- The table is built once per process; ApplyControlLayout reapplies it.

## 3. Screen size (C)

**Correction (2026-11-25, b61-stable test):** GOT 0x1f6df18 holds the
address of the variable 0x1fb5c10, which points to the screen object; W/H
are at that object's +8/+0xc (`ldr x8,[x8]` at 0x10b22f4 and 0x13b9150).
This section first read them at 0x1fb5c10+8, one load short; gearbox v1
copied that and its zones never matched. The touch input converts raw
touches with the same object (0x13b9160 → 0x11c0950), so touch x/y and
W/H share one space.

`SCR = *(void**)0x1fb5c10` (GOT 0x1f6df18): **+8 = width, +0xc = height** (ints,
pixels). Used for the default pedal-icon positions in ApplyControlLayout
(0x10b22e8.., e.g. `ldr w9,[x8,#8]; mul #0x58; /100` → 0.88·W) which are then
overwritten by slot touch x/y (0xb13594) — so touch coords and SCR use the
same pixel space (I, strong). Also viewport `ldp w3, w4, [x0, #8]` at
0xb19db0.

```
adrp x8, 0x1f6d000 ; ldr x8, [x8, #0xf18] ; ldr x8, [x8] ; ldp w10, w11, [x8, #8]  ; W, H
```

## 4. Hook point

### Recommended: OnTouchBegin, 0xb1db08 (C for registers)

Replace `0xb1db08 f55a40f9 ldr x21, [x23, #0xb0]` with `bl CAVE`.
At that point: x20 = G, x19 = touch record, **w25 = touch x, w24 = touch y**,
x23 = G+0x10560 (`[x23]`/`[x23+8]` = listener vector, `[x23+0x18]` brake
widget, `[x23+0x20]` accel widget, `[x23+0xb0]` hit), x30 already saved by
the prologue. Live after return: x19, x20, x23, x24, x25 (callee-saved) and
x21 (= result); x0–x18 are dead (reloaded before use). The cave must keep
x19–x28 except x21.

This is a new-press event, so no previous-frame state is needed (the drag
race needs +0x220/+0x224 because it polls). Setting x21 = 0 makes the touch
skip slot assignment (`cbz x21, 0xb1ddf0`) → no brake/gas for that finger,
while the later managers (0x10ba0/0x10b70/0x10d88) still get the touch.

Cave sketch (not built):

```
CAVE:  ldr  x21, [x23, #0xb0]          ; original instruction
       cbz  x21, 1f                    ; nothing hit → can still be a zone
       ldp  x9, x10, [x23, #0x18]      ; brake, accel widgets
       cmp  x21, x9 ; ccmp x21, x10, #4, ne ; b.ne ret0   ; other widget: leave
1:     ldp  x9, x10, [x23]             ; drag race listener registered?
       cmp  x9, x10 ; b.ne ret0
       stp  x29, x30, [sp, #-16]!
       bl   0x10b2c04                  ; method
       bl   0x12f0ee0 ; tbz w0, #0, out          ; tilt methods only
       (reload method) ; load W,H from SCR
       zone test on w25/w24:
         method 2  : 0.29W<=x<0.71W ; up 0.42H<=y<0.70H ; down 0.70H<=y<0.98H
         0, 8, 9   : x>=0.8W        ; up y<0.5H         ; down y>=0.5H
       not in zone → out
       ldr x9, [x20, #0x5508] ; cbz x9, consume   ; car 0 = player (I)
       ldr x0, [x9, #0x450]   ; cbz x0, consume   ; transmission
       ldr w8, [x0, #0x2a0] ; cmp w8, #2 ; b.ne consume   ; only in manual mode
       ldp w8, w9, [x0, #0x2c] .. optional: skip if gear(+0x2c) != requested(+0x54)
       up  : ldp w8, w9, [x0, #0x28] ; sub w8, w8, #1 ; cmp w9, w8 ; b.ge consume
             mov w1, #1 ; bl 0x15a7df0
       down: copy 0xc29588..0xc295dc (gear==-1 → no; rpm in gear-1 via
             0x15a6e8c → 0x15a5a18(tr,gear,0) → 0x15a4d64(tr,gear-1,s0,0);
             allow if s0 < [tr+0xa4]) ; mov w1, #-1 ; bl 0x15a7df0
consume: mov x21, xzr
out:   ldp x29, x30, [sp], #16
ret0:  ret
```

ChangeGear 0x15a7df0(tr, delta): +delta on +0x54, clamp -1..count-1, sets
+0x2a4; returns early if `[[tr+0x18]+0x10]` (C).

### Mode 2 for the player (needed, else ChangeGear is undone by the auto box)

0xc294ac/0xc294b0 (`ldr x8,[x19,#0x450] ; str wzr,[x8,#0x2a0]`, car input
update, x19 = car) runs every frame when actions 0x22/0x23 are unbound.

**Correction (2026-11-25, b61-stable test):** only when the mode is
already non-zero. The update reads the mode at 0xc29378 and leaves at
0xc2937c (`cbz w8, 0xc294b4`) when it is 0, so a car that starts in Auto
never reaches 0xc294ac. A hook at 0xc294b0 alone never sets manual
(gearbox v1); v2 also sets 2 at 0xc29378 (docs/details/gearbox-details.md
§5.4).
Replace the two instructions by `bl CAVE2 ; nop`, CAVE2:
`x8=[x19+0x450]; w9 = IsTiltMethod(GetControlMethod()) ? 2 : 0;
str w9,[x8,#0x2a0]; ret` (x30 saved by 0xc28fc0's frame; c294b4 reloads x8).
Without the method test, Wheel/Buttons players would be stuck in gear.

### Per-frame alternative (as asked; not recommended)

UpdateTouchControls 0xb143fc: replace **0xb14594 `str w21, [x23]`** with
`bl CAVE` (cave does the store first). Registers: x20 = G, w19 = dt,
x21 = pedal bitmask, x22 = G+0x10498, x23 = G+0x52e4; touch list
`[x20+0x450]..[x20+0x458]` (0x20-byte records, x +0xc, y +0x10); car
`[x20+0x5508]`; method via `bl 0x10b2c04` (not in a register any more).
x0–x18 dead after it (b14598 reloads). Reached for methods 0–10 (not >10)
and skipped when `G+0x1ada` != 0 (early ret at 0xb14418). Drawbacks: needs a
writable byte for "pressed last frame" (none known), and cannot keep zone
touches off the pedals (slots are assigned at touch begin).

## 5. Double effects (C/I)

- Tilt steering is the accelerometer: no touch steering in 0, 2, 8, 9 (C,
  dispatch table). Touch steering only in 5, 6, 7, which keep automatic.
- Without filtering, a zone touch also presses a pedal: Tilt A brake (full
  screen), Tilt B brake/gas (halves), Tilt C brake/gas. Option A's x21 = 0
  removes that; nothing else reads the slot for that finger.
- Tilt B/C: while the gas slot is held, 0xb134bc hit-tests **HUD element 6**
  (`0xdf61c0(G+0x10558, 6)`, vt+0x38) against every touch in the list → bit
  0x10 (meaning unknown, also set by gamepad actions at input+0x24/+0x44). A
  zone touch on top of that element would set 0x10 too (I).

## 6. What could break

- **HUD buttons in the zones:** the cave leaves a touch alone when the hit is
  a non-pedal component of the controls manager (G+0x10590). Buttons in the
  other managers (G+0x10ba0, G+0x10b70, G+0x10d88) get the touch after; the
  zone shift would fire too if such a button lies in a zone. Not traced which
  manager holds pause / camera / mirror buttons. Test in game.
- **Multi-touch:** 3 pedal slots (G+0x10b10, stride 0x18). Zone touches take
  none. No cap seen on the touch list itself.
- **Drag race:** registers its listener in `G+0x10560` (0x100fb94), sets mode
  2 on its cars (0x100f12c) and polls its own paddles; the cave skips when that
  vector is non-empty (I: only drag race was seen adding to it). Layout code
  also hides all three pedal widgets when `G+0x10c78 == 0xd` (0x10b214c →
  0x10b230c; mode 0xd not identified, possibly drag race).
- **Player car = car 0** `[G+0x5508]` (stride 0xaa0) (I: the touch dispatcher
  reads car 0's flags at 0xb145a0 and 0xb16554). Index `G+0x54f0` is another
  "current car" (camera/spectate?) used by the pause code.
- **Thread:** touch begin is called from the game-state dispatcher; ChangeGear
  only writes the transmission fields (I: same thread as race update, not checked).
- **Reverse / standing start / neutral:** downshift from 1st goes to neutral
  (-1) as in the input code; no reverse through ChangeGear. Open (also in
  analysis/manual-transmission.md).

## Patch sites checked

`tools/rr3_patch_sites.py find` → free: 0xb1db08, 0xc294ac..0xc294b4,
0xb14594, 0x10b2740..0x10b2b60, 0xb1da64..0xb1de60. Largest free cave:
0xfed7c4..0xfede6c (1704 bytes).

## Open points

1. Tom said Tilt C is halves; the code says 2/3 brake / 1/3 gas. Keep, or
   switch to halves with Option B?
2. Tilt B zones overlap both full-height pedal halves; Option A carves them out.
   OK with Tom?
3. Which manager holds the pause/HUD buttons, and whether any sit in the right
   strip (Tilt A/C) or the middle (Tilt B).
4. HUD element 6 / bit 0x10: what it is.
5. Drag race detection: listener vector vs `G+0x10c78 == 0xd`.
6. Car 0 = local player in every mode (OMP, replays)?
