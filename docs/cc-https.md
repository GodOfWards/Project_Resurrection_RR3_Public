# https between the game and our server (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Today the game talks to our Cloudcell server (CC) over plain http, so the
phone's id, its secret, the attestation token, ghosts and cloud saves can
be read by anyone on the same Wi-Fi. This feature moves that traffic to
https on the **same address**, `servers.example.org:62002`, with **our own
certificate authority (CA)** built into the APK. Issue #1015; research
and decisions in [analysis/cc-https.md](../analysis/cc-https.md).
Detailed version: [details/cc-https-details.md](details/cc-https-details.md).

**Status (2026-11-25):** planned for b62. Every code part is written,
with tests, in its own PR (table below); none merged, no CA made, nothing
in a build, nothing on the box. **Not tested in game.** Merge #1125 and
this PR first; the others in any order.

## How it fits together

| Part | Change | Status |
|---|---|---|
| Our CAs | `rr3_ca.py ca`: a main and a backup CA, made offline, valid 10 years; `rr3_ca.py bundle` writes both certificates for the APK | tool v1 (this PR, #1126); CAs not made yet (Tom: main, devel: backup) |
| Server certificate | `rr3_ca.py server`: for `servers.example.org`, signed by the main CA, 13 months (397 days) | tool v1 (#1126); not made yet |
| Lib | `rr3_cc_local.py` part `https`: every request except port 80 uses `https://` (2 instructions) | written, #1128 |
| APK network config | `rr3_cleartext.py` v2: our two CAs (in `res/raw/keep_arcore.xml`) are the only ones trusted for `servers.example.org`; no plain http | written, #1129 |
| attest-dex, updater-dex | `https://servers.example.org:62002` | attest-dex v5, updater-dex v3 written, #1130 |
| CC | https and http on port 62002 (old builds keep http) | CC v6.62 written, #1131; not deployed |

## Where the keys are kept

| Key | Where | Who |
|---|---|---|
| `prr-ca/prr-ca.key` (main CA) | **offline**: Tom's PC, plus an encrypted backup elsewhere (USB stick or password manager); passphrase kept apart from the file | Tom |
| `prr-ca-2/prr-ca.key` (backup CA) | **offline** with devel: his own encrypted copy and backup, his own passphrase; **never on the box**, even though the box is his (a break-in would then expose it and `server.key` together) | devel |
| `cc-tls/server.key` | **on the box**, readable only by `user`: CC needs it for every https connection | the box |
| devel's APK signing key | with devel, as today | devel |

- **The CA keys never go on the box**, in the repo or in a chat. With one,
  anyone can make certificates every installed build trusts; the only fix
  is a new APK for everyone. CC never needs them.
- **The APK holds only the CA certificates** (public, they can't sign
  anything). Someone who changes them in their own copy can only fool
  their own phone: updates need devel's signing key, and our servers
  refuse re-signed copies (attestation, build allowlist).
- **Both CA keys are equally strong**: the APK trusts both, so either can
  sign a server certificate every phone accepts. Tom signs the yearly
  server certificate with the main key; devel's backup key is used only if
  Tom's is lost (Tom, 2026-11-25). devel already holds the APK signing
  key, so this adds no new trust.
- **The backup CA** is trusted by the APK too, so if the main CA key is
  **lost**, server certificates come from the backup without a new APK.
  It doesn't help if the main key **leaks** (phones still trust it): that
  needs a new APK.
- **The server certificate lasts 13 months.** Android doesn't check
  whether one of our certificates was withdrawn, so a stolen
  `server.key` keeps working until its certificate ends; a short life
  limits that. Renewal: step 3 below once a year, then reload CC.

## The CA tool (`tools/rr3_ca.py`)

Run it **offline, on a PC**, with the cryptography package
(`pip install cryptography`).

1. Make the main CA once (asks for a passphrase of 12 characters or more):

   ```sh
   python3 tools/rr3_ca.py ca prr-ca
   ```

   - `prr-ca/prr-ca.key`: the CA's private key, encrypted. Keep it as in
     the table above.
   - `prr-ca/prr-ca.pem`: the CA certificate. Not secret; it goes into the
     APK.
2. devel makes the backup CA once, on his own PC, with its own name and
   his own passphrase, and sends Tom only `prr-ca-2/prr-ca.pem` (the
   certificate, not the key). Then the file for the APK (main first):

   ```sh
   python3 tools/rr3_ca.py ca prr-ca-2 --name "Project Resurrection CA 2"
   python3 tools/rr3_ca.py bundle keep_arcore.xml prr-ca/prr-ca.pem prr-ca-2/prr-ca.pem
   ```

   `keep_arcore.xml` replaces `res/raw/keep_arcore.xml` in the APK
   (`rr3_cleartext.py` v2, to do).
3. Make the server certificate (asks for the main CA's passphrase):

   ```sh
   python3 tools/rr3_ca.py server prr-ca cc-tls
   ```

   `cc-tls/server-chain.pem` and `cc-tls/server.key` go to CC on the box
   (`server.key` private to `user`). `cc-tls/server.pem` is the server
   certificate alone.
4. Check:

   ```sh
   python3 tools/rr3_ca.py check prr-ca/prr-ca.pem cc-tls/server.pem
   python3 tools/rr3_ca.py show cc-tls/server-chain.pem
   ```

A new server certificate (yearly, or after a leaked `server.key`) needs no
new APK: run step 3 again into a new folder. A new CA does.

The tool refuses to overwrite existing files.
