---
layout: page
title: Host your own server
permalink: /server/
show_in_topbar: false
---

*Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.*

---

You can run your own Real Racing 3 servers with Project Resurrection's
public tools and point your own copy of the game at them. The tools are
in the [public repository](https://github.com/GodOfWards/Project_Resurrection_RR3_Public). For a private
server among friends we recommend **Tailscale**.

**Status: the whole flow is untested end to end.** What has worked in
game: the Cloudcell server over Tailscale and the first multiplayer lobby
tests over Tailscale. Pointing a build at other hosts, https with your
own certificate authority (CA), Tailscale machine sharing, and reaching
the server by its Tailscale name in game are not tested yet.

**Jump to:** [Quick start](#quick-start) · [What you need](#what-you-need) · [Ports](#ports) ·
[Choose a route](#choose-a-route) · [Host names](#host-names) ·
[Certificates](#certificates) · [Steps](#steps) ·
[What you won't have](#what-you-wont-have)

## Quick start

A server for you and your friends over Tailscale, from one Linux PC
(Ubuntu or Debian), in eight steps. Windows isn't covered yet. **Not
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
[Getting started](/getting_started/) into `my/` as `game.apk`, then:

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
needs `--omp` on CC (see Steps below).

**8. Invite your friends.** Share the PC with each friend from the
Machines page. Each friend installs Tailscale on the phone, signs in with
their own account, accepts the share and keeps Tailscale on while
playing. Send them `my/rr3-myserver.apk`. It can't update over a build
signed by someone else (ours included): back up the game first, then
uninstall it and install yours. Everyone starts with a new player on
your server.

The rest of this page explains each choice: other routes (a public
server, home Wi-Fi), host name limits, certificates, and what your own
server won't have.

## What you need

- **Your own copy of the game:** the APK, its game library and the game
  data. We don't hand out game files for self-hosting. The tools patch
  the files you already have, starting from a Project Resurrection build.
- **A machine for the servers** (a PC, a home server or a VPS) with
  Python 3 and the `cryptography` package. It runs the Cloudcell server
  (CC, `rr3_cc_server.py`) and the multiplayer server (MP,
  `rr3_mp_server.py`) from the same `tools/` folder.
- **A DNS name for CC**, at most 23 characters. https needs a name:
  certificates from `rr3_ca.py` hold no IP address.
- **Your own APK signing key.** The server knows each player by the
  phone's Android id, and Android gives every signing key a different
  id. A build you sign is a different player from the same phone on any
  other build. Always sign with the same key.

## Ports

| Port | Server | Protocol |
|---|---|---|
| 62002 | CC: syncs, server time, ghosts, saves, website login | TCP (https and http on one port) |
| 62000 | MP master (finding a room) | UDP |
| 62001 | MP game server (the race) | UDP |

These are the servers' defaults and the ports the repoint tool writes
into the game.

## Choose a route

| | Tailscale (friends) | Public server | Home Wi-Fi only |
|---|---|---|---|
| Who can connect | only people you share the machine with | anyone with a build pointed at you | phones on your Wi-Fi |
| Port forwarding | none | yes, or a VPS | none |
| Your home IP | stays hidden | public, unless VPS | not exposed |
| Behind CGNAT | works | home: no; VPS: works | works |
| Each player needs | the Tailscale app, on while playing | nothing extra | your Wi-Fi |

### Tailscale

1. Install Tailscale on the server machine and give the machine a short
   name. Its full name is `MACHINE.TAILNET.ts.net` (MagicDNS).
2. Share that one machine with each friend from the Machines page of
   the Tailscale admin console. Each friend accepts with their own
   Tailscale account. A friend sees only that machine, nothing else on
   your network. Shared machines answer connections but can't start
   them, which fits how CC and MP work. Sharing has not been tested with
   RR3 yet.
3. Friends reach a shared machine only by its full name, so use the
   full name everywhere below. Each friend needs MagicDNS on in their
   own Tailscale network (it is on by default for new ones). Reaching
   the server by name has not been tested in game yet: the tests so far
   used its Tailscale IP address.
4. Every player keeps Tailscale on while playing. It uses Android's only
   VPN slot, so no other VPN can run at the same time.

From Tailscale's docs (December 2026; check them, plans change): the
free Personal plan has up to 6 users and is for non-commercial use, and
sharing a machine doesn't add to your user count. Sources:
[free plans](https://tailscale.com/docs/account/manage-plans/free-plans-discounts),
[inviting vs sharing](https://tailscale.com/docs/reference/inviting-vs-sharing),
[sharing](https://tailscale.com/docs/features/sharing),
[MagicDNS](https://tailscale.com/docs/features/magicdns),
[tailnet names](https://tailscale.com/docs/concepts/tailnet-name).

### Public server

A VPS, or a home machine with port forwarding and dynamic DNS. With a
home machine, every player sees your home IP, and it doesn't work behind
CGNAT. Open TCP 62002 and UDP 62000-62001. Decide who gets in: CC and MP
can limit access to listed build labels, MP can answer only phones CC
has just let in (this needs the build-label list on CC), and both read a blocklist. Your own server has no
proof that a phone runs an unmodified build, so a modified game can
claim any label or player.

### Home Wi-Fi only

All phones on the server's Wi-Fi. For https you still need a name the
phones resolve to the server. Without https (leave the https part
out and keep port 62002), CC can take a plain IP address, but the
phone's ids then cross your Wi-Fi unencrypted.

### Not Cloudflare Tunnel for multiplayer

The race is plain UDP, and a tunnel's public names carry web traffic.
The race can't go through it.

## Host names

| What | Limit |
|---|---|
| CC host | at most 23 characters |
| MP host | at most 26 characters |
| Asset (CDN) host | at most 25, but not 24 (the tool pads it to 25) |
| Your site's address | at most 27 characters (`https://` included) |
| The update page | at most 31 characters |

Example: `rr3.tail1234.ts.net` is 19 characters, so it fits every host
limit. `https://rr3.tail1234.ts.net` is exactly 27. The update page then
needs a short path of its own (`https://rr3.tail1234.ts.net/u`).

## Certificates

CC's https uses **your own CA**, made with `rr3_ca.py`. Your APK trusts
only your CA for the CC host, so no other certificate should stand in
for your server, and that includes one from `tailscale cert` (this
follows from the APK's settings; not tested). If the asset
host has the same name, serve it with your CA's certificate too. Keep
the CA's private key offline and never share it: anyone with it can
make certificates your builds trust. The CA certificate in the APK is
public.

## Steps

1. **Make your CA and the server certificate** with `rr3_ca.py`. Always
   give your own host name (`--host`): the default is not yours.
2. **Start CC** with `--answer`, `--bind` (the address phones reach; on
   Tailscale, `"$(tailscale ip -4)"`), `--tls-cert` and `--tls-key`,
   `--site-host` (your own host; the default is not yours), `--admin-key`
   and, for cloud-save checks, `--save-key-lib` with your own lib.
   Online Multiplayer also needs `--omp` with a schedule file. Back up
   CC's player key, `server.key` next to `rr3_cc_server.py` (not the
   certificate's `server/server.key` from step 1): with a new one, every
   player starts over.
3. **Start MP.** Its defaults fit. It tells phones the address their
   packets arrived on, which on Tailscale is the server's Tailscale
   address.
4. **Repoint your lib** with `rr3_repoint.py patch`, giving your own name
   for every part (CC, CDN, fallback, MP, site). A part you leave out
   keeps its old address. Run `rr3_repoint.py check` on the result.
   `rr3_repoint.py apk-config` prints the commands for the APK side (your
   CA and the network config).
5. **Rebuild and sign your APK** with your own key. An APK signed with
   another key can't update over an installed one: back up, uninstall,
   install, restore.
6. **iPhone:** `rr3_ios_repoint.py` with `--ca` (your CA bundle), then
   re-sign the IPA with your own certificate.

## What you won't have

- **No build check (key attestation) and no in-game updater.** They stay
  private to Project Resurrection. Update popups open your own page in
  the browser instead.
- **No website or dashboard**, unless you host the site files yourself.
  The website login and the ROOMS tab need a site that forwards `/prr/`
  to CC.
- **No asset content from us.** Your asset host serves files from your
  own copy of the game. With the full game data installed on the phone,
  there should be nothing to download.
- **No players or times from other servers.** Your server starts empty.
