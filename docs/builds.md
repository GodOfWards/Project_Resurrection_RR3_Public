# Versions and build numbers (summary)

The game's own version (RR3 14.0.1) stays as it is. Every patched
`libRealRacing3.so` gets a build number (`b00` = develified, `b01`, `b02`,
...) and one row in `tables/builds.csv`: md5, the build it was made from, the patches in it, and whether it was tested
in game. `tools/rr3_build.py` tells you which build a library or APK is,
including the one installed on your phone. Detailed version (columns, rules,
every current build): details/builds-details.md
(every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The md5s only match libraries built from that APK's develified library.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Channels and the build tag (since 2026-10-27, issue #202)

A build carries a **channel**, and from b43 on a library shows its tag in
game: Settings reads `Real Racing 3 14.0.1 [PRR b43-alpha]`
([build-tag.md](build-tag.md), `tools/rr3_build_tag.py`).

| Channel | For | Where |
|---|---|---|
| `alpha` | dev team only | quick test builds, off GitHub |
| `beta` | open testing | devel's site (`content.example.org` or `rr3-assets.example.org`) while the repo is private |
| `stable` | everyone | devel's site while the repo is private; confirmed in game, no open bug issue against it |
| `support` | selected support players | distributed directly to those players |

GitHub Releases are not used yet: the repo is private, so the public can't
reach them (Tom, 2026-10-28). A public build's `builds.csv` row records
its download URL and APK md5.

**Devel signs every APK** that goes to anyone, every channel, the dev team
included (Tom, 2026-10-28). Android gives each signing key its own Android
id, and our server keys players by it, so one key keeps every player's
times, username and member id across builds. An APK Tom signs with his own
key is for his phone only.

- The tag is `PRR` + the build's own number + the channel.
- The tag is inside the library, so a new channel is a new build: the same
  code goes b43-alpha, then b44-beta, then b45-stable, each with its own
  row (base = the build before).
- No new `MAJOR.MINOR.PATCH` versions (Tom, 2026-10-27): the build number
  is unique and only goes up, and `beta` replaces `-testN`. The
  `version` column of `builds.csv` stays for the old builds and is left
  empty from now on.

## Server versions (CC, MP and their helpers)

Build numbers are for the game library. The server files (`rr3_cc_server.py`,
`rr3_mp_server.py`, `rr3_attest.py`, ...) carry their own version, in a
comment and a `VERSION` constant, bumped with every change to what they
answer (`CLAUDE.md`).

- The format is `MAJOR.MINOR`, both whole numbers: `5.9`, `5.10`, ..., `5.99`.
- **MINOR never reaches 100.** After `x.99` the next version is `(x+1).0`,
  so CC goes **v5.99 → v6.0 → v6.01 → v6.02** (Tom, 2026-11-12). From v6.01 the
  minor is written with two digits (Tom, 2026-11-13: "6.01 after 6.00"). This keeps
  `5.100` from being read as `5.10`, which was a real version, in logs,
  `docs/server-box.md`, issues and `changelog.d/` file names.
- The jump means nothing else: v6.0 is a normal next version, and only the
  number changes.
- Code that compares versions splits on the dot and compares whole numbers
  (`tools/tests/rr3_cc_stats_test.py`), never as text or as a float.
- The next free number is taken when a PR is about to merge, never reserved
  (`CLAUDE.md`, parallel sessions).

### Old version numbers (b04..b30)

Builds up to 0.6.0 also got `MAJOR.MINOR.PATCH`, like `0.5.0`: MINOR for a
new feature, PATCH for a fix, MAJOR `0`; `-testN` before a build was
confirmed, `+nodebug` without the debug menu. The last one is **0.6.0**
(`b30`, confirmed 2026-10-20). Never tested: `0.5.1-test1` (`b12`) and its
`+nodebug` variant `b11`.

## Which build is installed on my phone?

In Termux, from the repo folder:

```sh
python3 tools/rr3_build.py id --installed
```

It finds the installed APK with `pm path com.ea.games.r3_row` and reads the
library inside it. If `pm` doesn't work in plain Termux, use rish
(details).

## Which build is this file?

```sh
python3 tools/rr3_build.py id my.apk libRealRacing3.so something.so.gz
python3 tools/rr3_build.py list
```

An unknown md5 means the library is not in the table: not built from the
develified library, or built with a patch nobody numbered yet.

## iOS builds (since 2026-11-04, issue #299)

iOS builds are numbered **i00, i01, …** in their own table,
[`ios/tables/builds.csv`](../ios/tables/builds.csv), keyed by the md5 of the
executable `Payload/RealRacing3.app/RealRacing3` (never of an IPA: signing
changes it). `i00` is the clean decrypted 14.0.1 executable (md5
`07616e0d…`). The build tag is `PRR iNN-CHANNEL` (e.g. `PRR i01-alpha`); our
servers accept it from `rr3_build_policy.py` v1.2.

- Patch: the tools in `ios/tools/`, one per feature like Android (full
  build sequence: `ios/tools/README.md`; guide: `ios/docs/ios-patch.md`).
- Record: `python3 ios/tools/rr3_ios_build.py add FILE --name alpha --base i00`,
  which reads the `patches` column from the file (like `rr3_build.py add`).
  `patches FILE`, `id FILE` and `list` work as in `rr3_build.py`.
- Hand-out (decided by Tom, 2026-11-04): Tom shares only the patched
  executable (`RealRacing3-iNN-CHANNEL`); each tester puts it in their own
  IPA and signs it. No IPA is made or signed by us.

## When you make a new build

```sh
python3 tools/rr3_build_tag.py patch step.so new.so --channel alpha   # last patch: the tag
python3 tools/rr3_build.py patches new.so    # what it contains, from its bytes
python3 tools/rr3_build.py add new.so --name time-sync --base b42 --file "..."
```

A build handed out as an APK also records that APK's md5, SHA-256 and size
(columns `apk_md5`, `apk_sha256`, `apk_size`; issue #743), which CC's
update rules need: `python3 tools/rr3_build.py apk b58 rr3-b58-stable.apk`
(or `add … --apk FILE`), run on the devel-signed file. It refuses an APK
whose library isn't that build's.

The tag takes the next free number, the one `add` then gives the library,
so tag last and add right after. `add` fills the `patches` column from the
library itself (like `tt-laps=best@v4; store; …; build-tag=PRR b43-alpha`;
only revisions carry `@vN`) and adds the row as `untested`. Without a
version, `add` names the file `libRealRacing3-bNN-NAME.so.gz`. Add a line
to [CHANGELOG.md](../CHANGELOG.md). After testing in game, set `status` to
`confirmed` or `failed`; `superseded` is a build never installed whose
patches were confirmed later in another build (b44–b47). To move a confirmed build to the next channel,
re-tag its library (`--channel beta`): that is a new build with its own row.

**Public builds and the in-game updater** (Tom, 2026-11-16, #743): for a
build that goes out to players, the build coordinator also adds the new
APK to CC's update rules (`data/rr3-update.json`, CC v6.16
`--update-rules`, auto-update.md), in the same step as
the allowlist:

- record the APK's md5, SHA-256 and size and its URL on devel's site in
  its `builds.csv` row;
- add the APK under `apks`, and a rule from the previous public build's
  APK md5 to it, first `"to": "testers"`;
- once testers report no problems, widen the share: 10, 25, 50, then
  `"all"` (an edit of the file, no restart);
- remove the old build from the allowlist **by hand**, once the update
  reports (`/prr/api/status` `"update"`) show most players have moved.
  There is no automatic cut-off.

A rollback is a rule from the bad APK's md5 to the last good APK, `"to":
"all"`, `"required": true`. Only phones with `updater-dex`
(updater-dex.md) ask; older builds still need the
download page.

---

Detailed version: details/builds-details.md. Every detailed doc is in
[`details/`](details/).
