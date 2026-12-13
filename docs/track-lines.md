# Track lines from the track files

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

A line for every track, with both road edges, taken from the game's own
track files: `tables/track-lines.csv`, written by
`tools/rr3_track_lines.py` (issue #1565 part 2). It lets the `/replay/`
page draw a track before anyone has raced it. CC v7.24 serves it on
`/prr/api/trackline/<track_id>` ([multiplayer.md](multiplayer.md) "Race
replays"), and the `/replay/` page draws the road from it (the race's own
fastest lap only when a track has no line).

## What is in the table

One row per track node, for all 60 layouts that have a `.spline` file
(not only the online ones):

| Column | Meaning |
|---|---|
| `layout` | layout name as in `tables/track-names.csv`, e.g. `sebring-circuit` |
| `node` | node number, 0 = the start/finish line; the same number as a replay's `n` |
| `x`, `y` | the node, in replay decimetres |
| `left_x`, `left_y` | the left road edge at that node, same units |
| `right_x`, `right_y` | the right road edge |

Left and right are as seen when driving. Nodes are about 8 m apart; a
track has 142 (Dubai oval, Richmond) to 1,704 (Le Mans Sarthe) of them.
In all: 60 layouts, 28,243 rows, 1.45 MB (2026-12-09).

**From a track id to its line:** look the id up in
`tables/track-names.csv`, take its `layout`, then the rows with that
layout. Several ids share a layout (times of day). CC already loads
`track-names.csv`, so the table has no `track_id` column: it would
repeat every line for each time of day (about 2.7 times the rows).

The coordinates are the replay's own (`x`, `y` in dm, no flip), so a
replay's cars can be drawn on top as they are. The page's mirror still
applies on top of both.

## Using the tool

Run from the repo root; it needs only Python 3 and network access to
devel's asset zip (about 1.35 MB is read).

```
python3 tools/rr3_track_lines.py build      # write tables/track-lines.csv
python3 tools/rr3_track_lines.py check      # compare it with the zip; exit 1 on a difference
python3 tools/rr3_track_lines.py layouts    # which file each layout comes from
python3 tools/rr3_track_lines.py fetch OUT  # save the 60 .spline files in OUT
python3 tools/rr3_track_lines.py show FILE  # sections and first nodes of one .spline
```

`--src` takes another zip (a URL or a local file), `--names` another
track-names table. Every layout the tool can't match to a file, and every
file with no layout, is listed and makes the command exit 1; nothing is
guessed.

## Checked

- `check` against devel's Mali zip: 60 layouts, none unmatched
  (2026-12-09). `garage`, `renderscene-rs` and `tutorial` have no line
  (not race tracks).
- Against a real race (Sebring, 9 cars, 14,723 samples): median distance
  from a car to its node `n` 4.2 m, 96.3 % of samples between the two
  edges, the same as the research (`analysis/omp-replays.md` 9.4).
- No pit lane, sectors or separate start line in the files.
- Node numbering checked against replays on 6 tracks so far; the others
  are untested.

Details (format, maths, every step):
[details/track-lines-details.md](details/track-lines-details.md).
