# 5G counts as 4G (`mobilenet-dex`, summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

From a build with this patch on, a phone on **standalone 5G** (Android
reports `NR`) or on carrier-aggregated LTE (`LTE_CA`) gets into Online
Multiplayer on mobile data. It no longer sees "You are on a 3G connection.
Please connect to a faster network, such as Wifi or 4G, to access Online
Multiplayer." Issue #1062, research in
[analysis/mobile-4g-check.md](../analysis/mobile-4g-check.md).

`tools/rr3_mobile_net_dex.py` **v1** (`mobilenet-dex@v1`) changes two
methods of `com.firemint.realracing.Platform` in `classes2.dex`. No new
class, no permission, no manifest, lib or game data change.

## Why players saw "3G"

On mobile data the game doesn't measure speed. It asks Android for the
network's type name and lets the player in only if that name is in the
device profile's 4G list. That list holds one name, `LTE`, in all six
Android profiles. Standalone 5G is called `NR`, so the game treated it
as 3G. Most 5G networks today run on top of 4G and Android calls them
`LTE`: those players never saw the popup and see no change.

## What changes

| Android reports | Subtype | Before | After |
|---|---|---|---|
| `NR` (standalone 5G) | 20 | "3G" popup, OMP blocked | counted as `LTE`, OMP allowed |
| `LTE_CA` | 19 | "3G" popup, OMP blocked | counted as `LTE`, OMP allowed |
| `LTE` (4G, 5G on a 4G core) | 13 | allowed | allowed (unchanged) |
| `HSPA+`, `UMTS`, `EDGE` ... (3G, 2G) | 1–15 | "3G" popup | "3G" popup (unchanged) |
| Wi-Fi, Ethernet | - | allowed | allowed (unchanged) |

The game's own "is mobile data there?" check (Java,
`isMobileDataAvailable()`) also counts subtypes 19 and 20 now. Before, it
accepted only 1–15.

## Use

```bash
java -jar baksmali-2.5.2.jar d -o out classes2.dex
```
```bash
python tools/rr3_mobile_net_dex.py apply out
```
```bash
java -jar smali-2.5.2.jar a out -o classes2.dex
```

Then put `classes2.dex` back into the APK, zipalign and sign (devel signs
every APK we hand out). `check out` shows what a folder has; `apply out
--restore` takes it out again. It works with or without attest-dex,
updater-dex and log-dex, in any order (they edit other files).

Like the other dex tools, `rr3_build.py patches` reads only the lib, so a
build's `tables/builds.csv` row names `mobilenet-dex@v1` by hand.

## Status

v1 written 2026-11-24 with its test (`tools/tests/rr3_mobile_net_dex_test.py`).
The real `classes2.dex` patched, assembled with smali 2.5.2 and read back
as intended. **In no build, not tested on a phone.** Only a player whose
phone reports standalone 5G (`NR`) can confirm it; on other networks
nothing visible changes.

Every step and changed line: [details/mobile-5g-details.md](details/mobile-5g-details.md).
