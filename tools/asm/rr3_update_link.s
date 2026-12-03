// New code for tools/rr3_update_link.py v1 (`update-link@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #783.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0xfed480, in the free end of the dead benchmark table filler
//   0xfec9c4..0xfede6c (tables/lib-code-caves.csv; requires nothing),
//   right after #639 (0xfed080..0xfed480).
// - update_link replaces the game's store redirect 0x12babbc (Java
//   AppPromptManager.OpenStorePage: Play Store, RR3's package page) at
//   its two callers (analysis/update-required.md section 9):
//     0x13c1574  b  0x12babbc  (Update Now, "NEW UPDATE AVAILABLE", 10715)
//     0x13c117c  bl 0x12babbc  (OK, "Update Required", 10790)
//   It opens our fixed URL in the phone's browser with OPEN_EXT
//   (0x1cbc61c, takes a libc++ std::string and copies it; the same call
//   rr3_community.py makes). The string is a long-mode libc++ string
//   {cap | 1, size, data} on its own stack frame, never freed (it points
//   at the URL below). Only x0, x8..x10 are used (scratch); x29/x30 are
//   saved, so both callers continue as after 0x12babbc.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_update_link.s -o u.o
//   ld.lld -Ttext=0xfed480 --defsym=OPEN_EXT=0x1cbc61c -e update_link -o u.elf u.o
//   llvm-objdump -d u.elf

    .text
    .globl update_link
update_link:
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    adr  x9, url
    mov  x8, #((end - url + 16) & ~15) | 1
    mov  x10, #(end - url - 1)
    stp  x8, x10, [sp, #0x10]
    str  x9, [sp, #0x20]
    add  x0, sp, #0x10
    bl   OPEN_EXT
    ldp  x29, x30, [sp], #0x30
    ret
url: .asciz "https://site.example.org/update"
end:
    .balign 4
