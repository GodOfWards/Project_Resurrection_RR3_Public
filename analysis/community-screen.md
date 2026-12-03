# Community screen: buttons, links and Party Play

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts. Based on the latest develified.apk
from the Project Resurrection Discord, one APK for every GPU (develified md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Addresses are virtual.

Issue: [#145](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/145).
Goal: point the Community screen's buttons at our own links, and maybe use
one to open Party Play ([#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126)).
Static analysis only. Nothing patched, built or tested in game.

## Result

- Five of the seven buttons open a URL taken from a **server variable**,
  with EA's URL built into the code as the default. Our Cloudcell server
  can set those variables (subsync 10712), so the links can change **with
  no lib patch** (untested).
- Get Support opens a fixed EA Help URL (or another help path, below).
  Invite Facebook Friends goes through the Facebook SDK. Changing either one
  needs a lib patch.
- Any button's click case can open the Party Play screen with a 5-instruction
  in-place patch, the same call that `Party_Play.apk` makes from the main
  menu. No code cave needed.
- Button labels are in `text_<lang>.txt` (`analysis/gametext.md`).

## Screen

`FrontEnd2::CommunityScreen` derives directly from `GuiScreen` (RTTI 0x1e65c80,
vtable 0x1e65998, constructor 0xd6cc60, which calls the `GuiScreen`
constructor 0x10a2a20). Layout `CommunityScreen.xml` (0x3e5d1c, loaded around
0xd6de0c), on the phone `.depot/gui/processed/CommunityScreen.gui`. That
file is RC4 like `.nct` (`analysis/gui-format.md`) but not in the repo, so
the click ids below come from the code, not the XML.

## Click handler 0xd6d2a4

Called with `(this, event, widget)`. It acts only on event 1 (click), casts
the widget (`__dynamic_cast`) and switches on its id at `widget+0x34`:
ids 0x4e3a..0x4e45 through a halfword jump table at 0x4d0470 (base 0xd6d344),
plus three compares for the larger ids.

| Button | Widget id | Case | Action |
|---|---|---|---|
| Like us on Facebook | 0x4e3a | 0xd6d344 | URL: server variable `CommunityFacebookLink`, default `https://www.facebook.com/realracing/` |
| Invite Facebook Friends | 0x4e3d | 0xd6d510 | check 0x151498c, then 0xd6d040 (Facebook invite, `SocialMediaInvitePopup.xml` path; not traced further) |
| Follow us on Twitter | 0x4e43 | 0xd6d56c | URL: `CommunityTwitterLink`, default `https://www.twitter.com/realracing` |
| Subscribe to our YouTube channel | 0x4e45 | 0xd6d638 | URL: `CommunityYouTubeLink`, default `https://www.youtube.com/user/RealRacingEA` |
| Get Support | 0x5254d3ea | 0xd6d704 | flag at GOT 0x1f6e630 set: virtual call `[obj]+0xc0` (another help path, maybe Helpshift; not traced). Else URL from 0xcd7b18, hard-coded `https://help.ea.com/in/help-top-issues/?product=real-racing-3`, opened by 0x1cbcb14 with the title `GAMETEXT_HELPSCREEN_SUPPORT`; on failure a `GAMETEXT_ERROR` / `GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL` popup |
| Follow us on Instagram | 0x5fd172e8 | 0xd6d73c | URL: `CommunityInstagramLink`, default `https://www.instagram.com/realracingea` |
| Visit the R3 Website | 0x5fd172f0 | 0xd6d440 | URL: `CommunityR3WebsiteLink`, default `https://www.ea.com/games/real-racing/real-racing-3` |

Which button carries which id comes from the link names, not from the
layout. The Invite and Get Support rows are the two that are left over, so
they are inferred.

Every case first calls 0xcd906c(1). It returns false and shows
`GAMETEXT_PROMPT_CONNECTION_ERROR` when the game thinks it is offline
(inferred from the popup text).

The five link cases all do the same thing:

```
key  = "Community...Link"                  ; std::string, copied inline
dflt = "https://..."                       ; std::string, copied inline, fixed length
ServerVariableService::GetString(svc, key, dflt, out)   ; 0x13c2654
open out                                   ; 0x1cbc61c (opens the URL; inferred)
```

The defaults are copied with fixed-size loads and stores (16-byte `ldp q`
plus a few immediate bytes), so a longer URL can't be written over the string
in `.rodata`. Changing a default in the lib needs a code change, not a string
edit. The server variable avoids that.

## ServerVariableService

`ServerVariableService` (RTTI name 0x5210af, vtable 0x1ed1080, singleton in
GOT 0x1f6d7a8) holds a `std::map<string, string>` at `+0x60`.

- `GetString` 0x13c2654: `out = map.count(key) ? map[key] : default`.
- **Request** 0x13c1f70: subsync **10712 / 4373**, payload one u32 (from a
  virtual call; not traced). Already seen in the 2026-10-13 log
  (`Sub Sync Queued: 10712`) and in the b20 captures.
- **Reply** parser 0x13c20f4 (bound with `std::bind` as a `BinaryBlobRef`
  callback). An empty reply leaves the map unchanged. Otherwise it **clears
  the map** and reads:

  | Field | Format |
  |---|---|
  | count | u32 |
  | per entry: key | u32 length + bytes (0x1cbde10 / 0x1cbdecc, the same as `rr3_cc_blob.string`) |
  | per entry: value | u32 length + bytes |

  It then saves the map (0x13c2560: key `ServerVariables`, `m_Variables`,
  file `vars.dat`) and notifies listeners (list at `+0x38`).
- Debug window (0x13c2e98..0x13c3190): `server_variables`, `Force Sync`,
  `Clear`, `Allow Modifications (Local Only)`, `Filter (inc,-exc)`,
  `Add new Server Variable (Local Only)`. Where it sits in the debug menu is
  not checked. It could set a link on one phone for a test without a
  server (untested).

Caveat: the reply replaces **every** server variable, not only ours. Other
features read server variables too (`PingServer*`, `OMP_*`,
`Showcase_SaleLengthHrs`, ...). A 10712 answer from our server must carry
every variable those features need, or answer nothing. Which variables the
community server sends today is not known. A capture of its 10712 reply
would show them.

## Party Play from a Community button

`Party_Play.apk` opens Party Play from the main menu with
`ScreenManager::OpenScreen(this->+0x158, "PartyPlayLocalScreen")`
(0x14a7f90, string 0x404c10; `docs/details/party-play-details.md`).
`+0x158` is `GuiScreen`'s screen manager: `GuiScreen`'s own code uses it the
same way (0x10a4300). `CommunityScreen` is a `GuiScreen`, and `x19` holds
`this` at every case entry of the click handler.

So one case can become, in place (20 bytes, the rest of the case is dead
after the branch):

```
ldr  x0, [x19, #0x158]
adrp x1, 0x404000
add  x1, x1, #0xc10        ; "PartyPlayLocalScreen"
bl   0x14a7f90
b    0xd6d934              ; handler exit
```

This skips the 0xcd906c connection check, which Party Play doesn't need.
0xd51d7c is a ready-made function that does the same open, but it then also
calls 0x152c1c8(…+0x478, 60, 1) (unknown), so the inline version is safer.

`tools/rr3_patch_sites.py find 0xd6d2a0 0xd6dd10`: free.

Decided (2026-10-21): the **Instagram** case (0xd6d73c). Bytes in
`docs/details/community-screen-details.md` §4.

## Plan (devel and Tom, 2026-10-21)

Facebook -> Discord, Twitter -> Twitter, YouTube -> YouTube, R3 Website ->
devel's website (all four through server variables), Instagram -> Party
Play (lib patch). Invite Facebook Friends and Get Support: game features,
undecided. Summary: `docs/community-screen.md`.

## Open questions

1. What the community server answers to 10712 today, and whether our server
   should answer it (it would need the full variable list).
2. Whether the debug window's local variables survive a sync (the reply
   clears the map).
3. Get Support's other path (flag GOT 0x1f6e630, `[obj]+0xc0`), and whether
   0x1cbcb14 opens an in-game web view or the browser.
4. Logos and hiding a button: `CommunityScreen.gui` can now be decrypted
   with `tools/rr3_nct.py` (`analysis/gui-format.md`, #113); a copy from a
   phone is needed.
5. Whether Party Play opened from the Community screen behaves like the
   `Party_Play.apk` route (Back button, return screen).
