# Relative gaps: seconds between cars on track, iRacing-style (research, 2026-12-08)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1538, for the blue flag and rear indicator of #1519 (items 13, 19,
21). Web reading on iRacing and static reading of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`), on top of
[car-positions.md](car-positions.md), the Time Trial delta
([time-trial-delta-details.md](../docs/details/time-trial-delta-details.md))
and [omp-replays.md](omp-replays.md). Nothing here is tested in game.
"Inferred" marks a reading not traced to the end. No patch, no build.

`phys(i)` = `[car(i)+0x288]`, `R` = the OMP race-order rule set, as in
car-positions.md.

## Summary

| Q | Answer |
|---|---|
| 1. iRacing | Each car's lap position (`CarIdxLapDistPct`) is turned into an **estimated time into the lap** (`CarIdxEstTime`) through a time-vs-position profile for its class. Relative gap = `Est(B) − Est(A)`, wrapped by ± a lap time when the two are more than half a lap apart. A measured gap is not used. Overlays add class-lap scaling and fallbacks (§1) |
| 2. RR3 lap position | Smooth and in metres. Each node of the track's `centre_spline` stores its **distance from node 0 in 1/256 m** (node `+0x10`, summed at load, 3D). `phys+0x1c8` is the **fraction into the node, Q14** (0..16384). So distance into lap = `d[n] + (d[n+1] − d[n]) × sub / 16384`, and a 0..1 fraction = that / lap length (§2) |
| 3. Reference profile | The game has no profile outside Time Trial. The TT delta's method can be reused, but not its object (it is TT-only and about 100 KB). **Proposal:** one table per race, `T[node]` = race clock when the local car last entered the node (N × 4 bytes, allocated at race start). Gap of a car B behind = `T(A's node) − T(B's point)`: the time A itself took to drive from where B is now to where A is now. That is iRacing's method with the player's own most recent pass as the profile, and it needs no lap-1 reference for cars behind (§3) |
| 4. Server | Possible but worse. MP has every car's node and clock (msg 12, 200 ms), but no message MP can send carries numbers to the HUD: a new message type would need a lib parser patch anyway, and adds 200–400 ms. The phone already has everything (§4) |
| 5. Edge cases | Lap line: none (race clock, nodes wrap). Lap 1: nodes A has not passed yet fall back to distance ÷ speed. Lap-ahead cars, spun or stopped cars, hairpins, quitters: §5 |
| 6. Cost | Table: N × 4 bytes (about 3.5 KB at Nürburgring Sprint, 880 nodes; up to about 20 KB on the longest tracks, estimated) from `malloc`, pointer in the cave. Code: about 60–90 instructions (about 250–350 bytes) on top of radar + flag; per frame: one table write, plus about 15 instructions per car behind in range (§6) |
| 7. Replay check (#1561) | Read-only script over MP's replays on the box: item 13's gap for every car pair against the true time to reach the player's point, flicker, warning time, sample steps, 25 m range, start values. Tested on synthetic replays only; **box results pending** (§8) |

## 1. How iRacing computes relatives (web)

Sources are public. iRacing documents only the variable names; how it
builds `CarIdxEstTime` is third-party consensus.

**Variables** (SDK descriptions, from pyirsdk's
[vars.txt](https://github.com/kutu/pyirsdk/blob/master/vars.txt)):

| Variable | Description |
|---|---|
| `CarIdxLapDistPct` | "Percentage distance around lap by car index" |
| `CarIdxEstTime` | "Estimated time to reach current location on track, s" |
| `CarIdxF2Time` | "Race time behind leader or fastest lap time otherwise" (a timing-screen gap, not the on-track relative) |
| `CarIdxLap` / `CarIdxLapCompleted` | laps started / completed |
| `CarIdxTrackSurface` | −1 not in world, 0 off track, 1 pit stall, 2 approaching pits, 3 on track ([irsdkdocs](https://sajax.github.io/irsdkdocs/telemetry/caridxtracksurface.html)) |
| `CarClassEstLapTime` (session info, per driver) | the class's estimated lap; `CarIdxEstTime` runs from 0 to it ([SimHub #816](https://github.com/SHWotever/SimHub/issues/816)) |

**What the estimated time is.** A fixed time-vs-lap-position profile per
car class: a reference lap (iRacing records an average lap per track,
[sdk-gaming](https://sdk-gaming.co.uk/?p=19228)). `EstTime` follows slow
and fast sections, so a gap measured in seconds stays steady when the cars
brake into a corner, where metres shrink. The profile is a reference pace,
not the car's own: write-ups find the class lap a few % optimistic.

**Gap formula** (iRon,
[OverlayRelative.h](https://github.com/lespalt/iRon/blob/03f3270f30ae8d9a2f8ea08dc692307cc2b964d6/OverlayRelative.h)):

```
wrap = |pct(B) − pct(A)| > 0.5
gap  = Est(B) − Est(A)                     (no wrap)
gap  = Est(B) − Est(A) ± L                 (wrap; L = the player's class lap; lap delta ∓ 1)
```

Lap marking: `Lap(B) − Lap(A)` (iRacing's colours: red = a lap or more
ahead, blue = a lap or more behind, grey = pits). Cars not in the world
(`TrackSurface = −1`) or with lap < 0 are skipped.

**Refinements seen in overlays:**
- Multiclass: scale by the class lap ratio, e.g. `Est(B) × L(A)/L(B) − Est(A)`
  ([irdashies](https://github.com/tariknz/irdashies/blob/30897f7175116317e67c264010a37249d80a66f6/src/app/processors/RelativeGapProcessor.ts),
  [SimHub #816](https://github.com/SHWotever/SimHub/issues/816)).
- The behind car's own best lap as the profile, with the class lap as a
  fallback for the first laps (irdashies).
- **A measured gap first**: the time since the car ahead passed the same
  one of 1000 checkpoints; profile only as a fallback
  ([pitot](https://github.com/jinmiles/pitot/blob/fc91eaed31b4d6b53fa7354624a72a39b1391033/docs/relative.md)).

**Known weaknesses:** wrong under pacing and slow out laps (assumes
reference pace); jumps at pit entry, tows and the line; stopped cars give
errors of seconds; class estimates are a few % off real pace.

**Others.** rFactor 2 / LMU expose `mLapDist`, `mTimeIntoLap` ("estimated
time into lap") and `mEstimatedLapTime` ("used for 'time behind' and 'time
into lap'",
[InternalsPlugin.hpp](https://github.com/TheIronWolfModding/rF2SharedMemoryMapPlugin/blob/master/Include/InternalsPlugin.hpp)):
the same idea, a per-vehicle estimated lap. ACC exposes the spline
position per car and the player's `gapAheadMillis`/`gapBehindMillis`; its
formula is not public.

**What carries over to RR3:** a smooth lap position per car, a time
profile over it, a difference of two lookups, wrapped at the lap. The class
reference lap is the part RR3 does not have (§3).

## 2. RR3 lap position per car

### 2a. The track spline's nodes

- The centre spline is loaded by name (`"centre_spline"`, 0x3f5385) at
  0x100f908..0x100f938 into a `{nodes, count}` pair at track `+0x68`/`+0x70`.
  The car's copy is `phys+0x190` (nodes) / `phys+0x198` (count N, the
  value the ranking uses).
- **Node record: 0x5c bytes.**

  | Offset | Content |
  |---|---|
  | `+0x0`, `+0x4`, `+0x8` | x, y, z, i32, **1/16 m** (the tracker shifts them `<< 4` to the car's 1/256 m, 0x158657c) |
  | `+0x10` | **distance from node 0 along the spline, i32, 1/256 m** |
  | `+0x14` | u16 direction (2¹⁶ per turn; the tracker builds the node's forward axis from it) |
  | `+0x28`, `+0x5a` | other per-node data (0x1425a10, not needed here) |

- **`+0x10` is computed at load** by 0x1426088 (called at 0x100f944 right
  after the spline is loaded): for each node, the running sum of the 3D
  segment lengths `√(Δx² + Δy² + Δz²)` in metres (positions × 1/16), stored
  as `fcvtzs #8` (1/256 m). Node 0 = 0. The closing segment (N−1 → 0) is
  computed but its sum is not stored.
- **Lap length.** 0x1425a5c (track distance between two nodes, with an
  optional shortest-way wrap) takes the lap as `d[N−1] + d[N−1]/(N−2)`:
  the last node's distance plus one average segment. A patch can do the
  same, or add the true closing segment from the node positions once.
- **Node spacing** is not uniform by design (each node has its own
  distance); the live check on Nürburgring Sprint (880 nodes,
  omp-replays.md §8) gives about 4 m on average (inferred from the track
  length).

### 2b. The car's place inside its node

The car's spline tracker 0x158649c (from 0x1586310; callers include
0xc286a4, next to the remote-sample consumer, so it runs for remote cars
too, inferred) updates:

| Field | Content |
|---|---|
| `phys+0x1a8` | current node n |
| `phys+0x1b0`/`+0x1b4` | node n's forward axis, Q10 (sin/cos table >> 4) |
| `phys+0x1bc` | lateral offset from the node line |
| `phys+0x1c0` | projection of the car's leading point on the node's axis |
| **`phys+0x1c8`** | **fraction of the way from node n to node n+1, Q14** (0 = at n, 16384 = at n+1): `(proj(car − node n) << 4) / ((proj(node n+1 − node n)) >> 10)` at 0x1586830..0x15868d8 |

The car point it tracks is a corner of the car's box (`phys+0xed0`/`+0xed4`
added by the heading's sign, 0x15865f4..0x1586640), not the centre:
consistent for every car, so it cancels in a gap.

Two other readers confirm the Q14 fraction: the race reset at 0x102d6d4
rescales it with 2⁻¹⁴ and writes it back with `fcvtzs #14`, and the TT
delta (§3a) turns it into Q12.

### 2c. 0xd1464c (settles car-positions.md open point 2)

`(Δnode × 16 + Δsub >> 10) × 3.2812` = (Δnode + Δfraction) × 16 × 3.28.
It counts nodes, not metres (16 sixteenths per node, × feet per metre),
so it is only right for 1 m nodes. Its callers are feats (0xd172d0: a
`[x8+0x198/0x1a8/0x1c8]` distance for a feat), not anything the HUD needs.
Not to be reused.

### 2d. A smooth lap position per car

```
n    = [phys(i)+0x1a8]
f    = [phys(i)+0x1c8]                         ; Q14
D(i) = d[n] + ((d[n+1] − d[n]) × f >> 14)      ; 1/256 m into the lap (n+1 wraps to 0 with d = lap length)
pct  = D(i) / Lap                              ; if a 0..1 fraction is wanted
```

With `R+0x70[i]` (lap × N + node, smooth at the line in OMP) for the lap
count. That is RR3's `CarIdxLapDistPct`, in metres and exact to the
spline.

## 3. A reference time profile on the phone

### 3a. The Time Trial delta (the lead)

0x1024670 (from the TT HUD update 0x1043714):

```
t0 = times[n], t1 = times[n+1]        ; ghost recording +0x17708, ms per node (0x159c134)
f  = (sub << 9 & ~0xfff) / (8 << 8)   ; Q14 → Q12 (8.0 is a constant at 0x523720)
delta = (lapTime − t0) − ((t1 − t0) × f >> 12)
```

So it is exactly the iRacing lookup: a time per node, linear interpolation
by the fraction into the node, difference with the car's own clock. At the
last node it uses the ghost's lap time as t1.

**Can it be reused as is?** No:
- the recording object (constructor 0x159da94, callers 0x1024e64,
  0x1024edc, 0x1027508, 0x137e980) holds position samples up to `+0x17708`
  (over 96 KB) before the node-time vector; only the ghost rule set and one
  other owner create it, never OMP;
- its tick (0x159f504, from 0x10254ac and 0x1028088) writes a node only
  once per recording (the `best` v2 bug), which is wrong for a race that
  goes round many laps.

What is reusable is the **method** (time per node + Q14 fraction) and the
fact that the tracker fields it reads exist on every car.

### 3b. Options

| Option | Gap for B behind A | Verdict |
|---|---|---|
| **A. The player's own last pass** (`T[n]` = race clock when A last entered node n) | `T(A) − T(B's point)`: how long A took to drive from B's point to A's point | **recommended** (below) |
| B. Fixed profile from the lap length and one speed | (D(A) − D(B)) / v | wrong by the corner/straight mix: a car 3 s behind reads 1.5 s on a straight and 5 s in a hairpin. Only as the lap-1 fallback |
| C. Distance / the other car's speed | (D(A) − D(B)) / v(B) | noisy under braking (#1519 item 13). Fallback only, with a minimum speed |
| D. Each car's own table | `T_B(A's point)` | iRacing-like per car, but 43 tables; not needed for cars behind |
| E. EA's recorder | - | TT-only and too big (§3a) |

**Option A in detail.**
- One i32 table `T[0..N−1]`, race clock in ms (the race timing clock, or a
  frame-time sum kept by the patch).
- **Write:** each frame, when the local car's node n changes **forward**
  (n = prev + 1 mod N, or a forward jump of a few nodes), write the
  current clock to every node entered (fill skipped nodes with the same or
  an interpolated time). A backward move (spin, reversing) writes nothing.
  At 4 m per node and up to 100 m/s that is at most two nodes per frame at
  60 fps.
- **Read for a car B:** `T(p) = T[n] + ((T[n+1] − T[n]) × f >> 14)` at B's
  node and fraction; for A, `T[nA]` plus the same interpolation only if
  `T[nA+1]` is newer than `T[nA]` (it never is: A is still inside nA). So
  `T(A) = T[nA]` (entry time of A's current node; at most one node of
  error, about 0.05 s at speed).
- **Gap** `g = T[nA] − T(pB)`. Valid when `0 ≤ g < lap time`, and
  `T(pB)` is not the empty marker.

**Why this behaves like iRacing's estimate, and not like a split:**
- B approaching: `T(pB)` grows, g shrinks. ✓
- A slows or stops: `T[nA]` stays at A's entry time, so g does not grow
  while A stands still, and keeps shrinking as B comes on. ✓ (A
  "time since I was there", `now − T(pB)`, would grow here: that is the
  measured-split method pitot uses, and it is wrong for a stopped player.)
- The profile is A's pace on the very stretch between the two cars, a few
  seconds old: no lap-old reference, no class table, nothing to load.

**What it gets wrong:** it times B at A's pace. A faster class behind
covers the stretch quicker, so the real gap is shorter than g by about the
pace ratio (10 % pace difference: 3.0 s reads as about 3.3 s). Options:
- accept it and tune the start values (3 s, 1.5 s, 5 s / 1 s are start
  values anyway);
- scale by a class factor from the cave's class table (one byte per class,
  beside the colours of item 9), e.g. g × k[class B] / k[class A];
- scale by the two cars' best laps if the phone keeps remote best laps
  (msg 54 carries one; where the phone stores it was not traced).

**Cars ahead** (not needed for items 13/19/21): the same table gives
`segment(A → B) = Lap(A) − (T[nA] − T(pB))`, where `T(pB)` is from A's
previous lap and Lap(A) is A's last lap time.

## 4. Server option

MP relays msg 12 (x, y, node, velocity, the sender's synced clock) about
4.5 times a second per car (omp-replays.md §1.3), so it could run the same
table per car and work out every pair's gap.

Getting it to the phone is the problem. Messages MP may send on its own
(online-multiplayer.md, "What the game server can send"):
- `SERVER_MESSAGE` (32), two strings, a text pop-up (inferred): not for
  numbers a HUD hook reads;
- the rest are lobby, room and rewards messages;
- unknown types go to the lobby/race parser 0xbafca0; a new "gaps"
  message needs a lib patch to parse and store it.

| | Phone (option A) | Server |
|---|---|---|
| Lib work | table + lookup in the radar hook | a new message parser + store, and still the HUD hook |
| Server work | none | per-car tables, a new message, a new MP version |
| Latency | the frame (remote positions are what the screen shows, car-positions.md §2) | sample age (≤ 200 ms) + relay + send interval: 0.2–0.5 s, one way |
| Works without our MP | yes | no |

**Phone only.** The server route costs more on both sides and adds latency
to a 1.5 s blink threshold. It could still help validate: MP's logs have
every car's node and clock, so a script on the box can replay a race and
plot option A's gaps against true gaps (§7).

## 5. Edge cases

| Case | Behaviour with option A |
|---|---|
| **Lap line** | none: `T` is race clock, node indices wrap (n+1 of N−1 is 0, with `d[0] + Lap`). A car behind across the line reads node near N−1 while A is near 0: A passed it a few seconds ago, `T` holds that pass. The gap is right without any ± lap wrap |
| **Lap 1** | for a car behind, B's point is usually a node A already passed this race (since the start). Not on the grid: B's grid spot is behind A's, before A's first node writes (and behind the line). Empty marker (−1, like EA's recorder) → fallback C: `(D(A) − D(B)) / max(v(B), vmin)`, vmin about 20 m/s (start value). After a few seconds of racing every car behind is on recorded nodes |
| **A lap or more ahead** (lapping car behind on track) | the time table does not care about laps: B's point was passed by A within the last lap. The "a lap ahead" test stays `P(B) − P(A) > N/2` from `R+0x70` (car-positions.md §6); the gap comes from the table either way. A car more than a lap ahead: same |
| **B spun or stopped** | `T(pB)` stops growing, g grows as A drives on. Correct: B is no longer closing. Falls out of the 3 s window naturally |
| **A spun or stopped** | g stays and shrinks as B comes (§3b) |
| **A reverses** | no writes going backwards; `T[nA]` of the node A is back in is from earlier: g = time from B's point to there, still right |
| **Hairpin, two paths** | the lap position is the projection on the centre spline, so two cars on either side of a hairpin are far apart in D even when 20 m apart on the ground. The radar uses ground distance (correct for its job), the flag uses g (correct for its job). A car cutting the track can jump nodes (tracker searches forward); not a concern for a blue flag |
| **Pits** | RR3 OMP has no pit lane |
| **Quitters, empty spots, finished** | left out by the radar's own tests (`car+0x6cc`, finished, car-positions.md §5) before any lookup |
| **g out of range** | g < 0 (B's point is ahead of A's on this lap, i.e. B is not behind) or g ≥ the last lap time → not a car behind; skip |
| **Lap-ahead car passing far away** | "closing from behind" needs B behind on track; with g < 3 s it is |

## 6. Cost

**Memory.** N × 4 bytes. N = `phys(0)+0x198`. Nürburgring Sprint: 880
nodes, 3.5 KB. Longest tracks (estimated at the same ~4 m spacing): Le
Mans 13.6 km ≈ 3400 nodes, 13.6 KB; a Nordschleife layout ≈ 5000+ nodes,
20 KB. Too big for a cave or for EA's spare fields.
- `malloc(N × 4)` (`malloc@plt` is imported, 181 calls) on the first frame
  of an OMP race (pointer and N in an 8-byte cave word), filled with −1;
  `free` at race end, or keep it and re-allocate when N changes (one
  leak-free buffer per track, simplest).
- Alternative at quarter memory: one entry every 4 nodes, interpolated.
  Not worth the code for 20 KB.

**Code** (estimate, arm64):
- write: compare node with the last one (cave word), loop filling forward
  nodes: about 20 instructions;
- lookup per car: load n and f, two table loads, multiply, shift, subtract,
  range checks: about 15 instructions;
- distance fallback (lap 1): two `d[]` loads per car, a multiply and a
  divide: about 15;
- allocate/free and the empty marker: about 20.

About **60–90 instructions, 250–350 bytes**, on top of #1519's 900–1100
(radar + flag) or 1100–1350 (with the rear indicator). It needs the new
cave #1519 already calls for. Per frame: one write and up to 42 short
lookups, only for cars that pass the cheap tests first (behind,
not left out, faster class or a lap ahead): negligible next to the
ranking.

**The hook** stays the one #1519 picked (end of the ranking 0x10177e4,
`R` in x19): it has every car's phys, `R+0x70`, and runs every update.
The write must happen once per frame for the local car before the
lookups.

## 7. Open (to settle before a patch)

1. Which clock: the race timing object's clock (as the TT delta uses) or
   a frame-time sum kept by the patch. Either is fine for differences;
   the timing object needs a pointer from `R` (not traced).
2. Pace scaling (§3b): none, a per-class factor in the cave, or remote best
   laps (where the phone keeps msg 54's best lap per slot: not traced).
3. That the spline tracker runs for remote cars every frame (inferred from
   0xc286a4; the ranking reads `phys(i)+0x1a8` for every car, which
   supports it).
4. The true lap length (closing segment) vs EA's average-segment estimate
   (§2a); matters only for the lap-1 distance fallback.
5. ~~**Optional check on the box**~~ Script written (#1561, §8); box
   results pending.

## 8. Replay check of the blue flag gap (#1561, 2026-12-09)

Issue #1561, for #1519 items 13–14 and 19–21: run the blue flag logic over
real OMP races before a patch and choose the start values from data. The
script reads MP's replays (`data/replays/*/*.rpl.gz`,
[omp-replays.md](omp-replays.md), `docs/multiplayer.md` "Race replays")
and is **read-only**. It prints race counters, event ids and aggregates;
no names, member ids, race ids, IPs or addresses. **Status:** tested here
on synthetic replays only; the box run and the numbers are pending (§8d).

### 8a. Method

Every car is taken in turn as the player A, every other car as B.

| Step | How |
|---|---|
| Progress | `P = lap × N + node + fraction`. N = the highest node seen + 1. The lap is counted at node wraps; a car that starts behind the line starts at lap −1. Msg 12 has no fraction into the node, so the script projects the position on the track's node centres (the mean x/y of every sample at that node, pooled over all replays of the same event), like the game's tracker does with `phys+0x1c8` |
| Clock | the phone's own clock in msg 12 (ClockSync, Unix ms), minus the launch (61) |
| `T[node]` | from A's samples: every node A entered going forward, at a time interpolated between two samples, skipped nodes filled, backward moves not written (item 13). Each lookup uses the table as it stood at that moment |
| Gap | item 13 exactly: `T[nA] − T(B's point)`; counts when 0 ≤ gap < A's last lap. If B's node is still empty: lap-1 fallback, track distance ÷ max(vB, 20 m/s), metres per node from the cars' paths |
| B's place | twice: **interp** (B interpolated between samples, as if the phone tracked it every frame) and **held** (B's last sample, about 4.5 a second): the two cases of #1519 open question 5 |
| Truth | the time B actually takes to reach A's point at that moment, from B's later samples. Compared with the gap and with straight-line distance ÷ B's speed |
| Pass | B's place on track goes from just behind A to ahead and stays ahead for 1 s (checked every 0.2 s). Passes in the first 10 s are counted as `start` and not analysed (the grid) |
| Kind of pass | `lap`: B was more than half a lap ahead (P(B) − P(A) > N/2), the lap-ahead trigger; `class`: B's class number lower than A's (cars' classes from `data/rr3-omp-classes.json` by the race's start time; that file only holds the current and next week); `fast`: stand-in, B's best lap (msg 54) at least 2 % quicker; `other`: other overtakes; `unlap`: a lapped car passing back |
| Per pass | the 30 s before it (or since that pair's previous pass), every 50 ms: the flag at 2.0, 2.5, 3.0, 3.5 s and the blink at 1.0, 1.5 s, without and with 0.3 s hysteresis (off at threshold + 0.3); **warning** = time from the start of the last on-run to the pass; **flicker** = passes with more than one on-run; the gap just before the pass; when the 5 s fade would start; when B first comes within 15 / 25 / 40 m |

**Known limits of the check:**
- Phone clocks are synced (ClockSync) but not perfectly; an offset between
  two phones shifts the truth and the gap alike, but not the held/interp
  step sizes.
- The fraction from pooled node centres is an estimate. In-game, B's
  fraction is the tracker's.
- The truth needs B's later samples, so a pass just before a quit has
  none.
- "Faster class" is only found for races in the weeks the class file
  still holds. Older multiclass races count as `fast` or `other`.

### 8b. The script

Run on the box from the server folder. Arguments are optional: days back
(default 14), the replay folder, the class file.

```bash
cd /srv/rr3 && python3 - 14 <<'PY'
import bisect, glob, gzip, json, math, os, struct, sys, time
# Blue flag replay check (#1561, for #1519 items 13-14, 19-21). Read-only.
# Prints no names, member ids, race ids, IPs or addresses: race counters,
# event ids, slot numbers and aggregates only.
# Args: [days (default 14)] [replays folder] [class file]
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 14
FOLDER = sys.argv[2] if len(sys.argv) > 2 else 'data/replays'
CLASSES = sys.argv[3] if len(sys.argv) > 3 else 'data/rr3-omp-classes.json'
POS, REC = struct.Struct('<iihhhhhhhBQ'), struct.Struct('<BBI')
DT = 0.05            # simulated frame step, s
GRID = 0.2           # pass search step, s
WIN = 30.0           # look this far back before a pass, s
SKIP = 10.0          # passes in the first seconds of a race (grid) are left out, s
VMIN = 20.0          # lap-1 fallback minimum speed, m/s (item 13)
HOLD = 1.0           # a pass counts when B stays ahead this long, s
FAST = 0.02          # stand-in "faster car": best lap at least 2 % quicker

def q(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(p * len(v)))] if v else float('nan')

def read(path):
    raw = gzip.open(path).read()
    head, _, body = raw.partition(b'\n'); h = json.loads(head)
    size = {int(k): int(v) for k, v in h['sizes'].items()}
    recs, i = [], 0
    while i + 6 <= len(body):
        k, s, ms = REC.unpack_from(body, i); n = size.get(k)
        if n is None or i + 6 + n > len(body): break
        recs.append((k, s, ms, body[i + 6:i + 6 + n])); i += 6 + n
    return h, recs

def classes_of(h):
    try: ws = json.load(open(CLASSES)).get('windows') or []
    except (OSError, ValueError): return {}
    t = h.get('start', 0) / 1000
    w = next((w for w in ws if w.get('from', 0) <= t < w.get('until', 0)), None)
    if not w: return {}
    return {p['slot']: w['cars'].get(str(p.get('car')), 0) for p in h.get('players', [])}

class Car:
    """Samples on the phone's clock (s after the launch), unwrapped progress
    P = lap x N + node + fraction, x/y (m), speed (m/s). The fraction into
    the node (the game's phys+0x1c8, not in msg 12) is the projection on the
    track's node centres, learnt from every replay of the same event."""
    def __init__(s, smp, N, cen):
        s.t, s.p, s.x, s.y, s.v = [], [], [], [], []
        lap = -1 if smp[0][3] > N / 2 else 0; prev = None
        for t, x, y, node, v in smp:
            if prev is not None and node - prev < -N / 2: lap += 1
            elif prev is not None and node - prev > N / 2: lap -= 1
            prev = node
            fr = 0.5
            a, c, b = cen.get((node - 1) % N), cen.get(node), cen.get((node + 1) % N)
            if a and b and c:
                sx, sy = (b[0] - a[0]) / 2, (b[1] - a[1]) / 2; l2 = sx * sx + sy * sy
                if l2 > 0.01: fr = min(0.999, max(0.0, 0.5 + ((x - c[0]) * sx + (y - c[1]) * sy) / l2))
            s.t.append(t); s.p.append(lap * N + node + fr); s.x.append(x); s.y.append(y); s.v.append(v)
        s.end = s.t[-1]; s.best = None
    def idx(s, t): return bisect.bisect_right(s.t, t) - 1
    def at(s, t, held=False):
        """(progress, x, y, speed) at t: interpolated, or the last sample (held)."""
        i = s.idx(t)
        if i < 0: i = 0
        if held or i + 1 >= len(s.t): return s.p[i], s.x[i], s.y[i], s.v[i]
        f = (t - s.t[i]) / (s.t[i + 1] - s.t[i])
        L = lambda a: a[i] + (a[i + 1] - a[i]) * f
        return L(s.p), L(s.x), L(s.y), s.v[i]
    def reach(s, target, t):
        """First time >= t the car's progress reaches target, or None."""
        i = max(s.idx(t), 0)
        while i + 1 < len(s.t):
            if s.p[i + 1] >= target and s.t[i + 1] >= t:
                a, b = s.p[i], s.p[i + 1]
                return max(t, s.t[i] + (s.t[i + 1] - s.t[i]) * ((target - a) / (b - a) if b > a else 1))
            i += 1
        return None

class Table:
    """#1519 item 13's T[node]: every time A entered a node going forward
    (interpolated between samples; skipped nodes filled), looked up as it
    stood at time t."""
    def __init__(s, car, N):
        s.N, s.e = N, [[] for _ in range(N)]
        for i in range(1, len(car.t)):
            p0, p1, t0, t1 = car.p[i - 1], car.p[i], car.t[i - 1], car.t[i]
            if not 0 < p1 - p0 < N / 2: continue          # backwards or a glitch: no write
            for k in range(math.floor(p0) + 1, math.floor(p1) + 1):
                s.e[k % N].append(t0 + (k - p0) / (p1 - p0) * (t1 - t0))
    def T(s, n, t):
        l = s.e[n % s.N]; i = bisect.bisect_right(l, t) - 1
        return l[i] if i >= 0 else -1
    def lap(s, t):
        l = s.e[0]; i = bisect.bisect_right(l, t) - 1
        return l[i] - l[i - 1] if i >= 1 else None

def gap(A, TA, B, t, N, mpn, held):
    """(gap s or None, used fallback, straight m, B speed): item 13's gap of B behind A at t."""
    pa, xa, ya, _ = A.at(t); pb, xb, yb, vb = B.at(t, held)
    nA, nB = math.floor(pa), math.floor(pb); f = pb - nB
    ta, t0, t1 = TA.T(nA, t), TA.T(nB, t), TA.T(nB + 1, t)
    d = math.hypot(xb - xa, yb - ya)
    if t0 < 0:                                              # lap-1 fallback
        r = (pa - pb) % N
        return (r * mpn / max(vb, VMIN) if r < N / 2 else None), True, d, vb
    if t1 < t0: t1 = t0
    g = ta - (t0 + (t1 - t0) * f)
    lap = TA.lap(t)
    return (g if 0 <= g and (lap is None or g < lap) else None), False, d, vb

def runs(gs, on, off):
    """Flag on-runs over a gap series (None = no trigger); hysteresis: on below on, off at off or more."""
    state, starts = False, []
    for i, g in enumerate(gs):
        if not state and g is not None and g < on: state = True; starts.append(i)
        elif state and (g is None or g >= off): state = False
    return starts, state

S = {}   # category -> list of pass dicts
acc = {}  # (method, bin) -> errors
steps = {'interp': [], 'held': []}
cutoff = time.time() - DAYS * 86400
files = sorted(f for f in glob.glob(os.path.join(FOLDER, '*', '*.rpl.gz')) if os.path.getmtime(f) >= cutoff)
def parse(path):
    h, recs = read(path)
    t0 = next((struct.unpack_from('<Q', b, 1)[0] for k, s, ms, b in recs if k == 61 and len(b) >= 9), h.get('start', 0))
    smp, best, gone = {}, {}, {}
    for k, s, ms, b in recs:
        if k == 12 and len(b) == POS.size:
            x, y, node, vx, vy, *_r, clk = POS.unpack(b)
            smp.setdefault(s, {})[clk] = ((clk - t0) / 1000, x / 256, y / 256, node, math.hypot(vx, vy) / 256)
        elif k == 54 and len(b) >= 6:
            bl = struct.unpack_from('<hI', b)[1]
            if bl: best[s] = bl
        elif k in (14, 15, 35):
            gone.setdefault(s, ms / 1000)   # MP's clock; close enough to cut the car off
    smp = {s: [d[c] for c in sorted(d)] for s, d in smp.items() if len(d) >= 50}
    N = max((r[3] for v in smp.values() for r in v), default=0) + 1
    return h, smp, best, gone, N

acc_c = {}   # (event, N) -> {node: [sum x, sum y, count]}: node centres per track
for path in files:
    try: h, smp, best, gone, N = parse(path)
    except Exception: continue
    d = acc_c.setdefault((h.get('event'), N), {})
    for v in smp.values():
        for t, x, y, node, sp in v:
            if sp > 5: c = d.setdefault(node, [0.0, 0.0, 0]); c[0] += x; c[1] += y; c[2] += 1
cens = {k: {n: (c[0] / c[2], c[1] / c[2]) for n, c in d.items()} for k, d in acc_c.items()}

races = multi = 0; total = {}
for path in files:
    try: h, smp, best, gone, N = parse(path)
    except Exception: continue
    if len(smp) < 2: continue
    if N < 50: continue
    cars = {s: Car(v, N, cens.get((h.get('event'), N), {})) for s, v in smp.items()}
    for s, c in cars.items():
        c.best = best.get(s)
        if s in gone: c.end = min(c.end, gone[s])
    dist = prog = 0.0
    for c in cars.values():
        for i in range(1, len(c.t)):
            dp = c.p[i] - c.p[i - 1]
            if 0 < dp < N / 4: dist += math.hypot(c.x[i] - c.x[i - 1], c.y[i] - c.y[i - 1]); prog += dp
    mpn = dist / prog if prog else 4.0
    cls = classes_of(h); races += 1
    tabs = {s: Table(c, N) for s, c in cars.items()}
    count = {}
    for a, A in cars.items():
        for b, B in cars.items():
            if a == b: continue
            lo, hi = max(A.t[0], B.t[0]), min(A.end, B.end)
            prev, last_pass, t = None, lo, lo
            while t <= hi:
                rel = B.at(t)[0] - A.at(t)[0]; r = (rel + N / 2) % N - N / 2
                if (prev is not None and prev[1] < 0 <= r and prev[1] > -N / 4 and t + HOLD <= hi
                        and all(0 < (B.at(t + k * HOLD / 4)[0] - A.at(t + k * HOLD / 4)[0] + N / 2) % N - N / 2 < N / 4
                                for k in (1, 2, 3, 4))):
                    rp = prev[0]
                    if t < SKIP: cat = 'start'
                    elif rp > N / 2: cat = 'lap'
                    elif rp < -N / 2: cat = 'unlap'
                    elif cls.get(a) and cls.get(b) and cls[b] < cls[a]: cat = 'class'
                    elif A.best and B.best and B.best < A.best * (1 - FAST): cat = 'fast'
                    else: cat = 'other'
                    count[cat] = count.get(cat, 0) + 1; total[cat] = total.get(cat, 0) + 1
                    if cat == 'start': prev = (rel, r); t += GRID; continue
                    tp = t - GRID + GRID * (-prev[1]) / (r - prev[1])
                    w0 = max(last_pass, tp - WIN); last_pass = tp
                    ts = [tp - DT * k for k in range(int((tp - w0) / DT), 0, -1)]
                    P = {'held': [], 'interp': []}
                    for mode in P:
                        for u in ts:
                            g, fb, d, vb = gap(A, tabs[a], B, u, N, mpn, mode == 'held')
                            P[mode].append(g)
                            if mode == 'held': continue
                            pa = A.at(u)[0]; pb = B.at(u)[0]
                            target = pa - math.floor((pa - pb) / N) * N   # A's point, ahead of B
                            tr = B.reach(target, u)
                            if tr is None: continue
                            truth = tr - u
                            if truth >= 5: continue
                            bn = '0-1.5' if truth < 1.5 else '1.5-3' if truth < 3 else '3-5'
                            for m, e in (('gap fallback' if fb else 'gap', None if g is None else g - truth),
                                         ('straight/v', d / max(vb, 1) - truth)):
                                if e is not None: acc.setdefault((m, bn), []).append(e)
                    for mode, gs in P.items():
                        steps[mode] += [abs(y - x) for x, y in zip(gs, gs[1:]) if x is not None and y is not None and y != x and x < 5]
                    gs = P['interp']; rec = {'gs': gs, 'held': P['held'], 'dt': [tp - u for u in ts]}
                    rec['d'] = [gap(A, tabs[a], B, u, N, mpn, False)[2] for u in ts]
                    S.setdefault(cat, []).append(rec)
                prev = (rel, r); t += GRID
    multi += len(set(cls.values()) - {0}) > 1
    if not (count.keys() & {'lap', 'class'}): continue
    print(f'race {races}: event {h.get("event")} | nodes {N} (~{mpn:.1f} m each) | cars {len(cars)}'
          f' | classes {"yes" if len(set(cls.values()) - {0}) > 1 else "no"} | passes ' +
          ', '.join(f'{k} {v}' for k, v in sorted(count.items())))

print(f'\n{races} races ({multi} multiclass), {len(files)} files in the last {DAYS:g} days | passes: ' +
      ', '.join(f'{k} {v}' for k, v in sorted(total.items())) + f' (start = first {SKIP:g} s, not analysed)')
print('\nGap accuracy against the true time for B to reach A\'s point (error s: median, p10, p90, n)')
for (m, bn), e in sorted(acc.items()):
    print(f'  {m:13s} truth {bn:6s}: {q(e, .5):+.2f} {q(e, .1):+.2f} {q(e, .9):+.2f}  n={len(e)}')
print('\nSteps of the gap, g < 5 s (s: median, p90, max)')
for m, v in steps.items():
    print(f'  {m:6s}: {q(v, .5):.3f} {q(v, .9):.3f} {max(v) if v else 0:.3f}  n={len(v)}')

def flag_table(recs, label):
    print(f'\n{label}: {len(recs)} passes')
    if not recs: return
    for mode, ons, hys in (('interp', (2.0, 2.5, 3.0, 3.5, 1.0, 1.5), (0.0, 0.3)), ('held', (3.0, 1.5), (0.0, 0.3))):
        for on in ons:
            for hy in hys:
                warn, flick, miss = [], 0, 0
                for r in recs:
                    gs = r['gs'] if mode == 'interp' else r['held']
                    st, holds = runs(gs, on, on + hy)
                    if not st or not holds: miss += 1; continue
                    warn.append(r['dt'][st[-1]]); flick += len(st) > 1
                print(f'  {mode:6s} at {on:.1f} s, hysteresis {hy:.1f}: warning median {q(warn, .5):5.2f} s'
                      f' (p10 {q(warn, .1):5.2f}) | flicker {100 * flick / len(recs):4.0f} % | not on at the pass {miss}')
    last = [r['gs'][-1] for r in recs if r['gs'] and r['gs'][-1] is not None]
    print(f'  gap just before the pass: median {q(last, .5):.2f} s, p90 {q(last, .9):.2f} s')
    fade = [next((r['dt'][i] for i, g in enumerate(r['gs']) if g is not None and g < 5), None) for r in recs]
    fade = [x for x in fade if x is not None]
    print(f'  5 s fade starts before the pass: median {q(fade, .5):.1f} s, p10 {q(fade, .1):.1f} s')
    for R in (15, 25, 40):
        inr = [next((r['dt'][i] for i, d in enumerate(r['d']) if d < R), None) for r in recs]
        inr = [x for x in inr if x is not None]
        print(f'  within {R} m before the pass: {100 * len(inr) / len(recs):.0f} %, first at median {q(inr, .5):.1f} s')

for cat in ('lap', 'class', 'fast', 'other', 'unlap'):
    flag_table(S.get(cat, []), {'lap': 'A lap ahead', 'class': 'Faster class (lower number)', 'fast': 'Stand-in: car >= 2 % faster',
                                'other': 'Other overtakes', 'unlap': 'Lapped car passing back'}[cat])
PY
```

### 8c. Synthetic test (here, not real data)

The script was run on three generated replays:
- an oval of 880 nodes (about 4 m each) with speed varying around the lap;
- cars 3–28 % apart, samples every 208/224 ms, 3 % lost;
- one race with classes (class 1 starting behind class 2).

It found:
- the lapping passes;
- with the 10 s start rule off, the four class passes and the two
  faster-car passes. Six start passes are counted, not analysed.

On the car 28 % faster, the gap read long by the pace ratio: +0.7 s at a
true 1.5–3 s, +1.4 s at 3–5 s. That is the pace effect #1519 item 13
accepts. These numbers only check the script; they are not results.

### 8d. Results from the box

Pending: Tom runs §8b and pastes the output; the numbers and the
recommended start values go here and in #1561.

## Sources (web)

- pyirsdk vars.txt (SDK variable descriptions): https://github.com/kutu/pyirsdk/blob/master/vars.txt
- irsdkdocs, CarIdxTrackSurface: https://sajax.github.io/irsdkdocs/telemetry/caridxtracksurface.html
- SimHub issue #816 (CarClassEstLapTime, EstTime): https://github.com/SHWotever/SimHub/issues/816
- sdk-gaming on iRacing relatives: https://sdk-gaming.co.uk/?p=19228
- iRon OverlayRelative.h: https://github.com/lespalt/iRon/blob/03f3270f30ae8d9a2f8ea08dc692307cc2b964d6/OverlayRelative.h
- irdashies RelativeGapProcessor.ts: https://github.com/tariknz/irdashies/blob/30897f7175116317e67c264010a37249d80a66f6/src/app/processors/RelativeGapProcessor.ts
- pitot relative.md: https://github.com/jinmiles/pitot/blob/fc91eaed31b4d6b53fa7354624a72a39b1391033/docs/relative.md
- iracing-standings-overlay RELATIVE.md: https://github.com/pablooooof/iracing-standings-overlay/blob/386e03af8ed5d2ce81a81ba2c30965d78a40649a/docs/RELATIVE.md
- rah-iracing-overlay relative-ai-fix.md: https://github.com/RaulArcos/rah-iracing-overlay/blob/2168ee8e203f42ca79cfe3e9f1e12bb70e78f80c/docs/relative-ai-fix.md
- rFactor 2 InternalsPlugin.hpp: https://github.com/TheIronWolfModding/rF2SharedMemoryMapPlugin/blob/master/Include/InternalsPlugin.hpp
- ACC shared memory (Race-Element): https://github.com/RiddleTime/Race-Element/blob/46d5c699d28b55b04551451cffb874f09c57ebf7/Race_Element.SharedMemory/ACCSharedMemory.cs
