# OMP: "match creation failed" after matchmaking, and slow leaderboards (research, 2026-11-22)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated
> with, endorsed or supported by Electronic Arts.

Issue: #1008. Related: #759 (CC lock), #891 (grid timeout), #710 (refused
syncs). Sources: `tools/rr3_cc_server.py` v6.38, `tools/rr3_mp_server.py`
v0.37, and the lib notes in `online-multiplayer.md` ("Q9") and
`omp-scheduled-events.md` §1. No new disassembly. **Nothing measured on
the box yet** (§4).

## 1. What was seen (Tom, 2026-11-22)

- On his phone, a few times: a popup right after matchmaking, before the
  race loads. His connection is otherwise fine.
- Leaderboards take a long time to load.
- The dashboard's results that day: of 27 rows, 5 finished with a time,
  10 "won by forfeit", 7 unranked with 1–2 drivers and 5 unranked with 0
  drivers. Three rows appear twice, one with the same time (5:54.821).
  The duplicates are a separate bug, not looked at here.

## 2. Where the popup most likely comes from

After matchmaking (`LOBBY_START_RACE`), the match creation 0xf771c0 sends
**StartMatch 10626** to CC and sets OMP state 3. State 3 has a **fixed
30 s** timer (0xf7c254). The reply callback 0xf7acd4 needs a non-zero
match id, track and laps, the week id echoed back, and at least one
other player. If any check fails, or the timer runs out: state 7 and
`GAMETEXT_OMP_MATCH_CREATION_FAILED`. In the 2026-10-21 test, the
unanswered StartMatch (HTTP 503) gave "Online matchmaking failed. Please
check your connection and try again."

So a phone on a good connection still shows a "connection" error when CC
answers StartMatch late, with an error, or not at all.

How this fits the dashboard (inferred): the failing phone leaves the
room. MP v0.37 drops it ("OMP grid: … dropped before the launch" or "not
loaded after 30 s") and tells the others its slot left. In a 1v1, the
other phone then ends at once: **won by forfeit**. If every phone fails,
nobody reports: 0 drivers.

Not traced: whether the game's HTTP client gives up on a CC request in
less than 30 s. If it does, a much shorter delay is enough.

## 3. Why leaderboards are slow, and why that slows StartMatch

- **One lock for every sync.** The whole `answer_for` call, which answers
  every subsync of a request, runs inside the server lock
  (`rr3_cc_server.py`, the `with lock:` around `answer_for`, ~line 12341).
  StartMatch, results, leaderboards and everything else wait in one queue.
- **Each board is rebuilt from scratch.** For each 10477, `times.rows`
  (~line 3264) goes through every stored time of the event. For each one
  it calls `entry_problem`, `shown` / `hide_kind` and `display_name`.
  Then it sorts them all, and `top_rows` keeps 100 (`LB_ROWS`). The
  10484 for the same event (`group_answer`) calls `times.rows` again.
  Nothing is cached between requests.
- So the cost is not the data sent (at most 101 rows per board). It is
  the work under the lock: about 2 × (stored times of the event) per
  board. One logged event has 2,276 stored times, and a leaderboard screen
  asks for several events at once.
- #759's numbers: lock waits of 0.5–2.5 s, and 146 to 1,380 `slow:` lines
  per 5,000. Each wait adds to every request queued behind it.

**What doesn't fit yet:** 2.5 s is far below the 30 s StartMatch timer.
Either the game's own HTTP timeout is shorter (§2), or something else
fails some StartMatch syncs:
- an attestation 403 on that sync
- all phone slots full (CC closes the connection)
- Caddy
- a short burst much worse than the per-minute numbers show

§4 tells these apart.

**CC can't see a phone that gave up.** "-> ANSWERED" is printed before
the reply is written, and a write to a closed socket is dropped silently
(`handle_error`, `OSError`). A StartMatch answered after the phone left
looks the same in `cc.log` as one that worked.

## 4. Measurements (Tom runs on the box, read-only)

As user `user` in `/srv/rr3`. Neither block writes anything. Neither
prints addresses or phone ids.

**CC.** The last 200,000 lines of `cc.log`. It prints per hour:
- StartMatch count (not answered or not read)
- `slow:` lines and the longest lock wait
- attestation refusals
- slot peaks and refusals
- leaderboard rows walked (the sum of the "of N row(s)" totals)

Then the StartMatch syncs followed within 0.3 s by a `slow:` line, by
time taken. This is an upper bound: another thread's slow line can land
in the same 0.3 s.

```bash
cd /srv/rr3
tail -n 200000 cc.log | python3 -c "$(cat <<'PY'
import re, sys, collections
LINE = re.compile(r"\[(?:\d+|----)\] (\d\d):(\d\d):(\d\d(?:\.\d+)?) (.*)")
sm, slow, hours = [], [], collections.defaultdict(lambda: dict(sm=0, unans=0, slow=0, lockmax=0, deny=0, rows=0, peak=0, refused=0))
day, prev = 0, None
for ln in sys.stdin:
    m = LINE.match(ln)
    if not m:
        continue
    t = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    if prev is not None and t < prev - 43200:
        day += 86400
    prev = t
    t += day
    rest, h = m[4], hours[(day // 86400, m[1])]
    if "OMP StartMatch" in rest:
        ok = "-> ANSWERED" in rest and "OMP StartMatch:" in rest
        sm.append((t, ok))
        h["sm"] += 1
        h["unans"] += not ok
    if "(boards:" in rest:
        h["rows"] += sum(int(x) for x in re.findall(r"of (\d+) row", rest))
    if rest.startswith("slow: "):
        x = re.search(r"took (\d+) ms \(lock wait (\d+) ms\)", rest)
        if x:
            slow.append((t, int(x[1]), int(x[2])))
            h["slow"] += 1
    elif rest.startswith("slots: "):
        x = re.search(r"peak (\d+) of", rest)
        y = re.search(r"lock wait max (\d+) ms", rest)
        z = re.search(r"refused this minute: (\d+) phone", rest)
        if x: h["peak"] = max(h["peak"], int(x[1]))
        if y: h["lockmax"] = max(h["lockmax"], int(y[1]))
        if z: h["refused"] += int(z[1])
    elif " denied" in rest and " att " in rest:
        h["deny"] += 1
print("== per hour: StartMatch (not answered) | slow lines | lock wait max ms | att denied | slots peak, refused | leaderboard rows walked")
for (d, hh), v in sorted(hours.items()):
    print(f"day+{d} {hh}h  sm {v['sm']} ({v['unans']})  slow {v['slow']}  lockmax {v['lockmax']}  "
          f"denied {v['deny']}  slots {v['peak']}, {v['refused']}  rows {v['rows']}")
# A StartMatch's own slow line, if any, comes from the same thread right after its sync line.
j, paired = 0, []
for t, ok in sm:
    while j < len(slow) and slow[j][0] < t:
        j += 1
    if j < len(slow) and slow[j][0] - t <= 0.3:
        paired.append(slow[j])
print(f"== StartMatch: {len(sm)}, not answered {sum(not ok for _, ok in sm)}, "
      f"followed by a slow line within 0.3 s: {len(paired)}")
for lim in (1000, 2000, 5000, 10000, 20000, 30000):
    print(f"   took >= {lim} ms: {sum(1 for _, ms, _ in paired if ms >= lim)}")
if paired:
    print(f"   slowest: {max(ms for _, ms, _ in paired)} ms, its lock wait {max(paired, key=lambda p: p[1])[2]} ms")
PY
)"
```

**MP.** OMP grid drops by reason, last 200,000 lines of `mp.log`:

```bash
cd /srv/rr3
tail -n 200000 mp.log | grep 'OMP grid: slot' \
  | sed -E 's/slot [0-9]+ \([^)]*\) //; s/sent the [0-9]+ other/sent the N other/' \
  | sort | uniq -c | sort -rn
```

**Reading the results:**
- **StartMatch syncs at 10–30 s or more, at the same hours as many rows
  walked:** the lock and the leaderboard cost (§3) are the cause.
- **Many "dropped before the launch" in MP, with StartMatch answered
  quickly:** look elsewhere, either a 403 (the `denied` column at those
  hours) or the phone's own HTTP timeout.
- **`slots` refusals above 0 at peak:** connections are being closed
  before CC reads them. Then the per-connection limits matter more than
  the lock.

**Results (Tom, 2026-11-22, CC v6.37 started 15:41, one process).**
Last 200,000 lines = 22:26–23:11 (45 min), no restart in it:

| | 22h | 23h |
|---|---|---|
| StartMatch (not answered) | 45 (0) | 16 (0) |
| `slow:` lines | 49,974 | 15,875 |
| lock wait max | 19,956 ms | 12,678 ms |
| attestation refusals | 2,354 | 634 |
| phone slots: peak, refused | **256 of 256, 16,670** | 256 of 256, 2,493 |
| leaderboard rows walked | 12.5 M | 4.1 M |

Slow lines by path, with "own" = time taken minus lock wait:

| path | slow | own ≥ 500 ms | own total | own max |
|---|---|---|---|---|
| POST /CC_Sync.php | 51,437 | 2,031 | 6,755 s | 60,007 ms |
| PUT /save/... | 256 | 250 | 550 s | 59,119 ms |
| PUT /ghost/... | 492 | 471 | 443 s | 30,017 ms |
| POST /prr/attest | 1,057 | 81 | 288 s | 13,154 ms |
| POST /time | **20,019** | 5 | 89 s | 1,151 ms |

Other measurements:
- `rr3-leaderboard.json`: 13.8 MB, 2,144 events, 69,015 entries. One
  `Times.save()` takes 0.63 s on a quiet core. 243 new bests in the window
  → about 150 s of 2,700 s under the lock (about 6 %).
- `friend details: saved 25,624 players (14,478 KB) in 309–342 ms`:
  v6.10's writer thread works.
- A leftover `/tmp/cc-prof.txt` from 11-15 was read by mistake once
  (its line numbers are v6.09's) and is withdrawn.
- **Profile** (Tom, `py-spy record --nonblocking`, 30 s, 1,993 samples,
  CC v6.37; py-spy fell behind, so the samples cover about 110 s):
  - Pure-Python JSON encoding: 25.6 % of all samples.
  - **`Ghosts.save`: 19.2 %**, about 40 % of the non-idle time.
  - Waiting for the server lock: 7.8 %. Idle: about 40 %.
  - Heaviest working stacks, by sample count:
    - `Ghosts.new_slot > Ghosts.save`: 99
    - `Attestation.record > json.dumps`: 61
    - `Ghosts.link > Ghosts.save`: 40
    - `Ghosts.put > Ghosts.save`: 31
    - `Times.add_history > Times.save`: 26

**What this shows:**
1. **CC ran out of phone slots.** All 256 were in use, and 16,670
   connections were closed in an hour. A closed connection is never
   logged, so "0 unanswered" counts only the StartMatch syncs that got
   in. A StartMatch lost this way is the likeliest cause of the popup.
2. **`/time` waits for the server lock only to number its log line.**
   `with lock: count[0] += 1` runs at the start of every request. 20,019
   `/time` requests waited 1 s or more and held a slot meanwhile. A
   separate counter fixes it, with no change to what CC answers.
3. **The lock holder is the ghost index.** `Ghosts.save` rewrites the
   whole index (upload slots and every kept ghost) with
   `json.dump(indent=1, sort_keys=True)`. That is the pure-Python
   encoder, inside the server lock, and three times per ghost upload: in
   `new_slot` (10695), in `put` (`PUT /ghost`) and in `link` (10694).
   - `Times.save` (each new best) adds about 6 %.
   - `Attestation.record` rewrites the whole 7.4 MB attest state
     (indented) on each bound `/prr/attest`. It runs under attestation's
     own lock, not the server lock, but it holds Python's interpreter
     lock while it encodes.
   - The leaderboard rows (§3) are small next to these.
   - This is the pattern v6.10 removed for friend details (#759).
4. Slow uploads (`PUT /save`, `/ghost`, up to the 30–60 s cuts) hold
   slots but not the lock.
5. The StartMatch pairing (48 of 61 followed by a slow line) is weak.
   At about 12 slow lines a second, most 0.3 s windows hold one by
   chance.

## 5. Fixes

**Decided (Tom, 2026-11-22):** fixes 1–3 below go to one patch session,
with 30 s for all three files and compact JSON for the times file as
well. The full spec is in the body of #1008. Fix 4 (leaderboard cache)
and leaderboard paging are left until after the deploy.


1. **Ghost index, times file and attest state saved as friend details
   are since v6.10:** mark the data changed under the lock. A writer
   thread saves at most every N s (30?) and at stop, using compact
   `json.dumps` (the C encoder). The data is copied under the lock;
   encoding and writing happen outside it.
   - Risk: a crash loses up to N s of changes.
   - For ghost upload slots, that means a lost key, so the phone's PUT
     fails and that one ghost is lost. Option: keep slots in memory
     only.
2. **Take the log number without the server lock** (§4, finding 2).
   Frees the slots `/time` holds.
3. **"lock held N ms" on `slow:` lines**, and the longest holder in the
   `slots:` line, so the next lock holder shows in `cc.log` without
   py-spy.
4. Cache the sorted leaderboard rows per event (§3). This is small now;
   only worth doing after 1.

Not recommended without numbers: raising slot counts or changing timers.

## Untested / open

- The popup's exact text on Tom's phone. Expected: "Online matchmaking
  failed…" or the match creation failed text.
- The game's HTTP timeout for a CC request (lib, not traced).
- Whether a StartMatch refused with 403 reaches the callback, or ends
  some other way (the Q9 note left the 503 path untraced too).
- The dashboard's duplicate result rows.
