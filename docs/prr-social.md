# Our account in the Facebook slot (summary)

Real Racing 3 asks "is the player logged in to a social network?" in 71
places: Race Teams, the leaderboard Friends tab, LTS / Time Trial
Challenge, online multiplayer, the cloud save toaster and more. Facebook
is gone, so the answer was always no. This patch puts a Project
Resurrection user in the game's Facebook slot, so the answer is **yes**,
and the friends list comes from our server instead of Facebook. Detailed
version: [details/prr-social-details.md](details/prr-social-details.md).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1). The tool checks the bytes it changes and refuses a
> library where they don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** version 1 written 2026-10-28 (issue #220 part 3, plan #163
option B). Emulator check (`tools/tests/rr3_prr_social_test.py`).
**Tested in game** (b48, Tom, 2026-11-03, #163): the game counts as logged
in (Settings › Facebook shows Logout) and nothing that needs it broke.
**Not working yet:** no friends show in game (the server does send them,
10556), "N friends own this car" says 0, avatars are the default "Guest"
picture. The Logout button does log out until the next game start
(harmless). Why (research 2026-11-06, #278,
[analysis/social-login.md §9](../analysis/social-login.md)): the friends
screens and the car count read friend *details* that come only from
request 10472, which the phone sends only when it has social friend ids;
with this patch it has none, and the server doesn't answer 10472 yet.
**Version 2** (2026-11-06, #278, untested in game) adds that branch:
the phone now sends 10472 with no Facebook ids, and the server
(`rr3_cc_server.py` v5.53) answers it with your PRR friends.
**Version 3** (2026-11-06, #403, untested in game) puts the strings in
the right slots: the setter takes id, name, token (its log's first `%s`
is the network name), so v1/v2 set id `prr`, name `prr:<member id>` and
your username as the token; v3 sets id `prr:<member id>` and name = your
username, as intended.

## What changes for the player

- From the first server reply of each game start, the game counts as
  logged in to Facebook as `prr:<member id>`, named with your leaderboard
  username (`rr3_username.py`; no name without one). Nothing is sent to
  Facebook.
  **Corrected (2026-11-06, #403):** v1 and v2 pass the strings shifted
  by one. The game is logged in, but your own name in the profile,
  garage, car rewards and OMP should read `prr:<member id>`, not your
  username (not seen in game yet). v3 fixes it
  ([analysis/social-login.md §10](../analysis/social-login.md)).
- Your friends are the ones you add on the PRR website
  ([prr-login.md](prr-login.md)). The game asks our server for them
  (request 10556) and shows their Time Trial results (10419); our server
  (`rr3_cc_server.py` v5.16+) answers both. New friends show after the
  next game start.
- v2 with server v5.53: **failed** (b52, 2026-11-06): friends show in the
  TSM side menu, but the compare screen shows 0s and no cars: v5.53 read
  27 stats where the phone sends 26 and refused the request. Fixed in
  server v5.54 (live 2026-11-06 ~22:09 box time; not tested yet).
- v2 with server v5.53: the friends screens and "N friends own this car"
  use your PRR friends. A friend shows stats and cars once their own game
  has sent them (at most every 10 minutes from the event map); before
  that, only the name. What we can't fill: avatars (default picture),
  Race Team tags, Game Center / Google Play ids.
- Facebook buttons that are left as they are (post to feed, post a photo,
  invite a friend) do nothing useful; avatars and Facebook's permission
  check fail quietly.
- The Settings › Facebook **Logout** button logs out until the next game
  start (the patch only stops the automatic log-out); nothing breaks.
  `rr3_no_gplay.py` part `fblogout` hides that button
  ([no-gplay.md](no-gplay.md), #348).

## Patching

```
python3 tools/rr3_prr_social.py check  libRealRacing3.so
python3 tools/rr3_prr_social.py patch  libRealRacing3.so out.so
python3 tools/rr3_prr_social.py patch  out.so back.so --restore
python3 tools/rr3_prr_social.py patch  libRealRacing3.so v1.so --version 1   # without the 10472 branch
```

Works on the develified lib alone. The username comes from
`rr3_username.py`'s file at run time; the friends need the PRR server
(v5.16 or later) and, to add friends, `rr3_prr_secret.py` and
`rr3_prr_login.py` for the website login. It writes in its own slice of
the code cave at 0x1583704 and six places elsewhere, which no
other tool uses (`tools/rr3_patch_sites.py check`).

Which of the 71 features then works, and how each one looks without
Facebook behind it, is what the first test build will show.
