// New code for ios/tools/mods/rr3_ios_gearbox.py v1.0 (`gearbox@v2`;
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5), issue #955.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// Manual gearbox for touch players: the iOS port of tools/asm/rr3_gearbox.s
// v2 (tools/mods/rr3_gearbox.py v2, b61). Based on PhilouFox's mod (Discord,
// 2026-11-19); re-made by Project Resurrection.
//
// Placed in two pieces (the iOS coordinator's ranges, 2026-11-26):
//   .text    0x102b52ec0, slot up to 0x102b53200 (the unused tail of
//            rr3_ios_browser_links.py's slot; its code ends 0x102b52ebc):
//            the hooks' routines;
//   .text_b  0x102b50480, slot up to 0x102b50800 (after
//            rr3_ios_selector_times.py's code, which ends 0x102b50460;
//            0x102b50460..0x102b50480 stays zero): the flag and the file.
//
// The flag (Settings > Display > HUD > Transmission): the value of the
// debug tweakable 0x267 (TWEAKABLE_TRANSMISSION_REPORTING), as Android:
// [TWEAKS] + 0x12088, reached through its value pointer at +0x12090
// (registration 0x100058ff8). Bit 31 = the file was read, bit 0 = manual.
// The game's one reader (0x10099cb6c, transmission setup) copies the value
// and logs a gear report when it is >= 1; with bit 31 set it is negative,
// so no report. 0 (the start value, or the reset 0x10003da10) = not read
// yet: the first user reads <Documents>/gearbox.dat.
//
// <Documents>/gearbox.dat (next to debug_menu_settings.dat; not a game
// save), little-endian, 12 bytes, Android's format:
//   +0 magic "RRGB", +4 version (1), +8 manual (0 Auto, 1 Manual).
//
// Hooks (rr3_ios_gearbox.py writes them; Android twin in brackets):
//   switch  0x10024f4c4 bl 0x100550ad8 -> bl gb_setup       [0xd9de84]
//           0x10024f7f4 ldr w1,[x0,#0x34] -> b gb_handler   [0xd9e298]
//   zones   0x10009f684 ldr x21,[x23,#0xb0] -> bl gb_zones  [0xb1db08]
//   mode    0x10094b45c ldr w8,[x8,#0x2a0] -> bl gb_mode_pre [0xc29378]
//           0x10094b59c str wzr,[x8,#0x2a0] -> bl gb_mode    [0xc294b0]
//
// iOS differences from Android: no GOT (typeinfos, tweakables, screen by
// adrp); the switch state byte is +0x281 (+0x2a1); the car's transmission
// +0x468 (+0x450), reversing +0x814 (+0x80c), car 0 [G+0x47e8] ([G+0x5508]),
// the touch block x23 = G+0xf840 (G+0x10560; the same offsets inside it);
// at the mode hooks x0 (the car) and, at the first, x1 (dt) are live, so
// they are kept; the Documents getter has no trailing '/' and _snprintf
// takes its variadic argument on the stack (Apple arm64).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_gearbox.s -o g.o
//   ld.lld -Ttext=0x102b52ec0 --section-start=.text_b=0x102b50480 \
//     --defsym=SET_SWITCH=0x100550ad8 --defsym=DYNCAST=0x102271004 \
//     --defsym=TI_COMPONENT=0x102bbf3b0 --defsym=TI_SWITCH=0x102bc9cf8 \
//     --defsym=HANDLER_BACK=0x10024f7f8 --defsym=HANDLER_DONE=0x10024fb14 \
//     --defsym=GET_METHOD=0x10007b3c8 --defsym=IS_TILT=0x1006f7ed4 \
//     --defsym=CHANGE_GEAR=0x10099f3b4 --defsym=RPM_A=0x10099e39c \
//     --defsym=RPM_B=0x10099d1e8 --defsym=RPM_C=0x10099c6ec \
//     --defsym=SCREEN=0x103255e40 --defsym=TWEAKS=0x10324f478 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FWRITE=0x1022718b0 \
//     --defsym=FREAD=0x102271820 --defsym=FCLOSE=0x102271778 \
//     -e gb_setup -o g.elf g.o
//   llvm-objcopy -O binary --only-section=.text g.elf g.text
//   llvm-objcopy -O binary --only-section=.text_b g.elf g.text_b

    .set SWITCH_ID, 0x520aea0e      // SWITCH_MANUAL_GEARBOX (DisplayMenu.gui)

    .text
// ------------------------------------------------------------- gb_setup
// 0x10024f4c4: the Display screen's setup 0x10024f3fc sets each switch from
// its setting with 0x100550ad8(switch, state, 0); this one sets
// [x19+0x2b0]. Do it, then find our switch (the screen's find-by-id,
// vtable +0x28, then the dynamic_cast to GuiSwitch of the screen's
// constructor 0x10024eac4) and set it from the flag (0 or 1: iOS's
// set-state doesn't mask it). No switch (EA's DisplayMenu.gui): nothing.
// x19 = the screen (kept), x21 live (kept by every callee); x20 saved.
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
// 0x10024f7f4 (b, not bl): the screen's button handler 0x10024f7b8(screen,
// event w1 -> w20, widget), after its dynamic_cast (x0 = the component,
// not NULL). Its frame saved x19, x20, x29, x30; 0x10024fb14 restores them
// and returns. A tap on our switch (event 3) stores its new state (+0x281)
// and writes the file; anything else goes on at 0x10024f7f8 with the
// original load done.
    .globl gb_handler
gb_handler:
    ldr  w1, [x0, #0x34]            // the original instruction: widget id
    movz w9, #(SWITCH_ID & 0xffff)
    movk w9, #(SWITCH_ID >> 16), lsl #16
    cmp  w1, w9
    ccmp w20, #3, #0, eq
    b.eq 2f
    b    HANDLER_BACK
2:  bl   as_switch
    cbz  x0, 1f
    ldrb w0, [x0, #0x281]           // the switch's new state: 1 = Manual
    bl   gb_set
1:  b    HANDLER_DONE

// x0 = a GuiComponent -> x0 = it as a GuiSwitch, or NULL (__dynamic_cast
// with the constructor's type pair, 0x10024eac4).
as_switch:
    adrp x1, TI_COMPONENT
    add  x1, x1, :lo12:TI_COMPONENT
    adrp x2, TI_SWITCH
    add  x2, x2, :lo12:TI_SWITCH
    mov  x3, xzr
    b    DYNCAST

// -------------------------------------------------------------- gb_mode
// The car input update 0x10094b400 (the player's car; AI cars leave at
// 0x10094b424) reads the mode at 0x10094b45c and, when it is 0 (automatic),
// goes to 0x10094b5a4. Otherwise, with no binding for actions 0x22/0x23
// (touch), it writes mode 0 at 0x10094b59c every frame. gb_mode_pre makes
// it 2 before the test, gb_mode keeps it 2 instead of writing 0.

// w0 = 2 (manual) with the flag on and a tilt control method
// (IsTiltMethod 0x1006f7ed4: 0, 2, 8, 9), else 0.
want_mode:
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   gb_flag
    cbz  w0, 1f
    bl   GET_METHOD
    bl   IS_TILT
    lsl  w0, w0, #1                 // 2 or 0
1:  ldp  x29, x30, [sp], #0x10
    ret

// 0x10094b45c (ldr w8, [x8, #0x2a0]; x8 = the transmission, not NULL).
// x0 = the car and x1 = dt are live (0x10094b464/68 move them): kept.
    .globl gb_mode_pre
gb_mode_pre:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    stp  x0, x1, [sp, #0x10]
    str  x8, [sp, #0x20]
    bl   want_mode
    ldr  x8, [sp, #0x20]
    cbz  w0, 1f
    str  w0, [x8, #0x2a0]
1:  ldr  w8, [x8, #0x2a0]           // the original instruction
    ldp  x0, x1, [sp, #0x10]
    ldp  x29, x30, [sp], #0x30
    ret

// 0x10094b59c (str wzr, [x8, #0x2a0]; x8 = the transmission). x0 = the car
// is live (0x10094b5a4 reads [x0+0x368]): kept. Writes 2 with Manual and a
// tilt method, else 0 as i00.
    .globl gb_mode
gb_mode:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    stp  x0, x8, [sp, #0x10]
    bl   want_mode
    ldr  x8, [sp, #0x18]
    str  w0, [x8, #0x2a0]
    ldr  x0, [sp, #0x10]
    ldp  x29, x30, [sp], #0x20
    ret

// ------------------------------------------------------------- gb_zones
// 0x10009f684 in OnTouchBegin 0x10009f5f4 (x30 saved by its prologue):
//   x19 touch, x20 game G, x23 = G+0xf840 ([x23], [x23+8]: the drag race
//   listener vector; [x23+0x18] brake, [x23+0x20] gas widget; [x23+0xb0]
//   the hit widget), w25 = x, w24 = y (pixels, touch +0x10/+0x14).
// Out: x21 = the hit widget (the original load), or 0 for a touch in a
// shift zone (it then gets no pedal). x19..x28 other than x21 are kept.
// Zones as Android (screen fractions, [lo, hi)):
//   Tilt B (2):        up x 29-71% y 42-70%, down x 29-71% y 70-98%
//   Tilt A, C, C fl.:  x 80-100%: up y 0-50%, down y 50-100%
// Then car 0 ([G+0x47e8]) shifts once if its transmission (+0x468) is in
// mode 2, not reversing (car+0x814), no shift under way (gear +0x2c ==
// requested +0x54): up while gear < count-1 (+0x28); down as the input
// update does (0x10094b69c..0x10094b6d4: not from neutral, refused if it
// would over-rev), with ChangeGear 0x10099f3b4(transmission, +1/-1).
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
    adrp x8, SCREEN
    ldr  x8, [x8, :lo12:SCREEN]     // the screen object (as 0x10007b184)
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
    ldr  x8, [x20, #0x47e8]         // car 0: the player
    cbz  x8, 9f
    ldrb w9, [x8, #0x814]           // reversing
    cbnz w9, 9f
    ldr  x28, [x8, #0x468]          // transmission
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
4:  cmn  w10, #1                    // down: 0x10094b69c..0x10094b6d4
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

    .section .text_b, "ax"
// -------------------------------------------------------------- the flag
// x0 = the flag word (tweakable 0x267's value), or NULL before the
// tweakables exist. Uses x0, x8.
flag_ptr:
    adrp x8, TWEAKS
    ldr  x8, [x8, :lo12:TWEAKS]     // tweakables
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
// x1 = fopen mode -> x0 = fopen("<Documents>/gearbox.dat", mode), as
// rr3_ios_debug_menu_settings.s's open_file: the Documents getter has no
// trailing '/', and _snprintf's variadic argument goes at [sp], so the
// frame keeps x29/x30 at its top.
open_file:
    sub  sp, sp, #0x140
    stp  x29, x30, [sp, #0x130]
    add  x29, sp, #0x130
    str  x1, [sp, #0x18]
    bl   DOC_DIR                    // C string, no trailing '/'
    str  x0, [sp]                   // variadic argument, at [sp] at the call
    add  x0, sp, #0x30              // path buffer, 256 bytes
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0x30
    ldr  x1, [sp, #0x18]
    bl   FOPEN
    ldp  x29, x30, [sp, #0x130]
    add  sp, sp, #0x140
    ret

// -> w0 = the file's manual flag (0 when no valid file).
read_file:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    stp  xzr, xzr, [sp, #0x18]      // record at sp+0x18, zeroed
    adr  x1, mode_r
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
    adr  x1, mode_w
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
    .asciz "%s/gearbox.dat"
mode_w:
    .asciz "wb"
mode_r:
    .asciz "rb"
    .balign 4
