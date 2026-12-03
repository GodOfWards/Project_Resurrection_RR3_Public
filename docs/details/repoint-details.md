# Repoint (details)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../repoint.md](../repoint.md). Issue #1354 (open source,
workstream C1 of #1343). Tool `tools/rr3_repoint.py` v1.2 (#1358, #1372), URL slot helper
`tools/rr3_url_slot.py`, check `tools/tests/rr3_repoint_test.py`.
develified lib only (md5 `0e8cc145…`, one APK for every GPU).

## 1. Parts and limits

| Part | Writes (owning tool) | Input | Limit |
|---|---|---|---|
| cc | sync v2: host in both host strings 0x49b152 / 0x40c8a1, `mov w9, #len` at 0x1cf0b10, `mov w4, #PORT` at 0x1d006b0, 0x1d035e8 and 0x1c7631c (`rr3_cc_local.py`) | `--cc-host`, `--cc-port` 62002 | host 23 |
| https | 0x1c75674 `cmp w21, #0x50`, 0x1c75680 `cset w9, ne` (`rr3_cc_local.py` part https) | — | — |
| cdn | 25 bytes at 0x42dbec (`rr3_cc_local.py` part cdn) | `--cdn-host`, padded | exactly 25 |
| fallback | 25 bytes at 0x39f58d (part fallback) | `--fallback-host` or `--cdn-host`, padded | exactly 25 |
| mp | 12 `.rela.dyn` addends, 0x3c13e6 (27 bytes), 0x47ae0c (23 bytes), `mov wN, #PORT` at 0xbb0f88 / 0xbb1020 / 0xbb4504 (`rr3_omp.py` part host) | `--mp-host`, `--mp-host2`, `--mp-port` 62000 | 26 / 22 |
| update | cave 0xfed480: words 3, 4 (`mov x8` / `mov x10`) and the URL slot 0xfed4ac..0xfed4cc (`rr3_update_link.py --url`) | `--update-url` or SITE/update | 31 |
| tile | stub 0xa5f370: words 1, 2 and the URL slot 0xa5f390..0xa5f3ac (`rr3_prr_tile.py --url`) | SITE | 27 |
| community | website case 0xd6d44c: words 1, 2 and the URL slot 0xd6d46c..0xd6d488 (`rr3_community.py --site-url`) | SITE | 27 |
| login | slice 0x1583904: url_fmt 0x1583ab2..0x1583ae9 (55 bytes); v5 also url_fmt_rooms 0x1583cbc..0x1583d04 (72 bytes) (`rr3_prr_login.py --url-base`) | SITE | 30 |
| rooms | URL slot 0x1151b30 (128 bytes) (`rr3_omp_leaguecard.py --rooms-url`, v7+) | `--rooms-url` or SITE/rooms | 127 |

SITE is `--site-url` without its trailing `/`. All addresses are file
offsets = VMAs in the develified lib. Every range above is inside the
range the owning tool already writes for its default (tables/lib-patch-sites.csv
is unchanged); no new cave is used.

## 2. URL slots (`rr3_url_slot.py`)

The four constant-URL patches open a URL with 0x1cbc61c, which takes a
libc++ long `std::string` {capacity | 1, size, data}. Their code builds it
on the stack: `adr x9, url`, `mov x8, #cap|1`, `mov x10, #len`, then
`stp x8, x10` and `str x9`. Only the two `mov` immediates and the string
depend on the URL; the string sits at the end of each code block, so a
different URL moves nothing:

- `mov x8, #imm` is `0xd2800008 | imm << 5`, `mov x10, #imm` is
  `0xd280000a | imm << 5` (`movz_x`).
- capacity: `((len + 1 + 16) & ~15) | 1` in rr3_update_link.s and
  rr3_community.s (the asm's `end - url + 16`), `((len + 1 + 15) & ~15) | 1`
  in rr3_prr_tile.s. Both are above len, so the string is valid; it is
  never freed (0x1cbc61c copies it).
- size: len.
- slot: the URL, its zero, then zeros to the slot's end (a shorter URL
  over a longer one leaves no old bytes). A slot of N bytes takes N - 1
  characters.

A URL must start with `http://` or `https://` and be printable ASCII
without spaces. `check` reads the slot back (text + zeros), rebuilds the
words for that URL and compares every word as before, so any URL reads
as "patched v1 (… URL)" and anything else as unrecognised.

With the default URL each tool writes exactly its old words (asserted at
import: `cave_words() == CAVE_V1`, `stub_words() == STUB_V1`,
`web_words(v) == PARTS["web"][v]`); the tests pin the sha256 of every
default output from before the option.

## 3. The login formats (`rr3_prr_login.py --url-base`)

The login URL is not built with a length immediate: `login` snprintf's
`url_fmt` (`BASE/prr/login?v=1&m=%u&c=%s`) into a 128-byte buffer and
uses snprintf's result as the size. Only the format text changes:

- url_fmt is at slice offset 430 (0x1583ab2), 55 bytes up to the title
  `Project Resurrection` (0x1583ae9), in every version. BASE +
  `/prr/login?v=1&m=%u&c=%s` (24) + its zero must fit: **BASE ≤ 30**,
  the length of PRR's own `https://rr3-upload.example.org`. The title
  can't move (its `adr` and the v2 code after it are fixed) and the slice
  is full (v5 ends 4 bytes before 0x1583d04, then `rr3_prr_social.py`).
  So the issue's fallback applies: the base is limited to what fits today.
- v5's url_fmt_rooms (`…&next=rooms`) is at slice offset 952
  (0x1583cbc) up to the slice's end, 72 bytes: BASE ≤ 36, so url_fmt's
  30 is the limit for both.
- BASE may not hold `%` (it is a format) or end in `/`.
- The longest URL the game then prints, 30 + 17 + 10 + 3 + 32 + 11 = 103
  characters, still fits the buffer's 127.

`check` takes BASE from url_fmt (text ending in the login path, zeros
after) and compares the whole slice for that BASE (v5: both formats).
`rr3_omp_leaguecard.py` v8/v9 find `login_rooms` through
`rr3_prr_login.contents()`, which recognises any BASE.

## 4. `rr3_repoint.py` steps

1. **Plan** (`plan`): parse `--parts`; for each part check its input:
   hosts are letters, digits, `.`, `-` within the limits; ports 1..65535;
   the CDN host is padded (`pad_cdn`: kept at 25, else `rr3rr3…@HOST` to
   25; refused at 24 or over 25, or with a port or `@`), then checked by
   `rr3_cc_local.cdn_bytes` / `fallback_bytes`; URLs by the owning tool's
   check (`rr3_url_slot.check_url` with its limit, `rr3_prr_login.check_base`,
   `rr3_omp_leaguecard.url_slot`). Any error stops here.
   v1.1 (#1358) adds: `--site-url` must have a host (`https://` and
   `http:///` get "has no host") and no `?` or `#` (`site_of`; only
   trailing `/`s after the host are dropped); `check_url` refuses an
   empty host for every URL; `check_base` refuses `%`, `{`, `}`, `?`, `#`;
   with part `https` and `--cc-port` other than 80, `https_host` refuses
   an IPv4 `--cc-host` or one without a dot. After saving, an `http://`
   login or ROOMS URL prints a warning (`rr3_url_slot.http_warning`).
   None of this changes the bytes written for an accepted input.
2. **Load** LIB (gzip or not) into memory.
3. **Apply** (`apply`), part by part on the in-memory copy: each tool's
   state must be recognised; the URL parts read the version the lib has
   (`version_of` / `version`) and refuse version 0 (that patch isn't in
   the lib) or, for rooms, a league card before v7; then call the tool's
   writer: `rr3_cc_local.write_sync` (sync v2), `write_https`,
   `write_cdn`, `write_fallback`; `rr3_omp.write_host`;
   `rr3_update_link.write(d, v, url)`, `rr3_prr_tile.write`,
   `rr3_community.write`, `rr3_prr_login.write(d, v, base)`,
   `rr3_omp_leaguecard.write(d, v, url)`. Each writes the image of the
   version the lib already has with the new host or URL.
4. **Save** OUT only when every part went through. An error in step 1 or
   3 leaves OUT unwritten.

`check` prints one line per part from the same tools' readers.
`apk-config --cc-host HOST` prints `rr3_ca.py ca / server / check /
bundle` and `rr3_cleartext.py make … --host HOST`; it refuses an IPv4
address or a name without a dot (no certificate can hold it). v1.1:
with `--cc-port 80` or `--parts` without `https`, CC is plain http, so
it prints `rr3_ca.py ca / bundle` (the network config still needs a CA
file) and `rr3_cleartext.py make … --host HOST --http-host HOST`, and
takes an IP or dotless host.

`contents()` of `rr3_update_link.py`, `rr3_prr_tile.py`,
`rr3_community.py` and `rr3_prr_login.py` (#1358): with PRR's URL the
string is exactly as before (`update-link@v1`, `prr-tile@v1`,
`community`/`community@v2`, `prr-login`/`prr-login@vN`); with another
one ` url=URL` (the login: ` url=BASE`) is appended. The two readers of
these strings take the first word: `rr3_no_gplay.has_update_link` and
`rr3_omp_leaguecard.has_login_rooms`.

`rr3_cc_local.py` and `rr3_omp.py` only had their writing moved into
functions (`cdn_bytes`, `fallback_bytes`, `write_cdn`, `write_fallback`,
`write_https`, `write_host`) that their `main` calls as before; their
output and defaults are unchanged.

## 5. Default ports

#1343 decided 62002 (CC) and 62000 (MP master). The issue asked to make
them the defaults of `rr3_cc_local.py --port` (8080) and `rr3_omp.py
--mp-port` (60000, `PORT_DEVELIFIED`, the lib's own port) unless a
documented command relies on the old ones. No build command in
`docs/details/builds-details.md` or `docs/patched-library.md` does (all
pass `--port 62002` / `--mp-port 62000`), but the tools' default output
does: `rr3_omp.py --mp-host H` alone leaves the port words develified
(its test checks this, and `contents()` then omits the port), and the
patch-site variants run without a port. Keeping every tool's default
output byte for byte (#1354), both tools keep their old defaults; only
`rr3_repoint.py` uses 62002 / 62000.

## 6. Tests

- `tests/rr3_repoint_test.py`: a PRR-style lib made from develified with
  the tools; a full repoint equals the tools run one by one; `check`
  before and after; `--parts`; `--update-url` / `--rooms-url`; padding;
  20 validation errors with OUT not written; a lib without the URL
  patches refused per part; `apk-config`. #1358 adds: 10 more refusals
  (no host, `?`/`#`, `{` in the login base, an IP or dotless https CC
  host), the plain-http CC case (`patch` and `apk-config`), quotes kept,
  the http warning, `contents()` with PRR's and custom URLs (and
  `has_login_rooms` / `has_update_link` on both), sync v1 upgraded to v2.
- `tests/rr3_update_link_test.py`, `rr3_prr_tile_test.py`,
  `rr3_community_test.py`, `rr3_prr_login_test.py`: default output
  sha256 as before; a URL at the limit written, read back and opened in
  the emulator (update: both popups; tile: both reward states; community:
  every button, the website one with the new URL; login: v5's login,
  login_ext and login_rooms with a 30-character base); one over the limit
  and malformed ones refused with OUT not written; shorter over longer
  leaves zeros.

## 8. iOS (`ios/tools/rr3_ios_repoint.py` v1.1, #1366, #1372)

Executable: the decrypted 14.0.1 `RealRacing3` (thin arm64 Mach-O, i00
md5 `07616e0d…`; file offset = address - 0x100000000). The tool runs the
iOS tools' parts in process (`c.patch`, so each part's "original or ours"
check applies) on a copy and writes OUT only when all parts are written.

| Part | Tool, part | Bytes |
|---|---|---|
| cc | `rr3_ios_cc_local.py` `sync` v2 | the host in place of `%04u-%s%s.cloudcell.com` (0x102745edf, 23 + NUL) and `connect-sandbox.cloudcell.com` (0x102745eb2), `mov w4, #PORT` at 0x10170baf4, 0x10170e118, 0x1016e329c |
| https | `rr3_ios_cc_local.py` `https` | 0x1016e2844..0x1016e284c, 3 words (ios-patch-details section 74) |
| trust | `rr3_ios_cc_trust.py` | 0x10172ed40 `b 0x1002e8af4`; 0x1002e8af4: 380 bytes of code, the host (64 bytes), the CA count and up to 4 SHA-256 (section 75); refused without `debug-menu` `nosales` |
| cdn | `rr3_ios_cc_local.py` `cdn` | the host at 0x102745e41 (25 + NUL, zero-padded) |
| fallback | `rr3_ios_cc_local.py` `fallback` | the host at 0x102571288, exactly 25 (`rr3…@` in front) |
| mp | `rr3_ios_omp.py` `host` | the 12 table pointers 0x102bf9ab0.. -> 0x1025e95f3, the host there (26 + NUL), `mov wN, #PORT` at 0x1009a625c, 0x1009a630c, 0x1009a8e10 |
| update | `rr3_ios_update_link.py` | cave 0x102b52000: `mov x10, #len` at +0xc, the URL at +0x30 (at most 207) |
| tile | `rr3_ios_prr_tile.py` | stub 0x100b4b00c: `mov x10, #len` at +4, the URL in the 28-byte slot at +36 (at most 27) |
| community | `rr3_ios_community.py` | see below (at most 47) |
| login | `rr3_ios_prr_login.py` | see below (at most 65) |
| rooms | `rr3_ios_omp_leaguecard.py` v7 | the 128-byte URL slot 0x101ae2f20 (at most 127) |

**Community `--site-url`.** The website stub (cave 0x102b52200 + 0x0c) is
`adr x9, url; mov x10, #len; b common`, the URL one of the strings packed
after the code (v1 at +0x1bd, v2 at +0x1d1), followed by the other links
and labels, so it can't grow in place. Another URL goes in the slot's free
tail 0x102b52510..0x102b52540 (after v2's 784 bytes; 48 bytes, its zero
included); the stub's words become `adr x9, 0x102b52510` (word
0x10001829, from v1's 0x30000d89 / v2's 0x30000e29; `rr3_url_slot.adr_x`)
and `mov x10, #len`, and the default URL's 26 bytes in the code are
zeroed. The common code builds a long std::string with capacity 0x80,
more than 47. With the default URL the tail stays zero and every byte is
as before.

**Login `--url-base`.** The login code (0x102b50c00) prints its URL with
`snprintf(sp+0xe8, 128, url_fmt, member, code)` and opens it only when the
result is 1..127 characters; `adr x2, url_fmt` is at 0x102b50d28 (code
+0x128), the format at +0x1b2, the browser title right after it. Another
base's format (`BASE/prr/login?v=1&m=%u&c=%s`) goes in the slot's free
tail 0x102b50f04..0x102b51000 (after v3's 256 bytes; 252 bytes); the adr
points there (word 0x10000ee2, was 0x50000442) and the default format's 55 bytes in the code are zeroed (the
title doesn't move). Limit: BASE + `/prr/login?v=1&m=` (17) + the member
id (at most 10 digits) + `&c=` (3) + the code (32 hex) <= 127, so BASE is
at most 65 characters. `check_base` refuses what Android's does (`%`, `{`,
`}`, `?`, `#`, a trailing `/`).

**`patches` entries.** A custom URL adds ` url=URL` after the version, as
Android's #1358: `prr-tile@v1 url=…`, `community@v2 url=…` (v1:
`community url=…`), `prr-login@v4 url=…`, `update-link@v1 url=…` (was
`update-link@v1=URL`; `rr3_ios_common.contents` passes a detail starting
with a space as it is). `omp-leaguecard@v7` stays without the URL, as
Android's. The default entries are unchanged.

**Validation.** Every iOS URL option checks with
`tools/rr3_url_slot.check_url` (http(s), a host, printable ASCII, the
slot's limit); `rr3_ios_update_link.py` still refuses `;`. Since #1372
Android's `rr3_omp_leaguecard.py --rooms-url` (and so `rr3_repoint.py`
part rooms) checks with it too: `https:///rooms` and
`https://u@:8443/rooms` were accepted before. `bare_host` takes empty
brackets as no host (`https://[]/`), and an unclosed `[` too.

**CA pin = sync host (v1.1, #1372).** `check_pin(d, todo)` runs first in
`apply`, before anything is written. It does nothing unless the run has
part cc, trust or https. The sync host and port are `--cc-host` and
`--cc-port` when cc runs, else the file's (`rr3_ios_cc_local.py` part
`sync` state, `[@v2=]host:port`); https is on when part https runs or is
in the file. With https on and the port not 80: no sync host in the file
(sync not patched, cc not run) is refused ("add part cc"); no pin (trust
not run, `cc-trust` not patched) is refused ("add part trust and --ca");
a pinned host (`--cc-host` when trust runs, else the file's `cc-trust`
host) other than the sync host is refused ("the CA is pinned for …").
v1.0 checked only https without trust, and only against a new
`--cc-host`, so on i09-style files `--parts cc --cc-host NEW` (https and
trust already in) and `--parts trust --cc-host OTHER` passed and gave a
file whose every sync fails TLS. `plan` refuses `--cc-host` with part
https and neither cc nor trust (v1.0 ignored it). With port 80 (plain
http) nothing is checked.

**Tests.** `ios/tools/tests/rr3_ios_prr_tile_test.py`,
`rr3_ios_community_test.py`, `rr3_ios_prr_login_test.py`,
`rr3_ios_update_link_test.py`, `rr3_ios_omp_leaguecard_test.py` pin the
default output's sha256 (on the synthetic file of every iOS tool), write
a URL at the limit and refuse one over it; the tile, community and login
URLs at the limit run in the emulator on i00's code (the login one prints
a 127-character URL). `rr3_ios_repoint_test.py`: a full repoint with
example.org hosts, `--parts`, every refusal, and (when the private
`game/ios/RealRacing3-i09-alpha.gz` is there) a repoint of i09 that
changes only the parts' sites. #1372 adds `pin_matches_sync` (cc alone,
trust alone, https on a wrong pin, https on an unrepointed sync and
`--cc-host` with https alone refused; cc + trust, trust for the file's own
host, the same host, port 80 pass) and `https://[]/` refusals.

## 7. Untested

- In game: any host or URL other than ours (Android and iOS).
- iOS: plain http in the in-game browser (login, ROOMS); the executable
  re-signed with another certificate.
- A 25-character CDN name padded with `user@`: works for PRR's own host;
  any HTTPS server should ignore the user part, not checked with others.
