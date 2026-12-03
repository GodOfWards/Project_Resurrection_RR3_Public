# Large screens: mark RR3 as a game (`app-category`, summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

On **Android 16 and 17**, an unfolded foldable or a large tablet can leave
RR3 stuck on the EA splash forever. The same phone folded, or in split
screen, plays normally. Issue #923 (first seen on a Galaxy Z Fold 7, One
UI 9 / Android 17).

`tools/rr3_app_category.py` **v1** (`app-category@v1`) adds one attribute to
the APK's `AndroidManifest.xml`:

```xml
<application ... android:appCategory="game">
```

Nothing else changes: same lib, same dex, same permissions, RR3 14.0.1,
and the target is still API 36.

## Why

- RR3 asks Android for a fixed landscape window that can't be resized:
  `screenOrientation="sensorLandscape"` and `resizeableActivity="false"`
  in its manifest. It targets API 36.
- From Android 16, for apps that target API 36, Android **ignores** those
  requests on large screens (smallest width 600dp or more: tablets,
  unfolded foldables). The app gets whatever window the screen gives it, in
  any orientation. Smaller screens keep the old rules.
- **Games are exempt**, but only by `android:appCategory="game"`. RR3
  has only the older `android:isGame`, so Android doesn't treat it as one.
- So, on a Fold 7:
  - **unfolded:** RR3 gets a nearly square 2184x1968 window it was never
    built for and stays on the splash;
  - **folded** (2520x1080, a phone-size screen): it keeps landscape and
    runs.

Google's pages:
[Android 16 behavior changes](https://developer.android.com/about/versions/16/behavior-changes-16),
[Android 17: restrictions ignored](https://developer.android.com/about/versions/17/changes/ff-restrictions-ignored).

## Until a build has it (players)

- Set the per-app aspect ratio to **16:9**:
  - Samsung (One UI 9): **Settings → Display → Aspect ratio → Real Racing 3
    → 16:9** (the choices are App default, Full screen, 4:3 and 16:9).
  - Other phones: search Settings for "aspect ratio".

  Then force-stop the game and open it again.
  - **16:9 fixed it** on the Fold 7 in #923 (One UI 9 / Android 17). It had
    been on **Full screen**, and the game hung only when the unfolded phone
    was held upright (a portrait window).
  - **App default** is untested.
- Or hold the phone sideways when unfolded, play folded, or use split screen.

## Using the tool

```sh
python3 tools/rr3_app_category.py check develified.apk     # appCategory: none
unzip -o -j develified.apk AndroidManifest.xml -d m/
python3 tools/rr3_updater_dex.py manifest m/AndroidManifest.xml m/AndroidManifest.xml   # if the build has the updater
python3 tools/rr3_app_category.py apply m/AndroidManifest.xml m/AndroidManifest.xml
python3 tools/rr3_app_category.py check m/AndroidManifest.xml  # appCategory: game, state: updater + app-category
```

Then put `AndroidManifest.xml` back into the APK, zipalign and sign. Devel
signs every APK we hand out. The updater's manifest step and this one
can run in either order.

- **Not a lib patch:** `rr3_build.py patches` reads the lib and can't see
  it. A build's `tables/builds.csv` row names `app-category@v1` by hand,
  as for updater-dex.
- **No `--restore`:** keep the APK's original manifest.

## Status

v1 with a test (`tools/tests/rr3_app_category_test.py`). The test uses
made-up manifests; it also runs on a real one when `RR3_MANIFEST` points at
it. It passed on the manifest of the APK installed on Tom's phone, which
has the updater's permissions (2026-11-18). **In no build, not tested on a
phone.**

Untested assumptions:
- that `appCategory="game"` makes Android 16/17 respect RR3's landscape
  lock again on large screens;
- that nothing else changes. Android also uses the category for battery
  and data-usage grouping and game features (Game Mode, Game Dashboard;
  Samsung's Game Booster may already treat RR3 as a game through
  `isGame`).

In-game test (#259 once a build has it): Fold or large tablet on Android
16+, launched unfolded, plus folding and unfolding in the menu and in a
race, plus an ordinary phone (no change). On the phone, `dumpsys package
com.ea.games.r3_row` should show the game category.

Every byte: [details/app-category-details.md](details/app-category-details.md).
