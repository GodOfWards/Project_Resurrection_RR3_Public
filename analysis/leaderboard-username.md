# Leaderboard username from the ENTER RACING CODE button (research, 2026-10-19)

> **Superseded (2026-11-04):** "nothing has been patched or built" below is history: `rr3_username.py` v1–v5 are built and confirmed in game (v4 on b48, v5 on b50, 2026-11-03; `docs/leaderboard-username.md`).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Goal: let a player type a leaderboard username through the game's
ENTER RACING CODE button, keep it in our own file, and send it to our
leaderboard server (`tools/rr3_cc_server.py`). Until a player sets one, the
server keeps showing `Racer NNNN` as today.

Implemented in `tools/rr3_username.py` (docs/leaderboard-username.md); the
open questions below were settled in issue #82. Static analysis of build **b26** (`libRealRacing3-b26-cc-tailscale-sel.so.gz`,
md5 `2085e7b0b97e155afc8dc2d23d12e5aa`), `develified.apk` lib (already
community-modified, not EA's vanilla 14.0.1). Nothing has been patched or built.

## Addresses

Addresses below are ELF virtual addresses (what `llvm-objdump` and our tools
print). In `.text` they equal the file offset. **Ghidra = address + 0x100000.**
In `.data.rel.ro`, file offset = address - 0x1000.

## 1. The button and its popup

The ENTER RACING CODE event (id `0x51F1BC4C`) is handled in the dispatcher at
0x1515d1c (compare at 0x1516240, branch to 0x1516418).

| Address | Code | Meaning |
|---|---|---|
| 0x1516418..0x151642c | `bl 0xcfea60` (obj, 30); `tbz` -> 0x15164b4 | feature 30 of the game-mode feature set: always on in normal play. If off (only in some special game modes chosen in the debug menu), the tap does not open the popup. See "Bit 30" below (#114) |
| 0x1516430/0x1516434 | `adrp x8; ldr x8,[x8,#0xe30]` | std::function wrapper vtable (`__func` type), +0x10 = vptr |
| 0x1516438/0x151643c | `adrp x9; ldr x9,[x9,#0xe38]` | promo handler 0x1516b1c, loaded from GOT 0x1f7ae38 |
| 0x1516440/0x151644c | `adrp x0,0x498000; add x0,#0x11b` | key `GAMETEXT_PROMO_ENTRY_HEADING` |
| 0x1516454..0x1516458 | stores at fp-0x40.. | the std::function (below) |
| 0x151645c | `bl 0x10aa8c8` | game text lookup for the heading |
| 0x1516468 | `mov w4,#-1` | max input length (-1 = default 32) |
| 0x1516480 | `bl 0x1511ed8` | create the text-entry popup |

### Bit 30: the game-mode feature set (issue #114, 2026-10-26)

Static, develified lib. The issue's reading was off by one block: 0x15164b4 is
the bit-30 branch itself; the `BTN_LOCK_EVENT` `strcmp` starts at
0x15164d0, another target of the same dispatcher.

| Address | What |
|---|---|
| 0x151641c | obj = `*GOT[0x1f6d658]` = the game-mode holder at 0x1f9c230 (`.bss`): +0 the mode object (or null), +8 the mode type |
| 0xcfea60 | `feature_on(holder, n)`: bit n of the mode object's bit set (+0x10), or, with no mode object, of the default set at 0x1f9c290 |
| 0xcfe4fc | builds the default set once: 90 bits, all on, then 1, 3, 39, 41, 45..48, 65, 67, 68, 80 and 88 off. **Bit 30 stays on** |
| 0x15164b4..0x15164cc | bit 30 off: `0xcfe9c4(holder, 30, callback)`, then the handler ends (0x1516194). The popup is not opened |
| 0xcfe9c4 | with a mode object, calls its vtable +0x140 (mode, 30, callback); without one, nothing. The callback (`FrontEnd::Delegate<void()>` default lambda, `__func` vtable 0x1e1d158) does nothing: its `operator()` 0x9e3d54 is `ret`. The +0x140 method was not read (probably a "not available in this mode" notice) |
| 0xcfe4ac | base constructor of every mode object: type at +8, copies the default set to +0x10 (so bit 30 starts on) |
| 0xcff104 | `feature_off(mode, n)`: clears bit n; the mode constructors call it |
| 0xcfe28c | creates the mode object for types 1..17 (names table 0x1e5bf98, name function 0xcfe248; 0 = "None") |
| 0xcfe12c / 0xcfe190 | create / switch the mode object. 0xcfe12c reads the type from holder+8 (0 at start: `.bss`, no direct write found), so normal play has **no mode object** |
| 0xa75470 | the only caller of the switch 0xcfe190: a debug menu handler (debug menu code range, `analysis/debug-menu.md`; reached through a member-callback table at 0x1e790d0) that turns a 0..1 slider into 0..18, one value per mode |

Modes (type: name): 1 AndroidTv, 2 AppleRetailDemo, 3 PAXDemo,
4 AppleTvPartyPlay, 5 AppleTvDaytonaPartyPlay, 6 ManufacturerDemo,
7 PorscheDemo, 8 CommunityPromo, 9 ESportsDemo, 10 ESportsRaceMetricsView,
11 ESportsLeaderboard, 12 ESportsControlCentre, 13 ESportsCamera,
14 AutomatedSoak, 15 EAPlayDemo, 16 McLarenShadowProject,
17 MachineLearning. Constructors that call `feature_off(…, 30)` include
AppleRetailDemo, PAXDemo, both AppleTv party modes, Manufacturer/Porsche
demo, CommunityPromo, AutomatedSoak and MachineLearning (call sites 0x9f9350,
0x9fd368, 0x9fe0fc, 0xcfaaa8, 0xcfb500, 0xcfc68c, 0xcfd7dc, 0xd00608,
0xd0348c); the eSports modes share a base (0xd00334) whose 0xd00608 also
looks like one. The per-mode list was made with a script over the
disassembly and is not exact (some bit ids were not resolved).

What follows:
- **Normal play: bit 30 is on, the button always opens the popup**,
  including our username popup (v1..v4).
- A player can only lose it by choosing a special game mode in the full
  debug menu (EA's demo/kiosk/eSports builds). Then the tap does nothing
  visible, or whatever +0x140 shows. The limited debug menu of public
  builds (`rr3_debug_menu.py --limited`) does not offer it (only AI, Debug
  Race Selector and Character).
- The old guess ("a one-time intro before the popup") was wrong.

### The callback is a plain libc++ `std::function`

The handoff called the callable "more complex than a function pointer". It is
standard: a libc++ `std::function<void(const char*)>` built from a pointer to
member function plus the screen object (as `std::bind(&Screen::OnPromo, this, _1)`
would make). Stack layout at fp-0x40:

| Offset | Value |
|---|---|
| +0x00 | vptr (`__func` vtable 0x1ee6818) |
| +0x08 | member function address (0x1516b1c) |
| +0x10 | ARM64 member-pointer adjust: `adj << 1 \| is_virtual` = 0 |
| +0x18 | object (`x19`, the screen) |
| +0x20 | `__f_` = fp-0x40 (points at itself: small buffer) |

The wrapper's call slot (vptr+0x30 = 0x151a458) does `this = obj + (adj >> 1)`;
if bit 0 of adj is set it reads the target from the object's vtable, else it
jumps straight to +0x08 with `x1 = *arg`. The popup's submit (0xee9360) calls
it with a pointer to the `const char*`, so the target runs as
`handler(screen, const char *text)`. The promo handler 0x1516b1c starts with
exactly that: returns on null or empty `x1`, else uses `x0` as the screen.

Clone (0x151a3e8) and copy (0x151a42c) copy +0x08..+0x18 unchanged, so any
target address placed at +0x08 survives the popup keeping its own copy.

**Consequence:** to send the text to our code, only the two instructions at
0x1516438/0x151643c change (`ldr` from the GOT -> `add` of our cave address).
The GOT entry, the shared vtable 0x1ee6818, the promo handler and the
player-name callback vtable 0x1e6b138 all stay as they are.

### Heading and length

`GAMETEXT_ENTER_NAME` (key at 0x3e3e2f) is already used by three other
text-entry popups, all Facebook-login name prompts: 0x138ced4
(`RookieChampionship::SocialLoginScreen`), 0x1508568
(`FrontEnd2::SocialMediaLoginPopup::LoginFromFacebook`) and 0x1519d34 (log
"[Facebook] Showing name input popup for user name"). So it should be
translated and read like "Enter Name" (inferred). The text itself is still
unseen: the game text files (`.depot/text_<lang>.txt`, `gametext.txt`) are
encrypted (issue #92, copies in `game/text/`). Swapping the
heading = the two instructions at 0x1516440/0x151644c. Max length = the
immediate at 0x1516468.

## 2. Saving the name

Correction to the handoff: 0xe2f354 (`FUN_00F2F354`) and 0xe2f3c4
(`FUN_00F2F3C4`) are **our own** `settings_save` and `make_path` from
`tools/asm/rr3_ai_menu_settings.s` (now `rr3_debug_menu_settings.s` on main), not game functions. Its path format is
fixed to `debug_menu_settings.dat`, so the username needs its own small path
code. The game functions it uses are: doc folder getter 0x12a57f0, `snprintf`
0x1e19830, `fopen` 0x1e17ce0, `fwrite` 0x1e17d80, `fread` 0x1e17ea0, `fclose`
0x1e17cf0, mode strings `"w"` 0x404cda / `"r"` 0x42e7fe (as used in that file).

Proposed file `files/doc/leaderboard_username.dat`: `"RRUN"`, u32 version 1,
u32 length, name bytes. No load hook is needed (see 3): the file is read only
when the request header is built.

## 3. Getting the name to the server

The game never sends a player name (`docs/community-leaderboard-server.md`).
Every CC_Sync request starts with a cached header blob at 0x1fc7240 (size at
+8), built by 0x1d04438 when empty:

- 0x1d04438 writes ints and strings with `bl 0x1cbdd28` (blob, ptr, len),
  then at 0x1d04b80..0x1d04b9c asks the auth manager to append the auth block
  and the closing `-1`.
- 0x1d0346c `GetHeader(bool rebuild)`: with `w1 = 1` it clears the blob
  (0x1cbe020) and rebuilds it. Referenced from data (0x1f66ce8), not by `bl`.

Proposed hook: 0x1d04b80 `ldr x0,[x25]` -> `b name_hdr` (cave). `name_hdr`
opens its own stack frame, reads the username file, and if valid appends one
more string `rrname:<name>` with 0x1cbdd28 (blob = `x19`), then runs
`ldr x0,[x25]` and branches back to 0x1d04b84. `x19`, `x25` are callee-saved
and the writer already saved `x30`, so the `bl` calls inside the cave are safe.
Without the file, the header is byte-identical to today.

The extra string goes after the device strings and before the auth block, so
offsets 0..~201 do not move. `rr3_cc_blob.header()` already walks strings up
to the `-1`, so the server only needs to recognise the `rrname:` prefix. A
third-party server that parses the auth block at fixed offsets would see it
moved (unknown whether any does).

After saving, the handler calls 0x1d0346c with `w1 = 1`, so the next sync
already carries the new name, with no restart. Untested risk: the sync thread
guards its own call (spinlock before 0x1d032d8); this rebuild call has no lock.
Fallback: skip the rebuild and the name goes out from the next launch.

### Server side

Name priority per player key (HMAC of the Android id): `names.json` (admin
override) > in-game username (stored per key) > `--name` > `Racer` + last 4.
The server must clean the name itself (printable ASCII, trimmed, length cap,
24 is today's cut), because the client value is self-chosen.

## 4. Free code space

`SetupSaleCheats` is 0xe2f2b4..0xe2f70c (1112 bytes, from `.eh_frame`).
`settings` uses 0xe2f2b4..0xe2f40c, the `trim` filter 0xe2f40c..0xe2f490.
**0xe2f490..0xe2f70c = 636 bytes free**, needs `nosales`. The only branches
into the whole range are our own (0xbd3b68, 0x12f1c0c), and no relocation
points into it. The 164-byte zero run at 0x1ac0b9c (Ghidra 0x1bc0b9c) is not
needed, and it overlaps the Time Trial `best` v3/v4 code of `rr3_tt_laps.py`
(0x1ac0b40..0x1ac0be8) and is right before `rr3_selector_times.py` (0x1ac0c40).

## 5. Patch sites (proposed, for `tables/lib-patch-sites.csv`)

| Address | Develified | New |
|---|---|---|
| 0x1516438, 0x151643c | `adrp x9`/`ldr x9,[x9,#0xe38]` | `adrp x9`/`add x9` -> `name_set` |
| 0x1516440, 0x151644c | heading key | `GAMETEXT_ENTER_NAME` (optional) |
| 0x1516468 | `mov w4,#-1` | `mov w4,#N` (optional) |
| 0x1d04b80 | `ldr x0,[x25]` | `b name_hdr` |
| 0xe2f490.. | dead SetupSaleCheats | `name_set`, `name_hdr`, path string |

The button stops opening the promo code entry while this is applied (promo
codes do nothing on the community server anyway, inferred).

## 6. Keyboard flags (2026-10-19, after the first in-game test)

Tom (b28): typing `-` sent the keyboard back to letters. The create call's
`w5`/`w6`/`w7` (0x1516470..0x151647c area; `w7` set at 0x151646c) are
`uppercaseOnly`, `alphaNumericOnly`, `bPassword` of the JNI call
`MainActivity.showKeyboardInput(long, int, boolean, boolean, boolean, String)`
(`classes2.dex`). The promo popup passes 0, 0, 1. In Java, `bPassword` strips
`[^a-zA-Z0-9\s]` and sets input type 129 (password); `alphaNumericOnly`
strips `[^a-zA-Z0-9]`; a Unicode range filter always applies. The text view
(CheatView) is created once and reused, so its input type is set by the first
popup of a game start, while the filters follow each call. Fix: `mov w7,#1`
-> `mov w7,#0` at 0x151646c (`rr3_username.py` v2).

**Correction (2026-10-20, issue #104, `classes2.dex` read):** the
`bPassword` *filter* also follows the first popup of a game start, not
each call. The text listener `MainActivity$16$1` is created together with
the CheatView (only when `m_keyboardView` is null, in `MainActivity$16.run`)
and reads `val$bPassword` from that first `MainActivity$16`.
`alphaNumericOnly`, `uppercaseOnly` and the max length are read from
`MainActivity` fields, set on every `showKeyboardInput`, so those do follow
each call. So with v2, if a password popup (develified promo flags, or another
`bPassword` popup) was the first one opened in a game start, `-` `_` `.`
are still stripped until the game restarts (from the code, untested).

## 7. "Invalid username" in the popup (issue #104, 2026-10-20)

Static analysis of the **develified** lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
Tom saw the red line as soon as the popup opens, on b29 and b30.

**It is the game's own text-entry popup, not our patch.** The text is
`GAMETEXT_INVALID_NAME` (`game/text/decrypted`, line 38021: "Invalid
username. Please try a different name."). The key is not in the lib. It is
set by the layout `TextEntryPopup.xml` on the label `LBL_INVALID_USERNAME`
(confirmed 2026-10-22 by decrypting the layout, see `analysis/gui-format.md`).

**Layout file on the phone:** the lib asks for `TextEntryPopup.xml`, but the
file on disk is
`/sdcard/Android/data/com.ea.games.r3_row/files/.depot/gui/processed/TextEntryPopup.gui`
(and `TextEntryPopupLarge.gui`; lib strings `gui/processed` 0x3cc7db and
`.gui` 0x3f7701). It is not in the APK and not in the repo. Tom's copy:
3,421 bytes, md5 `c2a18872d66d754bf6ecdf82f72cb9d7`. It is encrypted or
compressed (entropy 7.95 bits/byte, no readable text). The game-text RC4
key (`game/text/key.md`, drop 211) does not decrypt it, and it is not
plain zlib after that. Reading the label's size needs the `.gui` loader
found and the format worked out (not started; needs Tom's go-ahead).

| Address | Code | Meaning |
|---|---|---|
| 0xee9a38..0xee9a4c | `csel` of `TextEntryPopupLarge.xml` / `TextEntryPopup.xml` | layout by the create's `w3` (promo/username passes 0 -> `TextEntryPopup.xml`) |
| 0xee9aac..0xee9af0 | find `LBL_INVALID_USERNAME`, keep at popup+0x3b0, `bl 0x10bd714` (label, 0) | hidden at creation. 0x10bd714 = SetVisible (bit 0x8000 of +0x208) |
| 0xee9480 | `Java_..._onKeyboardInputUpdate(env, cls, jstring, popup)` | only caller of the check below |
| 0xee94f4 | the check | `valid` = text not empty and not all spaces; label visible = `!valid`; `valid` stored at global (GOT 0x1f72e70) |
| 0xee9558..0xee95c0 | popup+0x428 bit 2 | if set, also runs the profanity filter (singleton 0x131740c loads `prof.dat`, `prof_sim.dat`; check 0x1318400) |
| 0xee9568 | popup+0x428 bit 3 | if set, skips the empty/space test |
| 0xee91d8..0xee91e4 | `Java_..._onKeyboardInputDone` reads the global | `valid` -> submit 0xee9360 (our callback). Not valid -> `hideKeyboardInput`, then `showKeyboardInput` again with the same text: the popup stays open, no callback |

popup+0x428 is the flags byte the constructor (0xee96e4) builds: bit 0 =
create `w5` (uppercaseOnly), bit 1 = create `w6` (alphaNumericOnly). The
create function 0x1511ed8 never sets bits 2 or 3, so every popup made
through it (promo code, our username, the Facebook name prompts) has the
empty check on and the profanity filter off. `w7` (`bPassword`, the only
v1 -> v2 change) goes to +0x429 and is not used by the check.

What follows:
- The red line shows whenever the box is empty, so it also shows right
  after opening: the Java side sends one update with the starting text ""
  (confirmed in `classes2.dex`, see "Java side" below). It
  should be the same on develified (promo code), b27/b28 (v1) and b29/b30 (v2).
  Cosmetic: it hides once a character is typed, and setting a name works
  (b29, `the_game`).
- **Confirming an empty box never reaches `name_set`.** The game keeps the
  popup open instead. So the "empty input clears the name" step in
  `docs/leaderboard-username.md` (step 2) should not work as written
  (inferred from the code, not tested). The `name_set` empty branch could
  only run if the global were stale from an earlier popup.
- An all-space name is refused by the game as well, before our own 3..16
  character rule.

### Java side (`classes2.dex`, 2026-10-20)

From Tom's phone (`classes2.dex` of the installed `develified.apk`, md5
`6ede7f6afc5d315466441351585372bd`, read with androguard; the file is not
in the repo). All in `com.firemint.realracing`:

| Method | What it does |
|---|---|
| `MainActivity.showKeyboardInput(J ptr, I maxLen, Z upper, Z alnum, Z bPassword, String text)` | stores ptr, text, maxLen, upper, alnum in `MainActivity` fields, then runs `MainActivity$16` on the UI thread |
| `MainActivity$16.run` | if `m_keyboardView` is null: new `MainActivity$16$1` listener + `new CheatView(ctx, listener, bPassword)` (once per game start). Adds the view if it has no parent, then `CheatView.begin(text)`, `touchOffToClose = false` |
| `CheatView.<init>` | `addTextChangedListener(CheatView$1)` |
| `CheatView.begin(text)` | `setSoftInputMode(48)`, **`m_text.setText(text)`**, `onResume` (focus + `showSoftInput`) |
| `CheatView$1.onTextChanged` | `listener.onInputUpdate(true, getText())`; if the returned (filtered) text differs after `trim`, `setText` it and move the cursor to the end |
| `MainActivity$16$1.onInputUpdate` | `m_keyboardText = text`; strip `[^a-zA-Z0-9]` if alnum; strip `[^a-zA-Z0-9\s]` if `val$bPassword` (from the first popup, see the section 6 correction); Unicode range filter; upper case if upper; cut to maxLen; then queue `MainActivity$16$1$2` on the GL thread |
| `MainActivity$16$1$2.run` | `onKeyboardInputUpdate(m_keyboardText, m_keyboardPtr)` -> native 0xee9480 |
| `MainActivity$16$1.onInputDone(Z, text)` | `m_keyboardText = text`, `hideKeyboardInput`, queue `MainActivity$16$1$1` -> `onKeyboardInputDone(m_keyboardText, ptr)` -> native 0xee9190. The boolean is ignored |
| `CheatView$CheatEditText.onKeyPreIme` | **Back key (4): `onInputDone(false, "")`**; menu key (82) eaten |

What follows:
- `begin("")` -> `setText("")` -> `onTextChanged` -> an update with ""
  each time the popup opens, so the red line shows at once. (Android calls
  the text listener on every `setText`, even "" over "".)
- **Back always sends an empty Done.** Native refuses it (empty = not
  valid) and shows the keyboard again, so Back neither sets nor clears a
  name, and does not close the popup from the keyboard. The popup closes
  with its own `BTN_BACK` (top left), which calls our callback with NULL:
  no name change (`analysis/gui-format.md`, 2026-10-22).
- After a refused Done, native calls `showKeyboardInput` again with the
  same text, so `begin` sends one more update: the red line stays.

Options (none decided):
1. Leave it; correct the doc (the red line is a hint, there is no
   "clear" from the popup) and give another way to clear the name.
2. Set bit 3 for our popup only, so an empty box is accepted (clears the
   name) and the line never shows. Needs a write of popup+0x428 after the
   create at 0x1516480 returns (a cave call), not a shared-code patch.
3. Set bit 2 too: the game's own profanity filter on usernames (untested;
   `prof.dat` contents unseen).

## 8. Our own text on that label (issue #104, decided 2026-10-20)

> **Superseded 2026-10-22 (section 9):** the red label keeps the game's own
> text; the restart notice moves to the popup title (and maybe the button).
> The SetText-on-the-label code below is no longer planned. The functions
> table stays useful. Cave correction: the `SetupSaleCheats` space after
> 0xe2f6cc is now used by `rr3_debug_menu.py settings-v2`
> (0xe2f6cc..0xe2f6f8); only 0xe2f6f8..0xe2f70c (20 bytes) is free.

Tom's choice: keep the red line but give it our text (a restart notice),
set from the lib for our popup only (option "2" in the issue: lib-side, not
the text files). Static analysis of the develified lib, nothing patched or built.

### Functions

| Address | Function | Notes |
|---|---|---|
| 0x1511ed8 | `create(std::function*, const char *heading, x2, w3 large, w4 maxlen, w5, w6, w7)` | returns the popup in `x0` on every path (0x1511fc8 `mov x0, x19`). The layout is loaded and the labels found **inside** it (constructor 0xee96e4 -> 0xee9954) |
| popup+0x3b0 | `LBL_INVALID_USERNAME` label pointer | 0 if the layout has no such label (code checks it with `cbz`) |
| 0x10d5f38 | `Label::SetText(label, std::string *text, u24 fmt)` | `text` is the text to show (already translated), not a key. **It takes over the string:** if the label already holds a heap buffer it frees it; the new contents are moved into label+0x280 and the source is left as an empty short string (`strh wzr, [x1]` at 0x10d5ff8). `fmt` = the label's own bytes +0x240 (bits 0..15, `ldrh`) and +0x242 (bits 16..23); pass them back unchanged, as every game caller does (0xee9c04, 0xee9d08) |
| 0x15da06c | `std::string::assign(std::string*, const char*)` (libc++) | strlen, then short buffer (up to 22 chars, inline) or `operator new` for longer. Used on a zeroed 24-byte string at 0xee988c |
| 0x1e17b50 | `operator delete(void*)` (PLT) | to free the string if SetText did not take it |
| 0x10bd714 | `SetVisible(widget, bool)` | the check 0xee94f4 keeps calling it; it does not touch the text, so our text stays for the life of the popup |

A libc++ `std::string` is 24 bytes. Short form: byte 0 = length << 1
(bit 0 clear), text from byte 1. Long form: +0 = capacity | 1, +8 = size,
+0x10 = heap pointer. **A long string pointing at our `.rodata` text must
not be passed:** the label would later `delete` it. Build it with 0x15da06c.

### Hook

Only one call creates our popup: `bl 0x1511ed8` at **0x1516480** (the
other create at 0x1516574 in the same handler is
`GAMETEXT_TWITTER_SIGNIN_PASS`). Change it to `bl name_popup`. `x0..x7` are
already set for create, and the caller ignores the return value
(0x1516484 reloads `x0`). No other popup is touched.

### Code cave

The `SetupSaleCheats` cave has only 64 bytes left (0xe2f6cc..0xe2f70c,
`rr3_username.py` v2 uses 0xe2f490..0xe2f6cc). Proposed instead:
**0x109b634..0x109b6c4, 144 bytes**: the dead loader from
`analysis/gametext.md` ("loads a file and parses it without decrypting, no
callers"). Checked in develified: FDE `pc=0x109b634..0x109b6c4`; no `b`/`bl` to
it or into it, no `adrp` of page 0x109b000 anywhere in `.text`, no
relocation and no symbol pointing into it. Not in
`tables/lib-patch-sites.csv`. Does not need `nosales`. Its `.eh_frame` FDE
stays, so an exception unwinding through our code would use the old
function's rules (same situation as the `SetupSaleCheats` caves; only
`operator new` in create could throw, which ends the game anyway).

### Proposed code (sketch, not assembled)

```
name_popup:                       // at 0x109b634
    stp  x29, x30, [sp, #-0x30]!
    mov  x29, sp
    bl   0x1511ed8                // create, x0..x7 from the caller
    str  x0, [sp, #0x10]          // popup
    ldr  x8, [x0, #0x3b0]         // LBL_INVALID_USERNAME
    cbz  x8, 1f
    stp  xzr, xzr, [sp, #0x18]    // empty std::string at sp+0x18
    str  xzr, [sp, #0x28]
    add  x0, sp, #0x18
    adr  x1, msg
    bl   0x15da06c                // assign(str, msg)
    ldr  x0, [sp, #0x10]
    ldr  x0, [x0, #0x3b0]
    ldrh w2, [x0, #0x240]
    ldrb w8, [x0, #0x242]
    bfi  w2, w8, #16, #8          // label's own fmt bytes
    add  x1, sp, #0x18
    bl   0x10d5f38                // SetText(label, &str, fmt)
    ldrb w8, [sp, #0x18]
    tbz  w8, #0, 1f               // short (moved from): nothing to free
    ldr  x0, [sp, #0x28]
    bl   0x1e17b50                // operator delete
1:  ldr  x0, [sp, #0x10]
    ldp  x29, x30, [sp], #0x30
    ret
msg: .asciz "Username change requires game restart"
```

25 instructions = 100 bytes, which leaves **44 bytes for the text including
the NUL (43 characters max)** in the 144-byte cave. The decided text is 37.
The `tbz`/`delete` tail only matters if SetText's other branch
(0x10d6158, taken when label+0x341 is 0) copies instead of moving. That
branch was not read; keep the tail.

### Behaviour to expect (from the code, untested)

- The text shows when the popup opens (box empty) and hides as soon as a
  character is typed; it comes back if the box is emptied again (the
  visibility logic of section 7 is unchanged).
- It stays red and in the layout's position and size. The decided text
  (37 characters) is shorter than the game's own 46-character message,
  which the label already shows, so it should fit (inferred: assumes the
  label keeps its size and font; the layout `TextEntryPopup.gui` is
  encrypted, see section 7).
- English for every language (the layout's own text was translated).
- Confirming an empty box still keeps the popup open (section 7). The
  restart notice does not change that.

### For the patch session

- `rr3_username.py` -> v3: new site 0x1516480 (`bl 0x1511ed8` ->
  `bl 0x109b634`) + the cave. `check` must still recognise v1 and v2;
  `--version` can write older ones.
- Run `tools/rr3_patch_sites.py update` then `check`.
- Assemble with the build line in `tools/asm/rr3_username.s` (new file or
  section for 0x109b634). The `bl` targets must be `--defsym` symbols as in
  that file: a literal `bl 0x1511ed8` linked with `-Ttext` is read as an
  offset, not an address. Check: the sketch above assembles
  (`llvm-mc`/`clang --target=aarch64`) to 138 bytes with the decided 37-char text (142 with the 41-char draft),
  so it fits 0x109b634..0x109b6c4. Verify the `bl` targets after linking.
- Docs: `docs/leaderboard-username.md` + details (new sites and bytes).

### To decide / define (issue #104)

| # | Question | Options / notes | Needs |
|---|---|---|---|
| 1 | Wording of the notice | **Decided (Tom, 2026-10-20): "Username change requires game restart"** (37 characters; limit 43). Other candidate was "username change requires restart" (32) | done |
| 2 | Does it fit the label? | **Settled by reasoning:** 37 characters < the game's 46-character message shown in the same label. No `.gui` research needed for this; the first in-game test confirms | in-game test |
| 3 | Clearing a name | **Decided (Tom, 2026-10-20): doc only.** `docs/leaderboard-username.md` "Clearing your name": delete `files/doc/leaderboard_username.dat` and restart, or a server `--names` override. Bit 3 not used (it would hide the notice). Later fix options: #111 | done (future fix: #111) |
| 4 | Language | **Decided (Tom, 2026-10-20): English for all languages** | done |
| 5 | Profanity filter on usernames | **Decided (Tom, 2026-10-20): no name filtering**, neither the game's filter (bit 2 stays off, as in develified) nor on the server. Reasons: with it on, a blocked name would show our restart text (one label for both cases); 3 more instructions; `prof.dat` unseen | done |
| 6 | Cave | 0x109b634 (proposed, 144 bytes) or split: code there, text at 0xe2f6cc (64 bytes, needs `nosales`, which v1/v2 already require) | patch session |
| 7 | Tool option | v3 default; `--version 2` / `--version 1` still written for testing; `check` recognises all three | patch session (by the tools rule) |
| 8 | `bPassword` first-popup effect (section 6 correction) | **Decided (Tom, 2026-10-20): handle in v3.** Only other `bPassword` caller is the Race Teams team tag popup 0xeaf904; fix 0xeaf8fc `mov w7,#1` -> `mov w7,#0`. Details: #110 | patch session |

Why point 3 went "doc only": bit 3 removes the empty-box state, and the
notice only shows in that state. Keeping the notice means the popup can't
clear a name.

### Also seen while reading (not followed)

- The `tbz` at 0x151642c (bit 30): answered in section 1, "Bit 30"
  (#114). The `BTN_LOCK_EVENT` code starts one block later (0x15164d0).

## 9. Name rules in the popup, title and button (issue #104, 2026-10-22)

Static analysis of the **develified** lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`)
and the decrypted game text (`game/text/decrypted/`). Layout facts from
`analysis/gui-format.md` (#113, branch `claude/wizardly-mayer-tnpjy7`).
Nothing patched or built.

Decided by Tom (2026-10-22, #104): the red line keeps the game's text and
follows **our** name rules while typing; rules = 3..16 characters of
`A-Z a-z 0-9 _ - . ! ? ~ + * #` after trimming spaces at both ends; the
restart notice goes on the button and/or the popup title.

### Game text involved

| Key | English text | Where it comes from |
|---|---|---|
| `GAMETEXT_ENTER_PROMO_CODE` | Enter Racing Code | the Settings button label. **Not in the lib**: only in the layout `SettingsMenu.gui` |
| `GAMETEXT_PROMO_ENTRY_HEADING` | Enter your code: | our popup's title, passed by the lib (0x1516440) |
| `GAMETEXT_ENTER_NAME` | Enter Your Name | the title in `TextEntryPopup.gui`, but always overwritten (below) |
| `GAMETEXT_INVALID_NAME` | Invalid username. Please try a different name. | the red label, from the layout |

### Popup title (`LBL_HEADING`): our own text with no new code

| Address | What |
|---|---|
| 0x1516440 / 0x151644c | `adrp x0, 0x498000` / `add x0, x0, #0x11b` = key `GAMETEXT_PROMO_ENTRY_HEADING` |
| 0x151645c | `bl 0x10aa8c8` game text lookup -> `x1` of create |
| 0x10aa8c8 | looks the key up (0x109ba84); **if not found it returns the key pointer itself** (0x10aa8f4 -> 0x10aa910) |
| 0xee988c | the popup constructor copies the heading into its own `std::string` (`assign` 0x15da06c): a copy, so a `.rodata` pointer is safe |
| 0xee9a60..0xee9a9c | finds `LBL_HEADING` (string 0x49567d) -> x23 |
| 0xee9b58..0xee9c18 | heading not empty: 0x10bd3d8 (show), then `SetText` 0x10d5f38 with it. Empty: 0x10bd5f0 (hide) |

So the title today reads **"Enter your code:"**, not the layout's "Enter Your
Name". To show our text, point `x0` at our own string (any text that is not
a key): 0x1516440 `adrp` + 0x151644c `add` to the string's address. No call,
no cave code; only the string's bytes (35 for "Change username (restart
required)" with the NUL). English for every language.

Fit: `LBL_HEADING` is 0.492 × 0.032 of the screen, one line, no `max_pt`
(auto-fit, #113): the text is scaled to the tighter side, no minimum. The
red label has the same width, is less tall (0.025) and already shows 46
characters, so 34 characters should show at about full height (inferred,
not seen in game).

### Settings button: text only in `SettingsMenu.gui`

| Address | What |
|---|---|
| 0x1514a14 | the Settings screen loads `SettingsMenu.xml` -> on the phone `files/.depot/gui/processed/SettingsMenu.gui` (no override folder applies outside quests/LTS/UD, #113) |
| 0x1514b34..0x1514b54 | widget found by numeric `id` **0x51F1BC4C (1374796876)**, kept at screen+0x2a8 (no type cast) |
| 0x1518468 / 0x151926c / 0x1519390 | the only other uses: show (0x10bd714, 1) or hide (0x10bd5f0) |
| 0x1516240 | the event dispatcher matches the same id (section 1) |

The lib never sets that button's text; `GAMETEXT_ENTER_PROMO_CODE` is not a
lib string. The text, its label (probably a `GuiLabel` child of the
button), size and `max_pt` are only in `SettingsMenu.gui`, which is not in
the repo. **Needed from Tom's phone:** `SettingsMenu.gui` to decrypt with
the #113 key. Then:
- fit of a longer text = that label's box and `max_pt` (#113 rules: no
  `max_pt` shrinks without limit; with `max_pt` it stops at ~8 pt);
- how to change it: from the lib it would need a new hook after the
  layout load (find the label, `SetText`, like the dropped section 8
  code); editing the `.gui` itself means re-encrypting a game data file
  on each phone (not the lib-only way chosen so far).

### `SettingsMenu.gui` (Tom's phone, 2026-10-23)

46,682 bytes, md5 `590f5797aed057427e6284c83ce9d2ff` (not in the repo).
Decrypts with the #113 key to plain XML (`<SettingsMenu id="1770">`).

The button is `ImageButton` id 1374796876 (= 0x51F1BC4C)
`IMAGE_BUTTON_ENTER_PROMO_CODE`, image `common/btn_sort.png`, in the row
`CLOUDCELL_ROW` between `BTN_LOADSAVE_PROFILE` ("Cloud Save") and
`IMAGE_BUTTON_DOWNLOAD_ALL` ("Download All Assets"). Its text is a child
`GuiLabel` id **1374796877** (0x51F1BC4D), no `id_string`:
`text="GAMETEXT_ENTER_PROMO_CODE"`, Conduit_Medium, white, `anchor="5"`,
**`forceUppercase="true"`, not wrapped, not scrolling, no `max_pt`**
(auto-fit, #113: scaled to the box's tighter side, no minimum).

Label box, multiplied up the parent chain (`MAIN_COMPONENT` 1 × 0.776,
`BOTTOM_FRAME` 0.9 × 0.33, `CLOUDCELL_ROW` 1 × 0.22303, button 0.320749 × 1,
label 0.9 × 0.5): **0.260 of the screen width × 0.0286 of the screen
height**, i.e. about 16:1 on a 16:9 screen, 20:1 on 20:9.

Size hint from the same layout: `BTN_REGISTER_FOR_NOTIFICATIONS` has the
same button width (0.320749), the same label box (0.9 × 0.5) and style, and
shows "REGISTER FOR NOTIFICATIONS" (26 characters) in game today.

What follows (inferred, not seen in game):
- "ENTER RACING CODE" (17) is most likely sized by the box height.
- "CHANGE USERNAME (RESTART REQUIRED)" (34, shown upper case) needs about
  twice the width. With upper-case Conduit at roughly 0.5..0.6 of the line
  height per character, it is width-limited and drawn at about 80..95 % of
  the height-limited size on 16:9 (closer to full size on wider screens);
  about 75 % of the size the 26-character notifications button uses. One
  line, readable, a bit smaller than its neighbours.
- **To set it from the lib** (the lib never touches this label): after the
  Settings screen finds its widgets (0x1514b34 finds the button by id
  through vtable +0x28), find label 0x51F1BC4D the same way and `SetText`
  0x10d5f38 with a real `std::string` (the section 8 recipe). About 25
  instructions (~100 bytes); the text can reuse the popup title string.
  No free cave is left for it after `chk` + title (0x109b634 has ~20
  bytes spare): it needs another dead function found first.
- Editing `SettingsMenu.gui` instead (literal text in `text=`, then
  re-encrypt) needs no lib code, but is a per-phone game data change and
  the file may be replaced by a data download.

### Name check in the popup (option B)

`0xee94f4 check(popup x0, std::string *text x1)`, called only from
`onKeyboardInputUpdate` (0xee94bc) on every text change:

| Address | What |
|---|---|
| 0xee951c..0xee9554 | copies the text to `LBL_DISPLAY_TEXT` (popup+0x3a0). If that label is missing, everything below is skipped (valid = 1) |
| 0xee9558 / 0xee9564 | popup+0x428 bit 2 (profanity) and bit 3 (skip the empty test) |
| **0xee962c..0xee96d0** | the empty / all-space test: `w21 &= (len != 0 && not all spaces)`. Reached by `b`/`tbz`/`tbnz` to 0xee962c from 0xee956c, 0xee95cc, 0xee9628 |
| 0xee96d4 | then: label popup+0x3b0 visible = `!w21` (0x10bd714) and `w21` -> global (GOT 0x1f72e70) |

Registers at 0xee962c: x19 = popup, x20 = `std::string *` (libc++: short if
bit 0 of byte 0 clear, text at +1; long: +8 size, +0x10 pointer, always
NUL-terminated), w21 = valid so far. x8..x17 are free scratch there.
The function saved x30, so a `bl` from the hook is safe.

**Hook:** 0xee962c `ldrb w8, [x20]` -> `b chk`. `chk`: if the popup is ours,
`w21 &= name_ok(text)` and go to 0xee96d4; else run `ldrb w8, [x20]` and
go back to 0xee9630. One instruction in shared code, all other popups keep
the develified test.

**Telling our popup apart (no marker write needed):** popup+0x3e0 points
to the popup's copy of the create callback (`std::function`; for ours the
small-buffer copy at popup+0x3c0, 0xee982c). Section 1: its +0x08 is the
member-function target, which v1/v2 already set to `name_set` 0xe2f490.
Check `[x9+8] == name_set` and the vptr `[x9] == (GOT 0x1f7ae30) + 0x10`
(the `__func` type, so +0x08 is known to be a member pointer).
Alternative: a marker bit in popup+0x428. Bits 4..7 are free (in the
popup code 0xee9000..0xeeb000 only bits 2 and 3 are read: 0xee9558,
0xee9564, 0xee95c8, 0xee9624; the byte is copied from the settings at
0xee99b0), but setting one needs a wrapper around create (hook 0x1516480),
which the callback check avoids.

**Done trusts the update:** `onKeyboardInputDone` (0xee91d8) does not
check the text again; it reads the global from the last update and calls
the submit 0xee9360 with whatever text Java sends. So with the hook,
confirm is refused for any name our rules refuse (popup stays open, red
line on), and accepted names reach `name_set` as before.

Side effect found (v1/v2 too, inferred, **untested**): Android Back sends
`onInputDone(false, "")` (section 7, Java side) without a new update. If
the last update was valid (a good name typed), the global is still 1, so
native submits "" and `name_set` takes its "empty = no name" branch: **the
name is cleared**. With an empty box the global is 0 and nothing happens,
as section 7 says. Section 7's "Native refuses it" holds only for the
empty-box case. Proposed for v3: `name_set` ignores empty text (keeps the
old name), which matches "clearing is doc only" (#111) and makes Back
harmless. Needs Tom's decision; a test on b29/b30 would confirm the
current behaviour (type a valid new name, press Android Back, restart).

### One rule routine for both places

Today the rules are inline in `name_set` (`tools/asm/rr3_username.s`,
39 instructions from `mov x9, x1` to the character test). Proposed: one
leaf `name_ok` (in: C string; out: trimmed start, trimmed length, w0 = 1
if valid), called by `name_set` and `chk`, so the two can't disagree.
Character test with a 64-bit mask over 0x20..0x5f after `a-z` and `~`:
mask `0x87fffffe83ff6c0a` = `! # * + - . 0-9 ? A-Z _`.

Draft (scratch, sizing only, assembled with `llvm-mc`/`ld.lld`):

| Part | Bytes |
|---|---|
| `name_ok` incl. 8-byte mask | 176 |
| `chk` | 88 |
| title string | 35 |
| removed from `name_set` (inline rules -> `bl name_ok` + 2 tests) | about -140 |

Space: 0x109b634..0x109b6c4 (144, free, section 8) and 0xe2f6f8..0xe2f70c
(20). `chk` + title (123) fit 0x109b634. `name_ok` replacing the inline
rules inside 0xe2f490..0xe2f6cc needs about 36 bytes more than it frees,
with 20 free after it: **about 16 bytes short** in the draft. The patch
session has to tighten `name_ok` (e.g. trim on (pointer, length) and drop
the end scan) or move `make_path`/the path strings; not a blocker.
Caves and their free space were not tracked then (this is how the
64-byte figure in section 8 went stale). Since issue #158 they are listed
in `tables/lib-code-caves.csv`; `rr3_patch_sites.py caves` computes the
free space.

### Patch sites (planned, all free in `tables/lib-patch-sites.csv`, `find` 2026-10-22)

| Site | Change |
|---|---|
| 0x1516440, 0x151644c | heading key -> our title string |
| 0xee962c | `ldrb w8, [x20]` -> `b chk` |
| 0x109b634..0x109b6c4 | `chk` + title (or as the patch session lays out) |
| 0xe2f490..0xe2f70c | `name_set` with `name_ok` (`rr3_username.py`'s own range + the 20 free bytes) |
| 0xeaf8fc | team tag `w7` (#110, unchanged) |

The create hook 0x1516480 from section 8 is no longer needed.

### Implemented: `rr3_username.py` v3 (2026-10-26, patch session)

The squeeze is solved without moving anything: `name_ok` is one pass
(trim + characters + inner-space test together, x11 = end of the last
non-space character) and uses a 128-bit mask (two words, bit = character
mod 64, chosen by bit 6) instead of the a-z/~ special cases: 116 bytes of
code + 16 of mask (draft: 176). `name_set` calls it and only copies.
Layout:

| Range | Contents |
|---|---|
| 0xe2f490..0xe2f6c8 (568 of 572) | `name_set` 0xe2f490, `name_hdr` 0xe2f528 (was 0xe2f5b0), `make_path` 0xe2f5f4, `name_ok` 0xe2f620, strings, masks 0xe2f6b8 |
| 0x109b634..0x109b6af (123 of 144) | `chk`, title at 0x109b68c |

The 20 free bytes 0xe2f6f8..0xe2f70c stay free (21 more at 0x109b6b0). Sites
and words: `docs/details/leaderboard-username-details.md`. Emulator test:
`tools/tests/rr3_username_test.py`. Not built, not tested in game.

The server applies the same rules since `rr3_cc_server.py` v5.8
(`rr3_cc_blob.py` `USERNAME_RE`).

### Implemented: `rr3_username.py` v4, Settings button text (2026-10-26, #162)

Decided (Tom, 2026-10-26): text "CHANGE USERNAME (RESTART REQUIRED)", set
from the lib (option B). Read in the develified lib for this:
- 0x1514a64 is the Settings screen's widget setup (`x19` = screen, `x30`
  saved at its start). Each widget is found with the screen's vtable +0x28
  `(screen, id, 0, 0)`; nested widgets are found too (the button sits in
  `CLOUDCELL_ROW`). 0x1514b50 `ldr x8, [x19]`, 0x1514b54 `str x0,
  [x19, #0x2a8]` (the button), then 0x1514b60 `ldr x8, [x8, #0x28]` uses
  `x8` again: the hook replaces the `str` with a `bl` and returns with
  `x8` = vtable.
- The popup casts its labels with `__dynamic_cast` from typeinfo GOT
  0x1f6dc98 (`12GuiComponent`) to 0x1f6dd48 (`8GuiLabel`, a
  single-inheritance typeinfo whose base is `GuiComponent`, so no pointer
  adjustment); `btn` does the same.
- `SetText` 0x10d5f38: if label+0x2da (`forceUppercase`) is set it
  upper-cases the text first (0x10d5f84), so the mixed-case title string
  can be reused. If label+0x341 is clear it compares with the current
  text (0x10d6158) and returns without taking the string when nothing
  changed; otherwise the string is moved into label+0x280 and the source
  zeroed. So the caller frees only in that one case.

Code: 38 instructions (152 bytes) with the type check. No single free area
of that size: split over the two free parts of the `.text` padding after
0x1ac0b38 (`tables/lib-code-caves.csv`): 0x1ac0be8..0x1ac0c40 (all 88
bytes, ends with `b` to the second part) and 0x1ac0fac..0x1ac0ff0 (68 of
84). Left free there: 4 at 0x1ac0b3c, 16 at 0x1ac0ff0. Sites and words:
`docs/details/leaderboard-username-details.md`. Not built, not tested in
game.

### Behaviour to expect (from the code, untested)

- Popup opens: title "Change username (restart required)" (if chosen),
  empty box, red "Invalid username..." line (empty = invalid, as today).
- Typing: the red line stays until the name has 3 valid characters, comes
  back on any character outside the set or past 16.
- Confirm on an invalid name: popup stays open (as the develified empty case).
- Other text-entry popups (promo code if restored, Facebook name, team
  tag): unchanged.

## 10. The player's own name in game: "Guest" and `prr:NNNN` (issue #156, 2026-11-02)

Static analysis of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).
Nothing patched or built. Builds on `analysis/social-login.md` §5.3.

### The getter

`cc::social::MemberManager` (vtable 0x1f634b0) vfunc 0x30, **0x1caf450**,
returns the player's display name as a `std::string` (result in `x8`).
`m` = member data `[this+0x10]`; it holds 14 network entries of 0x60
bytes (index = social network type, 9 skipped), entry strings at +0x20,
+0x38, +0x50, +0x68.

| Case | Returns |
|---|---|
| `m` null | game string **14601** via `[[GOT 0x1f6d5d0]]` vfunc 0x40, then vfunc 0x28 (`w1 = 0x3909`): **"Guest"** (inferred: the only "Guest" text is cc `.rodata` 0x427721, no direct reference, so it is reached by id) |
| `[m+0x584] >= 0` | the string at `m+0x5a0` if not empty, else "Guest" |
| `[m+0x584] < 0`, member id `[m] != 1` | entry `[m+0x580]` (the current network, set by vfunc 0x40 0x1caf3ec) **+0x38** if not empty |
| then | the first non-empty entry **+0x38** in the network order list `app+0x128`, else "Guest" |

### Where the entries come from: 0x1cae4ec

`0x1cae4ec(this, type)` copies one social network's user into entry
`type` (called for social event 12 through 0x1caf33c / 0x1caf394, and for
types 3, 0, 12, 6, 1, 13 by 0x1cae3ec). It gets the network's
`ISocialManager` (`[app+0x28]` vfunc 0x60) and reads its four strings
(for Facebook, vtable 0x1f616f0, base = manager +0x88):

| `ISocialManager` vfunc | Field | Facebook manager | Member entry | With `rr3_prr_social.py` |
|---|---|---|---|---|
| 0x68 (0x1c7fe60) | base+0x08 | +0x90 authenticator | +0x20 | `"prr"` |
| 0x50 (0x1c7fc38) | base+0x20 | +0xa8 id | **+0x38** | **`"prr:<member>"`** |
| 0x58 (0x1c7fcf0) | base+0x38 | +0xc0 name | +0x50 | leaderboard username |
| 0x60 (0x1c7fda8) | base+0x50 | +0xd8 token | +0x68 | `""` |

**So the getter's fallback shows a network's user *id*, not its name.**
That is what Tom sees on b48 (2026-11-02): online, after the first reply,
`prr-social` sets the Facebook user and TSM shows **`prr:NNNN`**; offline
no reply comes, nothing is set and it shows **"Guest"**. This answers
the handoff's question 6: the fallback does reach the Facebook slot, but
it reads the id. Option (a) (waiting for #220) would not fix it.

### Patch point for `rr3_username.py` v5 (Tom chose (b), 2026-11-02)

- **Hook the getter's entry** 0x1caf450 (`sub sp, sp, #0x70`) with
  `b cave`. The cave reads `files/doc/leaderboard_username.dat` (the same
  reader as `name_hdr`). If it holds a valid name, write it to the
  `std::string` at `x8` and return. Otherwise run the replaced `sub` and
  go back to 0x1caf454. This covers every caller of vfunc 0x30, works
  offline, and doesn't touch member data.
- **Rejected: writing `m+0x5a0` / `m+0x584`.** `+0x584` also selects
  the entry that 0x1caf7a8 (vfunc 0x58) compares with `+0x588` (a
  member-changed check), and `ResolveMemberConflict` 0x1cfdd24 and the
  loader also write it. The hook leaves all of that alone.
- `tools/rr3_patch_sites.py find 0x1caf450 0x1caf454`: free. The cave at
  0x1583704 (debug function) has 856 bytes free from 0x1584350.
- **Done in v5 (2026-11-02):** no cache. `.text` is not writable and no
  data cave is listed, so `name_get` reads the file on each call. Whether
  the getter runs often enough for that to matter is untested.
- **No name set:** the hook falls through, so `prr:NNNN` online and
  "Guest" offline stay. Tom decided "Guest" when no name is set; making
  the online case "Guest" too would need the fallback changed (not
  designed).

### The username button with no connection

`name_set` only writes the file (`fopen`/`fwrite`, `tools/asm/rr3_username.s`).
Nothing in it needs the server, so the button works offline. The new name
reaches the server in the request header from the next start that has a
connection. With v5 reading the same file, the in-game name would change
offline too.

### Not traced

- The callers of vfunc 0x30 other than the OMP name (0x135e944).
  Calls go through the vtable, so there are no direct references.
- Where id 14601 maps to the "Guest" string.

## 11. Duplicate names (issue #178, 2026-11-09)

Static reading of `rr3_cc_server.py` v5.73, `rr3_cc_blob.py` and
`rr3_username.py` v5. No box data read, nothing tested.

### What happens today

- **The phone:** the popup is offline. `name_ok` checks the rules only
  and `name_set` writes `files/doc/leaderboard_username.dat`. No
  request is sent when a name is set. From the next game start, every
  sync request carries `rrname:<name>` in its header (section 3).
- **The server:** `rr3_cc_blob.header()` keeps the name only if it
  passes `USERNAME_RE` (`[A-Za-z0-9_.!?~+*#-]{3,16}`, case kept).
  Anything else is read as "". `Times.set_username()` stores it in
  `--usernames` **by player key**, and an empty value deletes the entry.
  Nothing compares names across players.
- **Who wins:** both. Two players with the same name each keep it.
  `display_name(key)` resolves a name from the key: `--names` first, then
  the username, then `--name`, then `Racer` + the last 4 characters.
- **Nothing is looked up by name.** Leaderboard rows, ghosts, "beat your
  time" mail, OMP invites, the `rr3_mp_server.py` roster (through the
  member id from message 29), friend requests (POST body `member`), and
  the site's player pages (`pid`) all go by member id or player key. A
  duplicate can't route a mail, ghost, invite or friend request to the
  wrong player, and no crash path was found.
- **What players see:** two rows with the same name, on the leaderboard
  and in the site's friends search and player search (substring match;
  results carry the member or `pid`, which the site may not show). A
  ghost, mail or invite from the other player carries the same name.
  **The risk is impersonation and confusion, not a mix-up of data.**
- **The player's own phone** (v5, section 10) shows the name from its
  own file, whatever the server keeps.

### Case, spaces, team tag

- `Tom` and `tom` are different names today. The server keeps case and
  compares nothing.
- Spaces can't reach the server: the popup drops leading and trailing
  spaces, and the rules forbid spaces inside a name. A header name with a
  space fails `USERNAME_RE` and clears the stored name.
- No player-chosen name can equal `Racer NNNN`, `Racer` with a space
  and digits, because a name can't contain a space.
- `--names` (admin) values take priority and are not checked against
  usernames, or against each other.
- The team tag (row `s5`) is the server's one `--tag` for every row; it
  isn't per player. The password-flag fix (#110) only changes how the
  keyboard filters text. Neither one affects duplicates.

### Can the game refuse a taken name?

**Not with the current design.** The red "Invalid username" line and the
refused confirm come from `chk` + `name_ok` inside the popup, with no
network involved. The server first sees the name at the next game start,
in a header, and **no reply** goes back to the popup. A sync reply is
tied to its subsyncs, not to the name. So no reply code can keep the
popup open. A lib-side check would need the phone to fetch the list of
taken names (#178 option 3, a network call from the popup). Not
proposed.

Places where a player could see a refusal (inferred, untested):
- **The leaderboard**: rows come from the server (`s1`), so the player's
  own row would show the server's name. Unknown whether the game swaps in
  the player's own name for their own row.
- **The PRR site**: a logged-in player's `me` answer could carry
  "your name is taken" text. Server only, and the site already shows the
  player's name.
- Interstitials (#178 lead): not researched.

### Duplicates already on the box

Count them without printing keys or phone ids. Read-only; run on the box
with the server's `--usernames` and `--names` paths:

```sh
python3 -I -c 'import json,sys,collections as C
u=json.load(open(sys.argv[1])); c=C.Counter(v.lower() for v in u.values())
print(len(u),"usernames,",sum(n>1 for n in c.values()),"duplicated (case-insensitive)")
for k,n in sorted(c.items()):
    if n>1: print(n,k)' USERNAMES.json
python3 -I -c 'import json,sys
u=json.load(open(sys.argv[1])); a=json.load(open(sys.argv[2]))
s={str(v).lower() for v in a.values()}
print(sorted({v for v in u.values() if v.lower() in s}))' USERNAMES.json NAMES.json
```

The first command prints counts and the duplicated names. The second
prints in-game names that match an admin `--names` value. Neither prints
any key.

## Decided (issue #82)

Implemented as `tools/rr3_username.py` (v1 PR #85, v2 PR #87), both
confirmed in game 2026-10-19. Name rules: 3..16 characters of
`A-Z a-z 0-9 _ - .`, empty input clears the name (not reachable from the
popup, found 2026-10-20: #104, #111). The promo heading stays,
there is no prefill, and the name applies from the next launch. A new tool
that requires `nosales`, with its sites in `tables/lib-patch-sites.csv`.

## Open questions / untested

- Heading: today "Enter your code:"; our own text needs only the key
  pointer changed (section 9).
- Prefill the popup with the current name (needs a buffer that outlives the
  popup setup; not designed).
- Rebuild the header right away (unlocked call) instead of at next launch,
  and how the public build tells players to restart.
- Bit 30 (#114, answered): a game-mode feature bit, on in normal play;
  only special debug-menu game modes turn it off. What their vtable +0x140
  shows was not read.
- Section 7 (issue #104): whether an empty confirm really keeps the popup
  open, and whether develified's promo popup shows the red line too (not tested).
- Section 8: SetText's copy branch 0x10d6158 (not read). Wording and fit
  are settled (text decided; fit by reasoning, confirmed by the first test).
- How the popup is closed without a name: `BTN_BACK` (#113). Android Back
  sends an empty Done, refused only if the last update was invalid; after a
  valid name it may clear the name (section 9, untested): #112.
- Section 9: the button text is set from the lib in v4 (#162); the
  `name_ok` squeeze is solved in v3.
- `.gui` layout format: #113.
