# Member move: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Summary: [member-move.md](../member-move.md). Tool:
`tools/rr3_member_move.py` v4 (a module and a CLI); in CC:
`rr3_cc_server.py` v5.91 `POST /prr/api/member/move` (#275 Part A).
Tests: `tools/tests/rr3_member_move_test.py`,
`tools/tests/rr3_cc_member_move_test.py`. Player recovery: #275 Part B.

## Player keys and member ids

- `player_key()` in `rr3_cc_server.py`: `private_player_key(server.key,
  "a", android_id)`, or `"s", synergy_id` when the header has no Android id.
  The key is `h:` + HMAC-SHA256, so the file can't tell which id it came from.
- `Times.member_id()`: a key without an id gets `next` (from 1000) on first
  contact. Ids are never reused.
- MP (`rr3_mp_server.py`) reads `rr3-members.json` and `rr3-usernames.json`
  and re-reads them when their mtime changes.

## Files the move changes (all in `data/`)

`OLD` = key of the old id (TO), `NEW` = key of the new id (FROM).

| File | Keyed by | Rule |
|---|---|---|
| `rr3-members.json` | key → id | `NEW` → TO; `OLD` removed; `next` kept (FROM never reused) |
| `rr3-leaderboard.json` | event → key → `{time_ms, …}` | per event: `OLD`'s entry if `NEW` has none or `OLD` is faster or equal; else `NEW`'s; the result under `NEW` |
| `rr3-usernames.json` | key → name | `OLD`'s name moves to `NEW` if it has one (replaces `NEW`'s); else `NEW`'s stays |
| `rr3-mail.json` | key → `[{time, event, sender, …}]` | both boxes merged under `NEW`, one mail per event (the latest), newest first; every `sender` `OLD` → `NEW` |
| `rr3-friends.json` | `friends: [[a, b, t]]`, `requests: [[from, to, t]]` | `OLD` → `NEW`; self-pairs dropped; duplicate pairs keep the earliest `t`; a request between two friends is dropped |
| `rr3-secrets.json` (0600) | key → secret | `OLD` removed; `NEW`'s (the phone's current one) kept; written back 0600 |
| `rr3-shadowed.json` | `[key]` | `OLD` → `NEW` (if the file exists) |
| `saves/` (v1.1; `--saves DIR` if CC's `--cloud-save-dir` differs) | `<member>/` versions (+ `corrupt/`); `pins.json` member → restored file; `site.json` `members` → `{optin, picks, base, on_preset, presets}`; `slots.json` `slots` / `restores` → `{member, …}` | TO's versions and pin unchanged (still offered). `FROM/` is moved as a whole to `TO/moved-from-FROM/` (kept, not offered: CC lists only files directly in `TO/`). FROM's pin dropped. FROM's `site.json` entry merged into TO's (`optin` = either, `picks` = both) and removed; its `base` and `presets` aren't carried over (their files moved). Slots and restore keys of FROM and TO dropped. If `TO/moved-from-FROM/` already exists, the tool stops before writing anything |
| `rr3-username-claims.json` (v2) | `claims`: name (lower case) → `{member, name, since}`; `taken`: member → name shown with a suffix | TO has a claim or a `taken` entry: kept, FROM's claim and `taken` removed. Else FROM's claim moves to TO (`member` = TO, `since` kept) and FROM's `taken` becomes TO's. Fits the username rule: the name TO shows is the one its claim backs |
| `rr3-omp-leagues.json` (v2) | member → `{pick, served, at, force}` | TO's entry if it has one (FROM's removed), else FROM's moves to TO |
| `rr3-omp-matches.json` (v2) | `"week:v1,v2,.."` → open match | every match whose key, starters or reports hold FROM or TO is dropped (it will not settle) |
| `rr3-omp-invites.json` (v2, 0600) | room id → `{owner, members, …}` | every invite whose owner or invitees hold FROM or TO is dropped |
| `rr3-omp-results.jsonl` | settled races | unchanged: past races stay under the id they were raced with (FROM) |
| `rr3-race-history.jsonl` (v3, CC v5.93, #638) | one 10451 result record per line (`member`, event, mode, time, …) | FROM's lines get `"member": TO` (the file is rewritten, tmp + rename, after the backup); every other line, a bad one too, is kept byte for byte. CC's re-send check moves FROM's recent records to TO. Unlike OMP results these are the player's own Time Trial / race results, like the best times, so they follow the player |
| `ghosts/index.json` | `slots`: upload key → `{player, member, …}`; `ghosts`: `<member>_<event>` → `{lap_ms, …}` | slots whose `player` is `OLD` or `NEW` dropped (and their `upload_<key>.bin`); each `FROM_<event>` becomes `TO_<event>` if TO has none or FROM's `lap_ms` is lower or equal (the `.bin` renamed over TO's), else FROM's is deleted |

Every JSON file is written to `.tmp` and then renamed over the original.
Only files whose content changes are written (and backed up).

## The module (v2)

`rr3_member_move.py` works on the files' data, by name (`FILES`, plus
`saves` = `{pins, site, slots}`; a missing part is skipped):

- `check(state, FROM, TO, saves_dir)` raises `Refused(reason)`: `same`,
  `unknown`, `moved-from-exists`.
- `merge(state, FROM, TO, saves_dir)` changes `state` in place and returns
  `(counts, ops)`. `counts` holds numbers, the username and the claim and
  league outcome. `ops` lists the file operations still to do: delete or
  move a ghost `.bin`, rename `saves/FROM`. `saves_dir` is only read (to
  count FROM's files).
- `describe(counts)`: the lines the CLI prints. `to_after(state, TO)`:
  TO's counts after the move.
- `backup(folder, paths, base)`, `op_paths(ops, dirs)`, `apply_ops(ops,
  dirs)`, `backup_folder(root, FROM, TO)`, `log_row(path, counts, folder,
  how)`.

The CLI loads the files, runs these and writes the changed files. CC
builds the same state from what it holds in memory.

## The link mode (v4)

v4 (#1098, #979 D6, `analysis/member-link.md` §3.7) splits `merge()` into
one helper per store, run in v3's order (`STORES`): `merge_members`,
`merge_times`, `merge_usernames`, `merge_claims`, `merge_mail`,
`merge_friends`, `merge_secrets`, `merge_shadowed`, `merge_ghosts`,
`merge_saves`, `merge_omp`, `merge_history`. Each takes
`(state, x, counts, ops, ctx)`; `ctx` (`Ctx`) holds FROM, TO, their keys,
the key that holds the merged record (`into`) and the key whose entries go
(`retired`). A move gives the same state, counts, ops and printed lines as
v3 (checked on 3,000 random states against v3 before the PR).

`merge(state, FROM, TO, saves_dir, history, link=True)` merges FROM into
TO **without retiring anything**, for two phones linked as one player
(nothing calls it yet; CC uses it in a later part of #1098):

| Store | Move (unchanged) | Link |
|---|---|---|
| members | FROM's key holds TO; TO's old key retired | unchanged: both keys keep their ids |
| best times | faster per event under FROM's key | faster per event under **TO's** key; FROM's entries go (`times_from_only`: events only FROM had) |
| username | TO's if any, else FROM's | the same, under TO's key; FROM's entry goes |
| claims | TO's kept, else FROM's goes to TO | the same |
| mail | one box under FROM's key; senders TO's old key → FROM's | one box under TO's key; senders FROM's key → TO's |
| friends, requests | TO's old key → FROM's | FROM's key → TO's; a pair of the two members is dropped |
| secrets | TO's old secret dropped | unchanged |
| shadowed | TO's old key → FROM's | unchanged (the group rule is CC's, #979 D17) |
| ghosts | faster under TO's id; pending uploads of both dropped | faster under TO's id; pending uploads kept |
| cloud saves | FROM's folder → `TO/moved-from-FROM/`; FROM's pin and both members' open keys dropped; FROM's site entry merged into TO's and removed | every folder, pin and open key kept; TO's site entry gets opt-in (either) and both members' preset picks; FROM's entry keeps its base and preset marks (its files stay) |
| OMP league | TO's if any, else FROM's | the same |
| OMP open matches, invites | those holding FROM or TO dropped | unchanged (a link is refused while either is in a room or match, #979 D6) |
| race history | FROM's lines → TO | unchanged (results stay with the member that raced) |

`check(..., link=True)` skips the `moved-from-exists` refusal (no folder
moves). `counts["mode"] = "link"`; `describe()` prints "members: FROM and
TO both kept (link); shared data under TO". The link-only refusals
(already in a group, group full, in a room) belong to CC.

## In CC (v5.91)

`POST /prr/api/member/move`, body `{"from", "to", "apply": false,
"force": false}` (ids > 0, flags JSON booleans, at most 1 KB),
`X-PRR-Admin` = the contents of `--att-admin-key` (`data/prr-admin.key`).
Since v5.91 CC loads that key whenever `rr3_attest.py` is present, even
with attestation off.

The handler takes the server `lock`, then `saves.lock` (the
`CloudSaves` lock), and runs `MemberMove.run()`:

1. `state()`: deep copies of `Times` (members, `data`, usernames, claims,
   `shadowed`), `Mail.data`, `Friends` (`pairs`/`requests` as the file's
   lists, `secrets`), `Ghosts` (`slots`, `ghosts`), `CloudSaves` (`pins`,
   `site`, `slots`/`restores`), `OmpLeagues.data` (read again from disk
   first), `OmpStore.open`, `OmpInvites.rooms`.
   - Since CC v7.06 (#1413), run, link and unlink call `state(members)`
     with the member ids involved: FROM, TO and TO's group primary (link:
     the group and the joining id).
   - `scope()` then limits the four large parts to what the merge can
     touch: their player keys' entries in `data`; the mail boxes of those
     keys and every box with a message they sent; the friend pairs and
     requests with one of the keys; the ghosts named `<member>_<event>`
     and the pending uploads of the keys or members.
   - `put_back_scoped()` replaces only that share in CC's data.
   - The merge itself (`rr3_member_move.py` v4) is unchanged.
   - Before, every link/check copied all of CC's data twice under the
     server lock: up to 55 s on the box. On a test of 128k times and
     122k ghosts, the copies took 1.25 s full and 29 ms scoped.
2. `check()`, then the room check: a member in a `room_list` entry of MP's
   live status (`--mp-status`, `MpStatus`) is in a `lobby`, a member in an
   open match is in a `race`. Either refuses with `in-omp-room` unless
   `force`.
3. `merge()`. A dry run answers here.
   - Race history: since CC v7.07 (#1413) the handler reads the history
     file **before** taking the locks (`history_prepare()`): it counts
     FROM's lines and, for an apply, writes the relabelled copy to a tmp
     file next to it.
   - Under the locks, `history_tail()` handles only the lines appended
     since. If the file was replaced or cut meanwhile, it does the whole
     pass again.
   - `merge()` runs with the history off; `run()` sets `history_moved`
     itself.
   - The lines are the same as `rr3_member_move.relabel_history` writes.
   - Before, the count and the rewrite ran under the lock: 42–74 s on the
     box.
4. Apply: the backup folder (`--member-moves`, default
   `data/member-moves/<UTC time>-FROM-TO/`, a `-2` suffix if taken) gets
   the changed files and the ghost `.bin` files the ops touch, with paths
   as under `data/` and `files.json`. Since v7.07, the race history is
   hard-linked into it (`history_commit()`; copied if a link fails), not
   copied, just before the relabelled copy replaces it. Then each changed part goes back into
   its object and is saved with that object's own save method
   (`save_members`, `save`, `save_usernames`, `save_claims`,
   `Friends.write(..., private=True)`, `save_shadowed`, `save_pins`,
   `save_site`, `save_slots`, `OmpLeagues.save`, `save_open`,
   `OmpInvites.save`). Then come the ops, the end of FROM's and TO's
   website sessions (`Friends.end_sessions`), and one row in
   `--member-moves-log` (`data/rr3-member-moves.jsonl`: `time`, `version`,
   `how` = `cc` or `cli`, `from`, `to`, `counts`, `backup`).
5. The answer and the `cc.log` line, after the locks are released. The
   line is `POST /prr/api/member/move FROM -> TO [(dry run)] [forced]:
   applied|dry run|refused (reason); <counts>; locks N ms -> code`.

**Lock order.** Every code path takes the server lock before the saves
lock, never the reverse. `CloudSaves` never takes the server lock.
Since CC v7.08 (#1413 F1), the cloud save PUT and GET look up their key's
member (`slot_member`, `restore_member`) under the saves lock alone,
**before** the server lock, and store or send the save after letting the
server lock go. Before v7.08 the lookup ran inside the server lock, so an
upload writing under the saves lock kept the server lock busy (up to 3.3 s
on the box). The member move is
the only code outside `CloudSaves` that takes `saves.lock`, inside
`with lock:`. `rr3_cc_member_move_test.py` checks this in the source (AST)
and runs moves, slot requests and lock users together.

**In flight.** A ghost PUT checks its slot under the server lock, and a
cloud save PUT or GET checks its key under the saves lock. So one that
arrives after the move finds its slot or key gone and gets 404, as for
any unknown slot. Whether the game handles that without a retry loop is
untested (#259).

**Not moved** (as in v1.1): leaderboard ban, hold and admin lines
(`--lb-banned`) and other member lists edited by hand, ratings, the WTT
prize-sent list, cleared times (`--times-cleared`, v5.90: FROM's clears
stay under FROM, like settled OMP results), friend details (`--friend-details`, refreshed by the
phone's next 10472), secret reset requests. An admin edits those by hand
if needed.

## Safety

- Dry run by default; `--apply` writes.
- The CLI refuses to run while `rr3_cc_server.py` runs (`pgrep -f`): CC
  holds all of this in memory and would write its own copy back. Use the
  endpoint then.
- Refuses FROM = TO, an unknown or already moved id, and an existing
  `saves/TO/moved-from-FROM/`. CC also refuses while FROM or TO is in an
  OMP room, unless `force` is set.
- Prints counts only: no keys, no other member ids.
- Leaderboard entries keep the `name` they were stored with: rows that came
  from FROM may show FROM's old name until the player sets a new best (#275
  question 5).

## First use: 2026-11-03, Tom's A32

The A32 was 1001 on an own-key APK, went to devel's signature, then back to
own-key APKs, and came back as 1025 (cause not checked: `apksigner verify
--print-certs` on both APKs). Before: 1001 had 10 best times and the name
Tom2, 1025 had 11 best times and no name. Dry run: `times: 10 from 1001
kept, 0 events where 1025 was faster`, `mail: 3 in the box, 5 sender(s)
renamed`, `friends: 0 friend(s), 2 request(s)`, `ghosts: 0`. Applied with CC
stopped (backup `~/rr3-before-move-*.tgz` on the box); after the restart
the A32 synced as `member 1001` with the same player key.
