# Offline progression gate (M$ daily reset offline)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues #336, #309. Details:
[details/offline-progress-details.md](details/offline-progress-details.md).
Research: [`analysis/offline-mode.md`](../analysis/offline-mode.md) §1.

**Status:** a community patch (Darkblox) that is **already in the develified
lib**, so every build we make has it. No Project Resurrection tool
writes it. Darkblox tested it in game: M$ earning keeps counting offline
after the daily reset. The other systems that use the same gate are not
tested one by one.

## What it does

`libRealRacing3.so` has one shared check (Ghidra `FUN_01516554`, file offset
`0x1416554`) that the timed-counter / daily-limit objects ask before they
reset. Offline it can say "no", so M$ earned-today stopped resetting and M$
earning broke after the first reset. The patch makes the check always say
"yes":

| File offset | Develified bytes | Instruction |
|---|---|---|
| `0x1416554` | `20 00 80 52` | `mov w0, #1` |
| `0x1416558` | `c0 03 5f d6` | `ret` |

The rest of the function stays in the file, unreachable. The file size and
layout do not change.

## What it does not do

- It stops no network traffic. It is not an offline switch (that is #309).
- It forces "yes" for all ~55 callers, not only M$. A caller that should
  stay blocked offline is unblocked too; not every caller was checked.

## For tool writers

The 8 bytes `0x1416554..0x141655b` are taken: `tables/lib-patch-sites.csv`
lists them as tool `develified`, patch `offline-progress`, so
`rr3_patch_sites.py check` reports any tool that writes there. The addresses
in the details doc are Ghidra addresses: subtract `0x100000` for the file
offset.
