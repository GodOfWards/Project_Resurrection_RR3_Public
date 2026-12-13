# Third-party assets: what the server sees, what it can block (research, 2026-11-18)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Players install other people's mods and data packs over our builds. This
note records what our servers can see of a phone's local game files today,
and what each way of blocking or taking them in can and can't do. Spec and
decisions: #931. From docs, `tools/rr3_cc_server.py` (v6.32) and
earlier research only. No disassembly and nothing tested in game.

## Short answer

- **The phone never reports the md5, size or version of its data
  files.** The update check (subsync 10449) sends `u32 0` and nothing else
  ([asset-download.md](asset-download.md) §3). The sync header holds only
  the asset cache version (`7469`) and a checksum of the request itself
  ([details/cloudcell-sync-format.md](../docs/details/cloudcell-sync-format.md)).
- **The game doesn't check its own files either.** It trusts its cache
  list (`files/.depot/asset_list_base.txtCache.txt`), not the disk
  ([asset-download.md](asset-download.md) §4). A file replaced by hand in
  `.depot/` stays until a list names that path with **another md5**.
  The cache list is a plain text file, so a mod can edit it too.
- **Attestation covers the APK, not the data.** `attest-dex` proves the
  APK's signing key and binds it to the phone
  (key-attestation.md). `Android/data/`
  files are outside the APK, so a modded data set passes attestation.
- **What the server does see is indirect:**

  | Signal | Where | Catches |
  |---|---|---|
  | Build tag in the User-Agent | every request; `--build-allowlist`, hold rule t7 | modded **libs** that drop or change the tag. Not data files. PhilouFox's lib keeps our `PRR b55-stable` tag ([philoufox-lib.md](philoufox-lib.md)) |
  | Car stats in each Time Trial result (10451) | hold rule t8, CC v6.14/v6.21 (#771) | modded car **performance** in results (stats better than 5+ trusted members' at the same car and PR) |
  | Event id in each result and ghost | `--events tables/event-index.csv` | results for events that aren't EA's would be dropped (`not in --events`), e.g. Mana's new series (#776). **Not on the box's start line** (server-box.md, 2026-11-18), so today any event id is stored |
  | Car id in each result | `--cars` (default `data/car-index.csv`) | car ids that aren't in our index. A mod that changes an existing car keeps its id |
  | Ghost top speed | t9 (log only) | speed cheats, whatever the source |
  | OMP car group | MP | nothing reported: a phone whose `onlinemp.dat` lacks the week's group **crashes** on the OMP card ([multiplayer.md](../docs/multiplayer.md), #383) |

  Not seen at all: prices, upgrade costs, quest skip costs, round dates
  (PhilouFox's economy and `championships.bin` changes), music, liveries,
  UI, text.

## Known cases

| Case | Files | What happened | Signal today |
|---|---|---|---|
| Player whose mod replaced `events.dat` (support, 2026-11-11) | `data/events.dat.nct` | WTT, LTS and Seasons dates wrong. The brief says EA's file came back; the docs only say "the mod replaced `events.dat`" (helpers-guide.md §7). **Not checked which.** A player's "Download All" or "Check for Asset Updates" may also bring an EA file back ([known-issues-players.md](../docs/known-issues-players.md), not confirmed) | none. Fix by hand: our file, md5 `8fab40b6…` |
| Mana, GTE Masters (#776) | `events.dat` (our tester file + 4 inserts) + his own text files | new series id 10000, 84 events | none on the box (`--events` is off); Tom: not served |
| PhilouFox (#797, `philoufox-lib.md`) | lib (b55-stable + 7 changes), 536 car files, `jobs.bin`, `championships.bin`, `achievements.bin`, `events.dat`, `.depot/economy.bin`, `.depot/crew.bin` | halved gold/M$ prices and M$ upgrade costs, free quest skips, all rounds open, slipstream everywhere, every song per race | build tag still ours; nothing else. **Taken in** the way #931 proposes: prices, quest skips, the upgrade divisor, open rounds and 51 sale dates re-made with our tools (PR #809, not deployed); his files not served. Permission: his Discord post of 2026-11-14 ("Feel free to share my complet.zip or combine with the PR server"), relayed by Tom |
| Other projects (e.g. "RETR0") | unknown | their asset files not looked at. RETR0's server and docs ([Tankonline/RETR0-Server](https://github.com/Tankonline/RETR0-Server)) were compared with ours in #1104 (2026-11-25); its server builds asset packs from each player's own data and ships no game files | — |

## What the asset update can and can't do

From [asset-download.md](asset-download.md) §3–§4, §11, §13 and
[cloudcell-test-server.md](../docs/cloudcell-test-server.md) ("Asset
updates", "Tester set"):

- **Replace a file:** yes, for any path in a list, including startup-list
  files (`LoadingScreen_Init.gui`, fonts; §13). The phone downloads a
  path when the update list's md5 for it differs from its **cache**. If a
  mod changed the file on disk but not the cache, serving the same md5
  again does nothing.
- **Force a re-download of a file the phone thinks it has:** serve the
  same content under another md5. CC stores every body as `FMASZ1` +
  zlib, and the list md5 is the md5 of that stored body, so the same file
  stored another way (plain, or another zlib level) gets a new md5 and
  every phone downloads it again. Not tested.
- **Per member:** yes. The tester set (`--asset-test`, `--asset-testers`)
  already gives listed members another list. A "repair" set for named
  members is the same mechanism.
- **Sticky once served:** a path the update list has marked overridden
  is skipped by other lists (§11). So our file shouldn't lose to EA's
  base list. What a mod's file does is unknown: it doesn't go through a
  list.
- **Verify:** no. Nothing comes back from the phone (above).
- **`.depot/economy.bin`, `crew.bin`:** files at the `.depot/` root are
  untested (asset-downloads session, 2026-11-18; #797 Q5). Served files
  do land in `.depot/<path>` and win over `apk/res/` (§13).
- **iPhones:** the same set as Android since 2026-11-16
  (`--asset-update-ios` without a folder, server-box.md);
  an iPhone finishing that download is unconfirmed (#401), and the iOS
  asset code isn't analysed. Everything here is Android-only until tested
  on an iPhone.

## Ways to block, and what a modder can do about each

| Way | Needs | Catches | A modder gets around it by |
|---|---|---|---|
| Server rules on results (t8, `--events`, `--cars`, t9) | `--events` on the box (deploy only) | modded cars and events **in leaderboards and WTT** | staying under t8's tolerance, or modding only what isn't sent (prices) |
| Re-serve our files to everyone (new md5) | CC: a store-mode switch; one ~21 MB download per phone each time | resets events, `onlinemp.dat`, any served file, on every phone, until the next manual copy | copying the mod again after the download |
| Repair set per member | CC: tester-set mechanism; someone to name the member | the same, for one phone (support case) | the same |
| A lib/dex check in a future build: md5 of key files sent in a sync | a new build (none now) | any change to the checked files, from that build on | patching the check out of the lib (then t7/attestation catch the lib, unless it's re-signed with our key, which they don't have) |
| Refuse syncs on a mismatch | the lib/dex check above | — | — |

Nothing reaches files the server never sees. A modder who changes only
local, offline things (prices, music, UI) can't be detected without a new
build, and even then only the files that are checked.
