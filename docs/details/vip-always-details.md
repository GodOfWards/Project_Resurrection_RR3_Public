# VIP offer after every paid car purchase (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every changed byte of `tools/mods/rr3_vip_always.py` v1. Summary:
[vip-always.md](../vip-always.md). Based on PhilouFox's lib v15j (Discord,
2026-11-19), re-made by Project Resurrection.

`libRealRacing3.so` v14.0.1 arm64, develified build (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Static analysis and an emulator check;
nothing here was tested in game.

## 1. Where the offer is decided

The car purchase handler `0xd65758` is a virtual method (slot `+0x2f0`;
relocations at `0x1e26738`, `0x1e270c0`, `0x1e64e18`, `0x1e65150`,
`0x1ed8c98`) with two bool arguments, `w1` and `w2`. Early on it stores:

```
d6579c  bl   0x152c2d8           ; character byte +0x1c (getter)
d657b0  mov  w24, w0
d6582c  stp  w24, w23, [sp, #0x18]   ; [sp+0x18] = that byte, [sp+0x1c] = w2
```

After the purchase (analytics, garage update), it sets the character byte
to 1 if it was 0 (`0xd661ec`, setter `0x152c2e0`), then decides whether to
offer VIP:

```
d661d0  ldr  w20, [sp, #0x18]    ; the byte, as it was before this purchase
d66210  ldr  w8, [sp, #0x1c]     ; w2
d66214  bic  w20, w20, w8        ; w20 = byte AND NOT w2
d66218  bl   0xcfea60            ; game feature 0x21 on?
d6621c  tbz  w20, #0, 0xd66284   ; no offer
d66220  tbz  w0, #0, 0xd66284    ; no offer
d66224  ...                      ; the VIP pop-up (0x150e7b4)
```

So EA offers VIP when the byte was set, `w2` is 0 and feature `0x21` is on.

## 2. The change (v1)

| Site | Develified | Patched |
|---|---|---|
| `0xd66214` | `0a280294` `bic w20, w20, w8` | `d503201f` `nop` |

`w2` no longer matters: the offer comes whenever the byte was set and the
feature is on. Same bytes as PhilouFox's v15j. v15j also puts back
`0xd6621c` (the analytics skip of his v15b, `tbz` → `b`); this tool doesn't
touch it.

`contents()` gives `vip-always`. Tool in `tools/mods/`
(`tools/mods/README.md`).

## 3. Checks

`tools/tests/rr3_vip_always_test.py`: tool behaviour, then
`0xd66210..0xd66224` in an emulator for all eight combinations of the byte,
`w2` and the feature (stub for `0xcfea60`). Develified: offer only for
byte = 1, `w2` = 0, feature on. Patched: offer for byte = 1 and feature on,
`w2` either way.

## 4. Not traced

- What `w2` means (PhilouFox: free cars still get no offer, so it isn't
  "free car"; inferred).
- What the character byte `+0x1c` is (set after the first purchase).
- What the pop-up's VIP choice costs or does.
