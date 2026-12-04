# PC port: full-strength stack canary

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes X5 of the security review of upstream v1.4.0
(../analysis/pc-security-review-v1.4.md),
issue #1223. Every detail and changed line:
[details/pc-stack-canary-details.md](details/pc-stack-canary-details.md).
**Untested:** the new test passes on Linux (g++ and clang). The port was
not built for Windows or run.

## What was wrong

The game lib protects its stack with a **canary**: a secret value placed
in each function's stack frame and checked before the function returns.
If a buffer overflow overwrites the frame, the value no longer matches
and the game stops instead of jumping wherever the attacker wants. This
only works if the value can't be guessed.

The port sets the value in two places: the `__stack_chk_guard` global,
and each guest thread's TLS slot. Upstream built both as
`(random & ~0xFF) | 0x52523300`. The fixed `0x52523300` forces 10 bits
to 1:
- **32-bit libs** read only the low 32 bits, so 14 random bits were left.
  That is one guess in 16 384.
- **64-bit libs** (our game) kept 46 random bits.

## What changes

- **Every bit is random except the low byte**, which stays 0 (as in
  glibc: a zero byte stops most overflows made by string functions). That
  gives **56 random bits on 64-bit and 24 on 32-bit**, in both places.
- **The value can't be 0 or partly fixed.** A value whose low 32 bits are
  all 0 is drawn again. The chance is about 1 in 16 million.
- **If Windows' random number generator fails, the port stops** with
  `[PRR FATAL] stack canary: the system random number generator failed`.
  Upstream went on silently with a known value (TLS slot) or an all-zero
  one (global), which turns the protection off.

Nothing else changes: the same places, the same offsets, a new value per
thread as before.

## If it shows up in a test

The `[PRR FATAL] stack canary` line at start means Windows' random number
generator failed. Send the console log and the Windows version. Nothing
else is visible: the game behaves exactly as before.

## Files

- `pc_port/port/src/prr_stack_canary.h` (new): the value, shared by both
  places.
- `pc_port/port/src/cpu_dynarmic.cpp`, `pc_port/port/src/bionic_libc.cpp`:
  use it. Every change is marked `// PRR:`.
- `pc_port/port/tests/test_stack_canary.cpp` (new), plus its line in
  `CMakeLists.txt`.
