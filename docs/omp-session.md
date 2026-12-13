# OMP session rooms: Practice and Qualy runs (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A **session** is Practice → Qualy → Race, like the sessions in sim racing
games (design: issue #1524). Practice and Qualy are **runs**: short OMP
races that a registered driver can join any time during the phase, even
alone, as often as they like. The best clean lap from Qualy sets the
grid for the Race.

The game can't do runs as it is: it refuses to start an OMP race with one
phone, ends a race when everyone else has left, and counts a cut lap as a
best lap. This library patch changes that **only in session runs**, which
the server marks. Every other race, the session's Race included, is
unchanged.

**Who needs it** (#1524 decision 17, 2026-12-10): only Practice and Qualy
runs. The Race has no bit 2 and plays as any OMP race, so any allowed
build registers for a session and races its Race, iPhones included. A
phone without the patch is refused in Practice and Qualy runs (MP v0.63);
with no qualy time it starts the Race at the back, by rating.

**Status:** `rr3_omp_session.py` v1 (`omp-session@v1`), written
2026-12-09, **untested in game**. No build has it yet. The server side
(MP, CC, the site; #1524 S10 step 2) is [sessions.md](sessions.md), not
deployed. Research:
[../analysis/race-sessions.md](../analysis/race-sessions.md) §7, §8 and
§9. Detailed version:
[details/omp-session-details.md](details/omp-session-details.md) (every
detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Made on the `libRealRacing3.so` of the latest
> `develified.apk` in the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).
> The tool checks the bytes it changes and refuses a library where they
> don't match (it doesn't check the md5).

## What changes for the player, in a session run

The server marks a run with **bit 2** of the race-start answer's field 6
(StartMatch). Bit 0 of the same field is contact, bit 1 slipstream.

- **You can drive alone.** A run starts even when you are the only driver
  in it.
- **The run doesn't end when the others leave or finish.** You drive until
  you finish your laps, leave, or **sit still for 15 s** (that
  disqualification stays, decision 12). There is no 30 s countdown after
  someone else finishes.
- **Cut laps don't count.** A lap with a corner cut or an off-track
  penalty, and the lap after it, never become your best lap. They still
  count as laps and show as your last lap. A wall hit alone doesn't void a
  lap (decision 15). Practice and Qualy work the same way (decision 16).
  You still get the game's usual 5 s slowdown for a cut. Cuts the game
  doesn't detect are not voided.
- **No R$ and no fame** for Practice and Qualy runs (decision 21). The
  Race pays as any OMP race.
- **Contact is off** in runs (other cars are ghosts), because the server
  sends bit 2 without bit 0 (decision 20). That needs `omp-contact@v3`,
  which reads bit 0 only.

## How to apply

The library needs `omp-contact@v3` first:

```
python3 tools/rr3_omp_contact.py patch libRealRacing3.so step1.so
python3 tools/rr3_omp_session.py patch step1.so libRealRacing3.patched.so
python3 tools/rr3_omp_session.py check libRealRacing3.patched.so
python3 tools/rr3_omp_session.py patch libRealRacing3.patched.so back.so --restore
```

`patch` refuses a library without `omp-contact@v3`: with v2, the session
bit would also turn contact on. The input may be gzipped. Emulator check:
`python3 tools/tests/rr3_omp_session_test.py` (needs unicorn).

## Untested

Everything above is from reading the library and running its code in an
emulator. Not tested in a game yet:

- a run starting with one phone, and nothing else stopping a one-car OMP
  race after the start;
- the cut detection catching the cuts that matter;
- the results screen showing 0 R$ and 0 fame;
- runs following each other in one phase without a phone getting stuck.
