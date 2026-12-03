# iPhones' asset update (iOS asset set)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Our server sends game-data changes (WTT schedule, cars, music, layouts,
pictures) through the game's asset update. Android phones get the folder
`assets/` on the box (CC `--asset-update assets`). iPhones get their own
folder, `assets-ios/` (CC `--asset-update-ios assets-ios`, v6.02+), built
from Android's with `tools/rr3_ios_asset_set.py`. Every file and rule:
[details/ios-asset-set-details.md](details/ios-asset-set-details.md).

## Who can use it

Only iOS builds with `asset-path` (`ios/tools/rr3_ios_asset_path.py`,
#401): **i15 on**. Older builds look for the update list under a path
EA's iOS code never writes, so the download fails for the player (#401;
on 2026-11-09, 182 offers to iPhones, no download). So CC offers the set
only to i15 and later: **CC v6.66 `--asset-update-ios-build 15`**. Older
iPhones, and iPhones without a build label, get no asset update, as
today.

## What an i15 iPhone gets

The same as an Android b61/b62 phone, minus files an iPhone never reads,
plus the files i15's ports need:

| Files | Why | Source |
|---|---|---|
| Everything in Android's set (events, Seasons, quests, OMP groups, cars, fonts, loading screens, music, flag vinyls) | same game data on both platforms | Android's `assets/`, copied |
| **Not** the flag images' `.etc/.atc/.dxt` variants | Android GPU formats; iPhones use the `.ptc.pvr.z` one, which stays | dropped |
| 2013 songs, `LoadingScreen_EA.mp3` | PRR › Old soundtrack (debug-menu settings v12) | Android's set (md5-checked) |
| `gui/processed/DisplayMenu.gui` | Settings › Display › HUD › Transmission (`gearbox@v2`) | `mods/rr3_gearbox.py gui` |
| 6 `common/maintainance` files, with `sprites.ios.atlas` | the PRR tile's picture (`prr-tile@v1`) | `rr3_prr_tile_data.py` v4 |
| `PRR_OMPLeagueCard.gui` v10, `PRR_OMPTopBar.gui` | league card and ROOMS tab (`omp-leaguecard@v7`) | `rr3_omp_leaguecard_data.py` v10 |
| EA's 2018 OMP atlas at 960x640, with `sprites.ios.atlas` | the card's art | the same tool; the iOS index is the same bytes |

**events.dat: the same as Android's.** iPhones don't need an events.dat
with closed LTS any more: every iOS build since i09 has `lts-filter`, which
skips in the game itself each LTS whose iOS art isn't on our servers.
The full iOS pack set (1,179 packs, waiting for devel's upload) is built
from EA's own iOS lists, so the IPA needs **no new lists**: the phone
already asks for those packs by name. What opens the series is the lib:
`lts-filter@v2` (`ios/tools/rr3_ios_lts_filter.py` v1.1, for i15) lets
every LTS through as on Android, except 7 old series with no iOS list
(ios-patch-details section 76). It needs this folder's `events.dat` and
the upload; nothing in the folder changes.

## Gaps

- **7 LTS stay off on iPhones** (`lts-filter@v2`): `rookie_ms_mini_series`
  and `rookie_rc_mini_series` (Android list only), `season_2`,
  `season_3`, `supercheap_ford2017`, `supercheap_holden2017` (Android has
  their art in `asset_list_base_gui`, no iOS list names it) and
  `limited_time_series` (Season 1, in no list). Whether the IPA bundles
  their art is not checked. Delivering the 2 rookie lists through this
  folder instead of the IPA would need the iOS list loader traced for a
  list in `Library/Caches` (not done).
- **2 of the 1,179 packs are bad at 480x320 only**; no iPhone that runs
  14.0.1 keeps 480x320.

- **No 2048x1536 2018 OMP art exists for iOS** (EA made it at 960x640
  and 480x320 only). An iPhone that keeps 2048x1536 art loads today's
  atlas from its own data: the tabs should draw (the same names), the
  league card's 2018 row art does not.
- **iPhone not tested.** Nothing in the set has been seen on an iPhone:
  that a file in `Library/Caches` wins over the app's `res/` copy, the
  `.gui` files (Android's RC4 key assumed), the flags' `.ptc.pvr.z`
  images, and the songs.
- **Not checked against the IPA** (on the box, not in the repo): whether
  the IPA's `res/` has `common/maintainance`, `DisplayMenu.gui` and
  `custom.decals.nct` as Android has them. Read-only commands in the
  details.
- The league card's league titles and tracks come from CC only with
  `--omp-card-ios-build 15` (CC v6.65).
- **OMP groups:** the set carries our `onlinemp.dat.nct` (the `PRR_`
  groups), but CC still gives every iPhone the schedule's `ios_cars` /
  `ios_leagues` (EA groups) unless it runs with
  `--omp-groups-ios-build 15` (CC v6.73,
  [multiplayer.md](multiplayer.md)): then i15 gets Android's groups. Live
  (`cc.args`, 2026-11-28). CC v6.81 (on `main`, not on the box yet) drops
  the EA groups: with the flag, a `PRR_` week needs no `ios_cars` /
  `ios_leagues`, and older iPhones get Android's groups too (they are being
  disconnected).

## Use

```sh
python3 tools/rr3_ios_asset_set.py plan assets                 # what would change, nothing written
python3 tools/rr3_ios_asset_set.py build assets assets-ios.new  # then swap it in
python3 tools/rr3_ios_asset_set.py check assets-ios --android assets
```

On a machine without the repo (the box): build our 11 files in the repo
with `ours OUT`, copy them over, and pass `--ours OUT` to `build`.
**Rebuild after every change to Android's `assets/`**: the iOS folder is a
copy. `check --android assets` says when it is out of date.

**To undo:** remove `--asset-update-ios assets-ios --asset-update-ios-build 15` from CC's arguments
and restart CC (iPhones get no update again). Phones keep what they
downloaded.

Test: `tools/tests/rr3_ios_asset_set_test.py`.
