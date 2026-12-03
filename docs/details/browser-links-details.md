# Game browser: rr3:// links go to the game: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../browser-links.md](../browser-links.md). Issue #492 (#427).
Research: [`analysis/online-multiplayer.md`](../../analysis/online-multiplayer.md)
"The game's browser and links" and "Joining from the game's own browser".
Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Encodings made with
llvm-mc + ld.lld (build line in `tools/asm/rr3_browser_links.s`) and checked
with llvm-objdump. Emulator check: `tools/tests/rr3_browser_links_test.py`
(unicorn). Not tested in game.

## 1. The browser's link check

CloudCell's WebView (`UserInterfaceManager$14`) asks the lib about every
link through `WebBrowserLoadShouldStartCallback` (0x1cfa028), which calls
`LoadShouldStartCallback` (0x1cbbaa0, entered as `(this, ?, const
std::string& url)`; `mov x20, x0`, `mov x19, x2`):

1. `0x1cbbacc`: a `std::function` hook at `this+0x40` (its `__f_` at
   `+0x60`, call slot `+0x30`); false = not loaded (`0x1cbbe60`).
2. `0x1cbbae8`: static strings (guards `0x1fc6e58`, `0x1fc6e60`), then
   `close://` → vtable `+0x50` on `this` (0x1cbbc74), return false.
3. `externalbrowser://X` → `http://X` in the phone's browser, return false.
4. Anything else: return true (the WebView loads it; it knows only http(s)).

`0x1cbbe60`: `mov w0, wzr`, stack-guard check (`[x22+0x28]` against
`[x29-0x38]`), epilogue (`ldp` of x19..x23, x29, x30; `add sp, sp, #0xa0`),
`ret`.

## 2. How the game takes a deep link

The debug menu's "Main Menu › Enter Deep Link" (0xa7c7ec..0xa7c85c):

    insert "rr3://" in front of the typed text
    0xcd8768(&text, &cmd, &params)       strncpy + strtok: "rr3://<cmd>/<params>"
    0x10ab9c4()                          -> MainMenuManager
    0x14c7a7c(mgr, &cmd, &params, 0)     0xa3b74c upper-cases cmd and maps it through
                                         32 names (MULTIPLAYERINVITE = 13), then
                                         0x14c7ed4 stores command + params at
                                         mgr+0x8078 / +0x8090

The main menu runs the stored command (0x14c21b0, switch 0x529038); case
13 (0x14c2a20) calls `0xf790ac(invite manager, NULL, params)`, the game's
invite popup, the same one the Android launch path reaches. The news
room's RRTV hub uses the same dispatcher (0xa6670c), but only after a
video has played, so it can't serve as a join button.

## 3. The patch (v1)

| Address | Develified | Patched |
|---|---|---|
| `0x1cbbae8` | `F0001848` `adrp x8, 0x1fc6000` | `17E322A1` `b 0x158456c` |
| `0x158456c..0x1584628` | dead physics-state compare (47 words) | `tools/asm/rr3_browser_links.s` (47 words) |

The cave (x19 = url, x20 = browser, x22 = TPIDR_EL0; frame 0xa0 already
made by the function; sp+0x00..0x2f not live yet; x8..x12 scratch, since
the original code sets x8 at 0x1cbbae8 and the others before reading them):

1. Size and data of the libc++ string (bit 0 of byte 0 = long form: size
   at +8, data at +16; else size = byte0 >> 1, data at +1).
2. Size < 6, or the first 6 bytes are not `rr3://` (`0x3a337272` + `0x2f2f`,
   unaligned loads): the replaced `adrp x8, 0x1fc6000`, then `b 0x1cbbaec`.
   Upper case `RR3://` is not taken.
3. Else two empty strings at sp+0 (cmd) and sp+24 (params),
   `bl 0xcd8768(url, sp, sp+24)`, `bl 0x10ab9c4`,
   `bl 0x14c7a7c(x0, sp, sp+24, 0)`.
4. Each string in long form is freed (`bl 0x1e17b50`, operator delete).
5. `ldr x8, [x20]; mov x0, x20; ldr x8, [x8, #0x50]; blr x8` (close, as
   `close://`), then `b 0x1cbbe60` (return false through the function's own
   epilogue).

`rr3_browser_links.py` embeds the 47 cave words and the 47 develified
words of that slice, so `check` knows both and `--restore` puts the
develified bytes back. Patch sites: `tables/lib-patch-sites.csv`
(`browser-rr3-v1`: `0x1cbbae8` 4 bytes, `0x158456c` 188 bytes). The cave
row in `tables/lib-code-caves.csv` has no `requires`.

## 4. Emulator check

`tools/tests/rr3_browser_links_test.py` runs the lib's own function from
0x1cbbaa0 with a fake browser and stubs for 0xcd8768, 0x10ab9c4,
0x14c7a7c and operator delete:

- `rr3://` links (short and long strings): parser, manager, dispatcher
  (with the manager, the two strings and 0), the long strings freed,
  close called once on the browser, return 0, sp and every callee-saved
  register as on entry;
- `https://`, `close://`, `externalbrowser://`, `""`, `rr3:/`, `rr3:x//`,
  `rr3//…`, `RR3://`, a long https URL: reach 0x1cbbaec with x8 =
  0x1fc6000 and the same registers as the develified lib; no stub called.

## 5. Open points

- **Thread.** `shouldOverrideUrlLoading` runs on Android's UI thread; the
  debug entry calls the dispatcher from the game thread. EA's own launch
  path (`setBackgroundLaunchURL`, also the UI thread) calls the invite
  manager directly, so a problem is unlikely, but only a test in game
  shows it.
- **Popup timing.** The invite popup is not shown while another popup is
  up; closing the browser first should let it show (#427 test 1: a kept
  invite showed as soon as the debug menu closed).
- The hook at `this+0x60` is asked before the patch; who sets it is not
  traced. If it refused `rr3://`, the patch would never see the link.
