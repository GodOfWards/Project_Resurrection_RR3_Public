# Community screen: our links (detailed)

How the Community screen's seven buttons work, where each link comes from,
the server reply that changes them, and the patch that turns a button into
Party Play. Summary: [community-screen.md](../community-screen.md). Issue:
[#145](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/145).
Research note: [analysis/community-screen.md](../../analysis/community-screen.md).

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Every address below is in the
> `libRealRacing3.so` (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). In
> `.text` and `.rodata` the virtual address equals the file offset.
>
> Based on the latest `develified.apk` available in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997) as of 2026-10-21.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static analysis 2026-10-21 (sections 1 to 5). The patch,
`tools/rr3_community.py` v1 (2026-11-09, Tom's decisions), is section 6:
emulator-checked, **not tested in game**.

## 1. Finding the screen

1. Labels: the decrypted `game/text/decrypted/gametext.txt` and
   `text_en.txt` (same line order, `analysis/gametext.md`) hold the button
   texts:

   | Line | Key | English |
   |---|---|---|
   | 3490 | `GAMETEXT_COMMUNITY` | COMMUNITY |
   | 11105 | `GAMETEXT_LIKE_US_ON_FACEBOOK` | Like us on Facebook |
   | 9496 | `GAMETEXT_INVITE_FACEBOOK_FRIENDS` | Invite Facebook Friends |
   | 7129 | `GAMETEXT_FOLLOW_US_ON_TWITTER` | Follow us on Twitter |
   | 27539 | `GAMETEXT_SUBSCRIBE_TO_OUR_YOUTUBE` | Subscribe to our YouTube channel |
   | 8699 | `GAMETEXT_GET_SUPPORT` | Get Support |
   | 7128 | `GAMETEXT_FOLLOW_US_ON_INSTAGRAM` | Follow us on Instagram |
   | 34213 | `GAMETEXT_VISIT_R3_WEBSITE` | Visit the R3 Website |

2. Lib strings (`strings -t x`): `CommunityScreen.xml` (0x3e5d1c),
   `N9FrontEnd215CommunityScreenE` (0x4d0488), and five link names:
   `CommunityFacebookLink` 0x427963, `CommunityTwitterLink` 0x38e5a7,
   `CommunityYouTubeLink` 0x3f63b0, `CommunityInstagramLink` 0x3ee05d,
   `CommunityR3WebsiteLink` 0x473478.
3. `adrp`+`add` references to those strings all fall in 0xd6d350..0xd6d78c,
   the click handler below.

`FrontEnd2::CommunityScreen` derives directly from `GuiScreen` (RTTI
0x1e65c80, base RTTI 0x1eb26b0 `9GuiScreen`; vtable 0x1e65998; constructor
0xd6cc60 calls the `GuiScreen` constructor 0x10a2a20).

## 2. Click handler 0xd6d2a4

Arguments `(this, event, widget)`. `this` is kept in `x19` (0xd6d2e4) for
the whole function.

1. Returns unless `widget` is set and `event == 1` (click).
2. `__dynamic_cast` of the widget (0xd6d2f4), then `w8 = widget->+0x34`
   (the widget id).
3. Ids 0x4e3a..0x4e45: halfword jump table at 0x4d0470, base 0xd6d344
   (`target = 0xd6d344 + 4 * entry`). Only four entries go somewhere; the
   rest go to the exit 0xd6d934.
4. Ids above 0x5254d3e9: compares with 0x5254d3ea, 0x5fd172e8 and
   0x5fd172f0.

| Button | Widget id | Case | Code range |
|---|---|---|---|
| Like us on Facebook | 0x4e3a | 0xd6d344 | 0xd6d344..0xd6d40c |
| Visit the R3 Website | 0x5fd172f0 | 0xd6d440 | 0xd6d440..0xd6d50c |
| Invite Facebook Friends | 0x4e3d | 0xd6d510 | 0xd6d510..0xd6d568 |
| Follow us on Twitter | 0x4e43 | 0xd6d56c | 0xd6d56c..0xd6d634 |
| Subscribe to our YouTube channel | 0x4e45 | 0xd6d638 | 0xd6d638..0xd6d700 |
| Get Support | 0x5254d3ea | 0xd6d704 | 0xd6d704..0xd6d738 (+ 0xd6d960..) |
| Follow us on Instagram | 0x5fd172e8 | 0xd6d73c | 0xd6d73c..0xd6d800 |

The button for each id is inferred from the link name its case uses. Invite
and Get Support are the two cases left over, matched by what they do.

Every case starts with `mov w0, #1; bl 0xcd906c; tbz w0, #0, exit`.
0xcd906c is a connection check: when it fails it shows
`GAMETEXT_PROMPT_CONNECTION_ERROR` (0x3e46b3) with
`GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL` (0x43fc70).

### Link cases (Facebook, Twitter, YouTube, Instagram, R3 Website)

All five do the same thing:

1. Build `key` = the `Community...Link` string and `dflt` = EA's URL as
   `std::string`s. Both are copied **inline with fixed lengths** (16-byte
   `ldr q`/`ldp q` from `.rodata` plus the last bytes as immediates, e.g.
   Facebook stores `ng/` with `mov w8, #0x6e69; movk w8, #0x2f67`). A longer
   URL can't be written over the `.rodata` string. A shorter one would need
   the length bytes changed too.
2. `ServerVariableService::GetString(svc, key, dflt, out)` (0x13c2654),
   with `svc` from GOT 0x1f6d7a8.
3. Open `out` with 0x1cbc61c (opens the URL; browser or web view not
   checked), then free the strings and exit.

| Key | Default URL (string address) |
|---|---|
| `CommunityFacebookLink` | `https://www.facebook.com/realracing/` (0x3c2406) |
| `CommunityTwitterLink` | `https://www.twitter.com/realracing` (0x39f9f7) |
| `CommunityYouTubeLink` | `https://www.youtube.com/user/RealRacingEA` (0x3d39b6) |
| `CommunityInstagramLink` | `https://www.instagram.com/realracingea` (0x3cb578) |
| `CommunityR3WebsiteLink` | `https://www.ea.com/games/real-racing/real-racing-3` (0x3fe488) |

### Invite Facebook Friends (0xd6d510)

After the connection check: `bl 0x151498c`, exit if it returns true;
otherwise checks through the object at GOT 0x1f6d5d0 and calls 0xd6d040
(Facebook invite; it loads a game text key at 0x3f6390 and goes on to the
Facebook SDK, not traced further).

### Get Support (0xd6d704)

After the connection check:

1. Byte at GOT 0x1f6e630 set: virtual call `+0xc0` on the object at GOT 0x1f6dac8,
   another help path (maybe Helpshift, `onHelpshiftSessionEnded` 0x3b4ead;
   not traced).
2. Otherwise (0xd6d960): 0xcd7b18 returns the fixed URL
   `https://help.ea.com/in/help-top-issues/?product=real-racing-3` (0x451986,
   copied inline, no server variable). 0x1cbcb14 opens it with the title
   `GAMETEXT_HELPSCREEN_SUPPORT` (0x451d91). If that returns false, a popup
   `GAMETEXT_ERROR` (0x451dad) / `GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL`
   (0x150cf80 call at 0xd6da78).

## 3. Server variables

`ServerVariableService` (RTTI name `21ServerVariableService` 0x5210af,
vtable 0x1ed1080, constructor around 0x13c26a8 storing itself at
GOT 0x1f6d7a8) keeps a `std::map<std::string, std::string>` at `+0x60`.

### GetString 0x13c2654

`find(+0x60, key)` (0xc925ec); if found, copy the node's value (`node+0x38`)
into `out`, else copy `dflt`. Returns whether it was found.

### Request: subsync 10712 / 4373 (0x13c1f70)

Stores a value at `+0x58` (a double from a virtual call, converted to int; probably a time), writes one u32 (from a virtual call on the object
at GOT 0x1f6d5d0, not traced) into a BinaryBlob, and queues it with type
**10712**, type2 **4373** and the reply callback below
(`std::function` vtable 0x1ed1130, member pointer 0x13c20f4). The game sends
it on start: `CC: Sub Sync Queued: 10712` / `SubSync Received: 10712` in
`analysis/archive/network-test-2026-10-13.log`, and 10712 is among the
types in the b20 captures (`cloudcell-sync-format.md`).

### Reply parser 0x13c20f4

| Step | What |
|---|---|
| 1 | If nothing is left to read in the reply (`[blob+0xc] >= [blob+0x8]`): return, the map is kept |
| 2 | **Clear the whole map** |
| 3 | `u32 count` (0x1cbde10 reads 4 bytes) |
| 4 | `count` times: key = `u32 length` + bytes, value = `u32 length` + bytes (0x1cbdecc reads `length` bytes); insert with 0x13c2470 |
| 5 | Save to file: 0x13c2560 writes the map as `ServerVariables` / `m_Variables` (`mapV2`, `keys`, `values`) into `vars.dat` (0x3b39db + 0x44a4d0) |
| 6 | Notify every listener in the list at `+0x38` (virtual `+0x30`) |

The string format is the same as `rr3_cc_blob.string()` (u32 length +
bytes, no terminator). So the payload of a 10712 answer is:

```python
blob.u32(len(vars)) + b"".join(blob.string(k) + blob.string(v) for k, v in vars.items())
```

**Every server variable is replaced**, not just the links. Other code reads
server variables too, for example `PingServerTestEnabled` and the other
`PingServer*` values (`analysis/online-multiplayer.md`), `OMP_RRTV_VideoId`,
`OMP_MatchmakingTimeoutMS`, `Showcase_SaleLengthHrs`. A 10712 answer must
carry all of the ones the community server sends today, or the features
using them change. That list is not known yet.

### Debug window

0x13c2e98..0x13c3190 draws a window `server_variables` with `Force Sync`,
`Clear`, `Allow Modifications (Local Only)`, `Filter (inc,-exc)`, one row per
variable (`##ServerVar_[0]`) and `Add new Server Variable (Local Only)`.
Which debug menu entry opens it is not checked.

## 4. Instagram button to Party Play

> **Not used (2026-11-09).** Tom made the Instagram button Discord
> (section 6). The Party Play recipe below still works for any case and is
> kept for a later button (the free Invite button, section 6.4).

`Party_Play.apk` opens Party Play from the main menu with
`ScreenManager::OpenScreen(this->+0x158, "PartyPlayLocalScreen")`
(0x14a7f90, string 0x404c10; [party-play-details.md](party-play-details.md)).
`+0x158` is a `GuiScreen` field (the screen manager): `GuiScreen`'s own code
uses it the same way at 0x10a4300, and so do the Party Play screens
(0xd503ec, 0xd51d84). `CommunityScreen` is a `GuiScreen` and `x19 = this`
in every case, so the Instagram case can open Party Play directly.

Patch, 5 instructions at 0xd6d73c..0xd6d750 (20 bytes). The rest of the
case (up to 0xd6d800) is no longer reached:

| Address | Develified | Develified bytes | New | New bytes |
|---|---|---|---|---|
| 0xd6d73c | `mov w0, #1` | `20 00 80 52` | `ldr x0, [x19, #0x158]` | `60 ae 40 f9` |
| 0xd6d740 | `bl 0xcd906c` | `4b ae fd 97` | `adrp x1, 0x404000` | `a1 b4 ff f0` |
| 0xd6d744 | `tbz w0, #0, 0xd6d934` | `80 0f 00 36` | `add x1, x1, #0xc10` | `21 40 30 91` |
| 0xd6d748 | `adrp x8, 0x3ee000` | `08 b4 ff b0` | `bl 0x14a7f90` | `12 ea 1c 94` |
| 0xd6d74c | `add x8, x8, #0x5d` | `08 75 01 91` | `b 0xd6d934` | `7a 00 00 14` |

Checked by disassembling a patched copy of the develified lib (2026-10-23).
`tools/rr3_patch_sites.py find 0xd6d2a0 0xd6dd10`: free.

- The patch skips the connection check, which Party Play doesn't need.
- 0xd51d7c is a ready-made "open Party Play" function, but it also calls
  0x152c1c8(…+0x478, 60, 1) afterwards (unknown), so the inline version is
  used instead.
- Untested: whether Back from Party Play returns to the Community screen.

## 5. Labels and logos

`CommunityScreen.gui` (md5 `bd427a9c061dd9b9f8abbca22f769eb5`, from
Tom's A32, decrypted with `tools/rr3_nct.py`; full map in
[analysis/settings-buttons.md](../../analysis/settings-buttons.md) §5):
every button is the orange `common/btn_sort.png` with its `GuiLabel` as a
child (`forceUppercase="true"`), the logos are separate `GuiImage`
widgets, positions are fixed (no AutoLayout).

| Button (id) | Label id | Logo above it |
|---|---|---|
| `BTN_FACEBOOK` 0x4e3a | 0x4e32 | `IMG_FACEBOOK` 0x4e35 `social/icon_facebook.png` |
| `BTN_INVITE` 0x4e3d | 0x4e3e (child of the button) | none |
| `BTN_SUPPORT` 0x5254d3ea | 0x4e34; child `SUPPORT_NOTIFICATION_DOT` 0x656a7c99 (ticket count) | 0x4e40 `social\ea_help_logo.png` |
| `BTN_TWITTER` 0x4e43 | 0x4e44 | `IMG_TWITTER` 0x54dc376b |
| `BTN_YOUTUBE` 0x4e45 | 0x4e46 | `IMG_YOUTUBE` 0x54dc376c |
| `BTN_INSTAGRAM` 0x5fd172e8 | 0x5fd17249 | `IMG_INSTAGRAM` 0x5fd8299e `social\icon_instagram.png` |
| R3 Website 0x5fd172f0 | 0x5fd1724c | `GuiSymbolLabel` 0x5fd829cd (shows the Project Resurrection logo) |

Labels are changed from the lib (`SetText` at setup, as
`rr3_prr_login.py` v2 and `rr3_username.py` v4 do), not in
`text_<lang>.txt`, so other screens using the same keys keep their text.
The logos are sprites of game-data atlases, not part of this tool.

### Where `social\icon_instagram.png` is (2026-11-09, for the Discord logo later)

- **A sprite of the social atlas**, one per GUI resolution, all in
  `asset_list_base_gui_assets.txt` (not in devel's data zips except the
  "alternate" ones, which have 2048x1536 only):

  | File | md5 (list) |
  |---|---|
  | `/gui_assets/2048x1536/social/sprites_0.rgb.pvr.z` | `6ffd5c623e337405260370024ac2a0ba` (158,087 bytes) |
  | `/gui_assets/960x640/social/sprites_0.rgb.pvr.z` | `0bd0c56bb1cb59e445cfa961d52c7ee1` (63,016) |
  | `/gui_assets/480x320/social/sprites_0.rgb.pvr.z` | `227e1607315520289739c64fa7a42ddd` (27,358) |

  plus `sprites.android.atlas` next to each (XML). In the 2048x1536 atlas,
  `icon_instagram.png` is 168×168 at (175, 391); `icon_twitter.png`
  168×168 at (144, 0); `icon_youtube.png` 264×186 at (0, 203);
  `ea_help_logo.png` 316×108 at (134, 569).
- **The sheet is the same on every GPU:** `texture_formats=".rgb.pvr"`,
  uncompressed and always kept (asset-download §9.2). The `.z` is a u32
  unpacked size + zlib of a PVR v2 file (52-byte header, flags 0x00010012
  = RGBA 8888, no mipmaps); the 2048x1536 sheet is 890×712, rows stored
  bottom-up (OpenGL order).
- **Every resolution counts.** The download filter (0xbec830) parses
  `/gui_assets/%dx%d/` and skips folders bigger than the phone's limits
  (GOT 0x1f6fdf0 / 0x1f6fdf8); the loader (0x10f9520, setting
  `GUI_ATLAS_OVERRIDE`) tries the resolution folders in turn with a scale
  and uses the first atlas that loads. So a smaller phone draws the
  960x640 or 480x320 sheet.
- **The atlas `hash` values are not checked:** the parser (0xbf84f0) reads
  only `texture_formats`, `linear_filter`, `name`, `width`, `height` and
  the positions. A new sheet with the same atlas XML should load.
- So the Discord logo = paint the `icon_instagram.png` rectangle of each
  sheet (Discord's white mark from discord.com/branding on #5865F2, inside
  the Instagram icon's own alpha for the rounded corners) and serve the
  three sheets in the asset update. Needs EA's 960x640 and 480x320 sheets
  (a phone's `files/.depot/gui_assets/<res>/social/`, or the box's pack).
  Not built.

## 6. The patch: `tools/rr3_community.py` v1 and v2

Decided by Tom (2026-11-09, #145). Code: `tools/asm/rr3_community.s`
(build line in the file; `--defsym=V2=1` builds v2). `rr3_build.py
patches`: `community` (v1, in b54-stable), `community@v2`. v2 = v1 plus
the Party Play button (§6.6); `--version 1` writes v1.

### 6.1 Where it writes

All in place, no code cave (`tables/lib-patch-sites.csv`, rows
`community-v1` and `community-v2`). Each range is code that, once the cases below are
rewritten, nothing reaches any more:

| Range | Was | Now |
|---|---|---|
| 0xd6d350..0xd6d3a0 | Facebook case after its check: server variable + EA URL | open the Facebook group |
| 0xd6d44c..0xd6d488 | R3 Website case, same | open `https://site.example.org/` |
| 0xd6d578..0xd6d5b8 | Twitter case, same | open the X account |
| 0xd6d644..0xd6d694 | YouTube case, same | open our channel |
| 0xd6d710..0xd6d730 | Get Support after its check: help flag (GOT 0x1f6e630) / EA Help | open Reddit (`b 0xd6d934` at 0xd6d738 kept, unreached) |
| 0xd6d748..0xd6d7b4 | Instagram case after its check, same as Facebook | open Discord |
| 0xd6d960..0xd6d988 | EA Help code (reached only from 0xd6d71c) | the Reddit URL |
| 0xd6d510..0xd6d524 | v2 only: Invite's case, first 5 instructions | open Party Play (§6.6) |
| 0xd6db3c..0xd6dcbc (v2: ..0xd6dccc) | EA Help code (reached only from 0xd6da84..0xd6da94) | `com_hook`, `relabel`, `hide`, the label texts |
| 0xd6de34 | setup: `bl 0x106aa4c` (`940BF306`, hides the ticket dot) | `bl 0xd6db3c` (`97FFFF42`, `com_hook`) |

Every case keeps its first three instructions (`mov w0, #1;
bl 0xcd906c; tbz w0, #0, 0xd6d934`), so offline the game shows its
connection error and opens nothing. The cleanup blocks 0xd6d804..0xd6d91c
and the shared open/free tail 0xd6d91c..0xd6d934 are no longer reached and
stay as they are. With v1, Invite's case (0xd6d510, and its code
0xd6da98..0xd6db3c, 0xd6dcec..0xd6dcf8) is untouched; v2 rewrites its
first five instructions (§6.6).

`rr3_patch_sites.py find 0xd6d2a0 0xd6e000` before: only
`rr3_prr_login.py` v2 (0xd6d710, 0xd6de34). Those two sites move to this
tool: `rr3_prr_login.py` v3 is v2 without them (v2's table rows retired).
`check` after `update`: no overlaps.

### 6.2 Link cases

Each case, after its check, puts a libc++ long `std::string`
(`{capacity | 1, length, data}`) over the URL into the handler's own frame
at `x29-0x90` (the slot the game used for the URL; the exit 0xd6d934 reads
only the stack guard) and calls 0x1cbc61c, the phone's browser, as the
game's tail 0xd6d920 did. 0x1cbc61c copies the string (the game freed its
own right after the call). Then `b 0xd6d934` (exit). The URL follows the
eight instructions (Get Support: at 0xd6d960).


### 6.3 Setup: labels and hides

0xd6ddac (`CommunityScreen` setup) calls `bl 0x106aa4c` at 0xd6de34 with
`x0` = a finder on the stack and `w1` = 0x656a7c99 (hides the support
ticket dot); `x19` = the screen. The new `bl com_hook` makes the same call
with the same registers, then:

| Call | Id | Text |
|---|---|---|
| `relabel` | 0x4e32 | `Join the Facebook community` |
| `relabel` | 0x4e34 | `Real Racing 3 on Reddit` |
| `relabel` | 0x5fd17249 | `Join our Discord` |
| `relabel` | 0x5fd1724c | `Visit the PRR website` |
| `hide` | 0x4e40 | EA Help logo |
| `hide` | 0x4e3d | Invite Facebook Friends button (its label is its child) |

`relabel` and `hide` are the same code as `rr3_prr_login.py` v2's
([prr-login-details.md](prr-login-details.md)): find the child with the
screen's vtable `+0x28`, `__dynamic_cast` to `GuiLabel` (type infos from
GOT 0x1f6dc98 / 0x1f6dd48), `std::string::assign` (0x15da06c), `SetText`
(0x10d5f38) with the label's own format bytes (`+0x240..+0x242`), free the
string; `hide` = find, then 0x10bd5f0. A missing widget is skipped. The
words are in the tool (`PARTS`, part `hook`, 96 words: 73 of code, 23 of
text).

### 6.4 Invite Facebook Friends in v1 (free button)

v1 only (b54-stable); v2 makes it Party Play (§6.6). Hidden by `com_hook` (last `hide`), its case untouched: `BTN_INVITE`
0x4e3d, label 0x4e3e, case 0xd6d510..0xd6d568 (connection check, then
0x151498c and the Facebook SDK invite 0xd6d040, dead on our servers), plus
its code 0xd6da98..0xd6db3c and 0xd6dcec..0xd6dcf8. Reserved for a later
feature (Tom, 2026-11-09). To use it: a new version drops the
`hide 0x4e3d` call (4 words in `com_hook`), rewrites the case after its
check (the section 4 Party Play recipe fits in place) and relabels 0x4e3e.

### 6.5 Checks

- `tools/tests/rr3_community_test.py` (unicorn), for v1 and v2: runs the whole handler
  from 0xd6d2a4 to its `ret` for every widget id (jump table included),
  online and offline; checks the URL each opens, the stack guard and the
  saved registers; runs `com_hook` (labels, format bytes, hides, the
  replaced call); rebuilds the asm and compares; the tool's patch / check
  / restore, v1 ↔ v2, and the prr-login v2 refusal. v2: Invite calls
  0x14a7f90 once with `[screen+0x158]` and "PartyPlayLocalScreen", online
  or offline, with no connection check and no link; `com_hook` relabels
  0x4e3e "Party Play" and hides only the EA Help logo.
- `rr3_patch_sites.py find 0xd6d510 0xd6d528` before v2: free.
- Not checked: that 0x1cbc61c opens these addresses on a phone (it did
  for EA's links), how a phone hands Discord / Reddit links to their apps,
  the labels' fit (the longest is 27 characters; EA's YouTube label is 32).

### 6.6 v2: Invite Facebook Friends → Party Play

Tom (2026-11-09): "re-enable the second facebook button, and use it to
[open] the Party Play menu". The entry is the call the community
`Party_Play.apk` makes from the main menu at 0xf1d698 (section 4,
[party-play-details.md](party-play-details.md)):
`ScreenManager::OpenScreen(this->+0x158, "PartyPlayLocalScreen")`,
0x14a7f90 with `x0` = the screen manager and `x1` = a C string
(0x404c10). In the Community handler `x19` = the screen in every case
(0xd6d2e4), so the same five instructions work at Invite's case,
written from its first instruction: Party Play is local, so no
connection check (the old check, the Facebook test 0x151498c and the
SDK call are no longer reached).

| Address | Develified | v2 |
|---|---|---|
| 0xd6d510 | `52800020` `mov w0, #1` | `F940AE60` `ldr x0, [x19, #0x158]` |
| 0xd6d514 | `97FDAED6` `bl 0xcd906c` | `F0FFB4A1` `adrp x1, 0x404000` |
| 0xd6d518 | `360020E0` `tbz w0, #0, 0xd6d934` | `91304021` `add x1, x1, #0xc10` |
| 0xd6d51c | `941E9D1C` `bl 0x151498c` | `941CEA9D` `bl 0x14a7f90` |
| 0xd6d520 | `370020A0` `tbnz w0, #0, 0xd6d934` | `14000105` `b 0xd6d934` |

`com_hook` v2: the `hide 0x4e3d` (3 words) becomes `relabel 0x4e3e`
"Party Play" (4 words), after the EA Help logo's `hide`; the text
follows the other labels. The hook grows from 0x180 to 0x190 bytes
(0xd6db3c..0xd6dccc, room to 0xd6dcec).

The "way in through the debug menu" (#126) is **Party Play › Force 2
Players**: it doesn't open the screen, it sets the player count the
screen checks (tweakable 713), so a race can start with fewer than two
controllers. The button and that setting are independent. Untested: a
race in Party Play at all, and whether Back returns to the Community
screen.

## 7. What is still needed

1. **Test in game** (#259): labels, links, hides, offline (v1, b54-stable);
   the Party Play button (v2).
2. **Discord logo** (left for later, Tom 2026-11-09): the three social
   sheets through our asset update (§5).
3. Server variables (section 3) are not needed for the links any more.
