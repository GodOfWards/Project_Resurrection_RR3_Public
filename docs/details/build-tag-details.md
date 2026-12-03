# Build tag in game: details (issue #202)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [build-tag.md](../build-tag.md). Research:
builds-details.md, "Update 2026-10-27". Static
analysis of the develified lib (md5 `0e8cc145...`); confirmed in game from
b43 on (b48, b50: Settings shows the tag, the server logs it; #202 closed).

## Where `[a527]` comes from

- The version line `Real Racing 3 14.0.1 [a527]` is built once by
  0x12c1af8: app name + " " + app version (both from Java) + " " + the
  bracket from 0x12c1b9c.
- 0x12c1b9c zeroes a 128-byte buffer at `x29-0x90` and calls
  **0x12c2008** (`GetBuildNoFromFile`, `bl` at 0x12c1be0) with `x1` = that
  buffer. If `strnlen(buffer, 128)` (0x1e185c0) is not 0, it prints
  `"[%s]"` (0x4393a1) with it; otherwise it makes a number from a file's
  date.
- 0x12c2008 reads `hbn` (string 0x3992a1) with `LoadReadOnlyMappedFile`
  (0x12a48f8), copies at most 127 bytes into the buffer with `memcpy` and
  ends it with a 0. On the phone the file is
  `files/apk/res/hbn` and holds `a527`. The game rewrites it from its
  packed data at every start, so editing the file does nothing (Tom,
  2026-10-27).
- **Callers of 0x12c2008** (scan of every `b`/`bl` in `.text`): only
  0x12c1be0 (the bracket above) and **0x12c1e6c**, in 0x12c1e2c, the
  bracket for subsync 68 (0x12c1d24: `RealRacing3/14.0.1 [a527]`, sent to
  the Cloudcell server). Both pass a zeroed 128-byte buffer in `x1` and
  read it back the same way. So one patch in 0x12c2008 changes Settings,
  the other users of the line (OMP master server request, logs) and the
  server copy.
- 0x1e17c00 is the `memcpy` PLT stub (`R_AARCH64_JUMP_SLOT memcpy` at
  0x1f7e910); 0x12c2008 already calls it at 0x12c2078.

## Change (`rr3_build_tag.py`, version 1)

The first 144 bytes of 0x12c2008 (0x12c2008..0x12c2098) are rewritten:

| Address | Develified | New |
|---|---|---|
| 0x12c2008 | `ff 83 01 d1` `sub sp, sp, #0x60` | `e0 03 01 aa` `mov x0, x1` |
| 0x12c200c | `fd 7b 03 a9` `stp x29, x30, [sp, #0x30]` | `61 00 00 10` `adr x1, 0x12c2018` |
| 0x12c2010 | `f5 23 00 f9` `str x21, [sp, #0x40]` | `02 10 80 d2` `mov x2, #0x80` |
| 0x12c2014 | `f4 4f 05 a9` `stp x20, x19, [sp, #0x50]` | `fb 56 2d 14` `b 0x1e17c00` (`memcpy`, tail call) |
| 0x12c2018..0x12c2098 | rest of the function | the tag (1-127 characters), padded with 0 bytes to 128 |

`memcpy(buffer, tag, 128)` returns straight to the caller (the link
register is untouched), so the caller finds the tag and a 0 in its buffer,
exactly as after reading `hbn`. Nothing branches into
0x12c2018..0x12c211c from outside the function, so the old body is dead.
The tag is never empty, so the date fallback never runs. No code cave is
used (`REQUIRES`: none). `rr3_patch_sites.py find 0x12c2008 0x12c2098`:
free.

The tag is printable ASCII without `;` (the `patches` column uses `;`).
`contents()` gives `build-tag=PRR b43-alpha` for `rr3_build.py patches`.
`check` also refuses a tag field without its 0 bytes after the text.
`--restore` writes the develified 144 bytes back (they are in the tool).

Check: `tools/tests/rr3_build_tag_test.py` (unicorn): runs the new
0x12c2008 with a 128-byte buffer and checks the `memcpy` call
(x0 = buffer, x1 = 0x12c2018, x2 = 128), the return to the caller and the
buffer; also re-tagging, refused tags and `--restore`.

## Decided (issue #202, Tom 2026-10-27)

- Keep `14.0.1`; our tag goes in the bracket: `[PRR bNN-CHANNEL]`.
- Channels: `alpha` (dev team only), `beta` (open testing), `stable`
  (final release: confirmed in game, no open bug issue against it), and
  `support` (selected players receiving a support build).
- The number is the build's own: a new channel is a new library and a new
  build (b43-alpha, then b44-beta).
- No `MAJOR.MINOR.PATCH` version in the tag, and no new versions
  ([builds.md](../builds.md)).

## Untested assumptions

Written before b43 was built. The first two held in game (Settings shows
the tag; the server sees it in subsync 68 and, since CC v5.28, in the
User-Agent); nothing else has complained about `hbn` in b43–b50.

- Settings shows the line from 0x12c1af8 (which caller draws Settings is
  not traced).
- The server copy (subsync 68) shows the tag too.
- Nothing else reads `hbn` or expects the game's own build number (for
  example an asset or save check); only 0x12c2008 opens it.

Summary: [build-tag.md](../build-tag.md).
