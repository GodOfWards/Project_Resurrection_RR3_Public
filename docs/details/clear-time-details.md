# Clear your own time: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [clear-time.md](../clear-time.md). Issue #639 (Tom's decisions
2026-11-10/11: time and ghost; undo by the player for 24 h plus admins;
one event, plus "all" kept hard to reach; 10 a day; the order comes from
the phone's debug menu, which also resets the phone's best). Lib research:
[analysis/clear-own-time.md](../../analysis/clear-own-time.md). This page
covers the server side: `rr3_cc_server.py` v5.90, `rr3_cc_blob.py`, the
site. The game side is `tools/rr3_clear_time.py` v1, section 8.

## 1. The order in the request header (`rr3_cc_blob.header`)

A string `rrclear:<event>:<nonce>` or `rrclear:all:<nonce>` anywhere in
the header, like `rrsecret:` and `rrname:`.
- event: 1-10 digits; nonce: 8-32 lowercase hex (the phone makes it
  random per order).
- At most 16 per header (`CLEARS_MAX`); anything else is ignored.
- `header()["clears"]` = `[(event or "all", nonce), ...]`.

## 2. Applying it (`TimeClears.clear`, from `answer_for`)

Before the request's own subsyncs (so a result in the same sync counts
after the clear), for each order:

1. No member (no player key): ignored.
2. Nonce already applied for this member: nothing (the phone repeats the
   string on every sync for 24 h).
3. `CLEARS_PER_DAY` (10) orders in the last 24 h: refused, logged
   `clear E refused: 10 clears in 24 h`.
4. The events: the one given, or for `all` every event with a stored time
   of the player or a stored ghost of the member.
5. Per event:
   - the entry is popped from `Times.data[event][key]`, held state and
     kept previous best included;
   - the ghost index entry is popped and the file moved to
     `<ghosts>/cleared/<member>_<event>_<unix>.bin`;
   - one JSON line is appended to `--times-cleared`:
     `{"t", "member", "event", "nonce", "entry", "ghost"}`.
6. `Times.save()`.

Log: `(cleared 65371: 65371 70000 ms + ghost)`, or `nothing stored`.

Rows, bands, prize list, mail and the board places of others are read
live from the stores, so they follow at once. No mail is sent.

## 3. Undo (`TimeClears.restore`)

The latest clear of (member, event) not yet restored:
- **player** (`POST /prr/api/me/times/restore {"event"}`): within
  `CLEAR_UNDO_S` (24 h) and only while no time is stored on that event;
- **admin** (`POST /prr/api/admin/times/restore {"member", "event"}`, an
  `--lb-admins` member): any time, but not over a stored time as fast or
  faster.

The entry goes back as it was. The ghost file goes back if no faster ghost
is stored. A line `{"t", "member", "event", "restore": <nonce>, "by"}` is
appended.

At start the file is read back: nonces, clears and restores, so a restart
doesn't re-apply an order.

## 4. Site API

- `GET /prr/api/me/times` (cookie): `{"times": [{event, name, time_ms,
  car, car_name, date, ghost, rank, entries, held}], "cleared": [{event,
  name, time_ms, ghost, cleared, undo}], "clears_left"}`.
  - `rank` / `entries`: the board as others see it (`Times.rows`).
  - `name` from `--event-names` (default `data/event-index.csv`, a copy of
    `tables/event-index.csv`: "Series N · Track"; missing → `null`, the
    page shows "Event <id>").
- `GET /prr/api/admin/times?member=N` (admin): the same for member N, plus
  `member`, `name`.
- POSTs need `X-PRR: 1`. Errors are 409 with `{"error"}`: "nothing cleared
  on this event", "more than 24 h ago: ask an admin", "a new time is stored
  on this event since", "a time as fast or faster is stored".

The page (`tools/prr_site/index.html`): My races › **My times** (table)
and **Cleared times** (with Undo), loaded with the tab.

## 5. Files and options

| Option | Default | What |
|---|---|---|
| `--times-cleared FILE` | `data/rr3-times-cleared.jsonl` | the clear / restore log (append only) |
| `--event-names CSV` | `data/event-index.csv` | event names for the site |

Plus `data/ghosts/cleared/`: cleared ghost files.

## 6. Test

`tools/tests/rr3_cc_clear_test.py`:
- header parsing;
- one-event clear (time, ghost file, log, B moves up), the same nonce
  again, then a slower time stored;
- me/times;
- restore refused after a new time, allowed within 24 h, refused after
  24 h for the player, allowed for an admin, never over a faster time;
- "all";
- the daily cap;
- a restart that keeps nonces.

## 7. Not done / untested

- In game: everything in section 8 (static analysis plus an emulator run
  only), and whether the phone uploads a race slower than its local best
  (expected from the lib, `analysis/clear-own-time.md`).
- Which screens' taps reach the tap handler 0xdca43c (career event lists
  do; WTT / TTC cards unknown).

## 8. Game side: `tools/rr3_clear_time.py` v1 (`clear-time`)

Develified lib md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`; addresses as
`llvm-objdump` shows them (Ghidra: + 0x100000). Code:
`tools/asm/rr3_clear_time.s` (896 bytes) at **0xfed080**, this tool's slice
0xfed080..0xfed480 of cave 0xfec9c4..0xfede6c (`tables/lib-code-caves.csv`;
0xfed000..0xfed080 is `rr3_omp_contact.py`'s, agreed with #471). `REQUIRES`
is empty.

| Address | Develified | Patched | Why |
|---|---|---|---|
| 0x45ac01 | `Career\|Win tapped event` | `PRR\|Clear my time (tap)` | label of static entry 43 (same length: the label initializer copies the old length; "PRR\|" is kept by `rr3_debug_menu.py` trim) |
| 0x3fe97d | `OMP\|Display p2p timing` | `PRR\|Clear ALL my times` | label of static entry 142 |
| 0xa69ef4 | `adrp x8, 0x1f6e000` | `b arm_one` (0xfed080) | entry 43's handler (it toggled EA's tapped-event byte, GOT 0x1f6e5c8) |
| 0xa717c8 | `adrp x8, 0x1f6e000` | `b arm_all` (0xfed0a0) | entry 142's handler (toggled byte GOT 0x1f6e6f0, .bss 0x1f97039, read by nothing else) |
| 0xdca5c0 | `add x1, x1, #0xf69` | `bl pick_msg` (0xfed0c0) | the tap handler's popup message ("...complete this event?") |
| 0xdcded0 | `sub sp, sp, #0x150` | `b clear_cb` (0xfed0dc) | the popup's Yes: EA's `std::function` `operator()` (vtable 0x1e6db90), which completed the event |
| 0xed88b4 | `ldrb w25, [x8]` | `mov w25, #0` | the series list's tap handler 0xed8884 read the same byte ("complete this series"): now never |
| 0x1d04b28 | `ldr x0, [x8, #0x10]` | `b rrclear_hdr` (0xfed220) | Cloudcell request header writer, right after `rr3_prr_secret.py`'s hook (0x1d04b24 returns here) |

**arm_one / arm_all.** Set EA's tapped byte to 1 (not a toggle: tapping
the entry again keeps it armed); arm_one clears our "all" byte and
tail-calls the menu refresh 0xe32728 (as EA's handler did); arm_all sets
both and returns (as entry 142's handler did).

**The tap.** The tap handler 0xdca43c (`x0` screen, `x1` event) sees the
byte and opens "Are you sure?" with a `std::function` holding (screen,
event): object +0x8 screen, +0x10 event. `pick_msg` gives `x1` our message
(one / ALL) and keeps `x8` and `x10`, which the handler still uses.

**clear_cb** (`x0` = the function object):
1. character = `[screen + 0x288]`, career progress = character + 0x9f0.
2. One event: `0x9bb760(progress, event)` (the game's own map lookup, key
   = `[event]`, the event id) gives the record or 0; its `m_bestRaceTime`
   (+0x08) = -1.
3. All: the progress map is a libc++ `std::map<int, record>` (begin node
   at progress+0x8, end node at progress+0x10; node: left, right, parent,
   colour, key +0x20, record +0x28). Every node, walked in order, gets
   `+0x30` = -1.
4. Save: `0x13a14b8([[GOT 0x1f6d818]])`, as Character|Save game (entry 28).
5. `getrandom` 8 bytes (the nonce, printed as a little-endian 64-bit
   number), `time(NULL)`, then append to `<doc dir>prr_clear.dat`:
   `"%u %016llx %ld\n"` (event id) or `"all %016llx %ld\n"`. If getrandom
   or fopen fails, only the server part is skipped.
6. Both bytes back to 0.

`m_bestRaceTime = -1` is the value a new record gets (0x9be9c4); 0x9ba5c0
then counts any time as better. Completion (+0x31) is kept, so no reward is
given again (unlike `rr3_events.py reset`).

**rrclear_hdr.** Opens `<doc dir>prr_clear.dat`. For each line
(`fgets` 80, `sscanf "%15s %39s %ld"`) whose time is less than 24 h ago,
it appends `u32 length + "rrclear:<target>:<nonce>"` to the header blob
(at most 16; strings over 59 characters skipped). With no fresh line, the
file is removed. Then the replaced `ldr x0, [x8, #0x10]` and back to
0x1d04b2c (`x8` kept).

**Test** (`tools/tests/rr3_clear_time_test.py`, unicorn): patch / restore
round trip; both handlers; both messages with `x8` / `x10` kept; Yes on one
event (only that record's time, other fields and events untouched; an event
with no record), Yes with ALL (every node of an unbalanced tree), the
file lines; the header strings (fresh, old, future and bad lines; the cap
of 16; the file removed when nothing is fresh) read back by
`rr3_cc_blob.header`; registers, sp and lr kept. The game's own lookup
0x9bb760 runs in the emulator; libc and the save are stubs.
