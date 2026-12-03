# OMP slipstream switched on by the server (summary)

In online multiplayer (OMP) slipstream is off: the game only takes it from
`onlinemp.dat` (`enable_slipstreaming`, 0 in ours), one setting for every
OMP race. This library patch lets the server turn slipstream on **per
match**, for the NASCAR league only (Tom, 2026-11-30, #1254). Without the
server's switch nothing changes. v1 written 2026-11-30; not in a build,
not tested in game. Research:
[../analysis/omp-nascar-mode.md](../analysis/omp-nascar-mode.md). Detailed
version: [details/omp-slipstream-details.md](details/omp-slipstream-details.md).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

What changes for the player:

- **Slipstream in OMP races the server marks for it**: a car right behind
  another gains speed, as in career races. The game asks "is slipstream
  on?" every frame; the patch answers yes when the match's start message
  (StartMatch, field 6) has bit 1 set.
- **Only with contact.** Bit 0 of the same value is car contact
  (`omp-contact@v2`), and phones with that patch read any non-zero value
  as contact. So the server sends slipstream (3) only together with
  contact (1).
- **Which slipstream:** OMP uses the game's normal car slipstream numbers
  (`TWEAKABLE_CAR_SLIPSTREAMING_*`), not the offline NASCAR mode's
  (inferred from the code; not checked in game).
- Every other OMP race, Race Selector P2P and LAN: unchanged.
- A phone without the patch in a slipstream match drives without
  slipstream (and with contact, if it has `omp-contact@v2`).

## How to apply

```
python3 tools/rr3_omp_slipstream.py check libRealRacing3.so
python3 tools/rr3_omp_slipstream.py patch libRealRacing3.so libRealRacing3.patched.so
python3 tools/rr3_omp_slipstream.py patch libRealRacing3.patched.so back.so --restore
```

The input may be gzipped. Emulator check:
`python3 tools/tests/rr3_omp_slipstream_test.py` (needs unicorn).

## Server side

CC v6.82 (#1254): the OMP schedule's `slipstream_groups` (car-group
patterns, like `contact_groups`) and `--omp-slipstream-build` (the first
build with this patch; 0 = none). A room whose group matches, with
contact on and every starter on that build or later, gets field 6 = 3.
