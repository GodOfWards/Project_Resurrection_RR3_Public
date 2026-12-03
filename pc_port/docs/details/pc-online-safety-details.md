# PC port: online mode only by choice, safe redirects and proxy (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-online-safety.md](../pc-online-safety.md). Issue #1223,
review findings S1 and S3
(../../analysis/pc-security-review.md).
Base: `main` at `07b5c79` (after the TLS fix, PR #1264). Files changed:
`pc_port/port/src/configurator.cpp`, `pc_port/port/src/java_offline_stubs.cpp`.
Every changed line carries a `// PRR:` comment.

## S1: `configurator.cpp`, `HitKind::BtnExtractApk`

Upstream, after a good extraction:

```cpp
if (data_status.is_patched_14_0_1 && !cfg.online_mode) {
    cfg.online_mode = true;
    sp_online_mode.target = 1.0f;
    st += "\nOnline mode enabled automatically for patched build.";
}
SaveConfig(config_path, cfg);
```

Now:

1. `SaveConfig`, the "Libraries verified" toast and the "Extraction
   complete" box, as before (without the auto-on line).
2. If `data_status.is_patched_14_0_1 && !cfg.online_mode`:
   `MessageBoxW(..., MB_YESNO | MB_DEFBUTTON2 | MB_ICONQUESTION)`, title
   "Online mode", text in the summary.
3. `IDYES`: `cfg.online_mode = true`, the switch animates on
   (`sp_online_mode.target = 1.0f`, `StartAnimTimer()`), `SaveConfig`
   again, toast "Online mode on".
4. Anything else (`IDNO`): no change, toast "Online mode stays off
   (Graphics tab)".

The question comes after the extraction box so the two don't mix: the
first is a result, the second a choice. The Online mode switch is on the
**Graphics** tab (`active_tab == 1`, `nav_labels`).

### Since upstream v1.3.0 (`294e0ba`, merged 2026-12-01)

Upstream now auto-enables for `is_project_resurrection ||
is_patched_14_0_1` after Extract, on **Play**, and on a direct launch,
and dropped the offline check on every browser path. What we did, with
the diffs: [pc-upstream-merges-details.md](pc-upstream-merges-details.md)
(conflicts 2 to 5). In short:

- Extract: the question above, for both kinds of lib; upstream's
  "Clear data" tip stays in the extraction box.
- `HitKind::BtnPlay`: Yes/No box (default No) when
  `is_project_resurrection && !has_depot && !online_mode`; anything but
  Yes cancels Play.
- `main.cpp`, before the CLI overrides: same case, with `--online`/
  `--offline` taken into account, prints the reason and returns 1.
- `java_offline_stubs.cpp` `OpenBrowserUrlIfHttp`: opens nothing unless
  `g_prr_online` (set from `cfg.online_mode` in `RegisterOfflineStubs`);
  `java_firemint.cpp` `Platform.openURL`: `cfg_.online_mode` check back.

The S3 code below merged without change.

### Since upstream v1.3.1 (`072a2b1`, merged 2026-12-02)

Details and the box text: [pc-upstream-merges-details.md](pc-upstream-merges-details.md)
(items 4, 7, 8). In short:

- `dist_tools.cpp` `ExtractApkToVersionProfile`: the two
  `cfg.online_mode = true` for a Project Resurrection lib are removed.
  The launcher's question after Extract stays; on Yes it also calls
  `SaveVersionProfileMeta` so the version's `profile.ini` records it.
- `dist_tools.cpp` `LoadVersionProfileMeta(base, id, cfg,
  out_wants_online)`: from `profile.ini`, `online_mode=false` is applied,
  `online_mode=true` is not; it sets `*out_wants_online` when Online mode
  is off.
- `configurator.cpp` `AskOnlineForProfile(name)`: the Yes/No box (default
  No), called after `HitKind::DropVersion` and after
  `HitKind::BtnDeleteVersion` loads the next version. Yes: `online_mode`
  on, `SaveConfig`, `SaveVersionProfileMeta`.
- `main.cpp` (direct launch) never reads `profile.ini`.

Every `online_mode = true` after this merge: the ini read
(`config.cpp`), the Graphics switch, the three Yes/No boxes (Extract,
Play, version), `--online`.

### Since upstream `4de1e25` (merged 2026-12-03)

Details: [pc-upstream-merges-details.md](pc-upstream-merges-details.md)
(items 6–8, 16–18).
- `ExtractApkToVersionProfile` got a new branch for extracting into a new
  folder, which set `cfg.online_mode = true` for a Project Resurrection
  lib, and a same-folder one (`is_prr && no data folder`). Both removed;
  the question after Extract decides.
- The legacy "Default" profile now has a `profile.ini` too
  (`<base>\profile.ini`); `LoadVersionProfileMeta` treats it like a
  version's: `off` applies, `on` is only reported.
- New: a profile with no `profile.ini` loads with Online mode off;
  **New version** starts off; the launcher's start loads the active
  profile's `profile.ini` without asking (off only).

The list of every `online_mode = true` is unchanged.

## S3: `java_offline_stubs.cpp`

### Structure

- The old `ExecuteWinHttpRequest` body is now `PrrExecuteHop(req, hop)`:
  one request for `hop.url` / `hop.method`, body only if `hop.send_body`,
  and only `PrrHeaderOkCrossHost` headers if `hop.cross_host`. Everything
  else in it, the certificate checks included, is unchanged.
- The new `ExecuteWinHttpRequest(req)` (same signature, same caller: the
  `HttpRequest.post` worker thread) loops over hops.

### `PrrExecuteHop` changes

| Step | Before | Now |
|---|---|---|
| URL, method | `req->url`, `req->method` (or GET) | `hop.url`, `hop.method` |
| Session | `WinHttpOpen(AUTOMATIC_PROXY)`, fallback `DEFAULT_PROXY` | `PrrOpenSession` (below) |
| Redirect policy | `NEVER` for our host, `ALWAYS` for others; failure ignored | `NEVER` for every host; if it can't be set, the request is dropped and logged (`[PRR NET] … can't turn off WinHTTP's redirects`) |
| Headers | all the game's (but `User-Agent`, which is the session's) | the same, except on a hop to another host: only `Range`, `If-Range`, `Accept`, `Accept-Encoding`, `Accept-Language`, `If-None-Match`, `If-Modified-Since` |
| Default `Content-Type` | if the request has a body | if this hop sends the body |
| Body | `req->body` | `req->body` only if `hop.send_body` |
| Reading the answer | always | not for a 301/302/303/307/308 with `Location` (its `content_length` is set to 0) |

Not reading a redirect's body: nothing uses it (followed: thrown away; not
followed: the game only sees a `3xx`), and a 302 whose chunked body never
ends (seen once on devel's presigned-R2 server, `docs/server-box.md`)
would otherwise hold the hop until its timeout.

### The loop (`ExecuteWinHttpRequest`)

1. `hop` = the game's URL and method (GET if empty), body on, same host.
   `origin` = scheme, host (lower case) and port of the game's URL.
2. `PrrExecuteHop`. Return its result unless: the network worked, the
   status is 301, 302, 303, 307 or 308, the request wasn't closed by the
   game, and there is a `Location` header.
3. After 5 followed redirects (`kPrrMaxRedirects`): not followed.
4. `PrrNextHop` resolves `Location` against the current URL:
   - `http://…` / `https://…`: as is; another `scheme://`: refused;
   - `//host/x`: the current scheme;
   - `/x`: the current scheme, host and port;
   - `x`: the current path's folder.
5. Refused if: not http(s); https → http; plain http to another host or
   port than the current hop.
6. Method: 303 → GET without body (HEAD stays HEAD); 301/302 on POST →
   GET without body; otherwise the same method, body as before.
7. `cross_host` = the target's scheme, host or port differs from `origin`
   (the game's own URL, so a hop back to the game's host gets its
   headers again). Refused if `cross_host` and a body would be sent.
8. Refused: one `[PRR NET]` line (current host, status, target host,
   reason) and the `3xx` goes to the game. Followed: `hop` = the new one,
   back to 2. With `verbose_logs`: `[ONLINE] redirect 302 -> host (GET, other host)`.

Each hop is a new WinHTTP session, connection and request, so:
- **the certificate checks run on every hop:** `PrrTlsState` is built
  from the hop's own host. A hop to `servers.example.org` gets our CA
  only; any other host the Windows check;
- **no cookies carry from one hop to the next** (WinHTTP keeps cookies
  per session). Before, WinHTTP's own redirect kept them. No flow is
  known to need it (untested assumption, below).

### `PrrOpenSession` (proxy)

1. `WinHttpGetIEProxyConfigForCurrentUser`: Windows' proxy settings for
   this user.
2. `lpszProxy` set (manual proxy): `WinHttpOpen(NAMED_PROXY, lpszProxy,
   lpszProxyBypass or none)`. Same string format as WinHTTP's
   (`host:port` or `http=…;https=…`), `<local>` in the bypass list works.
3. Else if `lpszAutoConfigUrl` (PAC) is set: not used; logged once:
   `[PRR NET] Windows has a proxy setup script (PAC); the game doesn't use it (set the proxy by hand to use one).`
4. `fAutoDetect` (WPAD) is never used.
5. No session yet: `WinHttpOpen(DEFAULT_PROXY)` (`netsh winhttp`
   setting; direct when none, the usual case).
6. The three strings are freed with `GlobalFree`.

| Option | Player behind a proxy they set | Hostile LAN (WPAD) | Chosen |
|---|---|---|---|
| upstream `AUTOMATIC_PROXY` | works | **proxy injected** | no |
| `DEFAULT_PROXY` only | **no connection** (it reads `netsh winhttp`, not Windows' settings) | safe | no |
| `NO_PROXY` | **no connection** | safe | no |
| manual proxy, else `DEFAULT_PROXY` | works (manual); PAC users must set it by hand | safe | **yes** |

## Hosts checked (from the repo, not guessed)

| Flow | Hops | Followed now? |
|---|---|---|
| Car, track packs (PRR libs, `cc-local` part `cdn`) | `https://cdn-assets-01.example.org//rr3/live/…` → 302 → `https://rr3-assets.example.org/…` (`docs/server-box.md`, Caddy `:60205`) | yes: https → https, GET, `Range` kept |
| Update pack on R2 (CC v6.23, `--asset-r2`) | `cdn-assets-01` (CC via Caddy) → 302 → `cdn-assets-01//rr3/live/prr_updates/…` → 302 → `rr3-assets` (`docs/cloudcell-test-server.md`) | yes, 2 hops |
| `/assetman/*` fallback | → 302 → `rr3-assets` | yes: the POST becomes a GET without body on a 302, as WinHTTP's own redirect did as far as known |
| CC syncs, `/time` (`servers.example.org:62002`) | CC sends no redirect | no change |
| develified lib: EA hosts (`*.cloudcell.com`, `firemonkeys.akamaized.net`) | dead or unknown | rules above |
| OMP (`:62000`) | own socket protocol, not WinHTTP | not affected |

## Checks done here

- `zig c++ -target x86_64-windows-gnu -std=c++20 -Wall -Wextra -c` (zig
  0.17.1, MinGW headers) on both files: compiles; no warning in the new
  code (the remaining warnings are upstream's: missing field initialisers,
  and the TLS fix's MSVC-only `#pragma comment`).
- Not built with MSVC, not linked, not run. The port's tests
  (`port/tests/`) run on Windows only and don't cover these paths.
- md5 after the change (before the v1.3.0 merge; the merge's md5s are in
  [pc-upstream-merges-details.md](pc-upstream-merges-details.md)): `java_offline_stubs.cpp`
  `4f7087ee972d7b22f4bcfd1654f0d16d`, `configurator.cpp`
  `ee85cc61c88fba71161dc5abf8577578`.

## Untested assumptions

- The game handles a `3xx` it gets back (redirect not followed) like any
  other failed answer. It already got one for our host since the TLS fix.
- No game flow needs cookies kept across a redirect.
- `MB_YESNO` has no working close button or Esc on any Windows version
  the port supports, so the box can't be dismissed without an answer.
- A manual proxy string from Windows' settings is accepted by
  `WINHTTP_ACCESS_TYPE_NAMED_PROXY` as is.

## Test (Tom, Windows, when a PC build is made)

1. **S1:** fresh ini, select a PRR APK, **Extract**. After "Extraction
   complete" the "Online mode" box appears; press Enter → the switch
   stays off, the toast says "Online mode stays off". Extract again,
   answer Yes → the switch turns on and stays on after restarting the
   launcher. Extract once more → no question.
2. **Redirect followed:** online, a missing car pack downloads (console
   with `verbose_logs`: `[ONLINE] redirect 302 -> rr3-assets.example.org (GET, other host)`).
3. **Redirect refused:** with a small local server that answers
   `302 Location: http://example.com/` to the game (e.g. a hosts line for
   a test host), the console shows
   `[PRR NET] …: redirect 302 to example.com not followed: https to plain http.`
   Optional; needs a test lib pointing at that host.
4. **Proxy:** Windows Settings → Proxy → "Use a proxy server" pointing at
   a local proxy (e.g. mitmproxy, its CA *not* trusted) → CC requests go
   through it and fail with `[PRR TLS]` (proves the proxy is used and our
   CA still applies). Turn it off; with "Automatically detect settings" on
   and no manual proxy, requests go direct.
5. Note in #1223: Windows version, exe md5, the log lines.

## Full diff

```diff
diff --git a/pc_port/port/src/configurator.cpp b/pc_port/port/src/configurator.cpp
index e8565b8..6d22f1b 100644
--- a/pc_port/port/src/configurator.cpp
+++ b/pc_port/port/src/configurator.cpp
@@ -2142,14 +2142,30 @@ public:
                 }
                 data_status = CheckGameDataStatus(cfg);
                 if (ok) {
-                    if (data_status.is_patched_14_0_1 && !cfg.online_mode) {
-                        cfg.online_mode = true;
-                        sp_online_mode.target = 1.0f;
-                        st += "\nOnline mode enabled automatically for patched build.";
-                    }
+                    // PRR: online mode is never switched on without the player
+                    // choosing it (issue #1223, S1; pc_port/docs/pc-online-safety.md).
+                    // Upstream turned it on by itself for a patched lib.
                     SaveConfig(config_path, cfg);
                     SetToast(L"Libraries verified", kColGreen);
                     MessageBoxW(hwnd, Utf8ToWide(st).c_str(), L"Extraction complete", MB_OK | MB_ICONINFORMATION);
+                    if (data_status.is_patched_14_0_1 && !cfg.online_mode) {  // PRR: ask, default No
+                        int ans = MessageBoxW(hwnd,
+                            L"This game lib can play online.\n\n"
+                            L"Turn on Online mode now?\n\n"
+                            L"Online mode connects to the internet: game servers and "
+                            L"downloads. Offline, the game makes no network connection.\n\n"
+                            L"You can change this any time with the Online mode switch (Graphics tab).",
+                            L"Online mode", MB_YESNO | MB_DEFBUTTON2 | MB_ICONQUESTION);
+                        if (ans == IDYES) {
+                            cfg.online_mode = true;
+                            sp_online_mode.target = 1.0f;
+                            SaveConfig(config_path, cfg);
+                            StartAnimTimer();
+                            SetToast(L"Online mode on", kColGreen);
+                        } else {
+                            SetToast(L"Online mode stays off (Graphics tab)");
+                        }
+                    }
                 } else {
                     SetToast(L"Extraction failed", kColRed);
                     MessageBoxW(hwnd, Utf8ToWide(st).c_str(), L"Extraction failed", MB_OK | MB_ICONERROR);
diff --git a/pc_port/port/src/java_offline_stubs.cpp b/pc_port/port/src/java_offline_stubs.cpp
index cbf3ffe..e357348 100644
--- a/pc_port/port/src/java_offline_stubs.cpp
+++ b/pc_port/port/src/java_offline_stubs.cpp
@@ -15,6 +15,7 @@
 #include <cctype>
 #include <cstdio>
 #include <cstring>
+#include <cwctype>  // PRR: std::towlower (PrrCrack)
 #include <filesystem>
 #include <fstream>
 #include <memory>
@@ -325,9 +326,158 @@ void PrrLogTlsFailure(const PrrTlsState& st, DWORD err) {
     }
 }
 
-CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReqState>& req) {
+// PRR: online safety (issue #1223, S3; pc_port/docs/pc-online-safety.md).
+// Redirects are followed by hand (ExecuteWinHttpRequest below), one request
+// per hop, and the proxy no longer comes from auto-detection (WPAD).
+
+// One hop of a request: what changes from the game's own request.
+struct PrrHop {
+    std::string url;
+    std::string method;
+    bool send_body = true;    // false once a 301/302/303 turned the request into a GET
+    bool cross_host = false;  // another host than the game's: only harmless headers
+};
+
+constexpr int kPrrMaxRedirects = 5;
+
+bool PrrIsRedirect(int s) {
+    return s == 301 || s == 302 || s == 303 || s == 307 || s == 308;
+}
+
+// Headers that may go to another host than the one the game asked for. The
+// game's other headers (session, PRR tokens, cookies) stay with its own host.
+bool PrrHeaderOkCrossHost(const std::string& name) {
+    static const char* const kOk[] = {"range", "if-range", "accept", "accept-encoding",
+                                      "accept-language", "if-none-match", "if-modified-since"};
+    std::string low = ToLowerStr(name);
+    for (const char* k : kOk) {
+        if (low == k) return true;
+    }
+    return false;
+}
+
+std::string PrrHeaderValue(const CloudcellHttpResult& r, const char* lower_name) {
+    for (const auto& kv : r.resp_headers) {
+        if (ToLowerStr(kv.first) == lower_name && !kv.second.empty()) return kv.second.front();
+    }
+    return {};
+}
+
+struct PrrUrlParts {
+    bool ok = false;
+    bool https = false;
+    std::wstring host;  // lower case
+    INTERNET_PORT port = 0;
+    std::wstring path;  // path only, no query
+};
+
+PrrUrlParts PrrCrack(const std::string& url) {
+    PrrUrlParts p;
+    std::wstring w = Utf8ToWideStr(url);
+    URL_COMPONENTS uc{};
+    uc.dwStructSize = sizeof(uc);
+    wchar_t host[256]{};
+    wchar_t path[4096]{};
+    uc.lpszHostName = host;
+    uc.dwHostNameLength = static_cast<DWORD>(std::size(host));
+    uc.lpszUrlPath = path;
+    uc.dwUrlPathLength = static_cast<DWORD>(std::size(path));
+    if (w.empty() || !WinHttpCrackUrl(w.c_str(), static_cast<DWORD>(w.size()), 0, &uc)) return p;
+    if (uc.nScheme != INTERNET_SCHEME_HTTPS && uc.nScheme != INTERNET_SCHEME_HTTP) return p;
+    if (host[0] == L'\0') return p;
+    p.ok = true;
+    p.https = (uc.nScheme == INTERNET_SCHEME_HTTPS);
+    p.host = host;
+    std::transform(p.host.begin(), p.host.end(), p.host.begin(), [](wchar_t c) { return static_cast<wchar_t>(std::towlower(c)); });
+    p.port = uc.nPort;
+    p.path = (path[0] != L'\0') ? std::wstring(path) : L"/";
+    return p;
+}
+
+bool PrrSameOrigin(const PrrUrlParts& a, const PrrUrlParts& b) {
+    return a.https == b.https && a.host == b.host && a.port == b.port;
+}
+
+// The next hop after a redirect from `cur`, or why it isn't followed.
+std::string PrrNextHop(const PrrHop& cur, const PrrUrlParts& origin, int status, const std::string& location,
+                       bool has_body, PrrHop& next) {
+    PrrUrlParts from = PrrCrack(cur.url);
+    if (!from.ok) return "can't read the current URL";
+    // Location may be absolute, scheme-relative (//host/x), absolute-path (/x) or relative (x).
+    std::string scheme = from.https ? "https" : "http";
+    std::string target;
+    std::string low = ToLowerStr(location);
+    if (low.rfind("https://", 0) == 0 || low.rfind("http://", 0) == 0) {
+        target = location;
+    } else if (location.find("://") != std::string::npos) {
+        return "not an http or https address";
+    } else if (location.rfind("//", 0) == 0) {
+        target = scheme + ":" + location;
+    } else {
+        std::string base = scheme + "://" + WideToUtf8Str(from.host) + ":" + std::to_string(from.port);
+        if (location.rfind("/", 0) == 0) {
+            target = base + location;
+        } else {
+            std::string dir = WideToUtf8Str(from.path);
+            dir.erase(dir.rfind('/') + 1);  // the path always starts with '/'
+            target = base + dir + location;
+        }
+    }
+    PrrUrlParts to = PrrCrack(target);
+    if (!to.ok) return "not an http or https address";
+    if (from.https && !to.https) return "https to plain http";
+    if (!to.https && (to.host != from.host || to.port != from.port)) return "plain http to another host";
+
+    next.url = target;
+    next.method = cur.method;
+    next.send_body = cur.send_body;
+    if (status == 303 && cur.method != "HEAD") {
+        next.method = "GET";
+        next.send_body = false;
+    } else if ((status == 301 || status == 302) && cur.method == "POST") {
+        next.method = "GET";  // as WinHTTP, browsers and Android do
+        next.send_body = false;
+    }
+    next.cross_host = !PrrSameOrigin(to, origin);
+    if (next.cross_host && next.send_body && has_body) return "it would send the request body to another host";
+    return {};
+}
+
+// A proxy the player set by hand in Windows (Settings > Network > Proxy,
+// "Use a proxy server") is used. Otherwise WinHTTP's own setting (netsh
+// winhttp; direct unless an admin set one). Never auto-detection (WPAD) or
+// a setup script (PAC).
+HINTERNET PrrOpenSession(const std::wstring& ua) {
+    HINTERNET h = nullptr;
+    WINHTTP_CURRENT_USER_IE_PROXY_CONFIG ie{};
+    if (WinHttpGetIEProxyConfigForCurrentUser(&ie)) {
+        if (ie.lpszProxy && *ie.lpszProxy) {
+            h = WinHttpOpen(ua.c_str(), WINHTTP_ACCESS_TYPE_NAMED_PROXY, ie.lpszProxy,
+                            (ie.lpszProxyBypass && *ie.lpszProxyBypass) ? ie.lpszProxyBypass
+                                                                         : WINHTTP_NO_PROXY_BYPASS,
+                            0);
+        } else if (ie.lpszAutoConfigUrl && *ie.lpszAutoConfigUrl) {
+            static std::atomic<bool> logged{false};
+            if (!logged.exchange(true)) {
+                std::fprintf(stderr, "[PRR NET] Windows has a proxy setup script (PAC); the game doesn't use it "
+                                     "(set the proxy by hand to use one).\n");
+            }
+        }
+        if (ie.lpszProxy) GlobalFree(ie.lpszProxy);
+        if (ie.lpszProxyBypass) GlobalFree(ie.lpszProxyBypass);
+        if (ie.lpszAutoConfigUrl) GlobalFree(ie.lpszAutoConfigUrl);
+    }
+    if (!h) {
+        h = WinHttpOpen(ua.c_str(), WINHTTP_ACCESS_TYPE_DEFAULT_PROXY, WINHTTP_NO_PROXY_NAME,
+                        WINHTTP_NO_PROXY_BYPASS, 0);
+    }
+    return h;
+}
+
+// PRR: was ExecuteWinHttpRequest; now one hop (the URL, method and body of `hop`).
+CloudcellHttpResult PrrExecuteHop(const std::shared_ptr<CloudcellHttpReqState>& req, const PrrHop& hop) {
     CloudcellHttpResult res;
-    std::wstring wurl = Utf8ToWideStr(req->url);
+    std::wstring wurl = Utf8ToWideStr(hop.url);  // PRR: was req->url
     URL_COMPONENTS uc{};
     uc.dwStructSize = sizeof(uc);
     wchar_t host_buf[256]{};
@@ -353,12 +503,8 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
                          ? "RealRacing3/14.0.1 (Linux; Android 12; SM-S918B)"
                          : req->user_agent;
     std::wstring wua = Utf8ToWideStr(ua);
-    HINTERNET h_sess = WinHttpOpen(wua.c_str(), WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,
-                                   WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
-    if (!h_sess) {
-        h_sess = WinHttpOpen(wua.c_str(), WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,
-                             WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
-    }
+    // PRR: no WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY (it runs WPAD); see PrrOpenSession.
+    HINTERNET h_sess = PrrOpenSession(wua);
     if (!h_sess) return res;
 
     int t_ms = std::clamp(req->timeout_ms, 5000, 60000);
@@ -377,7 +523,7 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
         return res;
     }
 
-    std::wstring wmethod = Utf8ToWideStr(req->method.empty() ? "GET" : req->method);
+    std::wstring wmethod = Utf8ToWideStr(hop.method);  // PRR: was req->method (or GET)
     HINTERNET h_req = WinHttpOpenRequest(h_conn, wmethod.c_str(), full_path.c_str(), nullptr,
                                          WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES,
                                          is_https ? WINHTTP_FLAG_SECURE : 0);
@@ -418,24 +564,35 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
             return res;
         }
     }
-    // PRR: no redirects for our host: the check above is for its own
-    // connection, and CC never redirects. Other hosts keep upstream's policy.
-    DWORD redir = tls.pinned ? WINHTTP_OPTION_REDIRECT_POLICY_NEVER : WINHTTP_OPTION_REDIRECT_POLICY_ALWAYS;
-    WinHttpSetOption(h_req, WINHTTP_OPTION_REDIRECT_POLICY, &redir, sizeof(redir));
+    // PRR: WinHTTP follows no redirect, for any host. ExecuteWinHttpRequest
+    // follows the safe ones itself, each as a new hop with the checks above
+    // (issue #1223, S3; the TLS fix had this for our host only).
+    DWORD redir = WINHTTP_OPTION_REDIRECT_POLICY_NEVER;
+    if (!WinHttpSetOption(h_req, WINHTTP_OPTION_REDIRECT_POLICY, &redir, sizeof(redir))) {
+        // PRR: never send with WinHTTP's default policy (it follows redirects).
+        std::fprintf(stderr, "[PRR NET] %s: can't turn off WinHTTP's redirects (error %lu). Request dropped.\n",
+                     WideToUtf8Str(tls.host).c_str(), static_cast<unsigned long>(GetLastError()));
+        WinHttpCloseHandle(h_req);
+        WinHttpCloseHandle(h_conn);
+        WinHttpCloseHandle(h_sess);
+        return res;
+    }
 
+    const bool send_body = hop.send_body && !req->body.empty();  // PRR: no body after POST -> GET
     bool has_ct = false;
     std::wstring hdr_block;
     for (const auto& [k, v] : req->headers) {
+        if (hop.cross_host && !PrrHeaderOkCrossHost(k)) continue;  // PRR: game's headers stay with its host
         if (ToLowerStr(k) == "content-type") has_ct = true;
         if (ToLowerStr(k) == "user-agent") continue;
         hdr_block += Utf8ToWideStr(k + ": " + v + "\r\n");
     }
-    if (!req->body.empty() && req->add_default_headers && !has_ct) {
+    if (send_body && req->add_default_headers && !has_ct) {  // PRR: was !req->body.empty()
         hdr_block += L"Content-Type: application/x-www-form-urlencoded\r\n";
     }
 
-    const void* body_ptr = req->body.empty() ? WINHTTP_NO_REQUEST_DATA : req->body.data();
-    const DWORD body_len = static_cast<DWORD>(req->body.size());
+    const void* body_ptr = send_body ? req->body.data() : WINHTTP_NO_REQUEST_DATA;  // PRR: send_body
+    const DWORD body_len = send_body ? static_cast<DWORD>(req->body.size()) : 0;    // PRR: send_body
     BOOL ok = WinHttpSendRequest(h_req,
                                  hdr_block.empty() ? WINHTTP_NO_ADDITIONAL_HEADERS : hdr_block.c_str(),
                                  hdr_block.empty() ? 0 : static_cast<DWORD>(-1L),
@@ -469,8 +626,11 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
         }
     }
 
+    // PRR: a redirect's body is not read (nothing uses it, and one that never
+    // ends would hold the request until its timeout).
+    const bool skip_body = PrrIsRedirect(res.http_status) && !PrrHeaderValue(res, "location").empty();
     std::vector<uint8_t> chunk(65536);
-    while (!req->closed.load(std::memory_order_acquire)) {
+    while (!skip_body && !req->closed.load(std::memory_order_acquire)) {  // PRR: skip_body
         DWORD avail = 0;
         if (!WinHttpQueryDataAvailable(h_req, &avail) || avail == 0) break;
         DWORD to_read = std::min<DWORD>(avail, static_cast<DWORD>(chunk.size()));
@@ -482,6 +642,7 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
     if (res.content_length == 0 && !res.resp_body.empty()) {
         res.content_length = static_cast<int>(res.resp_body.size());
     }
+    if (skip_body) res.content_length = 0;  // PRR: the body wasn't read
 
     WinHttpCloseHandle(h_req);
     WinHttpCloseHandle(h_conn);
@@ -489,6 +650,55 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
     return res;
 }
 
+// PRR: redirects (issue #1223, S3; pc_port/docs/pc-online-safety.md).
+// Upstream let WinHTTP follow every redirect (REDIRECT_POLICY_ALWAYS): to any
+// host, from https down to plain http, with the game's headers and body.
+// Now WinHTTP follows none, and this loop follows a redirect only if:
+//  - it is not https -> http, and plain http stays on the same host and port;
+//  - to another host than the game's: no body (a 301/302/303 turns POST into
+//    GET; a 307/308 that would resend a body is not followed), and only the
+//    headers in PrrHeaderOkCrossHost (Range and the like);
+//  - at most kPrrMaxRedirects hops.
+// Every hop is a new request through PrrExecuteHop, so it gets the same
+// certificate checks as the first: our CA for servers.example.org, Windows'
+// store for every other host. A redirect not followed goes to the game as
+// the response (as the TLS fix already did for our host), and is logged.
+// Needed: asset downloads go cdn-assets-01.example.org -> 302 ->
+// rr3-assets.example.org (https to https, another host, GET).
+CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReqState>& req) {
+    PrrHop hop;
+    hop.url = req->url;
+    hop.method = req->method.empty() ? "GET" : req->method;
+    const PrrUrlParts origin = PrrCrack(req->url);
+    for (int n = 0;; ++n) {
+        CloudcellHttpResult res = PrrExecuteHop(req, hop);
+        if (!res.network_ok || !PrrIsRedirect(res.http_status) || req->closed.load(std::memory_order_acquire)) {
+            return res;
+        }
+        const std::string location = PrrHeaderValue(res, "location");
+        if (location.empty()) return res;
+        PrrHop next;
+        std::string why = (n >= kPrrMaxRedirects)
+                              ? "more than " + std::to_string(kPrrMaxRedirects) + " redirects"
+                              : PrrNextHop(hop, origin, res.http_status, location, !req->body.empty(), next);
+        if (!why.empty()) {
+            // Only the host is logged: a redirect address can carry a token.
+            PrrUrlParts from = PrrCrack(hop.url);
+            PrrUrlParts to = PrrCrack(next.url.empty() ? location : next.url);
+            std::fprintf(stderr, "[PRR NET] %s: redirect %d to %s not followed: %s.\n",
+                         WideToUtf8Str(from.host).c_str(), res.http_status,
+                         to.ok ? WideToUtf8Str(to.host).c_str() : "(unreadable address)", why.c_str());
+            return res;
+        }
+        if (IsVerboseLogging()) {
+            std::fprintf(stdout, "[ONLINE] redirect %d -> %s (%s%s)\n", res.http_status,
+                         WideToUtf8Str(PrrCrack(next.url).host).c_str(), next.method.c_str(),
+                         next.cross_host ? ", other host" : "");
+        }
+        hop = std::move(next);
+    }
+}
+
 } // namespace
 
 void RegisterOfflineStubs(ElfLoader& loader, FakeJvm& jvm, FiremintRuntime& firemint, const PcConfig& cfg) {
```
