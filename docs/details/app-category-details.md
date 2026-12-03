# Large screens: mark RR3 as a game (`app-category`, details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../app-category.md](../app-category.md). Issue #923. Tool:
`tools/rr3_app_category.py` v1. Test: `tools/tests/rr3_app_category_test.py`.

## 0. Status

| What | Status |
|---|---|
| Cause: Android 16+ ignores RR3's orientation/resizability on sw ≥ 600dp because RR3 targets API 36 and has no `appCategory` | Strong lead from the manifest and Google's docs; matches the Fold 7 report (unfolded hangs, folded and split screen work). Not proven on a phone |
| GUI resolution choice as the cause | Ruled out (lib and dex read; [analysis/asset-zips.md](../../analysis/asset-zips.md), "How the game picks the menu-art size") |
| Tool v1 writes the attribute; the result decodes the same apart from it; works with the updater's manifest step in either order | Test on made-up manifests (UTF-8 and UTF-16 pools); also decoded with androguard's `AXMLPrinter` |
| On real manifests | Passed 2026-11-18 (`RR3_MANIFEST=… tools/tests/rr3_app_category_test.py`, all three cases): (1) the APK installed on Tom's phone (APK md5 `ff977aae7eefb599d8147b9133a52032`; manifest 64,068 bytes, md5 `8c06d900a690abd562993bbbfdefa6c9`, with the updater's permissions). `apply` gives 64,124 bytes, md5 `134b6eabe73b233884921732f88bfa9f`. (2) An older manifest without the updater's permissions (63,696 bytes, md5 `3441fc1b220543b49905e698d66d2221`). `apply` gives md5 `9591840b45d8d69692d758beceae827c`; decoded with androguard, the only difference is `android:appCategory="0"` between `roundIcon` and `appComponentFactory`. |
| Installs and fixes the hang on a Fold or tablet | Untested (in no build) |

## 1. RR3's manifest (b57-stable, installed APK, `aapt dump`, 2026-11-18)

- `uses-sdk`: `minSdkVersion` 26, `targetSdkVersion` 36; compileSdk 36.
- `<application>`: `screenOrientation` 6 (`sensorLandscape`),
  `resizeableActivity` false, `isGame` true, **no `appCategory`**, no
  `PROPERTY_COMPAT_ALLOW_RESTRICTED_RESIZABILITY` property.
- `UnpackAssetsActivity` (launcher) and `MainActivity`: `launchMode` 2
  (`singleTask`), `screenOrientation` 6, `configChanges` 0xeb0 (keyboard,
  keyboardHidden, orientation, uiMode, screenSize, smallestScreenSize; not
  screenLayout or density).
- On the Java side, `Platform.getScreenWidth/Height` read
  `getCurrentWindowMetrics()` (the window, API 30+), and
  `MainActivity.onConfigurationChanged` only calls `super`. The game sees a
  new size only through `GLRenderer.onSurfaceChanged` →
  `MainActivity.OnViewChanged` → `onViewChangedJNI`.

## 2. The attribute

`android:appCategory`: resource id **0x01010545** (`android.R.attr.appCategory`,
API 26), an enum. Values: game 0, audio 1, video 2, image 3, social 4,
news 5, maps 6, productivity 7, accessibility 8. v1 writes one attribute
entry (20 bytes):

| Offset | Field | Value |
|---|---|---|
| +0 | namespace (string index) | the android namespace URI |
| +4 | name (string index) | `appCategory`, at index n (below) |
| +8 | raw value | -1 (none) |
| +12 | typed value size | 8 |
| +14 | res0 | 0 |
| +15 | data type | 0x10 (`TYPE_INT_DEC`) |
| +16 | data | 0 (game) |

## 3. Binary XML edits

The file is one XML chunk (type 0x0003): the string pool (0x0001), the
resource map (0x0180), then namespace (0x0100/0x0101), element (0x0102 start,
0x0103 end) and text (0x0104) chunks.

1. **Why a plain append doesn't work.** Android matches attributes by
   resource id. An attribute name's id is `resourceMap[name index]`, so the
   name must have an index **below the map's length**. A string appended at
   the end of the pool (as `rr3_updater_dex.py` does for permission
   values) has no id.
2. **String pool.** n = number of ids in the resource map. `appCategory`
   is inserted at index n:
   - the offset table gets a new entry at position n, pointing at the end
     of the string data;
   - the new string's bytes go there, in the pool's own encoding (UTF-8 or
     UTF-16);
   - the data is padded to 4 bytes, and the count, strings start and chunk
     size are updated.

   Existing strings keep their bytes. Pools with styles are refused.
3. **Resource map.** 0x01010545 appended (chunk size +4), so
   `map[n] = 0x01010545`.
4. **String references.** Every index ≥ n moves up by one. That covers:
   - namespace chunks (prefix, URI) and the comment field of every node;
   - start and end tags (namespace, name);
   - each attribute's namespace, name and raw value, and its data when the
     type is `TYPE_STRING` (0x03);
   - text chunks (text, and data when the type is string).

   -1 ("none") stays.
5. **The attribute.** It goes into `<application>` before the first
   attribute whose id is larger than 0x01010545, or that has no id. In
   RR3's manifest that's after `roundIcon` (0x0101052c) and before
   `appComponentFactory` (0x0101057a). The start tag's size grows by 20 and
   its attribute count by 1. Its id/class/style attribute positions
   (1-based, offsets +30/+32/+34 of the tag) grow by one when they point at
   or after the insert.
6. **XML chunk size** updated.
7. **Check after writing.** `verify()` decodes both files to text (each
   element, namespace and attribute by name, id and value). The output must
   equal the input apart from the one new attribute, and must read back
   `appCategory = game`.

Refused (nothing written):
- a pool with styles;
- not exactly one `<application>`;
- no android namespace;
- the pool and map not at the start;
- an `appCategory` other than game.

Already `game`: written unchanged.

## 4. With the updater's manifest step (#743)

`rr3_updater_dex.py manifest` appends two `<uses-permission>` elements and
their strings at the end of the pool. Either order works:
- **updater first:** its strings are above n, so they move up by one with
  everything else;
- **app-category first:** the updater appends after it.

Both orders decode the same (test case 2/3), and the updater's
`manifest-check` passes on both. `rr3_app_category.py check` reports
`plain`, `updater only`, `app-category only` or `updater + app-category`.

## 5. Test

`python3 tools/tests/rr3_app_category_test.py` builds manifests shaped like
RR3's, in both string encodings:
- a resource map;
- `uses-sdk`;
- a `uses-permission` with `maxSdkVersion`;
- `<application>` with reference, string, int and bool attributes on both
  sides of 0x01010545, and an id-less `isGame`;
- a comment;
- `<activity>` with a text chunk.

It checks every point above, the four `check` states, the refusals, and
the CLI on an APK and on a file. With `RR3_MANIFEST` set to a real binary
manifest or APK, it runs the apply cases on that too.

## 6. Sources

- [Android 16 behavior changes (apps targeting 16)](https://developer.android.com/about/versions/16/behavior-changes-16):
  orientation, resizability and aspect ratio ignored on sw ≥ 600dp; games
  exempt by `android:appCategory`.
- [Android 17: restrictions ignored](https://developer.android.com/about/versions/17/changes/ff-restrictions-ignored)
  and [the Android 17 blog post](https://android-developers.googleblog.com/2026/02/prepare-your-app-for-resizability-and.html):
  the opt-out goes away for apps targeting API 37; the game exemption stays.
