# Website login from the game's menus (summary)

Two buttons open the Project Resurrection website already logged
in, with no password to type (v3; v1 has the debug menu entry only; v2
also had a Community button, now Reddit, see
[community-screen.md](community-screen.md)):

| Where | Button | Opens in |
|---|---|---|
| Settings, bottom row | the old Facebook **Logout** button, now **PRR Friends / Login** (blue, no Facebook logo) | the in-game browser |
| Debug menu | **Web Browser › PRR Website / Friends, Login** | the in-game browser |

The debug menu entry stays until the Settings button has passed a test in
game (#464); a later version removes it. The entry is the old
**Web Browser › F1 Signup / Internal Browser**, renamed **PRR Website /
Friends, Login**. Each tap makes a fresh one-minute login code from the
phone's secret (`files/doc/prr_secret.dat`, made by
[prr-secret.md](prr-secret.md)) and opens
`https://rr3-upload.example.org/prr/login?v=1&m=<member>&c=<code>`. The
server (`tools/rr3_cc_server.py` v5.16 or later) checks the code, logs the player
in and shows the friends site. Detailed version:
[details/prr-login-details.md](details/prr-login-details.md).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1). The tool checks the bytes it changes and refuses a
> library where they don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** version 5 written 2026-11-26 for b62 (#1109): v4 plus
`login_rooms`, which the OMP screen's ROOMS tab (`rr3_omp_leaguecard.py`
v8) calls to open the site logged in and go on to the Rooms card
(`&next=rooms`). The debug entry and the Settings button are unchanged.
**v5 not tested in game.** Version 4 written 2026-11-13 (the project's name change): v3
with the in-game browser's title **Project Resurrection** (was "Project
Real Resurrection"); only the title and its length change in the code, no
address moves. **v4 not tested in game.** Version 3 written 2026-11-09 (#145): v2 without the Community
button, which `rr3_community.py` makes Real Racing 3 on Reddit. Version 2
(2026-11-09, Settings and Community buttons, issue #464) is in b53. Emulator check (`tools/tests/rr3_prr_login_test.py`, which
runs the game's own HMAC code). **v2 and v3 not tested in game.** Version 1 (debug
menu entry only, 2026-10-28, #220 part 2, plan #163) **works in game** (b48,
Tom, 2026-11-03, #163/#259: site login passed for members 1000 and 1001;
regression on b50 passed).

## Using it

1. Start the game and let it talk to the server once (the member id comes
   with the first reply).
2. Tap one of the buttons above:
   - **Settings › PRR Friends / Login** or the debug menu entry: the
     website opens in the in-game browser, titled "Project
     Resurrection", logged in. The login lasts until the game is restarted
     (the in-game browser forgets its storage then) and at most 12 hours;
     tap again for a new one. From CC v5.96 a CC restart no longer ends it.
   - v2 only, **Community › PRR Website (browser)**: the website opens
     in the phone's own browser, logged in.

The Settings button shows only while the game counts Facebook as logged in
(always with [prr-social.md](prr-social.md)) and not when Settings is
opened from a race (the game hides the whole row there). `rr3_no_gplay.py`
v1 hid this button (part `fblogout`); use `rr3_no_gplay.py` v2
([no-gplay.md](no-gplay.md)). The button texts are English in every
language.

The site can't be shown inside another page: every `/prr/` answer says
`frame-ancestors 'none'` and `X-Frame-Options: DENY` (CC v5.44 and Caddy,
#359). The in-game browser opens it as a page of its own, so the login is
not affected; other sites link to it ([prr3-site.md](prr3-site.md)).

A button does nothing when:

- the game has had no server reply yet this run (member id 1);
- there is no secret file, or it is not 32 bytes (needs
  `rr3_prr_secret.py` in the lib);
- the server refuses the code: the site then shows its login failed page
  (wrong phone clock by more than a minute, an unknown member, or a
  secret the server doesn't have, see [prr-secret.md](prr-secret.md)).
- **you tap twice within the same minute:** both taps carry the same
  code, which the server takes only once. From v5.17 the second tap still
  shows the site if you are logged in, and counts no failed try; v5.16
  shows the failed page and counts a failed try toward the lock. Wait for
  the next minute.

A limited debug menu (`rr3_debug_menu.py --limited`) shows the entry from
its filter v2 on (`trim@v2`, prefix "Web Browser|PRR", #225); v1 hides it.

## Login outside the game: member id + one-time code (#345 B)

On a PC or the phone's own browser, with no lib patch and no
`prr_secret.dat` (CC `rr3_cc_server.py` v5.96, server and site only,
**not tested in game**):

1. Open `site.example.org` (the public site's **Log in** button leads
   there), tab **Friends**. Type your **member ID** and tap **Request
   code**. The page always answers "If this member exists, a code is
   waiting for the next game start".
2. **Close and reopen Real Racing 3.** At the main menu a popup shows
   `PRR login code: XXXX-XXXX` and your member ID. The game fetches news
   only at start (b62 and later also when its browser closes), so a
   running game doesn't get it. **No popup?** Close and reopen the game
   again: until the code is used or ends, every news fetch offers it
   (CC v6.91, #1316). Saw it but lost it? Tap **Request code** again: the
   same code pops up once more (it counts as one of your 3 requests).
3. Type the code under **Code** and tap **Log in**. The login lasts **30
   days**; **Log out everywhere** (Friends) ends it and every other login of
   yours.

Rules: the code is random, works **once**, for **15 minutes** from the
request. The popup shows once for each request (CC v6.91: it's offered
again at every news fetch until it is used or ends, under the same popup
id, which the game doesn't show twice). One pending code per member, at most 3
requests per member a day and 5 per address an hour. 5 wrong codes from
one address lock it for 15 minutes; 5 wrong tries at a member's code (from
any addresses) throw that code away, and the player just asks again. A CC
restart drops pending codes, not logins.

**Your member ID** is shown on the site once you are logged in (also after
the in-game login) and in every login-code popup. A player who has never
logged in has no other place to see it yet.

Anyone who knows a member id can make that player's game show a code popup
(at most 3 a day), but never sees the code. Only type the code on
`site.example.org`. Details: [§3b](details/prr-login-details.md#3b-login-code-outside-the-game-345-b).

## Patching

```
python3 tools/rr3_prr_login.py check  libRealRacing3.so
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so --version 4   # v5 without login_rooms
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so --version 3   # v4 with the old title
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so --version 2   # + Community Get Support (b53)
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so --version 1   # debug entry only
python3 tools/rr3_prr_login.py patch  out.so back.so --restore
python3 tools/rr3_prr_login.py url    prr_secret.dat MEMBER [UNIX_TIME] [--rooms]
python3 tools/rr3_prr_login.py patch  libRealRacing3.so out.so --url-base https://rr3.example.org
```

`rr3_build.py patches` shows `prr-login@v5` (v4: `prr-login@v4`, v3: `prr-login@v3`, v2:
`prr-login@v2`, v1: `prr-login`). A lib patched with v1 to v4 is
upgraded by running `patch` on it again. v1, v3, v4 and v5 leave Community › Get Support to
`rr3_community.py` (and take back v2's bytes there); `--version 2`
refuses a lib with `rr3_community.py`.

`url` prints the address the game would open, for a test. Patch the lib
with `rr3_prr_secret.py` too: this tool only reads the secret file. The
site address is `https://rr3-upload.example.org` by default; `--url-base`
(#1354, on `patch` and `url`, any version) sets another one: http(s), at
most 30 characters, no `%`, `{`, `}`, `?` or `#` (#1358), no trailing
`/`. A plain http base warns: the login opens in the in-game WebView,
which the network config v2 most likely keeps to https (not verified in
game). `rr3_build.py patches` lists another base as `prr-login@v5 url=BASE` (#1358). It must fit the format slot
before the title, which can't move, so 30 (the default's length) is the
limit. The default output is unchanged, so the versions stay the same;
`check` shows the base. [repoint.md](repoint.md) sets it with the other
hosts; bytes in [details/repoint-details.md](details/repoint-details.md).

## Test in game (v5; v2 in b53)

- v5: OMP screen › ROOMS opens the site logged in, on the Rooms card
  (needs `omp-leaguecard@v8` and CC's `next=rooms`). Without a member id
  yet or without `prr_secret.dat`, the public Rooms page opens instead.

- v4: the in-game browser's title bar reads **Project Resurrection** (v1
  to v3: Project Resurrection), from both buttons.

- Settings: the bottom row shows one blue button **PRR Friends / Login**
  without the Facebook logo, and no gap around it. Tapping it opens the
  site logged in (in-game browser). Note whether the "Get 5 Free" gold
  Facebook banner shows above it.
- v2 only: Community's old Get Support button reads **PRR Website
  (browser)** and opens the site logged in in the phone's browser. With v3
  and `rr3_community.py` it is Real Racing 3 on Reddit
  ([community-screen.md](community-screen.md)).
- The debug menu entry still works.
- Settings opened from a race: the row is hidden (expected).
