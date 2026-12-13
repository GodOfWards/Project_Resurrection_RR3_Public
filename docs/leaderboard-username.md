# Leaderboard username from the ENTER RACING CODE button (summary)

Players can choose the name the leaderboard shows. The game's **ENTER RACING
CODE** button opens its usual text box, but the text becomes your leaderboard
username instead of a promo code. It is kept in a new file of ours,
`files/doc/leaderboard_username.dat`, and sent to our leaderboard server
(`tools/rr3_cc_server.py`). Until a player sets a name, the server shows
`Racer NNNN` as before. Detailed version:
[details/leaderboard-username-details.md](details/leaderboard-username-details.md)
(every detailed doc is in [`details/`](details/)).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1). The tool checks the bytes it changes and refuses a
> library where they don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** version 1 **confirmed in game** (2026-10-19, build b28, issue
#82): the name is saved, the leaderboard shows it and new bests carry it.
Version 1 opens the keyboard in password mode, so `-`, `_` and `.` can't be
typed. **Version 2** turns that mode off; **confirmed in game**
(2026-10-19, build b29, name `the_game`). The new name shows after
a game restart. **Version 3** (issue #104, **confirmed in game** on b48,
2026-11-02): the popup checks the name while you type, its title says
"Change username (restart required)", more symbols are allowed, and
Android Back can no longer clear the name. **Version 4** (issue
#162, **confirmed in game** on b48, 2026-11-02): version 3, and the Settings button
reads **CHANGE USERNAME (RESTART REQUIRED)** instead of ENTER RACING CODE.
**Version 5** (default, issue #156, **confirmed in game** on b50, 2026-11-03): version
4, and the game shows your username as your own name everywhere it shows
one (Time-Shifted Multiplayer, Online Multiplayer, your results), instead
of "Guest" (offline) or `prr:NNNN` (online). With no username set the
game's own name stays.

## Your name in game (version 5)

The game reads your display name from its member data; with no EA login
that is "Guest", or the Facebook id `prr:NNNN` once `rr3_prr_social.py`
has put our account in the Facebook slot. Version 5 answers that question
from `files/doc/leaderboard_username.dat` instead, so the name changes as
soon as you confirm a new one in the popup, **with or without a server
connection**. The popup itself never needs the server: it only writes the
file, and the server gets the new name at the next game start that
reaches it.

## Using it

1. Tap **CHANGE USERNAME (RESTART REQUIRED)** (**ENTER RACING CODE** up to
   version 3) and type a name: 3 to 16 characters of
   letters, digits and `_ - . ! ? ~ + * #`, no spaces (spaces at the start
   or end are dropped). Version 3: while the name breaks these rules the
   red "Invalid username" line shows and confirming does nothing, so fix
   the name or close the popup with its back button (your old name stays).
   Versions 1 and 2 allow only `_ - .` as symbols (version 1 none) and
   ignore a wrong name silently.
2. **Restart the game.** The name is sent from the next game start.

While the patch is in a library, that button no longer redeems promo codes.

### Clearing your name

The popup can't clear a name: the game refuses an empty box, and version 3
ignores empty text everywhere (with versions 1 and 2, Android Back after
typing a valid name could clear it; found in the code, untested; #104).
Clearing from the game: #111. To go back to `Racer NNNN`, delete
the name file and restart the game. With [rish](rish-guide.md) in Termux:

```
./rish -c 'rm /sdcard/Android/data/com.ea.games.r3_row/files/doc/leaderboard_username.dat'
```

On the next game start the request carries no name and the server removes
the stored username (both steps from the code, not tested yet). A server
owner can also override any name with the
`--names` file (see Server below).

### Red "Invalid username" line (issue #104)

When the popup opens, the empty box shows the red line "Invalid username.
Please try a different name." This is the game's own popup, not an error.
Versions 1 and 2: the line shows whenever the box is empty or only spaces,
and hides as soon as you type. Version 3: it shows until the name follows
the rules above (3 characters at least), and comes back on any other
character or past 16. Other popups of the game keep their own check.

## Making a library with it

```
python3 tools/rr3_debug_menu.py check LIB          # needs "nosales: patched"
python3 tools/rr3_username.py patch LIB OUT.so
python3 tools/rr3_username.py check OUT.so
```

The new code goes in the unused Sales part of the debug menu code, so the lib
needs `rr3_debug_menu.py` part `nosales` first (where that part should live:
issue #84). `--restore` puts the develified bytes back. A lib with an older
version is upgraded by running `patch` on it again; `--version 1` to
`4` writes that version (also over a newer one).

Version 3 also uses a second free area (0x109b634, an unused game function)
and changes three more instructions: the popup check, the popup title and
the Race Teams team tag popup's keyboard (no password mode, #110).
Version 4 adds a call in the Settings screen setup that sets the button's
text, in two free parts of the zero padding at the end of a code page
(0x1ac0be8, 0x1ac0fac). Version 5 replaces the first instruction of the
game's name getter (0x1caf450) with a jump to new code at 0x1584350 (an
unused debug function shared with the `rr3_prr_*` tools). Every byte:
[details](details/leaderboard-username-details.md).

## Testing it (first test)

1. Copy `tools/rr3_username.py`, `rr3_debug_menu.py`, `rr3_cc_server.py` and
   `rr3_cc_blob.py` (branch `server-leaderboard` until PR #85 is merged) to
   the PC that runs the server and to where you patch libs.
2. Patch a lib that has `nosales` (b26 does):
   `python3 rr3_username.py patch IN.so libRealRacing3.so`, then
   `python3 rr3_username.py check libRealRacing3.so` must say `patched v5`.
   Give the lib a build number with `rr3_build.py add`.
3. Put it in the APK (`lib/arm64-v8a/libRealRacing3.so`), have devel sign
   it and install it as an update ([installing.md](installing.md)). A
   self-signed APK works too, but the server sees it as a different player. Back up the
   save first.
4. Run the updated server as before with `--answer`. Names are kept in
   `tools/data/rr3-usernames.json`.
5. In game: Settings, CHANGE USERNAME (RESTART REQUIRED), type a name, restart the game, open a Time
   Trial leaderboard. Your row should show the name.

If it doesn't work: does `files/doc/leaderboard_username.dat` exist?
- Yes: the game side worked (`python3 rr3_username.py show FILE` prints
  it); check the server window and `rr3-usernames.json`.
- No: the popup did not reach our code; get a crash log
  ([crash-logs.md](crash-logs.md)) and note what the popup did.

## Server

`rr3_cc_server.py --answer` reads the name from each request and keeps it per
player in `--usernames` (default `tools/data/rr3-usernames.json`). Name
order: `--names` file (set by the server owner) > in-game username > `--name`
> `Racer NNNN`. A request without a name (cleared, or a library without this
patch) removes the stored username. The version 3 symbols `! ? ~ + * #`
need server v5.8 or later; an older server shows such a name as
`Racer NNNN`.

### Taken names (server v5.74, issue #178)

Each name belongs to one player. The first player whose game sends a name
holds it; `Tom` and `tom` count as the same name, and names in the server
owner's `--names` file are reserved for their own player. Anyone else who
picks a held name keeps it on their own phone, but everyone else sees
them as `Tom (2)` (then `(3)`, ...). No player can type that name, since
names have no spaces. The game can't refuse the name in the popup: the popup
works offline, and the server only sees the name at the next game start.
The PRR site shows the player that their name is taken (`name_taken` in
`GET /prr/api/me`).

Changing or clearing your name frees the old one at once. The next player
who sends it gets it from their next game request. Who holds which name
is kept in `--username-claims` (default
`tools/data/rr3-username-claims.json`), by member id, so a member move
keeps the name. When that file is missing (the first start of v5.74), it
is built from `--usernames`: for a name several players already use, the
lowest member id (the oldest player) keeps it. Untested in game: whether
your own leaderboard row shows `Tom (2)` or the name on your phone.

### Name history (server v7.14, issue #1495)

Because a freed name can be taken at once, staff need to answer "who was
X last week?". From v7.14 the server keeps every change of a player's
**shown** name in `--username-history` (default
`tools/data/rr3-username-history.jsonl`): one line per change, added at
the end, never rewritten. It is kept by member id (for linked phones, the
group's), never by phone id. Sending the same name again writes nothing.
The sync log line says `(renamed Old -> New)`.

When the file is missing (the first start of v7.14), it starts with one
line per player who has a name, dated with the day the name was claimed
when known. Nothing before that exists.

Only staff can see it: `GET /prr/api/admin/names?member=N` (every change of
that member) or `?name=X` (every member who ever showed X, case ignored),
for `--lb-admins`, and `--username-history-report [MEMBER_OR_NAME]` on
the box. Players and the site don't show old names.

Not decided yet (#1495, Tom to confirm): the history is staff only, kept
forever (no pruning, no limit per member), records only renames by the
player (not `--names` edits), does not include old backups of
`rr3-usernames.json`, and a freed name has no hold. Untested on the box.

Detailed version: [details/leaderboard-username-details.md](details/leaderboard-username-details.md).
Research: [`analysis/leaderboard-username.md`](../analysis/leaderboard-username.md).
