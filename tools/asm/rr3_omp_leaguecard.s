// New code for tools/rr3_omp_leaguecard.py v2 (`omp-leaguecard@v2`; v1 below
// differs in one word, see fill_done)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #961 stage 2.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// EA's 2018 C / B / A league card on the OMP screen. The layout is our game
// file online_multiplayer/PRR_OMPLeagueCard (tools/rr3_omp_leaguecard_data.py);
// the art is EA's 2018 OMP atlas. Three hooks in the card class
// OnlineMultiplayerCard_Details (analysis/omp-card-leagues.md, #961):
//
//  0xa9aeb4/0xa9aeb8  adrp/add x1 of the card's layout name: s_layout below
//                     instead of "online_multiplayer/OnlineMultiplayerLandingCardActive.xml".
//  0xa9cac8           bl 0xf74d0c (CURRENTLY RACING, league 1, in the card's
//                     draw 0xa9c7b0, reached on every redraw, x19 = card)
//                     -> bl fill: fills the rows and the timer, then returns
//                     0xf74d0c(omp, 1) as before (v2: 0xf74d0c(omp, league),
//                     LEAGUE = 0xfecaa8 in rr3_omp_leaguecard_load.s).
//  0xa9b5c4           b.ne 0xa9b83c (the tap handler 0xa9b4dc's "not one of
//                     today's buttons") -> b tap (b.ne can't reach the cave):
//                     tap goes back to 0xa9b5c8 when the flags say "equal"
//                     (today's INVITE_FRIEND_BUTTON), else checks EA's
//                     buttons by name.
//
// Rows n = 1, 2, 3 from the top are our leagues C, B, A; the lib's league
// is L = 4 - n (1 = A). Per row:
//   LEAGUE_CAR_NAME_n_1..6   car names of the list omp+0xb8 + (L-1)*0x18
//                            (vector<Car*>; only while omp+0x1cc == 4),
//                            name = 0xc66c10(car, 5, 1); unused ones hidden
//   LEAGUE_RACING_COUNT_n_1..4  "online_multiplayer/spinner_<d>.png", the
//                            digits of min(9999, max(0, 0xf74d0c(omp, L)))
//   lock = bit (n-1) of 10536 field 41 (omp+0x80; CC sets it, 0 = all open):
//     LEAGUE_UNLOCK_FRAME_n (n = 2, 3) shown when locked;
//     LEAGUE_LEFT_RECT_n / LEAGUE_RIGHT_RECT_n: locked_clss_rect_copy.png
//     when locked, else the row's own image (as 6.3's RefreshLeagueButtonImages)
// HEADER_TIME_LEFT = "<d>d <h>h <m>m" until omp+0x26c (sync time) + omp+0x100
// (10536 field 3), now = 0x14163f4([GOT 0x1f6d5b8], 1), as 0xf75790 does.
// Nothing happens unless the layout has LEAGUE_LEFT_RECT_1 (today's card: no change).
//
// Taps (in the handler's frame; x0 = the tapped component, x19 = card; the
// component's name is a libc++ string at +0x38: short text at +0x39, long
// pointer at +0x48, flag bit 0 of +0x38):
//   ONLINE_MP_LEAGUE_BTN_n   locked (bit n-1 of field 41) or schedule not
//                            synced: nothing; else omp+0x1a8 (field 32) = L
//                            and on to MAIN_BTN's branch 0xa9b6f8 (Race Now):
//                            omp-league@v1's cave then plays league L
//   ONLINE_MP_EVENT_SELECT_BTN -> 0xa9b578 (today's ONLINE EVENT tab)
//   ONLINE_MP_LEADERBOARD_BTN  -> 0xa9b650 (today's LEADERBOARD tab)
//   anything else              -> 0xa9b83c (as develified)
//
// Calls (develified addresses, --defsym): find by name = root->vtable[+0x30]
// (root, name, 0, 0); SETTEXT 0x106a368 (label, std::string*, null-safe);
// SHOW 0x106d1fc (component, bool, null-safe); SETSPRITE 0x10cfd8c
// (GuiImage*, path); CARNAME 0xc66c10; COUNT 0xf74d0c; NOW 0x14163f4;
// STRLEN 0x1e17bf0 (plt). Strings for SETTEXT are libc++ long strings
// {cap | 1, size, data} on this frame, pointing at our buffers (copied by
// the callee, never freed).
//
// v6 (assemble with --defsym=V6=1): LEAGUE_CAR_NAME_n_1 = the row's title,
// n_2..4 = its three tracks, from rowtext (tools/asm/rr3_omp_leaguecard_unlock.s,
// .prr_rowtext); n_5, n_6 hidden. Two places differ from v5 (count = 4, and
// the five words of the name call); everything else is v5's.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj [--defsym=V6=1] rr3_omp_leaguecard.s -o c.o
//   ld.lld -Ttext=0xfed86c --defsym=... -e fill -o c.elf c.o   (see the test; v2 adds LEAGUE)
//   llvm-objcopy -O binary --only-section=.text c.elf c.bin

    .set SPIN_DIGIT, 27             // index of the digit in t_spin
    .text
    .globl fill
// ---------------------------------------------------------------- fill
// x0 = omp, w1 = 1 (from the hooked call), x19 = card. Frame 0x100:
//   +0x60 std::string (24)  +0x80 name buffer (64)  +0xc0 text buffer (56)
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
    ldr  x21, [x19, #0x270]         // the card's layout root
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
    // ---- cars
    mov  x24, xzr
    mov  x25, xzr
    cbz  w28, 1f
    sub  w8, w23, #1
    mov  w9, #0x18
    umull x8, w8, w9
    add  x8, x8, x20
    ldp  x24, x9, [x8, #0xb8]       // begin, end
    sub  x25, x9, x24
.ifdef V6
    mov  x25, #4                    // v6: title + three tracks (labels 5, 6 hidden)
.else
    asr  x25, x25, #3               // count
.endif
1:  mov  w26, #1                    // m
car:
    adr  x1, t_car
    mov  w2, w22
    mov  w3, w26
    bl   mkname
    bl   find
    cbz  x0, car_next
    mov  x27, x0
    cmp  x26, x25
    b.hi car_hide
.ifdef V6
    mov  x0, x20                    // v6: rowtext(omp, n, m, text buffer), 0x1151938
    mov  w1, w22
    mov  w2, w26
    add  x3, x29, #0xc0
    bl   ROWTEXT
.else
    sub  x8, x26, #1
    ldr  x0, [x24, x8, lsl #3]
    mov  w1, #5
    mov  w2, #1
    bl   CARTEXT                    // v5: carname_text (0x1151914), the name's characters; v1-v4: bl CARNAME
.endif
    mov  x1, x0
    mov  x0, x27
    bl   settext
    mov  x0, x27
    mov  w1, #1
    bl   SHOW
    b    car_next
car_hide:
    mov  x0, x27
    mov  w1, wzr
    bl   SHOW
car_next:
    add  w26, w26, #1
    cmp  w26, #6
    b.ls car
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
    bl   UNLOCK                     // v4: SHOW, then "FINISH X MORE RACES" (rr3_omp_leaguecard_unlock.s); v1-v3: bl SHOW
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
    adrp x8, GOT_TIME
    ldr  x8, [x8, #:lo12:GOT_TIME]
    ldr  x0, [x8]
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
    bl   LEAGUE                     // v2: w1 = the player's league (omp+0x1a8, 1..3, else 1); was mov w1, #1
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

// settext: x0 = label (may be null), x1 = text -> SETTEXT(label, long string)
settext:
    stp  x29, x30, [sp, #-0x30]!
    stp  x0, x1, [sp, #0x10]
    mov  x0, x1
    bl   STRLEN
    ldp  x8, x9, [sp, #0x10]        // label, text
    add  x10, x0, #0x10
    orr  x10, x10, #1               // cap | 1 = long string
    str  x10, [x29, #0x60]          // the fill frame's string: cap,
    str  x0, [x29, #0x68]           //   size,
    str  x9, [x29, #0x70]           //   data
    mov  x0, x8
    add  x1, x29, #0x60
    bl   SETTEXT
    ldp  x29, x30, [sp], #0x30
    ret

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
// From 0xa9b5c4 (b) in the tap handler, flags of its cmp at 0xa9b5c0: x0 = component, x19 = card.
// Scratch only (x8-x15); x30 is the handler's to restore (saved on entry).
    .globl tap
tap:
    b.ne tap_names                  // flags of 0xa9b5c0 (cmp with INVITE_FRIEND_BUTTON's id)
    b    INVITE                     // equal: today's invite branch 0xa9b5c8, as develified
    .globl tap_names
tap_names:                          // v3: also from tap_low (0xfed7f8), for ids below 0x5b304ff5
    ldrb w9, [x0, #0x38]
    add  x10, x0, #0x39
    ldr  x11, [x0, #0x48]
    tst  w9, #1
    csel x10, x11, x10, ne          // x10 = name
    adr  x11, s_btn
    bl   prefix                     // x12 = after the prefix, or 0
    cbz  x12, tap_other
    ldrb w13, [x12]
    sub  w13, w13, #'1'             // n - 1
    cmp  w13, #2
    b.hi tap_out
    ldrb w14, [x12, #1]
    cbnz w14, tap_out
    ldr  x14, [x19, #0x420]         // omp
    cbz  x14, tap_out
    ldr  w15, [x14, #0x1cc]
    cmp  w15, #4
    b.ne tap_out
    ldr  w15, [x14, #0x80]          // field 41: locks
    lsr  w15, w15, w13
    tbnz w15, #0, tap_out
    mov  w15, #3
    sub  w15, w15, w13              // L = 4 - n
    str  w15, [x14, #0x1a8]         // field 32 slot: omp-league@v1 plays it
    b    MAIN_BTN
tap_other:
    adr  x11, s_lb
    bl   prefix
    cbz  x12, 1f
    ldrb w13, [x12]
    cbnz w13, 1f
    b    TAB_LB
1:  adr  x11, s_ev
    bl   prefix
    cbz  x12, tap_out
    ldrb w13, [x12]
    cbnz w13, tap_out
    b    TAB_EVENT
tap_out:
    b    TAP_EXIT

// prefix: x10 = name, x11 = literal; x12 = name after the literal if the
// name starts with it, else 0. x8, x9, x12 only.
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
s_layout:   .asciz "online_multiplayer/PRR_OMPLeagueCard.xml"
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
