# PC port: full-strength stack canary (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-stack-canary.md](../pc-stack-canary.md). Issue #1223,
review finding X5
(../../analysis/pc-security-review-v1.4.md).
Base: `main` at `94c7a94`. Not touched: everything outside the files
listed in §4.

## 1. The two sites

| Site | Who reads it | Before | After |
|---|---|---|---|
| `cpu_dynarmic.cpp`, `CpuRuntime::GetOrCreateThreadState()` (`:1231-1234` before, `:1232-1233` after) | the TLS slot: 64-bit `TPIDR_EL0 + 0x28` (`kStackCanaryOffset`), 32-bit `TPIDRURO + 0x14`; one value per guest thread | `BCryptGenRandom` (status ignored), `(c & ~0xFF) \| 0x52523300`, a fixed fallback `0x52523343414E4100` if 0 | `prr_canary::MakeStackCanary()` |
| `bionic_libc.cpp`, `BionicRuntime::BionicRuntime()` (`:1264-1266` before, `:1265-1266` after) | the `__stack_chk_guard` data symbol (`stack_chk_guard64` for 64-bit libs, `stack_chk_guard32` = low 32 bits for 32-bit libs); one value per run | the same formula, no fallback (all zero if the RNG failed) | `prr_canary::MakeStackCanary()` |

Both files include `prr_stack_canary.h` right after `<bcrypt.h>` (line 5
and line 19), since the header's Windows part uses `BCryptGenRandom`.

Entropy, by what the guest reads:

| Guest | Before | After |
|---|---|---|
| 64-bit (`arm64-v8a`, our game) | 56 random bits minus 10 forced to 1 = 46 | 56 |
| 32-bit (`armeabi-v7a`) | 24 minus 10 = 14 | 24 |

Where the 10 come from: `0x52523300` sets bits 8-31 at `0x52`, `0x52`,
`0x33` (3 + 3 + 4 bits). All of them lie inside the low 32 bits, which is
why 32-bit guests lost most of theirs.

## 2. `prr_stack_canary.h`

Namespace `prr_canary`. The part with no Windows dependency:

- `FromRandom(r)` returns `r & ~0xFF`: only the low byte is cleared.
  Bionic itself fills the guard from `AT_RANDOM` without a zero byte.
  glibc clears the low byte. We keep the zero byte (the review's
  proposal): it costs 8 bits and stops string-function overflows from
  copying past the canary.
- `Usable(c)` is true when `c & 0xFFFFFFFF` is non-zero. The low 32 bits
  are the 32-bit guard, and a non-zero low half also makes the 64-bit
  value non-zero.
- `Make(fill)` draws up to 8 times until `Usable` holds. It returns 0
  when `fill` reports failure, or after 8 unusable draws (chance
  2^-192).

The `_WIN32`-only part:

- `MakeStackCanary()` calls `Make` with `BCryptGenRandom(nullptr, …,
  BCRYPT_USE_SYSTEM_PREFERRED_RNG)`, treating `NTSTATUS < 0` as failure
  (`NT_SUCCESS`).
- On 0 it prints
  `[PRR FATAL] stack canary: the system random number generator failed`
  and calls `std::abort()`. This replaces upstream's silent fallbacks:
  the fixed `0x52523343414E4100` (TLS) and an all-zero guard (global).

## 3. Test

`pc_port/port/tests/test_stack_canary.cpp`, built by `CMakeLists.txt` as
`test_stack_canary`. It is plain C++17 and runs on any compiler:

```
cd pc_port/port
g++ -std=c++17 -Isrc tests/test_stack_canary.cpp -o test_stack_canary && ./test_stack_canary
```

It checks:
- `FromRandom` clears only the low byte and adds no constant;
- `Usable` refuses values whose low 32 bits are 0;
- `Make` redraws unusable values, stops at the first failed draw, and
  gives up after 8 unusable ones;
- over 4096 draws, all 56 upper bits take both values (24 of them in the
  32-bit guard).

Run 2026-12-03 on Linux with g++ and clang++ (`-Wall -Wextra`, no
warnings): all checks passed. The `_WIN32` part was compiled and run
once on Linux against a stub `BCryptGenRandom`: a working stub gives a
value with low byte 0, and a failing one aborts with the message above.
Not built with MSVC, not run in the port.

## 4. Files

- `pc_port/port/src/prr_stack_canary.h` (new)
- `pc_port/port/src/cpu_dynarmic.cpp` (one include, the TLS site)
- `pc_port/port/src/bionic_libc.cpp` (one include, the global site)
- `pc_port/port/tests/test_stack_canary.cpp` (new)
- `pc_port/port/CMakeLists.txt` (the test target)

## 5. Untested assumptions

- 32-bit Android libs read the global `__stack_chk_guard` and 64-bit
  ones the TLS slot, as in the review. Either way both now hold
  full-entropy values.
- `BCryptGenRandom` with `BCRYPT_USE_SYSTEM_PREFERRED_RNG` doesn't fail
  on supported Windows versions, so the new abort never fires in
  practice.
