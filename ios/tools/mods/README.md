# iOS mod tools

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The iOS twins of [`tools/mods/`](../../../tools/mods/README.md): patch
tools that re-make changes from **someone else's mod**, as our own patches
(Tom, 2026-11-18). They are kept apart from the dev team's own tools so
it's clear whose idea each change is. The author's mod itself is not stored
here.

Same rules as every iOS patch tool ([`../README.md`](../README.md)):
`VERSION`, `check`, `patch` with `--restore`, `contents()` for
`rr3_ios_build.py patches` (which lists the tools here too), a test in
`../tests/`, every byte in `ios/docs/details/ios-patch-details.md`.

Every tool, doc and changelog entry here names the mod's author:
"Based on <author>'s mod (<where>, <date>); re-made by Project Resurrection."
Permission from the author is recorded in #931 before anything ships.

| Tool | What | Author | Android twin |
|---|---|---|---|
| `rr3_ios_vip_always.py` | v1.0: the VIP offer pops up after every paid car purchase (`0x10021dbec` `eor` → `mov w8, #1`; = Android `0xd66214` `bic` → `nop`) (test: `../tests/rr3_ios_vip_always_test.py`; section 53). **Doesn't ship until #931 records PhilouFox's permission.** | PhilouFox | `tools/mods/rr3_vip_always.py` v1 |
| `rr3_ios_gearbox.py` | v1.0 (#955, `gearbox@v2=switch+zones+mode`): manual gearbox for touch players, Settings › Display › HUD › Transmission; tilt methods shift with screen zones; 5 hooks, code 0x102b52ec0..0x102b53170 and 0x102b50480..0x102b50624, flag in tweakable 0x267, `Documents/gearbox.dat`; needs Android's edited `DisplayMenu.gui` (test: `../tests/rr3_ios_gearbox_test.py`; section 67). | PhilouFox | `tools/mods/rr3_gearbox.py` v2 |
| `rr3_ios_vp_listener.py` | v1.0 (#648): adding VP to a round skips an empty listener instead of crashing (`0x100ab5774`); needed by `rr3_ios_debug_menu.py` `trim` v14/v15's Add VP (test: `../tests/rr3_ios_vp_listener_test.py`; section 56) | PhilouFox | `tools/mods/rr3_vp_listener.py` v1 |
