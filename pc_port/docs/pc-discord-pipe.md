# PC port: Discord pipe opened safely (SQOS, same-user check)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Fixes V3 of the security review of upstream v1.3.0
(../analysis/pc-security-review-v1.3.md),
issue #1223. Every detail and changed line:
[details/pc-discord-pipe-details.md](details/pc-discord-pipe-details.md).
**Untested:** compiled for Windows with zig/clang only, never built with
MSVC or run.

## What was wrong

Discord Rich Presence talks to the Discord app through a local named pipe,
`\\.\pipe\discord-ipc-0` (up to `-9`). The port opened it with no security
flags. With no flags, Windows lets the process that owns the pipe
**impersonate** the client: act as the player's Windows account.

Any local process can create `discord-ipc-0` first (while Discord is
closed). If that process belongs to *another* account on the same PC, it
would get the connection and could act as the player. On a single-user
game PC this is rare (low severity).

## What changes

- **SQOS flags.** The pipe is opened with
  `SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION`. The pipe's owner can
  still see who connected, but can never act as the player. Reading and
  writing the pipe work as before.
- **Same-user check.** Before sending anything, the port asks Windows which
  process serves the pipe and compares that process's user with its own.
  If they differ, or the port can't tell, it closes that pipe and tries the
  next `discord-ipc-N`. This also stops another account's fake "Discord"
  from receiving the handshake or sending answers back.
- **One log line, then silence.** The first rejected pipe prints
  `[DISCORD] Skipping discord-ipc-N: its server is not this user's process (or can't be checked).`
  Later retries (every 8 s) print nothing. If no pipe passes, Rich Presence
  is simply off for this run, as when Discord isn't running. The game is
  not affected.

Rich Presence stays on by default and shows the same thing as before (Tom,
2026-12-01).

## Known limit

**Discord run as administrator, game not.** The port may then be unable to
read Discord's user, so it skips Discord (the safe choice, Tom
2026-12-02). Run both normally, or both as administrator. Untested which
way Windows answers here.

## If it shows up in a test

The `[DISCORD] Skipping …` line with Discord running normally means the
check refused the real Discord. Send the console log and say how Discord
and the game were started (normal, admin, other account, Wine).

## Files

`pc_port/port/src/discord_rpc.cpp` only. Every change is marked `// PRR:`.
No new library: the calls are in kernel32 and advapi32, which every
Windows build links by default.
