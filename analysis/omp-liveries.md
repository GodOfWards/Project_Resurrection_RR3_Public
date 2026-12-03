# Opponents' liveries in online multiplayer (research, 2026-11-23)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1027.

**Sources:**
- static analysis of the develified lib (md5
  `0e8cc145c5a8b5d9e8ee9a4cb9483793`);
- EA's RR3 v6.3.0 32-bit lib (`game/32-bit/`, still has C++ names), used
  for the names and to check the 14.0.1 code against;
- string check of iOS i09-alpha (`game/ios/`);
- `tools/rr3_cc_server.py` and `tools/rr3_mp_server.py` as they are on
  `main` today.

**Nothing tested in game.**

Related:
- [online-multiplayer.md](online-multiplayer.md): roster, StartMatch Q9;
- [vinyl-limit.md](vinyl-limit.md): save record, baker;
- [leaderboard-ghosts.md](leaderboard-ghosts.md): the ghost owner's
  livery (10476 field 8);
- [third-party-assets.md](third-party-assets.md): #931.

## Short answer

- **Today (Tom, 2026-11-23):** opponents show in stock paint in OMP.
- **EA's game already shares liveries. Our servers leave both halves
  empty:**
  - **Upload:** subsync **10545** `UploadVehiclesSync` sends each changed
    car's customisation as a file (`cc_cust`). Phones send it at start,
    and CC doesn't answer it.
  - **Download:** the **StartMatch 10626 reply, field 9**, carries one row
    per player with an optional `cc_cust` file. The phone writes it to
    `<cache>/customisation/omp/<member>_<car>.cc_cust`. When the race
    builds an opponent's car, it loads that file into the car. CC sends
    every row with length 0.
- **So option (a), server only, works with no lib change:**
  - CC stores 10545 uploads;
  - CC puts the other players' files in field 9.
- **Moderation is built in too:**
  - **report:** subsync **10565** (member, car), from a "report player"
    action (in 6.3.0, on the OMP results screen);
  - **reported list:** the 10545 reply can name the uploader's cars that
    were reported.
- **iOS:** the iOS executable has the same strings
  (`/customisation/omp/%d_%03d.cc_cust`). If its code matches, iPhones
  get the feature from the server alone, with no data or app update.
- **Not covered:** custom PNG textures made with `rr3_livery.py` replace
  local game data, never travel, and are not part of this. "Livery" here
  means what the in-game editor makes: paint, vinyls, wheels, and so on.

## 1. What the phones exchange about a car today

| Where | Livery field | Our servers today |
|---|---|---|
| MP msg 4 `LOBBY_CAR_CHANGED` (phone → MP) | `04` + i16 car + **i16 paint** | MP keeps the car, drops the paint |
| MP msg 6/8 roster, per slot | **F bit 6: u32 → slot `+0xa8`** (paint, inferred from the log "ID %d PAINT %d") | not sent (MP sends bits 4, 5, 9, 11, 22), so `+0xa8` = 0 |
| StartMatch 10626 request | none (member values and car ids only) | - |
| StartMatch 10626 reply, field 9 | per player: key, rating, **file length L, L bytes, u32** | key + rating, **L = 0** |
| 10545 `UploadVehiclesSync` (phone → CC) | each changed car's `cc_cust` file | **not answered** |
| 10565 report (phone → CC) | u32 member, u32 car | not handled |
| 10476 ghost reply, field 8 | the ghost owner's livery (Time Trial) | n = 0 |
| 10607 `GetPlayerGarageSync`, 10630 `GetCustomisationInfoSync` | another member's garage and liveries (EA's remote garage, debug `RemoteGarage`) | not handled, not needed here |

Request numbers come from the constructors' 8-byte constants:
`(10545, 2387)` at 0x49be48, `(10626, 2218)` at 0x49bef0, `(10630, 2322)`
at 0x49c178, `(10607, 3491)` at 0x49c810. 10565 (version 2016) is the
`mov w2, #0x2945` at 0xcecf4c. The other subsyncs are listed in
[docs/details/multiplayer-details.md](../docs/details/multiplayer-details.md) §2.3.

**Correction:** [vinyl-limit.md](vinyl-limit.md) §3 calls this the "OMP
FinishedMatch reply, field 9". It is the **StartMatch** 10626 reply
(reader 0xce76a8, [online-multiplayer.md](online-multiplayer.md) Q9).

## 2. How a livery is stored and how big it is

- **In the save:** `m_garage.m_cars.*.m_customisation` (`Ver6`), with
  `m_decalData.m_vDecals`, one record per vinyl. The record has 14 fields
  and takes 52 bytes in memory ([vinyl-limit.md](vinyl-limit.md) §3). The
  same object is in the save as `m_nCCMemberId`, `m_sCCSyncServer` and
  `m_garage.m_sLastCustomisationSyncServer`
  ([cloud-save.md](cloud-save.md)), which are EA's sync fields for this
  feature.
- **On the wire:** a `cc_cust` file is one car's
  `Car::SerialiseCustomisation` written by the save system
  (`FMUserDataSerialiser`, the same keyed format as `character.2.dat`).
  The phone writes it to a cache file, maps it and packs the bytes (6.3.0
  `UploadVehiclesSync::Commit` 0xa1bae4; the 14.0.1 writer at 0xcec660
  does the same).
- **Size: not measured.** The per-vinyl estimate in
  [vinyl-limit.md](vinyl-limit.md) is 100–150 B.
  - A car with 20 vinyls: about 2–4 KB plus the file header.
  - 300 vinyls (`vinyl-limit=300`): about 30–45 KB.
  - It is bounded by the vinyl limit, since the file holds the vinyl list
    and no textures.
  - To measure: log the sizes from the first 10545 uploads CC stores
    (§5, step 1).

## 3. Where the game loads another player's livery

### 3.1 Upload: 10545 `UploadVehiclesSync`

Request (14.0.1 writer around 0xcec660; all values u32 LE):

| # | Field |
|---|---|
| 1 | flag (`this+0x68`, a bool) |
| 2 | n cars |
| 3 | per car: car id (0xca3d64), **L, L bytes (`cc_cust`)**, 0, `car+0x170 & 1` |

**Which cars (6.3.0 `Garage::uploadToCloudcellImpl` 0x9a17c8):** owned,
not rented, and changed since the last good upload (car `+0xd0` > garage
`+0xcc`), or every car when the force flag is set
(`uploadToCloudcell(true)`; save key `m_bInitialCustomisationUpload`).

Reply (6.3.0 `UploadVehiclesSync::OnCompletion` 0xa1bf94; 14.0.1 reader
not traced):
- **u32 status:** 0 = failed. The phone then keeps its "last upload"
  time, so the same cars go up again next time.
- **u32 n, n × u32 car id:** the **reported cars**
  (`Garage::CustomisationUploadSyncCallback` 0x9ad3fc: clears the list,
  then `AddCarToReportedList` for each).
- **On success:** last upload = now, plus the sync server string
  (`m_sLastCustomisationSyncServer`).

What a reported car changes on the owner's phone was not traced. It may
be a warning, or the editor may reset that car.

Because CC never answers 10545 (seen in logs:
[online-multiplayer.md](online-multiplayer.md) "10548, 10545, 10449 from
both" after StartMatch; connection-refusals.md),
every car changed since the save's last good upload is sent again at each
start. So a new CC answer collects the current liveries from the first
start, with nothing to force.

### 3.2 Download: StartMatch reply field 9

14.0.1 reader 0xce76a8 (6.3.0 `OnlineMultiplayerStartMatchSync::OnCompletion`
0xa14e04 reads it the same way):

1. Read the per-row values: u32 key, u32 rating, … and **u32 L**.
2. If **L > 0:** read L bytes, then one more u32.
3. If the key is not the phone's own:
   - make `<cache>/customisation/omp`;
   - take the **i-th used roster slot** (0x12e6828; 6.3.0
     `WiFiGame::GetPlayerByNum(i)`) and its car (`+0x90`);
   - write the bytes to `/customisation/omp/<key>_<car %03d>.cc_cust`
     (format at 0x46ab87, sprintf 0xce8540, call 0xce7c6c; `fopen "wb"`).

Before that, the StartMatch constructor empties the folder (6.3.0
`PurgeOldCustomisations`), so files don't pile up.

### 3.3 Opponent's car

Builder around 0x135a9c0 (14.0.1). It walks the players other than this
phone (0x12e76e0) and, for each one, fills an opponent record from the
slot:
- `+0x290` unique id;
- name `+0x260`;
- car `+0x90`;
- paint `+0xa8` → record `+0xf8`;
- a `CarCustomisation` at record `+0xb8`, reset by 0xc9c564.

Then:
1. It builds `"%s/customisation/omp/%d_%03d"` (0x475959) with the cache
   path, **the slot's unique id** and the car.
2. It opens that file as a save-system file (0x139dbb8, folder
   `customisation`, extension `cc_cust`).
3. If the file loads, it reads it into the record's customisation
   (0xc9cc58 at 0x135ad18).
4. It adds the opponent (0x135afb4).

No file means the default (stock) customisation.

**What has to line up:**
- **Row key = slot unique id.** The writer names the file from the row
  key, and the builder looks for the slot's `+0x290`. Since MP v0.6 the
  roster sends `+0x290` = member id (bit 9), and CC's field 9 keys are
  the request's player values, which are the same numbers. They match
  already.
- **Row order = used-slot order.** The writer takes the car from the
  i-th used slot. CC sends rows in request order (the i-th used slot),
  so that matches too.
- **Car:** the file is named after the car the slot has in the roster.
  CC must send, for each player, the upload for **that car id**.

### 3.4 Report: 10565

The 14.0.1 writer around 0xcecef0 sends u32 member and u32 car (version
2016). In 6.3.0 it is `ReportInappropriateCustomisation::Report(member,
car)`, called from three places:
- `OnlineMultiplayerResultsScreen::ReportPlayer`;
- `ResultsContainer::ReportPlayer`;
- `YourGarageScreen::ReportPlayer`.

It also adds the member to the save's reported list
(`m_nReportedCCMemberIds`). Whether 14.0.1 still shows the button on the
OMP results screen was not checked.

## 4. Options compared

| | (a) Server only (game's own path) | (b) Own upload/download through CC | (c) Lib patch |
|---|---|---|---|
| **What changes** | CC: answer 10545 (store the newest `cc_cust` per member and car, reply status 1, reported cars); fill StartMatch field 9 with each other player's file for the car in the request; handle 10565. MP: none (optional: relay msg 4 paint as roster bit 6) | CC takes liveries from another source, e.g. pulled out of `--cloud-save` uploads, and serves them in field 9 | new code to send or fetch liveries |
| **Needed?** | yes, this is the whole feature | no: cloud saves go up rarely (12 h), and turning save fields into a `cc_cust` file means rebuilding EA's serialiser format on the server | no, the game already asks; only if a test shows 10545 or the builder is gated off |
| **Bandwidth** | upload: changed cars only, a few KB each, once; StartMatch reply: (players − 1) × file, e.g. 7 × 5 KB ≈ 35 KB, worst 7 × 45 KB ≈ 315 KB with 300 vinyls | same download; uploads tied to cloud saves | - |
| **Timing** | field 9 is written before the phone's match checks (`0xf7acd4`) and race load; StartMatch is already waited for ([omp-match-creation.md](omp-match-creation.md)) | same | - |
| **Anti-abuse** | liveries are made only from the game's own vinyl catalogue and colours, with no uploaded images. Text is possible with the font (glyph) vinyls. Built in: 10565 reports, the reported-cars list in the 10545 reply. CC can add a block list (member or member+car), a size cap, and an "off" switch | same tools, no in-game report | - |
| **iOS parity** | strings present in i09; if the code matches, iPhones send and receive with no update (#401 is not a blocker) | same | needs an iOS patch too |
| **Size** | CC: one store, two handlers, field 9 rows; tests; version bump. No build | larger, and fragile | a lib tool, sites, tests, a build |

Vinyls our data adds (flags, #958): a phone without that data skips
unknown vinyl ids ([flag-vinyls.md](flag-vinyls.md)), so it shows the car
without them.

## 5. Recommendation: (a), in two steps

1. **CC stores, nobody sees anything yet:**
   - answer 10545 with status 1 and no reported cars;
   - keep the newest file per (member, car) with a size cap (e.g. 64 KB);
   - log the sizes.
   - This measures real sizes and fills the store before anyone sees a
     livery.
2. **CC relays, behind a switch (`--omp-liveries`, off by default):**
   - fill StartMatch field 9 for members who have a stored file for that
     car;
   - guests (values ≥ 0x80000000) get none;
   - log and keep 10565 reports for staff;
   - a block list on the admin side; a blocked (member, car) is never
     relayed and comes back in that player's 10545 reply as a reported
     car.

Race Selector P2P: CC already answers 10626 for selector rooms with the
same reply, so the same rows can carry liveries there. Whether the
builder in §3.3 runs for selector races was not traced.

## 6. Open questions (for Tom)

1. Relay every livery by default once tested, or only for players who
   opt in, e.g. a PRR site setting?
2. Moderation: is report + staff block list enough? Should a reported car
   go back to the owner as "reported"? What that does on the phone is not
   traced (§3.1).
3. Size cap per file, and per reply.
4. Race Selector P2P too, or OMP only?
5. Relay the paint index (msg 4 → roster bit 6) as well? See assumption 5
   below.

## 7. Untested assumptions

1. 14.0.1's 10545 reply reader matches 6.3.0's (status, n, car ids).
2. The builder at 0x135a9c0 loads the file and the race shows the paint
   and vinyls. The load branch was read statically: a non-zero return
   from 0x139dbb8 skips the read.
3. The opponent's car is built after the StartMatch reply was handled,
   since the file is written in the reply handler before the match checks.
4. iOS i09 has the same reader and writer. Only the strings were checked,
   and the builder's `%s/customisation/omp/%d_%03d` string was **not**
   found in the iOS strings, so iOS may build the path another way.
5. The roster paint index (`+0xa8`) doesn't override the file's paint.
   If it does, MP has to relay msg 4's paint as roster bit 6.
6. `cc_cust` files are the same on Android and iOS (same serialiser,
   both 64-bit little-endian), so CC can relay between them.
7. Sizes in §2 are estimates.
8. The 10545 upload is not gated off in 14.0.1 (phones were seen sending
   it, so probably not).

## 8. A livery validator: what is known, what is missing (2026-12-03)

Asked by the PC threat model
(pc-threat-model.md §3.3): CC
relays `cc_cust` bytes unparsed to every opponent, so a crafted file
reaches other players' libs. Ghosts got a validator (#357,
`validate_ghost`); this section says whether liveries can get one now.
Only the repo's notes were read; no disassembly was done for this.

**Known:**
- What it is: `Car::SerialiseCustomisation` written by
  `FMUserDataSerialiser` (§2), said to be the same keyed format as
  `character.2.dat`. That format is parsed already
  ([character.2.dat.md](character.2.dat.md) "Layout", "Object tree";
  `tools/rr3_events.py`): magic `abcffcba`, version 5, file size, a name
  table, an object tree, a trailing checksum, the whole file XORed with
  the save key.
- How the lib loads it: as a save-system file (0x139dbb8, folder
  `customisation`, extension `cc_cust`), then into the opponent's
  `CarCustomisation` by 0xc9cc58 (§3.3). A non-zero return from
  0x139dbb8 skips the read.
- Size: the store held 702,614 files and 379 MB on 2026-11-25 (about
  560 B per file, 58 cars per member); log lines show 1–2 KB for a
  normal car ([cloudcell-test-server.md](../docs/cloudcell-test-server.md)
  "Player liveries").
- What a livery can contain: up to the vinyl limit's decal records (52
  bytes each in memory, [vinyl-limit.md](vinyl-limit.md) §3), paint and
  wheels.

**Missing, so no validator yet:**
1. **No real `cc_cust` file has been looked at.** "Same format as
   `character.2.dat`" comes from the serialiser's name, not from bytes.
   Unknown: is it XORed with the save key, does it carry the trailing
   checksum, is the header (magic, version, size) the same?
2. **What 0x139dbb8 checks before parsing** (magic, size, checksum). If
   it checks a checksum, random bytes never reach the parser, and the
   risk narrows to a well-formed hostile file.
3. **What 0xc9cc58 trusts:** the decal count against the array it fills,
   decal and paint ids against the game's tables, string lengths.

**Next (each needs Tom's go-ahead):**
1. Staff take two or three real files from the box (any member's zip in
   `data/liveries/`; private, never in the repo) and run a local look:
   decrypt with the `rr3_dat.py` key, check the magic, the size field,
   the checksum, and parse the tree with `rr3_events.py`'s parser.
2. If they parse cleanly: a structural validator in CC (header, size
   field = length, checksum, the whole tree parses with nothing left
   over, decal count ≤ the vinyl limit), first in log-only mode against
   the stored files, then enforcing. Same pattern as #357.
3. Disassembly of 0x139dbb8 and 0xc9cc58 for item 2 and 3 above, so the
   validator checks what the lib actually trusts.

**Until then (CC v7.03):** car ids against `--cars`, at most
`--liveries-max-cars` cars per member, `--liveries-no-relay` (all),
`blocked.txt` `member` / `member car` / `build` lines
([omp-liveries.md](../docs/omp-liveries.md) "Safety").
