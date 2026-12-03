# Weekly Time Trial cars (research, 2026-11-03)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Design #191 (schedule planning: a pinned week must fit the real race's car
class). Table: [wtt-cars.csv](wtt-cars.csv), one row per WTT (384).
Real races: [docs/real-races.md](../docs/real-races.md).

## Where the cars are

In `events.dat` (develified game data, `game/data/events.dat.nct`, md5
`0a21c68a…`) every event belongs to a **tier** (layout:
[docs/details/game-data-details.md](../docs/details/game-data-details.md)).
The tier record has a list of `(u32, u8)` pairs after its tier id, series
id, two u32 and a bool; `tools/rr3_event_index.py` skipped it until now.
**The u32 is a car id** (`tables/car-index.csv`); every id in the 384 WTT
tiers is a known car. The u8 is 7 or 3 (442 and 741 times); in 380 of the
384 tiers the first car has 7 and the others 3. Meaning not traced
(inferred: 7 = the car shown on the card, 3 = also allowed).

Evidence that the list is the allowed cars: event 82870 (b42 test) lists
the 2020 Lotus Evija, 2022 Koenigsegg Jesko Absolut and 2021 Bugatti
Bolide, and Tom raced it in the Bolide. Not checked: whether the game
allows any other car (inferred no).

Most WTT tiers have 3 cars (360); others have 1, 2, 4, 5, 7 or 12. Each
WTT tier holds one event.

## Made with

```sh
python3 tools/rr3_nct.py game/data/events.dat.nct events.dat
```
then the tier reader of `tools/rr3_event_index.py` with the pair list kept
(snippet below), joined with `analysis/wtt-schedule.csv` by event id and
with `tables/car-index.csv` by car id.

```python
import csv, sys
sys.path.insert(0, "tools")
import rr3_event_index as X
def read_tier(r):
    t = {"name": r.str(), "name2": r.str()}; r.u32()
    t["id"], t["series"] = r.u32(), r.u32(); r.u32(); r.u32(); r.bool()
    t["pairs"] = [(r.u32(), r.u8()) for _ in range(r.u32())]
    r.str(); r.str(); r.str()
    t["events"] = [X.read_event(r) for _ in range(r.u32())]
    return t
X.read_tier = read_tier
start, tiers = X.find_tiers(open("events.dat", "rb").read())
```

## Candidates for the 2027 races

From the car lists (judged by name; a pinned week is decided in #191).
"None" means no WTT on that track has a fitting car.

| Race (2027) | Best WTT | Track | Cars |
|---|---|---|---|
| Rolex 24 at Daytona | 34434 (or 43016, 40706 GTE at night) | Daytona Road Course | Acura ARX-05, Cadillac DPi-V.R, Mazda RT24-P |
| Bathurst 12 Hour | 76408 (or 73101 Morning) | Bathurst | Ferrari 488 GT3, Porsche 911 RSR, BMW M8 GTE |
| Sebring 12 Hours | 83512 (or 84591 GT3) | Sebring Johnson Club Morning | Ford GT Le Mans, Ferrari 488 GTE EVO, 488 GTE |
| Australian GP (F1) | none with F1; 29247 = Supercars, the AGP support race | Melbourne | Nissan Altima, Ford Falcon FG X, Holden Commodore VF |
| Japanese GP (F1) | none with F1; 82871 = Formula E | Suzuka GP | 2017 Formula E cars |
| WEC Silverstone | 36163 | Silverstone GP | Porsche 919 Hybrid (2014, 2015, 2018 EVO) |
| DTM Red Bull Ring | 30986 | Red Bull Ring National Morning | BMW M4 DTM, Mercedes-AMG C63 DTM (+ Ariel Atom) |
| IMSA Laguna Seca | 33701 (or 43504, 59782; 30983 GTE) | Laguna Seca | Acura NSX GT3, Ferrari 488 GT3, BMW M6 GT3, Lamborghini Huracán GT3 |
| Texas 8 Hour (COTA) | 39018 (or 57147) | COTA GP | Lamborghini Huracán GT3, BMW M6 GT3, Ferrari 488 GT3, Acura NSX GT3 |
| WEC 6 Hours of Spa | 57149 (or 42483) | Spa | Nissan GT-R LM, Toyota TS040, Porsche 919 Hybrid |
| Indianapolis 500 | none with IndyCar; 33696 = NASCAR on the oval | Indianapolis Motor Speedway | Toyota Camry, Chevrolet Camaro ZL1, Ford Mustang NASCAR |
| Nürburgring 24h | 59780 (or 53719 GTE, 36164 DTM) | Nürburgring GP | Chevrolet C8.R, Porsche 911 RSR, Aston Martin Vantage GTE |
| **24 Hours of Le Mans** | **78216** | Le Mans Circuit Night | Oreca 07 LMP2, Acura ARX-06, BMW M Hybrid V8, Porsche 963, Ferrari 499P |
| Spa 24 Hours | 34432 | Spa | Mercedes SLS GT3, Porsche 911 GT2, Aston Martin V8 Vantage N430 |
| British GP (F1) | none with F1 | Silverstone | |
| Austrian GP (F1) | none with F1; 83514 has the McLaren MP4/4 among Group C | Red Bull Ring GP Dawn | Lancia LC2, Nissan GT-R LM, McLaren MP4/4 |
| Belgian GP (F1) | 31777 | Spa | McLaren MP4/4 (1988) |
| Italian GP (F1) | 79349 | Monza Circuit Day | Lotus Type 125, Ferrari 412T2, Ferrari F14T |
| Suzuka 1000 km | 76412 | Suzuka GP | Acura NSX GT3, Nissan GT-R R3, Porsche 911 RSR |
| DTM finale Hockenheim | 47035 | Hockenheim National | Porsche 911 GT3 R, McLaren 720S GT3, Bentley Continental GT3 |
| US GP (F1) | 77416 (National layout) or 31781 (GP, McLaren MP4-X concept) | COTA | McLaren MP4/4, Lotus Type 125, Ferrari 412T2 |
| Bathurst 1000 (Supercars) | 29248 | Bathurst | Nissan Altima, Ford Falcon FG X, Holden Commodore ZB |

Other F1-car WTTs: 36728 Hockenheim GP (Ferrari 412T2, F14T), 83510
Catalunya GP (Lotus 125, 412T2, F14T; no Barcelona GP in 2027). Formula E:
47030 Berlin (2019 cars), 82871 Suzuka (2017 cars). GT4 (for later): 36166
Spa, 40149 Nürburgring, 57146 Red Bull Ring, 47031/56742 Melbourne, 41504 and
63391 Suzuka, 74046 Bathurst.

## Open

- What the 7/3 flag means.
- Whether a WTT allows only these cars (inferred, from the b42 test).
- No WTT has an IndyCar or a modern F1 car on Melbourne, Suzuka, Silverstone
  or the Red Bull Ring; those weeks need a related class (Supercars, Formula E)
  or stay unpinned.
