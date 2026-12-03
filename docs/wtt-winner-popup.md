# WTT "WINNER" popup

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #596. Tool: `tools/rr3_wtt_winner_popup.py` (parts `link`, `hide`).
For b56-stable (Tom, 2026-11-11). **Not tested in game.**

## The problem

After a Weekly Time Trial ends, the game shows EA's popup: header
"WINNER Weekly Time Trial", "CONGRATULATIONS! Please contact us at
r3winner@ea.com to determine your prize eligibility", a "Dismiss Forced
Reminder" checkbox and a **CONTACT US NOW** button. It shows for **every
player with a time that week**, not only the winner:

- The game adds a "Winner - [competition]" notification for every event in
  its prize list. The list comes from the server (subsync 10781) and the
  game does not check the player's rank.
- Our server (`rr3_cc_server.py` v5.76 and later, `--prize-events`) puts in
  that list every WTT the player has a time in, because the same list
  unlocks the WTT gold for every reward band.
- CONTACT US NOW opens a web address (EA's "Winner-Instructions" PDF), not
  an email.

## The patch (b56)

| Part | What it does |
|---|---|
| `link` | CONTACT US NOW opens `https://www.youtube.com/watch?v=dQw4w9WgXcQ` instead of EA's PDF |
| `hide` | the winner notification is never added, so nobody gets the popup. The prize list and the gold are unchanged |

```sh
python3 tools/rr3_wtt_winner_popup.py check LIB
python3 tools/rr3_wtt_winner_popup.py patch IN OUT              # both parts
python3 tools/rr3_wtt_winner_popup.py patch IN OUT --parts link
python3 tools/rr3_wtt_winner_popup.py patch IN OUT --restore    # develified back
```

`rr3_build.py patches` reports it as `wtt-winner=link+hide`. Test:
`tools/tests/rr3_wtt_winner_popup_test.py`.

## Limits

- Lib only: players on b54/b55 still get the popup with EA's link. Only the
  server can change that for them (issue #596).
- The body text still says r3winner@ea.com (not decided). With `hide` the
  popup never opens, so it is not seen.
- "Winner only" (show the popup to the real winner) needs the player's
  rank for the week in the lib; not traced yet (#596, option b).
- A `TTC_WinnerURL` server variable would override the link. Our server
  doesn't send one.

Every byte: [details/wtt-winner-popup-details.md](details/wtt-winner-popup-details.md).
