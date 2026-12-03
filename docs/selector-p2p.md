# Race Selector P2P: same track and laps, same room, never an OMP room

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues #469, #689. Tool: `tools/rr3_selector_p2p.py`. Details:
[details/selector-p2p-details.md](details/selector-p2p-details.md).
Research: [analysis/online-multiplayer.md](../analysis/online-multiplayer.md)
"Race Selector P2P mode and the room key".

**Status:**
- **v3** written 2026-11-12 (#689, planned for b56), emulator check
  (`tools/tests/rr3_selector_p2p_test.py`). Not tested in game (test item
  in #259).
- **v2** written 2026-11-08 (v1 the same day), in b53–b55. Not confirmed
  in game. It is the lib part of design B in #469.
- **Server parts:** `rr3_mp_server.py` v0.26 / v0.32 and
  `rr3_cc_server.py` v5.60 / v5.98 (checks: `tests/rr3_mp_server_test.py`,
  `tests/rr3_cc_selector_p2p_test.py`).

## What it does

The Debug Race Selector's **P2P** mode (`GAMETEXT_P2P`) uses our online
multiplayer server (MP) to put phones in a room. The room is picked by a
number the phone sends when it joins (the "event"). For the selector the
game never sets that number, so it is whatever was left in memory:

- two phones meet only when their leftovers happen to be equal (often
  `-1000` after a fresh start), whatever track each picked;
- each phone then races **its own** picked track, with the other player on
  screen, because the track is taken from the phone's own pick when the
  race starts;
- the lap slider is greyed out, and the race runs CC's laps (3).

With v2:

- the **lap slider works** in P2P mode;
- the join number is built from the picked track and laps
  (`-1000 - 4096 × track id - 16 × laps`), so phones with the **same
  track and laps** always meet, and phones with a different track or lap
  count never share a room.

Online races (OMP events) are not touched.

**Detached from OMP (#689).** v2 builds its own event only while the
game's OMP race slot is below 0. After an OMP race in the same game
session, the selector can send an OMP-looking event (`slot × 1000 +
laps`, for example 5001) and land in an OMP room. A player did, with
their own car in a League 1 room.
- Since MP v0.32 and CC v5.98, every non-OMP event gets an isolated room,
  and selector races are stored nowhere and shown nowhere on the site
  ([multiplayer.md](multiplayer.md) "Selector rooms detached from OMP").
- **v3** closes the rest. The selector's matchmaking call carries a mark,
  so its join always gets the selector number, whatever OMP slot is left.
  The mark is removed as soon as the call returns, so OMP races never
  carry it. v2 and v3 phones send the same number for the same track and
  laps, so they still meet.

The race laps still come from CC's race start (its StartMatch answer):
until MP v0.26 and CC v5.60 are deployed, a v2 room races CC's laps (3),
not the slider's. With them, MP reads the track and laps from the join
number and writes the locked room to its `--selector-rooms` file
([multiplayer.md](multiplayer.md) "Race Selector P2P rooms"), and CC
answers the room's StartMatch with them (and stores the race unranked).

v1 (`--version 1`) keys the room on the track only (`-1000 - 1024 ×
track`) and leaves the slider greyed out.

**Room size (MP v0.42, #1112).** A selector room locks at most at its
track's grid seats, so no car starts off the grid: 14 on
sebring-johnson, 20 on sebring-school, `--max-players` everywhere else
(every other track has 22 or more; [track-grid.md](track-grid.md)).

## Use

```sh
python3 tools/rr3_selector_p2p.py check LIB
python3 tools/rr3_selector_p2p.py patch IN OUT        # v3; --version 1|2; --restore puts develified back
```

**Caves.** v3 uses four code caves, none of which needs anything switched
off first:
- `0x1bb4c88`: 88 of 120 bytes;
- `0x1c117b0`: 56 of 80 bytes;
- `0x1584628`: 76 bytes, the end of the dead physics compare function;
- `0xfecbb4`: 68 of a 76-byte hole in the dead benchmark function.

v2 used the first two.

**Compatibility.** It works with every other patch tool (no shared
addresses, `tables/lib-patch-sites.csv`). `rr3_build.py patches` lists it
as `selector-p2p@v3` (v2: `selector-p2p@v2`, v1: `selector-p2p`). v1
phones don't meet v2 or v3 phones (different numbers).

## Still to check in game

- The lap slider can be moved in P2P mode and keeps its value.
- Two patched phones, same track and laps: they meet and race that track.
- Different track, or different laps: they don't meet (each waits alone).
- `mp.log` shows the joins as `event -1000 - 4096 × track - 16 × laps`
  (for example track 26, 5 laps: `-107576`).
- Online races (Race Now) still match as before (events 5001 / 6001).
- v3: race OMP, then start a P2P selector race in the same game session.
  `mp.log` shows the selector event (`-1000 - …`), not 5000/5001, and the
  phone never joins an OMP room.
- v3: an OMP race right after a selector race (and a selector start
  without a car, or while offline) still joins its OMP room.
