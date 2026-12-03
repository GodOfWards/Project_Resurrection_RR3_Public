# RRTV link (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../rrtv-link.md](../rrtv-link.md). Research:
[analysis/rrtv-view-content.md](../../analysis/rrtv-view-content.md).
Issue #888. Tool `tools/rr3_rrtv_link.py` v1, code
`tools/asm/rr3_rrtv_link.s`, check `tools/tests/rr3_rrtv_link_test.py`.
develified lib only (md5 `0e8cc145…`, one APK for every GPU).

## 1. What the game does

VIEW CONTENT (click handler 0xabaf1c) copies the item into the popup,
calls NewsRoomManager 0x118b380, then closes the popup (0x14ea7cc).
0x118b380 calls the RRTV web helper **0xa648a4**, which copies the item
(item string 2, `item+0x30`, lands at `helper+0x58`, held in x21) and then:

```
a649f4  ldr  w8, [x19, #0x30]     ; item type
a649f8  cmp  w8, #2
a649fc  b.eq 0xa64a94             ; content: return 1 (nothing opens)
a64a00  ...                       ; video / live: "https://www.youtube.com/watch?v="
                                  ; + string 2 -> bl 0x1cbc61c (phone's browser)
```

## 2. Changed bytes (v1)

| Address | Develified | v1 |
|---|---|---|
| 0xa649fc | `0x540004C0` `b.eq 0xa64a94` | `0x141622F5` `b 0xfed5d0` |
| 0xfed5d0..0xfed5fc | 11 words of the dead benchmark filler | `rrtv_link` (below) |

`b.eq` reaches only ±1 MB, so the site is a plain `b` and the cave tests
the flags from 0xa649f8 again. The cave starts at the first free byte
after `omp-classpos@v1` (`rr3_patch_sites.py caves`; the filler
0xfec9c4..0xfede6c requires nothing). `rr3_patch_sites.py check`: no
overlaps.

## 3. `rrtv_link` (0xfed5d0)

```
fed5d0  b.eq 0xfed5d8             ; type 2
fed5d4  b    0xa64a00             ; else the video path, as before
fed5d8  ldrb w8, [x21]            ; libc++ string: bit 0 = long form
fed5dc  tbnz w8, #0, 0xfed5e8
fed5e0  lsr  x8, x8, #1           ; short: size = byte0 >> 1
fed5e4  b    0xfed5ec
fed5e8  ldr  x8, [x21, #8]        ; long: size at +8
fed5ec  cbz  x8, 0xfed5f8         ; empty: as before
fed5f0  mov  x0, x21
fed5f4  bl   0x1cbc61c            ; LaunchExternalBrowser (copies the string)
fed5f8  b    0xa64a94             ; return 1, as before
```

0x1cbc61c is the call `rr3_community.py` and `rr3_update_link.py` use
(Uri.parse, Intent ACTION_VIEW, startActivity). The helper's prologue
saved x30. The code after 0xa64a94 reads only x24, x29 and the stack, and
callee-saved registers survive the call. No connection check: offline,
the browser shows its own error.

## 3a. v2: rr3:// links go to the game itself (#918, 2026-11-25)

**Why.** On b61-stable (v1), VIEW CONTENT on an invite popup handed
`rr3://MultiplayerInvite/…` to Android:
1. Android started RR3's `UnpackAssetsActivity`, which passed it on to the
   running `MainActivity` (`onNewIntent`).
2. The game was paused and resumed within about 0.25 s.
3. It logged hundreds of `failed to generate vertex buffer ID!` and
   crashed natively (SIGSEGV) about 3 s later.

The full system log is in #918. So v2 never sends `rr3://` out of the game.

**Changed bytes (v2)**

| Address | Develified | v2 |
|---|---|---|
| 0xa649fc | `0x540004C0` `b.eq 0xa64a94` | `0x17FC8CB6` `b 0x987cd4` |
| 0x987cd4..0x987d94 | zero padding (before `.text`) | `rrtv_link` v2, 48 words (below) |
| 0xfed5d0..0xfed5fc | dead benchmark filler | **left develified** (v1's cave, unused by v2) |

v2's code doesn't fit v1's 44 bytes (the next 4 bytes are free, then
`trim@v10`+), so it moved to the padding between `.eh_frame` and `.text`
(0x9876c4..0x988000, `requires` empty), right after `settings@v9`
(0x9876c8..0x987cd4). `rr3_patch_sites.py check`: no overlaps.
`patch` turns v1 into v2 (and `--version 1` back) with the same bytes as
from develified: every version's image lists the site and both caves.

**`rrtv_link` v2 (0x987cd4)**, from `tools/asm/rr3_rrtv_link.s`:

```
987cd4  b.eq 0x987cdc
987cd8  b 0xa64a00
987cdc  ldrb w8, [x21]
987ce0  tbnz w8, #0x0, 0x987cf0
987ce4  lsr x9, x8, #1
987ce8  add x10, x21, #0x1
987cec  b 0x987cf8
987cf0  ldr x9, [x21, #0x8]
987cf4  ldr x10, [x21, #0x10]
987cf8  cbz x9, 0x987d90
987cfc  cmp x9, #0x6
987d00  b.lo 0x987d88
987d04  ldr w11, [x10]
987d08  mov w12, #0x7272            // =29298
987d0c  movk w12, #0x3a33, lsl #16
987d10  cmp w11, w12
987d14  b.ne 0x987d88
987d18  ldrh w11, [x10, #0x4]
987d1c  mov w12, #0x2f2f            // =12079
987d20  cmp w11, w12
987d24  b.ne 0x987d88
987d28  sub sp, sp, #0x40
987d2c  stp xzr, xzr, [sp]
987d30  str xzr, [sp, #0x10]
987d34  stp xzr, xzr, [sp, #0x18]
987d38  str xzr, [sp, #0x28]
987d3c  mov x0, x21
987d40  mov x1, sp
987d44  add x2, sp, #0x18
987d48  bl 0xcd8768
987d4c  bl 0x10ab9c4
987d50  mov x1, sp
987d54  add x2, sp, #0x18
987d58  mov w3, wzr
987d5c  bl 0x14c7a7c
987d60  ldrb w8, [sp]
987d64  tbz w8, #0x0, 0x987d70
987d68  ldr x0, [sp, #0x10]
987d6c  bl 0x1e17b50
987d70  ldrb w8, [sp, #0x18]
987d74  tbz w8, #0x0, 0x987d80
987d78  ldr x0, [sp, #0x28]
987d7c  bl 0x1e17b50
987d80  add sp, sp, #0x40
987d84  b 0x987d90
987d88  mov x0, x21
987d8c  bl 0x1cbc61c
987d90  b 0xa64a94
```

- **`rr3://`** (exactly lowercase, 6 bytes or more): the debug menu's
  "Main Menu › Enter Deep Link" sequence (0xa7c82c..0xa7c85c), also used
  by `browser-rr3@v1`:
  - 0xcd8768 parses the URL into `cmd` / `params`;
  - 0x10ab9c4 returns the MainMenuManager;
  - 0x14c7a7c(mgr, cmd, params, false) stores the command (lookup 0xa3b74c
    upper-cases it), and the main menu runs it (0x14c21b0;
    MULTIPLAYERINVITE = case 13 → 0xf790ac, the game's invite popup).

  The two strings live in the cave's own 0x40 bytes below sp and are
  freed when long. This runs on the game thread (the popup's click
  handler, 0xabaf1c → 0x118b380 → the helper), so there is no Android
  round trip and no pause/resume.
- **Anything else** (http, https, "RR3://", "rr3:/"): 0x1cbc61c, the
  phone's browser, as in v1.
- **Registers:** x21 is callee-saved and survives the calls; x30 was
  saved by the helper's prologue; only scratch registers change.

## 4. Test

`python3 tools/tests/rr3_rrtv_link_test.py` covers v2 (the default):
- the v2 cave words against the `.s` file;
- `patch` changes only the site and 0x987cd4..0x987d94;
- v1 → v2 and v2 → v1 give the same bytes as from develified;
- in the emulator, with stubs for the parser, the manager getter, the
  dispatcher and operator delete:
  - an invite link (long form): parse(x0 = string 2), the manager, then
    the dispatcher with the manager, `MultiplayerInvite`, the params and
    w3 = 0; the long params string is freed; 0x1cbc61c is never called;
  - `rr3://STORE/` (short form): no frees;
  - a long command: the command string is freed;
  - https, "rr3:/", "RR3://…" and "rr3:x//": 0x1cbc61c only;
  - empty: nothing; types 0 and 1: the video path;
  - sp and x19..x29 unchanged.

And v1 (`--version 1`):
- the cave words against the `.s` file (when llvm-mc and ld.lld are
  installed);
- only the site and the cave change;
- `contents()` and `check`;
- in the emulator, from 0xa649f4:
  - develified content items reach 0xa64a94 with nothing opened;
  - patched content items with a short-form and a long-form URL call
    0x1cbc61c with x0 = string 2 (it reads back as the URL), then reach
    0xa64a94;
  - an empty string 2 opens nothing;
  - types 0 and 1 reach the video path 0xa64a00;
  - sp and x19..x29 are unchanged;
- gzipped output, refusal of unexpected bytes, and `--restore` byte for
  byte.

## 5. Not known yet

- **v2:** the crash on b61 is read as the pause/resume losing the GL
  context; the backtrace is not in yet (#918).
- **v2:** the popup click runs on the game thread. This comes from the
  code path, not traced to the thread.
- **v2:** 0xf790ac reached through the dispatcher shows its popup with no
  alert text. The text may be blank, as for the debug menu's entry.
- **v2:** the stored command runs once the news popup has closed (the
  main menu is under it).

- That content items pass the helper's checks before 0xa649f8 in game.
  The video items of the 2026-11-07 test did (YouTube opened).
- Other callers of 0x118b380 (RRTV hub 0xae3b68, 0xa9b828, 0xedfbbc,
  deep-link action 0x118e168) now also open string 2 for content items.
  CC is the only source of items.
