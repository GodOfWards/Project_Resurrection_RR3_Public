# Update link: the update popups open our download page (summary)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

The game has its own update popups. CC shows **"NEW UPDATE AVAILABLE"**
with our text (`--update-callout`, [news-broadcast.md](news-broadcast.md)).
In every build up to b57, its **Update Now** button opens the **Play
Store** on RR3's own page: that is fixed in the game's Java code, and the
server can't change it ([analysis/update-required.md](../analysis/update-required.md) §9).

`tools/rr3_update_link.py` **v1** (`update-link@v1`, issue #783) makes
Update Now open **`https://site.example.org/update`** in the phone's
browser instead. The game's other update popup, "Update Required" (which
our CC never sends), gets the same link on its OK button.

- **`/update` is a redirect on our site** to the current download page
  (Tom, 2026-11-16). So when the download page moves, only the site
  changes, not the build. The redirect has to exist before a build with
  this patch goes out.
- Later still works as before. Update Now still records that the player
  saw that version, so CC doesn't show the popup again.
- **Only builds that carry the patch** get the link. b54..b57 keep the
  Play Store button; for them the popup text sends players to Community ›
  VISIT THE PRR WEBSITE.
- **iPhones:** `ios/tools/rr3_ios_update_link.py` v1.0 is the same patch
  for the iOS executable (the App Store page instead of the Play Store).
  It opens **`https://site.example.org/ios/`** by default (the site's iOS
  page with both IPAs; Tom, 2026-11-19), and `--url` sets another page
  (`ios/docs/details/ios-patch-details.md` section 58). In no iOS build
  yet.

## Use

```
python3 tools/rr3_update_link.py check LIB
python3 tools/rr3_update_link.py patch IN OUT          # IN may be .gz
python3 tools/rr3_update_link.py patch IN OUT --restore
```

`check` says develified, patched v1 (with the URL it opens), or refuses
an unexpected library. `rr3_build.py patches` lists it as `update-link@v1`.

**Another URL** (#1354, for your own servers): `patch IN OUT --url URL`,
http(s), at most 31 characters (the 32-byte slot in the cave). The code's
string length words follow the URL; the default output is unchanged, so
it is still `update-link@v1`; another URL is listed as
`update-link@v1 url=URL` (#1358). The in-game updater
(private, not in the public tools) intercepts only PRR's URL: with another one the
popups open the browser. [repoint.md](repoint.md) sets it with the
other hosts; bytes in [details/repoint-details.md](details/repoint-details.md).

## Status

v1 written 2026-11-16, emulator check
`tools/tests/rr3_update_link_test.py` (needs unicorn). In no build yet.
**Not tested in game.** To test: a build with the patch; with CC's
`--update-callout` targeting that phone, tap Update Now: the browser
should open site.example.org/update.

Details: [details/update-link-details.md](details/update-link-details.md).
