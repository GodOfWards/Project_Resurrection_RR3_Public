# OMP contact report: likely griefers from the race replays (details)

Summary: [../omp-contact-report.md](../omp-contact-report.md). Issue #1309
(purpose: flagging griefers; route 1, a script over MP's replays, no
build). Research: `analysis/omp-collision-count.md`. Tool:
`tools/rr3_omp_contact_report.py` v1.2; check:
`tools/tests/rr3_omp_contact_report_test.py`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

v1.2's thresholds were set on 20 ghost and 23 contact races from the
site's replay page (`analysis/omp-collision-count.md` section 6) and
decided by Tom (2026-12-13, #1309 spec); they are options. v1.2 has not
run on the box yet.

## 1. Input: MP's race files

Written by `rr3_mp_server.py` (v0.33 and later, class `Replays`) for every
public OMP race, in `--replays` (default `data/replays`):
`YYYY-MM-DD/<race id>.rpl.gz` (UTC day of the start), kept 14 days. The
tool reads only closed races (`.rpl.gz`; a `.rpl.part` named on the
command line is read as plain).

- **Header:** one JSON line: `format` 1, `id`, `event`, `league`, `start`
  (Unix ms), `players` (`slot`, `member`, `name`, `car`), `sizes` (body
  size per record kind).
- **Records:** `<BBI` kind, slot, ms since MP's start; then the message
  body without its type byte, `sizes[kind]` bytes. Parsing stops at an
  unknown kind or a cut-off end (as `rr3_cc_server.py`'s `ReplayIndex.read`).
- **Launch:** kind 61 (slot 0xFF), body `u8 1, u64 launch ms`. Times in
  the report are ms after the launch (MP's start if there is none).
  Positions before the launch are not used.
- **Position:** kind 12 (`GAME_POS_UPDATE`), 31 bytes, little-endian
  (`analysis/omp-replays.md` 1.3 and 8), struct `<iihhhhhhhBQ`:

| Offset | Type | Use | Unit |
|---|---|---|---|
| 0 | i32 | x | 1/256 m (read signed, as CC does: tracks have negative x/y) |
| 4 | i32 | y | 1/256 m |
| 8 | i16 | spline node | road direction (section 4) |
| 10 | i16 | velocity x | 1/256 m/s |
| 12 | i16 | velocity y | 1/256 m/s |
| 14 | i16 | heading | whole degrees, unwrapped (sign and zero: section 2) |
| 16..21 | 3 × i16 | not used | |
| 22 | u8 | flags | bit 0 brake, bit 1 throttle |
| 23 | u64 | sender's clock | ms (synchronized; Unix ms on our server) |

Each car's samples are sorted by the sender's clock (packets can arrive
out of order) and one is kept per clock value. The member of a slot comes
from the header; a slot without a member id is a guest.

## 1b. Contact or ghost: CC's race records (v1.1)

v1.0 had no way to tell contact races from ghost races. On its first live
run (2026-12-01, CC v6.90 / MP v0.53) it read 854 replays; CC's results
file had 881 races started that day, 365 of them with `"contact": true`.
Everything was labelled ghost, and every member with 5+ races was
flagged: in ghost races a "hit" is an overlap plus any velocity change
(kerbs, walls, lag), typically 3–5 "given" per race against a 0.5
threshold.

**The ids don't match.** A replay's `id` is MP's own
(`YYYYMMDD-HHMMSS-<seq>`, `Replays.start`); a record's `id`/`match` is the
match id the phones got. So the tool matches as CC's replay page does
(`ReplayIndex.record_for` / `record_for`, `rr3_cc_server.py`):

- `--results` (default `data/rr3-omp-results.jsonl` next to the script):
  one settled record per line (`OmpMatches.settle`). The tool keeps
  `started` (Unix s), `contact` and `id`, indexed by the sorted member
  ids of `players` (member 0 = a guest, left out). A guests-only record
  is skipped; a line that isn't a record with a numeric `started` and a
  `players` list is counted as unreadable and skipped.
- A replay's member ids: the header's `players[].member` (null = guest,
  left out), sorted. Its time: the launch (record 61), else the header's
  `start`.
- The match: a record with **exactly the same member ids**, with the
  launch from **120 s before** the record's `started` to **1800 s after**
  it (launch − started from −120 to +1800 s; CC's `OMP_LAPS_BEFORE_S`,
  `OMP_LAPS_AFTER_S`); the closest one if there are several.
- **Contact race:** the record has `"contact": true` (CC v6.04 and later
  write it only when true). **Ghost race:** a record without it. **Unknown:**
  no record (not settled yet, a guests-only race, no results file).

Only contact races are analysed and counted. Ghost and unknown races are
totalled (`race_modes`); the unknown races' ids are listed in the JSON.
`--contact` skips the results file and counts every race read as a
contact race (v1.0's `--contact`).

## 2. Heading convention

The heading is in whole degrees and keeps counting over the race; the
live check found it "about 1:1 with the path's direction, opposite sign",
with no zero traced. So the tool learns it per car: over the samples at
5 m/s or more (at least 5), for sign = +1 and −1 it takes the circular
mean of `direction of travel − sign × heading`. The sign with the tighter
mean wins, if its mean resultant length is at least 0.8; then
`angle = offset + sign × heading`. Otherwise (a car that barely moved)
the angle is the direction of travel (at 1 m/s or more), else the last
one. The angle sets the box's orientation and the "sideways" frame.

## 3. One clock

Every car is brought to a grid of `--step` 50 ms (t ≥ 0 after the launch):

- **Interpolated** (x, y, velocity, angle; flags and node from the earlier
  sample) between two samples at most `--max-gap` 300 ms apart (normal
  steps are 208 or 224 ms) and not more than 150 m/s apart in position
  (a reset is not interpolated).
- **A hole** (a longer gap): the car moves on its velocity from the
  sample before for at most `--extrapolate` 250 ms, and back from the
  sample after for at most 250 ms. Nothing in between: never further than
  one sample gap from a real sample. One lost sample (a 416–448 ms gap) is
  therefore covered; a 2 s hole is not.
- After the last sample: forward 250 ms at most.

## 4. Close approach

At each step, for every pair of cars that both have a state: each car is
a box `--car-length` 4.5 m along its angle, `--car-width` 2.0 m across,
grown by `--margin` on every side (**v1.2: 0**, true size; v1.1: 0.5).
Overlap is the separating axis test on the four axes of the two boxes.
Overlapping steps of one pair less than `--merge` 1000 ms apart are one
**approach**; each approach counts once for both members.

**v1.2: approaches are not hits.** In contact races most overlaps have
no reaction in either car: each phone sends its own car and sees the
others a little late, so two cars can overlap in the replay without
touching on either phone (section 6 of the analysis note). v1.1's 0.5 m
margin also turned near-misses into approaches. The car size isn't in
the replay (the lib has it per car at `[car+0x288]+0xed0/+0xed4`, not
read from data); 4.5 × 2.0 m is a typical car.

## 5. Hits (v1.2)

### 5.1 Reactions

From each car's own samples (section 1, with section 2's angle), for
each two samples in a row a, b:

- a and b are **100–260 ms apart** (normal steps 208–224 ms; a lost
  sample makes a 416+ ms gap and is not used), a is **at least 2000 ms
  after the launch** (the start's jostle) and the car is at **11 m/s
  (40 km/h) or more** at a;
- not a reset: b at most 150 m/s × dt from a; not lag: the velocity
  vector changes by at most 40 m/s.

Speed = |vx, vy|. Then:

| Reaction | Rule | Default (option) |
|---|---|---|
| **push** | speed(b) − speed(a) ≥ push | 2.8 m/s = 10 km/h (`--push-dv`) |
| **knock** | speed(a) − speed(b) ≥ knock, brake bit off at a and b | 3.3 m/s = 12 km/h (`--knock-dv`) |
| **jolt** | with the sample z before a also in step: \|yaw rate(a→b) − yaw rate(z→a)\| ≥ jolt and < 720°/s (a reset) | 60°/s (`--jolt`) |

The yaw rate is the change of angle (wrapped) over the interval, in °/s.
A steady turn keeps its yaw rate, so a corner gives no jolt; the heading
is in whole degrees, so the yaw rate has steps of about 5°/s. The
reaction's time is a's (it happened after a).

**Calibration** (between two samples, above 40 km/h, from 2 s; the
site's replay page gives the same speed, `round(|vx, vy| × 3.6)` km/h,
and the raw heading):

| | Ghost races (20) | Contact races (23) |
|---|---|---|
| samples | 120 844 | 129 797 |
| speed gain: 99th percentile, maximum | 5, 8 km/h | 6, 58 km/h |
| gain ≥ 10 km/h | 0 | 177 (137 with a car within 1.0 m) |
| jolt ≥ 60°/s with a car within 0.3 m | 0 | 53 |
| knock ≥ 12 km/h, brake off, car within 0.3 m | 5 | 69 |

So a push needs a car near, and a knock or a jolt needs a car touching:
alone, they also come from kerbs, walls, lifts and spins (ghost races
have 317 brake-off drops of 12 km/h or more, and 58 jolts of 60°/s or
more, with nobody near).

### 5.2 The near car

For a reaction of car s at time t, every other car o is checked at every
grid step (section 3) from t − 400 ms to t + 100 ms where both have a
state. The **gap** between the two true-size boxes is how far each box
would have to grow on every side for them to touch (negative: they
overlap). On each of the four separating axes the separation shrinks
linearly as both boxes grow, so the gap is exact:

```
gap = max over the 4 axes of (|d·axis| − hl·(|p·axis| + |q·axis|) − hw·(|p⊥·axis| + |q⊥·axis|))
                             / (|p·axis| + |p⊥·axis| + |q·axis| + |q⊥·axis|)
```

(p, q: the two cars' unit headings; d: from p's centre to q's; hl, hw:
half length and half width). Side by side or nose to tail it is half the
distance between the boxes; `gap ≤ m` is the same as an overlap with
`--margin m`. The window reaches back 400 ms because the other car's
position is a little late in the replay.

The near car is the one with the smallest gap in the window. The
reaction makes a hit if that gap is at most **`--near` 1.0 m for a
push** or **`--touch` 0.3 m for a knock or a jolt**. Otherwise it is
**unexplained**: counted once per car and burst (reactions of one car
within `--merge` 1000 ms), and printed as a total only.

### 5.3 One hit

Reactions of the same pair (either car's) less than `--merge` 1000 ms
after the previous one are **one hit**, at the first reaction's time.

- **struck:** the cars that reacted (one or both).
- **size:** the largest push or knock in it (m/s); a hit of jolts only has
  size 0 and `jolt: true`.
- **heavy:** size ≥ `--heavy-dv` 4.2 m/s (15 km/h), or a jolt ≥ 120°/s;
  else light (Tom, 2026-12-13). The Safety Rating (#1323) counts heavy
  as 4 incident points, light as 0.
- **kind:** v1.1's geometry at the hit (rear-end, side, contact), for
  staff reading only: headings more than `--align` 45° apart = contact;
  nose to tail with the car behind closing at 0.5 m/s or more =
  rear-end; side by side with one car moving sideways into the other
  (across the road's direction at that spline node: the median
  direction of travel of every car's samples within 3 nodes, 5 m/s or
  more, at least 3 samples) at 1.0 m/s or more, and 1.0 m/s more than the
  other = side; else contact.

## 6. Blame (v1.2)

**One car reacted.** Its state and the other car's, 100 ms before the
hit (the hit's step if missing), in the reacting car's frame. The
reaction that decides: a push if the hit has one, else a knock, else a
jolt.

| Reaction | Who did it (`REAR_CLOSE` 0.5 m/s) | Then |
|---|---|---|
| push | the other car, if it was ≥ 0.5 m/s faster along the reacting car's heading | given: other; taken: the reacting car |
| knock | the reacting car, if it was ≥ 0.5 m/s faster than the other (it ran into it) | given: the reacting car; taken: the other (`hit` = the other's slot) |
| jolt | the other car, if it was moving sideways into the reacting car at ≥ 0.5 m/s (it is on the reacting car's left and moving right, or the reverse) | given: other; taken: the reacting car |
| none of these | nobody | taken: the reacting car; the other gets unblamed |

**Why speeds and not positions** (Tom, 2026-12-13): the spec first used
"the other car was closing on it", from positions. On the real races
that blamed nobody in 71 of the 85 push-only hits with one car reacting: in the replay the pushing
car usually already shows ahead of the car it pushed, pulling away,
because each phone sends its own car and sees the other a little late.
The relative speed doesn't depend on that delay: in 85 of 92 pushes the
other car was faster. A sideways offset isn't moved by the delay
(it shifts cars along the road), so a jolt can use the side. A knock
blames the knocked car only when it was faster (4 of 23 knocks); the
rest stay unblamed.

**Both cars reacted:** both are struck (`taken` for both members), nobody
is given it (Tom, 2026-12-13), and the hit's `given`, `taken` and `by`
are null.

On the 23 contact races: 143 hits, 96 with a car blamed, 36 unblamed,
11 with both struck; 90 heavy.

## 7. Flags and output

- Per member, **contact races only**: races (slots with at least one
  position), approaches, given, taken, unblamed (section 6), heavy and
  light (hits the member was in, either role), given/race, and every hit
  (race id, record, ms after the launch, `m:ss.s`, kind, role, heavy, the
  other member).
- **Flag:** races ≥ `--flag-min-races` 5 and given/race ≥ `--flag-rate`
  0.5. Five races so that one bad race doesn't flag anyone. Guests are
  never flagged. 0.5 is still an estimate: set it from the given/race
  spread (median, 90th percentile, max, printed) of the first v1.2 run,
  and change the default in a later version.
- **Unexplained:** reactions with no car near in contact races (a
  total).
- **`--ghost-check`:** ghost races are analysed too (not counted for
  members): their number, their hits (each as in `hits`) and their
  unexplained reactions. Hits there should stay near 0 (3 in the 20 real
  ghost races: knocks with a car overlapping). Use it after any change of
  thresholds.
- **Source:** `results` (matched to CC's records), `none` (no results
  file: every race unknown) or `forced` (`--contact`), with a `note`.
- Text by default; `--json` gives `tool`, `version` (`"1.2"`), `source`,
  `note`, `results` (`file` name, `found`, `records`,
  `unreadable_lines`; null with `--contact`), `settings` (every option
  below, plus `heavy_jolt_deg_s`), `races`, `race_modes` (`contact`,
  `ghost`, `unknown`), `unknown_races` (replay ids), `unreadable`,
  `guest_slots`, `unexplained`, `ghost_check` (null without the option;
  else `races`, `hits`, `unexplained`), `given_per_race` (`members`,
  `median`, `p90`, `max`), `members` (rows with their `hits`), `flagged`,
  `hits`. Each hit: `race`, `record` (the CC record's id, null with
  `--contact`), `t_ms`, `time`, `kind`, `slots`, `members`, `struck`
  (slots that reacted), `given`, `taken` (members), `by` (the slot that
  did it), `hit` (the slot that was hit), `size_ms`, `heavy`, `jolt`
  (jolts only), `reaction` (each: `slot`, `type`, `t_ms`, `value` (m/s,
  or °/s for a jolt), `gap_m`). v1.1's `dv` is gone.
- Unreadable files are counted and skipped. Names from the header are
  never printed; there are no addresses in the replays.

## 8. Options

| Option | Default | Unit |
|---|---|---|
| `--replays` | `data/replays` next to the script (as MP) | folder |
| `--date` / `--from`, `--to` | every day | `YYYY-MM-DD` |
| `--results` | `data/rr3-omp-results.jsonl` next to the script (as CC) | file |
| `--contact` | off (records decide) | |
| `--ghost-check` | off | |
| `--json` | off (text) | |
| `--car-length` | 4.5 | m |
| `--car-width` | 2.0 | m |
| `--margin` | 0.0 (v1.1: 0.5) | m, every side, approaches only |
| `--step` | 50 | ms |
| `--max-gap` | 300 | ms |
| `--extrapolate` | 250 | ms |
| `--merge` | 1000 | ms (approaches, hits, unexplained bursts) |
| `--push-dv` | 2.8 | m/s |
| `--knock-dv` | 3.3 | m/s |
| `--jolt` | 60 | °/s |
| `--near` | 1.0 | m (gap, push) |
| `--touch` | 0.3 | m (gap, knock and jolt) |
| `--heavy-dv` | 4.2 | m/s |
| `--align` | 45 | degrees (kind) |
| `--flag-rate` | 0.5 | hits given per race |
| `--flag-min-races` | 5 | races |

Removed in v1.2: `--window`, `--side-dv`, `--drop-dv` (v1.1's hit test).

Fixed in the code: reaction steps 100–260 ms, from 2000 ms, from 11 m/s;
jolt reset 720°/s; heavy jolt 120°/s; near window 400 ms before to
100 ms after; reset 150 m/s between samples; lag 40 m/s; who did it
0.5 m/s (also a rear-end's closing); side 1.0 m/s; heading convention
(5 m/s, 5 samples, 0.8); road direction (±3 nodes, 5 m/s, 3 samples);
record match window (120 s before the launch, 1800 s after).

## 9. Test

`python3 tools/tests/rr3_omp_contact_report_test.py` writes made-up races
with `rr3_mp_server.py`'s own `Replays` class and checks: a push from
behind (light, given by the faster car, rear-end, no approach); the same
push at 5 m/s (heavy); the same push with no car near (no hit, one
unexplained); two ghost cars through each other in a steady corner (an
approach, no hit); a steady 40°/s corner (no jolt); a clean close pass
(no approach); a ram where both cars react (heavy, both struck, nobody
given); a side hit (a 20° jolt, given by the car moving in, kind side);
blame from speeds (a faster knocked car ran into the other; a push with
the near car at the same speed: no blame; a pusher already ahead in the
replay still gave it); reactions alone (brake on: no knock; reset, lag,
before 2 s, under 11 m/s: nothing); the box gap (half the distance,
negative when overlapping, equal to the overlap test); the heading
convention; the results file (contact, ghost and unknown races, the
closest of two records, unreadable lines); `--ghost-check`; and the
command line (days, JSON, heavy/light per member, flags and the spread,
no results file, `--contact`, unreadable files, no names).

## 10. Limits

- 5 samples a second (about 10 m apart at 180 km/h): a short scrape can
  fall between two samples.
- Each phone reports its own car's view: a hit seen on one phone only
  shows on that car, and the cars' positions are a little out of step.
- A sideways shove without a turn (no change of heading or speed) is
  missed.
- No height: bridges and flyovers can give false approaches.
- One box size for every car.
- A wall or kerb hit with another car touching can look like a knock or
  a jolt hit (5 knocks with a car touching in 20 ghost races).
- Thresholds from 43 races; the contact ones were picked for having v1.1
  hits.
- A race without a settled record (not settled yet, guests only) is
  unknown and left out.
