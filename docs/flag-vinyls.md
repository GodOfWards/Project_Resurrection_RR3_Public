# More flag vinyls

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #958. Tool: `tools/rr3_decals.py`. Details:
[details/flag-vinyls-details.md](details/flag-vinyls-details.md).
Research: [analysis/flag-vinyls.md](../analysis/flag-vinyls.md).

**Status:** v1 written 2026-11-23, checked by
`tools/tests/rr3_decals_test.py`. **Not tested in game** (test item in
#259).

## What it does

The livery editor's **Flags** pack (Customise › Vinyls) shows 26 flags.
With this change it has 81:

- **Russia** is shown again. EA hid it.
- **Colombia** is back. EA left its image in the game data but removed it
  from the list.
- **53 new flags:**
  - Americas: Argentina, Chile, Peru, Uruguay, Venezuela, Ecuador, Puerto
    Rico;
  - Europe: Portugal, Poland, Czechia, Hungary, Finland, Norway, Ireland,
    Greece, Croatia, Serbia, Slovakia, Slovenia, Bulgaria, Estonia,
    Latvia, Lithuania, Luxembourg, Monaco, Iceland, England, Scotland,
    Wales;
  - Asia and Oceania: New Zealand, Philippines, Thailand, Malaysia,
    Singapore, Vietnam, Pakistan, Bangladesh, Kazakhstan;
  - Middle East and Africa: Saudi Arabia, United Arab Emirates, Qatar,
    Bahrain, Azerbaijan, Egypt, Morocco, Nigeria, Kenya;
  - racing flags: chequered, green, yellow, blue, red, white.

New flags come after Romania, the last of EA's, and work like EA's flags:
any car, always available, placed, sized and rotated as usual.

It is **game data only**: a new vinyl list (`custom.decals.nct`) and one
image set per new flag. There is no lib or APK change and **no build**.
The server's asset update sends the files.

## Who gets it

Android phones that take our server's asset update get it on their next
start. iPhones don't: the asset update isn't confirmed there.

A phone without the files shows a car with a new flag **without that
flag** and keeps it in the save. From the code, it doesn't crash (not
tested). Other players and the site don't see liveries today, so no one
else is affected.

## Use

```sh
pip install numpy pillow
python3 tools/rr3_decals.py build out/         # all of the above
python3 tools/rr3_decals.py build out/ --only argentina,racing_chequered
python3 tools/rr3_decals.py check out/vehicles/data/custom.decals.nct
python3 tools/rr3_decals.py show game/vehicles/data/custom.decals.nct
python3 tools/rr3_decals.py extract out/vehicles/decals/flags/flag_chile.etc.dds.z chile.png
```

`out/` holds the game paths:
- `vehicles/data/custom.decals.nct`;
- `vehicles/decals/flags/flag_<name>.{etc,atc,dxt}.dds.z` and `.ptc.pvr.z`.

It goes as is into the server's asset update folder
(`rr3_cc_server.py --asset-update`), or by hand into a phone's
`Android/data/com.ea.games.r3_row/files/.depot/`.

**To undo:** remove the files from the asset folder and serve EA's
`custom.decals.nct` (`game/vehicles/data/`). By hand: put EA's file back.

## Flag images

The 47 national flags are PNGs in `tools/flags/`. They were drawn from
Wikimedia Commons' SVG files, and `tools/flags/SOURCES.csv` records the
page and licence of each. The six racing flags are drawn by the tool.

## Still to check in game

- The Flags tab shows Russia, Colombia and the new flags, after Romania.
- A new flag looks right on the car: upright, not stretched.
- The four GPU types (Mali, Adreno, PowerVR, Xclipse) each load the new
  image. The PowerVR file is untested.
- The asset update delivers the new vinyl list and the new image files
  (paths that are in no EA list).
- A phone without the update opens a car that has a new flag (the flag is
  missing, no crash).
