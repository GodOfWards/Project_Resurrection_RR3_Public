# Multiplayer traffic: details (issue #86)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [mp-traffic.md](../mp-traffic.md). Tool: `tools/rr3_mp_traffic.py`
v1.0. It reads logs from `rr3_mp_server.py` v0.3 and later (checked against
v0.20; the test, which builds its lines with the server's own `line()`,
passes with v0.23 on 2026-11-06).

## Input lines

One datagram per line, as `rr3_mp_server.py`'s `line()` prints it:

```
[0042] 20:15:03.123 :60001 <- 1.2.3.4:5555 42 bytes Data id 0x00000007 flags 0x03 seq 1 payload 32 bytes: ... [msg 12 GAME_POS_UPDATE]
```

- Fields used: time (time of day, ms), port, `<-` in / `->` out, client
  address, **size of the whole datagram** in bytes, fmRUDP type, and for
  Data the `[msg N NAME` part. For msg 55 the inner `[msg N NAME` after
  `from 10.0.0.N:60001:` too.
- Any text before `[NNNN]` (a `tee` or journald prefix) is skipped.
- The time has no date. When it goes back by more than 12 h, a day is
  added (a log across midnight).
- Server notes (`[----]` lines) read: `ignored N datagram(s)` (summed),
  `not relayed: msg X of Y bytes` (kinds), `denied build` (counted),
  `failed, dropped` (counted). Other lines are counted as skipped.

## Numbers per row

- `seconds`: first to last datagram of that row, at least 1.
- `dgrams in/out`, `bytes in/out`: totals.
- `avg dgrams/s`, `avg B/s in/out`: totals / `seconds`.
- `peak dgrams/s`, `peak B/s in/out`: the largest 1-second bucket
  (`int(time)`).
- Bytes are UDP payload sizes as logged; IP and UDP headers (28 bytes per
  datagram on IPv4) are not included. Add them for link bandwidth.

## Rooms

- A roster sent to a phone (out msg 6 `LOBBY_SETTINGS` or 8
  `LOBBY_START_RACE`) puts the phone in a room. Key: the names list in
  the log line.
- Same key as the phone's current room: no change. Otherwise the newest
  room with that key opened within 10 s (`ROOM_GAP_S`) is joined, or a new
  room `R1`, `R2`, … is opened.
- All later traffic of that address counts to the room; earlier traffic
  counts as "no room". Master server traffic is always "no room".
- `players`: the largest player count in the room's rosters.
- `relay fan-out`: out msg 55 / in messages of the relayed kinds (7, 9, 10,
  12, 14, 15, 35, 54, 57, the server's `RELAYED`). With n players it is
  about n − 1 when nothing is dropped.

## Phases (per room)

| Phase | From |
|---|---|
| lobby | the first roster |
| loading | the first 8 `LOBBY_START_RACE` sent |
| race | the first 61 `SET_COUNTDOWN` sent |
| results | every phone of the room has sent 14 or 15 after the countdown |

The message that opens a phase counts in it; a phone's own 14 or 15 still
counts in the race.

## Test

`tools/tests/rr3_mp_traffic_test.py` builds a log with
`rr3_mp_server.line()` (so a change to the log format breaks it):
a master connection, two rooms, a race with relayed positions, server
notes, a prefixed line, and a copy that crosses midnight. It checks every
table, the peaks, the phases, the notes, `--from`/`--to`, `--csv`, stdin
and exit code 1 for a file with no datagram lines.
