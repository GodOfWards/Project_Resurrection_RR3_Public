# Race Teams on our server (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Summary: [../race-teams.md](../race-teams.md). Research:
[../../analysis/race-teams.md](../../analysis/race-teams.md) (§6 the team
messages, §6a the wall, §7a why challenges need no lib patch). Issue #1115
(option A; wall design decided 2026-12-02).

## 1. Where it lives

`tools/rr3_cc_server.py` v6.71 (v6.92: the team type, §2a; v6.94: the
wall and word list, §2b), class `RaceTeams`, option `--race-teams FILE`.
Called from `answer_for` for the Race Teams subsyncs listed in
`RT_TEAM_TYPES`, and with `--race-teams-wall` also 10689 and 10690
(`RT_WALL_TYPES`, classes `RaceTeamWall` and `RaceTeamWords`). Without
the option nothing changes (every Race Teams subsync is only named in the
log, as since v6.61). `--race-teams-wall` and `--race-teams-words` refuse
to start without `--race-teams`.

- **Who is who.** The Race Teams member id (RT id) the phone stores is the
  CC member id. A linked phone uses its group's member id and name.
- **The probe first.** Members listed in the `--race-teams-test` file keep
  getting the probe's answers for 10673, 10675 and 10676.
- **Names.** The member list shows each member's CC display name (the
  `--names` file, else the in-game username), saved in the file's
  `"names"` when the member creates, joins, or sends any Race Teams
  message while in a team.

## 2. The file

JSON object; keys starting with `_` are comments and are kept.

| Key | Meaning |
|---|---|
| `max_members` | members per team, 1..100 (default 20) |
| `creators` | member ids allowed to create a team; empty = anyone |
| `next_team` | the next team id (from 1000; never below the highest id + 1) |
| `teams` | `{"id": {"name", "tag", "motto", "description", "public", "leader", "members", "created"}}` |
| `names` | `{"member id": "name"}`, written by the server |
| `flags_fixed` | v6.92: `true` once the v6.71 flags were turned round (§2a). A file without teams starts with it. |

`"public"` in the file still means public (`true` = anyone may join).

Checks: name and tag non-empty and unique (ignoring case), a member in one
team only, the leader a member, at least one member. Written atomically
(`.tmp`, then `os.replace`, mode 0644) after every change. A bad file
keeps the last good copy answering, and create, join, leave and edit are
refused (create 3, join 3, leave result 1, edit no change) until it is
fixed, so it is never overwritten.

## 2a. The team type (v6.92 fix)

The u32 after the four strings of the create request (10670), the one
after the strings of the edit request (10682), and the u32 the team list
(10669) sends per team is the **team type: 0 = public, 1 = private**.
v6.71 took it as a "public" bool (1 = public, inferred). The box showed
that this was wrong (2026-12-01, #1115):

| Seen | Count |
|---|---|
| teams / members / biggest team | 703 / 703 / 1 |
| stored private / public | 448 / 255 |
| joins (10671) refused 8 "private", target stored private | 4275 (+342 to teams since deleted) |
| joins that worked | 0 |
| join requests (10680, unanswered) | 1101 |

A player who kept the default (public, type 0) was stored private. The
list sent that back as 0, so the phone showed the team as public; Join
then got error 8. The teams stored public were sent as 1 and shown as
private, so the phone sent a join request (10680) instead of a join.

v6.92:
- create and edit store `public = (type == 0)`; the list sends the type;
- the replies' type field (create, join, team info) sends the team's type
  where v6.71 sent 0 (I: the same field, `+0xb18` in v6, telemetry
  "Public"/"Private");
- **one-off repair:** the first time CC reads a teams file without
  `flags_fixed`, it inverts every team's `public`, writes
  `"flags_fixed": true` and logs `team flags turned round (v6.92): N
  public, M private`. Each owner gets the type they picked. Removing the
  key by hand would invert them again.

**For challenges (option B):** the active goal is taken from the schedule
list that matches the team type (`analysis/race-teams.md` §7). With v6.92,
private teams report type 1, so a schedule must fill list 1 too if
private teams should get challenges.

## 2b. The wall and the word list (v6.94)

Decided by Tom on 2026-12-02 (#1115, "Wall design"). Formats:
`analysis/race-teams.md` §6a.

**Wall file** (`--race-teams-wall FILE`, e.g.
`data/rr3-race-teams-wall.json`): JSON object; keys starting with `_` are
comments and are kept.

| Key | Meaning |
|---|---|
| `next_id` | the next post id (never below the highest id + 1) |
| `walls` | `{"team id": [{"id", "time" (unix s), "author" (member id), "text"}, …]}`, oldest first |

Same file rules as the teams file: a missing file starts empty and is
written at the first post; edits by hand are read again when the file
changes; written atomically (`.tmp`, `os.replace`, mode 0644); a bad file
is never overwritten (the last good copy keeps answering, posts get status
2 and admin deletes are refused until it is fixed). At most 50 posts per
team (`RT_WALL_POSTS`): the oldest go first. A team's wall is removed
when its last member leaves, and at the next wall message for any team
that is no longer in the teams file (deleted by hand; log `wall(s) of
deleted team(s) … removed`). Not done while the teams file is bad.

**10689 post**, in this order (log `rt 10689 wall post: team N member M …`;
the text is never logged):

| Check | Status | Log |
|---|---|---|
| not in a team | 2 | `refused (not in a team)` |
| blank after cleaning (printable characters only, trimmed, cut to 200) | 2 | `refused (blank)` |
| the wall file is bad | 2 | `refused (the wall file is bad)` |
| starts with `GAMETEXT_` (any case) | 1 | `refused (GAMETEXT_)` |
| a word-list hit | 1 | `refused (word)` |
| a stored post in the last 10 s, or 30 in the last hour | 2 | `rate` |
| otherwise: stored in the member's own team | 0 | `ok (len L)` |

The request's team id is ignored: a post always goes to the poster's own
team. The rate limit counts stored posts only and is kept in memory (a
restart forgets it). Status 1 shows "Your Race Team activity contains
inappropriate content."; 2 shows nothing.

**10690 wall:** the member's own team's posts, oldest first, then
`RT_WALL_POLL_S` = 300 (the phone's background poll, default 60 s; the
open wall tab keeps its own 30 s). The author name is the teams file's
`names` entry, else `Racer N`. Log `rt 10690 wall: team N, P posts`, or
`not in a team`.

**One sync with both.** After a post the phone sends 10689 and 10690
together. `answer_for` handles the Race Teams subsyncs with every 10690
last, so the new post is in the same reply's wall. Each payload still goes
in its subsync's place.

**Word list** (`--race-teams-words FILE`; example
`tools/rr3-race-teams-words.example.txt`): one word or phrase per line,
`#` starts a comment (anywhere on the line), at most 5000 entries. Both
the list and the text are folded: NFC, case folded, accents dropped
(NFKD without combining marks), except `ñ`, which stays (`coño` folded
would be `cono`, "cone"). A word matches whole (no letter, digit or `_`
on either side); a phrase's words match with any non-word characters
between them (`hijo-de  puta`). Re-read when the file changes (checked at
most once a second); a missing file means nothing is refused, a file that
can't be read keeps the last list. A hit:

| Where | Answer | Log |
|---|---|---|
| 10689 wall post | status 1 (popup) | `refused (word)` |
| 10670 create (name, tag, motto, description) | result 4 (popup) | `refused (word)` |
| 10682 edit (motto, description) | not stored, reply as usual (it has no status) | `team N not changed (word)` |
| 10725 name check | name or tag error 1 for the part that hits | `name E, tag E (word)` (the name is not logged) |

The example list is cut from LDNOOBW (`en` and `es`, CC-BY 4.0,
attribution in the file) to slurs and clearly obscene words; words with
an everyday meaning (`negro`, `concha`, `culo`, `pedo`, `sexo`, `dick`,
`ass` …) are left out. Admins add words under its `local` section. The
game's own `prof.dat` filter still runs on the phone before a post is
sent; we don't use it.

**Admin** (site Admin tab, "Race Team walls"; `--lb-admins` members):

| Call | Answer |
|---|---|
| `GET /prr/api/admin/rtwall` | `{"walls": [{"team", "name", "posts", "last"}], "bad"}`, newest post first, at most 200 |
| `GET /prr/api/admin/rtwall?team=N` | `{"team", "name", "tag", "posts": [{"id", "time", "author", "name", "member", "text"}], "bad"}`, newest first; `member` = the author is still in the team |
| `POST /prr/api/admin/rtwall {"team", "action": "delete", "post"}` | `{"ok", "deleted": 1}`; 404 for an unknown post |
| `POST /prr/api/admin/rtwall {"team", "action": "clear"}` | `{"ok", "deleted": N}` |

A POST needs `X-PRR: 1`. Each delete's log line names the admin, team and
post id or count (`race teams wall: admin A: team N post P deleted`,
`… wall cleared (N post(s))`), never the text. No message tells the phone
to drop a post (§6a); a deleted post is gone at its next 10690.

Not in this step: system posts (author 0, a key and find/replace pairs,
e.g. "X joined").

## 3. Every reply, byte by byte

All values u32 little-endian; `str` = u32 length + UTF-8 bytes. Every
reply but 10725 starts with the RT id. Readers are the develified 14.0.1
lib's (callback table `[GOT 0x1f73e20..0x1f73f38]`, traced 2026-11-27).
**R** = read in the reader, **I** = inferred.

| Msg | Request read (after RT id, region) | Reply |
|---|---|---|
| 10725 check name (0xfb3328) | str name, str tag (no prefix) | u32 name error, u32 tag error (0 = ok; R: the callback gets `error == 0`), str name, str tag |
| 10670 create (0xfb3a80) | u32 0, str name, str tag, str motto, str description, u32 type (0 public, 1 private; v6.92, seen on the box), language, GMT offset | RT id, result (v6 R: 0 ok, 1 name taken, 2 tag taken, 3 generic, 4 profanity); on 0: team id, type, 4 str, then the 10675 tail below (v7.15; was u32 0) |
| 10669 list (0xfb46ec) | friends lists, …, str search (last field) | RT id, N, N × (team id, str name, str tag, str description, str motto (I: v6's TeamDesc order), u32 type (0 public, 1 private), u32 members, u32 max) |
| 10671 join (0xfb5434) | team id, u32 | RT id, error (v6 R: 0 ok, 1 already on a team, 2 too many members, 3–7 generic, 8 private, 9 locked), team id; on 0: type, 4 str, then the 10675 tail below (v7.15; was u32 0, u32 0; R: §11 of the analysis) |
| 10674 leave (0xfb6364) | – | RT id, u32 0, str "", u32 0, u32 result 0 (v6: 0 left, 2 locked, other generic) |
| 10675 team info (0xfb0e00 own, 0xfafcac, 0xfb1c40) | team id (−1 = own); the view-team popup (writer 0xfb19bc) sends **4 words**: goal id (or −1), team id (R; v7.15 takes the team from the last word) | in a team: RT id, status 1, team id, type, 4 str, then the tail (v7.15, R, analysis §8.2): u32 **leader's member id**, bool 0, u32 **rank −1** (shows "-"), u32 team score 0, str "", bool **private** (1 private, 0 public), u32 **created** (unix s), u32 activity 2 ("ACTIVE"), u32 personal total 0, u32 its goal id −1. Bools are u32 on the wire. v6.71–v7.14 sent all of these 0. Not in a team: RT id, 0, 0 |
| 10672 members (0xfb2180, 0xfb73a0, 0xfb7be0) | team id (−1 = own), goal id | RT id, team id, N, N × (RT id, CC id, str name, 4 × str "", u32 score 0, bool **leader**, u32 level 0, bool pending 0) (R, analysis §10.1: the wire tail is score, leader, level, pending; the 3rd string is skipped by the phone). v7.15 sends leader = 1 on the leader's row (v7.14 and earlier: all 0) |
| 10682 edit (0xfb2ef8) | team id, str motto, str description, u32 type (0 public, 1 private) | RT id |
| 10726 max members (0xfb8670) | team id, goal id | RT id, max, max (I) |
| 10689 wall post (0xfbc7ac writer; v6.94) | team id (ignored), str text | RT id, status (0 ok, 1 popup, 2 nothing; R) |
| 10690 wall (0xfbcf24; v6.94) | team id | RT id, N, N × (time, author RT id, str text, str author name, u32 K = 0, str colour ""), u32 poll 300 (R); not in a team: RT id, 0, 300 (I) |

10675 answers the requested team. For −1, the player's own team, an
unknown id, or the own reader's stale id: the player's own state. For
another existing team: that team (view popups). The view-team popup's
request has 4 words (RT id, region, goal id, team id); CC up to v7.14 took
the goal id word as the team, so the popup showed the asker's own team.
v7.15 takes the team from word 3 when there are 4 words. The post-race
10675 has 3 words with a goal id in the team slot: as an unknown id it
gets the player's own state (unchanged). The type is the team's
(v6.92; v6.71 always sent 0), and team challenges use the schedule list
of that type (`analysis/race-teams.md` §7, §2a above).

**Who is leader (v7.15).** The phone's `IsRaceTeamOwner` compares the
tail's first u32 with the player's own RT id (= CC member id), and the
Manage tab, the Info tab's edit, kick, cancel-invite and Invite all hang
on it (analysis §8.1). The edit page also shows and sends back the
tail's private bool as the 10682 type, so before v7.15 (private 0)
editing a private team made it public. Rank −1 shows "-" on the
Overview and in the view popup; 0 would show "#1" once challenges run.

**Overruns are safe.** `BinaryBlob::UnpackData` (0x1cbde10) only logs an
error (0x9f42ec, Android log level 6) and leaves the value as the reader
pre-set it (0). A field we don't send reads 0. Fields we send beyond
what a reader reads are ignored.

## 4. Not answered

These subsyncs stay unanswered: invites (10681, 10685, 10686), join
requests (10680, 10683, 10684, 10687), kick (10679), challenges (10673,
10676, 10678, 10766, except the probe) and the team leaderboard (10477
kind 3); the wall (10689, 10690) too without `--race-teams-wall`. Their
14.0.1 reader shapes are in `analysis/race-teams.md` §6.

## 5. Test

`python3 tools/tests/rr3_cc_race_teams_test.py`: the file checks and
every reply read back field by field as the readers read it. Covers
create, list, join and its errors, members, own and viewed info, edit
(leader only) and leave (lead passes on, last out deletes); the file
written and read back; a bad file not overwritten; `answer_for` with
and without the probe. v7.15: the 10675 tail field by field (leader,
private for both types, rank −1, created, activity 2), the same tail in
10670 and 10671, the new leader after the leader leaves, the 4-word view
request answering word 3 (rank and private as the popup reader reads
them), the 3-word own request unchanged, the 10672 leader flag on the
leader's row only, and an edit sending back the private bool keeps a
private team private. v6.92: the type in create, list, join, team info and
edit; a v6.71 file turned round once and not again. v6.94: the example
word list and its matching (case, accents, `ñ`, whole words, phrases,
re-read); create 4, edit not stored and the name check on a hit; 10689
status 0 / 1 / 2 (own team, 200 characters, GAMETEXT_, blank, rate 10 s /
30 an hour); 10690 read back field by field with poll 300; the last 50
kept; the wall gone with its team; a bad wall file; the admin view,
delete and clear (and 403 for others); 10689 handled before 10690 in one
sync; the flags refused without `--race-teams`.

**In-game test (v6.94):** post on the wall (it shows at once, and on a
teammate's phone within 5 minutes or 30 s with the wall open); post a
word from the list that the game's own filter lets through (the
"inappropriate content" popup, `refused (word)` in `cc.log`); delete the
post on the Admin tab (gone at the next refresh).
