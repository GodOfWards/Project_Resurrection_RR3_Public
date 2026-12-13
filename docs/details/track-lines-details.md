# Track lines from the track files: details

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Summary: [../track-lines.md](../track-lines.md). Tool:
`tools/rr3_track_lines.py` v1. Research: `analysis/omp-replays.md`
section 9 (#1568, #1570).

## 1. Source

devel's asset zip (`rr3_track_grid.SOURCE_ZIP`, the Mali one; the
`.spline` files are the same for every GPU since they are not textures).
The tool reuses `Source` and `central_directory` from
`tools/rr3_track_grid.py`:

1. Read the zip's size and central directory with HTTP byte ranges.
2. Keep the entries ending in `.spline`: 60, 1,352,649 bytes compressed
   (2026-12-09), all under `files/.depot/Tracks/<Folder>/<sub>/<file>.spline`.
3. For each matched layout, read the 30-byte local header, then the
   compressed data; inflate (method 8) or take as is (method 0); check
   size and CRC-32.

The files are plain data, not `.nct`-encrypted.

## 2. Layout → file

Layouts come from the `layout` column of `tables/track-names.csv`
(distinct values). A layout `<folder>-<sub>` matches the zip path
`Tracks/<Folder>/<sub>/<folder>.spline` where:

- `<Folder>` equals `<folder>` ignoring case (`Bathurst`, `YasMarina`,
  `Nuerburgring`, `r3Berlin`, …), except four folders with a fixed
  alias, checked against the zip listing:

  | Layout folder | Zip folder |
  |---|---|
  | `catalunya` | `Circuit_de_Catalunya` |
  | `dubai` | `Dubai_Autodrome` |
  | `hatch` | `Brands_Hatch` |
  | `seca` | `Laguna_Seca` |

- `<sub>` equals `<sub>` ignoring case;
- the file name is `<folder>.spline` (ignoring case).

`garage`, `renderscene-rs` and `tutorial` are skipped: not race tracks,
no `.spline`. Any other layout with no match, and any `.spline` no layout
uses, is printed and makes `build`, `check`, `layouts` and `fetch` exit 1.
Two matches for one layout is an error. On 2026-12-09 all 60 layouts
matched all 60 files.

## 3. `.spline` format

Little-endian.

| Offset | Type | Value |
|---|---|---|
| 0 | u16 | `0xffff` (refused otherwise) |
| 2 | u16 | version, 10 (refused otherwise) |
| 4 | u32 + bytes | length (32), then an md5 as hex text |
| | u16 | number of splines |
| per spline | u32 + bytes | name length, name |
| | u16 | point count |
| | 26 bytes × count | points |

Point (26 bytes):

| Offset | Type | Meaning |
|---|---|---|
| 0 | i32 | x, 1/16 m |
| 4 | i32 | y, 1/16 m |
| 8 | i32 | z (height), 1/16 m (not used) |
| 12 | i16 | direction `d` |
| 14 | i16 | left road edge, 1/16 m from the point (negative) |
| 16 | i16 | right road edge (positive) |
| 18 | i16 | wider limit, left (not used) |
| 20 | i16 | wider limit, right (not used) |
| 22 | u32 | distance from node 0, 1/256 m (not used) |

Sections are `centre_spline`, `start_spline`, `ai_spline` in every file,
plus `nascar_spline` in 21. The tool reads every section by its name and
count and takes **`start_spline`**, the one whose points are the replay's
nodes; a file without it is refused. `centre_spline` has a different
count (not tied to the nodes). Files are padded to a power of two, and 13
of them have non-zero junk in that padding: the tool never reads past the
last counted section, so neither matters.

## 4. Maths

For each `start_spline` point `i` (the node number):

- Travel angle, from +x toward +y: `a = 180° − d × 360 / 65536`.
- Right of travel (clockwise, x right, y up): `r = (sin a, −cos a)`.
- Left edge point: `(x, y) + left × r` (left is negative, so the point
  lands to the left); right edge point: `(x, y) + right × r`.
- Every coordinate is converted from spline units to replay dm:
  `dm = v × 10 / 16`, rounded half away from zero, no axis flip. The edge
  points are computed in spline units first and rounded once.

Example: Bathurst node 0 is (−7763, −8688) dm, left edge (−7814, −8723),
right edge (−7704, −8647): 6.2 m and 7.2 m from the node.

## 5. Table

`tables/track-lines.csv`, header
`layout,node,x,y,left_x,left_y,right_x,right_y`, integers, layouts sorted
by name, nodes in order from 0. 60 layouts, 28,243 rows, 1,448,731 bytes
(2026-12-09).

A track id reaches its layout through `tables/track-names.csv`. No
`track_id` column: 166 ids share 60 layouts (times of day), so it would
repeat the lines about 2.7 times, and CC already has the names table.

`check` rebuilds every row from the zip and compares it with the table:
header, layouts present on both sides, node counts, every value. Any
difference, or any unmatched layout or file, exits 1.

## 6. Sanity check against a race

Replay `20261209-120142-731` (Sebring, track 202, layout
`sebring-circuit`, 9 cars, 14,723 samples), downloaded to a scratch
folder (it holds player names; not in the repo):

- 736 nodes in the table, replay `n` 0–735.
- Median distance from a car to node `n`: **4.22 m** (research: 4.2 m).
- Samples between the edges, measured across the road at node `n`
  (the car's offset along `right − left` between the two edges'):
  **96.3 %** (research: 96 %).

## 7. Tests

`tools/tests/rr3_track_lines_test.py`, no game data and no network:
hand-made `.spline` files (with and without `nascar_spline`, zero and
junk padding, wrong magic/version, no `start_spline`, truncated), the dm
rounding, edge points for travel along ±x, ±y and 45°, the layout
matching (case, aliases, skipped layouts, unmatched both ways), and
`build`/`check`/`fetch` on a local zip.
