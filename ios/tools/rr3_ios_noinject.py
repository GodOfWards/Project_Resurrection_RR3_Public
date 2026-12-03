#!/usr/bin/env python3
"""Remove the libraries ipa.store injected into RR3 iOS (RealRacing3 14.0.1),
so the game's network requests reach our servers. iOS only (Android has no
such injection). Every byte: ios/docs/details/ios-patch-details.md
section 16.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-05). Not tested on an iPhone.

The decrypted 14.0.1 executable (build i00) comes from an ipa.store IPA.
Its last two load commands (after LC_CODE_SIGNATURE, at file 0x3340 and
0x3388) load two libraries that are not part of RR3:

  AppData.dylib          an in-app download / file-import helper (its own
                         NSURLSession, zip, a document picker, a gesture
                         window). It doesn't touch the game's requests.
  iPASTORERR3Fix.dylib   swizzles NSURLSession (category CRBypass) and
                         installs an NSURLProtocol (LocalServerManager) that
                         answers the game's Cloudcell requests on the phone
                         (RR3ShouldInterceptCloudcellRequest,
                         RR3DeliverCloudcellOKResponse,
                         RR3DeliverCannotConnectToHostError): that is how the
                         ipa.store build plays offline, and why our patched
                         syncs never left the phone (i02 test, 2026-11-05).

Parts (default ipastore-fix):

  ipastore-fix  drop the load command of @executable_path/Frameworks/
                iPASTORERR3Fix.dylib (80 bytes).
  appdata       drop the load command of @executable_path/Frameworks/
                AppData.dylib (72 bytes).

The header's ncmds (127) and sizeofcmds (0x33b8) go down by one command and
its size per part; the freed bytes become zeros (they were zeros after the
last command before the injection). The .dylib files may stay in
Frameworks/: nothing loads them once the commands are gone.

Usage:
  rr3_ios_noinject.py check EXE
  rr3_ios_noinject.py patch IN OUT [--parts ipastore-fix,appdata] [--restore]
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "noinject"
VERSION = "1.0"

NCMDS_AT, SIZE_AT = 16, 20
BASE_NCMDS = 125                        # the game's own commands
BASE_SIZE = 0x33B8 - 72 - 80            # their total size
TAIL = 32 + BASE_SIZE                   # file offset 0x3340: the first injected command
CMDS = [                                # in the original order
    ("appdata", bytes.fromhex(
        "0c00000048000000180000000000000000000000000000004065786563757461"
        "626c655f706174682f4672616d65776f726b732f417070446174612e64796c69"
        "6200000000000000")),
    ("ipastore-fix", bytes.fromhex(
        "0c00000050000000180000000000000000000000000000004065786563757461"
        "626c655f706174682f4672616d65776f726b732f69504153544f524552523346"
        "69782e64796c69620000000000000000")),
]
TAIL_LEN = sum(len(b) for _, b in CMDS)  # 152


def present(d):
    """The injected commands in the file, in order, or None if the tail
    doesn't match any combination of them."""
    n, size = struct.unpack_from("<2I", d, NCMDS_AT)
    tail = bytes(d[TAIL:TAIL + TAIL_LEN])
    for keep in ([0, 1], [0], [1], []):
        b = b"".join(CMDS[k][1] for k in keep)
        if n == BASE_NCMDS + len(keep) and size == BASE_SIZE + len(b) and tail == b + bytes(TAIL_LEN - len(b)):
            return {CMDS[k][0] for k in keep}
    return None


def write(d, keep_names):
    b = b"".join(cmd for name, cmd in CMDS if name in keep_names)
    struct.pack_into("<2I", d, NCMDS_AT, BASE_NCMDS + len(keep_names), BASE_SIZE + len(b))
    d[TAIL:TAIL + TAIL_LEN] = b + bytes(TAIL_LEN - len(b))


class Drop:
    def __init__(self, name):
        self.name = name

    def state(self, d):
        p = present(d)
        if p is None:
            return "unknown", None
        return ("original", None) if self.name in p else ("patched", None)

    def apply(self, d, a, restore):
        p = present(d)
        write(d, (p | {self.name}) if restore else (p - {self.name}))

    def plant(self, d):
        write(d, {name for name, _ in CMDS})

    def end(self):
        return c.BASE + TAIL + TAIL_LEN


PARTS = {"ipastore-fix": Drop("ipastore-fix"), "appdata": Drop("appdata")}
DEFAULT_PARTS = ["ipastore-fix"]


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
