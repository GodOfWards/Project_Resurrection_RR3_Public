# APK signature label: the server can tell devel's APK from others (summary)

An APK with this change tells our Cloudcell server which key signed it, so
the server can label each request: **devel** (signed by devel), **other**
(re-signed, or another provider's APK) or **unknown** (an APK without the
change). It is one small change in the APK's Java code (smali); the game
library is not changed. Detailed version:
[details/apk-signature-label-details.md](details/apk-signature-label-details.md)
(every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status (2026-10-27):** spec decided in issue #143; server side in
`rr3_cc_server.py` v5.11 (label) and v5.13 (`--shadow-other`), deployed on
devel's box with `--trusted-sig` (v5.13; today's APKs log `apk unknown`,
as expected). The smali is **assembled and checked**: the patched
`classes2.dex` (md5 `f272adabe4b46debf12ce9e4e8d93765`) differs from b42's
(`6ede7f6afc5d315466441351585372bd`) only in this one method. Waiting for
devel's signed test build. **Works in game:** b50's own-key APK logs
`apk other (sig db89e3ca…)` on CC v5.29 (`tables/builds.csv` b50,
2026-11-03); devel's b48 APK had no label dex and logs `apk unknown`. From b45 (the open
beta, issue #225) devel put it in every APK he signed for others (devel,
2026-10-28).

**Who does what (from 2026-11-03, Tom):** Tom builds every APK, **with
the patched `classes2.dex`**, his own-key builds included (his digest is
in the server's `--trusted-sig` too, so a build without it is treated as
unknown/other). Devel only signs the APKs Tom makes; he changes nothing
else. The dex reads the signing key at run time, so the same patched dex
works under any key (it can be copied from an earlier APK that has it,
e.g. `rr3-b49-support.apk`; check md5 `f272adab…`).

**A label, not proof.** The certificate digest is public (anyone can read
it from devel's APK), so a modder can make their APK send it. The label
stops casual re-signed copies only. Real proof is Android key attestation
(issue #204, key-attestation.md; server side in CC v5.38, phone side not written yet).

## How it works

- The game already asks Java for the Wi-Fi MAC address
  (`GetInfo.GetDeviceMacAddress()`) and sends it as the first device string
  of every Cloudcell request. Android has answered `02:00:00:00:00:00` on
  every phone since Android 6.
- The change makes that method return `sig:` + the SHA-256 of the APK's
  signing certificate (64 lowercase hex digits), or `sig:none` if it can't
  read it.
- The server compares it with the digests given with `--trusted-sig`.

The lib's other uses of the MAC (an info panel, a hash of it, a fallback
id used only without an Android id) are listed in
[`analysis/apk-identification.md`](../analysis/apk-identification.md).
Nothing found keys a save, login or encryption on it.

## Use

1. **APK (Tom, every build):** use the patched `classes2.dex` (md5
   `f272adabe4b46debf12ce9e4e8d93765`; made from the method in the details
   doc, or copied from an APK that has it), then align and sign as usual.
   Devel only signs.
2. **Digest:** devel's signing certificate (key alias `ALIAS_NA`,
   `CN=devel, O=PRR3`; read from `rr3-b42-devel.apk` on 2026-10-27) is

       0000000000000000000000000000000000000000000000000000000000000000

   Tom's own key (his own-key builds, e.g. `rr3-b50.apk`; read
   2026-11-03 with `apksigner verify --print-certs`):

       0000000000000000000000000000000000000000000000000000000000000000

   **Both** are in the server's key file `data/trusted-sigs.txt`
   (`--trusted-sigs`, server v5.29; example:
   `tools/rr3-trusted-sigs.example.txt`), named `devel` and `tom`, so the
   log says `apk devel` or `apk tom`. Until 2026-11-03 the box had only
   devel's, so Tom's builds logged as `apk other`.

   Public: it is in every APK devel signs. To read it from any APK:
   `apksigner verify --print-certs devel.apk` ("certificate SHA-256
   digest"), or in Termux (`pkg install unzip openssl-tool`)
   `unzip -p devel.apk 'META-INF/*.RSA' | openssl pkcs7 -inform DER -print_certs | openssl x509 -noout -subject -fingerprint -sha256`
   (with colons; either form works). A new signing key gets a new line in
   the key file (no restart needed).
3. **Server:** `--trusted-sigs data/trusted-sigs.txt` (v5.29) on the
   `rr3_cc_server.py --answer` command line: one `name digest` per line,
   re-read when the file changes. Each request's log line then reads
   `apk <name>` (`apk devel`, `apk tom`), `apk other (sig 1a2b3c4d..)`,
   `apk other (sig:none)` or `apk unknown`. The older `--trusted-sig
   <digest>` (repeatable) still works; its keys log `apk trusted`.

**Policy** (decided 2026-10-27, issue #143): **log only**. Nothing is
refused or hidden, and players see nothing in game. Shadowing is built
but **off**: with `--shadow-other` (`rr3_cc_server.py` v5.13, needs
`--trusted-sig`) a player whose latest request is `apk other` would be
**shadowed**: they sync and race as before and see their own times,
ghosts and mail, but nobody else sees their leaderboard rows, gets their
ghosts or is mailed about their times; a later request from devel's APK
(or one without the change) makes them visible again. Devel is
the only one who signs public APKs, so `apk other` means the APK is not an
official public build: a re-signed copy, another provider's, or a team
member's own test build (add that key as a second `--trusted-sig` if
wanted). `apk unknown` (APKs from before the smali change) is served as
today until a cut-off is set; the cut-off itself (a later option) only
changes the label. **Rollout:** the smali goes into one test build first
(two phones, check for `apk devel` and a normal game), then into the next
public build.
