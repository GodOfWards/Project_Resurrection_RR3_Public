# Member move: give a player back their member id

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** `tools/rr3_member_move.py` v1.0, used once on devel's box
(2026-11-03: Tom's A32, 1025 → 1001, confirmed: the phone syncs as 1001;
again the same day after the A32 moved to Tom's own-key b50, 1028 → 1001,
confirmed: `player b5e7..` syncs as `member 1001`). The tool was not on
the box the second time: copy it each time (step 3).
**New, untested on the box:** `rr3_cc_server.py` v5.91 does the move
itself while it runs (`POST /prr/api/member/move`, #275 Part A), with the
same rules as `rr3_member_move.py` (v3; v4 has the same move rules), which it imports. Nobody else is
logged out and CC never stops. The CLI is kept for a move with CC stopped.
Tests: `tools/tests/rr3_member_move_test.py`,
`tools/tests/rr3_cc_member_move_test.py`. Recovery by the player (proof of
ownership) is #275 Part B (open).
Every step and rule: [details/member-move-details.md](details/member-move-details.md).

## Why a player gets a new member id

`rr3_cc_server.py` knows a player by a **player key**, an HMAC of the
phone's Android id (the Synergy id only if there is none). Android gives an
app a different Android id **per APK signing key**. So the same phone gets
a new key, and a new member id, after:

- an APK signed with another key (own-key build ↔ devel-signed build);
- a factory reset or a new phone.

A reinstall of an APK with the same signature keeps the Android id.

## Who may be moved

**Only with proof** that the player owns the old member id. Knowing the
number or the username is not proof. Until #275 decides how players prove
it (recovery code, Discord link, the old `prr_secret.dat`), moves are done
by an admin, case by case.

## How, with CC running (v5.91)

`rr3_member_move.py` (v3 or v4) must sit next to `rr3_cc_server.py`: CC imports
it at start (without it the endpoint answers 503). The admin key is
`data/prr-admin.key` (`--att-admin-key`), the same secret as
`/prr/api/att/check`.

1. Find both ids, as in step 1 below (NEW = FROM, OLD = TO).
2. Dry run (nothing written), on the box:
   ```bash
   cd /srv/rr3 && curl -s -X POST http://127.0.0.1:62002/prr/api/member/move \
     -H "X-PRR-Admin: $(cat data/prr-admin.key)" -d '{"from": 1025, "to": 1001}'
   ```
   The answer has `counts` and `lines` (what the CLI prints) and `held_ms`.
3. If the counts look right, apply: the same with
   `-d '{"from": 1025, "to": 1001, "apply": true}'`. The answer adds
   `to_after` (TO's times, ghosts, mail, friends and username afterwards)
   and `backup` (the backup folder).
4. Verify as below (step 5): the player restarts the game; `cc.log`
   shows the same `player xxxx..` as `member 1001`.

**Refused** (409, nothing written): `same` (FROM = TO), `unknown` (an id
that doesn't exist or was already moved), `moved-from-exists`
(`saves/TO/moved-from-FROM/` is already there), `in-omp-room` (FROM or TO
is in an MP lobby room, from MP's live status, or in an open OMP match).
`"force": true` moves anyway while in a room. Their open match and
invites are then dropped. Other answers: 401 wrong `X-PRR-Admin`, 400 a
bad body, 503 off (no admin key, or `rr3_member_move.py` missing).

**What others notice:** nothing. The move runs holding CC's server lock and
then the cloud saves lock, so every request waits as long as for an
ordinary save. Only FROM's and TO's website sessions end. An upload of
theirs already under way (ghost or cloud save) gets CC's usual 404 for an
unknown slot.

**Backup and log:** before writing, CC copies every file the move
rewrites, and every ghost `.bin` it moves, replaces or deletes, to
`data/member-moves/<UTC time>-<FROM>-<TO>/`. Paths are kept as under
`data/`, and `files.json` lists where each file came from. `saves/` is
renamed, not copied. One row per move goes to
`data/rr3-member-moves.jsonl` (time, FROM, TO, counts, backup folder).
`cc.log` gets one line. Answers and the log hold counts only: no player
keys, no secrets, no other member ids.

**Undo (rare, by hand):** stop CC, copy the backup folder's files back over
`data/` (as `files.json` lists them), rename
`data/saves/TO/moved-from-FROM/` back to `data/saves/FROM/`, start CC.
Ghost files the move put under TO that TO didn't have before stay on disk
but aren't in the restored index (harmless).

## How, with CC stopped (the CLI)

1. Find both ids: the player's new id is in `cc.log` (`member NNNN`) after a
   sync from the new phone. Check what each has (counts only):
   ```bash
   cd /srv/rr3 && python3 -c "
   import json
   m=json.load(open('data/rr3-members.json'))['members']; by={v:k for k,v in m.items()}
   t=json.load(open('data/rr3-leaderboard.json')); u=json.load(open('data/rr3-usernames.json'))
   for i in (1001,1025):
       k=by.get(i); print(i, k[:8] if k else None, 'times', sum(k in e for e in t.values()), 'name', u.get(k))"
   ```
2. Note CC's command line and back up:
   ```bash
   pgrep -fa rr3_cc_server.py
   ```
   ```bash
   cd /srv/rr3 && tar czf ~/rr3-before-move-$(date +%F-%H%M).tgz data server.key
   ```
3. Copy `tools/rr3_member_move.py` to `/srv/rr3` (as in
   server-box.md), stop CC and do a dry run (NEW then OLD id):
   ```bash
   cd /srv/rr3 && pkill -f rr3_cc_server.py; sleep 2; python3 rr3_member_move.py 1025 1001
   ```
4. If the counts look right, apply (v2 also writes the backup folder and
   the log row above), then start CC with the line from step 2:
   ```bash
   cd /srv/rr3 && python3 rr3_member_move.py 1025 1001 --apply
   ```
5. The player restarts the game. Check `cc.log`: the same `player xxxx..`
   now shows `member 1001`. Website sessions are gone (CC restarted): the
   player logs in again from the game.

CC is down for the move (a minute). MP needs no restart in either way: it
re-reads the members, usernames and leagues files when they change.

## What the move does

The phone's current key gets the old id; the old key is retired; the new
id stays unused (ids are never reused). Where both have a best time or a
ghost on an event, the faster wins. The old id's username is kept; the
phone's current website secret is kept. Friends, requests, mail and the
shadowed list move to the current key. Pending ghost uploads are dropped.

**Username claims** (v2, #178): if the old id holds a username claim (or
shows a name with a suffix, `Name (2)`), it keeps it. Otherwise the new
id's claim goes to the old id. The new id's own claim is freed.

**OMP** (v2): the old id's league (pick, served) is kept, else the new
id's moves to it. Open matches and invites holding either id are dropped.
Settled results (`rr3-omp-results.jsonl`) stay under the id they were
raced with.

**Race history** (v3, CC v5.93, #638): the moved id's lines in
`rr3-race-history.jsonl` (every result the game uploaded) become the kept
id's, so the player's own results follow them, like their best times.

**Cloud saves** (`rr3_member_move.py` v1.1): the old id's saved versions
stay as they are, so the game keeps offering the old career, which is
usually what the player wants back on the new phone. The new id's
versions are kept apart in `data/saves/<old id>/moved-from-<new id>/`,
never offered. An admin can still bring one back with
`rr3_cloud_preset.py promote`. Picks of ready-made saves from both ids
count toward the daily limit.

**Linked phones (CC v6.56, #979 D10):** a move onto a member that is in
a link group keeps it in the group; what FROM brought joins the group's
shared record. FROM must not be in a group (`from-linked`: unlink it
first). See [member-link.md](member-link.md).

**v4 (#1098, for linked members #979):** the merge is split into one
helper per data store, with a mode that retires nothing (`link=True`), for
linking two phones as one player. A move does exactly what v3 did. Nothing
calls the link mode yet; details in
[member-move-details.md](details/member-move-details.md#the-link-mode-v4).

## Undo

With CC running: see "Undo" above. With the CLI: stop CC, unpack the
backup from step 2 over `/srv/rr3`, start CC (or use the CLI's
backup folder as above).
