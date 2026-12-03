# MP invites: how a friend gets and accepts one today (research, 2026-11-24; §6 2026-11-25)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Asked by Tom (2026-11-24): "look at the way that friends accept invites in
MP". This note gathers the current flow from the earlier research and the
servers on `main` (CC v6.48, MP v0.37), and lists what breaks or is clumsy.
**No new disassembly.** The lib facts come from
[online-multiplayer.md](online-multiplayer.md) ("OMP invites" through
"Invite from the news popup"), #427, #492 and #918. Design options: #1072.

## 1. OMP invite, step by step

**Host (works, passed 2026-11-09, #259):**
1. OMP › **Invite friends** lists the host's PRR friends (10556, #278).
2. The phone sends **48** to MP. MP (v0.24+) makes a private room sized
   host + invitees and answers **49** (room id, pass key). The host joins
   it with **39**.
3. Per friend, the phone sends CC **10455** (`SyncUserPNE`: invitee, link).
   CC (`OmpInvites`) keeps it only if the invitee is a PRR friend and MP
   lists the room as the host's. It lives **15 min** (`INVITE_TTL_S`,
   same as MP `--private-ttl`).

**Friend: three ways to get the link.**

| Way | When it reaches the friend | Join path | Builds | Tested |
|---|---|---|---|---|
| News popup "X invited you to race" (10748) | **Only at game start**, at main-menu load (10748 goes out with the start sync). A game already running sees nothing. | VIEW CONTENT. **Without `rrtv-link`** it only closes the popup. **With `rrtv-link@v1`**, string 2 (`rr3://MultiplayerInvite/…`) goes back to RR3 and the game's own invite popup opens. | rrtv-link: b59, b60, b61 (not b57/b58, the public ones) | Popup: yes (b52). VIEW CONTENT join: **no** (#918) |
| Site **Invites** card (`/prr/api/me/invites`, polled every 15 s) | Any time the friend has the site open and is logged in | Game's browser: **Join (in game)** (`rr3://`, `browser-rr3@v1`) or **Join via Chrome** (`externalbrowser://` → Chrome → `intent://`). Chrome on its own: `intent://`. PC: `rr3://`. | browser-rr3: b53 and later | Via Chrome: **yes** (2026-11-09). In game: **no** (#492) |
| MP **41 `INVITE_TO_GAME`** to a phone already on MP | Would be live | Not traced on the phone (what its listeners do with it) | — | **Not used** by MP |

**Accept:** the game's own popup (CANCEL / CONFIRM). CONFIRM checks the
link (numeric IP, room ≠ 0, int 6 ≠ 0, a car for `event % 100`), connects
straight to MP's game port and sends 39. MP (v0.27+) starts the room only
when **every invitee has joined and picked a car**. The race is private and
unranked.

## 2. Race Selector P2P

There is **no invite** at all. Phones meet when they pick the **same track
and laps** (`selector-p2p@v2`/`v3` event code, MP detached rooms, #689).
Friends agree on track and laps outside the game (Discord) and press start
at about the same time. Anyone else who picks the same track and laps at
that moment joins the same room; it can't be made friends-only.

## 3. What breaks or is clumsy

1. **The friend must restart the game.** The news popup comes only with
   the start sync. A friend who is already in the game, which is the usual
   case when two friends plan a race, sees nothing until they close and
   reopen it, and all of it has to fit into 15 min. Whether 10748 is sent
   at *every* start is still open (`docs/news-broadcast.md`).
2. **Public builds (b57, b58) can't join from the popup.** VIEW CONTENT only
   closes it; the text sends the friend to the site. From there: log in,
   Invites card, and on the tested path a hop through Chrome and back. That
   means about six steps, two apps and the clock running.
3. **The no-browser paths are untested.** `rrtv-link@v1` (#918) and
   **Join (in game)** (#492) are both still open in #259. b61-stable carries
   both, so its first players will be the test.
4. **The host is blind.** Nothing tells the host who got the invite, who
   tapped CANCEL, or who will never come. The room waits (v0.27: no timer
   short of the 15-min close) and the host can only cancel and invite again,
   which makes a new room and new popups.
5. **CANCEL is local.** A friend's CANCEL tells no server. And the news
   popup shows **once per room id**, so a friend who taps CANCEL by mistake
   can only use the site afterwards.
6. **Leagues split friends.** MP refuses a join from **another league**
   (47, `docs/multiplayer.md`). Two friends in different leagues can't race
   each other through an invite. That may be wanted, but nobody decided it
   for invites (#427 open question 2).
7. **Selector P2P has no invite and no privacy** (§2).
8. **iPhone.** `rrtv-link` has an iOS port (`ios/tools/rr3_ios_rrtv_link.py`
   v1.0, PR #970), read statically only. iOS likely delivers a foreground
   app's own `rr3://` link through `openURL` **without** going inactive,
   so the popup may wait until the player leaves and comes back (#918
   comment of 2026-11-19). Whether the IPA registers `rr3` isn't checked.
   The site's `intent://` Join is Android-only. On iPhone Safari there is
   only the plain `rr3://` link, with no `alert` text.

## 4. Open research items (none started; each needs Tom's go)

- **R1. What does a phone do with 41 `INVITE_TO_GAME`?** Case 0xbb2ecc
  passes `u32, address, room id, u32` to the same listeners as 49. If the
  OMP listener opens the invite popup or joins, MP could invite a friend
  who is **already connected to MP** (in the OMP screens or matchmaking)
  with no restart and no build. Static: the OMP listener's vfunc for this
  record (`NetEventListener_PresetCup`, near 0xff2c74).
- **R2. What makes the game send 10748?** If a flag or timer (not only the
  start sync) triggers it, either a server answer or a small lib change
  could make invite popups arrive when the friend returns to the main menu.
  Static: the news room's sync request and its callers (reader 0x118c94c).
- **R3. Is MP's 59 (player count) or any other reply read at the main menu?**
  This only matters if R1 shows that 41 needs an OMP screen open.
- **iOS** for each: the same function in i00 (the iOS coordinator's
  tables), plus the `Info.plist` URL scheme.

## 5. R1 done: what a phone does with 41 `INVITE_TO_GAME` (static, 2026-11-24)

Develified lib (md5 `0e8cc145…`), read with capstone. **Result: 41 doesn't
show the invite popup. The phone joins the room straight away, with no
CONFIRM.**

- **Dispatcher case 0xbb2ecc (41).** It reads `u32` into record `+0`, an
  address into `+8` (0x14635f0), `u32` room id into `+0xa0` and `u32` into
  `+0xa8`. The pass key at `+0xa4` stays **-1**.
  - It then calls **vfunc `+0x10`** of every listener in `[conn+0x2f8..0x300]`.
  - **49 (0xbb2f54) does the same:** record `+0` = 0, the connection's own
    address, room id and pass key, the same listeners, the same vfunc `+0x10`.
    It does so only when ok ≠ 0.
- **OMP listener vfunc `+0x10` = 0xff2c74** (vtable 0x1ea3bd8, typeinfo
  0x1ea3cd0). It doesn't check which message the record came from. It:
  1. copies the record (`+0` → listener `+0x30`, address → `+0x38`, room id
     and pass key → `+0xd0/+0xd4`, `+0xa8` → `+0xd8`);
  2. logs analytics `Multiplayer` / `Invite` / `PRIVATE_ROOM_CREATED`;
  3. **sends 39 `JOIN_RESTRICTED_ROOM`** (0xbb205c) with the room id and the
     pass key **-1**, on the game-server connection the phone is already on
     (`[conn+0x3c0]`). The address in the 41 is copied, but **not used** for
     the join;
  4. calls the invite sender 0xf78628, which sends one 10455 per member in
     the manager's invitee vector (`+0x688..0x690`). That vector is the
     phone's **own** earlier invite list. Whether it is cleared after an
     invite is not traced.

**What this means**
- MP can pull a friend's phone into a private room, if that phone is
  connected to MP and the OMP listener is registered. That is server only,
  with no build. When the listener is registered (OMP screens only? during
  matchmaking?) is **not traced**.
- **There is no consent step.** The game shows nothing, so 41 must only
  follow an accept the friend made somewhere else (the site's Invites card,
  for example).
- MP must accept a 39 with pass key `0xffffffff` from a member on the
  room's invite list.
- **Risks to test:**
  - the phone may be in a public lobby or a race when 41 arrives;
  - a stale invitee vector could send 10455s again (CC refuses them: the
    room isn't that phone's);
  - the analytics record says "created".
- **iPhone:** the iOS twin of 0xbb2ecc and 0xff2c74 is not checked. The
  iOS code has matched Android elsewhere (#403), so it is likely the same.

## 6. Which league an invite race uses (static, 2026-11-25)

Asked by Tom (2026-11-25), after the league card's invite button came
back (data v9, #961). He chose **B: the friend follows the host**: a friend
who has the host's league unlocked joins in it. This section is the
research for B. Develified lib, static only.

**Today, on the servers:** MP (`league_of`, v0.23+) puts the private
room in the host's **served league**, read from CC's leagues file when
the host's 48 arrives. It refuses a friend whose served league differs,
with 47 ROOM_UNAVAILABLE. That refusal hasn't been tested in game. The
race takes its tracks from the room's league (CC StartMatch, v6.45).

**On the phone: the car list comes from `mp+0x120`, and the invite paths
never set it.**
- All three OMP entries call **0xf76bf8** before car select:
  - matchmaking, from 0xf766ac (analytics "Matchmaking");
  - the host's invite, from 0xf76198 ("CREATING_INVITE_ROOM", 0xf76544);
  - the friend's Confirm, from 0xf79e38 (0xf7a194).
- 0xf76bf8 reads the league from `mp+0x120` (0xf76e18; mp =
  `[[GOT 0x1f6d5d8]+0x54c0]+0x188`). It copies car list 1 (`omp+0xb8`),
  2 (`+0xd0`) or any other value (`+0xe8`) for the car select, while the
  schedule is synced (`omp+0x1cc` = 4). That is the same switch as the
  getter 0xf746ec.
- Only Race Now writes `mp+0x120` before that (0x14ca1d8: 1 in
  develified; `omp+0x1a8` with `omp-league@v1`). Nothing on the host's
  invite path or the friend's Confirm path writes it. Also, 0xf7a1d8
  (Confirm's "car for `event % 100`") is only an availability check, not
  a car list.
- So an invite uses whatever `mp+0x120` was left at by the player's last
  race:
  - a Race Now leaves the card or schedule league (`omp-league@v1`);
  - an OMP race leaves CC's StartMatch field 4 (0xf7af04), the served
    league in lib numbering (CC v6.33+);
  - a Race Selector race leaves 0 (CC sends 0 for selector rooms), which
    reads as the third list, C;
  - before any race, the value from the constructor (not traced).
- **The host can mismatch today, not only the friend.** MP puts the room
  in the host's served league. The host's phone offers the cars of
  whatever league `mp+0x120` holds. With leagues of different classes
  (week 5: C NASCAR, B GTE, A F1), a host whose last race was a selector
  race invites in A but picks from C's cars.

**What B needs:**
1. **Lib (small):** make 0xf76bf8 take the league from the schedule, as
   Race Now does with `omp-league@v1`. Replace `ldr w20, [x9, #0x120]` at
   0xf76e18 with a `bl` to a cave. The cave returns `omp+0x1a8` (10536
   field 32, or the card's last tap), 1..3, else 1, and stores it in
   `mp+0x120` too, so StartMatch's request carries it. That covers all
   three entries. Caveats:
   - x8 is live there (it holds the GOT slot for 0xf76e20), so the cave
     must keep x8;
   - the function saves x30 in its prologue, so a `bl` is safe.
   The patch design checks the registers in the emulator.
2. **CC:** when the friend gets the invite, and the room's league (MP's
   private-rooms file has `league`) is open for the friend (not locked,
   not forced elsewhere), set the friend's served league and pick to it.
   - MP then admits the join. MP reads the served league from CC's file
     on each join.
   - The friend's next 10536 carries field 32 = that league, so
     `omp+0x1a8` and, with (1), the car list follow.
   - A friend for whom the league is locked keeps today's refusal.
3. **Timing (open):** the phone must sync 10536 between CC's switch and
   CONFIRM.
   - **News popup path:** the popup arrives with the start sync. CC
     switches when it serves the popup, and 10536 is answered in a start
     sync too. Whether 10748 and 10536 come in the **same request**, and
     in which order, isn't checked. If 10536 comes first, the friend's
     phone keeps the old league until its next sync (every 1200 s, or at
     the menu).
   - **Site Invites card path** (game already running): no 10536 sync is
     known to happen between the site's Join and CONFIRM. The friend
     would join with the old league's cars. MP could refuse (or log) a
     join whose car (message 4) isn't in the room league's car group.
     That would be a server-side guard, not designed yet.
4. **The link has no spare field for the league.** Its last number
   (`int 6`, manager `+0x58c`) is passed to 0xf76bf8 as w2. The other
   entries pass 8 there, so it is probably a room or player count.
   Confirm refuses 0. CC can't reuse it for the league without tracing
   it further.

**Not traced:** `mp+0x120` at game start (the constructor); what w2 of
0xf76bf8 does; the order of 10748 and 10536 in the start sync.
