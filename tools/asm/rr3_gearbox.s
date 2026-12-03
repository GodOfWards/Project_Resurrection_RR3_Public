// New code for tools/mods/rr3_gearbox.py v3 (`gearbox@v3`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #955.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// Manual gearbox for touch players. Based on PhilouFox's mod (Discord,
// 2026-11-19); re-made by Project Resurrection.
// Research: analysis/touch-shift-zones.md, analysis/manual-transmission.md.
//
// v2 (2026-11-25): v1 never set manual. The input update reads the mode
// at 0xc29378 and skips to 0xc294b4 when it is 0, so v1's write at
// 0xc294b0 was never reached by a car that starts in Auto (all of them).
// v2 adds gb_mode_pre there (b61-stable test, issue #955). v1 also read
// the screen size one pointer short (GOT 0x1f6df18 holds the address of
// the screen pointer, not of the screen), so its zones never matched.
// v3 (2026-11-28): v2 put every car that runs the input update in manual,
// AI cars included (they don't leave at 0xc29344: that exit is for cars
// driven by an input callback), so the bots never shifted and couldn't
// move (b62-stable). want_mode now answers 2 for car 0 only.
//
// .text at CAVE (rr3_gearbox.py; v3 CAVE_V3): the last bytes of the
// unreferenced SIMD routine 0x11517a4..0x1152138 (tables/lib-code-caves.csv;
// requires nothing), ending at 0x1152138. omp-leaguecard uses its start
// (v6: 0x11517a4..0x1151a50);
// the gap between is left for it to grow.
//
// The flag (Settings > Display > HUD > Transmission):
//   kept in the value of the debug tweakable 0x267
//   (TWEAKABLE_TRANSMISSION_REPORTING), a writable int inside the
//   tweakables object: [[GOT 0x1f6d670]] + 0x12088, reached through its
//   value pointer at +0x12090 as the game does. Bit 31 = the file was read,
//   bit 0 = manual. The game's one reader (0x15a5260, transmission setup)
//   logs a gear report when the value is >= 1; with bit 31 set the value is
//   negative, so the report stays off as in develified. 0 (the start value)
//   means "not read yet": the first user reads files/doc/gearbox.dat.
//
// files/doc/gearbox.dat, little-endian, 12 bytes:
//   +0 magic "RRGB", +4 version (1), +8 manual (0 Auto, 1 Manual).
//   No file, a short file or another magic reads as Auto.
//
// Hooks (rr3_gearbox.py writes them):
//   switch  0xd9de84 bl 0x1084230 -> bl gb_setup      (Display screen setup)
//           0xd9e298 ldr w1,[x0,#0x34] -> b gb_handler (its button handler)
//   zones   0xb1db08 ldr x21,[x23,#0xb0] -> bl gb_zones (OnTouchBegin)
//   mode    0xc29378 ldr w8,[x8,#0x2a0] -> bl gb_mode_pre (car input update)
//           0xc294b0 str wzr,[x8,#0x2a0] -> bl gb_mode  (the same, later)
//
// Build (prints the words the tool embeds; the test rebuilds it):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_gearbox.s -o g.o
//   ld.lld -Ttext=0x1151cf0 --defsym=GOT_PAGE=0x1f6d000 \
//     --defsym=GOT2_PAGE=0x1f71000 --defsym=SET_SWITCH=0x1084230 \
//     --defsym=DYNCAST=0x1e17c80 --defsym=GET_METHOD=0x10b2c04 \
//     --defsym=IS_TILT=0x12f0ee0 --defsym=CHANGE_GEAR=0x15a7df0 \
//     --defsym=RPM_A=0x15a6e8c --defsym=RPM_B=0x15a5a18 \
//     --defsym=RPM_C=0x15a4d64 --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FWRITE=0x1e17d80 --defsym=FREAD=0x1e17ea0 \
//     --defsym=FCLOSE=0x1e17cf0 --defsym=MODE_W=0x404cda \
//     --defsym=MODE_R=0x42e7fe --defsym=HANDLER_DONE=0xd9e590 \
//     --defsym=HANDLER_BACK=0xd9e29c -e gb_setup -o g.elf g.o
//   llvm-objcopy -O binary --only-section=.text g.elf g.bin

    .set SWITCH_ID, 0x520aea0e      // SWITCH_MANUAL_GEARBOX (DisplayMenu.gui)

    .text
// ------------------------------------------------------------- gb_setup
// 0xd9de84: the Display screen's setup sets each switch from its setting
// with 0x1084230(switch, state, 0); this one sets [x19+0x2d0]. Do it,
// then find our switch (the screen's find-by-id, vtable +0x28, then the
// dynamic_cast to GuiSwitch the screen's own constructor does at 0xd9d698)
// and set it from the flag. No switch (EA's DisplayMenu.gui): nothing.
// x19 = the screen (kept); x20 is the caller's scratch (saved here).
    .globl gb_setup
gb_setup:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x20, [sp, #0x10]
    bl   SET_SWITCH                 // the original call
    ldr  x8, [x19]
    ldr  x8, [x8, #0x28]            // screen->find(id, 0, 0)
    mov  x0, x19
    movz w1, #(SWITCH_ID & 0xffff)
    movk w1, #(SWITCH_ID >> 16), lsl #16
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, 9f
    bl   as_switch
    cbz  x0, 9f
    mov  x20, x0
    bl   gb_flag
    mov  w1, w0
    mov  x0, x20
    mov  w2, wzr
    bl   SET_SWITCH
9:  ldr  x20, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// ----------------------------------------------------------- gb_handler
// 0xd9e298 (b, not bl): the screen's button handler 0xd9e25c(screen,
// event w20, widget), after its dynamic_cast (x0 = the component, not
// NULL). Its frame saved x19, x20, x29, x30; 0xd9e590 restores them and
// returns. A tap on our switch (event 3, the one the other switches use)
// stores its new state (+0x2a1) and writes the file; anything else goes
// on at 0xd9e29c with the original instruction done.
gb_handler:
    ldr  w1, [x0, #0x34]            // the original instruction: widget id
    movz w9, #(SWITCH_ID & 0xffff)
    movk w9, #(SWITCH_ID >> 16), lsl #16
    cmp  w1, w9
    ccmp w20, #3, #0, eq
    b.eq 2f
    b    HANDLER_BACK               // not ours (b.ne can't reach 0xd9e29c)
2:  bl   as_switch
    cbz  x0, 1f
    ldrb w0, [x0, #0x2a1]           // the switch's new state: 1 = Manual
    bl   gb_set
1:  b    HANDLER_DONE

// x0 = a GuiComponent -> x0 = it as a GuiSwitch, or NULL
// (__dynamic_cast with the screen's own type pair, as 0xd9d698).
as_switch:
    adrp x1, GOT_PAGE
    ldr  x1, [x1, #0xc98]
    adrp x2, GOT2_PAGE
    ldr  x2, [x2, #0x790]
    mov  x3, xzr
    b    DYNCAST

// -------------------------------------------------------------- gb_mode
// The car input update 0xc29310(car, dt) runs for every car of the race
// (0xb156e8: 0xc28338 for each slot of [G+0x5508], 0xaa0 apart), AI cars
// too; only a car driven by an input callback ([car+0x45d], set at
// 0xc2da40: replays, remote players) leaves at 0xc29344. x19 = the car.
// It reads the transmission mode at 0xc29378 and, when it is 0
// (automatic), skips everything to 0xc294b4. Otherwise, when input actions
// 0x22/0x23 have no binding (touch), it writes mode 0 at 0xc294b0 every
// frame. So the mode is set in both places: gb_mode_pre makes it 2 before
// the test, gb_mode keeps it 2 instead of writing 0.

// x0 = a car -> w0 = the mode it should have: 2 (manual) for car 0
// ([G+0x5508], the car the touch controls drive; G = *[GOT 0x1f6d5d8], as
// GetControlMethod loads it) with the flag on and a tilt control method
// (IsTiltMethod 0x12f0ee0: 0, 2, 8, 9); else 0 (AI cars: always 0).
want_mode:
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0x5d8]           // &G
    ldr  x8, [x8]                   // G
    cbz  x8, 8f
    ldr  x8, [x8, #0x5508]          // car 0
    cmp  x8, x0
    b.ne 8f
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   gb_flag
    cbz  w0, 1f
    bl   GET_METHOD
    bl   IS_TILT
    lsl  w0, w0, #1                 // 2 or 0
1:  ldp  x29, x30, [sp], #0x10
    ret
8:  mov  w0, wzr
    ret

// 0xc29378 (ldr w8, [x8, #0x2a0]; x8 = the transmission, not NULL):
// with Manual, store 2 first; w8 = the mode (the original load). Without
// Manual nothing changes: develified's 0, or a mode the game set.
// x0..x18 are free here (0xc29380 sets x0; nothing else is live).
    .globl gb_mode_pre
gb_mode_pre:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x8, [sp, #0x10]
    mov  x0, x19                    // the car
    bl   want_mode
    ldr  x8, [sp, #0x10]
    cbz  w0, 1f
    str  w0, [x8, #0x2a0]
1:  ldr  w8, [x8, #0x2a0]           // the original instruction
    ldp  x29, x30, [sp], #0x20
    ret

// 0xc294b0 (str wzr, [x8, #0x2a0]; x8 = the transmission): write 2 with
// Manual and a tilt method, else 0 as develified. x0..x18 are free here
// (0xc294b4 reloads x8).
    .globl gb_mode
gb_mode:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x8, [sp, #0x10]
    mov  x0, x19                    // the car
    bl   want_mode
    ldr  x8, [sp, #0x10]
    str  w0, [x8, #0x2a0]
    ldp  x29, x30, [sp], #0x20
    ret

// ------------------------------------------------------------- gb_zones
// 0xb1db08 in OnTouchBegin 0xb1da64 (x30 saved by its prologue):
//   x19 touch, x20 game G, x23 = G+0x10560 ([x23], [x23+8]: the drag race
//   listener vector; [x23+0x18] brake, [x23+0x20] gas widget; [x23+0xb0]
//   the hit widget), w25 = x, w24 = y (pixels).
// Out: x21 = the hit widget (the original load), or 0 for a touch in a
// shift zone (it then gets no pedal). x19..x28 other than x21 are kept.
// A touch is a zone touch when: the hit is nothing or a pedal widget, no
// drag race listener, the flag is on, the method is a tilt one and the
// point is in a zone (screen fractions, [lo, hi)):
//   Tilt B (2):        up x 29-71% y 42-70%, down x 29-71% y 70-98%
//   Tilt A, C, C fl.:  x 80-100%: up y 0-50%, down y 50-100%
// Then car 0 ([G+0x5508]) shifts once if its transmission is in mode 2,
// not reversing (car+0x80c), no shift under way (gear +0x2c == requested
// +0x54): up while gear < count-1 (+0x28); down as the car input update
// does (0xc29588..0xc295dc: not from neutral, refused if it would
// over-rev), with ChangeGear 0x15a7df0(transmission, +1/-1).
    .globl gb_zones
gb_zones:
    ldr  x21, [x23, #0xb0]          // the original instruction
    cbz  x21, 1f
    ldp  x9, x10, [x23, #0x18]      // brake, gas widgets
    cmp  x21, x9
    ccmp x21, x10, #4, ne
    b.ne 0f                         // another widget (HUD button): leave it
1:  ldp  x9, x10, [x23]
    cmp  x9, x10
    b.ne 0f                         // drag race paddles
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    stp  x26, x27, [sp, #0x10]
    str  x28, [sp, #0x20]
    bl   gb_flag
    cbz  w0, 9f
    bl   GET_METHOD
    mov  w26, w0                    // control method
    bl   IS_TILT
    cbz  w0, 9f
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0xf18]           // &screen: the variable at 0x1fb5c10
    ldr  x8, [x8]                   // the screen object (as 0x13b9150, 0x10b22f4)
    cbz  x8, 9f
    ldp  w10, w11, [x8, #8]         // width, height (pixels, the touch space)
    cmp  w10, #0
    ccmp w11, #0, #4, gt
    b.le 9f
    mov  w12, #100
    mul  w13, w25, w12              // 100 x
    mul  w14, w24, w12              // 100 y
    cmp  w26, #2
    b.ne 2f
    mov  w12, #29                   // Tilt B: the middle
    mul  w15, w10, w12
    cmp  w13, w15
    b.lt 9f
    mov  w12, #71
    mul  w15, w10, w12
    cmp  w13, w15
    b.ge 9f
    mov  w12, #42
    mul  w15, w11, w12
    cmp  w14, w15
    b.lt 9f
    mov  w12, #98
    mul  w15, w11, w12
    cmp  w14, w15
    b.ge 9f
    mov  w12, #70                   // up above 70%, down below
    b    3f
2:  mov  w12, #80                   // Tilt A / C / C flipped: right strip
    mul  w15, w10, w12
    cmp  w13, w15
    b.lt 9f
    mov  w12, #50
3:  mul  w15, w11, w12
    cmp  w14, w15
    cset w27, ge                    // 1 = down, 0 = up
    mov  x21, xzr                   // a zone touch: no pedal
    ldr  x8, [x20, #0x5508]         // car 0: the player
    cbz  x8, 9f
    ldrb w9, [x8, #0x80c]           // reversing
    cbnz w9, 9f
    ldr  x28, [x8, #0x450]          // transmission
    cbz  x28, 9f
    ldr  w9, [x28, #0x2a0]
    cmp  w9, #2                     // manual mode only
    b.ne 9f
    ldp  w9, w10, [x28, #0x28]      // gear count, gear
    ldr  w11, [x28, #0x54]          // requested gear
    cmp  w10, w11
    b.ne 9f                         // a shift is under way
    cbnz w27, 4f
    sub  w9, w9, #1                 // up
    cmp  w10, w9
    b.ge 9f
    mov  w1, #1
    b    5f
4:  cmn  w10, #1                    // down: 0xc29588..0xc295dc
    b.eq 9f                         // neutral
    mov  x0, x28
    bl   RPM_A
    mov  x0, x28
    ldr  w1, [x28, #0x2c]
    mov  w2, wzr
    bl   RPM_B
    ldr  w1, [x28, #0x2c]
    sub  w1, w1, #1
    mov  x0, x28
    mov  w2, wzr
    bl   RPM_C                      // rpm in the gear below
    ldr  s1, [x28, #0xa4]           // limit
    fcmp s0, s1
    b.pl 9f                         // would over-rev
    mov  w1, #-1
5:  mov  x0, x28
    bl   CHANGE_GEAR
9:  ldp  x26, x27, [sp, #0x10]
    ldr  x28, [sp, #0x20]
    ldp  x29, x30, [sp], #0x30
0:  ret

// -------------------------------------------------------------- the flag
// x0 = the flag word (tweakable 0x267's value), or NULL before the
// tweakables exist. Uses x0, x8.
flag_ptr:
    adrp x8, GOT_PAGE
    ldr  x8, [x8, #0x670]
    ldr  x8, [x8]                   // tweakables
    cbz  x8, 1f
    add  x8, x8, #0x12, lsl #12
    ldr  x8, [x8, #0x90]            // +0x12090: tweakable 0x267's value pointer
1:  mov  x0, x8
    ret

// w0 = 1 Manual, 0 Auto. The first call reads the file.
gb_flag:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x19, [sp, #0x10]
    bl   flag_ptr
    mov  x19, x0
    cbz  x0, 9f                     // w0 = 0
    ldr  w8, [x19]
    tbnz w8, #31, 1f
    bl   read_file
    orr  w8, w0, #0x80000000
    str  w8, [x19]
1:  and  w0, w8, #1
9:  ldr  x19, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// w0 = the new state (1 Manual): the flag, then the file.
gb_set:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x19, [sp, #0x10]
    and  w19, w0, #1
    bl   flag_ptr
    cbz  x0, 1f
    orr  w8, w19, #0x80000000
    str  w8, [x0]
1:  mov  w0, w19
    bl   write_file
    ldr  x19, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// -------------------------------------------------------------- the file
// x1 = fopen mode -> x0 = fopen("<doc dir>gearbox.dat", mode). The doc
// dir getter 0x12a57f0 returns ".../files/doc/" (as rr3_debug_menu.py
// settings uses it).
open_file:
    stp  x29, x30, [sp, #-0x120]!
    mov  x29, sp
    str  x1, [sp, #0x10]
    bl   DOC_DIR
    mov  x3, x0
    add  x0, sp, #0x20              // path, 256 bytes
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0x20
    ldr  x1, [sp, #0x10]
    bl   FOPEN
    ldp  x29, x30, [sp], #0x120
    ret

// -> w0 = the file's manual flag (0 when no valid file).
read_file:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    stp  xzr, xzr, [sp, #0x18]      // record at sp+0x18, zeroed
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
    bl   open_file
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x18
    mov  x1, #1
    mov  x2, #12
    bl   FREAD
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
    ldp  w8, w9, [sp, #0x18]        // magic, version
    movz w10, #0x5252               // "RRGB"
    movk w10, #0x4247, lsl #16
    cmp  w8, w10
    ccmp w9, #0, #4, eq             // version >= 1 (0 = not ours)
    b.eq 8f
    ldr  w8, [sp, #0x20]
    cmp  w8, #0
    cset w0, ne
    b    9f
8:  mov  w0, wzr
9:  ldp  x29, x30, [sp], #0x30
    ret

// w0 = manual -> the file, rewritten.
write_file:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    movz w8, #0x5252                // "RRGB"
    movk w8, #0x4247, lsl #16
    mov  w9, #1                     // version
    stp  w8, w9, [sp, #0x18]
    and  w8, w0, #1
    str  w8, [sp, #0x20]
    adrp x1, MODE_W
    add  x1, x1, :lo12:MODE_W
    bl   open_file
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x18
    mov  x1, #1
    mov  x2, #12
    bl   FWRITE
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
9:  ldp  x29, x30, [sp], #0x30
    ret

path_fmt:
    .asciz "%sgearbox.dat"
    .balign 4
