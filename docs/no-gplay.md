# No Google Play buttons (Settings Sign in, tutorial prompt)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #348. Tool: `tools/rr3_no_gplay.py` (v5, #743). Details:
[details/no-gplay-details.md](details/no-gplay-details.md).
Research: [analysis/google-play-games.md](../analysis/google-play-games.md) §4–§6.

**Status:** v1 written 2026-11-06, emulator check
(`tools/tests/rr3_no_gplay_test.py`). **Not tested in game** (#259). Planned
for b52 alpha. **v2** (2026-11-09, #464): part `fblogout` is no longer
applied by default; the Facebook Logout button becomes the website button
of `rr3_prr_login.py` v2 ([prr-login.md](prr-login.md)). Part `ui` is
unchanged. **v3** (2026-11-11, #627): new part `keep`, in the default
(`ui,keep`): earned achievements are no longer awarded again. **v4**
(2026-11-12, #464): new part `fblogin`, in the default (`ui,keep,fblogin`):
a player not connected to our server no longer sees EA's Facebook Login
button and "Get N free" banner in Settings. v3 and v4 planned for
b56-stable; not tested in game. **v5** (2026-11-18, #743): new part
`update`, in the default (`ui,keep,fblogin,update`): the green Settings
button comes back as **CHECK FOR UPDATES** for the in-game updater. It
needs `update-link@v1` in the same lib. Emulator check; not tested in
game.

## What it does

Nothing in the game connects to Google Play any more; only our account in
the Facebook slot counts as logged in ([prr-social.md](prr-social.md)).
This patch removes the buttons that still pointed elsewhere:

- part `ui`: the game's "Google Play enabled" switch always reads off. The
  green Google Play Games **Sign in** button in Settings goes, and so does
  the Google Play button on the tutorial's login screen (first launch), the
  Google Play part of the social log-in pop-up and of the achievements
  screen.
- part `keep` (v3): achievements you have earned stay earned. The game
  forgot them, and showed the "Achievement Unlocked" pop-ups again, each
  time the account in its Facebook slot changed: a new member id (secret
  reset, restore, member move), a new username, or a logout at start
  ([analysis/google-play-games.md](../analysis/google-play-games.md) §3.3,
  #627).
- part `fblogin` (v4): while the game has no member on our server (not
  connected yet, so our account isn't in the Facebook slot), Settings
  showed EA's Facebook **Login** button with its logo (label "Login",
  "Inicio de sesión", …) and the green "Get N free" banner. Both stay
  hidden now; the row is empty until the player is connected, then shows
  our blue PRR Friends / Login button as before. A Spanish b55-stable
  player reported it (#464); every language behaved the same.
- part `update` (v5, #743): the green Google Play button in Settings comes
  back, still green with its logo, as **CHECK FOR UPDATES**. Google Play
  stays off: the switch `ui` sets is not touched, the button's old
  sign-in pop-up is gone, Sign out stays hidden, and nothing asks Play
  Games any more.
  - **Where:** the row centres its visible buttons, so the blue PRR
    Friends / Login button moves to the left and CHECK FOR UPDATES sits
    on its right.
  - **Tap:** opens `https://site.example.org/update` through
    `update-link`'s routine. With the in-game updater
    (updater-dex.md, v2) that starts its update check;
    without it, the browser opens the update page.
  - **Needs `update-link@v1`** ([update-link.md](update-link.md)) in the
    same lib: run `rr3_update_link.py` first. `patch` refuses otherwise.
  - Research: [analysis/check-updates-button.md](../analysis/check-updates-button.md).
- part `fblogout` (v1 only, not in v2's, v3's, v4's or v5's default): the Facebook **Logout**
  button in Settings goes. Everyone
  is logged in through our account; Logout only logged out until the next
  start.

Nothing else changes: the game's "logged in?" checks already pass through
our Facebook slot, so no "please log in" pop-up comes back.

Not changed: Google's own start-up in Java (the Play Games SDK and its
silent sign-in, `classes2.dex`). If the fresh-install prompt is the SDK's
own sign-in and not the tutorial screen, that needs the dex follow-up
(`gplay-dex@v1`, #348).

## Use

```sh
python3 tools/rr3_no_gplay.py check LIB
python3 tools/rr3_update_link.py patch IN step.so         # first: update-link@v1 (part update needs it)
python3 tools/rr3_no_gplay.py patch step.so OUT            # v5: parts ui, keep, fblogin, update
python3 tools/rr3_no_gplay.py patch IN OUT --version 4     # v4: parts ui, keep, fblogin
python3 tools/rr3_no_gplay.py patch IN OUT --version 3     # v3: parts ui, keep
python3 tools/rr3_no_gplay.py patch IN OUT --version 2     # v2: part ui
python3 tools/rr3_no_gplay.py patch IN OUT --version 1     # v1: ui + fblogout
python3 tools/rr3_no_gplay.py patch IN OUT --restore --parts fblogout   # v1 lib -> v2
python3 tools/rr3_no_gplay.py patch IN OUT --restore       # develified back
```

`rr3_build.py patches` shows it as `no-gplay=ui+keep+fblogin+update` (v5),
`no-gplay=ui+keep+fblogin` (v4),
`no-gplay=ui+keep` (v3),
`no-gplay=ui` (v2) or `no-gplay=ui+fblogout` (v1). Works on its own
or with every other patch tool (no shared addresses,
`tables/lib-patch-sites.csv`). Part `update` uses 196 bytes of the
benchmark-filler cave (0xfed700..0xfed7c4, requires nothing) and needs
`update-link@v1`; the others use no cave.

## Test in game

- Settings shows no green Sign in button. With v1 (`fblogout`) no
  Facebook Logout either; with v2 and `rr3_prr_login.py` v2 that button
  is the blue **PRR Friends / Login**.
- First launch (new install; back up the save first) shows no Google Play
  prompt.
- The achievements screen still opens.
- Part `keep`: earned achievements stay earned after a restart, after a
  username change and after a secret reset; no repeat "Achievement
  Unlocked" pop-up. Achievements wiped before this build come back once
  more (the list was already empty), then stay.
- No "please log in" pop-up comes back (TT leaderboards, OMP, Race Teams,
  LTS/TTC).
- Part `update`: Settings shows the blue **PRR Friends / Login** on the
  left and a green **CHECK FOR UPDATES** on the right, centred, with no
  gap. The text fits the button. A tap starts the in-game update check
  (with the updater) or opens site.example.org/update (without). No
  Google Play prompt appears, here or anywhere else. In a race (Settings
  from the pause menu) neither button shows.
- Part `fblogin`: a phone not connected to our server (no member yet; for
  a test, start with no network) shows **no** Facebook Login button and
  no "Get N free" banner in Settings, and no gap in the row. Once
  connected, the blue PRR Friends / Login button shows as before.
