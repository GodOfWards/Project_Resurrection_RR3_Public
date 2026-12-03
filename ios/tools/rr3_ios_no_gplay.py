#!/usr/bin/env python3
"""The iOS twin of tools/rr3_no_gplay.py (RealRacing3 14.0.1): the Settings
Facebook buttons and banner, the unlocked achievements kept on an
authenticator change, and the green Settings button as CHECK FOR UPDATES.
Every byte: ios/docs/details/ios-patch-details.md sections 28, 43 and 72.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.2 (2026-11-26; = Android no-gplay v5 without `ui`): part
`update` (Android v5, #743), the new default `keep,fblogin,update`
(`no-gplay=keep+fblogin+update`). `--parts keep,fblogin` writes v1.1.
**Needs update-link@v1** (rr3_ios_update_link.py) in the same file: patch
refuses without it, and rr3_ios_build.py reports it (`problems()`). Not
tested on an iPhone.

Version 1.1 (2026-11-13; = Android no-gplay v4 without `ui`): parts `keep`
(Android v3, #627) and `fblogin` (Android v4, #464), the new default
`keep,fblogin`. `fblogout` (v1.0) stays as a part, no longer in the
default (as Android v2+). The part bytes carry no version, so `check` and
`patches` read every mix of parts, v1.0's `no-gplay=fblogout` included;
`--parts fblogout` writes v1.0. iOS has no revision numbers of its own:
the entry is Android's with `ui` left out. Not tested on an iPhone.

Version 1.0 (2026-11-06, issue #399): part `fblogout`. Not tested on an
iPhone.

Parts (--parts, comma-separated; default keep,fblogin,update):

  fblogout  v1.0 (= Android v1 fblogout). With rr3_ios_prr_social.py the
            game counts as logged in to Facebook, so the Settings social
            row refresh 0x100807ea4 (= Android 0x1515764), on its logged-in
            branch, hides Login (+0x2c0, widget 0x186d8) and shows Logout
            (+0x2c8, widget 0x186d4):
              0x100807fe8  bl 0x100500a90 (Show) -> bl 0x100500c50 (Hide)
                           (aae2f397 -> 1ae3f397)
            Not with rr3_ios_prr_login.py v3/v4, which makes that button the
            PRR website button: each tool refuses to write over the other.

  keep      (= Android v3 keep, #627). cc::social::AchievementManager::
            OnEvent 0x1017230f0 (vtable 0x102c62f98 +0x90, = Android
            0x1d0a638) and its non-virtual thunk 0x101723130 (+0xb8, the
            listener base at +0x8, = Android 0x1d0a678), on CC event 7
            ("social authenticator changed", posted by LegacyManager /
            FederatedManager::AuthenticationFinished(changed) as on
            Android), call ClearUnlockedAchievements (+0x80, 0x101722bf8:
            [this+0xc0] = [this+0xb8], the unlocked list emptied) and then
            QueueMemberAchievementRefresh (+0x88, 0x101722c04: sends the
            now empty list to CC, request 0x14/0x1dc; Android's +0x88
            0x1d0a154 is the same function). Every achievement the game
            checks after that counts as new (pop-up, Game Center unlock).
            Both entries return at once:
              0x1017230f0  cmp w1, #0x7 -> ret  (3f1c0071 -> c0035fd6)
              0x101723130  cmp w1, #0x7 -> ret  (3f1c0071 -> c0035fd6)

  fblogin   (= Android v4 fblogin, #464). While Facebook counts as logged
            out (no CC member yet: rr3_ios_prr_social.py sets the Facebook
            user only from the server's reply), the refresh 0x100807ea4 no
            longer shows EA's Facebook Login button (+0x2c0) nor the "Get N
            free" banner (SOCIAL_FREE_BANNER 0x523fc8c3, label 0x5010,
            GAMETEXT_FACEBOOK_LOGIN_FREE_GOLD):
              0x100807ff0  bl 0x100500a90 (Show Login) -> bl 0x100500c50 (Hide)
                           (a8e2f397 -> 18e3f397)
              0x1008080e8  tbnz w20, #0, 0x100808178 -> b 0x100808178
                           (94040037 -> 24000014): the banner, hidden at
                           0x1008080e4, is never shown again (0x100808134)
            Logged in, nothing changes. Does not touch the Logout button,
            so it works with rr3_ios_prr_login.py v3/v4.

  update    (= Android v5 update, #743). The green Google Play Sign in
            button in Settings (widget 0x186dc BTN_GOOGLE_PLUS_LOG_IN,
            screen +0x2d8; the same SettingsMenu.gui ids as Android, and the
            refresh 0x100807ea4 needs all six social widgets, so the iOS
            file has it) comes back as CHECK FOR UPDATES: green, logo kept.
            iOS has no Game Center button in Settings. A tap opens
            update-link's URL (default https://site.example.org/ios/)
            through rr3_ios_update_link.py's routine 0x102b52000
            (cc::LaunchExternalBrowser 0x10170a87c). Sites:
              0x100807500  bl 0x1001106dc -> mov w0, #1 (20008052): row
                           layout 0x100807458 shows and counts the Google
                           Play frame 0x529415e5 (= Android 0x1514e98)
              0x100807ffc..0x10080800c (refresh 0x100807ea4, the Google
                           Play block, = Android 0x15158c8):
                             ldr x0, [x19, #0x2d8]; bl 0x100500a90 (Show)
                             ldr x0, [x19, #0x2e0]; bl 0x100500c50 (Hide)
                             b 0x100808050                (on to Apple)
              0x10080727c  str x0, [x19, #0x2d8] -> bl 0x102b50630
                           (set_hook, Settings setup: the store, then label
                           0x186dd reads "CHECK FOR UPDATES"; = Android
                           0x1514c00)
              0x1008086e0  mov w8, #0x86dc -> b 0x102b50658 (tap: the click
                           case of Sign in 0x186dc / Sign out 0x51d22ef7,
                           which only exited; Sign in now calls 0x102b52000
                           first; = Android 0x1515fe4)
              0x102b50630  240 bytes (ios/tools/asm/rr3_ios_no_gplay_update.s):
                           set_hook, tap, relabel (rr3_ios_prr_login_v3.s's),
                           the text. Slot 0x102b50630..0x102b50800 (after
                           gearbox; 0x102b50624..0x102b50630 stays zero). No
                           flag bytes.

Android's `ui` (Google Play buttons) has no iOS twin to patch: the iOS
"Google Play enabled" test (0x100807ffc -> 0x1001106dc) is already
`mov w0,#0 ; ret`.

Usage:
  rr3_ios_no_gplay.py check EXE
  rr3_ios_no_gplay.py patch IN OUT [--parts keep,fblogin,update] [--restore]
  (--parts keep,fblogin writes v1.1, --parts fblogout v1.0; --restore
  restores the named parts)
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "no-gplay"
VERSION = "1.2"
REQUIRES = []                          # the cave needs nothing from another tool

# rr3_ios_prr_login.py v3/v4: the Settings setup's `str x0,[x19,#0x2c8]` -> bl 0x102b50e04
PRR_LOGIN_SETUP, PRR_LOGIN_HOOK = 0x10080725C, bytes.fromhex("ea268d94")


class Fblogout(c.Part):
    """fblogout hides the button prr-login v3/v4 reuses: refuse over it."""

    def apply(self, d, args, restore):
        if not restore and c.get(d, PRR_LOGIN_SETUP, 4) == PRR_LOGIN_HOOK:
            raise SystemExit("rr3_ios_prr_login.py v3/v4 reuses the Settings Facebook Logout "
                             "button that part fblogout hides: leave fblogout out (the default)")
        super().apply(d, args, restore)


def branch(at, to, link=False):
    return struct.pack("<I", (0x94000000 if link else 0x14000000) | (((to - at) >> 2) & 0x3FFFFFF))


SHOW, HIDE = 0x100500A90, 0x100500C50  # widget Show(x0) / Hide(x0)
UPDATE_LINK = 0x102B52000              # rr3_ios_update_link.py v1.0's routine
CAVE, CAVE_END = 0x102B50630, 0x102B50800
SET_HOOK, TAP = CAVE, CAVE + 0x28
LAYOUT = 0x100807500                   # row layout: bl 0x1001106dc (Google Play frame)
REFRESH = 0x100807FFC                  # refresh: the Google Play block
SETUP = 0x10080727C                    # setup: str x0, [x19, #0x2d8]
CLICK = 0x1008086E0                    # click case: mov w8, #0x86dc
# ios/tools/asm/rr3_ios_no_gplay_update.s linked at 0x102b50630 (build line there).
CODE = bytes.fromhex(
    "606e01f9fd7bbfa9fd030091e00313aaa1db90522100a072220600100e000094"
    "fd7bc1a8c0035fd688db90522800a072bf02086bc0000054e8de8552483aaa72"
    "bf02086b6000005421e07217610600944be17217fd7bbca9fd030091e20b00f9"
    "080040f9081540f9e2031f2ae3031f2a00013fd6000300b4610300f021c00e91"
    "820300f042a00e91e3031faa5282dc97200200b4e00f00f9ff7f02a9ff1b00f9"
    "e0830091e10b40f9b080dc97e00f40f90940447908884839224108aae1830091"
    "74496797e8df403968003836e01340f90282dc97fd7bc4a8c0035fd643484543"
    "4b20464f522055504441544553000000")
assert len(CODE) == 240 and CAVE + len(CODE) <= CAVE_END and CODE.endswith(b"CHECK FOR UPDATES\0\0\0")
assert CODE[0x48:0x4C] == branch(CAVE + 0x48, CLICK + 0x1C)            # tap: b NEXT 0x1008086fc
assert CODE[0x4C:0x50] == branch(CAVE + 0x4C, UPDATE_LINK, True)      # tap: bl UPDATE_LINK
assert CODE[0x50:0x54] == branch(CAVE + 0x50, 0x100808BAC)             # tap: b EXIT 0x100808bac


def has_update_link(d):
    """True when rr3_ios_update_link.py v1's routine 0x102b52000 is in the file
    (part update's tap calls it), with its default URL or another one."""
    import rr3_ios_update_link as link
    return (link.contents(d) or "").startswith("update-link@v1")


class Update(c.Part):
    """update calls update-link's routine: refuse a file without it."""

    def apply(self, d, args, restore):
        if not restore and not has_update_link(d):
            raise SystemExit("part update needs update-link@v1 first (python3 rr3_ios_update_link.py "
                             "patch IN OUT), or leave it out: --parts keep,fblogin")
        super().apply(d, args, restore)


PARTS = {
    "fblogout": Fblogout([
        (0x100807FE8, bytes.fromhex("aae2f397"), bytes.fromhex("1ae3f397")),   # bl Show -> bl Hide (Logout)
    ]),
    "keep": c.Part([
        (0x1017230F0, bytes.fromhex("3f1c0071"), bytes.fromhex("c0035fd6")),   # cmp w1, #0x7 -> ret
        (0x101723130, bytes.fromhex("3f1c0071"), bytes.fromhex("c0035fd6")),   # cmp w1, #0x7 -> ret (thunk)
    ]),
    "fblogin": c.Part([
        (0x100807FF0, bytes.fromhex("a8e2f397"), bytes.fromhex("18e3f397")),   # bl Show -> bl Hide (Login)
        (0x1008080E8, bytes.fromhex("94040037"), bytes.fromhex("24000014")),   # tbnz w20,#0 -> b (no banner)
    ]),
    "update": Update([
        (LAYOUT, branch(LAYOUT, 0x1001106DC, True), bytes.fromhex("20008052")),  # bl 0x1001106dc -> mov w0,#1
        (REFRESH, bytes.fromhex("b821e49780020034a80240f9002540f9080040f9"),     # bl 0x1001106dc; cbz w0, 0x100808050;
         bytes.fromhex("606e41f9") + branch(REFRESH + 4, SHOW, True)           # ldr x8,[x21]; ldr x0,[x8,#0x48]; ldr x8,[x0]
         + bytes.fromhex("607241f9") + branch(REFRESH + 0xC, HIDE, True)       # -> ldr x0,[x19,#0x2d8]; bl Show;
         + branch(REFRESH + 0x10, 0x100808050)),                              #    ldr x0,[x19,#0x2e0]; bl Hide; b 0x100808050
        (SETUP, bytes.fromhex("606e01f9"), branch(SETUP, SET_HOOK, True)),     # str x0,[x19,#0x2d8] -> bl set_hook
        (CLICK, bytes.fromhex("88db9052"), branch(CLICK, TAP)),               # mov w8,#0x86dc -> b tap
        (CAVE, bytes(len(CODE)), CODE),
    ]),
}
DEFAULT_PARTS = ["keep", "fblogin", "update"]


def contents(d):
    """As Android's entry with `ui` left out: `no-gplay=keep+fblogin+update`
    (v1.2 default), `no-gplay=keep+fblogin` (v1.1), `no-gplay=fblogout` (v1.0)."""
    return c.contents(sys.modules[__name__], d)


def problems(d):
    """Combinations rr3_ios_build.py reports (as Android's problems())."""
    if PARTS["update"].state(d)[0] == "patched" and not has_update_link(d):
        return ["no-gplay part update without update-link@v1: the CHECK FOR UPDATES tap calls "
                "0x102b52000, which only rr3_ios_update_link.py v1 writes"]
    return []


if __name__ == "__main__":
    sys.exit(c.main(sys.modules[__name__]))
