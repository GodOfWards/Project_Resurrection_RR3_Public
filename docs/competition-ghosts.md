# Weekly Time Trial ghosts: Watch Replay for WTT and TTC (summary)

On a Weekly Time Trial (WTT) or another Time Trial Competition (TTC), the
leaderboard offers **Watch Replay**, but the replay never loads: the game
keeps the ghost of a competition run on the phone and never uploads it, so
the server has nothing to send. This library patch makes a competition
finish upload its ghost right away, the same way a normal Time Trial does.
Written 2026-11-06 (issue #392). Not tested in game yet. Detailed version:
[details/competition-ghosts-details.md](details/competition-ghosts-details.md) (every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

What changes for the player:

- After a WTT or TTC run, the ghost is uploaded like any Time Trial ghost.
  Other players can then play it with **Watch Replay** on the leaderboard.
- WTT results and rewards don't change: the time is still sent the same way.
- Server side, nothing is needed: our server (`rr3_cc_server.py`) already
  stores and serves the ghost of any event, with the same checks as a
  normal Time Trial ghost.

## Steps

1. Easiest: use the ready-made combined build, see
   [patched-library.md](patched-library.md).
2. Or patch a library yourself (develified or already patched):
   ```sh
   python3 tools/rr3_comp_ghost.py patch IN libRealRacing3.so
   python3 tools/rr3_comp_ghost.py check libRealRacing3.so
   ```
3. Put it in the APK and install: [installing.md](installing.md).

---

Detailed version: [details/competition-ghosts-details.md](details/competition-ghosts-details.md). Every detailed doc is in
[`details/`](details/).
