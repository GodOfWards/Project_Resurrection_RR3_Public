// New code for ios/tools/rr3_ios_cc_trust.py v1.0 (`cc-trust`; iOS
// RealRacing3 v14.0.1, arm64 Mach-O, md5 07616e0d167ff131019fb0cb305e37e5):
// trust our own CA for our CC host, and only it (issue #1015,
// ios/analysis/ios-https.md). Part of Project Resurrection's work on Real
// Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.
//
// - .text at 0x1002e8af4, the body of SetupSaleCheats (0x1002e8af4..
//   0x1002e8e10, 796 bytes). Its only caller 0x1002e0cf0 is a `nop` with
//   rr3_ios_debug_menu.py part `nosales`, so the tool needs that part.
// - Entered from 0x10172ed40 in AppleHttpSessionDelegate's
//   URLSession:didReceiveChallenge:completionHandler: (0x10172ec6c), the
//   branch for hosts that end in neither "cloudcell.com" nor "ea.com".
//   There the game did `ldr x3, [x19, #0x10]` and called the completion
//   block with 1 (PerformDefaultHandling): the system's CAs, which don't
//   know ours. The hook is `b CAVE` over that `ldr`.
// - Live: x19 = the completion block, x20 = the challenge. x21 and x22
//   were saved by the method's prologue (free); x23..x26 are saved here.
// - For any other host: the `ldr` and back to 0x10172ed44, as before.
// - For HOST (strcasecmp): the last certificate the server sent (CC's
//   server-chain.pem: server, CA) must have the SHA-256 of one of our CAs
//   (fingerprints of the DER, as `rr3_ca.py show` prints them). Then it
//   becomes the trust's only anchor and SecTrustEvaluate checks the chain,
//   the host name (the session's SSL policy) and the dates. Proceed (1) or
//   Unspecified (4) -> 0x10172ed00, EA's own "credentialForTrust: +
//   handler(0 UseCredential, credential)". Anything else -> handler(2
//   CancelAuthenticationChallenge, nil) through the method's epilogue
//   0x10172ed30 (`br x3`).
// - Data after the code: HOST (64 bytes, NUL padded), the count of
//   fingerprints (u32), then up to 4 SHA-256 values (32 bytes each). The
//   tool writes them from --host and --ca.
//
// Build (the tool embeds the result; its test rebuilds and compares):
//   llvm-mc -triple=aarch64 -filetype=obj rr3_ios_cc_trust.s -o t.o
//   ld.lld -Ttext=0x1002e8af4 -e 0x1002e8af4 \
//     --defsym=RET_DEFAULT=0x10172ed44 --defsym=RET_CRED=0x10172ed00 \
//     --defsym=RET_HANDLER=0x10172ed30 \
//     --defsym=PROTSPACE=0x1022edca0 --defsym=HOSTSEL=0x1022bb5a0 \
//     --defsym=SERVERTRUST=0x1022ff960 --defsym=UTF8STRING=0x10227d160 \
//     --defsym=LENGTH=0x1022d3ec0 --defsym=BYTES=0x10228f040 \
//     --defsym=STRCASECMP=0x10227311c --defsym=MEMCMP=0x1022725ac \
//     --defsym=CERTCOUNT=0x102270704 --defsym=CERTATINDEX=0x1022706f8 \
//     --defsym=CERTCOPYDATA=0x1022705e4 --defsym=SHA256=0x10226f4f8 \
//     --defsym=CFRELEASE=0x10226f84c --defsym=CFARRAYCREATE=0x10226f558 \
//     --defsym=SETANCHORS=0x102270710 --defsym=SETANCHORSONLY=0x10227071c \
//     --defsym=EVALUATE=0x1022706ec --defsym=CFTYPEARRAYCB_GOT=0x102b55f60 \
//     t.o -o t.elf
//   llvm-objcopy -O binary --only-section=.text t.elf t.bin
//
// Stubs (i00 __stubs / __objc_stubs, each read from its bind or selector):
// _CC_SHA256 0x10226f4f8, _CFArrayCreate 0x10226f558, _CFRelease
// 0x10226f84c, _SecCertificateCopyData 0x1022705e4,
// _SecTrustEvaluate 0x1022706ec, _SecTrustGetCertificateAtIndex
// 0x1022706f8, _SecTrustGetCertificateCount 0x102270704,
// _SecTrustSetAnchorCertificates 0x102270710,
// _SecTrustSetAnchorCertificatesOnly 0x10227071c, _memcmp 0x1022725ac,
// _strcasecmp 0x10227311c; objc: UTF8String 0x10227d160, bytes
// 0x10228f040, host 0x1022bb5a0, length 0x1022d3ec0, protectionSpace
// 0x1022edca0, serverTrust 0x1022ff960. GOT: _kCFTypeArrayCallBacks
// 0x102b55f60.

    .text
    .globl _start
_start:
    stp     x24, x23, [sp, #-0x70]!
    stp     x26, x25, [sp, #0x10]
    stp     x29, x30, [sp, #0x20]
    add     x29, sp, #0x20
    // sp+0x30: SecTrustResultType; sp+0x38: the CA certificate (array of 1);
    // sp+0x40..0x60: the SHA-256 of its DER
    mov     x0, x20
    bl      PROTSPACE               // [challenge protectionSpace]
    mov     x21, x0
    cbz     x0, not_ours
    bl      HOSTSEL                 // [space host]
    cbz     x0, not_ours
    bl      UTF8STRING
    cbz     x0, not_ours
    adr     x1, host
    bl      STRCASECMP
    cbnz    w0, not_ours

    mov     x0, x21
    bl      SERVERTRUST             // [space serverTrust]
    cbz     x0, cancel
    mov     x22, x0
    bl      CERTCOUNT
    cmp     x0, #2                  // the server's certificate and our CA
    b.lt    cancel
    sub     x1, x0, #1
    mov     x0, x22
    bl      CERTATINDEX             // the last one (not owned)
    cbz     x0, cancel
    mov     x23, x0
    bl      CERTCOPYDATA            // its DER (owned)
    cbz     x0, cancel
    mov     x24, x0
    bl      LENGTH
    mov     x25, x0
    mov     x0, x24
    bl      BYTES
    mov     w1, w25
    add     x2, sp, #0x40
    bl      SHA256
    mov     x0, x24
    bl      CFRELEASE

    adr     x24, fps
    ldr     w25, count
next:
    cbz     w25, cancel
    add     x0, sp, #0x40
    mov     x1, x24
    mov     x2, #32
    bl      MEMCMP
    cbz     w0, ours
    add     x24, x24, #32
    sub     w25, w25, #1
    b       next

ours:
    str     x23, [sp, #0x38]
    mov     x0, #0
    add     x1, sp, #0x38
    mov     x2, #1
    adrp    x3, CFTYPEARRAYCB_GOT
    ldr     x3, [x3, :lo12:CFTYPEARRAYCB_GOT]
    bl      CFARRAYCREATE           // retains the certificate
    cbz     x0, cancel
    mov     x24, x0
    mov     x1, x0
    mov     x0, x22
    bl      SETANCHORS              // our CA, as presented, the only anchor
    mov     x0, x22
    mov     w1, #1
    bl      SETANCHORSONLY
    str     wzr, [sp, #0x30]
    mov     x0, x22
    add     x1, sp, #0x30
    bl      EVALUATE                // chain, host name, dates
    mov     w25, w0
    mov     x0, x24
    bl      CFRELEASE
    cbnz    w25, cancel
    ldr     w8, [sp, #0x30]
    cmp     w8, #1                  // kSecTrustResultProceed
    b.eq    ok
    cmp     w8, #4                  // kSecTrustResultUnspecified
    b.ne    cancel
ok:
    ldp     x29, x30, [sp, #0x20]
    ldp     x26, x25, [sp, #0x10]
    ldp     x24, x23, [sp], #0x70
    b       RET_CRED                // credentialForTrust:, handler(0, credential)

cancel:
    ldp     x29, x30, [sp, #0x20]
    ldp     x26, x25, [sp, #0x10]
    ldp     x24, x23, [sp], #0x70
    ldr     x3, [x19, #0x10]
    mov     x0, x19
    mov     w1, #2                  // NSURLSessionAuthChallengeCancelAuthenticationChallenge
    mov     x2, #0
    b       RET_HANDLER

not_ours:
    ldp     x29, x30, [sp, #0x20]
    ldp     x26, x25, [sp, #0x10]
    ldp     x24, x23, [sp], #0x70
    ldr     x3, [x19, #0x10]        // the instruction the hook replaced
    b       RET_DEFAULT

    .balign 4
host:                               // written by the tool (--host)
    .space  64
count:                              // written by the tool: 1..4
    .word   0
fps:                                // written by the tool: SHA-256 of each CA
    .space  128
