# character.2.dat (RR3 career save)

Samples: **a** = `saves/outdated/character.2.dat` (1,395,616 B, edited) and **b** (1,375,581 B, original, not kept in the repo). Current save: `saves/reference/character.2.dat` (4,453,886 B, re-uploaded 13:09 UTC as the reference) plus `saves/reference/player_profile.2.dat` (settings only, same XOR key, no checksum). Platform/build unknown; file **a** records a `14.0.1 Offline v260815` build in its version history.

## Encryption

Whole file XORed with a fixed 64-byte repeating key (see `tools/rr3_dat.py`). Same key for every sample. Found by taking the most common 64-byte aligned block (appears ~900x, i.e. key ^ zeros).

**Checksum:** the last byte of the decrypted file is the XOR of all bytes before it. The game silently ignores a save whose checksum is wrong and keeps its previous data, so any edit must recompute it (`rr3_wallet.py set` does). The header also stores the file size.

## Layout (decrypted, partial)

| Offset | Type | Meaning |
|---|---|---|
| 0x00 | u32 BE | magic `abcffcba` |
| 0x04 | u32 BE | format version (5) |
| 0x08 | u32 BE | total file size |
| 0x0C | u32 BE | probably number of field names (a=908, b=904) |
| 0x10 | u32 BE | unknown (a=0x1172b, b=0x111b8) |
| 0x14 | ... | name table |

- Plain field names: `name\0` + LEB128 id (e.g. `m_CurrencyWallet.m_Gold.m_Balance.nValue`).
- Array fields `IDX:[id].<field>` / `XXX:[id]`: `name\x01` + LEB128 count + (index, LEB128 id) pairs.
- Value records seen in the data section: `<LEB128 key> 00 <scope 01|02> <type> <payload>`; type `03` = C string, `04`/`81` = LEB128 ints, small types (`00`,`01`,`08`,`09`,`11`) look like inline bools/small values. Key→name mapping not solved yet, so balances are not decoded.

## a vs b

Identical (after decryption) up to 0x3a4f0; differences from there on are caused by different array sizes shifting everything.

| Table | a | b |
|---|---|---|
| `IDX:[id].nCarID` / `eVipTier` / `ePendingState` | 25 | 3 |
| `IDX:[id].m_bSeenIntroPopup` / `m_bShownLoanedCarPopup` | 693 | 36 |
| `IDX:[id].m_totalXp`, `xpThisLevel`, `m_PendingXp` | 9 | 7 |
| `IDX:[id].m_credits`, `m_nProductId`, `m_sProductName` | 2 | absent |
| `VER:[id]` (version history) | 11 (adds `14.0.1 Offline v260815`) | 10 (last `14.0.1`) |

Strings only in **a**: product names `R$ 5000000` and `Gold 1019` (with a hash `1d13ca77…`), two `MDollars 3000000` reward entries. Event/round lists (`20xx_ROUND_nn`) contain the same names in a different order, and the f1_2020_monza / spa / gte_2020_lemans entries differ.

Reading: **a** looks like **b** after being loaded in an offline 14.0.1 build, which added two purchase-style grants (5M R$, 1019 gold), two 3M M$ rewards, and many more car entries. This is inferred from strings and table sizes, not from decoded values.

## Wallet values (solved)

Wallet fields are records `<field id u16 BE> 00 01 05 00 00 00 08 <8 bytes>`, where the 8 bytes are the value (u64 LE) XORed with a key that depends on the field kind (Balance, TotalPurchased, ...) and is shared by Gold, M$ and R$. Keys are in `tools/rr3_wallet.py`. The Balance key was confirmed against an in-game screenshot of `saves/reference/character.2.dat` (M$ 23,651, R$ 2,073,113, Gold 1,511), and all three decode exactly.

The edited save in `saves/outdated/` decodes to Gold 21,065, R$ 5,675,004 and M$ 3,007,269. The editor also raised TotalPurchased (R$ +5,000,000, M$ +15,000,000, Gold +26,774). `rr3_wallet.py set` does the same.

`saves/edited/character.2.dat` = current save with Gold 50,000, R$ 10,000,000 and M$ 10,000,000 (16 bytes changed).

## Object tree (solved)

After the name table the data is a list of objects. Object 0 is the root; then a u32 count and that many more objects. Each object is a u32 record count followed by records `<u16 BE field id (+2 bytes when bit 15 is set)> <type> <payload>`. Types: low 3 bits `0` = bool/small value (`t>>3`), `1` = int (`t>>3`, or LEB128 when `t & 0x80`), `2` = float32 LE, `3` = C string, `4` = object ref (LEB128; ref r = object r+1), `5` = u32 BE length + bytes. Field ids map to names through the name table, including `IDX:[n]` slots used for array/map entries. Objects hold no absolute offsets, so values can change length; only the header file size (0x08) and the trailing checksum need updating. Parser: `tools/rr3_events.py`.

## Event progress

`m_careerProgress.m_mEventProgress` is a map (`size`, `mapV2`, `keys`, `values`) from event id to a record: `m_bestResult` (finish position), `m_bestScore`, `m_bestRaceTime` (ms), `m_completionTime` (minutes since 1970, UTC), `m_bCompleted`, `m_bPreviouslyCompleted`, `m_nTotalRaceTimeMS`, `m_nSeasonId`, `m_nGameVersion` and a few unused flags. Only the first `size` entries are live. The save behaves like a persistent key store: slots a smaller, later save no longer writes are left behind. In Tom's current save `size` = 55 (his own 2014 career plus the races of 2026-10-05) and the other 31,482 slots are stale copies from the community "everything completed" save, which has `size` = 31,537 with every slot live. The other career maps show the same pattern (e.g. `m_nSeenEvents` 64 live of 26,358).

One stale entry (event 56858) has the state the game writes for a re-opened event: everything zeroed, `m_bCompleted` = 0, `m_bPreviouslyCompleted` = 1. `rr3_events.py reset` writes that same state for the chosen ids (all duplicate entries included).

Event ids carry no names or series/tier. That mapping is in the game data (`data/events.dat.nct` in the files zip), not in the save. Related save maps: `m_TierID2UnlockedTime`, `m_mStreamProgress`, `m_mStreamUnlocked`, `m_nSeenEvents`/`Tiers`/`Series`; resetting events does not touch them, so series stay unlocked.

Reference files: `saves/community/character.2.dat` (community "everything completed" save), `tables/event-ids.txt` (its 31,537 event ids, the start of an event index) and `analysis/live-events.txt` (Tom's 55 live events, `rr3_events.py list` output).

## Event index (series / tier per event)

The game's event database is `data/events.dat.nct` (on device under `files/.depot` or `files/apk`). `tools/rr3_nct.py` decrypts it: RC4 with a fixed starting S-box and 133 dropped steps, key in the library (details in the script). Decrypted it starts with `RRCE`, version 0x82; `tools/rr3_event_index.py` parses its 21,767 tiers and 50,374 events (format from the loader at 0xc74fb8, tier reader 0xc6da90, event reader 0xc678b8) into `tables/event-index.csv`: event id, series id and key, readable series name, tier id, position in tier, track, laps, event type. Series names are derived from text keys like `SERIES_TITLE_JAPANESE_SPORT_SHOWDOWN`; the translated names are in another file. 31,536 of the community save's 31,537 event ids are in the index (69361 is not).

Confirmed in game 2026-10-07: a series reset shows its events at 0%, not completed. `reset` also removes the events from `m_careerProgress.m_nSeenEvents` (list of event ids, live part = `size`), which is what drives the "new" badge.

`rr3_events.py series FILE` lists played events per series; `reset --series ID` / `--tier ID` reset every played event in that series or tier; `--all --keep-series ID` resets everything except the listed series. Series unlocks and `m_mStreamProgress` are left alone.

## Garage cars and VIP

`m_garage.m_cars` holds one slot per car, as consecutive record triples: `IDX:[n].*m_pCar` (car object), `IDX:[n].m_nTimesRaced`, `IDX:[n].m_nTimesWon`. Only the first `m_garage.nCarCount` slots are live (Tom's save: 33 of 540; the other 507 are stale VIP, fully upgraded copies from the community save, which has 540 live, all enabled and VIP). Per car: `m_carDescId` (car id in the game data), `m_bEnabled` = owned (only 4 of Tom's 33 are set: 352, 114, 7, 61; his garage shows 3/297 Road and 1/243 Motorsport, i.e. 4 owned of 540, confirmed 2026-10-07; the other live slots are cars he raced or drove without owning, e.g. 381 with 20 races), upgrade levels in `m_PowerPlayerState.m_Upgrades.m_upgradeCurrentStage` (`IDX:[k]` per category, plus `TIME:`/`WAIT:` timers) and the VIP flag `m_PowerPlayerState.m_Upgrades.m_bVIPService` (a one-byte bool, 0x00/0x08, so toggling it shifts nothing).

`m_vDelayedVIPCarSelectionStack` (`nCarID`, `eVipTier`, `ePendingState` per entry) is a queue of pending VIP car rewards, not the VIP state itself; it is the table the earlier a/b diff saw grow from 3 to 25. The "VIP all cars" edit in sample **a** did both: `m_bVIPService` set on 25 of its 80 cars (b: 0) and the same 25 car ids added to this stack. Whether the flag alone is enough is what the vip-car-114 test checks.

Small ints (type byte low bits `001`, no 0x80) appear to store value + 1: the 5-entry VIP stack has `size` 6, unset timers read 1, a fresh car's upgrade stages read 1. LEB128 ints are stored as is (`nCarCount` 33 = 33 live slots). `rr3_cars.py list` shows the decoded values.

Car names are not in the save; see "Car names and ownership" below.

`tools/rr3_cars.py list FILE` / `vip IN OUT --car ID ... [--off]` (or `--all`). Test save: `saves/test/vip-car-114/` on project files = Tom's reset-all-but-lemans save with VIP on car 114 only (2 bytes changed: the flag and the checksum). CONFIRMED in game 2026-10-07: car 114 (Nissan Silvia) shows as VIP, so the flag alone is enough; the delayed VIP stack is not needed.

### Car names and ownership

`tables/car-index.csv` = car id -> name, year, make, model, F1 team and source file name, built by `tools/rr3_car_index.py` from the game's `vehicles/data/cardesc.list.nct` (decrypts with `tools/rr3_nct.py`; then a list of u32 LE length + `<id>_<year>_<make>_<model>.bin`). See `docs/car-index.md`. 540 entries, the same 540 car ids as the save's slots. Car ids below 15 are small ints in the save and so stored as id + 1 (the 370Z, id 8, is stored as 9); `rr3_cars.py` decodes them. Confirmed in game 2026-10-07: car 114 = Silvia, 8 = 370Z (Z34).

`rr3_cars.py own IN OUT --car ID`: a live, unowned car only gets `m_bEnabled` set; a car with only a stale slot is swapped into the first stale position together with its `m_customisationInventory` entry, and `nCarCount`/`nInventoryCount` go up by one (it arrives as the stale copy, i.e. fully upgraded and VIP). Both cases CONFIRMED in game 2026-10-07: `saves/test/own-challenger-34/` (Challenger owned, not VIP) and `saves/test/own-370z-8/` (370Z owned, VIP, maxed). Next test: `saves/test/own-cobalt-2/` = the 370Z save plus the Cobalt SS.

`rr3_cars.py stock IN OUT --car ID` (or `own --car ID --stock`) sets every upgrade level and its TIME/WAIT timer of a live car to 0, as on a never-upgraded car, and leaves VIP alone, so a car can be VIP without being maxed. CONFIRMED in game 2026-10-07 with `saves/test/own-cobalt-2-stock/` (370Z save plus the Cobalt SS, VIP, no upgrades).
