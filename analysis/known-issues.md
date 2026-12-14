# Known issues, Android and iOS (sweep of 2026-11-16)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every known problem found in the repo on 2026-11-16, and whether we know a
fix. Sources:
- all 137 open GitHub issues (body and latest comments);
- `docs/`, `analysis/`, `ios/`;
- `CHANGELOG.md`, `changelog.d/`, `tables/builds.csv`, `ios/tables/builds.csv`;
- `docs/server-box.md`, for what is live.

Not read: `game/`, `saves/`, binaries.

**State used:**
- Android build: **b57-stable** (2026-11-14).
- iOS build: **i13-beta** (2026-11-15, untested on an iPhone).
- Live server: **CC v6.18** and **MP v0.33** (`docs/server-box.md`,
  2026-11-16 04:28 UTC). MP v0.34 is on the box but not deployed.

**Status words:**
- **Fixed (where):** shipped in a build, or live on the server.
- **Written:** the fix exists in a tool, but isn't in a build or isn't
  deployed.
- **Workaround:** no fix; something players or admins can do instead.
- **No fix:** cause unknown, or no fix designed.
- **By design:** intended behaviour or a limit we accept.

"Test" marks a fix that still waits for an in-game test (#259).

Player-facing steps for helpers: docs/helpers-guide.md.

## Android

### Connecting and attestation

| Problem (what the player sees) | Cause | Status | Source |
|---|---|---|---|
| `CCDI0` (no Player ID) after a reinstall or Clear data: the most common case | New login key (`prr_secret.dat`); the server keeps the old one | **Fixed in b57** (`attest-dex@v4` replaces the key itself, locked bootloader, once a day). Test. Older builds and unlocked phones: admin reset on the site's Admin tab (CC v6.01, live), then force-stop and reopen | #676, #710, #423; `connection-refusals.md` §2, §8 |
| `CCDI0` that stays for the whole session after a server restart | The proof arrives before CC has seen the new key; the answer `challenge` ends the retry until the next start | **No fix.** Options A (503 instead of `challenge`, server only, recommended), B, C await Tom. Workaround: force-stop and reopen | #710 (handover 2026-11-15) |
| `CCDI0` with no reason shown | Every refusal looks the same to the game | **Fixed:** b57 shows the reason as a toast (test); refused phones get the news popup (CC v6.07 `--news-refused`, live) | #762; `connection-refusals.md` §9 |
| Refused when the game runs in Dual Apps / Second Space / Secure Folder / a work profile (largest refusal reason on 11-12) | Android names the app `UnknownPackage` (likely, not confirmed) | **Workaround:** run the game in the main space. Soft enforcement declined for now | #710; `connection-refusals.md` §2.3, §7 |
| Refused on a rooted phone with Tricky Store or a keybox module | Revoked keybox fails the revocation check | **Workaround:** take RR3 off the module's target list | `docs/key-attestation.md` |
| Some phones never pass (very old phones, possibly some Huawei without Google services) | No secure hardware, or a root CA we don't know | **No fix.** The root's name is now logged (`rr3_attest.py` v1.5, live) so a genuine vendor root can be added | #452, #710 |
| Old builds can't connect | b53 and older aren't on the allowlist | **Fixed:** update to b57. b54–b56 still connect and get an update popup | `docs/server-box.md` "Build allowlist" |
| The update popup's **Update Now** opens the dead Play Store page | Hard-wired in the game's Java | **Written:** `update-link@v1` (not in a build). Workaround: the URL is in the popup text (`site.example.org/update`) | #783; `docs/update-link.md` |
| A re-signed or "APK editor" copy is refused, or progress is lost after switching APK | Only devel's key is accepted; another key means a new Android id, so a new player | **By design.** Workaround: back up, install b57, restore including `files/doc` | `docs/installing.md` |
| New phone or factory reset: a new member, times and name lost | The player key is the Android id | **Workaround:** admin member move (CC v5.99, live). Self-service recovery undecided | #275 |

### Downloads and assets

| Problem | Cause | Status | Source |
|---|---|---|---|
| Slow phones (below ~200 KB/s) never finish the update pack | Server deadlines cut the download | **Fixed:** CC v6.08 (live) | #766 |
| Update pack slow (2–3 min) or stuck at 99.9 %, restarting from 0 | Box upload shared by every download; a 30 s pause on the phone cut the whole answer | **Partly fixed:** CC v6.20 (120 s per piece, cuts logged; live since 2026-11-16 18:28 in v6.22). Speed: CC v6.23 can send the pack from R2 once it is uploaded (not deployed yet) | #846, #857 |
| "Download Error" / 502s on busy nights | devel's asset server hit its open-file limit | **Workaround:** limit raised by hand, lost at the next restart of that server. Permanent fix is devel's | `docs/server-box.md` (release-night incident) |
| ~25% of pack downloads arrived without an attestation token | One proof per start, no retry | **Fixed in b56+** (`attest-dex@v3`); the asset gate is log only | #593; `analysis/asset-gate-tokenless.md` |
| Builds before b46 can't download at all | They use EA's dead CDN | **Fixed:** update to b57 | `analysis/asset-download.md` |
| A mod's `events.dat` undoes our WTT/LTS/Seasons dates | The phone keeps the modded file until a newer one is served | **Workaround:** put our file back (md5 `8fab40b6…`) | #776 |
| "Download All" / "Check for Asset Updates" may put EA's file back over ours | Unknown | **No fix;** untested | `analysis/asset-download.md` "Open questions" |
| Adreno manifest `10a2.bin` looks truncated | Unknown | **No fix;** research parked; unclear if players are affected | #73 |

### Online multiplayer (OMP)

| Problem | Cause | Status | Source |
|---|---|---|---|
| Can't get into races on mobile data | Carrier NAT changes the address | **Fixed:** MP v0.29 range admit (live). Wi-Fi workaround for the rest | #614 |
| Car contact switched on, but still no collisions (b57) | `omp-contact@v1` hooked the wrong path; the anti-griefing collision mode wins | **Written:** `omp-contact@v2` and CC v6.17 `contact_groups` (live). Needs a build with v2 and `--omp-contact-build` raised | #471, #821 |
| Opponents look see-through | Not found yet (step-3 lead corrected) | **No fix** | #471; `analysis/omp-contact.md` |
| A quitter's car jumps next to the leader (results not affected) | The quitter's phone keeps sending after "left" | **Written:** MP v0.34, not deployed | #774 |
| Crash on the OMP card or "version error" right after a car-group change | The new group isn't in the `onlinemp.dat` loaded at start | **Workaround:** restart the game once. Groups roll out a week before use | #383, #705 |
| One player never sees the OMP card | Likely the save lacks tutorial tips 119/133 (not confirmed) | **No fix.** Waits on that player's screenshot, logcat, save | #608 |
| A late finisher (5+ min after the winner) may be DNF; quitting right after the line loses the win | Settle timer starts at the winner's finish; "left" is trusted | **No fix** (late-finisher case not verified) | #709 |
| Wall hits slow the car or give a 5 s penalty | Physics slowdown plus the OMP timed penalty | **No fix.** Options found, none chosen (Tom) | #838 |
| The lobby can wait forever | No matchmaking timeout server variable | **No fix** | `analysis/omp-scheduled-events.md` |
| Disqualified after standing still for 10 s | The game's idle rule | **No fix** for players ("Disable Idle Disq" is trimmed from the menu) | `docs/multiplayer.md` |
| OMP car select shows the upgraded PR (the race itself is stock) | The `stock` patch acts at race start only | **No fix** (known gap) | `docs/multiplayer.md` |
| OMP card REWARD always shows 0 | Unknown where the card reads it | **No fix** | `docs/multiplayer.md` |
| OMP results screen showed .001/.002 times and +1000 rating | Fields swapped in CC's reply | **Fixed:** CC v5.67 (live). Test | #521 |
| Race Selector P2P player put into an OMP room | Leftover OMP slot, shared matchmaking | **Fixed:** b56+ `selector-p2p@v3`, MP v0.32 / CC v5.98 (live). Test | #469, #689 |
| Opponents frozen on the grid | Saved AI Skill "Dead" also stopped remote cars | **Fixed:** `settings@v3`+ (b39 on). Cause never confirmed by the player | #168 |
| Rematch from the results screen and from the menu go to different rooms | Different room event ids | **Fixed:** MP v0.19+ (live). Test | #280 |

### Time Trials, WTT and leaderboards

| Problem | Cause | Status | Source |
|---|---|---|---|
| "My time disappeared" / others can't see it | Anti-cheat hold | **By design.** Admin approves or rejects | `docs/cheat-detection.md` |
| Honest WTT runs at stock PR held by rule t6 | t6 compares with the most common PR on the board, which is upgraded | **No fix** (waits on Tom). Admin approves by hand | #606 |
| Speed cheaters reach the boards | No hold for car stats or ghost speed | **Written:** rule t8 in CC v6.14 (live) but **off** (`--no-hold-stats`) until it holds only better-than-usual stats. Hand rejects (CC v6.09) meanwhile | #771, #768 |
| WTT card and page show an empty board until the event has been opened once, every launch | Unknown | **No fix.** Workaround: start and quit the event. CC v6.19 logging (merged, not deployed) to find out | #811 |
| Leaderboard row menu: View Cars (maybe Ghost Challenge) gives a connection error | Unknown | **No fix;** waiting on Tom's answers | #415 |
| One tester got no WTT or leaderboards after the hidden-cars pack | Unknown; the link to the pack isn't proven | **No fix;** box counts never came back | #600 |
| Race Selector TT ended after one lap and lost the best | Board sync of debug event 18130 | **Fixed in b57** (`selector-times@v3`, confirmed in game) | #725 |
| Race Selector ghost and live delta wrong on another track | One ghost for all selector tracks | **No fix** (option designed, low priority) | #106, #725 |
| Clear my time: the WTT/TTC cards may not take the tap | Unknown whether they use the same tap handler | **Workaround:** Clear ALL from a career event | `docs/clear-time.md` |
| EA's "WINNER… contact r3winner@ea.com" popup for everyone | Game shows it for every prize-list WTT | **Fixed in b56+** (`wtt-winner`). Test. b54/b55 still show it | #596 |
| No way to clear a leaderboard username in game | The popup refuses an empty name | **Workaround:** delete `leaderboard_username.dat`, or an admin | #111 |
| A ban is evaded with a new phone or factory reset; gold paid can't be taken back | The player key is the Android id | **By design / limit** | `docs/lb-ban.md` |

### Career, events, cars and rewards

| Problem | Cause | Status | Source |
|---|---|---|---|
| Old Season rounds: top VP rewards (cars, rims, livery) out of reach | Re-run events pay VP to their newest round | **Workaround:** the cars are buyable (#600). Thresholds fix (option A) not written; rims and livery still out of reach | #648 |
| LTS "not scaled back like the special events" (tester) | Meaning not clarified | **No fix;** waits on the tester | #649 |
| Seasons LTS locked behind their round / 7-day timer | `events.dat` dates | **Written:** `rr3_wtt_dates.py` v8 `open`, tester set only | #651 |
| Debug "Add VP" can crash | Empty listener in the add-VP routine | **No fix adopted** (known fix in PhilouFox's lib; entry not in the limited menu) | `analysis/philoufox-lib.md` |
| Achievements awarded again and again | Facebook-slot user change wipes the list | **Fixed in b56+** (`no-gplay` `keep`) | #336, #627 |
| Main-menu crash at driver level 4 | Discount popup reads a null championship | **Fixed** b48+ | `analysis/championship-popup-crash.md` |
| Hot Laps crashes in the Race Selector | EA removed the mode | **Fixed:** hidden since b51 | #40 |

### Debug menu, UI and install

| Problem | Cause | Status | Source |
|---|---|---|---|
| HUD lap time and speed slide off screen at low cockpit FOV | Likely FOV projection (untested) | **Workaround:** FOV 37/40 or higher | #121 |
| Debug Camera: can't type values; Save Cam Tweaks does nothing | Save is a stub; no keyboard | **Workaround:** edit `camTweaks.dat` by hand | #122 |
| Bonnet camera doesn't level the horizon with tilt steering (Horizon Tilt) | EA's car appearance data: bonnet tilt flags off for every car | **Written:** `rr3_bonnet_tilt.py` v1 (game data), tested in game (low bonnet) | public #2, `docs/bonnet-tilt.md` |
| Vinyls over 50: the layer bar shows only the newest 50 | Game UI limit | **Fixed** to 300 vinyls in b56+ (test); the bar limit stays | #601 |
| Party Play needs two controllers | Controller gate | **Workaround:** debug menu Force 2 Players | `docs/party-play.md` |
| A32 crash (null pointer) on the GL thread, b52 | Unknown (multiplayer code) | **No fix;** not researched | #479 |
| Big stutters between mailbox and Race Now in Ghost Challenge | Not traced | **No fix** | `CHANGELOG.md` b52 test |
| Debug menu AI Skill Dead ignored in career races | Our settings loader runs after every profile save and turned Dead into None (`settings` v3–v5) | **Written:** `settings@v6`+ (in b59-alpha, untested) | #911 |
| Unfolded foldable / large tablet stuck on the EA splash (Android 16+) | Android ignores fixed orientation on large screens unless the app is a game by `appCategory` | **Written:** `app-category@v1` (manifest, in b59-alpha, untested). Workaround: aspect ratio 16:9, hold sideways, or play folded | #923 |
| "Package conflict" on install | Installed game has another key | **Workaround:** back up, uninstall, install, restore incl. `files/doc` | `docs/installing.md` |
| 0-byte save copies after a reinstall | `doc` folder permissions | **Workaround:** doc-folder fix | `docs/rish-guide.md` |
| Empty crash log | Android killed the game (usually memory), not a native crash | **Workaround:** live logcat | `docs/crash-logs.md` |

## iOS

### Connecting and allowlist

| Problem (what the iPhone player sees) | Cause | Status | Source |
|---|---|---|---|
| Re-signing with another Apple ID makes a new player (times and friends gone, sometimes the save) | CC keys an iPhone by IDFV, which changes with the signing team | **Workaround:** same Apple ID and tool every time; admin member move. Install guide undecided | #402, #275 |
| No attestation; the server trusts the iOS build tag, IDFV and player secret | App Attest needs a paid Apple team | **Workaround:** `--attest-ios-exempt` (live). App Attest is a design only | #451 |
| `CCDI0` on an iOS build not on the allowlist (e.g. `PRR i12-stable`) | Build tag not allowed | **By design.** Allowed: i09–i13 (2026-11-16) | `docs/server-box.md` |
| App stops opening after 7 days | Free Apple certificates expire | **Workaround:** re-sign weekly, or TrollStore where supported | #402 |

### Downloads and assets

| Problem | Cause | Status | Source |
|---|---|---|---|
| Start-up asks for 274 MB at every start and stalls around 233 MB | Active LTS series whose iOS art no server has | **Fixed:** i09+ `lts-filter`, plus the server's iOS `events.dat`. Test | #544 |
| "Download All" stops partway; some LTS and quest events have no art | 226 iOS lists unbuilt (705 files at 2048x1536, 2 `spa_low`) | **No fix:** needs the files from a device that has them | #400 |
| LCD iPhones (7/8/SE/XR/11) get zero-filled or missing GUI art | Missing 960x640 files were zero-filled | **Partly fixed:** 248 LCD packs live (2026-11-16) and an LCD IPA on the site; 780 files still missing | #400 |
| Pack downloads very slow (~22 s lost per pack) | devel's 302 redirect never ends its response | **Fix known** (devel: `Content-Length: 0`); not recorded as done | #248, #544 |
| Our asset update (data, music, OMP groups) never seen arriving on an iPhone | Unknown; likely waits behind failed pack downloads | **Unclear:** iPhones are on the normal asset set since 2026-11-16 03:22; never confirmed on a phone. Test | #401 |
| "All files downloaded", then 274 MB asked again at the next cold start | Unknown | **No fix** | #544 |
| WTT, plain LTS, TTC and Seasons don't come back on new dates | `wtt` patch left out of iOS builds since i08 | **Workaround:** LTS with iOS art back via `lts-filter`; `wtt` returns when the art is complete | `ios/docs/ios-patch.md` |
| No cloud-save restore on iPhone | CC gives iOS an empty list on purpose | **By design** for now | `docs/details/cloud-save-presets-details.md` |

### Time Trials and leaderboards

| Problem | Cause | Status | Source |
|---|---|---|---|
| Every iPhone Time Trial time held for an admin | iOS sends no PRR tag in its User-Agent (rule t7) | **Fixed:** CC v6.13 (live). Times held before stay held until an admin decides. Client patch (`rr3_ios_user_agent.py`) designed, not written | #741, #606 |
| Race Selector TT best wiped, laps reset | Board sync of event 18130 | **Fixed in i13** (`selector-times@v3`). Test | #725 |
| Can't clear your own time | Not ported before | **Fixed in i13** (`clear-time`). Test | — |

### OMP

| Problem | Cause | Status | Source |
|---|---|---|---|
| Car contact off for the whole room when an iPhone is in it | CC counted only Android builds as patched | **Written:** i13 `omp-contact@v1` and CC v6.11 (live), but `--omp-contact-ios-build` is 0 (off). Contact v1 also failed on Android | #471 |
| With contact on: one-sided, opponents see-through | Same as Android v1 | **No fix:** `omp-contact@v2` has no iOS port | #471 |
| iPhones get EA car groups in weeks where Android uses ours | iPhones had no `PRR_` groups | **Fixed in i15** (CC v6.73 `--omp-groups-ios-build 15`, live 2026-11-28: i15 gets Android's groups; untested in a match). i13/i14 keep `ios_cars` / `ios_leagues`; CC v6.81 (not on the box yet) drops those, older iPhones are being disconnected | `docs/multiplayer.md` |

### UI and builds

| Problem | Cause | Status | Source |
|---|---|---|---|
| CHANGE USERNAME button missing (i01–i03) | Settings refresh hid it | **Fixed** in i09+ (`username@v4`). Test | `ios/docs/ios-patch.md` |
| Possible Apple StoreKit prompt at start-up | Unknown | **No fix;** not investigated | `ios/docs/ios-patch.md` |
| Facebook friends, permissions and avatars fail | No Facebook SDK; our account sits in that slot | **By design** | `ios/docs/ios-patch.md` |
| Some iPhones run badly (16e can't start races; X heavy visuals; older 11/XR/8 fail) | Unknown | **Workaround:** LCD IPA; a community patch of unknown content for 7/8/11 | `ios/analysis/ios-binary.md` |
| IPAs needed AppData.dylib (i09, i11, i12) | Injection setting differed by build | **Fixed** in i13 (no reference) | `ios/tables/builds.csv` |
| i13 and most of i09–i12 never tested on an iPhone | — | Test | `ios/tables/builds.csv` |

## Both: server and site

| Problem | Cause | Status | Source |
|---|---|---|---|
| Nobody can sync for minutes after a CC restart | Slow start-up loads; lock storm | **Fixed:** lock storm v6.10, start in ~4 s v6.18 (both live) | #759, #833 |
| CC memory grows (~60 MB/h) | Unknown: leak or fragmentation | **Mitigated:** caps, `malloc_trim`, `mem:` log (v5.89); 24 h sample never posted | #664 |
| Live replay page draws the map mirrored; quitters shown as Finished | Page bugs | **Written:** merged (#731), devel must re-paste `replay.html` | #691 |
| Site "online" count drops idle phones | No request for 5+ min | **No fix** (known gap) | `docs/multiplayer.md` |
| devel's old CC server still runs with no gate (raw syncs, root, open files) | Never retired | **No fix:** retiring is on hold (Tom) | #504 |
| Server hardening: no log rotation, no daily `data/` backup | Not done | **No fix** | #143 |
| MP doesn't verify member ids | The UDP lobby has no token | **No fix;** IP rules only | `docs/blocklist.md` |
| NASCAR OMP test settings still live | Temporary test | **Pending:** rollback due before Tue 2026-11-17 00:00 UTC | `docs/server-box.md` |
| b54–b56 still allowed | Ending old builds not decided | **Pending** (Tom) | `docs/server-box.md` |

## Docs found out of date (fixed in the same PR)

- `docs/cheat-detection.md`: listed v5.94, v5.97, v6.13 and v6.14 as not
  deployed; all are live in CC v6.18 (t8 off).
- `docs/key-attestation.md` and `docs/README.md`: said `attest-dex@v4`
  (and v2, v3) was "not in a build"; v2 is in b53–b55, v3 in b56, v4 in
  b57.
- `docs/clear-time.md` "Limits": said the game doesn't upload WTT ghosts;
  `comp-ghost` has done so since b52.
- APK templates (`docs/commands.md`, `docs/cloudcell-test-server.md`,
  `docs/details/installing-details.md`, `docs/details/commands-details.md`)
  used `zip -d 'META-INF/*'`, which also deletes the Kotlin service files
  (#223). They now delete the signature files only, as b56 and b57 were
  built. The build records in `docs/details/builds-details.md` keep the
  command each build really used.

`docs/helpers-guide.md` was corrected in the same PR: mobile data in OMP
(#614), car contact, the quitter fix (#774), iPhone times (#741) and the
iOS allowlist.
