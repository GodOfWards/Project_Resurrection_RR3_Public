# Save file: format, encryption and checksum (detailed)

Precise description of `character.2.dat` and the rules every save tool here
follows. Summary: [save-file.md](../save-file.md). Full research notes:
[`analysis/character.2.dat.md`](../../analysis/character.2.dat.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU, so the save format is the same on every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Files

Under `Android/data/com.ea.games.r3_row/files/doc/`:

| File | Contents |
|---|---|
| `character.2.dat` | Career save: currencies, cars, event progress, everything else. ~4.4 MB for a save built on the community save |
| `player_profile.2.dat` | Settings only (camera, controls, volume). Same XOR key, **no** checksum |

Android 11 and later block normal file managers from `Android/data`; use one
with access, or Shizuku `rish`.

## 1. Encryption

The whole file is XORed with one fixed 64-byte key, repeating from offset 0.
The key is EA's, so it is not written here: it is a constant in the game's
own lib, and the tools read it from there at run time.

| | |
|---|---|
| Where | `libRealRacing3.so` `.rodata`, file offset `0x52fa90` (64-bit v14.0.1; 32-bit v14.0.1 `0x3c3ff5`) |
| Length | 64 bytes: a 63-byte C string and its NUL (the game takes `strlen + 1`, constructor 0x15a9e94) |
| Drop | none: plain repeating XOR from file offset 0 |
| Check | the tools use an offset only when SHA-256 of the 64 bytes starts `4452b425fd2e0aef` |
| Read by | `tools/rr3_dat.py` (`--lib` / `RR3_LIB`, or `--key-file` / `RR3_KEY_FILE`); `rr3_cc_server.py --save-key-lib` |

Research: [analysis/save-key.md](../../analysis/save-key.md).


Found by taking the most common 64-byte aligned block of the encrypted file
(it appears ~900 times: the key XOR a run of zero bytes). Same key in every
save seen. XOR is symmetric, so the same operation encrypts and decrypts.
`tools/rr3_dat.py` reads the key from the lib (v2, #1346); every other
tool imports it from there.

## 2. Header (decrypted, big-endian)

| Offset | Size | Value |
|---|---|---|
| `0x00` | u32 | magic `abcffcba` |
| `0x04` | u32 | format version, `5` |
| `0x08` | u32 | total file size in bytes |
| `0x0C` | u32 | number of entries in the name table |
| `0x10` | u32 | unknown |
| `0x14` | | name table starts |

## 3. Name table

Maps field names to numeric field ids. One entry per name:

- Plain field: `name` `00` `<LEB128 id>`, e.g.
  `m_CurrencyWallet.m_Gold.m_Balance[EHV].nValue` → id 42469 in the
  reference save.
- Array field (`IDX:[id].…`, `TIME:[id]`, ...): `name` `01`
  `<LEB128 count>` then `count` pairs `<LEB128 index> <LEB128 id>`; each
  slot gets its own id (`IDX:[0]`, `IDX:[1]`, ...).

Field ids differ from save to save, so tools always look names up here.

## 4. Object tree

After the name table: object 0 (the root), then a u32 BE object count and
that many objects. An object is a u32 BE record count and that many
records:

```
<field id: u16 BE, plus 2 more bytes when bit 15 is set> <type byte> <payload>
```

| Type byte | Meaning | Payload |
|---|---|---|
| low 3 bits `000` | bool / small value = `type >> 3` (`0x08` = true, `0x00` = false) | none |
| low 3 bits `001`, bit 7 clear | small int, `type >> 3` | none |
| `0x81` (`001` + bit 7) | int | LEB128 |
| `0x02` | float32 LE | 4 bytes |
| `0x03` | C string | bytes + `00` |
| `0x04` | reference to object r+1 | LEB128 r |
| `0x05` | byte blob | u32 BE length + bytes |

The parse must end exactly one byte before the end of the file (the
checksum). Objects hold no absolute offsets, so a value can change length;
only the header size (`0x08`) and the checksum then need updating.

**Small ints look stored as value + 1** in several places (a 5-entry list
has size 6, unset timers read 1, car ids below 15 are id + 1). The car tool
decodes them that way; see [cars-and-vip-details.md](cars-and-vip-details.md).

## 5. Live counts and stale slots

Lists and maps carry a `size` or count, and the game reads only that many
entries. Entries after it are stale leftovers: the file behaves like a
persistent key store, so slots a later, smaller save no longer writes stay
behind. In Tom's save most of them come from the community "everything
completed" save. Tools only touch live entries, or move entries across the
boundary on purpose (`rr3_cars.py own`).

## 6. Checksum

The **last byte** of the decrypted file is the XOR of every byte before it:

```python
x = 0
for b in data[:-1]:
    x ^= b
data[-1] = x
```

The game **silently ignores** a save whose checksum is wrong and keeps its
previous data. Found when the first wallet edit (PR #1) had no effect; fixed
in PR #2. Every writing tool recomputes it (`fix_checksum` in
`tools/rr3_wallet.py`) and also rewrites the header size.

## Procedure: inspect a save

```sh
python3 tools/rr3_dat.py header character.2.dat
# {'magic': '0xabcffcba', 'version': 5, 'file_size': 4453886, 'name_count?': 796, 'unknown_0x10': '0xd773'}
python3 tools/rr3_dat.py decrypt character.2.dat character.dec   # for a hex editor
python3 tools/rr3_dat.py tables a.dat b.dat                      # compare array sizes of two saves
```

`decrypt` run on a decrypted file encrypts it again. Hand edits on the
decrypted file need the checksum fixed before re-encrypting; prefer the
tools.

## Procedure: put an edited save back

1. Close the game fully (swipe it away).
2. Replace `files/doc/character.2.dat` with the edited file, same name.
3. Start the game and check the change.
4. Nothing changed: the game rejected the file. Put the original back.

## Saves in this repo

| Path | What |
|---|---|
| `saves/reference/character.2.dat` | Tom's reference save (4,453,886 bytes; Gold 1,511, R$ 2,073,113, M$ 23,651) |
| `saves/community/character.2.dat` | Community "everything completed" save |
| `saves/edited/character.2.dat` | Reference save with Gold 50,000, R$ and M$ 10,000,000 |
| `saves/outdated/character.2.dat` | Older third-party edited save, used to work out the format |
| `saves/reference/player_profile.2.dat` | Settings file |

Test saves from in-game checks are in the project files under `saves/test/`.
