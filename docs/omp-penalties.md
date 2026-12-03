# OMP collision penalties switched off by the server (summary)

In online multiplayer (OMP) any damage gives a 5 s "reduced speed"
penalty, even a light scrape on a wall (Tom, in game, 2026-11-18). From CC
v6.40 the server turns that collision penalty off with a game server
variable: no build, no lib change. Corner cutting and off-track penalties
stay. Issue #838 (Tom, 2026-11-23: "go with step 1"). Research:
[../analysis/omp-penalties.md](../analysis/omp-penalties.md). Detailed
version: [details/omp-penalties-details.md](details/omp-penalties-details.md).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

What changes for the player:

- **No "reduced speed" penalty for a collision in OMP.** The game starts
  it when a hit's damage is above the server variable
  `OMP_DamagePenaltyThreshold` (default 0: any damage). CC sends
  1000000000, which no hit reaches.
- **Corner cutting and going off track** keep their penalty: those paths
  don't read the threshold.
- **Car-to-car hits never had this penalty** (#838 step 2, traced in the
  lib): the game starts it only for a hit with no other car involved
  (walls, barriers, objects) on your own car. So the threshold removes
  exactly the wall penalty, also once car contact is on (#471, #821).
- The physics slowdown of a wall hit (the car losing speed, in every mode)
  is not changed.
- Every OMP race, every league, Android and iPhone alike.

## Server side (`rr3_cc_server.py` v6.40)

```
python3 tools/rr3_cc_server.py ... --server-vars data/rr3-server-vars.json
```

- `--server-vars FILE`: a JSON object `{"KEY": "value"}` (example
  `tools/rr3-server-vars.example.json`), re-read when it changes. CC
  answers the game's server-variable request (subsync 10712) with it;
  the log shows `(server vars: N)`.
- **The answer replaces the phone's whole variable list** (saved as
  `vars.dat`). A key not in the file falls back to the game's default,
  which is what every phone that never synced with EA uses today. A phone
  that kept EA's old list loses it.
- Without the flag, or with an empty or unreadable file, 10712 is not
  answered, as before.
- Check: `python3 tools/tests/rr3_cc_server_vars_test.py`.

Not tested in game. The in-game check is in #259.
