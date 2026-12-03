# Community screen: our links (summary)

The Community screen (main menu, the group-of-people icon) has seven
buttons that all pointed at EA. `tools/rr3_community.py` turns them into
Project Resurrection links. Detailed version:
[details/community-screen-details.md](details/community-screen-details.md) (every detailed doc is in [`details/`](details/)).
Issue: [#145](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/145).
Research note: [analysis/community-screen.md](../analysis/community-screen.md).

**Status:** `rr3_community.py` **v2** written 2026-11-09 (Tom: the second
Facebook button opens Party Play, #145/#126); in no build yet. **v1** (the
links and labels, Invite hidden) is in **b54-stable**. Emulator check for
both (`tools/tests/rr3_community_test.py`, which runs the game's whole
click handler). **Neither is tested in game.**

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1). The tool checks the bytes it changes and refuses a library
> where they don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## The buttons (decided by Tom, 2026-11-09)

Every link opens in the **phone's browser**, not logged in, after the
game's own connection check (offline: the game's "connection error"
pop-up, nothing opens).

| Button on the screen | Label | Opens | Logo above it |
|---|---|---|---|
| top left (Facebook) | **JOIN THE FACEBOOK COMMUNITY** | `https://www.facebook.com/share/g/1KJpECnfwj/` | Facebook (unchanged) |
| under it (Invite Facebook Friends) | v2: **PARTY PLAY** (v1: hidden) | the Party Play screen (below) | none |
| top right (Get Support) | **REAL RACING 3 ON REDDIT** | `https://www.reddit.com/r/RealRacing3/` | none (EA Help logo hidden) |
| Twitter | unchanged | `https://x.com/RR3PR3official` | Twitter (unchanged) |
| YouTube | unchanged | `https://www.youtube.com/@ProjectRessurection-3` | YouTube (unchanged) |
| Instagram | **JOIN OUR DISCORD** | `https://discord.gg/project-resurrection-official-server-1482888689854971997` | Instagram (Discord logo left for later, below) |
| R3 Website | **VISIT THE PRR WEBSITE** | `https://site.example.org/` | Project Resurrection (game data, unchanged) |

- The texts are English in every language (the layout shows them in
  capitals).
- The YouTube address is spelled as the channel's handle is
  (`ProjectRessurection`).
- The screen has fixed positions: with v1 the hidden Invite button leaves
  an empty space under the Facebook button; v2 fills it with Party Play.
- The links are fixed in the lib. The server-variable route (the game's
  `Community...Link` variables, request 10712) would have needed the full
  list of every server variable first (details §3); it is not used.

## Party Play button (v2)

The second Facebook button (Invite Facebook Friends, widget 0x4e3d) is
shown again as **PARTY PLAY** (Tom, 2026-11-09). A tap opens the game's
Party Play screen with the same call the community `Party_Play.apk` makes
from the main menu ([party-play.md](party-play.md)). It needs no internet,
so there is no connection check.

- The screen opens with any number of controllers. A race needs **two
  game controllers**, or the debug menu's **Party Play › Force 2 Players**
  (b51's full menu, or `trim` v5/v6). With fewer it shows "Connect another
  controller to begin Party Play".
- Whether a Party Play race starts, who drives which car, and whether Back
  returns to the Community screen are **untested** (#126).

v1 hid this button and kept it free (b54-stable).

## Get Support was the PRR website

`rr3_prr_login.py` v2 (b53) made Get Support open the PRR website, logged
in. With this tool that button is Reddit: use **`rr3_prr_login.py` v3**,
which is v2 without the Community button. The logged-in website stays on
Settings › PRR Friends / Login and the debug menu entry
([prr-login.md](prr-login.md)). `rr3_community.py` refuses a lib that
still has prr-login v2 and says what to run.

## Discord logo (left for later)

Tom (2026-11-09): the Instagram logo stays for now; the Discord logo is
for later. What it takes (found 2026-11-09, details §5): the logo is a
sprite of the game's social atlas, not a file of its own, so it means
redrawing one rectangle of that atlas's sheet in each of its three GUI
resolutions and serving the sheets through our asset update. No lib
change, and the same sheets work on every GPU.

## Patching

```
python3 tools/rr3_prr_login.py patch  libRealRacing3.so a.so          # v3, if prr-login is used
python3 tools/rr3_community.py check  a.so
python3 tools/rr3_community.py patch  a.so out.so                     # v2
python3 tools/rr3_community.py patch  a.so out.so --version 1         # v1 (b54-stable)
python3 tools/rr3_community.py patch  out.so back.so --restore
```

`rr3_build.py patches` shows `community@v2` (v1: `community`). A lib with
v1 is upgraded by running `patch` on it again. Everything is written in place
inside the Community screen's own code; no code cave.

**Another website URL** (#1354, for your own servers): `patch IN OUT
--site-url URL` changes the PRR website button only, http(s), at most 27
characters (the case's 28-byte slot); `check` shows it. The other links
stay ours. The default output is unchanged, so the versions stay the same;
another URL is listed as `community@v2 url=URL` (#1358).
[repoint.md](repoint.md) sets it with the other hosts; bytes in
[details/repoint-details.md](details/repoint-details.md).

## Test in game (v1)

- Labels: JOIN THE FACEBOOK COMMUNITY, REAL RACING 3 ON REDDIT, JOIN OUR
  DISCORD, VISIT THE PRR WEBSITE; Twitter and YouTube unchanged; Invite
  Facebook Friends and the EA Help logo gone.
- Each of the six buttons opens its address in the phone's browser (or the
  Discord / Reddit / YouTube / X / Facebook app, if the phone sends it
  there).
- In airplane mode a tap shows the connection error and opens nothing.
- Settings › PRR Friends / Login still opens the site logged in (prr-login
  v3).

## Test in game (v2)

- Everything of v1, except: under JOIN THE FACEBOOK COMMUNITY a **PARTY
  PLAY** button (no logo).
- Tap it: the Party Play screen opens (also in airplane mode). With one
  controller it asks for another; with two (or Force 2 Players) start a
  race. Note what happens, and whether Back returns to the Community
  screen.
