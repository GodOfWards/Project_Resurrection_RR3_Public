# Move from EA's game, keeping the game data (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Why each step of [../migrate.md](../migrate.md) (site `/migrate/`) is the
way it is, and what is untested. Written 2026-12-03, part of the guides
work for #1343 (players hosting and installing on their own).

## Scope

- **"Vanilla" here means EA's Play Store Real Racing 3, 14.0.1** (Tom,
  2026-12-03). Its game data is EA's data for the phone's GPU, the same
  data the GPU zips of [../manual-install.md](../manual-install.md) hold.
  One APK serves every GPU; only `Android/data` differs by GPU
  ([analysis/gpu-variants.md](../../analysis/gpu-variants.md)).
- **Older EA versions:** not moved. Their data may differ from 14.0.1's
  (not checked), so the guide sends them to a normal install with the
  game's own download.
- **`develified.apk` and our builds:** not covered here; `/getting_started`
  1.1 is their page.

## Why the folder has to be copied out

- Android installs an APK as an update only with the same signing key.
  Our builds are signed by devel ([../installing.md](../installing.md)),
  EA's by EA, so EA's game has to be uninstalled first.
- Uninstalling deletes `Android/data/<package>` (Android's app-specific
  storage). The game data and the save are both there.
- Only `files/` is needed: the data packs and `files/doc` (the save,
  `character.2.dat`). EA's game has no `prr_secret.dat`: our APK makes the
  login key on its first start, so nothing of ours is overwritten by the
  copy.

## Airplane mode on the first start

Our APK's first start online would start the game's own data download
(7–9 GB) before the data is back. In airplane mode it only makes its
folders. Same first start as [../adb-guide.md](../adb-guide.md) Part 3
step 4 (untested there too).

## Never replace `files/doc`

The game's `files/doc` carries group `1078` and the setgid bit. A folder
made by ZArchiver, `rish` or ADB doesn't, and every file the game saves
afterwards becomes unreadable to backups
([../rish-guide.md](../rish-guide.md#part-2-save-copies-are-0-bytes--permission-denied)).
So:

- **Way A (ZArchiver):** copy the data folders (everything in `files`
  except `doc`), then the *files inside* `doc`. ZArchiver's handling of a
  pasted folder onto an existing one (merge or replace) is not checked,
  so the guide never pastes `doc` itself.
- **Way B (ADB):** `cp -r SRC/. DEST/` copies into existing directories
  without recreating them, as in [../manual-install.md](../manual-install.md)
  Part 2B step 5.

## Space

Let X be the size of `com.ea.games.r3_row` (7–9 GB with full data; read
it before starting).

| Way | Phone, peak | PC |
|---|---|---|
| A (ZArchiver) | X free: original + backup before the uninstall; backup + new copy after it | none |
| B (ADB) | 2X free after the uninstall: the push to `Download` plus the copy into `Android/data` | X |

ZArchiver's copy out of `Android/data` through Shizuku is a full copy, not
a rename (Tom, 2026-12-03).

## Why through `Download` (way B)

`adb push` straight into `Android/data` can fail with `remote fchown()
failed` ([../adb-guide.md](../adb-guide.md) Part 5), so the data goes to
`Download` first and `cp` moves it in, as in the manual install.

## Untested

- The whole move, both ways.
- ZArchiver's Shizuku prompt wording when opening `Android/data`.
- Whether `adb pull` of the whole `files` folder from EA's install reads
  every file (backups of `files/doc` work on our builds).
- That the game finds EA's 14.0.1 data complete and downloads only our
  newer packs on top (expected from [../manual-install.md](../manual-install.md)
  Part 3, which uses the same data).
- Whether EA's 14.0.1 save loads cleanly in our build.
