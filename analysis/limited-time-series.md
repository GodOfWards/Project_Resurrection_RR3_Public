# Limited Time Series (research, 2026-11-03)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Issue #38. This first part is the **inventory** only (question 1 of the
2026-11-03 handoff). Sub type behaviour, rewards and the ways to bring LTS
back (questions 2-6) are not researched yet.

## 1. Source and method

- File: `game/data/events.dat.nct` (Tom's phone, md5
  `0a21c68abefbfcac00e7387f025e8012`), decrypted with `tools/rr3_nct.py`.
- LTS block at **0xd9b58e .. 0xdb16db**, 805 records, layout as in
  [weekly-time-trial.md](weekly-time-trial.md) §1.1 (parser 0xc32f70).
- Output: [lts-schedule.csv](lts-schedule.csv), one row per LTS, sorted by
  start. It replaces the `lts-schedule.csv` named in the issue body, which
  was never committed.

**Record key → series.** The record key is the career stream index. Sort
every series id in `tables/event-index.csv` (1602 series), and the key is
the position in that list. This matches all 384 WTTs in `wtt-schedule.csv`
(the earlier pairing in order was a special case of it). It is inferred
from the data, not read from the stream table in the lib. The series key,
event count and tracks come from `event-index.csv` through that id.

## 2. CSV columns

| Column | Field (§1.1) | Notes |
|---|---|---|
| `start_utc`, `end_utc` | 3, 4 | `1970-01-01 00:00` = end 0 (see 3.3) |
| `lts_index` | 1 | career stream index |
| `series_id`, `series_key`, `events`, `tracks` | – | from `event-index.csv` |
| `sub_type`, `kind` | 2, 11 | `plain` (0), `community` (1), `ttc` (2, no WTT flag), `wtt` (2 + flag) |
| `wtt` | 11 | WTT flag |
| `lead_s` | 6 | seconds before start the series is shown (inferred) |
| `folder` | 7 | UI folder (`lud.dat`) |
| `string8` | 8 | only the community LTS uses it |
| `rewards_key` | 9 | `ttr.dat` table, competitions only |
| `reward_extra` | 14 | `vp:1000:<round>:regular` or `customisation_livery:<id>:<file>` |
| `round` | 17 | e.g. `2023_ROUND_02` |
| `dialog_key` | 18 | `..._CONFIRMATION_DIALOG` text key; field 19 is the same key + `2` and is left out |
| `byte5`, `u32_10`, `byte12`, `byte13`, `string15`, `string16` | 5, 10, 12, 13, 15, 16 | meaning unknown; `u32_10` -1 = 0xffffffff |

## 3. What is in it

### 3.1 Counts by year

| Year | plain | community | TTC | WTT |
|---|---|---|---|---|
| 2016 | 11 | | | |
| 2017 | 26 | 1 | 1 | |
| 2018 | 42 | | 7 | 19 |
| 2019 | 59 | | 7 | 53 |
| 2020 | 24 | | 14 | 52 |
| 2021 | 28 | | 16 | 52 |
| 2022 | 28 | | 17 | 52 |
| 2023 | 35 | | 15 | 52 |
| 2024 | 25 | | 21 | 55 |
| 2025 | 30 | | 14 | 49 |
| **Total** | **308** | **1** | **112** | **384** |

First start 2016-03-10, last start 2025-12-21 (`LTS_1400_PORSCHE_MISSION_R`).
All are expired today. Every record maps to a series with events.

### 3.2 By kind

- **Plain (308):** usually 7 days (up to 14), median 45 events. Early
  seasons are multi-car "LTS seasons" (`limited_time_series/season_2`,
  …); later ones are one car each, named by key (`LTS_<n>_<CAR>_SERIES_TITLE`).
  130 have a confirmation dialog key. 75 have a 1-day lead time, a few
  4, 5 or 7 days.
- **Community (1):** `SERIES_TITLE_CLTS_MAPLETHORPE_VEYRON`, 2017-10-14,
  folder `limited_time_series/maplethorpe_veyron`, field 8
  `clts_256_maplethorpe_veyron`, `u32_10` = 1 (every other record: -1).
- **TTC (112):** sub type 2 without the WTT flag. Usually 14 days,
  1 event. Formula E, McLaren practice, Technic championship, F1 eSports
  and others. They use reward tables `ttc_rewards_bonus_640` (105),
  `_primary_640`, `_rookie`, `_bonus_600`, `_increased_750`.
- **WTT (384):** as in `wtt-schedule.csv`.

**Reward extras** (field 14, all kinds): 303 `vp:1000:<season round>`,
8 livery unlocks (`customisation_livery:...`).

**Overlap:** at most 4 non-WTT series run at once.

### 3.3 Open-ended: F1 2023 teams

Ten plain LTS have **end = 0**: `LTS_1160..1180_2023_F1_<car>` (VF23, A523,
MCL60, AT04, FW45, SF23, AMR23, C43, RB19, W14), starts from 2023-08-28 to
2023-12-07, LTS index 1235-1244. These are probably the F1 2023 team pick
in `ltscol.dat` (inferred). How the game treats end 0 is not traced.

## 4. Not in the inventory

- **Cars:** `event-index.csv` has no car column. A car is only visible in
  the series key and dialog key. Decoding cars per event needs the event
  record in `events.dat` (reader 0xc678b8).
- **Rewards in R$ / gold / cars:** per event, not in the LTS record. TTC
  and WTT bands are in `ttr.dat` (weekly-time-trial.md §5).
- **UI assets:** whether each `folder` still exists in today's
  `lud.dat` / downloaded assets is not checked.

## 4b. Quests (`data/jobs.bin.nct`, added 2026-11-04)

Quests are **not LTS**: they come from a separate file and parser
(`JobReader` 0x1170d74, quest section 0xf957cc, record reader 0xf84c98,
see [gui-format.md](gui-format.md)). "Speedrush TV Challenge" (`Speedrush`)
and "Redline: Origins" (`Redline`) are quests.

- File: `game/data/jobs.bin.nct`, md5 `857b634fa8bba36e97d97d40e23db948`
  (3,559,930 bytes), decrypted with `tools/rr3_nct.py`.
- Quest section at **0x34a3d3**, 182 records, last one at 0x364f4f.
- Output: [quest-schedule.csv](quest-schedule.csv), one row per quest.

**Method.** Fields 1-10 are read as in gui-format.md. The rest of the
record is not decoded, so the next record is found by scanning for
`u32, string id, u32, string career type`, and the strings in between are
picked out as length-prefixed text. The English title comes from
`game/text/decrypted` (title key → `text_en.txt`); 180 of 182 have one.
`car_collection` is the `multiCarCollection:` string (51 quests), meaning
not traced.

| Career type | Count | date 8 set | date 9 set |
|---|---|---|---|
| Career | 138 | 112 | 0 |
| Flashback | 27 | 0 | 0 |
| Featured | 14 | 8 | 8 |
| CareerDeprecated | 3 | 0 | 0 |

**Dates (inferred, not traced in code):**
- Field 8 (quest entry +0x298) is a Unix time on 120 quests, from 2016 to
  2025-12-15. Field 9 (+0x2a0) is set only on 8 **Featured** quests
  (Daytona 2016 ×4, Jaguar E-Type, Bathurst 2016 ×2, Fearless), each a few
  days after field 8: these look like **start/end windows**, all expired.
- On **Career** quests, field 8 has no end. Old quests carry recent dates
  (e.g. Le Mans 2015 Nissan 2025-02-15), so it is probably the date the
  quest was (re)opened or announced, not a run window. The latest is
  `TunedQuestJesko` 2025-12-15. Whether a Career quest is still playable
  today is a question for the code (0xf84c98 onwards).
- Field 7 (+0x2a8): 0, 86400 or 604800 (1 or 7 days); a lead or duration
  value (inferred).
- `field3` (710 … 1370) looks like the game version a quest came with
  (710 = 7.1.0 for the first 71), inferred.
- Speedrush and Redline: Career, no date.

## 5. Decisions (Tom, 2026-11-04)

1. **Plain LTS only, for now.** Community (1) and TTC (112) are left out.
2. **F1 2023 team series** (end 0): kept together as one group.
3. **2016-17 multi-car seasons:** included.
4. **At most 4 non-WTT series at once** (EA's own maximum).
5. **Points rounds (`vp:`) and livery unlocks are replayed.**
6. **Static CSV** for the inventory. A tool may replace it later if that
   is better.
7. **Quests: Featured first** (14); Career later.
8. **`jobs.bin.nct` is in `game/data/`** (md5 `857b634f…`).

## 6. How a plain or TTC LTS goes live (traced 2026-11-04, static)

All addresses are in the develified lib. Nothing here is tested in game.

### 6.1 Eligibility 0xc34d94 (called first by the live check 0xc35608)

| Record | Check |
|---|---|
| sub type 2, byte 12 (`+0x71`) = 1 | eligible only if the global byte at `[GOT 0x1f78e88]` is 0 (0x12bb708 → 0x12acf1c; meaning not traced). 6 TTC (McLaren practice ×4, F1 eSports, Ferrari eSports) |
| sub type 2, `u32_10` = 2 / 1 | server switch `RoadToRiyadh_TTC_Enabled` / `FormulaE_TT_Enabled` must be > 0 (read with 0x9a2530). **No record has these values** (all -1 except the community LTS, sub type 1) |
| any, byte 13 (`+0x72`) = 1 | looks up the series' reward car (0xc6c970 → 0x9d7fb8) in the garage (0x153ebb0); then 0x9bccbc on the stream must be > 0. 4 plain LTS |
| otherwise | eligible |

So **every plain LTS and 106 of 112 TTC pass this check** without a
server reply.

### 6.2 Live check 0xc35608

1. Eligibility (6.1).
2. **Plain window**: live when `start + off <= now < end + off`
   (`off` = `[0x1f9b560]`, the debug-menu offset, normally 0).
3. **Sub type 0 with a `round` string (field 17, `+0xc0`)**: only
   `start + off <= now` is checked, then **0xc427a0** decides
   (`LimitedTimeSeries.cpp:585-705`):
   - it looks the round up in the player's championship progress
     (`[x3 + 0x1330]`, 0x9ae75c / 0x9b4fd4); if the player owns the
     series' reward car → live;
   - otherwise it asks **`ChampionshipData`** for the round's duration
     (0x9a92fc). Missing → log `Can't find Duration Information for LTS %d
     championShip Round %s`, not live. Found → live while
     `round start + duration > now`.
4. If 2 or 3 fail: live when the window byte `+0x18` (field 5) is set.

**Consequences:**
- **183 plain LTS** (no round) need only a window over "now".
- **125 plain LTS have a round** (2019 onwards, `vp:` points). With
  `ChampionshipData` empty (#287) they **stay off** even inside their
  window, unless the player already owns the reward car. Either #287 is
  solved, or a patch makes them take the plain window path.
- **TTC** never take the round path (sub type 2), so 73 TTC with a round
  are plain windows here. Racing them uses the same competition code as
  WTT (weekly-time-trial.md §3, §7): result upload 10451, leaderboard
  10477/10484 with word 0 = 5. That already works for WTT on our server,
  so TTC probably works too (inferred, not tested).
- **The 10 F1 2023 team LTS have field 5 = 1**, so step 4 makes them
  **live whenever they are eligible**, with no dates. They are already
  "on" today (inferred).

### 6.3 `ltscol.dat`: the player picks a series

`LtsCollection::ActivateLTS` (0xc3d32c, message at 0xc3d454) stores
`(LTS index → now)` in a map and logs `LTS[%d] is already activated` on a
second call. Its only caller is 0xa629e0, a UI callback that passes
0x14163f4 (now) (inferred: the "confirm" button of the
`LTS_..._CONFIRMATION_DIALOG` texts). So a collection is a group the
player chooses one series from, and the time of the choice is kept.
Whether that map is saved, and how it limits the other members, is not
traced.

### 6.4 Rewards

- An LTS's reward is **the series' reward car**, from the career stream
  (0xc6c970 → 0x9d7fb8; `No reward car found for LTS`, 0xa1ed8c).
  Texts: `GAMETEXT_COMPLETE_LTS_REWARDS_CAR`, `LTS_REWARD_CARD_STACK`.
  Non-gold currency rewards are also possible (`Multiple non gold currency
  rewards are defined for LTS`, 0xdd4144). Per-event R$/gold is in the
  events (not decoded).
- `vp:1000:<round>` (field 14) = season points (seen paid at once for a
  WTT, weekly-time-trial.md §7).
- Owning the reward car changes behaviour: byte 13 eligibility and the
  round path (6.2) both look at it.
- **Replay (Tom's rule: only after a debug-menu action):** where the save
  marks a series or its events as done is **not traced yet**. The game has
  an LTS "autocomplete" (`BTN_LTS_AUTOCOMPLETE`, a paid skip) but no reset
  string was found. A reset would probably be a new debug-menu entry.

### 6.5 Featured quests (`jobs.bin`)

Quest record fields 7-9 are stored at record `+0x2a8`, `+0x298`, `+0x2a0`
(0xf84dac-0xf84ddc), so `+0x2b0`, `+0x2a0`, `+0x2a8` in the quest entry
(record + 8). The getters:

| Getter | Returns |
|---|---|
| 0xf888a0 | **start** = field 8 + quest offset |
| 0xf88844 | start (or, if 0, a time from the quest's schedule `+0x2d8`, 0x116d59c) **minus field 7** = when it is announced |
| 0xf887d4 | **end** = field 9 + quest offset, or a time from the schedule (0x116d644) when 0 |
| 0xf88820 | has an end (field 9 ≠ 0) |

Quest offset = `[GOT 0x1f6edb0]`, a separate global like the LTS offset;
only seen cleared (0xf8f910). So **Featured quests are plain windows**
(start, end, 7-day lead): to bring them back, their fields 8 and 9 need
current dates, as for LTS, but in `jobs.bin` (a different loader, not the
`0xc33358` hook). Career quests with field 9 = 0 take the end from the
schedule object, not traced.

### 6.6 Championship data (#287)

Needed only for the **125 plain LTS with a round** (6.2). Plain LTS
without a round, TTC, the F1 2023 group and Featured quests do not read it
in the code traced here.

### 6.7 Follow-ups (traced 2026-11-04)

**TTC byte 12 gate = Android TV.** `[GOT 0x1f78e88]` → byte 0x1faabe0,
written by the JNI `Java_com_firemint_realracing_MainActivity_SetRunningOnAndroidTv`
(0x12b35cc) and by 0x12acf08. 0x12bb708 returns "not Android TV". So the
6 TTC with byte 12 are **hidden on Android TV only**; on a phone all 112
TTC pass eligibility.

**LTS save block** (writer 0xc382a0, key `lts` → `LTSStateV2`; older
`LTS State` read at 0xc3c83c). Keys in file order:

| Key | Holds |
|---|---|
| `ProgressIds` / `ProgressVals` | plain LTS: LtsId → `LTSProgression` (`m_bShownLoanedCarPopup`, `m_bSeenIntroPopup`, …) |
| `CommunityIds` / `CommunityVals` | community: `CommunityLtsScore`, `LEAD` |
| `CompetitionIds` / `CompetitionVals` | TTC / WTT progression (`LEAD`) |
| `MotorsportsIds` / `MotorsportsVals` | round-linked LTS (`persistent_lts_events`, Motorsports season pages), with **`m_ltsStreamID2ActivateTime`** |
| `m_vParticipationRewardsGivenLtsStreamIds` | streams whose **participation reward** (the `vp:` points, inferred) was already paid |
| `m_vDismissedTTCPrizeWinnerStreamsIds` | TTC prize popups dismissed |
| `m_progression`, `m_communityLtsProgression`, `m_competitionLtsProgression`, `m_motorsportsLtsProgression` | the same maps, `mapV2` form |

Consequences:
- **Event results are not in this block.** They are the normal career
  results (`RacerManager::saveEventResults`), so a finished LTS event stays
  finished. The LTS block only remembers popups, the activation time and
  which participation rewards were paid.
- **A replay reset** (Tom: debug menu only, later) would clear that
  stream's event results and remove its id from
  `m_vParticipationRewardsGivenLtsStreamIds` (and `MotorsportsVals` for a
  round LTS). The reward car is not taken back; owning it already changes
  the live check (6.2). Not designed.
- **The `ltscol` / round activation time is saved** (`m_ltsStreamID2ActivateTime`,
  also used by `LtsCollection::ActivateLTS` 0xc3d238 and
  `RoundState::ActivateLTS`).

**Career quest end.** With field 9 = 0, the end getter 0xf887d4 uses the
quest's job list (`+0x2d8` → vector of 0xd0-byte jobs at `+0x40`): end =
last job `+0x28` (0x116d644), start = first job `+0x20` (0x116d59c). So
Career quests end with their last job's time in `jobs.bin` (job layout not
decoded).

### 6.8 Quest stages in `jobs.bin` (decoded 2026-11-04)

The section read just before the quests (count at **0x2a9c7c**, 1069
entries, ends at 0x32fdb8; reader 0x1170630, entries 0xd0 bytes in memory)
is the list of **quest stages**:

| # | Read | Stored at | Meaning |
|---|---|---|---|
| 1 | u32 | `+0x04` | quest index (0-181) |
| 2 | u32 | `+0x00` | stage number (1, 2, …) |
| 3 | i64 | `+0x20` | stage start (Unix time) |
| 4 | i64 | `+0x28` | stage end |
| 5 | str | `+0x08` | name key, e.g. `GAMETEXT_LE_MANS_STAGE_01_NAME` |
| 6 | u32 n, n × (str, str) | `+0xa0` | intro lines (text key, speaker: `AGENT`, `MANAGER`, …) |
| 7 | u32 m, m × (str, str) | `+0xb8` | outro lines |
| 8-10 | str × 3 | | tier name key, stage background image, (empty) |
| 11-14 | f32 × 4 | `+0x90`..`+0x9c` | unknown, 0 in the first entries |

The loader gives each quest a stage list object (0x11710c4, 0x80 bytes)
and stores it at quest entry `+0x2d8` (0x11710b4); the stage list's vector
of 0xd0 entries is the one the date getters fall back to (6.5).

**Every one of the 1069 stages has start = end = 0.** So:
- A **Featured quest's window is only its quest fields 8 and 9** (and the
  7-day lead, field 7). Re-dating one in a served `jobs.bin` changes 16
  bytes per quest, no stage times (design #306 C is unblocked).
- A **Career quest with field 9 = 0** falls back to the last stage's end,
  which is 0: it has no end, so it stays open once started (inferred).

`quest-schedule.csv` now has a `stages` column (stages per quest).
The section between the stages and the quests (0x32fdb8-0x34a3d3, items
read by 0x11709a4) is not decoded; it is not needed for the dates.

## 7. Decisions (Tom, 2026-11-04, round 2)

1. **Round-linked plain LTS:** probably patched onto plain dates
   ("maybe"); not final.
2. **TTC gate:** traced (Android TV only, 6.7). Nothing to decide.
3. **Featured quests:** re-dated in a `jobs.bin` served from our CDN.
4. **Replay reset:** wanted, later, as a debug-menu entry.

### 7.1 Decisions for the design (Tom, 2026-11-04, round 3; design #306)

- **Replay start:** EA's first LTS (2016-03-10) maps to Tue 2026-11-17
  00:00 UTC, the WTT replay start. `SHIFT_LTS` = 3904 days = 337,305,600 s
  (0x141ae000); the last LTS (2025-12-21) lands on 2036-08-29.
- **One replay**, no wrap.
- **Round-linked LTS wait for #287**; the `0xc356cc` patch is only a
  fallback.
- **Featured quests:** one `jobs.bin` on our CDN, built once, updated only
  when something is added (3.5 MB per player per update).
- **TTC rewards:** the same 10484 groups as WTT.
- **Server load:** plain LTS add no requests; TTC adds the same small
  requests as WTT (at most 4 series at once).

## 8. Still open

- ~~Job record layout~~: stages decoded (6.8), no stage times to move.
- Whether the round path should be bypassed or #287 filled (decision 7.1).
- In-game test of any of this.

### 7.2 Decisions (Tom, 2026-11-04, round 4; design #306)

- **Two replays, both from Tue 2026-11-17 00:00 UTC:** plain LTS (no
  round) and TTC with `SHIFT_LTS` (3904 days, 0x141ae000); Seasons (rounds
  and round-linked plain LTS) with `SHIFT_ROUND` = 2141 days =
  184,982,400 s (0xb069b80), so `2021_ROUND_1` starts 2026-11-17 and the
  last round ends 2031-12-07.
- **Round-linked LTS don't count toward the limit of 4** (they live in the
  Seasons hub).
- **Seasons come back through a served `championships.bin`** (round
  starts + `SHIFT_ROUND`); the `0xc356cc` patch is only a fallback.

### 7.3 Decisions (Tom, 2026-11-04, round 5; design #306)

- **Featured quests:** EA's order and groups (Daytona 2016 ×4, Bathurst
  2016 ×2, NASCAR ×4 together), EA's lengths (Daytona 2016 17 days,
  Bathurst 9, Jaguar E-Type 6, Fearless 5; the 6 undated ones 7). First
  group 2026-12-01, then one group every two weeks, no overlaps (until
  about March 2027). As written by `rr3_quests.py`: 7 groups, the last
  ending 2027-03-06 (Daytona 2016's 16 days push Jaguar to 2027-01-02).
- **Round field 9** (a date about 8 months after each round, probably
  "deprecated") moves by `SHIFT_ROUND` too; meaning to confirm while
  coding.
- **Crowding** at the start: not a problem (light 2016 schedule).

## 9. Always live: field 5 (traced 2026-11-12, #651)

Live check 0xc35608, last step (0xc3575c-0xc35778): when the plain window
(step 2) or the round path (step 3) fails, the record is live if its window
entry's byte `+0x18` is not 0. That byte is record **field 5** (the u8
right after the end time). Only the 10 F1 2023 team series have it (LTS
1235-1244, end 0), so they are live with no dates.

- **No cap:** 0xc35478 builds the live list by looping over every record.
  The main-menu banner (`BannerManager`, 0xa14430, via 0xc357c0) walks the
  list and picks one card. Other UI callers of the live check (0xa2b9b0,
  0xa60848, 0xa61b8c, 0xac0fe4, 0xb0d060, 0xe01618, 0xe06258) were not traced.
- **Seasons hub:** "Live/Most Recent Championship" (0x9a94bc) returns the
  first entry of the list 0x9a9534 builds (inferred). So with every round
  live, the hub would probably show only one.
- **Use:** `rr3_wtt_dates.py` v8 `open` (docs/limited-time-series.md).

## 10. Round Hub VP and car availability (2026-11-11, #648, #651)

- [round-vp.csv](round-vp.csv): per round, the VP every source tagged with
  it can pay:
  - series completion tables in `events.dat` (553, after the LTS block);
  - WTT/TTC participation (LTS field 14);
  - quest goals in `jobs.bin`.

  Against the round's tier thresholds (`championships.bin` round f7: f1
  VP, f2/f3 reward), with the car, rim and livery tiers marked `OK`,
  `replay-short` or `never`. Findings: #648.
- [car-obtainability.csv](car-obtainability.csv): all 540 cars from
  [hidden-cars.csv](hidden-cars.csv), with how each can be had today, on
  Android after #600, and on iPhone. Findings: #651.
