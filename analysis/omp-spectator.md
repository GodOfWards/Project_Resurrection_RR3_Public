# OMP live spectating in game, 3D (research, 2026-12-09)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1612, route C (a phone that does not drive watches a running OMP
race in 3D). **Method:** static reading of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) and `tools/rr3_mp_server.py` v0.61.
**Nothing tested in game.** Each point is marked **T** (traced in the
code) or **I** (inferred: the code suggests it, not followed to the end).

Builds on [online-multiplayer.md](online-multiplayer.md) (roster, race
start, remote cars), [omp-replays.md](omp-replays.md) (12 decoded, §10
replay gate) and [camera.md](camera.md).

## Short answer

- **EA built a spectator, for LAN races.** The lib has an eSports
  broadcast setup. A device in the "ESportsCamera" launch mode joins a LAN
  (local Wi-Fi) race as an observer, with no car of its own, and runs the
  race mode **`P2PMultiplayerModeLANCamera`**. Its in-race screen
  **`P2PMultiplayerCameraInGameScreen`** shows a leaderboard and follows
  one car (§1, §2).
- **The camera mode is a thin layer on the OMP race mode.** The chain is
  `P2PMultiplayerModeLANCamera` → `P2PMultiplayerModeLAN` →
  **`P2PMultiplayerMode`** (the OMP mode, ctor 0x1000ec0). The camera
  mode changes 9 virtual functions. The LAN layer it inherits only calls
  shared code, nothing LAN-specific (§2).
- **OMP never builds it.** OMP's comm (`OnlineComm`) always builds the
  plain `P2PMultiplayerMode`. A phone that is not in the roster gets its
  roster **reset to itself alone**, so it races solo (§3). Spectating
  OMP therefore needs a lib patch.
- **The car the camera follows is one index, `game+0x54f0`.** The camera
  mode sets it to car 1 at the start, and its leaderboard rows change it
  (§4). Remote OMP cars are already drawn from relayed 12s, as in every
  OMP race (§5).
- **Verdict:** a patched spectator looks **feasible as a medium lib patch
  plus an MP change**, reusing EA's camera mode. Big unknowns: the screen
  layout, and what the spectator's own unused car does. A test with the
  game's own Demo Type switch can settle several of them first (§8).

## 1. The eSports launch modes (T)

Launch mode = the "Demo Type" (`appLaunchMode`). Holder at GOT 0x1f6d658
(→ 0x1f9c230); the type is `+8` of the mode object (getter 0xcfe478).
Types and names are in
[leaderboard-username.md](leaderboard-username.md) (table 0x1e5bf98,
factory 0xcfe28c). The ones that matter here:

| Type | Name | Ctor | Observer type (0xbaa330) |
|---|---|---|---|
| 9 | ESportsDemo | 0xd00b08 | 0 (a driving player) |
| 10 | ESportsRaceMetricsView | 0x9fc470 | 4 "Race Metrics View" |
| 11 | ESportsLeaderboard | 0xd02da0 | 2 "Leaderboard Client" |
| 12 | ESportsControlCentre | 0x9fbd38 | 3 "Control Centre" |
| **13** | **ESportsCamera** | **0x9fb5b4** | **1 "Camera Client"** |

- Set at start from a global (`[GOT 0x1f70a78]`, 0xcfe12c; 0 in normal
  play), or from the **full debug menu, Demo Type › Set to X** (0xa75470 →
  0xcfe190; not in the public `trim` menu).
- Names of the observer types: table 0x1e53020 ("Player", "Camera
  Client", "Leaderboard Client", "Control Centre", "Race Metrics View").
  0xbaa680 = "is an observer" (types 10–13).
- The ESportsCamera mode object loads `ESportsCameraInGameScreen.xml` and
  `demo_modes/esports_demo` (0x9fb608, 0x9fb684). The eSports base
  (0xd007bc) also turns on **OMP › Disable Idle Disq**
  ([online-multiplayer.md](online-multiplayer.md), "The idle
  disqualification").
- The LAN comm `P2PLanComm` has extra messages 100–108: `JOIN_REQUEST`,
  `JOIN_REQUEST_REPLY`, `JOIN_REQUEST_PEER_CONNECTION_CONFIRM`,
  **`OBSERVER_LIST`**, `LOBBY_KICK_PLAYER`, **`OBSERVER_COMMAND`**,
  **`OBSERVER_PLAYER_STATUS`**, **`OBSERVER_BEST_LAP_RECORDS`**,
  `CONTROL_CENTRE_COMMAND` (names at 0x1e53048..0x1e53088).
  - The join request carries the observer type (0xbb55a0).
  - Observers are a separate list: each `OBSERVER_LIST` entry (u8 type +
    address) is connected to as its own peer (0xbb6694 loop, log
    "Connecting to new observer '%s' (idx=%d)"). They are not roster
    slots (I).
  - **The OMP game server has none of these messages.** Its table (types
    3–66) has no observer type (online-multiplayer.md, "Message names").

## 2. `P2PMultiplayerModeLANCamera`: what changes (T)

**Who builds it:** `P2PLanComm` create-mode, 0xbb7a74 (its vtable slot
+0x68):

1. Roster empty (`mp+0x128` ≤ 0): reset it to the local player (0x12e8a38).
2. The phone is an observer of type 1 (Camera) → `new` 0x398 bytes,
   **ctor 0xb3034c**.
3. Any other observer → none.
4. A player → `P2PMultiplayerModeLAN` (ctor 0xb2f734).

**Its bases (typeinfo 0x1e4b170):** `P2PMultiplayerModeLAN` (ctor 0xb2f734,
which calls **0x1000ec0**, the OMP mode ctor, and sets vtable GOT 0x1f6f5d0),
plus the listener interfaces `NetGameEvents::Listener` and
`P2PEvents::Listener`. The ctor also builds the in-race screen (0x1600
bytes: base ctor 0x1005f30, `P2PMultiplayerInGameScreen`, then the
`P2PMultiplayerCameraInGameScreen` vtable, GOT 0x1f6f5e0). It looks up
`FRAME_LEADERBOARD` (0xb30410) and keeps the screen at `mode+0x370`.

**Vtable** (primary at 0x1e4ab38; LAN at 0x1e4a800; OMP at 0x1ea5818).
Slots the camera mode sets itself:

| Slot | Camera | OMP has | What the camera version does |
|---|---|---|---|
| +0xf0 | 0xb307c4 | 0xb26b60 | returns 1 (meaning not traced) |
| +0x130 | 0xb30674 | 0x1001788 | the LAN/OMP version, then puts its screen up (0x9fc708 on `game+0x54d0`) and sets **`game+0x54f0 = 1`**: follow car 1, not car 0 |
| +0x210 | 0xb30984 | 0x1004dfc | race end: its own result tasks (0xf31824, 0xf2ece0, 0xf3bd50, 0xf31d88). **No FinishedMatch 10532** (the LAN version 0xb2fee8 sends it via 0xf7a5d8) |
| +0x218 | 0xb306bc | 0x1003578 | copies a name list, sets `[mode+0x300]+0x1ba4 = 1` (flag not traced) |
| +0x228 | 0xb307cc | 0x1003628 | does nothing |
| +0x238 | 0xb307d0 | 0x1003768 | returns 0 |
| +0x240 | 0xb307d8 | 0x1003770 | a lookup (0xbaa4b0) on each slot not marked disconnected; returns true when none is found set (meaning not traced) |
| +0x260 | 0xb30884 | 0x10038dc | each update, per slot: finished (`+0x7c`) → car `+0x690 = 0`, `SetPlayerControlled(car, 0)`; left/disconnected (`+0x7e`/`+0x7d`) → `SetNetworkControlled(car, 1)` |

- **Inherited from LAN** (+0x1f0 0xb2f7b8, +0x230 0xb301c0, +0x278
  0xb2fc3c, +0x288 0xb2f98c): the call lists hold only shared code:
  - the MP object `[[game+0x54c0]+0x188]` and its slot helpers
    (0x12e64f0, 0x12e6524, 0x12e6828, 0x12e7e4c);
  - the OMP result helpers 0xf7d894 / 0xf7d718;
  - `FINISHED_INTRO` (0xbac00c).

  No `P2PLanComm` function was seen (I: call lists only, bodies not read).
- **Not overridden:** +0x250 (disqualify) and **+0x280 = 0x10045b8, the
  OMP idle/forfeit check**. On a camera device the eSports base keeps
  it off (§1).
- Correction to [online-multiplayer.md](online-multiplayer.md) ("Race
  start", "inferred: left / bot / spectator"): the camera mode reads
  `+0x7c` as finished, and `+0x7d` / `+0x7e` as left / disconnected. No
  slot flag means "spectator" (T for the reads; the meanings are I).

## 3. Can an OMP phone be in a race without a car? (T, except where marked)

**Today: no.** Three places:

1. **Create-mode, `OnlineComm` 0xbb24d8** (vtable slot +0x60). If the
   roster has players and a slot marked "me" (0x12e64f0, `+0x8b`), it
   builds `P2PMultiplayerMode` (0x1000ec0). Otherwise it **resets the
   roster to the local player alone** (0xbb251c: name via vfunc +0x70,
   then 0x12e8a38, which clears all 43 slots and sets up slot 0 with the
   local car) and still builds the OMP mode. So a phone that is in the
   room but not on the roster races alone (I: the reset was read, not its
   effect in a race). There is no observer branch.
2. **Race setup, 0xb091d4** (OMP, mode 0x18). The local car (car 0) is
   always made `SetPlayerControlled(1)`. If the phone has a slot of its
   own (0xbac004), that slot maps to car 0 (0x12e9b20). **If not, car 0 is
   made network-controlled** (0xb095d4). That branch fits an observer
   with no slot: its car 0 just waits for 12s that never come (I).
3. **The roster record.** MP sends the `0xbad530` layout. "This is me" is
   the u32 local slot index of the header. With no "me", the phone's MP
   state is that of the first used slot with `+0x88` set (0x12e7824).
   MP sends `+0x88 = 1` for every slot (`lobby_record`: the `\x01` before
   the address), so it would mirror slot 0's state (I). This matters
   because:
   - the 12 reader (0xbab894) only stores samples while that state is
     3 (In Race) or 4: else it logs "Received multiplayer POS_UPDATE
     packets but we are not in MP_GAME_STATE::Play";
   - the countdown (0xbaed1c) also needs it to be 3.

**What the other phones need: nothing.** They only see the slots MP
sends them. A spectator kept out of their roster is never waited for:
- not at the start (0xbaed1c);
- not at the race end (0x12ea148);
- its 12s, if MP relays none, never reach them.

**Lobby and match:**
- `LOBBY_START_RACE` makes the OMP listener (`NetEventListener_PresetCup`)
  create the match. StartMatch 10626 includes the "Duplicate Players"
  check (0xf771c0).
- What it sends for a phone with no slot of its own was **not traced**.

## 4. The camera and the followed car (T)

> **Corrected in §13.4:** `car+0x6cc` is **not** set on connected remote
> OMP cars. It marks a car with no live driver (left, disconnected or no
> slot). The "every remote OMP car" readings of `+0x6cc` below are wrong;
> read §13.4 with this section.

- **`game+0x54f0` = index of the car the race camera shows.** Each car
  has its own race camera, made on first use (`car+0x448`, getter
  0xc27fd8; view `+0x634`, override `+0x63c`). Binding: 0x133ac7c (view)
  and 0x133b3ac (car). The player car is car 0
  ([touch-shift-zones.md](touch-shift-zones.md)).
- **Writers that pick another car:**

  | Where | What | Checks |
  |---|---|---|
  | 0xb30674 (camera mode +0x130) | `= 1` at race start | none |
  | 0xb30ee0 → 0xb315f8 (`P2PMultiplayerCameraInGameScreen`, a leaderboard of `FRAME_ROW`s with `LBL_ROW_POSITION`, `LBL_ROW_NAME`, `IMG_ROW_CAMERA`) | the chosen row's car, then view 1 and bind (0xb31618, 0xb31624) | **corrected in §13.4:** a per-frame fallback that moves the camera off a car with `+0x6cc` set; no tap |
  | 0xb2f52c (`NetEventListener_LAN_P2P` slot +0x38) | on a Camera Client, the car of the slot whose address a message names (0x12e8428 → 0x12e7e4c) | none (I: driven by the Control Centre's `OBSERVER_COMMAND`) |
  | 0x9fb890 (ESportsCamera launch mode, key handler) | keys 8..0x36 → player 1..12 → slot (0x12e8204, 0x12e6524) → car, then bind | **refuses a car with `+0x6cc` set** (0x9fbabc `cbnz`): a car with no live driver, not a connected remote OMP car (§13.4) |
  | 0x104156c (Time Trial) | the spectated ghost car (`SpectateGhost`, [leaderboard-ghosts.md](leaderboard-ghosts.md)) | TT only |
  | 0xb20dc8 (`game_RenderMultipleScenes` lambda) | per split view | skips the camera rebind for `+0x6cc` cars |

- **Why two paths skip network-controlled cars: not known.** If following
  a remote car with the normal bind is unsafe, the camera screen's row
  path would have the same problem. It has no check, which suggests it
  works (I).
- **TV / replay cameras:**
  - **Debug `Replay › Allow Cams In Race`** (0xa745d0) sets
    `game+0x1add`. The camera update (0x133c5a8, 0x133c5e0, 0x133c618 and
    six more reads) then runs the rigs for views 0x1a, 0x1b and 0x1e
    during a race too; normally that needs replay playback (`game+0x1ada`)
    or that view.
  - Those rigs film the camera's own car, so they also follow
    `game+0x54f0` (I).
  - The camera mode object reads `AllowESports{Blimp,Dash,Pedestal,Heli,Roof,Track}Cam`
    (strings only, readers not traced).
  - **Directed TV Camera** (ImGui, 0x133b71c) needs a per-track camera
    file; Tom saw "0 cameras loaded" ([camera.md](camera.md)).

## 5. Remote cars on the spectator's screen (mostly from tests)

- **Already known from tests:** every OMP phone draws the others' cars
  from relayed 12s ([online-multiplayer.md](online-multiplayer.md), tests
  since v0.10). A spectator sees them the same way. Nothing new is needed
  to draw them.
- **Code (T):**
  - the 12 reader stores a 0x60-byte sample in the car's queue (object at
    `car+0x28`, ctor 0x1580f48);
  - the queue is read through `car+0x278` (0x159b510, 0x159bca4, called
    from the car code 0xc27bd0 / 0xc2c1f0, the latter with the camera
    object);
  - `SetNetworkControlled` (0xc2d734) also tells `car+0x278` / `+0x270`;
  - a tweak `TWEAKABLE_MULTIPLAYER_NEW_INTERPOLATION_LOGIC` /
    `enable_new_interpolation_logic` exists.

  Whether the remote car's position is set from the samples or steered
  through local physics was **not traced**.
- **Two conditions (T):**
  - the car must count as driving (`SetDriving`), or the race update
    zeroes its motion every frame ([online-multiplayer.md](online-multiplayer.md),
    "Remote cars and the AI Skill override Dead"). A spectator with a
    saved AI Skill Dead would see frozen cars;
  - the spectator's MP state must be 3 or 4 (§3).
- **Quality (I):** samples come about 4.5 times a second. A close chase
  camera on a remote car may show the interpolation more than a racer
  normally sees it. That can only be judged in game.

## 6. The spectator's own car (car 0)

- **LAN camera (I):**
  - car 0 still exists; the camera mode starts on car 1;
  - with no slot of its own, car 0 is network-controlled (§3.2) and gets
    no samples;
  - whether it is hidden: not traced (candidate: the `+0x1ba4` flag set
    by +0x218);
  - where it is placed: not traced (the grid place comes from the own
    slot's `+0xac`, and there is none).
- **Remote cars pass through it.** Network cars skip every car-to-car
  check ([online-multiplayer.md](online-multiplayer.md), "Remote cars
  never collide", T), unless `omp-contact@v2` is in the build.
- **Its own messages:**
  - its 12 writer (0xbab564) would still send car 0's position;
  - with no slot of its own, MP can drop everything a spectator sends.
- **Other modes with no player car:** `TrackPreview` (29),
  `CarDebugViewer` (27) and `Demo` (15) exist (game_DoSetupGameMode,
  [debug-menu.md](debug-menu.md)). They are not OMP modes. The LAN
  camera mode is the only one built on the OMP mode, so it is the one
  to reuse. Those three were not read.

## 7. Server side (`rr3_mp_server.py`, design notes, not decided)

What MP would do for a spectator phone S (all I; no code written):

1. **Admit S without a racing seat.** S joins a room (36 / invite) but is
   kept out of `room.players`, so:
   - the drivers' rosters (6 and 8) don't list S;
   - start, race-end wait and results ignore S;
   - S doesn't count toward `--min-players`.
2. **Send S its own roster** (6 and 8): every driver's slot, the same slot
   addresses `10.0.0.N`, a **local slot index that matches no slot**, and
   `+0x88` = 1 as today. Needs the lib patch of §8 so S doesn't reset its
   roster.
3. **Relay to S** everything relayed to drivers (55-wrapped 9, 10, 12, 14,
   15, 35, 54, 57). This is one more address in `live(room)` for sending,
   while `relay()` drops everything S sends.
4. **Results:** S sends no 14. With the camera mode's race end, S sends no
   FinishedMatch (§2, I). If S still sends StartMatch 10626, CC must keep
   S out of the match's players, ratings and the dashboard.
5. **Which races:** a join message or flag that says "spectate", with
   the same choice as route A (public only, or by link). The **delay**
   question (#1612 Q3) applies here too: MP could hold S's copy of the
   relay a few seconds (I).

## 8. Feasibility per piece

| Piece | Verdict | What it is |
|---|---|---|
| A race mode with no driver and a camera UI | **exists** (LAN only) | `P2PMultiplayerModeLANCamera` + `P2PMultiplayerCameraInGameScreen`, built on the OMP mode |
| Build that mode in OMP | **small/medium patch** | `OnlineComm` create-mode 0xbb24d8: (a) skip the roster reset when there is no own slot (0xbb2518 `cbnz`), (b) `new` 0x398 bytes and call 0xb3034c instead of 0x388 / 0x1000ec0 (0xbb2548..0xbb255c), when the phone is a spectator. The "is a spectator" test needs a cave: launch mode 13, or a flag MP sets. **§13.5:** the camera mode also needs 9 sites bypassed (it uses the null LAN comm) |
| Join a room without a slot | **MP change** | §7. No lib change found for the lobby part; StartMatch from S not traced |
| Camera on a remote car | **exists**: connected remote cars have `+0x6cc` off, so neither the screen's fallback nor the key handler refuses them (§13.4). No input to switch cars in OMP | `game+0x54f0` |
| TV / replay views in race | **exists, debug only** | `game+0x1add` (Allow Cams In Race) |
| Remote cars from relayed 12s | **exists** (works in every OMP race) | needs MP state 3/4 and `SetDriving` |
| Spectator's own car out of the way | **open** | network-controlled, no samples; hidden or not and grid place not traced |
| Screen layout for the camera UI | **open, possible blocker** | `P2PMultiplayerCameraInGameScreen` uses `FRAME_LEADERBOARD` / `FRAME_ROW` on top of `OnlineMultiplayerInGameScreen`; whether the shipped layout has them is unknown (`game/gui` copies are encoded). If not, the screen may show nothing, or fail when it looks the frame up |
| Server results without the spectator | **MP + CC change** | §7 |

All sites named are free in `tables/lib-patch-sites.csv`
(`rr3_patch_sites.py find`: 0xbb2510–0xbb2560, 0x9fbab8, 0xb095b0–0xb095e0,
0x10045b8–0x10045f0, the OMP vtable 0x1ea5818–0x1ea5ac0).

**Overall:** not blocked by anything found. It is a **medium lib patch**
(one create-mode hook in a cave, maybe the key-handler NOP), an MP
"spectator seat" and a CC rule. The two big unknowns are the screen
layout and the spectator's car 0, and only a test settles them.

## 9. Open points

Points 2–5 were researched on 2026-12-09: see **§13**, which also found a
new blocker (the camera mode needs the LAN comm, §13.5) and corrects §4
(`+0x6cc` and the row choice).

1. Does the shipped data hold the camera screen's layout
   (`FRAME_LEADERBOARD`, `FRAME_ROW`, `IMG_ROW_CAMERA`) and
   `ESportsCameraInGameScreen.xml`? (The phone's `Android/data/.../gui/`
   or the APK.) The repo's phone `OnlineMultiplayerInGameScreen` has none
   of the frames (§12.5); the eSports files are still to check.
2. What 0x12e8a38's reset does in a running OMP room: **§13.1** (S races
   alone; without the reset the race path is null-safe).
3. Car 0 on the spectator: **§13.3** (network-controlled, no grid place,
   `+0x1ba4` = no pause). Drawn or not, and the HUD: still open.
4. Whether StartMatch 10626 is sent by S, and with which players:
   **§13.2** (yes, the drivers, slot -1; CC doesn't store it; no 10532).
5. The camera screen's row choice and the `+0x6cc` skips: **§13.4** (an
   automatic fallback off cars with no live driver; no tap handler).
6. The LAN layer's inherited functions: +0x278 (0xb2fc3c) read in full
   (a null-safe copy of OMP's); none uses `game+0x54d0` (§13.5). The
   others' bodies were not read.

## 10. What an in-game test would check (proposal, no build)

**Test 1, no build.** Full debug menu (dev builds):
1. **Demo Type › Set to ESportsCamera** on phone C, then a normal OMP
   race with phones A and B; C joins as a third racer.
2. Check: does C race normally? Expected yes, since OMP builds the plain
   mode.
3. Do number keys (hardware keyboard or gamepad, if any) change the
   followed car? Expected: refused for remote cars.
4. Is Disable Idle Disq on by itself?

This tests §1 and §4 without any patch. The save is not touched: Demo
Type starts at 0 on every launch
([leaderboard-username.md](leaderboard-username.md), 0xcfe12c; I).

**Test 2, with a patch** (only if Tom wants one designed; no build
proposed here). C on a spectator build, MP with a spectator seat. Check:
- the race loads on C with both remote cars on the grid;
- C's camera starts on a remote car (car 1);
- the leaderboard overlay shows and switches cars;
- remote cars move smoothly;
- C's car 0 is hidden or harmless;
- A and B start, race and finish as without C;
- the results of A and B don't list C;
- C reaches a results screen.

## 11. Not traced

- The `P2PLanComm` observer flow end to end (join reply, observer
  connection, `OBSERVER_COMMAND` contents).
- `P2PMultiplayerModeLANCamera` slots +0xf0, +0x238 and +0x240: their
  meaning.
- The remote car's sample consumer (§5).
- TrackPreview, CarDebugViewer and Demo modes (§6).
- `game+0x1ada` (replay playing, I).

## 12. LAN races: how they start (research, 2026-12-09)

Follow-up for #1612: can phones A and B race over local Wi-Fi with phone C
(Demo Type ESportsCamera) watching, with no patch? **Method:** static
reading of the same develified lib. **Nothing tested in game.** T = traced,
I = inferred.

### Short answer

- **No. A LAN race can't be reached without a patch.** The game builds
  either `P2PLanComm` or `OnlineComm` **once, at game start**. It picks
  `P2PLanComm` only when the launch mode at that moment has **feature
  bit 47**. At game start the launch mode is always 0 (no writer found), so
  bit 47 is off and every phone gets `OnlineComm`. Demo Type in the debug
  menu is changed later, so it never rebuilds the comm (T).
- LAN and OMP use the **same race mode, 24 (0x18)**. The comm decides
  which race mode object is built. **Mode 23 (0x17) is Party Play**
  (split screen), not LAN (T; correction to the brief).
- LAN peers **find each other by UDP broadcast**: 255.255.255.255,
  port **60003**. No server and no address entry are needed (T).
- **Caution for the existing Test 1** (#1596, "ESportsCamera in OMP"): the
  eSports screens and the eSports mode object use the LAN comm pointer,
  which is null in a normal start. In some paths that is a write to
  address 0x1e9, so phone C may crash (I, see "Risk" below).

### 12.1 Who builds `P2PLanComm` (T)

- **0x140445c** (game start; run once by the startup task
  `CGlobal::system_InitialiseIncremental()::$_0`, 0x1406f6c, `__func`
  vtable 0x1ed2768):
  1. `game+0x54c8` and `game+0x54d0` set to 0 (0x1404488).
  2. `feature_on(launch mode, 47)` (0xcfea60, holder GOT 0x1f6d658).
  3. Bit on → `new` 0x300, **`P2PLanComm` ctor 0xbb4b44** →
     `game+0x54d0`.
     Bit off → `new` 0x470, `OnlineComm` ctor 0xbb0bcc → `game+0x54c8`.
  4. Either one → **`game+0x54c0`**, the comm that race mode 24 asks for
     its race mode object (vfunc +0x60).
- These are the only writes to `game+0x54c0/c8/d0` in the lib. 0xbb4b44
  has one caller (0x14044bc).
- The comm base init 0xbae568 → 0xbae618 checks bit 47 again to choose the
  network layer: LAN = broadcast-capable RUDP (0x1463aac, discovery
  port 60003, broadcast on); online = 0x1463b24.
- `P2PLanComm` vtable: vptr 0x1e52e88 (GOT 0x1f6fc00 holds the vtable
  symbol 0x1e52e78). Create-mode is **vptr+0x60 = 0xbb7a74** (§2; "+0x68"
  there counted from 0x1e52e80).

### 12.2 The gate: feature bit 47 (T)

- The default feature set (0xcfe4fc, no launch mode) has bit 47 **off**
  ([leaderboard-username.md](leaderboard-username.md), "Bit 30").
- Launch modes that turn it **on** (`feature_on` 0xcff12c, `mov w1, #0x2f`):

  | Types | Modes | Where |
  |---|---|---|
  | 6, 7 | ManufacturerDemo, PorscheDemo (shared ctor 0x9fdf34) | 0x9fe238 |
  | 9–13 | ESportsDemo, RaceMetricsView, Leaderboard, ControlCentre, **Camera** (eSports base ctor 0xd00334) | 0xd00714 |

  EAPlayDemo (0x9f9b4c), McLarenShadowProject (0xa00048) and
  AppleRetailDemo (0xcfabc0) clear it.
- **At game start the type is 0.** 0xcfe12c (called once, 0x12dd634)
  reads the type from `0x1f9c238` (GOT 0x1f70a78). No code writes that
  address (no `adrp`/`str` to it found; only the reader 0xcfe144), so the
  start type is always 0 and there is no mode object (T for the search; a
  write from outside the lib's code, e.g. JNI by pointer, is not ruled
  out, I).
- **Demo Type in the debug menu** (0xa75470 → 0xcfe190) only replaces the
  mode object. It does not touch the comm. So a phone switched to
  ESportsCamera still has `OnlineComm` and `game+0x54d0` = null.

### 12.3 How LAN peers find each other (T, except fields)

- Network layer, LAN case (0x1463aac → 0x14659a4 → RUDP init 0x12e186c):
  - the game socket on the normal game port (config `+0xa4`; the b34 test
    saw the phone use 60002, I);
  - a second **UDP socket bound to port 60003** with `SO_REUSEADDR` and
    `SO_BROADCAST` (0x12e1ca8), address **255.255.255.255:60003**
    (0x12e1d2c).
- **`DoBroadcastDiscovery()` 0xbb56e0** sends a `BroadcastDiscoveryPacket`
  (type 9, built by 0x146c354: host name from `gethostname`, a flag and
  the **observer type**; fields I) through that socket (0x12e2394 →
  `sendto`).
- **Repeats** (comm update 0xbb8cb4, vptr+0x48): after the first call
  (`+0x1ea` = 1), every `+0x1f4` ms; always on an observer (0xbaa680),
  else only while 0x12e904c allows it. A reply path in the comm also calls
  it (0xbb5248, I).
- A received discovery packet is handled at 0x1469e80
  (online-multiplayer.md, packet table). Then the join messages 100–108
  (§1) run between the peers.
- So **two phones on the same Wi-Fi need no server and no IP entry**,
  as long as the network passes broadcasts (many guest/hotel networks
  block them, I).

### 12.4 Front ends that start a LAN race

Screens that call `DoBroadcastDiscovery` or use `game+0x54d0` (classes
from their vtables, T; what each button does, I):

| Launch mode | Screen | What it does |
|---|---|---|
| 6/7 Manufacturer / Porsche demo | `ManufacturerDemoGameModeScreen` → (`GAMETEXT_MULTIPLAYER`) → `ManufacturerDemoMultiplayerTrackScreen` → **`ManufacturerDemoCarSelectMenu`** | the lobby: re-sends discovery every 2 s (0xa420cc, 0xa42614), "Ready (%d of %d)", countdown |
| 9 ESportsDemo | **`ESportsMainMenu`** (`ESportsMainMenu.xml`) | "HOST GAME" / "JOIN GAME", Race now, Practice, player name |
| 11 ESportsLeaderboard | `ESportsLeaderboardMenu` | starts discovery when it opens (0xd9ba60) |
| 12 ESportsControlCentre | `ESportsControlCentreMenu` (ImGui) | "Load to grid", "Start Race", "Return to menu"; tabs Game, Observers, Diagnostics |
| 13 **ESportsCamera** | **`ESportsCameraMainMenu`** (ctor 0xa3efe4 / 0xa3f3ac) | its own screen: keeps the LAN comm (0xa3f038, 0xa3f7b4); Players list, "Status: == OK == / Not Connected / Wrong Grid Positions / Empty Seats" |

- **Q4 answer:** phone C does **not** use the players' front end. The
  camera has its own main menu, and as an observer its comm keeps
  announcing itself (12.3). Who joins whom (host or camera first) was not
  traced (I).
- No screen of normal play leads here: all are reached only from a launch
  mode's main menu (I: the screen manager's routing by mode was not read).

### 12.5 GUI files these screens need

Not in the repo copy (`game/gui`, by name, any extension). Tom can check
the phone's `Android/data/.../gui/` or the APK:

- eSports: `ESportsMainMenu.xml`, `ESportsCameraMainMenu.xml`,
  `ESportsCameraInGameScreen.xml`, `ESportsLeaderboardMenu.xml`,
  `ESportsResultScreen.xml`, `ESportsResultScreen_Practice.xml`,
  `LeaderboardRow_ESports.xml`, `LeaderboardRow_ESports_Practice.xml`,
  `LeaderboardRow_ESportsPractice.xml`, `BackButtonLayout_ESports.xml`,
  `LoadingScreen_Camera.xml`, data `demo_modes/esports_demo`,
  `demo_modes/esports_leaderboard`.
- Manufacturer demo: `ManufacturerDemo_GameModeSelectScreen.xml`,
  `..._GameModeSelectOption.xml`, `..._MultiplayerTrackSelectScreen.xml`,
  `..._MultiplayerTrackSelectOption.xml`, `..._MultiplayerTrackBar.xml`,
  `..._SeriesSelectScreen.xml`, `..._SeriesSelectOption.xml`,
  `..._TrackEventSelectScreen.xml`, `..._TrackEventSelectOption.xml`,
  `..._LoadingScreen.xml`, `demo_settings_porsche.xml`, data
  `demo_modes/manufacturer_demo`.
- In race: `OnlineMultiplayerInGameScreen` is in the repo
  (`game/gui/omp-2018/phone-14.0.1/`). **Its decrypted layout has none of
  `FRAME_LEADERBOARD`, `FRAME_ROW`, `IMG_ROW_CAMERA`, `LBL_ROW_NAME`,
  `LBL_ROW_POSITION`** (§9 point 1): the camera screen's leaderboard has
  no frame in the shipped phone layout (T for that file; whether the
  camera screen loads another layout, I).

### 12.6 Risk for the existing Test 1 (I)

`game+0x54d0` (the LAN comm) is null in every normal start (12.1). Code
that writes through it with no null check:
- the eSports mode object's vfunc +0x28 (0xd00a7c; same slot in all
  eSports mode vtables, e.g. 0x1e1e8f0): writes `+0x1e9`, `+0x1eb`,
  `+0x1e8`. It is called from the data loading code (0x10b10f4,
  0x10b1fc0), so only if a data load runs while the mode is set;
- `ESportsLeaderboardMenu` (0xd9ba40): `strb` to `+0x1e9`.

So with Demo Type set to ESportsCamera, phone C may crash when one of
these runs (I: whether a data load or the screen happens after a Demo
Type switch was not traced). `ESportsCameraMainMenu` only stores the
pointer (safe until used). There are 84 readers of `game+0x54d0` in all;
the rest were not checked.

### 12.7 Verdict

**The no-build LAN camera test can't be run.** On any current build:
- A and B can't start a LAN race: there is no LAN comm, and the screens
  that start one belong to launch modes that are only set after the comm
  is chosen;
- phone C in ESportsCamera stays on `OnlineComm`.

**What would make it possible** (design only, no patch or build
proposed): `P2PLanComm` must exist at game start. Options, all lib
patches:
1. make 0x140445c take the LAN branch (one `tbz` at 0x14044a0, or bit 47
   on in the default set 0xcfe4fc). Every LAN phone then has no OMP;
2. or set the start launch type `0x1f9c238` (e.g. 13 on phone C, 9 on A
   and B) so the right mode and its comm exist from the start. That also
   gives each phone its eSports front end.

Both are untested and need the GUI files of 12.5. Not proposed for a
build here.

### 12.8 Not traced

- The discovery packet's fields and the join order (host, players,
  camera) in `P2PLanComm`.
- The game port value (`+0xa4` of the comm config).
- How a launch mode's main menu is picked by the front end.
- Whether ESportsDemo (9) is the LAN host and the Control Centre (12) is
  needed to start a race.

## 13. OMP spectator: open points (research, 2026-12-09)

Follow-up for #1612 route C: the §9 points the design depends on (2–5).
**Method:** static reading of the same develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) and `tools/rr3_cc_server.py`.
**Nothing tested in game.** T = traced in the code, I = inferred.
"S" = the spectator phone; "own slot" = the roster slot marked "me"
(`+0x8b`), looked up by 0x12e64f0 (`mp`) or 0xbac004 (`comm+0x168`).

### Short answer

- **The race path survives a phone with no own slot**, if the roster
  reset (0xbb251c) is skipped. Every OMP race-path user of the own slot
  either checks for null or is replaced by the LAN/camera layer. S then
  sends no 9, 10, 12, 14 or 35, waits for the drivers' countdown and race
  end, and mirrors slot 0's MP state (§13.1, T).
- **New blocker: the camera mode needs the LAN comm.** Four of its own
  functions use `game+0x54d0` (`P2PLanComm`) with no null check. In OMP
  that pointer is always null (§12.1), so S would crash as soon as the
  camera mode starts, on every frame of one update path, and when the
  race ends (§13.5, T for the code; the crash is I). A patch has to
  bypass those 9 call sites, or route C uses the plain OMP mode with a
  smaller camera hook instead.
- **StartMatch: S sends it, CC already keeps S out.** S sends 10626 from
  the normal OMP flow with the drivers as players and local slot -1.
  `rr3_cc_server.py` answers it (same match id as the drivers) and does
  not store it ("sender slot outside the roster"). With the camera
  mode's race end, S sends no FinishedMatch 10532 (§13.2, T).
- **Correction to §4:** `car+0x6cc` is not set on connected remote OMP
  cars (this was already found in omp-contact.md). It marks a car with no
  live driver: left, disconnected, or no slot. The camera screen's
  "row choice" is not a tap: each frame it moves the camera **off** a car
  with `+0x6cc` set or a left player. Binding the camera to a connected
  remote car is what EA's code expects (§13.4, T).
- **S's car 0** is S's own current car, made network-controlled with no
  slot, so it gets no samples and isn't on a grid place. Whether it is
  drawn, where it stands and what the HUD shows were not settled (§13.3).

### 13.1 Roster reset and the own slot (T, except where marked)

**What 0xbb251c does.** `OnlineComm` create-mode (0xbb24d8) resets the
roster when `mp+0x128` ≤ 0 or no slot is "me" (`cbnz` at 0xbb2518). The
reset 0x12e8a38(`mp`, local name from comm vfunc +0x70, `mp+0x118`):

1. keeps the comm type `mp+0x118` (OMP = 6: PresetCup sets it through
   0x12e5f64 at 0xff22b0, 0xff283c, 0xff458c) and `mp+0x12c` = 43;
2. clears all 43 slots (0x12eca64 each);
3. slot 0 = this phone: name (0x12ecce4), "me" `+0x8b` = 1, `+0x88` =
   (type == 1), state `+0x1c4` = 1 (In Lobby), car `+0x90` = the player's
   current car (0x992518);
4. `mp+0x128` = 1 player; track name `mp+0xd8` (from the game's list, or
   a default); **laps `mp+0xf0` = 3** (log `WiFiGame::SetNumLaps(%d)`);
   `mp+0x124` (the race-end latch) = 0; two lists cleared; 0x12e6d28 (not
   read).

Then create-mode builds the OMP mode as usual. **In a running room (I):**
the drivers' slots are gone, so their relayed messages, found by sender
address (0x12e8428), match nothing and are dropped. No remote cars are
set up, the countdown has no one to wait for, and S races alone on its own
car. Whether create-mode runs before or after the StartMatch reply sets
the laps was not traced; if after, S's laps become 3.

**If the reset is skipped** (S has a roster with the drivers and a local
slot index that matches no slot), every user of the own slot on the OMP
race path:

| Where | What it does | With no own slot |
|---|---|---|
| 0xbab564 | 12 writer: own slot → car (0x12e7e4c) | **sends nothing** (`cbz` 0xbab5a4) |
| 0xbabf60 | 9 `FINISHED_LEVEL_LOADING` writer | not sent (0xbabf88) |
| 0xbac00c | 10 `FINISHED_INTRO`: own state = 3, send | neither (0xbac048) |
| 0xbac2a0 | 14 `GAME_PLAYER_FINISHED_RACE` writer | not sent (0xbac2c8) |
| 0xbb3a24 | `OnlineComm` 35 `GAME_PLAYER_DISCONNECTED` | not sent (0xbb3a50) |
| 0x12e7824 | MP state | state of the first used slot with `+0x88`: **slot 0's**, since MP sends `+0x88` = 1 for every slot |
| 0xbaed1c | countdown gate | mirror = 3, and every used slot (n, not n − 1: 0x12e7ea0 skips only a "me" slot) is 3 or flagged `+0x7c/+0x7d/+0x7e` |
| 0x12ea148 | "everyone done" (race end) | each of the `mp+0x128` used slots has `+0x7c`, `+0x7d`, `+0x7e` or `+0x74`. No own slot needed. **Null if `mp+0x128` > used slots** (0x12ea1e0 → read of `+0x7c`) |
| 0x1015ba8 | "is car i this phone's car" | false for every car, so the lap handlers 0x1016b98 / 0x10170b4 skip their unchecked own-slot writes (`+0x1b8`, `+0xb8`) |
| 0x10023ac | OMP update (+0x168): own slot left/disqualify path | null → only the countdown path (0x1002578) |
| 0x1003b0c | OMP +0x278 (result rows) | **unchecked** (0x1003ba0); the camera mode uses the LAN version 0xb2fc3c, which checks (0xb2fca4) |
| 0x1004dfc | OMP +0x210 (race end) | checked (0x1004e64); replaced by the camera's 0xb30984 anyway |
| 0x135a8dc | opponents for the race | count = players − 0: **every driver becomes an opponent** |
| 0xb091d4 | local car 0 | network-controlled (0xb095dc), §13.3 |
| 0xbadbec | comm +0x80 (race launch) | unchecked own car read (0xbadd60) only for comm types other than 4, 5, 6; OMP is 6 → not reached |
| 0xff40d0 | own slot `+0x7c` = 1, then the 14 writer | **unchecked**; no caller and no pointer to it found (I: dead code) |
| 0xce70f8, 0xf7acd4 | StartMatch request and check 5 | §13.2 |
| 0xf36998 | `RaceCompleteScreen` | checked |

The other callers of 0x12e64f0 are the LAN comm (0xbb5xxx–0xbb8xxx), the
eSports screens (0xa3f…–0xa45…), matchmaking start (0xff2600, 0xff4528,
which reset the roster first) and code that checks for null (I for the
eSports ones: not in an OMP race).

**What MP must keep (T):** `mp+0x128` (players) = the number of used
slots in S's roster. More players than slots makes 0x12ea148 and the
StartMatch writer read a null slot (same rule as for drivers, "Q9").

**The mirrored state (I).** S's MP state follows slot 0: In Lobby, then 3
once slot 0's relayed `FINISHED_INTRO` arrives, 4 when slot 0 finishes.
That is enough for the 12 reader (needs 3 or 4) and the countdown. If
slot 0 leaves, the mirror moves to the next used slot. What the frame
update 0xbafb1c and the OMP code (0xf7cf88) do on S's state changes was
not traced.

### 13.2 StartMatch 10626 and FinishedMatch 10532 (T)

- **S sends StartMatch** if it went through matchmaking: on
  `LOBBY_START_RACE` the PresetCup listener 0xff296c calls the match
  creation 0xf771c0 when `omp+0x4cc` is 1, as for any phone. The
  request (0xce70f8) carries:
  - local slot = 0x12e653c = **-1** (0xffffffff: no "me" slot);
  - n = `mp+0x128` (drivers only);
  - each driver's unique id and car (0x12e6828).
- **S's checks pass** (0xf7acd4): check 5 counts players − 0 ≥ 1. The
  callback first needs S's (mirrored) MP state to be neither 2 nor 3, so
  S must be in the roster at `LOBBY_START_RACE`. Joining a race already
  loading or running through this path ends the match on S (0xf7ad48:
  state 3 → `omp+0x4cc` = 0; I for the effect).
- **What CC sees** (`start_match_reply`, `OmpStore.started`): a third
  10626 with the same players, so the same match id, track and laps as
  the drivers' (the id is a crc of week, rotation slot and player
  values). The request's slot is outside the roster, so `sender` is None
  and the store logs **"not stored: sender slot outside the roster"**.
  The reply is still sent, built from the drivers' rows. Ratings are only
  read. No CC change is needed for StartMatch.
- **FinishedMatch:** sent only by `RaceCompleteScreen` (0xf36a0c), OMP
  +0x210 (0x1004e48) and LAN +0x210 (0xb2ff30). The camera mode's +0x210
  (0xb30984) builds `FadeToBlack`, `CarDamageTask`, `RepairTask` and
  `FadeToMenuMusic` (vtables from GOT 0x1f73330, 0x1f732b8, 0x1f73490,
  0x1f73358), no results screen: **S sends no 10532** and CC sees
  nothing at race end. When +0x210 runs: the OMP update calls it once a
  timer (`mode+0x2a0`) runs out (0x1002310..0x10025c0); what starts the
  timer was not traced.
- **I:** with no FinishedMatch reply, S's OMP state may stay "in a
  match", so S may only matchmake again from the main menu (as for a
  driver whose 10532 isn't answered, online-multiplayer.md "Matchmaking
  again after a race").

### 13.3 S's car 0

- **Set up (T):** race setup 0xb091d4 makes the local car S's current car,
  `SetPlayerControlled(1)` (0xb0957c), `SetNetworkControlled(0)`, then,
  with no own slot, `SetNetworkControlled(1)` (0xb095dc). OMP +0x200
  (0x1001cbc, the camera mode keeps it) walks cars 0..42: car → slot
  (0x12e68e0); a car with no slot gets `SetNetworkControlled(1)` and
  `car+0x690` = 0. Who calls +0x200 in a race was not found (I).
- **Other cars (T):** the drivers become opponents 1..n (0x135a8dc,
  0xb0a584: opponent entry i − 1 → car i, slot ↔ car map 0x12e9b20).
- **Grid (T for the function, I for the effect):** OMP +0x1f8 (0x1001fa4)
  returns the car at grid place p: the slot whose `+0xac` is p. Car 0 has
  no slot, so it is at no grid place. Who calls +0x1f8 and where car 0
  then stands were not traced.
- **Drawn (I):** nothing hides a network-controlled car; car 0 is
  probably drawn where the setup left it and never moves (no samples).
  It still has `+0x45b` (player-controlled) from 0xb0957c; whether the
  touch controls act on a network-controlled car was not traced. **Test
  item.**
- **HUD (not traced):** `HudMinimap` binds a member function taking an
  int (functor vtable 0x1e9e928, built at 0xf5296c), probably the car to
  centre on; whether that follows `game+0x54f0` was not followed. The
  car helper 0xc2bef0 ("is the camera car": `car+0x49c` ==
  `game+0x54f0`) exists; the remote-sample path 0xc2be98 uses it to pick
  the interpolation mode for the camera car when `[GOT 0x1f6d808]+0x91`
  is set. Lap counter and position: not traced. **Test item.**
- **`game+0x1ba4` (T, meaning I):** set by the camera mode's +0x218
  (0xb307b0). Read only by two game event handlers, 0xb013b4 (event
  0x73, through jump table 0x10aff08) and 0xb01484 (0x10b2e58,
  0x13b8b68): when set, both return before calling 0xaff4f0, which sets
  `game+0x1b6e` = 1 and more. I: 0xaff4f0 is the pause, so the flag
  means **"this device can't pause"**, not "hide car 0".
- **12 writer:** sends nothing without an own slot (§13.1, T).

### 13.4 The camera choice and `+0x6cc` (T, except where marked)

- **`car+0x6cc`** is written only by `SetNetworkControlled` (0xc2d734).
  In OMP a connected remote driver's car has it **off**: race setup
  0xb0a658 passes 0 in mode 24, and OMP +0x200 sets it from the slot's
  "disconnected" byte `+0x7e`. It is set for a car with no live driver:
  - `GAME_PLAYER_LEFT` (0xbaffec → 0xbade68 → 0xbadfd0);
  - a disconnected slot;
  - a car with no slot (S's car 0, unused cars).

  Same finding as [omp-contact.md](omp-contact.md) "Step 2".
  online-multiplayer.md "Three flags on each race car" calls 0xbadfd0 the
  lobby reader; it is the player-left path.
- **The camera screen (`P2PMultiplayerCameraInGameScreen`, vtable
  0x1e4ae90)** overrides only its destructors and slot +0xa8 (0xb30ee0),
  the per-frame update (the same slot as `RaceCompleteScreen`'s update).
  It has **no touch or key handler** of its own. Each frame it:
  1. rebuilds the rows from the used slots (0x12e6828);
  2. marks the row whose car is `game+0x54f0` (`IMG_ROW_CAMERA`,
     0xb31400);
  3. picks a candidate: a row's car with `+0x6cc` off and no `+0x7d`
     (0xb31404..0xb31448);
  4. if the followed car's row is left, disconnected or network-controlled
     (`[sp+0x38]`, 0xb31268..0xb31284) and a candidate exists, it sets
     `game+0x54f0` to the candidate and rebinds (0xb315d0..0xb31624).

  So the "row choice" is an **automatic fallback** off dead cars. §4's
  "row tap" was wrong.
- **Who changes the camera on purpose:** the Control Centre's
  `OBSERVER_COMMAND` (0xb2f52c, LAN only) and the ESportsCamera launch
  mode's key handler 0x9fb890 (launch mode 13 only). Neither exists in
  an OMP setup without more patching. A spectator that can switch cars
  needs a new input (a patch), or relies on the fallback and the start
  value `game+0x54f0` = 1.
- **The two `+0x6cc` skips explained:**
  - 0x9fb890 (key handler) refuses a car with no live driver (0x9fbabc),
    the same rule as the screen's fallback;
  - 0xb20dc8 (`game_RenderMultipleScenes` lambda) sets `game+0x54f0` per
    view and skips the camera setup for a network-controlled car or a
    car with no view index (`car+0x714` = -1). Split-screen views
    belong to local cars only.

  **Binding the camera to a connected remote car is safe as far as the
  code shows** (EA's camera device does exactly that in LAN). Quality of
  the follow camera on 12 samples stays a test item (§5).

### 13.5 New blocker: the camera mode uses `game+0x54d0` (T)

`game+0x54d0` is the LAN comm, null in every start (§12.1). The camera
mode uses it without a null check:

| Site | Function | Use |
|---|---|---|
| 0xb3069c | +0x130 0xb30674 (race start) | 0x9fc708(LAN comm, `mode+0x390`): adds the mode as a `P2PEvents::Listener` / `NetGameEvents::Listener`. Reads `comm+0x138` (0x9fc750) or `comm+0x2e8` (0x9fc834): **crash** |
| 0xb30808 | +0x240 0xb307d8 (called from the OMP update when +0x238 is false) | `[comm+0x2c8]` (observer status table, lookup 0xbaa4b0): **crash** when the room has players |
| 0xb309bc | +0x210 0xb30984 (race end) | 0x9fd140 (remove listener; reads `comm+0x138`): crash |
| 0xb30494, 0xb304ec, 0xb30540, 0xb30598, 0xb305f8, 0xb30654 | the destructors and their thunks | 0x9fd140: crash when the mode is freed |

The inherited LAN layer (0xb2f78c, 0xb2f7b8, 0xb2f98c, 0xb2fc3c,
0xb301c0) has no `game+0x54d0` use (searched 0xb2f000..0xb32fff, T).

**Options (design, I; no patch proposed):**
1. Reuse the camera mode and bypass the 9 sites: skip the listener calls,
   and make +0x240 return true (no observer table: "nobody holds the
   start"). Patch sites listed above; not checked against
   `tables/lib-patch-sites.csv`.
2. Keep the plain OMP mode and add only what the spectator needs: no
   reset (0xbb2518), `game+0x54f0` set to a driver's car at race start, a
   per-frame fallback like 0xb31404..0xb31624, and no pause. This avoids
   the LAN pointer but loses the camera screen's leaderboard, which has
   no layout in the shipped phone data anyway (§12.5).

### 13.6 What MP has to send S (follows from 13.1–13.2, I)

- A roster (6 and 8) with every driver's slot, `+0x88` = 1, a local slot
  index that is no slot, and players = used slots.
- `LOBBY_START_RACE` at the same time as the drivers (S's StartMatch
  callback refuses a race already loading).
- Every relayed driver message, as in §7. S sends nothing useful in the
  race (no 9/10/12/14); MP can drop what it sends.

### 13.7 Not traced

- When create-mode runs relative to the StartMatch reply (laps 3 after a
  reset).
- Who calls the race mode's +0x200 and +0x1f8; where car 0 stands.
- Whether touch input drives a network-controlled car 0 with `+0x45b`
  set.
- The HUD's car (lap counter, position, minimap).
- What starts the race-end timer `mode+0x2a0`.
- The OMP code's reaction to S's mirrored MP state changes (0xbafb1c,
  0xf7cf88).
- Whether S can matchmake again without a FinishedMatch reply.

## 14. Which RR3 version shipped the eSports screen layouts? (research, 2026-12-09)

Question from Tom (#1612): can we get EA's camera / spectator layouts
(`ESportsCameraInGameScreen` and the others in §12.5) from an older RR3?
**Method:** names from the lib's strings; archived Android data zips,
APKs and iOS IPAs on the Internet Archive, read by their zip central
directory over HTTP Range (only the directory and the matching files were
downloaded); a web search for the events. Nothing run in game.

### Short answer

- **No public RR3 release we could check ships any of them.** Not in the
  Android data of 2.3.0 to 8.6.0 (every release on the IA, 69 versions)
  or 14.0.1, not in any Android APK 2.3.0 to 8.6.0, not in the iOS IPAs
  5.1.0, 8.1.0, 10.8.2 and 13.0.6.
- **The code came first and stayed:** eSports menus from 5.1.0 (February
  2017), the camera race mode and its screen from **5.4.0 (July 2017)**,
  the month of the Formula E New York eRace that EA streamed "live through
  Real Racing TV" from purpose-built rig versions of the game. The
  manufacturer demo arrived in 6.0.0, `demo_settings_ea_play.xml` in
  6.4.0, McLaren Shadow Project in 7.0.0. All of it is still in 14.0.1.
- **The layouts went only into the event builds**, as far as the
  archives show. Their `demo_modes/esports_demo`, `esports_leaderboard`
  and `manufacturer_demo` data folders aren't in any public data either.
  The only demo content that ships is the Apple TV demo
  (`gui/processed/appletv_demo/AppleTV_Demo_PartyPlay.gui`) and the
  Porsche demo's **art** (`porsche_build` atlases, download list
  `apk/res/asset_list_porsche_demo.txt` since 4.4.1). The Porsche demo's
  `ManufacturerDemo_*` layouts are not there either.
- **For #1612:** nothing to fetch. Option 2 (§13.5, plain OMP mode, no
  camera screen) loses nothing that could be had. A leaderboard on S
  would have to be our own layout.

### 14.1 Names the lib loads (develified 14.0.1)

§12.5's list is complete for layouts. The strings add three data files:
`demo_settings_ea_play.xml`, `demo_settings_mclaren_shadow_project.xml`
(class `McLarenShadowProjectDemo`, `McLarenShadowProjectMainMenu`) and
`/esports_configuration.txt`. Also `ESportsBroadcastDiscoveryWidget`,
`EsportsCarSelectMenu`, `ESportsControlCentreMenu`, and the
`AllowESports{Blimp,Dash,Heli,Pedestal,Roof,Track}Cam` switches.
A layout named `X.xml` in the lib is `gui/processed/X.gui` in the data.

### 14.2 When each part entered the lib (T, strings of `armeabi-v7a/libRealRacing3.so`)

| Version | Date (IA item) | lib md5 | New |
|---|---|---|---|
| 5.0.0 / 5.0.5 | Dec 2016 / Jan 2017 | `86ea4505d7041368cbc47b10a317013c` / `3e487b0d0be8f8725ac3bb09e3e0a083` | none |
| 5.1.0 | Feb 2017 | `13c5fc1dae31b8e922581220344bb797` | `ESportsMainMenu`, `ESportsLeaderboardMenu`, `LoadingScreen_ESportsDemo`, `BackButtonLayout_ESports_iOS`; `demo_modes/esports_demo`, `esports_leaderboard`, `porsche_demo` |
| 5.2.0 | Apr 2017 | `3bf07aea739f77fa9d996e604ee23ae8` | `P2PMultiplayerModeLANCamera`, `ESportsResultScreen`, `LeaderboardRow_ESports`, `BackButtonLayout_ESports` |
| 5.3.1 | Jun 2017 | `9dffa4c5d01bfafa7f9185d944718e25` | (same names as 5.2.0) |
| **5.4.0** | **Jul 2017** | `f4619ea5d48dfabbd0b92c5f66016bfc` | **`ESportsCameraInGameScreen`, `ESportsCameraMainMenu`, `P2PMultiplayerCameraInGameScreen`, `LoadingScreen_Camera`**, the `_Practice` result screen and rows |
| 6.0.0 | Dec 2017 | `0d5129c5ad198190c512b6f3e59b17eb` | `ManufacturerDemo_*` (10 layouts), `demo_settings_porsche.xml` |
| 6.4.0 | Jul 2018 | `ad72df43e2545d4349351c41c1c9696f` | `demo_settings_ea_play.xml` |
| 7.0.0 | Nov 2018 | `a002acc7b89d776e696572d2dd8aadde` | McLaren Shadow Project demo, `demo_settings_mclaren_shadow_project.xml` |

Also checked, same as their neighbours: 4.2.0, 4.4.1 (none); 5.5.0,
5.6.0, 6.2.0, 7.3.0, 7.6.0, 8.6.0 (arm64), 14.0.1 (all present). Dates
are the IA items' dates, not EA's release dates.

### 14.3 What was searched

| Source (Internet Archive item) | What | Result |
|---|---|---|
| `Real_Racing_3_version_archive` (one phone's `com.ea.games.r3_row.zip` per version) | data 2.3.0 … 8.6.0 (69 versions, all listed), 14.0.1; APKs 2.3.0 … 8.6.0 | no eSports, ManufacturerDemo, `LoadingScreen_Camera`, `demo_settings_*` or `demo_modes/` file in any of them |
| `real-racing-3-8.6.0-android-archive` | 8.6.0 Mali data (29,896 entries, 2,182 `gui/processed`) and APK | none; arm64 lib has all the names |
| `Real_Racing_3_5.1.0_ios_7.0`, `Real_Racing_3_8.1.0_ios_8.0`, `Real_Racing_3_10.8.2_ios_9.0`, `real-racing-3-13-0-6` | iOS IPAs (bundled data under `Payload/RealRacing3.app/res/`) | none (only `appletv_demo` and the 2021 eSports LTS content) |
| `com.ea.games.r3_row`, `new-folder_20260714` | full 14.x data dumps (44,754 / 44,820 entries) | none |
| `real-racing-3_2018_620` (the v6.2.0 item of `game/gui/omp-2018/`) | inner data zips are deflated inside the outer zip, so they can't be range-read; not needed: the same version is in the version archive above | — |
| `rr-3-armageddon-v-*` (1.1.7 … 14.0.1, incl. 9.x–13.x) | a `.7z` inside each zip: can't be listed without downloading ~4 GB per version | not checked |

Matches that are **not** the screens: the 2021 eSports LTS and quest
content (`esport_ferrari_488_gt3`, `f1_esports_2021_ttc`,
`ferrari_esports_2021_ttc`, `rd_f1_esports_2021`, the F1 Academy car),
the same as Tom found on his phone.

Not checked: Android data 9.x–13.x (only in the Armageddon 7z items; the
iOS 10.8.2 and 13.0.6 bundles cover that range and have none), EA's
event or kiosk builds themselves (none found on the IA or the web).

Web: EA's 2017 Formula E announcement says Firemonkeys "specifically
developed builds of Real Racing 3" for the eVillage simulator rigs, and
the New York eRace (15–16 July 2017) was broadcast live in game through
Real Racing TV. That matches 5.4.0 and is the likely home of the camera
layouts.

### 14.4 Verdict

The camera screen layouts are not recoverable from public archives. If
#1612 ever wants a leaderboard or car picker on S, it is a new PRR
layout (as `PRR_OMPLeagueCard` was for #961), built to the frame names
`P2PMultiplayerCameraInGameScreen` looks up (§12.5) only if option 1 is
chosen; with option 2 it is free-form.

## 15. The change-camera button on S (research, 2026-12-09)

Open questions 14 and 15 of #1612: is the in-race change-camera button
shown on S, where is its press handled, and how can a press on S move to
the next car with a live driver while the drivers' phones stay unchanged.
**Method:** static reading of the same develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) and the decrypted `InGameScreen.gui`
(`game/gui/InGameScreen.gui`, `tools/rr3_nct.py`). **Nothing tested in
game.** T = traced, I = inferred. `game` = the global game object
(`[GOT 0x1f6d5d8]`, the one holding `+0x54f0`).

### Short answer

- **The button is `BTN_CAMERA` (id 20009) in `InGameScreen`**, the HUD
  every race uses, not in `OnlineMultiplayerInGameScreen` (that layout
  holds only the OMP overlays: player list, disconnect and timeout
  messages). Its press is handled in `InGameScreen`'s event handler
  0xdf61cc, case 20009 at **0xdf64b8** (T).
- **It already acts on the followed car.** The press cycles the view of
  the camera of car `game+0x54f0`, not car 0 (T). On S it would change
  views on the car S follows.
- **`GuiEvent_ChangeCamera` is a dead end.** Its vtable (0x1eb9368) and
  those of the other in-race `GuiEvent_*` classes have no reference in
  code, GOT or data; nothing builds the event (T for the search, I that
  it is dead). Its handler 0x10e9550 cycles **car 0's** camera.
- **Shown on S (I, high confidence):** nothing that shows or hides the
  button reads car 0, the local car, `+0x6cc`, network control or the
  own slot. It is hidden only by a device-wide flag (big-screen/TV
  display mode, I), at race end, and by a HUD toggle event (T for the
  code paths).
- **TV cams don't replace the button.** With `Allow Cams In Race`
  (`game+0x1add`) the button's view cycle gets one more stop, view 7
  (TV, the director). The TV cams switch shots by themselves only while
  the camera is in view 7 (T for the list, I for the director).
- **Hook:** one branch at 0xdf64b8 to a cave. On S (OMP race and no own
  slot) the press picks the next car after `game+0x54f0` with `+0x6cc`
  clear, writes `game+0x54f0` and rebinds that car's camera in the same
  view, as EA's camera screen did (0xb315f0..0xb31624). Drivers take the
  original path. About 40 instructions (~160 bytes).

### 15.1 Where the press is handled (T)

- **Layout** (`InGameScreen.gui`, decrypted): `BTN_PAUSE` 20007,
  **`BTN_CAMERA` 20009** (top right, image `IMG_CAMERA` 20020,
  `hud/hud_change_camera.png`), `BTN_REAR_VIEW` 20011,
  `BTN_CONTROL_METHOD1..3` 20023..20025, `BTN_ERS`, and the replay bar
  (`BTN_REPLAY_CHANGE_CAMERA`, `BTN_REPLAY_CHANGE_CAR`, ...).
- **Handler:** `InGameScreen` vtable 0x1e747f8 (GOT 0x1f71e68, typeinfo
  `12InGameScreen`), slot 87 = 0xdf61cc `(this, type, component)`. It
  casts the component to a button, needs type 1, and switches on the
  component id `[comp+0x34]`. Registers at the switch: `x19` = this,
  `x20` = game, `x22` = `&game` (GOT 0x1f6d5d8), `x23` = `game+0x10c78`,
  `x24` = `game+0x54f0`.
- **Case 20009 (0xdf64b8..0xdf68fc):**
  1. `this+0x30c` = 10000, `game+0x10c98` = 0x1fe0 (timers);
  2. `cam = 0xc27fd8(car[game+0x54f0])` (cars at `[game+0x5508]`,
     stride 0xaa0; camera getter `car+0x448`);
  3. `0x1344830(cam, game, 1, mode == 13)`: next view. It rebuilds the
     view lists (0x133c9a4) and picks the next entry (0x134091c);
  4. race mode `game+0x10c78` == 13: the same for every car
     (`game+0x10c84` cars); otherwise `game+0x10cc0` = the new view (the
     saved preferred view), `this+0x310` = the shown view;
  5. `0xdf5fe0(this, 0x1fe0)`: the HUD buttons back to full alpha; a
     timer (`this+0x304`) then fades them to a faint alpha (32) in the
     update 0xdf4db0.
- **Other callers of the view cycle 0x1344830:** 0xb10b64 (a key/game
  event path that also uses `game+0x10c78`), 0x1345084, and the dead
  `GuiEvent_ChangeCamera` 0x10e9550.
- **The replay bar's `BTN_REPLAY_CHANGE_CAR`** (same handler, jump table
  0x4d7b9c, case 0xdf669c) is EA's own "next car": it copies the
  camera's state, sets `game+0x54f0` = `(old + 1) mod n + 1` with n from
  the replay object `[game+0x10d88]` vfunc +0x18, and copies the state
  into the new car's camera. Replay only: the bar is in `REPLAY_FRAME`.

### 15.2 What the camera follows (T, except where marked)

- About 190 code sites read `game+0x54f0` and index the car array with
  it each time: the main render (0xb18ac0), HUD code (0xe6c378), the TV
  rigs (0xc2bef0 "is the camera car"). None keeps its own copy that we
  found (I: not every site read). So writing `game+0x54f0` moves what is
  drawn and what the HUD follows from the next frame on.
- **Rebind** as EA's camera screen does it (0xb315f0..0xb31624):
  `game+0x54f0` = i; `cam = 0xc27fd8(car i)`; `0x133ac7c(cam, view,
  game)` (sets `cam+0x634` and the view's set-up); `0x133b3ac(cam,
  game)` (applies the view, e.g. which car parts to draw for cockpit and
  bonnet views). EA passes view 1 (cockpit); keeping the old camera's
  `+0x634` keeps the viewer's choice, view 7 included.
- **Not traced:** whether the old car keeps a cockpit-view draw state
  after the camera leaves it (test item).

### 15.3 Is the button shown on S? (Q14)

`InGameScreen` caches its buttons in its constructor (0xdf4008, loop
0xdf4280 over the id tables 0x4d7c14 / 0x4d7c30): `this+0x290` pause,
**`+0x298` camera**, `+0x2a0` rear view, `+0x2a8..0x2b8` control
methods, `+0x2c0` ERS; images `+0x2c8` pause, **`+0x2d0` camera**,
`+0x2d8` rear view.

| What | Effect on the camera button | Depends on car 0 / own slot? |
|---|---|---|
| 0xdf4bd0 `(this, show)` | shown when `show` and not 0x12bb5c4(); rear view also hidden by `this+0x329` | no (T) |
| 0x12bb5c4 | the byte `[GOT 0x1f78e88]` (set by 0x12acf08, 0x12b35cc), used with the 1920x1080 "3DSceneScale" set-up: a device display mode (I: big screen / TV) | no (T) |
| ctor 0xdf42ec | image hidden when that flag or the bytes `0x1fb3852` / `0x1fb3853` are set (I: global HUD-off flags, writers not traced) | no (T) |
| `NetEventListener_PresetCup` 0xff76d0 (OMP) | `show(1)` and `game+0x1b20` = 0, `game+0x10c98` = 0 | no (T) |
| 0xb03aac, 0xb04678 | a game event that toggles a byte and calls `show(byte)` (I: HUD on/off toggle) | no (T) |
| 0xf311ac, 0xf32814, 0xf3627c, 0xf3c6c8, 0xf335d0 | `show(0)`: race end / results | no (T) |
| `settings+0x8c/+0x8e` (hud-radar.md) | not read in these paths | (T for these paths) |

- **I:** S gets the same `InGameScreen` as a driver (game+0x11558, built
  for every race), and the PresetCup listener that shows the buttons
  runs on S because S joins through matchmaking. Nothing in these paths
  asks whether the phone drives. Not traced: whether the OMP overlay
  (`OnlineMultiplayerInGameScreen`) covers the top-right corner on S.
- **Touch:** the handler acts on the press alone; it does not check the
  control method or the local car (T).

### 15.4 TV cams and the button (Q4, T except where marked)

- The view lists are rebuilt on every press (0x133c9a4, called first by
  0x134091c): a race list (`[GOT 0x1f79250]`) and a replay list
  (`[GOT 0x1f79258]`), chosen by `game+0x1ada` (replay playback).
- With `game+0x1add` set, view **7** (TV) is appended to the race list
  (0x133d8f8..0x133d930), and other reads of `+0x1add` in the builder add
  more entries (view 28 at 0x133e618 in the replay list; the rest not
  followed).
- So with TV cams on, the button still exists and still cycles views:
  ... → the player views → **7 (TV)** → the first view. The director only
  runs while the followed car's camera is in view 7 (I, from §4).
- Race mode 13 (`game+0x10c78`; which mode that is was not checked)
  builds a list with only view 7 when `[[GOT 0x1f6d648]]+0x429` is set
  (T for the list).
- **Design consequence:** if the press on S switches cars and never
  views, S stays in the view its first camera had. The hook should put
  S's camera in view 7 at race start (option 2 step 5 already sets
  `+0x1add`) and keep the view on every switch: decided, option a (15.6).

### 15.5 Hook design (I: design, not written)

Site **0xdf64b8** (`mov w8, #0x2710`, first instruction of case 20009)
→ `b cave`. In the cave (callee-saved registers from the handler as
listed in 15.1):

```
    ldr  w8, [x23]              ; race mode game+0x10c78
    cmp  w8, #0x18              ; OMP (24)?
    b.ne orig
    ldr  x8, [x20, #0x54c0]     ; online comm
    cbz  x8, orig
    ldr  x0, [x8, #0x188]       ; mp
    cbz  x0, orig
    bl   0x12e64f0              ; own slot
    cbnz x0, orig               ; a driver: unchanged
    ; S: from cur = [x24], try cur+1 .. cur+n-1 mod n (n = [game+0x10c84],
    ;    the car count the mode-13 loop uses: I),
    ;    skip car 0 and any car with ldrb [car+0x6cc] != 0
    ;    none found -> b 0xdf6900 (ignore the press)
    ; v = [cam(cur)+0x634]
    ; str i, [x24]; cam = 0xc27fd8(car i)
    ; 0x133ac7c(cam, v, game); 0x133b3ac(cam, game)
    ; 0xdf5fe0(x19, 0x1fe0)     ; keep the HUD buttons visible
    b    0xdf6900               ; the handler's epilogue
orig:
    mov  w8, #0x2710
    b    0xdf64bc
```

- **S test:** OMP mode and no own slot (`0x12e64f0` returns null when
  the local index is -1). The same signal as the create-mode hook; no
  new flag. A driver's phone, and every non-OMP race, takes `orig`.
- **Next car:** `+0x6cc` is a byte (0x9fbab8 reads it with `ldrb`). S's
  car 0 and unused cars have it set (§13.4), so they are skipped. EA's
  fallback also skips a slot with `+0x7d` (left); `GAME_PLAYER_LEFT`
  also sets `+0x6cc`, so `+0x6cc` alone is enough for v1 (I).
- **Nothing else to refresh** that we found: the render, HUD and TV rigs
  read `game+0x54f0` each time (15.2). `game+0x10cc0` (saved view) is
  left alone on S.
- **Patch sites** (`tools/rr3_patch_sites.py find`, 2026-12-09):
  0xdf64b8..0xdf64bb **free**; the whole handler 0xdf61cc..0xdf6930,
  the dead `GuiEvent_ChangeCamera` handler 0x10e9550..0x10e9644 and the
  view cycle 0x1344830..0x1344a60 are free too.
- **Cave** (`caves --kind code`): this part needs about 40 instructions
  (~160 bytes). Free now: 320 bytes at 0x987ec0, 208 at 0x1151bf4, 188
  at 0xfeea50, the rest ≤ 24. Option 2's other parts (start car, TV
  view at start, the per-frame fallback of ~30 instructions, no pause)
  need about as much again, so route C as a whole is tight: the patch
  session should plan one cave per part or find a new one.

### 15.6 Open points and test items

- **View on S (decided, Tom 2026-12-09: option a):** the race-start
  hook puts S's camera in view 7 (with `+0x1add`) so the TV cams run,
  and every car switch keeps the view. A press on S never cycles views.
  (Option b, cycling views when only one live car is left, was not
  chosen.)
- **First in-game test** (one build with the button part alone, on S):
  1. the camera button is visible on S's race screen and the overlay
     does not cover it;
  2. a press moves to the next driver; the HUD (position, lap, minimap)
     follows the new car or stays on car 0 (§13.3);
  3. the view stays (view 7 if set at start) and the old car is drawn
     normally after the camera leaves it (cockpit draw state);
  4. a driver's press still only changes views (control);
  5. a car whose driver left is skipped.
- Not traced: the writers of the HUD-off bytes `0x1fb3852/3` and of the
  display-mode byte; `0x1345084` and 0xb10b64 (other view-cycle callers);
  the `+0x1add` entries beyond view 7.
