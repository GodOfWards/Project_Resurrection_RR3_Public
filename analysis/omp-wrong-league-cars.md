# OMP: cars from another league in public races (research, 2026-11-30)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Issue #1271. Started from a player report: an F1 car joined a C League race at Laguna
Seca on 2026-11-29. Sources: the public PRR site API (`/prr/api/matches`,
`match/<id>`, `player/<pid>/matches`, `replay/<id>`), read 2026-11-30, and
the server code (`tools/rr3_mp_server.py` v0.50, `tools/rr3_cc_server.py`).
No server logs yet. Leagues use the site's numbering (1 = C, 2 = B, 3 = A).

## What happened

Every public Laguna Seca race of 2026-11-29 (376 races) was checked. A
car's home league is the league it raced in most that day: C = the three
2023 NASCARs, B = 911 RSR / Ford GT Le Mans / Vantage GTE, A = the 2024
F1 cars.

| Replay (UTC start) | Room | Player | Car | Result |
|---|---|---|---|---|
| `20261129-130506-1570` | C | Ditt | 2024 F1 SF-24 (A) | left at 36 s |
| `20261129-144652-1643` | A | Racer dd44 | 2018 Vantage GTE (B) | left |
| `20261129-024904-1285` | B | JorgeXd, Racer 23ed, Lno4 | 2023 NASCARs (C) | finished, left, no-show |
| `20261129-020717-1239` | C | YUKN1GHT | 2019 Koenigsegg Jesko (no league) | **finished, ranked** |
| `20261129-070733-1453` | C | J.Barokah | 2022 BMW M4 GT3 (no league) | left |
| `20261129-145148-1650`, `…-173811-1810` | C | Racer dfd0, Racer 1dc1 | 1969 Nissan 240Z (no league) | left |

Also `20261130-023841-445` (02:38 UTC on 30 Nov): racer8899 alone in a C
room with a 2023 F1 RB19; the other player never connected.

So it happens in every direction (C car in B, B car in A, A car in C) and
with cars that belong to no league's group at all. One of them finished a
ranked C race in a hypercar.

### The players' histories

- **Ditt:** six races, all in C. NASCAR at 12:30 UTC, F1 at 13:05. Their
  phone moved to A between the two races; the server kept them in C. With
  so few finished races, A is locked for Ditt on the server.
- **racer8899:** ten races, all C, all NASCAR until the F1 race. Same
  pattern as Ditt.
- **Racer dd44:** C on 28 Nov, B from 18:39 UTC on 28 Nov, A from 14:46
  UTC on 29 Nov. In the first A race they still drove their B car; in the
  next one they drove an F1. Here the server moved first and the phone's
  car list lagged behind.

## Why the server lets it through

1. **Public rooms are split by the league CC last served, not by the
   car.** MP's `join()` keys a public room by `league_of()`: the `served`
   value in `data/rr3-omp-leagues.json` for the member (CC writes it at
   each 10536 schedule answer, and on a Race Now MemberStatus 10548 tap
   it accepts). It falls back to league 1 (C) when the phone has no
   member id, when another connection has the same member id, or when the
   file has no entry.
2. **The car is checked against a league only in private rooms.**
   `game_message()` runs `car_refused()` only for `c.room.private`
   (invites, v0.39) and custom rooms (v0.43). In a public room the only
   check is `--cars` (the car exists in the game at all, v0.22).
3. **The phone picks its car from its own idea of the league.** That is
   `omp+0x1a8`: the league of its last 10536, or the card's last tap
   (`docs/details/omp-league-details.md`). Several ways it can differ from
   CC's `served`:
   - **A tap on a locked league.** CC refuses a locked 10548 tap and keeps
     the old league (`docs/omp-league-card.md`, "The tap"), but nothing
     tells the phone, which goes on to car select in the league it
     tapped. Fits Ditt and racer8899 (C to A, A locked), **if** their
     card let them tap A. Not confirmed.
   - **A stale car list.** The phone's list is from its last sync, up to
     20 minutes old; omp-league v3 fixed this only for the invite popup.
     Fits Racer dd44 (server already A, phone still B).
   - **Builds without the league patches, and iPhones,** pick from
     whatever their car select offers; the "no league" cars (Jesko, M4
     GT3, 240Z), all on default "Racer xxxx" names or new accounts,
     suggest this. Not confirmed (builds aren't on the public API).

## Fix (proposed, see the issue)

**Done (Tom, 2026-12-01: refuse only):** `rr3_cc_server.py` v6.88
writes `--omp-league-cars`; `rr3_mp_server.py` v0.51 refuses a public
join (or a later car) outside the room's league with 47. Moving a phone
to its car's league is not done: CC's race league, pay, tracks and
contact all come from the served league. Docs:
[multiplayer.md](../docs/multiplayer.md), "Cars of another league in
public rooms". The proposal as first written:

Server side, so it covers every build and iPhones:
- CC writes the current window's car group per league to a file, as it
  already does for custom rooms (`--custom-rooms-cars`).
- MP checks the car on a public OMP join against the group of the room's
  league. A car of another league that is unlocked for the player → that
  league's room (CC then settles and pays that league). Otherwise →
  refused with 47 (room unavailable), as private rooms do, and logged.

Open questions for the issue: whether 4 (car) always arrives before 36
(join) on a public join; whether a locked row can start Race Now on the
card; reseat or refuse for an unlocked league.

## Can the card start Race Now in a locked league? (2026-12-01)

Static only: our own patch sources and CC, no disassembly.

**No.** The tap code (`tools/asm/rr3_omp_leaguecard.s`, `tap_names`;
the iPhone port `ios/tools/asm/rr3_ios_omp_leaguecard.s` is the same)
acts on `ONLINE_MP_LEAGUE_BTN_n` only when the schedule is synced
(`omp+0x1cc` = 4) and bit n-1 of `omp+0x80` (10536 field 41) is clear.
Otherwise the tap goes to the handler's end and nothing happens. Only an
open row writes `omp+0x1a8` and goes on to Race Now.

**CC's locks match the league it serves.** For a card build, field 41
is `OmpLeagues.locked(dmember, races)` with the same `races` and member
(the link group's primary) that `serve()` uses. Guests get locks by
their race count too. A lock bit only goes away when a league opens,
and opened leagues never lock again, so a stale field 41 is stricter, not
looser. One exception: an admin removing or changing a `force`. The
phone keeps the forced league open until its next sync, while CC may now
call it locked (testers only).

**Builds without the card** get the served league's group in fields 4-6
three times and no locks, so their car select can't offer another
league's cars through the card at all.

**So Ditt's and racer8899's F1 were probably not a locked tap.** Ways that
fit the races and the code, which only the box logs can tell apart:
1. **A was open on CC** (more finished races than their public list
   shows, or linked to a member who has A). The phone tapped A, but the
   tap's MemberStatus 10548 didn't reach CC before MP seated them (CC
   busy, or the request failed), so `served` stayed C and MP used C.
2. **MP's league 1 fallback:** no member id within 2 s of the join, or
   the same member id on another live connection (a stale one from an
   earlier session). MP then uses league 1 whatever CC served.
3. **Racer dd44** (B car in an A room) fits a rematch: their 20th
   finished race opened A, the next sync served A (automatic pick), and
   the rematch on the results screen kept the B car.

All three are now caught by MP v0.51 (the car is refused), whatever the
cause.

## Still needed from the box

MP and CC log lines around 13:04-13:06 UTC on 2026-11-29 (Ditt) and
02:37-02:39 UTC on 2026-11-30 (racer8899): their 10548 (`card pick
league N`, accepted or refused, or none at all), their 10536 (`league N;
… league card, locked [...]`: what the card showed them), their build,
and MP's join line (room league, or "without a member id").
