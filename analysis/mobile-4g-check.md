# "You are on a 3G connection": the OMP mobile-data check (research, 2026-11-24, #1062)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static research on the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`)
and `classes2.dex`. Nothing here is tested in game.

## Symptom

A player on 5G mobile data opens Online Multiplayer and gets:

> **ONLINE MULTIPLAYER** — You are on a 3G connection. Please connect to a
> faster network, such as Wifi or 4G, to access Online Multiplayer.

Text key `GAMETEXT_ONLINE_MULTIPLAYER_REQUIRES_4G` (line 13288 of
`gametext.txt` / `text_en.txt`).

## Short answer

The game does not measure speed and does not know "3G" at all. On mobile
data it asks Android for the network's **subtype name** (`"LTE"`, `"NR"`,
`"HSPA+"` ...) and accepts it only if that exact name is in a list,
`MOBILE_INTERNET_4G_NAME_LIST`, read from the **device profile plist**
(`eds/<profile>.plist`, game data). Any other name gets the "3G" popup.
Standalone 5G reports `"NR"`; if the list does not contain `NR`, 5G is
treated as 3G.

So the community explanation ("not WiFi and not 4G = 3G or worse; 5G was
never added") is right in effect. Two corrections:

- The 4G list is **game data**, not code. It can probably be fixed without
  a lib patch. The value is **`LTE`** alone in all six Android profiles.
- Only phones whose Android reports `NR` (standalone 5G) or another name
  missing from the list are hit. Most 5G today is **non-standalone**
  (5G on an LTE core), which Android reports as `LTE` and passes.

## The chain

### 1. Connection type (Cloudcell, Java -> lib)

`com.firemonkeys.cloudcellapi.NetworkStatusMonitor.getNetworkConnectivity`
(classes2.dex) maps `NetworkInfo.getType()`: Wi-Fi (1) -> 2, Ethernet (9)
-> 6, anything else connected -> **4 `CONNECTION_TYPE_CARRIER`**, none -> 1.
It reports through `ReachabilityCallbackJNI`. No 3G/4G split here.

Lib check **A = `0xcd9380`**: returns true when the Cloudcell connection
type is 4 (carrier).

### 2. The 4G flag (lib, every ~3 s)

`0xcd5ae4`, called from an update tick at `0xcd58d0` (accumulates frame
time, runs when the total reaches 3001 ms):

1. `Platform.isNetworkAvailable(8)` (8 = `NetworkType.Unmetered`: Wi-Fi or
   Ethernet). True -> return, flag untouched.
2. `Platform.isMobileDataAvailable()` (JNI method id at `+0x1a0`).
3. `Platform.getMobileDataType()` (method id `+0x1a8`) =
   `NetworkInfo.getSubtypeName()`, stored in the string at `0x1f9be80`.
4. Linear search of the list `std::vector<std::string>` at `0x1f9be98`
   for an **exact, case-sensitive** match (length compare, then bytes).
5. **B flag = byte `0x1f9be30`** = found (`strb` at `0xcd5c54`).

Reader of the flag: **B = `0xcd0c28`** (`ldrb w0, [0x1f9be30]`).

### 3. Where the list comes from

`0x13c88f4` (device-settings loader, same function as `LENS_FLARE_SCALE`,
`CUSTOMISATION_MAX_OPPONENTS`, `USE_ANISOTROPIC_FILTERING`): reads
`MOBILE_INTERNET_4G_NAME_LIST` with an **empty default**, splits it on
**`;`**, stores the vector at settings `+0x170`. `0xcd31c8` copies it to
`0x1f9be98`.

The device settings are the plist `eds/<profile>.plist`
(`AndroidLow/Mid/Mid2/High/UltraWide/XtraHigh`, RC4 like `.nct`,
decrypt with `tools/rr3_nct.py`; loader and profiles in
[gui-format.md](gui-format.md), "What the setting is"). Copies are in
`files/.depot/eds/` and `files/apk/res/eds/`; none are in the repo, so the
**value is `LTE`** (the only entry) in all six Android profiles
(read 2026-11-24 from Tom's phone, files in `game/eds/`; both copies
byte-identical). So only `LTE` passes: `NR`, `LTE_CA` and every other
name get the popup.

If the key were missing, the list would be empty and every mobile
connection would be "3G" (inferred from the empty default).

### 4. The popup (two sites, same test)

```
if (A() /* on carrier */ && !B() /* name not in 4G list */)
    popup(GAMETEXT_ONLINE_MULTIPLAYER_CAPS, GAMETEXT_ONLINE_MULTIPLAYER_REQUIRES_4G)
```

| Site | Test | Popup |
|---|---|---|
| OMP entry (same function as `GAMETEXT_OMP_INVITE_ERROR_IN_TUTORIAL`, `GAMETEXT_OMP_IOS_VERSION_ERROR`) | `0xf7a3e4` `bl A`, `0xf7a3ec` `bl B`, `0xf7a3f0` `tbz w0, #0, 0xf7a428` | `0xf7a428` |
| Second OMP path | `0x14ca1a8` `bl A`, `0x14ca1b0` `bl B`, `0x14ca1b4` `tbz w0, #0, 0x14ca354` | `0x14ca354` |

## Side finding: `isMobileDataAvailable` and new network types

`com.firemint.realracing.Platform.isMobileDataAvailable()` returns true
only for subtypes **1–15** (`packed-switch` 1..15). Android's newer types
fall to the default and return **false**: 16 GSM, 17 TD_SCDMA, 18 IWLAN,
**19 LTE_CA**, **20 NR** (5G), and 0 (unknown). Its callers:
`isNetworkAvailable(Carrier)` in Java, and step 2 above (only its return
value, which the OMP popup does not use). Whether a "no internet" message
also appears for NR users elsewhere was not checked.

## Android facts this relies on (not checked on a device)

- `NetworkInfo.getSubtypeName()` returns `TelephonyManager`'s network type
  name: `LTE` (13), `LTE_CA` (19), `NR` (20), `HSPA+`, `UMTS` ...
- On non-standalone 5G, `NetworkInfo` reports `LTE`; only apps that read
  `TelephonyDisplayInfo` see "5G". Standalone 5G reports `NR`.
- Some phones may report `LTE_CA` for carrier-aggregated LTE: those would
  also get the popup if the list lacks `LTE_CA`.

## Fix options

**Decided (Tom, 2026-11-24): option 3, the dex patch**, written as
`tools/rr3_mobile_net_dex.py` v1 ([docs/mobile-5g.md](../docs/mobile-5g.md)).


1. **Data only:** add `NR` (and `LTE_CA`, any others missing) to
   `MOBILE_INTERNET_4G_NAME_LIST` in every Android `eds/*.plist`, ship
   through the asset download. Open: which copy wins (`.depot` or
   `apk/res`), and whether the asset server can deliver `eds/` files.
2. **Lib patch:** make the two tests pass (e.g. `tbz` at `0xf7a3f0` and
   `0x14ca1b4` -> `nop`, or B return 1). Drops the "3G" block for every
   mobile connection, real 3G too.
3. **Dex patch** (`classes2.dex`, `com.firemint.realracing.Platform`):
   `getMobileDataType()` returns `"LTE"` when the subtype name is `NR` or
   `LTE_CA`, so the lib's list check passes with no lib or plist change;
   `isMobileDataAvailable()` also accepts subtypes 19 and 20 (fixes the
   side finding). Keeps real 3G blocked. Works only if the list contains
   `LTE`, which it does in all six profiles. Done with our own dex tool and signed
   by devel like every build; not Lucky Patcher, whose re-signing changes
   the player's Android id.

## Open questions

- The reporting player's phone, Android version, and whether the carrier
  runs standalone 5G.
- Which `eds/` copy the game loads first (matters only for option 1;
  today both copies are identical).

## Tools used

androguard (dex decompile and bytecode), capstone + a small ADRP/ADD
string xref scan over `.text`; scripts not kept in the repo.
