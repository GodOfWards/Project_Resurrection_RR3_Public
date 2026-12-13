# APK verification: devel's signing certificate and the published APKs' hashes (research, 2026-11-27)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1015, proposal 1 ("publish verification info"). Background:
apk-safety.md §2. This note checks the APKs on devel's site
against `tables/builds.csv` and against the digest CC trusts. It also drafts
the player text for the guides session. Nothing was built or signed, and
`builds.csv` was not edited.

## Method

- Each APK whose `builds.csv` row has a URL on devel's site was downloaded
  (2026-11-27), each into its own empty folder. b61 has no URL in its row,
  but its file is on the site, so it was checked too.
- Tools: `md5sum`, `sha256sum`, `apksigner verify --print-certs -v`
  (apksigner 31.0.2). Validity and serial come from the v2 block's
  certificate, read with `openssl x509`. The lib inside each APK
  (`lib/arm64-v8a/libRealRacing3.so`) was md5'd and matched to a
  `builds.csv` `lib_md5`.

## Results

### Which files are online

| Build | URL in `builds.csv` | HTTP |
|---|---|---|
| b42 | `https://content.example.org/rr3-b42.apk` | 200 |
| b48 | `https://rr3-assets.example.org/rr3-b48.apk` | 404 |
| b52 | `https://rr3-assets.example.org/rr3-b52.apk` | 404 |
| b55 | `https://rr3-apk.example.org/thebigone.apk` | 404 |
| b56 | `https://rr3-apk.example.org/rr3-b56.apk` | 404 |
| b57 | `https://rr3-apk.example.org/rr3-b57.apk` | 200 |
| b58 | `https://rr3-apk.example.org/rr3-b58.apk` | 404 |
| b59 | `https://rr3-apk.example.org/rr3-b59.apk` (also tried `?v=ee9305e2`) | 404 |
| b61 | none in the row; `https://rr3-apk.example.org/rr3-b61.apk` | 200 |
| b62 | none in the row; `https://rr3-apk.example.org/rr3-b62.apk` | 404 |

### The three files that are online

| Build | Size (bytes) | md5 | SHA-256 | Lib in APK | Matches `builds.csv`? |
|---|---|---|---|---|---|
| b42 | 107,595,375 | `cf19aa946d947064109d0be6561c6923` | `eecafaaaf6a3fa461eb3dd7df5155c07ca7482f0c52a9b6286a27d00a5dc88f2` | `ae1c4eda…` = b42 | md5 and size match. `apk_sha256` is empty in the row. |
| b57 | 107,546,420 | `af5bcf17823912c32a14188ea23a18ba` | `a47cfd0e9a6176f8e15f93edeffdfcdac91a150d5ff984025b4b1ecd0bcdb5fc` | `b46b1bcc…` = b57 | md5, SHA-256 and size all match. |
| b61 | 107,554,684 | `a12f03244914a56f3bc3184948e4aaa1` | `c8a52a9ba91ac2db1033f9e6bc93c5612191aabfe46be30d4038391185b0391c` | `cddeac01…` = b61 | **The row is out of date.** It has no APK hashes and says "devel-signed copy pending", but a devel-signed b61 is online. |

**No hash mismatch.** Every hash recorded in `builds.csv` matches its file.
The b42 SHA-256 and the b61 hashes are missing, not wrong.

Last-Modified headers: b42 2026-10-27, b57 2026-11-14, b61 2026-11-24.

### Signer (all three files are identical here)

| | |
|---|---|
| Verifies | yes |
| Schemes | v1 (JAR) **no**; v2 **yes**; v3 **yes**; v4 **no** (no `.idsig`); SourceStamp no |
| Signers | 1 (no v3 key-rotation lineage) |
| Subject | `CN=devel, OU=Networking, O=PRR3, L=east murica, ST=east coast usa, C=us` (self-signed) |
| Serial | `10E18A5210884AD0` |
| Valid | 2026-07-17 19:04:04 UTC to 2053-12-02 19:04:04 UTC |
| Key | RSA 2048 |
| **Cert SHA-256** | `0000000000000000000000000000000000000000000000000000000000000000` |
| Cert SHA-256 (with colons) | `00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00` |
| Cert SHA-1 | `e9cae5aa9fae8b41066f6f212c13b24ad7f1165b` |
| Public key SHA-256 | `c266cf916d583ff7fd74935db95ee88ca0a8a0792a3420f5e2fcc199e353ce15` |

**All the public APKs share one signer**, devel's.

### Compared with what CC trusts

The digest is the same everywhere:

- `tools/rr3-trusted-sigs.example.txt`: `devel 546c7c02…ab7b84`, the name
  that `--update-signer` (default `devel`) refers to.
- [docs/apk-signature-label.md](../docs/apk-signature-label.md): the same
  digest, read from `rr3-b42-devel.apk` on 2026-10-27.
- [docs/community-leaderboard-server.md](../docs/community-leaderboard-server.md):
  the `--trusted-sig` example.

**Match.** The live `data/trusted-sigs.txt` on devel's box was not read
(it is not in the repo).

### Notes for whoever publishes

- **No v1 signature.** Android 7.0 and newer check v2/v3, so this is fine.
  `keytool -printcert -jarfile` and the `unzip … META-INF/*.RSA` one-liner
  in `apk-signature-label.md` print **nothing** for these APKs. Use
  `apksigner`. (`apk-signature-label.md` belongs to another doc; a later
  docs PR can fix that line.)
- **The b42 file is still online** on `content.example.org`, and b61 is
  online even though it never went public (#1015, 2026-11-27). Only b57 is
  linked from the player pages. Taking old files down is devel's call.
- **b62** isn't on the site yet. Its SHA-256 can only be published once
  devel signs it. Run `rr3_build.py apk b62 FILE` on the signed file.

## Draft player text (for the guides session)

Public wording: no team names, issue numbers, repo links or ports. Hosts
are given as they are today. The guides session and Tom confirm the final
list.

---

### Is my download genuine?

Every official Project Resurrection APK for Real Racing 3 is signed with
the same key. Its certificate fingerprint never changes:

```
SHA-256: 00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00:00
```

If an APK or an installed game shows a different fingerprint, someone else
signed it. Don't install it.

**Official downloads** come only from our website and from
`rr3-apk.example.org`. Links shared anywhere else, including Discord
mirrors, file hosts and re-uploads, are not official.

#### On your phone (AppVerifier)

1. Install **AppVerifier** (free and open source, by soupslurpr; from its
   GitHub page, github.com/soupslurpr/AppVerifier).
2. Install the game, open AppVerifier, and pick **Real Racing 3**.
3. Paste the fingerprint above into the field. AppVerifier says **Verified**
   if it matches.

#### On a PC

Check the file's hash against the SHA-256 listed next to its download link:

```
sha256sum rr3-bNN.apk                  # Linux / macOS (macOS: shasum -a 256)
certutil -hashfile rr3-bNN.apk SHA256  # Windows
```

Check the signature (needs the Android SDK build-tools):

```
apksigner verify --print-certs rr3-bNN.apk
```

It should print `Signer #1 certificate SHA-256 digest:
0000000000000000000000000000000000000000000000000000000000000000`.

#### Download hashes

| File | SHA-256 |
|---|---|
| rr3-b57.apk | `a47cfd0e9a6176f8e15f93edeffdfcdac91a150d5ff984025b4b1ecd0bcdb5fc` |
| (next build) | (added when it is published) |

---

## Open (Tom / devel / guides session)

- Which hosts the page names as official. Today the site is
  `site.example.org`, APKs are on `rr3-apk.example.org`, and b42 is still
  on `content.example.org`.
- Whether b42 and b61 stay downloadable.
- Who adds the b42 SHA-256 and the b61 hashes to `builds.csv` (build
  coordinator), and whether b61's row should name its URL. **b61: done
  2026-12-09** (hashes and URL in its row; the file is gone, 404). The b42
  SHA-256: done 2026-12-09 (file re-hashed, same SHA-256 as above).
- Where the hash list lives on the site (next to each link, or one table).
- The AppVerifier steps come from its README. They haven't been tried on a
  phone, so try them before publishing.
