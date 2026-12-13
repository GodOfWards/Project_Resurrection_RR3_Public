# Race Teams on our server (summary)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Race Teams is the game's team feature: players create or join a team, see
its members, and race team challenges together. EA's servers kept the
teams; ours answered none of the Race Teams messages, so creating or
joining a team never finished. CC v6.71 keeps the teams in one file on our
server and answers the team messages. **No lib patch and no new build**:
the game already sends everything (Android b44+ and iPhone i05+ with
`prr-social`, which makes the game count as logged in). Detailed version:
[details/race-teams-details.md](details/race-teams-details.md).

**Status:** CC v6.71 (issue #1115 option A) is live since 2026-11-27.
Players create teams, and the game shows their team (box log,
2026-12-01). **Joining was broken in v6.71:** CC read the team-type flag
the wrong way round. Teams created as public were stored as private and
refused every join, so on 2026-12-01 there were 703 teams with one member
each. **CC v6.92** reads the flag correctly and turns the stored flags
round once at start (details §2a); live on the box since 2026-12-02,
where joins work. **CC v6.94** adds the team wall and a word list
(details §2b); not deployed, not tested in game. **CC v7.15** fixes
the team info (details §3): the leader now gets the Manage tab and can
edit; editing a private team keeps it private; another team's popup shows
that team; the members list marks the leader; the rank shows "-". Not
deployed, not tested in game. Test:
`tools/tests/rr3_cc_race_teams_test.py`.

## What works (on the server)

- **Find teams:** the team list with search by name or tag, up to 50 teams.
- **Create a team:** name (24 characters max), tag (5 max), motto,
  description, public or private. The name and tag are checked as you type
  (taken or empty = refused).
- **Join a public team** at once, up to 20 members (the file's
  `max_members`). A private team refuses (join requests are not answered
  yet). Fixed in v6.92: in v6.71 the public teams refused and the private
  ones showed as private, so no join ever worked.
- **Team screen:** the team's details and its member list, with each
  member's in-game name.
- **Edit:** the leader can change the motto, the description and public or
  private. Before v7.15 nobody counted as leader once the team info
  arrived (CC sent leader 0), and editing a private team made it public.
- **Leave:** a leader who leaves passes the lead to the oldest member; the
  last one out deletes the team (and its wall).
- **Team wall (v6.94):** members post on their team's wall and read it.
  The server keeps the last 50 posts per team. A post is at most 200
  characters; a member may post once every 10 seconds and 30 times an
  hour (more is dropped without a message). The phone refreshes the wall
  every 5 minutes in the menus and every 30 seconds with the wall open;
  your own post shows at once.
- **Word list (v6.94):** a post, a team name, tag, motto or description
  with a word from the server's list is refused. A post or a new team gets
  the game's "inappropriate content" popup; an edit is just not saved; the
  name check marks the name. The list is English and Spanish slurs and
  clearly obscene words from LDNOOBW (CC-BY 4.0), plus words admins add.
  The game also runs its own filter before it sends a post.
- **Admins** see a team's wall on the site's Admin tab and delete one
  post or clear the wall. Phones drop deleted posts at their next refresh.

## Not yet

- Invites, join requests and kick: not answered (the game keeps waiting,
  as before).
- System posts on the wall ("X joined the team"): not sent yet.
- Team challenges (goals, scores, results): only the probe
  (`--race-teams-test`, #1115 B0) answers them, for listed testers. No lib
  patch is needed for them (`analysis/race-teams.md` §7a).
- The game unlocks Race Teams at **level 10**.

## Turning it on

The CC start line gets `--race-teams FILE` (for example
`data/rr3-race-teams.json`). A missing file starts with no teams; the
server writes it at the first change. Format:
`tools/rr3-race-teams.example.json`. Edits made by hand are read again
when the file changes; a broken file is never overwritten (changes are
refused until it is fixed). To let only some members create teams, list
their member ids in `"creators"`.

The wall (v6.94) needs `--race-teams-wall FILE` (for example
`data/rr3-race-teams-wall.json`; a missing file starts empty). The word
list is `--race-teams-words FILE` (start from
`tools/rr3-race-teams-words.example.txt`; add words under its `local`
section; CC reads it again when it changes). Both need `--race-teams`.
Without `--race-teams-wall` the wall stays unanswered, as before.
