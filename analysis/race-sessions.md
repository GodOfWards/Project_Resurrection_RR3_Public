# Race sessions (Practice → Qualy → Race): what exists, what the game does on leave and re-join (research, 2026-12-07)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

For the Design issue #1524 (Tom, 2026-12-07: "proper rooms that players
can join, leave and re-join, like an open practice … Practice → Qualy →
Race"). Research issue: #1525.

**Steps 1–2** (Tom's OK, 2026-12-07): a read of our notes
([custom-rooms.md](custom-rooms.md), [online-multiplayer.md](online-multiplayer.md),
[omp-grid-wait.md](omp-grid-wait.md), [lap-limit.md](lap-limit.md)) and of
`tools/rr3_mp_server.py` v0.57 on `main`; lib addresses in §1–6 come from
those notes. **Step 3** (Tom's OK, 2026-12-07): a static read of the
develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`),
§7. **R-Q4** (Tom's OK, 2026-12-09): the same lib, §8. **Payout**
(decision 21, the patch session, 2026-12-09): §9. The patch is
`tools/rr3_omp_session.py` v1 (`omp-session@v1`). **Nothing tested in game.**

## Short answer

| Question | Answer | Lib work? |
|---|---|---|
| R1. Re-join the session by tapping the link again | **MP already does it:** a 39 with an entry's link seats the phone in the entry's open room, or opens a new room of the entry when the current one has started (the overflow path), until the entry ends (§1). What MP lacks is a run that starts on its own after a short wait, with one phone (§3). | Only the one-phone checks (R2). The link is dropped during a race; from the results screen: test (§7.5) |
| R1. Next run from the results screen (Race Now) | The results screen's Race Now sends a public join (36), not a 39 (§2). MP v0.44 already pools 36s into **public** custom entries; a session is private (registered members), so that path needs widening to members (server) | No, if Race Now from the results screen works as #280 saw |
| R3. A driver who leaves keeps their best lap | **Yes.** Each 54 is recorded when relayed, before the 15; MP drops only the leaver's later messages (§4). But custom rooms write **no lap rows** today (only club rounds do) | No |
| R3. The others' run goes on when one leaves | **Not always.** MP's quit release (v0.36) sends the others a no-time 14 for the leaver; the game then **ends the last driver's race at once** when every other slot is finished or gone (the forfeit end, 0x10045b8) (§5) | Yes: one hook skips the forfeit end and the 30 s timer in session rooms (§7.2) |
| R2. One phone | Step 3 (§7): **two patch sites**. StartMatch check 5 (0xf7add0) and the forfeit end (0x10046dc), which ends a one-car race on its first frame. The five "opponents gone" checks on the pre-race screens need **no patch**: they fire only when the room is full (players = the link's size) or has 2+ phones, so a session link with its real size (2 or more) never meets them | Yes, 2 hooks + a cave |
| Session marker | StartMatch reply **field 6** (`omp+0x41c`, kept until the next StartMatch): bit 0 = contact, bit 1 = slipstream (CC v6.82, `omp-slipstream@v1`), **bit 2 = session room**. Needs the next `omp-contact` version to test bit 0 only (v2 tests the whole word) (§7.3) | Yes |
| R-Q4. Void a cut lap in a session run (TT-style) | **Yes, with a patch.** OMP's lap timing has no invalid-lap flag, but one hook where every penalty passes (0x1002e1c) can mark the lap and one hook at the best-lap compare (0x102dc70) keeps it out of the best, so msg 54 never sends it (§8) | Yes: 2 hooks + 1 changed store, ~152 bytes of cave |
| Decision 21. No R$ or fame in a session run | **Yes, one hook** in the OMP branch of the race-end payout (0xf2b5f0): with bit 2 it sets R$ and fame to 0 and skips both reward calls; every bonus after is a percentage of those two (§9) | Yes: 1 hook, 11 words of cave |
| Link from the results screen | The link is dropped while `game+0x1c0` = 1 (in a race) in OMP mode; allowed on the front end except invite car select, OMP states 3–4 or an open popup (§7.5). Whether the OMP results screen is still "in a race": **in-game test** proposed | - |

## 1. What MP already has for sessions (v0.57)

From `tools/rr3_mp_server.py` (custom rooms v0.43, #1109; Race Now
pooling v0.44; repeating entries v0.47, #1218; club rounds v0.52, #1269).

- **An entry and its rooms.** From an entry's `open`, MP holds the
  entry's state: one pass key, a list of rooms, and the **link**
  (the first room's id, kept in `custom_links`). `custom_new_room` makes
  each room with a new random room id and the entry's key.
- **Join by link (`join_custom`, 39).** The link's room id finds the
  entry; the key must match; a private entry with `members` admits only
  them (and their linked phones). The entry must not have ended.
- **Seat (`seat_custom`).** The first room of the entry that is still
  `open` and has space; else a **new room of the same entry** ("overflow",
  same link). A started room is not `open`, so **a join after a run has
  started already opens the next room.** Club entries (`"overflow":
  false`) refuse instead.
- **Leave before the start (`leave`).** A custom room has no owner: the
  phone's seat is freed and the room stays open.
- **Start rules (`custom_tick`, `custom_start`).** Either at `start`
  (rooms with `min_players` or more phones with a car start, the others
  close with 47; then the entry ends and takes no more joins), or, without
  `start`, when a room is full and every car is picked, closing
  `--private-ttl` after `open`. **Neither fits a practice run**: a run
  should start a short time after its first phone, with one phone or
  more, and the entry should keep taking joins until its phase window
  closes.
- **Grid.** The roster slot is the grid place (grid = slot + 1, confirmed
  2026-10-22, [online-multiplayer.md](online-multiplayer.md) "Test of
  v0.9"); `room.players` order is the slot order. Ordering the race grid
  by qualy (#1524 decision 2) is an order of that list before `lock`.
- **Lap rows (`record_lap`, `lap_line`).** Every relayed 54 and the
  sender's own 14 go to `--laps-file` with member, slot, laps and
  `best_ms`, **but not for custom rooms**, except club rounds (v0.52),
  whose rows carry `"round"` for CC's classification. Session runs need
  the same, tagged with the session and phase.
- **Live file.** `--custom-rooms-live` lists every room of every entry
  (state open / started / closed, members, ready), which the site's
  session page can use for "racing / waiting".

## 2. How a phone gets to the next run

Two ways in, from the notes.

**a. The link again (39).** MP's side is §1. The phone's side: the
invite handler 0xf790ac drops the link silently during an OMP race, in
invite car select, in OMP states 3–4 and while a popup is open (gates
read in step 3, §7.5; first listed in [custom-rooms.md](custom-rooms.md)
§10.2). Known to work: from the main menu (link joins reached the lobby,
2026-11-29, custom-rooms §11). From the results screen: test (§7.5).

**b. Race Now on the results screen (36).** From
[online-multiplayer.md](online-multiplayer.md) "Rematch from the results
screen vs from the menu" (#280): the results screen's Race Now re-queues
with a public join, `REQUEST_ROOM_PLAYER_COUNT kind 3, event 5000`, using
the event at `omp+0x1ac` without refreshing it. Matchmaking again after a
race works since CC answers FinishedMatch 10532 (state 6, "Matchmaking
again after a race only works from the main menu"). MP v0.44 seats such a
36 in a custom entry only when the entry is public with `race_now` and in
the phone's league (`race_now_entry`). A session is private, so a member's
36 inside a session window would need a session rule in MP (MP has the
member id from 29 before the 36). Whether this path goes through car
select (a car change between runs) is not known.

**Not traced:** what Race Now on the results screen shows before it
joins (car select or straight to matchmaking).

## 3. One phone in a run

From [online-multiplayer.md](online-multiplayer.md) "Q9" and
[custom-rooms.md](custom-rooms.md) §11–12:

- **StartMatch check 5** (callback 0xf7acd4): players in the room other
  than this phone ≥ 1 (`mp+0x128 - (own slot ? 1 : 0) >= 1`), else
  state 7 and "match creation failed". Every OMP start passes here.
- **Room capacity 1** (car select 0x149bc48; the same check in 0xed17d8
  and 0xf23f80): with `mp+0x128 == omp+0x594` (the link's last field, the
  room size) and a capacity of 1, the phone leaves with "match creation
  failed". With the 30 s launch timer cleared (MP v0.50's 61 set 0) the
  car-select check returns early ([custom-rooms.md](custom-rooms.md) §12),
  and with the link's real size (2 or more) it never fires alone (§7.4).
- **The forfeit end** (§5): with no other slot, "every other slot is
  counted" holds on the first frame, so a lone car's race would end at
  once (read in step 3, §7.2).

## 4. A driver who leaves: the best lap is kept

From `relay`, `quit_release`, `finish_release`, `record_lap` (MP v0.57)
and [online-multiplayer.md](online-multiplayer.md) "OMP lap times".

- The phone sends **54** at each of its own lap lines: i16 laps, u32
  **best lap so far** (ms). MP records it (`record_lap`) when it relays
  it, so the best lap is stored at the lap line, not at the finish.
- Leaving sends **15** (left). MP relays it, then (v0.34) drops
  everything else from that phone in that room. Laps already recorded
  stay; a lap in progress is lost (no lap line).
- **So a qualy best lap survives leaving**: the session's qualy result
  is the best `best_ms` of the member's 54 rows over every qualy run.
  Needs lap rows for session runs (§1) and the #259 S1 check that `best`
  matches the game.
- A disconnect without 15 (signal lost): MP forgets the phone after
  `--idle` seconds; its earlier 54s are kept the same way.

## 5. The others' run when one leaves: the forfeit end

From [omp-grid-wait.md](omp-grid-wait.md) §3 (0x10045b8, read
2026-11-17) and MP v0.36 (#870).

- Every frame, 0x10045b8 walks the **other** slots. A slot counts when it
  is disconnected (`+0x7e`) or finished (`+0x7c`) short of the race's
  laps. A slot still racing, or with only "left" (`+0x7d`), stops the walk.
- **When every other slot counts, it ends the local race at once**
  (vfunc call at 0x10047bc): the "won by forfeit" end.
- **When another slot has a real finish time,** the others get the
  **30 s after the winner** timer.
- MP's `quit_release` (v0.36) sends every other phone a **no-time 14**
  for the leaver's slot, which sets `+0x7c`. So today, in a run of two,
  **when one leaves the other's run ends at once**; in a run of N, when
  the last other driver leaves. That is right for a race and wrong for
  practice and qualy.
- A 15 alone (no 14) never counts the slot, so the remaining phone would
  drive on; the race-end wait 0x12ea148 accepts `+0x7d`, so its finish
  screen still works. But a slot with `+0x7d` alone stops the walk for
  the rest of the race, which also stops any later forfeit end. That
  would be a server-side way to keep a practice run going (MP skips
  `quit_release` in session runs); per #1524 decision 9 the proper way is
  a lib change that skips the forfeit end and the 30 s timer in session
  rooms, so a run ends only when the driver finishes their laps or leaves.
- **Run length.** A run is laps, not minutes: OMP has no timed race. The
  race lap clamp is 20 (`SetRaceLapCount` 0x10b2d18, [lap-limit.md](lap-limit.md)),
  so a practice or qualy run is at most 20 laps today; when the driver
  finishes, the run is over for them and they re-join for the next.

## 6. Step 3 as planned (done, §7)

1. **The one-phone checks:** check 5 in 0xf7acd4; the capacity-1 checks
   in 0x149bc48, 0xed17d8, 0xf23f80 (and whether MP's 61 timing already
   skips the car-select one); the forfeit walk 0x10045b8 with zero other
   slots.
2. **How the lib can tell a session room:** candidates from the notes:
   the link's 6th field (`omp+0x594`, room capacity), the invite flags
   `+0x4d1` / `+0x4d0`, or a StartMatch reply field the lib does not use
   today (fields 6–8 of 10626 are "not traced"). A StartMatch field set by
   CC only for session rooms would keep public matchmaking unchanged.
3. **The forfeit end and the 30 s timer** (0x10045b8): one branch to skip
   both when the room is a session room.
4. **The results screen:** gates 2, 4, 5 of 0xf790ac there (link again),
   and what Race Now does there (car select or not).
5. Every planned address through `tools/rr3_patch_sites.py find`, caves
   through `caves`.

## 7. Step 3: static read (2026-12-07)

### 7.1 StartMatch check 5 (callback 0xf7acd4)

The reply record R (x21) is copied to `omp+0x3f0` first (0xf7ad80, copy
0xf7af54), then the checks run:

```
f7adb4  mov  x0, x20            ; mp
f7adb8  bl   0x12e64f0          ; own slot (NULL if none)
f7adbc  ldr  w8, [x20, #0x128]  ; players
f7adc0  cmp  x0, #0
f7adc4  cset w9, ne
f7adc8  sub  w8, w8, w9         ; players other than this phone
f7adcc  cmp  w8, #1
f7add0  b.lt 0xf7ae10           ; fail: state 7, "match creation failed"
```

- **Hook 0xf7add0:** `b cave_check5`. Cave: `b.ge 0xf7add4` (the flags
  of 0xf7adcc are still set); else `ldr w9, [x19, #0x41c]` (x19 = omp,
  field 6 already copied) and `tbnz w9, #2, 0xf7add4`; else
  `b 0xf7ae10`. w9 is dead there (0xf7add4 reloads x0).
- Field 7 (`R+0x30` → `omp+0x420`) and field 8 (`R+0x48` →
  `omp+0x438`) are **overwritten** after the checks (0xf7af00: the track
  into `+0x420`; 0xf7af18: the laps into `+0x438`), so they can't carry
  a marker to race time. Field 6 is the only reply field that lasts.

### 7.2 The forfeit end and the 30 s finish timer (0x10045b8)

Called every race frame with w1 = dt. Read in full:

- **Idle timer** (w22): `15000 - [this+0x368]`, `+0x368` += dt; reset
  while the car's `+0xecc` ≥ 0x21 and `+0xe50` < 2 (the idle
  disqualification, [online-multiplayer.md](online-multiplayer.md)).
- **The walk** (0x100467c..0x10046c0): over the other slots
  (`players - own slot`, slot i from 0x12e76e0): `+0x7c` (finished) →
  w23 = max(w23, `+0xb4`), counted (w25) if its laps `+0x1b8` < the race's
  laps `[this+0x198]`; `+0x7e` (disconnected) → counted; anything else →
  w23 = 0, stop.
- **0x10046dc `cmp w25, w8` / 0x10046e0 `b.ne 0x10046f4`:** every other
  slot counted → `vfunc +0x250(0)` (0x10047bc): **the forfeit end.**
  **With no other slot, 0 = 0: a one-car race ends on its first frame**
  (read, not inferred).
- 0x10046f4: w23 ≥ 1 (a finisher's time) → finish timer
  `w23 - now + 30000`; ≤ 0 → `vfunc +0x250(1)`; w22 ≤ 0 (idle) → the same.
  Under 5 s each shows its countdown text.
- **Hook 0x10046dc (8 bytes):** `b cave_forfeit`. Cave: game mode
  (`[game+0x10c78]` = 0x18) and `[omp+0x41c]` bit 2 → `b 0x100472c`
  (w23 = 0x0fffffff: no forfeit end, no finish timer, the idle timer
  kept: Tom, 2026-12-09); else `cmp w25, w8; b.ne 0x10046f4; b 0x10046e4`. x9 and x10 are
  dead there (0x1004718 sets w9 before use).
- **Result in a session room:** a run ends for a driver only when they
  finish their laps, leave, or sit idle 15 s. MP's quit release and
  finish release (no-time 14s) still end the others' **race-end wait**
  (0x12ea148, which accepts `+0x7c`), so a finisher goes to results while
  the others drive on.

### 7.3 The session marker: StartMatch field 6, bit 2

- `omp+0x41c` (field 6) has no reader in the develified lib
  ([online-multiplayer.md](online-multiplayer.md) "Server switch for
  contact"); it stays until the next StartMatch reply. Our patches read
  it: bit 0 contact (`omp-contact@v2`, any bit), **bit 1 slipstream**
  (`omp-slipstream@v1`, CC v6.82, #1254: sent only with bit 0). So the
  session marker is **bit 2**.
- `omp-contact@v2` reads it with `cbz` on the whole word
  (`tools/asm/rr3_omp_contact.s`, `cave_mode` and `cave_force`), so on a
  v2 build any set bit means contact on. Two ways:
  - **a.** `omp-contact@v3`: `tbz w8, #0` instead of `cbz w8` at both
    reads; CC sends bit 2 only to builds with the session patch (which
    then requires contact v3). Old builds keep `field 6 = 0, 1 or 3`.
  - **b.** Bit 2 also means contact on for v2 builds: wrong for
    contact-off practice. Not proposed.
- CC sets bit 2 in a session **run's** StartMatch only (Practice and
  Qualy), never in the Race: the race keeps the forfeit end and the 30 s
  timer, as any OMP race.

### 7.4 Pre-race "opponents gone" checks: no patch needed

| Site | Leaves when | Alone in a session room |
|---|---|---|
| 0x149bd84 (car select, invite state 4), 0xed193c, 0xf240e8 | every other player disconnected (0x12e7644, true with nobody) **and** players `mp+0x128` = the link's size `omp+0x594` (0xf7d2bc) | 1 ≠ size (2+): never |
| 0x1501ff8, 0x15021b0 (popup screens) | every other player disconnected **and** players ≥ 2 | 1 < 2: never |

0x149bc8c also returns early while the launch timer `mp+0x83e0` is clear
(MP v0.50's 61 set 0). Edge case: a run whose size is reached and whose
other drivers all drop while one is still in car select sends that one
back with "all opponents have disconnected". MP can lower a run's
`size` (it already does for roster bytes, v0.56), or this stays.

### 7.5 The link on the results screen (0xf790ac gates, read)

```
f793b4  game+0x1c0 == 1 and game+0x10c78 == 0x18  -> dropped
        game+0x1c0 == 1, other mode, +0x1b18 == 2 -> stored for later
f79414  CarSelectScreen current, +0x2d0 == 4      -> dropped
f7944c  game+0x1c0 == 3 and omp state 3..4        -> dropped
f7946c  a popup showing                           -> dropped
```

`game+0x1c0` is the game state, set by 0x13b6000: leaving 1 tears down
the race (0x10af1d4), leaving 3 the front end (`game+0x17f8`, 0x14a236c).
So **during an OMP race the link is dropped**; on the front end it works
in OMP states 0, 1, 2, 5, 6 and 7 (after a race the phone is in 6, or 7
if FinishedMatch failed). Whether the OMP results screen with WAITING FOR
OPPONENTS / SYNCING RESULTS (0xf36894) is still state 1 was not settled
(its vtable is reached through relocations). **Test proposed (#259):**
after an OMP race, on the results screen, send the session link (adb
`am start … rr3://MultiplayerInvite/…`); then again from the OMP card.

The OMP card's Race Now button is built at 0xa9ad5c (front end,
`GAMETEXT_RACE_NOW`); Race Now itself sends a public 36 (§2b).

### 7.6 Sites and caves

- `tools/rr3_patch_sites.py find`: 0xf7add0..0xf7add4 **free**,
  0x10046dc..0x10046e4 **free**.
- Caves with room (`caves`, 2026-12-07): 0x987ec0..0x988000 (320 bytes),
  0x1151bf4..0x1151cc4 (208), 0xfeea50..0xfeeb0c (188). The two caves
  need about 30 instructions (120 bytes).
- **Patch (proposed, for a patch session):** a new part, e.g.
  `rr3_omp.py` part `session` or a new `rr3_omp_session.py`, with the two
  hooks and one cave; plus `omp-contact@v3` (bit 0). Needs a build when
  Tom asks.
- **Done (2026-12-09):** `tools/rr3_omp_session.py` v1 with §8's sites and
  §9's payout hook, and `omp-contact@v3`. The forfeit hook writes only
  0x10046dc (4 bytes); its cave ends with the develified `cmp` / `b.ne`.
  All five caves in 0x987ec0..0x988000 (320 bytes, the whole free part).
  Untested in game; [docs/omp-session.md](../docs/omp-session.md).

## 8. R-Q4: lap invalidation in Qualy runs (static read, 2026-12-09)

Question (#1524 R-Q4, Tom, 2026-12-09): can the game itself void a cut
lap in a session run, as Time Trial does, instead of only OMP's 5 s
reduced-speed penalty? Static read of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`). **Nothing tested in
game, nothing patched.**

**Answer: yes, with a patch.** OMP's lap timing has **no invalid-lap
flag** and no "don't store this lap" path (TT's flag `TT+0x5fc` lives in
`TimeTrialMode`, not in the timing class). But the place where a lap
becomes the best is one compare, and every OMP penalty passes one point
with its reason in registers. Two 4-byte hooks, one changed instruction
and about 150 bytes of cave make a penalised lap never become the "best
so far", so **msg 54 never sends it**.

### 8.1 The lap store has no validity check (0x102dc10)

`RuleSet_StandardRaceTiming` (vtable 0x1ea76e0, 0xb8 bytes per car;
[race-stats.md](race-stats.md) §2). Lap end 0x102dc10, called from the
lap line handler at 0x1016cfc (laps ≥ 10 s only):

```
102dc30  ldrb w8, [x0, #0x69]    ; first lap started (see below)
102dc44  cbz  w8, 0x102dd40      ; no: only restart the lap clock
102dc58  str  w25, [x19, #0x60]  ; last lap = this lap
102dc70  ldr  w8, [x19, #0x64]   ; best
102dc74  cmp  w25, w8
102dc78  b.lt 0x102dc9c          ; faster -> best = lap
102dc7c  cmn  w8, #1
102dc80  b.eq 0x102dc9c          ; no best yet -> best = lap
102dc84  ...                     ; push the lap to the vector +0xa0
102dc9c  str  w25, [x19, #0x64]  ; best = lap, then push
102dd40  stp  w24, wzr, [x19, #0x58]  ; new lap clock, lap penalty 0
```

- `+0x69` is **not** a validity flag: the constructors write it 0
  (`strh` at 0x102e348 / 0x102e434), reset 0x102de60 writes 0, and the
  first-lap start 0x102dbb0 / 0x102da60 write 1. With `+0x69` = 0 every
  lap end only restarts the clock (the out-lap). Clearing it mid-race
  would void **every later lap** of the run (nothing sets it back), so it
  can't be used as a per-lap flag.
- Vtable slots (from the relocations): `+0x18` = 0x102e4f0
  `ldr w0, [x0, #0x64]` (**best**), `+0x20` = 0x102e4f8 (`+0x60`, last).
- No other check: the lap time goes to `+0x60`, the vector and, if
  faster, `+0x64`, whatever happened during the lap.

### 8.2 What msg 54 sends (0x1017078 / 0x1017294)

In the same lap line handler, **after** 0x102dc10: for the local car in
OMP (`w21` and `w26`, event type 0x18), own slot `+0x1b8` = laps,
`+0xb8` = vfunc `+0x18` (= `+0x64`), then 0xbabdd4(laps, the same best).
14 at the finish (0x1003814) reads the same vfunc of car 0's timer
(0x101691c(mode+0x178, 0)). So **whatever is in `+0x64` is what MP and
the other phones get**. A lap that doesn't reach `+0x64` is never sent
as a best, in 54 or 14.

### 8.3 Where every OMP penalty passes (0x1002e1c)

Penalty update 0x1002710 (penalty object x20 = `[mode+0x360]`, 0x50
bytes; [omp-penalties.md](omp-penalties.md)). In mode 2
(`corner_cutting_penalty` 2, our `onlinemp.dat`), every reason reaches
0x1002e1c, from 0x1002814 (off-track or collision) or 0x1002e0c (corner
cut, `w8` = 1):

```
1002e1c  ldrb w9, [x20, #0x1]    ; collision (non-car hit over the threshold)
1002e20  cbz  w8, 0x1002e4c      ; w8 = corner cut
         ; cut (+collision) -> +0x3c/+0x40; collision only -> +0x40;
         ; neither -> off-track +0x44
1002e80  cmp  w24, #1 / b.lt     ; time < 1: no penalty
1002e88  ldr  w8, [x20, #0x30] / cmp / b.le  ; not longer than the running one: none
```

A hook at 0x1002e1c sees the reason **before** the two "no penalty"
exits, so it also catches a cut during a running penalty (no new
penalty today) and works with any penalty times. At 0x1002e1c `w9` is
about to be loaded and x10, x11 are dead on every path (0x1002e2c sets
them; the other paths don't read them).

Which reasons, for Tom:
- **Corner cut** (`w8` = 1): yes, the point of R-Q4.
- **Off-track** (neither flag): only reaches here when
  `OMP_OffTrackPenaltyTime` ≥ 1 (default 0, 0x1002c20), so today never.
  Proposed: counts, like a cut.
- **Wall damage** (collision byte only): today it gives the same 5 s,
  unless CC sends `OMP_DamagePenaltyThreshold` 1000000000 (CC v6.40
  `--server-vars`), which stops the flag before it gets here. TT voids
  on damage (`TT+0x5fc` = 2), but a wall hit already costs time and
  doesn't shorten the track. **Proposed: doesn't void** (one `cbnz` in
  the cave; dropping it makes damage void too).

### 8.4 Where to keep the mark: penalty object `+0x2`

- The penalty object is new for every race (0x1001490: `new(0x50)` +
  ctor 0x100417c). The ctor writes `+0x0..+0x1` (`strh wzr, [x0]` at
  0x10041bc), `+0x4..+0x13`, `+0x18..+0x4b`. **`+0x2..+0x3` are never
  written**, and no read of them was found in the OMP mode code
  (0x1000000..0x1004800; inferred, not a whole-lib search). Uninitialised, so
  the ctor's `strh wzr, [x0]` becomes **`str wzr, [x0]`** (clears
  `+0x0..+0x3`; same length, no cave).
- The timing object has spare bytes too (`+0x6a..+0x6b`), but its ctor
  doesn't clear them, and 0x102dc10 runs for every mode (Career, TT,
  NASCAR...), so a mark there would need a clear in two ctors and a
  reset. The penalty object is OMP-only.
- The restart rebuild (0x1001b80) builds into a stack copy; OMP has no
  restart, so whether it copies `+0x2` doesn't matter.

### 8.5 The two hooks (design, for a patch session)

Mark values: 0 clean, **1 = this lap had a penalty**, **2 = carry** (the
lap after a penalised lap, S7's "next lap voided too").

**Hook A, mark (0x1002e1c, `ldrb w9, [x20, #0x1]` → `b cave_mark`):**

```
cave_mark:
  adrp x10, GOT_page(0x1f6dac0) ; ldr x10, [x10, #0xac0] ; ldr x10, [x10]  ; omp
  ldr  w11, [x10, #0x41c]       ; StartMatch field 6
  tbz  w11, #2, 1f              ; not a session run: as today
  ldrb w9, [x20, #0x1]          ; collision
  cbnz w8, 2f                   ; corner cut -> mark
  cbnz w9, 1f                   ; collision only -> no mark (drop to count damage)
2: mov  w11, #1
  strb w11, [x20, #0x2]         ; this lap is void
1: ldrb w9, [x20, #0x1]         ; the replaced instruction
  b    0x1002e20
```

12 instructions (48 bytes). Only the local car has a penalty object
(the collision trigger 0x100344c takes car index 0 only).

**Hook B, void (0x102dc70, `ldr w8, [x19, #0x64]` → `b cave_void`):**

```
cave_void:
  adrp x8, GOT_page(0x1f6d5d8) ; ldr x8, [x8, #0x5d8] ; ldr x8, [x8]     ; game
  mov  w9, #0xc78 ; movk w9, #1, lsl #16 ; ldr w9, [x8, x9]
  cmp  w9, #0x18 ; b.ne keep                       ; OMP only
  mov  w9, #0xd88 ; movk w9, #1, lsl #16 ; ldr x8, [x8, x9]   ; mode
  cbz  x8, keep
  ldr  x9, [x8, #0x360] ; cbz x9, keep             ; penalty object
  ldrb w10, [x9, #0x2] ; cbz w10, keep             ; lap clean
  ldr  x11, [x8, #0x200] ; cmp x11, x19 ; b.ne keep ; car 0's timer only
  cmp  w10, #1 ; cset w10, eq ; lsl w10, w10, #1   ; 1 -> 2 (carry), 2 -> 0
  strb w10, [x9, #0x2]
  b    0x102dc84                                   ; skip best, keep the lap
keep:
  ldr  w8, [x19, #0x64]                            ; the replaced instruction
  b    0x102dc74
```

26 instructions (104 bytes). `mode+0x200` = rules (`mode+0x178`,
embedded: 0x1003768) `+0x88` = the timer array; car 0 is the local car
(0x10037e8, the 14 sender). x8–x11 are free at 0x102dc70 (x8 is the
replaced load; x9–x11 are written before use on every later path).
Hook B needs no session-bit check: only hook A writes the mark, and only
in a session run.

**What the player gets:** the voided lap still counts as a lap
(`+0x40` lap count, the race goes on), is the "last lap" on the HUD
(`+0x60`) and in the lap vector, but **never the best**: the HUD's best,
54 and 14 keep the previous best. The HUD shows the penalty message as
today; no "INVALID LAP" text (it could call 0xf56948 like TT; not
proposed).

**Carry (next lap void too):** S7 asks for it because the cut detection
may finish after the line (the zone exit, 0x1002bc8..0x1002c8c; R-Q2)
and a cut at the last corner carries speed. With the carry, a mark
landing just after the line voids the new lap, and the lap after a
penalised lap is void anyway. Without it: `strb wzr` instead of the
`cmp/cset/lsl` (3 instructions fewer). **Proposed: carry on**, as S7 and
TT's `best@v6` sketch ([tt-lap-carry-over.md](tt-lap-carry-over.md) §4).

### 8.6 Sites, caves, cost

- `tools/rr3_patch_sites.py find`: 0x1002e1c..0x1002e20 **free**,
  0x102dc70..0x102dc74 **free**, 0x10041bc..0x10041c0 **free**.
- Caves (`caves`, 2026-12-09): 0x9876c4..0x988000 (324 bytes free),
  0x11517a4..0x1152138 (208), 0xfedf4c..0xfeeb98 (188). R-Q4 needs
  ~152 bytes, §7's session hooks ~120: both fit (e.g. §7 in one cave,
  R-Q4 in another).
- **Cost:** 3 sites (two 4-byte branches, one changed store), ~152
  bytes of cave, no data change. *(Patched 2026-12-09 in `omp-session@v1`:
  hook B also checks OMP and bit 2, 32 words; §7.6.)* Same part as §7 (session bit 2, so it
  needs `omp-contact@v3`, §7.3). Untested.
- **Limits:**
  - Mode 2 only: with `corner_cutting_penalty` 0 or 1 nothing reaches
    0x1002e1c (and with 0 the cut detection is off, 0xf7f990). A session
    that wants voiding **without** the slowdown needs another switch
    (e.g. penalty times 0: the mark is set before the "time < 1" exit).
  - Practice runs also carry bit 2, so laps are voided there too.
    Qualy-only would need another bit (bit 3); not proposed (S7 shows
    Practice the same way).
  - A cut the game doesn't detect is never voided (same as today's
    penalty; server floors, Safeguard 2, stay).

### 8.7 What changes in S7

- **Safeguard 1 moves into the lib** for session builds: a penalised
  lap and the lap after it never become the phone's best, so 54 and 14
  never carry them. **"Later laps of that run can't count" goes away**:
  the phone's best stays the best clean lap.
- The server's voiding (a 57 between two lap lines) **stays as a
  backup** and for the page's "why" (the phone sends no reason; only 57
  tells the server a penalty happened, R-Q1). With the lib voiding, a
  new-best 54 should not follow a 57 lap; if one does, it's flagged.
- Unpatched builds never get bit 2 (§7.3), so every session phone has
  the hooks.

## 9. The OMP payout in session runs (static read, 2026-12-09)

Decision 21 (#1524): no R$ and no fame in Practice and Qualy runs. Static
read of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`,
`llvm-objdump`), the race-end payout around the only caller of the R$
function 0xf7f71c and the fame function 0xf7f840
([online-multiplayer.md](online-multiplayer.md) "OMP rewards").
**Answer: one clean hook, 0xf2b5f0.** Patched in `omp-session@v1`;
untested in game.

### 9.1 The payout (0xf2b508)

Arguments: x0 = x19 (an object with the game at `+0x8`; `+0x10` NULL
takes the branch below), w2 = w20 = the position (negative for a DNF),
s0 = s8 = a multiplier from the caller. What `+0x10` and `+0x18` hold was
not traced.

```
f2b544  ldr  x8, [x0, #0x10]
f2b54c  cbz  x8, 0xf2b5d4         ; NULL: the branch below
f2b5d4  ldr  x8, [x19, #0x8]      ; game
f2b5d8  ... ldr w8, [x8, #0x10c78]; game mode
f2b5e4  cmp  w8, #0x18
f2b5e8  b.ne 0xf2b7d4             ; not OMP: no reward here
f2b5ec  tbnz w20, #31, 0xf2bbd4   ; position < 0: nothing paid
f2b5f0  adrp x22, 0x1f6d000       ; <- hook (GOT page)
f2b5f4  ldr  x22, [x22, #0xac0]   ; GOT -> omp
f2b600  bl   0xf7f71c             ; R$(omp, position)
f2b61c  bl   0xf7f840             ; fame(omp, position)
f2b620..f2b674                    ; × s8, round to tens, clamp at 0:
                                  ; w23 = R$, w25 = fame
f2b660  ldr  w10, [x19, #0x3c]
f2b678  cbnz w10, 0xf2b688
f2b67c  ldrb w8, [x19, #0x48] / tst #0x1c / b.eq 0xf2bfd8
```

From 0xf2b678 on, every amount comes from w23 and w25:

- **0xf2bfd8** (no `+0x3c`, no `+0x48` bits): w24 = 0xcaf210(w23),
  w22 = 0xcaf2b0(w25): each returns `x + x × pct / 100` (a boost
  percentage) or `x`, so 0 stays 0. Then back to 0xf2b6a8.
- **0xf2b688**: w24 = w23, w22 = w25.
- **0xf2b6c4** `bl 0xf2aef0(x19, position, w21, w24, w22, w23, w25)`:
  records the amounts (0x1093028 / 0x1093xxx calls on the player).
- **0xf2b6d4** `bl 0x1093260(w23)`: presumably the R$ credit (not traced).
- **0xf2b704..0xf2b734** and **0xf2b76c..0xf2b79c**: two bonuses,
  `0xcb2c60() × w24 / 100` and `× w22 / 100`, credited by 0x1093598 and
  0x109369c: 0 when w24 and w22 are 0.

So **R$ and fame are 0 everywhere after 0xf2b678 when w23 = w25 = 0.** The
DNF branch (0xf2b7b4) already calls 0xf2aef0 with zeros the same way.

### 9.2 The hook (0xf2b5f0, `adrp x22` → `b cave_pay`)

```
cave_pay:
  adrp x22, GOT_page              ; the replaced instruction
  ldr  x8, [x22, #0xac0] ; ldr x8, [x8]      ; omp
  cbz  x8, 1f
  ldr  w8, [x8, #0x41c] ; tbz w8, #2, 1f     ; session run (field 6 bit 2)
  mov  w23, wzr                   ; R$ 0
  mov  w25, wzr                   ; fame 0
  ldr  w10, [x19, #0x3c]          ; as 0xf2b660
  b    0xf2b678
1: b   0xf2b5f4                   ; develified
```

- 11 words. Game mode 0x18 is already checked by the game at 0xf2b5e4,
  so the hook only sees OMP races.
- Registers: x8 is reloaded at 0xf2b604 before use; on the skip path x22
  is next written at 0xf2b6a0 / 0xf2c008, w24 at 0xf2b69c / 0xf2bff0, and
  x9, x11, s0 are not read before they are written.
- **Race** (no bit 2) pays as today; **Practice and Qualy** pay nothing.
  The results screen shows 0 R$ and 0 fame (the same w23/w25 values; not
  checked on screen).

### 9.3 Not read

- Payouts outside this function (tournament Gold is never paid, see
  [online-multiplayer.md](online-multiplayer.md); career and other modes
  don't reach the OMP branch).
- What 0xf2aef0's recording calls show on the results screen.

## Server work this implies (for the #1524 spec, not decided)

- MP: a session entry type with phase windows; a run starts
  `fill` seconds after its first phone, with one phone or more; joins
  are taken until the window closes; lap rows for session runs tagged
  with session and phase; the race room's players ordered by qualy, then
  by rating; a member's 36 inside a session window seated in the session
  (if path b is used).
- CC: StartMatch for a session run (track, laps, field 6 = contact bit 0
  + **session bit 2**, unrated), only to builds with the session patch;
  qualy and practice standings from the lap rows; the session page API.
- The session link's last field is the session size (2 or more), never 1
  (§7.4).

## Not traced

- Whether the OMP results screen is game state 1 (in a race) or 3 (front
  end): decides whether the link works there (§7.5; test proposed).
- What Race Now on the results screen shows before it joins.
- Other per-frame checks in a one-car OMP race after the start (only
  0x10045b8 was read; the 30 s connect and launch timers are handled by
  MP v0.50).
- Whether a run of 20 laps is enough for a practice phase, or a lap-limit
  patch (#116) is wanted too.
