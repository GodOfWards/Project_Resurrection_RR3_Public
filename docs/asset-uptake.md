# Asset download check: when a new car group may be used (summary)

A phone that doesn't have a car group the OMP schedule names crashes on
the OMP card (#383 test 3). A new group therefore reaches phones in an
asset update first, and a schedule names it only later. Until 2026-11-23
"later" meant 7 days. From CC v6.41 the server measures it instead: it
records who downloaded the new list and started the game again, and a
report says when everyone who races OMP has it (Tom, 2026-11-23, #822).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## What CC records (`--asset-uptake`, on with `--asset-update`)

For each asset list (by md5) it has offered:
- when each member was first **offered** it (the update check, 10449);
- when the member first fetched the **list** and the **pack** (the
  download; the member comes from the attestation token);
- the member's first update check at least 60 s after the pack: a new
  game start, so the file is **loaded** (the game reads it only at
  start);
- downloads with **no member** (builds without the token), as a count.

It also keeps each member's latest update check and which list it got
(or none, for an iPhone). File: `data/rr3-asset-uptake.json`, written at
most every 30 s and at stop. `--asset-uptake off` turns it off.

## The report (`--asset-uptake-report [MD5]`)

```
python3 rr3_cc_server.py --asset-uptake-report            # the newest list
python3 rr3_cc_server.py --asset-uptake-report <list md5>
```

Read-only; it prints and exits. Every member in an OMP race of the last 14
days (`--omp-results`) is one of:

| Status | Blocks? |
|---|---|
| ready: downloaded, then restarted | no |
| downloaded, not restarted yet | **yes** |
| list fetched, no pack | **yes** |
| offered, not downloaded | **yes** |
| on another list (testers' set, iPhones) | no |
| not seen since the list shipped | no: their next start downloads it |

`READY: yes` only when nobody blocks **and** tracking began before the
list was first offered (an older list's downloads aren't known). Unknown
downloads are shown as a count; the players behind them show as not
downloaded.

**Car groups** (CC v6.93): after the READY line the report prints one
line per `PRR_` group in `tables/omp-group-shipped.csv` (or
`--clubs-groups-shipped`): "yes" when every recent racer who was offered
a list made since the group shipped has loaded one. Clubs use this per
group (a group stays ready once it passes), so a later asset update
doesn't hold back groups phones already have. When an asset update adds
a group, add its row (group, ship time) to that table.

**Before a schedule uses a new group:** ship it in the asset set, run the
report, and switch only on `READY: yes`. The testers' set is a separate
list: check that it carries the group too.

Not tested on the box yet. Details:
[details/asset-uptake-details.md](details/asset-uptake-details.md).
