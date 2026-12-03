# https between the game and our server (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../cc-https.md](../cc-https.md). Research, disassembly and
decisions: [../../analysis/cc-https.md](../../analysis/cc-https.md).
Issue #1015.

## Decisions (Tom, 2026-11-25)

- Keep `servers.example.org:62002` (direct, no Cloudflare; devel can't
  use 443). CC serves http (old builds) and https on that one port, told
  apart by the first byte of a connection (`0x16` = TLS).
- Our own CA in the APK, trusted only for `servers.example.org`; no
  Let's Encrypt.

## `tools/rr3_ca.py` v1

| Command | Makes / does |
|---|---|
| `ca DIR [--name]` | `DIR/prr-ca.key` (EC P-256, PKCS#8 PEM, encrypted with the passphrase, mode 0600) and `DIR/prr-ca.pem` |
| `server CADIR OUT` | `OUT/server.key` (EC P-256, PKCS#8 PEM, not encrypted, 0600), `OUT/server.pem`, `OUT/server-chain.pem` (server then CA) |
| `bundle OUT CA…` | the APK's CA file (`res/raw/keep_arcore.xml`): the CA certificates as PEM, in the order given (main, then backup); refuses a certificate that is not a CA, or two with the same name or key |
| `show FILE` | each certificate in a PEM or DER file: subject, issuer, dates, CA or not, DNS names, SHA-256 fingerprint, SHA-256 key pin (`sha256/<base64 of the SubjectPublicKeyInfo hash>`, the form Android's `<pin>` uses) |
| `check CA CERT [--host]` | CERT issued and signed by CA, both valid now, CERT not a CA, `--host` among its DNS names, server use allowed; exit 1 with `BAD:` lines otherwise |

Options: `--host` (default `servers.example.org`), `--days` (CA 3650,
server 397; a server certificate never outlives its CA), `--name` (CA
name, default `Project Resurrection CA`; the backup is `Project
Resurrection CA 2`),
`--passphrase-env VAR` (read the passphrase from an environment variable,
for scripts and the test), `--no-passphrase` (CA key unencrypted, tests
only). The passphrase must be 12 characters or more when typed.

### What the certificates contain

| | CA (`prr-ca.pem`) | Server (`server.pem`) |
|---|---|---|
| Subject | `CN=Project Resurrection CA, O=Project Resurrection` (backup: `CA 2`) | `CN=servers.example.org, O=Project Resurrection` |
| Key | EC P-256 | EC P-256 |
| Signature | ECDSA SHA-256, self-signed | ECDSA SHA-256 by the CA |
| Valid | 1 h before creation to +10 years | 1 h before creation to +397 days (cut to the CA's end) |
| Basic constraints (critical) | CA, path length 0 (it can sign server certificates, not other CAs) | not a CA |
| Key usage (critical) | certificate sign, CRL sign | digital signature |
| Extended key usage | none | TLS server |
| Subject alternative name | none | DNS `servers.example.org` |
| Key identifiers | subject key id | subject key id, authority key id |

The hour before creation covers a phone whose clock is slightly behind.
Android checks the host name only in the subject alternative name, which
is why the server certificate has one. EC P-256 with ECDSA SHA-256 works
on every Android version the game runs on.

No name constraints on the CA: the APK's network config trusts it only
for `servers.example.org`, so they would add nothing on the phone.

### Lifetimes

- **CA: 10 years.** Changing it means a new APK for everyone.
- **Server: 397 days** (Tom, 2026-11-25; was 5 years in the first draft).
  Android doesn't check revocation for a CA an app brings in its network
  config, so a stolen `server.key` is trusted until its certificate ends;
  replacing the certificate on the box doesn't stop it. A yearly renewal
  (offline signing, then a CC reload) limits that.
- Browsers cap public certificates at about a year; that rule doesn't
  apply here. Not yet checked on a phone (b62 test).

### Two CAs in the APK

Android reads every certificate in the raw file and trusts each one as an
anchor. Two CAs with the same name could confuse the lookup by issuer
name, so the backup has its own name (`bundle` refuses two with one name
or one key). The test connects a client trusting the bundle to a server
signed by either CA.

### Test

`python3 tools/tests/rr3_ca_test.py` (needs cryptography): makes a CA and
a server certificate in a temporary folder; checks the key is encrypted
and private, files are never overwritten, a wrong passphrase is refused,
`check` passes and fails for another host, a CA used as a server
certificate and another CA with the same name; then a real TLS handshake
on 127.0.0.1 with Python's `ssl` module (as CC will serve it): a client
trusting only our CA connects to `servers.example.org`, and is refused for
another name, with another CA, and with only the system CAs.

Cross-checked on 2026-11-25 with OpenSSL 3.0.13:
`openssl verify -CAfile prr-ca.pem -verify_hostname servers.example.org
-purpose sslserver -x509_strict server.pem` gives `OK`.

## Still to do (b62)

See the table in the summary and
[analysis/cc-https.md](../../analysis/cc-https.md) §1–§3, §5.
