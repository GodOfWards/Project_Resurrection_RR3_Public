# Settings: buttons we can reuse (research, 2026-11-08)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #464. Builds on
[`docs/details/menu-buttons-details.md`](../docs/details/menu-buttons-details.md)
§4 (widget list, handler, social row), [`docs/no-gplay.md`](../docs/no-gplay.md)
(#348) and [`docs/leaderboard-username.md`](../docs/leaderboard-username.md)
(#104/#162, the one Settings button already reused).

Static reading only (coordinator's go under Tom's standing research
approval, 2026-11-08): develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`), decrypted game text
(`game/text/decrypted/`). No emulator run, no patch, no build. **Nothing here
is tested in game.** Layouts: `game/gui/SettingsMenu.gui` (md5
`590f5797aed057427e6284c83ce9d2ff`, same as Tom's 2026-10-23 copy) and
`game/gui/CommunityScreen.gui` (md5 `bd427a9c061dd9b9f8abbca22f769eb5`),
pulled from Tom's A32 on 2026-11-08 and decrypted with `tools/rr3_nct.py`
(section 5).

**Decided and patched (Tom, 2026-11-09, #464):** Settings › Facebook
Logout and Community › Get Support become website buttons
(`rr3_prr_login.py` v2), and `rr3_no_gplay.py` v2 no longer hides Logout.
PR #503, [docs/prr-login.md](../docs/prr-login.md). Not tested in game.

Android only. This note maps and prices; **what each free button becomes is
Tom's decision** (candidate uses: offline mode toggle #309, PRR website /
login, Party Play #126/#145, music option #207, support links).

## 1. Every widget on the Settings screen

Setup 0x1514a64 (finds widgets), 0x1514ddc (social row layout),
0x1515070 (info label), refresh 0x1518388 → 0x1515764 (social buttons),
0x1518534, 0x1518740 (notifications), 0x1519238 (cloud / download row).
Click handler 0x1515d1c (event 1 = click, 3 = slider).

| Widget (member) | id | Label (key → English) | Click case | Today on our servers | Shown when |
|---|---|---|---|---|---|
| Effects volume (+0x2d0) | 0x4e24 | `GAMETEXT_EFFECTS_VOLUME` | 0x1515e24 (event 3) | works (local) | always |
| Music volume (+0x2d8) | 0x4e23 | `GAMETEXT_MUSIC_VOLUME` | 0x1515ee0 (event 3) | works (local) | always |
| Cloud Save (+0x2a0) `BTN_LOADSAVE_PROFILE` | 0x186a8 | "Cloud Save" in the layout | 0x1516050: feature bit 32 → `OpenScreen("ProfileLoadSaveScreen")`, else "feature off" pop-up | screen opens; server side **not checked** here | feature bit 11; hidden in a race |
| Change username (+0x2a8) `IMAGE_BUTTON_ENTER_PROMO_CODE` | 0x51f1bc4c | `GAMETEXT_ENTER_PROMO_CODE`, ours now | 0x1516418 | **taken** (`rr3_username.py`) | always, except in a race |
| Download All Assets (+0x2b0) `IMAGE_BUTTON_DOWNLOAD_ALL` | **0x529416d7** | `GAMETEXT_DOWNLOAD_ALL` | 0x1516260: if not already downloading and feature bit 31 → 0x15118a8 (`DownloadingPopup.xml`, ctor 0xda1bb0) | works (our asset host) | always, except in a race; disabled while downloading |
| Downloading indicator (+0x2b8) | 0x542ba78f | (layout) | none | not a button | only while downloading (0x1519304) |
| Notifications toggle (+0x318) | **0x5b70b662** | (layout) | 0x15163cc: flips `[mgr+0x1761]` via 0x153a254 → 0x12f1f3c (local notification setting) | works (local) | only when 0x12bba4c && !0x12bba54 (Java permission state, not traced) |
| Register for notifications `BTN_REGISTER_FOR_NOTIFICATIONS` | **0x62fc8b0d** | `GAMETEXT_REGISTER_FOR_NOTIFICATIONS_BUTTON` "REGISTER FOR NOTIFICATIONS" | 0x15164e4: 0x12f21d8, context pop-up (`GAMETEXT_REQUEST_NOTIFICATIONS_PERMISSION_POPUP_BODY`) then the Android permission request | works (OS only, no server) | hidden at 0x1518818, shown by a callback only while the permission can still be asked (0x12bba80 / 0x12bbaac) |
| Facebook Login (+0x2e0) | 0x186d8 | 0x1869f `GAMETEXT_LOGIN` | 0x1515f24 | never shown: `rr3_prr_social.py` keeps us logged in | social row, not logged in |
| Facebook Logout (+0x2e8) | 0x186d4 | 0x186ba `GAMETEXT_LOGOUT` | 0x1515e98: shows +0x2f0, disables itself, Facebook vfunc +0x10, "Logged Out" pop-up | logs out until next start | **hidden by `rr3_no_gplay.py` fblogout** (0x15158b0) |
| Logout spinner (+0x2f0) | 0x529416d6 | (layout) | none | not a button | hidden at setup, shown by the Logout case |
| Google Play Sign in, green (+0x2f8) | 0x186dc | (layout) | 0x1515fe4: sign-in pop-up 0x1512078 | dead (no Play Games) | **hidden by `rr3_no_gplay.py` ui** (0xcd77e0 → false) |
| Google Play Sign out (+0x300) | 0x51d22ef7 | (layout) | 0x1515dcc | dead | same |
| Apple Sign in / out (+0x308/+0x310) | 0x5d708564 / 0x5d70856a | `GAMETEXT_APPLE_SIGN_IN` | 0x15160d8 / 0x15163f4 | never on Android (0xcd7808 false) | never |
| Lock event (+0x350) `BTN_LOCK_EVENT`, icon `SYMBOL_LOCK_ICON` (+0x348) | by name | (layout) | 0x1516524: text-entry pop-up "Password:" (`GAMETEXT_TWITTER_SIGNIN_PASS`), result not traced | developer tool, not traced | feature bit 41 **and** in a race |
| Info label | 0x186a7 / 0x56c3f537 | built in code: " CC Server: …", " Starlight Env: […]", `asset_list_updates.info` version | none | text only | feature bit 84 |
| Status labels | 0x529416d9, 0x646178ee, 0x554b0384 | set from 0x1519490 / 0x1519720 | none | not traced | feature bit 83 |

Corrections to `menu-buttons-details.md` §4 (it guessed): 0x529416d7 is
**Download All Assets** (not an unknown pop-up); 0x5b70b662 is the
**notifications toggle** (not Download All); 0x62fc8b0d is **Register for
notifications**; +0x2f0 is a second widget, 0x529416d6 (the setup builds
0x529416d7 with `orr #1`, 0x529416d6 without).

### Social row (0x1514ddc, 0x1515764)

Containers shown or hidden with 0x106d1b4 by network: 0x529415c6
(Facebook, 0xcd74a0(0)), 0x569c395b (network 2, not identified),
0x529415e5 (Google Play, 0xcd77e0), 0x5d70855d (Apple, 0xcd7808); layout
ids 0x5d7088a8 / ae / b4 for 1, 2 or 3 networks; header label 0x523fc8c3
hidden when no network is on. The handler ignores clicks on 0x569c395c /
0x569c395d (`cmp 0x2b4e1cae, id lsr #1`).

The whole row (all six buttons and the header) is hidden when
0x152c328(mgr+0x478) is false, `[game+0x14a8]` ≠ −1 (not identified),
feature bit 17 is off, or `[game+0x1c0]` == 1 (in a race, i.e. Settings
opened from the pause menu; logs "Hiding all of the social buttons").

## 2. Free buttons: what reuse costs

Tom (2026-11-08): the Facebook and Google Play buttons are "completely
nuked" on Settings with the current patches, but they stay on the reuse
list. They are the six social buttons below.

Three things a reuse needs:

1. **Visible.** Every free button is hidden today by game code or by our own
   patch, so a reuse must show it (one `bl 0x10bd3d8` Show at the right
   place) and live with the row's own hide rules (section 1: never in a race).
2. **Re-pointed.** Each button has its own case in 0x1515d1c. Its body is
   ours to rewrite in place: `bl <our code>` + `b 0x1516394` (handler exit)
   needs no cave when the target already exists, e.g. the PRR login code
   0x1583904 (`rr3_prr_login.py`, works in game since b48; it reads no
   argument and returns with `ret`; calling it from here instead of from
   the debug menu's `std::function` is **to verify**). The rest of a
   rewritten case is dead code and can hold up to ~15 instructions of new
   code.
3. **Relabelled.** No Settings label key is in the lib (`GAMETEXT_LOGOUT`,
   `GAMETEXT_REGISTER_FOR_NOTIFICATIONS_BUTTON`, … are only in
   `SettingsMenu.gui`). Options, in order:
   - **lib `SetText` at setup**, as `rr3_username.py` v4 did for its button
     (find the child `GuiLabel` by id, cast, build a `std::string`,
     `SetText` 0x10d5f38): ~90 bytes for one button; one shared helper
     taking (label id, text) pairs would do several. Each child
     label id is in section 5. The button image does not change (the
     Google Play button stays green with its logo).
   - change the key's game text: changes every screen using that key, in
     every language file; game data, not lib. Not recommended.
   - edit `SettingsMenu.gui`: per-phone data file, may be replaced by a
     data download.

| Button | Visible today? | To show it | Re-point | Notes / risks | Rank |
|---|---|---|---|---|---|
| **Facebook Logout** 0x186d4 | no (`no-gplay` fblogout) | the develified refresh already shows it (we are always logged in): reuse = drop the `fblogout` part, i.e. keep 0x15158b0 `bl 0x10bd3d8` | case 0x1515e98..0x1515edc (17 instr), free | reverses Tom's "Logout goes" (#348) and needs a new `rr3_no_gplay.py` version or the reuse in that tool (same site, 0x15158b0); hidden in a race | **1** |
| Google Play Sign in (green) 0x186dc | no (`no-gplay` ui) | the GP pair only runs while 0xcd77e0 is true; with `ui` it is false, so new code must Show both container 0x529415e5 and +0x2f8 (two sites, or a few instructions in a dead case) | case 0x1515fe4..0x1516050 (27 instr), free | green Google image stays; must not flip 0xcd77e0 back (that brings back every Google Play prompt) | 3 |
| Google Play Sign out 0x51d22ef7 | no | as Sign in, +0x300 | case 0x1515dcc, free | same | 4 |
| Facebook Login 0x186d8 | no (we are logged in) | refresh 0x1515864..0x15158c4 hides it on the logged-in branch; one Show there | case 0x1515f24, free | sits in the same slot as Logout: Login **or** Logout, not both, unless both are shown | 2 (if Logout stays gone) |
| Apple Sign in / out | never on Android | container 0x5d70855d and the button need Show; 0xcd7808 false | cases 0x15160d8 / 0x15163f4 | layout of an Apple button (image) | 5 |
| Register for notifications 0x62fc8b0d | **yes, until the permission is granted** (Tom saw it) | force Show at 0x1518818 (`Hide` → `Show`) and skip the callback | case 0x15164e4..0x1516520, free | then the game never asks for the notification permission (Android 13+); visible row next to Cloud Save / username | 2 |

Patch sites (`tools/rr3_patch_sites.py find`, 2026-11-08): the whole
handler 0x1515d1c..0x15166d8 is free except 0x1516438..0x1516450 and
0x151646c (`rr3_username.py`); 0x1514a64..0x1514dd8 free except 0x1514b54
(`rr3_username.py` v4/v5 hook); 0x1515764..0x1515a7c free except 0x15158b0
(`rr3_no_gplay.py` fblogout); 0x1514ddc..0x151506c, 0x1515070..0x1515598,
0x1518388..0x1518530, 0x1518740..0x151888c, 0x1519238..0x1519420 free.

Free cave space (`caves --kind code`): 316 bytes at 0x158456c (the debug
physics cave, shared by the `rr3_prr_*` tools), 120 at 0x1bb4c88, 80 at
0x1c117b0, 60 at 0x1bac904, 56 at 0x1b4ff48, ≤20 elsewhere. A relabel
helper fits; the dead case bodies of re-pointed buttons add room.

Not free (keep): volumes, Cloud Save (unless its server side turns out to
be dead; separate question), Change username (ours), Download All Assets,
notifications toggle, the status/info labels.

## 2b. Community screen: free buttons (Tom, 2026-11-08: add them)

**Decided and patched (Tom, 2026-11-09, #145):** `rr3_community.py` v1
gives every Community button a PRR link (Get Support → Reddit, so
`rr3_prr_login.py` v3 drops its Community part). **Free button left:
Invite Facebook Friends** (`BTN_INVITE` 0x4e3d, label 0x4e3e, case
0xd6d510), hidden by v1 and kept for a later feature
([docs/community-screen.md](../docs/community-screen.md)). **v2 (Tom,
2026-11-09) uses it: PARTY PLAY**, opening the Party Play screen; no
Community button is free any more. The table below is the state before.

From [`docs/details/community-screen-details.md`](../docs/details/community-screen-details.md)
§2 (handler 0xd6d2a4); not re-traced. Every case starts with the connection
check 0xcd906c. Community buttons are always visible (no hide rules) and
the screen is not reachable from a race. Tom's b52 screenshot: the two free
buttons still show their Facebook and EA Help images, and R3 Website
already shows the Project Resurrection logo (game data).

| Button | id / case | Today | Re-point | Notes |
|---|---|---|---|---|
| **Invite Facebook Friends** | 0x4e3d / 0xd6d510..0xd6d568 | Facebook SDK invite (0xd6d040): dead | rewrite the case in place (~22 instructions after the connection check) | no image of its own (shares the Facebook icon above it) |
| **Get Support** | 0x5254d3ea / 0xd6d704..0xd6d738 (+0xd6d960..) | EA Help page `help.ea.com` (fixed URL 0x451986, **in-game** browser 0x1cbcb14, title `GAMETEXT_HELPSCREEN_SUPPORT`): dead | rewrite the case in place, or only swap the URL / `bl 0xcd7b18` | EA Help image above it |
| Follow us on Instagram | 0x5fd172e8 | link | — | decided: Party Play (#145) |
| Like us on Facebook, Twitter, YouTube, R3 Website | — | links through server variables | none needed: the server sets the URL | open with 0x1cbc61c (external) |

Two URL openers are already in the lib: **0x1cbcb14(url, title)** = in-game
browser (used by Get Support and by `rr3_prr_login.py`), **0x1cbc61c(url)**
= the phone's browser (used by the Community links and the debug menu's
"External Browser" entry 0xe54a00; `analysis/player-secret.md` §10).

Relabel: the Community labels are also layout text, so the same `SetText`
approach applies (label ids in section 5).

## 3. Fit with the candidate uses (facts only, Tom decides)

- **PRR website / login**: cheapest. The login code exists (0x1583904,
  in-game browser); a freed case calls it with two instructions, plus a
  relabel. An external-browser variant needs the same code to end with
  0x1cbc61c(url) instead of 0x1cbcb14(url, title): a second entry point
  and a few instructions in `rr3_prr_login.py`'s own slice or a cave.
- **Offline mode toggle (#309)**: a button can call a toggle; showing
  on/off needs a label `SetText` at refresh (or a pop-up). The notifications
  toggle widget is a real toggle but is in use.
- **Party Play**: already decided as Community › Instagram (#145).
- **Music option (#207)**: no free button near the volume sliders; a freed
  social button could open a pop-up.
- **Support links**: opening a URL = the in-game browser 0x1cbcb14 (used by
  `rr3_prr_login.py`), a few instructions plus the URL string.

## 4. Needed / untested

- Layouts: done (section 5). Whether AutoLayout really closes the gap of a
  hidden button: to see in game.
- In game: which rows show on Tom's phone with b51/b52 (Register for
  notifications visible? social header label still shown with every
  button hidden?).
- 0x1583904 called from the Settings handler (not from the debug menu).
- Not traced: `BTN_LOCK_EVENT` password result, labels 0x529416d9 /
  0x646178ee / 0x554b0384, network 2 (0x569c395b), `[game+0x14a8]`, the Java
  notification-permission state (0x12bba4c / 0x12bba54 / 0x12bba80).

## 5. The layouts (`SettingsMenu.gui`, `CommunityScreen.gui`)

Decrypted 2026-11-08 (`python3 tools/rr3_nct.py --lib LIB IN.gui OUT.xml`).
They confirm every id in section 1 and add what the code can't show.

### Settings, `BOTTOM_FRAME` (0x5344afbb)

| Row | Widget (id_string, id) | Image | Label (id, key) |
|---|---|---|---|
| `CHECKBOXES_LAYOUT` | `CHK_ALLOW_NOTIFICATIONS` 0x5b70b662 (`GuiButtonToggle`) | frame | 0x5b0f5537 `GAMETEXT_ALLOW_NOTIFICATIONS_TOGGLE` |
| | `BTN_REGISTER_FOR_NOTIFICATIONS` 0x62fc8b0d | `common/btn_sort.png` (orange) | 0x62fc8a9f `GAMETEXT_REGISTER_FOR_NOTIFICATIONS_BUTTON` |
| `CLOUDCELL_ROW` (AutoLayout, flow horizontal from the left, 15–20 px gaps) | `BTN_LOADSAVE_PROFILE` 0x186a8 | orange | 0x186a9 `GAMETEXT_CLOUD_SAVE_HEADER` |
| | `IMAGE_BUTTON_ENTER_PROMO_CODE` 0x51f1bc4c | `common/btn_sort.png` | 0x51f1bc4d (ours) |
| | `IMAGE_BUTTON_DOWNLOAD_ALL` 0x529416d7 | | 0x529416d8 `GAMETEXT_DOWNLOAD_ALL`; child `DOWNLOAD_ALL_LOADING_ICON` 0x542ba78f |
| `SOCIAL_ROW` › `BUTTON_LAYOUT_FRAME` 0x548e2c4c (AutoLayout, flow horizontal, **centred**) | `FRAME_FACEBOOK_BUTTONS` 0x529415c6: `BTN_FACEBOOK_LOG_IN` 0x186d8, `BTN_FACEBOOK_LOG_OUT` 0x186d4, `FACEBOOK_BTN_LOAD_ICON` 0x529416d6 | both `common/btn_facebook.png` (blue) + `GuiImage` `common/fb_logo.png` (0x186af / **0x186bb**) | Login 0x1869f `GAMETEXT_LOGIN`; Logout **0x186ba** `GAMETEXT_LOGOUT` |
| | `FRAME_YOUKU_BUTTONS` 0x569c395b (network 2 = **Youku**): `BTN_YOUKU_LOG_IN` 0x569c395c, `BTN_YOUKU_LOG_OUT` 0x569c395d | `btn_facebook_logout.png` + `social/youku_logo.png` | `GAMETEXT_LOGIN` / `GAMETEXT_LOGOUT` (0x575a4b62 / 0x575a4b61) |
| | `FRAME_GOOGLE_PLUS_BUTTONS` 0x529415e5: `BTN_GOOGLE_PLUS_LOG_IN` 0x186dc, `BTN_GOOGLE_PLUS_LOG_OUT` 0x51d22ef7 | `social/btn_google_play_login.png` (green, logo in the image) / `_white.png` | 0x186dd `GAMETEXT_GOOGLE_PLUS_LOGIN` / 0x186da `GAMETEXT_GOOGLE_PLUS_LOGOUT` |
| | `FRAME_APPLE_BUTTONS` 0x5d70855d: `BTN_APPLE_SIGN_IN` / `_OUT` | `common/btn_rounded_white.png` + `apple_sign_in_icon.png` | 0x5d787d5f / 0x5d708547 |
| `SOCIAL_ROW` › `SOCIAL_FREE_BANNER` 0x523fc8c3 | "Get 5 Free" gold call-out (`FACEBOOK_CALLOUT_FREE_GOLD` 0x9068) with arrows 0x5d7088a8/ae/b4 (`ARROW_LAYOUT_FRAME` 0x548e2c4b) | | |

Status bars (labels set by code, section 1): `LBL_RACE_TEAM_ID` 0x554b0384,
`DATA_VERSION` 0x56c3f537, `LBL_PLAYER_ID` 0x529416d9, `LABEL_VERSION`
0x186a7, `LBL_REV_ID` 0x646178ee ("Starlight: …").

What follows for reuse:
- **Gaps:** both rows are AutoLayouts, so a hidden button leaves no hole
  and a re-shown one takes its place (to see in game). The social row is
  centred: one button shows in the middle.
- **Facebook Logout:** the blue `btn_facebook.png` stays; the Facebook logo
  is its own widget (0x186bb) and can be hidden by id (0x106aa4c). Label
  0x186ba: auto-fit, no `forceUppercase`, box 0.663 × 0.543 of the button.
  A relabel is the username v4 recipe with label id 0x186ba.
- **Google Play Sign in:** the Google Play look is in the button image
  itself (`btn_google_play_login.png`); only the label (0x186dd) can change
  from the lib.
- **Register for notifications:** plain orange button like Cloud Save and
  username; label 0x62fc8a9f, same box as the username label.
- The "Get 5 Free" Facebook gold banner (`SOCIAL_FREE_BANNER`) is shown
  and hidden by the same code as the row (0x1514ddc); worth watching in
  game if the Facebook buttons come back.

### Community (`FRAME` 0x4e20, fixed positions, no AutoLayout)

Every button is the same orange `common/btn_sort.png`; the logos are
separate `GuiImage` widgets placed above the buttons.

| Button | id | Label (id, key) | Logo above it |
|---|---|---|---|
| Like us on Facebook | `BTN_FACEBOOK` 0x4e3a | 0x4e32 | `IMG_FACEBOOK` 0x4e35 `social/icon_facebook.png` |
| **Invite Facebook Friends** | `BTN_INVITE` 0x4e3d | **0x4e3e** `GAMETEXT_INVITE_FACEBOOK_FRIENDS` | none (sits under Like us on Facebook) |
| **Get Support** | `BTN_SUPPORT` 0x5254d3ea | **0x4e34** `GAMETEXT_GET_SUPPORT`; child `SUPPORT_NOTIFICATION_DOT` 0x656a7c99 (ticket count) | 0x4e40 `social\ea_help_logo.png` (no id_string) |
| Twitter / YouTube | 0x4e43 / 0x4e45 | 0x4e44 / 0x4e46 | `IMG_TWITTER` / `IMG_YOUTUBE` |
| Instagram | 0x5fd172e8 | 0x5fd17249 | `IMG_INSTAGRAM` |
| Visit the R3 Website | 0x5fd172f0 | 0x5fd1724c | `GuiSymbolLabel` 0x5fd829cd (a symbol, not an image: that is how b52 shows the Project Resurrection logo) |

For reuse: Community buttons need only a label (`SetText` on 0x4e3e or
0x4e34). The EA Help logo 0x4e40 can be hidden by id or swapped for
another image in a data change; Get Support's ticket dot should stay hidden
(check in game).

