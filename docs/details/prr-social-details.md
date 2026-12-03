# Our account in the Facebook slot (details)

Summary: [../prr-social.md](../prr-social.md). Research notes:
[`analysis/social-login.md`](../../analysis/social-login.md) (§4 option
B, §7, §8, §9). Issue #220 part 3 (plan #163, server side #218), v2
#278, v3 #403. Tool: `tools/rr3_prr_social.py` (version 3, untested in game;
version 1 tested in game on b48, 2026-11-03: logged-in state works,
friends not shown, #278), code
`tools/asm/rr3_prr_social.s`, emulator check
`tools/tests/rr3_prr_social_test.py`.

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Addresses are ELF virtual addresses; in `.text` they equal the file offset.
Ghidra shows them + 0x100000. Develified lib md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`.

## 1. Every changed instruction

| Address | Develified | Patched | What |
|---|---|---|---|
| 0x1cfb838 | `B90002D5` `str w21, [x22]` | `97E22133` `bl 0x1583d04` | reply reader: set the user (§2) |
| 0x1c7a524 | `F8580000` `ldur x0, [x0, #-0x80]` | `14000007` `b 0x1c7a540` | IsLoggedIn: no Java session check, no logout (§3) |
| 0x1c66098 | `F81D0FF5 A9014FF4 A9027BFD 910083FD F9400008` | `F9400408 52800029 39004909 F900041F D65F03C0` | LoadFriendVector fails at once (§4) |
| 0x1c65c68 | `A9BB67FA A9015FF8 A90257F6 A9034FF4 A9047BFD` | same five | PermissionCheck fails at once |
| 0x1c66550 | `F81C0FF7 A90157F6 A9024FF4 A9037BFD 9100C3FD` | same five | LoadAvatarUrl fails at once |
| 0x1583d04 | dead code | set_user, 396 bytes, then zeros to 0x1584104 (v3: words 82..84 `910123E1 910183E2 9101E3E3`, v1/v2 `9100C3E1 910123E2 910183E3`) | §2 |
| 0x1350df0 | `54000141` `b.ne 0x1350e18` | `1400000A` `b 0x1350e18` | v2: friends' details sync 10472 with no social ids (§5) |

v1 is the table without its last row (`patch --version 1` writes it);
v2 is v3 with v1's set_user words (`--version 2`). `check` names all
three, `contents()` gives `prr-social`, `prr-social@v2`, `prr-social@v3`.

The new code is in this tool's slice **0x1583d04..0x1584104** of the dead
physics-state compare (cave 0x1583704..0x15846a8,
`tables/lib-code-caves.csv`); `rr3_prr_secret.py` has
0x1583704..0x1583904 and `rr3_prr_login.py` 0x1583904..0x1583d04. The
rest of the cave (0x1584104..0x15846a8, 1444 bytes) is free.

## 2. Setting the user (set_user)

The Cloudcell reply reader 0x1cfb784 (`LegacyManager`) reads the member
id from the reply header and, when it differs from the stored one or
nothing was stored yet this run (`[x19+8]` is 0), logs "CC: Member
changed" and stores it at 0x1cfb838 (`str w21, [x22]`). So this store
runs on the **first reply of every game start** and when the id
changes. The reader saved `x30`, so a `bl` there is safe; `x0`..`x18` are
free (it next sets `x0`, `x1`, `x2`).

set_user:

1. Runs the replaced store.
2. Member id 1 ("no member"): returns, nothing else.
3. Builds four libc++ short `std::string`s on the stack:
   - `"prr"` (+0x30; passed as the first string by v1/v2, unused since
     v3);
   - id `"prr:<member>"` (`snprintf` 0x1e19830, `%u`, at most 14
     characters): since v3 the setter's first string, manager +0x90,
     what IsLoggedIn checks (non-empty) and what 10556 sends as the own
     id, only for networks with friends in the list, so with the null
     list none (#403);
   - name: the leaderboard username from
     `files/doc/leaderboard_username.dat` (`rr3_username.py`'s file,
     28 bytes: `"RRUN"`, version >= 1, length 3..16, the name), else
     empty (since v3 manager +0xa8, the name);
   - token: empty (since v3 +0xc0 and +0xd8).
4. Manager: `[[GOT 0x1f6d5d0]]+0x28`, its vfunc +0x10 gives the
   FacebookManager's `ISocialManager` base (+0x88, vtable 0x1f616f0), the
   same way the login check 0xcd8578 gets it; minus 0x88. Null: return.
5. `0x1c7e634(manager, &id, &name, &token, &token)` (v3). The setter's
   log "CC Changing Authenticator (%s) - ID: %s Name: %s Token: %s"
   prints the network name (vfunc +0x108) first, then its arguments 1-3;
   it stores arguments 1-4 at +0x90/+0xa8/+0xc0/+0xd8 (0x1c7e900..
   0x1c7e92c). v1/v2 passed `("prr", id, name, "")`, one slot off: id
   `"prr"`, name `"prr:<member>"`, token = the username (#403). Effect of
   v1/v2's order (`analysis/social-login.md` §10, emulated, not seen in
   game): the player's own name (profile, garage, car rewards, OMP) comes
   from the Name, so it read `prr:<member>`; with v3 it is the username,
   or "Guest" without one. Nothing else that the game or CC uses changes. The setter takes
   `const std::string&` and copies each with the assign 0x1c67638, so
   stack strings are fine. When the user changed it sends social event
   12 (dispatcher at manager +0x128) with network type 0.

Event 12 reaches the RacerManager's handler 0x134eed4, which for
Facebook clears the `+0x4101` flag and the Facebook friends list and
runs the friends refresh 0x134f300; with the flag clear the refresh
skips its one-day wait (0x134f544). So the friends load at the first
reply of a game start, in either order.

## 3. Staying logged in

FacebookManager IsLoggedIn (`ISocialManager` vfunc 0x30, 0x1c7a4f8):
when the id at +0x90 is non-empty it asks the worker's
GetSessionValid (vfunc 0xb0, Java `CallBooleanMethod` 0x1c654f0) and, if
false, logs out with 0x1c7a420 (the setter with four empty strings). On
our APK it is always false. The patch branches from 0x1c7a524 (the
worker load) to 0x1c7a540 (the return: id non-empty), so
there is no Java call on each of the 71 checks and no logout.

## 4. The worker's Java calls

`AndroidFacebookWorker` (vtable 0x1f608c0) answers the manager's
requests through Java. The three that run on their own once logged in
are replaced by the game's own failure path (0x1c66134 in
LoadFriendVector): `ldr x8, [x0, #8] ; mov w9, #1 ; strb w9, [x8, #0x12]
; str xzr, [x0, #8] ; ret`, marking the request `[worker+8]` done with
no data.

- **LoadFriendVector** (vfunc 0x58, 0x1c66098). The type-5 completion
  0x1c7f6cc calls the callback with a null list. The RacerManager handler
  0x134f9e4 takes null to 0x134fb90 (sets `+0x4101`) and
  `SocialMedia::OnFriends` 0x1d06b78 takes null to 0x1d06d88, removes the
  network from the pending list and, once the list is empty, sends
  **10556**. Our server (v5.16+) answers 10556 with the friends' member
  ids and 10419 with their rows.
- **PermissionCheck** (vfunc 0x40, 0x1c65c68): its completion 0x1c7ae54
  calls back with the request's bool `+0x50`, false.
- **LoadAvatarUrl** (0x1c66550): uses the same `[worker+8]` request.

Left alone: DecodeAvatar 0x1c66db4 (writes through pointers; with no
avatar URL there is nothing to decode), FeedPost, PhotoPost and
FriendInvite (player buttons), Login, Logout, PermissionGrant.

## 5. The friends' details sync, 10472 (v2)

The friends screens (event map, profile compare, OMP invite list) and
"N friends own this car" read `FriendDetails` records (0x160 bytes,
`RacerManager+0x58`), filled only by the reply to subsync **10472/6146**
(callback 0x1354694) or its cache `rmFDetails.bin`
([analysis/social-login.md §9](../../analysis/social-login.md)). The
sender is 0x1350ca4, run from the event map with `w2` = forced:

```
1350dd4  ldur w8, [x24, #0x13]      ; time of the last send
1350dd8  ldp  x10, x9, [x19, #0x8]  ; social friend id vector 1
1350de0  sub  w8, w23, w8           ; now - last
1350de4  cmp  w8, #0x258            ; 600 s
1350de8  cset w21, gt
1350dec  cmp  x9, x10
1350df0  b.ne 0x1350e18             ; ids  -> the send checks   (patched: b)
1350df4  ...                        ; vectors 2 (+0x20) and 3 (+0x38) the same
1350e0c  bl 0xfa86d0 ; bl 0xfaaa18  ; Race Team? (inferred)
1350e14  tbz w0, #0, 0x1350e28      ; no team -> no send
1350e18  orr w8, w21, w22           ; 600 s passed or forced
1350e1c  tbnz w8, #0, 0x1350e3c     ;   -> send
1350e20  ldrb w8, [x19, #0x50]      ; done once?
1350e24  cbz w8, 0x1350e3c          ;   no -> send
1350e28  strb #1 [x19,#0x50] ; bl 0x1354500 ; return   (no send)
1350e3c  build and send 10472
```

With `prr_social` the three id vectors are empty (LoadFriendVector gives
a null list, §4) and the player is in no Race Team, so the develified
code always took 0x1350e28 and never sent 10472. v2 makes 0x1350df0 an
unconditional `b`: the send checks run as they do for a Facebook player
with friends (first visit, then every 600 s or when forced). The id
counts in the request are then 0; the rest (the player's 26 stats and
a car list) is built as usual, and the server answers with our friends
(§6). The Race Team check is skipped; it only mattered for players with
no ids.

0x1350df0..0x1350df4 is used by no other tool
(`tools/rr3_patch_sites.py find`); no cave is needed.

## 6. The server's 10472 answer (`rr3_cc_server.py` v5.53, fixed in v5.54)

**v5.54 (2026-11-06, #278):** Tom's b52 capture showed the request holds
**26** stats, not 27; v5.53 read one word too many, took 0 as the car
list's length and stored nothing (`request not read (list of 0 bytes)`).
The reply's 27 stats are the request's words 1–24, the friend's number
of friends, then words 25–26 (`analysis/social-login.md` §9.9). Below is
the v5.54 behaviour.

**Request read** (`details_request`): u32 page, u32 n, then the inner
`n` bytes, which must be read to their exact end: three social id lists
(at most 64 ids of at most 128 bytes each; ours are empty; a u32 0
between the Facebook and Google Play lists), **26 u32 stats**, the
**car list** (garage cars with car `+0x364` != 0 or `+0x361` set: in
practice the owned garage, 113 cars for Tom on v5.54; a first capture
had only one, probably sent before the garage loaded) and a second list, each `u32 len` + (u32 head, u32 k,
k × u32), `len` = 8 + 4k, at most 1024 cars and 4096 ids. Anything else
(short, bytes left over, a list whose length doesn't match its count)
is not stored and the log says `request not read (why)`; the reply still
goes out. Car ids not in `--cars` (the game's car list) are dropped and
duplicates removed (#143 item 5).

**Kept** in `--friend-details` (default `data/rr3-friend-details.json`):
per player key, the time of the last 10472, the 26 stats, the two lists
and their head values. A change of the values only marks the details
in memory; the time of an unchanged request is updated in memory only
(after a restart "last seen" may look older than it is). Entries that
don't have the right shape are dropped when the file is read (also any
with 27 stats, v5.53's count; none was ever written).

**When the file is written** (v6.10, issue #759). Up to v6.09 every
change rewrote the whole file (every player's details, 11 MB on the box,
indented and sorted) under the server lock, after almost every race: 14 %
of CC's CPU samples and most of its lock wait (py-spy, 2026-11-15). Since
v6.10:
- `Friends.set_details` updates memory and marks the details changed;
- a writer thread (`start_details_writer`) checks every 5 s and saves them
  if they changed and `DETAILS_WRITE_S` (30 s) passed since the last save;
- a clean stop (SIGTERM from `systemctl stop`/`restart`, or Ctrl+C) saves
  them before CC exits;
- `Friends.save_details` copies the dict under the server lock, then
  encodes and writes outside it: compact JSON (no indent, no sorted keys,
  `json.dumps`, which uses the C encoder; about 5x faster and half the
  size on a test file of 9,000 players), through `.tmp` and `os.replace`,
  mode 0644. Same structure, so v6.09 and older read it, and v6.10 reads
  the old indented file;
- each save logs `friend details: saved N players (X KB) in Y ms`, with
  ` (stop)` at the stop; a failed save logs `friend details: save failed
  (...)` and is tried again at the next check.

**Risk:** a crash or `kill -9` (not a clean stop) loses at most the last
30 s of changes. Nothing else is lost: each phone sends its values again
with its next 10472 (at most every 10 minutes from the event map).

**Reply** (`friend_details_reply`, reader 0x1354694): u32 first 0
(replace the list), u32 more 0 (no next page), u32 N, then per PRR
friend (`data/rr3-friends.json`), by member id:

| Field | Value |
|---|---|
| str name | the friend's name as everywhere else (`--names`, else their leaderboard username, else `Racer xxxx`) |
| u32 member | their member id |
| str Game Center id | `""` |
| str Facebook id | `prr:<member>` (as 10556) |
| u32 n + n bytes | 0 |
| str Google Play id | `""` |
| u32 team | 0 (no `[tag]` before the name) |
| str, str, str, u32 | `""`, `""`, `""`, 0 |
| u32 bool | 1 if their values are stored, else 0 (name only) |
| if 1: u32 | seconds since their last 10472 (never negative) |
| if 1: 27 × u32 | their request's words 1–24, **their number of PRR friends** (`+0xec`, at most 100), words 25–26 |
| if 1: cars, second list | `u32 len` + (head, k, ids), as stored |

- No friends: `0, 0, 0`. The phone then clears its records, so nothing
  stale is shown.
- A shadowed friend (`--shadow-other`) is sent with bool 0.
- An unknown player (no key) gets `0, 0, 0` and nothing is stored.

**What we fill and what we don't.**
- Filled: name, member id, last seen, stats, owned cars, the second list.
- Left empty: avatars (default picture, §9.4 of the analysis), the Race
  Team tag, and the Game Center and Google Play ids.
- The 26 stats are copied through unread; their order in the reply follows
  the game's own record builder 0xdb1318 (analysis §9.9). Many meanings are
  not traced, so the server doesn't check them. They are numbers, not text.
- The phone itself drops car ids it doesn't know (0x153ebb0) and puts its
  own value in for the last stat when it is <= 0.

Check: `tools/tests/rr3_cc_friends_test.py` (the 10472 part).

## 7. Emulator check

`tools/tests/rr3_prr_social_test.py` maps the patched develified lib in
unicorn and checks: set_user stores the id, calls the setter once with
the manager and `"prr:<member>"`, the name, `""` and `""` (v3; member
0, 7, 42, 0xffffffff; names with every allowed symbol; files with a
wrong magic, too short, version 0, length 2 or 17 give no name), sets
nothing for member 1 or a null manager, and returns to 0x1cfb83c with
`x19`..`x28` and `sp` as they were; each worker stub marks the request
done, clears `[worker+8]` and returns with no call; the three branches go
where they should. For v2 it runs the gate 0x1350dec..0x1350e3c in a
fresh emulator for every case (ids or not, done flag, 600 s passed,
forced): with v2 it reaches the send (0x1350e3c) or the no-send path
(0x1350e28) exactly as the develified code does with ids; the develified
code with no ids goes to the Race Team check (0x1350e0c). `check` and
`contents()` tell develified, v1, v2 and v3 apart; v3 differs from v2 in
exactly three code words.

## 8. Untested assumptions

Written before the first test (b48, 2026-11-03, [prr-social.md](../prr-social.md)):
the game counts as logged in and nothing broke; friends, avatars and
"N friends own this car" do not show yet (#278).

- The game accepts a Facebook user with no Facebook session behind it
  once the logout is stopped.
- The reply reader (network thread) and the 71 checks (UI thread) can
  share the user strings without trouble (the game's own login path also
  sets them off the UI thread; not checked).
- A completed request with no data is handled safely for LoadAvatarUrl
  (its completion handler was not traced).
- 10556 is sent after the null friends list: its sender 0x1d06910
  (social vtable slot 0xe0 at 0x1f66ed8) has no direct caller found. The
  server log should show 10556, and 10419 with friends on the first
  start.
- Which of the 71 features then works without more patches. Each may
  call other Facebook paths not traced here.
- v2: 10472 with zero social ids is accepted by the game's own
  builder and the reply's records are used even though none of the
  friends is in the (empty) Facebook list. The screens read
  `FriendDetails` directly (§9 of the analysis), but not every reader
  was traced.
- v2: 0x1354500 (the no-send path) only re-reads the records; skipping
  it on visits that send changes nothing visible.
- ~~Server: the 27 stats of a 10472 request are in the same order as the
  reply's~~ Wrong (b52, 2026-11-06): 26 in the request; v5.54 inserts the
  friend count as the reply's 25th (analysis §9.9). Words 15–26 are
  confirmed by the game's own record builder; words 1–14 by position only.
- Server v5.54: the friend's "Total Time Played" may read low (word 19 was
  15 minutes for a player whose own profile shows 1d 3h 54m; analysis §9.9).
- Server: the head u32 of each list is copied back as sent; the phone's
  own request has 0 there.
- The FacebookManager's own save (`SocialManager Save`, 0x1c7f234) keeps
  the `prr:` user between starts; it is set again at every first reply
  anyway.
