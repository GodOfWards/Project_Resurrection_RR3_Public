# Multiplayer traffic: measuring the MP server's load (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

`tools/rr3_mp_traffic.py` turns an `rr3_mp_server.py` log into traffic
numbers: datagrams and bytes in and out, the average per second and the
peak in one second. It gives them for the whole log, each port, each room,
each phone, each race phase and each message type. The numbers are for
sizing the community server before ratings and leagues add load (issue #86,
traffic test).

## Install and use

- **Install:** copy the one file `tools/rr3_mp_traffic.py`. Python 3,
  standard library only, no pip. **Uninstall:** delete it.
- **Read-only:** it reads a log and prints. It never talks to the server or
  touches its files. It can run on the box or on any PC with a copy of the
  log.
- The log is the server's normal stdout (`--save` is not needed).

```bash
python3 rr3_mp_traffic.py run1.log
```

- `--csv FILE` also writes every table to one CSV (`section`, `name`, then
  the numbers).
- `--from` / `--to` (HH:MM:SS) keep part of a log, but only on the log's
  **first day**: the log has no dates. On a long log, cut the run out first
  (below).
- `-` reads stdin.

## A test run on devel's box (step by step)

The server's log is `/srv/rr3/mp.log` (MP started with `>> mp.log`,
server-box.md). It is appended across restarts and days,
so each run is cut out by line number.

**MP v0.55 and later:** the default `--datagram-log summary` doesn't print
positions, forwards, acks, pings or keep-alives, so the tool would miss
most traffic. For a traffic test, MP must run with `--datagram-log all`
(restart it with that flag before the run, and without it after).

1. **Copy the tool to the box** (from the phone, Termux, file in
   Downloads), like the server files:

   ```bash
   cd ~/storage/downloads && scp rr3_mp_traffic.py user@server:/srv/rr3/
   ```

2. **Before the run**, on the box, note where the log ends:

   ```bash
   cd /srv/rr3 && wc -l mp.log
   ```

   Say it prints `52000 mp.log`. devel starts `top` (or
   `top -b -d 5 -p $(pgrep -f rr3_mp_server.py) > top-run1.txt`) now.
3. **Run the test** (#259, "Traffic test"). Note the players, track, laps,
   car class and anything seen on screen.
4. **After the run**, cut it out: the lines after the number from step 2.

   ```bash
   tail -n +52001 mp.log > run1.log
   ```

5. **Read it:**

   ```bash
   python3 rr3_mp_traffic.py run1.log --csv run1.csv
   ```

6. Send the output (and `run1.csv`, `top-run1.txt`) **privately**: they hold
   players' IPs. Delete `run1.log` / `run1.csv` from the box when done.
   Only aggregated numbers go into `analysis/mp-traffic.md`.

On devel's box the ports are **UDP 62000** (master) and **62001** (game
port), MP's defaults since v0.54; on a test PC with a lib not repointed
they are 60000 / 60001. The tables name the
port as logged.

**Uninstall from the box:** `rm /srv/rr3/rr3_mp_traffic.py`.

## What it shows

| Table | One row per |
|---|---|
| total | the whole log (or the `--from`/`--to` span) |
| port | each port as logged: master and game port (`:62000` / `:62001` on devel's box and by default since MP v0.54, `:60000` / `:60001` before) |
| room | room found in the log, plus "no room" (master, matchmaking); with the player count and the **relay fan-out** (relays sent per relayable message received, about players − 1) |
| phone | address and port, with its room |
| phase | no room, lobby, loading, race, results |
| message | direction + fmRUDP type, or + message for Data; a relay (55) names the message inside |

Below the tables: ignored datagrams (summed by the server), denied builds,
dropped datagrams and the message kinds the server refused to relay.

## Limits

- **Rooms are inferred.** The server logs no room numbers. Phones that get
  a roster with the same names within 10 s are one room.
- **Phases** come from the server's messages: lobby until race start (8),
  loading until the countdown (61), race until every phone in the room has
  sent finished (14) or left (15), then results.
- **Drops over `--relay-rate` are not in the log**, so the tool can't count
  them. A "not relayed" line appears once per message kind only.
- Peaks are 1-second buckets of the log clock (a peak split across two
  buckets reads lower).
- No CPU, memory or link bandwidth: that needs `top` on the box during the
  test.

Every step: [details/mp-traffic-details.md](details/mp-traffic-details.md).
Tests: `tools/tests/rr3_mp_traffic_test.py`.
