# OMP race replays: what MP sees, ghosts, site replay (research, 2026-11-12)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #691. Tom (2026-11-12): "We need a way to get replays of multiplayer
races somehow". He chose to look at the server-side route first.

**Method:** static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), `tools/rr3_mp_server.py` (main v0.31)
and existing notes. **Nothing tested; no capture was used.** "Inferred"
marks what the code suggests but was not followed to the end. This note
builds on:
- [online-multiplayer.md](online-multiplayer.md) (relay, lap times, remote cars);
- [ghost-files.md](ghost-files.md) (ghost format and checks);
- [leaderboard-ghosts.md](leaderboard-ghosts.md);
- [race-replay.md](race-replay.md) (recorder API).

## Short answer

- **MP sees every car's position.** Race traffic is relayed, not sent peer
  to peer. Each phone sends `GAME_POS_UPDATE` (12) for its own car about
  every 200 ms. It carries exact x/y, heading, spline node and the sender's
  clock (section 1).
- **`mp.log` already holds all of it.** MP prints every datagram with up to
  32 payload bytes, and a 12 is exactly 32 bytes (section 1.4).
- **A server-made ghost is possible but narrow** (section 2). It is one
  driver's best lap, played as a ghost car on a **Time Trial** board of the
  same track. Two angles and a flags field are missing from 12, so they
  would be filled in, and how that plays back is untested.
- **A 2D replay on the site is the easy win** (section 3). It shows every
  car, needs no build, and can draw the track outline from the samples
  themselves.
- **The lib route** (section 4): the OMP race mode already records every car
  on the phone, so an upload patch is small. But it needs a build.
- **No in-game replay after an OMP race** (section 10): the OMP mode
  answers "no replay" (base `GameMode`), so the results bar hides the
  button. The recording, "start replay" and the button's tap handler are
  all there.

## 1. What MP sees during an OMP race

### 1.1 Relay, not peer to peer

Already known ([online-multiplayer.md](online-multiplayer.md), "game server
messages" and "Race start, position relay"):
- every in-race message goes phone → MP → other phones;
- MP wraps each one in `FORWARDING_PACKET_FROM_PLAYER` (55) with the
  sender's slot address;
- `rr3_mp_server.py` relays 7, 9, 10, 12, 14, 15, 35, 54 and 57 at fixed
  sizes (`RELAYED`).

### 1.2 Messages with race state

| Msg | Size | Sent | Carries |
|---|---|---|---|
| 12 `GAME_POS_UPDATE` | 32 | unreliable, about every 200 ms per phone (section 1.3) | the sender's own car: position, heading, node, … (below) |
| 54 `CURRENT_LAP_COUNT` | 7 | at each lap line of the local car (and at the start with 0) | i16 laps, u32 best lap ms (exact) |
| 14 `GAME_PLAYER_FINISHED_RACE` | 13 | at the finish | u32 slot, u32 race time ms, u32 best lap ms |
| 15, 35, 56, 57 | | | left, disconnected, disqualified, penalty |
| 31 `GAME_PLAYER_PASSED_CHECKPOINT` | | no caller found | - |

### 1.3 `GAME_POS_UPDATE` (12), decoded

**Code:**
- Writer 0xbab564: rate check, then `0c` and the body from 0xbab6e0.
- Reader 0xbab894: appends a 0x60-byte sample to the remote car's queue.
- `car` = `[mode+0x5508] + index × 0xaa0`, where index = 0x12e7e4c(mp, sender's slot): the car index from the `mp+0x83b0` map, not the slot number *(corrected 2026-11-16, #795; see online-multiplayer.md "From a car index to its roster slot")*.
- The stream helpers are the ones in
  [online-multiplayer.md](online-multiplayer.md) (u16 0x14631e8 / 0x1463238,
  u32 0x1463308 / 0x1463358, u8 0x14630c8 / 0x1463168, u64 0x1463428 /
  0x1463570).

| Offset (after `0c`) | Type | Writer source | Meaning |
|---|---|---|---|
| 0 | u32 | `car+0xc8` | **x**, 24.8 fixed point (ghosts store it /256 as f32) |
| 4 | u32 | `car+0xcc` | **y**, same |
| 8 | i16 | `[car+0x288]+0x1a8` | **spline node** (the index the ghost's node times use) |
| 10 | i16 | `[car+0x288]+0x100` (0xc2ba58) | **velocity x**, 1/256 m/s (live check, section 8) |
| 12 | i16 | `[car+0x288]+0x104` | **velocity y**, 1/256 m/s (section 8) |
| 14 | i16 | `(car+0x104 >> 8) × 360/65536` (0x3bb40000) | **heading in whole degrees, not wrapped**: it keeps counting over the race (about −360 per lap on the track in section 8). `car+0x104` is 2²⁴ per turn; the reader multiplies by 46603.38 = 2²⁴/360 to get it back. (Corrected 2026-11-12: first read as 1/64°.) A u32 when comm `+0` is 1, not OMP |
| 16 | i16 | `[car+0x288]+0x134` | not traced. 0 on straights, up to ±2800 in corners, sign follows the turn (section 8) |
| 18 | i16 | `car+0xa20` | not traced. It is the value the ghost recorder stores when data flag bit 1 is set |
| 20 | i16 | `car+0x880`, or `[car+0x288]+0x180` when `car+0x45b` is 0 | not traced |
| 22 | u8 | bit 0: `car+0x7f4 > 0.1`, bit 1: `car+0x7f0 > 0.1` | **bit 0 brake, bit 1 throttle** (section 8: 2 on straights, 1 before corners, 0 coasting) |
| 23 | u64 | 0x1463428 | the sender's synchronized clock, ms (the ClockSync time, Unix ms on our server) |

Total: 1 + 4 + 4 + 7×2 + 1 + 8 = 32 bytes, as in the log.

**Rate.** 0xbab564 adds the frame time to `+0x30` and sends when it passes
0x12e9ae4. That function returns **200 ms** when comm `+0x118` > 1, and 1
otherwise. A debug flag (GOT 0x1f6d670 `+0x16c8`) adds a random lag instead.
The send happens at the first frame past 200 ms, so a little under 5 per
second. Tom's 2026-10-21 log measured about 4.5 per second. The packets are
unreliable and MP does not resend them; at `--relay-rate 30` none are
dropped by MP.

**Receiver.** It keeps the samples in a queue and plays remote cars back
from it, interpolated (inferred). It also tracks the average time between
samples per sender (16-sample ring at `slot+0x20`, mean at `+0x64`; slot from 0x12e8428).

### 1.4 `mp.log` already has every position

`rr3_mp_server.py` prints one line per datagram. Each line has:
- the date and time to the ms;
- the address;
- for Data, `payload N bytes:` and the first 32 bytes in hex
  (`describe`, line ~632).

An incoming 12 is 32 bytes, so it is logged complete. The member is known
from the same address's 29 (`SET_CLOUDCELL_MEMBER_ID`), the car from 4,
and the event from 36. So **one race can be turned into a replay from an
existing log, with no server change**.

Caveats:
- The log holds IPs, so a script must map address → member and drop the
  address before anything leaves the box.
- `mp.log` gets cleaned by hand (server-box.md),
  so it is not an archive.

## 2. Can a server turn a driver's stream into a ghost?

### 2.1 What a ghost sample needs vs what 12 has

Ghost data version 20 ([ghost-files.md](ghost-files.md) §1.2) is N × 20-byte
samples plus K node times. The recorder tick 0x159f504 fills each sample
from the car:

| Ghost field | Recorder source | In 12? |
|---|---|---|
| f32 x, f32 y | `car+0xc8`, `+0xcc`, × 1/256 | **yes, exact** |
| u16 angle 1 | `car+0xfc >> 14` | **no** (inferred: pitch or roll) |
| u16 angle 2 | `car+0x100 >> 14` | **no** |
| u16 angle 3 | `car+0x104 >> 14` | **yes**, the heading, in whole degrees (ghost: 360/1024°, so 12 is coarser) |
| u32 time ms | recorder clock since lap start | **yes**, from the u64 clock (minus the lap start) |
| u16 flags | brake-light byte (`+0x6fc`/`+0x70d`), recorder byte `+0x1530` << 3, network-controlled `+0x6cc` << 4, 0x40 from a vfunc | **no** |
| node times (K × u32) | recorder clock when node `[car+0x288]+0x1a8` is first reached | **yes**, from the node field + clock. Nodes skipped between two 200 ms samples are interpolated |

The recorder samples every ≥201 ms of game time, which is the "208 ms" seen
in real files. 12 uses the same rule (first frame past 200 ms): the live
check (section 8) shows steps of 208 or 224 ms. A server would only fill the
odd 224 ms step and lost packets, by interpolating x, y and heading. The game's parser only
requires times that never go down and a last time < 1.5 × the lap
(0x159da1c). The 208 ms step is what our validator draft expects, not a game
check.

### 2.2 The record and its checks

**What a server can fill.**
- The BinaryBlob wrapper (checksum 0x1cb9734, zlib): known, rebuilt by a
  server ([ghost-files.md](ghost-files.md) §1.1). **No signature, no key.**
- Record `+0x48` event, `+0x54` track value, `+0x58` car, `+0x60` lap ms,
  text fields: all filled by the server.

**The ghost is bound to a Time Trial event.**
- Every downloaded ghost goes through the Time Trial start (0x1024a80, one
  caller). Watch Replay, Ghost Challenge and mail Ghost Challenge all use it.
- 0x137e438 checks:
  - the event = the TT event being started;
  - `+0x54` = the value 0x991c8c returns for it. It is a protected int; the
    failure log is "Replay Track … is not valid" and is followed by the track
    lookup 0x1422da4, so the value is inferred to be the event's track;
  - the car is in the event's car list;
  - the lap = the board row's time.

So an OMP lap can be shown only as a **one-car, one-lap ghost on a Time Trial
board of the same track**, for a car that event allows. OMP has no Watch
Replay, and a whole multi-car race cannot be a ghost.

### 2.3 Blockers and open points for a server ghost

1. **Which board.** Candidates:
   - the Race Selector TT (event 18130, any track): what `+0x54` it expects
     per track is not traced;
   - a career or LTS TT on that track: the car must be in its list.

   The board row must also carry this lap time.
2. **Missing angles and flags.** Pitch and roll would be set to 0 (or taken
   from a stored TT ghost of the same track at the nearest point), and the
   flags u16 to 0. How the ghost car looks on hills: untested.
3. **K (node count).** It is a track property. Take it from a stored ghost
   of the same track, or record it once. Max node seen + 1 is not reliable.
4. **Lap cut.** The node index drops back near 0 at the lap line, and 54
   arrives then too. The best lap is the lap whose length (sender clock)
   matches the exact best from 54/14. Record `+0x60` = that exact value.
5. **Lost packets.** Interpolate across gaps; a long gap (for example over
   1 s) should drop the lap.
6. **Lap 1** is a standing start: probably skip it (as in race-replay.md
   §6.4).
7. **Trust.** The phone sends its own position, so the ghost is what that
   phone claimed. It is the same trust level as a TT upload.

## 3. Fallback A: a 2D replay on the PRR site

**What the stream gives.** Every car's x/y (exact), heading, node, lap
count and finish, on one clock per sender, about 4.5 per second. That is
enough to animate all cars on a map, scrub through the race and show
positions and gaps (node + lap gives the order).

**Track outline.** It is not in the repo. The phone has track splines and a
minimap per track (`files/.depot/Tracks/data/*.bin.nct`; lib strings
`centre_spline`, `_hud_minimap`, "Failed to load track spline"), but their
formats are not decoded. Cheaper sources we already have:
- **The race itself:** after lap 1 the cars' paths trace the track.
- **Stored TT ghosts** on the box (`data/ghosts/*.bin`): x/y of a lap of the
  same track, in the same coordinates (±1000). One per track gives a clean
  line.

**Which track.** The event comes from 36 on MP, and the track from CC's
StartMatch/OMP schedule.

**What MP records (as built).** `replayable()` in `rr3_mp_server.py`:
- v0.33 (#691): public OMP rooms only;
- v0.52 (#1269): also club rounds (other custom rooms were not recorded
  until v0.64);
- v0.59 (#1565 part 3, Tom 2026-12-09): also private (invite) rooms. Their
  race file is the same format 1 with `"private": true` in the header; CC
  v7.23 leaves them out of the public list and links them only from the
  race result (`match/<id>` `"replay"`). The id is a timestamp, so the
  replay is unlisted, not secret.
- v0.64 (#1565, Tom 2026-12-10): every custom room, not only club
  rounds (player rooms from the Rooms tab, admin rooms, a session's race
  room). A custom room is private, so its file has `"private": true`
  (unlisted, linked from the race result, kept `--replay-days`); a club
  round's has `"round"` too (and has had `"private": true` since v0.59).
  CC needs no change: custom rooms' races are settled from StartMatch as
  any race and matched by member ids and launch time. A session's
  Practice and Qualy runs are never recorded (v0.62).
- Race Selector rooms (detached) are never recorded.

## 4. Fallback B: the lib route (scope only, not designed)

- **Already recorded on the phone.** The OMP race mode ctor 0x1000ec0
  (P2PMultiplayerMode; it reads `p2p_anti_griefing`,
  `OMP_DamagePenaltyThreshold`) creates `RuleSet_Replay` (0x10012ac →
  0x102705c, kept at `mode+0x238`).
  - It records **every car**, about every 201 ms, up to 3000 samples
    (about 10 min).
  - Its vector `+0x20` holds `{car, CarReplay*, recorder*}`.
  - Nothing is saved; it is freed at race end
    ([race-replay.md](race-replay.md) §1-3).
- **Whole-race upload (small).**
  1. At race end (finish, 14 writer area 0x10037a8), take the local car's
     `CarReplay`.
  2. Pack it with 0x159dc90 into a 0x98 record.
  3. Queue it like a TT ghost (0xf4e708 → 10695 / PUT / 10694) with an
     event id CC recognises as OMP.

  Size: one hook and a cave of about 100 instructions. Limits:
  - the recording is the whole race (cut at about 10 min);
  - its node times are only from the first pass;
  - so it is a replay file for the site or a viewer, not a valid TT ghost.
- **Best-lap ghost (larger).** The design in race-replay.md §6.3: an extra
  recorder for the player car, reset each lap, and keeping the best. That
  is 4-5 hooks and a few hundred bytes of cave.
- **Common to both:**
  - only patched phones upload;
  - the samples are exact (all angles and flags);
  - a build is needed.

## 5. Cost on the box

**Storage**, per driver, if MP writes a replay file:
- 4.5 samples/s × (31 bytes + 8 server ms + 4 member) ≈ **200 B/s raw**,
  about 0.7 MB per driver-hour;
- zlib roughly halves it (estimate, not measured).

| Volume | Raw | Zipped (est.) |
|---|---|---|
| one 4-player, 5-minute race | ~240 KB | ~100 KB |
| 100 such races a day | ~24 MB/day | ~10 MB/day |
| one server-built ghost (best lap) | | 5-16 KB (same as TT ghosts) |

Measured on the box (section 8): about 730,000 positions received a day, so about **31 MB/day raw** (37–43 bytes each), roughly 12–15 MB zipped, about 140 KB per race. `mp.log` itself grows about 500 MB a day.

**CPU.** MP already decodes and prints every 12 and its relays. That is one
log line in, plus one per other phone out, each over 100 characters.
- Appending the 31-byte body to a per-race file costs less than those
  prints.
- Building a ghost or a site file at race end: a few thousand samples, ms
  of Python.

`mp.log` itself already grows faster per position than a replay file would.

## 6. Checks before any code (read-only, for Tom)

**Count on the box** (no addresses printed):
```bash
cd /srv/rr3 && grep -c 'GAME_POS_UPDATE' mp.log
```

**Last race's position payloads, addresses masked** (keep the output
private all the same):
```bash
cd /srv/rr3 && grep 'GAME_POS_UPDATE' mp.log | grep ' <- ' | tail -n 40 \
  | sed -E 's/[0-9]{1,3}(\.[0-9]{1,3}){3}:[0-9]+/ADDR/g'
```

What this confirms:
- x/y change smoothly;
- the node rises and wraps at the lap line;
- the heading's units;
- the u64 matches the log time.

## 7. Not traced

- The reader of the remote-car sample queue (`car+0x28`, interpolation
  delay).
- Fields at offsets 10, 12, 16, 18, 20 (names inferred or unknown).
- What `+0x54` the Race Selector TT expects per track.
- How a ghost with pitch, roll and flags at 0 plays back.
- Whether `RuleSet_Replay` is active (`+0x3a`) for the whole OMP race.
- The track spline and minimap formats.

## 8. Live check on the box (2026-11-12)

Tom ran the section 6 commands, read-only. The output stays private; only
the readings below are kept. It covers one phone, 700 positions (2.4 min,
13:09:00 to 13:11:27 UTC), decoded on the box.

| Field | Reading | Status |
|---|---|---|
| x, y (/256) | smooth path, one closed lap, x −823..883, y −857..946 | **confirmed** |
| node | rises 693 → 878, then **0 at the lap line**, in the same log millisecond as the phone's 54 | **confirmed**; this track has about 880 nodes |
| f10, f12 | match the x/y step: (9349, −13495)/256 = (36.5, −52.7) m/s; the step over 208 ms gives (35.6, −51.9) | **velocity x/y, 1/256 m/s** (about 230 km/h there) |
| heading | changes with every corner, about 1:1 with the path's direction in degrees (opposite sign); keeps counting across laps (−394 at node 693 one lap, −729 at node 665 the next) | **whole degrees, unwrapped**. Section 1.3 corrected |
| f16, f18, f20 | 0 on straights, large in corners with the turn's sign; f20 is usually f16, f18 is usually 0.71 × f16 | unknown (turn-related); not needed for a replay |
| flags | 2 on straights, 1 before corners, 0 between | **bit 1 throttle, bit 0 brake** |
| clock | steps of 208 or 224 ms (whole frames past 200 ms); arrives about 150 ms later in the log; Unix ms | **confirmed** |
| 54 | `laps 2, best 148693` at the node wrap | **confirmed** (lap line message) |
| losses | none in the sample (every third sample 600–700 ms apart) | one sample only |

**Box totals** (whole `mp.log`, 1.39 GB):
- 1,904,485 positions received, 589 race starts (counted per minute, so a
  minimum);
- about 2.6 days if the log starts at the 2026-11-09 evening cleanup (not
  confirmed). That gives about **230 races and 730,000 positions a day**,
  about 3,200 positions per race;
- 4,591,434 log lines name msg 12, so about 1.4 relays per position:
  about **2.4 players per race**.

## 9. Track lines from the track files (#1565 part 2, 2026-12-09)

Question: do the track files give a line (node positions, road edges, pit
lane) that `/replay/` can draw instead of the race's fastest lap?

**Answer: yes.** Every layout has a `.spline` file whose `start_spline`
is the node list the replay's `n` counts: one point per node, with road
edges. No pit lane, sectors or start line marker in it.

### 9.1 Where the files are

- Not in the repo: `game/Tracks/` holds only `ttk.dat(.nct)` (a list of
  md5 strings).
- On the phone and in devel's asset zip (the one
  `tools/rr3_track_grid.py` range-reads, `SOURCE_ZIP`):
  `files/.depot/Tracks/<track>/<layout>/<track>.spline`, e.g.
  `Tracks/sebring/circuit/sebring.spline`,
  `Tracks/cota/gp/cota.spline`. 60 `.spline` files, 1.35 MB compressed
  in all. **Plain data, not `.nct`-encrypted.**
- Next to it: `<track>.fmc` (mesh), `<track>.rr_ai` (encrypted),
  `<track>_minimap.m3g` (M3G mesh, not decoded), `<track>_night.lights`.
  `Tracks/data/<layout>-<time>-<id>.bin.nct` (2.5 KB, encrypted) is the
  per-id track record; not decoded, not needed for the line.
- Grid slots: `gamemodes/<layout>.evt` (9.3).

### 9.2 `.spline` format (decoded)

Little-endian.

| Offset | Type | Value |
|---|---|---|
| 0 | u16 | `0xffff` |
| 2 | u16 | 10 (version, inferred) |
| 4 | u32 + bytes | length (32), then an md5 as hex text |
| | u16 | number of splines (4) |
| per spline | u32 + bytes | name length, name |
| | u16 | point count |
| | 26 bytes × count | points (below) |

Splines, always in this order: `centre_spline`, `start_spline`,
`ai_spline`, then `nascar_spline` in 21 of the 60 files (section 9.7).
`start_spline`, `ai_spline` and `nascar_spline` have one point per node.
They share each node's position along the track and differ only sideways
(`ai_spline` is inferred, from its name, to be the AI racing line; it is
about 3 m off the start line at Sebring's pole). `centre_spline` is not
tied to the nodes: it has half as many points on most tracks, twice as
many on four (9.7). **Use `start_spline` for the node line.**
The file is padded to a power of two (Sebring 131,072 bytes). In 13
files the padding is not all zeros (9.7); the counted sections end before
it either way.

Point (26 bytes):

| Offset | Type | Meaning | Status |
|---|---|---|---|
| 0 | i32 | x, **1/16 m** | confirmed (9.4) |
| 4 | i32 | y, 1/16 m | confirmed |
| 8 | i32 | z (height), 1/16 m | inferred: −1 everywhere at Sebring (flat), −55..436 at COTA |
| 12 | i16 | direction: travel angle = 180° − v × 360/65536, measured from +x toward +y | confirmed, σ 0.2° on both tracks |
| 14 | i16 | road edge, left (negative), 1/16 m from the point, square to travel | confirmed (9.4) |
| 16 | i16 | road edge, right (positive) | confirmed |
| 18 | i16 | wider limit, left (runoff or barrier, inferred) | 97–99 % of samples inside |
| 20 | i16 | wider limit, right | same |
| 22 | u32 | distance from node 0, **1/256 m** | confirmed: last node 5856 m at Sebring, matches the summed segments |

"Right" is clockwise of travel in the file's own x/y drawn x-right,
y-up. Offsets are capped at ±800 (50 m), probably where the road meets
another (pit entry, junctions; not checked). Road width: Sebring median
11.1 m, COTA 13.4 m.

### 9.3 `.evt` grid slots (decoded)

`gamemodes/<layout>.evt` (already read by `tools/rr3_track_grid.py`,
`docs/track-grid.md`): records back to back, each a u16 pair count, that
many NUL-terminated key/value string pairs (`gridPosition`, `intro`,
`locationType`, `lapOffset`), then 6 f32: x, y, z in **metres**, then
0, 0, heading in degrees.

### 9.4 Check against real races

| Race | Track | Nodes in file | `n` in replay | Samples |
|---|---|---|---|---|
| 20261209-120142-731 | Sebring (202), `sebring/circuit` | 736 | 0–735 | 14,723 (9 cars) |
| 20261209-124025-758 | COTA GP (127), `cota/gp` | 688 | 0–687 | 1,664 (2 cars) |
| 20261209-123716-756 | Daytona road course night (97), `Daytona/roadcourse` | 722 | 0–721 | 3,106 |
| 20261209-123034-753 | Nurburgring GP dawn (75), `Nuerburgring/gp` | 644 | 0–643 | 6,076 |
| 20261209-122945-752 | Interlagos (199), `brazil/circuit` | 538 | 0–537 | 4,869 |
| 20261209-122355-749 | Indianapolis road course (32), `Indianapolis/roadcourse` | 504 | 0–503 | 1,236 |

- **Units and axes.** Replay (dm) = spline × 10/16 on both axes, no
  flip. `.evt` metres convert as replay x = 10·x, y = **−10**·y: the
  `.evt` y has the opposite sign to the spline and the replay. Grid slots
  matched every car's pre-start sample within 0.3–0.7 dm on both tracks.
  The page's own mirror (#691) applies unchanged on top; it is about the
  game frame vs the real-world map and is not tested here.
- **Node numbering is the replay's `n`.** For every sample, the nearest
  `start_spline` point is node `n` (74 % Sebring, 67 % COTA) or `n + 1`
  (26 %, 32 %); a handful are `n − 1`/`n − 2`. So `n` is the last node
  passed. Median distance from node `n` to the car: 4.2 m (Sebring),
  5.4 m (COTA), with nodes 8 m apart (6.4–8.4 m). The four later races
  give the same picture: node `n` 71–76 %, `n + 1` 25–29 %, at most 12
  samples at `n − 1`, median 3.9–4.5 m; the node count matches the
  replay's `n` range on all six tracks. The edge, heading and lap line
  checks below were run on Sebring and COTA only.
- **Edges.** Cars sit between the road edges (fields 14/16, + = right) in
  96 % (Sebring) and 93 % (COTA) of race samples; where the two edges are
  clearly unequal, 240/240 and 66/68 samples fit with + = right, against
  220 and 56 with + = left. Inside the wider limits: 99 % and 97.5 %.
- **Heading.** Replay `h` = `.evt` heading + 360 within about 1°.
- **Lap line.** Node 0 at both tracks; Sebring's grid is just behind it
  (pole on node 735), COTA's just after it (`lapOffset 1`, nodes 35–36).

### 9.5 Not in the files read

- **Pit lane:** no pit spline. It may be in the minimap mesh or the mesh;
  not checked.
- **Sectors:** none.
- **Start line:** node 0 (above), no separate marker.
- Field 12 of `centre_spline` and its use (perhaps the minimap line):
  not checked.

### 9.7 All 60 `.spline` files (2026-12-09)

All 60 were downloaded from devel's zip (scratchpad only) and parsed with
the 9.2 layout:
- **Header:** `0xffff`, version 10 and a 32-byte md5 in every file.
- **Sections:** `centre_spline`, `start_spline`, `ai_spline` in all;
  `nascar_spline` as well in 21 (e.g. Sebring, COTA, Daytona, Interlagos,
  Yas Marina, Monaco, Lime Rock), not in 39 (e.g. Spa, Silverstone,
  Bathurst, Le Mans, Indianapolis). `ai_spline` and `nascar_spline`
  always have the same point count as `start_spline`.
- **`start_spline` sanity, every file:** distance field starts at 0 and
  never falls; its last value is the summed point-to-point length minus
  one segment (within 8 m); direction field within 0.64° of the
  point-to-point angle; left edge < 0 and right edge > 0 at every node.
- **Node counts:** 142 (Dubai oval, Richmond) to 1,704 (Le Mans Sarthe,
  13.6 km); nodes about 8 m apart everywhere.
- **`centre_spline` count:** half of `start_spline` in 56 files; about
  twice in Hong Kong, New York, Red Bull Ring GP and South (e.g. Hong Kong
  233 nodes, 465 centre points).
- **Bytes after the last section:** 13 files (Sebring circuit and
  Johnson, Nurburgring GP, Interlagos, Le Mans Sarthe, the three Lime
  Rock, Hong Kong, both New York, Singapore, Leipzig Grosser Kurs) have
  0.9–64 KB of non-zero bytes in the padding. No structure found: no
  26-byte point records, no regular float records, no count or name. Read
  as leftover buffer contents (inferred). Whether the game reads them is
  not traced; a parser that stops after the counted sections is
  unaffected.

**For the extraction tool:** read the sections by their counts and
names, never by file size; take the node line from `start_spline`; do not
expect `nascar_spline`; ignore anything after the last section. `check`
should fail on a version other than 10 or a missing `start_spline`.

### 9.6 Proposal: how CC gets the lines

A **tool that extracts the lines into a repo table**, shipped with CC:
- range-reads the 60 `.spline` files from devel's zip, like
  `rr3_track_grid.py` (1.35 MB);
- maps track ids to `<track>/<layout>` with `tables/track-names.csv`
  (several ids share a layout: times of day);
- writes per layout: the `start_spline` points in replay dm (x, y) and
  the two road edges, rounded to dm (about 700 × 6 small ints per track).
CC serves that line per track; `outline()` stays the fallback.
Reading game data at CC start is worse: the box has no game data, and
the zip would be a start-up network dependency.

## 10. In-game replay after an OMP race: switched off by the mode (research, 2026-12-09)

Tom (2026-12-09): "MP mode doesn't have a replay in-game, right?" Right:
the OMP results screen never shows the replay button. Static reading of
the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`); **nothing
tested in game**. "Inferred" marks what was not followed to the end.

### 10.1 Who shows the button

- The button bar under the results is `FrontEnd2::PitLaneBar`
  (`PitLaneBar.xml`, built by `ResultsContainerTask` at 0xf3fc38, ctor
  0xe79148). Its update decides the replay button at **0xe792a8**:
  1. feature bit **62** (0xcfea60, the same feature-bit check as in
     `daily-rewards.md`) off → hide;
  2. else call the current game mode's vfunc **`+0xb0`** ("has a
     replay"; mode = `[game]+0x10d88`, game from GOT 0x1f6d5d8) → show
     if true, hide if false.
  The element is `PitLaneBar+0x6f8`. That it is `PITLANE_REPLAY_BTN` is
  inferred (shown and hidden together with the `+0xb0` check; the
  id-to-field binding was not traced). `PitLaneBar.xml` is not in the
  repo.
- Pressing it calls the same mode's vfunc **`+0xa8`** ("start replay").
  Every results screen handles the tap the same way, OMP included:

  | Click handler | Class (vtable slot 13/11) |
  |---|---|
  | 0xf3a2ec (strcmp at 0xf3a40c) | `OnlineMultiplayerResultsTask` |
  | 0xb2ca1c (0xb2caf8) | `LANMultiplayerResultsTask` |
  | 0xf432e0 (0xf43520) | `ResultsContainerTask`, `StandardRaceResultsScreen`, `TimeBasedSummaryScreen`, `ScoreBasedSummaryScreen`, `DistanceSummaryScreen` |
  | 0xf345e0 (0xf34674) | `LeaderboardScreen` |

  Each one runs `[game+0x10d88]` vfunc `+0xa8`.

### 10.2 The mode's answer

`GameMode` vtable slot 22 (`+0xb0`) and slot 21 (`+0xa8`):

| Mode | vtable | `+0xb0` has replay | `+0xa8` start replay |
|---|---|---|---|
| `GameMode` (base) | 0x1e98168 | 0xb27674: `return 0` | 0xf1ae9c |
| `StandardRaceMode` | 0x1ea90f8 | **0xff5ff8**: recording `mode+0x238` (`RuleSet_Replay`), count 0x10276f8 > 25 | 0x103d8dc |
| `TimeTrialMode` | 0x1ea9bd0 | 0x104557c: 0 if `+0x5f4` set, else count (`+0x310`) > 25 | 0x104552c |
| `EliminationMode` | 0x1ea4508 | 0xffacf4 | 0xffab14 |
| **`P2PMultiplayerMode`** (OMP) | 0x1ea5818 | **0xb27674 (base): always 0** | **0x1005e98**: its own, the same code as `StandardRaceMode`'s |

- 0x10276f8 reads the first entry of the recorder list (`+0x20`) and
  returns its sample count (inferred: first car's samples). 25 samples
  at about 201 ms is about 5 s of race.
- So in OMP the bar always hides the button. The rest is in place:
  - the OMP mode records every car in `RuleSet_Replay` at
    **`mode+0x238`**, the same offset `StandardRaceMode` reads (§4);
  - it overrides "start replay" (0x1005e98);
  - `OnlineMultiplayerResultsTask` handles the tap.
  Only "has a replay" was left at the base answer.

### 10.3 What turning it on would take (idea only, not designed)

- The slot is the `R_AARCH64_RELATIVE` entry for **0x1ea58c8**
  (`P2PMultiplayerMode` vtable + 0xb0) in `.rela.dyn`, addend 0xb27674.
  Pointing it at 0xff5ff8 (`StandardRaceMode`'s check, same `+0x238`
  field) would make the button appear after an OMP race with a
  recording. One relocation addend; no code cave. Not in
  `tables/lib-patch-sites.csv`; `rr3_patch_sites.py find` not run.
- Open before any design:
  - whether the replay plays the other cars well (they are driven from
    relayed 12s, not local physics);
  - what a replay does to the OMP session in progress: results reply
    10532, rematch / Race Now from the results screen (#280), a
    disconnect or quitter during playback;
  - that `[game]+0x10d88` is the current game mode (inferred from the
    matching slots; the store was not found);
  - which element `+0x6f8` is (10.1);
  - the recording stops at about 10 min (3000 samples, §4), so a long
    race replays only its first part.

### 10.4 Not traced

- `[global]+0xdc == 1` and `game+0x11c78` (values 0x17 / 0x18) branches
  next to the button code (0xe79314, 0xf3fd00): they hide or relabel
  other pit-lane elements; not followed.
- What feature bit 62 is (it is on wherever career replays work).
