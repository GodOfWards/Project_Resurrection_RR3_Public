#!/usr/bin/env python3
"""Online Multiplayer master server and game server for Real Racing 3
(issue #86). The game, with a lib patched by `rr3_omp.py` part host,
sends its matchmaking traffic (Firemonkeys reliable UDP, fmRUDP) to UDP
port 60000 (rr3_repoint.py: 62000, this server's default since v0.54).
This server:

  transport (both ports, as the lib's own server side does)
    Init (0)  version 2       -> InitAck (1) echoing the connection id
              other version   -> Abort (2), reason 0
    Data (3)  reliable        -> DataAck (4): Init id, packet sequence
    Ping (5)                  -> PingAck (6): the ping's two fields, time, 0
    DataAck (4)               -> stop resending that packet
    ClockSync (7)             -> ClockSyncAck (8): server time, ms since 1970
    Abort (2)                 -> forget the connection (and its room seat)
  master server (--port, 62000)
    message 25 (hello)        -> message 26 (game server list): one
                                 server, --game-host : --game-port
  game server (--game-port, 62001)
    19 SET_PLAYER_NAME, 29 SET_CLOUDCELL_MEMBER_ID, 4 LOBBY_CAR_CHANGED
                              -> kept for the roster
    36 JOIN_PUBLIC_ROOM       -> a seat in the room for (kind, event,
                                 league) (v0.23: the player's OMP league
                                 from rr3_cc_server.py's --omp-leagues
                                 file; a 36 before 29 waits up to 2 s;
                                 v0.44: inside a "race_now" custom room
                                 entry's window, a seat in its room)
    59 REQUEST_ROOM_PLAYER_COUNT
                              -> 59 back with the number of players in it
    a room with --min-players -> 6 LOBBY_SETTINGS to each phone (the
                                 roster: name, car, state In Lobby), then
                                 --start-delay seconds later 8
                                 LOBBY_START_RACE (the same roster).
                                 Since v0.13 with --fill-time T the room
                                 first waits up to T s for more phones,
                                 and locks at once at --max-players
    the race messages phones send, once the roster is out (v0.7; since
    v0.11 only 7, 9, 10, 12, 14, 15, 35, 54 and, since v0.12, 57, each
    at its seen size)
                              -> to every other phone of the room as 55
                                 FORWARDING_PACKET_FROM_PLAYER: 37 + the
                                 sender's slot address + the message, as
                                 reliable or unreliable as it came (the
                                 race starts on each phone only when the
                                 others' 10 FINISHED_INTRO arrive this way)
    48 REQUEST_INVITE_ROOM (v0.24, issue #427): u8 kind, u32, u32 size
                              -> 49 INVITE_ROOM: i32 room id, u8 1, u32 pass
                                 key (random): a private room for `size`
                                 phones in the host's league
    39 JOIN_RESTRICTED_ROOM (v0.24): u32 room id, u32 pass key
                              -> a seat in that private room; the race
                                 starts when it has `size` phones. Refused
                                 (wrong key, no such room, full, another
                                 league, not invited) -> 47 ROOM_UNAVAILABLE
    10 FINISHED_INTRO from every phone of the room (v0.8)
                              -> 61 SET_COUNTDOWN to each: 3d 01 + u64
                                 launch time = server ms + --countdown (the
                                 phones' clocks are our ClockSyncAck time;
                                 the start lights run the last 3 s)
                              v0.37 (#891): a phone without a 10
                              --grid-timeout s (30) after the room's first
                              10, or one that drops before the launch, is
                              dropped (an Abort, reason 1); the others get
                              a 15 and a no-time 14 for its slot, then 61

Player names in the roster: the member id from message 29 looked up in
rr3_cc_server.py's data files (--members, then --names, else the in-game
username in --usernames, else "Racer" + the last 4 characters of the
player key, as on the leaderboard); without one, the name from message
19 ("Guest"). The files are only read, again whenever they change. The
member id is NOT verified: a modified game can claim another player's
id (fine for tests, not for a public server). Each player's slot gets a
made-up address 10.0.0.N:60001 (N = slot + 1) and, since v0.6, a unique
id: the member id (0x80000001 + slot without one). The game refuses a
match with two equal unique ids ("Duplicate players"); since v0.11 a
phone claiming a member id already in the room (or one of the no-member
ids) is sent as a phone without one: no member name, a slot id.

Our own Data packets are reliable: resent every second until the game
acks them (at most 10 times). Since v0.57, with --split-size N, a reliable
message over N bytes goes out as fmRUDP pieces (flags 0x05, 0x04 ..., 0x06;
consecutive sequence numbers), each resent on its own. Layouts and the handshake:
analysis/online-multiplayer.md, "Q2 (part)" and "Q11" sections.
--record-only answers nothing (as v0.1).

--game-host defaults to the address of this PC that the phone's packets
arrived on (found per phone with a routing lookup), e.g. the Tailscale IP.

Every datagram, received or sent, is printed as one line (number, time,
port, direction, peer, packet type and fields, master messages decoded)
and, with --save (off by default since v0.5), saved in --out (default
logs-mp/ next to this script) as
  NNNN-PORT-IP-PEERPORT.bin   a received datagram, exactly as received
and one line per datagram in log.txt (time, port, in/out, peer, size,
full hex). The packets may carry phone or account ids: keep the files
private and out of the repo. --no-save is still accepted and changes
nothing.

Checks on what phones send (issue #143, analysis/server-safety.md): a
negative car id (message 4) counts as no car; a name from message 19 is
kept only if it is 1-24 printable ASCII characters (else "Guest"); a
datagram that makes the server fail is logged and dropped, the server
keeps running. Since v0.11 (analysis/server-safety.md, "Relay review"):
only the race messages above are relayed, each at the size the phones
send it, at most --relay-rate per second per phone (others are dropped,
each kind printed once); Data, DataAck and Abort must carry the phone's
Init id (--no-id-check turns that off: the phone's Data id is not traced
in the lib); a phone silent for --idle seconds is forgotten (it no longer
holds up the race start or a room). Since v0.14 an Init from an address
that already has a connection is acked again when it carries the same id;
with a new id the old connection is forgotten first, so one phone never
counts twice in a room (issue #143, 8.3). Since v0.22 (issue #143 item
5): a lobby car (message 4) not in the game's car list (--cars, default
data/car-index.csv, a copy of the repo's tables/car-index.csv; --no-cars)
counts as no car; every roster name, the ones from rr3_cc_server.py's
files too, must pass the message 19 rule; a relayed 9 must carry the
sender's own slot and a 57 an on/off byte of 0 or 1, else it is dropped;
a 35 naming another player's slot is logged and still relayed.

Flood limits (v0.15, issue #143, 8.4): Ping and ClockSync are answered only
on a connection (the phones always send Init first, 2026-10-21/22 logs);
an Init is not answered when the server already has --max-conns
connections (default 64; 256 since v0.55) or the address's IP has --max-per-ip (default 4;
phones behind one router share an IP). Datagrams from an address with no
connection that get no answer are neither printed nor saved; every 10 s
one line sums them up. Since v0.55 (pc-threat-model.md 4) --datagram-log
summary (default) counts positions, forwards, acks, pings, clock syncs
and keep-alives in a "datagrams:" line instead of printing each;
control messages past --control-rate per 10 s are counted (--control-mode
log) or ignored (enforce); a range admit past --range-admit-max distinct
IPs is logged (--range-admit-mode log) or refused (enforce).

Position stats (v0.66, issue #1638, analysis/omp-netcode.md): from a
room's launch time, MP counts each phone's positions (12) and prints one
"OMP positions:" line per phone when it finishes (a real 14), leaves (15)
or drops (Abort or silence): positions received and per second, the mean
and largest gap between arrivals, gaps over 400 ms and over 1 s, positions
lost on the way to MP (gaps in the phone's own unreliable sequence,
0x1467088 `conn+0x1b0`), out of order, and over --relay-rate. The room,
slot and member id; no IP. A phone with no position since the launch gets
the line too ("0 received").

Relay delay (v0.69, issue #1638): for those positions, the time from the
datagram reaching the box to MP sending its copies to the other phones.
Once every phone of the room has its "OMP positions:" line, one "OMP relay
delay:" line per race: positions timed, receive -> send p50, p95 and max
(MP's own loop), and, where the system gives the kernel's arrival time
(Linux, SO_TIMESTAMPNS), the time the datagram waited in the socket before
MP read it, and both together. No IP.

Receive buffer (v0.70, issue #1638): --rcvbuf BYTES (default 4 MiB, 0 =
the system's) is asked for on both ports (SO_RCVBUF), so a pause in MP's
loop delays datagrams instead of dropping them (the Linux default, 208 KB,
holds about a second of a busy hour). MP prints what the system gave; Linux
caps it at net.core.rmem_max, and then MP prints the sysctl that allows it:
  sudo sysctl -w net.core.rmem_max=4194304
(and the same line in /etc/sysctl.d/ to keep it after a reboot).

Admit file (v0.25, issue #452): --admit-file FILE, the file
rr3_cc_server.py writes with --build-admit-file. The master's hello and the
game port's Init are answered only from an IP CC admitted in the last 15
min: a sync on an allowed build and, with CC's --attest-enforce, from a
player who passed key attestation. A missing or broken file admits nobody.
The link is the IP, so phones behind one router pass together.

Blocklist (v0.21, issue #332): --blocklist (default data/blocklist.txt,
the same file rr3_cc_server.py reads; rr3_build_policy.Blocklist) refuses
`ip A.B.C.D` / `ip A.B.C.0/24` rules on both ports: their datagrams get no
answer and drop their connection (summed up every 10 s). A `member N`
rule drops a phone on the game port when its message 29 names that member
id; the master hello carries no member id, and message 29 isn't verified,
so a member rule only stops a phone that sends its own id. A missing file
blocks nobody; it is re-read when it changes. v0.53 (#1310): `mp member N`
and `mp ip …` rules are MP-only bans (rr3_cc_server.py ignores them); MP
applies them like the plain rules, the log naming them "mp member N".

Private rooms (v0.24, issue #427; analysis/online-multiplayer.md "OMP
invites"): the host's 48 makes a room with a random id and pass key and
gets them in 49; the host and the invited friends join with 39 (the
friend's game sends it after Confirm on an rr3://MultiplayerInvite link).
A join is refused with 47 ROOM_UNAVAILABLE (layout known; the numeric
JOIN_ERROR reasons of message 40 are not, so 40 is never sent) when the
key is wrong, the room is gone or full, the joiner's league differs from
the host's, or --invites lists the room without the joiner's member id
(no file or no entry: the pass key alone). The roster goes out when the
room is full (no --fill-time); when the host leaves before that, or after
--private-ttl seconds (default 900) without starting, the room closes and
the phones in it get 47. Open private rooms are written to
--private-rooms (default data/rr3-omp-private-rooms.json) for
rr3_cc_server.py. A phone that aborts its connection and keeps sending
Data with the same id within RECONNECT_S gets that connection back
(issue #427: the invited phone does that right after Confirm); the
"ignored" summary line now shows the first bytes of one ignored datagram.
Since v0.38 (#1072) each open room's entry also lists "ready" (members
with a car) and "expires" (unix time of the --private-ttl close), for the
host's status card on the PRR site; a room whose --invites entry has
"cancelled": true (the host's Cancel room on the site, through
rr3_cc_server.py v6.49) closes like the 15-min close: 47 to its phones.

Linked members (v0.40, issue #1099, #979 D5 and D11; docs/member-link.md):
--member-links (default data/rr3-member-links.json, rr3_cc_server.py
v6.56+'s link groups, only read, again whenever it changes) joins member
ids played as one player on up to 3 phones; the group's lowest id (the
primary) holds its shared data. A blocklist `member N` rule drops every
phone of N's group; roster names and the OMP league are the primary's;
an --invites entry listing any member of a group admits every phone of
it; and a phone is refused (47 ROOM_UNAVAILABLE, public or private) while
another phone of its group is in a room or a match (not yet finished,
left or gone). A missing file = no groups (as v0.39).

Race Selector P2P rooms (v0.26, issue #469; docs/selector-p2p.md): a phone
with rr3_selector_p2p.py v2 joins (36) with event -1000 - 4096 * track -
16 * laps. Every negative event (the selector's; OMP events are positive)
gets a room of its own: no event +-1 merge (#280) and no league split.
When such a room locks, its members and the decoded track and laps are
written to --selector-rooms (default data/rr3-omp-selector-rooms.json;
entries older than SELECTOR_KEEP_S are dropped) for rr3_cc_server.py,
which answers that room's StartMatch with them (v5.60).

Selector rooms detached from OMP (v0.32, issue #689): a public join whose
event is not an OMP event (negative, or positive but not
slot * 1000 + env * 100 + 0..3, see omp_event(); 0 or 1 before v0.45) is "detached": a room
of exactly that event, league 0, out of the OMP pool. Detached rooms are
not in --status-file (no entry, no count) or --laps-file, and every one
that locks goes to --selector-rooms (an event that doesn't decode as v2
with track and laps null, "isolated": true), so rr3_cc_server.py v5.98
keeps all of them off the OMP results and the site.

Race replays (v0.33, issue #691; analysis/omp-replays.md): each public OMP
race, club round (v0.52), invite room (v0.59, "private": true in the
header) and custom room (v0.64, "private" too; not a session's Practice
or Qualy runs; not selector rooms) is recorded from its race start (8) to
the end (every phone finished, left or gone; or 120 s without data; at
most 30 min) in --replays (default data/replays) as
YYYY-MM-DD/<race id>.rpl.gz: one JSON header line (event, league, start
time in Unix ms, players with slot, member id, name and car), then one
record per relayed 12, 14, 15, 35, 54 and 57 and the launch time (61):
<BBI kind, slot, ms since the start> + the message without its type byte.
No addresses, ports or connection ids. --replay-days (14) and
--replay-max-mb (4096) bound the folder; a club round's file is kept
--replay-round-days (90) and goes last under the cap; --replays off
records nothing.

Runs on a PC (or the phone, Termux) next to rr3_cc_server.py. Open UDP
62000 and 62001 (the two ports given) in the PC's firewall. Only the Python standard library
is used. Stop with Ctrl+C.

Usage:
  python rr3_mp_server.py [--bind 0.0.0.0] [--port 62000] [--game-port 62001]
                          [--game-host HOST] [--min-players 2] [--max-players N] [--fill-time 0]
                          [--start-delay 5] [--countdown 5000] [--split-size 0] [--split-members ID,...]
                          [--relay-rate 30] [--idle 30] [--no-id-check] [--rcvbuf 4194304]
                          [--max-conns 256] [--max-per-ip 4]
                          [--build-allowlist FILE] [--blocklist FILE] [--admit-file FILE]
                          [--members FILE] [--usernames FILE] [--names FILE] [--cars FILE | --no-cars]
                          [--member-links FILE | off]
                          [--server-key FILE] [--out DIR] [--save] [--record-only]
                          [--invites FILE] [--private-rooms FILE] [--private-ttl 900]
                          [--selector-rooms FILE] [--status-file FILE] [--no-finish-release]
                          [--relay-after-leave]
                          [--replays DIR | off] [--replay-days 14] [--replay-max-mb 4096]
                          [--replay-round-days 90]
                          [--custom-rooms FILE | off] [--custom-rooms-live FILE] [--custom-rooms-cars FILE]
"""
# Server version (shown at start-up). Bump it with every change to what the
# server answers. v0.1 recorded only; v0.2 answered the fmRUDP transport;
# v0.3 answers the master server hello with a game server list and runs
# the game server port; v0.4 answers ClockSync, the room join and the
# player count, and sends the roster and the race start; v0.5 checks the
# car id and name phones send, survives a datagram that makes it fail, and
# saves datagrams only with --save (issue #143); v0.6 sends each player's
# unique id (flag bit 9, the member id) in the roster; v0.7 relays each
# phone's lobby and race messages to the other phones of its room (msg 55);
# v0.8 sends the start time (61 SET_COUNTDOWN) once every phone is in;
# v0.9 gives every player a grid position in the roster (flag bit 22);
# v0.10 counts grid positions from 1 (pole), as the game does (0xa3f5b4);
# v0.11 relays only known race messages (sizes checked, rate limited),
# checks the connection id, sends a duplicate member id as no member and
# forgets silent phones (issue #143, relay review); v0.12 also relays 57
# GAME_PLAYER_PENALISED (6 bytes), sent by the phones on 2026-10-21;
# v0.13 can wait for more phones before locking a room (--max-players,
# --fill-time; the defaults keep v0.12's rooms); v0.14 handles a second
# Init from one address: the same id is acked again, a new id first
# forgets the old connection, an address joins a room once, and a phone
# that left a locked room no longer counts there (issue #143, 8.3); v0.15
# answers Ping and ClockSync only on a connection, caps connections
# (--max-conns, --max-per-ip) and sums up ignored datagrams instead of
# printing each one (issue #143, 8.4); v0.16 refuses room sizes over the
# game's 43 slots (issue #143, 8.6); v0.17 optionally withholds the game-
# server list unless the master hello names an allowed PRR build; v0.18
# also checks the game port: an Init is answered only from an IP whose
# master hello named an allowed build in the last 15 minutes (issue #242,
# rr3_build_policy.BuildGate shared by both ports); v0.19 puts a join
# for event e in an open room of the same kind for e-1 or e+1 when there is
# no room for e: a phone that rematches from the results screen keeps the
# race slot it raced while a phone coming from the menu has the next one,
# and the track comes from StartMatch (server time), not the event
# (issue #280, analysis/online-multiplayer.md "Rematch from the results
# screen"). The log says "merged"; v0.20 accepts iOS build labels
# `PRR iNN-channel` too (rr3_build_policy v1.2, issue #299); v0.21 refuses
# blocked addresses on both ports and a blocked member id on the game port
# (--blocklist, rr3_build_policy v1.3 Blocklist, issue #332); v0.22 checks
# what one phone sends to the others (issue #143 item 5): a msg 4 car not
# in the game's car list (--cars, default data/car-index.csv, the repo's
# tables/car-index.csv; missing file = car >= 0 only, with a warning;
# --no-cars) counts as no car; every roster name, the ones from
# rr3_cc_server.py's files too, must pass clean_name (else "Racer XXXX",
# then "Guest"); a relayed msg 9 must carry the sender's own slot and a
# msg 57 an on/off byte of 0 or 1, else it is dropped; a msg 35 naming
# another player's slot is logged (once per room) and still relayed;
# v0.23 splits rooms by OMP league (issue #264): a room is (kind, event,
# league), the league being the one rr3_cc_server.py (v5.48+) served the
# member in its last 10536 (--leagues, default data/rr3-omp-leagues.json,
# read again when it changes; no file, no member id, a member id another
# connected phone already uses, or an unknown member = league 1); a join
# (36) that arrives before the member id (29) waits up to JOIN_HOLD_S for
# it; the room count (59) counts the player's own league's room;
# v0.24 makes private rooms for OMP invites (issue #427): 48 -> 49 with a
# random room id and pass key, 39 joins (refused with 47), the race starts
# when the room is full, it closes when the host leaves or after
# --private-ttl; open rooms are written to --private-rooms; --invites
# (written by rr3_cc_server.py, phase 2) limits who may join; an aborted
# connection that keeps sending is restored within RECONNECT_S; the
# ignored-datagram summary shows a sample.
# v0.25 (#452 phase 2): --admit-file FILE (rr3_cc_server.py's
# --build-admit-file) answers the master hello and the game port's Init only
# from an IP CC admitted in the last 15 min: a sync on an allowed build and,
# with CC's --attest-enforce, a passing key attestation. MP's lobby is UDP
# and carries no token, so the phone's IP is the link. Phones behind one
# router share it. A missing or broken file admits nobody.
# v0.26 (#469 part 2): Race Selector P2P joins (negative events; with
# rr3_selector_p2p.py v2, -1000 - 4096 * track - 16 * laps) get exact rooms
# (no +-1 merge, no league split); locked selector rooms go to
# --selector-rooms (members, track, laps) for rr3_cc_server.py v5.60.
# v0.27 (#427): a private room starts only when it is full and every phone
# in it has a car (msg 4, car >= 0). The invited phone joins from the
# game's popup before car select (msg 4 car -1); v0.26 sent the roster with
# no cars and started the race, and both phones crashed (2026-11-08). A
# later msg 4 re-checks the room; the --private-ttl close still applies.
# v0.28 (#374, #542): --status-file (default data/mp-status.json) is written
# every STATUS_S seconds, atomically: counts (rooms, players in rooms,
# players still searching) and one entry per open room (public filling,
# private, locked and started; state, private flag, league, players, max,
# seconds since it was made, the member ids by the roster's rule) for
# rr3_cc_server.py's /prr/api/status and /prr/api/live. No track, no
# names, no addresses. Public rooms get a creation time when made.
# v0.29 (#614, Tom 2026-11-10, option a): phones on carrier networks
# (carrier-grade NAT) reach CC and MP, and even MP's two ports, from
# different addresses of one pool, so the exact-IP admit check refused
# them (7 addresses on release night, b54/b55-stable included). The admit
# check (master hello, game port Init) and the game port's build cache now
# also match the address range: IPv4 /24, IPv6 /64 (range_key). A match by
# range is logged ("admitted by range"). Refusal lines carry the time.
# v0.30 (#359, Tom 2026-11-11: "let the finishers just continue on towards
# the finish menu without having to wait for other opponents"): a phone
# whose player finished waits on WAITING FOR OPPONENTS (0xf36894) until
# every roster slot is finished, left or disconnected (0x12ea148), and only
# then sends FinishedMatch 10532 (analysis/online-multiplayer.md "Race end:
# what the finisher waits for"). When MP relays a real 14
# GAME_PLAYER_FINISHED_RACE (a time other than 0 and -1) from a phone, it
# now also sends that phone alone a 14 for every player of the room still
# racing (no real 14 or 15 yet, not gone), from that player's slot address,
# with time and best lap -1 (no time): the phone's parser (0xbaff50) marks
# the slot finished, the wait ends and the results come up at once, the
# players still racing with an empty time. CC takes each player's own
# report at settle, so the results stay theirs. --no-finish-release turns
# it off.
# v0.31 (#638 S1, Tom 2026-11-12 "Go ahead with S1"): OMP lap times for
# CC. Each 54 CURRENT_LAP_COUNT (i16 laps, u32 best lap ms; sent at every
# lap line of the sender's own car) and each 14 GAME_PLAYER_FINISHED_RACE
# about the sender's own slot (u32 race ms, u32 best lap ms) that MP relays
# is appended to --laps-file (default data/mp-laps.jsonl) as one JSON line:
# room id, launch time (61), the room's member ids, the sender's member id,
# receive time (Unix ms) and the fields. Phones without a member id are
# left out. rr3_cc_server.py v5.94 joins them to the settled match (best
# lap, every lap). Layouts from the lib only (#523): untested in game.
# v0.32 (#689, Tom 2026-11-12: selector P2P rooms "completely different
# and detached from normal OMP", option c, server part): a join is OMP only
# for an event e < 10000 with e % 100 in (0, 1) (slot * 1000 + env *
# 100 + 0 or 1: 1001, 5000, 5001, 6000, 6001 seen; 0 <= e). Every other event is
# detached (selector-p2p@v2 phones whose OMP slot was left >= 0 send
# slot * 1000 + laps, and develified phones a leftover): exact room, league
# 0, no +-1 merge, isolated from OMP rooms instead of refused (Tom). Detached
# rooms are left out of --status-file (entries and counts, also phones
# still held with such an event) and --laps-file, and every locked one is
# written to --selector-rooms (track and laps null when the event doesn't
# decode, with "isolated": true) so that CC v5.98 stores none of them. A
# selector phone that sends exactly an OMP event (laps 0 or 1 with a
# leftover slot) still looks like OMP: only selector-p2p@v3 (b57) fixes it.
# When an OMP room locks, its members' --selector-rooms entries are
# dropped, so CC doesn't take their next OMP race for a selector one.
# v0.33 (#691, Tom 2026-11-12: "Go"; public, 14 days, OMP only): race
# replays. Each public OMP room that starts (8) gets a file in --replays
# (default data/replays/YYYY-MM-DD/<race id>.rpl.part, gzipped to .rpl.gz
# when the race ends): a JSON header (event, league, start, players: slot,
# member id, name, car) and a record per relayed 12/14/15/35/54/57 plus the
# launch time. No addresses. Retention --replay-days 14 and --replay-max-mb
# 1024 at start-up and hourly; a .part left by a restart is gzipped at
# start-up. Field meanings: analysis/omp-replays.md (live check, section 8).
# v0.34 (#774, Tom 2026-11-15: "Let's code it"): a phone that left stops
# reaching the room. In the Bathurst replay of 2026-11-15 (match
# 1083775405) the quitter's phone sent its 15 (left), 2 ms later a 14 with
# the time so far, and about 1.2 s later a 12 that put its car on the
# leader's spot; the others then showed the quitter in front. Once a phone
# has sent a 15, MP neither relays nor records (replay, --laps-file)
# anything more from it; the 15 itself still goes out. Logged once per
# phone. A 35 (disconnected) doesn't count: a phone that really dropped
# sends nothing more anyway, and one that names itself in a 35 and races
# on (not seen) must not freeze. --relay-after-leave brings back v0.33
# (everything relayed).
# v0.35 (#327, Tom 2026-11-16, D4/D5): multiclass OMP races. --classes
# (default data/rr3-omp-classes.json, written by rr3_cc_server.py v6.22's
# --omp-classes; 'off' = none) gives each car's class number for the event
# window now. In an OMP room (not private, not detached) where a slot's car
# has a class, messages 6 and 8 carry flag bit 11: one u32 per slot, that
# car's class number (0 = no class), after bit 9's unique id and before
# bit 22's grid position. rr3_omp_classpos.py (omp-classpos@v1, #831)
# reads it (slot+0x2e4) to show the position within the class; other
# phones store it and nothing reads it (#795). The room's lobby line names
# the classes. Untested in game.
# v0.36 (#870, Tom 2026-11-17 "Go with b"): since v0.34 the others never
# saw a quitter's race end: a quitting phone sends 15 (left) and, ~2 ms
# later, a 14 for its own slot; v0.33 relayed both and that 14 marked the
# slot finished (+0x7c), which the race-end wait (0x12ea148) needs. v0.34
# drops the 14 with everything else after the 15, so the others waited
# until they quit by hand. Now, right after relaying a quitter's 15, MP
# sends every other live phone a 14 for the quitter's slot with no time
# (0xFFFFFFFF, the v0.30 finish-release message), reliable, from the
# quitter's slot address. Not for a phone that had already finished (its
# real time stays), not twice, not with --relay-after-leave (its own 14 is
# relayed then) or --no-finish-release. The quitter's own messages stay
# dropped (#774). Logged once per quitter. Untested in game.
# v0.37 (#891, Tom 2026-11-17: "max 20 or 30 seconds"): a room no longer
# waits for ever on the grid for a phone that never loads. Each phone
# starts its countdown only when every other slot has state 3 (its 10)
# or +0x7c/+0x7d/+0x7e (0xbaed1c), and needs MP's 61, which MP sends only
# when every live phone has sent 10. --grid-timeout (default 30 s, 0 =
# off) runs from the room's first 10: when it runs out, every live phone
# without a 10 is dropped (gone, an Abort with reason 1, nothing more from
# it), and every other phone gets, reliable, from that slot's address, a
# 15 (+0x7d, reported as left) and then a 14 with no time (+0x7c; the
# forfeit end in 0x10045b8 needs +0x7c or +0x7e, and -1 never starts the
# 30 s finish timer); then the 61 as usual. The same release for a phone
# that drops (Abort, silence) after the race start (8) and before the 61:
# MP then sent the 61, but the others waited on its slot. One log line per
# phone. --laps-file gets a {"msg": "noshow"} line per such phone with a
# member id (rr3_cc_server.py: not a starter), and every line's "members"
# is now the roster as the race started (8), not the phones still
# connected (after a drop, CC's exact member match failed). Not in the
# replay. Research: analysis/omp-grid-wait.md. Untested in game.
# v0.38 (#1072, Tom 2026-11-24): the host's invite status and Cancel room
# on the PRR site. --private-rooms entries gain "ready" (member ids in the
# room whose car is set, written again when a car arrives) and "expires"
# (unix time of the --private-ttl close). tick() closes an open private
# room whose --invites entry has "cancelled": true (rr3_cc_server.py v6.49
# writes it on the host's Cancel room): 47 to the phones in it, log line
# "closed: the host cancelled on the site". No new flags. Untested in game.
# v0.39 (#961, Tom 2026-11-25: "add the MP guard"; option B, the friend
# follows the host's league): an invitee whose lobby car (message 4) is not
# in the room's "cars" (--invites; rr3_cc_server.py v6.52 lists the room
# league's car ids) is taken out of the room with 47 ROOM_UNAVAILABLE and
# logged ("car N is not in the room's league L cars"). That happens when
# the friend's phone hasn't synced its schedule since CC switched their
# league, so its car select showed another league's cars. The host is not
# checked (older builds pick by the last race's league). No "cars" entry:
# any car, as before. No new flags. Untested in game.
# v0.40 (#1099, #979 D5, D11; part 3 of 3 of "one account on two phones"):
# linked members. --member-links (default data/rr3-member-links.json, the
# link groups rr3_cc_server.py v6.56+ writes; 'off' = none) is read again
# when its mtime changes. A blocklist `member N` rule covers N's group
# (rr3_build_policy v1.4 Blocklist.group); Names and Leagues resolve a
# member through its group's primary (the lowest id, which holds the
# shared name and league; CC doesn't copy them into each member's entry);
# Invites.members lists every phone of a listed member's group; and a
# phone is refused with 47 (public 36 or private 39; a host refused at its
# own 39 closes its room) while another phone of its group is in a room or
# a match not yet finished (real 14), left (15) or gone. Untested in game.
# v0.41: the grid-drop log line names v0.37 (#891), the version that added
# it; since v0.38 it printed the running version. Nothing answered changes.
# v0.42 (#1112, Tom 2026-11-25 option B): a Race Selector P2P room locks
# at most at its track's grid seats (GRID_SEATS, from the census
# tables/track-grid-spots.csv): a car whose grid place has no spot on the
# track starts at the origin, in the air (lib 0x1020264). So a selector
# room on sebring-johnson locks at 14 and on sebring-school at 20 even with
# a larger --max-players; on every other track nothing changes up to 22.
# OMP rooms, invite rooms and selector events that don't decode keep
# --max-players. No new flags. Untested in game.
# v0.43 (#1109 option A, Tom 2026-11-25): custom rooms and scheduled
# sessions made by an admin. --custom-rooms (default
# data/rr3-custom-rooms.json, edited by hand on the box; checked by
# rr3_custom_rooms.py, read again when it changes; a bad entry is logged
# and skipped) lists entries; from an entry's "open" MP holds a keyed room
# for it (random room id and pass key, like an invite room but with no
# host 48 and no owner). A 39 with the room id and key joins (a "private"
# entry with "members" admits only them; the served league is not
# checked); a full room seats the 39 in an overflow room of the same
# entry (new room id, same link). A lobby car not in the entry's "cars"
# (--custom-rooms-cars, written by rr3_cc_server.py v6.60: the car ids of
# the entry league's group this week) gets 47. With "start": at that time
# each room with "min_players" or more phones with a car gets its roster
# and starts, a phone still without a car gets 47 first, and a room with
# fewer closes with 47. Without "start": a room starts when full and every
# car is picked (as v0.27) and closes --private-ttl after "open". Every
# room goes to --custom-rooms-live (default data/rr3-custom-rooms-live.json,
# mode 0600: it holds the pass keys) for CC: entry, room, link, key,
# state, members, ready, league, track, laps, index, expires, host, port;
# started and closed rooms stay there CUSTOM_KEEP_S. Custom rooms are kept
# out of the public pool, the status counts (a separate "custom" count),
# --laps-file and the replays. Untested in game.
# v0.44 (#1109 D3, Tom 2026-11-27: joining without the in-game browser):
# Race Now joins public custom rooms. While MP holds a public entry with
# "race_now": true open (from "open" until "start", or until --private-ttl
# after "open" without "start"; rr3_custom_rooms.py v1.1), a 36 with an
# OMP event from a phone whose OMP league (league_of) is the entry's
# "league" is seated in that entry's room, as a 39 with its link would be:
# the first room of the entry with space, else an overflow room. The event
# id is not compared (it rotates every 300 s, #629 research §3): the
# roster carries no event, and CC finds the room by its members, so phones
# with different event ids share a room. A lobby car not in the entry's
# "cars" gets 47 (at the 36, or at a later 4, as for link joins). Other
# leagues, selector joins, private entries and entries without
# "race_now" get public rooms as before; outside the window nothing
# changes. Pooled phones count as "custom" in --status-file. With two
# such entries for one league open at once, the first in the admin file
# takes the joins. No new flags. Untested in game.
# v0.45 (#1198, Tom 2026-11-28: "we need to fix it urgent"): an OMP event's
# last part is the phone's league in the lib's numbering ([mp+0x120]: 1 = A,
# 2 = B, 3 = C; 0 after a selector race), which CC v6.33's StartMatch field
# 4 and omp-league@v1+ set to 2 or 3 for B and C players. v0.32 took only
# parts 0 and 1 as OMP, so every B and C matchmaking race (e.g. 8003) was
# detached, written to --selector-rooms as "isolated" and never stored by
# CC (60% of the reports). omp_event() now takes parts 0..3, and an OMP join
# goes to the open room of its exact event, else the fullest open room of
# the same race slot (omp_base(): event - event % 100) and league: the
# v0.19 +-1 merge (#280) widened to the whole slot, so phones that send
# 8001 and 8003 meet (MP splits leagues itself, league_of). Cost: a b55
# phone (selector-p2p@v2) with a leftover slot and 2 or 3 laps looks like
# OMP again (b56+ send negative events). No new flags. Untested in game.
# v0.46 (#1212, Tom 2026-11-28): two leagues' rooms joined into one
# multiclass race. The --classes file's window may carry "merge": [[a, b]]
# (rr3_cc_server.py v6.75, our league numbers 1-3). When a public OMP room
# of league a locks (--min-players and the --fill-time wait over, or full)
# and league b's room of the same race slot is still filling with
# --min-players live phones, and the two fit --max-players, both lock as
# one room: one roster, slots (= grid places) by class number, the file's
# first class in front. Otherwise the room locks alone, as before; a ready
# room never waits for the other league, and each filling room keeps its
# own "players matchmaking" count. Needs --fill-time above 0 (with 0 a
# room locks at --min-players, before the other can be ready) and the
# finisher release (never joined with --no-finish-release). --status-file
# rooms get "merged": <league>. No new flags. Untested in game.
# v0.47 (#1218, Tom 2026-11-28): repeating custom rooms. An admin entry
# with "every" (rr3_custom_rooms.py v1.2) is read as one ordinary entry
# per start ("<id>-<MMDDHHMM>"), with its own open and start and the
# track and laps of its turn in "races"; custom_tick asks for the entries
# at its own clock. Each start is a room like any other custom room
# (open, joins, overflow, start or close below the minimum). No new
# flags. Untested in game.
# v0.48 (#1109, Tom's room test 2026-11-28: CONFIRM gave "online
# matchmaking failed", the log "OMP game port denied build unknown"): a
# room or invite link sends the phone straight to the game port. With
# --build-allowlist the game port only took an address whose hello the
# master had seen in the last 15 min, so a phone that had not tapped Race
# Now was refused. Now, when the master has no label for the address and
# --admit-file is set, the game port takes the build label CC admitted the
# address (or its range) with, if the allowlist allows it. Without
# --admit-file nothing changes. No new flags. Untested in game.
# v0.49 (#1227, Tom 2026-11-29): player rooms. A second rooms file,
# --custom-rooms-players (default data/rr3-custom-rooms-players.json,
# written by rr3_cc_server.py v6.78 when a player creates or closes a room
# on the PRR site), is read with the admin file (rr3_custom_rooms.py v1.3,
# CustomRoomsSet; an admin entry wins on an id clash). Its rooms work as
# admin rooms. A room the creator closes leaves the file, so MP closes it
# ("its entry was removed from the admin file"). Untested in game.
# v0.49 also (#1109, Tom's room test 2026-11-29, attempt 18:46:41): a link
# join opened the game port, synced its clock, aborted the connection and
# went on with another ClockSync on it, which MP ignored ("no connection"),
# so the phone gave up ("Online matchmaking failed"). Since v0.24 MP took
# only Data on a just-aborted connection. Now a ClockSync or Ping from an
# address whose connection was aborted in the last RECONNECT_S (10 s) is
# answered too (logged "sent a ClockSync after aborting connection …:
# answered"); the phone's Data then restores the connection as before.
# Untested in game.
# v0.50 (#1109, Tom's room test 2026-11-29): a phone joining a custom room
# alone (link or Race Now) dropped exactly 30 s after CONFIRM with "You have
# been disconnected from this online match", car picked or not: the join
# arms the phone's 30 s launch timer, which only a countdown message
# changes. MP now sends message 61 with set 0 (clear_countdown) to the phone
# right after seating it in a custom room, before anything else; the room's
# own countdown (61 set 1) arms it again at the start. Untested in game.
# v0.51 (#1271, Tom 2026-12-01: "let's fix it"; analysis/omp-wrong-league-cars.md):
# public OMP rooms took any car. MP split them by the league CC served, but
# checked a car against a league only in invite and custom rooms, so an F1
# raced a C League room on 2026-11-29 (and a B car an A room, NASCARs a B
# room, a Jesko a ranked C race). MP now reads --league-cars (default
# data/rr3-omp-league-cars.json, written by rr3_cc_server.py v6.88: each
# league's car ids this window) and refuses with 47 (room unavailable) a
# public OMP join whose lobby car (4) is not in the list of the room's
# league, and takes out of its room a phone whose car comes after the join
# (36) and is not in it. Logged "refused: car N is not in league L's cars
# (a league X car)" / "taken out: …". Only refuses: a phone is never moved
# to its car's league (CC takes a race's league, pay and tracks from the
# served league; Tom, 2026-12-01). No car yet, no file or no list for the
# league: any car, as before. Selector, invite and custom rooms unchanged.
# Untested in game.
# v0.52 (#1269, clubs v1, Tom 2026-12-01): club rounds. A third rooms file,
# --custom-rooms-clubs (default data/rr3-custom-rooms-clubs.json, written by
# rr3_cc_server.py v6.89 from 24 h before a round's start; 'off' = none), is
# read with the admin and players files (rr3_custom_rooms.py v1.5). An entry
# with "round" ({club, champ, round}) is a club room:
# - "overflow": false (every club room): a join to a full room gets 47
#   ("room full"), never an overflow room; a round is one race;
# - its race is recorded for the replays (other custom rooms stay without),
#   with the round in the header and a cap of CLUB_REPLAY_MAX_S (4 h)
#   instead of REPLAY_MAX_S; the file still ends when the race ends;
# - its lap rows (54, 14, noshow) go to --laps-file with "round": the entry
#   id, for CC's classification by laps and best laps;
# - it stays in --custom-rooms-live after it started or closed until its
#   entry leaves the clubs file (CC removes it once the round is settled),
#   at most CLUB_KEEP_MAX_S (6 h) after its start, so the site shows it
#   racing for the whole race;
# - log lines name it by its entry id, which is the round id (c-12-3-4).
# Club rooms count in the "custom" status count. Untested in game.
# v0.53 (#1310): MP-only bans. The blocklist is read with
# rr3_build_policy v1.5 Blocklist(mp=True): `mp member N` and `mp ip …`
# rules (which rr3_cc_server.py ignores) refuse here exactly as the plain
# `member` / `ip` rules do (both ports for ip, message 29 for member, the
# member's link group too); the log names the rule ("blocked (mp member
# 1025)") and the start line counts them ("…, 2 mp-only rule(s)").
# Untested in game.
# v0.54 (#1362, part of #1343 C2): --port defaults to 62000 and --game-port
# to 62001, the ports rr3_repoint.py writes into the lib (were 60000 and
# 60001). A lib not repointed (rr3_omp.py alone, by default) sends to the
# game's own 60000: pass --port 60000. The box passes both ports.
# v0.55 (pc-threat-model.md 4): limits a scripted client could abuse.
# --max-conns defaults to 256 (was 64; rooms of 11-14 race live, 2026-12-03).
# A 14 / 54 is recorded in --laps-file only after the relay rate check (was
# before it, so a flood of them grew the file). --datagram-log summary (the
# new default) no longer prints the high-volume datagrams (positions 12,
# forwards 55, acks, pings, clock syncs; mp.log grew ~2.4 GB a day): a
# "datagrams:" line every 10 s per port counts them; everything else is
# printed as before; "all" prints every datagram (rr3_mp_traffic.py needs
# it). Control messages (4, 19, 29, 36, 39, 48, 59 on the game port, 25 on
# the master) are counted per connection and type: past --control-rate
# (20) in CONTROL_WINDOW_S (10 s; phones poll 59 about once a second),
# --control-mode log (default) only counts them in a "control:" line once
# a minute, enforce ignores them (still acked). Admit by range: one range
# letting in more than --range-admit-max (8) distinct IPs in 15 min is
# logged once ("log only", no IP or range in the line); --range-admit-mode
# enforce refuses the extra IPs. Untested in game.
# v0.56 (#1112 option B, Tom 2026-12-07): a byte cap on the roster. The
# phone reads at most 512 bytes of a datagram, so the roster record (msg 6
# / 8, from the msg byte) must stay <= ROSTER_MAX (502; past it the phone
# reads stale values, two cut slots give "Duplicate players";
# analysis/mp-player-limit.md 8). roster_bytes() counts a room's record:
# 11 + per slot 22 (car included, always counted) + the name, + 4 per slot
# when the room could get bit 11. A public or selector room the joiner
# doesn't fit locks without them and the joiner gets a new room; two
# leagues' rooms are not merged over the cap; a custom, site or club room
# "has space" only if the slot fits both size and the cap (else the next
# room, an overflow room, or 47 without overflow), and an invite room
# refuses with 47; a custom or invite room passed over for bytes has its
# size lowered to the phones in it, so it can start. roster() shortens the
# longest names (each >= 1 character) if a record is still over the cap
# (a late msg 19) and logs it once per room. Lock lines give "roster N/502
# bytes". Untested in game.
# v0.57 (#1112 option E, Tom 2026-12-07): MP splits big reliable messages
# into fmRUDP pieces, as the phone does with its own (sender 0x1466e34,
# receiver 0x1468ce0; analysis/mp-player-limit.md 10). --split-size N
# (0 = off, the default: v0.56 byte for byte; 502 = on; 64-501 test sizes;
# over 502 refused): data() sends a payload over N bytes as pieces of N
# (the last one shorter) with consecutive sequence numbers, flags first
# 0x05, middle 0x04, last 0x06 (one piece stays 0x07), each resent on its
# own. data() now returns a list of datagrams at every call site.
# --split-members ID,ID,...: only those members' connections split. A
# room whose phones all get split messages has no ROSTER_MAX budget (only
# room_max()); otherwise v0.56's checks apply. One log line per split
# message; an incoming Data packet with piece flags is logged once per
# connection (not joined). Untested in game.
# v0.58 (#1532, Tom 2026-12-08): custom rooms with their own car group
# ("cars") on any track. A room with "cars" takes a car when it is in the
# group's list in --custom-rooms-cars (CC v7.19 writes it only for a
# shipped PRR_ group), whatever the player's league; the v0.51 league check
# stays for public rooms only (custom rooms never had it). A join (39) to
# a room with "cars" that has no list in that file (CC skipped the entry:
# not a shipped group) gets 47 ("its car group X is not served"), never
# any car; without --custom-rooms-cars nothing changes. Refusals name the
# group ("not in the room's car group X"). GRID_SEATS moved to
# rr3_custom_rooms.py v1.6, which now refuses entries over 22 or over the
# track's grid seats, on tracks 29 and 143, and "cars" with "race_now".
# Untested in game.
# v0.59 (#1565 part 3, Tom 2026-12-09): replays of private (invite) rooms.
# replayable() now takes a private room too (Race Selector rooms, detached,
# still not; other custom rooms than club rounds still not). Its race file
# is the same format 1 with "private": true in the header line, so CC
# (v7.23) leaves it out of the public list and links it only from the race
# result; an older CC reads it as any race and lists it. The log line says
# "recording private OMP race". Same retention as every replay
# (--replay-days, --replay-max-mb). No new flags. Untested in game.
# v0.60 (#1565, Tom 2026-12-09: club rounds 90 days): a club round's race
# file (header "round", v0.52) is kept --replay-round-days (new, default
# 90); public and private races stay --replay-days (14). Retention now
# works per file: a day folder past --replay-days loses its other files,
# its club-round files stay until --replay-round-days (the folder goes
# with its last file). Same layout, so CC finds them as before and files
# of older versions keep working (a round file is told by its header
# line, read once per file). Under --replay-max-mb every other file goes
# before any club round; if club rounds alone are over the cap, the
# oldest of them go too. Untested in game.
# v0.61 (#1565, Tom 2026-12-09: "Raise the replay cap to 2048 MB", then
# "Then let's set it to 4096"):
# --replay-max-mb defaults to 4096 (was 1024). At 1024 the cap already
# held public races to about 11.5 days, not 14 (~1,130 a day at 73-83 KB
# on disk), and club rounds (90 days) are kept ahead of them. No new
# flags. Untested in game.
# v0.62 (#1524 S4-S5, race sessions: Practice -> Qualy -> Race; reads
# rr3_custom_rooms.py v1.7's "phases", "grid" and "fill"). An entry with
# "phases" (a session; [] = the Race alone) is run by its clock:
# - Practice and Qualy: a join (39) is seated in the phase's open run; a
#   run starts "fill" s after its first phone with a car (or at once when
#   every registered member is in with a car), even with one phone
#   (omp-session@v1 lets the game start it); a phone with no car then gets
#   47. A join to a started run goes to the next run (the same link: MP
#   keeps one open room of the current phase). At the window's end the
#   open run closes (47): no new run starts after it; started runs finish.
# - The race room opens at the last phase's end (or "open"): one room, no
#   overflow, registered members only (as v0.52 club rounds). At "start"
#   its phones are ordered by the entry's "grid" before the roster (slot =
#   grid place); members not in "grid" go last, in join order.
# - A join to a session from a phone whose build label isn't an Android
#   bNN >= --omp-session-build (new, default 0 = no build has
#   omp-session@v1: every session join gets 47) gets 47. The label is the
#   one the build gate or CC's admit file gave the address (v0.48); with
#   neither (--build-allowlist and --admit-file off) it isn't checked.
# - --laps-file: rows of session rooms carry "session" (the entry id) and
#   "phase" (practice, qualy or race); runs of a club round carry no
#   "round". A relayed 57 (GAME_PLAYER_PENALISED) from a run's phone is
#   written too: "msg": 57, "on" (its byte), "ms" (its u32).
# - --custom-rooms-live: every room has "phase" (null outside sessions)
#   and a waiting run "fill_at" (Unix s).
# - --custom-rooms-sessions (new, default
#   data/rr3-custom-rooms-sessions.json, written by rr3_cc_server.py v7.29;
#   missing = none): the one-off sessions, a fourth rooms file.
# Runs are never replayed. Nothing changes until a session entry exists.
# Untested in game.
# v0.63 (#1524 decision 17, 2026-12-10): the build check above applies only
# to joins of a Practice or Qualy run; the race room seats any registered
# member on any build (iPhones included), as any custom room. With
# --omp-session-build 0 every run join still gets 47. No new flag.
# Untested in game.
# v0.64 (#1565, Tom 2026-12-10: player-made rooms get no replay): every
# custom room's race is recorded, not only club rounds: the Rooms tab's
# rooms (rr3_custom_rooms.py), admin rooms and a session's race room.
# v0.52-v0.63 took a custom room only when it was a club round, so e.g.
# a player's room raced after v0.62 had "replay": null. A custom room is
# a private room, so its header has "private": true (as an invite room,
# v0.59): CC (v7.23+) leaves it out of /prr/api/replays and links it only
# from the race result. Kept --replay-days (14); club rounds as before
# ("round", --replay-round-days 90; their header has had "private": true
# since v0.59 too). Practice and Qualy runs are still never recorded,
# Race Selector (detached) rooms still not. No new flags. Untested in
# game.
# v0.65 (#1524 decision 24, 2026-12-10): one car per driver in a session.
# A session entry's "member_cars" (rr3_custom_rooms.py v1.8, written by
# rr3_cc_server.py v7.32 for one-off sessions and rounds) gives a member's
# car: a car message with another car from that member (or a phone linked
# to them) in the session's run or race room gets 47 at once (as an
# invitee's wrong car, v0.39), and a phone that reaches a run's or the
# race's start with another car is taken out (47) as one with no car. A
# member with no car in "member_cars" may race any car of the group, as
# before. No new flag. Untested in game.
# v0.66 (#1638, Tom 2026-12-10: "add the per-player stats"): position
# stats per phone and race, one "OMP positions:" line when the phone
# finishes, leaves or drops (see "Position stats" above). Counts start at
# the room's launch time (61). Lost = gaps in the phone's unreliable Data
# sequence (its own counter, separate from the reliable one: 0x1467088
# reads conn+0x1b0, 0x1466e70 conn+0x188). Log only: nothing relayed,
# answered or recorded changes. No new flags. Untested in game.
# v0.67 (#1227, Tom 2026-12-10: players reported "room is full"; the logs
# showed joins of 1/5 that never grew and no reason for it): a phone that
# leaves a custom room still open is logged, with the time and why:
# "OMP custom room <id>/<n> (<room>): member M left: <why> (k/size)",
# why = "silent for 60 s" (idle), "Abort" (the phone ended the
# connection), "blocked", "a new connection from the same address",
# "moved to <room>" (its next custom room join), "joined invite room N",
# "joined a public room". Custom room lines (opened, joined, refused,
# taken out, closed, started) carry the time as the refusal lines do
# (stamp(), v0.29), so a "taken out" line can be put next to CC's 10536
# answers. Log only: nothing answered or recorded changes. No new flags.
# v0.68 (#1651, Tom 2026-12-10: "go with option A"): each room in
# --custom-rooms-live also gives "seats": [[member, unix], ...], every
# member MP seated in it (39 or a Race Now join) with the time of their
# last seat, kept after MP takes them out (47) or they leave, for as long
# as the room is in the file. CC v7.35 reads them as seats, so a seat
# that ended (47) before CC next read the file still counts (CC v7.34
# saw only members still in "members"). Nothing answered changes. No new
# flags. Untested in game.
# v0.69 (#1638, Tom 2026-12-11: "do both"; players report more desync when
# more rooms race at once): relay delay per room and race, one "OMP relay
# delay:" line once every phone of the room has its "OMP positions:" line
# (see "Relay delay" above). On Linux the game sockets ask for the
# kernel's arrival time (SO_TIMESTAMPNS, read with recvmsg), so the time
# a datagram waited in the socket before MP read it counts too; elsewhere
# (or if the option is refused) only MP's own receive -> send. Log only:
# nothing relayed, answered or recorded changes. No new flags. Untested in
# game.
# v0.70 (#1638, Tom 2026-12-11: "yes, do both"; the old MP socket had
# dropped 2,590 datagrams in about 8 hours with the 208 KB default):
# --rcvbuf BYTES (default RCVBUF_BYTES, 4 MiB; 0 = the system's) asked for
# on both ports with SO_RCVBUF; one start line per port gives what the
# system granted and, when it is less, the sysctl that allows it (see
# "Receive buffer" above). Nothing answered or relayed changes. Untested
# in game.
# v0.71 (#1638, Tom 2026-12-11: "yes, add the date to the MP log"): the
# time on [----] lines (stamp(): OMP positions, relay delay, refusals,
# custom rooms, ...) carries the date, "2026-12-11 18:41:04.505", since
# mp.log spans days and a time alone was read against the wrong day.
# Datagram lines ("[0042] 20:15:03.123 ...") keep the time only, as
# rr3_mp_traffic.py reads them. rr3_box_check.py v1.6 splits joined lines
# at the dated form too. Log only. No new flags. Untested in game.
# v0.72 (#1269 decision 20, clubs v1.11): a custom room entry with a
# "grid" (every club round now: the club's grid mode, frozen when the room
# opens) is seated in that order at its "start" (grid_order, slot = grid
# place), not only a session's race room. Entries without "grid" keep
# join order. No new flags. Untested in game.
VERSION = "0.72"

import argparse
import csv
import datetime
import gzip
import ipaddress
import json
import os
import re
import secrets
import shutil
import select
import socket
import struct
import sys
import time
import zlib

from rr3_build_policy import AdmitFile, Blocklist, BuildAllowlist, BuildGate, BUILD_TAG_TEXT_RE, \
    ip_key as policy_ip_key
from rr3_custom_rooms import CustomRoomsFile, CustomRoomsSet, PLAYER_ENTRIES_MAX, CLUB_ENTRIES_MAX, \
    GRID_SEATS, SESSION_ENTRIES_MAX, phase_at
from rr3_custom_rooms import race_open as session_race_open

# fmRUDP packet types: the first byte (dispatcher 0x1467e34).
INIT, INIT_ACK, ABORT, DATA, DATA_ACK, PING, PING_ACK, CLOCK_SYNC, CLOCK_SYNC_ACK, BROADCAST = range(10)
NAMES = ["Init", "InitAck", "Abort", "Data", "DataAck", "Ping", "PingAck", "ClockSync",
         "ClockSyncAck", "BroadcastDiscovery"]
VERSION_RUDP = 2                # InitPacket version the lib accepts (0x14687bc)
RELIABLE = 0x04                 # DataPacket flags bit 2 (0x146bd08)
OUR_FLAGS = 0x07                # flags the phone uses on its Data packets
PIECE_FIRST, PIECE_LAST = 0x01, 0x02     # v0.57: flags bits 0 / 1, first / last piece of a split message
SPLIT_MAX = 502                 # v0.57: --split-size at most (the phone reads 512 - 10 header bytes a piece)
SPLIT_MIN = 64                  # v0.57: --split-size at least (64-501: test sizes)
ABORT_BAD_VERSION = 0           # Abort reasons (0x1468bf8, 0x1469910, 0x1468b38)
RESEND_S, RESEND_MAX = 1.0, 10
JOIN_HOLD_S = 2.0               # a 36 before its 29 waits this long for the member id (v0.23, #264)
PRIVATE_TTL_S = 15 * 60         # a private room not started by then closes (v0.24, #427; Tom: 15 min)
SELECTOR_KEEP_S = 30 * 60       # a locked selector room stays in --selector-rooms this long (v0.26, #469)
SELECTOR_LEAGUE = 0             # the league key of every selector room: no league split (v0.26)
RECONNECT_S = 10.0              # an aborted connection still sending Data within this is restored (v0.24)
STATUS_S = 10.0                 # --status-file is written this often (v0.28, #374, #542)
CUSTOM_KEEP_S = 30 * 60         # a started or closed custom room stays in --custom-rooms-live this long (v0.43)
CUSTOM_KIND = 3                 # the kind of a custom room (the 48 logged 2026-11-06 asked for kind 3)
REPLAY_KINDS = (12, 14, 15, 35, 54, 57)  # race messages a replay keeps (v0.33, #691)
REPLAY_LAUNCH = 61              # pseudo record: the room's launch time (61's body: u8 1, u64 ms)
REPLAY_IDLE_S = 120.0           # a race file with no new record this long is closed (v0.33)
REPLAY_MAX_S = 30 * 60          # and any race file after this long
CLUB_REPLAY_MAX_S = 4 * 3600    # v0.52 (#1269): a club round's race file after this long
RUN_KINDS = ("practice", "qualy")      # v0.62 (#1524): session phases raced as runs
MSG_PENALTY = 57                # v0.62: GAME_PLAYER_PENALISED (on/off byte, u32), relayed since v0.12
SESSION_BUILD_RE = re.compile(r"PRR b([0-9]{2,})-")     # v0.62: an Android build label's number
CLUB_KEEP_MAX_S = 6 * 3600      # v0.52: a club room stays in --custom-rooms-live at most this long after its start
REPLAY_DAYS = 14                # --replay-days: day folders kept (Tom, 2026-11-12)
REPLAY_ROUND_DAYS = 90          # v0.60 (#1565): --replay-round-days: a club round's file kept (Tom, 2026-12-09)
REPLAY_MAX_MB = 4096            # --replay-max-mb: the folder's cap, oldest files go first (v0.61: was 1024)
REPLAY_PRUNE_S = 3600.0         # retention runs at start-up and this often
REPLAY_FLUSH_S = 1.0            # open race files are flushed this often

# Master server messages: first payload byte (parser 0xbb25bc, writer 0xbb14c8).
MSG_HELLO, MSG_GAME_SERVERS = 25, 26
# Game server messages (parser 0xbb2d98, lobby/race parser 0xbafca0).
MSG_CAR, MSG_LOBBY_SETTINGS, MSG_START_RACE, MSG_FINISHED_INTRO = 4, 6, 8, 10
MSG_SET_COUNTDOWN = 61          # 3d, u8 set, u64 launch time (handler 0xbb04b4)
MSG_PLAYER_NAME, MSG_MEMBER_ID, MSG_JOIN_PUBLIC, MSG_POINTS, MSG_PLAYER_COUNT = 19, 29, 36, 58, 59
MSG_FORWARD = 55                # FORWARDING_PACKET_FROM_PLAYER: 37, address, message (0xbb31ac)
# Private rooms (v0.24, #427): 48 u8 kind, u32, u32 size (writer 0xbb219c);
# 49 i32 room id, u8 ok, u32 pass key (dispatcher case 0xbb2f54); 39 u32 room
# id, u32 pass key (writer 0xbb205c); 47 no payload (listeners vfunc 0x20).
MSG_JOIN_RESTRICTED, MSG_ROOM_UNAVAILABLE, MSG_REQUEST_INVITE, MSG_INVITE_ROOM = 39, 47, 48, 49
# Messages relayed to the other phones of the room once the roster is out,
# with the size the phones sent them in the two-phone tests (2026-10-21/22,
# analysis/online-multiplayer.md "Test of v0.6" to "Race end"): 7 ready,
# 9 level loaded, 10 intro done, 12 position (unreliable), 14 finished,
# 15 left, 35 disconnected, 54 lap count, 57 penalty (v0.12: `39`, u8 on
# or off, u32 ms seen 500, 2000, 5000; meaning inferred). Anything else
# (server messages such as 6, 8, 30, 61) is dropped (v0.7-v0.10 relayed
# all but a few). Every other type the phones sent in the tests (logs-mp of
# 2026-10-21/22) is one the server reads itself (SERVER_READS).
RELAYED = {7: 2, 9: 5, 10: 9, 12: 32, 14: 13, 15: 5, 35: 7, 54: 7, 57: 6}
MSG_LAP_COUNT = 54              # i16 laps, u32 best lap ms (0x1017078; v0.31, #638 S1)
MSG_FINISHED, MSG_LEFT = 14, 15  # 14: u32 slot, u32 race time ms, u32 best lap ms (0xbac2a0); 15: u32 slot
NO_TIME = 0xFFFFFFFF            # a 14's "no time" (-1), as a phone sends when it leaves (v0.30, #359)
MSG_POSITION = 12               # GAME_POS_UPDATE, unreliable, about every 215 ms per phone
POS_GAP_SLOW_MS = 400           # v0.66 (#1638): a gap of about two positions
POS_GAP_LONG_MS = 1000          # v0.66: the lib's "no position for over 1000 ms" (lagging, 0x12ece04)
POS_SEQ_MAX = 20000             # v0.66: sequence numbers kept per phone and race (about 90 min at 4.6/s)
RCVBUF_BYTES = 4 * 1024 * 1024  # v0.70 (#1638): receive buffer asked for (--rcvbuf)
LAT_MAX = 100000                # v0.69: relay delays kept per room and race (the max always counts)
# v0.69: the kernel's arrival time of a datagram (Linux; Python has no name for it)
SO_TIMESTAMPNS = getattr(socket, "SO_TIMESTAMPNS", 35 if sys.platform.startswith("linux") else None)
# Messages the server reads itself: not relayed, not reported as dropped.
SERVER_READS = {MSG_PLAYER_NAME, MSG_MEMBER_ID, MSG_CAR, MSG_JOIN_PUBLIC, MSG_POINTS, MSG_PLAYER_COUNT,
                MSG_HELLO, MSG_FORWARD, MSG_JOIN_RESTRICTED, MSG_REQUEST_INVITE}
# v0.55: control messages counted per connection and type (--control-rate)
CONTROL_KINDS_GAME = {MSG_CAR, MSG_PLAYER_NAME, MSG_MEMBER_ID, MSG_JOIN_PUBLIC, MSG_JOIN_RESTRICTED,
                      MSG_REQUEST_INVITE, MSG_PLAYER_COUNT}
CONTROL_KINDS_MASTER = {MSG_HELLO}
RELAY_RATE = 30                 # relayed messages per second per phone (positions are ~4.5)
GRID_TIMEOUT_S = 30.0           # v0.37 (#891): a phone without a 10 this long after the room's first is dropped
ABORT_DISCONNECT = 1            # the Abort reason the lib uses for its own disconnect
IDLE_S = 30.0                   # a phone silent this long is forgotten (keep-alives come every ~1 s)
MAX_CONNS = 256                 # connections per port at most (v0.15, #143 8.4; v0.55: was 64)
DATAGRAM_LOG = ["summary"]      # v0.55: --datagram-log all | summary
CONTROL_RATE = 20               # v0.55: --control-rate, control messages of one type per connection per window
CONTROL_WINDOW_S = 10.0         # v0.55
CONTROL_SUMMARY_S = 60.0        # v0.55: the "control:" line, at most this often
RANGE_ADMIT_MAX = 8             # v0.55: --range-admit-max, distinct IPs one range may let in per RANGE_ADMIT_S
RANGE_ADMIT_S = 15 * 60         # v0.55: CC's admit window
ROOM_MAX = 43                   # slots the game's lobby reader takes at most (2..43, see lobby_record)
# v0.56 (#1112 option B): the roster record (lobby_record, msg byte on) at
# most: the phone reads 512 bytes of a datagram (recvfrom 0x200 at
# 0x12e1fb8) and the record starts 10 bytes in (analysis/mp-player-limit.md 8).
ROSTER_MAX = 502
ROSTER_HEAD = 11                # msg, flags, me, players, slots
ROSTER_SLOT = 22                # per slot besides the name: 1 + name length byte + 1 + address 6 + state 1
                                # + car 4 + unique id 4 + grid position 4 (the car always counted)
ROSTER_CLASS = 4                # bit 11's class number, per slot
# v0.42 (#1112): grid seats per track id (GRID_SEATS): imported from
# rr3_custom_rooms.py since v0.58 (#1532), so CC and the rooms file check
# custom room sizes against the same table.
MAX_PER_IP = 4                  # connections per source IP at most (phones behind one router share it)
IGNORED_SUMMARY_S = 10.0        # how often serve() sums up ignored datagrams
UNRELIABLE_FLAGS = 0x03         # flags of the phone's GAME_POS_UPDATE packets (bit 2 clear)
# The lib's own names for them (table 0x1e52c78), for the log.
MSG_NAMES = {3: "LOBBY_TRACK_CHANGED", 4: "LOBBY_CAR_CHANGED", 5: "LOBBY_NUM_LAPS_CHANGED",
             6: "LOBBY_SETTINGS", 7: "LOBBY_PLAYER_READY", 8: "LOBBY_START_RACE",
             9: "FINISHED_LEVEL_LOADING", 10: "FINISHED_INTRO", 12: "GAME_POS_UPDATE",
             14: "GAME_PLAYER_FINISHED_RACE", 15: "GAME_PLAYER_LEFT", 18: "SERVER_FULL",
             19: "SET_PLAYER_NAME", 21: "ROOM_FULL", 22: "ROOM_JOINED", 23: "ROOM_FOUND",
             25: "REQUEST_SERVER_LIST", 26: "GAME_SERVER_LIST", 27: "SERVER_VERSION_MISMATCH",
             29: "SET_CLOUDCELL_MEMBER_ID", 30: "MATCH_REWARDS", 31: "GAME_PLAYER_PASSED_CHECKPOINT",
             32: "SERVER_MESSAGE", 33: "LOBBY_SET_MIN_TELEPORT_DISTANCE", 35: "GAME_PLAYER_DISCONNECTED",
             36: "JOIN_PUBLIC_ROOM", 38: "TOURNAMENT_PROGRESSED", 39: "JOIN_RESTRICTED_ROOM",
             40: "JOIN_ERROR", 41: "INVITE_TO_GAME", 43: "SCHEDULE_REQUEST", 44: "EVENT_SCHEDULE",
             45: "GAME_TIME_PENALTY", 46: "JOIN_SPECIFIC_ROOM", 47: "ROOM_UNAVAILABLE",
             48: "REQUEST_INVITE_ROOM", 49: "INVITE_ROOM", 51: "SERVER_QUERY_ROOM_NAME",
             52: "TOURNAMENT_JOINEDMATCH", 53: "TOURNAMENT_TOOLATE", 54: "CURRENT_LAP_COUNT",
             55: "FORWARDING_PACKET_FROM_PLAYER", 56: "GAME_PLAYER_DISQUALIFIED",
             57: "GAME_PLAYER_PENALISED", 58: "SET_CLOUDCELL_POINTS", 59: "REQUEST_ROOM_PLAYER_COUNT",
             60: "IDENTIFY_USER", 61: "SET_COUNTDOWN", 62: "GRID_POSITION", 64: "LAUNCH_GAME_AT_TIME",
             65: "CANCEL_SCHEDULED_LAUNCH", 66: "ALL_PLAYERS_IN_INTRO"}
# LOBBY_SETTINGS record (reader 0xbacd80): flag bits we send, slot states.
LOBBY_NAME, LOBBY_CAR, LOBBY_UID, LOBBY_GRID = 1 << 4, 1 << 5, 1 << 9, 1 << 22
LOBBY_CLASS = 1 << 11                   # v0.35 (#327): class number per slot (slot+0x2e4, #795)
UID_NO_MEMBER = 0x80000000      # + slot + 1: unique id of a phone without a member id
STATE_IN_LOBBY = 1              # 0 empty, 1 In Lobby, 2 Loading, 3 In Race, 4 Race Finished
SLOT_PORT = 60001               # port of the made-up slot addresses 10.0.0.N


def string(text):
    """fmRUDP string: i8 length (1-127) + bytes (0x1463944 / 0x1463714)."""
    b = text.encode()
    if not 0 < len(b) < 128:
        raise ValueError(f"string of {len(b)} bytes")
    return bytes([len(b)]) + b


def read_string(b, i):
    n = b[i]
    return b[i + 1:i + 1 + n].decode("latin-1"), i + 1 + n


def clean_name(text):
    """A name a phone sent (message 19), or None unless it is 1-24
    printable ASCII characters; it goes to every phone in the room."""
    text = (text or "").strip()
    return text if 0 < len(text) <= 24 and all(" " <= ch <= "~" for ch in text) else None


def load_cars(path):
    """The game's car ids from tables/car-index.csv (column car_id), as a
    frozenset (v0.22; as rr3_cc_server.load_cars). Raises OSError or
    ValueError."""
    with open(path, newline="") as f:
        try:
            cars = frozenset(int(r["car_id"]) for r in csv.DictReader(f))
        except KeyError as e:
            raise ValueError(f"no {e} column")
    if not cars:
        raise ValueError("no cars")
    return cars


def game_servers(host, port):
    """Message 26: one game server (more (string, u16) pairs are allowed)."""
    return bytes([MSG_GAME_SERVERS]) + string(host) + struct.pack("<H", port)


def address(ip, port):
    """fmRUDP address (reader 0x14635f0): u32 IPv4 and u16 port, both
    little-endian of the host-order value."""
    return struct.pack("<IH", struct.unpack(">I", socket.inet_aton(ip))[0], port)


def set_countdown(launch_ms):
    """Message 61 from the server: u8 1 (set), u64 launch time in the
    phones' synchronized clock (our ClockSyncAck time, Unix ms)."""
    return struct.pack("<BBQ", MSG_SET_COUNTDOWN, 1, launch_ms)


def clear_countdown():
    """v0.50 (#1109): message 61 with set 0 and a zero u64. The phone
    clears its launch timer (mp+0x83e0; 0xbb0650 → 0x12e92c0). A link join
    arms that timer for 30 s at CONFIRM (0xf76f1c), and when it runs out
    the phone leaves with "You have been disconnected from this online
    match" (0xff2b74), so a phone waiting alone in a room dropped after
    30 s. MP's own 61 (set 1) arms it again when the race starts."""
    return struct.pack("<BBQ", MSG_SET_COUNTDOWN, 0, 0)


def player_count(kind, event, count):
    """Message 59 from the server: u8 kind, i32 event, i32 count."""
    return struct.pack("<BBii", MSG_PLAYER_COUNT, kind, event, count)


OMP_EVENT_PARTS = range(4)       # v0.45 (#1198): [mp+0x120], the lib's league 1..3, 0 after a selector race


def omp_event(event):
    """True for an event OMP races send (v0.32, #689): ([omp+0x4c8] % 10)
    * 1000 + env * 100 + part, i.e. 0 <= event < 10000 and event % 100 in
    OMP_EVENT_PARTS (seen: 1001, 5000, 5001, 6000, 6001, 8003). v0.45
    (#1198): part is [mp+0x120], the phone's league in the lib's numbering
    (StartMatch field 4, omp-league@v1+), so 0..3 (v0.32-v0.44: 0 or 1).
    Every other public event (the Race Selector's, a leftover) is detached
    from OMP."""
    return 0 <= event < 10000 and event % 100 in OMP_EVENT_PARTS


def omp_base(event):
    """v0.45 (#1198): an OMP event without its league part (the race slot
    and env): joins of one base share an open room."""
    return event - event % 100


def selector_choice(event):
    """(track, laps) of a Race Selector P2P join from rr3_selector_p2p.py
    v2 (event = -1000 - 4096 * track - 16 * laps, env 0); None for any
    other event (OMP's, a develified selector's leftover). A v1 event
    (-1000 - 1024 * track, never in a build) can decode as laps 64 for some
    tracks."""
    if event >= -1000:
        return None
    track, rest = divmod(-1000 - event, 4096)
    laps, low = divmod(rest, 16)
    if low or not 1 <= laps <= 99:              # 99: the most rr3_race_laps.py allows
        return None
    return track, laps


def lobby_record(msg, players, me, classes=None):
    """Message 6 (LOBBY_SETTINGS) or 8 (LOBBY_START_RACE): the roster, as
    the OMP phone reads it (0xbad530, lobby role 6). players = [(name, car
    or None, unique id)] in slot order, me = this phone's slot. Flags:
    names, cars when every player has one, the unique ids (bit 9, the
    slot's +0x290: the match creation refuses two slots with the same id)
    and the grid positions (bit 22, the slot's +0xac: the race puts each
    car on the grid place it names; without them both cars stayed at the
    same point off the track, 2026-10-21); grid position = slot + 1
    (v0.10: 1 = pole; 0 is no place, the v0.9 pole car was in the air).
    No launch time, track or laps (left to the game).
    v0.35 (#327): classes = one class number per player (0 = none), sent
    as bit 11 between the unique id and the grid position; None = no bit 11."""
    flags = LOBBY_NAME | LOBBY_UID | LOBBY_GRID | (LOBBY_CAR if all(car is not None for _, car, _ in players) else 0)
    if classes is not None:
        flags |= LOBBY_CLASS
    slots = max(2, len(players))                   # the game clamps to 2..43 (ROOM_MAX)
    out = struct.pack("<BIIbb", msg, flags, me, len(players), slots)
    for i in range(slots):
        if i >= len(players):
            out += b"\x00"                         # unused slot
            continue
        name, car, uid = players[i]
        out += b"\x01" + string(name[:24]) + b"\x01" + address(f"10.0.0.{i + 1}", SLOT_PORT)
        out += bytes([STATE_IN_LOBBY])
        if flags & LOBBY_CAR:                       # bits in the reader's order: 5 ... 9
            out += struct.pack("<I", car)
        out += struct.pack("<I", uid)                    # bit 9 unique id
        if classes is not None:                         # v0.35 (#327): bit 11 class number
            out += struct.pack("<I", classes[i])
        out += struct.pack("<I", i + 1)                  # bit 22 grid position (1 = pole)
    return out


def roster_bytes(names, classes=False):
    """v0.56 (#1112): the size of lobby_record() for a room whose players
    have these names (as player() gives them), counting the car of every
    slot (cars come after the join) and, with classes, bit 11's class
    number. Unused slots (fewer than 2 players) take 1 byte."""
    size = ROSTER_HEAD + max(0, 2 - len(names))
    for name in names:
        size += ROSTER_SLOT + len(name[:24].encode()) + (ROSTER_CLASS if classes else 0)
    return size


def fit_roster(msg, players, classes=None):
    """v0.56 (#1112): players (as lobby_record takes them) with the longest
    names shortened one character at a time (each kept at 1 or more) until
    the record is ROSTER_MAX bytes or less; (players, names cut)."""
    players = [(name[:24], car, uid) for name, car, uid in players]
    cut = 0
    while len(lobby_record(msg, players, 0, classes)) > ROSTER_MAX:
        i = max(range(len(players)), key=lambda k: len(players[k][0]))
        name, car, uid = players[i]
        if len(name) <= 1:
            break
        players[i] = (name[:-1], car, uid)
        cut += 1
    return players, cut


def describe_message(pay):
    """A master server message payload as text (empty when unknown)."""
    if not pay:
        return ""
    t = pay[0]
    try:
        if t == MSG_HELLO:
            proto, zero, build = struct.unpack_from("<III", pay, 1)
            text, i = read_string(pay, 13)
            rest = struct.unpack_from(f"<{(len(pay) - i) // 4}I", pay, i)
            return f"msg 25 hello: protocol {proto}, {zero}, build {build}, {text!r}, then {list(rest)}"
        if t == MSG_GAME_SERVERS:
            out, i = [], 1
            while i < len(pay):
                h, i = read_string(pay, i)
                out.append(f"{h}:{struct.unpack_from('<H', pay, i)[0]}")
                i += 2
            return "msg 26 game servers: " + ", ".join(out)
        name = f"msg {t} {MSG_NAMES[t]}" if t in MSG_NAMES else f"msg {t}"
        if t == MSG_FORWARD:
            ip = socket.inet_ntoa(struct.pack(">I", struct.unpack_from("<I", pay, 1)[0]))
            port = struct.unpack_from("<H", pay, 5)[0]
            return f"{name} from {ip}:{port}: [{describe_message(pay[7:])}]"
        if t == MSG_SET_COUNTDOWN:
            return f"{name} set {pay[1]}, launch at {struct.unpack_from('<Q', pay, 2)[0]} ms"
        if t == MSG_PLAYER_NAME:
            return f"{name} {read_string(pay, 1)[0]!r}"
        if t == MSG_MEMBER_ID:
            return f"{name} {struct.unpack_from('<I', pay, 1)[0]}"
        if t == MSG_CAR:
            return f"{name} car {struct.unpack_from('<h', pay, 1)[0]} paint {struct.unpack_from('<h', pay, 3)[0]}"
        if t == MSG_JOIN_PUBLIC:
            return f"{name} kind {pay[1]}, {struct.unpack_from('<h', pay, 2)[0]}, event {struct.unpack_from('<i', pay, 4)[0]}"
        if t == MSG_PLAYER_COUNT:
            ev = struct.unpack_from("<i", pay, 2)[0]
            cnt = f", count {struct.unpack_from('<i', pay, 6)[0]}" if len(pay) >= 10 else ""
            return f"{name} kind {pay[1]}, event {ev}{cnt}"
        if t in (MSG_LOBBY_SETTINGS, MSG_START_RACE):
            flags, me, n, slots = struct.unpack_from("<IIbb", pay, 1)
            names, i = [], 11
            for _ in range(slots):
                if not pay[i]:
                    i += 1
                    continue
                nm, i = read_string(pay, i + 1) if flags & LOBBY_NAME else ("", i + 1)
                names.append(nm)
                i += 1 + 6 + 1 + (4 if flags & LOBBY_CAR else 0) + (4 if flags & LOBBY_UID else 0) \
                    + (4 if flags & LOBBY_GRID else 0)
            return f"{name}: flags {flags:#x}, you are slot {me}, {n} players {names}, {slots} slots"
        return name
    except (struct.error, IndexError, UnicodeDecodeError):
        pass
    return f"msg {t}"


def build_tag_from_hello(pay):
    """Return the exact PRR build label in master message 25, else None."""
    if not pay or pay[0] != MSG_HELLO or len(pay) < 14:
        return None
    try:
        text, _ = read_string(pay, 13)
    except (IndexError, UnicodeError):
        return None
    labels = BUILD_TAG_TEXT_RE.findall(text)
    return labels[0] if len(labels) == 1 else None


def ip_key(addr):
    """The build gate's key for a phone: its IP (the master and game ports
    see different source ports; phones behind one router share it)."""
    return policy_ip_key(addr[0])


RANGE_V4, RANGE_V6 = 24, 64     # v0.29 (#614): admit by this range as well as by exact IP


def range_key(addr):
    """v0.29 (#614): the phone's address range, "net:" + its IPv4 /24 or
    IPv6 /64 (an IPv4-mapped IPv6 address counts as IPv4); None for a
    string that is not an address."""
    try:
        a = ipaddress.ip_address(str(addr[0]).strip())
    except ValueError:
        return None
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return "net:" + str(ipaddress.ip_network(f"{a}/{RANGE_V4 if a.version == 4 else RANGE_V6}", strict=False))


class RangeAdmitFile(AdmitFile):
    """CC's admit file, read only, with a lookup by range (v0.29, #614)."""

    def get_range(self, rkey):
        """The label of any address CC admitted within ttl_s whose
        range_key is rkey, else None."""
        if rkey is None:
            return None
        now = self.clock()
        with self._lock:
            self._load()
            items = list(self._keys.items())
        for k, (label, t) in items:
            if now - t <= self.ttl_s and k.startswith("ip:") and range_key((k[3:],)) == rkey:
                return label
        return None


def stamp():
    """The time for a [----] line (v0.29). v0.71 (#1638): with the date,
    "YYYY-MM-DD HH:MM:SS.mmm", since mp.log runs over many days (datagram
    lines keep the time only)."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:23]


def decode(data):
    """A datagram as a dict: type, name and the fields we know."""
    if not data:
        return {"type": None, "name": "empty"}
    t = data[0]
    p = {"type": t, "name": NAMES[t] if t < len(NAMES) else f"type {t}"}
    try:
        if t == INIT and len(data) >= 9:
            p["version"], p["id"] = struct.unpack_from("<II", data, 1)
        elif t == INIT_ACK and len(data) >= 5:
            p["id"], = struct.unpack_from("<I", data, 1)
        elif t == ABORT and len(data) >= 9:
            p["reason"], p["id"] = struct.unpack_from("<II", data, 1)
        elif t == DATA and len(data) >= 10:
            p["id"], p["flags"], p["seq"] = struct.unpack_from("<IBI", data, 1)
            p["payload"] = data[10:]
        elif t in (DATA_ACK, PING) and len(data) >= 9:
            p["a"], p["b"] = struct.unpack_from("<II", data, 1)
        elif t == PING_ACK and len(data) >= 17:
            p["a"], p["b"], p["c"], p["d"] = struct.unpack_from("<IIII", data, 1)
        elif t == CLOCK_SYNC_ACK and len(data) >= 9:
            p["time"], = struct.unpack_from("<Q", data, 1)
    except struct.error:
        pass
    return p


def describe(p):
    """Fields of a decoded packet as text."""
    if p["type"] == INIT and "id" in p:
        return f"version {p['version']} id {p['id']:#010x}"
    if p["type"] in (INIT_ACK,) and "id" in p:
        return f"id {p['id']:#010x}"
    if p["type"] == ABORT and "id" in p:
        return f"reason {p['reason']} id {p['id']:#010x}"
    if p["type"] == DATA and "seq" in p:
        pay = p["payload"]
        msg = describe_message(pay)
        return (f"id {p['id']:#010x} flags {p['flags']:#04x}{' reliable' if p['flags'] & RELIABLE else ''} "
                f"seq {p['seq']} payload {len(pay)} bytes: {pay[:32].hex(' ')}{' ...' if len(pay) > 32 else ''}"
                + (f" [{msg}]" if msg else ""))
    if p["type"] == DATA_ACK and "a" in p:
        return f"id {p['a']:#010x} seq {p['b']}"
    if p["type"] == PING and "a" in p:
        return f"{p['a']} {p['b']}"
    if p["type"] == PING_ACK and "a" in p:
        return f"{p['a']} {p['b']} {p['c']} {p['d']}"
    if p["type"] == CLOCK_SYNC_ACK and "time" in p:
        return f"server time {p['time']} ms"
    return ""


def receive_buffer(s, want):
    """v0.70 (#1638): ask for a receive buffer of want bytes (0: leave the
    system's); a line saying what the system gave, and how to allow more
    when it gave less (Linux reports twice what it reserves for data and
    caps the request at net.core.rmem_max)."""
    port = s.getsockname()[1]
    if want > 0:
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, want)
        except OSError as e:
            return f"[----] receive buffer :{port}: asking for {want} bytes failed ({e}); the system's is used"
    got = s.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    if want <= 0:
        return f"[----] receive buffer :{port}: {got} bytes (the system's, --rcvbuf 0)"
    if got >= want:
        return f"[----] receive buffer :{port}: {got} bytes (asked for {want})"
    hint = (f"; allow it with: sudo sysctl -w net.core.rmem_max={want}"
            if sys.platform.startswith("linux") else "")
    return f"[----] receive buffer :{port}: {got} bytes, less than the {want} asked for (the system caps it){hint}"


def local_address(peer):
    """This PC's address on the route to peer (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(peer)
        return s.getsockname()[0]
    finally:
        s.close()


try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from rr3_cc_server import private_player_key
except ImportError:                                 # without it, --names keys must be player keys
    private_player_key = None


LINK_FIRST_MEMBER = 1000                # rr3_cc_server.py FIRST_MEMBER: lower ids are never linked


class MemberLinks:
    """Link groups (v0.40, #1099, #979), read from rr3_cc_server.py's
    --member-links file (never written here): {"groups": [[1001, 1025],
    ...], ...}. Read as CC's MemberLinks does: sorted ids >= 1000, a group
    with fewer than 2 ids or an id already in an earlier group is skipped.
    Read again when its mtime changes; a missing or bad file = no groups."""

    def __init__(self, path=None):
        self.path, self.mtime, self.of = path, None, {}

    def load(self):
        if not self.path:
            return
        try:
            mtime = os.path.getmtime(self.path)
            if mtime == self.mtime:
                return
            self.mtime, self.of = mtime, {}
            data = json.load(open(self.path))
            for g in data.get("groups", []) if isinstance(data, dict) else []:
                if not isinstance(g, list):
                    continue
                g = sorted({m for m in g if isinstance(m, int) and not isinstance(m, bool)
                            and m >= LINK_FIRST_MEMBER})
                if len(g) >= 2 and not any(m in self.of for m in g):
                    for m in g:
                        self.of[m] = g
        except (OSError, ValueError):
            self.mtime, self.of = None, {}

    def group(self, member):
        """The member's group, lowest id first; [member] when not linked."""
        self.load()
        return list(self.of.get(member, [member]))

    def primary(self, member):
        """The member that holds the group's name and league (the lowest id)."""
        self.load()
        return self.of.get(member, [member])[0]


class Names:
    """Leaderboard names by member id, read from rr3_cc_server.py's files
    (never written): --members {"next": .., "members": {"<player key>": id}},
    --names {"<Android id, Synergy id or player key>": "<name>"},
    --usernames {"<player key>": "<name>"}. Same order as the leaderboard
    (Times.display_name in rr3_cc_server.py); files are read again when
    they change. v0.40 (#1099): a linked member gets its group primary's
    name (links: MemberLinks or None)."""

    def __init__(self, members=None, usernames=None, names=None, server_key=None, links=None):
        self.paths = {"members": members, "usernames": usernames, "names": names}
        self.server_key_path = server_key
        self.links = links
        self.cache = {}

    def load(self, what):
        path = self.paths[what]
        if not path:
            return {}
        try:
            mtime = os.path.getmtime(path)
            if self.cache.get(what, (None,))[0] != mtime:
                self.cache[what] = (mtime, json.load(open(path)))
            return self.cache[what][1]
        except (OSError, ValueError):
            return {}

    def names_key(self, k):
        """A --names key as a player key (as Times.names_key does)."""
        kind = "a" if re.fullmatch(r"[0-9a-f]{16}", k) else "s" if re.fullmatch(r"[0-9]{8,20}", k) else None
        if kind and private_player_key and self.server_key_path:
            try:
                key = open(self.server_key_path, "rb").read()
            except OSError:
                return k
            return private_player_key(key, kind, k)
        return k

    def name(self, member_id):
        """The leaderboard name of member_id, or None if it is not a member."""
        if self.links is not None and member_id is not None:
            member_id = self.links.primary(member_id)               # v0.40 (#1099)
        key = {i: k for k, i in self.load("members").get("members", {}).items()}.get(member_id)
        if key is None:
            return None
        fallback = "Racer " + key[-4:]
        for k, v in self.load("names").items():
            if self.names_key(k) == key:
                return clean_name(str(v)[:24]) or clean_name(fallback)      # v0.22
        return clean_name(self.load("usernames").get(key)) or clean_name(fallback)


class Leagues:
    """OMP leagues by member id (v0.23, issue #264), read from
    rr3_cc_server.py's --omp-leagues file (never written): {"<member>":
    {"pick", "served", "at"}}; `served` is the league the member's last
    10536 had. Read again when it changes; a missing or bad file = every
    player in league 1. v0.40 (#1099): a linked member's league is its
    group primary's (CC serves and stores the group's league there)."""

    def __init__(self, path=None, links=None):
        self.path, self.mtime, self.data = path, None, {}
        self.links = links

    def league(self, member):
        if not self.path or member is None:
            return 1
        if self.links is not None:
            member = self.links.primary(member)                     # v0.40 (#1099)
        try:
            mtime = os.path.getmtime(self.path)
            if mtime != self.mtime:
                self.mtime, self.data = mtime, {}
                data = json.load(open(self.path))
                if isinstance(data, dict):
                    self.data = data
        except (OSError, ValueError):
            self.mtime, self.data = None, {}
        entry = self.data.get(str(member))
        served = entry.get("served") if isinstance(entry, dict) else None
        return served if served in (1, 2, 3) else 1


class Classes:
    """Car classes of multiclass OMP weeks (v0.35, issue #327), read from
    rr3_cc_server.py's --omp-classes file (never written here):
    {"version": 1, "windows": [{"from", "until", "week", "classes": [names],
    "cars": {"<car>": n}}]}. Read again when it changes; a missing or bad
    file = no classes. v0.46 (#1212): a window may also have "merge":
    [[a, b]], league pairs whose rooms are joined (pairs())."""

    def __init__(self, path=None):
        self.path, self.mtime, self.windows = path, None, []

    def window(self, now=None):
        """The window holding time now (Unix s), or None."""
        if not self.path:
            return None
        try:
            mtime = os.path.getmtime(self.path)
            if mtime != self.mtime:
                self.mtime, self.windows = mtime, []
                data = json.load(open(self.path))
                ws = data.get("windows") if isinstance(data, dict) else None
                self.windows = [w for w in ws or [] if isinstance(w, dict) and isinstance(w.get("cars"), dict)]
        except (OSError, ValueError):
            self.mtime, self.windows = None, []
        now = time.time() if now is None else now
        return next((w for w in self.windows
                     if isinstance(w.get("from"), int) and isinstance(w.get("until"), int)
                     and w["from"] <= now < w["until"]), None)

    def pairs(self, now=None):
        """v0.46 (#1212): the league pairs whose rooms may be joined now:
        the window's "merge", [[a, b], ...] with two different leagues 1-3
        each; [] without a window or the key. A league counts once (its
        first pair)."""
        w = self.window(now)
        out, used = [], set()
        for p in (w.get("merge") if w else None) or []:
            if (isinstance(p, list) and len(p) == 2 and all(x in (1, 2, 3) and not isinstance(x, bool) for x in p)
                    and p[0] != p[1] and not used & set(p)):
                out.append((p[0], p[1]))
                used |= set(p)
        return out

    def of(self, cars, now=None):
        """(class numbers for cars, class names) when one of the cars has a
        class now; else (None, None). A car with no class (or None) is 0."""
        w = self.window(now)
        if w is None:
            return None, None
        nums = []
        for car in cars:
            n = w["cars"].get(str(car)) if car is not None else None
            nums.append(n if isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 1 << 32 else 0)
        if not any(nums):
            return None, None
        return nums, list(w.get("classes") or [])


class Invites:
    """Who may join a private room (v0.24, issue #427), read from
    rr3_cc_server.py's invites file (phase 2; never written here):
    {"<room id>": {"members": [member ids], ...}}. Read again when it
    changes. members(room id) is None when the file or the room's entry is
    missing (then the pass key alone admits). v0.40 (#1099): a listed
    member admits every phone of its link group."""

    def __init__(self, path=None, links=None):
        self.path, self.mtime, self.data = path, None, {}
        self.links = links

    def cancelled(self, room_id):
        """v0.38 (#1072): True when the host cancelled the room on the site
        (the room's entry has "cancelled": true)."""
        if not self.path:
            return False
        self.load()
        entry = self.data.get(str(room_id))
        return isinstance(entry, dict) and entry.get("cancelled") is True

    def load(self):
        """Read the file again when it changed."""
        try:
            mtime = os.path.getmtime(self.path)
            if mtime != self.mtime:
                self.mtime, self.data = mtime, {}
                data = json.load(open(self.path))
                if isinstance(data, dict):
                    self.data = data
        except (OSError, ValueError):
            self.mtime, self.data = None, {}

    def cars(self, room_id):
        """v0.39 (#961): the room's allowed car ids ("cars", rr3_cc_server.py
        v6.52), or None (no file, no entry, no list: any car)."""
        if not self.path:
            return None
        self.load()
        entry = self.data.get(str(room_id))
        cars = entry.get("cars") if isinstance(entry, dict) else None
        if not isinstance(cars, list):
            return None
        return {c for c in cars if isinstance(c, int)}

    def members(self, room_id):
        if not self.path:
            return None
        self.load()
        entry = self.data.get(str(room_id))
        members = entry.get("members") if isinstance(entry, dict) else None
        if not isinstance(members, list):
            return None
        members = {m for m in members if isinstance(m, int)}
        if self.links is not None:                                  # v0.40 (#1099)
            members = {g for m in members for g in self.links.group(m)}
        return members


class CustomCars:
    """v0.43 (#1109): the car ids each custom room entry may race, read
    from rr3_cc_server.py's --custom-rooms-cars file (never written here):
    {"<entry id>": [car ids]}. Read again when it changes. cars(entry) is
    None (any car) without the file or the entry's list."""

    def __init__(self, path=None):
        self.path, self.mtime, self.data = path, None, {}

    def cars(self, entry_id):
        if not self.path:
            return None
        try:
            mtime = os.path.getmtime(self.path)
            if mtime != self.mtime:
                self.mtime, self.data = mtime, {}
                data = json.load(open(self.path))
                if isinstance(data, dict):
                    self.data = data
        except (OSError, ValueError):
            self.mtime, self.data = None, {}
        cars = self.data.get(entry_id)
        if not isinstance(cars, list):
            return None
        return {c for c in cars if isinstance(c, int)}


class LeagueCars:
    """v0.51 (#1271): the car ids each league's public OMP rooms may race,
    read from rr3_cc_server.py v6.88's --omp-league-cars file (never
    written here): {"1": [car ids], "2": [...], "3": [...]} (our
    numbering, 1 = C). Read again when it changes. cars(league) is None
    (any car) without the file or the league's list."""

    def __init__(self, path=None):
        self.path, self.mtime, self.data = path, None, {}

    def load(self):
        if not self.path:
            self.data = {}
            return
        try:
            mtime = os.path.getmtime(self.path)
            if mtime != self.mtime:
                self.mtime, self.data = mtime, {}
                data = json.load(open(self.path))
                if isinstance(data, dict):
                    self.data = data
        except (OSError, ValueError):
            self.mtime, self.data = None, {}

    def cars(self, league):
        self.load()
        cars = self.data.get(str(league))
        if not isinstance(cars, list):
            return None
        return {c for c in cars if isinstance(c, int) and not isinstance(c, bool)}

    def leagues_of(self, car):
        """The leagues whose list has this car (sorted), for the log."""
        self.load()
        return sorted(int(k) for k, v in self.data.items()
                      if k in ("1", "2", "3") and isinstance(v, list) and car in v)


class Replays:
    """v0.33 (#691): one file per public OMP race (v0.52: and club round;
    v0.59: and private room, "private" in the header; v0.64: and every
    custom room, private too), for a replay on the
    PRR site. FOLDER/YYYY-MM-DD/<race id>.rpl.part while the race runs, gzipped
    to <race id>.rpl.gz when it closes (every phone finished, left or gone;
    no record for REPLAY_IDLE_S; or REPLAY_MAX_S). Layout: one JSON header
    line (race id, event, league, start time, players: slot, member id,
    name, car), then records of <BBI kind, slot, ms since the start> + the
    message body as relayed (without its type byte; sizes in the header).
    No addresses, ports or connection ids. Files of days older than
    --replay-days (v0.60: a club round's, --replay-round-days) and the
    oldest files past --replay-max-mb (club rounds last) are deleted at
    start-up and every REPLAY_PRUNE_S. A write error is printed and ends
    that race's file, never the relay."""

    def __init__(self, folder, days=REPLAY_DAYS, max_mb=REPLAY_MAX_MB, round_days=REPLAY_ROUND_DAYS):
        self.folder, self.days, self.max_bytes = folder, days, int(max_mb * 1024 * 1024)
        self.round_days = round_days
        self.rounds = {}                            # v0.60: path -> True for a club round's file
        self.races = {}                             # id(room) -> race dict
        self.seq = 0
        self.flush_at = self.prune_at = 0.0
        self.finish_parts()                         # files of a race cut short by a restart
        self.prune()
        self.prune_at = time.monotonic() + REPLAY_PRUNE_S

    def start(self, room, players, now=None, unix=None, round_id=None):
        """Open the race file of a room whose race start (8) just went out;
        players: [(name, car, member id or None)] in slot order. v0.52
        (#1269): round_id = a club round's entry id: in the header as
        "round", and the file's cap is CLUB_REPLAY_MAX_S. v0.59 (#1565):
        a private (invite) room's header has "private": true (v0.64: a
        custom room's too, as every custom room is private)."""
        now = time.monotonic() if now is None else now
        unix = time.time() if unix is None else unix
        self.seq += 1
        stamp_ = datetime.datetime.fromtimestamp(unix, datetime.timezone.utc)
        rid = f"{stamp_:%Y%m%d-%H%M%S}-{self.seq}"
        day = os.path.join(self.folder, f"{stamp_:%Y-%m-%d}")
        head = {"format": 1, "mp": VERSION, "id": rid, "event": room.event, "league": room.league,
                "kind": room.kind, "start": int(unix * 1000),
                "players": [{"slot": i, "member": m, "name": n, "car": car}
                            for i, (n, car, m) in enumerate(players)],
                "record": "<BBI kind, slot, ms since start; then the body",
                "sizes": {str(k): RELAYED[k] - 1 for k in REPLAY_KINDS} | {str(REPLAY_LAUNCH): 9}}
        if round_id is not None:
            head["round"] = round_id
        if room.private:                            # v0.59 (#1565 part 3): linked only from its race result
            head["private"] = True
        path = os.path.join(day, rid + ".rpl.part")
        try:
            os.makedirs(day, exist_ok=True)
            f = open(path, "wb")
            f.write(json.dumps(head, separators=(",", ":")).encode() + b"\n")
        except OSError as e:
            print(f"[----] replay {rid}: could not write {path}: {e}", flush=True)
            return None
        self.races[id(room)] = {"id": rid, "room": room, "path": path, "f": f, "t0": now, "last": now,
                                "max_s": CLUB_REPLAY_MAX_S if round_id is not None else REPLAY_MAX_S}
        return rid

    def record(self, room, slot, kind, body, now=None):
        """One record for the room's open race file (nothing if none)."""
        r = self.races.get(id(room))
        if r is None:
            return
        now = time.monotonic() if now is None else now
        ms = max(0, min(int((now - r["t0"]) * 1000), 0xFFFFFFFF))
        try:
            r["f"].write(struct.pack("<BBI", kind, slot & 0xFF, ms) + body)
        except (OSError, ValueError) as e:
            print(f"[----] replay {r['id']}: write failed, file ended: {e}", flush=True)
            self.close(room, "write error")
            return
        r["last"] = now

    def close(self, room, why):
        """Close the room's race file and gzip it."""
        r = self.races.pop(id(room), None)
        if r is None:
            return
        try:
            r["f"].close()
        except OSError:
            pass
        out = self.finish(r["path"])
        print(f"[----] replay {r['id']} closed ({why})" + (f": {out}" if out else ""), flush=True)

    def finish(self, part):
        """part (.rpl.part) -> .rpl.gz; the gz path, or None on an error."""
        out = part[:-len(".part")] + ".gz"
        try:
            with open(part, "rb") as src, gzip.open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)
            os.remove(part)
            return out
        except OSError as e:
            print(f"[----] replay: could not gzip {part}: {e}", flush=True)
            return None

    def finish_parts(self):
        """At start-up: gzip any .rpl.part a stopped server left."""
        for day in self.days_present():
            for name in sorted(os.listdir(os.path.join(self.folder, day))):
                if name.endswith(".rpl.part"):
                    self.finish(os.path.join(self.folder, day, name))

    def days_present(self):
        try:
            return sorted(d for d in os.listdir(self.folder) if re.fullmatch(r"\d{4}-\d\d-\d\d", d)
                          and os.path.isdir(os.path.join(self.folder, d)))
        except OSError:
            return []

    def is_round(self, path):
        """v0.60 (#1565): True for a club round's file (its header line has
        "round", v0.52). Read once per path; an unreadable file counts as
        no round."""
        if path not in self.rounds:
            try:
                with gzip.open(path, "rb") as f:
                    head = json.loads(f.readline(65536))
                self.rounds[path] = bool(head.get("round")) if isinstance(head, dict) else False
            except (OSError, ValueError, EOFError, zlib.error):
                self.rounds[path] = False
        return self.rounds[path]

    def prune(self, unix=None):
        """Delete the .rpl.gz files of day folders older than --replay-days
        (v0.60: a club round's only past --replay-round-days), then the
        oldest .rpl.gz files while the folder is over --replay-max-mb, every
        other file before any club round. Open races are kept."""
        unix = time.time() if unix is None else unix
        today = datetime.datetime.fromtimestamp(unix, datetime.timezone.utc).date()
        cut = (today - datetime.timedelta(days=self.days - 1)).isoformat()
        round_cut = (today - datetime.timedelta(days=max(self.days, self.round_days) - 1)).isoformat()
        removed = 0
        busy = {os.path.dirname(r["path"]) for r in self.races.values()}
        for day in self.days_present():
            path = os.path.join(self.folder, day)
            if day >= cut or path in busy:
                continue
            if day < round_cut:
                removed += sum(1 for n in os.listdir(path) if n.endswith(".rpl.gz"))
                shutil.rmtree(path, ignore_errors=True)
                continue
            for name in os.listdir(path):           # v0.60: only the club rounds stay
                f = os.path.join(path, name)
                if name.endswith(".rpl.gz") and not self.is_round(f):
                    try:
                        os.remove(f)
                        removed += 1
                    except OSError:
                        pass
        files = []
        for day in self.days_present():
            for name in os.listdir(os.path.join(self.folder, day)):
                if name.endswith(".rpl.gz"):
                    f = os.path.join(self.folder, day, name)
                    try:
                        files.append((os.path.getmtime(f), f, os.path.getsize(f)))
                    except OSError:
                        pass
        total = sum(x[2] for x in files)
        if total > self.max_bytes:                  # v0.60: every other file before any club round
            files = [(self.is_round(f), m, f, size) for m, f, size in files]
            for _r, _m, f, size in sorted(files):
                if total <= self.max_bytes:
                    break
                try:
                    os.remove(f)
                    total -= size
                    removed += 1
                except OSError:
                    pass
        for day in self.days_present():
            path = os.path.join(self.folder, day)
            if not os.listdir(path) and path not in busy:
                os.rmdir(path)
        live = {p: r for p, r in self.rounds.items() if os.path.exists(p)}
        self.rounds = live
        if removed:
            print(f"[----] replays: {removed} old file(s) deleted ({self.days} days, club rounds "
                  f"{self.round_days} days, {self.max_bytes // (1024 * 1024)} MB)", flush=True)
        return removed

    def tick(self, done, now=None):
        """Close races that ended (done(room) true), went quiet or ran too
        long; flush open files; prune now and then."""
        now = time.monotonic() if now is None else now
        for r in list(self.races.values()):
            room = r["room"]
            if done(room):
                self.close(room, "every player finished, left or disconnected")
            elif now - r["last"] > REPLAY_IDLE_S:
                self.close(room, f"no data for {REPLAY_IDLE_S:g} s")
            elif now - r["t0"] > r.get("max_s", REPLAY_MAX_S):
                self.close(room, f"over {r.get('max_s', REPLAY_MAX_S) // 60} min")
        if now >= self.flush_at:
            self.flush_at = now + REPLAY_FLUSH_S
            for r in list(self.races.values()):
                try:
                    r["f"].flush()
                except OSError as e:
                    print(f"[----] replay {r['id']}: flush failed, file ended: {e}", flush=True)
                    self.close(r["room"], "write error")
        if now >= self.prune_at:
            self.prune_at = now + REPLAY_PRUNE_S
            self.prune()


class Conn:
    """One phone on one port: its Init id, our next Data sequence and our
    unacked Data packets {seq: [datagram, last send time, sends]}; on the
    game port also what it told us (name, member id, car) and its room."""

    def __init__(self, cid):
        self.id, self.seq, self.unacked = cid, 0, {}
        self.useq = 0                               # our unreliable Data sequence (not checked by the phone)
        self.name, self.member, self.car, self.room = None, None, None, None
        self.held = None                            # (kind, event, deadline) of a 36 waiting for 29 (v0.23)
        self.last = time.monotonic()                # last datagram received
        self.window, self.relayed = 0, 0            # relay rate: current second, messages in it
        self.ctl = {}                               # v0.55: msg type -> [window start, count]
        self.pieces_seen = False                    # v0.57: a Data packet with piece flags logged


class Room:
    """Phones that joined one public room (kind, event, league), in join
    order."""

    def __init__(self, kind, event, league=1):
        self.kind, self.event, self.league, self.players = kind, event, league, []
        self.lobby, self.start_at, self.started = False, None, False
        self.fill_at = None                         # --fill-time deadline (monotonic), once at --min-players
        self.intro, self.launch = set(), None       # phones done with the intro; launch time sent
        self.gone = set()                           # phones that left after the room locked (v0.14)
        self.flagged = set()                        # (msg, sender) relay notes already printed (v0.22)
        self.done = set()                           # phones that sent a real 14 or a 15 (v0.30, #359)
        self.left = set()                           # phones that sent a 15 (v0.34, #774)
        self.intro_at = None                        # monotonic time of the room's first 10 (v0.37, #891)
        self.noshow = set()                         # phones dropped before the launch (v0.37, #891)
        self.members = None                         # member ids of the roster sent in 8 (v0.37, --laps-file)
        self.merged = None                          # v0.46 (#1212): the league whose room was joined to this one
        self.lap_id = None                          # "<unix s>-<n>", given at the first lap line (v0.31)
        self.trimmed = False                        # v0.56 (#1112): roster() shortened names (logged once)
        # private room (v0.24, #427): made by a 48, joined with 39
        self.private, self.room_id, self.pass_key, self.size = False, None, None, None
        self.waiting_cars = None                   # members a full private room waits on for a car (v0.27)
        self.owner, self.owner_addr, self.created, self.created_unix = None, None, None, None
        # custom room (v0.43, #1109): made from an admin file entry, joined with 39
        self.custom, self.custom_index, self.custom_state, self.custom_at = None, 0, None, None
        self.session_phase = None                   # v0.62 (#1524): practice, qualy, race or None
        self.fill_unix = None                       # v0.62: a waiting run starts at this Unix time
        self.pos, self.pos_done = {}, set()         # v0.66 (#1638): addr -> PosStats; addrs reported
        self.seats = {}                             # v0.68 (#1651): custom room: member -> Unix time of its last seat
        self.lat = RelayDelay()                     # v0.69 (#1638)

    @property
    def detached(self):
        """v0.32 (#689): a public room of a non-OMP event (the Race
        Selector's, or a leftover): kept out of the OMP pool, the status
        file and the laps file. Private (invite) rooms never are."""
        return not self.private and not omp_event(self.event)


def ms_spread(xs, top):
    """v0.69: "p50 A ms, p95 B, max C" of xs (s, any order); top: the
    largest, also when it fell past LAT_MAX."""
    xs = sorted(xs)
    if not xs:
        return "none"

    def at(p):
        return xs[min(len(xs) - 1, max(0, -(-p * len(xs) // 100) - 1))] * 1000
    return f"p50 {at(50):.1f} ms, p95 {at(95):.1f}, max {max(top, xs[-1]) * 1000:.1f}"


class RelayDelay:
    """v0.69 (#1638): one room's relay delays in one race (s): MP's own
    receive -> send, and where the kernel gave the arrival time the wait
    in the socket before MP read the datagram."""

    def __init__(self):
        self.mp, self.sock, self.total = [], [], []
        self.n, self.top_mp, self.top_sock, self.top_total = 0, 0.0, 0.0, 0.0
        self.done = False

    def add(self, mp_s, sock_s=None):
        self.n += 1
        keep = len(self.mp) < LAT_MAX
        if keep:
            self.mp.append(mp_s)
        self.top_mp = max(self.top_mp, mp_s)
        if sock_s is not None:
            if keep:
                self.sock.append(sock_s)
                self.total.append(sock_s + mp_s)
            self.top_sock = max(self.top_sock, sock_s)
            self.top_total = max(self.top_total, sock_s + mp_s)

    def line(self):
        if not self.n:
            return "0 positions timed"
        out = f"{self.n} positions timed, MP receive -> send {ms_spread(self.mp, self.top_mp)}"
        if not self.sock:
            return out + "; socket wait unknown (no kernel arrival time)"
        return (out + f"; waiting in the socket {ms_spread(self.sock, self.top_sock)}; "
                f"arrival -> send {ms_spread(self.total, self.top_total)}")


class PosStats:
    """v0.66 (#1638): one phone's positions (12) in one race, from the
    room's launch time. Arrival times are MP's (monotonic s); seq is the
    phone's unreliable Data sequence."""

    def __init__(self):
        self.n, self.first, self.last = 0, None, None
        self.gap_sum, self.gap_max, self.slow, self.long = 0.0, 0.0, 0, 0
        self.seqs, self.seq_lo, self.seq_hi, self.seq_full = set(), None, None, False
        self.disorder, self.capped = 0, 0

    def add(self, now, seq=None, capped=False):
        if self.last is not None:
            gap = (now - self.last) * 1000
            self.gap_sum += gap
            self.gap_max = max(self.gap_max, gap)
            self.slow += gap > POS_GAP_SLOW_MS
            self.long += gap > POS_GAP_LONG_MS
        else:
            self.first = now
        self.n, self.last = self.n + 1, now
        self.capped += bool(capped)
        if seq is None:
            return
        if self.seq_hi is not None and seq < self.seq_hi:
            self.disorder += 1
        self.seq_lo = seq if self.seq_lo is None else min(self.seq_lo, seq)
        self.seq_hi = seq if self.seq_hi is None else max(self.seq_hi, seq)
        if len(self.seqs) < POS_SEQ_MAX:
            self.seqs.add(seq)
        else:
            self.seq_full = True

    def lost(self):
        """(lost, expected) by sequence, or None when not known."""
        if self.seq_lo is None or self.seq_full:
            return None
        span = self.seq_hi - self.seq_lo + 1
        return span - len(self.seqs), span

    def line(self):
        if not self.n:
            return "0 received"
        dur = self.last - self.first
        out = f"{self.n} received in {dur:.1f} s"
        if self.n > 1:
            out += (f" ({(self.n - 1) / dur if dur > 0 else 0:.2f}/s), mean gap {self.gap_sum / (self.n - 1):.0f} ms, "
                    f"max {self.gap_max:.0f} ms, gaps >{POS_GAP_SLOW_MS} ms {self.slow}, "
                    f">{POS_GAP_LONG_MS} ms {self.long}")
        lost = self.lost()
        if lost is not None:
            out += f"; lost {lost[0]} of {lost[1]} ({100 * lost[0] / lost[1]:.1f}%)"
        else:
            out += "; lost unknown"
        return out + f", out of order {self.disorder}, over --relay-rate {self.capped}"


class Server:
    """fmRUDP answers for one port. role 'master' answers the hello with
    a game server list; role 'game' runs the rooms."""

    def __init__(self, role="master", record_only=False, game_host=None, game_port=62001,
                 min_players=2, start_delay=5.0, names=None, countdown_ms=5000,
                 relay_rate=RELAY_RATE, idle_s=IDLE_S, id_check=True, max_players=None, fill_s=0.0,
                 max_conns=MAX_CONNS, max_per_ip=MAX_PER_IP, build_policy=None, blocklist=None,
                 cars=None, leagues=None, invites=None, private_path=None, private_ttl=PRIVATE_TTL_S,
                 admit=None, selector_path=None, status_path=None, release=True, laps_path=None,
                 replays=None, drop_left=True, classes=None, grid_timeout=GRID_TIMEOUT_S, links=None,
                 custom_rooms=None, custom_live=None, custom_cars=None, league_cars=None,
                 control_rate=CONTROL_RATE, control_mode="log", range_admit_max=RANGE_ADMIT_MAX,
                 range_admit_mode="log", split_size=0, split_members=None, session_build=0):
        self.role, self.record_only = role, record_only
        self.session_build = session_build          # v0.62 (#1524): --omp-session-build, 0 = none
        self.split_size = split_size                # v0.57 (#1112 option E): --split-size, 0 = off
        self.split_members = split_members          # v0.57: --split-members as a set, None = every phone
        self.control_rate, self.control_mode = control_rate, control_mode     # v0.55
        self.ctl_over, self.ctl_conns, self.ctl_total = {}, set(), 0          # v0.55: this period's, since start
        self.ctl_line_at = time.monotonic() + CONTROL_SUMMARY_S
        self.range_admit_max, self.range_admit_mode = range_admit_max, range_admit_mode   # v0.55
        self.range_ips = {}                         # v0.55: range -> {ip: last admit (monotonic)}
        self.range_flagged = set()                  # v0.55: ranges whose cap was logged this window
        self.game_host, self.game_port = game_host, game_port
        self.min_players, self.start_delay = min_players, start_delay
        self.max_players = max(min_players, max_players or min_players)
        self.fill_s = fill_s
        self.countdown_ms = countdown_ms
        self.relay_rate, self.idle_s, self.id_check = relay_rate, idle_s, id_check
        self.max_conns, self.max_per_ip = max_conns, max_per_ip
        self.build_policy = build_policy
        self.blocklist = blocklist                  # rr3_build_policy.Blocklist or None (v0.21, #332)
        self.admit = admit                          # CC's AdmitFile or None (v0.25, #452)
        self.blocked_members = set()                # (addr, member) already printed
        self.dropped = set()                        # (type, size) of dropped relays already printed
        self.names = names or Names()
        self.cars = cars                            # the game's car ids (--cars, v0.22), None = any >= 0
        self.leagues = leagues                      # Leagues or None = everyone league 1 (v0.23, #264)
        self.classes = classes                      # Classes or None (v0.35, #327)
        self.grid_timeout = grid_timeout            # v0.37 (#891): seconds; 0 / None = off
        self.links = links                          # MemberLinks or None (v0.40, #1099)
        if links is not None and blocklist is not None:
            blocklist.group = links.group           # v0.40 (#979 D5): a member rule covers the group
        self.conns = {}
        self.rooms = {}                             # (kind, event, league) -> the room still filling
        self.private = {}                           # room id -> private room not locked yet (v0.24, #427)
        self.invites = invites                      # Invites or None (v0.24)
        self.private_path, self.private_ttl = private_path, private_ttl
        self.aborted = {}                           # addr -> (Conn, monotonic time) for RECONNECT_S (v0.24)
        self.selector_path = selector_path          # --selector-rooms (v0.26, #469)
        self.selector_rooms = self.load_selector()  # "<created>-<n>" -> locked selector room
        self.selector_seq = 0
        self.status_path, self.status_at = status_path, 0.0     # --status-file (v0.28, #374, #542)
        self.release = release                      # v0.30 (#359): finish_release on (--no-finish-release: off)
        self.laps_path = laps_path                  # --laps-file (v0.31, #638 S1); None = off
        self.drop_left = drop_left                  # v0.34 (#774): nothing relayed after a leave (--relay-after-leave: off)
        self.lap_rooms = 0                          # rooms given a lap id so far
        self.laps_error = False                     # a write error already printed
        self.replays = replays                      # Replays or None (v0.33, #691)
        self.pending = []                           # (addr, datagram) for tick()
        # v0.69 (#1638): serve() sets rx_at (monotonic s) and rx_wait (s in the socket, or None) for the
        # datagram being answered; pos_wait: (room, rx_at, rx_wait) of positions whose copies are pending
        self.rx_at, self.rx_wait, self.pos_wait = None, None, []
        self.custom_rooms = custom_rooms            # CustomRoomsFile or None (v0.43, #1109)
        self.custom_live = custom_live              # --custom-rooms-live path or None
        self.custom_cars = custom_cars              # CustomCars or None
        self.league_cars = league_cars              # LeagueCars or None (v0.51, #1271)
        self.custom = {}                            # entry id -> {"entry", "link", "key", "rooms", "ended"}
        self.custom_links = {}                      # link room id -> entry id
        self.custom_dirty = False
        self.custom_unix = time.time()              # v0.62 (#1524): the Unix time of the last custom_tick
        self.start = time.monotonic()

    def data(self, addr, payload, now=None):
        """A reliable message to addr: its Data packets (a list), each
        remembered for resending. v0.57 (#1112 option E): one packet with
        flags 0x07, or with --split-size N for this connection
        (split_for) and a payload over N, pieces of N bytes (the last one
        shorter) with consecutive sequence numbers and the phone's own
        flags (fmRUDP sender 0x1466e34): first 0x05, middle 0x04, last
        0x06. The phone joins them by sequence number (0x1468ce0)."""
        c = self.conns[addr]
        at = time.monotonic() if now is None else now
        size = self.split_for(c)
        parts = [payload[i:i + size] for i in range(0, len(payload), size)] \
            if size and len(payload) > size else [payload]
        out, first = [], c.seq
        for k, part in enumerate(parts):
            flags = OUR_FLAGS if len(parts) == 1 else \
                RELIABLE | (PIECE_FIRST if k == 0 else 0) | (PIECE_LAST if k == len(parts) - 1 else 0)
            d = struct.pack("<BIBI", DATA, c.id, flags, c.seq) + part
            c.unacked[c.seq] = [d, at, 1]
            c.seq += 1
            out.append(d)
        if len(parts) > 1:
            print(f"[----] OMP msg {payload[0]} to {addr[0]}:{addr[1]}: {len(payload)} bytes in {len(parts)} pieces "
                  f"(seq {first}..{c.seq - 1})", flush=True)
        return out

    def sends(self, addr, payload, now=None):
        """data() as (addr, datagram) pairs, for self.pending and tick()."""
        return [(addr, d) for d in self.data(addr, payload, now)]

    def split_for(self, c):
        """v0.57 (#1112 option E): the piece size for connection c's reliable
        messages: --split-size, or 0 (one piece) when splitting is off or
        --split-members is given and c's member id isn't in it."""
        if not self.split_size or (self.split_members is not None and c.member not in self.split_members):
            return 0
        return self.split_size

    def split_room(self, addrs):
        """v0.57 (#1112 option E): True when every phone in addrs gets split
        messages: such a room has no ROSTER_MAX budget (only room_max)."""
        return bool(self.split_size) and all(a in self.conns and self.split_for(self.conns[a]) for a in addrs)

    def unreliable(self, addr, payload):
        """An unreliable Data packet to addr: not resent; the phone checks
        the order only of reliable ones (0x1468ce0)."""
        c = self.conns[addr]
        d = struct.pack("<BIBI", DATA, c.id, UNRELIABLE_FLAGS, c.useq) + payload
        c.useq += 1
        return d

    def blocked(self, addr):
        """The blocklist rule for addr's IP, or None (v0.21, #332)."""
        return self.blocklist.ip(addr[0]) if self.blocklist else None

    def answer(self, data, addr):
        """Replies (list of datagrams) to one received datagram."""
        if self.record_only:
            return []
        if self.blocked(addr):                      # no answer, connection dropped (v0.21, #332)
            self.forget(addr, restorable=False, why="blocked")
            self.aborted.pop(addr, None)
            return []
        p = decode(data)
        t = p["type"]
        if t == INIT and "id" in p:
            if p["version"] != VERSION_RUDP:
                return [struct.pack("<BII", ABORT, ABORT_BAD_VERSION, p["id"])]
            old = self.conns.get(addr)
            if old and old.id == p["id"]:           # the same Init again (our InitAck lost): keep it
                old.last = time.monotonic()
                return [struct.pack("<BI", INIT_ACK, p["id"])]
            if old:                                 # a new connection on this address (v0.14, #143 8.3)
                self.forget(addr, restorable=False, why="a new connection from the same address")
            if self.build_policy and self.role == "game":    # v0.18 (#242): admitted by the master?
                ok, build = self.build_policy.check_cached(ip_key(addr))
                if not ok and range_key(addr):      # v0.29 (#614): the master saw another address of the range
                    ok, build = self.build_policy.check_cached(range_key(addr))
                    if ok:
                        print(f"[----] {stamp()} OMP game port: build {build} for {addr[0]} admitted by range "
                              f"({range_key(addr)[4:]})", flush=True)
                if not ok and build is None and self.admit is not None:
                    # v0.48 (#1109): a room or invite link sends the phone straight to the game port, with
                    # no hello on the master: take the build label CC admitted this address with
                    label = self.admitted(addr, "game port")
                    if label is not None and self.build_policy.allows(label):
                        ok, build = True, label
                        self.build_policy.remember(ip_key(addr), label)
                        print(f"[----] {stamp()} OMP game port: {addr[0]} had no hello on the master; build "
                              f"{label} from CC's admit file", flush=True)
                if not ok:
                    print(f"[----] {stamp()} OMP game port denied build {build or 'unknown'} from {addr[0]}",
                          flush=True)
                    return []
            if self.admit is not None and self.role == "game" and self.admitted(addr, "game port") is None:
                print(f"[----] {stamp()} OMP game port denied {addr[0]}: not admitted by CC "
                      "(no allowed, attested sync from this IP or its range in the last 15 min)", flush=True)
                return []                           # v0.25 (#452)
            if (len(self.conns) >= self.max_conns
                    or sum(1 for a in self.conns if a[0] == addr[0]) >= self.max_per_ip):
                return []                           # full: no answer (v0.15, #143 8.4)
            self.conns[addr] = Conn(p["id"])
            return [struct.pack("<BI", INIT_ACK, p["id"])]
        c = self.conns.get(addr)
        if c is None and t == DATA and self.role == "game" and addr in self.aborted:
            old, at = self.aborted[addr]            # v0.24 (#427): the phone still uses it
            if p.get("id") == old.id and time.monotonic() - at <= RECONNECT_S:
                del self.aborted[addr]
                old.room, old.held, old.unacked = None, None, {}
                old.last = time.monotonic()
                c = self.conns[addr] = old
                print(f"[----] OMP game port: {addr[0]}:{addr[1]} sent Data on its aborted connection "
                      f"0x{old.id:08x}: restored (issue #427)", flush=True)
        if c and self.id_check:
            got = p.get("id", p.get("a")) if t in (DATA, DATA_ACK, ABORT) else c.id
            if got is not None and got != c.id:
                return []                           # not this phone's connection (v0.11)
        if c:
            c.last = time.monotonic()
        if t == DATA and "seq" in p:
            out = []
            if c and p["flags"] not in (OUR_FLAGS, UNRELIABLE_FLAGS) and not c.pieces_seen:
                c.pieces_seen = True                # v0.57 (#1112): pieces are not joined, only logged
                print(f"[----] OMP {self.role} port: {addr[0]}:{addr[1]} sent a Data packet with flags "
                      f"{p['flags']:#04x} (seq {p['seq']}, {len(p['payload'])} bytes): a piece of a split "
                      "message? MP doesn't join pieces (logged once per connection)", flush=True)
            if p["flags"] & RELIABLE:
                out.append(struct.pack("<BII", DATA_ACK, c.id if c else p["id"], p["seq"]))
            pay = p["payload"]
            if c and pay and self.control_over(c, pay[0]):
                return out                          # v0.55: --control-mode enforce: acked, ignored
            if c and self.role == "master" and pay[:1] == bytes([MSG_HELLO]):
                build = build_tag_from_hello(pay)
                if self.build_policy and not self.build_policy.check(ip_key(addr), build, True)[0]:
                    print(f"[----] {stamp()} OMP master denied build {build or 'unknown'} from {addr[0]}",
                          flush=True)
                    self.forget(addr, restorable=False)
                elif self.admit is not None and self.admitted(addr, "master") is None:    # v0.25 (#452)
                    print(f"[----] {stamp()} OMP master denied {addr[0]} (build {build or 'unknown'}): not admitted "
                          "by CC (no allowed, attested sync from this IP or its range in the last 15 min)",
                          flush=True)
                    self.forget(addr, restorable=False)
                else:
                    if self.build_policy and range_key(addr):   # v0.29 (#614): for the game port's range match
                        self.build_policy.remember(range_key(addr), build)
                    host = self.game_host or local_address(addr)
                    out += self.data(addr, game_servers(host, self.game_port))
            if c and self.role == "game" and pay:
                try:
                    out += self.game_message(addr, c, pay)
                except (struct.error, IndexError, ValueError):
                    pass                            # too short or bad: logged, not answered
                self.relay(addr, c, pay, p["flags"] & RELIABLE, p["seq"])
            return out
        if t == DATA_ACK and "b" in p and c:
            c.unacked.pop(p["b"], None)
            return []
        if t in (PING, CLOCK_SYNC) and not c:
            gone = self.aborted.get(addr) if self.role == "game" else None
            if gone is None or time.monotonic() - gone[1] > RECONNECT_S:
                return []                           # only on a connection (v0.15, #143 8.4)
            # v0.49 (#1109): a link join drops its fresh connection and goes on with a clock sync on
            # it (2026-11-29); answer it, so the phone sends its Data and the connection is restored
            print(f"[----] OMP game port: {addr[0]}:{addr[1]} sent a {NAMES[t]} after aborting connection "
                  f"0x{gone[0].id:08x}: answered (issue #1109)", flush=True)
        if t == PING and "a" in p:
            now = int((time.monotonic() - self.start) * 1000) & 0xFFFFFFFF
            return [struct.pack("<BIIII", PING_ACK, p["a"], p["b"], now, 0)]
        if t == CLOCK_SYNC:
            return [struct.pack("<BQ", CLOCK_SYNC_ACK, int(time.time() * 1000))]
        if t == ABORT:
            self.forget(addr, why="Abort (the phone ended the connection)")
        return []

    def admitted(self, addr, port):
        """v0.25 (#452): the build label CC admitted addr with, else None.
        v0.29 (#614): an address in the range of one CC admitted counts too
        (logged as "admitted by range")."""
        label = self.admit.get(ip_key(addr))
        if label is not None or not hasattr(self.admit, "get_range"):
            return label
        label = self.admit.get_range(range_key(addr))
        if label is not None and self.range_admit_max:     # v0.55: distinct IPs one range lets in
            now = time.monotonic()
            rk = range_key(addr)
            ips = {ip: t for ip, t in self.range_ips.get(rk, {}).items() if now - t < RANGE_ADMIT_S}
            if len(self.range_ips) > 10000:
                self.range_ips = {k: v for k, v in self.range_ips.items()
                                  if any(now - t < RANGE_ADMIT_S for t in v.values())}
            if addr[0] not in ips and len(ips) >= self.range_admit_max:
                enforce = self.range_admit_mode == "enforce"
                if rk not in self.range_flagged:
                    if len(self.range_flagged) > 10000:
                        self.range_flagged.clear()
                    self.range_flagged.add(rk)
                    print(f"[----] {stamp()} OMP {port}: a range admit reached {len(ips) + 1} distinct IPs in "
                          f"{RANGE_ADMIT_S // 60} min (cap {self.range_admit_max}, "
                          f"{'extra IPs refused' if enforce else 'log only'})", flush=True)
                if enforce:
                    return None
            elif len(ips) < self.range_admit_max:
                self.range_flagged.discard(rk)      # under the cap again: log it again next time
            ips[addr[0]] = now
            self.range_ips[rk] = ips
        if label is not None:
            print(f"[----] {stamp()} OMP {port}: {addr[0]} admitted by range ({range_key(addr)[4:]}, {label})",
                  flush=True)
        return label

    def forget(self, addr, restorable=True, why="dropped"):
        """Drop a phone (Abort, or silent for --idle seconds): out of a room
        still filling (an empty one is deleted); a started room no longer
        waits for its intro. v0.24: a restorable connection (the phone's own
        Abort or silence, never a server-side drop such as the blocklist)
        comes back if the phone keeps sending Data with its id within
        RECONNECT_S."""
        c = self.conns.pop(addr, None)
        if c and self.role == "game" and restorable:
            if len(self.aborted) > 1000:
                self.aborted.clear()
            self.aborted[addr] = (c, time.monotonic())
        room = c.room if c else None
        if not room:
            return
        if not room.lobby:
            self.leave(room, addr, why, c.member)   # v0.67 (#1227): logged for custom rooms
            return
        if room.started and room.launch is None and addr not in room.gone:
            self.grid_drop(room, addr, "dropped before the launch", c.member)     # v0.37 (#891)
        room.gone.add(addr)                         # locked room: no longer counts there (v0.14)
        if room.started:
            self.pos_report(room, addr, c.member, "dropped")      # v0.66 (#1638)
        if room.started and room.launch is None and room.intro:
            for a, d in self.countdown(room):
                self.pending.append((a, d))

    def control_over(self, c, t, now=None):
        """v0.55: count control message t of connection c; True when it is
        past --control-rate in CONTROL_WINDOW_S and --control-mode is
        enforce (the caller then ignores it). In log mode it is only
        counted for the "control:" line."""
        kinds = CONTROL_KINDS_GAME if self.role == "game" else CONTROL_KINDS_MASTER
        if t not in kinds or not self.control_rate or self.control_mode == "off":
            return False
        now = time.monotonic() if now is None else now
        w = c.ctl.get(t)
        if w is None or now - w[0] >= CONTROL_WINDOW_S:
            w = c.ctl[t] = [now, 0]
        w[1] += 1
        if w[1] <= self.control_rate:
            return False
        self.ctl_over[t] = self.ctl_over.get(t, 0) + 1
        self.ctl_conns.add(id(c))
        self.ctl_total += 1
        return self.control_mode == "enforce"

    def control_line(self, now=None):
        """v0.55: the "control:" line for the period just ended, or None."""
        now = time.monotonic() if now is None else now
        if now < self.ctl_line_at:
            return None
        self.ctl_line_at = now + CONTROL_SUMMARY_S
        if not self.ctl_over:
            return None
        over, conns = self.ctl_over, len(self.ctl_conns)
        self.ctl_over, self.ctl_conns = {}, set()
        return (f"[----] {stamp()} OMP {self.role}: control messages past {self.control_rate} per "
                f"{CONTROL_WINDOW_S:g} s ({self.control_mode}{', nothing ignored' if self.control_mode == 'log' else ', ignored'}): "
                f"{sum(over.values())} from {conns} connection(s) ("
                + ", ".join(f"msg {t}: {n}" for t, n in sorted(over.items())) + f"); since start {self.ctl_total}")

    def game_message(self, addr, c, pay):
        """Replies to one game server message; other phones' messages go
        to self.pending."""
        t = pay[0]
        if t == MSG_PLAYER_NAME:
            c.name = clean_name(read_string(pay, 1)[0])
        elif t == MSG_MEMBER_ID:
            c.member = struct.unpack_from("<I", pay, 1)[0]
            rule = self.blocklist.member(c.member) if self.blocklist else None
            if rule:                                # v0.21 (#332): dropped, as if it left
                if (addr, c.member) not in self.blocked_members:
                    if len(self.blocked_members) > 1000:
                        self.blocked_members.clear()
                    self.blocked_members.add((addr, c.member))
                    print(f"[----] {stamp()} OMP game port: blocked ({rule}) from {addr[0]}:{addr[1]}, dropped",
                          flush=True)
                self.forget(addr, restorable=False, why="blocked")
                return []
            if c.held:                              # its 36 came first (v0.23): place it now
                kind, event, _deadline = c.held
                c.held = None
                return self.join(addr, c, kind, event)
        elif t == MSG_CAR:
            car = struct.unpack_from("<h", pay, 1)[0]
            c.car = car if car >= 0 else None           # -1 stopped v0.4 (issue #143)
            if c.car is not None and self.cars is not None and c.car not in self.cars:
                print(f"[----] OMP car {car} from {addr[0]}:{addr[1]} is not in the car list: "
                      "sent as no car", flush=True)
                c.car = None                            # v0.22 (#143 item 5)
            if c.room is not None and c.room.private and not c.room.lobby:
                why = self.car_refused(addr, c)         # v0.39 (#961)
                if why:
                    room = c.room
                    if addr in room.players:
                        room.players.remove(addr)
                    c.room, c.car = None, None
                    print(f"[----] {stamp()} OMP {self.room_label(room)}: member {c.member} taken out: {why}",
                          flush=True)
                    self.room_saved(room)
                    return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
                self.room_saved(c.room)                 # v0.38 (#1072): "ready" for the host's card
                return self.fill(c.room, addr)          # v0.27 (#427): its car may complete the room
            room = c.room
            if (room is not None and not room.private and room.custom is None and not room.lobby
                    and omp_event(room.event)):
                why = self.public_car_refused(c, room.league)   # v0.51 (#1271): a car sent after the 36
                if why:
                    self.leave(room, addr)
                    c.room = None
                    print(f"[----] OMP public room (league {room.league}, event {room.event}): member {c.member} "
                          f"taken out: {why}", flush=True)
                    return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        elif t == MSG_JOIN_PUBLIC:
            kind, event = pay[1], struct.unpack_from("<i", pay, 4)[0]
            if c.member is None and self.leagues is not None:
                c.held = (kind, event, time.monotonic() + JOIN_HOLD_S)   # wait for 29 (v0.23)
                return []
            c.held = None
            return self.join(addr, c, kind, event)
        elif t == MSG_REQUEST_INVITE:
            kind, _a, size = pay[1], *struct.unpack_from("<II", pay, 2)
            return self.make_private(addr, c, kind, size)
        elif t == MSG_JOIN_RESTRICTED:
            room_id, key = struct.unpack_from("<II", pay, 1)
            if room_id in self.custom_links:            # v0.43 (#1109)
                return self.join_custom(addr, c, room_id, key)
            return self.join_private(addr, c, room_id, key)
        elif t == MSG_PLAYER_COUNT and c.room and c.room.private:
            kind, event = pay[1], struct.unpack_from("<i", pay, 2)[0]
            return self.data(addr, player_count(kind, event, len(c.room.players)))
        elif t == MSG_PLAYER_COUNT:
            kind, event = pay[1], struct.unpack_from("<i", pay, 2)[0]
            near = (c.room and c.room.kind == kind
                    and (c.room.event == event if not omp_event(event)
                         else omp_event(c.room.event) and omp_base(c.room.event) == omp_base(event))  # v0.45
                    and c.room.league == self.room_league(addr, c, event))
            room = c.room if near else self.find_room(kind, event, self.room_league(addr, c, event))
            return self.data(addr, player_count(kind, event, len(room.players) if room else 0))
        elif t == MSG_FINISHED_INTRO and c.room and c.room.started:
            return self.intro_done(addr, c.room)
        return []

    def league_of(self, addr, c):
        """The phone's OMP league (v0.23, #264): its member id's served
        league; league 1 without one, or when another connected phone
        already claims the same member id (as the roster's v0.11 rule)."""
        if self.leagues is None or c.member is None:
            return 1
        if any(o.member == c.member for a, o in self.conns.items() if a != addr):
            return 1
        return self.leagues.league(c.member)

    def public_car_refused(self, c, league):
        """v0.51 (#1271): why a public OMP room of `league` can't take the
        phone's lobby car (not in --league-cars' list for that league), or
        None. No car yet, no file or no list for the league: any car, as
        before. MP only refuses (47); it never moves a phone to the car's
        league, because CC takes a race's league, pay and tracks from the
        players' served league."""
        if c.car is None or self.league_cars is None:
            return None
        allowed = self.league_cars.cars(league)
        if allowed is None or c.car in allowed:
            return None
        home = self.league_cars.leagues_of(c.car)
        return (f"car {c.car} is not in league {league}'s cars ("
                + (f"a league {'/'.join(str(n) for n in home)} car" if home else "in no league's cars") + ")")

    def room_league(self, addr, c, event):
        """The league part of a public room's key: the phone's league, or
        SELECTOR_LEAGUE for a selector join (negative event, v0.26) or any
        other non-OMP event (v0.32, #689)."""
        return SELECTOR_LEAGUE if not omp_event(event) else self.league_of(addr, c)

    def load_selector(self):
        """The selector rooms already in --selector-rooms (kept across a
        restart); {} without the file."""
        if not self.selector_path:
            return {}
        try:
            data = json.load(open(self.selector_path))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def drop_selector(self, room):
        """v0.32 (#689): an OMP room locked: drop the --selector-rooms
        entries of its members, so CC doesn't take their OMP race for a
        selector one (CC matches by member set, up to SELECTOR_ROOM_S)."""
        members = {self.conns[a].member for a in room.players if a in self.conns} - {None}
        keep = {k: v for k, v in self.selector_rooms.items()
                if not (isinstance(v, dict) and members & set(v.get("members") or []))}
        if len(keep) != len(self.selector_rooms):
            self.selector_rooms = keep
            self.write_selector()

    def write_selector(self):
        """--selector-rooms, atomically; a write error is printed."""
        if not self.selector_path:
            return
        try:
            tmp = self.selector_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.selector_rooms, f, indent=1, sort_keys=True)
            os.replace(tmp, self.selector_path)
        except OSError as e:
            print(f"[----] could not write {self.selector_path}: {e}", flush=True)

    def save_selector(self, room, now=None):
        """A locked selector room to --selector-rooms (v0.26, #469):
        {"<created>-<n>": {"members", "track", "laps", "event", "created"}};
        entries older than SELECTOR_KEEP_S are dropped. v0.32 (#689): every
        detached room, also one whose event doesn't decode as v2 (track and
        laps null, "isolated": true), so CC stores none of them. A write
        error is printed, never fatal."""
        choice = selector_choice(room.event)
        now = int(time.time() if now is None else now)
        members = [self.conns[a].member for a in room.players if a in self.conns]
        print(f"[----] OMP selector room (event {room.event}"
              + (f": track {choice[0]}, laps {choice[1]}" if choice else ", not a v2 selector event")
              + f") locked with {len(room.players)} player(s), members "
              + ", ".join(str(m) for m in members), flush=True)
        if not self.selector_path:
            return
        self.selector_seq += 1
        self.selector_rooms = {k: v for k, v in self.selector_rooms.items()
                               if isinstance(v, dict) and now - v.get("created", 0) <= SELECTOR_KEEP_S}
        self.selector_rooms[f"{now}-{self.selector_seq}"] = {
            "members": [m for m in members if m is not None], "track": choice[0] if choice else None,
            "laps": choice[1] if choice else None, "event": room.event, "created": now}
        if not choice:
            self.selector_rooms[f"{now}-{self.selector_seq}"]["isolated"] = True     # v0.32 (#689)
        self.write_selector()

    def make_private(self, addr, c, kind, size, now=None):
        """48 (v0.24, #427): a private room for `size` phones (host
        included) in the host's league; 49 with its id and pass key, or
        with ok 0 for a size the game can't seat."""
        if not 2 <= size <= ROOM_MAX:
            print(f"[----] OMP invite room refused: size {size} from {addr[0]}:{addr[1]}", flush=True)
            return self.data(addr, struct.pack("<BiBI", MSG_INVITE_ROOM, 0, 0, 0))
        for old in [r for r in self.private.values() if r.owner_addr == addr]:
            self.close_private(old, "the host asked for a new one")
        room = Room(kind, 0, self.league_of(addr, c))
        room.private, room.size, room.owner, room.owner_addr = True, size, c.member, addr
        room.created = time.monotonic() if now is None else now
        room.created_unix = int(time.time())
        while True:
            room.room_id = secrets.randbelow(0x7FFFFFFE) + 1
            if room.room_id not in self.private:
                break
        room.pass_key = secrets.randbelow(0xFFFFFFFE) + 1
        self.private[room.room_id] = room
        print(f"[----] OMP invite room {room.room_id} for {size} phone(s), league {room.league}, host "
              f"member {c.member} ({addr[0]}:{addr[1]})", flush=True)
        self.save_private()
        return self.data(addr, struct.pack("<BiBI", MSG_INVITE_ROOM, room.room_id, 1, room.pass_key))

    def join_private(self, addr, c, room_id, key):
        """39 (v0.24, #427): a seat in a private room, or 47. v0.56 (#1112):
        47 when the phone's slot would take the roster over ROSTER_MAX; the
        room's size is then lowered to the phones in it, so it can start."""
        room = self.private.get(room_id)
        why, size = None, 0
        if room is None:
            why = "no such room (closed, started or never made)"
        elif key != room.pass_key:
            why = "wrong pass key"
        elif addr not in room.players and len(room.players) >= room.size:
            why = "room full"
        elif self.league_of(addr, c) != room.league:
            why = f"league {self.league_of(addr, c)}, the room is league {room.league}"
        elif self.group_busy(addr, c) is not None:                  # v0.40 (#979 D11)
            why = self.busy_why(addr, c)
        elif addr != room.owner_addr:
            allowed = self.invites.members(room_id) if self.invites else None
            if allowed is not None and c.member not in allowed:
                why = f"member {c.member} not invited"
        if not why:
            size = self.roster_over(room, addr)
            if size:
                why = f"room full: roster bytes ({size}/{ROSTER_MAX})"
        if why:
            print(f"[----] OMP invite room {room_id}: join from {addr[0]}:{addr[1]} (member {c.member}) "
                  f"refused: {why}", flush=True)
            out = []
            if room is not None and addr == room.owner_addr and c.room is not room:
                self.close_private(room, "its host was refused")    # v0.40: nobody else can start it
            elif size:                              # v0.56 (#1112): the phones in it can still start
                print(f"[----] OMP invite room {room_id}: size {room.size} -> {len(room.players)} (roster bytes)",
                      flush=True)
                room.size = len(room.players)
                self.save_private()
                out = self.fill(room, None)
            return out + self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        if c.room is not room:
            if c.room and not c.room.lobby:
                self.leave(c.room, addr, f"joined invite room {room_id}")
            c.room = room
            if addr not in room.players:
                room.players.append(addr)
        print(f"[----] OMP invite room {room_id}: member {c.member} joined "
              f"({len(room.players)}/{room.size})", flush=True)
        self.save_private()
        return self.fill(room, addr)

    def group_busy(self, addr, c):
        """v0.40 (#979 D11): the member id of another phone of c's link
        group that is in a room or a match (a room it hasn't finished, left
        or gone from), else None. One phone per group: otherwise the player
        races, and is rated, against themselves. The same member id twice
        is not a group (v0.11's rule handles it)."""
        if self.links is None or c.member is None:
            return None
        group = self.links.group(c.member)
        if len(group) < 2:
            return None
        for a, o in self.conns.items():
            if a == addr or o.member is None or o.member == c.member or o.member not in group:
                continue
            r = o.room
            if r is None or a not in r.players or a in r.gone or a in r.done:
                continue
            return o.member
        return None

    def busy_why(self, addr, c):
        other = self.group_busy(addr, c)
        return f"member {c.member} is linked to member {other}, which is in a room or a match"

    def session_car(self, eid, member):
        """v0.65 (#1524 decision 24): the car a session entry gives member
        (or a phone linked to them) in "member_cars", or None."""
        st = self.custom.get(eid) if eid is not None else None
        mc = (st or {}).get("entry", {}).get("member_cars") or {}
        if not mc or member is None:
            return None
        group = self.links.group(member) if self.links is not None else [member]
        for m in [member, *group]:
            if m in mc:
                return mc[m]
        return None

    def session_car_why(self, room, c):
        """v0.65: why c's car isn't its member's session car, or None."""
        if room.custom is None or c.car is None:
            return None
        want = self.session_car(room.custom, c.member)
        if want is None or c.car == want:
            return None
        return f"car {c.car} is not member {c.member}'s session car {want}"

    def car_refused(self, addr, c):
        """v0.39 (#961): why an invitee's lobby car can't race in its private
        room (not in the room's --invites "cars"), or None. The host and
        "no car" are never refused."""
        room = c.room
        why = self.session_car_why(room, c)         # v0.65 (#1524 decision 24)
        if why:
            return why
        if room.custom is not None:                 # v0.43 (#1109): the entry's cars, from CC
            allowed = self.custom_cars.cars(room.custom) if self.custom_cars and c.car is not None else None
            if allowed is None or c.car in allowed:
                return None
            return f"car {c.car} is not in the custom room's {self.custom_cars_label(room.custom, room.league)}"
        if c.car is None or addr == room.owner_addr or not self.invites:
            return None
        allowed = self.invites.cars(room.room_id)
        if allowed is None or c.car in allowed:
            return None
        return f"car {c.car} is not in the room's league {room.league} cars"

    def custom_cars_label(self, eid, league):
        """v0.58 (#1532): "car group PRR_X" for an entry with "cars", else
        "league N cars" (the log's words for a custom room's car list)."""
        st = self.custom.get(eid)
        key = st["entry"].get("cars") if st else None
        return f"car group {key}" if key else f"league {league} cars"

    def close_private(self, room, why):
        """Close a private room still filling: 47 to the phones in it."""
        if room.custom is not None:                 # v0.43 (#1109)
            return self.close_custom(room, why)
        self.private.pop(room.room_id, None)
        for a in list(room.players):
            c = self.conns.get(a)
            if c and c.room is room:
                c.room = None
                self.pending += self.sends(a, bytes([MSG_ROOM_UNAVAILABLE]))
        room.players = []
        print(f"[----] OMP invite room {room.room_id} closed: {why}", flush=True)
        self.save_private()

    def save_private(self):
        """Write the open private rooms for rr3_cc_server.py (v0.24, #427):
        {"<room id>": {"kind", "size", "league", "owner", "members",
        "ready", "created", "expires"}}; "ready" = members with a car and
        "expires" = the --private-ttl close (v0.38, #1072). Nothing without
        --private-rooms; a write error is printed, never fatal."""
        if not self.private_path:
            return
        data = {str(r.room_id): {"kind": r.kind, "size": r.size, "league": r.league, "owner": r.owner,
                                 "members": [self.conns[a].member for a in r.players if a in self.conns],
                                 "ready": [self.conns[a].member for a in r.players
                                           if a in self.conns and self.conns[a].car is not None],
                                 "created": r.created_unix,
                                 "expires": int(r.created_unix + self.private_ttl)}
                for r in self.private.values()}
        try:
            tmp = self.private_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(data, f, indent=1, sort_keys=True)
            os.replace(tmp, self.private_path)
        except OSError as e:
            print(f"[----] could not write {self.private_path}: {e}", flush=True)

    # v0.43 (#1109 option A): custom rooms and scheduled sessions
    def room_label(self, room):
        """How a private or custom room is named in the log."""
        if room.custom is not None:
            return f"custom room {room.custom}/{room.custom_index} ({room.room_id})"
        return f"invite room {room.room_id}"

    def room_saved(self, room):
        """A private or custom room changed: write its file."""
        if room.custom is not None:
            self.custom_dirty = True
            self.save_custom()
        else:
            self.save_private()

    def custom_entry(self, room):
        st = self.custom.get(room.custom)
        return st["entry"] if st else {}

    def custom_end(self, entry):
        """Unix time an entry stops taking joins: its "start", else "open"
        + --private-ttl."""
        return entry["start"] if entry["start"] is not None else entry["open"] + int(self.private_ttl)

    def custom_new_room(self, st, unix, phase=None):
        """A new open room of entry state st (the first one, or an
        overflow room): random room id, the entry's pass key. v0.62
        (#1524): phase = the session phase the room is for (practice,
        qualy, race) or None."""
        e = st["entry"]
        room = Room(CUSTOM_KIND, 0, e["league"])
        room.session_phase = phase
        room.private, room.size = True, e["size"]
        room.custom, room.custom_index = e["id"], len(st["rooms"])
        room.custom_state, room.custom_at = "open", int(unix)
        room.created, room.created_unix = time.monotonic(), int(unix)
        taken = set(self.private) | {r.room_id for x in self.custom.values() for r in x["rooms"]}
        while True:
            room.room_id = secrets.randbelow(0x7FFFFFFE) + 1
            if room.room_id not in taken and room.room_id not in self.custom_links:
                break
        room.pass_key = st["key"]
        st["rooms"].append(room)
        self.custom_dirty = True
        return room

    def custom_tick(self, unix):
        """Open, start and close custom rooms by the admin file (called by
        tick()); 47s and rosters go to self.pending."""
        self.custom_unix = unix
        entries = {e["id"]: e for e in self.custom_rooms.entries(now=unix)} \
            if self.custom_rooms is not None else {}                # v0.47 (#1218): repeating entries, at unix
        for eid, e in entries.items():
            st = self.custom.get(eid)
            if st is not None:
                if st["ended"] is None:
                    st["entry"] = e                 # the admin's latest settings
                continue
            if e["open"] <= unix < self.custom_end(e):
                st = self.custom[eid] = {"entry": e, "key": secrets.randbelow(0xFFFFFFFE) + 1, "rooms": [],
                                         "ended": None, "kind": phase_at(e, unix)[0]}
                room = self.custom_new_room(st, unix, st["kind"])
                st["link"] = room.room_id
                self.custom_links[room.room_id] = eid
                print(f"[----] {stamp()} OMP {self.room_label(room)} opened: {e['name']!r}, track {e['track']}, "
                      f"{e['laps']} lap(s), "
                      + (f"car group {e['cars']}" if e.get("cars") else f"league {e['league']}")    # v0.58
                      + f", {e['size']} phone(s), "
                      + (f"starts at {e['start']}" if e["start"] is not None else "starts when full")
                      + (", private" if e["private"] else "")
                      + (", takes Race Now joins" if e.get("race_now") and not e["private"] else "")
                      + (f", session: {self.session_plan(e)}" if self.session(e) else ""),     # v0.62 (#1524)
                      flush=True)
        for eid, st in list(self.custom.items()):
            if st["ended"] is not None:
                if st["entry"].get("round"):        # v0.52 (#1269): until CC settled it (the entry left)
                    start = st["entry"]["start"] or st["ended"]
                    if eid not in entries or unix - start > CLUB_KEEP_MAX_S:
                        del self.custom[eid]
                        self.custom_links.pop(st["link"], None)
                        self.custom_dirty = True
                    continue
                if unix - st["ended"] > CUSTOM_KEEP_S:
                    del self.custom[eid]
                    self.custom_links.pop(st["link"], None)
                    self.custom_dirty = True
                continue
            e = st["entry"]
            if self.session(e) and eid in entries:      # v0.62 (#1524): runs, the race room
                self.session_tick(st, unix)
            open_rooms = [r for r in st["rooms"] if r.custom_state == "open"]
            if eid not in entries:
                for r in open_rooms:
                    self.close_custom(r, "its entry was removed from the admin file")
                st["ended"] = int(unix)
            elif e["start"] is not None and unix >= e["start"]:
                for r in open_rooms:
                    self.custom_start(r, e)
                st["ended"] = int(unix)
            elif e["start"] is None and unix >= self.custom_end(e):
                for r in open_rooms:
                    self.close_custom(r, f"not full {self.private_ttl:g} s after it opened")
                st["ended"] = int(unix)
        if self.custom_dirty:
            self.save_custom(unix)

    def custom_start(self, room, e):
        """At the entry's "start": a phone still without a car gets 47 (a
        roster without cars crashed the phones, v0.27); then the room
        starts with "min_players" phones or more, else it closes."""
        for a in [a for a in room.players if a not in self.conns or self.conns[a].car is None
                  or self.session_car_why(room, self.conns[a])]:          # v0.65
            room.players.remove(a)
            c = self.conns.get(a)
            if c is not None and c.room is room:
                c.room = None
                self.pending += self.sends(a, bytes([MSG_ROOM_UNAVAILABLE]))
                print(f"[----] {stamp()} OMP {self.room_label(room)}: member {c.member} taken out at the start: "
                      f"{self.session_car_why(room, c) or 'no car'}", flush=True)
        if len(room.players) >= e["min_players"]:
            if self.session(e) or e.get("grid"):    # v0.62 (#1524): slot = grid place; v0.72: club rounds too
                self.grid_order(room, e)
            self.pending += self.lock(room)
        else:
            self.close_custom(room, f"below the minimum at the start ({len(room.players)} of "
                                    f"{e['min_players']} phone(s))")

    # v0.62 (#1524): race sessions (Practice -> Qualy -> Race)
    @staticmethod
    def session(e):
        """An entry with "phases" (rr3_custom_rooms.py v1.7) is a session."""
        return e.get("phases") is not None

    @staticmethod
    def session_plan(e):
        def hm(t):
            return time.strftime("%H:%M", time.gmtime(t))
        parts = [f"{x['kind']} {hm(x['from'])}-{hm(x['to'])} ({x['laps']} lap(s) a run)" for x in e["phases"]]
        return ", ".join(parts + [f"race room {hm(session_race_open(e))}, race {hm(e['start'])}"])

    def session_tick(self, st, unix):
        """v0.62 (#1524): a session entry's clock. Open rooms of another
        phase close (the window ended: no new run starts after it); a run
        whose fill time is up starts; one open room of the current phase is
        kept, so the link always finds a room (the race room only once)."""
        e = st["entry"]
        kind = "race" if unix >= e["start"] else phase_at(e, unix)[0]     # at the start: custom_start
        if kind != st.get("kind"):
            if st.get("kind") is not None:
                print(f"[----] {stamp()} OMP custom room {e['id']}: session phase {st.get('kind')} -> {kind or 'none'}",
                      flush=True)
            st["kind"] = kind
        for r in [r for r in st["rooms"] if r.custom_state == "open" and r.session_phase != kind]:
            if r.players:
                self.close_custom(r, f"the {r.session_phase or 'waiting'} window ended: no new run starts")
            else:
                r.custom_state, r.custom_at = "closed", int(unix)
                self.custom_dirty = True
        for r in [r for r in st["rooms"] if r.custom_state == "open" and r.session_phase in RUN_KINDS
                  and r.fill_unix is not None and unix >= r.fill_unix]:
            self.run_start(r, e)
        if kind is None or unix >= e["start"]:
            return
        if any(r.custom_state == "open" and r.session_phase == kind for r in st["rooms"]):
            return
        if kind == "race" and any(r.session_phase == "race" for r in st["rooms"]):
            return
        room = self.custom_new_room(st, unix, kind)
        print(f"[----] {stamp()} OMP {self.room_label(room)} opened for the session's {kind}", flush=True)

    def run_start(self, room, e):
        """v0.62 (#1524 S4): a Practice or Qualy run starts: phones with no
        car get 47 (as custom_start), then the run starts with one phone or
        more; with none left it waits for the next phone with a car."""
        for a in [a for a in room.players if a not in self.conns or self.conns[a].car is None
                  or self.session_car_why(room, self.conns[a])]:          # v0.65
            room.players.remove(a)
            c = self.conns.get(a)
            if c is not None and c.room is room:
                c.room = None
                self.pending += self.sends(a, bytes([MSG_ROOM_UNAVAILABLE]))
                print(f"[----] {stamp()} OMP {self.room_label(room)}: member {c.member} taken out at the run start: "
                      f"{self.session_car_why(room, c) or 'no car'}", flush=True)
        room.fill_unix = None
        if room.players:
            print(f"[----] {stamp()} OMP {self.room_label(room)}: {room.session_phase} run starts with "
                  f"{len(room.players)} phone(s)", flush=True)
            self.pending += self.lock(room)
        else:
            self.custom_dirty = True

    def run_fill(self, room, addr):
        """v0.62 (#1524 S4): a phone joined a run or sent its car: the run
        starts at once when every registered member is in it with a car,
        else "fill" s after its first phone with a car (session_tick)."""
        if room.lobby:
            return []
        e = self.custom_entry(room)
        cars = [self.conns[a].member for a in room.players if a in self.conns and self.conns[a].car is not None]
        if not cars:
            return []
        want = set(e.get("members") or [])
        have = {m for m in want if any(x == m or (self.links is not None and x in self.links.group(m))
                                       for x in cars)}
        if want and have == want:
            room.fill_unix = None
            print(f"[----] {stamp()} OMP {self.room_label(room)}: every registered member is in: the run starts",
                  flush=True)
            return self.lock(room, addr)
        if room.fill_unix is None:
            room.fill_unix = int(self.custom_unix) + int(e.get("fill") or 30)
            self.custom_dirty = True
            print(f"[----] {stamp()} OMP {self.room_label(room)}: {room.session_phase} run starts in "
                  f"{e.get('fill') or 30} s", flush=True)
        return []

    def grid_order(self, room, e):
        """v0.62 (#1524 S5): the race room's phones in the entry's "grid"
        order (a linked phone takes its member's place); phones whose member
        isn't in it go last, in join order. v0.72: club rounds too."""
        grid = e.get("grid") or []

        def place(a):
            m = self.conns[a].member if a in self.conns else None
            for i, g in enumerate(grid):
                if m == g or (m is not None and self.links is not None and m in self.links.group(g)):
                    return i
            return len(grid)
        order = sorted(range(len(room.players)), key=lambda i: (place(room.players[i]), i))
        room.players = [room.players[i] for i in order]
        print(f"[----] {stamp()} OMP {self.room_label(room)}: grid "
              + ", ".join(str(self.conns[a].member if a in self.conns else "?") for a in room.players)
              + (" (no grid from CC: join order)" if not grid else ""), flush=True)

    def phone_build(self, addr):
        """v0.62 (#1524): the build label MP has for addr (the build gate's
        cache, CC's admit file), or None."""
        build = None
        if self.build_policy is not None:
            _ok, build = self.build_policy.check_cached(ip_key(addr))
            if not build and range_key(addr):
                _ok, build = self.build_policy.check_cached(range_key(addr))
        if not build and self.admit is not None:
            build = self.admit.get(ip_key(addr))
        return build

    def session_build_why(self, addr):
        """v0.62 (#1524 decision 17): why addr's phone can't join a Practice
        or Qualy run (no omp-session@v1 in its build), or None. Since v0.63
        the race room doesn't ask."""
        if self.session_build <= 0:
            return "no build has omp-session yet (--omp-session-build 0)"
        if self.build_policy is None and self.admit is None:
            return None                             # labels aren't known here: not checked
        build = self.phone_build(addr)
        m = SESSION_BUILD_RE.search(build or "")
        if m is None or int(m.group(1)) < self.session_build:
            return (f"build {build or 'unknown'} has no omp-session (sessions need Android "
                    f"b{self.session_build} or later)")
        return None

    def join_custom(self, addr, c, link, key):
        """39 for a custom room (v0.43, #1109): a seat in the entry's first
        room with space (an overflow room when all are full), or 47."""
        eid = self.custom_links[link]
        st = self.custom[eid]
        e = st["entry"]
        mine = c.room if c.room is not None and c.room.custom == eid and c.room.custom_state == "open" else None
        why = None
        if key != st["key"]:
            why = "wrong pass key"
        elif st["ended"] is not None:
            why = "the session has started or ended"
        elif self.group_busy(addr, c) is not None and mine is None:
            why = self.busy_why(addr, c)
        elif e.get("cars") and self.custom_cars is not None and self.custom_cars.path \
                and self.custom_cars.cars(eid) is None:     # v0.58 (#1532): CC skipped it (not a shipped group)
            why = f"its car group {e['cars']} is not served (not a shipped group)"
        elif e["private"] and e["members"] is not None:
            allowed = set(e["members"])
            if self.links is not None:
                allowed = {g for m in allowed for g in self.links.group(m)}
            if c.member not in allowed:
                why = f"member {c.member} is not on the private room's list"
        if not why and self.session(e):             # v0.62 (#1524)
            if st.get("kind") is None:
                why = "no session phase is open now"
            elif st["kind"] in RUN_KINDS:           # v0.63 (decision 17): the race room seats any build
                why = self.session_build_why(addr)
        if why:
            print(f"[----] {stamp()} OMP custom room {eid}: join from {addr[0]}:{addr[1]} (member {c.member}) "
                  f"refused: {why}",
                  flush=True)
            return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        return self.seat_custom(addr, c, st, "joined")

    def race_now_entry(self, addr, c, event):
        """v0.44 (#1109 D3): the id of the custom room entry a Race Now join
        (36) is pooled into, or None: the first entry MP holds open (its
        window, until tick() ends it) that is public, has "race_now" and
        whose league is the phone's OMP league. Only OMP events; the event
        id itself is not compared (it rotates every 300 s)."""
        if not self.custom or not omp_event(event):
            return None
        league = None
        for eid, st in self.custom.items():
            e = st["entry"]
            if st["ended"] is not None or not e.get("race_now") or e["private"]:
                continue
            if league is None:
                league = self.league_of(addr, c)
            if e["league"] == league:
                return eid
        return None

    def join_race_now(self, addr, c, eid, event):
        """v0.44 (#1109 D3): a Race Now join seated in entry eid's room, as
        a 39 with its link (overflow included); a lobby car already sent and
        not in the entry's cars gets 47."""
        st = self.custom[eid]
        allowed = self.custom_cars.cars(eid) if self.custom_cars and c.car is not None else None
        if allowed is not None and c.car not in allowed:
            print(f"[----] {stamp()} OMP custom room {eid}: Race Now join from {addr[0]}:{addr[1]} (member {c.member}) "
                  f"refused: car {c.car} is not in the custom room's "
                  f"{self.custom_cars_label(eid, st['entry']['league'])}",
                  flush=True)
            return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        return self.seat_custom(addr, c, st, f"joined by Race Now (event {event})")

    def seat_custom(self, addr, c, st, how):
        """A seat in entry state st's first open room with space (its room
        if the phone is in one already), else a new overflow room.
        v0.56 (#1112): space = a seat under size whose slot keeps the roster
        within ROSTER_MAX; a room passed over for bytes gets its size
        lowered to its phones, so it can start."""
        eid = st["entry"]["id"]
        mine = c.room if c.room is not None and c.room.custom == eid and c.room.custom_state == "open" else None
        room, out, by_bytes = mine, [], False
        kind = st.get("kind")                       # v0.62 (#1524): a session's phase (None otherwise)
        for r in ([] if room is not None else st["rooms"]):
            if r.custom_state != "open" or len(r.players) >= r.size or r.session_phase != kind:
                continue
            size = self.roster_over(r, addr)
            if not size:
                room = r
                break
            by_bytes = True
            print(f"[----] {stamp()} OMP {self.room_label(r)}: join from {addr[0]}:{addr[1]} (member {c.member}) "
                  f"over the roster bytes ({size}/{ROSTER_MAX}): size {r.size} -> {len(r.players)}", flush=True)
            r.size = len(r.players)
            self.room_saved(r)
            out += self.fill(r, None)
        full = "room full: roster bytes" if by_bytes else "room full"
        if room is None and st["entry"].get("overflow") is False and kind not in RUN_KINDS:
            # v0.52 (#1269): club rooms never overflow; v0.62 (#1524): a session's runs do (the next run)
            print(f"[----] {stamp()} OMP custom room {eid}: join from {addr[0]}:{addr[1]} (member {c.member}) refused: "
                  f"{full} (no overflow)", flush=True)
            return out + self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        if room is None:
            room = self.custom_new_room(st, time.time(), kind)
            print(f"[----] {stamp()} OMP {self.room_label(room)} opened as "
                  + (f"the next {kind} run" if kind in RUN_KINDS else "overflow: the entry's rooms are full")
                  + (" (roster bytes)" if by_bytes else ""), flush=True)
        if c.room is not room:
            if c.room and not c.room.lobby:
                self.leave(c.room, addr, f"moved to {self.room_label(room)}")
            c.room = room
            if addr not in room.players:
                room.players.append(addr)
        if c.member is not None:                    # v0.68 (#1651): kept after a 47 or a leave, for CC
            room.seats[c.member] = round(time.time(), 3)
        print(f"[----] {stamp()} OMP {self.room_label(room)}: member {c.member} {how} "
              f"({len(room.players)}/{room.size})", flush=True)
        self.room_saved(room)
        # v0.50 (#1109): stop the phone's 30 s launch timer first, so it can wait for the others
        return out + self.data(addr, clear_countdown()) + self.fill(room, addr)

    def close_custom(self, room, why):
        """Close a custom room still open: 47 to the phones in it."""
        for a in list(room.players):
            c = self.conns.get(a)
            if c and c.room is room:
                c.room = None
                self.pending += self.sends(a, bytes([MSG_ROOM_UNAVAILABLE]))
        room.players = []
        room.custom_state, room.custom_at = "closed", int(time.time())
        self.custom_dirty = True
        print(f"[----] {stamp()} OMP {self.room_label(room)} closed: {why}", flush=True)

    def custom_live_data(self, unix=None):
        """--custom-rooms-live's contents: every room of every entry MP
        holds, for rr3_cc_server.py (v0.43, #1109)."""
        rooms = []
        for eid, st in self.custom.items():
            e = st["entry"]
            for r in st["rooms"]:
                live = [a for a in r.players if a in self.conns]
                rooms.append({"entry": eid, "room": r.room_id, "link": st["link"], "key": st["key"],
                              "state": r.custom_state, "index": r.custom_index,
                              "members": [self.conns[a].member for a in live if self.conns[a].member is not None],
                              "ready": [self.conns[a].member for a in live
                                        if self.conns[a].member is not None and self.conns[a].car is not None],
                              "league": r.league, "track": e["track"], "laps": e["laps"], "size": r.size,
                              "start": e["start"], "expires": self.custom_end(e), "changed": r.custom_at,
                              "phase": r.session_phase,                                  # v0.62 (#1524)
                              "seats": sorted([m, t] for m, t in r.seats.items()),       # v0.68 (#1651)
                              **({"laps": self.room_laps(r, e)} if r.session_phase in RUN_KINDS else {}),
                              **({"fill_at": r.fill_unix} if r.fill_unix is not None else {}),
                              **({"round": e["round"]} if e.get("round") else {})})      # v0.52 (#1269)
        return {"version": VERSION, "updated": int(time.time() if unix is None else unix),
                "host": self.game_host, "port": self.game_port, "rooms": rooms}

    def save_custom(self, unix=None):
        """Write --custom-rooms-live atomically, mode 0600 (pass keys); a
        write error is printed, never fatal."""
        self.custom_dirty = False
        if not self.custom_live:
            return
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.custom_live)), exist_ok=True)
            tmp = self.custom_live + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(self.custom_live_data(unix), f, indent=1, sort_keys=True)
            os.replace(tmp, self.custom_live)
        except OSError as e:
            print(f"[----] could not write {self.custom_live}: {e}", flush=True)

    def join(self, addr, c, kind, event):
        """Seat the phone in the open room of (kind, event, its league);
        a selector join (negative event) in the room of exactly that event,
        any league (v0.26). v0.56 (#1112): a room the phone's slot would take
        over ROSTER_MAX locks without it, and the phone gets a new room. v0.40 (#979 D11): 47 while another phone of
        its link group is in a room or a match."""
        if self.group_busy(addr, c) is not None:
            print(f"[----] OMP join from {addr[0]}:{addr[1]} (event {event}) refused: {self.busy_why(addr, c)}",
                  flush=True)
            return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        eid = self.race_now_entry(addr, c, event)   # v0.44 (#1109 D3): a "race_now" custom room's window
        if eid is not None:
            return self.join_race_now(addr, c, eid, event)
        league = self.room_league(addr, c, event)
        why = self.public_car_refused(c, league) if omp_event(event) else None     # v0.51 (#1271)
        if why:
            if c.room is not None and not c.room.lobby and not c.room.private and c.room.custom is None:
                self.leave(c.room, addr)                # a rematch with a wrong car keeps no seat
                c.room = None
            print(f"[----] OMP join from {addr[0]}:{addr[1]} (member {c.member}, event {event}) refused: {why}",
                  flush=True)
            return self.data(addr, bytes([MSG_ROOM_UNAVAILABLE]))
        room = self.find_room(kind, event, league)
        size = self.roster_over(room, addr) if room is not None else 0
        if size:                                    # v0.56 (#1112): the room locks without the joiner
            print(f"[----] OMP join from {addr[0]}:{addr[1]} (member {c.member}, event {event}) doesn't fit the "
                  f"{self.room_name(room)}: roster bytes ({size}/{ROSTER_MAX}); it locks at {len(room.players)}, "
                  "the phone gets a new room", flush=True)
            self.pending += self.lock(room)
            room = None
        if room is None:
            room = self.rooms[(kind, event, league)] = Room(kind, event, league)
            room.created = time.monotonic()         # for --status-file's seconds (v0.28, #542)
        elif room.event != event:
            print(f"[----] OMP join for event {event} merged into the open room of event {room.event} "
                  f"(kind {kind}, league {league}, {len(room.players)} player(s); issue #280)", flush=True)
        if c.room is not room:
            if c.room and not c.room.lobby:
                self.leave(c.room, addr, "joined a public room")
            c.room = room
            if addr not in room.players:        # never twice (v0.14, #143 8.3)
                room.players.append(addr)
        return self.fill(room, addr)

    def intro_done(self, addr, room):
        """When every phone of the room still connected has sent 10, the
        launch time to each (once): reliable 61, to addr returned, the
        others to pending."""
        room.intro.add(addr)
        if room.intro_at is None:
            room.intro_at = time.monotonic()        # v0.37 (#891): the grid timeout runs from here
        out = []
        for a, d in self.countdown(room):
            if a == addr:
                out.append(d)
            else:
                self.pending.append((a, d))
        return out

    def countdown(self, room):
        """(addr, 61) for each phone of the room once all still connected
        are done with the intro; [] before that or when already sent."""
        live = self.live(room)
        if room.launch is not None or not live or not set(live) <= room.intro:
            return []
        room.launch = int(time.time() * 1000) + self.countdown_ms
        msg = set_countdown(room.launch)
        if self.replays:
            self.replays.record(room, 0xFF, REPLAY_LAUNCH, msg[1:])
        return [p for a in live for p in self.sends(a, msg)]

    def grid_timeout_due(self, room, now_m):
        """v0.37 (#891): the live phones of a started room still without
        the launch whose 10 has not come --grid-timeout s after the room's
        first; [] when off, not due or nobody is missing."""
        if (not self.grid_timeout or not room.started or room.launch is not None or room.intro_at is None
                or now_m - room.intro_at < self.grid_timeout):
            return []
        return [a for a in self.live(room) if a not in room.intro]

    def grid_drop(self, room, addr, why, member=None):
        """v0.37 (#891): addr (in a started room, before the launch) will
        never start: every other live phone gets, reliable, from its slot's
        address, a 15 (left) and a 14 with no time, so its own countdown
        check (0xbaed1c) and later its forfeit end (0x10045b8) don't wait on
        that slot; a "noshow" line goes to --laps-file. The caller marks it
        gone. Logged once per phone."""
        if addr in room.noshow or addr not in room.players:
            return
        room.noshow.add(addr)
        room.left.add(addr)                         # nothing more from it is relayed or recorded
        room.done.add(addr)                         # not still racing for finish_release
        slot = room.players.index(addr)
        others = [a for a in self.live(room) if a != addr]
        src = bytes([MSG_FORWARD]) + address(f"10.0.0.{slot + 1}", SLOT_PORT)
        for a in others:
            self.pending += self.sends(a, src + struct.pack("<BI", MSG_LEFT, slot))
            self.pending += self.sends(a, src + struct.pack("<BIII", MSG_FINISHED, slot, NO_TIME, NO_TIME))
        if member is not None and 0 <= member < UID_NO_MEMBER:
            self.lap_line(room, member, slot, {"msg": "noshow", "why": why})
        print(f"[----] OMP grid: slot {slot} ({addr[0]}:{addr[1]}"
              + (f", member {member}" if member is not None else "") + f") {why}; dropped, sent the "
              f"{len(others)} other phone(s) its slot as left (v0.37, #891)", flush=True)

    def members_of(self, room):
        """{addr: member id} of the room's phones still connected."""
        return {a: self.conns[a].member for a in room.players if a in self.conns}

    def relay(self, addr, c, pay, reliable, seq=None):
        """Message 55 with pay to every other phone of the room, once its
        roster is out: 37 + the sender's slot address (10.0.0.N:60001, as in
        the roster) + pay; to self.pending. seq: the Data packet's sequence
        (v0.66, position stats)."""
        room = c.room
        if not room or not room.lobby or addr not in room.players or addr in room.gone:
            return
        if RELAYED.get(pay[0]) != len(pay):
            if pay[0] not in SERVER_READS and (pay[0], len(pay)) not in self.dropped:  # print each kind once
                self.dropped.add((pay[0], len(pay)))
                print(f"[----] not relayed: msg {pay[0]} of {len(pay)} bytes (not a known race "
                      "message of that size)", flush=True)
            return
        slot = room.players.index(addr)
        if self.drop_left and addr in room.left:    # v0.34 (#774): left already
            if ("left", addr) not in room.flagged:  # print once per phone
                room.flagged.add(("left", addr))
                print(f"[----] not relayed: msg {pay[0]} from {addr[0]}:{addr[1]} (slot {slot}) after it left; "
                      "nothing more from it is relayed or recorded (v0.34, #774)", flush=True)
            return
        why = self.relay_problem(room, addr, slot, pay)
        if why:
            if (pay[0], addr) not in room.flagged:  # print once per message type and phone
                room.flagged.add((pay[0], addr))
                print(f"[----] not relayed: msg {pay[0]} from {addr[0]}:{addr[1]} (slot {slot}): {why}",
                      flush=True)
            return
        second = int(time.monotonic())
        if c.window != second:
            c.window, c.relayed = second, 0
        c.relayed += 1
        timed = False
        if pay[0] == MSG_POSITION and not reliable:
            timed = self.pos_count(room, addr, seq, c.relayed > self.relay_rate)
        if c.relayed > self.relay_rate:
            return
        if pay[0] in (MSG_LAP_COUNT, MSG_FINISHED):    # v0.55: after the rate check (was before it)
            self.record_lap(room, c, slot, pay)
        elif pay[0] == MSG_PENALTY and room.session_phase in RUN_KINDS:     # v0.62 (#1524 S4)
            self.record_lap(room, c, slot, pay)
        if self.replays and pay[0] in REPLAY_KINDS:
            self.replays.record(room, slot, pay[0], pay[1:])
        fwd = bytes([MSG_FORWARD]) + address(f"10.0.0.{slot + 1}", SLOT_PORT) + pay
        for a in self.live(room):
            if a != addr:
                self.pending += self.sends(a, fwd) if reliable else [(a, self.unreliable(a, fwd))]
                if timed and self.rx_at is not None:        # v0.69: once, if a copy is pending
                    self.pos_wait.append((room, self.rx_at, self.rx_wait))
                    timed = False
        if pay[0] == MSG_LEFT:
            self.quit_release(room, addr, slot)     # v0.36 (#870): before room.left / room.done change
            room.left.add(addr)                     # v0.34 (#774): its later messages are dropped
        self.finish_release(room, addr, slot, pay)
        if addr in room.done and pay[0] in (MSG_FINISHED, MSG_LEFT):
            self.pos_report(room, addr, c.member, "left" if pay[0] == MSG_LEFT else "finished")

    def pos_count(self, room, addr, seq, capped, now=None, unix_ms=None):
        """v0.66 (#1638): count a position from addr once the room's launch
        time has passed, until its line is printed."""
        unix_ms = time.time() * 1000 if unix_ms is None else unix_ms
        if room.launch is None or unix_ms < room.launch or addr in room.pos_done:
            return False
        st = room.pos.get(addr)
        if st is None:
            st = room.pos[addr] = PosStats()
        st.add(time.monotonic() if now is None else now, seq, capped)
        return not capped                           # v0.69: relayed, so timed

    def pos_sent(self, now=None):
        """v0.69 (#1638): serve() sent what tick() gave: the relay delay of
        each position in self.pos_wait goes to its room."""
        now = time.monotonic() if now is None else now
        for room, at, wait in self.pos_wait:
            room.lat.add(max(0.0, now - at), wait)
        self.pos_wait = []

    def pos_report(self, room, addr, member, why):
        """v0.66 (#1638): addr's "OMP positions:" line, once per race, for a
        room that launched. No IP."""
        if room.launch is None or addr in room.pos_done or addr not in room.players:
            return
        room.pos_done.add(addr)
        st = room.pos.pop(addr, None) or PosStats()
        where = self.room_label(room) if (room.custom is not None or room.private) \
            else f"room event {room.event} league {room.league}"
        print(f"[----] {stamp()} OMP positions: {where} slot {room.players.index(addr)} member {member} "
              f"({why}): {st.line()}", flush=True)
        if not room.lat.done and all(a in room.pos_done for a in room.players):    # v0.69
            room.lat.done = True
            print(f"[----] {stamp()} OMP relay delay: {where}, {len(room.players)} phones: {room.lat.line()}",
                  flush=True)

    def quit_release(self, room, addr, slot):
        """v0.36 (#870): after relaying addr's 15 (left), send every other
        live phone a 14 for addr's slot with no time, so its race-end wait
        (every slot finished, left or disconnected) can end: the quitter's
        own 14 is dropped since v0.34. Nothing when addr already finished
        (a real 14: its time stays) or already left, with drop_left off
        (its own 14 is relayed) or release off."""
        if not self.drop_left or not self.release or addr in room.left or addr in room.done:
            return
        others = [a for a in self.live(room) if a != addr]
        if not others:
            return
        fwd = bytes([MSG_FORWARD]) + address(f"10.0.0.{slot + 1}", SLOT_PORT) \
            + struct.pack("<BIII", MSG_FINISHED, slot, NO_TIME, NO_TIME)
        for a in others:
            self.pending += self.sends(a, fwd)
        print(f"[----] OMP quit: slot {slot} ({addr[0]}:{addr[1]}) left; sent the {len(others)} other phone(s) "
              "its slot as finished with no time (v0.36, #870)", flush=True)

    def finish_release(self, room, addr, slot, pay):
        """v0.30 (#359): after a real 14 (finished: a time other than 0 and
        -1) from addr, send addr alone a 14 with no time for every other
        player of the room still racing, so its race-end wait ends. A 15
        (left) or a real 14 marks the sender done; a quitter's 14 (time 0)
        does neither."""
        if pay[0] == MSG_LEFT:
            room.done.add(addr)
            return
        if pay[0] != MSG_FINISHED or struct.unpack_from("<I", pay, 5)[0] in (0, NO_TIME):
            return
        room.done.add(addr)
        if not self.release:
            return
        racing = [i for i, a in enumerate(room.players)
                  if a != addr and a not in room.done and a not in room.gone]
        for i in racing:
            msg = struct.pack("<BIII", MSG_FINISHED, i, NO_TIME, NO_TIME)
            self.pending += self.sends(addr, bytes([MSG_FORWARD]) + address(f"10.0.0.{i + 1}", SLOT_PORT) + msg)
        if racing:
            print(f"[----] OMP race end: slot {slot} ({addr[0]}:{addr[1]}) finished; sent it slot(s) "
                  f"{', '.join(map(str, racing))} as finished with no time (still racing), v0.30", flush=True)

    def record_lap(self, room, c, slot, pay, now=None):
        """v0.31 (#638 S1): append a 54 or the sender's own 14 to
        --laps-file, one JSON line: {"room", "launch" (61's Unix ms, null
        before it), "members" (the room's member ids), "member" (the
        sender's), "slot", "t" (receive Unix ms), "msg", then 54: "laps"
        (i16), "best_ms"; 14: "race_ms", "best_ms" (-1 = none, as sent)}.
        Nothing for a phone without a member id or a 14 about another slot.
        A write error is printed once, never fatal."""
        m = c.member
        if not self.laps_path or m is None or not 0 <= m < UID_NO_MEMBER or room.detached \
                or (room.custom and not self.club_round(room) and not self.session_room(room)):
            return                                  # v0.32 (#689): no lap rows for selector rooms; v0.52: club rooms
                                                    # v0.62 (#1524): and session rooms
        if pay[0] == MSG_PENALTY:                   # v0.62 (#1524 S4): a run's penalty
            on, ms = struct.unpack_from("<BI", pay, 1)
            fields = {"on": on, "ms": ms}
        elif pay[0] == MSG_LAP_COUNT:
            laps, best = struct.unpack_from("<hI", pay, 1)
            fields = {"laps": laps, "best_ms": best}
        else:
            who, race, best = struct.unpack_from("<III", pay, 1)
            if who != slot:
                return
            fields = {"race_ms": race, "best_ms": best}
        self.lap_line(room, m, slot, dict(msg=pay[0], **fields), now)

    def lap_line(self, room, member, slot, fields, now=None):
        """One --laps-file line (v0.31; v0.37: also "noshow" lines, and
        "members" from the roster sent in 8, else the phones connected)."""
        if not self.laps_path or room.detached or (room.custom and not self.club_round(room)
                                                   and not self.session_room(room)):
            return                                  # v0.43 (#1109): no custom rooms; v0.52 (#1269): but club rounds
                                                    # v0.62 (#1524): and session rooms
        if getattr(room, "lap_id", None) is None:
            self.lap_rooms += 1
            room.lap_id = f"{int(time.time())}-{self.lap_rooms}"
        members = getattr(room, "members", None)
        if members is None:
            members = sorted({m for m in self.members_of(room).values()
                              if m is not None and 0 <= m < UID_NO_MEMBER})
        row = dict(room=room.lap_id, launch=room.launch, members=members, member=member, slot=slot,
                   t=int((time.time() if now is None else now) * 1000), **fields)
        if room.custom is not None and room.session_phase not in RUN_KINDS and self.club_round(room):
            row["round"] = room.custom              # v0.52 (#1269): a club round's rows name the round
        if room.custom is not None and self.session_room(room):     # v0.62 (#1524)
            row["session"], row["phase"] = room.custom, room.session_phase
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.laps_path)), exist_ok=True)
            with open(self.laps_path, "a") as f:
                f.write(json.dumps(row, separators=(",", ":")) + "\n")
        except OSError as e:
            if not self.laps_error:
                self.laps_error = True
                print(f"[----] could not write {self.laps_path}: {e}", flush=True)

    def relay_problem(self, room, addr, slot, pay):
        """v0.22 (issue #143 item 5): why a race message of the right type
        and size must not be relayed, or None. Only fields whose meaning is
        known are checked: 9 FINISHED_LEVEL_LOADING carries the sender's
        slot (u32), 57 GAME_PLAYER_PENALISED an on/off byte. 35
        GAME_PLAYER_DISCONNECTED naming another slot is only logged (once
        per room and phone) until an in-game test shows phones never do
        that (issue #259); 12, 14 and 54 are not decoded."""
        t = pay[0]
        if t == 9 and struct.unpack_from("<I", pay, 1)[0] != slot:
            return f"slot {struct.unpack_from('<I', pay, 1)[0]}, not the sender's {slot}"
        if t == 57 and pay[1] > 1:
            return f"on/off byte {pay[1]}"
        if t == 35 and pay[1:7] != address(f"10.0.0.{slot + 1}", SLOT_PORT) and (35, addr) not in room.flagged:
            room.flagged.add((35, addr))
            ip, port = struct.unpack_from("<IH", pay, 1)
            print(f"[----] relayed: msg 35 from {addr[0]}:{addr[1]} (slot {slot}) names "
                  f"{socket.inet_ntoa(struct.pack('>I', ip))}:{port}, not its own slot (log only, "
                  "issue #143 item 5)", flush=True)
        return None

    def player(self, addr, slot, taken=()):
        """(name, car, unique id) of a phone in the roster; the unique id is
        its member id (not verified, see above), else UID_NO_MEMBER + slot +
        1. A member id in taken (already in the room) or in the no-member
        range counts as none (v0.11), so no two slots share an id."""
        c = self.conns[addr]
        member = c.member if c.member is not None and c.member < UID_NO_MEMBER and c.member not in taken else None
        name = clean_name(self.names.name(member) if member is not None else None) or c.name or "Guest"
        return name, c.car, member if member is not None else UID_NO_MEMBER + slot + 1

    def roster(self, room, msg):
        """(addr, datagram) of message 6 or 8 for every phone in room."""
        players = []
        for i, a in enumerate(room.players):
            players.append(self.player(a, i, {uid for _, _, uid in players}))
        classes = None
        if self.classes is not None and not room.private and not room.detached:     # v0.35 (#327)
            classes, names = self.classes.of([car for _, car, _ in players])
            if classes is not None and msg == MSG_LOBBY_SETTINGS:
                print(f"[----] OMP room classes (bit 11): "
                      + ", ".join(f"slot {i} {names[n - 1] if 0 < n <= len(names) else n}"
                                  for i, n in enumerate(classes)), flush=True)
        before = len(lobby_record(msg, players, 0, classes))
        if before > ROSTER_MAX and not self.split_room(room.players):     # v0.56 (#1112): a late name
            players, cut = fit_roster(msg, players, classes)
            if not room.trimmed:
                room.trimmed = True
                print(f"[----] OMP {self.room_name(room)}: roster {before}/{ROSTER_MAX} bytes, longest names "
                      f"shortened by {cut} character(s) to {len(lobby_record(msg, players, 0, classes))} bytes",
                      flush=True)
        return [p for i, a in enumerate(room.players) for p in self.sends(a, lobby_record(msg, players, i, classes))]

    def room_classes(self, room):
        """v0.56 (#1112): whether room could get bit 11, as roster() decides."""
        return self.classes is not None and not room.private and not room.detached

    def roster_size(self, room, addrs=None, classes=None):
        """v0.56 (#1112): roster_bytes() of room (or of addrs seated in it),
        names as player() gives them now; classes None = room_classes()."""
        players = []
        for i, a in enumerate(room.players if addrs is None else addrs):
            taken = {uid for _, _, uid in players}
            players.append(self.player(a, i, taken) if a in self.conns else ("Guest", None, UID_NO_MEMBER + i + 1))
        return roster_bytes([n for n, _, _ in players], self.room_classes(room) if classes is None else classes)

    def roster_over(self, room, addr):
        """v0.56 (#1112): the roster size with addr seated in room when that
        is over ROSTER_MAX, else 0 (also 0 when addr is in it already)."""
        if addr in room.players or self.split_room(room.players + [addr]):    # v0.57: split: no budget
            return 0
        size = self.roster_size(room, room.players + [addr])
        return size if size > ROSTER_MAX else 0

    def room_name(self, room):
        """v0.56: a room of any kind, for the log."""
        if room.private:
            return self.room_label(room)
        return f"room (event {room.event}, league {room.league})"

    def live(self, room):
        """The room's phones still connected and not gone (v0.14)."""
        return [a for a in room.players if a in self.conns and a not in room.gone]

    def find_room(self, kind, event, league=1):
        """The open room for (kind, event, league); else (v0.19, #280) an
        open room of the same league whose event has the same race slot
        (v0.45, #1198: omp_base, any league part 0..3; v0.19-v0.44: event
        - 1 or + 1), the fullest first; None if none."""
        room = self.rooms.get((kind, event, league))
        if room is not None or not omp_event(event):    # selector / detached rooms: exactly their event (v0.26, v0.32)
            return room
        base = omp_base(event)
        near = [r for r in (self.rooms.get((kind, base + p, league)) for p in OMP_EVENT_PARTS if base + p != event)
                if r]
        return max(near, key=lambda r: len(r.players)) if near else None

    def leave(self, room, addr, why=None, member=None):
        """A phone leaves a room still filling: below --min-players the
        --fill-time wait stops; an empty room is deleted. v0.67 (#1227):
        leaving a custom room is logged with why (and member, for a phone
        whose connection is already gone)."""
        if room.custom is not None:                 # v0.43 (#1109): no owner; the room stays open
            if addr in room.players:
                room.players.remove(addr)
                self.custom_dirty = True
                if member is None and addr in self.conns:
                    member = self.conns[addr].member
                print(f"[----] {stamp()} OMP {self.room_label(room)}: member {member} left: {why or 'left'} "
                      f"({len(room.players)}/{room.size})", flush=True)
            return
        if room.private:                            # v0.24 (#427)
            if addr == room.owner_addr:
                if addr in room.players:
                    room.players.remove(addr)
                self.close_private(room, "the host left")
            elif addr in room.players:
                room.players.remove(addr)
                self.save_private()
            return
        if addr in room.players:
            room.players.remove(addr)
        if len(room.players) < self.min_players:
            room.fill_at = None
        if not room.players and self.rooms.get((room.kind, room.event, room.league)) is room:
            del self.rooms[(room.kind, room.event, room.league)]

    def room_max(self, room):
        """Players a public room locks at: --max-players, or for a Race
        Selector P2P room whose event decodes, at most its track's grid seats
        (v0.42, #1112; never below --min-players)."""
        choice = selector_choice(room.event) if room.event < 0 else None
        if choice is None:
            return self.max_players
        return max(self.min_players, min(self.max_players, GRID_SEATS.get(choice[0], ROOM_MAX)))

    def fill(self, room, addr, now=None):
        """A phone joined: lock the room at --max-players (v0.42: room_max), or at
        --min-players when there is no --fill-time; else start the
        --fill-time wait (tick() locks the room when it runs out)."""
        n = len(room.players)
        if room.custom is not None and room.session_phase in RUN_KINDS:     # v0.62 (#1524): a run
            return self.run_fill(room, addr)
        if room.custom is not None and self.custom_entry(room).get("start") is not None:
            return []                               # v0.43 (#1109): a scheduled room starts at "start" (tick)
        if room.private:                            # v0.24 (#427): wait for every invited phone
            if room.lobby or n < room.size:
                return []
            carless = [self.conns[a].member for a in room.players
                       if a in self.conns and self.conns[a].car is None]
            if carless:                             # v0.27 (#427): and for every car
                if carless != room.waiting_cars:
                    room.waiting_cars = carless
                    print(f"[----] {stamp()} OMP {self.room_label(room)}: full, waiting for a car from member(s) "
                          f"{', '.join(str(m) for m in carless)}", flush=True)
                return []
            return self.lock(room, addr)
        if room.lobby or n < self.min_players:
            return []
        if n < self.room_max(room) and self.fill_s > 0:
            if room.fill_at is None:
                room.fill_at = (time.monotonic() if now is None else now) + self.fill_s
            return []
        return self.lock(room, addr)

    def merge_partner(self, room):
        """v0.46 (#1212): the filling room to join to `room` as it locks, or
        None. Only for a public OMP room whose league is in one of the
        --classes window's "merge" pairs: the other league's open room of
        the same race slot, when both rooms have --min-players live phones
        and together fit --max-players and (v0.56, #1112) ROSTER_MAX. Never without the finisher release
        (--no-finish-release): a finisher of one class would wait for the
        other class."""
        if room.private or room.custom is not None or room.detached or self.classes is None:
            return None
        pair = next((p for p in self.classes.pairs() if room.league in p), None)
        if pair is None:
            return None
        other = pair[1] if pair[0] == room.league else pair[0]
        partner = self.find_room(room.kind, room.event, other)
        if (partner is None or partner is room or partner.lobby or partner.private or partner.custom is not None
                or len(self.live(room)) < self.min_players or len(self.live(partner)) < self.min_players):
            return None
        why = ""
        if not self.release:
            why = "the finisher release is off (--no-finish-release)"
        elif len(room.players) + len(partner.players) > self.max_players:
            why = (f"{len(room.players)} + {len(partner.players)} phones are over --max-players "
                   f"{self.max_players}")
        else:                                       # v0.56 (#1112): the merged roster, bit 11 included
            merged = room.players + [a for a in partner.players if a not in room.players]
            size = 0 if self.split_room(merged) else self.roster_size(room, merged, True)    # v0.57
            if size > ROSTER_MAX:
                why = (f"{len(room.players)} + {len(partner.players)} phones are over the roster bytes "
                       f"({size}/{ROSTER_MAX})")
        if why:
            print(f"[----] OMP rooms of leagues {room.league} and {other} (event {room.event}) not joined: {why}",
                  flush=True)
            return None
        return partner

    def merge_rooms(self, room, partner):
        """v0.46 (#1212): join `partner` (still filling) to `room` as it
        locks: one room, one roster. Slot order = grid order (slot + 1):
        by class number (1 first: the --classes file lists the faster class
        first), a car in no class last, join order within a class; with no
        class for any car, room's phones first."""
        self.rooms.pop((partner.kind, partner.event, partner.league), None)
        players = room.players + [a for a in partner.players if a not in room.players]
        for a in partner.players:
            if a in self.conns:
                self.conns[a].room = room
        nums, _names = self.classes.of([self.conns[a].car if a in self.conns else None for a in players])
        if nums is not None:
            order = sorted(range(len(players)), key=lambda i: (nums[i] == 0, nums[i], i))
            players = [players[i] for i in order]
        print(f"[----] OMP rooms joined (v0.46, #1212): league {room.league} (event {room.event}, "
              f"{len(room.players)} phone(s)) + league {partner.league} (event {partner.event}, "
              f"{len(partner.players)} phone(s)) = one room of {len(players)}", flush=True)
        room.players, room.merged = players, partner.league
        partner.players, partner.fill_at = [], None

    def lock(self, room, addr=None):
        """The roster to every phone (the one in addr returned, the others
        to pending) and the race start timer; the next phone gets a new
        room. v0.46 (#1212): a paired league's ready room is joined first
        (merge_partner)."""
        partner = self.merge_partner(room)
        if partner is not None:
            self.merge_rooms(room, partner)
        room.lobby = True
        room.start_at = time.monotonic() + self.start_delay
        if room.custom is not None:                 # v0.43 (#1109): no more joins; an overflow room takes them
            room.custom_state, room.custom_at = "started", int(time.time())
            self.custom_dirty = True
            print(f"[----] {stamp()} OMP {self.room_label(room)} started with {len(room.players)} phone(s): "
                  f"roster sent, roster {self.roster_size(room)}/{ROSTER_MAX} bytes", flush=True)
        elif room.private:                          # v0.24 (#427): no more joins
            self.private.pop(room.room_id, None)
            print(f"[----] OMP invite room {room.room_id} full ({len(room.players)}): roster sent, "
                  f"roster {self.roster_size(room)}/{ROSTER_MAX} bytes", flush=True)
            self.save_private()
        else:
            del self.rooms[(room.kind, room.event, room.league)]     # the next phone gets a new room
            print(f"[----] OMP {self.room_name(room)} locked at {len(room.players)}: "
                  f"roster {self.roster_size(room)}/{ROSTER_MAX} bytes", flush=True)     # v0.56 (#1112)
            if room.detached:
                self.save_selector(room)            # v0.26 (#469), v0.32 (#689): for rr3_cc_server.py's StartMatch
            else:
                self.drop_selector(room)            # v0.32 (#689): its members race OMP now
        out = []
        for a, d in self.roster(room, MSG_LOBBY_SETTINGS):
            if a == addr:
                out.append(d)
            else:
                self.pending.append((a, d))
        return out

    def tick(self, now=None, unix=None):
        """(addr, datagram) due now: other phones' messages, race starts,
        resends. unix: the wall clock for custom rooms (tests)."""
        now_m = time.monotonic() if now is None else now
        for addr in [a for a, c in self.conns.items() if now_m - c.last > self.idle_s]:
            self.forget(addr, why=f"silent for {self.idle_s:g} s")
        for addr, c in [(a, c) for a, c in self.conns.items() if c.held and now_m >= c.held[2]]:
            kind, event, _deadline = c.held          # no 29 in time (v0.23): league 1
            c.held = None
            print(f"[----] OMP join from {addr[0]}:{addr[1]} without a member id after {JOIN_HOLD_S:g} s: "
                  "league 1", flush=True)
            self.pending += self.join(addr, c, kind, event)
        for room in [r for r in self.rooms.values() if r.fill_at is not None and now_m >= r.fill_at]:
            if self.rooms.get((room.kind, room.event, room.league)) is room:    # v0.46: not joined to another just now
                self.pending += self.lock(room)
        for room in [r for r in self.private.values() if now_m - r.created >= self.private_ttl]:
            self.close_private(room, f"not full after {self.private_ttl:g} s")
        if self.invites:                            # v0.38 (#1072): the host's Cancel room on the site
            for room in [r for r in self.private.values() if self.invites.cancelled(r.room_id)]:
                self.close_private(room, "the host cancelled on the site")
        for addr in [a for a, (_c, at) in self.aborted.items() if now_m - at > RECONNECT_S]:
            del self.aborted[addr]
        if self.custom_rooms is not None or self.custom:    # v0.43 (#1109)
            self.custom_tick(time.time() if unix is None else unix)
        out, self.pending = self.pending, []
        for room in {id(c.room): c.room for c in self.conns.values() if c.room}.values():
            if room.lobby and not room.started and now_m >= room.start_at:
                room.started = True
                room.players = self.live(room)
                room.members = sorted({m for m in self.members_of(room).values()        # v0.37 (#891)
                                       if m is not None and 0 <= m < UID_NO_MEMBER})
                if room.players:
                    out += self.roster(room, MSG_START_RACE)
                    if self.replays and self.replayable(room):
                        self.start_replay(room)
        for room in {id(c.room): c.room for c in self.conns.values() if c.room}.values():
            missing = self.grid_timeout_due(room, now_m)        # v0.37 (#891)
            for addr in missing:
                c = self.conns.get(addr)
                self.grid_drop(room, addr, f"not loaded after {self.grid_timeout:g} s", c.member if c else None)
                room.gone.add(addr)
                if c is not None:
                    self.pending.append((addr, struct.pack("<BII", ABORT, ABORT_DISCONNECT, c.id)))
                    self.conns.pop(addr, None)
            if missing:
                self.pending += self.countdown(room)
                out += self.pending
                self.pending = []
        if self.replays:
            self.replays.tick(self.race_over, now_m)
        if self.status_path and now_m >= self.status_at:
            self.status_at = now_m + STATUS_S
            self.save_status(now_m)
        return out + self.resends(now)

    def replayable(self, room):
        """v0.33 (#691, Tom 2026-11-12: OMP only for now): a public OMP
        room; not detached (selector) ones. v0.52 (#1269): and club rounds
        (admins judge incidents with them). v0.59 (#1565 part 3, Tom
        2026-12-09): and private (invite) rooms, marked "private" in the
        header (CC leaves them out of its public list). v0.64 (#1565, Tom
        2026-12-10): and every custom room (private, so marked the same),
        not only club rounds; a session's Practice and Qualy runs never."""
        if room.custom is not None:
            return room.session_phase not in RUN_KINDS     # v0.62: runs never; v0.64: any custom room
        return room.private or not room.detached

    def session_room(self, room):
        """v0.62 (#1524): a room of a session entry (any phase)."""
        return room.custom is not None and self.session(self.custom_entry(room))

    @staticmethod
    def room_laps(room, e):
        """v0.62 (#1524): a run's laps (its phase's), else the entry's."""
        ph = next((x for x in e.get("phases") or [] if x["kind"] == room.session_phase), None)
        return ph["laps"] if ph else e["laps"]

    def club_round(self, room):
        """v0.52 (#1269): True for a room of a club round (an entry with
        "round", rr3_custom_rooms.py v1.5)."""
        return room.custom is not None and bool(self.custom_entry(room).get("round"))

    def start_replay(self, room):
        """Open the race file with the roster as sent in 8 (the roster's
        names, cars and member ids; slot ids are no member)."""
        players = []
        for i, a in enumerate(room.players):
            name, car, uid = self.player(a, i, {u for _, _, u in players})
            players.append((name, car, uid))
        players = [(n, car, u if u < UID_NO_MEMBER else None) for n, car, u in players]
        rid = self.replays.start(room, players, round_id=room.custom if self.club_round(room) else None)
        if rid:
            print(f"[----] replay {rid}: recording {'private ' if room.private else ''}OMP race "
                  f"(event {room.event}, {len(players)} player(s))", flush=True)

    def race_over(self, room):
        """Every slot finished (a real 14), left (15), disconnected or
        gone."""
        return all(a in room.done or a in room.gone or a not in self.conns for a in room.players)

    def open_rooms(self):
        """Every room with a phone in it (v0.28, #542): the public rooms
        still filling, the private ones, and the locked or started rooms,
        which are in neither dict and only reachable from the phones."""
        rooms = {id(r): r for r in list(self.rooms.values()) + list(self.private.values())}
        for c in self.conns.values():
            if c.room is not None:
                rooms.setdefault(id(c.room), c.room)
        return [r for r in rooms.values() if self.live(r) and not r.detached]   # v0.32 (#689): no selector rooms

    def status(self, now=None):
        """--status-file's contents (v0.28, #374, #542): counts and one
        entry per open room. Member ids by the roster's rule (player()): an
        id already in the room or in the no-member range is left out. No
        names, addresses, connection ids or tracks."""
        now_m = time.monotonic() if now is None else now
        rooms, searching = [], sum(1 for c in self.conns.values() if c.held and omp_event(c.held[1]))
        custom = {"rooms": 0, "players": 0}
        for r in self.open_rooms():
            live = self.live(r)
            if r.custom is not None:                # v0.43 (#1109): counted apart, never in the counts
                custom["rooms"] += 1
                custom["players"] += len(live)
                continue
            members = []
            for a in live:
                m = self.conns[a].member
                if m is not None and 0 <= m < UID_NO_MEMBER and m not in members:
                    members.append(m)
            state = "started" if r.started else "locked" if r.lobby else "filling"
            if state == "filling":
                searching += len(live)
            created = r.created if r.created is not None else now_m
            rooms.append({"state": state, "private": bool(r.private or r.event < 0), "league": r.league,
                          "players": len(live), "max": r.size if r.private else self.max_players,
                          "seconds": max(0, int(now_m - created)), "members": members,
                          **({"merged": r.merged} if r.merged else {})})         # v0.46 (#1212)
        rooms.sort(key=lambda x: -x["seconds"])
        return {"version": VERSION, "updated": int(time.time()), "rooms": len(rooms),
                "in_rooms": sum(x["players"] for x in rooms), "searching": searching, "room_list": rooms,
                "custom": custom}

    def save_status(self, now=None):
        """Write --status-file atomically (temp file, then rename); a write
        error is printed, never fatal."""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.status_path)), exist_ok=True)
            tmp = self.status_path + ".tmp"
            with open(tmp, "w") as f:
                json.dump(self.status(now), f, indent=1, sort_keys=True)
            os.replace(tmp, self.status_path)
        except OSError as e:
            print(f"[----] could not write {self.status_path}: {e}", flush=True)

    def resends(self, now=None):
        """(addr, datagram) for every unacked Data packet due again."""
        now = time.monotonic() if now is None else now
        out = []
        for addr, c in self.conns.items():
            for seq, u in list(c.unacked.items()):
                if now - u[1] >= RESEND_S:
                    if u[2] >= RESEND_MAX:
                        del c.unacked[seq]
                        continue
                    u[1], u[2] = now, u[2] + 1
                    out.append((addr, u[0]))
        return out


def line(n, now, port, way, addr, data):
    """One printed line per datagram."""
    p = decode(data)
    return (f"[{n:04d}] {now[11:]} :{port} {way} {addr[0]}:{addr[1]} {len(data)} bytes {p['name']} "
            f"{describe(p)}").rstrip()


def save(outdir, n, now, port, way, addr, data):
    """Write a received datagram and the log line of every datagram."""
    if way == "in":
        with open(os.path.join(outdir, f"{n:04d}-{port}-{addr[0]}-{addr[1]}.bin"), "wb") as f:
            f.write(data)
    with open(os.path.join(outdir, "log.txt"), "a") as f:
        f.write(f"{now} :{port} {way} {addr[0]}:{addr[1]} {len(data)} {data.hex()}\n")


QUIET_TYPES = (DATA_ACK, PING, PING_ACK, CLOCK_SYNC, CLOCK_SYNC_ACK)   # v0.55: not printed in summary mode
QUIET_MSGS = (12, MSG_FORWARD)          # v0.55: Data carrying a position (12) or a forward (55), likewise


def quiet_kind(d):
    """v0.55: the label a datagram is counted under by --datagram-log
    summary ("msg 12", "DATA_ACK", ...), or None when it is printed."""
    if not d:
        return None
    t = d[0]
    if t in QUIET_TYPES:
        return NAMES[t] if t < len(NAMES) else f"type {t}"
    if t == DATA and len(d) > 10 and d[10] in QUIET_MSGS:
        return f"msg {d[10]}"
    if t == DATA and len(d) == 10:
        return "Data (keep-alive)"                  # empty Data, every ~2 s per phone
    return None


def serve(socks, outdir, limit=None, linger=0.0, datagram_log=None):
    """socks: [(socket, Server)]. Receive, log and answer datagrams until
    Ctrl+C (or, for tests, `limit` received datagrams and then `linger`
    seconds more); resend our unacked Data packets. Returns how many
    datagrams were received. datagram_log (v0.55): "all" prints every
    datagram, "summary" (DATAGRAM_LOG's default) counts the quiet ones
    (quiet_kind) in a "datagrams:" line every IGNORED_SUMMARY_S per port."""
    summary = (datagram_log or DATAGRAM_LOG[0]) == "summary"
    quiet = {}                                      # v0.55: port -> {(way, label): count}
    n = got = 0
    by_fd = {s.fileno(): (s, srv) for s, srv in socks}
    ignored, ignored_from, summary_at = 0, set(), time.monotonic() + IGNORED_SUMMARY_S
    ignored_sample = None                           # v0.24 (#427): one ignored datagram, shown in the summary
    blocked, blocked_from = 0, set()

    def emit(s, srv, way, addr, d):
        nonlocal n
        n += 1
        now = datetime.datetime.now().isoformat(timespec="milliseconds")
        port = s.getsockname()[1]
        if way == "out":
            s.sendto(d, addr)
        if outdir:
            save(outdir, n, now, port, way, addr, d)
        label = quiet_kind(d) if summary else None
        if label is not None:                       # v0.55: counted, not printed
            q = quiet.setdefault(port, {})
            q[(way, label)] = q.get((way, label), 0) + 1
            return
        print(line(n, now, port, "<-" if way == "in" else "->", addr, d), flush=True)

    def quiet_lines():
        for port, q in sorted(quiet.items()):
            if q:
                ins = sum(v for (w, _l), v in q.items() if w == "in")
                print(f"[----] {stamp()} datagrams :{port} not printed (--datagram-log summary): {ins} in, "
                      f"{sum(q.values()) - ins} out ("
                      + ", ".join(f"{'<-' if w == 'in' else '->'} {lb} {v}" for (w, lb), v in sorted(q.items()))
                      + ")", flush=True)
        quiet.clear()

    def failed(what, e):
        # One bad datagram must never stop the server (issue #143).
        print(f"[----] {what} failed, dropped: {type(e).__name__}: {e}", flush=True)

    ts_len = struct.calcsize("@ll")                 # v0.69: struct timespec

    def stamped(s):
        """v0.69 (#1638): ask the kernel for each datagram's arrival time."""
        if SO_TIMESTAMPNS is None or not hasattr(s, "recvmsg"):
            return False
        try:
            s.setsockopt(socket.SOL_SOCKET, SO_TIMESTAMPNS, 1)
            return True
        except OSError:
            return False

    def socket_wait(anc):
        """v0.69: seconds the datagram waited in the socket, or None."""
        for level, kind, d in anc:
            if level == socket.SOL_SOCKET and kind == SO_TIMESTAMPNS and len(d) >= ts_len:
                sec, ns = struct.unpack("@ll", d[:ts_len])
                return max(0.0, time.time() - (sec + ns / 1e9))
        return None

    stamps = {s.fileno(): stamped(s) for s, _ in socks}

    end = None
    while end is None or time.monotonic() < end:
        if limit is not None and got >= limit and end is None:
            end = time.monotonic() + linger
            if not linger:
                break
        ready, _, _ = select.select([s for s, _ in socks], [], [], 0.2)
        for s in ready:
            s, srv = by_fd[s.fileno()]
            try:
                if stamps[s.fileno()]:              # v0.69
                    data, anc, _flags, addr = s.recvmsg(65535, socket.CMSG_SPACE(ts_len))
                else:
                    (data, addr), anc = s.recvfrom(65535), ()
            except OSError as e:                    # e.g. Windows: ICMP port unreachable
                failed("receive", e)
                continue
            got += 1
            srv.rx_at, srv.rx_wait = time.monotonic(), socket_wait(anc)    # v0.69
            try:
                rule = srv.blocked(addr)
                if rule:                            # summed up, never printed one by one (v0.21, #332)
                    srv.answer(data, addr)          # drops the connection, answers nothing
                    blocked += 1
                    blocked_from.add(rule)
                    continue
                known = addr in srv.conns
                replies = srv.answer(data, addr)
                if not (replies or known or addr in srv.conns or srv.record_only):
                    ignored += 1                    # no connection, no answer: summed up (v0.15)
                    ignored_from.add(addr)
                    if ignored_sample is None:
                        ignored_sample = f"{addr[0]}:{addr[1]} {len(data)} bytes: {data[:24].hex(' ')}"
                    continue
                emit(s, srv, "in", addr, data)
                for r in replies:
                    emit(s, srv, "out", addr, r)
            except Exception as e:
                failed(f"datagram from {addr[0]}:{addr[1]}", e)
        for s, srv in socks:
            srv.rx_at = None                        # v0.69: only relay() during answer() is timed
            try:
                for addr, d in srv.tick():
                    emit(s, srv, "out", addr, d)
                srv.pos_sent()                      # v0.69 (#1638): relay delays
                ctl = srv.control_line()            # v0.55
                if ctl:
                    print(ctl, flush=True)
            except Exception as e:
                failed("timers", e)
        if ignored and time.monotonic() >= summary_at:
            print(f"[----] ignored {ignored} datagram(s) from {len(ignored_from)} address(es) "
                  f"with no connection (no answer); e.g. {ignored_sample}", flush=True)
            ignored, ignored_from, ignored_sample = 0, set(), None
        if blocked and time.monotonic() >= summary_at:
            print(f"[----] blocked {blocked} datagram(s) ({', '.join(sorted(blocked_from))})", flush=True)
            blocked, blocked_from = 0, set()
        if time.monotonic() >= summary_at:
            quiet_lines()                           # v0.55
            summary_at = time.monotonic() + IGNORED_SUMMARY_S
    if ignored:
        print(f"[----] ignored {ignored} datagram(s) from {len(ignored_from)} address(es) "
              f"with no connection (no answer); e.g. {ignored_sample}", flush=True)
    if blocked:
        print(f"[----] blocked {blocked} datagram(s) ({', '.join(sorted(blocked_from))})", flush=True)
    quiet_lines()
    return got


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bind", default="0.0.0.0",
                    help="address to listen on (default 0.0.0.0: every network, needed for a phone)")
    ap.add_argument("--port", type=int, default=62000,
                    help="master server UDP port (default 62000, the MP port rr3_repoint.py writes into the "
                         "lib; v0.54, was 60000). A lib not repointed (rr3_omp.py alone, by default) uses the "
                         "game's own 60000: then pass --port 60000")
    ap.add_argument("--game-port", type=int, default=62001,
                    help="game server UDP port, sent to the phone in the server list (default 62001, as "
                         "rr3_repoint.py's; v0.54, was 60001)")
    ap.add_argument("--game-host", help="game server address sent to the phone (default: the address of "
                                        "this PC the phone's packets arrived on)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs-mp"),
                    help="folder for the saved datagrams (default logs-mp/ next to this script)")
    save = ap.add_mutually_exclusive_group()
    save.add_argument("--save", action="store_true",
                      help="save every datagram in --out (they may hold phone ids); for your own tests")
    save.add_argument("--no-save", action="store_true",
                      help="only print, save nothing (the default since v0.5; kept for old command lines)")
    ap.add_argument("--record-only", action="store_true", help="answer nothing (as v0.1)")
    ap.add_argument("--min-players", type=int, default=2,
                    help="players a room needs before the roster is sent (default 2, the game's "
                         "matchmaking_min_players; 1 for a test with one phone)")
    ap.add_argument("--max-players", type=int,
                    help="a room locks at once with this many phones (default: --min-players); "
                         "with --fill-time, rooms can grow up to it; v0.56: a room also locks when the "
                         f"next phone would take its roster over {ROSTER_MAX} bytes")
    ap.add_argument("--split-size", type=int, default=0, metavar="N",
                    help=f"v0.57 (#1112): send a reliable message over N bytes as fmRUDP pieces of N bytes, as "
                         f"the phone does (0 = off, the default; {SPLIT_MAX} = on; {SPLIT_MIN}-{SPLIT_MAX - 1} "
                         "test sizes). A room whose phones all get split messages has no roster byte budget")
    ap.add_argument("--split-members", metavar="ID,ID,...",
                    help="v0.57: with --split-size, split only for these member ids (comma-separated); "
                         "other phones get one piece, as before")
    ap.add_argument("--fill-time", type=float, default=0.0,
                    help="seconds a room with --min-players waits for more phones, up to --max-players, "
                         "before the roster is sent (default 0: lock at --min-players, as v0.12)")
    ap.add_argument("--countdown", type=int, default=5000,
                    help="ms from the last phone's 'finished intro' to the race start (default 5000; "
                         "the lights run the last 3000)")
    ap.add_argument("--grid-timeout", type=float, default=GRID_TIMEOUT_S,
                    help=f"seconds after a room's first 'finished intro' before a phone that hasn't sent one is "
                         f"dropped and the race starts without it (default {GRID_TIMEOUT_S:g}; 0 = wait for ever, "
                         "as v0.36; v0.37, #891)")
    ap.add_argument("--relay-rate", type=int, default=RELAY_RATE,
                    help=f"race messages relayed per second per phone, more are dropped (default {RELAY_RATE})")
    ap.add_argument("--rcvbuf", type=int, default=RCVBUF_BYTES,
                    help=f"receive buffer asked for on both ports, bytes; 0 = the system's (default {RCVBUF_BYTES}, "
                         "v0.70)")
    ap.add_argument("--idle", type=float, default=IDLE_S,
                    help=f"seconds without a datagram before a phone is forgotten (default {IDLE_S:g})")
    ap.add_argument("--max-conns", type=int, default=MAX_CONNS,
                    help=f"connections per port at most; a new Init past it gets no answer (default {MAX_CONNS})")
    ap.add_argument("--max-per-ip", type=int, default=MAX_PER_IP,
                    help=f"connections per source IP at most (default {MAX_PER_IP}; phones behind one router share an IP)")
    ap.add_argument("--datagram-log", choices=("summary", "all"), default=DATAGRAM_LOG[0],
                    help="v0.55: summary (default) prints every datagram except positions (12), forwards (55), "
                         "acks, pings, clock syncs and empty keep-alives, which a \"datagrams:\" line counts every "
                         f"{IGNORED_SUMMARY_S:g} s per port; all prints every datagram (rr3_mp_traffic.py needs it)")
    ap.add_argument("--control-rate", type=int, default=CONTROL_RATE, metavar="N",
                    help=f"v0.55: control messages (4, 19, 29, 36, 39, 48, 59; 25 on the master) of one type one "
                         f"connection may send per {CONTROL_WINDOW_S:g} s (default {CONTROL_RATE}; phones poll 59 "
                         "about once a second; 0 = no limit)")
    ap.add_argument("--control-mode", choices=("log", "enforce", "off"), default="log",
                    help="v0.55: log (default) counts control messages past --control-rate in a \"control:\" line "
                         "once a minute; enforce ignores them (still acked); off checks nothing")
    ap.add_argument("--range-admit-max", type=int, default=RANGE_ADMIT_MAX, metavar="N",
                    help=f"v0.55: distinct IPs one /24 (/64) admit may let in per {RANGE_ADMIT_S // 60} min "
                         f"(default {RANGE_ADMIT_MAX}; 0 = no cap); logged once when reached")
    ap.add_argument("--range-admit-mode", choices=("log", "enforce"), default="log",
                    help="v0.55: log (default) only logs a range past --range-admit-max; enforce refuses its extra IPs")
    ap.add_argument("--no-id-check", action="store_true",
                    help="accept Data, DataAck and Abort whatever connection id they carry (as v0.10)")
    ap.add_argument("--build-allowlist", metavar="FILE",
                    help="on the master port, return a game-server address only for exact PRR build "
                         "labels in this UTF-8 file (one PRR bNN-channel or iOS PRR iNN-channel per line); missing/unknown "
                         "labels are denied; the game port answers an Init only from an IP the "
                         "master allowed in the last 15 minutes (v0.18); reloads about once a second")
    ap.add_argument("--blocklist", metavar="FILE",
                    default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "blocklist.txt"),
                    help="the blocklist rr3_cc_server.py reads (default data/blocklist.txt next to this "
                         "script): ip rules get no answer on either port, member rules are dropped on the "
                         "game port at message 29; `mp member N` / `mp ip …` rules (MP-only, CC ignores them) the "
                         "same way (v0.53); re-read when it changes; a missing file blocks nobody (v0.21)")
    ap.add_argument("--start-delay", type=float, default=5.0,
                    help="seconds between the roster and the race start (default 5)")
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--cars", default=os.path.join(here, "data", "car-index.csv"), metavar="CAR_INDEX_CSV",
                    help="the game's car ids (the repo's tables/car-index.csv): a lobby car not in it "
                         "is sent as no car (v0.22; default data/car-index.csv next to this script; a "
                         "missing file only checks car >= 0)")
    ap.add_argument("--no-cars", action="store_true",
                    help="do not check lobby car ids against a car list (only car >= 0, as v0.21)")
    ap.add_argument("--members", default=os.path.join(here, "data", "rr3-members.json"),
                    help="rr3_cc_server.py's member ids file (default data/rr3-members.json next to this script)")
    ap.add_argument("--usernames", default=os.path.join(here, "data", "rr3-usernames.json"),
                    help="rr3_cc_server.py's usernames file (default data/rr3-usernames.json)")
    ap.add_argument("--names", help="the --names file given to rr3_cc_server.py, if any")
    ap.add_argument("--member-links", default=os.path.join(here, "data", "rr3-member-links.json"),
                    help="rr3_cc_server.py's --member-links file (link groups), only read: a blocklist "
                         "member rule covers the group, names and leagues are the group's, an invite "
                         "admits every phone of an invited group, one phone per group in a room "
                         "(v0.40, #1099; default data/rr3-member-links.json; missing = no groups; "
                         "'off' = never)")
    ap.add_argument("--leagues", default=os.path.join(here, "data", "rr3-omp-leagues.json"),
                    help="rr3_cc_server.py's --omp-leagues file, only read: rooms are split by each "
                         "player's OMP league (v0.23, issue #264; default data/rr3-omp-leagues.json; "
                         "missing = everyone league 1)")
    ap.add_argument("--classes", default=os.path.join(here, "data", "rr3-omp-classes.json"),
                    help="rr3_cc_server.py's --omp-classes file, only read: in a multiclass OMP week, "
                         "messages 6 and 8 carry each slot's class number (flag bit 11; v0.35, #327; "
                         "default data/rr3-omp-classes.json; missing = no classes; 'off' = never)")
    ap.add_argument("--no-leagues", action="store_true",
                    help="one room per event for everyone, no league split (as v0.22)")
    ap.add_argument("--invites", default=os.path.join(here, "data", "rr3-omp-invites.json"),
                    help="who may join each private room, written by rr3_cc_server.py (v0.24, #427; "
                         "default data/rr3-omp-invites.json; missing = the pass key alone admits)")
    ap.add_argument("--private-rooms", default=os.path.join(here, "data", "rr3-omp-private-rooms.json"),
                    help="file this server writes with the open private rooms, for rr3_cc_server.py "
                         "(v0.24, #427; default data/rr3-omp-private-rooms.json)")
    ap.add_argument("--private-ttl", type=float, default=PRIVATE_TTL_S,
                    help=f"seconds a private room waits to be full before it closes (default {PRIVATE_TTL_S})")
    ap.add_argument("--selector-rooms", default=os.path.join(here, "data", "rr3-omp-selector-rooms.json"),
                    help="file this server writes with the locked Race Selector P2P rooms (members, track, "
                         "laps) and, since v0.32 (#689), every other detached (non-OMP event) room, for "
                         "rr3_cc_server.py (v0.26, #469; default data/rr3-omp-selector-rooms.json)")
    ap.add_argument("--custom-rooms", default=os.path.join(here, "data", "rr3-custom-rooms.json"),
                    help="the admin's custom rooms and scheduled sessions (v0.43, #1109; default "
                         "data/rr3-custom-rooms.json, read again when it changes; missing = none; 'off' = none)")
    ap.add_argument("--custom-rooms-players", default=os.path.join(here, "data", "rr3-custom-rooms-players.json"),
                    help="the rooms players made on the PRR site, written by rr3_cc_server.py v6.78 (v0.49, "
                         "#1227; default data/rr3-custom-rooms-players.json, read again when it changes; "
                         "missing = none; 'off' = none)")
    ap.add_argument("--custom-rooms-clubs", default=os.path.join(here, "data", "rr3-custom-rooms-clubs.json"),
                    help="club rounds as room entries, written by rr3_cc_server.py v6.89 (v0.52, #1269; default "
                         "data/rr3-custom-rooms-clubs.json, read again when it changes; missing = none; 'off' = none)")
    ap.add_argument("--custom-rooms-sessions", default=os.path.join(here, "data", "rr3-custom-rooms-sessions.json"),
                    help="one-off race sessions as room entries, written by rr3_cc_server.py v7.29 (v0.62, #1524; "
                         "default data/rr3-custom-rooms-sessions.json, read again when it changes; missing = none; "
                         "'off' = none)")
    ap.add_argument("--omp-session-build", type=int, default=0,
                    help="first Android build (bNN) with omp-session@v1: a join to a race session from any other "
                         "build gets 47 (v0.62, #1524; default 0 = no build has it, every session join gets 47)")
    ap.add_argument("--custom-rooms-live", default=os.path.join(here, "data", "rr3-custom-rooms-live.json"),
                    help="file this server writes with every custom room (ids, pass keys, members, state), "
                         "for rr3_cc_server.py (v0.43, #1109; default data/rr3-custom-rooms-live.json, mode 0600)")
    ap.add_argument("--custom-rooms-cars", default=os.path.join(here, "data", "rr3-custom-rooms-cars.json"),
                    help="the car ids each custom room entry may race, written by rr3_cc_server.py v6.60 "
                         "(v0.43, #1109; default data/rr3-custom-rooms-cars.json; missing = any car)")
    ap.add_argument("--league-cars", default=os.path.join(here, "data", "rr3-omp-league-cars.json"),
                    help="the car ids each league's public OMP rooms may race, written by rr3_cc_server.py "
                         "v6.88 --omp-league-cars (v0.51, #1271; default data/rr3-omp-league-cars.json; "
                         "missing = any car; 'off' = no check): a join or a car not in the room's league "
                         "list gets 47 (room unavailable)")
    ap.add_argument("--status-file", default=os.path.join(here, "data", "mp-status.json"),
                    help="file this server writes every 10 s with the room counts and open rooms "
                         "(league, players, max, seconds, member ids; no names or addresses), for "
                         "rr3_cc_server.py's /prr/api/status and /prr/api/live (v0.28, #374, #542; "
                         "default data/mp-status.json)")
    ap.add_argument("--laps-file", default=os.path.join(here, "data", "mp-laps.jsonl"),
                    help="file this server appends each relayed 54 (lap count, best lap) and own 14 "
                         "(race time, best lap) to, one JSON line with member ids and the receive time, "
                         "for rr3_cc_server.py's OMP lap times (v0.31, #638 S1; default data/mp-laps.jsonl; "
                         "'off' = not written)")
    ap.add_argument("--replays", default=os.path.join(here, "data", "replays"), metavar="DIR",
                    help="folder for one file per public OMP race (header with event and players, then "
                         "every relayed position, lap, finish and leave), for the site's race replays "
                         "(v0.33, #691; default data/replays; 'off' = not recorded). No addresses")
    ap.add_argument("--replay-days", type=int, default=REPLAY_DAYS,
                    help=f"days of race files kept (default {REPLAY_DAYS})")
    ap.add_argument("--replay-round-days", type=int, default=REPLAY_ROUND_DAYS,
                    help=f"v0.60: days a club round's race file is kept (default {REPLAY_ROUND_DAYS})")
    ap.add_argument("--replay-max-mb", type=int, default=REPLAY_MAX_MB,
                    help=f"MB the replay folder may use; the oldest files go first (default {REPLAY_MAX_MB})")
    ap.add_argument("--relay-after-leave", action="store_true",
                    help="v0.34 (#774): keep relaying and recording a phone's race messages after its 15 "
                         "(left), as before v0.34 (a quitter's car then shows "
                         "on the leader's spot)")
    ap.add_argument("--no-finish-release", action="store_true",
                    help="v0.30 (#359): don't send a finisher the players still racing as finished with "
                         "no time (the finisher then waits for them, as before v0.30)")
    ap.add_argument("--admit-file", metavar="FILE",
                    help="rr3_cc_server.py's --build-admit-file: answer the hello and the game port only "
                         "from an IP CC admitted in the last 15 min (an allowed sync; with CC's "
                         "--attest-enforce also attested); a missing file admits nobody (v0.25, #452)")
    ap.add_argument("--server-key", default=os.path.join(here, "server.key"),
                    help="rr3_cc_server.py's server.key, only read (for --names keyed by Android or Synergy id)")
    a = ap.parse_args()
    if a.max_conns < 1 or a.max_per_ip < 1:
        sys.exit("--max-conns and --max-per-ip must be at least 1")
    if a.control_rate < 0 or a.range_admit_max < 0:
        sys.exit("--control-rate and --range-admit-max must be 0 or more")
    if a.game_host:
        string(a.game_host)                         # fails early if too long
    if a.min_players < 1 or (a.max_players is not None and a.max_players < a.min_players):
        ap.error("--min-players must be 1 or more and --max-players at least --min-players")
    if max(a.min_players, a.max_players or 0) > ROOM_MAX:
        ap.error(f"--min-players and --max-players can't be over {ROOM_MAX} (the game's lobby slots)")
    if a.fill_time < 0:
        ap.error("--fill-time can't be negative")
    if a.split_size and not SPLIT_MIN <= a.split_size <= SPLIT_MAX:     # v0.57 (#1112)
        ap.error(f"--split-size must be 0 (off) or {SPLIT_MIN}-{SPLIT_MAX} (the phone reads at most "
                 f"{SPLIT_MAX} bytes a piece)")
    split_members = None
    if a.split_members is not None:
        if not a.split_size:
            ap.error("--split-members needs --split-size")
        try:
            split_members = {int(x) for x in a.split_members.split(",") if x.strip()}
        except ValueError:
            ap.error("--split-members takes member ids separated by commas")
        if not split_members:
            ap.error("--split-members names no member id")
    if a.replay_days < 1 or a.replay_max_mb < 1 or a.replay_round_days < 1:
        ap.error("--replay-days, --replay-round-days and --replay-max-mb must be at least 1")
    replays = None if a.replays == "off" else Replays(a.replays, a.replay_days, a.replay_max_mb,
                                                      a.replay_round_days)
    try:
        build_policy = BuildGate(BuildAllowlist(a.build_allowlist)) if a.build_allowlist else None
    except (OSError, ValueError) as e:
        ap.error(str(e))
    blocklist = Blocklist(a.blocklist, mp=True)                  # v0.53 (#1310): mp-only rules too
    links = None if a.member_links == "off" else MemberLinks(a.member_links)     # v0.40 (#1099)
    admit = RangeAdmitFile(a.admit_file) if a.admit_file else None    # read only (v0.25, #452; ranges v0.29)
    cars, cars_note = None, "; car ids not checked (--no-cars)"
    if not a.no_cars:
        try:
            cars = load_cars(a.cars)
            cars_note = f"; car list: {len(cars)} cars"
        except FileNotFoundError:
            cars_note = f"; WARNING: car ids not checked, {a.cars} not found (copy tables/car-index.csv there)"
        except (OSError, ValueError) as e:
            ap.error(f"--cars {a.cars}: not a car list with a car_id column ({e})")
    rlog = lambda t: print(f"[----] {t}", flush=True)                           # noqa: E731
    admin_rooms = None if a.custom_rooms == "off" else CustomRoomsFile(a.custom_rooms, rlog)   # v0.43 (#1109)
    player_rooms = None if a.custom_rooms_players == "off" else CustomRoomsFile(              # v0.49 (#1227)
        a.custom_rooms_players, rlog, limit=PLAYER_ENTRIES_MAX)
    club_rooms = None if a.custom_rooms_clubs == "off" else CustomRoomsFile(                  # v0.52 (#1269)
        a.custom_rooms_clubs, rlog, limit=CLUB_ENTRIES_MAX)
    session_rooms = None if a.custom_rooms_sessions == "off" else CustomRoomsFile(            # v0.62 (#1524)
        a.custom_rooms_sessions, rlog, limit=SESSION_ENTRIES_MAX)
    custom = None if admin_rooms is None and player_rooms is None and club_rooms is None \
        and session_rooms is None else CustomRoomsSet(admin_rooms, player_rooms, club_rooms, session_rooms)
    max_players = a.max_players or a.min_players
    outdir = a.out if a.save else None
    if outdir:
        os.makedirs(outdir, exist_ok=True)
    socks = []
    for port, role in ((a.port, "master"), (a.game_port, "game")):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind((a.bind, port))
        print(receive_buffer(s, a.rcvbuf), flush=True)     # v0.70 (#1638)
        socks.append((s, Server(role, a.record_only, a.game_host, a.game_port, a.min_players,
                                a.start_delay, Names(a.members, a.usernames, a.names, a.server_key, links),
                                a.countdown, a.relay_rate, a.idle, not a.no_id_check,
                                max_players, a.fill_time, a.max_conns, a.max_per_ip, build_policy,
                                blocklist, cars, None if a.no_leagues else Leagues(a.leagues, links),
                                Invites(a.invites, links), a.private_rooms if role == "game" else None,
                                a.private_ttl, admit,
                                a.selector_rooms if role == "game" else None,
                                a.status_file if role == "game" else None, not a.no_finish_release,
                                None if role != "game" or a.laps_file == "off" else a.laps_file,
                                replays if role == "game" else None, not a.relay_after_leave,
                                None if a.classes == "off" else Classes(a.classes), a.grid_timeout,
                                links, custom if role == "game" else None,
                                a.custom_rooms_live if role == "game" else None,
                                CustomCars(a.custom_rooms_cars) if role == "game" else None,
                                LeagueCars(a.league_cars) if role == "game" and a.league_cars != "off" else None,
                                a.control_rate, a.control_mode, a.range_admit_max, a.range_admit_mode,   # v0.55
                                a.split_size, split_members,                                             # v0.57
                                a.omp_session_build)))                                                   # v0.62
    rooms = (f"{a.min_players}-{max_players}, waiting up to {a.fill_time:g} s for more"
             if a.fill_time > 0 and max_players > a.min_players else f"{a.min_players}")
    where = f"saving datagrams in {outdir}" if outdir else "not saving (--save to keep copies)"
    mode = ("recording only, nothing is answered" if a.record_only else
            f"master server :{a.port} (game server list -> {a.game_host or 'this PC'}:{a.game_port}), "
            f"game server :{a.game_port} (rooms of {rooms}, race start after {a.start_delay:g} s)")
    policy_note = (f"; build allowlist has {build_policy.count} allowed label(s); the game port "
                   "admits IPs the master allowed in the last 15 min") if build_policy else ""
    if admit is not None:
        policy_note += (f"; only IPs CC admitted in the last 15 min, or their /24 or /64 (v0.29) ({a.admit_file}"
                        + ("" if os.path.exists(a.admit_file) else ", missing: nobody until CC writes it") + ")")
    policy_note += f"; blocklist: {blocklist.describe()}" + cars_note
    policy_note += ("; no link groups (--member-links off)" if links is None
                    else f"; link groups from {a.member_links}" + ("" if os.path.exists(a.member_links)
                                                                   else " (missing: none yet)"))
    policy_note += "; one room per event (--no-leagues)" if a.no_leagues else f"; rooms split by league ({a.leagues})"
    policy_note += f"; private rooms (invites, {a.private_ttl:g} s) listed in {a.private_rooms}"
    policy_note += f"; selector P2P rooms listed in {a.selector_rooms}"
    policy_note += ("; no custom rooms (--custom-rooms off)" if custom is None else
                    f"; custom rooms from {a.custom_rooms}" + ("" if os.path.exists(a.custom_rooms) else " (missing: none)")
                    + f", listed in {a.custom_rooms_live}")
    policy_note += f"; status every {STATUS_S:g} s in {a.status_file}"
    policy_note += (f"; grid timeout {a.grid_timeout:g} s" if a.grid_timeout > 0 else "; no grid timeout")
    policy_note += (f"; OMP race replays in {a.replays} ({a.replay_days} days, club rounds "
                    f"{a.replay_round_days} days, {a.replay_max_mb} MB)"
                    if replays else "; no race replays (--replays off)")
    policy_note += (f"; datagram log {a.datagram_log}; control messages {a.control_rate} per "        # v0.55
                    f"{CONTROL_WINDOW_S:g} s ({a.control_mode}); range admit cap {a.range_admit_max} IPs "
                    f"({a.range_admit_mode}); {a.max_conns} connections per port, {a.max_per_ip} per IP")
    policy_note += ("; messages in one piece (no --split-size)" if not a.split_size else                # v0.57
                    f"; reliable messages over {a.split_size} bytes split into pieces for "
                    + ("every phone" if split_members is None
                       else "members " + ", ".join(map(str, sorted(split_members)))))
    print(f"rr3_mp_server.py v{VERSION}. Listening on UDP {a.bind}, {mode}{policy_note}; {where} "
          "(Ctrl+C to stop)", flush=True)
    try:
        serve(socks, outdir, datagram_log=a.datagram_log)
    except KeyboardInterrupt:
        pass
    print("\nStopped." + (f" Datagrams saved in {outdir}" if outdir else ""))


if __name__ == "__main__":
    sys.exit(main())
