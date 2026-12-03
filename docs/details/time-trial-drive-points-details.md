# Time Trial: no drive point ("energy") cost (detailed)

Every change the patch makes and the game code around it. Summary:
[time-trial-drive-points.md](../time-trial-drive-points.md).

Real Racing 3 v14.0.1, Android arm64 (`com.ea.games.r3_row`, Project Resurrection).

> **One APK for every GPU.** Made on the `develified.apk` library (tested
> on a Mali phone). The tool checks the bytes it changes and refuses any
> library that doesn't match. See `analysis/gpu-variants.md`.
>
> Based on the latest `develified.apk` available in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997) as of 2026-10-07. A newer APK will
> likely need this redone.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What this changes

Each Time Trial start costs drive points (the energy bar). VIP cars skip the
cost. This patch makes every event cost zero drive points, so any car starts a
Time Trial the way a VIP car does. Your drive point balance is not changed.

One function changes: the one that returns an event's drive point cost
(0xc68c88) now always returns 0. Two instructions, nothing moved.

## How it works

- Drive points are `m_driverPoints` in `character.2.dat` (profile object
  +0x178). Spend 0xcaadf0, give 0xcaa950, balance 0xcaaf70.
- 0xc68c88(event) is the cost: 0 unless drive points are enabled and the
  event uses them, otherwise a server-config value (default 1).
- 0x152d908(character, car, event) decides whether a start needs drive points:
  false for a VIP car (0x9e7c88(4, car)), otherwise cost > 0. The start paths
  at 0xf34740 and 0x149b6ec check the balance and spend only when it is true;
  0xf43954 does the same with the VIP check inlined. UI wrappers at 0xc774f0,
  0xc77540 and 0xc775c4 show 0 for a VIP car and the cost otherwise.

With the cost at 0, the "needs drive points" check is false, the balance check
passes and nothing is spent, which is the VIP path.

## Bytes changed

Function `0xc68c88(event)`, first two instructions (8 bytes, nothing moved):

| Address | Develified | Patched |
|---|---|---|
| `0xc68c88` | `ff 03 01 d1` `sub sp, sp, #0x40` | `e0 03 1f 2a` `mov w0, wzr` |
| `0xc68c8c` | `fd 7b 01 a9` `stp x29, x30, [sp, #0x10]` | `c0 03 5f d6` `ret` |

The rest of the function stays in the file but is never reached. Develified, it
reads a global config object (via GOT `0x1f6d960`): if the drive point flag
`+0x598` is off, the cost is 0; if flag `+0x599` is set, only events of type
13 (TimeTrial, `[event+0x4]`) can cost; events whose `[[event+0x130]+0x108]+0x30`
is 8 cost 0; otherwise the cost is a server-config value (default 1).

`check` reports develified / patched and `patch` refuses anything else.
`patch --restore` writes the develified bytes back.

## Commands

```sh
python3 tools/rr3_drive_cost.py check LIB
python3 tools/rr3_drive_cost.py patch IN OUT [--restore]
```

`IN` may be gzipped; `OUT` is written gzipped if it ends in `.gz`.

| Build | md5 (uncompressed) |
|---|---|
| Develified + this patch only | `bb1ae9155e2c7bb540b8442b6e873690` (not tested in game) |
| Laps `best` + store + this patch (current) | `08a93af7fac3497a3a2a5c457d2e5ab5` (tested) |

Ready-made combined build (project files):
`patched/libRealRacing3-v0.3.0-b06.so.gz`. Build steps:
[patched-library-details.md](patched-library-details.md). Install:
[installing.md](../installing.md).

Status: CONFIRMED in game 2026-10-07 (combined build). PR #18.
