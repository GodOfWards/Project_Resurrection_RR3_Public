# Car index (detailed)

How `tables/car-index.csv` is built and how names are derived. Summary:
[car-index.md](../car-index.md).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

## Source file

`vehicles/data/cardesc.list.nct` from the game data. Decrypt it with
`tools/rr3_nct.py` (see [game-data-details.md](game-data-details.md)). The
decrypted file is just a list of car description file names, each stored as
u32 LE length + `<id>_<year>_<make>_<model>.bin`, for example
`114_2000_nissan_silvia_(s15).bin`. It has no display names and no
Road/Motorsport category.

## How `tools/rr3_car_index.py` builds each row

1. Find every `<digits>_<4-digit year>_<...>.bin` name in the file.
2. `car_id` = the leading number; this is `m_carDescId` in the save. The 540
   ids are the same 540 as the save's garage slots.
3. Split the rest into year, make and model. Multi-word makes are matched
   first (`alfa_romeo` → Alfa Romeo, `aston_martin`, `formula_1`,
   `formula_e`, `automobili_pininfarina`, ...); otherwise the first word is
   the make.
4. Model words: known abbreviations upper-cased (`gt`, `rs`, `amg`, `gt-r`,
   ...), words with digits upper-cased (`m40i` and a few others kept as
   written), short joining words lower-case (`with`, `de`, `of`, ...),
   everything else capitalised. Brackets are kept: `(s15)` → `(S15)`.
5. Formula 1 cars are named by chassis only, so `team` is filled from the
   chassis prefix (longest match wins): `rb` Red Bull, `sf`/`f1-75` Ferrari,
   `w1`/`f1_w1` Mercedes, `mcl` McLaren, `amr` Aston Martin, `fw` Williams,
   `a5` Alpine, `r.s.` Renault, `str` Toro Rosso, `at` AlphaTauri, `vcarb` RB,
   `vf` Haas, `c3`/`c4` Alfa Romeo, `c44` Sauber, `rp` Racing Point; academy,
   esports, safety car and `valente` get none.
6. `name` = `year make model`, plus ` (team)` for F1.
7. Rows sorted by id; duplicate ids are an error.

## Columns

| Column | Example |
|---|---|
| `car_id` | `114` |
| `name` | `2000 Nissan Silvia (S15)` |
| `year`, `make`, `model` | `2000`, `Nissan`, `Silvia (S15)` |
| `team` | F1 only, e.g. `Red Bull` for `RB15` |
| `file` | `114_2000_nissan_silvia_(s15).bin` |

## Known limits

- Names come from file names, so spelling can differ from the game's own
  names (e.g. `Strabenversion`, as in the game data).
- No Road/Motorsport column; that split is in a file not found yet.

## Checked in game (2026-10-07)

2 = Chevrolet Cobalt SS, 8 = Nissan 370Z, 34 = Dodge Challenger R/T,
114 = Nissan Silvia S15.

## Commands

```sh
python3 tools/rr3_nct.py cardesc.list.nct cardesc.list --lib develified-libRealRacing3.so
python3 tools/rr3_car_index.py cardesc.list tables/car-index.csv    # "wrote 540 cars"
python3 tools/rr3_cars.py find 2019 red bull                       # every word must match name or id
```

Added in PR #22.
