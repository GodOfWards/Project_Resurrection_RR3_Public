#!/usr/bin/env python3
"""Leaderboard username from the ENTER RACING CODE button on iOS
(RealRacing3 14.0.1). The iOS twin of tools/rr3_username.py v5, without
v3's live popup check and v4's Settings label. Every byte:
ios/docs/details/ios-patch-details.md section 11.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.3 (2026-11-06, issue #399): username v4 = v3 + the Settings
refresh shows the button: 0x10080aed8 `mov w1,#0` -> `mov w1,#1` before
SetVisible 0x100500d1c (Android 0x1518470 passes 1). The refresh hid the
button again after v2/v3's Show at setup, so v2 (i04) and v3 most likely
show no button. Found with the iOS SettingsMenu.gui, which has it.
Version 1.2 (2026-11-06, issue #399): username v3 (= Android v3 + v4):
the popup's red "Invalid username" line follows our name rules while
typing (`chk`, hook 0x10038f1c4 in the iOSKeyboardInput check 0x10038f06c),
and the Settings button reads "Change username (restart required)"
(`btn`, the button hook 0x1008071d0 now calls it; it stores and Shows the
button as v2 did, then sets the label's text); 244 bytes at 0x102b50310
(ios/tools/asm/rr3_ios_username_v3.s); v2's 28 bytes are zeroed.
Version 1.1 (2026-11-05, issue #299): username v2 also shows the ENTER
RACING CODE button in Settings, which iOS never shows (testers couldn't
find it on i03). Version 1.0 (2026-11-04): split out of
ios/tools/rr3_ios_patch.py v1.8 (its part name, same bytes; = username v1).
Not tested on an iPhone.

The typed name is kept in <app>/Documents/leaderboard_username.dat (the
same 28-byte format as Android; tools/rr3_username.py show / write work on
it), sent as "rrname:<name>" in every request header, and shown as the
player's own name. Code: ios/tools/asm/rr3_ios_username.s, 748 bytes at
0x102341800 (the __TEXT gap, after rr3_ios_tt_laps.py's best cave).
  0x100808ed4  the popup's std::function target -> name_set 0x102341800
  0x10080875c  popup keyboard `mov w7,#1` (password field) -> `mov w7,#0`
  0x100808730  popup title -> "Change username (restart required)"
  0x10170c8bc  request header writer `ldr x0,[x21]` -> `b name_hdr`
  0x1016e6b88  MemberManager display-name getter -> `b name_get`
v2 adds (code: ios/tools/asm/rr3_ios_username_button.s, 28 bytes at
0x102341b00, after the 748):
  0x1008071d0  Settings setup `str x0,[x19,#0x288]` (keeps the button)
               -> `bl show_btn`: store it, then Show it (0x100500a90).
               (Not enough: the screen refresh hides it again, see v4.)
v4 adds:
  0x10080aed8  Settings refresh `mov w1,#0` (01008052) -> `mov w1,#1`
               (21008052): SetVisible(button, 1), as Android.
`check` knows v1..v4 (`patches` entry `username` / `username@v2` /
`username@v3` / `username@v4`); `--username-version 1|2|3` writes an older
one.

Usage:
  rr3_ios_username.py check EXE
  rr3_ios_username.py patch IN OUT [--username-version 1|2|3|4] [--restore]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "username"
VERSION = "1.3"
CAVE = 0x102341800
CODE = bytes.fromhex(
    "fd7baca9fd030091ffff01a9ffff02a9e10300b4e00301aa8000009480030034"
    "ee9300910d0080d22a696d38ca692d38ad050091bf010ceb83ffff54484a8a52"
    "a8caa972e81b00b928008052e81f00b9ec2300b9e003019163000094e0030191"
    "01130070e0bffc97200100b4e00b00f9e30300aae0630091210080d2820380d2"
    "0cc0fc97e00b40f9bcbffc97fd7bd4a8c0035fd6fd7baca9fd030091e0030191"
    "2a000094e0010034081c0011e83700b9e00313aae1d3009182008052ef91cf97"
    "e00313aac10f0010e2008052eb91cf97e00313aae1930091e22340b9e791cf97"
    "fd7bd4a8a00240f9f62bcf17fd7baba9fd030091e02314a9e003019113000094"
    "c0010034eaa740f95f7d00a95f0900f9405d0039eb9300910c0080d269696c38"
    "49692c388c0500919f0100eb83ffff54fd7bd5a8c0035fd6e02354a9fd7bd5a8"
    "ff4301d19294ce17fd7bbea9fd030091f30b00f9b30340f9e00f00f922000094"
    "e00f40f9010b00509fbffc97400300b4600a00f9e30300aa60620091210080d2"
    "820380d2a7bffc97601e00f9600a40f97abffc97601e40f91f7000f1c1010054"
    "681a40b9494a8a52a9caa9721f01096b21010054681e40b91f050071cb000054"
    "602240b9090c00513f350071480000540200001400008052f30b40f9fd7bc2a8"
    "c0035fd6ffc300d1fd7b02a9fd830091e00f00f9a47b8a97e00300f9e00f40f9"
    "012080d2e204001029c5fc97fd7b42a9ffc30091c0035fd6ce030010cf4140a9"
    "e90300aa0a1440385f810071a0ffff54eb0309aaea0100345f81007160010054"
    "0d0400d1bf010bebe10100545ffd0171a80100545f011a72ee01909ace25ca9a"
    "2e010036eb0300aa0a144038f2ffff176c0109cb8d0d00d1bf3500f1e0879f1a"
    "c0035fd600008052c0035fd61f2003d5000000000a6cff83feffff87feffff47"
    "25732f6c6561646572626f6172645f757365726e616d652e6461740072726e61"
    "6d653a7762007262004368616e676520757365726e616d652028726573746172"
    "742072657175697265642900")
assert len(CODE) == 748 and CAVE + len(CODE) <= 0x102342000
V1 = [
    (0x100808ED4, bytes.fromhex("080000b008a10191"), bytes.fromhex("c8d900b008012091")),
    (0x10080875C, bytes.fromhex("27008052"), bytes.fromhex("07008052")),
    (0x100808730, bytes.fromhex("40ee00f000803f91"), bytes.fromhex("c0d900b000242b91")),
    (0x10170C8BC, bytes.fromhex("a00240f9"), bytes.fromhex("f6d33014")),
    (0x1016E6B88, bytes.fromhex("ff4301d1"), bytes.fromhex("596b3114")),
    (CAVE, bytes(len(CODE)), CODE),
]
BTN_CAVE = 0x102341B00                  # after the 748 (0x102341aec)
BTN_CODE = bytes.fromhex("604601f9a00000b4fd7bbfa9fd030091e0fb8697fd7bc1a8c0035fd6")
assert BTN_CAVE >= CAVE + len(CODE) and BTN_CAVE + len(BTN_CODE) <= 0x102342000
BUTTON = [                              # v2: show the Settings button
    (0x1008071D0, bytes.fromhex("604601f9"), bytes.fromhex("4cea6c94")),   # bl 0x102341b00
    (BTN_CAVE, bytes(len(BTN_CODE)), BTN_CODE),
]
V3_AT = 0x102B50310                     # chk + btn, ios/tools/asm/rr3_ios_username_v3.s (the __TEXT tail)
V3_CODE = bytes.fromhex(
    "69aa41f9490200b42a0140f9ab0400d06b6101915f010beba10100542a0540f9"
    "8bbfffb06b0120915f010beb01010054a85e4039e00315aa48003836a00240f9"
    "b2c5df979402000a50fc6017a85e40399afb6017604601f9c00400b4fd7bbda9"
    "fd030091c7c16697680240f9081540f9e00313aaa1899752213eaa72e2031f2a"
    "e3031f2a00013fd6200300b4610300f021c00e91820300f042a00e91e3031faa"
    "1583dc97400200b4e00b00f9ffff01a9ff1700f9e063009181bfffb021242b91"
    "7281dc97e00b40f90940447908884839224108aae1630091364a6797e8bf4039"
    "68003836e00f40f9c482dc97fd7bc3a8c0035fd6")
assert len(V3_CODE) == 244 and V3_AT + len(V3_CODE) <= 0x102B50800
V3_ONLY = [                             # v3: the live check, and the button hook to btn
    (0x10038F1C4, bytes.fromhex("a85e4039"), bytes.fromhex("53049f14")),   # ldrb w8,[x21,#0x17] -> b chk
    (V3_AT, bytes(len(V3_CODE)), V3_CODE),
]
V3_HOOK = bytes.fromhex("65248d94")     # 0x1008071d0 -> bl btn 0x102b50364
SHOW = [(0x10080AED8, bytes.fromhex("01008052"), bytes.fromhex("21008052"))]   # v4: mov w1,#0 -> #1
LATEST = 4


class Username:
    """v1 = V1; v2 = V1 + BUTTON; v3 = V1 + V3_ONLY + the button hook to btn
    (v2's 28 bytes at 0x102341b00 zeroed: only one version's bytes at a time);
    v4 = v3 + SHOW."""

    def __init__(self):
        self.v1, self.button, self.v3, self.show = c.Part(V1), c.Part(BUTTON), c.Part(V3_ONLY), c.Part(SHOW)
        self.sites = V1 + BUTTON + V3_ONLY + SHOW

    def state(self, d):
        (s1, _), (s2, _), (s3, _) = self.v1.state(d), self.button.state(d), self.v3.state(d)
        s4 = self.show.state(d)[0]
        if s4 == "unknown":
            return "unknown", None
        if s4 == "patched":                     # only ever written with v3
            ok = (s1 == s3 == "patched" and c.get(d, 0x1008071D0, 4) == V3_HOOK
                  and c.get(d, BTN_CAVE, len(BTN_CODE)) == bytes(len(BTN_CODE)))
            return ("patched", "@v4") if ok else ("unknown", None)
        hook, btn = c.get(d, 0x1008071D0, 4), c.get(d, BTN_CAVE, len(BTN_CODE))
        if (s1, s2, s3) == ("original",) * 3:
            return "original", None
        if s1 == "patched" and s2 == "original" and s3 == "original":
            return "patched", None
        if s1 == "patched" and s2 == "patched" and s3 == "original":
            return "patched", "@v2"
        if s1 == "patched" and s3 == "patched" and hook == V3_HOOK and btn == bytes(len(BTN_CODE)):
            return "patched", "@v3"
        return "unknown", None

    def apply(self, d, a, restore):
        v = getattr(a, "username_version", None) or LATEST
        if v not in (1, 2, 3, 4):
            raise SystemExit("--username-version must be 1, 2, 3 or 4")
        self.v1.apply(d, a, restore)
        self.button.apply(d, a, True)           # back to the original first
        self.v3.apply(d, a, True)
        self.show.apply(d, a, True)
        if restore or v == 1:
            return
        if v == 2:
            self.button.apply(d, a, False)
        else:
            self.v3.apply(d, a, False)
            c.put(d, 0x1008071D0, V3_HOOK)
            if v == 4:
                self.show.apply(d, a, False)

    def plant(self, d):
        self.v1.plant(d)
        self.button.plant(d)
        self.v3.plant(d)
        self.show.plant(d)

    def end(self):
        return max(self.v1.end(), self.button.end(), self.v3.end())


PARTS = {"username": Username()}
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--username-version", type=int, choices=(1, 2, 3, 4), default=LATEST,
                   help=f"1 = v1.0's bytes, 2 = also show the Settings button, 3 = v2 + the live check and the "
                        f"button text, 4 = v3 + the Settings refresh shows the button (default {LATEST})")


def contents(d):
    return c.contents(sys.modules[__name__], d)


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
