# Preset saves through cloud save (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../cloud-save-presets.md](../cloud-save-presets.md). Issue #530;
research: [analysis/cloud-save.md](../../analysis/cloud-save.md) §2.6
(what an upload holds), §8.1 (what a restore changes), §9 (what a save
carries about its owner).

## 1. Why the other two files are there

The game uploads its save as one bundle (BinaryBlob mode 1, zlib):

```
u32 2, u32 3
str "character.2.dat"      u32 size, bytes    the career (encrypted)
str "player_profile.2.dat" u32 size, bytes    settings: controls, camera, volume, language
str "nrc.bin.2.dat"        u32 size, bytes    news items and popups already seen
```

A restore hands the whole bundle to the game's loader (0x1ceafe0). Copying
`character.2.dat` by hand replaces only that file and leaves the other two
on the phone. To get the same result through cloud save, the tool puts the
preset `character.2.dat` next to the player's **own** `player_profile.2.dat`
and `nrc.bin.2.dat`, taken unchanged from their newest upload that passes
CC's checks. CC v5.70 accepts only this three-file shape
(`save_check`), so a bundle with `character.2.dat` alone would never be
offered. Whether the game's loader would accept a one-file bundle isn't
known.

## 2. The tool: `tools/rr3_cloud_preset.py` v3

v1 (#530): the commands below. v2 (#1346): EA's save key is read from the
player's own lib at start (as `tools/rr3_dat.py` does); without it the
tool stops. v3 (#1350): `--lib LIB` / `--key-file FILE` on every command
(after the command name); they beat `RR3_LIB` / `RR3_KEY_FILE`, then
`game/develified-libRealRacing3.so.gz` is tried. Every command needs the
key, `show` and `promote` too, because each runs CC's checks. Without one:
`rr3_cloud_preset.py: the save key is needed to check saves: <what to
supply>`, exit 1.

| Command | What it does |
|---|---|
| `check FILE` | runs CC's `save_check` on an upload: `ok`, or why CC would refuse it |
| `show FILE` | lists the three files inside an upload (size, md5) and the check |
| `build PRESET OUT [--from FILE \| --profile F --nrc F]` | writes the bundle to a file only |
| `install PRESET --member N [--saves-dir DIR] [--from FILE \| --profile F --nrc F] [--dry-run]` | stores the bundle as member N's newest cloud version |
| `promote FILE --member N` | stores an earlier upload again as the newest version (going back) |

- `PRESET` must pass `dat_check` (magic `0xabcffcba`, version 5, size
  field, checksum byte): a file the game would silently ignore is refused.
- `install` without `--from` / `--profile --nrc` uses the member's newest
  good upload. A member with none is refused ("tap Backup To Cloud once").
- The bundle must pass `save_check`, else nothing is stored.
- Storing uses CC's own `CloudSaves.store`: temporary file, fsync, rename,
  the md5 in the name, the rotation of `--cloud-save-versions` with the
  pinned version kept. The pin is never changed. CC can keep running: it
  lists the folder on every 47.
- Default `--saves-dir`: `data/saves` next to the script.

## 3. The site page and CC (v5.72)

CC needs the save key to check presets: `--save-key-lib LIB` (the
player's own `libRealRacing3.so`, `.gz` fine) or `--save-key-file FILE`
(v6.97, #1346). Without it `load_presets` offers none (`[----] cloud save
presets (FILE): need the save key ...; none offered`), and since v6.98
(#1350) CC also prints `[----] WARNING: no save key ...` at start.

CC option `--cloud-save-presets FILE` (needs `--cloud-save`): JSON
`{"presets": [{"id", "name", "file"}]}`, files relative to the JSON
(example: `tools/rr3-cloud-presets.example.json`). At start each preset
must pass `dat_check`; a bad one, a duplicate id or an id outside
`a-z 0-9 _ -` is left out and logged. The start line adds `; N preset(s)
on the site`.

API (session cookie from the in-game login; POSTs need `X-PRR: 1`; answered
outside the server lock):

| Call | What it does |
|---|---|
| `GET /prr/api/me/cloudsave` | presets (id, name), `optin`, `tester`, `on_preset`, `picks_left`, `next_pick`, `has_upload`, `has_base`, and the stored versions newest first (time, own or preset, kept, restored, passes the checks) |
| `POST me/cloudsave/preset {"id"}` | the preset unchanged + the member's own `player_profile`/`nrc` from their newest good upload, `save_check`, stored as the newest version. Opts the member in; their newest own upload becomes the **base** unless they're already on a preset. 409: no upload yet, or 2 picks in the last 24 h; 404: unknown id |
| `POST me/cloudsave/own` | stores the base again as the newest version, then releases it (409: no base) |
| `POST me/cloudsave/optout` | no more site restores (the files stay) |

State per member in `<cloud-save-dir>/site.json`: `optin`, `base`,
`on_preset`, `picks` (times), `presets` (file → preset id). The rotation
(`--cloud-save-versions`) skips both the restored pin (`pins.json`) and
the base. A 47 gets a real row for members in `--cloud-save-restore` **or**
opted in on the site, and since v5.73 with `--cloud-save-restore-all` for
every member whose sync doesn't carry an iOS build label (`IOS_BUILD_RE`,
`PRR iNN-alpha|beta|stable`); the log says `save list: empty (iOS: not for
everyone yet)` for those. The page: `tools/prr_site/index.html`, tab
`#cloud`.

## 4. On the box (tool)

The tool imports `rr3_cc_server.py` and `rr3_cc_blob.py`, so it goes in the
same folder (`/srv/rr3`) and runs as `user`. Members see the row in
game when they are in `--cloud-save-restore`, opted in on the site, or
(since v5.73) CC runs with `--cloud-save-restore-all` and their build is
not an iOS build.

## 5. Test plan (#530)

For each preset, on Tom's A32 (member 1001), with
`files/doc/character.2.dat` backed up first:

1. `install PRESET --member 1001 --dry-run`, then without `--dry-run`.
2. In game: Settings › Cloud Save → "Last Uploaded … ago" → Restore To
   Device → the game asks, downloads and reloads.
3. Check the career: money, cars, VIP, upgrades and progress as the preset
   has them. Check that settings are unchanged.
4. Note anything unusual, especially with the full preset, which carries
   an EA-era player's member and device ids (analysis §9).
5. Go back: `promote` your own upload, Restore To Device.

Check: `tools/tests/rr3_cloud_preset_test.py`.

## 6. Restoring a player's own save

`install` takes any `character.2.dat` that passes `dat_check`, not only our
presets. So it also gives a player back their own backed-up career, when
copying it into `files/doc` by hand doesn't work.

**Confirmed in game (2026-11-20, a player's phone, CC as running that day):**
the player reinstalled, started a new career, and their copy by hand
didn't load. Their old save (1,487,032 bytes, EA-era member id in the
device list and on the liveries, never synced with our CC) went in with
`install`; Restore To Device brought all progress back.

What happened, step by step:

1. **The old save was checked** before anything else: `rr3_dat.py header`
   (magic `0xabcffcba`, version 5, size field = file size) and the
   checksum byte (`rr3_wallet.fix_checksum` = last byte). Wallet read
   with `rr3_wallet.py show`.
2. **Settings showed only one tab.** On a career at driver level 0
   (tutorial not done, no cars), tapping the gear shows only the Cloud
   Save tab in the bottom bar (a normal career shows six: settings,
   controls, driving, display, Cloud Save, Help & About). Backup To
   Cloud and Restore To Device work from it. Seen in screenshots only;
   not traced in the lib.
3. **Finding the member.** The Player ID is on the Settings screen, which
   that career can't open, and the old save holds only its EA-era member
   id. The player tapped Backup To Cloud at two known times (about 18:15
   and 18:30 UTC); on the box:

   ```bash
   TZ=UTC find data/saves -name '*.bin' -newermt '2026-11-20 18:10 UTC' -printf '%TH:%TM  %8s  %p\n' | sort
   ```

   About 200 uploads in 22 minutes; exactly one member folder had one in
   both windows (18:13 and 18:29). `rr3_cloud_preset.py show` on the
   18:29 upload: `check: ok`, `character.2.dat` 370,817 bytes (a new
   career).
4. **Install.** `scp character.2.dat
   user@server:/srv/rr3/restore-<ID>.dat`, md5 checked
   against the player's file, `install restore-<ID>.dat --member <ID>
   --dry-run`, then without it: stored as the newest of 3 rolling
   versions, with `player_profile`/`nrc` from the 18:29 upload.
5. **Restore.** Force stop, reopen, Cloud Save → Restore To Device
   (without Backup To Cloud first, which would put the new career on top).
   All progress back.
6. `restore-<ID>.dat` deleted from the box afterwards.

Why the copy by hand failed is not proven. The likely cause: the game
keeps backup copies of the new career (`character.2.dat.0` / `.bak`,
`TempSaveGame.dat` in `files/doc`, copies in `files/.depot/`) that the
player's first copy left in place (Getting Started 2.2 deletes them).
A restore goes through the game's loader, so they don't matter there.

Not known: what the game does with the save's EA-era `m_sUUID`, device
list and livery member ids under a new member id (analysis/cloud-save.md
§9). Nothing unusual was reported.

### Achievements are not restored

Reported by a player after a restore (2026-12-09, #1618): all progress
was back, but almost all achievements were gone (the driver-level
achievement showed 0 at driver level 29).

Why, from `analysis/google-play-games.md` §2 (not re-traced for this):

- `cc::social::AchievementManager` keeps the unlocked achievement ids on
  the phone in its own CC file (type 8, magic `0xffff77b6`, version 6).
- A cloud save carries `character.2.dat`, `player_profile.2.dat` and
  `nrc.bin.2.dat`; none of them holds that list. So after a reinstall
  the list is the new install's, which is empty, and a restore doesn't
  change it.
- The counters some achievements use (`m_iCarUpgradeCount`,
  `m_iOvertakeCount`, …; `analysis/character-save.md` §2) are in
  `character.2.dat` and do come back.

Expected, **not tested**: with an empty list, each achievement counts as
new the next time the game checks its condition (driver level, time
played, …), as in the old re-award bug (#336, #627). So they should unlock
again as the player plays, with the pop-up. Whether the gold reward is
paid again, why the progress bar shows 0, and where the type-8 file is on
the phone are open in #1618.
