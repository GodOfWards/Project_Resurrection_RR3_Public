// New code for tools/rr3_prr_social.py v1 (libRealRacing3.so v14.0.1
// arm64, develified build), issue #220 part 3 (option B,
// analysis/social-login.md §4-7).
// - .text at 0x1583d04, this tool's slice 0x1583d04..0x1584104 of the
//   dead physics-state compare (cave 0x1583704..0x15846a8,
//   tables/lib-code-caves.csv). rr3_prr_secret.py has 0x1583704..0x1583904,
//   rr3_prr_login.py 0x1583904..0x1583d04.
//
// Puts our account in the game's Facebook slot: on the first Cloudcell
// reply of each game start (and whenever the member id changes) it sets
// the Facebook user to
//   id "prr:<member id>" (what IsLoggedIn checks: non-empty),
//   name = the leaderboard username (rr3_username.py's
//          files/doc/leaderboard_username.dat; empty without one),
//   token "".
// The other parts of the tool (no code here) keep that user from being
// logged out and make the worker's Java calls fail at once.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_prr_social.s -o o.o
//   ld.lld -Ttext=0x1583d04 --defsym=DOC_DIR=0x12a57f0 \
//     --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 \
//     --defsym=FREAD=0x1e17ea0 --defsym=FCLOSE=0x1e17cf0 \
//     --defsym=MODE_R=0x42e7fe --defsym=CC_GOT=0x1f6d5d0 \
//     --defsym=SET_USER=0x1c7e634 -e set_user -o o.elf o.o

    .text
// Called (`bl`) from 0x1cfb838 in the Cloudcell reply reader 0x1cfb784,
// in place of `str w21, [x22]`, the store of the member id (w21) the
// reply carries. That store runs on the first reply of every game start
// ([x19+8] is 0 then) and when the id changes. The reader saved x30;
// x0..x18 are free there (it next sets x0, x1, x2), x19..x28 are
// callee-saved and not used here.
// Frame 0x1b0: +0x20 FILE*, +0x28 count, +0x30 "prr" (unused), +0x48 id, +0x60 name,
// +0x78 token (libc++ short std::strings: size << 1, then the text),
// +0x90 the name file (28 bytes), +0xb0 path (256).
    .globl set_user
set_user:
    str  w21, [x22]                 // replaced instruction
    cmp  w21, #1                    // 1 = no member: leave the user alone
    b.ne 1f
    ret
1:  sub  sp, sp, #0x1b0
    stp  x29, x30, [sp]
    mov  x29, sp
    stp  xzr, xzr, [sp, #0x30]      // four empty strings
    stp  xzr, xzr, [sp, #0x40]
    stp  xzr, xzr, [sp, #0x50]
    stp  xzr, xzr, [sp, #0x60]
    stp  xzr, xzr, [sp, #0x70]
    stp  xzr, xzr, [sp, #0x80]
    // "prr" (passed as the first string up to v2 / iOS v1.0; unused now)
    adr  x9, id_fmt
    ldrh w8, [x9]
    strh w8, [sp, #0x31]
    ldrb w8, [x9, #2]
    strb w8, [sp, #0x33]
    mov  w8, #6                     // 3 << 1
    strb w8, [sp, #0x30]
    // id "prr:<member>", at most 14 characters
    add  x0, sp, #0x49
    mov  x1, #22
    mov  x2, x9
    mov  w3, w21
    bl   SNPRINTF
    lsl  w8, w0, #1
    strb w8, [sp, #0x48]
    // name: leaderboard_username.dat ("RRUN", version >= 1, length 3..16)
    add  x0, sp, #0xb0
    bl   DOC_DIR
    mov  x3, x0
    add  x0, sp, #0xb0
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0xb0
    adrp x1, MODE_R
    add  x1, x1, :lo12:MODE_R
    bl   FOPEN
    cbz  x0, 5f
    str  x0, [sp, #0x20]
    mov  x3, x0
    add  x0, sp, #0x90
    mov  x1, #1
    mov  x2, #28
    bl   FREAD
    str  x0, [sp, #0x28]
    ldr  x0, [sp, #0x20]
    bl   FCLOSE
    ldr  x0, [sp, #0x28]
    cmp  x0, #28
    b.ne 5f
    ldr  w8, [sp, #0x90]
    movz w9, #0x5252                // "RR"
    movk w9, #0x4e55, lsl #16       // "UN"
    cmp  w8, w9
    b.ne 5f
    ldr  w8, [sp, #0x94]
    cmp  w8, #1
    b.lt 5f
    ldr  w8, [sp, #0x98]
    sub  w9, w8, #3
    cmp  w9, #13                    // 3..16
    b.hi 5f
    lsl  w9, w8, #1
    strb w9, [sp, #0x60]
    mov  x10, #0
3:  add  x11, sp, #0x9c
    ldrb w9, [x11, x10]
    add  x11, sp, #0x61
    strb w9, [x11, x10]
    add  x10, x10, #1
    cmp  x10, x8
    b.lo 3b
    // manager: [[GOT]]+0x28 -> vfunc +0x10 = FacebookManager's
    // ISocialManager base (+0x88), as the login check 0xcd8578 gets it
5:  adrp x8, CC_GOT
    ldr  x8, [x8, :lo12:CC_GOT]
    ldr  x8, [x8]
    ldr  x0, [x8, #0x28]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x10]
    blr  x8
    cbz  x0, 9f
    sub  x0, x0, #0x88
    // The setter takes (manager, id, name, token, fourth) and stores them at
    // manager +0x90/+0xa8/+0xc0/+0xd8 on Android (+0xb0.. on iOS): its log
    // "CC Changing Authenticator (%s) - ID: %s Name: %s Token: %s" prints
    // the network name first (#403). v1/v2 passed ("prr", "prr:<member>",
    // <name>, ""), one slot off; since v3 (Android) / v1.1 (iOS):
    // id "prr:<member>", name = the leaderboard username, token "", "".
    // The "prr" string at +0x30 is no longer passed (left in place so the
    // change is these three words).
    add  x1, sp, #0x48
    add  x2, sp, #0x60
    add  x3, sp, #0x78
    add  x4, sp, #0x78
    bl   SET_USER                   // (manager, id, name, token, fourth): copies
9:  ldp  x29, x30, [sp]
    add  sp, sp, #0x1b0
    ret

id_fmt:
    .asciz "prr:%u"
path_fmt:
    .asciz "%sleaderboard_username.dat"
    .balign 4
