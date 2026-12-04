# PC port: bounds checks in the libc shims (fortify, `%n`)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes S6 of the security review
(../analysis/pc-security-review.md)
and the `vsprintf` part of V9
(../analysis/pc-security-review-v1.3.md),
issue #1223. Every detail and changed line:
[details/pc-bounds-checks-details.md](details/pc-bounds-checks-details.md).
**Untested:** compiled for Windows with zig/clang only, never built with
MSVC or run. The new AArch64 stubs were run in an emulator (unicorn), not in
Dynarmic.

## What was wrong

On Android, the game lib is built with FORTIFY. When the compiler knows a
buffer's size, it calls bionic's checked versions (`__memcpy_chk`,
`__strlen_chk`, `__vsprintf_chk`, …), passing that size. Bionic aborts the
game if the size would be exceeded. The port's shims took the size argument
and ignored it, so an overflow that Android stops became a real overflow on
the PC.

The port's `printf` family also honoured `%n`. A `%n` writes the number of
characters printed so far through a pointer argument. Bionic refuses it.

## What changes

- **Every `_chk` function the lib imports checks its size**, with bionic's
  rules and bionic's wording. On a failure the port prints one line and
  stops the game, as Android does:
  `[FORTIFY] memcpy: prevented 24-byte write into 23-byte buffer LR=0x…`
- **`%n` is refused** in every formatter (`printf`, `snprintf`,
  `vsnprintf`, `sprintf`, `vsprintf`, the logging calls, `swprintf`):
  `[FORTIFY] %n not allowed on Android`, then stop.
- **One copy routine for the sized formatters.** It truncates to the
  buffer and always ends with a NUL. Output longer than 2 GiB fails with
  `EOVERFLOW`, as in bionic.
- **Plain `sprintf` and `vsprintf` stay unsized, as on Android.** These
  calls carry no buffer size, so there is nothing to check. The compiler
  uses `__vsprintf_chk` whenever it knows the size. The 14.0.1 lib does
  not import plain `vsprintf` (V9) at all.

| Function | Check (bionic's) | Lib call sites |
|---|---|---|
| `__memcpy_chk`, `__memmove_chk`, `__memset_chk` | `n ≤ dst_len` | 100, 4, 4 |
| `__strlen_chk` | `strlen(s) < s_len` | 417 |
| `__strcpy_chk` | `strlen(src) + 1 ≤ dst_len` | 9 |
| `__strcat_chk` | `dst` has a NUL and the result fits | 16 |
| `__strncpy_chk` / `__strncpy_chk2` | `n ≤ dst_len` (and `src` has a NUL within `src_len` when `n > src_len`) | 18 / 32 |
| `__strchr_chk`, `__strrchr_chk` | no read past `s_len` | 7, 2 |
| `__vsnprintf_chk` | `size ≤ dst_len` | 104 |
| `__vsprintf_chk` | `result < dst_len` | 4 |
| `__read_chk` | `count ≤ buf_size`, `count ≤ SSIZE_MAX` | 1 |
| `__fwrite_chk` | `size × count` has no overflow and is `≤ buf_size` | 10 |
| `__FD_SET_chk`, `__FD_ISSET_chk` | `0 ≤ fd < 1024`, set ≥ 128 bytes | 15, 12 |

## Nothing that works on Android should break

- **Same rules as bionic.** The checks use the same comparisons, so a
  call that passes on a phone passes here.
- **"Size unknown" never trips.** The compiler passes `(size_t)-1` when
  it doesn't know a size. In the develified lib that happens at 8 call
  sites (`__FD_SET_chk` 2, `__read_chk` 1, `__strncpy_chk2` 4,
  `__vsnprintf_chk` 1). Every comparison above is false for `-1`, so
  those calls go through, as they do on Android.
- **Every other size is a constant or comes from the caller.** The most
  common are 23 for `__memcpy_chk` (60 of 100 sites; the inline buffer of
  a libc++ string is 23 bytes) and 256 for `__strlen_chk` (205 of 417).
- **Speed.** `memcpy`, `memset`, `memmove` and `strlen` stay pure AArch64
  inside the JIT, with no exit to the host. The check costs one compare
  and one branch (strlen: a few more).

## Since upstream v1.4.0 (32-bit game libs)

Upstream `cc69c45` (merged 2026-12-03) runs 32-bit (ARMv7) libs too. The
checks above apply to them as well:

- On 32-bit, `__memcpy_chk`, `__memmove_chk`, `__memset_chk` and
  `__strlen_chk` are host functions (the 64-bit ones are ARM64 machine
  code). Upstream's skipped the size; ours check it the same way.
- `%n` is refused on both; its argument is skipped at the game's pointer
  size (4 bytes on 32-bit), so later arguments still print right.
- The overflow check of `__fwrite_chk` and the `SSIZE_MAX` of
  `__read_chk` use the game's 32-bit sizes, as bionic does there.
- Sizes and pointers from a 32-bit game are zero-extended, so a "size
  unknown" (`0xFFFFFFFF`) never trips and a negative `fd` stays negative.

Details: [details/pc-bounds-checks-details.md](details/pc-bounds-checks-details.md#7-since-upstream-v140-32-bit-merged-2026-12-03).

## If it trips in a test

A `[FORTIFY]` line followed by a crash means the game did something that
would also crash on Android. Send the full console log. The `LR=` address
is where the lib called the function from.

## Files

`pc_port/port/src/bionic_libc.cpp`, `bionic_libc.h` (test hook),
`tests/test_bionic_vfs.cpp` (`TestFortifyChecks`, `TestArm32PrrChecks`). Every change is marked
`// PRR:`. The S4 file-access work, done in a parallel session, is not
touched.
