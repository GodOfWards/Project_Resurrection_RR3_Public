# Server variables: every key the game reads and its default (research, 2026-11-26)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Issue #1145. Static reading of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`; file offsets, add `0x100000` for
Ghidra). Nothing tested in game. EA's values are not known and not needed (Tom,
2026-11-26): each key that matters is decided on its own merits (#1145).

## Why this matters

Since CC v6.40/v6.41 (live 2026-11-23 21:28 UTC) CC answers the game's
server-variable sync (subsync 10712) with `data/rr3-server-vars.json`. The
reply **replaces the phone's whole variable map** (`vars.dat`), so every
key below that CC doesn't send is at the default in this note, on every
phone that synced with CC since then. Before that, phones kept what EA
last sent. First effect seen: the daily M$ cap
([docs/mdollar-daily-cap.md](../docs/mdollar-daily-cap.md), PR #1144).

## How the game reads them

All reads go through one lookup, `0x13c2654` (ServerVariableService), with
27 direct callers:

| Reader | Callers | Form |
|---|---|---|
| `0x9a2530` | 134 | int: key, default; value through `atoi` |
| `0xc371c8` | 6 | float: key, default; value through `atof` |
| 24 inline reads | 24 | string: key, default text (URLs, lists) |
| `0xc42098` | 1 | key built at run time (a prefix + a name); not listed |

The table was made by walking those callers and reading the key string
(adrp/add before the call) and the default (`w1` for int, `s0` for float).
Keys read through another wrapper, if one exists, are not in it. A read
whose default comes from a field (marked "from a field") takes its
fallback from game data, not a constant.

## Likely to matter for players

| Key | Default | Why it matters |
|---|---|---|
| `MDOLLARS_MaxDailyEarn` | 180000 | daily M$ cap; we send 1000000000 (PR #1144) |
| `MDOLLARS_MaxWalletBalance` | 4000000 | most M$ a wallet holds |
| `OMP_CollisionPenaltyTime`, `OMP_CornerCuttingPenaltyTime` | 5000 | OMP penalty lengths (ms) |
| `OMP_OffTrackPenaltyTime`, `OMP_OffTrackPenaltyThresholdTime` | 0 | OMP off-track penalty |
| `OMP_DamagePenaltyThreshold` | 0 | we send 1000000000 (#838) |
| `OMP_LoanCarIndexMap`, `OMP_LoanSlowestOrFastestCar` | string | which loan car OMP gives (empty default: check) |
| `OMP_MatchmakingTimeoutMS`, `OMP_ScheduleOffset` | 0 | OMP matchmaking and schedule |
| `TT_CollisionPenaltyMs` 2000, `TT_OffTrackPenaltyMs` 4000, `TT_OffTrackContinuousPenaltyMs` 2000, `TT_OffTrackPenaltyIntervalMs` 2000 | | time trial penalties: they change TT times (WTT fairness) |
| `TimeTrialRewardDelay` | 86400 | delay before a TT reward |
| `RoundEventExpiry` | 2 | Seasons round events |
| `SeasonsUnlockLevel` | 4 | level that opens Seasons |
| `EarlyAccess_Enable`, `Rookie_Enable`, `DailyRaceEnabled` | 1 | whole features |
| `FormulaE_TT_Enabled`, `RoadToRiyadh_TTC_Enabled` | 0 | special TT events |
| `QuestFreeSkipJobIds`, `DisabledFlashbackQuests` | string | quests |
| `QUEST_FailedSaleLengthHrs` | 24 | quest offers |
| `UltimateDriverRestartCountPerDay` | 5 | Ultimate Driver restarts |
| `UltimateDriverSecurityEnabled` | 0 | Ultimate Driver checks |
| `DRIVER_BuyXpMinCost` 25000, `DRIVER_BuyXpFudgeMultiplier` 1.4 | | price of driver XP |
| `LTS_MDollarCarPriceToGold` | 0.00034 | M$ → gold conversion of LTS car prices |
| `IncentivisedTimeReduction` | 0 | ad time skips |
| `RecPacks*` | various | store "recommended pack" offers |
| `ResetCurrencyFromUserValidationManagerSync` | 0 | wallet reset from the validation sync |
| `EnableTrackCollisionMD5HashesCheck` | 1 | track collision files checked by md5 |
| `NewAIOnAllTracks` | 1 | AI |
| `Maintenance_KillSwitch` 0, `QuestUnlockSystem_KillSwitch` 0, `HelpShift_KillSwitch` 1 | | kill switches |

Most of the rest are ads, telemetry, ping tests, links and sign-up URLs:
the defaults are harmless or the feature is off with us anyway.

## Every int and float key (97)

| Key | Type | Default | Read at |
|---|---|---|---|
| `ADS_AutoplayAdsEnabled` | int | 0 | `0x1187524` |
| `ADS_AutoplayAdsEnabledAfterEvent` | int | 1 | `0x118763c` |
| `ADS_AutoplayAdsFrequencyCount` | int | 5 | `0x118748c` |
| `ADS_AutoplayAdsLoadDelayTimeMS` | int | 3500 | `0x13cd7c0` |
| `ADS_AutoplayAdsUnlockLevel` | int | 3 | `0x11874e0` |
| `ADS_GoogleNativeAdBannerCooldownSec` | int | (from a field: data, not a constant) | `0xb454a8` |
| `ADS_GoogleNativeAdBannerLoadTimeoutMs` | int | (from a field: data, not a constant) | `0xa5e2a8` |
| `ADS_GoogleNativeAdMaxRewardCountDaily` | int | (from a field: data, not a constant) | `0xb454fc` |
| `ADS_GoogleNativeAdsEnabled` | int | 1 | `0xb45584` |
| `ADS_MinLevelEaSquared` | int | 5 | `0x140f89c` |
| `ADS_MinLevelOfferwall` | int | 0 | `0x140f8dc` |
| `ADS_MinRaceTimeSecondsBetweenAutoplay` | int | 120 | `0x1187588` |
| `ADS_UseAutoplayAdUnitID` | int | 0 | `0x140f934` |
| `AndroidSkipOnDestroyJNI` | int | 1 | `0xcd5844` |
| `AssetsSendIdentityEncodingHeader` | int | 1 | `0xbe65a0` |
| `BrandsHatchWatchDogSystemHeartBeatPauseTriggerThresholdInSeconds` | int | 3 | `0xafc3f0` |
| `CC_TelephonyPollingForIphoneEnabled` | int | 1 | `0xcd572c` |
| `CLOUDCELL_FallbackAssetServerEnabled` | int | 1 | `0xcd2ef4` |
| `CRI_ForceSignupSuccess` | int | 0 | `0xd73750` |
| `CarFilterScreen_SpecialFiltersEnabled` | int | 0 | `0xd6280c`, `0xd62e24` |
| `DL_MinSizeForDownloadConsent` | int | (from a field: data, not a constant) | `0xda021c` |
| `DRIVER_BuyXpFudgeMultiplier` | float | 1.4 | `0x13004ac` |
| `DRIVER_BuyXpMinCost` | int | 25000 | `0x1300450` |
| `DailyRaceEnabled` | int | 1 | `0x9a24cc` |
| `DailyRewardBonusDriverLevel` | int | (from a field: data, not a constant) | `0xcb0d14` |
| `DailyRewardBonusMultiplier` | float | (from a field: data, not a constant) | `0xcb0b1c` |
| `DailyRewardBonusSpenderLevel` | int | (from a field: data, not a constant) | `0xcb0d78` |
| `DownloadTelemetryEnabled` | int | 0 | `0xbeb178` |
| `EarlyAccess_Enable` | int | 1 | `0xa03348` |
| `EnableMainMenuTelemetry` | int | 0 | `0xdb6550` |
| `EnableTrackCollisionMD5HashesCheck` | int | 1 | `0x1422424`, `0x1422538` |
| `EnableTransactionIdValidation` | int | 0 | `0xb8e180` |
| `FormulaETTC_ForceSignupSuccess` | int | 0 | `0xa4c03c` |
| `FormulaE_TT_Enabled` | int | 0 | `0xc34e34` |
| `FormulaE_TT_SignupEnabled` | int | 1 | `0xa4ad9c` |
| `GarageOverview_Enabled` | int | 1 | `0xa4cf98` |
| `HelpShift_KillSwitch` | int | 1 | `0xb447d4` |
| `IncentivisedTimeReduction` | int | 0 | `0x1188788`, `0x1189ce8` |
| `LTS_MDollarCarPriceToGold` | float | 0.00034 | `0xc36504` |
| `MDOLLARS_MaxDailyEarn` | int | 180000 | `0x9ef834` |
| `MDOLLARS_MaxWalletBalance` | int | 4000000 | `0x9ef8e8` |
| `Maintenance_KillSwitch` | int | 0 | `0xcd5784` |
| `NewAIOnAllTracks` | int | 1 | `0x10089b4`, `0x1008aa0` |
| `OMP_CollisionPenaltyTime` | int | 5000 | `0x1004280` |
| `OMP_CornerCuttingPenaltyTime` | int | 5000 | `0x100422c` |
| `OMP_DamagePenaltyThreshold` | float | 0 | `0x1001548` |
| `OMP_MatchmakingTimeoutMS` | int | 0 | `0xf72994` |
| `OMP_OffTrackPenaltyThresholdTime` | int | 0 | `0x1004320` |
| `OMP_OffTrackPenaltyTime` | int | 0 | `0x10042d4` |
| `OMP_RRTV_VideoId` | int | -1 | `0xa9b6a8`, `0xa9cb2c`, `0xa9cc0c` … |
| `OMP_ScheduleOffset` | int | 0 | `0xf74238`, `0xf74438`, `0xf744f4` … |
| `OfferwallEnabled` | int | 1 | `0x140f97c` |
| `PhotoMode_CanShowCarNameWaterMark` | int | 0 | `0xe6f66c` |
| `PhotoMode_FilenameType` | int | 0 | `0xe72388` |
| `PingServerFrequencyMS` | int | 50 | `0xbbd568`, `0xbbe9b8`, `0xbbea4c` … |
| `PingServerIdleDurationMS` | int | 5000 | `0xbbc840`, `0xbbd498`, `0xbbe880` |
| `PingServerIgnoreDurationMS` | int | 1000 | `0xbbeaa0` |
| `PingServerMinimumSessionTimeMS` | int | 60000 | `0xbbc7c8`, `0xbbd508`, `0xbbdd20` … |
| `PingServerPacketResponseTimeoutMS` | int | 2000 | `0xbbd65c`, `0xbbd9f8`, `0xbbebf4` |
| `PingServerPacketSizeBytes` | int | 100 | `0xbbd5ec`, `0xbbeb50`, `0xbbf04c` |
| `PingServerSampleCount` | int | 200 | `0xbbcfc4`, `0xbbe738` |
| `PingServerSampleMinimum` | int | 50 | `0xbbd428`, `0xbbdac4`, `0xbbe7dc` |
| `PingServerTestCooldown` | int | 8 | `0xbbd300`, `0xbbe240`, `0xbbe60c` |
| `PingServerTestCount` | int | 15 / 200 | `0xbbcc1c`, `0xbbd364`, `0xbbd3b8` … |
| `PingServerTestEnabled` | int | 0 | `0xbbc544`, `0xbbc614`, `0xbbf6b0` … |
| `QUEST_FailedSaleLengthHrs` | int | 24 | `0xf8a018` |
| `QuestUnlockSystem_KillSwitch` | int | 0 | `0x153a304` |
| `RRTV_Enabled` | int | 1 | `0x118a9e8`, `0x118c758` |
| `RRTV_NewExpiry` | int | (from a field: data, not a constant) | `0x118ca28` |
| `RRTV_UnseenExpiry` | int | (from a field: data, not a constant) | `0x118c9e4` |
| `RT_RestoreContributionClampEnabled` | int | 1 | `0xfadaa0` |
| `RacersChoice_PopupEnabled` | int | 1 | `0xab9cd4`, `0xab9e44` |
| `RecPackMaxPotentialOffers` | int | 25 | `0x13f49b4` |
| `RecPackStreamTriggerPercent` | int | 15 | `0x13f4ab4` |
| `RecPacksEnabled` | int | 1 | `0x13f4af8` |
| `RecPacksKeepOfferUntilSold` | int | 1 | `0x13f4a50` |
| `RecPacksMaxCurrentOffers` | int | 3 | `0x13f4960` |
| `RecPacksOfferTimeout` | int | 28800 | `0x13f49fc` |
| `ResetCurrencyFromUserValidationManagerSync` | int | 0 | `0x1529814` |
| `RoadToRiyadh_TTC_Enabled` | int | 0 | `0xc34e8c` |
| `RoadToRiyadh_TTC_ForceSignupSuccess` | int | 0 | `0xaeaf1c` |
| `RoadToRiyadh_TTC_SignupEnabled` | int | 1 | `0xaeaae4` |
| `Rookie_Enable` | int | 1 | `0x1382d1c` |
| `RoundEventExpiry` | int | 2 | `0xa2a2d4`, `0xa2a648`, `0xa2a6dc` … |
| `SeasonsUnlockLevel` | int | 4 | `0x9adbf8` |
| `ServicingRequiredFilterThreshold` | float | (register, not traced) | `0xddc6fc` |
| `Showcase_SaleLengthHrs` | int | 0 | `0xd6a0f0`, `0xd6ac58` |
| `StartupItems_Sale_Duration` | int | 3 | `0x9e32e8` |
| `TTT_RentalAllowed` | int | 1 | `0x1490e40` |
| `TT_CollisionPenaltyMs` | int | 2000 | `0x1041354` |
| `TT_OffTrackContinuousPenaltyMs` | int | 2000 | `0x10413f4` |
| `TT_OffTrackPenaltyIntervalMs` | int | 2000 | `0x104144c` |
| `TT_OffTrackPenaltyMs` | int | 4000 | `0x10413a0` |
| `TimeTrialRewardDelay` | int | 86400 | `0xc37978`, `0xc37924` |
| `TuningSetupSwapCost_PreRoundMultiplier` | float | (register, not traced) | `0x1316eac` |
| `UltimateDriverRestartCountPerDay` | int | 5 | `0xfd0ce4` |
| `UltimateDriverSecurityEnabled` | int | 0 | `0xfd0a64`, `0xfd3b28` |

`PingServerTestCount` is 15 at three reads and 200 at `0xbbd3b8`.
`ServicingRequiredFilterThreshold` and
`TuningSetupSwapCost_PreRoundMultiplier` take their float default from a
register set earlier (not traced).

## String keys (24)

| Key | Default | Read at |
|---|---|---|
| `ADS_GoogleNativeAdReward` | (not read) | `0xab4608` |
| `CommunityFacebookLink`, `CommunityR3WebsiteLink`, `CommunityTwitterLink`, `CommunityYouTubeLink`, `CommunityInstagramLink` | EA's pages | `0xd6d3e8`..`0xd6d7dc` ([community-screen.md](community-screen.md)) |
| `DisabledFlashbackQuests` | | `0xb2e838` |
| `Draper_DisabledPlatforms` | | `0xbc7c60` |
| `EA2AdQuotaV2` | | `0x1186ff8` |
| `F1NewsletterLink` | `https://link.formula1.com/join/realracingcompetition` | `0xdbd890` |
| `FormulaE_TT_URL`, `FormulaE_TT_Success_URL` | | `0xa4b1d4`, `0xa4c1c4` |
| `LEGO_WebsiteUrl` | `https://www.lego.com` | `0xc422a8` |
| `OFFERWALL_StorePosition` | front / back | `0xea1c20` |
| `OMP_LoanCarIndexMap`, `OMP_LoanSlowestOrFastestCar` | | `0x149df4c`, `0x149e5d8` |
| `QuestFreeSkipJobIds` | | `0xf94b48` |
| `ReceiptValidation_DisabledPlatforms` | | `0xb85c1c` |
| `RoadToRiyadh_TTC_URL` | | `0xaeacfc` |
| `Social_ShareURL_Facebook`, `Social_ShareURL_GooglePlus` | `http://smarturl.it/RR3`, `http://ea.com/r3` | `0x14f2328`, `0xcd7cc4` |
| `TTC_WinnerURL`, `TTC_DisplayEmail` | EA's winner PDF, `r3winner@ea.com` | `0xabf37c`, `0xabf410` (#596) |
| `YOU_ARE_BANNED_POPUP_URL` | EA's suspension policy page | `0x14ca7fc` |

Defaults left blank were not read from the code (empty or built
elsewhere).

## Next (issue #1145)

EA's values are not needed (Tom, 2026-11-26): many players never had
them (installed after EA's servers went away), EA tuned them for a live
game, and the defaults work. #1145 lists the keys above for Tom to decide
one by one: keep the default or set our own value in
`tools/rr3-server-vars.example.json`. A `vars.dat` from before 2026-11-23,
if one turns up, is a reference only.

Open: are there bool or other wrappers that call `0x9a2530` with a key
passed in (their keys would be missing here)? Is any key read before 10712
is answered? Does iOS read the same keys?
