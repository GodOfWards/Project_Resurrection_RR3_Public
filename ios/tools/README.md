# iOS tools

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Patch tools for RR3's **iOS** executable, one per feature like the Android
tools in `tools/` (split out of the single `rr3_ios_patch.py` v1.8 on
2026-11-04, same bytes). Research and every address:
`ios/analysis/ios-binary.md`, `ios/docs/details/ios-patch-details.md`,
issue #299.

**Input:** `Payload/RealRacing3.app/RealRacing3` from a decrypted 14.0.1
IPA, md5 `07616e0d167ff131019fb0cb305e37e5` (build `i00`). The binary is not
in the repo; an `.ipa` is a zip, so any zip tool extracts it. Any change
breaks the signature: the IPA is re-signed after patching.

**No i00 at hand?** Every tool's `--restore` writes the original bytes
back, so any of our builds gives i00 again. From i07 (2026-11-10): every tool's `patch F F --restore` as below,
with `debug_menu` `--parts menu,race,settings,nosales,noskillcalc,modes,trim`
(checked: i07 gives `07616e0d…`). From i05 (2026-11-08): run each
tool with `patch F F --restore`, `omp` with `--parts
nosocial,host,stock,nolevel` and `cc_local` with `--parts sync,cdn,fallback`
(the other tools' default parts cover what i05 has), then check the md5 is
`07616e0d…`. i06 was built from an i00 made this way.

## The tools

| Tool (v1.0) | Parts | `patches` entry | Android twin | On an iPhone |
|---|---|---|---|---|
| `rr3_ios_cc_local.py` (v1.2) | `sync` (`--host`, `--port`; v2 also moves `/time`, `--sync-version 1` writes v1), `cdn` (`--cdn-host`), `fallback` (`--fallback-host`, 25 chars), `https` (v1.2, #1015: every port but 80 uses https, 3 words at 0x1016e2844; not in the default; needs `rr3_ios_cc_trust.py`; `ios/analysis/ios-https.md`); default `sync` | `cc-local=sync@v2=HOST:PORT+cdn=HOST+fallback=HOST` (`+https` with v1.2's part) | `rr3_cc_local.py` | `cdn` reaches our host; no iOS packs on the server yet; `sync` v1 reaches CC (i03); v2 not tested |
| `rr3_ios_debug_menu.py` (v1.15) | `menu` (v2 (v1.7, = Android menu v2, #635): no menu or pause tweak panel in OMP, online, LTS and Time Trial races, code `asm/rr3_ios_debug_menu_gate.s`, 156 bytes at 0x102b51c00; `--menu-version 1` writes v1, taps count everywhere), `race`, `settings` (v11 (v1.12, the default, = Android settings v9, #957): v7 + PRR\|Old soundtrack (entry 216, byte 0x103251ee8, flags bit 4), both soundtracks shuffle, code `asm/rr3_ios_debug_menu_music.s`, 344 bytes at 0x102b518b0 + paths at 0x102b4fc80 (740) and 0x102b50980 (480); v12 = v11 + the graphics hooks; v9 / v10 = the same with the new soundtrack's per-track songs (= Android settings v8); v7 (v1.10, = Android settings v6, #911): v5 with a saved AI Skill Dead left as it is, so Dead holds past profile saves, one word at 0x102b516c0; v8 = v7 + Simon's graphics hooks, with `rr3_ios_graphics.py`; v5: + PRR\|Offline and PRR\|Pin date; code: `asm/rr3_ios_debug_menu_settings.s`, 684 bytes at 0x102b51600; `--settings-version 4` writes v4, 420 bytes at 0x102341b40), `nosales`, `noskillcalc`, `modes` (code: `asm/rr3_ios_debug_menu_modes.s`), `nophysfix` and `nowin` (v1.7, = Android's: the pause panel's Fix Physics Steps and Win do nothing), `noplayerai` (v1.9, = Android's: the pause panel's Player AI does nothing, 0x1007dfacc), `trim` (limited menu, only with `--parts`; v20 (v1.15, the default, = Android trim v15, #1591): v18 with both bench entries readable, "One Car: ON/OFF" / "Random Opp: ON/OFF" (refresh 0x1002ec9a8 `cmp w25, #0x2b` -> `b 0x102b51a10`, `asm/rr3_ios_debug_menu_values.s`, 136 bytes in the settings slot after the soundtrack code); v21 = v20 + the graphics check; v18 (v1.14, = Android trim v14, #1591): v16 + Car › ALL ONE CAR and Car › RANDOM OPPONENT CARS (AI bench), the prefix list at 0x102b4f400 grows to 816 bytes (up to 0x102b4f730), same filter code; v19 = v18 + the graphics check; v16 (v1.13, the default, = Android trim v13, #1139): v14 + Career › Super Group › [group] › [series] › Reset Events, every Set Progress row reset-only and relabelled (3 callback words, the label string and 2 words per row; the pair list grows to 0x102b51528, `asm/rr3_ios_debug_menu_filter_v16.s`), **needs `mods/rr3_ios_vp_listener.py`**; v17 = v16 + the graphics check; v14 (v1.11, = Android trim v10, #648): v12 + Championships › Season › Round › Add VP (the call 0x1002e0c80 kept, a prefix + suffix pair check, 164 bytes at 0x102b51460, `asm/rr3_ios_debug_menu_filter_v14.s`), **needs `mods/rr3_ios_vp_listener.py`**; v15 = v14 + the graphics check; v12 (v1.8, = Android trim v9): Android's #683 list + Character › Wallet, no Time Penalty, the same 96 bytes at 0x102b51400 + the 775-byte list at 0x102b4f400 (v10, v1.7: the list at 0x102b4ec00, now Simon's toast; code `asm/rr3_ios_debug_menu_filter_v10.s`); v8 (v1.5, Simon's i09): + the LTS and Car Market menus, 405 bytes at 0x102b51400; v7: + Clear money & gold, Car › Toggle VIP, the whole Time Trials menu, 388 bytes; code: `asm/rr3_ios_debug_menu_filter.s`; `--trim-version 8` / `7` / `6` write the older ones; `--settings-version 6` / `--trim-version 9`, `11`, `13`, `15` or `17` = v5 / v8, v10, v12, v14 or v16 + Simon's i11 hooks into `rr3_ios_graphics.py`, only with that tool) | `debug-menu=menu@v2+race+settings@v5+nosales+noskillcalc+modes+trim@v12+nophysfix+nowin+noplayerai` (no `noplayerai` before v1.9); plain `menu` = v1 (i01..i11), `trim@v11` (i12-beta), `trim@v7` (i07, i08), `trim@v8` (i09, i10), `settings@v6`/`trim@v9` (i11), `trim@v16`/`@v17` (v1.13), `trim@v18`/`@v19` (v1.14), `trim@v20`/`@v21` (v1.15, no build yet); v4 / v6 still read as plain `settings` / `trim` (i04..i06 unchanged) | `rr3_debug_menu.py` (`menu` v2, `settings` v6 = iOS v7, `trim` v9 = iOS v10/v12, `trim` v10 = iOS v14, `trim` v13 = iOS v16 (without Android v11/v12's 1,000 VP), `trim` v14 = iOS v18, `trim` v15 = iOS v20, `nophysfix`, `nowin`, `noplayerai`) | `menu` v1, `race` **confirmed** (2026-11-03); the rest not tested on an iPhone |
| `rr3_ios_skip_tutorial.py` (2026-11-08) | one | `skip-tutorial` | `rr3_skip_tutorial.py` v1 | not tested |
| `rr3_ios_race_laps.py` (2026-11-06) | one | `race-laps` | `rr3_race_laps.py` | not tested |
| `rr3_ios_friends_mail.py` (2026-11-06) | one | `friends-mail` | `rr3_friends_mail.py` | not tested |
| `rr3_ios_prr_secret.py` (2026-11-06) | one (code: `asm/rr3_ios_prr_secret.s`, 372 bytes at 0x102b50800) | `prr-secret` | `rr3_prr_secret.py` | not tested |
| `rr3_ios_prr_login.py` (v1.3) | one (code: `asm/rr3_ios_prr_login.s`, 516 bytes at 0x102b50c00, v4's title "Project Resurrection" (v1/v3: "Project Real Resurrection"); v3 `asm/rr3_ios_prr_login_v3.s`, 256 bytes at 0x102b50e04; needs `prr-secret`; `--login-version 1/3/4/5`; v3, v4 and v5 refuse `no-gplay` part `fblogout`; `--url-base` (#1366): another site, at most 65 characters (v5: 54), its format in the slot's tail 0x102b50f04..0x102b51000. **v1.3 (#1584): v5 (default) = v4 + `login_rooms` (0x102b50f54) for the OMP ROOMS tab, the login URL with `&next=rooms`; login +0x128 `adr x2` -> `bl pick_fmt`; `asm/rr3_ios_prr_login_v5.s` in the tail (80-byte base slot, 52 bytes of code, 120-byte rooms format slot)**) | `prr-login@v5` (v4: `prr-login@v4`, v3: `prr-login@v3`, v1: `prr-login`; another site: `prr-login@v5 url=BASE`) | `rr3_prr_login.py` v5 | not tested; v1's code cross-checked against Android's code; v5 emulator-tested (ios-patch-details section 78) |
| `rr3_ios_community.py` (2026-11-10) | one (code: `asm/rr3_ios_community.s`, v1 752 / v2 784 bytes at 0x102b52200, slot up to 0x102b52540 (0x102b52a00 until 2026-11-26); `--community-version 1/2`; `--site-url` (#1366): another website URL, at most 47 characters, in the slot's tail 0x102b52510..0x102b52540) | `community@v2` (v1: `community`; another site: `community@v2 url=URL`) | `rr3_community.py` v2 | not tested |
| `rr3_ios_prr_social.py` (v1.1) | one (code: `asm/rr3_ios_prr_social.s`, 388 bytes at 0x102b51000; uses `username`'s file when present; `--social-version 1/2/3`) | `prr-social@v3` (v2: `prr-social@v2`, v1: `prr-social`) | `rr3_prr_social.py` v3 | not tested; emulator-tested on the real code |
| `rr3_ios_no_gplay.py` (v1.2, 2026-11-26) | `keep` (= Android v3: achievements not re-awarded on an authenticator change), `fblogin` (= Android v4: no Facebook Login or banner when logged out), `update` (v1.2, = Android v5: the green Google Play button in Settings reads CHECK FOR UPDATES and opens update-link's URL in the browser; 4 sites; code `asm/rr3_ios_no_gplay_update.s`, 240 bytes at 0x102b50630, slot up to 0x102b50800; no flags; **needs `update-link@v1`**, patch refuses without it), default `keep,fblogin,update` (`--parts keep,fblogin` writes v1.1); `fblogout` (v1.0, not in the default; refused over `prr-login@v3`/`@v4`, which reuses that button); Android's `ui` has nothing to patch on iOS | `no-gplay=keep+fblogin+update` (v1.1: `no-gplay=keep+fblogin`, v1.0: `no-gplay=fblogout`) | `rr3_no_gplay.py` v5 | not tested on an iPhone; `update` emulator-tested on i00's own code (ios-patch-details section 72); `fblogout` left out of i07..i11 |
| `rr3_ios_comp_ghost.py` (2026-11-06) | one | `comp-ghost` | `rr3_comp_ghost.py` v1 | not tested |
| `rr3_ios_selector_times.py` (v1.1, 2026-11-15) | one (code: `asm/rr3_ios_selector_times.s`, 756 bytes at 0x102b50010 plus, v3, 80 bytes at 0x102b50410 (`fix`, `sel_gate`); v3 also hooks the leaderboard row 0x100254f0c; `--version 2` writes v2) | `selector-times@v3` (v2: `selector-times`) | `rr3_selector_times.py` v3 | not tested |
| `rr3_ios_selector_p2p.py` (v1.1, 2026-11-13) | one (code: `asm/rr3_ios_selector_p2p.s`, v3 320 bytes at 0x102b52a00 (v2: 184); `--version 1` / `2` write v1 / v2) | `selector-p2p@v3` (v2: `selector-p2p@v2`, v1: `selector-p2p`) | `rr3_selector_p2p.py` v3 | not tested |
| `rr3_ios_mtx.py` (v1.1, 2026-11-13) | `open`, `buy`, `valid`, `list`, `online` (v1.1, = Android v2: no connection check before Buy, 4 sites; `--version 1` writes v1) | `store@v2` (v1: `store`) | `rr3_mtx.py` v2 | not tested |
| `rr3_ios_build_tag.py` | one (`--tag "PRR iNN-channel"`) | `build-tag=PRR i01-alpha` | `rr3_build_tag.py` | **confirmed**: the tag shows (i01, 2026-11-04) |
| `rr3_ios_drive_cost.py` | one | `free-drives` | `rr3_drive_cost.py` | not tested |
| `rr3_ios_tt_laps.py` (v1.1) | one (`--laps 2/3/5/9/17/unlimited/reset/best`, `--best-version`) | `tt-laps=best@v3` | `rr3_tt_laps.py` (`best` v3 = Android v5) | `best@v1` (i01) **crashed** at the finish line; **`best@v2` confirmed** (i02, 2026-11-05); `best@v3` (Watch Replay plays once) not tested |
| `rr3_ios_discount_popup.py` (2026-11-06) | one | `discount-popup` | `rr3_discount_popup.py` | not tested (the same level-4 crash is in the iOS code) |
| `rr3_ios_login_popup.py` | one | `no-login-popup` | `rr3_login_popup.py` | not tested |
| `rr3_ios_username.py` (v1.3) | one (code: `asm/rr3_ios_username.s`; v2 `asm/rr3_ios_username_button.s`; v3 `asm/rr3_ios_username_v3.s`; v4 = v3 + one word; `--username-version 1/2/3/4`) | `username@v4` (v3: `username@v3`, v2: `username@v2`, v1: `username`) | `rr3_username.py` v5 (v3 adds the live check and the Settings label) | v1 (i01..i03): button not on screen; v2 (i04)/v3 most likely hidden by the Settings refresh; v4 not tested |
| `rr3_ios_wtt.py` (v1.1, 2026-11-25) | one (`--start`, default 2026-11-17); v2 (v1.1, the default, Simon's i14-beta): WTT only, plain LTS, Seasons and TTC keep EA's dates (shift 0), code `asm/rr3_ios_wtt.s`, 144 bytes at 0x102341e34; v1 (v1.0): all four moved, `asm/rr3_ios_wtt_v1.s`, 124 bytes at 0x102341da0, `--version 1` writes it (with `--lts-start`, `--round-start`) | `wtt@v2=DATE` (v1: `wtt=DATE+lts=DATE+rounds=DATE`) | `rr3_wtt.py` v2 (= v1) | v2 in i14-beta: WTT card active, no download screen (Simon); needs our data files on the iPhone (#401) |
| `rr3_ios_browser_links.py` (2026-11-10) | one (code: `asm/rr3_ios_browser_links.s`, 188 bytes at 0x102b52e00, slot up to 0x102b52ec0 since 2026-11-26) | `browser-rr3@v1` | `rr3_browser_links.py` v1 | not tested on an iPhone; emulator-tested on the game's own function |
| `rr3_ios_offline.py` (v1.1, 2026-11-19) | one (code: `asm/rr3_ios_offline.s`, 192 bytes at 0x102b53200; needs `debug-menu` settings v5 or later) | `offline` | `rr3_offline.py` v1 (H1..H4; H5 has no iOS twin) | not tested on an iPhone; emulator-tested (flag 0 and 1) |
| `rr3_ios_graphics.py` (v1.6, 2026-11-26; accepts `settings@v8` (v1.3), `trim@v15` (v1.4), `settings@v10`/`@v12` (v1.5) and `trim@v17` (v1.6)) | one, `graphics` (1,224 bytes at 0x102b539a0 + 20 sites; Simon's i11 edit; needs `debug-menu` `settings@v6`, `@v8`, `@v10` or `@v12` and `trim@v9`, `@v11`, `@v13`, `@v15` or `@v17`); v2 (v1.2, the default): + Simon's startup toast, 1,805 bytes at 0x102b4ec00, hooked at 0x102b53b78, flags 0x10332f720..0x10332f740; `--graphics-version 1` writes v1 | `graphics@v2` (v1: `graphics`) | none (iOS only) | in Simon's i11 builds; not tested by us |
| `rr3_ios_lts_filter.py` (v1.1, 2026-11-26) | one; v2 (the default, #544): every LTS goes on as on Android except 7 folders with no iOS list (code `asm/rr3_ios_lts_filter.s` + 7-hash SKIP table, 240 bytes at 0x102b53300); v1 (v1.0, Simon's i09 edit): only 188 folders (`asm/rr3_ios_lts_filter_v1.s` + 188-hash table, 1,688 bytes), `--version 1` writes it | `lts-filter@v2` (v1: `lts-filter`) | none (iOS only) | v1 in i09 (Simon): the LTS stall is gone; v2 not tested, needs the 1,179 iOS packs uploaded |
| `rr3_ios_lb_tab.py` (v1.0, 2026-11-13) | one (no code) | `lb-global` | `rr3_lb_tab.py` v1 | not tested |
| `rr3_ios_vinyl_limit.py` (v1.0, 2026-11-13) | one (`--limit N`, 51..1000, default 300; one int32 at 0x102347c10, no code) | `vinyl-limit=300` | `rr3_vinyl_limit.py` v1 | not tested |
| `rr3_ios_wtt_winner_popup.py` (v1.0, 2026-11-13) | `link`, `hide` (default both; no code) | `wtt-winner=link+hide` | `rr3_wtt_winner_popup.py` v1 | not tested |
| `rr3_ios_omp_contact.py` (v1.1, 2026-11-19) | one (code: `asm/rr3_ios_omp_contact.s`, v2 104 bytes at 0x102b4fc00, slot up to 0x102b4fc80 (0x102b50000 until 2026-11-26); no flags): OMP car contact when the server's StartMatch reply sets field 6; v2 (v1.1, = Android v2): the anti-griefing rule set gives remote cars mode 0 instead of 6 (0x10049ef78) and hits are scaled to 45% (0x10098bb3c); v1 (v1.0, 4 sites, 120 bytes) for network cars, gives no contact; `--version 1` writes v1 | `omp-contact@v2` (v1: `omp-contact@v1`, i13) | `rr3_omp_contact.py` v2 | not tested on an iPhone; emulator-tested on i00's own code (sections 50, 52) |
| `rr3_ios_clear_time.py` (v1.0, 2026-11-15) | one (code: `asm/rr3_ios_clear_time.s`, 920 bytes in its cave 0x102b4f800..0x102b4fc00; PRR\|Clear my time (tap) and PRR\|Clear ALL my times, EA's entries 43 and 142 relabelled) | `clear-time` | `rr3_clear_time.py` v1 | not tested on an iPhone; emulator-tested on the real code |
| `rr3_ios_omp_classpos.py` (v1.0, 2026-11-19) | one (code: `asm/rr3_ios_omp_classpos.s`, 252 bytes at 0x102b51d00, slot up to 0x102b52000; 1 site 0x100492700; no flags): in OMP the HUD position counts only the cars of your class (class per roster slot from MP, `CLASS_FIELD` 0x2e4 provisional, as Android) | `omp-classpos@v1` | `rr3_omp_classpos.py` v1 | not tested on an iPhone; emulator-tested on i00's own code (section 57) |
| `rr3_ios_update_link.py` (v1.0, 2026-11-19) | one (`--url`, default `https://site.example.org/ios/`, at most 207 characters; code: `asm/rr3_ios_update_link.s`, 48 bytes + the URL at 0x102b52000, slot up to 0x102b52100; 2 sites; no flags): Update Now ("NEW UPDATE AVAILABLE") and Update Required OK open the URL in the phone's browser instead of the App Store | `update-link@v1` (another URL: `update-link@v1 url=URL`, as Android's; `update-link@v1=URL` until 2026-12-02) | `rr3_update_link.py` v1 (Android opens `/update`) | not tested on an iPhone; emulator-tested on i00's own code (section 58) |
| `rr3_ios_rrtv_link.py` (v1.1, 2026-11-26) | one (code: `asm/rr3_ios_rrtv_link.s`, v2 196 bytes at 0x102b52100, slot up to 0x102b52200; 1 site 0x1001b9574; no flags): the REAL RACING TV popup's VIEW CONTENT opens the item's string 2 (CC `--news` `url`) in the phone's browser; v2 (v1.1, = Android v2, #918): an `rr3://` string 2 goes to the game's deep-link dispatcher (0x100144888, 0x1007c0e6c) instead, as "Main Menu > Enter Deep Link"; v1 (v1.0, 40 bytes): every link to the browser; `--version 1` writes v1 | `rrtv-link@v2` (v1: `rrtv-link@v1`) | `rr3_rrtv_link.py` v2 | not tested on an iPhone; emulator-tested on i00's own code (sections 59, 68) |
| `rr3_ios_cloud_sync.py` (v1.0, 2026-11-26) | `timer` (0x1017021ec: QueueUpload's interval 4 h instead of 12 h), `pause` (0x10092cf64, the end of `applicationWillResignActive:`: after EA's pause save, an upload + sync unless the last upload is under 5 minutes old; code `asm/rr3_ios_cloud_sync.s`, 176 bytes at 0x101bec80c, slot up to 0x101bec940); default both; no flags. Android's `startcheck` is not needed: iOS already sets the cloud-list flag on every load | `cloud-sync=timer+pause` | `rr3_cloud_sync.py` v1 (`timer+startcheck+pause`) | not tested on an iPhone; emulator-tested on i00's own code (section 69); CC gives iPhones no restore yet |
| `rr3_ios_prr_tile.py` (v1.0, 2026-11-26) | one (in place, no cave, no flags; 2 sites: 0x100b4af7c `cbz` -> `nop`, the ribbon always hidden; 0x100b4b00c..0x100b4b04c the reward check and block start -> `asm/rr3_ios_prr_tile.s`, 64 bytes; `--url` (#1366): another site, at most 27 characters): the main-menu NFS tile (NFSCrossPromotion, tap handler 0x100b4afa4) opens `https://site.example.org` in the phone's browser (0x10170a87c) instead of the NFS App Store page (0x1001e4128); no 50-gold reward | `prr-tile@v1` (another site: `prr-tile@v1 url=URL`) | `rr3_prr_tile.py` v1 | not tested on an iPhone; emulator-tested on i00's own code (section 71); our tile picture: `tools/rr3_prr_tile_data.py` v4 writes it with `sprites.ios.atlas` (section 73.1), not served to iPhones yet |
| `rr3_ios_cc_trust.py` (v1.0, 2026-11-26) | one (`--ca BUNDLE`, required; `--host`, default `servers.example.org`; code `asm/rr3_ios_cc_trust.s`, 380 bytes + 196 bytes of data at 0x1002e8af4, in SetupSaleCheats (slot up to 0x1002e8e10); hook 0x10172ed40; **needs `debug-menu` `nosales`**): for our CC host, the server's last certificate must hash (SHA-256) to one of our CAs, becomes the only anchor, and SecTrustEvaluate decides; other hosts as before (section 73, #1015). Goes with `cc-local` `https` | `cc-trust=HOST,FP8,FP8` | `rr3_cleartext.py` v2 (APK network config) | not tested on an iPhone; emulator-tested on the new code |
| `rr3_ios_news_poll.py` (v1.0, 2026-12-09) | one (hook 0x1007bdb88 in MainMenuManager::Update -> `bl`; code `asm/rr3_ios_news_poll.s`, 128 bytes at 0x102341f00, slot up to 0x102342000; runtime byte 0x10332fb00, not written by the tool): each time the in-game browser closes (cc::WebBrowserManager+0xa9 back to 0), one 10748 at once (RequestNews 0x1005d2d18, force, +0xd4 = 0) and the once-per-session news popup latch cleared, so a room or invite popup shows without a restart (#1585) | `news-poll@v1` | `rr3_news_poll.py` v1 | not tested on an iPhone; emulator-tested on the new code; CC has no iOS `--news-poll-build` yet |
| `rr3_ios_asset_path.py` (v1.0, 2026-11-23) | one (code: `asm/rr3_ios_asset_path.s`, 44 bytes at 0x102b4eb60, slot up to 0x102b4ec00; 1 site 0x10013f380; no flags): the asset download folder (`Library/Caches`) gets a trailing `/` before SetAssetsDownloadPath, as Android's `.depot/`, so the 10449 update list is written where LoadAssetList looks (#401) | `asset-path@v1` | none (iOS only; Android's folder already ends in `/`) | not tested on an iPhone; emulator-tested on i00's own code (section 60) |
| `rr3_ios_champ_claim.py` (v1.0, 2026-11-25) | one (2 sites, no code: 0x100aaed70 and 0x100aaee90 `bl 0x100ab5e38` -> `mov w0, #0`): Seasons round reward tiers never read as claimed (tier state and next tier); the claim itself still refuses a second claim. Simon's Roundhub unlock for i14 (with his championships.bin edit); superseded by Android's served championships.bin (`tools/rr3_championships.py` v3 `open`); left out of new builds (Tom, 2026-11-25) | `champ-claim@v1` | none (twin calls 0x9ac10c, 0x9ac220; no Android tool) | in i14-beta; not tested by us (section 63) |
| `rr3_ios_omp_league.py` (v1.0, 2026-11-26) | one (`--version 1/2/3`, default 3; code: `asm/rr3_ios_omp_league.s`, 112 bytes at 0x102b52540, slot up to 0x102b525b0; 4 sites; no flags): OMP plays the server's league (10536 field 32) and one track rotation (v1), invites and matchmaking use it too (v2), an invite link forces a 10536 sync (v3) | `omp-league@v3` (`@v2`, `@v1`) | `rr3_omp_league.py` v3 | not tested on an iPhone; emulator-tested on i00's own code (section 64) |
| `rr3_ios_omp_leaguecard.py` (v1.2, 2026-12-09) | one (Android v6 and v7; code: `asm/rr3_ios_omp_leaguecard.s`, 1,472 bytes at 0x101ae2870 (A1, slot up to 0x101ae2ffc) + 752 bytes at 0x102b525b0 (A2, slot up to 0x102b52a00); 7 sites; no flags): EA's 2018 C / B / A league card with titles, tracks, counters, locks and taps; today's card without our layout; needs `omp-league`, our layout and atlas on the iPhone and CC's card data for iPhones (not sent yet). **v1.1: v7 (default) adds the ROOMS tab: 0x1001bca20 (tab-bar load) -> `load_tab`, 0x1001bd600 -> `rooms_tap`, `asm/rr3_ios_omp_leaguecard_rooms.s` 240 bytes + a 128-byte URL slot at 0x101ae2e30 (A1); the tab opens `--rooms-url` (default `https://site.example.org/rooms`) in the internal browser 0x10170a980; needs `PRR_OMPTopBar.gui` (data v10) on the iPhone, else today's two tabs; `--version 6` writes v6. v1.2 (#1584): v8 (default) = v7, the tab opens the site logged in: 0x101ae2e84 `bl open_rooms` -> `bl open_rooms_login` (0x101ae2fa0, 64 bytes, `asm/rr3_ios_omp_leaguecard_rooms_login.s`): prr-login@v5's `login_rooms`, else (WebBrowserManager +0xa9 still 0) v7's page; **needs `prr-login@v5`** (patch refuses without it); `--version 7` writes v7; Android v9 not ported (iPhones get data v10)** | `omp-leaguecard@v8` (`@v7`, `@v6`) | `rr3_omp_leaguecard.py` v8 | not tested on an iPhone; emulator-tested on i00's own code (sections 65, 73) |
| `rr3_ios_noinject.py` (2026-11-05) | `ipastore-fix` (default), `appdata`: drop the ipa.store libraries' load commands | `noinject=ipastore-fix` | none (iOS only) | not tested; **needed for sync, store, leaderboards and OMP** (the fix fakes the network) |
| `rr3_ios_omp.py` (v1.1) | `nosocial`, `host` (`--mp-host`, `--mp-port`), `stock` (= Android `stock` v2: OMP and WTT/TTC stock cars), `nolevel`; default `nosocial,host` | `omp=nosocial+host=HOST:PORT+stock+nolevel` | `rr3_omp.py` | OMP works (i03); `stock` not tested |

**Mod tools (`mods/`, someone else's mod re-made by us; [`mods/README.md`](mods/README.md)):**
`mods/rr3_ios_vip_always.py` v1.0 (`vip-always`, PhilouFox's; = Android
`tools/mods/rr3_vip_always.py` v1): the VIP offer after every paid car
purchase (0x10021dbec). PhilouFox's permission recorded in #931
(2026-12-09). `mods/rr3_ios_vp_listener.py` v1.0 (`vp-listener`, PhilouFox's;
= Android `tools/mods/rr3_vp_listener.py` v1): adding VP to a round skips
an empty listener instead of crashing (0x100ab5774); needed by `trim`
v14/v15. `mods/rr3_ios_gearbox.py` v1.0 (`gearbox@v2=switch+zones+mode`,
PhilouFox's; = Android `tools/mods/rr3_gearbox.py` v2, #955): a
Transmission switch in Settings › Display › HUD and shift zones for the
tilt methods (5 hooks; code 0x102b52ec0 and 0x102b50480; needs Android's
edited `DisplayMenu.gui`; section 67). `rr3_ios_build.py` lists the tools in `mods/` and warns when
trim v14/v15 lacks `vp-listener`.

**Asset tool (no patch): `rr3_ios_packs.py` v1.6** (2026-11-09). Compares
every iOS asset list with the Android lists, to see how much of what an
iPhone downloads can be served from Android's (PowerVR) packs:

```bash
python3 rr3_ios_packs.py coverage --ios RealRacing3_14.0.1_ipa.store.ipa --android ANDROID_LISTS --csv ios-coverage.csv
```

`ANDROID_LISTS`: the `.apk`, or the folder with the Android lists (on a
phone `Android/data/com.ea.games.r3_row/files/apk/res/`). Per iOS list:
entries, covered (same path and md5 in an Android list, so the bytes are
in that list's pack), other md5, missing, and the Android lists to take
them from. Reads lists only. Test: `tests/rr3_ios_packs_test.py`.

**v1.1 `build`** writes the iOS packs, `OUT/rr3/live/<iOS list>/<md5 of the
iOS list>.bin`, for every iOS list whose entries were all found:

```bash
D=(); for d in /srv/com.ea.games.r3_row_*/com.ea.games.r3_row/files/.depot; do D+=(--depot "$d"); done
python3 rr3_ios_packs.py build --ios ios-res.zip "${D[@]}" --packs server_assets --out ios_packs --dry-run --csv ios-missing.csv
```

Sources, in order: unpacked files (`--depot`), `.ios.atlas` converted from
`.android.atlas` (`texture_formats` attribute), devel's Android packs
(`--packs`: every pack walked by its own entry headers and every body
indexed by its md5; v1.2, since devel's packs carry `0xDEADBEEF` instead
of the path hash, so v1.1 found nothing in them; Android atlas bodies are
also indexed by the md5 of their iOS conversion), the IPA's own copies (`--ipa`). A body is the file as is or
`FMASZ1` + zlib level 6 and must match the iOS list md5. Incomplete lists
aren't written. `--dry-run` reports only.

**v1.3 `pick`** takes from a full iOS asset set (an iOS dev's zip or
folder, any layout, e.g. `<uuid>/Library/Caches/...`) only the files the
packs still miss, so only those go to devel's box (#400). Runs anywhere
with Python 3 (Windows too):

```bash
python3 rr3_ios_packs.py pick --need ios-missing-assets.csv --from DEV_ASSETS.zip --out ios-extra.zip --csv still-missing.csv
```

`--need`: path, md5, download_size, unpacked_size (from the build's
missing entries). A file is taken only when it (or FMASZ1 + zlib 6 of it)
has the list md5; the report counts taken, other version and not found
per GUI size. `ios-extra.zip` holds unpacked files at the list paths:
unzip it on the box and add the folder as one more `--depot`.
`still-missing.csv` is the next `--need`.

**v1.4 `build --fill`** writes missing entries under the given folders as
zeros of their download size, so lists whose only gaps are GUI sizes an
iPhone never reads still get a pack (#400):

```bash
python3 rr3_ios_packs.py build ... --fill gui_assets/480x320,gui_assets/960x640 --filled-csv ios-filled.csv
```

The game fetches only the byte ranges of the entries it keeps, and an
iPhone keeps only 2048x1536 (an ipa.store iPhone's install record:
2,758 files at 2048x1536, 4 at 960x640), so the zeros are never read; if a
device does ask for one, that file fails its md5 check. `ios-filled.csv`
lists the filled entries: those packs must be rebuilt if the real files
turn up. Untested in game.

**v1.5 `--fill-guard`**: fill an entry only if the same file is listed under
each guard folder. iPhones SE, 8, XR and 11 keep 960x640 and fall back to
480x320 where a file has no 960x640 version (`ios/analysis/ios-binary.md`),
so on iOS use:

```bash
python3 rr3_ios_packs.py build ... --fill gui_assets/480x320 --fill-guard gui_assets/960x640 --filled-csv ios-filled.csv
```

Never fill 960x640: those phones keep it. Entries left unfilled by the
guard are reported (and their lists not written).

**v1.6 `cache`** (#544) writes the game's list of downloaded files,
`asset_list_base.txtCache.txt`, for exactly the files in a folder that
will be the phone's `<app container>/Library/Caches` (files unpacked at
their list paths). The game trusts that list, not the disk: a list whose
files are all named counts as downloaded, so the start-up check doesn't
ask for it (`analysis/asset-download.md` §14).

```bash
python3 rr3_ios_packs.py cache --ios ios-res.zip --files Caches --out Caches/asset_list_base.txtCache.txt --csv not-named.csv
```

Each file is named only if it (or `FMASZ1` + zlib 6 of it) has the iOS
list's md5; `--size-only` checks sizes only (faster, weaker). Format
(Android lib, `SaveCacheList` 0x1cd64b4, seen): u32 `0xa4f6f39d`, u32 4,
the client-number line, then `path<TAB>md5` sorted by path. The client
number comes from `--client`, `--like` (a cache from a working iPhone:
best), or the iOS lists' own header. A wrong number makes the game purge
the list at start. **Never put the file on a phone without the files it
names:** the game would skip downloading them (missing cars, tracks, art,
or a crash). Not tested on an iPhone.

**Symbol names: `rr3_ios_symbols.py` v1.0** (2026-11-06) rebuilds the
names left in the executable's export trie (its old nodes are still there,
unreachable from the root) and writes
`../tables/ios-symbols.csv`: 30,353 rows of
address, symbol (`?` = the lost first characters: `?ZN…` is `__ZN…`,
`?BJC_…` is `_OBJC_…`) and the demangled C++ name (6,246). Names are leads,
not proof: confirm a function by its code before patching it. The table is
large and excluded from searches (`ios/.rgignore`): grep it by its path,
e.g. `grep -i packdata ios/tables/ios-symbols.csv`. Rebuild:

```bash
python3 rr3_ios_symbols.py RealRacing3
```

Shared code: `rr3_ios_common.py` (loading, byte checks, the `check` /
`patch` commands, `contents()`). Each tool: `check EXE`,
`patch IN OUT [--parts ...] [--restore]` plus its own options; it refuses
bytes it doesn't recognise. Versions: each tool is v1.0 except
`rr3_ios_cc_local.py`, `rr3_ios_username.py` and `rr3_ios_debug_menu.py`
v1.1; the revisions
inside them are `tt-laps` `best@v2` (`check` still names `best@v1`),
`cc-local` `sync@v2` (`/time` moved too) and `username@v2` (the Settings
button shown); `check` still knows each v1, as in i01..i03.

The caves are in the zero gap of the r-x `__TEXT` segment after
`__objc_stubs` (0x1023416c0..0x102342000): `tt-laps` best 0x102341700
(168 bytes), `username` 0x102341800 (748 bytes) and its v2 button code
0x102341b00 (28 bytes), `debug-menu` `settings` 0x102341b40 (420 bytes,
up to 0x102341ce4), `omp` `stock` 0x102341d00 (144 bytes), `wtt@v1`
0x102341da0 (124 bytes, up to 0x102341e1c), `debug-menu` `modes`
0x102341e20 (20 bytes, up to 0x102341e34), `wtt@v2` 0x102341e34 (144
bytes, up to 0x102341ec4; 0x102341ec4..0x102342000 free). A file has at
most one of the two `wtt` caves; the other stays zero. More space in `__TEXT`
(16 KB at 0x102b50010 and others; `debug-menu` `trim` 0x102b51400, 348 bytes): `ios/docs/details/ios-patch-details.md`
"More code-cave space". They don't overlap (the `username` and `debug-menu`
tests check it). iOS sites aren't in `tables/lib-patch-sites.csv`
(Android only).

**i07 ports (2026-11-10, b55's features):** `debug-menu` `settings@v5`
(PRR|Offline and PRR|Pin date, 684 bytes at 0x102b51600; v5 puts v4's 420
bytes at 0x102341b40 back to zero) and `trim@v7` (388 bytes at
0x102b51400); `prr-login@v3` (Settings > Facebook Logout becomes the PRR
website button; refuses a file with `no-gplay` `fblogout`, restore that
first); `community@v2` (0x102b52200); `selector-p2p@v2` (0x102b52a00);
`browser-rr3@v1` (0x102b52e00; iOS uses the same CloudCell C++ link check
as Android); `offline` (0x102b53200, needs `settings@v5`; Android's H5,
the MAC getter that stops the attest dex, has no iOS twin and is left out).
Every byte: `ios/docs/details/ios-patch-details.md` sections 25 (prr-login
v3), 31..36. Free cave space left: 0x102b51c00..0x102b52200 (the unused
trim v7 slot). 0x102b53300..0x102b539a0 is `lts-filter`'s (1,688 bytes
used by v1, 240 by v2), 0x102b539a0..0x102b54000 `graphics`' (1,224 used); `offline`'s slot
now ends at 0x102b53300.

**b56 ports (2026-11-13, #544 home issue for iOS):** `debug-menu` v1.7
(`menu@v2` gate 0x102b51c00..0x102b51c9c, `nophysfix`, `nowin`,
`trim@v10`/`@v11` with its list at 0x102b4ec00..0x102b4ef07 after
`__eh_frame`), `mtx` v1.1 (`store@v2`), `no-gplay` v1.1 (`keep`,
`fblogin`), `selector-p2p` v1.1 (`@v3`, 320 bytes at 0x102b52a00),
`graphics` v1.1 (accepts `trim@v11`), and three new tools: `lb-tab`,
`vinyl-limit`, `wtt-winner-popup` (no code). Every byte:
`ios/docs/details/ios-patch-details.md` sections 41..47. Free cave space
left (as of the b56 ports; since 2026-11-15 see below): 0x102b51c9c..0x102b52200, 0x102b4ef08..0x102b50000. Not in i11 or
any earlier build; nothing tested on an iPhone.

## Repoint: your own servers (`rr3_ios_repoint.py`)

`rr3_ios_repoint.py` (v1.0, 2026-12-02, #1366) points a PRR iOS
executable at your own servers in one step, the iOS twin of
`tools/rr3_repoint.py` v1.1: `patch EXE OUT` with `--cc-host`, `--cc-port`
(62002), `--ca`, `--cdn-host`, `--fallback-host`, `--mp-host`,
`--mp-port` (62000), `--site-url`, `--update-url`, `--rooms-url`;
`check EXE`; `--parts` from `cc,https,trust,cdn,fallback,mp,update,tile,
community,login,rooms`. No hosts of its own; it runs the tools above in
process and writes nothing on any error; it doesn't sign. Guide:
`docs/repoint.md` (iOS); test: `tests/rr3_ios_repoint_test.py`.

## A full build (i07)

Each tool reads and writes the same file in turn:

```bash
cd ios/tools && cp RealRacing3 RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_tt_laps.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --laps best
```

```bash
python3 rr3_ios_mtx.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_drive_cost.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_debug_menu.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --parts menu,race,settings,nosales,noskillcalc,modes,trim
```

(`trim`, the limited menu: i06 has it; i01..i05 left it out.)

```bash
python3 rr3_ios_cc_local.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --parts sync,cdn,fallback --host servers.example.org --port 62002 --cdn-host cdn-assets-01.example.org --fallback-host cdn-assets-01.example.org
```

```bash
python3 rr3_ios_login_popup.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_username.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_omp.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --parts nosocial,host,stock,nolevel --mp-host servers.example.org --mp-port 62000
```

```bash
python3 rr3_ios_noinject.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_discount_popup.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_race_laps.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_friends_mail.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_selector_times.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_selector_p2p.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_prr_secret.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_prr_login.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_community.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_prr_social.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_wtt.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_comp_ghost.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_skip_tutorial.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_browser_links.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_offline.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_lts_filter.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

(i09 on. Since v1.1 this writes `lts-filter@v2`; to rebuild i09..i14 give
`--version 1`.)

With the b56 ports (debug-menu v1.7 and the rest, 2026-11-13; in no build
yet), the `debug_menu` step also takes `nophysfix,nowin`, then:

```bash
python3 rr3_ios_no_gplay.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_lb_tab.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_vinyl_limit.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_wtt_winner_popup.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

With the b57 ports (2026-11-15; in no build yet):

```bash
python3 rr3_ios_clear_time.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_omp_contact.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

(v1.1 writes `omp-contact@v2`; for i13 give `--version 1`.)

With debug-menu v1.9 (2026-11-19; in no build yet) the `debug_menu` step
also takes `noplayerai`.

With debug-menu v1.11's `trim` v14/v15 (Add VP; 2026-11-19, in no build
yet; with `graphics` give `--trim-version 15`), also:

```bash
python3 mods/rr3_ios_vp_listener.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

With the ports of the tools added since b57 (2026-11-19; in no build yet):

```bash
python3 rr3_ios_omp_classpos.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_update_link.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_rrtv_link.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

### for i15

`rrtv-link` v1.1 writes `rrtv-link@v2` by default (the step above;
`--version 1` for v1). The cloud-sync port (2026-11-26, #1097; in no
build yet):

```bash
python3 rr3_ios_cloud_sync.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

With `asset-path` (2026-11-23, #401; in no build yet):

```bash
python3 rr3_ios_asset_path.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

**For i15** (2026-11-26; in no build yet): the multiplayer league ports,
`omp-league` (v3, the default) and the league card (`omp-leaguecard@v7`,
the default since v1.1: v6 and the ROOMS tab; `--version 6` for v6;
`--rooms-url URL` for another page; works with `omp-league`):

```bash
python3 rr3_ios_omp_league.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

```bash
python3 rr3_ios_omp_leaguecard.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

**Soundtrack and gearbox ports, for i15** (2026-11-26, #957, #955; in no
build yet): the `debug_menu` step takes `--settings-version 12` (with
`graphics`; 11 without) for PRR › Old soundtrack, then:

```bash
python3 mods/rr3_ios_gearbox.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

The soundtrack needs the 2013 songs and `LoadingScreen_EA.mp3` in the
asset update served to iPhones; the gearbox needs Android's edited
`DisplayMenu.gui` (`tools/mods/rr3_gearbox.py gui`) there too.

**Reset Events and the PRR tile, for i15** (2026-11-26, #1139, #1141; in
no build yet): `debug_menu` v1.13's `trim` default is v16 (Reset Events);
with `graphics` give `--trim-version 17` (with `--settings-version 12`).
Then:

```bash
python3 rr3_ios_prr_tile.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

The tile's P:R picture needs the `common/maintainance` sheets (with a
`sprites.ios.atlas`) in the asset update served to iPhones
(ios-patch-details sections 71, 73.1): `tools/rr3_prr_tile_data.py` v4
writes all six files. The ROOMS tab needs data v10's
`gui/processed/online_multiplayer/PRR_OMPTopBar.gui` there too (section 73).

**The iPhones' asset folder** with all of these (songs, gearbox menu,
tile, card data v10 and tab bar, iOS atlas indexes) is built from
Android's by `tools/rr3_ios_asset_set.py`
([docs/ios-asset-set.md](../../docs/ios-asset-set.md)); CC serves it with
`--asset-update-ios DIR`.

**CHECK FOR UPDATES, for i15** (2026-11-26, #743; in no build yet):
`no_gplay` v1.2's default adds `update`, which needs `update-link@v1`
already in the file. Run the `no_gplay` step (with the b56 ports above)
with `--parts keep,fblogin`, then, after the `update_link` step:

```bash
python3 rr3_ios_no_gplay.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha
```

(or move the whole `no_gplay` step after `update_link`). A tap opens
update-link's URL (`--url` there; default `https://site.example.org/ios/`).

**https to CC, for i15** (2026-11-26, #1015; in no build yet):
`rr3_ios_cc_local.py` v1.2 part `https` (every port but 80 uses https,
the same as Android b62) and `rr3_ios_cc_trust.py` v1.0 (our CAs, and
only them, for our CC host). **Always both:** iOS doesn't trust our CA,
so `https` without `cc-trust` breaks every sync (`rr3_ios_build.py` warns).
`cc-trust` needs `debug_menu` `nosales` (its cave is SetupSaleCheats) and
our real CA bundle (`tools/rr3_ca.py bundle`; not made yet). The
`cc_local` step takes `--parts sync,cdn,fallback,https`, then:

```bash
python3 rr3_ios_cc_trust.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --ca keep_arcore.xml
```

**Every LTS as on Android, for i15** (2026-11-26, #544; in no build yet):
`lts_filter` v1.1 writes `lts-filter@v2` by default (the same
`rr3_ios_lts_filter.py` step as from i09; `--version 1` for Simon's v1).
Every LTS opens except 7 old series with no iOS list
(ios-patch-details section 76). **Only once devel's upload of the 1,179
iOS packs is live**: without it the iPhone asks for lists that were never
hosted and the start-up download stalls again (#544). It also needs
Android's `events.dat` through the asset update (`asset-path`). No IPA
change.



```bash
python3 rr3_ios_build_tag.py patch RealRacing3-iNN-alpha RealRacing3-iNN-alpha --tag "PRR iNN-alpha"
```

Then record it (the `patches` column is read from the file):

```bash
python3 rr3_ios_build.py add RealRacing3-iNN-alpha --name alpha --base i00
```

**Simon's i11 of 2026-11-15** (md5 `c6a51dc7917f417592bced503b95fdfc`,
startup toast, no AppData): the i11 sequence with `--menu-version 1
--settings-version 6 --trim-version 9`, `mtx --version 1`, `selector_p2p
--version 2`, `prr_login --login-version 3`, `noinject --parts
ipastore-fix,appdata`, `graphics` (v2, the default) and `--tag "PRR
i11-beta"`. The v1.8 tools rebuild it byte for byte (section 48). For i11-beta
and i12-beta give `graphics --graphics-version 1` (i12: `--trim-version 11`).

**i13 (2026-11-15):** from Simon's re-issued i11 (`c6a51dc7…`, toast, no
AppData): `debug_menu` with `--parts menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin
--settings-version 6 --trim-version 13`, then `mtx`, `no_gplay`,
`selector_p2p`, `lb_tab`, `vinyl_limit`, `wtt_winner_popup`, `prr_login`,
`selector_times`, `omp_contact` (`--version 1` since v1.1), `clear_time`
and `graphics` with their defaults, and `--tag "PRR i13-beta"`: md5
`485167114ff2838b900cd70ae9f2c421`. Every tool's `--restore` on it gives i00.

**i14 (Simon, 2026-11-22; recipe checked 2026-11-25):** from i13
(`48516711…`): `wtt` (v1.1, `wtt@v2`, the default), `champ_claim` and
`--tag "PRR i14-beta"`: md5 `dfea12461357ff40daca22ff88094b88`, 135
bytes changed (wtt 126, champ-claim 8, the tag 1). `champ_claim` is
for i14 only: new builds leave it out, and Simon's IPA
`championships.bin.nct` too (Tom, 2026-11-25; Android's served file,
`tools/rr3_championships.py` v3 `open`, with `asset-path` instead). No `asset-path`: i14
does not load our asset update (#401). Every tool's `--restore` on it
gives i00. Its `championships.bin.nct` (every Seasons 1-5 round reopened)
is in the IPA, not in the executable (ios-patch-details section 62).

**i15 (2026-11-26):** from i13 (`48516711…`): first `--restore` of
`debug_menu` (all its parts, `--trim-version 13`), `omp_contact`,
`no_gplay`, `build_tag` and `lts_filter`; then `debug_menu` with
`--parts menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin,noplayerai
--settings-version 12 --trim-version 17`, `mods/rr3_ios_vp_listener.py`,
`omp_contact` (v2), `wtt --version 1` (all four moved, as Android),
`lts_filter` (`@v2`), `omp_classpos`, `update_link`, `rrtv_link` (`@v2`),
`cloud_sync`, `asset_path`, `omp_league`, `omp_leaguecard` (`@v7`),
`mods/rr3_ios_gearbox.py`, `prr_tile`, `no_gplay` (`keep,fblogin,update`,
after `update_link`) and `--tag "PRR i15-beta"`: md5
`8c9efc3c1314ef718b0bb31d0636c1bd`, 7,821 bytes differ from i13. Every
tool's `--restore` gives i00. Left out: `https` + `cc-trust` (no real CA
bundle yet), `vip-always` (permission not recorded, #931), `champ_claim`.
Not to be handed out before devel's upload of the iOS LTS packs and the
CC v6.66 deploy (`tables/builds.csv` notes).

**WTT is back from the next iOS build** (Tom, 2026-11-19). The
`rr3_ios_wtt.py` step was left out from i08 to i13: with it, iPhones
stalled downloading LTS art they don't have (#544). Simon's
`rr3_ios_lts_filter.py` (in every build from i09) now skips the series
without iOS art, so the next build runs the `wtt` step again, with the
default dates (2026-11-17, as Android b58). WTT, LTS, TTC and Seasons
rounds then come back on iPhones as on Android. Checked on i13: 111
bytes, no byte shared with another tool, `--restore` gives i13 back.
(That was `wtt@v1`. Simon's iPhone still showed a 274 MB download screen
with LTS and Seasons moved and a 74 MB one with TTC moved, so i14 has
`wtt@v2`, WTT only, the default since v1.1; `--version 1` writes v1.)

**Settings v7/v8 (debug-menu v1.10, 2026-11-19; in no build yet):** a
build with `graphics` gives the `debug_menu` step `--settings-version 8`
instead of 6 (the default, 7, is for builds without `graphics`).

**Cave map after __eh_frame (2026-11-15):** 0x102b4ec00..0x102b4f30d
Simon's toast (`graphics@v2`); 0x102b4f400..0x102b4f707 `trim@v12`/`@v13`'s
list; 0x102b4f800..0x102b4fc00 and 0x102b4fc00..0x102b50000 given to the
b57 ports (clear-time, omp-contact); flags 0x10332f720..0x10332f740 the toast,
0x10332f740..0x10332f7a0 the b57 ports. Since 2026-11-19: 0x102b51d00..0x102b52000
`omp-classpos` (252 bytes used), 0x102b52000..0x102b52100 update-link,
0x102b52100..0x102b52200 rrtv-link; flags 0x10332f7a0..0x10332f800 for
omp-contact, classpos and the links (none used yet). Since 2026-11-23:
0x102b4eb60..0x102b4ec00 `asset-path` (44 bytes used; between
`__eh_frame`, which ends 0x102b4eb54, and Simon's toast). Since
2026-11-25: 0x102341e34..0x102341ec4 `wtt@v2` (in the gap after
`__objc_stubs`, after `debug-menu` `modes`; `wtt@v1`'s 0x102341da0 is then zero). Since
2026-11-26: 0x102b52540..0x102b52a00 (the unused tail of `community`'s old
slot, whose end is now 0x102b52540) `omp-league` 0x102b52540..0x102b525b0
and `omp-leaguecard` 0x102b525b0..0x102b528a0 (0x102b528a0..0x102b52a00
free); 0x101ae2870..0x101ae3000 (padding in `__text`) `omp-leaguecard`
0x101ae2870..0x101ae2e30 (v6) and 0x101ae2e30..0x101ae2fa0 (v7's ROOMS
code and URL slot), 0x101ae2fa0..0x101ae2ffc free, its last word left zero. Flags
0x10332f7c0..0x10332f7d0 were offered for these ports and are not used.
Since 2026-11-26 (iOS coordinator): 0x102b518b0..0x102b51c00 `debug-menu`
settings v9..v12's soundtrack code (344 bytes used); 0x102b4fc80..0x102b50000
its old song paths (740 used; `omp-contact`'s slot now ends 0x102b4fc80);
0x102b50980..0x102b50c00 its new song paths (v11/v12, 480 used;
`prr-secret`'s area now ends 0x102b50980, its code at 0x102b50974);
0x102b52ec0..0x102b53200 `gearbox` (688 used; `browser-links`' slot now ends
0x102b52ec0) and 0x102b50480..0x102b50800 `gearbox` (420 used; after
`selector-times`' EXT block, which ends 0x102b50460; 0x102b50460..0x102b50480
stays zero). No new flag bytes.
Since 2026-11-26 (rrtv-link v2, cloud-sync): 0x102b52100..0x102b521c4 `rrtv-link@v2` (196 of its slot's
256 bytes); 0x101bec80c..0x101bec8bc `cloud-sync` `pause` (176 bytes of
its slot 0x101bec80c..0x101bec940, padding before the Keccak round
constants); 0x101a383a0..0x101a38400 (96 bytes, before the byte-shuffle
masks) stays free. No flags: 0x10332f7d0..0x10332f7e0 is not zero in i00.
Since 2026-11-26 (Reset Events, PRR tile): `debug-menu` `trim@v16`/`@v17`
uses 0x102b51400..0x102b51528 of trim's slot (v14: ..0x102b51504;
0x102b51528..0x102b51600 free); `prr-tile` writes in place in its own
function (0x100b4b00c..0x100b4b04c, the dead reward block), no cave.
0x102b528a0..0x102b52a00 stays free. No flags.
Since 2026-11-26 (CHECK FOR UPDATES): 0x102b50630..0x102b50720 `no-gplay`
`update` (240 bytes of its slot 0x102b50630..0x102b50800, after
`gearbox`'s 0x102b50480..0x102b50624; 0x102b50624..0x102b50630 stays zero;
0x102b50720..0x102b50800 free). No flags.
Since 2026-12-02 (#1366, URL options for `rr3_ios_repoint.py`): another
`community --site-url` goes in 0x102b52510..0x102b52540 (the tail of
`community`'s slot, after v2's code) and another `prr-login --url-base`'s
format in 0x102b50f04..0x102b51000 (the tail of `prr-login`'s slot, after
v3's code); both stay zero with the default URL. No flags.
Since 2026-12-09 (news-poll, #1585): 0x102341f00..0x102341f80 `news-poll`
(128 bytes of its slot 0x102341f00..0x102342000, in the gap after
`__objc_stubs`; 0x102341ec4..0x102341f00 stays free). Runtime byte
0x10332fb00 (zero-filled tail of `__DATA`; not written by the tool).

**Rebuilding i01..i11 with the v1.7 tools:** the defaults changed, so give
the older revisions: `debug_menu` `--menu-version 1` (and the `trim`
version below; no `nophysfix,nowin`), `mtx` `--version 1`, `selector_p2p`
`--version 2` (i07 on; `1` for i05, i06), and skip the four steps above.

**i09, i10 (2026-11-12):** this sequence **without the `rr3_ios_wtt.py`
step**, with `--tag "PRR i09-alpha"`, gives i09, md5
`28bd72f38225787f17e93f5b453edfc7` (Simon's hand-made build, rebuilt byte
for byte: `debug-menu` `trim` v8 and `rr3_ios_lts_filter.py` are his
edits). With `rr3_ios_noinject.py ... --parts ipastore-fix,appdata` and
`--tag "PRR i10-alpha"` it gives i10, md5
`e2beb7a757cf536573ce41fbd170f443`. Every tool's `--restore` on i10 gives
i00. For i07 and i08 below, add `--trim-version 7` to the `debug_menu` step
and leave out the `lts_filter` step.

**i11 (2026-11-13):** as i09, with the `debug_menu` step given
`--settings-version 6 --trim-version 9`, then after `lts_filter`:
`python3 rr3_ios_graphics.py patch F F`, and `--tag "PRR i11-beta"`: md5
`59daec6b3bc3121adf1a3e080bfa95df` (Simon's build with its tag fixed from
`PRR i11 beta`; AppData.dylib is loaded again, `noinject` default part
only). Every tool's `--restore` on it gives i00.

**i12 (2026-11-13):** i11 plus the b56 ports, from i11-beta itself:
`debug_menu` with `--parts menu,race,settings,nosales,noskillcalc,modes,trim,nophysfix,nowin
--settings-version 6 --trim-version 11`, then `mtx`, `no_gplay`,
`selector_p2p`, `lb_tab`, `vinyl_limit`, `wtt_winner_popup` and
`prr_login` (v4) with their defaults, and `--tag "PRR i12-beta"`: md5
`9450d1b44f239ea28349d147db3d50e0`. Every tool's `--restore` on it gives
i00.

With the i07 tools and `--tag "PRR i07-stable"` this sequence gives i07,
md5 `32ecab9e8bc26c10784eb4472508b713` (2026-11-10; 24 tools, 6,549 bytes,
no byte changed by two tools; every tool's `--restore` gives i00 back).
No `no-gplay` step since i07 (see its row). **i08** (`--tag "PRR i08-alpha"`)
is this sequence without the `rr3_ios_wtt.py` step (LTS disabled on iOS for
now, #544, `../docs/ios-patch.md`): md5 `4c73918f778754fa80f12afd5c71974e`
(23 tools, 6,438 bytes, no overlaps, `--restore` gives i00). i06 was the same sequence
with the i06 tools (`settings`/`trim` v4/v6, `prr-login` v1), the
`no-gplay` step, without `community`, `selector-p2p`, `browser-links` and
`offline`, and `--tag "PRR i06-alpha"`: it gave
md5 `b6de6581c0e341addba758abbcc1b258` (2026-11-08; 21 tools, no byte
changed by two tools). Without `trim` and the `skip_tutorial` step, with
`--tag "PRR i05-alpha"`, it still gives i05, md5
`91cdd6d1caa70dc88c7676a199389c53` (2026-11-06; checked again 2026-11-08). i04
(`88176a30…`) was the sequence up to `rr3_ios_build_tag.py` without the
steps added since, with `sync@v2`, `username@v2`, `settings` and
`--tag "PRR i04-alpha"`. With the v1.0 tools, without the
`omp` step and with `--tag "PRR i01-alpha"` it gave
md5 `898f6f62ebe3c8d66a1f7713cb02aa96` (i01 with `best@v2`; i01 itself, with
`best@v1`, is `630b702d…`); `omp` on top of that gives `fb44c838…`.

## rr3_ios_build.py

The iOS twin of `tools/rr3_build.py`: `id`, `list`, `patches`, `add` for
[`../tables/builds.csv`](../tables/builds.csv). It asks every tool above
(`TOOLS`) for its `contents()`, e.g. `tt-laps=best@v2; store; free-drives;
debug-menu=menu+race; cc-local=sync@v2=…+cdn=…+fallback=…; no-login-popup;
username; build-tag=PRR i01-alpha`. Works on an executable or an `.ipa`.
Guide: `docs/builds.md` "iOS builds".

## Tests

One per tool, on a synthetic file (no game binary needed), run before every
PR that changes the tool:

```bash
for t in ios/tools/tests/rr3_ios_*_test.py; do python3 "$t"; done
```

Shared helpers: `tests/ios_test_util.py` (patch every part, re-patch,
`--restore` gives the original bytes back, unknown bytes are refused).
`tests/rr3_ios_debug_menu_settings_test.py` runs the `settings` code in an
arm64 emulator (needs `python3 -m pip install unicorn`), as does
`tests/rr3_ios_omp_stock_test.py` for `omp` `stock`,
`tests/rr3_ios_wtt_test.py` (its emulator part, both revisions),
`tests/rr3_ios_champ_claim_test.py`,
`tests/rr3_ios_rrtv_link_test.py` (both revisions), `tests/rr3_ios_cloud_sync_test.py`
(the app delegate's pause and QueueUpload's interval check),
`tests/rr3_ios_selector_times_test.py`,
`tests/rr3_ios_username_v3_test.py` and
`tests/rr3_ios_asset_path_test.py` (the game's own folder setter,
normaliser and list lookup), `tests/rr3_ios_omp_league_test.py`,
`tests/rr3_ios_omp_leaguecard_test.py` (v6 and v7: the tab-bar load in i00's
constructor, the ROOMS tap to the internal browser, an i15-shaped overlap check),
`tests/rr3_ios_debug_menu_music_test.py` (settings v9..v12 on i00's song and
race-music code), `tests/rr3_ios_debug_menu_test.py` (trim v16's Set Progress
callbacks and labels on i00's code), `tests/rr3_ios_prr_tile_test.py` (the NFS
tile's layout hook and tap handler, also with another `--url`) and `tests/rr3_ios_gearbox_test.py` (i00's input update,
touch hook, Display setup and handler).

## Research helpers (`research/`)

Small scripts the iOS port research used (2026-11-05..08), kept so later
sessions don't rewrite them: `rr3dis.py` (disassemble vmaddr ranges),
`xref.py` (code and data references to strings), `macho_info.py` (dylibs,
imports with stub addresses, strings by section, entitlements) and
`PORT-BRIEF.md` (the brief given to port-research agents, with the proven
iOS anchors). They need `capstone`; they read the i00 executable, which is
not in the repo (`Payload/RealRacing3.app/RealRacing3` of the decrypted
ipa.store IPA, md5 07616e0d…; or rebuild it from any iNN with every tool's
`--restore`, above).
