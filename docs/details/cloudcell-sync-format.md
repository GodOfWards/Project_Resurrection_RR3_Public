# Cloudcell sync request format (details)

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Summary: [../cloudcell-test-server.md](../cloudcell-test-server.md#what-the-requests-contain).
Decoder: `tools/rr3_cc_blob.py`.

Source: 27 `POST /CC_Sync.php` bodies recorded on Tom's phone with build b20
and `tools/rr3_cc_server.py` (2026-10-14, about 43 s, game started and a
Time Trial leaderboard opened). The captures themselves are not in the repo
because the header holds device identifiers.

## 1. Wrapper (BinaryBlob)

Every body is a `BinaryBlob` (`BinaryBlob.cpp`). Wrap 0x1cbd66c, unwrap
0x1cbd8f0, checksum 0x1cb9734.

| Offset | Size | Field |
|---|---|---|
| 0 | 4 | checksum of every byte from offset 8 on |
| 4 | 4 | mode: 0 plain, 1 zlib, 2 XOR |
| 8 | ... | mode 0: the data. Mode 1: u32 plain size, then zlib data (level 9, 0x15b5408). Mode 2: u8 seed `k` (from `rand()` seeded with `time()`), then each byte XOR `k`, with `k = (k + 3) & 0xff` after each byte |

Checksum (0x1cb9734): walk the data in groups of 4 signed bytes `a b c d`;
the group value is `a*b*c`, divided by `d` (signed, toward zero) when `d`
is not 0; groups cut short by the end use only the bytes present. The
checksum is the 32-bit sum of the group values. It matched all 27 captures,
on both layers.

The sync manager (0x1d031ec..0x1d033f0) copies a cached header blob
(global 0x1fc7240, built by 0x1d04438), appends each queued subsync
(0x1d05af4), then wraps with mode 1 and then mode 2 (`bl 0x1cbd66c` with
`w1 = 1`, then `w1 = 2`). So a body is mode 2 around mode 1 around the
plain request. Replies go through the same unwrap (0x1d03c7c calls
0x1cbd8f0), so a server answer must use this wrapper too (mode 0, 1 or 2).

## 2. Plain request

All 32-bit fields are little endian. A string is `u32 length` followed by
that many bytes (no terminator).

### Header (offsets 0..309, same in every capture)

| Offset | Value seen | Meaning |
|---|---|---|
| 0 | 34 | unknown (protocol version?) |
| 4 | 37 | game id (`0037` in `0037-connect.cloudcell.com`; inferred) |
| 8 | 7469 | unknown |
| 12 | 0 | |
| 16 | string `com.ea.games.r3_row` | package |
| 39.. | ints and strings | `02:00:00:00:00:00` (Android's fixed MAC), the Android id, a UUID, a 13-digit number (member id? not checked), `Android`, phone model, Android version, then flags |
| 202..313 | auth block | written by the auth manager (`cc::auth::LegacyManager`, writer 0x1cfb554): u32 0, u32 count 5, then per entry u32 id + 4 strings (ids 0, 12, 6, 3, 13, all strings empty), then u32 -1 (`[manager+0x580]`) at 310 |

The header writer is 0x1d04438; it ends with `cloudcell->vfunc 0xa0()`
(the auth manager at cloudcell+0x208) `->vfunc 0x18(blob)`.

### Subsyncs (from offset 314)

Each subsync: `u32 type`, `u32 type2`, `u32 0`, `u32 payload size`, payload.
`type`/`type2` are the pair each subsync constructor stores (table in
[multiplayer-details.md](multiplayer-details.md#23-request-types-subsync-ids)),
for example `10477/3573` = `LeaderBoardSync`.

Types seen (count): `68/3281` (14, 31-38 KB: u32 size + zlib data of about
400 KB starting with `RealRacing3/14.0.1 [a527]`, probably a save/profile
upload), `10536/4977` (4), `10609/4901` (4), `10695/5763` (22, payload the
string `RR3 Time Trial Ghost`), `10451/4933` (1, 10 KB, sent after the
ghost strings), `10688/2920` (1, key/value pairs `Level`, `RDollars`,
`Gold`), `10555/5757` (1, a 32-character hex string), `10484/3574` and
`10477/3573` (the leaderboard, below), plus 25 other types seen once or
twice: 2, 11, 13, 20, 80, 10448, 10449, 10459, 10480, 10547, 10631, 10663,
10673, 10712, 10715, 10735, 10737, 10738, 10739, 10742, 10748, 10765, 10781,
10790, 10795, 10797, 10806. Names for these are not traced yet.

Ghost subsyncs (static analysis 2026-10-19, issue #94; layouts in
[analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md)):
`10695/5763` asks for a ghost upload slot (reply: status, key, PUT URL),
`10694/6061` links an uploaded ghost to the event, `10696/5764` reports a
failed upload, `10476/5005` downloads a ghost (member id, event id, car or
-1, 1), `10516/1900` (`LeaderBoardCCMemberIdSync`) fetches rows for given
member ids (Ghost Challenge). Leaderboard row `i18` is the row's member id.
`10459/1603` asks for mail since a time (reply: "someone beat your time"
mails, [analysis/leaderboard-ghosts.md](../../analysis/leaderboard-ghosts.md) §7).
`rr3_cc_server.py --answer` answers 10695, 10694, 10696 and 10476, and the
HTTP PUT of the ghost file to `/ghost/<key>` (2026-10-20; upload and Watch
Replay confirmed in game with b30,
[community-leaderboard-server.md](../community-leaderboard-server.md)),
and since v5.6 10516 and 10459 (not tested in game).
`10419/3654` asks for friends' results per event (u32 n, n × (event, 0),
four id lists, u32 1); its reply is the only thing that fills the phone's
friends list, which mail needs
([analysis/friends.md](../../analysis/friends.md)). Answered since v5.7
with each event and no rows (not tested in game).
A request can hold many 10695 subsyncs (up to 33 seen); each gets its own
reply payload, in order (`blob.reply()` takes a list per type).

### Leaderboard request (capture 21, Time Trial leaderboard opened)

`10484/3574 LeaderBoardGroupSync`, 16 bytes, written by 0xce1c10
(`[this+0x50]`, list count, list, `[this+0x70]`):

```
00 00 00 00  01 00 00 00  5b ff 00 00  ff ff ff ff
     0            1         65371          -1
```

`10477/3573 LeaderBoardSync`, 28 bytes:

```
00 00 00 00  01 00 00 00  5b ff 00 00  01 00 00 00  01 00 00 00  00 00 00 00  00 00 00 00
     0            1         65371          1            1            0            0
```

65371 is event 1 of series 1071 `Gt 3 2022 Season` (Le Mans Circuit Day) in
`tables/event-index.csv`, so the leaderboard is keyed by event id. The
other fields (0, count 1, -1, 1, 1, 0, 0) are not decoded yet; likely
kinds such as global/friends, page start and size.

## 3. Reply format

Read by 0x1d03c7c (`CC: [%d] Sync response received`). The body is unwrapped
**twice** (two `bl 0x1cbd8f0` that must both succeed), so a reply needs two
wrapper layers, for example mode 2 around mode 1 like the requests.
`rr3_cc_blob.wrap()` builds them. Then, all u32:

| # | Field | Read by |
|---|---|---|
| 1 | status, must not be 0 | 0x1d03db8 |
| 2 | value passed to `cloudcell+0x4a0 ->vfunc 0xa0` (meaning not traced) | 0x1d03dd4 |
| 3 | member id; a new value logs `CC: Member changed [Member Id: %d]`. 1 = "no member" for the game (constant at 0x600f30, inferred), 0 = "myself" in `ReplayCache`; ghosts are keyed by it (issue #94, #95). `rr3_cc_server.py` sends the asking player's id (from 1000), or 1 for a request without a player key | LegacyManager reader 0x1cfb784 |
| 4 | developer flag (0/1; 1 logs `CC: Member Is Developer`) | same |
| 5 | device id (`CC: Device Id: %d`), passed to `cloudcell+0x4b0 ->vfunc 0x18` | same |
| 6 | value passed to `cloudcell+0x488 ->vfunc 0xe0` | same |
| 7 | flag (0/1) | same |

The validity check after it (`vfunc 0x38` of the auth wrapper, 0x1cfba50)
always returns true. Then, for every subsync of the request, in the same
order (0x1d05bb0): u32 size, then that many bytes, handed to the subsync's
reader. A missing or empty answer gives the subsync an empty blob, which
its reader treats as a failed request.

Cloudcell object: global pointer at GOT 0x1f6d5d0, vtable 0x1f63b48
(constructor near 0x1cbe254); vfunc 0xa0 returns the auth manager
(+0x208, made by 0x1cfb090: mode 0 = LegacyManager, used here).

### LeaderBoardGroupSync reply (reader 0xce1e08)

u32, u32, u32 count, then per group: string, f32, u32, u32 (added by
0xce17d8). An empty answer `0 0 0` crashes the groups tab (see below);
send at least one group. The tab shows `GROUP <string> TOP <f32>%`
(f32 0.5 shows as `TOP 0.5%`). Per group the first u32 is the band's
**rank cutoff** and the second probably its lap time cutoff in ms; Time
Trial competition rewards (WTT/TTC) pick their tier from these bands
(static analysis 2026-10-27, not tested:
[analysis/weekly-time-trial.md](../../analysis/weekly-time-trial.md) 5.1).
The two u32s before the count are not identified. Since
`rr3_cc_server.py` v5.76 (#193) a competition request (first word 5) gets
the 8 bands of `ttc_rewards_primary_640`
([cloudcell-test-server-details.md](cloudcell-test-server-details.md#wtt-gold-prize-list-and-reward-bands-v576-issue-193)).

### Prize list reply (10781, reader 0x14ca4fc)

u32 count, then count × u32 event ids: the competitions (WTT/TTC) this
player is a prize winner of. The ids go into the LTS object's prize list
(`+0xa8`, 0xc3b598); an empty reply clears it. The game pays an event's
gold once it has ended and is in the list (team test 2026-11-05,
`--prize-test`). Answered from the WTT prize table since v5.76 (#193).

### LeaderBoardSync reply (reader 0xce06a8)

u32 A, u32 B, u32 C, u32 row count N, then per row (row struct is 200
bytes; names below are the struct offsets, meanings not known yet):

| Field | Type | Struct offset |
|---|---|---|
| s1 | string: **player name** | +0x00 |
| i18 | u32: the row's **member id** (`rr3_cc_server.py`: the row's player's id from `--members`, 0 for old entries keyed by name; 101..105 were the test rows, removed in v5.30) | +0x18 |
| s2, s3 | string, string | combined with s4 by 0x1c67638 into +0x20/+0x38/+0x50 |
| skip | u32 size + that many bytes, ignored | |
| s4 | string | see s2 |
| s5 | string: **team tag**, shown as `[tag]` before the name | +0x68 |
| i8c | u32: **car id** (`tables/car-index.csv`) | +0x8c |
| pr | f32: **PR** shown next to the car; 0.01 is added when above 0 (0xca4370) | +0x90 |
| s6 | string | +0x98 |
| i84, i88 | u32 **rank**, u32 **lap time in ms** | +0x84, +0x88 |
| K, list | u32 count, then K u32 | +0xb0 (vector) |
| i80 | u32 | +0x80 |

The list header is stored as {A, B, C, request +0x78, request +0x70, rows}
and handed to the screen's callback; with request +0x80 >= 0 it is also
cached (0xcdfe64).

**Tested 2026-10-14 (b20, Le Mans Time Trial):** the game showed the 5 test
rows in the Global Leaderboard. With labelled values (`S1-1`, 101, ...)
the screen showed: rank = i84, `[s5] s1` = tag and name, car = i8c
(201 = Lamborghini Sesto Elemento, 202-204 Chevrolet SS, 205 Toyota
Camry), `PR` = the f32, time = i88 in ms (401 -> `00:00.401`), and a gap
line `+00:00.396` (not traced; lap time minus 5 ms). Row A = 0 was
highlighted and repeated at the bottom as the player's own row. Not shown:
s2, s3, s4, s6, i18, i80. The friends tab showed "sign in"; the groups
tab crashed (SIGSEGV at 0xce16ac, reading a group array at index -1)
because the answer had no groups; `--answer` now sends one test group and
member id 1 (0 logged `CC: Member changed [Member Id: 0]`; the game logs
`CC: Member Id: 1` at start).

**Retest 2026-10-14 (same build, one group, member id 1):** Global showed
`[PRR] Driver 1`..`5`, Sesto Elemento, PR 84.0, ranks 2-6, times
03:50.234 and up. The groups tab worked and showed `GROUP G1-name TOP
0.5%`, no crash. Friends still asks to log in (friends/login syncs are not
answered). The log still prints `CC: Member changed [Member Id: 1]` once,
so that line reports the id after a sync, not an error.

**Since `rr3_cc_server.py` v5.30** (issue #200): no test rows (an event with
no stored time gets 0 rows, player row -1; not yet seen in game), and the
group answer is one band `ALL`, f32 100, rank cutoff = the event's entry
count + 1, second cutoff 0. Every 10477 and 10484 of a request is answered
for the event in its own payload (third u32); before, all of them got the
first 10477's event (seen 2026-10-27: request 1037 asked 82877 and 82870).

## 4. Race results (subsync 10451) and the log-in check

Type 10451/4933 is the game's result upload, sent by UploadResultTask
(built at 0xf4b520, the subsync is queued at 0xf4b78c): u32 count, then
one 68-byte record per finished race. The game keeps the results queued
until a server accepts them, so with no server answering the queue had
grown to 155 results (capture of 2026-10-14, oldest first) and the same
list was sent again in every sync. Record, as u32 unless noted:

| # | Field | Example (Le Mans Time Trial, 2026-10-14) |
|---|---|---|
| 0 | game build (the header's 7469; 5675 in old records) | 7469 |
| 1 | event id | 65371 |
| 2 | mode (13 = Time Trial) | 13 |
| 3-5 | unknown | 64, 90, 0 |
| 6 | result: lap time in ms for Time Trial | 219716 = 03:39.716 |
| 7-8 | unknown | 82, 100 |
| 9 | car id (`tables/car-index.csv`) | 483 = BMW M4 GT3 |
| 10 | unknown | 90 |
| 11 | f32 car PR (0 in old records) | 66.85 |
| 12-16 | f32 0, then the car's 4 stats (top speed mph, 0-60 s, braking ft, g) | 172, 3.1, 96, 1.71 |

Read by `race_history()` in `tools/rr3_cc_blob.py`; the local server keeps
the best Time Trial time per event from it.

Reply (handler 0xf4b874, a member function bound through the callback at
GOT 0x1f73648): u32 status, u32 flag. An empty reply leaves the queue as
it is. Status 0 also leaves it. Any other status empties the queue; status
3 also logs "The server thinks that you were cheating. Result rejected.".
Flag 1 calls 0xf4bafc (not traced). The local server answers `1, 0`;
confirmed in game 2026-10-14: after `--skip-queued` the game sent its next
result (Mount Panorama 01:47.878) and the leaderboard showed it at rank 1,
gap +00:00.000, PR 66.9, with no crash from the empty 10695 answers.

The queue held results older than the event resets done with
`rr3_events.py`, so its best time for an event can be faster than the
game's own stored best (Mount Panorama 2026-10-14: queue 01:40.281, game
best 01:48.559). `rr3_cc_server.py --skip-queued` accepts that first
upload without storing it.

The "PLEASE LOG IN" pop-up says Time Trial results are submitted only when
logged in; the 10451 upload is sent anyway (UploadResultTask's log lines
print only when a debug flag is on). What the log-in check holds back was
not traced. The pop-up (GAMETEXT_PLEASE_LOG_IN /
GAMETEXT_LOG_IN_REQUIRED) is opened at 0xdcabf4, once per game start
(flag 0x1f9d480), when the logged-in check 0x13833cc returns false (branch
at 0xdcaba4). That check reads the object at GOT 0x1f6d840: byte +8 set,
u32 +0xc not 5, and 0x10ab9a8()->+4 not 0x14. It has 169 callers, so
forcing it on was not tried. `tools/rr3_login_popup.py` removes only the
pop-up (build b21).

## 5. Next

- Answer the friends/login syncs.
- Meaning of reply fields 2 and 6 and of A, B, C.
- Names of the other subsync types (same constructor method as the table).

[Summary](../cloudcell-test-server.md)
