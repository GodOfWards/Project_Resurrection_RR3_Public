// New code for ios/tools/rr3_ios_username.py username v3 (iOS RealRacing3
// v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5): the iOS
// twins of Android tools/asm/rr3_username.s `chk` (v3, the live check in
// the text-entry popup) and `btn` (v4, the Settings button's label).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// Needs username v1's code at 0x102341800 (ios/tools/asm/rr3_ios_username.s:
// name_set, name_ok, title). btn replaces v2's show_btn (0x102341b00; the
// hook at 0x1008071d0 now calls btn, which also does v2's Show).
//
// Placed at 0x102b50310, in the zero tail of the r-x __TEXT segment
// (0x102b5000e..0x102b54000; 0x102b50010..0x102b50304 is selector-times),
// chk 84 bytes at 0x102b50310, btn 160 bytes at 0x102b50364, end
// 0x102b50404.
//
// Hooks (the tool writes them; old words read from the i00 file):
//   0x10038f1c4  `ldrb w8, [x21, #0x17]` (a85e4039), first instruction of
//                the popup check's empty/all-space test -> `b chk`
//                (b 0x102b50310 = 53049f14)
//   0x1008071d0  `str x0, [x19, #0x288]` (604601f9; v2: 4cea6c94
//                `bl 0x102341b00`) -> `bl btn` (bl 0x102b50364 = 65248d94)
//
// iOS addresses used (every one read in the i00 file):
//   CHK_VALID   0x10038f498  `ldr x0,[x19,#0x330]` (609a41f9): after the
//                            empty test, shows/hides the red label with
//                            !w20 (0x10038f18c), stores w20 in the global
//                            `valid` 0x103250b63 (0x10038f198), returns it.
//                            Only reached by fall-through from 0x10038f494.
//   CHK_GAME    0x10038f1c8  `sxtb w10, w8` (0a1d0013), the instruction
//                            after the hook. No branch targets it.
//   The check is 0x10038f06c (popup in x0, std::string *text in x1; its
//   callers are the iOSKeyboardInput EditingChanged handler 0x10038f008
//   and the popup init 0x100390158). At the hook: x19 = popup, x21 = text
//   (0x10038f08c), w20 = valid so far (0x10038f0f0 `mov w20,#1` or the
//   profanity result 0x10038f170). It saved x30 (0x10038f078), x21/x22
//   and x19/x20, so `bl` is safe; NZCV and x8..x15 are written before
//   they are read at 0x10038f1c8.
//   FUNC_VT     0x102be6058  vptr of the std::function __func the Settings
//                            ENTER RACING CODE case builds (0x100808ea4:
//                            adrp/add 0x100808ecc/0x100808ed0, `str` at
//                            0x100808edc; target at +8 from 0x100808ed4,
//                            adjust +0x10 = 0, screen +0x18). The popup
//                            clones it (vfunc +0x10 = 0x10080c824 writes
//                            the same vptr at 0x10080c83c..0x10080c844 and
//                            copies +8..+0x1f) and keeps __f_ at
//                            popup+0x350 (ctor 0x10038fa14 via 0x1003901d0
//                            from the create 0x1008011ac: `str x0/x26,
//                            [x19,#0x350]` 0x10038fb44 / 0x10038fb4c,
//                            x26 = popup+0x338, the std::function buffer).
//                            [0x102be6058-8] = typeinfo 0x102be60a0.
//   NAME_SET    0x102341800  username v1's name_set, the target the v1
//                            patch writes at 0x100808ed4.
//   NAME_OK     0x102341a18  username v1's name_ok (local label; ld.lld of
//                            rr3_ios_username.s at 0x102341800 gives this
//                            address and the tool's 748 bytes): x0 = C
//                            string, w0 = 1 if valid; leaf, writes only
//                            x0, x9..x16 and NZCV.
//   TITLE       0x102341ac9  "Change username (restart required)" in v1's
//                            code (same build).
//   SHOW        0x100500a90  widget Show(x0) (v2; reads only x0).
//   FindChild   screen vtable +0x28, called as the setup does at
//                            0x1008071b0..0x1008071cc: (x0 = screen,
//                            w1 = id, w2 = 0, w3 = 0). SettingsMenu vtable
//                            0x102be5a10 (typeinfo 0x102be5cf8) slot +0x28
//                            = 0x1004ff888: id at +0x34, recursive over
//                            the children +0x118/+0x120.
//   TI_COMP     0x102bbf3b0  typeinfo GuiComponent (name 12GuiComponent)
//   TI_LABEL    0x102bc33a8  typeinfo GuiLabel (name 8GuiLabel, base
//                            0x102bbf3b0); the popup casts its heading the
//                            same way (0x10038fe64..0x10038fe78, x3 = 0).
//   DYNCAST     0x102271004  stub ___dynamic_cast
//   ASSIGN      0x102270998  stub std::string::assign(char const*)
//                            (x0 = string, x1 = C string)
//   DELETE      0x102270f08  stub operator delete (__ZdlPv)
//   SETTEXT     0x100522cc0  GuiLabel SetText(x0 = label, x1 = std::string *,
//                            x2 = format bytes label+0x220..0x222, as the
//                            popup init calls it 0x10038fff4..0x100390008).
//                            It moves the string into the label and clears
//                            ours (0x100522de8..0x100522e00), except when
//                            text and format are unchanged (0x100522dd0 ->
//                            0x100522f1c): then the string, possibly the
//                            upper-cased copy (forceUppercase +0x2ba), is
//                            still ours; callers free it when long
//                            (0x10039000c..0x100390018).
//   The Settings setup 0x1008070e4 saved x30 (0x1008070e8); the FindChild
//   `blr x8` just before the hook clobbers x0..x17; x19 = screen and
//   x20 (an id base) are callee-saved and kept; 0x1008071d4 reloads x8.
//
// libc++ std::string on iOS: short = data at +0, size at +0x17; bit 7 of
// +0x17 set = long (data pointer at +0, size +8).
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_username_v3.s -o v3.o
//   ld.lld --no-relax -Ttext=0x102b50310 \
//     --defsym=CHK_VALID=0x10038f498 --defsym=CHK_GAME=0x10038f1c8 \
//     --defsym=FUNC_VT=0x102be6058 --defsym=NAME_SET=0x102341800 \
//     --defsym=NAME_OK=0x102341a18 --defsym=TITLE=0x102341ac9 \
//     --defsym=SHOW=0x100500a90 --defsym=TI_COMP=0x102bbf3b0 \
//     --defsym=TI_LABEL=0x102bc33a8 --defsym=DYNCAST=0x102271004 \
//     --defsym=ASSIGN=0x102270998 --defsym=SETTEXT=0x100522cc0 \
//     --defsym=DELETE=0x102270f08 -e chk -o v3.elf v3.o
//   llvm-objcopy -O binary --only-section=.text v3.elf v3.bin
// --no-relax keeps the adrp/add pairs as written. x18 is never written.
//
// Bytes (244, at 0x102b50310; md5 of the 244 aa8d282fc937178b7cba43f1caa37b6e):
// chk 0x102b50310 (84):
//   69aa41f9490200b42a0140f9ab0400d06b6101915f010beba10100542a0540f9
//   8bbfffb06b0120915f010beb01010054a85e4039e00315aa48003836a00240f9
//   b2c5df979402000a50fc6017a85e40399afb6017
// btn 0x102b50364 (160):
//   604601f9c00400b4fd7bbda9fd030091c7c16697680240f9081540f9e00313aa
//   a1899752213eaa72e2031f2ae3031f2a00013fd6200300b4610300f021c00e91
//   820300f042a00e91e3031faa1583dc97400200b4e00b00f9ffff01a9ff1700f9
//   e063009181bfffb021242b917281dc97e00b40f90940447908884839224108aa
//   e1630091364a6797e8bf403968003836e00f40f9c482dc97fd7bc3a8c0035fd6

    .text
// b from 0x10038f1c4. Our popup (its callback __func has our vptr and
// name_set as target): valid = valid so far AND name_ok(text), then on at
// CHK_VALID (red label, `valid` global). Other popups: the replaced
// instruction and back to the game's empty/all-space test.
    .globl chk
chk:
    ldr  x9, [x19, #0x350]          // the popup's std::function __f_
    cbz  x9, 1f                     // empty function
    ldr  x10, [x9]                  // __func vptr (always readable)
    adrp x11, FUNC_VT
    add  x11, x11, :lo12:FUNC_VT
    cmp  x10, x11
    b.ne 1f
    ldr  x10, [x9, #8]              // member-function pointer = target
    adrp x11, NAME_SET
    add  x11, x11, :lo12:NAME_SET
    cmp  x10, x11
    b.ne 1f
    ldrb w8, [x21, #0x17]           // bit 7 = long string
    mov  x0, x21                    // short: data at +0
    tbz  w8, #7, 2f
    ldr  x0, [x21]                  // long: data pointer at +0
2:  bl   NAME_OK                    // NUL-terminated (0x10038effc)
    and  w20, w20, w0
    b    CHK_VALID
1:  ldrb w8, [x21, #0x17]           // replaced instruction
    b    CHK_GAME

// bl from 0x1008071d0 (Settings setup, x19 = screen, x0 = the ENTER
// RACING CODE button 0x51f1bc4c or NULL). Stores it as the game did,
// shows it (v2), and sets its label 0x51f1bc4d to the popup title (the
// label has forceUppercase on Android; SetText upper-cases if set).
    .globl btn
btn:
    str  x0, [x19, #0x288]          // replaced instruction
    cbz  x0, 9f                     // no button in the layout
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    bl   SHOW                       // Show(button), v2
    ldr  x8, [x19]
    ldr  x8, [x8, #0x28]            // FindChild(screen, id, 0, 0)
    mov  x0, x19
    movz w1, #0xbc4d
    movk w1, #0x51f1, lsl #16       // label id 0x51f1bc4d
    mov  w2, wzr
    mov  w3, wzr
    blr  x8
    cbz  x0, 8f
    adrp x1, TI_COMP
    add  x1, x1, :lo12:TI_COMP
    adrp x2, TI_LABEL
    add  x2, x2, :lo12:TI_LABEL
    mov  x3, xzr
    bl   DYNCAST
    cbz  x0, 8f                     // not a GuiLabel
    str  x0, [sp, #0x10]            // label
    stp  xzr, xzr, [sp, #0x18]      // empty std::string at sp+0x18
    str  xzr, [sp, #0x28]
    add  x0, sp, #0x18
    adrp x1, TITLE
    add  x1, x1, :lo12:TITLE
    bl   ASSIGN                     // 34 chars: long (heap)
    ldr  x0, [sp, #0x10]
    ldrh w9, [x0, #0x220]           // the label's own format bytes
    ldrb w8, [x0, #0x222]
    orr  x2, x9, x8, lsl #16
    add  x1, sp, #0x18
    bl   SETTEXT
    ldrb w8, [sp, #0x2f]            // string +0x17: bit 7 = still ours
    tbz  w8, #7, 8f                 // moved into the label
    ldr  x0, [sp, #0x18]
    bl   DELETE                     // text was unchanged: free it
8:  ldp  x29, x30, [sp], #0x30
9:  ret
