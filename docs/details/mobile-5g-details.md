# 5G counts as 4G (`mobilenet-dex`, details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../mobile-5g.md](../mobile-5g.md). Tool:
`tools/rr3_mobile_net_dex.py` v1 (issue #1062). Test:
`tools/tests/rr3_mobile_net_dex_test.py`. Research (the lib side, the
device profiles, the options not chosen):
[analysis/mobile-4g-check.md](../../analysis/mobile-4g-check.md). No lib,
manifest or game data change.

## 1. How the game decides "3G"

1. Java `NetworkStatusMonitor.getNetworkConnectivity()` reports Wi-Fi (2),
   Ethernet (6) or anything else connected as carrier (4).
2. Every ~3 s the lib (`0xcd5ae4`) calls Java
   `Platform.getMobileDataType()` = `NetworkInfo.getSubtypeName()` and
   sets a flag (`0x1f9be30`) if that name is an exact entry of
   `MOBILE_INTERNET_4G_NAME_LIST`.
3. That list comes from the device profile `eds/<profile>.plist`; in all
   six Android profiles it is `LTE` alone (`game/eds/`).
4. Opening Online Multiplayer (`0xf7a3e4`, `0x14ca1a8`): carrier and no
   flag means `GAMETEXT_ONLINE_MULTIPLAYER_REQUIRES_4G`.

So the name is the only input. The patch changes the name the lib gets,
not the lib.

## 2. The file and the two methods

Only `com/firemint/realracing/Platform.smali` in a baksmali'd
`classes2.dex`. No other PRR dex tool edits this file (attest-dex,
updater-dex and log-dex edit `GetInfo.smali` and `HttpThread.smali`).

Develified `classes2.dex`: md5 `6ede7f6afc5d315466441351585372bd`
(`game/dex/`). Listings below are baksmali 2.5.2's.

### 2.1 `getMobileDataType()` (`.registers 3`)

Before (the subtype name, or `""` when not on mobile data; `:goto_30`
logs it and returns `v0`):

```smali
    .line 1721
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()Ljava/lang/String;

    move-result-object v0

    goto :goto_30
```

After: our block sits right before the `getSubtypeName()` call.

```smali
    .line 1721
    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) report "LTE"
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v1

    const/16 v2, 0x13

    if-lt v1, v2, :prr_mobilenet_name

    const/16 v2, 0x14

    if-gt v1, v2, :prr_mobilenet_name

    const-string v0, "LTE"

    goto :goto_30

    :prr_mobilenet_name
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtypeName()Ljava/lang/String;

    move-result-object v0

    goto :goto_30
```

- `v1` held `getType()` and `v2` the constant 6; neither is read again
  before `:goto_30`, which sets `v1` anew (the StringBuilder). `v0` is
  the NetworkInfo until the string replaces it, as before.
- `const/16` because 19 and 20 don't fit `const/4` (−8..7).
- The join label (`goto_30` here) is read from the method, so another
  baksmali's label names still match.

### 2.2 `isMobileDataAvailable()` (`.registers 5`)

Before (true only for subtypes 1–15; the table's targets are all
`:pswitch_37`, where `v1` = `v2` = connected; anything else returns
`v1` = false):

```smali
    .line 1675
    :cond_2f
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v0

    packed-switch v0, :pswitch_data_3a

    goto :goto_38
```

After:

```smali
    .line 1675
    :cond_2f
    invoke-virtual {v0}, Landroid/net/NetworkInfo;->getSubtype()I

    move-result v0

    # Project Resurrection (issue #1062): NR (20) and LTE_CA (19) count like 1..15
    const/16 v3, 0x13

    if-eq v0, v3, :pswitch_37

    const/16 v3, 0x14

    if-eq v0, v3, :pswitch_37

    packed-switch v0, :pswitch_data_3a

    goto :goto_38
```

- `v3` held `getType()`; not read after the switch.
- The "true" label is the first target of the `.packed-switch 0x1`
  table. The tool refuses if the table doesn't have exactly 15 cases.
- 0 and 16–18 (`GSM`, `TD_SCDMA`, `IWLAN`) still return false, as
  before. Only 19 and 20 are added.

## 3. Assembled bytecode (checked 2026-11-24)

The patched folder of the real `classes2.dex` assembled with smali 2.5.2
(8,503,456 bytes, md5 `9c5c520e6700952f8f020ddb11c0766d`; any other
build's dex differs). Read back with androguard:

```
getMobileDataType
  0052 invoke-virtual v0, NetworkInfo->getSubtype()I
  0058 move-result v1
  005a const/16 v2, 19
  005e if-lt v1, v2, +9      -> 0070 getSubtypeName()
  0062 const/16 v2, 20
  0066 if-gt v1, v2, +5      -> 0070
  006a const-string v0, "LTE"
  006e goto +8               -> 007e (StringBuilder log, return v0)
  0070 invoke-virtual v0, NetworkInfo->getSubtypeName()
  0076 move-result-object v0
  0078 goto +3               -> 007e
isMobileDataAvailable
  005e invoke-virtual v0, NetworkInfo->getSubtype()I
  0064 move-result v0
  0066 const/16 v3, 19
  006a if-eq v0, v3, +10     -> 007e move v1, v2 (true)
  006e const/16 v3, 20
  0072 if-eq v0, v3, +6      -> 007e
  0076 packed-switch v0      (1..15 -> 007e)
  007c goto +2               -> 0080 return v1 (false)
```

Also applied to `classes2-sig.dex` and to `classes2-attest.dex` after
`rr3_log_dex.py` (contents `sig-label, attest-dex@v1, log-dex@v2`), and
that folder assembled.

## 4. The tool

- `check DIR`: whether each method has our lines; contents
  `mobilenet-dex@v1`, `mobilenet-dex(incomplete)` (one of the two) or `-`.
- `apply DIR`: adds what is missing; a second run changes nothing.
- `apply DIR --restore`: removes both; byte for byte in a folder this
  tool patched.
- Our lines are matched by their instructions, with the comment optional
  and any label name. So after a smali/baksmali round trip (comments
  dropped, labels renamed by offset) a patched dex is still recognised,
  not patched twice, and can be restored.
- Register names must be the develified ones (`v0`, `v1`, `v2`, `v3`) or
  nothing is written.
- CRLF files (baksmali on Windows) are read as LF and written back with
  CRLF.

## 5. Android facts this relies on (not checked on a device)

- `NetworkInfo.getSubtype()` = `TelephonyManager` network type:
  `NETWORK_TYPE_LTE` 13, `NETWORK_TYPE_LTE_CA` 19 (hidden constant),
  `NETWORK_TYPE_NR` 20 (Android 10+). `getSubtypeName()` is that type's
  name.
- On 5G on a 4G core, `NetworkInfo` reports 13 (`LTE`); only apps reading
  `TelephonyDisplayInfo` see "5G". Those players were never blocked.

## 6. Testing

- `python3 tools/tests/rr3_mobile_net_dex_test.py`: 21 checks on a
  made-up folder with the two methods exactly as baksmali 2.5.2 writes
  them from the develified dex (§2).
- In game: needs a phone that reports `NR` (standalone 5G). Before: OMP on
  mobile data shows the "3G" popup. After: OMP opens. On `LTE` nothing
  changes.
