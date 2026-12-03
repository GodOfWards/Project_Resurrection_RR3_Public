# News broadcast (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../news-broadcast.md](../news-broadcast.md). Server:
`tools/rr3_cc_server.py` v5.85 (issue #644). No lib change.

## 1. What the game does (known from the v5.55 tests)

From `analysis/online-multiplayer.md` "News test results" (CC v5.55
`--news-test`, b52, 2026-11-07):

- `NewsRoomManager` sends **10748/5646** (0x118c84c). Its reply is read by
  **0x118c94c**.
- An item with **field 13 (`flag_a0`, item `+0xa0`) = 1** shows as
  `RealRacingTvItemHighlightPopup` when the main menu loads. Each id pops
  once (`m_seenPopupIds`, kept in the save).
- **String 4 = title, string 5 = the line below.** Strings 1–3 don't show.
- **Type 2 = content** (button VIEW CONTENT). The button only closes the
  popup (callback 0x9e3d54 is a bare `ret`), so the deep link is never
  used.

## 2. The 10748 reply

All numbers are u32 little-endian. A string is a u32 length followed by
its bytes.

```
u32 categories; per category: str "PRR", u32 0, str "PRR"
u32 items; per item:
  u32 id, u32 type = 2, u32 flag = 1, u32 start, u32 end
  str "", str url, str "", str title, str text      (url: v6.32, "" when none)
  u32 0, str "PRR" (category), u32 flag_a0 = 1, u32 flag_a1 = 1
  str "" (deep link), str ""
```

- **Sent id = 0x20000000 + file id.** This stays clear of EA's small ids,
  the `--news-test` ids (we used 900001…) and the invite popups
  (0x40000000 + room).
- `start` is the message's start, or now − 60 s when it has none. `end`
  is its end, or now + 1 day.
- The invite popups (v5.56) use the same item layout (`popup_item()`).
  Their bytes are unchanged.

## 3. Merging (v5.85)

`news_room_reply()` builds one answer: the `--news` items first, then the
`--news-test` items, then the OMP invite popups. Categories are listed
once. Before v5.85 the test file and the invites were either/or (the
invites were only sent when the test file didn't answer). 10748 is
answered when `--news`, `--news-test` or the friends store is set, and
only when at least one item is there. Otherwise there is no answer, as
before.

## 4. The file and its checks (`news_parse()`)

- `{"messages": [...]}`. Allowed keys per message: `id`, `title`, `text`,
  `url` (v6.32), `start`, `end`, `targets`, `_note`.
- `url` (optional): a string starting with `http://`, `https://` or
  `rr3://` (any case), at most 2000 characters, no whitespace or control
  characters. `intent://` is refused: `rrtv-link@v1` hands the string to
  `Uri.parse` + `ACTION_VIEW`, which doesn't read `intent://` extras.
- `id` must be a whole number from 1 to 2^28 − 1 and unique in the file.
  `title` must not be empty. `title` and `text` can be at most 500
  characters.
- `start` and `end` are Unix seconds or ISO 8601 (`Z` or an offset; no
  zone = UTC). `end` must be after `start`.
- `targets` keys: `build_below` (int), `builds` and `not_builds` (lists of
  strings), `members` and `not_members` (lists of ints), `platform`
  (`android` / `ios` / `all`).
- Any error refuses the whole file, so half a broadcast is never sent.

`NewsBroadcast` checks the file at most once a second and reads it again
when its mtime or size changes:

- a missing file means no messages;
- a bad file logs `news FILE: not used (…); keeping the last good file`.

## 5. Targets (`news_targets()`)

Every key given must match.

- `build_below N`: the request's label `PRR bNN-…` with NN < N. With no
  label (`""` or none) it counts as below, so players we can't place still
  get the "please update". An iOS label (`PRR i…`) is never below.
- The label is the one the build gate accepted for this request
  (`rr3_build_policy`, on the box). Without a build gate there is no
  label, so `build_below` matches everyone.
- `members` / `not_members`: the request's member id. A request without a
  member id never matches `members`.
- `platform`: `ios` = `is_iphone()` (an IDFV or an iOS label).

## 6. Status

`GET /prr/api/status` adds `"news": [{"id", "sent"}]` (only with
`--news`): how many members were sent each current message since CC
started. It's kept in memory only and counts sends, not views.

## 6a. String 2: the link (v6.32, #918, #888)

`popup_item(..., url="")` writes `url` as string 2 (item `+0x30`).
`rrtv-link@v1` opens it on VIEW CONTENT for type 2 items with flag_a1 = 1
(every `popup_item`) and a non-empty string 2, through 0x1cbc61c
(`Uri.parse`, `Intent(ACTION_VIEW)`, `CC_Component.staticStartActivity` →
`Activity.startActivity`). Builds without the patch ignore string 2 on
content items (test 2026-11-07), so CC sends it to every build.

**OMP invites** (`invite_news_items()`): `url = invite_link(r)` =
`rr3://MultiplayerInvite/<IP>:<port>:<room>:<pass key>:<event>:<n>`, with
`MultiplayerInvite` in this case (0xcd8950 looks for it case-sensitively).
A record missing a field gets `""` (`invite_url()`). Text:
`INVITE_NEWS_TEXT` ("Tap VIEW CONTENT to join, or open site.example.org >
Invites (15 min)"). The path back into the game (static, dex, 2026-11-18;
`analysis/online-multiplayer.md` "Invite from the news popup"):

1. Android resolves `rr3://` to RR3's `UnpackAssetsActivity`.
2. `UnpackAssetsActivity.onCreate` keeps the intent; with the game running
   (`MainActivity.instance` set) `TransitionToGameActivity` does
   `setClass(MainActivity)` on the same intent, `startActivity`, `finish`.
3. `MainActivity.onNewIntent` → `HandleLaunchURL`: no `deepLinkUrl` or
   `launchURL` extra, so the link is `getDataString()`; no `alert`.
   `HandleDeepLink` → GL thread → `setBackgroundLaunchURL` → 0xcd8950 →
   0xf78bcc → 0xf78c4c → invite popup 0xf790ac.

## 7. Not known yet (test)

1. Whether 10748 is sent at every game start or the news manager
   throttles it. We only know it's sent at start (box log `10748, 10781`).
2. A player who never reaches the main menu. Expected: the popup comes on
   the first run that does, because the id is marked seen only when it
   shows.
3. Whether a 10748 answer replaces the game's whole news list. That's why
   the answer is merged.
4. How long the title and text can be before they're cut off.

## 8. Refused syncs (v6.07, `--news-refused`, #762)

Research: analysis/connection-refusals.md §9.

**Why it is safe.** The game's sync reply reader 0x1d03c7c has two paths.
On success (both unwraps, status u32 ≠ 0, auth check) it hands each
subsync, in order, its `u32 size` + bytes through 0x1d05bb0. On failure
(an empty or bad body, as after a 403) it hands **each subsync an empty
blob through the same 0x1d05bb0** (0x1d03f68..0x1d03f9c). A 0-byte answer
for a subsync is therefore the same, for that subsync, as a refused sync.
The HTTP status is not checked on the success path.

**Where.** `rr3_cc_server.py` request handler, right after the two gates:

| Gate | Log before | Log with an answer |
|---|---|---|
| build (`build_policy.check` refused) | `… build PRR b55-beta (ua) denied` | `… denied (news: 3) -> 200 news only` |
| attestation (`--attest-enforce`, not attested) | `… member N: att none denied build …` | `… (news: 3) -> 200 news only` |

The blocklist, slot and new-player refusals are unchanged.

**What `refused_news()` does** (under the server lock, cheap):

1. Nothing unless `--news-refused`, `--news` is set and the sync carries
   10748.
2. Nothing if this player key (or `ip:<addr>` for a request with no key)
   got a news-only answer in the last 600 s (`NEWS_REFUSED_EVERY_S`; a
   dict of at most 20,000 keys, oldest dropped, memory only).
3. `NewsBroadcast.items(member, build, ios, now)`: the same targeting as
   an accepted sync. `member` = `times.members.get(key)` (never
   `add_member`); `build` = the gate's label (the refused one for the build
   gate; `""` when none, which counts as below for `build_below`).
4. No item: 403 as before.

Then, outside the lock, `refused_news_reply()` builds `blob.reply(plain,
{10748: payload}, now, member_id)` (every other subsync 0 bytes) and wraps
it twice, like any answer. `member_id` = the member's own id, or 1 ("no
member") for a player without one. `status()` counts these sends with the
others.

Not done on a refused sync: `answer_for` (no member, username, secret,
results, saves), `--news-test`, invites, login code popups,
`remember_build`, the admit file.

## 9. Test

`python3 tools/tests/rr3_cc_news_test.py`: the example parses, bad files
are refused, every target, the window, the item bytes, the merge with
`--news-test` and invites, and the status counts.

`python3 tools/tests/rr3_cc_news_refused_test.py` (v6.07): over HTTP, the
build gate and the attestation gate with and without the flag, the reply
bytes (10748 items, 0 bytes for 68 / 10451 / 10781, member id 1 or the
member's own), no member created, the 10-minute window, syncs without
10748 and players no message targets (403), the key cap.

## 10. Update callout (v6.12, `--update-callout`, #783)

Research: [analysis/update-required.md](../../analysis/update-required.md) §3.

**The game's side.**
- `ServerMessageChecker::CheckForServerMessages` (0x13c0a80) first asks
  10790 ("Update Required"). CC leaves 10790 at 0 bytes, so the answer is
  "not required" for a phone never flagged.
- Then 0x13c0b8c sends **10715** (second id 3443), at most every 12 h. Its
  body is `u32 max(character+0xfc8, 7469)`, then a string (not read by CC).
- Reader 0x13c11f0 reads `u32 number`, then `u32 length` + text. If the game
  state at `global+0x1c0` is 3 (not traced) and `number >= 1` and the text
  is not empty, it shows `NewUpdatePopup.xml`:
  - `GAMETEXT_NEW_UPDATE_TITLE`;
  - body = the text, as is (not a game text key);
  - `GAMETEXT_UPDATE_NOW` / `GAMETEXT_UPDATE_LATER`.
- Both buttons set `character+0xfc8 = number` (in the save); Update Now also
  calls the store redirect 0x12babbc.

**CC's side** (`UpdateCallout.reply()`):

1. Nothing unless `--update-callout` and a good file, inside `start` /
   `end`, and `news_targets()` matches (same rules as §5).
2. `seen` = the request's first u32. A payload shorter than 4 bytes gets
   no answer (`update callout: request not read`).
3. `number = UPDATE_CALLOUT_BASE (10000) + version`. The base keeps every
   number above the game's default 7469. If `seen >= number`: no answer
   (`update callout: seen N`).
4. Else answer `u32 number` + `u32 len` + UTF-8 text, log
   `update callout <version>`, and count the member in `sent` (reset when
   the version changes).

**File** (`update_callout_parse()`): an object with `version` (whole number
1..999999), `text` (not blank), optional `start`, `end`, `targets`,
`_about`, `_note`. Text length, window and targets are checked by
`news_parse()` as one message. Unknown keys are refused. The file is read
again when its mtime or size changes (at most once a second). A missing
file answers nothing; a bad one keeps the last good callout.

**Not done:** no answer to 10790 (its `1` would block the whole game and
persist into b57, see the note §2.3), nothing for refused syncs, nothing
stored on the server.

**Test:** `python3 tools/tests/rr3_cc_callout_test.py`. It covers the
example, the bad files, the reply bytes as the reader reads them, the
`seen` rule and a higher version, the targets (b55, b57, iOS, no label),
the window, reloading, `answer_for` with and without the option, and
`/prr/api/status`.
