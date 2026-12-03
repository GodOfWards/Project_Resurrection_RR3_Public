# Friends: how the phone gets its friends' results (research, 2026-10-24)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #163 (friends without Facebook), open question 1. Develified lib
(develified, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis
with `llvm-objdump`, checked against Tom's request logs of 2026-10-22 and
2026-10-23/24 (`rr3_cc_server.py` v5.4 and v5.6, two phones; the logs are
not in the repo). Nothing tested in game.

Short answer: **the phone's friends list is filled by the reply to subsync
10419/3654**, a per-event "friends' results" request. Each event in the
reply gets an entry in `RacerManager`'s friends map, its rows become the
friends' results on that event, and the phone saves them as
`res_<event>.pld`. That entry is what "someone beat your time" mail
(10459) needs (`leaderboard-ghosts.md` §7.1). Our server doesn't answer
10419 yet, so the map stays empty and every mail is dropped. The request
is sent without any social log-in (Tom's phones are not logged in).

## 1. The `RacerManager` sync family

`RacerManager` is the object at game + 0x12d50 (`leaderboard-ghosts.md`
§7.1). All the sync types its code sends (`mov w2, #type; mov w3, #type2`
in 0x1340000..0x1362000):

| Type / type2 | Sent at | Reply callback | What it is |
|---|---|---|---|
| **10419 / 3654** | 0x1356bf8 (fn 0x1356af4) | **0x1352f3c** (GOT 0x1f792e8) | **friends' results per event** (this note) |
| 10446 / 2910 | 0x135a7f0 | not traced | seen in Tom's logs (with 10419 and 10545) |
| 10458 / 715 | 0x1357cb0 (fn 0x1357b7c) | not traced | four u32 fields; in the friends refresh, just before the forced mail request |
| 10459 / 1603 | 0x1357198 | 0x1357200 (GOT 0x1f792f0) | mail (`leaderboard-ghosts.md` §7.1) |
| 10472 / 6146 | 0x1354490 (fn 0x13543ac, called from 0x13517e4, 0x1355758) | 0x1354694 (GOT 0x1f792d8) | **friend details** (names, stats, owned cars) for the friends screens and "N friends own this car"; never seen in the logs: not sent without social ids. Traced in `social-login.md` §9 (2026-11-06) |

The friends refresh at 0x14c0538..0x14c058c (with game + 0x12d50 as
`RacerManager`) calls, in order: 0x134f300, 0x134e3a4(1, 0), 0x1357b7c
(10458), 0x13570d0 (mail, force = 1), 0x1354338 (the queued 10419 replies,
§3).

## 2. Request 10419/3654 (writer 0x1356af4)

Sent only when the list of events at `RacerManager+0x138` is not empty;
the list is cleared after sending (0x1356c38).

| Field | Notes |
|---|---|
| u32 N | events in the list |
| N × (u32 event id, u32 0) | |
| 4 × (u32 n + n strings) | written by 0x1352868: four lists of ids, element size 0x48 (divide by 0x8e39). Probably the player's friends on each social network (inferred). Empty without a social log-in |
| u32 1 | |

Tom's phones, 2026-10-22 (4 requests, both phones, no social log-in):

    01000000 d2460000 00000000 00000000 00000000 00000000 00000000 01000000
    N=1      18130    0        4 empty lists                       1

18130 is the Debug Race Selector event (issue #153). The 2026-10-23/24
logs (Brands Hatch 3639, Dubai Oval 3702, Red Bull Ring 65351 raced and
mailed) hold **no 10419 at all**.

Who adds events to the list: 0x1351890(`RacerManager`, event, callback,
force, ...). It answers from the cache when it can: an entry already in the
friends map, or one loaded from `res_<event>.pld` (0x1356c68). Otherwise,
or with force, it appends the event to `+0x138`. Callers:

- 0xdc5ed4 and 0xdc5f14, in vfunc 64 of **`FrontEnd2::EventScroller`**
  (0xdc5b80, vtable 0x1e6cfd0): the scrolling list of event cards asks for
  its events. Several flags are tested before the calls (bit 0 of w26,
  null checks of four objects); not traced. No call to the social check
  0xcd8578 on this path.
- 0x135a724, in 0x135a684 (`RacerManager`, event `[RM+0x1a0]`, force = 1),
  followed at once by the send (0x135a754). 0x135a684 is called from ten
  places in `RacerManager` (0x134f8c0 ... 0x1359568); probably after a race
  (not traced).

The send: 0x135a754 (right after the force request above) and 0xa152c0, a
tail call at the end of 0xa15058 (callers 0xa14c94, 0xa14cfc, 0xa15840,
0xa15bf4; not traced).

### 2.1 When the phone sends 10419 without social friends (2026-10-24)

0x1351890 first checks the three id lists at `RacerManager+0x8`, `+0x20`
and `+0x38` (the same lists 0x1352868 writes into the request). **When all
three are empty** (no social friends, as on our phones) it goes to
0x1351c28, which lets the event through only if:

- **0xfaaa18()** is true: `[Character+0x1550]` >= 1 and the byte
  `[Character+0x155d]` == 0 (`Character` = global at GOT 0x1f6d5d8;
  meaning of both fields not traced); or
- the call is **forced** (w3 bit 0).

Otherwise it returns without queueing the event (it also tidies the mail
list at `RM+0x170` for that event, 0x13586f4).

The forced path is 0x135a684 (after a race, event `[RM+0x1a0]`). It sends
only when **three `RacerManager` flags are all set: `+0x4101`, `+0x4102`
and `+0x4103`**, and `[RM+0x1ad]` is 0; with `+0x1ad` set it calls
0x13595c4 instead. The flags:

- are cleared by 0x134f128 (`+0x4101`), 0x134eed4 and 0x134f08c
  (`+0x4102`), 0x134f1c4 (`+0x4103`);
- are set by 0x13507d8 (`+0x4101`), 0x1350770 (`+0x4102`) and 0x1350840
  (`+0x4103`). Each takes a list, copies it into `RM+0x20`, `+0x8` or
  `+0x38` (one id list each), sets its flag and tail-calls 0x135a684. So
  each one is "the friends list of social network k has arrived" (three
  networks; inferred). **Nothing in the native code references the three
  setters** (no call, branch, adrp/add, adr, relocation or symbol).
  **Update 2026-10-28** (`analysis/social-login.md` §5.1): they are dead
  copies. The live handlers are 0x134f790 (Game Center, `+0x4102`),
  0x134f9e4 (Facebook, `+0x4101`) and 0x134fc38 (Google Play,
  `+0x4103`), reached through GOT 0x1f792b8 / 0x1f792c0 / 0x1f792c8 from
  the friends refresh 0x134f300, which also sets a network's flag at once
  when it is not logged in;
- are read elsewhere only by the event map screen (0xdb6e48 in 0xdb6b1c):
  with all three set, once per screen (`+0x489`), it calls 0x1350ca4 with
  `RacerManager` (not traced).

Fits the logs: on 2026-10-22 the flags were set (a forced 10419 for 18130
after a Race Selector race); on 2026-10-23/24 they apparently weren't, so
no 10419. Why they are set on some starts and not others is not known.
**The server cannot make the phone send 10419**; it can only answer the
ones that come.

## 3. Reply (callback 0x1352f3c, reader 0x1353138)

The callback:

- **Empty reply** (nothing to read): failure. The screens waiting on an
  event (list at `RM+0x120`, 0x50 bytes each) are told with -1.
- Otherwise, if the game state `[[GOT 0x1f6d5d8]+0x1c0]` is 3 (probably
  "in the menus", inferred), the reply is read now by 0x1353138; in any
  other state it is queued at `RM+0x108` (0x18-byte streams) and read at
  the next friends refresh (0x1354338).

Layout, read by 0x1353138 (`u32` = 4 bytes little-endian, as every
Cloudcell reply):

| Field | Notes |
|---|---|
| u32 N | events |
| per event: u32 event id | **0x1351d90(event, create = 1)** at 0x1353200: the only place that creates friends-map entries (the four other callers, 0xa0f1dc, 0x101cc60, 0x1043e8c, 0x1045120, pass create = 0) |
| u32 M | rows for this event. The entry's old rows are marked stale (`+0x9c` = 1) first |
| M × row | read by 0x1353a44, **the same layout as the mail row** (`leaderboard-ghosts.md` §7.1): str s1 (name), u32 member id (`+0x18`), str s2, str s3, u32 n + n bytes (skipped), str s4, u32 ×3 (`+0x74`, `+0x78`, `+0x70`), u32 (`+0x7c`, 101 and above stored as 0), u32 ×3 (`+0x80`, `+0x84`, `+0x88`), f32 ×4 (`+0x8c`..`+0x98`), u32 bool (`+0x6d`, must be 0 or 1) |

Per row: a row with the same member id is updated (0x134c274), else a new
0xa0-byte row is appended. After the rows: stale rows are removed
(0x1353f60), the rows sorted (0x134c308), the entry's `+0x8` set from
`[RM+0x4110]` (probably a time; not traced), **0x135410c(event) writes
`res_<event>.pld`** (the `res_%d.pld` format string is used at 0x13541a8),
and the screens waiting on that event are told.

An event with **M = 0** still gets its entry and its file: entries are
created before the rows are read.

Which row field holds the lap time, the car and the rank is not traced
here; the 10516 rows (`leaderboard-ghosts.md` §7.3) use rank `+0x84`, lap
ms `+0x88`. The ordering at 0x134c308 would show which one counts.

## 4. What this means for #163

- **Mail:** answering 10419 with each event asked, and the server's own
  friends of that player as rows (or none), should give those events an
  entry and a `res_<event>.pld`, so later mail for them is kept.
  **`rr3_cc_server.py` v5.7 does this with no rows** (2026-10-24; check
  `tools/tests/rr3_cc_friends_test.py`). Not tested in game.
- **Friends list:** the server, not the phone, can decide who the friends
  are: the request's four id lists can be ignored, and the rows can be the
  players our server has made friends (#163 "Decided" 4).
- **Gap:** 10419 is sent only for events put on the list, and without
  social friends only on the forced after-race path (three flags, §2.1) or
  when 0xfaaa18 is true. The 2026-10-23/24 races sent none. A lib patch
  could queue the event unconditionally (e.g. treat the empty-lists case
  as forced at 0x1351c28); not designed.
- **Mail without 10419 (2026-10-24):** `rr3_friends_mail.py` makes the
  mail reader create the missing entry itself (0x1351d90 with create = 1
  at 0x135738c), so mail no longer waits on 10419 at all
  (`docs/details/friends-mail-details.md`). **Confirmed in game
  2026-10-26** (b37, two phones, `rr3_cc_server.py` v5.8): the mail
  shows. So mail no longer depends on the phone ever sending 10419; the
  10419 answer (v5.7) is still what a friends list will need.

## 5. Not traced

- Who calls the three flag setters (0x13507d8, 0x1350770, 0x1350840) and
  why the flags were set on 2026-10-22 but not 2026-10-23/24.
- What `[Character+0x1550]` and `[Character+0x155d]` are (0xfaaa18;
  written only by Race Teams reply readers, probably "in a Race Team":
  `social-login.md` §9.2).
- The flags tested before 0xdc5ed4 / 0xdc5f14 in `EventScroller`.
- Game state 3 at `[...+0x1c0]`.
- The callbacks of 10446 and 10458, and what they carry (10458 has
  four u32). 10472: `social-login.md` §9.2.
- Which row fields the friends screens and the mail show (time, car, rank).
- The friends leaderboard tab (10486) and its social check (0xda2aac,
  0xda307c, `online-multiplayer.md` Q8): whether it reads this same map.

## 2026-11-03: 10419 on the live server (CC v5.29)
Every 10419 in all of devel's CC logs answered **0 rows**, and correctly
so: each asked for an event where no PRR friend of the player had a time.
Members 1000 and 910004 are friends, and their only shared event is 60750
(Endurance Grand Touring Season 2021, Monza Circuit Day). No 10419 has
asked for 60750 yet (member 910004's were for 66204, 66210, 18130, 65370, 60777,
29070, 78337; 1000 sent none). The friends tab (10486) is a separate request
and works (#259). Rows are expected once one of them races 60750 again.
