# Leaderboards open on Global, not Friends (summary)

When a player has PRR friends, the event leaderboards open on the
**Friends** tab. This library patch makes them open on **Global** (the
first tab) instead. Friends and Group are still one tap away. Written
2026-11-10 (issue #609). Not tested in game yet. Detailed version:
[details/leaderboard-tab-details.md](details/leaderboard-tab-details.md) (every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Why it opened on Friends: the game asks for the Friends tab and keeps it
whenever the player's friends list is not empty. Since `prr-social` v2 and
our server's friends answer (10472), players with PRR friends have a list,
so they landed on Friends. It is not the logged-in state, and this patch
doesn't change it.

What changes for the player:

- The leaderboard opens on Global on the event screen (Time Trial, WTT/TTC,
  LTS), on the Hyundai event screen and after a race.
- Tapping Friends or Group works as before. The game doesn't remember the
  last tab: each new leaderboard opens on Global again.
- Online multiplayer and Race Teams leaderboards already opened on Global;
  no change there.
- Nothing else that depends on being logged in changes (the friends list,
  the Settings PRR button, Race Teams).

## Steps

1. Patch a library (develified or already patched):
   ```sh
   python3 tools/rr3_lb_tab.py patch IN libRealRacing3.so
   python3 tools/rr3_lb_tab.py check libRealRacing3.so
   ```
2. Put it in the APK and install: [installing.md](installing.md).

---

Detailed version: [details/leaderboard-tab-details.md](details/leaderboard-tab-details.md). Every detailed doc is in
[`details/`](details/).
