// New code for ios/tools/rr3_ios_cloud_sync.py v1.0, part `pause` (iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// the iOS port of tools/asm/rr3_cloud_sync.s (Android rr3_cloud_sync.py
// v1), issues #1097, #979 (D3, D14). Part of Project Resurrection's work on
// Real Racing 3. Not affiliated with, endorsed or supported by Electronic
// Arts.
//
// - .text at 0x101bec80c, in the coordinator's slot 0x101bec80c..0x101bec940
//   (unreferenced zero padding before the Keccak round constants). 176
//   bytes.
// - Entered by a plain `b` from 0x10092cf64, the tail call that ends the
//   app delegate's applicationWillResignActive: (0x10092cf30): there x0 =
//   the game object and the delegate's frame is already gone (x30 = the
//   delegate's caller). The game's pause function 0x10008f2f4 (Android
//   0x1405348, which Android calls from "SUSPEND SYSTEM" 0x12ad1dc) writes
//   the save there: SaveManager (global 0x103251ea0) RequestSave
//   0x100645574 + Update 0x10064605c (Android 0x13a14b8 / 0x13a1e20).
//   Update asserts it runs on the game's main thread ("SaveManager should
//   only be updated from the main thread."), so this is the game thread,
//   as Android's hook on the GL thread. The cave calls 0x10008f2f4 itself
//   (the replaced tail call), then uploads, then returns to the delegate's
//   caller. The save function's other caller (0x1006c232c, Android
//   0x109d848) is not changed, as on Android.
// - What it does after the save (the Settings > Cloud Save button's upload,
//   0x10033cc28, then the sync the game loop would send):
//     cc  = [0x103287ff0]                    cc::Cloudcell::Instance
//     gsm = cc->vfunc 0x50()                 GameSaveManager ([cc+0x200])
//     now = cc->vfunc 0x168()                d0, the clock QueueUpload uses
//                                            (0x1017021d8)
//     if now < [gsm+0x110] + 300: skip       D14: last upload under 5 minutes ago
//     ok  = gsm->QueueUpload(1, 1, 0, 1, &empty)
//                                            vfunc 0x38 = 0x101702188; force=1
//     if ok: [cc+0x1c8]->vfunc 0x20()        SyncManager::QueueSync 0x1016fd480
//                                            -> ManagerV34::QueueSync 0x10170b7a0
//   [gsm+0x110] is the time of the last upload (u32; Android +0x180). The
//   compare is QueueUpload's own (0x1017021e8..0x1017021fc) with 300
//   instead of 43,200 (b.mi = less than; unordered goes ahead). The empty
//   std::function is 0x20 bytes on the stack with its pointer (+0x18 on
//   iOS; Android +0x20) zero; an empty function has nothing to destroy.
//   [cc+0x1c8] vfunc 0x20 is what Cloudcell::OnAppResumed (0x1016d1bd4)
//   calls, with no gate.
// - x19..x21 are not touched; x22/x23 and x29/x30 are saved here.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_cloud_sync.s -o s.o
//   ld.lld -Ttext=0x101bec80c --defsym=PAUSE_SAVE=0x10008f2f4 \
//          --defsym=CC_INSTANCE=0x103287ff0 -e cloud_sync -o s.elf s.o
//   llvm-objdump -d s.elf

    .text
    .globl cloud_sync
cloud_sync:
    sub     sp, sp, #0x50
    stp     x29, x30, [sp, #0x30]
    stp     x22, x23, [sp, #0x40]
    add     x29, sp, #0x30
    bl      PAUSE_SAVE                  // the replaced tail call: the pause save
    adrp    x8, CC_INSTANCE
    add     x8, x8, :lo12:CC_INSTANCE
    ldr     x22, [x8]                   // Cloudcell
    cbz     x22, 1f
    ldr     x8, [x22]
    ldr     x8, [x8, #0x50]
    mov     x0, x22
    blr     x8                          // GameSaveManager
    cbz     x0, 1f
    mov     x23, x0
    ldr     x8, [x22]
    ldr     x8, [x8, #0x168]
    mov     x0, x22
    blr     x8                          // d0 = now
    ldr     w8, [x23, #0x110]           // last upload
    add     w8, w8, #300
    ucvtf   d1, w8
    fcmp    d0, d1
    b.mi    1f                          // under 5 minutes: skip (D14)
    str     xzr, [sp, #0x18]            // empty std::function at sp
    ldr     x8, [x23]
    ldr     x8, [x8, #0x38]
    mov     x0, x23
    mov     w1, #1
    mov     w2, #1
    mov     w3, wzr
    mov     w4, #1
    mov     x5, sp
    blr     x8                          // QueueUpload(1, 1, 0, 1, &empty)
    tbz     w0, #0, 1f
    ldr     x0, [x22, #0x1c8]
    cbz     x0, 1f
    ldr     x8, [x0]
    ldr     x8, [x8, #0x20]
    blr     x8                          // QueueSync
1:
    ldp     x22, x23, [sp, #0x40]
    ldp     x29, x30, [sp, #0x30]
    add     sp, sp, #0x50
    ret                                 // to the delegate's caller
