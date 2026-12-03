# Google Play Games: achievements, sign-in, and one switch to turn it off (research, 2026-11-06)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issues: #336 (achievements re-awarded at every online start, own-key b50),
#348 (remove Google Play: Settings "Sign in" button and first-launch
prompt). Builds on [`docs/details/menu-buttons-details.md`](../docs/details/menu-buttons-details.md)
§4–§6 (PR #349) and [`social-login.md`](social-login.md).

Static reading only (Tom's go-ahead 2026-11-06): develified lib (md5
`0e8cc145c5a8b5d9e8ee9a4cb9483793`, `llvm-objdump` + `.rela.dyn`) and
develified `game/dex/classes2.dex` (androguard 4). Nothing patched, built
or tested in game. Addresses are lib file offsets (= virtual addresses in
`.text`/`.rodata`).

## 1. Summary

- There are **two achievement layers**. Cloudcell's
  `cc::social::AchievementManager` keeps the list of unlocked ids **on the
  phone**. On every *new* unlock it tells the game (in-game "Achievement
  Unlocked" pop-up, `AchievementBar.xml`) and every registered platform. The
  Google Play platform passes the id to Java `GooglePlayWorker.UnlockAchievement`.
- The manager **clears its unlocked list and saves it empty when it gets
  CC event 7** (handler 0x1d0a638 / thunk 0x1d0a678). After that every
  achievement the game checks again counts as new: pop-up again, Google
  unlock again. That fits "re-awarded at every online start" without any
  Google involvement (§3). Event 7 is **not identified** yet; the leading
  guess is the auth "member changed" event, which the auth code logs on
  the first server reply of every run (§3.3).
- A **Google banner** needs a Play Games sign-in, and Play Games ties
  sign-in to the APK's signing key. A re-signed APK (own key or devel's)
  should not be able to sign in at all, so the pop-up Tom sees is most
  likely the **game's own** (`Achievement Unlocked`). Not proven: the
  logcat in §6 settles it.
- **All Play Games traffic is in one Java class**, `GooglePlayWorker`
  (sign-in, player, achievements unlock/show). The game uses no Play Games
  leaderboards, saved games or events (no other class in `classes*.dex`
  calls `com.google.android.gms.games`). The lib reaches Java only through
  `AndroidGooglePlayWorker` (JNI).
- Proposed: one **lib** tool for the native side (Google Play UI off,
  unlock JNI call off, Facebook Logout hidden, and if logcat confirms it,
  keep the unlocked list) and one **dex** tool for the Java start-up
  (no `PlayGamesSdk.initialize`, no silent sign-in): §5.

## 2. Unlock path (native → JNI → Java)

```
game check  ──►  AchievementManager vfunc +0x60   0x1d09b64  Unlock(id, noSave)
                   ├─ def = +0x40(id) (0x1d09b08), unlocked? = +0x70(id), min version
                   ├─ already unlocked → log "CC: Failed to unlock achievement with id: %d,
                   │                     unlocked: %s, min ver …", return 0
                   ├─ log "CC: Unlocking Achievement with id: %d"
                   ├─ append {id, ?, time} to [mgr+0xa0..+0xa8]; save (+0x88) unless noSave
                   ├─ listeners [mgr+0x18..]: vfunc +0x10(id)  → game pop-up 0x150a1e0
                   │                                              (vtable 0x1ee6108; 0x150a210:
                   │                                               "Achievement Unlocked", AchievementBar.xml)
                   ├─ authenticator overridden? (core+0x28 → +0x80 → +0x58)
                   │     → log "…authenticator overridden", stop
                   └─ platforms [mgr+0x70..]: vfunc +0x10(id)
                          └─ GooglePlayManager (IAchievementPlatform at +0x140,
                             thunk 0x1ca4f04; primary +0x198 = 0x1ca4ea0)
                               def = AchievementManager +0x40(id); googleId = def+0x18
                               └─ worker [gpm+0x8] vfunc +0x98
                                    = AndroidGooglePlayWorker::UnlockAchievement 0x1cab244
                                      JNI "UnlockAchievement" (0x471203), (Ljava/lang/String;)V
                                      └─ Java GooglePlayWorker.UnlockAchievement(String)
                                           CC_INFO "Attempting to unlock Achievement:" + id
                                           PlayGames.getAchievementsClient(act).unlock(id)
```

- `GooglePlayManager` does **not** check that Play Games is signed in
  before the JNI call; Java doesn't either (`unlock()` is fire-and-forget,
  no result checked).
- `AndroidGooglePlayWorker` vtable 0x1f63010 (typeinfo
  `N2cc6social6google23AndroidGooglePlayWorkerE` 0x6008b8):
  +0x98 UnlockAchievement 0x1cab244, +0xa0 ShowAchievements 0x1cab318,
  +0xa8 ResetAchievements 0x1cab3a0. These three are the only lib paths
  into the Java achievement methods.
- **Replay:** AchievementManager vfunc +0x50, **0x1d0a558**, calls
  `platform->vfunc+0x10(id)` for **every id in the unlocked list** (if the
  authenticator exists and isn't overridden). It is a "push everything to
  this platform" sync. Its caller was not found statically (a virtual call;
  no direct `bl`, no other vtable slot). If it runs at start it would send
  every unlocked id to Google each time.
- **Load:** AchievementManager +0x20, 0x1d08b30 ("CC: Initializing
  Achievement Manager"): reads the definitions (CC file type 7, magic
  0x7469d, version 6, "CC: Loaded Achievement with id") and the unlocked
  list (file type 8, magic 0xffff77b6 / version 6, "CC: Found Unlocked
  achievement with id"). Achievement names come from these CC data, not
  from `text_en.txt` (that's why "Clocked In" isn't in the game text).
- Platforms are registered at CC start-up (0x1d06300 / 0x1d0631c →
  AddPlatform +0x48, 0x1d0a3dc), unconditionally.

## 3. Why achievements come back

### 3.1 The game side keeps its own list

The unlock refuses an id already in `[mgr+0xa0]` (§2). With a list that
survives restarts, nothing is awarded twice.

### 3.2 Event 7 empties the list

```
1d0a638  cmp   w1, #0x7          ; AchievementManager vfunc +0x90 (event handler)
1d0a63c  b.ne  ret
         this->vfunc+0x80()      ; 0x1d0a148: [this+0xa8] = [this+0xa0]  → list emptied
         this->vfunc+0x88()      ; 0x1d0a154: "CC: AchievementManager Save" (file type 8, now empty)
1d0a678  (same, thunk for the listener base at this+0x8; secondary vtable 0x1f67140 +0x10)
```

So one CC event (type 7) wipes every local unlock and writes the empty
list to storage. The next time the game checks its conditions (driver
level, time played, …) each achievement counts as new: in-game pop-up,
and a Google unlock call.

### 3.3 What event 7 is (traced 2026-11-10, #627)

The "member changed" guess was wrong: the auth reply parser 0x1cfb784
fires **event 6** (dispatcher `LegacyManager+0x10`, 0x1cfb9ac). Event 7
is **"the social authenticator changed"**:

```
FacebookManager user setter 0x1c7e634(id, name, token, fourth)
  all four equal to the stored ones → return
  any differ → store, SocialManager Save (vfunc +0xb0), social event 12
    → MemberManager OnEvent(12) 0x1caf33c → 0x1cae4ec(network)
        record = member data + network × 0x60; compares ID (+0x20) and Name (+0x38)
        with the manager's; differs → copy, subsync 10738/6661 (0x1cae2e8), changed = 1
      → [[GOT 0x1f6d5d0]] vfunc +0xa0 (auth manager) → vfunc +0x28 AuthenticationFinished(changed)
          LegacyManager 0x1cfb9e0 (vtable 0x1f66818), FederatedManager 0x1d00a54 (vtable 0x1f66a28):
          "CC: …::AuthenticationFinished() [bAuthenticatorChanged=%s]"
          changed → event 7 (dispatcher LegacyManager+0x20 / FederatedManager+0x48)
            → AchievementManager 0x1d0a638 / 0x1d0a678: list cleared and saved empty
```

- Dispatchers: 0x1c69edc(type) returns the shared dispatcher for a CC
  event type; 0x1c6ba74 calls every listener's vfunc +0x10(type, package).
  Type 7 is fetched by LegacyManager (0x1cfb328 → +0x20), FederatedManager
  (0x1cffe70 → +0x48) and the object built at 0x1cfba8c (+0x160).
- MemberManager (vtable 0x1f634b0) also runs 0x1cae4ec for networks 3, 0,
  12, 6, 1, 13 at its init (vfunc +0x50, 0x1cae3ec). It saves the 14
  records (CC file type 6, magic 0xd904, version 30; Save 0x1caefb4), and
  the Facebook user is cached by SocialManager Save/Load, so in a steady
  state nothing differs.
- **Our trigger is `prr-social`** (`docs/details/prr-social-details.md`): it
  sets the Facebook user `("prr:<member>", <username>, "", "")` on the
  first reply of each run. A new member id (secret reset, member move,
  restore, reinstall), a new or missing username, or the v1/v2 → v3 slot
  change (#403) each wipe the list once.
- **Possible per-start trigger (untraced):** `prr-social` only patches the
  `ISocialManager` IsLoggedIn 0x1c7a4f8. The primary-vtable IsLoggedIn
  **0x1c7a3b0** (FacebookManager vtable 0x1f61548 +0x60) and the login
  callbacks 0x1c7f64c / 0x1c80324 still call the logout 0x1c7a420 when
  Java reports no session (always, on our APK). If one runs per start:
  logout → wipe, then `prr-social` sets the user again → wipe again.
- Other event-7 handlers: 0x1c3590c, 0x1cf1864, 0x1d93d4c (not read).
  Part `keep` (§6.1) changes only the AchievementManager's.
- Rewards: the pop-up shows `ACHIEVE_REWARD_LBL`; whether the gold is
  credited again on a re-unlock is not traced.

### 3.4 The Google side

Play Games Services v2 shows its own "Achievement unlocked" banner only
for a signed-in player whose unlock changed state on Google's servers.
Sign-in checks the APK's signing certificate against the game's OAuth
client, which is EA's. Neither Tom's key nor devel's matches, so neither
should sign in, and `unlock()` should do nothing visible. **Assumption,
not tested.** If it holds, the pop-up is the game's own (§3.2).

## 4. Native Google Play UI (for #348)

From PR #349, checked again here:

- **0xcd77e0 = "Google Play enabled"**
  (`[[[GOT 0x1f6d5d8]]+0x10500]+0xe4 == 1`), 9 callers: Settings setup
  0x1514e98, Settings refreshes 0x15158c8 and 0x151932c (green **Sign in**
  / Sign out), tutorial `RookieChampionship::SocialLoginScreen` 0x138c140
  (first-launch Google Play button), `SocialMediaLoginPopup.xml` 0x14f358c,
  achievement screen 0xd3e678, and 0xaeb7f0, 0xd3d4b0, 0xdb98ec (not
  identified). Returning 0 makes each caller skip its Google Play part.
- The logged-in checks 0xcd8578 / 0xcd8498 read the same field **inline**
  and only OR Google Play in. With `rr3_prr_social.py` Facebook already
  answers "logged in", so turning Google Play off changes none of the 71
  callers (`GAMETEXT_LOG_IN_REQUIRED_*`, cloud save toaster 0x13a12ac,
  Race Teams, LTS/TTC, OMP). No new "please log in" pop-up.
- **Facebook Logout** (decided in #348): 0x15158b0 `bl 0x10bd3d8` (Show)
  on `+0x2e8` → `bl 0x10bd5f0` (Hide).

## 5. Java side and the first-launch prompt

`GooglePlayWorker` start-up (dex, unchanged from PR #349 §6):
`Constructor(clientId, false)` → `InitializeClient` →
`PlayGamesSdk.initialize(appContext)`; `onStart` → `Connect()` →
`GetAutoConnect()` (pref `GooglePlayPrefs/AutoConnect`, default true) →
`SignInSilently` → `GamesSignInClient.isAuthenticated()`.

Smali of the two methods (develified `classes2.dex`):

```
Connect()V, 3 regs
  0000 const-string v0, "Connect()"; CC_TRACE
  000e const/4 v0, 0; sput-boolean v0, m_bSignInFlow
  0014 invoke-static GetAutoConnect()Z; move-result v0
  001c if-nez v0, :signin
  0020 const-string v0, "Autoconnecting to googleplay disabled by user"; CC_TRACE
  002a invoke-static CompleteInitialPhase()V
  0030 return-void
  :signin …  SignInSilently()

InitializeClient(Ljava/lang/String;Z)V, 4 regs
  …  sput-boolean v3, m_bDisablePopups
  0022 invoke-static {v2}, PlayGamesSdk;->initialize(Landroid/content/Context;)V
  0028 return-void
```

The game's own code only asks silently. A visible prompt on a fresh
install is therefore either the tutorial screen (§4, removed by 0xcd77e0)
or the Play Games SDK's own automatic sign-in after `initialize` (not
checked; #348 asks for a screenshot and logcat).

## 6. Patch options

### 6.1 Native (one lib tool, proposed name `rr3_no_gplay.py`, v1)

All sites `rr3_patch_sites.py find`: **free** (2026-11-06).

| Part | Site | Develified | New | Effect |
|---|---|---|---|---|
| `ui` | 0xcd77e0 | `a8 94 00 d0` adrp x8 | `00 00 80 52` mov w0,#0 | "Google Play enabled" false: Settings Sign in, tutorial GP button, login pop-up GP, achievement-screen GP all skip |
| `ui` | 0xcd77e4 | `08 ed 42 f9` ldr | `c0 03 5f d6` ret | |
| `unlock` | 0x1cab244 | `f7 0f 1c f8` str x23,[sp,#-0x40]! | `c0 03 5f d6` ret | `AndroidGooglePlayWorker::UnlockAchievement` returns at once: no Java unlock, new or replayed |
| `fblogout` | 0x15158b0 | `ca 9e ee 97` bl 0x10bd3d8 | `50 9f ee 97` bl 0x10bd5f0 | Facebook Logout hidden (#348 decision) |
| `keep` (only after §7 confirms) | 0x1d0a638, 0x1d0a678 | `3f 1c 00 71` cmp w1,#7 | `c0 03 5f d6` ret | Event 7 no longer empties the unlocked list: no re-award, game pop-up and Google alike |

- `ui` alone stops the visible native Google Play UI but not the Java
  start-up (silent sign-in) or unlock calls.
- `unlock` alone stops every achievement call to Google; the in-game
  pop-up stays as long as the list is wiped.
- `keep` is the real fix for the re-award if §3.2 is the cause. It also
  stops any reward tied to an unlock from being paid again (whether one
  is paid is not traced). Risk: if event 7 really
  is "a different player logged in", a phone shared by two accounts would
  keep the first account's unlocks; for us there is one account per phone.
- Optional: 0x1cab318 (ShowAchievements) and 0x1cab3a0 (ResetAchievements)
  → `ret`, if anything still shows a Google achievements button.

### 6.2 Dex (Java start-up; one tool per feature, same baksmali folder as `rr3_attest_dex.py`)

Proposed `rr3_gplay_dex.py` v1 (`gplay-dex@v1`), on `GooglePlayWorker.smali`:

1. `InitializeClient`: remove `invoke-static {v2}, PlayGamesSdk;->initialize`
   → no SDK auto sign-in, no Play Games network at start.
2. `Connect`: go straight to the "disabled by user" block
   (`CompleteInitialPhase`, `return-void`), so `SignInSilently` never runs.
3. `UnlockAchievement`, `ShowAchievements`: `return-void` at the top
   (guards if the lib part is missing; without `initialize`,
   `PlayGames.getAchievementsClient` must not be reached).

`CompleteInitialPhase` still runs, so native code waiting for the initial
phase isn't blocked. A separate tool (not an `rr3_attest_dex.py` option):
different feature, own version, and `rr3_attest_dex.py` stays the
attestation tool. Both work on the same `baksmali d` folder before
`smali a`.

**Native vs dex:** the lib parts are enough for the re-award (`keep`,
`unlock`) and the Settings/tutorial buttons (`ui`). The dex is only needed
for Google's own start-up (silent sign-in, possible SDK prompt). Doing
both removes Play Games entirely.

## 7. Tests that settle it (no build)

On the phone with b50, PC with adb, game online:

```
adb logcat -c
adb logcat -v time > rr3-ach.txt
```

Start the game online, wait for the pop-up, stop with Ctrl+C. Then:

```
grep -E "Found Unlocked achievement|Member changed|AchievementManager Save|Unlocking Achievement with id|Attempting to unlock|signin|SignIn|GooglePlayWorker" rr3-ach.txt
```

- `CC: Found Unlocked achievement with id: …` lines at load, then `CC:
  Member changed`, `CC: AchievementManager Save`, then `CC: Unlocking
  Achievement with id: …` for the same ids → §3.2 confirmed: the list is
  wiped and rebuilt; `keep` fixes it.
- `Attempting to unlock Achievement:` **without** `CC: Unlocking …` → a
  replay (§2) to Google; `unlock` fixes it.
- Any `signin complete` / `OnPlayGamesLoggedIn`-style line → Play Games
  does sign in on a re-signed APK (§3.4 wrong).

The **devel-signed test** Tom was asked about doesn't separate anything:
devel's key isn't EA's either, so Play Games behaves the same. The logcat
above is the test to run instead.

## 8. Untested assumptions

- ~~Event 7 = the auth "member changed" event~~: wrong, traced in §3.3
  (social authenticator changed). Still untraced: which call, if any,
  logs the Facebook user out at every start.
- A re-signed APK can't sign in to Play Games (§3.4).
- The pop-up Tom sees is the game's own `Achievement Unlocked`.
- Nothing else needs 0xcd77e0 true (three of its callers are not
  identified).
- Without `PlayGamesSdk.initialize`, no remaining Java path reaches a
  `PlayGames.get*Client` call once `Connect`, `UnlockAchievement` and
  `ShowAchievements` are cut (`Login(J,Z)` and `LoadCurrentPlayer` are
  reached only from sign-in UI / a successful sign-in).
