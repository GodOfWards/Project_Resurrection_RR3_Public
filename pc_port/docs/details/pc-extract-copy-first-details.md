# PC port: Extract copies the new libs before deleting the old ones (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-extract-copy-first.md](../pc-extract-copy-first.md).
Issue #1223, review finding X2, the part left open after #1409
(../../analysis/pc-security-review-v1.4.md).
Base: `main` at `f408cbd`.

## 1. Before

`ExtractApkToVersionProfile` (`dist_tools.cpp`) did the following:
1. Extract the APK's libs into `versions\.staging\lib\arm64-v8a` (always
   this name, whatever the ABI).
2. Choose the version `<id>`, then:
   - `dst_abi = versions\<id>\work_bins\lib\<staged ABI>`;
   - `other_abi` = the other ABI's folder.
3. `PrrCheckAbiDirRemovable` on both (#1409). Either check failing means
   nothing is deleted.
4. `remove_all(other_abi)`, `remove_all(dst_abi)`,
   `create_directories(dst_abi)`.
5. Copy every staged file into `dst_abi`. On the first failure, delete
   staging and return false. The version is now left with no libs or a
   partial set.
6. Delete staging.

## 2. After

Steps 1–3 are unchanged. Steps 4–5 are replaced by one call:

```cpp
prr_abi::ReplaceAbiDir(staging_arm64, dst_abi, other_abi,
                       staging_root / "previous", swap_err)
```

It is defined in the new `prr_abi_swap.h` (std::filesystem only):
1. If `dst_abi` exists, `rename(dst_abi, backup)`. On failure it returns
   `NothingChanged`.
   - `backup` is `versions\.staging\previous`, on the same volume as
     `dst_abi`. Both are under `versions\`, and step 3 refused links and
     junctions on the way, so the rename is a move, not a copy.
   - The folder name starts with a dot, so `ListVersionProfiles` skips
     it.
2. `create_directories(dst_abi)`, then copy every regular file from
   staging, stopping at the first error.
3. If every copy succeeds: `remove_all(other_abi)` and return `Ok`. The
   old libs in `backup` go when the caller deletes staging, as before.
4. If a copy fails: `remove_all(dst_abi)` (the partial copy). If the old
   folder was moved aside, `rename(backup, dst_abi)`.
   - That rename failing returns `OldLibsInBackup`.
   - Otherwise it returns `RolledBack`.

The `other_abi` folder is deleted only in case 3, never on a failure.

What `ExtractApkToVersionProfile` does with each result:

| Result | Staging | Message (`out_status`) | Returns |
|---|---|---|---|
| `Ok` | deleted (with the old libs) | as before | continues |
| `NothingChanged` | deleted | "Couldn't move the current libraries of versions/<id> aside: …. Nothing was changed." | false |
| `RolledBack` | deleted | "Failed copying the new libraries into versions/<id>: …. The old libraries were kept." | false |
| `OldLibsInBackup` | **kept** | "Failed copying the new libraries into versions/<id> (…). The old libraries are in <path>." | false |

For `OldLibsInBackup`: the next Extract starts by deleting
`versions\.staging`, so the message has to tell the player where the old
libs are. This takes two failures in a row (a copy, then a rename back on
the same volume).

Not changed: the profile choice, the online-mode handling, the V4
markers (`MarkPortFolderIfOurs` after a successful copy), and
`profile.ini`.

## 3. Test

`pc_port/port/tests/test_abi_swap.cpp`, built by `CMakeLists.txt` as
`test_abi_swap`. It is plain C++17 and runs on any compiler, working
under the system temp folder:

```
cd pc_port/port
g++ -std=c++17 -Isrc tests/test_abi_swap.cpp -o test_abi_swap && ./test_abi_swap
```

Cases:
1. **Re-extract:**
   - the new libs are in place;
   - a stale old lib not in the new set is gone;
   - the other ABI's folder is deleted;
   - the old libs are in `backup`.
2. **First extract:** no current folder, no backup made.
3. **A copy fails on the 2nd file:**
   - the old libs are back, byte for byte;
   - no partial new file is left;
   - the other ABI's folder is untouched;
   - no backup is left.
4. **A copy fails on a first extract:** no lib folder is left.
5. **The backup name is taken by a file:** `NothingChanged`, with both
   folders untouched.

Failures are injected through the copy function the header takes as a
parameter. Run 2026-12-03 on Linux with g++ and clang++ (`-Wall -Wextra`,
no warnings): all checks passed. `dist_tools.cpp` itself was not
compiled (it needs Windows headers). Not built with MSVC, not run in the
port.

## 4. Files

- `pc_port/port/src/prr_abi_swap.h` (new)
- `pc_port/port/src/dist_tools.cpp` (one include, the replaced block in
  `ExtractApkToVersionProfile`)
- `pc_port/port/tests/test_abi_swap.cpp` (new)
- `pc_port/port/CMakeLists.txt` (the test target)

## 5. Untested assumptions

- MSVC's `std::filesystem::rename` moves a directory to a new name on
  the same volume (`MoveFileExW`), and fails rather than merging when the
  target exists.
- A file the running game holds open isn't a concern: Extract runs from
  the launcher, before the game starts. If a lib were locked, step 1
  fails with "Nothing was changed".
