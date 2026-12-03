# Clear your own time (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A player can take their own best Time Trial time (and its ghost) off our
leaderboards, one event at a time or all at once, and race it again from
scratch. Issue #639. Detailed version:
[details/clear-time-details.md](details/clear-time-details.md); lib
research: [analysis/clear-own-time.md](../analysis/clear-own-time.md).

**Status (2026-11-13):**
- Server side: `rr3_cc_server.py` v5.90 and the PRR site
  (`tools/prr_site/index.html`), live on the box since CC v5.92; test
  `tools/tests/rr3_cc_clear_test.py`.
- Game side: `tools/rr3_clear_time.py` v1 (`clear-time`, for b57-stable),
  checked in an emulator (`tools/tests/rr3_clear_time_test.py`). **Not
  tested in game.**

## How it works

1. Open the debug menu (triple tap in a screen corner), category **PRR**:
   - **PRR|Clear my time (tap)**: then tap an event in a career event list;
   - **PRR|Clear ALL my times**: then tap any event (that event only
     confirms; every event is cleared).
2. The game asks "Are you sure?": "Clear your best time on this event,
   here and online?" (or "Clear ALL your best times, here and online?").
   **Yes** resets the best on the phone and saves the game. **Cancel**
   leaves it armed until you tap Yes on an event, or restart the game.
3. Every sync for the next 24 hours carries the order to our server, which
   removes the time and ghost from every leaderboard once.
4. Racing the event again stores the new time, even if it's slower.

The game's own debug cheats "Win tapped event" and "complete this series"
are gone with this patch (their entry and flag are reused).

## On the PRR site

**My races › My times** (after the in-game login) lists your stored times
(event, time, car, your rank as others see it, ghost yes / no) and the
times you cleared. **Undo** puts a cleared time and its ghost back, within
24 hours and only while you haven't set a new time on that event.

## Limits

- 10 clears a day (one "clear all" counts as one).
- Nothing is deleted on the server: each cleared time is kept in
  `data/rr3-times-cleared.jsonl` and the ghost in `data/ghosts/cleared/`.
  After 24 hours an admin can still restore it through the API
  (`POST /prr/api/admin/times/restore`; no button on the Admin tab yet),
  but never over a faster time.
- A time held by the anti-cheat checks (#606) is cleared with its hold; an
  undo brings it back held.
- WTT ghosts are uploaded since b52 (`comp-ghost`, #392): clearing a WTT
  time removes its ghost too, like any other time.
- The tap works in the career event lists. Whether the WTT / TTC cards (Time
  Trials tab) go through the same tap handler is not known yet: if not,
  use **Clear ALL** from a career event, or the site (an admin) for now.
- On the phone, only the best time is reset (the game's "no time");
  completion and rewards stay, so nothing is paid again. The phone's local
  ghost file is not deleted: the next best lap replaces it.

## Admin how-to (on the box)

```bash
tail -5 data/rr3-times-cleared.jsonl                 # the latest clears
grep -a "cleared " cc.log | tail                     # who cleared what
```

`GET /prr/api/admin/times?member=N` (logged in as an admin) lists a
member's times and clears; `POST /prr/api/admin/times/restore`
`{"member": N, "event": E}` restores the latest clear on that event.
