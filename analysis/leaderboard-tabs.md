# Leaderboard tabs: which tab opens first (research, issue #609)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), 2026-11-10. Patch:
`tools/rr3_lb_tab.py`, guide [docs/leaderboard-tab.md](../docs/leaderboard-tab.md).

## Classes

- `EventLeaderboard` (source `frontend2\EventLeaderboardScreen.cpp`): the
  leaderboard itself. Set-up **0xda2780**, open/redraw **0xda2e24**
  (`this, tab, start, count`), tab tap **0xda55dc** (called from the button
  handler 0xda518c with 0/1/2), log-in overlay callback **0xda5568**
  (registered at 0xda4910 through GOT 0x1f71828; opens tab 1 after a log-in).
- `FrontEnd2::EventLeaderboardWithGroups` (vtable 0x1e6be40, constructor
  0xda97b4, show 0xda953c): the frame used on event screens; owns an
  `EventLeaderboard` at `+0x3d8`.

## Tab ids and fields

| Tab | Id | Button | Data |
|---|---|---|---|
| Global | 0 | `BTN_GLOBAL_ON` | 10477 rows |
| Friends | 1 | `BTN_FRIENDS_ON` | 10486 (`analysis/social-login.md` §5.2) |
| Group | 2 | `BTN_GROUP_ON` | 10484 groups |

`EventLeaderboard +0x3d8` = open tab, `+0x3e0` = start row, `+0x520` /
`+0x524` reset at each open. `EventLeaderboardWithGroups +0x3e0` =
requested tab, set to 1 in the constructor (0xda98a4), never written again
in the class.

## The choice (0xda2780)

Requested tab `w6`. If 1: the friends list is copied (`RacerManager` =
game + 0x12d50, getter 0x135623c, FriendDetails records of 0x160 bytes);
empty → 0. Then `RookieManager::IsActive()` (0x13833cc) true → 0. Then
0xda2acc (header set-up) and 0xda2e24 with that tab.

So Friends is the default only when a friends list exists, which explains
why players saw Global before `prr-social` v2 / 10472 and Friends after.

## Callers of 0xda2780

| Caller | Screen | w6 |
|---|---|---|
| 0xda9600 | WithGroups, group-sync state 4 path | 0 |
| 0xda9718 | WithGroups, normal path | `[+0x3e0]` = 1 |
| 0xa9ba10 | OMP landing card leaderboard | 0 |
| 0xa9d9e0 | OMP rewards leaderboard | 0 |
| 0xebed78 | Race Teams leaderboard tab | 0 |
| 0xf387f8 | OMP results leaderboard | 0 |

WithGroups is built at 0xdc19e0 (event screen: Time Trial, LTS, exclusive;
`EventLeaderboardScreen_Global.xml`, `LeaderboardGroupSync.xml`), 0xdf3dcc
(Hyundai event screen) and 0xf34318 (post-race leaderboard).

The tab buttons appear only in `EventLeaderboard` code (0xda2e24, 0xda5058,
0xda57c8, 0xda5d18, 0xdaa588); `GuiContextMenuTimeTrial` has none.

## Remembering the last tab

The game doesn't: the tab lives in the leaderboard object and each new
WithGroups asks for 1 again. Doing it would need a store in 0xda55dc (in a
cave), a place for the value, and a rule never to restore Group (an empty
groups list crashes that tab). Not done (Tom chose "always Global",
2026-11-10).

## Not traced

- The group-sync state from 0xcdfa14 (`== 4`) that picks the 0xda9600
  path.
- The left-to-right order of the tabs in the layout (assumed Global first).
