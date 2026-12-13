# Social login: how the game decides "logged in" (research, 2026-10-28)

> **Superseded (2026-11-04):** §7–§8 correct parts of §2–§3 for the lib patches; `rr3_prr_social.py` (option B of §4) is built and tested in game on b48 (2026-11-03: logged in, friends not shown yet, #278; `docs/prr-social.md`).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #163 (Decided 2: no social media logins; everything must treat the
player as logged in, with the PRR site as the only account). Develified lib
(md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`), static analysis with
`llvm-objdump` and the RTTI names in the lib. Builds on
`analysis/online-multiplayer.md` Q8. Nothing tested in game.

## 1. Two identical checks, 71 callers

0xcd8578 ("logged in to any social account?", Q8) has a **byte-for-byte
twin at 0xcd8498**. Both ask Facebook (social vfunc 0x10), Google Play
Games (0x38, only if `[[GOT 0x1f6d5d8]+0x10500]+0xe4` == 1) and Apple Sign
In (0x58, only if `app->vfunc 0x158()->vfunc 0x58()->vfunc 0x18()`), each
through the manager's vfunc 0x30, and return true if any says yes.
**0xcd8578 has 36 callers, 0xcd8498 35: 71 in all.**

The 36 callers of 0xcd8578, by function and nearby strings:

| Feature | Call sites |
|---|---|
| Login popup (`GAMETEXT_LOGIN` / `GAMETEXT_LATER`) | 0xa32194; 0xa326b8 |
| OMP | 0xa9bc88, 0xa9c818 (display), 0xf2faf4, 0xf37444, 0x149ae28, 0x14ca1b8 (the three `nosocial` sites) |
| LTS / TTC (`LtsSyncScreen`, `GAMETEXT_LOG_IN_REQUIRED_TTC`, `LtsTermsPopup.xml`) | 0xab6534, 0xc4149c, 0xc414ac, 0xc417b4, 0xc42e38, 0xdcabec |
| Achievements (`IGE Credits Earned in Achievements`) | 0xd3e680 |
| Leaderboard tabs (`BTN_FRIENDS_ON`, `BTN_GLOBAL_ON`, `BTN_GROUP_ON`) | 0xda2aac, 0xda307c |
| Garage (`YourGarageScreen`) | 0xe6c75c |
| Race Teams (`GAMETEXT_RACE_TEAMS_REQUIREMENTS_LOGGED_IN`, ...) | 0xeade70, 0xfa9444, 0xfa9728, 0xfa99d8, 0xfac034, 0xfac3c8, 0xfaf6bc, 0xfb0cf8, 0xfb1a40, 0xfb6acc, 0xfbcc9c, 0xfbefdc, 0xfc5138, 0xfc5238, 0xfc5344, 0xfc5480 |
| Cloud save toaster (`CloudSaveToaster.xml`, `GAMETEXT_PROMPT_LOGIN`) | 0x13a12ac |
| Not identified (no strings) | 0x150fd38 |

The 35 callers of 0xcd8498 were not listed.

## 2. What "logged in" means for Facebook

`cc::social::facebook::FacebookManager` (RTTI name 0x5ffbf6, typeinfo
0x1f619e8) has two vtables: 0x1f61548 (offset 0) and **0x1f616f0 (the
`ISocialManager` base at +0x88)**. The check's vfunc 0x30 goes through the
second one, to **0x1c7a4f8**:

1. If the string at **manager +0x90** (the saved user id, §3) is
   non-empty: ask the worker (`[manager+0x8]`, vfunc 0xb0). For
   `AndroidFacebookWorker` (vtable 0x1f608c0) that is **0x1c654f0, the
   Java call `GetSessionValid`**.
2. If the session is not valid: 0x1c7a420 calls **0x1c7e634(manager, "",
   "", "", "")**, which clears the user's four strings (a logout).
3. Return: string at +0x90 non-empty.

So **"logged in" = a non-empty user id that Facebook's Java SDK confirms**.
On our re-signed APK there is no Facebook session (Q8), so any user id is
cleared at the first check.

## 3. The manager's saved state

`SocialManager<FacebookWorker>` save, 0x1c7f234 (logs "CC: SocialManager
Save"; vtable 0x1f61548 +0xb0), writes: a u32 `[+0x10c]`, four strings
`+0x90`, `+0xa8`, `+0xc0`, `+0xd8` (the user: id first, then name and two
more, order of the last three not traced), a count `[+0x100]` and the
**friends list** at `[+0xf0]` (each entry two strings, entry +0x20 and
+0x38; class `cc::social::Friend_Struct`), then `[+0x108]`. The load
(0x1c7cf34..0x1c7df7c) logs "SocialManager: Loaded cached user with id: %s
and name: %s". Six copies of this code exist, one per network
(0x1c7de00, 0x1c9eeac, 0x1ca5f50, 0x1d0c0f4, 0x1d1020c, 0x1d14ecc). Which
file holds the blob: not traced.

**Added (2026-11-06, #403 follow-up):** the four strings are ID (+0x90),
Name (+0xa8), Token (+0xc0) and a fourth (+0xd8) (§7). The map at `+0xf0`
is ID → Name, not a friends list: the setter adds the user, and the
cached-user log prints it. See §10.1.

## 4. Two ways to make everything treat the player as logged in

**A. Gate by gate** (as `rr3_omp.py` part `nosocial` does for OMP): change
each caller's branch after the check. 71 sites; for each, what the feature
then does (and whether it calls Facebook's Java side) has to be traced. No
player identity reaches the social layer.

**B. Our account in the Facebook slot.** One branch at 0x1c7a534 (`tbnz
w0, #0, 0x1c7a540` after `GetSessionValid`) becomes `b 0x1c7a540`, so a
user id is never cleared, and at start the patch sets the Facebook user to
our member id and username with 0x1c7e634 (or through the cached save).
Then:

- **All 71 checks say yes**, with one patch site plus the setter call.
- The game has **a real name for the player**: Facebook's user name is
  ours (#156 "Guest", not checked where the game reads the name).
- The manager's **friends list** (§3) can hold our friends. That is the
  list the 10419 request sends (`analysis/friends.md` §2, four id lists),
  and filling it is what "friends list from social network k has arrived"
  means (`RacerManager +0x4101..+0x4103`, whose setters are not referenced
  in native code; probably reached from this path, not traced). So the
  game's own friends machinery could run as it did with Facebook.
- **Risk:** features that, once logged in, call Facebook's Java side
  (avatars, feed posts, invites, `LoadFriendVector`) get nothing back or an
  error. Which features do that, and how they fail, is not traced; a test
  build would show it.

#163 Decided 6 says Facebook login is not patched out just to get past it.
B does not skip the check: it puts our own account where Facebook's was.
Which way to go is Tom's call.

**Tom chose B (2026-10-28).**

## 5. Approach B: what runs once Facebook counts as logged in

**The worker's Java calls.** `AndroidFacebookWorker` (vtable 0x1f608c0)
reaches Java (`com.firemonkeys.cloudcellapi.FacebookWorker`) through these
vfuncs:

| vfunc | Function | Java method |
|---|---|---|
| 0x30 | 0x1c6558c | Login |
| 0x38 | 0x1c65ba8 | Logout |
| 0x40 | 0x1c65c68 | PermissionCheck |
| 0x48 | 0x1c65e6c | PermissionGrant |
| **0x58** | **0x1c66098** | **LoadFriendVector** |
| 0x60 | 0x1c66714 | FeedPost |
| 0x68 | 0x1c669a4 | PhotoPost |
| 0x70 | 0x1c66be4 | FriendInvite |
| 0x90 | 0x1c66db4 | DecodeAvatar |
| 0xb0 | 0x1c654f0 | GetSessionValid |
| 0xc0 | 0x1c670e8 | IsNativeAppInstalled |
| 0xe8 | 0x1c66550 | LoadAvatarUrl |

FeedPost, PhotoPost and FriendInvite are share/invite buttons (player
actions). LoadFriendVector, the avatar calls and PermissionCheck can run
on their own once logged in. With no Facebook session the Java side
should answer with a failure; how each caller handles that is not traced.
B's patch can take the Java calls it needs out of the loop (below).

**How Facebook friends reached the game:**

1. `SocialMedia` (around 0x1d06964) walks its managers (`[+0x8]`); for
   each one logged in (vfunc 0x30) it asks for the friends list with a
   callback bound to **`SocialMedia::OnFriends` (0x1d06b78, through GOT
   0x1f7e548) and the network's index**.
2. The Facebook worker calls Java `LoadFriendVector`; Java answers through
   `Java_com_firemonkeys_cloudcellapi_FacebookWorker_LoadFriendVectorCallback`
   (0x1c66154: `success`, `String[] ids`, `String[] names`, context), which
   builds a `std::vector<Friend_Struct>` and calls the callback (or passes
   null on failure).
3. `OnFriends` merges the list into `SocialMedia+0x50` (entries of 40
   bytes: u32 network type, string id) and **sends Cloudcell sync
   10556/4776** (0x1d07094..0x1d070a0): u32 count, per friend u32 type +
   u32 length + id, then per logged-in network u32 type + the player's own
   social id. This is where EA's server matched social ids to member ids.

   **Corrected (2026-11-06, #403).** The own-id part is not "per
   logged-in network". Read in `OnFriends`:
   - The send (0x1d06e54..0x1d070a0) runs only once the pending-network
     list `SocialMedia+0x20/+0x28` is empty. Each answer removes its
     network (0x1d06d88..0x1d06e04), the null list included.
   - The friend loop (0x1d06ebc..0x1d06f64) writes, per entry of
     `SocialMedia+0x50`, u32 type, u32 length, id. It also puts the
     entry's type into a hash set (stack `+0x20`, insert 0xf9b974 at
     0x1d06f44).
   - The own-id part (0x1d06f68..0x1d0702c) is u32 = the set's size, then
     per type **in the set**: u32 type, then the manager for that type
     (`SocialMedia` vfunc `+0x60`) → its vfunc **`+0x68`** → u32 length +
     string.
   - So only networks that **appear in the friends list** get an own id.
     The caller (0x1d06910) empties `+0x50` before each refresh
     (0x1d06974). With `prr_social`'s null Facebook list the request body
     is `00000000 00000000` (0 friends, 0 networks): **our user is not
     sent**. The iOS emulator run of the game's own code gave the same
     blob (#399, `ios/docs/details/ios-patch-details.md` §26).
   - vfunc `+0x68` is the string at manager +0x90, the user's **id**
     (`"prr"` with `prr_social` v1/v2, `"prr:<member>"` since v3); see the
     corrections in §7.
4. **Reply** (handler 0x1d07114, through GOT 0x1f7e558): u32 1 (anything
   else ends the read), then until the end of the reply: u32 (probably the
   friend's member id), u32 n, n × (u32 network type, u32 length + string
   social id). Stored in a map at `SocialMedia+0x70`. Field meanings
   inferred from the request, not traced to a reader.

**What this gives B.** The patch can make the Facebook worker's
`LoadFriendVector` (vfunc 0x58) call the callback directly with a list
(even empty or only the player), with no Java call. `OnFriends` then sends
10556 to **our server, which answers with the player's PRR friends** (their
member ids, with any social id it likes, e.g. `"prr:<member id>"`). The
game then knows its friends' member ids the way it did with Facebook.
Who reads this map is not traced (it may serve avatars and names by
member id; inferred). It is **not** what fills `RacerManager`: that is
§5.1.

**Corrected (2026-11-06, #403).** Still true for our server, for a
different reason. With the null list, 10556's body names nobody (point 3
above), so the server cannot learn who asks from it. It doesn't need to:
`rr3_cc_server.py` answers 10556 from the request's player key
(`social_friends_reply(key, …)`, `friends.friends_of(key)`) and ignores
the body. A one-entry list would add an own id, but that id would be
`"prr"` with `prr_social` v1/v2 (the id slot, see §7), `"prr:<member>"`
since v3.

### 5.1 How the friends list reaches `RacerManager` (2026-10-28)

The friends refresh's first call (0x14c0544, also 0x1359560) is
**0x134f300**. After three early checks (0x134f34c, 0x134f364, 0x134f37c;
not traced) it clears the three "friends arrived" flags (`x25` =
`RacerManager+0x4101`: `strh wzr, [x25]` and `strb wzr, [x25, #2]` at
0x134f578..0x134f57c), then for each network:

| Network (social vfunc → type) | Flag | Friend ids copied to | Handler (through GOT) |
|---|---|---|---|
| Game Center (0x20 → 3) | `+0x4102` | `RacerManager+0x8` | 0x134f790 (GOT 0x1f792b8) |
| Facebook (0x10 → 0) | `+0x4101` | `RacerManager+0x20` | 0x134f9e4 (GOT 0x1f792c0) |
| Google Play (0x38 → 12) | `+0x4103` | `RacerManager+0x38` | 0x134fc38 (GOT 0x1f792c8) |

- **Not logged in:** the flag is set to 1 at once (e.g. 0x134f610 `strb
  w8, [x25, #1]`): nothing to wait for.
- **Logged in:** the manager's vfunc 0x88 (load friends) is called with a
  `std::function` bound to the handler and `RacerManager`. The handler
  (e.g. 0x134f790) copies the friends' ids (entries of 0x30 bytes in, 0x48
  out, through 0x1c67638) into the list, sets the flag, calls 0x134fe8c,
  and if the byte `RacerManager+0x4100` is set, goes on to the forced
  10419 path 0x135a684 (`analysis/friends.md` §2.1).

These lists are the id lists 10419 sends (0x1352868). The three "setters"
in `analysis/friends.md` §2.1 (0x13507d8, 0x1350770, 0x1350840) are dead
copies of these handlers (no reference at all; the live ones are reached
through the GOT).

**For option B:** with our account in the Facebook slot, the refresh asks
the Facebook manager for friends; its `LoadFriendVector` answers from
native code (§5), 0x134f9e4 stores the list and sets `+0x4101`, and the
other two networks set theirs at once. So B keeps the forced 10419 path
working; the ids in the list can be anything (our server ignores them and
answers 10419 with the player's PRR friends).

### 5.2 When the refresh runs, and the friends tab 10486 (2026-10-28)

**The refresh 0x134f300:**

- Its three early checks (0x134f34c, 0x134f364, 0x134f37c) only test that
  the Game Center, Facebook and Google Play managers exist; if not, it
  logs "You can't load friends before CC has started up its managers!"
  (0x44343d). In practice they always pass.
- It runs **at most about once a day:** `time()` minus the time saved at
  `RacerManager+0x4108` is compared with 0x15181 (86401 s). Less than a
  day and all three flags set: it returns. A day or more: it clears the
  three id lists and the list at `+0x58`, then refreshes. It saves the new
  time at `+0x4108` (0x134f584).
- So after one refresh in a game run all three flags stay set (networks
  that aren't logged in set theirs at once, §5.1). The forced 10419 path
  then depends on the byte **`RacerManager+0x4100`**, which the handlers
  test before 0x135a684. It is cleared by 0x134e3a4 (called by the
  friends refresh right after 0x134f300, 0x14c0558) and by 0x13595c4;
  **what sets it was not found** (no `strb` to it at `+0x4100` with any
  base seen; maybe a wider store or another base).

**The friends leaderboard tab, 10486/5040** (`LeaderBoardFriendsSync`,
vtable 0x1e5ac20; constructor 0xce23e4, request writer 0xce2224, reply
reader 0xce2510):

- **Only caller:** the leaderboard screen 0xda2e24, at 0xda30f0, right
  after its social check 0xcd8578 at 0xda307c (`BTN_FRIENDS_ON` /
  `BTN_GLOBAL_ON` / `BTN_GROUP_ON` strings). Not logged in: no request.
- **Request:** u32 (`+0x50`, from the caller's struct; probably the event),
  u32 n + n × u32 (`+0x58`, from the same struct; not traced: event ids or
  member ids), then a raw block (`+0x70`, length `+0x78`) built by
  **0x1352868, the same writer as 10419's four friend-id lists**
  (`RacerManager +0x8 / +0x20 / +0x38`). If a cached answer matches the
  same `+0x50` and list, the game uses it and sends nothing (0xce2310..).
- **Reply:** read like the 10516 reply (0xce4808, `analysis/leaderboard-ghosts.md`
  §7.3): the same reading calls in the same order for the first fields
  (strings, member id, skipped block); near the end it reads three u32, a
  f32 (rounded up by 0.01 when above 0, 0xca4370), then a string and more.
  It is close to, but not the same as, the 10477 row our server writes
  (`rr3_cc_blob.leaderboard_rows`: car, f32 time, string, rank, lap ms).
  **The exact field order must be traced before the server answers 10486**
  (with the server's coding).

**Reply layout, traced 2026-11-02** (reader 0xce2510; read calls 0x1cbde10
= read n bytes, 0x1cbdecc = string bytes, 0x1cbdf7c = skip n). **No
header**: just u32 count N (N < 1 → the callback gets an empty list), then
per row, into the same 0xc8-byte row as 10477 (pushed with 0xce5514):

| # | Field | Row offset |
|---|---|---|
| 1 | str name | +0x00 |
| 2 | u32 member id | +0x18 |
| 3 | str s2 | +0x20 (via 0x1c67638) |
| 4 | str s3 | +0x38 |
| 5 | u32 n + n bytes (skipped) | – |
| 6 | str s4 | +0x50 |
| 7 | u32 rank (from 0) | +0x84 |
| 8 | u32 lap ms | +0x88 |
| 9 | u32 car | +0x8c |
| 10 | f32 PR (0xca4370 rounds it) | +0x90 |
| 11 | str s6 | +0x98 |
| 12 | u32 i80 | +0x80 |
| 13 | str tag (s5) | +0x68 |

So it is 10516's row (fields 1–9) plus PR, s6, i80 and the tag, in that
order. After each row: if the global at GOT 0x1f6dac8 answers true to
vfunc +0x78, every row except the player's (index at result+0, which this
reader leaves at -1) is renamed `GAMETEXT_ANONYMOUS_RACER` (0x48c77c,
via 0x10aa8c8 / 0x15da06c). What that check is (a privacy or age setting?)
is **not traced**; the 10477 tab shows names, so it's assumed false.
After the rows, if `+0x88` ≥ 0 the result is cached (0xcdfe64).

**Request** (writer 0xce2224): u32 (`+0x50`), u32 n + n u32 (`+0x58`),
the friend-id block (`+0x70`), then 0xcf1018 (as 10516). The caller
0xda30f0 passes the screen's struct, laid out like 10477's request
(u32 0, u32 1, u32 event id), so **the event is the u32 at offset 8**.

**Server:** `rr3_cc_server.py` v5.26 answered 10486 with the asking player
and their PRR friends who have a time on that event. **Tested on b48
(2026-11-02):** the tab shows the rows with names, PR, car and gaps, but
the player twice: **the game adds its own row** and numbers rows by
position (the duplicate got rank 0 from the server and showed as 2).
v5.27 sends only the friends.

**For option B:** logged in through the Facebook slot, the friends tab
sends 10486 with the friend ids from `RacerManager`; our server ignores
them and answers with the player's PRR friends' rows for that event.

### 5.3 Where the player's own name comes from (2026-10-28)

The OMP name (0x135e944, `analysis/online-multiplayer.md`) reads
`[[GOT 0x1f6d5d0]+0x28]` → social vfunc 0x80 (0x1d07e78: `this+0x80`, the
`cc::social::MemberManager`, vtable 0x1f634b0) → vfunc 0x30
(**0x1caf450**). That object's vfunc 0x20 (0x1caf884) returns `[+0x10]`,
the member data whose first u32 is the member id (§ member id in
`analysis/player-secret.md` §9).

0x1caf450 returns the string at **member data `+0x5a0`** when
`[+0x584]` is not negative and the string is not empty. Otherwise
(`[+0x584]` negative) it walks a list at `app+0x128` (probably the social
networks in order) for a logged-in network's name; "Guest" is the last
fallback (inferred, not traced to the string).

- **The Facebook manager is not the first source:** with option B the
  Facebook name is the fallback, so B still gives our username when
  `+0x5a0` is empty.
- **The name never comes from the server** (traced 2026-10-28). The reply
  header carries no name (fields 1–7, `docs/details/cloudcell-sync-format.md`),
  and the only writer of `+0x5a0` found in the Cloudcell code is
  `cc::auth::SimpleManager`'s reply reader **0x1cfcda0** (vtable 0x1f668b8,
  slot +0x20; log "CC: Member changed [MemberId: %d]"). It reads the
  member id from the reply, then copies four strings **from the auth
  manager's own fields** (`+0x10`, `+0x28`, `+0x40`, `+0x58`, set by a
  login on the phone) into member data `+0x588`, `+0x5a0`, `+0x5b8`,
  `+0x5d0` and sets `+0x584` = 6; without them it clears the strings
  (0x1cfd13c) and sets `+0x584` = -1. The game uses `LegacyManager`
  (mode 0, `docs/details/cloudcell-sync-format.md`), whose reader 0x1cfb784
  writes no name. 0x1cfdd24 (`ResolveMemberConflict`) also writes `+0x584`.
- **Corrected (2026-11-06, §10.2):** the fallback is not the Facebook
  manager's name directly but member record +0x38, which 0x1cae4ec fills
  from the manager's **Name (+0xa8)**. `prr_social` v1/v2 put
  `"prr:<member>"` there, so the player's own name should read
  `prr:<member>`, not the username (emulated, not seen in game).
- **So "Guest" can't be fixed by the server alone.** The name has to come
  from the phone: option B's Facebook user name (the getter's fallback,
  set by our patch to the player's username), or a patch that writes
  `+0x5a0` / `+0x584` directly.

### 5.4 Friend texts, screens, blocking and reporting in the lib (#163 question 6, 2026-10-28)

- **No friend-request screens or texts.** There is no `FRIEND_REQUEST` /
  `ADD_FRIEND` game text. `REQUEST_FRIEND`, `ACCEPT_FRIEND`,
  `VISIT_FRIEND`, `BEAT_FRIEND` are names in the feats/goals table (next to
  `KNOCK_CONES`, `NO_BRAKING`; relocated pointers at 0x1e4fc30..0x1e4fc50).
- **EA's own friends service** (EA Nimble `Friends` / `OriginFriendsService`:
  `BridgeUserSearchCallback`, `BridgeFriendInvitationCallback`) existed on
  the Java side and needs EA's servers: not reusable.
- **10556 confirmed** by its logs: "CC: Updating Cloudcell friends..."
  (0x1d06958) and "CC: Pushing member friends back to cloudcell!"
  (0x1d0703c, right before the send).
- **Blocking is a Race Teams feature:** the Block / Unblock label
  (0xd6e8c4: `GAMETEXT_BLOCK_USER` / `GAMETEXT_UNBLOCK_USER`) asks the Race
  Teams manager (0xfa86d0, check 0xfc1e78 with a member id from `+0x268`);
  the confirm popup is 0xd6ea38 (`GAMETEXT_BLOCK_USER_CONFIRM`); also
  `GAMETEXT_RACE_TEAMS_BLOCK_USER_REQUESTS`. It blocks a member's Race Team
  requests, not friends. Probably the save's `m_nBlockedUsers` (not
  traced).
- **Reporting** is on the race result screens (`BTN_REPORT_PLAYER` with the
  `PITLANE_*` buttons, 0xf3a2ec, 0xf432e0, 0xdfbd20) with the confirm popup
  0xcecd70 (`GAMETEXT_REPORT_INAPPROPRIATE_CONTENT`, `..._CONFIRM_WARNING`,
  `..._TOO_MANY`), likely for liveries (`RemoteGarage|Get Reported
  Liveries`, `Reportee CC Member Id`, `Reportee Car Id`). Where a report
  goes (a sync) was not traced.
- **Game texts and features that friends light up:** `GAMETEXT_NO_FRIENDS`,
  `GAMETEXT_FRIENDS_LEADERBOARD`, `GAMETEXT_FRIENDS_NUM_OTHERS`,
  `GAMETEXT_FRIENDS_OWN_THIS_CAR_LOWER` ("N friends own this car"), the
  race-end "beaten friends" texts (`GAMETEXT_FACEBOOK_RACE_END_BEATEN_FRIENDS_*`
  with `[szFriendNameA]`..`[szFriendNameE]`), the friend profile compare
  screen (`ProfileFriendCompareScreen.xml`, `FrontEnd2::ProfileMenuFriendCompare`),
  friends' liveries (`/customisation/friends/%d_%03d.cc_cust`), and a
  **friend bonus on race prizes** ("Prize FriendBonus : %6d (%d friends)").
  None traced.

So for #163: friend requests stay on the website (Decided 3); nothing in
the lib to reuse for them. Blocking players (if wanted for friends) would
be ours, on the site.

### 5.5 Server → phone text besides mail (#163 question 3, 2026-10-28, first look)

- **`ServerMessageChecker`** sends **10715/3443** (`CheckForServerMessages`,
  request at 0x13c0cd8 with the build number 7469) and **10739/4188**
  (new-version callout, 0x13c17f0). Its popups use fixed game texts
  (`GAMETEXT_POPUP_HEADER_UPDATE_REQUIRED`, `GAMETEXT_NEW_UPDATE_TITLE`,
  `GAMETEXT_UPDATE_NOW` / `_LATER`, `NewUpdatePopup.xml`): an "update
  required / available" check, not free text (reply readers not traced).
- **`NewsRoomManager` (the news room / RRTV)** sends **10748/5646**
  (0x118c84c); the reply goes to its member **0x118c8c0** → **0x118c94c**
  (bound through GOT 0x1f76320). The reader does 21 u32 reads and 10
  string reads, and passes some strings through the game-text lookup
  **0x10aa8c8, which returns the string itself when it is not a text key**
  (the trick `rr3_username.py` v3 uses for its popup title). The manager
  keeps `m_seenNewsItemIds`, `m_seenPopupIds` (`IDX:[id]`) and
  `m_categorySeenTimes`, and handles RRTV categories (`RRTV_Enabled`,
  `GAMETEXT_RRTV_CATEGORY_*`) and deep links (`Deep-Link`). **So news items,
  and popups shown once per id, can likely carry our own text.** Not
  traced: the reply layout, which fields are shown, where (news button
  `FrontEnd2::FMNewsButton`, `RealRacingTv2Banner`, popups), and whether a
  server variable (`RRTV_Enabled`) gates it.
- **Race Teams** has team messages (`GAMETEXT_RACE_TEAMS_TOASTER_UNREAD_MESSAGES`,
  `RaceTeamToasterPopup.xml`): another possible channel, not looked at.

For #163: a "friend request from X" notice could go through the news room
(a popup per request id) instead of the mail sender name (#178). To trace
before designing it.

## 6. Not traced

- The 35 callers of 0xcd8498.
- Where the social save blob is stored, and the order of the user strings.
- Whether the fallback list at `app+0x128` reaches the Facebook name with option B, and where "Guest" is set (§5.3).
- How each feature handles a failed Facebook Java call (avatars, permission
  check).
- Who reads the 10556 map (`SocialMedia+0x70`).
- What sets `RacerManager+0x4100` (§5.2).
- The exact 10486 reply row and what the request's u32 list holds (§5.2).
- Whether `GetSessionValid` is called anywhere else.

## 7. Confirmed for the lib patches (#220, 2026-10-28, develified md5 0e8cc145…)

Read while coding #220. No bytes written; nothing tested.

- **Logout stop (option B, §4):** `0x1c7a420` is `FacebookManager::IsLoggedIn`.
  At `0x1c7a530` it calls `GetSessionValid` (vfunc +0xb0), then
  `0x1c7a534 tbnz w0, #0, 0x1c7a540`; false falls through to `0x1c7a538 bl
  0x1c7a420`-sibling that clears the user. **`b 0x1c7a540`** there stops the
  clear and the function returns "id at +0x90 non-empty". One 4-byte site.
- **User setter `0x1c7e634`:** five arguments
  `(manager, authenticator, id, name, token)`, each a `std::string`.
  Stores the four strings into the manager at **+0x90, +0xa8, +0xc0, +0xd8**
  with the libc++ assign `0x1c67638`, logs
  `"CC Changing Authenticator (%s) - ID: %s Name: %s Token: %s"`
  (0x3c9001) — so, in order: authenticator at +0x90, **id at +0xa8**, name at
  +0xc0, token at +0xd8. (Corrects §3's guess of "id first" at +0x90.) The
  `IsLoggedIn` check reads **+0x90**, the authenticator string, not the id;
  so the patch must set a non-empty **authenticator** (+0x90) for the 71
  checks, and the id (+0xa8) for 10556's own-id field. Two callers:
  `0x1c7a468` (inside IsLoggedIn, clears all four) and `0x1c7e5d8` (a
  login-result handler).

  **Corrected (2026-11-06, #403): the slots are id, name, token, fourth.**
  The log's first `%s` (x3 at 0x1c7e8fc) is not an argument: it is the
  network name from the manager's vfunc `+0x108` ("Facebook"). Then
  x4 = argument 1 ("ID"), x5 = argument 2 ("Name"), x6 = argument 3
  ("Token"); argument 4 is not logged. The stores 0x1c7e900..0x1c7e92c put
  arguments 1-4 at **+0x90 (id), +0xa8 (name), +0xc0 (token), +0xd8 (a
  fourth string)**. §3's "id first" was right. Two more logs agree:
  `FinishLoggingIn` 0x1c7e53c logs "Finalized logging in with username %s"
  with its argument 2, and "Loaded cached user with id: %s and name: %s"
  prints the (argument 1, argument 2) pair the setter keeps in its map at
  +0xf0. So IsLoggedIn tests the **id**, and `prr_social` v1/v2's
  `("prr", "prr:<member>", <name>, "")` set id `"prr"`, name
  `"prr:<member>"` and the username as token. `rr3_prr_social.py` v3 (and
  iOS `rr3_ios_prr_social.py` v1.1) pass `("prr:<member>", <name>, "", "")`.
  Below, read "authenticator" as id, "id" (+0xa8) as name, "name" (+0xc0)
  as token and "token" (+0xd8) as the fourth string.

  **Corrected (2026-11-06, #403): the id at +0xa8 is not 10556's own id.**
  `OnFriends` reads the own id through the manager's vfunc `+0x68`. In the
  `ISocialManager` vtable 0x1f616f0 (offset-to-top −0x88, so `this` =
  manager +0x88), slot `+0x68` = **0x1c7fe60** copies the string at
  `this+8` = **manager +0x90, the authenticator (`"prr"`)**. The id
  +0xa8 (`this+0x20`) is returned by slot `+0x50` (0x1c7fc38); `OnFriends`
  does not call it. Who does is not traced. The other string slots:
  `+0x58` 0x1c7fcf0 → +0xc0 (name), `+0x60` 0x1c7fda8 → +0xd8 (token);
  `+0x10` 0x1c7fbec returns 0 (Facebook). And the own id is sent only for
  networks with friends in the list (§5 point 3), so with `prr_social` v1
  nothing is sent at all. iOS is the same (manager `+0xb0` there;
  `ios/docs/details/ios-patch-details.md` §26).

  **Added (2026-11-06, #403 follow-up):** with the naming above, the slots
  are `+0x68` ID (+0x90), `+0x50` Name (+0xa8), `+0x58` Token (+0xc0),
  `+0x60` fourth (+0xd8). Who reads each string: §10.
- **Member id getter:** confirmed as `analysis/player-secret.md` §9 at
  `0x10a3b34` (Settings Cloudcell id): `adrp x8, GOT 0x1f6d5d0; ldr x8,[x8];
  ldr x0,[x8,#0x28]; (vfunc +0x80); (vfunc +0x20); ldr w0,[x0]`.
- **Browser opener `0x1cbcb14(url, title)`:** both `std::string`. The F1
  Internal handler `0xe548c0` builds the URL (34-byte heap `std::string` from
  `_Znwm(0x30)`) and a title, then calls it; pointing `0xe548c0`'s body at a
  cave changes only this entry (as Decided 1.4).
- **`LoadFriendVector` vfunc 0x58 = `0x1c66098`:** NEW open item. It calls the
  worker's `GetSessionValid` (vfunc +0xb0) at `0x1c660b4`; when false it
  branches to `0x1c66134`, which sets a byte `[worker_cb+0x12]=1` and clears
  `[+0x8]` — the *failure/empty* path, which does **not** build the friends
  vector or call `OnFriends`. On our APK the Java session is false even with
  the logout stopped, so **10556 is likely never sent** unless this is
  patched. Option B's stub must either force the success path or build an
  (empty) vector and call the callback directly, like the Java callback
  `Java_…_LoadFriendVectorCallback` (0x1c66154) does. The exact callback
  object and signature still need tracing before the asm is written.

## 8. Traced for the lib patches, session 2 (#220, 2026-10-28)

Static reading of the develified lib; written into `tools/rr3_prr_social.py`
v1 and `tools/rr3_prr_login.py` v1 (emulator checks only, nothing tested in
game). Recorded in #220's 2026-10-28 status comment.

- **`LoadFriendVector` is not a blocker (corrects §7).** Its failure path
  0x1c66134 marks the request done with no list (`[req+0x12] = 1`,
  `[worker+8] = 0`). The type-5 completion 0x1c7f6cc still calls the
  callback with a null vector. The RacerManager handler 0x134f9e4 takes
  null to 0x134fb90 (sets `+0x4101`); `SocialMedia::OnFriends` 0x1d06b78
  takes null or empty to 0x1d06d88, removes the network from the pending
  list and sends **10556** once the list is empty. No callback stub is
  needed: the patch makes LoadFriendVector take that path at once.
- **The same failure pattern** fits `PermissionCheck` 0x1c65c68 (its
  completion 0x1c7ae54 calls back with the request's bool `+0x50`, false)
  and `LoadAvatarUrl` 0x1c66550 (same `[worker+8]` request). DecodeAvatar
  0x1c66db4 writes through pointers and is left alone.
- **Logout stop at 0x1c7a524** (`ldur x0, [x0, #-0x80]` → `b 0x1c7a540`)
  instead of 0x1c7a534: it also skips the Java `GetSessionValid` call
  (0x1c654f0, `CallBooleanMethod` on `[worker+0xa0]`) the 71 checks would
  make each time.
- **The friends refresh timing.** `RacerManager+0x4108` (last refresh
  time) is used only by the refresh 0x134f300 and is not saved. The user
  setter 0x1c7e634, when the user changes, sends social event 12
  (dispatcher at manager `+0x128`) with the network type. RacerManager
  listens for event 12 (registered by the refresh, 0x134f574); its
  handler 0x134eed4, for Facebook (type 0), clears `+0x4101` and the
  Facebook list and runs the refresh, which with the flag clear skips the
  one-day wait (0x134f544). So setting the user at the first reply loads
  friends straight away.
- **Where to set the user: 0x1cfb838** (`str w21, [x22]`, the member id
  store in the reply reader 0x1cfb784). It runs on the first reply of
  every game start (`[x19+8]` is 0 then), not only when the id changes;
  the reader saved `x30`.
- **The manager** is `[[GOT 0x1f6d5d0]]+0x28` → vfunc +0x10 (the
  `ISocialManager` base at +0x88, vtable 0x1f616f0) minus 0x88, as the
  login check 0xcd8578 gets it. The same `+0x28` object's vfunc +0x80
  leads to the member id (`analysis/player-secret.md` §9).
- **The setter copies its arguments** (`const std::string&`, assign
  0x1c67638), so short strings on the stack work.
- **`0x1cbcb14(url, title)` copies its arguments**: its caller 0xe548c0
  frees both strings right after the call.
- **Not traced:** when the 10556 sender (0x1d06910, social vtable slot
  0xe0 at 0x1f66ed8) runs (no direct caller found; the b44 server log
  will show it), and the completion handler for LoadAvatarUrl's request
  type.

## 9. Why the game shows no friends with `prr_social` (#278, 2026-11-06)

Static reading of the develified lib (md5 `0e8cc145…`) and `classes2.dex`,
after Tom's b48 test (#278): the game counts as logged in, the server
sends the friends (10556), yet no friend shows in game, "0 friends own
this car", avatars are the default picture, and Logout works. Nothing
written to the lib; nothing tested.

**Short answer.** The friends the screens show are not the 10556 ids.
They are `FriendDetails` records (0x160 bytes, `RacerManager+0x58`) that
come **only** from the reply to **10472/6146** (or its cache
`rmFDetails.bin`). The phone sends 10472 only when it has social friend
ids (or is in a Race Team). With `prr_social` v1 the Facebook list is
empty (LoadFriendVector fails on purpose), so **10472 is never sent**, and
our server does not answer it anyway. One branch in the lib plus a 10472
answer on the server fill the friends screens and "N friends own this
car".

### 9.1 The friend records: `FriendDetails` at `RacerManager+0x58`

- `RacerManager` (game + 0x12d50) keeps a `std::vector<FriendDetails>`
  at `+0x58` (begin/end `+0x58`/`+0x60`, mutex `+0x70`, "loaded" byte
  `+0x50`, "10472 in flight" byte `+0x4120`). Type names in the lib:
  `FriendDetails`, `RacerManager::getFriendDetails(int)` (its lambda
  0x1362788 compares `FriendDetails+0x18` with a member id).
- **Getter 0x135623c** copies the vector for a caller. If it is empty and
  `+0x50` is 0, it first loads **`rmFDetails.bin`** (loader 0x1355840,
  file version 12, "Friend Details File Corrupt or Hacked"); the writer is
  0x13508a8.
- **Readers of the getter** (11): 0xd68144, 0xddd7f4, 0x14934c4 (the three
  "N friends own this car" labels, §9.3), 0xda2870 (leaderboard),
  0xdb5c30 and 0xdb79e8 (event map screen, near `ProfileMenuFriendCompare`),
  0xc94ab4 and 0xcba790 (car reward texts), 0xec8150 (Race Team "invite
  friends" rows), 0xed7ef0 (event page header avatars), 0x1502268 (online
  multiplayer invite list).
- The event map also gets the list pushed: `FrontEnd2::EventMapScreen::OnUpdate`
  lambdas `$_4`/`$_5` take a `vector<FriendDetails>`; 0x1354500 calls the
  listener at `RacerManager+0xc0` with a copy.
- The 10556 map (`SocialMedia+0x70`, §5) and the 10419 rows (per-event
  results, `analysis/friends.md`) are separate stores; neither fills
  `+0x58`.

### 9.2 Request and reply 10472/6146

**Who sends it: 0x1350ca4** (`RacerManager`, callback, force), called by
the event map screen (0xdb6ea8, 0xdb70e4, 0xdb7ce4) and 0xf2c880,
0x13506b4, 0x135f6a0, 0x135f720. In order:

1. Returns if `+0x4120` (a 10472 already in flight) is set.
2. Needs the three "friends arrived" flags `+0x4101`, `+0x4102`, `+0x4103`
   (§5.1); with `prr_social` they are all set (Facebook's on the null
   LoadFriendVector answer, the other two at once).
3. `stale` = more than 600 s since `[+0x4114]` (last send, not saved).
4. **The gate (0x1350dd8..0x1350e14):** if the three id lists
   (`+0x8`, `+0x20`, `+0x38`) are all **empty**, it asks **0xfaaa18**
   (`[Character+0x1550]` >= 1 and byte `[Character+0x155d]` == 0; both are
   written only by Race Teams reply readers 0xfb13cc, 0xfb3f60, 0xfb5900,
   so probably "is in a Race Team", inferred). If that is false it sets
   `+0x50` = 1 and tells the listeners there is nothing (0x1354500): **no
   request.** This is the path every `prr_social` phone takes.
5. Otherwise it sends when `stale`, forced, or `+0x50` is still 0 (first
   time); else it only tells the listeners.

**Request** (writer 0x1350ca4 → 0x13543ac, which adds the outer part):

| Field | Notes |
|---|---|
| u32 page | 0; a later page uses the reply's "more" value |
| u32 n + n bytes | the inner blob below |
| inner: 3 × (u32 k + k × (u32 len + id)) | Game Center ids (`+0x8`), Facebook ids (`+0x20`), then a u32 0, then Google Play ids (`+0x38`) |
| inner: **26** × u32 | **the player's own stats** (0x10ab9a8 / Character getters; among them `[Character+0xe4c]` = friend bonuses collected, §9.6). **Corrected 2026-11-06 (§9.9): 26, not 27**; word by word in §9.9 |
| inner: u32 len + blob | cars: u32 0, u32 k, k × u32 car id (0xca3d64 of each car in 0x1540158(garage, 3): car `+0x364` != 0 or byte `+0x361` set; **in practice the owned garage** (113 cars for Tom under CC v5.54), §9.9) |
| inner: u32 len + blob | u32 0, u32 k, k × u32 (a set of ids from the career; meaning not traced) |

**Reply** (callback **0x1354694**, GOT 0x1f792d8; `u32` little-endian as
every Cloudcell reply):

| Field | Notes |
|---|---|
| (empty reply) | loads `rmFDetails.bin` instead (0x13556cc) |
| u32 first | 0 = clear the list first (first page); other = append |
| u32 more | >= 1: the phone asks the next page with this value (0x1355758) |
| u32 N | records |
| N × record | below; built at sp+0xa0 = `FriendDetails` |

Record, field → `FriendDetails` offset:

| Field | Offset | Meaning |
|---|---|---|
| str | +0x00 | display name |
| u32 | +0x18 | member id (`getFriendDetails` key) |
| str | +0x20 | Game Center id |
| str | +0x38 | Facebook id |
| u32 n + n bytes | - | skipped |
| str | +0x50 | Google Play id |
| u32 | +0x6c | if >= 1 the name becomes `"[" + tag + "] " + name` (probably the Race Team id) |
| str | +0x70 | not traced |
| str | +0x88 | the tag in the name prefix (probably the Race Team tag) |
| str | +0xa0 | not traced |
| u32 | +0xb8 | not traced |
| u32 bool | - | 0 or 1 (asserts otherwise); 0 = no stats, record ends |
| if 1: u32 | +0x68 | seconds ago; stored as `time(NULL) - value` (last seen) |
| if 1: 27 × u32 | +0x130..+0x158, +0xd4..+0xdc, +0xbc..+0xd0, +0xe0..+0xe8, +0xf0, +0xec, +0xf4, +0x15c | the friend's stats; `+0x15c` <= 0 is replaced by the phone's own value (0x1547b1c), as the request's last stat |
| if 1: u32 len + blob | +0x100 | **owned cars**: u32 0, u32 k, k × u32 car id; ids the car database doesn't know are dropped (0x153ebb0) |
| if 1: u32 len + blob | +0x118 | u32 0, u32 k, k × u32 (as the request's second list) |

After the records: merged into `+0x58` (0x135668c), 0x1356088, saved to
`rmFDetails.bin` (0x13508a8), listeners told (0x1354500). `+0x50` is set
when the reply arrives.

**Wrong, corrected in §9.9:** the request has 26 stats, the reply 27; the
reply's 25th (`+0xec`) is the friend's number of friends, which the
request does not carry. Original text: the request's 27 stats and the reply's 27 stats have the same count and
the same last field (both fall back to 0x1547b1c), so the server can most
likely store each player's own 27 values and car list from their 10472
and hand them to their friends unchanged (inferred; the stat meanings are
the profile screen's, 0xdafd44: R$ earned, cars owned, garage value,
driver level, time played, completion, gold trophies, achievement points,
upgrades, `GAMETEXT_NO_FRIENDS` (probably the number of friends),
distance, friend bonuses collected, …; which label goes with which of
the 27 is not traced).

### 9.3 "N friends own this car"

Three labels, same code: 0xd68044 (car screen; string at 0xd68378),
0xddd6dc (0xddda28), 0x14933c0 (0x14936fc). Each calls the getter
0x135623c and counts the records whose owned-car list (`+0x100`) holds
the car's id (0xca3d64); `GAMETEXT_FRIENDS_OWN_THIS_CAR_LOWER_SINGULAR`
for 1, `..._LOWER` otherwise, **also for 0** (0xd68370 sets 0 when the
list is empty), which is the "0 friends own this car" Tom saw. No sync is
made for it: the count is only as fresh as the last 10472 reply or
`rmFDetails.bin`.

**So the server must send**, per friend in the 10472 reply, the bool = 1
and the cars blob with that friend's owned car ids (taken from the
friend's own 10472 request).

### 9.4 Avatars

- **Who asks:** RacerManager's avatar cache (0x135c0c0; map at `+0xd0`,
  default `avatars/default.png` texture at `+0x40f0`) keys on a social-id
  triple like `FriendDetails+0x20`: Facebook id non-empty → the Facebook
  manager (vfunc +0x10) avatar call (vfunc +0x80 = 0x1c7ffc0, request
  type 9); else Game Center (+0x20), else Google Play (+0x38); all empty →
  default picture, no call.
- **Facebook path:** worker `LoadAvatarUrl` (0x1c66550, vfunc 0xe8) calls
  Java `FacebookWorker.LoadAvatarUrl(long, String id, boolean)`, which
  asks the Graph API for `/<id>/picture?redirect=false&fields=url`
  (runnable `FacebookWorker$7`) and returns a **URL** through
  `LoadAvatarUrlCallback` (0x1c6663c) to the worker lambda `$_8`
  (0x1c685ec) → **0x1c7e0f0, which makes a plain HTTP `GET` of that URL**
  through Cloudcell's HTTP client (an empty URL fails at 0x1c7e34c). The
  downloaded bytes go to `LoadAvatarCallback` (0x1cb0064) → Java
  `DecodeAvatar` (vfunc 0x90, `BitmapFactory.decodeByteArray`, any format
  Android decodes: PNG, JPEG, WebP; any size; returns RGBA pixels, width,
  height) → `LoadAvatarComplete` (0x1c7fa7c) → RacerManager's callback
  0x135bec8 makes a texture (0x11cf8d0) from the pixels.
- **So yes:** if `prr_social`'s LoadAvatarUrl, instead of failing, handed
  0x1c7e0f0 a URL on our server built from the id (e.g.
  `https://…/prr/avatar/<member>.png`), the game would download and show
  it. The patch would need the manager pointer the `$_8` functor holds
  (`[functor+8]`; where the worker keeps that functor is not traced) and
  a few dozen bytes of cave. Not designed.
- With today's `prr_social` and a Facebook id in the record, avatars fail
  at once to the default picture (same as now). With all three ids empty
  there is no call at all.

### 9.5 Logout (Settings button)

The Facebook manager queues a logout; the worker's `Logout` (0x1c65ba8,
vfunc 0x38) calls Java `FacebookWorker.Logout`; `LogoutCallback`
(0x1c65c38) calls the worker lambda `$_1` (0x1c67b54), which marks the
request done; the manager then clears the user. The Settings screen's
social handlers: 0x15155cc (logged out: shows
`GAMETEXT_FB_LOGOUT_POPUP_TITLE` / `_MSG`, an info popup whose OK does
nothing, 0x9e3d54; then `[Character+0x478]` flag 0 through 0x152c3b0) and
0x1515724 (logged in: same flag 1). `prr_social`'s stop at 0x1c7a524
only blocks the session-check clear inside IsLoggedIn, not this explicit
request; the next game start sets the user again at the first server reply
(0x1cfb838). While logged out the friends refresh treats Facebook as not
logged in (flag set at once, §5.1). Harmless, as Tom saw; the manager's
own logout completion address was not pinned.

### 9.6 Friend bonus on race prizes

- The race reward struct (serializer 0x109464c with field names) has
  `m_friendBonus` at **+0x160** (an obfuscated amount, read through
  0x991c8c) and `m_friendBonusCount` at **+0x194**; the debug print is
  0x108ec1c (`"Prize FriendBonus : %6d (%d friends)"`, 0x108ee24).
- The race end screen (0xf2c628) adds the number of entries of its
  beaten-friends list (0x50-byte entries: u32 + a social-id triple, count
  0xf44b18) to **`[Character+0xe4c]` = `m_iFriendsBonusCount`** (saved,
  0x152f240), which is the profile's "friend bonuses collected" and one of
  the 27 stats sent in 10472.
- The friends a race can beat come in as opponents through
  `RacerManager::finaliseOpponentList` (0x13595c4: "Add Opponents for
  friends", "… with new times"), which builds them from the per-event
  friends' results, i.e. the **10419 rows** (`analysis/friends.md`), not
  from `FriendDetails`. Inferred from the log strings; the amount formula
  and where `+0x194` is written were not found.
- **So:** the bonus depends on 10419 rows, which CC already sends for
  friends with a time on the event (v5.29+). Answering 10472 does not
  change it. It pays per friend beaten, as EA designed; nothing odd
  expected, but the amount per friend is not known.

### 9.7 What to change (proposal for #278)

1. **Lib, one instruction** (new tool or `prr_social` v2):
   at **0x1350df0** `b.ne 0x1350e18` (`41 01 00 54`) → **`b 0x1350e18`**
   (`0a 00 00 14`): 10472 is sent even with no social ids (first visit of
   the event map, then at most every 10 minutes or when forced). Site
   free (`rr3_patch_sites.py find 0x1350df0 0x1350df3`). No cave.
   Alternative: make `prr_social`'s LoadFriendVector return a one-entry
   list (more code, and the ids would also go into 10419/10556).
2. **Server (CC):** answer 10472: store each player's inner blob (27
   stats + two lists) from their own request; answer `first` = 0, `more`
   = 0, one record per PRR friend: username, member id, Game Center id
   empty, Facebook id `prr:<member>` (as the 10556 answer) or empty, the
   skipped list empty (n = 0), Google id empty, team 0, empty strings,
   0, bool 1, seconds since the friend's last 10472, their 27 stats, their
   cars blob and their second list. A friend who never sent 10472 gets
   bool 0 (shown without stats or cars).
3. **Avatars:** leave default (no change) unless wanted; §9.4 says how a
   URL on our server could work.
4. **Logout and friend bonus:** no change.

### 9.8 Not traced

- The meaning and order of the 27 stats (update 2026-12-08: 21 of the 26
  request words are named from the Character serialiser, see
  [character-save.md](character-save.md) §4); the strings at `+0x70`, `+0xa0`
  and the u32 at `+0xb8`; the bytes skipped after the Facebook id.
- Which screen Tom calls "the friends list" (event map, profile compare,
  OMP invite list all read `FriendDetails`); none was checked in game.
- Where the Facebook worker keeps the `$_8` functor (avatar patch).
- The friend bonus amount and where `m_friendBonusCount` is written.

### 9.9 The real 10472 request, and request → reply mapping (b52, 2026-11-06)

Tom's b52 test (#278, PR #408 lib; CC v5.53, PR #409): friends show in
the TSM side menu, but the profile compare screen shows 0s and
"Unavailable" for the friend and no cars. CC log: `friend details: sent 4
(0 with stats); request not read (list of 0 bytes)`, so CC v5.53 stored
nothing. One 10472 from Tom's phone (member 1000, GodOfWards) was
captured with `--save` on the box (raw file deleted afterwards). Static
reading of the develified lib (md5 `0e8cc145…`) explains it.

**Captured inner part (152 bytes):** 4 zero words (Game Center count,
Facebook count, the u32 0, Google Play count), **26** u32, cars blob
(`12`: head 0, 1 id, **352**), second blob (`12`: head 0, 1 id, 622).
CC v5.53 read 27 stats, so it took the cars blob's length one word too
late (0) and refused the request.

**Request writer 0x1350ca4, the 26 words** (x20 = Character, from
0x10ab9a8; "min" = clamped to 0x7fffffff; value = Tom's capture):

| # | Source | Capture | Reply field |
|---|---|---|---|
| 1 | `[Char+0xd60]` (0x152dca0; ms part of play time) | 954221 | +0x130 |
| 2 | `[Char+0xd64]` (0x152dca8; hours) | 0 | +0x134 |
| 3 | 2nd out of 0x152de60(Char) | 0 | +0x138 |
| 4 | 3rd out of 0x152de60(Char) | 0 | +0x13c |
| 5 | `[Char+0xb80+0x2c]` | 3 | +0x140 |
| 6 | min `Char+0x258` (0x9d0acc, protected int) | 0 | +0x144 |
| 7 | min `Char+0x498` | 27705 | +0x148 |
| 8 | 0xd20d98(`Char+0x88`) | 1500 | +0x14c |
| 9 | 0x9bd4ec(`Char+0x9f0`, 1) | 0 | +0x150 |
| 10 | car id (0xca3d64) of 0x1540b34(garage), -1 if none | 352 | +0x154 |
| 11 | same car id again | 352 | +0x158 |
| 12 | `[Char+0xb80+0x20]` | 0 | +0xd4 |
| 13 | `[Char+0xb80+0x24]` | 0 | +0xd8 |
| 14 | `[Char+0xb80+0x28]` | 0 | +0xdc |
| 15 | min `Char+0x240` | 1000 | +0xbc ✔ |
| 16 | min `Char+0x480` | 427705 | +0xc0 |
| 17 | min `Char+0x360` | 3 | +0xc4 |
| 18 | 0xd20d54(`Char+0x88`) | 1 | +0xc8 ✔ |
| 19 | minutes played: word 1 / 60000 + word 2 × 60 | 15 | +0xcc ✔ |
| 20 | 1st out of 0x152de60(Char) | 3 | +0xd0 ✔ |
| 21 | `[Char+0xe4c]` (friend bonuses, §9.6) | 0 | +0xe0 ✔ |
| 22 | sum of `[x+0x14]` over a vtable list (`[[GOT 0x1f6d5d0]+0x28]`) | 11 | +0xe4 ✔ |
| 23 | float sum of `[car+0x378]` over all garage cars, truncated | 8299 | +0xe8 ✔ |
| 24 | `[Char+0xe34]` | 1 | +0xf0 ✔ |
| — | *(not in the request)* number of friends | — | **+0xec** ✔ |
| 25 | 0x9c41e4(`Char+0x9f0`, garage) | 0 | +0xf4 ✔ |
| 26 | min 0x1547b1c(garage) | 2015505 | +0x15c ✔ |

**Reply reader 0x1354694, the 27 stats** (record at sp+0xa0, so field =
sp offset − 0xa0): after the bool and the "seconds ago" (+0x68), in
order: +0x130 … +0x158 (11), +0xd4, +0xd8, +0xdc, +0xbc, +0xc0, +0xc4,
+0xc8, +0xcc, +0xd0, +0xe0, +0xe4, +0xe8, **+0xf0, +0xec, +0xf4**,
+0x15c.

**The game's own builder confirms it (✔ rows):** 0xdb1318 (profile
area) builds a `FriendDetails` for the local player (record at sp+0x60)
for one stat at a time (a 12-way switch, jump table 0x4d2d52), with the
same getters as the request: `+0xbc` ← min `Char+0x240`, `+0xe0` ←
`Char+0xe4c`, `+0xcc` ← minutes played, `+0x15c` ← 0x1547b1c, `+0xc8` ←
0xd20d54(`Char+0x88`), `+0xe4` ← the same vtable-list sum, `+0xf4` ←
0x9c41e4(`Char+0x9f0`, garage), `+0xd0` ← first out of 0x9c3ef4
(`Char+0x9f0`), `+0xf0` ← `Char+0xe34`, `+0xe8` ← the same float sum, and
**`+0xec` ← the number of records in the friends vector** (size / 0x160).
Words 1–14 follow by position only (inferred; the two 14-field runs have
the same length, and 12–14 are consecutive fields as +0xd4..+0xdc are).

**So the reply's 27 stats = request words 1–24, then that friend's number
of friends, then words 25 and 26.** The server stores the 26 words and
inserts the count when it answers.

**Cars:** the request's list is 0x1540158(garage, 3): garage cars for
which 0x1540550(car, 3) is true, i.e. car `+0x364` != 0 (0xca5c48) or byte
`+0x361` set (bit 2 would be "neither"). The local builder 0xdb1318 uses
mode 2 (`+0x361` only). What `+0x361` and `+0x364` mean is not traced.

**Corrected 2026-11-06 (CC v5.54 live):** the first capture held **one car,
352** (2019 Formula 1 Academy Car), and this note first concluded the list
is not the owned cars. Wrong: once v5.54 stored the requests, Tom's entry in
`data/rr3-friend-details.json` held **113 cars** (his garage count shows
116; ids not in the car list are dropped), and another player's 5. So the
list is, in practice, the owned garage; the one-car capture was most
likely sent before the garage had loaded (first 10472 of the session).
Which owned cars the flags leave out (if any) is not traced.

**Open:**
- Word 19 = 15 minutes for Tom, whose own profile shows 1d 3h 54m: the
  friend's "Total Time Played" may come from another field, or `Char+0xd60`
  / `+0xd64` are not the total. Not traced which fields the compare screen
  (`ProfileMenuFriendCompare`, 0xe9bd18 loads its XML) shows.
- Meaning of words 3–9, 12–14, 16, 17 and of the second list (622).
- Car `+0x361` / `+0x364`, and why the first capture held one car.

## 10. Who reads the Facebook user's four strings (#403 follow-up, 2026-11-06)

Static reading of the develified lib (md5 `0e8cc145…`) plus a unicorn run
of the name getter 0x1caf450 on hand-made member data (scratch script, not
in the repo). Nothing written to the lib; nothing tested in game. Asked
because `rr3_prr_social.py` v1 and v2 call the setter with
`("prr", "prr:<member>", <username>, "")`, which #403 found shifted by one
(v3, #418, fixes the order).

### 10.1 The setter and the slots

- **Setter 0x1c7e634** `(manager, ID, Name, Token, fourth)`: compares the
  four new strings with the stored ones and returns at once if all are
  equal. Otherwise it logs `"CC Changing Authenticator (%s) - ID: %s Name:
  %s Token: %s"` (the `(%s)` is the network name, vfunc `+0x108`),
  stores them at **+0x90 ID, +0xa8 Name, +0xc0 Token, +0xd8 fourth**
  (0x1c7e900..0x1c7e92c), then:
  - if ID **and** Name are non-empty, adds `(ID, Name)` to the map at
    `+0xf0` (0x1c7e960..0x1c7e980). That map is what the cached-user
    load logs: "Loaded cached user with id: %s and name: %s" prints each
    entry's key (`+0x20`) and value (`+0x38`) (0x1c7de0c..0x1c7de6c);
  - saves (vfunc `+0xb0`, 0x1c7f234);
  - sends social event 12 when the dispatcher `+0x128` is set.
- **Getters.** The manager's own vtable 0x1f61548: `+0x20` ID, `+0x28`
  Name, `+0x30` Token, `+0x38` fourth (0x1c7ec80, 0x1c7ed38, 0x1c7edf0,
  0x1c7eea8). The `ISocialManager` vtable 0x1f616f0 (this = manager
  +0x88): `+0x68` ID (0x1c7fe60), `+0x50` Name (0x1c7fc38), `+0x58`
  Token (0x1c7fcf0), `+0x60` fourth (0x1c7fda8).
- **Inside the manager** the fields are only compared, saved, loaded,
  cleared by logout and freed by the destructor (0x1c80f6c). IsLoggedIn
  tests the ID (+0x90).

### 10.2 The readers outside the manager

A scan of the whole `.text` for calls to the four `ISocialManager` string
slots (the call returns the string through x8) found two readers of the
Facebook manager. The other hits are other classes (shop and analytics
item ids):

1. **`OnFriends` 0x1d06fd4**: the ID, as 10556's own id (§5 point 3).
2. **0x1cae4ec, the member data's per-network record.** Run for networks
   3, 0, 12, 6, 1, 13 by the code at 0x1cae418..0x1cae4c0, which also
   registers for social event 12 (0x1cae410). For network `n` the record is member data + `n` × 0x60:

   | Record field | From |
   |---|---|
   | +0x20 | ID (vfunc +0x68) |
   | +0x38 | Name (vfunc +0x50) |
   | +0x50 | Token (vfunc +0x58) |
   | +0x68 | fourth (vfunc +0x60) |

   When the network counts as logged in, it also logs an analytics event
   "Social Sign In" with "Platform", "Platform Id" and a display-name key.
   For Facebook (network 0, 0x1caeacc) both values come from the ID.

The records have two readers:

- **The player's own name, 0x1caf450** (MemberManager vfunc +0x30, §5.3):
  - member data `+0x584` ≥ 0: `+0x5a0`;
  - otherwise the record of network `[+0x580]` when that is 0..13 and not
    9;
  - otherwise the first network in the list at `app+0x128` whose
    **record +0x38 (the Name)** is non-empty;
  - else the localised text 0x3909 ("Guest", inferred).

  `+0x580` and `+0x584` start at −1 (0x1cac474). Only `SimpleManager`
  and `ResolveMemberConflict` write `+0x584`, and the game uses
  `LegacyManager`, so on our phones the Name decides.

  This name has 16 callers, among them:
  - the profile (`LBL_PLAYER_NAME`, 0xde18e4);
  - the garage (`GAMETEXT_OWNED_BY_PLAYER`, 0xe6c784);
  - car reward texts (`[szPlayerName]`, 0xc94b08, 0xcba7d0);
  - the OMP invite (`%sMultiplayerInvite/…`, 0xf7870c);
  - the OMP name (0x135e9d8);
  - Race Team invite rows (0xebe0bc).
- **Every Cloudcell request header.** The auth block (writer 0x1cfb554,
  `docs/details/cloudcell-sync-format.md`) writes, per network in
  `app+0x128`: u32 type, then Name, ID, Token, fourth (u32 length +
  bytes each), then u32 `[+0x580]`. With `prr_social` the Facebook entry
  (type 0) carries the four strings, so the header grows by their
  lengths. `rr3_cc_blob.header()` walks strings up to the −1, so it
  finds the subsyncs either way. Checked with synthetic headers for both
  orders and an empty name.

### 10.3 What v1/v2's order does, and what the fix would do

Emulator (0x1caf450, member id 7, network list `[0]`):

| Setter args (ID, Name, Token, fourth) | Player's own name |
|---|---|
| v1/v2: `"prr"`, `"prr:7"`, username, `""` | **`prr:7`** |
| fix: `"prr:7"`, username, `""`, `""` | the username |
| fix, no username file | "Guest" (the text, same as before the patch) |

So with v1/v2, wherever the game shows the player's own name it should
show `prr:<member>`, not the username (from §10.2; not seen in game).
Nothing else differs in a way the game or our server uses:

| Area | v1/v2 order | Fixed order |
|---|---|---|
| Logged in (71 checks) | yes: ID `"prr"` | yes: ID `"prr:<member>"` |
| 10556 own id | none (null list) | none (null list); would be `"prr:<member>"` with friends |
| 10472, friends tab, "N friends own this car" | unaffected: CC answers from the player key | same |
| 10419 Time Trial friends, mail, Ghost Challenge | no reader of these strings found | same |
| Map `+0xf0` / cached-user log | `("prr", "prr:<member>")` | `("prr:<member>", username)`; no entry without a username |
| Header auth block | Name `prr:<member>`, ID `prr`, Token username | Name username, ID `prr:<member>`, Token empty |
| Token empty | (not empty) | fine: no reader besides save, load, the record and the header |

On the first start with a fixed lib, the setter sees changed strings: it
stores and saves them, sends event 12, and the record is refreshed. A v2
`("prr", "prr:<member>")` entry stays in the `+0xf0` map; no reader of
the map besides save and load was found.

**`rr3_prr_social.py` v3** (#418, merged the same day, untested in game)
uses this order: `("prr:<member>", <username>, "", "")`. This section is
the check that v3 breaks nothing found. The server needs no change.

### 10.4 Not traced

- Callers that keep a Facebook manager pointer and call the getters
  through a register the scan did not follow (the scan covers calls
  through the `ISocialManager` slots with the result in x8).
- Who calls MemberManager vfunc `+0x40` (0x1caf3ec, sets `+0x580`), and
  the order of `app+0x128` on Android (network 0 is assumed to be in it).
- Where the "Social Sign In" analytics event goes.
- Whether b48–b51 really show `prr:<member>` as the player's name
  (in-game check).
