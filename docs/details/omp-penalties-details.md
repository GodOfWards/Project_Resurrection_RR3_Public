# OMP collision penalties switched off by the server (details)

Summary: [../omp-penalties.md](../omp-penalties.md). Issue #838. Research:
[`analysis/omp-penalties.md`](../../analysis/omp-penalties.md) (the
penalty) and [`analysis/community-screen.md`](../../analysis/community-screen.md)
("ServerVariableService", the 10712 reply). Tool:
`tools/rr3_cc_server.py` v6.40 (`--server-vars`), example
`tools/rr3-server-vars.example.json`, check
`tools/tests/rr3_cc_server_vars_test.py`.

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## 1. The penalty (develified lib, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`)

- Trigger 0x100344c (`P2PMultiplayerMode` vtable slot 0x150): when the
  race is running and `OMP_DamagePenaltyThreshold < damage`, it sets the
  collision-pending flag (`penalty+0x1`). The threshold is read once at
  race setup (0x1001508..0x1001548) through the float getter 0xc371c8:
  default 0.0, looked up as a string with `GetString` 0x13c2654 and
  parsed.
- Update 0x1002710, mode 2 (`corner_cutting_penalty` 2 in our
  `onlinemp.dat`): a collision alone gives `OMP_CollisionPenaltyTime`
  (5000 ms), a corner cut `OMP_CornerCuttingPenaltyTime`. Corner cutting
  and off track don't read the threshold.
- So a threshold of 1000000000 means the flag is never set: no collision
  penalty, the others unchanged (analysis, untested in game).
- **Only non-car hits reach it** (#838 step 2): car damage 0xc2ba64
  notifies event 0 with `a` = 1 when another car is involved and `a` = 0
  otherwise ("wall"), and the trigger returns unless the car index and
  `a` are both 0. A car-to-car hit never started this penalty, with or
  without car contact. Details: `analysis/omp-penalties.md`, "Wall hit or
  car hit".

## 2. The server variables reply (subsync 10712)

- Request 0x13c1f70: subsync 10712 (second id 4373), payload one u32.
- Reply reader 0x13c20f4: an empty reply leaves the map unchanged.
  Otherwise it **clears** the map and reads u32 count, then per variable a
  key and a value, each u32 length + bytes. It saves the map as
  `vars.dat` (key `ServerVariables`) and notifies listeners.
- CC v6.40 sends exactly that: `u32 n`, then `string(key) string(value)`
  per variable, in file order (`ServerVars.reply`). With no variables CC
  doesn't answer, because a count of 0 would clear the phone's map.

## 3. CC

- `--server-vars FILE`. File: a JSON object; keys starting with `_` are
  comments; values are text (numbers and `true`/`false` are sent as their
  text). Keys are printable ASCII; keys and values at most 1024 bytes; at
  most 500 variables. Read at start and again when the file changes
  (checked at most once a second); a bad file keeps the last good copy.
- Log: at start and on each change `server vars FILE: N variable(s):
  KEYS`; per sync `(server vars: N)`.
- Every other answer is unchanged.

## 4. Deploy

1. Copy `tools/rr3-server-vars.example.json` to `data/rr3-server-vars.json`
   on the box.
2. Add `--server-vars data/rr3-server-vars.json` to CC's arguments and
   restart CC.
3. Phones pick the variables up at their next sync; the threshold is read
   at race setup, so the next OMP race uses it.

Rollback: remove the flag and restart. Phones keep the last list they got
(`vars.dat`) until a new 10712 answer arrives. To restore the default on
phones, send the file with the threshold at `"0"` instead.

## 5. Not tested

- In game: a wall hit in OMP shows no "reduced speed" message; a corner
  cut still does (#259).
- Whether the iPhone app reads 10712 the same way (assumed: same game
  code).
- Which variables EA's server used to send: none of the 120 or so keys the
  lib reads is set by us except the threshold; they run on their defaults,
  as on every phone today.
