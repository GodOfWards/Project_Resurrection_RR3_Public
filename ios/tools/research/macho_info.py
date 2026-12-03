#!/usr/bin/env python3
# iOS research helper: load commands (dylibs), imported symbols with stub/GOT addresses,
# strings by section and the code-signature entitlements of a thin arm64 Mach-O.
# Usage: python3 -I macho_info.py EXE   (used for #451 on i00, 2026-11-08)
# Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
# endorsed or supported by Electronic Arts.
import struct, sys, re, plistlib
p = sys.argv[1]
d = open(p, "rb").read()
B = 0x100000000
ncmds = struct.unpack_from("<I", d, 16)[0]
off = 32
dylibs = []; secs = {}; symtab = dysym = dyldinfo = codesig = None; chained = False
for _ in range(ncmds):
    cmd, size = struct.unpack_from("<II", d, off)
    if cmd in (0xC, 0x80000018, 0xD, 0x8000001F):  # load, weak, id, reexport
        name_off = struct.unpack_from("<I", d, off + 8)[0]
        name = d[off + name_off:off + size].split(b"\0")[0].decode()
        kind = {0xC: "LOAD", 0x80000018: "WEAK", 0xD: "ID", 0x8000001F: "REEXPORT"}[cmd]
        dylibs.append((kind, name))
    elif cmd == 0x19:
        nsects = struct.unpack_from("<I", d, off + 64)[0]
        for i in range(nsects):
            s = off + 72 + 80 * i
            sect = d[s:s + 16].split(b"\0")[0].decode(); seg = d[s + 16:s + 32].split(b"\0")[0].decode()
            addr, sz, fo = struct.unpack_from("<QQI", d, s + 32)
            r1, r2 = struct.unpack_from("<II", d, s + 68)
            secs[(seg, sect)] = (addr, sz, fo, r1, r2)
    elif cmd == 0x2: symtab = struct.unpack_from("<IIII", d, off + 8)
    elif cmd == 0xB: dysym = struct.unpack_from("<18I", d, off + 8)
    elif cmd == 0x80000022: dyldinfo = struct.unpack_from("<10I", d, off + 8)
    elif cmd == 0x80000034: chained = True
    elif cmd == 0x1D: codesig = struct.unpack_from("<II", d, off + 8)
    off += size
print("== 1. dylibs (in order)")
for k, n in dylibs: print(k, n)
print("DeviceCheck:", any("DeviceCheck" in n for _, n in dylibs), "CryptoKit:", any("CryptoKit" in n for _, n in dylibs))
print("chained fixups:", chained, "dyld_info:", bool(dyldinfo))
# symbols
symoff, nsyms, stroff, strsize = symtab
def symname(i):
    n_strx = struct.unpack_from("<I", d, symoff + 16 * i)[0]
    return d[stroff + n_strx:].split(b"\0")[0].decode("latin-1")
indirectsymoff, nindirect = dysym[12], dysym[13]
want = ["_dlopen", "_dlsym", "_objc_getClass", "_objc_msgSend", "_sel_registerName", "_objc_retain", "_objc_release",
        "__NSConcreteStackBlock", "__NSConcreteGlobalBlock", "_dispatch_semaphore_create", "_dispatch_semaphore_wait",
        "_dispatch_semaphore_signal", "_CC_SHA256", "_NSClassFromString", "_objc_retainAutoreleasedReturnValue",
        "_objc_autoreleasePoolPush", "_objc_autoreleasePoolPop", "_objc_alloc", "_objc_alloc_init", "_objc_opt_class",
        "_objc_lookUpClass", "_NSSelectorFromString", "_dispatch_get_global_queue"]
found = {}
for (seg, sect), (addr, sz, fo, r1, r2) in secs.items():
    if sect in ("__stubs", "__got", "__la_symbol_ptr", "__auth_stubs", "__auth_got", "__nl_symbol_ptr"):
        esz = r2 if sect.endswith("stubs") else 8
        if not esz: continue
        for k in range(sz // esz):
            idx = struct.unpack_from("<I", d, indirectsymoff + 4 * (r1 + k))[0]
            if idx & 0xC0000000: continue
            n = symname(idx)
            if n in want: found.setdefault(n, []).append(f"{sect}@{addr + k * esz:#x}")
# also undefined symbols present at all
undef = set()
for i in range(nsyms):
    n_type = d[symoff + 16 * i + 4]
    if (n_type & 0x0E) == 0x0 and (n_type & 0x01):
        undef.add(symname(i))
print("== 2. imports")
for w in want:
    print(w, "imported" if w in undef else "NOT imported", found.get(w, ""))
print("== 3. strings")
for s in ["DCAppAttestService", "DCDevice", "sharedService", "generateKeyWithCompletionHandler:",
          "attestKey:clientDataHash:completionHandler:", "generateAssertion:clientDataHash:completionHandler:",
          "isSupported", "base64EncodedStringWithOptions:", "dataWithBytes:length:", "DeviceCheck"]:
    hits = [m.start() for m in re.finditer(re.escape(s.encode()) + b"\0", d)]
    where = []
    for h in hits[:5]:
        a = h + B
        sec = next((f"{seg},{sect}" for (seg, sect), (ad, sz, fo, r1, r2) in secs.items() if fo <= h < fo + sz), "?")
        where.append(f"{a:#x} ({sec})")
    print(repr(s), where or "absent")
print("== 4. entitlements")
co, cs = codesig
sb = d[co:co + cs]
magic, length, count = struct.unpack_from(">III", sb, 0)
for i in range(count):
    typ, boff = struct.unpack_from(">II", sb, 12 + 8 * i)
    bm, bl = struct.unpack_from(">II", sb, boff)
    if bm == 0xFADE7171:
        ent = plistlib.loads(sb[boff + 8:boff + bl])
        for k in sorted(ent): print(" ", k, "=", ent[k])
        print("appattest-environment present:", "com.apple.developer.devicecheck.appattest-environment" in ent)
    elif bm == 0xFADE7172:
        print("  (DER entitlements blob also present,", bl, "bytes)")
