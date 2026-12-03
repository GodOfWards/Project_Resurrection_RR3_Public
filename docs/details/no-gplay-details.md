# No Google Play buttons: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../no-gplay.md](../no-gplay.md). Issue #348. Research:
[`analysis/google-play-games.md`](../../analysis/google-play-games.md) §3–§6.
Develified lib: md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`. Static analysis and
encodings checked with capstone on the develified lib (2026-11-06).
Emulator check: `tools/tests/rr3_no_gplay_test.py` (unicorn). Not tested in
game.

**v2 (2026-11-09, #464):** the bytes of both parts are unchanged; only the
default changes. `patch` without `--parts` writes part `ui` alone, because
`rr3_prr_login.py` v2 reuses the Facebook Logout button as the website
button. `--version 1` writes v1's default (`ui` and `fblogout`); `--parts
fblogout` still writes that part. `--restore` without `--parts` restores
both parts, so a v1 lib becomes develified; `--restore --parts fblogout`
turns a v1 lib into v2. `contents()`: `no-gplay=ui` for a v2 lib (the part
bytes carry no version).

**v3 (2026-11-11, #627):** new part `keep` (§2b), default `ui,keep`.
`--version 2` writes v2 (`ui`), `--version 1` v1. A v2 lib patched again
without options gets `keep` added. `contents()`: `no-gplay=ui+keep`.

**v4 (2026-11-12, #464):** new part `fblogin` (§2c), default
`ui,keep,fblogin`. `--version 3` writes v3 (`ui,keep`). A v3 lib patched
again without options gets `fblogin` added. `contents()`:
`no-gplay=ui+keep+fblogin`.

## 1. Part `ui`: "Google Play enabled" returns 0

`0xcd77e0` is a leaf function, no stack frame:

| Address | Develified | Bytes |
|---|---|---|
| 0xcd77e0 | `adrp x8, 0x1f6d000` | `a8 94 00 d0` |
| 0xcd77e4 | `ldr x8, [x8, #0x5d8]` | `08 ed 42 f9` |
| 0xcd77e8..0xcd77f8 | `mov w9, #0x10500` (2), `ldr x8, [x8]`, `ldr x8, [x8, x9]`, `ldr w8, [x8, #0xe4]` | |
| 0xcd77fc..0xcd7804 | `cmp w8, #1` / `cset w0, eq` / `ret` | |

So it returns `[[[GOT 0x1f6d5d8]]+0x10500]+0xe4 == 1`. The patch:

| Address | Develified | Patched | Bytes |
|---|---|---|---|
| 0xcd77e0 | `adrp x8, 0x1f6d000` | `mov w0, #0` | `a8 94 00 d0` → `00 00 80 52` |
| 0xcd77e4 | `ldr x8, [x8, #0x5d8]` | `ret` | `08 ed 42 f9` → `c0 03 5f d6` |

The rest of the function is no longer reached. Its 9 callers, each of
which skips its Google Play part when it returns 0:

| Caller | What |
|---|---|
| 0x1514e98 | Settings setup (social row buttons) |
| 0x15158c8 | Settings social row refresh 0x1515764: GP Sign in (+0x2f8, widget 0x186dc) / Sign out (+0x300) |
| 0x151932c | second Settings refresh, same two buttons |
| 0x138c140 | `RookieChampionship::SocialLoginScreen` (`rookie_championship/login_page.xml`): GP button |
| 0x14f358c | `SocialMediaLoginPopup.xml` |
| 0xd3e678 | achievement screen |
| 0xaeb7f0, 0xd3d4b0, 0xdb98ec | not identified |

The logged-in checks 0xcd8578 / 0xcd8498 read the same field inline (not
through 0xcd77e0) and OR Google Play into Facebook's answer; with
`rr3_prr_social.py` Facebook is logged in, so their 71 callers see no
change. HelpMenu reads the field inline too (`== 2`, web view choice): not
changed.

## 2. Part `fblogout`: Logout hidden

Settings social row refresh, the Facebook part (develified):

```
0x1515898  ldr  x8, [x19, #0x2e0]     Login button
0x151589c  mov  w20, w0               w0 = Facebook logged in
0x15158a0  tbz  w0, #0, 0x15158b8
0x15158a4  mov  x0, x8
0x15158a8  bl   0x10bd5f0             logged in: hide Login
0x15158ac  ldr  x0, [x19, #0x2e8]
0x15158b0  bl   0x10bd3d8             logged in: show Logout   <- patched
0x15158b4  b    0x15158c8
0x15158b8  mov  x0, x8
0x15158bc  bl   0x10bd3d8             not logged in: show Login
0x15158c0  ldr  x0, [x19, #0x2e8]
0x15158c4  bl   0x10bd5f0             not logged in: hide Logout
0x15158c8  bl   0xcd77e0              Google Play part (see §1)
```

`0x10bd3d8` is the widget Show, `0x10bd5f0` Hide (both take the widget in
`x0`; the same branch already hides Login with `0x10bd5f0`, and the
not-logged-in branch hides Logout with it). The patch changes the call:

| Address | Develified | Patched | Bytes |
|---|---|---|---|
| 0x15158b0 | `bl 0x10bd3d8` | `bl 0x10bd5f0` | `ca 9e ee 97` → `50 9f ee 97` |

With `rr3_prr_social.py` the player is always logged in, so the row shows
neither Facebook button. The other code that touches Logout (+0x2e8) only
sets or clears its enabled flag (`0x15155f0 bl 0x10bd9bc`, the click
handler `0x1515eac bl 0x10bd9d4`), never shows it; `0x15157f4` hides it
with the whole row.

## 2b. Part `keep`: the unlocked achievements survive event 7 (v3)

`cc::social::AchievementManager` keeps the unlocked ids on the phone (CC
file type 8) and refuses an id already in it (0x1d09b64). Its event
handler empties the list and saves it empty on CC event 7, "social
authenticator changed" (`analysis/google-play-games.md` §3.3: Facebook
user setter 0x1c7e634 → social event 12 → MemberManager 0x1cae4ec →
`AuthenticationFinished(changed)` → event 7). Every change of the
Facebook-slot user that `rr3_prr_social.py` sets therefore re-awarded
every achievement.

```
1d0a638  cmp  w1, #0x7        ; primary entry (vtable +0x90)
1d0a63c  b.ne 0x1d0a674       ; not 7: ret
         ldr  x8, [x0] ; ldr x8, [x8, #0x80] ; blr x8   ; 0x1d0a148: [this+0xa8] = [this+0xa0], list emptied
         …    ldr x1, [x8, #0x88] ; br x1               ; 0x1d0a154: "CC: AchievementManager Save"
1d0a678  cmp  w1, #0x7        ; thunk for the listener base at this+0x8 (secondary vtable 0x1f67140 +0x10)
1d0a67c  b.ne 0x1d0a6b8       ; same body with x19 = x0 - 8
```

| Site | Develified | v3 | Instruction |
|---|---|---|---|
| 0x1d0a638 | `3f 1c 00 71` | `c0 03 5f d6` | `cmp w1, #0x7` → `ret` |
| 0x1d0a678 | `3f 1c 00 71` | `c0 03 5f d6` | `cmp w1, #0x7` → `ret` |

Both handlers return at once for every event; they only act on 7. The
other listeners of event 7 (0x1c3590c, 0x1cf1864, 0x1d93d4c) and the
auth managers' own work on an authenticator change (state
`SOCIAL_AUTH_CHANGED`, re-authentication) are unchanged. Effect: a phone
shared by two accounts would keep the first account's unlocks (one
account per phone for us). Unlocks still go through 0x1d09b64 as before
(pop-up, Google call) unchanged.

## 2c. Part `fblogin`: no Facebook Login button or banner when logged out (v4)

Report (Tom, 2026-11-10, #464): a Spanish b55-stable player saw EA's
Facebook button ("Inicio de sesión", Facebook logo) and the green
"Consigue 5 gratis" banner in Settings instead of our PRR button. The
player had no CC member (ID `CCDIO` only). Not a language issue: our
labels are `SetText` English in every language.

The Settings social refresh **0x1515764** (develified lib):

```
0x1515888  blr  ISocialManager vfunc +0x30 (IsLoggedIn)
0x15158a0  tbz  w0, #0, 0x15158b8
           logged in:   Hide(Login +0x2e0); Show(Logout +0x2e8)   our PRR button
0x15158b8  logged out:  Show(Login +0x2e0); Hide(Logout +0x2e8)   EA's Facebook Login
...
0x15159e4  Hide(SOCIAL_FREE_BANNER 0x523fc8c3)
0x15159ec  tbnz w20, #0, exit           w20 = logged in to any network
           reward = 0x991c8c([[GOT 0x1f6d960]]+0x368) >= 1 and !0x152c394(...)
0x1515a38  Show(banner); 0x1515a68 SetText(label 0x5010, "Get N free")
```

`rr3_prr_social.py` makes IsLoggedIn true only once a CC reply has set a
member id other than 1 (set_user, 0x1cfb838), so a player who never gets a
member stays on the logged-out branch.

| Address | Develified | v4 |
|---|---|---|
| 0x15158bc | `97EE9EC7` `bl 0x10bd3d8` (Show Login) | `97EE9F4D` `bl 0x10bd5f0` (Hide) |
| 0x15159ec | `37000494` `tbnz w20, #0, 0x1515a7c` | `14000024` `b 0x1515a7c` (banner never shown) |

Logged out, the row now has no button: Logout (ours) is hidden on that
branch, Google Play is off (`ui`), Apple never shows on Android. Logged
in, nothing changes (that branch never showed the banner either). Other
uses of the Login button in Settings: 0x1514bc0 (setup stores it),
0x1515864 and 0x1515b24 (enable/disable); none shows it. The row layout
0x1514ddc only hides the banner (when no network is enabled).

Untested in game: how the empty row looks (`BUTTON_LAYOUT_FRAME` is a
centred AutoLayout, so no gap is expected); a player not connected gets no
hint why there is no button. The connection itself is a support matter.

## 2d. Part `update`: CHECK FOR UPDATES (v5, #743)

Research: [analysis/check-updates-button.md](../../analysis/check-updates-button.md).
Source: `tools/asm/rr3_no_gplay_update.s`. The Google Play switch 0xcd77e0
stays as part `ui` leaves it (off). Changed words:

| Site | Develified | v5 | What |
|---|---|---|---|
| 0x1514e98 | `97df0a52` `bl 0xcd77e0` | `52800020` `mov w0, #1` | row layout 0x1514ddc: the Google Play frame 0x529415e5 is shown and counted |
| 0x15158c8 | `97df07c6` `bl 0xcd77e0` | `f9417e60` `ldr x0, [x19, #0x2f8]` | refresh 0x1515764, Google Play block |
| 0x15158cc | `360002a0` `tbz w0, …` | `97ee9ec3` `bl 0x10bd3d8` | Show Sign in |
| 0x15158d0 | `f94002a8` | `f9418260` `ldr x0, [x19, #0x300]` | |
| 0x15158d4 | `f9401500` | `97ee9f47` `bl 0x10bd5f0` | Hide Sign out |
| 0x15158d8 | `f9400008` | `14000012` `b 0x1515920` | on to Apple, as the skip did; w20 untouched |
| 0x1514c00 | `f9017e60` `str x0, [x19, #0x2f8]` | `97eb62c0` `bl 0xfed700` | setup: `set_hook` |
| 0x1515fe4 | `b0004e88` | `97eb5d27` `bl 0xfed480` | click case: `update_link` (update-link@v1) |
| 0x1515fe8 | `91198108` | `140000eb` `b 0x1516394` | handler exit |
| 0xfed700..0xfed7c4 | benchmark filler | `set_hook`, `relabel`, "CHECK FOR UPDATES" | 196 bytes |

- **`set_hook` (0xfed700):**
  1. stores x0 at +0x2f8 (the replaced instruction);
  2. calls `relabel(x19, 0x186dd, "CHECK FOR UPDATES")`;
  3. sets x8 = [x19] again, which the setup's next instructions use.
- **`relabel`** is a copy of `rr3_prr_login.py`'s:
  1. finds the child (screen vtable +0x28);
  2. casts it to `GuiLabel` (0x1e17c80, type infos `[0x1f6dc98]` /
     `[0x1f6dd48]`);
  3. assigns the text to a `std::string` (0x15da06c);
  4. calls SetText 0x10d5f38 with the label's format bytes (+0x240..0x242);
  5. frees the string if SetText left it (0x1e17b50).
- **The other Settings caller**, refresh 0x1519238 at 0x151932c, reaches
  the Google Play pair only while 0xcd77e0 is true, so with `ui` it never
  hides the button again.
- **Layout:** the row `BUTTON_LAYOUT_FRAME` is `flow_horizontal` /
  `TopCenter`, so the two visible frames (Facebook = PRR Friends, Google
  Play = CHECK FOR UPDATES) are centred side by side.
- **Refusal:** `patch` refuses part `update` on a lib without
  `update-link@v1` (`rr3_update_link.contents() == "update-link@v1"`).
  `problems()` names a lib that has the part but lost update-link.

## 3. Sites and checks

- `tools/rr3_patch_sites.py find` 0xcd77e0..0xcd77e8 and
  0x15158b0..0x15158b4: free (2026-11-06); 0x1d0a638..0x1d0a63c and
  0x1d0a678..0x1d0a67c: free (2026-11-10); 0x15158bc..0x15158c0 and
  0x15159ec..0x15159f0: free (2026-11-11), and `check` passes with every
  variant of every tool (b51 stack, `best@v5`, `trim@v5` included). Rows
  `rr3_no_gplay.py,ui`, `rr3_no_gplay.py,fblogout`,
  `rr3_no_gplay.py,keep` and `rr3_no_gplay.py,fblogin` in
  `tables/lib-patch-sites.csv`. No code cave.
- `contents()`: `no-gplay=ui+fblogout` (v1 default), `no-gplay=ui` (v2
  default), `no-gplay=ui+keep` (v3 default), `no-gplay=ui+keep+fblogin`
  (v4 default), or any other mix of parts. The part bytes are the same in every
  version, so no `@v`.
- The test patches the develified lib, checks that v2 changes only the two
  words of `ui` and `--version 1` all three, `--restore` gives the develified lib back byte for byte, half a
  part is refused, both `bl` targets decode as above, and runs 0xcd77e0 in
  unicorn: develified returns 1 / 0 for the field at 1 / 0, patched returns
  0 and reads no memory. Part `keep`: v3 changes the two `ui` words and
  the two `keep` words, `--version 2` only `ui`; both entries 0x1d0a638
  and 0x1d0a678 run in unicorn with event 7 and 6: develified calls the
  clear (+0x80) and the save (+0x88) on 7 only, patched calls nothing.
  Part `fblogin`: v4 adds its two words, `--version 3` writes v3; the
  refresh runs in unicorn (0x1515898..0x15158c8 and
  0x15159e0..0x1515a7c, every call it makes stubbed), logged out and
  logged in. Develified logged out: Show Login, Hide Logout, Hide banner,
  Show banner, SetText. Patched: Hide Login, Hide Logout, Hide banner.
  Logged in: Hide Login, Show Logout, Hide banner for both.
- Part `update` (v5): `find` on 0x1514c00, 0x1514e98, 0x15158c8..0x1515920,
  0x1515fe4..0x1516050: free (2026-11-18). Cave 0xfed700..0xfed7c4 is free
  after `debug-menu` trim v10 (0xfed600..0xfed700). Row
  `rr3_no_gplay.py,update` is made on top of `rr3_update_link.py` v1 (its
  first patch in `VARIANTS`). The test checks:
  - the default is refused on develified, and allowed on top of
    update-link;
  - only the part's words change, and `--restore` gives update-link's lib
    back;
  - the cave words match the `.s` (llvm-mc, ld.lld);
  - in unicorn: the layout word gives 1 without calling 0xcd77e0; the
    refresh block shows Sign in, hides Sign out and keeps w20; the setup
    hook stores the button, finds 0x186dd, sets "CHECK FOR UPDATES" with
    the label's own format, and returns with x8 = [x19]; the click case
    opens `https://site.example.org/update` through 0x1cbc61c and reaches
    0x1516394.

## 4. Reproduce

```sh
python3 tools/rr3_no_gplay.py patch game/develified-libRealRacing3.so.gz out.so
python3 tools/rr3_no_gplay.py check out.so
python3 tools/tests/rr3_no_gplay_test.py      # emulator check
```

## 5. Not in v1 to v5

- Dex (`gplay-dex@v1`, proposed in `analysis/google-play-games.md` §6.2):
  `GooglePlayWorker` start-up (`PlayGamesSdk.initialize`, silent sign-in).
  Needed only if the fresh-install prompt is the SDK's own (#348 asks for a
  screenshot and logcat).
- Part `unlock` (§6.1 of the analysis): `UnlockAchievement` JNI call off.
  Not needed for the re-award once `keep` is in.
- The Facebook logouts that `rr3_prr_social.py` leaves (0x1c7a3f4,
  0x1c7f670, 0x1c8034c; #627 option B).
