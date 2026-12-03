# Real Racing 3 — Time Trial Lap Count Investigation Handoff

## Purpose

This handoff continues the reverse-engineering investigation into **Real Racing 3 v14.0.1**, specifically the goal of determining how the **Time Trial mode's lap count / race duration is controlled**, with the eventual objective of enabling longer Time Trial sessions.

### Working environment

* Android / Termux
* Working directory: `~/rr3-re`
* Native library: `libRealRacing3.so`
* Architecture: ARM64 / AArch64
* Game version: **v14.0.1**
* Project context: Project Real Resurrection
* No binary patch has been made during this investigation.
* The investigation is deliberately staying on the analysis side until the relevant field/function ownership is established.

---

# 1. Main Objective

The original goal is to find a reliable way to make **Time Trial races last longer**, ideally by increasing the number of laps or otherwise changing the mode's duration.

The investigation started from disassembly around Time Trial code and a suspected field:

```text
[this + 0x24]
```

There is also a suspected function:

```text
0xf1ae8c
```

Earlier investigation suggested that `0xf1ae8c` may be related to the value at `+0x24`, but this has **NOT** been proven to be a lap-count getter.

Likewise:

* `+0x24` has NOT been proven to be the lap count.
* `0xf1ae8c` has NOT been proven to be the Time Trial lap-count getter.
* A generic 1–20 lap setter found elsewhere has NOT been proven to control Time Trial.
* The observed one-lap Time Trial behavior has NOT been proven to originate from this particular native field/function.

The current strategy is therefore to identify the **C++ class hierarchy** first, then establish ownership and semantics of the field/function.

---

# 2. Critical Methodology Rule

Maintain a strict distinction between:

## Confirmed facts

Only claim something as confirmed when it follows directly from:

* disassembly,
* ELF section information,
* relocation records,
* RTTI structures,
* symbol/string addresses,
* or another directly observable binary artifact.

## Hypotheses

Anything involving semantic interpretation should remain explicitly labeled as a hypothesis until verified.

Examples:

* "`+0x24` is the lap count" → **HYPOTHESIS**
* "`0xf1ae8c` returns the lap count" → **HYPOTHESIS**
* "`GameMode` owns the lap count" → **HYPOTHESIS**
* "The Time Trial one-lap behavior comes from `GameMode`" → **HYPOTHESIS**

This distinction is important because the investigation has already encountered misleading address interpretations.

---

# 3. Important Address-Space Correction

One of the earlier mistakes was treating an ELF virtual address as though it were automatically a raw file offset.

For example:

```text
0x1ea3080
```

is a **virtual address / VMA**, not automatically a byte offset suitable for:

```sh
xxd -s 0x1ea3080 ...
```

The relevant section mapping is:

```text
.rodata
VMA:    0x0388000
Offset: 0x0388000
Size:   0x28239c

.data.rel.ro
VMA:    0x1e1aae0
Offset: 0x1e19ae0
Size:   0x1522a0
```

Therefore, for an address inside `.data.rel.ro`, the raw file offset must be calculated as:

```text
file_offset =
    section_file_offset +
    (virtual_address - section_virtual_address)
```

For `0x1ea3080`:

```text
0x1e19ae0 + (0x1ea3080 - 0x1e1aae0)
= 0x1ea2080
```

A raw dump was subsequently attempted at:

```sh
xxd -s 0x1ea2080 -l 0x18 libRealRacing3.so
```

The bytes were zero.

This is **NOT** evidence that the RTTI object is empty. The object is in `.data.rel.ro`, and its pointer fields are populated through relocations at load time.

The investigation therefore switched from raw file bytes to ELF relocation records.

This was the correct approach.

---

# 4. RTTI Investigation

The current breakthrough is that the suspected Time Trial-related RTTI chain can be followed through relocation records.

A `__si_class_type_info` object on this ABI has the relevant conceptual structure:

```text
+0x00  RTTI vtable pointer
+0x08  class-name pointer
+0x10  base-class RTTI pointer
```

The raw file may contain zero placeholders for these fields while relocations specify what gets installed at load time.

---

# 5. RTTI Object at 0x1ea3080

Relocation analysis established:

```text
0x1ea3080  → __cxxabiv1::__si_class_type_info vtable
0x1ea3088  → 0x4f9bae
0x1ea3090  → 0x1e983c8
```

Conceptually:

```text
RTTI @ 0x1ea3080
│
├── +0x00 → __si_class_type_info vtable
├── +0x08 → 0x4f9bae
│           └── class-name string
│
└── +0x10 → 0x1e983c8
            └── base-class RTTI
```

The relocation output also showed a nearby reference:

```text
0x1ea30b8 → 0xf1ae8c
```

inside a nearby vtable-related structure.

This strengthens the possibility that `0xf1ae8c` is a virtual function belonging to the relevant class hierarchy, but this remains a **hypothesis**.

Do **not** yet call it the lap-count function.

---

# 6. RTTI Object at 0x1e983c8

The base pointer from `0x1ea3080` led to:

```text
0x1e983c8
```

Relocation inspection showed:

```text
0x1e983c8  → __si_class_type_info vtable
0x1e983d0  → 0x4f0748
0x1e983d8  → 0x1e56a38
```

So:

```text
RTTI @ 0x1e983c8
│
├── +0x00 → __si_class_type_info vtable
├── +0x08 → 0x4f0748
│           └── class-name string
│
└── +0x10 → 0x1e56a38
            └── base-class RTTI
```

The class-name pointer was resolved with:

```sh
strings -tx libRealRacing3.so | grep -i '4f0748'
```

Output:

```text
4f0748 8GameMode
```

Therefore this is **CONFIRMED**:

> `0x1e983c8` is the RTTI object for `GameMode`.

The current hierarchy is consequently:

```text
[Time Trial-related class / RTTI]
          │
          ▼
RTTI @ 0x1ea3080
          │
          ▼
GameMode RTTI @ 0x1e983c8
          │
          ▼
Base RTTI @ 0x1e56a38
```

The exact class name represented by `0x1ea3080` has **not yet been decoded**, so it should not yet be formally labeled `TimeTrialMode` solely from this chain.

---

# 7. Why GameMode Is Important

The discovery that the chain reaches:

```text
GameMode
```

is significant.

It means the suspected Time Trial object appears to inherit, directly or indirectly, from a class called `GameMode`.

This gives us a much stronger route for understanding:

```text
[this + 0x24]
```

and:

```text
0xf1ae8c
```

Rather than blindly searching all occurrences of offset `0x24`, we can determine:

1. What class owns the field.
2. Whether it is initialized in `GameMode`.
3. Whether Time Trial inherits it.
4. Which virtual function accesses it.
5. Whether that function has any relationship to lap count, race duration, or another mode parameter.

Do **not** assume that a common field in `GameMode` is necessarily lap count.

---

# 8. Current Unresolved Base: 0x1e56a38

The next RTTI pointer from `GameMode` is:

```text
0x1e56a38
```

This is the immediate next object in the inheritance chain.

The next command to run when resuming is:

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "0000000001e56a38" && $1 <= "0000000001e56a58"'
```

This should expose the three relevant RTTI fields, conceptually:

```text
0x1e56a38  → RTTI vtable
0x1e56a40  → class-name pointer
0x1e56a48  → base RTTI pointer
```

The class-name pointer should then be resolved using:

```sh
strings -tx libRealRacing3.so | grep -i '<address>'
```

where `<address>` is the relocated class-name pointer.

---

# 9. Previous Commands and What They Established

## Section mapping

Command:

```sh
readelf -SW libRealRacing3.so | grep -E '\.rodata|\.data.rel.ro'
```

Relevant output:

```text
[10] .rodata           PROGBITS        0000000000388000 388000 28239c 00 AMS  0   0 4096
[16] .data.rel.ro      PROGBITS        0000000001e1aae0 1e19ae0 1522a0 00  WA  0   0 16
```

## Class-name lookup

Command:

```sh
strings -tx libRealRacing3.so | grep -i '4f0748'
```

Output:

```text
4f0748 8GameMode
```

This confirms the class represented by RTTI `0x1e983c8`.

## RTTI relocation lookup

Command:

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "0000000001e983c8" && $1 <= "0000000001e983e0"'
```

Output:

```text
0000000001e983d0  0000000000000403 R_AARCH64_RELATIVE                4f0748
0000000001e983d8  0000000000000403 R_AARCH64_RELATIVE                1e56a38
0000000001e983c8  0000000600000101 R_AARCH64_ABS64        0000000000000000 _ZTVN10__cxxabiv120__si_class_type_infoE + 10
```

Interpretation:

```text
0x1e983c8 → __si_class_type_info
0x1e983d0 → 0x4f0748
0x1e983d8 → 0x1e56a38
```

---

# 10. The Earlier Wrong Command

This command:

```sh
readelf -rW libRealRacing3.so | grep -i -B2 -A8 '1e983c8 0000000600000101'
```

returned nothing.

This is not a problem. The more robust range-based `awk` query worked and produced the required information.

Do not spend time trying to force the original grep to work.

---

# 11. Address Interpretation Warning

The following distinction must remain explicit.

## ELF VMA / runtime address

Example:

```text
0x1ea3080
```

This is the address used by the ELF/disassembler/relocation analysis.

## Raw file offset

For `.data.rel.ro`, the corresponding raw file offset for `0x1ea3080` was:

```text
0x1ea2080
```

Using:

```text
0x1e19ae0 + (0x1ea3080 - 0x1e1aae0)
```

Raw dumps should use the calculated file offset, not automatically the VMA.

Also remember that `.data.rel.ro` contains relocation-sensitive pointers, so zero values in the raw file can be expected even when the runtime object is populated.

---

# 12. Original Time Trial / Lap Investigation Context

The broader investigation started from disassembly involving Time Trial mode and a possible field:

```text
[this + 0x24]
```

There was also a suspected function at:

```text
0xf1ae8c
```

Earlier observations suggested a relationship between the function and that field.

However, the following are still **hypotheses**:

```text
[this + 0x24] == lap count
0xf1ae8c == lap-count getter
Time Trial one-lap behavior == value at +0x24
```

There was also an earlier generic setter with an apparent range of 1–20 laps. It is **NOT established** that this setter is used by Time Trial.

The investigation should therefore avoid prematurely patching any of these locations.

---

# 13. Why We Are Following RTTI Instead of Patching Now

A naive approach would be:

```text
find store/load at +0x24
→ change value
→ test
```

This is risky because the same offset can mean different things in different C++ classes, and because the relevant object may inherit the field from a base class.

The RTTI approach gives us:

```text
Time Trial class
    ↓
base class
    ↓
GameMode
    ↓
its base class
```

From there we can correlate:

* constructors,
* virtual tables,
* virtual functions,
* field accesses,
* initialization stores,
* and callers.

This should substantially reduce false positives.

---

# 14. Investigation Strategy After Identifying 0x1e56a38

Once the class represented by `0x1e56a38` is identified:

## Step A — Resolve the entire inheritance chain

Continue:

```text
0x1ea3080
    ↓
0x1e983c8 = GameMode
    ↓
0x1e56a38 = [unknown]
    ↓
...
```

Continue until the chain reaches a normal `__class_type_info` base or another meaningful game class.

Do not assume the first base is the only relevant parent.

## Step B — Identify the top RTTI class name

Resolve:

```text
0x1ea3088 → 0x4f9bae
```

using:

```sh
strings -tx libRealRacing3.so | grep -i '4f9bae'
```

This should tell us exactly what class `0x1ea3080` represents.

This is important because we currently know only that it is the RTTI object at the top of this chain, not its exact name.

## Step C — Inspect vtables

Once the class is named, locate its vtable and inspect the virtual entries.

The earlier evidence showed a nearby pointer involving:

```text
0xf1ae8c
```

Determine:

* which vtable contains it,
* its slot/index,
* whether it is inherited or overridden,
* and which class's vtable owns the entry.

## Step D — Inspect `0xf1ae8c`

Disassemble it and determine its actual behavior.

Questions:

* Does it load `[this + 0x24]`?
* Does it return the field directly?
* Does it transform it?
* Does it access another object?
* What is its calling convention?
* What callers invoke it?
* Is it called during Time Trial initialization?
* Is it called when displaying/starting a race?
* Is it used for laps, duration, scoring, or something else?

Only after this should it be associated with lap count.

## Step E — Locate initialization of `+0x24`

Find constructors for the relevant class hierarchy.

Look for stores such as:

```asm
str wN, [x0, #0x24]
```

or equivalent ARM64 instructions.

Determine:

* which constructor writes it,
* what value is written,
* whether Time Trial overrides it,
* whether `GameMode` initializes it,
* whether the value changes later,
* and whether it is per-mode or generic.

## Step F — Trace the value into Time Trial behavior

If `+0x24` looks promising, follow references to the value.

Ideally establish a complete chain:

```text
configuration / initialization
        ↓
field at +0x24
        ↓
getter / virtual method
        ↓
Time Trial setup
        ↓
race/lap system
```

Only then consider a patch.

---

# 15. Useful Commands

## Identify class-name strings

```sh
strings -tx libRealRacing3.so | grep -i '<address>'
```

Example:

```sh
strings -tx libRealRacing3.so | grep -i '4f0748'
```

## Inspect relocation range

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "START" && $1 <= "END"'
```

Example:

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "0000000001e56a38" && $1 <= "0000000001e56a58"'
```

## Inspect section mapping

```sh
readelf -SW libRealRacing3.so | grep -E '\.rodata|\.data.rel.ro'
```

## Search relocation references

```sh
readelf -rW libRealRacing3.so | grep -i 'ADDRESS'
```

## Raw file dump

Only after converting VMA → file offset:

```sh
xxd -s FILE_OFFSET -l LENGTH libRealRacing3.so
```

Do **not** assume VMA equals file offset.

---

# 16. Current Evidence Tree

The strongest current representation is:

```text
                         [unknown class]
                               │
                               │ RTTI
                               ▼
                        0x1ea3080
                               │
                               │ +0x10
                               ▼
                    0x1e983c8 = GameMode
                               │
                               │ +0x10
                               ▼
                        0x1e56a38
                               │
                               ▼
                         [unknown base]
```

The top RTTI object has:

```text
0x1ea3080
├── +0x00 → __si_class_type_info vtable
├── +0x08 → 0x4f9bae → [unknown class-name string]
└── +0x10 → 0x1e983c8 → GameMode
```

GameMode RTTI has:

```text
0x1e983c8
├── +0x00 → __si_class_type_info vtable
├── +0x08 → 0x4f0748 → "8GameMode"
└── +0x10 → 0x1e56a38
```

Separate nearby evidence:

```text
0xf1ae8c
```

appears in nearby vtable-related relocation evidence and remains a candidate for a virtual method involved in the relevant class hierarchy.

---

# 17. Facts vs. Hypotheses

## Confirmed facts

1. The native library is `libRealRacing3.so`.
2. It is an AArch64 ELF.
3. `0x1ea3080` is associated with a `__si_class_type_info` RTTI object.
4. Its RTTI structure contains:

   * vtable pointer,
   * name pointer `0x4f9bae`,
   * base RTTI pointer `0x1e983c8`.
5. `0x1e983c8` is itself a `__si_class_type_info` RTTI object.
6. Its name pointer is `0x4f0748`.
7. `strings -tx` resolves `0x4f0748` to:

   ```text
   8GameMode
   ```
8. `0x1e983c8` therefore represents `GameMode`.
9. `GameMode`'s immediate base RTTI pointer is `0x1e56a38`.
10. `0x1ea3080` is located in `.data.rel.ro`.
11. Raw `.data.rel.ro` pointer fields can be zero in the file because they are populated by relocations at load time.
12. `0xf1ae8c` appears in nearby vtable-related relocation evidence.
13. No binary patch has been made during this investigation.

## Hypotheses

1. The RTTI object at `0x1ea3080` is the Time Trial mode class.
2. `0xf1ae8c` is a relevant virtual method of that class hierarchy.
3. `0xf1ae8c` reads `[this + 0x24]`.
4. `[this + 0x24]` represents lap count.
5. The value at `+0x24` controls Time Trial duration.
6. The one-lap behavior is caused by this field.
7. The generic 1–20 lap setter previously found is used by Time Trial.

None of these hypotheses should be treated as confirmed until the relevant class, vtable, function, and field semantics are established.

---

# 18. Important Corrections Already Made

## Correction 1 — VMA vs. file offset

Initial raw dumping at:

```text
0x1ea3080
```

was wrong because that was a virtual address.

Correct `.data.rel.ro` file offset:

```text
0x1ea2080
```

## Correction 2 — zero raw bytes do not invalidate the RTTI object

The raw bytes at the corrected file offset were zero because the object contains relocation-dependent pointers.

The relocation table is therefore the authoritative source for reconstructing the runtime pointer values.

## Correction 3 — `0x1e983c8` is now known to be GameMode

It is no longer an unknown base RTTI object.

## Correction 4 — don't call `0x1ea3080` TimeTrialMode yet

The object is clearly part of the relevant hierarchy, but its class-name string at:

```text
0x4f9bae
```

has not yet been resolved.

It may indeed be the Time Trial class, but that should be verified rather than assumed.

---

# 19. Immediate Next Action

When resuming, run exactly:

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "0000000001e56a38" && $1 <= "0000000001e56a58"'
```

Paste the complete output.

Then:

1. Resolve the class-name pointer from `0x1e56a40`.
2. Resolve the base pointer from `0x1e56a48`.
3. Continue the RTTI chain.
4. Separately resolve `0x4f9bae` to identify the class represented by `0x1ea3080`.
5. Once the class identity is established, inspect its vtable and the `0xf1ae8c` candidate.
6. Only after the class/function relationship is clear, investigate `+0x24`.

---

# 20. Desired End State

The investigation should eventually produce a defensible statement like one of these.

## Successful identification

```text
TimeTrialMode
    ↓
GameMode
    ↓
...
    ↓
constructor initializes +0x24 to N
    ↓
virtual function F reads +0x24
    ↓
Time Trial setup consumes F()
    ↓
+0x24 is lap count
```

If that chain is proven, then a patch can be designed deliberately.

## Or, if the hypothesis is wrong

We may instead discover:

```text
+0x24 = some unrelated GameMode property
```

or:

```text
0xf1ae8c = unrelated virtual function
```

or:

```text
Time Trial lap count is configured elsewhere
```

That is still a successful result because it eliminates a false lead and points the investigation toward the actual owner of the lap configuration.

---

# 21. Do Not Patch Yet

The current investigation has reached the point where the class hierarchy is becoming concrete.

The correct next move is **more identification, not modification**.

Do not patch:

```text
0xf1ae8c
[this + 0x24]
the generic 1–20 lap setter
```

until the relationship between these elements and Time Trial lap behavior is directly demonstrated.

The goal is not merely to find a value that makes the game behave differently once. The goal is to identify the actual mechanism so the eventual modification is reliable and reproducible.

---

# 22. Session Resume Checklist

When starting a new session:

```text
[ ] Enter ~/rr3-re
[ ] Confirm libRealRacing3.so is present
[ ] Run RTTI relocation query for 0x1e56a38
[ ] Identify GameMode's base class
[ ] Resolve 0x4f9bae (name of RTTI @ 0x1ea3080)
[ ] Continue inheritance chain if useful
[ ] Locate relevant vtable
[ ] Establish ownership/slot of 0xf1ae8c
[ ] Disassemble 0xf1ae8c
[ ] Trace callers
[ ] Find initialization of +0x24
[ ] Determine semantic meaning of +0x24
[ ] Determine whether it controls Time Trial laps
[ ] Only then design a patch
```

---

# 23. Short Resume Summary

We are reverse-engineering **Real Racing 3 v14.0.1** to find how Time Trial lap count/duration is controlled.

The strongest current lead is the C++ RTTI hierarchy.

Confirmed:

```text
RTTI @ 0x1ea3080
    ↓
RTTI @ 0x1e983c8 = GameMode
    ↓
RTTI @ 0x1e56a38 = unknown base
```

`GameMode` was confirmed by:

```sh
strings -tx libRealRacing3.so | grep -i '4f0748'
```

which returned:

```text
4f0748 8GameMode
```

The next command is:

```sh
readelf -rW libRealRacing3.so | awk '$1 >= "0000000001e56a38" && $1 <= "0000000001e56a58"'
```

We also have a nearby candidate virtual function:

```text
0xf1ae8c
```

and a suspected field:

```text
[this + 0x24]
```

but neither has yet been proven to represent lap count.

**Do not patch yet. Continue resolving the class hierarchy and function/field semantics first.**
