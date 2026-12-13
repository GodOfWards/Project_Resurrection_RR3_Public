# AI phase D: EA's series skill (research, 2026-12-08)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues: #1550 (this research), home #1548 (AI overhaul). Step 1 of the
phase D approach: understand EA's series skill before replacing it with
our own skill system. Companion to `analysis/ai-pace.md` §10 (skill →
opponents) and `analysis/ai-racecraft.md`.

**Method:** static analysis of the develified lib (`libRealRacing3.so`
md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`) with capstone; develified
`economy.bin` and `events.dat` (decrypted with `tools/rr3_nct.py`); the 60
`.rr_ai` track files (devel's Mali asset zip, read by range); our server
code (`tools/rr3_cc_server.py`, `tools/rr3_cc_blob.py`) and the notes
`analysis/character-save.md`, `analysis/race-stats.md` §3,
`analysis/friends.md` §3, `docs/details/ai-difficulty-details.md`.
[R] = read in the disassembly, [I] = inferred. **Nothing here is tested
in game.**

## Short answer

- **In PRR builds the series skill never changes after a race.** Every
  build since b10 (b62 stable, b64 alpha included) has part `noskillcalc`
  of `rr3_debug_menu.py` (Tom's decision of 2026-10-13,
  `docs/ai-difficulty.md`). So None is not adaptive today: a series stays
  at 50 (new), at its EA-era value, or at what Set skill wrote [R for the
  builds, I for the effect].
- **EA's update, when it runs** (§1): after every finished career race
  the game computes a **result skill** R (0..100), "the AI skill whose
  race time equals yours" in that car on that track, from EA's reference
  times in the track's `.rr_ai` file. Then the series skill S:
  - **podium** (1st–3rd; a win in H2H): S moves 75 % of the way up to R,
    or 5 % of the way down if R is lower;
  - **no podium**: S never rises, moves 5 % down toward R if lower, and
    loses a further 3 points (most race types; 4 in Endurance; 6 by
    default), floor 0.
  
  A winner with R = 100 goes 50 → 100 in 4 races. Finishing 4th every
  race sinks S to 0 in 17 races, however fast the player is.
- **Storage** (§2): per series (stream id), a map in the career save
  `character.2.dat`. A new series starts at **50**, from `economy.bin`,
  which our asset update already ships. The rates (75 % / 5 % / step) are
  in `economy.bin` too.
- **Server:** every 10451 race upload carries the skill after the race
  (f7) and the result skill (f8). The upload is skipped when f8 > 100.
  Our CC logs both (`--race-history`, v5.93+) and uses neither. No reply
  sets the player's series skill.
- **Friend and time-shifted opponents** take their skill from the 10419
  row, with no clamp. **Our server sends 0 there**, so such an opponent
  would race at skill 0 (whether such rows reach the grid on our server is
  open, §2.3).
- **Verdict for #1548 (keep as an input?): keep R and the per-series
  store; replace the update rule; rebase the references** (§1.6).
- **Simulated finish times** (§3, 2026-12-09): when the player finishes,
  or quits after 30 s, unfinished AI cars are extrapolated from their real
  race. Only a quit in the first 30 s invents their times from `.rr_ai`.
  The player's own place never comes from a simulated time.
- **`.rr_ai`** (§4): EA's measured AI laps per car and layout (stock and
  upgraded, skill 0 and 100). Our Hard bench reproduces the skill-100
  flying lap (147 of 150 rows within 0.1 %). Rebuild for the new AI: bench
  a sample per layout and rescale; the files ship as a normal asset
  update.

## 1. How the series skill changes after a race

### 1.1 When it runs

`UploadResultTask` (vtable 0x1e9dd98, ctor 0xf4bc44, run 0xf4bca0) is
created at the end of a race by each game mode (StandardRaceMode
0x103d338, EliminationMode 0xffa2d4, DragRaceMode, ... 14 call sites) [R].
Constructor arguments: `+0x10`/`+0x14` race result (time in ms for timed
modes), `+0x18` finishing position (0-based, −1 DNF), `+0x1c` "has rule 0xb"
(0xf4486c; likely rolling start [I]) [R].

The task is **not created** when the mode's DNF flag (`mode+0x6f`) or
`+0x70` is set, or the race time is impossibly low (StandardRaceMode
0x103cf4c..0x103cfb4, 0x103d2bc..0x103d2d4) [R]. So quits and DNFs change
nothing [R gate, I meaning].

In the task, the update is skipped when [R]:

| Check | Site |
|---|---|
| not a career event (no current event, or game mode 0xe) | 0xf4be38..0xf4be80 ("Skipped upload because this is not a career event.") |
| player drove less than 300 m | 0xf4beb4..0xf4bef0 |
| car is degraded (stats below 0.4 × a PR-like sum) | 0xf4c040..0xf4c14c |
| debug "Disable Skill Calculation" (`[0x1335d78]+5` = 0; default 1) | 0xf4c334..0xf4c33c |
| event type 13 (TimeTrial), or event `+0xa2` set | 0xf4c314..0xf4c330 |
| event `+0xa3` set and no podium | 0xf4c340..0xf4c3ec |
| event `+0xb2` set (Ultimate Driver / mode 4 events): only when that item's state is 2 | 0xf4c354..0xf4c3e8 |

events.dat (50,374 events): `+0xa2` is set in 1,873 (1,449 Cup, 178
NASCAR), `+0xa3` in 238, `+0xb2` in 3,846 [R]. With TimeTrial, **4,263
events never update S; 71 update only on a podium; 46,040 always** [R].

- **No read of the AI Skill override (0x1f815f0)** in this path; it is
  only read by the AI (0xbd3b6c..0xbd3c1c) [R]. With Easy/Hard set, S keeps
  being updated from your times; only the AI cars ignore it.
- Restart: no result is produced, so no update [I].

### 1.2 The result skill R (0xf4c208..0xf4c294, 0x1347ed0)

Chosen by event type (jump table 0x4f2a44; type names from 0xc68978) [R]:

| Event type | R |
|---|---|
| 1 H2H, 2 Cup, 12 Hunter, 13 TimeTrial, 14 Fuel, 15 NASCAR | time-based, 0x1347ed0 (below) |
| 0 Elimination | skill of the AI the player beat: the car just behind (+1 if the player won, −1 if last) (0xffa8c0, slot `+0x178`) |
| 7 SpeedRecord, 9 Autocross, 10 SpeedSnap, 11 DragRace, 16 SpeedGate | 0x1348240 with field 0x24 / 0x1c / 0x18 / 0x20 / 0x28 of the `.rr_ai` record (not traced) |
| 3 HotLaps, 4 Endurance, 5, 6, 8 | R = S (no change from R) |

**Time-based R** (0x1347ed0, 0x1347928) [R]:

1. Look up the player's car in the track's `.rr_ai` (0x1348f08; car id
   match; "Using default AI values for '%s' on track %s" if missing).
2. Two reference race times, each from a first lap plus (laps − 1) flying
   laps (or laps × flying lap with rule 0xb):
   - **fast** T100 from fields `+0xc` (first lap) / `+0x14` (lap);
   - **slow** T0 from `+0x10` / `+0x18`;
   - the same for the upgraded car from `+0x24`/`+0x2c` and `+0x28`/`+0x30`;
   - stock and upgraded are blended by a 0..1 value from the player's car
     (`[car+0x2d8]` vtable +0x78; upgrade level [I]);
   - NASCAR ovals (Daytona, Richmond, Indianapolis speedway) average in
     extra fields `+0x44..+0x60`.
3. pct = 100 × (T0 − t) / (T0 − T100), clamped 0..100 (t = player's time).
4. R = pct mapped through the table at 0x51be30 (pct at skill 0, 10, … 100):
   0, 17.9, 33.9, 47.3, 58.6, 68.0, 75.8, 83.5, 89.5, 95.1, 100, linear
   between, rounded.

The table matches the AI's corner factor 0.5 + 0.5 × skill/100: lap time
∝ 1/factor gives 18.2 % at skill 10, 66.7 % at 50, 94.7 % at 90 [I]. So
**R is "the AI skill whose race time equals yours"** in that car on that
track [I]. Position does not enter R; it only decides podium or not.

`.rr_ai` files [R]: one per layout (60), RC4 like `.nct`, version 6, track
name, then **541 records** of 345 bytes (u8 version 9, u32 car id, 44 ints,
an empty map, 40 ints that replace the first 40). Times are ms. Across all
tracks and cars: slow/fast lap **median 1.47** (p10 1.36, p90 1.60); upgraded
fast lap = 0.925 × stock fast lap (median) [R]. These are EA's own AI times
at skill 0 and 100 [I].

### 1.3 The update (CareerRanking 0x1373038)

Inputs: S (current), R, success, event type [R]. Rates from `economy.bin`
(Economy, loader 0xd0bf08; per-type entries at `Economy+0x39c + 12 × type`):

```
if success and S < R:  S = round(S + up × (R − S))          ; +0.5, trunc
elif S > R:            S = trunc(S − down × (S − R))
if not success:        S = max(0, S − (step + 1))
```

- `up` and `down` are multiplied by Ultimate Driver level factors when that
  mode is active (0xfd53ac / 0xfd53f8: 1.0 otherwise) [R].
- **success** = finishing position ≤ the event type's podium limit
  (0xc735e8, table 0x4c42ac: 2 for most types (1st–3rd), 0 for H2H (win
  only), never for HotLaps, SpearASpud, TimeTrial). Or the event's saved
  record already meets its goal (0x9ba330) [R; goal meaning I].
- The `−(step + 1)` is `mvn` of the step (0x1373164): step 2.0 → −3 [R].
  Whether EA meant −step is unknown.
- No upper clamp; R ≤ 100 keeps S ≤ 100 [R].

**economy.bin values** (file offset 0x108eb on: defaults, then 10 per-type
entries) [R]:

| | up | down | step (→ penalty) |
|---|---|---|---|
| default (all types) | 0.75 | 0.05 | 5 (→ −6) |
| Elimination, H2H, Cup, Hunter, NASCAR | 0.75 | 0.05 | 2 (→ −3) |
| Endurance | 0.75 | 0.05 | 3 (→ −4) |
| SpeedRecord | 0.25 | 0.05 | 2 |
| Autocross, SpeedSnap, DragRace | 0.30 | 0.05 | 2 |

Default S for a new series: **50** (`Economy+0x224`) [R].

### 1.4 Where S lives, and the other writers

- CareerRanking object (`game+0x478+0xdd8`): a map stream id → skill, plus
  the active stream id at `+4` [R]. **Per series (stream)**, not per event
  or car. 0x1372ca0 sets the active stream (19 callers: series screens,
  race set-up; 19 call sites in 17 functions) and creates the entry at 50
  [R].
- Saved with the career: serializer 0x13733e8 writes `m_nSkill` and
  `m_nStreamSkillList`, called from the career save 0x152f240
  (`m_CareerSkill`) [R]. Whether the server keeps a copy was not traced [I].
- Read by: opponent set-up (0x9f61b8 → finaliseOpponentList 0x13593cc,
  `ai-pace.md` §10.2) [R], and other functions (30 call sites of the
  getter 0x1372f90; §2.4) [R].
- **Other writers** [R]:
  - **Goal result** 0xf98574 → 0x1372e00 (add, floor 0): on a goal-type
    result (task with "Goal Failed" / "Alternative Goals", 0xf2f2a4) it adds
    event `+0xa8` on success (default `Economy+0x478` = 0) or subtracts
    event `+0xac` on failure (default `Economy+0x474` = 2); 9999 = use the
    default. events.dat: `+0xa8` ≠ 9999 in 930 events (mostly 5, 0, 3),
    `+0xac` in 818 (mostly 2, 0, 4, 1) [R; "goal" I].
  - Debug: "Increment/Decrement Player Skill" (0x14e919c / 0x14e90dc, ±1),
    "Disable/Enable Skill Calculation" (0xe3e720), "Set skill" (0xe43514,
    `docs/ai-difficulty.md`).
  - Not AISkillVariance: it changes `car+0x73c` in NASCAR only, not S
    (`ai-pace.md` §1).
- After the update, Ultimate Driver events (mode 6) also pass S to the UD
  manager (0xfd3040) [R].
- R is sent with every result upload (f8; the upload is skipped when
  R > 100, §2.2) [R]. EA's server likely returned it as the skill of
  friend and time-shifted rows (`+0x7c`, §2.3) [I].

### 1.5 Simulation (Cup rates, start 50)

| Player | Races | S |
|---|---|---|
| Wins, time at or under the fast reference (R = 100) | 4 | 50 → 88 → 97 → 99 → 100 |
| Wins with R = 80 | 3 | 50 → 73 → 78 → 80, stays |
| Podium but slow (R = 30) from S = 90 | 30+ | −3, then −2, then −1 per race |
| Always 4th, even with R = 70 | 17 | −3 per race → 0 |
| Always last (R ≈ 0) | 11 | 50 → 44 → 38 → … → 0 |

- A big winning margin adds nothing beyond R = 100: R is capped at the
  fast reference.
- **Outside the podium S always falls**, however fast the player was.

### 1.6 Verdict for #1548 step 3

**Reasonable as an input, with changes.** Keep:
- **R as a measure.** It measures pace against reference times for the
  player's car and track, not position. That is a sound skill signal, and
  it already exists for 541 cars × 60 layouts.
- **The per-series store.** It is saved with the career, starts at 50 and
  feeds the field directly.

Change:
1. **The update rule.**
   - The podium gate means S cannot rise without a podium, and every
     non-podium finish costs 3 points regardless of pace. A fast player who
     loses positions to contact, or one in an under-powered car, sinks
     to 0.
   - The 0.75 up / 0.05 down asymmetry makes S jump up and creep down.
   - Our own rule could move S toward R in both directions (one rate),
     with no podium gate.
2. **The references must follow our AI.** The `.rr_ai` times are EA's AI at
   skill 0 and 100. After the overhaul (faster Hard, Pro) the same R maps
   to a slower AI than it should, so the field would be too strong for a
   player whose R is high [I].
   - The table 0x51be30 is fitted to the old 0.5 + 0.5 × skill factor.
   - Either regenerate the `.rr_ai` fast times with our AI (bench, #1435),
     or rescale R onto the new scale.
3. Cars missing from `.rr_ai` (ids beyond the 541) fall back to default
   values. Their R is unreliable [I].
4. R is capped at 100 = EA's Hard. A player faster than that gives no
   signal for Pro.

### 1.7 Levers (phase D)

| Lever | Site | Effect | Risk |
|---|---|---|---|
| Rates per event type | `economy.bin` 0x108eb.. (up, down, step) | data only: e.g. down 0.25, step −1 → penalty 0 | Low; asset update. step = −1 removes the non-podium penalty (mvn → 0) |
| Default S for new series | `economy.bin` (Economy+0x224 = 50) | starting difficulty | Low; data |
| Podium gate | 0x1373040.. (flag w2) / 0xc735e8 table 0x4c42ac | allow rise without a podium | Low; one table or branch |
| Result skill table | 0x51be30 (11 floats) | rescale R to the new AI | Low; constants |
| Reference times | `.rr_ai` per track (541 × 345 bytes) | match the new AI | Medium: needs bench runs per car and track |
| Goal deltas | events.dat `+0xa8/+0xac`, `economy.bin` +0x474/+0x478 | goal success/fail skill change | Low; data |
| Replace the update | 0x1373038 (one caller, 0xf4c40c) | our own rule, keeps the store | Medium: new code |

### 1.8 Open

- The `[car+0x2d8]` vtable +0x78 blend value (upgrade level [I]).
- Special-mode R (0x1348240, fields 0x18..0x28) and rule 0xb (rolling
  start [I]).
- 0xf986bc and the goal task 0xf2f2a4: which events count as "goal" results.
- `+0x70` in the race modes (abandon? restart?).
- Whether the server stores or overrides `m_nStreamSkillList` (cloud save).
- Default AI values used for cars missing from `.rr_ai`.
- Field order of the 40 ints beyond the ones used (`+4`, `+8`, `+0x1c`,
  `+0x20`: likely start-phase times).

## 2. Where it is stored and synced

### 2.1 Run time and save

| What | Where | Notes |
|---|---|---|
| CareerSkill object | `Character+0xdd8`, Character = `[global]+0x478`; getter 0x152de3c (`add x0, x0, #0xdd8`) [R] | constructor 0x1372c84: `+0` = 0, `+4` = −1, empty map [R] |
| `+0` `m_nSkill` | int, saved [R] | a single career skill, probably legacy (no reader found by offset) [I] |
| `+4` active stream id | not saved; −1 at start [R] | set by **SetActiveStream 0x1372ca0**, which creates the map entry with the default skill if missing [R] |
| `+8..+0x18` `m_nStreamSkillList` | std::map<int stream id, int skill> (node: key `+0x1c`, value `+0x20`) [R] | saved by name [R] |
| Get skill 0x1372f90 | value for the active stream; if the stream is −1 or missing, logs "The skill for the active stream couldn't be found. Falling back to the default skill." (CareerRanking.cpp:134) and returns the default [R] | 24 callers (§2.4) |
| Add skill 0x1372e00 | `map[active] = clamp(skill + delta, 0, 100)` [R] | the debug +/− (0x14e90dc, 0x14e919c) and 0xf98574 |
| Update 0x1373038 | after a race, from 0xf4c40c only [R] | off in PRR builds (`noskillcalc`) |
| Default skill | **Economy `+0x224` = 50** [R]: develified `economy.bin`, decrypted file offset 0x108f7, read at 0xd0e318 (Economy constructor 0xd0bf08; `[0x1f6d960]`) | `economy.bin` is in `.depot/` and our asset update already ships it (`docs/economy.md`), so the default can be changed with no lib patch [I] |

- **Save:** `Character::Serialise` 0x152f240 writes `m_CareerSkill`
  (name 0x43369a, at 0x152fa08). Its body 0x13733e8 writes `m_nSkill`
  (int) and `m_nStreamSkillList` (map writer 0x9c07d0) [R].
  - Before that, 0x13732f0 sets `map[1] = 0` and queries the name
    `m_nStreamSkillList`, when the serialiser flag `+0xc` is set
    (likely a load-time migration) [I].
  - The file is the career save `character.2.dat` (`docs/save-file.md`;
    `analysis/character-save.md` lists `m_CareerSkill` at 0xdd8) [R].
  - Cloud save would carry it, but our CC does not implement cloud save
    (`analysis/cloud-save.md`).
- **Update-rate table:** Economy `+0x39c + 12 × type` (up, down, step), §1.3 [R].

### 2.2 The server

- **10451 result upload** (`UploadResultTask`, Start 0xf4bca0;
  `analysis/race-stats.md` §3). The record is built at 0xf4ce9c..0xf4d024
  [R]:
  - f7 = the skill after the race (`[sp+0xc]`: the update result, or the
    pre-race skill when the update is off);
  - f8 = this race's result skill (w21).
  - The result skill comes from a switch on the event type
    (0xf4c208..0xf4c294). Most types call 0x1348240 or 0x1347ed0: the
    player's time placed between two reference times of the car's time
    table, 0 = slow end and 100 = fast end, capped at 100 [R].
  - Some types pass the task's raw value `[x19+0x14]` instead [R]; those
    can exceed 100 [I].
- **The "> 100" check** (0xf4ce8c, 0xf4d0b0): an upload goes ahead only
  if f8 ≤ 100 **and** the result is better than the previous one. Above
  100 it is logged ("Skipped result upload because result skill (%d) >
  100") and not queued [R].
  - A new scale that changes what the result skill means must keep f8 ≤
    100, or Time Trial times stop reaching our leaderboard.
- **What CC does with f7/f8:** `rr3_cc_blob.race_history` keeps them as
  `f7`/`f8`. `add_history` uses only mode, event, time, car, PR and stats.
  `--race-history` (v5.93) appends every field of every record. So the
  server already holds a log of the series skill and result skill per
  race, for every player on a recent build [R].
- **Replies that carry a skill:**

  | Reply | Field | What CC sends |
  |---|---|---|
  | 10419 friends' results | row 4th u32 → `+0x7c` (`analysis/friends.md` §3) | 0 (`friends_reply`: `u32(0, 0, 0, 0, 0, rank, ms)`) |
  | 10459 mail rows | same row layout | 0 |
  | 10516 Ghost Challenge rows | no skill field | – |
  | 10477 leaderboard rows | not traced here | – |

  No reply was found that sets the player's own series skill [I].

### 2.3 Friend and time-shifted (TSM) opponents

`RacerManager::finaliseOpponentList` 0x13595c4 [R]:

1. **Rows come from the friends map** `RM+0xf8`, keyed by event (filled
   from 10419 or loaded from `res_<event>.pld`, 0x1356c68). Rows are
   0xa0 bytes [R].
   - If the flag `[sp+0x1c]` is set, only rows whose car PR, computed
     from the row's four stats (`+0x8c..+0x98`, the game's PR formula),
     equals `[sp+0x38]` are taken (0x13598e0..0x1359924) [R]. The flag's
     source was not traced.
   - Our server sends stats 0 (PR 84), so with that filter on, our rows
     rarely match [I].
2. **"Add Opponents for friends":** the row of member `RM+0x198` (a
   challenged friend; −1 normally) [R].
3. **"Add Opponents with new times":** rows with bool `+0x6d` = 1 and
   skill `+0x7c` ≥ 0 [R]. Our server sends `+0x6d` = 0, so none [R/I].
4. **"Add new times for anyone else":** every other row, up to the grid
   [R].
5. 0x134db00 copies the row into a racer slot, **`slot+0x178 = row+0x7c`
   with no clamp** (0x134dc00) [R]. The 1..100 clamp of 0x135b098 is on
   the AI path only. The row reader caps 101+ to 0 [R].
6. "Add Random Opponents" takes slots from `RM+0x1c0` (0x180-byte slots,
   `ROM session` SQLite) with their own `+0x178`. The source was not traced.

So with our server, any friend row that becomes an opponent drives at
skill 0 (Easy pace, `ai-pace.md` §2), unless something later overwrites
`+0x178` [I]. The AI stagger only fills the remaining slots.

**The "TSM matching" callers of effective skill (0x1013cac, 0x101616c,
0x1016518, 0x102136c) are not matching code** [R/I]. Each does
`time = 0x13478f4(0x1348f08(car), 5, 4, skill) + rand % 3000`, with
0x13478f4 = `t[5] + (t[4] − t[5]) × skill / 100`. That is a simulated
finish time for an AI car, from the car's time table interpolated by
skill. 0x101616c and 0x1016518 are reached from SRM race end
(0x103cf04). `ai-pace.md` §1's label "TSM / time-matching" should read
"simulated finish times" [I].

### 2.4 Other readers of the series skill (0x1372f90)

| Caller | What [R/I] |
|---|---|
| 0x1358be4 (via the RacerManager) and 0x135a8dc | base skill S of the AI field (`RM+0x19c`) (`ai-pace.md` §10) |
| 0xf77e30, 0xf7acd4, 0xf7b004, 0xb2f0d0 | OMP / P2P (match creation, "Not enough players"): `0x135a8dc(RM, series skill)`, so OMP AI fill uses the player's series skill [I] |
| 0xb05810 (`LOAD_STATE_OPPONENTS`), 0xb0a584 (`OpponentModifierSkillLerp`) | race load: opponent stat boosts by series skill (`ai-pace.md` §3) |
| 0xfffb3c | rule-set setup (`FullAssistsTargetSkill`, `skillvariance`) |
| 0xffb78c | picks a racer with `S − 5 ≤ slot skill ≤ S` |
| 0xf9f5ac | switches the active stream, reads, switches back: copies a skill between two streams [I] |
| 0xfe6558, 0xf4bca0 | analytics events "Driver Skill", "Result Skill", "Driver Skill in Ultimate Driver", "Driver Skill in Quest" (EA telemetry, dead) [I] |
| 0xb327dc | stores it in a record at `+0x78` for the skill manager (0x133854c) [I] |
| 0x1030a80, 0x9f5634, 0x9f60ac, 0x149c66c, 0xb2f0d0 | game mode set-up, debug race selector, car select; not traced |
| 0x13366e0, 0x135e944, 0x136f488, 0x14e6e70, 0xe29260, 0xe43230, 0xe43514, 0xa6c790 | debug: skill manager page, RacerManager ImGui ("My Skill", "##skill"), "player skill: %d", the AI menu (Current / Set skill) |

- **Show Skill in Name** 0x1337cec: reads the effective skill (0xbd3bb4)
  for each car and adds it to the shown name. Display only [R/I].
- `practice_ai_skill` (0xd0102c): a start-up config key that sets
  `[0x1f6d5d8]+0xe8` when it is −1 [R]. Debug [I].

### 2.5 What a replacement has to stay compatible with

| Part | Breaks if the series skill is replaced or ignored? |
|---|---|
| Save (`m_nStreamSkillList`) | No, if left in place: the map still loads and saves. A replacement can ignore it, or reuse it as storage, since it is per stream and already saved |
| `economy.bin` default (50) | Only matters while the map is used. Shipped by our asset update |
| 10451 upload | **f8 must stay ≤ 100**, or Time Trial results stop uploading. f7 is free (log only on CC) |
| Simulated finish times (0x13478f4) | Read **effective skill on EA's 0..100** against the car's time table. A new scale that changes `car+0x738+8` changes these times. Keep a 0..100 value there, or patch the four callers |
| Result skill (0x1348240, 0x1347ed0) | The same time table. Unaffected unless the replacement uses it |
| Friend / TSM rows (10419) | Skill comes from the server (row `+0x7c`, 0..100). The server can send our own value per row (a server change, no lib change) |
| OMP / P2P AI fill | Takes the series skill as base. Same path as career |
| Debug menu (Current / Set skill, `noskillcalc`) | Reads and writes the map; keeps working if the map stays |
| Analytics | Dead (EA) |

- **Replacing it with no lib change is partly possible** [I]:
  - the default skill (`economy.bin` `+0x224`);
  - friend rows' skill (CC);
  - the per-track scale (`mgrRacerSettings.bin`, `ai-pace.md` §10.4).
- **A per-player skill sent by the server needs a new reply or a lib
  hook.** No existing reply sets the series skill [I].

### 2.6 Open

- `m_nSkill` (`+0`): any reader (only the serialiser found).
- 0x13732f0: is the `map[1] = 0` a load migration, and when is the
  serialiser flag `+0xc` set?
- When SetActiveStream (0x1372ca0) runs (19 call sites, e.g. 0x104a308,
  0x1388c68, 0x149c66c, 0x14a55f8, 0x14c1924, 0x14c9db8).
- Which stream id a career race uses (series, LTS, round).
- The flag `[sp+0x1c]` (PR filter on friend rows) and whether friend rows
  become opponents in normal career races on our server (needs a
  10419 reply with rows for that event; `friends_reply` sends rows since
  v5.16).
- The car time table behind 0x1348f08 (where its times come from) and
  0x1347ed0's result-skill rule.
- Which event types pass a raw value as the result skill (`[x19+0x14]`),
  and whether it can exceed 100.
- 10477 leaderboard rows: whether they carry a skill.
- Server data: the `--race-history` log holds f7/f8 per race and could
  show the real spread of series and result skills (server file, not in
  the repo).

## 3. Simulated finish times for unfinished AI cars (2026-12-09)

Home issue #1548. Tom, 2026-12-09: after a quit, the results screen still
shows a total time for every AI car. Static analysis of the develified lib
and the 60 `.rr_ai` track files (decrypted as in §4). [R] = read in the
disassembly, [I] = inferred. **Nothing here is tested in game.**

### 3.0 Short answer

- **There are two ways the game fills in an AI car that has not finished,
  and only one of them is invented** (`RuleSet_FixedLapRace`, used by
  StandardRaceMode, NASCAR, H2H, Fuel, Promotional, Demo and Split
  Screen) [R]:
  - **Extrapolated from the car's own race** (0x1016518): total =
    the car's elapsed time × (race distance ÷ distance it has covered).
    Used when the player finishes normally, and when the player quits
    **after 30 s** of race time. Order = the real running order at that
    moment.
  - **Invented** (0x101616c): total = laps × (slow lap + (fast lap − slow
    lap) × skill / 100) + random 0–2.999 s, from the car's `.rr_ai`
    record. Used only when the player quits **within the first 30 s**,
    or before their race timer has started. Order = sorted by the
    invented totals; the real race plays no part.
- **The player's position is never decided by a simulated time** [R/I]. A
  finisher is ranked by the real running order; a quitter is put last
  with the DNF flag, and a DNF creates no result upload and no series
  skill update (§1.1).
- **EA's `.rr_ai` "fast lap" is the AI's own stock lap at skill 100,
  alone on track.** It matches our bench (AI ignores other cars, Hard)
  to the millisecond on Daytona Road Course and within 0.01–0.04 s on
  Laguna Seca, Silverstone GP and Interlagos [R: values]. So EA generated
  the references with this AI. Regenerating them for the new AI means
  rerunning the bench per car and track, at the new top skill and at the
  bottom one.
- **The invented totals ignore the standing start:** they use the flying
  lap for every lap, about 4.4 s (median) faster than a real first lap,
  partly offset by the 0–3 s random term [R/I].

### 3.1 Where the results table is built

The results table is a vector of 0x34-byte rows, one per finishing
place (row index = place, 0-based); writer 0xf44878(table, row, col,
value), reader 0xf44840, row count 0xf44824 [R]:

| Col | Meaning [R/I] |
|---|---|
| 0 | car index (0 = player) |
| 1 | race total (ms), or best lap in best-lap-ranked races |
| 2 | best lap (ms) |
| 5 | DNF flag (1 = did not finish) |
| 6–10 | used by the result screens (points / wins; not traced) |

Per-car timers are `RuleSet_StandardRaceTiming` objects (0xb8 bytes;
vtable 0x1ea76e0) [R]:

| Timer | What |
|---|---|
| `+0x28` state | 0 = not started, 1 = running (set by 0x102da60, the timer start), 2 = finished (set by 0x102dd6c) |
| vt+0x10 → `+0x58` | current lap time |
| vt+0x18 → `+0x64` | best lap |
| vt+0x20 → `+0x60` | last lap |
| vt+0x28 → `+0x50` | race total (elapsed) |

At race end the mode calls, in order (StandardRaceMode 0x103cf04
→ 0x103d0f0 / 0x103d100; Promotional 0x1007ea0; Split Screen 0x103b30c)
[R]:

1. **0x1015cb0, real results:** every car whose lap count reached the
   race's laps gets its row (place from the live running order `+0x28`,
   race total, best lap). It also writes each racer slot's place
   (`slot+0x90`).
2. **0x1015f98(DNF = `mode+0x6f`), the rest** (below).
3. 0xfea9e4: hands the table to the listeners (result screens, career
   completion "Race Complete: Pos %d" 0xf2e750, Facebook "beaten friend"
   0xf43b6c, …).

### 3.2 0x1015f98: which method fills the unfinished cars

| Player | Condition | AI cars still running get |
|---|---|---|
| finished | (timer state 2) | **extrapolated** (0x1016518) |
| quit / DNF | race total > 29,999 ms | **extrapolated** (0x1016518), player row last with DNF flag |
| quit / DNF | race total ≤ 29,999 ms | **invented** (0x101616c), player row last with DNF flag |
| any | player timer not started (state 0) | **invented** (0x101616c) |
| – | race type (`game+0x10c78`) = 0x17 | places only, no times (type not identified) |

The 30 s rule is the compare with 0x752f at 0x101609c [R].

### 3.3 Extrapolated (0x1016518)

For each car that has not finished (timer state ≠ 2) [R]:

- place = its live place; when the player quit, cars behind the player
  move up one (0x101682c..0x101683c);
- distance done = laps done × spline nodes × 16 + current node × 16
  (`body+0x1a8`; spline from 0xbdee8c → 0xbdf4a4, nodes at `+0x18`);
- **race total = elapsed × laps × (nodes × 16) / distance done**
  (0x1016744..0x10167a4), clamped ≥ 0;
- best lap = its real best lap if it completed one, else (multi-lap
  races) total / laps.

So this is the car's real average pace carried to the flag, including
its start and any incident [R/I]. A car with no distance yet would divide
by zero (a huge time, clamped) [I].

**Best-lap-ranked races** (`[game+0x10d88]+0x10c` = 1; which events: not
traced): an AI car with no completed lap gets `max(its .rr_ai lap,
player's best + 1) + random 0–0.999 s`, sorted, so it can never beat the
player's best lap [R]. With a DNF the floor is 1 ms instead.

### 3.4 Invented (0x101616c)

For each AI car 1..n−1 [R]:

```
lap   = slow + (fast − slow) × skill / 100      ; 0x13478f4(rec, 5, 4, skill)
total = laps × lap + rand() % 3000              ; ms
```

- `rec` = the car's record in the track's `.rr_ai` (0x1348f08):
  index 4 = **fast flying lap** (skill 100), index 5 = **slow flying
  lap** (skill 0). The first-lap fields (2, 3) are not used [R].
- skill = the effective skill (0xbd3bb4: the AI Skill override if set,
  else the car's own) on EA's 0..100 scale [R].
- `rand` is the game's shared generator (0x10a2738, 64-bit state at
  0x1fa0cd0) [R].
- The cars are sorted by total (0x101a0f0), and rows 0..n−2 get them in
  that order: the invented order replaces the real one [R].
- Best lap column = `lap` (no random term) [R].
- Not used: laps done, distance, elapsed time, position at the quit [R].

**Size of the start error** (all 60 files, 541 cars): the real first lap
is longer than the flying lap by 4.4 s at the fast end (median; p10 2.1,
p90 6.6 s) and 3.7 s at the slow end. The random term adds 1.5 s on
average. So invented totals run about 3 s faster than the same AI would
really finish [R values, I effect].

### 3.5 Other modes

| Mode | Unfinished AI | Site |
|---|---|---|
| Elimination | real places only, no times (0x101403c). If the player's timer never started: a **random order** (mt19937 seeded from `/dev/urandom`) with `.rr_ai` laps in the lap column (0x1013cac; it reads car i+1's record for row i, likely a bug) | EliminationMode 0xff9fa0 → 0x1013bf0 |
| Tutorial | real results only (0x1015cb0) | 0x104ec10 |
| Two-car copy 0x10212a0 → 0x102136c (H2H-like, invented + extrapolated) | no caller found: dead [R] | – |
| Endurance (`RuleSet_Endurance`) | not traced | – |
| OMP AI fill, Time Trial | not traced (no AI in Time Trial) | – |

Race Selector Cup races are StandardRaceMode [I], so they follow §3.2.

### 3.6 What the simulated times decide

| Output | Uses simulated AI times? |
|---|---|
| Results screen times and the order of unfinished AI | yes |
| Player's place, rewards, goals | no: place = live order (finish) or last (DNF) [R/I] |
| Series skill update, result upload (10451) | no: a DNF makes no upload task (§1.1); a finisher's R uses only the player's time [R] |
| Elimination R (skill of the beaten AI) | no: by place [R] |
| Racer slot place `slot+0x90` | only finished cars (0x1015cb0) [R] |
| "Beaten friend" message (0xf43b6c) | reads places; with a DNF the player is last [I] |

### 3.7 Other invented or reference-driven AI values

- **`.rr_ai` copy in every car:** at race load each car gets its
  `.rr_ai` record copied to `car+0x1a0..+0x250` (0xb0aee4 → 0xc281c0)
  [R]. Readers not traced.
- **Velocity pull behind a car** (`ai-phase-b.md` §1.6): the only
  in-race edit of AI motion outside the physics.
- **Result skill R** (§1.2) and the friend/TSM analytics (0x1018464:
  "TSM AI Result", "Target Result" `slot+0x88`, "AI Skill", "Actual
  Result"): the AI drives normally with the record's skill; the target
  time is only logged [I].
- **EA's AI-times writer** 0xbdb348 ("%s%s-%s_times_%s.txt", "Warning:
  %s skidded %f metres on track %s-%s while timing", file mode "a+"): no
  caller (dead) [R]. Likely the tool that produced the `.rr_ai` times
  [I]. EA's benchmark mode (0xfebe60) also reads 0x13478f4 [R].
- No catch-up, warping or teleport of AI cars was found on these paths
  [I: not exhaustive].

### 3.8 Check: `.rr_ai` fast lap vs our bench (Hard, AI ignores cars)

| Car | Track | `.rr_ai` fast lap | Bench (`ai-lap-bench.md` §12) |
|---|---|---|---|
| Acura NSX GT3 (320) | Daytona Road Course | 96.734 | 96.734 |
| BMW M4 GT3 (483) | Daytona Road Course | 95.953 | 95.953 |
| Mercedes AMG GT3 (237) | Daytona Road Course | 92.686 | 92.713 |
| NSX GT3 | Laguna Seca | 73.832 | 73.850 |
| AMG GT3 | Laguna Seca | 74.514 | 74.522 |
| NSX GT3 | Silverstone GP | 104.808 | 104.833 |
| NSX GT3 | Interlagos | 82.137 | 82.112 / 82.127 |
| AMG GT3 | Interlagos | 80.949 | 80.992 |
| M4 GT3 | Bathurst | 109.307 | 109.202 |

So **fast lap = this AI's stock lap at skill 100** [R values, I
meaning]. By the same logic, slow lap = skill 0 and "upgraded fast" =
fully upgraded at skill 100 [I]. Bathurst differs by 0.1 s (the bench
there used the pool; track data may have changed since EA's run) [I].

### 3.9 What the overhaul must change

1. **Regenerate `.rr_ai` from our AI** once the new driving is in:
   - fast lap = Pro (or our top level), slow lap = our bottom level,
     stock and fully upgraded, first lap and flying lap;
   - the bench already logs per-car laps; it needs the skill 0 runs and
     the first-lap value, then a writer for the `.rr_ai` format
     (§4 has the layout);
   - 541 cars × 60 layouts is too many to run by hand; prioritise the
     cars and tracks in career events, or derive the rest by scaling
     [I].
   - Shipping: one file per layout, through our asset update.
2. **Or rescale instead of regenerate:** a per-skill factor on the
   result of 0x13478f4 (one site, five callers) if the new AI is a
   steady percentage faster [I].
3. **Fix the invented formula** (0x101616c): add the first lap (fields
   2, 3), or make the quit path always extrapolate (drop the 30 s rule)
   so every result comes from the real race [I].
4. **Skill scale:** 0x13478f4 reads EA's 0..100 effective skill. With
   our scale (Pro = 100, Hard ≈ 97) the interpolation must use the same
   mapping as the pace code, or the files must be regenerated on our
   scale.

### 3.10 Levers

| Lever | Site | Effect | Risk |
|---|---|---|---|
| Always extrapolate on a quit | 0x101609c (`cmp w0, #0x752f`) | no invented results after any quit with progress | Low; a car with 0 distance needs a guard |
| Add the first lap to invented totals | 0x101616c (laps × lap) | invented totals ~4 s slower, closer to real | Low; new code in a cave |
| Rescale reference laps | 0x13478f4 (5 callers: results, Elimination, benchmark) | references follow the new AI without new files | Low; a factor per level, needs bench data |
| Regenerate `.rr_ai` | 60 files, asset update | references = new AI | Medium: bench runs at two skills per car and track |
| Best-lap floor at player's best + 1 | 0x1016594 / 0x1016650 | AI without a lap can't beat the player | Low; only best-lap-ranked races |

### 3.11 Open

- Which races are best-lap-ranked (`[game+0x10d88]+0x10c` = 1) and what
  race type 0x17 is.
- Endurance, OMP AI fill: how their unfinished cars are filled.
- Readers of the `.rr_ai` copy at `car+0x1a0` (AI start phase?).
- Results-table columns 3, 4, 6–10.
- Whether the player's timer starts at the lights or at the first line
  crossing (state 0 window).
- Restart: assumed to produce no results [I].

## 4. EA's `.rr_ai` reference-time files: format, use and rebuild (2026-12-09)

### 4.0 Short answer

- Each `.rr_ai` holds, per track layout and per car, **EA's measured AI lap
  times**: stock and fully upgraded, each at skill 100 and skill 0, for
  time to the start line, the standing-start lap and the flying lap; then a
  separate NASCAR set and the special modes. [R]
- The game uses them for every AI time it does **not** drive: the invented
  finish times after a quit in the first 30 s of a race (§3.2; later
  quits are extrapolated from the real race), the result "skill"
  rating, the codriver session length and the special modes. [R]
- **Our bench measures exactly the same number.** 147 of 150 Hard bench rows
  equal `U0_S1_RunningStart` within 0.1 % (median ratio 1.000). EA built
  these files by timing in-game AI laps, with tooling that is still in the
  lib as dead code. [R]
- Rebuilding is practical: a per-track rescale from bench samples, plus
  refitting the skill formula. Full regeneration is about 16,000 races.
  The files are the same for every GPU, so one set of 60 ships to everyone.

### 4.1 Format and encryption

| Item | Value |
|---|---|
| Path | `Tracks/<track>/<layout>/<layout>.rr_ai`, built by 0x141d774 (".rr_ai" at 0x476071) [R] |
| Encryption | RC4, same key as `.nct` (key at [0x1f6dd98], decrypt 0x12bc330); `rr3_nct.crypt` works [R] |
| Loader | 0x1349784: header 0x1349374, records 0x1348544, map 0x1348960; track set 0x1349240 [R] |
| Header | u32 version (6; the only one accepted), u32 len + track name, u32 record count [R] |
| Record | u8 version (6/7/8/9 handled; all files are 9), u32 car id, 44 × i32 times (ms), u32 map count (always 0), 40 × i32 (in all 32,460 records, identical to the first 40) [R] |
| In memory | 0xd0 bytes per record; time k at rec+4+4k. Unset values are 696696 ms [R] |
| Size | 541 records, 186,668 bytes per file [R] |

#### The 44 times (LapType table at 0x1fb3928, used by 0x1349b88)

U = upgraded (0 stock, 1 fully upgraded); S1 = skill 100, S0 = skill 0.

| k | Name | Read by |
|---|---|---|
| 0/1 | U0_S1 / U0_S0 TimeToStartLine | no reader found (median 6.7 s; 4,351 zeros) |
| 2/3 | U0_S1 / U0_S0 StandingStart (first lap) | 0x1347928 race times; 0xcac898 codriver (k 3) |
| 4/5 | U0_S1 / U0_S0 RunningStart (flying lap) | 0x1347928, 0x13478f4, 0x1347ed0 |
| 6..11 | same six for U1 | same readers, blended by the upgrade level |
| 12..23 | Nascar_ copies of 0..11 | 0x1347928 when event type is 0xf (NASCAR) |
| 24..27 | SpeedSnap U0_S0, U0_S1, U1_S0, U1_S1 | 0x1348240, type 10 |
| 28..31 | Autocross (same order) | 0x1348240, type 9 |
| 32..35 | Dragrace | 0x1348240, type 11 |
| 36..39 | SpeedRecord | 0x1348240, type 7 |
| 40..43 | SpeedGate | 0x1348240, type 16 (mostly 696696) |

The special-mode jump table is at 0x4f2a44. The NASCAR times are measured
separately: they equal the normal ones in only 110 of 32,434 records. [R]

#### How the game uses them [R]

| Function | Use |
|---|---|
| 0x13478f4 | Simulated finish time = t5 + (t4 − t5) × skill / 100 + random. Callers 0x1013cac, 0x101616c, 0x1016518, 0x102136c, 0xfebe60 (invented finish times after an early quit, §3.4; the best-lap floor, §3.3; Elimination; EA's benchmark) |
| 0x1347928 | Race time: standing lap + flying lap × (laps − 1); rolling start = flying lap × laps; ovals average with 16/17 or 22/23 |
| 0x1347ed0 | Result skill: where the player's lap sits between t5 and t4 (stock/upgraded blend), as a percentage, mapped through table 0x51be30 |
| 0x1348240 | Special modes (above) |
| 0xcac898 | Codriver session length = U0_S0_StandingStart / 1000 × laps × 1.1 (1.1 at 0x49c8a8; 330 s when the value is 696696) |
| 0xc281c0 | Copies the car's record to car+0x1a0 at race load (0xb0aed8) |
| f1aef8 callers | AutocrossMode, EnduranceMode, DragRaceMode, HunterMode, 0xffda28 [I by vtable] |

### 4.2 Statistics over the 60 files [R]

- 60 files, header version 6, 541 records each, the same ids 2..610 in all of
  them. Id 420 is not in the game; ids 420 and 609 are all zeros.
- All 540 game cars (`tables/car-pr.csv`) have a record in every file.
- S0/S1 flying-lap ratio: median 1.47, deciles 1.36–1.60. Per track it runs
  from 1.31 (Le Mans Sarthe) to 1.69 (Catalunya club). Skill 0 is about
  47 % slower, which is far too slow for a modern AI.
- Standing lap = flying lap + 6.5 % (median).
- Fast lap against stock PR: r ≈ −0.97 on road courses, ≈ −0.6 on ovals.

Example, NSX GT3 (id 320):

| Layout | U0_S1 flying (Hard) | U0_S0 flying | S0/S1 |
|---|---|---|---|
| daytona-roadcourse | 96,734 | 131,395 | 1.358 |
| silverstone-gp | 104,808 | 150,711 | 1.438 |
| seca-circuit | 73,832 | 106,370 | 1.441 |
| brazil-circuit | 82,137 | 118,338 | 1.441 |

At brazil-circuit the standing lap is 86,592 (S1). Bench lap 1 from the grid
is 87,943–88,478 (+1.6 to 2.2 %, by grid slot), so StandingStart is measured
from a closer start position than our grid, or without traffic. [I]

#### Missing car fallback (0x1348f08) [R]

When a car id has no record, the game logs a warning and uses the **first
record** (car 2, 2009 Chevrolet Cobalt SS, PR 3.75) under the new id. Today
every car is covered. A car added later without a record would get Cobalt
times: very slow AI times in simulated results, and a result skill of
about 100 for any decent lap. So **every new car needs a record in all
60 files**.

### 4.3 EA's pipeline (dead code in the lib) [R]

| Address | What it does | Callers |
|---|---|---|
| 0xbdb348 | In-game timing writer: writes `_times_` text files (format version 4), with a skid warning | none |
| 0xbd7db0 | Reads those text files back (fscanf) | — |
| 0xbd6b0c | Exporter: "ai_export[", "./Logs/", "Exporting binary AI data for car = %s" | only 0xbd67e8, which has no callers |
| 0x1349954 | SaveTrackBinary: writes "../../../../rr3_res/…" and logs "Successfully updated AI data" | — |

So EA drove AI laps in game at skill 0 and skill 100, stock and upgraded,
logged the times to text, then exported the binary per track to their
resource tree. The bench match in §4.4 confirms it: the values are real AI
laps, not a formula. [R for the code; I for the workflow]

### 4.4 Rebuild options

**Key fact [R]:** 147 of the 150 bench rows at Hard (ai-bench v4/v5,
`tables/ai-bench-results.csv`) equal `U0_S1_RunningStart` within 0.1 %.
The median ratio is 1.000 (Bathurst 0.999); for example the NSX GT3 at
daytona-roadcourse is 96,734 in both. Our bench therefore reproduces EA's
fast flying lap. If Easy is skill 0, Tom's Easy runs should reproduce k 5
(for example the NSX GT3 at silverstone-gp at 150,711). [I until tested]

| Option | What | Effort | Risk |
|---|---|---|---|
| (a) Rescale | For each layout (or class), fit new/old from bench samples of the new AI; multiply k 2..11 (and 12..23 on ovals). Writer = parse, scale, re-encrypt with `rr3_nct.crypt` | Low: a few bench runs per layout, 1 script | Per-car errors where the new AI changes cars differently (PR-dependent); TTSL and the special modes stay EA's |
| (b) Regenerate | Bench every car on every layout: 60 layouts × 4 configs (U0/U1 × S0/S1) × about 68 races (541 cars, 8–10 per race) ≈ 16k races | Very high by hand; needs a bench variant for standing start, TTSL and upgraded, or automation | Low once done; impractical without automation. A sample is feasible and serves (a) |
| (c) Patch the formula or table | Refit table 0x51be30 and/or the interpolation in 0x13478f4 / 0x1347ed0 to the new skill scale (for example, a narrower S0/S1 gap) | Low: data or a few instructions; needs patch-sites and caves checks | Changes every track at once; cannot fix per-track shape errors |

Notes:
- If the new AI's skill 0 is much faster than EA's (S0/S1 ≈ 1.47), then
  either k 5 is rewritten (a) or the interpolation is narrowed (c). Doing
  both counts the change twice: pick one owner for the S0/S1 gap.
- Bench lap 1 is not StandingStart (+2 % at brazil-circuit), so scale
  StandingStart by the flying-lap factor rather than overwriting it with
  bench lap 1.
- The second 40-int block must be written identical to the first 40 (all EA
  files do this; the loader keeps only one) [R that they match; I that it
  is required].

### 4.5 Shipping

- The files are not textures: the same file serves every GPU (Mali, Adreno,
  PowerVR...). One set of 60 files. [R]
- 60 × 186,668 bytes ≈ 11.2 MB. RC4 output does not compress. [R]
- The asset update replaces any path whose md5 differs, with no signature
  check (`analysis/third-party-assets.md`), so the files ship as a normal
  asset update. [R]
- The loader checks only version 6 and the track name. Record count and
  order are free, so new cars can be appended. [R]
- Files that are not shipped keep EA's values: a partial rollout (only the
  layouts the new AI touches) works. [I]

### 4.6 Recommendation

1. Bench a sample per layout with the new AI (Hard and Easy), stock cars.
2. Use (a) to rescale k 2..11 (and 12..23 on ovals) per layout from that
   sample, and write the 60 files with one tool (parse, scale, encrypt).
3. Leave the S0/S1 gap to the data (k 5), not to (c), unless the bench shows
   the gap is the same everywhere. In that case, (c) on 0x51be30 alone is
   the smaller change.
4. Keep EA's TimeToStartLine and the special-mode times.
5. Add a record to all 60 files for every new car (to avoid the §4.2 fallback).

### 4.7 Levers

| Lever | Where | Effect |
|---|---|---|
| k 4 / k 10 (S1 flying, stock/upgraded) | `.rr_ai` | Fast end of simulated AI times; top of the result skill |
| k 5 / k 11 (S0 flying) | `.rr_ai` | Slow end; the S0/S1 gap |
| k 2/3, 8/9 (standing lap) | `.rr_ai` | First lap of simulated race times; codriver session length (k 3) |
| k 12..23 | `.rr_ai` | Same for NASCAR events |
| k 24..43 | `.rr_ai` | SpeedSnap, Autocross, Dragrace, SpeedRecord, SpeedGate |
| Table 0x51be30 | lib data | Maps lap percentage to the result skill |
| 0x13478f4 interpolation | lib code | Simulated finish-time formula (linear in skill, plus random) |
| 1.1 at 0x49c8a8 | lib data | Codriver session length margin |
| Fallback 0x1348f08 | lib code | Which record a missing car borrows (now the first record) |

### 4.8 Open

- What TimeToStartLine (k 0/1) is used for: no reader found.
- Why bench lap 1 is about 2 % slower than StandingStart (grid slot,
  traffic, or a different start point).
- The units of SpeedSnap and SpeedRecord (time or speed × 1000).
- What the f1aef8 callers do with the record (only matched by vtable).
- Whether our Easy runs reproduce k 5 (that is, whether Easy = skill 0).
- Whether the random term in 0x13478f4 should be narrowed for the new AI.
