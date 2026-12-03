# Player secret: what the lib offers for a website login code (research, 2026-10-27)

> **Superseded (2026-11-04):** "nothing designed or coded" below is history: `rr3_prr_secret.py` and `rr3_prr_login.py` (issue #220, `docs/prr-secret.md`, `docs/prr-login.md`) implement this and work in game (b48, 2026-11-03).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues: #163 (website login), #186 (identity link code). Develified lib
(md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis with
`llvm-objdump` / `llvm-readelf`; the HMAC function was also run in an
emulator (unicorn). Sections 3–10 added the same day (display, code
cave, https, in-game browser, notifications, member id, menu entry). Nothing tested in game, nothing designed or coded.

## The idea (Tom, 2026-10-27)

A lib patch makes a random secret on the phone the first time the game
talks to our server, keeps it in a file of ours in `files/doc/` (not the
save), and the player can show it in game (reused button or debug entry)
to log in on the website. It should expire, like two-step verification
codes. The phone makes it, not the server: the phone → server path
already exists (`rr3_username.py` adds `rrname:` to every request header,
`docs/details/leaderboard-username-details.md`), a server → phone path
for free data does not (#178).

Questions: a random source, a hash or HMAC in the lib, a way to
show our own text, code cave space, https.

## 1. Random source: yes

| What | Address | Notes |
|---|---|---|
| `syscall@plt` | 0x1e19950 | `syscall(278, buf, len, 0)` = Linux `getrandom`. The lib's own OpenSSL calls it this way at 0x1c531e0 as the fallback when `getentropy` is missing |
| `getentropy@plt` | 0x1e19a00 | **weak** import (null on old Android); OpenSSL checks the GOT entry first (0x1c531a8). A patch should not call it unchecked |
| `fopen@plt` / `fread@plt` / `fclose@plt` | 0x1e17ce0 / 0x1e17ea0 / 0x1e17cf0 | `/dev/urandom` also works; the string is already in `.rodata` at 0x3e3d50 (used by `std::random_device`) |
| `rand@plt`, `srand@plt` | 0x1e18590, 0x1e19540 | not for secrets (predictable) |

Simplest for a patch: one `getrandom` through `syscall@plt`, no file to
open. Android kernels all have it (3.17+).

## 2. Hash / HMAC: yes, a plain HMAC-SHA256 function

The lib carries **OpenSSL 3.3.0** (static, stripped) and a small
self-contained HMAC-SHA256 from EA's `glucentralservices`
(`.../glucentralservices/src/crypto/hmac-sha256.cpp`, found through its
assert strings):

    0x163651c  hmac_sha256(out, data, data_len, key, key_len)

- `x0` out (32 bytes), `x1` data, `x2` data length, `x3` key, `x4` key
  length. Its asserts (`API check '%s' failed`, 0x16365xx): `out`,
  `data`, `key` non-null, `key_len <= 64`.
- Uses only its own SHA-256 helpers (0x1636824, 0x1636914, 0x1636990) and
  `memset@plt`: no object, no allocation, callable from a code cave.
- One caller in the game (0x16245a4, not traced).
- **Emulator check (2026-10-27):** run in unicorn on the develified lib,
  its output matches Python's `hmac.new(key, data, sha256)` for RFC 4231
  cases 1 and 2, a 64-byte key with 200 bytes of data, and an 8-byte
  counter. It is standard HMAC-SHA256.

So **time-based codes are possible on the phone**: code =
HMAC-SHA256(secret, `time() / period`) truncated to a few digits, as in
TOTP (RFC 6238 allows SHA-256). `time@plt` is 0x1e17c70. The phone's
system clock is used, not the game's server time (#197, debug menu
override); the server should accept the previous and next period too.

What this changes for the design (to decide in #163):

- The secret is never shown. The player shows and types only the short
  code, which dies after one period. (Decided 2026-10-27: the phone sends
  the secret at every game start and the server keeps the first one;
  #163.)
- With codes, a secret that changes at every game start is not needed.

## 3. Showing our own text: yes, two ways

**a. In the debug menu button itself (preferred, fits "all in the debug
menu").** The debug menu refresh 0xe32728 rebuilds every button's text on
each refresh: it loops over the buttons (list at `menu+0x450`, index in
`x22`) and switches on the entry index through two jump tables of
halfword offsets (0x4d9566 for entries 0x15..0x13a, dispatch at 0xe32990;
0x4d97b2 for 0xba..0x128, dispatch at 0xe33080). Several entries already
add a live value: entry 0 "Debug Race Selector: " + ON/OFF (flag through
GOT 0x1f6e598, 0xe32a70), entries 0x15 and 0x19 a number with `%d`
(0x38c97f) from `[menu+0x538]`, "System|Toggle Framerate Cap - Capped: "
a state. The text is set with `GuiLabel::SetText` 0x10d5f38 (0xe34504).
So an entry reading **"Website code: 123456"** follows the game's own
pattern: tap = handler computes the code and calls the refresh, refresh =
the entry's case appends it. Each jump-table case is a halfword (target =
dispatch + 4 × offset, at most 256 KiB after the dispatch), so a case can't
reach a far cave directly; it needs a short branch near the refresh, or
the handler writes the text and the case is left alone. Not designed.

**b. A popup.** The text-entry popup (0x1511ed8) takes a heading that
goes through the text lookup 0x10aa8c8, which returns the string itself
when it is not a text key; `rr3_username.py` v3 already shows its own
title this way (`docs/details/leaderboard-username-details.md`).

Which entry: see §10 (2026-10-27): **"AI|Placeholder" (entry 50)**.

## 4. Code cave: yes, one dead function of 4004 bytes

`tools/rr3_patch_sites.py caves` (2026-10-27): the tracked caves have
only 12 + 20 + 20 + 120 + 80 + 120 + 80 bytes free. The patch needs more.
Rough size: secret (getrandom, hex, write file) ~60 instructions, header
string ~25 (as `rrname:`), code (read file, `time`, HMAC, digits, format)
~60, label/handler glue ~30, plus strings and buffers: **about 0.8–1 KiB**.

Scan for unreferenced functions (2026-10-27, develified lib): every FDE
in `.eh_frame` (84 636) checked for any `b`/`bl`/`b.cond`/`cbz`/`tbz`/`adr`
target, `adrp`+`add`/`ldr` target, `R_AARCH64_RELATIVE` addend or defined
dynamic symbol inside it from outside it; then only functions with **no
`adrp` of any of their pages** at all. Checks: the tracked dead loader
0x109b634 comes out dead, live functions (0xdc5b80, 0x163651c, 0xe2f2b4)
come out live. About 10 000 functions pass (1.3 MB; EA's lib keeps a lot
of unused code).

Best fit found:

| Range | Size | What it is |
|---|---|---|
| **0x1583704..0x15846a8** | 4004 | a debug compare of two physics states: prints "m_g not equal.", "m_NewPos not equal.", "m_Vel not equal." ... through 0x109fa18 |

Full check (2026-10-27, Tom's go-ahead): no `b`/`bl`/`b.cond`/`cbz`/
`tbz`/`adr`/`ldr`-literal to or into it, no `adrp` of its pages
(0x1583000, 0x1584000), no relocation of any type, symbol or 8-byte data
value pointing into it; the function before it ends in `ret` at
0x1583700, its last instruction is a `b` back into itself. **Added to
`tables/lib-code-caves.csv`** (`rr3_patch_sites.py check` and its test
pass). Other large candidates (0xfec9c4 "Benchmark45_75" tables, 5288
bytes; 0x1d4e6c4 hardware profile, 4480) were not checked further.

## 5. https is already possible

`rr3_cc_local.py`: the request constructor 0x1c754a0 uses https when the
port is 443; any other port gives http. So the plain http of the test
servers is a setup choice, not a lib limit: a server on 443 with a
certificate Android trusts (`docs/community-leaderboard-server.md`)
keeps the secret off the network in clear text, with no lib change.

## 6. `hmac_sha256` on its own

Besides its SHA-256 helpers it only reads constant tables in `.rodata`
(0x388000 page, 0x535000 page) and `stderr` (GOT 0x1f7b620, only for a
failed assert). No global state: safe to call from a cave. Its one game
caller (0x16245a4) was not needed.

## 7. The in-game browser (Tom's screenshots, 2026-10-27)

The debug menu's **Web Browser** category has "F1 Signup / Internal
Browser" and "F1 Signup / External Browser". The internal one opens the
page inside the game, with a title bar ("Placeholder Title") and a close
button.

| Function | What | Callers |
|---|---|---|
| **0x1cbcb14**(`const std::string& url`, `const std::string& title`) | opens the URL in the in-game web view | debug handler 0xe548c0 (F1 Signup Internal, URL `http://link.formula1.com/join/easignup` at 0x3ee646, title "Placeholder Title" built from 0x3c296f + 'e'), Community "Get Support" 0xd6d9e4 (`analysis/community-screen.md`), 0x14cae98 (not traced) |
| **0x1cbc61c**(`const std::string& url`) | opens the URL outside the game (phone's browser) | debug handler 0xe54a00 (F1 Signup External), the Community link buttons (0xd6d920), 8 more |

Both take ordinary `std::string`s, so a cave can call them with a URL it
builds. For #163 this means the phone can **open our website already
carrying the login**: e.g. `https://SITE/login?c=<code>&h=<handle>`, with
the code from §2 and a handle the server can match (the member id, or a
short HMAC of the secret, so no member id lookup is needed in the lib).
The player taps one entry and is logged in, with no typing; friend
requests could then be handled on that page inside the game. Not
designed: the URL format, whether the web view keeps cookies between
openings, and whether Android shows the page when the site needs
JavaScript (not checked).

## 8. Notifications: the text is not hard-coded

The debug menu's **Notifications** entries (Add / Remove Dummy
Notification, Show Notifications, Schedule, Request Permission, ...) test
Android local notifications. The path:

- **0x12bb488**(`int id`, `const char* msg`, `int delay_s`, `int`,
  `const char*`) → 0x12abde0 `LocalNotificationsCenterJNI::
  ScheduleLocalNotification` (log "id:%d delay:%lldsec msg:%s") → Java
  `com/firemint/realracing/LocalNotificationsCenter.showNotification
  (ILjava/lang/String;JLjava/lang/String;)V`. The message is made into a
  Java string with `NewStringUTF`: **any text works**.
- The game itself posts one with formatted text and no delay: the asset
  download progress (0xbebed4: id 2, delay 0, text from `%s %u / %u MB
  (%.1f%%)`). The other caller is the local notifications manager
  (0x1176380, near the "Local Notifications" string).
- Android 13+ needs the notification permission (the debug menu has
  "Request Permission").

For #163 open question 4: a "friend request" notification while the game
runs is possible with our own text. The text still has to come from the
server: the mail sender name (#178) is the only free text we have, so a
hook in the mail reader could post "<name> sent you a friend request".
Not designed. Push while the game is closed is still EA's Firebase.

## 9. The phone's own member id (2026-10-27)

The Cloudcell reply reader 0x1cfb784 (`LegacyManager`, reply header field
3, `docs/details/cloudcell-sync-format.md`) reads the member id and, when
it changed, logs "CC: Member changed [Member Id: %d]" (0x3f4366) and
stores it as the first u32 of an object it gets this way:

    x8 = [[GOT 0x1f6d5d0]]          ; global at 0x1fc6e98
    x0 = [x8 + 0x28]
    x0 = x0->vfunc(+0x80)()
    x0 = x0->vfunc(+0x20)()
    member id = u32 [x0]

The game reads it back with the same chain wherever it needs it, e.g. the
Settings screen's Cloudcell ID (0x10a3b34..0x10a3b5c, then 0x1519490,
which hides the label when the id equals the constant 1 at 0x600f30), and
0x10a48b0. About ten instructions in a cave. Before the first reply of a
game start it holds whatever the game had (1 = "no member"); the patch
should refuse to open the site then (no reply yet, or no server).

## 10. Which debug menu entry (2026-10-27)

**The label list, read by running `_INIT_48` (0xe19598) in an emulator**
(unicorn, `_Znwm`/`memset`/`memcpy` stubbed, `R_AARCH64_RELATIVE` applied):
the 317 `std::string` labels at 0x1f9d6d8 now match `analysis/debug-menu.md`
(entry 15 = "Character|Unlock + Own Everything"). My first list was off by
one because some labels are built from immediates, with no string to find.

Entries whose handler (table 0x1e78b70, 16 bytes each, pointer through an
`R_AARCH64_RELATIVE` relocation) is a bare `ret`:

| Entry | Label | Handler |
|---|---|---|
| 32 | Character\|Simulate failed VIP purchase | 0xa754d4 |
| 37 | Character\|Export Save Size Breakdown | 0xa67890 |
| 44 | Career\|Tutorial\|Placeholder | 0xe3d730 |
| **50** | **AI\|Placeholder** | 0xe3d730 |
| 57 | Championships\|Placeholder | 0xe3d730 |
| 100 | Assets\|UPDATE EVENTS | 0xa6e178 |
| 193 | System\|Memory Profile | 0xa6b190 |
| 221 | System\|Region: | 0xe3d734 (dynamic label) |
| 288 | RaceTeams\|Member Id | 0xa75508 |
| 301 | Uncommon\|Deprecated\|JOB DONE | 0xa6e2c8 |
| 302..305 | Uncommon\|Experiments\|Tango\|Create/Start/Stop/Destroy | 0xa753a0..0xa753ac |
| 306 | Uncommon\|Experiments\|NFC\|Open debug screen | 0xa7539c |

**First candidate: entry 50, "AI|Placeholder"** (not chosen, see below).

- The limited menu keeps every "AI|" label (`asm/rr3_debug_menu_filter.s`
  prefixes "AI|", "Character|", "Debug Race Selector"), so it shows in
  public builds **with no filter change** (#215).
- **Label:** built in `_INIT_48` at 0xe1a004..0xe1a02c: length 14 (`mov
  w26, #0x1c`), 14 bytes copied from `.rodata` 0x3fe939 "AI|Placeholder".
  Nothing else references 0x3fe939..0x3fe947, so a new 14-character label
  is a 14-byte `.rodata` change, e.g. "AI|PRR Website". Another length
  means changing the `mov` and the copy.
- **Handler:** 0xe3d730 is shared with entries 44 and 57, so the `ret`
  itself is not patched; entry 50's table slot (0x1e78b70 + 16 × 50 =
  0x1e78e90) gets a new `R_AARCH64_RELATIVE` addend in `.rela.dyn` (the
  addend, not the data word, is what the loader writes). Handlers are
  called with `x0` = the cheat screen.
- The handler: read the secret file, read the member id (§9), `time`,
  `hmac_sha256`, format the URL, call 0x1cbcb14(url, title) (§7). The URL
  is longer than 22 characters, so it needs a long-form `std::string`
  (heap via `_Znwm`, as 0xe548c0 does, or one pointing at a buffer the
  cave owns if 0x1cbcb14 only copies it: not checked).

**Chosen (Tom, 2026-10-27): the Web Browser category, "F1 Signup /
Internal Browser" pointed at our code.** These entries are not in the 317
array; they are added on their own:

| Entry | Label (`.rodata`) | Label used at | Handler (`std::function`) | vtable |
|---|---|---|---|---|
| F1 Signup Internal | 0x3a8f16 "Web Browser\|F1 Signup\nInternal Browser" | 0xe2e3c8 | 0xe548c0 | 0x1e7f9c0 (used at 0xe2e3e4, 0xe54898, 0xe548ac) |
| F1 Signup External | 0x3dcd12 "Web Browser\|F1 Signup\nExternal Browser" | 0xe2e4a4 | 0xe54a00 | 0x1e7fa40 |

- 0xe548c0 builds the URL `http://link.formula1.com/join/easignup`
  (0x3ee646, used only by these two handlers; 38 bytes copied, size 0x26
  from the shared constant at 0x389780) and the title "Placeholder Title",
  then calls 0x1cbcb14 (§7). Pointing its body at the cave changes only
  this entry.
- Rejected, simpler: swapping the URL only (38 characters, or patch the
  length) opens our site but logs no one in.
- **Both entries go through AddCheat 0xe266d8** (0xe2e42c and the same
  sequence after 0xe2e4f8: `x0` menu, `x1` label, `x2` a heap copy of the
  `std::function`, made by 0x14a0e78). The limited-menu filter hooks
  AddCheat, so today it **hides** them in public builds: the limited menu
  needs a "Web Browser" prefix (#215). A full-label prefix
  ("Web Browser|F1 Signup\nInternal") would show the Internal entry only.
- **Label:** 0xe2e3c0..0xe2e3ec copies a fixed 38 bytes from `.rodata`
  0x3a8f16 into a 48-byte heap block (`_Znwm(0x30)`), with capacity and
  size (0x31, 0x26) from the 16-byte constant at 0x389780, which the URL
  copy also uses. 0x3a8f16 has no other user. So a new label is a 38-byte
  `.rodata` change if it is exactly 38 characters (`\n` = line break in
  the button, "Web Browser|" = the category, 12 of the 38); another
  length means changing the copy and the size source.

Tom's test, 2026-10-27 (F1 Signup Internal Browser, develified build):
the page scrolled, links worked, the keyboard came up for typing, and a
YouTube video (with ads) played inside the game without leaving it. So
JavaScript and media work. The location YouTube showed comes from the IP
address, not from the phone.

Storage (Tom, 2026-10-27, F1 site's light/dark switch): light mode **kept
after closing and reopening the browser** in the same game run, also
after browsing YouTube in between; **lost after restarting the game**. So
the web view keeps site storage for the whole game run and forgets it at
a game restart. Whether F1 keeps the theme in a cookie or in other web
storage is not known (a Google sign-in would show cookies for sure). For
#163 this is enough: one login lasts the game run, and every tap on the
entry brings a fresh code anyway.

The **Notifications** entries (275..284) are what Tom saw: fixed test
actions. "Add/Remove Dummy Notification" (0xa74e18, 0xa74e3c) go to an
in-game notification object (`[..+0x408]`, 0xd480d4 / 0xd48178), "Schedule"
(0xa74d8c) to the local notifications manager 0x1175ae8, whose texts are
the game's own `GAMETEXT_*` keys. The free-text path is the function
under them (§8).

## 11. Not traced

- Whether 0x1cbcb14 keeps or only copies the URL string.
- What the 4th and 5th arguments of 0x12bb488 are (the download
  notification passes 0 and an empty string).
- The in-game web view: our https certificate (once the site exists).
  JavaScript works; storage lasts the game run (Tom's tests).
