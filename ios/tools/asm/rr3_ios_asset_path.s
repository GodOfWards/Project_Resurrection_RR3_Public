// New code for ios/tools/rr3_ios_asset_path.py v1.0 (`asset-path@v1`;
// iOS RealRacing3 v14.0.1, arm64 Mach-O, md5
// 07616e0d167ff131019fb0cb305e37e5), issue #401 option (a).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x102b4eb60, this tool's slot 0x102b4eb60..0x102b4ec00 of the
//   __TEXT gap after __eh_frame (zeros in i00 and i13): 40 bytes of code,
//   then "/" and a NUL.
// - asset_path is called from Cloudcell init 0x10013d548, in place of
//   `add x1, sp, #0xf0` at 0x10013f380, just before
//     0x10013f384  blr x8    ; AM vfunc +0x48 SetAssetsDownloadPath 0x1016c254c
//   The caller's std::string at sp+0xf0 holds the asset download folder,
//   NSSearchPathForDirectoriesInDomains(NSCachesDirectory)[0] =
//   `.../Library/Caches` with no trailing `/`. This code appends "/" to it
//   (std::string::append(const char*), APPEND = stub 0x102270968), so the
//   folder ends in `/` as Android's `<files>/.depot/` does, then sets
//   x1 = sp+0xf0 as the replaced instruction did.
// - The caller's sp is unchanged across the `bl`, so its string is at
//   sp+0x20+0xf0 = sp+0x110 inside this code's 0x20-byte frame.
// - x0 (the AssetManager) and x8 (its vfunc +0x48) are live into the
//   `blr x8`, so both are saved over the call and restored. Every other
//   caller-saved register is dead there: the next instruction is a call.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_asset_path.s -o a.o
//   ld.lld -Ttext=0x102b4eb60 --defsym=APPEND=0x102270968 -e asset_path -o a.elf a.o
//   llvm-objdump -d a.elf

    .text
    .globl asset_path
asset_path:
    stp  x29, x30, [sp, #-0x20]!
    mov  x29, sp
    stp  x0, x8, [sp, #0x10]            // AM, AM vfunc +0x48
    add  x0, sp, #0x110                 // the caller's std::string at sp+0xf0
    adr  x1, slash
    bl   APPEND                         // folder += "/"
    ldp  x0, x8, [sp, #0x10]
    add  x1, sp, #0x110                 // x1 = the caller's sp+0xf0 (replaced instruction)
    ldp  x29, x30, [sp], #0x20
    ret
slash: .asciz "/"
    .balign 4
