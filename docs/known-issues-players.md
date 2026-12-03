# Known issues (for players)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Problems we already know about, what you can do meanwhile, and whether a
fix is on the way. For the PRR site (`/known-issues`, source
[website/known-issues.markdown](website/known-issues.markdown)). **As of
2026-11-28**, Android build **b62-stable**, iPhone build **i13-beta**.

Your problem isn't here? See the troubleshooting guide
([troubleshoot.md](troubleshoot.md), on the site at
<https://site.example.org/troubleshoot/>) or ask on the
[Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997).

**What the status means:**
- **Fixed:** update to the build named, or nothing to do (fixed on our
  server).
- **Fix coming:** the fix is made but not out yet.
- **Workaround:** no fix yet, but you can do this instead.
- **Known:** no fix yet. We know about it.
- **Not a bug:** works like this on purpose.

Kept up to date by the team from
[analysis/known-issues.md](../analysis/known-issues.md). Not every item is
confirmed on every phone.

## Android

### Connecting (Player ID shows `CCDI0`)

| What you see | What to do | Status |
|---|---|---|
| `CCDI0` after reinstalling, or after Clear data / Clear storage | On b57 or newer: force-stop the game (Settings → Apps → Real Racing 3 → Force stop), open it, wait 30 s; repeat once. Still `CCDI0`, or on an older build: ask a helper for a login key reset | **Fixed in b57** for most phones (once a day) |
| `CCDI0` that stays for the whole session, often right after our server restarted | Force-stop and reopen the game | **Known** |
| Refused when the game runs in Dual Apps, Second Space, Secure Folder or a work profile | Install and play in the phone's normal space | **Workaround** |
| Refused on a rooted phone with Tricky Store or a keybox module | Take Real Racing 3 off the module's list, force-stop, reopen | **Workaround** |
| Some phones can never connect (very old phones, possibly some Huawei phones without Google services) | Tell a helper your phone model and Android version | **Known** |
| An older build can't connect (only b57, b61 and b62 can) | Update to the latest build, installing over the old one with **Update** | **Not a bug** |
| The update popup's **Update Now** opens a dead Play Store page (b57) | Use the link written in the popup's text instead | **Fixed in b61+** |
| A re-signed or "APK editor" copy is refused, or you became a new player after switching APK | Only our official APK works. Back up, install the latest build, restore your data including `files/doc` | **Not a bug** |
| New phone or factory reset: you're a new player, old times and name gone | Ask a helper: an admin can move your old player to the new phone | **Workaround** |

### Downloads

| What you see | What to do | Status |
|---|---|---|
| Update pack slow, or stuck near 99.9 % and starting again | Wait and retry; switch Wi-Fi ↔ mobile data; turn off VPN, Private DNS, 1.1.1.1/WARP | **Partly fixed**, faster downloads coming |
| "Download Error" on busy nights | Retry later | **Workaround** |
| Builds before b46 can't download anything | Update to the latest build | **Fixed in b57** |
| After a mod: WTT, LTS or Seasons dates wrong or missing | The mod replaced `events.dat`. Ask a helper for our file | **Workaround** |
| "Download All" / "Check for Asset Updates" may bring back an old EA file | Avoid them if everything works | **Known** (not confirmed) |

### Online multiplayer (OMP)

| What you see | What to do | Status |
|---|---|---|
| Can't get into races on mobile data | Mostly fixed. If it still happens: home Wi-Fi, VPN and WARP off | **Fixed** for most |
| Cars drive through each other | Normal in most races (ghosted). Car contact is on in some weeks or car groups, only when every phone in the room is on b61 or b62 | **Partly fixed** (not confirmed yet) |
| A player who quit jumps next to the leader | Doesn't change results | **Fix coming** |
| Crash on the OMP card, or "version error", right after a new car group | Close and reopen the game once | **Workaround** |
| No OMP card and no Race Teams card, but the Weekly Time Trial card is there (or other players show as "Anonymous Racer") | The game's age check thinks you're under age (wrong birth year). Back up, Clear storage, put the backup back, enter your real birth date ([troubleshoot.md](troubleshoot.md), section 5) | **Workaround** (steps not confirmed yet) |
| Finishing more than 5 minutes after the winner may give DNF; quitting right after the line may lose the win | Stay until the results screen | **Known** |
| Hitting a wall slows the car a lot | — | **Known** (the 5 s wall penalty is gone) |
| The lobby can wait forever | Leave and join again | **Known** |
| ROOMS tab (b62): **JOIN** does nothing | That room hasn't opened yet: try again closer to its start | **Not a bug** |
| Race Teams: can't join a private team; the team wall, invites, join requests and team challenges keep loading | Join a public team | **Known** |
| Disqualified after standing still for 10 s | Keep moving | **Not a bug** (game rule) |
| Car select shows your upgraded PR | The race itself uses the stock car | **Known** (display only) |
| The OMP card's REWARD always shows 0 | — | **Known** (display only) |

### Time Trials, WTT and leaderboards

| What you see | What to do | Status |
|---|---|---|
| Your time vanished for others, or WTT gold not paid | The server held the time for a check. An admin approves or rejects it; a video of the run helps | **Not a bug** |
| An honest WTT time in a stock car is held | It waits for an admin | **Known** |
| WTT card and page show an empty board until you open the event | Start the event and quit, then look again | **Workaround** |
| View Cars (in a leaderboard row's menu) gives a connection error | — | **Known** |
| Race Selector Time Trial ended after one lap | Update to the latest build | **Fixed in b57** |
| Race Selector ghost and live delta wrong on another track | — | **Known** (low priority) |
| Clear my time: the WTT/TTC cards don't take the tap | Use **Clear ALL my times** from a career event | **Workaround** |
| EA's "WINNER… contact r3winner@ea.com" popup | Ignore it, or update to the latest build | **Fixed in b56+** |
| Can't remove your leaderboard name in game | Ask a helper | **Workaround** |

### Career, events and rewards

| What you see | What to do | Status |
|---|---|---|
| Old Season rounds: top VP rewards (cars, rims, livery) can't be reached | The cars are in the showroom to buy. Rims and livery: no way yet | **Workaround** (cars only) |
| Seasons LTS locked behind their round or a 7-day timer | Every LTS is open now, Seasons ones included | **Fixed** (on our server) |
| Achievements given again and again | Update to the latest build | **Fixed in b56+** |
| Crash on the main menu at driver level 4 | Update to the latest build | **Fixed** |
| Hot Laps crashes in the Race Selector | It's hidden now (EA removed the mode) | **Fixed** |

### Display, debug menu and install

| What you see | What to do | Status |
|---|---|---|
| `Download/rr3-live.txt` is huge (hundreds of MB or GB), or keeps growing | A log recording from an older version of the Termux page had no size limit. Stop it with `./rish -c 'pkill logcat'` (or restart the phone), delete the file, and use the updated steps ([Shizuku and Termux](/termux/), Part 7) | **Fixed** (new steps) |
| Lap time and speed slide off screen in cockpit view | Set cockpit FOV to 37 or higher | **Workaround** |
| Debug Camera: can't type values; Save Cam Tweaks does nothing | — | **Known** |
| Vinyl layer bar shows only the newest 50 | Up to 300 vinyls work since b56; the bar still shows 50 | **Known** (display only) |
| Party Play asks for two controllers | Debug menu → **Force 2 Players** | **Workaround** |
| Big stutters between mailbox and Race Now in Ghost Challenge | — | **Known** |
| Debug menu AI Skill **Dead**: the AI still drive at normal pace in career events | — | **Fix coming** |
| Unfolded foldable or large tablet (Android 16 and later) stuck on the EA splash | Settings → Display → Aspect ratio → Real Racing 3 → **16:9**, or hold the phone sideways, or play folded | **Fix in b62** (not confirmed yet); workaround meanwhile |
| "Package conflict" when installing | Back up, uninstall, install, restore including `files/doc` ([installing.md](installing.md)) | **Workaround** |
| Save copies are 0 bytes or "Permission denied" after a reinstall | The doc-folder fix in [rish-guide.md](rish-guide.md) (setup: [termux-guide.md](termux-guide.md)) | **Workaround** |

## iPhone

| What you see | What to do | Status |
|---|---|---|
| A new player after re-signing (times, friends, sometimes the save gone) | Always re-sign with the same Apple ID and tool. A helper can ask an admin to move your old player | **Workaround** |
| The app stops opening after 7 days | Free Apple certificates expire: re-sign weekly, or use TrollStore where it works | **Not a bug** (Apple limit) |
| `CCDI0` on an iPhone | Your build isn't allowed. Install i13-beta or newer (allowed: i13 to i15) | **Not a bug** |
| "Download All" stops partway; some LTS and quest events have no pictures | We don't have those iPhone files yet | **Known** |
| Older iPhones with LCD screens (7, 8, SE, XR, 11): missing or blank menu pictures | Use the LCD IPA from the site. Some files are still missing | **Partly fixed** |
| Pack downloads very slow | — | **Known** (fix known, not confirmed done) |
| 274 MB asked again at a start after "all files downloaded" | — | **Known** |
| WTT, LTS, Time Trial Challenges and Seasons don't come back with new dates | Waits for the missing iPhone files | **Known** |
| No cloud-save restore | — | **Not a bug** (for now) |
| Times held for an admin (before 2026-11-15) | Fixed since then. Older held times: ask a helper | **Fixed** |
| Race Selector best time wiped; can't clear your own time | Update to i13 | **Fixed in i13** (not yet tested on an iPhone) |
| Car contact off in a room with an iPhone | — | **Known** |
| iPhones get EA car groups in some weeks | — | **Workaround** on the server |
| Facebook friends and avatars don't work | — | **Not a bug** |
| Some iPhones run badly (16e can't start races; X heavy visuals; older 11/XR/8) | Try the LCD IPA | **Known** |

## Both

| What you see | What to do | Status |
|---|---|---|
| Nobody can sync for a few minutes after our server restarts | Wait a minute and reopen the game | **Fixed** (now about 4 s) |
| Live replay page shows the map mirrored, or quitters as Finished | — | **Fix coming** |
| The site's "online" count misses players who are idle | — | **Known** |
