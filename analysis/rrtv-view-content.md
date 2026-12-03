# Real Racing TV: what VIEW CONTENT does, and how to make it open a link

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #888. Research for Tom's goal (2026-11-17): tapping **VIEW CONTENT** in the
"REAL RACING TV" popup opens a link we choose in the phone's browser.
Static reading of the develified lib (md5 `0e8cc145…`), 2026-11-17. Earlier
notes: `analysis/online-multiplayer.md` "News test results",
`docs/news-broadcast.md`.

## 1. Where Real Racing TV lives

- **The screen Tom means is the one-time popup**
  `RealRacingTvItemHighlightPopup.xml` ("REAL RACING TV" header, string ref
  0xabab98). Its button text `GAMETEXT_RRTV_VIEW_CONTENT` is used only
  there (0xabad74, chosen when the item's type is 2).
- The full RRTV hub (`rrtv2hub.xml`, `FrontEnd2::RRTV2HubScreen`, 0xae1504;
  cards `rrtv2video.xml`) has no VIEW CONTENT text. Tom found no entry to it
  on the main menu (not traced).
- GUI files: not in `game/gui` (only a few `.gui` files are extracted).

## 2. What feeds it

**CC's own answer to the news room sync 10748** (`NewsRoomManager`, reader
0x118c94c). No EA service and no data file. CC builds each item in
`popup_item()` (`tools/rr3_cc_server.py`): type 2, strings 1–3 empty,
string 4 = title, string 5 = text, flag_a0 = 1 (popup).

## 3. What VIEW CONTENT does today

Click handler 0xabaf1c (button id 0x58dc42de / 0x58db489b / 0x4e60):

    0x118abac   copy the item into the popup (+0x3a0)
    0x118b380   NewsRoomManager "play item"(item = popup+0x3a0, src, …, w4 = 1)
      0xa645a8    online / front-end state check (0 → skip)
      0xa648a4    RRTV web helper: copy the item into the helper (+0x28)
                  …checks…
        0xa649f4    ldr w8, [helper+0x30]        ; item type
        0xa649f8    cmp w8, #2
        0xa649fc    b.eq 0xa64a94                ; type 2 (content): return 1, nothing opens
        0xa64a00..  type 0/1 (video, live): "https://www.youtube.com/watch?v=" (0x3dabc4)
                    + item string 2 (item+0x30, helper+0x58, x21)
        0xa64a78    bl 0x1cbc61c                 ; LaunchExternalBrowser: phone's browser / YouTube app
        0xa64a80    bl 0xa64b38                  ; AttemptPostVideoAction (deep link popup)
      analytics
    0x14ea7cc   close the popup

So:
- **VIEW CONTENT opens nothing**: it is a type 2 item and the helper
  returns at 0xa649fc. This matches the 2026-11-07 test (VIEW CONTENT only
  closed the popup).
- **WATCH NOW (type 0/1) opens YouTube in the phone's browser** with item
  string 2 as the video id. The test's "video unavailable" was that call
  with an empty or wrong id.
- Other callers of 0x118b380 (0xa9b828, 0xae3b68 hub, 0xedfbbc, 0x118e168
  deep-link action) go through the same helper, so content items do
  nothing there either.

## 4. Server-only? Not for an arbitrary link

- **Content (VIEW CONTENT):** nothing on the path reads a link. No server
  answer can make it open one.
- **Video (WATCH NOW):** CC can send type 0 and a YouTube id in string 2.
  The phone then opens `https://www.youtube.com/watch?v=<id>` externally,
  with no lib change. This is useful only for a YouTube video, and the
  button says WATCH NOW.
- **Deep link after a video:** `AttemptPostVideoAction` (0xa64b38) then
  offers `RRTVPostContentPopup` (0xa66c04) and runs the item's deep link
  through the main-menu dispatcher 0x14c7a7c. Command `URL` (case 18,
  0x14c2694) seems to end in `LaunchExternalBrowser` (0x14c3978, after
  replacing `__RR3_PLAYER_ID__`); this is not fully traced. That route is
  "watch a YouTube video, then a second popup", so it isn't what Tom asked
  for.

## 5. Smallest lib patch (done: `rrtv-link@v1`, `docs/rrtv-link.md`): open item string 2 for content items

Reuse the call `update-link@v1` and `community` use: **0x1cbc61c**
(`LaunchExternalBrowser`, takes a `const std::string*`). At 0xa649fc, x21
already points to the item's string 2 (helper+0x58, set at 0xa64970; x21 is
callee-saved across the calls in between). So the patch needs no URL of its
own: **CC puts the URL in string 2 of a type 2 item**, the field the game
already uses as the video id for type 0/1.

| Address | Develified | Patched |
|---|---|---|
| 0xa649fc | `b.eq 0xa64a94` | `b 0xfed5d0` |
| 0xfed5d0..0xfed5fc | free (dead benchmark filler) | 11 words below |

`b.eq` can't reach the cave (±1 MB), so the site becomes `b` and the cave
re-tests the flags from `cmp w8, #2` at 0xa649f8:

    fed5d0  b.eq 1f
    fed5d4  b    0xa64a00          ; not content: video path, as before
    1:      ldrb w8, [x21]         ; libc++ string size (short / long form)
            tbnz w8, #0, 2f
            lsr  x8, x8, #1
            b    3f
    2:      ldr  x8, [x21, #8]
    3:      cbz  x8, 4f            ; no URL: as before
            mov  x0, x21
            bl   0x1cbc61c         ; phone's browser
    4:      b    0xa64a94          ; return 1, as before

- **Sites:** `rr3_patch_sites.py find 0xa649fc 0xa64a00` → free. Cave
  0xfed5d0 is the first free byte after `omp-classpos@v1`
  (`rr3_patch_sites.py caves`: 0xfed5d0–0xfede6c free, requires nothing).
- **With an empty string 2** (every item CC sends today, and EA-style
  items) the behaviour is unchanged.
- **Old builds** ignore string 2 on content items (test 2026-11-07:
  strings 1–3 don't show), so CC can send the URL to every build. Only
  patched builds open it.
- The popup closes afterwards, as now (0x14ea7cc).
- The URL goes to `Uri.parse` + `ACTION_VIEW`: `https://…` opens the
  browser. Other schemes go to whatever app takes them.

**CC side (small):** an optional `url` key per `--news` message →
string 2 of the item; the targets, ids and window stay the same. The same
could be done for `--news-test` and the invite popups (not needed).

## 6. iOS

The same C++ code is in the iOS executable. Traced 2026-11-19 (iOS port
session): the helper is 0x1001b9424 (site 0x1001b9574) and the open-URL
function is `cc::LaunchExternalBrowser` 0x10170a87c. The port is
`ios/tools/rr3_ios_rrtv_link.py` v1.0. How an `rr3://` link comes back
into the running app on iOS (#918): `ios/docs/details/ios-patch-details.md`
section 59.

## 7. Not known / risks

- **Not tested in game.** The popup path up to 0xa64a78 is proven by the
  WATCH NOW test (YouTube opened). Content items take the same checks up to
  0xa649f8.
- The checks before 0xa649f8 (0xa645a8 state, 0xcd80c0, 0x118a948 flag_a1)
  passed for the WATCH NOW test. CC sends flag_a1 = 1. With flag_a1 = 0 the
  helper takes 0xa64ad0, which also returns early for type 2 and so never
  reaches the patch.
- Whether the hub shows CC's items at all (not needed for the popup).
