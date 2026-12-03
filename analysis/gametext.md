# Game text files: format and encryption (research, 2026-10-20)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #92. Files: `game/text/gametext.txt` and `game/text/text_en.txt`
(develified game data from `.depot/`, md5s in `game/README.md`). Static
analysis of the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`). Nothing
patched or built.

## Result

Both files are **RC4** with an 8-byte key, after dropping the first 211
keystream bytes. No header, no compression, no checksum. Both decrypt with
the same key to plain text:

- `gametext.txt`: one key name per line (`GAMETEXT_1ST`, ...), CRLF,
  38,387 keys, not sorted.
- `text_en.txt`: UTF-8 with a BOM, CRLF, one value per line, **same line
  order** as `gametext.txt`. Line N of `text_en.txt` is the text for key N.
  A literal `\n` in a value means a line break (1,286 values use it).

`GAMETEXT_ENTER_NAME` = `Enter Your Name` (#82).

## Cipher

| | |
|---|---|
| Algorithm | RC4, identity S-box, standard KSA |
| Key | 8 bytes at 0x505269 (`.rodata`, reached through GOT 0x1f75260); EA's, so not copied here: read it from your own lib (`lib[0x505269:0x505271]`) |
| Drop | after the KSA, 211 PRGA rounds (i = 1..0xd3) are run and their output discarded; decryption continues from i = 0xd3 |

Since RC4 is symmetric, encrypting is the same operation.

```python
def rr3_text_crypt(data, key):               # key = lib[0x505269:0x505271]
    S = list(range(256)); j = 0
    for i in range(256):
        j = (j + S[i] + key[i & 7]) & 0xff; S[i], S[j] = S[j], S[i]
    i = j = 0
    for _ in range(211):                      # drop
        i = (i + 1) & 0xff; j = (j + S[i]) & 0xff; S[i], S[j] = S[j], S[i]
    out = bytearray(data)
    for n in range(len(out)):
        i = (i + 1) & 0xff; j = (j + S[i]) & 0xff; S[i], S[j] = S[j], S[i]
        out[n] ^= S[(S[i] + S[j]) & 0xff]
    return bytes(out)
```

Checked: the result is clean text for both files, and key and value line
counts match (38,388 CRLF-separated fields each, the last one empty).

## Code (develified lib)

| Address | What |
|---|---|
| 0x10aaf24 | Set language: loads `gametext.txt` (0x109ac20), then the language file (0x10aa3f8). If the number of lines differs from the key count, logs `WARNING: text doesn't have the same number of lines as the array!!!!!` / `lines Read: %d - expected: %d` |
| 0x109ac20 | `gametext.txt` loader. Once only (flag byte 0x1fa0bf9). Reads the file (0x12bca64). If it starts with `GAMETEXT_` (9 bytes, string 0x3af382) it clears the "encrypted" flag 0x1fa0bf8 and returns **without loading any keys**. Otherwise it sets the flag, decrypts (KSA 0x109adec, drop 0x109ae28, PRGA 0x109aedc) and parses keys (0x109af70) |
| 0x10aa3f8 | Language file loader. Decrypts with the same inline RC4 **only if** flag 0x1fa0bf8 is set, skips a UTF-8 BOM, splits on LF (CR ignored), turns `\n` into a line break; lines over 4096 bytes log `STRING index %ld is longer than max str len %d` |
| 0xa692a8 | Loops over the 12 languages with `text_%s.txt` (0x3c097c), calls 0x10aa3f8 for each |
| 0x109af70 | Key parser. Also understands a `#define NAME %d` header format (`%255s %d`), not used by the shipped file |
| 0x109b634 | Loads a file and parses it without decrypting. **No callers** (dead code). 0x109b634..0x109b6c4 (144 bytes) checked unreferenced and proposed as the code cave for `rr3_username.py` v3 (issue #104, `analysis/leaderboard-username.md` section 8) |
| 0x109bb18 | Key count |

## Open questions from #92

- **What is `gametext.txt` for?** The key names. Line index = string id;
  each `text_<lang>.txt` holds the values in the same order.
- **Names or hashes?** Names, in plain text.
- **Would the game accept a changed file?** Probably yes (untested): there is
  no checksum or signature, only RC4 and a line-count check. Rules for an
  edited file: re-encrypt it with the same key; keep `gametext.txt` and every
  `text_<lang>.txt` at the same line count (a new key needs a line in all 12
  language files); values under 4096 bytes. A plaintext `gametext.txt` would
  **not** work: the loader returns without loading any keys.
- **Does the server's asset download replace these files?** Not answered
  here (not in the lib's loader path).

## Next

`tools/rr3_gametext.py` (decrypt, list, look up, re-encrypt) is a separate
coding step if Tom wants it.
