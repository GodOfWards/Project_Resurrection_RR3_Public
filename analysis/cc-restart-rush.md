# CC restarts: why phones are refused for 3–5 minutes (research, 2026-12-01)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #1295 (from the server diagnostic #1293, W2;
[server-diagnostic.md](server-diagnostic.md) §6). Related: #248
([cc-overload.md](cc-overload.md)), #1008
([omp-match-creation.md](omp-match-creation.md)), #833
([docs/cc-start.md](../docs/cc-start.md)), #710
(connection-refusals.md).

Sources: `tools/rr3_cc_server.py` (read at v6.85; line numbers below are
v6.86), and read-only commands Tom ran as `user` on the box on 2026-12-01
over `cc.log` and the `rr3-cc` journal (CC v6.85 live). No lib
disassembly. Player addresses and ids are left out.

## 1. Answer in short

Most of the refusals after a restart don't come from the start or from
the phones' reconnecting. They come from **one ~130 s hold of the server
lock that begins 1.5–3 minutes after CC is ready**. While it lasts, every
sync waits for the lock, the 256 phone slots fill with waiting syncs, and
every new connection is closed. At the 2026-12-01 00:01:21 restart:

| | refused phone connections | share |
|---|---|---|
| minutes 1–2 after ready (the reconnect rush; lock waits up to ~20 s) | 2,765 | 23% |
| minutes 3–4 (the lock hold) | 9,463 | 77% |
| total since the start | 12,228 | |

The start itself (the port closed) lasted about 45 s: a 10 s stop plus
35 s of loading.

**Not found yet: what holds the lock.** It is not a request that
finished normally (§4). §6 says how to find it.

## 2. What the code does (v6.86)

- **The port is closed during the load.** `CappedHTTPServer` is created
  (`rr3_cc_server.py:18205`) after every load step, so for the stop plus
  the load, phones get "connection refused" from the kernel. Nothing of
  that reaches `cc.log`.
- **A slot is taken at accept and given back when the connection closes**
  (`CappedHTTPServer.process_request`, 13668 ff.). It covers up to 10 s for
  the first byte (`TLS_PEEK_S`), up to 10 s for the TLS handshake
  (`TLS_HANDSHAKE_S`), the request including its wait for the server lock,
  writing the answer, and up to 2 s of keep-alive. The `slow:` timer
  starts at the request line, so handshake time is not in it.
- **When all 256 phone slots are busy, the connection is closed before
  TLS** (`shutdown_request`); the phone gets no HTTP answer.
- **One lock for every sync** (`TimedLock`, 2263): `answer_for` runs
  whole under it, as do the asset list/pack (`AssetUpdate.refresh`,
  2510: on first use after a start, every asset file is read and
  compressed with zlib level 9 inside the lock), the settle timer's
  15-second tick (18165), and the background writers' encode step.
- **An answer has no overall time limit.** The 60 s request deadline is
  cancelled once the body is in (16304). The answer goes out in 64 KB
  pieces, each allowed `TIMEOUT_S` (30 s) or, for an asset answer,
  `ASSET_PIECE_S` (120 s).

## 3. The start (journal and `start: ready` lines)

| start (journal) | stop took | load (`ready in`) | race history | ready |
|---|---|---|---|---|
| 2026-11-29 15:00:15 | 15 s | 31.3 s | 24.1 s | 15:00:49 |
| 2026-11-29 19:36:40 | 16 s | 31.8 s | 23.4 s | 19:37:13 |
| 2026-11-29 20:45:07 | 9 s | 31.2 s | 24.2 s | 20:45:40 |
| 2026-11-30 23:45:58 | 23 s | 35.8 s | 25.0 s | 23:46:35 |
| 2026-11-30 23:53:31 | 4 s | 28.6 s | 21.8 s | 23:54:00 |
| 2026-12-01 00:01:21 | 10 s | 34.3 s | 26.1 s | 00:01:56 |

- The phones see the stop plus the load: **35–60 s**.
- **Race history is 70–80% of every load** (1,275,438 lines at 00:01;
  1,037,894 at an older start: it grows with every race). Ghosts now take
  1.2 s (the v6.38 cache works), friends ~1.4 s, OMP results ~1.3 s.
- The last three restarts came **within 16 minutes** (23:45:58, 23:53:31,
  00:01:21), so each began while the previous one's trouble was still
  going: about four minutes before the 00:01 stop, the 23:53 process was in its
  own lock hold (99.8 s wait, 1,109 refused that minute).

## 4. The 00:01:21 restart, minute by minute

Minutes after the `start: ready` line (00:01:56); "slots" from the
`slots:` line logged at the end of that minute.

| min | phone slots busy/peak | refused | requests | slowest | lock wait max | lock held max |
|---|---|---|---|---|---|---|
| −4 to −1 (23:53 process) | 105–159 / 141–223 | 0 | 3,200–3,700 | 10–54 s | 1.4–6.1 s | 0.6–4.8 s |
| 1 | 252 / 256 | 1,229 | 1,524 | 24 s | 19.8 s | 5.6 s (asset list) |
| 2 | 256 / 256 | 1,536 | 1,281 | 35 s | 18.1 s | 0.5 s |
| 3 | 256 / 256 | 5,845 | **1** | 30 s | – | – |
| 4 | 199 / 256 | 3,618 | 3,387 | 136.5 s | **132.7 s** | 0.8 s |
| 5–14 | 89–168 / 144–212 | 0 | 3,400–4,200 | – | 0.9–1.9 s (once 118.7 s, an asset GET) | 0.5–1.3 s |

From the log lines in that window:

- **+0 to +85 s:** the reconnect rush. Three asset sets are built under
  the lock at +22, +49 and +55 s (790, 790 and 632 files; the last one's
  68 MB pack is written to `data/asset-packs/`). 500–800 log lines every
  10 s; lock waits up to ~20 s.
- **+85 s (00:03:21) to +205 s (00:05:21):** 1–9 log lines every 10 s,
  instead of 500–1,300. The background writers (`times:`, `ghost index:`,
  `friend details:`, `attest state:`, `asset uptake: saved`, every 30 s)
  log nothing between +68 s and +209 s; the `live:` line (every 60 s)
  comes at +72 s and next at +207 s. What still answered: `/time`, the
  site's `/prr/api/*` and `/prr/login`, attest challenges, refused
  syncs (build or attestation denied), all things that don't take the
  server lock.
- **At 00:05:21.6–21.9** a dozen syncs end at once, each after
  **~130.2 s of lock wait** and 1–111 ms holding it. So one holder took
  the lock at about 00:03:09 (the longest wait, 132.7 s, ended then) and
  let go at 00:05:21.6. That is right after the settle timer's `live:`
  line at 00:03:08.7.
- **No request reported holding the lock long:** the most any request
  held it, in any minute up to +15 min, was 5.6 s. So the holder is a
  background thread, or a request that ended in an exception (an
  exception skips the timing; `handle_one_request`, 16145 ff.).
- The settle timer is the first suspect (it starts the hold right after
  its own tick and prints the `live:` line that ends it), but nothing in
  its code (`settle_due`, the MP class and car files, `METRICS.tick`,
  `live_answer`) looks slow, and no `omp … settled` line is in the
  window. **Unproven.**

**The same shape at other starts:** 23:53:31 (ready 23:54:00): a 99.8 s
lock wait ending about 3 minutes after ready. An older start (ready
01:48:13): 722 requests in minute 2, then a 105.6 s lock wait and 3,187
refused in minute 3. **The hold is in every start looked at, and only
after starts:** in normal hours the longest lock wait is ~1–2 s.

## 5. The issue's questions

**Q1. What fills the 256 slots?** Syncs waiting for the server lock. In
minutes 0–6, 1,789 slow syncs waited at least 1 s for it and 202 took
over 120 s. Not pack downloads: those come through Caddy and use the 64
local slots (which peaked at 62; at an older start they filled and refused
4,811). Not slow phones: the most connections one IP held was 4–10. Not
the disk: every background write took 5–460 ms.

**Q2. What do phones do while CC is down?** While the port is closed, CC
can't see them. Right after ready: ~2,750 connection attempts a minute
(1,524 answered + 1,229 refused), less than the ~3,500 requests a minute
before the stop, so there is no retry storm in the counts. 575 different
addresses had a slow request in the first 6 minutes (a lower bound for the
phones affected). How the game retries a refused or closed connection is
not known (lib, not researched).

**Q3. The start versus the rush.** The start: 35–60 s of closed port.
The rush (minutes 1–2): 23% of the refusals. The lock hold (minutes 3–4):
77%.

**The "37-minute request" and the "136 s lock wait"** (from
`server-diagnostic.md` §6): the 136 s is the minute-4 sync above (136.5 s,
132.7 s of it waiting for the lock). The ~35-minute requests are `GET
/rr3/live/...` downloads of 68–69 MB packs to slow phones through Caddy
(2,078–2,183 s, at 04:25–04:38 on another day). They use local slots and
don't hold the lock, so they are not part of the restart problem. Two
things follow from them anyway: the pack of the 00:00 asset list
(`c4c4d72c…`) was served by CC itself, not redirected to R2; and an
asset answer has no overall time limit.

## 6. Finding the holder

- **A `py-spy dump`** of CC during the hold at the next restart Tom does
  anyway (about 1.5–3 minutes after `start: ready`; `py-spy` was used for
  #1008), as `user`: `py-spy dump --pid $(pgrep -f rr3_cc_server.py)`.
  It shows every thread's stack; the one inside a `with lock:` that isn't
  waiting is the holder. Costs nothing but the timing.
- **A lock watchdog in CC: done in v6.87** (PR #1298, merged
  2026-12-01; not deployed yet). When one thread has held the server
  lock for `--lock-watch-s` (default 10 s), CC logs `lock: held N ms by
  <thread> (<request>): <stack>` (again every 30 s while the hold lasts)
  and `..., released` at the end. After the next deploy, the `lock:` lines
  1.5–3 minutes after `start: ready` should name the holder.

## 7. Fix options and their costs (for Tom's decision)

| # | Option | Helps with | Cost | Notes |
|---|---|---|---|---|
| A | **Find and remove the lock hold** (§6, then a fix sized by the cause) | ~77% of refusals | the watchdog is in v6.87 (merged); the fix itself unknown until the cause is | The main lever. Every other option is smaller. |
| B | **No restart chains, quiet-hour deploys** | Stacked rushes (3 restarts in 16 min on 11-30/12-01) | None (practice) | Gather changes into one deploy; avoid the 00:00 asset-list switch and peak hours. |
| C | **Faster start: race history off the start path** (load it after the port opens, or from a snapshot) | Up to ~25 s of the 35–60 s closed port | Medium: what needs race history in the first seconds (car stats t8 table, ratings) must wait or answer without it | The race history keeps growing, so the start does too. |
| D | **Faster stop** (4–23 s now) | Up to ~20 s of closed port | Small to find out: the stop's own lines (`(stop)` saves) show what it waits for | Not measured in this research. |
| E | **Answer 503 + `Retry-After` when the slots are full**, instead of closing | Only if the game backs off on it | Every refused connection would then need a TLS handshake in the worst minutes (CPU on a 4-core box at load 4); game behaviour unknown (lib research) | Doesn't help during a lock hold: the phone still gets no data. |
| F | **Bind the port early and answer 503 while loading** | The 35–60 s closed port | Medium: a second, minimal handler during the load; same unknown game behaviour as E | Only worth it if the game handles 503 better than "connection refused". |
| G | **More phone slots** | Nothing here | More threads and memory | The slots fill with lock waiters; more slots means more waiters. Not recommended. |
| H | **A separate pool for downloads** | Already done | – | Caddy traffic has its own 64 slots since v5.81. Related small things: put every public pack on R2 (`data/asset-r2.txt`; `c4c4d72c…` was served by CC) and give asset answers an overall time limit. |
| I | **Deploy without a restart** (new process loads while the old one serves, then takes the port with `SO_REUSEPORT`) | The whole closed port | High: both processes would write the same data files during the handover; needs a design of its own | Data files that CC re-reads when they change (lists, news, policy) already need no restart. |
| J | **Stagger phones** | The rush (23%) | Game-side: the retry timing is the game's (lib research); server-side only through E or F | |

## 8. Open

- ~~What holds the server lock for ~130 s after a start~~ Found
  2026-12-03 (#1413, [cc-lock-holds.md](cc-lock-holds.md) §3): the first
  `GET /prr/api/matches` after a start rebuilds the replay index under the
  lock, unpacking all ~10k replay files (107–123 s). Fix option F6 there.
- How the game reacts to a closed connection, "connection refused" and a
  503 with `Retry-After` (lib, the Cloudcell HTTP client; needs Tom's
  go-ahead).
- What the stop waits for (4–23 s).
