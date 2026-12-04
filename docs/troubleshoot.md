# Troubleshooting for players

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Source of the PRR site's player page `/troubleshoot`
([website/troubleshoot.markdown](website/troubleshoot.markdown), the same
text). Written for players fixing things themselves. The helpers' version,
with what to ask and when to escalate, is
helpers-guide.md (site: `/staff-troubleshoot`,
unlisted). State: Android **b62-stable**, iPhone **i13-beta**
(2026-11-28).

<!-- page starts -->
Something not working? Find what you see below and try the steps **in
order**. Most problems are fixed by the first or second step.

**Check [Known issues](/known-issues/) first:** if your problem is listed
there, it says what to do and whether a fix is coming.

**Golden rules** (they prevent the most common problem):
- Update by installing the new APK **over** the old one (**Update**).
- **Never uninstall** the game and **never use "Clear data" / "Clear
  storage"**: that deletes your login key and the server stops
  recognising your phone.
- Back up your `files/doc` folder now and then
  ([Shizuku and Termux](/termux/), Part 5, or [ADB from a PC](/adb/),
  Part 4). **Never share `prr_secret.dat`** from that folder: it is your
  login.

## 1. Before anything: two things to look at
{: #1-before-anything}

In the game, open **Settings**:
- **Build:** the version line reads `Real Racing 3 14.0.1 [PRR b62-stable]`.
  The part in brackets is your build. No `[PRR …]` at all: it's not one of
  our builds; install ours from [Getting Started](/getting_started/).
  An older `PRR` build: update first ([site.example.org/update](https://site.example.org/update)),
  it fixes many problems by itself.
- **Player ID:** a number means you're connected. `CCDI0` (or `CCDIO`)
  means our server isn't answering your phone: section 2.

## 2. My Player ID shows `CCDI0`
{: #2-ccdi0}

`CCDI0` doesn't mean your account is gone. It means the server didn't
accept your phone this time. Work down the list:

1. **A short one that fixes itself.** If you haven't played for a day or
   more, the first try can fail. Wait a minute on the main menu.
2. **Restart the game properly.** Android **Settings → Apps → Real
   Racing 3 → Force stop** (swiping it away isn't enough). Open it, wait
   about 30 seconds on the main menu. Still `CCDI0`: force stop and open it
   once more.
3. **Old build?** Only b57, b61 and b62 can connect. Update to the latest
   build by installing it over the old one.
4. **Did you reinstall, or use Clear data?** That made a new login key.
   - If you have a backup of `files/doc` from one of our builds: close the
     game, put the backup's files back into `files/doc`
     ([Shizuku and Termux](/termux/), Part 5, or [ADB](/adb/), Part 5), and
     open the game.
   - No backup, on b57 or newer: step 2 usually fixes it by itself (once a day).
   - Still `CCDI0`: ask for a **login key reset** (section 10). Give your
     in-game username, phone model and the time. After it's approved,
     force stop and reopen. If your progress looks old: **Cloud save →
     Restore**.
5. **Is the game in Dual Apps, Second Space, App Twin, Secure Folder or a
   work profile?** Install and play it in the phone's normal space.
6. **Rooted with Tricky Store, a keybox or Play Integrity Fix?** Take
   Real Racing 3 (`com.ea.games.r3_row`) off the module's target list,
   then force stop and reopen.
7. **Where did your APK come from?** Only our official APK works. An APK
   you or an "APK editor" signed again is refused, and it would make you
   a new player. Install ours from [Getting Started](/getting_started/)
   (back up `files/doc` first if Android says "package conflict").
8. **Network:** switch Wi-Fi ↔ mobile data; turn off VPN, Private DNS and
   the 1.1.1.1 / WARP app. Then force stop and reopen.
9. Still `CCDI0`: ask for help (section 10) with your phone model and
   Android version. Some phones (very old ones, possibly some without
   Google services) can't prove the game is ours; the team can check.

## 3. Download stuck, or "Download Error"
{: #3-downloads}

1. **Network:** switch Wi-Fi ↔ mobile data; turn off VPN, Private DNS and
   1.1.1.1 / WARP. Retry.
2. **Space:** the game data needs several GB. Free up space and retry.
3. **Old build:** builds before b46 download from EA's servers, which are
   gone. Update to the latest build.
4. **Slow connection:** a slow download can take a while but now finishes.
   Retry on a faster network if it keeps failing.
5. **Never finishes:** put the game data on by hand:
   [Manual install](/manual-install/).
6. **Installed from a data zip** and textures are missing: the zip must
   match your phone's GPU ([Manual install](/manual-install/), Part 1).
7. Always the same file fails: ask for help (section 10) with the file
   name from the error.

## 4. I can't log in on the website
{: #4-website-login}

**From the game:** **Settings → PRR Friends / Login** (bottom row) opens
the site already logged in.
- **Nothing happens:** the game isn't connected yet (`CCDI0`): section 2.
- **"Login failed" page:** set your phone's date and time to
  **automatic**, wait for the next minute and tap **once**.
- **After a reinstall:** your login key changed; the failed login asks
  for a reset, which an admin approves. Then force stop and reopen.
- The login lasts until the game restarts (12 hours at most). Tap again
  for a new one.

**From a PC or the browser:**
1. Open [site.example.org](https://site.example.org), tab **Friends**,
   type your **member ID** and tap **Request code**.
2. **Close and reopen the game.** A popup shows `PRR login code:
   XXXX-XXXX`.
3. Type the code on the site within **15 minutes**. It works once; the
   login lasts 30 days.

3 code requests a day; too many wrong codes lock you out for 15 minutes.
**Type the code only on site.example.org. Never share it: nobody from the
team will ask for it.** Your member ID is on the site once you're logged
in (from the game), and in the login-code popup.

## 5. Online races
{: #5-online}

- **No Online Multiplayer card, and no Race Teams card, but the Weekly
  Time Trial card is there** (or other players show as "Anonymous
  Racer"): the game thinks you're under age, from the birth year you gave
  when it asked your age. To answer the question again:
  1. **Back up** your game folder first
     ([Shizuku and Termux](/termux/), Part 5, or [ADB](/adb/), Part 4).
  2. Android **Settings → Apps → Real Racing 3 → Storage → Clear
     storage**. This deletes the game's folder too: **never do it without
     the backup**.
  3. Put the backup back **before** you open the game.
  4. Open the game and enter your **real** date of birth.

  Still missing? Ask for help (section 10). These steps are new and not
  confirmed on every phone yet.
- **No Online Multiplayer card** (Race Teams is there): update to the latest
  build, set date and time to automatic, restart the game. Still missing: ask for
  help with a screenshot of the Event Map.
- **The card says "no event":** usually `CCDI0`: section 2.
- **Crash on the card, or "version error":** a new car group just arrived.
  Close and reopen the game once.
- **Can't get into races on mobile data:** use Wi-Fi with VPN and WARP
  off. Open the game, let it connect, then go online within 15 minutes.
- **Cars drive through each other:** normal in most races. Opponents are
  "ghosted", as in EA's online races. Car contact is on only in some weeks
  or car groups, and only when every phone in the room is on b61 or b62:
  one older build or an iPhone, and everyone is ghosted.
- **Results:** **Left** = that player quit. **DNF** = they never
  finished, or their time was impossible. An **empty time** means they
  were still racing when you finished: it appears on the
  [dashboard](/dashboard/) a few minutes later. A car jumping next to the
  leader after someone quits doesn't change results.
- **Club championships (new):** see
  [Game Documentation](/docs/#316-clubs-and-championships). *Not
  confirmed in game yet.*
  - **Can't register** ("open RR3 once, then try again"): the server hasn't
    seen your phone since it last restarted. Open RR3 once and let it
    connect, then try again on the website.
  - **Can't register, or "You can't race club rounds yet":** you need
    Android b62 or later (an iPhone build with our car groups and car
    contact). Update from [Getting Started](/getting_started/).
  - **Left out of a round** (popup "Update to b62 to race club rounds"):
    your phone was on an older build when the room opened. Update to b62
    or later before the next round.
  - **"Your game hasn't loaded the data update with this championship's
    cars yet"** when registering, or left out of a round with a popup
    saying to load the data update: the championship uses one of our car
    groups, and your phone doesn't have it yet. Start RR3, accept the
    download, then close and restart RR3. Register again on the website.
  - **Round "not held":** too few drivers were in the room at the start
    (it needs half the entry list + 1). Nothing was scored; the club may
    give it a new date.
  - **I don't see the round in ROOMS:** it shows only to the drivers
    registered for that championship, from 24 hours before the start, and
    you can join it only once its room is open (15, 30 or 60 minutes
    before). Check on the website that you're on the entry list, and use
    the ROOMS tab, not the website's Join.
  - **The time looks wrong:** the game shows times in **UTC**; the website
    shows them in your local time too.

## 6. My time disappeared, or others can't see it
{: #6-times}

- **Your time is being checked.** The server holds a time that looks
  unusual (much faster than others, under the track's minimum, a WTT ghost
  not arrived yet, a car's PR different from most players', or not from
  our builds). You still see it; others see your previous best. WTT gold
  waits while it's held.
- Some holds lift by themselves (when others get close, or the ghost
  arrives); the rest are checked by an admin. If you think your time is
  fair and it stays held, ask for help (section 10); a video of the run
  helps.
- **A WTT raced outside its week** (or with the phone's date changed)
  shows normally but earns **no gold**.
- **Clear your own time** (b57 or newer, i13 or newer): debug menu (triple-tap a screen
  corner) → category **PRR** → **Clear my time (tap)**, then tap the event
  in a career event list, and **Yes**. Or **Clear ALL my times**. Undo on
  the [dashboard](/dashboard/) within 24 hours: **My races → My times**.
  10 clears a day. The WTT/TTC cards may not take the tap: use **Clear
  ALL** from a career event.
- **Race Selector Time Trial ends after one lap:** update to the latest build. Race
  Selector times aren't on the online leaderboards.

## 7. Saves
{: #7-saves}

- **Back up:** copy the whole `Android/data/com.ea.games.r3_row/files/doc`
  folder. On Android 11+ that needs Shizuku ([Shizuku and Termux](/termux/))
  or a PC ([ADB](/adb/)).
- **Restore:** close the game, copy the files **into** the existing `doc`
  folder (never delete or replace the folder itself).
- **Save copies come out 0 bytes, or "Permission denied":**
  [Shizuku and Termux](/termux/), Part 6.
- **Saves not working after putting one in:** see
  [Getting Started](/getting_started/), section 2.2.
- **Events, WTT or Seasons dates wrong after a mod:** the mod replaced
  `events.dat`. Ask for help (section 10) for our file.
- Edited saves (huge money, everything unlocked) still connect, but times
  can be held or rejected.

## 8. The game crashes or closes
{: #8-crashes}

1. **Update** to the latest build (install over the old one).
2. **Restart the phone**, close other heavy apps, free up storage.
3. **Clear the cache only:** Settings → Apps → Real Racing 3 → Storage →
   **Clear cache** (never Clear data).
4. More fixes: [Getting Started](/getting_started/), sections 2.1 and 2.4.
   **Stuck on the EA logo** on an unfolded foldable or a big tablet
   (Android 16 and later): hold it sideways, or **Settings → Display →
   Aspect ratio → Real Racing 3 → 16:9**. b62 should fix it (not confirmed yet).
5. Still crashing: ask for help (section 10) with what you were doing
   when it closed.
   - **On b61 and later** the game writes its own crash report: start the
     game once more, then send the newest `Download/RR3/rr3-crash-….zip`
     (no Shizuku or PC needed).
   - On older builds the team may ask for a crash log
     ([Shizuku and Termux](/termux/), Part 7, or [ADB](/adb/), Part 7).
   - Send logs only to the team, in private. Delete them from the phone
     afterwards: a log recorded with an older version of those pages could
     grow to gigabytes.

## 9. iPhone
{: #9-iphone}

- **Current build: i13-beta** (`PRR i13-beta` in Settings). Older iPhone
  builds than i13 can't connect: install i13 ([iOS guide](/ios/)).
- **The app stops opening after 7 days:** free Apple certificates expire.
  Re-sign it with the **same Apple ID and tool**, and back up first.
  Re-signing with another Apple ID makes you a new player; ask for help to
  move your old account back.
- **Online races:** in some weeks iPhones get a different car group than
  Android, and car contact stays off in a room with an iPhone.
- **Clear my time** is in the debug menu (**PRR**), as on Android.

## 10. Still stuck? Ask for help
{: #10-help}

Make a **help post** on our
[Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997),
or a **bug report** if something in the game is broken. Put it all in
one post:

```
Problem: <one line, e.g. CCDI0 since yesterday>
Build: PRR b62-stable      (from Settings)
Phone: <model>, Android <version>
Username: <your in-game name>
When: <date, time, time zone>; every time or once?
What changed just before: <updated / reinstalled / cleared data / mod / root / VPN>
Already tried: <the steps from this page>
Screenshots: <attached>
```

**Never post these**, not even in a help post (anyone could use them):
- `prr_secret.dat`, save files (`character.2.dat`) or whole `files`
  folders;
- phone IDs (Android ID, serial, IMEI), IP addresses, the output of
  `adb devices`;
- login codes from the game's popup.

If the team needs any of these, they ask you **in private**.
