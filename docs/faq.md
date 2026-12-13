# FAQ: how do I…?

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

Source of the PRR site's `/faq/` page
([website/faq.markdown](website/faq.markdown), the same text). Short
answers for players, with links to the full steps. Written from the
feature docs on 2026-11-26, updated 2026-11-28 for the public build
**b62-stable** and the server of that day (CC v6.72). Features only in
some builds say so; features not on the server are left out until they
are. Unconfirmed steps say so. Keep it current when a build or a server
feature goes public. The full feature list is the site's `/docs/` page
([website/docs.markdown](website/docs.markdown)).

<!-- page starts -->
Short answers to the questions players ask most. Something broken instead?
See [Troubleshooting](/troubleshoot/) and [Known issues](/known-issues/).

**Jump to:** [Getting started](#getting-started) ·
[In the game](#in-the-game) · [Online races](#online-races) ·
[Friends and the website](#friends-and-the-website) ·
[Times and leaderboards](#times-and-leaderboards) ·
[Saves and phones](#saves-and-phones) · [Help](#help)

## Getting started
{: #getting-started}

### What is Project Resurrection? Is it made by EA?
A fan project that brings Real Racing 3 back after EA shut its servers
down: online races, leaderboards, Weekly Time Trials, events, a free
store and more. **Not** made by EA: not affiliated with, endorsed or
supported by Electronic Arts.

### Is Project Resurrection open source?
Yes: our docs, tools and server code are in the
[public repository](https://github.com/GodOfWards/Project_Resurrection_RR3_Public). With them you
can patch your own copy of the game and run your own server
([Host your own server](self-host.md)). The repository doesn't hold EA's game
files (the APK, the game library and the game data), the server's
app-check code or any private server data such as players' accounts.
*(Repo note: the public tree is made by `prr_public_export.py`, which
leaves out the attestation, the updater, private data and PRR hosts:
public-export.md; #1343.)*

### Which version do I have?
Open **Settings** in the game. The version line ends with your build, for
example `[PRR b62-stable]`. No `[PRR …]` at all means it isn't one of our
builds. Only **b57, b61 and b62** can connect; on anything older, update.

### How do I install or update?
Download the APK from [Getting Started](/getting_started/) and install
it. To update, install the new APK **over** the old one (**Update**): your
progress stays. **Never uninstall to update, and never use "Clear data"**:
that deletes your login key and the server stops recognising your phone.
On b62, **Settings → CHECK FOR UPDATES** tells you when a newer build is
out. *Not confirmed in game yet.* Coming from EA's Play Store game with
its data downloaded: [Move from EA's game](migrate.md) keeps the data.

### Can I play on iPhone?
Yes, as a public beta: [iPhone](/ios/). It needs a Windows PC to install,
and you re-install it every 7 days with the **same Apple account**.

## In the game
{: #in-the-game}

### How do I open the debug menu?
Tap **one corner** of the screen **three times, quickly**. The **X** at
the top left closes it. It doesn't open during online races, Time Trials
or limited-time races (Weekly Time Trials, TTC, Seasons). Some entries change your save for good, so back up
first ([Saves and phones](#saves-and-phones)).

### What's in the debug menu?
The parts players use most:
- **Debug Race Selector:** race any track (below).
- **AI:** how hard the opponents are (AI Skill None, Easy, Hard, Dead).
- **Character:** driver levels, **Unlock** (everything, or the next
  series).
- **Time:** move the game's clock (lost when you restart).
- **Car**, **Car Market**, **Customisation:** cars, upgrades, liveries.
- **Career → … → Reset Events** (b62): replay a whole series from scratch.
- **Championships → … → Add VP:** for Seasons rounds that can't reach
  their rewards.
- **PRR:** our own switches: **Offline**, **Pin date**, **Clear my time**,
  **Log**, **Old soundtrack**.

What every entry does: [Game Documentation](/docs/), section 4.

### How do I race any car on any track?
Debug menu → turn **Debug Race Selector** ON → close the menu. A white
**Σ** button appears on the career screen. Tap it, pick the track, the
laps and the race type, and go. You race your **current car** (set it with
**Set As Current Car**). Selector times don't go to the online
leaderboards.

### How do I race a friend 1-on-1 from the Race Selector (P2P)?
Agree on a track and a number of laps with your friend (on Discord, for
example). Both open the **Σ** Race Selector, pick the **P2P** race type,
the **same track** and the **same laps**, and start at about the same
time. Anyone else who picks the same at that moment joins too. These races
don't count for ratings. *Not confirmed in game yet.*

### How do I play split screen (Party Play)?
Main menu → **Community** (the group-of-people icon) → **PARTY PLAY**.
Each player needs a game controller. With only one, open the debug menu →
**Party Play** → **Force 2 Players**. *Not confirmed in game yet.*

### Why don't Time Trials cost drives, and why don't they end?
On purpose. Time Trials cost no drives, and you keep lapping until you
set a **new best** (it's saved) or quit from the pause menu (nothing is
saved). A lap off the track only cancels that lap.

### Is the store really free?
Yes. Tap **Buy** on any pack, VIP cars included, and it's yours at once.
Prices may show blank; that's normal. After buying a car with R$ or gold
the game offers VIP, which skips the delivery wait.

### Why are cars and upgrades cheaper?
On purpose, to make the game less grindy: cars cost half the gold and
half the M$, M$ upgrades cost half, and skipping a quest goal is free.
R$ prices, rewards and VP are EA's. There's no daily M$ earning limit
either.

### How do I shift gears myself?
On b62: **Settings → Display → HUD → Transmission: Manual**, with a
**tilt** control method. Tap invisible zones on the screen to shift: one
tap, one shift. Where they are for each tilt method (with a picture):
[Game Documentation](/docs/#52-manual-transmission). Wheel and Buttons
stay automatic.

### Can I hear the old music?
It's already on: the game plays RR3's 2013 soundtrack. For EA's newer
songs: debug menu → **PRR → Old soundtrack** OFF. *Not confirmed in game
yet.*

### How do I change my username?
**Settings → CHANGE USERNAME (RESTART REQUIRED)**. Type 3–16 characters
(letters, numbers and `_ - . ! ? ~ + * #`, no spaces), confirm, then
**restart the game**. Names are unique.

### Can I play offline?
Yes. Debug menu → **PRR → Offline (restart)** ON, then restart the game.
To go back online: OFF and restart. Offline, nothing online works
(leaderboards, online races, friends, mail), and your Time Trial times stay
on the phone. **Pin date** keeps you on one Weekly Time Trial week while
offline. *Not confirmed in game yet.*

### What are Daily Races, events and Seasons?
- **Daily Race:** a new one every day on the main menu, rotating seven
  tracks.
- **Limited-time series:** all of EA's series are open at once, Seasons
  ones included. No sign-up: they just show up.
- **Seasons:** in the **Round Hub**; each round's event runs 7 days from
  when you start it.

## Online races
{: #online-races}

### How do I race online?
Event Map → **Online Multiplayer** card → **Race Now** → pick a car →
race. Your Player ID in **Settings** must be a number, not `CCDI0`
([Troubleshooting](/troubleshoot/), section 2). **Left** = that player
quit; **DNF** = didn't finish.

### What are the leagues, and how do I pick one?
Three leagues: **C** (road cars), **B** (GT cars) and **A** (GTP,
Hypercars or F1). Everyone starts in C. **B opens after 10 finished
online races, A after 20**, and stays open. To pick on b62: tap that
league's row on the Online Multiplayer card. On any build: log in on the
[dashboard](/dashboard/) → **My races** → **League** → choose → **Save**
(it applies within about 20 minutes).

### What's my rating?
One number for all leagues, from public online races. Everyone starts at
1000; beating higher-rated drivers gains more. Everyone who starts is
rated: quitting loses rating, and finishing ahead of drivers who quit
gains it. Invite races, rooms and car-contact races don't count. See it
on the [dashboard](/dashboard/), **Ratings** tab.

### How do I race with my friends?
You need to be **friends on the website** first (below).
1. **You:** Online Multiplayer → **Invite** → pick them (up to 7). The
   game makes a private room. It starts when every friend has joined and
   picked a car, and closes after 15 minutes.
2. **Your friend on b62:** a popup says you invited them (when the game
   starts, or when they close the game's browser) → **VIEW CONTENT** →
   accept → pick a car. *Not confirmed in game yet.*
3. **Your friend on b57 or b61:** restart the game, then open the website
   logged in (**Settings → PRR Friends / Login**) → green **Race invites**
   box → **Join via Chrome** → the game opens → **CONFIRM** → pick a car.

They race in your league, so it must be open for them. Private races
don't change ratings.

### What are rooms?
Online races with a name, a track, laps, a start time and their cars: a
league's cars, or a car group of their own (any of our car groups, on any
track). The team sets some up; players can make their own on the
website. On b62: Online Multiplayer → **ROOMS** tab → **JOIN** → accept →
pick one of the room's cars. Or **Join** on the dashboard's **Rooms**
card. Some rooms are joined just by tapping **Race Now** in their league.
Full rules: [Game Documentation](/docs/#310-rooms). *Not confirmed in
game yet.*

### What are clubs and championships?
New: players run their own championships on the website. A **club** runs
**championships**: a car group, points and a calendar of **rounds**. Each
round is a private room at a set time, joined from Online Multiplayer →
**ROOMS** → **JOIN**. Join a club and register on the website's **Clubs**
tab (logged in from the game); you need Android b62 or later. Standings
are public. Full rules:
[Game Documentation](/docs/#316-clubs-and-championships). *Not confirmed
in game yet.*

### Who can make a club?
Championship hosts. To become one, apply in the Project Resurrection
Discord. Anyone can join a club.

### Are club races rated? Do they pay?
They aren't rated. They pay like the online league of the car group's
class (C, B or A).

### What are Race Teams?
The game's teams work again: from **driver level 10**, Event Map → **Race
Teams** → join a public team or create one (up to 20 members). The team
wall, invites, private teams and team challenges don't work yet. *Not
confirmed in game yet.*

### Why does my car drive through other cars?
Most online races are "ghosted", as in EA's online races. Some weeks or
car groups have **car contact**, but only when **every** phone in the room
is on b61 or b62: one b57 phone or iPhone, and everyone is ghosted.
Contact races aren't rated.

## Friends and the website
{: #friends-and-the-website}

### How do I log in on the website?
- **From the game:** **Settings → PRR Friends / Login** (bottom row). The
  site opens already logged in. It works once the game is connected (not
  `CCDI0`).
- **From a PC or another browser:** on [site.example.org](/dashboard/),
  **Friends** → type your **member ID** → **Request code** → **close and
  reopen the game** → a popup shows `PRR login code: XXXX-XXXX` → type it on
  the site within **15 minutes**. That login lasts 30 days.

**Never share the code.** Nobody from the team will ask for it.

### "Login failed" on the website?
Set your phone's date and time to **automatic**, wait for the next
minute, and tap **once**. After a reinstall, see
[Troubleshooting](/troubleshoot/), section 4.

### Where's my member ID?
On the website once you're logged in ("Logged in as … (member N)"), and in
the login-code popup.

### How do I add friends?
Log in on the [dashboard](/dashboard/) → **Friends** → **Add a friend**:
type their username → **Search** → **Send request**. They accept it under
**Requests for you**. Remove a friend from your list with **Remove**.

### What do friends change in the game?
- Their times show on the leaderboards' **Friends** tab.
- You get a mail when a friend **beats your time**. Tap it to race their
  ghost and take your time back.
- You can invite them to online races.

### What's on the website?
- **[Results and friends](/dashboard/):** who's racing now, results,
  ratings, the Weekly Time Trial board, rooms, clubs, players, your
  races, friends, your phones, cloud save.
- **[Game Documentation](/docs/):** what every feature does.
- **[Troubleshooting](/troubleshoot/)** and
  **[Known issues](/known-issues/):** when something goes wrong.

## Times and leaderboards
{: #times-and-leaderboards}

### How does the Weekly Time Trial work?
A new Time Trial every week, with its own track and cars; it changes
**Tuesday 00:00 UTC**. Everyone with a time that week gets **gold after
the week ends**, more for a better rank (up to 300 gold for the top 0.1 %).
A Weekly Time Trial raced outside its week earns no gold. This week's board
is on the [home page](/) and the dashboard's **WTT** tab.

### Why did my time disappear for others?
The server is **checking** it because it looks unusual (much faster than
others, or under the track's minimum, for example). You still see it;
others see your previous best until it's approved. Weekly Time Trial gold
waits too. If it stays held and your time is fair, ask for help; a video
of the run helps.

### How do I clear my own time?
Debug menu → **PRR** → **Clear my time (tap)** → tap the event in a career
event list → **Yes**. Or **Clear ALL my times** → tap any event → **Yes**.
Changed your mind? [Dashboard](/dashboard/) → **My races** → **Undo**,
within 24 hours. Up to 10 clears a day.

### How do I race someone's ghost?
On a leaderboard, tap a player → **Watch Replay** or race their ghost. A
"beaten your time" mail takes you straight to that ghost.

## Saves and phones
{: #saves-and-phones}

### How do I back up my progress?
- **Cloud save:** **Settings → Cloud Save → Backup To Cloud**. The game
  also backs up by itself: on b62 when you leave the game (at most every
  5 minutes) and every 4 hours; on older builds about every 12 hours. Our
  server keeps about 11 of your backups.
- **A copy on the phone or a PC:** the folder
  `Android/data/com.ea.games.r3_row/files/doc` holds your save and your
  login key (`prr_secret.dat`). On Android 11 and later you need
  [Shizuku and Termux](/termux/) or a PC with [ADB](/adb/) to copy it.

**Never share `prr_secret.dat`**: anyone with it can log in as you.

### How do I get my progress back?
**Settings → Cloud Save → Restore To Device**. After a reinstall, tap it
**right away**, before making a new backup. Not on iPhone yet.

### Can I get a ready-made save?
Yes. First back up your own (**Backup To Cloud**). Then log in on the
[dashboard](/dashboard/) → **Cloud save** → **Get a ready-made save** →
**Use this save**. In the game: **Settings → Cloud Save → Restore To
Device**. To go back: **Back to my own save**, then Restore again. Twice a
day.

### Can I play on two phones?
Yes: link them, and they're one player (name, times, friends, league,
rating, career). On each phone open the website from the game →
**Friends → Your phones**. Phone A: **Link another phone** → a code.
Phone B: type it under **Join** → **Check** → **Link this phone**. Then
reopen the game on both. Careers can't be merged: you pick one. Steps:
[Game Documentation](/docs/#314-playing-on-several-phones). *Not confirmed
in game yet.*

### I got a new phone, or reset mine.
Your player is tied to the phone. Ask for help: the team can move your old
player to the new phone. Then restore your cloud save.

## Help
{: #help}

### Something isn't working.
Start with [Troubleshooting](/troubleshoot/): Player ID shows `CCDI0`,
download stuck, crashes, lost times. Check [Known issues](/known-issues/)
too.

### The game crashed. What do I send?
On **b61 and b62**, start the game once more, then send the newest
`Download/RR3/rr3-crash-….zip` to the team, in private. On older
builds: [Troubleshooting](/troubleshoot/), section 8.

### Where do I ask for help?
Make a **help post** on our
[Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997),
or a **bug report** if something in the game is broken. Never post
`prr_secret.dat`, saves, phone IDs or login codes.
