# News broadcast: a popup for players without a build (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The Cloudcell server (`tools/rr3_cc_server.py` v5.85, issue #644; v6.07 for refused phones, #762) can show
players a **one-time popup** with our own text, like "please update", a
maintenance notice or an event. The lib and APK don't change: the popup
goes out in the game's own news room sync.

## How it works

- At game start the game sends the **news room sync 10748**. CC answers it
  with one news item per message the player is targeted by.
- Each item is a **popup at main-menu load** (the "REAL RACING TV" popup).
  The big line is the message's `title` and the line below is its `text`.
- The game remembers which ids it has shown (in the save), so **each id
  pops once**. A new id pops again. Reusing an id shows nothing to players
  who already saw it.
- The popup's button (VIEW CONTENT) only closes the popup, unless the
  build has [`rrtv-link@v1`](rrtv-link.md) and the message has a `url`
  (v6.32): then VIEW CONTENT opens that link. Builds without the patch
  ignore `url`, so **also put the URL in the text** while players are on
  older builds.
- One 10748 answer holds the broadcast messages, the `--news-test` items
  (if set) and the OMP invite popups ("X invited you to race"). Since
  v6.53 they carry **no `rr3://` link** (#918, see below).
- An invite popup is the one exception to "each id pops once": since
  v6.49 (#1072) CC gives it a new id at each game start until the friend
  is in the room (ids `0x40000000`–`0x5fffffff`, below the login-code
  popups at `0x60000000`).

## Using it

1. Write the messages to a JSON file on the box, e.g. `data/rr3-news.json`.
   The example is `tools/rr3-news.example.json`.
2. Start CC with `--news data/rr3-news.json` (in `cc.args`, then
   `systemctl --user restart rr3-cc`). After that, **edits need no
   restart**: CC reads the file again when it changes. A file with a
   mistake is refused whole (the log says why) and the last good one stays.

```json
{"messages": [
  {"id": 1,
   "title": "New PRR version / Nueva version",
   "text": "We fixed important things, please update. Arreglamos cosas importantes, actualiza: site.example.org/getting_started",
   "start": "2026-11-12T00:00Z", "end": "2026-12-12T00:00Z",
   "targets": {"build_below": 56}}
]}
```

| Key | Meaning |
|---|---|
| `id` | 1 to 268435455, unique in the file. The one-time key: change it to show a message again |
| `title`, `text` | The two lines (title needed; at most 500 characters each; the length that fits on screen is not known yet) |
| `url` | Optional (v6.32): the link VIEW CONTENT opens on builds with `rrtv-link@v1`. `http://` or `https://` (phone's browser); no spaces, at most 2000 characters. `rr3://` links are accepted in the file but **sent empty since v6.53**: that road crashes the game (#918) |
| `start`, `end` | Optional window: ISO time (`2026-11-12T00:00Z`; no zone = UTC) or Unix seconds |
| `targets` | Optional; every key given must match. None = everyone |

| Target | Matches |
|---|---|
| `build_below: 56` | Android `PRR bNN-…` with NN below 56; a player with no build label counts as below; iOS labels never |
| `builds`, `not_builds` | Exact labels, e.g. `["PRR b56-stable"]` |
| `members`, `not_members` | Member ids, e.g. `[1000, 1001]` for a test |
| `platform` | `android`, `ios` or `all` |

The build is the one the phone syncs with right now (from the build gate).

## Refused phones (`--news-refused`, v6.07)

Phones the server refuses (a build no longer on the allowlist, or no
passing attestation) normally get nothing, so they can't see "PRR b57 is
out". With **`--news-refused`** (needs `--news`; off by default) such a
sync still gets the popup:

- Only the **`--news` messages that target that phone** (its build,
  platform, member). Not the `--news-test` items, invites or login codes.
- **Nothing else** is answered: no times, saves, mail or assets. The game
  treats every other part of the sync exactly as it does a refusal today.
- **No member is created or changed and nothing is saved.**
- At most **once per phone per 10 minutes**; the rest stay 403. Only a
  sync that carries 10748 (the one at game start) is answered.
- Settings shows the member id (or none for a new player) after it.

Write the message for old builds, e.g. `"targets": {"build_below": 57}`
with "Update to PRR b57: …". Attestation-refused phones on a current build
match only if a message targets them; don't write about attestation in it.

The sync log line ends **`-> 200 news only`** (`… build PRR b55-beta (ua)
denied (news: 3) -> 200 news only`, or `… att none denied … (news: 3) ->
200 news only`). A repeat within 10 minutes logs `(news: answered < 10 min
ago)` and stays 403.

## The game's own "new update" popup (`--update-callout`, v6.12)

The game has its own **"NEW UPDATE AVAILABLE"** popup, and CC can show it
too (#783 option A, [analysis/update-required.md](../analysis/update-required.md)).
It is a different popup from the news one:

- Title **NEW UPDATE AVAILABLE** (the game's), body = **our text**,
  buttons **Update Now** and **Later**. Update Now opens the old store
  page, not our site, so **put the download URL in the text**.
- It answers the game's "new version callout" (subsync 10715), which the
  game sends at main-menu load, at most every 12 h.
- **Once per `version`.** Either button makes the phone remember the
  version and send it back, so CC stops answering it. To show it again,
  raise `version`.
- It can be dismissed and blocks nothing. The game's blocking "Update
  Required" popup (subsync 10790) is **not** used: it would also lock out
  b57 phones (see the note).

Use: write `data/rr3-update-callout.json` (example
`tools/rr3-update-callout.example.json`: version 57, Android builds
below 57) and start CC with `--update-callout data/rr3-update-callout.json`.
The file has one callout: `version` (1..999999), `text` (up to 500
characters), optional `start` / `end`, and `targets` with the same keys
as `--news`. Edits need no restart; a bad file is logged and the last good
one stays. The sync log shows `(update callout 57)` when it was sent and
`(update callout: seen 10057)` for a phone that already has it.
`GET /prr/api/status` has `"update_callout": {"version": 57, "sent": N}`.

It reaches only phones whose syncs are answered (on the allowlist and
attested). Refused phones still need `--news-refused`.

## OMP invites: no link in the popup (v6.53, #918)

**Since v6.53** the invite popup carries no link and its text says "To
join, open site.example.org > Invites and tap Join via Chrome (15 min)".
VIEW CONTENT only closes it on every build. The reason: on b61-stable
(2026-11-25) the v6.32 road below took the link back into RR3, but the
game was paused and resumed within about 0.25 s, lost its graphics
context ("failed to generate vertex buffer ID") and crashed (native
SIGSEGV) about 3 s later. The link comes back only with a lib that hands
`rr3://` to the game directly (`rrtv-link@v2`, designed in #918), and only
for those builds.

**Since v6.64 (#1109)** that is per build: a 10748 from a phone whose
label is `PRR bNN-` with NN ≥ `--rr3-link-build` (default 62; 0 = none)
gets the invite's `rr3://` link in string 2 and the text "Tap VIEW
CONTENT, then CONFIRM, to join (15 min)". Older Android builds keep the
v6.53 text plus "Build b62 or later joins in game."; iPhones get "…
Invites and tap Join (15 min)", no link (since v6.65 only below
`--rr3-link-ios-build`, default 0; at or above it an iPhone is treated
as b62+). A `--news` message's `rr3://`
url follows the same rule (http and https go to every build).
`POPUP_RR3_LINKS` (one global switch) is gone.

**Since v6.67 (#1109)**, a phone at or above `--news-poll-build`
(default 62, `news-poll@v1`) sends 10748 again after each in-game browser
close, and the game then shows the first popup it hasn't shown yet. For
those phones the answer lists room popups, invites and the login code
**before** the `--news` items (since CC v6.91, #1316, the login code is
offered at every 10748 under the same id until it is used or ends), and an invite or room popup offered less
than `--news-poll-hold-s` (120 s) ago keeps its id instead of popping up
again. Older builds keep the old order. Details:
[details/custom-rooms-details.md](details/custom-rooms-details.md) §4.

**Since v7.27 (#1585)**, `--news-poll-ios-build N` does the same for
iPhones: an iPhone on `PRR iNN` with NN at or above N (the iOS port,
`ios/tools/rr3_ios_news_poll.py`) gets the news-poll order and kept ids,
and the site's room Join tells it to close the browser. 0 (the default) =
none: iPhones keep the old order. Set it to the first iOS build that
carries `news-poll@v1`.

v6.32–v6.51, for the record: an invited friend's "X invited you to race" popup carries the invite's
`rr3://MultiplayerInvite/…` link as its `url`. On a build with
`rrtv-link@v1`, VIEW CONTENT hands it to Android, which gives it straight
back to RR3 (the only app for `rr3://`). The game then shows its own
invite popup (CANCEL / CONFIRM), and CONFIRM joins the room. No browser is
involved. The text says "Tap VIEW CONTENT to join, or open
site.example.org > Invites (15 min)": on builds without the patch VIEW
CONTENT only closes the popup and the site's Invites card still works.
Nothing to configure; it needs the friends store (`--friends`) as before.
**Tested 2026-11-25 (b61-stable): the round trip works up to the game, then
the game crashes** (see above).

## Checking

- The sync log line shows `news: 1` when a message was sent.
- `GET /prr/api/status` has `"news": [{"id": 1, "sent": 12}]`: how many
  members were sent each message since CC started. CC can't see whether
  the popup actually showed.

## Status

`--update-callout`: CC v6.12, test `tools/tests/rr3_cc_callout_test.py`.
Not deployed, not tested in game (#783). Open: when exactly the game lets
the popup show (a front-end state check, not traced).

`url` and invite links: CC v6.32, in `tools/tests/rr3_cc_news_test.py`.
Not deployed, not tested in game (#918, #888; tests in #259).

`--news-refused`: CC v6.07, test `tools/tests/rr3_cc_news_refused_test.py`.
Not deployed, not tested in game (#762).


CC v5.85 with a test (`tools/tests/rr3_cc_news_test.py`). Not deployed,
not tested in game. First test: members 1000 and 910001 only (#259).
Open questions: is 10748 sent at every start? How long can the text be?
Does a player who never reaches the main menu get the popup later?

Details: [details/news-broadcast-details.md](details/news-broadcast-details.md).
