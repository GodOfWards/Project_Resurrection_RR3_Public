# Self-host: run your own Real Racing 3 servers (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

How to run your own Cloudcell server (CC, `rr3_cc_server.py`) and
multiplayer server (MP, `rr3_mp_server.py`), and point your own copy of
the game at them with `rr3_repoint.py`. The tools are in the public
repository, [GodOfWards/Project_Resurrection_RR3_Public](https://github.com/GodOfWards/Project_Resurrection_RR3_Public)
(made from this repo by public-export.md). For a private server among
friends, this guide recommends **Tailscale**. Every step and command is
in [details/self-host-details.md](details/self-host-details.md). For the
PRR site at `/server` (source:
[website/server.markdown](website/server.markdown)).

**Status (2026-12-03): the whole flow is untested end to end.** What has
worked in game: CC over Tailscale (b24, plain http,
[cloudcell-test-server.md](cloudcell-test-server.md)) and the first
multiplayer lobby tests over Tailscale (b34,
[multiplayer.md](multiplayer.md)). Repointing to other hosts, https with
your own CA on your own server, Tailscale machine sharing, and MagicDNS
name resolution in game have not been tested (the b24 and b34 tests used
the server's Tailscale IP address, not a name).

## Quick start

A server for you and your friends over Tailscale, from one Linux PC
(Ubuntu or Debian), in eight steps (the same text as the site's `/server` quick start).
Windows isn't covered yet. **Not
tested end to end yet:** if a step fails, tell us where.

**1. Install what you need** (once):

```sh
sudo apt install git python3 python3-cryptography unzip zip openssl zipalign apksigner
```

**2. Get the tools** from the [public repository](https://github.com/GodOfWards/Project_Resurrection_RR3_Public):

```sh
git clone https://github.com/GodOfWards/Project_Resurrection_RR3_Public prr
cd prr
mkdir -p my
```

**3. Set up Tailscale** on the PC
([download](https://tailscale.com/download)) and sign in. In the
admin console, on the Machines page, give the PC a short name (for
example `rr3`) and check that MagicDNS is on (DNS page). Copy the PC's
full name, `MACHINE.TAILNET.ts.net`. It must be **at most 19
characters**, so that `https://` plus the name fits the game's site
address. Then, in every terminal you use below:

```sh
NAME=rr3.tail1234.ts.net     # your PC's full name
```

**4. Make your own certificate authority (CA)** and the server's
certificate. `ca` and `server` ask for a passphrase: pick one and keep
it. Keep `my/ca/` private and backed up: anyone with its key can make
certificates your build trusts.

```sh
cd my
python3 ../tools/rr3_ca.py ca ca/ --name "My RR3 server CA"
python3 ../tools/rr3_ca.py server ca/ server/ --host $NAME
python3 ../tools/rr3_ca.py bundle ca-bundle.pem ca/prr-ca.pem
python3 ../tools/rr3_cleartext.py make apk-res/ --ca ca-bundle.pem --host $NAME
```

**5. Point the game at your PC.** Download our latest APK from
[Getting started](website/getting_started.markdown) on the PRR site into `my/` as `game.apk`, then:

```sh
unzip -o game.apk lib/arm64-v8a/libRealRacing3.so -d orig/
mkdir -p apk-res/lib/arm64-v8a
python3 ../tools/rr3_repoint.py patch orig/lib/arm64-v8a/libRealRacing3.so \
    apk-res/lib/arm64-v8a/libRealRacing3.so \
    --cc-host $NAME --cdn-host $NAME --mp-host $NAME \
    --site-url https://$NAME --update-url https://$NAME/u
python3 ../tools/rr3_repoint.py check apk-res/lib/arm64-v8a/libRealRacing3.so
```

**6. Build and sign your APK.** The first time, this also makes your
signing key (`key.pk8`, `cert.pem`). Keep it and always sign with it:
a build signed with another key is a different player.

```sh
cd apk-res
zip -d ../game.apk 'META-INF/MANIFEST.MF' 'META-INF/*.SF' 'META-INF/*.RSA' 'META-INF/*.EC'
zip -0 ../game.apk lib/arm64-v8a/libRealRacing3.so
zip ../game.apk res/raw/keep_arcore.xml res/xml/network_security_config.xml res/xml/network_security_config_ad_tech.xml
cd ..
python3 ../tools/rr3_cleartext.py check game.apk
[ -f key.pk8 ] || { openssl req -x509 -newkey rsa:2048 -nodes -keyout key.pem -out cert.pem -days 10000 -subj /CN=rr3 && openssl pkcs8 -topk8 -nocrypt -in key.pem -outform DER -out key.pk8; }
zipalign -p -f 4 game.apk aligned.apk
apksigner sign --key key.pk8 --cert cert.pem --out rr3-myserver.apk aligned.apk
```

**7. Start the servers.** CC in one terminal, MP in a second one, both
from `tools/`:

```sh
cd ../tools
python3 rr3_cc_server.py --answer --bind "$(tailscale ip -4)" \
    --tls-cert ../my/server/server-chain.pem --tls-key ../my/server/server.key \
    --site-host $NAME --save-key-lib ../my/orig/lib/arm64-v8a/libRealRacing3.so \
    --admin-key data/prr-admin.key
```
```sh
cd prr/tools
python3 rr3_mp_server.py --bind "$(tailscale ip -4)"
```

On its first start CC makes `tools/server.key`, your players' key. Back
it up: with a new one, every player starts over. Online Multiplayer also
needs `--omp` on CC ([Steps](#steps), step 2).

**8. Invite your friends.** Share the PC with each friend from the
Machines page. Each friend installs Tailscale on the phone, signs in with
their own account, accepts the share and keeps Tailscale on while
playing. Send them `my/rr3-myserver.apk`. It can't update over a build
signed by someone else (ours included): back up the game first, then
uninstall it and install yours. Everyone starts with a new player on
your server.

The rest of this doc, and
[details/self-host-details.md](details/self-host-details.md), explain each choice: other routes (a public
server, home Wi-Fi), host name limits, certificates, and what your own
server won't have.

## What you need

- **Your own copy of the game.** The APK, the lib and the game data come
  from you, never from this project. The tools read and patch your files.
  `rr3_repoint.py` changes a lib that already has Project Resurrection's
  patches (it changes their hosts and URLs, it adds no features).
- **A machine for CC and MP**, with Python 3 and the `cryptography`
  package (for https and `rr3_ca.py`). No minimum Python version is
  written down. Run both servers from the same `tools/` folder: they share
  files in `data/`.
- **A DNS name for CC.** https needs one, because `rr3_ca.py` puts no IP
  address in certificates. At most 23 characters.
- **Your own APK signing key.** Players are keyed by their phone's
  Android id, and Android gives each signing key a different id. A build
  you sign is a separate identity from any other signer's, even on the
  same phone ([member-move.md](member-move.md)). Always sign with the
  same key.

## Ports

| Port | Server | Protocol |
|---|---|---|
| 62002 | CC (sync, `/time`, ghosts, saves, the website login and API) | TCP; https and http on the same port |
| 62000 | MP master (room finding) | UDP |
| 62001 | MP game server (the race) | UDP |

These are the defaults of CC v7.01, MP v0.54 and `rr3_repoint.py` v1.2.

## Choose a route

| | Tailscale (recommended for friends) | Public server | LAN only |
|---|---|---|---|
| Who can connect | only the people you share the machine with | anyone who has your build | phones on your Wi-Fi |
| Port forwarding | none | yes (or a VPS) | none |
| Your home IP | stays hidden | public (unless VPS) | not exposed |
| Works behind CGNAT | yes | no (home), yes (VPS) | yes |
| Each player needs | the Tailscale app, on while playing | nothing extra | the same Wi-Fi |

**Tailscale.** Install Tailscale on the server and share that one machine
with each friend. Each friend accepts the share with their own Tailscale
account. Sharing doesn't add to your tailnet's user count, and the free
Personal plan is for non-commercial use (Tailscale's docs, cited in the
details). Friends reach the server only by its full MagicDNS name,
`MACHINE.TAILNET.ts.net`, and only with MagicDNS on in their own tailnet
(MagicDNS is a per-tailnet setting). Give the machine a short name so that this
full name fits the host limits below. The Tailscale app takes Android's
only VPN slot, so a player can't run another VPN at the same time.

**Public server.** A VPS, or port forwarding plus dynamic DNS (which
shows your home IP to every player). Anyone with a build pointed at you
can connect, so decide who gets in: `--build-allowlist` (build labels),
CC's admit file for MP (`--build-admit-file` / `--admit-file`; CC's
`--build-admit-file` needs `--build-allowlist`, or CC refuses to start), and
`--blocklist`. A self-hosted CC has no
key attestation, so a modified game can claim to be any build.

**LAN only.** Phones on the same Wi-Fi as the server. You still need a
DNS name for https. Without https, leave part `https` out and keep port
62002 (the details doc says how).

**Not Cloudflare Tunnel for MP.** MP is plain UDP, and a tunnel's public
hostnames carry web traffic. A tunnel can carry CC's https, but not the
race.

## Host names and their limits

| Input of `rr3_repoint.py` | Limit |
|---|---|
| `--cc-host` | at most 23 characters, a DNS name for https |
| `--mp-host` | at most 26 characters (a name or an IPv4 address) |
| `--cdn-host` | at most 25, but not 24 (padded to exactly 25 with `user@`) |
| `--site-url` | at most 27 characters for both an APK and an IPA |

On Tailscale, count the whole `MACHINE.TAILNET.ts.net` name. For example,
`rr3.tail1234.ts.net` has 19 characters (your tailnet's part differs).

## Certificates

CC's https uses **your own CA**, made with `rr3_ca.py`. The APK's network
config (`rr3_cleartext.py` v2) trusts only your CA for the CC host, so a
publicly trusted certificate on that name would be refused. That includes
one from `tailscale cert` (this follows from the config; not tested).
Keep the CA key offline. If the CDN host has the same name as the CC host,
serve it with your CA's certificate too. A publicly trusted certificate
(for example from `tailscale cert`) only fits a different host name, such
as your own site.

## Steps

1. **Make your CA and the server certificate** with `rr3_ca.py`, for the
   CC host. Always pass `--host` (the default is not your name).
2. **Start CC** with `--answer`, `--tls-cert` and `--tls-key`,
   `--site-host`, `--bind`, `--save-key-lib` or `--save-key-file` (for the
   cloud-save check), and `--admin-key`. Back up CC's player key,
   `server.key` next to `rr3_cc_server.py` (not the TLS key
   `server/server.key` from step 1): with a new one, every player starts
   over.
3. **Start MP.** Its defaults fit, and `--game-host` defaults to the
   address the phone's packets arrived on (on Tailscale, the server's
   Tailscale address).
4. **Repoint your lib** with `rr3_repoint.py patch`, then run `check`.
   `apk-config` prints the `rr3_ca.py` and `rr3_cleartext.py` commands for
   the APK side.
5. **Rebuild and sign your APK** with your own key, as in
   [commands.md](commands.md) template 1, with the network config from
   step 4.
6. **iOS:** `rr3_ios_repoint.py` with `--ca` (your CA bundle), then
   re-sign the IPA ([repoint.md](repoint.md#ios-iostoolsrr3_ios_repointpy),
   [ios/tools/README.md](../ios/tools/README.md)).

## What a self-hosted server doesn't have

- **Key attestation and the in-game updater.** They are private to
  Project Resurrection. CC runs without them, and its attestation flags
  don't exist then (passing one stops CC).
- **The site and its dashboard**, unless you host `tools/prr_site/`
  yourself ([prr3-site.md](prr3-site.md)).
- **Asset content.** The CDN host serves files from your own copy of the
  game. Nothing comes from this project.

Details, every command and the sources for each Tailscale fact:
[details/self-host-details.md](details/self-host-details.md).
