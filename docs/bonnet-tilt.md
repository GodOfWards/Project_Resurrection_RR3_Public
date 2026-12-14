# Horizon Tilt in the bonnet camera

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue: [#2](https://github.com/GodOfWards/Project_Resurrection_RR3_Public/issues/2)
(public repo). Tool: `tools/rr3_bonnet_tilt.py`. Details:
[details/bonnet-tilt-details.md](details/bonnet-tilt-details.md). Research:
[analysis/camera.md](../analysis/camera.md) (Horizon Tilt section).

**Status:** v1 written 2026-12-14. Checked in an emulator
(`tools/tests/rr3_bonnet_tilt_test.py`) and **tested in game** on one
tablet: the low bonnet view, one car, one track. Not yet checked: the
high bonnet view, other cars and tracks.

## The problem

With tilt steering and **Horizon Tilt** on, the race camera turns the
picture by the angle the device is tilted, so the horizon stays level while
you steer. The cockpit, chase and bumper views do this. The **bonnet view**
(and high bonnet) does not: the picture turns with the device, so every
corner tilts the horizon by as much as you steer.

## Why

The game asks, for each car and each car-mounted view, whether that view
may roll. The answer is a flag in the car appearance data
(`vehicles/data/carappearances.appearances.nct`), not in the code. In EA's
file every one of the 540 cars has the flag on for the two bumper views and
off for the two bonnet views. This is EA's data and not a Project
Resurrection regression. It is not a physics or control issue.

## The fix

`rr3_bonnet_tilt.py` turns the two bonnet flags on for every car. It changes
one byte per car (540 bytes) and nothing else in the file. No lib patch, no
new build: the file goes out with the asset update or is copied to the
device by hand.

The roll is still only the device's tilt, with Horizon Tilt as the on/off
switch. Physics, steering, FOV, camera position and the other views are not
changed.

## Use

```sh
python3 tools/rr3_bonnet_tilt.py check carappearances.appearances.nct
python3 tools/rr3_bonnet_tilt.py patch carappearances.appearances.nct OUT/vehicles/data/carappearances.appearances.nct
python3 tools/rr3_bonnet_tilt.py patch PATCHED.nct EA.nct --restore   # back to EA's file
```

The input is the file as on the device (`.depot/vehicles/data/`, encrypted)
or decrypted; the output is written the same way. The `.nct` key comes from
the develified lib (`--lib`, default `game/develified-libRealRacing3.so.gz`).
The tool refuses any file that isn't version 23 with the known flags.

- **Server:** put the output in the `--asset-update` folder at
  `vehicles/data/carappearances.appearances.nct`.
- **One device by hand (as tested):** copy the output over
  `Android/data/com.ea.games.r3_row/files/.depot/vehicles/data/carappearances.appearances.nct`,
  then restart the game. The file is read once, at start-up.
- **Undo:** `--restore` gives EA's file back byte for byte (EA's file has
  none of the bonnet flags). Copying the original back works too.

## Known limitations

- At a strong tilt, the corners of the screen can show a dark strip below
  the bonnet: car geometry the bonnet view was not framed for. This may be
  why EA turned the bonnet flags off.
- The HUD turns with the picture, as it does in the cockpit view.
- An asset update that ships EA's file again turns the fix off. In the test
  the game did not download the file again after a restart.
