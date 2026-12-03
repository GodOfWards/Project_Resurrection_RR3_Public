#!/usr/bin/env python3
"""Store purchases without the App Store on iOS (RealRacing3 14.0.1). The
iOS twin of tools/rr3_mtx.py v2 (same five parts). Every byte:
ios/docs/details/ios-patch-details.md section 6.

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Version 1.0 (2026-11-04): split out of ios/tools/rr3_ios_patch.py v1.8
(its part store, same bytes). NimbleMTX vtable 0x102c121e0; StoreKit is
never called. Not tested on an iPhone.

Version 1.1 (2026-11-13, issue #634): + part `online` (= Android rr3_mtx.py
v2, `store@v2`). Not tested on an iPhone.

  open   RefreshStoreCatalog 0x100afb2d0 / RefreshStorePurchases 0x100afb67c
         call their std::function<void(bool)> callback with true, return.
  buy    PurchaseStoreProduct 0x100af7fe0..: build the RR3Product and call
         MTXManager::AwardProduct 0x100af24b0 directly.
  valid  0x100af1404, 0x100af1438 `ldrb w8,[x?,#0x91]` -> `mov w8,#1`.
  list   vtable slots 5/10 (file 0x2c12208 / 0x2c12230) -> 6/11 (static list).
  online (v1.1) EA's connection check 0x100144e60(showPopup, callback)
         (= Android 0xcd80c0: game-mode feature 24, community gate
         0x100745db8, reachability [0x103287ff0] vfunc +0x98 then +0x18;
         state 1 = no network -> GAMETEXT_PROMPT_CONNECTION_ERROR popup,
         callback, 0; else 1 at 0x100144f4c without the callback) runs
         before MTXManager's purchase (0x100af13e0 = Android 0xb84344,
         0x100af13f0 = 0xb84354). Each call below becomes `mov w0, #1`
         (20 00 80 52), the check's own "online" result; the caller still
         destroys the callback it built, as after a passing check:
           0x10038adf4  1b e8 f6 97  bl 0x100144e60  store Buy (Android
                        0xee4e9c); result in x21, purchase 0x10038ae80
           0x100b406fc  d9 11 d8 97  bl 0x100144e60  Purchase/Restore
                        screen, BTN_PURCHASE (Android 0xa09098); purchase
                        0x100b4077c. BTN_RESTORE's check 0x100b407d0 stays.
           0x1009b0ba0  b0 50 de 97  bl 0x100144e60  StorePackCard2 (Pack
                        Card, Android 0xaf0618); purchase 0x1009b0d20
           0x10038c260  0e 00 00 94  bl 0x10038c298  store opening with no
                        pack listed (Android 0xee63b4; 0x10038c298 =
                        0xee6540, which calls the check): open anyway
         Every other caller of 0x100144e60 keeps EA's check.

Versions follow Android's numbering: v1 = open,buy,valid,list (`store`);
v2 = v1 + online (`store@v2`). `--version 1` writes v1 (online's original
bytes); `check` reads both.

Usage:
  rr3_ios_mtx.py check EXE
  rr3_ios_mtx.py patch IN OUT [--parts open,buy,valid,list,online] [--version 1|2] [--restore]
"""
import struct
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rr3_ios_common as c  # noqa: E402

NAME = "store"
VERSION = "1.1"
LATEST = 2
V1_PARTS = ["open", "buy", "valid", "list"]
OPEN_CODE = bytes.fromhex(
    "fd7bbea9fd030091200c40f9e00000b428008052e8430039e1430091080040f9"
    "081940f900013fd6fd7bc2a8c0035fd6")
BUY_CODE = bytes.fromhex(
    "570400b4ff0305d1e0830091e1620291e2420091e30a40b94cb0d997ff7f00a9"
    "ff0b00f9c83601b0007140f9e1830091e20317aa03008052e4030091e50314aa"
    "e603009123e9ff97e0830091e29cd897ff03059136000014")
PARTS = {
    "open": c.Part([
        (0x100AFB2D0, bytes.fromhex(
            "ff4302d1fc6f03a9fa6704a9f85f05a9f65706a9f44f07a9fd7b08a9fd030291"
            "f40301aaf30300aac80201f0081145f9"), OPEN_CODE),
        (0x100AFB67C, bytes.fromhex(
            "ff8301d1f65703a9f44f04a9fd7b05a9fd430191f40301aaf30300aac80201f0"
            "081145f9080140f9e81700f9603d01b0"), OPEN_CODE),
    ]),
    "buy": c.Part([
        (0x100AF7FE0, bytes.fromhex(
            "40040036680240f9083140f9e00313aa00013fd600040034681a40f921d800b0"
            "21303491e80300f922d80090422c359140008052c2a3d597080b403909034079"
            "204108aa885ec039890240f91f01007128b1949af62300a9"), BUY_CODE),
    ]),
    "valid": c.Part([
        (0x100AF1404, bytes.fromhex("28444239"), c.MOV_W8_1),
        (0x100AF1438, bytes.fromhex("08444239"), c.MOV_W8_1),
    ]),
    "list": c.Part([      # vtable pointers (dyld rebases them; the file holds the address)
        (0x102C12208, struct.pack("<Q", 0x100AFA9B0), struct.pack("<Q", 0x100AFA9F4)),
        (0x102C12230, struct.pack("<Q", 0x100AFA72C), struct.pack("<Q", 0x100AFA788)),
    ]),
}


class Online(c.Part):
    """`--version 1` writes the original bytes here (v1 has no `online`)."""

    def apply(self, d, args, restore):
        super().apply(d, args, restore or getattr(args, "version", LATEST) == 1)


# online (v1.1, issue #634): `bl` to EA's connection check -> mov w0, #1
PARTS["online"] = Online([
    (0x10038ADF4, bytes.fromhex("1be8f697"), c.MOV_W0_1),   # store Buy: bl 0x100144e60
    (0x100B406FC, bytes.fromhex("d911d897"), c.MOV_W0_1),   # BTN_PURCHASE: bl 0x100144e60
    (0x1009B0BA0, bytes.fromhex("b050de97"), c.MOV_W0_1),   # StorePackCard2: bl 0x100144e60
    (0x10038C260, bytes.fromhex("0e000094"), c.MOV_W0_1),   # store open, no pack: bl 0x10038c298
])
DEFAULT_PARTS = list(PARTS)


def add_args(p):
    p.add_argument("--version", type=int, choices=(1, 2), default=LATEST,
                   help="1: open,buy,valid,list (Android v1); 2 (default): + online")


def contents(d):
    """All five parts 'store@v2'; v1's four 'store'; others 'store=a+b'."""
    s = c.states(sys.modules[__name__], d)
    if any(st not in ("original", "patched") for st, _ in s.values()):
        return None
    on = [p for p, (st, _) in s.items() if st == "patched"]
    if not on:
        return ""
    if on == list(PARTS):
        return NAME + "@v2"
    if on == V1_PARTS:
        return NAME
    return NAME + "=" + "+".join(on)


if __name__ == "__main__":
    c.contents = lambda tool, d: contents(d)    # c.main's summary line: store@v2, not store=a+b+...
    sys.exit(c.main(sys.modules[__name__]))
