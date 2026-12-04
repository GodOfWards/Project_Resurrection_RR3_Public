---
layout: page
title: Getting Started
show_in_topbar: false

padonce_amount: 30px
padtwice_amount: 60px
padthrice_amount: 90px

0-name: Prerequisites
0-handle: "0-prerequisites"

1-name: Installation
1-handle: "1-installation"

11-name: Instructions
11-handle: "11-instructions"

12-name: How to restore your save files/insert custom ones
12-handle: "12-how-to-restore-your-save-filesinsert-custom-ones"

13-name: Installing on iPhone (iOS)
13-handle: "13-installing-on-iphone-ios"

2-name: Potential Issues and Solutions
2-handle: "2-potential-issues-and-solutions"

22-name: Game Crash / Unexpected Error
22-handle: "22-game-crash--unexpected-error"

23-name: Why aren't the saves working?
23-handle: "23-why-arent-the-saves-working"

24-name: Where do I Put Custom `crew.bin` and `car.repairs.nct`?
24-handle: "24-where-do-i-put-custom-crewbin-and-carrepairsnct"

25-name: Getting an "Out of memory" Error Upon Startup
25-handle: "25-getting-an-out-of-memory-error-upon-startup"

251-name: Why
251-handle: "251-why"

252-name: The Fix
252-handle: "252-the-fix"

26-name: Can't access online (or asset downloads)
26-handle: "26-cant-access-online"

261-name: Common solutions
261-handle: "261-common-solutions"

262-name: Network issues and solutions
262-handle: "262-network-issues-and-solutions"
---

*Disclaimer: If you already have a copy of the game, please back up the folder `Android/data/com.ea.games.r3_row/files/doc` before installing. It holds your save (`character.2.dat`) and your login key (`prr_secret.dat`); copy the whole folder somewhere safe. Never share `prr_secret.dat`: anyone with it can log in as you.*

**Playing on iPhone?** The iOS installation is in the [iOS public beta guide](/ios/) (see also [1.3](#{{ page.13-handle }})).

**Something not working?** Check the [Known issues](/known-issues/) first.

---

# Table of contents

| Section | Name |
| ------- | ---- |
|    0    | [{{ page.0-name }}](#{{ page.0-handle }})     |
|    1    | [{{ page.1-name }}](#{{ page.1-handle }})     |
|   1.1   | [{{ page.11-name }}](#{{ page.11-handle }})   |
|   1.2   | [{{ page.12-name }}](#{{ page.12-handle }})   |
|   1.3   | [{{ page.13-name }}](#{{ page.13-handle }})   |
|    2    | [{{ page.2-name }}](#{{ page.2-handle }})     |
|   2.1   | [{{ page.22-name }}](#{{ page.22-handle }})   |
|   2.2   | [{{ page.23-name }}](#{{ page.23-handle }})   |
|   2.3   | [{{ page.24-name }}](#{{ page.24-handle }})   |
|   2.4   | [{{ page.25-name }}](#{{ page.25-handle }})   |
|  2.4.1  | [{{ page.251-name }}](#{{ page.251-handle }}) |
|  2.4.2  | [{{ page.252-name }}](#{{ page.252-handle }}) |
|   2.5   | [{{ page.26-name }}](#{{ page.26-handle }})   |
|  2.5.1  | [{{ page.261-name }}](#{{ page.261-handle }}) |
|  2.5.2  | [{{ page.262-name }}](#{{ page.262-handle }}) |

---

<style>
.leftpadonce {
    padding-left: {{ page.padonce_amount }}
}
.leftpadtwice {
    padding-left: {{ page.padtwice_amount }}
}
.leftpadthrice {
    padding-left: {{ page.padthrice_amount }}
}
</style>

# 0) {{ page.0-name }}

First of all, before anything, you need to know that installation is extremely simple now thanks to our newest release.

Now, you need to have one of these to be able to back up your saves or repair your game if anything happens:

  - Shizuku with Termux on the phone (its activation is extremely simple): [Shizuku and Termux setup](/termux/)

  - Or a Windows PC with ADB: [ADB from a Windows PC](/adb/)

  - Or Shizuku with any file manager that supports it

*note: if your phone is Android 10 or lower, you dont need Shizuku or a PC: a normal file manager can open `Android/data`*

Project Resurrection is open source: our docs and tools are in the [public repository](https://github.com/GodOfWards/Project_Resurrection_RR3_Public).

# 1) {{ page.1-name }}

<h3 class="leftpadonce" id="{{ page.11-handle }}"> 1.1) {{ page.11-name }} </h3>
<div class="leftpadonce" markdown="1">
First of all, you will need to download our custom APK from <a href="https://rr3-apk.example.org/rr3-b62.apk">here</a> (which includes all the features listed in <a href="/docs"> this documentation</a>)

In case you dont have any installed assets already, you should be good to go with just waiting for the game to grab the assets from our custom CDN server.

If you have already installed a Project Resurrection APK before, or `develified.apk`, you can just install it by updating with no additional setup needed. **Don't uninstall first, and never use "Clear data"**: that makes a new login key and the server won't recognise your phone (Player ID shows `CCDI0`).

Coming from **EA's Play Store game (14.0.1)** with its game data already downloaded? [Move from EA's game](/migrate/) keeps that data, so you don't download it again.

However, if you have a copy of the game signed by someone else installed (for example EA's Play Store game), our custom APK cannot be installed on top of it due to signature conflicts. Then:

1. Back up your whole `files/doc` folder <a href="#{{ page.12-handle }}"> (1.2) </a>.
2. Uninstall the game and install our APK.
3. Open the game once **in airplane mode** (so it creates its folders without going online), then close it.
4. Copy the files from your backup into the new `files/doc` folder <a href="#{{ page.12-handle }}"> (1.2) </a>, then turn airplane mode off.
</div>

<h3 class="leftpadonce" id="{{ page.12-handle }}"> 1.2) {{ page.12-name }} </h3>
<div class="leftpadonce" markdown="1">
First, you would need to have Shizuku already activated (or a PC with ADB) if you have Android 11+ due to its limitations on standard user's access to the `/Android` folder. (FYI: Its installation and activation is extremely simple: [Shizuku and Termux setup](/termux/), or [ADB from a Windows PC](/adb/))

After that, go to `/Android/data/com.ea.games.r3_row/files/doc` and locate a file called "character.2.dat". This is your save file. Next to it is `prr_secret.dat`, your login key.

Copy the whole `doc` folder somewhere else before uninstalling your current build <a href="#{{ page.11-handle }}"> (1.1) </a>. To restore it, copy the files back **into** the game's existing `doc` folder; don't delete or replace the folder itself, or later save copies can come out empty. You can also overwrite `character.2.dat` with a custom one.

Step-by-step commands: [Shizuku and Termux setup](/termux/) (Parts 5 and 6) or [ADB from a Windows PC](/adb/) (Parts 4 to 6).

However, a custom save might cause many problems regarding offline and potentially online functionability. You generally dont need those at all since you can do almost anything you need from a custom save file via our implemented Debug Menu (see <a href="/docs"> this documentation </a> to learn more)
</div>

<h3 class="leftpadonce" id="{{ page.13-handle }}"> 1.3) {{ page.13-name }} </h3>
<div class="leftpadonce" markdown="1">
The iPhone version is a public beta, installed from a Windows PC. The download for your iPhone and every step are in the **[iOS public beta guide](/ios/)**.

Every 7 days the app stops opening: install it again the same way, with the **same Apple account**, and your progress stays.
</div>

# 2) {{ page.2-name }}

<h3 class="leftpadonce" id="{{ page.22-handle }}"> 2.1) {{ page.22-name }} </h3>
<div class="leftpadonce" markdown="1">
*Disclaimer: updating to the latest APK normally fixes this; use the steps below only as a last resort. If you reinstall, back up `files/doc` first ([1.2](#{{ page.12-handle }})).*

1: Go to `Android/data/com.ea.games.r3_row/files/.depot/`

2: Delete the `eds` and `feats` folders

3: Relaunch RR3
</div>

<h3 class="leftpadonce" id="{{ page.23-handle }}"> 2.2) {{ page.23-name }} </h3>
<div class="leftpadonce" markdown="1">
1: Go to `Android/data/com.ea.games.r3_row/files/doc/`

2: Delete `character.2` with `.0/.bak`

3: Delete `TempSaveGame.dat`

4: Go to `Android/data/com.ea.games.r3_row/files/.depot/`

5: Delete `character.2` with `.0/.bak`

6: Then paste your `character.2.dat` into `Android/data/com.ea.games.r3_row/files/doc/` (don't touch `prr_secret.dat`)

Save copies come out as 0 bytes or "Permission denied"? See [Shizuku and Termux setup](/termux/), Part 6.
</div>

<h3 class="leftpadonce" markdown="1" id="{{ page.24-handle }}"> 2.3) {{ page.24-name }} </h3>
<h4 class="leftpadonce"><a href="https://mega.nz/file/J6pD3I6a#pUaeCFPtbb2sacShg0H5_6BJfRGXdc2jBujWV_sTyJE"> crew.bin </a></h4>
<div  class="leftpadonce">Put into `Android/data/com.ea.games.r3_row/files/.depot/`</div>

<h4 class="leftpadonce"><a href="https://mega.nz/file/wrZQ2KaB#I7u9fmL38gmlB6Q4tS6qYSex0Qrs_7_qIbeKiMwCUsg"> car.repairs.nct </a></h4>
<div  class="leftpadonce">Put into `Android/data/com.ea.games.r3_row/files/.depot/vehicle/data/`</div>

<h3 class="leftpadonce" id="{{ page.25-handle }}"> 2.4) {{ page.25-name }} </h3>
<h4 class="leftpadtwice" id="{{ page.251-handle }}"> 2.4.1) {{ page.251-name }} </h4>
<div class="leftpadtwice">This usually happens because your device doesn't have enough RAM to run the game.</div>

<h4 class="leftpadtwice" id="{{ page.252-handle }}"> 2.4.2) {{ page.252-name }} </h4>
<div class="leftpadtwice" markdown="1">
Restart your device:

The quickest fix for memory leaks. Shut your phone or tablet down completely and turn it back on to clear the system cache and free up RAM.


Clear the App Cache (Android):

Go to Settings > Apps > Real Racing 3 > Storage and tap Clear Cache.

**Never tap Clear Data / Clear Storage:** it deletes your save and your login key.


Reinstall the Game:

If the error persists, corrupted game files might be causing the memory leak. Back up your whole `files/doc` folder ([1.2](#{{ page.12-handle }})), uninstall the game, reinstall it, and put the folder's files back before going online ([1.1](#{{ page.11-handle }})).


Close Background Apps:

Make sure no other resource-heavy apps (such as social media or video streaming) are running in the background while you play RR3.


Clear Google Play Services Cache (Android):
Go to Settings > Apps > Google Play Services > Storage and tap Clear Cache.
Why: corrupted account syncing at startup often triggers memory allocation crashes.

Force Stop and Restart/Kill App:
Swipe the game away from your recent apps.


Force Stop:

Go to Settings > Apps > Real Racing 3 > Force Stop, then open the game again.
</div>

<h3 class="leftpadonce" id="{{ page.26-handle }}"> 2.5) {{ page.26-name }} </h3>
<h4 class="leftpadtwice" id="{{ page.261-handle }}"> 2.5.1) {{ page.261-name }} </h4>
<div class="leftpadtwice" markdown="1">
- Force stop the game in Android settings
- Clear the game's cache (not its data)
- Redownload the APK from the same link, in case there was an update ([1.1](#{{ page.11-handle }})), and install it over the old one with **Update**
- Player ID shows `CCDI0`? See [Known issues](/known-issues/)
- The download never finishes? Install the game data by hand: [Manual install](/manual-install/)
</div>

<h4 class="leftpadtwice" id="{{ page.262-handle }}"> 2.5.2) {{ page.262-name }} </h4>
<div class="leftpadtwice" markdown="1">
If you tried the steps above and they didn't work, the problem is your connection to the server, which can come from ISP blocks or restrictions in general.

- If you use mobile data, switch to Wi-Fi: mobile providers often restrict certain ports.
- Turn off VPN, Private DNS and the 1.1.1.1 / WARP app, then force stop and reopen the game. If your provider blocks the server, the opposite can help: try a VPN.
- Change your DNS in your phone's network settings.
- Or maybe there's no problem at all, and the server is just slow to respond.
</div>
