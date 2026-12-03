# Daily M$ earning cap and the server-variable reset (research, 2026-11-26)

Part of Project Resurrection's work on Real Racing 3. Not affiliated
with, endorsed or supported by Electronic Arts.

Player report (2026-11-26): after Motorsport (F1) races, "the daily cap is
back to the original 180.000". Static reading of the develified lib (md5
`0e8cc145…`). Nothing tested in game. Change:
[docs/mdollar-daily-cap.md](../docs/mdollar-daily-cap.md).

## Short answer

- The cap is the server variable **`MDOLLARS_MaxDailyEarn`**, read with
  the integer getter `0x9a2530` at `0x9ef834`, **default 180,000**
  (`0x2BF20`). Next to it, `MDOLLARS_MaxWalletBalance`, default 4,000,000.
  Details: [docs/details/mdollar-daily-cap-details.md](../docs/details/mdollar-daily-cap-details.md).
- **Why it came back:** CC v6.40/v6.41 (live 2026-11-23 21:28 UTC) answers
  the server-variable sync (10712) with `data/rr3-server-vars.json`, which
  held only `OMP_DamagePenaltyThreshold`. The reply replaces the phone's
  whole variable map (`vars.dat`), so every key EA had sent fell back to
  the lib's default. Phones that never synced with EA were on the defaults
  already.
- Not the cause: the asset sets (economy v5, shared VP, 2026-11-24/25
  changes), CC v6.46–v6.54, the develified lib's offline gate
  ([docs/offline-progress.md](../docs/offline-progress.md): it lets the
  daily counter reset offline; it doesn't set the cap). Testers and
  everyone else are hit the same way.

## Wider effect (open)

`0x9a2530` (int) has 134 callers; the float getter `0xc371c8` and others
read the same map. Every one of those variables is back at its lib
default on phones that synced with CC since 2026-11-23. The M$ cap is the
first one a player noticed. To see what EA used to send, a `vars.dat` from
a phone that hasn't synced with CC since 2026-11-23 is needed (back it up
first); nothing in the repo holds one.

## Options weighed

| Option | Reach | Needs |
|---|---|---|
| Server variable in `rr3-server-vars.json` (chosen, Tom 2026-11-26: remove the cap) | every phone that syncs with CC, iPhones too | no build, no CC change |
| Lib patch of the default | builds with the patch only | a build; a value the server sends wins anyway |
