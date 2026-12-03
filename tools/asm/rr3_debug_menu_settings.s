// New code for part "settings" v9 of tools/rr3_debug_menu.py
// (libRealRacing3.so v14.0.1 arm64, develified build). Placed at 0xe2f2b4, inside
// SetupSaleCheats, which part "nosales" leaves unreachable: .text from
// 0xe2f2b4 up to 0xe2f490 (v1-v4 and trim v1 used 0xe2f2b4..0xe2f490;
// rr3_username.py starts at 0xe2f490), and .gap from 0xe2f6cc up to the
// end of the function, 0xe2f70c. pin_saved goes to 0xfecac4 (19 words)
// and open_file to 0x1bac904 (15 words): v5 doesn't fit in SetupSaleCheats.
// v9 (issue #957, Tom 2026-11-23): the new soundtrack shuffles too. With
// PRR|Old soundtrack OFF, every race plays all 12 of EA's 14.0.1 race
// songs (9 Ryan Kurt, 3 Formula E), shuffled, instead of the track's 3.
// Based on PhilouFox's race-music mod (his lib queues the 9 Ryan Kurt
// songs shuffled at the same call); re-made by Project Resurrection.
// Only race_music and the song tables change; the rest of .cave_music
// keeps v8's addresses.
// v8 (issue #957): a fourth PRR entry, PRR|Old soundtrack: static entry
// 216 (develified "System|Simulate Track Load Fail: "). Its .bss byte
// (0x1fb56a0, GOT 0x1f6e560) is 0 = old (2013) soundtrack, 1 = new (EA's
// 14.0.1), so the old soundtrack plays from the first song of a start,
// before settings_load runs; the entry's refresh compare (0xe33974) is
// changed so the label shows ON at 0. The file keeps the byte as flags
// (+20) bit 3 = old soundtrack OFF. Two words of v7's .cave_log change
// (log_fill's store -> b music_fill, log_load's `mov w0, #1` -> b
// music_load); the song choice is in .cave_music (0x9876c8, the zero
// padding between .eh_frame and .text).
//   Garage (0x10b3a64), loading (0x10b3b04) and intro film (0x10b3c74):
//     the `add x1, x1, #lo` that makes the song's path -> bl pick_*,
//     which makes the same path and swaps it for the other set's.
//   Race (0x10af030, bl 0x10a2738, the first shuffle call): -> b
//     race_music. New soundtrack: the original call, back to 0x10af034.
//     Old soundtrack: the 13 old race songs, shuffled, queued, then the
//     function's own play call (0x10af0c4).
//   The menu song and the intro logos song are never switched (Tom,
//   2026-11-23).
// v7 (issue #904): a third PRR entry, PRR|Log (restart): static entry 204
// (develified "System|Show Info Log "), the game log switch read by log-dex
// (PrrLog, classes2.dex). ON by default: the file keeps a "log off" bit
// (+20 bit 2), so no file or an older one means ON. Its .bss byte (GOT
// 0x1f6e5c0) is 1 = ON; settings_load sets it from the bit, fill_record
// saves the bit from it. The entry's handler flips the byte and goes to
// toggle_saved; the byte's one game reader (EA's info logger 0x109fa18,
// at 0x109fa60) is made to read 0, so EA's info lines stay off as before.
// Two words of v6's code change (fill_record's end -> b log_fill,
// settings_load's `9: mov w0, #1` -> bl log_load); the rest is in
// .cave_log (0xfed800).
// v6 (issue #911): a saved Dead (-2) leaves AI Skill as it is, instead of
// writing None (-1). The load hook also runs after every profile save
// (SaveManager's save path 0x13a2038 calls 0x12f1130), so v3-v5 turned a
// Dead set in the menu into None at the next save, before the race. At
// start AI Skill is None, so a saved Dead still starts as None (#168).
// v5's words are kept in the tool (one word differs, 0xe2f378).
// v5 (issue #309): two Project Resurrection entries, kept too:
//   PRR|Offline (restart):   static entry 196 (develified label "System|GameText
//                            Errors: "), its .bss byte (GOT 0x1f6e5e0) is the
//                            offline flag that tools/rr3_offline.py reads.
//   PRR|Pin date (restart):  static entry 186 (develified "Crew|Disp Random
//                            Timer: "), its byte (GOT 0x1f6e6b8) is the pin flag.
// The entries' own handlers flip the bytes; the tool renames the labels,
// sends both handlers here (toggle_saved, pin_saved) and makes the two game
// readers of the bytes read 0. Turning Pin date on saves the game's time
// (time(NULL) + Server Time Offset when Override Server Time is on). At
// start, when both flags are set, Override Server Time becomes YES and
// Server Time Offset = pinned time - time(NULL), so the game's time
// function (0x14163f4) starts from the pinned time at every start.
// The pinned time lives only in the file: a save keeps the file's value
// unless Pin date was just turned on.
// v4 (issue #195): Override Server Time kept, YES when the file has no value.
// v1-v4 are in git history; their words are still in the tool.
//
// Keeps our own settings in files/doc/debug_menu_settings.dat (the folder
// the game keeps character.2.dat in), separate from the game's saves.
// File format, little-endian, 28 bytes:
//   +0   magic "RRDM"
//   +4   version (4; v4 of the tool wrote 3, v2 and v3 2, v1 1)
//   +8   AI Skill override (-1 None, -2 Dead, 0 Easy, 100 Hard; loads
//        Dead as None)
//   +12  Debug Race Selector (0 OFF, 1 ON)
//   +16  Override Server Time (0 NO, 1 YES)
//   +20  flags: bit 0 Offline, bit 1 Pin date (v5), bit 2 game log OFF (v7),
//        bit 3 old soundtrack OFF (v8)
//   +24  pinned time, unix seconds (v5)
// The load fills the record with the current values (Override Server Time:
// 1; flags and pinned time 0) before reading the file over it, so a shorter
// file (v1: 12 bytes, v2: 16, v4: 20) leaves the missing values as they are.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_settings.s -o s.o
//   ld.lld -Ttext=0xe2f2b4 --section-start=.gap=0xe2f6cc \
//     --section-start=.cave_pin=0xfecac4 --section-start=.cave_open=0x1bac904 \
//     --defsym=TIME_GOT=0x1f6dcf8 \
//     --defsym=REFRESH=0xe32728 --defsym=TIME=0x1e17c70 \
//     --defsym=DOC_DIR=0x12a57f0 --defsym=SNPRINTF=0x1e19830 \
//     --defsym=FOPEN=0x1e17ce0 --defsym=FWRITE=0x1e17d80 \
//     --defsym=FREAD=0x1e17ea0 --defsym=FCLOSE=0x1e17cf0 \
//     --defsym=MODE_W=0x404cda --defsym=MODE_R=0x42e7fe \
//     --section-start=.cave_log=0xfed800 \
//     --section-start=.cave_music=0x9876c8 --defsym=RAND=0x10a2738 \
//     --defsym=MENU_SONG=0x48dd94 --defsym=GARAGE_SONG=0x3baf39 \
//     --defsym=LOADING_SONG=0x420723 --defsym=INTRO_SONG=0x43178d \
//     --defsym=RACE_PLAY=0x10af0c4 --defsym=CONNECTED_SONG=0x48ddaf \
//     -e settings_save -o s.elf s.o
// GOT entries, all from the page of TIME_GOT (0x1f6d000):
//   +0xcf8 Override Server Time byte, +0x1598 Race Selector byte,
//   +0x2ca8 AI Skill int, +0x15b8 Server Time Offset int,
//   +0x15e0 offline byte, +0x16b8 pin byte, +0x15c0 game log byte (v7),
//   +0x1560 soundtrack byte (v8, 1 = new).

    .text
// 0xe2f2b4: writes the current settings. The AI Skill setter's `ret`
// (0xbd3b74) branches here, after the setter stored the value.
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
1:  adrp x1, MODE_W
    add  x1, x1, :lo12:MODE_W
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

// Called from the last `ret` of the profile load/save function 0x12f1130,
// so it must return 1 in w0 like that function. Reads the file if it exists.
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
    adrp x10, TIME_GOT              // page of every GOT entry used here
    ldr  x8, [x10, :lo12:TIME_GOT]
    strb w9, [x8]
    b.ne 9f                         // flags still from the magic
    ldp  w9, w11, [sp, #0x20]
    cmn  w9, #2                     // Dead (-2): AI Skill stays as it is
    b.eq 7f                         // (None at start, Dead after a save)
    ldr  x8, [x10, #0x2ca8]         // AI Skill
    str  w9, [x8]
7:  cmp  w11, #0
    cset w11, ne
    ldr  x8, [x10, #0x1598]         // Race Selector
    strb w11, [x8]
    ldp  w9, w11, [sp, #0x2c]       // flags, pinned time
    and  w12, w9, #1                // Offline
    ubfx w13, w9, #1, #1            // Pin date
    ldr  x8, [x10, #0x15e0]
    strb w12, [x8]
    ldr  x8, [x10, #0x16b8]
    strb w13, [x8]
    tst  w12, w13
    b.eq 9f                         // not both: the clock as usual
    str  w11, [sp, #0x10]
    mov  x0, #0
    bl   TIME
    ldr  w11, [sp, #0x10]
    sub  w11, w11, w0               // pinned time - now
    adrp x10, TIME_GOT
    ldr  x8, [x10, #0x15b8]         // Server Time Offset
    str  w11, [x8]
    ldr  x8, [x10, :lo12:TIME_GOT]  // Override Server Time: YES
    mov  w9, #1
    strb w9, [x8]
9:  bl   log_load                   // v7: the game log byte; w0 = 1
    ldp  x29, x30, [sp], #0x40
    ret

// x0 = record <- magic, version 4, the current AI Skill, Race Selector,
// Override Server Time and flags (+0..+0x17; +0x18 untouched). Leaf.
fill_record:
    ldr  x8, record_head            // "RRDM", version 4
    str  x8, [x0]
    adrp x9, TIME_GOT
    ldr  x8, [x9, #0x2ca8]          // AI Skill
    ldr  w8, [x8]
    ldr  x10, [x9, #0x1598]         // Race Selector
    ldrb w10, [x10]
    stp  w8, w10, [x0, #8]
    ldr  x10, [x9, :lo12:TIME_GOT]  // Override Server Time
    ldrb w10, [x10]
    ldr  x8, [x9, #0x15e0]          // Offline
    ldrb w8, [x8]
    ldr  x11, [x9, #0x16b8]         // Pin date
    ldrb w11, [x11]
    orr  w8, w8, w11, lsl #1
    b    log_fill                   // v7: + bit 2, then the store
    ret                             // (not reached; keeps v6's layout)

// x0 = 28-byte record <- the file's first 28 bytes, if it can be opened
// (a shorter file leaves the rest as it was).
read_record:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    str  x0, [sp, #0x10]
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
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

    .section .gap, "ax"
// 0xe2f6cc: the menu toggles branch here once the game stored the new
// value, in place of their call to the menu refresh 0xe32728 (x0 = the
// cheat screen): write the file, then the refresh as before.
//   Debug Race Selector handler 0xa685c4: 0xa685e8 `bl 0xe32728` ->
//     `bl toggle_saved` (the refresh returns to 0xa685ec as before).
//   Override Server Time handler 0xa68848 (no frame): 0xa6885c
//     `b 0xe32728` -> `b toggle_saved` (the refresh returns to its caller).
//   PRR|Offline handler 0xa6a91c (entry 196, no frame): 0xa6a930
//     `b 0xe32728` -> `b toggle_saved` (written by tools/rr3_offline.py).
    .globl toggle_saved
toggle_saved:
    stp  x0, x30, [sp, #-0x10]!
    bl   settings_save
    ldp  x0, x30, [sp], #0x10
    b    REFRESH

path_fmt:
    .asciz "%sdebug_menu_settings.dat"
    .balign 4
record_head:                        // 0xe2f6f8, 8-byte aligned
    .ascii "RRDM"
    .word 4

// Entry 186 (PRR|Pin date) handler 0xa71158 flips the pin byte; its `ret`
// (0xa7116c) branches here (x0 = the cheat screen). Turning it on saves the
// game's time as the pinned time; then the menu refresh, so the label shows
// the new Y/N.
    .section .cave_pin, "ax"
// 0xfecac4, this tool's slice 0xfecac4..0xfecb44 of the dead benchmark-table
// function (cave 0xfec9c4..0xfede6c); tools/rr3_offline.py is right before
// it (0xfec9c4..0xfecac4).
    .globl pin_saved
pin_saved:
    stp  x0, x30, [sp, #-0x10]!
    adrp x9, TIME_GOT
    ldr  x8, [x9, #0x16b8]
    ldrb w8, [x8]
    mov  w1, #0
    cbz  w8, 1f                     // off: keep the file's time, flag cleared
    mov  x0, #0
    bl   TIME
    adrp x9, TIME_GOT
    ldr  x8, [x9, :lo12:TIME_GOT]
    ldrb w8, [x8]
    cbz  w8, 2f
    ldr  x8, [x9, #0x15b8]          // Override on: + Server Time Offset
    ldr  w8, [x8]
    add  w0, w0, w8
2:  mov  w1, w0
1:  bl   settings_write
    ldp  x0, x30, [sp], #0x10
    b    REFRESH

// x1 = fopen mode -> x0 = fopen("<doc dir>debug_menu_settings.dat", mode).
// The doc dir getter (0x12a57f0) returns ".../files/doc/".
    .section .cave_open, "ax"
// 0x1bac904 (zero padding after the `modes` clamp, cave 0x1bac8f0).
open_file:
    stp  x29, x30, [sp, #-0x120]!
    mov  x29, sp
    str  x1, [sp, #0x10]
    bl   DOC_DIR
    mov  x3, x0
    add  x0, sp, #0x20              // path buffer, 256 bytes
    mov  x1, #256
    adrp x2, path_fmt
    add  x2, x2, :lo12:path_fmt
    bl   SNPRINTF
    add  x0, sp, #0x20
    ldr  x1, [sp, #0x10]
    bl   FOPEN
    ldp  x29, x30, [sp], #0x120
    ret

// v7: the game log entry (static entry 204, PRR|Log (restart)). Its byte
// (GOT 0x1f6e5c0) is 1 = log ON; the file keeps the opposite, bit 2 of the
// flags (+20), so a missing or older file means ON.
    .section .cave_log, "ax"
// 0xfed800 (cave 0xfec9c4..0xfede6c, free from 0xfed7c4).
// The end of fill_record: w8 = flags so far, w10 = Override Server Time,
// x9 = the GOT page, x0 = record.
log_fill:
    ldr  x12, [x9, #0x15c0]         // game log byte
    ldrb w12, [x12]
    eor  w12, w12, #1               // bit 2 = log OFF
    orr  w8, w8, w12, lsl #2
    b    music_fill                 // v8: + bit 3, then the store
    ret                             // (not reached; keeps v7's layout)

// Called by settings_load at its end (same sp: its record is at sp+0x18).
// Byte = NOT bit 2 of the flags; a file without the magic counts as no file
// (ON). Returns w0 = 1, as settings_load must.
log_load:
    ldr  w8, [sp, #0x18]            // magic
    mov  w11, #0x5252               // "RRDM"
    movk w11, #0x4d44, lsl #16
    ldr  w9, [sp, #0x2c]            // flags (0 if the file has none)
    ubfx w9, w9, #2, #1
    cmp  w8, w11
    csel w9, w9, wzr, eq
    eor  w9, w9, #1
    adrp x10, TIME_GOT
    ldr  x8, [x10, #0x15c0]
    strb w9, [x8]
    b    music_load                 // v8: the soundtrack byte; w0 = 1
    ret                             // (not reached; keeps v7's layout)

// v8: PRR|Old soundtrack (static entry 216). Byte (GOT 0x1f6e560) 0 = old
// (2013) soundtrack, 1 = new; the file keeps the same as flags bit 3.
    .section .cave_music, "ax"
// 0x9876c8, the zero padding between the end of .eh_frame (0x9876c4) and
// .text (0x988000), first PT_LOAD (R+X); tables/lib-code-caves.csv.
// log_fill's end: w8 = flags so far, w10 = Override Server Time, x9 = the
// GOT page, x0 = record.
music_fill:
    ldr  x12, [x9, #0x1560]         // soundtrack byte, 1 = new
    ldrb w12, [x12]
    and  w12, w12, #1
    orr  w8, w8, w12, lsl #3        // bit 3 = old soundtrack OFF
    stp  w10, w8, [x0, #16]
    ret

// log_load's end (settings_load's sp: its record is at sp+0x18; x10 = the
// GOT page). Byte = bit 3 of the flags; a file without the magic counts as
// no file (old soundtrack). Returns w0 = 1, as settings_load must.
music_load:
    ldr  w8, [sp, #0x18]            // magic
    mov  w11, #0x5252               // "RRDM"
    movk w11, #0x4d44, lsl #16
    ldr  w9, [sp, #0x2c]            // flags
    ubfx w9, w9, #3, #1
    cmp  w8, w11
    csel w9, w9, wzr, eq
    ldr  x8, [x10, #0x1560]
    strb w9, [x8]
    mov  w0, #1
    ret

// w9 = 1 if the new soundtrack is on. Leaf, uses x9 only.
new_on:
    adrp x9, TIME_GOT
    ldr  x9, [x9, #0x1560]
    ldrb w9, [x9]
    and  w9, w9, #1
    ret

// Screen songs. Each replaces the `add x1, x1, #lo` after `adrp x1, page`
// of its song's path, just before the music player's queue call; x8 holds
// the player's vtable and must stay, x30 is saved by the screen function.
// Garage: the menu song with the old soundtrack.
pick_garage:
    mov  x10, x30
    add  x1, x1, :lo12:GARAGE_SONG
    bl   new_on
    cbnz w9, 1f
    adrp x1, MENU_SONG
    add  x1, x1, :lo12:MENU_SONG
1:  ret  x10

// Loading: the served LoadingScreen.mp3 is the 2013 song (#207); EA's is
// served as LoadingScreen_EA.mp3.
pick_loading:
    mov  x10, x30
    add  x1, x1, :lo12:LOADING_SONG
    bl   new_on
    cbz  w9, 1f
    adr  x1, song_loading_ea
1:  ret  x10

// Intro film: the 2013 song is served as 2013/IntroCinematic.mp3.
pick_intro:
    mov  x10, x30
    add  x1, x1, :lo12:INTRO_SONG
    bl   new_on
    cbnz w9, 1f
    adr  x1, song_intro_2013
1:  ret  x10

// Race music, from 0x10af030 (`bl 0x10a2738`, the first of the two
// shuffle calls; x19 = the music player, the three track songs are built).
// v9: both soundtracks queue a whole list, shuffled: the 13 old race songs,
// or the 12 new ones. Then the function's own play call (0x10af0c4).
race_music:
    bl   new_on
    adr  x10, race_songs            // old: 13 songs
    mov  x11, #13
    cbz  w9, 1f
    adr  x10, new_songs             // new: 12 songs
    mov  x11, #12
1:  sub  sp, sp, #0x90              // up to 13 pointers at sp; x25-x27 saved
    stp  x25, x26, [sp, #0x70]
    str  x27, [sp, #0x80]
    mov  x25, x10                   // table of offsets from itself
    mov  x27, x11                   // count
    mov  x26, #0
2:  ldrsw x9, [x25, x26, lsl #2]
    add  x9, x25, x9
    str  x9, [sp, x26, lsl #3]
    add  x26, x26, #1
    cmp  x26, x27
    b.lo 2b
    sub  x26, x27, #1               // Fisher-Yates, the game's random
3:  bl   RAND
    add  w9, w26, #1
    udiv w10, w0, w9
    msub w10, w10, w9, w0           // j = random % (i + 1)
    ldr  x11, [sp, x26, lsl #3]
    ldr  x12, [sp, w10, uxtw #3]
    str  x12, [sp, x26, lsl #3]
    str  x11, [sp, w10, uxtw #3]
    subs x26, x26, #1
    b.ne 3b
4:  ldr  x8, [x19]                  // queue them all, gain 1.0
    ldr  x1, [sp, x26, lsl #3]
    fmov s0, #1.0
    mov  x0, x19
    ldr  x8, [x8, #0x30]
    blr  x8
    add  x26, x26, #1
    cmp  x26, x27
    b.lo 4b
    ldp  x25, x26, [sp, #0x70]
    ldr  x27, [sp, #0x80]
    add  sp, sp, #0x90
    b    RACE_PLAY                  // 0x10af0c4, the function's play call

    .balign 4
race_songs:                         // offsets from race_songs
    .word s01 - race_songs, s02 - race_songs, s03 - race_songs, s04 - race_songs
    .word s05 - race_songs, s06 - race_songs, s07 - race_songs, s08 - race_songs
    .word s09 - race_songs, s10 - race_songs, s11 - race_songs, s12 - race_songs
    .word MENU_SONG - race_songs    // the Psychemagik remix = the menu song (#207)
s01: .asciz "audio/music/2013/Cern_Insignificance.mp3"
s02: .asciz "audio/music/2013/Cut_Copy_Take_Me_Over_Mylo_Remix.mp3"
s03: .asciz "audio/music/2013/HxdB_3rdeye_Transpacific.mp3"
s04: .asciz "audio/music/2013/Joelistics_Modern_World_Inst.mp3"
s05: .asciz "audio/music/2013/Johnathan_Boulet_Youre_A_Animal_Inst.mp3"
s06: .asciz "audio/music/2013/Midnight_Juggernauts_Road_To_Recovery_Inst.mp3"
s07: .asciz "audio/music/2013/Oplympic_Ayers_Lose_You_Inst.mp3"
s08: .asciz "audio/music/2013/Rusko_Everyday_Netsky_Remix.mp3"
s09: .asciz "audio/music/2013/Strange_Talk_Eskimo_Boy_Inst.mp3"
s10: .asciz "audio/music/2013/Triage_and_Chewie_Tesseract.mp3"
s11: .asciz "audio/music/2013/Van_She_Strangers_Inst.mp3"
s12: .asciz "audio/music/2013/Worlds_End_Press_Second_Day_Uptown_Inst.mp3"
    .balign 4
new_songs:                          // v9: EA's 14.0.1 race songs, offsets from new_songs
    .word CONNECTED_SONG - new_songs // Ryan_Kurt_Connected.mp3, in .rodata
    .word n02 - new_songs, n03 - new_songs, n04 - new_songs, n05 - new_songs
    .word n06 - new_songs, n07 - new_songs, n08 - new_songs, n09 - new_songs
    .word n10 - new_songs, n11 - new_songs, n12 - new_songs
n02: .asciz "audio/music/Ryan_Kurt_Further.mp3"
n03: .asciz "audio/music/Ryan_Kurt_Further_Corrupt_Remix.mp3"
n04: .asciz "audio/music/Ryan_Kurt_Red_Green.mp3"
n05: .asciz "audio/music/Ryan_Kurt_Strike.mp3"
n06: .asciz "audio/music/Ryan_Kurt_Taplein.mp3"
n07: .asciz "audio/music/Ryan_Kurt_Taplein_SIPPY_Remix.mp3"
n08: .asciz "audio/music/Ryan_Kurt_Time.mp3"
n09: .asciz "audio/music/Ryan_Kurt_Time_RICCI_Remix.mp3"
n10: .asciz "audio/music/Formula_E_EJ_Buenos_Aires.mp3"
n11: .asciz "audio/music/Formula_E_EJ_Clear_Blue_Sky.mp3"
n12: .asciz "audio/music/Formula_E_EJ_Ignition.mp3"
song_intro_2013:
    .asciz "audio/music/2013/IntroCinematic.mp3"
song_loading_ea:
    .asciz "audio/music/LoadingScreen_EA.mp3"
    .balign 4
