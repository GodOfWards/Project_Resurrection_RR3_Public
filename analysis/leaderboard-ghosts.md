# Leaderboard ghosts and the live delta (research, 2026-10-19)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #94. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched, nothing captured or
tested in game. "Inferred" marks what the code suggests but was not followed
to the end.

Question: now that leaderboard times and usernames work, is the rest
(racing another player's ghost, delta against it) APK-side only?

**Answer: no. It is mostly server work, and probably needs no lib patch.**
The game already has the whole flow: it uploads a full ghost file after each
Time Trial and downloads other players' ghosts on demand. Our server answers
none of those requests yet, and it gives every player the same member id,
which the ghost requests depend on.

## 1. Summary for the server

| Step | Request | Server answers |
|---|---|---|
| Upload 1: ask for a slot | 10695/5763, payload `str "RR3 Time Trial Ghost"` | `u32 1, str key, str upload URL` |
| Upload 2: send the file | HTTP **PUT** to the URL, body = the ghost file | HTTP 200..204 |
| Upload 3: link it | 10694/6061: event, key, ghost id, lap time, value, car, 4 car stats | `u32 1` |
| (upload failed) | 10696/5764, payload `str key` | nothing is read |
| Pick a rival | 10477 rows (`i18` = member id), 10516 for Ghost Challenge | rows with real, distinct member ids |
| Download a ghost | 10476/5005: member id, event id, car or -1, 1 | `u32 1` + owner info + livery + **file inline**, or `u32 2` + owner info + livery + **GET URL** |

The ghost file the game PUTs is the same bytes it expects back (BinaryBlob
wrapper around a serialized ghost record), so the server can store it as is
and return it unchanged. The game checks the file itself (event, car, track,
time), so a ghost whose time doesn't match the leaderboard row is dropped on
the phone.

**Member ids first.** Today `rr3_cc_server.py` sends member id 1 to every
phone (reply auth block) and `i18 = 0` in every leaderboard row. Ghosts are
keyed by member id everywhere (requests, cache file names, "is this my own
ghost"), so each player needs a distinct member id, the same in the reply
auth block and in their leaderboard rows. Spec: issue #95.

**Member id 1 is the game's "no member".** The game compares member ids with
a fixed 1 (`.rodata` 0x600f30, 49 uses; inferred meaning): `ReplayCache`
never requests a ghost for member 1 (0x137c174..0x137c3cc), the settings
screen hides `GAMETEXT_CLOUDCELL_ID_LABEL` for 1 (0x15195d4), and the CC
info reader treats 1 apart (0x1d01dc4). Member 0 means "myself" in
`ReplayCache` (0x137c148). So real players need ids other than 0 and 1.

## 2. What a ghost is

Known from [docs/details/time-trial-delta-details.md](../docs/details/time-trial-delta-details.md):
the ghost record is 0x98 bytes; the packed data holds the car's path and **one
time per track spline node**. The live delta is `your time - ghost time at
this node`, so a ghost file gives both the ghost car and the delta.

Record fields seen in this work (0xcf95cc decodes, 0xcf9714 encodes):
`+0x48` event id, `+0x54` a protected (obfuscated) int that must match a value
of the event, `+0x58` car id, `+0x60` lap time ms, `+0x8c` size, `+0x90` data.

Ghost object (`TT+0x318`, set up by 0x1024a80): `+0xf0` state, `+0xf8` **event
id** (looked up at 0x1024bb8 with 0xc73828, which logs "Event with id %d not
found"), `+0xfc` **member id of the ghost's owner** (see section 4).
Correction: [debug-menu.md](debug-menu.md) calls `+0xfc` the event id; the
lookup above and the `event_%d_member_%d` cache key show it is the member id.
**Correction 2026-10-21 (issue #106, section 6):** `tt_replay<+0xfc>_<car>`
is the ghost owner's **livery** file (`customisation/…`, `cc_cust`), not the
ghost. The ghost is `replays/event_<event>_member_<member>.replay`. Old text:
The local ghost file is `tt_replay<+0xfc>_<car>` (0x9b8438; the car comes
from `[car+0x4938]→[0]`, the same value 0x15787d0 returns).

Consequences (not tested):

- Own ghosts are named after the **member id**, one per car for all events.
  On our server every phone is member 1, so they are `tt_replay1_<car>`;
  ghosts saved before the server (under the phone's old EA member id) may
  already be unused. When #95 gives each player a new id, the existing
  `tt_replay1_<car>` files will probably no longer be found: the live delta
  and ghost start over until a new best is set (or the files are renamed).
  Accepted (Tom, 2026-10-19, #95); a manual import of old ghosts into the
  server is issue #96.
- `rr3_selector_times.py` changes the ghost name only when `a` (`+0xfc`) is
  18130, assuming it is the event id; with `a` = member id that never
  happens (issue #48, noted in `docs/details/race-selector-times-details.md`).
  Low priority (Tom, 2026-10-19).
- A persistent ghost car on/off switch that keeps the delta: issue #97.

## 3. Upload (after a Time Trial)

### 3.1 The upload record

Time Trial finish (`TT` 0x1045800..0x10459c0):

1. 0x10247ac gets the ghost record, 0xcf9714 serializes it (`sp+0x40` data,
   `sp+0x3c` size).
2. Ghost id string: MD5 (init constants at 0x1cb63b4, hash 0x1cb6388) of a
   Cloudcell string and `time(NULL)` (0x1045858), as hex. Unique per ghost
   (inferred).
3. ~~Only if the event has TSM on (`event+0x130 → +0x108 → +0x10`, 0xc4080c;
   the log line "UploadResultTask: Skipped upload because TSM is disabled for
   this event." 0x417717 belongs to the same task) it calls 0xf4e898 with:
   event id (`[event]`), data, size, ghost id, lap time (0x102e5bc),
   a protected int (0x991c8c on a global +0x30), car id (0x15787d0), and the
   car's 4 stats (0xb2df00 ×4). Otherwise 0xf4e708 (not traced).~~
   **Correction (2026-11-06, issue #392, §3.3):** 0xc4080c is the
   **competition** check (the stream's LTS record has sub type 2: WTT, TTC;
   [wtt-time-trial-rules.md](wtt-time-trial-rules.md) §1), not "TSM on".
   0x10459bc `tbz w23, #0` sends a **competition** finish to 0xf4e898 and
   **every other** Time Trial to 0xf4e708. Both take the arguments above.
4. ~~0xf4e898 keeps that as the pending upload (global 0x1f9fa50)~~
   **Corrected:** 0xf4e708 (normal Time Trial) appends a 0x50-byte item to
   the pending **list** (GOT 0x1f736a8; the list at 0x1f9fa38) and saves
   the list to `ughd.bin` (0xf4e598). 0xf4e898 (competition) keeps **one**
   held ghost instead (GOT 0x1f736b0; global 0x1f9fa50), freeing the one
   before. Item layout, both: `+0` data, `+8` size, `+0x10` event, `+0x18`
   ghost id, `+0x30` lap ms, `+0x34` value, `+0x38` car, `+0x3c..+0x48` 4
   floats.

### 3.2 Requests

1. **10695/5763** (0xf4ea14 → 0x1c77078, ids at 0x1c7729c): the data is
   wrapped with BinaryBlob mode 1 (zlib, 0xf4ead8) and kept by the callback.
   Payload is only `str "RR3 Time Trial Ghost"` (matches the 22 captured
   10695 requests).
   **Correction (2026-11-06, #392):** 0xf4ea14 sends the **held
   competition** ghost (GOT 0x1f736b0). A normal Time Trial's ghosts go out
   from **0xf4ee58**: it loads the list (0xf4e1f0, `ughd.bin`) and sends one
   10695 per queued item (the `"RR3 Time Trial Ghost"` reference at
   0xf4eecc is inside it). The finish calls it at 0x1045a40, after either
   branch. 0xf4ee20 is a small destructor, not a failure callback. See §3.3.
2. Reply (handler 0x1c7736c): `u32 status`; on 1, `str key`, `str url`.
   Then `PUT url` with the wrapped data as body (method string built at
   0x1c7754c, request 0x1c761a0 → 0x1c7592c). 0x1c7592c parses a full URL:
   `http://` → port 80, `https://` → port 443, then host and path. So the URL
   can point at our own server; http needs the cleartext patch the b20+
   builds already have.
3. PUT done (0x1c77d3c): HTTP status 200..204 → success callback 0xf4ebe0.
   Anything else → **10696/5764** with `str key` (no reply handler) and the
   failure callback 0xf4ee20, which queues the upload again (the second
   `"RR3 Time Trial Ghost"` reference, 0xf4eecc).
4. Success → **10694/6061** (0xf4ebe0), payload, all little endian:

   | # | Field |
   |---|---|
   | 1 | u32 event id |
   | 2 | str key (from the 10695 reply) |
   | 3 | str ghost id (MD5 hex) |
   | 4 | u32 lap time ms |
   | 5 | u32 protected value (meaning not traced) |
   | 6 | u32 car id |
   | 7-10 | f32 ×4 car stats (same 4 as in the 10451 record) |

5. 10694 reply (0xf4f078): `u32` bool. The game then removes the pending item
   with that ghost id (it does so for 0 and 1; 2+ asserts).

How the leaderboard result (10451) and the ghost are linked: by event id +
the player's member id on the server side (10694 has no result id).

### 3.3 Competition events (WTT, TTC): the held ghost (2026-11-06, #392)

Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis,
with `cc.log` from devel's box. Not tested in game.

**Seen on the server (2026-11-05/06, CC v5.42..v5.51):** a normal Time
Trial sends `10455`, `10695`, PUT, `10694`, `10451`. A WTT run (event
82870; members 910002 and 1029) sends only `10451`. The server stored the
time and answered `1, 0`, but no 10695 followed. No 82xxx ghost was ever
linked, so 10476 answers `none` and **Watch Replay** on a WTT row cannot
load.

**In the lib:**

| Step | Address | What |
|---|---|---|
| Finish branch | 0x10458c8..0x10459c8 | `w23 = 0xc4080c([[event+0x130]+0x108]+0x10)` (0 if either pointer is null); `tbz w23, #0` → 0xf4e708, else 0xf4e898 |
| Normal TT | 0xf4e708 | queue item in the list (GOT 0x1f736a8), save `ughd.bin` (0xf4e598) |
| Competition | 0xf4e898 | replace the single held ghost (GOT 0x1f736b0) |
| Send queued | 0x1045a40 → 0xf4ee58 | one 10695 per list item. A competition finish leaves the list empty, so nothing is sent |
| Send held | 0xf4ea14 | 10695 for the held ghost; its only caller is 0xf4d9a8 |
| Who calls it | 0xf4d870 | reply handler of `CompetitionUploadResultTask`'s 10451 (task vtable GOT 0x1f6f588, set in its constructor 0xb2c704; callback vtable 0x1e9e260 → 0xf4df2c → 0xf4d870). Reads u32 `a`, u32 `b`: `a == 3` logs; `b == 1` → 0xf4bafc; **`a == 1` → 0xf4ea14**. An empty reply shows `GAMETEXT_RETRY_UPLOAD_HEADER/BODY` (Retry/Cancel). Before that, it skips everything when byte GOT 0x1f719a0 is set **and** a virtual call on `[[GOT 0x1f6d5d0]]` (+0x18, then +0x68) is true (not identified) |
| Clear held | 0xf4e9c0 | called at 0x10416cc (Time Trial set-up) and 0xf4d83c (a task callback, GOT 0x1f73678) |
| Task created | 0x1044780 | only if `[sp+0x70] != 0` and `[sp+0x54] == 0` in the finish function. `[sp+0x70]` becomes 1 only on the path 0x1044c6c..0x1044cec (two virtual calls, byte `sp+0x2a1`, 0xa31d80); not traced |

So a competition ghost is uploaded only after `CompetitionUploadResultTask`
gets `1` as the first u32 of its 10451 reply. Our server already answers
`1, 0`.

**Why it never happens for a WTT (traced 2026-11-06): the task is never
created.** In the finish function (0x1043b80), the path to 0x1044780 is:

1. 0x1044190 / 0x10444ec: not a replay (`TT+0x70` 0), `TT+0x5fc` = -1, and
   the lap ≥ 10000 ms (constant at 0x4fbf00) → 0x1044a64.
2. 0x1044a88..0x1044b78: `[sp+0x54]` = not competition (0 for a WTT); the
   stream type must be 7 (LTS, true for a WTT); the LTS record (0xc33e84,
   0xc3542c) must have sub type 2 (true).
3. 0x1044b7c: `w0` = LTS record **`+0x10`** (field 10 of §1.1 in
   [weekly-time-trial.md](weekly-time-trial.md), "unknown" there) → 0xa32960.
   That's a **registered-competition descriptor**: a table of three
   builders at 0x1f96d10 (std::functions, set up at 0xa32b2c), indexed by
   rec `+0x10`:

   | rec `+0x10` | Builder | Competition (its sign-up strings) |
   |---|---|---|
   | 0 | 0xd72f50 | `GAMETEXT_CRI_REGISTER_LOGIN_*` |
   | 1 | 0xa4a990 | `GAMETEXT_FORMULA_E_TTC_REGISTER_LOGIN_*` |
   | 2 | 0xaea6d0 | `GAMETEXT_ROAD_TO_RIYADH_TTC_REGISTER_LOGIN_*` |
   | -1 | 0xa32a08 | an empty descriptor: its callbacks are the stub 0xa32c94 (`ret`) |

4. 0x1044c6c..0x1044cf4: `[sp+0x70]` = descriptor callback 1 (`+0x10`,
   called at 0x1044c88) **and not** callback 2 (`+0x40`). With the empty
   descriptor, callback 1 returns w0 = the functor's own (aligned) address,
   bit 0 clear → false → `[sp+0x70] = 0`.
5. 0x104472c: `[sp+0x70] == 0` → `CompetitionUploadResultTask` is not
   created. The time goes up through the normal `UploadResultTask`
   (0xf4bc44, 0x1044c2c; handler 0xf4b874), which never sends the held
   ghost. The held ghost is freed at the next Time Trial set-up (0x10416cc).

**rec `+0x10` in `game/data/events.dat.nct`** (every LTS record):

| Sub type, WTT flag | rec `+0x10` | Records |
|---|---|---|
| 2, WTT | -1 | **384 (every WTT)** |
| 2, not WTT | -1 | 111 |
| 2, not WTT | 1 (Formula E TTC) | 1 (record 23, key 213) |
| 0 / 1 | -1 | 308 / 1 |

So in this lib the ghost of a WTT (or any competition except the three
registered ones) is **never uploaded**, whatever the server answers. This
is the game's design, not a server or develified-lib fault. Whether EA
ever had WTT replays is not known. Watch Replay is still offered on WTT
rows (0xd6fedc, not traced) and finds nothing (MISSING GHOST).

`10455` (sent before 10695 in a normal Time Trial) has no immediate
`0x28d7` in the code; not found.

**Fix candidate (not written; Tom's decision):** at **0x10459bc**, replace
`tbz w23, #0, 0x10459c8` with **`b 0x10459c8`**. Every Time Trial finish,
competitions included, then queues its ghost (0xf4e708) and sends it at
once (0xf4ee58, 10695 → PUT → 10694), like a normal Time Trial. One
instruction; the site is free in `tables/lib-patch-sites.csv`. Side
effects:
- The held path (0xf4e898) is then never filled. The three registered
  competitions (not live) would upload through the queue instead.
- `CompetitionUploadResultTask` and rewards are not touched.
- The WTT ghost is 1 lap raced with time penalties. Whether it passes
  `validate_ghost` (last sample < 1.5 × lap, event/car match;
  [ghost-files.md](ghost-files.md)), and whether Watch Replay then plays
  it, are untested. The server already stores and serves any event's ghost
  (no `--events` on the box).

**Fix (2026-11-06, #392):** `tools/rr3_comp_ghost.py` (`comp-ghost`) does
this: `b 0x10459c8` at 0x10459bc. The safety checks are in
[docs/details/competition-ghosts-details.md](../docs/details/competition-ghosts-details.md).
Not tested in game yet.

## 4. Download

### 4.1 Who asks for which ghost

The Time Trial start (TT member 0x104242c) calls 0x1024a80 → `ReplayCache`
0x137c0e4 with `(member id, event id, car or -1, ...)`. The mode is
`[Character+0xbc0]+0x198` (`Character` = global +0x478; setter 0xcb653c):

| Mode | Set by | Member id | Field 3 |
|---|---|---|---|
| 0 | normal Time Trial | **your own** (Cloudcell, same chain as 0x1025200) | -1 |
| 1 | **Ghost Challenge** (`GhostChallenge.xml`, screen code 0xde05f8) | rival, `[cfg+0xe0]` | -1 |
| 2 | **Watch Replay** (leaderboard context menu, `BTN_GHOST`, `GAMETEXT_WATCH_REPLAY`, `SpectateGhost`, 0xd6fedc) | tapped row, `[cfg+0xe0]` | the row's car, `[cfg+0x154]` |

`cfg` holds copies of two 0xc8-byte leaderboard rows (0xcb653c): yours at
`+0`, the opponent's at `+0xc8`. Row offsets match the 10477 row fields in
`rr3_cc_blob.leaderboard_rows`: `+0` s1 name, **`+0x18` i18 = member id**,
`+0x20` s2, `+0x38` s3, `+0x50` s4, `+0x68` s5, `+0x80..` ints (`+0x8c` i8c
car), `+0x98` s6, `+0xb0` list.

Where the rival comes from:

- Leaderboard row context menu (0xd6f7b0..0xd6fce0): View Garage, Ghost
  Challenge, Watch Replay. Uses the tapped row.
- Mail: "someone beat your time" (`GAMETEXT_SOMEONE_BEAT_YOU_MAILBOX_GHOST_*`,
  `MailScreen.cpp`, 0xe03150) opens Ghost Challenge with that player's member
  id (0x14c9fe0 → 0xde10c0).
- A link `%sGhostChallenge/%d|%d` (0xf2aae4, event|member) for sharing.
- The Ghost Challenge screen (0xde10c0) then sends **10516/1900
  `LeaderBoardCCMemberIdSync`** (0xce4478; constant 0x49c520) with the event
  and the member ids `[you, rival]`. Reply callback 0xde13cc: with 2 rows,
  row 0 must be you (member id compared), row 1 is the rival; with 1 row it
  is the rival.

0x137c0e4 (`ReplayCache`):

- Own ghost (member 0 or equal to yours): if the event already has a local
  best (0x9bb6d0 / 0x9ba280 on the career progress) it uses the local
  `tt_replay` file and sends nothing. Otherwise it asks the server, so
  10476 for your own ghost is a **restore** (new phone, cleared data).
  This explains why no 10476 was in the captures.
- Other players: looks in the cache (0x70-byte entries, `+0x60` member,
  `+0x64` event; files `replayCache/event_<event>_member_<member>.replay`,
  0x137d038), then sends 10476.
- Field 3 is forced to -1 when a global flag (vfunc 0x68 of 0x1f97818) is set
  (not traced).

### 4.2 10476/5005

Request (0x137c2e4..0x137c390): `u32 member id, u32 event id, u32 car or -1,
u32 1`.

Reply (0x137c630), little endian:

| # | Field |
|---|---|
| 1 | u32 status: 0 = none, 3 = other path (passes 5 on, not traced), 1 or 2 = ghost |
| 2 | str S1 (owner info) |
| 3 | str S2 |
| 4 | str S3 |
| 5 | u32 n + n bytes, skipped |
| 6 | str S4 |
| 7 | str S5, ignored |
| 8 | u32 n + n bytes: the owner's **car customisation** (livery), saved through 0x9b77c4 under `customisation/…` with `cc_cust` and `meta`, named from member and field 3. n = 0 for none |
| 9 | status 1: u32 n + **ghost file** bytes → 0x137e438 |
| 9 | status 2: str **URL**, fetched with HTTP GET (0x1c77914), body → 0x137e438 (callback 0x137ec6c) |

Fields 2-7 have the same shape as the start of a 10477 row without the
member id (s1, s2, s3, skipped block, s4, s5), so they are most likely the
same values (inferred). S1..S4 become the ghost's labels (0x1025b08..).

0x137e438 unwraps the BinaryBlob (0x1cbd8f0), decodes the 0x98-byte record
(0xcf95cc) and checks: record event = requested event; record `+0x54` = the
event's protected value; car allowed for the event (`event+0x130 → +0xc0`
list); track valid; time valid ("Trying to load a replay with replay data
that doesn't match the stated time", "Time Leaderboard Time [0] Ghost Time
[1]"). Then it caches the file as `event_<e>_member_<m>.replay`.

## 5. What the server needs (design input, nothing decided)

Written in `rr3_cc_server.py` (2026-10-20): points 1-5, answered inline
(status 1), fastest ghost per member and event. Confirmed in game the same
day with b30 on two phones: upload (10695, PUT, 10694) and Watch Replay
(10476) of the other phone's ghost, both ways. So the http URL in the 10695
reply works, and a status 1 reply with empty owner strings S2-S4 and no
livery is accepted. Point 6 (10516) and 7 are still open.

Watch Replay path (develified lib, 2026-10-20): 0x104242c takes the member id
and car from the opponent row (`cfg+0xe0`, `cfg+0x154` = row `+0x18`,
`+0x8c`) and calls 0x1024a80 (ghost state `+0xf0` = 1) → 0x137c0e4. That
sends no 10476 when the member id is 0 (myself), 1 ("no member", `w26`
at 0x137c188) or the phone's own; else it checks the 0x70-byte cache
entries and sends 10476 when none matches. The failure pop-up is built
at 0xf06b2c from the ghost state: 6 →
`GAMETEXT_UNAVAILABLE_GHOST_REPLAY_MESSAGE`, 5 →
`GAMETEXT_INCOMPATIBLE_GHOST_REPLAY_MESSAGE`, else
`GAMETEXT_MISSING_GHOST_REPLAY_MESSAGE` (title
`GAMETEXT_MISSING_GHOST_TITLE`). One attempt in the test showed MISSING
GHOST with no 10476 sent; which case it hit is not known. See
[docs/community-leaderboard-server.md](../docs/community-leaderboard-server.md).

1. Distinct member id per player: in the reply auth block and in `i18` of
   every row it sends (10477, 10516).
2. 10695 → slot: `u32 1`, a key, and a URL on our server
   (`http(s)://HOST/ghost/<key>`). Accept the PUT and store the body.
3. 10694 → store the metadata with the file (event, player, lap, car), keep
   one ghost per player and event, ideally the one whose lap equals their
   best leaderboard time; answer `u32 1`.
4. 10696 → drop the slot.
5. 10476 → find the ghost of (member, event[, car]); answer status 1 with
   the file inline (simplest) or status 2 with a GET URL; status 0 if none.
6. 10516 → rows for the requested member ids (Ghost Challenge).
7. Later: mail "someone beat your time": subsync 10459, see §7.

## 6. Open points

- 10516 request and reply layout in full (reply: §7.3). Request (0xce45f4): u32
  `[+0x50]`, u32 count + ints (from 0xcdfa90, the event), u32 count +
  member ids, then 0xcf1018. Reply reader 0xce4808: a count, then rows that
  start like 10477 rows (s1, u32, s2, s3, skip, s4, s5) and end with three
  u32 instead of the 10477 tail.
- Status 3 in the 10476 reply; status 0xf4e708 path (TSM off).
- The protected value (record `+0x54`, 10694 field 5) and what it is in the
  event (`event+8`).
- The flag that forces 10476 field 3 to -1.
- Whether the context menu shows Ghost Challenge / Watch Replay for every row
  or only when a row field says a ghost exists.
- Which subsync brings mail: 10459, §7.
- Check all of this with a capture once the server answers 10695.
- Where `tt_replay` files are stored (folder not traced), so a rename of
  `tt_replay1_*` files after #95 can be described if wanted.
- Whether a ghost file is per car for all events, as the name suggests, or
  the record's event id (`+0x48`) makes the game reject it on other events.

## 6. Ghost files and the Race Selector (issue #106, 2026-10-21)

Static analysis, develified lib. Not tested in game.

### 6.1 Correction: `tt_replay<member>_<car>` is a livery file

`0x9b77c4(data, size, folder, name)` builds `customisation/[0]/[1]/[2]`
(`0x41d3bc`, `customisation` `0x3ec046`) with `cc_cust` and writes it
`"wb"` (`0x9b7a58`). Its callers:
- `0x137cb84`, in the 10476 reply handler: reply field 8, the owner's car
  customisation, folder `tt_replay`, name `0x9b8438(member, car)`.
- At TT start, `0x1024b68` builds the same name (`0x1024ca0`), loads it
  (`0x9b82b0`) and applies it to the ghost car (`0xc2f080` on `TT+0x78`).

So `tt_replay<member>_<car>` holds the ghost car's paint. It's per car,
which is correct, and the track doesn't matter for it. The ghost itself
never goes there. Section 2's "local ghost file" and the member-id
consequences for `tt_replay1_*` (#95) are about liveries only.

### 6.2 Where the player's own ghost lives

- **Save**, TT finish `0x1045a10`: `0x137d750(ReplayCache = game+0x171d0,
  event id, lap ms, record)` → `0x137d870(cache, member 0, event, lap,
  …)`. The cache has 0x70-byte entries, key `+0x60` member, `+0x64` event,
  and `+0x68` = lap ms (record `+0x60`). A matching entry is **replaced**.
  Then `0x137e1dc` → name `0x137e100(0, event)` = 
  `replays/event_<event>_member_0.replay` (format `0x486400`, args at
  `0x137e124`) → `0xcf9850` writes it.
- **Load**, TT start `0x1024a80` → `0x137c0e4`, own ghost (member 0 or
  your id): if the event's record is completed and from an older season
  (`0x9ba280`: `+0x31` set and `+0x20` ≠ current season `0x1414f28`), no
  ghost. Otherwise it searches the cache for (member 0, event)
  (`0x137c288`–`0x137c2a8`) and passes that entry on (result 3). Only when
  there is none does it ask the server (10476, a restore).
- The own-ghost path has **no track or car check**. The checks in
  `0x137e438` (record `+0x54` track = the event's track at `0x137e4fc`,
  car allowed for the event at `0x137e508`; warnings `0x3df372`,
  `0x3bc1f2`) run only on ghosts decoded from a server reply.

### 6.3 What that means for the Race Selector

Every selector Time Trial is event 18130, so:

| Ghost | Key | Effect |
|---|---|---|
| Your own | (member 0, 18130), one file `replays/event_18130_member_0.replay` | One ghost for **all tracks and cars**. Each new best anywhere replaces it. The next selector TT on another track loads that ghost with no track check, so the ghost car and the live delta are from the wrong track (expected, not tested). |
| Other players' (Watch Replay, Ghost Challenge) | (member, 18130) in the cache, and on our server one ghost per member and event (`rr3_cc_server.py`) | One per player for all tracks. A ghost from another track fails the track check in `0x137e438` → result 9 → "missing/incompatible ghost" (expected, not tested). |
| Livery `tt_replay<member>_<car>` | per member and car | Fine. |

`rr3_selector_times.py` v1's `ghost_key1` / `ghost_key2` (`0x1024c98`,
`0x137cb64`) only change the **livery** name, and only when the member id
is 18130, so they do nothing useful. They don't touch the ghost.

### 6.4 Fix options (not decided, nothing built)

1. **Lib: own-ghost key per track and car.** For event 18130 only,
   replace the event id in the own-ghost cache key with a selector key
   such as `0x80000000 | track<<16 | car` (or a file name
   `event_18130_<track>_<car>`), at two points:
   - save: `w2` into `0x137d870` at `0x137d7cc`;
   - load: the own-entry compare in `0x137c0e4` (`w20` at `0x137c294`).
     Leave `w20` alone for the 10476 request, so the server still sees
     18130.
   Track = `0x991c8c(event 18130 + 8)`. Car = the player's car id
   (`0x15787d0`, as the upload uses). Not the selector's `w2` at
   `0x9f5dc8`, which is not per car (this issue).
   File per pair: `replays/event_<key>_member_0.replay`. No file copying.
2. **Lib: swap files** in `sel_start`, as it swaps the result record. It
   also has to replace the in-memory cache entry. Not traced whether
   entries hold the data or re-read the file. More work than option 1.
3. **Server:** keep 18130 ghosts per (member, track, car). The upload
   (10694) has the car. The track is in the ghost record (`+0x54`). The
   10476 request has the car only for Watch Replay (-1 otherwise), and no
   track. This fixes other players' ghosts, not your own.

Proposal: option 1 for your own ghost, plus option 3 for other players'.
Drop `ghost_key1`/`ghost_key2` from `rr3_selector_times.py` in its next
version.

### 6.5 Not traced

- Whether cache entries (and `replays/*.replay`) are loaded at game start,
  so a per-pair key survives a restart (needed for option 1).
- The exact car id at the save and load points (`TT+0x60` car,
  `[car+0x4938]→[0]`, `0x15787d0`).
- Whether a wrong-track ghost car plays at all, or the playback rejects
  it later.

## 7. Mail "someone beat your time" and the 10516 reply (2026-10-23)

Static analysis of the develified lib only. Nothing captured or tested in
game.

### 7.1 Where mail comes from: subsync 10459/1603

Mail is not made on the phone from leaderboard data. A server reply makes
it. The mailbox belongs to `RacerManager` (friends, `cleanMail` typeinfo
vtable 0x1eccaa8). `RacerManager` is the object at game + 0x12d50 (from
0xdb707c and 0xdb81c8). The mail list is a vector of 0x78-byte entries at
`RacerManager+0x170`.

**Request** (0x13570d0, `RacerManager::RequestMail(force, ...)`):

- Sent at most once every 900 s (`time() - [RM+0x4118] > 0x384`) unless
  `force` is set.
- Body: **`u32 since`**, read from `[Character+0x1270]` (`Character` =
  global at GOT 0x1f6d5d8).
- Type `10459`, type2 `1603` (`mov w2,#0x28db; mov w3,#0x643` at
  0x1357198).
- Reply callback: member function 0x1357200 (GOT 0x1f792f0).
- Callers:
  - 0xdb7094 and 0xdb81e4, `EventMapScreen` (the main event map), no
    force;
  - 0x14c057c with force = 1, right after 0x1357b7c and other
    `RacerManager` refreshes (friends sync, inferred).
- 10459 was seen once or twice in the captures
  ([cloudcell-sync-format.md](../docs/details/cloudcell-sync-format.md)).
  `rr3_cc_server.py` doesn't answer it today.

**Reply** (0x1357200; reader 0x1cbde10 = read n bytes):

| # | Field |
|---|---|
| 1 | u32 count N. With an empty payload the reply is skipped (0x1357238) |
| per entry | u32 unknown (read and dropped, 0x13572e4) |
| | u32 **time**: stored in mail `+0x68` (the debug dummies put `0x14163f4` = now there, so it is a Unix time) |
| | u32 **event id**: mail `+0x6c` |
| | a **row**, read by 0xa71bf4 (next table) |

Row read by 0xa71bf4. It starts like a 10477 row, but has no `s5` tag:

| Field | Row offset | Notes |
|---|---|---|
| str s1 | +0x00 | **name**: `[szPlayerName]` in the mail text |
| u32 | +0x18 | **member id**: the rival for Ghost Challenge |
| str s2 | +0x20 | |
| str s3 | +0x38 | |
| u32 n + n bytes | | skipped (0x1cbdf7c) |
| str s4 | +0x50 | |
| u32 ×3 | +0x74, +0x78, +0x70 | in that order |
| u32 | +0x7c | clamped to 0..100 |
| u32 ×3 | +0x80, +0x84, +0x88 | |
| f32 ×4 | +0x8c..+0x98 | probably car stats, as in the 10694 upload (inferred) |
| u32 bool | +0x6d | must be 0 or 1 (`UnpackBool` assert) |

For each entry, 0x1357200:

1. updates `RacerManager`'s friend row for (event, member id) (map at
   `RM+0xf8`, 0x134c274), or adds one. **The event must already be in
   that map or have a friend results file `res_<event>.pld`** (0x1356c68
   loads it; returns 0 when there is none). Otherwise the entry is skipped
   and no mail is made (0x1357394). Entries are created with
   0x1351d90(event, create = 1), called only at 0x1353200, in the reader
   of the **10419 reply** (friends' results per event; traced 2026-10-24
   in [friends.md](friends.md)). So mail only works for events the phone
   has had a 10419 answer for (opening the leaderboard is not enough;
   corrected 2026-10-24). `rr3_friends_mail.py` lifts this gate
   (`docs/details/friends-mail-details.md`);
2. builds a mail: name, member id, s2, s3, s4, time, event, u16 `+0x70`
   = 0;
3. skips it if a mail with the same member id, event and time is already
   there (0x1357588..0x13575b4); else appends it (0x1357604) and shows the
   toaster (0x1357790 → text 0xe01634, `ToasterPopupMail.xml`).

After the loop it sets `[Character+0x1270] = time()` (0x1357714), also
when N = 0, and saves the mail file (0x1357868; "Mail messages File
Corrupt or Hacked" on a bad load, 0x1358234). So the phone asks
"anything since my last check?". The server should only send entries
newer than `since`.

### 7.2 Mail text (0xe01634)

0xe01634 picks the text from the event's type (`[event+4]`, jump table at
0x4d7e12):

| Event type | Header | Body |
|---|---|---|
| 13 (Time Trial) | `..._MAILBOX_GHOST_HEADER`, or `_TTC` / `_WTT` for Time Trial championship and weekly events (0xc3542c: `[+0]==2`, byte `+0x70`) | `..._MAILBOX_GHOST_BODY` |
| 0, 4, 9 | `..._MAILBOX_HEADER_ALT` | `..._MAILBOX_BODY` |
| other | `..._MAILBOX_HEADER` | `..._MAILBOX_BODY` |

`[szPlayerName]` → mail name (s1). `[szTierName]` → the event's tier name,
or "-". 0xe0152c filters which mails can be shown or opened:

- the event must exist;
- kinds 4, 6 and 9 of `[[[event+0x130]+0x108]+0x30]` (probably the
  series kind) are dropped (mask 0x250);
- 0xc6c6e8 and 0xc35608 are further checks (not traced, probably
  "event unlocked").

Tapping the mail opens Ghost Challenge with mail `+0x18` as the rival
(0x14c9fe0 → 0xde10c0, §4.1).

### 7.3 10516/1900 reply (`LeaderBoardCCMemberIdSync`, reader 0xce4808)

The Ghost Challenge screen sends 10516 with the event and member ids
`[you, rival]` (§6). Reply:

| # | Field |
|---|---|
| 1 | u32 count N. With an empty payload the request fails (0xce4ef8) |
| per row | str s1 (name), u32 member id (+0x18), str s2, str s3, u32 n + n bytes (skipped), str s4, **u32 rank (+0x84), u32 lap ms (+0x88), u32 car (+0x8c)** |

`s5` (the tag) and `s6` are set to "" (0xce4d2c, 0xce4d38). So the rival
shows without `[PRR]`. The rows are 0xc8 bytes, as 10477 rows (0xce5514).
The callback 0xde13cc matches rows by member id (§4.1): 2 rows = you, then
the rival; 1 row = the rival.

### 7.4 What the server does (`rr3_cc_server.py` v5.6, not tested in game)

Written as planned below. 10459 rows send zeros for the untraced ints,
floats and bool. 10516: which request field holds the event is not
confirmed, so the server tries the first list, then the first u32.

Plan:

1. **Store beaten-by events.** When a 10451 upload sets a new best that
   beats other players' stored bests on that event, queue one mail per
   beaten player: (time now, event, the new leader's member id, name,
   lap ms, car).
2. **Answer 10459.** Send each queued mail for the asking player with
   time > `since`: `u32 0, u32 time, u32 event`, then the row (§7.1) with
   the leader's name and member id, empty s2..s4, zeros for the ints,
   floats and bool. Entries can stay queued: the phone drops duplicates.
3. **Answer 10516** (§7.3), so Ghost Challenge, from the mail or from the
   leaderboard row menu, gets past its first step. Ghost Challenge then
   loads the rival's ghost with 10476, which the server already answers.
4. Skip fake rows (member ids below 1000, `TEST_ROWS`) as mail senders and
   in 10516.

Names (issue: usernames everywhere): the mail and Ghost Challenge both
show `s1` from our replies. So they use the leaderboard username with no
lib change.

### 7.5 Not traced

- The dropped first u32 of a 10459 entry, and the ints at row
  `+0x70..+0x88` (which one the mail screen shows as the rival's time).
- Whether `[Character+0x1270]` is saved in the save file, so `since`
  survives a restart.
- What 0xc6c6e8 and 0xc35608 check in the mail filter.
- The 10516 request body in full (only member ids and event needed).
- ~~What 0x1353200 is~~: the 10419 reply reader, see
  [friends.md](friends.md) (2026-10-24).

## 8. Do ghosts recorded in b37 reach new players? (2026-10-26)

> **Superseded (2026-11-04):** the server versions named here (v5.8) are history; the box runs CC v5.35 (`docs/server-box.md`). Ghost upload (PUT) and Watch Replay are confirmed on b48 (#94); racing a downloaded ghost and the delta are still untested (#259).

From reading `rr3_cc_server.py` v5.8 and sections 4-6 above. No new
disassembly, nothing tested in game.

b37 (`tables/builds.csv`) sends Cloudcell to
`http://servers.example.org:62002`. So its ghosts are on whatever server
answers there, not on the phone alone. Which software and data that host
runs is not recorded in this repo. What follows assumes
`rr3_cc_server.py` v5.6 or later.

**Answer: yes, for players whose build syncs to the same server, as long
as the server keeps its data.** The build does not matter: a ghost is a
file on the server (`<member>_<event>.bin` in `--ghosts`), found by the
owner's member id and the event. A new player gets a new member id on
the first request. That changes only their own ghosts. Other players'
ghosts are asked for with the owner's member id from the leaderboard row
(`i18`, Watch Replay; Ghost Challenge not tested). Watch Replay across two
phones was confirmed with b30 (section 5).

What stops a b37 ghost from reaching a new player:

| Case | Why | Effect |
|---|---|---|
| Other server | The new player's build syncs to another host | Ghosts and times not there |
| Server data lost or replaced | `--ghosts` folder, `--members`, `--times` or `server.key` | Ghosts gone, or no longer linked to rows (a new `server.key` gives every player a new member id) |
| No row for the ghost | Watch Replay starts from a leaderboard row. `--skip-queued` drops a phone's first batch of queued results, but its queued ghosts are still kept | Ghost stored, no way to open it |
| Ghost time ≠ row time | The phone rejects a ghost whose time does not match the row (0x137e438) | Not seen in game; issue #94 |
| Car differs | Watch Replay sends the row's car; the server answers "none" if the stored ghost is for another car | MISSING GHOST |
| Race Selector (event 18130) | Not kept since v5.5 | Never shared |
| Event or track data changed in a later build | The phone checks event, track and car against its own data | Not expected with the current tools: none changes events or tracks |

Also true for b37 ghosts:

- ~~**Multi-lap.** b37 has `tt-laps=best@v4`, so a ghost from a multi-lap
  `best` session holds every lap.~~ Correction (2026-11-05, issue #5,
  [tt-best-ghost.md](tt-best-ghost.md)): the ghost holds one lap (the
  recorder restarts every lap, and the phone rejects a ghost longer than
  1.5 laps). The "second lap" seen in Watch Replay is `best@v4` restarting
  the replay itself; fix planned as `best@v5`.
- **No livery.** The server sends an empty livery block, so the ghost car
  probably shows without its owner's paint (not checked).
- **Own ghost after a reinstall.** A player who reinstalls on the same
  phone and APK signing key keeps their Android id, so the same player key
  and member id. Their own ghost comes back with 10476 (section 4.1). On a
  new phone they are a new player.

Known since 2026-10-26: `servers.example.org:62002` runs
`rr3_cc_server.py` v5.8 on devel's box (b37 confirmed in game there).
The docs give its flags as `--port 62002 --bind 0.0.0.0 --ghost-url
http://servers.example.org:62002` (`--answer` must also be set, since it
answers leaderboards; the line leaves it out)
([docs/community-leaderboard-server.md](../docs/community-leaderboard-server.md)
§5). If that list is complete: no `--skip-queued`, so queued results are stored and their ghosts
get leaderboard rows. No data paths given, so ghosts, member ids, times
and `server.key` are in `tools/data/` and `tools/server.key` next to the
script on that box (inferred from the defaults). Not known: whether they
are backed up.
