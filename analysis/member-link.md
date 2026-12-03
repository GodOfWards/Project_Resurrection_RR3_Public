# Linked members: cloud save hooks and CC paths (research, 2026-11-19, issue #979)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Research for #979 (one player on two phones: linked member ids, one shared
career). R1 and R2 are static reading of the develified lib (md5
`0e8cc145…`) and `game/dex/classes2.dex`. R3 is a read of
`tools/rr3_cc_server.py`, `tools/rr3_mp_server.py` and
`tools/rr3_member_move.py` on `main` (2026-11-19). **Nothing here is
tested on a phone.** "Traced" means the code was followed; "guessed" means
it was inferred. The bytes at the four patch sites in §4 were checked
against the lib.

Background: [cloud-save.md](cloud-save.md) (requests 10660/10661/47/48/10555,
`cc::GameSaveManager`, vtable 0x1f65378).

## 1. Summary

- **The 12 h upload is one constant** (`mov w9,#0xa8c0` at 0x1ce849c).
  4 h (14,400 s = 0x3840) fits the same instruction. The timer fires on
  the **first CC sync of any kind** after the interval, not on a clock.
- **The game already saves `character.2.dat` when it pauses**, but never
  uploads there. An upload on close needs a hook after that save, plus a
  code cave (about 20 instructions).
- **The game does have an automatic start check** (a 47 sent when the
  career map opens), but only once per save lifetime on phones. A
  one-instruction patch makes it run after every start.
- **CC doesn't need to tell the automatic 47 from the Settings 47** (it
  can't: the request is the same). It decides the prompt through the row
  it sends: a high `EventComp` in the meta when the newest version came
  from the other phone, empty meta when it's the phone's own.
- **CC has no single choke point** for player data: four entry points
  plus about a dozen call sites that bypass them (§3).

## 2. Lib: cloud save upload and start check

### 2.1 The automatic upload (traced)

- **Check:** `GameSaveManager::Upload` (vtable +0x38, 0x1ce842c),
  0x1ce8498–0x1ce84b4: `ldr w8,[x19,#0x180]` (last upload),
  `mov w9,#0xa8c0` at **0x1ce849c** (bytes `09189552`), `fcmp now,
  last+43200`. Goes ahead if the interval has passed, or with `force` or
  `corrupt`.
- **Last-upload time:** `[GSM+0x180] = now` at 0x1ce87ac, when the 10660
  is **queued**, before any reply. A failed upload restarts the clock too.
  Saved by GSM vfunc 0x18 (0x1ce8350) as Cloudcell storage blob **"37"**
  (u32 0x15bd3, u32 1, u32 time). Not in `character.2.dat` and not in our
  files. At init (vfunc 0x10, 0x1ce7bf8) it is set to "now", then read
  from blob 37: a fresh install waits a full interval before its first
  automatic upload.
- **Trigger:** GSM is a `cc::IEventListener` (OnEvent: vtable 0x70,
  0x1ce7d00; thunk 0x1ce7db8). On **event 1** it calls
  `Upload(0, 0, 0, 1, empty)` if the auto flag `[+0x164]` is set (set to 1
  by the constructor, 0x1ce79c0; nothing else found changing it).
  Subscribed at 0x1ce7cd0 (`Events::Subscribe` 0x1c69fe8). Event 1 is
  fired by `cc::sync::ManagerV34` at 0x1d03224 in SendSync (vtable +0x20,
  0x1d0307c), just before "CC: Sending Sync with SubSyncs:". SendSync runs
  from `Cloudcell::Update` (vfunc 0x120, 0x1cbf3d0) in the game loop and
  on Cloudcell resume.
- **Other callers of Upload:** store purchase (MTXManager, 0xb87118,
  force 0, feature 0x2c), the Settings button `(1, 1, 0, 1)` at 0xe98708,
  the corrupt-save report `(1, 1, 1, 1)` at 0x13a4c38.
- **Never set the interval to 0:** the upload's own syncs fire event 1
  again, so it would upload in a loop.

### 2.2 Pause and close (traced unless marked)

- `MainActivity.onPause` (Java) queues a `PauseRunnable` on the GL thread;
  `onStop` waits for it. The runnable calls `onPauseJNI` (0x12b338c), then
  0x12ad14c ("SUSPEND SYSTEM"). If the game is running
  (`[[app+0x58]+0xa]`), that calls 0x1405348, which runs
  `SaveManager::RequestSave` (0x13a14b8) and `SaveManager::Update`
  (0x13a1e20 → 0x13a1608): **`character.2.dat` is written synchronously
  on pause.**
- Nothing uploads on pause today. `onStopJNI` (0x12b3454) only posts
  event 3; `onDestroyJNI` (0x12b397c) only calls the app's vfunc 0x8.
- `CC_Component.onPause` → `Cloudcell::Suspend` (0x1cbf258, "CC: App
  suspended"). It runs before the GL thread pauses and does not stop the
  sync manager.
- **Network in the background:** HTTP runs on a Java `HttpThread`. Replies
  come through `completeCallback` (0x1ce4a3c) → OnJNICompletion
  (0x1ce3f68). The sync reply handler (0x1d03c7c) reads subsyncs
  (0x1d05bb0) **on the HTTP thread**, so a 10660 reply leads to the PUT
  even while the GL thread is paused. (The binding at 0x1d036f0 is the
  least firmly traced link.)
- **Guessed:** queued subsyncs are only sent by `Cloudcell::Update` on the
  GL thread, so a pause hook must send the sync itself. The 10661 after
  the PUT stays queued until resume, or is lost if Android kills the app.
  CC already treats the PUT as the stored version, so a lost 10661 costs
  nothing.
- Risk: Android may freeze or kill the process before the PUT ends. Tom's
  A32 PUT took about 1.6 s (cloud-save.md §7).

### 2.3 The start check (traced unless marked)

- `CloudSaveListAsynchronous::Check(cb, force)` (0xccda7c; object from
  0xccd220). Callers: the career map, EventMapScreen (0xdb8384, force 0,
  only if `m_bHasAcceptedCloudcellAgreement`, char +0xfb4; on every map
  entry is guessed); after the Cloudcell agreement popup (0xdb9890,
  force 0); the Rookie profile-restore screen (0x1384f44, force 1).
- It sends **47** only if `m_bPromptToDownloadCloudSave` (singleton +1)
  is set, or with force. With member id 1 (unset) and no force it takes a
  local path (0xccd97c).
- **The flag:** saved in `character.2.dat` (0xccef08), default 1. **Any
  ok 47 reply clears it, even an empty one** (0xccd404). Only on Android
  TV is it set back to 1 on every save load (0xccef8c–0xccefa0, the global
  set by JNI `SetRunningOnAndroidTv`). So phones send the automatic 47 once
  per save. Phones that already got CC's empty list (v5.64 and later)
  have it off now (guessed).
- **Reply handler** 0xccd360: needs feature bit 7; field **A must be 0**
  (A = 1 takes the fresh-install path). With `G=` meta it compares
  `EventComp` (list +0xf8) with the local count (0x9bdb38): cloud greater
  = "better". If the save id (+0x5c) differs from
  `m_LastPromptedSaveId`, it stores the id (0xccd72c) and shows the prompt
  0x13852e4 (`GAMETEXT_PROMPT_DOWNLOAD_CLOUD_SAVE`). A list that isn't
  better prompts only if the third argument is set (meaning not traced).
- **Settings** sends its 47 through 0xccefe0 (from ProfileLoadSaveScreen,
  0xe988f8). Both senders use `CloudSaveList::CloudcellCallback` and the
  same request (`u32 1`; 0x1ce9da0 takes no parameters). **CC can't tell
  them apart** except by timing, which isn't reliable.

## 3. CC and MP (R3)

Line numbers: `tools/rr3_cc_server.py` unless named.

### 3.1 Identity vs data

- `player_key()` (2233) is identity: build gate, attestation, metrics,
  `/prr/attest`. `Times.member_id()` (2602) is the only call that assigns
  a member id. About 60 other places use `times.members` /
  `times.by_member` directly.
- The game reply carries the member id (`blob.reply(..., member_id=...)`,
  end of `answer_for`). The phone echoes it in OMP StartMatch rows, MP
  message 29, 10516, 10476 and the login code HMAC: **it must stay the
  phone's own member.**
- **By player key:** `Times.data`, usernames, shadowed, `Mail.data`,
  Friends (`pairs`, `requests`, `secrets`, `sessions`, `details`,
  `candidates`, …), `Ghosts.slots[].player`, the handler's `pending` /
  `replaced` / `last_build` / `news_last`, BuildGate cache, attestation
  records.
- **By member id:** members file, claims and taken, ghost files and index
  (`<member>_<event>`), TimeClears, CloudSaves (`saves/<member>/`, pins,
  site, slots), LoginCodes, OmpLeagues, OmpRatings, OmpStore, OmpInvites,
  selector rooms, RaceHistory, PrizeList.sent, LiveSeen, Metrics,
  `MEMBER_BUILDS`, lb-banned, testers, admins, blocklist.

### 3.2 Where the group mapping goes

No single choke point. Four entry points:
1. **Game sync:** `answer_for` (9142–9151): compute the identity pair
   (key, member) and a data pair from new `Times.data_key()` /
   `data_member()` (both return their input when unlinked). Data calls
   get the data pair; identity calls (`allow_new`, secrets, resets,
   `LIVE_SEEN`, builds, assets, update rules, the login popup, the reply
   header) keep the real pair.
2. **Website:** `web_answer` (11011): `me` / `my_member` stay identity
   (sessions, logout, admin); the rest reads the data pair.
3. **OMP:** `omp_member()` (6140). Keep settled records raw (the member
   that raced) and map when indexing and rating, so an unlink stays clean.
4. **Bans:** `Times.member_banned()` (2516) and a resolver hook in
   `Blocklist.member()` (`rr3_build_policy.py` 191).

Call sites that bypass these and need their own change: 10516 asked ids
(5510–5511); `ghost_reply` want 0 and the viewer key (3830–3834); the
leaderboard's "me" row (3204) and `hide_kind` owner test (2553);
`PrizeList.reply`; `my_times`, `my_matches` (10808), `me/league`,
`me/cloudsave`; the `/save` and `/ghost` PUT/GET slot members (11835,
11865, 11880); the sync blocklist (11894–11897); `token_verdict` (11485);
MP's `Names` (791/827), `Leagues.league` (849), `Invites.members` (919).

**Data record:** keep each group's record under the primary member's own
key and id (lowest id). No file format changes; every reverse lookup
(rows' i18, ghost file names, OMP pids, `display_name`) keeps working.

### 3.3 Website

`/prr/login` (10945–10970) checks the code against the real key's secret
and stays identity. Sessions (5078–5120) store the real key. `/api/me`
returns the real member; the name and `name_taken` should come from the
data key. `me/times`, `me/matches`, `me/league`, `me/cloudsave`,
friends and invites read the data pair.

### 3.4 Bans and admission

| Check | Takes | Group? |
|---|---|---|
| Blocklist `member N` (`Blocklist.member`; CC and MP 1360) | member | Yes, one hook; MP loads the links file |
| Blocklist IP rules, admit file | IP | No |
| `--lb-banned` member lines (`Times.member_banned`) | member | Yes |
| lb-banned approve/reject lines (3096, 3114) | member + event + time | Via the data member |
| `--lb-testers`, `--lb-admins` | member | Admins per phone |
| Build gate | build + key | No, per phone |
| Attestation (`attested(key)`, token) | key | No, per phone |
| MP member checks (1359, 1408) | the phone's member | Leagues via the group |

### 3.5 Cloud saves

- CC knows the uploader: `new_slot(member)` (4183) and `put` → `store`
  (4217/4247) write `saves/<member>/<UTC>-<md5>.bin`.
- `list_reply(member)` (4281) offers nothing unless `may_restore` (4164)
  (`--cloud-save-restore`, site opt-in, or `--cloud-save-restore-all` for
  non-iOS builds); then the newest checked file in the member's own
  folder. The restore key is `{member, file}`; `get` (4351) and `pin`
  (4468) use the member's folder. `trim` (4173) keeps 3 rolling plus the
  pin and the site `base`.
- **Group rule** in `list_reply`: candidates from every group member's
  folder; offer the group's newest; meta with a high `EventComp` only if
  its uploader is another member and it is newer than the asking member's
  newest own file. The restore key records the **source** member, so
  `get` and `pin` open and pin the uploader's file (otherwise rotation
  could delete an offered file). `may_restore` is true if any group
  member is opted in.
- After a restore the phone uploads the same save as its own newer
  version, so it isn't offered again.

### 3.6 What breaks or counts twice with two ids on one record

- **WTT prizes** paid twice (`PrizeList.sent` per member): use the data
  member.
- **OMP ratings:** two linked phones in one room are rated against
  themselves (`rating_changes` 6531, `snapshot` 6641). MP should refuse
  it.
- **OMP counts** (`races_finished` league unlocks, `count_top`, `/live`)
  count members unless mapped.
- **Invites:** an invite to the primary leaves out a secondary phone in
  MP's `Invites.members` check.
- **Username flapping:** two phones sending different names free and
  re-claim the name on every sync (`claim()` 2733), with " (N)" suffixes.
  CC has no rename cooldown. The group needs one name rule.
- **Limits double:** time clears (`CLEARS_PER_DAY`), friend requests
  (`REQUESTS_PER_DAY`, `FRIENDS_MAX`), preset picks, save and ghost slots.
- **Status counters** (`LiveSeen`, `Metrics`, `status.registered`,
  `new_members`) count phones, not players.
- **Shadowing** is set on the real key but rows use the data key.
- **t8 trust** (`CarStats.learn`, `member_trusted`) is per member.

### 3.7 Reusing the member move's merge

`merge()` (`rr3_member_move.py` 163) is one function. A link must not:
remove OLD from members and give NEW the id TO; pop OLD's secret; drop
both keys' ghost and save slots; move FROM's saves to
`TO/moved-from-FROM/` (never offered); drop FROM's pin and league; drop
open OMP matches and invites; relabel FROM's race history; end both keys'
sessions (`MemberMove.run`, 11409–11412). The per-store rules (faster
time and ghost, mail per event, friends, claims, site, league) can be
reused if `merge` is split into per-store helpers with a non-retiring
mode. The backup, log row and `MemberMove.state` / `put_back` plumbing
(11263–11366) can be reused as they are.

## 4. Patch sites (for a patch session)

| Address | Today | Change | For |
|---|---|---|---|
| 0x1ce849c | `09189552` `mov w9,#0xa8c0` (43,200 s) | `mov w9,#0x3840` (14,400 s) | D3, 4 h timer |
| 0xccef94 | `e2771794` `bl 0x12acf1c` (Android TV check) | `mov w0,#1` | D4, 47 after every start |
| 0x12ad1e0 | `682e40f9` `ldr x8,[x19,#0x58]` (after the pause save) | branch to a cave: `gsm = cloudcell->vfunc 0x50()`, `gsm->Upload(1, 1, 0, 1, &empty)`, `[cloudcell+0x210]->vfunc 0x20()` (SendSync), the replaced `ldr`, `b 0x12ad1e4` | D3, upload on pause |
| 0x1ce79c0 | `29008052` `mov w9,#1` (auto flag) | not used: #979 keeps the timer | (turning the timer off) |

- The empty `std::function` for Upload is 0x20 bytes with the pointer at
  +0x20 = 0. The second Upload flag's meaning is not traced; the sketch
  copies the Settings button's values.
- `tools/rr3_patch_sites.py find` showed 0xccef94, 0x1ce849c, 0x1ce79c0
  and 0x12ad1e0 free on 2026-11-19. No cave chosen yet
  (`rr3_patch_sites.py caves`).
- **CC side of D4:** answer every 47 the same way: A = 0, one row, the
  group's newest version, a stable md5-based id. Meta
  `G=,Ver=…,EventComp=<high>` when the newest came from another member
  (the game prompts once per id, `m_LastPromptedSaveId`); empty meta when
  it is the phone's own (no prompt, the Settings row still works).

## 5. Untested

- Everything above is static.
- That the career map sends the 47 on every entry, or only once per start.
- That a restore from another phone's upload loads without device checks
  (10555, `RunPostCloudRestoreChecksAndReload`).
- That the pause-hook upload finishes before Android freezes or kills the
  app.
- That a high `EventComp` in the meta changes only the prompt, and doesn't
  show a wrong progress % on the Settings row (the row reads the meta).
- The meaning of the second Upload flag and of the 47 reply handler's
  third argument.
