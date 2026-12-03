# EA's trackers switched off: every change (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../trackers.md](../trackers.md). Tool: `tools/rr3_trackers.py` v1
(issue #1193). Research: [analysis/apk-trackers.md](../../analysis/apk-trackers.md).

## 1. What EA's code does (develified `classes2.dex`)

Read with androguard 4.1 from `game/dex/classes2.dex` (2026-11-27). Only
`com.firemint.realracing.MainActivity` calls these (searched across all
five dex files, Google's own packages excluded):

| Method | Registers | Call | Argument |
|---|---|---|---|
| `CheckInitialiseCrashlytics(Z)V` | 3 (p0 = v1, p1 = v2) | `FirebaseCrashlytics.setCrashlyticsCollectionEnabled(Z)` | `p1` |
| `onCreate(Landroid/os/Bundle;)V` | 16 (p0 = v14, p1 = v15) | `FirebaseAnalytics.setAnalyticsCollectionEnabled(Z)` | `v0` = `isLegalUsageEnabled()` |
| | | `FirebasePerformance.setPerformanceCollectionEnabled(Z)` | `v0` = `isLegalUsageEnabled()` |
| | | `FirebaseRemoteConfig.fetchAndActivate()` → `MainActivity$7` | |
| | | `FirebaseInstallations.getToken(true)` → `MainActivity$8` | `v3` |
| `OnLegalOptOutChanged(Z)V` | 4 (p0 = v2, p1 = v3) | `setAnalyticsCollectionEnabled`, `setPerformanceCollectionEnabled` | `p1` |

`onCreate` also calls `CheckInitialiseCrashlytics(isLegalUsageEnabled())`.

The listeners already handle failure:

- `MainActivity$7.onComplete(Task)`: `isSuccessful()` ? `onFirebaseRemoteConfigFetched(true)` : `onFirebaseRemoteConfigFetched(false)`.
- `MainActivity$8.onComplete(Task)`: success with a result → `onFirebaseAuthTokenFetched(token)`, else `onFirebaseAuthTokenFetched("")`.

`com.google.android.gms.tasks.Tasks.forException(Exception)` is in
`classes3.dex`. `classes2.dex` uses 60,228 of 65,536 method references; v1
adds three (`UnsupportedOperationException.<init>()`,
`IllegalStateException.<init>()`, `Tasks.forException`).

EA's push code also calls `FirebaseMessaging.getToken()`
(`ea.eadp.pushnotification.services.AndroidPushService$2`,
`glu.plugins.gluanalytics.GluFirebase.fetchDeviceToken`). v1 leaves those calls alone.

## 2. `classes2.dex` changes (`MainActivity.smali` only)

### Part `collect`

Before each of the 5 setter calls, one line, with the register the call
passes:

```smali
    # Project Resurrection (issue #1193): collection off
    const/16 p1, 0x0

    invoke-virtual {v0, p1}, Lcom/google/firebase/crashlytics/FirebaseCrashlytics;->setCrashlyticsCollectionEnabled(Z)V
```

That's `p1` in `CheckInitialiseCrashlytics` and `OnLegalOptOutChanged`,
and `v0` in `onCreate`. Overwriting is safe at each site: in
`OnLegalOptOutChanged`, `p1` is read only by the two setters after the
first one; in `onCreate`, `v0` is set again before its next read.
`const/16` takes any register up to v255.

### Part `remoteconfig`

```smali
    invoke-virtual {p1}, Lcom/google/firebase/remoteconfig/FirebaseRemoteConfig;->fetchAndActivate()Lcom/google/android/gms/tasks/Task;

    move-result-object p1
```

becomes

```smali
    # Project Resurrection (issue #1193): no Remote Config fetch; the listener gets a failed task
    # was: invoke-virtual {p1}, Lcom/google/firebase/remoteconfig/FirebaseRemoteConfig;->fetchAndActivate()Lcom/google/android/gms/tasks/Task;
    new-instance p1, Ljava/lang/UnsupportedOperationException;

    invoke-direct {p1}, Ljava/lang/UnsupportedOperationException;-><init>()V

    invoke-static {p1}, Lcom/google/android/gms/tasks/Tasks;->forException(Ljava/lang/Exception;)Lcom/google/android/gms/tasks/Task;

    move-result-object p1
```

The `addOnCompleteListener(this, new MainActivity$7(this))` after it is
unchanged. It runs on the failed task, so the lib gets
`onFirebaseRemoteConfigFetched(false)`. `getInstance()` and
`setConfigSettingsAsync()` stay; they make no request.

### Part `installations`

Same shape:

```smali
    invoke-virtual {p1, v3}, Lcom/google/firebase/installations/FirebaseInstallations;->getToken(Z)Lcom/google/android/gms/tasks/Task;
```

is replaced by a failed task with `IllegalStateException`. Each part uses
its own exception class, so the two blocks can be told apart after a round
trip. `MainActivity$8` then gives the lib `""`.

### Recognising and restoring

- `check` and a second `apply` find our code by its instructions; the
  comments are optional. So a smali/baksmali round trip is still read
  correctly.
- `--restore` of `collect` removes the `const/16` lines, with or without
  the comments.
- `--restore` of `remoteconfig` and `installations` rebuilds the call from
  the `# was:` line. Without that line it refuses: start again from the
  develified dex.
- Refused, nothing written:
  - `MainActivity.smali` missing;
  - a part with nothing to change;
  - a call found more than once;
  - an unknown part.
- CRLF files (baksmali on Windows) keep CRLF.

## 3. `AndroidManifest.xml` changes (binary XML)

Read from b57's manifest (md5 `3441fc1b220543b49905e698d66d2221`, UTF-16
pool, 365 strings, 57 resource-mapped).

Removed (start and end tag; none has children):

| Element | Parent |
|---|---|
| `<uses-permission android:name="com.google.android.gms.permission.AD_ID"/>` | `<manifest>` |
| `<uses-permission android:name="android.permission.ACCESS_ADSERVICES_ATTRIBUTION"/>` | `<manifest>` |
| `<uses-permission android:name="android.permission.ACCESS_ADSERVICES_TOPICS"/>` | `<manifest>` |
| `<uses-permission android:name="android.permission.ACCESS_ADSERVICES_AD_ID"/>` | `<manifest>` |
| `<meta-data android:name="com.unity3d.services.core.configuration.AdsSdkInitializer" android:value="androidx.startup"/>` | `<provider androidx.startup.InitializationProvider>` |

Removing an initializer's `<meta-data>` is androidx.startup's documented way
to switch off one initializer (in Gradle it is `tools:node="remove"`). The
provider and its other entries stay.

Added under `<application>`, right after the last `firebase_*`
`<meta-data>` (develified: `firebase_performance_logcat_enabled`):

```xml
<meta-data android:name="firebase_analytics_collection_deactivated" android:value="true"/>
<meta-data android:name="firebase_performance_collection_deactivated" android:value="true"/>
<meta-data android:name="google_analytics_adid_collection_enabled" android:value="false"/>
<meta-data android:name="firebase_messaging_auto_init_enabled" android:value="false"/>
<meta-data android:name="com.facebook.sdk.AdvertiserIDCollectionEnabled" android:value="false"/>
```

- **How each tag is written:** a copy of EA's own
  `firebase_analytics_collection_enabled` tag (2 attributes: `name`, a
  string; `value`, typed boolean `0x12` with data `0` or `0xFFFFFFFF`).
  Only the name's string index (raw and data) and the value are changed.
- **Strings:** the 5 names are appended to the end of the string pool. The
  resource map and every existing string keep their index.
- **A flag already present** with the other value is set in place.
- **No tag to copy:** the tool refuses.
- **No `--restore`:** keep the original manifest.

Sources for the flags (#1193, `analysis/apk-trackers.md` §8):
- Firebase Analytics `firebase_analytics_collection_deactivated` and
  `google_analytics_adid_collection_enabled`: Firebase's "Configure data
  collection" page (verified).
- `firebase_messaging_auto_init_enabled`: FCM Android client page
  (verified).
- `firebase_performance_collection_deactivated`: Performance Monitoring's
  "disable" page (from memory, not re-read).
- `com.facebook.sdk.AdvertiserIDCollectionEnabled`: Meta's App Events page
  (verified).

**b57 result:** md5 `15b8d683a365ee6f6bfe86ebbcb2d51b`, 64,228 bytes.
androguard's AXMLPrinter decodes it as valid. The decoded XML differs from
the original only by the lines above.

**With the other manifest tools:** two orders were run.
- `rr3_updater_dex.py manifest` → `rr3_app_category.py apply` →
  `rr3_trackers.py manifest`: md5 `4528426f…`.
- `rr3_trackers.py manifest` → updater → app-category: md5 `e16a6352…`.

The md5s differ, because the string order differs. The decoded XML is the
same, and each tool's check reads its own change.

## 4. Test

`tools/tests/rr3_trackers_test.py`:
- **dex:** a made-up `MainActivity.smali` (the three methods, written in
  baksmali's form from the androguard reading).
- **manifest:** made-up develified-shaped manifests (UTF-8 and UTF-16),
  and a real manifest or APK given in `RR3_MANIFEST` (run on b57,
  2026-11-27).

The cases are listed at the top of the test.

## 5. Not checked

- Assembling with smali 2.5.2: not done here. Downloading the jar was not
  allowed in this session.
- The real baksmali text of `MainActivity`. The regexes match on
  instruction lines with any register; `check` on the real folder must
  report 5 switches and both calls.
- On a phone:
  - the game starts and plays without Remote Config and the Installations
    token;
  - Android accepts the manifest;
  - the capture shows no request to `firebaseremoteconfig`,
    `firebaseinstallations` (from onCreate) or `app-measurement.com`.
- What the lib does with the Installations token (`onFirebaseAuthTokenFetched`).
