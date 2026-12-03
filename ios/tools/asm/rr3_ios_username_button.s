// New code for ios/tools/rr3_ios_username.py v1.1 (username v2): show the
// ENTER RACING CODE button in Settings on iOS (RealRacing3 14.0.1, arm64
// Mach-O, md5 07616e0d167ff131019fb0cb305e37e5).
// Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// The Settings setup finds the button (id 0x51f1bc4c) and keeps it at
// screen+0x288 (0x1008071d0 `str x0, [x19, #0x288]`), but no iOS code shows
// it afterwards; Android shows it after the social row refresh
// (0x1518468: Show(+0x2a8, 1)). So on an iPhone the layout's hidden button
// stays hidden and the username popup can't be opened. The hook replaces
// that `str` with `bl show_btn`: store it as the game did, then Show it
// (0x100500a90, the iOS twin of Android 0x10bd3d8). The `blr x8` just
// before (FindChild) already clobbered every caller-saved register, and
// the setup saved x30 in its prologue, so the extra call is safe there.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_username_button.s -o b.o
//   ld.lld -Ttext=0x102341b00 --defsym=SHOW=0x100500a90 -e show_btn -o b.elf b.o

    .text
    .globl show_btn
show_btn:
    str  x0, [x19, #0x288]          // the replaced instruction
    cbz  x0, 1f                     // no such widget in the layout: nothing to show
    stp  x29, x30, [sp, #-0x10]!
    mov  x29, sp
    bl   SHOW                       // Show(button)
    ldp  x29, x30, [sp], #0x10
1:  ret
