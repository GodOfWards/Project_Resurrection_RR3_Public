# Leaderboards open on Global, not Friends (detailed)

Every change the patch makes and the game code around it. Summary:
[leaderboard-tab.md](../leaderboard-tab.md). Issue #609; research in
[analysis/leaderboard-tabs.md](../../analysis/leaderboard-tabs.md).

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Made on the `develified.apk` library (md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`). The tool checks the bytes it changes
> and refuses any library that doesn't match. See `analysis/gpu-variants.md`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What this changes

One instruction, 4 bytes, no code cave:

| Address | Develified | Patched |
|---|---|---|
| 0xda9700 | `66 e2 43 b9` `ldr w6, [x19, #0x3e0]` | `e6 03 1f 2a` `mov w6, wzr` |

Tool: `tools/rr3_lb_tab.py` v1 (`contents()`: `lb-global`). Site listed in
`tables/lib-patch-sites.csv`; it doesn't overlap any other tool.
`REQUIRES = []`.

## How the game picks the first tab

Tabs of the leaderboard (`EventLeaderboard`, opened by
`0xda2e24(this, tab, start, count)`): **0 Global** (`BTN_GLOBAL_ON`),
**1 Friends** (`BTN_FRIENDS_ON`), **2 Group** (`BTN_GROUP_ON`). The open
tab is kept at `+0x3d8`.

The set-up **0xda2780** (`this, …, w6 = requested tab`):

```
0xda284c  cmp  w20, #1                  ; w20 = w6
0xda2850  b.ne 0xda28b8                 ; not Friends: keep it
0xda2870  bl   0x135623c                ; copy RacerManager's FriendDetails list
0xda28b0  cmp  x22, x21
0xda28b4  cset w20, ne                  ; Friends only if the list is not empty
0xda28c4  bl   0x13833cc                ; RookieManager::IsActive (tutorial)
0xda28cc  csel w20, wzr, w20, ne        ; tutorial: Global
0xda28ec  bl   0xda2e24                 ; open with tab w20
```

The friends list is filled from subsync 10472 or `rmFDetails.bin`
(`analysis/social-login.md` §9). With `prr-social` v2 and the server's 10472
answer it is not empty for a player with PRR friends, so Friends stays.

## Who asks for Friends

Only `FrontEnd2::EventLeaderboardWithGroups` (vtable 0x1e6be40, constructor
0xda97b4):

```
0xda9898  mov  w8, #1
0xda98a4  str  w8, [x19, #0x3e0]        ; requested tab = Friends
...
0xda9700  ldr  w6, [x19, #0x3e0]        ; <- patched to mov w6, wzr
0xda9704  add  x1, x19, #0x310
0xda9708  add  x2, x19, #0x490
0xda970c  add  x3, x19, #0x493
0xda9710  add  x4, x19, #0x497
0xda9714  add  x5, x19, #0x49a
0xda9718  bl   0xda2780
```

Its other open path (0xda9600, group-sync state 4) already passes
`mov w6, wzr`. Nothing else in the class writes `+0x3e0`, so the patch
changes only the tab passed here and leaves the field as it is.

| Screen | Built at | Asked for (develified) | Patched |
|---|---|---|---|
| Event screen leaderboard: Time Trial, WTT/TTC, LTS, exclusive | 0xdc19e0 (WithGroups) | Friends | Global |
| Hyundai event screen | 0xdf3dcc (WithGroups) | Friends | Global |
| Post-race leaderboard | 0xf34318 (WithGroups) | Friends | Global |
| OMP landing card, rewards, results | 0xa9ba10, 0xa9d9e0, 0xf387f8 | Global | Global |
| Race Teams leaderboard tab | 0xebed78 | Global | Global |

## What is not changed

- The logged-in state and the 71 social checks (`prr-social`), the Settings
  PRR button (`prr-login@v3`), the friends list, Race Teams.
- The tab buttons: tapping Friends (0xda55dc → 10486) and Group (10484)
  work as before. A refresh keeps the open tab (`+0x3d8`).
- The log-in overlay callback 0xda5568 still switches to Friends after a
  log-in from the leaderboard.
- The game doesn't remember the last tab across screens, with or without
  the patch.

## Check

`tools/tests/rr3_lb_tab_test.py` (needs unicorn): bytes around the site,
only 4 bytes changed, and an emulator run from 0xda9700 to the
`bl 0xda2780`: w6 is 1 develified, 0 patched; x1..x5 unchanged.

In game (#259): a player with at least one PRR friend opens a Time Trial,
WTT/TTC and LTS event leaderboard, and a post-race leaderboard: each opens on
Global; Friends still shows the friends' rows. Assumed, not checked: Global
is the leftmost tab in the layout.
