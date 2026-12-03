# Offline mode (research, 2026-11-04, issue #309)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static research only: our tools, existing notes, the develified lib
(md5 `0e8cc145...`) and Darkblox's `total-offline-patch` branch
(now [`docs/offline-progress.md`](../docs/offline-progress.md), 2026-11-02). Nothing here is
tested on a phone, and no capture has been made yet.

## 1. Darkblox's offline gate patch is already in develified

Darkblox's doc patches `FUN_01516554` to `mov w0,#1; ret` so that M$ earning
survives the daily reset offline. **Those addresses are Ghidra addresses with
image base 0x100000.** In the lib file (where file offset = virtual address
for the code segment) the function is at **`0x1416554`**, and the develified
lib **already has the two patched instructions there**:

```
1416554: 52800020  mov w0, #0x1
1416558: d65f03c0  ret
141655c: 39400108  ldrb w8, [x8]        ; rest of the original body, now dead
...
```

At file `0x1516554` (the doc's address taken literally) there is unrelated
code, near our `username` patch sites (`0x1516438..0x1516470`). A tool must
never use the doc's numbers as file offsets without subtracting 0x100000.

Consequences:
- It is a community change already in every build we make; it is not one of
  our patches and has no `tools/` entry or `lib-patch-sites.csv` row.
  A tool that writes near `0x1416554` must treat those 8 bytes as taken.
- Darkblox's doc misses the PRR notice and gives Ghidra addresses only. To
  merge it, it needs the notice, file offsets, and a line saying develified
  already carries the patch.
- What the gate really tests is not established. The doc reads it as
  "online", but it only shows a kill-switch byte (`*[0x1f6e5b0]`), a global
  byte (`*[0x1f6dcf8]`, bit 0) and a per-object byte at `+0x40`. Its ~55
  callers were not checked. So it is an "offline M$/timed-counter" fix, not
  an offline switch: it stops nothing from going out to the network.

## 2. What goes on the network (b50)

| Traffic | Where | Set by | Notes |
|---|---|---|---|
| Cloudcell syncs `CC_Sync.php` | `servers.example.org:62002` (http) | `cc-local sync@v2` | live + sandbox |
| Server time `GET /time` | same host/port | `cc-local sync@v2` (#197) | Override Server Time on by default (`debug-menu settings@v4`) |
| Asset downloads | `cdn-assets-01.example.org` (CDN + fallback) | `cc-local cdn=…+fallback=…` | |
| OMP master | `servers.example.org:62000` (UDP) | `omp host` | game servers then come from the master |
| Ghost uploads `PUT /ghost/` | the CC server | server side | `early-access-revocation.md` §2 |
| PRR website login | `https://rr3-upload.example.org/prr/login` | `prr-login` | opened by the player |
| `prr-secret` header | rides on CC syncs | `prr-secret` | identity (#186) |
| EA Nimble/Synergy director | `syn-dir.sn.eamobile.com` | Java (classes*.dex) | `analysis/network.md`; EA is shut down, so it fails |
| Glu | `prd1.session.centech.glulive.com`, `prod-rest.ccs.gluops.com`, `gpis-prod.revtech.glulive.com` | Java / lib | |
| Firebase | project URL in `resources.arsc`; `onFirebaseAuthTokenFetched` JNI | Java | |
| Ads | Facebook Audience Network (`assets.dex`) and other ad SDKs | Java | not inventoried |
| EA CDN | `firemonkeys.akamaized.net` | lib string | probably unused once `cdn=` is set; unchecked |

The Java/SDK rows come from a static string search, not a capture. Only a
capture on a test phone (no server, then with server) can tell which of
them actually send anything in b50.

## 3. First answers to the issue's questions

- **Q2, one switch or several.** Existing switches are not enough: Override
  Server Time off plus an unreachable CC host still leaves OMP, the CDN, the
  website and the Java SDKs, and it makes the game *wait* on requests rather
  than skip them. Likely one flag that the lib checks before each of our
  request paths (sync, `/time`, CDN, OMP master). Pending Q5.
- **Q4, clocks.** Offline the game already falls back on its own time; with
  the community gate patch, M$ resets work offline (Darkblox tested). WTT/LTS
  windows offline are not checked.
- **Q6, identity.** Member id and secret are on the server, keyed by the
  player key; an offline flag that only skips requests does not touch them.
  Must be confirmed by going offline and back on a test phone.
- **Q7, lib or APK.** Our own traffic is all in the lib, so a lib-only flag
  can cover it. The Java SDK traffic can't be blocked from the lib alone;
  if the capture shows it matters, that is an APK change (devel re-signs).

## 4. Q5: how requests are sent, and the game's own offline state (disassembly, 2026-11-04)

Develified lib, file offset = VA in the code segment.

**Cloudcell HTTP is done in Java, not in the lib.** The lib contains curl and
OpenSSL, but the Cloudcell requests on Android go through
`com.firemonkeys.cloudcellapi.HttpRequest` (Java), which calls back into the
lib (`HttpRequest_headerCallback` 0x1ce4348, `dataCallback` 0x1ce493c,
`errorCallback` 0x1ce49fc, `completeCallback` 0x1ce4a3c).

- The native side builds the Java object at **0x1ce350c**: it looks up
  `HttpRequest.<init>` with signature
  `(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;[BIJZDZZI)V`
  (0x3c917f) plus `addHeader`, `post`, `close`, `isClosed`, `shutdown`, and
  calls `NewObject` at 0x1ce3850.
- Java side (`classes2.dex`, `game/dex/`, read 2026-11-04):
  `HttpRequest.init(url, method, userAgent?, body, int, long native, bool,
  double serverTime, bool sslCheck, bool, int timeoutSec)`. The `double`
  is **not** the timeout: it is stored as `m_serverTime`. The timeout is
  the **last int**: if > 0, `m_TimeoutMilliseconds = timeoutSec * 1000`,
  otherwise the default **60 000 ms** from `<init>`. Native passes
  `[[*0x1f6d5d0]+0x38]+8` there (stored at sp+0x20 before 0x1ce3850), a
  Cloudcell config value set at run time; its value is not known
  statically.
- `HttpThread.GetHttpConnection` uses that one value for **both**
  `setConnectTimeout` and `setReadTimeout`. `HttpThread.run` catches
  `IOException`, `MalformedURLException`, `NullPointerException`,
  `IllegalStateException` and `Throwable`, logs them and calls
  `errorCallback` **once**. There is **no retry in Java**, and
  `http.keepAlive` is set to false.
- So with the server unreachable, one request fails:
  - fast when Android knows it can't connect (no network, DNS failure,
    connection refused);
  - after up to the timeout (60 s by default) when packets are dropped
    (host up but port filtered, or a dead route);
  - any retry is done by the native Cloudcell code after `errorCallback`
    (not read yet).

**The game already has an offline state.** Java's `NetworkStatusMonitor`
reports reachability to `ReachabilityCallbackJNI` (0x1cf56c0), which logs
`CC: ReachabilityCallbackJNI - called - %d` and forwards to the setter at
**0x1cf53b4** (thunk 0x1cf5540, `this - 0x60`):

- the state is a word at object `+0x68`. Java confirms the values
  (`NetworkStatusMonitor.getNetworkConnectivity`, a `BroadcastReceiver` on
  connectivity changes): **1 = none**, 2 = Wi-Fi, 4 = carrier,
  6 = Ethernet (3/5 are the transient kinds, unused here). Nothing else in
  Java decides "offline": it is Android's `getActiveNetworkInfo()`;
- on 1 → 2..6 it logs `CC: Cloudcell is Online` (0x414add); on → 1 it logs
  `CC: Cloudcell is Offline` (0x3949b8);
- it stores the new state under a mutex and calls every registered
  listener (vtable +0x10, `(old, new)`).

This is the path the game takes on a phone with no network. **Candidate
hook for an offline switch:** make the reachability state report 1
(offline) whenever our flag is set, so the game behaves exactly as with no
network, instead of skipping requests one by one. Not yet checked: which
listeners react and whether Cloudcell then stops queuing requests or only
labels itself offline; whether Java (Nimble, Firebase, ads) has its own
network checks (it does, separately).

### Who reads the offline state (lib, 2026-11-04)

The monitor object (`new(0x98)`, constructor **0x1cf5134**, vtable
0x1f661a8, second base at +0x60 with vtable 0x1f661f8) is created by the
Cloudcell core at 0x1cbe3e0. The core keeps the +0x60 interface pointer at
`core+0x298`. Initial state is **6** (Ethernet), so Cloudcell counts as
online until Android reports otherwise. Interface slots: +0x18 = get
state (0x1cf537c, under the mutex), +0x20 = set state (thunk 0x1cf5540),
+0x10 = re-ask Java (0x1cf5260). Main object slot 5 (0x1cf5344) is the same
getter; slot 4 (0x1cf517c) re-asks Java `getNetworkConnectivity`.

Every `core->vtable+0x98 (interface) → +0x18 (get state)` call in the lib,
19 in all (pattern search; a reader that caches the pointer would be
missed):

| Where | What it does when state == 1 (none) |
|---|---|
| 0x1cd6d04 (asset manager) | skips the download pass; logs `No network connection - downloads will fail` |
| 0x1cbbcfc, 0x1cbc14c, 0x1cbcb50 (`WebBrowserManager.cpp`) | web/news browser and `/cc_errormessage.html`: no page load |
| 0x1cc6c18 (StatManager) | maps states 2..5 through a table; 1 is outside it |
| 0x1cf34cc, 0x1cf45c0 (Cloudcell, not named) | when offline, takes a short path; the second skips a call (0x1cf3b80) |
| 0xcd8190, 0xcd90bc, 0xcd93b0, 0xcd94ac, 0xcd95a8, 0xcd9740, 0xcd97e4, 0xcd5fbc, 0xcd9670 (game) | connection prompts: `GAMETEXT_PROMPT_CONNECTION_ERROR`, `GAMETEXT_ERROR_INTERWEB_CONNECTION_FAIL`, `Game Error - Connectivity`, `Wifi` label |
| 0xf135a0, 0xf13614 (game) | loading text: `GAMETEXT_TUTORIAL_LOADING_TSM_OFFLINE_1` vs `_ONLINE_` |
| 0x13c4a5c (debug overlay) | `Connection: [connection]` line |

**The CC sync path (`HttpRequestManager`, `CC_Sync.php`) is not among
them.** Statically, the sync is not skipped when the state is 1: it is
posted and fails through Java. On a phone with no network that failure is
immediate (no route/DNS), which is why the game feels fine offline today. A
forced state 1 with the network up would still **send** the syncs. So
forcing the state alone is not an offline switch: it hides the online UI and
stops asset downloads and the browser, but the sync (and `/time`, OMP)
need their own skip.

**Native retry:** `HttpRequest_errorCallback` (0x1ce49fc) just forwards to
0x1ce3f68 when Cloudcell is up. The lib holds no "retrying" string for
Cloudcell syncs; the one retry message found is OMP's
`[PingTestService] RR3_SUB_SYNC_TYPE_GET_PVP_SERVERS subsync has timed out.
Retrying.` (0x450f7f). Whether the sync manager re-queues a failed sync
was not traced.

### Asset downloads: where a "Downloads off" toggle fits (lib, 2026-11-05)

Three separate places in the asset manager (`CC_AssetManager_Class`):

| Function | Where | What it does |
|---|---|---|
| `CallbackAssetUpdatesSync` | around 0x1cd2340 (log `ERROR! Assets Update sync failed!`) | the **CC sync** answer with the asset list; a sync callback, not part of the download code |
| `StartListDownload` | 0x1cd5808..0x1cd59ec | after the list is loaded: all up to date → stop; **load-only request → stop**; otherwise start the download (0x1cd64b4) |
| `Update` | 0x1cd693c (frame 0x3d0) | per-asset download loop; at 0x1cd6d04 the network check (state == 1) jumps to 0x1cd8528, which marks the current asset failed and reports `No network connection - downloads will fail` through 0x1cd8820 |

`StartListDownload` already has EA's own **load-only** mode:

```
1cd594c  ldr  w8, [x23, #0x28c]   ; assets done
1cd5950  ldr  w9, [x23, #0x288]   ; assets total
1cd5954  cmp  w8, w9
1cd5958  b.ne 0x1cd59b0
         ...                      ; log "Asset download skipped - all files up to date!" (0x42daf1), return
1cd59b0  ldrb w8, [x20, #0x21]    ; request: load only?
1cd59b4  cbz  w8, 0x1cd59e4       ; no -> start the download
         ...                      ; log "Asset download skipped - load only!" (0x3a5fda), return
1cd59e4  mov  w1, #1
1cd59ec  bl   0x1cd64b4           ; start downloading
```

So **the clean place for "Downloads off" is 0x1cd59b0/0x1cd59b4**, not the
network check in `Update`. With the flag set, the load-only path is taken:
- the asset list is still loaded (assets already on the phone work);
- nothing is downloaded and no per-asset error is raised;
- the asset-list **sync is untouched**, because `CallbackAssetUpdatesSync`
  is a separate function and the sync request goes through
  `HttpRequestManager` like any other.

The `Update` check at 0x1cd6d04 would also stop downloads, but through
the error path: each asset is marked failed with "downloads will fail",
which may bring up the download-error / retry screens
(`GAMETEXT_DNLD_RETRY_BTN`). Not used for the toggle.

Patch sites: `rr3_patch_sites.py find` reports 0x1cd59b0..0x1cd59b8,
0x1cd6d04..0x1cd6d24 and 0x1cf537c..0x1cf539c **free** (2026-11-05). The
flag test needs a few instructions in a code cave
(`rr3_patch_sites.py caves`: e.g. 0x1bb4c88, 120 bytes free).

## 5. Still open

Partly answered in §6 (2026-11-08/09): the request path, the clock,
`PrrAttest`, OMP and the two unnamed readers.

- **Q5 rest:** the actual Cloudcell timeout value (log it, or a stopwatch
  test with the server port dropped); whether the sync manager re-queues a
  failed sync (0x1ce3f68 onward); the two unnamed Cloudcell readers
  (0x1cf34cc, 0x1cf45c0).
- **Test that settles the sync question:** airplane mode off, server
  unreachable, logcat for `CC:` lines: does a sync go out every N seconds?
- The capture on a test phone (Q1).
- What `0x1416554`'s callers gate, and whether forcing *true* hides anything
  that should stay off offline.
- Q3 (where the switch goes) and the offline behaviour of leaderboards,
  ghosts, mail, friends, OMP card: design questions.

## 6. Skip points for the offline toggles (lib + dex, 2026-11-08/09)

Develified lib (md5 `0e8cc145...`), file offset = VA in the code segment.
Static only; nothing here is tested on a phone. Design decisions are in
issue #309.

### One post site for every Cloudcell request

`cc::HttpRequestManager` (vtable `0x1f64858`, source
`CloudcellApi/HttpRequest/HttpRequestManager.cpp`):

| Function | Where | What it does |
|---|---|---|
| `QueueRequest` | `0x1ce1a84` (vtable +0x18) | asserts on an empty URL, makes the queued request (`new(0x1b0)`, ctor `0x1ce13a4`), appends it under the mutex at `0x1fc7118`, calls the post function |
| post | `0x1ce1c00` | if the manager's `+0x58` byte is set, logs `CC: HttpRequestManager - Failed to post HTTP request, shutting down` and returns **without posting or failing the request**; otherwise makes the native request (`new(0xd0)`), builds the Java object (`0x1ce350c`), keeps it at `queued+0x1a0`, logs `CC: [%lu] %s request [%s]` (id, method, URL) |
| Java builder | `0x1ce350c` | `HttpRequest.<init>` (`NewObject` `0x1ce3850`), `addHeader` per header, then **`post` at `0x1ce3ad0..0x1ce3adc`**: `CallVoidMethod(env, [native+0xc8], [0x1f7e1a0])` |

Method-id globals: `init` `0x1f7e198`, `post` `0x1f7e1a0`, `addHeader`
`0x1f7e1a8`, `close` `0x1f7e1b0`, `isClosed` `0x1f7e1b8`, `shutdown`
`0x1f7e1c0`. `post` is called from this one place only. Syncs, `/time`
(builder `0x1c762b8` calls through a manager `+0x18` slot, consistent with
`QueueRequest`; not traced to the end), asset packs and the `/assetman/`
POST (the same Java `HttpThread`, per #452) all go through it.

Failure path: Java `errorCallback(nativePtr, code)` (`0x1ce49fc`) calls
`0x1ce3f68(native, 0, code)`, which posts the result to the game thread
and ends in `0x1ce4c60`, the request's completion callback (a bound
`HttpRequestManager` member, `(bool, ActiveRequest*)`).

**Candidate skip:** with the flag set, a short cave before `0x1ce350c`
rewrites the queued request's URL (libc++ string at `queued+0x10`, long
mode for every Cloudcell URL) to `http://127.0.0.1:1/`. Android refuses
the connection at once, nothing leaves the phone, and Java calls
`errorCallback` once: the same path as a phone with no network. For the
**Server** toggle the cave rewrites only URLs that start with our CC base
(the host `cc-local` writes), so CDN downloads still go out; for
**Offline** it rewrites every URL. Not used:
- the manager's "shutting down" byte: the request would stay queued and
  never complete;
- calling `0x1ce3f68` straight from the lib: it runs under the queue mutex
  (`0x1fc7118`, plain `pthread_mutex_lock`), and the completion may take the
  same lock. Not checked; a deadlock risk.

Patch sites `0x1ce1c5c`, `0x1ce3ad0..0x1ce3ae0`: free
(`rr3_patch_sites.py find`, 2026-11-09). Whether the sync manager queues
a failed sync again is still open (Tom's logcat test in #259).

### `PrrAttest` does not go through that site

`attest-dex` starts `PrrAttest` from Java `GetInfo.GetDeviceMacAddress()`
and sends to `http://servers.example.org:62002` on its own connection
(`docs/key-attestation.md`). In the lib, the only reference to the
`GetDeviceMacAddress` name is `0x1cbff58`, in the cached MAC getter
**`0x1cbfed0`** (platform vtable `0x1f63db0` +0x30). It calls Java only
when its cached string (global behind `0x1f7e028`) is empty, so once per
start. A device-info routine near `0x1cc3f44` reads it next to the keys
`Device Id` and `Mac Address`. It is not tied to the sync post, so
skipping syncs does **not** keep `PrrAttest` from starting. Two ways:
- lib: with Server off, `0x1cbfed0` returns an empty string without
  calling Java. Nothing compares the stored `Mac Address` between
  starts (checked 2026-11-09, see "MAC compare check" below);
- dex: `PrrAttest.start()` returns when our offline flag is set (an
  `attest-dex` change; devel re-signs).

**MAC compare check (2026-11-09):** the cached MAC global (GOT
`0x1f7e028`) is read only by the getter (`0x1cbfee4`, `0x1cbffc0`,
`0x1cc0034`) and the static initialiser (`0x1cc18a0`). The only reference
to the key `Mac Address` (`0x1cc3f44`) is a telemetry record builder
(`App Session Time`, `Package Install`, `Connection Type`, `Device Id`,
`Advertising Id`, `CCMemberId`, ...) that adds the value to a map and
compares nothing. So nothing checks the MAC between starts, and the lib
route is safe: with Offline mode on, the getter returns an empty string
without calling Java, and `PrrAttest` never starts. **Chosen by Tom
(2026-11-09).** Caveat: callers through the platform vtable (+0x30) were
not all enumerated; any of them gets the same empty string while offline.

### The game's clock and Pin date

The game's time function **`0x14163f4`**: when the Override Server Time
byte (GOT `0x1f6dcf8`) is set, it returns `time(NULL)` plus the 32-bit
**Server Time Offset** (GOT `0x1f6e5b8`) and returns at once. Cloudcell's
server time, the `/time` average and the roll-back / 7-day caps
(`+0x10`, `+0x44`, `0x93a80` s) are used only when Override is off.
Override is on by default (`settings@v4`), so:
- offline the game already runs on the phone's clock, whether `/time`
  answers or not;
- **Pin date** needs no hook in the time function: at start, while Pin
  date is on and Server is off, the settings loader sets Server Time
  Offset = saved time - `time(NULL)` (and Override on). Time then runs
  normally during the session; the next start goes back to the saved time.
  `0x14163f4..0x1416438`: free. The 8 bytes at `0x1416554` (the community
  gate, `docs/offline-progress.md`) follow this function and stay as they are.

### OMP master

The master connect (`rr3_omp.py`: `0xbb0f88` by IPv4, `0xbb1020` by name,
`0xbb4504` start-up `getaddrinfo`) is UDP, outside Cloudcell. The three
port words are **taken** by `rr3_omp.py` (`host2-port`), and the host tables
(`0x1e52b30`/`0x1e52b60`) are in `.data.rel.ro`, read-only at run time. An
OMP skip needs its own site in those connect functions (not chosen yet).
The start-up `getaddrinfo` is a DNS lookup, not traffic to our server.

### The two unnamed reachability readers

`0x1cf34cc` and `0x1cf45c0` are in Cloudcell `BinaryBlob` code
(`CloudcellApi/BinaryBlob.h` assertions nearby, no vtable). The first, when
offline, calls `0x1cf2fd0` and returns 0; the second, when online, calls
`0x1cf3b80` and stores its result at `+0x78`. Neither sends anything; they
don't change the design.

### Caves

`rr3_patch_sites.py caves` (2026-11-09): 588 bytes free in all, the largest
316 at `0x1583704`, then 80 (`0x1c117b0`), 60, 56, 24, 20, 20 and 12. The
settings cave (`0xe2f2b4`) has 12 bytes left, so `settings` v5 (four new
values, the pin time, the menu entries) will likely need a new cave.

