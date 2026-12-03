#!/usr/bin/env python3
"""Online Multiplayer (OMP) on iOS (RealRacing3 14.0.1): no social log-in,
our master server, open at any level, stock cars in OMP and WTT/TTC. The
iOS twin of tools/rr3_omp.py (parts nosocial, host, stock (= Android stock
v2), nolevel). Every byte: ios/docs/details/ios-patch-details.md section 13.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.1 (2026-11-06): part `stock`. Version 1.0 (2026-11-05). Not
tested on an iPhone. Parts (--parts, default nosocial,host):

  nosocial  OMP no longer asks for a social network (on iOS: Facebook, Game
            Center or Apple) log-in. The three OMP paths that call the
            "logged in to any social account?" check 0x1001447d0 (Android
            0xcd8578) go on as if one were logged in:
              0x1003d2fc8 `tbnz w0,#0,0x1003d2fd4` -> `b 0x1003d2fd4`  (Android 0xf37448)
              0x100796268 `tbz w0,#0,0x100796404`  -> nop              (Android 0x149ae2c)
              0x1007c3270 `tbz w0,#0,0x1007c3340`  -> nop              (Android 0x14ca1bc;
                          iOS shows GAMETEXT_OMP_SOCIAL_MEDIA_GC_NOT_AUTHENTICATED there)
  host      matchmaking connects to our master server --mp-host (max 26
            characters) on UDP --mp-port (default 60000, the original). The
            two 6-entry server tables (normal, China) at 0x102bf9ab0..
            0x102bf9b08 (plain pointers; dyld rebases them; read at
            0x1009a9334 / 0x1009a9348) all point to "be01prr3mp01.cloudcell.com"
            (0x1025e95f3, 27 bytes with its NUL), which becomes HOST. The
            port `mov wN,#0xea60` at 0x1009a625c (w3, connect by IPv4),
            0x1009a630c (w2, connect by name) and 0x1009a8e10 (w8, printed
            with "%d" for the address lookup) becomes PORT.
  stock     (= Android stock v2, only when asked for with --parts) races are
            stock (no upgrades, default tuning) during an OMP match (OMP
            state [0x103250cf0]+0x4cc in 3..8) and in a running game mode
            ([0x103251e60]+0x10070) whose event ([game+0x10680]) is a
            competition LTS (0x1000eb7cc: sub type 2): WTT and TTC. The
            car, the garage and the save are never written. In the record
            fill 0x100ad01e8 (Android 0x1311b30):
              0x100ad0230 `bl 0x1007830d0` (upgrade copy) -> `bl 0x102341d00`
              0x100ad0234 `ldr x8,[x20]`, 0x100ad0238 `ldr x21,[x8,#0x10]` -> nop
            144 bytes at 0x102341d00 (ios/tools/asm/rr3_ios_omp_stock.s):
            the copy, then the reset 0x10078462c on record+0x348 and no
            tuning when stock, else the two moved instructions.
  nolevel   the OMP card opens below the unlock level (Player Level 6): in the
            card 0x1001bc120.., `b.ge 0x1001bc174` (level reached) at
            0x1001bc140 -> `b 0x1001bc174`. The "You have unlocked OMP!" pop-up
            (0x1009ea640..) still follows the real level, as on Android.

Usage:
  rr3_ios_omp.py check EXE
  rr3_ios_omp.py patch IN OUT [--parts nosocial,host,stock,nolevel] [--mp-host HOST] [--mp-port PORT] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "omp"
VERSION = "1.1"

TABLE = 0x102BF9AB0
TABLE_ORIG = [0x1025E95C5, 0x1025E95C5, 0x1025E95DC, 0x1025E95F3, 0x1025E960E, 0x1025E961B,   # normal
              0x1025E95F3, 0x1025E95F3, 0x1025E95DC, 0x1025E95C5, 0x1025E960E, 0x1025E961B]   # China
HOST = c.StringPart(0x1025E95F3, b"be01prr3mp01.cloudcell.com", 26, opt="--mp-host")
PORT_SITES = [(0x1009A625C, 3), (0x1009A630C, 2), (0x1009A8E10, 8)]
PORT_ORIG = 60000


def mov(reg, port):
    if port is None or not 1 <= port <= 0xFFFF:
        raise SystemExit("--mp-port must be 1..65535")
    return struct.pack("<I", 0x52800000 | (port << 5) | reg)


class Host:
    def table(self, d):
        return [struct.unpack("<Q", c.get(d, TABLE + 8 * k, 8))[0] for k in range(12)]

    def ports(self, d):
        out = set()
        for addr, reg in PORT_SITES:
            w = struct.unpack("<I", c.get(d, addr, 4))[0]
            out.add((w >> 5) & 0xFFFF if w & 0xFFE0001F == 0x52800000 | reg else None)
        return out

    def state(self, d):
        t, (hs, host), ports = self.table(d), HOST.state(d), self.ports(d)
        if t == TABLE_ORIG and hs == "original" and ports == {PORT_ORIG}:
            return "original", None
        if t == [HOST.addr] * 12 and hs in ("patched", "original") and len(ports) == 1 and None not in ports:
            return "patched", f"{host or HOST.orig.decode()}:{ports.pop()}"
        return "unknown", None

    def apply(self, d, a, restore):
        for k in range(12):
            c.put(d, TABLE + 8 * k, struct.pack("<Q", TABLE_ORIG[k] if restore else HOST.addr))
        HOST.write(d, None if restore else a.mp_host, restore)
        for addr, reg in PORT_SITES:
            c.put(d, addr, mov(reg, PORT_ORIG if restore else a.mp_port))

    def plant(self, d):
        for k in range(12):
            c.put(d, TABLE + 8 * k, struct.pack("<Q", TABLE_ORIG[k]))
        HOST.plant(d)
        for addr, reg in PORT_SITES:
            c.put(d, addr, mov(reg, PORT_ORIG))

    def end(self):
        return max(TABLE + 8 * 12, HOST.end())


PARTS = {
    "nosocial": c.Part([
        (0x1003D2FC8, bytes.fromhex("60000037"), bytes.fromhex("03000014")),
        (0x100796268, bytes.fromhex("e00c0036"), c.NOP),
        (0x1007C3270, bytes.fromhex("80060036"), c.NOP),
    ]),
    "host": Host(),
    "stock": c.Part([
        (0x100AD0230, bytes.fromhex("a8cbf297"), bytes.fromhex("b4c66194")),   # bl 0x1007830d0 -> bl 0x102341d00
        (0x100AD0234, bytes.fromhex("880240f9"), c.NOP),                       # ldr x8,[x20]
        (0x100AD0238, bytes.fromhex("150940f9"), c.NOP),                       # ldr x21,[x8,#0x10]
        (0x102341D00, bytes(144), bytes.fromhex(                              # asm/rr3_ios_omp_stock.s
            "fd7bbfa9fd030091f2049197687800f0087946f9a80000b409cd44b9290d0051"
            "3f1500716902005488780090083147f9880200b4090e80522900a0720a6969f8"
            "0a0200b409d080522900a0720a6969f88a0100b44a9940f94a0100b44a8540f9"
            "0a0100b4401140b999a67697a000003660220d912e0a9197f5031faa03000014"
            "880240f9150940f9fd7bc1a8c0035fd6")),
    ]),
    "nolevel": c.Part([(0x1001BC140, bytes.fromhex("aa010054"), bytes.fromhex("0d000014"))]),
}
DEFAULT_PARTS = ["nosocial", "host"]
STOCK_CAVE = 0x102341D00
assert STOCK_CAVE + 144 <= 0x102342000


def add_args(p):
    p.add_argument("--mp-host", help="master server, max 26 characters (host name or IPv4)")
    p.add_argument("--mp-port", type=int, default=PORT_ORIG, help="master server UDP port (default 60000)")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
