# PC port: `scanf` `%p` and `localeconv` sized for bionic

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes X7 and X8 of the security review of upstream v1.4.0
(../analysis/pc-security-review-v1.4.md),
issue #1223. Every detail and changed line:
[details/pc-libc-sizes-details.md](details/pc-libc-sizes-details.md).
**Untested:** the new test passes on Linux (g++ and clang). The port was
not built for Windows or run.

## What was wrong

The port answers the game lib's C library calls with Windows' own
functions. Two of them hand back data in Windows' sizes rather than
Android's:
- **`scanf` with `%p` (X7, 32-bit libs only).** `%p` reads a pointer.
  Windows stores it as 8 bytes. A 32-bit game lib gives a 4-byte slot,
  so the 4 bytes after it were overwritten with values taken from the
  scanned text.
- **`localeconv` (X8).** It returned Windows' own locale record: a
  Windows address in Windows' layout. A 32-bit lib can't even hold that
  address: it got the low half, pointing somewhere else.

## What changes

- **`%p` on 32-bit is scanned as `%x`.** It reads the same text (hex,
  with or without `0x`) and stores exactly 4 bytes. 64-bit libs, our
  game included, are unchanged.
- **`localeconv` returns Android's "C" locale record**, in Android's
  layout, from the port's own data page (always below 4 GiB). It has a
  `.` decimal point, empty strings for everything else, and "not
  available" (`CHAR_MAX`) for every number, which is what Android's
  `localeconv` always returns. This applies to both 32-bit and 64-bit
  libs. For our 64-bit game the values are the same as before; only the
  record's origin changes.

## If it shows up in a test

Nothing should be visible: number formatting and parsing look the same.
A decimal point that is no longer `.`, or a crash right after start in
the locale code, would point here. Send the console log.

## Files

- `pc_port/port/src/prr_libc_compat.h` (new):
  - `TranslateScanfFmt`, moved from `bionic_libc.cpp` with the `%p`
    change;
  - `FillBionicLconv`.
- `pc_port/port/src/bionic_libc.cpp`: the `scanf` format helper calls the
  header, and the data page holds the two `lconv` records. Every change
  is marked `// PRR:`.
- `pc_port/port/tests/test_libc_compat.cpp` (new), plus its line in
  `CMakeLists.txt`.
