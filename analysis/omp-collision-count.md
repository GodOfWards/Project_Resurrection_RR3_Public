# OMP: counting car-to-car collisions per member id (research, 2026-12-01)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1309. Tom (2026-12-01): "Do we have a way to detect collisions
between cars and count them per member ID?"

**Decided (Tom, 2026-12-01):** the count is for flagging griefers, and
route 1 was chosen. It is built as `tools/rr3_omp_contact_report.py`
v1.0 (PR #1312, docs [../docs/omp-contact-report.md](../docs/omp-contact-report.md)).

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

## Open

- Car size per car, from data (the source of `[car+0x288]+0xed0/+0xed4`).
- Whether w22 ≥ 1 in OMP events with damage off (the gate at 0x1597668).
- The third caller of car damage, 0x1590f84.
- A replay of a contact race (none yet) and one of a ghost race, to check
  how many false positives route 1 gives.
