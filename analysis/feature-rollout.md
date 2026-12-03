# Rolling out features without reinstalling (research, 2026-10-13)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Question: how can new features reach other players without a full reinstall
each time, including players whose installed APK has a different signature
(community `develified.apk` vs our own-key builds)? Based on the latest
`develified.apk` (one APK for every GPU, 14.0.1) and the develified
`libRealRacing3.so` (md5 `0e8cc145...`). Static research only; nothing here
is built or tested yet.

## Short answer

1. **Data features already ship as file drops**, on any signature: saves
   (`files/doc/character.2.dat`), liveries (`files/.depot/vehicles/...`,
   confirmed in game), and very likely other `files/.depot` / `.nct` data.
2. **Code features (lib patches) need one install of a "loader" build**.
   After that, every later lib feature is a patch file dropped into
   `Android/data/com.ea.games.r3_row/files/`, applied by the game at
   startup. No more reinstalls.
3. **The one-time install is only painless if the loader is in the APK
   players already have.** That means the Project Resurrection team
   signs a loader build with their own key and ships it as a normal update.
   Anyone on a different key (e.g. our own-key builds) does the
   backup / uninstall / install / restore swap once.

## What Android signature rules make impossible

- An APK only installs as an update over one signed with the same key (or a
  key rotated *from* it, which needs the original private key). No setting,
  split APK or file trick gets around this without root.
- The installed lib lives in the read-only app install folder. It can only
  change by installing a new APK.
- A signature can't be copied onto a changed APK: it is made with the
  signer's private key and covers the APK contents. Our builds can never
  carry EA's original signature, and `develified.apk` is already re-signed
  by the community team. Only the team, with its key, can sign a build that
  updates over `develified.apk`.
- Uninstalling removes `Android/data/<package>`, which is why a key switch
  needs a backup and restore.

So no method changes game code for a player on the community APK without
at least one install from the community team's key, or one key switch.

## Why a loader is feasible

The develified lib already imports everything a loader needs:

| Import | Use |
|---|---|
| `dlopen`, `dlsym` | load an extra `.so` with bigger features (e.g. pit stops) |
| `mprotect`, `mmap` | make lib code writable to apply byte patches, and get memory for code caves |

Plan for the loader (not built):

1. A small patch at lib start-up (an init function) calls our loader code
   placed in a code cave.
2. The loader reads patch files from `files/mods/` (the game can always read
   its own `Android/data` folder; no permission needed).
3. Each patch file is a list of `(offset, old bytes, new bytes)` plus optional
   code-cave blobs, which is exactly how every current feature is already
   described in `docs/details/`. The loader checks `old bytes` match before
   writing, so a patch made for another lib build is skipped
   instead of crashing the game.
4. For a bigger feature, the loader copies a mod `.so` from `files/mods/` to
   the app's internal folder (external storage is mounted no-exec) and
   `dlopen`s it.
5. Patch packs should be signed (public key inside the loader), so a random
   file in `files/mods/` can't run code inside the game.

Open risks to test on a phone before relying on it:

- Writing to lib code at runtime depends on Android's memory rules
  (SELinux `execmod`). Hooking libraries used in shipped apps do this on
  current Android, but it must be checked on our build.
- A crash in the loader breaks start-up for everyone, so it needs a "skip
  mods" fallback (e.g. a file whose presence disables loading).

## How players drop files

Players need to put files into `Android/data/com.ea.games.r3_row/files/`.
On Android 11+ that folder is hidden from most file managers; a PC over USB
or a file manager that still reaches it (Tom uses ZArchiver) works. To avoid
that step entirely, a later loader version could download patch packs from
the Project Resurrection server the game already talks to.

## Options compared

| Option | Reinstalls | Works for community-APK players | Notes |
|---|---|---|---|
| Ship each feature as a new APK (today) | every feature | only with key swap | current method, `docs/installing.md` |
| Data file drops | none | yes | data features only |
| Loader in our own-key APK | one (key swap) | after one swap | we control releases |
| Loader in the official team APK | one normal update | yes | **recommended**; needs the team to adopt it |
| Team merges each patch into its APK | every feature (normal update) | yes | no key issue, but still one update per feature |
