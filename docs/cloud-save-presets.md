# Preset saves through cloud save (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Gives a player one of our preset `character.2.dat` files (money, all cars)
through the game's own **Settings › Cloud Save › Restore To Device**, so
nobody has to copy files into Android's data folders. Issue #530.

- **For players (CC v5.72, untested in game):** the PRR site's **Cloud save**
  page (after the in-game login) lists the presets. "Use this save" puts
  one in the player's cloud save (twice a day), "Back to my own save" goes
  back, and the game's Restore To Device loads it.
- **For admins and tests:** `tools/rr3_cloud_preset.py` on the server box
  (v1, confirmed on Tom's A32 with two presets, 2026-11-09; now v3, which
  reads EA's save key from your own lib, untested on the box).
- **Restoring a player's own save (admins):** the same tool puts a
  player's backed-up `character.2.dat` back, when copying it by hand
  fails. Confirmed in game on a player's phone (2026-11-20): all progress
  back. Steps: [below](#admins-restore-a-players-own-save).

Detailed version:
[details/cloud-save-presets-details.md](details/cloud-save-presets-details.md).

## What to know

- The preset `character.2.dat` is used **as-is**: the tool never changes it.
- A cloud save also carries `player_profile.2.dat` (settings) and
  `nrc.bin.2.dat` (news seen). The tool takes those from the player's
  **own** last upload, unchanged. So only `character.2.dat` changes, as
  with a copy by hand.
- The player must have uploaded once (Settings › Cloud Save › Backup To
  Cloud). On the site, picking a preset turns restores on for that player.
  With the tool, the player must be in CC's `--cloud-save-restore` file.
- A player who picks a preset keeps their last own save on the server
  ("kept"), safe from the rotation, until they go back to it.
- CC v5.70 or later checks the result before offering it, and so does the
  tool.
- The player's own versions stay on the box. Going back is `promote`.
- **iPhones (CC v6.65):** presets are Android saves. The site lists none
  for an iPhone member and refuses a pick, unless CC runs with
  `--cloud-save-restore-cross` (cross-platform restores; untested: test an
  Android save on an iPhone first). [cloudcell-test-server.md](cloudcell-test-server.md).

## Players: the site

1. Log in from the game (debug menu, Web Browser, the friends entry), open
   **Cloud save**.
2. Pick a save, confirm. Then in the game: Settings › Cloud Save › Restore
   To Device.
3. To go back: **Back to my own save**, then Restore To Device again.

With all 540 cars owned, leaving Settings may pause for half a second: the
game's stats grow with the garage. That's normal.

## Admins: the tool (on the box, as `user`, in `/srv/rr3`)

Every command (`show` and `promote` too) needs EA's save key, read from
your own lib: add `--lib LIB` (your `libRealRacing3.so`, `.gz` fine) or
`--key-file FILE` after the command, or set `RR3_LIB` / `RR3_KEY_FILE`
once. Without a key the tool stops with one line saying what to supply.
CC needs the key too, for the site's presets: start it with
`--save-key-lib LIB` or `--save-key-file FILE`; without it CC offers no
presets and says so at start.

1. Back up the phone's `files/doc/character.2.dat`.
2. Put the preset on the box, then:
   `python3 rr3_cloud_preset.py install PRESET.dat --member 1001`
   (`--dry-run` first to see what it would do).
3. In game: Settings › Cloud Save shows "Last Uploaded … ago" for the
   preset. Tap **Restore To Device**; the game asks, then reloads.
4. To go back: `python3 rr3_cloud_preset.py promote
   data/saves/1001/<your own upload>.bin --member 1001`, then Restore To
   Device again.

## Admins: restore a player's own save

For a player who lost their progress (a reinstall started a new career)
and has a backup of their old `character.2.dat`. Details:
[details](details/cloud-save-presets-details.md#6-restoring-a-players-own-save).

1. Check the file reads: `python3 tools/rr3_dat.py header character.2.dat`
   (magic `0xabcffcba`, version 5).
2. The player taps **Backup To Cloud** once on the new install. A career
   still in the tutorial shows only the cloud icon under Settings; that's
   enough.
3. Find their member id on the box. If they can't read it in game, have
   them back up twice at known times and look for the member folder with
   an upload at both:
   `TZ=UTC find data/saves -name '*.bin' -newermt '<date> <time> UTC' -printf '%TH:%TM  %8s  %p\n' | sort`.
   `rr3_cloud_preset.py show` on that upload: `check: ok` and a small
   `character.2.dat` (a new career).
4. Copy the old save to the box (`scp … restore-<ID>.dat`), check
   its md5, then `install restore-<ID>.dat --member <ID> --dry-run`, then
   without `--dry-run`.
5. The player force stops the game, reopens it, and taps **Restore To
   Device** right away (not Backup To Cloud first: the box keeps 3
   versions).
6. Delete `restore-<ID>.dat` from the box.

Achievements don't come back with the restore: the game keeps the list of
unlocked achievements in its own file, not in `character.2.dat`. They
should unlock again as the player plays (not tested yet). Tell the player
before the restore. Details: [details](details/cloud-save-presets-details.md#achievements-are-not-restored), #1618.
