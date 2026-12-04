# PC port: bounds checks in the libc shims (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-bounds-checks.md](../pc-bounds-checks.md). Issue #1223,
review findings S6
(../../analysis/pc-security-review.md)
and V9's `vsprintf`
(../../analysis/pc-security-review-v1.3.md).
Base: `main` at `08b9265` (upstream v1.3.0 merged, PR #1303), then
`main` at `13d55c0` merged in (S4 file-access fix, PR #1305: no overlap
with these shims). Files
changed: `pc_port/port/src/bionic_libc.cpp`, `bionic_libc.h`,
`tests/test_bionic_vfs.cpp`. Every changed line carries a `// PRR:`
comment. Line numbers in §3 are for the new file.

Scope: the fortify (`_chk`) shims and the printf family only. The
file-access shims (`open`, `stat`, the VFS) are left to the S4 session.
The only shared function is `__read_chk`, where we add three lines at its
top (the size checks) and leave its body alone.

## 1. Where the review's sites are on `main`

The review's line numbers are from `2ca4670` (S6) and `294e0ba` (V9). On
`main` (`08b9265`, before this change):

| Review | Was | On `main` |
|---|---|---|
| S6 `__strcpy_chk`, `__strcat_chk`, `__strncpy_chk` | `:1282-1291` | `:1332-1341` (with `__strncpy_chk2`, `__strchr_chk`, `__strrchr_chk`) |
| S6 `__vsprintf_chk` | `:1582-1590` | `:1628-1637` |
| S6 `%n` in `FormatAapcs64` | `:475`, `:525` | `:521` (printf). `:571` is `sscanf`'s `%n`, which bionic allows: unchanged |
| V9 `vsprintf` | `:3065-3073` | `:3065-3073` |
| not in the review: `__memcpy_chk`, `__memmove_chk`, `__memset_chk`, `__strlen_chk` | | `:1306-1314`, mapped to the plain JIT stubs, so the size was ignored here too |
| not in the review: `__vsnprintf_chk`, `__read_chk`, `__fwrite_chk`, `__FD_SET_chk`, `__FD_ISSET_chk` | | `:1613`, `:1929`, `:1860`, `:2906`, `:2911`, size ignored |

No other file in `port/src/` has a fortify shim or formats guest strings.
`cpu_dynarmic.cpp` only mentions `__stack_chk_guard`, the stack canary.

## 2. What the lib calls, and with which sizes

Method: `readelf --dyn-syms` on the develified lib
(`game/develified-libRealRacing3.so.gz`, md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`) for the imports, then
`llvm-objdump -d`. For each `bl <X@plt>`, a script walked back to the last
write of the size register. Imports: the 16 functions in the summary table,
plus `sprintf`, `snprintf`, `vsnprintf`, `printf`, `vprintf`, `fprintf`,
`vfprintf`. No `vsprintf`, `vasprintf`, `__sprintf_chk` or
`__snprintf_chk`. `libc++_shared.so` and `libfmodex.so` were not looked at:
they are not in `game/`.

| Function (size reg) | Sizes at the call sites |
|---|---|
| `__memcpy_chk` (x3) | all constants: 0x17 ×60, 0xf ×8, 0x20 ×6, 0x4 ×5, 0x30 ×4, 0x10 ×4, 0x8 ×3, … up to 0x280 |
| `__memmove_chk` (x3) | 0x1f, 0x2f, 0x20, 0x17 |
| `__memset_chk` (x3) | 0x8 ×2, 0x18 ×2 |
| `__strlen_chk` (x1) | all constants: 0x100 ×205, 0x2 ×45, 0x6 ×24, 0x3 ×12, 0x400 ×11, … |
| `__strcpy_chk` (x2) | 0x20 to 0x800 |
| `__strcat_chk` (x2) | 0x40 ×16 |
| `__strncpy_chk` (x3) | 0x10 to 0x1000 |
| `__strncpy_chk2` (x3, x4) | dst 0x1e to 0x200, **-1 ×4**; src 0x3 to 0x400, 1 not found |
| `__strchr_chk`, `__strrchr_chk` (x2) | 0x3 to 0x400 |
| `__vsnprintf_chk` (x1, x3) | mostly from a register (wrappers pass the caller's size); x3 **-1 ×1** |
| `__vsprintf_chk` (x2) | 0x14, 0x2e, 0x80, 1 from a register |
| `__read_chk` (x3) | **-1** |
| `__fwrite_chk` (x4) | 0x17, 0x40, 0x200, 0x400 |
| `__FD_SET_chk` (x2) | 0x80 ×13, **-1 ×2** |
| `__FD_ISSET_chk` (x2) | 0x80 ×12 |

**-1** is `(size_t)-1`, "size unknown". Bionic's checks are all
`claim > size` (or `len >= size` for `strlen`, or a byte budget counted
down from the size), so -1 can't trip any of them, and the port uses the
same comparisons. `FD_SET`'s "set too small" test is `size < 128`, also
false for -1. Small constants such as `__strlen_chk` with 2 are char
arrays of that size: a longer string there would abort on Android too.

## 3. Changes in `bionic_libc.cpp`

### 3.1 Helpers (`:55-100`, `:953`)

- `PrrFortifyFatal(fmt, …)` stands in for bionic's `__fortify_fatal`.
  It formats the message (up to 255 chars) and prints
  `[FORTIFY] <msg> LR=0x<guest LR>` to stderr, then flushes. With no
  hook set, it calls `std::abort()`, like `__assert2` and
  `__stack_chk_fail` already do. With a hook (tests only), it calls the
  hook and returns.
- `PrrCheckBufferAccess(fn, action, claim, actual)` is bionic's
  `__check_buffer_access`: if `claim > actual`, it reports
  `"<fn>: prevented <claim>-byte <action> <actual>-byte buffer"`.
- `PrrCheckFdSet(fn, fd, set_size)` is bionic's `__check_fd_set`: it
  rejects `fd < 0`, `fd >= FD_SETSIZE 1024`, and `set is too small:
  <n> < 128`.
- `SetFortifyFatalHookForTests` (declared in `bionic_libc.h`) sets the
  hook (`std::atomic`). Nothing in the game or launcher calls it.

### 3.2 `%n` (`FormatAapcs64`, `:583`)

Before, `%n` wrote `out.size()` through the next argument as an `int`, or
as a `long` with `l`. Now the argument is consumed but never written
through, and the code calls `PrrFortifyFatal("%n not allowed on Android")`.
That is bionic's `vfprintf` message. Every caller of `FormatAapcs64` gets
this: `snprintf`, `sprintf`, `vsnprintf`, `__vsnprintf_chk`,
`__vsprintf_chk`, `vsprintf`, `vasprintf`, `printf`, `vprintf`,
`fprintf`, `vfprintf`, `swprintf`, `__android_log_print` and
`__android_log_vprint`. `sscanf`'s `%n` (`SscanfAapcs64`) is allowed by
bionic and is unchanged.

### 3.3 Shared output copy (`PrrPutFormatted`, `:602`)

`PrrPutFormatted(c, buf, cap, s)`:
- If `s.size() > INT_MAX`: sets errno to 75 (`EOVERFLOW`), returns -1,
  writes nothing.
- Else, if `buf` is set and `cap > 0`: copies `min(size, cap - 1)` bytes,
  then a NUL.
- Returns `s.size()`.

`cap = SIZE_MAX` means no size is known.

| Shim | Line | `cap` | Extra check before formatting/writing |
|---|---|---|---|
| `snprintf` | `:1789` | `size` | none |
| `sprintf` | `:1797` | `SIZE_MAX` | none (bionic has none) |
| `vsnprintf` | `:1806` | `size` | none |
| `__vsnprintf_chk` | `:1815` | `size` | `size ≤ dst_len` (`"vsnprintf: prevented …-byte write into …-byte buffer"`), else -1 |
| `__vsprintf_chk` | `:1828` | `dst_len` | after formatting, `len < dst_len`, else `"vsprintf: prevented write past end of <dst_len>-byte buffer"` and -1, **before** writing (bionic writes the truncated text, then aborts) |
| `vsprintf` (V9) | `:3296` | `SIZE_MAX` | none (bionic has none) |

Upstream's three copies of the copy code, and its two unbounded
`memcpy(buf, s.c_str(), s.size() + 1)`, are replaced by this helper.

### 3.4 String `_chk` shims (`:1476-1552`)

Each is now a block. It sets the return value first (`dst`, or `NULL` for
the `strchr` pair), runs bionic's check, and returns before touching
memory if the check fails.

| Shim | Arguments | Check |
|---|---|---|
| `__strcpy_chk` | `dst, src, dst_len` | `strlen(src) + 1 ≤ dst_len`, `"strcpy: prevented …-byte write into …-byte buffer"` |
| `__strncpy_chk` | `dst, src, n, dst_len` | `n ≤ dst_len` (`"strncpy: …"`) |
| `__strncpy_chk2` | `dst, src, n, dst_len, src_len` | `n ≤ dst_len`; if `n > src_len`, `strnlen(src, src_len) < src_len`, else `"strncpy: detected read past end of <src_len>-byte buffer"` |
| `__strcat_chk` | `dst, src, size` | `strnlen(dst, size) < size` and `strlen(src) < size - dlen`, else `"strcat: prevented write past end of <size>-byte buffer"`. Same condition as bionic's copy loop, checked up front |
| `__strchr_chk` | `s, ch, s_len` | bionic's loop: if `s_len` reaches 0 before `ch` or the NUL, `"strchr: prevented read past end of buffer"` |
| `__strrchr_chk` | `s, ch, s_len` | the same, keeping the last match (`"strrchr: …"`) |

### 3.5 `__fwrite_chk`, `__read_chk`, `__FD_*_chk`

- `__fwrite_chk` (`:2069`), `(buf, size, count, stream, buf_size)`:
  `size * count` overflow gives `"fwrite: size * count overflows"`;
  otherwise `PrrCheckBufferAccess("fwrite", "read from", size*count,
  buf_size)`. On failure it returns 0.
- `__read_chk` (`:2145`), `(fd, buf, count, buf_size)`:
  `count > INT64_MAX` gives `"read: count … > SSIZE_MAX"`; otherwise
  `PrrCheckBufferAccess("read", "write into", count, buf_size)`. On
  failure it returns -1. The upstream body that follows (sockets,
  `_read`) is unchanged.
- `__FD_SET_chk` (`:3135`) and `__FD_ISSET_chk` (`:3141`), `(fd, set,
  set_size)`: `PrrCheckFdSet` first. Upstream silently ignored
  out-of-range fds; now they abort, as on Android. The port's virtual
  socket fds (512 to 1023) are inside the limit.

### 3.6 `__memcpy_chk`, `__memmove_chk`, `__memset_chk`, `__strlen_chk` (`:1251-1457`)

Upstream registers these four as the plain AArch64 stubs that run inside
Dynarmic with no SVC exit. That is why `strlen` is fast: the menu calls it
millions of times a frame. They now get stubs of their own that keep this
property:

1. The four plain bodies are named (`insns_strlen`, `insns_memcpy`,
   `insns_memset`, `insns_memmove`) and allocated as before. `strlen`,
   `memcpy`, `memset` and `memmove` are unchanged.
2. `build_checked(pre, bcond_idx, cond, body, fail_pre, fail_svc)` lays
   out `pre | body | fail_pre | ldr x16, lit | br x16 | [nop] | lit`. It
   patches `pre[bcond_idx]` to `b.<cond> fail`. The body's branches are
   PC-relative inside the body, so the prefix doesn't move their targets.
   The nop keeps the 64-bit literal 8-byte aligned (stubs start 16-byte
   aligned).
3. The `mem*` checks are `cmp x2, x3` / `b.hi fail`, then the body. On
   failure, the code branches to an SVC stub (`AllocateSvcStub`) that
   calls `PrrCheckBufferAccess(name, "write into", x2, x3)`. x30 is not
   touched, so if a test hook returns, the SVC stub's `ret` goes back to
   the caller with x0 = `dst` and nothing written.
4. `__strlen_chk` runs the length first, as bionic does:
   ```
   mov x17, x1        ; s_len
   mov x15, x30
   bl  body           ; plain strlen, returns here
   mov x30, x15
   cmp x0, x17
   b.hs fail          ; len >= s_len
   ret
   body: …
   fail: mov x1, x17 ; ldr x16, lit ; br x16
   ```
   The fail handler reports `"strlen: detected oob read of <len> bytes
   from <s_len>-byte buffer"`, bionic's wording.
5. Registers: the bodies use x0 to x6. The wrappers add x15, x16 and x17.
   All of these are caller-saved under AAPCS64 (x16 and x17 are the PLT
   scratch registers, already clobbered on the way in). x19 to x28 and
   the stack are not touched.

Checked by disassembling the generated words (`llvm-mc --disassemble`):
the `b.hi`/`b.hs` lands on the fail block, the `bl` on the strlen body,
and the `ldr` on the literal. The stubs were also run under unicorn 2
(AArch64) with an SVC stub that records its registers:
- `memcpy` with `n` = `dst_len`, `n` < `dst_len`, `n = 0`, and `-1`: no
  failure, data copied.
- `memcpy` with `24 > 23`: the handler gets `(24, 23)`, returns to the
  caller with x0 = `dst`, nothing written.
- `memset` 8/8 passes, 9/8 fails with nothing written; `memmove` 33/40
  passes, 33/32 fails.
- `strlen` over 8 alignments × 7 lengths × 4 sizes (`len`, `len + 1`,
  256, -1): it fails exactly when `len ≥ s_len`, with `(len, s_len)`,
  and always returns `len`. x19 is preserved.

Not run in Dynarmic: it builds only on Windows here.

## 4. Test: `TestFortifyChecks` (`tests/test_bionic_vfs.cpp`)

The test is new, runs from `main()` last (after `TestVfsReadConfinement`), and needs
no game files: temporary VFS folders under `%TEMP%`. It installs a
counting hook and calls each shim through `CallGuest`:
- `__memcpy_chk` 23/23 and 40/-1 copy; 24/23 fails, with the exact
  message, and nothing written. `__memset_chk` 8/8 sets; 9/8 fails with
  nothing written. `__memmove_chk` 33/32 fails.
- `__strlen_chk`, 8 alignments × lengths 0 to 20: `len + 1` and -1 pass;
  `len` fails. It always returns `len`.
- `__strcpy_chk` 8/8 passes, 9/8 fails with nothing written.
  `__strcat_chk`: fits / overflow (`dst` unchanged) / no NUL in `dst`.
  `__strncpy_chk` 8/8 passes, 9/8 fails. `__strncpy_chk2`: src with a
  NUL passes; src without a NUL fails when `n > src_len`, passes when
  `n ≤ src_len`.
- `__strchr_chk` / `__strrchr_chk`: found, not found, -1; a buffer one
  byte short fails.
- `snprintf` with `%n` fails with the exact message, the target is
  unchanged, and the rest prints. `snprintf` truncates
  (`"abc"`, returns 6). `sprintf` is as before.
- `__vsnprintf_chk` 16/16 and 16/-1 pass; 17/16 fails. `__vsprintf_chk`:
  8 chars into 9 passes, into 8 fails (buffer untouched). `vsprintf` is
  unsized.
- `__read_chk` 17/16, `__fwrite_chk` 20/16, and an overflowing
  `size × count` fail before any I/O.
- `__FD_SET_chk` fd 600 / 128 bytes and fd 601 / -1 pass; fd 1024, a
  64-byte set, and fd -1 fail.

The 2 GiB `EOVERFLOW` path is not tested (it would need a 2 GiB string).

## 5. Compile check

`zig c++ -target x86_64-windows-gnu -std=c++20 -Wall -Wextra -c` (zig
0.17.1, MinGW headers; dynarmic at the pinned `a466015` with `mcl`, zlib
`v1.4` headers from git) on `bionic_libc.cpp` and
`tests/test_bionic_vfs.cpp`, before and after:
- Both compile. Warnings: the same 4 (`bionic_libc.cpp`: two unused
  `this` captures, unused `SscanfAapcs64`, unused `GetRwLock`) and 1
  (test: a missing field initialiser) as upstream. No new ones.
- `SetFortifyFatalHookForTests` is exported from the object.
- Not built with MSVC, not linked, not run.

md5 after the change: `bionic_libc.cpp` `59fc6daa24ddd70311235a6b23d93f0a`,
`bionic_libc.h` `85629a9e9cbbfbeb21bc429aff065d8f`,
`test_bionic_vfs.cpp` `b101a717b8b937be1a2cd1c2999e7f50`.

## 6. Left as is

- Plain `strcpy`, `strcat`, `sprintf`, `vsprintf`: no size reaches them,
  as on Android.
- `vasprintf`, `printf`, `vprintf`, `fprintf`, `vfprintf`, `swprintf`:
  no guest buffer of a fixed size (`vasprintf` allocates; `swprintf`
  already truncates to its size). Their `%n` is refused through
  `FormatAapcs64`.
- `__read_chk` and `read` pass `count` to `_read` as 32 bits
  (`GetW(2)`). That is upstream's, outside this fix.

## 7. Since upstream v1.4.0, 32-bit (merged 2026-12-03)

Upstream `cc69c45` adds an ARMv7 guest. Every shim reads its arguments
with `GetX`, which on ARM32 returns R0–R3 or a 32-bit stack word,
zero-extended; pointers are guest addresses in a low-4GB arena that is
identity-mapped, so they are host pointers. What that meant for S6
(merge items 8–10 in
[pc-upstream-merges-details.md](pc-upstream-merges-details.md)):

| Where | Upstream on ARM32 | Now |
|---|---|---|
| `__memcpy_chk`, `__memmove_chk`, `__memset_chk` (`bionic_libc.cpp:1853`) | the plain `do_memcpy`/`do_memmove`/`do_memset` | `mem_chk32`: `PrrCheckBufferAccess(name, "write into", n, dst_len)` first; on failure returns with nothing written (R0 still `dst`) |
| `__strlen_chk` (`:1874`) | plain `strlen` | `len >= s_len` is fatal, same message as ARM64 |
| `%n` in `FormatAapcs64` (`:786`) | wrote `out.size()` through the pointer (int or long long by `lcount`) | refused; argument consumed with `NextPtr` (4 bytes on ARM32; `NextU64` would align to an even register and take 8) |
| `__fwrite_chk` (`:2734`) | (ours) overflow vs host `SIZE_MAX` | vs `UINT32_MAX` on ARM32 |
| `__read_chk` (`:2819`) | (ours) `count > INT64_MAX` | `count > INT32_MAX` on ARM32 |
| `EOVERFLOW` in `PrrPutFormatted` (`:804`) | (ours) `tls_bionic_errno` | `SetBionicErrno`, which writes the ARM32 guest's TLS errno |

Shared by both ABIs and unchanged: the string `_chk` shims, `__vsnprintf_chk`
(now reads the `va_list` with upstream's `FromVaList(c, GetX(5))`; on
ARM32 a `va_list` is a pointer passed by value), `__vsprintf_chk`, the
`FD_*_chk` shims (`fd` read with `GetW` as an `int`).

"Size unknown" on ARM32 is `(size_t)-1` = `0xFFFFFFFF`, zero-extended to
4294967295: no 32-bit claim exceeds it, as on ARM64.

Test: `TestArm32PrrChecks` in `tests/test_bionic_vfs.cpp` (Windows, not
run here); list in the merge details. **Untested until Tom builds it.**
