#!/usr/bin/env python3
"""Remove Google Play from the game's own screens, in libRealRacing3.so
(v14.0.1, arm64, develified build). Issue #348, v2 (#464), v3 (#627), v4 (#464). Part of Project
Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
supported by Electronic Arts. v5 (#743): part `update`.

Parts (--parts, comma-separated; default ui,keep,fblogin,update):

  ui        0xcd77e0 ("Google Play enabled": [[[GOT 0x1f6d5d8]]+0x10500]
            +0xe4 == 1) always returns 0. Its 9 callers skip their Google
            Play part: the green Sign in / Sign out buttons in Settings
            (setup 0x1514e98, refreshes 0x15158c8 and 0x151932c), the
            Google Play button of the tutorial login screen
            (RookieChampionship::SocialLoginScreen, 0x138c140), the Google
            Play part of SocialMediaLoginPopup (0x14f358c) and of the
            achievement screen (0xd3e678), and 0xaeb7f0, 0xd3d4b0, 0xdb98ec
            (not identified).

              0xcd77e0  adrp x8, 0x1f6d000      -> mov w0, #0  (d00094a8 -> 52800000)
              0xcd77e4  ldr  x8, [x8, #0x5d8]   -> ret         (f942ed08 -> d65f03c0)

            The "logged in?" checks 0xcd8578 / 0xcd8498 read the same field
            inline (not through 0xcd77e0) and only OR Google Play in; with
            rr3_prr_social.py Facebook already answers "logged in", so their
            71 callers see no change (analysis/google-play-games.md §4).

  fblogout  v1 only (v1's default; v2 leaves it out, because
            rr3_prr_login.py v2 reuses this button as the website button,
            issue #464). The Facebook Logout button in Settings (+0x2e8, widget 0x186d4)
            is hidden instead of shown on the logged-in branch of the
            social row refresh 0x1515764 (Login +0x2e0 is hidden on the same
            branch, so the row shows no Facebook button):

              0x15158b0 bl 0x10bd3d8 (Show) -> bl 0x10bd5f0 (Hide)  (97ee9eca -> 97ee9f50)

  keep      v3 (#627). The AchievementManager's handler of CC event 7
            ("social authenticator changed": any change of the Facebook-slot
            user that rr3_prr_social.py sets, e.g. a new member id or
            username, or a logout) no longer empties the phone's unlocked
            list and saves it empty, so achievements are not awarded again.
            Both entry points (primary 0x1d0a638, thunk 0x1d0a678 for the
            listener base at +0x8) return at once; the event's other
            listeners are unchanged:

              0x1d0a638 cmp w1, #0x7 -> ret  (71001c3f -> d65f03c0)
              0x1d0a678 cmp w1, #0x7 -> ret  (71001c3f -> d65f03c0)

  fblogin   v4 (#464). While Facebook counts as logged out (a player whose
            game has no CC member yet: rr3_prr_social.py sets the Facebook
            user only from the server's reply), the Settings social row no
            longer shows EA's Facebook Login button (+0x2e0, widget 0x186d8,
            label GAMETEXT_LOGIN, e.g. "Inicio de sesion") nor the "Get N
            free" banner (SOCIAL_FREE_BANNER 0x523fc8c3, label 0x5010). Our
            PRR button (the Logout button, rr3_prr_login.py) still hides on
            that branch, so the row is empty; logged in, nothing changes.
            The refresh 0x1515764:

              0x15158bc bl 0x10bd3d8 (Show Login) -> bl 0x10bd5f0 (Hide)
                        (97ee9ec7 -> 97ee9f4d)
              0x15159ec tbnz w20, #0, 0x1515a7c -> b 0x1515a7c
                        (37000494 -> 14000024): the banner, hidden at
                        0x15159e8, is never shown again (it was shown at
                        0x1515a38 when no network was logged in and a
                        reward count >= 1)

  update    v5 (#743, "Check for updates"). The green Google Play Sign in
            button in Settings (+0x2f8, widget 0x186dc) comes back as
            CHECK FOR UPDATES: green, logo kept, Google Play switch
            (0xcd77e0) still off. A tap opens https://site.example.org/update
            through rr3_update_link.py's routine 0xfed480, which the
            in-game updater (v2, private) catches; without the
            updater the browser opens the page. **Needs update-link@v1 in
            the same lib** (patch refuses without it). Research:
            analysis/check-updates-button.md. Sites:

              0x1514e98 bl 0xcd77e0 -> mov w0, #1  (97df0a52 -> 52800020):
                        row layout 0x1514ddc shows the Google Play frame
                        0x529415e5 and counts it (the row centres its
                        visible frames: PRR Friends left, this one right)
              0x15158c8..0x15158d8 (refresh 0x1515764, the Google Play
                        block; no Play Games query any more):
                          ldr x0, [x19, #0x2f8]; bl 0x10bd3d8   (Show Sign in)
                          ldr x0, [x19, #0x300]; bl 0x10bd5f0   (Hide Sign out)
                          b 0x1515920                           (on to Apple)
              0x1514c00 str x0, [x19, #0x2f8] -> bl 0xfed700 (set_hook,
                        Settings setup: store, then label 0x186dd reads
                        "CHECK FOR UPDATES")
              0x1515fe4 click case (was the sign-in pop-up 0x1512078):
                          bl 0xfed480 (update_link); b 0x1516394 (exit)
              0xfed700..0xfed7c4 set_hook, relabel (a copy of
                        rr3_prr_login.py's), the text; tools/asm/
                        rr3_no_gplay_update.s. Cave 0xfec9c4..0xfede6c
                        (tables/lib-code-caves.csv, requires nothing).

Research: analysis/google-play-games.md §3-§6, analysis/settings-buttons.md.
Guide: docs/no-gplay.md.
The Java side (Play Games SDK start-up, silent sign-in) is not changed here.

Usage:
  rr3_no_gplay.py check LIB
  rr3_no_gplay.py patch IN OUT [--version N] [--parts ui,keep,fblogin] [--restore]
  (--restore without --parts restores every part)
IN may be gzipped; OUT is written uncompressed (or gzipped if it ends in .gz).
"""
import argparse
import gzip
import struct
import sys

VERSION = 5   # v1: default parts ui,fblogout; v2: ui only; v3: ui,keep; v4: ui,keep,fblogin; v5: +update

# part -> [(site, develified word, patched word)]
PARTS = {
    "ui": [
        (0xCD77E0, 0xD00094A8, 0x52800000),     # adrp x8, 0x1f6d000    -> mov w0, #0
        (0xCD77E4, 0xF942ED08, 0xD65F03C0),     # ldr x8, [x8, #0x5d8]  -> ret
    ],
    "fblogout": [
        (0x15158B0, 0x97EE9ECA, 0x97EE9F50),    # bl 0x10bd3d8 (Show)   -> bl 0x10bd5f0 (Hide)
    ],
    "keep": [
        (0x1D0A638, 0x71001C3F, 0xD65F03C0),    # cmp w1, #0x7          -> ret
        (0x1D0A678, 0x71001C3F, 0xD65F03C0),    # cmp w1, #0x7          -> ret (thunk)
    ],
    "fblogin": [
        (0x15158BC, 0x97EE9EC7, 0x97EE9F4D),    # bl 0x10bd3d8 (Show)   -> bl 0x10bd5f0 (Hide)
        (0x15159EC, 0x37000494, 0x14000024),    # tbnz w20, #0, 0x1515a7c -> b 0x1515a7c
    ],
}
# Part update (v5, #743): tools/asm/rr3_no_gplay_update.s at UPDATE_CAVE.
UPDATE_CAVE = 0xFED700
UPDATE_CAVE_DEVELIFIED = bytes.fromhex(
    "490940f94001c03d0ae10091091900f90009803dea0200f908000014e1430091e00313aace050094e8634039"
    "68000036e01740f907a93894f843009114230091c1a1fff08004030f2800805221601891e00314aaffff01a9"
    "ff1700f9ffff03a9e01b00fde81300b941b21794e89cfff00049c03d0800a852e84300b9e00f803de80240f9"
    "a90240f91f0109eb22020054e91340b90a830091090100b9890a40f98002c03d090d00f90081803c9ffe00a9"
    "9f0200f9490940f94001c03d0ae10091091900f9")
UPDATE_CAVE_CODE = bytes.fromhex(
    "fd7bbfa9fd030091607e01f9e00313aaa1db90522100a072c204001004000094680240f9fd7bc1a8c0035fd6"
    "fd7bbca9fd030091e20b00f9080040f9081540f9e2031f2ae3031f2a00013fd6e00200b4027c0090414c46f9"
    "42a446f9e3031faa48a93894200200b4e00f00f9ff7f02a9ff1b00f9e0830091e10b40f93cb21794e00f40f9"
    "0280447908084939021d1033e1830091e9a10394e883403968000036e01b40f9eba83894fd7bc4a8c0035fd6"
    "434845434b20464f522055504441544553000000")
assert len(UPDATE_CAVE_DEVELIFIED) == len(UPDATE_CAVE_CODE) == 196
PARTS["update"] = [
    (0x1514E98, 0x97DF0A52, 0x52800020),    # bl 0xcd77e0          -> mov w0, #1 (row: show the GP frame)
    (0x15158C8, 0x97DF07C6, 0xF9417E60),    # bl 0xcd77e0          -> ldr x0, [x19, #0x2f8]
    (0x15158CC, 0x360002A0, 0x97EE9EC3),    # tbz w0, ...          -> bl 0x10bd3d8 (Show Sign in)
    (0x15158D0, 0xF94002A8, 0xF9418260),    # ldr x8, [x21]        -> ldr x0, [x19, #0x300]
    (0x15158D4, 0xF9401500, 0x97EE9F47),    # ldr x0, [x8, #0x28]  -> bl 0x10bd5f0 (Hide Sign out)
    (0x15158D8, 0xF9400008, 0x14000012),    # ldr x8, [x0]         -> b 0x1515920
    (0x1514C00, 0xF9017E60, 0x97EB62C0),    # str x0, [x19, #0x2f8] -> bl 0xfed700 (set_hook)
    (0x1515FE4, 0xB0004E88, 0x97EB5D27),    # adrp x8, ...         -> bl 0xfed480 (update_link)
    (0x1515FE8, 0x91198108, 0x140000EB),    # add x8, x8, #0x660   -> b 0x1516394 (handler exit)
] + [(UPDATE_CAVE + i, struct.unpack_from("<I", UPDATE_CAVE_DEVELIFIED, i)[0],
      struct.unpack_from("<I", UPDATE_CAVE_CODE, i)[0]) for i in range(0, 196, 4)]
# The cave (tables/lib-code-caves.csv, 0xfec9c4..0xfede6c) requires nothing.
REQUIRES = []
WHAT = {"ui": "Google Play buttons and prompts",
        "fblogout": "Facebook Logout button in Settings",
        "keep": "unlocked achievements kept on an authenticator change",
        "fblogin": "no Facebook Login button or 'Get N free' banner in Settings when logged out",
        "update": "the green Settings button reads CHECK FOR UPDATES and opens /update (needs update-link@v1)"}
DEFAULT_PARTS = ["ui", "keep", "fblogin", "update"]
# --version N writes version N's default parts.
VERSION_PARTS = {1: ["ui", "fblogout"], 2: ["ui"], 3: ["ui", "keep"], 4: ["ui", "keep", "fblogin"],
                 5: DEFAULT_PARTS}


def load(path):
    data = open(path, "rb").read()
    return bytearray(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)


def part_state(d, part):
    """0 develified, 1 patched (v1), None unrecognised."""
    words = [struct.unpack_from("<I", d, s)[0] for s, _, _ in PARTS[part]]
    if words == [o for _, o, _ in PARTS[part]]:
        return 0
    if words == [n for _, _, n in PARTS[part]]:
        return 1
    return None


def contents(d):
    """`patches` entry for rr3_build.py: '' develified, None unrecognised.
    e.g. no-gplay=ui+fblogout (only revisions carry @vN)."""
    st = {p: part_state(d, p) for p in PARTS}
    if None in st.values():
        return None
    on = [p for p in PARTS if st[p]]
    return "no-gplay=" + "+".join(on) if on else ""


def has_update_link(d):
    """True when rr3_update_link.py v1's routine 0xfed480 is in the lib
    (part update's tap jumps there)."""
    try:
        import rr3_update_link
    except ImportError:
        return False
    c = rr3_update_link.contents(d)
    return bool(c) and c.split()[0] == "update-link@v1"     # any URL (#1358)


def problems(d):
    """Combinations that would break the game, for rr3_build.py patches."""
    if part_state(d, "update") == 1 and not has_update_link(d):
        return ["part update without update-link@v1: the CHECK FOR UPDATES tap jumps to 0xfed480, "
                "which only rr3_update_link.py v1 writes"]
    return []


def describe(d):
    return {p: {0: "develified", 1: "patched"}.get(part_state(d, p), "unrecognised")
            for p in PARTS}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("lib")
    p = sub.add_parser("patch")
    p.add_argument("inp")
    p.add_argument("out")
    p.add_argument("--parts", default=None,
                   help="comma-separated: " + ", ".join(PARTS) + f" (default {','.join(DEFAULT_PARTS)})")
    p.add_argument("--version", type=int, choices=sorted(VERSION_PARTS), default=VERSION,
                   help="default parts of this version (1: ui,fblogout; 2: ui; 3: ui,keep; "
                        "4: ui,keep,fblogin; 5: ui,keep,fblogin,update)")
    p.add_argument("--restore", action="store_true", help="put the develified instructions back")
    a = ap.parse_args()

    d = load(a.lib if a.cmd == "check" else a.inp)
    state = describe(d)
    for n, s in state.items():
        if s == "unrecognised":
            sys.exit(f"{n}: unexpected bytes: not the v14.0.1 develified build?")
    if a.cmd == "check":
        for n, s in state.items():
            print(f"{n} ({WHAT[n]}): {s}")
        return
    if a.parts is not None:
        parts = [x for x in a.parts.split(",") if x]
    else:   # --restore without --parts puts every part back
        parts = list(PARTS) if a.restore else VERSION_PARTS[a.version]
    for n in parts:
        if n not in PARTS:
            sys.exit(f"unknown part {n}: choose from {', '.join(PARTS)}")
    if "update" in parts and not a.restore and not has_update_link(d):
        sys.exit("part update needs update-link@v1 first (python3 tools/rr3_update_link.py patch IN OUT), "
                 "or leave it out: --parts ui,keep,fblogin")
    for n in parts:
        for site, develified, patched in PARTS[n]:
            struct.pack_into("<I", d, site, develified if a.restore else patched)
    out = gzip.compress(bytes(d)) if a.out.endswith(".gz") else bytes(d)
    open(a.out, "wb").write(out)
    print(f"{a.out}: " + ", ".join(f"{n} {s}" for n, s in describe(d).items()))


if __name__ == "__main__":
    main()
