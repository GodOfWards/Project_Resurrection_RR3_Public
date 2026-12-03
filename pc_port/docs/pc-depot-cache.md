# PC port: the download cache is cleared only when the data folder changes

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes V5 of the security review
(../analysis/pc-security-review-v1.3.md),
issue #1223. Every detail and changed line:
[details/pc-depot-cache-details.md](details/pc-depot-cache-details.md).
**Untested:** compiled for Windows with zig/clang only, never built with
MSVC or run. The decision logic has its own test, run here.

## What was wrong

The port keeps two `.depot` folders. The data folder's `.depot` is
read-only. `userdata/.depot` is a writable layer on top of it. Online
downloads land there, and so does every file the game rewrites.

Upstream v1.3.0 added `EnsureDepotOverlayConsistent`. It runs at every
game start and after Extract. It deleted all of `userdata/.depot` in
three cases:

- the first line of the game's cache list
  (`.depot/asset_list_base.txtCache.txt`) in `userdata/.depot` differed
  from the data folder's;
- the data folder's path had changed;
- there was no stamp yet and those first lines differed.

The first line of that list is the cache version. The game compares it
with its own client number (7469 for 14.0.1). When they differ, the game
purges and **rewrites the list with its own number**
([../../analysis/asset-download.md](../../analysis/asset-download.md)
§4, §14.2). The rewrite goes to `userdata/.depot`.

**So the risk is real, but only in some setups.** The 14.0.1 lib with
matching data writes 7469 back, so the lines match and nothing is wiped.
With any data folder whose list carries another number (data from another
RR3 version, or a list downloaded separately), the two lines never match
again. Every start then deleted every download, and the game fetched them
all again from devel's asset host. Moving the data folder also wiped the
cache once.

## What changes

- **A stamp records the data folder, not the cache.** When the cache is
  first used, `userdata/.depot/.prr_depot_stamp.txt` records the build id
  (first line) and size of the *data folder's* cache list. The folder's
  path is written too, for the log only.
- **The cache is cleared only when the data folder no longer matches the
  stamp**, meaning the player picked other data. What the game writes into
  `userdata/.depot` never triggers a clear. Moving the same data to
  another folder keeps the cache.
- **Upstream's intent is kept.** Data from another RR3 version has
  another build id or list, so the stale cache is still cleared.
- **The launcher says so.** Picking a data folder with **Browse** runs
  the check at once. If the cache is cleared, a note tells the player.
  After **Extract**, the note is added to the Extraction complete
  message.
- **At game start** the same check runs. This catches a path typed by hand
  or an ini edited outside the launcher. A clear there is written to the
  log (`[RR3] Cleared the download cache …`).
- **First run with this code:** a stamp is written and nothing is
  deleted. With no stamp, there is no way to tell a stale cache from the
  game's own rewrite. **Clear data** is still there for a fresh start.
- **No data-folder `.depot`** (a lib that downloads all its data):
  `userdata/.depot` is the only copy and is never cleared, as before.
- **Saves are never touched.** The only folder ever removed is
  `userdata/.depot`; `userdata/doc/` stays.

## Since upstream v1.3.1

Each version folder (`versions\<id>\userdata`) has its own
`userdata\.depot` and its own stamp, so the check runs per version:
switching versions never clears another version's cache. **Extract**
(now into a version folder) still runs the check and adds the note to
the Extraction complete box when it clears. Merged 2026-12-02,
[pc-upstream-merges.md](pc-upstream-merges.md).

## Not changed

- `same_gen_as_ro` (`dist_tools.cpp`, `EnsureApkResExtracted`) still
  picks which `apk/res` to use from the APK's *file name* ("14.0",
  "b62", "prr"). A renamed APK picks the other branch. This is a
  robustness issue, not a security one, and it is left for a later
  change (review side note).
- **Clear data** (V4) is a separate change.

## Untested assumptions

- The 14.0.1 lib's client number is 7469, the same as the shipped cache
  list's first line (from the Android notes, not checked on PC).
- Under the port's copy-on-write file layer, the game's rewrite of the
  cache list lands in `userdata/.depot`.
