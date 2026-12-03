# Repoint: point a PRR lib at your own servers (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A Project Resurrection build talks to our servers: CC (Cloudcell syncs,
the login and the site's API), the asset CDN, the multiplayer master
server, and our website (the update popups, the main-menu tile, the
Community screen, the website login, the OMP ROOMS tab).
`tools/rr3_repoint.py` (v1.1, issue #1354, #1358, part of the open-source work
#1343) changes all of them in one step, so you can run your own servers
with your own copy of the game.

- **It has no hosts of its own.** Every host and URL is yours to give;
  a part you don't give an input for must be left out with `--parts`, so
  a lib can never point at our servers by accident.
- **It doesn't add features.** It changes the hosts and URLs of the
  patches a PRR lib already has; a lib without one (for example a
  develified lib without the update link) is refused for that part.
- **It changes the lib only.** The APK side (your CA in the network
  config) and your signing key are separate steps: `apk-config` prints
  the commands.

Every patch it uses is untested in game with hosts other than ours.

## What you need

- A **DNS name** for CC: https certificates made with `rr3_ca.py` hold no
  IP address. At most 23 characters. With part `https` (and a CC port
  other than 80) an IPv4 address or a name without a dot is refused. CC
  on plain http (`--cc-port 80`, or `https` left out of `--parts`) can
  take one; `apk-config` then allows plain http to that host
  (`rr3_cleartext.py --http-host`).
- A multiplayer master server host (at most 26 characters), UDP port
  62000 by default. The game server port (62001) is not in the lib: your
  master server sends it.
- An asset (CDN) host, https on 443. The game copies exactly 25
  characters: a shorter name gets a user name in front
  (`cdn.example.org` → `rr3rr3rr3@cdn.example.org`, which the server
  ignores). A name of 24 characters can't be padded and one over 25
  doesn't fit.
- Your site's address, `--site-url` (at most 27 characters; a trailing
  `/` is dropped; it needs a host and takes no `?query` or `#fragment`,
  because the tool adds paths after it). The tool opens `SITE/update` from the update popups (at most 31
  characters; give `--update-url` if yours is longer), `SITE` from the
  tile and the Community website button, `SITE/prr/login?...` for the
  website login (CC answers it, so `SITE/prr/login` must reach CC), and
  `SITE/rooms` from the ROOMS tab (`--rooms-url` to change it). The
  login base can't hold `%`, `{` or `}` (it is part of a format string).
- **https for the site.** The website login and the ROOMS tab open in the
  in-game WebView, and the APK's network config v2
  (`cleartextTrafficPermitted="false"`) most likely blocks plain http
  there (not verified in game). `http://` is allowed, with a warning;
  use `https://`.

## Use

```
# Repoint every part (ports default to 62002 for CC and 62000 for MP):
python3 tools/rr3_repoint.py patch libRealRacing3.so out.so \
    --cc-host rr3.example.org --cdn-host cdn.example.org \
    --mp-host rr3.example.org --site-url https://rr3.example.org

# What a lib points at, part by part:
python3 tools/rr3_repoint.py check out.so

# Only some parts:
python3 tools/rr3_repoint.py patch in.so out.so --parts mp --mp-host mp.example.org

# The APK side for your CC host (prints commands, runs nothing):
python3 tools/rr3_repoint.py apk-config --cc-host rr3.example.org
# CC on plain http (port 80 or no part https): plain http allowed to it
python3 tools/rr3_repoint.py apk-config --cc-host 192.0.2.10 --cc-port 80
```

The parts are `cc`, `https`, `cdn`, `fallback`, `mp`, `update`, `tile`,
`community`, `login` and `rooms` (all by default). Nothing is written when
any input or any part is wrong.

Part `cc` always writes sync v2: a lib with sync v1 is upgraded.

The in-game updater (private, not in the public tools) intercepts only PRR's update
URL. With a repointed update URL the update popups open the phone's
browser on your page instead.

`rr3_build.py patches` tells a repointed lib from PRR's: the URL parts
report a URL other than PRR's, e.g. `update-link@v1 url=https://rr3.example.org/update`
(`prr-tile@v1 url=...`, `community@v2 url=...`, `prr-login@v5 url=BASE`);
with PRR's URLs the entries are unchanged.

Then put the lib into your APK, add the network config from
`apk-config`, and sign the APK with your own key (players are keyed by
an Android id that depends on the signing key).

## The patch tools behind it

Each part is the patch tool that owns it, run in the same process:

| Part | Tool | Option |
|---|---|---|
| cc, https, cdn, fallback | `rr3_cc_local.py` | `--host`, `--port`, parts `sync` (v2), `https`, `cdn`, `fallback` |
| mp | `rr3_omp.py` part `host` | `--mp-host`, `--mp-host2`, `--mp-port` |
| update | `rr3_update_link.py` | `--url` (new, at most 31 characters) |
| tile | `rr3_prr_tile.py` | `--url` (new, at most 27) |
| community | `rr3_community.py` | `--site-url` (new, at most 27; the other links stay) |
| login | `rr3_prr_login.py` | `--url-base` (new, at most 30) |
| rooms | `rr3_omp_leaguecard.py` | `--rooms-url` (at most 127) |

The four new options keep the tools' default output byte for byte, so
they are not new patch versions; `check` in each tool shows the URL the
lib has. `rr3_cc_local.py --port` (8080) and `rr3_omp.py --mp-port`
(60000) keep their old defaults; `rr3_repoint.py` uses 62002 and 62000.
The servers' defaults match it since CC v7.01 and MP v0.54 (62002, 62000 / 62001; #1362).

Every byte each part writes: [details/repoint-details.md](details/repoint-details.md).

## iOS (`ios/tools/rr3_ios_repoint.py`)

The iOS twin (v1.1, 2026-12-02, issues #1366, #1372) does the same for a PRR iOS
executable (the decrypted `Payload/RealRacing3.app/RealRacing3` of the
14.0.1 IPA, with PRR's iOS patches):

```bash
python3 ios/tools/rr3_ios_repoint.py patch RealRacing3 RealRacing3.out \
    --cc-host rr3.example.org --ca ca-bundle.pem --cdn-host cdn.example.org \
    --mp-host rr3.example.org --site-url https://rr3.example.org
python3 ios/tools/rr3_ios_repoint.py check RealRacing3.out
```

Same inputs, defaults (62002, 62000) and rules as Android, with these
differences:

| | Android (lib) | iOS (executable) |
|---|---|---|
| Your CA | in the APK's network config (`apk-config` prints the `rr3_cleartext.py` command) | in the executable: part `trust` (`rr3_ios_cc_trust.py`) pins `--ca` for `--cc-host`; needs `debug-menu` `nosales` in the file; the pinned host must be the sync host (below) |
| CDN host | exactly 25, padded with `user@` | at most 25, as it is (read with `strlen`); the fallback is still exactly 25, padded |
| Second MP host | `--mp-host2` | none |
| Site URL limits | update 31, tile 27, community 27, login 30 | update 207, tile 27, community 47, login 65 |
| Plain http in the in-game browser | most likely blocked (network config v2) | the IPA allows it (`NSAllowsArbitraryLoads`); not tested; https recommended |

**The CA pin must match the sync host** (v1.1, #1372). When the result
syncs over https (part `https` in the file or in the run, CC port not 80)
and the run has part `cc`, `trust` or `https`, the host `trust` pins must
be the host CC syncs to; otherwise the run is refused, since every sync
would fail TLS. The pinned host is `--cc-host` when `trust` runs, else the
file's own; the sync host is `--cc-host` when `cc` runs, else the file's
own. So on a file already repointed, move `cc` and `trust` together
(`--parts cc,trust --cc-host NEW --ca ca-bundle.pem`): `cc` or `trust`
alone to another host is refused. `--cc-host` with part `https` but
neither `cc` nor `trust` is refused too (it would be ignored).

Use one `--site-url` of at most 27 characters if you repoint both an APK
and an IPA. After patching, put the executable back in the IPA
(`Payload/RealRacing3.app/RealRacing3`; an `.ipa` is a zip) and re-sign
the IPA with your own certificate: any change breaks the signature, and
the tool signs nothing. iPhones also need the iOS asset set on your CDN
(`ios/tools/README.md`, `tools/rr3_ios_asset_set.py`), as PRR's.

New URL options on the iOS tools (default output unchanged, not new patch
versions): `rr3_ios_prr_tile.py --url`, `rr3_ios_community.py --site-url`,
`rr3_ios_prr_login.py --url-base`; `rr3_ios_update_link.py --url` and
`rr3_ios_omp_leaguecard.py --rooms-url` existed and now check URLs as
Android's. A custom URL shows as ` url=URL` in each tool's `patches`
entry (`update-link@v1=URL` until 2026-12-02).

## Status

v1.1 (2026-12-02, #1358): input checks and messages only (https host
check, site URL checks, `{ } %` in the login base, the http warning,
`apk-config --cc-port/--parts`) and `url=` in the URL tools'
`contents()`; the bytes it writes are the same as v1.

v1 written 2026-12-02 with a test (`tools/tests/rr3_repoint_test.py`,
made-up hosts); the URL options are checked in the emulator. Not tested
in game with other hosts.

v1.2 (2026-12-02, #1372): input checks only. `--rooms-url` (and SITE/rooms)
needs a host like the other URLs (`rr3_omp_leaguecard.py` now checks with
`rr3_url_slot.check_url`), and a URL whose host is empty brackets
(`https://[]/`) has no host. Same bytes as v1.1.

iOS v1.1 (2026-12-02, #1372): the CA pin must match the sync host (above);
the same bytes as v1.0 for every run it accepts. The test adds the
refused runs (cc alone, trust alone, https on a wrong pin, `--cc-host`
with https alone) and the ones that pass.

iOS v1.0 (2026-12-02, #1366): `ios/tools/tests/rr3_ios_repoint_test.py`
(made-up hosts; repoints the private i09 build when it is there); the
iOS URL options are checked in the emulator on i00's code. Not tested on
an iPhone.
