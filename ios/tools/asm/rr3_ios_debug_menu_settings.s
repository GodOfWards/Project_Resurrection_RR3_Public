// New code for part "settings" v7 of ios/tools/rr3_ios_debug_menu.py (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// iOS port of tools/asm/rr3_debug_menu_settings.s v5 (Android
// rr3_debug_menu.py part settings v5, issue #309): AI Skill, the Debug Race
// Selector toggle, Time > Override Server Time and two Project
// Resurrection entries are kept between game starts in our own file,
// <Documents>/debug_menu_settings.dat (next to leaderboard_username.dat;
// the game's saves are not touched):
//   PRR|Offline (restart):   static entry 196 (i00 label "System|GameText
//                            Errors: "), its byte 0x103251cb0 (__common) is
//                            the offline flag (OFFLINE_FLAG in the tool).
//   PRR|Pin date (restart):  static entry 186 (i00 "Crew|Disp Random
//                            Timer: "), its byte 0x10324f9f0 (PIN_FLAG).
// The entries' own handlers flip the bytes; the tool renames the labels,
// sends both handlers here (toggle_saved, pin_saved) and makes the one game
// reader of each byte read 0. Turning Pin date on saves the game's time
// (time(NULL) + Server Time Offset when Override Server Time is on). At
// start, when both flags are set, Override Server Time becomes YES and
// Server Time Offset = pinned time - time(NULL), so the game's time
// function (0x100745b04, = Android 0x14163f4) starts from the pinned time
// at every start. The pinned time lives only in the file: a save keeps the
// file's value unless Pin date was just turned on.
// Same 28-byte format as Android, so tools that read the Android file read
// this one (little-endian):
//   +0   magic "RRDM"
//   +4   version 4 (v4 of the tool wrote 3)
//   +8   AI Skill override (-1 None, -2 Dead, 0 Easy, 100 Hard; Dead
//        is not loaded at start, so it starts as None: it also stops
//        other players' cars in OMP; v7: nor after a save, so it holds)
//   +12  Debug Race Selector (0 OFF, 1 ON)
//   +16  Override Server Time (0 NO, 1 YES)
//   +20  flags: bit 0 Offline, bit 1 Pin date
//   +24  pinned time, unix seconds
// The load fills the record with the current values (Override Server Time:
// 1; flags and pinned time 0) before reading the file over it, so a shorter
// file (v4's 20 bytes) leaves the missing values as they are. Override
// Server Time is YES unless the file holds NO (issue #195).
// v7 (= Android settings v6, issue #911): a saved Dead (-2) leaves AI Skill
// as it is, instead of writing None (-1). The load hook also runs after
// every profile save (0x1006f80f8 is called from SaveManager's update/save
// path 0x100646248, SaveManager.cpp:387, as well as its load 0x100649090,
// :912), so v5 turned a Dead set in the menu into None at the next save,
// before the race. At start AI Skill is None, so a saved Dead still starts
// as None. One word differs from v5 (+0xa4, `csinv` -> `b.eq`); v5's bytes
// are kept in the tool (`--settings-version 5`), and v8 = v7 with v6's two
// graphics hooks (rr3_ios_graphics.py).
// v4 (420 bytes at 0x102341b40) is in git history; its bytes are still in
// the tool (`--settings-version 4`).
//
// Placed at 0x102b51600 (this tool's slot 0x102b51600..0x102b51c00 of the
// zero tail of __TEXT after __oslogstring).
//
// Hooks (the tool writes them):
//   0x1000b7c20  AI Skill setter 0x1000b7c18 `ret` -> `b settings_save`
//   0x1002ba330  Debug Race Selector handler, `bl 0x1002ec014` (menu
//                refresh) -> `bl toggle_saved`
//   0x1002ba57c  Override Server Time handler (no frame), `b 0x1002ec014`
//                -> `b toggle_saved`
//   0x1002bc3f8  PRR|Offline handler 0x1002bc3e4 (entry 196, no frame),
//                `b 0x1002ec014` -> `b toggle_saved`
//   0x1002c2134  PRR|Pin date handler 0x1002c2120 (entry 186, no frame),
//                `ret` -> `b pin_saved`
//   0x1006f8b68  last `ret` of the profile load/save function 0x1006f80f8
//                (after `mov w0, #1`) -> `b settings_load`
//
// Differences from Android: the values are reached by adrp/add (no GOT
// entries); the Documents path has no trailing '/', so the format is
// "%s/debug_menu_settings.dat"; _snprintf's variadic argument goes on the
// stack (Apple arm64); the fopen modes are in the cave; all the code is in
// one place.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_debug_menu_settings.s -o s.o
//   ld.lld -Ttext=0x102b51600 \
//     --defsym=AISKILL=0x1031d1180 --defsym=RACE=0x103250884 \
//     --defsym=OVERRIDE_TIME=0x103252c60 --defsym=TIME_OFFSET=0x103252c64 \
//     --defsym=OFFLINE=0x103251cb0 --defsym=PIN=0x10324f9f0 \
//     --defsym=REFRESH=0x1002ec014 --defsym=TIME=0x1022737b8 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FWRITE=0x1022718b0 \
//     --defsym=FREAD=0x102271820 --defsym=FCLOSE=0x102271778 \
//     -e settings_save -o s.elf s.o

    .text
// 0x102b51600: writes the current settings. The AI Skill setter's `ret`
// branches here, after the setter stored the value.
    .globl settings_save
settings_save:
    mov  w1, #0                     // keep the file's pinned time
// w1 = new pinned time, 0 = keep the file's.
settings_write:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    str  w1, [sp, #0x14]
    stp  xzr, xzr, [sp, #0x18]      // 28-byte record at sp+0x18, zeroed
    stp  xzr, xzr, [sp, #0x28]
    add  x0, sp, #0x18
    bl   read_record                // the file's record: its pinned time
    add  x0, sp, #0x18
    bl   fill_record                // current values over +0..+0x17
    ldr  w1, [sp, #0x14]
    cbz  w1, 1f
    str  w1, [sp, #0x30]            // +24: the new pinned time
1:  adr  x1, mode_w
    bl   open_file
    cbz  x0, 9f
    str  x0, [sp, #0x10]
    mov  x3, x0
    add  x0, sp, #0x18
    mov  x1, #1
    mov  x2, #28
    bl   FWRITE
    ldr  x0, [sp, #0x10]
    bl   FCLOSE
9:  ldp  x29, x30, [sp], #0x40
    ret

// From the last `ret` of the profile load/save function: must return 1 in
// w0 as it did. Reads the file if there is one.
    .globl settings_load
settings_load:
    stp  x29, x30, [sp, #-0x40]!
    mov  x29, sp
    add  x0, sp, #0x18
    bl   fill_record                // missing values stay as they are,
    mov  w8, #1
    str  w8, [sp, #0x28]            // except Override Server Time: YES
    stp  wzr, wzr, [sp, #0x2c]      // and no flags, no pinned time
    add  x0, sp, #0x18
    bl   read_record
    ldr  w8, [sp, #0x18]
    ldr  w11, record_head           // "RRDM"
    ldr  w9, [sp, #0x28]
    cmp  w9, #0
    cset w9, ne                     // the handler flips the byte with eor #1
    cmp  w8, w11
    csinc w9, w9, wzr, eq           // wrong magic: YES
    adrp x8, OVERRIDE_TIME
    add  x8, x8, :lo12:OVERRIDE_TIME
    strb w9, [x8]
    b.ne 9f                         // flags still from the magic compare
    ldp  w9, w11, [sp, #0x20]
    cmn  w9, #2                     // Dead (-2): AI Skill stays as it is
    b.eq 7f                         // (None at start, Dead after a save)
    adrp x8, AISKILL
    add  x8, x8, :lo12:AISKILL
    str  w9, [x8]
7:  cmp  w11, #0
    cset w11, ne
    adrp x8, RACE
    add  x8, x8, :lo12:RACE
    strb w11, [x8]
    ldp  w9, w11, [sp, #0x2c]       // flags, pinned time
    and  w12, w9, #1                // Offline
    ubfx w13, w9, #1, #1            // Pin date
    adrp x8, OFFLINE
    add  x8, x8, :lo12:OFFLINE
    strb w12, [x8]
    adrp x8, PIN
    add  x8, x8, :lo12:PIN
    strb w13, [x8]
    tst  w12, w13
    b.eq 9f                         // not both: the clock as usual
    str  w11, [sp, #0x10]
    mov  x0, #0
    bl   TIME
    ldr  w11, [sp, #0x10]
    sub  w11, w11, w0               // pinned time - now
    adrp x8, TIME_OFFSET            // Server Time Offset
    add  x8, x8, :lo12:TIME_OFFSET
    str  w11, [x8]
    adrp x8, OVERRIDE_TIME          // Override Server Time: YES
    add  x8, x8, :lo12:OVERRIDE_TIME
    mov  w9, #1
    strb w9, [x8]
9:  mov  w0, #1
    ldp  x29, x30, [sp], #0x40
    ret

// x0 = record <- magic, version 4, the current AI Skill, Race Selector,
// Override Server Time and flags (+0..+0x17; +0x18 untouched). Leaf.
fill_record:
    ldr  x8, record_head            // "RRDM", version 4
    str  x8, [x0]
    adrp x9, AISKILL
    add  x9, x9, :lo12:AISKILL
    ldr  w8, [x9]
    adrp x10, RACE
    add  x10, x10, :lo12:RACE
    ldrb w10, [x10]
    stp  w8, w10, [x0, #8]
    adrp x10, OVERRIDE_TIME
    add  x10, x10, :lo12:OVERRIDE_TIME
    ldrb w10, [x10]
    adrp x8, OFFLINE
    add  x8, x8, :lo12:OFFLINE
    ldrb w8, [x8]
    adrp x11, PIN
    add  x11, x11, :lo12:PIN
    ldrb w11, [x11]
    orr  w8, w8, w11, lsl #1
    stp  w10, w8, [x0, #16]
    ret

// x0 = 28-byte record <- the file's first 28 bytes, if it can be opened
// (a shorter file leaves the rest as it was).
read_record:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    adr  x1, mode_r
    bl   open_file
    cbz  x0, 9f
    str  x0, [sp, #0x18]
    mov  x3, x0
    ldr  x0, [sp, #0x10]
    mov  x1, #1
    mov  x2, #28
    bl   FREAD
    ldr  x0, [sp, #0x18]
    bl   FCLOSE
9:  ldp  x29, x30, [sp], #0x20
    ret

// x1 = fopen mode -> x0 = fopen("<Documents>/debug_menu_settings.dat", mode).
// The frame keeps x29/x30 at its top: [sp] must stay free for the
// variadic argument (at [sp] it would overwrite a saved x29).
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

// The menu toggles (Debug Race Selector, Override Server Time, PRR|Offline)
// branch here once the game stored the new value, in place of their call to
// the menu refresh (x0 = the cheat screen): write the file, then the
// refresh as before.
    .globl toggle_saved
toggle_saved:
    stp  x0, x30, [sp, #-0x10]!
    bl   settings_save
    ldp  x0, x30, [sp], #0x10
    b    REFRESH

// Entry 186 (PRR|Pin date) handler 0x1002c2120 flips the pin byte; its
// `ret` (0x1002c2134) branches here (x0 = the cheat screen). Turning it on
// saves the game's time as the pinned time; then the menu refresh, so the
// label shows the new value.
    .globl pin_saved
pin_saved:
    stp  x0, x30, [sp, #-0x10]!
    adrp x9, PIN
    add  x9, x9, :lo12:PIN
    ldrb w8, [x9]
    mov  w1, #0
    cbz  w8, 1f                     // off: keep the file's time, flag cleared
    mov  x0, #0
    bl   TIME
    adrp x9, OVERRIDE_TIME
    add  x9, x9, :lo12:OVERRIDE_TIME
    ldrb w8, [x9]
    cbz  w8, 2f
    adrp x9, TIME_OFFSET            // Override on: + Server Time Offset
    add  x9, x9, :lo12:TIME_OFFSET
    ldr  w8, [x9]
    add  w0, w0, w8
2:  mov  w1, w0
1:  bl   settings_write
    ldp  x0, x30, [sp], #0x10
    b    REFRESH

    .balign 8
record_head:
    .ascii "RRDM"
    .word 4
path_fmt:
    .asciz "%s/debug_menu_settings.dat"
mode_w:
    .asciz "wb"
mode_r:
    .asciz "rb"
    .balign 4
