# Offline mode and Pin date: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Guide: [../offline-mode.md](../offline-mode.md). Issue #309. Research:
[analysis/offline-mode.md](../../analysis/offline-mode.md) section 6.
Develified lib md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; file offset = address
in the code segment.

## The two menu entries (`rr3_debug_menu.py` settings v5)

A new entry would need its own value in the menu refresh's per-index
switch (`0xe32728`), so v5 reuses two static YES/NO-style entries the game
only uses for debugging. Their `.bss` byte becomes our flag; their own
handler flips it and the refresh already shows its value.

| | Offline | Pin date |
|---|---|---|
| Static entry | 196 | 186 |
| Develified label | `System|GameText Errors: ` | `Crew|Disp Random Timer: ` |
| New label (same 24 characters) | `PRR|Offline (restart):  ` | `PRR|Pin date (restart): ` |
| Label in .rodata | `0x3cba94` (read only by `0xe1bb24`) | `0x40f2e9` (read only by `0xe1b8f4`) |
| Byte (.bss, 0 at start) | `0x1fa0b28`, GOT `0x1f6e5e0` | `0x1f9c1d0`, GOT `0x1f6e6b8` |
| Refresh shows | `ON` / `OFF` (`0xe32e14`) | `Y` / `N` (`0xe33090`) |
| Handler | `0xa6a91c`, ends `b 0xe32728` (refresh) | `0xa71158`, ends `ret` |
| Handler hook | `0xa6a930` `b 0xe32728` → `b 0xe2f6cc` (toggle_saved) | `0xa7116c` `ret` → `b 0xfecac4` (pin_saved) |
| Game reader | `0x106ca1c` `ldrb w8, [x8]` → `mov w8, #0` | `0x14ff74c` `ldrb w8, [x8]` → `mov w8, #0` |

The label initializer copies each label with its old length, so a new
label must have exactly that length: a shorter one would keep a 0 inside
the string and hide the value the refresh appends (hence the two spaces
in the Offline label). No other code reads either byte (GOT and direct
`adrp` scans, 2026-11-09). The `trim` filter (v5, v6) keeps labels starting
with `PRR|`, so the limited menu shows both.

### File (`files/doc/debug_menu_settings.dat`, 28 bytes, version 4)

| Offset | Size | Value |
|---|---|---|
| `+0x0` | 4 | magic `RRDM` |
| `+0x4` | 4 | version, `4` |
| `+0x8` | 4 | AI Skill override |
| `+0xc` | 4 | Debug Race Selector |
| `+0x10` | 4 | Override Server Time |
| `+0x14` | 4 | flags: bit 0 Offline, bit 1 Pin date, bit 2 game log OFF (settings v7, [game-log.md](../game-log.md)) |
| `+0x18` | 4 | pinned time, unix seconds |

- **Load** (`0x12f1c0c` `ret` → `b 0xe2f320`): fills the record with the
  current values, Override Server Time YES, flags 0, pinned time 0, then
  reads the file over it. A v1-v4 file (12, 16 or 20 bytes) gives both
  bytes 0. With both bits set: Override Server Time = 1 and Server Time
  Offset (int32, GOT `0x1f6e5b8`, `0x1fb5524`) = pinned time −
  `time(NULL)`.
- **Save** (AI Skill setter, the three toggles): reads the file's record
  first, so the pinned time stays, then writes the current values.
- **Pin date on** (pin_saved): pinned time = `time(NULL)` + Server Time
  Offset if Override Server Time is on, else `time(NULL)`, i.e. what the
  game's clock shows; then save and the menu refresh. Off: the bit is
  cleared, the time stays in the file.

Why the offset works: the game's time function `0x14163f4` returns
`time(NULL)` + Server Time Offset when the Override Server Time byte (GOT
`0x1f6dcf8`) is set, and returns at once, without Cloudcell's time or its
roll-back and 7-day caps.

Code (`tools/asm/rr3_debug_menu_settings.s`): `0xe2f2b4..0xe2f478` (113
words, also trim v1's old slice, so v5 refuses trim v1), `0xe2f6cc..0xe2f700`
(13 words), pin_saved `0xfecac4..0xfecb10` (19 words) and open_file
`0x1bac904..0x1bac940` (15 words).

## The network hooks (`rr3_offline.py` v1)

Every hook reads the Offline byte through GOT `0x1f6e5e0` and does what
the game did when it is 0. Code: `tools/asm/rr3_offline.s`,
`0xfec9c8..0xfecaa8` (56 words) in the tool's slice
`0xfec9c4..0xfecac4` of a dead function that fills a table of named
benchmark values (cave `0xfec9c4..0xfede6c`, added 2026-11-09 for this
patch: no branch, `adr`, `adrp` of its pages, relocation, symbol or data
pointer reaches it; the function before it ends in `bl __stack_chk_fail`).

| Hook | Site | Develified | Patched | Offline |
|---|---|---|---|---|
| H1 asset downloads | `0x1cd59b0` (StartListDownload) | `88 86 40 39` `ldrb w8, [x20, #0x21]` | `06 5c cc 97` `bl 0xfec9c8` | the load-only byte reads 1: "Asset download skipped - load only!", no download, no per-asset error |
| H2 every Cloudcell request | `0x1ce1c5c` (HttpRequestManager post, after the shutting-down check) | `f5 03 00 aa` `mov x21, x0` | `61 2b cc 97` `bl 0xfec9e0` | the queued request's URL (libc++ string at `+0x10`) becomes `http://127.0.0.1:1/`: refused at once on the phone, Java's `errorCallback` once |
| H3 reachability | `0x1cf53a8` (getter `0x1cf537c`) | `e0 03 13 2a` `mov w0, w19` | `a2 dd cb 17` `b 0xfeca30` | returns 1 (no network): EA's offline screens, prompts, no browser or news |
| H4 OMP master | `0xbb0f00` (connect `0xbb0ed8`) | `f4 03 01 aa` `mov x20, x1` | `d4 ee 10 94` `bl 0xfeca50` | host `127.0.0.1`: the UDP hello stays on the phone |
| H5 attestation | `0x1cbfefc` (MAC getter `0x1cbfed0`) | `a8 09 00 b5` `cbnz x8, 0x1cc0030` | `dc b2 cc 17` `b 0xfeca6c` | returns the empty cached MAC without calling Java `GetDeviceMacAddress()`, so `PrrAttest` never starts |

Notes:

- H2 covers syncs, `/time`, asset packs and the `/assetman/` POST: they are
  all posted by the one `HttpRequest.post` call at `0x1ce3ad0..0x1ce3adc`.
  A long URL (every Cloudcell URL; capacity ≥ 23) is rewritten in its own
  buffer and its size set to 19; a short one is rewritten in place.
- H3 runs after the getter restored x30, so it ends with the getter's own
  `ldp x20, x19, [sp], #0x20 ; ret`.
- H4 leaves x8 (the stack cookie, stored right after) alone. The port
  words (`0xbb0f88`, `0xbb1020`, `0xbb4504`) are `rr3_omp.py`'s.
- H5: the cached MAC is read only by the getter, and the one `Mac Address`
  user is a telemetry record; nothing compares it between starts.

## Checks

- `tools/tests/rr3_offline_test.py`: the tool (refuses a lib without
  settings v5, `check`, `contents()`, `--restore` byte for byte) and every
  hook in an emulator, Offline 0 and 1.
- `tools/tests/rr3_debug_menu_settings_test.py`: settings v5, v4, v3, v2
  and the PRR entries (toggles, pinned time kept by other saves, the offset
  at a restart, old files).
- `tools/tests/rr3_debug_menu_filter_test.py`: trim with settings v5.
- `tools/rr3_patch_sites.py check`: no overlaps.

## Untested assumptions (issue #309)

- With the load-only path the game shows no download or download-error
  screen.
- A refused `127.0.0.1:1` connection behaves like no network (one quick
  error, no popup loop); a failed sync queued again costs nothing.
- Forcing state 1 has no side effect beyond what a phone with no network
  shows; EA's offline screens don't block play.
- An empty MAC while offline has no other effect (callers through the
  platform vtable `+0x30` were not all listed).
- A pinned time keeps the WTT live across restarts and doesn't upset other
  timers (daily M$ resets, LTS, car deliveries).
- Turning Offline off restores everything after one restart.
