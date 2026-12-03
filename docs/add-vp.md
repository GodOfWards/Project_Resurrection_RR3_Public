# Add VP (debug menu): a stopgap for Seasons VP that never arrive

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #648. Tools: `tools/mods/rr3_vp_listener.py` (v1) and
`tools/rr3_debug_menu.py` part `trim` v12 (v10 + 1,000 VP per tap, shown in its label). Details:
[details/add-vp-details.md](details/add-vp-details.md). Research:
[analysis/philoufox-lib.md](../analysis/philoufox-lib.md).

**Credit:** based on PhilouFox's mod (Discord, 2026-11-13). He found the
crash and fixed it in his own lib; Project Resurrection re-made the fix as
its own patch and added the menu entry for the limited menu.

**Status:** written 2026-11-18, emulator checks
(`tools/tests/rr3_vp_listener_test.py`,
`tools/tests/rr3_debug_menu_filter_test.py`). Not tested in game. No build.

## Why

Some Seasons events appear in more than one season (the same event in
Season 1, Season 2 and Season 4, for example). When a player finishes one,
the game credits the VP to the newest season that has it, not the one the
player is playing. So an older round can show the event completed and its
VP missing, and its top rewards may never be reached (PhilouFox's report;
#648 has the data side).

The real fix is #648. Until it ships, this lets players add the missing VP
to the right round by hand.

## What it does

Two patches, used together:

1. **`vp-listener`** (`tools/mods/rr3_vp_listener.py`): adding VP to a round
   no longer crashes the game when one of the round's listeners is empty.
   EA's debug button Add VP hit that crash every time. Every VP award goes
   through the same routine; for normal awards nothing changes.
2. **`trim` v12** (`tools/rr3_debug_menu.py --limited`): the limited debug
   menu (public builds) gets **Championships › Season N › Round M › Add VP**
   for every round, and nothing else from Championships (Current VP and
   Placeholder stay hidden). Since v11 (Tom, 2026-11-20) one tap adds
   exactly **1,000 VP** (v10 used the slider); v12 also shows that amount
   in the entry's label (v11's label still showed the slider amount).

How a player uses it: open the debug menu, open Championships › Season ›
Round, tap **Add VP: 1,000**. Each tap adds **1,000 VP** to that round
(tap five times for 5,000); the entry's label shows that amount. With `--trim-version 10` the amount was the top slider's
share of 10,000 VP. The VP counts as "VP Other", like VP from events.
Going above the round's top tier does no harm
([analysis/reused-series-vp.md](../analysis/reused-series-vp.md) §4). There is no undo: a wrong round
or too much VP stays in the save.

This is a free-VP button: any player can unlock any round's rewards with
it. Tom accepted that (2026-11-18), as for the Wallet's Earn Capped.

`trim` v10, v11 or v12 without `vp-listener` makes Add VP crash the game.
`rr3_debug_menu.py patch` and `rr3_build.py patches` warn about that
combination.

## Use

```sh
python3 tools/mods/rr3_vp_listener.py check LIB
python3 tools/mods/rr3_vp_listener.py patch IN OUT [--restore]
python3 tools/rr3_debug_menu.py patch IN OUT --limited     # trim v12 (latest): 1,000 VP per tap, label "Add VP: 1,000"
python3 tools/rr3_debug_menu.py patch IN OUT --limited --trim-version 11  # 1,000 VP per tap, label still shows the slider amount
python3 tools/rr3_debug_menu.py patch IN OUT --limited --trim-version 10  # Add VP by the slider
python3 tools/rr3_debug_menu.py patch IN OUT --limited --trim-version 9   # without Add VP
```

## Test in game (#259)

On a build with both patches:

1. Debug menu (limited): Championships shows only Season › Round › Add VP
   entries; no Current VP, no Placeholder.
2. The entry reads "Add VP: 1,000". Tap it once in a round you can see
   in the Round Hub: no crash, and the hub shows exactly 1,000 VP more for
   that round.
3. A normal event with a VP reward still pays its VP (no crash, right
   amount).
4. Restart the game: the added VP is still there.
