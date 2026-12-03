# OMP contact report: likely griefers from the race replays (details)

Summary: [../omp-contact-report.md](../omp-contact-report.md). Issue #1309
(purpose: flagging griefers; route 1, a script over MP's replays, no
build). Research: `analysis/omp-collision-count.md`. Tool:
`tools/rr3_omp_contact_report.py` v1.1; check:
`tools/tests/rr3_omp_contact_report_test.py`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Nothing here was tested on a real contact race. Every threshold below is
an option; the reasons given are estimates, not measurements.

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
**grown by `--margin` 0.5 m on every side** (so 5.5 × 3.0 m). Overlap is
the separating axis test on the four axes of the two boxes.

Why the margin: with contact on, two cars bounce off each other and
never overlap, so their exact boxes only touch. Interpolating at 5 Hz
across the bounce cuts its corner (about Δv × step / 4 ≈ 10 m/s × 0.21 s
/ 4 ≈ 0.5 m), so exact boxes would miss most hits (seen in the test's
ram case). The car size isn't in the replay (the lib has it per car at
`[car+0x288]+0xed0/+0xed4`, not read from data); 4.5 × 2.0 m is a
typical car.

Overlapping steps of one pair less than `--merge` 1000 ms apart are one
**approach**: start (first step), end (last step). Each approach counts
once for both members.

## 5. Probable hit

For each approach and for each of its two cars, every sample q from the
approach's start until `--window` 600 ms after its end is checked against
a reference sample r: the last sample at least window / 2 (300 ms)
before q (usually two samples back).

- r's trend: acceleration from the sample before r (if at most 300 ms
  before it), else none.
- Residual: `v(q) − (v(r) + a(r) × (t(q) − t(r)))`, in r's angle frame.
- **Sideways:** |residual across r's angle| ≥ `--side-dv` **3.0 m/s**.
- **Speed drop:** `(v(r)·h + min(a(r)·h, 0) × dt) − v(q)·h` ≥
  `--drop-dv` **4.0 m/s**, only if the brake bit is off on every sample
  from r to q. Only a slowing trend is carried on, so a car that lifts
  off after accelerating doesn't look like it hit something.
- r..q must not cross a hole longer than max-gap + extrapolate (550 ms;
  one lost sample is crossed). A residual over 40 m/s is a reset or lag
  and is left out.

A probable hit is an approach where either car reaches either threshold.

**Why these numbers (estimates):**
- Reference two samples back: a hit's impulse that falls across two
  sample steps is caught whole, and the comparison spans at most ~0.5 s,
  where a corner's turning stays close to its trend. A car at 50 m/s at
  1.5 g turns at 0.3 rad/s; carrying a fixed acceleration on for 0.5 s
  misses by about a × t × ωt / 2 ≈ 15 × 0.5 × 0.075 ≈ 0.6 m/s, plus
  turn-in and kerb noise of a few tenths: well under 3 m/s.
- 3 m/s sideways (11 km/h) in under half a second is a shove of about
  0.6 g on top of the car's own cornering.
- 4 m/s of speed (14 km/h) lost in under half a second without braking
  is about 0.8 g; lifting off (engine braking and drag) is about 0.2–0.3 g,
  about 1.5 m/s in that time.
- Car hits in OMP are scaled to 45% force (`onlinemp.dat`); how large the
  velocity change is in game was not measured.

## 6. Blame

At the approach's first step (positions) and 100 ms before it
(velocities; the first step's if missing):

1. **Headings more than `--align` 45° apart:** no blame ("contact": a
   head-on, a T-bone, a spin).
2. Along the pair's mean heading, the other car's offset is `lon`
   (along) and `lat` (across). If |lon| / car length ≥ |lat| / car width,
   the cars are **nose to tail: rear-end.** The car behind (smaller lon)
   is blamed if it was closing on the other along the mean heading at
   0.5 m/s or more; else no blame.
3. Otherwise they are **side by side: side.** Sideways speeds are measured
   across the **road's direction** at the first car's spline node: the
   median direction of travel of every sample of every car in the race
   within 3 nodes of it (at 5 m/s or more, at least 3 samples). Each car's
   sideways speed towards the other is taken; a car is blamed if its speed
   towards the other is at least 1.0 m/s and at least 1.0 m/s more than
   the other's. Else (or without a road direction for that node) no blame.

Why the road: with only the two cars' headings, "who moved sideways" is
symmetric (in the pair's mean frame each car seems to move into the
other). The road direction from all cars' samples is a reference both
cars share; a median, so one car swerving doesn't move it.

The blamed member gets a hit **given**, the other a hit **taken**; an
unblamed hit counts as **unblamed** for both.

## 7. Flags and output

- Per member, **contact races only**: races (slots with at least one position), approaches,
  given, taken, unblamed, given/race, and every hit (race id, ms after the
  launch, `m:ss.s`, kind, role, the other member).
- **Flag:** races ≥ `--flag-min-races` 5 and given/race ≥ `--flag-rate`
  0.5 (one hit given every two races). Five races so that one bad race
  doesn't flag anyone. Guests are never flagged.
- **The flag threshold (v1.1).** v1.0's 0.5 was set before any contact
  race existed, and its first run mixed ghost and contact races, so there
  is still no real number to set it from. v1.1 keeps 0.5 and prints the
  spread of given/race (median, 90th percentile, max) over members with
  at least `--flag-min-races` contact races. Read it after a run over a
  few days of contact races, then set `--flag-rate` above the bulk (for
  example above the 90th percentile) and change the default in a later
  version.
- **Source:** `results` (matched to CC's records), `none` (no results
  file: every race unknown) or `forced` (`--contact`), with a `note`.
- Text by default; `--json` gives `tool`, `version`, `source`, `note`,
  `results` (`file` name, `found`, `records`, `unreadable_lines`; null
  with `--contact`), `settings`, `races`, `race_modes` (`contact`,
  `ghost`, `unknown`), `unknown_races` (replay ids), `unreadable`,
  `guest_slots`, `given_per_race` (`members`, `median`, `p90`, `max`),
  `members` (rows with their `hits`), `flagged`, `hits` (each with
  `race`, `record` (the CC record's id, null with `--contact`), `t_ms`,
  `time`, `kind`, `slots`, `members`, `given`, `taken`, `by` (slot), `dv`
  (`side`, `drop` per car, m/s)). v1.0's `mode` is gone.
- Unreadable files are counted and skipped. Names from the header are
  never printed; there are no addresses in the replays.

## 8. Options

| Option | Default | Unit |
|---|---|---|
| `--replays` | `data/replays` next to the script (as MP) | folder |
| `--date` / `--from`, `--to` | every day | `YYYY-MM-DD` |
| `--results` | `data/rr3-omp-results.jsonl` next to the script (as CC) | file |
| `--contact` | off (records decide) | |
| `--json` | off (text) | |
| `--car-length` | 4.5 | m |
| `--car-width` | 2.0 | m |
| `--margin` | 0.5 | m, every side |
| `--step` | 50 | ms |
| `--max-gap` | 300 | ms |
| `--extrapolate` | 250 | ms |
| `--merge` | 1000 | ms |
| `--window` | 600 | ms |
| `--side-dv` | 3.0 | m/s |
| `--drop-dv` | 4.0 | m/s |
| `--align` | 45 | degrees |
| `--flag-rate` | 0.5 | hits given per race |
| `--flag-min-races` | 5 | races |

Fixed in the code: reset 150 m/s between samples, residual over 40 m/s
left out, rear-end closing 0.5 m/s, side 1.0 m/s, heading convention
(5 m/s, 5 samples, 0.8), road direction (±3 nodes, 5 m/s, 3 samples),
record match window (120 s before the launch, 1800 s after).

## 9. Test

`python3 tools/tests/rr3_omp_contact_report_test.py` writes made-up races
with `rr3_mp_server.py`'s own `Replays` class and checks: a ram from
behind (rear-end, given by the rammer), a side swipe (side, given by the
car moving sideways; a third car on the same road), a clean close pass in
a corner (no approach), two ghost cars through each other in a corner (an
approach, no hit), one lost sample before a ram (still the hit), a 2 s
hole (crossed for 250 ms only), the heading convention, and (v1.1) a
results file: contact, ghost (no `contact` and `contact: false`) and
unknown races (no record, other members, launch 121 s before or 1801 s
after `started`; 120 s before still matches), the closest of two records,
unreadable lines, only contact races counted and flagged, the given/race
spread, no results file, `--contact`; and the command line (days, JSON,
flags, unreadable files, no names).

## 10. Limits

- 5 samples a second (about 10 m apart at 180 km/h): a short scrape can
  fall between two samples.
- Each phone reports its own car's view; a hit seen on one phone only
  shows on that car.
- No height: bridges and flyovers can give false approaches.
- One box size for every car.
- Wall and kerb hits next to another car, lag jumps under 40 m/s and
  off-track slowdowns can look like hits.
- Thresholds untested on real contact races.
- A race without a settled record (not settled yet, guests only) is
  unknown and left out.
