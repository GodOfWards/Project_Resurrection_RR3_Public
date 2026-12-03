# Crash logs (detailed)

How to capture a crash log and work out whether a patch caused it. Summary:
[crash-logs.md](../crash-logs.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Step by step (Shizuku + Termux, no root)

1. Install Shizuku, start it, and set up `rish` in Termux (Shizuku app:
   "Use Shizuku in terminal apps").
2. Reproduce the crash.
3. In Termux:
   ```sh
   rish
   logcat -b crash -d > /sdcard/Download/rr3-crash.txt
   exit
   ```
   This works any time after the crash, as long as the phone hasn't
   rebooted.
4. Share `Download/rr3-crash.txt`.

## Reading it

A native crash looks like this (shape only):

```
*** *** *** *** *** *** *** *** *** *** *** *** *** *** *** ***
pid: 12345, tid: 12399, name: ...  >>> com.ea.games.r3_row <<<
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x...
backtrace:
  #00 pc 0000000001ac0b50  /data/app/.../lib/arm64/libRealRacing3.so
  #01 pc 000000000102eab4  /data/app/.../lib/arm64/libRealRacing3.so
```

1. Find the `backtrace:` lines that name `libRealRacing3.so`.
2. The `pc` value is the offset inside the library. In this build code
   addresses equal file offsets, so it can be compared directly with the
   patch addresses.
3. Check frame `#00` (and the next few) against the patched ranges below.
4. A hit points at that patch. To confirm, rebuild without it
   ([patched-library-details.md](patched-library-details.md) lists the
   single-patch builds) and try again.
5. No hit: the crash is likely not caused by a patch. Try the same thing on
   the unpatched game before blaming one.

## Patched ranges (current combined build)

| Range | Feature |
|---|---|
| `0x102eab4`..`0x102eab7`, `0x1ac0b40`..`0x1ac0bcf` | Time Trial laps `best` (the routine runs on every finish-line crossing) |
| `0xc68c88`..`0xc68c8f` | Drive point cost |
| `0xb8436c`, `0xb843a4`, `0xb8d7a8`..`0xb8d803`, `0xb90d8c`..`0xb90dbb`, `0xb9105c`..`0xb9108b` | Store purchases |
| Vtable slots 5 and 10 of NimbleMTX (`.rela.dyn` `0x9c720`, `0x9c798`) | Store product list; a crash here shows up in the store screens, not at these offsets |

Example from this project: the first `best` build read the game pointer from
the wrong offset (`x19+0x338` instead of `x19-0x28`) and crashed on the
first lap; the fix is the `tt-until-best-v2` build.

## Not a crash

If the game starts normally but ignores an edited save, that is the
checksum check, not a crash: see [save-file-details.md](save-file-details.md).
