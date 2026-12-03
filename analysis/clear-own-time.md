# Clearing your own time from the phone (research, #639)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tom, 2026-11-10/11 (#639):
- a player clears their best on one event from the **debug menu**;
- a hard-to-reach "clear all" sits there too;
- the phone drops its own best and tells our server, which removes the time and ghost from the leaderboards;
- undo within 24 h.

This note is what the develified lib offers for that.

Develified lib, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; addresses as `llvm-objdump` shows them (Ghidra: + 0x100000). Static analysis only: **nothing here is tested in game.**

## 1. Which event: the "tapped event" (answered)

EA's `Career › Win tapped event` (static entry 43, handler 0xa69ef4) does not act at once. It **toggles a global flag**: the byte at `[GOT 0x1f6e5c8]` (`eor w9, w9, #1`). The event tap handler then reads it.

**Event tap handler 0xdca43c** (`x0` = the screen, `x1` = the tapped **event**):

| Address | What |
|---|---|
| 0xdca468..0xdca470 | `w23` = the Win-tapped flag |
| 0xdca474 / 0xdca478 | no event, or flag set → 0xdca57c |
| 0xdca4bc..0xdca4c8 | `x0 = [screen+0x288]` (the **character**), `bl 0x152dc60` (`add x0, x0, #0x9f0`: the **career progress**), `x1` = the event, `bl 0x9bb760`: the event's **progress record** |
| 0xdca57c.. | flag set: a popup **"Are you sure?" / "Are you sure you really want to complete this event?"** (strings 0x43067c, 0x494f69) via 0x150e920, with a `std::function` capturing (screen, event); vtable 0x1e6db90, `operator()` = **0xdcded0** (builds a race result and completes the event) |

So a PRR debug entry can work the same way:
1. The entry toggles **our own** flag.
2. Our code at the tap handler checks it next to EA's.
3. If it's set, our code opens the same kind of popup ("Clear your best time on this event?").
4. Yes runs our callback with (screen, event).

**Not answered:** whether the WTT / TTC cards (Time Trials tab) go through this handler. The career event lists do. To check in game, or in the WTT screen code.

## 2. The phone's own best (answered)

**The record.** Serializer 0x9ba608 names the fields of an event's progress record:

| Offset | Field | Fresh value (0x9be9c4) |
|---|---|---|
| +0x00 | `m_bestResult` | -1 |
| +0x04 | `m_codriverResult` | -1 |
| +0x08 | **`m_bestRaceTime`** (ms) | **-1** |
| +0x0c | `m_bestScore` | -1 |
| +0x10 | `m_completionTime` | -1 |
| +0x14 | `m_qualifiedPosition` | -1 |
| +0x30 | `m_jobComplete` | 0 |
| +0x31 | `m_bCompleted` | 0 |

**Lookup.** `0x9bb760(career progress, event)`: a `std::map<int, record>` search (root at progress+0x10, key = **`[event+0]`, the event id**, value at node+0x28). It returns the record or 0. The career progress is `character + 0x9f0` (0x152dc60).

**"Is this time better?"** 0x9ba5c0 (called from the result upload code, 0xf4ce48):
- not completed (`+0x31` 0) → better;
- mode 0 → better when `+0x08` is -1 or larger than the new time.

So **writing -1 to `m_bestRaceTime` is enough** for any next lap to count as a new best on the phone. The event stays completed, so no career reward or star is given again. That's safer than `rr3_events.py`'s full reset, which also clears completion (0 values; the game's own fresh value is -1).

**Saving.** The debug entry `Character › Save game` (28, 0xa67880) is `0x13a14b8([[GOT 0x1f6d818]])`. Our callback can call it after the change.

**Clear all.** Walk the same map: in-order successor through the left / right / parent words of the nodes, from the map's begin node. Set `+0x08` = -1 in every record.

**The local ghost.** The phone's own ghost and delta for an event is `replays/event_<event>_member_<member>.replay` (`analysis/leaderboard-ghosts.md`, the 2026-10-21 correction). Our callback can delete it: the doc-dir getter 0x12a57f0 + `snprintf` + `unlink` / `remove`, the same pattern `rr3_prr_secret.py` uses for its file.

## 3. Telling the server (proposed)

The Cloudcell request header writer 0x1d04438 is already hooked twice:
- `rr3_prr_secret.py` at 0x1d04b24 adds `rrsecret:`;
- `rr3_username.py` at 0x1d04b80 adds `rrname:`.

CC reads every such string wherever it is in the header (`rr3_cc_blob.header`).

Proposal:
1. The Yes callback writes `files/doc/prr_clear.dat`: one line per order, `<event or all> <nonce> <unix time>`.
2. A third header hook adds `rrclear:<event or all>:<nonce>` to every request while the file is less than 24 h old, then deletes it.
3. CC clears **once per (member, nonce)**, so repeats do nothing.

No new subsync and no reply handling needed. Delivery: the next sync after the tap. If the phone is offline, it goes out on the next sync within 24 h.

Alternatives (not recommended):
- open the in-game browser on a PRR URL carrying the member id and HMAC login code (`rr3_prr_login.py`'s way): visible, and needs the browser;
- a new subsync type: much more lib work.

## 4. Room for the code

- `rr3_patch_sites.py caves`: cave 0xfec9c4..0xfede6c (an unreferenced benchmark table filler) has **4824 bytes free**. Enough for the flag check, popup, callback, map walk, file write and header hook.
- The PRR debug category reuses static entries (`settings@v5` reuses 196 and 186 for Offline and Pin date). Two more entries, "Clear my time (tap an event)" and "Clear ALL my times", need two more hidden static entries, or one entry that opens a submenu.

## 4b. What v1 does (2026-11-13)

`tools/rr3_clear_time.py` v1 (docs/details/clear-time-details.md §8):
- **The popup:** no new `std::function`. It reuses EA's popup and patches
  the start of its Yes callback 0xdcded0 (`b clear_cb`).
- **The entries:** entry 43 ("Win tapped event") arms the flag; entry 142
  (its byte unused by the game) adds "all".
- **The series list:** its reader of the same flag (0xed8884, "complete
  this series") reads 0.
- **The local ghost file** is not deleted: the next best lap replaces it.

## 5. Open points

- WTT / TTC: their card's tap handler (see §1). WTT ghosts are never uploaded anyway (#392).
- The `std::function` popup building (0xdca57c..0xdca5f0) must be reproduced in the cave, or the popup call reused with our own callback vtable. Our vtable would need relocations: plan to build the callback object by hand in the cave, with a static vtable in a data cave, or skip the popup and use a second tap as the confirmation.
- Member id for the ghost file name: the character's member id (`analysis/leaderboard-ghosts.md`, the 2026-10-21 correction).
- Build: a lib change, so players get it only with a new build (Tom decides; no build here).
