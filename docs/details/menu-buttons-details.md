# Menu buttons: Community, Help & About, Settings (detailed)

Every button's widget id, click case and action on the Community, Help &
About and Settings screens, the setup code that hides buttons, and where
the Google Play sign-in comes from. Summary:
[menu-buttons.md](../menu-buttons.md). Issues:
[#145](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/145),
[#348](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/348),
[#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126).

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Every address below is in the
> `libRealRacing3.so` (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`,
> `game/develified-libRealRacing3.so.gz`). In `.text` and `.rodata` the
> virtual address equals the file offset. Java: develified
> `game/dex/classes2.dex`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static analysis only (2026-11-05). Nothing patched, built or tested in
game. Screenshots: Tom's b51-alpha. Widget ids come from the code; which
label sits on which id is inferred from what each case does, until the
`.gui` layouts confirm it (section 7).

## 1. Method (to reproduce)

1. `llvm-objdump -d --no-show-raw-insn` the lib. Read `.rela.dyn`
   (`R_AARCH64_RELATIVE` addends) to resolve vtables and typeinfo.
2. Find the class's typeinfo name (`N9FrontEnd28HelpMenuE` 0x5053ba,
   `N9FrontEnd212SettingsMenuE` 0x52ce39), the typeinfo whose name slot
   points at it, and the vtables whose typeinfo slot points at that.
3. The second (listener) vtable's slot 2 is a thunk `sub x0, x0, #0x240;
   b <OnGuiEvent>`: Community 0xd6dd08 → 0xd6d2a4, Help 0x10a4cd8 →
   0x10a4110, Settings 0x15166dc → 0x1515d1c.
4. Each handler: `(this, event, widget)`. It casts the widget
   (`__dynamic_cast` 0x1e17c80) and switches on its id at `widget+0x34`.
   Event 1 = click (Settings also handles event 3, slider change).

Helpers used throughout: `FindChild(id)` = vfunc +0x28 on the screen;
0x10bd3d8 = Show; 0x10bd5f0 = Hide; 0x106aa4c = find child by id and
hide it; 0xcfea60(set, bit) = feature bit test (bitset in GOT 0x1f6d658);
0xcd80c0(1, callback) = connection check with an error pop-up; 0x14a7f90
= `ScreenManager::OpenScreen(mgr, name)`.

## 2. Community (`FrontEnd2::CommunityScreen`)

From [community-screen-details.md](community-screen-details.md)
(handler 0xd6d2a4; that doc's lib is the same develified lib). What each
becomes with `rr3_community.py` v1: that doc's §6.

| Button | Widget id | Case |
|---|---|---|
| Like us on Facebook | 0x4e3a | 0xd6d344 |
| Invite Facebook Friends | 0x4e3d | 0xd6d510 (`rr3_community.py` v2: Party Play; v1: hidden) |
| Follow us on Twitter | 0x4e43 | 0xd6d56c |
| Subscribe to our YouTube channel | 0x4e45 | 0xd6d638 |
| Get Support | 0x5254d3ea | 0xd6d704 |
| Follow us on Instagram | 0x5fd172e8 | 0xd6d73c (Discord with `rr3_community.py` v1) |
| Visit the R3 Website | 0x5fd172f0 | 0xd6d440 |

## 3. Help & About (`FrontEnd2::HelpMenu`)

Layout `HelpScreen.xml` (0x3ef3b3, loaded at 0x10a4de0). Vtables
0x1eb27a8 / 0x1eb2a88. The handler stores the clicked id at
`this+0x2d8`.

### 3.1 Click handler 0x10a4110

| Button | Widget id | Case | Action |
|---|---|---|---|
| About | not found | - | no case in the handler; 0x5243afa4 and 0x4e37 reach the switch but do nothing. Probably the screen's own text (version, Player ID) |
| User Agreement | 0x581ac5a0 | 0x10a42cc | URL `https://tos.ea.com/legalapp/WEBTERMS/` + language (table 0x1eb2c50, indexed by `[[GOT 0x1f6d710]]+4` − 1, default 0x469764) + `/PC/`; title `GAMETEXT_USER_AGREEMENT` |
| Privacy & Cookie Policy | 0x4e2b | 0x10a42cc → 0x10a43d8 | same, `…/WEBPRIVACY/…`, title `GAMETEXT_PRIVACY_POLICY` |
| Game Manual | 0x4e25 | 0x10a433c | if 0x12acf1c() is true: 0xe90220(0) (not traced). Else the local file `help/help-<lang>.html` (language table 0x1eb2bf8), shown with title `GAMETEXT_GAME_MANUAL`; missing file logs "Help file %s not found." (HelpMenu.cpp:398) |
| Support | 0x5243afa5 | 0x10a437c | 0x12bb6ec() false: `AppleTVSupportPopup.xml`. Else connection check 0xcd80c0, then flag GOT 0x1f6e630 set → `[[GOT 0x1f6dac8]]` vfunc +0xc0, otherwise EA Help with title `GAMETEXT_HELPSCREEN_SUPPORT`. Same path as Community › Get Support |
| Credits | 0x11647 | 0x10a4268 | 0x1095f60 on the credits panel (`this+0x290`, built from `CreditsOrder.json`, HelpMenu.cpp:233), Show it, Hide the main panel 0x4e36 |
| (Credits Back) | 0x4e38 | 0x10a4350 | Hide `+0x290`, Show 0x4e36 |
| Your Data Choices | 0x5dca2c25 | 0x10a4300 | `OpenScreen(this+0x158, "LegalAndPrivacySettingsScreen")` (EA consent / marketing; `LegalAndPrivacySettingsScreen.xml`) |
| Autoplay Ads | 0x5bb159ea | 0x10a4314 | new 0x3f0-byte object (0xaab954, `AutoPlayAd_RewardPopup.xml`), pushed with 0x150a8c4 |
| Impressum (hidden) | 0x5ab867fd | 0x10a41c8 | pop-up `GAMETEXT_VISIT_IMPRESSUM_POPUP_BODY`, URL `https://www.ea.com/de-de/legal/impressum-swiss`, title `GAMETEXT_IMPRESSUM` |

Web pages open through 0x14cac3c (when 0x12bb6ec() is true and
`[[[GOT 0x1f6d5d8]]+0x10500]+0xe4` ≠ 2), else 0x14cae6c (when 0x12bb708()),
else 0xe81e5c (URL and title). Which is the in-game browser and which the
external one is not checked.

### 3.2 Setup ~0x10a3fd0 (which buttons are hidden)

Shows the main panel 0x4e36, collects the buttons (0x106cf04), then hides
by id (0x106aa4c):

| Condition | Hidden |
|---|---|
| feature bit 27 off | User Agreement 0x581ac5a0, Privacy 0x4e2b, Your Data Choices 0x5dca2c25 |
| feature bit 24 off | Game Manual 0x4e25, Support 0x5243afa5 |
| `[[GOT 0x1f6dc88]]+0x1c0` == 1 | Your Data Choices 0x5dca2c25, Credits 0x11647 |
| always | 0x655b3a59 (unknown) |
| earlier, 0x10a35cc | Impressum 0x5ab867fd (condition not traced) |

So reusing a Help & About button means changing its click case (as for
Instagram), plus making sure the setup leaves it visible.

## 4. Settings (`FrontEnd2::SettingsMenu`)

Layout `SettingsMenu.xml` (0x3b471e, loaded at 0x1514a14). Vtables
0x1ee6150 / 0x1ee6428. On the phone `SettingsMenu.gui` (Tom's copy
2026-10-23, md5 `590f5797aed057427e6284c83ce9d2ff`, not in the repo;
`analysis/leaderboard-username.md` section 9).

### 4.1 Widgets found at 0x1514a64

| Member | Widget id | Button |
|---|---|---|
| +0x2a0 | 0x186a8 | Cloud Save (`BTN_LOADSAVE_PROFILE`) |
| +0x2d0 | 0x4e24 | Effects volume slider |
| +0x2d8 | 0x4e23 | Music volume slider |
| +0x2a8 | 0x51f1bc4c | Enter Racing Code, now Change username (`rr3_username.py`) |
| +0x2b0 | 0x529416d7 | Download All Assets (`IMAGE_BUTTON_DOWNLOAD_ALL`; #464) |
| +0x2b8 | 0x542ba78f | downloading indicator, shown only while downloading (#464) |
| +0x2f0 | 0x529416d6 | Logout spinner, shown by the Logout case (#464) |
| +0x2e0 | 0x186d8 | Facebook Login |
| +0x2e8 | 0x186d4 | Facebook Logout |
| +0x2f8 | 0x186dc | Google Play Sign in (green) |
| +0x300 | 0x51d22ef7 | Google Play Sign out (inferred) |
| +0x308 | 0x5d708564 | Apple Sign in |
| +0x310 | 0x5d70856a | Apple Sign out |

### 4.2 Click handler 0x1515d1c

| Widget id | Case | Action |
|---|---|---|
| 0x4e24 / 0x4e23 (event 3) | 0x1515e24 / 0x1515ee0 | effects / music volume (0x1403544 / 0x14068b0) |
| 0x186a8 | 0x1516050 | feature bit 32: `OpenScreen(…, "ProfileLoadSaveScreen")`, else a pop-up (0xcfe9c4) |
| 0x186d8 | 0x1515f24 | checks via app vfunc +0x140 → +0xc0 / +0xb8, connection check, Facebook (social manager +0x28, vfunc +0x10) logged-in vfunc +0x30, then login callback |
| 0x186d4 | 0x1515e98 | Show +0x2f0, 0x10bd9d4 on +0x2e8, Facebook vfunc +0x10, then a callback (logout) |
| 0x186dc | 0x1515fe4 | connection check, Google Play (vfunc +0x38) logged in? no: pop-up 0x1512078 (sign in) |
| 0x51d22ef7 | 0x1515dcc | connection check, Google Play vfunc +0x78 with a callback (sign out, inferred) |
| 0x5d708564 / 0x5d70856a | 0x15160d8 / 0x15163f4 | Apple (vfunc +0x58), only when 0xcd7808 |
| 0x51f1bc4c | 0x1516418 | feature bit 30: promo-code entry, now the username box (`docs/details/leaderboard-username-details.md`) |
| 0x529416d7 | 0x1516260 | feature bit 31: `DownloadingPopup` (0x15118a8 → 0xda1bb0): Download All Assets (#464) |
| 0x5b70b662 | 0x15163cc | notifications toggle: flips `[mgr+0x1761]` via 0x153a254 (#464) |
| 0x62fc8b0d | 0x15164e4 | Register for notifications: 0x12f21d8, Android notification permission (#464) |

### 4.3 Social row refresh 0x1515764

Runs only if all six members (+0x2e0 … +0x310) exist. Hides all six and
label 0x523fc8c3 when 0x152c328(mgr+0x478) is false or
`[app+0x14a8]` ≠ −1, or when feature bit 17 is off, or `[app+0x1c0]` == 1.
Otherwise:

| Address | Network | Logged in | Not logged in |
|---|---|---|---|
| 0x1515864..0x15158c4 | Facebook (always) | Hide Login +0x2e0, Show Logout +0x2e8 | Show Login, Hide Logout |
| 0x15158c8..0x151591c | Google Play, only if 0xcd77e0 | Hide Sign in +0x2f8, Show Sign out +0x300 | Show Sign in, Hide Sign out |
| 0x1515920..0x1515974 | Apple, only if 0xcd7808 | Hide +0x308, Show +0x310 | Show +0x308, Hide +0x310 |

With `rr3_prr_social.py` the game is logged in to Facebook, so Logout
shows (Tom's screenshot). A second refresh at 0x151932c does the Google
Play pair again.

**Hiding Facebook Logout (proposal):** at 0x15158b0 the logged-in branch
calls Show (`bl 0x10bd3d8`) on +0x2e8; a `bl 0x10bd5f0` (Hide) there
hides it. Login is already hidden on that branch. One instruction, not
checked with `rr3_patch_sites.py`.

## 5. Google Play in the lib

### 5.1 0xcd77e0, "Google Play enabled"

```
cd77e0  x8 = [[GOT 0x1f6d5d8]+0x10500]
cd77f8  w0 = ([x8+0xe4] == 1)
```

Callers (9): 0xaeb7f0, 0xd3d4b0, 0xd3e678 (achievement screen), 0xdb98ec,
0x138c140 (tutorial login screen, 5.2), 0x14f358c (`SocialMediaLoginPopup.xml`),
0x1514e98 (Settings setup), 0x15158c8 and 0x151932c (Settings refresh).
The logged-in checks 0xcd8578 / 0xcd8498 and HelpMenu read the same field
inline, not through this function.

**Google Play off (proposal):** 0xcd77e0 `mov w0, #0`, 0xcd77e4 `ret`.
Every native caller then skips its Google Play part. Not checked with
`rr3_patch_sites.py`.

### 5.2 Tutorial login screen

`RookieChampionship::SocialLoginScreen` (vtable around 0x1ece388, layout
`rookie_championship/login_page.xml` 0x3ab00a). Setup 0x138c0b0: widget
`+0x298` (Google Play button) visible when 0xcd77e0 and Google Play is
not logged in; else, if Apple is enabled, `+0x298` hidden; `+0x290`
visible when Google Play is off. Click handler 0x138c240: ids 0x6719f2e9,
0x6745f7d0, 0x6745f7dd, 0x6745fa11 (not traced). When the game shows this
screen is not traced.

### 5.3 Native manager

All social managers are created at start, unconditionally (0x1d06180..):
Facebook 0x1c7ce4c, …, `GooglePlayManager` 0x1ca4fac (at 0x1d06264). Its
worker `AndroidGooglePlayWorker` (0x1ca8e88) calls Java
`GooglePlayWorker.Constructor(String clientId, boolean)` with `false`
(0x1ca9094 `mov w4, wzr`). An empty client id logs "Google Play Client
Id is EMPTY!". `CC_GOOGLE_PLUS_MANAGER_DISABLE_CONSTRUCTOR_SILENT_LOGIN`
(0x3ebad3) is only printed in a config log (0x1cbeca8).

## 6. Google Play in Java (`com.firemonkeys.cloudcellapi.GooglePlayWorker`, classes2.dex)

| Method | Does |
|---|---|
| `Constructor(String, Z)` | `InitializeClient` (`PlayGamesSdk.initialize(context)`); if already started, `Connect()` |
| `onStart()` | `Connect()`, clear temp dir, `m_bAlreadyStarted = true` |
| `Connect()` | `GetAutoConnect()` false → "Autoconnecting to googleplay disabled by user", `CompleteInitialPhase`. Else `m_bLoginSilent = true`, `SignInSilently()` |
| `GetAutoConnect()` | SharedPreferences `GooglePlayPrefs` / `AutoConnect`, default **true** |
| `SignInToPlayGames()` | silent: `GamesSignInClient.isAuthenticated()`; not silent: `signIn()` |
| `lambda$SignInToPlayGames$0/$1` | authenticated → `OnPlayGamesLoggedIn` (`AutoConnect` true); else `OnPlayGamesLoginFailed` (`AutoConnect` **false**) |
| `GoogleSignIn(Z)` | Credential Manager `getCredentialAsync` with `GetGoogleIdOption` (server client id `1056053393768-2irtr6olub9uil5dsp16apf9p5f0ge0k.apps.googleusercontent.com`, auto-select): the "Sign in with Google" sheet |
| `Login(J, Z)` | from native; runs `GooglePlayWorker$2` on the UI thread (the interactive path) |
| `handleActivityResult` | request 9001 (sign-in result), 9004 (authorize), 468725 (reset achievements) |

So at every start the game's own code only asks silently, and after one
failure it stops asking. The prompt Tom sees on the first screens after
install is therefore most likely **Play Games Services v2's automatic
sign-in**, which the SDK starts by itself after `PlayGamesSdk.initialize`
when the manifest carries the games APP_ID (assumption, not checked), or
the tutorial screen in 5.2.

Possible fixes (not designed): `Connect()` returns at once (the "disabled
by user" path); skip `PlayGamesSdk.initialize` in `InitializeClient`; drop
the games APP_ID meta-data from `AndroidManifest.xml`. All are APK changes
(re-signed), like `rr3_attest_dex.py`.

## 7. Needed to finish

1. Layouts from a phone (`.depot/gui/processed/`, decrypt with
   `tools/rr3_nct.py`): `SettingsMenu.gui`, `HelpScreen.gui`,
   `CommunityScreen.gui`, `login_page.gui`. They tie ids to labels (About)
   and show whether hiding a button leaves a gap.
2. A screenshot and logcat of the first-launch prompt, and the APK's
   `AndroidManifest.xml` (commands in #348).

## 8. Untested assumptions

- Label ↔ id for every button in sections 3 and 4 (from what each case
  does).
- 0x186d4 = Logout and 0x186d8 = Login (from the refresh order);
  0x51d22ef7 = Google Play Sign out. (0x529416d7 = Download All Assets and
  0x5b70b662 = notifications toggle: from the code, `analysis/settings-buttons.md`.)
- The Game Manual's local file exists in the game data.
- The fresh-install prompt is the Play Games SDK's.
- Nothing needs 0xcd77e0 to return true.
