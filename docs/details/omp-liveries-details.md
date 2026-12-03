# Players' liveries in online multiplayer (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../omp-liveries.md](../omp-liveries.md). Issue #1027.
Research (every address): [../../analysis/omp-liveries.md](../../analysis/omp-liveries.md).

Based on the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), no
change to it. Static analysis; nothing tested in game.

## Step 1: CC stores (`rr3_cc_server.py` v6.43, `--liveries DIR`)

### The request: 10545 `UploadVehiclesSync`

The writer is around 0xcec660; the constructor constant `(10545, 2387)`
is at 0x49be48. All values are u32 little-endian:

| # | Field |
|---|---|
| 1 | flag (`this+0x68`) |
| 2 | n cars |
| 3 | per car: car id, L, L bytes (`cc_cust` file), 0, `car+0x170 & 1` |

The `cc_cust` file is the car's customisation written by the game's
save system (the same keyed format as `character.2.dat`). CC never parses
it.

**Which cars** (6.3.0 `Garage::uploadToCloudcellImpl`): owned, not
rented, and changed since the last good upload, or all of them when
forced.

### The reply

Reader 0xcecb78, found through the vtable at 0x1e5b150 (+0x28):

| # | Field | Meaning |
|---|---|---|
| 1 | u32 status | 0 or empty: failed, the phone sends the cars again next time |
| 2 | u32 n | reported cars |
| 3 | n × u32 car id | each goes on the save's reported list (6.3.0 `AddCarToReportedList`) |

CC sends `u32 1, u32 0`.

### What CC keeps

- **One zip per member** (v6.51, #1085): `DIR/<member>.zip`, with one
  deflated entry `<car>.cc_cust` per car, the newest only, byte for byte.
  - One 10545 rewrites the zip once, and only if something changed. It is
    written to `<member>.zip.tmp` first, then renamed over the old one.
  - v6.43–v6.50 kept one file per car, `DIR/<member>/<car>.cc_cust`: about
    58 files per member, each taking a 4 KB block. On 2026-11-25 that was
    702,614 files, 379 MB of data and 2.8 GB on disk.
- **Old folders:**
  - CC still reads a `DIR/<member>/` folder until it is packed; a folder
    file wins over a zip entry.
  - A member's next upload or move folds the folder into the zip.
  - `--liveries-pack` packs them all (see below).
- **Writes outside the server lock** (v6.54, after the v6.53 hang on
  2026-11-25: a thread in disk I/O held the lock and every sync waited):
  - All 10545 subsyncs of one request make one write per member. Before,
    "10545 x43" meant up to 43 zip rewrites.
  - The new car set is kept in memory (`pending`), which reads and
    StartMatch see at once.
  - The zip is written and renamed after the handler leaves the lock.
    The handler doesn't wait for a flush another request is already
    doing; the next one writes the rest.
  - CC writes everything pending at stop.
  - A failed write is logged ("zip not written ... kept in memory") and
    tried again.
- **Damaged zip:** moved to `DIR/.bad/` and logged. That member's next
  upload starts a new zip.
- **Nothing is deleted for age.**
- **Rules:**
  - members only;
  - car ids 1..99999;
  - v7.03: the car is in `--cars` (`car C: not in --cars`; no list: not
    checked);
  - v7.03: at most `--liveries-max-cars` cars per member (default 600,
    `LIVERY_MEMBER_CARS`); a further car is not kept (`car C: member has
    N cars, max M`), a new file for a car already kept still replaces it;
  - 1..`--liveries-max-bytes` bytes (default 65536);
  - at most 2000 cars per request.
- **Blocked builds (v7.03):** a `build PREFIX` line in the block list
  covers every sync whose build label starts with PREFIX. Its 10545 is
  answered status 1 with no reported cars (so the game does not resend
  each start) and nothing is kept; log `liveries: build blocked
  (--liveries-blocked), nothing kept`. Liveries the member uploaded
  earlier from another build stay.
- **Bad requests:** a cut request gets status 0 and nothing is kept.
- **No member:** not answered.
- **Member move:** FROM's cars go to TO, except for a car TO already
  has (that one stays with FROM). The move answer says `liveries_moved`.

### `--liveries-pack` (v6.51)

`python rr3_cc_server.py --liveries DIR --liveries-pack` touches only DIR,
before any other start-up loading, then exits.

**For each `DIR/<member>/` folder:**
1. Write `DIR/<member>.zip` from the existing zip entries plus the folder
   files (a folder file wins for the same car). `.tmp` leftovers are
   skipped.
2. Read the zip back and compare.
3. Move the folder to `DIR/.migrated/<member>` (`.<time>.<pid>` added if
   that name is taken).

A member whose zip fails the read-back keeps its folder, and the run logs
it.

**Safe:**
- **While an older CC runs:** v6.43–v6.50 never touch zips. A folder they
  write after the run is packed by CC v6.51 at start, before it answers
  anything ("unpacked folder(s) at start").
- **To run again:** a second run finds nothing to do.

**Output:** one line with members, files, MB and seconds. 116,000 files
in 2,000 folders took 5.3 s on a test PC (not the box).

**Afterwards:** `DIR/.migrated/` holds every old file. CC never deletes
it. Remove it by hand once the zips are checked; that frees the inodes.

### Test

`tools/tests/rr3_cc_liveries_test.py` checks:
- **step 1:** off and on, kept byte for byte, unchanged, replaced, two
  members apart, each refusal, cut requests, no member, member move, no
  player key in the log;
- **step 2:** field 9 rows for OMP and P2P, guests, the asker's own row,
  blocks (member and car, re-read), the reply cap, ratings-off rows,
  no-relay, reports and the report list.

## Step 2: CC relays (`rr3_cc_server.py` v6.44, on with `--liveries`)

### StartMatch 10626 reply, field 9

Reader 0xce76a8. This covers OMP and Race Selector P2P rooms (CC answers
both with the same reply). There is **one row per starter, in request
order**:

| Field | Value |
|---|---|
| u32 key | the player value (the member id) |
| u32 rating | the "on" rating; `RATING_START` (1000) while ratings are not "on" and in P2P rooms |
| u32 L | the file's length, or 0 |
| L bytes | only if L > 0: the stored file for the car in that request row |
| u32 0 | only if L > 0 |

The 14.0.1 reader reads the file and the u32 after it only when L > 0
(`cbz w27` at 0xce7ae4).

**What the phone does with each row:**
1. It skips its own key (compare at 0xce7b44).
2. It takes the car of the i-th used roster slot (0x12e6828).
3. It writes `customisation/omp/<key>_<car %03d>.cc_cust`.

The opponent builder (0x135a9c0) then loads that file for the slot whose
unique id (`+0x290`) equals the key.

**L = 0** (no file) for:
- a guest (value ≥ 0x80000000);
- the asking member's own row;
- no file stored for that car;
- a blocked member, or member + car;
- v7.03: a car not in `--cars` (files stored before v7.03);
- rows after the files reach `LIVERY_REPLY_MAX` (1 MB) in all.

Before v6.44 a reply with ratings off, or a P2P reply, had n = 0. With
`--liveries` it now always has a row per starter. `--liveries-no-relay`
keeps n = 0 in those cases (step 1).

Log: `liveries N sent (X KB)` in the StartMatch line.

### Block list (`--liveries-blocked`, default `DIR/blocked.txt`)

- **Format:** `member N` (every car) or `member N car C` per line, with
  `#` comments. v7.03: `build PREFIX` (the rest of the line, spaces
  included, e.g. `build PRR p`): uploads from those builds are not kept
  (see "What CC keeps").
- **Re-read:** when the file changes, checked at most once a second, with
  no restart.
- **Errors:** a bad line is logged and skipped; an unreadable file keeps
  the last list.

### Reports: 10565

- **Request:** u32 member, u32 car, version 2016, writer around 0xcecef0.
  The phone reads no reply (no callback).
- **CC:** answers empty and appends `{"t", "from", "member", "car"}` to
  `DIR/reports.jsonl`. "from" is the reporting member, or 0 when unknown.
- **`--liveries-report`** (read-only, then exit): every reported
  (member, car), most reports first, with how many different players
  reported it. Staff then add lines to the block list.
