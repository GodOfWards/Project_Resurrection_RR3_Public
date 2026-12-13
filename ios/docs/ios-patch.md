# iOS: debug menu, build tag, our servers, store, Time Trial, username

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Status (2026-11-04, paused until after the Android release):** eight
tools in `ios/tools/`, one per feature like Android
([`ios/tools/README.md`](../tools/README.md)). One build, **i01-alpha**
(`ios/tables/builds.csv`), now **broken**: its Time Trial crashes at the
finish line (fixed in `rr3_ios_tt_laps.py` `best@v2`, not built yet).
Confirmed on an iPhone: the debug menu, the Race Selector and the build tag.
Details: [details/ios-patch-details.md](details/ios-patch-details.md).

## What it does

| Tool | Effect | Android twin | On an iPhone |
|---|---|---|---|
| `rr3_ios_debug_menu.py` (v1.15) | three quick taps in a screen corner open EA's debug menu, no password (`menu`); the Debug Race Selector's Sigma button shows and its screen stays open (`race`); AI Skill, Race Selector and **Time > Override Server Time are kept between starts, Override Server Time YES by default** (`settings`); no Sales entries (`nosales`); no skill recalculation after races (`noskillcalc`); no Hot Laps / OMP Tournament in the Race Selector (`modes`); **for beta and public builds, the limited menu** of Android's (`trim`, = Android v6: Race Selector, AI, Character › Unlock and three Character entries, PRR Website, Time, Time Trials › WTT, four Car entries, Party Play); **v1.7: no menu or pause panel in OMP, online, LTS and Time Trial races (`menu@v2`); the pause panel's Fix Physics Steps and Win do nothing (`nophysfix`, `nowin`); v1.9: the pause panel's Player AI does nothing (`noplayerai`); `trim@v10` = Android trim v9 (no Time Penalty switch-off; LTS, Car Market, Quests, more Car and Customisation entries, Character › Wallet)**; **v1.10: AI Skill Dead set in the menu holds past profile saves (`settings@v7`, = Android settings v6; `@v8` with the graphics tool)**; **v1.11: `trim@v14` = Android trim v10: + Championships › Season › Round › Add VP (needs the mod `vp-listener`)**; **v1.12: PRR › Old soundtrack (ON by default): RR3's 2013 soundtrack or EA's current one; races shuffle all 13 old or all 12 new race songs (`settings@v11` = Android settings v9, `@v12` with the graphics tool; `@v9`/`@v10` = Android v8); needs the 2013 songs served to iPhones (section 66)**; **v1.13: `trim@v16` (the default) = Android trim v13: + Career › Super Group › [group] › [series] › Reset Events; every Set Progress row (that one, WTT / TTC, LTS) reads Reset Events and only resets the series' events to not raced, so they can be raced again (`@v17` with the graphics tool; section 70)**; **v1.14: `trim@v18` = Android trim v14: + Car › ALL ONE CAR and Car › RANDOM OPPONENT CARS, for the AI lap-time bench (`@v19` with the graphics tool; section 79)**; **v1.15: `trim@v20` (the default) = Android trim v15: those two read "One Car: ON/OFF" and "Random Opp: ON/OFF" (`@v21` with the graphics tool; section 80)** | `rr3_debug_menu.py` | `menu`, `race` **confirmed**; the rest not tested |
| `rr3_ios_skip_tutorial.py` | a new player skips the tutorials: EA's own skip gives the Nissan Silvia S15 and marks the tutorial done, without its developer money | `rr3_skip_tutorial.py` v1 | not tested |
| `rr3_ios_race_laps.py` | Race Selector laps up to 99 | `rr3_race_laps.py` | not tested |
| `rr3_ios_friends_mail.py` | "someone beat your time" mail is kept for every event | `rr3_friends_mail.py` | not tested |
| `rr3_ios_selector_times.py` (v1.1) | the Race Selector keeps a Time Trial best per track and car; **v3: the leaderboard no longer wipes that best (no server sync for event 18130), and "never raced" is the game's -1, so laps keep counting (#725)** | `rr3_selector_times.py` v3 | not tested |
| `rr3_ios_prr_secret.py` | a player secret (kept in `Documents/prr_secret.dat`) sent with every request, for the PRR website login | `rr3_prr_secret.py` | not tested |
| `rr3_ios_prr_login.py` (v1.3) | debug menu › Web Browser › **PRR Website / Friends, Login** opens the PRR Friends login in the game's browser; v1.3 (`prr-login@v5`): also the login for the OMP ROOMS tab (`login_rooms`, `&next=rooms`) | `rr3_prr_login.py` v5 | not tested |
| `rr3_ios_comp_ghost.py` | WTT and TTC Time Trial ghosts are uploaded right after the run, like a normal Time Trial's | `rr3_comp_ghost.py` v1 | not tested |
| `rr3_ios_prr_social.py` (v1.1) | our account in the game's Facebook slot (id `prr:<member>`, named with the leaderboard username), kept logged in; Facebook friends, permissions and avatars fail at once (no Facebook SDK); the friends' details (10472) are asked from our server | `rr3_prr_social.py` v3 | not tested |
| `rr3_ios_no_gplay.py` (v1.2) | achievements are not awarded again when the social account changes (`keep`); no Facebook Login button or free-gold banner when logged out (`fblogin`); the green Settings button comes back as CHECK FOR UPDATES and opens our iOS page in the browser (`update`, v1.2; needs `update-link`); the old `fblogout` (no Logout button) is no longer in the default (prr-login uses that button) | `rr3_no_gplay.py` v5 (`keep`, `fblogin`, `update`) | not tested |
| `rr3_ios_build_tag.py` | Settings shows `14.0.1 [PRR i01-alpha]`; the tag goes to the server in subsync 68 | `rr3_build_tag.py` | **confirmed** (the tag shows) |
| `rr3_ios_cc_local.py` | Cloudcell sync to our server (`sync`), asset downloads (`cdn`) and the asset fallback (`fallback`) to our hosts; v1.2 `https`: every port but 80 uses https (#1015; needs `rr3_ios_cc_trust.py`) | `rr3_cc_local.py` | `cdn` reaches our host, no iOS packs yet; `sync` v1 reaches CC (i03, after the debug menu's server-time reset); `sync@v2` (moves `/time`) and `https` not tested |
| `rr3_ios_cc_trust.py` | for our CC host, trust our own CAs and only them (pinned by SHA-256, `--ca` from `rr3_ca.py bundle`); goes with `cc_local` `https` (#1015); needs `debug_menu` `nosales` | `rr3_cleartext.py` v2 (APK network config) | not tested |
| `rr3_ios_mtx.py` (v1.1) | the real-money store opens and Buy gives the pack at once; no App Store, no Apple ID, no payment; **v1.1 (`store@v2`): Buy works with no connection** | `rr3_mtx.py` v2 | not tested |
| `rr3_ios_drive_cost.py` | Time Trials cost no drive points | `rr3_drive_cost.py` | not tested |
| `rr3_ios_tt_laps.py` | Time Trial runs 2/3/5/9/17/unlimited laps, restarts the timer every lap (`reset`), or laps until a valid lap beats your best (`best`) | `rr3_tt_laps.py` (`best` v3 = Android v5: Watch Replay plays once) | `best@v1` **crashed** (i01); **`best@v2` confirmed** (i02, 2026-11-05); `best@v3` not tested |
| `rr3_ios_login_popup.py` | no "PLEASE LOG IN" pop-up when a Time Trial leaderboard opens | `rr3_login_popup.py` | not tested |
| `rr3_ios_noinject.py` | removes the ipa.store "fix" library that answers the game's Cloudcell requests on the phone, so they reach our server (`ipastore-fix`); optionally its download helper too (`appdata`) | none (iOS only) | not tested |
| `rr3_ios_omp.py` (v1.1) | Online Multiplayer: no social log-in (`nosocial`), our master server and port (`host`), **stock cars in OMP and WTT/TTC** (`stock`, = Android `stock` v2), open below Player Level 6 (`nolevel`) | `rr3_omp.py` | OMP works (i03); `stock` not tested |
| `rr3_ios_wtt.py` (v1.1) | **`wtt@v2` (the default, Simon's, i14-beta): only the Weekly Time Trials come back on new dates** (default 2026-11-17); plain LTS, TTC and Seasons keep EA's dates (moving them brought up a 274 MB / 74 MB download screen at start-up on Simon's iPhone); `wtt@v1` (`--version 1`) moves all four (section 61) | `rr3_wtt.py` v2 (= `wtt@v1`; Android has no WTT-only revision) | i14-beta (Simon): WTT card active, no download screen; needs our `events.dat` on the iPhone (#401) for the weeks after EA's last; left out of i08..i13 (below) |
| `rr3_ios_discount_popup.py` | stops the main menu crash at driver level 4 (the discount pop-up reads a missing championship) | `rr3_discount_popup.py` | not tested |
| `rr3_ios_username.py` (v1.3) | Settings › CHANGE USERNAME (RESTART REQUIRED) sets your leaderboard username (3–16 characters, restart to send it); our server shows it, and the game shows it as your own name. v2 shows the button (iOS never does); **v3 adds the red "Invalid username" line while typing and the button text**; **v4 stops the Settings refresh from hiding the button again** (v2/v3 most likely still showed none) | `rr3_username.py` v5 | not tested (v1 in i01..i03: button not on screen) |
| `mods/rr3_ios_vp_listener.py` (PhilouFox's mod, re-made) | adding VP to a round (debug menu › Championships › Add VP) skips an empty listener instead of crashing the game | `tools/mods/rr3_vp_listener.py` v1 | not tested |
| `mods/rr3_ios_vip_always.py` (PhilouFox's mod, re-made) | the VIP offer pops up after every paid car purchase (not free cars); PhilouFox's permission recorded in #931 (2026-12-09) | `tools/mods/rr3_vip_always.py` v1 | not tested |
| `rr3_ios_lb_tab.py` | event leaderboards open on Global, not Friends | `rr3_lb_tab.py` v1 | not tested |
| `rr3_ios_vinyl_limit.py` | up to 300 vinyls per car (`--limit N`, 51..1000; EA: 50) | `rr3_vinyl_limit.py` v1 | not tested |
| `rr3_ios_wtt_winner_popup.py` | the WTT/TTC winner pop-up's link goes elsewhere (`link`) and its notification is not shown (`hide`) | `rr3_wtt_winner_popup.py` v1 | not tested |
| `rr3_ios_omp_contact.py` (v1.1) | in an OMP race where the server turns contact on (StartMatch field 6), the other players' cars are solid and collide with yours, at the `onlinemp.dat` force scale (45%); lagging players stay ghosted; otherwise opponents stay ghosted; Race Selector P2P and LAN stay ghosted. **v1.1 (`omp-contact@v2`)** works through the game's anti-griefing rule set like Android v2; v1 (i13) gives no contact (sections 50, 52) | `rr3_omp_contact.py` v2 | not tested; our CC turns contact off while an iPhone is in the room until `--omp-contact-ios-build` is set to the first iNN with v2 |
| `rr3_ios_clear_time.py` | debug menu **PRR › Clear my time (tap)** / **Clear ALL my times**, then tap an event and Yes: your best time on it (or on every event) is cleared on the phone and, through the next syncs, on our leaderboards (undo on the PRR site within 24 h) | `rr3_clear_time.py` v1 | not tested |
| `rr3_ios_omp_classpos.py` | in a multiclass OMP race, the HUD position ("3rd") is your place **in your car class**, with each player's class sent by our MP server; no class sent = the overall position, as before; other modes unchanged (section 57) | `rr3_omp_classpos.py` v1 | not tested; needs the MP server to send the class (#327) |
| `rr3_ios_update_link.py` | **Update Now** on the game's "NEW UPDATE AVAILABLE" popup (and OK on "Update Required") opens our iOS download page, `https://site.example.org/ios/`, in the phone's browser instead of the App Store; `--url` sets another page (section 58) | `rr3_update_link.py` v1 | not tested |
| `rr3_ios_rrtv_link.py` (v1.1) | **VIEW CONTENT** on the "REAL RACING TV" news popup opens the link our server puts in the message, in the phone's browser; no link = it only closes the popup, as before; **v1.1 (`rrtv-link@v2`): an OMP invite link (`rr3://`) goes straight to the game, as the debug menu's Enter Deep Link, instead of out through iOS** (sections 59, 68) | `rr3_rrtv_link.py` v2 | not tested |
| `rr3_ios_cloud_sync.py` | the cloud save is uploaded when the game is paused or goes to the background, right after the game saves (not again within 5 minutes; `pause`), and the automatic upload comes every 4 h instead of 12 h (`timer`); iPhones already check the cloud list after every start, so Android's `startcheck` has no iOS part (section 69) | `rr3_cloud_sync.py` v1 | not tested; our server doesn't offer iPhones a restore yet (`--cloud-save-restore-all` is Android only) |
| `rr3_ios_asset_path.py` | **our asset update downloads on iPhones** (#401): the game's download folder ends in `/` as on Android, so the update list it writes (`Caches` + name + `.tmp`, missing a `/`) is where it then looks for it; files already downloaded are still found, nothing downloads again (section 60) | none (Android's folder already ends in `/`) | not tested; emulator-tested on i00's own code |
| `rr3_ios_champ_claim.py` | Seasons round reward tiers never read as claimed: the tier state (round hub, VP bar) and the "next tier" pick ignore the claimed list, so a tier claimed in EA's time shows as claimable again; claiming it is still refused ("Reward already claimed!"). Simon's Roundhub unlock for i14 (with his championships.bin edit); superseded by Android's served championships.bin (`rr3_championships.py` v3 `open`); left out of new builds (Tom, 2026-11-25) (sections 62, 63) | none (no Android tool writes it; the twin is the two calls 0x9ac10c and 0x9ac220) | in i14-beta; not tested by us |
| `rr3_ios_omp_league.py` | **Online Multiplayer plays the league our server gives you** (10536 field 32) instead of always league 1, and every screen shows the same current track whatever the league; **v2** invites and matchmaking offer that league's cars too; **v3 (the default)** opening an invite link asks the server for the schedule first, so a room's cars arrive before CONFIRM; `--version 1` / `2` write the older ones (section 64) | `rr3_omp_league.py` v3 | not tested; emulator-tested on i00's own code |
| `rr3_ios_omp_leaguecard.py` (v1.2) | **EA's 2018 C / B / A league card** on the OMP screen (Android v6): each row shows its league's title and three tracks, how many are racing, and its lock ("FINISH X MORE RACES IN C LEAGUE"); tap a row to race in that league (with `omp-league`); without our layout the game shows today's card, in your league. Needs our layout and EA's 2018 atlas on the iPhone and the card's data from our server, which today sends it only to Android builds (section 65). **v1.1 (`omp-leaguecard@v7`, the default): a third tab, ROOMS, opens the PRR site's Rooms page in the game's own browser; needs our tab bar `PRR_OMPTopBar` on the iPhone (asset update), else today's two tabs; `--version 6` writes v6** (section 73). **v1.2 (`omp-leaguecard@v8`, the default): ROOMS opens the site's Rooms card logged in (needs `prr-login@v5`), the public page when the login can't open; `--version 7` writes v7** (section 78) | `rr3_omp_leaguecard.py` v8 | not tested; emulator-tested on i00's own code |
| `mods/rr3_ios_gearbox.py` | **manual gearbox for touch players**: Settings › Display › HUD › Transmission (Auto / Manual); with Manual and a tilt control method the player's car shifts with invisible screen zones (Tilt A / C / C flipped: the right strip, top half up, bottom half down; Tilt B: the middle); AI cars, Wheel and Buttons stay automatic; kept in `Documents/gearbox.dat`; needs the edited `DisplayMenu.gui` served (based on PhilouFox's mod; section 67) | `tools/mods/rr3_gearbox.py` v2 | not tested; emulator-tested on i00's own code |
| `rr3_ios_prr_tile.py` | the main menu's **NEED FOR SPEED NO LIMITS** tile opens the Project Resurrection site, `https://site.example.org`, in the phone's browser instead of the App Store; no 50-gold first-tap reward and no "EARN 50" ribbon. Our P:R picture on the tile is game data: `tools/rr3_prr_tile_data.py` v4 writes it with the iOS index, for the iPhones' asset update (builds with `asset-path`; not served yet: sections 71, 73.1) | `rr3_prr_tile.py` v1 | not tested; emulator-tested on i00's own code |
| `rr3_ios_news_poll.py` | **room and invite popups without a restart**: each time the game's own browser closes, the game asks our server for its news at once and may show one more news popup this session, so a room joined (or an invite queued) on the site pops up on the next menu frame ([../../docs/news-poll.md](../../docs/news-poll.md), #1585) | `rr3_news_poll.py` v1 | not tested; our server doesn't treat iPhones as news-poll builds yet (no iOS `--news-poll-build`) |

**`wtt` is left out of iOS builds for now** (Tom, 2026-11-10, #544): with
it, the game asks for the LTS art at every start (1.2 GB on a fresh
install, 274 MB after sideloading), and our iOS packs don't have that art
yet (#400). Without `wtt`, WTT, LTS, TTC and Seasons stay at EA's
original, ended dates, as on i04. i08 is the first build without it; it
comes back once the LTS art is in the iOS packs.

**i14-beta (Simon, 2026-11-22):** WTT is back as `wtt@v2` (WTT only; the
other series stay at EA's dates, so no LTS art is asked for), with
`champ-claim` and a `championships.bin.nct` in the IPA that reopens every
Seasons 1-5 round until 2076 (data, sections 62, 63): Simon's Roundhub
unlock, i14 only. Tom (2026-11-25): new builds use Android's served
championships.bin (`rr3_championships.py` v3 `open`, through
`asset-path`) and leave both out. i14 has no `asset-path`, so it still
doesn't load our asset update (#401).

**`rr3_ios_lts_filter.py` (i09 on, 2026-11-12):** Simon (the iOS dev
team) brought LTS back for only the **188 series whose art is in the iOS
LTS folders**; the 171 old series whose art is gone stay off. His test:
the start-up download no longer stalls, and a listed series downloads its
art and plays. The tool writes his bytes (i09 rebuilt byte for byte). With
it, i09 also has `debug-menu` `trim@v8` (his edit: the LTS and Car Market
menus). i10 = i09 without the AppData.dylib load command (`noinject`
`appdata`), so the IPA no longer needs that file. Details: sections 37, 38.

**`lts-filter@v2` (v1.1, 2026-11-26, #544; for i15, in no build yet):**
every LTS opens as on Android, except 7 old series whose art no iOS list
names (the 2 rookie mini series, Seasons 1-3 and the two 2017 Supercheap
series). The 171 series v1 left out had no hosted iOS packs; the full
set of 1,179 packs is built from EA's own iOS lists, so the IPA's lists
already ask for them and no IPA change is needed. **Needs devel's upload
of those packs first** (else the old stall comes back) and Android's
`events.dat` through the asset update. v1 stays (`--version 1`). Not
tested on an iPhone. Details: section 76.

**`rr3_ios_graphics.py` (i11 on, 2026-11-13):** Simon's second edit, in
i11-beta. The debug menu gets **PRR › Framerate Target** (60 or 120 FPS on
120 Hz screens; hidden on others) and **PRR › Max Graphics (restart)**
(highest quality settings; several quality values fixed). Both are saved
in our debug-menu settings file. It needs `debug-menu` `settings@v6` and
`trim@v9`, his hooks in that tool's code. i11 loads AppData.dylib again
(`noinject=ipastore-fix`, as i09). Details: sections 39, 40. Not tested by
us.

**b56 ports (2026-11-13):** the Android changes that went into b56 are
ported: `debug-menu` v1.7, `mtx` v1.1, `no-gplay` v1.1, `selector-p2p`
v1.1 (`@v3`), `graphics` v1.1 (accepts `trim@v11`) and the new `lb-tab`,
`vinyl-limit` and `wtt-winner-popup`. In no build yet. Details: sections
41..47.

## How to use

1. You need a **decrypted** 14.0.1 IPA. Open it as a zip and extract
   `Payload/RealRacing3.app/RealRacing3`. Its md5 must be
   `07616e0d167ff131019fb0cb305e37e5`.
2. Run the tools you want on it, one after another, each reading and
   writing the same file. For example the debug menu only:

   ```bash
   python3 ios/tools/rr3_ios_debug_menu.py patch RealRacing3 RealRacing3
   ```

   The full sequence of a build (every tool, with their options) is in
   [`ios/tools/README.md`](../tools/README.md) "A full build".
3. Put the file back in the IPA as `RealRacing3`, **re-sign** the IPA
   (AltStore, Sideloadly, TrollStore, ...) and install it.
4. What a file contains: `check` per tool, or every tool at once:

   ```bash
   python3 ios/tools/rr3_ios_build.py patches RealRacing3
   ```

## Limits

- `cdn` needs packs built for iOS on the server, under the md5s of the
  iOS asset lists (`Payload/RealRacing3.app/res/asset_list_*.txt`); the
  Android packs don't fit. Details: `ios/analysis/ios-binary.md`, "First
  iPhone test".
- Addresses found by matching the Android lib.
- Only this exact binary (each tool refuses bytes it doesn't recognise).
- `sync` on a port other than 443 is plain http (with v1.2 part `https`,
  every port but 80 is https; `ios/analysis/ios-https.md`). The 14.0.1 IPA's
  `Info.plist` already allows it (`NSAllowsArbitraryLoads: True`), so
  nothing to change there. `sync` v2 (`rr3_ios_cc_local.py` v1.1) also
  moves the server time request (`/time`): without a reliable server time
  multiplayer doesn't work (i03, 2026-11-05). Builds i01..i03 have v1.
- `sync`: our server identifies players by the Android id or the Synergy
  id; **from CC v5.46 an iPhone by its `identifierForVendor`** (header
  entry type 1). Before v5.46 every iPhone was `unknown` (member 1), and
  its syncs without a subsync 68 (best times, leaderboards) were refused
  (i03, 2026-11-05). A re-sign with another Apple ID changes the IDFV, so
  the player starts over (`docs/community-leaderboard-server.md`, #299).
- `tag`: iOS build tags use `i` (`PRR i01-alpha`). The servers accept
  `i` tags from `rr3_build_policy.py` v1.2 / CC v5.33 / MP v0.20 (deployed
  2026-11-04, `PRR i01-alpha` in the allowlist). iOS's User-Agent is the
  system one (`RealRacing3/14.0.1 CFNetwork/… Darwin/…`, no tag); CC reads
  the tag from subsync 68 (i03, 2026-11-05).
- `store`: as on Android, every pack is listed, prices are probably
  blank and a pack can be bought again. Whether iOS's StoreKit code still
  shows an Apple prompt at start-up (restore, promoted purchases) is unknown.
