# AI lap-time bench for a test build (details)

Summary: [../ai-bench.md](../ai-bench.md). Issue #1435. Research:
[`analysis/ai-lap-bench.md`](../../analysis/ai-lap-bench.md). Tool:
`tools/rr3_ai_bench.py` v1 (`ai-bench@v1`), code
`tools/asm/rr3_ai_bench.s`, check `tools/tests/rr3_ai_bench_test.py`.
Library: v14.0.1 arm64, develified (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`). `.text` addresses equal file offsets.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**Test builds only.** Nothing here is tested in game.

## 1. EA's mode, in short

(Full reading: `analysis/ai-lap-bench.md` §1–2.)

- Flag byte `0x1fa0530`, in a static set up by the getter `0xfeb2b8`
  (guard `0x1fa0528`). `0xfeb314` reads the flag.
- `game_DoSetupGameMode` (`0xb088fc`), at `0xb0896c`:

  ```
  b0896c  bl  0xfeb2b8          ; the static
  b08970  bl  0xfeb314          ; w0 = flag
  b08974  tbz w0, #0, ...       ; clear: the race's own mode
  ...                           ; set: new 0x250, AiPerformanceMeasuringMode 0xfeb4a4
  ```

- Race start (`0xfebe60`): for each of the 43 car slots, `0x12f462c(cardesc,
  w25 as float)` builds the car's stats at that upgrade percentage, AI
  skill 100, then AI driving.
- Each lap (`0xfec330` → `0xfec1b4`): `fopen("laptimes.csv", "a")`, one
  line `"%d, %s, %d, %d, %d\n"`.
- End of a profile (`0xfec638`): when more than 42 cars have more than
  one lap, the next profile starts.
- Front-end hook (`0x14c10c8` in `0x14c0338`): with the flag set, `bl
  0xfeb31c` is EA's career stepper.

## 2. Changed words

| Address | Develified | v1 | Why |
|---|---|---|---|
| 0xb0896c | `94138A53` bl 0xfeb2b8 | `bl 0xfee444` | bench_setup decides and stores the flag |
| 0xb08970 | `94138A69` bl 0xfeb314 | `D503201F` nop | w0 is already the answer |
| 0x14c10c8 | `97ECA895` bl 0xfeb31c | `D503201F` nop | career stepper off |
| 0xfec034 | `52A85919` mov w25, #0x42c80000 (100.0) | `2A1F03F9` mov w25, wzr (0.0) | 0 % upgrades: stock stats |
| 0xfec638 | `7100AB1F` cmp w24, #0x2a | `b 0xfec6b4` | never "profile done": Benchmark100 only |
| 0xfec214 | `9438AEB3` bl fopen | `bl 0xfee498` | `laptimes.csv` |
| 0xfec398 | `9438AE52` bl fopen | `bl 0xfee498` | `aiperformancepos.csv` |
| 0xfec458 | `9438AE22` bl fopen | `bl 0xfee498` | `performancenodebynode.csv` |
| 0xfec894 | `9438AD13` bl fopen | `bl 0xfee498` | `aidecisions.csv` |
| 0xb157e0 | `AA1F03F7` mov x23, xzr | `b 0xfee4e4` | bench_pairs: no car-to-car contact |

`0xfec6b4` is where the `cmp` at `0xfec638` goes when the profile isn't
done (the per-frame code goes on).

## 3. The cave

`0xfee444..0xfee514` (52 words), right after `omp-slipstream@v1`
(`0xfee430..0xfee444`), in the dead benchmark filler `0xfedf4c..0xfeeb98`
(`tables/lib-code-caves.csv`, requires nothing). Words from
`tools/asm/rr3_ai_bench.s`, linked with:

```
llvm-mc -triple=aarch64 -filetype=obj rr3_ai_bench.s -o b.o
ld.lld -Ttext=0xfee444 --defsym=GETTER=0xfeb2b8 --defsym=DOC_DIR=0x12a57f0 \
  --defsym=SNPRINTF=0x1e19830 --defsym=FOPEN=0x1e17ce0 --defsym=FLAG=0x1fa0530 \
  --defsym=PAIRS_GO=0xb157e4 --defsym=PAIRS_SKIP=0xb158b0 -e bench_setup -o b.elf b.o
```

### 3.1 bench_setup (0xfee444), from 0xb0896c, x19 = the game

```
fee444  stp  x29, x30, [sp, #-0x10]!
fee448  mov  x29, sp
fee44c  bl   0xfeb2b8              ; x0 = &flag (static set up)
fee450  mov  w9, #0
fee454  mov  w8, #0x10c78
fee45c  ldr  w8, [x19, x8]         ; race mode
fee460  cmp  w8, #0x18             ; OMP: never
fee464  b.eq fee488
fee468  mov  w8, #0x113a0
fee470  ldr  x8, [x19, x8]         ; current event
fee474  cbz  x8, fee488
fee478  ldr  w8, [x8]              ; its id
fee47c  mov  w10, #18130           ; Debug Race Selector event
fee480  cmp  w8, w10
fee484  cset w9, eq
fee488  strb w9, [x0]              ; flag = answer (cleared for any other race)
fee48c  mov  w0, w9
fee490  ldp  x29, x30, [sp], #0x10
fee494  ret
```

The flag is written on every race setup, so a later race that isn't a
selector race clears it again.

### 3.2 bench_fopen (0xfee498), from the four fopen calls

```
fee498  stp  x29, x30, [sp, #-0x130]!
fee4a0  stp  x0, x1, [sp, #0x10]   ; name, mode
fee4a4  bl   0x12a57f0             ; ".../files/doc/"
fee4a8  mov  x3, x0
fee4ac  ldr  x4, [sp, #0x10]
fee4b0  add  x0, sp, #0x20         ; 256-byte buffer
fee4b4  mov  x1, #0x100
fee4b8  adr  x2, "%sai_bench_%s"
fee4bc  bl   0x1e19830             ; snprintf
fee4c0  add  x0, sp, #0x20
fee4c4  ldr  x1, [sp, #0x18]
fee4c8  bl   0x1e17ce0             ; fopen
fee4cc  cbnz x0, fee4dc
fee4d0  adr  x0, "/dev/null"
fee4d4  ldr  x1, [sp, #0x18]
fee4d8  bl   0x1e17ce0             ; fopen
fee4dc  ldp  x29, x30, [sp], #0x130
fee4e0  ret
```

### 3.3 bench_pairs (0xfee4e4), from 0xb157e0

```
fee4e4  adrp x8, 0x1fa0000
fee4e8  ldrb w8, [x8, #0x530]      ; flag
fee4ec  cbnz w8, fee4f8
fee4f0  mov  x23, xzr              ; the replaced instruction
fee4f4  b    0xb157e4              ; pair loop as before
fee4f8  b    0xb158b0              ; past the pair loop
```

`0xb157e0..0xb158b0` is the car pair loop in the physics step `0xb15684`
(`analysis/omp-contact.md`). Wall contact is handled outside it.

### 3.4 Strings

`0xfee4fc` `"%sai_bench_%s"`, `0xfee50a` `"/dev/null"`, padded to
`0xfee514`.

## 4. Patch sites

All ten sites and the cave are in `tables/lib-patch-sites.csv` (variant
`ai-bench-v1`). `rr3_patch_sites.py find` showed them free at design
time; `check` passes with them.

## 5. Test (`tools/tests/rr3_ai_bench_test.py`)

- The cave words match the `.s` file as linked above (when llvm-mc and
  ld.lld are installed).
- `patch` changes only the ten sites and the cave. `contents()` gives
  `ai-bench@v1`.
- Unicorn, from the real call sites:
  - `0xb0896c..0xb08974`: the flag is 1 only for event 18130 when the
    mode is not 0x18; it is 0 for another event, OMP, or no event.
    Develified answers the flag unchanged.
  - `0xfec214`: opens `<doc dir>ai_bench_laptimes.csv`, then `/dev/null`
    when that fails. Develified opens `laptimes.csv`.
  - `0xb157e0`: goes to `0xb157e4` with x23 = 0 when the flag is clear,
    and to `0xb158b0` when it is set.
- A gzipped output, unexpected bytes refused, `--restore` byte for byte.

## 6. Not checked (in game)

- Whether the player's car is one of the 43 slots (AI-driven) or not.
- Whether a Cup builds the mode for each round.
- What `0xfec6b4` onward does at the end of the race, now that the
  profile never ends (inferred: the race ends as a normal race does, or
  waits to be left).
- `car + 0xa90` in the CSV line.
- Whether AI avoidance (`CarAIAvoidance`) still steers around cars
  that it can no longer touch.
