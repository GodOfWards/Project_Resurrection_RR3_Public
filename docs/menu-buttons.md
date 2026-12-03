# Menu buttons: Community, Help & About, Settings (summary)

What every button on three menu screens does, which ones still work now
that EA's services are gone, and which can be reused for Project
Resurrection features. Detailed version (every id and address):
[details/menu-buttons-details.md](details/menu-buttons-details.md).
Issues: [#145](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/145)
(button map, Community), [#348](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/348)
(Google Play removal), [#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126)
(Party Play).

**Status: research only.** Static reading of the lib and `classes2.dex`
(2026-11-05). No tool, no patch, no build. Nothing on this page has been
tested in game. The main menu is not covered yet.

> **One APK for every GPU.** Addresses are in the `libRealRacing3.so` of the
> latest `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (develified md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Decided (Tom, 2026-11-05)

- Party Play opens from **one button inside the Community screen**
  (Instagram), not from the main menu's Community icon
  ([community-screen.md](community-screen.md)).
- Only Facebook counts as logged in ([prr-social.md](prr-social.md)).
  Nothing in the game uses Google Play any more, so the Google Play
  **Sign in** button and the Facebook **Logout** button in Settings go.
  The Google sign-in prompt on the first screens after install goes too.
- Buttons that only reach EA (web pages, consent, ads, support) can be
  reused for our own features.

## Community

Decided by Tom (2026-11-09), `rr3_community.py` v1 (not tested in game).
Details: [community-screen.md](community-screen.md).

| Button | With v1 |
|---|---|
| Like us on Facebook | Join the Facebook community (our group) |
| Invite Facebook Friends | v2: **Party Play** (opens the Party Play screen); v1 (b54-stable): hidden |
| Follow us on Twitter | our X account |
| Subscribe to our YouTube channel | our YouTube channel |
| Get Support | Real Racing 3 on Reddit (was the PRR website with `rr3_prr_login.py` v2) |
| Follow us on Instagram | Join our Discord (the Instagram logo stays; Discord logo later) |
| Visit the R3 Website | Visit the PRR website (`site.example.org`) |

## Help & About

| Button | What it does | Works without EA? | Reuse |
|---|---|---|---|
| About | the screen's own text (version, Player ID) | yes | keep |
| User Agreement | EA terms page (`tos.ea.com`) | no | **free** |
| Privacy & Cookie Policy | EA privacy page (`tos.ea.com`) | no | **free** |
| Game Manual | a help file stored in the game data (`help/help-<lang>.html`) | probably (to test) | keep if it loads |
| Support | EA Help (same as Community › Get Support) | no | **free** |
| Credits | credits list from the game data | yes | keep |
| Your Data Choices | EA consent and marketing settings screen | screen opens, EA side dead | **free** |
| Autoplay Ads | ad reward pop-up | no | **free** |

The screen hides some buttons by feature switches and platform. A
hidden Swiss/German "Impressum" button also exists.

## Settings

| Button | What it does | Plan |
|---|---|---|
| Effects / Music volume | sliders | keep |
| Cloud Save | cloud save screen | keep |
| Change username (restart required) | ours (`rr3_username.py`, was Enter Racing Code) | keep |
| Download All Assets | downloads every asset | keep |
| Facebook Logout | logs out until the next start | **goes** (free slot) |
| Google Play Sign in (green) | Google Play Games sign-in | **goes** (free slot) |

Apple Sign in / Sign out buttons also exist; they never show on Android.

## Google Play: where it comes from

- **In the lib**, one function answers "is Google Play enabled?" for every
  Google Play button and pop-up: Settings, the tutorial's login screen,
  achievements, the social log-in pop-up. Making it answer "no" (8 bytes)
  should remove them all. The game's "logged in?" checks don't use it, so
  the Facebook log-in stays as it is.
- **In Java**, the game asks Google Play quietly at every start and stops
  asking after one failure. A sign-in prompt on a fresh install is most
  likely the Play Games SDK's own automatic sign-in, which would need a
  change to `classes2.dex` or the manifest (re-signed APK). The tutorial's
  own login screen (`RookieChampionship::SocialLoginScreen`) is a second
  possible source. Which one Tom sees is not known yet.

## What is needed

1. The layout files `SettingsMenu.gui`, `HelpScreen.gui`,
   `CommunityScreen.gui` and `login_page.gui` from a phone (commands in
   #348), to tie every widget id to its label (About's id is not known)
   and to see whether a hidden button leaves a gap.
2. A screenshot and a logcat of the first-launch prompt, and the APK's
   manifest (#348).
3. Decisions: what each free button becomes.
4. Patch tools, once designed: Instagram to Party Play (#145), Google
   Play off and Facebook Logout hidden (#348). Their addresses go through
   `tools/rr3_patch_sites.py find` first.
