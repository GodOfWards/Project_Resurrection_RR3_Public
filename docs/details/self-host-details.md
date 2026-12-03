# Self-host: run your own Real Racing 3 servers (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../self-host.md](../self-host.md). This page has every step and
command, the limits each tool checks, and the source for each Tailscale
fact. Tool versions checked for this page: `rr3_cc_server.py` v7.01,
`rr3_mp_server.py` v0.54, `rr3_repoint.py` v1.2,
`ios/tools/rr3_ios_repoint.py` v1.1, `rr3_ca.py` v1, `rr3_cleartext.py`
(network config v2). Flags were read from each tool's `--help` on
2026-12-03.

**Untested end to end.** Each step below says what has been tested. When
nothing is said, assume the step is untested with a self-hosted server.

Every host below is a placeholder. `rr3.tail1234.ts.net` stands in for
your Tailscale name, and `*.example.org` for a public one. Replace them
with your own.

## 1. What you need

| Item | Where it comes from | Notes |
|---|---|---|
| The APK, the lib (`lib/arm64-v8a/libRealRacing3.so`) and the game data | your own copy | This project ships no game files. `rr3_repoint.py` needs a lib that already has Project Resurrection's patches: it changes their hosts and URLs and refuses a part whose patch isn't in the lib ([repoint.md](../repoint.md)). |
| A machine for CC and MP | yours: a PC, a home server, a VPS | Python 3 and `pip install cryptography` (CC needs it for TLS, and `rr3_ca.py` needs it). No minimum Python version is written down in this repo. |
| This repo's `tools/` folder | a checkout of this repo | Run CC and MP from the same `tools/` folder. CC needs `rr3_cc_blob.py` for `--answer`. Both servers import `rr3_build_policy.py` and `rr3_custom_rooms.py` from next to them. Both default to the shared `data/` folder next to the scripts. |
| A DNS name for CC | Tailscale MagicDNS, your domain, or dynamic DNS | At most 23 characters. https needs a name: `rr3_ca.py` puts no IP in certificates, and with part `https` `rr3_repoint.py` refuses an IPv4 address or a name without a dot for `--cc-host` (unless `--cc-port 80`). |
| An APK signing key | `keytool` / `apksigner`, made once | Keep it and always sign with it. Android gives each signing key its own Android id, and CC keys players by it ([member-move.md](../member-move.md), "Why a player gets a new member id"). A build you sign is a separate player identity from a build anyone else signs. A phone moving between them starts as a new player. |

## 2. Ports and defaults

| Port | Server | Flag (default) | Lib side |
|---|---|---|---|
| TCP 62002 | CC: `POST /CC_Sync.php`, `/time`, ghost and save uploads, `/prr/...` | `--port` (62002 since v7.01, was 8080) | `rr3_repoint.py --cc-port` (62002). Part `https` makes every port but 80 use https. |
| UDP 62000 | MP master | `--port` (62000 since v0.54, was 60000) | `rr3_repoint.py --mp-port` (62000) |
| UDP 62001 | MP game server | `--game-port` (62001) | not in the lib: the master sends it |
| TCP 443 | your CDN host (asset packs) and your site, if you have them | not CC or MP | `--cdn-host`, `--site-url` |

CC listens on `--bind 127.0.0.1` by default (this machine only). For
phones, give `--bind 0.0.0.0` or the address phones reach. MP listens on
`0.0.0.0` by default.

A lib made with `rr3_cc_local.py` or `rr3_omp.py` alone keeps those
tools' own defaults (8080, 60000). Then pass `--port 8080` to CC and
`--port 60000` to MP ([server.md](../server.md)).

## 3. Host names and limits

These are the checks `rr3_repoint.py patch` makes before it writes
anything ([repoint.md](../repoint.md)). If any check fails, nothing is
written.

| Input | Limit | Notes |
|---|---|---|
| `--cc-host` | 23 characters | A DNS name when part `https` is in (the default) |
| `--mp-host` | 26 characters | A name or an IPv4 address. The game tries the text as an IPv4 address first, else resolves it ([analysis/online-multiplayer.md](../../analysis/online-multiplayer.md), section 2). |
| `--mp-host2` | 22 characters, optional | the debug menu's second MP server |
| `--cdn-host` | exactly 25 after padding | A shorter name is padded with a user name and `@` (`rr3rr3rr3@cdn.example.org`). 24 can't be padded and over 25 doesn't fit. Https on 443, no port. |
| `--fallback-host` | as `--cdn-host` | defaults to `--cdn-host` |
| `--site-url` | 27 characters (tile, Community); 30 (login base) | `https://` plus the host. No `?query` or `#fragment`, and a trailing `/` is dropped. |
| `--update-url` | 31 characters | defaults to `SITE/update` |
| `--rooms-url` | 127 characters | defaults to `SITE/rooms` |

**Tailscale names.** The name is `MACHINE.TAILNET.ts.net`. The machine
part comes from the device's hostname and can be changed in the admin
console or the CLI. The tailnet part is `tail` followed by a random hex
ID, or a name you pick from Tailscale's generated ones ([Tailscale: tailnet
names](https://tailscale.com/docs/concepts/tailnet-name)). Tailscale's
docs don't give the ID's length, so count your own name. Worked example
with `rr3.tail1234.ts.net` (19 characters):

| Input | Value | Fits? |
|---|---|---|
| `--cc-host` | `rr3.tail1234.ts.net` | 19, at most 23: yes |
| `--mp-host` | `rr3.tail1234.ts.net` | 19, at most 26: yes |
| `--cdn-host` | `rr3.tail1234.ts.net` | 19: padded to 25 by the tool |
| `--site-url` | `https://rr3.tail1234.ts.net` | 27: yes, exactly |
| `--update-url` | `SITE/update` would be 34 | no: give `--update-url https://rr3.tail1234.ts.net/u` (29) |

If your full name is longer than 23, rename the machine (for example to
`rr3`). Check `--cdn-host` too: a name of exactly 24 characters is
refused.

## 4. Route 1: Tailscale (recommended for a private server)

### Why

- No port forwarding: phones reach the server over the tailnet.
- Your home IP is not shown to the players.
- It works behind CGNAT and on mobile data (CC on b24,
  [cloudcell-test-server.md](../cloudcell-test-server.md) "Over the
  internet").
- Traffic between devices is encrypted.
- Only people you share the machine with can connect at all.

**Tested:** CC over Tailscale with b24 (plain http, 2026-10-15), and the
first multiplayer lobby tests over Tailscale with b34 (2026-10-21,
[multiplayer.md](../multiplayer.md)). Both ran in one person's own
tailnet and reached the server by its Tailscale IP address, not a name.
Machine sharing, MagicDNS name resolution in game, https with your own
CA, and a repointed lib have **not** been tested.

### Tailscale facts this route relies on

Checked against Tailscale's docs on 2026-12-03. Plans and features
change, so check the linked pages before you rely on them.

| Fact | Source |
|---|---|
| The free Personal plan allows up to 6 users in a tailnet, with unlimited user devices, and is for non-commercial use only. | [Tailscale: free plans](https://tailscale.com/docs/account/manage-plans/free-plans-discounts), [Tailscale: pricing](https://tailscale.com/pricing?plan=personal) |
| Sharing a machine "doesn't increase the user count of your tailnet". Inviting a user to the whole tailnet does. | [Tailscale: inviting users vs sharing a device](https://tailscale.com/docs/reference/inviting-vs-sharing) |
| An Owner, Admin or IT admin shares a machine from the Machines page of the admin console, by email or link. Unused invite links expire after 30 days. The recipient accepts from their own Tailscale account. Revoking a share is done on the same page. | [Tailscale: share your machines](https://tailscale.com/docs/features/sharing) |
| The recipient gets access to only the shared machine, and nothing else in your tailnet. | same |
| Shared machines are quarantined by default: they can answer incoming connections but cannot start connections. | same |
| Shared machines can only be reached by their full name, `<hostname>.<tailnet-name>.ts.net`. | same |
| MagicDNS is a per-tailnet setting. A friend's own tailnet needs it on to reach a shared machine by name ("If your tailnet has MagicDNS enabled, you can access machines over MagicDNS regardless of the other tailnet's settings"). Tailnets created on or after 2022-10-20 have it on by default. | [Tailscale: MagicDNS](https://tailscale.com/docs/features/magicdns), [Tailscale: share your machines](https://tailscale.com/docs/features/sharing) ("Sharing and MagicDNS") |
| MagicDNS gives each machine a name from its machine name. A new tailnet gets the name `tail<ID>.ts.net`, and you can switch to a generated name. | [Tailscale: tailnet names](https://tailscale.com/docs/concepts/tailnet-name) |
| `tailscale cert` gets a Let's Encrypt certificate for `MACHINE.TAILNET.ts.net`. It needs HTTPS enabled in the admin console. It expires after 90 days, and you renew it yourself. Machine and tailnet names go into the public Certificate Transparency ledger. | [Tailscale: enabling HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates.md) |
| Android runs only one VPN connection at a time: a new one deactivates the existing one. | [Android: VpnService](https://developer.android.com/reference/android/net/VpnService), [Android: VPN guide](https://developer.android.com/develop/connectivity/vpn) |

What this means for an RR3 server:

- **Up to 6 users is about your own tailnet.** Friends who accept a
  machine share use their own accounts and don't count as your users.
- **Quarantine fits CC and MP.** Both only answer phones that contacted
  them first. MP relays race packets to phones already connected to it.
  This has not been tested through a share.
- **Use the full name** (`rr3.tail1234.ts.net`) in every input. Short
  names don't reach a shared machine.
- **Each friend needs MagicDNS on in their own tailnet** (DNS page of
  their admin console; on by default for tailnets made since
  2022-10-20). Without it the name doesn't resolve on their phone.
- **Every player keeps the Tailscale app on while playing.** It takes
  Android's only VPN slot, so no other VPN can run at the same time.
- **IPv6, untested.** MagicDNS may also answer with the machine's
  Tailscale IPv6 address. The servers below listen on IPv4. If MP doesn't
  connect, try `--mp-host` with the server's Tailscale IPv4 address
  (`tailscale ip -4`).

### Set-up

1. Install Tailscale on the server and sign in. Rename the machine to a
   short name (Machines page, or the CLI) so that the full name fits
   section 3.
2. Check that MagicDNS is on (DNS page of the admin console). Read the
   full name from the Machines page.
3. For each friend: on the Machines page, share the server machine (email
   or link). The friend installs Tailscale on their phone, signs in with
   their own account and accepts. They check that MagicDNS is on in
   their own tailnet too.
4. On the server's firewall, allow TCP 62002 and UDP 62000-62001 from the
   Tailscale interface. Leave the router alone.
5. Start CC and MP bound to the Tailscale address (section 8):
   `--bind "$(tailscale ip -4)"`. Then only the tailnet reaches them.

### Certificates on Tailscale

- **CC:** your own CA (`rr3_ca.py`, section 7). The APK's network config
  v2 trusts only your CA for the CC host, by design: no public CA can
  stand in for your server ([cc-https.md](../cc-https.md)). A
  `tailscale cert` certificate on the CC host would fail there. This
  follows from the config and has not been tested.
- **CDN host:** if it is the same name as the CC host (as in the example
  above), the same rule applies. The network config is per host, not per
  port, so serve 443 with the certificate from your own CA too. A
  different host name falls under the phone's normal (system) CAs, where
  a `tailscale cert` certificate would be trusted. Whether the game's
  asset downloads honour the APK's network config has not been checked,
  so test a download before you rely on either.
- **You don't need `tailscale cert` for CC or MP.** Turning on Tailscale
  HTTPS publishes your machine and tailnet names in the Certificate
  Transparency log.

## 5. Route 2: a public server

A VPS with a public DNS name (`rr3.example.org`), or a home machine with
port forwarding and dynamic DNS.

- **Ports:** forward or open TCP 62002 and UDP 62000-62001. Start CC with
  `--bind 0.0.0.0`.
- **Home + dynamic DNS:** every player sees your home IP. It doesn't
  work behind CGNAT (if the router's WAN address differs from the address
  a "what is my IP" site shows, you're behind CGNAT). The name must fit
  23 characters for `--cc-host`
  ([cloudcell-test-server.md](../cloudcell-test-server.md) "Over the
  internet").
- **Certificates:** the same as section 7: your own CA for the CC host.
- **Who gets in.** Anyone with a build pointed at you can connect. CC
  has these controls (`--help` of each server):

| Control | Flag | What it does |
|---|---|---|
| Build allowlist | CC and MP `--build-allowlist FILE` | Only exact build labels in FILE (`PRR bNN-channel`, iOS `PRR iNN-channel`, one per line) may sync, upload ghosts or get a game server. Missing or unknown labels are denied. The file reloads about once a second, and a missing file at start stops the server ([build-policy.md](../build-policy.md)). Your lib's label is the build tag it already has: `rr3_build_tag.py check LIB`, or Settings in the game. |
| Admit file | CC `--build-admit-file FILE` + MP `--admit-file FILE` (the same file) | CC writes the IP of every allowed sync, kept 15 minutes. MP then answers only those IPs. A missing file admits nobody. CC's `--build-admit-file` needs `--build-allowlist`: without it CC refuses to start. |
| Blocklist | `--blocklist FILE` (default `data/blocklist.txt`) on CC and MP | `member N` and `ip A.B.C.D` / `ip A.B.C.0/24` lines are refused. A missing file blocks nobody. |
| New players per IP | CC `--new-players-per-ip N` (default 10 an hour) | Limits how fast new players are added |
| Connections per IP | CC `--per-ip N` (default 0, no cap) | Players behind one carrier NAT share an IP |

**Without attestation, a label is only a claim.** A self-hosted CC runs
`--answer` without key attestation (that plugin is private, section 10).
A modified game can send any build label or member id. MP's `--help` says
of the member id: "fine for tests, not for a public server".

## 6. Route 3: LAN only

All phones on the same Wi-Fi as the server.

- **With https:** you still need a DNS name the phones resolve to the
  server's LAN address. Use your router's local DNS, if it has one, or a
  record in a domain you own. Some routers block public names that
  resolve to LAN addresses. Untested.
- **Plain http:** leave part `https` out (`--parts` without `https`) and
  keep the default `--cc-port 62002`: CC answers plain http on its
  usual port. (`--cc-port 80` also gives plain http, but then CC must be
  started with `--port 80`, which needs root or the bind capability, so
  this guide doesn't use it.) Then `--cc-host` may be an IPv4 address such as
  `192.0.2.10`, and `apk-config` prints the network config that allows
  plain http to that host only (`rr3_cleartext.py --http-host`). The
  phone's ids then cross your Wi-Fi unencrypted. This is how the first
  local tests ran ([cloudcell-test-server.md](../cloudcell-test-server.md)).

## 7. Step 1: your CA and the server certificate

Run on a PC, offline if you can (`pip install cryptography`). These are
the commands `rr3_repoint.py apk-config --cc-host rr3.tail1234.ts.net`
prints:

```sh
# Your own CA (once; keep ca/ off the server and out of any repo):
python3 tools/rr3_ca.py ca ca/ --name "My RR3 server CA"
# The server certificate CC serves (renew before it ends):
python3 tools/rr3_ca.py server ca/ server/ --host rr3.tail1234.ts.net
python3 tools/rr3_ca.py check ca/prr-ca.pem server/server.pem --host rr3.tail1234.ts.net
# The CA file that goes into the APK:
python3 tools/rr3_ca.py bundle ca-bundle.pem ca/prr-ca.pem
```

- `ca` asks for a passphrase for the CA key, and `server` asks for it
  again. `--no-passphrase` and `--passphrase-env VAR` exist for scripted
  use.
- **Always pass `--host`** to `server` and `check`. The default is not
  your host.
- `server/` gets `server-chain.pem` (for `--tls-cert`), `server.key`
  (for `--tls-key`, keep it private) and `server.pem`. It lasts 397 days
  (13 months) by default (`--days`). The CA lasts 3650 days.
- The tool refuses to overwrite files. To renew, make a new certificate
  into a new folder and copy the two files over the ones CC reads. CC
  re-reads changed files every `--tls-reload-s` seconds (default 300), so
  no restart is needed ([cc-https.md](../cc-https.md)).
- **The CA key (`ca/prr-ca.key`) is the one secret that matters.**
  Anyone with it can make certificates your builds trust, and the only
  fix is a new APK for every player. `ca-bundle.pem` is public: it holds
  only the certificate.

## 8. Step 2 and 3: start CC and MP

From the `tools/` folder, with the files from step 1 one folder up:

```sh
cd tools
python3 rr3_cc_server.py --answer --bind "$(tailscale ip -4)" \
    --tls-cert ../server/server-chain.pem --tls-key ../server/server.key \
    --site-host rr3.tail1234.ts.net \
    --save-key-lib ../libRealRacing3.so \
    --admin-key data/prr-admin.key
```

| Flag | Why |
|---|---|
| `--answer` | Answers leaderboards, results, ghosts and the rest. Without it CC only records. It needs `rr3_cc_blob.py` next to it. |
| `--bind` | `$(tailscale ip -4)` on Tailscale (tailnet only), `0.0.0.0` for a public or LAN server. The default `127.0.0.1` reaches no phone. |
| `--tls-cert`, `--tls-key` | https on the CC port. The same port still answers plain http. CC refuses to start if the files don't load. |
| `--site-host` | The host named in the login-code, room and invite popups and the clubs' calendar feed. It is a host name (optional `:port`), with no `https://` and no path. **Pass it**: the default is not your host. |
| `--save-key-lib LIB` or `--save-key-file FILE` | The saves' XOR key, read at start from your own lib (`.gz` fine) or from a file (64 raw bytes or 128 hex digits). Used for the `character.2.dat` check of cloud saves and presets. Without it that check is skipped and no presets are offered. Cloud save itself is off unless `--cloud-save`. |
| `--admin-key FILE` | The secret an admin sends as `X-PRR-Admin` for member move, link and unlink. It is made on first start (mode 0600). `data/prr-admin.key` is the default. |

- **The player key.** On the first start with `--answer`, CC makes
  `server.key` next to the script (`tools/server.key`). This is not the
  TLS key `server/server.key` from step 1. Back it up and keep it private. With a
  new one, every player starts over: new member ids, no times or ghosts.
- **Online Multiplayer** also needs CC to answer the schedule:
  `--omp FILE` (start from `tools/rr3-omp-schedule.example.json`), and
  optionally `--omp-data` (your `data/onlinemp.dat`, decrypted with
  `rr3_nct.py`) to check its car groups at start. See
  [multiplayer.md](../multiplayer.md).
- **No attestation flags.** Without the private attestation plugin, CC
  has no `--no-attest`, `--attest-*` or asset-gate flags. An unknown flag
  stops CC ([server.md](../server.md), "CC's optional plugins").

Then MP, in a second terminal (or a service):

```sh
cd tools
python3 rr3_mp_server.py --bind "$(tailscale ip -4)"
```

- The ports default to 62000 (master) and 62001 (game server).
- `--game-host` is the address MP sends phones for the game server. By
  default it is the address of this machine that each phone's packets
  arrived on. On Tailscale that is the server's Tailscale address, so
  leave it out. A host name is accepted too (up to 127 bytes): the game
  resolves the address it receives. A name there is untested.
- MP reads CC's files in `data/` (members, usernames, leagues, invites,
  rooms), so it runs from the same folder.

Keeping both running after a reboot: [server-autostart.md](../server-autostart.md)
(systemd).

## 9. Step 4 and 5: repoint your lib and build your APK

```sh
python3 tools/rr3_repoint.py patch libRealRacing3.so out.so \
    --cc-host rr3.tail1234.ts.net --cdn-host rr3.tail1234.ts.net \
    --mp-host rr3.tail1234.ts.net --site-url https://rr3.tail1234.ts.net \
    --update-url https://rr3.tail1234.ts.net/u
python3 tools/rr3_repoint.py check out.so
python3 tools/rr3_repoint.py apk-config --cc-host rr3.tail1234.ts.net
```

- **Repoint every part to your own names.** A part you leave out with
  `--parts` keeps the host or URL the lib already had (`check` shows them
  all). Repoint `cdn` and `fallback` too, even with no asset server, so
  that nothing goes to anyone else's host.
- **The CDN host** serves asset packs over https on 443, from your own
  copy of the game. With the full game data installed on the phone
  ([manual-install.md](../manual-install.md)), the game should find
  nothing to download. That is not tested with a repointed lib. How
  downloads work: [analysis/asset-download.md](../../analysis/asset-download.md).
- **The site parts** (update, tile, Community, login, ROOMS) open
  `--site-url` pages in the browser or the in-game WebView. The login
  opens `SITE/prr/login`, which CC answers, so a site on 443 must send
  `/prr/` to CC on 62002 (a reverse proxy, as in
  [prr3-site.md](../prr3-site.md)). Without a site, those buttons open a
  page that doesn't load. Use `https://`. The tool warns on `http://`,
  because the network config most likely blocks plain http in the
  WebView. Whether the WebView trusts your own CA has not been tested.
- **`apk-config`** prints the same `rr3_ca.py` lines as step 1, plus the
  network config:
  `python3 tools/rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host rr3.tail1234.ts.net`.
  **Pass `--host`**: `rr3_cleartext.py`'s default is not your
  host.
- **Build and sign the APK:** follow [commands.md](../commands.md)
  template 1 ("Build an APK from a patched library") with `out.so` as
  the lib, and the "From b62" note there for network config v2. That
  means zipping `res/raw/keep_arcore.xml` with the two XML files from
  `apk-res/`. Then run `rr3_cleartext.py check` on the APK and sign it with your own
  key. An APK signed with another key can't update over an installed one:
  back up, uninstall, install, restore ([installing.md](../installing.md)).

## 10. iOS

`ios/tools/rr3_ios_repoint.py` (v1.1) does the same for the decrypted
`Payload/RealRacing3.app/RealRacing3` executable of a 14.0.1 IPA that has
Project Resurrection's iOS patches:

```sh
python3 ios/tools/rr3_ios_repoint.py patch RealRacing3 RealRacing3.out \
    --cc-host rr3.tail1234.ts.net --ca ca-bundle.pem --cdn-host rr3.tail1234.ts.net \
    --mp-host rr3.tail1234.ts.net --site-url https://rr3.tail1234.ts.net
python3 ios/tools/rr3_ios_repoint.py check RealRacing3.out
```

- Part `trust` puts your CA (`--ca`, the same `ca-bundle.pem`) into the
  executable, pinned for `--cc-host`. The pinned host must be the host CC
  syncs to, or the run is refused.
- The iOS limits differ: the CDN host is at most 25 and is not padded,
  but the fallback host (`--fallback-host`, default `--cdn-host`) is
  padded to exactly 25, so a name of 24 characters is refused there,
  the update URL can be up to 207 characters, and there is no
  `--mp-host2`. Use one `--site-url` of at most 27 characters if you
  repoint both an APK and an IPA.
- Put the executable back in the IPA and re-sign it with your own
  certificate. iPhones also need the iOS asset set on your CDN.
- On Tailscale, iPhone players need the Tailscale iOS app. Untested.

Every rule: [repoint.md](../repoint.md#ios-iostoolsrr3_ios_repointpy),
[ios/tools/README.md](../../ios/tools/README.md) "Repoint".

## 11. What a self-hosted server doesn't have

| Missing | Why | Effect |
|---|---|---|
| Key attestation | private to Project Resurrection (not in the public tools) | No proof that a request comes from an unmodified build. Build labels and member ids are claims (section 5). |
| The in-game updater | private, and it needs attestation | With a repointed update URL, the update popups open the phone's browser on your page instead ([repoint.md](../repoint.md)) |
| The site and its dashboard | not part of CC | Host `tools/prr_site/` yourself behind a reverse proxy ([prr3-site.md](../prr3-site.md)), or do without |
| Asset content | EA's files | The CDN serves files from your own copy of the game |
| Other servers' players and times | each server has its own `server.key` and data | Your players start fresh on your server |

## 12. Not: Cloudflare Tunnel for multiplayer

A Cloudflare Tunnel's published applications carry web traffic to your
server. MP needs plain UDP on 62000 and 62001 from every phone, with no
extra software on the phone. Cloudflare's docs route raw TCP or UDP
applications through a separate product, Spectrum, instead ([Cloudflare:
published applications](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/routing-to-tunnel/)).
A tunnel can carry CC's https (it then has to reach CC with your CA's
certificate). The race can't go through it. Not tested.

## 13. Status

Written 2026-12-03 (issue #1378, part of #1343). Every flag and limit was
checked against the tools' `--help` and code on that date. The Tailscale
facts were checked against Tailscale's docs on that date (section 4).
Nothing here is tested end to end. The tested pieces are named in
section 4.
