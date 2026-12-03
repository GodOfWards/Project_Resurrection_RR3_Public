# OMP card: league selector and "CURRENTLY RACING" (research, 2026-11-18)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static only, plus
the decrypted game text (`game/text/`, `analysis/gametext.md`) and two
screenshots from Tom (the b57 card today, and an old RR3 with A/B/C).
Nothing tested in game. Issue #927. Related: #227 (leagues), #264 (server-side
leagues, CC v5.48), "Car list per league" and "The OMP card's CURRENT
RATING" in [online-multiplayer.md](online-multiplayer.md).

## Short answer

- **The A/B/C selector is from an old RR3** (Tom's screenshot: Agera,
  Veyron, Zonda R, Challenger; three rows C/B/A, each with its own car
  list and a "currently in competition" counter). 14.0.1 replaced it with
  one card. **No patch of ours hides it.** What 14.0.1 still has is the
  league data and text, not a picker (below).
- **"CURRENTLY RACING" is 10536 field 34.** The card shows
  `0xf74d0c(omp, 1)` = `omp+0x1b0`, copied from the ScheduleSync reply on
  every valid sync. `rr3_cc_server.py` sends fields 32-36 as five zeros,
  so the card shows 0. Fields 35 and 36 are the same counter for leagues
  2 and 3 (the old B and A rows); the card never reads them.
- **Side finding (#263 B):** field 33 is copied to `omp+0x1ac`, the
  card's **CURRENT RATING**. CC sends 0 there, so **every schedule sync
  resets the card's rating to 0**. This corrects "The OMP card's CURRENT
  RATING" ("No sync at login sets it").

## Fields 32-36: what they are

The 10536 reader (0xf71xxx; u32 reads through 0x1cbde10) stores five
consecutive words to a block (sp+0x80..+0x90, reads at 0xf71aac..0xf71b1c;
field 37 follows at 0xf71b38). The sync callback (std::function, invoker
0xf8402c -> **0xf7570c**) checks status 4, validates the record
(0xf75238), and at **0xf75764..0xf75780** copies the 20-byte block to
`omp+0x1a8`:

| Field | Goes to | Meaning | Evidence |
|---|---|---|---|
| 32 | `omp+0x1a8` | "Player Group" | debug dump 0xf81774 labels it so; other readers not found |
| 33 | `omp+0x1ac` | **Player Rating** (the card's CURRENT RATING) | debug dump 0xf81784 "Player Rating"; getter 0xf7c078 |
| 34 | `omp+0x1b0` | players racing, league 1 (**the card's CURRENTLY RACING**) | getter 0xf74d0c w1 = 1 |
| 35 | `omp+0x1b4` | players racing, league 2 | getter 0xf74d0c w1 = 2 |
| 36 | `omp+0x1b8` | players racing, league 3 | getter 0xf74d0c w1 = 3 |

The getter 0xf74d0c(omp, league): league 1 -> `+0x1b0`, 2 -> `+0x1b4`,
3 -> `+0x1b8`, other -> 0. Its only caller is the card's draw function
0xa9c7b0, at **0xa9cac4 with `mov w1, #1`**, then 0xd37600 formats the
number into the label. The OMP object's constructor zeroes the block
(0xf72430/0xf72434). A failed sync (status != 4) leaves the old values.

**When it refreshes:** the counter is a snapshot from the last ScheduleSync.
The phone syncs at the menu, then every 1200 s or when the event expires
("Q" table in online-multiplayer.md). So the number can be up to 20 min
old. The card redraws on its own state changes (callers of 0xa9c7b0),
not on a timer.

**Not message 59.** MP's 59 `REQUEST_ROOM_PLAYER_COUNT` count goes to the
matchmaking pop-up's "Players currently matchmaking" (PresetCup `+0xe4`),
not to the card. The OMP leaderboard 10477 is not involved either.

## The league in 14.0.1: what is left

Still in the lib or the game data:

- Three car lists, three lap words per race, the getters taking a league
  (fields 4-6; "Car list per league").
- `league_b/c_race_unlock_count` (onlinemp.dat), stored at schedule
  `+0x2a4` / `+0x2a0`; no reader found ("League unlock: no reader found").
- Save keys `m_nOnlineMPLeagueRaceCount` and
  `m_nOnlineMPLeagueRaceCountThisWeek` (string refs 0x152e318 / 0x152e3e0
  and 0x1530058 / 0x15300c4, a save serialiser; not traced further).
- Game text: `GAMETEXT_OMP_LEAGUE_A/B/C_TUTORIAL_CALLOUT` ("You start in C
  League..."), `GAMETEXT_OMP_LEAGUE_LOCKED`,
  `GAMETEXT_OMP_LEAGUE_UNLOCK_REQUIREMENT_MESSAGE*`,
  `GAMETEXT_OMP_INVITE_ERROR_LEAGUE_LOCKED` / `_CARS_LOCKED`,
  `GAMETEXT_CAREER_GOAL_OMP_UNLOCK_NEXT_LEAGUE_*`, `GAMETEXT_LEAGUE_CAPS`.
- Tutorial tip ids `OMP_LEAGUE_C_2`, `OMP_LEAGUE_B_1`, `OMP_LEAGUE_B_2`,
  `OMP_LEAGUE_A_1`, `OMP_LEAGUE_A_2` in the tip table at 0x228ae0
  (entries of 0x18: name, flag pointer 0x1ee77c8.., 0x403). The tips
  exist; no code was found that shows them (the strings have no direct
  code reference).

**Who sets the phone's league (`mp+0x120`).** Whole-lib scan for a store
to `[x, #0x120]` after a load of `+0x188` (the mp object is
`[[GOT 0x1f6d5d8]+0x54c0]+0x188`):

| Site | Value | Path |
|---|---|---|
| 0x14ca1d8 | **1** (constant) | Race Now, after the OMP availability checks |
| 0x12e33d4 | global `0x1f81588` | OMP state code when 0xbb13b0() == 5 (also sets `mp+0x11c` = 28) |
| (notes) | StartMatch reply field 4 (R+0x24) | "Q9": copied to `mp+0x120` |

The global `0x1f81588` (GOT 0x1f79110) is **3** in `.data` and **no code
writes it** (every GOT read checked: 0x12e33c8, 0x12e362c, 0x12e3a94). It
sits among other dev globals (`0x1f81594` = the "dedicated servers"
byte). Besides 0x12e33d4 it is used:
- 0x12e3644: `OnScheduleSyncComplete` debug log passes it to 0xf7431c (the
  log's track/laps are league 3's);
- 0x12e3aa0: 0xf76ba8(league, 0) = `league + (x % 10) * 1000 + 0xf7a4a8() * 100`,
  a room code, only when 0xbb13b0() == 5.
What mode 5 is was not traced (a non-dedicated / dev mode, inferred: our
events are 5000/5001, which are ratings, not this code).

**The card's UI:** the card is `OnlineMultiplayerCard_Details`
(`online_multiplayer/OnlineMultiplayerLandingCardActive.xml`, plus
`OnlineMultiPlayerLandingPage.xml`). The draw function reads one league
only (1). No code path found that passes 2 or 3 to the counter, car-list
or lap getters from the card. The layout files are game data and **not in
the repo**, so a leftover (hidden) league element in the XML can't be
ruled out from here.

## What it would take

**Counter (CC only, no lib change):** send the live count in field 34
(and 35/36 for leagues 2/3, for completeness). CC already counts players
racing for `/prr/api/live` (`live_answer`, "N online · M racing").
Options for what "currently racing" means on the card: players in racing
rooms (as the site), or racing + in lobby, or only the asking player's
league (the card always shows field 34, so CC would put the player's own
league's count there). The value is a snapshot at the phone's sync (up to
20 min old).

**Rating (CC only, #263 B):** send the stored rating in field 33. Then the
card shows the right rating after a restart and no longer drops to 0 at
each sync. Not this issue's scope; reported to #263.

**League selector:**
1. *Rebuild a picker in the card:* new layout elements (XML in the
   game data), a button handler, and a lib change so the league isn't
   forced to 1 at 0x14ca1d8. Large; needs the card's XML files first.
2. *League from the server:* a lib patch at 0x14ca1d0 that loads the
   league from a field CC sends (for example field 32 "Player Group", if
   nothing else reads `omp+0x1a8`) instead of `mov w8, #1`. Then the
   phone's own league = CC's league: the card's car list, laps, StartMatch
   request field 3 and the OMP payout from `onlinemp.dat`
   `event_reward_RD_A/B/C` (picked by `mp+0x120`, PR #391) would follow it.
   No picker in the game; the player still picks on the dashboard (#264).
   Needs a code cave (several instructions) and a check of who else reads
   `omp+0x1a8`.
3. *Keep today's server-side leagues* (#264): CC already sends the
   player's league's group as field 4. Only the payout per league is
   missing (#391).

## Which league value pays A, B and C (2026-11-18)

Asked by Tom after the site renamed the leagues C / B / A (#933). Static,
untested in game.

**The lib's numbering is the reverse of ours: 1 = A, 2 = B, anything
else = C.**

- `onlinemp.dat` loader (0xf73094..): key compares in order, each
  branching to one store. `event_reward_RD_A` -> 0xf73704 `+0x2a8`,
  `event_reward_RD_B` -> 0xf73714 `+0x2ac`, `event_reward_RD_C` ->
  0xf73724 `+0x2b0`; FAME_A/B/C -> `+0x2b4` / `+0x2b8` / `+0x2bc`
  (0xf7370c, 0xf7371c, 0xf7372c). EA's file: RD 2000 / 1500 / 1000, FAME
  300 / 225 / 150.
- R$ payout 0xf7f71c reads `mp+0x120` (mp = `[[GOT 0x1f6d5d8]+0x54c0]+0x188`):
  **2 -> `+0x2ac` (B), 1 -> `+0x2a8` (A), anything else -> `+0x2b0` (C)**.
  FAME 0xf7f840 the same with `+0x2b4..`. Only caller: the race-end payout
  0xf2b600 / 0xf2b61c (OMP event type 0x18).
- The same 1 = first car list (field 4) rule in the car-list and laps
  getters, so EA's league 1 was A, the top league, and 3 was C, the entry
  league ("You start in C League").

**What `mp+0x120` is at race end:** Race Now sets it to 1 (0x14ca1d8),
then **every StartMatch reply overwrites it with its field 4**
(0xf7aef8 / 0xf7af04, `R+0x24`; x20 = the same mp object, loaded at
0xf7ad0c), and every FinishedMatch reply does the same (0xf7b120 /
0xf7b12c). `rr3_cc_server.py` sends StartMatch field 4 = **0**, and
FinishedMatch field 4 = the request's field 3, which the phone fills from
`mp+0x120` (so 0 again). So **today every OMP race pays the C rate**
(RD_C 1000 and FAME_C 150 base, before the laps, track and position
factors), whatever our server league.

**CC-only way to pay by our league:** send StartMatch field 4 = the lib's
value for the player's served league: our 1 (C) -> 3, 2 (B) -> 2, 3 (A)
-> 1. FinishedMatch already echoes it back. Side effects to check: the
card's car list and lap word after the race also follow `mp+0x120` (CC
sends the same group in fields 4-6, so the cars don't change; the lap
words 2 and 3 of each race are 0 today, so a card read with league 2 or 3
would show the "at least 1" lap minimum; the race's own laps come from
StartMatch field 3). MemberStatus 10548 sends `mp+0x120`; EA analytics
read it. Not tested.

Not traced: whether the position table (`+0x2c0`, [position][players - 1])
leaves anything to pay for 2-player rooms (open since 2026-11-06,
"OMP rewards: where they come from").

## Does Race Now's MemberStatus reach CC before matchmaking? (2026-11-19)

Asked by Tom for CC v6.36 (#961 stage 2, PR #977), which takes the league
tapped on the league card from MemberStatus 10548. Static (develified lib)
plus one old log. **Yes:** it is sent from Race Now itself, before the car
select screen opens, and MP's room comes only after the car is picked.

Race Now (the function at 0x14ca0fc..0x14ca4f4), on the OMP-available path:
1. 0x14ca1d0..0x14ca1d8: `mp+0x120` = the league (1 in develified; with
   `omp-league@v1` the cave's value, i.e. the row tapped).
2. 0x14ca1dc..0x14ca204: `new` 0x50 bytes, MemberStatusSync ctor 0xce9f6c
   (flag 0, the no-op callback).
3. **0x14ca410..0x14ca438: sent at once.** x1 = `[[GOT 0x1f6d5d0]]`
   (global 0x1fc6e98) `->vtable[+0x18]()`, then the sync's own
   `vtable[+0x10]` (vtable 0x1e5aff8, slot 0x1e5b008 = **0xce9eb8**). That
   function writes u32 `mp+0x120`, u32 flag, then 0xcf1018 hands the
   buffer and the type pair (10548 / 1731) to `x1->vtable[+0x10]` and keeps
   the returned id at `+0x10`. So the request is given to the Cloudcell
   connection here, not at a later sync.
4. 0x14ca440..0x14ca4c4: 0xf770e0(1), the car list for `mp+0x120`
   (0xf746ec), then the car select screen (`[x20+0xe78]`, pushed by
   0x14a482c). Matchmaking (MP) starts from that screen, after the car
   is picked.

**Log (2026-10-21, b34, one phone, "Test of v0.5" in
[online-multiplayer.md](online-multiplayer.md)):** CC got 10548 at
18:51:42; the phone's first MP packet came at 18:51:58.644, 16.6 s later
(the time on car select). In the two-phone test the same day, the 10548s
after StartMatch are the flag-1 ones (0xf77f34, match start), which CC
v6.36 ignores.

**And MP:** `rr3_mp_server.py` `Leagues.league()` re-reads
`rr3-omp-leagues.json` whenever its mtime changes, at each phone's room
lookup, so a `served` written by CC at 10548 is the one MP uses.

**Left (in game):** a phone that taps a row and gets "Race Now" refused
by the game's own checks (offline, no OMP) never reaches 0x14ca1d0, so
nothing is sent; the stored league then changes only at the next tap. Not
traced: whether the Cloudcell layer can hold a request while a sync is
in flight (the log shows none held).

## Track names per league on the card (2026-11-24)

Tom (2026-11-24): show each league's three-track rotation on the card
instead of the car names. Research only; the design is in #961.

**10536 carries only the asking member's league's tracks.** Fields 20,
24, 28 go to `S+0x04/+0x08/+0x0c` (`omp+0x74/+0x78/+0x7c`). CC v6.45 sends
the asking member's league's races there (`league_races`, else the
event's `races`; always three). The other two leagues' tracks are not in
the reply.

**Fields 42 and 43 are stored and not read.** The reader 0xf711fc builds
S at `sp+0x98` (car list 1 at `sp+0xe0` = S+0x48). The last four u32
reads go to `sp+0xa8`, `+0xac`, `+0xb0`, `+0xb4` (0xf71d04, 0xf71d20,
0xf71d3c, 0xf71d54): fields 41-44 = S+0x10, +0x14, +0x18, +0x1c, so
**42 = `omp+0x84`, 43 = `omp+0x88`**. No 32-bit read of `+0x84` / `+0x88`
on the OMP object was found in the OMP code (0xf70000-0xf86000) or the
card's code (0xa9a000-0xa9e000); the card's reads at 0xa9d090 /
0xa9d09c are on another struct (the argument of 0xa9d000). CC sends 0
there today. Field 41 (`omp+0x80`) is already ours (locks, races left).
Track ids are at most 216 (`TRACK_IDS`), so one byte each: three tracks
fit in one word.

**Track id to name (the strip's own chain, 0xa9bd0c):**

1. id = 0xf74118(`omp+0x70`, 1): the current race's track (0xf74168,
   section "Which race is current" of online-multiplayer.md).
2. track = 0x1422da4(`[[GOT 0x1f6d648]]`, id): walks the track vector
   (`+0x10`/`+0x18`) comparing the protected int at track `+0x30`; NULL
   if not found.
3. key = the libc++ std::string at track `+0x378` (short form: byte 0 =
   size·2, data at +1; long form: data pointer at +0x10, as the car-name
   string, lib v5 `carname_text`).
4. text = 0x10aa8c8(key) (localized name). A NULL track gives the empty
   string at 0x471934.

The label is then written as the strip's other labels (0xa9be38 on:
std::string, then the set-text call).

**Consequences for a design:**

- CC: the two leagues other than the asking member's in fields 42 / 43,
  three track ids per word (bytes 0-2), for league-card builds only. The
  member's own league stays in fields 20 / 24 / 28 (from S+0x04..+0x0c).
- Lib: the fill would write each row's three names with steps 2-4,
  replacing the car names (0xc66c10); the per-row track source is
  `omp+0x74..+0x7c` for the member's league (`omp+0x1a8`), else the
  word of the other league.
- The card is filled on state changes, not on a timer (section "Fields
  32-36"), so marking the current track in each row would go stale
  within a rotation period; the strip's countdown is a time label that
  updates itself.

**Field 18 is not free (league titles, 2026-11-24).** Field 18 (a
string) goes to S+0xb8 = `omp+0x128`. Its only reader found is 0xf7f60c
(x0 = the OMP object, `[[GOT 0x1f6dac0]]`, status at `+0x1cc`): it copies
the string and, when it is not empty (0xf7f650 `cbz`), passes it to
0x13dad9c / 0x13dbb74, which builds a path under `./sponsorship/`. Callers:
0x1005e38 (right after the race's track is set, 0x1422d00) and 0x14a5908.
So field 18 is a **sponsorship name used at race start** (inferred from the
path string; the asset side was not traced). CC has always sent "" (the
call is skipped). Text sent there would be loaded as a sponsorship by
any build that does not change 0xf7f60c. The other `+0x128` reads in the
OMP code are 32-bit reads on the lobby object (`[[GOT 0x1f6d5d8]] +
0x54c0 → +0x188`, `mp+0x128` = player count), and the string copies at
0xf85cb4 / 0xf8526c are on another object (a run of strings from `+0xb0`).

Untested: fields 42 / 43 reaching `omp+0x84/+0x88` on a phone (inferred
from the reader's offsets); no reader outside the two ranges searched.

## Open

- The card XML (`.depot/online_multiplayer/OnlineMultiplayerLandingCardActive.xml`
  and `OnlineMultiPlayerLandingPage.xml`) from a phone: does it still
  have league rows or a league label?
- Readers of `omp+0x1a8` (field 32) outside the debug dump: not searched
  beyond the OMP code (0xef0000-0xfa0000).
- Mode 5 of 0xbb13b0 and the dev global `0x1f81588` = 3.
- Untested: the card showing a non-zero field 34; field 33 setting the
  card's rating.
- Readers of `omp+0x84` / `omp+0x88` (10536 fields 42 / 43) outside
  0xf70000-0xf86000 and 0xa9a000-0xa9e000: not searched.
- What `./sponsorship/` loads from field 18 (0x13dad9c / 0x13dbb74), and
  readers of `omp+0x128` outside 0xf70000-0xf86000: not traced.
