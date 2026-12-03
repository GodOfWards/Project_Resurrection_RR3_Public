# Mod tools

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Patch tools that re-make changes from **someone else's mod**, as our own
patches (Tom, 2026-11-18). They are kept apart from the dev team's own
tools so it's clear whose idea each change is. The author's mod itself
(a lib, data files) is not stored here: binaries stay in `game/`
(`game/mods/<author>/` if kept).

Same rules as every patch tool in `tools/` (`tools/README.md`): `VERSION`,
`check`, `patch` with `--restore`, `contents()` for `rr3_build.py
patches`, a test in `tools/tests/`, a row in `VARIANTS` of
`rr3_patch_sites.py`, sites in `tables/lib-patch-sites.csv`. `rr3_patch_sites.py`
and `rr3_build.py` find tools here as well as in `tools/`.

Every tool, doc and changelog entry here names the mod's author:
"Based on <author>'s mod (<where>, <date>); re-made by Project Resurrection."
Permission from the author is recorded in #931 before anything ships.

| Tool | What | Author | Doc |
|---|---|---|---|
| `rr3_vp_listener.py` | v1 (#648): adding VP to a round skips an empty listener instead of crashing (`0x9b494c`); needed by `rr3_debug_menu.py` `trim` v10's Add VP (test: `tests/rr3_vp_listener_test.py`) | PhilouFox | [add-vp.md](../../docs/add-vp.md) |
| `rr3_vip_always.py` | v1: the VIP offer pops up after every paid car purchase (`0xd66214` `bic` → `nop`; lib v15j) (test: `tests/rr3_vip_always_test.py`) | PhilouFox | [vip-always.md](../../docs/vip-always.md) |
| `rr3_gearbox.py` | v3 (#955; v1, in b61, never set manual; v2, in b62, stops the AI cars): manual gearbox for touch players: a Transmission switch in Settings › Display › HUD (`DisplayMenu.gui` from part `gui`), shift zones for the tilt methods, the player's car only; flag in `files/doc/gearbox.dat` (test: `tests/rr3_gearbox_test.py`) | PhilouFox | [gearbox.md](../../docs/gearbox.md) |
