# RRTV link: VIEW CONTENT opens our link (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

CC's news messages show as the **"REAL RACING TV" popup** at main-menu
load ([news-broadcast.md](news-broadcast.md)). Its button, **VIEW
CONTENT**, only closes the popup: the game never opens anything for a
content item, and no server answer can change that
([analysis/rrtv-view-content.md](../analysis/rrtv-view-content.md)).

`tools/rr3_rrtv_link.py` **v2** (`rrtv-link@v2`, issue #918) makes VIEW
CONTENT open **the item's URL**, then close the popup as before:
- **`rr3://` links go to the game itself.** An invite link opens the
  game's own invite popup (CANCEL / CONFIRM), with no trip out through
  Android.
- **Web links** (`https://`) open in the phone's browser.

v1 (`rrtv-link@v1`, #888; b59, b60, b61-stable) sent `rr3://` links out
through Android too. On b61-stable that paused and resumed the game,
which then crashed (#918). So CC v6.53 sends no `rr3://` links until a
build has v2, and then only to those builds.

- **The URL comes from the server, per message.** It is the item's
  string 2, the field the game already uses as the YouTube id for videos.
  CC fills it from a message's `url` key (CC v6.32,
  [news-broadcast.md](news-broadcast.md)). OMP invite popups will carry
  the invite's `rr3://MultiplayerInvite/…` link again for builds with v2:
  CC v6.64 (#1109) sends `rr3://` links to phones whose label is PRR b62
  or later (`--rr3-link-build`), for friend invites, custom room popups
  and `--news` urls; older builds and iPhones get none. CC v6.65 does
  the same for iPhones whose label is PRR iNN with NN at or above
  `--rr3-link-ios-build` (default 0: none; i15 is the first with the iOS
  port).
- **No URL = as before**: the button just closes the popup. Older builds
  get no `rr3://` URL from CC.
- **Builds without the patch** ignore the URL (strings 1–3 don't show).
  CC can send it to everyone, and only patched builds open it.
- WATCH NOW (video items) is unchanged.
- **iPhones:** `ios/tools/rr3_ios_rrtv_link.py` v1.0 is the same patch for
  the iOS executable (`ios/docs/details/ios-patch-details.md` section 59).
  Web links should work the same. Invite `rr3://` links are probably held
  until the player leaves the game and comes back (iOS hands a running app
  its own link, but the game only acts on it when it becomes active
  again; static reading, not tested; #918).

## Use

```
python3 tools/rr3_rrtv_link.py check LIB
python3 tools/rr3_rrtv_link.py patch IN OUT          # IN may be .gz
python3 tools/rr3_rrtv_link.py patch IN OUT --version 1   # v1 (rr3:// crashes, #918)
python3 tools/rr3_rrtv_link.py patch IN OUT --restore
```

`check` says develified, patched v1, patched v2, or refuses an unexpected
library. `rr3_build.py patches` lists it as `rrtv-link@v2` (or `@v1`).
v2 uses a new code cave (0x987cd4) and leaves v1's untouched.

## Status

v1 written 2026-11-17, emulator check `tools/tests/rr3_rrtv_link_test.py`
(needs unicorn). In b59, b60 and b61-stable.

**An `rr3://` link crashes the game** (b61-stable, 2026-11-25, #918):
Android takes the link back into RR3 through `UnpackAssetsActivity`, the
game is paused and resumed within about 0.25 s, loses its graphics
context, and crashes about 3 s later. So since CC v6.53 popups carry no
`rr3://` link. `https://` links (the phone's browser) are not affected
but are still untested in game. The fix is `rrtv-link@v2`, which hands
`rr3://` to the game directly (#918).

v2 written 2026-11-25 (#918, for b62-alpha), with the same emulator
check (v1 and v2). In no build yet. **Not tested in game.**

Details: [details/rrtv-link-details.md](details/rrtv-link-details.md).
