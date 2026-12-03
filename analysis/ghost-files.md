# Ghost files: format, the game's checks, a server validator (research, 2026-11-05)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: #356 (for #143 items 4 and 11). Static analysis of the develified lib
(md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing tested in game, nothing
patched. "Inferred" marks what the code suggests but was not followed to the
end. Builds on [leaderboard-ghosts.md](leaderboard-ghosts.md) §2-4 and
server-safety.md §2.4, §8.2.

**Status:** the reader and its checks are mapped (sections 2-3); the format
is checked on 8 server files and 2 local files (section 1).

## 1. Format

From Tom's files (2026-11-05, kept out of the repo): 8 server files from
devel's box (`data/ghosts/<member>_<event>.bin`, with `index.json`) and two
of his own local ghosts (`replays/event_65359_member_0.replay`,
`event_65363_member_0.replay`). The other phone files belong to the game's
user and Shizuku cannot read them; their sizes are enough (below).

### 1.1 Server file (what the phone PUTs and 10476 serves)

BinaryBlob, unwrapped by 0x1cbd8f0 (`BinaryBlob.cpp`, `UnboxData`):

| Offset | Size | Field |
|---|---|---|
| +0 | u32 | checksum of bytes +8..end (0x1cb9734, below); a mismatch drops the file |
| +4 | u32 | mode: 0 plain, 1 zlib, 2 a byte transform (0x1cbd998, not followed), else "Unknown encryption type" |
| +8 | u32 | mode 1: unpacked size; the game allocates this many bytes (0x1cbda94) |
| +12 | .. | mode 1: zlib stream (`78 da`) |

All 8 files: mode 1, checksum correct, zlib unpacks to exactly the stated
size, and the unpacked size equals the phone's cached file of the same
ghost byte for byte in length (`1001_3639` 5554, member A's `A_3639` 5694,
`1001_3702` 3674, and member 910004's `_60750` 11858 and `_60778` 26202). Only the first
4 bytes differ in meaning: the phone writes u32 11 there (0xcf9850).

Checksum 0x1cb9734 (signed bytes, 32-bit wrap), checked on all 8 files:

```python
def checksum(b):                     # b = file[8:]
    s8 = lambda x: x - 256 if x > 127 else x
    acc = 0
    for i in range(0, len(b), 4):
        v = s8(b[i])
        if i + 1 < len(b): v *= s8(b[i + 1])
        if i + 2 < len(b): v *= s8(b[i + 2])
        if i + 3 < len(b) and s8(b[i + 3]): v = int(v / s8(b[i + 3]))  # toward 0
        acc += v                     # wrap each step to signed 32 bits
    return acc & 0xffffffff
```

Unpacked content: the 0x90-byte record, its `n` data bytes, then **4
trailing bytes** the encoder 0xcf9714 never writes (unpacked = `0x94 + n`
in all 8 files).

### 1.2 Record and data

Local file = u32 11 + record + data (no trailing bytes). Record fields
(both layouts):

| Offset | Size | Field | 65359 | 65363 |
|---|---|---|---|---|
| file +0 | u32 | record version (local layout only) | 11 | 11 |
| rec +0x00 | 8 | zero | | |
| rec +0x08 | 0x40 | text (tier name) | `GT_3_2022_SEASON_TIER_NAME_15` | `..._17` |
| rec +0x48 | u32 | event id | 65359 | 65363 |
| rec +0x4c | u32 | ? | 0x12 | 0x12 |
| rec +0x50 | u32 | ? | 1 | 1 |
| rec +0x54 | u32 | event/track value (checked) | 0x18 | 0x1a |
| rec +0x58 | u32 | car id | 483 | 483 |
| rec +0x5c | u32 | ? | 0 | 0 |
| rec +0x60 | u32 | lap ms | 107878 | 116375 |
| rec +0x64 | 0x20 | text (date) | `Nov 26 2025` | `Nov 26 2025` |
| rec +0x84, +0x88 | u32 ×2 | ? | 0, 0 | 0, 0 |
| rec +0x8c | u32 | data size n | 13730 | 14966 |
| rec +0x90 | n | data | | |

Data (data version 20):

| Part | Layout | 65359 | 65363 |
|---|---|---|---|
| header | u32 version, u32 N samples, u16 flags | 20, 530, 0 | 20, 571, 0 |
| samples | N × 20 bytes: f32 x, f32 y, u16, u16, u16, u32 time ms, u16 | | |
| node block | u32 K, u32 16, K × u32 node time ms (last 0) | K 778 | K 882 |

So `n = 10 + 20·N + 8 + 4·K` with flags 0 (flag bits 1 and 0 add 2 and 10
bytes per sample, formula at 0x159d380). Observed:

- sample times start at 0, step **208 ms** exactly, never go down; the
  last is a little over the lap (110032 vs 107878; 118560 vs 116375),
  well under 1.5 × lap;
- N ≈ lap / 208 + about 10. 3000 samples (the arrays' capacity) is a lap
  of about 10.4 minutes;
- x, y within ±1000 (track coordinates); the three u16s use 0..65535;
  last u16 0..2;
- node times rise along the lap, last entry 0.

The 8 server files agree: data version 20, flags 0, sample step 208 ms,
`n = 10 + 20·N + 8 + 4·K` exactly, last sample / lap 1.012..1.081, and
event, car and lap in the record equal `index.json` (the 10694 link).
K is the same for every file of an event (3639: 242, 3702: 142, 60750:
728, 60778: 1704, 65359: 778): a property of the track. Largest seen:
N 961, K 1704, unpacked 26202 bytes, file 15732 bytes (a 197 s lap).

Where K comes from: the parser object is set up (0x159da94) with the
track's node count. For a download, the Time Trial start 0x104242c reads it
as `[0xb0d11c()]+0x18` and passes it down to `ReplayCache` (`+0x30`); the
local paths (0x1024e64, 0x1024edc) read `[[..+0x288]+0x198]`. So K is a
track property the server cannot compute without track data; it can only
compare K with other ghosts of the same event. Todo: flags other than 0.

## 2. The game's reader

Downloaded ghost (10476 inline or GET), `ReplayCache` 0x137e438:

1. Unwrap the BinaryBlob (0x1cbd8f0): checksum, mode, zlib (1.1). After
   that the only check is that the unwrapped size is not 0.
2. Decode the record, 0xcf95cc (called with record version 0x14). It is not
   given the buffer length: it copies 0x90 bytes, then allocates
   `[+0x8c]` bytes and copies that many from `+0x90`. **A file shorter than
   0x90 bytes, or with `+0x8c` larger than the data really present, makes it
   read past the end of the buffer** (crash likely).
3. Checks, in order, each one failing to a ghost state and a message
   (state 9/8/7/6 → the pop-ups at 0xf06b2c):
   - the event exists (0xc73828) and equals the record's `+0x48`
     ("doesn't match this event", 0x137e6cc);
   - `+0x54` equals the event's value from 0x991c8c (log says "Replay Track
     ... is not valid", 0x137e830);
   - car `+0x58` is in the event's car list (`event+0x130 → +0xc0`);
   - if a leaderboard time is set, it equals lap `+0x60` (0x137e948).
4. Then the samples are parsed: 0x159da94 sets up a 0x17728-byte object,
   0x159da1c → 0x159c158 parses, 0x159dc14 frees. Only after that is the
   file cached (0x137d870).

Sample parser 0x159c158 (`CarReplay.cpp`):

- Dispatch on the data version: 13 → 0x159c298, 14 → 0x159c620,
  15 → 0x159ca78, 16 → 0x159cec0, 17-20 → 0x159d2e0, else rejected
  ("Unknown replay info version").
- Reads go through 0x1375b70, which is bounds-checked ("Trying to read
  after end of buffer").
- The sample count N is checked against the data size ("Replay file is
  smaller than the minimum expected size"; 0x159c34c, 0x159d3f0; the
  17-20 size formula is at 0x159d380..0x159d3ec and depends on the
  version, a flags u16 and a header value).
- **N is not checked against the capacity of the arrays it fills.** The
  object holds fixed arrays of 3000 entries (0x159da94: blocks of 0x2ee0
  and 0x1770 bytes). A file with N > 3000 and enough data writes past them:
  heap memory corruption on the phone that loads the ghost, not only a
  crash. With `GHOST_MAX` = 1 MB the server accepts files large enough.
- After the loop: sample times must not go down ("Replay file time values
  are invalid"), and 0x159da1c requires the last sample time to be below
  1.5 × the lap ms.

One road for every download: 0x137c0e4 has a single caller, 0x1024a80,
which has a single caller, the Time Trial start (0x104251c). Watch Replay,
Ghost Challenge and the Ghost Challenge opened from mail all go through it,
so validating what CC serves covers all three. Local ghosts (own and Race
Selector, `replays/…`) are read by 0xcf9784 (callers 0x102533c,
0x10277b4, 0x102782c, 0x1027e2c, 0x1027e4c) into the same parser; they come
from the phone itself or from the cache, which only holds files that passed
the checks above.

## 3. Risks

| # | Where | What | Effect |
|---|---|---|---|
| R1 | 0xcf95cc | record shorter than 0x90, or `+0x8c` > data present | read past buffer, crash |
| R2 | 0x159c298 / 0x159d2e0 (and 13-16 readers) | sample count N > 3000 | heap memory corruption |
| R3 | 0x1cbda94 | mode 1 allocates the u32 unpacked size from the file | very large allocation, likely crash |

R2 is the serious one: it is reached only after the event, car, track and
time checks pass, but all of those are values the uploader chooses. It is
the reason 10476 and the mail Ghost Challenge (#143 items 4, 11) must not
serve unchecked files.

## 4. Validator spec (draft)

CC runs it on every PUT before storing, and on every stored file at
startup. Reject = PUT answers 400 (no file kept); a stored file that fails
is moved aside (`rejected/`) and its index entry dropped, with a log line.

1. BinaryBlob: checksum correct (1.1), mode 1, stated unpacked size
   ≤ 128 KB and equal to what zlib really unpacks (unpack with that limit).
   File size ≤ 64 KB (largest seen 15.7 KB): lower `GHOST_MAX` to match.
2. Unpacked length is exactly `0x94 + [+0x8c]` (record, data, 4 trailing
   bytes).
3. Data version 20 (the only one seen; widen only if real files show
   others), flags 0 unless real files show others.
4. Sample count N is 1..3000 and N ≤ lap / 208 + 50; K is 1..10000;
   `n = 10 + 20·N + 8 + 4·K` exactly for flags 0; the u32 after K is 16.
   Optional: K equals the K of other stored ghosts of the same event.
5. Sample times start at 0, step 208 ms (allow small jitter if real files
   show it), never go down; last time < 1.5 × lap ms. Node times never go
   down except the final 0.
6. At 10694: record event, car and lap equal the link's event, car and lap
   ms; the lap equals the player's stored result for the event. Otherwise
   drop the upload.
7. Optional, if cheap: positions and speeds within plausible bounds.
   Done in CC v7.03 for positions (PC threat model §3.1): a sample x or y
   that is NaN, infinite or beyond ±100,000 (`GHOST_COORD_MAX`) is
   refused. Real ghosts stay within ±1000 (§1), so the bound has a wide
   margin; samples are unpacked once for times and positions, so the
   start check costs about the same. Speeds are logged and held by the
   cheat checks (#606, #771), not refused here.

Until the validator exists: 10476 and the mail Ghost Challenge serve
unchecked files (server-safety.md §2.4, §8.2).

## 5. Next

- Coding issue: the validator in `rr3_cc_server.py` (version bump, tests
  with real and crafted files in `tools/tests/`).
