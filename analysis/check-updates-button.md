# "Check for updates": the green Settings button (research, 2026-11-18)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #743, approved by Tom on 2026-11-18. The ex-Google Play Sign in button
on Settings becomes **CHECK FOR UPDATES**. It stays green with its logo, and
nothing Google Play stays attached to it. A tap starts the in-game updater's
check. **Update Now** on the game's "NEW UPDATE AVAILABLE" popup does the
same.

Static reading only:
- the develified lib (md5 `0e8cc145…`, `llvm-objdump`);
- `game/dex/classes2.dex` (baksmali 3.0.9);
- `game/gui/SettingsMenu.gui` (md5 `590f5797…`, decrypted with
  `tools/rr3_nct.py`).

No patch, no build. **Nothing here is tested in game.** It builds on
[analysis/settings-buttons.md](settings-buttons.md) (#464) and
[docs/no-gplay.md](../docs/no-gplay.md).

## Short answer

Everything fits in place or in a free cave, without turning the Google Play
switch (0xcd77e0) back on. Six changes, all in sites that
`rr3_patch_sites.py find` reports free on 2026-11-18 (`main` f37744c):

| # | What | Where | Change |
|---|---|---|---|
| 1 | Show the Google Play container | row layout 0x1514ddc, call 0x1514e98 | `bl 0xcd77e0` → `mov w0, #1` |
| 2 | Show Sign in, keep Sign out hidden | refresh 0x1515764, block 0x15158c8..0x151591c | 22 instructions → show +0x2f8, hide +0x300, `b 0x1515920` |
| 3 | Label "CHECK FOR UPDATES" | setup 0x1514a64, at 0x1514c00 | `str x0, [x19, #0x2f8]` → `bl set_hook` (cave) |
| 4 | Tap opens `/update` | click case 0x1515fe4 | `bl 0xfed480` (`update-link@v1`'s routine), `b 0x1516394` |
| 5 | Cave code: `set_hook`, `relabel`, the text | 0xfec9c4 cave, free from 0xfed5fc (2160 bytes; requires nothing) | about 200 bytes |
| 6 | Java: `/update` starts the updater | `classes2.dex`, `CC_Component.staticStartActivity(Intent)` | a guarded `PrrUpdate.intercept(intent)` call at its top |

**The blue PRR Friends button moves left by itself.** The social row is an
AutoLayout (`flow_horizontal`, `TopCenter`) that centres its visible frames
as a group: Facebook, then Youku (never shown), Google Play, Apple (never
on Android). So with the green frame shown, PRR Friends goes left and
CHECK FOR UPDATES goes right, both centred. No layout data changes.

## 1. Showing the button without the Google Play switch

`rr3_no_gplay.py` part `ui` makes 0xcd77e0 ("Google Play enabled") return 0.
Three Settings callers read it:

- **Row layout 0x1514ddc** (called at the end of every refresh). For each
  network it calls `0x106d1b4(frame, id, visible)`:
  - Facebook 0x529415c6: `0xcd74a0(0)`;
  - Youku 0x569c395b: `0xcd74a0(2)`;
  - **Google Play 0x529415e5: `bl 0xcd77e0` at 0x1514e98, then
    `and w20, w0, #1`**;
  - Apple 0x5d70855d: 0xcd7808.

  It adds up the visible networks in w21, which picks the arrows of the
  "Get N free" banner (0x5d7088a8/ae/b4). The banner itself stays hidden.
  `mov w0, #1` at 0x1514e98 (one word, `52800020`) shows the frame and
  counts it.
- **Refresh 0x1515764.** When the row is allowed (not in a race, feature
  bit 17), it does three things:
  1. Facebook: Login hidden; Logout (our PRR Friends) shown. That sets w20,
     "logged in".
  2. **Google Play, 0x15158c8..0x151591c:** `bl 0xcd77e0; tbz → skip`. When
     on, it asks the Play Games service whether it's signed in, then shows
     Sign in (+0x2f8) **or** Sign out (+0x300), and sets w20 = 1 when
     signed in.
  3. Apple (0x1515920, false on Android), then the banner (`tbnz w20` skips
     it; `no-gplay` `fblogin` already makes this an always-skip).

  The 22 words of block 2 become:

  ```
  15158c8  ldr  x0, [x19, #0x2f8]
  15158cc  bl   0x10bd3d8            ; Show (Sign in = CHECK FOR UPDATES)
  15158d0  ldr  x0, [x19, #0x300]
  15158d4  bl   0x10bd5f0            ; Hide (Sign out)
  15158d8  b    0x1515920            ; on to Apple, as the skip did
  15158dc  (17 words left as they are; never reached)
  ```

  w20 is not touched, so the banner logic is unchanged. Nothing asks the
  Play Games service any more (the develified block did, through
  `[[GOT 0x1f6d5d0]+0x28]` vfunc 0x38).
- **Refresh 0x1519238** (the cloud and download row) reaches the same pair
  at 0x151932c only when 0xcd77e0 is true. With `ui` it skips, so it never
  hides our button again.
- **Setup 0x1514a64** only looks the widgets up (stores at 0x1514c00
  `+0x2f8` and 0x1514c24 `+0x300`). It doesn't hide them.

The rest of `no-gplay` stays as it is. Every other Google Play caller (the
tutorial login screen, the log-in pop-up, achievements) still sees "off".

## 2. The label

In `SettingsMenu.gui` the green button is `BTN_GOOGLE_PLUS_LOG_IN`
(id 100060 = 0x186dc), image `social/btn_google_play_login.png` with the
logo drawn in. Its label is `GuiLabel` 100061 = **0x186dd** (text
`GAMETEXT_GOOGLE_PLUS_LOGIN`):
- white `Conduit_Medium`, `wrapped="false"`, `forceUppercase="false"`;
- box x 0.085, width 0.772, height 0.542 of the button (right of the
  logo).

These are the same label settings as PRR Friends' label (100026 / 0x186ba,
width 0.663), which shows "PRR Friends / Login".

Relabel as `rr3_prr_login.py` does for PRR Friends: the setup store at
0x1514c00 `str x0, [x19, #0x2f8]` becomes `bl set_hook`. `set_hook` does
the store, then `relabel(x19, 0x186dd, "CHECK FOR UPDATES")`. `relabel`
finds the child (screen vtable +0x28), casts it to `GuiLabel`
(`__dynamic_cast` 0x1e17c80, type infos `[0x1f6dc98]` / `[0x1f6dd48]`),
assigns a `std::string` (0x15da06c) and calls SetText (0x10d5f38) with
the label's own format bytes.

Proposed: a copy of `relabel` in this tool's cave, not a call into
`prr-login`'s slice, so neither tool depends on the other. The text is
English in every language.

## 3. The tap

The Settings click handler 0x1515d1c gives Sign in case 0x1515fe4..0x1516050
(27 words, free). It opened the Google Play sign-in pop-up 0x1512078.
Proposed:

```
1515fe4  bl   0xfed480               ; update_link (update-link@v1): opens
                                     ; https://site.example.org/update via 0x1cbc61c
1515fe8  b    0x1516394              ; handler exit, as PRR Friends' case does
```

`0xfed480` comes from `rr3_update_link.py` v1. It uses only x0 and x8..x10
and keeps x19..x29 and sp ([update-link-details.md](../docs/details/update-link-details.md) §3).
The new part therefore **needs `update-link@v1`** in the same lib, which
Tom decided for the next stable (#743, 5a). The tool must refuse a lib
without it.

The Sign in case has no connection check. Offline, the updater's Java says
"Can't check right now", and without the updater the browser shows its own
error.

## 4. Java: where the link ends up

`0x1cbc61c` (the lib's "open in browser") is all JNI:
1. `android.net.Uri.parse(url)`;
2. `new Intent("android.intent.action.VIEW", uri)` (0x12b622c);
3. **`com.firemonkeys.cloudcellapi.CC_Component.staticStartActivity(Intent)`**
   (static, `(Landroid/content/Intent;)V`, called at 0x1cbc870 through
   0xba7704).

In `classes2.dex`:

```smali
.method public static staticStartActivity(Landroid/content/Intent;)V
    .registers 4
    invoke-static {}, Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;
    move-result-object v0
    if-eqz v0, :cond_16
    ... CC_TRACE ...
    invoke-virtual {v0, p0}, Landroid/app/Activity;->startActivity(Landroid/content/Intent;)V
    (ActivityNotFoundException caught and logged)
    :cond_16
    return-void
.end method
```

The updater dex gets one guarded call at the top. v0 is free there, and p0
is the intent:

```smali
    :prr_upd_try_start
    invoke-static {p0}, Lcom/prr/PrrUpdate;->intercept(Landroid/content/Intent;)Z
    move-result v0
    :prr_upd_try_end
    .catchall {:prr_upd_try_start .. :prr_upd_try_end} :prr_upd_catch
    if-eqz v0, :prr_upd_go
    return-void
    :prr_upd_go
    ... the method, unchanged ...
    :prr_upd_catch
    goto :prr_upd_go
```

`intercept` returns true only for `ACTION_VIEW` with data exactly
`https://site.example.org/update`, and only when the updater can check
(Android 8+). Then it starts `checkNow()` (#743, button section). Anything
else returns false, and the game opens the link as before. That one hook
covers:
- the green Settings button;
- Update Now on "NEW UPDATE AVAILABLE" (`update-link@v1`, the same routine);
- any other `/update` link the lib opens.

It doesn't cover the in-game browser (prr-login's website), which doesn't
go through `staticStartActivity`.

## 5. Patch sites and caves (2026-11-18)

- `rr3_patch_sites.py find`: 0x1514c00, 0x1514e98, 0x15158c8..0x1515920 and
  0x1515fe4..0x1516050 are all **free**. `no-gplay`'s own sites are
  0xcd77e0/4, 0x15158b0 (v1 only), 0x15158bc, 0x15159ec, 0x1d0a638 and
  0x1d0a678; no overlap.
- `caves`: the benchmark filler 0xfec9c4..0xfede6c (requires nothing) has
  **0xfed5fc..0xfede6c free (2160 bytes)**, after
  `clear-time`/`update-link`/`omp-classpos`/`rrtv-link`. The exact address
  is taken at PR time.

## 6. Which tool

Proposed: a new part **`update`** in `rr3_no_gplay.py` (new version, a
`no-gplay=ui+keep+fblogin+update` key), since that tool already owns the
green button and its `ui` part. Changes 1–5 are the lib side. Change 6 is
the next `rr3_updater_dex.py` version (with `checkNow()`), in its own PR.

## 7. Untested (phone checks)

- The AutoLayout leaves no hole for the hidden Youku and Apple frames, and
  centres Facebook + Google Play side by side, PRR Friends to the left.
- "CHECK FOR UPDATES" fits the label box (auto-fit, as "PRR Friends /
  Login" does).
- A tap opens `/update`: with the updater, its check; without it, the
  browser. No Google Play prompt appears.
- The button is hidden in a race (Settings from the pause menu), like the
  rest of the row.
