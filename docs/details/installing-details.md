# Installing a patched RR3 APK (detailed)

Full procedure for putting a patched `libRealRacing3.so` into the Project
Resurrection `develified.apk`, signing it, and installing it without losing
your data. Summary: [installing.md](../installing.md). Which library to use:
[patched-library.md](../patched-library.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU). Package name `com.ea.games.r3_row`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Who signs the builds

**Every Project Resurrection build is signed by devel, with one key**:
public builds and test builds for the team alike. Only devel has that key,
and it stays that way. Players install these builds as they are and never
re-sign them.

**Why it matters: your player on our servers follows the signing key.**
The community server (`rr3_cc_server.py`) tells players apart by the
phone's Android id, and gives each one a member id; your times, ghosts and
username belong to it. Since Android 8 the Android id depends on the
phone, the Android user and the APK's signing key. So:

- the same phone with devel builds keeps the same player across updates and
  reinstalls;
- an APK signed with any other key (your own, or a re-signed devel build)
  sends a different Android id, and the server sees a new player, with no
  times, ghosts or name;
- moving to a devel build from `develified.apk` keeps the id (devel signs
  both); from a game signed with another key (EA's Play Store game) it
  changes once.

Section 1 (build and sign it yourself) and section 4 (re-sign) are kept for
your own experiments. Builds made that way can't be used to keep your
player on our servers.

## Can it install as an update?

**Yes, over `develified.apk` and over any devel build.** Android only
installs an APK as an update when it is signed with the **same key** as the
installed app. Devel builds install over `develified.apk` with **Update**
because devel signs `develified.apk` too (Tom, 2026-12-03). Earlier
versions of this doc wrongly said it had another key.

| You currently have | What to do |
|---|---|
| `develified.apk` | Install the devel build over it with **Update**. Data is kept. |
| A devel build | Install the new one over it with **Update**. Data is kept. |
| EA's Play Store game, or an APK signed with **a different key** (your own build, someone else's) | Back up, uninstall, install, restore (below). From EA's game, [../migrate.md](../migrate.md) also keeps the game data. |

For your own experiments: keep your signing key (`key.pk8` and `cert.pem`).
As long as every later build of yours is signed with it, they install over
each other as normal updates.

## 1. Build the patched APK (Termux)

**Own experiments only.** An APK you sign yourself makes you a new player on
our servers (see "Who signs the builds"). Devel builds come ready to install.

Requirements: Termux with `zip unzip apksigner aapt openssl-tool` (and
`python` for the `# http` lines). On the
Play Store build of Termux, first set the repo:
`echo "deb https://packages-cf.termux.dev/apt/termux-main stable main" > $PREFIX/etc/apt/sources.list && pkg update`.
You also need `develified.apk` and the patched `libRealRacing3.so` in Download.

```sh
mkdir -p ~/rr3-apk/lib/arm64-v8a && cd ~/rr3-apk
cp ~/storage/downloads/develified.apk game.apk
cp ~/storage/downloads/libRealRacing3.so lib/arm64-v8a/libRealRacing3.so
python3 ~/rr3/tools/rr3_cleartext.py make .     # http
zip -d game.apk 'META-INF/MANIFEST.MF' 'META-INF/*.SF' 'META-INF/*.RSA' 'META-INF/*.EC'
zip -0 game.apk lib/arm64-v8a/libRealRacing3.so
zip game.apk res/xml/network_security_config.xml res/xml/network_security_config_ad_tech.xml     # http
zipalign -p -f 4 game.apk aligned.apk
# first time only: create your signing key, then KEEP key.pk8 and cert.pem
[ -f key.pk8 ] || { openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 10000 -subj /CN=rr3 && openssl pkcs8 -topk8 -nocrypt -in key.pem -outform DER -out key.pk8; }
apksigner sign --key key.pk8 --cert cert.pem --out rr3-patched.apk aligned.apk
unzip -p rr3-patched.apk lib/arm64-v8a/libRealRacing3.so | md5sum
cp rr3-patched.apk ~/storage/downloads/
```

What each command does:

| Command | Why |
|---|---|
| `zip -d game.apk 'META-INF/MANIFEST.MF' 'META-INF/*.SF' 'META-INF/*.RSA' 'META-INF/*.EC'` | Removes the original signature only; it would no longer match once the library changes. `META-INF/services/` (Kotlin coroutines) stays: the old `'META-INF/*'` deleted it too (#223). `name not matched` for a pattern is harmless |
| `zip -0 game.apk lib/arm64-v8a/libRealRacing3.so` | Replaces the library, stored uncompressed (`-0`) like the original |
| `rr3_cleartext.py make .` + `zip game.apk res/xml/...` (`# http`) | Only for builds that talk to an http server (`rr3_cc_local.py`, port other than 443): replaces the network security config, which blocks plain http in develified.apk. Without it the game sends nothing to the server. Needs `tools/rr3_cleartext.py` in `~/rr3/tools/` |
| `zipalign -p -f 4 game.apk aligned.apk` | Aligns entries to 4 bytes and native libraries (`-p`) to memory pages, which Android needs to load them straight from the APK |
| `openssl req ...` / `openssl pkcs8 ...` | First time only: makes your key (`key.pem` → `key.pk8`) and certificate (`cert.pem`) |
| `apksigner sign ...` | Signs with your key; must come after `zipalign` |
| `unzip -p ... \| md5sum` | Confirms which library ended up in the APK |

**Builds that talk to an http server** (`rr3_cc_local.py` with any port
but 443, e.g. `cc-local=HOST:8080` in `tables/builds.csv`) also
need the two `rr3_cleartext.py` lines (marked `# http`): develified
develified.apk blocks plain http, and without them the game sends nothing
to the server (b32, 2026-10-21). Leave them out for builds with no server
address or an https one (port 443).

Check that the md5 matches the build you meant to install (see
[patched-library.md](../patched-library.md); the current combined build is
`08a93af7fac3497a3a2a5c457d2e5ab5`).

## 2. First install (coming from a game signed with another key)

Uninstalling deletes the game's data folder, so back it up first.

1. **Back up** `Android/data/com.ea.games.r3_row` (the whole folder) to
   somewhere safe, for example `Download/rr3-backup`. At minimum keep your
   save, `files/doc/character.2.dat`.
2. **Uninstall** Real Racing 3.
3. **Install** `rr3-patched.apk` from Download.
4. **Open the game once** so it creates its folders, then **close it**.
5. In `Android/data/com.ea.games.r3_row`, **delete the `files` folder**.
6. **Put the game data back**, either:
   - copy the `files` folder from your backup, or
   - for a fresh setup, extract the `files` zip (the full game data) there.
7. Optional: to use a specific save, replace `files/doc/character.2.dat`
   with it.
8. Start the game.

Only `Android/data` is needed. There is no separate `obb` step.

**Use the `files` data that matches your phone's GPU** (Mali, Adreno,
PowerVR, Xclipse). The APK is the same for every GPU; the game data in
`Android/data/com.ea.games.r3_row/` is not: its texture files differ
(`.etc`, `.atc`, `.dxt`, `.pvr`). The steps and folder layout are the same.
See `analysis/gpu-variants.md`.

**Android 11 and later** block normal file managers from `Android/data`. Use a
file manager that has access, or Shizuku (`rish`).

## 3. Later updates (same key)

Open the new devel build from Download and tap **Update** (for your own
builds: build it with the same `key.pk8`/`cert.pem`, step 1, first). The game data and save stay in place. A
backup of `files/doc/character.2.dat` beforehand is still a good habit.

## 4. Re-sign someone else's APK (test builds)

**Not for devel builds.** Project Resurrection test builds are signed
with the same key as the public ones and install as an update over them.
Re-signing one with your key makes you a new player on our servers (see
"Who signs the builds"). If a devel build gives "package conflict", the
installed game has another key: do the first install (section 2) instead.

This section is for your own experiments only: an APK signed with some
other key that you want to install over your own build. Re-sign the whole
APK, unchanged, with your key and it installs as an update that keeps your
data. Re-sign the
whole APK rather than moving only its library over: a test build can also
change Java code or assets. With the test APK in Download as `test.apk`:

```sh
cd ~/rr3-apk
cp ~/storage/downloads/test.apk test.apk
aapt dump badging test.apk | head -1
zip -d test.apk 'META-INF/*.SF' 'META-INF/*.RSA' 'META-INF/*.EC' 'META-INF/MANIFEST.MF'
zipalign -p -f 4 test.apk test-aligned.apk
apksigner sign --key key.pk8 --cert cert.pem --out ~/storage/downloads/rr3-test-signed.apk test-aligned.apk
```

Then open `rr3-test-signed.apk` from Download and tap **Update**.

- The `aapt` line must show `name='com.ea.games.r3_row'`. A different
  package name is a separate app and installs without re-signing.
- Its `versionCode` must be at least your installed one, or Android refuses
  it as a downgrade.
- `zip warning: name not matched` for one of the patterns is harmless: that
  signature file type just isn't in the APK.
- The test build has its own library, so your patches (store, free drives,
  Time Trial laps) are not in it. To add them, patch its
  `lib/arm64-v8a/libRealRacing3.so` and check the offsets still match first
  ([patched-library.md](../patched-library.md)).

## Troubleshooting

- **Game crashes:** get the crash log, see [crash-logs.md](../crash-logs.md).
- **"App not installed"** when updating: the installed app was signed with a
  different key. Do the full first-install process (section 2).
- **Your times, ghosts or username are gone from our servers** after
  installing: the APK was signed with another key than before (a re-signed
  or self-built APK), so the server sees a new player. Go back to a devel
  build.
- **Game starts with missing data or a fresh profile:** the `files` folder
  wasn't restored to the right place. It must be
  `Android/data/com.ea.games.r3_row/files/`, with the save at
  `files/doc/character.2.dat`.
