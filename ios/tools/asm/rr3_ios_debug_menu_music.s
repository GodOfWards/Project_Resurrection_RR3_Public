// New code for part "settings" v9..v12 of ios/tools/rr3_ios_debug_menu.py
// (iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5): PRR|Old soundtrack, issue #957.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// iOS port of the soundtrack code of tools/asm/rr3_debug_menu_settings.s
// (Android rr3_debug_menu.py part settings v8 and v9). It is added to the
// settings code of rr3_ios_debug_menu_settings.s (v7, or v8 with
// rr3_ios_graphics.py's hooks), which stays as it is but for two words:
//   0x102b51740  settings_load's `mov w0, #1` (label 9)  -> `b music_load`
//   0x102b51794  fill_record's `orr w8, w8, w11, lsl #1` -> `b music_fill`
// Build with --defsym=SHUFFLE=0 for settings v9/v10 (= Android settings v8:
// the new soundtrack plays the track's 3 songs) or SHUFFLE=1 for v11/v12
// (= Android settings v9: both soundtracks shuffle a whole list).
//
// The switch: static entry 216 (i00 label "System|Simulate Track Load
// Fail: ", 0x102587f77; its handler 0x1002b9090 flips the byte
// 0x103251ee8, SOUNDTRACK) becomes "PRR|Old soundtrack:". The byte is
// 0 = old (2013) soundtrack, 1 = new (EA's 14.0.1): 0 before the settings
// load, so a start's first songs are already the old ones. The tool also
//   - sends the handler's `b refresh` (0x1002b90a4) to toggle_saved, so a
//     tap writes the settings file;
//   - makes the refresh show ON at 0 (0x1002ed0ac `cmp w9, #0` -> `#1`);
//   - makes the two track-load readers of the byte read 0 (0x1006649f4,
//     0x100664cc8 `ldrb w8, [x8, #0xee8]` -> `mov w8, #0`), so the
//     simulated track-load failure is off.
// File: the same 28-byte debug_menu_settings.dat, version 4. Flags (+0x14)
// **bit 4** = old soundtrack OFF (= the byte), so no file or an older one
// means ON. Android uses bit 3; on iOS bits 2 and 3 are Simon's graphics
// flags (rr3_ios_graphics.py), whose save code ORs them into the same word
// after music_fill and keeps the other bits.
//
// Song sites (i00, the same shape as Android's: `adrp x1; add x1, x1, #lo`,
// then the music player's queue call `blr x8`, x8 = its vfunc +0x30 and
// x30 saved by the screen function):
//   0x10007c104  garage     add x1, x1, #0xf75  -> bl pick_garage
//   0x10007c19c  loading    add x1, x1, #0xfad  -> bl pick_loading
//   0x10007c260  intro film add x1, x1, #0xfce  -> bl pick_intro
//   0x100077c98  race music, the first of its two calls to the game's
//                random routine 0x10006e83c (shuffling the track's 3
//                songs) `bl 0x10006e83c` -> `b race_music`. The player is
//                the object at x19+0x148 (Android: [x19]); its queue
//                vfunc is [[x19+0x148]]+0x30 with x0 = x19+0x148, x1 = the
//                path, s0 = gain. The function copies its 3 gains from
//                0x102343390 (1.0, 1.0, 1.0), so 1.0 is used, as Android.
//                After queueing: 0x100077d20, the function's play call
//                (`add x0, x19, #0x148; bl 0x1009369d0`) and its string
//                clean-up.
// The menu song (Menu_Music.mp3, 0x102563f92) and the 2013 Psychemagik
// remix are the same file (#207), as on Android. Ryan_Kurt_Connected.mp3 is
// the game's own string (0x102563fed).
//
// Placed in three pieces (this tool's settings slot ends at 0x102b51c00;
// the paths don't fit in it, the iOS coordinator gave two more ranges):
//   .text       0x102b518b0, after the settings code (0x102b51600..0x102b518ac),
//               slot up to 0x102b51c00;
//   .songs      0x102b4fc80 (slot 0x102b4fc80..0x102b50000, the unused tail of
//               rr3_ios_omp_contact.py's slot; the last word before
//               __oslogstring stays zero): the old songs' table and paths,
//               the 2013 intro film and EA's loading song;
//   .songs_new  0x102b50980 (slot 0x102b50980..0x102b50c00, the unused tail
//               after rr3_ios_prr_secret.py's code), SHUFFLE=1 only: the
//               new songs' table and paths.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj --defsym=SHUFFLE=1 rr3_ios_debug_menu_music.s -o m.o
//   ld.lld -Ttext=0x102b518b0 --section-start=.songs=0x102b4fc80 \
//     --section-start=.songs_new=0x102b50980 \
//     --defsym=SOUNDTRACK=0x103251ee8 --defsym=RAND=0x10006e83c \
//     --defsym=FILL_BACK=0x102b51798 --defsym=LOAD_BACK=0x102b51744 \
//     --defsym=RAND_BACK=0x100077c9c --defsym=RACE_PLAY=0x100077d20 \
//     --defsym=GARAGE_SONG=0x102563f75 --defsym=MENU_SONG=0x102563f92 \
//     --defsym=LOADING_SONG=0x102563fad --defsym=INTRO_SONG=0x102563fce \
//     --defsym=CONNECTED_SONG=0x102563fed -e music_fill -o m.elf m.o
//   llvm-objcopy -O binary --only-section=.text m.elf m.text
//   llvm-objcopy -O binary --only-section=.songs m.elf m.songs
//   llvm-objcopy -O binary --only-section=.songs_new m.elf m.songs_new   (SHUFFLE=1)

    .text
// fill_record's flags: w8 = Offline | Pin date << 1 so far (the replaced
// orr), x0 = record, w10 = Override Server Time. Back to the store (or to
// rr3_ios_graphics.py's save hook, which ORs bits 2 and 3 and stores).
    .globl music_fill
music_fill:
    orr  w8, w8, w11, lsl #1
    adrp x9, SOUNDTRACK
    ldrb w9, [x9, :lo12:SOUNDTRACK]
    and  w9, w9, #1
    orr  w8, w8, w9, lsl #4         // bit 4 = old soundtrack OFF
    b    FILL_BACK

// settings_load's end (its record at sp+0x18): the byte = bit 4 of the
// flags; a file without the magic counts as no file (old soundtrack).
// Returns w0 = 1, as settings_load must.
music_load:
    ldr  w8, [sp, #0x18]            // magic
    mov  w11, #0x5252               // "RRDM"
    movk w11, #0x4d44, lsl #16
    ldr  w9, [sp, #0x2c]            // flags
    ubfx w9, w9, #4, #1
    cmp  w8, w11
    csel w9, w9, wzr, eq
    adrp x8, SOUNDTRACK
    strb w9, [x8, :lo12:SOUNDTRACK]
    mov  w0, #1
    b    LOAD_BACK

// w9 = 1 if the new soundtrack is on. Leaf, uses x9 only.
new_on:
    adrp x9, SOUNDTRACK
    ldrb w9, [x9, :lo12:SOUNDTRACK]
    and  w9, w9, #1
    ret

// Screen songs: each replaces the `add x1, x1, #lo` after `adrp x1, page`.
// x8 (the queue vfunc) and x0 stay; x30 is the screen function's saved one.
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
    adrp x1, song_loading_ea
    add  x1, x1, :lo12:song_loading_ea
1:  ret  x10

// Intro film: the 2013 song is served as 2013/IntroCinematic.mp3.
pick_intro:
    mov  x10, x30
    add  x1, x1, :lo12:INTRO_SONG
    bl   new_on
    cbnz w9, 1f
    adrp x1, song_intro_2013
    add  x1, x1, :lo12:song_intro_2013
1:  ret  x10

// Race music, from 0x100077c98 (x19 = the screen object, its player at
// +0x148; the track's three songs are built and their gains copied).
// Old soundtrack: the 13 old race songs, shuffled, all queued. New:
// SHUFFLE=0 the game's own shuffle of the track's 3 songs (the replaced
// call, then back); SHUFFLE=1 EA's 12 race songs, shuffled, all queued.
// Then the function's play call 0x100077d20.
race_music:
    bl   new_on
    adrp x10, race_songs            // old: 13 songs
    add  x10, x10, :lo12:race_songs
    mov  x11, #13
    cbz  w9, 1f
.if SHUFFLE
    adrp x10, new_songs             // new: 12 songs
    add  x10, x10, :lo12:new_songs
    mov  x11, #12
.else
    bl   RAND                       // new: the track's 3 songs, as before
    b    RAND_BACK
.endif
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
4:  ldr  x8, [x19, #0x148]          // queue them all, gain 1.0
    ldr  x1, [sp, x26, lsl #3]
    fmov s0, #1.0
    add  x0, x19, #0x148
    ldr  x8, [x8, #0x30]
    blr  x8
    add  x26, x26, #1
    cmp  x26, x27
    b.lo 4b
    ldp  x25, x26, [sp, #0x70]
    ldr  x27, [sp, #0x80]
    add  sp, sp, #0x90
    b    RACE_PLAY                  // 0x100077d20, the function's play call

    .section .songs, "a"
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
song_intro_2013:
    .asciz "audio/music/2013/IntroCinematic.mp3"
song_loading_ea:
    .asciz "audio/music/LoadingScreen_EA.mp3"
    .balign 4

.if SHUFFLE
    .section .songs_new, "a"
    .balign 4
new_songs:                          // EA's 14.0.1 race songs, offsets from new_songs
    .word CONNECTED_SONG - new_songs // Ryan_Kurt_Connected.mp3, the game's string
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
    .balign 4
.endif
