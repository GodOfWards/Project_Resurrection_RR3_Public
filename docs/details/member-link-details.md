# Linked members: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [member-link.md](../member-link.md). Design: #979 (D1–D17).
Research: `analysis/member-link.md` §3. Patches: #1098 (parts C1, C2 and D),
#1099 (MP).
Tools: `tools/rr3_cc_server.py` v6.56 (C1), v6.57 (C2) and v6.58 (D),
`tools/prr_site/index.html` (Your phones), `tools/rr3_member_move.py` v4
(the link mode of `merge()`, [member-move-details.md](member-move-details.md#the-link-mode-v4)),
`tools/rr3_build_policy.py` v1.4 (`Blocklist.group`),
`tools/rr3_mp_server.py` v0.40 (MP). Tests:
`tools/tests/rr3_cc_member_link_test.py`, `tools/tests/rr3_mp_server_test.py`
(`check_member_links`).

## The links file

`--member-links` (default `data/rr3-member-links.json`), written to a
temporary file, fsynced and renamed on every change:

```json
{"groups": [[1001, 1025]],
 "linked": {"1001": "2026-11-25", "1025": "2026-11-25"},
 "sent": {"1001": "Tom2", "1025": "other"}}
```

- `groups`: sorted member ids, 2 to `LINK_GROUP_MAX` (3, D9). A group
  with fewer than 2 valid ids, or an id already in an earlier group, is
  skipped when the file is read.
- `linked`: when each member joined (for the site's list later).
- `sent`: D15, the name each linked phone sent last (see below).
- A missing file = no groups. CC without the file behaves as v6.55.

`MemberLinks` (CC) holds it: `group(m)` (`[m]` when not linked),
`primary(m)` (the lowest id), `refusal(a, b)`, `add(a, b)`, `remove(m)`.

Since CC v7.13 (#1413 F8), `MemberLinks` keeps an index member → group
(`_of`), so `group(m)` and `primary(m)` are a dict lookup. Before, each
call walked every group. A leaderboard answer makes about four per row
(the shadow and ban checks in `shown()`), and the box held the server
lock for 107 s on one group answer. The index is rebuilt whenever the
groups change: when the file is read, on `add` (a link, and a member move
onto a linked member) and on `remove` (unlink). `groups` itself is only
ever replaced, never changed in place. The file format is unchanged.
With the blocklist's group hook set (`Blocklist.group`, CC's default),
`Times.member_banned(m)` asks the blocklist once for `m`, since the hook
already checks the whole group. Before, it asked once per group member.

## Identity and data

The group's shared record is kept under the **primary's own key and id**,
so every file keeps its format (`analysis/member-link.md` §3.2).

`Times` gets:

| Method | Returns |
|---|---|
| `data_member(m)` | the primary of m's group, else m |
| `data_key(key)` | the primary's player key, else key |
| `group_members(m)`, `group_keys(key)` | the group's ids / keys |
| `secondary(key)` | True for a linked key that isn't the primary's |
| `is_shadowed(key)` | key or any key of its group is in `--shadowed` |

### Game sync (`answer_for`)

`key, member` stay the phone's own; `dkey, dmember` are the group's.

| Uses the phone's own pair | Uses the group's pair |
|---|---|
| new-player cap, `set_shadowed`, secrets, resets, `LIVE_SEEN`, builds, assets, update rules and callout, news and the login popup, cloud save uploads (10660/10661/22; the 47 looks at the group, v6.57), liveries, OMP (10536, 10626, 10532, 10548), race history, OMP invites (10455, the inviter), the reply's member id | time clears (D16), results (10451 `add_history`), ghost upload slots and links (10695, 10694), ghost download (10476: `want` 0 and any asked id mapped), mail (10459), friends' board (10486), Ghost Challenge rows (10516: an asked linked id gets its group's row under the id asked), friends' results (10419), invite friendship check, WTT prizes (10781, D2: once per group), social friends (10556), friends' details (10472), leaderboards and bands (10477, 10484) |

Race history stays under the member that raced, like settled OMP results.

### Website (`web_answer`)

`me` / `my_member` stay the phone's own (session, logout, admin, the
member id in `/api/me`, cloud save; v6.57: `me/league` uses the group's). `dme` / `dmember` are the
group's: the name and `name_taken` in `/api/me`, `me/times`, admin
`times` (any id given), clear restores, friends, requests and search. A
search lists a group once (its primary); a friend request to a linked id
goes to the group, never to the group itself.

`Times.display_name(key)` maps the key to the group's first, so every
name shown (OMP pages, replays, invites, mail) is the group's.

## Group rules

- **Bans (D5).** `Times.member_banned(m)`: an `--lb-banned` line or a
  blocklist `member N` rule on any member of m's group. `Blocklist.group`
  (rr3_build_policy v1.4) is set to `Times.group_members` at start, so
  every `blocklist.member()` check in CC (sync, login, site) covers the
  group. IP rules, the build gate and attestation stay per phone.
  `--lb-testers` stays **per phone** (v6.59, Tom 2026-11-25; v6.56–v6.58
  covered the group): only the listed member id. Because the group's
  times sit under the primary's key, a tester that is the group's primary
  hides the group's record and gets no WTT prize; a tester linked as a
  secondary phone hides nothing.
- **Shadowing (D17).** `hide_kind` uses `is_shadowed`: one shadowed phone
  hides the group's rows. `--shadowed` itself stays by key.
- **Username (D15).** For a linked phone, `set_username` first compares
  the name with `sent[member]`. The same as last time: nothing happens.
  Different: `sent` is updated and the name is claimed for the group (the
  primary's key and id). So two phones with different stored names don't
  flip the name on every sync. At link time `sent` gets each phone's
  current name (the name it chose while held by another, else its shown
  name without the " (N)" suffix), so the first sync after the link isn't
  a rename.
- **Daily limits (D16).** Time clears count under the group's member;
  friend requests and the friends cap under the group's key (Friends is
  keyed by the data key). Preset picks per group: see Cloud saves (v6.57).
- **WTT prizes.** `prize_reply(dmember, dkey)`: one per group.
- **Counters (D17).** Status, live and metrics keep counting phones.
- **Admin held-time actions.** `admin_act` and `apply_actions` map the
  member id to the group's; an admin's "mail" goes to their group's box.

## Admin link: `POST /prr/api/member/link`

Body `{"from": A, "to": B, "apply": false, "force": false}`, header
`X-PRR-Admin` (the same key and checks as the member move: 401, 400, 405,
413, 503). Runs holding the server lock, then the cloud saves lock.
Since CC v7.06 (#1413) it copies only the members' share of the data
(`state(members)`; [member-move-details.md](member-move-details.md),
step 1), also for the site's `me/link/check`.

1. Refusals (409, nothing written): `unknown` (an id with no key),
   `same`, `already-linked`, `linked-elsewhere` (A is in another group),
   `group-full`, `in-omp-room` (A or any of B's group in an MP lobby room
   or open match; `force` skips it).
2. The new primary is the lowest of A and B's group. If it is A, B's
   group record merges into A; else A merges into the group's primary.
   `rr3_member_move.merge(..., link=True)`: times (the faster per event,
   and the events only one had), username (TO's if any), claims, mail,
   friends, ghosts (the faster, files renamed), OMP league, site preset
   picks go under the primary's key and id. Nothing is retired: keys,
   secrets, sessions, ghost upload slots, saves folders and pins, open OMP
   matches and invites, race history and the shadowed list stay.
3. Dry run: answers `counts`, `lines`, `group`, `primary`.
4. Apply: backup of every file that changes plus the links file to
   `data/member-moves/<UTC>-<from>-<to>-link/` (`files.json`), the state
   written back, ghost files moved, the group added, `sent` filled,
   one row in `data/rr3-member-moves.jsonl` (`"how": "cc-link"`, counts
   with `"mode": "link"`).

## Admin unlink: `POST /prr/api/member/unlink`

Body `{"member": M, "apply": false, "force": false}`.

- `not-linked` (409) when M has no group; `in-omp-room` unless `force`.
- M is a secondary: nothing moves (it holds no data); M leaves the group.
- M is the primary: the shared record first moves to the next lowest id
  (`merge(M, next, link=True)`), then M leaves.
- A group left with one member is dissolved. M's `linked` and `sent`
  entries go. M keeps its id, key and secret and **starts empty** (D8).
- Backup and log row as for a link (`-unlink`, `"how": "cc-unlink"`).

## Member move inside a group (D10)

`POST /prr/api/member/move` (v5.91) adds:

- `from-linked` (409): FROM is in a group (unlink it first).
- TO in a group and not its primary: after the usual move, TO's record
  (what FROM brought) merges into the group's primary
  (`merge(TO, primary, link=True)`); the answer adds `group` (primary,
  counts, lines). TO keeps its group membership; `sent[TO]` becomes the
  name the new phone sends.
- TO is the primary: FROM's data merges straight into the group's record.

## Cloud saves of a group (v6.57, D2, D4)

Uploads stay per phone (`saves/<member>/`, retention per member, #979 D7).
`link_group()` / `link_primary()` (module helpers over `LINKS[0]`, the
Times) give CloudSaves the group.

- **47 (`list_reply`).** Candidates: every stored version of every
  member of the asking phone's group, newest first by file name (UTC
  time); the first that passes `save_check` is offered (one row, as
  before). Meta:
  - uploaded by **another** member of the group and newer than the asking
    phone's own newest file: `SAVE_META_OTHER` =
    `G=,Ver=14.0.1,EventComp=999999`. `EventComp` above the local count
    makes the game's start check offer the download, once per save id
    (`analysis/member-link.md` §2.3). No `RegComp`, so no % line.
  - the asking phone's own (or older than its own newest): empty meta, the
    v5.65 row ("Last Uploaded"), no prompt.
  The restore key gets `"src": <uploader>` when the uploader isn't the
  asking phone. A restored phone then uploads the same save as its own
  newer version, so it isn't offered again.
- **GET /save/<key>** reads the uploader's folder; the pin goes to the
  uploader (`pins.json` under the uploader), so rotation can't delete an
  offered file.
- **`may_restore`:** any member of the group in `--cloud-save-restore` or
  opted in on the site (`--cloud-save-restore-all` as before).
  `site_optout` clears the opt-in of every member of the group.
- **Preset picks (D16):** counted on the primary's site entry
  (`SAVE_PRESET_PICKS` per 24 h for the group). The link merges both
  members' picks there (`merge_saves`, rr3_member_move v4). `base`,
  `on_preset` and preset marks stay on the phone's own entry (its files).
- The site's Cloud save page lists the phone's own uploads (unchanged).

**Career at link time (D2).** `POST /prr/api/member/link` answers
`careers`: the newest good version of FROM and of TO's group
(`CloudSaves.newest`). With both present, apply needs `"keep": "from"` or
`"to"` (else 409 `keep-career`). `CloudSaves.keep_career`:

1. the career not kept is copied to
   `saves/<its uploader>/link-kept-<UTC>/<file>` (a subfolder: `stored()`
   lists only the member's folder, so it is never offered or rotated);
2. the kept file is stored again as its uploader's newest version
   (`store(..., again=True)`: also when it is already that uploader's
   newest), so it is the group's newest and the other phone is offered it
   at its next start.

## OMP in CC (v6.57)

Settled records keep the member that raced. Queries map:

| Where | Group rule |
|---|---|
| `OmpStore.races_finished(m)` | rooms where any member of m's group is a valid finisher (each room once) |
| `OmpStore.member_records(m)` | the group's records (union of `by_member`) for `my_matches` and `player/<pid>/matches` |
| `own_row(rec, m)` | the row of any member of m's group |
| `OmpStore.top()` | counts summed per primary; rebuilt when a group changes (`links_version()`) |
| `players?q=` | a group once (its primary) |
| `OmpRatings.rating(m)` | the primary's rating; `rate()` stores under the primary |
| 10536 league and card, 10548 card pick, `me/league` GET/POST | the group's member (`dmember`) |

A rating a secondary had before the link stays in the table unused (the
group's rating is the primary's). Invites (10455, `me/invites`) and the
one-phone-per-room rule (D11) are MP's (below).

## OMP in MP (`rr3_mp_server.py` v0.40, #1099)

CC doesn't copy the group's name or league into each member's entry, so
MP reads the links file itself.

**`MemberLinks` (MP).** `--member-links` (default
`data/rr3-member-links.json`, the file CC writes; `off` = no groups). Only
`groups` is read, with CC's rules: sorted ids >= 1000 (`LINK_FIRST_MEMBER`),
groups of 2 or more, an id already in an earlier group skipped. Read again
when its mtime changes, as the members, usernames, leagues and invites
files. A missing or bad file = no groups (MP behaves as v0.39).
`group(m)` (`[m]` when not linked) and `primary(m)` (the lowest id).

| Where | v0.39 | v0.40 |
|---|---|---|
| Blocklist `member N` at message 29 (D5) | the phone's own id | any member of its group: `Blocklist.group = links.group` (rr3_build_policy v1.4), set when the server starts |
| `Names.name(m)` (roster, replay header) | m's key | the primary's key: the group's name, as CC's `display_name` |
| `Leagues.league(m)` (room split, private room league) | m's `served` | the primary's `served` (CC stores the group's league there, v6.57) |
| `Invites.members(room)` | the listed ids | every member of each listed id's group |
| Joins (36 public, 39 private; D11) | - | refused while another phone of the group is in a room |

**One phone per group (D11).** `Server.group_busy(addr, c)`: another
connected phone whose member id is in c's group (not c's own id: the same
id twice is v0.11's rule, sent as no member) and whose room still holds it:
in `room.players`, not in `room.gone` (dropped, idle, grid timeout) and not
in `room.done` (a real 14 or a 15). A filling room, a private room and a
locked or started race all count; a finished race doesn't, so the other
phone can join the next one while the first is on the results screen.

- Public join (36, also a join held for its 29): 47 `ROOM_UNAVAILABLE`,
  logged `OMP join from <addr> (event E) refused: member M is linked to
  member N, which is in a room or a match`. The phone stays out of every
  room.
- Private join (39): the same 47 with the usual `refused: ...` line. When
  the refused phone is the room's host, the room is closed ("its host was
  refused"), since nobody else can start it.
- 47 on a public join is untested in game: the lib's listener for 47 shows
  the PresetCup error `FAILED_TO_JOIN_MATCH` / `ROOM_UNAVAIABLE`
  (`analysis/online-multiplayer.md`, message table); seen so far only for
  private rooms.

What stays per phone in MP: the member id in the roster and the unique id
(flag bit 9), `--laps-file` rows, replay players, `--private-rooms` and
`--status-file` member ids. CC maps them to the group when indexing.

## The site (v6.58, D6, D8, D12)

All under `/prr/api/`, with the login cookie; POSTs need `X-PRR: 1` and a
body under `WEB_BODY_MAX`. `web_answer` checks the login and the blocklist
(a blocked phone can't link) and hands the call over as `LINK_DEFER`; the
handler runs `link_answer()` holding the server lock, then the cloud
saves lock (as the admin endpoint). Answers carry no member ids, keys or
IPs; `cc.log` has the ids as for the admin link.

| Call | Does |
|---|---|
| `GET me/links` | `{"phones": [{"this", "model", "linked", "seen"}], "max": 3, "code_expires"}`; `phones` is empty when the phone isn't linked |
| `POST me/link/code` | a new code for this phone: `{"code": "XXXX-XXXX", "expires"}`; replaces its open code; 409 when its group is full; 429 after 5 in 24 h |
| `POST me/link/check {"code"}` | the dry run of this phone joining the code owner's group (`MemberMove.link`, no apply): `{"name", "times", "friends", "careers": {"this", "other"} (upload times or null), "phones"}`. The code stays open |
| `POST me/link/join {"code", "keep"}` | links (`MemberMove.link`, apply; `keep` `"this"` → `"from"`, `"other"` → `"to"`); the code is used up: `{"ok", "phones"}` |
| `POST me/unlink` | this phone leaves its group (`MemberMove.unlink`, apply) |

Refusals keep `MemberMove`'s reasons, worded for players (`LINK_REFUSED`):
409 for a link refusal, 429 for the limits, 400 for a bad body or `keep`.

**Codes (`LinkCodes`, in memory).** `CODE_ALPHABET` / `CODE_LEN` as the
login codes (8 signs, ~40 bits), shown as `XXXX-XXXX`, typed in any case,
with or without the dash or spaces (`normal_code`). Only the SHA-256 is
kept, with the owner and the expiry (`LINK_CODE_TTL` 600 s). One open
code per member; `LINK_CODES_PER_DAY` 5; `LINK_TRIES` 10 wrong codes per
`LINK_TRIES_S` 3600 per member typing, then 429 even for a right code.
A restart drops open codes. This phone's own code is refused.

**Phones' models.** `ua_model()` reads the model from the site's
Android User-Agent (`Android 14; SM-A325F Build/…`); the game's browser
sends one. `MemberLinks.seen` `{"<member>": {"model", "day"}}` is updated
on the site's link calls of a linked phone (and on code and join), saved
only when it changes, and dropped when the phone leaves.

**Page.** `tools/prr_site/index.html`, Friends view (logged in): Your
phones, Link another phone, Join (Check, then the career choice when both
have one, then Link this phone), Unlink this phone (with a confirm), and
the D12 note. Devel pastes the page's body into the Jekyll dashboard as
usual (`docs/prr3-site.md`).

## Not in this part

- Recovery code (#275 Part B) can reuse `LinkCodes`.
