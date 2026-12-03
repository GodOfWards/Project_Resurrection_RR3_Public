# Up to 300 vinyls per car

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #601. Tool: `tools/rr3_vinyl_limit.py`. Details:
[details/vinyl-limit-details.md](details/vinyl-limit-details.md).
Research: [analysis/vinyl-limit.md](../analysis/vinyl-limit.md).

**Status:** v1 written 2026-11-10, emulator check
(`tools/tests/rr3_vinyl_limit_test.py`). **Not tested in game** (test item
in #259).

## What it does

The livery editor (Customise › Vinyls) stops at **50** vinyls per car and
shows "LAYERS LIMIT REACHED". This patch raises the limit to **300**
(`--limit N` sets another value, 51 to 1000):

- you can add vinyls until the new limit;
- the layer counter shows the new number;
- the layer bar has one slot per allowed vinyl.

The limit is one number in the game library. Nothing else changes:
- **Saves:** the save already keeps any number of vinyls, so its format
  doesn't change. It grows with the vinyls you add (an estimated
  100–150 bytes each).
- **Races:** the car carries one finished paint texture, so 300 vinyls
  cost the same on track as 5.
- **Online:** our servers don't send liveries to other players, so nobody
  else sees them.

Costs, in the editor only:
- it opens a bit slower and uses more memory (300 layer slots);
- each change redraws every vinyl once;
- a car with more than 50 different vinyl images reloads some of them on
  each change.

**Going back to a build without this patch:** the car keeps all its vinyls.
The layer bar shows only the newest 50, you can't add more, and you can
delete. That's from the code; not tested.

## Use

```sh
python3 tools/rr3_vinyl_limit.py check LIB
python3 tools/rr3_vinyl_limit.py patch IN OUT              # 300
python3 tools/rr3_vinyl_limit.py patch IN OUT --limit 250  # any 51..1000
python3 tools/rr3_vinyl_limit.py patch IN OUT --restore    # back to 50
```

Works on its own or with every other patch tool (no shared addresses,
`tables/lib-patch-sites.csv`; no code cave). `rr3_build.py patches` lists
it as `vinyl-limit=300`.

## Still to check in game

- The counter shows the new limit; adding past 50 works; the popup comes
  only at the limit.
- The layer bar scrolls to the bottom; a high layer can be selected,
  moved, recoloured and deleted.
- Editor open time and smoothness with 300 vinyls on a low-end phone (A32).
- Race FPS with a 300-vinyl car is the same as with a few vinyls.
- All vinyls are kept after a restart; cloud save upload and restore work.
- A build without the patch opens that car's editor without crashing.
