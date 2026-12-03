// New code for tools/rr3_offline.py v1 (libRealRacing3.so v14.0.1 arm64,
// develified build), issue #309: Offline mode.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated
// with, endorsed or supported by Electronic Arts.
//
// .text at 0xfec9c8 (8-aligned), this tool's slice 0xfec9c4..0xfecac4 of the
// dead benchmark-table function (cave 0xfec9c4..0xfede6c,
// tables/lib-code-caves.csv); rr3_debug_menu.py settings v5 has pin_saved
// right after it (0xfecac4).
//
// The offline flag is the .bss byte of debug menu entry 196 (GOT
// 0x1f6e5e0), which rr3_debug_menu.py settings v5 shows as
// "PRR|Offline (restart):  " (two spaces: the old label's 24 characters),
// keeps in files/doc/debug_menu_settings.dat and
// sets at start. Every hook below does what the game did when the byte is 0.
//
// Build (prints the words the tool embeds):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_offline.s -o o.o
//   ld.lld -Ttext=0xfec9c8 --defsym=OFF_GOT=0x1f6e5e0 \
//     --defsym=DL_BACK=0x1cd59b4 --defsym=MAC_CACHED=0x1cc0030 \
//     --defsym=MAC_JAVA=0x1cbff00 -e h1 -o o.elf o.o

    .text
// H1, asset downloads: StartListDownload 0x1cd59b0 `ldrb w8, [x20, #0x21]`
// (the request's load-only byte) -> `bl h1`. Offline, the byte reads 1, so
// the game takes EA's "Asset download skipped - load only!" path.
    .globl h1
h1:
    ldrb w8, [x20, #0x21]
    adrp x9, OFF_GOT
    ldr  x9, [x9, :lo12:OFF_GOT]
    ldrb w9, [x9]
    orr  w8, w8, w9
    ret

// H2, every Cloudcell request: HttpRequestManager post 0x1ce1c00, after its
// shutting-down check, 0x1ce1c5c `mov x21, x0` -> `bl h2` (x1 = the queued
// request). Offline, the request's URL (libc++ string at +0x10: flag bit 0,
// size +0x18, data +0x20 when long; size << 1 and the text at +0x11 when
// short) becomes http://127.0.0.1:1/: Android refuses the connection at
// once, nothing leaves the phone, and Java calls errorCallback once, as on
// a phone with no network.
    .globl h2
h2:
    mov  x21, x0
    adrp x9, OFF_GOT
    ldr  x9, [x9, :lo12:OFF_GOT]
    ldrb w9, [x9]
    cbz  w9, 9f
    ldrb w10, [x1, #0x10]
    tbz  w10, #0, 1f
    ldr  x12, [x1, #0x20]           // long: the heap text (every capacity >= 23)
    mov  x10, #19
    str  x10, [x1, #0x18]
    b    2f
1:  add  x12, x1, #0x11             // short
    mov  w10, #38                   // 19 << 1
    strb w10, [x1, #0x10]
2:  adr  x13, url
    ldp  x10, x11, [x13]
    stp  x10, x11, [x12]
    ldr  w10, [x13, #16]
    str  w10, [x12, #16]            // the last 3 characters and the 0
9:  ret

// H3, the reachability getter 0x1cf537c (state under its mutex): its
// `mov w0, w19` (0x1cf53a8) -> `b h3`, after x30 was restored. Offline it
// returns 1 (no network) whatever Java reported.
    .globl h3
h3:
    mov  w0, w19
    adrp x9, OFF_GOT
    ldr  x9, [x9, :lo12:OFF_GOT]
    ldrb w9, [x9]
    cbz  w9, 1f
    mov  w0, #1
1:  ldp  x20, x19, [sp], #0x20
    ret

// H4, the OMP master connect 0xbb0ed8 (x1 = host string): 0xbb0f00
// `mov x20, x1` -> `bl h4`. Offline the host is 127.0.0.1, so the UDP hello
// never leaves the phone. x8 holds the stack cookie: not touched.
    .globl h4
h4:
    mov  x20, x1
    adrp x9, OFF_GOT
    ldr  x9, [x9, :lo12:OFF_GOT]
    ldrb w9, [x9]
    cbz  w9, 1f
    adr  x20, loopback
1:  ret

// H5, the cached MAC getter 0x1cbfed0: its `cbnz x8, 0x1cc0030` (cached
// string not empty: return it) at 0x1cbfefc -> `b h5`. Offline it returns
// the cached (empty) string without calling Java GetDeviceMacAddress(), so
// attest-dex's PrrAttest.start() never runs and /prr/attest is never sent.
    .globl h5
h5:
    cbnz x8, 1f
    adrp x9, OFF_GOT
    ldr  x9, [x9, :lo12:OFF_GOT]
    ldrb w9, [x9]
    cbnz w9, 1f
    b    MAC_JAVA
1:  b    MAC_CACHED

    .balign 8
url:
    .asciz "http://127.0.0.1:1/"           // 19 characters + 0 = 20 bytes
loopback:
    .asciz "127.0.0.1"
    .balign 4
