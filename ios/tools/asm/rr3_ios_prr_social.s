// New code for the iOS port of tools/rr3_prr_social.py v1 (our account in
// the game's Facebook slot, issue #220 part 3, #163 option B,
// analysis/social-login.md §4-8). iOS RealRacing3 v14.0.1, arm64 Mach-O,
// md5 07616e0d167ff131019fb0cb305e37e5.
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// Puts our account in the game's Facebook slot: on the first Cloudcell
// reply of each game start (and whenever the member id changes) it sets
// the Facebook user to
//   id "prr:<member id>" (what IsLoggedIn checks: non-empty),
//   name = the leaderboard username (rr3_ios_username.py's
//          <Documents>/leaderboard_username.dat; empty without one),
//   token "".
// Same strings, same file and same rules as Android
// (tools/asm/rr3_prr_social.s). The tool's other parts (no code here)
// keep that user from being logged out (IsLoggedIn) and make the
// AppleFacebookWorker's LoadFriendVector, PermissionCheck and
// LoadAvatarUrl fail at once (the game's own failure path).
//
// Placed at 0x102b51000, in the zero tail of the r-x __TEXT segment
// (cave 0x102b51000..0x102b51400, allocated by the coordinator).
//
// Hook (the tool writes it):
//   0x10172cf2c  cc::auth::LegacyManager::UnpackAuthenticationData
//                0x10172ce98, `str w21, [x22]` (file d50200b9), the store
//                of the member id the reply carries -> `bl set_user`.
//                Twin of Android 0x1cfb838 (reader 0x1cfb784): same
//                prologue, member chain into x22, u32 read into w21,
//                `cmp w21,[x22]`, `ldrb [x19,#8]` test, log "CC: Member
//                changed [Member Id: %d]", store. The reader saved x30;
//                after the store it sets w25, x0 itself, so x0..x18 are
//                free; x19..x28 are callee-saved (x22 is read again at
//                0x10172cf40).
//
// iOS addresses used (every one read in the i00 file):
//   CC_INSTANCE 0x103287ff0  cc::Cloudcell::Instance (export trie symbol);
//                            [[it]+0x48] = cc::social::SocialMedia, as the
//                            hooked reader itself loads it (0x10172cec4
//                            `ldr x8,[x24]` ; `ldr x0,[x8,#0x48]`; Android
//                            [[GOT 0x1f6d5d0]]+0x28)
//   SocialMedia vfunc +0x10  0x1016e1bd0 = GetSocialManager(0) (Facebook):
//                            returns the FacebookManager's ISocialManager
//                            base, FacebookManager+0xa8 (secondary vtable
//                            0x102c60e28, offset-to-top -0xa8; its +0x30 is
//                            the IsLoggedIn thunk 0x1016fdf64 `sub x0,x0,
//                            #0xa8`). Null when the slot is empty (the
//                            getter only logs), so the result is tested.
//   SET_USER    0x1016e9cc4  user setter (manager, id, name, token, fourth),
//                            the only code reference to "CC Changing
//                            Authenticator (%s) - ID: %s Name: %s Token:
//                            %s"; compares and assigns (std::string
//                            operator=, copies) manager +0xb0, +0xc8,
//                            +0xe0, +0xf8; on a change it calls Save
//                            (vfunc +0xb0) and 0x1016ec59c, which posts a
//                            SocialAuthPackage with the network type to
//                            [manager+0x148] = the event registered as 12
//                            by the FacebookManager constructor
//                            (0x10170010c `mov w0,#0xc ; bl
//                            cc::events::Register`). = Android 0x1c7e634.
//   DOC_DIR     0x1005e0884  Documents path, C string, no trailing '/'
//   SNPRINTF 0x102272eac, FOPEN 0x1022717e4, FREAD 0x102271820,
//   FCLOSE 0x102271778: __stubs entries (lazy-bind names _snprintf,
//   _fopen, _fread, _fclose).
//
// Differences from Android:
// - iOS libc++ short std::string: 23 data bytes at +0, size at +0x17
//   (Android: size << 1 at +0, data at +1);
// - _snprintf is variadic: on Apple arm64 the variadic arguments go on the
//   stack, so the member id and the Documents path are stored at [sp]
//   before each call (x29/x30 are kept at [sp+0x10]);
// - path format "%s/leaderboard_username.dat" and mode "rb" in the cave;
// - manager = ISocialManager base minus 0xa8 (Android 0x88); Cloudcell
//   object through adrp/add of the global (Android through a GOT word).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_prr_social.s -o s.o
//   ld.lld --no-relax -Ttext=0x102b51000 \
//     --defsym=CC_INSTANCE=0x103287ff0 --defsym=SET_USER=0x1016e9cc4 \
//     --defsym=DOC_DIR=0x1005e0884 --defsym=SNPRINTF=0x102272eac \
//     --defsym=FOPEN=0x1022717e4 --defsym=FREAD=0x102271820 \
//     --defsym=FCLOSE=0x102271778 -e set_user -o s.elf s.o
//   llvm-objcopy -O binary --only-section=.text s.elf s.bin

    .text
// Called (`bl`) from 0x10172cf2c in place of `str w21, [x22]`.
// Frame 0x1b0: +0 variadic slot, +0x10 x29/x30, +0x20 FILE*, +0x28 count,
// +0x30 "prr" (unused), +0x48 id, +0x60 name, +0x78 token (iOS libc++ short
// std::strings, 24 bytes each), +0x90 the name file (28 bytes),
// +0xb0 path (256).
    .globl set_user
set_user:
    str  w21, [x22]                 // replaced instruction
    cmp  w21, #1                    // 1 = no member: leave the user alone
    b.ne 1f
    ret
1:  sub  sp, sp, #0x1b0
    stp  x29, x30, [sp, #0x10]
    add  x29, sp, #0x10
    stp  xzr, xzr, [sp, #0x30]      // four empty strings
    stp  xzr, xzr, [sp, #0x40]
    stp  xzr, xzr, [sp, #0x50]
    stp  xzr, xzr, [sp, #0x60]
    stp  xzr, xzr, [sp, #0x70]
    stp  xzr, xzr, [sp, #0x80]
    // "prr" (passed as the first string up to v2 / iOS v1.0; unused now)
    adr  x9, id_fmt
    ldrh w8, [x9]
    strh w8, [sp, #0x30]
    ldrb w8, [x9, #2]
    strb w8, [sp, #0x32]
    mov  w8, #3
    strb w8, [sp, #0x47]            // short size at +0x17
    // id "prr:<member>", at most 14 characters
    mov  w8, w21
    str  x8, [sp]                   // variadic argument (%u)
    add  x0, sp, #0x48
    mov  x1, #23
    mov  x2, x9
    bl   SNPRINTF
    strb w0, [sp, #0x5f]
    // name: leaderboard_username.dat ("RRUN", version >= 1, length 3..16)
    bl   DOC_DIR                    // C string, no trailing '/'
    str  x0, [sp]                   // variadic argument (%s)
    add  x0, sp, #0xb0
    mov  x1, #256
    adr  x2, path_fmt
    bl   SNPRINTF
    add  x0, sp, #0xb0
    adr  x1, mode_r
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
    strb w8, [sp, #0x77]            // short size at +0x17
    mov  x10, #0
3:  add  x11, sp, #0x9c
    ldrb w9, [x11, x10]
    add  x11, sp, #0x60
    strb w9, [x11, x10]
    add  x10, x10, #1
    cmp  x10, x8
    b.lo 3b
    // manager: [[Instance]+0x48] vfunc +0x10 = FacebookManager's
    // ISocialManager base (+0xa8), as the social check 0x1001447d0 gets it
5:  adrp x8, CC_INSTANCE
    add  x8, x8, :lo12:CC_INSTANCE
    ldr  x8, [x8]
    ldr  x0, [x8, #0x48]
    ldr  x8, [x0]
    ldr  x8, [x8, #0x10]
    blr  x8
    cbz  x0, 9f
    sub  x0, x0, #0xa8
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
9:  ldp  x29, x30, [sp, #0x10]
    add  sp, sp, #0x1b0
    ret

id_fmt:
    .asciz "prr:%u"
path_fmt:
    .asciz "%s/leaderboard_username.dat"
mode_r:
    .asciz "rb"
    .balign 4
