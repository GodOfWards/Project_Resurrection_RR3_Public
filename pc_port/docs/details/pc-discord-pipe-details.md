# PC port: Discord pipe opened safely (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-discord-pipe.md](../pc-discord-pipe.md). Issue #1223,
review finding V3
(../../analysis/pc-security-review-v1.3.md).
Base: `main` at `f511030`. File changed:
`pc_port/port/src/discord_rpc.cpp` (every changed line carries a
`// PRR:` comment). Not touched: `discord_rpc.h`, `CMakeLists.txt`, and
`dist_tools.cpp`, `configurator.cpp`, `main.cpp` (V4/V5, parallel
sessions).

## 1. Where the review's site is on `main`

| Review (`294e0ba`) | On `main` (`f511030`, before) | After |
|---|---|---|
| `discord_rpc.cpp:70-80`, `ConnectDiscordPipe()` | `:70-80` (unchanged by the merge, PR #1303) | `ConnectDiscordPipe()` at `:111-135`, helpers at `:70-109` |

`ConnectDiscordPipe()` is called only from `DiscordRpcClient::WorkerLoop()`,
which retries every 8 s while no pipe opens and stops at once on
`Shutdown()`. That loop is unchanged.

## 2. The change

### 2.1 SQOS flags

Before:

```cpp
HANDLE h = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, 0, nullptr);
```

After:

```cpp
HANDLE h = CreateFileW(path, GENERIC_READ | GENERIC_WRITE, 0, nullptr, OPEN_EXISTING,
                       SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION, nullptr);
```

With `SECURITY_SQOS_PRESENT`, `dwFlagsAndAttributes` carries the security
quality of service for the connection. `SECURITY_IDENTIFICATION` lets the
server call `ImpersonateNamedPipeClient` and *query* our token, but not
act with it. With flags `0` the default is `SecurityImpersonation`, which
is what V3 reported. The impersonation level doesn't affect reading or
writing the pipe, so Discord sees no difference unless it impersonates
clients, which Rich Presence has no reason to do. (The review says this
is "what Discord's own SDK expects"; not checked here, and the old
open-source `discord-rpc` library may pass `0` itself. Either way the
flag only limits the server.)

### 2.2 Same-user check (new helpers, anonymous namespace)

- `GetTokenUserSid(token, out)`: `GetTokenInformation(TokenUser)` twice
  (size, then data) into a byte buffer; checks the SID with `IsValidSid`.
- `GetProcessUserSid(process, out)`: `OpenProcessToken(TOKEN_QUERY)`, then
  the above; closes the token.
- `PipeServerIsSameUser(pipe)`:
  1. `GetNamedPipeServerProcessId(pipe, &pid)`; fails on error or PID 0.
  2. Our own SID from `GetCurrentProcess()`.
  3. `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid)`, its SID,
     `CloseHandle`.
  4. `EqualSid(ours, server's)`.

  Any failing step returns `false`. Unreadable counts as "not the same
  user" (Tom, 2026-12-02: skip rather than allow).

The PID belongs to the process that created the pipe instance our handle
is connected to, so the check can't be raced by a pipe created later. A
PID reused after the server exits would mean the pipe is already broken,
and the handshake then fails as before.

### 2.3 `ConnectDiscordPipe()`

For each `discord-ipc-0` … `-9`: open with the flags above; if it opens and
`PipeServerIsSameUser` passes, return it; otherwise `CloseHandle` and try
the next one. The first rejection in a run prints one line to `stderr`
(always, not only with verbose logging):

```
[DISCORD] Skipping discord-ipc-N: its server is not this user's process (or can't be checked).
```

A function-local `static std::atomic<bool>` keeps it to one line per run
(the worker thread retries every 8 s). If nothing passes, the function
returns `INVALID_HANDLE_VALUE`, as when Discord isn't running.

## 3. Libraries

New imports (checked in the compiled object):
`GetNamedPipeServerProcessId`, `OpenProcess`, `GetCurrentProcess`
(kernel32); `OpenProcessToken`, `GetTokenInformation`, `IsValidSid`,
`EqualSid` (advapi32). MSVC's default libraries and MinGW's default link
both include kernel32 and advapi32, so `CMakeLists.txt` is unchanged.
`GetNamedPipeServerProcessId` needs Windows Vista or later
(`_WIN32_WINNT >= 0x0600`), which the default SDK targets meet.

## 4. Check run here

No MSVC here. Syntax and type check with zig 0.17.1 (clang, MinGW-w64
headers):

```
python -m ziglang c++ -c -o discord_rpc.o -std=c++20 -target x86_64-windows-gnu \
    -Wall -Wextra pc_port/port/src/discord_rpc.cpp
```

No errors, no warnings (C++20 as in `CMakeLists.txt`). Nothing was linked
or run. The existing smoke test (`tests/test_smoke.cpp`, step 4) covers
only the JSON and framing, which this change doesn't touch; the pipe
itself can't be tested without Windows and Discord.

## 5. To test (Tom)

1. Discord running normally, game started normally: presence shows, no
   `[DISCORD] Skipping` line.
2. Discord closed: no presence, no line, game runs.
3. Optional: Discord as administrator, game not (and the reverse). Note
   whether presence shows; the line is expected if Windows refuses to let
   us read Discord's user (§2.2).
4. Optional, Wine/Proton: whether Wine answers
   `GetNamedPipeServerProcessId` for the Discord bridge.
