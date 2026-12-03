# AI Skill "Dead" ignored in career races (issue #911)

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Develified `libRealRacing3.so` (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`),
static analysis only, plus b57's `settings@v5` words from
`tools/rr3_debug_menu.py`. 2026-11-18.

## Report

Tom, b57-stable: debug menu › AI › AI Skill set to **Dead** before a normal
career event; the AI cars drove at **normal pace**. Expected: Dead AI cars
don't leave the grid (`docs/ai-difficulty.md`).

## How Dead works (develified)

| Address | What |
|---|---|
| `0x1f815f0` (GOT `0x1f6fca8`) | global AI Skill: `-1` None, `-2` Dead, `0` Easy, `100` Hard |
| `0xbd3b68` / `0xbd3b78` | set / get global (only setter caller: menu handler `0xa685b0`) |
| `0xbd3b90` | effective override: per-car `car+0x738+0x0` if not `-1`, else the global |
| `0xbd3bb4` | driving skill: effective `-2` gives `0`, `-1` gives `car+0x738+0x8` |
| `0xc2d77c` SetDriving | with effective `-2` and not player-controlled (`+0x45b`), returns without setting `+0x459/+0x45a` |

- The only per-car override writer is `0xb0a9f4` (`bl 0xbd3b88`, value `-2`).
- `+0x459/+0x45a` are written only by `SetDriving` (`0xc2d7b0`, `0xc2d7b4`).

So with the global at `-2`, an AI car can neither drive nor get a skill
above 0. Normal pace means the global was **not** `-2` at the grid.

## Cause: our settings loader

Part `settings` hooks the last `ret` of `0x12f1130` (`0x12f1c0c` →
`b 0xe2f320`, `settings_load`). `0x12f1130` has two callers:

| Caller | Function strings | Path |
|---|---|---|
| `0x13a2038` | `SaveManager.cpp:387`, "SaveManager should only be updated from the main thread.", `player_profile` | update/save |
| `0x13a5260` | `SaveManager.cpp:912`, "You can not load save data on a non main thread.", `player_profile`, `character` | load |

`settings_load` therefore runs after every profile save as well as at start.
v3–v5 (#168) do:

```
e2f370  ldp   w9, w11, [sp, #32]   ; saved AI Skill, Race Selector
e2f374  cmn   w9, #2
e2f378  csinv w9, w9, wzr, ne      ; -2 -> -1
e2f37c  ldr   x8, [x10, #0xca8]    ; GOT 0x1f6fca8
e2f380  str   w9, [x8]             ; AI Skill
```

The setter writes Dead (`-2`) to the file; the next profile save (going
into an event saves the profile) reloads it as None. Builds b39..b57 are
affected: a Dead set in the menu never held into a career race.

Not proven: that entering a career event is the save that resets it. In-game
check, no build (#259): set Dead, run a career event, open the menu: AI
Skill shows None.

Ruled out: `noskillcalc` (`0x13386cc`, series skill recalculation) is not on
this path.

## Fix: `settings` v6

`0xe2f378`: `csinv w9, w9, wzr, ne` → `b.eq 0xe2f384`. With Dead in the
file the store is skipped and AI Skill stays as it is: None at start (the
`.data` start value, so #168's protection stays), Dead after a save in the
same session. `tools/rr3_debug_menu.py` v6,
`docs/details/ai-difficulty-details.md` ("settings v6").
