# Daily rewards and the game clock (research, 2026-11-24)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1059 (support case: daily rewards stopped after the debug menu's
Time › Add Days). Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched or tested in game.
"Assumed" marks what the code suggests but was not followed to the end.

Not to be confused with the **Daily Race** ([daily-races.md](daily-races.md)).

## Short answer

- The daily reward state (`src/Character/DailyRewards.cpp`) is in the
  **character save**, section `m_dailyRewards`. CC has no daily-reward
  handling.
- It stores **two dates** of the last collection: the phone's date and a
  "server" date. A new reward is offered only when **both** have moved on.
- The "server" date follows the game clock. With **Override Server Time
  YES** (our default, [debug-menu.md](../docs/debug-menu.md)) that is the
  phone clock plus the debug **Server Time Offset**, which **Time › Add
  Days / Hours** change.
- **Add Days, then Reset:** the future "server" date stays in the save,
  so no reward is offered until the real date passes it. Reset doesn't
  undo it.

## 1. The dates

A date is four ints: `{year, month 0-11, day of month, day of year}`.

| Function | What it returns |
|---|---|
| `0xd3c748` | today from the **phone clock only**: `localtime(time(NULL))` |
| `0xd3c660` | the "now" for daily rewards: `local = time(NULL)`, `game = 0x14163f4(…, 1)` (the game clock). If `game − local` is in **[−43 199 s, +86 399 s]** (about −12 h … +24 h) it returns `local`; otherwise the **game clock's date with the phone's time of day** (`localtime`, copy h:m:s, `mktime`) |
| `0xd3c7b8` | today from `0xd3c660` (`localtime`) |
| `0xd3c820` | the same for `0xd3c660` + 86 400 s (tomorrow) |
| `0xd3c540(a, b)` | `a < b` by year, then month, then day of year |
| `0xd3cd90` | days in the month (28/29/30/31) |

EA's intent: if the phone's clock is moved more than a day away from the
server's, use the server's date, so moving the phone clock doesn't pay.
The game clock `0x14163f4` follows **Override Server Time**
([details/debug-menu-details.md](../docs/details/debug-menu-details.md),
"Keeping Override Server Time"): YES = phone clock + Server Time Offset,
NO = the server's `/time`.

## 2. Saved state (`DailyRewards`, at character + `0xd8`)

The whole Character save, field by field: [character-save.md](character-save.md).

Serialised by `0xcb3430` (field names from the lib):

| Offset | Field |
|---|---|
| `+0x00` | `m_lastDateCollected` (phone date) |
| `+0x10` | `m_lastDateCollectedServerTime` ("server" date) |
| `+0x20` | `m_lastCollectionHistory` (16-byte entries, one per claim this month) |
| … | `m_lastCollectionRewardHistory`, `m_lastCollectionTypeHistory`, `m_lastCollectionEliteBonusHistory`, `m_bIsPlayerEliteBonus`, `m_bHasEliteBonusPlayerNotified`, `m_recurringRewards` |
| `+0x80` | (byte) a reward popup is pending |

## 3. The daily check (`0xcb1a20`)

1. Feature gate (`0xcfea60`) and a character flag; then
   `phone = 0xd3c748()`, `server = 0xd3c7b8()`; "time reliable"
   `0x1416554` (always yes in develified libs).
2. **Skip** if `m_lastDateCollected` has today's phone year and day of year.
3. **Skip** unless `m_lastDateCollectedServerTime < server` (`0xd3c540`).
4. Skip if a popup is pending (`+0x80`).
5. If the stored "server" month ≠ this month: clear the month's history.
6. `index = day of month − 1 − max(0, days in month − rewards in this
   month's table)`; `claimed` = entries in the history. If
   `index < claimed`, only store both dates. Otherwise show the reward
   popup (`0xe885a4`, given `claimed`, the index and both dates) and
   set `+0x80`. Assumed: claiming writes both dates.

So the n-th login day of a month gets the month's n-th reward, at most
one a day.

## 4. What Add Days does

| Step | Phone date | "Server" date | Saved dates |
|---|---|---|---|
| Add Days +N (offset ≥ 1 day) | today | today + N | – |
| Daily check, reward collected | | | phone = today, server = **today + N** |
| Reset (offset 0) | today | today | unchanged |
| Next days | today + 1 … | today + 1 … | check 3 fails until the "server" date > today + N |

- **Add Hours** under 24 h changes nothing (`0xd3c660` keeps the phone
  clock).
- **Remove Days** (≥ 12 h back) gives no reward and writes nothing new;
  once reset, it costs nothing.
- **Adding days again** to "catch up" pays one reward and saves an even
  later date.
- With Override YES and offset 0, moving the **phone's own date** does
  the same as Add Days: forward pays, going back locks.
- A lock across a month end loses the rest of that month (step 5 runs
  only after check 3 passes).

## 5. Ways out for a locked player

- **Wait** until the day after the date they jumped to.
- **Cloud save › Restore** of a save from before the jump brings the old
  dates back, and also loses everything since.
- **Save edit** of `m_lastDateCollectedServerTime`: possible in
  principle; the save layout of this section is not mapped here. Never
  without a backup.

## Not followed

- Where the monthly reward tables come from (global `0x1f705a8`, lookup
  `0xcb1438`, error "Unable to find daily rewards for this month").
- The claim popup `0xe885a4` and the debug entries (`Daily Rewards ›
  Reset Month / Go To Next Day`, `Store › Clear all daily rewards`;
  hidden in the limited menu).
