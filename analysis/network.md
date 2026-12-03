# How the game finds its server (research, 2026-10-13)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static search of the latest `develified.apk` (one APK for every GPU, versionName
14.0.1) from the Project Resurrection Discord. Nothing here is tested on the
network.

## What the APK contains

| Part | Server addresses found | Notes |
|---|---|---|
| `lib/arm64-v8a/libRealRacing3.so` (develified md5 `0e8cc145...`) | Only EA / Glu: `0037-connect.cloudcell.com`, `0037-assets.cloudcell.com`, `*.cloudcell.com`, `gpis-prod.revtech.glulive.com`, `firemonkeys.akamaized.net` | Native Cloudcell client (curl). Server time comes from the `X-Request-Start` header. |
| `classes.dex` ... `classes5.dex` | EA Nimble/Synergy director `https://syn-dir.sn.eamobile.com` (also `-int`, `-stage`), Glu `prd1.session.centech.glulive.com`, `prod-rest.ccs.gluops.com`, ad SDKs | Nimble asks the director (`/director/api/android/getDirectionByPackage`) for all other server URLs. |
| `AndroidManifest.xml` | none | `com.ea.nimble.configuration` = `live` (EA's live director). Nimble also supports `NimbleCustomizedSynergyServerEndpointUrl`, but it is not set. |
| `resources.arsc` | only a Firebase project URL | Strings decoded as UTF-8 and UTF-16; no Project Resurrection text. |
| `assets.dex` | none | Facebook Audience Network ad SDK, not Project Resurrection code. |

No file in the APK contains a Project Resurrection host, and none contains
the "From the community, to the community" text (searched case-insensitive,
also "the community" / "our community").

## Conclusion

The APK still points at EA's own hosts, so the redirect to the Project
Resurrection server and the community text come from outside the APK code:
the game data, the network, or the server. Ruled out (2026-10-13): the "Real Racing Pin" proxy app on Tom's phone is
normally off, and the community text appeared when develified was installed.
Next suspect: the game data ("files" zip extracted into the game folder),
whose files are compressed (`.z`) or encrypted (`.nct`) and so were not
covered by a plain text search.

Consequence for our version number: it can't go next to the community text
inside the APK, because that text is not in the APK. See
`docs/details/builds-details.md` for the
in-game label option (`LABEL_BUILD_VERSION`).

Multiplayer and leaderboard traffic (Cloudcell `CC_Sync.php` requests and the
Online Multiplayer UDP servers) is covered in
[`docs/multiplayer.md`](../docs/multiplayer.md) (2026-10-14).
