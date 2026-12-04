# PC port: `scanf` `%p` and `localeconv` sized for bionic (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-libc-sizes.md](../pc-libc-sizes.md). Issue #1223, review
findings X7 and X8
(../../analysis/pc-security-review-v1.4.md).
Base: `main` at `24a9ae0`.

## 1. X7: `%p` in `sscanf`, `vsscanf`, `fscanf`

**Before.** In `bionic_libc.cpp`, the lambda `translate_scanf_fmt(fmt)`
(captures `a32`) rewrote bionic length modifiers to MSVC's and counted
pointer arguments. Every conversion letter after the modifiers was
copied as is. The callers (`sscanf`, `vsscanf`, `fscanf`) then pass up
to 16 guest pointers to MSVC's `sscanf`/`fscanf`. MSVC's `%p` stores a
`void*`, which is 8 bytes. A 32-bit guest's `void*` slot is 4 bytes.

**After.**
- The lambda's body moved unchanged to
  `prr_libc::TranslateScanfFmt(fmt, a32)` in the new
  `prr_libc_compat.h`. The lambda now just calls it, so the three
  callers are untouched.
- The one change: when `a32` and the conversion letter is `p`, it emits
  `x` instead.
- MSVC's `%x` stores an `unsigned int` (4 bytes) and accepts the same
  input as bionic's `%p`: hex digits with an optional `0x`/`0X` prefix,
  as `strtoul(…, 16)` does.
- Width (`%8p`) and suppression (`%*p`) carry over: they come before the
  letter and are copied unchanged.
- 64-bit guests keep `%p`, since MSVC's 8 bytes match.

Not changed (on both paths, as before):
- `%ls`/`%lc`/`%l[`: MSVC `wchar_t` is 2 bytes, Android's is 4.
- `%Lf`: Android 64-bit `long double` is 16 bytes, MSVC's 8.

## 2. X8: `localeconv`

**Before:**
`fn("localeconv", … c.SetX(0, reinterpret_cast<uint64_t>(std::localeconv())))`.
That is MSVC's `lconv*`: a pointer into the UCRT's data, normally above
4 GiB. A 32-bit guest got it truncated by `SetX`. The layout is MSVC's,
which adds `wchar_t*` fields at the end.

**After:**
- `BionicDataPage` gains `lconv64[96]`, `lconv32[56]`, `lconv_dot[2]`
  (`"."`) and `lconv_empty[1]` (`""`). The page is now 2368 bytes; the
  `static_assert` limit is 4096.
- The `BionicRuntime` constructor fills both records with
  `prr_libc::FillBionicLconv(out, ptr_size, dot, empty)`.
- `localeconv` returns `lconv32` on a 32-bit guest and `lconv64` on a
  64-bit one. The data page comes from `cpu_.AllocVirtual`, so it is in
  the arena below 4 GiB on 32-bit.

The layout of bionic's `struct lconv` (`libc/include/locale.h`):

| Offset (64-bit / 32-bit) | Fields | "C" value |
|---|---|---|
| 0 / 0 | `decimal_point` | `"."` |
| 8 / 4 … 72 / 36 | `thousands_sep`, `grouping`, `int_curr_symbol`, `currency_symbol`, `mon_decimal_point`, `mon_thousands_sep`, `mon_grouping`, `positive_sign`, `negative_sign` | `""` |
| 80 / 40 … 93 / 53 | `int_frac_digits`, `frac_digits`, `p_cs_precedes`, `p_sep_by_space`, `n_cs_precedes`, `n_sep_by_space`, `p_sign_posn`, `n_sign_posn`, `int_p_cs_precedes`, `int_n_cs_precedes`, `int_p_sep_by_space`, `int_n_sep_by_space`, `int_p_sign_posn`, `int_n_sign_posn` | `CHAR_MAX` (127) |
| 94-95 / 54-55 | padding | 0 |

These are the C standard's "C" locale values, and what bionic's
`localeconv()` returns (bionic supports only the C/POSIX locales for
these). The port's `setlocale` already always answers `"C"`. For the
64-bit game, MSVC's "C" `lconv` had the same values in the first 10
pointers and 8 chars, so nothing visible changes.

## 3. Test

`pc_port/port/tests/test_libc_compat.cpp`, built by `CMakeLists.txt` as
`test_libc_compat`. It is plain C++17 and runs on any compiler:

```
cd pc_port/port
g++ -std=c++17 -Isrc tests/test_libc_compat.cpp -o test_libc_compat && ./test_libc_compat
```

It checks:
- **`%p`:**
  - on 32-bit it becomes `%x`, with width and `*`;
  - on 64-bit it stays `%p`.
- **Upstream's rewrites are unchanged** (`%ld`, `%zd`, `%td`, `%jd`,
  `%lld`, `%hh`, `%[`, `%%`, `%n`, null format), on both widths.
- **The translated `%x` through `sscanf`:**
  - it reads `0x1234abcd` and `deadbeef`;
  - the 4 bytes after the slot stay untouched.
- **`FillBionicLconv`:**
  - the sizes are 96 and 56;
  - the pointer fields hold the two addresses;
  - the 14 char fields hold `CHAR_MAX`;
  - the padding is 0.

Run 2026-12-03 on Linux with g++ and clang++: all checks passed. The test
uses `-Wno-format` because the formats are built at run time.
`bionic_libc.cpp` itself was not compiled (it needs Windows headers). The
data page size was checked by compiling the struct on its own: 2368
bytes. Not built with MSVC, not run in the port.

## 4. Files

- `pc_port/port/src/prr_libc_compat.h` (new)
- `pc_port/port/src/bionic_libc.cpp`:
  - one include;
  - the `translate_scanf_fmt` lambda body;
  - the data page fields and their constructor fill;
  - the `localeconv` handler.
- `pc_port/port/tests/test_libc_compat.cpp` (new)
- `pc_port/port/CMakeLists.txt` (the test target)

## 5. Untested assumptions

- The `struct lconv` layout above matches bionic's header, field for
  field. It was taken from the bionic/OpenBSD header as remembered, not
  re-read in this session. The C standard fixes the first 10 pointers and
  the first 8 chars; the order of the C99 `int_*` fields is the one to
  double-check.
- MSVC's `%x` in `scanf` accepts a `0x` prefix (the C standard requires
  it; glibc does it, as the test shows).
