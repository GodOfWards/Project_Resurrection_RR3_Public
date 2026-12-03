# Weekly Time Trial (research, 2026-10-27)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues: #190 (research), #191 (design). Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing patched, captured or tested in
game. "Inferred" marks what the code suggests but was not followed to the
end.

Question: online multiplayer, asset downloads and leaderboards work. What
does a Weekly Time Trial (WTT) need on top of that?

## Short answer

- **A WTT is not a server schedule.** It is a Limited Time Series (LTS) of
  sub type 2 ("competition") with a WTT flag, defined in
  **`data/events.dat.nct`** with its own start and end times. The game shows
  it while the clock is inside that window.
- **The schedule string we credited to WTT belongs to Online Multiplayer.**
  `OnScheduleSyncComplete: OK week %d track %d laps %d reward %d`
  (0x421625) is printed at 0x12e35d8 from the OMP schedule record (week
  `S+0`, track `S+4`, laps `S+0x20`, reward `S+0xb0`, the 10536 layout in
  [online-multiplayer.md](online-multiplayer.md)). Its caller 0xf71160 sits
  between the 10536 writer 0xf710f0 and reader 0xf711fc. The old note in
  [libRealRacing3.so.md](libRealRacing3.so.md) is corrected.
- **The result upload is the normal one.** `CompetitionUploadResultTask`
  (vtable 0x1e4a018, body 0xf4d694) builds its upload with 0xf4b520, the
  same 10451 race results builder `UploadResultTask` uses. Our server
  already answers 10451.
- **Rewards come from a data file**, `data/ttr.dat.nct` (the "LTS
  Competition Rewards File", loader 0xc33f74). No reward subsync was found
  in `CompetitionRewardsTask` (0xaf976c). How the rank that picks a reward
  is found is not traced.

- **Tom's `events.dat` holds the whole run** (section 4): 384 WTT LTS
  records, one a week from 2018-08-21 to 2025-12-15, all past. Schedule:
  [wtt-schedule.csv](wtt-schedule.csv).
- **Rewards are paid by leaderboard percentile** (`ttr.dat`, section 5), so
  the game needs the player's rank among all entries.

So, inferred: a WTT needs a window that covers today (new dates in
`events.dat`, or a lib change), and leaderboard answers that give a rank.
Nothing new on the server has been shown to be required yet. That is
untested.

## 1. Where LTS series are loaded

| Address | File | What |
|---|---|---|
| 0xc76610 | `data/events.dat.nct` (CareerEvents loader, string at 0xc768bc) | calls the **LTS series parser 0xc32f70** on the LTS object (`singleton(0x10ab914)+0x5e8`) |
| 0xc771cc → 0xc341ac | `data/ltscol.dat.nct` | LTS collections (groupings, below) |
| 0xc770c0 → 0xc33a98 | `data/lud.dat.nct` | LTS UI folders and assets ([gui-format.md](gui-format.md)) |
| 0xc78190 → 0xc33f74 | `data/ttr.dat.nct` | competition rewards ("LTS Competition Rewards File has incorrect version", 0x46a757) |

### 1.1 LTS series record in `events.dat` (parser 0xc32f70)

u32 count, then per series (u32 little-endian, "str" = u32 length + bytes,
"byte" = 1 byte):

| # | Type | Stored at | Meaning |
|---|---|---|---|
| 1 | u32 | key | career stream index. Must be < stream count and the stream (stride 0x138) must have type 7 at `+0x30`, else `LTS's series index %d is out of range.` / `Invalid series in LTS data. Series index %d is not a limited time series.` and the series is skipped |
| 2 | u32 | rec `+0x00` | **sub type**: 0 = plain LTS (inferred), 1 = community, 2 = competition. ≥ 3 logs `Loaded an LTS which has an undefined sub type` and is clamped to 2 |
| 3 | u32 | window `+0x00` | **start** (unix time, inferred from the events.dat dates) |
| 4 | u32 | window `+0x08` | **end** (read as "endTime" at 0xa2d124) |
| 5 | byte | window `+0x18` | unknown |
| 6 | u32 | window `+0x10` = start − this | lead time: window `+0x10` is the moment before the start (announce/preview, inferred) |
| 7 | str | rec `+0x20` | UI folder, e.g. `limited_time_series/koenigsegg` |
| 8 | str | rec `+0x38` | unknown; rec `+0x68` = 1 when this is not empty |
| 9 | str | rec `+0x50` | unknown |
| 10 | u32 | rec `+0x10` | **registered competition**: 0 CRI, 1 Formula E TTC, 2 Road to Riyadh TTC, -1 none (every WTT). Picks the sign-up descriptor 0xa32960; only 0..2 create `CompetitionUploadResultTask` and so upload the ghost ([leaderboard-ghosts.md](leaderboard-ghosts.md) §3.3, #392) |
| 11 | byte | rec `+0x70` | **WTT flag** (with sub type 2: GUI folder `limited_time_series/weekly_time_trial`, mail header `_WTT`) |
| 12 | byte | rec `+0x71` | unknown |
| 13 | byte | rec `+0x72` | unknown |
| 14-19 | str ×6 | rec `+0x78`, `+0x90`, `+0xa8`, `+0xc0`, `+0xd8`, `+0xf0` | unknown |

Record size 0x108. rec `+0x08` points to the 0x20-byte time window (vector
at LTS object `+0x00`), rec `+0x18` to the career stream. A map from the
stream id (stream `+0x10`) to the record index is filled at 0xc33730.
0xc3542c (about 100 callers) returns the record by index; 0xc353f8 copies
the window.

This matches the earlier finding that `events.dat` holds the older LTS
folder strings after unix times ([gui-format.md](gui-format.md)).

### 1.2 `ltscol.dat.nct` (parser 0xc341ac)

u32 version (must be 0, else an error with the value), u32 count, then per
entry (0x48 bytes): str, str, u32 n, then n × (u32, u32, str, str).
Meaning not traced (collections of LTS, inferred from the name).

## 2. When a series is live

The window getters add one global offset (`[GOT 0x1f6e550]` → 0x1f9b560) to
the stored time: 0xc32670 (start), 0xc32688 (end), 0xc326a0 (lead). The
offset is 0 normally (cleared at 0xa66e30). It is written only by:

- the debug menu's WTT / TTC / LTS page (0xe4fe6c, 0xe500dc, 0xe50240):
  offset = now − a series time, which moves that series to "now";
- 0xcfdf30 (from 0xcfd9d8): when a flag at `+0x1318` is set, it shifts the
  times so LTS stream 221 (0xdd) is current. What sets the flag was not
  traced.

"Now" is 0x14163f4: with the byte at `[GOT 0x1f6dcf8]` set it is
`time(NULL) + [GOT 0x1f6e5b8]`; the other branch (inferred: a server
time) was not followed.

**Consequence:** EA's last `events.dat` has only past windows, so no WTT
shows. Either a new `events.dat` (series with current dates, served from
our CDN) or a lib change to the offset would bring one back. Neither is
designed yet.

### 2.1 The live check, and where a rotation patch could go (design #191, 2026-10-27)

**Live check 0xc35608(lts, index, now, x3)** (used by 0xc375a4 when picking
the current WTT):
1. 0xc34d94(record, x3) must pass (an eligibility check, not traced).
2. Plain case: live when `start + offset <= now < end + offset` (window
   `+0x00`, `+0x08`, offset `[0x1f9b560]`).
3. Sub type 0 with string `+0xc0` set: `start + offset <= now`, then
   0xc427a0 decides (inferred: a per-player timer).
4. Otherwise: live if the window's byte `+0x18` (field 5) is set. That's 0
   for every WTT.

Other code reads the same windows (the end time for "ends in", 0xc32688; the
list of candidates at 0xc357c0). **So patching only the check would leave
those on the old dates. Shifting the WTT dates when they are loaded fixes all
of them at once.**

**Proposed hook (not written, not tested):** in the LTS parser, at
**0xc33358** (`sub x19, x24, x21`, lead time). At that point every field of
the record has been read: `w28` = sub type, `[sp+0xa4]` = WTT flag, `x24` =
start, `[sp+0x90]` = end. Both store paths (0xc33368 and the vector-grow path
0xc33510) come after it. A `bl` to a cave would do: if sub type == 2 and the
flag is set, add SHIFT to `x24` and to `[sp+0x90]`; then `sub x19, x24, x21`;
`ret`. That's about 12 instructions (48 bytes). Not in
`tables/lib-patch-sites.csv` (no overlap).

- **SHIFT = 384 weeks = 2,688 days = 232,243,200 s (0xdd7c000).** The 384
  weeks then run again from **2025-12-30 to 2033-04-25**, in the original
  order with the original lengths, right after the real run (which ended
  2025-12-15). This equals the decided `(weeks since 2018-08-21) mod 384` for
  the whole of the second cycle. A fixed constant avoids calling a time
  function while the data loads.
- **Cave space:** the caves listed before had only 20 bytes free each. New
  caves: section 2.2.
- 6 of the 384 WTT event ids are already completed in the community save
  (`tables/event-ids.txt`). Time Trials can be raced again, so this is
  probably harmless (inferred).

### 2.2 New code caves (2026-10-27)

All runs of 12 or more zero words in `.text` were scanned. Apart from the
known 0x1ac0b3c padding, there are four. Each starts right after a `ret` and
ends at a 64- or 128-byte aligned table of crypto-library constants. That's
alignment padding.

| Cave | Bytes | Table after it |
|---|---|---|
| **0x1b4ff08-0x1b4ff80** | 120 | byte-shuffle masks (`01 02 03 00 05 06 07 04 …`) |
| 0x1bb4c88-0x1bb4d00 | 120 | SM4 S-box (`d6 90 e9 fe …`) |
| 0x1bac8f0-0x1bac940 | 80 | Keccak round constants (`1, 0x8082, …`) |
| 0x1c117b0-0x1c11800 | 80 | a constant table |

Checks, against the develified lib: all bytes zero; no b, bl, b.cond,
cbz/cbnz, tbz/tbnz, adr or ldr-literal in `.text` targets any of them; no
adrp of their pages at all; no relocation points into them; no symbol covers
them. They are now in `tables/lib-code-caves.csv`, and
`rr3_patch_sites.py check` passes. **Proposed for the WTT shift:
0x1b4ff08** (`bl` from 0xc33358 is about 15 MB away, well within range).

Sketch of the cave, for the design only (not written, not tested):

```
cmp   w28, #2           // sub type 2?
b.ne  1f
ldr   w8, [sp, #0xa4]   // WTT flag (the bl doesn't move sp)
cbz   w8, 1f
movz  x8, #0xc000       // SHIFT = 0xdd7c000 s = 384 weeks
movk  x8, #0xdd7, lsl #16
add   x24, x24, x8      // start
ldr   x9, [sp, #0x90]
add   x9, x9, x8
str   x9, [sp, #0x90]   // end
1: sub x19, x24, x21    // the replaced instruction (lead time)
ret
```

12 instructions, 48 bytes. x8 and x9 are free at that point (reloaded right
after, at 0xc3335c and 0xc33368). To check in the patch session.

## 3. Competition code (TTC / WTT)

| Class | Vtable (first entry) | Note |
|---|---|---|
| `CompetitionUploadResultTask` | 0x1e4a018 | 0xf4d694 calls 0xf4b520 (the 10451 builder) and 0xf4bafc (also called by the 10451 reply when its flag is 1) |
| `CompetitionRewardsTask` | 0x1e47868 | 0xaf976c: looks up the LTS (0xc33e84, 0xc3542c), then local reward code (0xc3c628, 0xc3c4e8, 0xc3c064). No subsync seen |
| `CompetitionSignupTask` | 0x1e49e98 | 0xb2c42c: if the state from 0x153415c is 2, builds an object with 0x14eab20; else 0xa31f0c. Not traced further |

Other strings: `wtt_championship_unlock_level_override` (Firebase Remote
Config, read at 0x9adb5c and 0x10b1764, inferred: overrides the player
level needed to unlock WTT), `EventMapScreen_WeeklyTimeTrialCompetition.xml`
(0xaf8078), `asset_list_lts_weekly_time_trial_assets.txt` (0xbe8b44),
`Credits Earned in WTT` (0xc3fdcc). The sign-up strings
(`RoadToRiyadh_TTC_SignupEnabled`, `FormulaE_TT_SignupEnabled`,
`GAMETEXT_LOG_IN_REQUIRED_TTC`) suggest sign-up is for the sponsored TTCs,
not WTT (inferred).

## 4. The WTT series in Tom's `events.dat` (decoded 2026-10-27)

File: Tom's `data/events.dat.nct`, md5 `0a21c68abefbfcac00e7387f025e8012`
(the same file `tables/event-index.csv` was built from), decrypted with
`tools/rr3_nct.py` (14,461,497 bytes; not in the repo). The LTS block
(layout 1.1) starts at offset **0xd9b58e** and ends at 0xdb16db. It was found by
scanning for a count whose records all parse; it is the only match.

**805 LTS records:**

| Sub type | WTT flag `+0x70` | Count | What (inferred) |
|---|---|---|---|
| 2 | 1 | **384** | Weekly Time Trials |
| 2 | 0 | 112 | other Time Trial Competitions (TTC, e.g. Formula E, F1 eSports) |
| 0 | 0 | 308 | plain LTS |
| 1 | 0 | 1 | community LTS |

**The 384 WTTs**, all in [wtt-schedule.csv](wtt-schedule.csv):
- One a week, no overlaps, **2018-08-21 00:00 UTC to 2025-12-15 20:00 UTC**.
  Tuesday to Tuesday, 7 days, except early handovers and the Le Mans
  week (see 4.1; the "daylight saving" reading of the 4 h shifts was
  wrong).
- Lead time 0, byte 5 = 0, folder and string 8 empty, u32 10 = -1, bytes
  12/13 = 0, strings 15-19 empty.
- String 9 is the **reward table key** in `ttr.dat`:
  `ttc_rewards_primary_640` (382), `ttc_rewards_bonus_640` (2).
- String 14 is empty in 154 records. The others hold `vp:1000:<season>_ROUND_<nn>:regular`
  (e.g. `vp:1000:2025_ROUND_02:regular`), probably 1000 points toward a
  motorsport season round (inferred).

The record id is the LTS's **career stream index**, not the series id from
`tables/event-index.csv`. Both lists have 384 entries and both go up, so
they were paired in order (index 337 = series 382, ..., 1595 = 1766). That
pairing is inferred, not read from the stream table. Every WTT stream has
one 1-lap Time Trial event with its own event id. Its leaderboard is
probably the normal per-event Time Trial one our server already keeps
(inferred, not traced). The cars allowed are not decoded.

### 4.1 Rotation time (checked 2026-11-03, from `wtt-schedule.csv`)

- **Changeover: Tuesday 00:00 UTC** (Monday 21:00 in UTC-3). 348 of 384
  starts; every week from 2018-08-21 to 2021-07-27.
- **36 early handovers at 20:00 UTC**, from 2021-08-02 to 2025-12-15, about
  every 5-7 weeks all year round, so **not daylight saving**. The week
  before ends 4 h early, the week after runs 4 h longer, and the next
  change is back at Tue 00:00. 34 fall on a Monday, one on Wed 2021-09-08
  (Dubai International ran 8 d 20 h, Red Bull Ring GP Afternoon 5 d 4 h),
  one on Tue 2023-04-25 (Laguna Seca 7 d 20 h, Red Bull Ring GP Dawn 6 d 4 h).
  Why EA did this is not known.
- **Le Mans, June 2024:** three short series: Circuit Day (Tue 06-11,
  2 d), Circuit Evening (Thu 06-13, 2 d), Circuit Night (Sat 06-15, 3 d).
- The last one (Dubai International) ends **Mon 2025-12-15 20:00 UTC**.

A shift by whole weeks (#194) keeps all of this. Clean Tue 00:00 weeks
would need a rule for the Le Mans split.

## 4.2 Serving new WTT dates as an `events.dat` from our CDN (static, 2026-11-03)

Question (#191): can the server change the WTT dates by sending a new
`events.dat`, with the phone keeping the last one offline?

**How the game loads it.** One reader: 0xc74fd0 opens the literal
`data/events.dat.nct` (0x451612) through the generic file loader
0x12bc330 and fails with `Unable to load events.dat` (0x405e9a). No md5 or
signature check sits in that path; the format check is the header word
`0x82` at 0xc750c0. Whether the loader prefers `files/.depot/` over
`files/apk/` was not traced (open question 5 of
[asset-download.md](asset-download.md)). Replaced `.depot` files are known
to load (livery textures, [docs/liveries.md](../docs/liveries.md)).

**How a changed file reaches the phone** (from
[asset-download.md](asset-download.md) §2-4, not tested for a changed file):
1. The game sends the update check, subsync **10449**, to the sync server.
   The reply is an asset list name and its md5. The name set at init is
   `asset_list_updates.txt` (AssetManager `+0x220`), EA's own route for
   patching files after release.
2. md5 different from the local list: the game downloads the list from the
   CDN (`/rr3/live/asset_list_updates/<md5>.txt|.bin`).
3. Files in the list are downloaded, md5-checked against the list and
   stored in `files/.depot/` with a line in the cache list.

So the route is: a list holding `data/events.dat.nct` with its new md5, on
our CDN, plus a 10449 answer from `rr3_cc_server.py` naming it. The server
**does not answer 10449 today**. Only putting the file on the CDN is not
enough: the phone's own list carries the old md5, and a download that
doesn't match it is rejected (`didn't match its MD5, corrupt sync?`).

**Offline.** A downloaded file stays in `.depot` and the cache list; the
game "trusts the cache" (asset-download.md §4), so it keeps the last
schedule with no network. A phone that never got the file keeps EA's
copy (past dates only, no WTT).

**Test 1 (Tom, 2026-11-03, phone):** the only copy is
`files/.depot/data/events.dat.nct`, and the only list naming it is
`files/apk/res/asset_list_base.txt`. So it is a downloaded asset like
any other, part of the base list.

**Test 2 (Tom, 2026-11-03, phone, develified lib, no debug menu):**
`rr3_wtt_dates.py now --event 82870` (LTS index 1520 moved to
2026-11-02 16:33 to 2026-11-09 16:33 UTC; 8 bytes at 0xdaf9b0, file md5
`5339438c1ab5908a691c2ab85d47a64b`), copied over `.depot/data/events.dat.nct`.
- **The edited file loads.** The WTT card shows on the main menu ("NEW",
  5D 23H left), the event map and the Round Hub ("Weekly Time Trial",
  EVENT OPEN), as Nürburgring (Morning).
- **The game keeps our file:** same md5 after the start, no re-download.
- The leaderboard shows the result Tom's second phone (Tom2) set in the b42
  test on event 82870, from our server.
- Same as b42: the gold strip shows only our one test group (G1-name 300),
  the others placeholders (5 or 999) (#193). The Round Hub's Season 4
  Round 6 shows "ROUND EXPIRED" (that season's own dates, not changed).
- **Raced:** 1,000 VP paid, as in b42.

**Not known (needs the phone):**
- How the game decides a listed file needs downloading (md5 in the list
  against the cache list is likely; LoadAssetList 0x1cd3ec8 not traced),
  and whether the new file is used without a restart (for car packs the
  game restarts itself).
- ~~What a `.bin` pack holds~~: every listed file with an 8-byte header
  (djb2 path hash, length), [asset-download.md](asset-download.md) §4.1.

**Proposed tests, in order (no build):**
1. Phone: `find` for `events.dat.nct` under `files/`, and
   `grep -l events.dat files/apk/res/asset_list_*.txt`.
2. Phone, with a backup: replace `events.dat.nct` with a copy where one WTT
   window covers now (needs a small edit tool around `rr3_nct.py`), start
   the game, check the WTT card. Proves an edited file loads.
3. Server + CDN: a 10449 answer and an `asset_list_updates` list with the
   new file. Proves the delivery. Needs a server patch issue first.

## 5. Rewards: `ttr.dat.nct` (decoded 2026-10-27)

Tom's `data/ttr.dat.nct`, md5 `db7163fb550a403f4ca9ac25b5d53a72`,
decrypted 840 bytes. Layout (loader 0xc33f74): u32 version (1), u32 table
count, then per table: str key, u32 n, n × (f32 top percent, u32 amount,
u32 0).

| Key | Top 0.1% | 1 / 1.5% | 5% | 10% | 25% | 50% | 75% | 100% |
|---|---|---|---|---|---|---|---|---|
| `ttc_rewards_primary_600` | 300 | 100 (1%) | 50 | 25 | 15 | 10 | 5 | 1 |
| `ttc_rewards_bonus_600` | 100 | 50 (1%) | 25 | 15 | 10 | 5 | 3 | 1 |
| **`ttc_rewards_primary_640`** (382 WTTs) | 300 | 100 (1.5%) | 50 | 25 | 18 | 13 | 8 | 5 |
| `ttc_rewards_bonus_640` (2 WTTs) | 100 | 50 (1.5%) | 25 | 15 | 10 | 8 | 5 | 3 |
| `ttc_rewards_increased_750` | 350 | 150 (1.5%) | 100 | 75 | 50 | 25 | 15 | 10 |
| `ttc_rewards_decreased` | 100 | 35 (1%) | 15 | 10 | 6 | 4 | 3 | 2 |

`ttc_rewards_rookie` has four tiers: top 30% 30, 50% 20, 75% 10, 100% 5.
The currency is not traced; gold is likely (inferred). The third u32 is 0
everywhere.

**Consequence:** the reward depends on the player's percentile band.
Where the band comes from: section 5.1.

### 5.1 Where the percentile band comes from (traced 2026-10-27)

**The bands are the leaderboard "groups", the LeaderBoardGroupSync (10484)
reply.** Its reader 0xce1e08 adds each group with 0xce17d8 (string, f32, u32,
u32) into a list object whose arrays are:

| Offset | From the reply | Used by |
|---|---|---|
| `+0x08` (24-byte strings) | group name | count = 0xce167c, name = 0xce1698 |
| `+0x20` (f32) | "TOP x%" shown in the groups tab | 0xce16a8 (the crash at 0xce16ac in [cloudcell-sync-format.md](../docs/details/cloudcell-sync-format.md) reads this array at index -1) |
| `+0x38` (u32) | **rank cutoff** of the band (read as at least 1) | 0xce16b4. **0xce16dc(rank)** returns the first band whose cutoff is greater than the rank, or the last band |
| `+0x50` (u32) | **second cutoff**, probably the lap time in ms at the band edge (inferred) | 0xce1748(value): finds the band by this cutoff, then interpolates linearly between the `+0x38` cutoffs, i.e. an estimated rank from a time (inferred) |

The same list sits at `+0x60` of a per-stream leaderboard object (from
0x14c88e0 on the manager at 0x10ab9c4, found by stream id). That object
also holds the player's rank at `+0xf8` (read at 0xf48f04 and passed to
0xce16dc; inferred from that use). The WTT/TTC reward screen (0xaf8d14..)
finds the live WTT (0xc375a4 → `+0x70` set and live; the
reward table is looked up by the record's `+0x50` key, 0xc37750), counts
the groups (0xaf8f34), and builds that many reward tiers from the `ttr.dat`
table (0xc41c04).

So, inferred: **band i of the 10484 reply = tier i of the `ttr.dat` table**,
and the player's band is picked by their rank. For a WTT the server needs to
send the 8 bands of `ttc_rewards_primary_640` (top 0.1, 1.5, 5, 10, 25, 50,
75, 100%), with rank cutoffs worked out from that event's entry count.
`rr3_cc_server.py` sends one test group today (`G1-name`, 0.5%), so a WTT
would show at most one tier. Not tested.

Not traced: who writes `+0xf8` (the own row's rank from the 10477 reply is
likely), when the reward is actually paid (and whether it needs the server
again: the "TTC Verifying" popup, 0xabf008 / 0xd4cdcc), and the
participation reward `vp:...` handled by `CompetitionRewardsTask`
(0xaf976c, string 14).

## 6. Other files sent

- `Tracks/ttk.dat.nct` (md5 `40c892b164a7d4e745a6a8f7bef41830`, 6,528
  bytes decrypted): u32 1, u32 count (163), then (u32 track id, str md5)
  pairs. These look like checksums of track files. Not WTT data.
- `data/early_access_track.dat.nct`: same md5 and content as in
  [online-multiplayer.md](online-multiplayer.md) (the Sebring promo).

## 7. In-game test (Tom, 2026-10-27, b42)

Debug menu › Time Trials › WTT, entry chosen and **Set Active**, against
`rr3_cc_server.py` on devel's box (its start-up line said **v5.7**). Phone
= member 1001 (GodOfWards2). The phone log had no game lines (it was run
outside rish), so this comes from screenshots and the server log.

**Works:**
- The **WTT card shows** ("NEW", time remaining 4D 14H) on the main menu,
  event map and Round Hub ("Season 4 Round 6", WTT event open, the other
  season events locked). No sign-up, terms or "Verifying" popup.
- **The debug menu lists WTTs by series id with their dates in local time**
  (UTC-3): "1766 - 8/12/2025 21:00" = 2025-12-09 00:00 UTC, "1759 -
  20/10/2025 17:00" = 20:00 UTC. This confirms the pairing of LTS index and
  series in [wtt-schedule.csv](wtt-schedule.csv).
- The week that went live was **series 1671, event 82870** (2025-05-06,
  Nürburgring GP, shown as "Nürburgring (Morning)"), with
  `vp:1000:2024_ROUND_06`. That matches "Season 4 Round 6". Which entry was
  tapped is still to confirm with Tom: 1766 was suggested.
- The race (Bugatti Bolide, 01:47.181 with a 10 s penalty) **uploaded as a
  normal 10451** (mode 13, event 82870, car 473), and the server stored it.
  Its leaderboard showed GodOfWards2 at rank 1.
- **VP paid at once:** "Rewards: VP 1,000", "VP earned 1,000", season
  progress 49,500 → 50,500. That's the participation string 14 (section 4),
  no server reply needed.
- **The rank band is the 10484 group:** "Current rank G1-name TOP 0.5%",
  our one test group.

**What needs the server:**
- The **gold reward strip** is built from the groups. Before the race it
  showed 8 columns: our group "G1-name" = **300** (tier 1 of
  `ttc_rewards_primary_640`), then placeholder letters H…B at 5 on the card
  or 999 on the event screen. After the race it showed G1-name 300 and four
  "AMATEURX" at 25,000. Only the column backed by a real group has a real
  value, which confirms **band i = tier i** (5.1). The text says the gold is
  paid "when the Competition ends", so the payout itself was not seen.
- **Requests:** 10484 = `5, 1, event, -1` and 10477 = `5, 1, event, 1, 1, 0,
  0`, sent for 82870 and also 82877 (not in `tables/event-index.csv`). For a
  normal Time Trial the first word is **0** (capture 21,
  [cloudcell-sync-format.md](../docs/details/cloudcell-sync-format.md)). So
  **word 0 = 5 marks a competition (WTT/TTC) leaderboard** (inferred from
  these two cases). The server can tell these apart and send the 8 bands
  only for them.
- Before the race the WTT leaderboard showed the server's five test rows
  (`[PRR] Driver 1..5`). Those are what the server sends for an event with
  no stored times.

## 8. Open questions

1. ~~Dates, flags and rewards~~: done (sections 4 and 5). Still open: the
   cars each WTT allows (the pairing is confirmed, section 7).
2. ~~Leaderboard~~: 10477 by event id, first word 5 for a competition
   (section 7).
3. ~~Where the percentile comes from~~: the 10484 groups (5.1). Still
   open: who sets the player's rank `+0xf8`, when the reward is paid, and
   whether the "TTC Verifying" step needs a server reply.
4. The time source branch of 0x14163f4 and the unlock level.
5. ~~Sign-up~~: no sign-up or terms popup appeared for a WTT (section 7).
6. ~~Laps~~: every WTT event is 1 lap (section 4).
7. Which debug entry and button gave series 1671 (Tom's report), and the
   gold payout when a week ends (not seen yet).

## 9. Handoff: where the work stands (2026-10-27)

Design: #191 (decisions and proposals). Research: #190. This note is the
reference for both.

**Decided (Tom):** first the debug-menu test (done, section 7); a WTT-only
rotation in the lib that replays the 384 weeks (section 2.1); real
percentile bands from the server; every change starts from the latest repo
version (`rr3_cc_server.py` v5.8 on `main`, not the v5.7 running on
devel's box).

**Proposed, waiting for Tom's decision (#191):**
1. Keep EA's original windows, shifted by exactly 384 weeks (0xdd7c000 s).
2. The 10484 answer for normal Time Trials (first word 0) stays as it is.
   Only competition requests (first word 5) get the 8 bands.
3. Accept the phone's clock as the time source (unanswered `/time` over
   http, #143). A wrong clock gives a different week.

**Next test (Tom, no build):** debug menu › WTT › the same week › **Set
After End**, to see whether the end-of-week gold payout needs a server reply.
Phone log through rish (`rish -c "logcat -d > /sdcard/Download/rr3-wtt-end.txt"`)
plus the server files, as in section 7.

**Then two patch sessions** (one issue, branch and PR each, no build;
spec drafts in #193 and #194):
- **A, server (#193):** `rr3_cc_server.py` v5.9 from v5.8. For 10477/10484
  requests with first word 5, the 10484 answer holds the 8 bands of the
  event's `ttr.dat` table (`ttc_rewards_primary_640`: 0.1, 1.5, 5, 10, 25,
  50, 75, 100%). Rank cutoff = ceil(percent × stored entries for the event),
  at least 1. Second cutoff = the lap time in ms at that rank (inferred,
  5.1). Test in `tools/tests/`, docs.
- **B, lib (#194):** new tool `tools/rr3_wtt.py` (version 1). It writes `bl` at
  0xc33358 to the cave at 0x1b4ff08 (sketch in 2.2, 48 bytes). `REQUIRES`
  is empty (the cave needs no other patch). Test in `tools/tests/`, then
  `rr3_patch_sites.py update` and `check`. Docs: `docs/weekly-time-trial.md`
  plus `docs/details/weekly-time-trial-details.md`, indexed in
  `docs/README.md`.

**Update (Tom, 2026-10-27): new direction.** Builds will force the game's
time from the server by default (opt-out in the debug menu), and the same
debug menu gives players WTT at will. A true online rotation is not a
priority: **B (#194) is parked.** First need: leaderboards that work with
this. They already rank and upload (section 7), except for one server bug.
`rr3_cc_server.py` v5.8 answers only the first 10477 subsync of a request
(`lb[0]`) and repeats that answer for every 10477/10484 in it. The b42
request 1037 asked for 82877 and 82870 together, so 82870 showed the test
rows. The fix (v5.9) answers each subsync for its own event. A (#193, the
reward bands) is optional for now.

## 10. Competition rewards: who pays what (research, 2026-11-05, #193)

Static analysis of the develified lib, after two Set After End tests that
paid nothing (#193).

**Participation reward (VP): at race finish.** The Time Trial mode's
race-end code (around 0x1044124, x19 = the TT mode) queues a
`CompetitionRewardsTask` (constructor 0xaf9758, vtable 0x1e47868: stores
the **event** at `+8`) on every Time Trial finish, with the upload task
and the other game-over steps. Its run (0xaf976c) looks up the event's LTS
and pays once per stream: 0xc3c628(LTS, stream) checks the list at
**LTS `+0xf8`** ("already rewarded"), and 0xc3c4e8 adds the stream there
afterwards. This is the 1,000 VP paid at once in the b42 test.

**Prize winners (gold): a list from the server, subsync 10781.** The LTS
object (`singleton 0x10ab914 + 0x5e8`) keeps a second list at **`+0xa8`**:
the competitions the player is a prize winner in.
- It is filled only by **0xc3b598(LTS, ids)**: it clears the list, then for
  each id runs 0xc73828(..., id) (event lookup), 0xc683fc (the event's
  stream) and the LTS map; ids whose stream is an LTS are kept. So the ids
  are **event ids**.
- 0xc3b598 has one caller, **0x14ca4fc**, the reply reader of **subsync
  10781** (type2 5022), queued at 0x14c0730 (`mov w2, #0x2a1d` / `mov w3,
  #0x139e`). Reply: **u32 count, then count × u32 event ids**; an empty
  reply clears the list.
- The game sends 10781 at every start (the box log shows `10748, 10781`);
  `rr3_cc_server.py` never answered it, so the list stays empty and no
  gold is paid.
- The "LTS State" developer window (LimitedTimeSeries.cpp, 0xc3c810) has a
  button **"Set as TTC Prize Winner"** that adds the selected series to
  the same list (0xc3c9e0..0xc3c9f8). It is an ImGui window, not the
  debug menu we use.

**Not traced yet:** which code pays the gold from the `+0xa8` list (when
the competition has ended, probably with the tier picked from the 10484
bands, §5.1), and whether it needs anything else (the "TTC Verifying"
popup, `TTCVerifyingRewardsPopup.cpp`).

**Next:** the server answers 10781 with the event ids of ended
competitions the player has a time in (or a test list for one member),
then Set After End again.

## 11. Debug menu › Time Trials › WTT: rows and submenu (2026-11-09, #439)

Static analysis of the develified lib. Kept entries checked with
`tools/rr3_debug_menu_entries.py LIB --kept --runtime` on the develified lib
patched with `rr3_debug_menu.py --limited` (trim v6).

**Rows.** `0xe2ea74` (called from the menu builder at `0xe278b0`; trim v2
and later let it run) walks the LTS list (`0x10ab914()+0x5e8`, records of
0x108 bytes) and adds one row per series under `Time Trials|WTT|`,
`Time Trials|TTC|` or `LTS|Community|`, by type. trim v6 keeps only the
`Time Trials|WTT|` rows. Row text: `"[0] - [1]\n[2]"`, with the series id and
the start date from the window getter `0xc32670` (so including any shift)
formatted `[day]/[month_number]/[year] [hours]:[minutes]` in local time.
The second line was not decoded. In the b42 test (§7) a row read "1766 -
8/12/2025 21:00". With `rr3_wtt.py` (lib) or a served `events.dat` the rows
show the moved dates. The same function also adds `Disable Rewards Sync`,
`Disable Counter Sync` and `Download ALL` under `LTS|Community|`, which
trim hides.

**Submenu.** Tapping a row opens the actions `0xe38998` adds for that
series, each labelled `<row>|<action>`, so trim v6's `Time Trials|WTT|`
prefix keeps all of them:

| Action | Effect | Tested |
|---|---|---|
| Set Before Start | moves the global offset so the series hasn't started yet | no |
| Set Active | moves the global offset so the series is live now | **b42** (§7): WTT card, race, upload, 1,000 VP at once |
| Set After End | moves the global offset so the series has ended | 2026-11-05 (#193): gold paid only with CC's prize test on (`--prize-test`, off since CC v5.43) |
| Go To | opens the series (inferred from the label) | no |
| Set Progress, View progress | series progress (inferred) | no |
| Show Intro Popup | the series' intro popup (inferred) | no |
| Progression Skip Cost, Upgrades Skip Cost | skip costs (inferred) | no |
| Claim Rewards, Set Participated, Set Claimed Rewards, Set Accepted Terms | reward and state flags (inferred) | no |

Only the three Set … actions were traced as far as the offset (§2: the
debug page's writers `0xe4fe6c`, `0xe500dc`, `0xe50240`, offset = now −
a series time). The others are named from their labels.

**One global offset, not kept.**
- The offset (`[GOT 0x1f6e550]` → `0x1f9b560`) is added by the window
  getters of **every** series (§2). So Set Active on one week shifts every
  WTT, LTS and TTC window by the same amount, not just that week.
- It is in `.bss` (cleared at `0xa66e30`), so after a restart every series
  is back on its own dates. A week made live with Set Active stops being
  live at the next start, unless it is live by its own dates. Static; not
  checked in game.

**Decided (Tom, 2026-11-09): the reward entries stay.** Claim Rewards, Set
Claimed Rewards, Set Participated and the two Skip Cost entries pass trim
v6 and stay in the limited menu; the player documentation (#439) warns
about them. `trim` is not changed.

## 12. The "WINNER" popup (research, 2026-11-10, #596)

Every byte: [docs/details/wtt-winner-popup-details.md](../docs/details/wtt-winner-popup-details.md).

- The notification builder 0xd4cd44 adds a type-0x13 "Winner -
  [competitionName]" notification for **every** event id in the prize list
  LTS `+0xa8` (loop 0xd4cf10..0xd4cf44), with no rank check. Opening it
  builds the popup 0xabf230 ("Please contact us at [contactemail]…").
- The popup's link and email are server variables `TTC_WinnerURL` and
  `TTC_DisplayEmail` (defaults: EA's Winner-Instructions PDF,
  `r3winner@ea.com`). CONTACT US NOW opens the URL (0xabfa0c).
- The "Dismiss Forced Reminder" checkbox adds the stream to LTS `+0xc0`
  (0xc3c26c), saved as `m_vDismissedTTCPrizeWinnerStreamsIds` (inferred).
- So with CC v5.76's prize list (every WTT the member has a time in), every
  participant sees "WINNER". `rr3_wtt_winner_popup.py` (b56) changes the
  link and removes the notification; the prize list and gold are unchanged.
- Not traced: the player's own rank or band for a competition in the lib
  (needed for a winner-only popup).
