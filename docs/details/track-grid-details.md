# Grid spots per track: details

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Summary: [../track-grid.md](../track-grid.md). Tool: `tools/rr3_track_grid.py` v1.

## 1. How a car gets its grid spot

Static reading of the develified lib, with names from EA's v6.3.0
32-bit lib (`game/32-bit/`, still has symbols). Full notes:
`analysis/mp-player-limit.md` section 4.

- v6.3.0 `RuleSet_P2PGrid::InitialiseCars(GameMode const*)` (0x102fee8)
  = develified 0x1020264.
- Event data from `GetEventDataForMode` (develified 0xf05a68 → 0xf05b04):
  path `gamemodes/` + `TrackDesc::GetFullName` + (`_` + the mode's evt
  name, when not NULL) + `.evt`. The evt name is a GameMode virtual
  (v6.3.0 `GetEvtFileName`, vtable +0x44; develified vtable +0x98).
- **P2PMultiplayerMode** (develified vtable 0x1ea5818): its +0x98 entry
  is 0xb26b1c, `mov x0, xzr; ret` (NULL). So OMP and Race Selector P2P
  load **`gamemodes/<layout>.evt`**.
- **SplitScreenMode** (vtable 0x1ea8bd8): +0x98 = 0x103b514, returns the
  string 0x3ef093 `"mp"`. So the `_mp.evt` files are split screen's.
  Other suffixes in the files: `drag`, `hillclimb`, `speedsnap`.
- For each used roster slot whose grid place (`+0xac`) is 1 or more, the
  loop at 0x10203f4..0x1020438 reads every location. Where `gridPosition`
  (string 0x47a918) equals the place (compare at 0x10204ac), it reads
  `lapOffset` (0x3ed147) and sets the car's place, position and rotation
  (0xc2e44c, 0x1020580..0x1020594). **When no location matches, the slot
  is skipped**: the car stays at the origin.

## 2. `.evt` format

Not encrypted. Locations follow each other to the end of the file, with
no header or count:

| Field | Type |
|---|---|
| pair count n | u16 |
| n × (key, value) | NUL-terminated strings |
| position x, y, z | 3 × float32 |
| rotation x, y, z | 3 × float32 |

Keys seen in the 274 files: `locationType`, `dropToGround`, `prop`,
`gridPosition`, `LastPose`, `intro`, `endpoint`, `lapOffset`,
`finishLine`, `cone`, `index`, `timelimit`, `startline`. Values are text
(`gridPosition` "1".."44").

## 3. Where the files came from

- `fetch` reads a zip's central directory (zip64 too) and the
  `gamemodes/*.evt` entries with HTTP byte ranges. They sit together, so
  one range of about 1.5 MB covers all of them. Each file's CRC is
  checked.
- It never sends HEAD (it stalled on Cloudflare) and asks for the file
  size with a 1-byte range. A range answered with a plain 200, which
  Cloudflare sometimes sends, is not read but retried up to 4 times.
- `https://rr3-upload.example.org/asset_zips/com.ea.games.r3_row_mali.zip`
  and `…_adreno.zip`, 2026-11-25: 274 `.evt` files each, byte for byte the
  same. They are kept in `game/gamemodes/` (from the Mali zip).
- These zips are from the old manual install (zip date 2026-07-21). A
  track whose `.evt` changed in a later EA asset update would differ on
  phones. Not checked against a phone yet.

## 4. Track ids

`census` maps track ids to layouts through the track file names in
`analysis/track-music.csv` (`<layout>[-<time>]-<id>.bin.nct`). All 163 ids
of `TRACK_IDS` (`rr3_cc_server.py`) have a name. Four more file ids are
not race tracks: 48 tutorial, 58 garage, 63 customization and 138
renderscene. Tutorial, customization and renderscene have no `.evt`, and
garage's has no grid spots.
