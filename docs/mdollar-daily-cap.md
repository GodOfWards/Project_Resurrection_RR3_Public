# No daily M$ earning cap (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A player saw Motorsport (F1) races stop paying M$ after 180,000 in a day
(2026-11-26). The cap is a game server variable, so the server can lift it:
no build, no lib change. Tom (2026-11-26): remove the cap. Research:
[../analysis/mdollar-daily-cap.md](../analysis/mdollar-daily-cap.md).
Detailed version: [details/mdollar-daily-cap-details.md](details/mdollar-daily-cap-details.md).

**Status:** in `tools/rr3-server-vars.example.json`. Not deployed, not
tested in game.

## What changes for the player

- **M$ (Motorsport dollars) earned in a day has no cap any more.** The
  game caps it at the server variable `MDOLLARS_MaxDailyEarn`, 180,000
  when the server doesn't send it. CC sends 1000000000, which nobody
  reaches.
- **The M$ wallet limit is not changed.** `MDOLLARS_MaxWalletBalance`
  stays at the game's default, 4,000,000 M$.
- Every phone that syncs its server variables with CC, Android and
  iPhone alike. The game reads the value once per session, so it shows
  after the game restarts.

## Why the cap came back

Since CC v6.40 (live from 2026-11-23 21:28 UTC, with v6.41) CC answers the
game's server-variable request with the variables in its `--server-vars`
file. That answer **replaces the phone's whole list**: until then phones
kept what EA's server last sent (for this key, presumably more than
180,000: the player earned more before; EA's value is not known). The file held
only `OMP_DamagePenaltyThreshold` ([omp-penalties.md](omp-penalties.md)),
so every other variable, this cap included, went back to the game's
default.

## Server side

Put the key in the live file (`data/rr3-server-vars.json`, from
`tools/rr3-server-vars.example.json`):

```json
"MDOLLARS_MaxDailyEarn": "1000000000"
```

CC re-reads the file when it changes; no restart, no CC change. The log
then shows `(server vars: 2)`.

**To undo:** remove the key (the game's 180,000 comes back), or set
another number.

## Economy

Rewards stay ×1 (economy v5, [economy.md](economy.md)); what a race pays
doesn't change. Without the cap, how much M$ a player can earn in a day
depends only on how much they race. The wallet limit (4,000,000 M$)
still holds.

---

Detailed version: [details/mdollar-daily-cap-details.md](details/mdollar-daily-cap-details.md).
