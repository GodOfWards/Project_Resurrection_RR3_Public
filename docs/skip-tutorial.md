# Skip the tutorials (new players start in the career)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #429. Tool: `tools/rr3_skip_tutorial.py` (v1). Details:
[details/skip-tutorial-details.md](details/skip-tutorial-details.md).
Research: [analysis/tutorial.md](../analysis/tutorial.md).

**Status:** v1 written 2026-11-07, emulator check
(`tools/tests/rr3_skip_tutorial_test.py`). **Tested in game 2026-11-07/08
by Tom** on a fresh install (A32, member 1001, data cleared first), with an
untracked test lib (b52 + `trim@v6` + `skip-tutorial`, lib md5
`d96a13e7…`, tag still `PRR b52-alpha`, no `builds.csv` row at Tom's
request). Passed:

- no tutorial: no Startup Race, no Road to Formula 1, no Rookie
  Championship onboarding; the game opens on the main menu;
- the Nissan Silvia S15 is in the garage, and so is the Road to Formula 1's
  F1 car, **owned** (not a loan);
- R$ and gold are the normal new-player amounts (no developer money);
- first sync answered (same member id as before the data clear), PRR
  Website login and the username popup work. Clearing data makes a new PRR
  secret, so the login needed a secret reset first (#423); that is not
  caused by this patch;
- some tutorial popups (bubble tips) still show; Tom: fine, UI only.

- an existing save, restored after the update, is unchanged (2026-11-08).

All checks passed; #429 closed.
Decision (Tom, 2026-11-07, #429): v1, starter car Nissan Silvia S15.

## What it does

A new player no longer plays the tutorial: the Startup Race at Laguna Seca,
the Road to Formula 1 (three F1 tasks at Yas Marina) and the Rookie
Championship onboarding (Road/Motorsport choice, login screen, onboarding
popups). At the first start the game goes straight to the main menu, with:

- the tutorial marked done, so Seasons and the career are open;
- the **Nissan Silvia S15** in the garage (only if the garage is empty);
- the service and upgrade tips marked as seen.

This is EA's own skip routine, left in the game but switched off. The patch
switches it on and removes a developer money grant it also made (millions
of R$). No money is given.

Players with a save (tutorial done or started) are not affected: the game
only asks for a player whose tutorial state is 0.

The Rookie Induction series stay in the career and can still be raced for
their cars. What a skipping player does not get: the loan-car event of the
onboarding, the onboarding Time Trial gold, and the tutorial-complete feat.
Some other tutorial tips still show once (seen in game; accepted as UI only).

## Use

```sh
python3 tools/rr3_skip_tutorial.py check LIB
python3 tools/rr3_skip_tutorial.py patch IN OUT
python3 tools/rr3_skip_tutorial.py patch IN OUT --restore   # develified back
```

`rr3_build.py patches` shows it as `skip-tutorial`. Works on its own or with
every other patch tool (no shared addresses, `tables/lib-patch-sites.csv`;
no code cave).

## Test in game

Back up `Android/data/com.ea.games.r3_row/files/` first.

- New install (no save): no tutorial race and no Road to Formula 1; the game
  opens on the main menu and the career is open. Note whether a Road to
  Formula 1 card still shows, and as what.
- The garage holds the Nissan Silvia S15; R$ and gold are the new-player
  amounts (no millions).
- The first server sync works (leaderboards, username, PRR login).
- An existing save starts as before: same cars, money and progress.
