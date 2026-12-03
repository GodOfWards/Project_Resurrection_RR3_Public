# Combined patched library (detailed)

How the combined library is built, what each step checks, and the complete
list of bytes that differ from the develified library. Summary:
[patched-library.md](../patched-library.md).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> Develified library: BuildID `2de55b89018a3c996c8ef863db591296`, md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`, 33,110,472 bytes. Code addresses equal
> file offsets in this build.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Get the develified library

Full guide (APK file, installed game via Shizuku or root):
[getting-files-details.md](getting-files-details.md).

Save it as `develified-libRealRacing3.so` (the commands below use that name):

```sh
unzip -p develified.apk lib/arm64-v8a/libRealRacing3.so > develified-libRealRacing3.so
md5sum develified-libRealRacing3.so      # 0e8cc145c5a8b5d9e8ee9a4cb9483793
```

The repo also holds a copy, `game/develified-libRealRacing3.so.gz`; the tools read
`.gz` files directly, so it can be used in place of
`develified-libRealRacing3.so`.

A different md5 means a different build (a newer or another APK; the
GPU doesn't change it). The tools don't check the md5: each checks the
bytes where it patches and refuses the library if they don't match. For a
different APK that almost always happens, and the addresses have to be
found again.

## Build, step by step

Order matters only for step 1: `rr3_tt_laps.py` accepts only the develified
library. The other two accept develified or already patched input, and check that
every byte they change is either develified or already patched.

| Step | Command | Output md5 |
|---|---|---|
| 1. Time Trial laps `best` | `python3 tools/rr3_tt_laps.py patch develified-libRealRacing3.so step1.so --laps best` | `93371f159d061aabaed0b2804fce895e` |
| 2. Store purchases | `python3 tools/rr3_mtx.py patch step1.so step2.so` | `710d7df74abac7f00bb7dc36cd1d272f` |
| 3. No drive point cost | `python3 tools/rr3_drive_cost.py patch step2.so libRealRacing3.so` | `5a14c7a19607f257b64eb6f4bca0ed52` |

Expected tool output:

```
Time Trial: develified (1 lap) -> best laps; wrote step1.so
Store purchases: open: patched, buy: patched, valid: patched, list: patched; wrote step2.so
libRealRacing3.so: patched (no drive point cost)
```

Check the result:

```sh
python3 tools/rr3_tt_laps.py check libRealRacing3.so     # Time Trial: patched (unlimited until a lap beats the stored best)
python3 tools/rr3_mtx.py check libRealRacing3.so         # all four parts patched
python3 tools/rr3_drive_cost.py check libRealRacing3.so  # patched (no drive point cost)
md5sum libRealRacing3.so
```

All three md5s were reproduced from the repo tools on 2026-10-12 and match
the ready-made builds in the project files (`patched/`):
`tt-until-best-v2`, `tt-best-store`, `tt-best-store-free-drives`.

Single-patch builds from develified, for testing one change alone:

| Build | md5 | Tested |
|---|---|---|
| Store only | `4dab91b36ee36e9c5fe54bee1079b7ff` | no |
| Drive cost only | `bb1ae9155e2c7bb540b8442b6e873690` | no |
| Lap variants | see [time-trial-laps-details.md](time-trial-laps-details.md) section 7 | |

## Every byte that differs (current build vs develified)

278 bytes differ, all inside these 10 ranges (316 bytes). The file size is
unchanged.

| Range (file offset) | Size | Feature | What |
|---|---|---|---|
| `0x9c720`..`0x9c727` | 8 | Store `list` | `.rela.dyn` addend, vtable slot 5 → static product count |
| `0x9c798`..`0x9c79f` | 8 | Store `list` | `.rela.dyn` addend, vtable slot 10 → static product i |
| `0xb8436c`..`0xb8436f` | 4 | Store `valid` | `mov w8, #1` |
| `0xb843a4`..`0xb843a7` | 4 | Store `valid` | `mov w8, #1` |
| `0xb8d7a8`..`0xb8d803` | 92 | Store `buy` | Award product directly |
| `0xb90d8c`..`0xb90dbb` | 48 | Store `open` | Catalog refresh reports success |
| `0xb9105c`..`0xb9108b` | 48 | Store `open` | Purchase refresh reports success |
| `0xc68c88`..`0xc68c8f` | 8 | Drive points | Cost function returns 0 |
| `0x102eab4`..`0x102eab7` | 4 | Laps `best` | Hook `b 0x1ac0b40` |
| `0x1ac0b40`..`0x1ac0bcf` | 144 | Laps `best` | Routine in zero padding |

Byte-level detail per feature:
[time-trial-laps-details.md](time-trial-laps-details.md),
[store-purchases-details.md](store-purchases-details.md),
[time-trial-drive-points-details.md](time-trial-drive-points-details.md).

To list the differences yourself:

```sh
python3 -c "
a=open('develified-libRealRacing3.so','rb').read(); b=open('libRealRacing3.so','rb').read()
d=[i for i in range(len(a)) if a[i]!=b[i]]; print(len(d), hex(d[0]), hex(d[-1]))"
```

## Then

Put the library at `lib/arm64-v8a/libRealRacing3.so` in the APK, re-sign
and install: [installing.md](../installing.md) /
[installing-details.md](installing-details.md).
