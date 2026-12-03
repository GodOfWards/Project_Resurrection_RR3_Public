# PC port: certificate checks, our CA for our server (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-tls-our-ca.md](../pc-tls-our-ca.md). Issue #1223. Base:
`port/` on `main` at `3e367b5`. Every changed spot in an upstream file
carries a `// PRR:` comment.

**On upstream v1.3.0** (`294e0ba`, merged 2026-12-01,
[pc-upstream-merges-details.md](pc-upstream-merges-details.md)): the TLS
code merged without change. Upstream's edits to `java_offline_stubs.cpp`
are JNI stubs and browser opens; the TLS block now starts 20 lines
lower (line 187: upstream's `OpenIntentUrlIfHttp` and the S1 browser
check sit above it). The diff below is as it was against v1.2.0. Still one request path:
`HttpRequest.post` → `ExecuteWinHttpRequest` → `PrrExecuteHop`.

| File | Change |
|---|---|
| `src/prr_tls_pins.h` | **new**: `kPrrTlsHost = L"servers.example.org"` and `kPrrCaSha256[]`, the SHA-256 (DER) of each CA we trust for it. One entry today: Tom's main CA |
| `src/java_offline_stubs.cpp` | includes `<wincrypt.h>` and `prr_tls_pins.h`, links `crypt32.lib` with `#pragma comment` (so `CMakeLists.txt` stays unchanged); new `PrrTlsState`, `PrrIsOurHost`, `PrrIsOurCa`, `PrrCheckServerChain`, `PrrTlsCallback`, `PrrLogTlsFailure`; `ExecuteWinHttpRequest` no longer ignores certificate errors |

Not changed: `CMakeLists.txt` (`winhttp` already linked; `crypt32` by
pragma, which MSVC honours), `config.h` (no new setting: the check is always
on), the lib's own `ssl_check` flag (still stored and returned as before;
the port no longer depends on it).

## Where our CA comes from

`docs/cc-https.md` (issue #1015): `tools/rr3_ca.py` makes our CA (EC
P-256, 10 years) and CC's server certificate for `servers.example.org`
(13 months), signed by it. CC serves `server-chain.pem` on port 62002: the
server certificate, then the CA. The APK trusts only that CA for that host
(`rr3_cleartext.py` v2, `res/raw/keep_arcore.xml`). b62 uses **Tom's CA
alone**: "Project Resurrection CA", valid 2026-11-27 to 2036-11-24, SHA-256

```
0000000000000000000000000000000000000000000000000000000000000000
```

(`docs/details/builds-details.md`, b62; the hash both `rr3_ca.py show`
and `rr3_cleartext.py check` print, SHA-256 of the DER certificate).

The CA's PEM is not in the repo and the server couldn't be reached from
the session, so the port pins the **fingerprint**, as the iOS patch does
(`ios/tools/rr3_ios_cc_trust.py`), and takes the CA certificate itself from
the chain CC sends. That's the same trust: a certificate with this SHA-256
is that certificate. If CC ever stopped sending the CA in its chain, every
request to it would fail ("none of our CAs in the server's chain"), never
pass. To embed the PEM later instead, add it to the root store in
`PrrCheckServerChain` step 2.

**Adding a backup CA:** `rr3_ca.py show prr-ca-2/prr-ca.pem`, add its
`sha256` as a second 32-byte entry in `kPrrCaSha256`. A new server
certificate needs no change.

## Which hosts

Found from the patch tools and `tables/builds.csv`, not guessed:

| Lib | Host | Scheme | Check |
|---|---|---|---|
| PRR (b62 on: `cc-local` sync + part `https`) | `servers.example.org:62002` (CC: syncs, `/time`) | https | our CA only |
| PRR (`cc-local` part `cdn`, `fallback`) | `cdn-assets-01.example.org` (assets, Cloudflare, `analysis/asset-download.md`) | https | Windows |
| PRR before b62, or without part `https` | `servers.example.org:62002` | http | none possible |
| develified | `0037-connect.cloudcell.com`, `connect-sandbox.cloudcell.com` (EA, dead), `firemonkeys.akamaized.net` | https | Windows |

OMP (`omp` host `servers.example.org:62000`) is its own socket protocol,
not `ExecuteWinHttpRequest`. Its traffic is unchanged here.

## The check, step by step

In `ExecuteWinHttpRequest`, for an `https://` URL:

1. A `PrrTlsState` on the stack holds the host and whether it is ours
   (`_wcsicmp` with `kPrrTlsHost`; the port doesn't matter).
2. `WINHTTP_OPTION_CONTEXT_VALUE` = its address, and `PrrTlsCallback` is
   set on the request handle for `WINHTTP_CALLBACK_FLAG_SEND_REQUEST |
   WINHTTP_CALLBACK_FLAG_SECURE_FAILURE`.
3. Our host only: `WINHTTP_OPTION_SECURITY_FLAGS` =
   `SECURITY_FLAG_IGNORE_UNKNOWN_CA` (the only flag; upstream also ignored
   wrong name, expired and wrong-use certificates, and did so for every
   host). If the callback or the flag can't be set, the request is dropped
   and logged: it's never sent unchecked. Redirect policy `NEVER` for our
   host. Other hosts keep upstream's `ALWAYS`. (Since 2026-11-30: `NEVER`
   for every host, safe redirects followed by hand, each hop checked:
   [pc-online-safety-details.md](pc-online-safety-details.md).)
4. `WinHttpSendRequest`: after the TLS handshake and before the request
   goes out, WinHTTP calls back with `WINHTTP_CALLBACK_STATUS_SENDING_REQUEST`.
   For our host, `PrrCheckServerChain`:
   1. gets the server certificate (`WINHTTP_OPTION_SERVER_CERT_CONTEXT`);
      its `hCertStore` holds what the server sent;
   2. finds there the certificate whose SHA-256 is in `kPrrCaSha256`;
   3. puts it alone in a memory store and makes a chain engine with it as
      `hExclusiveRoot` (Windows 8 and later): the Windows store is not
      used;
   4. `CertGetCertificateChain` with usage `serverAuth`, no revocation
      check (our CA publishes no revocation list; Android doesn't check
      either); `TrustStatus.dwErrorStatus` must be `CERT_TRUST_NO_ERROR`
      (signatures, dates, CA constraints, usage), and the chain's last
      element must be our CA;
   5. `CertVerifyCertificateChainPolicy(CERT_CHAIN_POLICY_SSL)` with
      `AUTHTYPE_SERVER` and the host name: `dwError` must be 0.

   On any failure the callback records the reason and closes the request
   handle, which aborts the send.
5. After `WinHttpReceiveResponse`, for our host the response is used only
   if the check ran and passed (a second guard, in case a send ever went
   ahead without the callback). Otherwise the request fails.
6. Other hosts: no flags, so Schannel/Windows validates as for any app.
   `WINHTTP_CALLBACK_STATUS_SECURE_FAILURE` gives the reason flags for
   the log line.

### Log lines (stderr, always)

| Line | Meaning |
|---|---|
| `[PRR TLS] HOST: refused, not our server: REASON. Request not sent.` | our host, chain failed step 4 |
| `[PRR TLS] HOST: failed before the certificate check (no connection or TLS error N). Nothing sent.` | our host, the send failed before our check ran (server down, no network, TLS handshake failed) |
| `[PRR TLS] HOST: can't set up the certificate check (error N). Request dropped.` | callback or flag couldn't be set |
| `[PRR TLS] HOST: Windows rejected the certificate (flags 0x…). Request failed.` | another host; flags are `WINHTTP_CALLBACK_STATUS_FLAG_*` (`0x01` revocation check failed, `0x02` invalid certificate, `0x04` revoked, `0x08` unknown CA, `0x10` wrong host name, `0x20` expired or not yet valid, `0x40` wrong use, `0x80000000` TLS channel error) |

## Untested assumptions

- **Closing the request handle inside the `SENDING_REQUEST` callback of a
  synchronous request aborts the send** before headers or body go out,
  and `WinHttpSendRequest` then returns `FALSE`. .NET's `WinHttpHandler`
  uses this pattern for its certificate callback in asynchronous mode.
  Here the request is synchronous. If WinHTTP doesn't abort, one request
  could be sent before the response is thrown away (step 5). The test
  below checks this.
- The server certificate's `hCertStore` holds the intermediate/CA
  certificates the server sent (Schannel's remote store), so our CA is
  found there.
- `servers.example.org`'s live chain is server certificate + Tom's CA
  `ba7f7179…` (as in b62's `rr3_ca.py check` of the box's
  `server-chain.pem`).
- MSVC compiles it as MinGW/clang did (`zig c++ -target
  x86_64-windows-gnu -std=c++20 -Wall -Wextra -c`, no warnings in the new
  code). It has not been linked or run.

## Test (Tom, Windows, when a PC build is made)

1. Online mode on, a PRR lib with part `https` (b62 or later), a test
   member. CC requests work. The console has no `[PRR TLS]` line.
2. **Wrong certificate for our host:** in `C:\Windows\System32\drivers\etc\hosts`
   point `servers.example.org` at a PC that serves https on 62002 with any
   other certificate (e.g. `mitmproxy --mode reverse:https://servers.example.org:62002 -p 62002`,
   or `openssl s_server -accept 62002 -cert x.pem -key x.key -www`). Expected:
   `[PRR TLS] servers.example.org: refused, not our server: …`, the game
   shows no connection, and the fake server's log shows a TLS handshake but
   **no HTTP request** (proves the abort). Remove the hosts line after.
3. **Other hosts:** an asset download from `cdn-assets-01.example.org`
   still works (Windows store).
4. Note in #1223: Windows version, exe md5, the log lines.

## Full diff

```diff
diff --git a/pc_port/port/src/java_offline_stubs.cpp b/pc_port/port/src/java_offline_stubs.cpp
index f2b54b0..cbf3ffe 100644
--- a/pc_port/port/src/java_offline_stubs.cpp
+++ b/pc_port/port/src/java_offline_stubs.cpp
@@ -4,6 +4,11 @@
 #include <bcrypt.h>
 #include <shellapi.h>
 #include <winhttp.h>
+#include <wincrypt.h>  // PRR: certificate checks (prr_tls_pins.h, issue #1223)
+
+#include "prr_tls_pins.h"  // PRR: our CA for servers.example.org
+
+#pragma comment(lib, "crypt32.lib")  // PRR: Cert* functions; linked here so CMakeLists.txt is unchanged
 
 #include <algorithm>
 #include <atomic>
@@ -158,6 +163,168 @@ void ParseRawHttpHeaders(const std::string& raw,
     }
 }
 
+// PRR: certificate checks (issue #1223, pc_port/docs/pc-tls-our-ca.md).
+// The upstream code turned every certificate check off, for every host. Now:
+//  - prr_tls::kPrrTlsHost (our CC): only a chain that ends at one of our CAs
+//    (prr_tls_pins.h) is accepted, checked before any request data is sent;
+//  - every other host: normal Windows validation;
+//  - a failed check fails the request and is always logged ("[PRR TLS]").
+// WinHTTP can't be given a trust root of its own, so for our host it is told
+// to accept an unknown CA, and the status callback below checks the chain
+// itself at WINHTTP_CALLBACK_STATUS_SENDING_REQUEST: after the TLS handshake,
+// before the request's headers and body go out. A bad chain closes the
+// request handle there, so nothing is sent.
+struct PrrTlsState {
+    bool pinned = false;              // host is our CC: our CA only
+    std::wstring host;
+    bool checked = false;             // our check ran at least once
+    bool ok = true;                   // every check passed
+    bool handle_closed = false;       // the callback closed the request handle
+    std::string reason;               // why the check failed
+    DWORD secure_failure_flags = 0;   // WINHTTP_CALLBACK_STATUS_FLAG_* from Windows' own check
+};
+
+bool PrrIsOurHost(const wchar_t* host) {
+    return _wcsicmp(host, prr_tls::kPrrTlsHost) == 0;
+}
+
+bool PrrIsOurCa(PCCERT_CONTEXT c) {
+    BYTE h[32]{};
+    DWORD n = sizeof(h);
+    if (!CryptHashCertificate2(BCRYPT_SHA256_ALGORITHM, 0, nullptr, c->pbCertEncoded, c->cbCertEncoded, h, &n) ||
+        n != sizeof(h)) {
+        return false;
+    }
+    for (const auto& pin : prr_tls::kPrrCaSha256) {
+        if (std::memcmp(pin, h, sizeof(h)) == 0) return true;
+    }
+    return false;
+}
+
+std::string PrrHex(DWORD v) {
+    char buf[16];
+    std::snprintf(buf, sizeof(buf), "0x%08lx", static_cast<unsigned long>(v));
+    return buf;
+}
+
+// The server's chain for our host: empty if good, else why not.
+std::string PrrCheckServerChain(HINTERNET h_req, const wchar_t* host) {
+    PCCERT_CONTEXT leaf = nullptr;
+    DWORD sz = sizeof(leaf);
+    if (!WinHttpQueryOption(h_req, WINHTTP_OPTION_SERVER_CERT_CONTEXT, &leaf, &sz) || !leaf) {
+        return "no server certificate (error " + std::to_string(GetLastError()) + ")";
+    }
+    std::string bad;
+    PCCERT_CONTEXT ca = nullptr;
+    HCERTSTORE roots = nullptr;
+    HCERTCHAINENGINE engine = nullptr;
+    PCCERT_CHAIN_CONTEXT chain = nullptr;
+    do {
+        // 1. One of our CAs among the certificates the server sent (CC sends
+        //    server-chain.pem: server certificate, then our CA).
+        if (!leaf->hCertStore) { bad = "the server sent no chain"; break; }
+        PCCERT_CONTEXT c = nullptr;
+        while ((c = CertEnumCertificatesInStore(leaf->hCertStore, c)) != nullptr) {
+            if (PrrIsOurCa(c)) { ca = c; break; }  // keeps c's reference; freed below
+        }
+        if (!ca) { bad = "none of our CAs in the server's chain"; break; }
+
+        // 2. That CA is the only root this chain may end at.
+        roots = CertOpenStore(CERT_STORE_PROV_MEMORY, 0, 0, 0, nullptr);
+        if (!roots || !CertAddCertificateContextToStore(roots, ca, CERT_STORE_ADD_ALWAYS, nullptr)) {
+            bad = "can't make the root store (error " + std::to_string(GetLastError()) + ")";
+            break;
+        }
+        CERT_CHAIN_ENGINE_CONFIG ecfg{};
+        ecfg.cbSize = sizeof(ecfg);
+        ecfg.hExclusiveRoot = roots;  // Windows 8 or later
+        if (!CertCreateCertificateChainEngine(&ecfg, &engine)) {
+            bad = "can't make a chain engine with our CA as only root (error " +
+                  std::to_string(GetLastError()) + ")";
+            break;
+        }
+
+        // 3. Chain: signatures, dates, server use. No revocation check (our CA
+        //    publishes none; Android doesn't check either).
+        LPSTR usage[] = {const_cast<LPSTR>(szOID_PKIX_KP_SERVER_AUTH)};
+        CERT_CHAIN_PARA para{};
+        para.cbSize = sizeof(para);
+        para.RequestedUsage.dwType = USAGE_MATCH_TYPE_AND;
+        para.RequestedUsage.Usage.cUsageIdentifier = 1;
+        para.RequestedUsage.Usage.rgpszUsageIdentifier = usage;
+        if (!CertGetCertificateChain(engine, leaf, nullptr, leaf->hCertStore, &para, 0, nullptr, &chain) ||
+            !chain) {
+            bad = "can't build the chain (error " + std::to_string(GetLastError()) + ")";
+            break;
+        }
+        if (chain->TrustStatus.dwErrorStatus != CERT_TRUST_NO_ERROR) {
+            bad = "chain not valid (CERT_TRUST " + PrrHex(chain->TrustStatus.dwErrorStatus) + ")";
+            break;
+        }
+        const CERT_SIMPLE_CHAIN* simple = chain->cChain ? chain->rgpChain[0] : nullptr;
+        if (!simple || simple->cElement < 2 ||
+            !PrrIsOurCa(simple->rgpElement[simple->cElement - 1]->pCertContext)) {
+            bad = "the chain doesn't end at our CA";
+            break;
+        }
+
+        // 4. Host name (and the rest of Windows' TLS server policy).
+        SSL_EXTRA_CERT_CHAIN_POLICY_PARA ssl{};
+        ssl.cbSize = sizeof(ssl);
+        ssl.dwAuthType = AUTHTYPE_SERVER;
+        ssl.pwszServerName = const_cast<wchar_t*>(host);
+        CERT_CHAIN_POLICY_PARA pp{};
+        pp.cbSize = sizeof(pp);
+        pp.pvExtraPolicyPara = &ssl;
+        CERT_CHAIN_POLICY_STATUS ps{};
+        ps.cbSize = sizeof(ps);
+        if (!CertVerifyCertificateChainPolicy(CERT_CHAIN_POLICY_SSL, chain, &pp, &ps)) {
+            bad = "can't check the TLS policy (error " + std::to_string(GetLastError()) + ")";
+        } else if (ps.dwError != 0) {
+            bad = "TLS policy: " + PrrHex(ps.dwError) + " (e.g. wrong host name)";
+        }
+    } while (false);
+    if (chain) CertFreeCertificateChain(chain);
+    if (engine) CertFreeCertificateChainEngine(engine);
+    if (roots) CertCloseStore(roots, 0);
+    if (ca) CertFreeCertificateContext(ca);
+    CertFreeCertificateContext(leaf);
+    return bad;
+}
+
+void CALLBACK PrrTlsCallback(HINTERNET h, DWORD_PTR ctx, DWORD status, LPVOID info, DWORD info_len) {
+    auto* st = reinterpret_cast<PrrTlsState*>(ctx);
+    if (!st) return;
+    if (status == WINHTTP_CALLBACK_STATUS_SECURE_FAILURE) {
+        if (info && info_len >= sizeof(DWORD)) st->secure_failure_flags = *static_cast<DWORD*>(info);
+        return;
+    }
+    if (status != WINHTTP_CALLBACK_STATUS_SENDING_REQUEST || !st->pinned || st->handle_closed) return;
+    // Runs before every send on this handle (retries included): each is checked.
+    st->checked = true;
+    std::string bad = PrrCheckServerChain(h, st->host.c_str());
+    if (!bad.empty()) {
+        st->ok = false;
+        st->reason = bad;
+        st->handle_closed = true;
+        WinHttpCloseHandle(h);  // aborts the send: no headers or body go out
+    }
+}
+
+void PrrLogTlsFailure(const PrrTlsState& st, DWORD err) {
+    std::string host = WideToUtf8Str(st.host);
+    if (st.pinned && !st.ok) {
+        std::fprintf(stderr, "[PRR TLS] %s: refused, not our server: %s. Request not sent.\n",
+                     host.c_str(), st.reason.c_str());
+    } else if (st.pinned && !st.checked) {
+        std::fprintf(stderr, "[PRR TLS] %s: failed before the certificate check (no connection or TLS error %lu). Nothing sent.\n",
+                     host.c_str(), static_cast<unsigned long>(err));
+    } else if (err == ERROR_WINHTTP_SECURE_FAILURE) {
+        std::fprintf(stderr, "[PRR TLS] %s: Windows rejected the certificate (flags %s). Request failed.\n",
+                     host.c_str(), PrrHex(st.secure_failure_flags).c_str());
+    }
+}
+
 CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReqState>& req) {
     CloudcellHttpResult res;
     std::wstring wurl = Utf8ToWideStr(req->url);
@@ -220,16 +387,40 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
         return res;
     }
 
-    // Match Android CloudcellTrustManager + ALLOW_ALL_HOSTNAME_VERIFIER (required for private servers
-    // such as Project Resurrection's servers.example.org:62002 which uses a self-signed certificate).
+    // PRR: certificates are checked again (issue #1223). Upstream ignored every
+    // certificate error for every host. Our CC (servers.example.org) has a
+    // certificate from our own CA, which Windows doesn't know: for it only,
+    // Windows is told to accept an unknown CA and PrrTlsCallback checks the
+    // chain against our CA before anything is sent. Every other host: normal
+    // Windows validation, no flags.
+    PrrTlsState tls;
+    tls.host = host_buf;
+    tls.pinned = is_https && PrrIsOurHost(host_buf);
     if (is_https) {
-        DWORD sec_flags = SECURITY_FLAG_IGNORE_UNKNOWN_CA |
-                          SECURITY_FLAG_IGNORE_CERT_CN_INVALID |
-                          SECURITY_FLAG_IGNORE_CERT_DATE_INVALID |
-                          SECURITY_FLAG_IGNORE_CERT_WRONG_USAGE;
-        WinHttpSetOption(h_req, WINHTTP_OPTION_SECURITY_FLAGS, &sec_flags, sizeof(sec_flags));
+        DWORD_PTR ctx = reinterpret_cast<DWORD_PTR>(&tls);
+        bool hooked =
+            WinHttpSetOption(h_req, WINHTTP_OPTION_CONTEXT_VALUE, &ctx, sizeof(ctx)) &&
+            WinHttpSetStatusCallback(h_req, PrrTlsCallback,
+                                     WINHTTP_CALLBACK_FLAG_SEND_REQUEST | WINHTTP_CALLBACK_FLAG_SECURE_FAILURE,
+                                     0) != WINHTTP_INVALID_STATUS_CALLBACK;
+        bool flags_ok = true;
+        if (tls.pinned) {
+            DWORD sec_flags = SECURITY_FLAG_IGNORE_UNKNOWN_CA;
+            flags_ok = WinHttpSetOption(h_req, WINHTTP_OPTION_SECURITY_FLAGS, &sec_flags, sizeof(sec_flags));
+        }
+        if (tls.pinned && (!hooked || !flags_ok)) {
+            // Without the callback our CA can't be checked: never send unchecked.
+            std::fprintf(stderr, "[PRR TLS] %s: can't set up the certificate check (error %lu). Request dropped.\n",
+                         WideToUtf8Str(tls.host).c_str(), static_cast<unsigned long>(GetLastError()));
+            WinHttpCloseHandle(h_req);
+            WinHttpCloseHandle(h_conn);
+            WinHttpCloseHandle(h_sess);
+            return res;
+        }
     }
-    DWORD redir = WINHTTP_OPTION_REDIRECT_POLICY_ALWAYS;
+    // PRR: no redirects for our host: the check above is for its own
+    // connection, and CC never redirects. Other hosts keep upstream's policy.
+    DWORD redir = tls.pinned ? WINHTTP_OPTION_REDIRECT_POLICY_NEVER : WINHTTP_OPTION_REDIRECT_POLICY_ALWAYS;
     WinHttpSetOption(h_req, WINHTTP_OPTION_REDIRECT_POLICY, &redir, sizeof(redir));
 
     bool has_ct = false;
@@ -250,8 +441,11 @@ CloudcellHttpResult ExecuteWinHttpRequest(const std::shared_ptr<CloudcellHttpReq
                                  hdr_block.empty() ? 0 : static_cast<DWORD>(-1L),
                                  const_cast<void*>(body_ptr), body_len, body_len, 0);
     if (ok) ok = WinHttpReceiveResponse(h_req, nullptr);
-    if (!ok || req->closed.load(std::memory_order_acquire)) {
-        WinHttpCloseHandle(h_req);
+    // PRR: for our host, a response counts only if our check ran and passed.
+    const bool tls_refused = tls.pinned && (!tls.checked || !tls.ok);
+    if (!ok || tls_refused) PrrLogTlsFailure(tls, ok ? 0 : GetLastError());
+    if (!ok || tls_refused || req->closed.load(std::memory_order_acquire)) {
+        if (!tls.handle_closed) WinHttpCloseHandle(h_req);  // PRR: the callback may have closed it
         WinHttpCloseHandle(h_conn);
         WinHttpCloseHandle(h_sess);
         return res;
diff --git a/pc_port/port/src/prr_tls_pins.h b/pc_port/port/src/prr_tls_pins.h
new file mode 100644
index 0000000..c336fef
--- /dev/null
+++ b/pc_port/port/src/prr_tls_pins.h
@@ -0,0 +1,33 @@
+// PRR: our own CA for our Cloudcell server (Project Resurrection, issue #1223).
+//
+// Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
+// endorsed or supported by Electronic Arts.
+//
+// The PC twin of what the APK's network config (rr3_cleartext.py v2,
+// res/raw/keep_arcore.xml) and the iOS cc-trust patch do: for kPrrTlsHost,
+// only a certificate chain that ends at one of these CAs is accepted. Every
+// other host gets normal Windows validation.
+//
+// Each entry is the SHA-256 of a CA certificate (DER), as
+// `tools/rr3_ca.py show` prints it: public data, not a key. CC sends the CA
+// with its server certificate (server-chain.pem), so the CA the server sends
+// is checked against this list and then used as the chain's only root.
+//
+// Main CA: "Project Resurrection CA" (Tom), valid 2026-11-27 to 2036-11-24,
+// the one in b62's keep_arcore.xml (docs/details/builds-details.md, b62).
+// A backup CA, when one exists, is added here as a second entry.
+#pragma once
+
+#include <cstdint>
+
+namespace prr_tls {
+
+inline constexpr wchar_t kPrrTlsHost[] = L"servers.example.org";
+
+inline constexpr uint8_t kPrrCaSha256[][32] = {
+    // 0000000000000000000000000000000000000000000000000000000000000000
+    {0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
+     0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
+};
+
+} // namespace prr_tls
```
