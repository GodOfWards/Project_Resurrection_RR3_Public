# OMP league card: the lib patch, every changed byte

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

`tools/rr3_omp_leaguecard.py` **v8** (`omp-leaguecard@v8`; v1 to v7
with `--version`; v8 needs `rr3_prr_login.py` v5), issue #961 stage 2, part 2 of 3. Use with the data of
`rr3_omp_leaguecard_data.py` v2. Summary of the feature: `docs/omp-league-card.md`
(PR #975, the game data). Research:
[analysis/omp-card-leagues.md](../../analysis/omp-card-leagues.md).
Develified lib md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`.

Needs:
- the game data from `tools/rr3_omp_leaguecard_data.py`: the layout
  `online_multiplayer/PRR_OMPLeagueCard` and EA's 2018 OMP atlas. **Without
  the layout, v2 shows today's card** (below). **v1 crashes** at the main
  menu (b59-alpha, Tom's A15, 2026-11-19: SIGSEGV in 0xa9c290, fault addr
  0x242). Without the atlas only, the rows show without the 2018 art:
  `ImageResManager` 0x10f98a4 logs "Failed to load image from atlas" and
  returns null, which `GuiImage` skips (static; the draw with a null sprite
  was not traced);
- `omp-league@v1` (`tools/rr3_omp_league.py`), whose Race Now cave plays
  the league a tapped row stores in `omp+0x1a8`.

Server half (part 3): `rr3_cc_server.py` v6.36 sends each league's cars in
10536 fields 4-6 (lib order: 4 = A), its players in 34-36 and the locks in
field 41 (bit n-1 for our league n: bit 0 = C), and takes the tapped
league from MemberStatus 10548 (u32 `mp+0x120`, u32 flag 0 from Race Now
0x14ca204), for builds at or above `--omp-card-build`. Summary:
[omp-league-card.md](../omp-league-card.md) "The server".

## Patch

```sh
python3 tools/rr3_omp_leaguecard.py patch IN OUT      # v1
python3 tools/rr3_omp_leaguecard.py check LIB
python3 tools/rr3_omp_leaguecard.py patch IN OUT --restore
python3 tools/tests/rr3_omp_leaguecard_test.py        # needs unicorn
```

## Sites

| Address | Develified | v1 | What |
|---|---|---|---|
| 0xa9aeb4 | `f0ffce61` `adrp x1, 0x469000` | `f0002a81` `adrp x1, 0xfed000` | the card's layout name (card setup 0xa9ae7c, loader 0x106966c) … |
| 0xa9aeb8 | `91244821` `add x1, x1, #0x912` | `91340021` `add x1, x1, #0xd00` | … = `online_multiplayer/PRR_OMPLeagueCard.xml` at 0xfedd00 (was `online_multiplayer/OnlineMultiplayerLandingCardActive.xml`, 0x469912) |
| 0xa9cac8 | `94136091` `bl 0xf74d0c` | `94154369` `bl 0xfed86c` | in the card's draw 0xa9c7b0 (no early exit; every redraw); `fill` returns 0xf74d0c(omp, 1) as before (v2: the player's league) |
| 0xa9b5c4 | `540013c1` `b.ne 0xa9b83c` | `1415499e` `b 0xfedc3c` | the card's tap handler 0xa9b4dc after its last id compare (`b.ne` can't reach the cave); `tap` returns to 0xa9b5c8 on "equal" (today's invite button) |
| 0xfed86c..0xfede68 | dead benchmark table filler (1532 bytes) | `fill`, `tap`, helpers, strings | `tools/asm/rr3_omp_leaguecard.s` |

Cave: the free end of 0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`,
requires nothing), after `omp-league@v1` (0xfed84c..0xfed86c), 4 bytes to
spare. `rr3_patch_sites.py check`: no overlaps.

### v2: the same, plus

| Address | Develified | v2 | What |
|---|---|---|---|
| 0xa9aec4 | `941739ea` `bl 0x106966c` | `94154a40` `bl 0xfed7c4` | the layout load (x0 = `card+0x270`, x1 = our name, x2 = x20) goes through `load_card` |
| 0xa9c2c0 | `52800021` `mov w1, #1` | `f9421000` `ldr x0, [x0, #0x420]` | today's card's car list 0xf746ec in its fill 0xa9c290 (x0 = card, kept in x20) … |
| 0xa9c2c8 | `f9421000` `ldr x0, [x0, #0x420]` | `941541f8` `bl 0xfecaa8` | … takes x0 = omp and w1 = `league(omp)` instead of league 1 |
| 0xfedb38 (in the main cave) | (v1: `52800021` `mov w1, #1`) | `97fffbdc` `bl 0xfecaa8` | `fill_done`: the returned count is the player's league's |
| 0xfed7c4..0xfed7f8 | dead benchmark filler (52 bytes) | `load_card` | `tools/asm/rr3_omp_leaguecard_load.s` |
| 0xfecaa8..0xfecac0 | dead benchmark filler (24 bytes) | `league` | same file |

Both new routines sit in free gaps of the same benchmark cave (requires
nothing): 0xfed7c4 after `rr3_no_gplay.py update` (8 bytes left), 0xfecaa8
after `rr3_offline.py offline` (4 bytes left).

### v3: the same as v2, plus

| Address | Develified | v3 | What |
|---|---|---|---|
| 0xa9b574 | `54001641` `b.ne 0xa9b83c` | `141548a1` `b 0xfed7f8` | the tap handler's low branch goes through `tap_low` |
| 0xfed7f8..0xfed800 | dead benchmark filler (8 bytes) | `tap_low`: `b.ne 0xfedc44` (`tap_names`); `b 0xa9b578` | `tools/asm/rr3_omp_leaguecard_load.s` |

**Why (b60-alpha, Tom's A32, 2026-11-20):** on v2 no row or footer
button reacted. The handler compares the tapped id (`+0x34`) in a tree:
- **above 0x5b304ff5:** the ids are compared with today's LEADERBOARD
  tab, MAIN_BTN and the invite button, and the rest end at 0xa9b5c4, v1's
  hook into `tap`;
- **at or below:** they are compared with 0x5282c80f, 0x5b2c91d8 and
  today's ONLINE EVENT tab 0x5b304fec, and the rest end at 0xa9b574
  `b.ne 0xa9b83c`.

EA's 2018 buttons are all 0x5293…, so they ended at 0xa9b574 and never
reached `tap`. The v1/v2 test started at the last compare (0xa9b5b8) with
the id in a register, so it missed the tree. The v3 test starts at
0xa9b534 with EA's real ids.

`tap_low` runs with the state `tap` has at 0xa9b5c4 (x0 = the tapped
component, x19 = the card): equal → today's tab 0xa9b578, as develified;
else → `tap_names`, `tap`'s name checks. The main cave's bytes are the
same as v2 (`tap_names` is only a new label).

### v4: the same as v3, plus "FINISH X MORE RACES"

| Address | v3 | v4 | What |
|---|---|---|---|
| 0xfeda08 (main cave, `fill`) | `9401fdfd` `bl SHOW` | `94058f67` `bl 0x11517a4` | the call that shows or hides `LEAGUE_UNLOCK_FRAME_n` (rows 2, 3) goes through `unlock` |
| 0x11517a4..0x1151914 | develified (dead SIMD routine) | `unlock` + 4 strings (368 bytes) | `tools/asm/rr3_omp_leaguecard_unlock.s` |

**New cave 0x11517a4..0x1152138** (2452 bytes, requires nothing;
`tables/lib-code-caves.csv`). It's an unreferenced straight-line SIMD
routine that converts floats to bytes. Found by scanning every FDE of
320+ bytes for branch/`adr`/`adrp+add` targets, relocations and symbols
in its range: 11 candidates, this the largest. For this one, every
4-aligned 8-byte value in the file and every `ldr` literal were also
checked: none point in, and no `adrp` of its pages. 2084 bytes are left
for later patches.

`unlock` runs in `fill`'s state (`w22` = row n, `x20` = omp, `x21` =
root, `x29` = fill's frame, which it never moves). It uses only x0-x15
and its own 0x120-byte stack frame:
1. `SHOW(frame, locked)`, as before.
2. Locked: count = byte n−1 of `omp+0x80` (10536 field 41). CC v6.46
   sends the races left there: byte 1 = B, byte 2 = A. Bits 0-2 stay the
   lock bits, and v1-v3 only test those.
3. key: `GAMETEXT_OMP_LEAGUE_LOCKED` for 0 (an older CC, or a forced
   member), `GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE_SINGLE` for 1,
   else `GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE`.
4. text = 0x10aa8c8(key): the game's text lookup (1,869 callers), which
   returns the value in the player's language, or the key itself if it is
   missing. English: "FINISH [nCount] MORE RACES IN [sLeague] LEAGUE" /
   "FINISH 1 MORE RACE IN [sLeague] LEAGUE" / "LEAGUE LOCKED".
5. The text is copied to a 256-byte buffer on `unlock`'s stack, at most
   240 bytes:
   - `[n…]` becomes the count (`putu`);
   - any other `[…]` becomes the previous league's letter: row 2 (B) →
     C, row 3 (A) → B, as EA's text "FINISH X MORE RACES IN C LEAGUE";
   - an unclosed `[` ends the text.
6. `LEAGUE_UNLOCK_TEXT_n` = the text: `mkname` + `find` + `settext`, the
   main cave's helpers at 0xfedb90 / 0xfedb58 / 0xfedbbc (and `putu`
   0xfedbf8). The test checks that they haven't moved.

The data's `LEAGUE_UNLOCK_TEXT_n` keeps `GAMETEXT_OMP_LEAGUE_LOCKED`, so
v1-v3, or v4 before a sync, still show "LEAGUE LOCKED".

**Unlock rule vs. text:** CC opens B at 10 finished OMP races and A at
20, counted in any league. The A row's text says "IN B LEAGUE", as EA's
did, but races in C count too.

### v5: the same as v4, with the car names fixed

| Address | v4 | v5 | What |
|---|---|---|---|
| 0xfed924 (main cave, `fill`) | `97f1e4bb` `bl 0xc66c10` | `94058ffc` `bl 0x1151914` | the car-name call goes through `carname_text` |
| 0x1151914..0x1151938 | develified (same cave as v4, right after `unlock`) | `carname_text`, 9 words | `tools/asm/rr3_omp_leaguecard_unlock.s`, section `.prr_carname` |

**Bug (b61-stable, Tom's phone, 2026-11-24):** each row showed
`,FORD MUSTANG GT (2023)` with a leading comma, and a `1` on the next name
lines. The week before it was `"FORD SHELBY GT500`.
- **Cause:** 0xc66c10(car, 5, 1) returns a **pointer to the car's libc++
  `std::string`** (car+0x2c0, or +0x2a8 when w2 = 0), not to its
  characters. Its mode table: byte table 0x4c418b, mode 5 → 0xc66d6c.
  Today's card copies it with the `std::string` copy constructor
  (0xa9c548..0xa9c554). v1-v4 passed the pointer to `settext` as the text.
- **What the label printed:** for a short string (up to 22 characters)
  byte 0 is size × 2, so 22 characters → `,` and 17 → `"`, followed by the
  name. For a long string byte 0 is the low byte of capacity | 1 (`1`),
  followed by zero bytes.
- **Why the test missed it:** its name hook returned plain text.

`carname_text` calls 0xc66c10, then returns `x0 + 1` when bit 0 of byte 0
is clear (short), else `[x0 + 0x10]` (long). It uses x8-x10 and 16 bytes
of stack. The test's hook now answers like the game, with a short or a
long `std::string`, and checks that v4 shows the bug.

### v6: the same as v5, with league titles and tracks instead of cars

Tom, 2026-11-24 (option A): each row shows its league's title (such as
"NASCAR 2023"), then its three tracks. The server half is CC v6.48 (for
builds at or above `--omp-card-tracks-build`). Research:
[analysis/omp-card-leagues.md](../../analysis/omp-card-leagues.md),
"Track names per league on the card".

| Address | v5 | v6 | What |
|---|---|---|---|
| 0xf7f650 | `b40002c8` `cbz x8, 0xf7f6a8` | `14000016` `b 0xf7f6a8` | the sponsorship call never takes field 18 |
| 0xfed8e8 (main cave, `fill`) | `9343ff39` `asr x25, x25, #3` | `d2800099` `mov x25, #4` | labels 1-4 shown, 5-6 hidden |
| 0xfed914..0xfed924 (`fill`) | `sub x8, x26, #1`; `ldr x0, [x24, x8, lsl #3]`; `mov w1, #5`; `mov w2, #1`; `bl 0x1151914` | `aa1403e0 2a1603e1 2a1a03e2 910303a3 94059005`: `mov x0, x20`; `mov w1, w22`; `mov w2, w26`; `add x3, x29, #0xc0`; `bl 0x1151938` | each label's text comes from `rowtext(omp, n, m, buffer)` |
| 0x1151938..0x1151a50 | develified (same cave, after `carname_text`) | `rowtext`, 280 bytes | `tools/asm/rr3_omp_leaguecard_unlock.s`, section `.prr_rowtext` |

The main cave is assembled from `tools/asm/rr3_omp_leaguecard.s` with
`--defsym=V6=1`; v2-v5 build without it.

**`rowtext`** (x0 = the OMP object, w1 = row n: 1, 2, 3 = C, B, A; w2 =
label m; x3 = fill's 56-byte text buffer at x29+0xc0; returns the text):
- **m = 1, the title:** part n−1 of 10536 field 18 (`omp+0x128`, a
  libc++ `std::string`, short or long), split at `|`, at most 47
  characters, copied to the buffer. Fewer parts or an empty field: "".
- **m = 2..4, the tracks:** the id is the byte at `omp + offs`. C row:
  0x83 / 0x87 / 0x8b (byte 3 of fields 41 / 42 / 43). B row: 0x88..0x8a
  (field 43 bytes 0-2). A row: 0x84..0x86 (field 42 bytes 0-2). Id 0 gives
  "". Otherwise the track-strip chain is used (0xa9bd0c):
  - track = 0x1422da4(`[[GOT 0x1f6d648]]`, id); NULL gives "";
  - key = the `std::string` at track+0x378;
  - text = 0x10aa8c8(key), the name in the player's language.
- It uses x0-x15 and 16 bytes of stack, and never x29 or x19-x28.

The row's own bytes are read, not fields 20-31. The card's tap writes
`omp+0x1a8`, so after a tap the lib can't tell which league fields 20-31
belong to.

**The sponsorship site:** 0xf7f60c (on the OMP object) copies field 18.
- When the copy isn't empty, it is handed to 0x13dad9c / 0x13dbb74 at race
  start as a sponsorship name (`./sponsorship/`).
- When it is empty, the path at 0xf7f6a8 picks the default sponsorship
  (0xc7387c, 0xc772ec, 0x13db3e8) and frees the copy (0xf7f70c → 0xf7f67c).
- CC has always sent "", so every race took the 0xf7f6a8 path. v6 jumps
  there for every value, so a race start behaves as before while field 18
  carries the titles.

### v7: the same as v6, plus the ROOMS tab

Issue #1109, C-tab, site-page variant (Tom, 2026-11-25/26, for b62).
Research: [analysis/custom-rooms.md](../../analysis/custom-rooms.md) §6.
Needs data v10 (`online_multiplayer/PRR_OMPTopBar`) for the tab; without
it the phone shows today's two tabs.

| Address | v6 | v7 | What |
|---|---|---|---|
| 0xa9a5c4 | `94173c2a` `bl 0x106966c` (develified) | `941add23` `bl 0x1151a50` | the card constructor 0xa9a560's tab-bar load goes through `load_tab` |
| 0xa9b5c4 | `1415499e` `b 0xfedc3c` (`tap`) | `141ad932` `b 0x1151a8c` | the tap handler's last id compare goes to `rooms_tap` |
| 0x1151a50..0x1151b30 | develified | `load_tab`, `rooms_tap`, `open_rooms`, the layout name, the title (224 bytes) | `tools/asm/rr3_omp_leaguecard_rooms.s` |
| 0x1151b30..0x1151bb0 | develified | the URL, zero-padded (128 bytes) | `--rooms-url`, default `https://site.example.org/rooms` |

Cave: the free end of this tool's v4 cave 0x11517a4..0x1152138 (an
unreferenced SIMD routine, `tables/lib-code-caves.csv`, requires nothing),
right after `rowtext`. 0x1151bb0..0x1151cf0 stays free.
`rr3_patch_sites.py check`: no overlaps.

**`load_tab`** (from 0xa9a5c4). There x0 = x19 = the card (the layout
loads into the card itself), x1 = EA's name 0x40d5f1
(`online_multiplayer/OnlineMultiplayerTopBarButton.xml`, set at
0xa9a5a4 / 0xa9a5b4), x2 = the third argument (csel at 0xa9a5b0).
1. Keep x2 on its stack; load `online_multiplayer/PRR_OMPTopBar.xml` into
   x19.
2. If the card has children (`[x19+0x138] != [x19+0x140]`, as `load_card`
   tests a component), return: w0 is that load's result.
3. Otherwise (the file isn't on the phone) load EA's file into x19 with the
   same x2, and return its w0.

The caller tests w0 bit 0 (0xa9a5c8) and only then finds `CONTENT_FRAME`
(0x5b27367e), as develified. x19 and x20 are callee-saved by the loader.

**`rooms_tap`** (from 0xa9b5c4; flags of `cmp w8, w9` with today's invite
id 0x5c527279; w8 = the tapped id; x0 = the tapped component; x19 = the
card). `tap`'s `b.ne` (±1 MB) can't reach this cave, so the site jumps
here and `rooms_tap` does `tap`'s work first:

| Tapped | Goes to |
|---|---|
| today's invite button (flags "equal") | 0xa9b5c8, as develified |
| `PRR_ROOMS_BTN` (1700000030 = 0x6553f11e) | `bl open_rooms`, then 0xa9b83c (the handler's exit: stack guard with x21, epilogue) |
| anything else | `tap_names` (0xfedc44): EA's 2018 buttons by name, as v3-v6; x0 unchanged |

The id is above 0x5b304ff5, so it takes the handler's upper branch: not
today's LEADERBOARD tab (0x5b304ff6) or Race Now (0x5b31be2e), not the
invite id, then here. `omp+0x1a8` and the card's tab state (`+0x260`)
are not touched: the screen stays on its tab.

**`open_rooms`**, the one routine that opens the page (so a logged-in
opener such as `prr-login`'s can replace it later, an open question in
#1109):
- a 0x40-byte frame: x29 / x30 at +0x30;
- size = `strlen(url)` (0x1e17bf0);
- two libc++ long `std::string`s on its stack: the URL (`0x81`, size,
  the slot) at sp, the title "ROOMS" (`0x11`, 5, the text) at sp+0x18;
- `0x1cbcb14(&url, &title)`, the in-game browser
  ([prr-login-details.md](prr-login-details.md) §1: the debug menu's PRR
  Website). It copies both strings, which are never freed (not on the
  heap), as `prr-login`'s.

`--rooms-url` takes `http://` or `https://`, a host, printable ASCII
without spaces, 1 to 127 characters (`tools/rr3_url_slot.check_url` since
#1372; before, `https:///rooms` and `https://u@:8443/rooms` passed; the
default URL's bytes are unchanged). `check` recognises v7 with any such URL in
the slot and prints it; `contents()` is `omp-leaguecard@v7` whatever the
URL.

### v8: the same as v7, and the ROOMS tab logs in

Issue #1109 (Tom, 2026-11-26, for b62). Research:
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) §8.4. Needs
`rr3_prr_login.py` v5 in the same lib (`REQUIRES`; `patch` refuses v8 on
a lib without it, so patch `rr3_prr_login.py` first).

| Address | v7 | v8 | What |
|---|---|---|---|
| 0x1151aa4 | `03000094` `bl 0x1151ab0` (`open_rooms`) | `43000094` `bl 0x1151bb0` | `rooms_tap` calls `open_rooms_login` |
| 0x1151bb0..0x1151bf4 | develified | `open_rooms_login` (17 words) | `tools/asm/rr3_omp_leaguecard_rooms_login.s` |

The rest of v7 (code, URL slot) is unchanged. 0x1151bf4..0x1151cf0 stays
free (gearbox's cave starts at 0x1151cf0). `rr3_patch_sites.py` lists
`omp-leaguecard-v8`, patched on top of `prr-login-v5`.

**`open_rooms_login`** (from `rooms_tap`, x19 = the card):
1. `bl 0x1583c88`: prr-login@v5's `login_rooms`, the login URL with
   `&next=rooms` in the in-game browser
   ([prr-login-details.md](prr-login-details.md) §2e). It opens nothing
   without a member id yet or without `prr_secret.dat`.
2. The browser: core `[[GOT 0x1f6d5d0]]` vfunc +0x30, `cc::WebBrowserManager`,
   as 0x1cbcb14 reaches it. If it and its `+0x101` (open, set by
   0x1cbabf8 while opening, on this thread) are set, return.
3. Otherwise (null core or browser, `+0x101` = 0): tail-call v7's
   `open_rooms` (0x1151ab0), the public page in the URL slot
   (`--rooms-url`).

Only x29/x30 are saved; every callee keeps x19..x28, so `rooms_tap`
leaves by 0xa9b83c as in v7. A tap on ROOMS with `news-poll@v1` in the
lib also arms that tool's poll: closing the browser then asks CC for the
room popup ([news-poll.md](../news-poll.md)).

### v9: the same as v8, plus the ROOMS panel

Issue #1109 D1 (Tom, 2026-11-27). Research and spec:
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) §9. Needs
`rr3_prr_login.py` v5, as v8 (`REQUIRES`). Code:
`tools/asm/rr3_omp_leaguecard_rooms_panel.s`, 1,252 bytes at 0xfedf4c, in a
new cave **0xfedf4c..0xfeeb98** (3,148 bytes, `tables/lib-code-caves.csv`,
requires nothing): the unreferenced function right after the 0xfec9c4
cave, another benchmark-table filler. The patch session scanned it again
before using it: no branch, call, `adr`, `adrp`+`add`/`ldr`,
literal load, relocation, dynamic symbol or 8-byte data value from
outside points into it (the same scan finds 0xf78bcc's one caller, and
nothing for the 0xfec9c4 and 0x11517a4 caves).

| Address | v8 | v9 | What |
|---|---|---|---|
| 0xa99d94 | `00888052` `mov w0, #0x440` | `008a8052` `mov w0, #0x450` | the details card's only `new` |
| 0xa99d98 | `6af74d94` `bl new` | `6d501594` `bl 0xfedf4c` | `new0`: `new`, then `stp xzr, xzr` at +0x440 |
| 0xa9aefc | `603a41f9` `ldr x0, [x19, #0x270]` | `1b4c1594` `bl 0xfedf68` | `rooms_setup` (ends with the moved `ldr`) |
| 0xa9b748 | `e00313aa` `mov x0, x19` | `384a1594` `bl 0xfee028` | `rooms_off_lb` (then the moved `mov`) |
| 0xa9b78c | `2c000014` `b 0xa9b83c` | `2d4a1514` `b 0xfee040` | `rooms_off_ev` (then 0xa9b83c) |
| 0xa9cac8 | `69431594` `bl fill` | `83451594` `bl 0xfee0d4` | `fill_rooms`: `fill`, then `rooms_fill`, w0 kept |
| 0x1151aa4 | `43000094` `bl open_rooms_login` | `6971fa97` `bl 0xfee048` | `rooms_tap` calls `rooms_show` |
| 0x1151aac | `6670fa17` `b 0xfedc44` | `fc71fa17` `b 0xfee29c` | `rooms_tap`'s last word goes to `join_tap` |
| 0xfedf4c..0xfee430 | develified | the code | `new0`, `rooms_setup`, `rooms_off`, `rooms_off_lb`, `rooms_off_ev`, `rooms_show`, `fill_rooms`, `rooms_fill`, `part`, `join_tap`, names |

`rr3_patch_sites.py` lists `omp-leaguecard-v9`, patched on top of
`prr-login-v5`. The rest of v8 is unchanged.

**The card object.** OnlineMultiplayerCard_Details (ctor 0xa9ab34, its
only caller 0xa99da4) is 0x440 bytes and every field is used. v9 asks
`new` for 0x450 and zeroes +0x440 (the panel) and +0x448 (the ROOMS tab
button) in `new0`, because the constructor skips setup without the top
bar or CONTENT_FRAME (0xa9adbc / 0xa9adf0) while the fill hook still runs.
`operator delete` takes no size, so the larger object is freed as before.

**`rooms_setup`** (0xa9aefc, card setup, right after EA adds its two
panels to CONTENT_FRAME; x19 = card, x20 = card + 0x240):
1. `p = new(0x240)`, `0x10ba7ec(p, [GOT 0x1f6dd38])`: a component, as EA
   makes its panels (0xa9ae7c..0xa9aeac).
2. `0x106966c(p, "online_multiplayer/PRR_OMPRooms.xml", card + 0x240)`:
   the layout, with the card's listener, so its buttons tap into the
   card's handler 0xa9b4dc.
3. `0x10ba764([card+0x268], p, -1)` (added to CONTENT_FRAME, so the card
   owns and frees it) and SHOW(p, 0) (hidden).
4. If p has children (`+0x138` ≠ `+0x140`, the file is on the phone):
   `+0x440` = p and `+0x448` = `card->vtable[+0x28](card, 1700000030, 0,
   0)`, the find by id EA uses for MAIN_BTN (PRR_ROOMS_BTN in the top bar).
   Else both stay 0 and the ROOMS tab opens the site.
5. The moved `ldr x0, [x19, #0x270]`. x21 is saved and restored.

**`rooms_show`** (ROOMS tap, from `rooms_tap`, x19 = card): `+0x440` = 0
→ `b open_rooms_login` (v8, which returns to `rooms_tap`). Else: state
`+0x260` = 3; SHOW `+0x270` 0, `+0x278` 0, `+0x440` 1; SetEnabled
(0x10bd978, not null-safe, so each is checked) `+0x298` 1, `+0x2a0` 1,
`+0x448` 0 (the selected tab is the disabled one, as EA does for its two);
`SyncData([card+0x420], 1)` (0xf753d4, as `omp-league@v3`) when the
schedule exists; then `rooms_fill` with the list the phone has. The
forced sync's reply runs the card's "schedule synced" listener 0xa9afdc,
which redraws through 0xa9c7b0 → 0xa9cac8, so the rows refresh when it
lands (§9.2).

**`rooms_off_lb` / `rooms_off_ev`** (the LEADERBOARD and ONLINE EVENT
branches, after EA's own show and enable calls, also from state 3): SHOW
`+0x440` 0 (null-safe) and, when `+0x448` is set, SetEnabled it 1. Then the
moved `mov x0, x19` (into `bl 0xa9b868`) or `b 0xa9b83c`.

**`rooms_fill`** (every redraw, after `fill`): `+0x440` = 0 → nothing.
Else a 0x100 frame like `fill`'s, so v1's helpers work: `find` (0xfedb58,
root x21 = the panel), `mkname` (0xfedb90), `settext` (0xfedbbc). For row
n = 1..5, room k = n − 1: name = part 3+4k; SHOW `ROOM_ROW_n` (name ≠ "");
then `ROOM_NAME_n`, `ROOM_INFO_n` (part 4+4k) and `ROOM_PLAYERS_n` (part
5+4k). Finally SHOW `ROOMS_EMPTY` when no row was shown.

**`part(omp, i, buf, size)`**: part i of 10536 field 18 (omp+0x128, a
libc++ std::string, short or long, read as `rowtext` does), up to the next
`|` or the end, at most size − 1 characters, NUL-terminated; returns its
length; 0 without a schedule or such a part. x8-x15 only.

**`join_tap`** (ids above 0x5b304ff5 that aren't ROOMS, w8 = the id,
x0 = the tapped button):
- 1700000101..105 = JOIN on row 1..5 (k = id − 1700000101). A 0x160
  frame: the link (part 6+4k) in 128 bytes (at most 127 characters,
  0xf78c4c's `strncpy` limit); an empty link → nothing. The text in 128
  bytes: the name (part 3+4k, at most 55), then ` - ` and the start
  time, which is what follows the last ` - ` in the row's info (part
  4+4k): "Saturday Night Race - in 25 min", "Open Room - when full". No
  ` - ` in info: the name alone; no name: `" "`. Then `0xf78bcc(text,
  link)`.
- 1700000106 = OPEN SITE: `open_rooms_login`.
- Then the handler's exit 0xa9b83c (x20 saved and restored; x19 and x21,
  the stack guard, untouched).
- Any other id → `b 0xfedc44` (`tap_names`) with x0 unchanged, as v8.

**The popup (0xf78bcc).** It reads the OMP schedule itself (`[[GOT
0x1f6dac0]]`) and goes 0xf78c4c → 0xf790ac (the invite checks of §9.3)
→ with a non-empty text, 0x150e920: title `GAMETEXT_ONLINE_MULTIPLAYER_CAPS`,
our text as the message, `GAMETEXT_ACCEPT`; ACCEPT runs Confirm 0xf79e38
(join → car select → lobby). The message is set from the C string
(0x106a88c) with no length cap, and EA's own messages in this popup run to
183 characters (`GAMETEXT_PROMPT_ERASE_CONFIRMATION`), so the name (at
most 55) plus ` - ` and the start (at most about 20) fits: **the popup
text is the name and the start time.** `omp-league@v3`'s hook 0xf790e8
(a forced 10536 when an invite opens) still runs.

## `load_card` (0xfed7c4), v2
Why: the loader 0x106966c doesn't crash on a missing file. It logs
`Asset::LoadFile unable to load file: 'gui/processed/online_multiplayer/PRR_OMPLeagueCard.gui'`
(and the `_480x320` name), returns, and leaves the card's layout component
empty. The card setup then runs the game's own fill 0xa9c290, which looks
up one of today's elements, gets null (the `__dynamic_cast` at 0xa9c40c)
and reads `[null + 0x240 + 2]` at 0xa9c4ec: fault address 0x242, v1's
crash.

`load_card` calls the loader with our name. Then it reads the component's
children vector (`+0x138` begin, `+0x140` end, as 0x10696d4 does after a
load). If it is empty, it tail-calls the loader again with today's
`online_multiplayer/OnlineMultiplayerLandingCardActive.xml` (0x469912), the
same component and `x2` = x20. It uses the card setup's x19 (card) and x20
(the load argument), both callee-saved. The setup ignores the result.

So a phone without our layout shows **today's card, as develified**:
- `fill` finds no `LEAGUE_LEFT_RECT_1` and only returns the count;
- `tap` only acts on our button names (today's tab ids are compared
  before 0xa9b5c4);
- Race Now still plays field 32 (`omp-league@v1`).

## `league` (0xfecaa8), v2
`x0` = omp → `w1` = `omp+0x1a8` (10536 field 32) when 1..3, else 1.
Uses w1 and w9 only. Develified's card reads league 1 (A) for its car
list and its CURRENTLY RACING. CC v6.36 sends card builds a different
group in each field and per-league counts, so after a fallback today's
card would show A's cars and A's count to a C player. With `league` it
shows the player's own. A value of 0 (before a sync, or CC older than
v6.35) gives 1, as develified.

## `fill` (0xfed86c), on every redraw
Entry: `x0` = omp, `w1` = 1, `x19` = card. The layout root is
`[card+0x270]`. Elements are found by name with `root->vtable[+0x30](root,
name, 0, 0)` (the lookup 6.3 called `InternalGetGuiComponent_Slow`).

1. **No `LEAGUE_LEFT_RECT_1` in the layout** (today's card, or no data):
   nothing else runs.
2. **Synced** = `omp+0x1cc == 4` (the schedule state the game checks).
3. **For row n = 1, 2, 3 (C, B, A), the lib's league L = 4 − n:**
   - **Car names:** cars = `vector<Car*>` at `omp+0xb8 + (L−1)·0x18`
     (10536 field 4/5/6), only while synced.
     - `LEAGUE_CAR_NAME_n_m` (m = 1..6) = `0xc66c10(car, 5, 1)` (the call
       today's card uses for its names), set with 0x106a368 and shown with
       0x106d1fc;
     - labels past the list's end are hidden.
   - **Counter:** c = `0xf74d0c(omp, L)` (10536 fields 34-36), clamped
     to 0..9999. `LEAGUE_RACING_COUNT_n_1..4` =
     `online_multiplayer/spinner_<digit>.png` (`GuiImage::SetSpriteImage`
     0x10cfd8c), thousands first.
   - **Lock** = bit n−1 of `omp+0x80` (10536 field 41; only while synced;
     no reader in develified):
     - `LEAGUE_UNLOCK_FRAME_n` (rows 2, 3) is shown when locked, hidden
       otherwise;
     - `LEAGUE_LEFT_RECT_n` and `LEAGUE_RIGHT_RECT_n` get
       `online_multiplayer/locked_clss_rect_copy.png` when locked, else the
       row's own image (`c_clss_rect.png`, `b_clss_rect_copy.png`,
       `b_clss_rect_copy_2.png`), as 6.3's `RefreshLeagueButtonImages` did.
4. **Timer** (while synced): `HEADER_TIME_LEFT` = `"<d>d <h>h <m>m"` of
   `omp+0x26c` (sync time) + `omp+0x100` (10536 field 3) −
   `0x14163f4([[GOT 0x1f6d5b8]], 1)`, the sum 0xf757ac compares; 0 when
   past.
5. **Text calls** pass a libc++ long string `{cap | 1, size, data}` built
   on the frame, pointing at our buffer; the callee copies it.
6. **Return:** `x0` = omp, `w1` = 1 (v2: `league(omp)`), tail call to
   0xf74d0c, whose result today's code then writes into today's counter
   label (hidden with our layout, shown after a fallback).

## `tap` (0xfedc3c), in the tap handler's frame
Entry: the flags of 0xa9b5c0's `cmp` (the tapped id against today's
invite button), `x0` = the tapped component (after the handler's
`dynamic_cast`), `x19` = card. Only x8-x15 and x30 are used; the handler
saved x30 on entry.

The name is the component's libc++ string at `+0x38`: flag bit 0 of
`+0x38`, short text at `+0x39`, long pointer at `+0x48`. 6.3 had the same
layout at `+0x20` on 32-bit.

| Tapped | Goes to |
|---|---|
| today's invite button (flags "equal") | 0xa9b5c8, as develified |
| `ONLINE_MP_LEAGUE_BTN_n` (n = 1..3, nothing after) | not synced, or bit n−1 of `omp+0x80` set (locked): 0xa9b83c (nothing). Else `omp+0x1a8` = 4 − n, then 0xa9b6f8 (MAIN_BTN's branch: the card's Race Now delegate `card+0x2d0`, vtable +0x30). Race Now's `omp-league@v1` cave (0x14ca1d0) plays that league, and MemberStatus 10548 tells CC |
| `ONLINE_MP_EVENT_SELECT_BTN` | 0xa9b578 (today's ONLINE EVENT tab, id 0x5b304fec) |
| `ONLINE_MP_LEADERBOARD_BTN` | 0xa9b650 (today's LEADERBOARD tab, id 0x5b304ff6) |
| anything else | 0xa9b83c (the handler's end), as develified |

`omp+0x1a8` (field 32) goes back to the server's league at the next
schedule sync.

## Why today's card code doesn't crash
14.0.1's own fill functions (0xa9c290, 0xa9bd0c, 0xa9c668, 0xa9c7b0) look
up today's elements by id. Every direct lookup checks for null, but the
car-name loop passes found labels on to 0x10bd714 (show/hide, reads
`[x0, #0x208]`) and 0x10d5f38 (set text) without a check. The data tool
therefore keeps **today's whole card inside the new layout**, in a
zero-size clip (`PRR_TODAY_CARD_HIDDEN`), so those lookups succeed and
draw nothing.

## Class layout assumptions
6.3's type info: `GuiImageWithColor` → `GuiImage` → `GuiComponent` and
`GuiLabel` → `GuiComponent`, all single inheritance
(`__si_class_type_info`). So a found element is passed to
`SetSpriteImage` / the label setter unchanged, as 6.3 did after its casts.

## Untested
Everything in game (#259). Only an in-game test shows the card. Open
points: the 480-high layout in today's 385-high slot, `EuroFont`, the 2018
texture on today's devices; v2's fallback on a phone without the layout.
v7: the three tabs; that the game hands a tap on our third button to the
card's tap handler (as for EA's two; assumed); the browser opening over
the OMP screen and Back returning to it; the fallback to EA's tab bar on a
phone without data v10.

v8: that `login_rooms` opens the browser on the tap's thread (static:
0x1cbcb14 → 0x1cba7a8 → 0x1cbabf8), so `+0x101` is already set when
`open_rooms_login` reads it.

v9 (§9.7): the panel shows and the tabs switch; the forced sync's reply
redraws the rows; whether a disabled (selected) ROOMS tab takes a second
tap (if not, the list refreshes on the next ROOMS tap from another tab);
JOIN → the popup over the OMP screen → ACCEPT → car select → lobby;
non-ASCII names (CC sends ASCII only); the new cave in a real build (a
static scan can miss an address built some other way).

## Test
`tools/tests/rr3_omp_leaguecard_test.py` (unicorn) runs the patched
code. It checks:
- the fill and the taps (v1's checks);
- v2's load with and without our layout (one load, or ours then today's
  with the same component and x2; v1 loads once);
- today's car list call with leagues 1-3, 0, 4 and −1;
- the returned count;
- the asm files assemble to the embedded bytes;
- `--version 1`, v1 → v2, and `--restore`;
- v7: the bytes it writes (two sites, the code and the URL slot), the
  default and a `--rooms-url` URL, refused URLs, `--version 6` from v7,
  v1 → v7 and `--restore` from v6 and v7;
- v7's tab-bar load 0xa9a5c4: our file present (one load) or missing
  (ours, then EA's with the same x0 and x2; w0 of the last load); v6 and
  develified load EA's file once;
- v7's ROOMS tap: 0x1cbcb14 called once with the URL and "ROOMS", then
  the handler's exit with sp, x19 and x21 unchanged; v6 and develified
  don't open anything; every other tap as v6;
- v8: refused on a lib without prr-login@v5; on one with it, the bytes it
  writes (one word and `open_rooms_login`), v7 ↔ v8, `--rooms-url`,
  `--restore` keeps prr-login@v5; the asm builds the embedded bytes;
- v8's ROOMS tap (fake core and browser, `login_rooms` answered by the
  test): `login_rooms` once; browser opened = nothing else; not opened,
  null core or null browser = v7's public page; the handler's exit with
  sp, x19 and x21 unchanged; other ids never log in; every other tap as
  v6;
- v9: the bytes it writes (the eight sites and the cave, nothing else),
  v8 ↔ v9, `--rooms-url`, `--restore`, refused without prr-login@v5; the
  asm builds the embedded bytes at the listed symbols;
- v9 (emulator): `new0` (0x450, +0x440..+0x44f zeroed); `rooms_setup` with
  and without the file (every call and argument, the moved `ldr`); the
  two tabs from state 3 hide the panel and enable ROOMS, with nothing set
  too; the ROOMS tap (state, visibility, enables, the sync, the rows; the
  site without a panel); `part` (short and long strings, missing parts,
  the 55 / 127 limits); the fill with 0, 3 and 5 rooms, cut names, an
  empty name, no panel; JOIN on each row (text and link passed to
  0xf78bcc, no link = no call), OPEN SITE, and other ids to `tap_names`
  with x0 unchanged; v8 for the same ids.
