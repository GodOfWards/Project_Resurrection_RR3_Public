# EA's trackers switched off (`trackers-dex`, `trackers-manifest`, summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

RR3 still holds every SDK EA shipped: Firebase (Analytics, Crashlytics,
Performance, Remote Config, Installations, Messaging), Facebook, about ten
ad networks and more. Exodus Privacy counts 31 trackers in it. Research:
[analysis/apk-trackers.md](../analysis/apk-trackers.md) (#1015). Issue
#1193.

`tools/rr3_trackers.py` **v1** leaves the code in place, which is too risky
to remove, and stops what it collects or sends. Exodus scans class names,
so it will still list the same trackers. The change is in what runs, not
in what is inside.

Two places, both optional and independent:

- **`classes2.dex`** (`trackers-dex@v1`): only `MainActivity`, which no
  other dex tool touches.
- **`AndroidManifest.xml`** (`trackers-manifest@v1`).

No lib or game data change.

## What changes

| SDK | Before (develified) | After |
|---|---|---|
| Firebase Analytics | collection on or off by EA's consent state (`isLegalUsageEnabled()`), overriding the manifest's `false` | always off (dex `collect`); deactivated for good (manifest) |
| Crashlytics | same | always off (dex `collect`) |
| Firebase Performance | same | always off (dex `collect`); deactivated (manifest) |
| Remote Config | fetched from Google with EA's key at **every start** | not fetched (dex `remoteconfig`); the game gets "fetch failed", as when EA's project doesn't answer |
| Firebase Installations | token requested (forced refresh) at **every start** | not requested by that call (dex `installations`); the game gets an empty token, as on any failure |
| Advertising id | `AD_ID` permission declared; Analytics may collect it | permission removed; Analytics ad-id collection off |
| Privacy Sandbox ad APIs | 3 `ACCESS_ADSERVICES_*` permissions | removed |
| Firebase Messaging | token made automatically | automatic token off (EA's and Glu's push code can still ask for one) |
| Facebook | auto-init and auto-events already off (EA) | also advertiser-id collection off |
| Unity Ads | started at every launch by androidx.startup | its initializer removed (other initializers kept) |

Not covered by v1: the other ad SDKs (they need keys fetched at runtime
through Glu's ad code), EA Nimble's own tracking (undocumented flag), and
FCM token requests from EA's and Glu's push code. Tom's traffic capture
(#1015) shows whether any of these still call out.

## What the player sees

Nothing should change. Remote Config values (EA's unlock-level overrides,
`enable_rookie`, the MTX tile) aren't fetched, so the game uses its
built-in values. Our own patches never relied on Remote Config (OMP's
level check is the lib patch `nolevel`).

## Use

On a baksmali'd `classes2.dex` (with or without attest-dex, updater-dex,
log-dex and mobilenet-dex):

```
python3 tools/rr3_trackers.py check DIR        # first run: "collect: 0 of 5", both calls "original call"
python3 tools/rr3_trackers.py apply DIR        # all three parts
python3 tools/rr3_trackers.py apply DIR --parts collect,remoteconfig   # without installations
python3 tools/rr3_trackers.py apply DIR --restore
```

On the manifest (or an APK), before or after `rr3_updater_dex.py manifest`
and `rr3_app_category.py apply`:

```
python3 tools/rr3_trackers.py manifest IN OUT
python3 tools/rr3_trackers.py manifest-check OUT     # "contents: trackers-manifest@v1", exit 0
```

Then assemble `classes2.dex` (`smali a DIR -o classes2.dex`), put both
files into the APK, zipalign and sign. PC steps: build-pc.md.
Every changed line: [details/trackers-details.md](details/trackers-details.md).

**If `check` on the real folder doesn't say `collect: 0 of 5` and
`original call` twice, stop.** The test's smali is written from an
androguard reading of the develified dex, not from baksmali itself.

## Status

v1 with a test (`tools/tests/rr3_trackers_test.py`). The manifest part was
run on b57's real manifest, alone and with the updater and app-category
tools in both orders, and androguard decodes the result. **Not assembled
with smali here, in no build, not tested on a phone.** The `installations`
part is the one to leave out first if the game misbehaves: what the lib does
with that token is untraced.
