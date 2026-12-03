# Update link (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../update-link.md](../update-link.md). Research:
[analysis/update-required.md](../../analysis/update-required.md) §3, §9.
Issue #783. Tool `tools/rr3_update_link.py` v1, code
`tools/asm/rr3_update_link.s`, check `tools/tests/rr3_update_link_test.py`.
develified lib only (md5 `0e8cc145…`, one APK for every GPU).

## 1. What the game does

Both update popups end in **0x12babbc**, the store redirect:
`[GOT 0x1f6d5d0]` vfunc 0x78 → `cc::AndroidAppPromptManager` vfunc 0x98
(0x1cede24) → Java `com.firemonkeys.cloudcellapi.AppPromptManager.OpenStorePage()`.
That method opens `market://details?id=<package>` in the Play Store app
(`amzn://` on Amazon). Nothing in it comes from the server.

| Caller | Popup | Code |
|---|---|---|
| 0x13c1568 (Update Now functor) | "NEW UPDATE AVAILABLE" (10715) | `ldr x8,[x0,#8]; ldr w9,[x0,#0x10]; str w9,[x8,#0xfc8]; b 0x12babbc` |
| 0x13c100c (OK functor), at 0x13c117c | "Update Required" (10790) | `bl 0x12babbc` (only when the store name matches, then frees a string and returns) |

## 2. Changed bytes (v1)

| Address | Develified | v1 |
|---|---|---|
| 0x13c1574 | `0x17FBE592` `b 0x12babbc` | `0x17F0AFC3` `b 0xfed480` |
| 0x13c117c | `0x97FBE690` `bl 0x12babbc` | `0x97F0B0C1` `bl 0xfed480` |
| 0xfed480..0xfed4cc | 19 words of the dead benchmark filler | `update_link` + URL (below) |

The cave is the free end of the dead benchmark table filler
0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`, requires nothing), after
#639's 0xfed080..0xfed480. `rr3_patch_sites.py check`: no overlaps.

## 3. `update_link` (0xfed480)

```
fed480  stp  x29, x30, [sp, #-0x30]!
fed484  mov  x29, sp
fed488  adr  x9, url                  ; 0xfed4ac
fed48c  mov  x8, #0x31                ; libc++ long string: cap 48 | 1
fed490  mov  x10, #0x1f               ; size 31
fed494  stp  x8, x10, [sp, #0x10]
fed498  str  x9, [sp, #0x20]          ; data = url
fed49c  add  x0, sp, #0x10
fed4a0  bl   0x1cbc61c                ; open in the phone's browser (copies the string)
fed4a4  ldp  x29, x30, [sp], #0x30
fed4a8  ret
fed4ac  "https://site.example.org/update\0"
```

0x1cbc61c is the call `rr3_community.py` uses for the Community links
(same string layout). Only x0 and x8..x10 are used. x19..x29 and sp come
back unchanged, so:
- from 0x13c1574 (`b`) it returns to whoever called the Update Now
  functor, as 0x12babbc did;
- from 0x13c117c (`bl`) it returns to 0x13c1180, and the OK functor
  goes on as before.

No connection check: offline, the browser shows its own error.

## 4. Test

`python3 tools/tests/rr3_update_link_test.py`. It covers:
- the cave words against the `.s` file (when llvm-mc and ld.lld are
  installed);
- only the sites and the cave change;
- `contents()` and `check`;
- in the emulator, develified and patched, for both entries: develified
  reaches 0x12babbc; patched calls 0x1cbc61c with a string that reads
  back as the URL, and returns with sp and x19..x29 unchanged (Update Now
  also stores the callout number at character+0xfc8);
- gzipped output, refusal of unexpected bytes, and `--restore` byte for
  byte.

## 5. Not known yet

- That 0x1cbc61c opens the browser from these popups' callbacks. It does
  from the Community screen; same thread expected.
- Whether the popup stays open or closes after Update Now. The game
  closes it itself; unchanged.
