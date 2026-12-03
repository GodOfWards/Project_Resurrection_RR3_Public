// New code for tools/rr3_omp_leaguecard.py v9 (`omp-leaguecard@v9`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1109 D1,
// analysis/custom-rooms.md section 9. Part of Project Resurrection's work
// on Real Racing 3. Not affiliated with, endorsed or supported by
// Electronic Arts.
//
// A native room list in the OMP screen's ROOMS tab: a third panel
// (online_multiplayer/PRR_OMPRooms, rr3_omp_leaguecard_data.py v12) next to
// the card and the leaderboard, filled from 10536 field 18 after the league
// titles: "C|B|A|name1|info1|players1|link1|name2|...", 4 parts per room, at
// most 5 rooms (CC, --omp-rooms-build). A row's JOIN hands its link to
// EA's invite parser 0xf78bcc(text, link): EA's ONLINE MULTIPLAYER popup with
// our text, ACCEPT -> car select -> lobby. Without the layout on the phone
// the ROOMS tab opens the site, as v8.
//
// Cave 0xfedf4c..0xfeeb98 (3148 bytes, tables/lib-code-caves.csv; requires
// nothing): an unreferenced benchmark-table filler right after the 0xfec9c4
// cave.
//
// The card object (OnlineMultiplayerCard_Details, ctor 0xa9ab34, 0x440
// bytes, every field used) grows to 0x450: +0x440 = the rooms panel,
// +0x448 = the ROOMS tab button. Both 0 when there is no panel.
//
// Hooks (x19 = the card at every one of them):
//   0xa99d94  mov w0, #0x440 -> #0x450 (its only `new`)
//   0xa99d98  bl new -> bl new0: new, then zero +0x440..+0x44f (setup may
//             not run: the ctor skips it without the top bar or
//             CONTENT_FRAME, and the fill hook runs on every draw).
//   0xa9aefc  ldr x0, [x19, #0x270] -> bl rooms_setup (card setup, right
//             after EA adds its two panels to CONTENT_FRAME; x20 = card +
//             0x240, the listener every layout load gets). Makes a
//             GuiComponent as EA does (new 0x240, 0x10ba7ec with the class
//             in [GOT 0x1f6dd38]), loads PRR_OMPRooms into it with card +
//             0x240 (so its buttons tap into the card's handler 0xa9b4dc),
//             adds it to CONTENT_FRAME (+0x268) hidden. When the file is on
//             the phone (children), +0x440 = the panel and +0x448 = the
//             card's find by id (vtable +0x28) of PRR_ROOMS_BTN
//             (1700000030). Ends with the moved ldr.
//   0xa9b748  mov x0, x19 -> bl rooms_off_lb (LEADERBOARD tab, after EA's
//             show / enable calls): hide the panel, enable ROOMS, then the
//             moved mov; returns into `bl 0xa9b868`.
//   0xa9b78c  b 0xa9b83c -> b rooms_off_ev (ONLINE EVENT tab): the same,
//             then 0xa9b83c (the handler's exit).
//   0xa9cac8  bl fill (v1-v8) -> bl fill_rooms: fill as before, then
//             rooms_fill; returns fill's w0.
//   0x1151aa4 (v8 rooms_tap) bl open_rooms_login -> bl rooms_show.
//   0x1151aac (v8 rooms_tap) b TAP_NAMES -> b join_tap.
//
// rooms_show (ROOMS tap): no panel (+0x440 = 0) -> open_rooms_login (v8).
//   Else state +0x260 = 3; card and leaderboard panels hidden, ours shown;
//   ONLINE EVENT (+0x298) and LEADERBOARD (+0x2a0) enabled, ROOMS (+0x448)
//   disabled (the selected tab is the disabled one, as EA's); then
//   SyncData(omp, 1) (0xf753d4, as omp-league@v3): the reply's "schedule
//   synced" listener (0xa9afdc) redraws the card (0xa9c7b0 -> 0xa9cac8), so
//   the rows refresh when it lands; and rooms_fill now with the list the
//   phone already has.
//
// rooms_fill: 0x100 frame like v1's fill, whose helpers it calls (find
//   0xfedb58 with x21 = root, mkname 0xfedb90 at x29+0x80, settext 0xfedbbc
//   with the string at x29+0x60); text buffer x29+0xc0 (56 bytes). For row
//   n = 1..5 (room k = n - 1): name = part 3+4k; ROOM_ROW_n shown only when
//   the name isn't empty; then ROOM_NAME_n = name, ROOM_INFO_n = part 4+4k,
//   ROOM_PLAYERS_n = part 5+4k. ROOMS_EMPTY shown when no row is. No omp
//   object = no rooms.
//
// part(omp x0, i w1, buf x2, size w3): part i of 10536 field 18 (omp+0x128,
//   a libc++ std::string, short or long, as rowtext reads it), up to the
//   next '|' or the end, at most size-1 characters, NUL-terminated. Returns
//   x0 = its length (0 when there is no such part or no omp). x8-x15 only.
//
// join_tap (ids above 0x5b304ff5 that aren't ROOMS; w8 = id, x0 = the
//   tapped component, x19 = card):
//   1700000101..105 = JOIN on row 1..5: link = part 6+4k (128-byte stack
//     buffer: at most 127 characters, 0xf78c4c's strncpy limit); an empty
//     link does nothing. text = name (part 3+4k, at most 55), then " - "
//     and the start time: what follows the last " - " of info (CC writes
//     "Spa - 3 laps - B League - in 25 min" / "... - when full"); at most
//     127 in all. An empty name gives " " (a non-empty text is what makes
//     0xf78bcc show the popup instead of joining at once). Then
//     JOIN(text, link) (0xf78bcc: it finds the OMP schedule itself; both
//     strings are copied).
//   1700000106 = OPEN SITE: open_rooms_login (v8's opener).
//   Then the handler's exit 0xa9b83c (x21 = the stack guard, untouched).
//   Anything else -> TAP_NAMES with x0 unchanged, as v8.
//
// Build (the test compares these bytes with the tool's):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_omp_leaguecard_rooms_panel.s -o p.o
//   ld.lld -Ttext=0xfedf4c --defsym=NEW=0x1e17b40 --defsym=CLASS_GOT=0x1f6dd38
//          --defsym=CTOR=0x10ba7ec --defsym=LOADER=0x106966c --defsym=ADDCHILD=0x10ba764
//          --defsym=SHOW=0x106d1fc --defsym=SETEN=0x10bd978 --defsym=SYNC=0xf753d4
//          --defsym=JOIN=0xf78bcc --defsym=FILL=0xfed86c --defsym=FIND=0xfedb58
//          --defsym=MKNAME=0xfedb90 --defsym=SETTEXT_H=0xfedbbc --defsym=TAP_EXIT=0xa9b83c
//          --defsym=TAP_NAMES=0xfedc44 --defsym=OPEN_ROOMS_LOGIN=0x1151bb0
//          -e new0 -o p.elf p.o
//   llvm-objcopy -O binary --only-section=.text p.elf panel.bin

    .equ ROOMS_ID, 1700000030       // PRR_ROOMS_BTN (data v10+)
    .equ JOIN_ID, 1700000101        // ROOM_JOIN_1; +1..+4 rows 2-5, +5 ROOMS_SITE
    .equ ROOMS, 0x440               // card fields (new in v9)
    .equ ROOMS_BTN, 0x448

    .text
    .globl new0
new0:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   NEW
    add  x8, x0, #ROOMS
    stp  xzr, xzr, [x8]             // +0x440, +0x448
    ldp  x29, x30, [sp], #16
    ret

    .globl rooms_setup
rooms_setup:
    stp  x29, x30, [sp, #-32]!
    mov  x29, sp
    str  x21, [sp, #16]
    mov  w0, #0x240
    bl   NEW
    mov  x21, x0
    adrp x1, CLASS_GOT
    ldr  x1, [x1, :lo12:CLASS_GOT]
    bl   CTOR                       // as EA's panels (0xa9ae94)
    mov  x0, x21
    adr  x1, s_layout
    add  x2, x19, #0x240
    bl   LOADER
    ldr  x0, [x19, #0x268]          // CONTENT_FRAME
    mov  x1, x21
    mov  w2, #-1
    bl   ADDCHILD                   // the card owns it from here, loaded or not
    mov  x0, x21
    mov  w1, #0
    bl   SHOW                       // hidden
    ldp  x8, x9, [x21, #0x138]      // children?
    cmp  x8, x9
    b.eq 1f                         // the file isn't on the phone: no panel (v8's site)
    str  x21, [x19, #ROOMS]
    ldr  x8, [x19]
    ldr  x8, [x8, #0x28]            // find by id, as EA's MAIN_BTN (0xa9ae1c)
    mov  x0, x19
    mov  w1, #(ROOMS_ID & 0xffff)
    movk w1, #(ROOMS_ID >> 16), lsl #16
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    str  x0, [x19, #ROOMS_BTN]
1:  ldr  x21, [sp, #16]
    ldp  x29, x30, [sp], #32
    ldr  x0, [x19, #0x270]          // the moved instruction
    ret

// rooms_off: hide the panel, enable ROOMS (both only if set).
rooms_off:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    ldr  x0, [x19, #ROOMS]
    mov  w1, #0
    bl   SHOW                       // null-safe
    ldr  x0, [x19, #ROOMS_BTN]
    cbz  x0, 1f
    mov  w1, #1
    bl   SETEN
1:  ldp  x29, x30, [sp], #16
    ret

    .globl rooms_off_lb
rooms_off_lb:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    bl   rooms_off
    mov  x0, x19                    // the moved instruction
    ldp  x29, x30, [sp], #16
    ret

    .globl rooms_off_ev
rooms_off_ev:
    bl   rooms_off                  // x30 is the handler's to restore (saved on entry)
    b    TAP_EXIT

    .globl rooms_show
rooms_show:
    ldr  x8, [x19, #ROOMS]
    cbnz x8, 0f
    b    OPEN_ROOMS_LOGIN           // no panel: the site, as v8 (returns to rooms_tap)
0:  stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    mov  w8, #3
    str  w8, [x19, #0x260]          // tab state 3 = rooms
    ldr  x0, [x19, #0x270]
    mov  w1, #0
    bl   SHOW
    ldr  x0, [x19, #0x278]
    mov  w1, #0
    bl   SHOW
    ldr  x0, [x19, #ROOMS]
    mov  w1, #1
    bl   SHOW
    ldr  x0, [x19, #0x298]          // ONLINE EVENT
    cbz  x0, 1f
    mov  w1, #1
    bl   SETEN
1:  ldr  x0, [x19, #0x2a0]          // LEADERBOARD
    cbz  x0, 2f
    mov  w1, #1
    bl   SETEN
2:  ldr  x0, [x19, #ROOMS_BTN]
    cbz  x0, 3f
    mov  w1, #0
    bl   SETEN
3:  ldr  x0, [x19, #0x420]          // the OMP schedule
    cbz  x0, 4f
    mov  w1, #1
    bl   SYNC                       // forced 10536: the reply redraws the card
4:  bl   rooms_fill                 // the list the phone has now
    ldp  x29, x30, [sp], #16
    ret

    .globl fill_rooms
fill_rooms:
    stp  x29, x30, [sp, #-32]!
    mov  x29, sp
    bl   FILL                       // v1-v8's fill, same arguments
    str  x0, [sp, #16]
    bl   rooms_fill
    ldr  x0, [sp, #16]              // fill's result (0xf74d0c's)
    ldp  x29, x30, [sp], #32
    ret

    .globl rooms_fill
rooms_fill:
    stp  x29, x30, [sp, #-0x100]!
    mov  x29, sp
    stp  x20, x21, [sp, #0x10]
    stp  x22, x23, [sp, #0x20]
    str  x24, [sp, #0x30]
    ldr  x21, [x19, #ROOMS]         // root for find
    cbz  x21, 9f
    ldr  x20, [x19, #0x420]         // omp (may be 0: no rooms)
    mov  w22, #0                    // k
    mov  w23, #0                    // rows shown
1:  mov  x0, x20
    lsl  w1, w22, #2
    add  w1, w1, #3                 // name
    add  x2, x29, #0xc0
    mov  w3, #56
    bl   part
    mov  w24, w0
    adr  x1, t_row
    add  w2, w22, #1
    bl   MKNAME
    bl   FIND
    cmp  w24, #0
    cset w1, ne
    bl   SHOW
    cbz  w24, 2f
    add  w23, w23, #1
    adr  x1, t_name
    add  w2, w22, #1
    bl   MKNAME
    bl   FIND
    add  x1, x29, #0xc0
    bl   SETTEXT_H                  // null-safe
    mov  x0, x20
    lsl  w1, w22, #2
    add  w1, w1, #4                 // info
    add  x2, x29, #0xc0
    mov  w3, #56
    bl   part
    adr  x1, t_info
    add  w2, w22, #1
    bl   MKNAME
    bl   FIND
    add  x1, x29, #0xc0
    bl   SETTEXT_H
    mov  x0, x20
    lsl  w1, w22, #2
    add  w1, w1, #5                 // players
    add  x2, x29, #0xc0
    mov  w3, #56
    bl   part
    adr  x1, t_players
    add  w2, w22, #1
    bl   MKNAME
    bl   FIND
    add  x1, x29, #0xc0
    bl   SETTEXT_H
2:  add  w22, w22, #1
    cmp  w22, #5
    b.lo 1b
    adr  x1, t_empty
    bl   FIND
    cmp  w23, #0
    cset w1, eq
    bl   SHOW
9:  ldr  x24, [sp, #0x30]
    ldp  x22, x23, [sp, #0x20]
    ldp  x20, x21, [sp, #0x10]
    ldp  x29, x30, [sp], #0x100
    ret

    .globl part
part:
    strb wzr, [x2]
    cbz  x0, 9f
    add  x8, x0, #0x128             // field 18 (std::string)
    ldrb w9, [x8]
    add  x10, x8, #1                // short: data at +1,
    lsr  x11, x9, #1                //   size = byte 0 / 2
    ldr  x12, [x8, #0x10]           // long: data,
    ldr  x13, [x8, #8]              //   size
    tst  w9, #1
    csel x10, x12, x10, ne
    csel x11, x13, x11, ne
    add  x11, x10, x11              // end
1:  cbz  w1, 3f
2:  cmp  x10, x11
    b.hs 9f                         // fewer parts
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.ne 2b
    sub  w1, w1, #1
    b    1b
3:  mov  x12, x2
    add  x13, x2, w3, uxtw
    sub  x13, x13, #1               // room for the NUL
4:  cmp  x10, x11
    b.hs 5f
    cmp  x12, x13
    b.hs 5f
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.eq 5f
    strb w9, [x12], #1
    b    4b
5:  strb wzr, [x12]
    sub  x0, x12, x2
    ret
9:  mov  x0, #0
    ret

    .globl join_tap
join_tap:
    mov  w9, #(JOIN_ID & 0xffff)
    movk w9, #(JOIN_ID >> 16), lsl #16
    sub  w10, w8, w9
    cmp  w10, #5
    b.eq 8f                         // OPEN SITE
    b.hi TAP_NAMES                  // not ours (unsigned: below JOIN_ID too)
    stp  x29, x30, [sp, #-0x160]!
    mov  x29, sp
    str  x20, [sp, #0x150]
    mov  w20, w10                   // k
    ldr  x0, [x19, #0x420]
    lsl  w1, w20, #2
    add  w1, w1, #6                 // link
    add  x2, sp, #0x10              // [0x10, 0x90): 128 bytes
    mov  w3, #128
    bl   part
    cbz  x0, 7f                     // no link: nothing to join
    ldr  x0, [x19, #0x420]
    lsl  w1, w20, #2
    add  w1, w1, #4                 // info
    add  x2, sp, #0x110             // [0x110, 0x148): 56 bytes
    mov  w3, #56
    bl   part
    ldr  x0, [x19, #0x420]
    lsl  w1, w20, #2
    add  w1, w1, #3                 // name, into the text buffer
    add  x2, sp, #0x90              // [0x90, 0x110): 128 bytes
    mov  w3, #56
    bl   part
    add  x12, sp, #0x90
    add  x12, x12, x0               // end of the name
    cbnz x0, 1f
    mov  w9, #' '                   // no name: " " (still a popup)
    strb w9, [x12], #1
    strb wzr, [x12]
    b    6f
1:  add  x9, sp, #0x110             // the start time: after the last " - " of info
    mov  x14, #0
2:  ldrb w10, [x9]
    cbz  w10, 4f
    cmp  w10, #' '
    b.ne 3f
    ldrb w11, [x9, #1]
    cmp  w11, #'-'
    b.ne 3f
    ldrb w11, [x9, #2]
    cmp  w11, #' '
    b.ne 3f
    add  x14, x9, #3
3:  add  x9, x9, #1
    b    2b
4:  cbz  x14, 6f                    // none: the name alone
    ldrb w10, [x14]
    cbz  w10, 6f
    adr  x15, s_sep
    add  x13, sp, #0x10f            // last byte of the text buffer: the NUL
5:  ldrb w10, [x15], #1             // " - ", then the start
    cbnz w10, 51f
    cbz  x14, 52f
    mov  x15, x14
    mov  x14, #0
    b    5b
51: cmp  x12, x13
    b.hs 52f
    strb w10, [x12], #1
    b    5b
52: strb wzr, [x12]
6:  add  x0, sp, #0x90              // text
    add  x1, sp, #0x10              // link
    bl   JOIN
7:  ldr  x20, [sp, #0x150]
    ldp  x29, x30, [sp], #0x160
    b    TAP_EXIT
8:  bl   OPEN_ROOMS_LOGIN
    b    TAP_EXIT

s_layout:   .asciz "online_multiplayer/PRR_OMPRooms.xml"
t_row:      .asciz "ROOM_ROW_#"
t_name:     .asciz "ROOM_NAME_#"
t_info:     .asciz "ROOM_INFO_#"
t_players:  .asciz "ROOM_PLAYERS_#"
t_empty:    .asciz "ROOMS_EMPTY"
s_sep:      .asciz " - "
    .balign 4
