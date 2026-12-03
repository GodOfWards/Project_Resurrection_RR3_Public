# Vinyl (decal layer) limit in the livery editor

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #601. Static analysis of the develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`), 2026-11-10. **Nothing tested in game.**
Patch: `tools/rr3_vinyl_limit.py` ([docs/vinyl-limit.md](../docs/vinyl-limit.md)).

## 1. Where the limit lives

- Game text: `GAMETEXT_OUT_OF_LAYERS_TITLE` "LAYERS LIMIT REACHED",
  `GAMETEXT_OUT_OF_LAYERS_MSG` "You've reached the maximum number of vinyl
  layers…" (no number in either). `GAMETEXT_CUSTOMISATION_DECALS_COUNT`
  "%d VINYLS" is the size of a vinyl **pack** in the shop (0xd7b5c8), not the
  per-car limit.
- The three uses of the popup texts (0xd84908, 0xd866b8, 0xd87158) are each
  reached by one `b.hs` (0xd84828, 0xd86388, 0xd86d00) after the same test:

      ldr  x8, [x19, #0x5a0]        ; screen: vinyl vector end
      ldr  x9, [x19, #0x598]        ;          begin
      adrp x10, 0x1f71000
      ldr  x10, [x10, #0x668]       ; GOT 0x1f71668 -> 0x4c66a0
      ldr  w10, [x10]               ; limit
      ... (end - begin) / 52 ...    ; mul by 0x4ec4ec4ec4ec4ec5 after asr 2
      cmp  x8, x10
      b.hs <limit popup>

- GOT 0x1f71668 is filled by one `R_AARCH64_RELATIVE` with addend
  **0x4c66a0**, in `.rodata` (read-only, first LOAD segment: file offset =
  address). The int32 there is **50**. No `adrp`+`add`/`ldr` in `.text` reaches
  0x4c66a0 directly, and no other relocation points at it. It is not in game
  data and the server doesn't send it.

## 2. Every reader of GOT 0x1f71668

| Address | What |
|---|---|
| 0xd847fc, 0xd8634c, 0xd86cd4 | `CustomiseDecalsScreen` add-vinyl paths (§1) |
| 0xd83d58 | counter text: `to_string(count)` + "/" (0x39e874) + `to_string(limit)` |
| 0xd82570 | layer bar: makes `limit` slot widgets (`GUI_LAYER_ITEM`, `new(0x2e0)` + children), pushed to the vector at `screen+0x568`; slot height = bar height × 0.05, so the bar already scrolls with 50 |
| 0xe3c808 | debug Customisation › Add Decals Current Car: fills `limit` vinyls (`new(limit × 52)`) |
| 0xe3d03c, 0xe3d1d8, 0xe3d39c | debug Opponents Max Decals (ON/OFF): opponents' cars get up to `limit` vinyls |

All compares are 32- or 64-bit (`cmp x8, x10`, `cmp w28, w23`, `csel`); no
byte or half-word field holds the limit or a vinyl index.

## 3. What else depends on the vinyl count

**Save (`character.2.dat`): variable size.** `m_decalData.m_vDecals` is
saved as `nDecalsCount` (0x3ed86b) + one record per vinyl. The record writer
(0xc9d7b0) writes 14 fields: `nId`, `colour`, `fPitch`, `fYaw`, `fZoom`,
`fScale`, `fAngle`, `vOffset.x/y/z`, `nPaintMode`, `bMirror`, `bCarColour`,
`bCanChangeColor` (52 B in memory). The loader 0xc9d458 reads the count,
resizes the vector to it (0xc9e148 grows, or the end is cut to the count) and
reads that many records. **No clamp to the limit.** Size on disk per vinyl:
not measured; about 100–150 B estimated from the record shape (14 keyed
values).

**Older build reading a car with more vinyls than its limit.**
- The loader keeps them all; the baker draws them all.
- The layer bar has only `limit` slots. Its refresh loops (0xd83ae4,
  0xd87d5c) walk the slots and map slot *i* to vinyl `count - 1 - i`, with
  both bounds checked (`cmp w28, count; b.ge` and `tbnz w28, #31`). So the
  bar shows the newest `limit` vinyls, the rest stay on the car but out of
  the bar.
- Add: refused (`count >= limit`). Delete: works.
- No out-of-bounds index found (not run).

**Rendering.** `CarLiveryBaker` (`src/CarLiveryBaker.cpp`) draws each vinyl
at once into the livery render target (0xc82d28: texture fetch 0xc82fb0,
then the renderer's draw calls through vtable +0x3c8/+0x3d0/+0x400). The race
uses the baked texture, so **race cost doesn't depend on the vinyl count**.
An editor re-bake costs one quad per vinyl (whether it re-bakes every frame
while a vinyl is dragged is not traced).

**Decal texture cache: 50.** 0xc82fb0 keeps decal textures in a map keyed by
decal image id (`[decal]+0`) with an LRU list; at `size == 50` (`cmp x8,
#0x32` at 0xc83090) the oldest is recycled (0xc840d4) or released (0x11d0078)
and a new texture loaded. Each draw happens right after its fetch, so a car
with more than 50 **different** images re-loads textures during a re-bake:
slower, not wrong. Not changed by the patch. Another `mov w1, #0x32` at
0xc7f4e4 is a setting of a GUI/render object in the baker's setup, not a
count.

**Online.** Other players' liveries come only with:
- the ghost reply 10476, field 8 (owner's car customisation, saved under
  `customisation/tt_replay…`; [leaderboard-ghosts.md](leaderboard-ghosts.md));
- the OMP StartMatch 10626 reply, field 9 (files under `/customisation/omp/`;
  [online-multiplayer.md](online-multiplayer.md); "FinishedMatch" before
  2026-11-23 was wrong, see [omp-liveries.md](omp-liveries.md)).

`rr3_cc_server.py` and `rr3_mp_server.py` send none (empty block, n = 0),
so no livery reaches another phone today (the phones do upload them with
10545, which CC doesn't answer: [omp-liveries.md](omp-liveries.md), #1027). `RemoteGarage|Approve/Ban Livery` and
`Get Reported Liveries` are EA debug entries for a moderation service we
don't run.

**Cloud save.** `--cloud-save` accepts up to 9 MB; the reference save is
4.45 MB. At the estimate above, 300 vinyls are about 30–45 KB per car.

## 4. Open (needs a test in game)

- Editor open time and memory with 300 slot widgets on a low-end phone.
- Layer bar scrolls to every slot; drag-to-delete on a high slot.
- Re-bake time with 300 vinyls (lag while dragging).
- Bytes per vinyl in the save (compare sizes before and after).
- An older build opening a car with more than 50 vinyls (bounds checks seen,
  not run).
