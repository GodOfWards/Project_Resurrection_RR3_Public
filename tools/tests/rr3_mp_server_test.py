#!/usr/bin/env python3
"""Checks tools/rr3_mp_server.py (issue #86) with made-up datagrams on
127.0.0.1 (no game):
- the b34 Init (version 2, id 0x93703fa7) is answered with InitAck
  01 a7 3f 70 93; another version gets Abort reason 0;
- a reliable Data packet gets DataAck(Init id, sequence); an unreliable
  one gets nothing; a Ping gets a 17-byte PingAck with its two fields;
- on the master port a hello (message 25) also gets a reliable Data
  packet with message 26 = our game server host and port, resent until
  acked; the game port only acks;
- a ClockSync gets ClockSyncAck with the time in ms;
- v0.30 (#359): a real 14 (finished) from a phone makes MP send that
  phone alone a 14 with no time for every player still racing (not
  finished, not left, not gone); a quitter's 15 + 14 (time 0) releases
  nobody; --no-finish-release sends nothing extra;
- v0.55 (pc-threat-model.md 4): defaults --max-conns 256 and
  --datagram-log summary; summary counts positions, forwards, acks, pings,
  clock syncs and keep-alives in a "datagrams:" line, "all" prints them;
  control messages past --control-rate per connection and type are counted
  (log; still answered) or ignored (enforce; still acked), the master's
  hello too, race messages never; a "control:" line counts them with no IP;
  a range admit past --range-admit-max distinct IPs is logged once with no
  IP (log) or refuses the extra IPs (enforce), 0 = no cap; a 54 past
  --relay-rate is not written to --laps-file;
- v0.31 (#638 S1): each relayed 54 and own 14 goes to --laps-file as one
  JSON line (room id, launch, the room's member ids, the sender's member
  id and slot, receive time, the fields); a 14 about another slot, a
  phone without a member id and laps_path None write nothing;
- v0.34 (#774): after a phone's 15 (left), nothing more from it is
  relayed or recorded (its 12 that puts the car on the leader's spot, its
  14 with the time so far, 54): not to the others, not in --laps-file or
  the replay; the 15 itself still goes out; a 35 (disconnected) changes
  nothing; logged once per phone; --relay-after-leave (drop_left=False)
  relays as v0.33;
- v0.36 (#870): after a quitter's 15 the other phones get a 14 for its
  slot with no time (its own 14 stays dropped), so their race-end wait
  ends; not for a phone that had finished, not twice, not with
  --relay-after-leave or --no-finish-release;
- v0.33 (#691): a public OMP race gets one replay file from its start
  (8): a JSON header (event, league, start, players: slot, member id,
  name, car) and a <BBI kind, slot, ms> record + body per relayed 12, 54,
  14, 15 and the launch time; gzipped when every phone finished or left;
  no address in it; selector rooms and --replays off write nothing
  (v0.59, #1565: invite rooms are recorded, "private" in the header); a .part left by a restart is gzipped at start-up; day folders
  past --replay-days and the oldest files past --replay-max-mb are deleted
  (v0.60, #1565: a club round's file is kept --replay-round-days, 90, and
  goes last under the cap);
- v0.35 (#327): with a --classes window holding a slot's car, messages 6
  and 8 of an OMP room carry flag bit 11 (one u32 per slot, the class
  number, 0 for a car in no class) between the unique id and the grid
  position; no bit 11 without a current window, without a classed car,
  for a detached room, or with classes off; Classes reads the file again
  when it changes and ignores a bad file;
- v0.46 (#1212): with "merge": [[a, b]] in the --classes window, a
  locking room of league a takes league b's filling room of the same race
  slot when both have --min-players and fit --max-players: one roster, the
  first class in the front slots; not with one phone in the other room,
  over --max-players, without the pair or with the finisher release off;
- v0.56 (#1112 option B): roster_bytes() matches lobby_record's length
  (car always counted, + 4 per slot with bit 11); 22 phones with
  24-character names: a public OMP or selector room locks at 10 (9 with
  bit 11) without the joiner, who gets a new room (every phone seated);
  5 + 5 such phones with bit 11 (511 bytes) are not merged, 4 + 4 are; a
  custom room passed over for bytes drops its size to its phones and
  starts, the joiner overflows; a club round (no overflow) refuses with
  47; an invite room refuses with 47 and lowers its size to the phones in
  it; every msg 6 / 8 record is <= 502 bytes; names grown after the lock
  are shortened at send time (longest first, logged once per room);
- v0.57 (#1112 option E): with --split-size N a reliable payload over N
  bytes goes out as pieces of at most N bytes with consecutive seqs, flags
  0x05 / 0x04 ... / 0x06, every piece in unacked (503, 1004, 1111, 2161
  bytes at 502; 64 too); up to N bytes stays one 0x07 packet; a Python copy
  of the phone's join rule (consecutive seqs up to the bit-1 piece, any
  arrival order) gives the payload back; --split-members splits only those
  connections, a mixed room keeps the v0.56 budget, an all-split room takes
  22 phones with 24-character names and bit 11 (and merges 5 + 5); one log
  line per split message; an incoming piece is logged once per connection;
  --split-size 0 (default) gives v0.56's packets; bad flag values are
  refused at start;
- on the game port (v0.4), the v0.3 test's messages 19, 29, 4, 36 make a
  room; message 59 gets the player count; with --min-players 1 the phone
  gets LOBBY_SETTINGS (name, car, its slot) and, --start-delay later,
  LOBBY_START_RACE; two phones in one room each get the roster with
  their own slot; names come from rr3_cc_server.py's data files;
- v0.6: every slot carries a unique id (flag bit 9): the member id, else
  0x80000001 + slot; the two phones' ids differ;
- v0.7: after the roster, a phone's messages reach the other phone in 55
  (37 + the sender's slot address + the message), reliable as reliable,
  GAME_POS_UPDATE unreliable and not resent; 59 is not relayed, nothing is
  relayed before the roster;
- v0.8: when every phone of a started room has sent FINISHED_INTRO, each
  gets 61 SET_COUNTDOWN (3d 01 + u64 launch = server ms + --countdown),
  once;
- v0.9: every slot carries its grid position (flag bit 22, after the
  unique id); v0.10: the slot index + 1 (1 = pole);
- v0.5 (issue #143): car -1 (message 4) is no car and the race start
  still goes out (v0.4 stopped); a name that is not 1-24 printable ASCII
  characters becomes "Guest"; a datagram that makes the server fail is
  dropped and the next one is still answered;
- v0.11 (issue #143, relay review): server messages (6, 8, 30, 32, 61)
  and race messages of the wrong size are not relayed (v0.12: 57, a
  penalty, is relayed at 6 bytes); at most
  --relay-rate per second per phone; Data with another connection id is
  ignored (relayed with --no-id-check); a second phone claiming the same
  member id gets a slot id and no member name; a phone silent for --idle
  seconds is forgotten, and the race start no longer waits for it;
- v0.14 (issue #143, analysis/server-safety.md 8.3): the same Init again
  is acked and keeps the connection; an Init with a new id from a known
  address forgets the old connection first, so one phone never sits twice
  in a room, the old room no longer counts it, and a filling room it
  left is deleted;
- v0.15 (issue #143, 8.4): Ping and ClockSync get no answer without a
  connection; an Init past --max-per-ip (same IP) or --max-conns gets no
  answer; datagrams with no connection and no answer are neither saved
  nor printed, one line sums them up;
- v0.16 (8.6): --min-players or --max-players over 43 (the game's lobby
  slots) is refused at start-up;
- v0.25 (#452 phase 2): with --admit-file, the hello gets no game server
  list and the game port no InitAck from an IP CC hasn't admitted (no file,
  another IP, 15 min after the last admit); an admitted IP gets both;
  without the option nothing changes;
- v0.29 (#614): another address in the /24 (IPv6 /64) of an admitted one
  gets both too ("admitted by range" logged); an address in another range
  is still refused; the game port takes the build the master saw from
  another address of the same range; refusal lines carry the time;
- v0.21 (#332): serve() with a blocklist naming the sender's IP answers
  nothing, saves and prints nothing for it, and sums the datagrams up in
  one "blocked" line (the policy checks are in rr3_build_policy_test.py);
- v0.22 (#143 item 5): with a car list, a msg 4 car not in it is no car
  (logged); --names and usernames that are not 1-24 printable ASCII give
  "Racer XXXX" in the roster; a relayed 9 with another slot than the
  sender's and a 57 with an on/off byte over 1 are dropped (logged once);
  a 35 naming another slot is logged and still relayed; load_cars reads
  the repo's table (540 cars); --cars with no car_id column is refused;
- --record-only answers nothing;
- each received datagram is saved byte for byte and every datagram, in
  and out, is a line in log.txt.

- v0.19 (#280): a join for event e with no room for e goes to the open
  room of the same kind for e-1 or e+1 (logged "merged"); the poll (59)
  then counts that room and echoes the phone's own event; e+-2 and another
  kind get their own room.

- v0.24 (#427, private rooms): the logged 48 (`30 03 00000000 02000000`)
  gets 49 with a non-zero room id, ok 1 and a non-zero pass key; size 1 or
  44 gets ok 0; the host's 39 seats it; a friend's 39 with the right key
  fills the room and both get the roster (6), the room leaves the open
  list; a wrong key, an unknown room, another league, a full room and a
  member missing from --invites get 47 ROOM_UNAVAILABLE; without an
  --invites entry the key alone admits; the host leaving closes the room
  (47 to the friend); a room not full after --private-ttl closes; the
  --private-rooms file lists open rooms; a 59 in a private room counts
  its players; Data on a just-aborted connection id restores it (not
  after RECONNECT_S); serve()'s ignored summary shows a sample.
- v0.27 (#427): a full private room sends no roster while a phone has no
  car (none sent, or msg 4 car -1 as the invitee sent on 2026-11-08; logged
  "waiting for a car"); that phone's msg 4 with a car sends the roster to
  both, with the car flag set.
- v0.38 (#1072): --private-rooms lists "ready" (members with a car; a car
  -1 doesn't count) and "expires" (created + --private-ttl); a room whose
  --invites entry has "cancelled": true closes on the next tick (47 to its
  phones, logged "the host cancelled on the site"); "cancelled": false
  keeps it open.
- v0.39 (#961): an invitee whose lobby car is not in the room's --invites
  "cars" gets 47 and leaves the room (logged "is not in the room's league
  1 cars"); the --private-rooms file no longer lists them; a car in the
  list, or the host's car whatever it is, is accepted; no "cars": any car.
- v0.40 (#1099, #979 D5, D11): MemberLinks reads CC's --member-links
  as CC does (ids >= 1000, groups of 2+, no id in two groups, a bad or
  missing file = none) and again when its mtime changes; a secondary's
  roster name and OMP league are the primary's; an --invites entry naming
  one member admits its linked phone; a blocklist `member N` rule drops a
  phone of N's group at message 29; a phone is refused with 47 (public 36
  and private 39) while another phone of its group is in a room or a
  match, admitted once that phone finished (real 14), left or dropped; a
  host refused at its own 39 closes its room; an unlinked phone and a
  second phone with the same member id are not affected; without links,
  nothing changes.
- v0.42 (#1112): GRID_SEATS gives sebring-johnson (207..211) 14,
  sebring-school (212..216) 20, Spa (26) 22, Monaco (144) 26, and no
  entry for Bathurst (24) or Daytona (92); with --max-players 22 a
  selector room on track 210 locks at its 14th phone (the 15th gets a new
  room), one on Spa at 22 and one on Bathurst at 22; an OMP room keeps
  --max-players; never below --min-players; a smaller --max-players and
  an event that doesn't decode keep --max-players.
- v0.43 (#1109 option A): custom rooms from the admin file
  (--custom-rooms): nothing before "open"; from "open" one keyed room per
  entry, written to --custom-rooms-live (entry, room, link, key, state,
  members, ready, league, track, laps, index, expires; host and port;
  mode 0600); a bad entry is logged and skipped; a wrong key and a
  non-member of a private entry get 47, a member joins (any served
  league); a lobby car outside the entry's --custom-rooms-cars gets 47;
  a 39 for a full room is seated in an overflow room (new room id, same
  link); at "start" a room with "min_players" phones with a car gets its
  roster, a room below the minimum closes with 47 and a phone still
  without a car gets 47 first; an entry without "start" starts when full
  with every car and closes --private-ttl after "open"; an entry removed
  from the file closes its rooms; custom rooms are not in the status
  counts (a separate "custom" count) and write no --laps-file lines.
- v0.51 (#1271): with --league-cars, a public OMP join (36) whose lobby
  car is not in the list of the phone's league gets 47 and no room (a
  rematch also loses its old seat); a car sent after the 36 that isn't in
  the list takes the phone out of its room (47); a car in the list, no car
  yet, a league without a list, no file and a selector join are seated as
  before; a car change inside a locked room is not checked.
- v0.44 (#1109 D3): with a public "race_now" entry open, Race Now joins
  (36) of the entry's league are seated in its room whatever their event
  id (5000, 5001, beside a link join), one room of phones with different
  event ids gets one roster at "start"; a full room sends the next Race
  Now join to an overflow room; a car not in the entry's cars gets 47 (at
  the 36, or a later 4); a phone of another league, a selector join and
  every join before "open" or after "start" get public rooms; an entry
  without "race_now" takes no Race Now joins; pooled phones count as
  "custom" in the status.
- v0.26 (#469, Race Selector P2P): selector_choice decodes
  -1000 - 4096 * track - 16 * laps (track 26, 5 laps = -107576) and
  refuses OMP events, leftovers and laps outside 1..99; two phones of
  different leagues with the same selector event share a room; one lap
  or one track apart, and -1000 / -1001, get rooms of their own (no +-1
  merge); 59 counts the exact room; a locked room is printed and written
  to --selector-rooms (members, track, laps, event, created), entries
  older than SELECTOR_KEEP_S dropped, older entries read back at start;
  without --selector-rooms nothing is written.
- v0.32 (#689), v0.45 (#1198): omp_event takes 0..3, 1001, 5000..5003,
  5100, 6000, 6001, 8003 and refuses negatives, 4, 4999, 5004..5099 and
  10001; a v2 phone with a leftover OMP slot (5005) and a develified
  leftover (-1029) get exact rooms of league 0, never an OMP room, and
  59 counts their exact room; a private (invite) room is never detached;
  a locked detached room whose event doesn't decode is written to
  --selector-rooms with track and laps null and "isolated": true; a
  detached room writes no --laps-file rows; an OMP room that locks drops
  its members' --selector-rooms entries.
- v0.28 (#374, #542): --status-file is written at the first tick and then
  every STATUS_S, atomically: version, updated, counts (rooms, in_rooms,
  searching = phones in filling rooms + joins waiting for a member id) and
  room_list (filling public, private invite, Race Selector, locked/started
  rooms found through the phones; state, private, league, players, max,
  seconds since made, oldest first); member ids by the roster's rule (a
  duplicate or no-member id left out); no addresses, ports, connection
  ids, room ids, pass keys, tracks or names; a room its phones left is
  gone; a write error is printed; without the option nothing is written.
- v0.52 (#1269, clubs v1): a club round from the third rooms file
  (--custom-rooms-clubs): a join to the full room gets 47 ("room full (no
  overflow)"), no overflow room; the live file carries "round"; the race
  is recorded (header "round", cap CLUB_REPLAY_MAX_S) and its lap rows
  name the round; the room stays in the live file past CUSTOM_KEEP_S
  until its entry leaves the clubs file.
- v0.53 (#1310): an `mp member N` rule read with Blocklist(mp=True), as
  main() does, drops N's linked phone at message 29 like a plain rule
  ("blocked (mp member N)"); a CC-side list (mp=False) lets it in.
- v0.58 (#1532): GRID_SEATS is rr3_custom_rooms.py's (checked below as
  mp.GRID_SEATS); the group room checks (a "cars" entry without a list
  refused with 47, the group named in car refusals) are in
  tools/tests/rr3_cc_custom_rooms_test.py ("MP v0.58 group rooms").
- v0.62 (#1524): race sessions (check_session_rooms): a run starts "fill"
  s after its first phone with a car (one phone), a join to a started run
  opens the next run, the window's end closes waiting runs (47) and no run
  starts after it, rows carry "session" / "phase", a run's 57 is a row,
  "phase" in the live file, the race room is members only with no
  overflow and ordered by "grid", a build without omp-session gets 47.
- v0.64 (#1565, Tom 2026-12-10; check_custom_room_replays): a custom
  room that isn't a club round (a player's room) is recorded from its
  race start: header "private": true, no "round", the REPLAY_MAX_S cap,
  kept --replay-days; a session's race room is recorded, its Practice
  and Qualy runs not; a club round's header is as before ("round" and
  "private": true, since v0.59); a selector room is never recorded.
- v0.66 (#1638; check_pos_stats): position stats per phone from the
  launch time: nothing counted before it; one "OMP positions:" line per
  phone at its real 14, its 15 or its drop, never twice, no IP; gaps over
  400 ms and 1 s, lost and out-of-order positions by the unreliable
  sequence, positions over --relay-rate counted; a phone with no position
  gets "0 received"; PosStats on its own (rate, mean, no sequence).
- v0.67 (#1227; check_custom_room_leaves): a phone leaving a custom room
  still open is logged with its time, member, why and the count left:
  silence past --idle ("silent for N s"), Abort, a join of another
  entry's room ("moved to custom room ..."), a public join ("joined a
  public room"); custom room lines (joined, taken out, started) carry the
  time; a phone taken out for its car or leaving a started room is not
  logged as leaving. v0.68 (#1651): the live file's "seats" keeps every
  member seated in the room, after a leave or a 47.
- v0.69 (#1638; check_relay_delay): relay delay per room and race: a
  relayed position counted for its stats is timed once from serve()'s
  receive to the send after tick(), with the socket wait when given;
  nothing before the launch, over --relay-rate or outside serve(); one
  "OMP relay delay:" line once every phone of the room has its "OMP
  positions:" line, no IP; RelayDelay and ms_spread on their own; on
  Linux a socket with SO_TIMESTAMPNS gives the arrival time to recvmsg.
- v0.71 (#1638; check_stamp_date): [----] lines carry the date,
  "YYYY-MM-DD HH:MM:SS.mmm" (the refusal and custom room checks match
  it); datagram lines keep the time only.
- v0.70 (#1638; check_receive_buffer): receive_buffer() asks for the
  bytes given, reports what the system granted, names the sysctl when the
  system capped it (Linux), leaves the system's with 0; --rcvbuf parses.

Usage: python3 tools/tests/rr3_mp_server_test.py
"""
import contextlib
import datetime
import gzip
import io
import json
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_mp_server as mp  # noqa: E402

# Made-up member ids (#1376): never a real player's. Phone k of a test is
# member 1000 + k, except where that id belongs to someone: then 900000 + k.
FAKE_IDS = {2: 900002, 3: 900003, 5: 900005, 9: 900009, 25: 900025, 26: 900026, 30: 900030}


def M(k):
    return FAKE_IDS.get(k, 1000 + k)


INIT_B34 = bytes.fromhex("0002000000a73f7093")      # b34, 2026-10-21
ID = 0x93703FA7
# A hello as in the v0.2 test: 25, 31, 0, 7469, 27-byte text, three u32.
HELLO = (struct.pack("<BIII", 25, 31, 0, 7469) + mp.string("Real Racing 3 14.0.1 Androi")
         + struct.pack("<III", 1, 2, 3))


def data(seq, flags, payload=b"hi"):
    return struct.pack("<BIBI", 3, ID, flags, seq) + payload


# The v0.3 test's game server messages (b34, 2026-10-21).
NAME = bytes.fromhex("13 05") + b"Guest"
MEMBER = bytes.fromhex("1d e8 03 00 00 00 00 00 00 00 00 00 00 00")
CAR = bytes.fromhex("04 e3 01 00 00")
JOIN = bytes.fromhex("24 03 ff ff e9 03 00 00")
COUNT = bytes.fromhex("3b 03 e9 03 00 00")


def run(packets, record_only=False, game=False, wait=0.3, linger=0.0, **kw):
    """Send packets to one port of a server on 127.0.0.1; return (replies
    per packet, saved datagrams, log lines)."""
    with tempfile.TemporaryDirectory() as d:
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        server = mp.Server("game" if game else "master", record_only, "198.51.100.8", 60001, **kw)

        def serve():
            with contextlib.redirect_stdout(io.StringIO()):
                mp.serve([(srv, server)], d, limit=len(packets), linger=linger)

        t = threading.Thread(target=serve)
        t.start()
        cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        replies = []
        for p in packets:
            cli.sendto(p, ("127.0.0.1", port))
            got = []
            end = time.monotonic() + wait            # listen for `wait` seconds
            while (left := end - time.monotonic()) > 0:
                cli.settimeout(left)
                try:
                    r, a = cli.recvfrom(65535)
                except socket.timeout:
                    break
                assert a == ("127.0.0.1", port), f"reply from {a}, not the server port"
                got.append(r)
            replies.append(got)
        t.join(5)
        me = cli.getsockname()[1]
        bins = [open(os.path.join(d, f), "rb").read() for f in sorted(os.listdir(d))
                if f.endswith(f"-127.0.0.1-{me}.bin")]
        log = open(os.path.join(d, "log.txt")).read().splitlines()
        return replies, bins, log


def main():
    p = mp.decode(INIT_B34)
    assert (p["name"], p["version"], p["id"]) == ("Init", 2, ID), p
    assert mp.game_servers("198.51.100.8", 60001) == bytes.fromhex("1a0c") + b"198.51.100.8" + b"\x61\xea"
    assert "hello: protocol 31, 0, build 7469" in mp.describe_message(HELLO), mp.describe_message(HELLO)

    packets = [INIT_B34, data(1, 0x04), data(2, 0x00), struct.pack("<BII", 5, 7, 9),
               struct.pack("<BII", 0, 3, ID)]
    replies, bins, log = run(packets)
    assert replies[0] == [bytes.fromhex("01a73f7093")], replies[0]
    assert replies[1] == [struct.pack("<BII", 4, ID, 1)], replies[1]
    assert replies[2] == [], replies[2]
    assert len(replies[3]) == 1 and len(replies[3][0]) == 17 and replies[3][0][:9] == struct.pack("<BII", 6, 7, 9)
    assert replies[4] == [struct.pack("<BII", 2, 0, ID)], replies[4]       # version 3 -> Abort reason 0
    assert bins == packets, "saved datagrams differ"
    assert [l.split()[2] for l in log] == ["in", "out", "in", "out", "in", "in", "out", "in", "out"]

    # Master: hello -> DataAck + Data(msg 26); unacked, it comes again a second later.
    want = struct.pack("<BIBI", 3, ID, 0x07, 0) + mp.game_servers("198.51.100.8", 60001)
    replies, _, _ = run([INIT_B34, data(0, 0x07, HELLO)], wait=1.5, linger=1.5)
    assert replies[1][:2] == [struct.pack("<BII", 4, ID, 0), want], replies[1]
    assert want in replies[1][2:], "message 26 was not resent"
    # Acked: no resend.
    replies, _, _ = run([INIT_B34, data(0, 0x07, HELLO), struct.pack("<BII", 4, ID, 0)], wait=1.5, linger=1.5)
    assert want not in replies[2], "resent after the ack"

    # Game port: the hello is only acked.
    replies, _, _ = run([INIT_B34, data(0, 0x07, HELLO)], game=True)
    assert replies[1] == [struct.pack("<BII", 4, ID, 0)], replies[1]

    # ClockSync -> ClockSyncAck, u64 ms close to now.
    replies, _, _ = run([INIT_B34, b"\x07"], game=True)
    assert len(replies[1]) == 1 and replies[1][0][0] == 8 and len(replies[1][0]) == 9, replies[1]
    assert abs(struct.unpack_from("<Q", replies[1][0], 1)[0] - time.time() * 1000) < 5000

    # Layouts.
    assert mp.address("198.51.100.8", 60001) == bytes.fromhex("086433c6 61ea".replace(" ", ""))
    assert mp.player_count(3, 1001, 1) == bytes.fromhex("3b03e903000001000000")
    rec = mp.lobby_record(6, [("Guest", 483, 1000)], 0)
    assert rec == (struct.pack("<BIIbb", 6, 0x400230, 0, 1, 2) + b"\x01" + mp.string("Guest") + b"\x01"
                   + mp.address("10.0.0.1", 60001) + b"\x01" + struct.pack("<III", 483, 1000, 1) + b"\x00"), rec.hex()
    nocar = mp.lobby_record(8, [("A", None, 7)], 0)
    assert nocar[1:5] == struct.pack("<I", 0x400210) and nocar.endswith(struct.pack("<II", 7, 1) + b"\x00"), nocar.hex()
    two = mp.lobby_record(6, [("A", 483, 1000), ("B", 483, 1001)], 1)        # v0.10: grid = slot + 1
    assert two.endswith(struct.pack("<III", 483, 1001, 2)), two.hex()
    assert "you are slot 0, 1 players ['Guest'], 2 slots" in mp.describe_message(rec), mp.describe_message(rec)
    assert "JOIN_PUBLIC_ROOM kind 3, -1, event 1001" in mp.describe_message(JOIN)

    # One phone, --min-players 1: the join gets the roster; 59 the count;
    # the race start comes --start-delay later.
    msgs = [NAME, MEMBER, CAR, JOIN, COUNT]
    pk = [INIT_B34] + [data(i, 0x07, m) for i, m in enumerate(msgs)]
    replies, _, _ = run(pk, game=True, wait=0.4, linger=1.0, min_players=1, start_delay=0.5)
    pays = [r[10:] for rs in replies for r in rs if r[0] == 3]
    assert pays[0] == mp.lobby_record(6, [("Guest", 483, 1000)], 0), pays[0].hex()
    assert pays[1] == mp.player_count(3, 1001, 1), pays[1].hex()
    assert mp.lobby_record(8, [("Guest", 483, 1000)], 0) in pays[2:], [p.hex() for p in pays]
    # Default --min-players 2: one phone only gets the count (1).
    replies, _, _ = run(pk, game=True, wait=0.3)
    pays = [r[10:] for rs in replies for r in rs if r[0] == 3]
    assert pays == [mp.player_count(3, 1001, 1)], [p.hex() for p in pays]

    # Two phones in one room, names from the leaderboard files.
    with tempfile.TemporaryDirectory() as d:
        mem, usr = os.path.join(d, "m.json"), os.path.join(d, "u.json")
        json.dump({"next": 900002, "members": {"h:aaaa1234": 1000, "h:bbbb5678": 1001}}, open(mem, "w"))
        json.dump({"h:aaaa1234": "the_game"}, open(usr, "w"))
        names = mp.Names(mem, usr)
        assert (names.name(1000), names.name(1001), names.name(5)) == ("the_game", "Racer 5678", None)
        srv = mp.Server("game", min_players=2, start_delay=60, names=names)
        a, b = ("1.2.3.4", 1), ("5.6.7.8", 2)
        for addr, cid, member in ((a, 0x11, 1000), (b, 0x22, 1001)):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            for m in (NAME, struct.pack("<BI", 29, member) + bytes(9), CAR):
                srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + m, addr)
        assert [r for r in srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 1) + JOIN, a) if r[0] == 3] == []
        got_b = [r[10:] for r in srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 1) + JOIN, b) if r[0] == 3]
        roster = [("the_game", 483, 1000), ("Racer 5678", 483, 1001)]        # v0.6: unique ids differ
        assert got_b == [mp.lobby_record(6, roster, 1)], [g.hex() for g in got_b]
        got_a = [(addr, d[10:]) for addr, d in srv.tick() if d[0] == 3]
        assert got_a == [(a, mp.lobby_record(6, roster, 0))], got_a

        # v0.7: relay. A's reliable FINISHED_INTRO reaches B reliable in 55
        # from A's slot address; A's unreliable GAME_POS_UPDATE reaches B
        # unreliable (not resent); 59 and messages before the roster are not
        # relayed; B's message goes to A from slot 2's address.
        intro = bytes([10]) + struct.pack("<Q", 1792624547009)
        pos = bytes([12]) + bytes(31)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 2) + intro, a)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 3, 0) + pos, a)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 3) + COUNT, a)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 2) + intro, b)
        sent = srv.tick()
        fwd_a = bytes([55]) + mp.address("10.0.0.1", 60001)
        fwd_b = bytes([55]) + mp.address("10.0.0.2", 60001)
        assert [(addr, d[5], d[10:]) for addr, d in sent] == [
            (b, 0x07, fwd_a + intro), (b, 0x03, fwd_a + pos), (a, 0x07, fwd_b + intro)], sent
        assert sent[1][1][6:10] == struct.pack("<I", 0), "unreliable sequence starts at 0"
        assert all(d not in [u[0] for u in srv.conns[b].unacked.values()] for _, d in sent[1:2]), \
            "unreliable relay kept for resending"
        assert "FORWARDING_PACKET_FROM_PLAYER from 10.0.0.1:60001: [msg 10 FINISHED_INTRO]" in \
            mp.describe_message(fwd_a + intro), mp.describe_message(fwd_a + intro)
        # v0.8: once the race started and both phones sent 10, each gets 61
        # SET_COUNTDOWN with launch = server ms + countdown, once.
        room = srv.conns[a].room
        room.started = True
        srv.countdown_ms = 5000
        assert [r for r in srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 4) + intro, a) if r[0] == 3
                and r[10] == 61] == [], "61 before every phone was in"
        srv.tick()
        t_ms = time.time() * 1000
        got = [r[10:] for r in srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 3) + intro, b) if r[0] == 3]
        cd = [g for g in got if g[0] == 61]
        assert len(cd) == 1 and cd[0][1] == 1 and abs(struct.unpack_from("<Q", cd[0], 2)[0] - t_ms - 5000) < 1000, cd
        other = [d[10:] for addr, d in srv.tick() if addr == a and d[10] == 61]
        assert other == cd, (other, cd)
        assert "SET_COUNTDOWN set 1, launch at" in mp.describe_message(cd[0])
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 5) + intro, a)       # a third 10: no second 61
        assert [d for addr, d in srv.tick() if d[10] == 61] == []

        early = mp.Server("game", min_players=2, names=names)
        early.answer(struct.pack("<BII", 0, 2, 0x11), a)
        early.answer(struct.pack("<BIBI", 3, 0x11, 7, 0) + JOIN, a)
        early.answer(struct.pack("<BIBI", 3, 0x11, 7, 1) + intro, a)
        assert early.tick() == [], "relayed before the roster"

    # v0.11: the relay review. A and B in a room, B claims A's member id.
    def room_of_two(**kw):
        srv = mp.Server("game", min_players=2, start_delay=0, **kw)
        for addr, cid in ((a, 0x11), (b, 0x22)):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, 1000) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        return srv
    with contextlib.redirect_stdout(io.StringIO()) as out:
        srv = room_of_two()
        uids = [srv.player(x, i)[2] for i, x in enumerate((a, b))]
        players = []
        for i, x in enumerate((a, b)):
            players.append(srv.player(x, i, {u for _, _, u in players}))
        assert [u for _, _, u in players] == [1000, mp.UID_NO_MEMBER + 2], players
        assert players[1][0] == "Guest", "the duplicate showed the member's name"
        to_b = lambda: [d for x, d in srv.tick() if x == b and d[0] == 3]
        for msg in (bytes([6]) + bytes(20), bytes([8]) + bytes(20), mp.set_countdown(0),
                    bytes([30, 1, 2, 3]), bytes([32]) + b"x" * 400, bytes([12]) + bytes(40)):
            srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + msg, a)
            assert to_b() == [], f"msg {msg[0]} of {len(msg)} bytes relayed"
        assert "not relayed: msg 61 of 10 bytes" in out.getvalue(), out.getvalue()
        for msg in (bytes.fromhex("3901f4010000"), bytes.fromhex("390000000000")):  # v0.12, 2026-10-21 logs
            srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 10) + msg, a)
            assert [d[17:] for d in to_b()] == [msg], f"penalty {msg.hex()} not relayed"
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 11) + bytes([57]) + bytes(9), a)
        assert to_b() == [], "57 of the wrong size relayed"
        intro = bytes([10]) + struct.pack("<Q", 1792624547009)
        for i in range(100):                                          # rate limit
            srv.answer(struct.pack("<BIBI", 3, 0x11, 3, i) + bytes([12]) + bytes(31), a)
        assert 1 <= len(to_b()) <= 2 * mp.RELAY_RATE
        srv.answer(struct.pack("<BIBI", 3, 0xBAD, 7, 20) + bytes([7, 0]), a)   # wrong connection id
        assert to_b() == [], "another connection id relayed"
        loose = room_of_two(id_check=False)
        loose.answer(struct.pack("<BIBI", 3, 0xBAD, 7, 20) + bytes([7, 0]), a)
        assert [d for x, d in loose.tick() if x == b and d[0] == 3], "--no-id-check refused it"
        # B stays silent after the race start: forgotten after --idle, then A's intro starts the race.
        srv = room_of_two(idle_s=30)
        room = srv.conns[a].room
        assert room.started
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 30) + intro, a)
        srv.conns[a].last += 60                                       # A keeps talking, B doesn't
        assert room.launch is None, "started without B"
        srv.tick(time.monotonic() + 45)
        assert b not in srv.conns and room.launch is not None, "silent phone still holds the start"
        # A room still filling loses a silent phone and is deleted when empty.
        srv = mp.Server("game", min_players=2)
        srv.answer(struct.pack("<BII", 0, 2, 0x11), a)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 0) + JOIN, a)
        srv.tick(time.monotonic() + 45)
        assert not srv.conns and not srv.rooms, (srv.conns, srv.rooms)

    # v0.13: --fill-time. Rooms of 2-3 waiting 10 s: two phones wait, a
    # third locks the room at once; two phones alone lock when the time
    # runs out; a phone leaving below the minimum stops the wait.
    def join(srv, addr, cid):
        srv.answer(struct.pack("<BII", 0, 2, cid), addr)
        return [r[10:] for r in srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + JOIN, addr)
                if r[0] == 3 and r[10] == 6]
    c3 = ("9.9.9.9", 3)
    with contextlib.redirect_stdout(io.StringIO()):
        srv = mp.Server("game", min_players=2, max_players=3, fill_s=10)
        assert join(srv, a, 0x11) == [] and join(srv, b, 0x22) == [], "locked before --fill-time"
        assert [d for _, d in srv.tick() if d[0] == 3 and d[10] == 6] == []
        assert len(join(srv, c3, 0x33)) == 1, "not locked at --max-players"
        assert {x for x, d in srv.tick() if d[0] == 3 and d[10] == 6} == {a, b} and not srv.rooms

        srv = mp.Server("game", min_players=2, max_players=3, fill_s=10)
        join(srv, a, 0x11), join(srv, b, 0x22)
        now = time.monotonic()
        assert [d for _, d in srv.tick(now + 5) if d[0] == 3 and d[10] == 6] == [], "locked early"
        for x in (a, b):
            srv.conns[x].last = now + 11
        assert {x for x, d in srv.tick(now + 11) if d[0] == 3 and d[10] == 6} == {a, b}, "wait never ended"
        assert not srv.rooms and srv.conns[a].room.lobby

        srv = mp.Server("game", min_players=2, max_players=3, fill_s=10)
        join(srv, a, 0x11), join(srv, b, 0x22)
        room = srv.conns[a].room
        srv.answer(struct.pack("<BI", 2, 1) + struct.pack("<I", 0x22), b)    # Abort from B
        assert b not in srv.conns and room.fill_at is None, "wait kept below --min-players"
        assert join(srv, c3, 0x33) == [] and room.fill_at is not None, "wait not restarted"

        old = mp.Server("game", min_players=2)                               # defaults: as v0.12
        join(old, a, 0x11)
        assert len(join(old, b, 0x22)) == 1

    # v0.14 (8.3): a second Init on one address.
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    join = struct.pack("<BBHi", mp.MSG_JOIN_PUBLIC, 1, 0, 1234)
    P, Q = ("10.0.0.1", 5000), ("10.0.0.2", 6000)
    # 1. Init, join, Init (new id), join from one address: not two players
    srv = mp.Server("game", min_players=2, start_delay=0)
    for i in (1, 2):
        srv.answer(init(i), P)
        out = srv.answer(dat(i, 0, join), P)
    assert [r for r in out if r[0] == 3] == [], "room locked with one phone"
    room = srv.conns[P].room
    assert room.players == [P] and not room.lobby, room.players
    # the same Init again keeps the connection (its room and sequence)
    assert srv.answer(init(2), P) == [struct.pack("<BI", 1, 2)]
    assert srv.conns[P].room is room
    # 2. a new Init on a filling room's only phone: the room is deleted
    srv.answer(init(3), P)
    assert P not in room.players and not srv.rooms, srv.rooms
    # 3. a phone re-Inits after its room locked: the old room drops it, the
    #    race still starts for the others, and nothing is relayed to it
    srv = mp.Server("game", min_players=2, start_delay=0)
    for addr, i in ((P, 0xA), (Q, 0xB)):
        srv.answer(init(i), addr)
        srv.answer(dat(i, 0, join), addr)
    room = srv.conns[P].room
    assert room.lobby, "room did not lock"
    srv.tick()
    srv.pending.clear()
    srv.answer(init(0xC), P)                       # P reconnects (or a spoofed Init)
    assert P in room.gone and srv.live(room) == [Q], srv.live(room)
    srv.answer(dat(0xB, 1, bytes([7, 0])), Q)      # Q's ready message
    # v0.37 (#891): Q gets P's slot as left (15, then a 14 with no time); nothing goes to P
    got = srv.tick()
    assert [a for a, d in got] == [Q, Q] and [d[17] for a, d in got] == [15, 14], got
    intro = bytes([10]) + struct.pack("<Q", 1792624547009)
    assert [d[10] for d in srv.answer(dat(0xB, 2, intro), Q) if d[0] == 3] == [61], \
        "the race waited for the phone that left"
    srv.answer(dat(0xC, 0, join), P)              # P joins a new room, not the old one
    assert srv.conns[P].room is not room and P not in srv.live(room)

    # v0.15 (8.4): Ping / ClockSync only on a connection; connection caps
    srv = mp.Server("game")
    ping, clock = struct.pack("<BII", 5, 7, 9), b"\x07"
    assert srv.answer(ping, P) == [] and srv.answer(clock, P) == [], "answered with no connection"
    srv.answer(init(1), P)
    assert len(srv.answer(ping, P)) == 1 and len(srv.answer(clock, P)) == 1
    srv = mp.Server("game", max_conns=3, max_per_ip=2)
    same_ip = [("10.0.0.9", 1000 + i) for i in range(3)]
    assert [len(srv.answer(init(i + 1), a)) for i, a in enumerate(same_ip)] == [1, 1, 0], "per-IP cap"
    assert len(srv.answer(init(9), ("10.0.0.8", 1))) == 1
    assert srv.answer(init(10), ("10.0.0.7", 1)) == [], "total cap"
    assert srv.answer(init(11), same_ip[0]) == [struct.pack("<BI", 1, 11)], "a known address re-Inits within the cap"
    # serve(): ignored datagrams are not saved or printed, one line sums them up
    with tempfile.TemporaryDirectory() as d:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        out = io.StringIO()
        t = threading.Thread(target=lambda: mp.serve([(sock, mp.Server("game"))], d, limit=4, linger=0.3))
        with contextlib.redirect_stdout(out):
            t.start()
            for pkt in (clock, ping, clock, INIT_B34):
                cli.sendto(pkt, sock.getsockname())
            cli.settimeout(2)
            assert cli.recvfrom(100)[0] == bytes.fromhex("01a73f7093")
            t.join(5)
        bins = [f for f in os.listdir(d) if f.endswith(".bin")]
        assert len(bins) == 1, bins                     # only the Init was saved
        assert len(open(os.path.join(d, "log.txt")).read().splitlines()) == 2   # Init in, InitAck out
        assert "ignored 3 datagram(s) from 1 address(es)" in out.getvalue(), out.getvalue()
    # v0.21 (#332): a blocked IP is answered, saved and printed for nothing, and summed up
    import rr3_build_policy as policy
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "blocklist.txt"), "w") as f:
            f.write("ip 127.0.0.0/8  # this test\n")
        bl = policy.Blocklist(os.path.join(d, "blocklist.txt"))
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("127.0.0.1", 0))
        cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        out = io.StringIO()
        t = threading.Thread(target=lambda: mp.serve([(sock, mp.Server("game", blocklist=bl))], d,
                                                     limit=3, linger=0.3))
        with contextlib.redirect_stdout(out):
            t.start()
            for pkt in (INIT_B34, INIT_B34, clock):
                cli.sendto(pkt, sock.getsockname())
            cli.settimeout(0.5)
            try:
                cli.recvfrom(100)
                raise AssertionError("a blocked IP was answered")
            except socket.timeout:
                pass
            t.join(5)
        assert not [f for f in os.listdir(d) if f.endswith(".bin")], "nothing saved"
        assert "blocked 3 datagram(s) (ip 127.0.0.0/8)" in out.getvalue(), out.getvalue()
        assert "<-" not in out.getvalue(), "not printed one by one"

    # v0.16 (8.6): room sizes over the game's 43 slots are refused at start-up
    import subprocess
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rr3_mp_server.py")
    for args in (["--max-players", "44"], ["--min-players", "50"]):
        r = subprocess.run([sys.executable, tool, "--bind", "127.0.0.1", "--port", "0", "--game-port", "0"] + args,
                           capture_output=True, text=True, timeout=20)
        assert r.returncode == 2 and "can't be over 43" in r.stderr, (args, r.returncode, r.stderr)
    assert mp.ROOM_MAX == 43

    # v0.5: car -1 and a bad name. v0.4 raised in tick() and stopped.
    assert [mp.clean_name(n) for n in ("Tom", " Tom ", "", "a" * 25, "T\x00m", "Tóm")] == \
        ["Tom", "Tom", None, None, None, None]
    bad = [bytes([19, 3]) + b"T\x00m", struct.pack("<Bhh", 4, -1, 0), JOIN, COUNT]
    pk2 = [INIT_B34] + [data(i, 0x07, m) for i, m in enumerate(bad)]
    replies, _, _ = run(pk2, game=True, wait=0.4, linger=1.0, min_players=1, start_delay=0.5)
    pays = [r[10:] for rs in replies for r in rs if r[0] == 3]
    # no member id (no message 29): unique id 0x80000001 for slot 0
    assert pays[0] == mp.lobby_record(6, [("Guest", None, 0x80000001)], 0), pays[0].hex()
    assert mp.lobby_record(8, [("Guest", None, 0x80000001)], 0) in pays[1:], [p.hex() for p in pays]

    # A datagram that makes the server fail is dropped; the server goes on.
    class Fails(mp.Server):
        def answer(self, d, addr):
            if d == b"boom":
                raise RuntimeError("test")
            return super().answer(d, addr)
    srv, cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    out = io.StringIO()
    t = threading.Thread(target=lambda: mp.serve([(srv, Fails())], None, limit=2, linger=0.5))
    with contextlib.redirect_stdout(out):
        t.start()
        cli.sendto(b"boom", srv.getsockname())
        cli.sendto(INIT_B34, srv.getsockname())
        cli.settimeout(2)
        assert cli.recvfrom(100)[0] == bytes.fromhex("01a73f7093")
        t.join(5)
    assert "failed, dropped: RuntimeError: test" in out.getvalue(), out.getvalue()

    replies, _, log = run([INIT_B34, data(1, 0x04)], record_only=True)
    assert replies == [[], []], replies
    assert [l.split()[2] for l in log] == ["in", "in"]

    # v0.19 (#280): a join for event e goes to the open room of e-1 / e+1
    check_client_values()
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    cnt = lambda ev: struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, ev)
    A, B, C, D = ("10.1.0.1", 1), ("10.1.0.2", 2), ("10.1.0.3", 3), ("10.1.0.4", 4)
    srv = mp.Server("game", min_players=2, max_players=4, fill_s=30)
    for k, addr in enumerate((A, B, C, D), 1):
        srv.answer(init(0x100 + k), addr)
    srv.answer(dat(0x101, 0, jn(5000)), A)                       # results screen: old slot
    with contextlib.redirect_stdout(io.StringIO()) as log:
        srv.answer(dat(0x102, 0, jn(5001)), B)                   # via the menu: next slot
    assert srv.conns[A].room is srv.conns[B].room, "not merged"
    assert list(srv.rooms) == [(3, 5000, 1)] and srv.conns[B].room.players == [A, B]
    assert "merged into the open room of event 5000" in log.getvalue(), log.getvalue()
    out = srv.answer(dat(0x102, 1, cnt(5001)), B)                # B's poll: count 2, its own event
    assert any(mp.player_count(3, 5001, 2) in r for r in out), out
    with contextlib.redirect_stdout(io.StringIO()):
        srv.answer(dat(0x103, 0, jn(4999)), C)                   # one below, not an OMP event (v0.32): detached
    assert srv.conns[C].room is not srv.conns[A].room and (3, 4999, mp.SELECTOR_LEAGUE) in srv.rooms
    srv.answer(dat(0x104, 0, jn(5003)), D)                       # v0.45 (#1198): league part 3, same slot: merged
    assert srv.conns[D].room is srv.conns[A].room and list(srv.rooms) == [(3, 5000, 1), (3, 4999, mp.SELECTOR_LEAGUE)]
    out = srv.answer(dat(0x104, 1, cnt(5003)), D)                # its poll counts the merged room
    assert any(mp.player_count(3, 5003, 3) in r for r in out), out
    E = ("10.1.0.5", 5)
    srv.answer(init(0x105), E)
    srv.answer(dat(0x105, 0, jn(5004)), E)                       # part 4: not OMP, its own (detached) room
    assert srv.conns[E].room is not srv.conns[A].room and (3, 5004, mp.SELECTOR_LEAGUE) in srv.rooms
    srv = mp.Server("game", min_players=2, max_players=4, fill_s=30)  # v0.45: 8003 and 8001 meet, 9001 doesn't
    for k, addr in enumerate((A, B, C), 1):
        srv.answer(init(0x300 + k), addr)
    with contextlib.redirect_stdout(io.StringIO()):
        srv.answer(dat(0x301, 0, jn(8003)), A)
        srv.answer(dat(0x302, 0, jn(8001)), B)
        srv.answer(dat(0x303, 0, jn(9001)), C)
    assert srv.conns[A].room is srv.conns[B].room and not srv.conns[A].room.detached
    assert srv.conns[C].room is not srv.conns[A].room
    srv = mp.Server("game", min_players=2, max_players=4, fill_s=30)  # other kind: not merged
    for k, addr in enumerate((A, B), 1):
        srv.answer(init(0x200 + k), addr)
    srv.answer(dat(0x201, 0, jn(5000)), A)
    srv.answer(dat(0x202, 0, struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 1, -1, 5001)), B)
    assert srv.conns[A].room is not srv.conns[B].room
    check_leagues()
    check_private_rooms()
    check_admit()
    check_build_range()
    check_selector_rooms()
    check_status()
    check_finish_release()
    check_after_leave()
    check_laps_file()
    check_detached()
    check_replays()
    check_classes()
    check_merge()
    check_grid_timeout()
    check_member_links()
    check_selector_grid_cap()
    check_custom_rooms()
    check_repeat_rooms()
    check_club_rooms()
    check_session_rooms()
    check_custom_room_replays()
    check_custom_room_leaves()
    check_race_now()
    check_public_league_cars()
    check_v055()
    check_roster_bytes()
    check_split()
    check_pos_stats()
    check_relay_delay()
    check_receive_buffer()
    check_stamp_date()
    print("ok")


def check_selector_grid_cap():
    """v0.42 (#1112): a Race Selector P2P room locks at its track's grid seats."""
    assert mp.GRID_SEATS[207] == mp.GRID_SEATS[211] == 14 and mp.GRID_SEATS[212] == mp.GRID_SEATS[216] == 20
    assert mp.GRID_SEATS[26] == 22 and mp.GRID_SEATS[144] == 26
    assert 24 not in mp.GRID_SEATS and 92 not in mp.GRID_SEATS
    assert all(2 <= v < mp.ROOM_MAX for v in mp.GRID_SEATS.values())
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    ev = lambda track, laps: -1000 - 4096 * track - 16 * laps

    def fill(srv, event, n, base):
        """n phones join event; returns their rooms in join order."""
        rooms = []
        for k in range(n):
            addr = (f"10.{base}.{k // 4}.{k % 4 + 1}", 7000 + k)      # MAX_PER_IP 4
            srv.answer(init(base * 1000 + k), addr)
            with contextlib.redirect_stdout(io.StringIO()):
                srv.answer(dat(base * 1000 + k, 0, mid(2000 + base * 100 + k)), addr)
                srv.answer(dat(base * 1000 + k, 1, jn(event)), addr)
            rooms.append(srv.conns[addr].room)
        return rooms

    srv = mp.Server("game", min_players=2, max_players=22, fill_s=30)
    r = fill(srv, ev(210, 3), 15, 1)                          # sebring-johnson, 14 seats
    assert srv.room_max(r[0]) == 14 and r[0].lobby and all(x is r[0] for x in r[:14]), "locks at 14"
    assert r[14] is not r[0] and not r[14].lobby, "the 15th phone gets a new room"
    r = fill(srv, ev(26, 3), 22, 2)                           # Spa, 22 seats
    # v0.56 (#1112): 22 "Guest" slots are 11 + 22 * 27 = 605 roster bytes: the room locks at 18 (497)
    assert srv.room_max(r[0]) == 22 and r[0].lobby and all(x is r[0] for x in r[:18])
    assert all(x is r[18] for x in r[18:]) and not r[18].lobby and len(r[0].players) == 18
    r = fill(srv, ev(24, 3), 17, 3)                           # Bathurst, 44 seats: --max-players
    assert srv.room_max(r[0]) == 22 and not r[0].lobby
    r = fill(srv, 5000, 3, 4)                                 # OMP room: --max-players
    assert srv.room_max(r[0]) == 22 and not r[0].lobby
    srv = mp.Server("game", min_players=16, max_players=22, fill_s=30)
    room = mp.Room(3, ev(210, 3), mp.SELECTOR_LEAGUE)
    assert srv.room_max(room) == 16, "never below --min-players"
    srv = mp.Server("game", min_players=2, max_players=10, fill_s=30)
    assert srv.room_max(mp.Room(3, ev(26, 3), 0)) == 10, "a smaller --max-players wins"
    assert srv.room_max(mp.Room(3, -1029, 0)) == 10, "an event that doesn't decode keeps --max-players"


def check_leagues():
    """v0.23 (#264): rooms split by the league rr3_cc_server.py served."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    cnt = lambda ev: struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, ev)
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    A, B, C, D, E = (("10.2.0.%d" % k, k) for k in range(1, 6))
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "rr3-omp-leagues.json")
        json.dump({"1001": {"pick": 0, "served": 2, "at": 1}, "900002": {"pick": 0, "served": 2, "at": 1},
                   "900003": {"pick": 1, "served": 1, "at": 1}, "1004": {"served": 2}, "900009": {"served": 7}}, open(path, "w"))
        lg = mp.Leagues(path)
        assert [lg.league(m) for m in (1001, 900003, 900009, 4242, None)] == [2, 1, 1, 1, 1]
        assert mp.Leagues(os.path.join(d, "missing.json")).league(1001) == 1
        open(os.path.join(d, "bad.json"), "w").write("{not json")
        assert mp.Leagues(os.path.join(d, "bad.json")).league(1001) == 1
        srv = mp.Server("game", min_players=2, max_players=4, fill_s=30, leagues=lg)
        for k, addr in enumerate((A, B, C, D, E), 1):
            srv.answer(init(0x300 + k), addr)
        for k, (addr, m) in enumerate(((A, 1001), (B, 900003), (C, 900002)), 1):
            srv.answer(dat(0x300 + k, 0, mid(m)), addr)
            srv.answer(dat(0x300 + k, 1, jn(5000)), addr)
        assert srv.conns[A].room is srv.conns[C].room and srv.conns[A].room.league == 2
        assert srv.conns[B].room is not srv.conns[A].room and srv.conns[B].room.league == 1
        assert sorted(srv.rooms) == [(3, 5000, 1), (3, 5000, 2)], srv.rooms
        out = srv.answer(dat(0x302, 2, cnt(5000)), B)           # B counts its own league's room
        assert any(mp.player_count(3, 5000, 1) in r for r in out), out
        # a join before the member id waits for it, then goes to its league
        srv.answer(dat(0x304, 0, jn(5000)), D)
        assert srv.conns[D].room is None and srv.conns[D].held
        srv.answer(dat(0x304, 1, mid(1004)), D)
        assert srv.conns[D].room is srv.conns[A].room and srv.conns[D].held is None
        # no 29 within JOIN_HOLD_S: league 1
        srv.answer(dat(0x305, 0, jn(5000)), E)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            srv.tick(time.monotonic() + mp.JOIN_HOLD_S + 0.1)
        assert srv.conns[E].room is srv.conns[B].room, "held join not placed in league 1"
        assert "without a member id" in log.getvalue(), log.getvalue()
        # a member id another connected phone already uses: league 1
        F = ("10.2.0.6", 6)
        srv.answer(init(0x306), F)
        srv.answer(dat(0x306, 0, mid(1001)), F)
        srv.answer(dat(0x306, 1, jn(6001)), F)
        assert srv.conns[F].room.league == 1
        # no league reader (--no-leagues): one room, no hold
        srv = mp.Server("game", min_players=3)
        srv.answer(init(0x401), A)
        srv.answer(dat(0x401, 0, jn(5000)), A)
        assert srv.conns[A].room is not None and list(srv.rooms) == [(3, 5000, 1)]


def check_selector_rooms():
    """v0.26 (#469): Race Selector P2P joins get exact rooms; locked ones go to --selector-rooms."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    cnt = lambda ev: struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, ev)
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    ev = lambda track, laps: -1000 - 4096 * track - 16 * laps
    assert mp.selector_choice(-107576) == (26, 5) and mp.selector_choice(ev(0, 1)) == (0, 1)
    assert mp.selector_choice(ev(300, 99)) == (300, 99)
    for e in (-1000, -1001, -1029, -1717590329 & 0x7FFFFFFF, 5000, 5001, 6001, 0, -999, ev(26, 5) + 8,
              ev(26, 0), -1000 - 4096 * 26 - 16 * 100):
        assert mp.selector_choice(e) is None, e
    A, B, C, D, E, F = (("10.3.0.%d" % k, k) for k in range(1, 7))
    with tempfile.TemporaryDirectory() as d:
        lpath, spath = os.path.join(d, "rr3-omp-leagues.json"), os.path.join(d, "rr3-omp-selector-rooms.json")
        json.dump({"1001": {"served": 2}, "900002": {"served": 1}}, open(lpath, "w"))
        old = int(time.time()) - mp.SELECTOR_KEEP_S - 60
        json.dump({f"{old}-1": {"members": [7, 8], "track": 1, "laps": 1, "event": ev(1, 1), "created": old},
                   "1-1": {"members": [9], "track": 2, "laps": 2, "event": ev(2, 2), "created": int(time.time())}},
                  open(spath, "w"))
        srv = mp.Server("game", min_players=2, max_players=4, fill_s=10, leagues=mp.Leagues(lpath),
                        selector_path=spath)
        assert len(srv.selector_rooms) == 2                     # read back at start
        for k, addr in enumerate((A, B, C, D, E, F), 1):
            srv.answer(init(0x500 + k), addr)
        # different leagues, same track and laps: one room (no league split)
        srv.answer(dat(0x501, 0, mid(1001)), A)
        srv.answer(dat(0x501, 1, jn(ev(26, 5))), A)
        srv.answer(dat(0x502, 0, mid(900002)), B)
        srv.answer(dat(0x502, 1, jn(ev(26, 5))), B)
        assert srv.conns[A].room is srv.conns[B].room and srv.conns[A].room.league == mp.SELECTOR_LEAGUE
        # one lap more, or another track: rooms of their own; one apart: no +-1 merge either
        for k, (addr, e) in enumerate(((C, ev(26, 6)), (D, ev(27, 5)), (E, -1000), (F, -1001)), 3):
            srv.answer(dat(0x500 + k, 0, mid(M(k))), addr)
            srv.answer(dat(0x500 + k, 1, jn(e)), addr)
        rooms = {srv.conns[x].room for x in (A, C, D, E, F)}
        assert None not in rooms and len(rooms) == 5, [r and r.event for r in rooms]
        out = srv.answer(dat(0x503, 2, cnt(ev(26, 6))), C)       # its own room: 1, not A's 2
        assert any(mp.player_count(3, ev(26, 6), 1) in r for r in out), out
        out = srv.answer(dat(0x501, 2, cnt(ev(26, 5))), A)
        assert any(mp.player_count(3, ev(26, 5), 2) in r for r in out), out
        # OMP events still merge +-1 and keep the league split (v0.19, v0.23)
        assert srv.find_room(3, 5000, 2) is None
        # the rooms lock (fill time over, before the idle limit): written for CC, the stale entry dropped
        with contextlib.redirect_stdout(io.StringIO()) as log:
            srv.tick(time.monotonic() + 11)
        assert "OMP selector room (event -107576: track 26, laps 5) locked with 2 player(s), members 1001, 900002" \
            in log.getvalue(), log.getvalue()
        saved = json.load(open(spath))
        assert f"{old}-1" not in saved and "1-1" in saved, saved
        new = [v for k, v in saved.items() if k != "1-1"]
        assert len(new) == 1 and new[0]["members"] == [1001, 900002] and new[0]["track"] == 26 \
            and new[0]["laps"] == 5 and new[0]["event"] == -107576, saved
        # without --selector-rooms: rooms as above, nothing written
        srv = mp.Server("game", min_players=2)
        for k, addr in enumerate((A, B), 1):
            srv.answer(init(0x600 + k), addr)
            with contextlib.redirect_stdout(io.StringIO()):
                srv.answer(dat(0x600 + k, 0, jn(ev(3, 3))), addr)
        assert srv.conns[A].room is srv.conns[B].room and srv.conns[A].room.lobby


def check_admit():
    """v0.25 (#452 phase 2): --admit-file, CC's admitted IPs, gates the hello and the game port."""
    import rr3_build_policy as policy
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    A, B = ("10.2.0.1", 5001), ("10.3.0.2", 5002)     # v0.29: B in another /24
    servers = mp.game_servers("198.51.100.8", 62001)   # v0.54 (#1362): Server's default game port
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "rr3-admit.json")
        now = [1_800_000_000.0]
        reader = mp.RangeAdmitFile(path, clock=lambda: now[0], log=lambda m: None)
        master = mp.Server("master", game_host="198.51.100.8", admit=reader)
        game = mp.Server("game", admit=reader)
        # no file yet: nobody, on either port
        master.answer(init(0x501), A)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            out = master.answer(dat(0x501, 0, HELLO), A)
            assert game.answer(init(0x601), A) == [], "game port: no file, nobody"
        assert not any(servers in r for r in out) and A not in master.conns, "hello refused"
        assert "OMP master denied 10.2.0.1 (build unknown): not admitted by CC" in log.getvalue(), log.getvalue()
        assert "OMP game port denied 10.2.0.1: not admitted by CC" in log.getvalue(), log.getvalue()
        # CC admits A (an allowed, attested sync): A gets the game server list and the game port
        policy.AdmitFile(path, clock=lambda: now[0], write_s=0).add("ip:10.2.0.1", "PRR b52-alpha")
        master.answer(init(0x502), A)
        out = master.answer(dat(0x502, 0, HELLO), A)
        assert any(servers in r for r in out), out
        assert game.answer(init(0x602), A) == [struct.pack("<BI", mp.INIT_ACK, 0x602)]
        # B, not admitted, is still refused on both ports
        master.answer(init(0x503), B)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            out = master.answer(dat(0x503, 0, HELLO), B)
            assert game.answer(init(0x603), B) == []
        assert not any(servers in r for r in out) and B not in master.conns
        assert "10.3.0.2" in log.getvalue() and "10.2.0.1" not in log.getvalue(), log.getvalue()
        assert re.search(r"\[----\] \d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3} OMP master denied 10\.3\.0\.2",
                         log.getvalue()), "v0.29: refusal lines carry the time (v0.71: and the date)"
        # v0.29 (#614): carrier NAT. C (10.2.0.250) is in A's /24: admitted by range, on both ports
        C = ("10.2.0.250", 5003)
        master.answer(init(0x506), C)
        with contextlib.redirect_stdout(io.StringIO()) as log:
            out = master.answer(dat(0x506, 0, HELLO), C)
            assert game.answer(init(0x606), C) == [struct.pack("<BI", mp.INIT_ACK, 0x606)]
        assert any(servers in r for r in out), out
        assert "OMP master: 10.2.0.250 admitted by range (10.2.0.0/24, PRR b52-alpha)" in log.getvalue(), log.getvalue()
        assert "OMP game port: 10.2.0.250 admitted by range" in log.getvalue(), log.getvalue()
        # IPv6: an admitted /64 lets in another address of it, not of the next /64
        policy.AdmitFile(path, clock=lambda: now[0], write_s=0).add("ip:2001:db8:0:1::5", "PRR b55-stable")
        with contextlib.redirect_stdout(io.StringIO()):
            assert game.answer(init(0x607), ("2001:db8:0:1::99", 5004)) == [struct.pack("<BI", mp.INIT_ACK, 0x607)]
            assert game.answer(init(0x608), ("2001:db8:0:2::99", 5005)) == []
        # 15 min after CC's last admit, A is out again
        now[0] += policy.CACHE_S + 1
        master.answer(init(0x504), A)
        with contextlib.redirect_stdout(io.StringIO()):
            out = master.answer(dat(0x504, 0, HELLO), A)
            assert game.answer(init(0x604), A) == []
        assert not any(servers in r for r in out), "expired"
    # without --admit-file nothing changes (as v0.24)
    master = mp.Server("master", game_host="198.51.100.8")
    master.answer(init(0x505), B)
    assert any(servers in r for r in master.answer(dat(0x505, 0, HELLO), B))


def check_build_range():
    """v0.29 (#614): the game port takes the build label the master saw from
    another address of the same /24 (carrier NAT); not from another /24."""
    import rr3_build_policy as policy
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    hello = (struct.pack("<BIII", 25, 31, 0, 7469) + mp.string("Real Racing 3 14.0.1 [PRR b55-stable]")
             + struct.pack("<III", 1, 2, 3))
    assert mp.build_tag_from_hello(hello) == "PRR b55-stable"
    with tempfile.TemporaryDirectory() as d:
        allow = os.path.join(d, "allow.txt")
        with open(allow, "w") as f:
            f.write("PRR b55-stable\n")
        gate = policy.BuildGate(policy.BuildAllowlist(allow))
        master = mp.Server("master", game_host="198.51.100.8", build_policy=gate)
        game = mp.Server("game", build_policy=gate)
        M, G, X = ("10.9.8.252", 6001), ("10.9.8.250", 6002), ("10.9.9.250", 6003)
        master.answer(init(0x701), M)
        with contextlib.redirect_stdout(io.StringIO()):
            assert any(mp.game_servers("198.51.100.8", 62001) in r for r in master.answer(dat(0x701, 0, hello), M))
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert game.answer(init(0x702), G) == [struct.pack("<BI", mp.INIT_ACK, 0x702)]
            assert game.answer(init(0x703), X) == []
        assert "OMP game port: build PRR b55-stable for 10.9.8.250 admitted by range (10.9.8.0/24)" in log.getvalue()
        assert "OMP game port denied build unknown from 10.9.9.250" in log.getvalue(), log.getvalue()
        # v0.48 (#1109): a room / invite link goes straight to the game port, no hello on the master:
        # with --admit-file the label CC admitted the address with counts, if the allowlist allows it
        apath = os.path.join(d, "rr3-admit.json")
        now = [1_800_000_000.0]
        reader = mp.RangeAdmitFile(apath, clock=lambda: now[0], log=lambda m: None)
        game2 = mp.Server("game", build_policy=policy.BuildGate(policy.BuildAllowlist(allow)), admit=reader)
        L, O, N = ("10.7.0.5", 6101), ("10.7.1.5", 6102), ("10.7.2.5", 6103)
        w = policy.AdmitFile(apath, clock=lambda: now[0], write_s=0)
        w.add("ip:10.7.0.5", "PRR b55-stable")
        w.add("ip:10.7.1.5", "PRR b40-old")
        with contextlib.redirect_stdout(io.StringIO()) as log:
            assert game2.answer(init(0x711), L) == [struct.pack("<BI", mp.INIT_ACK, 0x711)], "CC's label, allowed"
            assert game2.answer(init(0x712), O) == [], "CC's label is not on the allowlist"
            assert game2.answer(init(0x713), N) == [], "not admitted by CC either"
        assert "10.7.0.5 had no hello on the master; build PRR b55-stable from CC's admit file" in log.getvalue()
        assert log.getvalue().count("OMP game port denied build unknown") == 2, log.getvalue()
        with contextlib.redirect_stdout(io.StringIO()) as log:      # remembered: no second lookup line
            assert game2.answer(init(0x714), ("10.7.0.5", 6104)) == [struct.pack("<BI", mp.INIT_ACK, 0x714)]
        assert "no hello" not in log.getvalue(), log.getvalue()
    assert mp.range_key(("::ffff:192.0.2.9",)) == "net:192.0.2.0/24" and mp.range_key(("nope",)) is None


def check_private_rooms():
    """v0.24 (#427): private rooms for OMP invites."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    req = lambda size: bytes.fromhex("30 03 00 00 00 00") + struct.pack("<I", size)   # as logged 2026-11-06
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c, paint: struct.pack("<Bhh", mp.MSG_CAR, c, paint)   # 04 ff ff ff ff = car -1 paint -1
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])

    def payloads(out):
        return [d[10:] for d in out if d[:1] == bytes([3])]

    def invite_room(out):
        p = [x for x in payloads(out) if x[:1] == bytes([mp.MSG_INVITE_ROOM])]
        assert len(p) == 1, out
        return struct.unpack_from("<iBI", p[0], 1)

    H, F, G, X, Y, Z = (("10.3.0.%d" % k, k) for k in range(1, 7))
    with tempfile.TemporaryDirectory() as d:
        lpath, ipath, ppath = (os.path.join(d, f) for f in ("leagues.json", "invites.json", "private.json"))
        json.dump({"1000": {"served": 1}, "1001": {"served": 1}, "900002": {"served": 2}, "900003": {"served": 1},
                   "1004": {"served": 1}, "900005": {"served": 1}}, open(lpath, "w"))
        srv = mp.Server("game", min_players=2, start_delay=0, leagues=mp.Leagues(lpath),
                        invites=mp.Invites(ipath), private_path=ppath)
        for k, (addr, m) in enumerate(((H, 1000), (F, 1001), (G, 900002), (X, 900003), (Y, 1004), (Z, 900005)), 1):
            srv.answer(init(0x500 + k), addr)
            srv.answer(dat(0x500 + k, 0, mid(m)), addr)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            for bad in (1, 44):                               # sizes the game can't seat: ok 0
                assert invite_room(srv.answer(dat(0x501, 1, req(bad)), H)) == (0, 0, 0)
            rid, ok, key = invite_room(srv.answer(dat(0x501, 2, req(2)), H))
            assert rid > 0 and ok == 1 and key > 0, (rid, ok, key)
            assert json.load(open(ppath))[str(rid)]["size"] == 2
            assert srv.answer(dat(0x501, 3, join(rid, key)), H)[0][:1] == bytes([4])   # acked, seated
            assert srv.conns[H].room.private and srv.conns[H].room.players == [H]
            out = srv.answer(dat(0x501, 4, struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, 6001)), H)
            assert any(mp.player_count(3, 6001, 1) in d for d in out), out        # 59 counts the room
            # refusals: wrong key, unknown room, another league
            for addr, cid, pay in ((F, 0x502, join(rid, key ^ 1)), (F, 0x502, join(rid + 1, key)),
                                   (G, 0x503, join(rid, key))):
                assert unavailable in payloads(srv.answer(dat(cid, 1, pay), addr)), pay
            assert srv.conns[F].room is None and srv.conns[G].room is None
            # the invite list from CC: X is not on it, F is
            json.dump({str(rid): {"members": [1001]}}, open(ipath, "w"))
            assert unavailable in payloads(srv.answer(dat(0x504, 1, join(rid, key)), X))
            # v0.27: full, but no roster until every phone has a car (the invitee joins
            # from the popup with car -1, as logged 2026-11-08, then picks one)
            srv.answer(dat(0x501, 9, car(120, 4)), H)
            out = srv.answer(dat(0x502, 2, join(rid, key)), F)
            assert not any(x[:1] == bytes([mp.MSG_LOBBY_SETTINGS]) for x in payloads(out)), out
            assert srv.conns[F].room is srv.private[rid] and not srv.private[rid].lobby
            e = json.load(open(ppath))[str(rid)]                            # v0.38 (#1072): host's card
            assert e["members"] == [1000, 1001] and e["ready"] == [1000], e
            assert e["expires"] == e["created"] + mp.PRIVATE_TTL_S, e
            out = srv.answer(dat(0x502, 3, car(-1, -1)), F)                  # still no car
            assert not any(x[:1] == bytes([mp.MSG_LOBBY_SETTINGS]) for x in payloads(out)), out
            assert json.load(open(ppath))[str(rid)]["ready"] == [1000]
            out = srv.answer(dat(0x502, 4, car(336, 0)), F)                  # its car: roster to both
            assert any(x[:1] == bytes([mp.MSG_LOBBY_SETTINGS]) for x in payloads(out)), out
            roster = [x for x in payloads(out) if x[:1] == bytes([mp.MSG_LOBBY_SETTINGS])][0]
            assert struct.unpack_from("<I", roster, 1)[0] & mp.LOBBY_CAR, "roster must carry the cars"
            room = srv.conns[F].room
            assert room is srv.conns[H].room and room.lobby and rid not in srv.private
            assert any(a == H and d[10:11] == bytes([mp.MSG_LOBBY_SETTINGS]) for a, d in srv.pending)
            assert json.load(open(ppath)) == {}
            assert unavailable in payloads(srv.answer(dat(0x504, 2, join(rid, key)), X))   # started: gone
            srv.pending.clear()
            # the host leaving closes a room still filling; 47 to the friend
            os.remove(ipath)                                                    # no list: the key admits
            rid2, _ok, key2 = invite_room(srv.answer(dat(0x501, 5, req(3)), H))
            srv.answer(dat(0x501, 6, join(rid2, key2)), H)
            srv.answer(dat(0x504, 3, join(rid2, key2)), X)
            assert srv.conns[X].room is srv.private[rid2]
            srv.answer(struct.pack("<BII", mp.ABORT, 0, 0x501), H)
            assert rid2 not in srv.private and srv.conns[X].room is None
            assert any(a == X and d[10:] == unavailable for a, d in srv.pending), srv.pending
            srv.pending.clear()
            # v0.49 (#1109): a clock sync just after the Abort is answered (the link join of
            # 2026-11-29 went on with one and got nothing); the connection stays gone until Data
            with contextlib.redirect_stdout(io.StringIO()) as clog:
                got = srv.answer(bytes([mp.CLOCK_SYNC]), H)
            assert len(got) == 1 and got[0][0] == mp.CLOCK_SYNC_ACK and H not in srv.conns, got
            assert "sent a ClockSync after aborting connection 0x00000501: answered" in clog.getvalue()
            assert srv.answer(bytes([mp.CLOCK_SYNC]), ("10.9.9.9", 1)) == [], "a stranger: still nothing"
            # Data on the just-aborted connection id restores it (the invitee's reconnect)
            srv.answer(dat(0x501, 7, mid(1000)), H)
            assert H in srv.conns and srv.conns[H].id == 0x501 and srv.conns[H].member == 1000
            srv.answer(struct.pack("<BII", mp.ABORT, 0, 0x501), H)
            srv.tick(time.monotonic() + mp.RECONNECT_S + 1)
            srv.answer(dat(0x501, 8, mid(1000)), H)
            assert H not in srv.conns                                  # too late: not restored
            assert srv.answer(bytes([mp.CLOCK_SYNC]), H) == [], "too late: no clock sync answer either"
            srv.answer(init(0x512), H)                                  # a new Init forgets 0x512's
            srv.answer(init(0x513), H)                                  # predecessor (server-side drop)
            srv.answer(dat(0x512, 0, mid(1000)), H)
            assert srv.conns[H].id == 0x513, "a connection the server dropped must not come back"
            srv.forget(H, restorable=False)
            srv.answer(init(0x511), H)
            srv.answer(dat(0x511, 0, mid(1000)), H)
            # not full after --private-ttl: closed
            rid3, _ok, key3 = invite_room(srv.answer(dat(0x511, 1, req(2)), H))
            srv.answer(dat(0x511, 2, join(rid3, key3)), H)
            srv.private[rid3].created -= mp.PRIVATE_TTL_S + 1             # as if 15 min passed
            srv.tick()
            assert rid3 not in srv.private and srv.conns[H].room is None
            # v0.38 (#1072): the host's Cancel room on the site closes it; 47 to its phones
            rid4, _ok, key4 = invite_room(srv.answer(dat(0x511, 3, req(2)), H))
            srv.answer(dat(0x511, 4, join(rid4, key4)), H)
            json.dump({str(rid4): {"members": [900003], "cancelled": False}}, open(ipath, "w"))
            srv.tick()
            assert rid4 in srv.private, "not cancelled: stays open"
            srv.pending.clear()
            json.dump({str(rid4): {"members": [900003], "cancelled": True}}, open(ipath, "w"))
            os.utime(ipath, (time.time() + 5, time.time() + 5))                # a new mtime for the re-read
            srv.tick()
            assert rid4 not in srv.private and srv.conns[H].room is None
            assert str(rid4) not in json.load(open(ppath))
            # v0.39 (#961): an invitee's car outside the room league's cars: 47, out of the room
            rid5, _ok, key5 = invite_room(srv.answer(dat(0x505, 1, req(2)), Y))
            srv.answer(dat(0x505, 2, join(rid5, key5)), Y)
            json.dump({str(rid5): {"members": [900005], "cars": [336, 337]}}, open(ipath, "w"))
            os.utime(ipath, (time.time() + 10, time.time() + 10))
            out = srv.answer(dat(0x505, 3, car(120, 0)), Y)                  # the host: never checked
            assert unavailable not in payloads(out) and srv.conns[Y].car == 120
            srv.answer(dat(0x506, 1, join(rid5, key5)), Z)
            assert srv.conns[Z].room is srv.private[rid5]
            out = srv.answer(dat(0x506, 2, car(-1, -1)), Z)                  # no car yet: fine
            assert unavailable not in payloads(out) and srv.conns[Z].room is srv.private[rid5]
            out = srv.answer(dat(0x506, 3, car(120, 0)), Z)                  # another league's car
            assert unavailable in payloads(out) and srv.conns[Z].room is None and srv.conns[Z].car is None
            assert srv.private[rid5].players == [Y]
            assert json.load(open(ppath))[str(rid5)]["members"] == [1004]
            srv.answer(dat(0x506, 4, join(rid5, key5)), Z)                     # back after a sync
            out = srv.answer(dat(0x506, 5, car(336, 0)), Z)
            assert any(x[:1] == bytes([mp.MSG_LOBBY_SETTINGS]) for x in payloads(out)), out   # roster: it races
            assert rid5 not in srv.private
            srv.pending.clear()
            rid6, _ok, key6 = invite_room(srv.answer(dat(0x505, 4, req(2)), Y))   # no "cars": any car
            srv.answer(dat(0x505, 5, join(rid6, key6)), Y)
            json.dump({str(rid6): {"members": [900005]}}, open(ipath, "w"))
            os.utime(ipath, (time.time() + 20, time.time() + 20))
            srv.answer(dat(0x506, 6, join(rid6, key6)), Z)
            out = srv.answer(dat(0x506, 7, car(120, 0)), Z)
            assert unavailable not in payloads(out), out
        text = log.getvalue()
        for want in ("invite room refused: size 1", "wrong pass key", "no such room", "league 2, the room is league 1",
                     "member 900003 not invited", "closed: the host left", "restored", "not full after",
                     "closed: the host cancelled on the site", "full, waiting for a car from member(s) 1001",
                     "member 900005 taken out: car 120 is not in the room's league 1 cars"):
            assert want in text, (want, text)
    # serve(): the ignored summary shows one datagram
    s1 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s1.bind(("127.0.0.1", 0))
    port = s1.getsockname()[1]
    srv = mp.Server("game")
    out = io.StringIO()

    def go():
        with contextlib.redirect_stdout(out):
            mp.serve([(s1, srv)], None, limit=1)
    t = threading.Thread(target=go)
    t.start()
    cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    cli.sendto(struct.pack("<BIBI", 3, 0x9, 0x03, 0) + b"\x0c", ("127.0.0.1", port))   # unreliable: no ack
    t.join(5)
    assert "e.g. 127.0.0.1:" in out.getvalue() and "03 09 00 00 00 03" in out.getvalue(), out.getvalue()


def check_status():
    """v0.28 (#374, #542): --status-file with counts and the open rooms."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    req = lambda size: bytes.fromhex("30 03 00 00 00 00") + struct.pack("<I", size)
    A, B, C, D, E, F = (("10.4.0.%d" % k, 40 + k) for k in range(1, 7))
    with tempfile.TemporaryDirectory() as d:
        spath = os.path.join(d, "mp-status.json")
        srv = mp.Server("game", min_players=2, max_players=3, fill_s=30, start_delay=0,
                        private_path=os.path.join(d, "private.json"), status_path=spath)
        with contextlib.redirect_stdout(io.StringIO()):
            # A, B, C fill event 5000 (max 3: locks); B claims A's member id, C is in the no-member range
            for k, (addr, m) in enumerate(((A, 1001), (B, 1001), (C, mp.UID_NO_MEMBER + 5)), 1):
                srv.answer(init(0x600 + k), addr)
                srv.answer(dat(0x600 + k, 0, mid(m)), addr)
                srv.answer(dat(0x600 + k, 1, jn(5000)), addr)
            locked = srv.conns[A].room
            assert locked.lobby and (3, 5000, 1) not in srv.rooms       # in neither dict: from conns
            srv.answer(init(0x604), D)                                  # D: a public room still filling
            srv.answer(dat(0x604, 0, mid(1004)), D)
            srv.answer(dat(0x604, 1, jn(5100)), D)
            srv.answer(init(0x605), E)                                  # E: a private invite room of 2
            srv.answer(dat(0x605, 0, mid(900005)), E)
            rid, _ok, key = struct.unpack_from("<iBI", [x[10:] for x in srv.answer(dat(0x605, 1, req(2)), E)
                                                        if x[10:11] == bytes([mp.MSG_INVITE_ROOM])][0], 1)
            srv.answer(dat(0x605, 2, struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)), E)
            srv.answer(init(0x606), F)                                  # F: a Race Selector room (v0.32: not listed)
            srv.answer(dat(0x606, 0, mid(1006)), F)
            srv.answer(dat(0x606, 1, jn(-1000 - 4096 * 26 - 16 * 5)), F)
            srv.rooms[(3, 5100, 1)].created -= 125                       # D has waited 2 min
            srv.answer(init(0x607), ("10.4.0.7", 47))                    # G: no member id, a new room
            srv.answer(dat(0x607, 0, jn(5000)), ("10.4.0.7", 47))         # (event 5000's is locked)
            assert not os.path.exists(spath)
            srv.tick()                                                   # writes; locked room starts (delay 0)
        st = json.load(open(spath))
        assert st["version"] == mp.VERSION and abs(st["updated"] - time.time()) < 5
        assert st["rooms"] == 4 and st["in_rooms"] == 6 and st["searching"] == 3, st     # v0.32 (#689): F not counted
        by = {(r["state"], r["private"], r["max"], len(r["members"])): r for r in st["room_list"]}
        assert sorted(by) == [("filling", False, 3, 0), ("filling", False, 3, 1), ("filling", True, 2, 1),
                              ("started", False, 3, 1)], sorted(by)
        pub = by[("filling", False, 3, 1)]
        assert pub == {"state": "filling", "private": False, "league": 1, "players": 1, "max": 3,
                       "seconds": 125, "members": [1004]}, pub
        assert st["room_list"][0]["seconds"] == 125                     # oldest first
        assert by[("started", False, 3, 1)]["members"] == [1001], "duplicate / no-member ids must be left out"
        assert by[("started", False, 3, 1)]["players"] == 3
        assert by[("filling", True, 2, 1)]["members"] == [900005] and by[("filling", True, 2, 1)]["league"] == 1
        assert "1006" not in json.dumps(st), "v0.32 (#689): no selector room in the status file"
        text = open(spath).read()
        for bad in ("10.4.0", "track", "name", "room_id", "key"):
            assert bad not in text, (bad, text)
        no_version = json.dumps({k: v for k, v in st.items() if k != "version"})    # "0.41" is not port 41
        numbers = {int(n) for n in re.findall(r"\d+", no_version)}
        assert not numbers & {rid, key, 41, 42, 43, 44, 45, 46, 0x601, 0x605}, ("ids, ports or keys in the file", text)
        assert not os.path.exists(spath + ".tmp")
        # not again before STATUS_S; then again, and a room left by its phones is gone
        os.remove(spath)
        srv.tick()
        assert not os.path.exists(spath)
        for addr in (A, B, C):
            srv.forget(addr)
        srv.tick(time.monotonic() + mp.STATUS_S + 1)
        st = json.load(open(spath))
        assert st["rooms"] == 3 and all(r["state"] == "filling" for r in st["room_list"]), st
        # a write error is printed, never fatal
        srv.status_path = os.path.join(d, "new-dir", "mp-status.json")      # a missing folder is made
        srv.tick(time.monotonic() + 3 * mp.STATUS_S)
        assert json.load(open(srv.status_path))["version"] == mp.VERSION
        open(os.path.join(d, "a-file"), "w").close()
        srv.status_path = os.path.join(d, "a-file", "mp-status.json")      # can't be made: printed
        with contextlib.redirect_stdout(io.StringIO()) as log:
            srv.tick(time.monotonic() + 5 * mp.STATUS_S)
        assert "could not write" in log.getvalue()
    # without --status-file nothing is written
    srv = mp.Server("game")
    srv.tick()
    assert srv.status_path is None


def check_client_values():
    """v0.22 (issue #143 item 5)."""
    a, b = ("1.2.3.4", 1), ("5.6.7.8", 2)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)

    def room(**kw):
        srv = mp.Server("game", min_players=2, start_delay=0, **kw)
        for addr, cid, member in ((a, 0x11, 1000), (b, 0x22, 1001)):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, member) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + car(483 if addr == a else 999), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        return srv

    with tempfile.TemporaryDirectory() as d:
        mem, usr, nam = (os.path.join(d, f) for f in ("m.json", "u.json", "n.json"))
        json.dump({"next": 900002, "members": {"h:aaaa1234": 1000, "h:bbbb5678": 1001}}, open(mem, "w"))
        json.dump({"h:aaaa1234": "bad\x1bname"}, open(usr, "w"))
        json.dump({"h:bbbb5678": "\u00e9t\u00e9"}, open(nam, "w"))
        names = mp.Names(mem, usr, nam)
        assert (names.name(1000), names.name(1001)) == ("Racer 1234", "Racer 5678"), \
            (names.name(1000), names.name(1001))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            srv = room(names=names, cars=frozenset([483]))
        assert "OMP car 999 from 5.6.7.8:2 is not in the car list" in out.getvalue(), out.getvalue()
        players = [srv.player(x, i) for i, x in enumerate((a, b))]
        assert [(n, c) for n, c, _ in players] == [("Racer 1234", 483), ("Racer 5678", None)], players
        assert [c for _, c, _ in [room().player(x, i) for i, x in enumerate((a, b))]] == [483, 999]

    to_b = lambda: [d[17:] for x, d in srv.tick() if x == b and d[0] == 3]
    send = lambda msg, seq: srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 10 + seq) + msg, a)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        srv = room()
        good = [bytes([9]) + struct.pack("<I", 0), bytes.fromhex("3901f4010000"),
                bytes([35]) + mp.address("10.0.0.1", 60001)]
        for i, msg in enumerate(good):                                  # A is slot 0
            send(msg, i)
            assert to_b() == [msg], f"{msg.hex()} not relayed"
        for i, msg in enumerate((bytes([9]) + struct.pack("<I", 1), bytes.fromhex("3902f4010000"),
                                 bytes([9]) + struct.pack("<I", 7))):
            send(msg, 5 + i)
            assert to_b() == [], f"{msg.hex()} relayed"
        other = bytes([35]) + mp.address("10.0.0.2", 60001)           # names B: log only
        send(other, 9)
        send(other, 10)
        assert to_b() == [other, other], "35 naming another slot not relayed"
    log = out.getvalue()
    assert "not relayed: msg 9 from 1.2.3.4:1 (slot 0): slot 1, not the sender's 0" in log, log
    assert "msg 57 from 1.2.3.4:1 (slot 0): on/off byte 2" in log, log
    assert log.count("msg 9 from") == 1, "printed more than once"
    assert log.count("msg 35 from 1.2.3.4:1 (slot 0) names 10.0.0.2:60001") == 1, log

    real = mp.load_cars(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tables",
                                     "car-index.csv"))
    assert len(real) == 540 and 483 in real
    with tempfile.TemporaryDirectory() as d:
        bad = os.path.join(d, "bad.csv")
        open(bad, "w").write("id\n2\n")
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                                                         "rr3_mp_server.py"), "--cars", bad, "--port", "0",
                            "--game-port", "0"], capture_output=True, text=True, timeout=20)
        assert r.returncode != 0 and "--cars" in r.stderr, r.stderr


def check_pos_stats():
    """v0.66 (#1638): one "OMP positions:" line per phone and race."""
    a, b, c = ("1.2.3.4", 1), ("1.2.3.5", 2), ("1.2.3.6", 3)
    cids = {a: 0x11, b: 0x22, c: 0x33}
    pos = bytes([12]) + bytes(31)
    assert len(pos) == mp.RELAYED[12]

    def room():
        srv = mp.Server("game", min_players=3, start_delay=0)
        for k, (addr, cid) in enumerate(cids.items()):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        return srv

    def unrel(addr, seq, pay=pos):
        return struct.pack("<BIBI", 3, cids[addr], 3, seq) + pay

    # PosStats alone: 4 arrivals at 0, 0.2, 0.7, 1.9 s, sequences 10, 11, 13, 16 (12, 14, 15 lost)
    st = mp.PosStats()
    for t, q in ((0.0, 10), (0.2, 11), (0.7, 13), (1.9, 16)):
        st.add(100 + t, q)
    assert st.n == 4 and st.slow == 2 and st.long == 1 and round(st.gap_max) == 1200, vars(st)
    assert st.lost() == (3, 7), st.lost()
    line = st.line()
    assert "4 received in 1.9 s (1.58/s), mean gap 633 ms, max 1200 ms, gaps >400 ms 2, >1000 ms 1" in line, line
    assert "lost 3 of 7 (42.9%), out of order 0, over --relay-rate 0" in line, line
    st.add(102.0, 12)                               # late, out of order: fills the gap
    assert st.disorder == 1 and st.lost() == (2, 7), (st.disorder, st.lost())
    nos = mp.PosStats()
    nos.add(5.0)
    assert nos.lost() is None and "lost unknown" in nos.line() and mp.PosStats().line() == "0 received"

    with contextlib.redirect_stdout(io.StringIO()) as out:
        srv = room()
        r = srv.conns[a].room
        assert r.launch is None
        srv.answer(unrel(a, 0), a)                  # before the launch: not counted
        assert not r.pos
        r.launch = 0                                # launched long ago
        for q in (1, 2, 4, 5):                      # 3 lost
            srv.answer(unrel(a, q), a)
        srv.answer(unrel(b, 7), b)
        assert r.pos[a].n == 4 and r.pos[a].lost() == (1, 5) and r.pos[b].n == 1
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 20) + struct.pack("<BIII", 14, 0, 217842, 70000), a)
        srv.answer(unrel(a, 6), a)                  # after its line: not counted, no second line
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 20) + struct.pack("<BI", 15, 1), b)
        srv.forget(c)                               # C drops with no position since the launch
        srv.forget(a)                               # A was already reported
    log = out.getvalue()
    lines = [x for x in log.splitlines() if "OMP positions:" in x]
    assert len(lines) == 3, log
    assert "slot 0 member 1000 (finished): 4 received" in lines[0] and "lost 1 of 5 (20.0%)" in lines[0], lines
    assert "slot 1 member 1001 (left): 1 received" in lines[1], lines
    assert "slot 2 member 900002 (dropped): 0 received" in lines[2], lines
    assert not any("1.2.3." in x for x in lines), lines

    # over --relay-rate: counted, not relayed
    with contextlib.redirect_stdout(io.StringIO()):
        srv = mp.Server("game", min_players=3, start_delay=0, relay_rate=2)
        for k, (addr, cid) in enumerate(cids.items()):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        r = srv.conns[a].room
        r.launch = 0
        for q in range(4):                          # 2 over the rate (1 if the second changes meanwhile)
            srv.answer(unrel(a, q), a)
    st = r.pos[a]
    assert st.n == 4 and 1 <= st.capped <= 2, vars(st)
    print("ok: position stats per phone from the launch: one line at finish, leave or drop, lost by sequence, "
          "no IP (v0.66, #1638)")


def check_relay_delay():
    """v0.69 (#1638): one "OMP relay delay:" line per room and race."""
    a, b, c = ("1.2.3.4", 1), ("1.2.3.5", 2), ("1.2.3.6", 3)
    cids = {a: 0x11, b: 0x22, c: 0x33}
    pos = bytes([12]) + bytes(31)

    def room(**kw):
        srv = mp.Server("game", min_players=3, start_delay=0, **kw)
        for k, (addr, cid) in enumerate(cids.items()):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        return srv

    def unrel(addr, seq):
        return struct.pack("<BIBI", 3, cids[addr], 3, seq) + pos

    # alone: ms_spread and RelayDelay
    assert mp.ms_spread([], 0) == "none"
    assert mp.ms_spread([x / 1000 for x in range(1, 101)], 0) == "p50 50.0 ms, p95 95.0, max 100.0"
    assert mp.ms_spread([0.001], 0.25) == "p50 1.0 ms, p95 1.0, max 250.0"     # the max past LAT_MAX
    rd = mp.RelayDelay()
    assert rd.line() == "0 positions timed"
    rd.add(0.002)
    assert rd.line() == "1 positions timed, MP receive -> send p50 2.0 ms, p95 2.0, max 2.0; socket wait " \
                        "unknown (no kernel arrival time)", rd.line()
    rd.add(0.004, 0.010)
    assert "waiting in the socket p50 10.0 ms" in rd.line() and "arrival -> send p50 14.0 ms" in rd.line(), rd.line()

    with contextlib.redirect_stdout(io.StringIO()) as out:
        srv = room()
        r = srv.conns[a].room
        srv.rx_at, srv.rx_wait = time.monotonic(), 0.005
        srv.answer(unrel(a, 0), a)                  # before the launch: not timed
        assert not srv.pos_wait
        r.launch = 0
        srv.rx_at = None
        srv.answer(unrel(a, 1), a)                  # outside serve(): counted, not timed
        assert r.pos[a].n == 1 and not srv.pos_wait
        srv.rx_at, srv.rx_wait = time.monotonic() - 0.003, 0.005
        srv.answer(unrel(a, 2), a)
        srv.answer(unrel(b, 1), b)
        assert len(srv.pos_wait) == 2 and srv.pending, srv.pos_wait     # one per position, not per copy
        srv.tick()
        srv.pos_sent()
        assert r.lat.n == 2 and not srv.pos_wait and all(x >= 0.003 for x in r.lat.mp), vars(r.lat)
        assert r.lat.sock == [0.005, 0.005], r.lat.sock
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 20) + struct.pack("<BIII", 14, 0, 217842, 70000), a)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 20) + struct.pack("<BI", 15, 1), b)
        assert "OMP relay delay:" not in out.getvalue()     # C has no line yet
        srv.forget(c)
        srv.forget(a)
    log = out.getvalue()
    lines = [x for x in log.splitlines() if "OMP relay delay:" in x]
    assert len(lines) == 1, log
    assert "room event" in lines[0] and "3 phones: 2 positions timed, MP receive -> send p50 " in lines[0], lines
    assert "waiting in the socket p50 5.0 ms" in lines[0] and "1.2.3." not in lines[0], lines

    # over --relay-rate: not relayed, not timed
    with contextlib.redirect_stdout(io.StringIO()):
        srv = room(relay_rate=1)
        r = srv.conns[a].room
        r.launch = 0
        srv.rx_at, srv.rx_wait = time.monotonic(), None
        sec = int(time.monotonic())
        srv.answer(unrel(a, 0), a)
        srv.answer(unrel(a, 1), a)
    if int(time.monotonic()) == sec:                # both in one second: the second was over the rate
        assert len(srv.pos_wait) == 1 and r.pos[a].capped == 1, (srv.pos_wait, vars(r.pos[a]))

    # the kernel's arrival time on this system (Linux): what serve() asks for
    if mp.SO_TIMESTAMPNS is not None and hasattr(socket.socket, "recvmsg"):
        s1, s2 = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s1.bind(("127.0.0.1", 0))
        s1.setsockopt(socket.SOL_SOCKET, mp.SO_TIMESTAMPNS, 1)
        s2.sendto(b"x", s1.getsockname())
        s1.settimeout(2)
        _d, anc, _f, _a = s1.recvmsg(100, socket.CMSG_SPACE(struct.calcsize("@ll")))
        s1.close()
        s2.close()
        assert any(lv == socket.SOL_SOCKET and k == mp.SO_TIMESTAMPNS for lv, k, _x in anc), anc
    print("ok: relay delay per room and race: positions counted and relayed, receive -> send after tick(), "
          "socket wait from the kernel, one line once every phone has its line, no IP (v0.69, #1638)")


def check_receive_buffer():
    """v0.70 (#1638): --rcvbuf and receive_buffer()."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    system = s.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    line = mp.receive_buffer(s, 0)
    assert line == f"[----] receive buffer :{port}: {system} bytes (the system's, --rcvbuf 0)", line
    line = mp.receive_buffer(s, 4096)                   # small: always granted
    assert f"receive buffer :{port}: " in line and "(asked for 4096)" in line, line
    big = 1 << 30                                       # above any default cap
    line = mp.receive_buffer(s, big)
    got = s.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    if got < big:
        assert f"less than the {big} asked for" in line, line
        if sys.platform.startswith("linux"):
            assert f"sudo sysctl -w net.core.rmem_max={big}" in line, line
    s.close()
    assert mp.RCVBUF_BYTES == 4 * 1024 * 1024
    with open(mp.__file__) as f:
        src = f.read()
    assert '"--rcvbuf", type=int, default=RCVBUF_BYTES' in src and "print(receive_buffer(s, a.rcvbuf)" in src
    print("ok: --rcvbuf asks for a 4 MiB receive buffer on both ports and says what the system gave, "
          "with the sysctl when capped (v0.70, #1638)")


def check_stamp_date():
    """v0.71 (#1638): stamp() with the date; line() without."""
    s = mp.stamp()
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3}", s), s
    assert s[:10] == datetime.date.today().isoformat() or s[:10] == (datetime.date.today()
                                                                    - datetime.timedelta(days=1)).isoformat(), s
    now = datetime.datetime.now().isoformat(timespec="milliseconds")
    dl = mp.line(42, now, 62001, "<-", ("1.2.3.4", 5), bytes([mp.PING]) + bytes(8))
    assert re.match(r"\[0042\] \d\d:\d\d:\d\d\.\d{3} :62001 <- ", dl), dl
    print("ok: [----] lines carry the date, datagram lines the time only (v0.71, #1638)")


def check_finish_release():
    """v0.30 (#359): a real 14 from a phone makes MP send that phone alone a 14 with no time for every
    player still racing; a 15 or a real 14 marks a player done; a quitter's 14 (time 0) releases nobody;
    --no-finish-release (release=False) sends nothing extra."""
    a, b, c = ("1.2.3.4", 1), ("1.2.3.5", 2), ("1.2.3.6", 3)

    def room(**kw):
        srv = mp.Server("game", min_players=3, start_delay=0, **kw)
        for k, (addr, cid) in enumerate(((a, 0x11), (b, 0x22), (c, 0x33))):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        return srv

    def sent(srv):
        """{addr: [the message inside each 55, with the slot address's last byte]}"""
        out = {}
        for x, d in srv.tick():
            if d[0] == 3 and d[10] == mp.MSG_FORWARD:
                out.setdefault(x, []).append((d[11] - 1, d[17:]))
        return out
    fin = lambda slot, ms: struct.pack("<BIII", 14, slot, ms, 60000)
    no_time = lambda slot: struct.pack("<BIII", 14, slot, mp.NO_TIME, mp.NO_TIME)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        srv = room()
        assert [len(srv.conns[x].room.players) for x in (a, b, c)] == [3, 3, 3]
        # B quits: 15, then its 14 with time 0 (Tom's 2026-10-22 log): the 15 relayed, its own 14 not (v0.34,
        # #774); v0.36 (#870): MP sends A and C B's slot as finished with no time, so their race can end
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 9) + struct.pack("<BI", 15, 1), b)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 10) + struct.pack("<BIII", 14, 1, 0, mp.NO_TIME), b)
        got = sent(srv)
        assert got[a] == got[c] == [(1, struct.pack("<BI", 15, 1)), (1, no_time(1))] and b not in got, got
        # A finishes (424 261 ms): relayed to B and C; A alone gets C (still racing) as finished, no time; B
        # (left) is not sent again
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + fin(0, 424261), a)
        got = sent(srv)
        assert got[a] == [(2, no_time(2))], got
        assert got[c] == [(0, fin(0, 424261))] and got.get(b) == [(0, fin(0, 424261))], got
        # C finishes: nobody left racing, nothing extra
        srv.answer(struct.pack("<BIBI", 3, 0x33, 7, 9) + fin(2, 441089), c)
        got = sent(srv)
        assert a not in [x for x, msgs in got.items() if any(m == no_time(2) for _s, m in msgs)], got
        assert c not in got, got
        # --no-finish-release: only the relay
        off = room(release=False)
        off.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + fin(0, 424261), a)
        got = sent(off)
        assert a not in got and got[b] == got[c] == [(0, fin(0, 424261))], got
    log = out.getvalue()
    assert log.count("OMP race end: slot 0") == 1 and "sent it slot(s) 2 as finished with no time" in log, log


def check_after_leave():
    """v0.34 (#774): a phone that left (15) reaches nobody any more; nothing of it goes to --laps-file or the
    replay; a 35 (disconnected, own slot or another) changes nothing; drop_left=False = v0.33.
    v0.36 (#870): right after a quitter's 15 the others get its slot as finished with no time (once; not
    for a phone that already finished; not with drop_left=False or release=False; not recorded).
    The quitter's messages are Racer 380c's from the Bathurst replay of 2026-11-15 (match 1083775405)."""
    a, b, c = ("1.2.3.4", 1), ("1.2.3.5", 2), ("1.2.3.6", 3)
    cids = {a: 0x11, b: 0x22, c: 0x33}
    jump = bytes([12]) + struct.pack("<iihhhhhhhBQ", 4303, 7702, 0, 0, 0, 0, 0, 0, 0, 0, 1794488940461)
    assert len(jump) == mp.RELAYED[12]
    seq = [100]

    def say(srv, addr, pay):
        seq[0] += 1
        srv.answer(struct.pack("<BIBI", 3, cids[addr], 7, seq[0]) + pay, addr)

    def room(d, **kw):
        rep = mp.Replays(os.path.join(d, "replays"))
        srv = mp.Server("game", min_players=3, start_delay=0, laps_path=os.path.join(d, "laps.jsonl"),
                        replays=rep, **kw)
        for k, (addr, cid) in enumerate(cids.items()):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + CAR, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 3) + struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, 1001), addr)
        srv.tick()
        srv.pending.clear()
        srv.conns[a].room.launch = 1_800_000_000_000
        return srv, rep

    def sent(srv):
        out = {}
        for x, d in srv.tick():
            if d[0] == 3 and d[10] == mp.MSG_FORWARD:
                out.setdefault(x, []).append((d[11] - 1, d[17:]))
        return out

    def kinds(rep):
        r = next(iter(rep.races.values()))
        r["f"].flush()
        head, body = open(r["path"], "rb").read().split(b"\n", 1)
        sizes = {int(k): v for k, v in json.loads(head)["sizes"].items()}
        out, i = [], 0
        while i < len(body):
            kind, slot, _ms = struct.unpack_from("<BBI", body, i)
            out.append((kind, slot))
            i += 6 + sizes[kind]
        return out
    own35 = lambda slot: bytes([35]) + mp.address(f"10.0.0.{slot + 1}", mp.SLOT_PORT)
    no_time = lambda slot: struct.pack("<BIII", 14, slot, mp.NO_TIME, mp.NO_TIME)
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
        srv, rep = room(d)
        # A (slot 0) quits: 15 relayed; its 14 (time so far), the jump to the leader and a 54 are not;
        # v0.36 (#870): MP sends B and C A's slot as finished with no time (not recorded)
        say(srv, a, struct.pack("<BI", 15, 0))
        say(srv, a, struct.pack("<BIII", 14, 0, 188749, 137613))
        srv.answer(struct.pack("<BIBI", 3, 0x11, 3, 200) + jump, a)
        say(srv, a, struct.pack("<BhI", 54, 1, 137613))
        got = sent(srv)
        assert got[b] == got[c] == [(0, struct.pack("<BI", 15, 0)), (0, no_time(0))] and a not in got, got
        assert srv.conns[a].room.left == {a}
        # B names A's slot in a 35: relayed, B still racing
        say(srv, b, own35(0))
        srv.answer(struct.pack("<BIBI", 3, 0x22, 3, 201) + jump, b)
        got = sent(srv)
        assert got[c] == [(1, own35(0)), (1, jump)], got
        # C names itself in a 35: relayed, and C still races (only a 15 counts)
        say(srv, c, own35(2))
        srv.answer(struct.pack("<BIBI", 3, 0x33, 3, 202) + jump, c)
        got = sent(srv)
        assert got[b] == [(2, own35(2)), (2, jump)], got
        assert srv.conns[a].room.left == {a}
        assert not os.path.exists(os.path.join(d, "laps.jsonl")), "nothing of A in --laps-file"
        assert (14, 0) not in kinds(rep) and (12, 0) not in kinds(rep) and (54, 0) not in kinds(rep)
        assert kinds(rep)[-5:] == [(15, 0), (35, 1), (12, 1), (35, 2), (12, 2)], kinds(rep)
        say(srv, a, struct.pack("<BI", 15, 0))              # A again: still dropped, not printed again
        assert a not in sent(srv)
    text = log.getvalue()
    assert text.count("after it left") == 1, text           # once per phone
    assert "not relayed: msg 14 from 1.2.3.4:1 (slot 0) after it left" in text, text
    assert text.count("OMP quit: slot 0") == 1, text        # v0.36: once per quitter (A's second 15: nothing)
    # v0.36 (#870): a phone that finished (real 14) and then sends 15 keeps its time: no no-time 14 for it
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
        srv, rep = room(d)
        say(srv, b, struct.pack("<BIII", 14, 1, 424261, 60000))
        sent(srv)
        say(srv, b, struct.pack("<BI", 15, 1))
        got = sent(srv)
        assert got[a] == got[c] == [(1, struct.pack("<BI", 15, 1))], got
        assert "OMP quit" not in log.getvalue()
    # --no-finish-release: no no-time 14 for a quitter either
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        srv, rep = room(d, release=False)
        say(srv, a, struct.pack("<BI", 15, 0))
        got = sent(srv)
        assert got[b] == got[c] == [(0, struct.pack("<BI", 15, 0))], got
    # --relay-after-leave: as v0.33
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        srv, rep = room(d, drop_left=False)
        say(srv, a, struct.pack("<BI", 15, 0))
        srv.answer(struct.pack("<BIBI", 3, 0x11, 3, 200) + jump, a)
        got = sent(srv)
        assert got[b] == got[c] == [(0, struct.pack("<BI", 15, 0)), (0, jump)], got


def check_laps_file():
    """v0.31 (#638 S1): 54 and own 14 lines in --laps-file."""
    a, b = ("1.2.3.4", 1), ("1.2.3.5", 2)
    d = tempfile.mkdtemp()
    path = os.path.join(d, "mp-laps.jsonl")

    def room(laps_path):
        srv = mp.Server("game", min_players=2, start_delay=0, laps_path=laps_path)
        for k, (addr, cid) in enumerate(((a, 0x11), (b, 0x22))):
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        srv.conns[a].room.launch = 1_800_000_000_000
        return srv
    with contextlib.redirect_stdout(io.StringIO()):
        srv = room(path)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + struct.pack("<BhI", 54, -1, 0), a)       # race start
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 10) + struct.pack("<BhI", 54, 0, 61234), a)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 9) + struct.pack("<BIII", 14, 0, 9, 9), b)    # about slot 0
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 11) + struct.pack("<BIII", 14, 0, 185000, 60500), a)
        srv.conns[b].member = None                                                              # no member id
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 10) + struct.pack("<BhI", 54, 0, 70000), b)
        rows = [json.loads(x) for x in open(path)]
        assert [(r["msg"], r.get("laps"), r.get("race_ms"), r["best_ms"]) for r in rows] == [
            (54, -1, None, 0), (54, 0, None, 61234), (14, None, 185000, 60500)], rows
        r = rows[0]
        assert set(r) == {"room", "launch", "members", "member", "slot", "t", "msg", "laps", "best_ms"}, r
        assert r["launch"] == 1_800_000_000_000 and r["members"] == [1000, 1001] and r["member"] == 1000
        assert r["slot"] == 0 and len({x["room"] for x in rows}) == 1 and abs(r["t"] / 1000 - time.time()) < 60
        off = room(None)
        off.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + struct.pack("<BhI", 54, 0, 61234), a)
        assert len(open(path).read().splitlines()) == 3
        # v0.55: a 54 / 14 past --relay-rate is not written either (was: written, then dropped)
        path2 = os.path.join(d, "mp-laps2.jsonl")
        fast = room(path2)
        fast.relay_rate = 1
        c = fast.conns[a]
        c.window, c.relayed = int(time.monotonic()), 1                  # this second's one relay is used
        fast.answer(struct.pack("<BIBI", 3, 0x11, 7, 9) + struct.pack("<BhI", 54, 0, 61234), a)
        assert not os.path.exists(path2) or not open(path2).read(), "past the rate: not in --laps-file"


def check_detached():
    """v0.32 (#689): non-OMP public events are detached from the OMP pool."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    cnt = lambda ev: struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, ev)
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    for e in (0, 1, 2, 3, 1001, 5000, 5001, 5002, 5003, 5100, 5101, 6000, 6001, 8002, 8003, 9001):
        assert mp.omp_event(e), e           # v0.45 (#1198): league parts 0..3
    for e in (-1000, -1029, -107576, -1, 4, 4999, 5004, 5005, 5099, 8004, 10001, 8191124):
        assert not mp.omp_event(e), e
    assert mp.omp_base(8003) == mp.omp_base(8000) == 8000 and mp.omp_base(5101) == 5100
    A, B, C, D = (("10.6.0.%d" % k, 60 + k) for k in range(1, 5))
    with tempfile.TemporaryDirectory() as d:
        spath, lpath = os.path.join(d, "sel.json"), os.path.join(d, "laps.jsonl")
        srv = mp.Server("game", min_players=2, max_players=4, fill_s=10, start_delay=0,
                        selector_path=spath, laps_path=lpath)
        for k, (addr, e) in enumerate(((A, 5001), (B, 5004), (C, 5005), (D, -1029)), 1):
            srv.answer(init(0x700 + k), addr)
            srv.answer(dat(0x700 + k, 0, mid(2000 + k)), addr)
            srv.answer(dat(0x700 + k, 1, jn(e)), addr)
        omp = srv.conns[A].room
        assert not omp.detached and omp.league == 1
        for x in (B, C, D):                                       # never the OMP room, never each other's
            r = srv.conns[x].room
            assert r is not omp and r.detached and r.league == mp.SELECTOR_LEAGUE, (x, r.event)
        assert len({srv.conns[x].room for x in (A, B, C, D)}) == 4
        out = srv.answer(dat(0x703, 2, cnt(5005)), C)              # its exact room, not 5004's
        assert any(mp.player_count(3, 5005, 1) in r for r in out), out
        # a second phone with the same leftover joins C's room; it locks and goes to --selector-rooms
        E = ("10.6.0.5", 65)
        srv.answer(init(0x705), E)
        srv.answer(dat(0x705, 0, mid(2005)), E)
        srv.answer(dat(0x705, 1, jn(5005)), E)
        assert srv.conns[E].room is srv.conns[C].room
        with contextlib.redirect_stdout(io.StringIO()) as log:
            srv.tick(time.monotonic() + 11)
        assert "OMP selector room (event 5005, not a v2 selector event) locked with 2 player(s)" in log.getvalue()
        saved = list(json.load(open(spath)).values())
        assert len(saved) == 1 and saved[0]["members"] == [2003, 2005] and saved[0]["track"] is None \
            and saved[0]["laps"] is None and saved[0]["isolated"] is True and saved[0]["event"] == 5005, saved
        # the detached room races: no lap rows
        room = srv.conns[C].room
        room.launch = 1_800_000_000_000
        with contextlib.redirect_stdout(io.StringIO()):
            srv.record_lap(room, srv.conns[C], 0, struct.pack("<BhI", 54, 0, 61234))
        assert not os.path.exists(lpath)
        srv.record_lap(omp, srv.conns[A], 0, struct.pack("<BhI", 54, 0, 61234))   # an OMP room still writes
        assert len(open(lpath).read().splitlines()) == 1
        # an OMP room of C's member locks: C's selector entry is dropped (CC won't take it for one)
        F = ("10.6.0.6", 66)
        with contextlib.redirect_stdout(io.StringIO()):
            for k, (addr, m) in enumerate(((F, 2003), (("10.6.0.7", 67), 2007)), 6):
                srv.answer(init(0x700 + k), addr)
                srv.answer(dat(0x700 + k, 0, mid(m)), addr)
                srv.answer(dat(0x700 + k, 1, jn(6001)), addr)
            srv.tick(time.monotonic() + 11)            # fill time over, before the idle limit
        assert srv.conns[F].room.lobby and not srv.conns[F].room.detached
        assert json.load(open(spath)) == {}, "the OMP lock must drop member 2003's selector room"
        # a private (invite) room is never detached, though its event is 0
        p = mp.Room(3, 0, 1)
        p.private = True
        assert not p.detached and mp.Room(3, 4, 1).detached and not mp.Room(3, 2, 1).detached   # v0.45



def check_replays():
    """v0.33 (#691): one file per public OMP race in --replays."""
    a, b = ("1.2.3.4", 1), ("1.2.3.5", 2)
    pos = bytes([12]) + struct.pack("<iihhhhhhhBQ", -45109, 120956, 693, 9349, -13495, -394, 0, 0, 0, 2,
                                    1794488940461)
    assert len(pos) == mp.RELAYED[12]
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
        folder = os.path.join(d, "replays")

        def room(replays, event=1001):
            srv = mp.Server("game", min_players=2, start_delay=0, replays=replays)
            join = struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, event)
            for k, (addr, cid) in enumerate(((a, 0x11), (b, 0x22))):
                srv.answer(struct.pack("<BII", 0, 2, cid), addr)
                srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
                srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
                srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + CAR, addr)
                srv.answer(struct.pack("<BIBI", 3, cid, 7, 3) + join, addr)
            srv.tick()                              # race start (8): the file opens
            return srv
        rep = mp.Replays(folder)
        srv = room(rep)
        assert len(rep.races) == 1, rep.races
        r = next(iter(rep.races.values()))
        assert r["path"].endswith(".rpl.part") and os.path.exists(r["path"])
        intro = bytes([10]) + struct.pack("<Q", 1)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 4) + intro, a)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 4) + intro, b)     # both in: launch time
        srv.answer(struct.pack("<BIBI", 3, 0x11, 3, 5) + pos, a)
        srv.answer(struct.pack("<BIBI", 3, 0x22, 3, 5) + pos, b)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 6) + struct.pack("<BhI", 54, 2, 148693), a)
        srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 7) + struct.pack("<BIII", 14, 0, 300000, 148693), a)
        srv.tick()
        assert len(rep.races) == 1, "b is still racing"
        srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 8) + struct.pack("<BI", 15, 1), b)   # b leaves
        srv.tick()
        assert not rep.races, "every slot finished or left: closed"
        gz = r["path"][:-len(".part")] + ".gz"
        assert os.path.exists(gz) and not os.path.exists(r["path"])
        raw = gzip.open(gz).read()
        head, body = raw.split(b"\n", 1)
        h = json.loads(head)
        assert h["format"] == 1 and h["event"] == 1001 and h["league"] == 1 and h["id"] == r["id"]
        assert [(p["slot"], p["member"], p["car"]) for p in h["players"]] == [(0, 1000, 483), (1, 1001, 483)], h
        assert b"1.2.3." not in raw and b"0x11" not in raw
        sizes = {int(k): v for k, v in h["sizes"].items()}
        recs, i = [], 0
        while i < len(body):
            kind, slot, ms = struct.unpack_from("<BBI", body, i)
            i += 6
            recs.append((kind, slot, body[i:i + sizes[kind]]))
            i += sizes[kind]
        assert i == len(body), (i, len(body))
        assert [(k, s_) for k, s_, _ in recs] == [(61, 255), (12, 0), (12, 1), (54, 0), (14, 0), (15, 1)], recs
        assert recs[1][2] == pos[1:] and struct.unpack("<hI", recs[3][2]) == (2, 148693)
        assert "recording OMP race (event 1001, 2 player(s))" in log.getvalue()
        # selector rooms and no Replays: nothing; v0.59 (#1565): invite rooms are recorded
        sel = mp.Replays(folder)
        room(sel, event=-1029)
        assert not sel.races
        p = mp.Room(3, 1001, 1)
        p.private = True
        assert srv.replayable(p) and srv.replayable(mp.Room(3, 1001, 1))     # v0.59 (#1565): private too
        assert not srv.replayable(mp.Room(3, 4, 1))                        # a selector (detached) room: never
        room(None)
        # a .part left by a stopped server is gzipped at start-up
        day = os.path.join(folder, "2001-01-01")
        os.makedirs(day)
        with open(os.path.join(day, "x.rpl.part"), "wb") as f:
            f.write(b'{"format":1}\n')
        mp.Replays(folder, days=100000)
        assert os.listdir(day) == ["x.rpl.gz"], os.listdir(day)
        # retention: day folders past --replay-days go; then the oldest files past the cap
        old = os.path.join(folder, "2000-01-01")
        os.makedirs(old)
        open(os.path.join(old, "y.rpl.gz"), "wb").write(b"z")
        keep = mp.Replays(folder, days=14)
        assert not os.path.exists(old) and not os.path.exists(day), sorted(os.listdir(folder))
        today = keep.days_present()
        assert len(today) >= 1 and os.path.exists(gz)
        for n, mt in (("big1", 1), ("big2", 2)):
            f = os.path.join(folder, today[0], n + ".rpl.gz")
            open(f, "wb").write(bytes(700 * 1024))
            os.utime(f, (mt, mt))
        cap = mp.Replays(folder, days=14, max_mb=1)
        left = sorted(os.listdir(os.path.join(folder, today[0])))
        assert "big1.rpl.gz" not in left and "big2.rpl.gz" in left, left
        assert cap.max_bytes == 1024 * 1024
    check_replay_rounds()


def check_replay_rounds():
    """v0.60 (#1565, Tom 2026-12-09): a club round's file is kept
    --replay-round-days (90), every other --replay-days (14); under the
    cap every other file goes before any club round."""
    now = 1_800_000_000
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as out:
        rep = mp.Replays(folder)
        assert (rep.days, rep.round_days) == (14, 90) == (mp.REPLAY_DAYS, mp.REPLAY_ROUND_DAYS)
        assert rep.max_bytes == 4096 * 1024 * 1024 and mp.REPLAY_MAX_MB == 4096     # v0.61

        def race(age, rnd, mt):
            room = mp.Room(3, 1001, 1)
            rid = rep.start(room, [("Ann", 483, 7340001)], now=1.0, unix=now - age * 86400, round_id=rnd)
            rep.close(room, "test")
            f = os.path.join(folder, rid[:4] + "-" + rid[4:6] + "-" + rid[6:8], rid + ".rpl.gz")
            os.utime(f, (mt, mt))
            return f

        r13, r15, n13, n15 = race(13, None, 1), race(15, None, 2), race(13, "c1", 3), race(15, "c2", 4)
        c89, c91 = race(89, "c3", 5), race(91, "c4", 6)
        old = open(r15, "rb").read()
        assert rep.prune(unix=now) == 2
        assert [os.path.exists(f) for f in (r13, r15, n13, n15, c89, c91)] == [True, False, True, True, True, False]
        assert "2 old file(s) deleted (14 days, club rounds 90 days, 4096 MB)" in out.getvalue(), out.getvalue()
        # an unreadable file of an old day counts as no club round
        open(r15, "wb").write(b"not gzip")
        assert not rep.is_round(r15) and rep.prune(unix=now) == 1 and not os.path.exists(r15)
        assert old and rep.is_round(c89) and not rep.is_round(r13)
        # the cap: the other files go first (even a newer one), then the oldest club rounds
        for f, mt in ((r13, 10), (n13, 1), (n15, 2), (c89, 3)):
            open(f, "ab").write(bytes(300 * 1024))      # trailing bytes: gzip reads the header line only
            os.utime(f, (mt, mt))
        cap = mp.Replays(folder, days=14, max_mb=1)
        assert [os.path.exists(f) for f in (r13, n13, n15, c89)] == [False, True, True, True]
        cap.max_bytes = 700 * 1024
        cap.prune(unix=now)
        assert [os.path.exists(f) for f in (n13, n15, c89)] == [False, True, True], "rounds alone: oldest first"
    old_argv = sys.argv
    for argv in (["--replay-round-days", "0"],):
        sys.argv = ["rr3_mp_server.py"] + argv
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                mp.main()
            raise AssertionError(argv)
        except SystemExit as e:
            assert e.code == 2, (argv, e.code)
        finally:
            sys.argv = old_argv
    print("ok: a club round's replay file is kept --replay-round-days (90), every other --replay-days (14); "
          "under --replay-max-mb the others go first (v0.60, #1565)")


def check_classes():
    """v0.35 (#327): flag bit 11, the class number per slot."""
    rec = mp.lobby_record(6, [("A", 603, 1000), ("B", 336, 1001)], 0, [1, 2])
    assert rec[1:5] == struct.pack("<I", 0x400230 | mp.LOBBY_CLASS), rec.hex()
    assert rec.endswith(struct.pack("<IIII", 336, 1001, 2, 2)), rec.hex()      # car, uid, class, grid
    assert struct.pack("<IIII", 603, 1000, 1, 1) in rec, rec.hex()
    assert mp.lobby_record(6, [("A", 603, 1000)], 0) == mp.lobby_record(6, [("A", 603, 1000)], 0, None)
    now = int(time.time())
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "classes.json")
        win = {"from": now - 60, "until": now + 600, "week": 7, "classes": ["LMP3", "GT4"],
               "cars": {"603": 1, "598": 1, "483": 2}}
        json.dump({"version": 1, "windows": [win]}, open(path, "w"))
        cl = mp.Classes(path)
        assert cl.of([603, 483, 9]) == ([1, 2, 0], ["LMP3", "GT4"])
        assert cl.of([9, None]) == (None, None), "no classed car: no bit 11"
        assert cl.of([603], now + 601) == (None, None), "outside the window"
        assert mp.Classes(os.path.join(d, "none.json")).of([603]) == (None, None)
        assert mp.Classes(None).of([603]) == (None, None)
        open(path, "w").write("{bad")
        os.utime(path, (now + 5, now + 5))
        assert cl.of([603]) == (None, None), "a bad file = no classes"
        json.dump({"version": 1, "windows": [win]}, open(path, "w"))
        os.utime(path, (now + 10, now + 10))
        assert cl.of([603])[0] == [1], "read again after a change"

        # two phones in one OMP room (event 1001), car 483 = class 2
        def roster(event_join, classes):
            srv = mp.Server("game", min_players=2, start_delay=60, classes=classes)
            a, b = ("1.2.3.4", 1), ("5.6.7.8", 2)
            for addr, cid in ((a, 0x11), (b, 0x22)):
                srv.answer(struct.pack("<BII", 0, 2, cid), addr)
                for m in (NAME, CAR):
                    srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + m, addr)
            srv.answer(struct.pack("<BIBI", 3, 0x11, 7, 1) + event_join, a)
            return [r[10:] for r in srv.answer(struct.pack("<BIBI", 3, 0x22, 7, 1) + event_join, b) if r[0] == 3]
        got = roster(JOIN, cl)
        assert got and got[0][1:5] == struct.pack("<I", 0x400230 | mp.LOBBY_CLASS), [g.hex() for g in got]
        assert got[0].endswith(struct.pack("<IIII", 483, 0x80000002, 2, 2)), got[0].hex()
        plain = roster(JOIN, None)
        assert plain[0][1:5] == struct.pack("<I", 0x400230), "classes off: no bit 11"
        detached = roster(JOIN.replace(struct.pack("<i", 1001), struct.pack("<i", 1234)), cl)
        assert detached and detached[0][1:5] == struct.pack("<I", 0x400230), "detached room: no bit 11"
    print("ok: bit 11 carries each slot's class number in a multiclass OMP room (v0.35, #327)")



def check_merge():
    """v0.46 (#1212): two paired leagues' rooms lock as one room."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    cnt = lambda ev: struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 3, ev)
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    car = lambda c: CAR[:-4] + struct.pack("<I", c)
    now = int(time.time())
    phones = [(("10.3.0.%d" % k, k), 2000 + k) for k in range(1, 7)]
    with tempfile.TemporaryDirectory() as d:
        lpath, cpath = os.path.join(d, "leagues.json"), os.path.join(d, "classes.json")
        # members 2001, 2002, 2005: league 1 (C, GT4 336); 2003, 2004, 2006: league 2 (B, LMP3 603)
        json.dump({str(m): {"served": 2 if m in (2003, 2004, 2006) else 1} for _a, m in phones}, open(lpath, "w"))
        win = {"from": now - 60, "until": now + 600, "week": 7, "classes": ["LMP3", "GT4"],
               "cars": {"603": 1, "598": 1, "336": 2}, "merge": [[1, 2]]}
        json.dump({"version": 1, "windows": [win]}, open(cpath, "w"))
        cl = mp.Classes(cpath)
        assert cl.pairs() == [(1, 2)] and cl.pairs(now + 601) == []
        assert mp.Classes(None).pairs() == []

        def server(pairs=True, **kw):
            if not pairs:
                json.dump({"version": 1, "windows": [dict(win, merge=[])]}, open(cpath, "w"))
            else:
                json.dump({"version": 1, "windows": [win]}, open(cpath, "w"))
            os.utime(cpath, (now + server.n, now + server.n))
            server.n += 5
            kw = dict(dict(min_players=2, max_players=6, fill_s=30, start_delay=60, idle_s=300), **kw)
            srv = mp.Server("game", leagues=mp.Leagues(lpath), classes=mp.Classes(cpath), **kw)
            for k, (addr, _m) in enumerate(phones, 1):
                srv.answer(init(0x500 + k), addr)
            return srv
        server.n = 5

        def join(srv, k, event):
            addr, m = phones[k - 1]
            srv.answer(dat(0x500 + k, 0, mid(m)), addr)
            srv.answer(dat(0x500 + k, 1, car(603 if m in (2003, 2004, 2006) else 336)), addr)
            return srv.answer(dat(0x500 + k, 2, jn(event)), addr)

        def rosters(out):
            return [r[10:] for r in out if r[0] == 3 and r[10] == mp.MSG_LOBBY_SETTINGS]

        # 2 + 2 ready: the first room to lock takes the other; LMP3 (class 1) in front
        srv = server()
        for k, ev in ((1, 8003), (2, 8003), (3, 8002), (4, 8002)):
            join(srv, k, ev)
        assert sorted(srv.rooms) == [(3, 8002, 2), (3, 8003, 1)], srv.rooms
        out = srv.answer(dat(0x501, 3, cnt(8003)), phones[0][0])
        assert any(mp.player_count(3, 8003, 2) in r for r in out), "each league's own count while filling"
        with contextlib.redirect_stdout(io.StringIO()) as log:
            sent = srv.tick(time.monotonic() + 31)
        assert "OMP rooms joined" in log.getvalue(), log.getvalue()
        assert not srv.rooms, srv.rooms
        room = srv.conns[phones[0][0]].room
        assert all(srv.conns[a].room is room for a, _m in phones[:4]) and len(room.players) == 4
        assert room.merged in (1, 2) and room.lobby
        assert [srv.conns[a].car for a in room.players] == [603, 603, 336, 336], "faster class first"
        got = rosters(d for _a, d in sent)
        assert len(set(got)) == 4, len(set(got))                        # one roster of 4 to each phone (+ resends)
        assert all(g[1:5] == struct.pack("<I", 0x400230 | mp.LOBBY_CLASS) and g[9] == 4 for g in got), got[0].hex()
        assert got[0].endswith(struct.pack("<IIII", 336, room and srv.conns[room.players[3]].member, 2, 4))
        assert any(r.get("merged") for r in srv.status()["room_list"]), srv.status()

        # the other league has 1 phone: no join, the ready room locks alone
        srv = server()
        for k, ev in ((1, 8003), (2, 8003), (3, 8002)):
            join(srv, k, ev)
        srv.tick(time.monotonic() + 31)
        assert sorted(srv.rooms) == [(3, 8002, 2)], srv.rooms
        assert len(srv.conns[phones[0][0]].room.players) == 2 and srv.conns[phones[0][0]].room.merged is None
        assert not srv.conns[phones[2][0]].room.lobby, "the lone phone keeps waiting"

        # over --max-players together, no pair in the file, or --no-finish-release: no join
        for kw, pairs, why in ((dict(max_players=3), True, "over --max-players"), ({}, False, ""),
                               (dict(release=False), True, "finisher release is off")):
            srv = server(pairs, **kw)
            for k, ev in ((1, 8003), (2, 8003), (3, 8002), (4, 8002)):
                join(srv, k, ev)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                srv.tick(time.monotonic() + 31)
            a, b = srv.conns[phones[0][0]].room, srv.conns[phones[2][0]].room
            assert a is not b and len(a.players) == len(b.players) == 2 and a.lobby and b.lobby, (kw, pairs)
            assert why in log.getvalue(), log.getvalue()

        # a room that fills (--max-players) locks at once and takes the ready partner
        srv = server(max_players=3)
        json.dump({"version": 1, "windows": [win]}, open(cpath, "w"))
        srv.max_players = 5
        for k, ev in ((3, 8002), (4, 8002), (1, 8003), (2, 8003)):
            join(srv, k, ev)
        srv.max_players = 3                 # league 1's room is full with its 3rd phone; 3 + 2 > 3: alone
        with contextlib.redirect_stdout(io.StringIO()):
            out = join(srv, 5, 8003)
        assert rosters(out) and len(srv.conns[phones[4][0]].room.players) == 3
        assert sorted(srv.rooms) == [(3, 8002, 2)]
    print("ok: two paired leagues' ready rooms lock as one room, faster class in front (v0.46, #1212)")


def check_grid_timeout():
    """v0.37 (#891): a phone with no 10 --grid-timeout s after the room's first is dropped (Abort reason 1);
    the others get a 15 and a no-time 14 for its slot, then the 61; the same for a phone that drops before the
    launch; a "noshow" line in --laps-file; "members" is the roster of 8; 0 = off (wait for ever)."""
    a, b, c = ("1.2.3.4", 1), ("1.2.3.5", 2), ("1.2.3.6", 3)
    cids = {a: 0x11, b: 0x22, c: 0x33}
    seq = [100]
    intro = bytes([10]) + struct.pack("<Q", 1792624547009)
    no_time = lambda slot: struct.pack("<BIII", 14, slot, mp.NO_TIME, mp.NO_TIME)
    left = lambda slot: struct.pack("<BI", 15, slot)

    def say(srv, addr, pay):
        seq[0] += 1
        return srv.answer(struct.pack("<BIBI", 3, cids[addr], 7, seq[0]) + pay, addr)

    def room(d, phones=(a, b, c), **kw):
        srv = mp.Server("game", min_players=len(phones), start_delay=0, laps_path=os.path.join(d, "laps.jsonl"),
                        **kw)
        for k, addr in enumerate(phones):
            cid = cids[addr]
            srv.answer(struct.pack("<BII", 0, 2, cid), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 0) + struct.pack("<BI", 29, M(k)) + bytes(9), addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 1) + NAME, addr)
            srv.answer(struct.pack("<BIBI", 3, cid, 7, 2) + JOIN, addr)
        srv.tick()
        srv.pending.clear()
        assert srv.conns[phones[0]].room.started
        return srv

    def sent(out):
        """{addr: [(slot, inner message) for a 55, (None, 61) for the countdown, ("abort", reason)]}"""
        got = {}
        for x, dg in out:
            if dg[0] == 3 and dg[10] == mp.MSG_FORWARD:
                got.setdefault(x, []).append((dg[11] - 1, dg[17:]))
            elif dg[0] == 3 and dg[10] == mp.MSG_SET_COUNTDOWN:
                got.setdefault(x, []).append((None, 61))
            elif dg[0] == mp.ABORT:
                got.setdefault(x, []).append(("abort", struct.unpack_from("<I", dg, 1)[0]))
        return got

    def tk(srv, now=None):
        for x in srv.conns.values():                # acked: no resends in the way
            x.unacked.clear()
        out, seen = [], set()
        for x, dg in srv.tick(now):                 # a fake later `now` also resends this tick's own packets
            if (x, id(dg)) not in seen:
                seen.add((x, id(dg)))
                out.append((x, dg))
        return out

    def lines(d):
        p = os.path.join(d, "laps.jsonl")
        return [json.loads(x) for x in open(p)] if os.path.exists(p) else []
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
        srv = room(d, grid_timeout=5)
        rm = srv.conns[a].room
        assert rm.members == [1000, 1001, 900002]
        say(srv, a, intro)
        say(srv, b, intro)
        tk(srv)                                     # the relayed 10s
        t0 = rm.intro_at
        got = sent(tk(srv, t0 + 4.9))
        assert got == {}, got
        got = sent(tk(srv, t0 + 5.1))
        assert got[a] == got[b] == [(2, left(2)), (2, no_time(2)), (None, 61)], got
        assert got[c] == [("abort", 1)], got
        assert c not in srv.conns and c in rm.gone and rm.launch is not None
        assert rm.players == [a, b, c], "slots don't shift"
        assert sent(tk(srv, t0 + 6)) == {}, "once"
        # C's late messages: not relayed (it has no connection any more)
        say(srv, c, intro)
        assert sent(tk(srv, t0 + 6.5)) == {}
        tk(srv)
        # A's lap line lists the roster of 8, C included (CC matches the match by it)
        say(srv, a, struct.pack("<BhI", 54, 0, 0))
        rows = lines(d)
        assert [(r["msg"], r["member"], r["slot"]) for r in rows] == [("noshow", 900002, 2), (54, 1000, 0)], rows
        assert rows[0]["why"] == "not loaded after 5 s" and rows[0]["members"] == rows[1]["members"] == [1000, 1001, 900002]
        tk(srv)                                     # A's 54 to B
        # a quitter later still releases the others as v0.36 (C, gone, gets nothing)
        say(srv, b, left(1))
        got = sent(tk(srv, t0 + 7))
        assert got == {a: [(1, left(1)), (1, no_time(1))]}, got
    text = log.getvalue()
    assert text.count("OMP grid: slot 2 (1.2.3.6:3, member 900002) not loaded after 5 s; dropped, sent the 2 other") == 1, text
    # a phone that drops before the launch (Abort): released at once, even before anyone's 10
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as log:
        srv = room(d)
        srv.answer(struct.pack("<BII", mp.ABORT, 1, 0x22), b)
        got = sent(tk(srv))
        assert got[a] == got[c] == [(1, left(1)), (1, no_time(1))] and b not in got, got
        say(srv, a, intro)
        assert [d_[10] for d_ in say(srv, c, intro) if d_[0] == 3] == [61], "the race starts without B"
        assert [(r["msg"], r["member"], r["why"]) for r in lines(d)] == [("noshow", 1001, "dropped before the launch")]
    assert "slot 1 (1.2.3.5:2, member 1001) dropped before the launch; dropped, sent the 2 other phone(s) its slot " \
        "as left (v0.37, #891)" in log.getvalue(), log.getvalue()          # v0.41: not the running version
    # 1v1: the other never loads; the one who did gets 15, 14 and 61 (its phone then ends the race: forfeit)
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        srv = room(d, phones=(a, b), grid_timeout=5)
        say(srv, a, intro)
        tk(srv)
        got = sent(tk(srv, srv.conns[a].room.intro_at + 6))
        assert got == {a: [(1, left(1)), (1, no_time(1)), (None, 61)], b: [("abort", 1)]}, got
    # --grid-timeout 0: waits for ever (v0.36)
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        srv = room(d, grid_timeout=0)
        say(srv, a, intro)
        say(srv, b, intro)
        tk(srv)
        assert sent(tk(srv, srv.conns[a].room.intro_at + 20)) == {} and c in srv.conns
    # after the launch a drop is not a no-show (nothing new)
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        srv = room(d, phones=(a, b))
        say(srv, a, intro)
        say(srv, b, intro)
        tk(srv)
        srv.answer(struct.pack("<BII", mp.ABORT, 1, 0x22), b)
        assert sent(tk(srv)) == {} and lines(d) == []
    print("ok: grid timeout drops a phone that never loads; the others start without it (v0.37, #891)")

def check_member_links():
    """v0.40 (#1099, #979 D5, D11): linked members in MP."""
    import rr3_build_policy as policy
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    req = lambda size: bytes.fromhex("30 03 00 00 00 00") + struct.pack("<I", size)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])

    def payloads(out):
        return [d[10:] for d in out if d[:1] == bytes([3])]

    def invite_room(out):
        p = [x for x in payloads(out) if x[:1] == bytes([mp.MSG_INVITE_ROOM])]
        assert len(p) == 1, out
        return struct.unpack_from("<iBI", p[0], 1)

    def touch(path, n):
        os.utime(path, (time.time() + n, time.time() + n))

    with tempfile.TemporaryDirectory() as d:
        kpath = os.path.join(d, "rr3-member-links.json")
        # the file as CC writes it; a bad group, an overlapping one and low ids are skipped
        json.dump({"groups": [[900025, 1001], [900002], [900025, 900030], [5, 999, 1040, 1041], [1050, "x", 1051]],
                   "linked": {"1001": "2026-11-25"}, "sent": {"1001": "Tom2"}}, open(kpath, "w"))
        links = mp.MemberLinks(kpath)
        assert links.group(900025) == [1001, 900025] and links.primary(900025) == 1001
        assert links.group(900002) == [900002] and links.group(900030) == [900030]
        assert links.group(1041) == [1040, 1041] and links.group(1051) == [1050, 1051]
        assert links.primary(4242) == 4242 and links.group(None) == [None]
        assert mp.MemberLinks(os.path.join(d, "missing.json")).group(900025) == [900025]
        assert mp.MemberLinks(None).primary(900025) == 900025
        open(os.path.join(d, "bad.json"), "w").write("{not json")
        assert mp.MemberLinks(os.path.join(d, "bad.json")).group(900025) == [900025]
        json.dump({"groups": [[1001, 900025, 900026]]}, open(kpath, "w"))
        touch(kpath, 5)
        assert links.group(900026) == [1001, 900025, 900026] and links.group(1041) == [1041], "re-read on mtime"

        # names and leagues: the primary's
        mem, usr = os.path.join(d, "members.json"), os.path.join(d, "usernames.json")
        json.dump({"next": 1027, "members": {"k" * 60 + "aaaa": 1001, "k" * 60 + "bbbb": 900025,
                                            "k" * 60 + "cccc": 900002}}, open(mem, "w"))
        json.dump({"k" * 60 + "aaaa": "Tom", "k" * 60 + "bbbb": "OldName"}, open(usr, "w"))
        assert mp.Names(mem, usr, links=links).name(900025) == "Tom"
        assert mp.Names(mem, usr).name(900025) == "OldName", "without links: as v0.39"
        assert mp.Names(mem, usr, links=links).name(900002) == "Racer cccc"
        lpath = os.path.join(d, "leagues.json")
        json.dump({"1001": {"served": 2}, "900025": {"served": 3}, "900002": {"served": 2}}, open(lpath, "w"))
        assert mp.Leagues(lpath, links).league(900025) == 2 and mp.Leagues(lpath).league(900025) == 3
        assert mp.Leagues(lpath, links).league(None) == 1
        # invites: one listed member admits the group
        ipath = os.path.join(d, "invites.json")
        json.dump({"7": {"members": [900025, 900002]}, "8": {"members": [900030]}}, open(ipath, "w"))
        assert mp.Invites(ipath, links).members(7) == {1001, 900025, 900026, 900002}
        assert mp.Invites(ipath, links).members(8) == {900030} and mp.Invites(ipath).members(7) == {900025, 900002}

        # bans (D5): a rule on 900025 drops 1001 at message 29
        bpath = os.path.join(d, "blocklist.txt")
        open(bpath, "w").write("member 900025  # this test\n")
        bl = policy.Blocklist(bpath)
        srv = mp.Server("game", blocklist=bl, links=links)
        A, B, C, D = (("10.9.0.%d" % k, k) for k in range(1, 5))
        with contextlib.redirect_stdout(io.StringIO()) as log:
            srv.answer(init(0x901), A)
            srv.answer(dat(0x901, 0, mid(1001)), A)
            assert A not in srv.conns, "member 1001 is linked to the blocked 900025"
            srv.answer(init(0x903), C)
            srv.answer(dat(0x903, 0, mid(900002)), C)
            assert C in srv.conns, "an unlinked member is not blocked"
        assert "blocked (member 900025)" in log.getvalue(), log.getvalue()
        bl.group = None
        srv = mp.Server("game", blocklist=bl)                            # without links: as v0.39
        srv.answer(init(0x901), A)
        with contextlib.redirect_stdout(io.StringIO()):
            srv.answer(dat(0x901, 0, mid(1001)), A)
        assert A in srv.conns
        # v0.53 (#1310): an MP-only rule on 900025 covers its group too; a CC-side list ignores it
        open(bpath, "w").write("mp member 900025  # this test\n")
        for mp_side in (True, False):
            blm = policy.Blocklist(bpath, mp=mp_side)
            srv = mp.Server("game", blocklist=blm, links=links)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                srv.answer(init(0x901), A)
                srv.answer(dat(0x901, 0, mid(1001)), A)
            assert (A not in srv.conns) == mp_side, mp_side
            assert ("blocked (mp member 900025)" in log.getvalue()) == mp_side, log.getvalue()

        # one phone per group (D11): public rooms
        def server(leagues=None):                                       # no league split by default
            s = mp.Server("game", min_players=3, max_players=3, start_delay=0, leagues=leagues,
                          invites=mp.Invites(ipath, links), private_path=os.path.join(d, "private.json"),
                          links=links)
            for k, (addr, m) in enumerate(((A, 1001), (B, 900025), (C, 900002), (D, 1001)), 1):
                s.answer(init(0x900 + k), addr)
                s.answer(dat(0x900 + k, 0, mid(m)), addr)
            return s
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            srv = server()
            srv.answer(dat(0x901, 1, jn(5000)), A)
            room = srv.conns[A].room
            assert room is not None
            out = srv.answer(dat(0x902, 1, jn(5000)), B)
            assert unavailable in payloads(out) and srv.conns[B].room is None and room.players == [A]
            out = srv.answer(dat(0x902, 2, jn(6001)), B)                   # any room, any event
            assert unavailable in payloads(out) and srv.conns[B].room is None
            srv.answer(dat(0x903, 1, jn(5000)), C)                           # unlinked: joins
            srv.answer(dat(0x904, 1, jn(5000)), D)                           # same member id: not a group
            assert room.players == [A, C, D] and room.lobby, "full: locked"
            out = srv.answer(dat(0x902, 3, jn(5000)), B)                     # still in the match
            assert unavailable in payloads(out)
            room.done.update((A, D))                                         # both 1001 phones finished (a real 14)
            srv.answer(dat(0x902, 4, jn(5000)), B)
            assert srv.conns[B].room is not None and srv.conns[B].room is not room, "admitted after the finish"
            # a held join (36 before 29, with leagues) is checked when the 29 arrives
            srv = server(mp.Leagues(lpath, links))
            srv.answer(dat(0x901, 1, jn(5000)), A)
            E = ("10.9.0.5", 5)
            srv.answer(init(0x905), E)
            srv.answer(dat(0x905, 0, jn(5000)), E)
            out = srv.answer(dat(0x905, 1, mid(900026)), E)
            assert unavailable in payloads(out) and srv.conns[E].room is None
            srv.answer(struct.pack("<BII", mp.ABORT, 0, 0x901), A)           # A drops: B may join
            srv.answer(dat(0x902, 1, jn(5000)), B)
            assert srv.conns[B].room is not None
            # private rooms: the linked phone can't join A's room; invited by member 900025, A's phone is admitted
            srv = server()
            rid, _ok, key = invite_room(srv.answer(dat(0x903, 1, req(3)), C))
            srv.answer(dat(0x903, 2, join(rid, key)), C)
            json.dump({str(rid): {"members": [900025]}}, open(ipath, "w"))
            touch(ipath, 30)
            srv.answer(dat(0x901, 1, join(rid, key)), A)
            assert srv.conns[A].room is srv.private[rid], "an invite to 900025 admits 1001's phone"
            out = srv.answer(dat(0x902, 1, join(rid, key)), B)
            assert unavailable in payloads(out) and srv.conns[B].room is None
            # a linked host's own 39 refused: its room closes
            rid2, _ok, key2 = invite_room(srv.answer(dat(0x902, 2, req(2)), B))
            out = srv.answer(dat(0x902, 3, join(rid2, key2)), B)
            assert unavailable in payloads(out) and rid2 not in srv.private
        text = log.getvalue()
        for want in ("OMP join from 10.9.0.2:2 (event 5000) refused: member 900025 is linked to member 1001, "
                     "which is in a room or a match",
                     f"OMP invite room {rid}: join from 10.9.0.2:2 (member 900025) refused: member 900025 is linked",
                     f"OMP invite room {rid2} closed: its host was refused"):
            assert want in text, (want, text)
        # without links, linked ids share rooms as before
        with contextlib.redirect_stdout(io.StringIO()):
            srv = mp.Server("game", min_players=3)
            for k, (addr, m) in enumerate(((A, 1001), (B, 900025)), 1):
                srv.answer(init(0x900 + k), addr)
                srv.answer(dat(0x900 + k, 0, mid(m)), addr)
                srv.answer(dat(0x900 + k, 1, jn(5000)), addr)
            assert srv.conns[A].room is srv.conns[B].room
    print("ok: linked members: group bans, names, leagues, invites, one phone per room (v0.40, #1099)")


def check_custom_rooms():
    """v0.43 (#1109 option A): custom rooms and scheduled sessions."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])

    def payloads(out):
        return [d[10:] for d in out if d[:1] == bytes([3])]

    T = 1796000000                                   # 2026-11-29T00:53:20Z
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.11.0.%d" % k, k) for k in range(1, 10)]
    with tempfile.TemporaryDirectory() as d:
        apath, lpath, cpath, laps = (os.path.join(d, f) for f in ("rooms.json", "live.json", "cars.json",
                                                                  "laps.jsonl"))
        json.dump({"rooms": [
            {"id": "sched", "name": "Saturday", "open": iso(T), "start": iso(T + 600), "track": 26, "laps": 3,
             "league": 2, "size": 2, "min_players": 2},
            {"id": "full", "name": "When full", "open": iso(T), "track": 24, "laps": 2, "league": 1, "size": 2},
            {"id": "priv", "name": "Private", "open": iso(T), "start": iso(T + 600), "track": 26, "laps": 1,
             "league": 1, "private": True, "members": [1007]},
            {"id": "later", "name": "Later", "open": iso(T + 5000), "track": 26, "laps": 1, "league": 1},
            {"id": "bad", "name": "Bad track", "open": iso(T), "track": 9999, "laps": 1, "league": 1}]},
            open(apath, "w"))
        json.dump({"sched": [336, 337]}, open(cpath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            rooms = mp.CustomRoomsFile(apath, lambda t: print(t))
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001, custom_rooms=rooms,
                            custom_live=lpath, custom_cars=mp.CustomCars(cpath), laps_path=laps)
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0x700 + k), addr)
                srv.answer(dat(0x700 + k, 0, mid(M(k))), addr)
            srv.tick(unix=T - 10)
            assert srv.custom == {} and not os.path.exists(lpath), "nothing before open"
            srv.tick(unix=T)
            assert sorted(srv.custom) == ["full", "priv", "sched"], sorted(srv.custom)
            live = json.load(open(lpath))
            assert oct(os.stat(lpath).st_mode & 0o777) == "0o600"
            assert (live["host"], live["port"]) == ("1.2.3.4", 62001)
            e = next(r for r in live["rooms"] if r["entry"] == "sched")
            assert e["state"] == "open" and e["index"] == 0 and e["room"] == e["link"] and e["key"] > 0, e
            assert (e["league"], e["track"], e["laps"], e["size"], e["expires"]) == (2, 26, 3, 2, T + 600), e
            assert e["members"] == [] and e["ready"] == [], e
            link, key = e["link"], e["key"]
            A, B, C, D, E, F, G, H, I = phones
            # wrong key, private non-member: 47; a member of any league joins
            assert unavailable in payloads(srv.answer(dat(0x701, 1, join(link, key ^ 1)), A))
            p = next(r for r in live["rooms"] if r["entry"] == "priv")
            assert unavailable in payloads(srv.answer(dat(0x701, 2, join(p["link"], p["key"])), A))
            srv.answer(dat(0x707, 1, join(p["link"], p["key"])), G)          # member 1007
            assert srv.conns[G].room is not None and srv.conns[G].room.custom == "priv"
            # sched: A and B join; a wrong car gets 47; C overflows
            out = srv.answer(dat(0x701, 3, join(link, key)), A)
            # v0.50 (#1109): the first thing a seated phone gets is 61 set 0 (its 30 s launch timer off)
            assert payloads(out)[:1] == [mp.clear_countdown()] == [bytes([mp.MSG_SET_COUNTDOWN, 0]) + bytes(8)], out
            srv.answer(dat(0x702, 1, join(link, key)), B)
            room0 = srv.conns[A].room
            assert room0.custom == "sched" and room0.players == [A, B] and not room0.lobby, "waits for start"
            out = srv.answer(dat(0x701, 4, car(120)), A)
            assert unavailable in payloads(out) and srv.conns[A].room is None
            srv.answer(dat(0x701, 5, join(link, key)), A)
            assert srv.conns[A].room is room0
            srv.answer(dat(0x701, 6, car(336)), A)
            srv.answer(dat(0x702, 2, car(337)), B)
            assert not room0.lobby, "full but scheduled: no roster before start"
            srv.answer(dat(0x703, 1, join(link, key)), C)
            room1 = srv.conns[C].room
            assert room1 is not room0 and room1.custom == "sched" and room1.custom_index == 1
            assert room1.room_id != room0.room_id and room1.pass_key == key
            srv.answer(dat(0x703, 2, car(336)), C)
            srv.tick(unix=T + 1)
            live = json.load(open(lpath))
            s1 = [r for r in live["rooms"] if r["entry"] == "sched"]
            assert [(r["index"], r["link"], r["members"], r["ready"]) for r in s1] == \
                [(0, link, [900002, 1001], [900002, 1001]), (1, link, [900003], [900003])], s1
            # status: not in the counts, a separate custom count; no laps lines
            st = srv.status()
            assert st["rooms"] == 0 and st["in_rooms"] == 0 and st["room_list"] == [], st
            assert st["custom"] == {"rooms": 3, "players": 4}, st["custom"]
            srv.lap_line(room0, 1001, 0, {"msg": 54})
            assert not os.path.exists(laps), "no laps lines for custom rooms"
            # full: no start, starts when full with cars
            f = next(r for r in live["rooms"] if r["entry"] == "full")
            srv.answer(dat(0x704, 1, join(f["link"], f["key"])), D)
            srv.answer(dat(0x704, 2, car(120)), D)                            # no cars file entry: any car
            srv.answer(dat(0x705, 1, join(f["link"], f["key"])), E)
            out = srv.answer(dat(0x705, 2, car(121)), E)
            assert any(x[:1] == bytes([mp.MSG_LOBBY_SETTINGS]) for x in payloads(out)), "full: roster"
            assert srv.conns[D].room.custom_state == "started"
            srv.answer(dat(0x706, 1, join(f["link"], f["key"])), F)          # after it started: overflow
            assert srv.conns[F].room.custom_index == 1 and srv.conns[F].room.custom_state == "open"
            srv.pending.clear()
            # start: room0 (2 with cars) starts, room1 (1) closes, priv (G without a car) closes
            out = srv.tick(unix=T + 600)
            assert room0.lobby and room0.custom_state == "started"
            assert {a for a, d in out if d[10:11] == bytes([mp.MSG_LOBBY_SETTINGS])} == {A, B}, out
            assert room1.custom_state == "closed" and srv.conns[C].room is None
            assert any(a == C and d[10:] == unavailable for a, d in out)
            assert srv.conns[G].room is None
            assert unavailable in payloads(srv.answer(dat(0x708, 1, join(link, key)), H)), "ended: no joins"
            # without start: closed --private-ttl after open
            srv.tick(unix=T + int(mp.PRIVATE_TTL_S))
            assert srv.conns[F].room is None
            live = json.load(open(lpath))
            assert {(r["entry"], r["index"], r["state"]) for r in live["rooms"]} == {
                ("sched", 0, "started"), ("sched", 1, "closed"), ("full", 0, "started"), ("full", 1, "closed"),
                ("priv", 0, "closed")}, live["rooms"]
            # an entry removed from the file closes its rooms; ended entries are dropped after CUSTOM_KEEP_S
            json.dump({"rooms": [{"id": "later2", "name": "x", "open": iso(T + 700), "track": 26, "laps": 1,
                                  "league": 1}]}, open(apath, "w"))
            os.utime(apath, (time.time() + 5, time.time() + 5))
            rooms.checked = 0
            srv.tick(unix=T + 700)
            l2 = srv.custom["later2"]
            srv.answer(dat(0x709, 1, join(l2["link"], l2["key"])), I)
            json.dump({"rooms": []}, open(apath, "w"))
            os.utime(apath, (time.time() + 10, time.time() + 10))
            rooms.checked = 0
            srv.tick(unix=T + 701)
            assert srv.conns[I].room is None
            srv.tick(unix=T + int(mp.PRIVATE_TTL_S) + mp.CUSTOM_KEEP_S + 1)
            assert srv.custom == {} and srv.custom_links == {} and json.load(open(lpath))["rooms"] == []
        text = log.getvalue()
        for want in ("entry bad skipped: track 9999 is not a known track id", "custom room sched: join from",
                     "refused: wrong pass key", "member 1001 is not on the private room's list",
                     "taken out: car 120 is not in the custom room's league 2 cars", "opened as overflow",
                     "closed: below the minimum at the start (1 of 2 phone(s))", "taken out at the start: no car",
                     "started with 2 phone(s)", "refused: the session has started or ended",
                     "closed: not full 900 s after it opened", "closed: its entry was removed from the admin file"):
            assert want in text, (want, text)
    print("ok: custom rooms: open, keys, members, cars, overflow, start, minimum, live file (v0.43, #1109)")


def check_repeat_rooms():
    """v0.47 (#1218): a repeating admin entry is one custom room per start."""
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    T = 1796688000                              # 2026-12-08 00:00:00 UTC
    with tempfile.TemporaryDirectory() as d:
        apath, lpath = os.path.join(d, "rooms.json"), os.path.join(d, "live.json")
        json.dump({"rooms": [{"id": "nascar", "name": "NASCAR ovals", "open": iso(T - 300), "start": iso(T),
                              "every": 1200, "league": 1, "size": 22,
                              "races": [{"track": 92, "laps": 8}, {"track": 31, "laps": 8},
                                        {"track": 87, "laps": 16}]}]}, open(apath, "w"))
        with contextlib.redirect_stdout(io.StringIO()):
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001,
                            custom_rooms=mp.CustomRoomsFile(apath, lambda t: None), custom_live=lpath)
            srv.tick(unix=T - 400)
            assert srv.custom == {}, "before the first open"
            srv.tick(unix=T - 300)
            assert sorted(srv.custom) == ["nascar-12080000"], sorted(srv.custom)
            e = next(r for r in json.load(open(lpath))["rooms"] if r["entry"] == "nascar-12080000")
            assert (e["state"], e["track"], e["laps"], e["size"], e["expires"]) == ("open", 92, 8, 22, T), e
            srv.tick(unix=T + 5)                # nobody joined: the first room closes at its start
            srv.tick(unix=T + 900)              # the second start's room opens: Indianapolis
            rooms = {r["entry"]: r for r in json.load(open(lpath))["rooms"]}
            e = rooms["nascar-12080020"]
            assert (e["state"], e["track"], e["laps"], e["expires"]) == ("open", 31, 8, T + 1200), e
            assert rooms.get("nascar-12080000", {}).get("state") != "open", rooms
            srv.tick(unix=T + 2100)             # the third: Richmond, 16 laps
            e = next(r for r in json.load(open(lpath))["rooms"] if r["entry"] == "nascar-12080040")
            assert (e["state"], e["track"], e["laps"]) == ("open", 87, 16), e
            # rr3_custom_rooms v1.4 (#1238): tick() passes time.time(), a float; over an hour after the
            # first start v1.2-v1.3 raised TypeError and every timer stopped
            srv.tick(unix=T + 3 * 3600 + 2100.5)    # start k = 11 opens: Richmond again
            assert "nascar-12080340" in srv.custom, sorted(srv.custom)
            e = next(r for r in json.load(open(lpath))["rooms"] if r["entry"] == "nascar-12080340")
            assert (e["state"], e["track"], e["expires"]) == ("open", 87, T + 3 * 3600 + 2400), e
    print("ok: a repeating custom room entry opens one room per start, races in turn (v0.47, #1218)")


def check_club_rooms():
    """v0.52 (#1269, clubs v1): club rounds from the third rooms file. v0.72
    (decision 20): the entry's "grid" seats the phones in that order at the
    start (B before A, who joined first)."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])
    payloads = lambda out: [d[10:] for d in out if d[:1] == bytes([3])]
    T = 1796590800
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.14.0.%d" % k, k) for k in range(1, 5)]
    with tempfile.TemporaryDirectory() as d:
        apath, cpath, lpath, laps = (os.path.join(d, f) for f in ("a.json", "clubs.json", "live.json", "laps.jsonl"))
        json.dump({"rooms": []}, open(apath, "w"))
        rnd = {"club": 12, "champ": 3, "round": 4}
        json.dump({"rooms": [{"id": "c-12-3-4", "name": "GT3 Sprint Cup - R4", "open": iso(T - 900),
                              "start": iso(T), "track": 24, "laps": 12, "league": 2, "size": 2,
                              "min_players": 2, "private": True, "members": [1001, 900002, 900003], "rated": False,
                              "contact": True, "cars": "PRR_GT3_2018_19", "round": rnd, "overflow": False,
                              "grid": [900002, 1001]}]},
                  open(cpath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            clubs = mp.CustomRoomsFile(cpath, lambda t: print(t), limit=mp.CLUB_ENTRIES_MAX)
            rep = mp.Replays(os.path.join(d, "replays"))
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001, laps_path=laps,
                            replays=rep, custom_live=lpath,
                            custom_rooms=mp.CustomRoomsSet(mp.CustomRoomsFile(apath, lambda t: None), None, clubs))
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0x800 + k), addr)
                srv.answer(dat(0x800 + k, 0, mid(M(k))), addr)
            srv.tick(unix=T - 900)
            st = srv.custom["c-12-3-4"]
            A, B, C, D = phones
            srv.answer(dat(0x801, 1, join(st["link"], st["key"])), A)
            srv.answer(dat(0x802, 1, join(st["link"], st["key"])), B)
            out = srv.answer(dat(0x803, 1, join(st["link"], st["key"])), C)      # full: 47, no overflow
            assert unavailable in payloads(out) and srv.conns[C].room is None and len(st["rooms"]) == 1
            live = json.load(open(lpath))["rooms"]
            assert live[0]["round"] == rnd, live
            room = srv.conns[A].room
            srv.answer(dat(0x801, 2, car(336)), A)
            srv.answer(dat(0x802, 2, car(337)), B)
            assert room.players == [A, B]
            srv.tick(unix=T)                                                     # start: roster
            assert room.players == [B, A], "v0.72: the club's grid, not join order"
            srv.tick(unix=T + 1)                                                 # race start (8): replay
            assert room.custom_state == "started" and room.started
            r = next(iter(rep.races.values()))
            assert r["max_s"] == mp.CLUB_REPLAY_MAX_S
            assert srv.replayable(room) and srv.club_round(room)
            srv.lap_line(room, 1001, 0, {"msg": 54, "laps": 1, "best_ms": 90000})
            row = json.loads(open(laps).read().splitlines()[0])
            assert row["round"] == "c-12-3-4" and row["member"] == 1001, row
            # the live file keeps the room past CUSTOM_KEEP_S while the entry is in the clubs file
            srv.tick(unix=T + mp.CUSTOM_KEEP_S + 60)
            assert any(x["entry"] == "c-12-3-4" for x in json.load(open(lpath))["rooms"])
            json.dump({"rooms": []}, open(cpath, "w"))                           # CC settled and removed it
            os.utime(cpath, (time.time() + 5, time.time() + 5))
            clubs.checked = 0
            srv.tick(unix=T + mp.CUSTOM_KEEP_S + 61)
            assert "c-12-3-4" not in srv.custom and json.load(open(lpath))["rooms"] == []
            rep.close(room, "test")
        text = log.getvalue()
        assert "refused: room full (no overflow)" in text and "custom room c-12-3-4/0" in text, text
        assert "grid 900002, 1001" in text, text
        h = json.loads(gzip.open(r["path"][:-len(".part")] + ".gz").read().split(b"\n", 1)[0])
        assert h["round"] == "c-12-3-4" and h["private"] is True, h     # v0.64: unchanged (private since v0.59)
    print("ok: club rounds: no overflow, replay (4 h cap) and lap rows with the round, live until settled (v0.52), "
          "seated by the entry's grid (v0.72)")


def check_custom_room_leaves():
    """v0.67 (#1227): leaving a custom room is logged, with the time and why."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    T = 1796000000
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.14.0.%d" % k, k) for k in range(1, 7)]
    stamp = re.compile(r"^\[----\] \d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d{3} OMP ")      # v0.71: with the date
    with tempfile.TemporaryDirectory() as d:
        apath, cpath = os.path.join(d, "rooms.json"), os.path.join(d, "cars.json")
        json.dump({"rooms": [
            {"id": "five", "name": "Five", "open": iso(T), "track": 24, "laps": 2, "league": 1, "size": 5},
            {"id": "other", "name": "Other", "open": iso(T), "track": 24, "laps": 2, "league": 1, "size": 5},
            {"id": "two", "name": "Two", "open": iso(T), "track": 24, "laps": 2, "league": 1, "size": 2}]},
            open(apath, "w"))
        json.dump({"five": [336, 337]}, open(cpath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            rooms = mp.CustomRoomsFile(apath, lambda t: print(t))
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001, custom_rooms=rooms,
                            custom_cars=mp.CustomCars(cpath), idle_s=60)
            now = time.monotonic()
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0x900 + k), addr)
                srv.answer(dat(0x900 + k, 0, mid(M(k))), addr)
            srv.tick(now, unix=T)
            five, other, two = srv.custom["five"], srv.custom["other"], srv.custom["two"]
            A, B, C, D, E, F = phones
            for k, addr in enumerate((A, B, C, D), 1):
                srv.answer(dat(0x900 + k, 1, join(five["link"], five["key"])), addr)
            room = srv.conns[A].room
            assert room.players == [A, B, C, D], room.players
            # A goes silent (idle), B aborts, C joins another entry's room, D a public room
            for k, addr in enumerate((B, C, D, E, F), 2):
                srv.conns[addr].last = now + 100
            srv.tick(now + 61, unix=T + 1)
            assert A not in srv.conns and room.players == [B, C, D], room.players
            srv.answer(struct.pack("<BI", 2, 0x902), B)                  # Abort
            assert room.players == [C, D], room.players
            srv.answer(dat(0x903, 2, join(other["link"], other["key"])), C)
            assert room.players == [D] and srv.conns[C].room.custom == "other"
            srv.answer(dat(0x904, 2, struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, 0, 5000)), D)
            assert room.players == [], room.players
            # a wrong car: taken out (logged as before, with the time); a started room's phone is no leave
            srv.answer(dat(0x905, 1, join(five["link"], five["key"])), E)
            srv.answer(dat(0x905, 2, car(120)), E)
            assert srv.conns[E].room is None
            # v0.68 (#1651): every seat stays in the live file's "seats", after a leave or a 47
            r5 = next(r for r in srv.custom_live_data(T + 2)["rooms"] if r["entry"] == "five")
            assert sorted(m for m, _t in r5["seats"]) == sorted(M(k) for k in range(1, 6)) and r5["members"] == [], r5
            assert all(isinstance(t, float) and t > 1e9 for _m, t in r5["seats"]), r5["seats"]
            srv.answer(dat(0x905, 3, join(two["link"], two["key"])), E)
            srv.answer(dat(0x906, 1, join(two["link"], two["key"])), F)
            srv.answer(dat(0x905, 4, car(336)), E)
            srv.answer(dat(0x906, 2, car(337)), F)
            started = srv.conns[E].room
            assert started.custom_state == "started" and started.lobby, started.custom_state
            srv.answer(struct.pack("<BI", 2, 0x906), F)                  # Abort after the start
        text = log.getvalue()
        lines = [l for l in text.splitlines() if "OMP custom room" in l]
        want = [f"member {M(1)} left: silent for 60 s (3/5)",
                f"member {M(2)} left: Abort (the phone ended the connection) (2/5)",
                f"member {M(3)} left: moved to custom room other/0 (",
                f"member {M(4)} left: joined a public room (0/5)"]
        for w in want:
            hit = [l for l in lines if w in l]
            assert len(hit) == 1 and stamp.match(hit[0]), (w, lines)
        assert sum(" left: " in l for l in lines) == 4, lines            # not E (taken out), not F (started)
        for w in (f"member {M(5)} taken out: car 120", f"member {M(1)} joined (1/5)", "started with 2 phone(s)"):
            hit = [l for l in lines if w in l]
            assert hit and all(stamp.match(l) for l in hit), (w, lines)
    print("ok: leaving a custom room is logged with the time and why (idle, Abort, another room, public); "
          "custom room lines carry the time (v0.67, #1227); seats kept in the live file (v0.68, #1651)")


def check_custom_room_replays():
    """v0.64 (#1565, Tom 2026-12-10): a player-made custom room (not a
    club round) is recorded, marked private; runs and selector rooms not."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    T = 1796000000
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.15.0.%d" % k, k) for k in range(1, 3)]
    with tempfile.TemporaryDirectory() as d:
        apath = os.path.join(d, "rooms.json")
        json.dump({"rooms": [{"id": "u-77", "name": "topspeed's room", "open": iso(T), "track": 24, "laps": 3,
                              "league": 1, "size": 2, "private": True, "members": [1001, 900002]}]},
                  open(apath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            rep = mp.Replays(os.path.join(d, "replays"))
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001, replays=rep,
                            custom_rooms=mp.CustomRoomsFile(apath, lambda t: None))
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0xa00 + k), addr)
                srv.answer(dat(0xa00 + k, 0, mid(M(k))), addr)
            srv.tick(unix=T)
            st = srv.custom["u-77"]
            A, B = phones
            for k, (addr, c_) in enumerate(((A, 336), (B, 337)), 1):
                srv.answer(dat(0xa00 + k, 1, join(st["link"], st["key"])), addr)
                srv.answer(dat(0xa00 + k, 2, car(c_)), addr)
            room = srv.conns[A].room
            assert room.custom == "u-77" and room.private and not room.detached and room.lobby
            assert not srv.club_round(room) and srv.replayable(room)
            srv.tick(unix=T + 1)                                                 # race start (8): replay
            assert room.started and len(rep.races) == 1
            r = next(iter(rep.races.values()))
            assert r["max_s"] == mp.REPLAY_MAX_S
            rep.close(room, "test")
            # a run of a session never; a session's race room and a selector room as said
            run = mp.Room(mp.CUSTOM_KIND, 0, 1)
            run.private, run.custom = True, "s-1"
            for phase, want in (("practice", False), ("qualy", False), ("race", True), (None, True)):
                run.session_phase = phase
                assert srv.replayable(run) is want, phase
            assert not srv.replayable(mp.Room(3, 4, 1))                         # selector (detached)
        assert "recording private OMP race" in log.getvalue(), log.getvalue()
        h = json.loads(gzip.open(r["path"][:-len(".part")] + ".gz").read().split(b"\n", 1)[0])
        assert h["private"] is True and "round" not in h and h["mp"] == mp.VERSION, h
        assert [p["member"] for p in h["players"]] == [1001, 900002], h["players"]
    print("ok: a player's custom room is recorded as private (no round, 14 days); runs and selector rooms "
          "not (v0.64, #1565)")


def check_session_rooms():
    """v0.62 (#1524 S4-S5, S9): race sessions. Runs start "fill" s after
    the first phone with a car (one phone is enough) or at once when every
    registered member is in; a join to a started run opens the next run;
    no run starts after the window; lap rows carry session and phase, a
    run's 57 is written; "phase" in the live file; the race room is
    members only, no overflow, ordered by "grid"; a phone whose build has
    no omp-session gets 47 in Practice and Qualy runs only (v0.63,
    decision 17): the race room seats it, and with no qualy time CC's grid
    puts it at the back. v0.65 (decision 24): "member_cars": another car
    than the member's gets 47 at once; the member's own car (A, 336) races."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])
    payloads = lambda out: [d[10:] for d in out if d[:1] == bytes([3])]
    rosters = lambda out: {a for a, d in out if d[10:11] == bytes([mp.MSG_LOBBY_SETTINGS])}
    T = 1796677200                                   # practice from T, qualy T+1800, race room T+3000, race T+3300
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.15.0.%d" % k, k) for k in range(1, 7)]
    A, B, C, D, E, F = phones                       # members M(1)..M(6)
    labels = {mp.ip_key(x): "PRR b69-stable" if x == D else "PRR b70-stable" for x in phones}

    class Admit:                                    # CC's admit file: every phone admitted with its label
        def get(self, key):
            return labels.get(key)
    entry = {"id": "s-7", "name": "Sunday GT3", "open": iso(T), "start": iso(T + 3300), "track": 24, "laps": 5,
             "league": 2, "size": 2, "min_players": 2, "private": True,
             "members": [M(1), M(2), M(3), M(4), M(6)], "cars": "PRR_GT3_2018_19", "overflow": False,
             "phases": [{"kind": "practice", "from": iso(T), "to": iso(T + 1800), "laps": 4},
                        {"kind": "qualy", "from": iso(T + 1800), "to": iso(T + 3000), "laps": 3}],
             "fill": 20, "member_cars": {str(M(1)): 336, str(M(6)): 336}}     # v0.65 (decision 24)
    with tempfile.TemporaryDirectory() as d:
        spath, lpath, laps = (os.path.join(d, f) for f in ("sessions.json", "live.json", "laps.jsonl"))
        json.dump({"rooms": [entry]}, open(spath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            sessions = mp.CustomRoomsFile(spath, lambda t: print(t), limit=mp.SESSION_ENTRIES_MAX)
            rep = mp.Replays(os.path.join(d, "replays"))
            srv = mp.Server("game", start_delay=0, game_host="1.2.3.4", game_port=62001, laps_path=laps,
                            custom_live=lpath, admit=Admit(), replays=rep, session_build=70,
                            custom_rooms=mp.CustomRoomsSet(None, None, None, sessions))
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0x900 + k), addr)
                srv.answer(dat(0x900 + k, 0, mid(M(k))), addr)
            srv.tick(unix=T)
            st = srv.custom["s-7"]
            link, key = st["link"], st["key"]
            live = json.load(open(lpath))["rooms"]
            assert [(r["phase"], r["state"], r["laps"]) for r in live] == [("practice", "open", 4)], live
            # a phone on b69 (no omp-session) and a non-member get 47
            assert unavailable in payloads(srv.answer(dat(0x904, 1, join(link, key)), D))
            assert unavailable in payloads(srv.answer(dat(0x905, 1, join(link, key)), E))
            # A alone: the run waits for a car, then starts "fill" s later with one phone
            srv.answer(dat(0x901, 1, join(link, key)), A)
            run1 = srv.conns[A].room
            assert run1.session_phase == "practice" and run1.fill_unix is None
            srv.answer(dat(0x901, 2, car(336)), A)
            assert run1.fill_unix == T + 20 and not run1.lobby
            srv.tick(unix=T + 1)
            assert json.load(open(lpath))["rooms"][0]["fill_at"] == T + 20
            srv.tick(unix=T + 19)
            assert not run1.lobby
            out = srv.tick(unix=T + 20)
            assert run1.lobby and run1.custom_state == "started" and rosters(out) == {A}, out
            # MP keeps an open room of the phase (the link finds it); B joins it, a started run is never joined
            run2 = next(r for r in st["rooms"] if r.custom_state == "open")
            assert run2.session_phase == "practice" and run2 is not run1
            srv.answer(dat(0x902, 1, join(link, key)), B)
            assert srv.conns[B].room is run2
            # a run fills when every registered member is in with a car: here size 2 = B and C, not all: fill
            srv.answer(dat(0x902, 2, car(337)), B)
            srv.answer(dat(0x903, 1, join(link, key)), C)
            out = srv.answer(dat(0x903, 2, car(336)), C)
            assert not run2.lobby and run2.fill_unix == T + 20 + 20
            # C joins again while its run waits: same run; a third phone goes to the next run (run3)
            srv.answer(dat(0x906, 1, join(link, key)), F)
            run3 = srv.conns[F].room
            assert run3 is not run2 and run3.session_phase == "practice" and run2.players == [B, C]
            # lap rows: session and phase; a run's 57 is written
            srv.record_lap(run1, srv.conns[A], 0, struct.pack("<BhI", 54, 1, 91234))
            srv.record_lap(run1, srv.conns[A], 0, struct.pack("<BBI", 57, 1, 5000))
            rows = [json.loads(x) for x in open(laps).read().splitlines()]
            assert [(r["msg"], r["session"], r["phase"], r["member"]) for r in rows] == \
                [(54, "s-7", "practice", 1001), (57, "s-7", "practice", 1001)], rows
            assert rows[0]["best_ms"] == 91234 and (rows[1]["on"], rows[1]["ms"]) == (1, 5000), rows
            assert "round" not in rows[0] and not srv.replayable(run1)
            # the window closes: the waiting runs close (47), no new run starts
            srv.pending.clear()
            out = srv.tick(unix=T + 1800)
            assert run2.custom_state == "closed" and run3.custom_state == "closed" and srv.conns[B].room is None
            assert any(a == F and d[10:] == unavailable for a, d in out)
            assert not run2.lobby and run1.custom_state == "started"
            live = json.load(open(lpath))["rooms"]
            q = [r for r in live if r["state"] == "open"]
            assert [(r["phase"], r["laps"]) for r in q] == [("qualy", 3)], live
            # qualy: the b69 phone is refused in a qualy run too (decision 17)
            assert unavailable in payloads(srv.answer(dat(0x904, 2, join(link, key)), D))
            assert srv.conns[D].room is None
            # qualy: a run with a phone that never picks a car never starts; between phases none
            srv.answer(dat(0x906, 2, join(link, key)), F)
            assert srv.conns[F].room.session_phase == "qualy" and srv.conns[F].room.fill_unix is None
            # v0.65 (decision 24): F's session car is 336: another car gets 47 at once; then F rejoins
            assert unavailable in payloads(srv.answer(dat(0x906, 3, car(337)), F))
            assert srv.conns[F].room is None
            srv.answer(dat(0x906, 4, join(link, key)), F)
            srv.conns[F].car = None
            srv.tick(unix=T + 3000)                 # qualy over: the race room opens
            assert srv.conns[F].room is None
            race = [r for r in st["rooms"] if r.session_phase == "race"]
            assert len(race) == 1 and race[0].custom_state == "open" and race[0].size == 2
            # the race: any build (v0.63, decision 17: D on b69 is seated), members only, no overflow
            # (C is refused), ordered by grid at the start: D has no qualy time, CC put it last
            for addr, n, c_ in ((D, 3, 337), (A, 3, 336)):
                srv.answer(dat(0x900 + phones.index(addr) + 1, n, join(link, key)), addr)
                srv.answer(dat(0x900 + phones.index(addr) + 1, n + 1, car(c_)), addr)
            assert race[0].players == [D, A], race[0].players
            assert unavailable in payloads(srv.answer(dat(0x903, 3, join(link, key)), C))
            entry["grid"] = [1001, M(4)]
            json.dump({"rooms": [entry]}, open(spath, "w"))
            os.utime(spath, (time.time() + 5, time.time() + 5))
            sessions.checked = 0
            out = srv.tick(unix=T + 3300)
            assert race[0].lobby and race[0].players == [A, D], race[0].players
            assert [d[10:11] for a, d in out if a == D][:1] == [bytes([mp.MSG_LOBBY_SETTINGS])]
            assert srv.replayable(race[0]) is True           # v0.64 (#1565): every custom room's race
            srv.lap_line(race[0], M(4), 0, {"msg": 54, "laps": 1, "best_ms": 90000})
            row = json.loads(open(laps).read().splitlines()[-1])
            assert (row["session"], row["phase"]) == ("s-7", "race"), row
            assert unavailable in payloads(srv.answer(dat(0x906, 5, join(link, key)), F)), "started: no joins"
        text = log.getvalue()
        for want in ("refused: build PRR b69-stable has no omp-session (sessions need Android b70 or later)",
                     "member 900005 is not on the private room's list", "practice run starts in 20 s",
                     "practice run starts with 1 phone(s)", "opened as the next practice run",
                     "closed: the practice window ended: no new run starts", "session phase practice -> qualy",
                     "opened for the session's race", "refused: room full (no overflow)",
                     f"grid 1001, {M(4)}", "session: practice",
                     f"taken out: car 337 is not member {M(6)}'s session car 336"):
            assert want in text, (want, text)
    assert srv.session_car("s-7", M(1)) == 336 and srv.session_car("s-7", M(2)) is None     # v0.65
    # --omp-session-build 0: no build has it, every run join gets 47 (the race room still seats members)
    srv0 = mp.Server("game", session_build=0)
    assert "no build has omp-session" in srv0.session_build_why(A)
    assert text.count("refused: build PRR b69-stable has no omp-session") == 2, "practice and qualy, not the race"
    # labels unknown to MP (no gate, no admit file): not checked
    assert mp.Server("game", session_build=70).session_build_why(A) is None
    print("ok: race sessions: runs after fill with one phone, next run, window end, rows with session and phase, "
          "57 rows, phase in the live file, race room members only, no overflow, grid order, build 47 in runs only, "
          "any build in the race room (v0.63), the session car (v0.65, #1524)")


def check_race_now():
    """v0.44 (#1109 D3): Race Now joins public "race_now" custom rooms."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 1, -1, ev)
    join = lambda rid, key: struct.pack("<BII", mp.MSG_JOIN_RESTRICTED, rid, key)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])

    def payloads(out):
        return [d[10:] for d in out if d[:1] == bytes([3])]

    T = 1796000000
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    phones = [("10.13.0.%d" % k, k) for k in range(1, 13)]
    with tempfile.TemporaryDirectory() as d:
        apath, lpath, cpath, lgpath = (os.path.join(d, f) for f in ("rooms.json", "live.json", "cars.json",
                                                                    "leagues.json"))
        json.dump({"rooms": [
            {"id": "rn", "name": "Race Now night", "open": iso(T), "start": iso(T + 600), "track": 26,
             "laps": 3, "league": 1, "size": 3, "race_now": True},
            {"id": "plain", "name": "Link only", "open": iso(T), "start": iso(T + 600), "track": 24,
             "laps": 2, "league": 2}]}, open(apath, "w"))
        json.dump({"rn": [100, 101], "plain": [200]}, open(cpath, "w"))
        json.dump({"1004": {"served": 2}}, open(lgpath, "w"))               # 1004 races in league 2
        seq = {}

        def send(k, pay):
            seq[k] = seq.get(k, 0) + 1
            return srv.answer(dat(0x900 + k, seq[k], pay), phones[k - 1])

        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            srv = mp.Server("game", start_delay=0, min_players=2, max_players=8, fill_s=30,
                            game_host="1.2.3.4", game_port=62001,
                            custom_rooms=mp.CustomRoomsFile(apath, lambda t: print(t)), custom_live=lpath,
                            custom_cars=mp.CustomCars(cpath), leagues=mp.Leagues(lgpath))
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0x900 + k), addr)
                send(k, mid(M(k)))
            A, B, C, D, E, F, G, H, I, J, K, L = phones
            # before open: a normal public room
            send(12, car(100))
            send(12, jn(5000))
            assert srv.conns[L].room is not None and srv.conns[L].room.custom is None
            srv.forget(L)
            srv.tick(unix=T)
            st = srv.custom["rn"]
            # inside the window: event ids 5000 and 5001 and a link join share one room
            send(1, car(100))
            send(1, jn(5000))
            send(2, car(101))
            send(2, jn(5001))
            send(3, join(st["link"], st["key"]))
            send(3, car(100))
            room0 = st["rooms"][0]
            assert room0.players == [A, B, C] and srv.conns[A].room is room0 and not room0.lobby, room0.players
            assert srv.rooms == {}, "no public room for pooled joins"
            # another league: a public room (the league-2 entry has no race_now)
            send(4, car(200))
            send(4, jn(5000))
            rd = srv.conns[D].room
            assert rd is not None and rd.custom is None and rd.league == 2, rd
            # a selector join: a public room of its own
            send(9, car(100))
            send(9, jn(-107576))
            assert srv.conns[I].room is not None and srv.conns[I].room.custom is None
            # a wrong car at the 36: 47; a wrong car after the 36: 47
            send(5, car(300))
            assert unavailable in payloads(send(5, jn(5000))) and srv.conns[E].room is None
            send(6, jn(5001))
            assert srv.conns[F].room is not None and srv.conns[F].room.custom == "rn"
            assert srv.conns[F].room is not room0, "room0 is full: overflow"
            room1 = srv.conns[F].room
            assert room1.custom_index == 1 and room1.pass_key == st["key"]
            assert unavailable in payloads(send(6, car(300))) and srv.conns[F].room is None
            # overflow: a full room sends Race Now to the overflow room
            send(7, car(101))
            send(7, jn(5001))
            assert srv.conns[G].room is room1 and room1.players == [G]
            # status: pooled phones count as custom
            stt = srv.status()
            assert stt["custom"] == {"rooms": 2, "players": 4}, stt["custom"]
            assert all(r["league"] == 2 or r["private"] for r in stt["room_list"]), stt["room_list"]
            assert stt["in_rooms"] == 1, stt                  # D only (a selector room is never counted)
            # 59 for a pooled phone counts its room
            out = send(1, struct.pack("<BBi", mp.MSG_PLAYER_COUNT, 1, 5000))
            assert mp.player_count(1, 5000, 3) in payloads(out), payloads(out)
            srv.pending.clear()
            # start: room0 gets one roster (mixed event ids), room1 (1 phone) closes
            out = srv.tick(unix=T + 600)
            assert room0.lobby and {a for a, x in out if x[10:11] == bytes([mp.MSG_LOBBY_SETTINGS])} == {A, B, C}
            assert room1.custom_state == "closed" and srv.conns[G].room is None
            # after start: a normal public room again
            send(8, car(100))
            send(8, jn(5002))
            assert srv.conns[H].room is not None and srv.conns[H].room.custom is None
            live = json.load(open(lpath))
            r0 = next(r for r in live["rooms"] if r["entry"] == "rn" and r["index"] == 0)
            assert r0["state"] == "started" and r0["members"] == [1001, 900002, 900003], r0
        text = log.getvalue()
        for want in ("takes Race Now joins", "member 1001 joined by Race Now (event 5000) (1/3)",
                     "member 900002 joined by Race Now (event 5001) (2/3)",
                     "Race Now join from 10.13.0.5:5 (member 900005) refused: car 300 is not in the custom room's "
                     "league 1 cars", "opened as overflow", "started with 3 phone(s)"):
            assert want in text, (want, text)
        assert text.count("takes Race Now joins") == 1, "the link-only entry takes none"
    print("ok: Race Now joins race_now custom rooms: league, window, cars, overflow, mixed events (v0.44, #1109 D3)")



def check_v055():
    """v0.55 (pc-threat-model.md 4): defaults, datagram log, control rate, range admit cap."""
    import rr3_build_policy as policy
    assert (mp.MAX_CONNS, mp.MAX_PER_IP, mp.DATAGRAM_LOG[0], mp.CONTROL_RATE, mp.RANGE_ADMIT_MAX) == \
        (256, 4, "summary", 20, 8)
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay, fl=0x07: struct.pack("<BIBI", 3, i, fl, seq) + pay

    # quiet_kind: what summary mode counts instead of printing
    assert mp.quiet_kind(struct.pack("<BII", mp.DATA_ACK, 1, 2)) == "DataAck"
    assert mp.quiet_kind(struct.pack("<BII", mp.PING, 1, 2)) == "Ping"
    assert mp.quiet_kind(b"\x07") == "ClockSync"
    assert mp.quiet_kind(dat(1, 0, b"\x0c" + bytes(31), 0x03)) == "msg 12"
    assert mp.quiet_kind(dat(1, 0, bytes([mp.MSG_FORWARD]) + bytes(8))) == "msg 55"
    assert mp.quiet_kind(dat(1, 0, b"")) == "Data (keep-alive)"
    for loud in (init(1), dat(1, 0, NAME), dat(1, 0, JOIN), dat(1, 0, struct.pack("<BIII", 14, 0, 9, 9)), b""):
        assert mp.quiet_kind(loud) is None, loud

    # serve(): summary prints the Init and the 36, counts the pings and keep-alives; all prints everything
    def served(mode, packets):
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        server = mp.Server("game", False, "198.51.100.8", 60001)
        out = io.StringIO()

        def go():
            with contextlib.redirect_stdout(out):
                mp.serve([(srv, server)], None, limit=len(packets), linger=0.3, datagram_log=mp_mode)
        mp_mode = mode
        t = threading.Thread(target=go)
        t.start()
        cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        for p in packets:
            cli.sendto(p, ("127.0.0.1", port))
            time.sleep(0.05)
        t.join(5)
        srv.close()
        return out.getvalue()
    pk = [init(ID), struct.pack("<BII", mp.PING, 1, 2), dat(ID, 0, b""), struct.pack("<BII", mp.PING, 3, 4),
          dat(ID, 1, JOIN)]
    log = served("summary", pk)
    assert " Init " in log and "msg 36" in log and "bytes Ping " not in log and "bytes PingAck" not in log, log
    assert re.search(r"datagrams :\d+ not printed \(--datagram-log summary\): 3 in, 4 out "
                     r"\(<- Data \(keep-alive\) 1, <- Ping 2, -> DataAck 2, -> PingAck 2\)", log), log
    log = served("all", pk)
    assert "bytes Ping " in log and "bytes PingAck" in log and "not printed" not in log, log

    # control messages: log counts, enforce ignores (still acked); other types are not counted
    for mode in ("log", "enforce"):
        g = mp.Server("game", control_rate=3, control_mode=mode)
        g.answer(init(0x70), ("10.9.0.1", 1))
        with contextlib.redirect_stdout(io.StringIO()):
            got = [g.answer(dat(0x70, k, COUNT), ("10.9.0.1", 1)) for k in range(5)]
        assert all(r[0] == struct.pack("<BII", mp.DATA_ACK, 0x70, k) for k, r in enumerate(got)), "always acked"
        answered = [len(r) > 1 for r in got]
        assert answered == ([True] * 5 if mode == "log" else [True] * 3 + [False] * 2), (mode, answered)
        c = g.conns[("10.9.0.1", 1)]
        assert not any(g.control_over(c, 12) for _ in range(50)), "a race message is not a control message"
        line = g.control_line(now=time.monotonic() + 61)
        assert f"control messages past 3 per 10 s ({mode}" in line and "2 from 1 connection(s) (msg 59: 2)" in line, line
        assert "10.9.0.1" not in line
        assert g.control_line(now=time.monotonic() + 200) is None, "nothing new"
        assert not g.control_over(c, 59, now=time.monotonic() + 30), "a new window"
    m = mp.Server("master", game_host="198.51.100.8", control_rate=1, control_mode="enforce")
    m.answer(init(0x71), ("10.9.0.2", 1))
    servers = mp.game_servers("198.51.100.8", 62001)
    with contextlib.redirect_stdout(io.StringIO()):
        first = m.answer(dat(0x71, 0, HELLO), ("10.9.0.2", 1))
        second = m.answer(dat(0x71, 1, HELLO), ("10.9.0.2", 1))
    assert any(servers in r for r in first) and not any(servers in r for r in second), "master: hello limited"
    off = mp.Server("game", control_rate=1, control_mode="off")
    assert not any(off.control_over(mp.Conn(1), 59) for _ in range(9))

    # range admit: distinct IPs one range lets in
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "rr3-admit.json")
        now = [1_800_000_000.0]
        reader = mp.RangeAdmitFile(path, clock=lambda: now[0], log=lambda m: None)
        policy.AdmitFile(path, clock=lambda: now[0], write_s=0).add("ip:10.2.0.1", "PRR b52-alpha")
        for mode in ("log", "enforce"):
            g = mp.Server("game", admit=reader, range_admit_max=2, range_admit_mode=mode)
            with contextlib.redirect_stdout(io.StringIO()) as log:
                got = [g.admitted((f"10.2.0.{n}", 1), "game port") for n in (10, 11, 10, 12, 13)]
            want = ["PRR b52-alpha"] * 5 if mode == "log" else ["PRR b52-alpha"] * 3 + [None, None]
            assert got == want, (mode, got)
            lines = [x for x in log.getvalue().splitlines() if "a range admit reached" in x]
            assert len(lines) == 1, lines                                  # once per range
            assert ("cap 2, log only" if mode == "log" else "cap 2, extra IPs refused") in lines[0], lines
            assert "10.2.0" not in lines[0], "no IP or range in the cap line"
            assert g.admitted(("10.2.0.1", 1), "game port") == "PRR b52-alpha", "the admitted IP itself"
        g = mp.Server("game", admit=reader, range_admit_max=0)
        with contextlib.redirect_stdout(io.StringIO()):
            assert all(g.admitted((f"10.2.0.{n}", 1), "game port") for n in range(20, 40)), "0 = no cap"
    print("ok: v0.55 limits: 256 connections, datagram log summary, control rate, range admit cap, laps after rate")


def check_public_league_cars():
    """v0.51 (#1271): public OMP rooms refuse a car of another league."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    dat = lambda i, seq, pay: struct.pack("<BIBI", 3, i, 0x07, seq) + pay
    mid = lambda m: struct.pack("<BI", mp.MSG_MEMBER_ID, m)
    jn = lambda ev: struct.pack("<BBhi", mp.MSG_JOIN_PUBLIC, 3, -1, ev)
    car = lambda c: struct.pack("<Bhh", mp.MSG_CAR, c, 0)
    unavailable = bytes([mp.MSG_ROOM_UNAVAILABLE])

    def payloads(out):
        return [d[10:] for d in out if d[:1] == bytes([3])]

    NASCAR, GTE, F1, JESKO, ODD = 556, 349, 579, 400, 999
    phones = [("10.14.0.%d" % k, k) for k in range(1, 10)]
    with tempfile.TemporaryDirectory() as d:
        cpath, lgpath = os.path.join(d, "league-cars.json"), os.path.join(d, "leagues.json")
        json.dump({"1": [NASCAR, 557], "2": [GTE], "3": [F1]}, open(cpath, "w"))
        json.dump({str(M(k)): {"served": 1} for k in range(1, 10)} | {"1004": {"served": 3}},
                  open(lgpath, "w"))
        lc = mp.LeagueCars(cpath)
        assert lc.cars(1) == {NASCAR, 557} and lc.cars(2) == {GTE} and lc.leagues_of(F1) == [3]
        assert lc.cars(4) is None and lc.leagues_of(ODD) == []
        assert mp.LeagueCars(os.path.join(d, "missing.json")).cars(1) is None
        seq = {}

        def send(k, pay):
            seq[k] = seq.get(k, 0) + 1
            return srv.answer(dat(0xa00 + k, seq[k], pay), phones[k - 1])

        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            srv = mp.Server("game", min_players=3, max_players=3, fill_s=30,
                            leagues=mp.Leagues(lgpath), league_cars=lc)
            for k, addr in enumerate(phones, 1):
                srv.answer(init(0xa00 + k), addr)
                send(k, mid(M(k)))
            A, B, C, D, E, F, G, H, I = phones
            # a C car in a C room: seated
            send(1, car(NASCAR))
            send(1, jn(5000))
            room = srv.conns[A].room
            assert room is not None and room.league == 1 and room.players == [A]
            # an F1 in a C room (Ditt, 2026-11-29): 47, no room
            send(2, car(F1))
            assert unavailable in payloads(send(2, jn(5000))) and srv.conns[B].room is None
            assert room.players == [A]
            # a car in no league's list: 47
            send(3, car(JESKO))
            assert unavailable in payloads(send(3, jn(5000))) and srv.conns[C].room is None
            # league 3 (A) with an A car: its own room; with a B car (Racer dd44): 47
            send(4, car(F1))
            send(4, jn(5000))
            assert srv.conns[D].room is not None and srv.conns[D].room.league == 3
            # no car yet: seated, then a wrong 4 after the 36 takes it out
            send(5, jn(5000))
            assert srv.conns[E].room is room and room.players == [A, E]
            assert unavailable in payloads(send(5, car(F1))) and srv.conns[E].room is None
            assert room.players == [A]
            # a right 4 after the 36: stays
            send(6, jn(5000))
            send(6, car(557))
            assert srv.conns[F].room is room and room.players == [A, F]
            # a rematch 36 with a wrong car loses its old seat
            send(6, car(GTE))
            assert srv.conns[F].room is None and room.players == [A], "a wrong 4 takes it out first"
            send(7, car(NASCAR))
            send(7, jn(5000))
            assert srv.conns[G].room is room
            srv.conns[G].car = GTE              # as if the 4 was lost: the next 36 is checked
            assert unavailable in payloads(send(7, jn(5000))) and srv.conns[G].room is None
            assert room.players == [A]
            # a selector join (negative event) is not checked
            send(8, car(F1))
            send(8, jn(-107576))
            assert srv.conns[H].room is not None and srv.conns[H].room.league == mp.SELECTOR_LEAGUE
            # a car change in a locked room is not checked (the roster is out)
            send(9, car(NASCAR))
            send(9, jn(5000))
            send(2, car(NASCAR))
            send(2, jn(5000))
            assert room.lobby and room.players == [A, I, B], room.players
            assert unavailable not in payloads(send(9, car(F1)))
            assert srv.conns[I].room is room
            # a league without a list: any car
            json.dump({"2": [GTE], "3": [F1]}, open(cpath, "w"))
            os.utime(cpath, (time.time() + 5, time.time() + 5))
            send(3, jn(5001))
            assert srv.conns[C].room is not None and srv.conns[C].room.league == 1
        text = log.getvalue()
        for want in ("(member 900002, event 5000) refused: car 579 is not in league 1's cars (a league 3 car)",
                     "(member 900003, event 5000) refused: car 400 is not in league 1's cars (in no league's cars)",
                     "OMP public room (league 1, event 5000): member 900005 taken out: car 579 is not in league 1's "
                     "cars (a league 3 car)",
                     "member 1006 taken out: car 349 is not in league 1's cars (a league 2 car)"):
            assert want in text, (want, text)
        # no file reader (--league-cars off): any car
        srv = mp.Server("game", min_players=3, leagues=mp.Leagues(lgpath))
        srv.answer(init(0xb01), A)
        srv.answer(dat(0xb01, 0, mid(1001)), A)
        srv.answer(dat(0xb01, 1, car(F1)), A)
        srv.answer(dat(0xb01, 2, jn(5000)), A)
        assert srv.conns[A].room is not None
    print("ok: public OMP rooms refuse a car of another league (v0.51, #1271)")



def check_roster_bytes():
    """v0.56 (#1112 option B): the roster record (msg 6 / 8) stays within
    ROSTER_MAX (502) in every room type, 22 phones with 24-character names."""
    init = lambda i: struct.pack("<BII", 0, 2, i)
    ev = lambda track, laps: -1000 - 4096 * track - 16 * laps
    long_name = lambda k: f"Player{k:02d}".ljust(24, "x")
    # the count matches lobby_record, with and without bit 11 (1 player: 2 slots)
    for names in (["Guest"], ["A", "B" * 24], [long_name(k) for k in range(9)], ["Guest"] * 18):
        players = [(n, 336, 5000 + i) for i, n in enumerate(names)]
        assert len(mp.lobby_record(6, players, 0)) == mp.roster_bytes(names), names
        assert len(mp.lobby_record(8, players, 0, [1] * len(names))) == mp.roster_bytes(names, True), names
    most = lambda n, cls: max(k for k in range(1, 44) if mp.roster_bytes(["x" * n] * k, cls) <= mp.ROSTER_MAX)
    assert [most(n, False) for n in (5, 8, 9, 24)] == [18, 16, 15, 10], "the spec's room sizes"
    assert [most(n, True) for n in (5, 8, 9, 24)] == [15, 14, 14, 9]
    assert mp.roster_bytes(["x" * 24] * 10) == 471

    class Cls:                                      # every car class 1; leagues 1 and 2 paired
        def of(self, cars):
            return [1] * len(cars), ["A"]

        def pairs(self, now=None):
            return [(1, 2)]

    def phones(srv, n, base, name=long_name):
        out = []
        for k in range(n):
            addr = (f"10.{base}.{k // 4}.{k % 4 + 1}", 7000 + k)
            srv.answer(init(base * 1000 + k), addr)
            c = srv.conns[addr]
            c.member, c.name, c.car = 30000 + base * 100 + k, name(k), 336
            out.append(addr)
        return out

    def records(srv, out=()):
        """Every msg 6 / 8 record sent so far (pending and out), by length."""
        ds = list(out) + [d for _a, d in srv.pending]
        return [len(d) - 10 for d in ds if d[:1] == bytes([3]) and d[10] in (mp.MSG_LOBBY_SETTINGS, mp.MSG_START_RACE)]

    def seated(srv, addrs):
        return all(srv.conns[a].room is not None and a in srv.conns[a].room.players for a in addrs)

    # public OMP and selector: lock at 10 without the joiner, the joiner gets a new room; bit 11: 9
    for event, classes, size in ((5000, None, 10), (ev(26, 3), None, 10), (5000, Cls(), 9), (ev(26, 3), Cls(), 10)):
        srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, classes=classes)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            addrs = phones(srv, 22, 31)
            out = []
            for a in addrs:
                out += srv.join(a, srv.conns[a], 3, event)
        rooms = [srv.conns[a].room for a in addrs]
        assert seated(srv, addrs), "every phone seated"
        assert [len(r.players) for r in dict.fromkeys(rooms)] == [size, size, 22 - 2 * size], (event, size)
        assert rooms[0].lobby and rooms[size].lobby and not rooms[-1].lobby
        got = records(srv, out)
        assert got and max(got) <= mp.ROSTER_MAX, (event, max(got))
        text = log.getvalue()
        assert "roster bytes" in text and f"locked at {size}: roster " in text, text
        assert f"roster {max(got)}/{mp.ROSTER_MAX} bytes" in text, text

    # merged-class rooms: 5 + 5 with bit 11 is 511 bytes: no merge; 4 + 4 merges
    for n, joined in ((5, False), (4, True)):
        srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, classes=Cls(), start_delay=60)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            a1, a2 = phones(srv, n, 32), phones(srv, n, 33)
            for evt, league, addrs in ((8003, 1, a1), (8002, 2, a2)):
                r = srv.rooms[(3, evt, league)] = mp.Room(3, evt, league)
                for a in addrs:
                    r.players.append(a)
                    srv.conns[a].room = r
            srv.lock(srv.rooms[(3, 8003, 1)])
        room = srv.conns[a1[0]].room
        assert (len(room.players) == 2 * n) == joined and (room.merged is not None) == joined, (n, room.players)
        got = records(srv)
        assert got and max(got) <= mp.ROSTER_MAX, max(got)
        assert joined or "over the roster bytes (511/502)" in log.getvalue(), log.getvalue()

    # custom rooms: with overflow every phone is seated; a club round (no overflow) refuses
    T = 1796000000
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    with tempfile.TemporaryDirectory() as d:
        apath = os.path.join(d, "rooms.json")
        json.dump({"rooms": [
            {"id": "big", "name": "Big", "open": iso(T), "track": 26, "laps": 3, "league": 1, "size": 22},
            {"id": "club", "name": "Club", "open": iso(T), "start": iso(T + 600), "track": 26, "laps": 3,
             "league": 1, "size": 22, "overflow": False}]}, open(apath, "w"))
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            srv = mp.Server("game", start_delay=0, custom_rooms=mp.CustomRoomsFile(apath, print),
                            custom_live=os.path.join(d, "live.json"))
            srv.tick(unix=T)
            big, club = srv.custom["big"], srv.custom["club"]
            addrs = phones(srv, 22, 34)
            out = []
            for a in addrs:
                out += srv.join_custom(a, srv.conns[a], big["link"], big["key"])
        rooms = list(dict.fromkeys(srv.conns[a].room for a in addrs))
        assert seated(srv, addrs) and [len(r.players) for r in rooms] == [10, 10, 2], [len(r.players) for r in rooms]
        assert [r.size for r in rooms] == [10, 10, 22] and [r.custom_state for r in rooms] == ["started"] * 2 + ["open"]
        got = records(srv, out)
        assert got and max(got) <= mp.ROSTER_MAX, max(got)
        text = log.getvalue()
        assert "over the roster bytes (517/502): size 22 -> 10" in text and "opened as overflow: the entry's rooms " \
            "are full (roster bytes)" in text and "started with 10 phone(s): roster sent, roster 471/502" in text, text
        srv.pending = []
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            addrs = phones(srv, 22, 35)
            outs = [srv.join_custom(a, srv.conns[a], club["link"], club["key"]) for a in addrs]
            sent = srv.tick(unix=T + 600)
        room = srv.conns[addrs[0]].room
        assert len(club["rooms"]) == 1 and room.players == addrs[:10] and room.custom_state == "started"
        assert all(srv.conns[a].room is None and bytes([mp.MSG_ROOM_UNAVAILABLE]) in [d[10:] for d in o]
                   for a, o in zip(addrs[10:], outs[10:]))
        got = records(srv, [d for _a, d in sent])
        assert got and max(got) <= mp.ROSTER_MAX, max(got)
        assert "refused: room full: roster bytes (no overflow)" in log.getvalue(), log.getvalue()

    # invite room for 22: the 11th phone gets 47, size 22 -> 10, the 10 start
    srv = mp.Server("game", start_delay=60)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        addrs = phones(srv, 22, 36)
        host = srv.conns[addrs[0]]
        srv.make_private(addrs[0], host, 3, 22)
        room = next(iter(srv.private.values()))
        outs = [srv.join_private(a, srv.conns[a], room.room_id, room.pass_key) for a in addrs]
    assert room.players == addrs[:10] and room.size == 10 and room.lobby and room.room_id not in srv.private
    assert all(bytes([mp.MSG_ROOM_UNAVAILABLE]) in [d[10:] for d in o] for o in outs[10:])
    got = records(srv, [d for o in outs for d in o])
    assert got and max(got) <= mp.ROSTER_MAX, max(got)
    text = log.getvalue()
    assert "refused: room full: roster bytes (517/502)" in text and "size 22 -> 10 (roster bytes)" in text, text

    # send-time guard: 18 "Guest" rooms lock at 497 bytes; then every name grows to 24 characters
    srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, start_delay=60)
    with contextlib.redirect_stdout(io.StringIO()):
        addrs = phones(srv, 19, 37, name=lambda k: None)
        for a in addrs:
            srv.join(a, srv.conns[a], 3, 5000)
    room = srv.conns[addrs[0]].room
    assert room.lobby and len(room.players) == 18 and records(srv) == [497] * 18, records(srv)
    for k, a in enumerate(room.players):
        srv.conns[a].name = long_name(k)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        sent = srv.roster(room, mp.MSG_START_RACE) + srv.roster(room, mp.MSG_START_RACE)
    got = [len(d) - 10 for _a, d in sent]
    assert max(got) <= mp.ROSTER_MAX and min(got) >= mp.ROSTER_MAX - 17, got
    rec = sent[0][1][10:]
    names, i = [], 11
    for _ in range(18):
        name, i = mp.read_string(rec, i + 1)
        names.append(name)
        i += 1 + 6 + 1 + 4 + 4 + 4
    assert all(1 <= len(n) <= 24 for n in names) and max(map(len, names)) - min(map(len, names)) <= 1, names
    assert log.getvalue().count("shortened") == 1 and "roster 839/502 bytes" in log.getvalue(), log.getvalue()
    print("ok: the roster record stays within 502 bytes in public, selector, merged, custom, club and invite "
          "rooms; the send-time guard shortens names (v0.56, #1112)")

def phone_join(datagrams, expected):
    """The phone's fmRUDP receiver (0x1468ce0), in Python: reliable Data
    packets kept by seq; from the expected seq over consecutive seqs, a
    piece without bit 1 waits for the next, the bit-1 piece ends the
    message (bit 0 not checked). Returns (messages, next expected seq)."""
    queue = {}
    for d in datagrams:
        _t, _cid, flags, seq = struct.unpack_from("<BIBI", d)
        if flags & mp.RELIABLE and seq >= expected:
            queue.setdefault(seq, (flags, d[10:]))
    out = []
    while True:
        seq, parts = expected, []
        while seq in queue and not queue[seq][0] & mp.PIECE_LAST:
            parts.append(queue[seq][1])
            seq += 1
        if seq not in queue:
            return out, expected                    # a gap: wait for more
        parts.append(queue[seq][1])
        out.append(b"".join(parts))
        expected = seq + 1


def check_split():
    """v0.57 (#1112 option E): MP splits big reliable messages into fmRUDP
    pieces, as the phone does (analysis/mp-player-limit.md 10)."""
    import random
    init = lambda i: struct.pack("<BII", 0, 2, i)
    long_name = lambda k: f"Player{k:02d}".ljust(24, "x")
    addr = ("10.57.0.1", 7000)

    # sizes, flags, seqs, unacked; one piece up to the split size; the join gives the payload back
    for size, cases in ((502, ((503, 2), (1004, 2), (1111, 3), (2161, 5), (502, 1), (40, 1))),
                        (64, ((65, 2), (200, 4), (1111, 18), (64, 1)))):
        srv = mp.Server("game", split_size=size)
        srv.answer(init(5701), addr)
        c = srv.conns[addr]
        for n, pieces in cases:
            payload = bytes([mp.MSG_START_RACE]) + bytes(random.randrange(256) for _ in range(n - 1))
            first = c.seq
            log = io.StringIO()
            with contextlib.redirect_stdout(log):
                ds = srv.data(addr, payload)
            assert len(ds) == pieces, (size, n, len(ds))
            heads = [struct.unpack_from("<BIBI", d) for d in ds]
            assert all(t == mp.DATA and cid == 5701 for t, cid, _f, _s in heads)
            assert [s for *_x, s in heads] == list(range(first, first + pieces)) and c.seq == first + pieces
            flags = [f for _t, _c, f, _s in heads]
            assert flags == ([0x07] if pieces == 1 else [0x05] + [0x04] * (pieces - 2) + [0x06]), flags
            assert all(len(d) - 10 <= size for d in ds) and b"".join(d[10:] for d in ds) == payload
            assert all(c.unacked[s][0] == d for (*_x, s), d in zip(heads, ds))
            text = log.getvalue()
            if pieces > 1:
                assert text.strip().endswith(f"OMP msg 8 to 10.57.0.1:7000: {n} bytes in {pieces} pieces "
                                             f"(seq {first}..{first + pieces - 1})"), text
            else:
                assert text == "", text
            for order in (ds, ds[::-1], random.sample(ds, len(ds))):
                assert phone_join(order, first) == ([payload], first + pieces)
            assert phone_join(ds[:-1], first) == ([], first), "the phone waits for the last piece"
        # an ack takes one piece out; the others are resent on their own
        ds = srv.data(addr, bytes(300 if size == 64 else 1200))
        seqs = [struct.unpack_from("<I", d, 6)[0] for d in ds]
        srv.answer(struct.pack("<BII", mp.DATA_ACK, 5701, seqs[1]), addr)
        assert seqs[1] not in c.unacked and all(s in c.unacked for s in seqs if s != seqs[1])

    # --split-size 0 (default): v0.56's one 0x07 packet, whatever the size; never "all split"
    srv = mp.Server("game")
    srv.answer(init(5702), addr)
    c = srv.conns[addr]
    for n in (5, 503, 2161):
        payload = bytes([mp.MSG_LOBBY_SETTINGS]) + bytes(n - 1)
        seq = c.seq
        assert srv.data(addr, payload) == [struct.pack("<BIBI", mp.DATA, 5702, 0x07, seq) + payload]
    assert not srv.split_room([addr])

    # --split-members: only those connections split
    srv = mp.Server("game", split_size=64, split_members={30001})
    a1, a2 = ("10.57.1.1", 7001), ("10.57.1.2", 7002)
    for k, a in enumerate((a1, a2)):
        srv.answer(init(5710 + k), a)
        srv.conns[a].member = 30001 + k
    with contextlib.redirect_stdout(io.StringIO()):
        assert len(srv.data(a1, bytes(200))) == 4 and len(srv.data(a2, bytes(200))) == 1
    assert srv.split_room([a1]) and not srv.split_room([a1, a2])

    # an incoming piece is logged once per connection (not joined); 0x07 and 0x03 are not
    srv = mp.Server("game")
    srv.answer(init(5720), addr)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        for flags, seq in ((0x07, 0), (0x03, 0), (0x05, 1), (0x06, 2), (0x05, 3)):
            srv.answer(struct.pack("<BIBI", mp.DATA, 5720, flags, seq) + bytes([mp.MSG_PLAYER_COUNT]), addr)
    assert log.getvalue().count("piece of a split message") == 1 and "flags 0x05 (seq 1" in log.getvalue(), \
        log.getvalue()

    class Cls:                                      # every car class 1; leagues 1 and 2 paired
        def of(self, cars):
            return [1] * len(cars), ["A"]

        def pairs(self, now=None):
            return [(1, 2)]

    def phones(srv, n, base, member=lambda k: None):
        out = []
        for k in range(n):
            a = (f"10.{base}.{k // 4}.{k % 4 + 1}", 7000 + k)
            srv.answer(init(base * 1000 + k), a)
            c = srv.conns[a]
            c.member, c.name, c.car = 30000 + base * 100 + k, long_name(k), 336
            out.append(a)
        return out

    def rosters(srv, out, addrs):
        """Every phone's msg 6 / 8 records, joined as the phone does."""
        sent = {a: [] for a in addrs}
        for a, d in out + srv.pending:
            sent.setdefault(a, []).append(d)
        recs = []
        for a in addrs:
            msgs, _ = phone_join(sent[a], 0)
            recs += [m for m in msgs if m[0] in (mp.MSG_LOBBY_SETTINGS, mp.MSG_START_RACE)]
        return recs

    def names_of(rec):
        flags, _me, n, _slots = struct.unpack_from("<IIbb", rec, 1)
        names, i = [], 11
        for _ in range(n):
            name, i = mp.read_string(rec, i + 1)
            names.append(name)
            i += 1 + 6 + 1 + 4 + 4 + 4 + (4 if flags & mp.LOBBY_CLASS else 0)
        return flags, names

    # all split (--split-size 502, every phone): 22 phones with 24-character names and bit 11, one room
    srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, start_delay=0, classes=Cls(), split_size=502)
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        addrs = phones(srv, 22, 41)
        out = []
        for a in addrs:
            out += [(a, d) for d in srv.join(a, srv.conns[a], 3, 5000)]
        out += srv.tick()
    room = srv.conns[addrs[0]].room
    assert room.lobby and room.players == addrs, len(room.players)
    recs = rosters(srv, out, addrs)
    assert recs and all(len(r) == 1111 for r in recs), sorted({len(r) for r in recs})
    flags, names = names_of(recs[0])
    assert flags & mp.LOBBY_CLASS and names == [long_name(k) for k in range(22)], names
    text = log.getvalue()
    assert "roster bytes" not in text and "shortened" not in text, text
    assert "OMP msg 6 to 10.41.0.1:7000: 1111 bytes in 3 pieces" in text, text

    # all split via --split-members (every phone named): the same; the first phone not named: v0.56's
    # budget (10); the last one not named: the 21 split phones lock without it (it would make the room mixed)
    for left_out, size in ((None, 22), (0, 10), (21, 21)):
        members = {30000 + 42 * 100 + k for k in range(22) if k != left_out}
        srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, split_size=502, split_members=members)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            addrs = phones(srv, 22, 42)
            for a in addrs:
                srv.join(a, srv.conns[a], 3, 5000)
        rooms = list(dict.fromkeys(srv.conns[a].room for a in addrs))
        assert len(rooms[0].players) == size and rooms[0].lobby, (left_out, [len(r.players) for r in rooms])
        assert ("roster bytes" in log.getvalue()) == (left_out is not None), log.getvalue()

    # merged-class rooms, all split: 5 + 5 with bit 11 (511 bytes) merge; one phone not split: no merge (v0.56)
    for left_out, joined in ((None, True), (9, False)):
        members = {30000 + (43 + k // 5) * 100 + k % 5 for k in range(10) if k != left_out}
        srv = mp.Server("game", min_players=2, max_players=22, fill_s=30, classes=Cls(), start_delay=60,
                        split_size=502, split_members=members)
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            a1, a2 = phones(srv, 5, 43), phones(srv, 5, 44)
            for evt, league, group in ((8003, 1, a1), (8002, 2, a2)):
                r = srv.rooms[(3, evt, league)] = mp.Room(3, evt, league)
                for a in group:
                    r.players.append(a)
                    srv.conns[a].room = r
            srv.lock(srv.rooms[(3, 8003, 1)])
        room = srv.conns[a1[0]].room
        assert (len(room.players) == 10) == joined and (room.merged is not None) == joined, (left_out, room.players)
        assert joined or "over the roster bytes (511/502)" in log.getvalue(), log.getvalue()

    # flag checks at start
    for argv in (["--split-size", "503"], ["--split-size", "63"], ["--split-members", "1,2"],
                 ["--split-size", "64", "--split-members", "x"]):
        old = sys.argv
        sys.argv = ["rr3_mp_server.py"] + argv
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                mp.main()
            raise AssertionError(argv)
        except SystemExit as e:
            assert e.code == 2, (argv, e.code)
        finally:
            sys.argv = old
    print("ok: --split-size sends big reliable messages as fmRUDP pieces the phone joins; --split-members; "
          "an all-split room has no roster byte budget (v0.57, #1112)")


if __name__ == "__main__":
    main()
