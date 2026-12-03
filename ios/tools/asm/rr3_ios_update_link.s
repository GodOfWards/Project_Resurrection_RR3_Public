// New code for ios/tools/rr3_ios_update_link.py v1.0 (`update-link@v1`;
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5): the iOS port of
// tools/asm/rr3_update_link.s (Android rr3_update_link.py v1), issue #783.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x102b52000, this tool's slot 0x102b52000..0x102b52100 of the
//   __TEXT gap (zeros in i00): 48 bytes of code, then the URL (NUL-ended).
// - update_link replaces the game's store redirect 0x1005ebd1c (Android
//   0x12babbc: the AppPromptManager's vfunc +0x78, then that object's
//   vfunc +0x98, the App Store page) at its two callers:
//     0x1007245b8  b  0x1005ebd1c  (Update Now, "NEW UPDATE AVAILABLE",
//                                   10715; Android 0x13c1574)
//     0x10072419c  bl 0x1005ebd1c  (OK, "Update Required", 10790;
//                                   Android 0x13c117c)
//   It opens the URL in the phone's browser with EXT
//   (cc::LaunchExternalBrowser 0x10170a87c, Android 0x1cbc61c; it reads
//   only the string's data pointer and makes an NSString of it, the call
//   rr3_ios_community.py makes). The string is an Apple libc++ long
//   std::string {data, size, cap | 1<<63} on this code's own frame, never
//   freed (it points at the URL below). x0, x8..x10 are scratch; x29/x30
//   are saved, so both callers go on as after 0x1005ebd1c.
// - The tool writes the URL (`--url`, default https://site.example.org/ios/)
//   and the size word `mov x10, #LEN` (+0xc) itself; this file builds the
//   default.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_update_link.s -o u.o
//   ld.lld -Ttext=0x102b52000 --defsym=EXT=0x10170a87c -e update_link -o u.elf u.o
//   llvm-objdump -d u.elf

    .text
    .globl update_link
update_link:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    adr  x9, url
    mov  x10, #(end - url - 1)          // size (the tool's --url)
    mov  x8, #0x100
    orr  x8, x8, #0x8000000000000000    // cap 0x100 | long flag (URLs < 0x100)
    stp  x9, x10, [sp, #0x10]
    str  x8, [sp, #0x20]
    add  x0, sp, #0x10
    bl   EXT
    ldp  x29, x30, [sp], #0x30
    ret
url: .asciz "https://site.example.org/ios/"
end:
    .balign 4
