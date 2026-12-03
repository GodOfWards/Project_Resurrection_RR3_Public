# EA's SDK trackers in the APK: what is inside, what can still start (research, 2026-11-27)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A player asked whether any of the 31 trackers Exodus Privacy lists for RR3
14.0.1 are still active (#1015, comment of 2026-11-27). This note is the
**static side**: what the manifest, resources and dex hold, which SDK code
EA's own code starts, and which documented switches turn each SDK off.
Tom's traffic capture (A15, PCAPdroid) will show what really goes out.
**Every "live / starts / sends" statement below is inferred until that
capture.** Nothing here was run on a phone. No request used EA's keys.

## Short answer

- **Nothing was removed; our APK holds every EA SDK.** `classes.dex`,
  `classes3–5.dex` are byte-identical to develified's; `classes2.dex` is
  develified's plus our `com.prr` code. So Exodus would list the same
  trackers for every PRR build, b57 to b62.
- **Firebase starts at every launch, whatever the player chose.**
  `MainActivity.onCreate` calls Remote Config `fetchAndActivate()` and
  `FirebaseInstallations.getToken(true)` unconditionally. Both go to
  Google with EA's API key. Google is up. Whether EA's Firebase project
  `api-project-1056053393768` still exists is **unknown**: it can't be
  checked publicly without EA's key.
- **The manifest's "collection off" flags don't hold.** EA ships
  `firebase_analytics_collection_enabled`, `…crashlytics…` and
  `…performance…` set to `false`, but `onCreate` then calls
  `setAnalyticsCollectionEnabled`, `setCrashlyticsCollectionEnabled` and
  `setPerformanceCollectionEnabled` with the lib's
  `isLegalUsageEnabled()` (EA's consent state), which overrides them.
- **Facebook is already mostly off by EA's own manifest**
  (`AutoInitEnabled=false`, `AutoLogAppEventsEnabled=false`).
  `FacebookSdk.sdkInitialize` still runs at every start (`CC_Activity.onCreate`).
- **The ad networks need keys the APK doesn't hold** (no AppLovin SDK key,
  no ironSource app key). They are started by Glu's ad code with a config
  from Glu or EA servers. One exception: **Unity Ads' androidx.startup
  initializer runs at every start**.
- **EA and Glu host names still resolve** (Nimble director
  `syn-dir.sn.eamobile.com`, EA telemetry `ping1.tnt-ea.com`, Glu's
  `centech`, `gluops`, `revtech` hosts, `ea-mct-live.com`). Only
  `0037-connect.cloudcell.com` is gone (NXDOMAIN). A name that resolves
  doesn't mean the service still answers RR3, but **"EA's back ends are
  shut down" is not something DNS confirms**. It is an assumption.
- **The advertising id permission is declared** (`com.google.android.gms.permission.AD_ID`),
  and 14 methods in the dex read the advertising id, including EA's Nimble and
  Cloudcell.

## 1. What was read

| File | Source | md5 |
|---|---|---|
| `rr3-b57.apk`, current public stable, devel-signed | `https://rr3-apk.example.org/rr3-b57.apk` (downloaded 2026-11-27) | `af5bcf17823912c32a14188ea23a18ba` (= `tables/builds.csv` b57 `apk_md5`) |
| its `AndroidManifest.xml` | inside the APK | `3441fc1b220543b49905e698d66d2221` |
| its `network_security_config.xml` | inside the APK | `e0f222fb…` (`rr3_cleartext.py` v1) |
| develified lib `game/develified-libRealRacing3.so.gz` | repo | strings, JNI symbols, 3 functions |

Why b57: b62 isn't devel-signed yet, and its own-key APK is only on Tom's PC;
b58–b60 are gone from devel's site (404). The SDK content is the same:
- b62's manifest (`134b6eab…`, builds.csv) is develified's plus the updater
  permissions and `appCategory`. No SDK entry changed.
- b62's dex files differ only in our `com.prr` code.
- b62's network config differs (§4).

Tools: androguard 4 (manifest, `resources.arsc`, dex cross-references),
capstone (lib). Exodus's report
(`reports.exodus-privacy.eu.org/en/reports/com.ea.games.r3_row/latest/`)
**could not be fetched**: HTTP 503 twice through the web fetcher, and the
proxy closed the connection from the container. The Wayback copy is blocked
here. §5 maps the SDKs to tracker names, but not against the real list of 31.

## 2. Manifest

`com.ea.games.r3_row`, versionCode 14001, 14.0.1, minSdk 26, targetSdk 36.

### Permissions (26)

Tracking-related, **bold** = advertising:
- **`com.google.android.gms.permission.AD_ID`**: lets Play services hand out
  the advertising id.
- **`android.permission.ACCESS_ADSERVICES_AD_ID`**, **`ACCESS_ADSERVICES_ATTRIBUTION`**,
  **`ACCESS_ADSERVICES_TOPICS`**: Android Privacy Sandbox ad APIs; `res/xml/gma_ad_services_config.xml`
  and `ga_ad_services_config.xml` allow every SDK in the app to use
  attribution and topics.
- `BIND_GET_INSTALL_REFERRER_SERVICE` (both spellings): Play install referrer.
- `com.applovin.array.apphub.permission.BIND_APPHUB_SERVICE`: AppLovin
  Array (Digital Turbine–style app hub).
- `com.google.android.c2dm.permission.RECEIVE`: push (FCM).

Others: `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_WIFI_STATE`,
`POST_NOTIFICATIONS`, `RECEIVE_BOOT_COMPLETED`, `SCHEDULE_EXACT_ALARM`,
`VIBRATE`, `FOREGROUND_SERVICE`, `CAMERA` (ARCore), `USE_BIOMETRIC`,
`USE_FINGERPRINT`, `USE_CREDENTIALS`, `com.android.vending.BILLING`,
`READ_GSERVICES` (≤ API 22), `WAKE_LOCK` (≤ 25), storage (≤ 23),
`com.ea.games.r3_row.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`.
b58 and later add `REQUEST_INSTALL_PACKAGES` and
`UPDATE_PACKAGES_WITHOUT_USER_ACTION` (our updater).

### SDK `<meta-data>`

| Name | Value | Meaning |
|---|---|---|
| `firebase_analytics_collection_enabled` | `false` | off until code turns it on; **EA's code does** (§3) |
| `firebase_crashlytics_collection_enabled` | `false` | same |
| `firebase_performance_collection_enabled` | `false` | same |
| `firebase_performance_logcat_enabled` | `false` | |
| `com.facebook.sdk.AutoInitEnabled` | `false` | no automatic Facebook init |
| `com.facebook.sdk.AutoLogAppEventsEnabled` | `false` | no automatic app events |
| `com.facebook.sdk.ApplicationId` | `@string/fb_app_id` | §6 |
| `com.facebook.sdk.ClientToken` | `@string/facebook_client_token` | §6 (masked) |
| `com.google.android.gms.ads.APPLICATION_ID` | `ca-app-pub-9518260973309814~6662120154` | AdMob / Ad Manager app id |
| `com.google.android.gms.ads.AD_MANAGER_APP` | `true` | |
| `com.google.android.gms.ads.DELAY_APP_MEASUREMENT_INIT` | `true` | AdMob doesn't start measurement at launch |
| `com.google.android.gms.games.APP_ID` | `@string/app_id` = `1056053393768` | Play Games |
| `com.ea.nimble.configuration` | `live` | EA's live Synergy director |
| `com.ea.nimble.tracking.defaultEnable` | `@string/nimble_trackingEnableFlag` = `enable` | Nimble tracking on by default |
| `com.ea.nimble.mtx.reportingEnabled` | `true` | purchase reporting |
| `com.ea.nimble.pushtng.auth.api.key` / `.secret` | `@string/nimble_api_key_live` / `…secret_live` | §6 (masked) |
| `android.webkit.WebView.EnableSafeBrowsing` | `true` | |
| `com.google.firebase.components:*` | 17 registrars | Perf, Messaging, Crashlytics (+NDK), Remote Config, Analytics connector, Sessions, Installations, ABT, Data transport |

Not present: `firebase_analytics_collection_deactivated`,
`firebase_messaging_auto_init_enabled`,
`google_analytics_adid_collection_enabled`,
`com.facebook.sdk.AdvertiserIDCollectionEnabled`, `applovin.sdk.key`.

### Providers, services, receivers that start without a call

Content providers run at process start, before any activity:

| Provider | SDK | Starts what |
|---|---|---|
| `com.google.firebase.provider.FirebaseInitProvider` | Firebase | `FirebaseApp` from `google_app_id` etc. |
| `com.facebook.internal.FacebookInitProvider` | Facebook | SDK setup; auto-init is off (above) |
| `com.google.android.gms.ads.MobileAdsInitProvider` | AdMob | reads the app id |
| `com.applovin.sdk.AppLovinInitProvider` | AppLovin | needs `applovin.sdk.key`, which is absent (the SDK's own message: "Unable to find AppLovin SDK key…") |
| `com.facebook.ads.AudienceNetworkContentProvider` | Audience Network | |
| `com.ironsource.lifecycle.IronsourceLifecycleProvider` | ironSource | lifecycle tracking only |
| `com.google.android.gms.games.provider.PlayGamesInitProvider` | Play Games | |
| `androidx.startup.InitializationProvider` | AndroidX | includes **`com.unity3d.services.core.configuration.AdsSdkInitializer`** (Unity Ads), WorkManager, lifecycle |

Background: `AppMeasurementService` / `JobService` / `Receiver` (Google
Analytics for Firebase), `FirebaseMessagingService`,
`FirebaseInstanceIdReceiver`, `SessionLifecycleService` (Firebase
Sessions), `TransportBackendDiscovery` + `JobInfoSchedulerService`
(Google data transport, which carries Crashlytics/Firelog uploads), EA's
`ReferrerReceiver`, `NimblePushTNG*`, `RRPushService`, Vungle's
`NetworkProviderReceiver`, Mintegral's `NetWorkChangeReceiver`.

## 3. What EA's code starts (dex cross-references)

Callers of each SDK's entry points, outside the SDK's own package.
`classes2.dex`, develified:

| Call | Called from | When |
|---|---|---|
| `FirebaseRemoteConfig.fetchAndActivate()` (min. interval 3600 s) | `MainActivity.onCreate` | **every start, unconditional** |
| `FirebaseInstallations.getToken(true)` (forced refresh) | `MainActivity.onCreate` → `onFirebaseAuthTokenFetched` (lib) | **every start, unconditional** |
| `FirebaseAnalytics.setAnalyticsCollectionEnabled(isLegalUsageEnabled())` | `MainActivity.onCreate`, `OnLegalOptOutChanged` | every start |
| `FirebaseCrashlytics.setCrashlyticsCollectionEnabled(isLegalUsageEnabled())` | `MainActivity.CheckInitialiseCrashlytics` (from `onCreate`) | every start |
| `FirebasePerformance.setPerformanceCollectionEnabled(isLegalUsageEnabled())` | `MainActivity.onCreate` | every start |
| `FirebaseAnalytics.logEvent` | `Platform.addAnalyticsLogEvent`, `addLevelAnalyticsLogEvent` (from the lib), `GluFirebase` | when the lib logs |
| `FirebaseCrashlytics` log/keys | `Platform.addCrashlyticsLogEvent`, `setCrashlytics*` | when the lib logs |
| `FirebaseMessaging.getToken()` | `ea.eadp…AndroidPushService`, `GluFirebase.fetchDeviceToken` | push set-up |
| `FirebaseApp.initializeApp` | `nimble.pushtng.PushNotificationImpl.setup`, `GluFirebase.initialize` | |
| `FacebookSdk.sdkInitialize` | `cloudcellapi.CC_Activity.onCreate` (if not yet initialized) | **every start** |
| `FacebookSdk.setAutoInitEnabled(true)` + `fullyInitialize()` | `cloudcellapi.FacebookWorker.setAutoInitEnabled` | no caller outside `cloudcellapi` in the dex; the name isn't in the lib's strings. Likely unused (not traced) |
| `AppLovinSdk.initializeSdk` | `csdk.gluads.max.EAMax$2` | Glu ads |
| `IronSource.init` | `csdk.gluads.ironsource.EAIronSource$1` | Glu ads |
| `Tapjoy.connect` | `csdk.gluads.GluAdsFactory$8` | Glu ads |
| `MobileAds.initialize`, `UnityAds.initialize`, `VungleAds.init` | AppLovin / ironSource mediation adapters | after AppLovin or ironSource start |
| `Singular.init(key, secret)` | `Platform.InitialiseSingular` (JNI, lib's `RR3SingularManager`) | lib decides; key not in the APK resources |
| `Helpshift.install` | `csdk.glucustomersupport.impl.GluHelpshift` | Glu customer support |
| `AdvertisingIdClient.getAdvertisingIdInfo` | `ea.nimble.ApplicationEnvironmentImpl`, `cloudcellapi.util.GetInfo`, `glu…AnalyticsData`, `gluads…Common.getGAID`, Google measurement, AdMob, AppLovin, Facebook ads, Fyber, Mintegral, Tapjoy, Vungle | |

**`isLegalUsageEnabled()`** (lib `0x12b3d00`,
`Java_com_firemint_realracing_MainActivity_isLegalUsageEnabled`): a
virtual call (`vtable+0x90`) on a global object (`[[0x1f6dac8]]`); it
returns `false` while that object is null. Which object, and what it
returns after EA's consent flow (strings `LegalOptOut`,
`ADS_CONSENT_ACCEPTED`, `CCPA_OPT_OUT`), was **not traced**. So whether
Analytics, Crashlytics and Performance are on for a given player is
unknown. Remote Config and Installations don't depend on it.

**Remote Config is read by the game.** The lib logs and uses
`override_client_unlock_levels`, `omp_unlock_level_override`,
`wtt_championship_unlock_level_override`, `race_teams_unlock_level_override`,
`exclusive_series_unlock_level_override`, `enable_rookie`, the A/B test id
and the MTX tile and ad-feature values (also in
[online-multiplayer.md](online-multiplayer.md), "which we don't serve").
If EA's project still answers, EA's values still reach the game.

## 4. Network security config

- **b57–b61** (`rr3_cleartext.py` v1): `<base-config cleartextTrafficPermitted="true">`,
  system CAs. Every SDK can use http or https to any host.
- **b62** (`rr3_cleartext.py` v2): base config `cleartextTrafficPermitted="false"`
  with system CAs; `servers.example.org` trusts only our CA
  (`@raw/keep_arcore`). SDKs still reach Google, Meta and ad hosts over
  https. Plain http is blocked for them, which only matters for SDKs that
  still use http.
- develified also has an unused `res/xml/network_security_config_ad_tech.xml`
  (cleartext allowed).

A network config can't block hosts, so it doesn't help against trackers.

## 5. SDKs in the dex → tracker

Classes counted from the `class_defs` of all six dex files
(`classes.dex`–`classes5.dex`, `assets/audience_network.dex`).
"Exodus name" is our guess from Exodus's tracker list, **not checked
against the `r3_row` report**.

| SDK (package) | Classes | Probable Exodus name | Starts at launch? (inferred) | Back end |
|---|---|---|---|---|
| Google Analytics for Firebase (`gms.measurement`, `firebase.analytics`) | 427 | Google Firebase Analytics | yes if `isLegalUsageEnabled()` | Google: up. EA project: unknown |
| Firebase Crashlytics (+NDK, Sessions) | ~380 | Google CrashLytics | yes if `isLegalUsageEnabled()` | same |
| Firebase Performance | ~190 | (Firebase Performance) | yes if `isLegalUsageEnabled()` | same |
| Firebase Remote Config + Installations + ABT | ~90 | (no separate Exodus tracker known) | **yes, always** | same |
| Firebase Cloud Messaging | ~40 | (Firebase / Google CrashLytics family) | push set-up (Nimble, Glu) | same |
| Google Data Transport (`datatransport`) | 243 | — (carrier for Crashlytics) | with Crashlytics | Google |
| Google Mobile Ads (`gms.ads`, `google.ads`) | ~700 | Google AdMob | via AppLovin/ironSource adapters | Google: up |
| Google Play Games (`gms.games`) | 238 | — (Play Games isn't counted as a tracker by Exodus, to our knowledge) | provider at start | Google: up; the store listing is gone (Play 404) |
| Facebook core, App Events, Login, Share, Gaming Services, Messenger | ~1,170 | Facebook Analytics, Facebook Login, Facebook Share | `sdkInitialize` yes; auto-init and auto-events off | Meta: up. App `460467634006139`: unknown |
| Facebook Audience Network (`com.facebook.ads`, + assets dex) | 2,631 + 2,476 | Facebook Ads | via mediation | Meta: up |
| AppLovin MAX (+ Array) | ~2,780 | AppLovin (MAX and SparkLabs) | no key in APK; Glu ads | AppLovin: up |
| ironSource / LevelPlay (+ ad quality) | ~3,230 | IronSource | Glu ads | up |
| Unity Ads (`unity3d`, `gatewayprotocol.v1`) | ~2,500 | Unity3d Ads | **androidx.startup initializer at every start** | up |
| Vungle / Liftoff | 709 | Vungle | via mediation | up |
| Tapjoy | ~310 | Tapjoy | Glu ads | up |
| Mintegral (`mbridge`) | 3,834 | Mintegral | via mediation | up |
| Fyber / DT Exchange (`fyber.inneractive`) | 1,597 | Inneractive / Fyber | via mediation | up |
| Digital Turbine Ignite | 48 | (Digital Turbine) | AIDL to a carrier-installed service | n/a |
| IAB Open Measurement (`iab.omid`) | 538 | IAB Open Measurement | with ads | n/a (in-app) |
| Singular (`singular.sdk`) | 75 | Singular | lib's `RR3SingularManager` | Singular: up. EA's key: unknown |
| Helpshift (+ Glu customer support) | ~200 | Helpshift | Glu support | up |
| Amazon AWS Kinesis / Cognito (`amazonaws`) | ~280 | (Amazon Kinesis/Cognito) | Glu analytics (not traced) | AWS: up |
| Amazon in-app purchasing (`amazon.device.iap`) | 90 | — | no (Amazon store only) | |
| EA Nimble / Synergy, EADP push | ~340 | (EA's own) | `NimbleManager.initialise` in `onCreate` | `syn-dir.sn.eamobile.com` resolves |
| Glu analytics / ads / central services / Starlight security / revSDK | ~430 | (Glu's own) | with Nimble/ads | Glu hosts resolve |
| Google Play Billing, Install Referrer | ~105 | — | local Play services | |

Not trackers (shown for completeness): ARCore, ZXing, MOGA controller
(`com.bda.controller`), Cronet, OkHttp, Gson, Protobuf, Kotlin, AndroidX.

**Count.** About 20 of these rows match names on Exodus's tracker list.
Exodus also splits some SDKs into several entries (e.g. Facebook into
Analytics, Ads, Login, Share, Places; Google into AdMob, Firebase
Analytics, CrashLytics…). That is how 31 can come out. To confirm, open the
report in a browser and compare it with this table.

## 6. Identifiers

API keys, tokens and secrets are not copied here, not even in part (#1346);
they are in the APK's `res/values/strings.xml` under the names given.

| What | Value | Resource |
|---|---|---|
| Firebase project id | `api-project-1056053393768` | `@string/project_id` |
| Firebase project number / Play Games app id | `1056053393768` | `@string/app_id` |
| Google app id | `1:1056053393768:android:bc3eeb79de92e848c57edd` | `@string/google_app_id` |
| GCM / FCM sender id | `927779459434` (**not** the project number: EA's push sender is a different project) | `@string/gcm_defaultSenderId` |
| Firebase Realtime Database URL | `https://api-project-1056053393768.firebaseio.com` | `@string/firebase_database_url` |
| Storage bucket | `api-project-1056053393768.appspot.com` | `@string/google_storage_bucket` |
| OAuth web client id | `1056053393768-2irtr6olub9uil5dsp16apf9p5f0ge0k.apps.googleusercontent.com` | `@string/default_web_client_id` |
| Crashlytics mapping file id | `d3a97dbe059541608a86a61941ee9c58` | `com.google.firebase.crashlytics.mapping_file_id` |
| Google API key (also Crashlytics key) | (not copied) | `@string/google_api_key`, `google_crash_reporting_api_key` |
| Facebook app id | `460467634006139` (login scheme `fb460467634006139`) | `@string/fb_app_id` |
| Facebook client token | (not copied) | `@string/facebook_client_token` |
| AdMob / Ad Manager app id | `ca-app-pub-9518260973309814~6662120154` | manifest |
| AppLovin SDK key, ironSource app key, Unity game id, Tapjoy key, Singular key | **not in the APK** (fetched at runtime from Glu/EA config, or passed by the lib) | — |
| Nimble live API key / secret | (not copied) | `@string/nimble_api_key_live`, `…secret_live` |
| Nimble stage API key / secret | (not copied) | `@string/nimble_api_key_stage`, `…secret_stage` |

## 7. Is each back end still live? (public lookups only, inferred)

Lookups made on 2026-11-27. None used EA's keys; none called an SDK endpoint.

| Check | Result | Reading |
|---|---|---|
| Play Store `com.ea.games.r3_row`, `r3_na` | HTTP 404 | delisted |
| `graph.facebook.com/460467634006139` (no token) | 400 "does not exist, cannot be loaded due to missing permissions…" | **inconclusive**: Graph gives the same answer for a live app without a token |
| `www.facebook.com/460467634006139` | 302 to login | inconclusive |
| `api-project-1056053393768.firebaseio.com/` | 301 to the Firebase console | inconclusive: firebaseio.com is a wildcard (a made-up name resolves to the same IPs) |
| DNS (dns.google) `syn-dir.sn.eamobile.com`, `ping1.tnt-ea.com`, `prd1.session.centech.glulive.com`, `prod-rest.ccs.gluops.com`, `gpis-prod.revtech.glulive.com`, `prd1.gevs.glulive.com`, `prd1.revid.centech.glulive.com`, `prd1.accnt.ea-mct-live.com`, `prd1.echo.ea-mct-live.com` | all resolve (AWS addresses); made-up names in the same zones don't (NXDOMAIN), so these are real records | **EA/Glu hosts still exist in DNS**; whether they answer RR3 is unknown |
| DNS `0037-connect.cloudcell.com` | NXDOMAIN | Cloudcell (our lib's old host) is gone |

Whether EA's Firebase project, Facebook app and Singular account still
accept data can't be told without using EA's keys. **Tom's capture is the
test.** PCAPdroid without root shows host names and byte counts, not
content. A host that answers with a few kB is likely live. A connection
that fails or gets a tiny reply is likely refused.

Hosts to look for in the capture (from the dex/lib strings):
`firebaseinstallations.googleapis.com`, `firebaseremoteconfig.googleapis.com`,
`firebaseremoteconfigrealtime.googleapis.com`, `firebase-settings.crashlytics.com`,
`crashlyticsreports-pa.googleapis.com` / `firebaselogging*.googleapis.com`
(Crashlytics transport), `app-measurement.com` (Analytics),
`fcmtoken.googleapis.com` / `android.clients.google.com` (FCM),
`graph.facebook.com`, `*.applovin.com`, `sdk-api-v1.singular.net`,
`syn-dir.sn.eamobile.com`, `ping1.tnt-ea.com`, `*.glulive.com`,
`*.gluops.com`, `*.ea-mct-live.com`, `webchat.helpshift.com`,
`*.unityads.unity3d.com`.

## 8. Switching them off: documented flags (design only, no patch)

"Verified" = read on the SDK's official page this session. "Memory" = from
documentation we know but did not re-read; check before a patch.

| SDK | Switch | Holds against EA's runtime call? | Status |
|---|---|---|---|
| Google Analytics for Firebase | `firebase_analytics_collection_deactivated` = `true` | **yes**: "permanently deactivate collection" (Android page); overrides `setAnalyticsCollectionEnabled` (iOS page states it; Android page implies it) | verified ([Firebase](https://firebase.google.com/docs/analytics/configure-data-collection?platform=android)) |
| | `google_analytics_adid_collection_enabled` = `false` | yes (no runtime setter used) | verified, same page |
| Crashlytics | `firebase_crashlytics_collection_enabled` = `false` | **no**: already set; `CheckInitialiseCrashlytics` overrides it. No "deactivated" flag exists | verified ([Firebase](https://firebase.google.com/docs/crashlytics/customize-crash-reports?platform=android)); **needs a dex change** (pass `false` in `CheckInitialiseCrashlytics`) |
| Firebase Performance | `firebase_performance_collection_deactivated` = `true` | yes | memory, not re-read |
| Firebase Messaging | `firebase_messaging_auto_init_enabled` = `false` (Firebase says to set `firebase_analytics_collection_enabled` false too) | stops the automatic token only; EA/Glu push code still calls `getToken()` | verified ([Firebase](https://firebase.google.com/docs/cloud-messaging/android/client)) |
| Remote Config, Installations | **no manifest flag** (none on the pages read) | — | **needs a dex change**: drop the two calls in `MainActivity.onCreate`. Removing `FirebaseInitProvider` or the registrars would make `FirebaseRemoteConfig.getInstance()` throw in `onCreate` (crash risk; inferred) |
| Facebook | `AutoInitEnabled` = `false`, `AutoLogAppEventsEnabled` = `false` | **already in EA's manifest** | verified ([Meta](https://developers.facebook.com/docs/app-events/getting-started-app-events-android)) |
| | `com.facebook.sdk.AdvertiserIDCollectionEnabled` = `false` | yes | verified, same page |
| | `com.facebook.sdk.AutoLogMetaDataEnabled`, `…AutoLogProductImprovementEnabled` = `false` | yes | listed on the same page (web fetcher's reading) |
| Audience Network, FacebookInitProvider | no flag found | — | starts only through mediation |
| Advertising id | delete the `com.google.android.gms.permission.AD_ID` `<uses-permission>` (in Gradle: `tools:node="remove"`) | yes | Play Console help: apps targeting Android 13+ must declare it to read the id. That **without it the id reads as zeros** is from memory; the fetched page only said so for a user-deleted id. Check before relying on it |
| Privacy Sandbox | delete the three `ACCESS_ADSERVICES_*` permissions | yes | standard Android permission removal (memory) |
| Unity Ads early init | delete `<meta-data android:name="com.unity3d.services.core.configuration.AdsSdkInitializer">` from `InitializationProvider` | yes | verified mechanism ([App Startup](https://developer.android.com/topic/libraries/app-startup), "disable a single component"). Unity's own page not read |
| AdMob | `com.google.android.gms.ads.flag.OPTIMIZE_INITIALIZATION` = `true` (and `…OPTIMIZE_AD_LOADING`) | — | memory, not verified. `DELAY_APP_MEASUREMENT_INIT` is already `true` |
| AppLovin | none needed: no `applovin.sdk.key`, so the provider doesn't start it | — | from the SDK's own error string (inferred) |
| ironSource, Vungle, Tapjoy, Mintegral, Fyber, Helpshift, Singular, AWS | no manifest flag found (official pages not read); they start only on a code call | — | unconfirmed |
| EA Nimble | `com.ea.nimble.tracking.defaultEnable` → a value other than `enable` (meaning from the name only) | unknown | EA-internal, undocumented |

**Fix from the 2026-11-27 #1015 comment's list:** two of its five flags
(`AutoInitEnabled`, `AutoLogAppEventsEnabled`) are already in the
manifest. Its `firebase_crashlytics_collection_enabled=false` is also
already there and doesn't hold. A manifest-only change can stop
Analytics, Performance, Facebook's advertiser id, the advertising id and
Unity's early init. It **can't** stop Remote Config, Installations or
Crashlytics. Those need a small `classes2.dex` change in
`MainActivity.onCreate` / `CheckInitialiseCrashlytics`, like our other
dex tools. The manifest edits fit the binary-manifest editing that
`rr3_updater_dex.py manifest` already does. Design only: no tool, no build
(CLAUDE.md).

**Patch:** `tools/rr3_trackers.py` v1 ([docs/trackers.md](../docs/trackers.md), #1193) does the
manifest edits and the `classes2.dex` change above (collection always off,
Remote Config and Installations replaced by failed tasks).

## Open

- Tom's capture (#1015 plan step 1): which of §7's hosts connect, and with
  how many bytes.
- The Exodus `r3_row` report: open it in a browser and compare it with §5.
- What `isLegalUsageEnabled()` returns (lib object at `[[0x1f6dac8]]`,
  vtable `+0x90`), i.e. whether Analytics/Crashlytics/Performance are on.
- Where Glu ads and Singular get their keys at runtime, and whether that
  request still succeeds.
- Whether `FacebookSdk.sdkInitialize` with auto-init off makes any request.
- Unity Ads' early initializer: does it call out by itself?
