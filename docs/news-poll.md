# News poll: room and invite popups without a restart (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A player joins a custom room on the site in the game's own browser (the
OMP screen's ROOMS tab, [custom-rooms.md](custom-rooms.md)). CC queues the
room's popup in its news reply (10748). EA's game asks for news only at
the front-end start, and shows at most one news popup per session, so
the popup used to wait for the next game start.

`tools/rr3_news_poll.py` v1 (`news-poll@v1`, issue #1109; research:
[analysis/custom-rooms.md](../analysis/custom-rooms.md) section 8) fixes
that. **Each time the in-game browser closes**, the game:
- asks CC for its news at once (one 10748, as EA's debug item
  "RRTV|Force sync"), and
- lets one more news popup show this session (it clears the popup latch,
  as EA's debug item 134).

The reply's first unseen popup item then shows on the next front-end
frame, on the OMP screen too. The player taps VIEW CONTENT, then CONFIRM,
then the lobby.

- **Every browser close counts**, not only ROOMS: PRR Website, Friends /
  Login and the rest each cause one extra 10748. Harmless; it also serves
  the site's Invites card.
- **The check runs every front-end frame** on the game thread
  (`MainMenuManager::Update`). It reads the browser's "open" byte. Nothing
  runs on Android's UI thread (the close callback there is the suspected
  #492 crash path, so it isn't hooked).
- Races are unaffected: `MainMenuManager::Update` runs in the front end
  only.
- If several popup items are unseen, the first one CC lists shows. CC
  should therefore put the room or invite popup first (analysis 8.6; CC
  side, not this tool).

## Usage

```
python3 tools/rr3_news_poll.py check LIB
python3 tools/rr3_news_poll.py patch IN OUT [--restore]
```

`rr3_build.py patches` reports it as `news-poll@v1`. Emulator test:
`tools/tests/rr3_news_poll_test.py` (needs unicorn). Every byte:
[details/news-poll-details.md](details/news-poll-details.md).

## Status

Written 2026-11-26 for b62. **Not tested in game.** Untested assumptions
(analysis 8.7, 8.8):
- the popup gates that pass at game start (`[owner+4]` = 20, helper
  `+0x22`, `[GOT 0x1f6d658]`, 0x150a7d0 / 0xf95024) also pass later in the
  session;
- Java's own browser close button closes through the same path
  (`WebBrowserManager+0x101` cleared);
- VIEW CONTENT → CONFIRM works from the OMP screen
  ([rrtv-link.md](rrtv-link.md), analysis 8.5).

In-game checks are in #259 (analysis 8.3): the start popup shows; open and
close PRR Website and CC logs a second 10748 within a second; a room
queued on the site shows on the OMP screen when the browser closes; no
crash or stutter.

## iPhone

Not ported. An iOS port needs the same three pieces found in the iOS
binary: `MainMenuManager::Update` (hook site, the `owner` register), the
news manager's `RequestNews` and its `+0xd4`, and the browser manager's
"open" byte, plus a free cave and a runtime byte. iPhones have no ROOMS
tab today (no game-data updates), so the only gain there would be popups
after other browser closes.
