# VIP offer after every paid car purchase

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Tool: `tools/mods/rr3_vip_always.py` (v1). Details:
[details/vip-always-details.md](details/vip-always-details.md). Research:
[analysis/philoufox-lib.md](../analysis/philoufox-lib.md).

**Credit:** based on PhilouFox's mod (lib v15j, Discord, 2026-11-19);
re-made by Project Resurrection as our own patch.

**Status:** v1 written 2026-11-19, emulator check
(`tools/tests/rr3_vip_always_test.py`). Not tested in game.

## What it does

After buying a car, the game offers VIP for it only in some cases. With
this patch the offer pops up after **every paid car** purchase, so the
player can take VIP and get the car without the delivery wait. PhilouFox:
"the player can choose VIP yes and receive the car without waiting or
paying gold for fast delivery". Free cars still get no offer (his report).

The game still asks only when its own VIP feature is on (game feature
`0x21`) and after the player's first purchase (a flag the game sets then).

## Use

```sh
python3 tools/mods/rr3_vip_always.py check LIB
python3 tools/mods/rr3_vip_always.py patch IN OUT [--restore]
```

## Test in game (#259)

1. Buy a paid car (R$ or gold): the VIP offer pops up.
2. Take VIP: the car is ready at once, no gold asked for fast delivery.
3. Buy a free car (prize, unlock): no pop-up.
4. Decline VIP on a paid car: normal delivery, as before.
