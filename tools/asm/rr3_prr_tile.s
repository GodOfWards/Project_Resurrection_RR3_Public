// New code for tools/rr3_prr_tile.py v1 (`prr-tile@v1`)
// (libRealRacing3.so v14.0.1 arm64, develified build), issue #1141.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// The main menu's first banner is always NFSCrossPromotion (type 10,
// layout early_access_track/nfs_ad.xml; analysis/nfs-promo-tile.md).
// Its tap handler 0xa5f2f8, after the button check (0x6914533d), runs a
// one-time reward block (0xa5f370..0xa5f520: 50 gold, tip 161, hide the
// "EARN 50" ribbon) and then always 0xa5f524..0xa5f530
// Platform.RedirectToPlayStore() (a fixed NFS Play page).
//
// v1 writes prr_tile over the start of the reward block (in place, no
// cave; Tom, 2026-11-26: drop the reward). It opens our site in the
// phone's browser with OPEN_EXT (0x1cbc61c, takes a libc++ std::string
// and copies it; the call rr3_update_link.py and rr3_community.py make),
// then jumps to the handler's own exit 0xa5f534 (stack-guard check,
// register restore, ret), past RedirectToPlayStore.
// The string {cap | 1, size, data} lives at sp+0x10..0x28, the reward
// block's own locals in the handler's 0x120-byte frame. Only x0, x8..x10
// are written before the call; x19..x29 stay as the handler set them, so
// the exit path is the develified one.
//
// The second v1 site, 0xa5f2d0 (`tbz w0, #0, 0xa5f2e8` in the layout hook
// 0xa5f280) becomes `nop`: the ribbon IMG_NFS_AD_TAG is always hidden.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_prr_tile.s -o t.o
//   ld.lld -Ttext=0xa5f370 --defsym=OPEN_EXT=0x1cbc61c --defsym=EXIT=0xa5f534 -e prr_tile -o t.elf t.o
//   llvm-objdump -d t.elf

    .text
    .globl prr_tile
prr_tile:
    adr  x9, url
    mov  x8, #((end - url + 15) & ~15) | 1
    mov  x10, #(end - url - 1)
    stp  x8, x10, [sp, #0x10]
    str  x9, [sp, #0x20]
    add  x0, sp, #0x10
    bl   OPEN_EXT
    b    EXIT
url: .asciz "https://site.example.org"
end:
    .balign 4
