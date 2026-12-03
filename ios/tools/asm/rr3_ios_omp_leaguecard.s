// New code for ios/tools/rr3_ios_omp_leaguecard.py (`omp-leaguecard@v6`),
// the iOS port of tools/rr3_omp_leaguecard.py v6 (RealRacing3 14.0.1 iOS,
// i00), issue #961. Every site and how each twin was found:
// ios/docs/details/ios-patch-details.md ("OMP league card").
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// EA's 2018 C / B / A league card on the OMP screen, as Android's v6: each
// row shows its league's title and three tracks, its CURRENTLY RACING
// counter and its lock ("FINISH X MORE RACES ..."); a tap on a row plays
// that league (with omp-league), EA's EVENT SELECT / LEADERBOARD buttons
// act as today's tabs. One file, Android's four (rr3_omp_leaguecard.s,
// _load.s, _unlock.s v4 + v6 parts) in one.
//
// Hooks (card class OnlineMultiplayerCard_Details; iOS card = Android -
// 0x20 for the layout fields: root card+0x250 (Android +0x270), omp
// card+0x3e8 (Android +0x420)):
//   0x1001bd0dc  bl 0x100536ff0 (the layout load in the card setup,
//                Android 0xa9aec4) -> bl load_card: our layout, else today's.
//   0x1001be3ac  mov w1, #1 (today's car list in today's fill 0x1001be380,
//                Android 0xa9c2c0/0xa9c2c8) -> bl league: the player's league.
//   0x1001beb40  bl 0x10044ecc8 (CURRENTLY RACING in the card's draw,
//                Android 0xa9cac8 / 0xf74d0c) -> bl fill.
//   0x1001bd588  b.ne 0x1001bd910 (the tap handler 0x1001bd4f0's low branch,
//                Android 0xa9b574) -> b tap_low.
//   0x1001bd600  b.ne 0x1001bd910 (its high branch, Android 0xa9b5c4)
//                -> b tap.
//
// iOS libc++ std::string (24 bytes): short = characters at +0, size at
// byte +0x17 (bit 7 clear); long = data pointer +0, size +8, capacity
// +0x10 with bit 63 set (byte +0x17 bit 7). Android's had the flag in
// byte 0; every string read and built here uses the iOS form.
//
// Calls (i00 addresses, --defsym; Android twin in brackets):
//   find by name   root->vtable[+0x30](root, name, 0, 0)        [same slot]
//   SETTEXT  0x10053779c (label or null, std::string*)          [0x106a368]
//   SETVIS   0x100500d1c (component, bool), not null-safe;
//            `show` below adds the null check                    [0x106d1fc]
//   SETSPRITE 0x10051ae24 (GuiImage*, path)                      [0x10cfd8c]
//   COUNT    0x10044ecc8 (omp, league)                           [0xf74d0c]
//   NOW      0x100745b04 ([0x103252c58], 1)                      [0x14163f4]
//   GETTEXT  0x1000662cc (key) -> text                           [0x10aa8c8]
//   TRACK    0x10074fb7c ([0x103252c80], id) -> track; its name key
//            is the std::string at track+0x398                   [0x1422da4, +0x378]
//   LOADER   0x100536ff0 (component, name, x2)                   [0x106966c]
//
// Build (prints the bytes the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_omp_leaguecard.s -o c.o
//   ld.lld -Ttext=0x101ae2870 --section-start=.prr_b=0x102b525b0 \
//     --defsym=SETTEXT=0x10053779c --defsym=SETVIS=0x100500d1c \
//     --defsym=SETSPRITE=0x10051ae24 --defsym=COUNT=0x10044ecc8 \
//     --defsym=NOW=0x100745b04 --defsym=TIME_PTR=0x103252c58 \
//     --defsym=GETTEXT=0x1000662cc --defsym=TRACK=0x10074fb7c \
//     --defsym=TRACKS_PTR=0x103252c80 --defsym=LOADER=0x100536ff0 \
//     --defsym=TODAY=0x102578eb5 --defsym=INVITE=0x1001bd604 \
//     --defsym=TAB_EVENT=0x1001bd58c --defsym=TAB_LB=0x1001bd6a8 \
//     --defsym=MAIN_BTN=0x1001bd75c --defsym=TAP_EXIT=0x1001bd910 \
//     -e fill -o c.elf c.o
//   llvm-objcopy -O binary --only-section=.text c.elf a1.bin
//   llvm-objcopy -O binary --only-section=.prr_b c.elf a2.bin

    .set SPIN_DIGIT, 27             // index of the digit in t_spin
    .set ROOT, 0x250                // card: layout root (Android 0x270)
    .set OMP, 0x3e8                 // card: the OMP schedule object (Android 0x420)

    .text
// ---------------------------------------------------------------- fill
// x0 = omp, w1 = 1 (from the hooked call), x19 = card. Frame 0x100:
//   +0x60 std::string (24)  +0x80 name buffer (64)  +0xc0 text buffer (56)
    .globl fill
fill:
    stp  x29, x30, [sp, #-0x100]!
    mov  x29, sp
    stp  x20, x21, [sp, #0x10]
    stp  x22, x23, [sp, #0x20]
    stp  x24, x25, [sp, #0x30]
    stp  x26, x27, [sp, #0x40]
    str  x28, [sp, #0x50]
    mov  x20, x0                    // omp
    cbz  x20, fill_done
    ldr  x21, [x19, #ROOT]          // the card's layout root
    cbz  x21, fill_done
    adr  x1, t_left
    mov  w2, #1
    bl   mkname                     // "LEAGUE_LEFT_RECT_1"
    bl   find
    cbz  x0, fill_done              // not our layout
    ldr  w8, [x20, #0x1cc]
    cmp  w8, #4
    cset w28, eq                    // schedule synced
    mov  w22, #1                    // row n
row:
    mov  w23, #4
    sub  w23, w23, w22              // L = 4 - n
    // ---- labels: 1 = title, 2-4 = tracks (rowtext), 5-6 hidden
    mov  x25, xzr
    cbz  w28, 1f
    mov  x25, #4
1:  mov  w26, #1                    // m
lbl:
    adr  x1, t_car
    mov  w2, w22
    mov  w3, w26
    bl   mkname
    bl   find
    cbz  x0, lbl_next
    mov  x27, x0
    cmp  x26, x25
    b.hi lbl_hide
    mov  x0, x20
    mov  w1, w22
    mov  w2, w26
    add  x3, x29, #0xc0
    bl   rowtext
    mov  x1, x0
    mov  x0, x27
    bl   settext
    mov  x0, x27
    mov  w1, #1
    bl   show
    b    lbl_next
lbl_hide:
    mov  x0, x27
    mov  w1, wzr
    bl   show
lbl_next:
    add  w26, w26, #1
    cmp  w26, #6
    b.ls lbl
    // ---- counter
    mov  x0, x20
    mov  w1, w23
    bl   COUNT
    cmp  w0, #0
    csel w27, w0, wzr, gt
    mov  w8, #9999
    cmp  w27, w8
    csel w27, w27, w8, lt
    mov  w26, #4                    // digit 4 (units) .. 1
digit:
    mov  w8, #10
    udiv w9, w27, w8
    msub w10, w9, w8, w27           // this digit
    mov  w27, w9
    add  x0, x29, #0xc0
    adr  x1, s_om
    bl   copy                       // x0 = end of the copy
    adr  x1, t_spin
    bl   copy
    add  w10, w10, #'0'
    strb w10, [x29, #(0xc0 + SPIN_DIGIT)]
    adr  x1, t_count
    mov  w2, w22
    mov  w3, w26
    bl   mkname
    bl   find
    cbz  x0, 1f
    add  x1, x29, #0xc0
    bl   SETSPRITE
1:  subs w26, w26, #1
    b.ne digit
    // ---- lock
    ldr  w8, [x20, #0x80]           // 10536 field 41
    cmp  w28, #0
    csel w8, w8, wzr, ne            // only while synced
    sub  w9, w22, #1
    lsr  w8, w8, w9
    and  w27, w8, #1                // locked
    cmp  w22, #1
    b.eq 1f
    adr  x1, t_unlock
    mov  w2, w22
    bl   mkname
    bl   find
    mov  w1, w27
    bl   unlock                     // show/hide the frame, then "FINISH X MORE RACES"
1:  adr  x26, s_img_lock
    cbnz w27, 2f
    adr  x26, s_img_c
    cmp  w22, #2
    adr  x8, s_img_b
    csel x26, x8, x26, eq
    cmp  w22, #3
    adr  x8, s_img_a
    csel x26, x8, x26, eq
2:  add  x0, x29, #0xc0              // path = "online_multiplayer/" + image
    adr  x1, s_om
    bl   copy
    mov  x1, x26
    bl   copy
    add  x26, x29, #0xc0
    adr  x1, t_left
    mov  w2, w22
    bl   mkname
    bl   find
    cbz  x0, 3f
    mov  x1, x26
    bl   SETSPRITE
3:  adr  x1, t_right
    mov  w2, w22
    bl   mkname
    bl   find
    cbz  x0, 4f
    mov  x1, x26
    bl   SETSPRITE
4:  add  w22, w22, #1
    cmp  w22, #3
    b.ls row
    // ---- timer
    cbz  w28, fill_done
    adr  x1, s_time
    bl   find
    cbz  x0, fill_done
    mov  x27, x0
    ldr  w8, [x20, #0x26c]
    ldr  w9, [x20, #0x100]
    add  w24, w8, w9                // end
    adrp x8, TIME_PTR
    ldr  x0, [x8, :lo12:TIME_PTR]
    mov  w1, #1
    bl   NOW
    subs w24, w24, w0
    csel w24, w24, wzr, gt          // seconds left
    add  x0, x29, #0xc0
    mov  w8, #0x5180
    movk w8, #0x1, lsl #16          // 86400
    udiv w1, w24, w8
    msub w24, w1, w8, w24
    bl   putu
    mov  w9, #'d'
    strb w9, [x0], #1
    mov  w9, #' '
    strb w9, [x0], #1
    mov  w8, #3600
    udiv w1, w24, w8
    msub w24, w1, w8, w24
    bl   putu
    mov  w9, #'h'
    strb w9, [x0], #1
    mov  w9, #' '
    strb w9, [x0], #1
    mov  w8, #60
    udiv w1, w24, w8
    bl   putu
    mov  w9, #'m'
    strb w9, [x0], #1
    strb wzr, [x0]
    mov  x0, x27
    add  x1, x29, #0xc0
    bl   settext
fill_done:
    mov  x0, x20
    bl   league                     // w1 = the player's league (Android v2)
    ldr  x28, [sp, #0x50]
    ldp  x26, x27, [sp, #0x40]
    ldp  x24, x25, [sp, #0x30]
    ldp  x22, x23, [sp, #0x20]
    ldp  x20, x21, [sp, #0x10]
    ldp  x29, x30, [sp], #0x100
    b    COUNT                      // the hooked call's own result

// find: x1 = name -> x0 = root(x21)->vtable[+0x30](root, name, 0, 0)
find:
    stp  x29, x30, [sp, #-0x10]!
    mov  x0, x21
    ldr  x8, [x0]
    ldr  x8, [x8, #0x30]
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    ldp  x29, x30, [sp], #0x10
    ret

// show: x0 = component (may be null), w1 = visible. SETVIS has no null check.
show:
    cbz  x0, 1f
    and  w1, w1, #1
    b    SETVIS
1:  ret

// copy: x1 -> x0 (NUL included); returns x0 = the copied NUL. x8-x9 only.
copy:
    ldrb w9, [x1], #1
    strb w9, [x0], #1
    cbnz w9, copy
    sub  x0, x0, #1
    ret

// mkname: template x1 into the name buffer (x29+0x80); its first '#' becomes
// '0'+w2, a second '#' '0'+w3. Returns x1 = the buffer. x8-x10 only.
mkname:
    add  x8, x29, #0x80
    mov  x10, x8
1:  ldrb w9, [x1], #1
    cmp  w9, #'#'
    b.ne 2f
    add  w9, w2, #'0'
    mov  w2, w3
2:  strb w9, [x8], #1
    cbnz w9, 1b
    mov  x1, x10
    ret

// settext: x0 = label (may be null), x1 = text -> SETTEXT(label, the text as
// an iOS long std::string on fill's frame: data, size, capacity | 1 << 63;
// the callee copies it and never frees it).
settext:
    mov  x9, x1
1:  ldrb w8, [x9], #1
    cbnz w8, 1b
    sub  x9, x9, x1
    sub  x9, x9, #1                 // size
    stp  x1, x9, [x29, #0x60]       // data, size
    mov  x10, #-0x8000000000000000  // long form flag (bit 63 of the capacity word)
    add  x10, x10, x9
    add  x10, x10, #1
    str  x10, [x29, #0x70]
    add  x1, x29, #0x60
    b    SETTEXT                    // null-safe (0x10053779c: cbz x0, ret)

// putu: unsigned w1 in decimal at x0; returns x0 after it. x8-x12 only.
putu:
    mov  x10, x0
    mov  w11, #10
1:  udiv w12, w1, w11
    msub w9, w12, w11, w1
    add  w9, w9, #'0'
    strb w9, [x0], #1
    mov  w1, w12
    cbnz w1, 1b
    sub  x8, x0, #1                 // reverse x10..x8
2:  cmp  x10, x8
    b.hs 3f
    ldrb w9, [x10]
    ldrb w12, [x8]
    strb w12, [x10], #1
    strb w9, [x8], #-1
    b    2b
3:  ret

// ---------------------------------------------------------------- tap
// From 0x1001bd600 (b) in the tap handler 0x1001bd4f0, flags of its cmp at
// 0x1001bd5fc (the tapped id against the invite button 0x5c527279):
// x0 = the tapped component, x19 = card. Scratch only (x8-x15); x30 is the
// handler's to restore (saved on entry); sp and x29 are the handler's.
    .globl tap
tap:
    b.ne tap_names
    b    INVITE                     // equal: the invite branch 0x1001bd604, as i00
// From 0x1001bd588 (b): the low branch after the compare with today's ONLINE
// EVENT tab 0x5b304fec. EA's 2018 buttons (0x5293....) all end here.
    .globl tap_low
tap_low:
    b.ne tap_names
    b    TAB_EVENT                  // equal: the tab 0x1001bd58c, as i00
tap_names:
    ldrsb w9, [x0, #0x4f]           // the name std::string at +0x38
    add  x10, x0, #0x38             // short: inline
    ldr  x11, [x0, #0x38]           // long: data pointer
    cmp  w9, #0
    csel x10, x11, x10, lt          // x10 = name
    adr  x11, s_btn
    bl   prefix                     // x12 = after the prefix, or 0
    cbz  x12, tap_other
    ldrb w13, [x12]
    sub  w13, w13, #'1'             // n - 1
    cmp  w13, #2
    b.hi tap_out
    ldrb w14, [x12, #1]
    cbnz w14, tap_out
    ldr  x14, [x19, #OMP]           // omp
    cbz  x14, tap_out
    ldr  w15, [x14, #0x1cc]
    cmp  w15, #4
    b.ne tap_out
    ldr  w15, [x14, #0x80]          // field 41: locks
    lsr  w15, w15, w13
    tbnz w15, #0, tap_out
    mov  w15, #3
    sub  w15, w15, w13              // L = 4 - n
    str  w15, [x14, #0x1a8]         // field 32 slot: omp-league plays it
    b    MAIN_BTN                   // 0x1001bd75c: the card's Race Now
tap_other:
    adr  x11, s_lb
    bl   prefix
    cbz  x12, 1f
    ldrb w13, [x12]
    cbnz w13, 1f
    b    TAB_LB                     // 0x1001bd6a8, today's LEADERBOARD tab
1:  adr  x11, s_ev
    bl   prefix
    cbz  x12, tap_out
    ldrb w13, [x12]
    cbnz w13, tap_out
    b    TAB_EVENT
tap_out:
    b    TAP_EXIT                   // 0x1001bd910, as i00

// prefix: x10 = name, x11 = literal; x12 = name after the literal if the
// name starts with it, else 0. x8, x9, x12 only. (Its bl overwrites x30:
// the handler saved its own on entry, and tap_names leaves only by b.)
prefix:
    mov  x12, x10
1:  ldrb w8, [x11], #1
    cbz  w8, 2f
    ldrb w9, [x12], #1
    cmp  w8, w9
    b.eq 1b
    mov  x12, xzr
2:  ret

// ---------------------------------------------------------------- strings
s_om:       .asciz "online_multiplayer/"
s_time:     .asciz "HEADER_TIME_LEFT"
t_car:      .asciz "LEAGUE_CAR_NAME_#_#"
t_count:    .asciz "LEAGUE_RACING_COUNT_#_#"
t_unlock:   .asciz "LEAGUE_UNLOCK_FRAME_#"
t_left:     .asciz "LEAGUE_LEFT_RECT_#"
t_right:    .asciz "LEAGUE_RIGHT_RECT_#"
t_spin:     .asciz "spinner_0.png"
s_img_lock: .asciz "locked_clss_rect_copy.png"
s_img_c:    .asciz "c_clss_rect.png"
s_img_b:    .asciz "b_clss_rect_copy.png"
s_img_a:    .asciz "b_clss_rect_copy_2.png"
s_btn:      .asciz "ONLINE_MP_LEAGUE_BTN_"
s_lb:       .asciz "ONLINE_MP_LEADERBOARD_BTN"
s_ev:       .asciz "ONLINE_MP_EVENT_SELECT_BTN"
    .balign 4

// ================================================================ .prr_b (A2)
    .section .prr_b, "ax"

// load_card replaces `bl LOADER` at 0x1001bd0dc in the card setup
// (x19 = card; x0 = card+0x250, a new GuiComponent; x1 = today's
// name; x2 = card+0x220). It loads ours; if the component then has no
// children (vector +0x118..+0x120, as 0x1005370c0 reads it after a load;
// Android +0x138), it loads today's layout (TODAY, i00's own string) with
// the same component and x2. The setup reloads x0 after the call.
    .globl load_card
load_card:
    stp  x29, x30, [sp, #-16]!
    mov  x29, sp
    adr  x1, s_layout
    bl   LOADER                     // ours
    ldr  x0, [x19, #ROOT]
    ldp  x8, x9, [x0, #0x118]       // its children
    ldp  x29, x30, [sp], #16
    cmp  x8, x9
    b.ne 1f                         // loaded
    adrp x1, TODAY
    add  x1, x1, :lo12:TODAY        // today's layout
    add  x2, x19, #0x220
    b    LOADER                     // returns to 0x1001bd0e0
1:  ret

// league: x0 = the OMP schedule object -> w1 = its +0x1a8 (10536 field 32)
// when 1..3, else 1 (i00's constant). Uses w1 and w9 only (x0, x8 kept:
// at 0x1001be3ac x8 is the car list's result pointer).
    .globl league
league:
    ldr  w1, [x0, #0x1a8]
    sub  w9, w1, #1
    cmp  w9, #2
    b.ls 1f
    mov  w1, #1
1:  ret

// unlock: replaces the frame's show/hide in fill (rows 2, 3). Entry as
// show's: x0 = LEAGUE_UNLOCK_FRAME_n (or null), w1 = locked. In fill's
// state: w22 = n, x20 = omp, x21 = root, x29 = fill's frame (mkname, find,
// settext and putu use it; this code never moves x29). Only x0-x15 and
// its own stack are used.
//   locked: count = byte n-1 of 10536 field 41 (omp+0x80; CC v6.46+);
//   key = GAMETEXT_OMP_LEAGUE_LOCKED (0), ..._MESSAGE_SINGLE (1), else
//   ..._MESSAGE; text = GETTEXT(key) with "[n...]" -> the count and any
//   other "[...]" -> the previous league's letter ('E' - n); at most 240
//   bytes; LEAGUE_UNLOCK_TEXT_n = the text.
unlock:
    sub  sp, sp, #0x120
    stp  x0, x30, [sp]
    str  w1, [sp, #0x10]
    bl   show
    ldr  w1, [sp, #0x10]
    cbz  w1, 9f                     // open: the frame is hidden
    ldr  w8, [x20, #0x80]
    sub  w9, w22, #1
    lsl  w9, w9, #3
    lsr  w8, w8, w9
    and  w8, w8, #0xff              // races left (0 = unknown)
    str  w8, [sp, #0x14]
    adr  x0, k_locked
    cbz  w8, 1f
    adr  x0, k_single
    cmp  w8, #1
    b.eq 1f
    adr  x0, k_many
1:  bl   GETTEXT
    mov  x13, x0                    // source (x13-x15: putu uses x8-x12, w1)
    add  x0, sp, #0x20              // buffer
    add  x14, sp, #0x110            // stop here: room for a number and the NUL
2:  cmp  x0, x14
    b.hs 5f
    ldrb w9, [x13], #1
    cbz  w9, 5f
    cmp  w9, #'['
    b.eq 3f
    strb w9, [x0], #1
    b    2b
3:  ldrb w15, [x13]                 // 'n': the count, else the league letter
4:  ldrb w9, [x13], #1
    cbz  w9, 5f
    cmp  w9, #']'
    b.ne 4b
    cmp  w15, #'n'
    b.ne 6f
    ldr  w1, [sp, #0x14]
    bl   putu
    b    2b
6:  mov  w9, #'E'
    sub  w9, w9, w22                // row 2 (B) -> 'C', row 3 (A) -> 'B'
    strb w9, [x0], #1
    b    2b
5:  strb wzr, [x0]
    adr  x1, t_text
    mov  w2, w22
    bl   mkname
    bl   find
    add  x1, sp, #0x20
    bl   settext
9:  ldp  x0, x30, [sp]
    add  sp, sp, #0x120
    ret

// rowtext: x0 = omp, w1 = row n (1, 2, 3 = C, B, A), w2 = label m, x3 =
// fill's text buffer (56 bytes). Returns x0 = the text ("" in the buffer
// when there is none). Uses x0-x15 and 16 bytes of stack.
//   m = 1: part n-1 of 10536 field 18 (omp+0x128, std::string; "C|B|A"),
//          at most 47 characters;
//   m = 2..4: track id = the byte at omp + offs[(n-1)*3 + m-2]; 0 -> "";
//          else GETTEXT(the name key of TRACK([TRACKS_PTR], id)).
rowtext:
    str  x30, [sp, #-0x10]!
    strb wzr, [x3]
    cmp  w2, #1
    b.ne rt_track
    add  x8, x0, #0x128             // field 18 (std::string)
    ldrsb w9, [x8, #0x17]
    ldrb w11, [x8, #0x17]           // short: size byte, data inline
    mov  x10, x8
    ldp  x12, x13, [x8]             // long: data, size
    cmp  w9, #0
    csel x10, x12, x10, lt
    csel x11, x13, x11, lt
    add  x11, x10, x11              // end
    sub  w1, w1, #1                 // "|" to skip
1:  cbz  w1, 3f
2:  cmp  x10, x11
    b.hs rt_out                     // fewer parts
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.ne 2b
    sub  w1, w1, #1
    b    1b
3:  mov  x14, x3
    add  x15, x3, #47
4:  cmp  x10, x11
    b.hs 5f
    cmp  x14, x15
    b.hs 5f
    ldrb w9, [x10], #1
    cmp  w9, #'|'
    b.eq 5f
    strb w9, [x14], #1
    b    4b
5:  strb wzr, [x14]
    b    rt_out
rt_track:
    sub  w9, w2, #2                 // k
    cmp  w9, #2
    b.hi rt_out
    sub  w8, w1, #1
    cmp  w8, #2
    b.hi rt_out
    add  w8, w8, w8, lsl #1
    add  w8, w8, w9
    adr  x9, rt_offs
    ldrb w8, [x9, w8, uxtw]
    ldrb w1, [x0, x8]               // track id
    cbz  w1, rt_out
    str  x3, [sp, #8]
    adrp x0, TRACKS_PTR
    ldr  x0, [x0, :lo12:TRACKS_PTR] // the track list
    bl   TRACK
    ldr  x3, [sp, #8]
    cbz  x0, rt_out
    add  x8, x0, #0x398             // name key (std::string)
    ldrsb w9, [x8, #0x17]
    ldr  x10, [x8]
    cmp  w9, #0
    csel x0, x10, x8, lt
    bl   GETTEXT
    ldr  x30, [sp], #0x10
    ret
rt_out:
    mov  x0, x3
    ldr  x30, [sp], #0x10
    ret

s_layout:   .asciz "online_multiplayer/PRR_OMPLeagueCard.xml"
k_locked:   .asciz "GAMETEXT_OMP_LEAGUE_LOCKED"
k_single:   .asciz "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE_SINGLE"
k_many:     .asciz "GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE"
t_text:     .asciz "LEAGUE_UNLOCK_TEXT_#"
rt_offs:
    .byte 0x83, 0x87, 0x8b          // row 1, C: byte 3 of fields 41, 42, 43
    .byte 0x88, 0x89, 0x8a          // row 2, B: field 43 bytes 0-2
    .byte 0x84, 0x85, 0x86          // row 3, A: field 42 bytes 0-2
    .balign 4
