# News poll: every step, every byte

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../news-poll.md](../news-poll.md). Tool:
`tools/rr3_news_poll.py` v1 (`news-poll@v1`); cave source
`tools/asm/rr3_news_poll.s`; test `tools/tests/rr3_news_poll_test.py`.
Issue #1109. Research:
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) sections 8.1
to 8.3. Lib: develified `libRealRacing3.so` (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`); every address below was checked
against it on 2026-11-26.

## Changed bytes

Words are little-endian in the file.

| Address | Develified | Patched |
|---|---|---|
| 0x14c43c4 | `883a40b9` `ldr w8, [x20, #0x38]` | `9d0ed397` `bl 0x987e38` |
| 0x987e38..0x987ec0 | 136 zero bytes (padding before `.text`) | the cave below (34 words) |

The cave is in `tables/lib-code-caves.csv`'s zero padding
0x9876c4..0x988000 (requires nothing, so `REQUIRES = []`), right after
cloud-sync's pause cave (0x987d94..0x987e38). 320 bytes stay free after
it (0x987ec0..0x988000). `tools/rr3_patch_sites.py` lists the hook and the
cave as `news-poll-v1`.

**Runtime byte (not written by the tool):** 0x1fc7b00, "browser seen
open". It is in the zero-filled tail of the last RW page: `.bss` ends at
0x1fc7a99, the page at 0x1fc8000, and the loader zero-fills the rest of
the page, so it is 0 at load. `tables/` doesn't track data bytes. Other
users of that tail: PhilouFox's gearbox 0x1fc7e00..0x1fc7f90
([gearbox-details.md](gearbox-details.md),
[analysis/philoufox-lib.md](../../analysis/philoufox-lib.md)). Don't
reuse 0x1fc7b00.

## The hook site

`MainMenuManager::Update` (0x14c4370, vtable slot 0x1edd090) runs every
front-end frame on the game thread, the OMP screen included:

```
0x14c4374  stp  x29, x30, [sp, #0x100]   ; x30 saved
0x14c4398  mov  x20, x0                  ; mgr
0x14c439c  mov  w19, w1                  ; dt
0x14c43ac  ldr  x21, [x20, #0x7fd8]      ; owner
0x14c43c0  bl   0x10bd9ec                ; (when [mgr+0x8068])
0x14c43c4  ldr  w8, [x20, #0x38]         ; <- bl 0x987e38
0x14c43c8  cmp  w8, #0x3
```

- x0..x18 are dead at 0x14c43c4: both paths after it (0x14c43d0 and
  0x14c47cc) write them before reading them.
- x21 is not written again before 0x14c492c `ldr x22, [x21, #0x1e8]`,
  which is the popup helper passed to the popup check 0x9e2104 at
  0x14c495c. So `[x21+0x1e8]` is the very helper whose latch matters.
  The spec sketch used 0x10ab9a8 (`game+0x478`), only inferred to be the
  same object; the cave uses x21 instead.

## The cave (0x987e38)

```
news_poll:  stp  x29, x30, [sp, #-16]!
            mov  x29, sp
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0x5d0] ; ldr x0, [x0]   ; Cloudcell core
            cbz  x0, out
            ldr  x8, [x0] ; ldr x8, [x8, #0x30] ; blr x8               ; WebBrowserManager
            cbz  x0, out
            ldrb w9, [x0, #0x101]                                     ; open?
            adrp x10, 0x1fc7000 ; add x10, x10, #0xb00 ; ldrb w11, [x10]
            cbz  w9, closed
            mov  w11, #1 ; strb w11, [x10] ; b out                    ; seen open
closed:     cbz  w11, out
            strb wzr, [x10]
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0xab8] ; ldr x0, [x0]   ; news manager
            cbz  x0, latch
            str  wzr, [x0, #0xd4]
            mov  w1, #1 ; bl 0x118c6ec                                ; RequestNews(news, 1)
latch:      cbz  x21, out
            ldr  x0, [x21, #0x1e8] ; cbz x0, out
            strb wzr, [x0, #0x20]                                     ; popup latch off
out:        ldp  x29, x30, [sp], #16
            ldr  w8, [x20, #0x38]                                     ; the replaced word
            ret
```

- **Browser:** core `[[GOT 0x1f6d5d0]]` vfunc +0x30 is how 0x1cbcb14 (open
  a URL in the game's browser) reaches `cc::WebBrowserManager` (0x1cbcb84).
  `+0x101` is set while opening (0x1cbabf8) and read by close 0x1cba39c.
- **RequestNews(news, 1) with `+0xd4` = 0** (0x118c78c..0x118c7d4): `d` =
  now − 0 is above both 61 and 900, so with force set it sends whether or
  not a request is in flight or the last reply had a body. EA's own
  "RRTV|Force sync" (0xa69f40) does `str wzr, [news, #0xd4]` then
  `RequestNews(news, 0)`, which would skip while a request is in flight.
  `RRTV_Enabled` < 1 and the Android TV check (0x12acf1c) still gate it.
- **Latch:** helper `+0x20`, cleared as EA's 0x9e38e0 (`strb wzr, [x0,
  #0x20]`, reached from debug item 134 at 0xa69f58). EA's item also calls
  0x118eb88 on the news manager first (probably clears the seen ids); the
  cave doesn't, so seen popups stay seen.
- A null core, browser, news manager, owner or helper skips that step;
  the replaced `ldr` always runs.

## Order of events

1. Browser opens (game thread): `+0x101` = 1; the next Update frame sets
   the byte at 0x1fc7b00.
2. Browser closes (`close://` or the close button, Android UI thread):
   `+0x101` = 0.
3. Next Update frame: byte cleared, 10748 sent, latch cleared.
4. Until the reply arrives, 0x9e2104 finds no unseen popup item; 0xaba788
   returns 0 and the latch stays 0.
5. The reply's reader (0x118c94c) stores the items; the next frame queues
   the first unseen popup item (0xaba788) and sets the latch again.

## Test

`tools/tests/rr3_news_poll_test.py` (unicorn) rebuilds the cave from the
asm (llvm-mc, ld.lld), checks the changed bytes, `check` / `patch` /
`--restore` and refuses foreign bytes. It runs frames from 0x14c43c4 to
0x14c43c8 with stubs for the core, the browser, RequestNews and the
helper: open; open then closed (one `RequestNews(news, 1)` with `+0xd4` =
0, latch cleared, once only); closed without open; null core, browser,
news, owner or helper; w8, sp and x19..x29 after every frame; develified
does nothing.

## iPhone

Tool: `ios/tools/rr3_ios_news_poll.py` v1.0 (`news-poll@v1`); cave source
`ios/tools/asm/rr3_ios_news_poll.s`; test
`ios/tools/tests/rr3_ios_news_poll_test.py`. Issue #1585. Executable:
RealRacing3 14.0.1 (i00 md5 `07616e0d167ff131019fb0cb305e37e5`); every
address below was read on 2026-12-09 in i09, where none of these bytes is
changed by our tools (`--restore` of every tool gives i00). Untested on an
iPhone.

### How each twin was found

| Android | iOS | How |
|---|---|---|
| `MainMenuManager::Update` 0x14c4370 | **0x1007bdadc** | the only code reference to "MainMenuManager" (0x1025d101f) is at 0x1007bde98, in this function (Android's 0xccd360("MainMenuManager", 0) check); same shape: `mov x20,x0 ; mov x19,x1`, owner `ldr x21,[x0,#0x7a58]`, `ldr w8,[x20,#0x38] ; cmp w8,#3` |
| hook 0x14c43c4 | **0x1007bdb88** | the same word, `883a40b9` `ldr w8, [x20, #0x38]` |
| owner `[mgr+0x7fd8]` in x21 | `[mgr+0x7a58]` in x21 | not written again before 0x1007bdf6c `ldr x22,[x21,#0x1e8]`, the helper passed to the popup check **0x1009e9cc0** (Android 0x9e2104) at 0x1007bdf98 |
| latch helper `+0x20`, cleared by 0x9e38e0 | helper `+0x20`, cleared by **0x1009eb26c** `strb wzr,[x0,#0x20]` | EA's debug reset item 0x1002bbc34: `bl 0x1005d5080` (Android 0x118eb88), then `[0x100074d28() + 0x1e8]` → 0x1009eb26c. 0x1009e9cc0 reads `+0x20` (0x1009e9fc8) and `+0x22` as Android |
| `RequestNews` 0x118c6ec | **0x1005d2d18** | the only `mov w2,#10748` in the executable (0x1005d2e90, with `mov w3,#5646`); the same rule on `+0xd0`, `+0xd1`, `+0xd4` (900 s, 60 s) and the "RRTV_Enabled" gate; no Android-TV byte |
| news manager `[[GOT 0x1f6dab8]]` | `[0x1031d1020]` | EA's "RRTV\|Force sync" 0x1002bbc20: `ldr x0,[0x1031d1020] ; str wzr,[x0,#0xd4] ; mov w1,#0 ; b 0x1005d2d18` (Android 0xa69f40) |
| core `[[GOT 0x1f6d5d0]]` | `[0x103287ff0]` | `cc::Cloudcell::Instance`, as `cloud-sync` and `cc::LaunchInternalBrowser` 0x10170a980 use it |
| core vfunc `+0x30` → `cc::WebBrowserManager` | the same | `cc::LaunchInternalBrowser` 0x10170a9d0..0x10170a9dc |
| browser open `+0x101` | **`+0xa9`** | set to 1 while opening at 0x101708a20 (when the browser id `+0xb4` is not 0), cleared by `cc::WebBrowserManager::Close` 0x101708434 at 0x101708468 (vtable `+0x50`, as Android) |
| close from `close://` (Android UI thread) | `close://` (0x10170a0ec) and the close button: `cc::WebBrowserManager::CloseClicked` 0x101709d80 → Close | on iOS the game thread is the app's main thread (ios-patch-details section 59.1), so close and Update run on the same thread |

The core and the news manager are plain globals on iOS, so the cave
loads each with one `ldr` (Android: the GOT slot, then the pointer): 32
words instead of 34.

### Changed bytes

| Address | i00 | Patched | Android |
|---|---|---|---|
| 0x1007bdb88 | `883a40b9` `ldr w8, [x20, #0x38]` | `de106e94` `bl 0x102341f00` | 0x14c43c4 |
| 0x102341f00..0x102341f80 | 128 zero bytes | the cave (32 words) | 0x987e38..0x987ec0 |

The cave is in this tool's slot 0x102341f00..0x102342000, in the zero gap
of `__TEXT` after `__objc_stubs` (`__const` starts at 0x102342000;
0x102341ec4..0x102341f00 stays free; `ios/tools/README.md`). Requires
nothing.

**Runtime byte (not written by the tool):** 0x10332fb00, "browser seen
open", in the zero-filled tail of `__DATA` (`__bss` ends 0x10332f6d0, the
segment 0x103330000; the file holds `__DATA` only up to 0x103250000), so
it is 0 at load. Other users of that tail: `graphics` 0x10332f700..0x10332f740.
Don't reuse 0x10332fb00.

**Hook site.** x0..x18 are dead at 0x1007bdb88: the path after it
(0x1007bdb8c `cmp w8,#3`, then 0x1007bdb94..) and the other one
(0x1007bde14..) write them before reading them. 0x1007bdb88 is not a
branch target (the `cbz` at 0x1007bdb78 lands on 0x1007bdb84, `add x24,
x20, #7, lsl #12`, which the cave doesn't touch).

### The cave (0x102341f00)

```
news_poll:  stp  x29, x30, [sp, #-16]!
            mov  x29, sp
            adrp x0, 0x103287000 ; ldr x0, [x0, #0xff0]               ; Cloudcell core
            cbz  x0, out
            ldr  x8, [x0] ; ldr x8, [x8, #0x30] ; blr x8               ; WebBrowserManager
            cbz  x0, out
            ldrb w9, [x0, #0xa9]                                      ; open?
            adrp x10, 0x10332f000 ; add x10, x10, #0xb00 ; ldrb w11, [x10]
            cbz  w9, closed
            mov  w11, #1 ; strb w11, [x10] ; b out                    ; seen open
closed:     cbz  w11, out
            strb wzr, [x10]
            adrp x0, 0x1031d1000 ; ldr x0, [x0, #0x20]                 ; news manager
            cbz  x0, latch
            str  wzr, [x0, #0xd4]
            mov  w1, #1 ; bl 0x1005d2d18                              ; RequestNews(news, 1)
latch:      cbz  x21, out
            ldr  x0, [x21, #0x1e8] ; cbz x0, out
            strb wzr, [x0, #0x20]                                     ; popup latch off
out:        ldp  x29, x30, [sp], #16
            ldr  w8, [x20, #0x38]                                     ; the replaced word
            ret
```

`RequestNews(news, 1)` with `+0xd4` = 0 (0x1005d2dbc..0x1005d2e04): `d` =
now − 0 is above 900, so it sends whether or not a request is in flight
(over 60 s) or the last reply had a body, as on Android.

### Test

`ios/tools/tests/rr3_ios_news_poll_test.py` (unicorn): round trip,
foreign bytes refused, hook → cave, the asm builds the embedded code, no
byte shared with any other iOS tool; frames from 0x1007bdb88 with fakes
for the core, the browser, the news manager, RequestNews and the owner:
i00 does nothing; open sets the byte; open then closed: one
`RequestNews(news, 1)` with `+0xd4` = 0, the latch cleared, once; closed
without open: nothing; null core, browser, news manager, owner or helper
skip what needs them; w8, sp and x19..x29 kept. Adding the tool to
`rr3_ios_build.TOOLS` changes the synthetic file every tool's
`default_sha256` pin hashes (its i00 word is planted), so the pins in the
`community`, `omp_leaguecard`, `prr_login`, `prr_tile` and `update_link`
tests were updated (their old values are what the file gives without this
tool).

### CC

CC's `--news-poll-build` is Android only (`news_poll_build()` gives iOS
the threshold 0; `member_news_poll()` needs a `bNN` label). An iPhone
build with `news-poll@v1` needs an iOS twin in CC (e.g.
`--news-poll-ios-build N`, as `--rr3-link-ios-build`) for the popup order,
the kept offer ids and the site's `"close": true`. Not done (#1585).

