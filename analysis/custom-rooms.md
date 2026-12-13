# Custom rooms and scheduled sessions: what the servers can do, what needs the lib (research, 2026-11-25)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Asked by Tom (2026-11-25): "work on the possibility to open custom rooms,
or scheduled sessions, server or client side". Two goals:

- **custom rooms**, opened by players or admins: their own track, car or
  class, laps, private or public;
- **scheduled sessions**: rooms that open at a set time, with everyone
  starting together.

Sources: #629 and [omp-scheduled-events.md](omp-scheduled-events.md)
(scheduled events), #427 (invites), #469 / #689 (Race Selector P2P),
#961 (leagues), #1072 and [mp-invites.md](mp-invites.md) (invites),
`rr3_cc_server.py` v6.59 and `rr3_mp_server.py` v0.39 on `main` (live:
CC v6.54, MP v0.39), plus a static read of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump`) for §4. **Nothing
here was tested in game.** Design options: #1109.

## 1. What a room is made of, and who decides each part

| Part | Who decides today | Server-side handle |
|---|---|---|
| Who is in the room | MP: public rooms by (kind, event, league); private rooms by room id and pass key (48 / 39); selector rooms by their event | MP can make any room itself and choose who it admits |
| **Track and laps** | CC's **StartMatch (10626)** reply, by server time and the room's league (`league_races`, v6.45) | **Already per room:** `start_match_reply` looks up the room's member set in MP's selector-rooms file and uses that room's track and laps (`OMP_SELECTOR.room_for`, v5.60). A custom-rooms file works the same way |
| **Car list on car select** | The phone, from the **10536 schedule** it last synced: one car group per league (fields 4/5/6), picked by `mp+0x120` (#961) | Only through 10536, which the phone re-syncs at game start, at the end of the window CC sends (fields 3/44), or about every 20 min. Not per room, not instantly |
| Which cars are allowed in | MP v0.39 checks invitees' cars against the room's `cars` (`--invites`); public rooms only check the car exists | MP can refuse a wrong car (47) in any room it makes |
| When the race starts | MP sends the roster (`lock`): when full (private), or at `--min-players` / `--fill-time` (public) | Any rule MP likes: at a clock time, when the host presses Start on the site, at N players |
| Rated or not, results | CC, by the member set (selector rooms are skipped, v5.98) | CC can mark a custom room unrated or tag it |
| Car contact, liveries | CC's StartMatch fields 6 and 9 | Per room, the same way as track and laps |

## 2. How a player gets into a room the server made

| Way | Builds | Tested |
|---|---|---|
| **Invite link** `rr3://MultiplayerInvite/<ip>:<port>:<room>:<key>:<event>:<n>`. The link carries no host and the lib checks no friendship (#629 research §4). MP can make the room with no host 48. | All Android builds. From the site: **Join via Chrome** (`intent://`) | Via Chrome: **yes** (2026-11-09) |
| Same link, **Join (in game)** in the game's browser | b53+ (`browser-rr3@v1`) | No (#492) |
| Same link in a **news popup** (10748), VIEW CONTENT | b59+ (`rrtv-link@v1`); only at game start | No (#918) |
| **MP 41** `INVITE_TO_GAME`: the phone joins with no popup (mp-invites §5) | All | No. Reaches only a phone that has a game-server connection open (§4.3) |
| **Race Now pooling**: during an event window, MP sends Race Now joins to the event pool (#629 B1) | All | No |
| **Race Selector P2P**: same track and laps meet (§3) | `selector-p2p@v2` b53+, v3 b56+ | v2 not confirmed in game |

On **iPhone**, every server-side part works the same (OMP works on
iPhones, i03), but:

- the site's `intent://` Join is Android-only; on Safari there is only the
  plain `rr3://` link, and whether the IPA registers the `rr3` scheme is
  not checked;
- iPhones get no asset updates, so they have EA's `onlinemp.dat` groups
  only, never our `PRR_` groups (CC's `ios_cars` / `ios_leagues`)
  (written before i15: since 2026-11-28 i15 gets the iOS asset set and
  Android's groups, CC v6.73, [multiplayer.md](../docs/multiplayer.md));
- `rr3_ios_selector_p2p.py` v1.1 exists (v3) but has never been tested on
  an iPhone, and `rrtv-link` iOS is static only.

## 3. Race Selector P2P: the client-side custom room that already exists

- The phone picks **track and laps** in the Debug Race Selector (P2P mode)
  and sends them in its join's event: `-1000 - 4096 × track - 16 × laps`
  (`selector-p2p@v2`/`v3`). MP puts phones with the same event in one
  room; CC answers StartMatch with that track and laps
  (docs/selector-p2p.md).
- The race uses the player's **current car** (the selector start
  `0x9f5634` needs one), so there is **no class limit** and nothing the
  server can steer except refusing a car.
- The Debug Race Selector is in the trimmed public menu (confirmed b18,
  docs/debug-menu.md).
- **No privacy:** anyone who picks the same track and laps at that moment
  joins. #1072 C1 proposed a server-only fix: a "party" on the site whose
  members' selector joins MP keeps apart for N minutes.

## 4. The three open lib questions (static, 2026-11-25)

### 4.1 Does a phone that joined by link wait in the lobby, or time out?

It waits exactly like a Race Now phone.

- Both invite entries put the phone in OMP state **1** (`omp+0x4cc`):
  - the host after 48: `0xf76544 bl 0xf76bf8`, then `0xf76548 str w20 (1)`;
  - the friend's Confirm: `0xf7a194 bl 0xf76bf8`, then `0xf7a198 str w20 (1)`.
- `0xf76bf8` sets state 2 and clears the timer `omp+0x6a0`
  (`0xf76c40..0xf76c50`); the callers then overwrite the state with 1.
  Race Now reaches state 1 through `0xf7a86c` (`0xf7a8c4`), which clears
  the timer too.
- State 1 in the frame update (`0xf7c4b0..0xf7c4e8`): while connected
  (`0xbb4404`), `+0x6a0 += dt`; it times out only when
  `OMP_MatchmakingTimeoutMS` (`+0x6c4`) is ≥ 1 and reached.
- So with no cached server variable, a link-joined phone **waits forever**,
  as for Race Now (omp-scheduled-events §1). An event can open its room
  long before the start.
- The invite paths skip the 30 s state-2 connect timeout (they never stay
  in state 2). After the roster (state 3), StartMatch still has to answer
  within 30 s.

### 4.2 Which car does a Race Selector P2P race use, and can players reach it?

From the existing notes (no new read): the player's current car
(selector-p2p-details §2, debug-menu.md "Race Selector car key"), and the
selector is in every trimmed public menu (§3).

### 4.3 When is the OMP listener registered (needed for MP's 41)?

**At game init, not when the OMP screens open.**

- The listener (`NetEventListener_PresetCup`, vtable address point
  `0x1ea3bd8`, constructor `0xff4998`, 0xf0 bytes) is created once in an
  init function: `0xcd3310..0xcd332c`, stored at `[game+0x10500]+0xf0`,
  with the network object `[game+0x54c8]` at `listener+0x18`.
- Right after, `0xcd3330 bl 0xcd3efc` registers it: when the override
  flag `0xbb13b0` is 0 (normal play), `0xcd3efc` adds `[obj+0xf0]` to the
  network object's listener vector `[+0x2f8..+0x300]` unless it is
  already there (`0xcd3f98..0xcd3fc4`).
- `0xcd3efc` is also called from `0xf737e0` (the OMP manager, on a
  connection change, after `0xbb4410`) and `0xa6cb14`. No removal was
  found in this read (not searched exhaustively).
- **What limits 41 is the connection, not the listener.** A phone has a
  game-server connection only from matchmaking until it leaves the room
  (MP forgets a silent phone after 30 s). So 41 can pull in a phone that
  is in matchmaking, in a lobby, or just finished a race, not a phone in
  the garage or career. A phone in a public lobby that gets 41 is moved
  (untested; mp-invites §5 risks).

## 5. What this means for custom rooms

**Server only (every build, iPhones included):**

- track, laps, car contact, liveries, rated or not: per room, through
  StartMatch, exactly as selector rooms already work;
- private or public: an MP-made room joined by link (site, popup) or by
  Race Now pooling;
- start rule: any, set by MP; the lobby waits as long as needed (§4.1);
- class: only a group the phones already have, and only through 10536:
  - **scheduled sessions:** fine. CC serves the event's group for the
    event window and sends the window edge so phones re-sync (#477
    specials);
  - **rooms made on the spot:** the phone shows the class of its last
    10536 sync. Players must restart the game (or wait for a re-sync) to
    see a new class. MP's car check (v0.39) can refuse wrong cars;
  - a new group needs an `onlinemp.dat` asset update and a week's wait,
    Android only. iPhones need an EA group (before i15; see above).

**Client side (needs a build):**

- a real in-game "create room" screen: no such UI exists in 14.0.1; new
  screens in the lib are heavy;
- a "room code" in Race Selector P2P (a debug menu setting folded into the
  selector event) would make private selector rooms without the site;
- a lib way to get a class per room instantly (a re-sync of 10536 on
  joining, or a car list taken from the room) is not traced and would be
  the largest patch.

## Not traced

- Whether any phone has `OMP_MatchmakingTimeoutMS` in its cached
  `vars.dat` (check: debug menu `server_variables`).
- What a phone does on 41 while in a public lobby or a race.
- Grid spots per track and 9+ player payouts (omp-scheduled-events §2).
- Whether the IPA registers `rr3`, and what iOS does with a
  `rr3://MultiplayerInvite` link while the game runs (#918).
- ~~What triggers a 10536 re-sync~~: answered in §7.

## 6. A ROOMS tab on the OMP screen (static, 2026-11-25)

Asked by Tom (2026-11-25): a third tab next to ONLINE EVENT and
LEADERBOARD, to browse open and upcoming rooms in game. Develified lib,
static only; layouts from `game/gui/omp-2018/phone-14.0.1/` (decrypted).

### How today's two tabs work

- **Layout:** `online_multiplayer/OnlineMultiplayerTopBarButton.xml`
  (root 740 × 418). `FRAME_HEADER` (top 8.4 %) holds two half-width tabs,
  each a `GuiButton` with OFF / DOWN / DISABLED looks
  (`tab_but_dwn_lhs/rhs.png`, `tab_but_up_lhs/rhs.png`), a label and an
  icon:
  - `MAIN_BTN` (id 1529892844 = 0x5b304fec), `GAMETEXT_OMP_ONLINE_EVENT`;
  - `LEADERBOARD_BTN` (1529892854 = 0x5b304ff6), `GAMETEXT_LEADERBOARD_CAPS`.

  `CONTENT_FRAME` (1529296510) fills the rest (740 × 385).
- **Code:** class `OnlineMultiplayerDetailsCard`
  (`OnlineMultiplayerDetailsCard.cpp`).
  - The top bar object (0x270 bytes, ctor 0xa9a560) loads the tab layout
    at **0xa9a5c4** (string 0x40d5f1).
  - Setup 0xa9adc0..0xa9aee0:
    - the two tab buttons are found by id into `this+0x298` / `+0x2a0`;
    - **two panels** are made (0x240-byte components, 0x10ba7ec) and
      loaded from layout files into `+0x270` (the card,
      `OnlineMultiplayerLandingCardActive.xml`; our league card swaps it
      at 0xa9aec4) and `+0x278` (`OnlineMultiplayerLandingCard_LeaderboardScreen.xml`);
    - both are added to the content frame.
- **Tap handler 0xa9b4dc** (tap = event 1, button id at `+0x34`, compare
  tree). The selected tab is in `this+0x260` (1 event, 2 leaderboard).
  - **Event tab (0xa9b754):** state 1, card shown, leaderboard hidden
    (0x10bd714), event button disabled and leaderboard button enabled
    (0x10bd978; the selected tab is the disabled one, which shows the
    "up" look).
  - **Leaderboard tab (0xa9b710):** the reverse, then 0xa9b868 (the
    leaderboard's own refresh).
  - Re-tapping the selected tab logs "OMP Details attempting to re-set
    the current state."
  - The same handler serves the card's buttons (invite 0x5c527279 →
    0xa9b5c8, RRTV video 0x5b2c91d8, …).

### What a third tab needs

1. **Layout (game data):** our own copy of the tab bar,
   `PRR_OMPTopBar`, with three tabs at a third of the width, plus a
   rooms panel layout `PRR_OMPRooms`.
   - Not an edit of EA's file: a build without the patch would show a dead
     third tab.
   - The tab art has only left and right ends; the middle tab can reuse
     either, or EA's 2018 `bot_tab_but_up/dwn` (both 28 × 37, in the 2018
     atlas we already ship).
   - Shipped by `--asset-update`, like the league card. **Android only:**
     iPhones get no game-data updates.
2. **Lib (setup):**
   - 0xa9a5c4: load `PRR_OMPTopBar`, falling back to EA's file when the
     data is missing (the league card's v2 fallback pattern);
   - after 0xa9aec4: make a third panel from `PRR_OMPRooms`, add it to the
     content frame, and find the third button.
   - The card object has no free field known for the two new pointers. A
     cave global is enough (one OMP screen at a time). The object size is
     not traced.
3. **Lib (taps):**
   - a new branch for the ROOMS id: state 3, rooms panel shown, the other
     two hidden, button states set;
   - the two existing branches (0xa9b710, 0xa9b754) must also hide the
     rooms panel and re-enable the ROOMS button;
   - one more branch per JOIN button id.
4. **Room list on the phone (the open part):**
   - No message the phone reads carries a list of rooms.
   - The nearest precedent is `omp-leaguecard@v6`: CC v6.48 sends the
     league titles as one string in **10536 field 18** ("C|B|A"), and the
     lib splits it. A rooms list could come the same way: a 10536 string
     field, with name, track, laps, class, start time (unix) and room per
     row.
   - The lib would count down from the start time itself (like the card's
     timer).
   - **Staleness:** 10536 comes at game start and about every 20 min, so
     new rooms and player counts can lag. Whether the tab can ask for a
     10536 re-sync is **not traced**.
5. **Join from a row:**
   - The tap hands the room's `rr3://MultiplayerInvite/…` link to the
     game's own deep-link path inside the game (0xcd8768 → 0x10ab9c4 →
     0x14c7a7c, case 13 → 0xf790ac). `browser-rr3@v1` and `rrtv-link@v2`
     use the same path.
   - It shows the normal CONFIRM popup, then car select and the lobby.
     There's no new join code.
   - `rrtv-link@v1` handed `rr3://` to the system instead and crashed
     (b61-stable, #918); the in-game path avoids that.

### A cheaper variant: the tab opens the site

The ROOMS tap opens the PRR site's Rooms page in the game's browser,
instead of a native panel. That means items 1–3 without the rooms panel,
and no item 4: the list is always live. Join (in game) is the `rr3://`
link through `browser-rr3@v1` (b53+, untested in game, #492). The browser
call is the one the debug menu's Web Browser › PRR Website uses (not
re-traced here).

### Patch sites

Checked with `tools/rr3_patch_sites.py find`:
- 0xa9a5c4, 0xa9ae9c, 0xa9b5a8, 0xa9b710 and 0xa9b754 are free;
- 0xa9aeb4..0xa9aec8 and 0xa9b574 are `omp-leaguecard@v6`'s.

The tab belongs in `rr3_omp_leaguecard.py` (a new version) and
`rr3_omp_leaguecard_data.py`, so that one tool owns the card's tap tree.
Caves: from `rr3_patch_sites.py caves` at design time.

### Not traced

- ~~The `OnlineMultiplayerDetailsCard` object's size (free fields for the
  new pointers)~~: 0x440 bytes, no free field (§9.4).
- ~~How to ask for a 10536 re-sync from the tab~~: §7 (`SyncData(sched, 1)`, 0xf753d4).
- ~~Which other string fields of 10536 are free (field 18 is taken by
  `omp-leaguecard@v6`)~~: none; the rooms go after the titles in field 18 (§9.1).
- ~~The in-game browser call for the cheap variant~~: `0x1cbcb14(&url,
  &title)`, as `prr-login`; used by `omp-leaguecard@v7`
  (`docs/details/omp-league-card-lib-details.md`, v7).

## 7. What triggers a 10536 schedule sync (static, 2026-11-25)

Asked for #1109 (option B, players pick a pre-made car group): CC can
switch a member's 10536 group the moment they join a room on the site,
but car select shows the group from the phone's **last** 10536 sync
(`mp+0x120` picks among fields 4/5/6; [mp-invites.md](mp-invites.md) §6).
So: what makes the phone sync, and does the invite CONFIRM path sync
before car select? Develified lib (md5 `0e8cc145…`), `llvm-objdump`,
static only. **Nothing here was tested in game.**

### 7.1 The request: `OnlineMultiplayerSchedule::SyncData` 0xf753d4

`SyncData(sched, bool force)`. `sched` is the OMP schedule object
`[[GOT 0x1f6dac0]]` (the same object as `omp` in mp-invites §6: car lists
`+0xb8/+0xd0/+0xe8`, state `+0x4cc`).

| Field | Meaning |
|---|---|
| `+0x1c8` | request in flight (getter 0xf753bc); cleared by the reply handler 0xf7570c, or after 61 s |
| `+0x1cc` | schedule status (getter 0xf75230): 0 none, 1 maintenance, 2/3 errors, **4 synced**; set by the reply handler |
| `+0x1d0` | `time()` of the last request |
| `+0x3e1` | when set, SyncData never sends (writer not traced) |

The rule (0xf75404..0xf755dc):
- in flight and not `force` → nothing;
- synced (4) and the window is still open (`+0x100 + +0x26c` ≥ server
  time, 0x14163f4) → send only if `force` or more than **1200 s** since
  the last request;
- synced but the window has closed → status = 0, send;
- not synced → send if `force` or more than 1200 s.

The request is built at once (`new` 0x50, type 10536 / 4977, vtable
`[GOT 0x1f73c40]`) and handed to the Cloudcell connection in the same call
(0xf7555c..0xf75588). **`force` sends even while a request is in flight.**

### 7.2 Every caller

| Site | force | What it is |
|---|---|---|
| **0xa9fd60** | 1 | `OnlineMultiplayer_SyncingScreen` constructor (0xa9fc84). Built by the OMP card for its state 2 |
| 0xa9fde4, 0xa9fff8 | 1 | the same Syncing screen: retry (0xa9fdc8) and a tap on button 0x5b2af2cb while it shows the failure (state 2) |
| **0xa99ecc** | 0 | `FrontEnd2::OnlineMultiplayerCard` vtable slot 21 (0xa99eb4, `+0xa8`), its per-frame **OnUpdate** (called from the GUI update walk 0x10bd9ec, only for a visible component) |
| 0xf72848 | 1 | `bind(&OnlineMultiplayerSchedule::…, this, _1, _2)` (0xf72844), added in the schedule's constructor (0xf72634..0xf726a0) to an `Event<uint,uint>` of `CC_Helpers::Manager` (`[game+0x10500]`, ctor 0xcd1014). 0xcd5c8c fires it when a Cloudcell id at `manager+0xc8` changes from one **non-zero** value to another (old, new): an account change, not game start. Which id it is was inferred, not traced |
| 0x149b198 | 1 | car select, OMP Race press (0x149ade0, state `+0x2d0` = 3): when the day changed (field 43, `sched+0x8c`, 0xf81eb8) it syncs and shows `OmpDayChanged` instead of racing |
| 0xe4e5c0 | 1 | debug menu **OMP › Force Schedule Sync** (std::function at `0x1e7da78`, made at 0xe2e9a0) |
| 0xf81e44 | 1 | the same button in the OMP debug panel (0xf812e8, "Force Schedule Sync") |
| 0xf71160 ctor | — | a second 10536 request built by a debug test (0x12e326c, "OnlineMultiplayerScheduleSync to %s"); not a player path |

No other reference: no relocation points at 0xf753d4, and the only other
`mov #10536` sites are string bytes.

### 7.3 The OMP card drives the syncs

`FrontEnd2::OnlineMultiplayerCard` (ctor 0xa99b6c, vtable `0x1e35550`,
`+0x248` = sched) shows one sub-card per state (switch 0xa99bd4, table
0x4b09a7). Its state (0xa99de8):
- 4 when the special block (`sched+0x1d8`) is open, else
- **2 (Syncing screen, forced sync) when the card is new** (`+0x240` = 0),
- else from the status: 0 → 2, 1 → 7, 2 → 5, 3 → 6, synced → 3 (the
  details card, ctor 0xa9ab34), or 1 when the week id (`sched+0x70`) has
  changed since the card last saw it.

So:
1. **Building the card forces a sync.** The card is built by
   `EventMapScreen` when it lays out its OnlineMultiplayer page
   (0xdacc2c, layout `EventMapScreen_event_page_OnlineMultiplayer.xml`),
   from the page refresh 0xdac56c, which OnEnter (0xdb8148, slot `+0x210`)
   and 0xdb8c90 call. That is the "sync at the menu / at game start" seen
   in captures.
2. **The "1200 s timer" is the card's OnUpdate.** It calls
   `SyncData(sched, 0)` every frame while the card is visible and updated.
   It sends when 1200 s have passed or the window has closed. **A phone
   that isn't showing the event map doesn't re-sync on any timer.**
3. **The window edge (fields 3/44) works the same way:** OnUpdate sees the
   window closed, sets status 0 and sends; the card then goes to state 2,
   whose Syncing screen forces a second request.

**Not settled: whether the card is rebuilt each time the player opens the
event map.** `EventMapScreen` is made once at startup (0x14c6808), and the
OMP page is only made while `+0x300` is null, which only the constructor
(0xdabeb8) sets. OnEnter reloads `EventMapScreen.xml`, which removes the
screen's children (0x10a2cac → 0x10bb4d8), but nothing found resets
`+0x300`. Static reading leans to **"built once per game session"**.
In-game check: open the event map twice within 20 min and look for a
second 10536 in CC's log.

### 7.4 The invite CONFIRM path doesn't sync

- The invite handler **0xf790ac** (deep link `rr3://MultiplayerInvite`,
  from 0x14c2e20; also 0xf78f60) shows the CONFIRM popup. It returns early
  while `CarSelectScreen` is the current screen (0xf79418..0xf79448).
- **Confirm 0xf79e38 → 0xf7a194 `bl 0xf76bf8`** and the host's
  **0xf76198 → 0xf76544** go straight to 0xf76bf8. That function reads
  `mp+0x120` (0xf76e18) and copies the car list from `+0xb8/+0xd0/+0xe8`
  while status = 4.
- None of these, nor 0xf76bf8, calls SyncData (§7.2 is the complete
  list). The only sync near car select is the day-change one (0x149b198),
  which happens on the Race press, after the list is copied, and cancels
  that race.

So **an invite or room link uses the car lists from the phone's last
sync.** (b62 adds a forced sync when the popup opens, `omp-league@v3`:
§7.5.1.)

### 7.5 What this means for pre-made car groups (#1109 option B)

**Server only (no build):**
- **Restart the game** after joining on the site: the start sync carries
  the new group. Works on every build, iPhones included (EA groups only before i15).
- **Open the event map, if the card is rebuilt (§7.3, untested):** the
  card's Syncing screen would force a sync on each visit. If it's built
  once per session, opening OMP does nothing new within 20 min.
- **Short windows:** CC could serve members with a pending room a window
  that ends in about a minute (fields 3/44). A phone **on the event map**
  then re-syncs when the window ends. That doesn't help a phone in the
  garage, and the card flashes "Syncing" every time. Not recommended.
- **Guard in every case:** MP's car check (v0.39) refuses a car outside the
  room's group with 47, so a stale list gives a clear refusal, not a wrong
  race.

**Lib (needs a build; design only, no tool):** force a sync when the
invite popup opens, so the reply is in before the player taps CONFIRM.

| Item | Design |
|---|---|
| Hook | **0xf790e8** `adrp x8, 0x1f6d000` (in 0xf790ac, after x0..x2 are saved in x19..x21; x30 is saved by the prologue) → `bl cave` |
| Cave (9 instructions, 36 bytes) | `stp x29, x30, [sp, #-16]!` · `adrp x8, 0x1f6d000` · `ldr x8, [x8, #0xac0]` · `ldr x0, [x8]` · `mov w1, #1` · `bl 0xf753d4` · `ldp x29, x30, [sp], #16` · `adrp x8, 0x1f6d000` (the moved instruction) · `ret` |
| Registers | SyncData keeps x19..x23; the handler needs only x8 (recomputed) after the hook |
| Patch site | 0xf790e8..0xf790eb: **free** (`rr3_patch_sites.py find`). Also free: 0xf79e38, 0xf7a194, 0xf76bf8, 0xf753d4..0xf755e0, 0xa99de8..0xa99f03. 0xf76e18 is `omp-league@v2`'s |
| Cave | free code space today (`rr3_patch_sites.py caves`): 0x11517a4 (672 B), 0x9876c4 (460 B) or 0x1b4ff08 (56 B); choose at patch time |
| Owner | `rr3_omp_league.py` (next version) or a new small tool; it fits next to `omp-league`, which already owns the car-list league |

**Limits of the lib option:**
- **No real wait.** The reply must arrive before the player taps CONFIRM;
  that's normally well under a second against the popup's reading time,
  but it isn't guaranteed. A true wait (holding CONFIRM while
  `sched+0x1c8` is set) would need a retry or timer in the popup: a much
  larger patch. MP's 47 covers the rare miss.
- **Extra syncs:** one 10536 per link opened, harmless for CC.
- **Missing `PRR_` group:** a group the phone doesn't have makes the reply
  invalid (status 3) or crashes the card (#383 test 3). CC must serve only
  groups that phone has (asset version; iPhones before i15: EA groups only).
- **The league must match too:** with `omp-league@v2`, 0xf76e18 picks the
  list from `sched+0x1a8` (field 32). CC should put the room's group in
  the list field 32 points to, and set field 32 to that league.
- **Android only** until an iOS port.

### 7.5.1 ROOMS › JOIN shows the league's cars first (b62, 2026-12-10)

Players on b62-stable (CC v7.33, MP v0.67): a room of F1 (or any group)
first offers this week's league cars (GT4 for league 1); after 2–4
rejoins it shows the room's group. A league car picked there gets MP's 47
("taken out: car N is not in the custom room's car group G"), which the
phone shows as "room full": 36 of 40 refusals on 2026-12-10 (#1227).
Develified lib (md5 `0e8cc145…`) plus the b62 patch sources, static;
CC and MP from their sources. The `cc.log` / `mp.log` lines are as quoted
in #1227 (the logs aren't in the repo).

**§7.4 corrected for b62.** §7.4 is the develified lib. b62 has
`omp-league@v3`, so the path is:
1. ROOMS tab (`omp-leaguecard@v9` `rooms_show`): `SyncData(omp, 1)`;
   the rows show the last list at once and redraw when the reply lands.
   JOIN can be tapped before that reply; it doesn't matter (step 3 is
   later).
2. JOIN (`join_tap`): only `0xf78bcc(text, link)`. **Nothing reaches a
   server**: no 10536, no 10548, no MP message.
3. `0xf790ac`, at 0xf790e8 (`omp-league@v3`): `SyncData(omp, 1)` again,
   then the CONFIRM popup. This is the last sync before car select. Its
   reply normally lands while the popup is read; if not, step 1's lists
   are used. No wait (§7.5).
4. CONFIRM → 0xf79e38 → 0xf76bf8: copies the car lists of the last reply
   (status 4), sends 10548, opens car select (state 4); the phone then
   joins MP (39).
5. In car select (state 4) nothing syncs: Race (0x149ade0) goes to
   0x149aecc / 0xf79c8c; the day-change sync 0x149b198 is only on the
   Race Now branch (state 3). Checked by disassembly.

So the phone does sync twice before car select, but **CC can't know the
room at either sync** for a public room made by someone else. `follow()`
serves a group only when MP holds the member in the room, after their
site Join (queued, incl. their own room), or for a private room listing
them. The member reaches MP only at step 4's 39, after the copy. CC reads
no room from the 10536 request. Result: their league's list, on every
first JOIN. CC's own comment on `follow()` already says so
("A public room joined from the ROOMS tab can't be known in advance"); the
"pick X first" hint that covered it was dropped for group rooms (v7.19).

**Why a rejoin can work.** For a public room of someone else, the only way
in is `follow()`'s first branch: a 10536 sent **while MP holds the member
in that room's open room**. The next sync is the next JOIN's step 1/3.
MP drops a member at once on a 47 or an Abort (`forget()` → `leave()`;
the live file is written on the next tick). So the group comes only if
the earlier connection is still seated at that sync. Untested candidates:
- backing out of car select (without picking a car) doesn't send an
  Abort at once, so the old connection stays until MP's idle drop (30 s
  default, "silent for 60 s" on the box) or "a new connection from the
  same address"; a quick re-JOIN's sync then sees it. 2–4 tries would be
  players who picked a car (47, out at once) or waited too long;
- the player did a site Join or restarted in between (queued branch).
Not settled from the quoted lines: the "group … served" lines of 47586
and 52858 come from the queued branch (own room / site Join), and 47544's
from private rooms, not from a held member. **Check with MP v0.67's log:**
for each first good car pick, the CC line `custom room X: group G served`
should fall between MP's `joined` and `left: <why>` of the attempt before;
`why` tells which candidate it is. Not traced: what car select's Back
sends on the invite path.

**Also seen: `follow()` took the newest queued Join** (52858 joining his
own room was served `p-32588`'s F1 2020 group). Fixed separately in CC
v7.34 (PR #1649); not analysed here.

**Server-only options (no build).** None makes the first JOIN of someone
else's public room right; what they can do:

| Option | Fixes | Breaks / costs | Untested |
|---|---|---|---|
| A. **Recent seat**: after a 47, keep serving the room MP last seated the member in. **Mostly done in CC v7.34 (#1649, on main, not deployed at writing)**: kept until the room ends or a newer site Join. Gap: CC sees a seat only if a request reads the live file between MP's seat and its 47 (#1651) | The second JOIN shows the group (now 2–4) | Race Now until that room starts or ends gets the room's group (MP v0.51 refuses a public car outside the league: one more 47) | In game; that the step-3 reply lands before CONFIRM |
| B. **Site Join first**: ROOMS › OPEN SITE › Join (queued), back to the tab | First JOIN right: step 1 and 3 already serve the group (queued) | Two screens more | The whole path on b62 |
| C. **Guess the room**: when a member's panel has open rooms that all share one group, serve it at every 10536 | First JOIN right when the guess holds | The phone's Race Now and normal OMP get that group while such rooms are open (one open public room is the usual case: nearly every player); MP refuses their public cars | Everything; not recommended |
| D. **Guess on a quick second sync** (ROOMS tab + popup come seconds apart): C only for a 10536 within ~30 s of the member's last one | Narrower than C | Fragile: other forced syncs (Syncing screen, retries) also come close; the reply after a JOIN on another room is wrong | Timing on real phones |
| E. **MP doesn't take out a wrong car** | Nothing: car select's list stays the league's; the car is refused at the start instead (`custom_start`) | Later, less clear refusal | No MP message is known that sends the phone back to car select |
| F. **Text**: the row or popup says "back out and JOIN again if other cars show" (popup text = name + start part, ≤ 55 per part) | Players stop picking league cars | Words only; reliable only with A | Fit in 55 characters |

**Next:** deploy v7.34, then test as in #1651 (JOIN, league car, 47, JOIN again → group). Close #1651's gap. Players: back out and JOIN again when other cars show (F, guides).

The short-window idea of §7.5 doesn't help here: it moves the sync, but
CC still doesn't know the room at it. On b62 the popup sync already
covers the cases CC does know (queued, private).

### 7.6 iPhone

The i09 binary has the same strings (`OMP|Force Schedule Sync`,
`OnlineMultiplayer_SyncingScreen.xml`, `OmpDayChanged`,
`EventMapScreen_event_page_OnlineMultiplayer.xml`), so the same design is
there. `ios/tables/ios-symbols.csv` doesn't name the OMP functions;
**addresses not traced.**

### 7.7 Not traced

- Whether the OMP card is rebuilt on each visit to the event map (§7.3);
  an in-game check settles it.
- The writer of `sched+0x3e1` (the "never sync" flag).
- Which Cloudcell id `CC_Helpers::Manager+0xc8` holds (inferred: the
  member or account id).
- Whether a popup over the event map pauses the card's OnUpdate.
- The iOS addresses.

## 8. A room popup without a restart (static, 2026-11-26)

Asked by Tom (2026-11-26, #1109: "I want b62 with the full capabilities,
research 3"). A player on the ROOMS tab joins a room fully in game. Join
on the page queues the room popup (CC v6.64), the browser closes, the
popup shows, VIEW CONTENT leads to CONFIRM and then the lobby. Today the
queued popup shows only at the next game start. Develified lib (md5
`0e8cc145…`), `llvm-objdump`, static only. **Nothing here was tested in
game.**

**Result:** feasible for b62 with one small new lib hook plus the
logged-in opener, a CC change and a site change. The hook needs no
thread trick: it polls the browser's "open" byte from the game thread.

### 8.1 What sends 10748: `RequestNews(news, force)` 0x118c6ec

`news` = `[[GOT 0x1f6dab8]]`, the news room manager (reply reader
0x118c94c, through 0x118c8c0, which then notifies the manager's
listeners).

| Field | Meaning |
|---|---|
| `+0xd0` | request in flight; cleared by the reply |
| `+0xd1` | the last reply had a body (set by the reader at 0x118c988) |
| `+0xd4` | server time of the last request |

The rule (0x118c6ec..0x118c7d4), with `d` = now − `+0xd4`:
- skip when the byte behind 0x12acf1c (`[0x1f78e88]`) is set, or the
  server variable **`RRTV_Enabled`** is below 1 (0x9a2530, default 1; CC
  doesn't send it);
- not forced: send only when nothing is in flight and `d` > **900 s**;
- forced: when nothing is in flight and the last reply was empty
  (`+0xd1` = 0), it sends at once. **After a good reply, force behaves
  like no force (900 s)**. An in-flight request older than 61 s is
  dropped and sent again.

The request goes straight to the Cloudcell connection (core
`[GOT 0x1f6d5d0]` vfunc +0x18, then its vfunc +0x10 with 10748 / 5646 and
a callback bound to `news`), like `SyncData` for 10536. It isn't batched
until the next start.

**Every caller:**

| Site | force | What |
|---|---|---|
| **0x14c06d8** | 1 | `MainMenuManager` vtable slot at 0x1edd028 (0x14c0338): the front-end entry. This is the start-sync 10748. It also runs a stored deep link (0x14c12e0). If the slot also runs after a race (not traced), a phone re-entering the front end more than 900 s after its last 10748 asks again |
| 0xa63e88 | 0 | an RRTV component (0xa63e50; vtable slot 0x1f6e500, news at `+0x278`): only while the manager has no data (`+0xd1` = 0) and nothing is in flight |
| **0xa69f40** | 0 | EA's debug item 133 **"RRTV\|Force sync"** (label 0x49517e, member table 0x1e78b70 + 133·16): `str wzr, [news, #0xd4]` then `b 0x118c6ec`, a complete "fetch news now" |

There is no timer and no screen event. Clearing `+0xd4` first is what
makes a sync go out at once.

### 8.2 When a received popup shows: any front-end frame, once per session

**The check runs every frame.** `MainMenuManager::Update` (0x14c4370,
vtable slot 0x1edd090; game thread) calls **0x9e2104**(helper, owner, …)
at 0x14c495c when:
- 0x1400a8c(…, 0) is false, and 0xccd360("MainMenuManager", 0) is false;
- 0x13a20b0(`[GOT 0x1f6d818]`) is true;
- the current screen (0x14a1e08) is **not** `TrophyUnlockScreen`
  (`mgr+0xe80`) or `FrontEndAwardScreen` (`[mgr+0x1240]`).

`owner` = `[mgr+0x7fd8]`, helper = `[owner+0x1e8]`. The same object is
reached as 0x10ab9a8() (`game+0x478`) by EA's reset at 0xa69f58
(inferred to be the same object).

**In 0x9e2104** (0x9e2364..0x9e2394), the popup is tried only when all
of these hold:
- `[owner+4]` = 20 (inferred: tutorial done);
- the helper's byte `+0x22` is 0. It is set at 0x9e2314 when 0x9e2104
  shows its own once-a-day popup (0x9e2790 / 0x9e250c, behind the
  player-level check 0x9adc3c), and then news popups stop for the rest of
  the session;
- `[GOT 0x1f6d658]` is null (0x9e212c, not traced);
- **`EventMapScreen+0x260` = 1** (`mgr+0x2ab0`; EventMapScreen is
  `mgr+0x2850`). This is the GuiScreen state: 0 made, 2 entering, 1
  entered (0x10a2b30..0x10a2bf0). Nothing sets it back, so it means "the
  event map was entered once", not "the event map is current";
- the helper's byte **`+0x20`** (the latch) is 0.

Then **0xaba788**(news, owner) queues the first popup item whose id isn't
in the seen list. It marks the id seen (0x118e1fc), builds a
`RealRacingTvItemHighlightPopup` (0x4a0 bytes) and queues it (0x150a8c4).
It returns 1, which sets the latch. It does nothing while 0x150a7d0() is
false or 0xf95024 finds something (neither traced).

**So:**
- A popup that arrives mid-session **shows at once, on almost any
  front-end screen** (the OMP screen included), as long as no news popup
  has shown this session.
- **The latch is the real "only at start":** after one popup it stays 1
  until the game closes. Only EA's debug item 134 (0xa69f58 →
  0x9e38e0 `strb wzr, [x0, #0x20]`) and the helper's constructor clear it.
  0xa69f58 also calls 0x118eb88 on the news manager first (not traced;
  probably clears the seen ids), so a patch must not copy it whole.
- **One popup per session:** when CC sends several popup items at start
  (broadcast + invite + login code), only the first unseen one shows
  that session. The others stay unseen and show at a later start. This
  matches the "untested assumption" in `docs/news-broadcast.md`.

### 8.3 Hook point: poll the browser from `MainMenuManager::Update`

The browser is `cc::WebBrowserManager` (vtable 0x1f63740), reached as
core `[[GOT 0x1f6d5d0]]` vfunc +0x30, the object 0x1cbcb14 opens.
- **`+0x101` = open.** It is set to 1 on the calling thread while
  opening (0x1cba7a8 → 0x1cbabf8; game thread for 0x1cbcb14). It is
  cleared by close (vtable +0x50 = **0x1cba39c**), which dismisses the
  view, then runs the on-close `std::function` at `+0xa0`.
- Close comes from `close://` in `LoadShouldStartCallback`, which runs
  on **Android's UI thread**. Java's own close button has no JNI
  callback in the lib, so it probably goes through `close://` too (dex
  not read). A hook in close, or in the on-close functor, would
  therefore run game code on the UI thread: the suspected #492 crash.
  **Rejected.**
- **Chosen:** a per-frame poll on the game thread. `MainMenuManager::Update`
  runs every frame in the front end, the OMP screen included (it walks
  `[mgr+0x8068]`'s GUI at 0x14c43c0). Reading the byte from another
  thread is a benign race.

**Patch spec: new tool `rr3_news_poll.py`, `news-poll@v1`** (a new
small tool, so `rrtv-link` and the league card stay as they are)

| Item | Design |
|---|---|
| Hook | **0x14c43c4** `ldr w8, [x20, #0x38]` → `bl 0x987e38`. Every caller-saved register is dead here (0x14c43c0 was a `bl`); x30 was saved by the prologue at 0x14c4374; live: x19 (dt), x20 (mgr), x21, x24, x25 |
| Flag | one byte at **0x1fc7b00** in the zero-filled tail of the last RW page (`.bss` ends 0x1fc7a99; 0 at load). `rr3_gearbox.py` uses 0x1fc7f10 / 0x1fc7fa0 in the same page. Data bytes aren't in `tables/`; the tool's doc must list it |
| Cave | **0x987e38** (456 B free in cave 0x9876c4, no `requires`; `rr3_patch_sites.py caves`). About 34 words. 0x1151a50 (672 B) is left for the ROOMS tab |
| Patch sites | 0x14c43c4..0x14c43c7: **free** (`rr3_patch_sites.py find`); nothing else in 0x14c4370..0x14c4c10 is used |

Cave (sketch; registers from the table above):

```
news_poll:  stp  x29, x30, [sp, #-16]!
            mov  x29, sp
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0x5d0] ; ldr x0, [x0]   // Cloudcell core
            cbz  x0, out
            ldr  x8, [x0] ; ldr x8, [x8, #0x30] ; blr x8               // WebBrowserManager
            cbz  x0, out
            ldrb w9, [x0, #0x101]                                     // browser open?
            adrp x10, 0x1fc7000 ; add x10, x10, #0xb00 ; ldrb w11, [x10]
            cbz  w9, closed
            mov  w11, #1 ; strb w11, [x10] ; b out                    // seen open
closed:     cbz  w11, out                                             // never open: nothing
            strb wzr, [x10]
            adrp x0, 0x1f6d000 ; ldr x0, [x0, #0xab8] ; ldr x0, [x0]   // news manager
            cbz  x0, latch
            str  wzr, [x0, #0xd4]                                     // as "RRTV|Force sync"
            mov  w1, #1 ; bl 0x118c6ec                                // RequestNews(news, force)
latch:      bl   0x10ab9a8 ; cbz x0, out
            ldr  x0, [x0, #0x1e8] ; cbz x0, out
            strb wzr, [x0, #0x20]                                     // popup latch off
out:        ldp  x29, x30, [sp], #16
            ldr  w8, [x20, #0x38]                                     // the replaced word
            ret
```

- **Every** in-game browser close triggers it, not only ROOMS: one extra
  10748 and a latch reset after PRR Website, PRR Friends / Login, etc.
  That is harmless, and it also serves the site's Invites card. No
  arming is needed at the tap, so the ROOMS tab code doesn't change for
  this.
- `force` = 1 with `+0xd4` = 0 sends in every case, even with a request
  in flight. `RRTV_Enabled` and the 0x12acf1c byte still gate it.
- The reply arrives while the player is still on the OMP screen. The next
  `Update` frame queues the popup (§8.2), on the OMP screen.

**Tests (`tools/tests/rr3_news_poll_test.py`, emulator):**
- run 0x14c43c4 → cave with stubs for the core, the browser,
  0x118c6ec and 0x10ab9a8:
  - open → byte 1, nothing called;
  - open then closed → one `RequestNews(news, 1)` with `+0xd4` = 0, and
    the latch cleared;
  - closed without open → nothing;
  - null core, browser, news or helper → no crash;
- w8 = `[x20+0x38]` on return, and x19..x29 and sp unchanged;
- `check` / `patch` / `--restore` byte for byte;
- `rr3_patch_sites.py update` + `check`.

**In-game checks (#259, on a build Tom asks for):**
1. Start the game and let the start popup show, so the latch is set.
2. Open PRR Website and close it: CC logs a second 10748 within a second.
3. Queue a room popup on the site (logged in), then close the browser:
   the popup shows on the OMP screen without a restart.
4. VIEW CONTENT → CONFIRM → lobby (see 8.5).
5. No crash, no stutter. Racing is unaffected (the hook is front end
   only).

### 8.4 Logged-in `/rooms`: a `next` for the login (lib + CC + site)

`prr-login@v4`'s `login` (0x1583904) always builds
`https://rr3-upload.example.org/prr/login?v=1&m=%u&c=%s`, and CC
redirects every good login to `/prr/` (`WEB_PREFIX`). It can't open a
path. The site already has the view: `index.html` address **`#rooms`**
shows the Rooms card alone. Smallest change:

- **CC (`/prr/login`, next version):** accept `next=rooms` (a fixed
  whitelist, nothing else) and redirect to `/prr/#rooms`, also for the
  "used code, already logged in" case. A refused login keeps
  `?login=failed`, plus `#rooms`.
- **Lib, `rr3_prr_login.py` v5** (its own slice 0x1583904..0x1583d04;
  the code ends at 0x1583c88, so 31 words are free):
  - a second format string `…&c=%s&next=rooms` (well under the 128-byte
    URL buffer);
  - a new entry `login_rooms`, built like `login_ext`: save x21, put a
    second marker in w21, `bl login`, restore x21;
  - in `login`, the `adr` of the format before `snprintf` becomes a `bl`
    to a 3-word picker that chooses by the marker.

  The other callers (debug entry, Settings) are unchanged.
- **ROOMS tab (`rr3_omp_leaguecard.py`; `omp-leaguecard@v7`, PR #1152, swap point `open_rooms` 0x1151ab0, called only from `rooms_tap`):**
  `bl login_rooms`. If the browser didn't open (`WebBrowserManager+0x101`
  still 0: no member id yet, or no `prr_secret.dat`), it falls back to
  0x1cbcb14(public `/rooms`). The tool then declares
  `REQUIRES = prr-login@v5`.
- **Site:** after a successful Join POST in the game's browser, go to
  `close://`. That closes the browser through EA's own path and starts
  §8.3. Without it, the player taps the browser's close button (same
  effect).

### 8.5 After the popup: VIEW CONTENT → CONFIRM on the OMP screen

`rrtv-link@v2` hands the link to the main-menu dispatcher 0x14c7a7c,
which **stores** the command and runs it (0x14c2198) only in some
states:
- right away when `game+0x1c0` ≠ 1;
- in the front end, it is deferred when 0xf97a1c finds an entry or
  `game+0x10c78` = 0x18;
- it is flagged for later (`mgr+0x80a8`) when `game+0x1b18` = 2;
- otherwise the game asks "leave event?"
  (`GAMETEXT_LAUNCH_URL_LEAVE_EVENT_*`).

The stored command is run by the front-end entry 0x14c0338 (0x14c12e0)
and by two screens that check `mgr+0x80a9`. **Whether CONFIRM shows on
the OMP screen right after VIEW CONTENT is not traced.** This is the
same open point as rrtv-link-details §5 ("runs once the news popup has
closed"). The in-game check 8.3 (4) settles it.
**Fallback if it waits:** `rrtv-link@v3` sends `rr3://MultiplayerInvite/…`
straight to the invite parser 0xf78bcc("", link) (EA's launch path,
0xcd8950 → 0xf78bcc → 0xf78c4c → 0xf790ac) instead of the dispatcher.
0xf790ac has its own gates (`game+0x1c0`, `+0x1b18`; mp-invites R2 notes).

### 8.6 CC and site changes this needs

- **Popup order:** after the latch reset, the first unseen item wins. CC
  must put the queued room or invite popup **first** in the 10748 items
  (§8.2: an older, unseen broadcast would otherwise show instead).
- **10748 mid-session is now normal:** CC's notes assume "10748 = game
  start":
  - `--news-refused`'s 10-minute limit;
  - invite popups getting a new id per 10748, so a pending invite pops
    again after any browser close;
  - the login-code popup.

  Check each against a second 10748 within seconds.
- `/prr/login` `next=rooms` (8.4) and the site's `close://` after Join.

**Done in CC v6.67 (server and site; untested in game):**
- **Order:** for `--news-poll-build` phones (default 62), rooms come first
  (the queued Join first), then invites, then the login code, then
  `--news`.
- **Re-offers:** a room or invite popup offered less than
  `--news-poll-hold-s` (120 s) ago keeps its id, so it doesn't pop up
  again at every browser close. A site Join after the offer gives it a new
  id at once.
- **Checked, unchanged:**
  - `--news-refused`: its broadcast ids are fixed, and extra 10748s from
    refused phones get 403.
  - The login code: sent once, at the next 10748.
- **Login and site:** `/prr/login` `next=rooms` leads to `/prr/#rooms`.
  The Join answer and `me/rooms` say `"close"`, and the site goes to
  `close://`.
- Details: `docs/details/custom-rooms-details.md` §4–5.

### 8.7 Cost and risks

- **Cost:**
  - lib: one hook word plus about 34 cave words (new tool and test);
  - `prr-login` v5: about 12 words in its slice and one changed word;
  - the ROOMS routine: about 8 words;
  - CC: login `next` and item order;
  - site: `close://` after Join.
- **Untested gates** that could still block the popup:
  - `+0x22` (a once-a-day popup earlier that session);
  - `[GOT 0x1f6d658]`;
  - 0x150a7d0 / 0xf95024;
  - `[owner+4]` = 20.

  All pass at game start today, so they should pass later in the same
  session.
- **VIEW CONTENT off the main menu** (8.5) is the biggest unknown; it has
  a fallback.
- **iPhone:** not traced. iPhones get no ROOMS tab (no game-data
  updates); the same poll would need an iOS port of
  `MainMenuManager::Update` and the news manager.

### 8.8 Not traced

- Whether `MainMenuManager` slot 0x1edd028 (0x14c0338) runs on every
  front-end entry (after races), which would make 10748 go out again
  after 900 s.
- 0x118eb88 (EA's reset before the latch: probably clears the seen ids).
- The meaning of `game+0x1c0`, `+0x1b18`, `+0x10c78` and 0xf97a1c for
  the stored-command run (8.5).
- Java's browser close button (dex).
- The gates in the "untested gates" item of 8.7.

## 9. A native room list in the ROOMS tab (static, 2026-11-27)

Asked for #1109 D1 (Tom, 2026-11-27: "make the room system not need a
restart, or at least not need the in-game browser"; design comment
7208325531, decision 7208487364). The ROOMS tab would show a third panel
with up to 5 rooms from CC, and a row's JOIN would open the game's own
invite popup. Develified lib (md5 `0e8cc145…`), `llvm-objdump`, static
only. **Nothing here was tested in game.**

**Result: feasible, no blocker found.** The list rides in 10536 field 18
after the league titles. The card already gets a callback when the reply
lands, and EA's invite parser can be called straight from the tap
handler. The code needs a new cave: the free space left in today's caves
(about 570 bytes) is too small for about 950 bytes of code and strings.
0xfedf4c (3148 bytes, unreferenced) is a candidate.

**Decided (Tom, 2026-11-27, #1109 comment 7209280091):**
- D1 goes ahead as specced: data v12, `omp-leaguecard@v9` and
  `--omp-rooms-build`.
- The cave 0xfedf4c may be added once the patch session's own scan finds
  nothing using it.
- The popup text is the room's name plus the start ("in 25 min" / "when
  full") if it fits; the patch session checks the length.
- The OPEN SITE button stays (v8's logged-in opener).

### 9.1 Data channel: 10536 field 18

- **10536 has only four strings:** fields 4, 5, 6 (the car groups) and 18
  (the titles, `omp-leaguecard@v6`). Every other field is a u32 (reader
  0xf711fc; CC's `schedule_reply`). **No string field is free.**
- **Length:** a string is a u32 length, then the bytes. 0x1cbdecc checks
  them against the message buffer (`+0x8` size) and nothing else. The
  reader copies them into a libc++ std::string (`new(len + 16)`,
  0xf71dbc). **The parser has no cap.** The transport's limit was not
  traced, so keep the field well under 1 KB.
- **Trailing bytes are ignored:** after field 44 (0xf71d54) the reader
  hands the record on (0xf721a4) and never checks what is left. A field 45
  would be dropped, though, because nothing reads past 44.
- **Validation:** the reply check 0xf75238 reads the version, the week and
  the tracks and car lists, not field 18. A longer field 18 can't make a
  reply invalid.
- **Old libs stay correct:** v6–v8's `rowtext` takes title n (part n−1)
  up to the next `|` or the end. So `C|B|A|<rooms…>` still gives "A" as
  league A's title on v6–v8. The race-start sponsorship read of field 18
  (0xf7f60c) is off since v6 (0xf7f650). Builds before v6 get `""` from CC
  as today.

**Proposed format (CC, builds at or above a new `--omp-rooms-build`,
Android only):**
```
C|B|A|name1|info1|players1|link1|name2|info2|players2|link2|…
```
- Parts 0–2 are the titles, as now. Room k (0–4) is parts 3+4k … 6+4k.
  Fewer rooms means fewer parts; none means "no open rooms".
- `name`: the room's name. `info`: CC writes it, for example `Spa - 3 laps
  - B - in 25 min` or `… - when full`. `players`: `3/8`. `link`: the room's
  `rr3://MultiplayerInvite/…` (`invite_link`, about 80 characters; at most
  127).
- **CC formats everything, start time included.** The card isn't redrawn
  on a timer (fills come only from redraws, 9.2), so a countdown in the lib
  would be no fresher than CC's text at the last sync. The list is fetched
  again on each ROOMS tap. Text is English, like the site.
- **CC's rules:** no `|` or NUL in a part (replace them); ASCII only until
  a non-ASCII name is checked in game; at most 55 characters per text part
  (the lib's buffer); public open and upcoming rooms, plus private ones only
  for their `members`; open rooms first, then by start; at most 5.
- **iPhones (`--omp-card-ios-build`):** titles only, no rooms. The i15 port
  of `rowtext` was not checked, and iPhones get no panel anyway.

### 9.2 Fresh list: the card already listens for the reply

- **The details card's constructor (0xa9ab34) registers two listeners**
  on the schedule (`x20` = sched, kept at `card+0x420`):
  - 0xa9ac14: `sched->vtable[+0x10](functor)`, where the functor's member
    pointer is `[0x1f6e9b0]` = **0xa9afdc**. Its id is kept at `+0x434`.
  - 0xa9ac78: the same on `sched+0x28` (a second Event), with
    `[0x1f6e9b8]` = 0xa9b050. Its id is kept at `+0x438`.

  The schedule object starts with an Event: vtable `[GOT 0x1f6d858]`, a
  listener list at `+0x8` (ctor 0xf723e0..0xf7241c), and the second Event
  at `+0x28`.
- **The reply handler 0xf7570c fires it.** After the status, the copy and
  the field 32–36 block, it walks the list at `sched+0x8` (0xf75870..0xf7589c)
  and calls each functor (`+0x30` → vtable `+0x30`). This happens for every
  reply, good or bad.
- **0xa9afdc** = "schedule synced". If status is 4 (0xf74560), it calls
  the card's draw **0xa9c7b0**, then 0xa9c290, 0xa9bd0c, 0xa9c668 and the
  top bar's 0xa9a1a0. The draw reaches **0xa9cac8**, which is already our
  hook (`bl fill`, v1–v8).
- **So no poll is needed.** If the rooms fill runs from the same hook,
  the rows refresh when the forced sync's reply lands. EA redraws the GUI
  from this callback, so it runs on the game thread (inferred).
- **No "Syncing" flash:** with status 4, the window open and `force`,
  `SyncData` sends and leaves the status at 4 (0xf755c0 → 0xf755d4 →
  0xf75498). The OMP card (0xa99de8) keeps state 3, so the details card
  isn't rebuilt. A failed reply (status 2 or 3) sends the card to its
  error state, as any failed sync does today.
- The request in flight (`sched+0x1c8`) isn't needed: the panel shows the
  last list at once and refreshes when the reply comes.

### 9.3 Join from the tap handler: 0xf78bcc(text, link)

The tap handler 0xa9b4dc runs on the game thread (GUI events).
- **0xf78bcc(text, link)** (two C strings) reads the OMP schedule
  `[[GOT 0x1f6dac0]]` itself. If it doesn't exist yet, it stores both
  strings for later (0x15da06c copies them); otherwise **0xf78c4c**(sched,
  text, link).
- **0xf78c4c:** `strncpy` the link into a 128-byte buffer, so **at most
  127 characters**. Then `strtok` "://" must give `rr3`, the next "/"
  token, upper-cased, must equal `MULTIPLAYERINVITE` (0x404ba3), and the
  rest is the parameters. Then **0xf790ac**(sched, text, params).
- **0xf790ac** (analytics `Multiplayer` / `Invite`, then the gates
  mp-invites lists). The ones that matter on the OMP screen:
  - `sched+0x3e1` set, or the OMP availability checks failing
    (0xcfea60(13), `[GOT 0x1f6dac8]` vfunc `+0x68`, `[GOT 0x1f6e540]`,
    0x12acf1c, 0xbb4404) with `game+0x1248` = 0 → dropped. These are the
    same for any invite.
  - `game+0x1c0` = 1 (in an event, inferred from §8.5's "leave event?"):
    stored or the race is left. **Not the case on the OMP screen.**
  - `CarSelectScreen` current with state 4 → dropped (0xf79414..0xf79448).
  - `game+0x1c0` = 3 and `sched+0x4cc` in 3..4 → dropped.
  - **A popup already showing** (0x150a7e8()`+0x140` ≠ 0) → dropped
    (0xf7946c).
  - The parameters must parse as `%[^:]:%u:%i:%i:%i:%i`, with the event's
    thousands digit = `sched+0x70` % 10, and so on (online-multiplayer
    "The working link and Confirm"). CC's room links already do.
- **Then the popup** (0xf79b38..0xf79bfc): if `text` is non-empty, popup
  0x150e920 with title `GAMETEXT_ONLINE_MULTIPLAYER_CAPS`, **`text` as the
  message** and the button `GAMETEXT_ACCEPT`. Its functor runs the
  invite's Confirm **0xf79e38** (join → 0xf76bf8 → car select → lobby). If
  `text` is NULL or `""`, it goes straight to 0xf79e38 with no popup, as
  the dispatcher's case 13 does (0x14c2e1c `mov x1, xzr`).
- **No main-menu deferral on this path.** The deferral of §8.5 lives in
  the dispatcher 0x14c7a7c, which this call skips. The popup is a normal
  popup over the current screen (the OMP screen). This also settles the
  §8.5 fallback (`rrtv-link@v3` = this call) statically. Not tested.
- `omp-league@v3`'s hook 0xf790e8 (a forced 10536 sync when the invite
  opens) still runs, so the car list is fresh before ACCEPT.

**What the call needs:** no object (0xf78bcc finds the schedule), two
NUL-terminated strings on the cave's stack (both are copied: the popup
copies the text, and the parsed invite is kept in the schedule at
`+0x588`, 0xf799b4), and a non-empty text to get the popup. Proposed
text: the row's `name`.

### 9.4 The third panel and where its pointers go

**The card object is 0x440 bytes, all used.** It is allocated at
0xa99d94 (`mov w0, #0x440`, `bl new`), the only call to the constructor
0xa9ab34. Its fields reach `+0x43f` (`+0x430`..`+0x43e`, 0xa9abe4..0xa9abec).

Known fields:

| Offset | What |
|---|---|
| `+0x240` | event listener (vtable at `[0x1f6e9a0]+0x210`); the `x2` of every layout load, so the layout's buttons tap into 0xa9b4dc |
| `+0x260` | tab state (1 event, 2 leaderboard) |
| `+0x268` | CONTENT_FRAME (the top bar's `+0x248`, 0xa9ade8) |
| `+0x270` / `+0x278` | card panel / leaderboard panel |
| `+0x298` / `+0x2a0` | MAIN_BTN / LEADERBOARD_BTN |
| `+0x2e0` | the top bar (0x270 bytes, ctor 0xa9a560) |
| `+0x420` | the OMP schedule; `+0x428` = 0x10ab9a8() |
| `+0x434` / `+0x438` | the two listener ids (9.2) |

**Proposal: grow the object to 0x450 and zero the new 16 bytes at
allocation.**
- `+0x440` = the rooms panel, `+0x448` = the ROOMS button.
- They must be zeroed in `new`, not in setup: the constructor skips setup
  when the top bar or CONTENT_FRAME is missing (0xa9adbc / 0xa9adf0
  `cbz`), and the fill hook still runs on every draw.
- `operator delete` doesn't take a size, so growing is safe.
- A cave global would also work (one OMP screen at a time), but a stale
  pointer survives a card rebuilt without setup. The object field dies
  with the card.

**Setup, as EA makes its two panels (0xa9ae7c..0xa9aef8):**
`p = new(0x240)`, then `0x10ba7ec(p, [GOT 0x1f6dd38])`, then
`0x106966c(p, "online_multiplayer/PRR_OMPRooms.xml", card+0x240)`. Then:
- **file missing** (p has no children, `+0x138` == `+0x140`, as `load_tab`
  checks): leave `+0x440` at 0, and ROOMS keeps opening the site (v8);
- **loaded:** `0x10ba764([card+0x268], p, -1)`, then `0x10bd714(p, 0)`
  (hidden), and `+0x440` = p.

Then `+0x448` = `card->vtable[+0x28](card, 1700000030, 0, 0)`, the find
by id that EA uses for MAIN_BTN at 0xa9ae1c. It finds PRR_ROOMS_BTN in
the top bar. Hook it at **0xa9aefc** (`ldr x0, [x19, #0x270]`, right after
the leaderboard is added). At that point x19 = card and x20 = card+0x240,
and every caller-saved register is dead. The cave ends with the moved
`ldr` and `ret`.

**Tabs (tap handler 0xa9b4dc):**
- **ROOMS** reaches `omp-leaguecard@v7`'s `rooms_tap` (0x1151a8c) through
  0xa9b5c4, since its id is above 0x5b304ff5.
  - v9: `bl open_rooms_login` (0x1151aa4) → `bl rooms_show`.
  - `rooms_show`: if `+0x440` is 0, it does v8's site path.
  - Else: state `+0x260` = 3; SetVisible (0x10bd714) `+0x270` 0, `+0x278`
    0, `+0x440` 1; SetEnabled (0x10bd978) `+0x298` 1, `+0x2a0` 1,
    `+0x448` 0 (if set; the selected tab is the disabled one); then
    `SyncData([card+0x420], 1)` (0xf753d4) and `rooms_fill` with the list
    the phone already has.
- **ONLINE EVENT** (0xa9b754..0xa9b78c, runs when the state ≠ 1, so also
  from 3): **0xa9b78c** `b 0xa9b83c` → `b rooms_off_ev`, which hides
  `+0x440`, enables `+0x448` (both if set), then `b 0xa9b83c`. x21 (the
  stack guard) is kept.
- **LEADERBOARD** (0xa9b710..0xa9b74c, when the state ≠ 2):
  **0xa9b748** `mov x0, x19` → `bl rooms_off_lb`, which does the same
  plus the moved `mov x0, x19`, then `ret` (into `bl 0xa9b868`).
- The constructor's start state (0xa9af78..0xa9afac: state 1, card shown)
  needs nothing more: setup leaves the panel hidden.

### 9.5 Rows, labels and JOIN ids

- **Labels:** SETTEXT 0x106a368(label, const std::string&) is null-safe
  and copies the string. Under it is 0x10d5f38 (label, …), the setter the
  brief names; SETTEXT is the wrapper `fill` uses. SHOW 0x106d1fc
  (null-safe) → SetVisible **0x10bd714** (bit 15 of `+0x208`). SetEnabled
  **0x10bd978** (bit 16, not null-safe, then vtable `+0x150`).
- **Find by name:** `root->vtable[+0x30](root, name, 0, 0)`. v1's main
  cave already has the helpers: `find` 0xfedb58 (root = x21), `mkname`
  0xfedb90 ('#' → digit), `settext` 0xfedbbc and `putu` 0xfedbf8. They
  use the caller's 0x100 frame at x29 (`+0x60` string, `+0x80` name
  buffer, `+0xc0` 56-byte text buffer), as `unlock` already does. The
  rooms fill reuses them with the same frame.
- **JOIN ids reach the handler:** the panel is loaded with `card+0x240`
  as its listener, as the card is. A tap gives event 1, `dynamic_cast`
  to the button type, then the id at `+0x34` (0xa9b534). Ids above
  0x5b304ff5 go 0xa9b598 → 0xa9b5c4 → `rooms_tap`. Its last word
  (0x1151aac, `b TAP_NAMES`) → `b join_tap`:
  - ids **1700000101..1700000105** = JOIN on row 1–5;
  - **1700000106** = a small "OPEN SITE" button (v8's `open_rooms_login`,
    for the full page and private details);
  - anything else → TAP_NAMES, as before.

  The ids 1700000001..1700000039 are taken by the card and the top bar
  (`rr3_omp_leaguecard_data.py`). Nothing else in the tree uses
  1700000100+.

### 9.6 Patch spec draft (for Tom's go; no code yet)

**Game data, `rr3_omp_leaguecard_data.py`, next free version** (v12 if PR
#1176 takes v11): a new file `online_multiplayer/PRR_OMPRooms.gui`.
- Root 740 × 385, the leaderboard panel's size.
- Five rows `ROOM_ROW_1..5`, each with labels `ROOM_NAME_n`, `ROOM_INFO_n`,
  `ROOM_PLAYERS_n` and a button `ROOM_JOIN_n` (id 1700000100 + n,
  label `GAMETEXT_JOIN` if the key exists, else literal `JOIN`, as #1176
  decides for ROOMS).
- A label `ROOMS_EMPTY` ("No open rooms") and a button `ROOMS_SITE`
  (id 1700000106).
- EA's 2018 art from the atlas we ship. The top bar and the card don't
  change.

**Lib, `rr3_omp_leaguecard.py` v9** (`omp-leaguecard@v9`; v8 stays as
`--version 8`; needs the same `REQUIRES = prr-login v5`):

| Site | Develified / v8 | v9 |
|---|---|---|
| 0xa99d94 | `mov w0, #0x440` | `mov w0, #0x450` |
| 0xa99d98 | `bl new` (0x1e17b40) | `bl new0`: `new`, then `stp xzr, xzr, [x0, #0x440]` |
| 0xa9aefc | `ldr x0, [x19, #0x270]` | `bl rooms_setup` (9.4; ends with the moved `ldr`) |
| 0xa9b748 | `mov x0, x19` | `bl rooms_off_lb` |
| 0xa9b78c | `b 0xa9b83c` | `b rooms_off_ev` |
| 0xa9cac8 | v1–v8 `bl fill` | `bl fill_rooms`: `bl fill`, keep w0, `rooms_fill`, return w0 |
| 0x1151aa4 | v8 `bl open_rooms_login` | `bl rooms_show` |
| 0x1151aac | `b TAP_NAMES` | `b join_tap` |

`rr3_patch_sites.py find`:
- 0xa99d94..0xa99d9c, 0xa9aefc, 0xa9b748, 0xa9b78c and 0xfedf4c..0xfeeb98
  are **free**;
- 0xa9cac8 and 0x1151aa4..0x1151ab0 are this tool's (v1–v8, v7–v8);
- 0xf78bcc..0xf78c4c is free, and in 0xf790ac only 0xf790e8 is used
  (`omp-league@v3`), but v9 writes neither.

New code (about 210 words and 100 bytes of strings, about 950 bytes in
all):

| Routine | What | Words |
|---|---|---|
| `new0` | 9.4 | 5 |
| `rooms_setup` | make, load, add and hide the panel; find ROOMS; layout name | ~35 + 36 B |
| `rooms_off_ev` / `rooms_off_lb` | hide the panel, enable ROOMS | ~14 |
| `rooms_show` | 9.4; falls back to `open_rooms_login` (0x1151bb0) | ~35 |
| `fill_rooms` / `rooms_fill` | own 0x100 frame like `fill`, x21 = `[x19+0x440]` (0 → return); for k = 0..4: name part empty → SHOW row 0, else SHOW 1 and set the three labels; `ROOMS_EMPTY` shown when there are no rows | ~65 + ~60 B names |
| `part` | part i of `omp+0x128` (short or long std::string, as `rowtext`) into a buffer, at most n−1 characters | ~20 |
| `join_tap` | the ids above; link (part 6+4k) into a 128-byte stack buffer and name (part 3+4k) into the 56-byte buffer (`" "` if empty); `0xf78bcc(name, link)`; `b TAP_EXIT`. An empty link does nothing. Keeps x19–x28 | ~35 |

**Cave:** today's free space (`rr3_patch_sites.py caves`) is 0x1151bf4
(252 B), 0x987ec0 (320 B) and pieces of 4–24 B, about 570 B in all. That
is not enough. The proposal is a **new cave 0xfedf4c..0xfeeb98 (3148 B)**:
- It's the function right after the 0xfec9c4 cave, another unreferenced
  table filler (`TSMestimate_50` … `Benchmark100_r5_25`, 18 calls to
  0xfeee5c).
- An `.eh_frame_hdr` scan (every function start, minus all `b`/`bl`, `adr`,
  `adrp`+`add`, relocation and dynamic symbol targets) finds no reference
  to its start. The 18 references inside it come from inside it.
- The same scan finds the three caves we already use (0xfec9c4, 0x1583704,
  0x11517a4), so the method works.
- The patch session adds the row to `tables/lib-code-caves.csv`
  (requires nothing) and checks it again with `caves`.

**CC (next free version):** `--omp-rooms-build N` (default 0 = none; the
first build with `omp-leaguecard@v9`). For those builds, field 18 =
titles + rooms (9.1). Others are unchanged.

**Tests:**
- `tools/tests/rr3_omp_leaguecard_test.py`, updated in place
  (emulator):
  - `part` on short and long strings, missing parts and the 55 / 127 limits;
  - `rooms_fill` with stub find/settext/show: 0, 1 and 5 rooms, and a
    null panel;
  - `join_tap`: each id gives `0xf78bcc(name, link)` with the right
    strings, OPEN SITE calls `open_rooms_login`, other ids go to
    TAP_NAMES, and x19–x28, x21 and sp are kept;
  - `rooms_show` and the two `rooms_off`: the state and every
    SetVisible / SetEnabled call, plus the fallback when `+0x440` is 0;
  - `new0` zeroes `+0x440..+0x44f`;
  - `check`, `patch` and `--restore` byte for byte; v1–v8 still written by
    `--version`.
- The data test: `PRR_OMPRooms` ids and names.
- A CC test: the field 18 format, gated by build, no `|` inside a part,
  private rooms only for members.
- `rr3_patch_sites.py update` + `check`.

**In-game checks (#259, on a build Tom asks for):**
1. OMP screen → ROOMS: the panel shows with no browser. ONLINE EVENT and
   LEADERBOARD switch back, and ROOMS again shows the panel.
2. With 0, 1 and 5 rooms, the rows match the site; a second phone joining
   updates `players` after the next ROOMS tap.
3. JOIN → the ONLINE MULTIPLAYER popup with the room's name → ACCEPT →
   car select → the room's lobby; CANCEL stays on the panel.
4. Without data v12 (old set): ROOMS still opens the site (v8).
5. No crash leaving and re-entering the OMP screen, after a week change,
   or with no network (failed sync).
6. Whether a disabled (selected) ROOMS tab still takes a tap, which would
   let a second tap refresh the list (not traced; see 9.7).

### 9.7 Cost and risks

- **Cost:**
  - lib: about 210 words, 6 new sites in EA code, 2 in our cave, and a new
    cave row;
  - data: a new layout;
  - CC: one flag and the field 18 format.

  It's a medium patch, about the size of v1's fill. It's a lib change, so it
  reaches players only in a build Tom asks for. **iPhones: no.**
- **Risks (static, untested):**
  - **Disabled tab taps:** the selected tab is disabled. If it gets no
    taps, refreshing needs a tap on another tab first; the OPEN SITE
    button or a REFRESH id would avoid that.
  - **Non-ASCII** room names in the game's font.
  - `game+0x1c0`'s meaning is inferred: 1 = in an event, so the OMP screen
    is ≠ 1.
  - **The reply listener's thread** is inferred to be the game thread
    (EA redraws the GUI from it).
  - **The new cave:** a static scan can miss an indirect reference (for
    example an address built some other way). The tests run only our code,
    so the first build is the real check.
  - **Data mismatch:** lib v9 with an old data set falls back to the site.
    Data v12 with lib v8 is never read.

### 9.8 Not traced

- The transport's size limit for a 10536 reply.
- The `+0x240` thunk into 0xa9b4dc (EA's own buttons work through it, so
  ours will too).
- Whether `GAMETEXT_JOIN` exists in the game text.
- The i15 port of `rowtext` (CC sends iPhones titles only).

## 10. Why a room link did nothing: the event must carry the schedule week (static, 2026-11-28)

First in-game test of custom rooms (Tom, b62, CC v6.74, MP v0.45): the
room was open in MP's live file, CC sent it in 10536 field 18 ("1 room")
and as a room popup, but ROOMS › JOIN, the site's Join and VIEW CONTENT
did nothing, with a key above and below 2^31. MP's log had no 39. The
link was `rr3://MultiplayerInvite/203.0.113.9:62001:<room>:<key>:6001:1`.
Develified lib (md5 `0e8cc145…`), `llvm-objdump`; the patch paths from the
tools' sources.

### 10.1 The cause: three checks on the event field
The invite handler 0xf790ac:
- 0xf794b0: `sscanf(params, "%[^:]:%u:%i:%i:%i:%i")` (format at
  0x430fc3) must give 6 fields, else return 0;
- 0xf79870: `event % 10 == 1`, else return 0 (0xf79a3c);
- 0xf798bc..0xf798c4: `(event % 1000) / 100` must equal 0xf7a4a8() (the
  server env: 0 on our hosts; 9 with a debug byte set);
- 0xf798d4..0xf79924: `(event % 10000) / 1000` must equal
  `[sched+0x70] % 10`, else return 0.

`sched+0x70` is the 10536 week id (CC's field 2). Matchmaking builds its
events from the same digit: 0x149cbd0 copies `[sched+0x70]` to `+0x4c8`,
and 0xf76ba8 makes `league + (x % 10) × 1000 + env × 100`. So the 8001 /
8002 / 8003 in MP's log that day are week 2968 (CC's log: "OMP schedule
week 2968"), and the thousands digit is the **week**, not the 300 s race
slot. CC's fixed 6001 came from the 2026-11-07/09 tests, when the digit
was 6 (an adb link `…:1:1:6001:1` and the host's phone-built link, which
always carries the current week). A CC-built link had never been tried in
another week. Fixed in CC v6.77: `(week % 10) × 1000 + 1`.

### 10.2 Every silent return of 0xf790ac
1. Availability gate (0xf792dc..0xf793b0): with `sched+0x3e1` set, or
   any of 0xcfea60(13), `[GOT 0x1f6dac8]` vfunc `+0x68`, `[GOT
   0x1f6e540]`, 0x12acf1c (Android TV), 0xbb4404 failing, `game+0x1248`
   must be non-zero. Inferred to pass (Race Now works); `game+0x1248` not
   traced.
2. `game+0x1c0 == 1` and `game+0x10c78 == 0x18` (0xf793d0); with
   `+0x1b18 == 2` the invite is stored for later instead.
3. CarSelectScreen current with `+0x2d0 == 4` (0xf79448).
4. `game+0x1c0 == 3` and `sched+0x4cc` in 3..4 (0xf79468).
5. A popup already showing: 0x150a7e8() `+0x140` ≠ 0 (0xf79474).
6. sscanf ≠ 6 (port `%u`, the others signed `%i`).
7. The three event checks of 10.1.

Before it, 0xf78c4c: `strncpy` of 128 bytes; `strtok "://"` must give
`rr3`; the next `/` token must be 17 characters and upper-case to
`MULTIPLAYERINVITE`; the parameters must not be empty. 0xf78bcc with no
schedule object only stores the strings. After it, Confirm 0xf79e38
returns on an invalid address (0x14654e4), room 0 (0xf79f2c), n 0
(0xf79f34) or no car for `event % 100` (0xf7a1d8).

Our patches: only `omp-league@v3` (0xf790e8, the forced sync) is on this
path; it changes no gate. The handler has no host-name, login or level
check.

### 10.3 The three ways in
- **ROOMS › JOIN** (`omp-leaguecard@v9`,
  `tools/asm/rr3_omp_leaguecard_rooms_panel.s`): passes the whole
  `rr3://…` link (field 18's part 6 + 4k, split on `|` only, 127
  characters at most) to 0xf78bcc(text, link). A no-op only with an empty
  link or on the gates above.
- **VIEW CONTENT** (`rrtv-link@v2`): 0xcd8768 → 0x14c7a7c → case 13 →
  0xf790ac with text = NULL (0x14c2e1c). With no text the CONFIRM popup
  is skipped (0xf79b3c → 0xf79c20 goes to Confirm): expect car select
  directly.

### 10.4 Not determined
- What `game+0x1248` means; who writes `sched+0x3e1`.
- Whether case 13 can run while the news popup is still open (gate 5
  would drop it).
- A key above 2^31 through `%i` (bionic's behaviour assumed, not read);
  the test with a small key failed for the week reason, so it says
  nothing about large keys.

## 11. Joined, then "Online matchmaking failed": the link's last field is the room size (2026-11-29)

In-game test (Tom, b62, CC v6.78, MP v0.49), with the room link sent by
`adb shell am start -a android.intent.action.VIEW -d "rr3://MultiplayerInvite/…"`
at the main menu. With the link's week fixed (§10) the phone connected,
sent name, member id, car -1, 58 and the 39 (MP: "member 1000 joined
(1/2)"), then aborted 11 ms later and showed "Online matchmaking failed",
with no reply from MP in between. Develified lib, static.

- Confirm 0xf79e38 calls 0xf76bf8(omp, 1, [omp+0x58c], 0, 1);
  `[omp+0x58c]` is the link's 6th field, stored at **`omp+0x594`**
  (0xf76c54). The host path passes 8 there (0xf76544, 0xf76a24) and writes
  it as its own link's 6th field (0xf787ac): the **room capacity**. It
  also goes to the connect call 0xff4528.
- On the invite path 0xf76bf8 opens CarSelectScreen (`+0x2d0` = 4) and
  starts a 30 s car-select timer (`mp+0x83e0`; 0xf76f1c → 0xbaeb60 →
  0x12eaab8).
- Car select runs 0x149bc48 every frame once the timer is set: no local
  slot, or the local slot's `+0x7e` ≠ 0 → leave (0xf77724) and
  `GAMETEXT_OMP_YOU_HAVE_DISCONNECTED`; else, when 0x12e7644(mp) (every
  other player has `+0x7e` set; true with nobody else) and **`mp+0x128`
  (players, self included) == `omp+0x594`** → leave and
  `ALL_OPPONENTS_HAVE_DISCONNECTED` if the capacity is above 1, else
  **`GAMETEXT_OMP_MATCH_CREATION_FAILED`** (0x149bde0). The same check is
  in 0xed17d8 (text 0xed1998) and 0xf23f80 (0xf24144).
- So a lone phone with capacity 1 fails on the first frame after its
  local slot exists; leaving sends the Abort. This also explains the
  2026-11-07 test (`…:1:1:6001:1`).
- Ruled out: 0xf7c764 (the state 2/3 30 s timer, reset by 0xf76bf8);
  state 1 (only `OMP_MatchmakingTimeoutMS`, a different text); the
  StartMatch callbacks 0xf7ae68 / 0xf7b1b0 (need state 3 and a CC reply);
  the forced 10536 of `omp-league@v3` (changes status only when the
  window closed); the 10548 (0xf76bf8 builds it itself, type 0x2934 at
  0x49c2b8, ctor 0xce9f6c; its reply goes to an empty `Delegate<bool>`).
- **Confirmed in game:** the same room with the link ending in **2** (the
  room's size): the phone joined and stayed connected (no Abort). Fixed in
  CC v6.79 (the room's size from MP's live file).
- **New problem in that test:** 1.4 s after the join the game crashed
  (SIGSEGV in `libGLES_mali.so`, from the game's drawing code: frames at
  lib 0x1485698 `bl 0x128b388`, 0x117941c, 0xb18404, 0x13bf01c, 0x14d86c8,
  0x14c5d2c, 0x13b9e20, 0x140616c). Car select was opening from the main
  menu (the adb link). Earlier that session the phone logged
  "mtVertexBufferGL: failed to generate vertex buffer ID!" at game start.
  Not traced; to be checked through ROOMS › JOIN (car select from the OMP
  screen).
- Not determined: what slot `+0x7e` means (if it isn't "left", a full
  room could trip the check with `ALL_OPPONENTS_HAVE_DISCONNECTED`); why
  ROOMS › JOIN → CONFIRM aborted 0.1 s after InitAck with no Data (likely
  the same check, not traced).

## 12. Alone in a room: dropped 30 s after CONFIRM (2026-11-29)

In-game test (Tom, b62, CC v6.79, MP v0.49): ROOMS › JOIN › CONFIRM, car
select (League C after switching the card's pick), a car, GO, then the
matchmaking screen. MP: join at 19:47:26.300, car 557 at 19:47:28.020,
msg 59 every 2 s answered with 1, then the phone's Abort at 19:47:56.081,
**30.0 s after CONFIRM**; popup "You have been disconnected from this
online match". MP closed nothing. Develified lib, static.

- **The timer:** 0xf76bf8 runs 0xf76f1c → 0xbaeb60 → 0x12eaab8, which
  stores {now, now + 30000} at **`mp+0x83e0`**: the launch record that msg
  61 SET_COUNTDOWN also fills. GO does not re-arm it.
- **Expiry:** the frame update 0xbafb1c checks `deadline < now`, clears the
  record (0x12e92c0) and calls vfunc `+0x18` of each listener in
  `net+0x138..0x140` (0xbafbd8..0xbafbf4). `NetEventListener_PresetCup`'s
  second vtable (0x1ea3c80) has a thunk there (0xff2c70 → **0xff2b74**):
  with `omp+0x4cc == 1` and `+0x4d1` or `+0x4d0` set it leaves (0xf77724,
  the Abort) and shows `GAMETEXT_OMP_YOU_HAVE_DISCONNECTED` (0x427fe8).
  `+0x4d1` is set on the friend / link Confirm (0xf76c48), `+0x4d0` on the
  host path (0xf7654c). The registration of that listener was not traced
  (inferred from the slot and the exact 30.0 s).
- **What stops it:** msg 61 with **set 0** clears the record (0xbb04b4 →
  0xbb0650 → 0x12e92c0), with no lobby-state check. msg 65
  CANCEL_SCHEDULED_LAUNCH clears it too but makes the phone send its own
  61. Adding a player (0x12ea868) clears it only when `[game+0x54d0]` ≠ 0
  (unknown). The roster (msg 6) is not shown to touch it.
- **msg 59:** the network dispatcher logs it as an unknown gameplay packet;
  PresetCup 0xff389c only stores the count (`+0xe4`). A count of 1 is
  harmless.
- **Fix (MP v0.50):** right after seating a phone in a custom room, MP
  sends `3d 00` + 8 zero bytes (61, set 0). MP's own 61 (set 1) at the
  race start arms the timer again. Side effects: a phone can stay in car
  select indefinitely, and the car-select room-size check (0x149bc48)
  returns early while the timer is null; the lobby screen may show another
  display than the countdown (0xa3cf64 / 0xa3d058; display only, inferred).
- Not determined: whether a shorter 61 body clears it (MP sends the full 10
  bytes); the other sites of the same text (0xed18a8, 0xf24050, 0x1501eec,
  0x150210c).
