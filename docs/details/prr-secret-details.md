# Player secret for the website login (details)

Summary: [../prr-secret.md](../prr-secret.md). Research notes:
[`analysis/player-secret.md`](../../analysis/player-secret.md),
[`analysis/social-login.md`](../../analysis/social-login.md) §7. Issue
#220 part 1 (plan #163, server side #218). Tool:
`tools/rr3_prr_secret.py` (version 1, works in game: b48, 2026-11-03), code
`tools/asm/rr3_prr_secret.s`, emulator check
`tools/tests/rr3_prr_secret_test.py`.

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Addresses are ELF virtual addresses; in `.text` they equal the file offset.
Ghidra shows them + 0x100000. Develified lib md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`.

## 1. The hook in the request header writer

The Cloudcell request header writer 0x1d04438 appends the header's
strings to a blob (`x19`) with 0x1cbdd28 (`BLOB_APPEND(blob, data, len)`),
each as a u32 length and the bytes. After the device strings it reads two
more strings from the Cloudcell object (`[x25]`), then the auth block.
The patch takes the first instruction after the device strings:

| Address | Develified | Patched |
|---|---|---|
| 0x1d04b24 | `F9400328` `ldr x8, [x25]` | `17E1FAF8` `b 0x1583704` (secret_hdr) |

At 0x1d04b24 the last `BLOB_APPEND` has just returned, so `x0`..`x18` are
free (the next instructions load `x8` and `x0` again). The writer saved
`x30` and `x19`..`x28` are callee-saved, so the new code can call
functions. It ends with the replaced `ldr x8, [x25]` and `b 0x1d04b28`.

`rr3_username.py` hooks the same function at 0x1d04b80 (`rrname:`), a
different instruction; the two patches don't share a byte, and the
server reads each string wherever it is in the header
(`rr3_cc_blob.header`). With both, `rrsecret:` comes before `rrname:`.

## 2. The new code (secret_hdr, 0x1583704)

380 bytes in this tool's slice **0x1583704..0x1583904** of the dead
physics-state compare (cave 0x1583704..0x15846a8, 4004 bytes,
`tables/lib-code-caves.csv`; `analysis/player-secret.md` §4). The rest of
the slice is written with zeros (`udf`, never run) so
`tools/rr3_patch_sites.py` lists the whole slice as this tool's. The
login and social tools (#220 parts 2 and 3) use the rest of the cave.

Steps, every time a request header is written:

1. Path: the doc dir getter 0x12a57f0 (".../files/doc/") and `snprintf`
   0x1e19830 with `"%sprr_secret.dat"`.
2. `fopen(path, "r")` (0x1e17ce0; mode string "r" at 0x42e7fe). If it
   opens, `fread` (0x1e17ea0) up to **33** bytes and `fclose`
   (0x1e17cf0). Exactly 32 = the secret; go to step 4.
3. Otherwise (no file, or a file of any other length) make a new one:
   - `syscall(278, buf, 32, 0)` through `syscall@plt` 0x1e19950: Linux
     `getrandom`, the same call OpenSSL in this lib uses at 0x1c531e0.
     `getentropy` is a weak import (null on old Android), so it is not
     used.
   - Not 32 bytes back: stop, header unchanged.
   - `fopen(path, "w")` (mode "w" at 0x404cda), `fwrite` 32 bytes
     (0x1e17d80), `fclose`. If the file can't be opened, `fclose` fails
     or fewer than 32 bytes were written: stop, header unchanged. A
     secret that is not kept is never sent, since the server keeps the
     first secret it gets and a later different one is refused.
4. Build the string on the stack: u32 73, `"rrsecret:"`, then the 32
   bytes as 64 lowercase hex digits (high nibble first), 77 bytes.
5. `BLOB_APPEND(x19, string, 77)`.

Stack frame 0x1a0 bytes: +0x10 `FILE*`, +0x18 count, +0x20 secret (33
bytes read), +0x50 the header string, +0xa0 path (256).

## 3. The file

`files/doc/prr_secret.dat`: the 32 raw bytes, nothing else. Not in the
save (CLAUDE.md "Saves"). `rr3_prr_secret.py show FILE` prints what the
server gets; `write FILE [HEX]` makes one (random without HEX) for a
test.

## 4. Server side

`tools/rr3_cc_blob.header` reads `rrsecret:` + 64 lowercase hex as
`secret` (anything else is ignored). `tools/rr3_cc_server.py` v5.16
(`Friends.set_secret`) keeps the first secret per player in `--secrets`
(`data/rr3-secrets.json`, mode 0600) and ignores a different one later,
except for an admin reset (v5.25, #163), an approved reset request (v5.54,
#423) or, since v5.92 (#423), an attestation proof bound to the phone's
Android id (`Friends.replace_secret`;
key-attestation-details.md, "A reinstalled
phone").
Since v7.02 (#1385 R1) every sync is checked too, after the build
allowlist and the attestation gate (`Handler.secret_check`,
`secret_verdict`):

| Kept secret | Header | Verdict |
|---|---|---|
| none (new player, reset, no patch) | any, or none | passes; the first secret sent is kept (`set_secret`) |
| `K` | `K` | passes |
| `K` | another 64-hex secret | `secret differs` |
| `K` | none | `no secret` |
| any | key `unknown` (no id) | passes |

The comparison is constant-time (`hmac.compare_digest`).
`--secret-check log` (default) answers a mismatch and adds `(secret
check: would refuse, <verdict>)` to the sync's line. `enforce`, under the
server lock: applies `--secret-resets` first and checks again (a bare
reset drops `K`, so the sync passes and its secret is kept; a reset with
an open request keeps the requested secret), then notes the newer secret
(`note_secret`: the candidate a reset request or an attestation replace
needs), counts refusal `secret` (admin stats; the reason is listed only
under `enforce`), and answers 403, or 10748 only with `--news-refused`
(`refused_news`). Log: `member N: secret refused (<verdict>) [build …]
[(reset note)] [(secret differs from the kept one (kept the first))] ->
403`. `off` skips the check. The start line says `(secret check:
<mode>)`. Test: `tools/tests/rr3_cc_secret_check_test.py`.

The login code (#220 part 2) is the first 16 bytes of
HMAC-SHA256(secret, `"login"` + u32 member + u64 floor(time / 60)),
`rr3_cc_server.login_code`.

## 5. Emulator check

`tools/tests/rr3_prr_secret_test.py` runs the code in unicorn with the
game's functions replaced by Python: no file (made, kept, sent and read
back by `rr3_cc_blob.header`), a kept file (used, no `getrandom`), files
of 0, 31 and 33 bytes (made again), and the failures (`getrandom` fails
or is short, no write access, `fclose` fails: header unchanged). Each run
checks the replaced instruction, the return to 0x1d04b28 and the
callee-saved registers, `sp` and `lr`.

## 6. Untested assumptions

Written before the first test; the secret and the admin reset worked in
game on b48 (2026-11-03, #163, [prr-secret.md](../prr-secret.md)).

- The doc dir getter, `fopen` and `getrandom` work from the network
  thread that writes the header (`rr3_username.py` reads its file from
  the same place, confirmed in game).
- Requests are written one at a time at the first game start. If two
  headers were written at the same moment with no file yet, each could
  make its own secret; the file keeps the last and the server the first,
  and the website login would be refused until an admin reset.
  **Check in the first test (b44):** after the first start,
  `rr3_prr_secret.py show prr_secret.dat` must equal the player's entry
  in the server's `data/rr3-secrets.json`. If they ever differ, a v2
  makes the file with `link()` (fails if the file exists) and the loser
  re-reads it.
- **Two secrets at the first start (above) and `--secret-check
  enforce`:** such a phone is refused on every sync until an admin reset,
  not only on the website. `log` mode shows it first: a player whose syncs
  keep saying `would refuse, secret differs` without a reinstall.
- `getrandom` is available (needs a Linux 3.17 or newer kernel). On an
  older one it fails and no secret is sent.
