# Save XOR key: where it is in the lib

Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
endorsed or supported by Electronic Arts.

Issue #1346 (open source, workstream D), 2026-12-02. Lib:
`game/develified-libRealRacing3.so.gz` (arm64-v8a, v14.0.1).

## Result

The 64-byte key that XORs `character.2.dat`, `player_profile.2.dat` and the
other `*.2.dat` saves (format: [save-file-details.md](../docs/details/save-file-details.md))
is a **constant in `.rodata`**, not derived at run time. Tools read it from
the player's own lib (`tools/rr3_dat.py` v2, `rr3_cc_server.py` v6.97
`--save-key-lib`); the bytes are not written in the repo.

| Lib | File offset | Section |
|---|---|---|
| 64-bit (arm64-v8a) v14.0.1, develified | `0x52fa90` | `.rodata` (0x388000..0x60a39c; file offset == address) |
| 32-bit (armeabi-v7a) v14.0.1, develified | `0x3c3ff5` | |
| 32-bit (armeabi-v7a) v6.3.0 | `0x157cb32` | |

- **Length 64 = a C string of 63 bytes plus its NUL.** The key's last byte
  is 0x00, and the game takes `strlen(key) + 1` as the key length (below), so
  the NUL is part of the key. The 64-byte sequence occurs exactly once in
  each of the three libs.
- **Check, not the key:** the tools keep the first 16 hex digits of the
  key's SHA-256 (`4452b425fd2e0aef`) and use a known offset only when the 64
  bytes there match it. A lib with the key elsewhere (another version or
  build) is refused with "supply your own lib or a key file"; the key file
  (`--key-file`, 64 raw bytes or 128 hex digits) passes the same check.
- No bytes are dropped and nothing else is mixed in: plain repeating XOR
  from file offset 0 (as before, `rr3_dat.py header` on
  `saves/reference/character.2.dat` reads magic `0xabcffcba`, version 5,
  size = file length with the key from the lib).

## How the game uses it (64-bit)

Two references, both `adrp x1, #0x52f000; add x1, x1, #0xa90`, then
`bl 0x15a9e94`:

| Site | Path |
|---|---|
| 0x15abaf4 | save writer: builds the stream, then 0x15aa708 (write) and the size check against `[sp+0x60]` |
| 0x15ac1cc | save reader: builds the stream, then 0x15aa080 with `w2 = 1` (open for read) and the parser 0x15ac4b4 |

0x15a9e94 is the XOR stream's constructor: it stores the vtable, then for
a non-null key calls `strlen` (0x1e17bf0), keeps `len + 1` at `[obj+0x10]`,
allocates that much (0x1e17fd0) and copies the key into it. So the key
length is what `strlen` finds; a 63-byte string plus the NUL = 64.

## How it was found

1. The key was known from the saves (most common 64-byte block of an
   encrypted save = key XOR zeros; [character.2.dat.md](character.2.dat.md)).
2. Searched the decompressed lib for the 64 bytes: one hit, 0x52fa90 in
   `.rodata`.
3. Scanned `.text` for `adrp` to page 0x52f000 followed by `add #0xa90`:
   the two sites above; disassembled them and the constructor with
   capstone.
4. Same search in the two 32-bit libs in `game/32-bit/`.

**Published first by RETR0.** The same location (`.rodata 0x52fa90`, 63
bytes plus the NUL) and the same rule (read the key from the player's own
lib, never publish it) were already public on 2026-11-20 in RETR0's
[`docs/reference/SAVE_SYSTEM_ANALYSIS.md`](https://github.com/Tankonline/RETR0-Server/blob/main/docs/reference/SAVE_SYSTEM_ANALYSIS.md)
(SV-06; Tankonline/RETR0-Server, docs CC BY 4.0). The steps above are our
own search; our save docs had been compared with that document a week
earlier (#1104, 2026-11-25).

## Reproduce

```
python3 tools/rr3_dat.py --lib PATH/TO/libRealRacing3.so key-check
```

prints the offset it found the key at, or what to supply instead.
