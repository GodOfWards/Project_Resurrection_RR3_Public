# No crash at driver level 4 (upgrade discount pop-up)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #234. Tool: `tools/rr3_discount_popup.py`. Details:
[details/discount-popup-details.md](details/discount-popup-details.md).
Research: [analysis/championship-popup-crash.md](../analysis/championship-popup-crash.md).

**Status:** written 2026-10-28, emulator check
(`tools/tests/rr3_discount_popup_test.py`). In every build since b47-beta;
**confirmed in game** with b48, b49 (the support build made for this fix)
and b50 (`tables/builds.csv`, 2026-11-01 to 2026-11-03): no main menu
crash at driver level 4.

## What it does

Once a driver reaches level 4 (the level that unlocks Championships), the
main menu crashes every frame (SIGSEGV, fault address `0x50`, seen on
b46). The game checks whether the upgrade discount offer has run out by
reading the end date of the championship it belongs to. Championship data
comes from EA's servers. Without it the game finds no championship and
reads through a null pointer.

This patch adds the missing check: with no championship the offer counts
as expired, the same as an offer whose time has run out. With a
championship nothing changes.

The upgrade discount offer itself doesn't show while there is no
championship data.

## Use

```sh
python3 tools/rr3_discount_popup.py check LIB
python3 tools/rr3_discount_popup.py patch IN OUT        # --restore puts develified back
```

Works on its own or with every other patch tool (no shared addresses,
`tables/lib-patch-sites.csv`; no code cave).
