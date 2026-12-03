# WTT "WINNER" popup: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../wtt-winner-popup.md](../wtt-winner-popup.md). Issue #596.
Static analysis of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
2026-11-10. Lib file offsets equal virtual addresses for every site here.

## 1. Text (game data)

From `text_en` (decrypted copies in `game/text/decrypted/`, see
`analysis/gametext.md`):

| Key | English |
|---|---|
| `GAMETEXT_TTC_CONTACT_US_HEADER` | Winner |
| `GAMETEXT_TTC_CONTACT_US_DESC` | Please contact us at [contactemail] to determine your prize eligibility |
| `GAMETEXT_TTC_CONTACT_US_BTN` | Contact us now |
| `GAMETEXT_DISMISS_NOTIFICATIONS_TOGGLE` | Dismiss Forced Reminder |
| `GAMETEXT_MENU_NOTIFICATION_BAR_TTC_WINNER` | Winner - [competitionName] |

## 2. Popup object (constructor 0xabf230, 0x3f0 bytes)

| Field | Set from |
|---|---|
| `+0x3a0` | stream id, `+0x3a8` the LTS object |
| `+0x3b0` | link: C string 0x3daea9 (`https://media.contentapi.ea.com/content/dam/eacom/APAC/Winner-Instructions.pdf`, assigned with 0x15da06c at 0xabf2dc..0xabf314), then server variable **`TTC_WinnerURL`** (key 0x47a5bb) with `ServerVariableService::GetString` 0x13c2654 |
| `+0x3c8` | email: C string 0x3f500c `r3winner@ea.com` (0xabf3ac), then server variable **`TTC_DisplayEmail`** (key 0x3a6fd7) |
| `+0x3e0` | "dismissed" checkbox state (argument w3) |

Setup 0xabf684 puts `+0x3c8` into `[contactemail]` (0xabf874, string
0x42eb79) of `GAMETEXT_TTC_CONTACT_US_DESC` (0xabf804).

Click handler **0xabfa0c** (widget id in `[widget+0x34]`):

| Widget | Action |
|---|---|
| 0x56569e8e CONTACT US NOW | 0x1cbc61c(`+0x3b0`): opens the URL (the same opener as the Community screen); then closes (0x14ea7cc) |
| 0x60b8742b checkbox | flips `+0x3e0`, 0xc3c26c(LTS, stream): appends the stream id to the LTS list `+0xc0` (saved as `m_vDismissedTTCPrizeWinnerStreamsIds`, inferred from the save keys); then refreshes the notification bar (0xd4ef34) |
| 0x5b613381 | closes (vtable `+0x1e8`) |

No reward code is called from the popup (constructor, setup or click
handler).

## 3. Who sees it

- The notification builder **0xd4cd44** ends with a loop at
  **0xd4cf10..0xd4cf44** over the LTS prize list (`[LTS+0xa8]..[LTS+0xb0]`,
  u32 event ids): for each id, 0xd4ca84(bar, id, **type 0x13**, …, text
  0x451cb0 `GAMETEXT_MENU_NOTIFICATION_BAR_TTC_WINNER`). No rank check. This
  is the only call of 0xd4ca84 with type 0x13.
- Opening a notification (0xd4f8d4, callers 0xd4f6c4, 0xd506c8): type 0x13
  builds this popup (0xd4f954 → 0xabf230); 0x12 → 0xabee4c; 0x11 → 0xaafb28.
  0xd4f954 is the constructor's only caller.
- The prize list is filled only by 0xc3b598, from the reply to subsync
  10781 (`analysis/weekly-time-trial.md` §10). `rr3_cc_server.py` v5.76+
  (`--prize-events`) lists every WTT the member has a time in, so every
  participant is a "winner" to the game.

## 4. The patch (`rr3_wtt_winner_popup.py`)

### Part `link`

0x3daea9..0x3daef7 (79 bytes: the 78-character URL and its NUL). Written:
`https://www.youtube.com/watch?v=dQw4w9WgXcQ` (43 characters), then 36
NULs. 0x3daef8 (the start of `unreliable_time_popup…`, referenced at
0xac0048) is not touched. 0xabf2dc is the slot's only reference. The bytes
that change are 0x3daeb1..0x3daef6 (`https://` stays); the patch-site
table lists 0x3daeb0..0x3daef8.

### Part `hide`

| Address | Develified | Patched |
|---|---|---|
| 0xd4cf18 | `b.eq 0xd4cf48` (`54000180`) | `b 0xd4cf48` (`1400000c`) |

0xd4cf48 is the function's exit (stack-guard check, restores, `ret`), where
develified already goes when the list is empty. x22/x23 (loaded at
0xd4cf10) are callee-saved and restored there. The list stays, so anything
else that reads it (the gold payout, not traced) sees the same list.

### Checks

`tools/tests/rr3_wtt_winner_popup_test.py`: develified is recognised; each
part alone and both change only these bytes; the link reads the new URL
and the next string is untouched; both branch words go to 0xd4cf48;
`--restore` gives back develified byte for byte; unexpected bytes are
refused. `rr3_patch_sites.py update` + `check`: no overlaps.

## 5. Not known / not tested

- In game: popup gone, notification bar without "Winner", gold still paid.
- Where the lib keeps the player's rank or band for a competition (needed
  for a winner-only gate; candidate LTS `+0xf8`).
- Whether a phone's `vars.dat` still holds a `TTC_WinnerURL` or
  `TTC_DisplayEmail` from an earlier server.
