# Race Selector P2P: same track and laps, same room: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../selector-p2p.md](../selector-p2p.md). Issue #469. Research:
[`analysis/online-multiplayer.md`](../../analysis/online-multiplayer.md)
"Race Selector P2P mode and the room key". Develified lib: md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`. Encodings checked with llvm-mc and
llvm-objdump. Emulator check: `tools/tests/rr3_selector_p2p_test.py`
(unicorn). Not tested in game.

## 1. How the selector's P2P mode joins a room

1. **Lap slider.** The selector's mode properties (`0x9f636c` for the Σ
   screen, base `screen+0x288`; `0x9f6494..` for the ImGui selector, base
   `+8`) set a "laps slider on" byte (`+0x20` / `+0x28`) and a second
   slider byte after it. Modes above 20, P2P (24) included, get both 0
   (`0x9f63c0` / `0x9f64f4`, `strh wzr`); the screen then disables the
   slider (`0xd98328`: `+0x2a8` → `0x10bd9bc` enable / `0x10bd9d4`
   disable). The slider's value stays at `screen+0x298` (`this+0x10`).
2. **Start.** The selector's start function `0x9f5634(this, mode, track)`
   has a branch for mode 24 (`cmp w1, #0x18` at `0x9f5664`). It needs a
   current car, makes a track holder with the picked track (`0x991eac`,
   `0x992518(…, track)`), stores it in the global whose GOT entry is
   `0x1f6dc20`, and calls `0xf76084(omp)` (online matchmaking). It reads
   no laps; `this` is lost after its first instruction (`0x9f5678`).
3. **Event.** `0xf76084 → 0xf7608c(omp, 1)` goes to one of two builders,
   `0xf761a0` or `0xf766ac`, inside the same call. Both compute

       event = ([omp+0x4c8] % 10) × 1000 + env × 100 + [mp+0x120]

   with `mp = [[game+0x54c0]+0x188]` and `env` from `0xf7a4a8` (0 on our
   hosts). The event goes to the listener (`0xff4528`, `+0x10`) and into
   message 36 `JOIN_PUBLIC_ROOM` (`0xbb1e80`). MP keys rooms by it.
   `0xff4528` also sets the race laps to 1 (`0xff4654`, `SetLaps 0x12e8ec4`,
   `mp+0xf0`).
4. **Why it is random.** In the selector `[omp+0x4c8]` (the OMP race
   slot) is -1, so the base is -1000. `[mp+0x120]` is written only at
   `0x12e33d4`, when an online-mode phone connects to the master server.
   Nothing writes it for the selector: the event is -1000 plus a leftover.
   `mp.log`, 2026-11-08: Tom's phones -1000 and -1000 (met), then -1000
   and -1717590329, -1000 and -1029 (didn't meet). Its other readers
   (`0x12e3204`, `0x12e333c`, `0x12e3894`) only pass `value - 1` on to
   `0xbb13c0`, which stores it (`comm+0x320`).
5. **Race start.** The P2P phones send StartMatch (10626) with the room's
   members (cc.log 15:33–15:55). When CC's answer arrives (`0xf7add4`),
   the phone checks the selector's track holder: if it holds a track
   (`0x991c8c` ≠ -1), that track replaces CC's (`0x12e8ebc`, `mp+0xd8`)
   and the holder is reset; the laps always come from CC's answer
   (`[reply+0x20]` → `0x12e8ec4`, `mp+0xf0`, at `0xf7aeec`). P2P races
   read them back at `0x1005d94..0x1005ddc`. CC answered `laps 3` and
   stored the matches as online results on its own rotation track.

## 2. The patch, v2 (`selector-p2p@v2`; v3 keeps C, D, E)

| Address | Develified | v2 |
|---|---|---|
| `0xf76210` | `ldr w20, [x8, #0x120]` (`b9412114`) | `bl 0x1bb4c88` (A) |
| `0xf766f8` | `ldr w26, [x22, #0x120]` (`b94122da`) | `bl 0x1bb4ccc` (B) |
| `0x9f63c0` | `strh wzr, [x0, #0x20]` (`7900401f`) | `b 0x1c117b0` (C) |
| `0x9f64f4` | `strh wzr, [x19, #0x28]` (`7900527f`) | `b 0x1c117c0` (D) |
| `0x9f5678` | `add x0, x8, #0xa50` (`91294100`) | `bl 0x1c117d0` (E) |
| `0x1bb4c88..0x1bb4d00` | zero padding | A + B (120 bytes) |
| `0x1c117b0..0x1c117e8` | zero padding | C + D + E (56 bytes) |

    ; A, 0x1bb4c88 (builder 1; slot in x9, sign-extended)
    1bb4c88  ldr  w20, [x8, #0x120]       ; the replaced load (laps, from E)
    1bb4c8c  tbnz x9, #63, 1bb4c94        ; slot < 0: the selector
    1bb4c90  ret
    1bb4c94  stp  x29, x30, [sp, #-0x30]!
    1bb4c98  stp  x9, x10, [sp, #0x10]    ; read after the hook
    1bb4c9c  str  x11, [sp, #0x20]
    1bb4ca0  adrp x0, 0x1f6d000
    1bb4ca4  ldr  x0, [x0, #0xc20]        ; the selector's track holder
    1bb4ca8  bl   0x991c8c                ; track id (x20 is callee-saved)
    1bb4cac  and  w20, w20, #0xff
    1bb4cb0  lsl  w20, w20, #4            ; laps × 16
    1bb4cb4  add  w20, w20, w0, lsl #12   ; + track × 4096
    1bb4cb8  neg  w20, w20
    1bb4cbc  ldp  x9, x10, [sp, #0x10]
    1bb4cc0  ldr  x11, [sp, #0x20]
    1bb4cc4  ldp  x29, x30, [sp], #0x30
    1bb4cc8  ret

    ; B, 0x1bb4ccc (builder 2; slot in x27, sign-extended)
    1bb4ccc  ldr  w26, [x22, #0x120]
    1bb4cd0  tbnz x27, #63, 1bb4cd8
    1bb4cd4  ret
    1bb4cd8  stp  x29, x30, [sp, #-0x10]!
    1bb4cdc  adrp x0, 0x1f6d000
    1bb4ce0  ldr  x0, [x0, #0xc20]
    1bb4ce4  bl   0x991c8c
    1bb4ce8  and  w26, w26, #0xff
    1bb4cec  lsl  w26, w26, #4
    1bb4cf0  add  w26, w26, w0, lsl #12
    1bb4cf4  neg  w26, w26
    1bb4cf8  ldp  x29, x30, [sp], #0x10
    1bb4cfc  ret

    ; C, 0x1c117b0 (screen UI; 0x9f636c is a leaf: entered with b)
    1c117b0  cmp  w8, #0x18               ; w8 = the mode
    1c117b4  cset w9, eq
    1c117b8  strh w9, [x0, #0x20]         ; laps slider on for P2P only
    1c117bc  b    0x9f63c4

    ; D, 0x1c117c0 (ImGui UI)
    1c117c0  cmp  w8, #0x18
    1c117c4  cset w9, eq
    1c117c8  strh w9, [x19, #0x28]
    1c117cc  b    0x9f64f8

    ; E, 0x1c117d0 (P2P start; x0 = this, x8 = game)
    1c117d0  ldr  w9, [x0, #0x10]         ; the slider's laps
    1c117d4  ldr  x10, [x8, #0x54c0]
    1c117d8  ldr  x10, [x10, #0x188]      ; mp
    1c117dc  str  w9, [x10, #0x120]       ; read by A/B inside 0xf76084
    1c117e0  add  x0, x8, #0xa50          ; the replaced instruction
    1c117e4  ret

**Registers.** At `0xf76210` the builder still reads x9 (slot), x10 and
x11; every other caller-saved register is dead (`0xf76224` calls
`0xf7a4a8`, no argument). At `0xf766f8` only callee-saved registers are
live (`0xf766fc` calls `0xf7a4a8`). Both builders and `0x9f5634` save x30
in their prologue. At `0x9f63c0` and `0x9f64f4`, w9 is written before it
is read on every later path (`0x9f63ec` / `0x9f6520` `mov w9, #1`). At
`0x9f5678`, x9 and x10 are dead (`0x9f567c` is a call).

**Result.** Selector event = `-1000 + env × 100 - 4096 × track - 16 ×
(laps & 0xff)`:

- same track and laps, same event;
- any other pair at least 16 apart, so MP's ±1 merge for rematches (#280,
  v0.19) can't join them; all below -1000, far from OMP's 5000/5001/6000/
  6001;
- laps 1..99 (with `rr3_race_laps.py`) fit in the 16 × 0xff < 4096 slot.

The slider byte C/D sets is 1 for mode 24 only; every other mode that
reaches the two sites gets 0 as before (3 of the 31 selector modes have
the slider on through other paths, unchanged).

## 2a. v3 (`selector-p2p@v3`, default; #689)

**Why.** v2's hooks A/B take the selector path only when the OMP slot
`[omp+0x4c8]` is below 0. After an OMP race in the same game session the
slot stays set (inferred from a player who landed in a League 1 room with
a selector car), so A/B do nothing and the event is `slot × 1000 + laps`.
For 1 lap that is 5001, an OMP event.

**How.** v3 marks the selector's own matchmaking call and lets the
builders follow the mark instead of the slot:

| Address | Develified | v3 |
|---|---|---|
| `0x9f5700` | `bl 0xf76084` (`94160261`) | `bl 0xfecbb4` (F) |
| `0xf76210` | `ldr w20, [x8, #0x120]` | `bl 0x1bb4c88` (A3) |
| `0xf766f8` | `ldr w26, [x22, #0x120]` | `bl 0x1584628` (B3) |
| `0x9f63c0`, `0x9f64f4`, `0x9f5678` | as v2 | C, D, E as v2 (cave `0x1c117b0`) |
| `0xfecbb4..0xfecbf8` | dead code (benchmark function `0xfec9c4`) | F (17 instructions) |
| `0x1bb4c88..0x1bb4ce0` | zero padding | A3 (22) |
| `0x1584628..0x1584674` | dead code (physics compare `0x1583704`) | B3 (19) |

    ; F, 0xfecbb4 (x23 = the game global's GOT pointer since 0x9f566c; x0 = omp)
    fecbb4  stp  x29, x30, [sp, #-0x10]!
    fecbb8  ldr  x9, [x23]                ; game
    fecbbc  ldr  x9, [x9, #0x54c0]
    fecbc0  ldr  x9, [x9, #0x188]         ; mp
    fecbc4  ldr  w10, [x9, #0x120]        ; the laps E put there
    fecbc8  and  w10, w10, #0xff
    fecbcc  movk w10, #0x5e1e, lsl #16    ; marker on: 0x5e1e00LL
    fecbd0  str  w10, [x9, #0x120]
    fecbd4  bl   0xf76084                 ; matchmaking (the replaced call)
    fecbd8  ldr  x9, [x23]
    fecbdc  ldr  x9, [x9, #0x54c0]
    fecbe0  ldr  x9, [x9, #0x188]
    fecbe4  ldr  w10, [x9, #0x120]
    fecbe8  and  w10, w10, #0xff          ; marker off, whatever happened
    fecbec  str  w10, [x9, #0x120]
    fecbf0  ldp  x29, x30, [sp], #0x10
    fecbf4  ret

    ; A3, 0x1bb4c88 (builder 1; x8 = mp)
    1bb4c88  ldr  w20, [x8, #0x120]       ; the replaced load
    1bb4c8c  lsr  w12, w20, #8
    1bb4c90  mov  w13, #0x1e00
    1bb4c94  movk w13, #0x5e, lsl #16
    1bb4c98  cmp  w12, w13                ; the marker?
    1bb4c9c  b.eq 1bb4ca4
    1bb4ca0  ret                          ; no: as develified
    1bb4ca4  and  w20, w20, #0xff         ; laps
    1bb4ca8  str  w20, [x8, #0x120]       ; marker off
    1bb4cac  stp  x29, x30, [sp, #-0x10]!
    1bb4cb0  adrp x0, 0x1f6d000
    1bb4cb4  ldr  x0, [x0, #0xc20]        ; the selector's track holder
    1bb4cb8  bl   0x991c8c                ; track id
    1bb4cbc  lsl  w20, w20, #4
    1bb4cc0  add  w20, w20, w0, lsl #12
    1bb4cc4  neg  w20, w20                ; -(track × 4096 + laps × 16)
    1bb4cc8  mov  x9, #-1                 ; slot -1 for the builder's % 10:
    1bb4ccc  mov  x10, #-0x66660001       ;   x10 = -1 × 0x66666667
    1bb4cd0  movk x10, #0x9999
    1bb4cd4  mov  x11, #1                 ;   its sign bit
    1bb4cd8  ldp  x29, x30, [sp], #0x10
    1bb4cdc  ret

    ; B3, 0x1584628 (builder 2; x22 = mp, x27 = its slot copy)
    1584628  ldr  w26, [x22, #0x120]
    158462c  lsr  w9, w26, #8
    1584630  mov  w10, #0x1e00
    1584634  movk w10, #0x5e, lsl #16
    1584638  cmp  w9, w10
    158463c  b.eq 1584644
    1584640  ret
    1584644  and  w26, w26, #0xff
    1584648  str  w26, [x22, #0x120]
    158464c  stp  x29, x30, [sp, #-0x10]!
    1584650  adrp x0, 0x1f6d000
    1584654  ldr  x0, [x0, #0xc20]
    1584658  bl   0x991c8c
    158465c  lsl  w26, w26, #4
    1584660  add  w26, w26, w0, lsl #12
    1584664  neg  w26, w26
    1584668  mov  x27, #-1                ; slot -1 (read at 0xf76958)
    158466c  ldp  x29, x30, [sp], #0x10
    1584670  ret

**Registers and timing.**
- **Builder 1:**
  - After `0xf76210` it computes `slot % 10` from x9 (slot), x10 (slot ×
    0x66666667) and x11 (its sign) at `0xf76214..0xf76220`. A3 sets them
    to the values for slot -1, so the base is -1000.
  - The registers A3 writes are otherwise dead (x12, x13; x8 is reloaded
    at `0xf76214`).
- **Builder 2:** it keeps the slot in callee-saved x27 and reads it only at
  `0xf76958` (`mul`) and `0xf76970` (`msub`).
- **Event:** in both builders it is `-1000 + env × 100 - 4096 × track -
  16 × laps` for any slot, the same number v2 sends with slot -1. MP v0.26+
  decodes it as before.
- **One-shot marker:**
  - `0xf76084` calls a builder synchronously (`0xf76110 → 0xf761a0`,
    `0xf76180 → 0xf766ac`), or returns without one when the game isn't
    connected (`0xbb4404` false → `0xf76138`).
  - F strips the marker after the call either way, so it never outlives
    the selector's own call.
  - E runs before the car check at `0x9f5680` (which can skip
    matchmaking), and F only runs at `0x9f5700`, so a start without a car
    leaves no marker.
- **Marker check:** the builders compare `[mp+0x120] >> 8` with `0x5e1e00`.
  Leftovers seen so far (0, 3, 24, -29, -976, 8191124, -1717589329) don't
  match.

## 3. v1 (`selector-p2p`, `--version 1`)

Track only: A1 at `0x1bb4c88` (14 instructions) and B1 at `0x1bb4cc0` (10)
replace `[mp+0x120]` with `-(track × 1024)` (`neg wN, w0, lsl #10`) when
the slot is negative; no C, D or E. Event `-1000 - 1024 × track`. `check`
recognises it; `patch` without `--version` turns it into v3.

## 4. Emulator check

`tools/tests/rr3_selector_p2p_test.py` maps the develified, v1, v2 and v3
libs, stubs `0x991c8c` (returns the holder's track; clobbers x1..x15 as a
real call may), `0xf7a4a8` (env) and, for F, `0xf76084`, and runs the
lib's own code:

- **v3 builders, without the marker:** every slot (-1, 0, 1, 5, 6, 9) and
  leftover (including near-misses `0x5e1d00ff`, `0x5e1f0001`) gives the
  develified event, with no track call and the same registers after the
  hook.
- **v3 builders, with the marker:** any slot and env gives `-1000 + env ×
  100 - 4096 × track - 16 × laps`. Then `[mp+0x120]` holds the laps again,
  builder 1's `w21` (slot % 10) is -1 and builder 2's x27 is -1.
- **v3 F:** the stubbed `0xf76084` sees `0x5e1e0000 | laps` and x0
  unchanged. After it, `[mp+0x120]` is the laps whether a builder consumed
  the marker or not, and the callee-saved registers are unchanged.
  Develified and v2 call it with `[mp+0x120]` untouched.

- builder 1 (`0xf761e8..0xf76244`) and builder 2 (`0xf766d4..0xf76708`):
  OMP slots give the develified event and never ask for the track; slot
  -1 gives v1 `-1000 - 1024 × track` and v2 `-1000 - 4096 × track - 16 ×
  laps` (`[mp+0x120]` as laps), env on top; registers live after the hook
  and callee-saved registers as in develified;
- P2P start (`0x9f5678..0x9f567c`): v2 stores `this+0x10` at `mp+0x120`,
  x0 = game + 0xa50 as before; v1 and develified leave it alone;
- mode properties for all 31 mode indexes, both UIs: v2 turns the laps
  slider on for mode 24 only; v1 = develified;
- `patch` touches only the version's sites and caves, v1 → v3 and v2 →
  v3 give v3 exactly, `--restore` gives develified back (caves 3 and 4
  hold dead code, kept in the tool as `CAVE3_DEVELIFIED` /
  `CAVE4_DEVELIFIED`), one missing site (E in v2, F in v3) is refused;
- v2 events for tracks 0..300 × laps 1..99 are distinct and ≥ 16 apart.

## 5. Untested assumptions

- The selector's track holder still holds the picked track when the join
  event is built (it is reset only at `0xf7ae08`, after StartMatch).
- `this+0x10` holds the slider's laps at P2P start (the change handler
  `0xd98068` writes `screen+0x298` = `this+0x10`), also when the slider was
  just turned on by C.
- `[omp+0x4c8]` is negative in the selector (from the -1000 base in
  `mp.log`) and never negative for OMP races. **Likely wrong after an OMP
  race in the same game session** (#689): the slot seems to stay ≥ 0, so
  A/B do nothing and the event is `slot × 1000 + laps` (5001 for 1 lap),
  an OMP event. MP v0.32 / CC v5.98 isolate every non-OMP event; v3
  (b56) marks the selector's call instead of testing the slot.
- v3: `x23` still holds the game global's GOT pointer at `0x9f5700` (set at
  `0x9f566c`, callee-saved, not written in between in the listing).
- v3: the marker value in `[mp+0x120]` during the call is harmless for its
  other readers (`0x12e3204`, `0x12e333c`, `0x12e3894` pass `value - 1` to
  `comm+0x320`). They aren't expected to run inside the matchmaking call.
- Writing the laps to `mp+0x120` is harmless for its other readers (they
  saw leftovers before).
- Nothing between E and the builder writes `mp+0x120` (the builder runs
  inside the same `0xf76084` call).
