#!/usr/bin/env python3
"""Send RR3 iOS's Cloudcell syncs, asset downloads and asset fallback to our
own servers instead of EA's dead hosts (iOS RealRacing3 14.0.1). The iOS
twin of tools/rr3_cc_local.py. Guide: ios/docs/ios-patch.md; every byte:
ios/docs/details/ios-patch-details.md sections 3 and 7.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.2 (2026-11-26): part https (issue #1015, = Android
rr3_cc_local.py part https). Version 1.1 (2026-11-05): sync v2 also moves the server time request
(issue #299). Version 1.0 (2026-11-04): split out of
ios/tools/rr3_ios_patch.py v1.8 (its parts sync, cdn, fallback, same bytes).
Parts (--parts, default sync):

  sync      CC_Sync.php and (v2) the server time request to --host (max 23
            characters) / --port. The Live format "%04u-%s%s.cloudcell.com"
            (0x102745edf, snprintf at 0x10172dbd8) and the Sandbox host
            "connect-sandbox.cloudcell.com" (0x102745eb2, strlen) become HOST;
            both CC_Sync.php builders (0x10170baf4, 0x10170e118) `ldr w4,[x8]`
            (443) -> `mov w4,#PORT`. https only on port 443 (constructor
            0x1016e2754), so another port is plain http (part https changes
            that); the 14.0.1 IPA allows it (NSAllowsArbitraryLoads).
            v2 (= Android sync v2): the /time builder 0x1016e3234 (only
            caller cc::ServerTimeManager 0x1016f4254) `ldr w4,[x22,#0x18]`
            (443) at 0x1016e329c -> `mov w4,#PORT`, so /time goes to
            http://HOST:PORT/time and the game's server time becomes
            "reliable" (without it OMP doesn't work; the debug menu's reset
            was the workaround, i03 test 2026-11-05).
            v1 (builds i01..i03): CC_Sync.php only. `check` knows both;
            `--sync-version 1` writes v1.
  cdn       asset downloads from --cdn-host instead of firemonkeys.akamaized.net
            (0x102745e41, read through strlen: max 25 characters, https).
  fallback  the Cloudcell asset fallback "0037-assets.cloudcell.com"
            (0x102571288, a fixed 25-byte copy) -> --fallback-host, exactly 25.
  https     (v1.2, issue #1015, ios/analysis/ios-https.md; not in the default)
            Every Cloudcell request built from host + port goes through
            cc::HttpRequest's constructor 0x1016e2754 (callers: both
            CC_Sync.php builders, /time by a tail call at 0x1016e32c4, the
            asset packs in cc::AssetManager::Update 0x1016c7fe8 (port 443),
            /assetman/assetManGetUserList.php 0x1001f8770 (port 80)). It sets
            +0xb0 ("https", read by BuildFormattedUrl 0x1016e28fc: "https://"
            or "http://" + host + ":" + port + "/" + path) and +0xb5
            (https & w5) from `port == 443`:
              0x1016e2844  cmp  w22, #0x1bb       -> cmp  w22, #0x50
              0x1016e2848  cset w8, eq            -> cset w8, ne
              0x1016e284c  csel w9, wzr, w21, ne  -> csel w9, wzr, w21, eq
            so every port but 80 is https (Android changes 2 instructions;
            iOS computes +0xb5 from the flags, hence the third). URL-string
            requests (cc::HttpRequest::SetUrl 0x1016e2bf8: ghosts, saves) keep
            their URL's own scheme. TLS is NSURLSession's: the session
            delegate (AppleHttpSessionDelegate 0x10172ec6c) trusts any
            certificate for *cloudcell.com and *ea.com and leaves every other
            host to the system, which doesn't know our CA. So on its own this
            part makes our syncs fail: use it with rr3_ios_cc_trust.py
            (pins our CA for our host; ios/analysis/ios-https.md).

Usage:
  rr3_ios_cc_local.py check EXE
  rr3_ios_cc_local.py patch IN OUT [--parts sync,cdn,fallback,https] [--host HOST --port PORT]
                                   [--sync-version 1|2] [--cdn-host HOST]
                                   [--fallback-host HOST25] [--restore]
"""
import struct
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "cc-local"
VERSION = "1.2"

PORT_SITES = [0x10170BAF4, 0x10170E118]
LDR_W4_X8 = bytes.fromhex("040140b9")
TIME_AT = 0x1016E329C                   # /time builder 0x1016e3234 (sync v2)
LDR_W4_X22 = bytes.fromhex("c41a40b9")  # ldr w4, [x22, #0x18]
SYNC_LATEST = 2
FMT = c.StringPart(0x102745EDF, b"%04u-%s%s.cloudcell.com", 23, opt="--host")
SANDBOX = c.StringPart(0x102745EB2, b"connect-sandbox.cloudcell.com", 29, opt="--host")


def movz_w4(port):
    if port is None or not 1 <= port <= 0xFFFF:
        raise SystemExit("--port must be 1..65535")
    return struct.pack("<I", 0x52800000 | (port << 5) | 4)


class Sync:
    def port_state(self, d):
        """(state, (port, sync version)) of the port sites and /time."""
        words = {c.get(d, a, 4) for a in PORT_SITES}
        tm = c.get(d, TIME_AT, 4)
        if words == {LDR_W4_X8}:
            return ("original", None) if tm == LDR_W4_X22 else ("unknown", None)
        if len(words) == 1:
            w = words.pop()
            if struct.unpack("<I", w)[0] & 0xFFE0001F == 0x52800004:
                port = (struct.unpack("<I", w)[0] >> 5) & 0xFFFF
                if tm == LDR_W4_X22:
                    return "patched", (port, 1)
                if tm == w:
                    return "patched", (port, 2)
        return "unknown", None

    def state(self, d):
        (s1, host), (s2, _), (s3, pv) = FMT.state(d), SANDBOX.state(d), self.port_state(d)
        st = {s1, s2, s3}
        if st == {"patched"}:
            port, v = pv
            return "patched", ("@v2=" if v == 2 else "") + f"{host}:{port}"
        return (st.pop(), None) if len(st) == 1 else ("mixed", None)

    def apply(self, d, a, restore):
        host = None if restore else a.host
        FMT.write(d, host, restore)
        SANDBOX.write(d, host, restore)
        for addr in PORT_SITES:
            c.put(d, addr, LDR_W4_X8 if restore else movz_w4(a.port))
        v = getattr(a, "sync_version", None) or SYNC_LATEST
        if v not in (1, 2):
            raise SystemExit("--sync-version must be 1 or 2")
        c.put(d, TIME_AT, movz_w4(a.port) if not restore and v == 2 else LDR_W4_X22)

    def plant(self, d):
        FMT.plant(d)
        SANDBOX.plant(d)
        for addr in PORT_SITES:
            c.put(d, addr, LDR_W4_X8)
        c.put(d, TIME_AT, LDR_W4_X22)

    def end(self):
        return max(FMT.end(), SANDBOX.end())


class Host:
    def __init__(self, part, attr):
        self.part, self.attr = part, attr

    def state(self, d):
        return self.part.state(d)

    def apply(self, d, a, restore):
        self.part.write(d, None if restore else getattr(a, self.attr), restore)

    def plant(self, d):
        self.part.plant(d)

    def end(self):
        return self.part.end()


CDN = c.StringPart(0x102745E41, b"firemonkeys.akamaized.net", 25, opt="--cdn-host")
FALLBACK = c.StringPart(0x102571288, b"0037-assets.cloudcell.com", 25, exact=True, opt="--fallback-host")
# https (v1.2): "use https" from `port != 80` instead of `port == 443` (constructor 0x1016e2754)
HTTPS = c.Part([
    (0x1016E2844, bytes.fromhex("dfee0671"), bytes.fromhex("df420171")),   # cmp w22,#0x1bb -> cmp w22,#0x50
    (0x1016E2848, bytes.fromhex("e8179f1a"), bytes.fromhex("e8079f1a")),   # cset w8,eq -> cset w8,ne
    (0x1016E284C, bytes.fromhex("e913951a"), bytes.fromhex("e903951a")),   # csel w9,wzr,w21,ne -> ,eq
])
PARTS = {"sync": Sync(), "cdn": Host(CDN, "cdn_host"), "fallback": Host(FALLBACK, "fallback_host"),
         "https": HTTPS}
DEFAULT_PARTS = ["sync"]


def add_args(p):
    p.add_argument("--host", help="sync host, max 23 characters")
    p.add_argument("--port", type=int, help="sync port (not 443 = plain http, unless part https)")
    p.add_argument("--sync-version", type=int, choices=(1, 2), default=SYNC_LATEST,
                   help=f"part sync: 1 = CC_Sync.php only, 2 = also /time (default {SYNC_LATEST})")
    p.add_argument("--cdn-host", help="asset CDN host, max 25 characters, https")
    p.add_argument("--fallback-host", help="asset fallback host, exactly 25 characters")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
