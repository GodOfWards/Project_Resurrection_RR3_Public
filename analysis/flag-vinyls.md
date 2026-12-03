# Flag vinyls in the livery editor: where they live, how to add more

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #958.

**Sources:**
- static analysis of the develified lib (md5
  `0e8cc145c5a8b5d9e8ee9a4cb9483793`), 2026-11-19;
- the decal data files from Tom's phone (Mali data, 2026-11-22, now in
  `game/vehicles/`, see `game/README.md`);
- `game/fonts/r3_decals.ttf`;
- the decrypted game text.

**Nothing tested in game.**

Related:
- [vinyl-limit.md](vinyl-limit.md): per-car limit, save record, baker,
  texture cache;
- [asset-download.md](asset-download.md): asset update, GPU variants;
- [splash-screen.md](splash-screen.md): `r3_decals.ttf`.

## Short answer

**Where they live:**
- **Catalogue:** `vehicles/data/custom.decals.nct`, a data file. It holds
  229 vinyls (version 11) and the lib has no fixed count. Packs are in
  `custom.decalpacks.nct` (18 packs).
- **Flags pack:** pack id 13. **27 records** (ids 154–181), each an image
  `vehicles/decals/flags/flag_<country>.pvr`, which the game resolves to
  the phone's GPU variant.

**Hidden and unused flags:**
- **Russia** (id 170) is the only vinyl with field `i3` = 1. It also has
  `i2` = 1. **Hidden in game:** Tom's screenshots of the Flags tab
  (2026-11-23) show 26 flags in id order, and Russia is missing between
  Netherlands and South Africa.
- **Colombia** has images in all four GPU formats in the asset list and on
  the phone, but **no record**.
- **Id 176** (between Switzerland 175 and Turkey 177) is unused.
- So the editor shows **26 flags** today. Two more exist in the data
  (Russia hidden, Colombia without a record).

**Decided (Tom, 2026-11-23): no country flag is hidden.** Our catalogue
gives Russia `i3` = 0, and every new flag is visible.

**Adding flags needs no build:**
- add records to `custom.decals.nct`;
- add one image set per flag;
- add the new paths to `asset_list_vehicle_decals.txt`;
- send all of it with CC's asset update.

The lib needs no change. Vinyl names aren't in the game text (no
`VINYL_NAME` key exists), so no text change either.

**Unknown ids are safe (static):**
- every lookup handles a missing id, and the baker skips that vinyl;
- a phone without our files shows the car without that flag and keeps it
  in the save;
- other players and the site see no liveries today.

## 1. The catalogue

`CarDataManager::loadCustomisationDescs` (0xc5954c) is called from
0xc58c30 with `vehicles/data/` (0x3e5371; callers 0x10b0680, 0x10b1d9c).
For vinyls it reads three `.nct` files (RC4, `tools/rr3_nct.py`):

| File | Read at | Holds |
|---|---|---|
| `custom.decals.nct` | 0xc59c40, record reader 0xc980f4 | 229 vinyls |
| `custom.decalpacks.nct` | 0xc5a038, reader 0xc60600 / 0xc99424 | 18 packs |
| `custom.colours.nct` | 0xc59e58 | colour list |

The decal array is `new[count]` with 0xa0 bytes per entry (0xc59cd4). Its
address and count are kept at manager `+0x78` and `+0x70`. **No fixed
number of decals in the lib.**

**`custom.decals.nct` (version 11), worked out from the file and checked
against the reader.** Every record parses and the parse ends exactly at
byte 34,065. `str` = u32 length + bytes.

    u32 version (11)
    u32 count   (229)
    count × {
      u32 id
      str pack     text key of the pack, e.g. GAMETEXT_CUSTOMISATION_DECALS_FLAGS_NAME
      str name     GAMETEXT_CUSTOMISATION_VINYL_NAME_<X> (no such key in the game text)
      str glyph    "0x0029", "!" … for font vinyls; empty for images
      str image    "vehicles/decals/flags/flag_usa.pvr"; empty for font vinyls
      u32 packId   pack id (13 = Flags)
      u32 i2       1 on the 14 Porsche/Hyundai logos and Russia
      u32 i3       1 on Russia only
      str cars     comma list of car ids the vinyl is limited to; "0" = any car
                   (Cayman pack "172", Hyundai logo "143")
      u32 i4       0/1 (1 on flags, sponsors and 82 font vinyls)
      u32 i5       0/1 (1 on most font vinyls and gradients; 0 on flags, sponsors, pride)
      u8[4] dates  day, month from / day, month to:
                   1,1,1,1 = always; Christmas 1 Dec–31 Dec;
                   Halloween 15 Oct–3 Nov; St Patrick's 10–25 Mar; Pride 1,6,1,1
    }

Meaning of `i2`, `i3`, `i4`, `i5`: inferred from which records carry them.
`cars` and `dates` are inferred from the values (Cayman GT4 = car 172).

**Ids:**
- used: 1–274, max 274;
- free inside that range: 13–16, 23–28, 31, 112–115, 122–123, 126–128,
  131–136, 138, 176, 182, 195–201, 261–269;
- new ids should start at **1000**, to stay clear of any id EA might have
  used.

**`custom.decalpacks.nct` (version 4, 18 packs):** u32 id, str text key,
7 × u32, str reward-card image. Flags pack: `13,
GAMETEXT_CUSTOMISATION_DECALS_FLAGS, 0, 0, 9, 36, 1, 80, 40, ""`. The
seven numbers are probably order, level and prices (not traced). Packs
hold **no list of vinyls**: a vinyl names its pack (`packId`).

## 2. Two kinds of vinyl

The baker's fetch (0xc82fb0) asks 0xc98760: is the halfword at `+0x50`
not −1? That field is set from the glyph string.

- **Font vinyls** (187 records, glyph set): a code point in
  `r3_decals.ttf` (187 non-empty glyphs), drawn as vector art. One
  colour, can be recoloured.
- **Image vinyls** (42 records): `image` is loaded through the texture
  manager (0xc830e4, 0x11cf598):
  - 28 flags (27 + the sponsor "Flag Racing");
  - 8 sponsors;
  - 3 gradients;
  - 4 pride.

**Image format.** A path ends in `.pvr`, and the texture manager picks the
file for the phone's GPU from the format table (0x1ebf3a0,
[asset-download.md](asset-download.md) §9.2):
- flags and sponsors have all four compressed variants in
  `asset_list_vehicle_decals.txt`: `.etc.dds.z`, `.atc.dds.z`,
  `.dxt.dds.z`, `.ptc.pvr.z`;
- the gradients have **only** `.rgb.pvr.z` (uncompressed, "always kept")
  and the same `.pvr` path style. So a path whose only variant is
  `.rgb.pvr.z` works on every GPU (inferred from EA's data, not tested).

**The flag files are not GPU-compressed** (Tom's phone, 2026-11-23:
`flag_usa.etc.dds.z`, `flag_colombia.etc.dds.z`):
- the `.z` wrapper is a u32 unpacked size followed by a zlib stream;
- inside is a plain DDS: 512×512, 10 mips, pixel format RGB + alpha,
  16 bits, masks `f000/0f00/00f0/000f` (**RGBA4444, uncompressed**),
  699,178 bytes;
- only the name says `.etc`. The game's DDS loader accepts plain RGBA
  ([liveries.md](../docs/liveries.md)).

So a new flag is **one PNG turned into RGBA4444 with mips**, written in
that header. The same bytes can probably go under all four names
(`.etc/.atc/.dxt/.ptc`). Not tested, and EA's four variants have
different sizes, so one other variant gets checked first.

The gradient (`decal_gradient_01.rgb.pvr.z`) is an old-style PVR v2,
512×512, I8 grey with mips. It isn't needed for flags.

On disk the flags are small (1–41 KB zipped): flat colours compress
well.

Image vinyls go through the baker's 50-texture cache
([vinyl-limit.md](vinyl-limit.md) §3). More than 50 different images on
one car means re-loads: slower, not wrong.

## 3. Extra `*.decals.nct` files can't add vinyls

0xc5902c registers handlers for files ending `.decals.nct`,
`.decalpacks.nct` and `.colours.nct`. The decal handler (0xc5fea0) looks
up each id in the catalogue (0xc5ff84..0xc5ffa0):
- found: it re-reads that record over the entry;
- not found: it reads the record into a scratch entry and drops it.

So new flags go into `custom.decals.nct` itself, with the count raised.

## 4. Unknown ids: old builds, other phones

`getDecalDesc(id)` (0xc5cc7c) returns null for an unknown id. All 39
callers check for null, directly or in the callee:
- the baker (0xc82d88);
- the editor (0xd7b8e8..0xd8c2a8);
- 0xcbd7e4 and 0x154d14c.

The baker skips that vinyl (0xc82d8c → 0xc82f80). The save keeps `nId`
and placement only, and the loader doesn't check ids
([vinyl-limit.md](vinyl-limit.md) §3). So, from the code:
- **a phone without our catalogue** (no update, iPhone): the car shows
  without that flag, and the save keeps it. The editor's layer slot for it
  is not traced;
- **other players and the site** see no liveries today: CC and MP send
  none.

## 5. The flags today

Pack 13 "FLAGS", `packId` 13, image `vehicles/decals/flags/flag_<x>.pvr`,
any car, always available:

| Id | Flag | Id | Flag | Id | Flag |
|---|---|---|---|---|---|
| 154 | Australia | 163 | Hong Kong | 172 | South Korea |
| 155 | Austria | 164 | India | 173 | Spain |
| 156 | Belgium | 165 | Indonesia | 174 | Sweden |
| 157 | Brazil | 166 | Italy | 175 | Switzerland |
| 158 | Canada | 167 | Japan | 177 | Turkey |
| 159 | China | 168 | Mexico | 178 | UK (Union Jack) |
| 160 | Denmark | 169 | Netherlands | 179 | Ukraine |
| 161 | France | 170 | **Russia** (`i2`=1, `i3`=1: hidden in game) | 180 | USA |
| 162 | Germany | 171 | South Africa | 181 | Romania |

Not offered: **Colombia**. Images in all four formats are in the asset
list and on the phone (`flag_colombia.*`), but there's no record. Id 176
is free. EA probably removed the record but kept the files.

Elsewhere: the Love Wins pack has 4 pride images (ids 271–274), shown
1 Jun–1 Jan. The sponsor "Flag Racing" (73) is a logo, not a country.

## 6. Ways to add flags

| Option | What | Effort | Risk | Reach |
|---|---|---|---|---|
| **(c) reuse** | add Colombia's record (id 176, copy of a flag record); show Russia (`i3` = 0, Tom's decision) | small: re-encode `custom.decals.nct` | low | Android phones that take CC's update; no build |
| **(a) data only** | new records (ids from 1000), image sets, and the paths added to `asset_list_vehicle_decals.txt`, all via the asset update | medium: a tool to decode and encode the catalogue, plus PNG to RGBA4444 DDS (§2) | low: no lib change; unknown ids are skipped (§4) | same; no build |
| (b) lib change | nothing needs one: the count comes from the file, ids are 32-bit, lookups are bounded | — | — | — |

**Recommendation:** (c) first, as the smallest test: one record, existing
images, and it shows the catalogue can be replaced. Then (a) with Tom's
list.

**Limits:**
- catalogue size: none in the lib;
- per car: 50 vinyls, or 300 with `rr3_vinyl_limit.py`. Per car, not
  per catalogue;
- texture cache: 50 images;
- image size: EA's flags are small (1–41 KB as ETC1).

**Untested assumptions:**
- `i3` = 0 is enough to show Russia again. `i2` is shared with the
  Porsche and Hyundai logos, so it is probably not the hide setting;
- the same RGBA4444 bytes work under all four GPU names;
- the asset update can deliver `custom.decals.nct` and a changed
  `asset_list_vehicle_decals.txt`. That list lives in `files/apk/res/`, and
  an update copy in `.depot/` wins for startup-list files (§13 of
  asset-download.md), but this list is not tested;
- the asset update can **add** new image paths once the changed list
  names them;
- the meaning of `i2`, `i4`, `i5` and the pack numbers.

## 7. What's missing

Today's 27 cover the big F1 and WEC countries except these. Candidates by
RR3 audience and motorsport:

- **Americas:** Argentina, Chile, Peru, Uruguay, Venezuela, Ecuador,
  Puerto Rico, Colombia (images exist, §5)
- **Europe:** Portugal, Poland, Czechia, Hungary, Finland, Norway,
  Ireland, Greece, Croatia, Serbia, Slovakia, Slovenia, Bulgaria, Estonia,
  Latvia, Lithuania, Luxembourg, Monaco, Iceland; England, Scotland, Wales
  (UK parts)
- **Asia and Oceania:** New Zealand, Philippines, Thailand, Malaysia,
  Singapore, Vietnam, Pakistan, Bangladesh, Kazakhstan
- **Middle East and Africa:** Saudi Arabia, UAE, Qatar, Bahrain,
  Azerbaijan, Egypt, Morocco, Nigeria, Kenya
- **Racing flags** (not countries): chequered, green, yellow, blue, red,
  white. These are simple shapes and could also be font vinyls.

Tom picks the list. Each new flag is one record plus one image set.

## 8. Legal and naming

**Generally fine:**
- national flags of UN member states;
- regional and city flags without protected emblems;
- pride flags (already in the game).

**Use with care:**
- flags with state arms protected by law (Mexico's is already in EA's
  set): prefer the civil version without arms where one exists;
- disputed or partly recognised states (Taiwan, Kosovo, Palestine,
  Western Sahara, Northern Cyprus): political, Tom's call. Russia was
  hidden by EA (§5). Tom: no country flag is hidden, so we show it;
- international organisations: the EU, UN and NATO have emblem rules, and
  the Red Cross and Red Crescent are protected by law. Leave out unless
  Tom asks.

**Leave out:**
- Olympic rings, sports-body and brand marks (trademarks);
- hate or extremist flags.

**Naming:**
- EA's style: `flag_<english_name>` (`flag_south_korea`) and
  `GAMETEXT_CUSTOMISATION_VINYL_NAME_FLAG_<NAME>`; we keep it;
- images from a source with a free licence (most national flag drawings
  on Wikimedia Commons are public domain), with the source recorded per
  flag, following #931 ([third-party-assets.md](third-party-assets.md)).

**Already changed by us:** `rr3_splash.py` replaces font glyph U+00FC
(the Black Lives Matter vinyl) with the PRR logo when the decal part is
used. Open in #462.
