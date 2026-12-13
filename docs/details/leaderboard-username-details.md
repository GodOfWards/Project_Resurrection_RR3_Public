# Leaderboard username from the ENTER RACING CODE button (details)

Summary: [../leaderboard-username.md](../leaderboard-username.md). Research
notes: [`analysis/leaderboard-username.md`](../../analysis/leaderboard-username.md).
Tool: `tools/rr3_username.py` (version 5; v1–v4 confirmed in game, v4 on
b48 2026-11-02; v5 confirmed on b50 2026-11-03, #156), code
`tools/asm/rr3_username.s`. v4 = v3 + the Settings button text (section 1,
"Settings button text").

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Addresses are ELF virtual addresses; in `.text` they equal the file offset.
Ghidra shows them + 0x100000.

## 1. How the button reaches our code

The ENTER RACING CODE event (`0x51f1bc4c`, dispatcher 0x1515d1c) builds a
libc++ `std::function<void(const char*)>` on the stack and opens the game's
text-entry popup (0x1511ed8) with it. The function object holds a pointer
to member function (address at +0x08, adjust 0 at +0x10) and the screen
object (+0x18). When the player confirms, the popup (0xee9360) calls it,
and the call ends as `target(screen, text)`.

The patch changes only where the target address comes from:

| Address | Develified | Patched |
|---|---|---|
| 0x1516438 | `90005329` `adrp x9, 0x1f7a000` | `B0FFC8C9` `adrp x9, 0xe2f000` |
| 0x151643c | `F9471D29` `ldr x9, [x9, #0xe38]` (GOT: promo handler 0x1516b1c) | `91124129` `add x9, x9, #0x490` (name_set) |

The 32-character default limit, the GOT, the function-object vtable and
the promo handler are unchanged. v1 and v2 also keep the heading
(`GAMETEXT_PROMO_ENTRY_HEADING`, "Enter your code:"); v3 changes it (below).

### Popup title (version 3)

The heading key is passed through the game text lookup 0x10aa8c8, which
returns the key itself when it is not a key; the popup copies the result
(0xee988c) into its `LBL_HEADING`. v3 points `x0` at our own string in the
`chk` cave, so the title reads **"Change username (restart required)"**
in every language:

| Address | Develified | Version 3 |
|---|---|---|
| 0x1516440 | `D0FF7C00` `adrp x0, 0x498000` | `B0FFDC20` `adrp x0, 0x109b000` |
| 0x151644c | `91046C00` `add x0, x0, #0x11b` | `911A3000` `add x0, x0, #0x68c` (0x109b68c, the title) |

### Settings button text (version 4, issue #162)

The button's text is not set by the lib: it comes from the layout
`SettingsMenu.gui` (child `GuiLabel` id 0x51F1BC4D of the `ImageButton`
0x51F1BC4C, `text="GAMETEXT_ENTER_PROMO_CODE"`, `forceUppercase`, auto-fit;
`analysis/leaderboard-username.md` section 9). v4 sets it from the lib
when the Settings screen finds its widgets (0x1514a64, `x19` = screen):

| Address | Develified (v1..v3) | Version 4 |
|---|---|---|
| 0x1514b54 | `F9015660` `str x0, [x19, #0x2a8]` (keeps the button) | `9416B025` `bl 0x1ac0be8` (btn) |

`btn` (0x1ac0be8, continued at 0x1ac0fac; both zero before):
1. Runs the replaced `str x0, [x19, #0x2a8]`.
2. Finds widget 0x51F1BC4D the way the screen finds the button: screen
   vtable +0x28 `(screen, id, 0, 0)`. None: done.
3. `__dynamic_cast` (0x1e17c80) from `GuiComponent` (GOT 0x1f6dc98) to
   `GuiLabel` (GOT 0x1f6dd48), as the popup does for its labels; not a
   `GuiLabel`: done. (`GuiLabel` has `GuiComponent` as its only base, so
   the pointer does not move.)
4. Builds a `std::string` from the v3 title string (0x109b68c,
   "Change username (restart required)") with `assign` 0x15da06c (34
   characters: a heap string).
5. `SetText` 0x10d5f38 (label, string, the label's own format bytes
   +0x240..0x242). With `forceUppercase` (label+0x2da) SetText upper-cases
   the text first (0x10d5f84), so the button shows **CHANGE USERNAME
   (RESTART REQUIRED)**. SetText moves the string into the label; only
   when the label already shows the same text (0x10d6158) does it keep
   nothing, and then `btn` frees the string (`operator delete`).
6. Returns with `x8` = the screen's vtable, as the next instruction
   (0x1514b60 `ldr x8, [x8, #0x28]`) expects. The setup function saved
   `x30` at its start, so the `bl` is safe.

The text is English in every language, like the popup title.

### Keyboard mode (version 2)

The popup create call (0x1511ed8) passes three keyboard flags in `w5`, `w6`,
`w7`, which reach the Java side as
`MainActivity.showKeyboardInput(ptr, maxLen, uppercaseOnly, alphaNumericOnly,
bPassword, text)` (`classes2.dex` of `develified.apk`). The promo popup passes
0, 0, 1: password mode. In Java, `bPassword` removes every character matching
`[^a-zA-Z0-9\s]` from the text and gives the text box input type 129
(password), which is why typing `-` dropped back to the letters. Version 2
turns the flag off:

| Address | Develified (and v1) | Version 2 |
|---|---|---|
| 0x151646c | `52800027` `mov w7, #1` | `52800007` `mov w7, #0` |

Without the flag Java only removes characters outside its Unicode filter
(`[^\u0000-\u1FFF\u2C00-\uD7FF\uF900-\uFAFF]`); `name_set` still accepts only
`A-Z a-z 0-9 _ - .`. Java creates its text box and its text listener once
per game start and reuses them (`MainActivity$16.run`, only when
`m_keyboardView` is null). Both the password input type and the
`bPassword` filter come from that first popup (the listener reads
`val$bPassword` of the first call; checked in `classes2.dex` 2026-10-20).
So if a password popup was the first opened in a game start, `-` `_` `.`
are still removed until the game restarts (from the code, untested).
The only other popup with `bPassword` is the Race Teams team tag editor
(0xeaf904); v3 turns it off there too (#110), so no popup of a game start
sets the password mode:

| Address | Develified (v1, v2) | Version 3 |
|---|---|---|
| 0xeaf8fc | `52800027` `mov w7, #1` | `52800007` `mov w7, #0` |

The team tag popup keeps `alphaNumericOnly` and `uppercaseOnly` (both 1),
so its own text is still filtered the same way.
`alphaNumericOnly`, `uppercaseOnly` and the max length follow each call.

### The popup's own empty-name check (issue #104)

Found 2026-10-20 in the develified lib, not tested. The popup created by 0x1511ed8
loads `TextEntryPopup.xml` (on the phone:
`files/.depot/gui/processed/TextEntryPopup.gui`, encrypted;
`TextEntryPopupLarge.xml` when `w3` is 1; ours
passes 0) and keeps three labels: `LBL_DISPLAY_TEXT` (+0x3a0), `LBL_HEADING`
and `LBL_INVALID_USERNAME` (+0x3b0, hidden at creation). The red text on
that label is `GAMETEXT_INVALID_NAME` = "Invalid username. Please try a
different name." (set by the layout; the key is not in the lib).

| Address | What it does |
|---|---|
| 0xee9480 | `Java_..._MainActivity_onKeyboardInputUpdate(env, cls, text, popup)`: each text change from Java |
| 0xee94f4 | the check: `valid` = text not empty and not all spaces. `LBL_INVALID_USERNAME` visible = not `valid`. `valid` kept in a global (GOT 0x1f72e70) |
| 0xee9190 | `Java_..._MainActivity_onKeyboardInputDone`: if `valid`, calls the submit 0xee9360 (our `name_set`); otherwise `hideKeyboardInput` then `showKeyboardInput` again with the same text (popup stays open) |
| popup+0x428 | flags byte. Bit 0 = `w5` (uppercase only), bit 1 = `w6` (alphanumeric only), bit 2 = also run the profanity filter (`prof.dat`, 0x131740c / 0x1318400), bit 3 = skip the empty/space test. 0x1511ed8 never sets bits 2 and 3 |

So the red line shows on an empty box on develified, v1 and v2 alike (`w7`, the
v2 change, is not part of the check). `onKeyboardInputDone` does not check
the text again: it trusts the global from the last update. So with v1/v2,
Android Back (which sends an empty Done without an update) after a valid
name was typed reaches `name_set` with "", and v1/v2 save "no name" (from
the code, untested). Full notes: `analysis/leaderboard-username.md`
sections 7 and 9.

### Our name rules in the popup (version 3)

v3 replaces the start of the empty/all-space test with a branch to `chk`
(0x109b634):

| Address | Develified (v1, v2) | Version 3 |
|---|---|---|
| 0xee962c | `39400288` `ldrb w8, [x20]` | `1406C802` `b 0x109b634` (chk) |

At 0xee962c `x19` is the popup, `x20` the text (`std::string *`), `w21` the
"valid" result so far. `chk`:
1. Is the popup ours? popup+0x3e0 points to the popup's copy of the create
   callback. Ours is the `std::function` `__func` type (vtable = GOT
   0x1f7ae30 + 0x10, as 0x1516430 builds it) with `name_set` (0xe2f490)
   as its target at +0x08. Anything else: run `ldrb w8, [x20]` and go
   back to 0xee9630 (the develified test).
2. Ours: take the text (libc++: bit 0 of byte 0 set = long string, data
   pointer at +0x10; else data at +1), `w21 &= name_ok(text)`, go to
   0xee96d4 (show/hide the red label, store the global).

So for our popup the red "Invalid username" line shows exactly while the
text breaks our rules, and confirm is refused (popup stays open) for any
name `name_set` would refuse. Other popups (Facebook name, team tag) keep
the develified test. Nothing is written to the popup; the flags byte is
untouched.

### The player's own name (version 5, issue #156)

`cc::social::MemberManager` (vtable 0x1f634b0) vfunc 0x30, 0x1caf450,
returns the player's display name (`x0` = manager, `x8` = result
`std::string`). The game: member data `+0x5a0` when `[+0x584] >= 0`,
else a social network entry's `+0x38` (the network's user **id**, copied by
0x1cae4ec), else game string 14601 "Guest"
(`analysis/leaderboard-username.md` section 10).

| Address | Develified | v5 |
|---|---|---|
| 0x1caf450 | `d101c3ff` `sub sp, sp, #0x70` | `17e353c0` `b 0x1584350` |
| 0x1584350..0x1584450 | dead physics-state compare (64 words) | `name_get` (53 words) + zeros |

`name_get` (`tools/asm/rr3_username.s`, `.cave5`):

1. Saves `x29`, `x30`, `x0`, `x8` (frame 0x150), builds the file path
   with `make_path` (0xe2f5f4) and reads 28 bytes (`fopen` "r", `fread`,
   `fclose`).
2. Same checks as `name_hdr`: 28 bytes read, magic `"RRUN"`, version
   >= 1, length 3..16. Fails -> step 4.
3. Writes the result as a libc++ short string at the saved `x8`: 24 bytes
   zeroed, byte 0 = length << 1, the name from byte 1. Returns to the
   caller (`ret`).
4. Restores `x0`, `x8`, `x29`, `x30`, runs `sub sp, sp, #0x70` and
   `b 0x1caf454`: the game's getter runs as before.

`x19`..`x28` are not touched. The file is read on each call: `.text` is
not writable and no data cave is listed, so nothing is cached.

## 2. name_ok and name_set (0xe2f620, 0xe2f490)

`name_ok` (v3) is the one rule routine, used by `name_set` and `chk`, so
the popup and the save can't disagree. Leaf, `x0` = C string, uses only
`x0`, `x9`..`x16`. One pass:
1. Skip spaces at the start (`x9` = first kept character).
2. For each character: a space is skipped; any other character must come
   right after the last kept one (else there was a space inside: refused),
   must be below 0x80, and its bit must be set in a 128-bit mask (two
   64-bit words, bit = character mod 64, picked by bit 6 of the
   character): `! # * + - . 0-9 ?` and `A-Z _ a-z ~`.
3. Length = end of the last kept character − start: valid if 3..16
   (`w0` = 1, `x12` = length), else `w0` = 0.

`name_set` (0xe2f490). Arguments: `x0` screen (unused), `x1` typed text.

1. Null text (the popup's own back button): return.
2. `name_ok` refuses it (empty or all spaces too): return, the file is not
   touched. v1/v2 saved "no name" for empty text, which Android Back could
   reach; v3 keeps the old name (#104). Clearing stays doc only (#111).
3. Copy the name, build the 28-byte record and write it to
   `<doc dir>leaderboard_username.dat` (doc dir getter 0x12a57f0, `snprintf`,
   `fopen(..., "w")`, `fwrite`, `fclose`).

v1/v2 had the rules inline in `name_set`: `A-Z a-z 0-9 _ - .` only.

File format (little-endian, 28 bytes):

| Offset | Value |
|---|---|
| +0 | `RRUN` |
| +4 | version, 1 |
| +8 | name length, 0 = no name |
| +12 | name, 16 bytes, zero padded |

`rr3_username.py show FILE` prints a file; `rr3_username.py write FILE NAME`
makes one (for tests; `""` = no name).

## 3. Sending the name (name_hdr, v3 0xe2f528, v1/v2 0xe2f5b0)

Every Cloudcell sync request starts with a header the game builds once per
game start (writer 0x1d04438, cached at 0x1fc7240; format:
[cloudcell-sync-format.md](cloudcell-sync-format.md)). After the device
strings the writer asks the auth manager for the auth block:

| Address | Develified | Patched |
|---|---|---|
| 0x1d04b80 | `F9400320` `ldr x0, [x25]` | v3: `17C4AA6A` `b 0xe2f528` (name_hdr); v1/v2: `17C4AA8C` `b 0xe2f5b0` |

name_hdr reads the file. If it is 28 bytes, starts with `RRUN`, has version
1 or more and a length of 3..16, it appends one more header string with the
game's blob append function 0x1cbdd28 (`x19` = header blob): `u32 7 + length`,
`rrname:`, the name. Then it runs `ldr x0, [x25]` and branches back to
0x1d04b84. With no valid file the header is byte-identical to develified.

The string goes before the auth block, so header offsets up to the device
strings don't move. Since the header is built once per game start, a new
name is sent from the next start (the game function 0x1d0346c can rebuild it
at once; not used yet).

## 4. Where the code lives

0xe2f490..0xe2f6cc (572 bytes; v3 uses 568: `name_set`, `name_hdr`,
`make_path`, `name_ok`, the strings and the mask) in SetupSaleCheats
(0xe2f2b4..0xe2f70c), after `rr3_debug_menu.py` parts `settings`
(0xe2f2b4..0xe2f40c) and `trim` (0xe2f40c..0xe2f490), before `settings@v2`'s
0xe2f6cc..0xe2f6f8. `rr3_debug_menu.py` part `nosales` (0xe278c0, the only
call of SetupSaleCheats -> nop) must be in the lib; `patch` refuses
otherwise.

v3 also uses 0x109b634..0x109b6af (123 of 144 bytes): `chk` (88) and the
title (35). This is a file loader with no callers (`analysis/gametext.md`;
no `b`/`bl` into it and no `adrp` of its page, `analysis/leaderboard-username.md`
section 8). v4 also uses 0x1ac0be8..0x1ac0c40 (88 bytes, all of that free
part) and 0x1ac0fac..0x1ac0ff0 (68 of 84), in the zero padding after the
`ret` at 0x1ac0b38 (`tables/lib-code-caves.csv`; `rr3_tt_laps.py` best and
`rr3_selector_times.py` use other parts of it). All sites are listed in
`tables/lib-patch-sites.csv` (`username-v1`..`username-v5`).

v5 also uses 0x1584350..0x1584450 (212 of 256 bytes, the rest zeros), its
own slice of the dead physics-state compare 0x1583704..0x15846a8
(`tables/lib-code-caves.csv`; `rr3_prr_secret.py`, `rr3_prr_login.py`,
`rr3_prr_social.py`, `rr3_debug_menu.py` trim@v2 and `rr3_omp.py` stock
use the slices before it). That cave requires nothing.

`patch` writes every site for the chosen version (develified bytes where that
version changes nothing), so any version can be written over any other;
`check` names the version found (1 to 5).

## 5. Server (`rr3_cc_server.py`, `rr3_cc_blob.py`)

- `rr3_cc_blob.header()` returns `username` from a header string starting
  with `rrname:`, only if it is 3..16 characters of
  `A-Z a-z 0-9 _ - . ! ? ~ + * #` (the v3 rules, server v5.8; before v5.8
  only `A-Z a-z 0-9 _ - .`, so a v3 name with the new symbols showed as
  `Racer NNNN`). The server checks again: the client value is the
  player's own choice.
- On every `--answer` request the server stores the username under the
  player key (HMAC of the Android id) in `--usernames`, or removes it when the
  request has none.
- Display name: `--names` > username > `--name` > `Racer` + last 4.
- **Taken names (v5.74, #178).** `Times.set_username()` calls
  `claim()` for the request's member id:
  - **Claims** (`--username-claims`): `{"claims": {"<name, lower case>":
    {"member", "name", "since"}}, "taken": {"<member>": "<name chosen>"}}`.
  - A **free name** (no claim; or the claim's member id no longer maps to
    a player key, e.g. after a member merge; and no other player's
    `--names` value matches it, case ignored) is claimed for the member.
  - A **held name** is stored in `--usernames` as `name (N)`: N >= 2, the
    smallest unused among the shown names, and kept while it stays unique.
    The member goes into `taken`, the request log line gets
    `(name X taken)`, and `GET /prr/api/me` adds `"name_taken": X`.
  - **Renaming or clearing** deletes the member's old claim straight away.
    Nothing is re-assigned for other players until their next request.
  - `--usernames` holds the **shown** name, so `rr3_mp_server.py`'s
    roster and `rr3_member_move.py` see the suffix with no change.
  - **First start** with no claims file: the file is built from
    `--usernames`, keys in member-id order (keys with no member id are
    skipped), and the start-up log prints
    `username claims built: N names, M shown with a suffix`.

- **Username history (v7.14, #1495).** `Times.set_username()` compares the
  shown name in `--usernames` before and after `claim()`. When it changed:
  - `record_rename()` appends one line to `--username-history` (default
    `data/rr3-username-history.jsonl`; `off` = none), opened in append
    mode, never rewritten:
    `{"member": N, "date": "2026-12-07T14:02:11Z", "from": "OldName", "to": "NewName", "chosen": "NewName"}`.
    `from`/`to` are the **shown** names (`""` = no name, so a first name
    is `"from": ""` and a cleared one `"to": ""`); `chosen` (what the
    player sent) only when it differs from `to` (a `Name (N)` case).
    `date` is UTC.
  - `member` is the member id after the link group swap: for a linked
    phone (#1098) the group's data member, as `--usernames` uses its data
    key. Never a player key or phone id.
  - The note `renamed Old -> New` (`(none)` for no name) joins the
    request's name note, so the sync log line reads e.g.
    `(name tom taken, renamed (none) -> tom (2))`.
  - **Seed:** when the file is missing at start (after the claims are
    loaded or built), one line per `--usernames` entry with a member id,
    member-id order: `{"member", "date": <the claim's since, or null when
    shown with a suffix or unclaimed>, "from": null, "to", "seed": true}`;
    the log prints `username history seeded: N name(s)`. The file is
    created even with no lines, so a restart reads it instead of seeding.
  - **Lookups** (`username_periods()`, `username_lookup()`): a member's
    lines become name periods `{"name", "from", "until" (null = still
    shown), "chosen"?}`; a name lookup returns every member with a period
    whose shown or chosen name matches, case ignored.
  - `GET /prr/api/admin/names?member=N` (admins, `--lb-admins`): `{"member",
    "name" (shown now), "history" (the lines), "names" (the periods),
    "data_member" (when linked)}`; 404 for an unknown member, 400 for a
    bad query. `?name=X`: `{"name", "members": [{"member", "name",
    "periods"}]}`. Non-admins get 403.
  - `--username-history-report` (read-only, then exit; reads only the
    history, `--members` and `--usernames`): no argument = every member
    with more than one name, most first; a member id = every line; a name
    = every member who showed it, with dates.
  - Not recorded: `--names` overrides (they are read in `display_name()`
    and never pass through `set_username()`), member moves (the history is
    keyed by member id, which a move keeps), the claims rebuild at first
    start of v5.74.
  - Assumed, Tom to confirm (#1495 open questions): staff only, kept
    forever with no cap per member, player renames only, no old backups
    folded in, no hold on a freed name. Each is one place in the code
    (the comment above `Times.load_history()`).

## 6. Checks done

Server v7.14 (#1495, username history, 2026-12-07, no build):
- `tools/tests/rr3_cc_username_test.py`: a line per shown-name change
  (first name, `Name (2)` with `chosen`, cleared, renamed back), nothing
  for the same name, the `renamed` log note, no player keys in the file,
  read back after a restart, the seed from `--usernames` (claim `since`,
  null with a suffix), a linked phone's rename on the data member, `GET
  admin/names` (403, 400, 404, by member, by name) and
  `--username-history-report`. The other `rr3_cc_*` tests pass.

Version 5 (2026-11-02, no build):
- `tools/asm/rr3_username.s` rebuilt with the build line: `.text`,
  `.cave2`..`.cave4` equal the v3/v4 words in the tool byte for byte.
- `patch --version 1..5` on develified + `nosales`; `check` names each;
  `--restore` over v5 gives develified; v5 + `rr3_prr_social.py` patch
  together and both `check`s name their version. 0x1caf450 disassembles
  to `b 0x1584350`.
- `tools/tests/rr3_username_test.py`: `name_get` returns the name as a
  short string (3, 6, 16 characters, every symbol) and returns to the
  caller with `sp`, `lr`, `x19`..`x28` as they were. With no file, no
  name, a wrong magic, a short file, version 0 or length 2 or 17 it
  leaves the result alone, restores `x0`, `x8` and `lr`, runs the `sub`
  (`sp` - 0x70) and stops at 0x1caf454.
- `rr3_patch_sites.py find` (free), `update` and `check`.

Version 4 (2026-10-26, no build):
- `patch --version 1|2|3|4` on develified + `nosales`; `check` names each; the
  v3 output is unchanged by v4; `--version 3` over a v4 lib gives the v3
  bytes; `--restore` over v4 gives back the input byte for byte.
- `tools/tests/rr3_username_test.py`: `btn` stores the button, asks for
  0x51F1BC4D with `(screen, id, 0, 0)`, casts with the two typeinfos,
  passes the title as a heap string and the label's format bytes, frees
  only when SetText kept nothing, skips a missing or non-label widget,
  returns with `x8` = vtable, registers, sp and lr restored.
- `rr3_patch_sites.py find` (all free), `update` and `check`.

Version 3 (2026-10-26, no build):
- `patch --version 1|2|3` on develified + `nosales`; `check` names each;
  `--version 1` over a v3 lib gives the v1 bytes; `--restore` over v3
  gives back the input byte for byte. Disassembly of the patched sites
  shows the instructions above.
- `tools/tests/rr3_username_test.py` (unicorn): `chk` on our popup with
  short and long strings, valid and invalid names (every symbol kept out,
  inner spaces, non-ASCII, 2 and 17 characters, empty), `w21` already 0;
  other popups (other target, other vtable, no callback) take the develified
  path with `w8` = the string's first byte and `w21` untouched;
  `name_set` v3 rules, empty text keeps the old name; `name_hdr`; and the
  v2 code with its old rules.
- `rr3_patch_sites.py update` and `check`: no overlaps.

Versions 1 and 2 (2026-10-19):

- `rr3_username.py patch` on b26 (md5 `2085e7b0...`) then `--restore` gives
  back the identical file; disassembly of the patched sites shows the
  instructions above. `--version 1` on b26 gives b27 byte for byte; `patch`
  on a v1 lib gives the same bytes as on b26.
- Version 1 confirmed in game (b28, 2026-10-19, name `thegame`); version 2
  confirmed the same day (name `the_game`, shown after a restart).
- `tools/tests/rr3_username_test.py` (unicorn emulator, game functions
  replaced by Python): valid, trimmed, too short/long, invalid characters,
  empty, null, wrong magic and short files; header output; registers, sp
  and lr restored.
- `tools/tests/rr3_cc_username_test.py`: made-up requests through
  `answer_for`, names shown, cleared, overridden by `--names`, kept across a
  restart.
- `rr3_patch_sites.py check`: no overlaps.

## 7. Not tested / assumptions

- Username history (v7.14, #1495): untested on the box. Assumes every
  rename passes through `set_username()` (the sync header's `rrname:`) and
  that member ids stay stable across a member move.

- The doc dir getter is safe from the thread that builds the header (it is
  initialised long before the first sync; inferred).
- Before the popup the game checks feature 30 of its game-mode feature set
  (0xcfea60). It is on in normal play; only special game modes chosen in
  EA's full debug menu (demo, kiosk, eSports) turn it off, and then the
  button does not open the popup (#114, from the code;
  `analysis/leaderboard-username.md` section 1, "Bit 30").
- No other server in use reads the header at fixed offsets after the
  device strings.
- Version 5 was confirmed in game on b50 (Tom, 2026-11-03): TSM offline
  and online, OMP, a new name at once offline, no stutter. Not checked:
  the no-name fallback. Assumed before the test:
- Version 5 (confirmed in game on b50, 2026-11-03, #259): every screen that
  shows the player's own name gets it from 0x1caf450 (only the OMP name
  0x135e944 was traced; the calls go through the vtable); the getter is
  not called so often that one small file read per call matters (if it
  is, a cache needs a writable place, none listed yet); the getter is
  safe to call from any thread that reads the file.
- Versions 3 and 4 were confirmed in game on b48 (Tom, 2026-11-02): red
  line, Back keeps the name, title and button text fit, `- _ .` typeable.
  The notes below are what was assumed before.
- Version 3 (confirmed in game on b48, 2026-11-02): the title fits at about
  full size; the red line follows our rules while typing; a refused
  confirm keeps the popup open; Android Back after a valid name keeps the
  old name. Not covered by the b48 confirmation (#104 closing comment,
  CHANGELOG; noted 2026-11-06), still untested (#259): the team tag popup
  still works without the password flag (#110); the in-game font shows
  `! ? ~ + * #` and the leaderboard shows such a name.
- Version 4 (confirmed in game on b48, 2026-11-02): the button shows
  CHANGE USERNAME (RESTART REQUIRED) on one line at about 80..95 % of the
  size of its neighbours (auto-fit, inferred); the setup function runs
  each time the Settings screen is built, so the text is set every time;
  the button stays shown or hidden as before.
- Issue #104 (from the code, not tested): confirming an empty box keeps
  the popup open, so a name can't be cleared from the popup. The red line
  shows because Java sends the starting empty text once when the popup
  opens (`CheatView.begin` -> `setText` -> text listener; read in
  `classes2.dex`). The Back key always sends an empty Done
  (`CheatView$CheatEditText.onKeyPreIme`), which native refuses too.
  Follow-ups: clearing #111, closing the popup #112, `.gui` format #113.
