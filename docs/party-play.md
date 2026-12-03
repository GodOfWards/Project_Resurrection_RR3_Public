# Party Play (summary)

Research only: **no Project Resurrection patch for Party Play exists
yet, and nothing here is tested in game** (review 2026-11-08, #126). The
debug menu's Party Play category is in every alpha build: b51 has the full
menu and b52 the limited one (`trim` v5). Party Play is RR3's local multiplayer: one phone or TV, the screen
split 2 to 4 ways, each player on their own game controller, with optional
AI opponents. Detailed version:
[details/party-play-details.md](details/party-play-details.md) (every detailed doc is in [`details/`](details/)).
Issue: [#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Scope

We keep Party Play as the game made it: one screen, game controllers. Two
phones racing each other on their own screens is not Party Play; that is
online multiplayer
([#86](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/86)).
The Apple TV "Party Play (Wi-Fi)" let iPhones join, but only as controllers.
The race still ran on the TV.

## Findings

- The game counts players as **forced number if set, else connected
  controllers**. With fewer than 2 it shows "Connect another controller to
  begin Party Play".
- EA's **debug menu** ([debug-menu.md](debug-menu.md)) already has a
  **Party Play** category that sets that forced number: Force 1/2/3/4
  Players, Force Zero Players (back to real controllers), Force Num Players,
  Force Max Players, Force AI Drivers, Enable AI Opponents, AI Opponent
  Count.
- The community **`Party_Play.apk`** changes only 4 bytes of the lib: the
  main menu's Community icon (the group of people) opens the Party Play
  screen instead of the Community screen. It doesn't change the controller
  check. [RR3_PartyPlay_Patch_Documentation.md](RR3_PartyPlay_Patch_Documentation.md)
  (PR #240) documents the same 4 bytes as a Ghidra hand-patch. It is
  **superseded** because the entry point is now a button on the Community
  screen (see Entry point below), and it has no tool, so no build has it.
- The main menu also has an element that appears when 2 or more players are
  counted, probably the game's own Party Play button.

## Try it (no new build needed)

On b51 (full debug menu) or b52 (limited menu, `trim` v5, which keeps the
Party Play category). Not b50: it can no longer sync.

1. Open the debug menu (three quick taps in any screen corner, for example
   right of the envelope icon).
2. Pick **Party Play › Force 2 Players** and close the menu.
3. Check whether a Party Play button appears on the main menu. With one or
   two controllers connected, see whether a split-screen race starts and who
   controls which car.

Report the result on
[#126](https://github.com/GodOfWards/Project-Real-Resurrection-RR3/issues/126).
**Pick Force Zero Players** to go back to normal (the forced number is
probably also lost when the game restarts).

## Entry point

**The PARTY PLAY button on the Community screen** (Tom, 2026-11-09): the
second Facebook button (Invite Facebook Friends) opens the Party Play
screen, with `rr3_community.py` v2 ([community-screen.md](community-screen.md);
in no build yet, untested in game). The Instagram button became Join our
Discord instead (#145). The Community icon approach (`Party_Play.apk`, PR
#240) is not used. A race still needs two controllers or Force 2 Players
(above). Other open questions are in the detailed doc and the issue.
