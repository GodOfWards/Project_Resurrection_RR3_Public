# The game's own "Update Required" and "New update available" popups (research, 2026-11-15)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

(Tom, 2026-11-15): Static analysis of the develified lib
(md5 `0e8cc145…`). **Nothing here is tested in game.** Issue: #783.
Follows connection-refusals.md §9 (news popup on
refused syncs, `--news-refused`) and auto-update.md.

## Short answer

- **Yes, two popups, both driven by Cloudcell subsyncs that our CC already
  receives** (today it answers both with 0 bytes):
  1. **10790** (`cc::VersionUpdateManager`): reply `u32 1` shows
     **"Update Required"** (`GAMETEXT_POPUP_HEADER_UPDATE_REQUIRED`, the
     popup in Tom's screenshot). The popup **blocks the whole game**: OK
     opens the store and the popup comes back. The flag is **saved on the
     phone** and kept even when CC doesn't answer (§2.3).
  2. **10715** (`ServerMessageChecker`, "new version callout"): reply
     `u32 version, string text` shows **"NEW UPDATE AVAILABLE"** with
     **our own text** and Update Now / Later. Not blocking, shown once per
     `version`.
- Both store buttons go through 0x12babbc to the platform's store
  redirect (most likely Java `Platform.RedirectToPlayStore`). RR3 is off
  the Play Store, so the button is probably useless. Pointing it at our
  site needs a lib or dex patch (new builds only).
- Nimble's own app-version check (`appUpgrade` from EA's Synergy director)
  is stored by the lib but never read; it plays no part.
- **Catch for 10790:** the saved flag is compared to the app's version
  number, which is the same 14.0.1 in every PRR build. A phone flagged on
  b55 **stays blocked after installing b57** unless CC explicitly answers
  b57's 10790 with `0`. Offline (no CC answer) it stays blocked for good.
- Recommendation (options in §5): answer **10715** for builds below 57
  now; use 10790 only if a hard block is really wanted, and only together
  with an explicit `0` to every other build.

## 1. Strings

GAMETEXT (`game/text/decrypted/`, key → English):

| Key | Text |
|---|---|
| `GAMETEXT_POPUP_HEADER_UPDATE_REQUIRED` | Update Required |
| `GAMETEXT_POPUP_BODY_UPDATE_REQUIRED` | A new version of Real Racing 3 is available. Please visit the store to update. |
| `GAMETEXT_NEW_UPDATE_TITLE` | NEW UPDATE AVAILABLE |
| `GAMETEXT_NEW_UPDATE_LABEL` | Would you like to update? (not used by the flows below) |
| `GAMETEXT_UPDATE_NOW` / `_LATER` | button labels |
| `GAMETEXT_OMP_SERVER_ERROR_VERSION_FAIL` | Please update Real Racing 3 to the latest version to play Online Multiplayer. |

Lib classes (RTTI): `ServerMessageChecker` (`CheckForServerMessages`,
`ShowVersionUpdatePopup`, `OnNewVersionCalloutReturned`),
`cc::VersionUpdateManager` / `cc::IVersionUpdateManager`,
`NimbleManager::OnAppVersionCheckFinished`. Layout file
`NewUpdatePopup.xml` is used by both popups.

## 2. "Update Required": subsync 10790

### 2.1 Who asks

`CheckForServerMessages` (0x13c0a80, called from 0x14c0ed4 at main-menu
load) builds a `std::function<void(bool)>` (functor vtable 0x1ed0a80,
`operator()` 0x13c0b8c). It hands that function to
`app->vfunc 0xf8` (the `cc::VersionUpdateManager`) `->vfunc 0x30`.

`cc::VersionUpdateManager` vtable (vptr 0x1f691c8):

| Slot | Address | What |
|---|---|---|
| 0x10 | 0x1d1bdb8 | init: sets the store name ("Amazon" on Amazon), loads Documents file `1008` |
| 0x28 | 0x1d1c554 | returns the store name string (0x1fc73d0) |
| 0x30 | 0x1d1bf54 | **Check(callback)**: keeps the callback, sends **10790** (second id 0x1ceb) |
| 0x38 | 0x1d1c2bc | no-answer path (also uses the saved value; not read in full) |

The request body is a single string: `u32 length` + the store name bytes.
10790 has been seen queued at start in captures
([multiplayer-details.md](../docs/details/multiplayer-details.md),
2026-10 log: "subsyncs 10790 and 10795 queued").

### 2.2 The reply (reader 0x1d1c104)

```
blob size 0 (no answer, refused sync, offline):
    if not answered yet this run:
        callback( saved >= app_version )        -- saved: this+0xc, from file 1008
blob not empty:
    u32 v                                       -- UnpackBool: must be 0 or 1 (else assert)
    v == 1: saved = app_version   (app+0x38 -> +4)
    v == 0: saved = 0
    write Documents file "1008": u32 100008, u32 1, u32 saved
    if not answered yet: callback(v == 1)
```

The callback (0x13c0b8c) then does:

- `true` → `ShowVersionUpdatePopup` (0x13c0d74);
- `false` → the 10715 "new version callout" (§3), at most every 12 h.

**What CC must send to show it:** 10790's payload = `u32 1` (4 bytes).
**To clear it:** `u32 0`. 0 bytes means "use the saved value".

### 2.3 The popup (0x13c0d74)

`NewUpdatePopup.xml`, header `GAMETEXT_POPUP_HEADER_UPDATE_REQUIRED`, body
`GAMETEXT_POPUP_BODY_UPDATE_REQUIRED` (fixed texts), one button
`GAMETEXT_OK`. The second button and one more element are hidden (GUI
hashes 0x55dd1fe0, 0x5eb8d4b7).

The OK callback (functor vtable 0x1ed0b70, 0x13c100c):

1. calls `ShowVersionUpdatePopup` again, so the popup comes straight back;
2. reads the store name (slot 0x28) and, if it matches one of two
   built-in strings (0x1fc6230, 0x1fc61d0; not read), calls 0x12babbc
   (store redirect, §4).

So the player can't get past the popup: **the whole game is blocked**,
not only online play. The Android back button was not looked at.

**The saved flag.** EA's logic: once flagged, a phone stays blocked
(offline too) until it runs a newer version (`saved < app_version`). Our
builds never change RR3's version (14.0.1, `docs/builds.md`), so
`app_version` (app+0x38 → +4; what exactly it holds was not traced) is
expected to be the same in b54..b57. Then:

- a b55 phone flagged with `1` that installs b57 over it (data kept, same
  signing key) is still blocked, **unless CC answers b57's 10790 with
  `u32 0`**;
- any start where CC doesn't answer (CC down, refused sync, offline
  play, overload) shows the popup again;
- clearing app data removes file `1008` (and the save).

## 3. "NEW UPDATE AVAILABLE": subsync 10715

### 3.1 Request (0x13c0b8c, after a `false` from 10790)

Sent only if more than 43200 s (12 h) passed since `character+0xfcc`
(time base: app vfunc 0x170). Body:

```
u32 max(character+0xfc8, 7469)    -- last version number seen (7469 = default)
u32 len, bytes                     -- a string from 0x10ab218 (+0x30); not traced
```

10715, second id 0xd73 (3443), reply 0x13c11f0. 0x13c172c then sends
10739 (list of u32 from `character+0xfd0..0xfd8`; reply 0x13c1858, not
read).

### 3.2 Reply (0x13c11f0, `OnNewVersionCalloutReturned`)

```
u32 version
u32 len, bytes text
if global+0x1c0 == 3:                        -- some front-end state; not traced
    global+0x1444 = now
    if version >= 1 and text not empty and the popup manager allows (0x150a7d0):
        NewUpdatePopup.xml: title GAMETEXT_NEW_UPDATE_TITLE,
                            body  = text (shown as is),
                            buttons GAMETEXT_UPDATE_NOW / GAMETEXT_UPDATE_LATER
```

- Update Now (0x13c1568): `character+0xfc8 = version`, then 0x12babbc
  (store).
- Later (0x13c15fc): `character+0xfc8 = version`.

So **CC sends `u32 N, string text`** with N above the request's first
word, for example N = 57. The phone then sends N back, and CC stops
answering. To show it again, raise N. The value is in the game save (the
character), not in a separate file. The popup can be dismissed and blocks
nothing.

## 4. Where the store button goes

0x12babbc: if `app+0x4c1` is set, then `app->vfunc 0x78` → `->vfunc 0x98`.
The Android platform class (`com/firemint/realracing/Platform`, method ids
filled at 0x12b6xxx) has `RedirectToPlayStore` (id at +0x298, called by
0x12ba8b4) and `openURL(String)`. The link from 0x12babbc to
`RedirectToPlayStore` was not proven. The dex has `market://details?id=`
and `https://play.google.com/store/apps/details?id=` (not decompiled).
RR3 is no longer on the Play Store, so the button most likely opens an
empty store page or nothing.

Changing it to our download page needs a lib patch (call `openURL` with
our URL from 0x12babbc or from the two callbacks) or a dex patch. Either
way only builds that carry the patch benefit.

## 5. Options

| | What | Blocks | Cost | Risk |
|---|---|---|---|---|
| **A** | CC answers **10715** for builds below 57: `u32 57`, text "PRR b57 is out: download it at …" | no; once per N, Later works | small CC change | low; our text carries the URL; Update Now likely goes nowhere |
| **B** | CC answers **10790 = 1** for builds below 57 **and 10790 = 0 for every other build**, iPhones included | whole game, persists | small CC change | **high**, see §2.3: b57 phones flagged earlier stay blocked whenever CC doesn't answer `0`; offline players are locked out; OK goes to a dead store page; fixed text says "visit the store" |
| **C** | A, plus `--news-refused` (CC v6.07) for builds whose syncs are refused | no | exists | low |
| **D** | lib patch in the next build: the store button opens our download page | - | patch tool + build | helps only from that build on |
| **E** | MP refuses old builds with a version mismatch (`PRESETCUP ServerVersionMismatch` → `GAMETEXT_OMP_SERVER_ERROR_VERSION_FAIL`, mapped at 0xff5150..0xff5224) | online only | MP research + change | what MP must send not traced |

B's text could be changed for everyone through an asset update of
`text_en.txt` (`GAMETEXT_POPUP_BODY_UPDATE_REQUIRED` is used only by this
popup), but that doesn't fix the dead store button.

Recommendation: **A** now (Tom chose A on 2026-11-15: CC v6.12 `--update-callout`, [news-broadcast.md](../docs/news-broadcast.md); it sends `10000 + version` because the phone always sends at least 7469). B only if Tom wants a hard block, with the
`0` answer deployed first and kept for good. D in the next build that is
made anyway.

## 6. iOS

The i09-alpha executable has the same classes and texts
(`cc::VersionUpdateManager`, `ServerMessageChecker::ShowVersionUpdatePopup`,
`OnNewVersionCalloutReturned`, `NewUpdatePopup.xml`). So the same
subsyncs are expected; this was not traced. Any CC targeting must leave
iPhones out unless an iOS build is meant. The store target on iOS is the
App Store (`ios/README.md`), equally dead for us.

## 7. Not traced

- What `global+0x1c0 == 3` means in the 10715 reader, i.e. when in a
  session the popup can appear.
- `app_version` (app+0x38 → +4): build number or parsed 14.0.1.
- The 10715 request string (0x10ab218 +0x30), and the 10739 reply.
- The `app+0x4c1` gate in 0x12babbc (the Java target is traced in §9).
- The no-answer slot 0x38 (0x1d1c2bc) in full.
- Back button behaviour on the blocking popup.

## 8. Addresses

| Address | What |
|---|---|
| 0x13c0a80 | `ServerMessageChecker::CheckForServerMessages` |
| 0x13c0b8c | its bool callback: popup or 10715 |
| 0x13c0d74 | `ShowVersionUpdatePopup` ("Update Required") |
| 0x13c100c | its OK: show again + store |
| 0x13c11f0 | `OnNewVersionCalloutReturned` (10715 reply) |
| 0x13c1568 / 0x13c15fc | Update Now / Later |
| 0x13c172c | 10739 sender |
| 0x1d1bf54 | `VersionUpdateManager` check, sends 10790 |
| 0x1d1c104 | 10790 reply reader, writes file `1008` |
| 0x12babbc | store redirect → `AndroidAppPromptManager` slot 0x98 (0x1cede24) → Java `OpenStorePage()` |
| 0x1cbc61c | open a URL in the phone's browser (used by `rr3_community.py`) |
| 0x10b5c18 | game's open-URL helper (→ 0x12bb1e8 → Java `Platform.openURL`) |
| 0x12ded40 | `NimbleManager::OnAppVersionCheckFinished` (result stored at 0x1fb26b0, getter 0x12df410 never called) |

## 9. Making the link work (2026-11-15, Tom: "we need the link to work")

### 9.1 Update Now is fixed in Java

0x12babbc → `[0x1fc6e98]` vfunc 0x78 → `cc::AndroidAppPromptManager` vfunc
0x98 = **0x1cede24**, which calls Java `OpenStorePage()V` (string
0x3f42e9). In classes2.dex,
`com.firemonkeys.cloudcellapi.AppPromptManager.OpenStorePage()`:

```
pkg = activity.getApplicationContext().getPackageName()
uri = GetIsAmazonDevice() ? "amzn://apps/android?p=" + pkg
                          : "market://details?id=" + pkg
intent = Intent(ACTION_VIEW, uri); intent.setPackage("com.android.vending")
startActivity(intent)        // ActivityNotFoundException: logged, nothing opens
```

It reads nothing from the server or from a file. **On every build up to
b57 the button opens the Play Store app on RR3's own package page.** What
that page shows now is up to Google. No CC answer can change it.

(`Platform.RedirectToPlayStore()` is a different method: it opens a fixed
Need for Speed Play page through `Platform.openURL`, and nothing here
calls it.)

### 9.2 `rr3://URL/...` does not open web pages

The main-menu deep-link dispatcher (0x14c21b0, command table at
0x529038; case 18 `URL` = 0x14c2694 → 0x14c2c84) does this with its
parameter:
- copies it (`strncpy`, 512 bytes);
- splits it with `strtok("://")`;
- if the scheme is `rr3`, splits the rest on `/` into a new command and
  parameters, then runs the dispatcher again (0x14c2198).

So `URL` only wraps **another `rr3://` link**. No path in the dispatcher
calls an open-URL function. News items' deep links are also never run by
the news popup's buttons
([online-multiplayer.md](online-multiplayer.md), news test results). This
lead is closed.

### 9.3 Other URL openers (who calls the game's open-URL helper 0x10b5c18)

| Caller | URL from |
|---|---|
| 0x10a449c / 0x10a45dc (via 0x14cac3c "leaving game" popup) | fixed EA legal URLs |
| 0x14aab90 | fixed help URL |
| 0x14ccf4c | `MainMenuManager::ShowBannedPopup` buttons |
| 0x14f6d74 | privacy / user agreement buttons |
| 0xc423a4 | server variable `LEGO_WebsiteUrl` |
| 0xdbd8e0 | server variable `F1NewsletterLink` |
| 0xdd3798, 0xe04edc | LTS popups' external link buttons |

The server-variable ones would need CC to answer **10712**. That answer
replaces every server variable, and the full list is not known
([community-screen-details.md](../docs/details/community-screen-details.md)
§3). They also sit behind LEGO / F1 screens, not an update prompt. Not
pursued.

### 9.4 A working link today, no build: the Community screen

`rr3_community.py` v1 (b54) and v2 (b55, b56, b57) already point
Community's R3 Website button, **VISIT THE PRR WEBSITE**, at
`https://site.example.org/` in the phone's browser
([community-screen.md](../docs/community-screen.md); b56 confirmed in
game). So the 10715 text can send players there, for example:

> PRR b57 is out. Main menu › Community › VISIT THE PRR WEBSITE to
> download it (site.example.org/getting_started).

Two taps, and the link works on every PRR build. The site's home page
then needs a visible "download b57" link (a site change, not traced here).

### 9.5 Future builds: a lib patch (spec in #783)

Make Update Now (0x13c1574 `b 0x12babbc`) and, for consistency, the
"Update Required" OK (0x13c117c `bl 0x12babbc`) call a small cave routine
instead. The routine builds a libc++ long `std::string` over our URL and
calls 0x1cbc61c (phone's browser, as `rr3_community.py` does). Planned
sites: `rr3_patch_sites.py find` reports both free. Cave: the 0xfec9c4
benchmark function has 2540 bytes free from 0xfed480. Only builds that
carry the patch benefit.

**Done (2026-11-16, Tom: "use /update and write the patch tool"):**
`tools/rr3_update_link.py` v1 (`update-link@v1`) opens
`https://site.example.org/update`, a site redirect
([update-link.md](../docs/update-link.md)). In no build yet.
