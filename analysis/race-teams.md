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
  0xfab5a4..0xfbce20); RETR0's names agree (#1104).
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
| 10675 | 0xfb0e00 (own), 0xfafcac, 0xfb1c40 | status (→ `Character+0x15f8`), team id; status 1: type, str ×4, u32 ×4, str, u32 ×5 (**4 strings, not v6's 5**); status 0 with team id ≥ 1: str, u32 (disband notice) |
| 10672 | 0xfb2180, 0xfb73a0, 0xfb7be0 | u32, N, N × (u32, u32, str, str, str, str (skipped), str, u32 ×4) |
| 10682 | 0xfb2ef8 | – |
| 10726 | 0xfb8670 | u32, u32 |
| 10681 | 0xfb8990 / 0xfb8dd0 | u32, u32, str, u32 (+ u32 for the friend variant) |
| 10680 | 0xfb9418 | u32, u32, str |
| 10679 | 0xfb9f00 | u32 |
| 10683, 10684, 10685, 10686 (decline) | 0xfbb608, 0xfbba44, 0xfba3e0, 0xfba940 | – |
| 10686 (cancel) | 0xfbad64, 0xfbb230 | u32, u32 |
| 10687 | 0xfbbf2c | N, N × (u32, u32, str ×3, str (skipped), str, u32) |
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

**Still open (I):**
- `Character+0x1c0` = 1 deactivates;
- `+0x10c78` ≠ 0x17;
- which game state runs 0x13b72ec.

Only the probe shows them in game.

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
  `RT_RestoreContributionClampEnabled`. **That string is not in 14**, which
  matches phones sending 10766 after every restore (I).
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
- The social field lists are counted from v6 Pack/Unpack calls. Which value is which
  (team id vs member id, the meaning of the status codes) is **I** and was not traced.
- Every reply's first u32 overwrites the phone's RT member id. A server that
  answers must send the same id each time, or 0 (I: 0 = no RT member yet).
