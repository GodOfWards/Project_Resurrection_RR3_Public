# Livery sharing: Custom slots, report button, templates (research, 2026-12-09)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1593 (design). Related: #1027 and [omp-liveries.md](omp-liveries.md)
(OMP relay), #958 [flag-vinyls.md](flag-vinyls.md), #601
[vinyl-limit.md](vinyl-limit.md), #1068
[customisation-lock-all.md](customisation-lock-all.md),
[`docs/liveries.md`](../docs/liveries.md) (custom PNG textures).

**Sources:**
- static analysis of the develified lib (md5
  `0e8cc145c5a8b5d9e8ee9a4cb9483793`);
- EA's RR3 v6.3.0 32-bit lib (`game/32-bit/`) for names, matched to 14.0.1
  by structure;
- decrypted `OnlineMultiplayerResultsScreen.xml`
  (`game/gui/omp-2018/phone-14.0.1/`) and the game text (`game/text/`);
- `tools/rr3_cc_server.py` v7.27, `tools/rr3_log_dex.py` log-dex@v2.

**Nothing tested in game. No real livery data file was looked at** (none
in the repo): the livery file format below comes from the lib's reader only.

Tags: "seen" or [S] = read in the 14.0.1 code; [N] = from 6.3.0 names;
"inferred" = from names or structure, not traced to the end; "assumed" or
[A] = not checked.

## 1. Short answer

**Correction (decode, §5, 2026-12-09):** the "official only" lock is **not**
in the livery list. Road paints and motorsport liveries are the same kind of
record with the same flags. It is a flag in the **car file**
(`CarDesc+0x328`): with it set, the Paint screen adds the respray catalogue
(GLOSS / MATTE / METALLIC / CANDY); without it, only the car's own records
("OFFICIAL"). 257 of 540 cars have it at 0 ([car-paint-flags.csv](car-paint-flags.csv)).

- **Livery lists are game data**, one file per car group, fully decoded
  (§5). A "Custom" record can be appended by data: inline display name, no
  string-table entry, no game text.
- **A car stores one customisation** (`cc_cust`: livery index + vinyls +
  wheels...). One "Custom" slot works with today's save, upload and relay.
  **2–3 slots need a lib patch**: the vinyls belong to the car, not to a
  livery record (§2.8).
- **Report Livery** (OMP results screen) sends 10565 and reads no reply.
  The reporter's phone drops that member's vinyls for good. The owner only
  sees a "reported" label, and only when the server lists the car in the
  10545 reply (§3).
- **Templates are best made by the site**, not by an in-game export button
  (§4).

## 2. Livery format and delivery

### 2.1. Official liveries: data, textures, unlocks

#### Files (seen, from lib strings + xrefs)
- Static data loader 0x13dd2f0 reads `data/livery_sets.bin.nct` (tag
  `lvys`, 0x13dd62c) and `data/liveries.bin.nct` (tag `livr`, 0x13dd730).
  These are the reward-side catalogues: `customisationset:livery:<set id>`
  (e.g. `formula_1_2020`) and `customisation_livery:<car id>:<name>.livery
  [:APPLY_ON_AWARD]` rewards (parser 0xca8ba8).
- `CarLiveryManager` (singleton GOT 0x1f6e0f8, src CarLiveryManager.cpp):
  - loads `data/liveries/default.liveries.bin.nct` (0xc8f1a0, nct loader
    0x12bc330, records via 0xc88990);
  - per car mesh group: `data/liveries/<group>.liveries.bin.nct`
    (0xc8f538 → 0xc8dbd4/0xc8dbd8 appends `.liveries.bin.nct`); same
    loader is reused for `data/wheels/`;
  - `liveryStringTable.bin.nct` (0xc8b9f0).
  - an XML writer (0xc8ad30.., 0xc8feec `livery_data`, `car_liveries`,
    `livery`, `.liveries`, `.livery_defaults`, `master`) = EA's editor
    export; the game reads the `.bin.nct` form.
- Textures: path built at 0xc8c24c as `<root><car folder>/livery/<texture
  name>` → `vehicles/<car>/livery/<car>_ext[_<name>].<fmt>` (matches
  docs/liveries.md). Each livery record carries a texture list (name +
  `mask`, reader 0xc88654/0xc88990) and a material (0xc8b15c).

#### One livery record (binary reader 0xc8bc9c.., field → object offset; seen)
`str name (+0x130)`, `str displayName (+0x148)`, `u32 upgradeLevel
(+0x1b4)`, `u8 heroLivery (+0x1b8)`, `u8 promotionalLivery (+0x1ba)`,
`u8 windscreenBanner (+0x1b9)`, `u8 decalable (+0x1bb)`, `str swatchImage
(+0x1c0)`, `str liveryIdentityImage (+0x1d8)`, `u8 isAISelectable
(+0x1f0)`, `str driverTextureInternal (+0x160)`, `str
driverTextureExternal (+0x178)`, `u8 canPaintBaseTexture (+0x1bc)`, `u8
bIsPurchaseFree (+0x1f2)`, `u8 bPlayerVisibilityLocked (+0x1f1)`, `u32
colour (RGB → +0x1b0..+0x1b2)`, `u32 n` + textures, material, ...
Exact string encoding (inline vs string-table index) not pinned down.
Strings: little-endian u32 reads 0x1375b70, u8 0x1375be8, string 0x1375978.

#### Which livery a car shows (seen)
- `CarCustomisation` (= `Car+0x48`) field `m_nPaintJobIndex` (+0x40, so
  `Car+0x88`) is an **index into the car's livery list**. Lookup:
  0xc8d39c(set, cust) → 0xc8d160 → record; 0xc8cb50(set, i) = record i.
  Paint colours are livery records too (the record has `colour`;
  CarCustomisation has no colour field) — inferred: "paints" and
  "official liveries" are one list per car (car file + defaults).
- AI cars pick a random livery with `isAISelectable` (log string at
  0x135e84c).

#### Unlocks (seen)
- `Garage::IsLiveryVisible` 0x154bd60: a record with
  `bPlayerVisibilityLocked` = 0 is always visible; otherwise visible only if
  its `name` is in the garage vector +0x310 = save
  `m_customisationVisibilityUnlocks.m_vLiveries` (names like
  `05_2018_ferrari_488_gt3.livery`). Paint screen loops all records
  (0xd8d12c / 0xd8ee64) and filters with it.
- Grants: reward extras above (TTC rewards in events.dat, sets via
  livery_sets.bin.nct). No server "livery catalogue" subsync was found;
  the catalogue is game data. (RemoteGarage Approve/Ban are EA moderation,
  not a catalogue.)

#### New livery by data only? (inferred, untested)
- Yes in principle: liveries are per-car data files plus textures, all
  delivered through the asset update (10449 list → `.depot/`). Add a record
  to `data/liveries/<car>.liveries.bin.nct` (+ string table if names go
  there) and its texture(s) under `vehicles/<car>/livery/`, all four GPU
  names (§2.2). `bPlayerVisibilityLocked`=0 shows it to everyone; =1 needs
  the name in `m_vLiveries` (reward or save edit).
- Needs first: decode a real `.liveries.bin.nct` + `liveryStringTable`
  (from a phone; we have none in the repo) and write an encoder.
- **Append only.** cc_cust carries an index, not a name: inserting a
  record shifts every later index on phones with the new data, and phones
  without it would map an index past their list → "No valid livery found
  ... Defaulting to livery 0" (string 0x4052e1).
- "Reloading vehicle livery data as we downloaded something." (0x3eca80)
  suggests the manager re-reads livery data after a download in-session
  (not traced).

### 2.2. Textures (per GPU)
- Known file: BMW M4 GT3 `_ext.etc.dds.z` = u32 size + zlib(DDS ETC1,
  1024², 11 mips, 699,192 B) (confirmed in game, docs/liveries.md).
  Other GPUs: `.atc.dds.z` (Adreno), `.dxt.dds.z` (Xclipse), `.ptc.pvr.z`
  (PowerVR); list lines must name all four (asset-download §9).
- Baked livery (base + vinyls) render target size per device profile
  `CUSTOMISATION_LIVERY_TEXTURE_SIZE` (0xc7e94c; game/eds: Low/Mid 512,
  Mid2/High/XtraHigh/UltraWide 1024).
- One format for every GPU? Options (all untested):
  a) uncompressed DDS (no FourCC, RGB/RGBA masks; loader accepts it; flags
     ship RGBA4444 under `.etc.dds.z`) written under the three DDS names;
     PowerVR's `.ptc.pvr.z` needs a PVR container → not covered by a DDS.
  b) `.rgb.pvr.z` (format table id 54, kept on every GPU; EA gradients use
     it, PVR v2). Whether a livery texture path resolves to `.rgb.pvr.z` is
     not traced.
  c) ETC1 bytes under all names: GL ETC1 is on nearly all GPUs, DDS loader
     picks by FourCC not by name — but `.ptc.pvr.z` again needs PVR.
  Cost of a/b: 4–6× the GPU memory of ETC1 per texture (1024² RGB565 with
  mips ≈ 2.8 MB vs 0.7 MB ETC1).
- PNG round trip: `rr3_livery.py` does PNG ↔ ETC1 `.etc.dds.z` only (copies
  the original header). A server pipeline needs ATC, DXT1 and PVRTC (or a
  PVR-wrapped uncompressed/ETC1) encoders too, plus size/mip checks.

### 2.3. cc_cust and which cars are locked
- cc_cust = `CarCustomisation` Ver6/Ver7 (serialiser 0xc9cc58): Ver6
  `m_nCCMemberId`, `m_sCCMemberName`, `m_sCCSyncServer`, `m_nCarId`,
  **`m_nPaintJobIndex`**, `m_nWheelStyleId`, `m_nTyreStyleId`,
  `m_fTyreRatio`, `m_fFrontWheelWidth`, `m_fRearWheelWidth`,
  `m_nSuspensionTypeId`, front/rear heights, `m_decalData.m_vDecals`,
  `m_bFactoryDecalsRemoved` (+0x44), `m_bPristine` (+0x38); Ver7
  `m_bCanPaintBaseTexture` (+0x45). So **the selected official livery
  travels in OMP** (as an index), together with the vinyls (seen).
- Category buttons (0xd5af94 loop): Paint and Vinyls are created for
  every car (`0x101` at 0xd5afb8); Wheels / Tyres / Ride height depend on
  CarDesc bytes +0x329 (and 0x12bb6e4), +0x32a, +0x32b (and a global). So
  the car file can hide wheels/tyres/ride height, not paint or vinyls
  (seen).
- Count of official-only cars: not determined (needs the livery files).

#### Extra: what stops the editor on official-livery cars
(a) Data or lib? **No car-level vinyl lock was found in the lib.** What
    exists:
    - per-livery data flags `decalable`, `promotionalLivery`,
      `canPaintBaseTexture`; the only readers of `decalable` are
      0xca3934 / 0xca39e0 ("vinyls allowed = decalable && !promotional"),
      for which **no caller was found** (no bl/b, adr, adrp or relocation)
      — dead or reached in a way this scan misses;
    - entering Vinyls (category 2, 0xd5b9a4..0xd5bce8): if the paint
      index ≥ 0, the car has no custom vinyls, it is not a preview
      (`Car+0x8e`) and `m_bFactoryDecalsRemoved` is 0, a popup comes up:
      livery `canPaintBaseTexture` = 1 → GAMETEXT_PLACE_DECAL_ON_LIVERY
      "choose to keep or clear the current livery" (Keep / Clear /
      Cancel); = 0 → GAMETEXT_REMOVE_FACTORY_DECALS_MESSAGE "all official
      vinyls must be removed. Proceed?";
    - choosing an official paint with vinyls on the car:
      GAMETEXT_FACTORY_PAINT_REMOVE_DECALS_MESSAGE (0xd8dd44);
    - GAMETEXT_CUSTOMISATION_CALLOUT_CANT_APPLY_DECALS ("You cannot apply
      vinyls to an official livery. Respray your car…") is in the game
      text but not referenced by lib code (maybe a .gui layout, or
      unused).
    So the lock is most likely data: the car's livery list (no plain
    paint records for motorsport cars → nothing to "respray" to) and the
    flags above. A data-only change (add a paintable/decalable record,
    or set `canPaintBaseTexture`) should change it, untested. Needs: an
    in-game look at the Vinyls tab on a motorsport car, and its
    `.liveries.bin.nct`.
(b) Vinyls over an official livery: yes when the livery has
    `canPaintBaseTexture` and the player picks Keep (the baker draws
    vinyls into the livery render target; 0xc806fc iterates
    canPaintBaseTexture liveries). With it = 0 the official decals are
    removed first (`m_bFactoryDecalsRemoved`). Inferred from the popups;
    the baker's use of the flag not traced.
(c) cc_cust holds paint index + vinyl list together (seen). The 300 limit
    (`rr3_vinyl_limit.py`) is only the editor's add check; the cc_cust
    loader (0xc9d458) has no clamp, so an opponent's file with more vinyls
    still loads and bakes (vinyl-limit.md §3).

### 2.4. Overrides
- A texture replaced in `.depot/` is the file for that path, so every
  car instance using that livery record on that phone (own car, AI,
  opponents, showroom) shows it (inferred: textures are loaded by path,
  0xc8c24c; `CarCurrentTextures::loadTexturesFromXMLNode`).
- Per-opponent textures: only by giving each custom paint its own livery
  record + texture name (all phones hold all of them); the opponent's
  cc_cust index then selects it. No per-instance texture source (URL,
  member id) exists in the livery path → a different-file-per-opponent
  scheme without shared records needs a lib patch.

### 2.5. Per-player delivery
- CC: `AssetSets.reply_10449(member, iphone, build)` picks the set per
  request: tester member ids or build labels (`--asset-testers`, v6.50
  #1082) → test set; iPhone → ios set; else main. GETs are served by md5
  from any set. Per-member sets (e.g. main + that member's own files)
  are possible in CC code-wise (new class), but each distinct file set is
  a new list md5 + pack (R2 cache per set).
- Per-member assets only change that member's phone: others never see
  them. Going back needs EA's file served again (update list marks paths
  overridden, asset-download §11).
- When fetched (seen): QueueAssetsUpdateSync 0xbe7e18 (10449) is called
  from the start-up lambda 0xbeec50, the debug "Check for Asset Updates"
  0xa6e198, and race level loading 0xb05da4 (via 0xbe7e10). It is skipped
  while a min interval (`+0x100`) has not passed. The state in level
  loading that calls it was not traced.

### 2.6. Feasibility in short
- Own-phone custom textures: works today (data swap, confirmed BMW).
- Shared "community liveries" visible to opponents: possible without a
  lib patch only as new livery records in each car's livery file +
  textures in 4 GPU names, delivered to everyone, selected by index in
  cc_cust (already relayed). Costs: every phone downloads every approved
  livery; indices must only be appended; decoder/encoder for
  `.liveries.bin.nct` still to write; per-player visibility via
  `bPlayerVisibilityLocked` + `m_vLiveries` (needs a grant path).
- True per-player textures (Trading Paints proper): lib patch.

### 2.7. Open
1. A real `.liveries.bin.nct`, `liveryStringTable.bin.nct`,
   `livery_sets.bin.nct`, `liveries.bin.nct`, and a motorsport car's
   `livery/` folder from a phone (or devel's zip) to confirm the format.
2. Whether default paint records merge into every car's list, and what
   motorsport cars lack.
3. Callers of 0xca3934/0xca39e0; where CANT_APPLY_DECALS is shown.
4. Which texture variant names a livery path resolves to (`.rgb.pvr.z`?).
5. Whether the livery reload after a download works mid-session.

### 2.8. Tom's refinement: extra "Custom" entries on official-only cars

(a) Where a car's livery list comes from (seen, 0xc8d160 / 0xc8cb50):
- paint index ≥ 0 → record i of the car's own list (manager +0x4c0
  vector) = `data/liveries/<group>.liveries.bin.nct`;
- paint index < 0 → a catalogue paint looked up by id in CarDataManager
  (0xc5cc14: list at +0x58, count +0x50, 0x88-byte entries; probably the
  respray colours from `custom.colours.nct` / paint packs, inferred),
  combined with the car's **record 0** as the base (0xc8d268..0xc8d278),
  cached in a map at manager +0x4e0. So "respray" = record 0 + a colour.
- Adding a "Custom" entry by data: append a record to the car's
  `.liveries.bin.nct` with `canPaintBaseTexture` = 1 (Vinyls then offers
  "Keep"), `decalable` = 1, `promotionalLivery` = 0,
  `bPlayerVisibilityLocked` = 0, `isAISelectable` = 0, and a plain base
  texture (white/grey body) under `vehicles/<car>/livery/`. Up to 3 = 3
  records. Inferred, untested; blocked on decoding a real file (§2.1).
  Paint colour on that record: the record's own `colour` only; whether the
  respray catalogue can recolour a record other than 0 is not seen (the
  code always uses record 0 as the respray base).
(b) "No official livery" today: nothing found that removes the livery
  itself. A negative index (respray) still renders over record 0, which
  on an official-only car is presumably an official livery. The Paint
  category is shown on every car; whether the paint screen offers the
  respray catalogue on these cars was not traced. The "official vinyls
  must be removed" path (`m_bFactoryDecalsRemoved`) strips the official
  decals but keeps the livery's base (inferred from the text). So a clean
  base is easiest as a new data record (a).
(c) How many customisations per car: **one**. Save:
  `m_garage.m_cars.*.m_customisation` (one CarCustomisation per owned car;
  no saved-designs list exists among the save keys: only `m_vPaints`,
  `m_vLiveries`, `m_nPaintJobIndex`, ...). 10545 sends one cc_cust per car
  id; CC keeps the newest per (member, car); StartMatch field 9 has one
  file per player. Switching to an official paint with vinyls on the car
  asks to remove the vinyls (GAMETEXT_FACTORY_PAINT_REMOVE_DECALS_MESSAGE,
  0xd8dd44). So 1 custom slot = the car's normal customisation (works with
  today's save/upload/relay). 2–3 stored designs need a new structure:
  a lib patch (save + editor UI), or a server-side store that swaps them
  in (e.g. via the site and the cloud save), which the game would not
  know about. Several "Custom" livery records alone do not keep separate
  vinyl sets: the vinyls belong to the car, not to the record.

## 3. The Report Livery button

### 3.1. The button

Layout `OnlineMultiplayerResultsScreen.xml` line 91: `ImageButton
id=1385600861 (0x5296975d) id_string="BTN_REPORT"`, image
`rewards/btn_report.png`, label `GAMETEXT_REPORT_LIVERY` = "Report Livery",
symbol "Report Flag". The per-row button `BTN_REPORT_PLAYER` lives in the
leaderboard rows (`LeaderboardTable`, string xrefs 0xdfbd50 / 0xdfbdc4 /
0xdfbe34); its row layout is not among the decrypted files in the repo.

14.0.1 OMP results screen (6.3.0 `OnlineMultiplayerResultsScreen`):

| 14.0.1 | 6.3.0 name | What |
|---|---|---|
| RefreshLeaderboard (check at 0xf38d80, BTN_REPORT show/hide at 0xf3912c..0xf39178) | `RefreshLeaderboard` | per row: if the opponent is not reported (0x15348c0) and its car's decal list (car appearance `+0x49c0/+0x49c8`) is non-empty, set "reportable"; BTN_REPORT shown if any row is |
| GUI handler ~0xf3a3dc | `OnlineMultiplayerResultsTask::OnGuiEvent` | `BTN_REPORT` -> ShowReportButtons (0xf3a510); `BTN_REPORT_PLAYER` -> ReportPlayerPopup(row user id) (0xf3a46c) |
| 0xf3965c | `ShowReportButtons` | per row: hide (0xdfbd9c); show (0xdfbe0c) only if row's car index >= 1 (not you), opponent exists, not reported, car has decals |
| 0xf395f4 | `HideReportButtons` | hides all row buttons |
| 0xf393a0 | `ReportPlayerPopup(slot)` | stores slot at `this+0x344`, driver name from car `+0x5cc`, calls 0xcecd70 with "confirm -> ReportPlayer" |
| 0xf394f0 | `ReportPlayer` | opponent = getOpponent(slot-1) (0x135b9a8); Report(opp[0] member, opp+0x94 car) 0xceceac; clears that car's decals and reloads its textures (0x156b6d4); hides row buttons, re-runs ShowReportButtons |

Confirm popup 0xcecd70 (6.3.0 `ReportInappropriateCustomisation::
ShowReportPlayerPopup`) [S]:
- title `GAMETEXT_REPORT_INAPPROPRIATE_CONTENT` = "Report Inappropriate
  Content";
- body `GAMETEXT_REPORT_CONFIRM_WARNING` = "Are you sure you want to report
  player '%s' for displaying inappropriate content?\n\nFalsely reporting
  players could see you banned from the game.";
- after 5 or more earlier reports (count `> 4`, 0x1534670):
  `GAMETEXT_REPORT_CONFIRM_WARNING_TOO_MANY` = "Falsely reporting players
  could get you banned from the game\n\nAre you sure you want to
  continue?". Only the text changes; there is no cap.
- popup 0x150e920 with a confirm delegate and an empty cancel one; button
  labels not traced.

Where else: the same logic is in a second results screen (6.3.0
`ResultsContainer`: RefreshLeaderboard ~0xf3fe90, ReportPlayer 0xf41780,
popup call 0xf41710, button strings at 0xf43534/0xf43548) and in EA's
remote garage (`YourGarageScreen`: popup 0xefb144/0xefb250, ReportPlayer
0xefb6d0, which strips decals of all shown cars of that member; needs 10607,
which CC doesn't answer). Which modes use `ResultsContainer` was not traced.
Race Selector P2P goes through OMP match creation (StartMatch), so it most
likely uses the OMP results screen [A].

### 3.2. 10565 request and reply

Report(member, car) 0xceceac (6.3.0 `ReportInappropriateCustomisation::
Report(int,int)`) [S]:
1. `AddPlayerToReportedList(member)` (0x1534684, appends to profile
   `+0x1038`, no duplicate check) **before** sending.
2. Body: **u32 reportee member, u32 car id**. No reason, no reporter id
   (the sync session identifies the sender). Request 10565, version 2016
   (0xcecf4c/0xcecf54).
   - member = opponent record `[0]` = roster slot `+0x290` (since MP v0.6
     the CC member id); car = record `+0x94` = the roster car id.
3. Callback: an **empty std::function** (`__f_` = 0 at 0xcecf3c). 6.3.0
   `SubSync::CompleteSync` skips a null callback. So any answer, an empty
   answer, an error or no answer: nothing happens on the phone. The sync
   layer gives every queued subsync an empty blob on failure and marks it
   done (analysis/connection-refusals.md §9.1), so **no retry**.
4. Telemetry event "Report Abuse", type "Inappropriate Customisation",
   with "Reporters CC Member Id" (own id), "Reportee CC Member Id",
   "Reportee Car Id" (0xced004..0xced110). Goes to EA's telemetry, not CC [A].

So CC can answer 10565 with an empty blob (or not at all); the phone reads
nothing. A server-side report store needs no reply format.

### 3.3. "Reported cars" in the 10545 reply

Reader 0xcecb78 (10545 ctor 0xceca74, constant 0x49be48) [S]:
- u32 status; **0 or missing -> failure**: callback gets a null list.
- else u32 n; n missing or < 1 -> success with an empty list;
  else n x u32 car ids.

Callback 0x1548a44 (6.3.0 `Garage::CustomisationUploadSyncCallback`) [S]:
- success: last upload (`+0x218`) = pending time (`+0x21c`);
  `ClearReportedCars` (0x15348b4, profile `+0x1050`), then
  `AddCarToReportedList` (0x153479c) for each id. **The list is replaced
  on every successful reply**, so an empty list un-flags everything.
- both paths: pending = 0, sync server string updated.
- The list is saved as `m_nReportedCarIds`. Ids are car (desc) ids only;
  it is the uploader's own list.

Readers of the list: only `HasCarBeenReported` (0x153490c), called from:
- Car Select: 0x1495a40..0x1495aa4 shows component **0x52d49db9** when
  the selected car is reported, else hides it (6.3.0
  `CarSelectMenu::RefreshLayout`);
- Garage: `MyGarageList::isCurrentCarReported` (0xe57784, vtable slot
  0x1e803f8) -> GarageScreen refresh 0xdde00c shows component
  **0x529eb1ae** when reported.
- Text: `GAMETEXT_CAR_REPORTED` = "This car has been reported" exists in
  the game text but not in the lib, so it is set in a layout; that these
  two components carry it is [A] (layouts not decrypted in the repo).

Nothing else: the owner's livery is not reset, the editor is not locked,
uploads are not blocked, the car still races. [S, by the absence of other
callers; 6.3.0 has the same two callers]

Note: the reply only arrives when the phone uploads (a car changed, or
the first upload). A car flagged later reaches the owner at their next
10545. [S for when 10545 is sent: omp-liveries.md §3.1]

### 3.4. Other moderation hooks

| Item | Where | Relation |
|---|---|---|
| `m_nReportedCCMemberIds` | profile (game+0x478) `+0x1038`, save | reporter's list: whom I reported. Used for: hide their vinyls, hide the report button for them, the TOO_MANY text. Never cleared by code [S] |
| `m_nReportedCarIds` | profile `+0x1050`, save | owner's list from 10545 (§3.3) |
| "Reporters/Reportee CC Member Id", "Reportee Car Id" | 0xced084 / 0xced0b8 / 0xced0e8 | telemetry fields of the report (§3.2) |
| `m_nBlockedUsers` | save (xrefs 0x152e250, 0x152fe14) | 6.3.0 `Character::SetUserBlocked/IsUserBlocked`, called only by `RaceTeamManager` (Race Teams block). **Not related** to liveries [N] |
| 10733 "Get Reported Liveries" | debug `RemoteGarage` 0xa7400c, request 0xa740a0, v3792 | EA staff tool: u32 index -> reply u32 has(>=1), u32 member, u32 car, u32 (not identified); shows that livery, else "No reported liveries left" [S] |
| 10734 "Approve / Ban Livery" | 0xa74374 / 0xa74498, v3797 | body u32 member, u32 car, u32 1 (approve) / 0 (ban) [S] |

EA's design, then: players report -> server queue -> staff review with
10733/10734 -> server flags the car back to the owner in 10545.

### 3.5. Is it hidden on the reporter's phone at once?

Yes, twice [S]:
1. **Right away, results screen:** ReportPlayer 0xf394f0 empties the
   reported car's decal list (appearance `+0x49c8 = +0x49c0`), clears two
   flags (`+0x49d8`, `+0x4988`) and reloads its textures (0x156b6d4).
2. **Later races:** opponent loading 0xb09ff0 (6.3.0
   `game_DoOpponentLoadingBegin`) and 0xb0ad04 (`...Step`) check
   `HasPlayerBeenReported(record[0])`; if true the opponent's
   customisation loses its decals (RacerSpec `+0x80 = +0x78`) and flag
   `+0x88` (Step also clears `+0x38` `m_bPristine`). Record `[0]` is the
   slot unique id = member id (OMP builder 0x135ab54), so this covers OMP
   opponents loaded from the relayed `cc_cust` [S, chain read; same list
   not proven end to end].
- Keyed on the **member**, not the car: all their cars lose vinyls on that
  phone, forever (the list survives in the save and in cloud saves).
- Paint, wheels, tyres, suspension are not touched: only vinyls go.

### 3.6. Open questions

1. Labels of the confirm popup buttons; the `BTN_REPORT_PLAYER` row layout.
2. Which modes show `ResultsContainer` (second results screen); whether
   Race Selector P2P uses the OMP results screen.
3. Text of components 0x52d49db9 / 0x529eb1ae (needs the Car Select /
   Garage layouts decrypted).
4. The 4th u32 of the 10733 reply.
5. Report-only-with-vinyls: an opponent whose livery is paint only (no
   vinyls) can't be reported. Design should accept that or not rely on it.
6. Reporter-side hiding is permanent and per member; a design that clears
   a member after review can't undo it on reporters' phones (only a save
   edit could).

## 4. Templates: in-game export button vs the site

### 4.1. How the log export to Downloads works today

- **No lib part.** `tools/rr3_log_dex.py` (log-dex@v2, `tools/log-dex/src/com/prr/PrrLog.java`)
  adds `com.prr.PrrLog` to `classes2.dex`, started by one guarded
  `invoke-static` at the top of `GetInfo.GetDeviceMacAddress()` (the same
  hook our other dex additions use). No manifest change, no permission.
- The live log goes to `Android/media/com.ea.games.r3_row/prr-log/` with
  plain `File` writes. Only **crash zips** are copied to **`Download/RR3/`**,
  by `PrrLog.toDownloads()` (Java): Android 10+ only, `MediaStore.Downloads`
  insert with `RELATIVE_PATH = "Download/RR3/"`, `IS_PENDING` 1 → copy → 0,
  then keep the newest 3 of its own copies. Android 8–9: no copy.
- **Trigger:** game start only (the PrrLog thread). There is **no on-demand
  export** and no lib → Java channel: the debug menu's `PRR › Log (restart)`
  (entry 204, `rr3_debug_menu.py` settings v7) only sets a bit in
  `files/doc/debug_menu_settings.dat` that PrrLog reads at the next start.
  "Copy the live log on request (debug menu or share)" is listed as a later
  step in `analysis/game-log-file.md` §9.6; not built.
- (Side note: `docs/game-log.md` still says "in no build"; `builds.csv`
  lists `log-dex@v2` in b59–b62.)

So "export like the logs" means: new Java code (a static
`export(...)` method next to `toDownloads()`), plus a way for a lib-side
menu tap to reach it (JNI call, §4.4) or a file the dex picks up.

### 4.2. Current car and its livery in the lib (seen unless marked)

| What | Where |
|---|---|
| game | `[[GOT 0x1f6d5d8]]` |
| current career car index | `ldrsw [game+0xcd8]`, -1 = none (pattern at 0x153db98..0x153dbbc) |
| garage car instance | `[[game+0xae8] + index*24]` (null = none) |
| car id | `[inst+0x40]` (getter 0xca3d64) |
| `CarCustomisation` of the instance | `inst+0x48` (0xca6a08: `add x20,x0,#0x48`, then serialiser 0xc9cc58) |
| customisation fields (serialiser 0xc9cc70, keys Ver6/Ver7) | `m_nCarId` +0x3c, **`m_nPaintJobIndex` +0x40**, `m_nWheelStyleId` +0x4c, `m_nTyreStyleId` +0x50, `m_nSuspensionTypeId` +0x60, `m_bPristine` +0x38, `m_bFactoryDecalsRemoved` +0x44, `m_bCanPaintBaseTexture` +0x45, `m_decalData`/`m_vDecals` (52-byte records) |
| livery for a customisation | `0xc8d39c(carLiveries, cust)`: index = `cust+0x40` (or `cust+0x48` when byte `+0x46` set) → `0xc8d160` → livery object; hero/default livery `0xc8cc88` |
| livery object | name string `+0x130`, displayName `+0x148`, car desc `+0x190` (XML serialiser 0xc8ad30: keys name, displayName, upgradeLevel, heroLivery, decalable, canPaintBaseTexture, ...) |
| livery data | `data/liveries/<car>.liveries.bin.nct` (0xc8dc24), `default.liveries.bin.nct`; textures named in each livery's `textures` node (`CarCurrentTextures::loadTexturesFromXMLNode`, around 0xc8868c); file chosen per GPU by extension (`.etc/.atc/.dxt/.ptc`) |
| render car (race/showroom `Car`) | desc `+0x4938`, livery `+0x4940`, customisation `+0x4950` (set together at 0x156b514); baked textures stored at `+0x3240` (base) and `+0x3388` (mask) by 0x1578ad4 |

**cc_cust file (seen).** The 10545 writer (loop at 0xcec6ec) does, per car:
`snprintf("customisation/%03d", carId)` → `0x139dbb8(file, name,
"customisation", 1, 0x12a59a4() /* .depot dir */, "cc_cust")` →
`0xca6a08(inst, file)` (SerialiseCustomisation) → `0x139ec44(file)` →
`0x139eae4(file, name, "cc_cust")` (write) → map and pack. The player's
own car has **no cc_cust on disk normally** (it lives in `character.2.dat`);
the file exists only as this upload temp. The exact path 0x139dbb8 builds
and whether the bytes are XORed were not traced (`analysis/omp-liveries.md`
§8 lists the same unknowns).

**Baked livery on disk (new find, seen).** `CarLiveryBaker`
(`src/CarLiveryBaker.cpp`) bakes paint + vinyls into a render target and
has a **disk cache**:
- bake 0x155e2a0(out0, out1, car, desc); cache used when the car's flag
  `byte [car+0x49e2]` bit 1 is set **and** `Customisation|Toggle Disk Cache`
  byte (`.data` 0x1f8a10c, GOT 0x1f6e688) is 1 — its initial value is
  **1** (ON). Bit 1 (flags word `+0x49e0` bit 17) is set at 0xc2f0d4 for
  race car index 0 (the player's car); other setters not traced.
- cache dir = `0x12a59a4()` + `/customisation/textures/` (0xc7d624..0xc7d650);
  0x12a59a4 is `files/.depot` per `analysis/asset-pack-merge.md`
  (inferred there). So: `Android/data/com.ea.games.r3_row/files/.depot/customisation/textures/` (inferred).
- names (0xc844d8 / 0xc8467c): `base_<u32>_<carId>_<hash>.rgb.pvr.z` and
  `mask_..._.rgb.pvr.z`; `<hash>` from 0xc9d170 on the customisation; the
  u32 is a counter/time from `baker+0x200` (inferred). In-memory index:
  map at `baker+0x1c0` keyed by car id (lookup 0xc854f0); baker singleton
  `[[GOT 0x1f6f250]]`.
- writer 0xc83ec4: 52-byte **PVR v2 header + raw RGB888** (w×h×3), read
  back with the renderer's readPixels (vtable +0xc0), zlib-compressed
  (0x15b55e8 compressBound, 0x15b54f8 compress), file = **u32 size + zlib**
  (same `.z` framing as the livery textures), `fopen "wb"`. Gated by
  `byte [baker+0x60]` (meaning not traced).
- Size: `CUSTOMISATION_LIVERY_TEXTURE_SIZE` (a game variable; default not
  traced; the bake passes 512×512 at 0x155e37c, so the cache may be lower
  resolution than the 1024² livery texture — to check).
- Also present: Java `CarLiveryBaker.compressTextureToETC1(ByteBuffer,int,int,int,int)`
  (method id stored at `baker+0x290`), used for the in-memory texture,
  not for the cache file (inferred).

The "Saving livery '%s'" function (0xc8c098, writes `<car>/livery/<name>`)
is EA's livery-definition editor save; it has no direct caller (dev/ImGui
only, inferred). Not useful here.

### 4.3. What a minimal export would copy

| Item | How to get it | Notes |
|---|---|---|
| a small text/JSON line: member id, car id, `m_nPaintJobIndex`, livery name (`livery+0x130`) | read fields | enough for the **server** to pick the right official texture |
| `cc_cust` of the current car | reuse the 10545 sequence above with another name (~20 instr.) | same bytes CC already stores from 10545 → server can verify the export against its own copy |
| baked `base_*.rgb.pvr.z` (and `mask_*`) | find in baker map by car id, build path with 0xc844d8, copy file | only if a cached file exists (car raced/shown with this livery, cache ON); raw RGB, trivial to turn into PNG anywhere |
| official livery texture `livery/<car>_ext*.<gpu>.dds.z` | resolve texture name from livery data + GPU extension | not worth doing in the lib: the server has the same data (§4.5) |

**PNG in the lib: too heavy** (confirmed by size, not attempted). ETC1/ATC/
DXT/PVRTC decode + PNG chunks/CRC/filter in asm would be hundreds of
instructions; free cave space is ~1 KB split over 3 places (§4.4).
- **On the phone in Java it is easy**: `Bitmap` + `compress(PNG)` for the raw
  RGB cache; `android.opengl.ETC1.decodeImage` for ETC1 (Mali data). No
  Java decoder for ATC/DXT/PVRTC.
- **On the server it is easy**: `rr3_livery.py extract` already decodes
  ETC1 `.etc.dds.z` → PNG; the raw-RGB PVR cache needs ~20 lines (zlib +
  skip 52 bytes). ATC/DXT/PVRTC decoders don't exist in the repo, but the
  CDN packs hold **all four variants** of every texture
  (`analysis/gpu-variants.md`), so the server can always use the ETC
  variant for the template whatever the player's GPU.

### 4.4. Debug-menu entry, sites and cave size

**Recommended entry: 241 `Customisation|Force Upload`** (handler 0xa709d4):
- handler is 10 instructions (`game+0x478` → 0x152d9d4 → `b 0x153e004(garage, 1)`
  = force 10545 upload of every car); room for a `b cave`.
- label at **0x4309b2, 26 bytes**, copied fixed-length by the initializer
  (0xe1c2f4: `ldur q0,[x9,#0xa]; ldr q1,[x9]`), only reference. A same-length
  label such as `PRR|Export livery         ` (26) works.
- `trim` keeps every `PRR|` label, so it shows in public (limited) builds
  with no new trim version; entry 241 itself is not in trim's list
  (trim keeps 239, 240, 242, 243, 245).
- label ends in no `: `, so no refresh value is needed.
- `rr3_patch_sites.py find`: 0xa709d4..0xa709fc **free**, 0x4309b2..0x4309cc **free**.
- Keeping Force Upload's effect is possible (call 0x153e004 from the cave
  first): the export then also refreshes CC's stored cc_cust.

Not recommended: `RemoteGarage|*` (266–271, dead EA service) — e.g.
`RemoteGarage|Get Reported Liveries` (0x3fea25, find: free) copies its last
bytes from an immediate (`mov w10,#0x7365` "es"), so a label change also
needs a code change.

**Cave size (rough):**
| Part | Instructions |
|---|---|
| current car → instance, car id, paint index, livery name | ~15 |
| serialise cc_cust to a file (10545 sequence; file object on stack, dtor 0x139db30) | ~25 |
| write metadata text (snprintf/fopen/fwrite/fclose) | ~20 |
| JNI call `com/prr/PrrLog.export(String)` (game helper object `[[GOT 0x1f6e540]]`, env 0x12b5d10, find class 0x12b5a04, static method 0x12b5e08, CallStaticVoidMethod via env vtable) | ~25 |
| prologue/epilogue, refresh `b 0xe32728` | ~10 |
| strings (class, method, sig, formats) | ~100 B |
| **total, cc_cust + metadata + JNI** | **~95 instr ≈ 380 B + 100 B ≈ 480 B** |
| + baked-cache copy (map lookup, 0xc844d8, file copy loop) | +~50 instr ≈ +200 B |

Free cave space now (`rr3_patch_sites.py caves`): 320 B at
0x987ec0..0x988000, 208 B at 0x1151bf4..0x1151cc4, 188 B at
0xfeea50..0xfeeb0c, the rest ≤ 24 B. **No single cave fits**; options:
split across the three (≈716 B) with branches, use the 40-byte 241
handler too, or find a new dead function (new scan like the caves table).
Without JNI (native `fopen` straight into `/storage/emulated/0/Download/RR3/`)
saves ~25 instructions but relies on Android 11+ letting an app create
files in `Download/` by path (assumed, untested; fails on Android 10 with
scoped storage, needs the runtime permission on 8–9).

### 4.5. Alternative with no lib change: the site makes the template

What the server already has:
- each member's **cc_cust per car** (CC `--liveries DIR`, `DIR/<member>.zip`,
  ~702k files on 2026-11-25), uploaded by 10545 at every start for changed
  cars → includes `m_nPaintJobIndex` and the vinyls;
- the website login (prr-login) knows the member;
- the game data (all four texture variants in the CDN packs, and
  `data/liveries/*.liveries.bin.nct`).

Flow: player logs in → picks a car from their list (the site doesn't know
the "currently selected" one; the cloud save may, not checked) → server
reads the paint job index from the stored cc_cust → livery data → texture
name → ETC variant → `rr3_livery.py extract` → PNG template.

| | Lib button (§4.4) | Site only (§4.5) |
|---|---|---|
| Lib patch, sites, cave | yes (~0.5–0.7 KB, no single cave fits) | none |
| dex change | yes (export method) | none |
| Build needed | yes | no |
| Works on iOS | needs an iOS patch | same server path |
| Template = official texture | yes (via server anyway) | yes |
| Template with the player's vinyls baked in | only via the baked cache copy (if present; maybe 512²) | no (server would need its own baker) |
| Missing pieces | Java export, JNI call, tests | cc_cust parser (format unverified, omp-liveries §8), `.liveries.bin.nct` parser (none in repo), car picker on the site |

Leaning (for Tom to decide): the site path gives the template with no
build; the lib button only adds "what my car looks like now" (baked
cache) and a one-tap flow.

### 4.6. Open questions

1. What "apply" means: the game has no per-player texture. A server-made
   texture reaches a phone only as game data (asset update into `.depot`),
   which replaces that livery for **every car using it on that phone**
   (AI and OMP opponents too) and needs the phone's GPU format (only ETC1
   encoding exists, `rr3_livery.py import`). Other players would see it only
   if everyone gets it. Needs a design decision first.
2. Is the cc_cust XOR'd with the save key / does it carry the save checksum
   (omp-liveries §8 step 1: look at stored files)?
3. `game+0xcd8` (current career car) vs the car shown in My Garage — which
   one does the player mean by "selected"?
4. Size of the baked cache (`CUSTOMISATION_LIVERY_TEXTURE_SIZE`), and
   whether showroom/garage cars set the cache flag (only race index 0 seen).
5. `byte [baker+0x60]` gate on the cache writer: when is it set?
6. Debug-menu handlers run on the game's GL/main thread (assumed); a JNI
   call from there with the game's helper attaches/gets the env (inferred
   from 0x10e8aa0 `isCheatInputShown`).
7. Android 11+ native `fopen` into `Download/` (assumed) vs MediaStore via
   Java (works today for crash zips, untested on a phone).

## 5. Decoding the livery files (2026-12-09)

Livery data from Tom's phone (Mali, `game/liveries/`, game/README.md),
decrypted with `tools/rr3_nct.py`; car files `game/vehicles/data/`. A
parser that reads all 540 lists to the exact end and writes each back byte
for byte was written for this research (scratch, not in the repo: the format
below is enough to rewrite it; a tool belongs to the patch work of #1593).

Counts: the phone folder holds 541 `.nct` = **539 car lists** + `default` +
`liveryStringTable` (`1962_ferrari_250_gto` is missing, game/README.md).

### 5.1. File formats (seen)

All little-endian. `str` = u32 byte length + UTF-8 bytes, no NUL (reader
0x1375978; F1 display names contain UTF-8, e.g. "Pérez"). `idx` = u32
index into `liveryStringTable` (the loaders do `table[idx]`, 24-byte
std::string entries at manager +0x4f8). No header, version, size or
checksum inside the payload; the `.nct` layer is the usual stream cipher
(re-encrypting the decrypted BMW GT3 file with `rr3_nct.crypt` gives the
phone's `.nct` byte for byte).

#### liveryStringTable.bin (reader 0xc8b9f0)
```
u32 n (2068)    n x str        -> manager+0x4f8 (vector<string>)
```
One global table, no duplicates. Holds texture-slot names (`ext_ext` 1932,
`int_ext` 1939, `ext_wheel`, `int_mat00`...), mesh names
(`LOD_A_BODY_mm_ext`...), material names (`car_paint_matte`...), mirror
slots (`REAR_VIEW` 1942, `SIDE_LEFT`, `SIDE_RIGHT`). **Record names, display
names and texture paths are not in it** (inline strings).

#### default.liveries.bin (reader 0xc8f1a0, into the manager itself)
```
u32 nTex   nTex x (idx slot, str texturePath)     -> 0xc88990(manager, ...)
u32 nMat   nMat x (idx mesh, idx material)        -> map manager+0x590
```
22 default textures (`ext_chassis` = `common/car_chassis.ptc.pvr.z`,
windows, tyre, rotor, interior mats...) and 1867 mesh → material defaults.
**No livery records**: default does not add plain paints to any car.

#### <group>.liveries.bin (reader 0xc8dbd8, into the car's livery set)
```
str group                     must equal the set name (+0x4a8), else the whole file is ignored
u32 nTex  nTex x (idx slot, str texturePath)      set's base textures (0xc88990)
u32 nMat  nMat x (idx mesh, idx material)         set's material map (+0x4f0)
u32 nSlot nSlot x (idx name, f32 a, f32 b)        name must be REAR_VIEW / SIDE_LEFT / SIDE_RIGHT
                                                  (globals 0x1f70500..) -> set+0x508+slot*8 (mirror cameras, inferred)
u32 nLiv  nLiv x record
```
record (name read by 0xc8e02c, fields by 0xc8bc9c; object offsets):
```
str  name                      +0x130   "NN_<group>.livery" (free-form, unique; FE s09 starts at 02_)
str  displayName               +0x148   plain text ("Verstappen", "Custom 1"), may be empty
u32  upgradeLevel              +0x1b4   always 0
u8   heroLivery                +0x1b8
u8   promotionalLivery         +0x1ba
u8   windscreenBanner          +0x1b9
u8   decalable                 +0x1bb
str  swatchImage               +0x1c0   e.g. garage/liveries/livery_swatch_f1_2022_redbull1.png
str  liveryIdentityImage       +0x1d8   e.g. common/nascar_logos/...png
u8   isAISelectable            +0x1f0
str  driverTextureInternal     +0x160   e.g. vehicles/common/arms_gen2.ptc.pvr.z
str  driverTextureExternal     +0x178
u8   canPaintBaseTexture       +0x1bc
u8   bIsPurchaseFree           +0x1f2
u8   bPlayerVisibilityLocked   +0x1f1
u32  colour                    byte0 unused (0 in all 2230), bytes 1..3 = R,G,B -> +0x1b0..+0x1b2
u32  nTex  nTex x (idx slot, str texturePath)     per-record texture overrides (0xc88990)
u32  nMat  nMat x (idx mesh, i32 material)        record material overrides (map +0x198); material < 0 = "" (never in data)
```
Note the field order in the file is not the object order (promotional
before windscreenBanner; driver textures after isAISelectable).

**Merge by name (seen, 0xc8e038..0xc8e100):** for each record name the
loader looks for a record with the same `name` already in the set
(+0x4c0 vector); if found it is overwritten in place, else a new record is
created (0xc8c8c8) and appended. So a record's index (= `m_nPaintJobIndex`)
is its position at first load; appending keeps every old index; reusing an
existing name replaces that record instead of adding one.

Texture paths: `livery/<group>_ext*.ptc.pvr.z` (relative to
`vehicles/<group>/`), `common/...` (relative to `vehicles/`), driver
textures full paths. **Every list names `.ptc.pvr.z`** (14360 of 14366
paths; 5 `.rgb.pvr.z`, 1 `.ptc.pvr`) on Mali data too, while the phone holds
`.etc.dds.z` files: the extension is swapped per GPU at load (inferred;
matches Tom's BMW GT3 `_ext.etc.dds.z` replacement working).

Parser check (seen): `livery_parse.py --check dec` parses all **540**
`.liveries.bin` (539 cars + default) to the exact end and re-serialises each
**byte-identically**; every group string equals its file name; record names
end in `.livery` and are unique within and across files.

### 5.2. Example cars

| car (list) | records | flags of every record | notes |
|---|---|---|---|
| 2021_bmw_m4_gt3 | 1 `01_2021_bmw_m4_gt3.livery` | hero 1, decal 1, canPaint 0, AI 1, free 0, locked 0, colour #c8c8c8 | textures ext_ext/int_ext = `livery/2021_bmw_m4_gt3_ext.ptc.pvr.z`; 73 material overrides (body → `car_paint_matte`) |
| 2021_bmw_m4 (road) | 6, one per factory colour (Sao Paulo yellow #c4c42c, Alpine white, Toronto red #a01008, Isle of Man green, Portimao blue, Black sapphire) | all: decal 1, canPaint 0, AI 1, free 0, locked 0 | each colour is its own full texture `..._ext_<colour>.ptc.pvr.z` |
| 2023_f1_red_bull_rb19 | 2 (Verstappen, Pérez) | decal 1, canPaint 0, free 1 | swatch images, driver textures |
| 2023_chevrolet_camaro_nascar | 17 (8 drivers + 9 `fictional_*`) | decal 1, canPaint 0; fictional ones locked 1 | displayName = driver |
| 2023_formula_e_s09 | 22 teams (`02_`..`23_`) | decal 1, canPaint 0 | 3–5 textures each |
| 2018_ferrari_488_gt3 | 5 | decal 1, canPaint 0; #5 esports locked 1 | |
| 1963_jaguar_etype_lightweight | 6 | **canPaint 1** on all (only car with it) | factory colours with stripes |
| 2024_ford_puma_rally_wrc | 2 | **decal 0**, free 1 | one of the 2 lists with no decalable record |

**What separates official-only from paintable cars is not in the livery
list.** Road paints and motorsport liveries are the same kind of record
with the same flags (decal 1, canPaint 0). The difference is a **CarDesc
flag** in the car file (seen):
- `CarDesc::load` 0xc658f8..0xc6599c reads five u32 (`== 1` → bool):
  `+0x328`, `+0x329`, `+0x32a`, `+0x32b`, `+0x32c`. They sit right before
  the `CAR_MANUFACTURER_*` string (5 x u32 = 20 bytes before its length).
- Paint screen list builder 0xd8cf94: adds every record of the car's set
  that `Garage::IsLiveryVisible` passes (group "OFFICIAL",
  GAMETEXT_CUSTOMISATION_FACTORY_NAME), then **only if `CarDesc+0x328` != 0**
  (0xd8d1a4) adds the paint packs (CarDataManager +0x60) and catalogue
  paints (+0x50/+0x58, 0x88-byte entries, filtered by 0xc99948): the
  "PAINTS" group (GLOSS / MATTE / METALLIC / CANDY). Catalogue paints use
  negative indices (respray = record 0 + paint, 0xc8d160).
- `+0x329/+0x32a/+0x32b` gate the Wheels / Tyres / Ride height buttons
  (earlier research), so `+0x328` = "can respray" (meaning inferred from the
  gate; the read is seen).

`default.liveries.bin` does not merge plain paints into car lists (it has
no records); it only gives default slot textures and mesh materials to the
manager, used underneath every set (inferred: fallbacks).

### 5.3. Counts (seen, all 539 lists / 540 car files)

Livery lists: 2230 records. decalable 1 on 2224 (lists with at least one:
**537**; none: 2, `2024_ford_puma_rally_wrc`, `2024_hyundai_i20_n_rally1_wrc`);
canPaintBaseTexture 1 on 6 records (**1 list**, Jaguar E-type Lightweight);
promotional 26, hero 267, locked 231, AI-selectable 2144, purchase-free
148, upgradeLevel always 0. Records per list: 1 (96 lists), 2 (155), 6
(143), up to 23.

So by the list flags nearly every car is "decalable" and almost none
"paintable". The useful split is the CarDesc flag:

**CarDesc+0x328 (respray catalogue): 0 on 257 cars (official liveries
only), 1 on 283.** By class: Race 230/301 official-only, Supercar 26/154,
Prod 1/85. By category (name patterns; [car-paint-flags.csv](car-paint-flags.csv), column `official_only_category`):

| category | official-only cars |
|---|---|
| F1 (2019–2024 grids, 1951/1995/2014 Ferrari F1) | 67 |
| GT3 / GT4 / GTE / RSR / other race (incl. BMW M4 GT3 483, 488 GT3 321, 250 GTO, F40 LM, 500 TRC) | 47 |
| NASCAR | 42 |
| Formula E | 41 |
| Road cars (Supercar/Prod class): 21 Ferraris, Maserati GT MC R3, Mazda Furai, Porsche 911 Turbo S, BMW M3 E30, Rimac Nevera, Lotus Evija X | 25 |
| Prototype / LMP / hypercar | 21 |
| Supercars (AU V8) | 9 |
| Rally / WRC | 3 |
| DTM | 2 |

Not official-only although motorsport: e.g. Z4 GT3, SLS GT3, 962C, 787B,
XJR-9, Oreca 07, F1 Academy 2019, Formula E SRT/Gen3 show car (paints 1).
Flag combos: 248 cars 00000, 245 cars 11111, rest mixed. Mapping car file
→ livery group is by mesh group name (not in the car file for most cars;
the name match used for the counts is fuzzy, not reliable for Formula E).

### 5.4. Appending "Custom" records (inferred, untested)

Feasible as data: an encoder is the parser's `serialise()` plus an append.
Scratch proof (not kept in the repo): BMW M4 GT3 1935 B → 4371 B with 3
records `02..04_2021_bmw_m4_gt3_customN.livery`; re-parses; the original
record is unchanged; the untouched file re-encrypts to the phone's `.nct`.

Fields a Custom record needs:
- `name`: new, unique (never an existing name: it would overwrite that
  record). Keep the `NN_<group>...livery` style; append after the last
  record so indices of existing records don't move.
- `displayName`: inline string, e.g. "Custom 1": **no string-table entry
  and no game text needed**. (The list group header is "OFFICIAL" for every
  record; the item text reads `+0x148`, 0xd8dac8.)
- flags: `decalable 1`, `canPaintBaseTexture 1` (Vinyls then asks
  Keep/Clear instead of "official vinyls must be removed", and the baker
  0xc806fc only prepares bases for canPaint records), `promotional 0`,
  `hero 0`, `windscreenBanner 0`, `isAISelectable 0` (AI picks random
  AI-selectable records), `bPlayerVisibilityLocked 0` (visible to all; 1
  would need the name in `m_vLiveries`), `bIsPurchaseFree 1` (else priced
  like an official paint, inferred), `upgradeLevel 0`.
- `colour`: the swatch colour shown when there is no `swatchImage`
  (0xd8eb84 uses `+0x1b0`); white `0xffffff00`.
- textures: reuse the existing slot indices (`ext_ext` 1932, `int_ext`
  1939, same as every record), path `livery/<group>_ext_custom<N>.ptc.pvr.z`;
  the file itself under `vehicles/<group>/livery/` in the GPU names.
  **No new string-table entry** unless a new slot/mesh/material name is used.
- material overrides: copy record 0's (BMW GT3: 73, body → `car_paint_matte`)
  or none (road cars use none on some records).

Re-encoder must keep: the group string; every u32 count matching its list;
string lengths in bytes (UTF-8); field order (file order, not object
order); colour byte 0 = 0; the header texture/material/slot lists as they
are; append-only records; `.nct` re-encrypt (no checksum inside; the
asset-update list md5 changes).

Limits found here:
- On official-only cars (`+0x328` = 0) the Custom records are listed under
  "OFFICIAL" like the others; no respray catalogue, so the Custom base
  colour is whatever its texture is (plain base texture per slot; colour
  changes = more records or vinyls).
- Alternative not tested: setting CarDesc `+0x328` = 1 in a car file turns
  on the PAINTS catalogue for that car (respray = record 0 + paint,
  0xc8d160). How a respray is drawn over a full official texture (record
  0) was not traced, so it may tint the official art rather than give a
  clean base.
- Vinyls belong to the car, not the record (earlier research): several
  Custom records still share one vinyl set (phase 2 lib patch).

### 5.5. Baked cache file (seen)

`base_1773443572_171_<hash>.rgb.pvr.z` (car 171, 2014 Corvette Z51):
u32 3145780 + zlib → 3145780 bytes = 52-byte **PVR v2** header
(`hdr 52, h 1024, w 1024, mips 0, flags 0x10015, datasize 3145728, bpp 24,
masks R 0xff0000 G 0xff00 B 0xff, A 0, "PVR!", 1 surface`) + raw pixels.
Pixel format 0x15 = OGL RGB888 (bytes R,G,B); flag 0x10000 = vertical flip
(stored bottom-up: the PNG reads correctly only after flipping rows).
All 78 `base_*` are **1024 x 1024 RGB888**, all 78 `mask_*` **512 x 512
RGB888**, no mips. Converted to PNG for a check: the base shows the car's UV layout with
its red vinyls; the mask is an R/G/B material mask.

### 5.6. Open
1. What Clear (Vinyls popup) and `m_bFactoryDecalsRemoved` draw: maybe the
   record's `colour` as a flat body (not traced).
2. How a respray (index < 0) renders record 0's texture.
3. Whether the loader tolerates a texture path whose GPU file is missing
   (Custom texture not yet downloaded).
4. Car file → livery group (mesh group) mapping source.
5. In game: does an appended record show, sort last, and take vinyls.
