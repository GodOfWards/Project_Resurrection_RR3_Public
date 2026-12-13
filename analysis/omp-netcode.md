# OMP netcode: how remote cars are moved, and why they stutter (research, 2026-12-10)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static reading of the develified lib (RR3 14.0.1, arm64). Nothing here was
tested in game. (T) = traced in code; (I) = inferred.

Issue: #1638. Trigger: player reports (2026-12-10) of opponents stuttering and teleporting
in OMP, worst in F1 rooms (3 players, Interlagos, "F1 2024" custom room,
contact on), with contact that seems to come from it.

Related: [online-multiplayer.md](online-multiplayer.md) (transport, msg
names), [omp-replays.md](omp-replays.md) §1.3 (msg 12 layout),
[omp-contact.md](omp-contact.md) (#471, collision modes),
[car-positions.md](car-positions.md).

## Short answer

- Each phone sends its own car every **200 ms** (measured 208/224 ms).
  Our server relays it at once, unreliable, never resent. (T)
- The receiver does **dead reckoning**: every frame it projects the newest
  sample forward by its age (synced clock now − sender's clock) with the
  sample's velocity and turn rate, up to 2 s. No acceleration, brake or
  throttle in the projection. (T)
- The car on screen then **chases** that projected point, closing a
  fraction `k·dt/500` of the gap per frame (`k` 1–2). At speed this leaves
  it trailing the projection by about **v × 0.25 s**: about 20 m for an F1
  car at 290 km/h, 12 m at 180 km/h (I, from the formula; not measured).
  Only a gap over **120 m** snaps (`SetPosition`). (T)
- At each new sample the projected point jumps by the prediction error.
  That error is large in braking zones and corner entries (no
  acceleration in the model), and doubles with each lost packet. The
  chaser then surges or slows to catch up. That is the stutter (I).
- Collisions use the shown position. With contact on, each phone hits the
  opponent where *it* shows it: trailing and mispredicted, differently on
  each phone. So contact happens where the cars are not (I).
- The two `onlinemp.dat` netcode settings do nothing useful today:
  `enable_server_latency_fix` is never read; `enable_new_interpolation_logic`
  only acts together with a debug tweak that is off by default. (T)
- `LOBBY_SET_MIN_TELEPORT_DISTANCE` (msg 33) only sets the 120 m snap
  limit. Not a fix. (T)

## 1. Send side

- Writer 0xbab564 adds the frame time to `+0x30` and sends msg 12 when it
  passes 0x12e9ae4, then **resets the counter to 0** (0xbab5f4). So the
  interval is "first frame past 200 ms": 208 or 224 ms at 60/30 fps, as
  measured (omp-replays.md §1.3). (T)
- 0x12e9ae4: `ldr w8, [x0, #0x118]; cmp w8, #1; mov w8, #0xc8; csinc w0,
  w8, wzr, hi`, so **200 ms** when `mp+0x118` > 1, else **1 ms** (every
  frame). The 200 is the single instruction **0x12e9aec** `mov w8, #0xc8`.
  `mp+0x118` is set by 0x12e5f70 / 0x12e8a64 (not traced; OMP measures
  200 ms, so it is > 1 in OMP). (T)
- A debug tweak at the same spot (`tweaks+0x16c0`, from 0xbab5d0) replaces
  the interval with a random one (`TWEAKABLE_MULTIPLAYER_ERRATIC_UPDATES`,
  inferred from the name order below). Off by default. (I)
- Size: 32 bytes of payload. At 200 ms, a 20-car room is 20 × 19 × 5 ≈
  1,900 relayed packets/s on MP and about 5 KB/s down per phone. Bandwidth
  is not the problem (300 vs 30 Mbps makes no difference); latency, jitter
  and loss are.

## 2. Receive side: the queue and the arrival statistics

`GAME_POS_UPDATE` reader **0xbab894** (T):
- Finds the sender's slot by address (0x12e8428), then its car index
  (0x12e7e4c). Car = `[game+0x5508] + index × 0xaa0`.
- Appends a 0x60-byte sample to the car's vector `car+0x38/+0x40/+0x48`
  (layout in omp-contact.md "The sample queue"). Sample `+0x58` = the
  sender's synced clock (msg 12 offset 23).
- **Arrival statistics per slot:** `slot+0x8` = arrival time of the last
  position; `slot+0x20..+0x5c` = a ring of the last 16 **inter-arrival
  gaps**; `slot+0x64` = their mean. An arrival less than 17 ms after the
  previous one is not counted (log "ParsePosUpdate: Ignored small time
  diff", string 0x450e9f), so bunched packets don't shrink the mean.
  - Correction: omp-contact.md calls `+0x64` "latency". It is the **mean
    gap between arrivals**, not a round trip.

## 3. Playback, every frame

### 3.1 Which path runs

Per-car update 0xc28f90, at 0xc291d4 (T):
```
if (car+0x690)                                  // MP car
    if (!tweak[NEW_INTERPOLATION_LOGIC] || !omp+0x3e0)
        0xc29818(car, dt_ms)                    // consumer below
```
- `omp+0x3e0` = `enable_new_interpolation_logic` from `onlinemp.dat`
  (stored by the settings parser at 0xf73800; our file has 1).
- The tweak `TWEAKABLE_MULTIPLAYER_NEW_INTERPOLATION_LOGIC` (value
  `tweaks+0x18a0`, pointer `+0x18a8`) defaults to **0** (0x14577d4
  `strb wzr`). So the consumer runs. (T)
- With both on, the consumer is **skipped** and no other reader of the
  queue is known (omp-contact.md searched). Opponents would probably not
  move. **Don't turn that tweak on.** No other reader of `omp+0x3e0` was
  found (the other `+0x3e0` byte reads checked are other classes or
  destructors; not all 30 were read). (T)

### 3.2 The consumer 0xc29818 (T)

1. Each new sample: age `+0x34` = clamp(`car+0xc0` − sender clock,
   ±30,000 ms). `car+0xc0` is read as the local synced clock (I). Samples
   already seen: age += dt.
2. Sort the queue (0xc2fab4), then drop the front while the second sample
   has age ≥ 0. The front is the **newest sample that is not in the
   future**.
3. If the car is driven (`+0x459`, `+0x45a`, and `+0x45b` or the global
   `[GOT 0x1f6f930]`): **0xc2db7c** projects it; the sample is copied to
   `car+0x50..+0xaf`; tail call **0xc2de10** moves the car.

The front sample stays in the queue, so this runs **every frame**, with an
age that grows until the next sample arrives.

### 3.3 Dead reckoning: 0xc2db7c (T)

- Loads the sample into the second physics state `[car+0x290]`:
  velocity (`+0x0c` → `+0x100`), heading (`+0x04` → `+0x180`), turn value
  (`+0x24` → `+0x134`; msg 12 field 16, "0 on straights, ±2800 in
  corners").
- If age ≥ 1 ms: integrates over `min(age, 2000)` ms in steps of at most
  the frame's dt. Each step calls 0x1582d7c on `[car+0x290]`, advances the
  heading by the turn value, looks up sin/cos (table `[[GOT 0x1f6d5d8]]+
  0x1b08`), and adds velocity × step to the position
  (`ssra ..., #0xa`: ms/1024).
- Writes the projected position to sample `+0x28` and heading to `+0x30`.
- So the model is **constant speed and constant turn rate**. Brake and
  throttle bits (sample `+0x38/+0x39`) are not used.

### 3.4 Moving the shown car: 0xc2de10 (T)

`e` = distance from the shown position (`car+0xc8/+0xcc`) to the
projected one (`car+0x78/+0x7c`), in 1/256 m.

- **Snap** if `e²/16 > [mp+0x130]`: `SetPosition` 0xc2d888 at 0xc2def4.
  `mp+0x130` is set to **0x3840000** (58,982,400) by the MP reset 0x12e5b74
  (0x12e5e14), so the snap distance is **120 m**. Msg 33
  `LOBBY_SET_MIN_TELEPORT_DISTANCE` (dispatcher case 0xbb001c) overwrites it
  with a u32 from the server. Our server never sends it.
- **Otherwise chase**, per axis and for the heading:
  `shown += α × (target − shown)`, never overshooting, with
  - `α = clamp(k × dt_ms / D, 0, 1)`;
  - `k` (stored at `car+0x8c` at 0xc2df90) = lerp(`SMOOTHING_FACTOR`/10,
    `SMOOTHING_FACTOR_MAX`/10, clamp(`e²/16` / 100,000)) when
    `car+0x6a8` > 0, else `SMOOTHING_FACTOR_MAX`/10. Defaults 10 and 20,
    so `k` goes from **1.0** (gap 0) to **2.0** (gap ≥ 4.9 m);
  - `D` = `PACKET_LERP_FACTOR_SERVER` (default **500.0**, range 1–10,000)
    when `game+0x54d0` (the LAN comm, `P2PLanComm`) is null, as in OMP;
    `PACKET_LERP_FACTOR_LAN` (default **10.0**) in a LAN race.
  - Then the remote car's velocity `[car+0x288]+0x100/+0x104` is set to
    this frame's step ÷ dt.
- In OMP, α at 60 fps is about 0.03–0.07 per frame (time constant
  0.25–0.5 s). In a LAN race it is 1 (instant), and LAN sends every frame.
- **Steady-state trail (I, from the formula):** at constant speed `v` the
  shown car settles where its catch-up speed equals `v`:
  `e = v × D / k`, i.e. **v × 0.25 s** once `e` ≥ 4.9 m. That is about 20 m at
  80 m/s, 12.5 m at 50 m/s, and about 4 m at 10 m/s. Nothing else moves a
  remote car (omp-contact.md: no other `+0xc8` writer in the car update),
  and `TARGET_TIME_MULTIPLIER` (`tweaks+0x1828`), the one tweak whose name
  suggests a lead, has no reader found (only its three init sites).

Tweak blocks (registration 0x142d7fc.., defaults 0x1457650..; one block
per 0x78 bytes, matched by name order). Values are floats unless noted:

| Tweak | Value at `tweaks+` | Default | Range | Used at |
|---|---|---|---|---|
| `SMOOTHING_FACTOR` | 0x1738 | 10.0 | 0–40 | 0xc2df34 (`k` low) |
| `SMOOTHING_FACTOR_MAX` | 0x17b0 | 20.0 | 20–60 | 0xc2df3c (`k` high) |
| `TARGET_TIME_MULTIPLIER` | 0x1828 | not read | | none found |
| `NEW_INTERPOLATION_LOGIC` | 0x18a0 (bool) | 0 | | 0xc291e4 |
| `PACKET_LERP_FACTOR_LAN` | 0x1a80 | 10.0 | 1–10,000 | 0xc2dfb4 (LAN) |
| `PACKET_LERP_FACTOR_SERVER` | 0x1af8 | 500.0 | 1–10,000 | 0xc2dfb4 (OMP) |

Default constants: 500.0 = 0x1457a08 `mov w9, #0x43fa0000`; 10.0 (LAN) =
0x1457990; the smoothing factors at 0x1457668 / 0x14576e0.

## 4. Clock sync (T)

ClockSyncAck handler 0x146a344 (Cristian's method):
`half_rtt = (now − sent) / 2`; it keeps the sample with the **smallest**
half round trip: `offset = now − server_time − half_rtt` (`+0x190`,
best half-RTT `+0x198`), over up to 9 rounds. Synced clock = 0x146a53c
(`gettimeofday` ms − offset). It runs after each roster message
(online-multiplayer.md), not during the race.
- Error per phone ≈ the asymmetry of its path to our server (a few ms to
  tens of ms on mobile). That error goes straight into the age, so a
  phone's opponents are projected too far or too short by `v × error`
  (e.g. 30 ms at 80 m/s = 2.4 m).
- `enable_server_latency_fix` (`omp+0x3e2`, stored at 0xf73820) has **no
  reader** in the lib.

## 5. Lagging and ghosting (T)

Slot connection quality 0x12ecd88:
- 3 if nothing at all (`slot+0x18`) for over 1000 ms;
- else at least **1** if no position for over 1000 ms (`slot+0x8`);
- else at least **2** if the mean arrival gap `slot+0x64` ≥ **301 ms**
  (at 208–224 ms per packet that is about 30% loss over the last 16
  arrivals);
- the level is **held**: it drops back to 0 only once things are fine and
  5 s have passed since it was first raised (`+0x68`, 5000 ms).

The anti-griefing tick (omp-contact.md) ghosts a slot in state 1 (mode 4,
half opacity). With contact on, one silent second makes that opponent a
ghost for at least 5 s.

## 6. What the players see, explained (I)

The projection covers the sample's age, but it is only as good as the
model over the horizon `h` = one-way latency A→server→B + up to about
220 ms since the sample (+ about 215 ms per lost packet).

| Situation | Prediction error at each new sample |
|---|---|
| Straight, constant speed | about 0 |
| Braking 4 g (F1 into T1 at Interlagos), h = 0.4 s | ½·39·0.4² ≈ **3 m** too far ahead |
| Same, one packet lost (h = 0.6 s) | ≈ **7 m** |
| Corner entry (turn rate changes) | sideways error of a few metres |

- Each new sample moves the target by that error. The chaser, already
  trailing by `v·D/k`, speeds up or slows down to follow (`k` jumps to 2
  past 4.9 m). That is the stutter or surge players see. F1 has the
  highest speeds and braking, so it is worst there.
- A real "teleport" needs a 120 m gap, so it is rare (spawn, long
  dropout). Most "teleports" are probably big prediction errors after lost
  packets, closed in 0.25–0.5 s.
- **Contact:** collisions use `car+0xc8` (the shown position). Each phone
  shows the opponent trailing and mispredicted, differently, so:
  - one phone can show an overlap the other does not (one-sided hits);
  - a car that is really ahead can be shown alongside you;
  - the remote car is re-placed every frame and keeps no push. The hit
    pushes only your car (at 45%, omp-contact v2).
  This matches "contact seems to be caused by desync".

## 7. What can be done (feasibility; nothing decided)

| # | Change | Where | Effect | Cost |
|---|---|---|---|---|
| A | Smaller `PACKET_LERP_FACTOR_SERVER` (500 → e.g. 100) | tweak; patch = 0x1457a08 | trail `v·D/k` shrinks 5× (F1: about 4 m); corrections show more (less smooth) | 1 instruction; can be **tried in the Tweakables menu first** (below) |
| B | Send every 100 ms (0x12e9aec `#0xc8` → `#0x64`) | lib | prediction errors about ÷3 (quadratic in `h`), fewer "lagging" slots; 2× packets | 1 instruction; MP `--relay-rate 30` still fits (10 + others) |
| C | Lead the target by `D/k` (cancel the trail) | lib cave in 0xc2de10 | no trail, keeps smoothing | medium; needs care |
| D | Send acceleration (or use the brake/throttle bits) in the projection | lib, both ends | smaller braking errors | large; changes msg 12 meaning, mixed builds |
| E | Msg 33 from MP | server | only moves the 120 m snap limit | no help |
| F | Server-authoritative physics, lag-compensated contact | — | — | **not feasible**: physics runs only on phones and isn't deterministic |

- A and B are receiver- or sender-local. No protocol change, so mixed builds
  and iPhones still race together: a patched phone just shows its
  opponents better (A), or is shown better to others (B).
- A and B together are the realistic target. C is the next step if A
  makes corrections too visible.
- Contact quality follows display quality. Until A/B are tested,
  contact rooms will keep producing phantom hits at speed.

### Testing A without a build (proposal)

The Tweakables menu (debug menu) edits tweak values in memory. Since
`menu` v4 (#1498) it no longer opens in OMP races, but a value set
elsewhere (career race pause menu) should stay until the game restarts
(I: tweak values are globals set once at start-up, 0x1457xxx).
1. On one phone, set `MULTIPLAYER > PACKET_LERP_FACTOR_SERVER` to 100
   (then 50, 200), restart nothing, join OMP.
2. Watch an opponent at speed and in braking zones. Compare with the
   other phone (default 500).
3. A photo-finish check: two phones cross the line side by side. With
   500, each phone should show the other about 15–20 m behind (if §3.4 is
   right).

Needs a build where the Tweakables menu lists the `MULTIPLAYER` tweaks
(not checked which builds do).

## 8. Measuring

The box runs MP with `--datagram-log summary`, so `mp.log` has no
per-position lines: only a count of msg 12 per port every 10 s, which
can't be split by room (2026-12-10: about 14 phones raced at once, so the
F1 room's loss could not be read; #1638).

- **MP v0.66** (#1638, Tom 2026-12-10, untested): one `OMP positions:`
  line per phone when it finishes, leaves or drops, counted from the
  room's launch time: positions received and per second, the mean and
  largest gap, gaps over 400 ms and 1 s, positions lost on the way to MP,
  out of order, over `--relay-rate`. Room, slot, member id; no IP.
  - **Lost** = gaps in the phone's unreliable Data sequence. The phone
    keeps that counter apart from the reliable one: the unreliable send
    0x1467088 writes `conn+0x1b0`, the reliable one 0x1466e70
    `conn+0x188`. So every missing number is a position lost between
    phone and MP.
  - It doesn't see the server → phone leg. MP doesn't know what the
    phones receive.
- **Replays:** since MP v0.64 (#1565) every custom room's race is
  recorded, with MP's receive time per position. Once v0.64 is deployed,
  a race's replay gives each phone's arrival times too.

## Untested assumptions

- `car+0xc0` is the local synced clock (the age is "now − sent").
- The steady-state trail `v·D/k` is real, i.e. nothing else moves a remote
  car between frames (rests on omp-contact.md's `+0xc8` writer search).
- `game+0x54d0` is null in every OMP race (omp-spectator.md 12.1).
- The tweak name ↔ block matching by registration order (0x78 per block;
  confirmed for `NEW_INTERPOLATION_LOGIC`, whose name is referenced next
  to `+0x18a0`).
- Changing a tweak outside OMP carries into the OMP race.
- Collisions use the remote car's `+0xc8` and `[car+0x288]+0x100` (from
  omp-contact.md, not re-checked here).

## Open

- `COLLISION_DAMPENING_ENABLED` / `COLLISION_DAMPENING` (`tweaks+0x1918`,
  `+0x1990`): not read here; may matter for contact rooms.
- 0x1582d7c (the step inside the projection): what else it integrates.
