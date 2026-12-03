// New code for tools/rr3_cloud_sync.py v1, part `pause`
// (libRealRacing3.so v14.0.1 arm64, develified build), issues #1097, #979
// (D3, D14). Research: analysis/member-link.md sections 2.1, 2.2, 4.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// - .text at 0x987d94, in the zero padding between .eh_frame and .text
//   (0x9876c4..0x988000, tables/lib-code-caves.csv; requires nothing),
//   right after rrtv-link@v2 (0x987cd4..0x987d94).
// - Entered by a plain `b` from 0x12ad1e0 in "SUSPEND SYSTEM" (0x12ad14c,
//   run on the GL thread by MainActivity.onPause's PauseRunnable), right
//   after 0x1405348 wrote character.2.dat. That code is only reached
//   while the game is running ([[app+0x58]+0xa] set). The replaced
//   instruction `ldr x8, [x19, #0x58]` runs at the end, then back to
//   0x12ad1e4. x19..x21 are callee-saved (kept by every call); x30 was
//   saved by 0x12ad14c's prologue; x22/x23 are saved here.
// - What it does (the Settings > Cloud Save button's upload, 0xe98708,
//   then the sync the game loop would send):
//     cc  = *CC_SLOT                         Cloudcell (the global at GOT 0x1f6d5d0)
//     gsm = cc->vfunc 0x50()                 GameSaveManager ([cc+0x248])
//     now = cc->vfunc 0x168()                d0, the clock Upload uses (0x1ce8494)
//     if now < [gsm+0x180] + 300: skip       D14: last upload under 5 minutes ago
//     ok  = gsm->Upload(1, 1, 0, 1, &empty)  vfunc 0x38 = 0x1ce842c; force=1
//     if ok: [cc+0x210]->vfunc 0x20()        SendSync (wrapper 0x1d026e8 ->
//                                            ManagerV34 0x1d0307c)
//   [gsm+0x180] is the time of the last upload (u32, set when the 10660 is
//   queued, 0x1ce87ac). The compare is Upload's own (0x1ce84a0..0x1ce84ac)
//   with 300 instead of 43,200 (b.mi = less than; unordered goes ahead).
//   The empty std::function is 0x28 bytes on the stack with its pointer
//   (+0x20) zero, as the corrupt-save report's call (0x13a4c14); an empty
//   function has nothing to destroy afterwards.
//   SendSync has its own guards (not logged in, nothing queued, a sync
//   already in flight: returns at once) and is what Cloudcell's resume
//   (0x1cbf200) calls. Its event 1 makes GSM call Upload(0, 0, 0, 1)
//   again, which the 4 h interval refuses ([gsm+0x180] was just set).
//   Nothing here waits for the network: the PUT follows the 10660 reply
//   on the HTTP thread (analysis/member-link.md 2.2).

    .text
    .globl cloud_sync
cloud_sync:
    sub     sp, sp, #0x40
    stp     x22, x23, [sp, #0x30]
    adrp    x8, CC_SLOT
    ldr     x8, [x8, :lo12:CC_SLOT]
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
    ldr     w8, [x23, #0x180]           // last upload
    add     w8, w8, #300
    ucvtf   d1, w8
    fcmp    d0, d1
    b.mi    1f                          // under 5 minutes: skip (D14)
    str     xzr, [sp, #0x20]            // empty std::function at sp
    ldr     x8, [x23]
    ldr     x8, [x8, #0x38]
    mov     x0, x23
    mov     w1, #1
    mov     w2, #1
    mov     w3, wzr
    mov     w4, #1
    mov     x5, sp
    blr     x8                          // Upload(1, 1, 0, 1, &empty)
    tbz     w0, #0, 1f
    ldr     x0, [x22, #0x210]
    cbz     x0, 1f
    ldr     x8, [x0]
    ldr     x8, [x8, #0x20]
    blr     x8                          // SendSync
1:
    ldp     x22, x23, [sp, #0x30]
    add     sp, sp, #0x40
    ldr     x8, [x19, #0x58]            // the replaced instruction
    b       BACK
