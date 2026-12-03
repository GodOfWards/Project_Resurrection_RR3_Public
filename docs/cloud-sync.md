# Cloud sync: upload on pause, 4 h timer, start check (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The game backs up the career (`character.2.dat`) through Cloudcell cloud
save ([cloud-save-presets.md](cloud-save-presets.md),
[analysis/cloud-save.md](../analysis/cloud-save.md)). EA's lib does it
rarely: an automatic upload at most every 12 hours, and on phones the
automatic "is there a newer save in the cloud?" check (the cloud list, 47)
runs once per save, then never again. That is too slow for one career on
two phones (#979).

`tools/rr3_cloud_sync.py` v1 (issue #1097, part 1 of #979: D3, D4, D14)
changes three things in the lib. Each is a part (`--parts`), and all
three are on by default:

| Part | What the player gets | Change |
|---|---|---|
| `pause` | The save is uploaded when the game goes to the background (home button, app switch, screen off), right after the game writes it locally. Skipped if the last upload was less than 5 minutes ago. | One branch at 0x12ad1e0 to a 41-instruction code cave at 0x987d94 |
| `timer` | The automatic upload every 4 h instead of 12 h, as a fallback. | One instruction at 0x1ce849c (43,200 s → 14,400 s) |
| `startcheck` | The cloud list (47) after every start, as on Android TV, so CC can offer a newer save from the other phone. | One instruction at 0xccef94 (`bl` Android-TV check → `mov w0, #1`) |

- **The pause upload** does what the Settings › Cloud Save button does
  (`Upload(1, 1, 0, 1)`), then sends the sync at once, because the game
  loop that normally sends it stops while the game is paused. The upload
  (10660, then the PUT) runs on the game's network thread, so it can
  finish while the game is in the background.
- **The 5-minute skip** uses the game's own "last upload" time, the one
  the 12 h (now 4 h) timer reads. Each app switch would otherwise upload a
  full save. The game still saves locally every time.
- **Never a 0 interval:** the upload's own syncs start the timer check
  again, so a 0 interval would upload in a loop.
- **The start check** only makes the game ask. Whether a prompt shows is
  CC's choice (its 47 reply, #979 D4, the CC issue of #979). With an empty
  list nothing shows, as today.
- The Settings › Cloud Save button is unchanged.
- The patch is for every player, linked or not.

## Usage

```
python3 tools/rr3_cloud_sync.py check LIB
python3 tools/rr3_cloud_sync.py patch IN OUT [--parts timer,startcheck,pause] [--restore]
```

`rr3_build.py patches` reports it as `cloud-sync=timer+startcheck+pause`
(or the parts present). Emulator test: `tools/tests/rr3_cloud_sync_test.py`
(needs unicorn).

## Status

Not tested in game. Untested assumptions (from #979):
- The pause upload finishes before Android freezes or kills the app (Tom's
  A32 PUT took about 1.6 s).
- The pause hook can read the last upload time (`[GSM+0x180]`).
- Upload's second flag means what the Settings button uses it for (the
  hook copies its values).
- The career map sends the 47 once per start, not on every map entry.
- A sync already in flight when the game pauses makes the hook's sync
  return without sending; the upload then goes out on resume.
- On a fresh install the game sets the last upload time to "now" at start,
  so a pause in the first 5 minutes after the first start doesn't upload.

Every byte, the cave's code and the traces behind it:
[details/cloud-sync-details.md](details/cloud-sync-details.md).
