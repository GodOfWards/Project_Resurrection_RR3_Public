# PC port: Extract copies the new libs before deleting the old ones

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes what was left of X2 in the security review of upstream v1.4.0
(../analysis/pc-security-review-v1.4.md),
issue #1223. Every detail and changed line:
[details/pc-extract-copy-first-details.md](details/pc-extract-copy-first-details.md).
**Untested:** the new test passes on Linux (g++ and clang). The port was
not built for Windows or run.

## What was wrong

"Extract" puts an APK's game libraries into a version's folder,
`versions\<id>\work_bins\lib\arm64-v8a` (or `armeabi-v7a` for a 32-bit
APK). Since upstream v1.4.0 it first deleted both lib folders, then
copied the new libs in. If the copy failed (disk full, a file locked by
antivirus), the version was left with **no libs at all**, or only some of
them, until the next successful Extract. Saves were never affected.

The checks before those deletes (inside `versions\`, no links, only
`.so` files) were added by #1409 and stay as they are.

## What changes

Extract now replaces the lib folder in this order:
1. **The current libs are moved aside**, into the temporary
   `versions\.staging\previous`. Nothing is deleted yet. If even that
   fails, Extract stops and says "Nothing was changed".
2. **The new libs are copied** into a fresh lib folder.
3. **Only when every file is copied** are the old libs deleted, together
   with the other ABI's folder.
4. **If a copy fails,** the half-filled folder is removed and the old
   libs are moved back. Extract says "The old libraries were kept".

In the very unlikely case that the old libs can't be moved back either,
Extract says where they are (`versions\.staging\previous`). Copy them back
by hand before extracting again: the next Extract clears
`versions\.staging`.

## If it shows up in a test

A normal Extract looks exactly as before. One of the messages above means
a copy or move failed. Send it with the console log.

## Files

- `pc_port/port/src/prr_abi_swap.h` (new): the replacement.
- `pc_port/port/src/dist_tools.cpp`: `ExtractApkToVersionProfile` uses
  it. Every change is marked `// PRR:`.
- `pc_port/port/tests/test_abi_swap.cpp` (new), plus its line in
  `CMakeLists.txt`.
