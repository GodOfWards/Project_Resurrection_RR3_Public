# Offline progression gate (M$ daily reset offline): details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../offline-progress.md](../offline-progress.md). Issues #336, #309.
Research: [`analysis/offline-mode.md`](../../analysis/offline-mode.md) §1.
Written by Darkblox (`total-offline-patch` branch), uploaded in PR #239 as
`docs/RR3_Offline_Patch_Documentation.md`; renamed here 2026-11-05 (#336).
The text below is the original write-up, unchanged except for this header.

> **Addresses (read first).** Every address in this document is a **Ghidra
> address** (image base `0x100000`). The **file offset** in `libRealRacing3.so`
> is the Ghidra address minus `0x100000`: the patched function is at file
> offset **`0x1416554`**, not `0x1516554` (that offset is unrelated code).
>
> **Already in develified.** The develified lib (md5 `0e8cc145...`) already
> has this patch: `20 00 80 52 c0 03 5f d6` at file offset `0x1416554`
> (checked 2026-11-04). No Project Resurrection tool writes it. It fixes
> offline M$ resets; it does not stop any network traffic. See
> [`analysis/offline-mode.md`](../../analysis/offline-mode.md) and issue #309.
>
> **Byte check (2026-11-05, #336).** Develified md5
> `0e8cc145c5a8b5d9e8ee9a4cb9483793`, file `0x1416554..0x141655b`:
> `20 00 80 52 c0 03 5f d6`. File `0x141655c..0x141658f` (the dead rest of the
> body) matches the original listing in §3.2. The "original bytes" in §4.3
> (`c8 5a 00 90`, `08 d9 42 f9`) are EA vanilla 14.0.1 and are **not** in any
> lib we have; they come from this write-up only. Listed in
> `tables/lib-patch-sites.csv` as tool `develified`, patch `offline-progress`
> (`HAND` in `tools/rr3_patch_sites.py`).

_Technical documentation — libRealRacing3.so (ARM64)_

# **1\. Summary**

This patch removes an online-connectivity requirement that blocked M\$ (in-game currency) daily-reset earning, and related time-gated features, from working while offline. A single shared gate function was identified and patched to unconditionally return "allowed," restoring offline functionality across every system that relies on it.

| **Target binary**    | `libRealRacing3.so`                                                 |
| -------------------- | ------------------------------------------------------------------- |
| **Architecture**     | `AArch64 (ARM64), little-endian`                                    |
| **Patched function** | `FUN_01516554` (Ghidra `0x01516554`, file offset `0x1416554`)       |
| **Tool used**        | `Ghidra — Patch Instruction, then Export Program`                   |
| **Result**           | `Confirmed working — M$ earning survives daily reset while offline` |

# **2\. Background**

The initial symptom: M\$ could not be earned while offline. Investigation traced this to a "generic M\$ fallback" routine that activates when no internet connection is detected.

A first patch bypassed the IF condition that triggered this fallback. Testing confirmed offline M\$ earning worked — but only until the next daily reset, at which point the restriction returned. This indicated a second, separate connectivity check was enforced specifically around the reset logic.

# **3\. Investigation**

## **3.1 The reset path**

The M\$ daily-reset flow consists of two functions:

- FUN_00acea68 — performs the actual reset: zeroes m_TotalEarnedToday (offset +0xE8) and writes a new m_NextEarnedTodayResetTime (offset +0x100).
- FUN_00aef748 — the gatekeeper that decides whether the reset in FUN_00acea68 should fire at all.

Decompiled logic of FUN_00aef748:

```
void FUN_00aef748(char *param_1, undefined8 param_2)
{
  if (*param_1 == '\0') {
    FUN_00aef7d4(param_1);        // first-run init
    *param_1 = '\x01';
    uVar3 = FUN_01516554(param_2); // permission check
  } else {
    uVar3 = FUN_01516554(param_2); // permission check
  }
  if (((uVar3 & 1) != 0) &&
      (uVar1 = FUN_015163f4(param_2,1),
       *(uint *)(param_1 + 0x360) <= uVar1)) {
    uVar2 = FUN_01516940(param_2);
    FUN_00acea68(param_1 + 0x260, uVar2);  // performs the reset
    return;
  }
  return;
}
```

Reset only proceeds if FUN_01516554 returns true AND the stored reset timestamp has elapsed. FUN_01516554 was therefore the second, separate gate causing the post-reset failure.

## **3.2 FUN_01516554 — the permission check**

Decompiled logic:

```
bool FUN_01516554(long param_1)
{
  if (DAT_020b5521 != '\0') {
    return false;                 // hard kill-switch
  }
  return (DAT_020b5520 & 1) != 0
      || *(char *)(param_1 + 0x40) != '\0';
}
```

Assembly:

```
01516554  adrp  x8, 0x206e000
01516558  ldr   x8, [x8, #0x5b0]      ; -> DAT_020b5521
0151655c  ldrb  w8, [x8]
01516560  cbz   w8, LAB_0151656c
01516564  mov   w0, wzr               ; return false
01516568  ret
LAB_0151656c:
0151656c  adrp  x8, 0x206d000
01516570  ldr   x8, [x8, #0xcf8]      ; -> DAT_020b5520
01516574  ldrb  w9, [x0, #0x40]       ; per-object flag
01516578  ldrb  w8, [x8]
0151657c  and   w8, w8, #0x1
01516580  orr   w8, w8, w9
01516584  cmp   w8, #0x0
01516588  cset  w0, ne
0151658c  ret
```

The function returns true only if a global flag is set, or a per-object byte at offset +0x40 is non-zero. Offline, neither condition reliably held past the reset boundary, causing the block to reappear.

## **3.3 Scope of the function**

Cross-reference analysis found FUN_01516554 called from over 55 locations across the binary, spanning a wide address range — far more than a single M\$-specific check. One sampled caller, FUN_00ad0374, showed the same relative structure offsets used by the M\$ counter (+0xE8 earned-today, +0x100 next-reset-time):

```
uVar8 = FUN_01516554(DAT_020b5518);
if ((uVar8 & 1) == 0) {
  uVar5 = FUN_015163f4(uVar2,1);
  bVar3 = *(uint *)(param_1 + 0x100) <= uVar5;
} else {
  bVar3 = false;
}
```

This indicated FUN_01516554 is a generic, reusable gate for a shared "timed counter / daily-limit" object template — used by M\$ and, by the same pattern, other time-gated systems such as special events. This made it the correct single point of intervention for unlocking offline behavior broadly, rather than patching dozens of individual call sites or per-object flags.

# **4\. The Patch**

Rather than tracing the origin of every global flag and every object's +0x40 byte across 55+ call sites, the function itself was patched to unconditionally return true (1), short-circuiting all of its internal logic for every caller.

## **4.1 Before**

```
01516554  adrp  x8, 0x206e000
01516558  ldr   x8, [x8, #0x5b0]
0151655c  ldrb  w8, [x8]
01516560  cbz   w8, LAB_0151656c
...
```

## **4.2 After**

```
01516554  mov  w0, #0x1     ; 20 00 80 52
01516558  ret              ; c0 03 5f d6
```

All bytes from 0151655c onward remain physically present in the file but are unreachable — the function returns before execution ever reaches them. No other addresses were modified.

## **4.3 Byte-level change**

| **Ghidra address** (file offset) | **Original bytes** | **Original instr.**  | **Patched bytes** | **Patched instr.** |
| ------------------------------ | ------------------ | -------------------- | ----------------- | ------------------ |
| `0x01516554` (`0x1416554`) | `c8 5a 00 90`      | `adrp x8,0x206e000`  | `20 00 80 52`     | `mov w0,#0x1`      |
| `0x01516558` (`0x1416558`) | `08 d9 42 f9`      | `ldr x8,[x8,#0x5b0]` | `c0 03 5f d6`     | `ret`              |

# **5\. Why This Works**

- FUN_01516554 is a pure predicate function — it has no side effects (no writes, no state changes), only reads and returns a boolean. Forcing its return value carries no risk of corrupting state elsewhere.
- Every caller treats a true return as "permission granted." Forcing true therefore grants permission unconditionally, regardless of network state, global flags, or per-object flags.
- Because the function is shared across 55+ call sites following the same timed-counter object pattern, one patch propagates the fix to every system using that pattern (M\$ reset confirmed; other time-gated/event systems expected to follow the same behavior).
- The two-instruction patch (mov + ret) is minimal and fully self-contained within the function's own entry point, leaving the rest of the binary's layout, offsets, and call structure untouched.

# **6\. Method — How the Patch Was Applied**

- Function located and disassembled in Ghidra (AARCH64:LE:64:v8A).
- First two instructions selected for replacement via right-click → Patch Instruction.
- Instruction 1 (0x01516554): adrp x8,0x206e000 → mov w0,#0x1
- Instruction 2 (0x01516558): ldr x8,\[x8,#0x5b0\] → ret
- Patch verified in the Listing view (byte encoding matched expected mov/ret opcodes) and in the Decompiler view (function body reduced to a constant return).
- Modified binary exported via File → Export Program (ELF format).
- Patched libRealRacing3.so placed into lib/arm64-v8a/ inside the decoded APK project.
- APK rebuilt with APKTool, signed, and installed over a clean uninstall of the original app.

# **7\. Testing & Verification**

| **Test**                                | **Expected result**                                   | **Outcome** |
| --------------------------------------- | ----------------------------------------------------- | ----------- |
| `M$ earning while offline (day 1)`      | `Earnings count normally`                             | `Pass`      |
| `M$ earning offline, after daily reset` | `Earnings continue to count (previously failed here)` | `Pass`      |

Note: only M\$ was explicitly verified post-patch. Other systems sharing the same FUN_01516554 gate (e.g. special events) are expected to behave the same way based on the shared code-path analysis in Section 3.3, but have not each been individually confirmed. Recommended follow-up: test each additional offline-target feature individually to confirm.

# **8\. Risk Notes**

- This is a global patch: all 55+ call sites now unconditionally receive "true" from this function, not just the M\$ path. Any legitimate use of this gate to correctly block something offline (by design, e.g. a feature that should genuinely require connectivity) will also be bypassed.
- Not all 55+ callers were individually inspected — only one was sampled to confirm the shared object pattern. Unexpected behavior in an untested system should be traced back to this same function if it appears.
- The original function logic remains physically present in the binary past the ret instruction; it is inert but not removed, so file size and layout are unaffected.