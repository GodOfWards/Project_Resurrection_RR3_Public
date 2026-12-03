# Debug menu › Customisation › Lock All wipes event liveries (research)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #1068. Player report (2026-11-24): a tap on **Customisation › Lock All** in the
public (limited) debug menu removed their event liveries (Ferrari 488 GT3
eSports, BMW Z4 M40i 11th Anniversary, ...). **Customisation › Unlock All**
gave back only the standard paints.

Read from the develified lib (md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`,
static disassembly) and the saves in `saves/` with the parser in
`tools/rr3_events.py`. **Nothing here is tested in game.**

## 1. Lock All (entry 240, handler `0xa709b0`)

```
a709b8  x8 = [[GOT 0x1f6d5d8]]           ; game object
a709c4  x0 = x8 + 0x478                  ; character
a709c8  bl 0x152d9d4                     ; x0 += 0x5d8 -> garage
a709d0  b  0x153fff0                     ; clear every customisation list
```

`0x153fff0` empties these garage members (vectors: end = begin; trees:
destroyed and reset):

| Garage offset | Save object (serializer `0x1543c80..`) | What |
|---|---|---|
| `+0x178..+0x1d8` (5 vectors) | `m_customisationUnlocks` (`+0x170`) | unlocked wheels, tyres, suspensions, paints, decal packs |
| `+0x2a0..+0x300` (5 vectors) | `m_customisationVisibilityUnlocks` (`+0x298`) | wheels, tyres, suspensions, paints, decals |
| **`+0x310` (vector of 0x18-byte `std::string`)** | **`m_customisationVisibilityUnlocks.m_vLiveries`** (`+0x298 + 0x78`, save code `0x1547380`) | **livery names, e.g. `05_2018_ferrari_488_gt3.livery`** |
| `+0xd8..+0x138` (5 vectors) | `m_universalCustomisationInventory` (`+0xc8`) | e.g. universal wheels 22–30 |
| `+0x8`, `+0x20`, `+0x38`, `+0x50`, `+0x68` (5 trees) | not traced | |
| `+0xb0` (via `0x154e0dc`, 0x40-byte elements) | not traced | |

So Lock All does not only set "locked" flags: it deletes the lists,
the livery list included.

## 2. Unlock All (entry 239, handler `0xa672f4`)

It walks five lists of the customisation catalog `[[GOT 0x1f6d678]]`
(counts at `+0x20`, `+0x40`, `+0xa0`, `+0x60`, `+0x90`; getters
`0xc5d4b0`, `0xc5d4d4`, `0xc5d564`, `0xc5d4f8`, `0xc5d51c`) and adds each
item id to `m_customisationUnlocks` (`0x1548ec0` appends to garage
`+0x178` if not there; `0x1548fec`, `0x1549118`, `0x1549244`, `0x1549370`
for the others). It never touches `m_customisationVisibilityUnlocks`, so
**the livery list stays empty**. That matches the report.

## 3. Where event liveries come from

Reward extra `customisation_livery:<car id>:<file>.livery` (parser
`0xca8ba8`, string `0x3cb106`). In `events.dat` only TTC records carry it
(`analysis/lts-schedule.csv`, column `reward_extra`). The two named in
the report:

| TTC (EA dates) | Reward |
|---|---|
| `SERIES_TITLE_FERRARI_ESPORTS_TTC_980` (2021-10-23 – 11-12, round `2021_ROUND_3`) | `customisation_livery:321:05_2018_ferrari_488_gt3.livery` |
| `SERIES_TITLE_TTC_RR3_11TH_BIRTHDAY_CELEBRATION` (2024-03-26 – 04-08, round `2023_ROUND_05`) | `customisation_livery:565:02_2019_bmw_z4_m40i.livery` |

The 16 TTC livery rewards are listed in `lts-schedule.csv`. Other
liveries (NASCAR, Formula E, V8 Supercars, F1 Academy, ...) come from
elsewhere (not traced); the community "everything completed" save
(`saves/community/`) has **180** names in `m_vLiveries`, both of the above
among them.

**Replaying the TTC is no fix for now:** with `rr3_wtt.py` v2 the shift
puts these two TTCs years away (2027-09 and 2030-02 with the Seasons
shift of 2141 days, later with the plain one), and whether TTC works on
our server is still open (`docs/limited-time-series.md`).

## 4. The names are most likely still in the save

The loader (`0x15473d8..0x1547448`) reads `m_vLiveriesSize` and then
that many strings from the `m_vLiveries` object. The save keeps old
slots that a later, smaller save no longer writes
(`analysis/character.2.dat.md`, "persistent key store"). Lock All only
shrinks the vector, so the next save writes size 0 and leaves the old
names behind as stale slots.

Tom's reference save is already in exactly that state:
`m_vLiveriesSize` = 1 (small int, value + 1: 0 live), and the
`m_vLiveries` object still holds all 180 names copied from the community
save.

**Restore = raise `m_vLiveriesSize` to the number of slots in the
object.** A dry run on a scratch copy of `saves/reference/character.2.dat`
(size → 180 as a LEB128 int, header size and checksum fixed) parses back
with 180 live names. Not loaded in game.

Caveats:
- It gives back every slot present: for a player whose save started from
  the community save, that is all 180, not only the ones they earned.
- Slot 1 is an empty string `''` in the community save. It was live there,
  so the game loaded it then; harmless as far as known.
- The universal inventory (e.g. wheels 22–30) is cleared too, and Unlock
  All does not refill it. The same size trick should work for
  `m_universalCustomisationInventory.*Size`.
- The game may sync customisation with the server (`nLastCustomisationSync`,
  `Force Upload`); whether a server copy overwrites the restored list is
  not traced.
- A save edit needs a backup first, as always.

## 5. Open

- In-game test of the restore on a save that hit Lock All.
- What the trees at garage `+0x8..+0x68` and the `+0xb0` list hold.
- Whether Lock All should stay in the limited menu (design question; it
  is a one-tap loss like Remove Car).
