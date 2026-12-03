# Game browser: rr3:// links go to the game (OMP invite Join in game)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #492 (part of #427, OMP invites). Tool: `tools/rr3_browser_links.py`.
Details: [details/browser-links-details.md](details/browser-links-details.md).
Research: [analysis/online-multiplayer.md](../analysis/online-multiplayer.md)
"Joining from the game's own browser".

**Status:** v1 (`browser-rr3@v1`) written 2026-11-09, emulator check
(`tools/tests/rr3_browser_links_test.py`). **Not in a build, not tested in
game.**

## What it does

The game has its own web browser (the PRR site opens in it). That browser
only knows normal web pages plus two special links: `close://` closes it
and `externalbrowser://…` opens the page in the phone's browser. A link
like `rr3://MultiplayerInvite/…`, which the game itself understands, fails
there ("ERR_UNKNOWN_URL_SCHEME"). That is why joining an online race
invite from the PRR site in the game's browser goes through Chrome today.

With v1, a link that starts with `rr3://` clicked in the game's browser is
handed to the game, the same way the debug menu's "Main Menu › Enter Deep
Link" does it, and the browser closes. For an OMP invite link the game then
shows its own invite popup ("… invited you", CANCEL / CONFIRM). Every other
link works as before.

Any `rr3://` command the game knows (for example `rr3://STORE/`) also works
from the browser, as EA's own deep links did.

## Use

```sh
python3 tools/rr3_browser_links.py check LIB
python3 tools/rr3_browser_links.py patch IN OUT      # --restore puts develified back
```

One branch at `0x1cbbae8` and 188 bytes of the code cave at `0x158456c`
(the dead physics-state compare; needs nothing switched off first). No
shared addresses with other tools (`tables/lib-patch-sites.csv`).
`rr3_build.py patches` lists it as `browser-rr3@v1`.

**v1 crashes the game (b57-stable, player video, 2026-11-21).** In the
game's browser (opened from Settings › PRR Friends / Login) the friend
tapped **Join (in game)**: the browser closed, no invite popup showed, and
about 4 s later the game closed to the phone's launcher. The cause is not
confirmed. Most likely the patch calls the main-menu handler from
Android's UI thread; less likely, the link arrived in Settings, not the
main menu. **Since 2026-11-25 the site shows only Join via Chrome in the
game's browser**, so v1 is no longer reached from the site. The fix is
`browser-rr3@v2` (design in #492).

## Still to check in game

- Invite a friend; the friend opens the PRR site in the game's browser and
  taps a `rr3://MultiplayerInvite/…` Join: the browser closes, the invite
  popup shows, CONFIRM joins the room and the race runs.
- Other pages in the game's browser still load; `close://` still closes it;
  `externalbrowser://` still opens the phone's browser.
- No crash (the browser calls in from Android's UI thread; see the details).
  **Failed with v1** (b57-stable, 2026-11-21): the game crashed after the
  browser closed, with no popup.
