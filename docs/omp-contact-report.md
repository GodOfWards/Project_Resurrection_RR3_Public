# OMP contact report: likely griefers from the race replays (summary)

A read-only script that reads MP's OMP race replays and, per member id,
counts hits between cars (a car that reacts to another car near it),
with who hit whom where the speeds say so, heavy or light, and close
approaches. Members who give many hits per race are
flagged for a person to check in the replay. The tool **only flags**: it
never penalises, and it changes no file. Issue #1309 (route 1). Research:
`analysis/omp-collision-count.md`. Detailed version:
[details/omp-contact-report-details.md](details/omp-contact-report-details.md).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Status:** `tools/rr3_omp_contact_report.py` v1.2 (2026-12-13), not yet
run on the box. Checked with made-up races
(`tools/tests/rr3_omp_contact_report_test.py`) and on 43 real races from
the site's replay page (23 contact, 20 ghost, converted to MP's format):
v1.1 found 320 and 249 hits in them, v1.2 finds 143 and 3. History: v1.0
(2026-12-01) counted ghost races as contact races; v1.1 counted only
contact races, but about three in four of its hits were not car contact
(labelled 2026-12-13, `analysis/omp-collision-count.md` section 6).
v1.2 has a new hit test (#1309 spec).

## Contact races only

OMP has two kinds of race. In a **ghost race** cars drive through each
other (collision mode 6). In a **contact race** they can hit each other
(`"contact": true` in the week's schedule, for rooms where every starter
is on b58+ or i15). The replay doesn't say which kind a race was; CC's
race record does. So the report reads CC's results file (`--results`,
default `data/rr3-omp-results.jsonl`) and matches each replay to its
race, the same way the site's replay page does: the same member ids,
and the replay's launch from 2 minutes before the record's start to 30
minutes after it (the closest record if there are several).

- **Contact race** (the record has `"contact": true`): counted.
- **Ghost race** (the record has no `"contact": true`): left out. A "hit"
  there is a kerb, a wall or lag, not a car.
- **Unknown** (no record matched: not settled yet, guests only, or no
  results file): left out.

Ghost and unknown races appear only as totals in the first line (and
the unknown race ids in `--json`). A big "unknown" count means the
results file is missing or wrong. **`--contact`** counts every race read
as a contact race, whatever the records say (for races that have no
record).

## What counts as a hit (v1.2)

Each phone simulates its own car and sees the others a little late. So
when two cars touch, often only one of them reacts in the replay, and
two cars can overlap in the replay without touching on either phone.
v1.2 therefore looks for a **reaction** of one car with another car
**near** it:

| Reaction | Rule (between two samples, about 0.2 s apart) | Other car within |
|---|---|---|
| push | speed gained ≥ 10 km/h (more than any engine: ghost races never reach it) | 1.0 m |
| knock | speed lost ≥ 12 km/h with the brake off | 0.3 m |
| jolt | the turning rate changes by ≥ 60°/s (a change of turning, not a steady turn) | 0.3 m |

"Within" is the gap between the two cars' boxes (4.5 × 2.0 m): how far
each box would have to grow on every side to touch, so side by side or
nose to tail it is half the distance between them. Cars slower than
40 km/h and the first 2 s after the launch are not checked.

- Reactions of one pair within 1 s are **one hit**. A reaction with no
  car near is **unexplained** (a wall, a kerb, lag): only counted.
- **Heavy** if the biggest push or knock is 15 km/h or more (or a jolt of
  120°/s or more), else **light**. For the Safety Rating (#1323).
- **Who did it**, from speeds (positions along the road are moved by the
  delay between phones; the pusher often already shows ahead):
  - a pushed car was hit by the other if that one was faster;
  - a knocked car ran into the other if it was faster than it;
  - a jolted car was hit by the other if that one was moving sideways
    into it;
  - otherwise no blame. If **both** cars reacted, both were struck and
    nobody gave the hit.
- **Approaches** (two boxes overlapping at true size) are still counted
  per member, but they are not hits: most are the delay between phones.

## How to run it on the box

No MP or CC change, no restart. Standard library only. Copy the script
next to `rr3_mp_server.py` (its default folder is `data/replays` next to
itself, as MP's is) and run it by hand, like the other log reports:

```
python3 rr3_omp_contact_report.py --date 2026-12-01
python3 rr3_omp_contact_report.py --from 2026-11-25 --to 2026-12-01
python3 rr3_omp_contact_report.py data/replays/2026-12-01/20261201-201500-12.rpl.gz --contact
python3 rr3_omp_contact_report.py --date 2026-12-01 --json > contact.json
python3 rr3_omp_contact_report.py --date 2026-12-08 --ghost-check
```

- `--replays DIR`: MP's replay folder (default `data/replays` next to the
  script). With no day and no file, every day there is read (MP keeps 14
  days).
- `--results FILE`: CC's settled OMP races (default
  `data/rr3-omp-results.jsonl` next to the script, as CC's).
- `--date` one day, or `--from`/`--to` (UTC day folders), or race files.
- `--json` for JSON instead of the table.
- `--ghost-check`: also run the hit test on ghost races and list their
  hits. It should stay near 0 (3 in 20 real ghost races): a
  false-positive alarm after any change of thresholds.
- Thresholds are options (`--help`; all listed in the details doc).

## Reading the output

The first lines give the races read (contact, ghost, unknown,
unreadable), the results file, the settings, and the **spread of
given/race** (median, 90th percentile, max) over members with enough
contact races. Use that spread to choose `--flag-rate`. Then one row per
member id, from contact races only:

| Column | Meaning |
|---|---|
| races | contact races the member drove in (had at least one position) |
| approaches | times their car's box overlapped another car's box at true size (one count per pair and episode; not hits) |
| given | hits the member caused |
| taken | hits the member's car took (hit by the other, or both cars reacted) |
| unblamed | hits where the other car took it and nobody was blamed |
| heavy, light | hits the member was in, by size (both roles) |
| given/race | given ÷ races |
| flag | `FLAG`: given/race ≥ `--flag-rate` (0.5) with ≥ `--flag-min-races` (5) contact races |

Then the count of unexplained reactions, the ghost check (with
`--ghost-check`), and every hit with its **race id and the time after
the launch** (`m:ss.s`), the kind (`rear-end`, `side`, `contact`: the
geometry, for reading only), who gave and took it, heavy or light, and
each reaction (car slot, push/knock in m/s, jolt in °/s). Open that race
on the site's replay page at that time to check it by eye.

**A flag is a lead, not proof.** Check a few of the member's hits in the
replays before doing anything. Guests (no member id) are counted in hits
but get no row and no flag. The output holds member ids, race ids and
times only: no names, and the replays hold no addresses.

## Limits

- **5 samples a second.** Each phone sends its car's position about every
  208 ms: about 10 m apart at 180 km/h. A short scrape can fall between
  two samples and be missed.
- **Each phone reports its own car.** A hit seen only on one phone shows
  as a reaction of that phone's car only, and positions are a little out
  of step between cars. Hence a reaction, not an overlap, makes a hit.
- **A sideways shove without a turn is missed.** A car pushed sideways
  that keeps its heading shows no push, knock or jolt.
- **No height.** x/y only: a bridge or flyover crossing can give a false
  approach.
- **The car size isn't in the replay.** The box is 4.5 × 2.0 m for every
  car.
- **Thresholds from 43 races.** Set on 20 ghost and 23 contact races
  (the contact ones picked for having v1.1 hits). The flag default (0.5
  given per race) is still an estimate: set it from the given/race spread
  of the first v1.2 run. A wall or kerb hit next to another car can still
  look like a car hit (a knock or a jolt with a car touching).
- **Races without a record are left out.** A race CC hasn't settled yet
  (or a guests-only race) is "unknown". Run the report after the day's
  races are settled.
