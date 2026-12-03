# Cars: own, VIP, remove upgrades (summary)

Add cars to your garage, turn VIP on or off per car, and strip a car's
upgrades. Save edit only. Confirmed in game. Detailed version:
[details/cars-and-vip-details.md](details/cars-and-vip-details.md) (every detailed doc is in [`details/`](details/)).

Based on the latest `develified.apk` from the
[Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
(one APK for every GPU).

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

A VIP car never costs drive points in Time Trial. (The
[drive point patch](time-trial-drive-points.md) does that for every car.)

## Steps

1. Copy `files/doc/character.2.dat` off the phone (game closed); keep the
   original. See [save-file.md](save-file.md).
2. Find the car id: `python3 tools/rr3_cars.py find silvia` → `114`
   ([car-index.md](car-index.md)).
3. See your garage: `python3 tools/rr3_cars.py list character.2.dat --lib LIB`.
   The tools read the save key from your own lib: `--lib LIB` (your
   `libRealRacing3.so`, `.gz` fine) or `export RR3_LIB=LIB` once; a key file
   works too (`--key-file FILE` / `RR3_KEY_FILE`). Without either they use
   `game/develified-libRealRacing3.so.gz` if it is there, else stop with one
   line saying what to supply.
4. Make the change into a new file:

   | Goal | Command |
   |---|---|
   | Own a car | `python3 tools/rr3_cars.py own IN OUT --car 8` |
   | Own a car with no upgrades | `python3 tools/rr3_cars.py own IN OUT --car 2 --stock` |
   | VIP on / off | `python3 tools/rr3_cars.py vip IN OUT --car 114` (add `--off` to remove) |
   | VIP on every garage car | `python3 tools/rr3_cars.py vip IN OUT --all` |
   | Remove upgrades, keep VIP | `python3 tools/rr3_cars.py stock IN OUT --car 8` |

5. Rename the result to `character.2.dat`, put it back in `files/doc/`,
   start the game.

On a save built from the community save, a newly owned car arrives VIP and
fully upgraded; add `--stock` to strip the upgrades.

---

Detailed version: [details/cars-and-vip-details.md](details/cars-and-vip-details.md). Every detailed doc is in
[`details/`](details/).
