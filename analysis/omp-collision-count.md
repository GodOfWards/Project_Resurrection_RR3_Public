# OMP: counting car-to-car collisions per member id (research, 2026-12-01)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1309. Tom (2026-12-01): "Do we have a way to detect collisions
between cars and count them per member ID?"

**Decided (Tom, 2026-12-01):** the count is for flagging griefers, and
route 1 was chosen. It is built as `tools/rr3_omp_contact_report.py`
v1.0 (PR #1312, docs [../docs/omp-contact-report.md](../docs/omp-contact-report.md)).

**Update (2026-12-13):** v1.1's hits were labelled on real contact
races. About a quarter are real; a real hit shows as a push on the
struck car, and ghost races have none. Section 6.

**Method:** this note builds on [omp-contact.md](omp-contact.md),
[omp-penalties.md](omp-penalties.md) and [omp-replays.md](omp-replays.md),
plus a static check of the car-vs-car response in the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing was tested in game.
"Inferred" marks code that wasn't followed to the end.

## Short answer

**Nothing counts collisions per member today.** There are two routes, and
neither is built:

1. **Server, from the replays (no build):** MP already records every
   public OMP race with each car's position and velocity and the slot →
   member id map. A script can flag close approaches and probable hits per
   member, including for races already recorded.
2. **Phone, by lib patch:** the car-vs-car hit code knows both cars, so a
   patch can count the local car's hits per opponent and report them. This
   needs a build.

**Caveat for both:** in OMP today every connected opponent is a ghost
(collision mode 6), so **car-to-car hits don't happen**. A count only
means "contact" once `omp-contact@v2` (#471, untested) is on for a match.
Before that, route 1 can only count overlaps of ghost cars.

## 1. What the phone knows about a hit

**The car-vs-car response calls car damage once for each car, with the
other car.** In the pair response (around 0x15975e4..0x159770c, the same
function as the OMP force scale at 0x1597618):

| Address | Call | x0 (damaged car) | w1 | x3 (other car) | s0 |
|---|---|---|---|---|---|
| 0x15976c0 | `bl 0xc2ba64` | x19 | w22 | **x20** | 0.0 |
| 0x1597708 | `bl 0xc2ba64` | x20 | w22 | **x19** | 0.0 |

- w22 is the damage after the OMP force scale (45%, `onlinemp.dat`
  `car_collision_force_percentage`; scaled only in game mode 0x18 and when
  one car has `+0x690` set, 0x1597618..0x1597660).
- **Both calls are skipped when w22 < 1** (0x1597664 `cmp w22, #1;
  b.lt 0x159770c`). A hit too soft to do damage is not reported. Whether
  w22 is 0 in events with damage off was not traced.
- The wall path (0x159079c) calls the same function with x3 = null.
- 0x1590f84 (a third caller) was not read.

**Where the other car gets lost.** Car damage 0xc2ba64 notifies the car's
listeners with the payload `{a, damage, s0}` (a = 1 for a car hit). The
`GameModeHelper` passes on the **damaged** car's index, `a` and the damage
to the game mode's slot 0x150 (omp-penalties.md, "Wall hit or car hit").
The other car is not in the payload. So a patch that wants "who hit
whom" has to hook 0xc2ba64 itself (x0 and x3 are both cars there) or the
two calls above (x19 and x20).

**From a car to a member id** (all traced before):
- car index = (car − `[game+0x5508]`) / 0xaa0;
- the car index → roster slot map: online-multiplayer.md, "From a car index
  to its roster slot";
- slot → member id: the roster that MP sends (msg 6, unique id, flag bit 9),
  which MP and the replay header already hold.

**What each phone sees.** Each phone resolves contact with its own copy of
the other cars, shown a little in the past (omp-contact.md, step 2). With
`omp-contact@v2`, the pair loop also checks pairs of two remote cars
(both mode 0), so a phone can "see" B hit C. A count should only take hits
where one car is the phone's own (car index 0, inferred). Phones A and B
both report the same A–B hit, and they can disagree about whether it
happened.

## 2. What the server already has

From omp-replays.md and `tools/rr3_mp_server.py` (v0.33 and later):

- **Replays:** every public OMP race (not invite or selector rooms) goes to
  `data/replays/YYYY-MM-DD/<race id>.rpl.gz` and is kept 14 days. A JSON
  header holds the players (slot, **member id**, name, car). Then there is
  one record per relayed 12, 14, 15, 35, 54 and 57, with the slot and the
  ms since the start.
- **`GAME_POS_UPDATE` (12)** from each phone for its own car, about every
  200 ms:
  - x and y in 1/256 m;
  - velocity x and y in 1/256 m/s;
  - heading in whole degrees;
  - spline node;
  - brake and throttle bits;
  - the sender's synchronized clock (ms).
- **Msg 57 `GAME_PLAYER_PENALISED`** (on/off byte) is already in the
  replays per slot. It marks the start and end of a timed OMP penalty: a
  wall or object hit, or a corner cut. It is **never** a car hit, because
  car hits can't start the OMP penalty (omp-penalties.md). CC v6.40's
  `OMP_DamagePenaltyThreshold` removes the wall part. So 57 is no help for
  car contact.

Nothing in the stream says "hit". A server can only infer one.

## 3. Route 1: detection from the replays (sketch)

For each race file:

1. Build each slot's track: (sender clock, x, y, vx, vy, heading).
2. Bring every car to a common clock, for example every 50 ms:
   - interpolate between two samples;
   - or extrapolate with the velocity for up to one sample gap.
3. **Close approach:** for each pair of cars, check the distance at each
   step. Use a box (car length along the heading, car width across) or a
   simple radius. The car size isn't in the replay. The lib has it per car
   (`[car+0x288]+0xed0/+0xed4`, omp-contact.md step 1), but that wasn't
   read from data. Take about 4.5 m × 2 m to start.
4. **Probable hit** (only meaningful with contact on): a close approach,
   plus an abrupt change in at least one car's velocity across the next
   samples that braking or a corner doesn't explain. One option: a
   sideways Δv over a threshold, or the brake bit off while the speed drops.
5. Count per member id: hits given and taken by pair. The one that hit
   from behind can be inferred from the relative velocity along the
   heading.

**Limits:**
- Samples are about 5 per second, so about 10 m apart at 180 km/h. A
  short scrape can fall between two samples. Interpolation helps but
  doesn't recover it.
- Each phone sends its own view of its own car. In a contact race, the car
  that is behind on the network "wins" (online-multiplayer.md). A hit seen
  only on one phone shows up as a Δv on that phone's car only.
- Ghost races (today): close approaches are common and harmless, because
  cars pass through each other. The count would mean "drove through
  another car", not "hit".
- The x/y only: no height, so a bridge or flyover crossing gives a false
  approach (inferred: rare on RR3 tracks).

**Cost:** a read-only script over files that already exist. No MP or CC
change and no build. It can run on the box like the other log reports.
It can't be checked without a replay of a contact race.

## 4. Route 2: a lib patch (sketch, not designed)

- **Hook:** 0xc2ba64's entry, or the two calls at 0x15976c0 and
  0x1597708 (`rr3_patch_sites.py find` before design).
- **Gate:** OMP (`[game+0x10c78]` = 0x18), x3 ≠ null, and x0 or x3 is
  the local car.
- **Count:** a 43-entry table (one per car index) of hits, and optionally
  the summed damage, in a cave or in a free field of the OMP object.
- **Report:** one of these:
  - a new MP message at each hit (MP then counts it and records it in the
    replay);
  - the totals in the race result to CC (needs a free field in the
    FinishedMatch report, not checked).
- **Trust:** the phone's word. A modded phone can leave out its own hits.
  Route 1 doesn't trust the hit itself, only the positions (which a
  modded phone can also fake).
- Needs a build, a `tables/lib-patch-sites.csv` entry, and contact
  (`omp-contact@v2`) in the same build to have anything to count.

## 5. Recommendation

Start with **route 1** if the goal is griefing flags or stats. It costs
nothing in the game and can be tuned on real replays. Use route 2 only if
route 1 turns out too noisy once contact races exist. Either way, the
count only means "collision" in races with contact on.

## 6. Hit labelling: what v1.1 counts (2026-12-13)

Data: `rr3_omp_contact_report.py` v1.1 `--json` for 2026-12-01 and
2026-12-08 (run on the box by Tom), and the races from the site's replay
API (`/prr/api/replay/<id>`: per car t, x, y, heading, speed, node,
brake/throttle bits, about 5 samples a second). Read from the telemetry;
no replay was watched. Scripts were one-off (not in the repo); every rule
is below, so the numbers can be redone.

**Report totals.** 12-01: 1173 races, 491 contact, 1390 hits, median
0.825 hits given per contact race (members with 5+ races). 12-08: 1424
races, 622 contact, 3917 hits, median 1.385.

### 6.1 Sample

24 hits, picked at random (seed 1309): from 12-01, 14 given by members
within 0.2 of the median and 4 by the 6 highest members; from 12-08, 4
and 2 the same way. For each, both cars from 0.8 s before the report's
time to 1.0 s after, every 100 ms: the gap between the two cars' boxes
at true size (4.5 × 2.0 m, no margin), the speed, the heading, the
brake bit, and any other car within 10 m.

| Label | Hits | Examples (race id, replay time) |
|---|---|---|
| Near-miss: the boxes never touch at true size (closest 0.2–1.0 m); the 0.5 m margin makes the approach, a corner makes the "dv" | 8 | 20261201-151706-73 0:43.1, 20261201-200158-92 4:54.4, 20261208-234649-179 1:12.9 |
| Overlap with no reaction in either car | 9 | 20261201-014513-162 0:34.0 (boxes fully overlapped for 0.5 s), 20261201-203748-126 0:36.6 (40 km/h faster car through the other), 20261208-121508-1076 2:05.5 |
| Light contact (overlap, small yaw or speed change) | 3 | 20261201-212611-171 1:04.3, 20261201-162734-158 3:27.9 |
| Clear push (speed gain of 12–25 km/h in one sample, or a sudden yaw) | 3 | 20261201-234243-306 0:21.1, 20261201-152405-81 0:13.2, 20261208-125839-1113 2:23.6 |
| Wrong pair: a third car is closer at the moment | 1 | 20261208-044344-747 0:11.8 |

About 6 of 24 (a quarter) look like real contact, so the 0.8–1.4 hits
per race are closer to 0.2–0.35 real ones.

### 6.2 What a real hit looks like in a replay

- **The struck car is pushed.** Its speed jumps by more than an engine
  can give (example: 20261201-162734-158 at 1:29.9, a car rammed from
  behind goes from 80 to 139 km/h in 0.4 s), or its heading jolts.
- **Often only that car reacts.** Each phone simulates its own car and
  sees the others a little late (section 3, "Limits"). On the striker's
  phone the other car may not be where the replay shows it, so the
  striker drives on unchanged and the replay shows the two cars
  overlapping. The same delay gives most of the "overlap, no reaction"
  cases above.
- **v1.1 doesn't look for the push.** Its hit test checks a sideways
  change and a speed **drop**. A rear hit mostly shows as a speed **gain**
  of the car in front. The sideways check fires in corners, because a
  steady turn exceeds 3 m/s against the half-window trend.

### 6.3 Contact vs ghost races (the control)

Pushes = a speed gain of 12 km/h or more between two samples at most
260 ms apart (about 1.7 g or more), above 40 km/h, at least 2 s after the
start. "Touching" = another car's box within 0.3 m (true size) in the
0.4 s before.

| | Contact races | Ghost races |
|---|---|---|
| Races | 23 (the sample's) | 20 (random 12-08 races with 4+ cars, not contact, not unknown) |
| Time two cars were touching | 648 pair-seconds | 562 pair-seconds |
| Pushes, another car touching | 100 | 0 |
| Pushes, another car within 10 m | 30 | 0 |
| Pushes, nobody near | 8 | 0 |

The ghost list is the box's 12-08 replay files minus the races with hits
in the report and the unknown ones, so up to about 87 contact races
without any hit were in the pool; none of that changes a 138 to 0 split.
Contact races were picked for having hits, but the touching time is
about the same in both sets.

**Conclusions (from replays, not an in-game test):**
- Car contact works in OMP contact races (`omp-contact@v2`, CC
  `--omp-contact-build 58`): cars overlap about as long in ghost races,
  and there they never push each other.
- The push is the hit signal. Overlap alone isn't: most overlaps in
  contact races have no reaction.

### 6.4 Proposed hit test for v1.2 (not decided)

1. Overlap (true size plus a small allowance for the delay) only marks a
   moment to check.
2. A hit needs a reaction in at least one of the two cars: an
   unexplained speed gain or drop, or a jolt in the turning rate (a
   change of yaw rate, not a steady turn).
3. Blame: the pushed car is the one hit; the other car, if it was
   closing, did it. The Safety Rating (#1323) gives both the incident.
4. Heavy or light from the size of the push; a first guess is 15 km/h,
   to be set on labelled hits.

## Open

- Car size per car, from data (the source of `[car+0x288]+0xed0/+0xed4`).
- Whether w22 ≥ 1 in OMP events with damage off (the gate at 0x1597668).
- The third caller of car damage, 0x1590f84.
- ~~A replay of a contact race and one of a ghost race, to check how many
  false positives route 1 gives.~~ Done, section 6.
- An in-game look at 2–3 of section 6's pushes on the replay page, to
  confirm the reading.
