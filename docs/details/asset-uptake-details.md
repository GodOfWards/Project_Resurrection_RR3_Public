# Asset download check (details)

Summary: [../asset-uptake.md](../asset-uptake.md). Tool:
`tools/rr3_cc_server.py` v6.41 (`AssetUptake`, `asset_uptake_report`),
check `tools/tests/rr3_cc_asset_uptake_test.py`. Issue #822 (follow-up,
Tom 2026-11-23: "do the asset download check instead of 7 days"; "go
with your suggestions on both": every recent racer, except players not
seen since the list shipped; downloads without a member shown as
unknown).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## 1. Why the server records it

`cc.log` lines carry only the time of day (`HH:MM:SS`), not the date, so
a log reader can't tell "the last 14 days" or "since the list shipped".
CC records the events itself.

## 2. Events (all under the server lock)

- **10449 answered** (`answer_for`): `offer(member, md5)` with the md5 of
  the answer (`offered_md5`: the last 32 bytes, the list md5 string). An
  iPhone without `--asset-update-ios` records `"ios"`; a 10449 with
  nothing to offer records `"none"`. The list entry is created at its
  first offer (`offered` = that time).
- **GET `/rr3/live/asset_list_updates/<md5>.txt|.bin`**
  (`asset_list_updates*`, CC's own route; also the v6.23 R2 redirect):
  `fetched(path, member)`; `.txt` = list, `.bin` = pack; the first time
  per member is kept; only a GET from byte 0 counts (a Range piece of the
  same download doesn't). The member is the asset gate's (from
  `X-PRR-Att`); member 0 counts `unknown_txt` / `unknown_bin`. A md5 that
  was never offered (a single file by its own md5) is not recorded.
- **Restart:** a 10449 from the member at least 60 s
  (`ASSET_UPTAKE_RESTART_S`) after its pack. Assumed: the game sends 10449
  at start (`QueueAssetsUpdateSync`, analysis/asset-download.md §3).

## 3. File

```json
{"since": 1795000000,
 "lists": {"<md5>": {"offered": t, "unknown_txt": n, "unknown_bin": n,
                     "members": {"<member>": {"offered": t, "list": t, "pack": t, "restart": t}}}},
 "seen": {"<member>": [t, "<md5>" | "ios" | "none"]}}
```

`since` is when tracking began (the file's first start). Written by the
data writer (DirtyFile, v6.39) at most every 30 s and at stop.

## 4. Report

Racers: every member value in a record of `--omp-results` settled (or
started) in the last 14 days (`ASSET_UPTAKE_DAYS`). Statuses in this
order: pack and restart → ready; pack → downloaded, not restarted; list
→ list only; offered → offered, not downloaded; seen at or after the
list's first offer → another list; else not seen since. The three middle
ones block. `READY: yes` needs no blocker and `since` ≤ the list's first
offer. Exit code 0 either way (read the `READY:` line).

## 5. Untested

- That every game start sends 10449 (so "restart" is a real start), and
  that no 10449 comes mid-session more than 60 s after a download.
- That every build that downloads sends the token: those that don't show
  as "offered, not downloaded" and block until they update.
