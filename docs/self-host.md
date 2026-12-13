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

**Jump to:** [Quick start](#quick-start) · [Your friends' side](#your-friends-side) ·
[Checking it works](#checking-it-works) · [Online Multiplayer](#online-multiplayer) ·
[Maintaining it](#maintaining-it) · [Troubleshooting](#troubleshooting) ·
[What you need](#what-you-need) · [Ports](#ports) · [Choose a route](#choose-a-route) ·
[Host names](#host-names-and-their-limits) · [Certificates](#certificates) · [Steps](#steps) ·
[What it doesn't have](#what-a-self-hosted-server-doesnt-have)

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
needs `--omp` on CC ([Online Multiplayer](#online-multiplayer)).

**8. Invite your friends.** Share the PC with each friend from the
Machines page. Each friend installs Tailscale on the phone, signs in with
their own account, accepts the share and keeps Tailscale on while
playing. Send them `my/rr3-myserver.apk`. It can't update over a build
signed by someone else (ours included): back up the game first, then
uninstall it and install yours. Everyone starts with a new player on
your server. Each friend's steps: [Your friends' side](#your-friends-side).

The rest of this doc, and
[details/self-host-details.md](details/self-host-details.md), explain each choice: other routes (a public
server, home Wi-Fi), host name limits, certificates, and what your own
server won't have.

## Your friends' side

Your APK is signed with your key, so it can't install over the game a
friend already has (ours included). Uninstalling deletes the game's whole
folder, `Android/data/com.ea.games.r3_row`: the save (`character.2.dat`),
the login key (`prr_secret.dat`) and the game data (several GB). Your
server serves no game data, so each friend copies the folder out first
and back in afterwards. This is the same move as
[migrate.md](migrate.md) (site: `/migrate`) (on the phone with Shizuku and ZArchiver,
or from a PC with ADB), only from our APK to yours. **Not tested with a
self-hosted APK yet.**

Each friend, once:

1. **Tailscale.** Install the Tailscale app, sign in with their own
   account and accept the share you sent them. MagicDNS must be on in
   their own Tailscale network (it is on by default for new ones).
2. **Copy the game folder out.** The whole
   `Android/data/com.ea.games.r3_row` folder, to a folder such as
   `RR3-backup` in the phone's main storage (or on a PC). Compare the
   sizes before going on. Free space needed: the folder's size.
3. **Uninstall** the game, then **install your APK**
   (`rr3-myserver.apk`).
4. Turn on **airplane mode**, open the game once, then close it (swipe it
   away).
5. **Copy the game data back:** from the backup's
   `com.ea.games.r3_row/files`, everything **except `doc`** into the
   game's `files` folder, replacing when asked.
6. **Copy the save back:** the files **inside** the backup's `files/doc`
   into the game's `files/doc` folder. Never delete or replace the `doc`
   folder itself ([Getting started](website/getting_started.markdown), 1.2).
7. Turn airplane mode off, turn Tailscale on, and open the game.

Their save (career, cars, money) is on the phone, so it comes back with
the copy. On your server they start as a **new player**: a new member
number, no times, no friends. Keep the backup: to go back to our APK
later, they do the same move the other way.

Every time they play: Tailscale on, the game on your APK. Tailscale takes
Android's only VPN slot, so no other VPN at the same time.

## Checking it works

### CC's start

A good start ends like this (your paths, times and numbers differ; the
last line is one long line):

```text
[----] tls: certificate loaded: ../my/server/server-chain.pem (CN rr3.tail1234.ts.net), valid until 2028-01-05 12:07 UTC
...
[----] 12:07:24.767 start: ready in 30 ms (slowest: ...)
rr3_cc_server.py v7.13. Listening on http://100.x.y.z:62002/ and https (TLS 1.2+, same port), ... (Ctrl+C to stop)
```

`Listening on` must show your Tailscale address. Lines you may see:

- `WARNING: no save key (--save-key-lib / --save-key-file)`: you left out
  `--save-key-lib`. Only the save checks are off.
- `WARNING: car ids not checked, .../data/car-index.csv not found` and
  `lb-floors: event index .../data/event-index.csv not read`: copy both
  tables in once, from `tools/`:
  `cp ../tables/car-index.csv ../tables/event-index.csv data/`
  (MP reads the car table too).
- `invites: MP's game address unknown, every invite refused`: invites to
  private rooms are refused until CC knows MP's game address
  (`--omp-game-addr IP:PORT`). Not tried on a self-hosted server.
- `OSError: [Errno 99] Cannot assign requested address`, and CC stops:
  the `--bind` address isn't on this PC. Is Tailscale up? Check
  `tailscale ip -4`.

### MP's start

One line (shortened):

```text
rr3_mp_server.py v0.55. Listening on UDP 100.x.y.z, master server :62000 (game server list -> this PC:62001), game server :62001 (rooms of 2, race start after 5 s); ... (Ctrl+C to stop)
```

### A test from the PC

In a third terminal, from `my/`, with `NAME` set as in step 3:

```sh
curl -i --cacert ca/prr-ca.pem https://$NAME:62002/time
python3 ../tools/rr3_ca.py check ca/prr-ca.pem server/server-chain.pem --host $NAME
```

- `curl` should print `HTTP/1.1 200 OK` and an `X-Request-Start:` line
  (the server's time). CC logs it as
  `[0001] 12:07:45.852 tls GET /time -> 1796386065.852`.
- `check` should print `ok: server/server-chain.pem is a server
  certificate for rr3.tail1234.ts.net from ca/prr-ca.pem, 396 days left`.
- `SSL certificate problem: self-signed certificate in certificate
  chain`: `--cacert` is missing or names another CA.
- `no alternative certificate subject name matches target host name`:
  the certificate was made for another name.
- `Could not resolve host`: the PC doesn't resolve its own Tailscale
  name. Add `--resolve $NAME:62002:$(tailscale ip -4)` to the `curl` line.

### A phone's first sync

CC logs one line per request. A phone on your APK sends syncs to
`/CC_Sync.php`. This line is from a test request, but a phone's lines
have the same shape:

```text
[0001] 12:08:15.292 tls POST /CC_Sync.php 169 bytes apk unknown subsyncs player 33d4..6b55 member 1000: request 10477 (...) -> ANSWERED
```

- `tls`: the phone came over https, so it trusts your CA.
- `apk`: whose key signed the APK. A phone on your APK shows
  `other (sig ...)`: fine, CC only logs it.
- `player 33d4..6b55 member 1000`: the phone's player key (shortened)
  and its member number. The first player gets 1000, the next 1001. The
  same phone keeps the same number at every sync.
- When the phone opens Online Multiplayer, the line also names the
  schedule (`OMP schedule week 1`).

On MP, a phone that searches for a race shows lines starting with
`:62000 <- 100.a.b.c:port` (one per message; acks and pings are counted
in a `datagrams:` line every 10 s instead).

## Online Multiplayer

The Online Multiplayer card needs a schedule from CC; without one it says
"no event". Copy the example once, from `tools/`:

```sh
cp rr3-omp-schedule.example.json data/rr3-omp-schedule.json
```

Then start CC with `--omp` added:

```sh
python3 rr3_cc_server.py --answer --bind "$(tailscale ip -4)" \
    --tls-cert ../my/server/server-chain.pem --tls-key ../my/server/server.key \
    --site-host $NAME --save-key-lib ../my/orig/lib/arm64-v8a/libRealRacing3.so \
    --admin-key data/prr-admin.key --omp data/rr3-omp-schedule.json
```

MP needs nothing extra. What to edit in `data/rr3-omp-schedule.json`
(CC reads it at start: restart CC after each edit):

- **`races`**: three tracks, raced in turn. `track` is the number at the
  end of a track file name in the phone's `files/.depot/Tracks/data`
  (`bathurst-circuit-noon-24.bin.nct` is 24); `laps` the laps.
- **`cars`**: **one** car-group key for the whole event. The example's
  `OMP_V1070_TOURNAMENT_005` is GT3 (McLaren 720S GT3, Porsche 911 GT3 R,
  Bentley Continental GT3, BMW M4 GT3). Others: `OMP_V1010_TOURNAMENT_005`
  (GTE) and `OMP_V800_TOURNAMENT_003` (GT4). A key the phone doesn't have
  makes the card say "version error".
- **`seconds`**: how long an event lasts (at least 900; 604800 = 7 days,
  from Thursday 00:00 UTC). **`period`**: seconds each track stays
  current (300 when left out; untested in game). **`reward`** and
  **`place_rewards`**: the prizes.

**A new car class every week:** start from
`rr3-omp-events.example.json` instead: a list of `events`, answered in
turn, one per `seconds`, then from the start again. Copy it to the same
`data/rr3-omp-schedule.json`. Untested in game. Every schedule key:
[multiplayer.md](multiplayer.md#online-multiplayer-schedule-from-our-server-issue-86-step-2).

**Not `rr3-omp-leagues.example.json`:** it names our own car groups
(`PRR_...`), which a phone only has with our asset update, and it is
merged into a schedule rather than used alone.

**Rooms:** by default a race needs **2 phones** in the same event at the
same time. `--min-players 1` on MP lets one phone race alone (a test);
`--max-players 10 --fill-time 30` lets a room wait up to 30 s for more
phones, up to 10. Online Multiplayer on a self-hosted server is untested
in game.

## Maintaining it

### Keep it running

Our own servers run CC and MP as **systemd user units**: they start when
the PC boots, come back 5 s after a crash, take their flags from one file
each and append their log to a file. How and why:
[server-autostart.md](server-autostart.md). Its unit files are written for our server; for
the folders of the Quick start (`~/prr`), use these. **Untested on a
self-hosted PC.**

**1. Flag files.** An args file can't run `$(...)`, so look up your
Tailscale address once with `tailscale ip -4` (it stays the same) and
write it in place of `100.x.y.z`. One line each; no argument may contain
a space. `~/prr/my/cc.args`:

```text
CC_ARGS=--answer --bind 100.x.y.z --tls-cert ../my/server/server-chain.pem --tls-key ../my/server/server.key --site-host rr3.tail1234.ts.net --save-key-lib ../my/orig/lib/arm64-v8a/libRealRacing3.so --admin-key data/prr-admin.key --omp data/rr3-omp-schedule.json
```

`~/prr/my/mp.args`:

```text
MP_ARGS=--bind 100.x.y.z
```

**2. Unit files** in `~/.config/systemd/user/` (make the folder with
`mkdir -p ~/.config/systemd/user`). `rr3-cc.service`:

```ini
[Unit]
Description=RR3 CC server (rr3_cc_server.py)
StartLimitIntervalSec=0

[Service]
WorkingDirectory=%h/prr/tools
EnvironmentFile=%h/prr/my/cc.args
Environment=PYTHONUNBUFFERED=1
ExecStart=/usr/bin/python3 rr3_cc_server.py $CC_ARGS
StandardOutput=append:%h/prr/my/cc.log
StandardError=inherit
Restart=always
RestartSec=10
UMask=0077

[Install]
WantedBy=default.target
```

`rr3-mp.service`: the same with `RR3 MP server (rr3_mp_server.py)`,
`mp.args`, `rr3_mp_server.py $MP_ARGS` and `mp.log`, plus two lines
under `[Unit]` so that it starts after CC:

```ini
After=rr3-cc.service
Wants=rr3-cc.service
```

`RestartSec=10` with `StartLimitIntervalSec=0` keeps trying every 10 s
while Tailscale isn't up yet after a boot.

**3. Turn them on.** Stop the copies in your terminals first (Ctrl+C):
two copies clash on the ports.

```sh
systemctl --user daemon-reload
systemctl --user enable --now rr3-cc rr3-mp
sudo loginctl enable-linger $USER
```

`enable-linger` keeps your units running when you're logged out and
starts them at boot.

| Task | Command |
|---|---|
| Status | `systemctl --user status rr3-cc rr3-mp` |
| Watch the log | `tail -f ~/prr/my/cc.log` (crashes: `journalctl --user -u rr3-cc`) |
| Change a flag | edit `~/prr/my/cc.args`, then `systemctl --user restart rr3-cc` |
| Stop | `systemctl --user stop rr3-cc rr3-mp` (add `disable` to stay off after a reboot) |

### Updating

```sh
cd ~/prr
git pull
cp tables/car-index.csv tables/event-index.csv tools/data/
```

Then restart both servers (Ctrl+C and start again, or
`systemctl --user restart rr3-cc rr3-mp`).

**What survives:** `git pull` changes only the files that come from the
repository. Your files aren't among them: `tools/server.key`,
`tools/data/` (players, times, ghosts, your schedule) and `my/` (CA,
certificates, APK, signing key). Never run `git clean`, and never delete
the folder to clone it again without copying those first.

**A new APK from us:** redo steps 5 and 6 with it, signing with the same
`key.pk8` and `cert.pem`. Signed with the same key, your new APK installs
over the old one: friends don't uninstall.

**The server certificate lasts 397 days.** CC's start line says until
when; under 30 days left, CC logs a `tls: WARNING` line. Make a new one
with the same CA (no new APK needed), from `my/`:

```sh
python3 ../tools/rr3_ca.py server ca/ server-new/ --host $NAME
cp server-new/server.key server-new/server.pem server-new/server-chain.pem server/
python3 ../tools/rr3_ca.py check ca/prr-ca.pem server/server-chain.pem --host $NAME
```

CC checks the files every 5 minutes and loads the new pair for new
connections (or restart CC). The CA itself lasts 10 years.

### Backups

| What | Where | If you lose it |
|---|---|---|
| CC's player key | `tools/server.key` | Every player starts over with a new member number |
| CC's data | `tools/data/` | Players, names, times, ghosts, friends, mail, OMP results and the admin key are gone: an empty server |
| Your CA | `my/ca/` | No new server certificate your APK trusts: when the current one ends, you need a new CA and a new APK |
| Your signing key | `my/key.pk8`, `my/cert.pem` (and `my/key.pem`) | An APK signed with a new key is a new player on every phone, and can't install over the old one |

Stop both servers, then copy all four to another disk:

```sh
cd ~
tar czf rr3-backup-$(date +%F).tar.gz prr/tools/server.key prr/tools/data prr/my/ca prr/my/key.pk8 prr/my/key.pem prr/my/cert.pem
```

Keep the backup private: it holds your CA key, the players' ids and
secrets, and the admin key.

### Logs and disk

- **Logs.** Started in a terminal, CC and MP only print to it. With the
  units, they append to `~/prr/my/cc.log` and `~/prr/my/mp.log` forever:
  CC one line per request, MP one per message. See the size with
  `du -h ~/prr/my/*.log`; empty one with `: > ~/prr/my/cc.log` (safe while
  it runs: the file is written in append mode).
- **What grows in `tools/data/`:** `rr3-race-history.jsonl` (every race
  result; at most 500 lines per player a day; `--race-history off` keeps
  none), `rr3-omp-results.jsonl`, `ghosts/`, `metrics/` (counts every 5
  minutes, no ids) and MP's `replays/` (Online Multiplayer race files:
  kept 14 days, club rounds 90 days, at most 4096 MB; `--replay-days`,
  `--replay-round-days`, `--replay-max-mb`).
  Check with `du -sh ~/prr/tools/data/*`.
- `logs/` and `logs-mp/` appear only with `--save`: copies of every
  request, with phone ids. For your own tests only.

### Adding and removing friends

- **Add:** share the PC with them from Tailscale's Machines page and send
  them your APK and [Your friends' side](#your-friends-side).
- **Remove:** revoke their share in the Tailscale admin console: they
  can't reach the server any more. Their player stays in `tools/data/`.
  To refuse that player at CC and MP as well, add a line
  `member N  # reason` (N: their member number, from CC's log) to
  `tools/data/blocklist.txt`. Both servers read it again when it
  changes.

### The admin key

`tools/data/prr-admin.key`, made at CC's first start (private). A request
that carries it in an `X-PRR-Admin` header may use:

- **`/prr/api/member/move`**: give a player back their old member number
  after they got a new one (a new phone, a factory reset, or an APK
  signed with another key). The phone plays as the old number from then
  on; where both numbers have a time or ghost on an event, the faster one
  stays, and friends and mail move over. Do it only when you're sure the
  old number is theirs.
- **`/prr/api/member/link`** and **`/prr/api/member/unlink`**: play up to
  three phones as one player.

Every rule of a move: [member-move.md](member-move.md).

Everything is a dry run unless the request says `"apply": true`. From
`tools/`, with `NAME` set, and with the player's new and old member numbers
(from CC's log) in place of `NEW` and `OLD`:

```sh
curl -s --cacert ../my/ca/prr-ca.pem -X POST https://$NAME:62002/prr/api/member/move \
    -H "X-PRR-Admin: $(cat data/prr-admin.key)" -d '{"from": NEW, "to": OLD}'
```

The answer lists what would move (`counts`, `lines`); nothing is written.
If it looks right, send it again with
`-d '{"from": NEW, "to": OLD, "apply": true}'`. CC copies every file it
changes to `data/member-moves/` first. Then the player restarts the game.
`link` takes the same `{"from", "to"}` (it puts `from` in `to`'s group);
`unlink` takes `{"member": N}`. A move is refused while either player
is in a multiplayer room. Never share the admin key.

## Troubleshooting

### A phone can't connect

No line from it in CC's log at all.

- **Tailscale is off** on the phone, or signed in to another account than
  the one that accepted the share. Turn it on; the app lists your PC when
  the share works.
- **The share isn't accepted yet.** Send the share again from the
  Machines page; the friend accepts it with their own account.
- **MagicDNS is off** in the friend's own Tailscale network (DNS page of
  their admin console). A test: on the phone, open
  `http://NAME:62002/time` in the browser. A blank page or a certificate
  warning means the phone reached your PC; "can't be reached" means it
  didn't (not tried on a phone yet).
- **CC isn't listening there.** Its start line must say
  `Listening on http://100.x.y.z:62002/` with your Tailscale address.
- **A firewall on the PC:** allow TCP 62002 and UDP 62000-62001 from
  Tailscale.

### Certificate errors

CC logs `tls: handshake from 100.a.b.c failed: 1 so far (SSLError: ...)`:
the phone reached CC but refused its certificate.

- **Wrong CA.** The APK trusts the CA in `ca-bundle.pem` from step 4. If
  you made `my/ca/` again since, the server certificate comes from a CA
  the APK doesn't know: redo steps 4 to 6 (friends install the new APK
  over the old one).
- **Name mismatch.** `rr3_ca.py check ... --host $NAME` prints
  `BAD: ... is not among its names`: make the server certificate again
  for `$NAME` (as in "The server certificate lasts 397 days" above). The
  certificate, `rr3_cleartext.py make --host` and
  `rr3_repoint.py --cc-host` must all use the same name.
- **Expired.** CC's start line says `valid until`: make a new one.
- **A certificate from `tailscale cert`** isn't trusted by your APK. Use
  the one from `rr3_ca.py`.

### "Name too long"

`rr3_repoint.py patch` stops with, for example:

```text
--cc-host 'rr3.mytailnetname1.ts.net' is 25 characters: at most 23
```

With the site address, the whole name must be at most 19 characters.
Give the PC a shorter machine name in the Tailscale admin console, or
pick another tailnet name ([tailnet names](https://tailscale.com/docs/concepts/tailnet-name)).
Then redo steps 3 to 6 with the new `NAME`.

### Everyone started over

Every phone shows up with a new member number, and the old times are
under nobody.

- **CC ran with a new `server.key`**: the file was deleted, or CC was
  started from another folder (a new clone). Stop CC, put your
  `tools/server.key` (and `tools/data/`) back from the backup, start CC.
- **You signed with a new key**: every phone has a new Android id. Sign
  with your old `key.pk8` and `cert.pem` from the backup; friends then
  back up, uninstall and install again, since a build signed with another
  key can't update. If the old key is lost, move each friend's new number
  onto their old one with the admin key.

**Only one friend started over** (a new phone, a factory reset): move
their new number onto the old one with the admin key.

### Multiplayer: empty lobby, or the race won't start

- **The card says "no event":** CC runs without `--omp`.
  **"version error":** the schedule's `cars` key isn't on the phone.
- **Nobody joins:** a room needs 2 phones in the same event at the same
  time. For a test with one phone, start MP with `--min-players 1`.
- **MP logs nothing while a phone searches:** MP isn't reached. Check its
  `--bind` (your Tailscale address), the firewall (UDP 62000-62001) and
  that your APK was repointed with `--mp-host $NAME`.
- **Run CC and MP from the same `tools/` folder:** MP reads CC's files in
  `data/` (member numbers, leagues, blocklist).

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
