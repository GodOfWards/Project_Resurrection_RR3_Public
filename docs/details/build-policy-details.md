# Build policy: details (issue #242)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [build-policy.md](../build-policy.md). Server side only; no lib
change, no build.

## Before (main @ 7ec37f3)

- `rr3_build_policy.py` held only `BuildAllowlist` (no version).
- `rr3_cc_server.py` v5.22 decided inline in the handler, with the
  same-player cache as closures (`remember_build`, `cached_build`) and the
  constants `BUILD_SESSION_TTL_S` = 900 s, `BUILD_SESSION_MAX` = 10000.
- `rr3_mp_server.py` v0.17 checked only the master hello; the game port was
  open to anyone who knew its address.

## rr3_build_policy.py v1.0

- `BuildAllowlist(path, refresh_s=1.0, clock=time.monotonic, log=...)`:
  unchanged rules; `clock` and `log` are now parameters (default log prints
  `[----] message`, the same lines as before).
- `BuildGate(allowlist, cache_s=900, cache_max=10000, clock=time.monotonic)`:
  - `check(key, label, report_present) -> (allowed, build, cached)`: the
    decision the CC handler made inline, step for step;
  - `remember(key, label)`, `recall(key)`: the cache; `None` and
    `"unknown"` keys are never kept; a recall refreshes the time; past
    `cache_max` the least recently used key is dropped;
  - `check_cached(key) -> (allowed, build)`: for the MP game port;
  - `allows(label)` / `check_label(label)`, `count`: straight to the list
    (used by `Ghosts.put`).
  Each gate has its own lock and cache.

## rr3_cc_server.py (stays v5.22)

The handler calls `gate.check(player_key(...), blob.build_tag(...), type 68
present)`. Labels allowed, 403s and log lines are unchanged, so the version
is not bumped (nothing it answers changed). `--build-allowlist` now builds
`BuildGate(BuildAllowlist(FILE))`.

## rr3_mp_server.py v0.18

- `ip_key(addr)` = `"ip:" + addr[0]`; one gate is shared by both ports.
- Master: `gate.check(ip_key, hello label, True)`; allowed remembers the IP.
- Game port: a **new** connection's Init (not a repeated one) is checked
  with `gate.check_cached(ip_key)`; denied gets no answer and logs
  `[----] OMP game port denied build <label|unknown> from <ip>`.
- Limits: the game port must run in the same process as the master (the
  default). A phone in a room is not removed when the list changes. Phones
  behind one IP share admission.

## Tests

`tools/tests/rr3_build_policy_test.py`: allow, deny, reload, missing file
(start: raises; after: fail closed), cache expiry and refresh, type-68
rule, delisted cached label, cache limit, MP game-port admission. The CC and
MP tests pass unchanged.

## v1.1: admit file (rr3_build_policy v1.1, rr3_cc_server v5.23)

- `ip_key(ip)`: `"ip:"` + the address; `::ffff:a.b.c.d` becomes
  `a.b.c.d`, IPv6 is compressed and lower case. `rr3_mp_server.py` uses it
  too (no change for its IPv4 sockets, so MP stays v0.18).
- `AdmitFile(path, ttl_s=900, write_s=60, clock=time.time, log=...)`:
  JSON `{"version": 1, "keys": {"ip:1.2.3.4": ["PRR b48-beta", <unix time>]}}`.
  - `add(key, label)`: writes a temp file and renames it over the old one
    (atomic). Entries older than `ttl_s` are dropped. An unchanged entry is
    rewritten at most every `write_s`. One writer per file.
  - `get(key)`: re-reads the file only when its mtime or size changed. A
    missing or broken file admits nobody (logged once).
  - Wall time, because the timestamps are compared across processes.
- `BuildGate(..., admit_file=None)`: `admit(key, label)` remembers in
  memory and in the file. `check_cached(key)` tries the memory cache, then
  the file. The label must still be on the allowlist.
- `rr3_cc_server.py` v5.23 `--build-admit-file FILE` (needs
  `--build-allowlist`): after an allowed sync, it adds
  `ip_key(web_client_ip(...))` with the build label.
- Asset server (superseded 2026-11-02: the packs are served from static
  storage behind Cloudflare, not by `serve_assets.py`; see #248 and
  [build-policy.md](../build-policy.md)): devel's `serve_assets.py` is not in the repo. The plug-in
  is a `_build_ok()` check at the top of `do_GET` and `do_HEAD` (403 when
  denied, a log-only option), as described in the summary. It was
  smoke-tested on a stand-in handler: denied before CC admits the IP,
  log-only passes, allowed after, an IPv6 address with only IPv4 admitted
  is denied.

## v1.2: iOS build labels (rr3_build_policy v1.2, rr3_cc_server v5.33, rr3_mp_server v0.20; issue #299)

- The allowlist may also hold iOS labels, `PRR iNN-channel` (`i01-alpha`
  on the box since 2026-11-04). The label check accepts `b` or `i` before
  the number; everything else is v1.1.
- `rr3_cc_blob.py` parses the iOS label from the User-Agent and subsync 68
  the same way (PR #304); `rr3_cc_server.py` v5.33 is v5.32 plus the help
  text and version. Deployed 2026-11-04 (`docs/server-box.md`).
- In game: the Android gates were confirmed 2026-11-03 (#259: b47-beta
  refused on CC and both MP ports, allowlist reload without a restart). The
  iOS label is not tested yet (#299, paused).

## v1.3: blocklist (rr3_build_policy v1.3, rr3_cc_server v5.37, rr3_mp_server v0.21; issue #332)

`Blocklist` refuses single players and addresses; everything above is
unchanged. Every detail: blocklist-details.md.

## MP v0.29: admit by address range (rr3_mp_server v0.29; issue #614)

Why: on release night (2026-11-10) 7 addresses were refused as "not
admitted by CC" in about 12 h, some on `PRR b54-stable` / `b55-stable`.
One phone showed up as `x.y.z.252` at the master and `x.y.z.250` at the
game port: carrier-grade NAT hands one phone's flows different public
addresses of a pool. Tom chose option (a), a range match (2026-11-10).
`rr3_build_policy.py` is unchanged (still v1.3); CC is unchanged.

- `range_key(addr)` → `"net:" + network`: IPv4 /24, IPv6 /64
  (`RANGE_V4`, `RANGE_V6`); an IPv4-mapped IPv6 address counts as IPv4;
  not an address → `None`.
- `RangeAdmitFile(AdmitFile)` adds `get_range(rkey)`: the label of any
  `ip:` key CC admitted within `ttl_s` (15 min) whose range is `rkey`.
  main() builds it for `--admit-file`. A plain `AdmitFile` (tests before
  v0.29) still works, exact match only.
- `Server.admitted(addr, port)`: the exact key first (`admit.get`), then
  the range; a range match prints
  `[----] HH:MM:SS.mmm OMP master|game port: <ip> admitted by range (<net>, <label>)`.
  Used by the master hello and the game port's Init (was `admit.get`).
- Master: after an allowed hello, the label is also remembered in the
  build gate under `range_key(addr)`. Game port: `check_cached(ip_key)`
  first, then `check_cached(range_key)`; a range match prints
  `OMP game port: build <label> for <ip> admitted by range (<net>)`.
- Every refusal line (`denied build`, `not admitted by CC`, game-port
  `blocked`) gets the time after `[----]`. The "not admitted" text now
  says "from this IP or its range".
- `--max-per-ip` and the blocklist are unchanged (exact IP and rules).

Test: `tools/tests/rr3_mp_server_test.py` (`check_admit`: B moved to
another /24, the time on refusal lines, C in A's /24 admitted on both
ports, IPv6 /64 in and the next /64 out; `check_build_range`: the game
port takes the master's label from `.252` for `.250`, not for another
/24). Not deployed, not tested in game.
