# Installing a patched APK (summary)

How to get a patched library onto the phone. Detailed version (every
command explained, troubleshooting): [details/installing-details.md](details/installing-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What to know

- **Project Resurrection builds are signed by devel with one key**
  (public builds and team test builds alike). Only devel has that key.
  Install them as they are, with **Update**; don't re-sign them.
- **Devel builds install over `develified.apk` with Update** and keep
  your data: devel signs `develified.apk` too (Tom, 2026-12-03). Every
  later devel build installs as a normal update too. Only a game signed
  by someone else, such as EA's Play Store game, needs the back
  up, uninstall, install and restore ([migrate.md](migrate.md) keeps
  EA's game data).
- **Your player on our servers follows your phone and the APK's signing
  key.** Times, ghosts and your username belong to a member id that the
  server gives your phone's Android id, and Android gives a different id
  for each signing key. An APK signed with any other key, including one you
  signed yourself, makes you a new player there.
- Building and signing an APK yourself (steps 1–2) is for your own
  experiments only. It can't update over a devel build without a full
  reinstall.
- Use the `files` game data that matches your phone's GPU (Mali, Adreno,
  PowerVR, Xclipse). The APK is the same for every GPU. The data zips are
  on devel's site, <https://rr3-upload.example.org/asset_zips/> (listed
  2026-11-10). Normal = menu art at 960x640, alternate = bigger menu art
  (2048x1536); either works on any screen; contents in [asset-zips.md](../analysis/asset-zips.md),
  steps in [manual-install.md](manual-install.md):

  | GPU (examples) | Zip | Alternate set |
  |---|---|---|
  | Mali | `com.ea.games.r3_row_mali.zip` | `com.ea.games.r3_row_mali-alternate-001.zip` |
  | Adreno (Snapdragon) | `com.ea.games.r3_row_adreno.zip` | `com.ea.games.r3_row_adreno+alternate.zip` |
  | PowerVR | `com.ea.games.r3_row_powervr-002.zip` | `com.ea.games.r3_row_powervr-alternate-001.zip` (not `…-alternate-NEW.zip`: Mali data) |
  | Xclipse (newer Samsung Exynos chips, e.g. Galaxy A56) | `com.ea.games.r3_row_xclipse-002.zip` (6.3 GB) | `com.ea.games.r3_row_xclipse-alternate-001.zip` |

  The game keeps the texture format its GPU prefers (`.etc` Mali, `.atc`
  Adreno, `.ptc` PowerVR, `.dxt` Xclipse;
  [asset-download.md](../analysis/asset-download.md) §9). A zip holds the
  whole `files` folder, save included: back up
  `Android/data/com.ea.games.r3_row` before extracting it there.

## Steps

Installing a devel build: start at step 3 (first time) or step 4.

1. Own experiments only: get the library ([getting-files.md](getting-files.md)) and patch it
   ([patched-library.md](patched-library.md)).
2. Own experiments only: in Termux, put it into a copy of `develified.apk` at
   `lib/arm64-v8a/`, align and sign it (commands in
   [details/installing-details.md](details/installing-details.md#1-build-the-patched-apk-termux)).
   A build that talks to an http server (a Tailscale or local test server)
   also needs the `rr3_cleartext.py` lines marked `# http` there, or the
   game sends nothing to the server.
3. First time: back up `Android/data/com.ea.games.r3_row`, uninstall the
   game, install the new APK, open it once and close it, delete its `files`
   folder, copy your backed-up `files` folder back. Then run the
   [doc-folder fix](rish-guide.md#part-2-save-copies-are-0-bytes--permission-denied), or the save can't be copied out
   after the game's next save.
4. Later builds with the same key: open the APK and tap **Update**.
   Builds with the in-game updater (`updater-dex`, updater-dex.md;
   in no build yet) offer the next build themselves: tap **Install now**,
   and the first time allow "Install unknown apps" for Real Racing 3.
   **Play Protect may ask to scan the update: allow it.** On mobile data
   the game asks before downloading.
5. "Package conflict" when installing a devel build: the installed game
   has another key (EA's Play Store game or your own build). Do
   the first-time steps (3). Don't re-sign the devel build with your key:
   it would install, but our servers would see you as a new player
   ([details](details/installing-details.md#4-re-sign-someone-elses-apk-test-builds)).
6. Crashes: [crash-logs.md](crash-logs.md).

Copy-paste versions of these commands, with the version and build as
variables: [commands.md](commands.md).

---

Detailed version: [details/installing-details.md](details/installing-details.md). Every detailed doc is in
[`details/`](details/).
