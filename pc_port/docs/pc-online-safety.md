# PC port: online mode only by choice, safe redirects and proxy

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes S1 and S3 of the security review
(../analysis/pc-security-review.md,
issue #1223). Builds on the certificate checks
([pc-tls-our-ca.md](pc-tls-our-ca.md), S2). **Untested:** compiled for
Windows with zig/clang only, never built with MSVC or run.

## S1: online mode is the player's choice

**Before:** after **Extract**, the launcher turned **Online mode** on by
itself when the lib looked like a patched 14.0.1 (`configurator.cpp`).

**Now:** after the "Extraction complete" box, a second box asks:

```
Online mode                                           [?]

This game lib can play online.

Turn on Online mode now?

Online mode connects to the internet: game servers and downloads.
Offline, the game makes no network connection.

You can change this any time with the Online mode switch (Graphics tab).

                                         [ Yes ]  [[ No ]]
```

- **No** is the default button: Enter answers No. The box has no close
  button (Windows' Yes/No box), so the player has to pick one.
- **Yes:** Online mode on, saved, toast "Online mode on".
- **No:** nothing changes, toast "Online mode stays off (Graphics tab)".
- Asked only when the lib passes the patched-lib check or (since
  upstream v1.3.0) is a Project Resurrection lib, and Online mode is
  off. If it is already on, nothing is asked and nothing changes.

**Since upstream v1.3.0** (merged 2026-12-01,
[pc-upstream-merges.md](pc-upstream-merges.md)), upstream turns Online
mode on by itself in two more places and opens web links offline. Ours:
- **Play**, Project Resurrection lib with no `.depot` (it downloads its
  game data, so it can't start offline), Online mode off: a Yes/No box,
  default No, "needs Online mode to start. Turn on Online mode and
  play?". Yes: on, saved, the game starts. No: the launcher stays open.
- **Direct launch** (`--play`), same case: the game doesn't start; the
  console says to turn Online mode on in the launcher or pass `--online`.
- **Web links** (in-game news, support, any "open in browser"): opened
  only in Online mode; offline they are logged as suppressed.

**Since upstream v1.3.1** (merged 2026-12-02): every extracted APK gets
its own version folder (`versions/<id>`) with a `profile.ini` that also
stores `online_mode`. Upstream turned Online mode on by itself in two
more places. Ours:
- **Extract** into a version folder: no longer turns it on; the question
  above decides (and the answer is recorded for that version).
- **Switching version** (Version list on Files & saves, or the next
  version after **Delete**): `profile.ini` can turn Online mode **off**,
  never **on**. If that version was last used online and Online mode is
  off, a Yes/No box asks, default No: "The version "<name>" was last used
  with Online mode on. Turn on Online mode now?" No: it stays off.
- A direct launch reads only `rr3_pc.ini`, never `profile.ini`.

## S3: redirects

**Before:** WinHTTP followed every redirect for every host except ours: to
any host, from https down to plain http, with the game's headers and body.

**What needs a redirect (checked in the repo):** asset downloads.
The lib asks `https://cdn-assets-01.example.org//rr3/live/…`, and devel's
Caddy answers `302` to `https://rr3-assets.example.org/…`
(../../docs/server-box.md). That's
https → https, **another host**, GET. Since CC v6.23 the update pack can
also go CC → `302` → `cdn-assets-01` → `302` → `rr3-assets` (two hops).
So "same host only" would break every car, track and update download. CC
itself (`servers.example.org`) doesn't redirect. EA's hosts are gone.

**Now:** WinHTTP follows no redirect. The port follows one itself only if:

| Rule | Why |
|---|---|
| never https → http | the review's main point |
| plain http only to the same host and port | plain text never leaves the host the game chose |
| to another host: https, no body, only harmless headers (`Range`, `If-Range`, `Accept*`, `If-None-Match`, `If-Modified-Since`) | the game's session, PRR and cookie headers stay with its own host; `Range` keeps resumed downloads working |
| 301/302 on POST and every 303 become a GET without body; a 307/308 that would resend a body to another host is not followed | as WinHTTP, browsers and Android do; a body never goes to a host the game didn't name |
| at most 5 redirects | the asset flow needs 2 |

**Certificates still apply:** every hop is a new request through the same
code, so a hop to `servers.example.org` gets our-CA-only, every other hop
the Windows check. A redirect that isn't followed goes to the game as the
answer (it sees a `3xx`, as it did before for our host) and the console
logs, always:

```
[PRR NET] cdn-assets-01.example.org: redirect 302 to example.com not followed: https to plain http.
```

Only the host is logged (a redirect address can carry a token).

## S3: proxy

**Before:** `WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY`, which also runs WPAD
("Automatically detect settings", on by default in Windows): on a hostile
LAN anyone answering the WPAD lookup becomes the game's proxy.

**Now:**
1. A proxy the player set by hand in Windows (Settings → Network →
   Proxy → "Use a proxy server") is used, with its bypass list.
2. Otherwise WinHTTP's own setting (`WINHTTP_ACCESS_TYPE_DEFAULT_PROXY`:
   `netsh winhttp`, direct unless an admin set one).
3. Never auto-detection (WPAD). A setup script (PAC) isn't used either;
   the console says so once.

**Why not plain `DEFAULT_PROXY` or `NO_PROXY`:** both ignore the proxy in
Windows' settings, so a player who can only get out through a proxy they
set would lose online play. `NO_PROXY` also ignores `netsh winhttp`. The
manual proxy is a choice the player made. WPAD is not.

## Not changed

- Offline mode makes no connection and opens no web page, as before.
- The certificate checks ([pc-tls-our-ca.md](pc-tls-our-ca.md)) are
  unchanged and run on every hop.
- The updater (`updater.cpp`, off in PRR builds) still uses
  `AUTOMATIC_PROXY`. It can't run, so it is left alone.

Every step, the full diff and the Windows test:
[details/pc-online-safety-details.md](details/pc-online-safety-details.md).
