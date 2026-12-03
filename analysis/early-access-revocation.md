Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

# Early-access authorization and revocation

> **Superseded (2026-11-04):** the allowlist went live another way: `rr3_build_policy.py` v1.2 on `main` (CC v5.35, MP v0.20, `docs/build-policy.md`, issue #242), deployed on devel's box and confirmed in game 2026-11-03; the `revocation-system` branch and the versions below (CC v5.20–v5.22, MP v0.16–v0.17) are not current. Keystore enrollment is not designed (#204).

**Status:** opt-in allowlist code prepared on `revocation-system`; not deployed or behavior-tested
**Working branch:** `revocation-system`  
**Scope:** online Cloudcell (CC), online multiplayer (MP), and related online sessions. Offline gameplay remains available.

## 1. Goals and security boundary

The system should let an operator:

- approve or deny a tester;
- revoke one installation/device without affecting the tester's other installations;
- revoke a tester across all their devices;
- approve or revoke a particular client build;
- disable early access globally;
- revoke online sessions already issued, including MP sessions, without waiting for a long token expiry.

Authorization is enforced by the servers. Hiding a menu, checking a member ID, or displaying a warning in the client is not access control.

This is a practical early-access gate, not a claim that a modified or rooted Android device can be made trustworthy. A determined client owner controls their device and can modify client-side checks. The server must therefore treat every client-supplied identifier and build label as an assertion until it is cryptographically verified.

Offline game behavior must not depend on a successful authorization check. A denied or expired online credential should disable online requests only; it must not lock the game or local saves.

## 2. What the current code establishes

Before the allowlist change, the servers were CC **v5.20** and MP **v0.16**. The branch now contains CC **v5.22** and MP **v0.17** with an opt-in build allowlist. CC v5.21 and MP v0.17 are running on devel's box; v5.22's same-player cache for requests without type 68 is prepared but not yet deployed.

### Cloudcell

- `player_key()` derives a stable pseudonymous key using HMAC-SHA256 and the server's `server.key`. Android ID is preferred; Synergy ID is the fallback. This is useful for correlating existing player data, but the source identifiers are supplied by the client and are not proof of identity.
- `Times` maps those keys to persistent member IDs in `data/rr3-members.json`. IDs start at 1000 and are not reused. These IDs are public identifiers, not credentials.
- `answer_for()` currently applies the new-player-per-IP limit, updates player data, assigns/looks up the member ID, and processes subsyncs. It does not make an authorization decision.
- The HTTP handler has separate paths for `/time`, friends-site `/prr/`, ghost uploads at `PUT /ghost/`, and normal Cloudcell sync bodies. An authorization design must account for each path rather than guarding only `answer_for()`.
- The `sig:` APK certificate label is explicitly log-only. The certificate digest is public and can be copied into a modified client. It cannot, by itself, prove that a request came from an approved build.
- The friends-site login has its own in-memory web sessions. Revoking a tester must invalidate those sessions too, not just future Cloudcell syncs.

### Multiplayer

- MP creates a connection and acknowledges its UDP `Init` before it knows which player it represents.
- The game later sends message 29 (`SET_CLOUDCELL_MEMBER_ID`). MP stores the supplied integer in `Conn.member`; it does not verify that the sender owns that member ID.
- MP uses the member ID for roster names and slot identity. The source documentation already notes that a modified client can claim another player's ID.
- The master and game ports are separate UDP roles. Authentication only at CC would not protect MP. Each MP connection needs an independently verifiable authorization proof, and authorization must be checked again while the connection is active.

These findings are consistent with the existing member-ID tests, MP tests, APK-signature documentation, and `analysis/server-safety.md`.

## 3. Separate the identities

Do not overload the existing member ID. Keep these concepts distinct:

| Record | Meaning | Example use |
|---|---|---|
| Tester | Human/team-approved tester record | Revoke a person across all installations |
| Device/installation | One enrolled game installation | Revoke a lost, shared, or compromised phone |
| Player identity | Existing HMAC-derived player key and member ID | Preserve leaderboard, ghost, username, and save associations |
| Build | A named release/build approved for online access | Disable a bad beta without revoking every tester |
| Session | Short-lived server-issued authorization | Limit the damage of a copied or stale credential |

A tester may own multiple enrolled installations. An installation is associated with the existing player key where possible, but that key is not the device credential. A member ID remains unchanged when authorization is revoked.

Do not treat Android ID, Synergy ID, username, IP address, member ID, or the current `sig:` header as a secret.

## 4. Expanded policy store (future; not needed for the build-only first slice)

Use one shared SQLite database for CC and MP rather than independent JSON allowlists. SQLite is in Python's standard library, supports transactions across two processes, and avoids relying on the per-process Python locks in CC and MP. Both servers must open the same database file under the same operating-system account, with a private parent directory and restrictive file permissions. Configure a busy timeout; use short transactions and WAL mode if testing confirms the filesystem supports it.

Proposed logical records (exact schema to be settled during implementation):

- **testers:** stable tester ID, display label, status (`pending`, `active`, `revoked`), notes, created/updated timestamps.
- **devices:** device ID, tester ID, existing player key (nullable during enrollment), credential verifier/public key, status, enrolled/last-seen timestamps, revocation reason.
- **builds:** build ID, version/label, expected package identity, signer digest (metadata), status, allowed services, optional validity window.
- **sessions:** random session ID, device ID, build ID, issued/expiry timestamps, status/revocation timestamp.
- **settings:** global early-access enabled flag and policy version.
- **audit_log:** actor/action/target, timestamp, reason, and outcome. Never store raw device credentials or bearer tokens in logs.

Use foreign keys and transactions. Revocation updates the relevant record and invalidates its sessions atomically. Keep authorization records separate from `rr3-members.json`, leaderboard times, ghosts, usernames, friends, and secrets. Revocation must not delete player data or recycle member IDs.

SQLite is a design recommendation, not yet an implementation commitment: confirm the deployed Python/runtime, filesystem, backup procedure, and server launch directory before choosing the final path.

## 5. Enrollment and credentials

### Operator-controlled enrollment

The initial rollout should be invite/approval based, not automatic approval of every historical member:

1. Identify a tester and the existing player/member record, if one exists.
2. Generate a one-time enrollment code with high entropy, a short expiry, and a single-use server-side record.
3. The tester enters the code in an approved client build while connecting to CC.
4. The client creates an installation credential. Prefer a device-generated key pair; the private key stays on the device and the server stores the public key. The server binds the new device record to the approved tester and the existing player key/member ID.
5. The operator can inspect the enrollment and revoke it later.

The existing `rrsecret:` value is not an enrollment credential as currently implemented: CC keeps the first value for friends-site login, but that mechanism was not designed as an access-control protocol. Do not silently repurpose it.

A one-time code must never be a permanent password. Rate-limit attempts, store only a verifier, expire it, and make successful redemption atomic.

### Request proof

Prefer proof of possession of the enrolled device key over sending a reusable bearer secret on every request. For HTTP requests, sign a canonical request representation (method, path, body digest, timestamp, and server nonce) and reject reused/expired nonces. For MP, use a fresh server challenge and require a signature/MAC over the challenge, connection identifier, and intended service. Bind the resulting session to the device, build, and service.

Do not send a reusable bearer token over the current plain-HTTP game endpoint. The deployment notes describe port 62002 as plain HTTP; that transport must be upgraded to trusted HTTPS before any bearer-token design is considered. A challenge-response design avoids exposing the private key, but does not provide transport confidentiality.

The client changes are real work: the current MP protocol has no authenticated identity in `Init`, and message 29 carries only a member ID. A new client-to-server authentication message or a carefully designed protocol extension is required. Do not invent a message type or append fields until the client receive/send path and packet-size handling have been inspected and tested.

### Build policy

Give each approved build an explicit build ID/version and service policy. The existing signer digest may be retained as a consistency check and useful log field, but not as sole proof. All public/beta APKs signed by devel share the same signing identity, so that digest cannot distinguish b47 from b48 or identify a particular tester.

A build ID embedded in a client is also copyable. It is suitable for practical release gating, not hostile-client attestation. Android key attestation (tracked separately in issue #204) may strengthen the link between a generated key, package name, and signer digest, but has device/root limitations and does not establish the human tester's identity. Treat attestation as a later enhancement, not a prerequisite for the first workable whitelist.

## 6. Enforcement points

### CC

Authorization must be checked before protected online side effects occur:

- normal `/CC_Sync.php` request processing, before `answer_for()` can assign a member, store results, update usernames/secrets, issue ghost slots, or answer online data;
- `/time`, if it is part of the protected client online contract (confirm client behavior before enforcing; it currently has no player identity in the request);
- ghost upload `PUT /ghost/<key>`, bound to an authorized, unexpired upload slot and its owning device/session;
- friends-site login and API, including already-issued web sessions.

The handler should return a predictable denial response and log a concise reason without logging credentials, raw device IDs, login codes, or signed request material. Malformed or unauthenticated requests must not create member IDs or mutate player data.

### MP

- Do not grant an authenticated game connection merely because it sent `Init`; Init is transport setup, not player authentication.
- Do not accept message 29 as proof of ownership. It may remain a claimed member ID for display only after the connection is authorized and the server has confirmed that the member ID belongs to the authenticated device.
- Require a fresh authorization proof before allowing the connection into a room, receiving a roster, relaying race packets, or receiving a game-server address from the master.
- Associate the authenticated device/session with the `Conn` object. Never infer identity from UDP source IP/port alone.
- Check revocation during the connection lifetime. On denial, forget the connection, remove it from its room, stop relaying, and send a protocol-safe rejection/abort if the client supports it.

The master-server response must not be a bypass: an unauthorized client must not be able to obtain the game-server endpoint and then join the game port unauthenticated.

## 7. Revocation semantics

| Operator action | Required effect |
|---|---|
| Revoke device | Deny new CC/MP requests from that installation; invalidate its sessions; remove its live MP connections |
| Revoke tester | Revoke all of that tester's devices and sessions |
| Revoke build | Deny sessions and new connections using that build; existing sessions are invalidated |
| Disable early access globally | Deny all protected online services; offline game remains usable |
| Reinstate | Explicit operator action; create fresh sessions/credentials as appropriate |

Use short session lifetimes, but do not rely on expiry as the revocation mechanism. CC should check policy on every protected request. MP should check the session/device status on every authenticated datagram or through a deliberately short, bounded cache with a revocation notification/polling mechanism. For the first implementation, a direct SQLite status check is simpler and safer; benchmark it under the existing relay load before optimizing.

A revocation should also invalidate friends-site web sessions. A CC process restart must not restore revoked access. An MP process restart must not accept an old, revoked session.

## 8. Migration and compatibility

1. Back up the complete existing `data/` directory and `server.key` before migration. Keep the backup outside the web-served tree.
2. Read `rr3-members.json` and existing player records without rewriting them. Preserve every member ID and the `next` counter.
3. Import candidate player identities into a staging report. Do **not** automatically authorize every historical member: historical records are not necessarily current testers.
4. Explicitly approve the known tester/device mappings. Unknown or unapproved identities remain denied once enforcement is enabled.
5. Run in audit/shadow mode first, where requests are classified and logged but current behavior is unchanged. Compare the audit output with the tester roster and verify that no legitimate tester is missing.
6. Enable enforcement for a controlled test build and a small tester group, then expand.
7. Keep a rollback path that disables the gate without restoring or editing member IDs or player data.

During rollout, an unset policy must not accidentally mean “allow everyone” in enforcement mode. Fail closed if the database is missing, corrupt, or unreadable while enforcement is enabled; make the operational error explicit. In audit/off mode, preserve today's behavior.

## 9. Test plan

Add unit and integration tests before enabling enforcement:

- existing member IDs and `next` remain byte-for-byte/logically unchanged through migration;
- approved device/build/service succeeds; unknown, pending, revoked, expired, and malformed credentials fail;
- a device cannot claim another device's member ID;
- revoking one device leaves another device under the same tester active;
- revoking a tester disables every associated device;
- revoking a build disables only that build;
- global disable blocks CC and MP but has no effect on offline play;
- CC denies before assigning a member or storing results, secrets, usernames, ghosts, or mail;
- ghost upload keys cannot be used after their owning session/device is revoked;
- existing friends-site sessions stop working after revocation;
- MP Init alone cannot enter a room or obtain a usable game session;
- MP rejects forged member IDs, replayed challenges, expired proofs, and revoked sessions;
- revocation during a live race stops further relays and removes the player cleanly;
- two server processes can read policy concurrently and survive a policy update without corrupting the database;
- audit logs contain enough information to investigate a denial but no reusable secrets.

Run the existing CC member tests and MP server tests unchanged as regression tests, then extend them for the new behavior.

## 10. Implementation sequence

1. **Confirm deployed source and runtime.** The repo is the review baseline, but deployment notes in the repository describe an older deployed CC version (v5.18) and MP v0.16. Verify exact deployed file hashes and Python/runtime before planning a live upgrade. Do not infer deployment identity from timestamps or file sizes.
2. **Finalize protocol and schema.** Inspect the relevant Java/smali client paths for adding CC request proof and an MP authentication message. Decide exact schema, credential format, and MP packet encoding.
3. **Implement policy store and tests.** Add the SQLite policy module and migration/import tooling. No default enforcement yet.
4. **Implement CC enforcement.** Cover all CC routes, web sessions, and ghost uploads.
5. **Implement MP enforcement.** Authenticate before room entry and validate active authorization for the life of each UDP connection.
6. **Client build and staged rollout.** Coordinate client changes and signing with devel; test on controlled devices and retain offline behavior.
7. **Enable enforcement.** Only after tests, backup, and audit-mode reconciliation.

## 11. APK-side findings

The companion research note [`analysis/early-access-apk.md`](early-access-apk.md) documents the client-side investigation. Key conclusions:

- Keep the existing `sig:` APK label; it is useful metadata, not authentication.
- Use Android Keystore for a per-installation signing key and operator-approved enrollment. Never treat Android ID, Synergy ID, member ID, or the website secret as the device credential.
- CC should issue short-lived sessions after proof-of-possession. Prefer a dedicated HTTPS Java-side exchange unless inspection of the actual APK shows a safer existing integration point.
- OMP needs a separate UDP authentication exchange. CC authentication alone does not authenticate a multiplayer connection; message 29 remains a claimed member ID, not proof.
- Local Wi-Fi multiplayer and offline gameplay must remain ungated.
- No native-library patch is justified yet. Inspect the actual APK's DEX/smali and the native fmRUDP boundary before deciding whether OMP requires a narrowly scoped library patch.
- Issue #204's hardware attestation is a follow-up policy option, not an assumed requirement for every tester device.

## 12. Explicit non-goals

- Do not change or reset existing member IDs.
- Do not delete leaderboard, ghost, username, friend, or save data when access is revoked.
- Do not require online authorization to launch or play offline.
- Do not change the APK signing/update arrangement managed by devel.
- Do not deploy changes to the live server as part of this design/documentation commit.
- Do not claim protection against a determined rooted-device attacker. The aim is reliable operator-controlled access and revocation, with stronger attestation considered separately.


## Updated scope: build-level authorization

Tom confirmed that the first control should target a whole build, not individual testers or installations. This supersedes the earlier proposal to make per-installation enrollment the first implementation milestone.

- Maintain a server-side allowlist/denylist of recognized build identities. An operator can approve or revoke a build as a unit.
- Use the existing signing-certificate label (`sig:`) as one signal, and the existing PRR build tag (for example `[PRR b43-alpha]`) as the release identifier. The signer digest alone identifies the signing key, not a specific build; the build tag is a label and can be copied by a modified APK.
- Treat unknown or revoked builds as unauthorized for protected online services. Preserve offline gameplay and local Wi-Fi multiplayer.
- Enforce the decision on the server. A client-side warning or hidden menu is not a security boundary.
- CC receives `sig:` in the ordinary request header. The build tag is in subsync 68's compressed profile/save payload; current CC code does not extract or enforce it. An existing-tag gate must verify request coverage and benchmark the added inner decompression before rollout.
- The OMP master hello (message 25) includes the game's version/build text, which `rr3_build_tag.py` changes. Thus b47's `PRR b47-beta` label reaches the master, but current MP code only describes/logs it. The later game-server connection does not currently carry the label in its documented messages. The candidate build-only extension is to put it in an unused string of OMP message 29 before the room join; the exact slot and native patch still need verification. See `analysis/online-multiplayer.md`, “Build-label allowlist investigation.”
- The first release does not need tester accounts, per-device revocation, or Android Key Attestation. Those can be revisited only if build-level identification proves insufficient.

This is a practical release gate, not strong anti-tamper protection. A deliberately modified client can copy a build tag and fake a `sig:` header. The primary goal is to isolate builds that are clearly not from the project; stronger attestation would be a separate later layer.

## First enforcement slice: build allowlist

The initial policy is build-only: explicitly allow the chosen build IDs and deny builds that are missing, unknown, or not on that list. This replaces per-tester and per-device enrollment as the first milestone. The code is opt-in so existing server behavior stays the same until an operator supplies an allowlist.

- Use the exact `PRR bNN-channel` tag as the build ID. Retain the `sig:` digest as diagnostic metadata, not as the primary selector. The b47 trace confirms `PRR b47-beta` in both CC subsync 68 and the OMP master hello.
- For CC, v5.22 reads the tag from the first 256 decompressed bytes of subsync 68, before `answer_for()` can mutate player state. It caches a known allowed label by HMAC-keyed player for 15 minutes of inactivity so companion requests without type 68 can pass; it rechecks the current allowlist on each request. Ghost upload slots retain the issuing build label and are checked against the current policy. `/time` and the separate browser service `/prr/` remain outside this build gate.
- For MP, v0.17 checks the build text in message 25 before returning a game-server address. This blocks the normal endpoint-discovery path but does not check direct connections to the game port or remove clients already in a race. The current game-port protocol does not carry the build tag; full game-port enforcement would need a later protocol change or equivalent per-build endpoint design.
- Keep the policy small and in memory in both processes; do not read a database or policy file on every request/datagram. The file is checked at most once per second when a policy decision runs. CC inflates only a bounded 256-byte profile prefix; measure real request timing before deployment. Log one MP denial per denied hello, not per packet.
- Gate only online service paths. Do not add a startup check or client lockout: offline gameplay, local Wi-Fi multiplayer, and local saves remain usable when a build is denied.

This slice intentionally does not prevent a modified client from copying an allowed build tag. Its first purpose is operator-controlled release selection. A stronger credential or attestation layer is a separate enhancement and must not be required to preserve offline play.
