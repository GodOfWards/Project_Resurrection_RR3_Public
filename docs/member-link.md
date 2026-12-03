# Linked members: one player on two phones

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Details: [details/member-link-details.md](details/member-link-details.md).
Design: issue #979 (decisions D1–D17). Research:
`analysis/member-link.md`. Patches: #1098 (CC), #1099 (MP).

## What it is

A player with two phones (or a phone and a tablet) can play as **one
player** on both. Each phone keeps its own member id, key, secret and
login, so a problem on one phone can still be traced to that phone. The
phones' member ids are **linked** in a group of at most 3. Everything
about the player is then shared: the name, best times and ghosts,
friends, mail, the WTT prize, bans. The leaderboard shows the player once.

The shared data is kept under the group's **lowest member id** (the
primary), so no data file changes shape.

## Status (CC v6.59, MP v0.40)

| Part | State |
|---|---|
| Link groups, shared data for game syncs and the site | in CC v6.56, not deployed |
| Admin link and unlink (`/prr/api/member/link`, `/prr/api/member/unlink`) | in CC v6.56, not deployed |
| Bans and shadowing per group, one name rule, one WTT prize, daily clears per group | in CC v6.56, not deployed |
| A member move onto a linked phone (#979 D10) | in CC v6.56, not deployed |
| Cloud saves shared by the group (one career, D4); career choice at link time (D2) | in CC v6.57, not deployed |
| OMP in CC: league, rating, race counts, Top 10, a player's matches per group | in CC v6.57, not deployed |
| OMP in MP: bans, names and leagues per group, an invite admits every phone of the group, one phone per group in a room (D5, D11) | in MP v0.40, not deployed |
| Link code, Join, Unlink this phone and the list of phones on the dashboard (D6, D8, D12) | in CC v6.58 and `tools/prr_site/index.html`, not deployed |
| Upload on close, start check (lib) | #1097 |

One career for the group needs the lib side too (#1097: upload on close,
start check after every start). Without it a phone uploads only every
12 h or from Settings, and is offered the other phone's career only in
Settings > Cloud Save.

## How a player links two phones (the site)

On the dashboard (`/dashboard/`, opened from the game on each phone:
**Settings › PRR Friends / Login**), under **Friends › Your phones**:

1. Phone A: **Link another phone**. A code `XXXX-XXXX` shows; it works
   once, for 10 minutes.
2. Phone B: type the code under **Join**, tap **Check**. The page shows the
   name that is kept and how many times and friends; if both phones have a
   career, it asks which one to keep (the other stays on the server).
3. **Link this phone.** Then close and reopen the game on both phones.

**Unlink this phone** takes only the phone you're on out: it keeps its
login and starts as a new, empty player. A lost or sold phone is removed
by an admin (below). Limits: 5 codes a day per phone; 10 wrong codes an
hour, then wait. Refusals the page shows: already linked, the other
group is full, a phone is in an online race or lobby, a wrong or expired
code, the phone's own code.

## How an admin links two phones (CC running)

Same key and style as the member move ([member-move.md](member-move.md)):
`X-PRR-Admin` with the admin key, a dry run first.

```bash
cd /srv/rr3 && curl -s -X POST http://127.0.0.1:62002/prr/api/member/link \
  -H "X-PRR-Admin: $(cat data/prr-admin.key)" -d '{"from": 900025, "to": 1001}'
```

The dry run answers `counts` and `lines` (what would merge, as the move
shows them), `group`, `primary` and `careers`: the newest cloud save of
each side (`from`, `to`: member and upload time). Then the same with
`-d '{"from": 900025, "to": 1001, "apply": true, "keep": "to"}'`. `keep`
(`"from"` or `"to"`, the player's choice) is needed when both sides have a
career: the kept one becomes the group's newest version, so the other
phone is offered it at its next start; the other career is copied to
`data/saves/<member>/link-kept-<UTC>/` (never offered or deleted by
rotation; an admin can restore it).

`from` joins `to`'s group. Refused (409, nothing written): `unknown`,
`same`, `already-linked`, `linked-elsewhere` (FROM is in another group),
`group-full` (3 phones), `in-omp-room` (unless `"force": true`),
`keep-career` (both have a career and no `keep`, or `keep` names a side
without one).

Unlinking (a lost or sold phone): `POST /prr/api/member/unlink
{"member": 900025}`, dry run first. The phone that leaves keeps its member id
and **starts empty**; the group keeps the name, times and friends. If the
lowest id leaves, the shared data first moves to the next id.

Every applied link or unlink backs up the files it rewrites to
`data/member-moves/<time>-<from>-<to>-link/` (or `-unlink`) and adds a row
to `data/rr3-member-moves.jsonl`, like a move. Undo: put the backed-up
files back with CC stopped (as for a move) and edit
`data/rr3-member-links.json`.

## Online races (MP)

MP (`rr3_mp_server.py` v0.40) reads the same links file (`--member-links`):

- A ban on one phone (`member N` in the blocklist) keeps every phone of
  the group out of online races.
- The name in the race and the league are the group's.
- An invite to the player reaches all of their phones: whichever phone
  opens it can join.
- **One phone per group in a room or race.** While one phone is in a
  lobby or racing, another phone of the group trying to join gets "room
  unavailable". It can join once the first phone has finished the race,
  left it, or disconnected.

## What stays per phone

Key, secret, attestation, website login and sessions, logs, the build
gate, the member id the game sees, cloud save uploads (each phone's own
folder: support sees which phone sent which version), OMP results (the
member that raced), status counters.

## Both phones played at the same time (D12)

The phone that closes last uploads the newest version. The other phone is
offered it at its next start ("Current unsaved progress will be lost"); if
the player accepts, that phone's session since its last upload is lost.
Two careers can't be merged.
