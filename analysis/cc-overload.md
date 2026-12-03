# CC overload: why phone syncs were refused (2026-11-10, #248)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Research for the fix in `rr3_cc_server.py` v5.83. The source is CC v5.82's
code plus read-only readings on devel's box (Tom, 2026-11-10 ~20:12–20:17 UTC),
taken after the asset gate's `forward_auth` was removed from Caddy (18:45 UTC).

## Readings

| reading | value |
|---|---|
| requests per minute | 15–20k while the gate was in Caddy; ~800 (~14/s) after |
| since the 16:40 start | 1.74M gate checks, 127k syncs, 56k `/time` |
| established connections on :62002 | 63: all 64 phone slots taken |
| time since each connection last received | <1 s: 10; 1–5 s: 24; 5–15 s: 15; 15–30 s: 12 |
| CC threads | 132–138 (handlers plus their deadline timers) |
| phone-slot refusals since 16:40 | 17,000; still ~1,000 every 10 min after 18:45 |
| `TcpExtListenOverflows` since boot | 1,123,719; flat over 60 s once the gate was gone |
| `net.core.somaxconn` | 4096 |
| box | 4 cores, load ~1, 7.4 GB available; CC 22% CPU, 384 MB |
| `data/*.json` | all at most 2 KB |
| `att none denied` | member 0 (not yet registered): 42,006; then members 1011 (778), 1027 (252) |

## Cause

CC's handler speaks HTTP/1.1 with a 30 s socket timeout (`TIMEOUT_S`).
After answering a request, its thread waited up to 30 s for the next request
on the same connection, and the connection's slot stayed taken. Phones keep
pooled connections open, so a sync answered in milliseconds held a slot for up
to 30 s. At ~14 requests/s that takes hundreds of slots; with 64, the slots
stayed full even at quiet load. Most of the 61 measured connections were idle.

While the gate was in Caddy, its ~175 checks/s also shared the Python
process (one interpreter lock, one server lock) with the phone handlers. The
listen backlog was Python's default of 5, so the kernel dropped over a million
connection attempts.

Not the cause: CPU, memory, and the JSON files rewritten under the server
lock (all tiny).

## Fix (v5.83)

`--keepalive-s` (default 2 s) ends idle connections, `--listen-queue 512`,
`--max-connections` 256, an optional `--per-ip` cap (off), and per-request
timing (`slow:` lines and a `slots:` line every minute), so the next overload
can be measured from `cc.log`. Details:
[docs/details/cloudcell-test-server-details.md](../docs/details/cloudcell-test-server-details.md), "Limits".

## Open

- Member 1573's ~60k syncs: CC logs no member on accepted syncs, so they
  can't be broken down yet.
- How the game handles a closed keep-alive connection: it should open a new
  one, as it did with the 30 s close. Untested at 2 s.
