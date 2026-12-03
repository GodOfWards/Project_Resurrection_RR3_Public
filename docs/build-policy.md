# Build policy: one build gate for every PRR server (issue #242)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

`tools/rr3_build_policy.py` (v1.3, on the box since 2026-11-05) decides whether a request comes from a
build we still allow (build revocation). Every server calls the same code:

- `rr3_cc_server.py` (Cloudcell sync, ghost uploads),
- `rr3_mp_server.py` v0.18 and later (v0.21 on the box; master hello **and** the game port),
- devel's asset server (`serve_assets.py`, not in this repo): through the
  admit file below.

The module has no global state: the allowlist file, cache time, clock and
logger are passed in, so a server can run several gates or test with a fake
clock.

## The allowlist file

UTF-8, one exact `PRR bNN-alpha|beta|stable` label per line (the label from
[build-tag.md](build-tag.md)), or for iOS builds `PRR iNN-alpha|beta|stable`
(`rr3_build_policy.py` v1.2, CC v5.33, MP v0.20; issue #299,
[ios/docs/ios-patch.md](../ios/docs/ios-patch.md)); `#` comments and blank
lines are skipped.
It reloads about once a second. A missing or invalid file at start stops the
server; after start, it denies every build until it is fixed. An empty file
denies every build.

## Blocklist (v1.3, issue #332)

The same module holds `Blocklist`: single players (`member N`) and
addresses (`ip A.B.C.D`, `ip A.B.C.0/24`) that CC v5.37 and MP v0.21 refuse,
from `data/blocklist.txt`. Unlike the allowlist it fails open: a missing
file blocks nobody. See blocklist.md.

## Plugging it into a server

```python
from rr3_build_policy import BuildAllowlist, BuildGate

gate = BuildGate(BuildAllowlist("builds-allowed.txt"))

# per request: who is asking, the label it carries (or None), and whether
# the place a label would be in was there at all
allowed, build, cached = gate.check(client_key, label, report_present)
if not allowed:
    log(f"build {build or 'unknown'} denied"); deny()
```

The server reads the label itself (each protocol has its own parser). Rules:

| Request carries | Result |
|---|---|
| an allowed label | allowed; remembered for `client_key` 15 min after last use |
| an unknown label, or the report with no valid label | denied |
| no report at all | the key's remembered label, if fresh and still listed (`cached`) |

For a channel that never carries a label, `gate.check_cached(key)` gives
the remembered label only.

## Per server

- **CC:** key = private player key; denied = HTTP 403. Since v5.28 (#272)
  the label comes from the **User-Agent** first: the lib sends
  `RealRacing3/14.0.1 [PRR bNN-channel] Dalvik/…` on every request, built
  by the running build (`analysis/asset-download.md`). If the User-Agent and
  subsync 68 disagree, the User-Agent wins. Without a User-Agent tag, the
  label comes from subsync 68 (`rr3_cc_blob.build_tag`), then the
  same-player cache. The log says which: `(ua)`, `(68)`, `(cached)`. Subsync 68 is StatManager's
  queue of game sessions, oldest first. Each session carries the build that
  started it. Before v5.24, CC never acknowledged it, so the label named the
  oldest build a player ever ran. Since v5.24, CC answers `u32 1` and the game
  keeps only the newest session ([analysis/stat-manager-sync.md](../analysis/stat-manager-sync.md)).
  Confirmed live 2026-11-02.
  **Rollout:** keep older labels on the list until each player has had one
  allowed sync with v5.24. A player denied by an old queued label never gets
  the acknowledgement.
- **MP master:** key = phone IP; label from the message-25 hello; denied =
  no game-server list.
- **MP game port (new in v0.18):** an Init gets an InitAck only from an IP
  whose master hello was allowed in the last 15 minutes. Phones behind one
  router share an IP, so one allowed phone admits the others there.
- **MP and CC's admit file (v0.25, #452):** with `--admit-file FILE` (the
  file CC writes with `--build-admit-file`), the master hello and the game
  port's Init are also answered only from an IP CC admitted in the last
  15 minutes: a sync on an allowed build and, with CC's `--attest-enforce`,
  from a player who passed key attestation. A missing file admits nobody.
  MP's lobby is UDP and carries no token, so the IP is the only link.
- **Address ranges (MP v0.29, #614):** mobile carriers send one phone's
  traffic out through several public addresses of a pool (carrier-grade
  NAT): its sync to CC, the master hello and the game port can each come
  from a different one. MP now also admits an address whose **range**
  (IPv4 /24, IPv6 /64) holds an address CC admitted, and the game port
  takes the build label the master saw from another address of the range.
  The log says `admitted by range (A.B.C.0/24, label)`. Trade-off: anyone in
  that range on an allowed build label gets into MP for 15 minutes;
  attestation still guards CC (times, ghosts, saves). MP's refusal lines
  carry the time since v0.29.

## Asset downloads (issue #248)

**Since 2026-11-09 (Tom, option B):** CC decides. devel's Caddy asks CC
(`forward_auth` to `GET /prr-gate/asset`, CC v5.62) before passing
`/rr3/live/*` and `/assetman/*` to devel's asset server, which redirects
to a presigned link on a private R2 bucket. CC checks the phone's
`X-PRR-Att` token: attested, not blocked, build on the allowlist. A
request without a token passes for 15 min after its IP's latest passing
sync (CC v6.84, grace by IP: iPhones, and packs fetched before
attestation ends). `--asset-gate-enforce` turns it on (#248). Details:
key-attestation.md, "The asset gate". What follows
is the history up to 2026-11-08.

Asset downloads (`GET /rr3/live/<list>/<md5>.bin` over HTTPS 443) carry no
build label and no player id, so the only key is the client IP: let in an
IP that passed the CC or MP build check in the last 15 minutes.

**Where they are served (2026-11-02):** not on devel's box. The CDN host
leads to `https://rr3-assets.example.org`, static storage behind
Cloudflare (R2 or similar): the packs were uploaded there from the box on
2026-10-28 (same md5). No server of ours or devel's sees those requests, so
the check has to run in Cloudflare. The options are in #248:
- **A:** a Worker that asks CC "is this IP admitted?" (recommended);
- **B:** a WAF rule with an IP list that CC keeps up to date;
- **C:** packs served from the box again;
- **D:** signed URLs (needs a lib change).

**What already exists (v1.1):** `AdmitFile` and CC's `--build-admit-file`
share admitted IPs with a server **on the same box**. That still works,
but nothing on the box serves the packs now. devel's `serve_assets.py` only
gets the `/assetman/` fallback and the old Caddy-CA sites
(server-box.md), so the Python snippet written for it is
not used.

**Same IP on both routes:** one phone (2026-11-02) reached CC directly and
Cloudflare from the same IPv4 address. Phones with IPv6 may show a
different address to Cloudflare. If so: turn off IPv6 compatibility for
the zone, or give `servers.example.org` an IPv6 record.

## Files to run CC + MP

All in one folder: `rr3_cc_server.py`, `rr3_cc_blob.py`,
`rr3_build_policy.py`, `rr3_mp_server.py` (MP imports from
`rr3_cc_server.py`, both import `rr3_build_policy.py` even without
`--build-allowlist`), the allowlist file, and `server.key` and `data/`.
A server on the same box that uses the admit file needs only
`rr3_build_policy.py` next to it, plus read access to the allowlist and
the admit file.

[Details](details/build-policy-details.md)
