# APK-side research for early-access authorization

> **Project Resurrection.** Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Status:** research only; no APK or library patch made  
**Related:** revocation-system branch, `analysis/early-access-revocation.md`, issue #204 (Android key attestation), issue #86 (OMP)

## Scope and baseline

The repository's `game/develified-libRealRacing3.so.gz` is the library extracted from the community's `develified.apk`. It is already modified; it is not EA's vanilla RR3 library. The project documentation explicitly treats this as the baseline for all library patch tools. This work must preserve those existing changes.

The repository does not contain a complete decompiled APK, `classes2.dex`, or the Java/smali source tree. It contains the develified native library, patch tools, and detailed research notes. Therefore this note distinguishes documented facts from client-side work that still requires inspecting an actual APK.

The relevant existing APK change is #143: `GetInfo.GetDeviceMacAddress()` in `classes2.dex` now returns `sig:` plus the signing certificate SHA-256 digest. The native library already calls this Java method through JNI and forwards its value in every Cloudcell request header. This patch is Java-only and does not modify the native library.

## What the client currently does

### Cloudcell

- Native Cloudcell sync uses Java `com.firemonkeys.cloudcellapi.HttpRequest` for HTTP(S) POST requests.
- The native library calls `GetInfo.GetDeviceMacAddress()` through JNI; the value is cached for the process lifetime and sent in the Cloudcell header.
- The current `sig:` value is a build/signing label, not a credential. It is public and can be forged by a modified client.
- The player key and member ID are separate existing concepts. The member ID is assigned by CC and is sent by the client to MP; it must not become an authentication secret.
- The project already has a separate player-secret feature: a random secret is stored in the game's own `files/doc/prr_secret.dat`, and the native code can create an HMAC-based website login code. This is a useful precedent for a client-to-server cryptographic flow, but that secret is a game file and is not an Android Keystore private key. It must not be reused as the device credential.

### Online Multiplayer

- OMP uses native `fmRUDP` over UDP, not the Cloudcell HTTP client.
- The game connects to a master server, receives a game-server address, then connects to the game server.
- The client sends message 29 (`SET_CLOUDCELL_MEMBER_ID`) with its Cloudcell member ID. The server currently accepts it without proof that the sender owns that ID.
- The library's OMP host redirection is already implemented by `rr3_omp.py`; local Wi-Fi multiplayer uses the same fmRUDP implementation but is a distinct local-network path. Do not accidentally gate local Wi-Fi play when securing internet OMP.

## Recommended APK-side design

### 1. Device key lifecycle (Java / smali)

Use Android Keystore to generate a per-installation asymmetric key pair. The private key remains non-exportable in Keystore where supported; the public key is registered with CC during an operator-approved enrollment.

The client should retain only non-secret metadata locally: server-issued device ID, key alias/version, and enrollment state. If app data is cleared or the app is reinstalled and the key disappears, the installation must enroll again. Do not silently fall back to Android ID, Synergy ID, member ID, `sig:`, or the existing website secret as proof.

The exact key algorithm, API-level support, invalidation behavior, and fallback policy need device-matrix testing. A practical first implementation can use a broadly supported Android Keystore signing key (for example, ECDSA P-256) and verify signatures server-side. Do not assume every device has StrongBox. A key that is software-backed can still provide proof-of-possession against casual credential copying, but is not hardware attestation.

### 2. Enrollment and attestation

Separate enrollment from routine authentication.

- CC issues a short-lived, single-use enrollment challenge/code after an operator has approved a tester.
- The app generates its key pair and submits the public key plus enrollment proof.
- The server binds the public key/device record to the approved tester and, where known, the existing player key/member ID.
- If using Android key attestation, generate the key with a fresh server challenge and submit the certificate chain during enrollment.
- Server validates the chain, challenge freshness/one-time use, package name, signing certificate digest, security level, and root-of-trust fields. Store the attestation result and policy decision; do not treat a client-reported `sig:` value as equivalent.

Issue #204 is still a sketch, not an implemented protocol. Its open questions remain: where the challenge travels, when attestation occurs, how the chain is transported, and how to handle devices without hardware attestation or with unlocked bootloaders. These need explicit policy decisions before implementation. In particular, do not make hardware-backed attestation mandatory until representative tester devices have been checked.

### 3. Routine CC authentication

After enrollment, the app proves possession of the registered private key. Use a server nonce/challenge and sign a canonical request context that includes at least the intended service, request method/path or protocol action, timestamp, and nonce. The server rejects stale challenges and replayed proofs.

A successful proof should result in a short-lived, revocable server session bound to device, tester, build, and allowed service. Do not send the private key. Avoid a long-lived bearer token over the current plain-HTTP endpoint. Before sending reusable session credentials, confirm that the production route uses trusted HTTPS; the project already recommends HTTPS on 443.

The cleanest integration point is likely a small dedicated Java-side HTTPS enrollment/authentication request, because the existing Cloudcell request is assembled by native code and its header parser has strict legacy semantics. An alternative is to extend the Cloudcell request/reply flow, but that requires tracing the native response handling and should not be assumed to be simpler. The client should cache a short-lived session only as an optimization; revocation must still be enforced server-side.

### 4. Routine OMP authentication

CC authorization does not automatically authorize UDP OMP. The client must authenticate separately to the MP master and game-server connection.

A plausible protocol is:
1. The client obtains a short-lived OMP authorization ticket from CC after successful device proof.
2. MP issues a fresh connection challenge during its UDP handshake.
3. The client proves possession of the enrolled key over the challenge and connection context, or presents a short-lived ticket plus proof-of-possession.
4. MP validates the ticket/session against the shared authorization policy before returning a usable game-server endpoint, admitting the connection to a room, or relaying race traffic.
5. The authenticated device/session is attached to the server-side connection object. Message 29 is then checked against the member ID bound to that authenticated device; it is not the credential.

The exact packet/message extension is not designed. Inspect the relevant client send/receive functions, packet framing, maximum lengths, retransmission behavior, and handshake state machine before selecting a message ID or modifying the native library. Prefer an extension that does not collide with existing RR3 message types and that fails closed on the server when required by an enforcement-enabled build.

Local Wi-Fi multiplayer must remain outside this online authorization gate.

### 5. Build identification and signing

Keep the existing `sig:` label. It is useful metadata and a cheap compatibility check, but all builds signed by devel share the same signer digest; it cannot distinguish individual builds or testers. The build marker (#202) can provide a build label, but is also client-supplied and copyable. Server policy should use it as a release selector, not cryptographic proof.

Do not alter the established signing/update process: devel signs public, beta, and dev-team APKs. Any changed `classes2.dex` must be incorporated before devel signs the APK. Do not distribute a Tom-key-signed build as a public update; that breaks the established signing identity/update path and player identity assumptions.

### 6. Native library impact

No native-library patch is justified yet. The existing library already:
- calls Java methods through JNI;
- sends Cloudcell requests through Java `HttpRequest`;
- runs OMP through native fmRUDP.

The first proof-of-concept should keep Keystore operations and CC enrollment/authentication in Java. OMP is the likely hard boundary: if no safe Java callback or existing native-to-Java extension point is available to inject authentication into the fmRUDP state machine, a narrowly scoped native patch may be required. That conclusion needs actual DEX inspection and targeted native disassembly, not guesswork.

## Required APK inspection before implementation

The next research pass needs an actual devel-signed APK (or its exact `classes2.dex` and smali tree), preferably the same baseline used for the existing #143 work. Inspect only the relevant classes/methods:

1. `CC_Component` and `HttpRequest`: Java API, callbacks, request headers/body construction, TLS behavior, threading, and error handling.
2. `GetInfo`: current `GetDeviceMacAddress()` method and safe location for additional helpers.
3. Application/activity lifecycle: a reliable point to initialize or access the enrollment/authentication manager without blocking startup or offline play.
4. Any existing Java networking utility that can make a separate HTTPS request.
5. OMP JNI bridge and Java callbacks, if any; otherwise identify the native fmRUDP connection/handshake functions in the develified library.
6. Android minimum/target SDK and min supported API level, so Keystore and attestation compatibility is known.

The repository's current APK docs give a reproducible method for extracting and disassembling `classes2.dex` with baksmali, but the actual APK/Dex is not committed. Do not add private APKs, signing keys, phone identifiers, or attestation certificate material to GitHub.

## Decisions still needed

- Whether enrollment is performed with a one-time code entered in-game, or by an operator issuing a device-specific enrollment file/code out of band.
- Whether devices lacking hardware attestation are allowed under a lower-trust policy, flagged, or denied.
- Whether the first release gates only CC/OMP, or also the friends website and ghost endpoints.
- Whether a new native OMP patch is acceptable if the Java layer cannot participate in the UDP handshake cleanly.

## Conclusion

Start with Java/Keystore enrollment and CC proof-of-possession, while preserving the existing `sig:` label. Design OMP authentication as a separate protocol requirement, not as an incidental consequence of CC login. Do not patch the develified library until targeted inspection proves it is necessary. The next concrete prerequisite is an actual devel-signed APK's DEX/smali tree; the repository alone does not contain enough client source to complete that trace.


## Updated scope: build-level authorization

Tom confirmed that the first control should target a whole build, not individual testers or installations. This supersedes the earlier proposal to make per-installation enrollment the first implementation milestone.

- Maintain a server-side allowlist/denylist of recognized build identities. An operator can approve or revoke a build as a unit.
- Use the existing signing-certificate label (`sig:`) as one signal, and the existing PRR build tag (for example `[PRR b43-alpha]`) as the release identifier. The signer digest alone identifies the signing key, not a specific build; the build tag is a label and can be copied by a modified APK.
- Treat unknown or revoked builds as unauthorized for protected online services. Preserve offline gameplay and local Wi-Fi multiplayer.
- Enforce the decision on the server. A client-side warning or hidden menu is not a security boundary.
- CC receives the `sig:` label in the ordinary request header. The build tag is sent in subsync 68, whose payload contains a compressed profile/save blob. Live b47 requests confirm the label appears at the beginning of the type-68 report. Some companion CC requests omit type 68, so CC v5.22 caches the allowed label per HMAC-keyed player for up to 15 minutes of inactivity and rechecks the current allowlist on every request.
- The OMP master hello (message 25) contains the game's version/build text, including b47's `PRR b47-beta` label. MP v0.17 now has an opt-in master allowlist that withholds the game-server address from missing or unapproved labels. Direct connections to the game port remain outside that check. The client does not currently send its build label on that connection; the candidate for a later full game-port gate is an unused string in OMP message 29. The writer area is free in the patch-site registry and byte-matches in the supplied b47 library, but the exact string slot still needs verification. The patch would need to stay on the OMP `OnlineComm` path; local Wi-Fi uses separate `P2PLanComm` messages.
- The first release does not need tester accounts, per-device revocation, or Android Key Attestation. Those can be revisited only if build-level identification proves insufficient.

This is a practical release gate, not strong anti-tamper protection. A deliberately modified client can copy a build tag and fake a `sig:` header. The primary goal is to isolate builds that are clearly not from the project; stronger attestation would be a separate later layer.
