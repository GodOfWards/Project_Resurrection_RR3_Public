---
layout: page
title: Host your own server
permalink: /server/
show_in_topbar: false
---

*Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.*

---

You can run your own Real Racing 3 servers with Project Resurrection's
public tools and point your own copy of the game at them. For a private
server among friends we recommend **Tailscale**.

**Status: the whole flow is untested end to end.** What has worked in
game: the Cloudcell server over Tailscale and the first multiplayer lobby
tests over Tailscale. Pointing a build at other hosts, https with your
own certificate authority (CA), Tailscale machine sharing, and reaching
the server by its Tailscale name in game are not tested yet.

**Jump to:** [What you need](#what-you-need) · [Ports](#ports) ·
[Choose a route](#choose-a-route) · [Host names](#host-names) ·
[Certificates](#certificates) · [Steps](#steps) ·
[What you won't have](#what-you-wont-have)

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
