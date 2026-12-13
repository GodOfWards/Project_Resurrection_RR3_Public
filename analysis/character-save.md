# Character save: the field list from the lib (research, 2026-12-08)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1534. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched or tested in game.
"Assumed" marks what the code suggests but was not followed to the end.
Tom found the function in Ghidra as `FUN_0162f240`. Ghidra loads the lib
at base 0x100000, and the repo writes addresses without that base, so the
function is **0x152f240** here. Add 0x100000 to any address in this note
to find it in Ghidra.

The save file format (encryption, name table, stale slots) is in
[docs/save-file.md](../docs/save-file.md); this note is about what the
lib writes into it.

## Short answer

- **0x152f240 is the Character serialiser** (`Character::Serialise`,
  name assumed). One function both saves and loads every top-level field of
  the career save `character.2.dat`, by name, about 170 names. The
  Character object is at global + 0x478 (`analysis/tutorial.md`).
- It confirms offsets the repo already had: `m_nTutorialCompletionState`
  at Character + 4 ([tutorial.md](tutorial.md)), `m_dailyRewards` at
  + 0xd8 ([daily-rewards.md](daily-rewards.md)), `m_iFriendsBonusCount`
  at + 0xe4c ([social-login.md](social-login.md) §9.6).
- **The 27 friend stats (10472) now have names** for 21 of the 26 request
  words: play time, completed races, gold/silver/bronze races, R$/M$/Gold
  earned and spent, upgrade count, friend bonuses (§4).
- **`m_bOnlineMPUnlocked` and `m_bTimeTrialTournamentUnlocked` look
  dead.** No code reads them by offset; they are only zeroed and
  saved/loaded. `m_bExclusiveSeriesGroupUnlocked` is used (12 accesses,
  one next to `FEATURE_EXCLUSIVE_SERIES`) (§5).
- **`m_unLastTimeSuspended`** holds the game clock (the same clock as daily
  rewards) taken when the app is suspended, and is handed to the
  QuestManager (§6).
- **The save holds a ban state** (`eBannedStatus`, `m_nBanCode`; banned
  = status 3, which shows `GAMETEXT_BANNED_CANT_RACE`). It is set through a
  callback that the front-end entry registers. Where the status comes from
  is not traced (§7).

## 1. How the serialiser works

`0x152f240(Character *x0, Serialiser *x1)`. For each field it builds the
name as a string (`0x13a0704`) and calls a serialiser virtual with a
pointer to the field:

| Vtable slot | Used for |
|---|---|
| `+0x50` | int (u32/s32) |
| `+0x48` | bool (byte) |
| `+0x70` | string |
| `+0x38` | "does this key exist?" (used only when loading, for fields added later, e.g. `m_iServerMaintenanceOffset`, `m_sSeenCarIds`, `tutorialTipCount`) |
| `+0x28`, `+0x20` | arrays/vectors (size then items) |

`[x1+8]` is the direction: when it is 1 the key check is skipped, so 1
is assumed to be saving. Sub-objects are written between
`0x15b4c3c(name)` and `0x15b4d30(name)` (open and close a named group) by
their own serialiser. Field offsets below are Character offsets, read
from the `add x3, x28, #off` / `[x28, #off]` that feeds each call. From
`m_nReportedCCMemberIds` on, most pointers come from the stack, so those
offsets were not resolved ("—").

## 2. Fields, in save order

**Sub-objects** (own serialiser):

| Name | Char + | Serialiser |
|---|---|---|
| `timeManager` | (global object) | 0x1415b10 |
| `m_garage` | 0x5d8 | 0x1542080 / 0x15428b4 |
| `m_unlocks` | 0x900 | 0xcc7e3c |
| `m_xp` | 0x88 | 0xd20da8 |
| `m_careerProgress` | 0x9f0 | 0x9be93c / 0x9bf39c |
| `raceTeamManager` | (global) | 0xfaa814 |
| `m_prizePackage` | 0x590 | 0x1094128 |
| `m_trophyPackage` | 0x5a8 | 0xcc3d40 |
| `m_wardrobe` | 0x9e0 | 0x155abb8 |
| `m_trackStats` | 0xb58 | 0x1550484 |
| `m_raceStats` | 0xb80 | 0xcb9d2c (§3) |
| `m_CareerSkill` | 0xdd8 | 0x13732f0 |
| `m_downloadableContent` | 0xd80 | 0x108a2fc |
| `saleManager`, `targetedSaleManager` | (global) | 0x13953f4, 0x140c458 |
| `m_dailyRewards` | 0xd8 | 0xcb3430 ([daily-rewards.md](daily-rewards.md)) |
| `m_CurrencyWallet` | 0x200 | 0x9ef980 (§3) |
| `m_driverPoints` | 0x178 | 0xcab7a8 |
| `*gAchievementManager` | (global) | 0x116350c |
| `adManager` | (global) | 0xbc6aa4 |
| `m_crew` | 0x960 | 0xcae618 |
| `*m_pCodriver.get()` | ptr at 0x1f8 | 0xcad3bc |
| `lapsedPlayerManager` | (global) | 0xcb746c |
| `m_RewardPackageCollection` | — | 0x9dd9f4 |
| `sponsorCollection` | (global) | 0x13d9108 |
| `m_CarPerformance`, `m_Championships`, `m_PendingRewards`, `m_RecentActivityData`, `m_OfferwallUserData` | ptrs at 0x1320, 0x1330, 0x1328, 0x1340, 0x1348 | 0x9c7b68, 0x9aea20, 0x9db7e4, 0x9d1eec, 0x12edfc8 |

**Scalars and lists** (i = int, b = bool, s = string, v = vector/set):

| Char + | Name | Type |
|---|---|---|
| 0x1034 | `m_unLastTimeSuspended` | i (§6) |
| 0x1358 | `m_nLastCorruptUploadTime` | i |
| 0x1350 | `m_iServerMaintenanceOffset` | i (load only if present) |
| 0xd60 | `m_totalPlayTime` (ms part) | i |
| 0xd64 | `m_totalExtraHoursPlayed` | i |
| 0xdf8 | `m_lastMessageTime` | i |
| 0xd68 / 0xd6c | `m_totalRaceTime` / `m_totalRaceTimeHours` | i |
| 0xd70 | `m_hubcap` | i |
| 0xd74 | `m_nNumTracksPlayedInTutorial` | i |
| 0xd78 | `m_difficulty` | i |
| — | `m_hasPurchasedAnUpgrade`, `m_iHandicap` | b, i |
| — | `m_StartupItems` | v |
| 0xe00..0xe0c | `m_nRtaGoldTrophyCount`, `m_nTutorialLevelsGainedCount`, `m_nRtaDayOfYear`, `m_nRtaYear` | i |
| 0xe10 | `m_nLastSeenRaceTeamMessageTime` | i |
| 0xe18 | `m_nBlockedUsers` | v |
| — | `m_purchasedCredits` | (0x1533334) |
| 0x1f0 | `m_nNumMechanics` | i |
| 0xfc0..0xfcc | `m_nIntroVersionShow`, `m_nLastBaseGameVersionSeen`, `m_nHighestGameVersionPopupSeen`, `m_nServerMessageCheckTime` | i |
| 0xfd0 | `m_ServerPopupsSeen` | v |
| 0xfe8 | `m_bKnownIssuesDismissedForever` | b |
| 0xda0 / 0xdb8 | `m_nOnlineMPLeagueRaceCount` / `…ThisWeek` | map |
| **0xdd0** | **`m_bOnlineMPUnlocked`** | b (§5) |
| **0xdd1** | **`m_bExclusiveSeriesGroupUnlocked`** | b (§5) |
| **0xdd2** | **`m_bTimeTrialTournamentUnlocked`** | b (§5) |
| 0x4 | `m_nTutorialCompletionState` | i (20 = done) |
| — | `tutorialTipCount`, `m_TutorialTipDisplayState` | i, v |
| 0x18 | `m_nVinylTutorialProgress` | i |
| 0x1c / 0x1e | `m_bTutorialFirstCarBought` / `m_hasSeenPreRepairScreen` | b |
| 0xfb1 | `m_bHasSeenCleanRaceTutorial` | b |
| 0xf20 | `m_sSeenCarIds` | set (load only if present) |
| 0xf68 / 0xf38 / 0xf50 | `m_vCollectedAchievements` / `m_vUsedPhotoFilters` / `m_vOwnedFilterPacks` | v |
| **0xe30..0xe58** | **achievement counters**, see below | i |
| 0x1308 / 0x130c | **`eBannedStatus` / `m_nBanCode`** | i (§7) |
| 0xe60 | `m_nSeriesDistanceTravelled` | map |
| 0xe78 / 0xe79 | `m_GrindCreditsJustPurchased` / `m_PremiumCreditsJustPurchased` | b |
| 0xec0 / 0xed8 | `m_nPurchasedPackIDs` / `m_vEnteredPromoCodes` | v |
| 0xe80 / 0xe98 | `m_GrindCreditsName` / `m_PremiumCreditsName` | s |
| — | `m_RecPacks` | (0x13f669c) |
| 0xf80 / 0xf98 | `m_sSaveGameUID` / `m_sUUID` | s |
| 0xfb0 | `m_bLocked` | b |
| 0xfbc | `m_bHasReceivedFacebookLoginGold` | b |
| 0xfb2..0xfb5 | `m_bHasSeenVersionWarning`, `m_bHasSeenPerformanceWarning`, `m_bHasAcceptedCloudcellAgreement`, `m_bHasSyncedSaveOnFreshInstall` | b |
| 0xfb8 | `m_nAcceptedCloudcellAgreementVersion` | i |
| 0xfbd | `m_bPlayerLoggedIntoSocialNetwork` | b |
| 0x1008 | `m_nDelayedRentalCarSelection` | i |
| 0x1028 / 0x102c | `m_nOldestCloudcellVersion` / `m_nMostRecentEventId` | i (0x1028 assumed) |
| — | `m_bIsNascarElderPlayer`, `demoBuildStartTime` | b, i |
| — | `nVersionSize`, `m_nTutorialTipDisplayState` 1–4, `m_nSeenCarIds`, `m_vVersionsSeen`, `m_nPromoModeID` | |
| — | `m_nReportedCCMemberIds`, `m_nReportedCarIds` (with `…Size`) | v |
| — | `m_vCommunityGoalClaimedPrizes`, `m_vCommunityGoalCompetitionEntered`, `m_enduranceStatesMap` | v |
| — | `m_bPublishCustomisations`, `m_bNotificationsAllowed`, `m_nFailedVipClaimedCount`, `m_bSeenNascarIntroVideo` | b/i |
| — | `m_MetaData.m_teamInfo.*` (team id/type/name/tag/motto, goal ids, `claimedTeamGoalRewards`, `nPreviousTeamId`, `bhasUnlockedRaceTeams`, `bCRIRegistrationFormShown`), `m_MetaData.m_nRTMemberId` | race teams ([race-teams.md](race-teams.md)) |
| 0x12a0 | `m_vDeviceIdList` | v |
| 0x1354 | `m_nSaveGameHistoryId` | i |
| 0x12ea | `m_bCRIIntroSeen` | b |
| — | `m_RegisteredCompetitionCCMemberIds` | v |

**Achievement counters** (all int):

| Char + | Name |
|---|---|
| 0xe30 | `m_iCarFullUpgradeCount` |
| 0xe34 | `m_iCarUpgradeCount` (10472 word 24) |
| 0xe38 | `m_iPaintJobPurchaseCount` |
| 0xe3c | `m_iPBDefeatedCount` |
| 0xe40 | `m_iCarRepairCount` |
| 0xe44 | `m_iCarsPurchasedCount` |
| 0xe48 | `m_iOvertakeCount` |
| 0xe4c | `m_iFriendsBonusCount` (10472 word 21) |
| 0xe50 | `m_nWheelsPurchaseCount` |
| 0xe54 | `m_nCarVinylPurchaseCount` |
| 0xe58 | `m_nCarRideHeightPurchaseCount` |

Where they are incremented was not traced: these offsets are common in
other structs too, so a search by offset finds hundreds of false hits.

## 3. Two sub-objects the friend stats use

**`m_raceStats`** (Char + 0xb80, serialiser 0xcb9d2c):

| + | Name |
|---|---|
| 0x00 | `m_iWonRacesInARow` |
| 0x04 | `m_iRaceWithNoDamageNum` |
| 0x0c | `m_iWonRacesWithoutAssists` |
| 0x10 | `m_iRacesWithoutAssists` |
| 0x14 | `m_iEventCompletionCount` |
| 0x18 | `m_iMultiplayerCompletionCount` |
| 0x1c | `m_iMultiplayerWinCount` |
| 0x20 / 0x24 / 0x28 | `m_iTotalGoldRaces` / `…Silver…` / `…Bronze…` |
| 0x2c | `m_iTotalCompletedRaces` |
| 0x30 | `m_iRacesWonWithNoDamagNum` (sic) |
| … | `m_iConsecutiveLosses`, `m_iLastCareerEvent` (not resolved) |

**`m_CurrencyWallet`** (Char + 0x200, 0x9ef980): `m_RDollars` at + 0x20,
`m_Gold` at + 0x140, `m_MDollars` at + 0x260. Each currency (0x9ce870):
`m_Balance` + 0x08, `m_TotalEarned` + 0x20, `m_TotalSpent` + 0x38,
`m_TotalAntiCheat` + 0x50, `m_TotalPurchased` + 0x68, `m_TotalGifted`
+ 0x80, then `m_EnforceDailyEarnLimit`, `m_MaxDailyEarn`,
`m_TotalEarnedToday`, `m_NextEarnedTodayResetTime`. M$ (0x9d04dc) adds
`m_bShouldDisplayPopupWhenCapped`. Balances are protected values
([details/wallet-details.md](../docs/details/wallet-details.md)).

## 4. The 10472 friend stats, named

The request words of [social-login.md](social-login.md) §9.9 (request
writer 0x1350ca4), with the field each one reads:

| # | Char + | Field | Tom's capture |
|---|---|---|---|
| 1 | 0xd60 | `m_totalPlayTime` (ms part) | 954221 |
| 2 | 0xd64 | `m_totalExtraHoursPlayed` | 0 |
| 3, 4, 20 | — | outputs of 0x152de60(Char) (not named) | 0, 0, 3 |
| 5 | 0xbac | `m_raceStats.m_iTotalCompletedRaces` | 3 |
| 6 | 0x258 | R$ `m_TotalSpent` | 0 |
| 7 | 0x498 | M$ `m_TotalSpent` | 27705 |
| 8 | 0x88 | 0xd20d98(`m_xp`), assumed total XP | 1500 |
| 9 | 0x9f0 | 0x9bd4ec(`m_careerProgress`, 1) | 0 |
| 10, 11 | — | car id from the garage | 352 |
| 12–14 | 0xba0..0xba8 | `m_iTotalGoldRaces`, `…Silver…`, `…Bronze…` | 0, 0, 0 |
| 15 | 0x240 | R$ `m_TotalEarned` | 1000 |
| 16 | 0x480 | M$ `m_TotalEarned` | 427705 |
| 17 | 0x360 | Gold `m_TotalEarned` | 3 |
| 18 | 0x88 | 0xd20d54(`m_xp`), assumed driver level | 1 |
| 19 | — | minutes played (from words 1, 2) | 15 |
| 21 | 0xe4c | `m_iFriendsBonusCount` | 0 |
| 22, 23, 25, 26 | — | sums over lists/garage (§9.9) | |
| 24 | 0xe34 | `m_iCarUpgradeCount` | 1 |

The field names come from the serialisers; which **screen label** each
stat has was not checked in game. R$ = `m_RDollars` and M$ = `m_MDollars`
as in `tools/rr3_wallet.py`.

## 5. The three unlock flags (Char + 0xdd0..0xdd2)

A search of all of `.text` for byte and halfword loads and stores at these
offsets, directly and through the global (+ 0x478, i.e. 0x1248..0x124a):

- **`m_bOnlineMPUnlocked` (0xdd0):** only `strh wzr, [x19, #0xdd0]` in the
  constructor (0x152b598) and in the reset (0x15349ec), which zero it
  together with 0xdd1, plus the serialiser. The one other `strb [.., #0xdd0]`
  (0x10189d8) writes a different struct (0x1fb0-byte entries). **No
  reader found.** Assumed to be a leftover from an older online-multiplayer
  unlock; online multiplayer is gated elsewhere
  ([online-multiplayer.md](online-multiplayer.md)).
- **`m_bTimeTrialTournamentUnlocked` (0xdd2):** the same: zeroed at
  0x152b59c / 0x15349f0, saved, never read.
- **`m_bExclusiveSeriesGroupUnlocked` (0xdd1):** in use. Reads at 0x9bc838,
  0x9bc8e0, 0xa17b00, 0xa6e37c (next to `EventMapScreen`), 0xdb4798,
  0xdd8bf0, 0xddd680, 0xf2e1f8 (next to `FEATURE_EXCLUSIVE_SERIES`); writes
  at 0x9fd6ac, 0xa6748c, 0xa6e394, 0xcfdbdc, 0xf2e22c. Not followed further.

Limit: a reader that forms the address first (`add xN, xM, #0xdd0`, then
`ldrb [xN]`) is not caught by this search. The many `add …, #0xdd0` hits
are almost all `adrp` + `add` string addresses and were not checked one by
one.

## 6. `m_unLastTimeSuspended` (Char + 0x1034)

- **Setter 0x152baec:** `[Char+0x1034] = 0x14163f4(timeMgr, 1)`, the
  game clock. That is the same clock daily rewards use, so with Override
  Server Time YES it is the phone clock plus the debug offset
  ([daily-rewards.md](daily-rewards.md) §1). Its one caller is 0x1405378,
  assumed to be the app's suspend (pause) handler.
- **Readers:** 0xf87544 and 0xf86cf8 (through the global, +0x14ac) pass it
  as the second argument of **0xf86d0c**, a QuestManager function
  (`QuestManager.cpp`, goal-skip cost checks). 0xf86d0c is also called with
  0 and from 0xf895dc, 0xf89a50 and 0xf8c114. Assumed: quests/jobs whose
  timers ran while the app was suspended are brought up to date. Not
  traced.

## 7. Ban state (Char + 0x1308, + 0x130c)

- `0x153a230` = **is banned**: `eBannedStatus == 3`. Called at 0x14976a8
  (next to `GAMETEXT_BANNED_CANT_RACE`) and 0xe0bffc (progress-bar UI).
- `0x153a240(Char, status, code)` = **set ban**: writes `eBannedStatus` and
  `m_nBanCode`. Its only caller is 0x14c152c, a callback that the
  front-end entry (`MainMenuManager`, 0x14c0434; also 0x14cb140) binds to the
  Character and hands to slot `+0x10` of the object at `[GOT 0x1f6d5d0]`.
- The status is saved, so a ban survives a restart until something sets
  it back. **Where the status comes from (a server answer, which request)
  was not traced.** It has nothing to do with the leaderboard ban
  (docs/lb-ban.md), which is server-side.

## 8. Not traced

- Offsets of the fields marked "—" (pointers from the stack).
- Who increments the achievement counters (0xe30..0xe58).
- What 0xf86d0c does with the suspend time.
- What feeds `eBannedStatus` (the object at `[GOT 0x1f6d5d0]` slot `+0x10`
  and the status values other than 3).
- 10472 words 3, 4, 20 (0x152de60) and the screen label of each stat.

## Method

`game/develified-libRealRacing3.so.gz` unpacked to a scratch folder. In this
lib the file offset equals the address for `.text` and `.rodata`. The
serialiser was disassembled with capstone, with `adrp` + `add` pairs
resolved to strings, and each name was paired with the Character offset
that feeds the virtual call. Field accesses were searched in an
`llvm-objdump` listing of all of `.text`.
