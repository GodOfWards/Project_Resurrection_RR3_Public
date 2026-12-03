# Add VP (detailed)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Every step and every changed byte of the Add VP stopgap. Summary:
[add-vp.md](../add-vp.md). Issue #648. Based on PhilouFox's mod (Discord,
2026-11-13); re-made by Project Resurrection.

`libRealRacing3.so` v14.0.1 arm64, develified build (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). Addresses are file offsets (equal to
the virtual address in `.text` and `.rodata`). Static analysis and
emulator checks only; nothing here was tested in game.

## 1. The add-VP routine and its crash

`0x9b4848` is RoundState's add-VP routine, `(this, amount, type)`:

- type 1 adds `amount` to VP Other (`this+0x98`), type 0 to VP Permanent
  (`this+0x80`), each clamped at `0x7fffffff`, under the game's mutex;
- then, for any type, it calls every listener in a libc++
  `std::list<std::function<…>>` at `this+8`:

```
0x9b4938  ldr  x20, [x19, #0x10]      ; first node
0x9b493c  add  x19, x19, #8           ; the list's sentinel
0x9b4940  cmp  x20, x19
0x9b4944  b.eq 0x9b4968               ; empty list: return
0x9b4948  ldr  x0, [x20, #0x30]       ; the std::function's target (__f_)
0x9b494c  cbz  x0, 0x9b4980           ; empty std::function -> throw
0x9b4950  ldr  x8, [x0]
0x9b4954  ldr  x8, [x8, #0x30]        ; operator()
0x9b4958  blr  x8
0x9b495c  ldr  x20, [x20, #8]         ; next node
0x9b4960  cmp  x20, x19
0x9b4964  b.ne 0x9b4948
0x9b4968  ...                         ; return
0x9b4980  bl   0x9a078c               ; std::__throw_bad_function_call (no return)
```

An empty `std::function` in the list ends in `bl 0x9a078c`, which throws
`bad_function_call`; nothing catches it, so the game crashes. PhilouFox
saw this on every tap of the debug menu's Add VP. Which listener is empty,
and why, was not traced: normal VP awards don't crash (b42 WTT test), so it
is probably a listener a screen registered and left empty, met only when VP
is added from the debug menu (inferred).

Callers of `0x9b4848` (every VP award): the VP reward `0x9d3fd8`
(`Character/Reward_VP.cpp`: series completion, quest goals, WTT/TTC), the
round hub `0xa316e8`, `EventMapScreen` `0xb882a4`, the debug menu's Add VP
`0xa81aa8` and the ImGui round inspector `0x9b43e4`.

## 2. `vp-listener` v1 (`tools/mods/rr3_vp_listener.py`)

One word:

| Site | Develified | Patched |
|---|---|---|
| `0x9b494c` | `b40001a0` `cbz x0, 0x9b4980` | `b4000080` `cbz x0, 0x9b495c` |

An empty listener now goes to the next one. A non-empty listener is called
exactly as before. Same bytes as PhilouFox's lib (both his libs,
`analysis/philoufox-lib.md`).

`contents()` gives `vp-listener`. The tool is in `tools/mods/` (a mod's
change, `tools/mods/README.md`); `rr3_patch_sites.py` and
`rr3_build.py` find it there.

Emulator check (`tools/tests/rr3_vp_listener_test.py`): `0x9b4848` with
type 2 (the counters untouched, only the loop) over a list of three
listeners, non-empty / empty / non-empty. Develified: the first is called,
then the empty one reaches `0x9a078c`. Patched: the first and third are
called, in order, and the routine returns. With all three non-empty, both
libs make the same calls; with an empty list, nothing is called.

## 3. The debug menu's Add VP

`SetupChampionshipCheats` (`0xa7786c`, called from the menu builder at
`0xe27850`) adds two entries per season and round, through the helper
`0xe2f9f8` and so AddCheat `0xe266d8`:

- `Championships|Season [0]|Round [1]|Current VP` (an info row);
- `Championships|Season [0]|Round [1]|Add VP`.

`[0]` and `[1]` are filled in (`0x9a001c`) before the entry is added, so
every label holds its season and round numbers.

Add VP's handler (`0xa81a5c`) finds the round (`0x9ae77c`), reads the
amount with `0xe3b40c(menu, 0, 10000)` = round(top slider × 10,000) (the
slider at `menu+0x534`, the same one AI › Set skill uses) and calls
`0x9b4848(round, amount, 1)` (VP Other) at `0xa81aa8`, then refreshes the
menu (`0xe32728`).

## 4. `trim` v10 (`tools/rr3_debug_menu.py`)

v9 hides every Championships entry: the call `0xe27850` is a `nop`, and no
prefix matches. v10:

1. The call `0xe27850` (`bl 0xa7786c`, `97f14007`) runs again (develified
   word; it was `nop` in v1–v9).
2. A prefix can't pick Add VP alone (the numbers sit in the middle of the
   label), so the filter gets a second list of **(prefix, suffix) pairs**,
   tried when no prefix of the first list matched. One pair:
   `"Championships|Season "` and `"|Add VP"`. A label is kept when it
   starts with the prefix and ends with the suffix (its length from the
   libc++ string: short form `byte0 >> 1`, long form `+8`).
3. Placement: v9's code and prefix list stay in their slice
   `0xfecc00..0xfed000` (218 of 256 words); one word changes, `0xfecc1c`
   `3400018b` `cbz w11, skip` → `34004f2b` `cbz w11, 0xfed600` (pairs).
   The pair check (code and list, 43 words) didn't fit, so it has its own
   slice **`0xfed600..0xfed700`** (64 words, the rest zero) of the dead
   benchmark-table function (cave `0xfec9c4..0xfede6c`,
   `tables/lib-code-caves.csv`; free before, `rr3_patch_sites.py caves`).
   It ends in v9's `skip` (hide) or `keep` (resume AddCheat at `0xe266dc`).

Source: `tools/asm/rr3_debug_menu_filter.s` (sections `.text` and
`.prrpairs`):

```
llvm-mc -triple=aarch64 -filetype=obj rr3_debug_menu_filter.s -o f.o
ld.lld -Ttext=0xfecc00 --section-start=.prrpairs=0xfed600 \
       --defsym=RESUME=0xe266dc -e filter -o f.elf f.o
```

The words are in the tool as `FILTER10` and `PAIRS10`. `--trim-version 9`
writes v9 (no Add VP, `0xfed600..` develified, `0xe27850` `nop`).

Kept by v10 (static entries): the same 44 as v9; Add VP entries are added
at run time, one per season and round.

`problems()` (read by `rr3_build.py patches`, printed by `patch`): trim v10
without `vp-listener` at `0x9b494c` is reported, since Add VP would crash.

Emulator check (`tools/tests/rr3_debug_menu_filter_test.py`): every v9
label as before, plus Add VP labels kept (the template and real-looking
numbers, long strings) and Current VP, Placeholder, `Championships|[0]|[1]`
and near misses (`Add V`, `Add VPs`, `add VP`, `Season1|`, …) hidden; v9
hides them all; `0xe27850` runs in v10 only; `0xfed600..0xfed700` is
develified in every other version.

## 4b. `trim` v11 and v12: 1,000 VP per tap (Tom, 2026-11-20)

v11 changes Add VP's handler (the tap); v12 also its label, which read the
same slider amount (v11 showed "Add VP: <slider amount>" while a tap added
1,000):

| Site | Develified | v11 / v12 |
|---|---|---|
| `0xa81a98` (tap, handler `0xa81a5c`) | `940ee65d` `bl 0xe3b40c` (amount = round(top slider × 10,000)) | `52807d00` `mov w0, #1000` (v11 and v12) |
| `0xa81ba0` (label "Add VP: [0:n]", built from `0xa81b70`) | `940ee61b` `bl 0xe3b40c` | `52807d00` `mov w0, #1000` (v12 only) |

In the handler the next instruction (`mov w1, w0`) passes the amount to
`0x9b4848` with type 1 (VP Other), as before; in the label it is kept in
`w20` and formatted at `0xa81bf8`, so in v12 the entry reads "Add VP: 1,000". The full debug menu (no `trim`) keeps the slider.
`--trim-version 11` writes v11, `--trim-version 10` v10. Emulator check
(`tools/tests/rr3_debug_menu_filter_test.py`): the handler from `0xa81a8c`
to its call of `0x9b4848` gives amount 1000, type 1 in v11 and v12 for any
slider value, and round(slider × 10,000) in v10; the label builder from
`0xa81b88` gives 1000 in v12 and the slider amount in v11 and v10.

## 5. What was not checked

- The menu in game (submenu layout, how many rounds are listed, the slider
  amount on screen).
- That the round the menu names is the one the Round Hub shows.
- What the empty listener belongs to.
