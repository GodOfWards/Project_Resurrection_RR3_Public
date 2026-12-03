# Subsync 68: StatManager game sessions (issue #242)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Static analysis of the develified lib (`game/develified-libRealRacing3.so.gz`),
2026-11-02, plus live requests saved by `rr3_cc_server.py` on devel's box.
**Confirmed live 2026-11-02** with CC v5.24 (see the end).

## Why

CC's build gate (`rr3_build_policy.py`, CC v5.22+) reads the build label from
subsync 68. A player who updated b47 → b48 (Settings: `[PRR b48-alpha]`) was
logged as `PRR b47-beta`. All seven saved type-68 reports started with the same
line and the same two times, two days old:

```
RealRacing3/14.0.1 [PRR b47-beta] u32 1793440052 u32 1793440122   (2026-10-31 09:47:32 / 09:48:42 UTC)
```

## What subsync 68 is

`68/3281` is the **StatManager game-session upload**, not a save or profile:

- Sender 0x1cc6d90. It runs only when the manager is enabled (`+0x89`) and
  no upload is in flight (`+0x110`, set here, cleared by the reply handler).
  It writes the count of game sessions (`m_gameSessionVector` at `+0x70`,
  0x78 bytes each) and each session (writer 0x1cc5798). It compresses the
  stream (0x1cbd66c with 1) and queues it with `mov w2, #0x44` (68),
  `mov w3, #0xcd1` (3281) at 0x1cc6f34..0x1cc6f40. The callback is a
  pointer to a member, 0x1cc80c8.
- Before sending, it stores the id (`+0x30`) of the newest session in
  `+0x118`.
- Each session record holds the version line from when the session started:
  0x12c1d24 (the bracket function that `rr3_build_tag.py` patches, via
  0x12c2008) is called once, at 0xcd11e8, in the session-start code. The
  sender does not build the line again. The two u32 after the line are the
  session's times.

So the report starts with the **oldest unacknowledged session**, carrying
the build that was running when that session started.

## The reply (0x1cc80c8)

```
size == 0                      -> nothing removed
u32 status, status == 0        -> nothing removed
u32 status != 0                -> remove every session whose id (+0x30) < +0x118
                                  (all but the newest), prune the newest
                                  session's inner list against +0x11c,
                                  save (vfunc 0x18)
always                         -> in-flight flag +0x110 cleared
```

An empty queue logs `CC Warning` / `StatManager has an empty
m_gameSessionVector! Where's your game session?` (strings 0x40c52b,
0x3da047).

## Why the label goes stale

CC has never answered 68:

- **A request holding only 68:** gets `--status` (503), so the whole sync
  fails.
- **68 together with an answered type:** gets a 0-byte payload for 68, so
  nothing is removed.

So every session since the player first reached a PRR server is still
queued and sent again. The report grows (72 → 77 KB seen within minutes),
and its first line names the build of the oldest session, not the running
build.

Consequences for the gate:
- an updated player is judged by an old build;
- a player who downgrades to a revoked build still shows the newer one.

## Fix (rr3_cc_server.py v5.24, server side only; confirmed live)

CC answers 68 with `u32 1`. The game then drops every session but the
newest. On the next upload, the first line is the newest session's: the
build that started it, normally the running build.

- Same-session edge: a session started before an update ends at the update,
  because updating the app restarts the game. So the newest session after an
  update carries the new build.
- Cost: we drop the stats. CC doesn't store them today either.
- Untested: whether the newest session is always started by the running build
  (a session that spans a background → foreground cycle stays one session).

## Live evidence (2026-11-02, devel's box)

- Member 910004: about 30 accepted syncs after `PRR b47-beta` was added to the
  allowlist, every 68 still `b47-beta`, none answered (`request 68` without
  `-> ANSWERED`).
- Report size grew 72,449 → 77,281 bytes in about 3 minutes.

## Confirmed live (2026-11-02, CC v5.24, member 910004, b48-alpha)

| Time (UTC) | Subsync 68 | Label read |
|---|---|---|
| before v5.24 | 72-83 KB, never answered | `PRR b47-beta` (sessions since 2026-10-31) |
| 15:09:45 | 26 KB, answered `u32 1` (first acknowledgement) | `PRR b47-beta` (old queue, sent once more) |
| 15:09:46 | **486 bytes**, answered | **`PRR b48-alpha`** |
| 15:09-15:18 | 0.4-3.3 KB, every one answered | `PRR b48-alpha` |

The game dropped the old sessions after the first `u32 1` and has sent
only its current session since. `PRR b47-beta` was removed from the
allowlist at 15:13:28; the player kept syncing as b48-alpha, and nobody
was denied.
