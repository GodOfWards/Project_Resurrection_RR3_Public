# Website login from the game's menus (details)

Summary: [../prr-login.md](../prr-login.md). Research notes:
[`analysis/player-secret.md`](../../analysis/player-secret.md) §2, §7, §9,
§10, [`analysis/social-login.md`](../../analysis/social-login.md) §7. Issue
#220 part 2 (plan #163, server side #218); v2: #464 (research
[`analysis/settings-buttons.md`](../../analysis/settings-buttons.md)). Tool:
`tools/rr3_prr_login.py` (version 4, not tested in game; version 3 not tested either; version 2 in b53;
version 1 works in game: b48, 2026-11-03), code `tools/asm/rr3_prr_login.s`, emulator check
`tools/tests/rr3_prr_login_test.py`.

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Addresses are ELF virtual addresses; in `.text` and `.rodata` they equal
the file offset. Ghidra shows them + 0x100000. Develified lib md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`.

## 1. The entry

The debug menu adds "F1 Signup / Internal Browser" on its own (not in the
317-entry array): its label is copied at 0xe2e3c0..0xe2e3ec from
`.rodata` 0x3a8f16, a fixed 38 bytes, and its handler is a
`std::function` whose body is 0xe548c0 (`analysis/player-secret.md` §10).
That body builds the F1 URL and the title "Placeholder Title" and calls
0x1cbcb14(url, title), the in-game browser. The patch:

| Address | Develified | Patched |
|---|---|---|
| 0xe548c0 | `D10183FF` `sub sp, sp, #0x60` | `141CBC11` `b 0x1583904` (login) |
| 0x3a8f16 | `Web Browser\|F1 Signup\nInternal Browser` | `Web Browser\|PRR Website\nFriends, Login` |

Both labels are 38 bytes (`\n` is a line break in the button,
`Web Browser|` the category), so the copy and its size are unchanged.
0x3a8f16 has no other user. The F1 External entry (0xe54a00, label
0x3dcd12) is left as it is (#163 Decided 1.7).

The body is a tail of the `std::function` call: `login` keeps `x30` and
returns to the menu with `ret`, like the develified body.

## 2. The new code (login, 0x1583904)

512 bytes (v1) at the start of this tool's 1024-byte slice
**0x1583904..0x1583d04** of the dead
physics-state compare (cave 0x1583704..0x15846a8,
`tables/lib-code-caves.csv`). The rest of the slice is zeroed (`udf`,
never run) so `tools/rr3_patch_sites.py` lists it as this tool's.
`rr3_prr_secret.py` has 0x1583704..0x1583904.

1. **Member id**, as the Settings screen's Cloudcell id (0x10a3b34):
   `[[GOT 0x1f6d5d0]]`, `[+0x28]`, its vfunc +0x80, that object's vfunc
   +0x20, u32 at the result. **1** ("no member", no reply yet this run):
   stop.
2. **Secret**: `"%sprr_secret.dat"` with the doc dir getter 0x12a57f0,
   `fopen(path, "r")`, `fread` up to 33 bytes, `fclose`. Not exactly 32:
   stop.
3. **Time**: `time(NULL)` (0x1e17c70) / 60, unsigned, as a u64.
4. **HMAC**: 17 bytes on the stack, `"login"` + u32 member + u64 minute
   (little-endian), then `hmac_sha256(out, data, 17, secret, 32)`
   (0x163651c; standard HMAC-SHA256, `analysis/player-secret.md` §2, §6).
5. **Code**: the first 16 bytes of the HMAC as 32 lowercase hex.
6. **URL**: `snprintf(buf, 128,
   "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s", member,
   code)`. Not 1..127 characters: stop.
7. **Open**: two libc++ long `std::string`s on the stack (capacity | 1,
   size, data pointer) over the URL buffer and the title
   "Project Real Resurrection" (in the code; v4: "Project Resurrection",
   §2d), and
   `0x1cbcb14(&url, &title)`. 0x1cbcb14 copies both: its develified
   caller frees its strings right after the call (#220, 2026-10-28).
   Ours are never freed (they are not on the heap).

Stack frame 0x270: +0x10 `x19`/`x20` (member, minute), +0x20 `FILE*`,
+0x28 count, +0x30 URL string, +0x48 title string, +0x60 secret, +0x90
HMAC data, +0xa8 HMAC, +0xc8 hex code, +0xf0 URL (128), +0x170 path (256).

## 2b. Version 2: Settings and Community buttons (#464)

Everything of v1 stays (debug entry, label, `login`). v2 changes one word
of `login` and adds 0x184 bytes of code after it in the same slice
(0x1583b04..0x1583c88, then zeros); no other cave.

| Address | Develified | v2 | What |
|---|---|---|---|
| 0x1583a78 (`login` + 4·93) | (v1: `941CE427` `bl 0x1cbcb14`) | `94000023` `bl open_sel` | open through `open_sel` |
| 0x1515e98 | `F9417A60` `ldr x0, [x19, #0x2f0]` | `9401B69B` `bl 0x1583904` (login) | Settings, click case of Facebook Logout 0x186d4 |
| 0x1515e9c | `B4000040` `cbz x0, 0x1515ea4` | `1400013E` `b 0x1516394` | the handler's exit |
| 0x1514be0 | `F9017660` `str x0, [x19, #0x2e8]` | `9401BBD8` `bl 0x1583b40` (set_hook) | Settings setup, where it keeps the Logout button |
| 0xd6d710 | `B0009008` `adrp x8, 0x1f6e000` | `94205903` `bl 0x1583b1c` (login_ext) | Community, click case of Get Support 0x5254d3ea, after its connection check 0xcd906c |
| 0xd6d714 | `F9431908` `ldr x8, [x8, #0x630]` | `14000088` `b 0xd6d934` | the handler's exit |
| 0xd6de34 | `940BF306` `bl 0x106aa4c` | `94205752` `bl 0x1583b7c` (com_hook) | Community setup (0xd6ddac), the call that hides the support ticket dot |

New code (`tools/asm/rr3_prr_login.s`, after `title`):

- **open_sel** 0x1583b04: if `w21` holds the marker 0x45585250 ("PRXE"),
  `b 0x1cbc61c` (LaunchExternalBrowser, url `std::string` in `x0`; it
  hands the text to Java's `Uri.parse` before returning, so our stack
  string is fine), else `b 0x1cbcb14` as v1.
- **login_ext** 0x1583b1c: saves the caller's `x21`, puts the marker in
  `w21`, `bl login`, restores `x21`. `login` never touches `x21`; the
  Community handler saved its own `x21` in its prologue and keeps using
  it, so it gets it back unchanged. The other callers (debug entry,
  Settings) leave their own `x21`, which would have to equal the marker by
  chance to open the phone's browser.
- **set_hook** 0x1583b40 (`x19` = the Settings screen): runs the replaced
  `str x0, [x19, #0x2e8]`, `relabel(screen, 0x186ba, "PRR Friends /
  Login")`, `hide(screen, 0x186bb)` (the `fb_logo.png` image on the
  button), then `ldr x8, [x19]`: 0x1514bec loads `[x8 + 0x28]` next.
  `x19`, `w20` (0x186a8, used by the next lookups) are kept.
- **com_hook** 0x1583b7c (`x19` = the Community screen): makes the
  replaced call 0x106aa4c with the caller's `x0`, `w1`, then
  `relabel(screen, 0x4e34, "PRR Website (browser)")`, `hide(screen,
  0x4e40)` (`social\ea_help_logo.png`).
- **relabel** 0x1583bac: the screen's find-by-id (vtable +0x28, as the
  game does for every widget here; it finds grandchildren, as
  `rr3_username.py` v4 relies on), `__dynamic_cast` to `GuiLabel`, a heap
  `std::string` from the text (`assign` 0x15da06c), `SetText` 0x10d5f38
  with the label's own format bytes (+0x240..0x242), and `operator
  delete` if SetText kept nothing. Same steps as `rr3_username.py` v4
  `btn` (works in game since b48). A missing widget or a non-label is
  skipped.
- **hide** 0x1583c30: find by id, then `b 0x10bd5f0` (Hide), as the
  Settings setup hides its own widgets.

Why these sites:

- The Logout case (0x1515e98..0x1515edc) logged out; with
  `rr3_prr_social.py` that only lasted until the next start. Its first two
  words become `bl login; b exit`; the rest is never reached. `login`
  keeps `x19`..`x28`, and the exit (0x1516394) reads the stack guard
  through `x21`, which is untouched.
- The Get Support case continued with Helpshift or the EA Help page in the
  in-game browser (0xd6d960). The connection check before it stays.
- The labels are layout text (`SettingsMenu.gui`, `CommunityScreen.gui`,
  `game/gui/`), never set by the lib, so they are set once when each
  screen is built. The Facebook Logout button stays visible because the
  game's refresh shows it on the logged-in branch (0x15158b0), which
  `rr3_no_gplay.py` v1 part `fblogout` changed to Hide; v2 of that tool
  leaves it out.
- `tools/rr3_patch_sites.py find` and `check`: no overlap; no new cave.

## 2c. Version 3: Community button given up (#145)

v3 writes everything v2 writes **except** the two Community sites
(0xd6d710..0xd6d718 and 0xd6de34): they stay develified, for
`tools/rr3_community.py`, which makes Get Support open Reddit (Tom,
2026-11-09; [community-screen-details.md](community-screen-details.md)
§6). The code in the slice is v2's word for word, so `login_ext` and
`com_hook` are still there but nothing calls them. The `prr-login-v2` rows
of `tables/lib-patch-sites.csv` are retired (the table lists v1, v3 and v4);
v2 is still recognised and written with `--version 2`.

At those two sites, v1 and v3 accept either develified bytes or
`rr3_community.py`'s, leave them as they are, and only put back the
develified bytes when they find v2's (an upgrade from v2). `--version 2`
refuses a lib whose sites are neither develified nor v2's.

## 2d. Version 4: the new name in the browser title (2026-11-13)

v4 = v3 with the in-game browser's title **"Project Resurrection"** (the
project's name since 2026-11-13; was "Project Real Resurrection"). Same
patch sites as v3; in the slice only two things change, so no address
moves (`set_hook`, `login_ext`, `com_hook` stay where they are):

| Where in the slice | v1..v3 | v4 |
|---|---|---|
| `mov x9, #len` (title string size) | `d2800329` (`#25`) | `d2800289` (`#20`) |
| `title`, 26 bytes | `"Project Real Resurrection\0"` | `"Project Resurrection"` + 6 zero bytes |

`tools/asm/rr3_prr_login.s` now holds v4 (the title padded with `.space 5`)
and builds exactly the tool's `CODE_V4`; the tool makes `CODE_V4` from v2's
words (`retitle`) and checks that the old title and the `mov` occur once.
The table `tables/lib-patch-sites.csv` lists `prr-login-v4` (same ranges as
v3). `--version 3` still writes v3; `check` names v1..v3 with their old
title. The iOS twin is `rr3_ios_prr_login.py` v1.2 (prr-login v4).

## 2e. Version 5: `login_rooms` for the OMP ROOMS tab (#1109)

v5 (2026-11-26, for b62; research
[analysis/custom-rooms.md](../../analysis/custom-rooms.md) §8.4) = v4 plus
a third entry, `login_rooms`, called by the OMP screen's ROOMS tab
(`rr3_omp_leaguecard.py` v8). It opens the same login URL with
`&next=rooms` added:

```
https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>&next=rooms
```

CC sends a good login with `next=rooms` on to the site's Rooms card
(`/prr/#rooms`; the CC side of §8.4, done in its own PR). At most 104
characters, well under the 128-byte buffer. Same patch sites as v4; in the
slice:

| Where | v4 | v5 |
|---|---|---|
| 0x1583a2c (word 74 of `login`, before the URL `snprintf`) | `22040050` `adr x2, url_fmt` | `9d000094` `bl pick_fmt` (0x1583ca0) |
| 0x1583c88..0x1583d00 (after `com_text`; 30 of the slice's last 31 words) | zero | `login_rooms`, `pick_fmt`, `url_fmt_rooms` |

```
login_rooms (0x1583c88): stp x21, x30, [sp, #-16]!
                         movz w21, #0x5250 ; movk w21, #0x4d52, lsl #16   ; MAGIC_ROOMS
                         bl login
                         ldp x21, x30, [sp], #16 ; ret
pick_fmt (0x1583ca0):    adr x2, url_fmt ; adr x10, url_fmt_rooms
                         movz w9, #0x5250 ; movk w9, #0x4d52, lsl #16
                         cmp w21, w9 ; csel x2, x10, x2, eq ; ret
url_fmt_rooms:           "https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s&next=rooms"
```

- The marker works like v2's `login_ext` (`MAGIC` = 0x45585250 in x21).
  `MAGIC_ROOMS` (0x4d525250) is a different value, so `open_sel` still
  opens the in-game browser. `login_rooms` puts the caller's x21 back.
- `login` saved x30 in its prologue, so the extra `bl` is safe. `pick_fmt`
  clobbers x9 and x10; the `snprintf` call right after clobbers them
  anyway.
- The debug entry and the Settings button call `login` directly, with
  their own x21 (never `MAGIC_ROOMS` in practice), so they open the v4 URL.
- Like `login`, `login_rooms` opens nothing while the member id is 1 or
  without a 32-byte `prr_secret.dat`. The ROOMS tab then opens the public
  page instead (omp-leaguecard v8).

`tools/asm/rr3_prr_login.s` holds v5 and builds `CODE_V5`; the tool makes
it from `CODE_V4` (word 74 and the tail) and checks both. `--version 4`
still writes v4. `tables/lib-patch-sites.csv` lists `prr-login-v5`.
`url SECRET MEMBER --rooms` prints the v5 rooms URL. The iOS twin
(`rr3_ios_prr_login.py`) is not ported: iPhones have no ROOMS tab.

## 3. Server side

`tools/rr3_cc_server.py` v5.16+ `GET /prr/login?v=1&m=<member>&c=<code>`:
finds the player by member id, checks the code against
`login_code(secret, member, minute)` for the current minute and the one
before and after, refuses a code used before, sets the session cookie and
redirects to `/prr/`. A refused code redirects to `/prr/?login=failed`;
since CC v5.54 (#423) a code made with a newer secret than the kept one
(a reinstalled phone) redirects to `/prr/?login=failed&reason=secret-changed`
and files a reset request ([prr-secret.md](../prr-secret.md)). Caddy's
`@prrfailed` redirect still sends only `?login=failed` on to the
dashboard; passing `reason` on and showing it there is devel's side
(not done).
The code changes once a minute, so a second tap in the same minute sends
the code again. v5.16 refuses it and counts a failed try toward the
player's lock (`LOGIN_FAILS_MAX`). **v5.17** (issue #220) still refuses
it but counts no failed try, and when the browser still has that
player's session cookie it redirects to `/prr/` instead of the failed
page.
Behind Caddy the `/prr/login` and `/prr/api/*` forwards must keep the
`/prr/` prefix (`docs/community-leaderboard-server.md` §5).

## 3b. Login code outside the game (#345 B)

CC v5.96 (design #345, variant B, Tom 2026-11-12). Server and site only:
no lib patch, no build. Not tested in game.

**Request.** `POST /prr/api/login-code/request` with `X-PRR: 1` and
`{"member": N}` (a number or digit string; no cookie). Anything that is not
a member id 1..2^32-1 is 400 `{"error": "member?"}`. Every other request
gets 200 `{"ok": true, "message": "If this member exists, a code is
waiting for the next game start."}`, whether a code was made or not.
In order (`LoginCodes.request`):

1. The IP has made 5 requests in the last hour (`CODE_IP_PER_HOUR`):
   nothing (not counted). Else the request counts for the IP.
2. Unknown member, or one on `--blocklist`: nothing.
3. The member has had 3 requests in 24 h (`CODE_MEMBER_PER_DAY`): nothing.
   Else the request counts for the member.
4. A code is still pending for the member: no new code (one at a time).
   Since CC v6.91 (#1316) the pending code's popup gets a new id
   (counter + 1), so the game shows the same code once more; log
   `already pending (popup re-armed)`. Steps 1 and 3 still apply first, so
   a re-arm is a counted request and can't go past the limits.
5. Else a new code: 8 signs (`CODE_LEN`) from `secrets.choice` over
   `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (31 signs, no I L O 0 1, ~39.6 bits),
   valid 15 min (`CODE_TTL_S`), tied to the member's player key at that
   moment.

**Delivery.** `news_room_reply()` (10748) adds, after the `--news`,
`--news-test` and OMP invite items, one popup for the member's pending
code if it has not ended (`LoginCodes.news_items`; for a news-poll build,
v6.67, it comes after rooms and invites and before `--news`),
built with `popup_item()` like the invites:

| Field | Value |
|---|---|
| id | `0x60000000` + counter (`CODE_NEWS_BASE`; broadcasts are `0x20000000+`, invites `0x40000000+`) |
| type, flag_a0, flag_a1 | 2, 1, 1 (one-time popup at main-menu load) |
| start, end | request time, expiry (a late start shows no dead code) |
| title (string 4) | `PRR login code: XXXX-XXXX` |
| text (string 5) | `Member ID 1234. Valid until HH:MM UTC, once. Only type it on site.example.org. Didn't ask for it? Ignore it.` |

**Offered until used (v6.91, #1316).** v5.96–v6.90 sent the popup once and
then dropped the plain code. On 2026-12-01 a b62 phone got it at its first
10748 after the request but didn't show it, and the code was lost until it
expired (a new request only said `already pending`). Likely cause, not
confirmed: that 10748 came during start-up, or after the session's popup
latch was used. Now every 10748 offers the pending code, always under the
same id, until it is used, dropped (5 wrong tries) or ends. The game keeps
a list of the popup ids it has shown and skips them
([analysis/custom-rooms.md](../../analysis/custom-rooms.md) §8.2), so a
popup the game did show doesn't come back; one it didn't show comes at
the next start or browser close. Not proven: that the shown-id list
survives a game restart (fixed broadcast ids not coming back at every
start suggest it does). If it doesn't, the code shows again at a later
start, within its 15 minutes, which is harmless. Log: `login code popup`
at the first offer of an id, `login code popup (again)` after that.

**Check.** `POST /prr/api/login-code/check` with `X-PRR: 1` and
`{"member": N, "code": "XXXX-XXXX"}` (case, spaces and the dash don't
matter). `LoginCodes.check`:

- the IP has 5 wrong codes in the last 15 min (`CODE_IP_FAILS_MAX`,
  `CODE_IP_LOCK_S`): 429 `{"error": "locked"}`, even with the right code;
- right code, not ended, member still on the same player key and not
  blocked: the code is used up, 200 `{"ok": true}` and
  `Set-Cookie: prr_session=<token>; Path=/prr/; Max-Age=2592000; Secure;
  HttpOnly; SameSite=Lax` (a 30-day session, `CODE_SESSION_S`);
- anything else: 401 `{"error": "wrong code"}`; the IP's wrong-code count
  goes up, and so does the pending code's own count: at 5
  (`CODE_MEMBER_FAILS_MAX`, from any IPs) the code is dropped.

The in-game login (`/prr/login`) keeps its own limits (`LOGIN_FAILS_MAX`,
`LOGIN_IP_FAILS_MAX`) and its 12 h sessions.

**Memory and logs.** Codes live only in memory, kept as
HMAC-SHA256(per-run random key, "member:code"), which the check compares;
the plain code is kept in memory only while the code is pending (to build
the popup; 15 min at most, v6.91; until v6.90 only until its first popup).
A CC restart drops pending codes. Log lines say
`code made`, `already pending (popup re-armed)`, `member limit`, `ip limit`, `unknown
member`, `wrong code`, `locked IP` or `ok (30 days)`, never the code. The
counters are swept once a minute and each IP table is capped at 10000
entries (`FRIENDS_IPS_MAX`).

**Sessions over a restart.** From v5.96 every website session (in-game
and code logins) is written to `--web-sessions` (default
`data/rr3-web-sessions.json`, mode 0600) as
`{"<sha256 hex of the token>": [player key, created, lifetime s]}`; the
token itself is never stored. CC reads the file at start and drops broken
or ended entries, so a restart or deploy no longer logs everyone out.
**Log out** ends one session, **Log out everywhere** (`logout-all`) all of
the player's, in-game ones too (the in-game button just makes a new one).
At most 10 sessions per player (`SESSIONS_PER_PLAYER`). From v6.83
(#1279) the oldest **in-game** login (12 h) ends first, and a 30-day code
login only when no in-game one is left, so tapping the game's login button
no longer logs the phone browser or PC out (before, the oldest of any kind
ended).

**Site.** `tools/prr_site/index.html`, logged out, tab Friends: Member ID +
**Request code**, the line "Close and reopen Real Racing 3. A popup at the
main menu shows your code and your member ID.", then Code + **Log in**.
My races and Cloud save point to Friends for the login.

**Test.** `tools/tests/rr3_cc_login_code_test.py`: answers, code alphabet,
popup layout and once-only, single use, 15-min expiry, wrong member, the
three request limits, the IP lock and the member drop, the merge with
invites, the 30-day cookie, and the sessions file (hashes only, mode 0600,
kept over a restart, logout-all, broken entries).

**Untested assumptions** (from #345): 10748 is sent at every game start
and never while the game runs; a code item doesn't hide broadcast or
invite items in the same answer; the title and text fit on the popup;
iOS players get it too.

## 4. Limited debug menu

`rr3_debug_menu.py --limited` (part `trim`, filter
`tools/asm/rr3_debug_menu_filter.s`) v1 shows only labels starting "AI|",
"Character|" or "Debug Race Selector" (#215), so this entry is hidden
there. Its place in SetupSaleCheats is full (0xe2f40c..0xe2f490,
`rr3_username.py` starts at 0xe2f490), so `trim` v2 (#225) moved the filter
into the cave at 0x1584104 and added "Web Browser|PRR": a v2 limited menu
shows the entry. For a while (2026-10-28, first
b44, withdrawn before install) v1 used the label
`Character|PRR Website\n(Friends, Login)` to show in the limited menu
without a filter change; it went back to Web Browser the same day.

## 5. Emulator check

`tools/tests/rr3_prr_login_test.py` maps the develified lib's `.rodata`
and `.text` with this tool's patch in unicorn, so the game's
`hmac_sha256` runs as it is; the member id chain, file functions,
`snprintf`, `time`, `memset` and 0x1cbcb14 are Python. It checks the URL
and title against `rr3_cc_server.login_code` (and this tool's `url`) for
several members and times (minute edges, member 0xffffffff, a time past
32 bits), that nothing opens for member 1, a missing file or a file of
0, 31 or 33 bytes, and the callee-saved registers and `sp` on return.

v2 adds: `login_ext` opens the same URL in the phone's browser (url only)
and puts the caller's `x21` back, also when the caller's `x21` is not 0;
direct calls still open the in-game browser; `set_hook` stores the button,
relabels 0x186ba, hides 0x186bb and returns `x8` = the screen's vtable;
`com_hook` passes `x0`/`w1` to the replaced call, relabels 0x4e34 and hides
0x4e40; missing widgets and a non-label are skipped; the branch targets of
every site; `--version 1` writes v1 exactly and `--restore` gives develified
back.

v3 (default) is checked to equal v2 with the two Community sites
develified; v2 → v3 takes them back; with `rr3_community.py` applied, v1
and v3 are recognised and leave its bytes, `--restore` keeps them, and
`--version 2` is refused.

v4 (default): the URL checks run again with v4's code in the emulator
(title "Project Resurrection", 20 bytes, the same URL, also through
`login_ext`); v4's words differ from v2's only within the title and the
`mov`; v4 = v3 with v4's code in the slice; v3 ↔ v4 both ways; `check`
of a v3 lib names the old title; v4 over `rr3_community.py` leaves its
bytes.

v5 (default): the URL checks run again with v5's code; `login_rooms`
opens the URL with `&next=rooms` in the in-game browser for several
members and times, also when the caller's x21 is another value, and puts
x21 back; nothing for member 1 or without the secret; direct calls and
`login_ext` open v4's URL; v5's words differ from v4's only at word 74 and
the tail; v5 = v4 with v5's code in the slice; v4 ↔ v5 both ways; `check`
names `login_rooms`; v5 over `rr3_community.py` leaves its bytes.

## 6. Untested assumptions

Written before the first test; the login worked in game on b48 (2026-11-03,
#163), so the assumptions below held at least once.

- The member id chain is safe to call from the debug menu's handler (the
  Settings screen calls it from the UI thread).
- `hmac_sha256` works when called from the cave in game (emulator only).
- The in-game browser accepts `rr3-upload.example.org`'s certificate.
- The phone's clock is within a minute of the server's (the system clock
  is used, not the game's server time).

v2 (not tested in game):

- 0x1cbc61c opens the phone's browser with our URL (it is the call the
  Community links use).
- The game's later Show of the Logout button (refresh 0x1515764) does not
  show the hidden Facebook logo again (Show/Hide act on the widget
  itself); the hidden EA Help logo stays hidden.
- The AutoLayout of the social row centres the one button with no gap.
- The "Get 5 Free" gold Facebook banner (`SOCIAL_FREE_BANNER` 0x523fc8c3)
  behaves as before: v2 does not change the code that shows it.
- The support ticket dot stays hidden: the setup hides it (still done) and
  only Helpshift's count callback shows it.
