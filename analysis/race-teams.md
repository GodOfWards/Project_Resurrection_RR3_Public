# Race Teams: how it works, what our servers answer, what it needs (research, 2026-11-25)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Asked by Tom (2026-11-25): "look into Race Teams". Design: #1115.
Static analysis of the develified lib (`0e8cc145…`), with EA's v6.3.0
armeabi-v7a lib (`game/32-bit/`, C++ symbols) as the guide. Addresses
`14:` are the develified 14.0.1 lib, `v6:` the v6.3.0 lib. **R** = read in
code, **I** = inferred.

## 1. Summary

- Race Teams is one server feature on Cloudcell sync: **25 message types**
  (§3). The ids are the same in v6.3.0 and 14.0.1 (14: request writers at
  0xfab5a4..0xfbce20). The ids and names agree with RETR0's
  ([Tankonline/RETR0-Server](https://github.com/Tankonline/RETR0-Server),
  `docs/reference/NETWORKING_ANALYSIS.md` NW-68 and NW-72..NW-77, public
  since 2026-11-20; compared in #1104).
- The server keeps the teams, members, invites, wall and a separate
  **Race Teams member id**. Every reply starts with that id, and the phone
  stores it (14: `Character+0x1608`, debug menu "RaceTeams › Member Id").
- Team challenges ("goals") come from the server schedule (10673). The
  phone measures the score per race and uploads it (10675, then 10676).
  **Rewards (gold, fame, R$) are paid by the phone** from the schedule's
  reward text, with the team's rank from 10678. No cars.
- **Our CC answers none of them** (CC v6.54 live, v6.59 on main). Phones
  already send 10673 at every start and 10766 after a cloud restore
  (`analysis/cloud-save.md`, `docs/details/multiplayer-details.md` §3). A
  missing answer is an empty blob; every Race Teams reader then keeps its
  old state (R).
- **Job set −99 is not a blocker (R, 2026-11-27, §7a).** The set is created
  empty after `jobs.bin` loads (14: 0x116ae30 → 0x116ae64), but the game
  fills it at runtime. When a 10673 goal becomes active (14: 0xfaaac8), the
  game looks up the goal's job id in the **main `jobs.bin` table**, clears −99
  and copies that one job in. **No lib patch is needed** (#1115 option C
  dropped). The goal needs a job id that exists in `jobs.bin`, a 10675
  "in a team" answer first, and the game's other gates (§7a). Teams,
  members, invites and the wall don't touch −99.

- **2026-12-07 (§8–§11):** management (requests, invites, kick, leader),
  challenges in 14.0.1 (fields 7–15, reward rules, claiming, units, modes,
  EA's goal jobs 9001–9871), member rows, the team board and team rank are
  read field by field. Three CC bugs found: the 10675 leader id and private
  flag are sent as 0 (nobody is leader; editing a private team makes it
  public), and the view-team 10675 has 4 words (§10.3).

## 2. Gates

| Gate | Code | Effect |
|---|---|---|
| Event Map card (`RaceTeamMainMenuCard`, ctor 0xeac53c) | 14: 0xdacdec: tutorial state 20, tip 133 (0x152c25c), feature **0x2a** (0xcfea60; v6 feature 0x29), **not underage** (GluRevSDK vfunc +0x78, 0xdace40; #608) | no card |
| Unlocked | 14: Update 0xfa9504: player level (0xd20d54) ≥ `[[GOT 0x1f6d960]]+0x570`, then sets byte `Character+0x1600` (v6 `bhasUnlockedRaceTeams`, `+0xb80`) and shows the unlock popup. `+0x570` is the economy value, overridable only by Firebase `race_teams_unlock_level_override` (0x10b1750), which we don't serve. Game text: **level 10** (`GAMETEXT_RACE_TEAMS_REQUIREMENTS_LEVEL`) | locked |
| Logged in | 14: 0xcd8578 (v6 `AreRaceTeamsAvailable` 0xf3af90: feature, unlocked, `IsLoggedIntoAnyAccounts`, else the social login popup, then internet) | login popup. **Passed with `prr-social`** (Android b44+, iOS i05+) |
| Periodic work | 14: 0xfa93d0: feature 0x2a, not underage, unlocked, logged in; then the team-details timer (`+0x200`, team id ≥ 1 and byte `+0x155d` = 0) | – |

The 10472 friends gate (`analysis/social-login.md` §9.2, 0xfaaa18) is
`IsOnARaceTeam`: team id `Character+0x1550` ≥ 1 and byte `+0x155d` = 0.

## 3. The messages

All little-endian u32. `str` = u32 length + bytes (no NUL), `bool` = u32
0/1 (R). Requests start with `u32 rtMemberId, u32 region` (most of them);
replies start with `u32 rtMemberId` (R).

| Id / type2 | v6 function | 14 request site | Reply, in short |
|---|---|---|---|
| 10669/3616 | GetTeamList | 0xfb45e8 | N teams (id, 4 str, bool, 2 u32) |
| 10670/3607 | CreateTeam | 0xfb3974 | result 0 = created (+ team), 1–4 = errors |
| 10725/3511 | ValidateTeam | 0xfb3220 | 2 u32 + 2 str (I); request has no RT id prefix |
| 10671/3609 | JoinTeam | 0xfb52bc | error code, team id, details |
| 10674/2757 | LeaveTeam | 0xfb6270 | result 0 = left, 2 = locked |
| 10675/4465 | GetTeamInfo / details | 0xfac2f4, 0xfaf820, 0xfb0d98, 0xfb1af4 | status 0 none / 1 in team / 2 / 3, team id, details |
| 10672/2739 | GetMembers | 0xfb1bc8, 0xfb7324 | N members (RT id, CC id, 5 str, …) |
| 10673/3645 | GetGoalSchedule | 0xfab5a4 | N goals (15 u32 + reward str) |
| 10676/6086 (v6 4509) | AddGoalContribution | 0xfad3ec | personal total, goal id |
| 10766/4589 | PostRestoreContributionClamp | 0xfadb8c | clamped value, goal id |
| 10678/2804 | GetGoalResults | 0xfb6bac | N results (rank, score, top 3 teams) |
| 10679/2819 | KickMember | 0xfb9ca4 | status |
| 10680/2820 | RequestJoinTeam / RequestJoinMember | 0xfb9314, 0xfb9ae8 | status |
| 10681/2821 | InviteMember / InviteFriend | 0xfb891c, 0xfb8d5c | status |
| 10682/2822 | UpdateTeam | 0xfb2c4c | RT id only |
| 10683/2905 | AcceptRequest | 0xfbb594 | RT id |
| 10684/2906 | DeclineRequest | 0xfbb9cc | RT id |
| 10685/2907 | AcceptInvite | 0xfba2ec | RT id |
| 10686/3538 | DeclineInvite / CancelInvite / CancelFriendInvite | 0xfba83c, 0xfbacf0, 0xfbb1bc | RT id (+ 2 u32) |
| 10687/2919 | GetTeamRequests | 0xfbbe28 | N members |
| 10689/2923 | PostWallMessage | 0xfbc8ac | status (profanity error exists) |
| 10690/2924 | GetWallMessages | 0xfbce20 | N wall messages |
| 10726/3586 | GetMaxMembersForCurrentGoal | 0xfb84a0 | 2 u32 |
| 10477 (board kind 3) | `LeaderBoardType::RaceTeams(a, b, c)` (v6 0xa0ab8c) | – | the normal leaderboard reply. **Our CC reads offset 8 as an event id**, so a team board gets a wrong or empty answer (I) |

10688 (14: 0x15296d0) is not Race Teams (key/value pairs `Level`,
`RDollars`, `cloudcell-sync-format.md`).

Field by field: §6 (team messages) and §7 (goals, rewards, social).

## 4. What a server answer would need (for #1115)

- **Team store:** teams (id, name, tag, description, type public/private,
  members, requests, invites, wall), plus a stable RT member id per CC member
  (e.g. RT id = CC member id; never change it, since the phone saves it).
- **Leaving a stuck player:** a 10675 reply with status 0 clears the team on
  the phone (R).
- **Challenges:** a schedule file (goal id, list 0/1 = team type, job id,
  start, end, score type, reward text), a per-team score total from 10676
  (cap per race: the record's `nMaxDelta`, I), and the results for 10678.
  The phone pays from the reward text, so the server must check the amounts.
- **No blocker in the lib (§7a, R).** Set −99 is filled by the game from the
  active goal's job. The probe (CC `--race-teams-test`, v6.61+) answers
  10675 (status 1) and 10673 (one goal, job 1 = `ASSISTS_OFF`, which is in
  `jobs.bin`). That is what activation needs; the probe confirms it in game.
- **iPhones:** same 14.0.1 protocol (I), `prr-social` in i05+, so a
  server-only answer reaches them too, unless the player is underage.

## 5. Open

- What players see today (no capture): inferred card + landing page, then
  Create / Join hang.
- 14.0.1 reply readers not read field by field (assumed = v6, as the
  writers match).
- Meanings of several strings and flags (marked I below). CC v6.71 sends 0
  for every u32 after the strings.
- The economy value behind level 10 was not read (game text only).

## 6. Team messages, field by field

Source: v6.3.0 armeabi-v7a lib (symbols) as guide; 14.0.1 request writers
checked by counting `PackData` (0x1cbdd28) calls. Every 14.0.1 request
writer packs the same number of fields as v6.3.0 (table below), so the
request formats are taken as unchanged (read). Reply readers were read in
v6.3.0 only; 14.0.1 readers not traced field by field (inferred same).

Encoding (read): all values little-endian u32 via
`cc::BinaryBlob::UnpackData(void*, 4)` / `PackData(ptr, 4)`.
**String = u32 length + bytes** (no NUL): the reader is
`UnpackData(void*,4)` for the length, then
`cc::BinaryBlob::UnpackData(unsigned int len)` (returns a pointer into the
blob; len 0 → empty string). **Bool = u32 0/1** (`UnpackBool`, asserts
on >= 2).

### RT member id (AddMemberIdToBlob / GetMemberIdFromBlob)

- `AddMemberIdToBlob` (v6.3 0xf3bb8c): u32 **RT member id**
  (`[CGlobal::m_g]+0xb88`), u32 **region** (`CC_Helpers::Manager::GetRegion()`).
  Most requests start with these two fields (written inline).
- `GetMemberIdFromBlob` (0xf3bd48): u32 → `+0xb88`.
- **Every reply below starts with u32 RT member id** and the reader stores
  it at `+0xb88` (read). So the server assigns the RT member id; the phone
  sends 0 (or its stored value) until a reply sets it (inferred).
- 14.0.1: stored at `[GOT 0x1f6d5d8]+0x1608` (str sites 0xfab6e4,
  0xfab7b8, 0xfacab4, 0xfadc5c, 0xfaee6c, 0xfafd88, 0xfb0e70, 0xfb1ca8);
  10673 writer at 0xfab4fc..0xfab55c packs `+0x1608` then region (0xcd6c00).

### Team state fields (v6.3 `[CGlobal::m_g]+…`; Character is inside it)

| v6.3 | 14.0.1 | meaning |
|---|---|---|
| +0xb14 | Character+0x1550 | team id (>= 1 = in a team; -1/0 = none). `IsOnARaceTeam` = `+0xb14 >= 1 && byte +0xb21 == 0` (read) |
| +0xb18 | Character+0x1554 (§7a) | team type (`GetCurrentTeamType`: < 2 valid; telemetry "Public"/"Private"). **0 = public, 1 = private** (seen on the box 2026-12-01, #1115: the guess "1 = Public" made every join fail; CC v6.92, `docs/details/race-teams-details.md` §2a) |
| +0xb1c, +0xb24, +0xb58, +0xb5c, +0xb7c | ? | u32s from details replies (not traced) |
| +0xb20 | ? | bool from details reply |
| +0xb21 | Character+0x155d | set to 1 by team-info status 2 (read); makes `IsOnARaceTeam` false |
| +0xb28, +0xb34, +0xb40, +0xb4c | ? | the team's 4 strings (name, tag, description, 4th; meaning inferred) |
| +0xb78 | ? | team-info status of the last reply (1 = in team) |
| +0xb88 | +0x1608 | RT member id |
| +0x978 | ? | time of join (GetTime) |

14.0.1 team-id writers: 0xfb0340, 0xfb13cc, 0xfb3f60, 0xfb5900 (read).

### Requests (id / type2; v6.3 = 14.0.1 ids)

| Msg | Fn | Request fields (in order) | v6.3 packs | 14.0.1 packs |
|---|---|---|---|---|
| 10669/3616 (0xe20) | GetTeamList(search) | u32 RT member id, u32 region, `RacerManager::addFriendsToBlob` (friend id lists), u32 0, u32 `[gGameText+4]` (language, inferred), u32 GMT offset, str search | 7 + friends | 7 (0xfb3d2c..0xfb45e8) |
| 10670/3607 | CreateTeam(s1,s2,s3,s4,bool) | u32 RT id, u32 region, u32 0, str s1, str s2, str s3, str s4, u32 bool (public?), u32 language, u32 GMT offset | 14 | 14 |
| 10725/3511 | ValidateTeam(s1,s2) | str s1, str s2 (no member id) | 4 | 4 |
| 10671/3609 | JoinTeam(teamId, bool) | u32 RT id, u32 region, u32 team id, u32 bool | 4 | 4 |
| 10674/2757 | LeaveTeam() | u32 RT id, u32 region | 2 | 2 |
| 10675/4465 | GetTeamInfo(teamId) / ForceUpdateTeamDetails / HandleGoalProgress | u32 RT id, u32 region, u32 team id (**-1 = my own team**, ForceUpdateTeamDetails) | 3 | 3 |
| 10672/2739 | GetMembers(team, x) | u32 RT id, u32 region, u32 team id, u32 second arg (page/flag, not traced) | 4 | 4 |
| 10682/2822 | UpdateTeam(teamId, s1, s2, bool) | u32 RT id, u32 region, u32 team id, str, str, u32 bool | 8 | 8 |
| 10726/3586 | GetMaxMembersForCurrentGoal | u32 RT id, u32 region, u32 own team id, u32 goal id (`[r5]`, inferred) | 4 | 4 |
| 10673/3645 | GetGoalSchedule | u32 RT id, u32 region | 2 | 2 |

ForceUpdateTeamDetails / GetTeamDetails only send when `+0xb80` is set and
`CC_Helpers::Manager::IsLoggedIntoAnyAccounts()` (read, v6.3 0xf40a80).
CreateTeam first calls `AreRaceTeamsAvailable(1, …)`.

### 14.0.1 reply readers (R, traced 2026-11-27 for CC v6.71)

The callbacks are the function pointers `[GOT 0x1f73e20..0x1f73f38]`, each
loaded by the request writer that sends the message id (`mov w2, #id`). The
field lists below are the readers' `UnpackData` (0x1cbde10, u32 or a
string's length) and string-body (0x1cbdecc) calls in order, checked
branch by branch for 10675 and 10725. `Skip` (0x1cbdf7c) skips a
string's bytes. An overrun only logs an error (0x9f42ec, Android log
level 6), and the value stays as pre-set (0), so a short reply is safe.

| Msg | Reader | Fields (after the u32 RT id unless noted) |
|---|---|---|
| 10669 | 0xfb46ec | N, N × (id, str, str, str, str, u32, u32, u32) |
| 10725 | 0xfb3328 | **no RT id**: u32 a, u32 b, str 1, str 2. Callback 0xeb0258(str 1, a == 0, str 2, b == 0) (R) |
| 10670 | 0xfb3a80 | result, team id, type, str ×4, u32 |
| 10671 | 0xfb5434 | error, team id, type, str ×4, u32, u32 |
| 10674 | 0xfb6364 | u32, str, u32, u32 result |
| 10675 | 0xfb0e00 (own), 0xfafcac (poll), 0xfb1c40 (view), 0xfaca5c (post-race) | status (→ `Character+0x15f8`), team id; status 1: type, str ×4, then the tail of §8.2 (u32 leader, bool, u32 rank, u32 team score, str, bool private, u32, u32, u32 personal, u32 its goal) (**4 strings, not v6's 5**); status 2/3: the same record (§8.6); status 0 with team id ≥ 1: str, str, u32 reason (kick/disband notice, §8.5) |
| 10672 | 0xfb2180, 0xfb73a0, 0xfb7be0 | u32 team id, N, N × (u32 RT id, u32 CC id, str name, str, str, str (skipped), str, u32 score, bool leader, u32 level, bool pending) (§10.1) |
| 10682 | 0xfb2ef8 | – |
| 10726 | 0xfb8670 | u32, u32 |
| 10681 | 0xfb8990 / 0xfb8dd0 | u32 status, str player name, u32 target id (+ u32 for the friend variant) (§8.4) |
| 10680 | 0xfb9418 | u32 status, str team name (§8.3) |
| 10679 | 0xfb9f00 | u32 status (§8.5) |
| 10683, 10684, 10685, 10686 (decline) | 0xfbb608, 0xfbba44, 0xfba3e0, 0xfba940 | – |
| 10686 (cancel) | 0xfbad64, 0xfbb230 | u32 id (echo), u32 team id (§8.4) |
| 10687 | 0xfbbf2c | N, N × (u32 RT id, u32 CC id, str name, str, str, str (skipped), str, u32 level) (§8.3) |
| 10689 | 0xfbc924 | u32 status (0 ok, 1 profanity, 2 silent, ≥ 3 connection error; §6a) |
| 10690 | 0xfbcf24 | N, N × (u32 time, u32 author RT id, str text, str author name, u32 K, K × (str find, str replace), str colour), **then u32 poll seconds** (§6a, settled 2026-12-02) |

String meanings (I, from v6 symbols): `CreateTeam(name, tag, motto,
description, public)` (`RaceTeamCreatePage` has Name, Tag, Motto and
Description text fields); `UpdateTeam(teamId, str, str, bool)` (I: motto,
description). The reply string order is taken as name, tag, motto,
description; the list uses v6 TeamDesc's order (name, tag, description,
motto).

### Replies

**Empty reply (all readers):** each callback first calls
`SetSyncActive(id, false)` and then checks the blob (`offset >= size`
→ skip parsing). Read: empty → nothing parsed. GetTeamList and CreateTeam
then do nothing more (the page gets no callback: inferred it stays on its
loading state until the UI's own timeout); GetMembers passes an empty list
to the tab; LeaveTeam empty goes to `RaceTeamMembersTab::OnLeaveTeamFailure`
(target 0xf49df4, inferred). No retry loop seen in the readers.

#### 10669 GetTeamList reply (0xf474ec)
u32 RT id; u32 N; N × TeamDesc:

| field | TeamDesc off |
|---|---|
| u32 team id | +0x00 |
| str | +0x0c |
| str | +0x18 |
| str | +0x30 |
| str | +0x24 |
| bool | +0x3c |
| u32 | +0x04 (member count? inferred) |
| u32 | +0x40 |
→ `RaceTeamJoinPage::OnGetTeamList(vector<TeamDesc>)`.

#### 10670 CreateTeam reply (0xf460a4)
u32 RT id; u32 **result** (jump table 0..4):
- 0 = ok: u32 team id (→ +0xb14), u32 team type (→ +0xb18), str ×4
  (→ +0xb28/+0xb34/+0xb40/+0xb4c), more u32/bool fields, bool;
  sets +0xb78 = 1, +0xb1c; OnTeamChanged; telemetry Team Id / Name /
  Type (Public/Private); ShowPage.
- 1 `GAMETEXT_RACE_TEAMS_CREATE_ERROR_NAME_UNAVAILABLE`, 2 `…TAG_UNAVAILABLE`,
  3 `…GENERIC`, 4 `…PROFANITY` (popup texts, read); > 4 → default path.

#### 10725 ValidateTeam reply (0xf4567c)
u32, u32, str, str (no member id) → `RaceTeamCreatePage::OnValidateTeam(...)`.
Meaning of the fields not traced (likely name/tag OK flags + messages, inferred).

#### 10671 JoinTeam reply (0xf48438)
u32 RT id; u32 **error** (0 = ok); u32 team id; if team id >= 1: u32 team
type, str ×4, u32…, bool. On error 0 + team id >= 1: +0x978 = now,
+0xb14 team id, +0xb18 type, +0xb78 = 1, +0xb1c, +0xb58/+0xb5c, save,
ShowPage, OnTeamChanged, telemetry. Error (1..9, jump table 0xf48cb0):
1 `JOIN_ERROR_ALREADY_ON_TEAM`, 2 `JOIN_ERROR_TOO_MANY_MEMBERS`,
3–7 `JOIN_ERROR_GENERIC`, 8 `JOIN_ERROR_PRIVATE`, 9 `LEAVE_ERROR_LOCKED`
(popup; read).

#### 10674 LeaveTeam reply (0xf49c78)
u32 RT id; u32 (not traced); str (not traced); bool; u32 **result**:
0 → `ClearTeamData()` + ShowPage (left); 2 → `LEAVE_ERROR_LOCKED` popup;
other → `LEAVE_ERROR_GENERIC` popup (order partly inferred).

#### 10675 team info / details replies
`GetTeamInfoCallback` (0xf42a00) and `GetTeamDetailsCallback` (0xf41140)
read the same layout; `ProcessTeamDetailsBlob` (0xf3d334, used by goal
replies, not by 10675 directly: inferred) is a shorter variant with 4
strings.

u32 RT id; u32 **status** (→ +0xb78); u32 team id. If team id or status
changed vs stored → `OnTeamChanged()`.
- **status 1 (in team):** u32 team type; str ×5; u32; bool; u32; u32;
  str; bool; u32 ×4 → +0xb14 team id, +0xb18 type, strings
  +0xb28/+0xb34/+0xb40/+0xb4c, +0xb1c, +0xb7c, +0xb24, +0xb20 (bool);
  save; `RaceTeamOverviewTab::OnGetTeamInfo`.
- **status 0 (not in a team):** if the reply's team id >= 1: str + u32 →
  `ShowTeamDisbandNotification(teamId, str, …, u32)`. Then clears the team
  (+0xb14 = -1, +0xb18 = -1, strings empty, +0xb20 = 0, +0xb1c/+0xb24/
  +0xb58/+0xb5c = -1, +0x978 = 0), save, `RaceTeamMainMenuCard::ShowPage(1)`.
- **status 2:** byte +0xb21 = 1 → ShowPage(6) (makes IsOnARaceTeam false;
  meaning inferred: kicked/pending).
- **status 3:** ShowPage(7).
- Skipped entirely when `[…]+0x16c == 5` (a screen state, not traced).

#### 10672 GetMembers reply (0xf4b3d8; Other 0xf4bf64; ViewTeam 0xf44004: same)
u32 RT id; u32 (not traced); u32 N; N × MemberDesc:
u32 RT member id (+0x00), u32 CC member id (+0x04), str ×5 (+0x08,
+0x14, +0x20, +0x2c, +0x38: names/ids, inferred), u32, bool, u32, u32,
bool (tail order from token trace, partly inferred) → `UserInfo` built per
member; `RaceTeamMembersTab::OnGetMembers` / `RaceTeamInfoTab::OnGetMembers`
(own team), `RaceTeamJoinPage::OnGetMembers` (other), 
`RaceTeamViewTeamPopup::OnGetMembers` (view).

#### 10682 UpdateTeam reply (0xf4506c)
u32 RT id only (no status read) → `RaceTeamHubPage::ResetAllTabs`,
`RaceTeamInfoTab::OnUpdateTeam` (inferred: any non-empty reply = ok).

#### 10726 GetMaxMembers reply (0xf4cb04)
u32 RT id, u32, u32 → `RaceTeamGoalRewardPage::OnGetMaxMembersForGoal`.

#### 10673 GetGoalSchedule reply (0xf3bc14)
u32 RT id (→ +0xb88), then `SetGoalSchedule` (0xf3bdb8: u32 count, per
schedule ~18 u32 + reward strings parsed by `RaceTeamRewardParser`, then
saved to a user-data file). Not traced field by field here.

## 6a. The team wall (10689 post, 10690 read), field by field (R, 2026-12-02)

Traced for #1115 (CC wall). Source: the 14.0.1 readers and writers, with
v6's symbol-named functions as the guide (`RaceTeamManager::PostWallMessage`
v6 0xf53490, `PostWallMessageCallback` 0xf5366c, `GetWallMessages` 0xf53b5c,
`GetWallMessagesCallback` 0xf54008, `UpdateWallMessages` 0xf39b08,
`RaceTeamWallTab::PostWallMessage` 0xd92434, `RaceTeamWallTabPost` ctor
0xd90c88). Every field below matches in v6 and 14.0.1 unless noted. The
14.0.1 wall element is 0x50 bytes (v6 0x2c); the order is the same.

### There are only two wall messages (R)

- **10689 PostWallMessage** and **10690 GetWallMessages**. No message
  deletes, likes or reports a post: v6 `RaceTeamManager` has no such
  function, and the 25 Race Teams ids (§3) have no other wall id.
- **Blocking is on the phone.** `IsUserBlocked(int)` (v6 0xf5b8e0, 14
  0xfc1e78) checks a phone-side list (`SetUserBlocked(int, bool)` v6
  0xf5b8c8). A blocked author's post shows "You have blocked this racer's
  messages" (`GAMETEXT_RACE_TEAMS_WALL_BLOCKED_MESSAGE_CONTENT`). What
  fills the list is not traced (I: the block flag of 10684 DeclineRequest).
- **Deleting is server-only.** A post that CC drops is gone at the next
  10690. The phone keeps no wall between replies (the list is rebuilt from
  each reply, R).

### 10690 request (14 writer 0xfbcc24, v6 0xf53b5c) (R)

`u32 rtMemberId` (`Character+0x1608`), `u32 region`, `u32 teamId` (the
player's own team, `Character+0x1550`). Nothing else: **no last post id,
no page, no count.** The server answers the whole wall it wants to show.

Sent only when: feature 0x2a on, not underage, unlocked, logged in
(0xcd8578), team id ≥ 1 and byte `Character+0x155d` = 0. Not sent while a
10690 is still waiting (sync-active map, 14 `0x1fa0248`; v6 `SetSyncActive`).

### 10690 reply (14 reader 0xfbcf24, v6 0xf54008) (R)

```
u32 rtMemberId                  → Character+0x1608
u32 N
N × post:
    u32 time                    elem+0x00
    u32 authorId                elem+0x04   (0 = system post)
    str text                    elem+0x08   (game text lookup, see below)
    str authorName              elem+0x20   (v6 +0x14)
    u32 K
    K × (str find, str replace) applied to text, in order
    str colour                  elem+0x38   (v6 +0x20)
u32 pollSeconds                 → manager+0xc (v6 +8)
```

| Field | Use (R unless marked) |
|---|---|
| `time` | Sort key: the phone sorts all posts by it (`std::sort`, 14 0xfc814c, compares the first u32). Unread count: a post is new when `time` > the last-read time (14 `Character+0xdf8`, v6 `+0x724`). Same clock as the 10673 goal start/end, which the reader compares with `TimeUtility::GetTime` (14 0xfbd578). **Unix seconds** (I: the clock CC already uses for 10673). |
| `authorId` | **The author's RT member id.** The unread count skips posts whose `authorId` is 0 or equals the phone's own RT id (14 `[0x10ab9a8()]+0x1190` = `Character+0x1608`; v6 `Character+0x950` = `m_g+0xb88`). The post widget uses it to choose the layout (≠ 0: player post `RaceTeamMembersWallPost.xml`; 0: system line `RaceTeamMembersWallSystemMessage.xml`, 14 0xeb7474) and for the block check. CC's RT id is the CC member id, so it matches the RT id in the author's 10672 row. |
| `text` | Shown as the post. It first goes through the game text lookup 0x10aa8c8 (v6 0x697a44), which **returns the text itself when it is not a key** (`analysis/leaderboard-username.md`). So a plain post shows as sent, and a text that is exactly a `GAMETEXT_…` key is shown translated. |
| `K` pairs | Each pair is applied to `text` as find → replace (14 0xd36f34 → 0xd36fe8, a string find; v6 0x692a28). Meant for system posts made from a key with `[placeholders]`, as the phone's own challenge posts do (`[szChallengeName]`, R). Whether every match is replaced or only the first: I. Player posts send K = 0. |
| `authorName` | The name label of a player post (14: `elem+0x20` into the label at 0xeb7518). Not used for system posts. |
| `colour` | System posts only: a GUI style colour name (`GuiStyle::getColour`, v6 0xd90f04). The phone's own challenge posts use `raceteam_wall_competition`. Empty for player posts (I: unused there). |
| `pollSeconds` | The background poll interval (below), read after the list in both libs (v6 0xf553a4, 14 0xfbde08). The earlier shape in this note missed it. Missing (short reply) reads 0, which stops the background poll. |

The reader adds its own system posts for the team's current or last
challenge (`…WALL_CHALLENGE_IS_STARTING / HAS_STARTED / IS_ENDING /
HAS_ENDED`, from the 10673 schedule and the team type), then sorts.

**An empty reply** still resets the poll timer (the reader stores the
time, 14 0xfbcfbc, before its size check), and leaves the wall as it is.

### Why 10690 arrives alone: the phone polls (R)

`UpdateWallMessages` (14 0xfa987c and 0xfa94cc, v6 0xf39b08) runs on the
front end (game state 3) for a player in a team:

- interval = `manager+0x10` (v6 `+0xc`) while the wall tab is open
  (`IsWallActive`: Race Teams hub, wall tab), else `manager+0xc` (v6 `+8`);
- **interval 0 = never poll**; otherwise send 10690 when
  now > last fetch (`manager+8`, v6 `+4`) + interval.
- Defaults (14 ctor 0xfa8ae0, data 0x388c20 = 0, 60, 30, 0): **60 s with
  the tab closed, 30 s with it open.** The 10690 reply's last u32
  replaces the 60 s value. The 30 s value has no writer in the reader
  (I: fixed).

So every team member's phone sends 10690 every 60 s while in the menus,
whatever screen is open. That matches the box log (#1115, 2026-12-01:
`rt 10690 wall: not answered` about 8 times in 30 s, some syncs carrying
only 10690). CC can slow the background poll by sending, e.g., 300.

**Unread toaster (R):** after a reply, if `CanDisplayWallMessageToaster`
(14 0xfbe400: front end, not on the Race Teams screen) and the count of
posts by others newer than the last-read time is ≥ 1 and changed since the
last toaster, the phone shows "You have [messageCount] unread race team
messages!" (`GAMETEXT_RACE_TEAMS_TOASTER_UNREAD_MESSAGES`).

### 10689 request (14 writer 0xfbc7ac, v6 0xf53490) (R)

`u32 rtMemberId`, `u32 region`, `u32 teamId` (own team,
`Character+0x1550`), `str text` (u32 length + bytes). Nothing else. The
team id is the phone's, so CC should post to the member's own team and
ignore a different id.

**Before sending, the wall tab (14 0xeb8800.., v6 0xd92434):**
1. ignores a text made only of spaces and tabs (14 0xeb8898);
2. runs the game's own profanity filter (14 0x131740c / 0x1318400,
   `prof.dat`; v6 `ProfanityFilter::ContainsProfanity`). A hit shows the
   profanity popup and **nothing is sent**;
3. sends 10689, shows "posting" (`GAMETEXT_RACE_TEAMS_WALL_POSTING_MESSAGE`)
   and **at once also sends 10690** (14 0xeb8b0c, v6 0xd9272c). Both are
   queued together, so CC must handle 10689 before 10690 in the same sync
   for the new post to show at once (I: CC answers subsyncs in order).

The input length limit is in the wall screen's GUI data, not read here (I).

### 10689 reply (14 reader 0xfbc928, v6 0xf5366c) (R)

`u32 rtMemberId`, `u32 status`:

| Status | Phone does |
|---|---|
| 0 | OK: no popup (telemetry "Race Teams" / "Post Wall Message"). The post appears with the 10690 the tab already sent. |
| 1 | Popup "Your Race Team activity contains inappropriate content." (`GAMETEXT_RACE_TEAMS_CREATE_ERROR_PROFANITY`) |
| 2 | Nothing (no popup; I: "silently dropped") |
| ≥ 3 | Popup "Connection error. Please check your connection settings and try again." (`GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL`) |

The reader does not refresh the wall itself. An empty reply: no popup.

### Team names: the same popup (R)

- 10670 create (14 reader 0xfb3a80, jump table 0x4f7c5a): result **4** →
  `GAMETEXT_RACE_TEAMS_CREATE_ERROR_PROFANITY` (same text as wall status 1);
  1 name taken, 2 tag taken, 3 generic. Matches v6.
- The create and edit pages also run the phone's filter first (14
  0xeb05d4, 0xeba32c, 0xeba758 call 0x1318400 next to the profanity text;
  which page is which: I).
- **10682 edit has no status in its reply** (reader 0xfb2ef8 reads only the
  RT id). CC can't show a popup for an edit; it can only refuse to store it
  (the old motto/description stay, and the next 10675 shows them).
- 10725 validate (`u32 a, u32 b, str 1, str 2`, callback with `a == 0`,
  `b == 0`) is the only live name check; CC already sets a/b for taken
  names. Whether a non-zero a/b with a text shows that text: not traced (I).

### What the wall needs from the team store (R / I)

- Post author = the CC member id (= RT id, R) and the name CC already keeps
  in `names` (I: same name as the 10672 row, so the wall and the members
  list agree).
- Only the members of the team read its wall (10690 carries the own team
  id, R); a member who left gets status 0 from 10675 and stops polling
  (team id < 1, R).

## 7. Goals, rewards and social messages, field by field

Sources: v6.3.0 armv7 lib (symbols; addresses `v6:`), checked against the 14.0.1
develified lib (addresses `14:`). **R** = read in code, **I** = inferred.
All values u32 little-endian; `str` = u32 len + bytes (no NUL), as elsewhere in CC.

### Common to every Race Teams message (R)

- **Request prefix:** `u32 rtMemberId` (14: `Character+0x1608`; v6: `+0xb88`),
  `u32 region` (14: 0xcd6c00; v6: `CC_Helpers::Manager::GetRegion`).
- **Reply prefix:** `u32 rtMemberId`: the phone stores it back into
  `Character+0x1608` (v6 `+0xb88`). So the server assigns the Race Teams
  member id ("RaceTeams › Member Id" in the debug menu). It is a separate number
  from the CC member id. 0 = none yet (I).
- **Empty reply** (blob position >= size): every callback reads nothing and
  keeps its old state (R for 10673, 10676, 10766, 10678).
- Character field map 14 ↔ v6 (R from the writers): RT member id 0x1608↔0xb88,
  team id 0x1550↔0xb14, last reward goal id 0x15cc↔0xb5c. Team type v6 `+0xb18`
  (0/1). v6 `+0xb21` (byte, "not active") ↔ 14 byte `+0x155d` (I, per
  social-login.md §9.2).
- type2 values are the same in v6 and 14, except **10676: 4509 (v6) → 6086 (14)**.

### 10673/3645 GetGoalSchedule

**Request** (14: fab4e0..fab5b0; v6: 0xf3b9f8) (R): `u32 rtMemberId, u32 region`.
It is skipped while the offline byte (14: `[GOT 0x1f6d5d8]+0x187c`) is set. Phones
send it at start-up (it is in our logs).

**Reply** (14: callback 0xfab688 → parser 0xfab7e0; v6: 0xf3bc14 → SetGoalSchedule 0xf3bdb8) (R):

| Field | Notes |
|---|---|
| u32 rtMemberId | stored to Character+0x1608 |
| u32 N | number of schedule records; < 1 clears both lists |
| N × record | below |

Record, in wire order. 15 × u32 then a str. The same count and order in 14 (R):

| # | Wire field | GoalSchedule offset / save key | Notes |
|---|---|---|---|
| 1 | u32 | +0x00 `nGoalId` | key used everywhere (+0x60 of manager = active goal) |
| 2 | u32 | — (list index) | **0 or 1**: which list, `manager+0x48` (0) or `+0x54` (1). Values > 1 are dropped. The phone uses the list of its team type (`Character team type` 0/1; not in a team → 0) (R) |
| 3 | u32 | +0x04 `nJobId` | job id in the Race Team job set (id −99). The schedule is "valid" only if that job exists (R) |
| 4 | u32 | +0x08 `nStartTime` | unix s; active while start < now < end (R, GetActiveJob) |
| 5 | u32 | +0x0c `nEndTime` | unix s; HasScheduleEnded = end < now (R) |
| 6 | u32 | +0x10 `nScoreType` | enum below; also passed to ParseRewards / ValidateRewards |
| 7 | u32 | +0x2c `nFeaturedEventId` | (I: featured career event) |
| 8–11 | u32 ×4 | +0x14..+0x20 `nReward1..4` | (I: legacy per-rank reward numbers, shown/serialised) |
| 12 | u32 | +0x24 `nRewardLast` | (I) |
| 13 | u32 | +0x28 `nNumRewards` | (I: number of rewarded teams) |
| 14 | u32 | +0x30 `nMaxDelta` | (I: max contribution per race, anti-cheat) |
| 15 | u32 | +0x34 `nMaxScore` | (I) |
| 16 | str | → `tieredRewards` (+0x38), `teamGoals` (+0x44) | reward text, grammar below. An empty string skips parsing. 14 logs `Failed to parse Race Team rewards for GoalId '%d'` on failure (R) |

Record size 0x50 (R). After parsing, both lists are saved to user data:
mounted name `schedule`, file name `gs`, extension `dat`
(`s_sGoalSchedulesFileName` / `…MountedName`, `FMUserDataSerialiser`). They are
reloaded in the RaceTeamManager constructor (v6 0xf39214) (R; the exact
on-disk file name is I).

**ScoreType** (v6 GoalTypeToString 0xf5d17c, jump table; the same strings in 14) (R):
0 LAPS_COMPLETED, 1 DISTANCE_TRAVELLED, 2 CARS_OVERTAKEN, 3 FASTEST_TIME,
4 HIGHEST_SPEED, 5 EVENTS_WON, 6 EVENTS_COMPLETED, 7 CARS_LAPPED,
8 COMBINED_TOP_SPEED, 9 COMBINED_RACE_TIME, other SCORE_TYPE_UNKNOWN.
The per-race score is measured on the phone (UploadGoalProgress 0xf3cb08:
overtakes rule set `raceteam_overtaking`, RaceMetrics top speed, laps,
spline distance, cars lapped, race timing) (R).

#### Reward string grammar (RaceTeamRewardParser::ParseRewards, v6 0xf9a83c; strings also in 14) (R, field meaning I)

```
TieredRewards:\n
a,b,c,d\n          <- any number of lines; 4 comma-separated ints each
TeamGoals:\n
a,b,c,d\n
```

- Lines end in `\n` or `\r\n` (R: it checks 0x0d and 0x0a). The separator is `,` (0x2c).
  The numbers go through `fmUtils::stringRangeToIntegerWithFailureValue`.
- Each TieredRewards line → `TieredReward(int,int,int,int)`. Its save keys are
  `nRank`, `nGold`, `nFame`, `nRDollars` (stored as HiddenValues). The order of
  the ctor arguments = (rank, gold, fame, R$) is **I**, from the key order.
- Each TeamGoals line → `TeamGoal(int,int,int,int)`. Save keys `nGoal`, `nGold`,
  `nFame`, `nRDollars`, so (goal score threshold, gold, fame, R$) (I).
- Then `ValidateRewards(tiered, teamGoals, scoreType)` (v6 0xf9a43c). It walks
  the tiers in order and fails on overlaps or bad ranks (I, read only in part).
  If it fails, the goal is not added.

#### Validity and "no schedule" (R)

- `GetCurrentGoalSchedule` (v6 0xf4c960): the record in the team-type list whose
  goal id = active goal, else the first with end > now.
- `IsScheduleValid(goalId)`: the record exists and its `nJobId` is a known job.
- `IsScheduleVersionValid`: the current schedule and every earlier one in the list
  must have jobs that exist.
- `GetActiveJob` (v6 0xf3b764): needs team id >= 1 and the "inactive" byte = 0.
  It picks start < now < end, sets the active goal id (+0x60) and score type
  (+0x64), and returns the job from `GetOrCreateRaceTeamJobSet(-99)`.
- "No active RaceTeam event" / "No RaceTeam events scheduled" are in
  `RaceTeamManager::RenderImGui` (v6 0xf5e00c; 14 0xfc45d8/0xfc4648): the debug
  ImGui panel only, not player UI.

#### Goals ↔ events (R, partly I)

- Any **career event** can count. `IsEligibleEvent` (v6 0xf5ea14) checks: the
  event or tier is unlocked, Exclusive Series access, Time Trial Tournament
  events excluded, the race type, then `GetEligibleEventRequirements(job)` (car /
  tier requirements taken from the goal's Job), owned eligible car
  (`RaceTeamEventRequirements::GetBestPlayerCar`). So a goal = one Job (the
  requirements) + a score type. No special race-team events are needed.
- `IsGameModeEligible(event, scoreType)` (v6 0xf3c9a8) filters modes per score type.
- Jobs: `IsRaceTeamJob(id)` = id is in job set **−99** (14: 0xfaedb0).
  In 14.0.1, `GetOrCreateJobSet` (0x116ae64) only creates the empty set.
  It is filled from the active goal by 0xfaaac8 (§7a, R).
- **raceteams.bin** (v6 `JobReader::LoadRaceTeamData`, 0x1125c00, called from the
  RaceTeamManager ctor and `LoadData`): an encrypted asset. Magic u32 `0x7a120`
  (500000), u32 count, then count × (u32 event id, str, str) →
  `map<int, RaceTeamEventData>` (two strings per event, I: banner/image names).
  **In 14.0.1 the file name string is gone and the loader (14: 0x1171498, same
  magic, same error text) has no caller** (no bl, tail call, adrp ref or
  relocation found). So it is dead code in 14.0.1 (I, strong).

### 7a. Who fills job set −99 in 14.0.1 (R, 2026-11-27)

Asked by Tom: "Race Teams: will we need a lib patch for this?" (#1115).
**Answer: no.** Read in the develified lib, every step below is R unless
marked.

**Every use of −99.** The lib loads −99 (`movn #0x62`) in 11 places, with
no `cmn #99`. One is the creator after `jobs.bin` (0x116ae30). The other 10
are in RaceTeamManager (0xfaac9c, 0xfaae84, 0xfab4ac, 0xfac04c, 0xfad69c,
0xfad960, 0xfad9d4, 0xfadf88, 0xfaedc4). All 10 call `GetJobSet`
(0x116d0a0, lookup only). `GetOrCreateJobSet` (0x116ae64) has two callers:
0x116ae38 (−99) and 0x116ae44 (−100). It allocates an empty 0x80-byte set
and copies nothing, unlike v6's 0x1120824.

**JobSet (14).** The set holds two vectors: `+0x08` holds indices into the
main job table (stride 0x138), and `+0x28` holds job ids.
- `Clear` (0x116dffc) empties both.
- 0xfab298 pushes an id onto `+0x28`.
- `AddJob` (0x116dbe8) looks the id up in the main table
  (`[[GOT 0x1f6e3e8]]+0x20`, sorted ids), resets that job (0x11692a4,
  0x1169310, 0x11693e8), and pushes its index onto `+0x08`.
- `FindJob` (0x116d1d4) searches `+0x28`. `IsRaceTeamJob` (0xfaedb0) is
  `GetJobSet(−99)` followed by `FindJob`.

**The filler: `UpdateActiveGoal` (0xfaaac8; name I, v6 `GetActiveJob`).**
1. It returns at once unless:
   - the team id `Character+0x1550` is ≥ 1;
   - the byte `+0x155d` is 0.
2. It takes the schedule list of the team type: `Character+0x1554`, 0 or 1
   (2 or more → 0). The list is at `manager+0x70 + type×0x18`.
3. Each record is 0x68 bytes. The parser (0xfab7e0) stores goal id `+0x00`,
   job id `+0x04`, start `+0x08`, end `+0x0c` and score type `+0x10`, in the
   wire order of §7. The function picks the record with start < now < end.
   "Now" comes from a vcall `+0x168` on `[GOT 0x1f6d5d0]` (I: server time).
4. It then:
   - looks the record's job id up in the **main job table** (0x116c140);
   - stops if the goal id is already active (`manager+0xb8`);
   - if `Character+0x1c0` = 1, calls 0xfaadf4 (deactivate; field not traced);
   - stores goal id and score type at `manager+0xb8/+0xbc`;
   - runs `GetJobSet(−99)`, then `FindJob`; if the job is not there, runs
     `Clear`, 0xfab298 (id) and `AddJob` (index), and sets the byte
     `set+0` to 1.
5. If the job id is not in `jobs.bin`, it writes `manager+0xb8/+0xbc` =
   (−1, 10) and calls 0xfa6a84, so nothing becomes active.
   `manager+0xb8` is not saved: the ctor (0xfa8b78) sets it, so after a
   restart the goal activates again and −99 is refilled.

**When it runs.** 0xfabf4c is called once, from the game update 0x13b6d44
at 0x13b72ec (`analysis/frame-rate.md`; the state is not traced). It calls
0xfaaac8 only when:
- `[[GOT 0x1f6d5d8]]+0x10c78` ≠ 0x17 (not traced);
- **team status `Character+0x15f8` = 1**;
- the byte `manager+0x1ac` is set (ctor 1; set to 1 again at 0xfada08;
  cleared only by the debug ImGui toggles 0xfc1e8c / 0xfc1f8c).

Otherwise it calls 0xfaadf4 (deactivate).

**Team status `Character+0x15f8`.** It is read through 0x10ab9a8 as
`+0x478+0x1180`. It is written only by the 10675 readers:
- 0xfafdcc;
- **0xfb0ea4**: own team info 0xfb0e00, the reader CC's probe answers;
- 0xfaca5c / 0xfacaf8: post-race `UpdateScoreCallback`;

and by CreateTeam (0xfb3fb4), JoinTeam (0xfb5958) and a save/restore path
(0x142d65c). The post-race 10675 (0xfac2f4) is sent only with an active
goal (goal id ≥ 0, eligible mode, −99 job state 2). So the first "in a
team" status **must come from the own-team 10675** (or Create/Join), not
from a race. The probe sends status 1.

**`jobs.bin`.** It decrypts with `rr3_nct`. The header is u32 −72 and
u32 5334 jobs. Each record starts with u32 −1, then the name, then the id
(I from the first records: 1 `ASSISTS_OFF`, 2 `ASSISTS_OFF_PLACE`). So the
probe's job 1 exists. Which career events count for a goal comes from
the job's requirements (`IsEligibleEvent`, below). A job with simple
car/tier requirements would suit a real challenge better (open).

**What the server must answer for a challenge** (options A + B, no lib
change):
- 10675 own team: status 1 and a team id ≥ 1. Team type 0/1 picks the list.
- 10673: a record in that list, with a `jobs.bin` job id and start < now
  < end.
- 10676 and 10678 for scores and results (§7).

**Option A (teams, members, wall, invites)** needs nothing from the lib:
none of those readers touches −99 or the job sets.

**Still open (I):** settled in §9.7 (2026-12-07): `+0x1c0` is the game
state, `+0x10c78` the current game mode, and 0x13b72ec runs in game state 1
or 3 (front end).

### Contributions and rewards

#### 10675/4465 after a race (R, v6 HandleGoalProgress 0xf3c514)
After an eligible race the phone first sends 10675 (team info / details) and
reads the reply with `UpdateScoreCallback` → `ProcessTeamDetailsBlob` (the same
reader as the team details screen). Then it sends 10676.

#### 10676 AddGoalContribution (v6 0xf3da54 type2 4509; 14 writer fad1e0..fad3ec type2 6086)

| v6 request field | 14 request | Notes |
|---|---|---|
| u32 rtMemberId | same | |
| u32 region | same | |
| u32 arg2 | u32 w2 | (I: active goal id, manager+0x60) |
| u32 arg3 | u32 w3 | v6 caller passes `Character+0x8dc` (I: team id copy, written by ProcessTeamDetailsBlob) |
| u32 HiddenValue | u32 (0x991c8c decode) | the **score** of this race (I) |
| u32 arg5 | u32 w5 | (I) |
| u32 [info+4]→ | u32 [x21+8]→ | (I: event id) |
| u32 info+0x30 | u32 hidden (0x991c8c) | (I) |
| u32 info+0x34 | — | |
| — | **5 × u32** (0xb2df00 decode) + 1 × u32 hidden | **new in 14**: extra race metrics (I: telemetry / anti-cheat) |

v6 sends 9 u32; 14 sends 14 u32 (R count). The server only needs to read field 3
(goal), 5 (score) and the prefix.

**Reply** (v6 AddContributionCallback 0xf4009c) (R):
`u32 rtMemberId; u32 personalContribution` (written as a HiddenValue to
manager+0xa8, the player's total for the goal) `; u32 goalId` (→ manager+0xb8).
If the team total reaches the goal target and the goal is still active, it shows
`ShowCompletedGoalToaster`. It always queues the telemetry "Event Completed in
Race Teams". An empty reply = upload failed (result 2 to the ProgressTask) (I).

#### 10766 ClampContribution (14 fadb8c; v6 PostRestoreContributionClamp 0xf3e23c, type2 4589)
- Sent after a save restore. v6 gates it on the server variable
  `RT_RestoreContributionClampEnabled`. ~~That string is not in 14~~: it is
  (0x48d872, default 1; §9.5, 2026-12-07), so phones send 10766 unless a
  server variable turns it off.
- Request: `rtMemberId, region, goalId (manager+0xb8), u32 (14: 0x10ab9a8();
  v6: Character+0x8dc), u32 contribution (hidden +0xa8)` (R).
- Reply: `u32 rtMemberId, u32 clampedContribution, u32 goalId`. It is applied
  only if the goal id equals manager+0xb8 (R). Unanswered = nothing changes.

#### 10678/2804 GetGoalResults (v6 0xf4a7ec / 14 fb6bac)
- Request (R): `rtMemberId, region, u32 teamId (14 C+0x1550), u32 lastRewardGoalId (14 C+0x15cc)`.
  Sent only when logged in and team id >= 1.
- Reply (v6 0xf4aa24) (R; names I). It is used only while the Rewards page exists:

| Field | Notes |
|---|---|
| u32 rtMemberId | |
| u32 N | results |
| N × { u32 → +0x00, u32 → +0x04, u32 → +0x0c, u32 → +0x08, 3 × { u32 → +0x10+4i, u32 → +0x1c+4i, str → +0x28+12i, str → +0x4c+12i } } | `ResultsDesc`. I: goal id, our team's rank, our score, number of teams; then the **top 3 teams** (rank/score, id/score, name, tag; drawn as `TOP_TEAM_LBL_TEAM/TAG/SCORE/REWARD_%d`) |

#### How rewards are paid (R): **on the phone, from the schedule**
- `RaceTeamRewardsPage::OnGuiEvent` (v6 0xd9a754) **gives gold
  (`GetGoldenWrenches().Give`) and R$ (`GetMoney().GiveMoney`)**. The amounts
  are `GoalSchedule::GetReward(rank)` from the **local tiered rewards**, with the
  rank from the 10678 ResultsDesc. The team-goal tiers come from
  `TeamGoal` lines. It then stores the goal id in Character+0xb5c (14 +0x15cc,
  `nLastRewardReceivedGoalId`) and saves. Telemetry "Credits Earned in Race
  Teams" / "Team Reward".
- `AnyPendingRewards` (v6 0xd8d498): an ended schedule whose goal id >
  last-reward goal id → the card shows rewards → 10678 is sent.
- So the server never sends currency. It sends the amounts in 10673's
  string and the rank in 10678. Cars are not possible here (only gold, fame, R$
  fields) (I).

### Social messages, shapes only. All start with the common prefix. The 14 writers match v6 field counts (R)

| Type/type2 | Function | Request after prefix (R count; names I) | Reply (R count; names I) |
|---|---|---|---|
| 10681/2821 | InviteMember / InviteFriend | u32 target (member id), u32 teamId | u32 rtMemberId, u32 status, u32 id, str name, u32 …; status → `GAMETEXT_RACE_TEAMS_INVITE_SUCCESS / ERROR_GENERIC / ALREADY… / TOO_MANY… / BLOCKED / NOT_AUTH…` |
| 10680/2820 | RequestJoinTeam / RequestJoinMember | 3 × u32 (team id, flag, …) | u32 rtMemberId, u32 status, u32, str; `REQUEST_SUCCESS / ERROR_ALREADY / TOO_MANY / BLOCKED / GENERIC / LEAVE_ERROR_LOCKED` |
| 10679/2819 | KickMember | u32 rtMemberId of the member | u32 rtMemberId, u32 status (`LEAVE_ERROR_LOCKED`, `LEAVE_ERROR_GENERIC`); then refreshes GetMembers |
| 10685/2907 | AcceptInvite | (none) | u32 rtMemberId; then ForceUpdateTeamDetails (10675) |
| 10686/3538 | DeclineInvite | (none) | u32 rtMemberId; then 10675 |
| 10686/3538 | CancelInvite / CancelFriendInvite | 3 × u32 | u32 rtMemberId, u32, u32 |
| 10683/2905 | AcceptRequest | u32 member | u32 rtMemberId; then 10675 |
| 10684/2906 | DeclineRequest | 3 × u32 (member, …, block flag) | u32 rtMemberId |
| 10687/2919 | GetTeamRequests | u32 teamId | u32 rtMemberId, u32 N, N × { u32, u32, u32, str, u32, str, u32, str, u32, str, u32, str, u32 } → `MemberDesc` (5 strings, I: name / tag / platform ids …) |
| 10689/2923 | PostWallMessage | u32 teamId, str text (R, §6a) | u32 rtMemberId, u32 status (0 ok, 1 profanity popup, 2 nothing, ≥ 3 connection error; R, §6a) |
| 10690/2924 | GetWallMessages | u32 teamId (R) | Settled in §6a (R): u32 rtMemberId, u32 N, N × { u32 time, u32 author RT id, str text, str author name, u32 K, K × (str, str), str colour }, u32 poll seconds. The phone also adds its own system posts for the current or previous challenge (`GAMETEXT_RACE_TEAMS_WALL_CHALLENGE_*`) |

Notes:
- **Superseded for 14.0.1 by §8 (2026-12-07)**, which reads every field.
- The social field lists are counted from v6 Pack/Unpack calls. Which value is which
  (team id vs member id, the meaning of the status codes) is **I** and was not traced.
- Every reply's first u32 overwrites the phone's RT member id. A server that
  answers must send the same id each time, or 0 (I: 0 = no RT member yet).

## 8. Team management, field by field (R, 2026-12-07)

Traced for #1115 (A step 2). Source: the 14.0.1 writers and readers, with
v6's symbol names as the guide (`RaceTeamManager::RequestJoinTeam` v6
0xf4f0a8, `RequestJoinMember` 0xf4e028, `InviteMember` 0xf4ccf8,
`AcceptRequest` 0xf51a34, `DeclineRequest` 0xf5202c, `KickMember` 0xf4f51c,
`GetTeamRequests` 0xf5252c, `RaceTeamManageTab`, `RaceTeamInvitePage`,
`RaceTeamRequestPage`). Every request starts with `rtId, region`; every
reply with `rtId`. On CC the RT id is the CC member id, so "RT id" and
"member id" below are the same number. **This section replaces the
"social messages, shapes only" table of §7 for 14.0.1** (that table is
v6 counts; the 10687 shape there is wrong for 14).

### 8.1 Who is leader (R)

- `IsRaceTeamOwner` (14 0x152de4c) is one test: `Character+0x1608` (own
  RT id) **==** `Character+0x1558`. There is no officer or admin rank.
- `+0x1558` is written by the **first u32 after the 4 strings** of the
  10675 status-1 reply (0xfb0e00, 0xfafcac, post-race 0xfaca5c), of the
  10671 join reply (0xfb5954), and by create (0xfb3fb8, sets it to self).
- Gated on it: the Manage tab (tab 5, 0xeb3b68) and its polling; the Info
  tab's edit widgets (0xeb920c); the Members tab's kick / cancel-invite menu
  (0xebcb4c, 0xebcd4c); the player context menu (Invite vs Join: 0xd6ecac,
  0xd6ee04, 0xda51d0, 0xdb50d4); a marker on the leader's wall posts
  (0xeb7664).
- **CC v6.94 sends 0 there**, so nobody is leader once the first 10675
  arrives (even the creator): no Manage tab, no edit, kick or invite.

### 8.2 The 10675 status-1 tail (R, readers 0xfb0e00 / 0xfafcac / 0xfaca5c; one layout)

After `rtId, 1, teamId, type, str name, str tag, str motto, str description`
(name/tag/motto/description confirmed in game 2026-12-02):

| # | Wire | Goes to | Shown / used | CC should send |
|---|---|---|---|---|
| 1 | u32 | `C+0x1558` | `IsRaceTeamOwner` (§8.1) | **leader RT id** |
| 2 | bool | dropped | – | 0 |
| 3 | u32 | `C+0x1560`; Overview tab `UpdateTeamInfo` 0xeb6070 | **team rank, 0-based**: "#rank+1" when rank ≥ 0 **and** a current goal exists, else "-" (0xeb623c..0xeb6248). Also the reward tier for rank+1 | rank in the current goal, **−1 (0xFFFFFFFF) = none** |
| 4 | u32 | HiddenValue `manager+0x178` (CachedTeamScore) | Overview score (`CreateScoreString`), TeamGoals progress ("[0] to go", 0xec3c08) | **team score** in the current goal |
| 5 | str | an Info-tab label (not traced) | – | "" |
| 6 | bool | byte `C+0x155c` | PUBLIC/PRIVATE on the edit page (0xebaa80), Invite and Request pages; **sent back as the 10682 type** (UpdateTeam 0xfb2aec packs `+0x155c & 1`) | **1 = private** (same as `type`) |
| 7 | u32 | Info tab | shown as now − value (I: creation time, Unix s) | the team's `created` |
| 8 | u32 | Info tab (0xeb9a64) | 1 NOT ACTIVE, 2 ACTIVE, 3 VERY ACTIVE | activity (§8 design) |
| 9 | u32 | HiddenValue `manager+0x190` | the player's **personal total** for the goal in #10 | personal total |
| 10 | u32 | `manager+0x1a8` | goal id that #9 belongs to (checked 0xfada18) | that goal id, or −1 |

The reader also sets `C+0x15fc` = −1. **Second CC bug:** #6 = 0 makes the
edit page show a private team as public and send type 0 back with any
motto/description edit, so **editing a private team turns it public**.

The Info tab's rank label: the management trace saw it shown only when
the value is > 0 (I; the Overview's ≥ 0 test is R). Send rank 0 for the
top team and check both tabs in game.

### 8.3 Join requests (R)

**10680 request** (writers 0xfb9914 by team, 0xfb914c by player):
`u32 targetMember, u32 teamId, u32 flag`.

| Sent from | Fields |
|---|---|
| Join page, for a team whose list entry is private (`+0x68`); Leaderboard tab 0xebfac0; View-team popup 0xfc576c | `−1, teamId, 1` |
| Player context menu "JOIN TEAM" (non-leader only; a leader gets "INVITE TO TEAM") | `memberId, −1, 0` (join that player's team) |

**10680 reply** (0xfb9418): `u32 status, str teamName` (replaces
`[szTeamName]`). The popup always shows:

| Status | Text (game text) | Then |
|---|---|---|
| 0 | "You have requested membership to Race Team [szTeamName]" | sends 10675 |
| 1 | "You are already a member of a Race Team." | ShowPage(0), 10675 |
| 2 | "Race Team [szTeamName] has already exceeded the maximum number of members." | – |
| 3 | "…exceeded the maximum number of simultaneous membership requests." | – |
| 4 | "You have already requested membership to a Race Team." | – |
| 5 | "You have been blocked from requesting membership to this team." | – |
| 9 | "Your Race Team is currently locked" | – |
| 6–8, ≥ 10 | "Could not request Race Team membership." | – |

**10687 GetTeamRequests** (writer 0xfbbc7c): `u32 ownTeamId`. Sent on
**every hub open by any member** (0xeb32bc, not leader-gated) and by the
Manage tab refresh (0xebb8d8, leader, ≥ 120 s since the last). Reply
(0xfbbf2c): `u32 N, N × {u32 rtId, u32 ccId, str name, str, str, str
(skipped), str, u32 level}`: the 10672 row with a one-value tail. The
§7 v6 shape (5 strings, 13 values) does not apply to 14. Rows go to a map
keyed by rtId; the Manage tab ("INVITE REQUESTS",
`RaceTeamListRow_InviteRequests.xml`) prints the u32 with "%d" (I: level)
and shows a green count badge ("99+" at ≥ 100) while the list is not empty.

**Manage tab buttons** (0xebba70; rows found by ccId, 0xfbe9ec):
Accept → 10683; Decline → 10684 `(id, −1, 0)`; "BLOCK REQUESTS" → 10684
`(id, ownTeam, 1)`; view garage.

**10683 AcceptRequest** (0xfbb4e4): `u32 memberRtId`; **no team id**.
Reply (0xfbb608): RT id only, no status, no popup; then 10672 and 10675,
even after an empty reply. The accepted player learns it from their own
next 10675 (status 1).

**10684 DeclineRequest** (0xfbb8e4): `u32 memberRtId, u32 teamId, u32
block`. Three senders: the leader declines `(id, −1, 0)`; declines and
blocks `(id, ownTeam, 1)`; **the requester cancels their own request**
from the Request page `(ownRtId, −1, 0)` ("CANCEL REQUEST", 0xeaef48 /
0xeaef80 / 0xeaf008). Reply (0xfbba44): RT id; then 10675.

### 8.4 Invites (R)

**10681** InviteMember (0xfb8850, context menu, leader only) and
InviteFriend (0xfb8c90, friends popup) send the same: `u32 targetId, u32
ownTeamId`. Replies: InviteMember (0xfb8990) `u32 status, str playerName,
u32 targetId`; InviteFriend (0xfb8dd0) the same plus a u32 (I: team id).
Send all five; the member reader ignores the extra. **Echo targetId**: the
friends popup finds its row by it.

| Status | Text |
|---|---|
| 0 | "[szPlayerName] has been invited to your Race Team." (friend variant: no popup, the row turns "invited") |
| 1 | "[szPlayerName] is already on another Race Team." |
| 2 | "You have exceeded the maximum number of Race Team members." |
| 3 | "…maximum number of simultaneous invites for your Race Team." |
| 4 | "[szPlayerName] is already joining another Race Team." |
| 5 | "You have been blocked from requesting to join this team" |
| 6 | "Only the team admin can invite players to your Race Team." |
| ≥ 7 | "Could not invite player to your Race Team." |

On 0 both mark the target in a local "invited" set (0x13565a4). No refresh
follows; the pending row shows at the next 10672.

**10685 AcceptInvite / 10686 DeclineInvite** (0xfba10c / 0xfba6b8, from the
Invite page buttons): `rtId, region` only, **no team id**. Readers (0xfba3e0
/ 0xfba940) read the RT id only, then send 10675; Accept also stores the
join time (`C+0x1288`). Both buttons first clear `+0x155d` and show page 0.

**10686 CancelInvite** (0xfbac14, Members tab, leader, on a pending row):
`u32 memberRtId, u32 0, u32 ownTeamId`. **CancelFriendInvite** (0xfbb0e0,
friends popup): `u32 0, u32 friendId, u32 ownTeamId`. Readers (0xfbad64 /
0xfbb230): `u32 id, u32 x`; they un-mark the id, reset the popup row,
send 10675; CancelInvite also removes the Members-tab row whose ccId = id
(0xebd1c4). **Telling the three 10686 apart:** 2 u32 = decline; 5 u32 with
field 3 ≠ 0 = cancel (member); 5 u32 with field 4 ≠ 0 = cancel (friend).

### 8.5 Kick (R)

**10679** (0xfb9bf0): `u32 memberRtId`, sent after "Are you sure you want
to kick this team member? Note that any competition score they are
contributing to your team will be lost." Leader only, non-pending rows.
Reply (0xfb9f00): `u32 status`: 0 no popup; 2 "Your Race Team is currently
locked"; else "There was an error". Then always 10672 `(−1, −1)`.

**The kicked player's notice** (0xfb0728) comes from their next 10675
**status 0 with their old team id**, which in 14 carries `str, str, u32
reason` (**not** §6's v6 "str + u32"). Toaster `"[" + str2 + "] " + str1`
(I: str1 name, str2 tag):

| Reason | Toaster |
|---|---|
| 2, 6 | "You have been kicked from your race team [szTeamName]" |
| 4, 5 | "Your race team [szTeamName] has been disbanded. Please contact support for further details." |
| 7 | "… has been disbanded due to inactivity." |
| other | none |

Shown only if the reply's team id ≥ 1 and equals `+0x1550` or `+0x15fc`,
and only in front-end state 3 (else kept in `+0x15fc` for later).
`GAMETEXT_RACE_TEAMS_WALL_PLAYER_HAS_BEEN_KICKED` ("[szPlayerName] has been
kicked from the team.") exists but the lib never uses it (a CC system wall
post could, §6a).

### 8.6 How a player learns of an invite or a request (R)

Only by polling **10675 with team id −1** (ForceUpdateTeamDetails 0xfaf644,
reader 0xfafcac). No push: 14 `UpdateAdminNotifications` (0xfaa090) only
turns a push text into a toaster, and we serve none (I).

- **Timer** 0xfaa300: every **3600 s** out of a team (or with `+0x155d`
  set), every **300 s** in a team (60 s in one screen state), and once
  right after start.
- **Invite and Request pages:** every 300 s while open.
- After the replies to 10680, 10683, 10684, 10685, 10686 and the card's
  retry button.

| 10675 status | Poll reader 0xfafcac | Hub reader 0xfb0e00 |
|---|---|---|
| 2 (invited) | parses the **full status-1 record** (any status ≠ 0), then **page 6** (Invite: "You have been invited to join", Accept / Decline) | reads nothing more; sets `+0x155d` = 1; page 6 |
| 3 (requested) | full record, then **page 7** (Request: "You have sent a request to join", Cancel) | reads nothing more; page 7 |

Both pages draw the team from the stored fields (4 strings at
`+0x1568..+0x15b0`, PUBLIC/PRIVATE from `+0x155c`), so **status 2 and 3
must carry the team's full record**. With a real team id ≥ 1 the poll
path leaves the phone thinking it is in that team (it then polls 10690
and sends 10687 / 10678 for it, on the 300 s timer); neither page uses the
id, so **send team id 0** (I). While CC keeps answering 2 or 3 the player
stays on page 6 or 7, so they cannot reach Create or Join (R); Create and
Join have no pending check of their own (I).

`+0x155d` is set only by 0xfb16ac (hub reader, status 2) and cleared by
the Invite page buttons. While set, the phone acts as not in a team (no
10472 friends gate, no wall poll, no 10687 / 10678 / 10690, no goals,
3600 s timer). Whether it survives a restart: I.

### 8.7 Pending rows in the member list (R)

10672 rows with `pending` = 1 (§10.1) show "PENDING INVITE", sort last,
can't be opened, and give the leader "CANCEL INVITE" instead of "KICK
MEMBER". They count in the "N/Max" header (so members + pending ≤ max).

## 9. Challenges in 14.0.1, field by field (R, 2026-12-07)

Extends §7 and §7a. **[fix §7]** marks corrections to §7.

### 9.1 10673 record: fields 7–15 (R, parser 0xfab7e0)

| # | Field | Use | Send |
|---|---|---|---|
| 7 | featuredEventId (+0x2c) | if > 0, a race without a career event doesn't count (0xfc2498) | 0 |
| 8–11 | nReward1..4 | **legacy gold curve**: if nReward1 ≥ 1 the reward text is ignored (GetReward 0xfca6b0: ranks 1–3 = nReward1–3; rank r ≥ 4 = round((1 − (r−3)/(N−3)) × (nReward4 − nRewardLast) + nRewardLast)) | 0 |
| 12 | nRewardLast | legacy curve end | 0 |
| 13 | nNumRewards | legacy rank count; also "TOP [nNumTeams] TEAMS WILL BE REWARDED" (0xfca814); 0 → last tier rank − 1 | 0 |
| 14 | nMaxDelta | the phone **does not upload** a race whose delta > it (0xfac7a4); never clamps | per goal (§ design) |
| 15 | nMaxScore | the phone does not upload when the new personal total or best > it (0xfac7b0) | per goal |

The record has **no target score**: the targets on screen ("Complete [0]
laps", "[0] to go", "TEAM GOAL COMPLETED") are the **TeamGoals
thresholds** against the team score (0xec3f70..0xec4024). New in 14
(0xfabd8c): after parsing, the job's track requirement is checked against
the score type; a mismatch only logs a warning.

"Current" goal = the active one, else the first with end > now (0xfb8514).

### 9.2 Reward text: grammar and checks (R, parser 0xfcba40, ValidateRewards 0xfcb728)

```
TieredRewards:\n
rank,gold,fame,rdollars\n      ranks 1-based, strictly increasing
...
rankEnd,0,0,0\n                last line all zero: the terminator
\n                             empty line ends the tiers (required)
TeamGoals:\n                   required, even with no lines
teamScore,gold,fame,rdollars\n thresholds strictly increasing
```

- Lines end `\n` or `\r\n`, 4 integers each; a bad integer fails the parse.
  **On failure both lists are cleared** (0xfcc278) and the goal is still
  added, without rewards ("Failed to parse…", 0xfabbf4).
- ValidateRewards fails when: no tier line; a rank ≤ the previous (first
  ≥ 1); any amount < 0; a tier other than the last gives nothing; **the
  last tier gives anything**; score type 3 or 9 with any TeamGoals line; a
  threshold ≤ the previous; a TeamGoal that gives nothing.
- **Tier i covers ranks rank_i .. rank_{i+1} − 1** (0xfca6e4); ranks below
  the first tier's rank get tier 0; rank < 1 gets nothing.
- **Amounts are per team.** The phone pays each member
  **ceil(amount / memberCount)** (tiers: 10678 memberCount, 0xec13b4;
  TeamGoals: 10726 memberCount, 0xec5adc). **Only gold (currency 1) and R$
  (currency 2) are paid; fame never is.**

### 9.3 10676 and the post-race 10675 (R)

**10676 request** (writer 0xfad1e0, from UploadGoalProgress 0xfac344):
`goalId (manager+0xb8), teamId (C+0x1550), oldPersonal (manager+0x190),
newPersonal, eventId or −1, u32 (HiddenValue info+0x70), 5 × f32 bits
(info+0x88..+0xe8), u32 bool (game mode == 24, P2P)`. **[fix §7]**: field 5
is the personal total *before* the race and field 6 the new value (old +
delta; for types 3, 4, 8, 9 the new best), not "the score of this race".

**Per-race value** (jump table 0x4f7c46):

| Type | Value | Unit |
|---|---|---|
| 0 laps | laps completed | laps |
| 1 distance | HiddenValue / 256 | **metres** (R: shown ×0.001 km or ÷1.609 mi) |
| 2 overtakes, 7 cars lapped | `raceteam_overtaking` rule counters | count |
| 3, 9 time | race time; sent only if lower than the old best or old = 0 | ms (I) |
| 4, 8 top speed | top speed; sent only if higher than the old best | raw: **km/h = raw × 900 / 65536** (300 km/h ≈ 21845) |
| 5 wins | `manager+0x158` | count (I: 1 per win) |
| 6 completed | 1 | count |

A delta < 1 is not uploaded.

**10676 reply** (0xfaee10) **[fix §7]**: `rtId, u32 (telemetry "Member Id
Age" only), u32 personalTotal → manager+0x190, u32 goalId → manager+0x1a8`.
The progress toaster (0xfade00) shows only if the total equals what the
phone sent and the goal has not ended. **No 10676 reply carries the team
total; only 10675 does** (§8.2 #4).

**Post-race 10675** (0xfabfb4 → writer 0xfac2f4): sent only with an active
goal, the game-mode check passed (§9.6) and **the −99 job in state 2**
(0x11695d4: the job's own conditions met in that race). Its third field is
**the goal id** (`manager+0xb8`, R at 0xfac2a4), **not a team id** [fix
§7]. If `manager+0x1a8` already equals the active goal it skips 10675 and
sends 10676 directly; otherwise it zeroes the personal total and sends
10675 first. The reply is the §8.2 layout. So **CC must answer a 10675
whose third field is a goal id like the own-team 10675**, and goal ids
must never be team ids (CC teams start at 1000; e.g. goals from
1,000,000, I).

### 9.4 10678 results and how rewards are claimed (R)

Request (0xfb6a58): `teamId, lastRewardGoalId (C+0x15cc)`, sent when the
Rewards page shows (0xec2230). Reply (0xfb6c14): `u32 N, N × {goalId,
rank0, memberCount, teamScore, 3 × {u32 shown, u32 score, str name, str
tag}}`:

| Field | Use |
|---|---|
| rank0 | **0-based**; pays GetReward(rank0+1) (0xec0bec), shows rank+1 as an ordinal; < 0 blank |
| memberCount | divisor; "YOUR SHARE: %s / %d"; ≤ 0 shows no reward |
| teamScore | HiddenValue `nResultScore`, shown |
| top 3 | drawn only if `shown` ≥ 1; tag as `[%s]`; reward GetReward(1..3) |

N = 0 shows "NO REWARDS FOUND". The tier reward (0xebfe3c) pays gold and
R$, then stores goalId in `C+0x15cc` and saves. TeamGoals lines are
claimed separately once the team score reaches them (0xec4b64), each line
once (`C+0x15d0` nTeamGoalRewardsGoalId, vector `C+0x15d8`).

**When rewards are pending** (AnyPendingRewards 0xeb4974): a current goal
exists **and** some goal in the list has `lastRewardGoalId < id <
current.id`. So **a goal's rewards can be claimed only while a newer,
higher-id goal is current and the old goal is still in the 10673 list.**
On first use (`C+0x15c8` = −1) the phone sets lastActive = current id and
lastReward = current id − 1 (0xeb47a0): no older goal is ever claimable.

### 9.5 10766 and 10726 (R)

- **10766** (sender 0xfada34, reader 0xfadbf4): `goalId (manager+0x1a8)
  [fix §7: not +0xb8], teamId, personal`. Reply `rtId, personal, goalId`,
  applied only if the goal matches (sets `manager+0x190`).
  **[fix §7]** `RT_RestoreContributionClampEnabled` **is in 14** (string
  0x48d872, used at 0xfada6c, default 1). The caller is 0xcce5a0 (I: after a
  cloud restore).
- **10726** (sender 0xfb83c4, from the TeamGoals reward page 0xec58cc, at
  most once per 10 s): `teamId, currentGoalId`. Reply `u32 memberCount →
  manager+0x218` (TeamGoals divisor; < 1 shows nothing), `u32 x →
  HiddenValue manager+0x220` (no reader found).

### 9.6 Game modes per score type (R)

Mode ids (name table 0x1e617b8): 0 ELIMINATION, 1 H2H, 2 CUP, 3 ENDURANCE,
6 SPEED_RECORD, 7 CONE_CHALLENGE, 8 AUTOCROSS, 9 SPEED_SNAP, 10 DRAG_RACE,
11 HOT_LAPS, 12 TOURNAMENT, 17 HUNTER, 18 TIMETRIAL, 19 FUEL, 20 NASCAR,
21 SPEED_GATE, 22/23 CUP, 24 P2P.

Events listed (0xfa7cc0): if the job has `COMPETE_IN_EVENT_TYPE` modes, only
those; else IsGameModeEligible (0xfa7e08). After the race (table 0x4f7c3c),
these modes never upload:

| Type | Modes that don't upload |
|---|---|
| 0 | AUTOCROSS, SPEED_SNAP, DRAG, HOT_LAPS, SPEED_GATE |
| 1, 4, 8 | HOT_LAPS |
| 2 | SPEED_RECORD, AUTOCROSS, SPEED_SNAP, DRAG, HOT_LAPS, HUNTER, TIMETRIAL, SPEED_GATE |
| 7 | as 2, but HUNTER allowed |
| 3, 9 | everything except H2H, CUP, TIMETRIAL, NASCAR |
| 5, 6 | none |

### 9.7 §7a open items, settled (R)

- **`Character+0x1c0` is the game state.** The "Character" pointer
  `[GOT 0x1f6d5d8]` is the global CGlobal; `+0x1c0` is written only by
  SetGameState (0x13b6000; v6 `CGlobal::game_InitState`). While the state is
  1 (I: start-up), 0xfaaac8 does not activate a new goal.
- **`+0x10c78` is CGlobal's current game mode** (v6 `CGlobal+0xe040`, used
  by `WiFiGame::IsMultiplayer`). 0x17 = 23, the second CUP entry; which
  events use mode 23 is not settled (I).
- **0x13b72ec runs only in game state 1 or 3** (0x13b7260:
  `(state | 2) == 3`). State 3 is the front end: goals activate in the menus.

### 9.8 jobs.bin and goal jobs (R for the data, I for the fit)

- Layout (R, from the data and 14 LoadJob 0x116fea8): `i32 −1, str name,
  u32 id, str, str, i32 ×3, str, u32 8, FEATS, str descKey, …`. FEATS =
  `u32 n`, n × `u32 kind`: kind 0 = `{u32 featId, u32 np, np × {u32 type;
  0/1 → i32, 2 → str}}`; kinds 1–14 = a group `{u32 ng, ng × {type, value,
  u32 idx}, FEATS}`. Feat names: table 0x1e4f870.
- **GetEligibleEventRequirements(job)** (0xfaaf40 → 0xfa7210) walks the
  top-level simple feats and the children of top-level OR groups: 1
  DRIVE_A_CAR (car ids, or a manufacturer string; empty = any car), 2
  COMPETE_ON_TRACK, 4 COMPETE_IN_EVENT_TYPE (replaces the default mode
  table), 189/190 assists-off flags, 182 APPLIED_DECAL. Other feats still
  have to be met for the job to reach state 2.
- **Job 1 `ASSISTS_OFF`** (the probe's): no car, track or mode requirement,
  but its feats need **braking and steering assists off** for a race to
  count (state-2 gate R; what the feats check is I from their names and
  "Complete the event with all driving assists off"). A probe test must
  turn assists off.
- **jobs.bin holds EA's 387 goal jobs, ids 9001–9871**
  (`RACE_TEAM_GOAL_*`, description keys
  `GAMETEXT_RACE_TEAM_GOAL_<name>_DESC`). All end with {RACE_END,
  MINIMUM_PLACE 22 or 43}, i.e. finish the race. Suited to level 10+
  (requirements R; score type from the job's name and text, I):

| Job | Name | Requirement | Score type |
|---|---|---|---|
| 9081 | OPEN_TOP_SPEED | none | 8 COMBINED_TOP_SPEED |
| 9023 | HIGHEST_SPEED_WITH_OFF_TRACK | none | 4 HIGHEST_SPEED |
| 9074 | ELIMINATION_3 | mode ELIMINATION | 5 EVENTS_WON |
| 9063 | OVERTAKING_ENDURANCE_MODE | mode ENDURANCE | 2 CARS_OVERTAKEN |
| 9176 | ENDURANCE_TOP_SPEED | mode ENDURANCE | 8 COMBINED_TOP_SPEED |
| 9422 | 850_BMW_DISTANCE | any BMW | 1 DISTANCE_TRAVELLED |
| 9324 | DODGE_DISTANCE | any Dodge | 1 DISTANCE_TRAVELLED |
| 9425 | 850_FORD_OVERTAKING | any Ford | 2 CARS_OVERTAKEN |
| 9399 | 810_BMW_OVERTAKING | any BMW | 2 CARS_OVERTAKEN |
| 9090 | AUTOCROSS_WINS | mode AUTOCROSS | 5 EVENTS_WON (Autocross at level 10: not checked) |

  Avoid: laps goals (every EA laps job names a track), P2P jobs, types 3
  and 9 (no TeamGoals allowed).

### 9.9 What CC computes for a goal (I unless marked)

- Team score per goal: types 0, 1, 2, 5, 6, 7 = sum of members' totals;
  4 = max of members' bests; 3 = min; 8, 9 = sum of members' bests (from
  EA's job texts, e.g. "COMBINED TEAM TOP SPEED").
- Rank (0-based) per goal; higher is better except types 3 and 9.
- The personal total per member per goal (10676 reply, 10675 #9/#10).
- memberCount per team per goal (10678, 10726).

## 10. Member rows, the team board and team rank (R, 2026-12-07)

### 10.1 10672 member rows (R, reader 0xfb2180; v6 OnGetMembers 0xd97848, MemberSort 0xd9775c)

**Request**: `u32 teamId (−1 = own), u32 goalId` (the current-or-previous
goal, or −1; after a kick `(−1, −1)`; join page `(team, −1)`).

**Reply**: `u32 teamId` (the join page matches it, 0xfb7be0 → 0xeb2a08;
the other readers drop it), `u32 N`, N × row:

| Wire | 14 offset | Use |
|---|---|---|
| u32 rtId | +0x00 | own row = `C+0x1608`: LEVEL then shows the phone's own level (0xd20d54) |
| u32 ccId | +0x04 | `IsMemberPending` looks rows up by it |
| str name | +0x08 | the row's name |
| str ×4 (the 3rd skipped in 14) | +0x20, +0x38, +0x50 | a `UserInfo` for the avatar (I: social ids); all empty = no avatar. Send "" |
| u32 **score** | +0x68 | the member's total for the requested goal. **"-" when the phone has no current or previous schedule** (0xfbed74); else `CreateScoreString(score, type)` |
| bool **leader** | +0x70 | sorts first; shows a row element (I: leader badge), else hidden |
| u32 **level** | +0x6c | the LEVEL label ("%d") on other members' rows |
| bool **pending** | +0x71 | "PENDING INVITE", sorts last (§8.7) |

The wire tail is **score, leader, level, pending** (not the struct order).
Sort: leader, pending last, score ↓, level ↓, RT id ↓ (`MemberSortNoScore`
without score when there is no schedule). **No code fills a per-member
RANK**; the screenshot's empty RANK column is not fed by any field (I: the
leader-badge slot).

**Driver level:** no Race Teams request carries it. **10688/2920 does**
(builder 0x15292c4, sender 0x152959c): `u32 N, N × (str key, str value)`,
no RT prefix, keys `Gold`, `RDollars`, `Level` (= 0xd20d54 as a decimal
string). It is sent at least once a session (with 10555,
`analysis/cloud-save.md`); exactly when: I. CC ignores 10688 today.

### 10.2 Team leaderboard: 10477 kind 3 (R)

- 14 `LeaderBoardType::RaceTeams` (0xcdfc18, from the Leaderboard tab
  0xebeb78 / 0xebebdc; v6 0xa0ab8c, Refresh 0xd99070) builds **type 3**
  with params **(goalId, ownTeamId, scoreType)** of the current-or-previous
  goal. **No schedule → no request.** Payload: `3, 3, goalId, teamId,
  scoreType`, then the usual sync tail (I: as Time Trial). Then
  `SyncPlayerEntry(−1)` (0xebec80; I: a second 10477 for the own row).
- **Reply: the ordinary 10477 reply** (14 reader 0xce06a8; v6
  FillOutLeaderboard 0xbe039c). Header `A` (index of the highlighted row,
  −1 = none), `B`, `C`, `N`; per row: s1 = team name; s5 = tag, shown
  `[tag] name` when the row's team id (14 +0x80, I from the v6 layout) ≥ 1;
  rank (+0x84) shown +1; score (+0x88) formatted by
  `GetLeaderboardScoreType` (0xfc1e40, table 0x4f89c0):

| Goal type | Table type |
|---|---|
| 0, 2, 5, 6, 7 | 8 (I: integer) |
| 1 | 5 (I: distance) |
| 3, 9 | 0 (I: time) |
| 4, 8 | 3 (I: speed) |

- **CC today** sends 10477 to the Time Trial path unless word 0 = 2, and
  reads offset 8 (here the goal id) as an event id (`rr3_cc_blob.py`
  `leaderboard_request`), so the team board gets wrong or no rows.

### 10.3 The RANK box (R)

- **Overview tab**: from the own 10675 (§8.2 #3, #4): "#rank+1" when
  rank ≥ 0 and a current goal exists, else "-". **CC sends 0, so it shows
  "#1" whenever a goal is current.** Not from 10477.
- **View-team popup** (reader 0xfb1c40): after the 4 strings: u32 (dropped),
  bool (dropped), **u32 rank** → OnGetRank (0xec6ff4: < 0 "-", else "#N"),
  u32 (dropped), str, **bool private** → OnGetTeamType, u32, u32 →
  OnGetTeamDetails (0xec691c).
- **CC bug: the view popup's 10675 request has 4 words**: writer 0xfb19bc
  packs `rtId, region, goalId (or −1), teamId` (R, 0xfb1a5c..0xfb1aac;
  v6 GetViewTeamInfo 0xf43738 the same). The other 10675 writers send 3.
  CC takes word 2 as the team, so the popup shows the asker's own team (no
  goal) or the team whose id equals the goal id. With 4 words, the team is
  word 3.

## 11. Leftovers (R unless marked)

- **10725**: the returned name and tag texts are never shown;
  `OnValidateTeam` (v6 0xd881f4) only compares them with the page's current
  text to drop a stale reply, then sets the validation state. Send them
  back unchanged.
- **10670 / 10671 tails** = the §8.2 tail (u32 #1 = leader).
- **Not settled:** the 10669 last two u32 per team (members, max: I);
  the 10674 leave reply's u32 / str / u32; the 10675 status-1 str #5 and
  bool #2; 10726 field 2; the 10676 fields 7–14; when 10688 is sent; which
  events use game mode 23.
