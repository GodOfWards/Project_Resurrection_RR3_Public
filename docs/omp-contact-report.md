# OMP contact report: likely griefers from the race replays (summary)

A read-only script that reads MP's OMP race replays and, per member id,
counts close approaches between cars and probable hits, with who hit
whom where the geometry says so. Members who give many hits per race are
flagged for a person to check in the replay. The tool **only flags**: it
never penalises, and it changes no file. Issue #1309 (route 1). Research:
`analysis/omp-collision-count.md`. Detailed version:
[details/omp-contact-report-details.md](details/omp-contact-report-details.md).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Status:** `tools/rr3_omp_contact_report.py` v1.1 (2026-12-01). Checked
with made-up races and race records only
(`tools/tests/rr3_omp_contact_report_test.py`). v1.0 ran once on the box
(2026-12-01): it counted ghost races as if they were contact races and
flagged every member with 5+ races. v1.1 fixes that. Its thresholds have
not been checked against real contact races yet.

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

## How to run it on the box

No MP or CC change, no restart. Standard library only. Copy the script
next to `rr3_mp_server.py` (its default folder is `data/replays` next to
itself, as MP's is) and run it by hand, like the other log reports:

```
python3 rr3_omp_contact_report.py --date 2026-12-01
python3 rr3_omp_contact_report.py --from 2026-11-25 --to 2026-12-01
python3 rr3_omp_contact_report.py data/replays/2026-12-01/20261201-201500-12.rpl.gz --contact
python3 rr3_omp_contact_report.py --date 2026-12-01 --json > contact.json
```

- `--replays DIR`: MP's replay folder (default `data/replays` next to the
  script). With no day and no file, every day there is read (MP keeps 14
  days).
- `--results FILE`: CC's settled OMP races (default
  `data/rr3-omp-results.jsonl` next to the script, as CC's).
- `--date` one day, or `--from`/`--to` (UTC day folders), or race files.
- `--json` for JSON instead of the table.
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
| approaches | times their car's box overlapped another car's box (one count per pair and episode) |
| given | probable hits where the member was blamed |
| taken | probable hits where the other car was blamed |
| unblamed | probable hits with no blame (head-on, angled, unclear) |
| given/race | given ÷ races |
| flag | `FLAG`: given/race ≥ `--flag-rate` (0.5) with ≥ `--flag-min-races` (5) contact races |

Then every hit with its **race id and the time after the launch**
(`m:ss.s`), the kind (`rear-end`, `side`, `contact`), who gave and took
it, and the velocity changes measured on each car. Open that race on the
site's replay page at that time to check it by eye.

**A flag is a lead, not proof.** Check a few of the member's hits in the
replays before doing anything. Guests (no member id) are counted in hits
but get no row and no flag. The output holds member ids, race ids and
times only: no names, and the replays hold no addresses.

## Limits

- **5 samples a second.** Each phone sends its car's position about every
  208 ms: about 10 m apart at 180 km/h. A short scrape can fall between
  two samples and be missed.
- **Each phone reports its own car.** A hit seen only on one phone shows
  as a velocity change on that phone's car only.
- **No height.** x/y only: a bridge or flyover crossing can give a false
  approach.
- **The car size isn't in the replay.** The box is 4.5 × 2.0 m for every
  car, grown by 0.5 m on every side.
- **Thresholds untested** on real contact races. The flag default (0.5
  given per race) is still an estimate: set it from the given/race spread
  of a run over contact races. A wall or kerb hit next to another car can
  look like a car hit.
- **Races without a record are left out.** A race CC hasn't settled yet
  (or a guests-only race) is "unknown". Run the report after the day's
  races are settled.
