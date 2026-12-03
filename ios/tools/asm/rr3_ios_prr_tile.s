// New code for ios/tools/rr3_ios_prr_tile.py v1.0 (`prr-tile@v1`; iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5): the iOS port of tools/rr3_prr_tile.py
// v1 (issue #1141, analysis/nfs-promo-tile.md).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// Written in place, no code cave: over the start of the first-tap reward
// block of NFSCrossPromotion's tap handler 0x100b4afa4 (Android 0xa5f2f8),
// 0x100b4b00c..0x100b4b04c (16 of the block's 104 words). The handler has
// already checked the button (0x6914533d); here i00 read the "tapped once"
// byte (+0x250, tip 161) and either ran the reward (50 gold, analytics, a
// popup, tip 161, ribbon hidden) or went straight to 0x100b4b1ac, which
// calls 0x1001e4128 (Android RedirectToPlayStore's twin: [UIApplication
// openURL:] on the NFS No Limits App Store page, CFString 0x102d07bc0).
//
// prr_tile: an Apple libc++ long std::string {data, size, cap | 1<<63} on
// the handler's own frame (sp+0x70..0x88: the reward block's string
// temporaries; the frame is 0x110 bytes), cc::LaunchExternalBrowser
// 0x10170a87c (Android 0x1cbc61c; reads the data pointer and makes an
// NSString of it, the call rr3_ios_update_link.py makes), then the
// handler's exit 0x100b4b1b0, past the App Store call. Every tap opens
// the site; no reward, no App Store.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_prr_tile.s -o t.o
//   ld.lld -Ttext=0x100b4b00c --defsym=EXT=0x10170a87c --defsym=EXIT=0x100b4b1b0 -e prr_tile -o t.elf t.o
//   llvm-objdump -d t.elf

    .text
    .globl prr_tile
prr_tile:
    adr  x9, url
    mov  x10, #(end - url - 1)          // size: 24
    mov  x8, #0x20
    orr  x8, x8, #0x8000000000000000    // cap 0x20 | long flag
    stp  x9, x10, [sp, #0x70]
    str  x8, [sp, #0x80]
    add  x0, sp, #0x70
    bl   EXT                            // open it in the phone's browser
    b    EXIT                           // 0x100b4b1b0: skip the App Store call
url: .asciz "https://site.example.org"
end:
    .balign 4
