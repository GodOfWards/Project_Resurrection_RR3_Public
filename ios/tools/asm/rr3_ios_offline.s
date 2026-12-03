// New code for ios/tools/rr3_ios_offline.py v1 (iOS RealRacing3 v14.0.1,
// arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5): the iOS port of
// tools/asm/rr3_offline.s (Android rr3_offline.py v1), issue #309: Offline
// mode. Part of Project Resurrection's work on Real Racing 3. Not
// affiliated with, endorsed or supported by Electronic Arts.
//
// At 0x102b53200 (this tool's slot 0x102b53200..0x102b53800 of the __TEXT
// gap after __oslogstring).
//
// The offline flag is the __DATA,__common byte 0x103251cb0 of debug menu
// static entry 196 (handler 0x1002bc3e4 `ldrb/eor #1/strb`, = Android
// 0xa6a91c on GOT 0x1f6e5e0), which rr3_ios_debug_menu.py settings v5 shows
// as "PRR|Offline (restart):  ", keeps in Documents/debug_menu_settings.dat
// and sets at start. Every hook below does what the game did when the byte
// is 0. Globals are reached by adrp + ldrb (no GOT on iOS).
//
// Android's H5 (cached MAC getter, so attest-dex's Java PrrAttest never
// starts) has no iOS twin: iOS has no attest dex, no GetDeviceMacAddress and
// no /prr/attest sender (ios/analysis/ios-attestation.md). Left out.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_offline.s -o o.o
//   ld.lld -Ttext=0x102b53200 --defsym=OFFLINE_FLAG=0x103251cb0 -e h1 -o o.elf o.o
//   llvm-objcopy -O binary --only-section=.text o.elf o.bin

    .text
// H1, asset downloads: CC_AssetManager_Class::StartListDownload, 0x1016c67f0
// `ldrb w8, [x20, #0x21]` (the request's load-only byte; next `cmp w8, #1;
// b.ne` start the download) -> `bl h1` (x30 is saved in the frame, x9 is
// dead). Offline the byte reads 1, so the game takes EA's "Asset download
// skipped - load only!" path (0x10274016c, ref 0x1016c67fc).
    .globl h1
h1:
    ldrb w8, [x20, #0x21]
    adrp x9, OFFLINE_FLAG
    ldrb w9, [x9, :lo12:OFFLINE_FLAG]
    cbz  w9, 1f
    mov  w8, #1
1:  ret

// H2, every Cloudcell request: cc::HttpRequestManager::BeginPostLocked
// 0x101731e0c, after its shutting-down check, 0x101731e70 `mov x20, x1`
// (x1 = the ActiveRequest_Struct) -> `bl h2`; x0 (the manager) is kept for
// the next `mov x21, x0`. Offline the request's URL (libc++ string at +0x10,
// Apple layout: long when bit 7 of byte +0x27 is set: data pointer +0x10,
// size +0x18; short: the text at +0x10, size byte +0x27) becomes
// http://127.0.0.1:1/. AppleHttpRequestWorker::GetUrl 0x10172f080 reads that
// string for NSURLSession's dataTask: the connection to the closed loopback
// port is refused at once, nothing leaves the phone, and the completion
// handler reports a failure once, as on a phone with no network.
    .globl h2
h2:
    mov  x20, x1
    adrp x9, OFFLINE_FLAG
    ldrb w9, [x9, :lo12:OFFLINE_FLAG]
    cbz  w9, 9f
    ldrb w10, [x1, #0x27]
    tbz  w10, #7, 1f
    ldr  x12, [x1, #0x10]           // long: the heap text (every capacity >= 23)
    mov  x10, #19
    str  x10, [x1, #0x18]
    b    2f
1:  add  x12, x1, #0x10             // short (22 characters at most)
    mov  w10, #19
    strb w10, [x1, #0x27]
2:  adr  x13, url
    ldp  x10, x11, [x13]
    stp  x10, x11, [x12]
    ldr  w10, [x13, #16]
    str  w10, [x12, #16]            // the last 3 characters and the 0
9:  ret

// H3, cc::ConnectionTypeManager::GetConnectionType through the interface
// (second base +0x78, vtable 0x102c62268 slot +0x18 = 0x10171137c, the twin
// of Android 0x1cf537c): its `mov x0, x20` at 0x1017113a0, before x29/x30
// are restored, -> `b h3`. Offline it returns 1 (no network) whatever
// SCNetworkReachability reported, then does the function's own epilogue.
    .globl h3
h3:
    mov  x0, x20
    adrp x9, OFFLINE_FLAG
    ldrb w9, [x9, :lo12:OFFLINE_FLAG]
    cbz  w9, 1f
    mov  w0, #1
1:  ldp  x29, x30, [sp, #0x10]
    ldp  x20, x19, [sp], #0x20
    ret

// H4, the OMP master connect 0x1009a619c ("ConnectInternet", x1 = host
// string; = Android 0xbb0ed8): 0x1009a61b8 `mov x20, x1` -> `bl h4` (x30 is
// saved in the frame; x8, x9 are dead). Offline the host is 127.0.0.1, so
// the UDP hello never leaves the phone. rr3_ios_omp.py's host table, host
// string and port words are not touched.
    .globl h4
h4:
    mov  x20, x1
    adrp x9, OFFLINE_FLAG
    ldrb w9, [x9, :lo12:OFFLINE_FLAG]
    cbz  w9, 1f
    adr  x20, loopback
1:  ret

    .balign 8
url:
    .asciz "http://127.0.0.1:1/"           // 19 characters + 0 = 20 bytes
loopback:
    .asciz "127.0.0.1"
    .balign 4
