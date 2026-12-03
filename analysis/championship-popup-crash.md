# Crash at driver level 4: upgrade discount popup and Championships

> **Superseded (2026-11-04):** the championship data is not a server reply but the data file `data/championships.bin.nct` (`analysis/championship-data.md`, #287); the fix `rr3_discount_popup.py` is confirmed in game (b48–b50).

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Research note (2026-10-28). Tom's crash report on **b46** (lib md5
`cc6499c418432be42e4af14af91099d9`, BuildId `2de55b89018a3c996c8ef863db591296`,
the same BuildId as the develified lib: our patches don't touch the ELF
note). The game crashes in the main menu once the driver reaches level 4.
Issue #234. Patch: `tools/rr3_discount_popup.py` ([docs/discount-popup.md](../docs/discount-popup.md)), which fits in place without a cave.

## The crash

```
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR), fault addr 0x50 (read)
#00 pc 0x1528ffc   upgrade discount popup update (0x1528f64)
#01 pc 0x14c4928   MainMenuManager update
#02 pc 0x14a3e48   (virtual call, slot +0x88)
#03 pc 0x13b7248   (state switch, case 3)
#04 pc 0x1405b20
#05 pc 0x12aeeb8   per-frame update from GLRenderer.onDrawFrame
```

None of the six frames is a byte our patches change (nearest changed byte
is 0x5894 away from any frame). The fault is in the develified code.

## What the code does

`0x1528f64` updates the popup loaded from `data/upgrade_discount_popups.dat.nct`
(loader `0x1528908`). Each entry has an id, a string, four ints at object
`+0x38` (car id), `+0x3c` (days), `+0x40`, `+0x44` (career stream id) and a
second string. The update:

1. `0x9adc3c`: returns true if driver level ≥ the Seasons unlock level
   (`0x9adacc`: Firebase Remote Config `wtt_championship_unlock_level_override`
   when `override_client_unlock_levels` is set, else the game constant
   `SeasonsUnlockLevel`). **This gate is why it starts at level 4.**
2. Skips if byte `+0xb` (offer expired) is already set.
3. `now = 0x14163f4(…, 1)` (server time).
4. `0x9a8f88(ChampionshipData, stream id [+0x44])` → `0x9a90ac` walks the
   championship list (`ChampionshipData +0x88`, each with its streams at
   `+0x60`) and returns the name of the championship that holds this stream,
   or an empty string if none does.
5. `0x9a8cac(ChampionshipData, name)` looks the name up in the map at
   `ChampionshipData +0x78` and returns the championship, **or null if it
   isn't there**.
6. `0x1528ffc: ldr x8, [x0, #0x50]` reads the championship's start time
   (`+0x50`) and duration (`+0x58`) without checking for null, and sets
   `+0xb = (start + duration <= now)`.

So: the popup refers to a stream that belongs to no championship the game
has loaded (empty name → no map entry → null), and step 6 reads address 0x50.
`ChampionshipData` (`src/Championships/ChampionshipData.cpp`) is filled
from data the game gets from EA's servers, which we don't send. Other
`ChampionshipData` callers (`0x9a92fc`) check for null and log
`Invalid roundId [%s]`; this caller doesn't.

Singletons: `ChampionshipData` = `[[GOT 0x1f6d758]] + 0x98`; popup object =
`[GOT 0x1f6ecb8]`.

## Ways out

- **Lib (chosen, `rr3_discount_popup.py`):** null check: if `x0 == 0`, set
  `+0xb = 1` (offer treated as expired). Fits in place by merging
  `ldr x9`/`mov x0, x9` and dropping the redundant `mov w20, w20`; no cave
  (docs/details/discount-popup-details.md §2).
- **Server/data:** give the game championship data that holds the popup's
  stream. Unknown format; bigger job.
- **Not tested:** whether players already past the unlock level crash on
  every launch (likely, since the check runs every frame in the main menu
  until `+0xb` is set).

## Open questions

- The value of `SeasonsUnlockLevel` in the game data (4 matches the report;
  not read from the file).
- Which entry of `upgrade_discount_popups.dat` is active and its stream id.
- What `[0x10ab9c4() + 0x2ab0] == 1` (the other gate) means.
